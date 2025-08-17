from flask import Flask, render_template, request, redirect, url_for, flash
from database import get_redis_client, close_db_connection
import json
import uuid
import os
from redis.exceptions import RedisError
from flask_mail import Mail, Message # NUEVO: Importa Flask-Mail
from celery_app import make_celery # NUEVO: Importa la función para crear la app Celery

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "super_secret_key_default")

# NUEVO: Configuración e inicialización de Flask-Mail
app.config['MAIL_SERVER'] = os.getenv('MAIL_SERVER')
app.config['MAIL_PORT'] = int(os.getenv('MAIL_PORT'))
app.config['MAIL_USE_TLS'] = os.getenv('MAIL_USE_TLS').lower() == 'true'
app.config['MAIL_USE_SSL'] = os.getenv('MAIL_USE_SSL').lower() == 'true'
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
app.config['MAIL_DEFAULT_SENDER'] = os.getenv('MAIL_DEFAULT_SENDER')
mail = Mail(app) # Inicializa Flask-Mail

# NUEVO: Inicializa Celery con el contexto de la aplicación Flask
celery = make_celery(app)

# Prefijo para las claves de los libros en KeyDB
BOOK_KEY_PREFIX = "libro:"

# --- Funciones de Lógica de Negocio (CRUD) adaptadas para Flask ---

def _add_book_to_db(titulo: str, autor: str, genero: str = None, leido: bool = False):
    """Agrega un nuevo libro a KeyDB y dispara un correo de confirmación."""
    r = get_redis_client()
    if r is None:
        return None # Error de conexión

    book_id = str(uuid.uuid4())
    key = f"{BOOK_KEY_PREFIX}{book_id}"

    book_data = {
        "id": book_id,
        "titulo": titulo,
        "autor": autor,
        "genero": genero,
        "leido": leido
    }

    try:
        r.set(key, json.dumps(book_data))

        # NUEVO: Disparar tarea de Celery para enviar correo
        subject = f"Confirmación: Libro '{titulo}' agregado a tu biblioteca"
        recipient = os.getenv('MAIL_DEFAULT_SENDER') # O un correo de usuario real si lo tuvieras
        body = f"Hola,\n\nSe ha agregado el libro '{titulo}' de '{autor}' a tu biblioteca personal.\n\n¡Disfruta la lectura!"
        send_email_task.delay(subject, recipient, body) # .delay() envía la tarea al broker

        return book_data # Devuelve los datos del libro agregado
    except RedisError as e:
        flash(f"Error al agregar libro: {e}", "danger")
        return None

def _get_all_books_from_db():
    """Obtiene todos los libros de KeyDB."""
    r = get_redis_client()
    if r is None:
        return []

    books = []
    try:
        for key in r.scan_iter(f"{BOOK_KEY_PREFIX}*"):
            book_json = r.get(key)
            if book_json:
                try:
                    books.append(json.loads(book_json))
                except json.JSONDecodeError:
                    flash(f"Advertencia: No se pudo decodificar el JSON para la clave {key}.", "warning")
                    continue
        books.sort(key=lambda x: x.get('titulo', '').lower())
        return books
    except RedisError as e:
        flash(f"Error al obtener libros: {e}", "danger")
        return []

def _get_book_by_id_from_db(book_id: str):
    """Obtiene un libro específico por su ID."""
    r = get_redis_client()
    if r is None:
        return None

    key = f"{BOOK_KEY_PREFIX}{book_id}"
    try:
        book_json = r.get(key)
        if book_json:
            return json.loads(book_json)
        return None
    except RedisError as e:
        flash(f"Error al obtener libro por ID: {e}", "danger")
        return None
    except json.JSONDecodeError as e:
        flash(f"Error al decodificar JSON para el libro {book_id}: {e}", "danger")
        return None

def _update_book_in_db(book_id: str, updates: dict):
    """Actualiza un libro existente en KeyDB."""
    r = get_redis_client()
    if r is None:
        return False

    key = f"{BOOK_KEY_PREFIX}{book_id}"
    try:
        book_json = r.get(key)
        if not book_json:
            flash(f"No se encontró el libro con ID {book_id}.", "warning")
            return False

        book_data = json.loads(book_json)
        updated = False
        for field, value in updates.items():
            if book_data.get(field) != value:
                book_data[field] = value
                updated = True

        if updated:
            r.set(key, json.dumps(book_data))
            return True
        return False
    except RedisError as e:
        flash(f"Error al actualizar libro: {e}", "danger")
        return False
    except json.JSONDecodeError as e:
        flash(f"Error al decodificar JSON para actualizar libro {book_id}: {e}", "danger")
        return False


def _delete_book_from_db(book_id: str):
    """Elimina un libro de KeyDB y dispara un correo de confirmación."""
    r = get_redis_client()
    if r is None:
        return False

    key = f"{BOOK_KEY_PREFIX}{book_id}"

    try:
        # Primero obtenemos los datos del libro antes de eliminarlo para el email
        book_data = json.loads(r.get(key)) if r.exists(key) else None
        result = r.delete(key)

        if result > 0 and book_data: # Si se eliminó y teníamos los datos
            # NUEVO: Disparar tarea de Celery para enviar correo
            subject = f"Confirmación: Libro '{book_data.get('titulo', 'Desconocido')}' eliminado"
            recipient = os.getenv('MAIL_DEFAULT_SENDER') # O un correo de usuario real
            body = f"Hola,\n\nEl libro '{book_data.get('titulo', 'Desconocido')}' de '{book_data.get('autor', 'Desconocido')}' ha sido eliminado de tu biblioteca personal.\n\nSaludos."
            send_email_task.delay(subject, recipient, body)

        return result > 0 # True si se eliminó, False si no existía
    except RedisError as e:
        flash(f"Error al eliminar libro: {e}", "danger")
        return False
    except json.JSONDecodeError as e:
        flash(f"Error al decodificar JSON para eliminar libro {book_id}: {e}", "danger")
        return False

# NUEVO: Tarea de Celery para enviar correos electrónicos
@celery.task
def send_email_task(subject, recipient, body):
    """Tarea asíncrona para enviar un correo electrónico usando Flask-Mail."""
    try:
        msg = Message(subject, recipients=[recipient], body=body)
        # mail.send(msg) requiere el contexto de la aplicación, por eso make_celery lo maneja
        with app.app_context(): # Asegura que la tarea se ejecuta en el contexto de la app Flask
            mail.send(msg)
        print(f"Correo enviado a {recipient} con asunto '{subject}'")
        return "Correo enviado exitosamente."
    except Exception as e:
        print(f"Error al enviar correo a {recipient}: {e}")
        raise # Re-lanza la excepción para que Celery la marque como fallida

# --- Rutas de la Aplicación Flask ---

@app.route('/', methods=['GET', 'POST'])
def index():
    """Ruta principal para listar y buscar libros."""
    search_query = request.args.get('search', '').strip()
    books = _get_all_books_from_db()

    if search_query:
        filtered_books = []
        query_lower = search_query.lower()
        for book in books:
            if (query_lower in book.get('titulo', '').lower() or
                query_lower in book.get('autor', '').lower() or
                (book.get('genero') and query_lower in book['genero'].lower())):
                filtered_books.append(book)
        books = filtered_books
        if not books:
            flash(f"No se encontraron libros que coincidan con '{search_query}'.", "info")

    return render_template('index.html', books=books, search_query=search_query)

@app.route('/add', methods=['GET', 'POST'])
def add_book_route():
    """Ruta para agregar un nuevo libro."""
    if request.method == 'POST':
        titulo = request.form['titulo'].strip()
        autor = request.form['autor'].strip()
        genero = request.form.get('genero', '').strip()
        leido = request.form.get('leido') == 'on' # Checkbox envía 'on' si está marcado

        if not titulo or not autor:
            flash('El título y el autor son obligatorios.', 'danger')
        else:
            book = _add_book_to_db(titulo, autor, genero if genero else None, leido)
            if book:
                flash(f'Libro "{titulo}" agregado exitosamente!', 'success')
                return redirect(url_for('index')) # Redirige a la página principal
    return render_template('add_book.html')

@app.route('/edit/<book_id>', methods=['GET', 'POST'])
def edit_book_route(book_id):
    """Ruta para editar un libro existente."""
    book = _get_book_by_id_from_db(book_id)
    if not book:
        flash('Libro no encontrado.', 'danger')
        return redirect(url_for('index'))

    if request.method == 'POST':
        updates = {}
        new_titulo = request.form['titulo'].strip()
        new_autor = request.form['autor'].strip()
        new_genero = request.form.get('genero', '').strip()
        new_leido = request.form.get('leido') == 'on'

        # Validar y preparar actualizaciones
        if new_titulo: updates['titulo'] = new_titulo
        if new_autor: updates['autor'] = new_autor
        updates['genero'] = new_genero if new_genero else None
        updates['leido'] = new_leido

        if not new_titulo or not new_autor:
            flash('El título y el autor son obligatorios.', 'danger')
            return render_template('edit_book.html', book=book)

        if _update_book_in_db(book_id, updates):
            flash(f'Libro "{new_titulo}" actualizado exitosamente!', 'success')
            return redirect(url_for('index'))
        else:
            flash('No se realizaron cambios o hubo un error al actualizar.', 'info')
            return redirect(url_for('index'))

    return render_template('edit_book.html', book=book)

@app.route('/delete/<book_id>', methods=['GET'])
def confirm_delete_route(book_id):
    """Ruta para confirmar la eliminación de un libro."""
    book = _get_book_by_id_from_db(book_id)
    if not book:
        flash('Libro no encontrado para eliminar.', 'danger')
        return redirect(url_for('index'))
    return render_template('confirm_delete.html', book=book)

@app.route('/delete/<book_id>/confirm', methods=['POST'])
def delete_book_confirmed_route(book_id):
    """Ruta para ejecutar la eliminación del libro después de la confirmación."""
    book = _get_book_by_id_from_db(book_id) # Get book details for flash message
    if not book:
        flash('Libro no encontrado para eliminar.', 'danger')
    else:
        if _delete_book_from_db(book_id):
            flash(f'Libro "{book.get("titulo", "Desconocido")}" eliminado exitosamente!', 'success')
        else:
            flash(f'Error al eliminar libro "{book.get("titulo", "Desconocido")}".', 'danger')
    return redirect(url_for('index'))

# Manejo de errores de conexión global al iniciar la aplicación
@app.before_request
def check_db_connection():
    if get_redis_client() is None and request.endpoint != 'static':
        flash("No se pudo establecer conexión con KeyDB. La aplicación podría no funcionar correctamente.", "danger")

# Cierra la conexión de KeyDB cuando la aplicación Flask se apaga
@app.teardown_appcontext
def teardown_db(exception):
    close_db_connection()

if __name__ == '__main__':
    app.run(debug=True)