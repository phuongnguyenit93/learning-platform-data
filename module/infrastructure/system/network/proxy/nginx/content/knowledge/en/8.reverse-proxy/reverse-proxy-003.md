# Differences Between `proxy_pass` With and Without a Trailing URI

## 1. Why Can a Single Slash Change the Backend Path?

In Nginx, the `proxy_pass` directive forwards HTTP requests from clients to a backend server or `upstream` group. It is the core building block when Nginx acts as a **reverse proxy**, and can be combined with virtual hosts, `location`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC via corresponding mechanisms, access control, and logging.

The two configurations below look nearly identical, yet **do not share the same semantics**:

```nginx
# Without a URI part after the upstream address:
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}

# With a "/" URI part after the upstream address:
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

For the request `GET /api/products?id=42`, in the normal case with no rewrites:

- **Without a URI after the address**: the backend receives `/api/products?id=42`.
- **With URI `/` after the address**: the backend receives `/products?id=42`.

The trailing `/` is not just for "formatting a nicer URL." It creates **a URI part** for `proxy_pass` and triggers the **location prefix replacement** rule whenever Nginx can determine the URI portion to replace.

This lesson belongs to the **Reverse proxy** chapter of the `NETWORK_PROXY_NGINX` module. The goal is to explain this routing mechanism accurately to avoid 404 errors when mapping from public URLs to backend URLs, while also understanding exceptions involving `rewrite`, regex locations, variables, and normalized URIs.

After this lesson, you will be able to:

1. Distinguish `proxy_pass` with a URI from without a URI without confusing the trailing `/`.
2. Predict the path and query string received by the backend when using prefix locations.
3. Explain the roles of `$uri`, `$request_uri`, and normalized URIs.
4. Determine how to use `proxy_pass` in regex/named locations and with `rewrite ... break`.
5. Build a local test using Nginx and `curl` to observe the exact path received by the backend.
6. Diagnose errors caused by wrong prefixes, missing slashes, unexpected 301s, 404s, or 502s.

## 2. Identifying the Address Part and the URI Part in `proxy_pass`

General syntax:

```nginx
proxy_pass URL;
```

Examples:

```nginx
proxy_pass http://backend;
proxy_pass http://backend/;
proxy_pass http://backend/service/;
proxy_pass http://127.0.0.1:9000;
proxy_pass http://127.0.0.1:9000/;
proxy_pass https://api.example.test/v2/;
```

For these URLs:

| Value of `proxy_pass` | Upstream Address | URI Part After Address |
|---|---|---|
| `http://backend` | `backend` | None |
| `http://backend/` | `backend` | Yes, equal to `/` |
| `http://backend/service/` | `backend` | Yes, equal to `/service/` |
| `http://127.0.0.1:9000` | `127.0.0.1:9000` | None |
| `http://127.0.0.1:9000/` | `127.0.0.1:9000` | Yes, equal to `/` |
| `https://api.example.test/v2/` | `api.example.test` over HTTPS | Yes, equal to `/v2/` |

Distinguish the **upstream address** from the **URI of the upstream request**. Changing hostname, port, or `http`/`https` does not determine whether a prefix is stripped. Whether Nginx replaces any path segment depends primarily on **whether `proxy_pass` has a URI** and the `location` type / request processing steps.

The name `backend` in the examples represents a properly resolved hostname or a declared `upstream` group name in Nginx. When using a hostname address, verify DNS resolution behaves as expected under the active configuration style.

### An Easy Rule to Remember

```text
Client: GET /api/products?limit=10

location /api/ {
    proxy_pass http://backend;
}
                 └─────────────> Backend: /api/products?limit=10

location /api/ {
    proxy_pass http://backend/;
}
                 └─────────────> Backend: /products?limit=10
```

In this example, `/api/` is the **matched location prefix**. The trailing `/` in `proxy_pass` is the **replacement URI**.

## 3. Case Without a URI: `proxy_pass http://backend;`

Configuration:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

`proxy_pass` has only **scheme + address**; there is no `/` or path after the address.

If Nginx receives:

```http
GET /api/products?page=2 HTTP/1.1
Host: api.example.test

```

and the request URI has not been altered during processing, the upstream receives a request target matching the original URI:

```http
GET /api/products?page=2 HTTP/1.1
```

Key point: this is the **no-URI** behavior of `proxy_pass`, not `location /api/` deciding on its own to keep or strip the prefix. With an unmodified URI, Nginx forwards the request URI **in the form the client sent**, according to proxy module rules.

This case is suitable when:

- The backend itself defines routes under `/api/`, matching the public URL.
- Nginx serves solely as an entry point and does not need to remap the path structure.
- The backend needs the original URI for routing, inspection, or request-signing conventions.

However, there is an important exception: **if the current URI has been modified during request processing**, a no-URI `proxy_pass` can send **the current normalized and modified URI** instead of the original form. This applies particularly to `rewrite` and internal redirects, explained in a later section.

Do not interpret "without a URI always preserves the exact byte-for-byte client URL in every situation." In configurations with rewrites, that may not hold.

## 4. Case With a URI: `proxy_pass http://backend/;`

Configuration:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000/;
    }
}
```

The trailing `/` after the address is a **URI part** declared in `proxy_pass`.

In a **standard prefix location**, Nginx identifies the portion of the normalized URI matching the location and replaces that portion with the URI written in `proxy_pass`:

```text
Client URI being processed: /api/products
Location prefix:            /api/
proxy_pass URI:             /
Remaining part:             products

URI sent to upstream:       /products
```

If the request has query `?page=2` and no rewrite alters the arguments, the backend receives:

```http
GET /products?page=2 HTTP/1.1
```

An intuitive description for a **simple prefix location**:

```text
Upstream URI = URI in proxy_pass
             + remaining path after location prefix
             + corresponding query string
```

This is a **path-composition rule**, not arbitrary string concatenation of the client's full URL. It applies when Nginx can identify the prefix to replace on the normalized URI. Regex/named locations, `rewrite ... break`, and variables in `proxy_pass` follow distinct rules.

### Replacing with Another Prefix

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/internal/v2/;
}
```

For `/api/products`:

```text
/api/products
      │
      └── Strip prefix /api/
          and replace with /internal/v2/

Backend receives: /internal/v2/products
```

You can use this pattern when the public API wants a clean path while the backend routes under `/internal/v2/`.

## 5. Trailing Slashes in Both `location` and `proxy_pass`

Two trailing slashes are frequently confused:

- The trailing slash in `location /api/` is **part of the prefix to match**.
- The trailing slash in `proxy_pass http://backend/;` is **part of the replacement URI**.

### 5.1. Comparison Table of Four Configurations

Suppose the client sends `GET /api/products`, Nginx uses a **prefix location**, and there is no rewrite:

| Location | `proxy_pass` | URI Typically Received by Backend |
|---|---|---|
| `/api/` | `http://backend` | `/api/products` |
| `/api/` | `http://backend/` | `/products` |
| `/api/` | `http://backend/v2/` | `/v2/products` |
| `/api/` | `http://backend/v2` | `/v2products` |

The last row is commonly a **bug caused by a missing `/` separator**. Nginx concatenates the replacement URI `/v2` with the remainder `products`, producing `/v2products` rather than inserting a slash automatically.

Compare the two forms closely:

```nginx
# Remainder "products" is joined after "/v2/":
location /api/ {
    proxy_pass http://backend/v2/;
}

# Remainder "products" is joined directly onto "/v2":
location /api/ {
    proxy_pass http://backend/v2;
}
```

When mapping a subpath, a practical convention is **prefix location ending in `/` and target URI also ending in `/`**. If the backend needs to keep `/api/`, **omit the URI part completely** in `proxy_pass`.

### 5.2. A Prefix Without a Trailing Slash Can Match Unintended Paths

```nginx
location /api {
    proxy_pass http://backend/;
}
```

The prefix `/api` also matches `/apix` and `/apiary` because this is simple string prefix matching. Prefix replacement can then produce unexpected URIs.

If the goal is to group routes under `/api/`, write `location /api/` and handle `/api` separately if needed. Also pay attention to how Nginx automatically redirects paths missing a trailing slash.

### 5.3. An Exact Request to `/api` Can Receive 301

When a prefix location **ends in a slash** and uses `proxy_pass` or certain similar pass directives, Nginx can automatically return **301** to append a trailing slash for a request matching the prefix without the slash:

```nginx
location /api/ {
    proxy_pass http://backend/;
}
```

A client sending `GET /api` may receive a 301 to `/api/` due to this automatic behavior. It is not a backend error. If different behavior is desired, configure an explicit exact location:

```nginx
location = /api {
    return 301 /api/;
}

location /api/ {
    proxy_pass http://backend/;
}
```

In this example, the exact location states the external redirect intent explicitly. If you want the backend to handle `/api` directly, replace `return` with an appropriate handler and check the URI the backend receives.

## 6. Normalized URI Rules and Original URL

A deeper distinction is that Nginx separates:

- **Original URI sent by the client**, viewable via `$request_uri`.
- **Current normalized URI**, observable approximately via `$uri` and `$args`.
- **Constructed upstream URI**, depending on `proxy_pass` and request processing state.

For example, the client sends a path with two consecutive slashes:

```text
GET /api//products?x=1
```

With the common setting `merge_slashes on`, Nginx normalizes the path for location matching and processing to `/api/products`.

- `proxy_pass http://backend;` **without a URI** and an unmodified request can forward the original client URI form `/api//products?x=1`.
- `proxy_pass http://backend/;` **with a URI** replaces the prefix on the normalized URI, usually forwarding `/products?x=1`.

In real environments, URLs with `%XX`, dot segments, or multiple slashes can also be normalized per Nginx rules. Thus, the difference is not only "stripping a prefix" but also **which URI representation is sent to the backend**.

**Never place an authorization policy at only one layer assuming frontend and backend always normalize every URI form identically.** When routing to a backend has security implications, test URIs containing percent-encoding, unusual paths, and normalization rules at each layer.

### Useful Variables for Inspection

| Variable | Value and Purpose |
|---|---|
| `$request_uri` | Original URI sent by the client, usually including query string |
| `$uri` | Current normalized URI path, modifiable by rewrites/internal redirects |
| `$args` | Current query string, which may be modified |
| `$upstream_addr` | Backend address actually contacted |
| `$upstream_status` | Status from the backend during the upstream phase |

**Note:** `$uri` visible on the frontend Nginx side is not necessarily the URI received by the backend when `proxy_pass` has a URI. The URI part of `proxy_pass` can construct a different upstream path **without changing the frontend `$uri` to that path**. To be certain, log or echo the **request target at the backend**.

## 7. Is the Query String Lost When Stripping a Prefix?

In normal prefix-location examples, having or omitting a URI after `proxy_pass` **does not inherently discard the query string**.

```nginx
location /api/ {
    proxy_pass http://backend/;
}
```

Request:

```http
GET /api/products?page=2&sort=asc HTTP/1.1
```

usually becomes:

```http
GET /products?page=2&sort=asc HTTP/1.1
```

If there is no URI part after the upstream:

```nginx
location /api/ {
    proxy_pass http://backend;
}
```

the backend receives `/api/products?page=2&sort=asc` if the request URI was not changed.

Comparison table:

| Component | No URI (`http://backend`) | With URI (`http://backend/`) |
|---|---|---|
| Initial path | `/api/products` | `/api/products` |
| Path sent to backend | `/api/products` | `/products` |
| Initial query string | `page=2&sort=asc` | `page=2&sort=asc` |
| Query typically received by backend | `page=2&sort=asc` | `page=2&sort=asc` |

When `rewrite` intentionally modifies `$args`, when a replacement contains `?`, or when `proxy_pass` uses variables or complex URIs, query handling may differ. Determine precisely **which directive generates the final query string**.

For instance, `rewrite ^/old$ /new? last;` drops the old query per rewrite syntax; that is an effect **of `rewrite`**, not of whether `proxy_pass` has a trailing slash.

## 8. Complete Lab with a URI-Echoing Backend

The surest way to understand `proxy_pass` is to create a backend that simply returns the path it receives, then compare each proxy style.

### 8.1. Configuring Two Logical Nginx Servers on the Same Machine

The example below uses Nginx as **both proxy and simulated backend**, requiring no external Node.js/Python app. The backend listens on `127.0.0.1:19000`; the proxy listens on `127.0.0.1:18080`. These ports are examples and must be free.

Place the `server` blocks inside the `http` context of a test Nginx configuration. On some Linux installations, `/etc/nginx/conf.d/*.conf` is already included from `http`, so do not nest a new `http` block inside that file.

```nginx
# Simulated backend: prints the exact URI it received.
server {
    listen 127.0.0.1:19000;
    server_name backend.test;
    default_type text/plain;

    location / {
        return 200 "backend_request_uri=$request_uri\nbackend_uri=$uri\nbackend_args=$args\n";
    }
}

# Test reverse proxy.
server {
    listen 127.0.0.1:18080;
    server_name proxy.test;

    # No URI: preserves /no-uri/ prefix when not rewritten.
    location /no-uri/ {
        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host backend.test;
    }

    # URI "/": replaces /with-uri/ prefix with "/".
    location /with-uri/ {
        proxy_pass http://127.0.0.1:19000/;
        proxy_set_header Host backend.test;
    }

    # Replaces prefix with a path containing a separator slash.
    location /with-prefix/ {
        proxy_pass http://127.0.0.1:19000/internal/;
        proxy_set_header Host backend.test;
    }

    # Intentionally missing slash in the replacement URI.
    location /without-separator/ {
        proxy_pass http://127.0.0.1:19000/internal;
        proxy_set_header Host backend.test;
    }
}
```

After saving the configuration where Nginx actually loads it:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Only reload if `nginx -t` succeeds. If an existing Nginx service already uses those ports, update both `listen` and `proxy_pass` consistently before testing.

### 8.2. Sending Four Requests to Observe Paths

```bash
curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/no-uri/orders?page=2'

curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/with-uri/orders?page=2'

curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/with-prefix/orders?page=2'

curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/without-separator/orders?page=2'
```

The backend echoes `$request_uri` in the body. Expected results:

| Path Client Sends to Proxy | Expected `backend_request_uri` |
|---|---|
| `/no-uri/orders?page=2` | `/no-uri/orders?page=2` |
| `/with-uri/orders?page=2` | `/orders?page=2` |
| `/with-prefix/orders?page=2` | `/internal/orders?page=2` |
| `/without-separator/orders?page=2` | `/internalorders?page=2` |

This is an easily verifiable test because the backend actually reads the new request from the proxy. If another upstream proxy or rewrite intervenes, results may differ; in this lab environment none of those steps are present.

### 8.3. Checking Query and Variable Differences on Both Sides

```bash
curl -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/with-uri/orders?limit=10&sort=asc'
```

The backend reports `backend_request_uri=/orders?limit=10&sort=asc` under the sample config. On the proxy, `$request_uri` originally remains `/with-uri/orders?limit=10&sort=asc`. The upstream receiving `/orders` **does not mean** `$request_uri` on the proxy was modified.

### 8.4. Testing Unusual URIs

If `curl` supports `--path-as-is`, you can inspect how double slashes are handled:

```bash
curl --path-as-is -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/no-uri//orders'

curl --path-as-is -i -H 'Host: proxy.test' \
  'http://127.0.0.1:18080/with-uri//orders'
```

The aim is to observe **the raw form sent in the no-URI case** versus **the normalized, prefix-replaced path in the with-URI case**. If the machine configures `merge_slashes off`, output changes; inspect the actual configuration before drawing conclusions.

## 9. `rewrite` and `proxy_pass` Without a URI

When `rewrite` changes the URI, the statement "no URI preserves the client URI" needs a qualification.

Example:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name legacy.test;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /internal/$1 break;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Suppose the client requests `/legacy/orders?x=1`. Inside this location:

1. `rewrite` changes the current URI from `/legacy/orders` to `/internal/orders`.
2. The `break` flag keeps the current location configuration to continue processing the request.
3. `proxy_pass` **without a URI** forwards the **modified URI** to the upstream, i.e., `/internal/orders?x=1`.

Nginx sends the new URI rather than `/legacy/orders?x=1`. The query `x=1` is preserved because the example `rewrite` does not modify arguments.

Comparison:

| Scenario | Upstream URI |
|---|---|
| No rewrite, `proxy_pass http://backend;` | Original client URI under normal processing |
| Rewrite `/legacy/orders` → `/internal/orders` with `break`, `proxy_pass http://backend;` | Modified current URI, `/internal/orders` |
| Rewrite and re-select location with `last` | Depends on the new location and the `proxy_pass` chosen there |

This happens because a no-URI `proxy_pass` has two cases: **original client URI if the original request is processed**, or **current normalized URI if processing a modified URI**.

## 10. `rewrite ... break` Inside a Location With a URI-Bearing `proxy_pass`

Nginx has an important exception: if the URI is altered by `rewrite ... break` **inside a proxied location**, a URI written in `proxy_pass` can be **ignored**, and the full rewritten URI is sent to the backend.

Intentional illustrative example:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;

    # "/ignored/" is written here to illustrate the exception.
    proxy_pass http://127.0.0.1:9000/ignored/;
}
```

With `GET /legacy/orders`, in this case the backend receives **`/internal/orders`**, not `/ignored/orders`.

This rule does not contradict standard prefix replacement: standard replacement applies when the URI in `proxy_pass` determines the replacement segment; here Nginx already rewrote the URI inside **the same proxied location** and `break` kept the handler, so the special behavior applies.

In real configurations, if you must use `rewrite ... break` and proxy in the same location, write explicitly:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;
    proxy_pass http://127.0.0.1:9000;
}
```

This directly reflects the intent of sending the rewritten URI. Do not rely on a trailing URI that Nginx will ignore.

### Distinguishing from `last`

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 last;
}

location /internal/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

`last` makes Nginx **search for a location again** for the new URI `/internal/orders`, and then `location /internal/` applies `proxy_pass` with URI `/`, sending `/orders` to the backend.

The same rewrite target `/internal/orders` can send very different paths to the upstream depending on `break`/`last` and which location applies the proxy.

## 11. Regex and Named Locations: Do Not Specify a URI in `proxy_pass`

Example:

```nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://127.0.0.1:9000;
}
```

A regex location has no fixed prefix for Nginx to determine exactly which part of the URI to replace. Therefore, **`proxy_pass` inside a regex location should not have a URI part**.

Example pattern to avoid:

```nginx
location ~ ^/api/v[0-9]+/ {
    # Violates regex location rules:
    proxy_pass http://127.0.0.1:9000/;
}
```

Nginx may report a configuration error stating that `proxy_pass` cannot have a URI part inside a regex location. For **named locations** (`location @fallback`), the same principle of not using a URI part for prefix replacement applies.

Example named location in fallback:

```nginx
location / {
    try_files $uri @app;
}

location @app {
    proxy_pass http://127.0.0.1:9000;
}
```

The `@app` handler is invoked via an internal redirect when `try_files` cannot locate a resource; do not use `proxy_pass http://127.0.0.1:9000/;` in a named location.

If you need to reroute URIs inside a regex location, carefully use `rewrite` with captures and `break`, or structure clearer prefix locations. Verify the resulting URI and avoid `last` loops.

## 12. Variables in `proxy_pass` Change URI Handling Rules

`proxy_pass` can accept values containing variables in supported cases, such as selecting a host/upstream or part of a URL. When variables appear in the parameter, **URI handling rules differ** from simple prefix replacement of a static `proxy_pass`.

Under proxy module semantics, when `proxy_pass` contains variables and the URL includes a **URI part**, that URI is passed to the server **as specified**, replacing the original request URI. Do not assume Nginx continues stripping the location prefix as in the static `proxy_pass http://backend/;` example.

Example solely for syntax comparison:

```nginx
set $backend_origin "http://127.0.0.1:9000";

# When the proxy_pass value is expanded via variables,
# URI construction must be verified separately.
proxy_pass $backend_origin;
```

The snippet above can only be placed in an appropriate location context with the variable properly assigned before use. In real systems, dynamic hostname routing may also require a runtime **resolver**; static hostnames resolved by Nginx at config load time can behave differently from hostnames built from variables.

**Never use client query parameters or headers as an arbitrary proxy host.** Configurations like `proxy_pass http://$arg_target;` where `$arg_target` is client-controlled can create SSRF or unintended internal network access. Use an allowed upstream set, fixed mappings, and input controls.

If the requirement is simply to translate `/api/` to `/` on a fixed backend, no variable is needed: a prefix location with `proxy_pass http://backend/;` is much clearer.

## 13. Choosing Configuration Based on Backend Expectations

Suppose the frontend exposes `https://shop.example.test/api/orders`, while the backend runs HTTP on `127.0.0.1:9000`.

### Case A: Backend Also Has the `/api/orders` Route

Use **no URI**:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
}
```

The backend receives `/api/orders`. This is the right choice if the backend already defines routes with the `/api/` prefix.

### Case B: Backend Only Has the `/orders` Route

Use **URI `/`**:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
    proxy_set_header Host $host;
}
```

The backend receives `/orders`. Nginx strips the public `/api/` prefix.

### Case C: Backend Runs Under `/service/v2/orders`

Use the corresponding target URI:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/service/v2/;
    proxy_set_header Host $host;
}
```

The backend receives `/service/v2/orders`.

### Case D: Backend Needs a Complex Rewritten URI

For example, public URL `/legacy/orders` where the backend needs `/internal/orders`; use an intentional rewrite:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;
    proxy_pass http://127.0.0.1:9000;
}
```

This applies when distinguishing the new URI from the original URI, not merely a trailing slash.

### Case E: Proxying to an Upstream with Multiple Backends

```nginx
upstream app_pool {
    server 10.0.0.11:3000;
    server 10.0.0.12:3000;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://app_pool/;
        proxy_set_header Host $host;
    }
}
```

`upstream` and `server` belong in the `http` context. `proxy_pass http://app_pool/;` still has the `/` URI part, so it still replaces the `/api/` prefix in the normal case. **Load balancing does not alter URI semantics**; it only decides which backend is chosen.

The addresses `10.0.0.11` and `10.0.0.12` are examples; replace them with real backends.

## 14. HTTPS/TLS and Extended Protocols

When Nginx receives HTTPS from clients:

```text
Client --HTTPS--> Nginx --HTTP or HTTPS--> Backend
                    |
                    +-- location and proxy_pass determine URI
```

TLS termination and prefix replacement are two separate mechanisms. For a client accessing `https://shop.example.test/api/orders`:

- `proxy_pass http://app_pool;` preserves the `/api/` prefix in the normal case.
- `proxy_pass http://app_pool/;` removes the `/api/` prefix in the normal case.

If proxying continues over HTTPS to the upstream, the configuration:

```nginx
location /api/ {
    proxy_pass https://api-backend.example.test/;
    proxy_ssl_server_name on;
}
```

still has the `/` URI part, so the same prefix replacement rule applies. When using HTTPS to real backends, configure certificate/CA verification, TLS server name, and appropriate security policies; `proxy_ssl_server_name on` alone does not mean full upstream certificate verification is configured.

For **WebSocket**, Nginx also uses HTTP `proxy_pass`, while requiring proper `Upgrade`/`Connection` headers and timeouts. Having or omitting a URI after `proxy_pass` still affects the path sent to the backend for the initial WebSocket handshake request.

For **gRPC**, Nginx uses `grpc_pass` instead of `proxy_pass` in standard gRPC setups; do not mechanically copy `proxy_pass` URI-replacement rules to every other directive.

For **caching**, `proxy_cache_key` can use URI variables. If the backend receives a post-replacement URI while the cache key uses the original client URI, recognize that these are two different URI forms and design the cache key properly to avoid mixing responses across routes with different meanings.

## 15. Logging to Diagnose Wrong Paths

If the frontend returns `404` even though Nginx can connect to the backend, inspect **the exact URI received by the backend** before changing timeouts, workers, or load-balancing algorithms.

A useful log format placed in `http`:

```nginx
log_format proxy_path
    '$remote_addr "$request" status=$status '
    'request_uri="$request_uri" current_uri="$uri" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'rt=$request_time urt=$upstream_response_time';
```

In `server`:

```nginx
access_log /var/log/nginx/proxy_path.log proxy_path;
```

The log path must match system permissions and actual configuration.

**Limitation of frontend logs:** `$request_uri` is normally the client-sent URI, and `$uri` is Nginx's current URI. When `proxy_pass` has a URI, the path sent upstream can differ from both representations. To be sure, check backend logs or use a URI-echoing backend as in the lab.

Diagnostic table:

| Symptom | Cause Worth Checking |
|---|---|
| Backend reports 404 at `/api/orders` | Backend only has `/orders`, while `proxy_pass` has no URI |
| Backend reports 404 at `/orders` | Backend requires `/api/` prefix, while `proxy_pass` has `/` URI |
| Backend receives `/v2orders` | Missing separator slash in replacement URI `/v2` |
| `/api` receives 301 to `/api/` | Prefix location ends with slash and Nginx auto-redirects |
| Backend receives rewritten URI despite no-URI `proxy_pass` | URI was modified by rewrite/internal redirect |
| `proxy_pass` with `/ignored/` appears to have no effect | `rewrite ... break` exists in the same proxied location |
| `nginx -t` fails because `proxy_pass` has URI in regex location | Nginx cannot determine a fixed prefix to replace |
| Frontend `$uri` differs from path received by backend | `proxy_pass` has a URI part constructing a new request URI |
| Backend receives different paths for `//` or `%XX` | Original client URI and normalized URI differ |
| HTTP 502/504 | Upstream connection/protocol/timeout error; distinguish from wrong path |

### Ordered Troubleshooting Workflow

1. **Inspect loaded configuration:** use `sudo nginx -t` and `sudo nginx -T` to find the exact `server`/`location`/`proxy_pass`.
2. **Send exact URL and Host:** use `curl -v -H 'Host: ...'` to avoid hitting the wrong virtual host.
3. **Confirm handler/location:** inspect prefix/regex `location` blocks, rewrites, and internal redirects.
4. **Observe at the backend:** log or echo `$request_uri` on the backend and compare against the expected URI.
5. **Inspect upstream:** if encountering 502/504, verify IP/port, running backend, DNS/TLS, timeouts, and error logs.
6. **Re-run a representative request suite:** test root paths, paths with queries, trailing slashes, casing, and URIs needing normalization.

If Nginx has multiple virtual hosts or other regex locations, confirm the request **actually entered the `location` containing the `proxy_pass` under analysis**.

## 16. Common Misconceptions

**"`proxy_pass http://backend/;` is only a formatting difference."** False. `/` is a URI part, so in a prefix location it triggers replacement of the matched prefix.

**"No URI means the backend always receives the exact bytes of the client URL."** No. When the URI is altered during request processing, Nginx may send the new normalized URI.

**"Nginx automatically inserts a slash when joining paths."** No. Replacement URI `/v2` and remainder `orders` can produce `/v2orders`. If you want `/v2/orders`, write `/v2/` explicitly.

**"`proxy_pass` with a URI always replaces the prefix in every location."** No. Regex/named locations and `rewrite ... break` follow separate rules.

**"`$uri` at the reverse proxy is the request target the backend receives."** Not necessarily. A URI-bearing `proxy_pass` can construct a different request target without altering the frontend's `$uri` variable.

**"If the backend returns 404, Nginx failed to connect."** No. A backend 404 is evidence of an HTTP response from the backend in many cases; the upstream URI may simply be wrong. `502`/`504` are what typically suggest upstream connection, protocol, or timeout issues, though logs are needed to conclude.

**"Query strings are always lost when `proxy_pass` strips a prefix."** No. For normal requests, queries are usually preserved; rewrites or dynamic URI setups are what alter query behavior.

**"Load balancing or TLS changes slash rules."** No. Selecting a backend in `upstream` and securing the connection with TLS are separate steps from `proxy_pass` URI replacement logic.

## 17. Self-Check Exercises

### Exercise 1 — Predict Backend URI

Given:

```nginx
location /api/ {
    proxy_pass http://backend/v3/;
}
```

Client sends `/api/users/15?lang=vi`. What does the backend receive?

**Answer:** `/v3/users/15?lang=vi`. Nginx replaces `/api/` with `/v3/` and preserves the existing query string in normal request handling.

### Exercise 2 — Preserving the Prefix

The backend already has route `/api/orders`. Current configuration:

```nginx
location /api/ {
    proxy_pass http://backend/;
}
```

Why does the backend return 404?

**Answer:** Nginx converts `/api/orders` into `/orders`. If the backend only serves `/api/orders`, change this to `proxy_pass http://backend;` to preserve the prefix.

### Exercise 3 — Missing-Slash Error

```nginx
location /public/ {
    proxy_pass http://backend/internal;
}
```

With `/public/report.pdf`, what is the backend URI?

**Answer:** `/internalreport.pdf`, because the remainder `report.pdf` is concatenated directly onto `/internal`. Change to `http://backend/internal/` to receive `/internal/report.pdf`.

### Exercise 4 — Rewrite and No-URI `proxy_pass`

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /new/$1 break;
    proxy_pass http://backend;
}
```

Client requests `/legacy/items?id=1`. What does the backend receive?

**Answer:** `/new/items?id=1`. `break` keeps the current location while the URI has changed; no-URI `proxy_pass` sends the new URI.

### Exercise 5 — `rewrite ... break` with URI-Bearing `proxy_pass`

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /new/$1 break;
    proxy_pass http://backend/ignored/;
}
```

Does the backend receive `/ignored/items`?

**Answer:** No. With `rewrite ... break` inside the same proxied location, the `/ignored/` URI of `proxy_pass` is ignored; `/new/items` is forwarded instead.

### Exercise 6 — Regex Location

Is the following configuration valid?

```nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://backend/;
}
```

**Answer:** Not under the rule for using `proxy_pass` with a URI inside a regex location; Nginx cannot determine a URI prefix to replace and may fail `nginx -t`. Use `proxy_pass http://backend;` and handle rewrites separately when needed.

### Exercise 7 — Backend Echoing URI

In the Section 8 lab, why should you inspect `backend_request_uri` rather than looking only at `$uri` on the frontend?

**Answer:** Because `$uri` on Nginx is the URI being processed at the proxy, whereas a URI-bearing `proxy_pass` can produce a different URI when sent upstream. Backend echo output is direct proof of the request target actually received.

### Exercise 8 — Choosing Configuration for API Versioning

Public URL is `/api/users`, backend only serves `/service/v2/users`. Write the simplest prefix location.

**Answer:**

```nginx
location /api/ {
    proxy_pass http://backend/service/v2/;
}
```

In normal requests, the `/api/` prefix is replaced with `/service/v2/`.

## 18. Key Takeaways and Further Reading

- **`proxy_pass http://backend;`** has no URI part: when processing an unmodified original request, Nginx forwards the URI as sent by the client; if the URI was modified during processing, Nginx may send the current normalized URI.
- **`proxy_pass http://backend/;`** has a `/` URI part: in a standard prefix location, Nginx replaces the matched prefix of the normalized URI with the URI written in `proxy_pass`.
- The trailing slash of a replacement URI is a real character: `/v2/` and `/v2` can yield very different results.
- Query strings are usually preserved in simple prefix replacements; inspect carefully if rewrites or variables are used.
- `rewrite ... break` inside the same proxied location can cause the URI in `proxy_pass` to be ignored; `last` can select another location with its own proxy rules.
- In regex/named locations, do not use a URI part in `proxy_pass` for standard prefix replacement.
- When variables appear in `proxy_pass`, re-verify URI construction and backend resolution rules.
- **Reading backend logs or echoing the request target** is the most direct way to confirm which URI Nginx sent.

Official references:

- [ngx_http_proxy_module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): semantics with/without URI, normalized URIs, rewrites, and variables.
- [ngx_http_core_module — location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): location selection and trailing slash behavior.
- [ngx_http_rewrite_module — rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite): effects of `break`/`last` and URI rewriting.

When deploying Nginx as a reverse proxy, start from **the routes the backend actually provides**, then choose whether or not to include a URI in `proxy_pass` and verify with a concrete request. A single `/` can be the root cause of an entire routing failure.
