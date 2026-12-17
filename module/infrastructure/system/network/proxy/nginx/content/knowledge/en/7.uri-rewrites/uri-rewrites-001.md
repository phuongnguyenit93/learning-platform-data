# Distinguishing `return`, `rewrite`, `try_files`, and `proxy_pass` in Nginx

## 1. Four directives appearing in the same request

A reverse proxy often receives a request at a public URL and needs to decide: return a response immediately, redirect the browser to another URL, rewrite the path so the application understands it, serve a static file, or forward the request to a backend. Nginx provides several directives for these tasks, among which `return`, `rewrite`, `try_files`, and `proxy_pass` are the most frequently confused.

Consider the requirements for a system:

- A user opens `http://app.example.test/login` and must be redirected to HTTPS.
- The old path `/old-products/42` needs to route to the new path `/products/42`.
- A single-page application (SPA) frontend needs to serve `index.html` when a user directly opens `/dashboard`.
- A request to `/api/users` needs to reach the backend API on port 8080; the backend may expect `/api/users` or `/users`.

These four requirements may all sound like "URL routing," but the directive choice and client impact are completely different. In the **NETWORK_PROXY_NGINX** module, this is the foundation for virtual hosts, `location`, upstream, HTTPS, caching, WebSocket, gRPC, logging, and diagnosing HTTP errors in front of the backend.

**Learning objective:** After this lesson, learners can distinguish the behavior of the four directives, predict the number of network round-trips, the URI value sent to the backend, when Nginx re-selects a `location`, and how to verify with `curl` and logs.

## 2. Quick comparison table

| Directive | Primary job | Does the client receive a redirect? | Is a backend required? | What changes |
| --- | --- | --- | --- | --- |
| `return` | Stops processing and returns an HTTP status code, body, or redirect | **Yes** if returning 3xx with a URL; no if returning 200/204/4xx... | Not required | The response sent to the client |
| `rewrite` | Uses a regular expression to modify the URI; depending on the flag, may issue an external redirect | **Only when** using `redirect`/`permanent` or an applicable absolute-URL redirect case | Not required | Internal URI **or** redirect response |
| `try_files` | Checks existence of files/directories relative to `root`/`alias`, then picks a fallback | Usually **no**; can perform internal processing transfer or return a status code | Not required | Selected file or fallback URI/location |
| `proxy_pass` | Forwards an HTTP request to an upstream | Does not automatically return a redirect just for proxying; the backend may still return a redirect | **Yes** | Network destination, and potentially the upstream URI |

From the table above, we can ask classification questions:

1. **Want the client to visit a different URL?** Typically use `return 301/302/307/308`, or `rewrite` with the appropriate redirect flag.
2. **Want Nginx to continue processing a modified URI within the same request?** Consider `rewrite` with `last` or `break`.
3. **Want to check for files on the Nginx host before falling back?** Use `try_files`.
4. **Want the backend to handle the request?** Use `proxy_pass`; combine with `rewrite` or `try_files` when needed.

Do not treat all four directives as syntactic variations of a single feature. They participate in different processing phases.

## 3. Distinguishing URL, URI, file path, and upstream

Suppose the client sends:

~~~http
GET /api/users?page=2 HTTP/1.1
Host: app.example.test
~~~

We have:

| Component | Value in the example | Role |
| --- | --- | --- |
| Full public URL | `https://app.example.test/api/users?page=2` (if over HTTPS) | The address used by the client |
| Path/URI used for routing | `/api/users` | Participates in `location` selection and `rewrite` matching |
| Query string | `page=2` | Accompanying parameters, requiring care during rewrites |
| File path | For example `/srv/www/app/index.html` | Physical file path on the Nginx machine |
| Upstream address | For example `http://127.0.0.1:8080` | Backend service address |

The `$request_uri` variable contains the original request URI (with query string), whereas `$uri` is the current normalized URI that can change during rewrites/internal redirects. The two variables have different uses, especially when building redirects that preserve the original path or when the backend needs the transformed URI.

A conceptual diagram:

~~~mermaid
flowchart TD
    A["Client sends URL"] --> B["Nginx selects server/location"]
    B --> C{"Processing configuration"}
    C -->|"return 3xx"| D["Redirect response to client"]
    C -->|"return 2xx/4xx"| E["Direct response"]
    C -->|"rewrite last"| F["New internal URI; search location again"]
    C -->|"rewrite break"| G["New internal URI; keep current location"]
    C -->|"try_files"| H{"Does file/dir exist?"}
    H -->|"Yes"| I["Continue processing in appropriate context"]
    H -->|"No"| J["Internal fallback or status code"]
    C -->|"proxy_pass"| K["Send HTTP to upstream"]
    K --> L["Backend responds through Nginx"]
~~~

This diagram does not depict the full order of HTTP processing phases. In practice, a request may go through multiple internal transitions and directives across different phases. It helps distinguish a **response sent to the client** from an **internal processing transfer**.

## 4. `return`: stop processing and generate a response

### 4.1. Syntax and common usages

The common patterns below are **independent options**, used according to the purpose of each `server` or `location`:

~~~nginx
# Return a simple response
return 200 "OK";

# Return a status with no body
return 204;

# Deny or report not found
return 403;
return 404;

# Redirect client to a new URL
return 301 https://app.example.test/new-path;
~~~

`return` belongs to the HTTP rewrite module and can appear in contexts supported by the module, typically `server` or `location`. When executed, it **stops the current request processing branch and sends a response**, so subsequent steps like `proxy_pass` in the same branch do not execute as in normal proxying.

Example of HTTP-to-HTTPS redirection:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}
~~~

If the client requests `http://app.example.test/api/users?page=2`, Nginx sends a response like:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.test/api/users?page=2
~~~

The browser or HTTP client decides **whether to send a new request** to `Location`. Nginx does not automatically forward the current request to `https://...` as a reverse proxy merely because of this `return` line.

In production redirects, use a fixed target hostname or a controlled hostname source; directly inserting an untrusted `$host` from the request into `Location` can cause redirects to the wrong host if the virtual host receives unexpected domain names.

### 4.2. When to use 301, 302, 307, and 308?

| Code | Common meaning | HTTP method when client follows redirect |
| --- | --- | --- |
| 301 | Permanent redirect | Clients historically may change POST to GET |
| 302 | Temporary redirect | Clients historically may change POST to GET |
| 307 | Temporary redirect | Client preserves method and body |
| 308 | Permanent redirect | Client preserves method and body |

For APIs, consider POST/PUT/PATCH methods before choosing 301/302. For HTTPS redirects in API systems, 308 can be suitable if preserving the method is required, though it still depends on client compatibility and redirect/cache strategy.

### 4.3. No need for `rewrite` for simple redirects

If the goal is simply to redirect a fixed path:

~~~nginx
location = /old-home {
    return 301 /home;
}
~~~

This is usually clearer than writing a regex. If you need to redirect many paths using capture groups, `rewrite` can express it more concisely.

## 5. `rewrite`: modify the URI with regex

### 5.1. Directive structure

~~~nginx
rewrite regex replacement [flag];
~~~

- `regex`: regular expression matching the **URI path** (excluding the query string).
- `replacement`: replacement URI or URL, which can use captures `$1`, `$2`...
- `flag`: determines how Nginx continues processing.

Example:

~~~nginx
location /legacy/ {
    rewrite ^/legacy/products/([0-9]+)$ /products/$1 last;
}

location /products/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

The request `GET /legacy/products/42` has its internal URI changed to `/products/42`, after which Nginx searches for a `location` again and forwards to the backend on port 8080. The URL in the client's address bar **remains** `/legacy/products/42`, unless the application or Nginx sends a redirect in another step.

### 5.2. Four common `rewrite` states

| Flag | Result | Use case |
| --- | --- | --- |
| `last` | Stops the current rewrite set and searches for a new `location` for the changed URI | Routing an old path to another route within Nginx |
| `break` | Stops current rewrite processing, continues in the current context/location | Changing the URI before proxying with the existing location |
| `redirect` | Returns a temporary redirect, usually 302 | Wanting the client to visit the new URL |
| `permanent` | Returns a 301 redirect | Long-term relocation of a public URL |

Without a flag, Nginx continues processing directives belonging to the rewrite module according to current phase rules; this can produce multiple URI modifications. When explicit behavior is desired, it is usually best to specify `last` or `break`.

### 5.3. `last` and `break` differ in `location` selection

**With `last`:**

~~~nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /api/$1 last;
}

location /api/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

The request `/old-api/users` becomes `/api/users` and is processed by `location /api/`. In this case, the backend receives `/api/users`.

**With `break`:**

~~~nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /api/$1 break;
    proxy_pass http://127.0.0.1:8080;
}
~~~

The request `/old-api/users` is changed to `/api/users`, but continues within the current `/old-api/` location. With `proxy_pass` **without a URI part**, the backend receives the modified URI `/api/users`.

The crucial difference is **which location is used to process the rest of the request**, not just the shape of the final URI string.

**Loop warning:** If a rewrite using `last` repeatedly sends a request back to the location performing that same rewrite, Nginx can detect too many internal URI transitions and return 500. When writing regex, check both the input URI and the rewritten URI.

### 5.4. Query string can be preserved, appended, or dropped

By default, when the replacement does not specify a new query string, Nginx generally preserves the original query string. Example:

~~~nginx
rewrite ^/old-search$ /search last;
~~~

The request `/old-search?q=nginx&page=2` becomes the internal URI `/search?q=nginx&page=2`.

If the replacement has a new query string, the new parameters can be combined with the old parameters:

~~~nginx
rewrite ^/user/([0-9]+)$ /profile?id=$1 last;
~~~

For the request `/user/42?view=full`, the URI can become `/profile?id=42&view=full`.

To **not keep** the old query string, add a `?` at the end of the replacement:

~~~nginx
rewrite ^/old-search$ /search? last;
~~~

Do not drop the `?` when migrating an API without confirming whether the backend needs to keep or discard query parameters; the request might still return 200 while filtering, pagination, or authentication logic changes.

### 5.5. Wanting the client to see the new URL: redirect

~~~nginx
location /docs-old/ {
    rewrite ^/docs-old/(.*)$ /docs/$1 permanent;
}
~~~

Here, Nginx sends a 301 so the client opens the new path starting with `/docs/`. This is an **external redirect**; unlike `last` or `break`, the client learns the new URL and may issue a subsequent request.

For redirecting HTTP to HTTPS for an entire server, `return` is usually shorter and easier to read:

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}
~~~

## 6. `try_files`: check files/directories then pick a fallback

`try_files` is used when a web server needs to check whether a path exists on the filesystem. Candidates are checked in order, based on the effective `root` or `alias`; if none exist, Nginx uses the **last argument** as a fallback URI/location or status code.

Typical syntax:

~~~nginx
try_files file ... uri;
try_files file ... =code;
~~~

### 6.1. Serve static files only if they exist

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/app;

    location /assets/ {
        try_files $uri =404;
    }
}
~~~

For `GET /assets/logo.svg`, Nginx looks for `/srv/www/app/assets/logo.svg`. If the file does not exist, it returns 404 directly at Nginx; the backend is not called.

**Note:** `$uri` is a normalized URI, not an absolute file path independent of `root`. When checking for a file, Nginx combines it with the `root`/`alias` rules according to context.

### 6.2. Common pattern for SPAs

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/spa;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Examples:

| Request | What Nginx does |
| --- | --- |
| `/assets/app.js` | Serves the file if `/srv/www/spa/assets/app.js` exists |
| `/dashboard` | No matching file/directory: internal fallback to `/index.html` |
| `/api/users` | Matches `location /api/` and is proxied to the backend; SPA fallback is not used |

The fallback to `/index.html` is an **internal redirect**; it does not send 301/302 and does not change the client's address bar. This configuration only makes sense when the SPA genuinely has an `index.html` and the frontend router knows how to handle URLs like `/dashboard`. Do not use the same fallback for APIs, because a wrong API route could return HTML with HTTP 200.

`$uri/` checks for a **directory**, unlike `$uri` which checks for a file. When a directory is found, processing `index`, `autoindex`, or other directives still depends on context; `try_files` by itself does not guarantee returning the desired content.

### 6.3. Switch to a named location when a file does not exist

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/app;

    location / {
        try_files $uri $uri/ @app_backend;
    }

    location @app_backend {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

In the example, Nginx tries the file and directory first. If not found, it transfers processing **internally** to the named location `@app_backend` and calls the backend. The client does not see the name `@app_backend` and there is no new HTTP redirect.

For a named `location`, `proxy_pass` should be written **without a replacement URI part**, such as `proxy_pass http://127.0.0.1:3000;`. Nginx cannot determine a location URI prefix to replace in the usual manner of a prefix location.

### 6.4. `try_files` is not `rewrite`

`rewrite` transforms a URI using regex without checking file existence. `try_files` checks files/directories and only changes the URI or jumps to a location when a fallback is needed. When checking candidates using variables or `root`/`alias` mappings, `try_files` is generally easier to use than a chain of `if (-f ...) ...` conditions.

## 7. `proxy_pass`: forward the request to a backend

`proxy_pass` takes an upstream HTTP URL or a defined `upstream` group and forwards the request there. It belongs to the HTTP proxy module, distinct from the `stream` `proxy_pass` directive used for TCP/UDP.

Example:

~~~nginx
upstream api_backend {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 80;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api_backend;
    }
}
~~~

The `upstream` and `server` directives in this example are placed in the `http` context. Nginx can pick a backend from the `api_backend` group, while the HTTP request and response pass through Nginx.

### 7.1. A trailing `/` on `proxy_pass` changes the upstream URI

With a prefix `location /api/`, compare **two mutually exclusive configuration options**—do not declare both in the same server:

~~~nginx
# A. NO URI in proxy_pass: keeps the /api/ prefix
location /api/ {
    proxy_pass http://127.0.0.1:8080;
}

# B. WITH URI / in proxy_pass: replaces the /api/ prefix with /
location /api/ {
    proxy_pass http://127.0.0.1:8080/;
}
~~~

| Client requests | Option A: backend receives | Option B: backend receives |
| --- | --- | --- |
| `/api/users` | `/api/users` | `/users` |
| `/api/v1/orders?id=7` | `/api/v1/orders?id=7` | `/v1/orders?id=7` |

Reason: if `proxy_pass` contains only scheme + upstream (no URI), Nginx normally forwards the request URI according to the rules for that configuration form. If the `proxy_pass` URL **has a URI component**, Nginx replaces the URI part matching the prefix location with the specified URI.

This rule requires separate consideration when using **regex locations, named locations, variables in `proxy_pass`, or `rewrite ... break`**. Do not generalize from a simple prefix location example that a trailing `/` always behaves identically across all location types.

### 7.2. Combining `rewrite ... break` with `proxy_pass`

~~~nginx
location /legacy-api/ {
    rewrite ^/legacy-api/(.*)$ /api/$1 break;
    proxy_pass http://127.0.0.1:8080;
}
~~~

The request `/legacy-api/users` reaches the backend under the URI `/api/users`. The URI is modified **within the same location** before being forwarded to the backend.

If a rewrite has already altered the URI using `break` in the same proxied location, any URI component of `proxy_pass` will not be used to replace the prefix in the usual way; Nginx forwards the full rewritten URI. Therefore, the clearest approach in this case is to **declare `proxy_pass` without a URI**, as shown in the example.

### 7.3. `proxy_pass` does not automatically provide HTTPS to the backend

~~~nginx
proxy_pass http://127.0.0.1:8080;
~~~

This line uses HTTP for the Nginx → backend hop. Even if the client connects over HTTPS to Nginx, that does not mean the backend hop is encrypted. For an HTTPS backend, `proxy_pass https://...` can be used along with appropriate upstream certificate verification settings, such as `proxy_ssl_verify` and a trusted CA source per environment requirements.

`proxy_pass` also does not enable caching by default just because Nginx is a proxy; caching responses requires the corresponding proxy cache directives and policies to avoid caching private data.

## 8. Difference between external redirects and internal routing

Suppose the client opens `/old`.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    Note over C,B: Example 1 - return 301/308
    C->>N: GET /old
    N-->>C: 301 Location: /new
    C->>N: GET /new (if client follows redirect)
    N-->>C: Response for /new
    Note over C,B: Example 2 - rewrite last
    C->>N: GET /old
    Note over N: Change internal URI to /new and re-select location
    N-->>C: 200 (handled internally)
    Note over C,B: Example 3 - try_files fallback + proxy_pass
    C->>N: GET /missing
    Note over N: No file, transfer to @backend
    N->>B: GET /missing
    B-->>N: 200 JSON/HTML
    N-->>C: 200 JSON/HTML
~~~

In the redirect example, the client makes **two network requests** if it automatically follows `Location`. With an internal rewrite or `try_files` fallback, the client normally makes **only one request to Nginx**; location re-evaluation or upstream connection happens on the server side.

Normally `rewrite` and `try_files` transfer processing internally without creating a new client request. However, **other mechanisms** such as internal redirects via `error_page` can convert methods other than GET/HEAD into GET. When designing fallbacks for APIs using POST/PUT, test with the actual method and body; do not assume all internal URI transition mechanisms are equivalent.

## 9. Four configuration patterns solving four problems

### Pattern A — Redirect HTTP to HTTPS with `return`

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}
~~~

Purpose: the client learns the HTTPS address and can reconnect over TLS. TLS handling requires a server listening on 443 with a valid certificate; this port 80 configuration alone does not create HTTPS.

### Pattern B — Route an old path using `rewrite ... last`

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location /v0/ {
        rewrite ^/v0/(.*)$ /v1/$1 last;
    }

    location /v1/ {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

Purpose: keep the old URL on the client side, while using the new route inside Nginx and the backend. If you want browsers to update the URL and search engines to move the address long-term, consider an external redirect with `return` or `rewrite ... permanent`.

### Pattern C — SPA fallback with `try_files`

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/spa;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Purpose: serve static files if present and hand client-side routes to the SPA. Clearly separate API routes because APIs need JSON/status codes from the backend, not an HTML fallback.

### Pattern D — Strip a public URL prefix with `proxy_pass`

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location /public-api/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:8080/;
    }
}
~~~

Purpose: the client calls `/public-api/users`, and the backend receives `/users` without needing a separate `rewrite` directive. The trailing `/` on the upstream URL is the deciding factor in this prefix location style.

## 10. Interaction with `location`, `index`, and `error_page`

You cannot accurately predict a request merely by looking at a single `rewrite` or `proxy_pass` line: Nginx must also select `server` and `location`.

Common location types:

~~~nginx
location = /health { return 200 "ok"; }
location ^~ /assets/ { try_files $uri =404; }
location ~ \.php$ { ... }
location / { ... }
~~~

This is an **illustrative snippet**, where `...` is not a valid Nginx directive to paste and run verbatim. Nginx has rules for selecting exact matches, prefix matches, and regex matches; line order does not always determine the winning location.

**Internal redirect:** `rewrite ... last`, a fallback URI in `try_files`, `index`, or `error_page` can cause Nginx to look up locations again for the new URI. Therefore, check both the initial location and the location after the URI changes. For example, `try_files $uri $uri/ /index.html;` may cause `/index.html` to be handled by another location if the configuration has a matching exact/regex location.

**Avoiding fallback loops:** a configuration that rewrites every URI to the same URI (such as `rewrite ^ /index.html last;` in a catch-all location) can continually trigger internal redirects. Use `try_files` with an appropriate SPA setup, or create a dedicated location for the target resource, and test with real requests.

## 11. Distinguishing preserving and modifying the query string

Query strings often contain pagination, filtering, tokens, or signatures. One misplaced `?` can send a request to the right endpoint with the wrong result.

| Configuration | Client calls | Expected result |
| --- | --- | --- |
| `return 308 https://app.example.test$request_uri;` | `/a?x=1` | `Location` is `https://app.example.test/a?x=1` |
| `rewrite ^/old$ /new last;` | `/old?x=1` | Internal URI `/new?x=1` |
| `rewrite ^/old$ /new? last;` | `/old?x=1` | Internal URI `/new`, old query dropped |
| `location /api/ { proxy_pass http://api; }` | `/api/users?x=1` | Backend receives `/api/users?x=1` |
| `location /api/ { proxy_pass http://api/; }` | `/api/users?x=1` | Backend receives `/users?x=1` |

The `proxy_pass` examples assume a standard prefix location, with no additional rewrites, variables in the proxy target, or other internal routing transitions. When modifying the query string with `rewrite`, test both requests with parameters and requests without parameters, including duplicate parameter names.

## 12. Diagnostics: syntactically valid config, wrong path

### 12.1. Validate configuration before applying

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` shows the version and build options; `nginx -t` checks syntax and certain file-opening conditions; `nginx -T` prints the included configuration contents to verify which servers and locations are declared. `nginx -T` may display internal information; share only properly vetted output.

If `nginx -t` passes and the operator has verified the right binary/configuration to deploy, Linux environments using systemd can apply changes with `sudo systemctl reload nginx`. Containerized systems and manual installations have different reload mechanisms.

### 12.2. Use `curl` to observe redirects and the backend

These commands assume Nginx listens on port 80 on the local machine and has `server_name app.example.test`:

~~~bash
# View only the first response, without following redirects automatically
curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/old-home

# Inspect Location when redirecting HTTP to HTTPS
curl -I --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/login

# Use GET to see the content type/body of the SPA or API
curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/api/users?page=2
~~~

`curl -L` automatically follows redirects, making it easy to overlook the initial 301/302/307/308 response. Therefore, inspect the output **without `-L`** first, then test the entire redirect chain. `curl -I` sends HEAD, which may not accurately reflect an application's GET/POST handling path.

### 12.3. Request and upstream logging

A log format can be defined in the `http` context:

~~~nginx
log_format uri_trace
    'request="$request" status=$status '
    'request_uri="$request_uri" uri="$uri" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time upstream_time=$upstream_response_time';

server {
    listen 80;
    server_name app.example.test;
    access_log /var/log/nginx/uri-trace.log uri_trace;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

`$request_uri` tracks the original URI, while `$uri` shows the current URI at log time. They are helpful when rewrites or internal redirects occur, though **they are not always enough to reconstruct every intermediate step**; error logs, application logs, and backend request inspection are also needed.

When internal rewrite inspection is needed in a test environment, `rewrite_log on;` and an appropriate `notice` level in `error_log` can be used. Avoid keeping overly verbose logging enabled long-term in production, as it can increase log volume or expose sensitive URIs.

### 12.4. Troubleshooting symptom table

| Symptom | Investigation direction |
| --- | --- |
| Browser changes URL unexpectedly | Presence of `return 3xx`, `rewrite ... redirect/permanent`, or backend-issued redirect |
| Backend receives wrong URI prefix | Trailing `/` in `proxy_pass`, `rewrite` before proxy, or location type |
| `/dashboard` returns 404 even though SPA is running | Document root, `index.html` file, and `try_files` fallback |
| Non-existent API returns HTML 200 | SPA fallback is inadvertently catching API requests |
| Requests redirect back and forth | Redirect rules in Nginx/backend, proxy headers, and TLS termination |
| Nginx returns 500, log reports internal redirection cycle | `rewrite`/`try_files`/`index`/`error_page` causing an internal loop |
| `/api/users?page=2` loses pagination | Query stripped during rewrite or upstream not receiving the expected URI |
| 502/504 after `proxy_pass` | Backend, protocol, IP/port, network connectivity, or timeout |

## 13. Behavior prediction exercises

### Exercise 1 — Does each directive generate a second client request?

Given four independent configuration snippets:

~~~nginx
# A
location = /a { return 301 /b; }

# B
location = /a { rewrite ^ /b last; }

# C
location = /a { try_files /missing.html /b; }

# D
location = /a { proxy_pass http://127.0.0.1:8080; }
~~~

Suppose the client requests `GET /a`, `/missing.html` does not exist, the backend is running, and `/b` has a valid location.

| Option | Analysis |
| --- | --- |
| A | Returns 301 with `Location` `/b`; the client may send a new request |
| B | Changes internal URI to `/b`; uses `last` to re-select location without generating an external redirect |
| C | File not found, falls back internally to `/b`; does not send 3xx itself |
| D | Sends HTTP to the backend within the same client request; final response depends on the backend |

### Exercise 2 — Which URI does the backend receive?

Suppose the upstream is `127.0.0.1:8080` and each option stands independently:

~~~nginx
# A: keep prefix
location /api/ {
    proxy_pass http://127.0.0.1:8080;
}

# B: strip prefix
location /api/ {
    proxy_pass http://127.0.0.1:8080/;
}

# C: change internal URI before proxying
location /api/ {
    rewrite ^/api/(.*)$ /v2/$1 break;
    proxy_pass http://127.0.0.1:8080;
}
~~~

With `GET /api/users?active=1`, expected results:

| Option | Backend receives |
| --- | --- |
| A | `/api/users?active=1` |
| B | `/users?active=1` |
| C | `/v2/users?active=1` |

None of the three automatically returns a redirect to the client. If the backend expects `/users`, configuration B solves it via the URI rule of `proxy_pass`; adding a `rewrite` is unnecessary.

### Exercise 3 — Design Nginx for frontend and API

Requirements: use `app.example.test`; port 80 redirects to HTTPS; SPA frontend in `/srv/www/spa`; API backend at `127.0.0.1:8080` needs URIs starting with `/api/`. Assuming TLS and certificates are properly set up, the routing portion of the HTTPS server can be written as:

~~~nginx
# Illustrative configuration snippet to be placed in the http context.
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    root /srv/www/spa;
    index index.html;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:8080;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Analysis:

1. HTTP clients receive 308 and can issue a new HTTPS request.
2. HTTPS requests to `/api/users` are proxied to the API and **keep** the `/api/` prefix.
3. HTTPS requests to `/dashboard` that match no file/directory fall back internally to `/index.html`.
4. Existing static files are served by Nginx; no API call is needed.

This configuration snippet is an illustrative exercise and only runs when the certificate files, SPA directory, and backend exist. Production deployments must add resource limits, timeouts, logging, headers, and security policies per service requirements.

## 14. Selection and verification principles

When faced with a "change the path" requirement, ask **who needs to see the new path** and **what condition determines the target**:

- Client must know the new URL: use an **HTTP redirect**, typically `return`; `rewrite ... permanent/redirect` if regex is needed.
- Only Nginx needs to change the URI for routing: use `rewrite` with `last` or `break`, understanding location re-selection.
- Need to know whether a file exists: use `try_files`; specify `root`/`alias` and the fallback URI.
- Need to send the request to a backend: use `proxy_pass`; choose whether to keep or strip the URI prefix, along with necessary headers and timeouts.

A useful verification chain is **original request → initial server/location → directive modifying/checking URI → effective location → file or upstream → status, Location, and logs → actual request received by backend**. This chain helps clearly distinguish an HTTP redirect from an internal redirect, a file-lookup rule from a proxy rule, and locate root causes when Nginx returns 404, 500, 502, or 504.
