from http.server import HTTPServer, BaseHTTPRequestHandler
import os
from pathlib import Path
import urllib.parse
from email import message_from_bytes
import socket

# Directorio para guardar los archivos subidos. Se creará si no existe.
UPLOAD_DIR = Path('./uploads')

class SimpleFileServer(BaseHTTPRequestHandler):

    def do_GET(self):
        """Maneja las peticiones GET: sirve la página principal o los archivos para descargar."""
        parsed_path = urllib.parse.urlparse(self.path)
        query_params = urllib.parse.parse_qs(parsed_path.query)

        if parsed_path.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()

            # 1. Listar archivos del directorio de subida (uploads)
            UPLOAD_DIR.mkdir(exist_ok=True)
            uploaded_files = [f for f in os.listdir(UPLOAD_DIR) if os.path.isfile(UPLOAD_DIR / f)]
            uploaded_file_links = ''.join(f"<li><a href='/uploads/{urllib.parse.quote(f)}' download>{f}</a></li>" for f in uploaded_files)

            # 2. Listar archivos del directorio de ejecución (CWD)
            cwd = Path.cwd()
            cwd_files = [f for f in os.listdir(cwd) if os.path.isfile(cwd / f)]
            cwd_file_links = ''.join(f"<li><a href='/{urllib.parse.quote(f)}' download>{f}</a></li>" for f in cwd_files)

            popup_script = ""
            if query_params.get('status') == ['success']:
                popup_script = "<script>alert('¡Archivos subidos con éxito!');</script>"

            css_styles = """
            <style>
                body {
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                    background-color: #f4f7f6;
                    color: #333;
                    margin: 0;
                    line-height: 1.6;
                }
                .banner {
                    position: absolute;
                    top: 20px;
                    right: 20px;
                    width: 120px;
                    opacity: 0.7;
                }
                .container {
                    max-width: 800px;
                    margin: 2rem auto;
                    padding: 2rem;
                    background: #fff;
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.05);
                    position: relative;
                }
                h2 {
                    color: #2c3e50;
                    border-bottom: 2px solid #ecf0f1;
                    padding-bottom: 10px;
                    margin-top: 0;
                }
                ul { list-style: none; padding: 0; }
                li { padding: 12px 0; border-bottom: 1px solid #f0f0f0; }
                li:last-child { border-bottom: none; }
                a { text-decoration: none; color: #3498db; font-weight: 500; transition: color 0.2s; }
                a:hover { color: #2980b9; }
                form { background: #fafcff; padding: 20px; border-radius: 5px; border: 1px solid #e0e6ed; }
                input[type="submit"] {
                    display: block;
                    width: 100%;
                    background-color: #3498db;
                    color: white;
                    padding: 12px 20px;
                    border: none;
                    border-radius: 5px;
                    cursor: pointer;
                    font-size: 16px;
                    font-weight: bold;
                    margin-top: 15px;
                    transition: background-color 0.3s;
                }
                input[type="submit"]:hover { background-color: #2980b9; }
                input[type="file"] { width: 100%; padding: 8px; }
                hr { border: 0; height: 1px; background: #ecf0f1; margin: 2.5rem 0; }
                footer {
                    text-align: center;
                    font-size: 0.9rem;
                    color: #666;
                    margin-top: 2rem;
                    padding: 1rem 0 2rem;
                }
                footer a { color: #3498db; text-decoration: none; }
                footer a:hover { text-decoration: underline; }
            </style>
            """
            html = f"""
            <!DOCTYPE html>
            <html lang="es">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>Servidor de Archivos</title>
                {css_styles}
            </head>
            <body>
                <br>
                <img class="banner" src="https://thomasgregandsons.com/wp-content/uploads/2020/04/logo-3.png" alt="Banner Logo">
                <div class="container">
                    <h2>Subir archivos (a la carpeta '{UPLOAD_DIR}')</h2>
                    <form enctype="multipart/form-data" method="POST">
                        <input name="file" type="file" multiple>
                        <input type="submit" value="Subir Archivos">
                    </form>
                    <hr>
                    <h2>Archivos en Directorio de Ejecución</h2>
                    <ul>{cwd_file_links if cwd_file_links else "<li>No hay archivos en este directorio.</li>"}</ul>
                </div>
                <footer>
                    Desarrollado por diego.fino.dev
                </footer>
                {popup_script}
            </body>
            </html>
            """
            self.wfile.write(html.encode('utf-8'))
        else:
            # Servir un archivo para descargar
            path_decoded = urllib.parse.unquote(parsed_path.path)

            # Determinar de qué directorio servir el archivo
            if path_decoded.startswith('/uploads/'):
                # Es un archivo de la carpeta de subidas
                filename = os.path.basename(path_decoded)
                file_path = UPLOAD_DIR / filename
            else:
                # Es un archivo del directorio de ejecución
                filename = os.path.basename(path_decoded)
                file_path = Path.cwd() / filename

            if file_path and os.path.isfile(file_path):
                try:
                    with open(file_path, 'rb') as f:
                        self.send_response(200)
                        self.send_header('Content-type', 'application/octet-stream')
                        self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
                        self.end_headers()
                        self.wfile.write(f.read())
                except IOError:
                    self.send_error(500, "Error al leer el archivo")
            else:
                self.send_error(404, "Archivo no encontrado")

    def do_POST(self):
        """Maneja las peticiones POST para subir archivos."""
        try:
            content_length = int(self.headers['Content-Length'])
            content_type = self.headers['Content-Type']
        except (KeyError, TypeError, ValueError):
            self.send_error(400, "Cabeceras invalidas o faltantes (Content-Length, Content-Type)")
            return

        # Construimos un mensaje de email falso para que el parser pueda procesarlo
        # Necesita las cabeceras y el cuerpo de la petición
        body = self.rfile.read(content_length)
        headers = f"Content-Type: {content_type}\nContent-Length: {content_length}\n"
        full_message_bytes = headers.encode('utf-8') + body

        # Usamos el parser del módulo email
        msg = message_from_bytes(full_message_bytes)

        if msg.is_multipart():
            for part in msg.walk():
                # Buscamos las partes que son archivos
                if part.get_content_maintype() == 'multipart':
                    continue
                if part.get('Content-Disposition') is None:
                    continue

                filename = part.get_filename()
                if filename:
                    # Medida de seguridad: evitar path traversal
                    safe_filename = os.path.basename(filename)
                    file_path = UPLOAD_DIR / safe_filename
                    with open(file_path, 'wb') as f:
                        f.write(part.get_payload(decode=True))

        # Redirigir al usuario a la página principal después de subir el archivo
        self.send_response(303)
        self.send_header('Location', '/?status=success')
        self.end_headers()


def get_local_ip():
    """Intenta obtener la IP local de la máquina para mostrarla al usuario."""
    s = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # Conectar a una IP externa (no se envían datos) para obtener la IP de la interfaz de salida
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except Exception:
        # Si falla (p.ej. sin conexión a internet), recurre al hostname
        ip = socket.gethostbyname(socket.gethostname())
    finally:
        if s:
            s.close()
    return ip

def run(server_class=HTTPServer, handler_class=SimpleFileServer, port=8000):
    # Asegurarse de que el directorio de subida exista al iniciar
    UPLOAD_DIR.mkdir(exist_ok=True)
    cwd = Path.cwd()
    host_ip = get_local_ip()
    server_address = ('0.0.0.0', port)
    httpd = server_class(server_address, handler_class)
    print(f"Servidor corriendo. Accede desde http://{host_ip}:{port} o http://localhost:{port}")
    print(f"Sirviendo archivos desde: '{cwd.resolve()}'")
    print(f"Los archivos subidos se guardarán en: '{UPLOAD_DIR.resolve()}'")
    httpd.serve_forever()


if __name__ == '__main__':
    run()