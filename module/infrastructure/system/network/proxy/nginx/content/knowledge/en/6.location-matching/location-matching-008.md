# Routing `/api`, `/assets`, and `/` to Different Destinations in Nginx

## 1. The Problem: One Domain, Three Ways to Handle Requests

In a web application, the browser typically sees only a single domain name, such as `app.example.test`, yet URLs belong to distinct functional groups:

- `/api/users` calls the **backend API** running at `127.0.0.1:3000`.
- `/assets/app.css` reads a **static file** from disk where Nginx runs, such as `/srv/app/assets/app.css`.
- `/` or `/dashboard` calls the **frontend server** running at `127.0.0.1:4173`.

Nginx can split these three path groups using `location` blocks inside **the same virtual host**. Clear grouping lets the backend focus on data processing, Nginx serve static files efficiently, and the frontend supply pages or HTML for all other paths.

```mermaid
flowchart LR
    C["Browser<br/>app.example.test"]
    N["Nginx<br/>server_name app.example.test"]
    A["Backend API<br/>127.0.0.1:3000"]
    S["Static files<br/>/srv/app/assets/"]
    F["Frontend<br/>127.0.0.1:4173"]
    C --> N
    N -->|"/api/*"| A
    N -->|"/assets/*"| S
    N -->|"all remaining URIs, including /"| F
```

This is a hands-on lesson in the **Location** chapter of the **NETWORK_PROXY_NGINX** module, focusing on **how Nginx selects `location`s and binds each URI group to a processing target**. Concepts involving virtual hosts, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnostics will be connected to path configuration where needed.

**Learning objective:** upon completion, learners can explain the `location` selection algorithm, write and verify configurations for `/api`, `/assets`, and `/`, recognize missing-slash bugs in `proxy_pass`/`alias`, and pinpoint whether requests reached the right destination.

## 2. Nginx Selects `server` First, Then `location`

A request enters Nginx via a listening IP address and port. Nginx first identifies the matching **`server`** configuration based on the address/port pair and host name, and then performs `location` selection inside that server.

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location /api/ { ... }
    location /assets/ { ... }
    location / { ... }
}
```

Here `server_name` identifies the virtual host; `location` classifies the **URI path** within the selected virtual host. If a client sends the right path yet `Host` points to another server, none of the `location` blocks above may be used.

Request example:

```http
GET /api/users?page=2 HTTP/1.1
Host: app.example.test
```

We can break it down into:

- **Host:** `app.example.test`, used for server selection.
- **Path:** `/api/users`, used for location matching.
- **Query string:** `page=2`, does not participate in ordinary `location` matching, though it can still be forwarded to the backend.

Nginx matches locations against the **normalized URI**: this can include decoding `%XX` encoded characters, resolving `.` and `..` path segments, and by default collapsing consecutive `/` slashes via `merge_slashes on`. Therefore `location` does not literally match the full URL typed by the user, nor does it simply search for an arbitrary substring anywhere.

## 3. `location` Types and Priority Order

Nginx provides these common forms:

| Syntax | How It Matches | Use Case |
| --- | --- | --- |
| `location = /api` | Matches URI `/api` **exactly** | Handles the API root path without a trailing slash |
| `location /api/` | Matches **prefix** starting with `/api/` | Routes API sub-paths |
| `location ^~ /assets/` | Priority prefix; skips regexes if it is the longest prefix | Keeps asset requests in the static branch |
| `location ~ \.php$` | **Case-sensitive** regex | Selects URIs ending with `.php` |
| `location ~* \.(png\|svg)$` | **Case-insensitive** regex | Selects image extensions |
| `location /` | Prefix matching every URI starting with `/` | Fallback branch |

Basic algorithm for sibling, non-nested `location` blocks at the same level:

1. If an exact `location = ...` matches, **select it immediately** and stop searching.
2. Find the **longest prefix** matching the URI. If this prefix has `^~`, use it and **skip regex checks** at that level.
3. If not yet decided, check `location ~` and `location ~*` **in order of appearance in the configuration**. The first matching regex wins.
4. If no regex matches, use the **longest prefix** found.

```mermaid
flowchart TD
    U["Normalized URI path"]
    E{"Exact location = match?"}
    X["Select exact location"]
    P["Find longest matching prefix"]
    H{"Does longest prefix have ^~?"}
    HP["Select ^~ prefix"]
    R{"Any regex match<br/>in declaration order?"}
    RR["Select first matching regex"]
    PP["Select longest prefix"]
    U --> E
    E -->|Yes| X
    E -->|No| P --> H
    H -->|Yes| HP
    H -->|No| R
    R -->|Yes| RR
    R -->|No| PP
```

**Two common points of confusion:**

- A **longer** prefix can beat a shorter prefix regardless of declaration order; line order of ordinary prefixes does not determine the winner.
- Regexes can beat regular prefixes; `^~` protects the **selected longest prefix** from being overridden by a regex. It does not mean any `^~` anywhere beats every longer prefix.

When `location`s are nested, multi-level interaction between prefixes and regexes follows additional rules. This hands-on lesson uses **same-level** `location`s so outcomes remain transparent and easy to test.

## 4. Overall Configuration: Three Processing Destinations

Suppose three destinations are prepared:

| Group | URI from Client | Nginx Processing Target | Path Convention |
| --- | --- | --- | --- |
| API | `/api/users?id=1` | `127.0.0.1:3000` | Backend receives `/users?id=1`, stripping `/api/` prefix |
| Assets | `/assets/main.css` | File `/srv/app/assets/main.css` | Nginx reads directly from disk |
| Frontend | `/dashboard` | `127.0.0.1:4173` | Frontend receives `/dashboard` |

The convention above **intentionally strips `/api/`** when forwarding requests to the API. If the backend instead defines routes starting with `/api/`, use the other `proxy_pass` form, explained in a later section.

The example configuration sits inside Nginx's **`http` context**. If the file is included by `http` in `nginx.conf`, place the two `upstream` blocks and one `server` block into the included file—**do not nest a new `http { ... }` block**.

```nginx
# http level: two independent upstream groups.
upstream api_backend {
    server 127.0.0.1:3000;
}

upstream frontend_backend {
    server 127.0.0.1:4173;
}

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    # Exact match for /api, forwarded to "/" root of the API backend.
    location = /api {
        proxy_pass http://api_backend/;

        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route api-exact always;
    }

    # Every URI starting with /api/:
    # /api/users -> API backend /users
    location ^~ /api/ {
        proxy_pass http://api_backend/;

        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route api always;
    }

    # Choose explicit behavior for URL without trailing slash.
    location = /assets {
        return 308 /assets/;
    }

    # Nginx serves files directly:
    # /assets/main.css -> /srv/app/assets/main.css
    location ^~ /assets/ {
        alias /srv/app/assets/;
        try_files $uri =404;

        expires 7d;
        add_header X-Route assets always;
    }

    # Fallback: all URIs not selected above.
    location / {
        proxy_pass http://frontend_backend;

        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route frontend always;
    }
}
```

This is a lab configuration using HTTP on port `8080`. In production environments, add TLS/HTTPS configuration, access controls, and system-appropriate logging. Both backends must be running and accepting requests on the chosen addresses/ports. Path `/srv/app/assets/` must exist and the Nginx worker must have read permissions.

The `X-Route` headers in the example are strictly for **diagnosing** which branch Nginx chose. You can remove them in production configurations. HTTP headers do not always prove the final processing target if Nginx performs rewrites, internal redirects, or upstream further routes requests.

### Why Have Both `location = /api` and `location ^~ /api/`?

Prefix `/api/` **does not match `/api`** because of the missing trailing slash. If you only write:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

then `/api/users` belongs to the API branch, while `/api` needs separate handling. Specifically, for a prefix ending with `/` and using `proxy_pass` (or similar upstream directives), Nginx has a mechanism that automatically returns a `301` redirect for requests matching the prefix without the trailing slash in certain cases. Declaring an exact location makes the behavior predictable and controllable.

In the full example, `/api` is proxied to `/` on the API backend. An alternative is:

```nginx
location = /api {
    return 308 /api/$is_args$args;
}
```

This normalizes the URL to `/api/` and preserves the query string. However, redirecting on API endpoints can affect clients that do not follow redirects automatically or request-signing logic. To support a wide range of clients, weigh direct proxying carefully.

Similarly, `location = /assets` explicitly returns a `308` redirect to `/assets/`. For requests fetching a concrete file (`/assets/main.css`), this redirect is not used.

## 5. Why Does `location /` Serve Only as a Fallback Branch?

`location /` is a very broad prefix: every valid URI path used in HTTP origin-form starts with `/`. Thus web configurations typically use it as a **fallback**:

```nginx
location / {
    proxy_pass http://frontend_backend;
}
```

It will handle `/`, `/dashboard`, `/login`, and `/apiary` if no other location matches better.

It **does not swallow** `/api/users` or `/assets/main.css` when their corresponding prefixes are declared. Nginx selects the best-matching prefix by algorithm, rather than simply picking the first block in the file.

```nginx
# Even though location / is above /api/, prefix logic still prioritizes /api/.
location / {
    proxy_pass http://frontend_backend;
}

location ^~ /api/ {
    proxy_pass http://api_backend/;
}
```

Note that fallback `/` can forward **unintended** URIs to the frontend. For example, `/apiary` differs from `/api/`; if the site should not allow that URI, add blocking or routing rules rather than assuming `location /api/` caught every "api-looking" path.

### Distinguishing `/api/` and `/api` as Prefixes

- `location /api/` matches `/api/users` and `/api/v2/orders`.
- `location /api` (no trailing slash) also matches `/apianalytics`, `/apiary`, and any URI starting with those characters, in addition to `/api/users`.
- Therefore, to cleanly isolate **a path segment**, a pair of **exact `= /api`** and **prefix `/api/`** is commonly used.

This designs rules with clear intent, reducing accidental request routing to the API when another path name happens to share the same character prefix.

## 6. Trailing `/` Rules in `proxy_pass`

This is one of the easiest places to trigger `404` errors in reverse proxy practice.

### Case A: `proxy_pass` Has a Trailing `/` URI

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

For an ordinary prefix location, Nginx replaces the **URI portion matching the location** (`/api/`) with **the URI in `proxy_pass`** (`/`).

| Request to Nginx | URI Sent to API Backend |
| --- | --- |
| `/api/users` | `/users` |
| `/api/v1/orders?id=3` | `/v1/orders?id=3` |
| `/api/` | `/` |

The trailing `/` on `http://api_backend/` is a real URI, **not decorative**.

### Case B: `proxy_pass` Has No Trailing URI

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

In a normal request flow without URI rewrites, Nginx forwards the original URI to the upstream:

| Request to Nginx | URI Sent to API Backend |
| --- | --- |
| `/api/users` | `/api/users` |
| `/api/v1/orders?id=3` | `/api/v1/orders?id=3` |
| `/api/` | `/api/` |

Pick A if the API backend defines route `/users`; pick B if the API backend **already** defines route `/api/users`. These two forms behave differently even when the upstream server and port are identical.

### Case C: URI in `proxy_pass` Is Another Prefix

```nginx
location /api/ {
    proxy_pass http://api_backend/v2/;
}
```

Here `/api/users` becomes `/v2/users` at the backend, because `/api/` is replaced with `/v2/`.

### Case D: Regex Location or Named Location

With `location ~ ...` and `location @name`, Nginx cannot always determine a URI prefix to replace unambiguously. **Use `proxy_pass` without a URI part** in those contexts:

```nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://api_backend;
}
```

When `rewrite ... break`, variables in `proxy_pass`, or internal redirects are involved, URI forwarding rules can differ from these basic examples. If using rewrites, test the exact URI the backend receives rather than reading config lines alone.

### Can `rewrite` Be Used Instead of `proxy_pass`?

Yes, though it is unnecessary for this simple case. Example:

```nginx
location /api/ {
    rewrite ^/api/(.*)$ /$1 break;
    proxy_pass http://api_backend;
}
```

This adds an extra URI transformation step and increases the chance of bugs with query strings, encoded paths, or other rules. For ordinary prefixes, `proxy_pass http://api_backend/;` expresses prefix stripping more cleanly.

## 7. `root`, `alias`, and `/assets/` Static Files

The `/assets/` branch differs from proxying the API: Nginx **does not call an upstream** and instead looks up files on the filesystem itself.

There are two common ways to construct file paths.

### Using `root`: Appends Full URI to Root Directory

```nginx
location /assets/ {
    root /srv/app;
}
```

The request `/assets/main.css` maps to:

```text
root:  /srv/app
URI:   /assets/main.css
file:  /srv/app/assets/main.css
```

This is convenient when the URL structure and on-disk directory structure match.

### Using `alias`: Replaces Location Prefix with Another Path

```nginx
location ^~ /assets/ {
    alias /srv/app/assets/;
    try_files $uri =404;
}
```

The request `/assets/main.css` maps to:

```text
location prefix: /assets/
alias path:      /srv/app/assets/
remainder:       main.css
file:            /srv/app/assets/main.css
```

`alias` is useful when directory names or structure do not match the URI. For instance, if a frontend build outputs files to `/opt/release/dist/static/` while you want them published under `/assets/`, you can use `alias /opt/release/dist/static/;`.

**Watch trailing slashes:** in prefix `location /assets/` and `alias /srv/app/assets/;`, both sides end with `/` so the remaining URI attaches cleanly. Alias configs missing or duplicating a slash in the wrong spot can expose unintended paths or cause `404`; test real URLs.

### What Happens When the File Does Not Exist?

In the example:

```nginx
location ^~ /assets/ {
    alias /srv/app/assets/;
    try_files $uri =404;
}
```

`try_files` checks file existence under the active `root`/`alias`; if absent, it returns `404`. This prevents missing assets from accidentally falling through to the frontend fallback and returning `200` HTML.

If an SPA application configures a server-level `error_page 404 /index.html`, be careful: that rule can turn missing assets into frontend content. Design separate fallbacks for HTML routes and explicit 404s for static files.

### Browser Caching for Static Resources

```nginx
location ^~ /assets/ {
    alias /srv/app/assets/;
    try_files $uri =404;
    expires 7d;
}
```

`expires 7d` controls expiration/cache headers per directive behavior, helping browsers cache assets for an appropriate duration. If files have fingerprinted names like `main.a1b2c3.css`, longer cache policies can be considered; pair with an appropriate release and invalidation strategy.

Do not set `Cache-Control: public` for personalized content or resources users are not permitted to share. Assets should be separated from sensitive data, and the Nginx worker needs read access to the exposed directory.

## 8. Why Use `^~` for `/api/` and `/assets/`?

Nginx selects the longest prefix first, yet **regex locations** can supersede regular prefixes. This easily happens when a legacy config contains extension rules:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}

location ~* \.(css|js|png)$ {
    root /srv/app;
}
```

For request `/api/report.png`, prefix `/api/` matches, yet regex `\.(css|js|png)$` matches too. Since `/api/` lacks `^~`, the regex can be chosen and Nginx looks for a static file even though the intent was forwarding to the API.

Adding `^~` protects the branch:

```nginx
location ^~ /api/ {
    proxy_pass http://api_backend/;
}

location ^~ /assets/ {
    alias /srv/app/assets/;
}

location ~* \.(css|js|png)$ {
    root /srv/app;
}
```

When `/api/report.png` arrives, the longest prefix is `^~ /api/`, so Nginx skips that regex. Likewise, `/assets/logo.png` stays in the asset branch unless a more specific location matches.

Still, do not treat `^~` as a cure-all for every conflict. If a **longer** prefix `/api/admin/` exists and can be matched, review the entire configuration. Organize rules cleanly and avoid scattering unnecessary regexes.

## 9. Decision Table: Where Do URLs Actually Go?

Applying the full configuration from section 4; the API backend receives paths **with `/api/` stripped**:

| Request to Nginx | Selected `location` | Target / URI or Outcome |
| --- | --- | --- |
| `GET /` | `location /` | Frontend `127.0.0.1:4173/` |
| `GET /dashboard` | `location /` | Frontend `/dashboard` |
| `GET /api` | `location = /api` | API `127.0.0.1:3000/` |
| `GET /api/` | `location ^~ /api/` | API `/` |
| `GET /api/users` | `location ^~ /api/` | API `/users` |
| `GET /api/users?role=dev` | `location ^~ /api/` | API `/users?role=dev` |
| `GET /api/report.png` | `location ^~ /api/` | API `/report.png` |
| `GET /apiary` | `location /` | Frontend `/apiary` |
| `GET /assets` | `location = /assets` | HTTP `308` to `/assets/` |
| `GET /assets/main.css` | `location ^~ /assets/` | File `/srv/app/assets/main.css` |
| `GET /assets/logo.svg?v=2` | `location ^~ /assets/` | File `/srv/app/assets/logo.svg`; query does not select location |
| `GET /assets/missing.css` | `location ^~ /assets/` | `404` if file does not exist |
| `GET /assets-old/main.css` | `location /` | Frontend `/assets-old/main.css` |

The table shows **path predictions from configuration**. Final HTTP status codes on proxied branches still depend on the backend; a request routed properly into the API can still return `404` if the backend lacks that route.

```text
URL /api/users?role=dev
       |
       +--- URI path used for matching: /api/users
       +--- Query: role=dev, not used to select location
       |
       +--- Nginx selects ^~ /api/
       +--- proxy_pass http://api_backend/
       |
       +--- Backend receives /users?role=dev
```

To route based on query parameters, cookies, methods, or headers, use appropriate mechanisms such as `map`, `if` in supported cases, or application-level routing. You cannot simply turn `location /api/` into a string containing `?role=...` expecting Nginx to prefix-match queries.

## 10. Testing Each Branch with `curl`

Assume Nginx and both backends are running on the same host, and `/srv/app/assets/main.css` is present. Use the `Host` header to guarantee hitting the right virtual host when calling loopback:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/

curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api/users?role=dev'

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/assets/main.css

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/assets/missing.css

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/apiary
```

Also use `curl -I` to fetch response headers only when endpoints properly support HEAD; do not rely solely on HEAD for endpoints built only for GET/POST.

In the lab configuration, observe headers:

- `X-Route: api` or `X-Route: api-exact` for the API branch.
- `X-Route: assets` for the static branch, including 404 responses (thanks to `always`).
- `X-Route: frontend` for the `/` branch.

To verify the `/assets` redirect without following it automatically:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/assets
```

Expect `308` and `Location: /assets/`. Using `curl -L` makes the client follow redirects, so distinguish the initial redirect response from the final response after redirection.

### Verify Configuration Before Reloading

```bash
sudo nginx -t
sudo nginx -T
```

Reload only after configuration validates, matching your environment:

```bash
sudo systemctl reload nginx
```

Or when Nginx runs inside a container named `nginx-proxy`:

```bash
docker exec nginx-proxy nginx -t
docker exec nginx-proxy nginx -s reload
```

`nginx -T` is useful to see all `include`s and regex rules absent from the site file you are editing. Note it can print internal config data, so manage output sharing carefully.

## 11. Observing with Access Logs Instead of Guessing

When multiple paths route to multiple targets, access logs should capture the **original request**, the URI Nginx is processing, and the upstream used.

In the `http` context:

```nginx
log_format route_diag
    '$remote_addr "$request" host=$host '
    'uri=$uri args="$args" '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/route-access.log route_diag;

    # Locations are defined here.
}
```

Meaning of key fields:

| Field | Diagnostic Meaning |
| --- | --- |
| `$request` | Original request line, typically method, URI, and HTTP version |
| `$host` | Host resolved by Nginx; helps verify virtual host |
| `$uri` | Current URI after relevant changes/normalization during processing |
| `$args` | Current query string |
| `$status` | Final HTTP status sent to client |
| `$upstream_addr` | Contacted upstream address; typically `-` for static files or redirects |
| `$upstream_status` | Status returned by upstream, if any |
| `$request_time` | Total request processing time measured by Nginx, in seconds |
| `$upstream_response_time` | Time spent exchanging with upstream, in seconds if any |

Illustrative log line:

```text
192.0.2.10 "GET /api/users?role=dev HTTP/1.1" host=app.example.test uri=/api/users args="role=dev" status=200 upstream=127.0.0.1:3000 upstream_status=200 request_time=0.020 upstream_time=0.018
```

For `/assets/main.css` served from disk, `$upstream_addr` is normally `-`; that is expected because Nginx **does not call a backend**. Seeing the frontend upstream on `/assets/main.css` suggests the static rule was not selected or an unexpected internal redirect occurred.

**Note:** `$uri` can change when Nginx runs rewrites or internal redirects, whereas `$request_uri` preserves the original request URI (including query string). In the basic example, Nginx only uses `proxy_pass` to strip the prefix on the upstream request, which does not necessarily alter `$uri` in Nginx's log to the backend-received URI. To confirm the exact backend path, inspect **backend logs** or temporarily use an echo endpoint.

## 12. Common Mistakes When Splitting into Three Branches

| Symptom | Common Cause | Investigation Direction |
| --- | --- | --- |
| `/api/users` receives frontend HTML | Missing `location /api/`, wrong server, or another regex won | `nginx -T`, `Host` header, `^~`, upstream log |
| `/api/users` reaches API yet returns 404 | Backend expects `/api/users`, while `proxy_pass .../` stripped prefix | Check backend routes; consider `proxy_pass http://api_backend;` |
| `/api` redirects unexpectedly | Missing explicit `location = /api` | Choose explicit handling or intentional redirect |
| `/apiary` gets routed to API | Used `location /api` without trailing slash | Use `= /api` and `/api/` pair |
| `/assets/app.css` returns SPA HTML | Fallback or `error_page` caught missing asset | Check `^~ /assets/`, `alias`, and `try_files ... =404` |
| `/assets/app.css` returns 404 | `root`/`alias` misconcatenated path; missing file or wrong read permissions | Compute disk path and inspect actual file |
| `/assets/logo.png` enters unwanted image regex | `~*` regex beat regular prefix | Use `^~ /assets/` when design requires |
| `/api/` returns `502 Bad Gateway` | Nginx points to wrong upstream IP/port or backend unavailable | `$upstream_addr`, `error_log`, test backend directly |
| `/api/` returns `504 Gateway Timeout` | Backend slow or exceeded timeout | `proxy_read_timeout`, upstream logs, and latency |
| Same URI works on one host, fails on another | Differing config, DNS, intermediate proxy, or backend version | Identify host/container receiving request and compare `nginx -T` |
| `POST /api` fails unexpectedly | Clients handle 301/302 redirects differently | Avoid implicit redirects; handle exact or use `308` where appropriate |
| Config fails to load | Directive placed in wrong context or syntax error | `nginx -t`, file and line in error log |

When a request receives `404`, **identify who returned 404**: Nginx's static handler, the frontend, or the API backend. Seeing code 404 alone is not enough. Use `$upstream_addr`/`$upstream_status` and backend logs to isolate it.

### Path and Network Errors in Docker/Compose Environments

If Nginx runs in its own container, `127.0.0.1:3000` inside Nginx points to **the Nginx container**, not a separate API container. When using Docker Compose, declare upstreams using service names on the shared network:

```nginx
upstream api_backend {
    server api:3000;
}

upstream frontend_backend {
    server frontend:4173;
}
```

Service names are resolved by Docker DNS inside the Compose network. Keep in mind that recreated backend containers can change IP: static upstream names may be resolved when Nginx loads its configuration, requiring a reload or dynamic resolution mechanism matching your version/configuration. This **does not alter the `location` selection algorithm**; it only affects the target Nginx connects to after choosing a branch.

## 13. If the Frontend Is a Static SPA Rather Than an Upstream

Not every application runs a frontend server at `127.0.0.1:4173`. For React/Vue/Svelte builds outputting static files, Nginx can serve the frontend straight from disk:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    root /srv/app/dist;
    index index.html;

    location = /api {
        proxy_pass http://api_backend/;
    }

    location ^~ /api/ {
        proxy_pass http://api_backend/;
    }

    location ^~ /assets/ {
        # Looks up /srv/app/dist/assets/<filename>.
        try_files $uri =404;
        expires 7d;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Here:

- `/api/*` still goes to the API backend.
- `/assets/*` checks static files; missing files return `404`.
- `/dashboard` matches no real file, so `try_files` performs an **internal redirect** to `/index.html` letting the SPA handle browser-side routing.

**The file `/srv/app/dist/index.html` must exist**, otherwise the fallback can trigger an internal redirect cycle error. Also avoid letting the SPA fallback bleed into API/asset branches: API 404s should not turn into `200` HTML pages.

This example simply illustrates an alternative to a frontend upstream. In deployment, choose **one** way to serve `/` matching your application architecture and real file paths.

## 14. Extension: Per-Route Policies

Another benefit of splitting routes is applying tailored policies to each group without affecting the rest.

### Rate-Limiting the API Without Throttling Static Files

The request-tracking zone is declared in the `http` context:

```nginx
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;
```

Applied specifically to the API:

```nginx
location ^~ /api/ {
    limit_req zone=api_per_ip burst=20 nodelay;
    limit_req_status 429;

    proxy_pass http://api_backend/;
}
```

`/assets/*` requests are not subjected to this `limit_req` rule merely because they share the domain. In practice, when sitting behind a CDN/proxy, extract the client IP from a trusted source before using it as a rate-limit key; also consider scaling limits across multiple Nginx instances.

### Setting Different Caching for API vs. Public Resources

- `/assets/*`: for static files with hashed filenames, longer browser caching policies can be used when the release pipeline guarantees URL changes whenever content changes.
- `/api/*`: endpoints returning user-specific data or cookies must **bypass / not cache** unless cache keys, access permissions, and response headers are precisely engineered.
- `/`: entry HTML pages usually need a different policy from fingerprinted assets, because the HTML points to current JS/CSS versions.

`proxy_cache`/`proxy_cache_valid` manages caching of upstream responses; `expires` on static files sets HTTP headers for clients. Do not treat them as the same mechanism just because both relate to performance optimization.

### WebSocket and gRPC Should Not Be Forced Through Default API Proxying

If `/api/ws/` uses WebSocket, consider a longer `location` with appropriate `Upgrade`, `Connection` headers, and timeouts. If a service uses gRPC, its path normally needs `grpc_pass` and proper HTTP/2 rather than standard HTTP/1.1 `proxy_pass` API templates.

Regardless of protocol, **selecting a location by URI** remains the foundation of route design. Configure contexts and priority rules cleanly before layering caching, access control, load balancing, or protocol upgrades.

## 15. Reasoning Practice: Predict Routes Without Running Nginx

Suppose one `server` contains these rules:

```nginx
location = /api { return 200 "exact\n"; }

location ^~ /api/ { return 200 "api\n"; }

location /assets/ { return 200 "assets-prefix\n"; }

location ~* \.(css|png)$ { return 200 "regex-static\n"; }

location / { return 200 "fallback\n"; }
```

Predict the outcome before checking the answers:

| Requested URI | Result | Why |
| --- | --- | --- |
| `/api` | `exact` | Matches exact `= /api` |
| `/api/users` | `api` | Longest prefix `^~ /api/` |
| `/api/logo.png` | `api` | `^~ /api/` blocks image regex |
| `/assets/main.css` | `regex-static` | `/assets/` is only a regular prefix; CSS regex matches |
| `/assets/main.js` | `assets-prefix` | Regex accepts only CSS/PNG; falls back to prefix |
| `/dashboard` | `fallback` | No exact/regex or prefix longer than `/` |
| `/apiary` | `fallback` | Does not start with `/api/` |
| `/assets/logo.PNG` | `regex-static` | `~*` is case-insensitive |

If you change `location /assets/` to `location ^~ /assets/`, both `/assets/main.css` and `/assets/logo.PNG` move to the `assets-prefix` branch. This test shows `^~` affects precedence, not basic prefix matching capability.

## 16. Review Questions and Practice Scenarios

**Question 1.** Given three rules `location /api/`, `location /assets/`, and `location /`, where does `/apiary` go?

*Hint:* Into `location /` if no other regex/rule matches, because `/apiary` does not start with `/api/`.

**Question 2.** With `location /api/ { proxy_pass http://api_backend/; }`, which URI does the backend receive when a client calls `/api/users?active=1`?

*Hint:* `/users?active=1` when no complex rewrites exist, because prefix `/api/` is replaced with `/`.

**Question 3.** Change `proxy_pass http://api_backend/;` to `proxy_pass http://api_backend;`. What changes?

*Hint:* Nginx does not strip `/api/` via the URI-replacement rule of `proxy_pass` with a URI. The backend normally receives `/api/users?active=1` in ordinary requests.

**Question 4.** `/assets/a.png` hits an image regex even though `location /assets/` exists. Why, and how do you fix it?

*Hint:* Regexes can beat regular prefixes. If assets should always be served by that branch, use `location ^~ /assets/` and verify no longer prefix alters the result.

**Question 5.** Given `location /assets/ { alias /var/www/files/; }`, where does Nginx look for `/assets/a.css`?

*Hint:* `/var/www/files/a.css`, not `/var/www/files/assets/a.css`.

**Question 6.** Frontend route `/dashboard` returns `404` after Nginx selected `location /`. Did Nginx fail its location-matching algorithm?

*Hint:* Not enough evidence. Check whether the frontend supports `/dashboard`, or for a static SPA whether an appropriate `try_files ... /index.html` is configured.

**Question 7.** A request `/api/users` returns frontend application HTML, while `/assets/app.css` returns the right CSS. What should you check first?

*Hint:* Check the active loaded config, `Host`, presence and order of regexes, `^~ /api/` prefix, and upstream logs. Do not immediately edit the backend before confirming requests even reach it.

**Question 8.** Moving Nginx into Docker Compose while keeping `server 127.0.0.1:3000` in the API upstream. What can go wrong?

*Hint:* Loopback inside the Nginx container is distinct from the backend container; use the Docker network service hostname and appropriate port.

**Question 9.** If a client requests `/api?a=1` and the config has `location = /api` and `location ^~ /api/`, does the query let prefix `/api/` beat exact match?

*Hint:* No. Location matching relies strictly on the URI path; exact `/api` still wins, while the query is handled separately.

## 17. Checklist Before Finalizing Route Configurations

1. **Clearly describe the target for each URL.** Does the API expect full `/api/users` or `/users`? Does the frontend handle deep links or only `/`? In which directory do static files live?
2. **Choose locations along segment boundaries.** Use `= /api` and `^~ /api/` if `/api` must be distinguished from `/apiary`.
3. **Choose trailing slashes in `proxy_pass` intentionally.** Verify at least one multi-segment nested URI with a query string.
4. **Compute exact file paths with `root` or `alias`.** Missing files should intentionally return 404.
5. **Check regex conflicts.** Do not let file-extension rules accidentally "hijack" API requests.
6. **Verify virtual host and network.** `server_name`/`Host`, ports, upstream names, and network paths must be accurate; avoid misusing `127.0.0.1` inside containers.
7. **Test both valid and boundary requests.** Include `/api`, `/api/`, `/apiary`, `/assets`, missing assets, `/`, and frontend deep links.
8. **Observe who actually returns the response.** Use `$upstream_addr`, logs, and echo endpoints to confirm requests hit the intended target.
9. **Apply per-branch policies.** Cache only appropriate data; rate-limit APIs; enforce access controls; add TLS/HTTPS for production.

## 18. Conclusion

Splitting `/api`, `/assets`, and `/` into three branches is a classic example of how Nginx coordinates **HTTP virtual hosts**, the **`location` algorithm**, and **request-handling actions**. Nginx picks the `server` first; inside the server, exact matches have top priority, the longest prefix is the main candidate, and regexes can beat a prefix unless that prefix is protected by `^~`.

A correct configuration simultaneously defines **which route matches**, **how the path/URI is transformed**, and **which target handles the request**. In particular, trailing slashes in `proxy_pass` decide whether prefixes are kept or stripped, while `root` and `alias` decide where files are read from. Testing boundary URIs, response headers, access logs, and backend logs catches mismatches before scaling out to caching, load balancing, WebSocket, gRPC, or security policies.

### Official Reference Documentation

- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): syntax, priority algorithm, and URI handling.
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): URI replacement rules and special cases.
- [NGINX — ngx_http_core_module: root](https://nginx.org/en/docs/http/ngx_http_core_module.html#root): joining URI with document root.
- [NGINX — ngx_http_core_module: alias](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias): replacing prefix with filesystem path.
- [NGINX — ngx_http_core_module: try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files): file checks and internal redirects.
