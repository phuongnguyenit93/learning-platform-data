# Nested Locations and Configuration Scope

An Nginx virtual host can contain multiple `location` blocks, and some `location` blocks can contain other `location` blocks. This organization is helpful when several paths share configuration, yet it easily leads to mistakes: placing `deny all` in a branch and assuming every sub-request is blocked; declaring `proxy_set_header` in a parent location and not seeing that header at the backend; or adding a regex location that sends requests to an unexpected branch.

In the **NETWORK_PROXY_NGINX** module, this lesson clarifies **how nested locations are matched** and **the effective scope of directives by context**. This knowledge applies when Nginx serves static files, acts as a reverse proxy to upstreams, or implements caching, WebSocket/gRPC, rate limiting, authentication, and logging.

Learning objectives:

- Distinguish the `http → server → location → location` structure from the algorithm Nginx uses to select a location per URI.
- Know when exact/prefix/regex locations can be nested and why the URI in a child location is still the **full path**.
- Interpret the effect of `=`, `^~`, `~`, `~*`, and regex locations across different levels.
- Distinguish **configuration value inheritance**, **content handler execution**, and **re-selecting a location after an internal redirect**.
- Design unambiguous configurations and verify request paths, especially for APIs, private areas, and backends.

## 1. Distinguishing the Configuration Tree from the URI Path Tree

### 1.1. Nginx Contexts

A typical HTTP configuration has these levels:

~~~nginx
http {
    # Shared configuration across HTTP virtual hosts.

    server {
        listen 8080;
        server_name app.example.test;

        location /docs/ {
            # Configuration for requests selected into /docs/.

            location /docs/examples/ {
                # Child location configuration.
            }
        }

        location /api/ {
            # Another location at the same level as /docs/.
        }
    }
}
~~~

Configuration files can be split via `include`, yet included content still obeys the same context rules. A `location` nested inside `location /docs/` does **not** become a new virtual host. It still belongs to the current `server` and is evaluated by Nginx during URI handler resolution.

~~~mermaid
flowchart TD
    A["http"] --> B["server app.example.test:8080"]
    B --> C["location /docs/"]
    C --> D["location /docs/examples/"]
    B --> E["location /api/"]
    B --> F["location = /health"]
    D --> G["Root, headers, access ..."]
    E --> H["Proxy, limits ..."]
~~~

The tree above shows **where directives are declared**. The request's execution path depends on the location selection mechanism; Nginx does not simply execute every parent node's directives sequentially before descending into a child node.

### 1.2. Child Locations Use the Full URI

Inside a parent prefix location `/docs/`, write:

~~~nginx
location /docs/ {
    location /docs/examples/ {
        # ...
    }
}
~~~

Nginx matches `/docs/examples/` against the **full URI** such as `/docs/examples/demo.html`. This syntax does not automatically concatenate `/docs/` with a segment `examples/`.

A common mistake:

~~~nginx
location /docs/ {
    location /examples/ {
        # Invalid scope: child prefix does not lie within /docs/.
    }
}
~~~

A child prefix location must fall within the parent prefix scope; the second declaration can be rejected by Nginx during config testing with an error like `location "/examples/" is outside location "/docs/"`. Different nested location types have distinct syntax constraints, so practice first with a parent prefix location and explicit child branches.

### 1.3. Matched URI Excludes the Query String

Example:

~~~http
GET /docs/examples/intro.html?lang=vi HTTP/1.1
Host: app.example.test
~~~

`location` is determined from the normalized path portion (here `/docs/examples/intro.html`), **not** from `?lang=vi`. URI normalization includes decoding valid percent-encoded sequences, resolving `.`/`..` segments, and merging consecutive `/` slashes when `merge_slashes on` (the default). Hence, do not infer location selection purely from an unnormalized raw URI string.

Some useful variables:

| Variable | Role |
|---|---|
| `$request_uri` | Original URI from the client, normally including the query string |
| `$uri` | Current normalized URI; may change on rewrite/internal redirect |
| `$args` | Current query string |
| `$request_method` | HTTP method; standard `location` blocks do not branch by GET/POST alone |
| `$host` | Host Nginx determines for the request, not proof that the client owns the domain |

A changing URI can cause Nginx to **select a location again**; the configuration tree remains static, but the request's handling branch can change.

## 2. Location Syntax and Meaning of Each Type

Common forms:

~~~nginx
location = /health     { return 200 "ok"; }  # Exact
location ^~ /assets/   { root /srv/www; }     # Priority prefix before appropriate same-level regexes
location /docs/        { root /srv/www; }     # Regular prefix
location ~ \.php$      { return 403; }        # Case-sensitive regex
location ~* \.(png|jpg)$ { expires 1h; }      # Case-insensitive regex
location @fallback     { return 404; }        # Named location for internal flow
~~~

| Symbol | Match Style | Characteristics |
|---|---|---|
| `=` | Exact | Matches current URI exactly; a match can terminate location search immediately |
| No modifier | Prefix | Matches start of URI; Nginx records the longest matching prefix |
| `^~` | Prefix with special regex priority | Can prevent regex checks at the corresponding search level; with nested locations, all levels must be understood |
| `~` | Case-sensitive regex | Uses regular expressions, selected in regex evaluation order |
| `~*` | Case-insensitive regex | Suitable for checking extensions like `.jpg`, `.CSS` |
| `@name` | Named location | Internal target used with `try_files`, `error_page`, or supported control-transfer mechanisms; clients cannot access it directly by name |

Exact locations and named locations are not general-purpose containers for nesting multiple other locations. For multi-level configs, use a **prefix location** as the parent and declare child locations within its scope. Nested regex locations follow more complex selection rules; do not construct multi-level regexes for security controls merely assuming "deepest nested wins."

### 2.1. Prefix Matching Is String Matching, Not Path-Segment Matching

Example:

~~~nginx
location /api {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Prefix `/api` also matches `/apiv2` and `/apiary`. If you only want API paths of the form `/api/…`, use:

~~~nginx
location = /api {
    return 308 /api/;
}

location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Redirecting `/api` to `/api/` here is an intentional choice; non-GET API endpoints must consider redirect behavior and client support. `^~` helps prioritize prefix `/api/` ahead of sibling regexes that might accidentally catch URIs like `/api/app.js`.

## 3. How Nginx Finds a Location When Nested

### 3.1. Locations at the Same Level

In the non-nested case, the general process is:

1. If `location = ...` matches exactly, use it.
2. Find the **longest prefix** matching the URI.
3. If the selected prefix has `^~`, skip competing regexes at the corresponding level.
4. Otherwise, test `~`/`~*` regexes in declaration order; the first matching regex can be selected.
5. If no regex matches, use the longest prefix.

Example:

~~~nginx
location = /health {
    return 200 "health";
}

location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.js$ {
    root /srv/www;
}

location / {
    root /srv/www;
}
~~~

URI `/api/app.js` selects `^~ /api/` and is proxied, while `/js/app.js` can select the `\.js$` regex. Regex order becomes important when multiple regexes match the URI. A query string such as `?version=1` does not change the location.

### 3.2. When Nested, Selection Proceeds Across Levels

With nested locations, Nginx performs extra search steps down the prefix tree, evaluates regexes at the appropriate level, and may backtrack to outer levels. Avoid two overly simplistic conclusions:

- **"Locations written first always win"**: false for exact/prefix and many regex cases.
- **"The deepest location always wins"**: false when a regex at another level is allowed to participate and matches later.

You can picture the process as **descending into the best-matching prefixes**, checking exact/regex within the valid scope, and potentially returning upward to evaluate outer-level regexes unless excluded by corresponding priority conditions. Child regexes of the **longest prefix branch** are evaluated first according to the search structure; not every regex nested inside a shorter prefix is tested equally.

A special nuance to remember: `^~` on a **deeply nested** prefix does not automatically guarantee disabling **every regex at an outer parent level**. When an outer location has competing regexes and the prefix selected at the outer level does not use `^~`, an outer regex may still take precedence in certain nested layouts. If your goal is to protect an entire URI branch, a **flat sibling location** structure is usually safer.

### 3.3. Example with Inner Regex and Outer Regex

Consider a test configuration:

~~~nginx
server {
    listen 8080;
    server_name example.test;

    location /docs/ {
        # Prefix to group requests belonging to /docs/.
        location ~* \.txt$ {
            return 200 "nested txt\n";
        }
    }

    location ~* \.txt$ {
        return 200 "outer txt\n";
    }

    location / {
        return 200 "fallback\n";
    }
}
~~~

With URI `/docs/readme.txt`, prefix branch `/docs/` is chosen to search further; the `\.txt$` regex inside this matching branch can be selected before the outer regex. With `/elsewhere/readme.txt`, branch `/docs/` does not match, so the outer regex can handle it.

| URI | Expected Branch/Handler | Reason |
|---|---|---|
| `/docs/readme.txt` | Regex `\.txt$` nested in `/docs/` | URI matches prefix, then regex in that branch |
| `/elsewhere/readme.txt` | Outer `\.txt$` regex | Outside the `/docs/` branch |
| `/docs/readme.json` | Prefix `/docs/` | Does not match `\.txt$` regex; if no file/handler, result is usually 404 |
| `/anything` | Prefix `/` | Fallback returns 200 in this example |

This example observes **location selection priority**; in real systems, do not arbitrarily return 200 for nonexistent URIs. File/proxy handling must match the content being served.

### 3.4. Nested `^~` Pitfall

A configuration might look like this:

~~~nginx
server {
    listen 8080;

    location /files/ {
        location ^~ /files/private/ {
            return 403;
        }
    }

    location ~ \.txt$ {
        return 200 "regex outer\n";
    }
}
~~~

A reader easily assumes all `/files/private/*.txt` requests are definitely blocked because the child prefix has `^~`. However, in some nested location layouts, an outer regex can be evaluated during the backtracking stage and win the request if the prefix at the outer level lacks `^~`. **Do not use this structure as a security boundary** without verifying location selection logic on the exact version and config running.

To block the entire `/files/private/` tree, write it explicitly at the same level:

~~~nginx
server {
    listen 8080;

    location ^~ /files/private/ {
        return 403;
    }

    location /files/ {
        root /srv/www;
    }

    location ~ \.txt$ {
        root /srv/www;
    }
}
~~~

With this flat layout, `/files/private/a.txt` has longest prefix `^~ /files/private/`, blocking the server-level `\.txt$` regex. You still must account for **internal redirects** and other locations if URI redirection rules exist, yet the direct outcome is far more predictable.

**Best practice:** use nested locations to group clearly related behaviors; for sensitive areas, branch at the server level with explicit exact/`^~` prefixes and test all file extensions like `.js`, `.txt`, `.php`, as well as paths with and without a trailing `/`.

## 4. Directive Scope Once a Location Is Selected

### 4.1. Inheritance Does Not Mean "Run Every Parent Directive Sequentially"

Nginx constructs the effective configuration from `http`, `server`, and `location` contexts according to **each module's merge rules**. When a request selects a child location:

- Parent-level directives can provide **default values** to the child level if the child declares none of its own.
- A directive declared at the child level can **replace** a value of the same kind or alter inheritance for an entire **group of directives**, depending on the module.
- Some directives are permitted only at the `http` level, such as `upstream`, `map`, `log_format`, `limit_req_zone`, and `proxy_cache_path`.
- Directives that **execute directly in a phase** such as `rewrite`/`return`, or select a **content handler** such as `proxy_pass`, behave differently from configuration values merely read later.

Do not interpret nested locations as a middleware chain that always executes in "parent → child" order. Nginx selects the effective configuration for the request and runs phases/handlers within the active scope.

### 4.2. Table of Important Directive Groups

| Group | Typical Directives | Context / Scope to Note |
|---|---|---|
| File path | `root`, `alias` | `root` can be inherited and overridden; `alias` maps URIs per specific location, requiring extra caution in nested/regex locations |
| Default file | `index`, `autoindex` | Belongs to static serving config; internal redirects from `index` can cause location re-selection |
| Response headers | `add_header` | Inheritance depends on module/version; in common configs, declaring it in a child can stop parent headers from appearing automatically |
| Backend headers | `proxy_set_header` | In standard Nginx, parent header groups are inherited only if the current level has **no** `proxy_set_header` directives |
| Proxy timeout/buffering | `proxy_read_timeout`, `proxy_buffering` | Can be configured at a higher level and intentionally overridden in a location; avoid duplicates in the same context after `include` |
| Proxy handler | `proxy_pass`, `grpc_pass` | Defines how the handled location generates content/forwards requests; declare explicitly in the target location |
| Access/authentication | `allow`, `deny`, `auth_basic`, `auth_request` | Each module has its own inheritance/evaluation rules; ensure the location actually selected enforces the policy |
| Rate limiting | `limit_req`, `limit_conn` | Group-based inheritance; place in the exact scope, do not assume adding a child directive stacks on all parent limits |
| Logging | `access_log`, `error_log` | Has inheritance/override scope; requests going through internal redirects may be logged under the final location |
| Caching | `proxy_cache`, `proxy_cache_valid` | Effective only when the request uses the proxy handler and meets conditions; policy and key must fit each endpoint |
| Path transfer | `rewrite`, `try_files`, `error_page` | Can alter the URI or trigger an internal redirect, making the next effective location differ from the initial one |

The table above is a design guide. To know with certainty whether a directive is allowed in a nested location and how it inherits, check that directive's behavior in the Nginx version you are running. Putting a file **inside** a parent location does not guarantee every directive inside it is valid.

### 4.3. Server-Level `root` and Child Locations

Suppose:

~~~nginx
server {
    listen 8080;
    root /srv/site;

    location /docs/ {
        # Uses inherited root /srv/site.

        location /docs/examples/ {
            # No root declared: also uses /srv/site.
            add_header X-Section "examples" always;
        }
    }
}
~~~

If `/docs/examples/a.html` is served by the static file handler in the child location, the expected path is `/srv/site/docs/examples/a.html`. Nginx does not automatically strip the `/docs/examples/` prefix just because the location is nested. The child location can declare a different `root`, in which case the path is recomputed from the **full URI** with the new root.

### 4.4. `proxy_set_header` Inheritance Pitfall

Example:

~~~nginx
http {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

The author expects the backend to receive `Host`, `X-Request-ID`, and `X-Forwarded-Proto`. In Nginx, however, `proxy_set_header` directives from an outer level **are inherited only if the current level declares no `proxy_set_header` directives at all**. Because the location declared `Host`, the two `http`-level headers may not be sent as intended.

Write the full header set explicitly in a snippet included inside **every proxy location**:

~~~nginx
# snippets/proxy-headers.conf
proxy_set_header Host              $host;
proxy_set_header X-Request-ID      $request_id;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
~~~

~~~nginx
location /api/ {
    include /etc/nginx/snippets/proxy-headers.conf;
    proxy_pass http://127.0.0.1:9000;
}
~~~

This organization also works cleanly across multiple virtual hosts. Do not include a snippet containing `proxy_pass` inside a location and then define another `proxy_pass` at that same level.

### 4.5. Response Headers, Access, and Rate Limits

The same mental trap occurs with `add_header`. In common Nginx configurations, if a child level defines its own `add_header`, headers declared at parent levels may not be inherited. Newer Nginx versions offer options controlling header inheritance; verify your exact version rather than guessing. When adding `X-Debug` in a child location, verify that security headers (such as HSTS on HTTPS) still appear in actual responses.

With `auth_basic`, values can be inherited from higher levels and changed or set to `off` in a child. IP permissions `allow`/`deny` and access modules follow their own rules and cannot be inferred from `auth_basic`. Limiting zones like `limit_req_zone` must be declared in `http`, whereas `limit_req` belongs in the location or permitted level that actually governs the requests.

When declaring `limit_req` at a child level, do not assume it adds on top of every parent `limit_req`. Nginx's `limit_req` inheritance typically pulls from parent levels only if **no `limit_req` is present at the current level**. For critical resources, describe the final policy per location and run controlled load tests to confirm.

## 5. `root`, `alias`, and File Paths in Nested Locations

### 5.1. `root` Appends the Full URI

Example:

~~~nginx
server {
    listen 8080;
    root /srv/www;

    location /static/ {
        location /static/images/ {
            try_files $uri =404;
        }
    }
}
~~~

The request `/static/images/logo.png` is served from `/srv/www/static/images/logo.png` if the file exists and read permissions for the worker are appropriate.

In this example, `try_files $uri =404;` tests the file under the inherited root and returns 404 if absent. If users should have access to a file yet still get 404, check URI normalization, the actual path, the effective root, and location selection order.

### 5.2. `alias` Replaces the Location URI Part

To serve `/downloads/manual.pdf` from `/srv/files/manual.pdf`, you can place a flat location:

~~~nginx
location /downloads/ {
    alias /srv/files/;
    try_files $uri =404;
}
~~~

In this prefix location, `/downloads/` is replaced by `/srv/files/`. This mapping differs from `root`. Trailing `/` characters on the prefix and `alias` should be designed consistently to avoid misconcatenated paths.

When combining `alias` with nested locations or regexes, path computation becomes harder to read; regex locations using `alias` typically require appropriate captures. For critical paths or partitions with specialized handling, prefer clear flat locations and verify real paths rather than nesting `alias` just to save a few lines.

### 5.3. Protecting Sensitive Files Means More Than Blocking One Extension

Consider a global regex:

~~~nginx
location ~* \.(bak|old|log)$ {
    return 403;
}
~~~

It does not automatically protect all sensitive paths if `^~` prefixes are selected before the regex, or if rewrites/internal redirects occur. If `/srv/www/private` holds non-public files, a better solution is **not placing secret resources under the web root**. If URI branching is unavoidable, place an explicit blocking location at the server level alongside other rules, and then test every possible path to that content.

## 6. Internal Redirects and Location Re-Selection

Nested locations are especially prone to confusion when the URI changes during processing.

### 6.1. `rewrite ... last` and `break`

~~~nginx
server {
    listen 8080;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /api/$1 last;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

A client sends `GET /legacy/orders?page=2`. Nginx selects `/legacy/`, rewrites the URI to `/api/orders`, and thanks to `last`, **searches for a new location**. The request then enters `/api/`. The query string `page=2` is usually preserved if the rewrite rule does not replace or drop it.

- `last` finishes the current rewrite rule set and triggers a new location search.
- `break` stops the current rewrite rule set yet **continues processing in the current location**, without starting a new location search on its own.
- `return 301/302/307/308` sends an HTTP redirect to the client; the browser sends a new request rather than performing an internal redirect.

If using rewrite in a parent location while requests end up processed in a child location, inspect the rewrite phase and config inheritance; do not assume a parent rewrite always runs before every child handler.

### 6.2. `try_files` Can Move a Request Outside the Branch

Example:

~~~nginx
server {
    listen 8080;
    root /srv/site;

    location /portal/ {
        try_files $uri $uri/ /index.html;
    }

    location = /index.html {
        add_header X-Fallback "index" always;
    }
}
~~~

If the tested file under `/portal/` does not exist, the final argument `/index.html` generates an **internal redirect** to another URI and Nginx selects a location again. The request can move from `/portal/` to the exact `/index.html` location outside the previous branch.

This has three consequences:

1. Directives in the final location may differ from the initial location; inspect actual headers, cache, and access policies.
2. A private area falling back to a public URI must be designed so sensitive content cannot be reached via a **direct path** or another route.
3. `$uri` may change while `$request_uri` still reflects the client's original URI; logs should record both when analyzing rewrites.

`error_page` and `index` can also trigger internal redirects. `try_files ... @named` can transfer to a named location instead of a URI path, making the effective configuration differ from the nested prefix under consideration.

### 6.3. A Named Location Is Not a URL-Based Child Location

Example:

~~~nginx
location /api/ {
    try_files $uri @api_backend;
}

location @api_backend {
    proxy_pass http://127.0.0.1:9000;
}
~~~

`@api_backend` is an **internal target** that `try_files` transfers to when the resource is not found. A direct client request to URL `/@api_backend` is not automatically routed into the named location. Named locations are declared inside `server`, not underneath a prefix location like a URI subdirectory.

For pure-proxy APIs, `try_files` is usually unnecessary before `proxy_pass`; the example above only illustrates control transfer and how named locations relate to location structure.

## 7. Safe Branching for Static Content, APIs, and Admin Areas

A maintainable layout keeps **distinct security and content boundaries** in flat locations, and uses nested locations for static sub-branches with a clear shared purpose.

### 7.1. Practical Configuration

Suppose the web root has files at `/srv/site` and an API backend listens on `127.0.0.1:9000`. The port 8080 examples avoid needing privileged port 80 access. This is a standalone illustrative `nginx.conf`; if placed inside an existing `http`, do not nest another `http` block.

~~~nginx
events {
    worker_connections 1024;
}

http {
    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;
    limit_req_status 429;

    upstream api_backend {
        server 127.0.0.1:9000;
    }

    log_format route_debug
        '"$request" status=$status uri="$uri" '
        'initial="$request_uri" upstream="$upstream_addr" '
        'time=$request_time';

    server {
        listen 8080;
        server_name app.example.test;

        root /srv/site;
        access_log /var/log/nginx/route-debug.log route_debug;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        # Protect sensitive area with an explicit prefix at the server level.
        location ^~ /docs/private/ {
            return 403;
        }

        # Static branch grouped to inherit server-level root.
        location /docs/ {
            location = /docs/ping {
                default_type text/plain;
                return 200 "docs ready\n";
            }

            location /docs/examples/ {
                add_header X-Section "examples" always;
                try_files $uri $uri/ =404;
            }
        }

        # API reverse proxy in a separate location.
        location ^~ /api/ {
            limit_req zone=api_rate burst=20 nodelay;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
            proxy_pass http://api_backend;
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

In the example, the two child locations of `/docs/` show per-group settings for documentation; the security branch `/docs/private/` is extracted into a **server-level `^~` prefix**. This avoids relying on competition between outer regexes and a deeply nested `^~`.

Expected results table:

| Request | Handling Location | Result |
|---|---|---|
| `GET /health` | `= /health` | Direct HTTP 200 |
| `GET /docs/ping` | Exact child of `/docs/` | HTTP 200 with `docs ready` |
| `GET /docs/examples/guide.html` | Prefix child of `/docs/` | Looks up `/srv/site/docs/examples/guide.html` |
| `GET /docs/private/key.txt` | `^~ /docs/private/` at server level | HTTP 403 before serving file |
| `GET /api/orders?page=2` | `^~ /api/` | Rate-limited then proxied to `api_backend` |
| `GET /unknown` | Prefix `/` | Looks up file or returns 404 |

If `GET /docs/examples/guide.html` gets 404, verify the file exists, its path, and read permissions. If `/api/orders` returns 502, check the backend and proxy logs; that does not indicate a nested location selection error.

### 7.2. Using include to Keep Shared Policies Clear

A snippet containing proxy headers can be inserted into each API location:

~~~nginx
# /etc/nginx/snippets/proxy-headers.conf
proxy_set_header Host $host;
proxy_set_header X-Request-ID $request_id;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

~~~nginx
location ^~ /api/ {
    include /etc/nginx/snippets/proxy-headers.conf;
    proxy_pass http://api_backend;
}
~~~

In this example, the snippet applies strictly in the **context where include is inserted**. Putting a snippet containing `location /api/...` inside a child location creates a new nested location, which is not equivalent to placing that block at the server level. Before extracting a block into a snippet, determine whether it holds **in-location directives** or **new location declarations**.

## 8. Applying to Caching, WebSocket, gRPC, and Access Control

### 8.1. Caching by API Path

When an API has public and personalized branches, separating them in **flat locations** is usually best:

~~~nginx
# The following directives sit inside a server { ... } with upstream/cache zones already defined.

location ^~ /api/public/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 30s;
    proxy_pass http://api_backend;
}

location ^~ /api/private/ {
    proxy_cache off;
    proxy_pass http://api_backend;
}
~~~

The `public_cache` zone must be declared via `proxy_cache_path` in `http`. Cache keys, cookies, backend headers, and storage conditions must be designed carefully; naming an endpoint `public` does not guarantee responses contain no private data.

If `proxy_cache` is defined on a parent location hoping child locations will automatically adjust policies correctly, risks arise from **inheritance rules** and **which location actually gets selected**. Endpoints with different authorization models are easier to audit when placed as siblings.

### 8.2. WebSocket Requires Dedicated Timeouts and Headers

WebSocket typically starts with an HTTP/1.1 Upgrade. The proxy handler needs appropriate headers:

~~~nginx
# Placed in http { ... }:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      '';
}
~~~

~~~nginx
# Placed in server { ... }:
location ^~ /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;

    proxy_read_timeout 1h;
    proxy_pass http://api_backend;
}
~~~

With a dedicated location, WebSocket timeouts do not accidentally affect ordinary API requests. If WebSocket is a child location under an API prefix, verify that no outer regex captures the URL and that required `proxy_set_header` directives are not lost due to inheritance.

### 8.3. gRPC Remains a Distinct Content Handler

With gRPC, requests normally travel over HTTP/2; Nginx needs a location using `grpc_pass`:

~~~nginx
# Example location snippet inside a configured TLS/HTTP2 server:
location ^~ /grpc/ {
    grpc_set_header X-Request-ID $request_id;
    grpc_pass grpc://127.0.0.1:50051;
}
~~~

You cannot merely put `grpc_pass` inside a child location and assume every parent-prefix URI becomes gRPC. Compatibility of gRPC service/method paths, TLS/HTTP2, and upstream must be checked independently. `proxy_set_header` used for HTTP reverse proxying does not substitute for `grpc_set_header` in the gRPC module.

### 8.4. Authentication Must Not Rely on an Easily Bypassed Location

For admin areas, enforce authentication on the location where sensitive URIs are **guaranteed to be handled**:

~~~nginx
location ^~ /admin/ {
    auth_basic "Admin";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

    proxy_set_header Host $host;
    proxy_pass http://api_backend;
}
~~~

Test URIs such as `/admin/`, `/admin/config.json`, and any routes rewritten to corresponding content. If the application also exposes `/api/admin/...`, apply policies to that route too; `/admin/` does not implicitly protect other paths. Nginx authentication and backend authentication/authorization are two mechanisms with distinct scopes.

## 9. Common Mistakes When Using Nested Locations

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `location "... " is outside location "... "` | Child prefix does not fall inside parent prefix | Compare the **full URI** of both locations |
| `location ... cannot be inside ...` | Nesting a location inside an unsupported parent type, such as exact/named in an invalid context | Move location to server level or restructure |
| A `.txt`/`.js` URL hits an unexpected handler | Regex at another level competes with nested prefix | Draw the location tree, check `^~` at each level, test concrete URIs |
| `/api2` mistakenly enters `/api` location | Prefix matches by string | Use `/api/` and exact `/api` if needed |
| File exists yet Nginx returns 404 | Effective `root`/`alias` differs from assumed; URI changed after rewrite | Check `$uri`, `$request_uri`, `try_files`, and real path |
| Accessing private area still yields 200 | Protective location not selected, policy overridden, or another route accesses same resource | Test URIs with various extensions, regexes, redirects, and alternative routes |
| Proxy header disappears in child location | `proxy_set_header` group did not inherit as expected | Inspect merged config and headers actually received by backend |
| Security `add_header` missing in one branch's response | Header inheritance differs across levels | Run `curl -I`/`curl -i` across multiple URIs and statuses |
| Inconsistent 401/403 across URLs in the same area | `auth_basic`/`allow`/`deny` have different effective scopes | Identify the location after all rewrites/internal redirects |
| Only rewritten URLs fail | `last` or `try_files` transferred to another location | Log `$request_uri` together with `$uri`; check rewrite logs if needed |
| 429 does not appear in child location | `limit_req` placed at wrong level or replaced by child config | Check zone, rate, and location actually selected |
| Backend receives wrong path | `proxy_pass` with/without URI and path rewrites | Log URI at backend, compare with Nginx log variables |

**Note:** `nginx -t` catches syntax/context errors and many duplicate configs, yet cannot prove every request enters the intended location. Regex precedence and inheritance bugs often surface only when testing real URLs.

## 10. Diagnosing Which Location Is Actually Selected

### 10.1. Check Syntax and Merged Configuration

On environments running Nginx in the standard way:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -T` prints configuration contents and included files, letting you see every location in a server. Output may contain sensitive inline configuration data; share only reviewed output. If using systemd and modifying config files, reload properly after `nginx -t` succeeds:

~~~bash
sudo systemctl reload nginx
~~~

A successful reload does not replace functional testing. The backend might not be running, static paths might not exist, or Nginx might select a regex the author did not expect.

### 10.2. Log Original URI, Current URI, and Upstream

Configure log format in `http`:

~~~nginx
log_format loc_debug
    'host=$host request="$request" original="$request_uri" '
    'uri="$uri" status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status"';
~~~

Apply logging in the virtual host:

~~~nginx
access_log /var/log/nginx/location-debug.log loc_debug;
~~~

Observations:

- `$request_uri` differs from `$uri`: a URI change may have occurred, though you must inspect the config to identify the rewrite/internal redirect type.
- `$upstream_addr` appears: the request contacted an upstream; look where the corresponding `proxy_pass` or `grpc_pass` is defined.
- `$upstream_addr` is `-`: the request may have been handled locally by Nginx, though other handlers and cache hits can also produce this; do not assume an error from `-` alone.
- `$status` shows the final status, yet 404 could come from Nginx or the backend. Compare `$upstream_status`.

These variables do not directly print the **selected location name**. When exact tracing is needed, add a **test-environment-only** header to each location or use debug-level error logs if your Nginx build supports them. Test headers also obey `add_header` and inheritance rules, so place and interpret them deliberately.

Example in a hands-on location:

~~~nginx
location ^~ /api/ {
    add_header X-Debug-Route "api-prefix" always;
    proxy_pass http://api_backend;
}
~~~

Avoid exposing internal routing maps through debug headers in production unless necessary.

### 10.3. Request Path Test Matrix

Run requests with the right Host, assuming the sample server from section 7 is loaded:

~~~bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/docs/ping

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/docs/private/key.txt

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/docs/examples/guide.html

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/api/orders?page=2
~~~

For the private branch, also test `/docs/private/key.txt`, `/docs/private/a.js`, and an extensionless name. What needs proving is that **every URI inside the protected scope** returns a blocked result, even when additional regexes are added to the config later.

If Nginx sits behind a load balancer or CDN, ensure the upstream proxy preserves Host/URI properly; clients may be hitting a different virtual host before location matching ever occurs.

## 11. Practice Exercises

1. **Full URI:** In `location /store/ { location /products/ { ... } }`, why might Nginx report an error? Rewrite the child location for URI `/store/products/1`.
2. **Prefix and regex order:** Given `location /api/`, `location ~* \.js$`, and `location ^~ /api/`. Explain the difference for request `/api/app.js`.
3. **Nested regex:** Write a server with regex `\.txt$` inside `/docs/` and a regex `\.txt$` at the server level; predict and test `/docs/a.txt`, `/elsewhere/a.txt`.
4. **The `^~` pitfall:** Why might a `location ^~ /files/private/` nested under `location /files/` not suffice to prove all outer regexes are skipped? Redesign it as a server-level protective location.
5. **Root inheritance:** If `root /srv/site` is at server level and `location /docs/` and `location /docs/examples/` declare no new root, which file does Nginx look up for request `/docs/examples/a.html`?
6. **Header inheritance:** `http` has two `proxy_set_header` directives; a child location adds `proxy_set_header Host $host;`. Which headers can disappear? Write a snippet to avoid group inheritance dependency.
7. **Internal redirect:** `/portal/` has `try_files $uri /index.html`. Why can a request starting at `/portal/` end up in `location = /index.html`? What must be checked regarding access policies?
8. **Backend URI:** Given `location /api/` and the two configs `proxy_pass http://backend;` vs. `proxy_pass http://backend/;`, predict the path the backend receives for `/api/orders?page=2` in the standard non-rewritten prefix location case.
9. **Authorization:** Design locations for `/admin/`, `/api/admin/`, and sensitive static resources so no one mistakes a parent location for protecting all routes.
10. **Debugging:** A request `/docs/examples/app.js` unexpectedly lacks the `X-Section` header. List the steps to find the actual location, check competing regexes, `add_header` inheritance, and internal redirects.
11. **Module extensions:** Place separate locations for an API with `limit_req`, public data caching, WebSocket, and gRPC. State where `limit_req_zone`, `proxy_cache_path`, `map`, and upstream blocks must be placed for a valid config.

When practicing, record for each URI: **selected server**, **expected location**, **actual location**, **accessed file/backend**, **status**, and **log indicators**. This data helps separate location selection bugs from file content issues, timeouts, or upstream connectivity errors.
