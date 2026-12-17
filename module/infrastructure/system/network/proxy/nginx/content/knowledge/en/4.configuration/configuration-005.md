# Directives with Special Inheritance Rules: add_header and proxy_set_header

When configuring Nginx, many people assume that declaring a directive inside `location` replaces only **headers of the same name** declared in `server` or `http`, while other headers remain intact automatically. That assumption leads to two very common bugs:

- Adding `add_header Cache-Control ...` for static assets makes **security response headers** declared in `server` **disappear**.
- Adding `proxy_set_header X-Request-ID ...` inside `location /api/` **drops the Host and X-Forwarded-\* assignments** from `http`, causing the backend to receive unexpected values.

Both directive groups have their own inheritance rule: under the traditional mechanism, **only when the current configuration level declares no directives from that group at all are all declarations of that group inherited from the parent level**. Matching happens by **directive group**, not by individual header name.

This lesson belongs to the **Configuration** chapter of the `NETWORK_PROXY_NGINX` module. Its contents apply directly when building virtual hosts, `location`, reverse proxies, upstream load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, and log-based troubleshooting. Examples assume an Nginx HTTP server in front of applications; they do not automatically apply to the `stream` (TCP/UDP proxy) module.

## 1. First, the Two Directives Act in Opposite Directions

```mermaid
flowchart LR
    C["Client / browser"] -->|"HTTP request<br/>Host, Cookie, Authorization, ..."| N["Nginx<br/>server / location"]
    N -->|"Upstream HTTP request<br/>proxy_set_header controls headers"| B["Backend API"]
    B -->|"Upstream HTTP response"| N
    N -->|"HTTP response<br/>add_header appends headers"| C
```

| Directive | Which hop does it affect? | Data controlled | Allowed contexts | Example |
| --- | --- | --- | --- | --- |
| `add_header` | Nginx → client | **Response headers** Nginx appends to the response | `http`, `server`, `location`, `if in location` | `add_header X-Content-Type-Options nosniff always;` |
| `proxy_set_header` | Nginx → HTTP upstream via `proxy_pass` | **Request headers** sent to the backend | `http`, `server`, `location` | `proxy_set_header Host $host;` |

Points to keep separate:

- `add_header` does **not** modify incoming client request headers and does **not** send headers to the backend by default.
- `proxy_set_header` does **not** add headers to the response returned to the browser. It operates when Nginx **proxies HTTP** via `ngx_http_proxy_module`.
- Requests that do not go through `proxy_pass` (for example, serving static files with `root`) have no upstream HTTP request for `proxy_set_header` to act upon.
- Other modules have their own mechanisms; for example, `grpc_pass`, `fastcgi_pass`, or TCP/UDP proxying do not use `proxy_set_header` in the same way as HTTP `proxy_pass`.
- `proxy_set_header` is not a filter that strips all client request headers. By default, many other request headers are still forwarded under proxy rules; headers being reset must be checked individually.

A helpful rule of thumb when reading a `.conf` file: **`add_header` is observed on the caller side; `proxy_set_header` is observed on the backend side.**

## 2. Foundation: Contexts and Configuration Inheritance

Nginx has a typical nested structure:

```nginx
http {
    # Shared settings for HTTP servers

    server {
        # A virtual host

        location / {
            # A URI processing scope
        }
    }
}
```

The relevant configuration levels are `http → server → location`. Each directive or group may have its own merging rules; therefore, **do not guess inheritance rules solely from placement**. For the two groups examined here, the classic rule works as follows:

```text
Does the current level declare any directive of the same group?
    │
    ├── No  ──> Receive the effective configuration of that group from parent level.
    │
    └── Yes ──> Use the declarations of that group at the current level;
                  parent declarations are no longer carried down automatically.
```

For example, placing two `add_header` directives in `server` and another `add_header` in `location` causes the location to use only its own header set (unless the newer inheritance mechanism dedicated to `add_header` is enabled, discussed later).

Likewise, a single `proxy_set_header` inside location can drop **multiple** `proxy_set_header` directives from server/http. Nginx does not merge by individual header names like `Host`, `X-Real-IP`, and `X-Forwarded-For` by default.

> Scope: this is the **effective configuration** rule. That Nginx still forwards an original client request header or receives a response header from the backend does not mean a parent-level directive was inherited.

## 3. `add_header`: Default Behavior by Context

### 3.1. Wrong Example: Adding Cache-Control Drops Security Headers

Consider a server serving static files that also has an API location:

```nginx
http {
    server {
        listen 8080;
        server_name nginx-lab.example;

        root /srv/nginx-lab/public;

        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;

        location / {
            try_files $uri $uri/ =404;
        }

        location /assets/ {
            add_header Cache-Control "public, max-age=3600";
            try_files $uri =404;
        }
    }
}
```

Expected responses under traditional inheritance:

| Request | Effective `add_header` set | Expected added headers |
| --- | --- | --- |
| `GET /index.html` | Set in `server` because `location /` has no `add_header` | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` |
| `GET /assets/app.js` returning 200 | Set in `location /assets/` because this level has `add_header` | **Only** `Cache-Control` added by `add_header` config |
| `GET /assets/missing.js` returning 404 | Set in `location /assets/` | `Cache-Control` is **not added either**, because `always` is missing for 404 |

This is why a configuration that looks like it "only adds cache-control" creates a response zone missing security headers. **There is no rule that "only overrides headers of the same name" between two levels.**

The word **"only"** in the table refers to headers added by this Nginx configuration's `add_header` directives; the response may still contain standard generated headers or headers sent by upstream (if proxied). Do not infer the entire response from `add_header` alone.

### 3.2. `always` Controls Status Codes, Not Inheritance

Syntax:

```nginx
add_header <header-name> <value> [always];
```

In normal mode, `add_header` applies only to specific status codes: **200, 201, 204, 206, 301, 302, 303, 304, 307, and 308**. Adding `always` causes the header to be appended **regardless of response status code**, including 401, 403, 404, 500, 502, or 504, provided the response passes through the corresponding filter.

```nginx
# Without always: normally not appended on 404/500.
add_header Cache-Control "public, max-age=3600";

# With always: appended even on error responses.
add_header X-Content-Type-Options "nosniff" always;
```

Important points:

- `always` **does not cause a header to inherit into a location** that already declares another `add_header`.
- If a header should apply only to successful responses, do not add `always` mechanically: for instance, cache-control on error responses should match real caching policy.
- If security headers must appear on error pages as well, use `always` **while also resolving inheritance**.
- `add_header` appends headers; if the backend also sends a header of the same name, duplicate headers may appear in the response. Certain headers (such as CSP, CORS, Cache-Control) behave unpredictably when set by multiple tiers; designate a single owner.

### 3.3. Broadly Compatible Fix: Declare the Full Header Set Where Overriding

An explicit approach is to redeclare all headers that must be kept:

```nginx
server {
    listen 8080;
    server_name nginx-lab.example;

    root /srv/nginx-lab/public;

    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;

    location / {
        try_files $uri $uri/ =404;
    }

    location /assets/ {
        # Location has add_header, so declare the full set to keep.
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header Cache-Control "public, max-age=3600";
        try_files $uri =404;
    }
}
```

This is readable in small examples, but a system with many sites/locations ends up maintaining duplicated lines. Shared headers can be moved to a snippet and `include`d inside contexts **that add their own `add_header`**.

Suppose `/etc/nginx/snippets/common-response-headers.conf` contains:

```nginx
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
```

When this file exists:

```nginx
server {
    listen 8080;
    server_name nginx-lab.example;
    root /srv/nginx-lab/public;

    include /etc/nginx/snippets/common-response-headers.conf;

    location / {
        try_files $uri $uri/ =404;
    }

    location /assets/ {
        include /etc/nginx/snippets/common-response-headers.conf;
        add_header Cache-Control "public, max-age=3600";
        try_files $uri =404;
    }
}
```

The `include` directive behaves as **inserting configuration content at the call site**; it does not create a new context or alter inheritance algorithms. Thus the snippet included inside `location /assets/` becomes directives **at location level**, alongside `Cache-Control`.

### 3.4. `add_header_inherit` on Supported Nginx Versions

Nginx **starting from version 1.29.3** provides the `add_header_inherit` directive in the HTTP headers module to control `add_header` inheritance:

| Value | Meaning |
| --- | --- |
| `on` (default) | Traditional behavior: inherits `add_header` from parent level only when **the current level declares no `add_header`** |
| `off` | Disables inheritance of `add_header` from parent level |
| `merge` | Merges `add_header` at current level with `add_header` inherited from parent level |

Example **only if your version supports it**:

```nginx
http {
    add_header_inherit merge;
    add_header X-Content-Type-Options "nosniff" always;

    server {
        listen 8080;
        server_name nginx-lab.example;

        add_header Referrer-Policy "strict-origin-when-cross-origin" always;

        location /assets/ {
            root /srv/nginx-lab/public;
            add_header Cache-Control "public, max-age=3600";
            try_files $uri =404;
        }
    }
}
```

In this example, if `add_header_inherit merge;` is active for child levels, successful `/assets/app.js` responses receive `X-Content-Type-Options`, `Referrer-Policy`, and `Cache-Control`. `add_header_inherit` also follows its own inheritance rules, so policy can be declared in `http` and intentionally overridden at child levels.

**Compatibility warning:** Nginx versions older than 1.29.3 do not understand `add_header_inherit`, and `nginx -t` will report `unknown directive`. Check `nginx -v` or `nginx -V` before using it. Even when choosing `merge`, adding the **same header name** across multiple levels can emit duplicate response header fields; designate one owner for single-valued or sensitive headers.

This mechanism **applies only to `add_header`** (and directives explicitly documented with matching behavior by Nginx); it **does not change `proxy_set_header` inheritance rules**.

## 4. `proxy_set_header`: Replacing Headers in Backend Requests

### 4.1. Purpose of Common Headers

Consider a reverse proxy:

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;

    upstream api_pool {
        server 127.0.0.1:8081;
        server 127.0.0.1:8082;
    }

    server {
        listen 8080;
        server_name api.example;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
```

Here `location /api/` **defines no `proxy_set_header`**, so the set configured in `http` is inherited down to proxied requests. Purpose of each field:

| Header sent upstream | Example value | Meaning |
| --- | --- | --- |
| `Host` | `$host` | Preserves the effective request host as normalized/resolved by Nginx; backends often use it to select virtual hosts |
| `X-Real-IP` | `$remote_addr` | Provides the peer IP address observed by Nginx |
| `X-Forwarded-For` | `$proxy_add_x_forwarded_for` | Appends the peer address to the received X-Forwarded-For list |
| `X-Forwarded-Proto` | `$scheme` | Reports the protocol of the hop Nginx accepted, typically `http` or `https` |
| `X-Request-ID` | `$request_id` | Attaches an ID to correlate logs between Nginx and the backend |

These values must be interpreted according to **topology**: if Nginx sits behind a CDN or load balancer, `$remote_addr` and `$scheme` may reflect the **CDN → Nginx hop**, not the original client. Trusting or reconstructing client IP requires separate trusted-proxy/real-IP configuration. Externally supplied `X-Forwarded-For` headers may contain self-reported values; backends should not blindly trust every entry in the chain.

### 4.2. Wrong Example: Adding X-Request-ID Drops the Entire Parent Set

Consider this scenario:

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;
        server_name api.example;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

Inside `location /api/`, there is **one** new `proxy_set_header`, so the `proxy_set_header` set in `http` **is not inherited**. Upstream requests are no longer guaranteed to receive:

- `Host: $host`: Nginx may fall back to the proxy module default, typically `Host: $proxy_host`, which differs from the client-facing host.
- `X-Real-IP: $remote_addr`: no longer actively set by Nginx from `$remote_addr` per parent config.
- `X-Forwarded-For: $proxy_add_x_forwarded_for`: peer address is no longer actively appended per parent config.
- `X-Forwarded-Proto: $scheme`: no longer actively set from `$scheme` per parent config.

Note a security nuance: **not inheriting a directive** does not guarantee a header of that name disappears from the upstream request. When client request header forwarding is enabled, Nginx can still **pass through the raw value sent by the client** for fields not replaced by `proxy_set_header`. This is especially risky for `X-Forwarded-For` and `X-Forwarded-Proto` if the backend mistakenly assumes they were generated by a trusted reverse proxy.

Why is `Host` special? The Nginx proxy module has built-in defaults for `Host` and `Connection` when no matching directives exist. In particular, `$proxy_host` ties to the `proxy_pass` target; it is **not necessarily the public hostname** accessed by the client. Defaults and `proxy_http_version` defaults can also depend on version, so **explicitly set critical fields** instead of relying on implicit behavior.

### 4.3. Fix: Declare the Full Header Group Wherever Customizing

```nginx
server {
    listen 8080;
    server_name api.example;

    location /api/ {
        proxy_pass http://127.0.0.1:8081;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Setting `Connection ""` clears the hop-by-hop `Connection` header from proxied requests when it should not be forwarded, commonly paired with HTTP/1.1 upstream keep-alive. For classic WebSocket connections requiring Upgrade, this value **must change** according to context; see the next section.

To reduce duplication, save common lines in `/etc/nginx/snippets/common-proxy-headers.conf`:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Request-ID $request_id;
```

Then include it **inside every location that declares custom headers**:

```nginx
server {
    listen 8080;
    server_name api.example;

    location /api/ {
        include /etc/nginx/snippets/common-proxy-headers.conf;
        proxy_set_header Connection "";

        proxy_http_version 1.1;
        proxy_pass http://127.0.0.1:8081;
    }

    location /internal-api/ {
        include /etc/nginx/snippets/common-proxy-headers.conf;
        proxy_set_header Connection "";

        proxy_set_header X-Internal-Route "internal-api";
        proxy_http_version 1.1;
        proxy_pass http://127.0.0.1:8082;
    }
}
```

**Remember:** this snippet must exist and be included from a valid context. Once those `proxy_set_header` lines are included in location, they become **that location's declarations**, so they no longer rely on group inheritance from `server`/`http`. Avoid declaring the **same header name** twice in the same context to prevent output ambiguity.

### 4.4. Adding One Header Does Not Stop Nginx from Forwarding Other Headers

Two concepts are often confused:

1. **`proxy_set_header` configuration inheritance:** conditional, per group and level.
2. **Client request header forwarding:** many headers are still forwarded by the Nginx proxy unless excluded or overridden by appropriate rules.

For instance, if Nginx does not configure `proxy_set_header Authorization ...`, requests carrying `Authorization: Bearer ...` may still be forwarded under default proxy behavior; losing a parent `proxy_set_header` does not imply cookies or authorization headers are stripped.

Conversely, when you want **not to send** a header to the backend, set an empty string in location:

```nginx
location /public/ {
    proxy_set_header Host $host;
    proxy_set_header Authorization "";
    proxy_set_header X-Debug-Secret "";
    proxy_pass http://127.0.0.1:8081;
}
```

An empty value prevents Nginx from passing those fields upstream. However, because the location now contains `proxy_set_header`, you must still **redeclare any fields to keep**, such as `X-Forwarded-For` and `X-Forwarded-Proto`, if the application relies on them. Stripping sensitive headers should follow application policy, not mechanical copy-pasting of example snippets.

## 5. Special Case: WebSocket

Classic WebSocket (starting with an HTTP/1.1 Upgrade) needs appropriate upgrade headers passed to the backend. A typical location looks like:

```nginx
# This block goes inside http {}:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;
    server_name ws.example;

    location /ws/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_read_timeout 3600s;
    }
}
```

Here `map` sits in the `http` context; `$connection_upgrade` evaluates to `upgrade` when the client sends `Upgrade`, or `close` when absent. Both `Upgrade` and `Connection` are hop-by-hop headers that must be explicitly set on the Nginx → backend hop for this Upgrade mechanism; they are not forwarded across proxies like standard end-to-end headers.

**Inheritance trap:** if `server` already had `proxy_set_header X-Request-ID $request_id;`, the two `proxy_set_header Upgrade`/`Connection` lines inside `location /ws/` stop that location from inheriting the server group. Include `X-Request-ID` and every other header required by the WebSocket backend inside the location itself or via a shared header snippet.

WebSocket over HTTP/2 uses a different mechanism than HTTP/1.1 Upgrade and depends on client/server support; do not assume an HTTP/1.1 `Upgrade` snippet automatically applies identically to gRPC or HTTP/2 streams.

## 6. Combining Security Response Headers and Proxy Headers for a TLS Reverse Proxy

The following example illustrates an HTTPS site featuring:

- Security headers on responses.
- An API backend via an HTTP upstream.
- A cached static assets location with a `Cache-Control` header.
- A standard set of request headers when reverse proxying.

Certificate paths, document root, and hostname are **illustrative values**; real files and matching permissions must exist to run.

```nginx
# Assume this snippet is included inside http {}.
upstream app_backend {
    server 127.0.0.1:8081;
    server 127.0.0.1:8082;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name nginx-lab.example;

    ssl_certificate     /etc/nginx/certs/lab-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/lab-privkey.pem;

    root /srv/nginx-lab/public;

    # Shared response headers.
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        try_files $uri $uri/ =404;
    }

    location /assets/ {
        # Location has its own add_header, so retain the shared set too.
        add_header X-Content-Type-Options "nosniff" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;
        add_header Strict-Transport-Security "max-age=31536000" always;
        add_header Cache-Control "public, max-age=3600";

        try_files $uri =404;
    }

    location /api/ {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;

        # Request headers sent to backend.
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

In this example, `/api/` declares no `add_header`, so it receives the **response header** set from `server` under the traditional mechanism. Meanwhile, `/api/` has multiple `proxy_set_header` entries to control **upstream request** headers. The two directive sets are independent: having `proxy_set_header` in location **does not break** inheritance of `add_header` for that location.

Note on HSTS: enable `Strict-Transport-Security` only when the domain genuinely operates properly over HTTPS and the duration policy fits your requirements; browsers cache the HTTPS policy. In labs, consider short lifetimes or test domains so you do not lock yourself out of test environments. Also avoid emitting duplicate HSTS headers from both backend and Nginx.

This configuration demonstrates inheritance, not a full production blueprint: TLS policy, logging, access control, cache privacy, rate limiting, timeouts, and trust boundaries must match your specific system.

## 7. Effective-Value Matrix for Reading Configurations

Inspect a hypothetical configuration with multiple directive sets:

```nginx
http {
    add_header X-Global "g" always;
    proxy_set_header Host $host;
    proxy_set_header X-Trace "global";

    server {
        listen 8080;
        server_name example.test;

        add_header X-Server "s" always;

        location /a/ {
            proxy_pass http://127.0.0.1:8081;
        }

        location /b/ {
            add_header X-Location "b" always;
            proxy_pass http://127.0.0.1:8081;
        }

        location /c/ {
            proxy_set_header X-Location "c";
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

Assuming Nginx uses traditional `add_header` inheritance (`add_header_inherit on`), we get:

| Location | Effective `add_header` set | Inherited / effective `proxy_set_header` set |
| --- | --- | --- |
| `/a/` | `X-Server` (because server has add_header, X-Global in http does not propagate down) | `Host` + `X-Trace` from http |
| `/b/` | `X-Location`; no X-Server because location has its own add_header | `Host` + `X-Trace` from http |
| `/c/` | `X-Server` from server, because location has no add_header | Only `X-Location` in location; Host/X-Trace from http are not inherited |

**Trace each group independently.** Declaring `add_header` in `server` does not prevent `location` from inheriting `proxy_set_header` from `http` when no same-group directive overrides it along the way.

A practical analysis technique is to write two separate columns:

```text
Request /c/
    add_header:
        http:  X-Global
        server: X-Server  ← lowest level with add_header
        location: (none)
        ⇒ adds X-Server

    proxy_set_header:
        http:  Host + X-Trace
        server: (none)
        location: X-Location  ← lowest level with proxy_set_header
        ⇒ applies X-Location; does not inherit Host + X-Trace
```

With `add_header_inherit merge` on a supported version, re-analyze that diagram according to the configured merge policy.

## 8. Factors That Easily Make Tests Misleading

### 8.1. Headers Returned by the Backend Are Not Created by `add_header`

`add_header` appends to Nginx's response to the client. The backend may return `Cache-Control`, `Access-Control-Allow-Origin`, or `Strict-Transport-Security` on its own. Thus, a client response containing those headers even when `location` lacks a matching `add_header` **does not prove** parent headers were inherited.

To distinguish the origin, test an endpoint returned directly by Nginx with `return`, or inspect headers produced directly by the backend. For proxied responses, you may need `proxy_hide_header` and coordinated backend header policies to avoid unintended dual sources.

### 8.2. `error_page`, `try_files`, and Internal Redirects Can Switch Processing Context

A request starting in `location /` can be internally redirected to another location via `try_files`, `error_page`, or rewrites. Effective headers on the final response may reflect the **final handling location**. When testing 404/500 responses, check internal redirect rules; do not look only at the initial location matched by the URI.

### 8.3. CORS and Error Responses

Example:

```nginx
server {
    add_header Access-Control-Allow-Origin "https://app.example" always;
    add_header Vary "Origin" always;

    location /api/ {
        add_header Access-Control-Allow-Methods "GET, POST, OPTIONS" always;
        proxy_pass http://127.0.0.1:8081;
    }
}
```

With classic inheritance, `location /api/` will **not inherit** `Access-Control-Allow-Origin` and `Vary` from server. Consequently, API requests may lack CORS headers while other URLs work.

CORS is more than adding headers: it also depends on request origin, preflight, credentials, caching, and authorization; the snippet above only illustrates inheritance, not a universal CORS template. Avoid inappropriate `*` values when credentials are permitted.

### 8.4. `include` Is Not Inheritance

Consider this configuration:

```nginx
http {
    include /etc/nginx/snippets/common-proxy-headers.conf;

    server {
        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

If the snippet contains `proxy_set_header`, it has been placed at the `http` level. The location still has its own directive and **does not receive the `http` set**. To make the shared headers effective in `location /api/`, include the snippet inside the location itself (or declare the full set directly there).

### 8.5. `nginx -T` Shows Configuration Sources, Not a Precomputed Inheritance Table

`nginx -T` prints loaded configuration files, helping locate directives by context. However, it **does not** output a final table like "effective headers for location /api" with all inheritance rules resolved. Operators must still trace the hierarchy and verify live traffic.

## 9. Verification Workflow on a Test Nginx Instance

### Step 1. Identify Actual Version and Context

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

Use `nginx -V` to verify build/modules; in particular, check the version before testing `add_header_inherit`. Use `nginx -T` to find `add_header` and `proxy_set_header` across `http`, `server`, and `location`, including included files.

Note that if a machine has multiple Nginx binaries/instances, inspect the **exact** instance serving requests.

### Step 2. Test Response Headers Across URIs and Status Codes

If using the port 8080 server example:

```bash
# Response headers of static page
curl -sS -D - -o /dev/null \
  -H 'Host: nginx-lab.example' \
  http://127.0.0.1:8080/index.html

# Response headers of asset
curl -sS -D - -o /dev/null \
  -H 'Host: nginx-lab.example' \
  http://127.0.0.1:8080/assets/app.js

# 404 to observe the effect of always
curl -sS -D - -o /dev/null \
  -H 'Host: nginx-lab.example' \
  http://127.0.0.1:8080/assets/missing.js
```

Observe each relevant header, especially `X-Content-Type-Options`, `Cache-Control`, and `Referrer-Policy`. Evaluate whether Nginx or the backend emitted them before drawing inheritance conclusions.

For HTTPS testing, use a real domain/certificate; `curl -k` is suitable only in labs with untrusted certificates—never treat disabling certificate validation as a production security verification step.

### Step 3. Inspect Request Headers **at the Backend**

`curl -D -` shows **response headers from Nginx**; it **cannot** tell you precisely which `X-Forwarded-For` the backend received. Use a lab backend that echoes request headers or properly configured application access logs to inspect:

- `Host` received by the backend.
- `X-Real-IP` and `X-Forwarded-For`, especially across multiple intermediate proxies.
- `X-Forwarded-Proto` when client requests are HTTPS but Nginx talks HTTP upstream.
- `X-Request-ID` to correlate logs across tiers.
- `Upgrade`/`Connection` when testing WebSocket.

To test the correctness of Nginx-set headers, you can send spoofed client headers via curl:

```bash
curl -i \
  -H 'Host: api.example' \
  -H 'X-Forwarded-Proto: spoofed' \
  -H 'X-Forwarded-For: 198.51.100.77' \
  http://127.0.0.1:8080/api/headers
```

This is a **lab-only** simulated request and assumes the backend has an echo endpoint `/api/headers`. If a location accidentally drops parent `proxy_set_header` rules, the backend may receive client-supplied values. When `proxy_set_header X-Forwarded-Proto $scheme` is configured properly, the spoofed value is overwritten with Nginx's `$scheme`. For `X-Forwarded-For`, `$proxy_add_x_forwarded_for` **appends** the peer address to the incoming list; it does not verify earlier entries sent by the client.

### Step 4. After Fixing, Validate and Perform a Controlled Reload

```bash
sudo nginx -t
sudo nginx -s reload
```

Reload only after `nginx -t` succeeds on the target instance. If Nginx is managed by systemd or a container orchestrator, use the reload method appropriate to that environment. When encountering `unknown directive "add_header_inherit"`, verify the version and switch to declaring/including the full header set compatible with the running release.

## 10. Practical Fault-Identification Table

| Symptom | Possible inheritance cause | Verification and remediation |
| --- | --- | --- |
| HSTS or `X-Content-Type-Options` missing only on `/assets/` | `location /assets/` has its own `add_header Cache-Control` | Add the full response header set in location; or use `add_header_inherit merge` where supported and appropriate |
| Security header present on 200 but missing on 404 | Missing `always`; or response passes through another location | Check status code, `always`, and internal redirects |
| Backend receives upstream pool `Host` instead of public host | Location added a new `proxy_set_header`, dropping parent `Host $host` | Redeclare `proxy_set_header Host $host;` inside location |
| Backend stops receiving X-Request-ID after adding WebSocket Upgrade | Location Upgrade/Connection lines dropped parent group | Add all shared headers into `/ws/` location |
| Backend trusts client-supplied `X-Forwarded-Proto: https` even though Nginx listens on HTTP | Location no longer overwrites client header per parent config | Set `X-Forwarded-Proto $scheme` at the right hop and enforce trusted proxies |
| CORS enabled in server, yet browser still blocks API | Location has another `add_header` dropping CORS headers; or preflight/policy mismatch | Test OPTIONS and error responses; inspect final CORS header set |
| Response contains two `Cache-Control` or two HSTS headers | Both backend and Nginx emit headers; or multi-level `merge` | Choose a single owning tier, consider `proxy_hide_header`, and adjust inheritance |
| `nginx -t` reports unknown directive for `add_header_inherit` | Version does not support the directive yet | Check version; use compatible config without the new directive |
| `nginx -T` shows all headers, yet response still lacks them | Header sits in uninherited parent or response uses another location | Trace full context chain and measure final response |
| API returns 502 after editing headers | Could be independent upstream error; inheritance may have altered `Host` expected by backend | Check error log, backend, and actual received `Host` header |

## 11. Self-Check Questions

**Question 1.** `http` declares three `add_header` lines. `location /download/` declares one `add_header Content-Disposition ...`. By default, does the location inherit the three lines from `http`?

**Answer:** No, under the traditional mechanism (`add_header_inherit on`), because the location already has its own `add_header`. Either redeclare/include the full set or use `add_header_inherit merge` if the version permits.

**Question 2.** `server` has `proxy_set_header Host $host;` and `proxy_set_header X-Forwarded-Proto $scheme;`. `location /api/` adds `proxy_set_header X-Request-ID $request_id;`. Is the backend guaranteed to receive `Host` and `X-Forwarded-Proto` as configured on `server`?

**Answer:** No. Location does not inherit the `proxy_set_header` set from server. The backend may receive proxy-default `Host` and raw client-sent `X-Forwarded-Proto`; redeclare all needed fields.

**Question 3.** Does placing `add_header X-Test yes always;` in location make parent `proxy_set_header` directives disappear?

**Answer:** No. They are separate directive groups with independent inheritance rules. `always` only affects adding response headers across status codes.

**Question 4.** `curl -I https://example.test/api` shows `X-Forwarded-For` in the response. Can we conclude the backend received the value set by Nginx via `proxy_set_header`?

**Answer:** No. `curl -I` inspects response headers; `proxy_set_header` affects requests sent to upstream. Inspect backend logs or an echo endpoint. A same-named field in the response does not prove request-header flow.

**Question 5.** Is setting `add_header_inherit merge;` on an older Nginx and reloading safe?

**Answer:** No. Versions prior to 1.29.3 do not support this directive. Run `nginx -t` first; where unsupported, use snippets or declare the full header set at the needed level.

**Question 6.** The backend sees `X-Forwarded-For: 198.51.100.77, 10.0.0.5` because Nginx uses `$proxy_add_x_forwarded_for`. Can both addresses be treated as authenticated by Nginx?

**Answer:** No. Nginx appends `$remote_addr` to the incoming list; earlier entries may come from the client or untrusted proxies. Interpreting client IP requires a trusted-proxy policy.

## 12. Checklist When Fixing Inheritance Configurations

1. **Identify header direction:** response to client (`add_header`) or request to backend (`proxy_set_header`).
2. **Trace the context chain:** `http → server → location`, including which level any `include` sits at.
3. **Check whether a child level declares any directive of the same group:** if so, assume **the entire** parent group lost inheritance under classic rules.
4. **For `add_header`:** decide whether `always` is needed, check which responses undergo internal redirects, watch for duplicate upstream headers, and check whether the version supports `add_header_inherit`.
5. **For `proxy_set_header`:** explicitly declare `Host`, `X-Forwarded-*`, request ID, and special headers like `Connection`/`Upgrade` per location; define proxy trust boundaries.
6. **Measure at the right side:** response headers at client, request headers at backend; combine with `nginx -T` and logs.
7. **Validate before reload:** ensure `nginx -t` passes before applying changes according to your instance management process.

Once you cleanly separate both data directions and group-based inheritance, you can add caching headers, security headers, or upstream headers for individual `location` blocks without accidentally breaking shared virtual host settings. That discipline is essential for operating Nginx reverse proxies consistently across applications, backends, and deployment environments.

## Official References

- [Nginx: ngx_http_headers_module — add_header, add_header_inherit](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header)
- [Nginx: ngx_http_proxy_module — proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx: beginner's guide on configuration structure](https://nginx.org/en/docs/beginners_guide.html)
