# Named Locations and Internal Handling Transfer

## 1. Scenario: When Nginx Needs to Transfer to Another Handler

Nginx acting as a web server and reverse proxy normally receives a request in a `server` block, finds a matching `location`, and begins processing. Sometimes, however, the initial handling yields no result:

- Nginx looks for a static file and **does not find it**: it needs to transfer the request to a backend application.
- A new backend returns **404**: it needs to try a legacy system holding part of the resources.
- A request hits an upstream error: Nginx needs to return a maintenance page.
- A backend has authenticated the user and wants Nginx to serve a private file via an internal-only URI.

To express this transfer of processing, Nginx provides **internal redirects** and a special `location` type called a **named location**, declared with a name starting with `@`.

Example:

~~~nginx
server {
    listen 8080;
    server_name lab.example.test;
    root /srv/www/site;

    location / {
        try_files $uri $uri/ @app;
    }

    location @app {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

With `GET /catalog/42`, Nginx checks whether the corresponding path has a file or directory in `/srv/www/site`. If not, `try_files` transfers handling **internally within Nginx** to `location @app`, where the request is proxied to the application on port 3000. The browser still requests `/catalog/42`; it does not receive an HTTP 301/302 response simply because Nginx chose `@app`.

This lesson belongs to the **Location** chapter of the **NETWORK_PROXY_NGINX** module. Understanding named locations properly helps design virtual hosts, URI routing, reverse proxies, and upstreams, while avoiding bugs when integrating caching, TLS/HTTPS, WebSocket, gRPC, access control, rate limiting, logging, and backend diagnostics.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **initial location selection**, **internal redirect to a URI**, and **internal redirect to a named location**.
2. Explain `location @name` syntax, valid scope, and why clients cannot call it directly like a URL.
3. Use `try_files` and `error_page` to transfer handling to a named location under clear conditions.
4. Place `proxy_pass` properly inside a named location, especially the rule of **not appending a URI part** to the proxy target.
5. Evaluate status codes, HTTP methods, URIs, headers, internal access, and loop risks during transfer of handling.
6. Use `curl`, access logs, and error logs to verify which branch a request follows.

## 2. What Is a Named Location?

A named location is a location named with an `@` prefix:

~~~nginx
location @fallback {
    proxy_pass http://127.0.0.1:3000;
}
~~~

The name `@fallback` is an **internal label inside the Nginx configuration**, not a web path. It does not match request URIs by prefix, exact match, or regular expression rules like normal locations.

Comparison:

| Syntax | Meaning | Can a Client Select It Directly via URL? |
| --- | --- | --- |
| `location /images/ { ... }` | Matches URI prefix. | Yes, when the request URI matches and the location is selected. |
| `location = /health { ... }` | Matches URI `/health` exactly. | Yes. |
| `location ~ \.php$ { ... }` | Matches URI via regular expression. | Yes, if priority rules are satisfied. |
| `location ^~ /assets/ { ... }` | Prefix prioritized under `^~` rules to skip regex search when it is the longest matching prefix. | Yes. |
| `location @fallback { ... }` | Internal destination invoked by name. | **No**; only via supported internal transfer mechanisms. |

For example, an external request `GET /@fallback` **does not automatically enter** `location @fallback`. It is an ordinary request URI; Nginx can handle it via `location /`, another location, or return an error depending on configuration.

### Declaration Placement

Named locations are typically declared **directly inside an HTTP `server` block**, at the same level as other locations:

~~~nginx
server {
    listen 8080;
    server_name example.test;

    location / {
        try_files $uri @backend;
    }

    location @backend {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Do not declare `location @backend` in the `http` context outside `server`; also do not nest it inside another `location /`. This name is scoped to the server block containing it; do not assume other virtual hosts share a named location just because the name is identical.

`location @backend` can be placed before or after the location invoking it; what matters is that the final configuration is valid and references the exact name.

### What Problem Do Named Locations Solve?

A named location represents **a fallback or internal processing branch**. Instead of inventing a fake URL like `/_fallback` and letting Nginx run another location-matching pass, you define a meaningful name such as `@app`, `@legacy`, or `@maintenance`.

This is very useful when you want to preserve the current request context, apply a consistent set of directives, and avoid exposing a dedicated entry point for fallback logic.

## 3. How Does an Internal Redirect Differ from an External Redirect?

Both may be called "redirects," yet their effect on the client is very different.

~~~mermaid
flowchart LR
    C["Client: GET /orders/42"] --> N["Nginx: location /"]
    N -->|"try_files fails"| T["Internal transfer\nlocation @app"]
    T --> B["Backend"]
    B -->|"200 JSON"| N2["Nginx"]
    N2 -->|"HTTP 200 for /orders/42"| C
~~~

In the diagram above, the client does not see a new URL navigation step. An internal redirect is a **server-side** decision to continue processing the same request.

With an external redirect, Nginx returns a redirect status code and a `Location` header so the **client sends a new request itself**:

~~~nginx
location = /old-page {
    return 301 /new-page;
}
~~~

The client may receive:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new-page
~~~

| Criterion | Internal Redirect | External Redirect |
| --- | --- | --- |
| Who performs the redirect? | Nginx during request processing. | The client after receiving the HTTP redirect. |
| Requires a new HTTP request from the client? | No. | Usually yes, if the client follows `Location`. |
| URL displayed in browser | Normally unchanged. | Can change to the new URL. |
| Intermediate HTTP 301/302/307/308 status | Not generated automatically by internal transfer. | Yes; status and `Location` tell client to switch target. |
| Destination | Internal URI or named location. | A URI/URL that the client can request. |
| Example | `try_files $uri @app;`, `error_page 404 = @backup;` | `return 301 https://example.com$request_uri;` |

A **`proxy_pass`** also does not mean internal redirect: it opens or reuses a connection from Nginx to an upstream to forward the request. In the first example, **`try_files`** causes the internal transfer; **`proxy_pass`** inside `@app` actually proxies to the backend.

## 4. Two Kinds of Internal Redirect: to a URI and to a Named Location

Consider three handling options when a file is not found:

~~~nginx
# Option A: if not found, return an error.
location /a/ {
    try_files $uri =404;
}

# Option B: if not found, transfer to URI /index.html.
location /b/ {
    try_files $uri /index.html;
}

# Option C: if not found, transfer to named location @app.
location /c/ {
    try_files $uri @app;
}

location @app {
    proxy_pass http://127.0.0.1:3000;
}
~~~

In option **A**, Nginx attempts to find the file and returns 404 if absent, unless another error-handling mechanism is configured.

In option **B**, the final parameter is the **URI** `/index.html`. When earlier paths do not exist, Nginx performs an internal redirect to this URI and **selects the corresponding location** to continue processing. An exact `location = /index.html` or another location may be selected.

In option **C**, the final parameter is the **name** `@app`. Nginx jumps directly into the corresponding named location without **needing a new URI-based location selection pass** for this transfer step.

### Comparison Table

| Final Parameter of `try_files` | What Happens When File Not Found | Impact on Location Selection |
| --- | --- | --- |
| `=404` | Returns error code 404 (or handled via error page config). | Does not select a named location just because a name exists. |
| `/index.html` | Internal redirect to URI `/index.html`. | Runs location selection for the new URI. |
| `@app` | Internal redirect to named location `@app`. | Jumps straight into the named location. |

Note: in `try_files`, parameters **before the last parameter** are interpreted as paths/resources to check; only the final parameter is the fallback target in the form of a URI, named location, or status code. Those paths are checked based on the active `root` or `alias` configuration.

### What Happens When the File Is Found?

Example:

~~~nginx
root /srv/www/public;

location / {
    try_files $uri $uri/ @app;
}
~~~

If the file exists, `try_files` picks the corresponding resource and Nginx continues processing in the current context under applicable rules. Selecting a directory can trigger the `index` module and a subsequent internal redirect to the index file; therefore, do not conclude that every request finding `$uri/` finishes inside the same location without further steps.

If neither a matching file **nor** directory exists, Nginx uses `@app`.

## 5. `try_files` with Named Location: Prefer Static Resources, Fall Back to App

Common pattern for an application with both static files and dynamic routes:

~~~nginx
upstream web_app {
    server 127.0.0.1:3000;
}

server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    root /srv/www/app-public;
    index index.html;

    location / {
        try_files $uri $uri/ @app_backend;
    }

    location @app_backend {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://web_app;
    }
}
~~~

The `upstream` block must be in the `http` context. The `server` block also sits inside `http` and can be placed in a `*.conf` file included in that context.

### Illustrative Processing Flow

Suppose `/srv/www/app-public` contains `styles.css` and `index.html`, and the backend handles `/products/42`:

| Request | Check via `try_files` | Result |
| --- | --- | --- |
| `GET /styles.css` | File `/srv/www/app-public/styles.css` exists. | Nginx returns the file directly. |
| `GET /products/42` | No matching file/directory. | Internal transfer to `@app_backend`, then proxied to app. |
| `GET /` | Root directory may exist. | May continue via `index` to handle `/index.html`; does not necessarily hit `@app_backend`. |
| `GET /unknown.png` | If no matching file exists. | Can also reach the backend; this policy should be evaluated. |

**Easily overlooked point:** with the configuration above, a missing asset like `/unknown.png` can be forwarded to the backend. If the application returns a 200 HTML page for every nonexistent route, the client could receive HTML instead of 404 for an image or JavaScript file.

To ensure required assets return 404 when absent, add a dedicated policy:

~~~nginx
location ~* \.(?:css|js|png|jpg|jpeg|svg|ico)$ {
    try_files $uri =404;
}
~~~

This regex location is only an example. It is matched according to Nginx's location priority mechanism, so examine `^~` prefix locations, other regexes, and real URL rules before applying it. Do not assume every file with a similar extension is a public static asset.

### Changing One Trailing Character in `proxy_pass` Can Break the Config

**Correct inside a named location:**

~~~nginx
location @app_backend {
    proxy_pass http://web_app;
}
~~~

**Wrong inside a named location:**

~~~nginx
location @app_backend {
    proxy_pass http://web_app/;
}
~~~

The trailing `/` in the second example introduces a **URI part** in `proxy_pass`. Nginx does not allow `proxy_pass` to have a URI part inside a **named location**, because there is no location URI prefix segment there to replace in the standard way. `nginx -t` may report an error such as: `"proxy_pass" cannot have URI part in location given by regular expression, or inside named location...`

Remember the distinction:

- `proxy_pass http://web_app;`: no URI part attached, valid inside a named location.
- `proxy_pass http://web_app/;`: has URI part `/`, **not allowed** inside a named location.
- A normal `location /api/` can use either form (with or without URI), though path mapping differs between the two.

If the backend needs the `/api/` prefix stripped or a URI normalized, design explicit URI rules in a normal location or use an appropriate rewrite mechanism and test real requests. Do not try to fix it by adding `/` to `proxy_pass` inside a named location.

## 6. `error_page` Transferring to a Named Location: Error-Driven Fallback

`try_files` picks a fallback branch based on **files/directories**. `error_page` lets you pick a handling branch based on the **HTTP status** generated by Nginx or a module.

A common scenario: a new API version does not know about certain old resources, so Nginx tries the legacy system upon receiving 404.

~~~nginx
upstream api_new {
    server 127.0.0.1:4000;
}

upstream api_legacy {
    server 127.0.0.1:4001;
}

server {
    listen 127.0.0.1:8080;
    server_name api.example.test;

    location /v1/ {
        proxy_pass http://api_new;

        # Allow Nginx to process eligible statuses from upstream.
        proxy_intercept_errors on;
        error_page 404 = @legacy;
    }

    location @legacy {
        proxy_set_header Host $host;
        proxy_pass http://api_legacy;
    }
}
~~~

When backend `api_new` returns 404 for `GET /v1/old-item` and `proxy_intercept_errors on` is active, Nginx can use `error_page` to transfer handling internally to `@legacy`. The named location calls the legacy app to obtain an alternate response. If the legacy app returns 200, the client can receive 200; if the legacy app returns 404, the client receives the corresponding configured error.

~~~mermaid
flowchart TD
    R["GET /v1/old-item"] --> L["location /v1/"]
    L --> N["proxy_pass api_new"]
    N --> S{"Upstream status?"}
    S -->|"200"| OK["Return response to client"]
    S -->|"404, intercepted"| E["error_page 404 = @legacy"]
    E --> NL["location @legacy"]
    NL --> OL["proxy_pass api_legacy"]
    OL --> OUT["Return fallback branch status/response"]
    S -->|"Other error"| DEF["Handle per existing error policy"]
~~~

### Why Is the `=` Sign Needed?

Syntax:

~~~nginx
error_page 404 = @legacy;
~~~

This tells Nginx to use **the status decided by the new processing branch**, instead of retaining the original error status by default. When `@legacy` proxies and the legacy backend returns 200, Nginx can return 200. When that branch returns 404 or 503, the client can receive that exact status.

Compare alongside:

~~~nginx
error_page 404 /404.html;
~~~

This uses an internal URI to display error content and normally keeps the 404 status. Forms like `error_page ... =200 ...` can set a specific status code; do not confuse those with jumping to a named location.

### Distinguishing Errors Generated by Nginx from Errors Returned by Upstream

If Nginx **itself generates** an error response such as 502 because connecting to the backend failed, `error_page` can handle it per configuration. However, for Nginx to **intercept and handle** HTTP error responses coming from an upstream rather than forwarding them straight to the client, HTTP proxying usually requires enabling:

~~~nginx
proxy_intercept_errors on;
~~~

This directive allows processing eligible upstream responses (status 300 and above) via `error_page`, if configured. Without it, a 404 returned by upstream is normally forwarded directly to the client and the `@legacy` branch may never execute.

**Caution with side-effect methods:** the pattern of trying a new API then falling back to an old API fits read requests like GET/HEAD best. For POST, PATCH, or other operations with side effects, trying two backends can cause duplicate processing or inconsistency. Receiving a 404 does not always mean zero side effects occurred. Routing design and idempotency must be addressed before enabling automatic fallback for write methods.

## 7. Transferring Handling to a Maintenance Page or Error Handler

A reverse-proxy system may need to return a clear 503 status when the backend is unavailable:

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_intercept_errors on;
        error_page 502 503 504 = @maintenance;
    }

    location @maintenance {
        default_type text/plain;
        add_header Cache-Control "no-store" always;
        return 503 "Service temporarily unavailable\n";
    }
}
~~~

In this example, if a request produces an eligible error, Nginx transfers to the named location `@maintenance` to emit an intentional 503 response body. Do not return **200 OK** for a severe backend failure merely to display a maintenance page; doing so misleads clients, monitors, and caches about service health.

Distinguish two recovery mechanisms:

| Mechanism | Goal | Example |
| --- | --- | --- |
| `proxy_next_upstream` | Retry with **another backend in the upstream group** when configured conditions allow. | One API replica drops its connection. |
| `error_page ... = @maintenance` | Handle an error response using a **dedicated internal branch** after the error has been generated/intercepted. | Return a maintenance page or status. |

`proxy_next_upstream` does not mean every request, every status, and every request body can be retried safely. Retrying depends on conditions, retry counts, timeouts, how the request is sent, and tolerance for duplicate execution. Named locations also do not automatically provide health checks or load balancing.

## 8. URI, HTTP Method, and Request Variables During Internal Redirects

This is one of the sections to read carefully when debugging.

### `$request_uri` and `$uri`

In Nginx:

- `$request_uri` usually represents the original request URI sent by the client, **including the query string**.
- `$uri` is the current normalized URI processed by Nginx, **excluding the query string**; it can change due to rewrites or internal redirects to another URI.
- `$args` contains the current query string; it can change if configuration modifies parameters.

Suppose a client sends:

~~~http
GET /articles/42?lang=vi HTTP/1.1
Host: app.example.test
~~~

Without rewrites, we typically observe:

~~~text
$request_uri = /articles/42?lang=vi
$uri         = /articles/42
$args        = lang=vi
~~~

If `try_files` transfers to `@app`, this named branch is selected **without relying on a new URI like `/fallback`**. In the basic case without rewrites, Nginx still processes the original request path when `proxy_pass` has no URI part. If configuration previously rewrote the URI, the URI sent upstream may differ and must be checked against actual `proxy_pass` behavior.

If `try_files` transfers to `/index.html`, Nginx performs an internal redirect to the **new URI** and searches for a location again. Then `$uri` can become `/index.html`, while `$request_uri` still shows the original request.

### Named Location and HTTP Method

An important nuance of `error_page`:

- When handling an error using a **regular URI** in `error_page`, Nginx changes the request method to **GET** for methods other than GET and HEAD.
- When transferring to a **named location** such as `@fallback` via `error_page`, Nginx **does not automatically change the method and URI** in that way.

Compare two patterns:

~~~nginx
# Transfers to a URI; triggers error_page's method-changing behavior.
error_page 404 /fallback.html;

# Transfers to a named location; the request's method/URI are not changed
# solely by this error_page step.
error_page 404 = @fallback;
~~~

This matters greatly for POST/PUT: a named location does not automatically convert a request with side effects into a GET, so if it proxies to another backend, that backend can still receive the original method. That is why fallback safety must be reviewed to prevent executing writes twice.

**Do not generalize** `error_page`'s method-changing rule to all Nginx internal redirect mechanisms; each directive has its own semantics. To know for sure which method and URI the upstream receives, observe backend logs or build an echo endpoint in a lab environment.

## 9. Is a Named Location the Same as an `internal` Location?

Nginx has both named location syntax and the `internal` directive. Both relate to internal handling, yet they **differ**.

### Named Location: Invoked by Name

~~~nginx
location @backend {
    proxy_pass http://127.0.0.1:3000;
}
~~~

`@backend` is not selectable directly by an external URL. It is a target for internal redirect mechanisms that support named locations.

### URI Location with `internal`: Still Has a URI Path

~~~nginx
location /_protected_files/ {
    internal;
    alias /srv/private-files/;
}
~~~

Here `/_protected_files/report.pdf` is **a concrete URI**, yet the `internal` directive prevents external clients from accessing that location directly. Nginx can serve that URI when an authorized internal redirect occurs, such as from an `X-Accel-Redirect` header returned by a backend after performing authentication.

Sequence diagram illustrating the authorization flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Auth Backend
    C->>N: GET /download/42
    N->>A: Proxy request
    A-->>N: X-Accel-Redirect: /_protected_files/42.pdf
    N->>N: Internal redirect to internal URI
    N-->>C: File contents if eligible and properly configured
~~~

The backend must return `X-Accel-Redirect` only after confirming the request is authorized to download; Nginx must enforce filesystem permissions and proper path protection. Do not treat a "hidden" path name as an authentication mechanism.

Comparison:

| Feature | `location @backend` | `location /_protected_files/ { internal; }` |
| --- | --- | --- |
| Identifier | Internal name `@backend`. | URI prefix `/_protected_files/`. |
| Matches external URLs? | No. | Can match the URI, but Nginx blocks external requests due to `internal`. |
| Typical callers | `try_files`, `error_page`. | Internal redirects to a URI, e.g., `X-Accel-Redirect`, `error_page`. |
| `proxy_pass` with target URI part? | Not allowed inside a named location. | Depends on location type/other conditions; regular URI prefixes have their own rules. |
| Typical use case | Fallback to backend or error handler. | Files/resources served only after internal processing. |

Do not assume transferring a request to another location **automatically preserves security policies**. Access control, rate limiting, authentication, and header inheritance depend on the location actually handling the request. Check directives along the path to the named location and backend endpoint.

## 10. `rewrite`, `return`, and Internal Redirects: Choosing the Right Tool

Nginx provides multiple ways to alter the processing path:

| Tool | Primary Role | Example |
| --- | --- | --- |
| `try_files` | Checks existence of files/directories; on miss uses URI, named location, or status code. | `try_files $uri $uri/ @app;` |
| `error_page` | Handles by error status; can transfer internally to a URI or named location. | `error_page 404 = @legacy;` |
| `rewrite ... last` | Replaces URI and starts a new location search pass for the rewritten URI. | `rewrite ^/old/(.*)$ /new/$1 last;` |
| `rewrite ... break` | Replaces URI yet continues processing in the current location per rewrite rules. | `rewrite ^/api/(.*)$ /$1 break;` |
| `return 301 ...` | Sends a redirect response to the client. | `return 301 https://example.test$request_uri;` |
| `proxy_pass` | Forwards HTTP request to an upstream. | `proxy_pass http://app_backend;` |
| `X-Accel-Redirect` | Header from backend asking Nginx to handle an internal URI. | `X-Accel-Redirect: /_private/report.pdf` |

Several techniques above involve the word "redirect," yet **they are not freely interchangeable**. For instance, `rewrite ... last` searches for a location by a new URI; it is not the normal way to "call `@backend` directly." To jump to a named location when a file is missing, use `try_files ... @backend`; when an error status matches, use `error_page ... = @backend`.

### Internal Redirect Loops

If a configuration keeps changing URIs or handling errors repeatedly without a stopping condition, Nginx can detect an **internal redirection cycle** and return 500. Nginx caps the number of internal redirects per request to prevent infinite loops.

A conceptual bug example:

~~~nginx
location / {
    try_files $uri /index.html;
}

location = /index.html {
    # Illustrates a bug if the index.html file does not actually exist.
    try_files /missing-file /index.html;
}
~~~

If the final path keeps looping back to the same URI while the resource remains missing, the request can enter an internal redirect loop. Specific configs vary depending on existing files and other locations.

When the error log reports `rewrite or internal redirection cycle`, trace `try_files`, `error_page`, `rewrite`, `index`, and involved URIs. **Do not** work around it by raising loop limits without fixing the control-transfer logic.

## 11. Hands-On Lab: Verifying Named Locations with Nginx and Two Backends

Goal: use a test virtual host to distinguish three behaviors:

1. An existing static file is served directly by Nginx.
2. A nonexistent file is transferred internally to `@web_app`.
3. Requests on an API route are proxied directly without passing through `@web_app`.

### 11.1. Environment Preparation

Assumptions:

- Nginx is installed and you have configuration management access.
- Configuration is loaded inside `http`; no other server block occupies the same listener `127.0.0.1:8080 default_server`.
- Directory `/srv/nginx/named-lab/public` exists, contains a `hello.txt` file, and the Nginx worker has read permissions.
- Web application at `127.0.0.1:3000` can respond to URI `/dynamic`.
- API application at `127.0.0.1:4000` can respond to URI `/api/health`.

These conditions describe the lab model; if backends are not running yet, you can still verify the routing path via `502` status and error logs, though you cannot confirm full end-to-end proxy functionality.

### 11.2. Complete Illustrative Configuration

Place the blocks below in an appropriate `http` context (for instance `conf.d/named-lab.conf` after confirming `nginx.conf` includes `conf.d/*.conf`):

~~~nginx
# Placed in http context.
upstream web_app {
    server 127.0.0.1:3000;
}

upstream api_app {
    server 127.0.0.1:4000;
}

log_format named_trace
    'host=$host method=$request_method '
    'original="$request_uri" current="$uri" '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'time=$request_time upstream_time=$upstream_response_time';

server {
    listen 127.0.0.1:8080;
    server_name named.example.test;

    root /srv/nginx/named-lab/public;
    access_log /var/log/nginx/named-lab-access.log named_trace;
    error_log /var/log/nginx/named-lab-error.log warn;

    # Route checking Nginx only, no backend needed.
    location = /health-nginx {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }

    # API is proxied directly.
    location ^~ /api/ {
        proxy_set_header Host $host;
        proxy_pass http://api_app;
    }

    # Static file first, web app when file is not found.
    location / {
        try_files $uri $uri/ @web_fallback;
    }

    # Named internal fallback branch.
    location @web_fallback {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://web_app;
    }
}
~~~

Points to confirm:

- `location ^~ /api/` ensures `/api/…` URIs use the specific API route and avoid being overridden by other regex locations where applicable.
- `location /` is the general branch to look up files; it invokes `@web_fallback` only when `try_files` candidates miss.
- `@web_fallback` is placed at the same level as `location /` and has no URI suffix in `proxy_pass`.
- Hostname `named.example.test` is selected when clients send the matching Host to the lab listener.
- `root` is used for static file lookups, not to alter proxy destinations automatically; `proxy_pass` selects backends in dedicated locations.

### 11.3. Verify Configuration Before Loading

On a host where systemd manages the test instance:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Only reload when `nginx -t` succeeds.** If the service is not running yet, start it following operational procedures after validating the config. For containers, use the appropriate Nginx management mechanism rather than assuming systemd is present.

Inspect what Nginx is listening on:

~~~bash
sudo ss -ltnp
~~~

Look for listener `127.0.0.1:8080`. If the configuration resides in a separate Nginx instance using a custom config file, verify that `nginx -t` checks that exact instance.

### 11.4. Send Requests to the Right Virtual Host

~~~bash
# Self-answered Nginx branch, no backend needed.
curl -i --resolve named.example.test:8080:127.0.0.1 \
  http://named.example.test:8080/health-nginx

# Prepared static file.
curl -i --resolve named.example.test:8080:127.0.0.1 \
  http://named.example.test:8080/hello.txt

# No file: internal transfer via @web_fallback.
curl -i --resolve named.example.test:8080:127.0.0.1 \
  http://named.example.test:8080/dynamic?lang=vi

# API route: direct proxy, bypassing @web_fallback.
curl -i --resolve named.example.test:8080:127.0.0.1 \
  http://named.example.test:8080/api/health
~~~

No public DNS edits are needed; `--resolve` keeps the hostname in the URL/HTTP Host while mapping IP/port for this test. Backends must actually provide the illustrative endpoints to return HTTP 200.

### 11.5. Reading the Results

| Request | Expected Branch | Indicators |
| --- | --- | --- |
| `/health-nginx` | `location = /health-nginx` | 200 from Nginx, `$upstream_addr` is usually `-`. |
| `/hello.txt` | `location /`, existing file | File content, usually no upstream. |
| `/dynamic?lang=vi` | `location /` → `@web_fallback` → `web_app` | `$upstream_addr` contains web backend address; public URI unchanged on client. |
| `/api/health` | `location ^~ /api/` → `api_app` | `$upstream_addr` contains API backend address. |

If `/dynamic` returns 502 because the web backend is not running, 502 alone does not prove a location selection bug. Combine upstream logs and error logs to distinguish: Nginx may have jumped correctly into `@web_fallback` yet failed to connect to port 3000.

An additional tool:

~~~bash
sudo tail -n 50 /var/log/nginx/named-lab-access.log
sudo tail -n 50 /var/log/nginx/named-lab-error.log
~~~

When `$request_uri` and `$uri` differ, investigate whether a rewrite or internal redirect to a URI occurred in the processing chain. `$upstream_addr` can contain multiple entries if multiple backends were tried; read it alongside `$upstream_status` and the error log.

## 12. Diagnosing Typical Errors

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| `nginx -t` reports `"proxy_pass" cannot have URI part ... named location` | Added `/` or path after host in `@name`'s `proxy_pass`. | Remove URI part from `proxy_pass` in named location, re-verify actual URI mapping. |
| `try_files` always transfers to backend | Wrong `root`/`alias`, missing file, unsuitable read permissions/path, or wrong check logic. | Check root, filename, filesystem permissions, and error log. |
| Request to `/@app` does not enter `@app` | Named location is not a URL route. | Check where `try_files`/`error_page` invokes `@app`. |
| API returns 404 yet `@legacy` branch does not run | Upstream 404 not intercepted or `error_page` not applied in right location. | Check `proxy_intercept_errors on`, upstream status, and config scope. |
| API POST is sent again to another backend | Fallback via named location preserves method, potentially repeating action. | Review idempotency, routes, side effects, and fallback conditions. |
| `index.html` not seen even though file exists | `root`, `index`, or another location triggers further transfer. | Read logs, inspect file/URI mapping, and `nginx -T`. |
| Nginx returns 500 with `internal redirection cycle` | URI/error/rewrite branches loop into each other. | Trace `try_files`, `error_page`, `rewrite`, `index` and break the cycle. |
| Fallback returns 200 when client needs 503 | Error handler masks true error status. | Use appropriate status, e.g., `return 503` in `@maintenance`. |
| `$uri` differs from `$request_uri` | Rewrite or internal transfer to a new URI, or URI normalization. | Log both variables and locate the URI-changing directive. |
| HTTP works but WebSocket/gRPC fails | Named location proxy config lacks protocol/backend support. | For WebSocket check Upgrade/Connection and timeouts; for gRPC check `grpc_pass`, HTTP/2, and dedicated client. |
| Rate limit or auth not applied as expected | Named location is a separate context; inheritance/policies change. | Check `limit_req`, `auth_request`, `allow`/`deny`, headers, and directive placement. |
| Confusing fallback results after proxy cache | Response may be served from cache or cached under unexpected key/policy. | Check `$upstream_cache_status`, `proxy_cache_key`, and cache conditions. |

### Using Logs to Identify the Executed Branch

In the `http` context you can add a log format:

~~~nginx
log_format routing_debug
    'host=$host method=$request_method '
    'original=$request_uri current=$uri '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status';
~~~

In the server block, apply:

~~~nginx
access_log /var/log/nginx/routing-debug.log routing_debug;
~~~

`$upstream_addr` shows which backend the request connected to, though it does not log the name `@web_fallback` directly. If you need certainty that the named location executed, set an **internal diagnostic header** or separate log config in a lab environment, then remove it before publishing. Do not expose public debug labels revealing system internals or sensitive info.

With `error_page` fallback, `$upstream_status` logs can reflect multiple upstream attempts. Inspect both client `$status` and backend records; do not assume every HTTP 200 succeeded on the first backend.

## 13. Notes When Combining Advanced Features

### 13.1. Virtual Hosts and Named Locations

A named location belongs to an **HTTP server block**. Having `app.example.test` and `api.example.test` both define `@fallback` does not make them share configuration or backends automatically. Before debugging fallbacks, verify the request entered the **right server block** via `listen` and `server_name`.

With HTTPS, SNI selects the certificate during the TLS handshake before HTTP processing. Named locations do not participate in certificate selection, so certificate, SNI, or DNS errors cannot be solved by `try_files ... @fallback`.

### 13.2. Configuration Inheritance Rules

Named locations can carry separate settings for `proxy_set_header`, `proxy_read_timeout`, `auth_request`, `limit_req`, caching, and logging. Many directives have context-based inheritance rules; a directive present in the initial location does not automatically guarantee it also applies in the target location.

Specifically, when a named location receives a request after authentication, verify whether the target location requires additional authentication or access control. If relying on headers from an upstream proxy, trust only explicitly verified trusted sources. Do not assume "internal" equals "authorized."

### 13.3. Caching and Static Resources

Using `try_files` to prioritize static files ahead of a backend lets Nginx serve files quickly without upstream requests. Still, Nginx/backend caching policies—especially for personalized responses or endpoints with cookies—must be evaluated separately. Named locations do not automatically ensure safe cache keys or user isolation.

### 13.4. WebSocket, gRPC, and Long Requests

If a named location forwards WebSocket connections to a backend, ensure proper HTTP version directives, `Upgrade`/`Connection` headers, timeouts, and forwarding paths. If the backend uses gRPC, configure `grpc_pass` in a supported context with proper HTTP/2; do not assume standard HTTP `proxy_pass` can substitute.

Even when fallback works for short GET requests, long-lived connections or streams may not suit error-based retry mechanisms. Test with real clients and determine when response headers/bytes start flowing before allowing retries.

## 14. Self-Check Questions and Exercises

**Question 1.** Can `location @app` be selected directly by `GET /@app`? Why?

**Question 2.** In `try_files $uri $uri/ @backend;`, what does Nginx do if a file exists, and what if neither a matching file nor directory exists?

**Question 3.** Distinguish `try_files $uri /index.html;` from `try_files $uri @app;` regarding location selection passes.

**Question 4.** Why can `proxy_pass http://backend/;` inside a named location cause `nginx -t` to fail, whereas `proxy_pass http://backend;` succeeds?

**Question 5.** With `error_page 404 = @legacy;` and `proxy_intercept_errors on;`, the primary backend returns 404 and the legacy backend returns 200. What status can the client receive?

**Question 6.** Why is using `@legacy` for an order-creating POST riskier than for a read-only GET?

**Question 7.** When using `error_page 404 /fallback.html;`, how can the HTTP method of a non-GET/HEAD request be changed? And what differs when transferring to `@fallback`?

**Question 8.** How does `location /_private/ { internal; ... }` differ from `location @private { ... }` in how the destination is identified?

**Question 9.** A request `/missing.js` has no matching file yet receives HTML 200 from the backend. Which configuration can cause this, and how should it be adjusted?

**Question 10.** If the error log records `rewrite or internal redirection cycle`, which directives should you inspect?

**Question 11.** Why is `$upstream_addr` alone in an access log insufficient to prove a request entered a specific named location?

**Question 12.** When a fallback runs inside an HTTPS server block yet the client receives the wrong certificate, can modifying `@fallback` fix the certificate error?

### Reference Answers

1. **No.** `@app` is an internal destination name, not a URI route matched by Nginx against external requests.
2. If a real file/directory exists, processing continues in the appropriate context; if all checks miss, control transfers internally to `@backend`.
3. `/index.html` is an internal URI, triggering location selection for the new URI; `@app` jumps straight to the named location.
4. A named location has no specific URI prefix to replace, so `proxy_pass` must not include a URI part such as a trailing `/` after the host.
5. Potentially **200**, because the `=` sign in `error_page` allows using the status determined by the new handling branch.
6. A named location preserves the method for name-based error handling; forwarding a write request to a second backend can cause side effects or duplicate actions.
7. With an error page URI, Nginx converts non-GET/HEAD methods to GET; with a named location, that transfer step does not automatically alter method and URI.
8. `@private` is invoked by name; `/_private/` is a normal URI, yet the `internal` directive blocks direct external client access.
9. Possibly caused by `try_files $uri $uri/ @app` falling back for every missing file. Add an asset-specific policy like `try_files $uri =404` if required by the contract.
10. Inspect `try_files`, `error_page`, `rewrite`, `index`, and any URIs that could loop.
11. This variable only shows the backend; multiple distinct routes/locations can proxy to that same backend. Lab logs or markers are needed to prove which branch ran.
12. **No.** Certificate/SNI selection happens before HTTP routing and named locations; fix the TLS/virtual host configuration.

A named location is a tool for expressing **the next processing step of a request already accepted by Nginx**. When designing or debugging, verify clearly: whether the request entered the right `server` block, what the initial location was, what condition triggered the internal redirect, whether it transferred to **a URI or `@name`**, and what status/response the final handler returned. That reasoning ensures consistent operation across reverse proxies, web servers, and backends without confusing internal handling transfers with client-side redirects.
