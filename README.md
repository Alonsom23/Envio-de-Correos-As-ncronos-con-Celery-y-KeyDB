# Envio de Correos Asíncronos con Celery y KeyDB

Este proyecto es una aplicación web para la gestión de una biblioteca personal, desarrollada con **Flask** para el backend, **Jinja2** para la generación de plantillas HTML, **KeyDB** (compatible con Redis) como base de datos en memoria, y **Celery** para la gestión de tareas asíncronas, específicamente el envío de correos electrónicos.

## Características Principales

* **Interfaz Web Completa**: Permite la gestión de libros a través de una interfaz de usuario basada en navegador.
* **CRUD (Crear, Leer, Actualizar, Eliminar)**:
    * **Agregar Libro**: Formulario HTML para añadir nuevos libros.
    * **Listar Libros**: Muestra todos los libros en una tabla dinámica.
    * **Buscar Libros**: Permite filtrar libros por título, autor o género.
    * **Actualizar Libro**: Formulario pre-rellenado para modificar detalles de libros existentes.
    * **Eliminar Libro**: Proceso de eliminación con una **página de confirmación** para evitar borrados accidentales.
* **Almacenamiento en Memoria**: Utiliza **KeyDB** (o Redis) mediante `redis-py` para operaciones de alta velocidad.
* **Integración Completa con Jinja2**:
    * **Herencia de Plantillas**: Uso de `base.html` para un diseño consistente.
    * **Contenido Dinámico**: Generación de tablas, formularios y mensajes utilizando variables, bucles y condicionales.
* **Envío de Correos Asíncrono con Celery**:
    * Envía correos de confirmación al **agregar** y **eliminar** libros.
    * Las operaciones de envío de correo se ejecutan como **tareas en segundo plano** utilizando **Celery** para no bloquear la interfaz de usuario.
    * **KeyDB** se utiliza como **broker de mensajes** para Celery.
* **Mensajes Flash**: Notificaciones visuales (éxito, error, información) para el usuario.
* **Estilo Básico con Bootstrap**: Uso de Bootstrap 5 para un diseño responsivo y moderno.

## Requisitos del Sistema

* **Python 3.x**
* **KeyDB Server** (o Redis Server compatible): Debe estar ejecutándose.
* **Servidor SMTP**: Para el envío de correos electrónicos (p.ej., Gmail, Outlook, Mailtrap.io para pruebas).
* **Dependencias de Python**: Listadas en `requirements.txt`.

## Instalación y Configuración

### 1. Configuración de KeyDB (Local)

1.  **Descarga KeyDB Server**:
    * Visita las [releases de KeyDB en GitHub](https://github.com/EQ-Alpha/KeyDB/releases).
    * Descarga el archivo ZIP para tu sistema operativo (ej. `KeyDB_Windows_x64.zip` para Windows).
2.  **Descomprime**:
    * Extrae el contenido del ZIP en una ubicación de fácil acceso (ej. `C:\KeyDB`).
3.  **Ejecuta el Servidor**:
    * Abre una terminal (CMD o PowerShell).
    * Navega a la carpeta donde descomprimiste KeyDB (ej. `cd C:\KeyDB`).
    * Inicia el servidor:
        ```bash
        keydb.exe keydb.conf
        ```
        Mantén esta terminal abierta mientras uses la aplicación y el worker de Celery. KeyDB opera por defecto en el puerto `6379`.

### 2. Configuración del Proyecto Python

1.  **Clona el Repositorio** (o descarga los archivos de la carpeta `tar8`).
2.  **Abre la Carpeta `tar8` en Visual Studio Code.**
3.  **Crea y Activa un Entorno Virtual**:
    ```bash
    python -m venv venv
    # Para Windows PowerShell:
    .\venv\Scripts\Activate
    # Para Windows CMD:
    # venv\Scripts\activate
    ```
4.  **Instala las Dependencias de Python**:
    ```bash
    pip install -r requirements.txt
    ```
    Esto instalará Flask, `redis`, `python-dotenv`, `Flask-Mail`, `celery` y otras librerías.

5.  **Configura el Archivo `.env`**:
    * En la raíz de la carpeta `tar8`, crea un archivo llamado `.env` (con el punto inicial).
    * Añade el siguiente contenido, **¡REEMPLAZANDO los valores de ejemplo!**
        ```env
        FLASK_APP=app.py
        FLASK_ENV=development
        SECRET_KEY=TU_CLAVE_SECRETA_ALEATORIA_PARA_FLASK # ¡CAMBIA ESTO EN PRODUCCIÓN Y HAZLA COMPLEJA!

        KEYDB_HOST=localhost
        KEYDB_PORT=6379
        # Si KeyDB tiene una contraseña, descomenta y usa:
        # KEYDB_PASSWORD=tu_contraseña_de_keydb

        # --- Configuración de Correo Electrónico (Flask-Mail) ---
        MAIL_SERVER=smtp.example.com # E.g., smtp.gmail.com, smtp.mailtrap.io
        MAIL_PORT=587 # O 465 para SSL
        MAIL_USE_TLS=True # Usar STARTTLS
        MAIL_USE_SSL=False # Si usas 465 y SSL, pon True y MAIL_USE_TLS=False
        MAIL_USERNAME=tu_email@example.com
        MAIL_PASSWORD=tu_contraseña_de_email_o_app # ¡Contraseña de aplicación si usas Gmail!
        MAIL_DEFAULT_SENDER=tu_email@example.com

        # --- Configuración de Celery ---
        CELERY_BROKER_URL=redis://localhost:6379/0
        CELERY_RESULT_BACKEND=redis://localhost:6379/0
        ```
        **Nota**: La `SECRET_KEY` es vital para la seguridad. En producción, usa una cadena aleatoria y compleja. Para Gmail, necesitarás una "contraseña de aplicación".

## Cómo Ejecutar la Aplicación Web

Para ejecutar la aplicación, necesitarás tres procesos en paralelo:

1.  **Servidor KeyDB**: Asegúrate de que esté funcionando en su propia ventana de terminal (ver sección 1.3 de Instalación).
2.  **Aplicación Flask**:
    * Abre una terminal en VS Code y navega a la **raíz de la carpeta `tar8`**.
    * **Activa tu entorno virtual** (`(venv)`) si aún no lo está.
    * Inicia la aplicación Flask:
        ```bash
        flask run
        ```
    * Deja esta terminal abierta.
3.  **Worker de Celery**:
    * Abre una **SEGUNDA terminal nueva** en VS Code.
    * Navega a la **raíz de la carpeta `tar8`**.
    * **Activa tu entorno virtual**.
    * Inicia el worker de Celery:
        ```bash
        celery -A celery_app worker --loglevel=info
        ```
    * Deja esta terminal abierta.

Una vez que los tres procesos estén en marcha, abre tu navegador web y navega a la URL que aparecerá en la terminal de Flask (típicamente `http://127.0.0.1:5000/`).

## Estructura de Datos de los Libros en KeyDB

Cada libro se almacena como un par clave-valor en KeyDB:
* **Clave**: `libro:<ID_único_UUID>` (ejemplo: `libro:a1b2c3d4-e5f6-7890-1234-567890abcdef`).
* **Valor**: Un objeto JSON serializado que representa el libro.

## Consideraciones Técnicas y Manejo de Errores

* **Conexión a KeyDB**: La aplicación verifica la conexión a KeyDB y muestra alertas si falla.
* **Persistencia de Datos**: KeyDB es en memoria. Los datos se perderán si el servidor se apaga sin una configuración de persistencia.
* **Fallos de Correo**: Si el servidor SMTP no es accesible o las credenciales son incorrectas, las tareas de Celery para enviar correos fallarán (verás los errores en la terminal del worker de Celery).
