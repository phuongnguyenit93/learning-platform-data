# Distinguishing HTTP Proxy from FastCGI, uWSGI, and SCGI

## 1. Four Ways Nginx Forwards Requests to Applications

In the **Reverse proxy** chapter of the **NETWORK_PROXY_NGINX** module, clients typically send HTTP or HTTPS to Nginx. Nginx accepts the request, selects `server` and `location`, and then either serves content itself or forwards the request to an application behind it (**backend**).

However, **"forwarding to a backend" does not always mean "sending HTTP to the backend."** Nginx supports multiple upstream protocols:

- **HTTP proxy:** uses `proxy_pass`; the backend speaks HTTP (e.g., Node.js, Go, Java, Gunicorn HTTP, a REST service).
- **FastCGI:** uses `fastcgi_pass`; the backend speaks the FastCGI protocol (most commonly PHP-FPM).
- **uWSGI:** uses `uwsgi_pass`; the backend speaks the **uwsgi protocol** (typically a uWSGI server serving Python applications).
- **SCGI:** uses `scgi_pass`; the backend speaks the SCGI protocol (typically an application or legacy system with an SCGI server).

These four directives **are not interchangeable drop-ins**: they generate different wire formats on the connection from Nginx to the backend. Picking the wrong one may allow Nginx to open the TCP port yet fail to communicate with the backend process, resulting in 502 or similar errors.

This provides foundational knowledge for subsequent parts of the **NETWORK_PROXY_NGINX** module, spanning virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting. Here the focus is **choosing the right upstream protocol, understanding what data is sent, and verifying it**.

After studying, learners should be able to inspect a backend's listener type to choose `proxy_pass` / `fastcgi_pass` / `uwsgi_pass` / `scgi_pass`; distinguish HTTP headers from CGI/WSGI parameters; write sample configs for each; and identify protocol mismatches versus path, socket, or permission errors.

## 2. One Client Request, Four Backend Protocols

```text
Browser / curl
        |
        | HTTP/1.1, HTTP/2, HTTPS depending on Nginx listener
        v
+------------------------------+
|            NGINX             |
|  listen -> server -> location |
+------------------------------+
      |          |          |           |
      |          |          |           |
      v          v          v           v
  proxy_pass  fastcgi_pass uwsgi_pass  scgi_pass
      |          |          |           |
     HTTP      FastCGI     uwsgi        SCGI
      |          |          |           |
  HTTP app    PHP-FPM     uWSGI app   SCGI server
```

Nginx **always receives HTTP** in these HTTP-module examples; the difference lies on the **Nginx → upstream** hop. Client-side HTTPS does not require the backend to accept HTTPS. Nginx can terminate TLS and forward requests over HTTP, FastCGI, uwsgi, or SCGI on an internal network. Transport security on the upstream hop must still follow network trust and system design.

### Core Comparison Table

| Criterion | HTTP Proxy | FastCGI | uwsgi | SCGI |
| --- | --- | --- | --- | --- |
| Forwarding directive | `proxy_pass` | `fastcgi_pass` | `uwsgi_pass` | `scgi_pass` |
| Nginx module | `ngx_http_proxy_module` | `ngx_http_fastcgi_module` | `ngx_http_uwsgi_module` | `ngx_http_scgi_module` |
| Protocol to backend | HTTP | FastCGI (binary records) | uwsgi (dedicated protocol) | SCGI (netstring CGI params) |
| Request payload | Method, URI, HTTP headers, body | CGI/FastCGI parameters and body stream | uwsgi parameters and body stream | SCGI parameters and body stream |
| Common backends | Node.js, Java, Go, Python HTTP servers | PHP-FPM; other FastCGI servers | uWSGI server exposing a uwsgi socket | Services with an SCGI listener |
| Can you `curl http://...` the listener directly? | Yes, if backend speaks HTTP | No, not an HTTP server | No, if listener speaks uwsgi | No, because listener speaks SCGI |
| Parameter directives | `proxy_set_header` when needed | `fastcgi_param` / `fastcgi_params` | `uwsgi_param` / `uwsgi_params` | `scgi_param` / `scgi_params` |
| Backend address | TCP or Unix socket per config | TCP or Unix socket | TCP or Unix socket | TCP or Unix socket |

**Never infer protocol from programming language.** A Python app can be served over HTTP via Gunicorn or over uwsgi via uWSGI; a PHP app can run via PHP-FPM/FastCGI or behind another HTTP server. The protocol depends on **the specific listener Nginx connects to**, not file extensions or framework names.

## 3. HTTP Proxy: Nginx Creates an HTTP Request to the Backend

### 3.1. How Data Is Transferred

When Nginx uses `proxy_pass http://127.0.0.1:3000;`, it connects to an HTTP backend and sends an HTTP request containing method, path, protocol version, headers, and body (if any). The backend produces an HTTP response with status, headers, and content; Nginx reads the response and forwards it to the client.

```text
Client sends:
GET /api/users?active=1 HTTP/1.1
Host: app.lab.test

Nginx sends to HTTP backend (illustrative):
GET /api/users?active=1 HTTP/1.1
Host: app.lab.test
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: http
```

Actual HTTP requests constructed by Nginx may include additional headers. HTTP/1.1 upstream is selected with `proxy_http_version 1.1` when needed, since the default proxy HTTP version in many Nginx releases is 1.0; check actual config and version if relying on specific behavior.

### 3.2. Sample Configuration

Suppose the HTTP backend listens at `127.0.0.1:3000` and Nginx accepts requests at `127.0.0.1:18080`. Place the following block in the `http` context, such as a file included from `http { ... }`:

```nginx
server {
    listen 127.0.0.1:18080;
    server_name http.lab.test;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
```

In this example, URI `/orders?id=5` is normally received verbatim by the backend because `proxy_pass` has no URI part after host/port and no rewrite changes the URI.

Testing:

```bash
curl --noproxy '*' -i \
  --resolve 'http.lab.test:18080:127.0.0.1' \
  'http://http.lab.test:18080/orders?id=5'
```

You can also test the HTTP backend directly with:

```bash
curl --noproxy '*' -i 'http://127.0.0.1:3000/orders?id=5'
```

If direct calls succeed yet calls via Nginx fail, focus on which `server`/`location` Nginx selects, `proxy_pass` syntax, header forwarding, and error logs.

### 3.3. Trailing Slash in `proxy_pass`

With prefix location `/api/`:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

Request `/api/users?id=5` normally reaches the backend as `/users?id=5`: `/api/` is replaced with `/` from `proxy_pass`.

If changed to:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

the backend normally receives `/api/users?id=5` when no prior rewrite occurred. This is **HTTP proxy URI prefix replacement**, not an external 301/302 redirect in the browser. Rules involving `rewrite`, regex locations, or variables in `proxy_pass` have exceptions; verify with real requests.

## 4. FastCGI: Sending Execution Parameters to a FastCGI Server

### 4.1. Why FastCGI Differs from HTTP

FastCGI is a protocol for exchanging data between a web server and a long-running application or process manager. It uses structured records to carry **CGI parameters**, request streams, and response streams. FastCGI avoids spawning a new CGI process per request as traditional CGI did.

In common PHP stacks:

```text
Client -- HTTP/HTTPS --> Nginx
                            |
                            | FastCGI
                            v
                     PHP-FPM pool
                            |
                            v
                      index.php
```

**PHP-FPM is not an HTTP server by default.** If the PHP-FPM pool listens for FastCGI on `127.0.0.1:9000` or a Unix socket, use `fastcgi_pass`. Never use `proxy_pass http://127.0.0.1:9000;` to call a FastCGI listener directly.

Beyond PHP-FPM, other programs can also implement FastCGI; the protocol name does not restrict it to PHP.

### 4.2. Parameters the Backend Needs

A FastCGI server must know which script to run and which request is being processed. Nginx sends metadata via `fastcgi_param`, such as:

| Parameter | Role |
| --- | --- |
| `SCRIPT_FILENAME` | Absolute filesystem path to the script the runtime should execute |
| `SCRIPT_NAME` | Script name corresponding to the request |
| `REQUEST_METHOD` | GET, POST, PUT, ... |
| `QUERY_STRING` | Current query string |
| `CONTENT_TYPE` | Request body media type |
| `CONTENT_LENGTH` | Length of request body |
| `DOCUMENT_ROOT` | Web root directory |
| `REMOTE_ADDR` | Peer IP observed by Nginx, subject to real-IP configuration |

Many Nginx distributions ship `fastcgi_params` or `fastcgi.conf` containing standard parameters. **The contents of these two files are not identical across every distribution.** Check specifically whether `SCRIPT_FILENAME` is already defined in the included file so you do not duplicate or misconfigure paths.

### 4.3. Configuring PHP-FPM with `fastcgi_pass`

Suppose the app's public root is `/srv/php-lab/public`, `index.php` exists, and PHP-FPM is configured to listen on Unix socket `/run/php/php-fpm.sock`. **This socket path is illustrative for the lab**; actual paths may be `/run/php/php8.3-fpm.sock`, `/run/php-fpm/www.sock`, or similar.

```nginx
server {
    listen 127.0.0.1:18081;
    server_name php.lab.test;
    root /srv/php-lab/public;
    index index.php;

    location / {
        try_files $uri $uri/ /index.php$is_args$args;
    }

    # Only allow executing real PHP scripts inside the public root.
    location ~ \.php$ {
        try_files $uri =404;

        include fastcgi_params;
        fastcgi_param SCRIPT_FILENAME $document_root$fastcgi_script_name;

        fastcgi_pass unix:/run/php/php-fpm.sock;
        fastcgi_connect_timeout 3s;
        fastcgi_read_timeout 30s;
    }
}
```

To observe output, create `/srv/php-lab/public/index.php` in the **lab environment**:

```php
<?php
header('Content-Type: text/plain; charset=utf-8');
echo "php-fpm working\n";
echo "method=" . $_SERVER['REQUEST_METHOD'] . "\n";
echo "path=" . $_SERVER['REQUEST_URI'] . "\n";
```

Grant appropriate read permissions for the PHP-FPM user aligned with web root configuration. **Never set overly permissive write access or place uploaded files inside directories where scripts can execute.**

Test from a client:

```bash
curl --noproxy '*' -i \
  --resolve 'php.lab.test:18081:127.0.0.1' \
  'http://php.lab.test:18081/index.php?topic=nginx'
```

Nginx receives HTTP, resolves the script path, and forwards the request **over FastCGI** to PHP-FPM. The client still receives a standard HTTP response. You cannot confirm a FastCGI listener works by running `curl http://127.0.0.1:9000/`, because curl sends HTTP rather than FastCGI records.

### 4.4. Script Forwarding Safety

Common operational issues include:

- **Wrong `SCRIPT_FILENAME`:** points to a nonexistent script, wrong root directory, or mistakes with `alias`. Results can include "Primary script unknown," 404, or 502 depending on setup.
- **Wrong socket or socket permissions:** Nginx cannot connect to PHP-FPM, commonly showing 502 with connect or permission denied errors in the error log.
- **Executing PHP on untrusted uploads:** if an uploaded URL can be executed as PHP, remote code execution risk is severe. Restrict execution locations and isolate upload directories.
- **Broken `PATH_INFO` handling:** apps may split script path from trailing path info. If using `fastcgi_split_path_info`, verify regex and URI behavior, and never pass unvalidated paths directly into `SCRIPT_FILENAME`.
- **Duplicate parameters:** including a parameter file that already sets `SCRIPT_FILENAME` and setting it again can yield unpredictable behavior. Inspect effective config via `nginx -T`.

`try_files $uri =404` in the PHP location checks that the file exists; it does not replace directory security policies or PHP-FPM hardening.

## 5. uWSGI: Distinguishing the Software Name from the uwsgi Protocol

### 5.1. WSGI, uWSGI, and uwsgi Are Not the Same

Three terms are frequently mixed up:

- **WSGI (Web Server Gateway Interface):** a Python specification defining the interface between a Python web app and a Python server; the app receives an `environ` dict and a response callback. It is a **software interface**, not a network protocol Nginx speaks directly.
- **uWSGI:** application server software that can run Python WSGI apps and expose multiple socket/protocol types.
- **uwsgi:** the **wire protocol** Nginx uses with `uwsgi_pass`. It is a dedicated binary protocol, not HTTP.

One uWSGI process can open a **uwsgi listener** or an **HTTP listener**. Choosing the right Nginx directive depends on the listener configured:

| uWSGI Configured to Listen On | Backend Protocol | Nginx Configuration |
| --- | --- | --- |
| `socket = 127.0.0.1:3031` (uwsgi mode) | uwsgi | `uwsgi_pass 127.0.0.1:3031;` |
| `http-socket = 127.0.0.1:3031` (HTTP mode) | HTTP | `proxy_pass http://127.0.0.1:3031;` |

The connection path and port can look identical; **the listener's actual protocol** dictates the config. Never assume Python automatically requires `uwsgi_pass`; Gunicorn or ASGI servers with HTTP listeners use `proxy_pass`.

### 5.2. Configuring Nginx with a uwsgi Listener

Suppose a uWSGI server is running and accepts the uwsgi protocol on `127.0.0.1:3031`:

```nginx
server {
    listen 127.0.0.1:18082;
    server_name python.lab.test;

    location / {
        include uwsgi_params;
        uwsgi_pass 127.0.0.1:3031;
        uwsgi_connect_timeout 3s;
        uwsgi_read_timeout 30s;
    }
}
```

Nginx's `uwsgi_params` file provides standard parameters (such as `REQUEST_METHOD`, `QUERY_STRING`, `PATH_INFO`, `SERVER_NAME`). If the backend needs an extra parameter:

```nginx
uwsgi_param APP_ENV lab;
```

Additional parameter directives must sit in an appropriate context compatible with existing included parameters. Never use `proxy_set_header` as a substitute for `uwsgi_param`: they belong to two different protocols.

Test HTTP from the frontend:

```bash
curl --noproxy '*' -i \
  --resolve 'python.lab.test:18082:127.0.0.1' \
  'http://python.lab.test:18082/health'
```

**Prerequisite:** the uWSGI listener on port 3031 must be running and the app must expose `/health`. Otherwise Nginx returns an upstream error. Nginx configuration does not start the uWSGI app itself.

### 5.3. Minimal WSGI Application Example

A Python WSGI file can define a callable:

```python
def application(environ, start_response):
    method = environ.get("REQUEST_METHOD", "?")
    path = environ.get("PATH_INFO", "/")
    body = (method + " " + path + "\n").encode("utf-8")

    start_response("200 OK", [
        ("Content-Type", "text/plain; charset=utf-8"),
        ("Content-Length", str(len(body)))
    ])
    return [body]
```

uWSGI can serve that callable over a uwsgi listener, provided Python plugin support and matching options are installed:

```bash
uwsgi --socket 127.0.0.1:3031 \
  --wsgi-file app.py --callable application \
  --master --processes 1
```

This is a lab command; it may require installing uWSGI and its Python plugin. Production needs a service manager, dedicated user permissions, signal handling, logging, and resource limits. If switched to `--http-socket 127.0.0.1:3031`, **you must switch Nginx to HTTP `proxy_pass`**, not keep `uwsgi_pass`.

### 5.4. When Should You Choose uwsgi?

Choose `uwsgi_pass` when the backend **explicitly exposes the uwsgi protocol** and is operated around it. When an HTTP backend is available, `proxy_pass` is more direct and easier to test independently. When deploying ASGI applications (such as apps needing WebSocket), do not assume the uwsgi protocol is appropriate; verify server/framework support and the actual listener protocol.

## 6. SCGI: Another Protocol for Passing CGI Parameters

### 6.1. How Does SCGI Work?

**SCGI (Simple Common Gateway Interface)** passes CGI environment variables and request bodies to a long-running application server. Parameters are encoded as **netstrings**, and the backend server must understand SCGI framing. It is uncommon in newer web stacks yet still present in certain applications and legacy integrations.

With SCGI, Nginx **does not** send an HTTP request line like `GET / HTTP/1.1` to the upstream. It packs metadata per SCGI, forwards the body, and waits for the SCGI server's response.

```text
HTTP Client
     |
     v
   Nginx
     |
     | SCGI: CGI parameters + request body
     v
SCGI backend :4000
```

### 6.2. Sample Configuration

Suppose a backend actually speaking SCGI listens on `127.0.0.1:4000`:

```nginx
server {
    listen 127.0.0.1:18083;
    server_name scgi.lab.test;

    location / {
        include scgi_params;
        scgi_pass 127.0.0.1:4000;
        scgi_connect_timeout 3s;
        scgi_read_timeout 30s;
    }
}
```

`scgi_params` must supply variables the backend expects, typically `REQUEST_METHOD`, `QUERY_STRING`, `CONTENT_LENGTH`, and the `SCGI=1` marker. On some systems, the include file may differ or be absent; check actual included configs before use. If the backend needs a custom parameter:

```nginx
scgi_param APP_ENV lab;
```

Add parameters in the same context holding required SCGI params; do not accidentally drop mandatory ones. This example **does not install an SCGI backend**. Without an SCGI listener on port 4000, requests to Nginx fail even when `scgi_pass` syntax is valid.

Test from the client through Nginx:

```bash
curl --noproxy '*' -i \
  --resolve 'scgi.lab.test:18083:127.0.0.1' \
  'http://scgi.lab.test:18083/health'
```

`curl http://127.0.0.1:4000/` is not a valid test of an SCGI listener. Use a dedicated SCGI client/tool or real SCGI server to test that listener directly.

### 6.3. Choosing SCGI in New Projects

SCGI is normally chosen due to an **existing application's protocol contract**. If writing a new backend and HTTP meets your needs, an HTTP upstream is easier to deploy, observe, test, and integrate with standard tooling. You cannot switch an SCGI backend to `proxy_pass` merely by changing one line in Nginx; the application itself must expose an HTTP listener first.

## 7. Directives with Parallel Roles Yet Different Names and Semantics

Four Nginx modules share parallel directive concepts, yet **do not share prefixes**. Examples:

| Need | HTTP | FastCGI | uwsgi | SCGI |
| --- | --- | --- | --- | --- |
| Forward to backend | `proxy_pass` | `fastcgi_pass` | `uwsgi_pass` | `scgi_pass` |
| Add metadata/parameter | `proxy_set_header` | `fastcgi_param` | `uwsgi_param` | `scgi_param` |
| Connect timeout | `proxy_connect_timeout` | `fastcgi_connect_timeout` | `uwsgi_connect_timeout` | `scgi_connect_timeout` |
| Upstream read timeout | `proxy_read_timeout` | `fastcgi_read_timeout` | `uwsgi_read_timeout` | `scgi_read_timeout` |
| Upstream send timeout | `proxy_send_timeout` | `fastcgi_send_timeout` | `uwsgi_send_timeout` | `scgi_send_timeout` |
| Response buffering | `proxy_buffering` | `fastcgi_buffering` | `uwsgi_buffering` | `scgi_buffering` |

"Send" and "read" timeouts normally cap the interval between consecutive write/read operations, **not total request duration**. Setting `*_read_timeout 30s` will not terminate a request at 30 seconds if the upstream keeps streaming data steadily.

### 7.1. Parameters Are Not Regular HTTP Headers

In HTTP, Nginx sets or alters headers such as:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

In FastCGI, uwsgi, and SCGI, the backend typically receives metadata as **protocol parameters / environment variables**, such as:

```nginx
fastcgi_param REQUEST_METHOD $request_method;
uwsgi_param REQUEST_METHOD $request_method;
scgi_param REQUEST_METHOD $request_method;
```

These three lines illustrate **three separate backend contexts**; never combine them into one location for a single request. `fastcgi_params`, `uwsgi_params`, and `scgi_params` usually supply baseline parameters. Always verify file existence, required variables, and each module's override/inheritance rules.

Applications reading `HTTP_X_FORWARDED_FOR` or similar variables must evaluate IP chains according to **trusted proxies**. Client-supplied headers/parameters can be forged; relying directly on self-reported values for authorization or true client IP is unsafe.

### 7.2. URIs and Scripts: Two Different Mechanisms

With `proxy_pass`, the common pitfall is **the URI part after the upstream** and `location` prefix. With FastCGI executing scripts, the common pitfall is **mapping the client URI to `SCRIPT_FILENAME`, `SCRIPT_NAME`, and possibly `PATH_INFO`**.

For uwsgi/SCGI, backends commonly rely on `PATH_INFO`, `SCRIPT_NAME`, and `QUERY_STRING` per application contract. Do not apply `proxy_pass http://backend/` URI prefix replacement habits to `uwsgi_pass` or `scgi_pass`.

### 7.3. `upstream` Works Across Protocols

`upstream` defines a group of backend addresses in the `http` context, while the consuming directive must still match the backend's protocol:

```nginx
upstream php_pool {
    server unix:/run/php/php-fpm.sock;
}

# Inside the matching PHP location:
fastcgi_pass php_pool;
```

This **illustrates two contexts**: `upstream` belongs to `http`, whereas `fastcgi_pass` belongs inside an appropriate location/handler with complete FastCGI parameters. A multi-backend group can share load balancing, provided all group members speak the exact protocol of the `*_pass` directive.

## 8. Unix Sockets, TCP, and TLS

### 8.1. Two Upstream Address Styles

TCP endpoints:

```nginx
proxy_pass   http://127.0.0.1:3000;
fastcgi_pass 127.0.0.1:9000;
uwsgi_pass   127.0.0.1:3031;
scgi_pass    127.0.0.1:4000;
```

Or Unix sockets when processes share a host:

```nginx
fastcgi_pass unix:/run/php/php-fpm.sock;
uwsgi_pass   unix:/run/uwsgi/app.sock;
scgi_pass    unix:/run/scgi/app.sock;
```

Each line illustrates a **separate location type**; addresses/sockets must match what the backend actually exposes. Socket paths in documentation do not mean those files exist automatically.

**TCP** works easily across hosts/containers; **Unix sockets** are convenient on the same host without opening TCP ports. Unix sockets depend on path and filesystem/socket permissions; permission errors yield 502 even while the backend runs.

### 8.2. HTTPS to Nginx Does Not Change the Upstream Protocol

```text
Client -- HTTPS --> Nginx -- FastCGI --> PHP-FPM
Client -- HTTPS --> Nginx -- uwsgi ---> uWSGI server
Client -- HTTPS --> Nginx -- HTTP ----> HTTP backend
```

Client-side TLS can terminate at Nginx. The Nginx → backend hop must reside in a trusted zone and be protected accordingly. For HTTP upstreams, when encryption and verification are needed you can use `proxy_pass https://...` with certificate verification settings. **You cannot turn a FastCGI/uwsgi/SCGI listener into an HTTPS HTTP server merely by switching `*_pass` to `proxy_pass https://...`**: the backend must expose a listener for the new protocol.

When encrypting a non-HTTP protocol across untrusted networks, use transport security compatible with the protocol, infrastructure, and deployed version; do not assume all modules offer the exact TLS directives of the HTTP proxy module.

## 9. Verifying the Correct Protocol on a Real Machine

### 9.1. Inspecting Nginx Configuration and Modules

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

- `nginx -v`: version.
- `nginx -V`: compile flags, built-in modules, and build info; dynamic modules may need explicit loading.
- `nginx -t`: checks syntax and access to required resources.
- `nginx -T`: prints merged Nginx config across included files.

If `unknown directive "uwsgi_pass"` or another module error appears, inspect the Nginx build, installed module packages, and module loading. If `include uwsgi_params` fails to find the file, verify config/include paths in your package rather than swapping in a parameter file from another protocol.

### 9.2. Identifying the Backend's Actual Listener

Linux commands:

```bash
sudo ss -lntp
sudo ss -xlpn
```

These display listening TCP sockets and Unix sockets. Match them against backend configuration:

- `127.0.0.1:3000` from an HTTP app → `proxy_pass http://127.0.0.1:3000;`.
- PHP-FPM FastCGI listener → `fastcgi_pass` targeting that TCP port or Unix socket.
- uWSGI `socket` listener → `uwsgi_pass`; uWSGI `http-socket` → `proxy_pass`.
- SCGI listener → `scgi_pass`.

**Port numbers alone never identify the protocol.** Port 9000 or 3031 can be configured by an app for any listener. Inspect backend configuration and startup logs to be sure.

### 9.3. Using `curl` in the Right Place

Standard curl can call **Nginx over HTTP**, or call an **HTTP backend** directly. It cannot speak FastCGI, uwsgi, or SCGI merely by changing the URL.

Example:

```bash
curl --noproxy '*' -i \
  --resolve 'php.lab.test:18081:127.0.0.1' \
  'http://php.lab.test:18081/index.php'
```

This command works because **Nginx receives HTTP from curl**, then speaks `fastcgi_pass` to PHP-FPM. If the backend does not speak HTTP, never use `curl http://backend-socket:port` to claim the backend is broken.

To test non-HTTP backends directly, use protocol-specific tools or check service status, sockets, and runtime logs: for PHP-FPM, check service status, socket, and pool logs; for uWSGI/SCGI, inspect server logs and test with matching protocol tools.

## 10. Troubleshooting Protocol Misconfigurations

A reliable workflow separates **connectivity**, **protocol**, **parameters**, and **application**.

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| HTTP 502 when backend is down | Connection refused or Unix socket missing | `ss -lntp`, `ss -xlpn`, backend logs, and Nginx error log |
| HTTP 502 with `permission denied` | Nginx cannot access Unix socket | Socket and parent directory owner/group/mode; OS security policy |
| HTTP 502 / upstream sent invalid header | Wrong protocol chosen, backend sent malformed framing, or closed early | Compare listener protocol against `*_pass`, check error log |
| HTTP 504 | Nginx waited past connect or read timeout | Check `*_connect_timeout` and `*_read_timeout`, latency logs |
| PHP returns `Primary script unknown` or 404 | Wrong `SCRIPT_FILENAME`, missing script | Check `root`, `fastcgi_script_name`, actual file, PHP-FPM logs |
| HTTP backend sees wrong path | Wrong trailing `/` in `proxy_pass` or rewrite | Echo/log request URI at backend, compare with `location` |
| uWSGI backend ignores requests | Used `uwsgi_pass` against HTTP listener or vice versa | Check `socket` vs. `http-socket` and uWSGI logs |
| SCGI errors despite open TCP port | Backend does not speak SCGI or missing params | Verify listener protocol and `scgi_params` |
| Wrong IP/host headers | Missing forwarded headers/params or upstream proxy in front | Check metadata received by backend and trusted proxy list |
| 404/403 from application | Missing route or app denial | App logs and upstream logs; do not reflexively blame Nginx |

### 10.1. Shared Upstream Logging and Telemetry

Define a shared log format in the **`http` context**:

```nginx
log_format upstream_lab
    'host=$host request="$request" status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';
```

Use it inside `server` or `location`:

```nginx
access_log /var/log/nginx/upstream-lab-access.log upstream_lab;
```

`$upstream_addr`, `$upstream_status`, and `$upstream_response_time` apply across multiple upstream types; they show which address Nginx called, what status came back, and how long it took. When a request does not hit a backend, upstream fields may show `-`.

Inspect errors:

```bash
sudo tail -n 100 /var/log/nginx/error.log
sudo journalctl -u nginx -n 100 --no-pager
```

Log paths vary by distribution. Never enable sensitive cookie/token logging merely to debug protocols. `nginx -T` output can also contain secrets; redact before sharing.

### 10.2. Six-Step Diagnostic Sequence

1. **Identify the listener:** which IP/port or Unix socket does the app listen on? Which protocol does it speak?
2. **Check liveness:** is the process running, is the socket open, and does Nginx have permission to connect?
3. **Match the directive:** HTTP ↔ `proxy_pass`; FastCGI ↔ `fastcgi_pass`; uwsgi ↔ `uwsgi_pass`; SCGI ↔ `scgi_pass`.
4. **Check parameters:** for HTTP check Host, method, URI, and headers; for FastCGI/uWSGI/SCGI check included params, `SCRIPT_FILENAME`, or `PATH_INFO` where applicable.
5. **Inspect responses:** `curl -i` to Nginx, correlate 4xx/5xx codes across access/error logs and app logs.
6. **Isolate timeouts or app logic:** once connectivity and protocol are verified, check backend speed, routes, file permissions, and application policy.

Never "fix" 502 by raising timeouts when the backend speaks the wrong protocol: a larger timeout cannot turn HTTP into FastCGI or vice versa.

## 11. Comparative Practice Exercises

### Exercise 1 — Identify Protocol from Description

For each scenario, choose the directive and explain why:

| Scenario | Appropriate Directive |
| --- | --- |
| Node.js opens HTTP on TCP 3000 | `proxy_pass http://127.0.0.1:3000;` |
| PHP-FPM opens FastCGI on a Unix socket | `fastcgi_pass unix:/socket-path;` |
| uWSGI opens `--socket 127.0.0.1:3031` | `uwsgi_pass 127.0.0.1:3031;` |
| uWSGI opens `--http-socket 127.0.0.1:3031` | `proxy_pass http://127.0.0.1:3031;` |
| Legacy app exposes an SCGI listener on port 4000 | `scgi_pass 127.0.0.1:4000;` |

Explain why knowing only the programming language or framework is insufficient to choose the protocol.

### Exercise 2 — Running an HTTP Proxy

Using an HTTP backend on port 3000, build a virtual host on port 18080 following Section 3, run `nginx -t`, reload, and `curl --resolve` against Nginx. Compare the path sent by the client with the path received by the backend. Then switch `proxy_pass` to include `/` inside `location /api/` and observe which path the backend receives.

### Exercise 3 — PHP-FPM and FastCGI

If PHP-FPM is available in your environment, locate the real socket path, index script, and Nginx params file. Send a request via `php.lab.test:18081`, recording status and output. On a **lab host**, deliberately configure an incorrect socket path and read the error log, then restore the correct path. Distinguish a "missing socket" error from "Primary script unknown."

### Exercise 4 — uWSGI with Two Listener Types

If uWSGI and a Python WSGI app are available, run a uwsgi listener and confirm `uwsgi_pass` succeeds. Next, run an HTTP listener on another port and switch Nginx to `proxy_pass`. Record why crossing the two directives causes 502 even though TCP connects.

### Exercise 5 — SCGI Per Backend Contract

If an SCGI server is available, verify `SCGI=1`, `CONTENT_LENGTH`, and required backend parameters; configure `scgi_pass` and test via Nginx. If no SCGI server is available in the lab, analyze configuration and diagnostic workflow only; do not fake success with an HTTP server.

### Acceptance Matrix

| Evidence | Expected |
| --- | --- |
| `nginx -t` check | PASS on a host with matching includes and listeners |
| Explanation | Distinguishes client-side protocol from upstream protocol |
| Protocol selection | Picks right directive for HTTP, FastCGI, uwsgi, SCGI |
| Request payload | Explains HTTP headers vs. CGI/uwsgi/SCGI parameters |
| URI and scripts | Distinguishes `proxy_pass` URI from FastCGI `SCRIPT_FILENAME` |
| Verification | Knows when direct `curl` to backend is valid |
| Error handling | Separates wrong socket, wrong protocol, wrong params, and timeouts |
| Operations | Includes logs/statuses and rollback steps for test config |

## 12. Takeaways and References

Whenever preparing a new `location`, ask: **"Which protocol does the backend listen for?"** From that answer, pick the corresponding `*_pass`, `*_param` / `*_set_header`, and `*_timeout` directives. Only then verify paths, headers/parameters, socket permissions, and upstream policies.

An HTTP-speaking app can be queried directly with curl. PHP-FPM/FastCGI, uwsgi, and SCGI require Nginx or tools speaking their native protocols. When scaling across multiple backends, `upstream` and load balancing share the same address-management model, yet **each path must still match the backend's protocol**.

Official documentation for syntax and edge cases:

- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_pass` and HTTP headers.
- [NGINX HTTP FastCGI Module](https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html) — `fastcgi_pass`, `fastcgi_param`, FastCGI response handling.
- [NGINX HTTP uWSGI Module](https://nginx.org/en/docs/http/ngx_http_uwsgi_module.html) — `uwsgi_pass` and `uwsgi_param`.
- [NGINX HTTP SCGI Module](https://nginx.org/en/docs/http/ngx_http_scgi_module.html) — `scgi_pass` and `scgi_param`.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) — defining backend groups.
