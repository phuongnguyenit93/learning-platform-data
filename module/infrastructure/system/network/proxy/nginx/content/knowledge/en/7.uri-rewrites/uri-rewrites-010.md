# Distinguishing Server-Level and Location-Level Rewrites in Nginx

## 1. Problem: at which phase should the path be changed?

Suppose an application recently moved an API from `/legacy/users` to `/api/users`, while still serving static assets at `/assets/` and a frontend at `/`. Users visit a single domain, yet Nginx must choose the right destination for each URI.

The two declarations below look very similar:

```nginx
# Approach A: rewrite at server level.
server {
    listen 8080;
    server_name app.example.test;

    rewrite ^/legacy/(.*)$ /api/$1 last;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

```nginx
# Approach B: rewrite inside location.
server {
    listen 8080;
    server_name app.example.test;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /api/$1 last;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

In both examples, `GET /legacy/users` can be handled by `location /api/` and forwarded to the backend as `/api/users`. **However, when the rewrite occurs differs**:

- **`server` level:** rewrite module directives run in the **server rewrite phase**, before Nginx selects a location for the URI.
- **`location` level:** Nginx has already selected a location, then runs rewrite directives in the **location rewrite phase**; a URI change can trigger selecting a new location.

This distinction matters when there are multiple `location` rules, regexes, `proxy_pass`, `try_files`, access controls, caches, or different backends.

This lesson belongs to the **URI and rewrite** chapter of the **NETWORK_PROXY_NGINX** module. Learners will practice in the context of Nginx acting as a web server and reverse proxy with virtual hosts, `location`, `upstream`, TLS/HTTPS, and common operational rules. Aspects related to caching, WebSocket, gRPC, rate limiting, logging, and diagnostics are covered where they interact with URI changes and routing.

After this lesson, learners should be able to analyze the **URI before and after rewrite**, the **currently effective location**, the **address/path actually received upstream**, and distinguish an **internal rewrite** from a **client-facing redirect**.

## 2. Three concepts that must be kept separate

| Concept | Where it happens | What changes | Does the client receive a redirect response? |
| --- | --- | --- | --- |
| **Internal URI rewrite** | Inside Nginx | The current URI used for request processing; may trigger location re-selection | No; client still sees the URL it requested |
| **HTTP redirect** | Nginx returns a response | Browser/client is told to visit another URL | Yes, a 3xx response with `Location` header |
| **Path rewrite when proxying** | Inside `proxy_pass` operation | The URI sent from Nginx to the backend | Not necessarily; this is a mapping on the Nginx → backend hop |

Example:

```text
Client: GET /legacy/users?active=1

(1) Internal rewrite:
    Nginx updates the processing URI:
      /legacy/users  ->  /api/users
    Client is not told to change URL.

(2) HTTP redirect:
    Nginx returns 301/302/308 with Location: /api/users?active=1
    Client decides whether to send a new request.

(3) proxy_pass with URI part:
    Client sends /api/users
    Nginx selects location /api/
    proxy_pass http://backend/
    Backend receives /users, client still sees /api/users.
```

A `rewrite` command can trigger an internal rewrite **or** a redirect depending on replacement and flag. Do not assume every line starting with `rewrite` is an HTTP redirect.

## 3. Through which phases does Nginx process rewrites?

To grasp the essence, picture the basic processing flow of an HTTP request:

```mermaid
flowchart TD
    A["Receive HTTP request"]
    B["Select server by IP:port and host"]
    C["Server rewrite phase<br/>run applicable server-level rewrite/return"]
    D["Select location for current URI"]
    E["Location rewrite phase<br/>run rewrite/return inside location"]
    F{"URI changed and<br/>new location lookup needed?"}
    G["Select new location<br/>for modified URI"]
    H["Access, content handler<br/>file, proxy, cache, etc."]
    I["Return response"]
    A --> B --> C --> D --> E --> F
    F -->|"Yes: last/internal redirect"| G --> E
    F -->|"No: break/no rewrite"| H --> I
```

This is a simplified model for learning. The real pipeline has additional phases, including server selection, rewrite, access, content, and log; modules can hook into different phases.

Following the standard order of `ngx_http_rewrite_module`:

1. Nginx executes rewrite directives declared at the **server level**, in order.
2. Nginx finds a matching location based on the **current URI**.
3. Nginx executes rewrite directives inside the selected location.
4. If the URI changes via a mechanism requiring another location lookup, Nginx repeats location selection and processing; iteration count is capped to prevent infinite internal redirects.

**Key takeaway:** server-level rewrites can alter the URI **before the initial location is selected**; location-level rewrites run only **if that location has been selected**.

Consequently, a server-level rule can affect many paths within the same virtual host, whereas a location-level rule has a naturally narrower scope bounded by location matching. Even so, rewrite regexes still require tight constraints so they do not alter unrelated URIs by accident.

## 4. `rewrite` syntax and flags to understand

Common syntax:

```nginx
rewrite regex replacement [flag];
```

- `regex`: regular expression testing the current URI.
- `replacement`: new URI or URL, optionally using capture groups `$1`, `$2`,...
- `flag`: decides whether to stop processing the directive set, search for a new location, or return a redirect to the client.

| Flag | Core behavior | Consequence inside location |
| --- | --- | --- |
| No flag specified | Continues evaluating subsequent rewrite directives; if URI changed and phase transition requires, may re-search location | Easily affected by subsequent rewrite rules |
| `last` | Stops current rewrite set, proceeds to search location for the new URI | **Re-searches location**, may enter a different location |
| `break` | Stops current rewrite set, does not request a new location lookup from this rule | **Stays in current location configuration** for further processing |
| `redirect` | Returns HTTP **302** to client with redirect URL | Does not continue proxying the original request |
| `permanent` | Returns HTTP **301** to client | Client may remember redirect long-term |

**Distinguishing `last` and `break` is central.** Both stop evaluating the current rewrite directive set, yet at the location level, `last` lets Nginx select a new location for the new URI, while `break` keeps the current location configuration.

At the **server level**, before location selection has occurred, there is no location to "keep." Therefore you cannot mechanically carry over the mental model "`break` keeps location" to a rewrite placed inside `server`; Nginx still must locate a `location` for the request when it reaches that phase.

If replacement is an absolute URL starting with `http://`, `https://`, or `$scheme` in supported syntax, Nginx can generate a client redirect instead of an internal rewrite. To avoid ambiguity in exercises, redirect examples will explicitly use `return` or `redirect`/`permanent` flags.

## 5. Server-level rewrite: changing the URI before location selection

The configuration below has three handling branches:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    # Executed during the server rewrite phase.
    rewrite ^/legacy/api/(.*)$ /api/$1 last;

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
        add_header X-Route api always;
    }

    location ^~ /assets/ {
        alias /srv/app/assets/;
        try_files $uri =404;
        add_header X-Route assets always;
    }

    location / {
        proxy_pass http://127.0.0.1:4173;
        add_header X-Route frontend always;
    }
}
```

When a client calls `/legacy/api/users`:

1. Nginx determines which `server` handles the request.
2. The server-level rule matches `^/legacy/api/(.*)$`, capturing `$1 = users`.
3. The current URI becomes `/api/users`.
4. Nginx searches for a location based on `/api/users`; `location ^~ /api/` is selected.
5. Nginx proxies to `127.0.0.1:3000`. Since `proxy_pass` has **no URI part**, the backend receives the rewritten URI, `/api/users` in this case.

Key insight: **no location for `/legacy/api/` needs to be matched first**. If you write a dedicated location for `/legacy/api/` expecting it to run after the server-level rule above, that location will never see requests already rewritten to `/api/`.

### When is a server-level rewrite helpful?

- Normalizing **a group of legacy paths** before Nginx decides how to handle them.
- Applying a shared rule across the entire virtual host, e.g., stripping an old URL version prefix.
- Routing URIs into an already well-organized location branch, avoiding duplicating rules across locations.

However, **do not use overly broad rules**:

```nginx
# Example not to copy without full understanding:
rewrite ^/(.*)$ /api/$1 last;
```

This regex could rewrite `/assets/logo.png` and `/dashboard` into `/api/...`, preventing static asset and frontend locations from matching as intended. Server-level normalization rules should use specific prefixes and have tests for paths that must remain unaffected.

## 6. Location-level rewrite: runs only after matching

Move the rule into a location:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location ^~ /legacy/api/ {
        rewrite ^/legacy/api/(.*)$ /api/$1 last;
    }

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
        add_header X-Route api always;
    }

    location / {
        proxy_pass http://127.0.0.1:4173;
        add_header X-Route frontend always;
    }
}
```

With `GET /legacy/api/users`:

1. Nginx selects `location ^~ /legacy/api/` based on the initial URI.
2. Inside this location, `rewrite` updates the URI to `/api/users` and uses `last`.
3. Nginx **re-searches location** for the new URI.
4. `location ^~ /api/` is selected and executes `proxy_pass`.

The final outcome matches the server-level example, yet the execution path is **not the same**: `location /legacy/api/` was actually selected and ran its rewrite directive.

### When to choose location-level?

- The rule only makes sense inside a specific prefix or exact location.
- You want the configuration to show clearly which URI group is eligible for rewriting.
- You want to combine rewrite logic with branch-specific behavior, deliberately choosing `last` or `break`.
- You want to prevent a server-wide rewrite from affecting unrelated routes.

Note: using `last` inside a location triggers a **new location lookup pass**. Do not assume other directives in the old location remain active. Rate-limiting, caching, or proxy rules must be placed in the location actually serving the request after re-selection if they are meant to govern the final request.

## 7. Direct comparison via timeline

| Step | Rewrite in `server` | Rewrite in `location` |
| --- | --- | --- |
| Receive `/legacy/api/users` | Receives original URL | Receives original URL |
| First rewrite | Runs before location selection | Runs only after selecting `/legacy/api/` |
| URI after rewrite | `/api/users` | `/api/users` |
| First location selected | `/api/` | `/legacy/api/` |
| Re-select location needed? | Selected for the first time after server rewrite | Yes, when using `last` |
| Final content-handling location | `/api/` | `/api/` |
| Common mistake | Overly broad rule alters every route before matching | Misusing `break` prevents entering the new location |

```mermaid
flowchart LR
    A["GET /legacy/api/users"]
    S["Server rewrite<br/>/api/users"]
    LS["Select location /api/"]
    B["GET /legacy/api/users"]
    LL["Select location /legacy/api/"]
    R["Location rewrite last<br/>/api/users"]
    LF["Re-select location /api/"]
    A --> S --> LS
    B --> LL --> R --> LF
```

Where you put a rewrite is not merely file organization. **Execution phase determines which location sees the request**, affecting both content handlers and policies bound to locations.

## 8. `last` and `break`: two different results in `location`

Consider a backend API actually handling path `/users`. Nginx wants to convert public URI `/old/users` to `/users`.

### Example A — `last` selects a new location

```nginx
location ^~ /old/ {
    rewrite ^/old/(.*)$ /$1 last;
}

location /users {
    proxy_pass http://127.0.0.1:3000;
    add_header X-Route users always;
}

location / {
    return 404;
}
```

Request `/old/users` starts at `/old/`, rewrites to `/users`, then Nginx re-searches locations and picks `/users`. The proxy handler in the new location is used.

### Example B — `break` keeps the current location

```nginx
location ^~ /old/ {
    rewrite ^/old/(.*)$ /$1 break;

    proxy_pass http://127.0.0.1:3000;
    add_header X-Route old-break always;
}

location /users {
    return 410;
}
```

Request `/old/users` has its URI changed to `/users`, yet **continues processing with `location ^~ /old/`**. It is proxied to the backend from this same location; `location /users` is not re-selected. The response can carry `X-Route: old-break` if added in this branch.

### Decision tree

```text
GET /old/users
      |
      v
location /old/
      |
      +-- rewrite ... /users last
      |        |
      |        +-- find location /users
      |                 |
      |                 +-- handle via location /users
      |
      +-- rewrite ... /users break
               |
               +-- do not search for new location from this rewrite
               +-- continue handling via location /old/
```

**Real-world trap:** using `break` and assuming Nginx will enter `location /users` to run `proxy_pass` can leave the request stuck in the old location with an unwanted handler or returning `404`. Conversely, using `last` when needing to keep the current handler can drop the request into a fallback or another regex location.

## 9. Interaction between `rewrite` and `proxy_pass`

When Nginx acts as a reverse proxy, there are **two path-changing mechanisms** to separate:

1. `rewrite` alters the current URI during request processing.
2. `proxy_pass` **with a URI part** can replace the location-matched URI prefix with the URI configured in the upstream address.

### Case without rewrite

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

When the client calls `/api/users`, Nginx replaces `/api/` with `/`, so the backend receives `/users`.

Without a trailing slash after the port:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

`proxy_pass` has no URI part, so without rewrites the backend typically receives `/api/users`.

### Case with `rewrite ... break` inside a proxy location

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 break;
    proxy_pass http://127.0.0.1:3000/;
}
```

When **the URI is changed by a rewrite with `break` and stays in that same location**, Nginx ignores the `/` URI part declared in `proxy_pass` and forwards the **full modified URI** to the upstream. With `/legacy/users`, the backend receives `/api/users`, not `/users`.

To make the config self-documenting, prefer writing:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 break;
    proxy_pass http://127.0.0.1:3000;
}
```

Both produce the rewritten URI in that specific situation, but the form **without a URI part on `proxy_pass`** keeps readers from guessing the backend path wrong.

### Case with `rewrite ... last`

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 last;
}

location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

With `/legacy/users`, Nginx re-selects location `/api/` and then `proxy_pass .../` **strips the `/api/` prefix**. The backend receives `/users`. This differs from the `break` example above.

| Key configuration | Client URI | Final processing location | Backend URI |
| --- | --- | --- | --- |
| `rewrite ... /api/$1 break; proxy_pass http://backend;` in `/legacy/` | `/legacy/users` | `/legacy/` | `/api/users` |
| `rewrite ... /api/$1 last;`, then `location /api/ { proxy_pass http://backend; }` | `/legacy/users` | `/api/` | `/api/users` |
| `rewrite ... /api/$1 last;`, then `location /api/ { proxy_pass http://backend/; }` | `/legacy/users` | `/api/` | `/users` |

These results assume simple prefix locations without additional `rewrite`s, variables in `proxy_pass`, or other internal redirects. When using regex locations, named locations, or variables, `proxy_pass` URI mapping rules differ; test real cases.

## 10. URI, query string, and `$uri` / `$request_uri` variables

A typical request may contain:

```http
GET /legacy/users?role=editor&page=2 HTTP/1.1
Host: app.example.test
```

In Nginx:

- `$request_uri` represents the **original request URI** with query string (e.g., `/legacy/users?role=editor&page=2`).
- `$uri` is the current normalized URI, **excluding the query string**; its value can change after rewrites or internal redirects.
- `$args` is the current query string (e.g., `role=editor&page=2`).
- `$is_args` is `?` if `$args` is non-empty, otherwise an empty string.

```nginx
rewrite ^/legacy/(.*)$ /api/$1 last;
```

By default, if replacement does not declare a query part, existing request arguments are preserved. Examples:

| Original request | New URI after rewrite | Remaining query |
| --- | --- | --- |
| `/legacy/users` | `/api/users` | None |
| `/legacy/users?role=editor` | `/api/users` | `role=editor` |
| `/legacy/v2/orders?id=7&page=2` | `/api/v2/orders` | `id=7&page=2` |

### Deliberately replacing and dropping old queries

If replacement contains a new query, Nginx typically **appends the old query string** afterward. Example:

```nginx
rewrite ^/old-search$ /search?source=legacy last;
```

With request `/old-search?q=nginx`, the resulting URI/query used next can become `/search?source=legacy&q=nginx`.

To **strip the old query string**, append `?` to the end of replacement:

```nginx
rewrite ^/legacy/item/(.*)$ /api/item/$1? last;
```

With `/legacy/item/42?debug=1`, the new URI is `/api/item/42`, with `debug=1` gone. Dropping queries can break pagination, filtering, or request signatures; apply only when business logic requires it.

You can also explicitly redirect with queries using `return` and `$request_uri` in host migration tasks:

```nginx
return 308 https://app.example.test$request_uri;
```

This example should be used in the **HTTP server** responsible for host/HTTPS redirects. Avoid generating redirects based on an uncontrolled `Host` if it could lead to open redirects or redirects to unintended domains.

### Impact on caching and authentication

A rewrite can route a request into a `location` using a different `proxy_cache` or `limit_req`. Cache keys may depend on `$uri`, `$request_uri`, `$args`, hostnames, or custom variables, so changing the URI can change keys or map multiple URIs onto the same resource. For APIs with private data, check key selection, `Authorization`/cookies, and access controls.

Specifically, never expect `$request_uri` to automatically reflect a rewritten URI. If used in a cache key, log, or upstream header, it may still represent the original URI rather than the current URI.

## 11. `return` and redirects: when is `rewrite` unnecessary?

If the goal is instructing the client **to visit a new URL**, `return` usually expresses it more clearly than an unnecessary regex rewrite.

```nginx
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}
```

Code `308 Permanent Redirect` preserves method and body per HTTP standards when clients follow redirects. Code `301` is also a permanent redirect, yet converting POST to GET exists in some clients for historical compatibility; pick the code matching target clients and API semantics.

For a specific path:

```nginx
location = /old-login {
    return 308 /login;
}
```

Nginx returns an HTTP response with `Location` pointing to `/login`; the client makes a new request if it chooses to follow. This is **not** an internal rewrite.

Use `rewrite ... redirect` or `rewrite ... permanent` when regex and capture groups are genuinely needed to build `Location`:

```nginx
location ~ ^/old-docs/(.*)$ {
    rewrite ^/old-docs/(.*)$ /docs/$1 permanent;
}
```

This example changes `/old-docs/install` to `/docs/install` with HTTP 301. If only changing one exact route, `return 301 /docs/install;` is simpler.

### Client response comparison

| Configuration | What the client receives | Does client see the new URL right away? |
| --- | --- | --- |
| `rewrite ^/old$ /new last;` | One response for the resource after internal rewrite | No |
| `rewrite ^/old$ /new redirect;` | `302` with `Location` | Yes, if client follows redirect |
| `rewrite ^/old$ /new permanent;` | `301` with `Location` | Yes, if client follows redirect |
| `return 308 /new;` | `308` with `Location` | Yes, if client follows redirect |

You cannot verify an internal rewrite solely by looking at the browser address bar. Inspect response headers/logs or an echo endpoint to see the actual route and URI.

## 12. Relationship between `rewrite`, `try_files`, and internal redirects

`rewrite` is not the only way Nginx finds another handler for a URI. `try_files` can also trigger an **internal redirect** when checked files do not exist.

SPA frontend example:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    root /srv/app/dist;

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
    }

    location ^~ /assets/ {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Request `/dashboard`:

1. Nginx selects `location /`.
2. `try_files` checks `/srv/app/dist/dashboard` and the corresponding directory path.
3. If missing, `try_files` transfers internally to `/index.html`.
4. Nginx processes the new URI and returns the HTML file so the SPA client-side router displays `/dashboard`.

This requires no HTTP redirect to `/index.html`: the browser URL stays `/dashboard`.

For APIs, avoid letting missing API routes fall back to frontend HTML, because clients expecting JSON may receive `200 text/html`, making debugging difficult. Similarly, `/assets/missing.js` should return `404` rather than `index.html` contents.

**Placing `rewrite` and `try_files` back-to-back does not guarantee top-to-bottom execution order as readers might assume.** `rewrite` belongs to the rewrite phase, while `try_files` runs in a later phase; after an internal redirect, locations can be re-selected. To understand where a request goes, trace actual phases and locations rather than just reading config lines top-to-bottom.

## 13. Directive ordering and `if` pitfalls

Directives of `ngx_http_rewrite_module` execute in order within each respective phase. Inside a `server` or `location`, the order of `rewrite`/`return` directives can yield different results when one rule modifies the URI before the next rule evaluates.

```nginx
server {
    listen 8080;

    rewrite ^/v1/(.*)$ /api/$1;
    rewrite ^/api/legacy/(.*)$ /api/$1 last;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

If `/v1/legacy/users` arrives, the first rule can change the URI to `/api/legacy/users`; the second rule continues inspecting the new URI and changes it to `/api/users`. This example omits a flag on the first rule to show how rewrites in the same set can execute sequentially.

Nginx allows `if` from the rewrite module in `server` and `location` contexts. However, inside `location`, certain combinations of `if` with content-handling directives have unpredictable semantics and cause subtle config bugs. When only redirecting by path, **exact/prefix locations or `return`** are usually clearer:

```nginx
# Readable and easy to test:
location = /obsolete {
    return 410;
}
```

Instead of building a complex conditional chain:

```nginx
# Not recommended for simple problems:
if ($uri = /obsolete) {
    return 410;
}
```

`if` is not completely "banned," yet you must understand it runs inside the rewrite module and use it only when conditions have been tested, especially alongside `proxy_pass`, `try_files`, or handler changes.

## 14. Rewrite loops and `500` errors

Nginx permits repeating location lookups after URI rewrites, but enforces a cycle cap to avoid infinite processing.

**Intentionally wrong** configuration example:

```nginx
server {
    listen 8080;

    location = /a {
        rewrite ^ /b last;
    }

    location = /b {
        rewrite ^ /a last;
    }
}
```

Request `/a` follows:

```text
/a -> location = /a
       rewrite last -> /b
/b -> location = /b
       rewrite last -> /a
/a -> location = /a
       rewrite last -> /b
...
```

Because each iteration changes the URI and re-searches locations, Nginx can terminate with **HTTP 500 Internal Server Error** upon exceeding the internal redirection limit. Logs may record a rewrite/internal redirection cycle message.

Avoid:

- Rewrite A → B then location B rewrites back to A.
- Using `last` inside a location where the new URI still matches a rewrite rule forming a cycle.
- Combining `try_files`/`error_page` and `rewrite` so fallback loops back onto itself.

**Remediation:** trace URI state transitions, ensure each rewrite progresses toward a stable URI or a terminal content handler; use `break` when keeping the current handler, or switch to `return` if clients should navigate externally.

Never simply raise timeouts or worker counts when hitting a `500` loop. The root cause is routing logic, not performance.

## 15. Complete practical example: old API, new API, and static assets

Suppose the lab machine has:

- API backend listening on `127.0.0.1:3000`, supporting route `/api/users`.
- Frontend listening on `127.0.0.1:4173`.
- File `/srv/app/assets/main.css` present and readable by Nginx.
- Client testing on port `8080` with `Host: app.example.test`.

Goals:

1. `/legacy/api/users` rewrites URI **in server phase** to `/api/users`.
2. `/v1/users` rewrites URI **in location phase with `last`** to `/api/users`.
3. `/debug-api/users` rewrites to `/api/users` with **`break`** while keeping the debug location.
4. `/assets/*` serves static files; `/` and remaining routes forward to the frontend.
5. `/old-login` returns an HTTP 308 redirect to `/login`.

Configuration placed inside the `http` context (e.g., in `conf.d/app.conf` if `nginx.conf` includes that directory):

```nginx
log_format rewrite_trace
    '$remote_addr "$request" host=$host '
    'request_uri="$request_uri" current_uri="$uri" args="$args" '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status request_time=$request_time';

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/rewrite-access.log rewrite_trace;
    error_log  /var/log/nginx/rewrite-error.log warn;

    # Server level: runs before location selection.
    rewrite ^/legacy/api/(.*)$ /api/$1 last;

    # Exact redirect: client receives 308.
    location = /old-login {
        return 308 /login;
    }

    # Location level: re-selects location after rewrite.
    location ^~ /v1/ {
        rewrite ^/v1/(.*)$ /api/$1 last;
    }

    # Location level: stays in old location after rewrite.
    location ^~ /debug-api/ {
        rewrite ^/debug-api/(.*)$ /api/$1 break;

        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route debug-break always;
    }

    # Target API branch.
    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route api always;
    }

    # Static files.
    location ^~ /assets/ {
        alias /srv/app/assets/;
        try_files $uri =404;
        add_header X-Route assets always;
    }

    # Frontend fallback.
    location / {
        proxy_pass http://127.0.0.1:4173;
        proxy_set_header Host $host;
        add_header X-Route frontend always;
    }
}
```

Explanation of choices:

- `location ^~ /api/` and `location ^~ /assets/` reduce the risk of other regex locations hijacking requests from these two branches.
- In `/api/`, `proxy_pass` has no URI part so the backend receives `/api/users`. If the backend defines route `/users`, design a different mapping.
- `/debug-api/` uses `break` and `proxy_pass` without a URI part, so the backend also receives `/api/users` while the response uses the debug location's config.
- `X-Route` only verifies which branch ran in the lab; remove or adjust per production header policies.
- `log_format` must live in the `http` context; if the site file is included inside `http`, do not wrap it in another `http { ... }` block.
- The lab uses HTTP. In public deployments, configure TLS/HTTPS, hostnames, firewalls, proxy chains, and access controls per real infrastructure.

### Request prediction table

| Request to Nginx | Where does rewrite happen? | Post-rewrite URI | Location handling response | Expectation |
| --- | --- | --- | --- | --- |
| `/legacy/api/users` | Server | `/api/users` | `^~ /api/` | Proxy API, `X-Route: api` |
| `/legacy/api/users?role=dev` | Server | `/api/users` + query | `^~ /api/` | API receives query `role=dev` |
| `/v1/users` | Location `/v1/` with `last` | `/api/users` | `^~ /api/` | Proxy API, `X-Route: api` |
| `/debug-api/users` | Location `/debug-api/` with `break` | `/api/users` | Keeps `^~ /debug-api/` | Proxy API, `X-Route: debug-break` |
| `/api/users` | No rewrite needed | `/api/users` | `^~ /api/` | Proxy API |
| `/assets/main.css` | None | `/assets/main.css` | `^~ /assets/` | Static file |
| `/dashboard` | None | `/dashboard` | `/` | Proxy frontend |
| `/old-login` | HTTP redirect | No internal rewrite | `= /old-login` | `308` to `/login` |

**Edge path note:** `/v1` does not match `location ^~ /v1/` because it lacks the trailing slash. Under this example config, it falls into the frontend fallback. If `/v1` needs specific behavior, add an exact location or explicit rule.

## 16. Testing with `curl` and logs

### Verify configuration before applying

```bash
sudo nginx -t
sudo nginx -T
```

If checks pass, apply per environment (e.g., Linux with systemd):

```bash
sudo systemctl reload nginx
```

`nginx -T` prints all loaded configuration, useful when multiple include files and regex locations exist. Output can expose internal config; manage sharing appropriately.

### Send requests to the right virtual host

Use `curl` with a `Host` header when testing locally:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/legacy/api/users

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/v1/users

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/debug-api/users

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/api/users

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/assets/main.css

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/old-login
```

Key expectations:

- `/legacy/api/users` and `/v1/users`: header `X-Route: api` when reaching the API handler.
- `/debug-api/users`: header `X-Route: debug-break` because the debug location is retained.
- `/assets/main.css`: header `X-Route: assets` if the file exists or response is produced by the asset branch.
- `/old-login`: HTTP `308` with `Location` pointing to `/login`; **no** new request to `/login` unless `curl` follows redirects.

The final HTTP status on proxy branches also depends on the backend. A `404` returned by the backend can appear alongside `X-Route: api`, proving **the right location was selected while the backend lacks that route**.

To inspect a multi-step redirect chain, use:

```bash
curl -IL -H 'Host: app.example.test' \
  http://127.0.0.1:8080/old-login
```

`-L` allows `curl` to follow redirects; omit `-L` when specifically checking the initial redirect response.

### Read both original URI and current URI in logs

Hypothetical log line:

```text
192.0.2.10 "GET /legacy/api/users HTTP/1.1" host=app.example.test request_uri="/legacy/api/users" current_uri="/api/users" args="" status=200 upstream=127.0.0.1:3000 upstream_status=200 request_time=0.018
```

Here `request_uri` preserves the original path, while `current_uri` reflects the URI after rewrite. Logs confirm a rewrite happened, yet to know which path the backend **actually** received (especially if `proxy_pass` has a URI or other rewrites exist), inspect backend logs or an echo endpoint.

Verify via access/error logs and response headers instead of guessing from config files:

```bash
sudo tail -n 100 /var/log/nginx/rewrite-access.log
sudo tail -n 100 /var/log/nginx/rewrite-error.log
```

In some environments, log filenames differ or logs go to container stdout/stderr. If Nginx runs in a container, check `docker logs` and `access_log`/`error_log` config.

## 17. Common errors and investigation guide

| Symptom | Possible cause | Verification method |
| --- | --- | --- |
| Request hits `/legacy/api/` yet `/legacy/` handler never runs | Server-level rewrite altered URI before location selection | Check phase ordering, `$uri`, and `$request_uri` |
| `rewrite ... last` does not keep current location config | `last` triggers finding a new location | Check selected location after rewrite and regex/prefix rules |
| `rewrite ... break` does not switch to new location | `break` stays in current location | Inspect old location's handler and headers/logs |
| Backend receives `/users` instead of `/api/users` | `proxy_pass` has `/` URI part that replaced prefix | Compare `proxy_pass http://backend/;` and `proxy_pass http://backend;` |
| Backend receives `/api/users` even though `proxy_pass` says `http://backend/` | `rewrite ... break` in same location caused `proxy_pass` URI part to be ignored | Check rewrite flag, backend logs |
| Query string preserved unintentionally | Rewrite preserves old query by default | Check replacement query and trailing `?` |
| Query string disappears | Rewrite replacement ends with `?` or another rule changed query | Check `$args` and client URL |
| Browser keeps same URL yet shows new content | Internal rewrite | Check whether 3xx/`Location` response exists |
| Redirect goes to strange URL or loops | Multiple `return`/`rewrite` rules or TLS proxy misdetecting scheme | Use `curl -I`, `curl -IL`, and per-hop logs |
| HTTP `500` after rewrite chain | Internal redirection cycle | Read error log, trace URI and location steps |
| API 404 while Nginx runs fine | Wrong URI mapping to backend or missing backend route | Log URI/`$upstream_addr`, call backend directly |
| Rewrite works on one site but fails on another | Different `server_name`, `listen`, or `include` | `nginx -T`, `Host` header, and actual listening IP/port |
| `location ~` steals requests unexpectedly | Regex can override normal prefix | Check location precedence; consider `^~` |

### Boundary-by-boundary diagnosis

When troubleshooting an error, answer in order:

1. **Which server received the request?** Identify IP/port, `Host`/SNI, and `server_name`.
2. **Did server rewrite alter the URI?** Compare `$request_uri` vs. `$uri`; inspect server-level rules.
3. **What was the first location?** Based on the URI at matching time and exact/prefix/regex rules.
4. **Did location rewrite use `last` or `break`?** Check whether a new location was picked or the old handler stayed.
5. **Does `proxy_pass` have a URI?** Check replaced prefix and actual path received by backend.
6. **Who returned the final HTTP status?** Nginx, frontend, or backend; inspect `$upstream_status` and error logs.

Phase-by-phase analysis avoids fixing the wrong layer. For example, `502` typically reflects a failed Nginx → upstream connection, whereas `404` may originate from a static location or a backend receiving the wrong URI.

## 18. Notes when scaling real-world configurations

### Virtual hosts and HTTPS

Server-level rewrites only run in the **selected server block**. If one domain has an HTTP port 80 server and an HTTPS port 443 server, they are two separate blocks; rewrite rules must be placed in the right block. A `return 308 https://app.example.test$request_uri;` in the HTTP server redirects clients to HTTPS; it does not automatically run `/legacy` rewrite rules inside the HTTPS server.

With a CDN/load balancer in front, watch out for HTTP ↔ HTTPS redirects across multiple tiers creating loops. Use fixed target hostnames where possible and trust original-protocol headers only when sent by verified/trusted proxies.

### Rate limiting, access control, and caching

Because `rewrite ... last` can pick a new location, `limit_req`, `allow`/`deny`, authentication, and `proxy_cache` rules must be verified on the **handler actually processing the request**. A protection rule placed in an old location that `rewrite ... last` leaves does not guarantee access controls apply as expected in the new location.

For user-specific API data, check `Cache-Control`, cookies, and `Authorization` when caching; avoid caching sensitive responses together simply because multiple post-rewrite URLs map to the same URI.

### WebSocket and gRPC

If a `/ws/` path is rewritten to a WebSocket backend, the final location must configure upgrade headers and appropriate timeouts. For gRPC, the final location typically uses `grpc_pass` and HTTP/2 per architecture. A `rewrite` changing the URI does not turn an ordinary HTTP request into WebSocket or gRPC or add required proxy directives automatically.

### Load balancing and containers

With an `upstream` containing multiple servers, rewrites govern **URI and location**, while `upstream`/load-balancing algorithms pick the actual backend endpoint. In Docker Compose, `127.0.0.1` inside the Nginx container points to that container itself; use service DNS names and internal ports when backends live in separate containers.

These considerations explain why you must observe **both the route and the upstream** after implementing a rewrite.

## 19. Self-check exercises

**Exercise 1.** Given server-level rule `rewrite ^/old/(.*)$ /api/$1 last;` and two locations `/old/`, `/api/`. Which location is selected first for `/old/items`?

*Suggested answer:* The server-level rule changes the URI to `/api/items` **before** location lookup; `location /api/` is selected. `location /old/` is not a mandatory step on the path.

**Exercise 2.** Move the same rule into `location /old/` with flag `last`. What differs?

*Suggested answer:* Nginx selects `location /old/` first, rewrites to `/api/items`, then **re-searches** and selects `location /api/`.

**Exercise 3.** Change `last` to `break` inside `location /old/`, and place `proxy_pass http://backend;` directly in that location. Does Nginx search for `location /api/`?

*Suggested answer:* No, because `rewrite ... break` keeps the old location. Nginx uses the proxy handler in `/old/` and sends the modified URI to the backend.

**Exercise 4.** With `location /api/ { proxy_pass http://backend/; }`, client calls `/api/items?page=2`. What path/query does the backend normally receive?

*Suggested answer:* `/items?page=2`; the URI part of `proxy_pass` replaced the `/api/` prefix.

**Exercise 5.** With `rewrite ^/legacy/(.*)$ /api/$1? last;`, client calls `/legacy/users?role=admin`. Is the query preserved?

*Suggested answer:* No. The trailing `?` on replacement removes the original query string.

**Exercise 6.** Browser shows `/legacy/users` while Nginx logs `request_uri=/legacy/users`, `uri=/api/users`. Is this an HTTP redirect?

*Suggested answer:* Not necessarily—there is no evidence of a redirect. This matches an **internal rewrite** pattern; inspect whether the response had a 3xx code and `Location` header.

**Exercise 7.** Two exact locations `/a` and `/b` each `rewrite ... last` to each other. What can happen?

*Suggested answer:* An internal redirection cycle; Nginx halts after the loop limit and can return HTTP 500; check the error log.

**Exercise 8.** An internal API is protected by `allow`/`deny` in `location /legacy/private/`, which then `rewrite ... last` to `/api/private/`. What must you audit?

*Suggested answer:* The final request is handled in `location /api/private/`. Place/verify protection rules at the final handler rather than assuming the old location's rules carry over after re-selection.

**Exercise 9.** `/old-login` must return a permanent redirect preserving POST for standards-compliant clients. Should you use an internal rewrite or a redirect?

*Suggested answer:* Use an **HTTP redirect**, e.g., `return 308 /login;`, if the app/clients accept that redirect semantics. Internal rewrites do not tell clients to switch URLs.

**Exercise 10.** In the lab, `/debug-api/users` returned `X-Route: debug-break` while `/v1/users` returned `X-Route: api`. What do the two results prove?

*Suggested answer:* `break` keeps the debug location as the handler, whereas `last` causes Nginx to select the API location after changing the URI.

## 20. Takeaways

- **Server-level rewrites** run before location lookup; they can change the URI so Nginx picks a different location from the start.
- **Location-level rewrites** run only after a location is selected; with `last` Nginx finds a new location, with `break` it stays in the current location.
- **Internal rewrites** do not change the URL seen by the client; **HTTP redirects** return 3xx and `Location` so clients request another URL.
- **`proxy_pass` with a URI part** can replace a location prefix; this rule has an exception when the URI was rewritten with `break` inside the same location.
- **`$request_uri` differs from `$uri`**; query strings must be checked separately. A trailing `?` on a rewrite replacement can deliberately strip the old query.
- **Route tests must cover both the URI and final handler**: use `nginx -t`/`-T`, `curl`, response headers, access logs, and backend logs. Catch loops, redirect chains, and skipped protection rules upon location re-selection early.

### Official references

- [NGINX — ngx_http_rewrite_module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): execution order, `rewrite`, `last`, `break`, `return`, and loop limits.
- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): selecting exact, prefix, and regex locations.
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): URI mapping when proxying and the `rewrite ... break` case.
- [NGINX — ngx_http_core_module: try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files): file lookup and internal redirects.
- [NGINX — Controlling nginx](https://nginx.org/en/docs/control.html): validating, reloading, and worker lifecycle.
