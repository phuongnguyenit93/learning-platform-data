# Splitting Configurations with include and Organizing Files by Function

When Nginx initially serves a single website, the entire configuration can live in one `nginx.conf` file. However, once a system has multiple virtual hosts, backends, TLS rules, rate limits, caching, and WebSockets, putting every directive in one long file makes it hard to audit blast radius, encourages inconsistent copy-pasting, and complicates safe rollouts.

In the **NETWORK_PROXY_NGINX** module, this lesson shows how to use **`include`** to split Nginx configurations into files by **role and context**. The goal is to build a clean structure suited for both web servers and reverse proxies—managing `server`/`location`, load-balanced `upstream`, TLS/HTTPS settings, caching, WebSocket/gRPC, access control, rate limiting, and logging—while still understanding exactly how Nginx reads and applies them.

After this lesson, you should be able to:

- Explain accurately how `include` inserts directives from other files into the configuration being parsed.
- Choose proper placements for `http`, `server`, `location`, `upstream`, `map`, and reusable snippets.
- Build a complete multi-file configuration set and verify it with `nginx -t` and `nginx -T`.
- Detect errors caused by wrong context, duplicate includes, duplicate directives, location precedence, and inheritance rules.
- Roll out configuration changes with syntax checks, reloads, and request-path testing.

## 1. How Does `include` Work?

### 1.1. Nginx Parses a Single Configuration Tree Despite Multiple Files

The main file is commonly `/etc/nginx/nginx.conf`. `include` directives instruct Nginx to read additional content from matching files **right at the include site** during configuration parsing.

Example:

~~~nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
~~~

If `/etc/nginx/conf.d/site-a.conf` contains:

~~~nginx
server {
    listen 8080;
    server_name a.example.test;
}
~~~

then in terms of **scope**, the result is equivalent to placing that `server { ... }` block directly inside `http { ... }`.

~~~mermaid
flowchart TD
    A["nginx.conf"] --> B["main context"]
    B --> C["events { ... }"]
    B --> D["http { ... }"]
    D --> E["include http.d/*.conf"]
    D --> F["include sites-enabled/*.conf"]
    E --> G["map, upstream, zone, log_format"]
    F --> H["server: app.example.test"]
    F --> I["server: api.example.test"]
    H --> J["location /api/"]
    J --> K["include snippets/proxy-common.conf"]
~~~

`include` does not create a separate module, separate process, or isolated variable namespace. Nor does it provide parameters, loops, or conditionals like a template engine. Loaded directives remain subject to Nginx's **context, inheritance, and duplication rules**.

### 1.2. Syntax and Paths

You can specify an exact file:

~~~nginx
include /etc/nginx/snippets/proxy-common.conf;
~~~

or use a glob pattern:

~~~nginx
include /etc/nginx/sites-enabled/*.conf;
~~~

The pattern `*.conf` matches filenames in that directory. It does not recursively traverse subdirectories automatically. Every matching file is parsed as part of the configuration.

Points to keep in mind:

| Usage | Practical behavior |
|---|---|
| `include /etc/nginx/snippets/proxy-common.conf;` | Reads the exact file; a missing file usually causes configuration testing to fail. |
| `include /etc/nginx/sites-enabled/*.conf;` | Reads files matching the pattern; if none match, no extra directives are added. |
| `include snippets/proxy-common.conf;` | Relative paths are resolved against Nginx's **configuration prefix**; do not assume relative to the file containing `include`. |
| `include /etc/nginx/sites-enabled/*;` | May load backup files, temporary files, or unintended links; restrict to `.conf` extension. |

Relative paths also depend on how Nginx is built/started with prefix options; when documenting across hosts or environments, **absolute paths** make intent clearer. `nginx -V` reveals build options and default config paths; `nginx -T` shows which files are actually loaded.

### 1.3. A New File Does Not Create a New Context

**Valid** example:

~~~nginx
# nginx.conf
http {
    include /etc/nginx/http.d/upstreams.conf;
    include /etc/nginx/sites-enabled/*.conf;
}
~~~

~~~nginx
# http.d/upstreams.conf
upstream app_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
~~~

~~~nginx
# sites-enabled/app.conf
server {
    listen 8080;

    location /api/ {
        proxy_pass http://app_backend;
    }
}
~~~

`upstreams.conf` **does not wrap itself in `http { }`** because it is already included inside `http`. Writing `http { ... }` inside that file and including it inside `http` triggers a context error due to nested `http` blocks.

Another **wrong-context** example:

~~~nginx
server {
    include /etc/nginx/http.d/upstreams.conf;
}
~~~

`upstream` belongs in `http` context, not directly inside `server`. When `include` inserts its contents into `server`, the error looks like: `"upstream" directive is not allowed here`.

## 2. Designing Directory Structure by Role

No single directory layout is mandated for all Nginx installations. Some Linux packages provide `conf.d/*.conf`, Debian/Ubuntu commonly also include `sites-available` and `sites-enabled`, while containers may only have `/etc/nginx/conf.d/default.conf`. What matters is that **each directory has a clear purpose** and the `include` statements in `nginx.conf` match that purpose.

A reference structure:

~~~text
/etc/nginx/
├── nginx.conf
├── mime.types
├── http.d/
│   ├── 00-maps.conf
│   ├── 10-upstreams.conf
│   └── 20-policies.conf
├── sites-available/
│   └── app.example.test.conf
├── sites-enabled/
│   └── app.example.test.conf -> ../sites-available/app.example.test.conf
├── snippets/
│   ├── proxy-common.conf
│   └── tls-common.conf
└── tls/
    ├── site.crt
    └── site.key
~~~

| Location | Function | Context at include point |
|---|---|---|
| `nginx.conf` | Entry point; process settings, `events`, `http` block, and top-level includes | `main` |
| `http.d/00-maps.conf` | Derived variables used across virtual hosts, such as `map` for WebSocket | `http` |
| `http.d/10-upstreams.conf` | Backend pool declarations, load balancing, and keepalive | `http` |
| `http.d/20-policies.conf` | Rate-limit zones, proxy cache, log formats | `http` |
| `sites-available/*.conf` | Managed virtual host configs, not necessarily enabled yet | Not automatically loaded unless included/linked |
| `sites-enabled/*.conf` | Active virtual hosts, usually symlinks to `sites-available` | `http`, containing `server` blocks |
| `snippets/proxy-common.conf` | Reusable directives for proxy `location` blocks | Appropriate `location` |
| `snippets/tls-common.conf` | Reusable TLS settings | `http` or `server` if directives permit |
| `tls/*` | Certificates and private keys; referenced only, never included as config files | Not applicable |

**Do not place snippet folders inside a glob meant for virtual hosts.** For instance, `include /etc/nginx/conf.d/*.conf` should only load files valid at that point. A file containing `proxy_set_header` meant for `location`, if accidentally swept into `http` by a glob, can apply much more broadly than intended or cause inheritance surprises. Clear directory separation prevents this mistake.

### 2.1. `sites-available` and `sites-enabled` Are Just Conventions

Nginx has no built-in understanding of these two directory names. They work when the configuration contains:

~~~nginx
http {
    include /etc/nginx/sites-enabled/*.conf;
}
~~~

On Unix systems, a virtual host can be enabled with a symlink:

~~~bash
sudo ln -s ../sites-available/app.example.test.conf \
  /etc/nginx/sites-enabled/app.example.test.conf
~~~

The symlink lives in `sites-enabled` and points to the file in `sites-available`. If you **include both `sites-available/*.conf` and `sites-enabled/*.conf`**, Nginx may parse the same virtual host twice, producing duplicate servers or warnings/conflicts. Maintain only one loading path per active configuration.

The name `sites-enabled` does not enable or disable anything dynamically at runtime either. After adding or removing a symlink, you still must test the configuration and reload Nginx.

### 2.2. Name by Purpose, Avoid Relying on Implicit Ordering

Names like `00-maps.conf`, `10-upstreams.conf`, and `20-policies.conf` help readers recognize functional groups. However, do not build systems that strictly depend on glob traversal order across all environments; declare components in valid contexts and avoid fragile order dependencies.

There are cases where **order genuinely matters**, such as regex `location` blocks matching the same URI, which Nginx evaluates in order of appearance. Avoid scattering competing same-level regexes across separate snippets and relying on numeric filename prefixes to preserve routing semantics. When order decides behavior, keep rules together or use unambiguous structures.

## 3. Complete Example: From `nginx.conf` to Virtual Hosts

The following example uses Linux with Nginx listening on port **8080**, two HTTP backends at `127.0.0.1:9001` and `127.0.0.1:9002`, and static directory `/srv/www/app`. It demonstrates a self-consistent configuration set; to run in practice, create the matching files, permissions, directories, and backends. The worker user may be `nginx` or `www-data` depending on the environment.

### 3.1. Main File: `/etc/nginx/nginx.conf`

~~~nginx
user nginx;
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    sendfile on;

    include /etc/nginx/http.d/*.conf;
    include /etc/nginx/sites-enabled/*.conf;
}
~~~

This file holds **process-level** settings and chooses where HTTP configurations are loaded. There is one `events` block and one `http` block in this pattern. `user nginx;` fits deployments where master starts with privileges to drop workers to the `nginx` account; if master runs non-root, adjust to match the service identity.

Inspect any existing `nginx.conf` before replacing it with an example: distro packages often include log paths, temp paths, dynamic modules, and other essential includes.

### 3.2. Shared Variables: `/etc/nginx/http.d/00-maps.conf`

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      '';
}
~~~

`map` derives `$connection_upgrade` from the client's `Upgrade` header:

- If the client sends an upgrade header, the value becomes `upgrade`.
- If that header is empty or absent, the result is an empty string. When used in `proxy_set_header Connection ...`, Nginx omits an empty header rather than forcing upstream connections closed.

This pattern lets the same proxy snippet serve regular HTTP requests and WebSockets. `map` belongs in the `http` context, so do not put it inside a `server` file or include it from a `location`.

### 3.3. Backend Pool: `/etc/nginx/http.d/10-upstreams.conf`

~~~nginx
upstream api_backend {
    server 127.0.0.1:9001 max_fails=3 fail_timeout=30s;
    server 127.0.0.1:9002 max_fails=3 fail_timeout=30s;

    keepalive 16;
}
~~~

The `upstream` block creates the logical name `api_backend` shared across locations instead of repeating backend addresses everywhere. With two servers like this, Nginx defaults to round-robin selection; `max_fails`/`fail_timeout` support passive failure tracking per Nginx's mechanism.

`keepalive 16` is the cache size of **idle upstream connections per worker**, not a limit on total concurrent connections to the backend. Reuse also depends on upstream HTTP version and connection headers configured in the location.

When scaling backends or switching strategies like `least_conn`, usually only the `upstream` section needs updating rather than multiple virtual hosts.

### 3.4. HTTP-Level Policies: `/etc/nginx/http.d/20-policies.conf`

~~~nginx
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=5r/s;
limit_req_status 429;

proxy_cache_path /var/cache/nginx/api
    levels=1:2
    keys_zone=api_cache:10m
    max_size=256m
    inactive=10m
    use_temp_path=off;

log_format service '$remote_addr "$request" status=$status '
                   'upstream="$upstream_addr" upstream_status="$upstream_status" '
                   'request_time=$request_time upstream_time=$upstream_response_time';
~~~

These three directive groups have distinct roles:

- `limit_req_zone` **declares a state zone** tracking request rates keyed by `$binary_remote_addr`. Per-endpoint enforcement is configured with `limit_req`.
- `proxy_cache_path` **declares a cache zone** `api_cache` and disk storage location. The cache is only used where `proxy_cache api_cache;` is enabled.
- `log_format` **names a log format** `service` for virtual hosts to reference in `access_log`.

This file holds only `http`-level declarations, not site-specific logic. When rate limiting by real client IP behind a load balancer, configure trusted-proxy/Real IP handling properly; relying on raw `$remote_addr` behind an upstream proxy can lump all clients under one address.

**Deployment note:** `/var/cache/nginx/api` and parent directories must be writable by the Nginx worker user. If cache permissions are wrong, runtime failures still occur even when `nginx -t` reports the syntax is valid.

### 3.5. Proxy Snippet: `/etc/nginx/snippets/proxy-common.conf`

~~~nginx
proxy_http_version 1.1;

proxy_set_header Host              $host;
proxy_set_header X-Real-IP         $remote_addr;
proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Request-ID      $request_id;

proxy_set_header Upgrade           $http_upgrade;
proxy_set_header Connection        $connection_upgrade;

proxy_connect_timeout 3s;
~~~

This snippet is designed to be **included inside locations using `proxy_pass`**. Sharing it ensures endpoints send consistent headers to backends. Deriving `$connection_upgrade` in `00-maps.conf` lets WebSocket requests perform upgrades while ordinary requests do not send a special `Connection` header.

The snippet intentionally **omits `proxy_read_timeout`**. An API endpoint might use `30s`, while WebSocket needs a longer idle window such as `1h`. If both snippet and location declare a directive allowed only once per context, Nginx reports a duplicate-directive error rather than treating it as an "override".

When passing `X-Forwarded-For` or `X-Forwarded-Proto`, the backend must know the trusted proxy chain before treating those headers as verified client identity; externally supplied headers can be spoofed.

### 3.6. Virtual Host: `/etc/nginx/sites-available/app.example.test.conf`

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log service;

    location = /healthz {
        default_type text/plain;
        return 200 "ok";
    }

    location /assets/ {
        root /srv/www/app;
        try_files $uri =404;
    }

    location ^~ /api/ {
        limit_req zone=api_limit burst=10 nodelay;

        include /etc/nginx/snippets/proxy-common.conf;
        proxy_read_timeout 30s;
        proxy_pass http://api_backend;
    }

    location ^~ /public-api/ {
        include /etc/nginx/snippets/proxy-common.conf;

        proxy_cache api_cache;
        proxy_cache_valid 200 30s;
        add_header X-Cache-Status $upstream_cache_status always;

        proxy_read_timeout 30s;
        proxy_pass http://api_backend;
    }

    location ^~ /ws/ {
        include /etc/nginx/snippets/proxy-common.conf;
        proxy_read_timeout 1h;
        proxy_pass http://api_backend;
    }

    location / {
        return 404;
    }
}
~~~

This single virtual host handles all required paths while delegating repeated boilerplate to shared files:

| Request | Location | Expected behavior |
|---|---|---|
| `GET /healthz` | `= /healthz` | Nginx returns 200 directly; no backend call |
| `GET /assets/logo.svg` | `/assets/` | Reads `/srv/www/app/assets/logo.svg` |
| `GET /api/orders` | `^~ /api/` | Rate-limits request, then forwards to `api_backend` |
| `GET /public-api/catalog` | `^~ /public-api/` | May serve from cache; on cache miss, calls backend |
| `GET /ws/chat` with Upgrade | `^~ /ws/` | Proxies WebSocket handshake if backend supports it |
| `GET /unknown` | `/` | Returns 404 from Nginx |

Prefixes `/api/`, `/public-api/`, and `/ws/` use `^~` so future regex locations for static files will not accidentally hijack them.

`proxy_pass http://api_backend;` in this example **has no URI part after the upstream**, so `/api/orders?status=open` normally forwards with path `/api/orders?status=open`. If the backend expects `/orders` instead of `/api/orders`, design an explicit URI rewrite; adding a trailing `/` to `proxy_pass` inside a prefix location alters the path received by the backend.

**Caching note:** cache only appropriate responses. The sample enables caching for an endpoint assumed to return public data. For personalized content or cookie/token-dependent endpoints, build proper cache keys and bypass rules; do not apply blindly to all APIs. `proxy_cache_valid 200 30s` sets storage duration for eligible 200 responses, while cache rules and backend headers continue governing storage or bypass.

In practice, the symlink in `sites-enabled` pointing to this virtual host file is what causes Nginx to load the `server` block. Creating a file in `sites-available` alone without a matching include/symlink leaves the site unloaded.

## 4. Where Can `include` Be Used? Context Reference Table

Nginx classifies directives by allowed context. `include` can appear in many contexts, provided **the contents of the included file are valid at the exact insertion point**.

| Directive or block | Typical valid context | Recommended placement |
|---|---|---|
| `worker_processes`, `pid`, `load_module` | `main` | `nginx.conf` |
| `events { ... }` | `main` | `nginx.conf` |
| `http { ... }` | `main` | `nginx.conf` |
| `map ... { ... }` | `http` | `http.d/*-maps.conf` |
| `upstream ... { ... }` | `http` | `http.d/*-upstreams.conf` |
| `limit_req_zone`, `proxy_cache_path`, `log_format` | `http` | `http.d/*-policies.conf` |
| `server { ... }` (HTTP) | `http` | `sites-enabled/*.conf` |
| `location ... { ... }` | `server` or valid nested location | Inside virtual host file or dedicated snippet |
| `proxy_pass` | `location` or module-permitted contexts | Target proxy location |
| `proxy_set_header`, `proxy_read_timeout` | `http`, `server`, `location` | Snippet included at the desired scope |
| `ssl_certificate`, `ssl_certificate_key` | `http`, `server` | TLS virtual host or shared TLS config |
| `allow`, `deny`, `auth_basic` | `http`, `server`, `location`, and related module contexts | Access-control snippet with clear scope |
| `limit_req`, `proxy_cache` | `http`, `server`, `location` | Virtual host/location actually enforcing the policy |

Example including an access-control snippet:

~~~nginx
# /etc/nginx/snippets/admin-access.conf
allow 10.10.0.0/16;
deny all;
~~~

~~~nginx
server {
    listen 8080;

    location /admin/ {
        include /etc/nginx/snippets/admin-access.conf;
        proxy_pass http://api_backend;
    }
}
~~~

This snippet applies inside `location /admin/`. It does not restrict other locations simply by existing in the Nginx config tree. When combining IP checks and authentication in complex policies, verify how Nginx coordinates access handlers, especially if using `satisfy any`.

### 4.1. Each File Can Hold Multiple Directives in the Same Context

Each file does not have to contain only one `server` block or only one `upstream`. Related `upstream` blocks can be grouped into one file per service group; a large virtual host can also be split into snippets containing `location` blocks included **inside `server`**.

Example:

~~~nginx
# Inside a server block:
include /etc/nginx/locations/app-api.conf;
include /etc/nginx/locations/app-static.conf;
~~~

These files must contain `location { ... }` blocks valid inside `server`, not extra `server { ... }` wrappers. If a virtual host has only a few simple locations, keeping them in one file is usually easier to read. Over-splitting into dozens of tiny files does not automatically improve configuration quality.

## 5. Include Does Not Replace Inheritance and Merging Rules

One of the hardest bugs to spot is **reading every file accurately yet misunderstanding effective directives** across `http`, `server`, and `location`.

### 5.1. Inheritance Does Not Mean Merging All Values

Many directives in `http` provide defaults for `server` and `location`. However, each module defines its own inheritance behavior.

Example with `proxy_set_header`:

~~~nginx
http {
    proxy_set_header X-Trace-Source "shared";

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://api_backend;
        }
    }
}
~~~

In standard Nginx configurations, parent `proxy_set_header` directives are inherited only if **the current level declares no `proxy_set_header` at all**. Because this location declares `proxy_set_header Host`, `X-Trace-Source` from `http` may **not be inherited** as expected.

An easy-to-audit solution is putting **the entire shared proxy header set** into a snippet like `proxy-common.conf` and including it once in each location that needs that set; exceptions are designed intentionally. Do not guess based on file location: verify the directive's specific inheritance rule.

Similarly, many Nginx versions inherit `add_header` only when the child level declares no `add_header`. Newer releases add options to control header inheritance, so verify your running version and configuration when reusing security header snippets. For instance, adding `add_header X-Debug ...` inside a location can drop inherited security headers in specific versions/configurations.

### 5.2. Not Every Directive Declared Twice Overrides the First

Error-prone example:

~~~nginx
# proxy-common.conf
proxy_read_timeout 30s;
~~~

~~~nginx
location /ws/ {
    include /etc/nginx/snippets/proxy-common.conf;
    proxy_read_timeout 1h;
    proxy_pass http://api_backend;
}
~~~

Two `proxy_read_timeout` directives appear **in the same location context after inclusion**, so in typical Nginx releases this triggers a duplicate-directive error. "Later declaration overrides earlier" is not a universal rule.

Keep `proxy_read_timeout` in each location (letting each endpoint decide) or maintain separate snippets for API and WebSocket without overlapping includes.

### 5.3. Location Ordering Remains Logical Configuration Order

If two regex locations match the same URI, Nginx typically picks the first matching regex in configuration order. By contrast, exact locations and prefix locations follow separate precedence rules that cannot be explained simply as "first included file wins."

Example:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
}

location ~* \.(css|js)$ {
    root /srv/www/app;
}
~~~

Requests to `/api/app.js` still enter `^~ /api/` because `^~` stops regexes from overriding the matched prefix. Removing `^~` allows the `.js` regex to match even though `/api/` appears earlier.

Therefore, when moving `location` blocks into separate files, examine **the entire set of locations within the same virtual host**, not just one file in isolation.

## 6. Extending the Structure for TLS/HTTPS and gRPC

TLS and gRPC features follow the same principle: **declare in the right context, and use snippets to remove meaningful duplication**.

### 6.1. Shared TLS Snippet

A snippet containing only directives valid inside `server`:

~~~nginx
# /etc/nginx/snippets/tls-common.conf
ssl_session_cache shared:TLS:10m;
ssl_session_timeout 10m;
~~~

It can be included in appropriate HTTPS virtual hosts:

~~~nginx
server {
    listen 8443 ssl;
    server_name secure.example.test;

    ssl_certificate     /etc/nginx/tls/site.crt;
    ssl_certificate_key /etc/nginx/tls/site.key;
    include /etc/nginx/snippets/tls-common.conf;

    location / {
        include /etc/nginx/snippets/proxy-common.conf;
        proxy_pass http://api_backend;
    }
}
~~~

This is an **independent extension sample**, not an enabled virtual host in the port 8080 HTTP setup from Section 3. To run it, supply valid certificates, read permissions for the process loading keys, and matching listeners. Never place private keys in Git or shared snippets.

Important TLS options such as `ssl_protocols` can be influenced by the default server and TLS handshake timing before the full virtual host is known. With multiple HTTPS websites sharing an address/port, align TLS policy at the right level and test actual handshakes rather than assuming every option is selected by `server_name` after the HTTP request arrives.

### 6.2. The gRPC Case

gRPC typically requires HTTP/2 on the client-to-Nginx connection. A gRPC virtual host may include:

~~~nginx
# Standalone sample for Nginx supporting "http2 on"
server {
    listen 8443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.crt;
    ssl_certificate_key /etc/nginx/tls/grpc.key;
    include /etc/nginx/snippets/tls-common.conf;

    location / {
        grpc_pass grpc://127.0.0.1:50051;
    }
}
~~~

On older Nginx releases, enabling HTTP/2 may use `listen 8443 ssl http2;` instead of `http2 on;`. Verify your version and compiled modules before applying. `grpc_pass` can live in a gRPC-specific snippet if multiple locations share policies, though it **cannot** be swapped with `proxy_pass` and still automatically preserve gRPC behavior.

Thus, splitting files by TLS or gRPC is purely organization; whether TLS, HTTP/2, or gRPC works depends on **specific directives and Nginx modules**, not directory names.

## 7. Enabling, Validating, and Reloading Multi-File Configurations

A safe workflow when modifying configurations:

1. **Identify the active configuration.** Avoid assuming the instance reads `/etc/nginx/nginx.conf` if started with `-c` or a custom prefix.
2. **Add or edit files according to role.** When adding a virtual host, put it in `sites-available` and create a symlink in `sites-enabled` to enable it.
3. **Check syntax and accessibility of required resources.** Run `nginx -t` with permissions and options matching the real service.
4. **Inspect loaded configuration.** `nginx -T` prints the combined configuration and included files, helping catch duplicate includes or wrong paths.
5. **Reload in a controlled way.** Only after validation passes should you ask Nginx to reload; then send test requests and check logs.
6. **Verify runtime behavior.** Valid syntax does not confirm backends are up, file permissions are right, certificates match domains, or caching serves correct data.

Illustrative commands on Linux:

~~~bash
sudo nginx -V
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/healthz

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/api/orders
~~~

If not using systemd, use the appropriate process-control mechanism, such as `nginx -s reload` when the instance is running and PID access is available.

**Important:** `nginx -T` prints configuration contents to the terminal/stdout, which may include sensitive data such as inline passwords, tokens, or internal paths. Share only reviewed and redacted output. The command also does not perform a reload itself.

On a valid Nginx reload, the master normally starts workers with the new configuration and lets old workers finish existing connections before exiting. If reload fails, the active configuration usually keeps serving; still, check logs to confirm actual state. Do not equate "`nginx -t` reports OK" with "every request will succeed."

### 7.1. Testing Each Branch from the Example

You can list expected outcomes before testing:

| Check | What to verify |
|---|---|
| `GET /healthz` | 200 from Nginx without contacting upstream |
| `GET /assets/logo.svg` | Real file exists and worker can read it; path matches `root` |
| `GET /api/orders` | Request reaches a server in `api_backend` |
| `GET /public-api/catalog` twice | If response is cacheable, logs/headers show appropriate miss/hit |
| WebSocket to `/ws/chat` | Upgrade handshake succeeds if backend supports it, without overly short read timeouts |
| `GET /unknown` | 404 from fallback location |

If backends have not started, proxied requests may return 502; that does not prove `include` is broken. If static files are missing or unreadable by the worker, static requests can also fail despite `nginx -t` passing.

## 8. Common Errors When Splitting Configurations

| Symptom or log | Common cause | Inspection and fix |
|---|---|---|
| `"server" directive is not allowed here` | File containing `server` included inside `server`/`location` or invalid context | Check include site; move virtual host file into `http` |
| `"upstream" directive is not allowed here` | `upstream` block sits outside `http` | Move include into `http` |
| `"http" directive is not allowed here` | File already containing `http { ... }` included inside `http` | Remove redundant wrapper or move include to `main` |
| `"proxy_read_timeout" directive is duplicate` | Directive declared in both snippet and location at the same level | Declare directive once per chosen policy |
| `duplicate location "/api/"` | Two files/snippets define the same location in one server | Use `nginx -T` to find both declarations; merge or adjust routing |
| `a duplicate default server for ...` | Multiple virtual hosts specify `default_server` on the same address/port | Designate one default server per listen combination |
| `conflicting server name ... ignored` | Servers share conflicting hostnames on the same address/port | Audit loaded files, duplicate links, and `server_name` |
| `open() "...conf" failed (2: No such file or directory)` | Specific included file missing or broken symlink | Check full path and symlink target |
| `unknown "connection_upgrade" variable` | `map` definition not loaded or wrong context/variable name | Inspect `00-maps.conf` and includes |
| `unknown log format "service"` | Target `log_format` not defined in active configuration | Check format-defining include and `http` context |
| `unknown "api_limit" zone` or similar zone error | `limit_req_zone` missing or misspelled | Check policies file and applied zone name |
| Requests hit wrong backend | Location precedence differs from expectations or URI modified | Check `location`, `^~`, regex, `proxy_pass`, and access logs |
| New config has no effect | File sits only in `sites-available`, glob misses it, or reload wasn't run | Check `nginx -T`, symlink, and reload status |
| 403/502 despite valid syntax | Wrong web/socket permissions, backend down, or OS policy block | Read error log, verify worker UID, backend, and path permissions |

Do not try to "fix" issues by copying the same directive across multiple files "to be sure it gets loaded." That creates unpredictable state and more conflicts.

### 8.1. Why an Overly Broad Glob Breaks Configurations

Suppose:

~~~nginx
http {
    include /etc/nginx/sites-enabled/*;
}
~~~

And the directory contains:

~~~text
app.conf
app.conf.bak
app.conf~
~~~

All three filenames match `*`. If the backups contain the same `server`, Nginx may emit duplicate warnings or apply unintended settings. Using `*.conf` and ensuring backups do not carry matching extensions reduces accidental loads; better yet, keep `sites-enabled` strictly for symlinks of genuinely enabled sites.

### 8.2. Files Are Included, Yet Errors Surface Only on Requests

For example, a virtual host with `proxy_pass http://api_backend;` is completely syntactically valid even when the backend is stopped. Nginx still reloads cleanly; only when clients hit `/api/...` does 502 appear. Likewise, a cache directory might fail only when Nginx writes a file; WebSocket upgrade issues might surface only on requests with `Upgrade`.

Distinguish three classes:

- **Parse/config errors:** caught by `nginx -t`, such as wrong context, duplicate directives, or bad include paths.
- **Resource initialization errors:** when master/worker load config and open listeners, TLS keys, logs, or shared memory zones.
- **Runtime errors:** when HTTP requests hit static files, proxy connections, cache, sockets, or backends.

Splitting configurations helps isolate **which file contains the relevant directive**, but does not replace checking logs and live request flows.

## 9. Principles for Managing Changes and Maintaining Configurations

A maintainable layout generally follows these rules:

1. **Give each file one clear responsibility:** process settings in `nginx.conf`, shared HTTP resources in `http.d`, virtual hosts in `sites-available`, reusable blocks in `snippets`.
2. **Use a single include path per active config:** never include both a source file and its symlink; keep snippets out of site-enabling globs.
3. **Keep snippets small and context-explicit:** document whether a snippet is included in `http`, `server`, or `location`; do not share one snippet across contexts with different semantics.
4. **Place exceptions where they belong:** WebSocket timeouts in the WebSocket location; TLS certificates per virtual host; API-specific limits in the API location. Avoid pushing everything into global defaults.
5. **Audit inheritance and conflicts:** especially `proxy_set_header`, `add_header`, `proxy_read_timeout`, and regex locations.
6. **Store secrets securely:** private keys, credentials, or tokens must not live inside public configs, backup files, or unprotected Git repositories.
7. **Version-control non-secret configuration:** review changes to virtual hosts, upstreams, and snippets; pair with controlled deployment steps for symlinking, testing, and reloading.
8. **Record test endpoints:** each virtual host should have at least a health URI, a primary endpoint, and feature-specific checks (TLS, caching, WebSocket/gRPC).
9. **Keep structure consistent across environments without hardcoding secrets:** backend addresses, listeners, certificates, and cache paths may vary; inject environment values cleanly.
10. **Do not split files just for the sake of splitting:** a virtual host with three simple locations is often clearer in one file; create snippets only when reuse or isolating blast radius adds value.

As an Nginx deployment grows, clean `include` organization improves code review: editing an upstream clearly affects locations referencing that upstream name; editing a proxy snippet affects **every location including it**. Reviewers need visibility into that propagation scope before reloading.

## 10. Practice Exercises and Self-Check Questions

**Exercise 1 — Classify by file:** Given `upstream`, `map`, `server`, `proxy_set_header`, `limit_req_zone`, `proxy_cache`, and `worker_processes`, specify where each belongs in the Section 2 tree and its required context. Explain why putting `upstream` in a snippet included inside `location` will fail.

**Exercise 2 — Share proxy headers:** A system has `/api/` and `/ws/` targeting the same backend but needing different `proxy_read_timeout` values. Design a snippet holding only common directives and set timeouts per location. Verify with `nginx -t` that no duplicate error occurs.

**Exercise 3 — Diagnose missing headers:** A configuration places `proxy_set_header X-Request-ID $request_id;` in `http`, then adds `proxy_set_header Host $host;` inside `location`. Predict which header may no longer be inherited, fix it using a snippet, and verify the backend receives the right headers.

**Exercise 4 — Enable/disable a site:** Create `sites-available/api.example.test.conf`, enable it with a symlink in `sites-enabled`, check `nginx -T`, and reload. Then remove the link, check/reload again. Explain why creating or deleting files in `sites-available` alone may not affect the loaded configuration.

**Exercise 5 — Evaluate globs:** Compare `include /etc/nginx/sites-enabled/*;` with `include /etc/nginx/sites-enabled/*.conf;` when the directory holds `site.conf`, `site.conf.bak`, and `site.conf~`. What errors or conflicts might arise?

**Exercise 6 — Trace requests:** Using the Section 3 configuration, trace `GET /healthz`, `GET /assets/logo.svg`, `GET /api/orders`, `GET /public-api/catalog`, and a WebSocket request to `/ws/chat`. Identify which files define the listener, upstream, cache zone, headers, and timeouts.

**Exercise 7 — Add gRPC:** Design a dedicated TLS virtual host for gRPC clients, specifying where `http2`, `ssl_certificate`, `grpc_pass`, and TLS snippets belong. Explain why including `proxy-common.conf` with `proxy_set_header` does not automatically turn a location into a gRPC proxy.

**Exercise 8 — Troubleshoot after reload:** `nginx -t` reports all config files valid, yet API requests return 502. Describe three next diagnostic steps and explain why **`include` is not necessarily the cause**.

When finishing practice, save your file layout diagram, `include` points, `nginx -t` output, tested requests, and corresponding logs. That record clarifies which virtual host, upstream, cache, or access rule a given change impacts.
