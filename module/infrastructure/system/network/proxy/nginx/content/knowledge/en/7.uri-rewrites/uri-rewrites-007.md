# Using `map` to Map Values and Reduce Scattered Conditionals in Nginx

## 1. Problem: many small conditions make configuration hard to maintain

In the **NETWORK_PROXY_NGINX** module, Nginx acts as a web server and reverse proxy handling virtual hosts, locations, upstreams and load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend error diagnostics. These scenarios often require deriving **a new value from an existing value**: classifying an HTTP method, picking a site label by hostname, setting the `Connection` header for WebSocket upgrades, or deciding whether to bypass cache when a request carries user credentials.

If the same condition is duplicated across many server/location blocks, configurations easily drift during maintenance. The **map** directive centralizes the mapping in one place, allowing the resulting variable to be used in directives and contexts that support Nginx variables.

Instead of repeating "if method is POST/PUT/PATCH/DELETE then mark as write" across multiple locations, we define:

~~~nginx
http {
    map $request_method $method_class {
        default other;
        GET     read;
        HEAD    read;
        POST    write;
        PUT     write;
        PATCH   write;
        DELETE  write;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_set_header X-Method-Class $method_class;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

The **$request_method** variable is built into Nginx. The **$method_class** variable is created by `map`: GET or HEAD becomes **read**, POST/PUT/PATCH/DELETE becomes **write**, and other methods become **other**. The backend receives the classification header without cluttering the location block with a chain of per-method conditionals.

**`map` produces a value; it does not perform an action by itself.** It does not transfer requests to another location, block access, redirect, or proxy to a backend. Those actions are performed by the directives that consume the resulting variable.

### Learning objectives

After this lesson, you can:

- Write correct **map** syntax and place it in the **http** context.
- Understand input variables, output variables, **default**, exact string matches, hostname masks, and regexes.
- Predict precedence rules when multiple branches match.
- Use `map` with WebSockets, proxy headers, logging, redirects, and cache control.
- Distinguish `map` from **rewrite**, **set**, **if**, and process environment variables.
- Design clear configurations and verify them with **nginx -t**, **nginx -T**, **curl**, and logs.

## 2. Syntax and context of `map`

Basic form:

~~~nginx
http {
    map <input_value> <output_variable> {
        default <default_value>;
        <pattern_1> <value_1>;
        <pattern_2> <value_2>;
    }
}
~~~

Curly braces create the mapping block; each mapping line ends with a semicolon. In real configurations, the input name is typically an Nginx variable like **$host**, **$http_upgrade**, **$request_method**, or **$uri**. The output variable is a new variable name, such as **$connection_upgrade**, **$method_class**, or **$route_label**.

A complete, standalone example in the HTTP section:

~~~nginx
http {
    map $host $site_group {
        default           "unknown";
        api.example.test  "api";
        docs.example.test "documentation";
    }

    server {
        listen 8080;
        server_name api.example.test docs.example.test;

        location = /health {
            default_type text/plain;
            return 200 "site=$site_group\n";
        }
    }
}
~~~

If the client sends Host **api.example.test**, the response for **/health** contains **site=api**. If Host is **docs.example.test**, the variable yields **documentation**. Values matching no line receive **unknown**.

### 2.1. `map` belongs to the `http` context

Related configuration tree:

~~~mermaid
flowchart TB
    MAIN["main"]
    HTTP["http"]
    MAP["map $host $site_group<br/>defines mapping"]
    UP["upstream app_pool"]
    SERVER["server<br/>virtual host"]
    LOCATION["location /api/<br/>uses $site_group"]
    MAIN --> HTTP
    HTTP --> MAP
    HTTP --> UP
    HTTP --> SERVER
    SERVER --> LOCATION
~~~

**`map` may only be declared directly inside `http`**. Do not put a `map` block inside `server` or `location`:

~~~nginx
http {
    server {
        listen 8080;

        location / {
            # WRONG: map cannot be declared inside location.
            # map $host $site_group { ... }
            return 200 "ok";
        }
    }
}
~~~

Conversely, the **output variable** can be referenced wherever **target directives permit variables**, such as **proxy_set_header**, **add_header**, **log_format**, or appropriate **if** conditions. Having declared a `map` does not mean every Nginx directive supports dynamic variables.

### 2.2. An input value can be a composite expression

`map` can use multiple source values by combining them into a single input string:

~~~nginx
http {
    map "$request_method:$uri" $request_group {
        default                  other;
        "GET:/health"            health_read;
        "POST:/api/orders"       create_order;
    }
}
~~~

With **GET /health**, the input expression evaluates to **GET:/health**, so the result is **health_read**. Combining strings works well for a small number of explicit pairs. If a multi-dimensional state table grows too large, consider routing with server/location blocks or handling business logic in the application instead of encoding every case inside `map`.

**Note:** `map` does not match individual input variables like separate columns. It matches **a single resulting input string** formed from the components of the source expression.

## 3. Matching rules of `map`

`map` does not work purely like a top-to-bottom `if/else` chain. Different pattern types have their own precedence.

### 3.1. Exact values and `default`

~~~nginx
http {
    map $request_method $method_action {
        default other;
        GET     fetch;
        POST    create;
        DELETE  remove;
    }
}
~~~

Results:

| Input **$request_method** | Output **$method_action** |
| --- | --- |
| GET | fetch |
| POST | create |
| DELETE | remove |
| PATCH | other |
| OPTIONS | other |

**default** is the fallback branch for values matching no pattern. If **default** is omitted, the default output is an empty string. Although you can rely on that behavior, explicitly declaring **default** is recommended for operationally significant tables.

For normal string matching, `map` is case-insensitive. For regexes, **~** is case-sensitive and **~\*** is case-insensitive.

### 3.2. Matching hostnames with `hostnames`

When the source is a hostname, `map` supports **hostnames** with domain mask syntax:

~~~nginx
http {
    map $host $site_kind {
        hostnames;

        default            other;
        api.example.test   api;
        .example.test      portal;
        ~*^partner[0-9]+\.example\.test$ partner;
    }
}
~~~

With **hostnames**, the form **.example.test** can represent both **example.test** and its subdomains. The exact pattern **api.example.test** still takes precedence for that host. The regex uses **~\*** for case-insensitive matching when needed.

In that exact example, **partner3.example.test** also matches **.example.test**, so it gets assigned **portal** without ever reaching the **partner** regex. This is a consequence of hostname masks having higher precedence than regexes; to classify partners separately, redesign the patterns or use a separate mapping step.

`map` supports hostname patterns with a leading or trailing **\*** in valid syntax. Do not confuse the **\*** of a hostname mask with a regex. For complex matching such as numeric sequences or arbitrary strings, use a regex and test the match scope thoroughly.

### 3.3. Precedence order when multiple patterns match

Among supported pattern types, the precedence order is:

1. **Exact string match** (case-insensitive).
2. **Longest hostname mask starting with \***, e.g., **\*.example.test**.
3. **Longest hostname mask ending with \***, e.g., **mail.\***.
4. **First matching regex in order of appearance** in the `map`.
5. **default** if no pattern matches.

Thus line order generally does not decide between exact strings and regexes, yet **it does matter among regexes**.

~~~nginx
http {
    map $http_user_agent $client_family {
        default unknown;
        ~*mobile mobile;
        ~*android android;
    }
}
~~~

If User-Agent contains both **Android** and **Mobile**, the **mobile** regex is checked first and the result is **mobile**. To prioritize Android, move **~\*android** above it. Client-supplied User-Agent headers can be spoofed; use this classification for logging or UI hints, not as proof of client identity.

### 3.4. Special pattern names and empty strings

Examples:

~~~nginx
http {
    map $http_upgrade $upgrade_mode {
        default upgrade;
        ""      close;
    }

    map $request_method $method_kind {
        default unknown;
        GET     read;
    }
}
~~~

The **""** pattern represents an empty input string, useful when a header is absent. Special keywords like **default**, **hostnames**, **include**, or **volatile** have configuration meaning; if you want to match them as literal keys, apply backslash escaping per `map` rules.

## 4. When is `map` evaluated?

**A `map`-generated variable is typically evaluated only when actually referenced**, rather than Nginx evaluating every `map` once per request upon arrival. Nginx can cache the evaluated variable result as supported by the variable subsystem.

This keeps configurations with many `map` variables manageable: maps unused by a given request normally incur no corresponding evaluation cost.

~~~nginx
http {
    map $request_method $method_class {
        default other;
        GET     read;
        POST    write;
    }

    server {
        listen 8080;

        location = /health {
            # Does not use $method_class.
            return 200 "ok";
        }

        location /api/ {
            # Variable is requested when building the header.
            proxy_set_header X-Method-Class $method_class;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Nginx variables can change during a request's lifecycle—for instance, **$uri** after a rewrite. If a `map` depends on a variable that can change and must be re-evaluated when the source changes, understand how `map` variable caching behaves.

**volatile** is a `map` parameter that prevents caching of the result variable; use it only when genuinely necessary and once you understand processing phases:

~~~nginx
http {
    map $uri $uri_bucket {
        volatile;
        default       other;
        ~^/api/       api;
        ~^/assets/    assets;
    }
}
~~~

This example only illustrates syntax: do not add `volatile` to every `map`. If the value is only needed once per request, the default behavior is sufficient. Do not treat `volatile` as automatically making `map` track every request mutation across all modules; variable evaluation still depends on when directives read it.

## 5. How does `map` differ from `set`, `rewrite`, and `if`?

| Mechanism | Main purpose | Typical context | Outcome |
| --- | --- | --- | --- |
| **map** | Maps a source string to a new Nginx variable | **http** | A value for other directives to reference |
| **set** | Assigns a value to a variable during rewrite processing | **server**, **location**, valid **if** | Variable is assigned during the corresponding execution phase |
| **rewrite** | Modifies URI by regex; may trigger location re-lookup | **server**, **location**, certain **if** | Current URI changes |
| **if** | Evaluates a condition and executes allowed directives in `if` context | **server**, **location** | Conditional action, subject to directive/module constraints |
| **return** | Returns status, body, or redirect | **server**, **location**, valid **if** | Terminates request with a response |

`map` **does not completely replace `if`**: if you need "when value equals X, redirect," `map` can compute the **redirect target** and an **if containing return** performs the action. The advantage is that mapping logic is written once while the final conditional stays simple and easy to test.

Long `if` blocks repeated across many locations are hard to maintain, especially alongside `rewrite` and context-restricted directives. Still, do not treat every `if` as wrong: **if + return** is a clean, valid pattern when placed appropriately. The key is deciding whether you **need to compute a value** or **alter request control flow**.

When routing requirements grow too complex or involve many business conditions, consider splitting server/location blocks cleanly or handling logic in the backend. `map` is best suited for data lookup tables.

## 6. Example 1: WebSocket without repeating header conditionals

A WebSocket request using HTTP/1.1 upgrade mechanics typically sends **Upgrade: websocket**. When proxying through Nginx, the **Connection** and **Upgrade** headers must be configured properly.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    upstream ws_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name ws.example.test;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;

            proxy_pass http://ws_backend;
        }
    }
}
~~~

Explanation:

- **$http_upgrade** reads the `Upgrade` header from the client's request.
- If the client sends `Upgrade`, **$connection_upgrade** becomes **upgrade**.
- If `Upgrade` is absent, the input is empty and the result is **close**.
- The location simply references **$connection_upgrade** without checking headers via multiple `if` branches.

This is a common pattern, though having the `Upgrade` header alone does not guarantee the backend will establish a WebSocket. The backend must support the handshake, the path must match, and any other proxies in the chain must pass the appropriate headers. For long-lived WebSocket streams, configure timeouts and reconnection handling too.

This `map` does not automatically upgrade gRPC. gRPC primarily runs over HTTP/2 and typically uses **grpc_pass** with proper HTTP/2 configuration; WebSocket and gRPC are distinct protocol scenarios.

## 7. Example 2: Classifying requests to standardize headers and logging

A proxy tier in front of an API may need to tag requests by method so backends and observability tools use consistent labels:

~~~nginx
http {
    map $request_method $method_class {
        default other;
        GET     read;
        HEAD    read;
        POST    write;
        PUT     write;
        PATCH   write;
        DELETE  write;
    }

    log_format gateway
        '$remote_addr "$request" $status '
        'class=$method_class upstream=$upstream_addr '
        'request_time=$request_time';

    upstream api_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name api.example.test;
        access_log /var/log/nginx/api-access.log gateway;

        location /v1/ {
            proxy_set_header Host $host;
            proxy_set_header X-Method-Class $method_class;
            proxy_pass http://api_pool;
        }

        location /v2/ {
            proxy_set_header Host $host;
            proxy_set_header X-Method-Class $method_class;
            proxy_pass http://api_pool;
        }
    }
}
~~~

Across both locations, any change to method classification only requires editing **one map**. The output variable can be used in **multiple directives** such as **log_format** and **proxy_set_header**.

**Note:** `X-Method-Class` is only an observability/helper label for the backend. Never rely solely on a custom label for access control decisions; the backend must enforce authentication, authorization, and HTTP method correctness itself.

## 8. Example 3: Centralizing redirect path mapping

Suppose a website changes routes from **/old/** to **/new/** and needs to keep the query string. You can use `map` to compute the redirect target from **$uri**:

~~~nginx
http {
    map $uri $redirect_target {
        default          "";
        ~^/old/(.+)$     /new/$1;
    }

    server {
        listen 8080;
        server_name site.example.test;

        # Execute return only when a valid target was computed.
        if ($redirect_target != "") {
            return 308 $redirect_target$is_args$args;
        }

        location / {
            root /srv/www;
            try_files $uri $uri/ =404;
        }
    }
}
~~~

With **GET /old/guide?lang=vi**:

1. **$uri** is **/old/guide**; the map regex matches and captures **guide**.
2. **$redirect_target** becomes **/new/guide**.
3. The server-level condition returns a **308** redirect with `Location` `/new/guide?lang=vi`.
4. The browser makes a new request to the new URI, if the client supports and follows redirects.

For **/about**, the map returns an empty string and `if` does not redirect; `location /` processes normally.

This example illustrates **a single conditional check and a centralized mapping table**. For just one fixed path, **location = /old { return 308 ...; }** can be simpler. `map` fits when a value table is reused or many paths share clear rules.

### 8.1. Watch out for queries and rewritten URIs

- **$uri** excludes the query, while **$args** holds the current query.
- **$is_args** is **?** when current args are non-empty.
- **$request_uri** keeps the original URI, while **$uri** can change after internal redirects.
- Map regexes can populate captures like **$1** or named capture variables, so check evaluation timing when the config also contains other rewrites and regexes.

`map` does not replace the location selection algorithm. When a URI is rewritten with **last**, Nginx can select a new location; a `map` depending on **$uri** could yield a different result if evaluated at a different stage. Do not use a `map` to "emulate" the full rewrite lifecycle without testing.

## 9. Example 4: Bypassing cache for requests with `Authorization` or `Cookie`

For a public API, some responses may be cached at Nginx. However, requests carrying **Authorization** or **Cookie** may be user-specific; if cached improperly, data can leak across users.

Define two separate maps to generate cache-bypass flags:

~~~nginx
http {
    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    proxy_cache_path /var/cache/nginx/public
        levels=1:2 keys_zone=public_api:10m
        max_size=100m inactive=10m;

    upstream catalog_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;

        location /public/catalog/ {
            proxy_cache public_api;
            proxy_cache_valid 200 1m;

            # Do not read from cache and do not store new response
            # if request carries Authorization or Cookie.
            proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
            proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

            proxy_set_header Host $host;
            proxy_pass http://catalog_backend;
        }
    }
}
~~~

The two directives have distinct roles:

| Directive | Effect |
| --- | --- |
| **proxy_cache_bypass** | Does not serve an already-cached response if any condition is true. |
| **proxy_no_cache** | Does not save the new response into cache if any condition is true. |

A condition is true when its value is non-empty and not **0**. Thus **1** means skip, and **0** means do not trigger this condition.

**This only illustrates the cache policy pattern and is insufficient on its own for every system.** Before caching in production, verify the endpoint is genuinely public and inspect **Cache-Control**, **Set-Cookie**, variance headers, HTTP methods, cache keys, error handling, and cache directory permissions. A request without `Authorization`/`Cookie` can still depend on other headers, IP, language, or state. Never cache private data based solely on these two flags.

If rate limiting is needed, **limit_req_zone** declares a shared zone and **limit_req** applies it in `server`/`location`. Do not assume a `map` can dynamically generate arbitrary zone names for every directive: syntax and variable support vary per module.

## 10. Combined configuration: one `map` used in multiple places

The full example below illustrates Nginx on HTTP port 8080 fronting two app backends. It assumes backends at **127.0.0.1:3001** and **127.0.0.1:3002**, an appropriate log directory, and Nginx compiled with the HTTP proxy module. This config is for lab use only; real HTTPS requires **listen 443 ssl**, valid certificates, and TLS keys.

~~~nginx
# main
worker_processes auto;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    # Maps are declared once in http.
    map $request_method $method_class {
        default other;
        GET     read;
        HEAD    read;
        POST    write;
        PUT     write;
        PATCH   write;
        DELETE  write;
    }

    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    map $host $site_label {
        default             unknown;
        gateway.example.test gateway;
    }

    log_format lab
        '$remote_addr host=$host "$request" $status '
        'method_class=$method_class site=$site_label '
        'upgrade=$connection_upgrade upstream=$upstream_addr '
        'upstream_time=$upstream_response_time';

    upstream app_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name gateway.example.test;
        access_log /var/log/nginx/access.log lab;

        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        # Lab-only endpoint to inspect map variables.
        location = /debug-map {
            default_type text/plain;
            add_header X-Method-Class $method_class always;
            add_header X-Site-Label $site_label always;
            return 200 "map";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Method-Class $method_class;
            proxy_set_header X-Site-Label $site_label;

            proxy_pass http://app_pool;
        }

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;

            proxy_pass http://app_pool;
        }
    }
}
~~~

Path of an API request:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as Nginx worker
    participant M as Map variable
    participant B as Backend 3001 or 3002
    C->>W: POST /api/orders
    Note over W: Select server and location /api/
    W->>M: Read $method_class from map
    M-->>W: write
    W->>B: Proxy request, X-Method-Class: write
    B-->>W: HTTP response
    Note over W: access_log writes class=write
    W-->>C: HTTP response
~~~

In practice, `map` is not a separate service receiving requests. The "Map variable" participant in the diagram simply depicts Nginx evaluating the configured variable. Workers still communicate directly with the backend.

### Testing with curl

~~~bash
# Check syntax before loading config.
sudo nginx -t

# GET: X-Method-Class will be read.
curl -i -H 'Host: gateway.example.test' \
    http://127.0.0.1:8080/debug-map

# POST: X-Method-Class will be write.
curl -i -X POST -H 'Host: gateway.example.test' \
    http://127.0.0.1:8080/debug-map

# Observe API if backend is running.
curl -i -H 'Host: gateway.example.test' \
    http://127.0.0.1:8080/api/health
~~~

Note that **/debug-map** is a testing endpoint and must be removed or access-restricted before putting the system into production. In the config above, both GET and POST to **/debug-map** return 200 from Nginx; the difference appears in the **X-Method-Class** header. To confirm whether the backend receives the header, inspect backend logs or expose a header-echo endpoint in a test environment.

## 11. Verifying, scaling, and optimizing `map`

### 11.1. Always verify the final configuration

~~~bash
# Check syntax and config loadability.
sudo nginx -t

# Display Nginx config after includes.
sudo nginx -T

# Reload only after nginx -t passes.
sudo nginx -s reload
~~~

An Nginx installation may use a different service manager or paths. **nginx -T** can print sensitive configuration data; review before sharing.

A `map` can reside in an included file as long as that file is included **inside `http`**:

~~~nginx
http {
    include /etc/nginx/maps/*.conf;
    include /etc/nginx/conf.d/*.conf;
}
~~~

If a map file is included at the `main` level or inside `server`, Nginx reports that the directive is not allowed in that context. **Directory names do not decide context; the `include` site decides.**

### 11.2. Move large mapping tables to separate files

When a mapping table becomes very long, you can use **include** directly inside the `map` block:

~~~nginx
http {
    map $host $site_label {
        default unknown;
        include /etc/nginx/maps/site-labels.map;
    }
}
~~~

The **site-labels.map** file then contains mapping entries, such as:

~~~nginx
api.example.test api;
docs.example.test docs;
~~~

That content must not be wrapped in another **map** block. Separating files helps operations teams manage hostname tables, site labels, or data-driven policies clearly. Still, the included file must exist and be valid when Nginx loads configuration.

### 11.3. Table size and hashes

With many keys, Nginx builds an optimized hash structure to look up `map` values. In some cases Nginx may fail to build the hash or suggest tuning:

- **map_hash_bucket_size**: hash bucket size.
- **map_hash_max_size**: hash structure limit.

Both directives belong to **http**. Adjust them only when **nginx -t** or benchmarks indicate it is needed. Do not raise them blindly just because a map has many lines; check defaults, key distribution, and guidance in the error message.

### 11.4. Nginx variables vs. environment variables

`map` uses **Nginx variables**, not shell environment variables simply because names start with **$**. Example:

~~~nginx
map $host $site_label {
    default unknown;
    api.example.test api;
}
~~~

**$host** reflects the request's host per Nginx semantics. **$site_label** is the variable created by `map`. No process environment variables named **HOST** or **SITE_LABEL** are needed. The **env** directive in `main` preserves/sets environment variables for the process and supporting modules; it does not automatically create an HTTP variable of the same name.

## 12. Common errors and diagnostics

| Symptom | Likely cause | How to verify or fix |
| --- | --- | --- |
| **"map" directive is not allowed here** | Placed `map` in `server`/`location` or included at wrong level | Move `map` directly into `http`, check `include` placement. |
| **unknown variable** when using map output | Typo in variable name, map file not loaded, or confused env var with Nginx variable | Check name and include order via **nginx -T**. |
| Value is always `default` | Input lacks expected value, wrong hostname, or wrong pattern | Log source and output variables; test multiple inputs. |
| A regex is never chosen | Earlier regex already matched, or higher-priority exact/hostname mask matched | Check precedence order and regex ordering. |
| WebSocket fails to upgrade | Connection/Upgrade map unused in location, backend or proxy HTTP config mismatched | Check headers, **proxy_http_version**, backend, and timeouts. |
| Backend always gets wrong label | Map reads a different variable than intended for classification | Check **$host** vs. **$http_host**, method, headers, and real IP. |
| Redirect produces wrong query | Improper URI/query assembly or rewrite occurred before map read | Check **$uri**, **$request_uri**, **$args**, and `Location` header. |
| Cache returns wrong account's data | Cache policy fails to separate private requests/variants | Check bypass, `no_cache`, key, headers, `Cookie`, and `Authorization`. |
| Map unchanged after reload | Included file has wrong path, wrong instance reloaded, or old config still active | Check **nginx -T**, PID/instance, and **nginx -t** output. |
| **could not build map_hash** | Hash size insufficient | Read exact error and adjust **map_hash_bucket_size**/**map_hash_max_size** if needed. |

When you need to observe map values, add them to a **log_format** in `http`, for example:

~~~nginx
http {
    map $request_method $method_class {
        default other;
        GET read;
        POST write;
    }

    log_format map_debug
        'request="$request" method=$request_method '
        'mapped=$method_class host=$host status=$status';

    server {
        listen 8080;
        access_log /var/log/nginx/map-debug.log map_debug;

        location = /health {
            return 200 "ok";
        }
    }
}
~~~

Log only necessary fields. Never log tokens, `Authorization`, session cookies, or personal data merely to debug a map. If Nginx runs in a container, logs may go to stdout/stderr instead of file paths.

## 13. Hands-on exercises

### Exercise 1. Classify requests by HTTP method

Define a **$method_class** map producing:

| Method | Label |
| --- | --- |
| GET, HEAD | read |
| POST, PUT, PATCH, DELETE | write |
| Other methods | other |

Pass the label in the **X-Method-Class** header when requests pass through **/api/**. Create a lab endpoint returning the label via response header to test GET, POST, and OPTIONS. Confirm no changes across multiple locations are needed when adding a new method.

### Exercise 2. Classify sites by hostname

Suppose **api.example.test**, **docs.example.test**, and **shop.example.test** all hit the same Nginx. Create a map from **$host** to **api**, **docs**, **shop**, and **unknown** for other hosts. Use the result in access logs and a proxy header. Test with **curl -H 'Host: ...'**; explain the difference between virtual host selection and map evaluation.

### Exercise 3. Predict matching order

Given the map:

~~~nginx
map $host $site_kind {
    hostnames;
    default unknown;
    .example.test portal;
    api.example.test api;
    ~^partner[0-9]+\.example\.test$ partner;
}
~~~

Predict the result when input is **api.example.test**, **docs.example.test**, **example.test**, **partner3.example.test**, and **unknown.test**. Explain the precedence among exact, hostname mask, regex, and default. If you want **partner3.example.test** to get label **partner** instead of **portal**, which pattern type or scope must you change?

### Exercise 4. Protect a public endpoint's cache

Create two maps using **$http_authorization** and **$http_cookie** to detect requests carrying user information. In a public API location, apply both **proxy_cache_bypass** and **proxy_no_cache**. Test requests with and without `Authorization`/`Cookie`, and explain why two maps alone are not enough to prove every response is safe to cache.

### Comprehension check questions

1. Why must **map** be declared in **http** while the result variable can be used in **location**?
2. If there is no **default** branch and no pattern matches, what is the map output?
3. Why can two regexes matching the same User-Agent produce results dependent on line order?
4. Does **map** automatically redirect, block requests, or select backends?
5. When is **if + return** still a suitable pattern alongside `map`?
6. Why must **proxy_cache_bypass** and **proxy_no_cache** be considered together?
7. Does a very long map make Nginx evaluate every condition on every request automatically?
8. Why should you not use a client-sent `User-Agent` header as authorization proof?

## 14. Key points to remember

- **map** is declared in **http** to transform an input string into a **resulting Nginx variable**; that variable is consumed by directives supporting variables.
- `map` supplies **data**; it does not redirect, rewrite, block requests, or proxy on its own. It centralizes mapping logic instead of repeating conditionals across server/location blocks.
- Common precedence order: **exact → longest leading-\* hostname mask → longest trailing-\* hostname mask → first matching regex → default**.
- `map` is normally **evaluated when the result variable is used**. **volatile** can be used for special cases; most ordinary maps do not need it.
- Useful applications include **WebSocket Upgrade/Connection**, header/log classification, computing redirect targets, and generating **cache bypass** flags. For security-sensitive data, full access and cache policies are still required.
- When debugging, verify the **http context**, **input source**, **pattern order**, **where the output variable is used**, and the **effective Nginx config** before reloading.
