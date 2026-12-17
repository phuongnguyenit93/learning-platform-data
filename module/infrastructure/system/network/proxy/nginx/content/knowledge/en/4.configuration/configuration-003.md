# Context Validity Rules for Directives in Nginx

In the **Configuration** chapter of the **NETWORK_PROXY_NGINX** module, one of the most important skills is knowing **which directives are allowed where**. Nginx can handle static web serving, virtual hosts, reverse proxying, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, and logging; however, each feature only works when declared in the **right context**.

For example, `proxy_pass` is a familiar directive when configuring an HTTP reverse proxy, yet placing it directly inside `http { }` or `server { }` can trigger an error:

```text
nginx: [emerg] "proxy_pass" directive is not allowed here
```

This lesson shows how to read configuration structure, identify valid contexts, understand inheritance scope, and diagnose errors when running Nginx in front of backends.

After this lesson, you can:

- Identify the `main`, `events`, `http`, HTTP `server`, `location`, `upstream`, and `stream` contexts.
- Distinguish simple directives ending with `;` from block directives `{ ... }`.
- Read the `Context` table in Nginx documentation and determine whether a directive is valid at the current position.
- Place `include` statements properly, especially when splitting configuration across `conf.d` and `sites-enabled`.
- Explain `directive is not allowed here`, `unknown directive`, and errors caused by missing `;` or braces.
- Validate configurations with `nginx -t` before reloading and distinguish syntax errors, context errors, and runtime backend errors.

## 1. How Do Directives, Blocks, and Contexts Differ?

A **directive** is an Nginx configuration statement consisting of a directive name and arguments. Two common forms:

**Simple directive** ending with a semicolon `;`:

```nginx
worker_processes auto;
server_name example.test;
proxy_read_timeout 30s;
```

**Block directive** with a body inside curly braces `{ }`:

```nginx
events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;
        location / {
            return 200 "OK\n";
        }
    }
}
```

`{` opens a child context; `}` closes that context. Every directive inside is validated against its **enclosing context**. Some blocks also have their own internal syntax, such as `map` defining key-value pairs and `upstream` declaring backends.

The configuration tree can be visualized as follows:

```mermaid
flowchart TD
    MAIN["main<br/>Outermost level"]
    EVENTS["events"]
    HTTP["http"]
    STREAM["stream<br/>If module is present"]
    HS["server<br/>HTTP virtual host"]
    LOC["location<br/>HTTP request routing"]
    UP["upstream<br/>HTTP backend pool"]
    MAP["map<br/>HTTP variable"]
    SS["server<br/>TCP/UDP endpoint"]
    SUP["upstream<br/>TCP/UDP backend pool"]
    MAIN --> EVENTS
    MAIN --> HTTP
    MAIN --> STREAM
    HTTP --> HS
    HTTP --> UP
    HTTP --> MAP
    HS --> LOC
    STREAM --> SS
    STREAM --> SUP
```

In the diagram, **`main` is the name of the top-level context**, not a block written as `main { ... }`. Directives like `worker_processes` are typically placed directly outside all blocks.

### Three Foundational Rules

1. **Each directive has an allowed set of contexts:** for example, `worker_connections` belongs in `events`, while `proxy_pass` for HTTP forwarding is normally placed in `location`.
2. **Identical names do not imply identical semantics:** `server` inside `http` is a virtual host; `server` inside `upstream` is a backend; `server` inside `stream` is a TCP/UDP listener. Meaning is determined by **context and module**.
3. **Module availability does not allow placing a directive anywhere:** even if the binary includes the HTTP SSL module, `ssl_certificate` cannot go into arbitrary blocks; the configuration parser checks the specific context.

## 2. Key Contexts

### 2.1. `main`: Outermost Configuration

Example:

```nginx
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration goes here.
}
```

Typical directives in `main`:

- `worker_processes`: sets the number of worker processes.
- `pid`: specifies the PID file location.
- `events { ... }`: opens the event-processing configuration context.
- `http { ... }`: opens the HTTP processing context.
- `stream { ... }`: opens the TCP/UDP context when Nginx has the corresponding stream module.
- `load_module`: loads a dynamic module; belongs in `main` context and is usually placed near the top of the file before directives from that module are used.

Do not write `worker_processes` inside `http` or `server`: it controls worker processes for all of Nginx, not individual virtual hosts.

### 2.2. `events`: Connection Handling and Event Mechanism

```nginx
events {
    worker_connections 2048;
    multi_accept off;
}
```

`worker_connections` is valid only inside `events`, not inside `http` or `server`. Some event directives, such as `use epoll;`, depend on the platform and supported event methods. Nginx usually selects an appropriate method automatically; setting `use` is unnecessary in basic labs.

`worker_connections` is the configured maximum number of connections **per worker**; connections to backends also consume this resource. Do not directly equate that value to concurrent HTTP requests or requests per second.

### 2.3. `http`: Shared Context for the HTTP Protocol

```nginx
http {
    include mime.types;
    default_type application/octet-stream;

    log_format main '$remote_addr "$request" $status';

    server {
        listen 8080;
        server_name example.test;
    }
}
```

Inside `http`, you can place settings shared across multiple virtual hosts, define upstream groups, declare rate-limiting zones, create variables with `map`, or define `server` blocks.

Some directives **are declared only at the `http` level** (not directly inside `server` or `location`):

- `log_format`: defines an HTTP access log format.
- `map`: maps an input variable to a new variable.
- `limit_req_zone` and `limit_conn_zone`: declare state zones for request/connection limiting.
- `proxy_cache_path`: declares a cache zone and disk storage location.
- `upstream { ... }`: declares an HTTP backend server pool.

Many other directives can be placed at `http` and apply to child `server`/`location` blocks according to **that directive's own** inheritance rules. Examples: `proxy_read_timeout`, `client_max_body_size`, `proxy_set_header`.

### 2.4. HTTP `server`: Virtual Host

```nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        location / {
            return 200 "Hello\n";
        }
    }
}
```

Inside an HTTP `server`, you typically declare:

- `listen`: listening port/address for that HTTP server.
- `server_name`: served hostnames.
- `root`: default document root for the server.
- `ssl_certificate`, `ssl_certificate_key` when configuring appropriate HTTP TLS.
- `access_log`, `error_log` to configure logging.
- `location` to handle groups of request paths.

**Do not place `upstream { ... }` inside HTTP `server { ... }`.** HTTP upstream definitions are siblings of HTTP `server`, both inside `http`.

### 2.5. `location`: Handling HTTP Paths

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://app_backend;
        }

        location /health {
            return 200 "healthy\n";
        }
    }
}
```

`location` is commonly used to:

- Serve static files with `root` or `alias`.
- Forward HTTP with `proxy_pass`, or gRPC with `grpc_pass` when the corresponding module/feature is available.
- Use `try_files` to pick fallback files/URIs.
- Apply timeouts, caching, headers, access control, and rate limits per route.
- Return direct responses using `return`.

**`proxy_pass` is not a general directive for all of `http` or `server`**: in standard HTTP configurations, place it inside `location`. Some special contexts are supported by specific directives; when using them inside `if`/`limit_except`, verify the `Context` field in official documentation.

A `location` can appear inside an HTTP `server`, and Nginx also supports certain forms of nested `location` under specific rules. However, do not assume arbitrary nesting or that every directive is valid inside a child `location`.

### 2.6. HTTP `upstream`: Backend Pool

```nginx
http {
    upstream api_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 16;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
```

Under `upstream api_pool { ... }`, the lines `server 127.0.0.1:9001;` are **backend members**, not HTTP virtual hosts. `keepalive 16;` here controls the number of cached idle upstream connections per worker (where supported by configuration/Nginx version), not a directive placed in `location`.

You **cannot** place `listen 8080;` inside an HTTP `upstream` block, because `listen` belongs to HTTP `server` or stream `server` context depending on the module.

### 2.7. `stream`: TCP/UDP Proxy, Distinct from `http`

If the Nginx build includes stream support, the layout may look like:

```nginx
events {
    worker_connections 1024;
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:5432;
    }

    server {
        listen 15432;
        proxy_pass tcp_backend;
    }
}
```

Here `proxy_pass tcp_backend;` is a **stream proxy directive** inside stream `server`, whereas in an HTTP reverse proxy `proxy_pass http://api_pool;` normally belongs in `location`. Two directives share a name but belong to different modules and contexts.

Inside `stream`:

- `stream { ... }` sits at `main` level.
- `upstream { ... }` defines a TCP/UDP backend group.
- `server { ... }` defines a TCP/UDP listening endpoint.
- There is no URL-path-based `location` as in HTTP.

An Nginx build with `--with-stream=dynamic` still needs the dynamic module file installed and loaded via `load_module`. If the module is missing or unloaded, Nginx may report `unknown directive "stream"`.

### 2.8. Special Blocks: `map`, `if`, and `limit_except`

**`map`** belongs at the `http` level when creating HTTP variables:

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }
}
```

The lines `default upgrade;` and `'' close;` belong to `map` syntax. They do not turn `map` into an HTTP `server` and do not allow placing `location` inside it.

**`if`** from the HTTP rewrite module has only a few valid contexts, typically HTTP `server` or `location`. An `if` block also restricts child directives; do not treat it as an arbitrary container for any directive.

```nginx
server {
    listen 8080;

    if ($request_method = TRACE) {
        return 405;
    }

    location / {
        return 200 "OK\n";
    }
}
```

This example only illustrates `if` combined with `return` validly inside HTTP `server` context. For routing, avoid overusing `if`: prefer `location`, `map`, or explicit design choices.

**`limit_except`** can appear inside HTTP `location` to restrict certain request methods using directives allowed in that context:

```nginx
location /private/ {
    limit_except GET {
        deny all;
    }
}
```

This example is illustrative: `limit_except GET` also permits HEAD under Nginx rules. Directives inside `limit_except` must be verified individually; not every directive valid in `location` is allowed inside `limit_except`.

## 3. Common Context Reference Table

The table below lists **prominent typical/valid locations**, useful when writing HTTP reverse-proxy configurations. A directive may support additional module-defined contexts; check documentation for your running version and modules for special cases.

| Directive or block | Typical valid contexts | Example usage |
|---|---|---|
| `worker_processes` | `main` | `worker_processes auto;` |
| `pid` | `main` | `pid /run/nginx.pid;` |
| `load_module` | `main` | `load_module modules/ngx_stream_module.so;` |
| `events { }` | `main` | Open event block |
| `worker_connections` | `events` | `worker_connections 2048;` |
| `http { }` | `main` | Open HTTP block |
| HTTP `server { }` | `http` | An HTTP virtual host |
| `listen` (HTTP) | HTTP `server` | `listen 8080;` |
| `server_name` (HTTP) | HTTP `server` | `server_name example.test;` |
| HTTP `location { }` | HTTP `server`; some valid nested `location` forms | `location /api/ { ... }` |
| HTTP `upstream { }` | `http` | Backend pool |
| `server` of HTTP upstream | HTTP `upstream` | `server 127.0.0.1:9000;` |
| `proxy_pass` (HTTP) | HTTP `location` (common case) | `proxy_pass http://api_pool;` |
| `proxy_set_header` | `http`, HTTP `server`, `location` | `proxy_set_header Host $host;` |
| `proxy_read_timeout` | `http`, HTTP `server`, `location` | `proxy_read_timeout 30s;` |
| `grpc_pass` | HTTP `location` (common case) | `grpc_pass grpc://grpc_pool;` |
| `root` | `http`, HTTP `server`, `location`, and some valid sub-contexts | `root /srv/www;` |
| `alias` | `location` | `alias /srv/files/;` |
| `try_files` | HTTP `server`, `location` | `try_files $uri =404;` |
| `log_format` (HTTP) | `http` | Define HTTP access log format |
| `access_log` (HTTP) | `http`, HTTP `server`, `location`, and some sub-contexts | Write request logs |
| `client_max_body_size` | `http`, HTTP `server`, `location` | `client_max_body_size 10m;` |
| `map { }` (HTTP) | `http` | Create variable based on another variable |
| `limit_req_zone` | `http` | Declare rate-limit zone |
| `limit_req` | `http`, HTTP `server`, `location` | Apply request limit |
| `limit_conn_zone` | `http` | Declare connection-limit zone |
| `limit_conn` | `http`, HTTP `server`, `location` | Apply connection limit |
| `proxy_cache_path` | `http` | Declare cache path/zone |
| `proxy_cache` | `http`, HTTP `server`, `location` | Select cache zone for proxy |
| `ssl_certificate` (HTTP) | `http`, HTTP `server` | Certificate for TLS |
| `ssl_certificate_key` (HTTP) | `http`, HTTP `server` | Private key for TLS |
| `stream { }` | `main`, when stream module is available | Open TCP/UDP configuration |
| Stream `server { }` | `stream` | TCP/UDP listener |
| Stream `upstream { }` | `stream` | TCP/UDP backend pool |
| `include` | Many/any context per core config | Load file content at current position |

**Note:** the table shows common placements and modules, **not an exhaustive list of all contexts**. Some directives like `log_format` or `proxy_pass` also have stream counterparts, but **their contexts differ**. When encountering identical directive names, open the exact HTTP or stream module documentation page.

## 4. Reading `Context` Information in Nginx Documentation

Official documentation for each directive typically specifies fields such as:

```text
Syntax:   proxy_read_timeout time;
Default:  proxy_read_timeout 60s;
Context:  http, server, location
```

How to interpret:

- **Syntax:** argument order and terminator.
- **Default:** default value when omitted, which may depend on version/build.
- **Context:** contexts where the directive is permitted.
- **Module:** module providing the directive; may require build options or loading a dynamic module.

For example, `proxy_read_timeout` is allowed in `http`, HTTP `server`, or `location`. Placing it inside `events` or HTTP `upstream` is invalid.

When reading `Context: server`, confirm whether you are looking at the **HTTP module** or the **stream module** documentation. Both use the word `server`, but they are not interchangeable.

**Safe lookup workflow:** locate exact directive name → confirm module → read `Syntax` → read `Context` → compare against current block tree → verify version/build → run `nginx -t`.

## 5. `include` Does Not Create a New Context

This is a common source of errors when configurations are split across multiple files.

Suppose the main configuration is:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/conf.d/*.conf;
}
```

And `/etc/nginx/conf.d/app.conf` contains:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

This configuration is valid regarding **context nesting** because Nginx reads `app.conf` **directly inside the `http` context** at the `include` statement.

If you move the same `include` line to the `main` level:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

include /etc/nginx/conf.d/*.conf;
```

then `app.conf`, starting with HTTP `server { ... }`, is parsed at the `main` level, where HTTP `server` is invalid. You may see an error such as:

```text
nginx: [emerg] "server" directive is not allowed here in /etc/nginx/conf.d/app.conf:1
```

Points to remember:

- `include` **inserts file contents** at the exact spot it appears; it does not implicitly add an `http` or `server` block.
- A `.conf` file does not gain an independent context just because of its filename or being inside `conf.d`/`sites-enabled`.
- If a file already contains `http { ... }`, it must be included in a context that allows `http` (normally `main`); **you cannot include an `http` block inside another `http` block**.
- If a file only contains `location` blocks, it normally must be included **inside an HTTP `server`**.
- If a file only contains per-route directives like `proxy_set_header`, verify each directive's allowed contexts before including it.

Nginx distributions may use different directory names. Check the exact `include` placement in your actual configuration rather than relying on directory names.

## 6. Configuration Inheritance Differs from Context Validity

That a directive is **valid** in `http`, `server`, and `location` does not mean levels always accumulate values under the same rule.

Example:

```nginx
http {
    proxy_read_timeout 30s;
    client_max_body_size 10m;

    server {
        listen 8080;

        location /api/ {
            proxy_read_timeout 60s;
            proxy_pass http://127.0.0.1:9000;
        }

        location /upload/ {
            client_max_body_size 50m;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

- `proxy_read_timeout 30s;` at `http` is the shared setting. `location /api/` declares `60s`, replacing the inherited value for that location.
- `client_max_body_size 10m;` applies globally, while `/upload/` overrides it to `50m`.
- Other locations do not inherit new values from a sibling location.

For directives with lists of values, **inheritance can behave differently**. For example, with `proxy_set_header`, upper-level declarations are inherited only if the current level **has no `proxy_set_header` declarations at all**. Thus:

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Location `/api/` has its own `proxy_set_header`; do not assume the `Host` and `X-Forwarded-Proto` lines at `http` are automatically merged in. Declare all required headers in the same context for deterministic control.

Other directives have their own inheritance behavior, which may even vary by version. Read the behavioral description of **that specific directive**, not just the `Context` line.

## 7. Illustrative Configuration with Proper Context Organization

Suppose two HTTP backends run on `127.0.0.1:9001` and `127.0.0.1:9002`. The goal is for Nginx to listen on port 8080, proxy the API, support a WebSocket route, and apply rate limiting to the API.

```nginx
# ===== main =====
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    # ===== http: declare variable, limit zone, and backend pool =====
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    limit_req_zone $binary_remote_addr zone=api_limit:10m rate=5r/s;

    upstream app_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
        keepalive 16;
    }

    # ===== HTTP virtual host =====
    server {
        listen 8080;
        server_name localhost;

        location = /health {
            return 200 "ok\n";
        }

        location /api/ {
            limit_req zone=api_limit burst=10 nodelay;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://app_pool;
        }

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 1h;
            proxy_pass http://app_pool;
        }
    }
}
```

Placement explanation:

1. `worker_processes` is in `main`, because it adjusts Nginx worker processes.
2. `worker_connections` is inside `events`, because it belongs to connection-management configuration.
3. `map`, `limit_req_zone`, and `upstream` are inside `http` because they declare resources shared across virtual hosts/locations.
4. `listen` and `server_name` are inside HTTP `server`, because they identify the listening endpoint and virtual host.
5. `return`, `limit_req`, `proxy_set_header`, `proxy_read_timeout`, and HTTP `proxy_pass` are used inside `location` to control specific request routes.
6. `location /ws/` sets WebSocket protocol-upgrade headers. This is meaningful only if the backend truly supports WebSocket and clients use the matching protocol.

This snippet illustrates **context structure**. To run end-to-end, you need Nginx installed, real backends, and appropriate network setup. Rate limiting applies by the IP Nginx sees; behind another proxy, trusted client IP handling must be configured carefully. This configuration does not yet enable HTTPS or caching.

### Extension: Where Should HTTPS and Caching Go?

When adding TLS to an HTTP virtual host:

```nginx
http {
    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

This sample **will not run if the certificate files do not exist** or the binary lacks the HTTP SSL module. Valid contexts for HTTP `ssl_certificate` and `ssl_certificate_key` are `http` and HTTP `server`; the example places them inside `server` so each virtual host uses its own certificate. TLS protocol negotiation is also governed by virtual server selection rules and certain settings evaluated on the default server.

For HTTP caching:

```nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2 keys_zone=api_cache:10m inactive=10m max_size=1g;

    server {
        listen 8080;

        location /api/ {
            proxy_cache api_cache;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

`proxy_cache_path` is declared in `http`; `proxy_cache` can be applied in `http`, HTTP `server`, or `location`. The cache directory requires write permission, and real cache configuration also requires key policies, expiration, response handling, and HTTP method rules. Do not assume every API should have caching enabled.

## 8. Common Errors and Fixes

### Error 1: HTTP `server` Placed at `main` Level

**Wrong:**

```nginx
events {}

server {
    listen 8080;
}
```

Typical error message:

```text
"server" directive is not allowed here
```

**Fix:** wrap HTTP `server` inside `http`:

```nginx
events {}

http {
    server {
        listen 8080;
    }
}
```

Note that `server` is also the name of a different directive inside `upstream` or a block inside `stream`; place it in the right context according to its purpose.

### Error 2: `location` Directly Inside `http`

**Wrong:**

```nginx
http {
    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

**Fix:** place HTTP `location` inside an HTTP `server`:

```nginx
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

### Error 3: `proxy_pass` Directly Inside HTTP `server`

**Wrong:**

```nginx
http {
    server {
        listen 8080;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

**Fix:** place HTTP `proxy_pass` inside an appropriate `location`:

```nginx
http {
    server {
        listen 8080;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

### Error 4: `limit_req_zone` Inside `server`

**Wrong:**

```nginx
http {
    server {
        listen 8080;
        limit_req_zone $binary_remote_addr zone=reqs:10m rate=5r/s;
    }
}
```

**Fix:** create the zone at the `http` level, then apply the limit inside `server`/`location`:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=reqs:10m rate=5r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=reqs burst=10 nodelay;
            return 200 "ok\n";
        }
    }
}
```

### Error 5: Confusing HTTP Proxy with Stream Proxy

**Wrong intent:** wanting to proxy TCP but writing:

```nginx
http {
    server {
        listen 15432;
        location / {
            proxy_pass tcp_backend;
        }
    }
}
```

**Fix:** use `stream` with stream proxy syntax, if the stream module is present:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:5432;
    }

    server {
        listen 15432;
        proxy_pass tcp_backend;
    }
}
```

This `stream` block belongs in the `main` context of the overall configuration, not inside `http`.

### Error 6: `unknown directive` Despite Placing at the Right Level

Messages such as `unknown directive "stream"`, `unknown directive "grpc_pass"`, or similar **differ** from `directive is not allowed here`:

- `unknown directive` usually indicates a **misspelled directive name**, a feature absent in that version, or a module providing the directive that has not been built/loaded.
- `directive is not allowed here` usually means the directive **is recognized**, but appears in an invalid context.
- `invalid number of arguments` means the directive is recognized but the argument count is wrong.
- `unexpected "}"`, `directive ... is not terminated by ";"`, or `unexpected end of file, expecting "}"` indicate syntax/delimiter errors.

In addition, an error in an `include` file may report the line number within that included file. Locate **both the error line and the parent block** in the main configuration file.

## 9. Step-by-Step Configuration Verification

### 9.1. Identify the Binary and Modules

```bash
nginx -v 2>&1
nginx -V 2>&1
```

`nginx -V` displays compile-time options. For dynamic modules, verify module installation/loading and `load_module` placement in the configuration. Note that a module may be built in by default without appearing as a `--with-...` flag.

### 9.2. Validate Syntax Before Reloading

```bash
nginx -t
```

When valid, Nginx typically prints:

```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

The path in the output is only an example. On failure, Nginx usually indicates the file and line; inspect its position in the context tree rather than looking solely at the directive on that line.

If testing a separate configuration file:

```bash
nginx -t -c /path/to/nginx.conf
```

Use only your actual path. Where a service uses `-p` or other startup options, check the corresponding environment and parameters.

### 9.3. Print the Effective Loaded Files to Locate `include`

```bash
nginx -T
```

`nginx -T` validates and prints the configuration along with included contents, helping identify which block a directive appears in. Output may contain file paths and sensitive configuration values; review before sharing outside the operations team.

When encountering errors, follow this sequence:

1. **Read the message:** directive name, error type, file path, and line number.
2. **Trace the parent block:** walk outward from the error line across `{` and `}` to identify `main`/`http`/`server`/`location`/`upstream`/`stream`.
3. **Identify the module:** HTTP or stream, whether a dynamic module is involved, and whether the version supports the directive.
4. **Check Syntax and Context:** verify placement and arguments.
5. **Fix at the right level:** move zone/cache/upstream definitions to `http`, keep route config in `location`, or move `include` groups to an appropriate context.
6. **Re-run `nginx -t`:** reload only after syntax checks pass and referenced files are valid.
7. **Verify behavior:** send real requests to the virtual host/backend to confirm routing, TLS, WebSocket, or rate limiting works as expected.

`nginx -t` checks configuration and required files, **not whether backends are running or behaving properly**. A configuration can be valid while requests still return `502 Bad Gateway` or `504 Gateway Timeout` due to connection errors, timeouts, or backend issues.

### 9.4. Reload After Verification

```bash
nginx -t
nginx -s reload
```

Only run reload when `nginx -t` succeeds and you actually intend to apply changes. With systemd, use the appropriate system service management command. Reloading does not replace post-deployment request/response verification.

## 10. Practice Exercise: Find the Right Context

Given these requirements:

| Requirement | Where to declare | Why |
|---|---|---|
| Increase configured connections per worker | `events` | Belongs to event/connection management |
| Define an API backend pool shared by multiple routes | `http` → `upstream` | HTTP backend pools are declared at the HTTP level |
| Change the virtual host hostname | HTTP `server` | `server_name` describes the host |
| Forward `/api/` to backend | HTTP `server` → `location /api/` | HTTP `proxy_pass` handles request routes |
| Define a 10 MB rate-limit zone | `http` | `limit_req_zone` declares a shared zone |
| Apply rate limit to `/login/` | HTTP `location /login/` | `limit_req` applies limits to a route |
| Define an HTTP access log format | `http` | HTTP `log_format` sits at HTTP level |
| Set a per-host certificate for an HTTPS virtual host | HTTP `server` | `ssl_certificate` applies to the virtual host |
| Proxy TCP without URI paths | `stream` → `server` | This is a TCP/UDP proxy, not an HTTP `location` |
| Load stream module from a `.so` file | `main` | `load_module` belongs at the outermost level |

### Exercise A: Fix Three Context Errors

Inspect the **wrong** configuration:

```nginx
worker_processes auto;
worker_connections 1024;

http {
    server {
        listen 8080;
        upstream api_pool {
            server 127.0.0.1:9000;
        }
        proxy_pass http://api_pool;
    }
}
```

There are three direct context errors:

1. `worker_connections` is in `main`; move it into `events { ... }`.
2. `upstream api_pool { ... }` is in HTTP `server`; move it to the `http` level.
3. HTTP `proxy_pass` is in `server`; move it into a matching `location`.

Fixed version:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream api_pool {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location / {
            proxy_pass http://api_pool;
        }
    }
}
```

### Exercise B: Evaluate an Include File

A file `api-locations.conf` contains only:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Should `include api-locations.conf;` be placed in `http` or inside HTTP `server`?

**Answer:** inside HTTP `server`. There, `location` properly handles requests for the virtual host. If included directly in `http`, `location` is invalid there.

### Exercise C: Distinguish Three Messages

Explain the meaning and first diagnostic step for each:

1. `"proxy_pass" directive is not allowed here`: check the parent block; HTTP `proxy_pass` may be placed in `server` or `http` instead of `location`.
2. `unknown directive "stream"`: check the stream module and dynamic module loading; also check directive spelling/version.
3. `"server" directive is not allowed here` in `conf.d/app.conf`: check which context includes that file; for standard HTTP `server`, the include point must be inside `http`.

## 11. Principles to Remember

- Nginx configuration is a **context tree**, from `main` down to child blocks.
- A directive is valid when it has **valid syntax, the right module, and a valid context**; both content and placement matter.
- `server`, `upstream`, and `proxy_pass` can appear in both HTTP and stream with different roles; check which module applies.
- `include` does not create a context; file contents are parsed at the include site.
- Valid context is **not enough** to infer inheritance: each directive has its own override/merge rules.
- Use `nginx -t` to catch configuration errors; use `nginx -T` to inspect the configuration tree and included files; use real requests and logs to verify behavior in front of backends.

Once fluent with these rules, you can extend Nginx configurations for TLS/HTTPS, caching, WebSocket, gRPC, load balancing, rate limiting, and logging while keeping the structure clear, testable, and easy to troubleshoot.
