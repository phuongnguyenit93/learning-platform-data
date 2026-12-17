# Main, Events, Http, Server, Location, and Upstream Contexts in Nginx

## 1. What Is a Configuration Context?

Nginx uses **directives** to describe how it behaves. Simple directives end with a semicolon, for example **worker_processes auto;**. Block directives use curly braces, for example **http { ... }**, creating a **context**. Contexts determine which directives can be placed where, the scope a directive affects, and how certain settings are inherited.

In the **NETWORK_PROXY_NGINX** module, understanding contexts is foundational for configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS, while extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors between proxy and backend.

A short configuration:

~~~nginx
worker_processes auto;        # Directive in main.

events {                      # events block.
    worker_connections 1024;
}

http {                        # http block.
    server {                  # HTTP virtual host.
        listen 8080;
        server_name example.test;

        location / {          # URI path handling rule.
            return 200 "Hello from Nginx";
        }
    }
}
~~~

**Key point:** context structure is the logical structure of the configuration file. Multiple virtual hosts or locations can still be served by the same Nginx workers; there is no separate process per block.

### Learning Outcomes

After this lesson, you can identify valid placements for common directives, read the configuration tree, explain virtual host and location selection, write a reverse proxy with an upstream, recognize directive scope errors, and validate configuration before reloading.

## 2. Context Tree of an HTTP Reverse Proxy

~~~mermaid
flowchart TB
    M["main<br/>outside all blocks"]
    E["events<br/>worker connections"]
    H["http<br/>global HTTP settings"]
    U["upstream app_pool<br/>backend group"]
    S1["server A<br/>virtual host"]
    S2["server B<br/>virtual host"]
    L1["location /"]
    L2["location /api/"]
    M --> E
    M --> H
    H --> U
    H --> S1
    H --> S2
    S1 --> L1
    S1 --> L2
~~~

| Context | Typical placement | Purpose | Characteristic directives / blocks |
| --- | --- | --- | --- |
| **main** | Outermost level, no enclosing braces | Process control, module loading, global logs, contains top-level blocks | **user**, **worker_processes**, **pid**, **events**, **http** |
| **events** | Inside **main** | How workers manage connections and I/O events | **worker_connections**, **multi_accept**, **use** |
| **http** | Inside **main** | Shared HTTP configuration and shared resource declarations | **log_format**, **map**, **limit_req_zone**, **proxy_cache_path**, **upstream**, **server** |
| **server** | Directly inside **http** | Virtual host based on address/port and hostname | **listen**, **server_name**, **root**, **access_log**, **location** |
| **location** | Inside HTTP **server** in basic layouts | Choose path handling, serve files, proxy, or gRPC | **try_files**, **return**, **proxy_pass**, **grpc_pass**, **limit_req** |
| **upstream** | Directly inside **http**, sibling to **server** | Group backends and select load-balancing method | **server** (backend), **least_conn**, **ip_hash**, **keepalive** |

**main** is the name of the top-level scope: you do not write a **main { ... }** block. Beyond HTTP, Nginx also supports top-level blocks like **stream** for TCP/UDP when the corresponding module is installed, though this lesson only examines HTTP structure.

The keyword **server** has two context-dependent meanings:

~~~nginx
http {
    upstream app_pool {
        server 127.0.0.1:3001;  # A backend.
        server 127.0.0.1:3002;  # Another backend.
    }

    server {                    # An HTTP virtual host.
        listen 8080;
        server_name app.example.test;
    }
}
~~~

The line **server 127.0.0.1:3001;** inside upstream declares a destination. The **server { ... }** block inside http configures how clients are accepted and served. They are not interchangeable.

## 3. main: Process Lifecycle and Resource Configuration

Directives in **main** affect Nginx as a whole:

~~~nginx
user nginx;
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    # HTTP configuration.
}
~~~

- **user nginx** specifies the worker account when running with sufficient privileges to change process identity. Actual accounts and permissions depend on the distribution or container.
- **worker_processes auto** lets Nginx determine the worker count based on detected CPUs; there is not a separate worker per website.
- **pid** is the path to the file holding the master PID, used by certain control operations.
- **error_log** at main level sets where global error logs are written; log settings may also appear at other supported levels.

Placing **worker_processes** inside **http** or **server** is a scope error, because worker count is a process-level property of Nginx, not per virtual host.

Nginx typically reads a primary configuration file such as **/etc/nginx/nginx.conf**, though names and paths can vary by installation. The main configuration file usually contains one **events** block and one **http** block.

## 4. events: Worker Connection Processing Mechanism

~~~nginx
events {
    worker_connections 2048;
    # multi_accept on;
}
~~~

**worker_connections** specifies the maximum number of connections a single worker can open as a configuration limit. This is not requests per second, nor does it equal guaranteed concurrent clients.

For example, with four workers and **worker_connections 2048**, the product is 8,192 configured connections. However, a reverse-proxy request typically requires both a client-to-Nginx connection and an Nginx-to-backend connection. Keep-alive, WebSocket, backend wait times, file descriptor limits, memory, and CPU all further influence actual capacity.

**multi_accept** controls whether a worker accepts multiple new connections per event notification. The **use** directive can select an event mechanism such as epoll on Linux, though Nginx usually chooses an appropriate method automatically; forcing it manually should only be done with clear justification.

Misplaced directive:

~~~nginx
http {
    # WRONG: worker_connections cannot be placed in http.
    # worker_connections 2048;
}
~~~

Settings in **events** govern how workers handle connections for all of Nginx. Do not place HTTP **server** or **location** blocks inside **events**.

## 5. http: Declaring Shared HTTP Policies and Resources

The **http** block holds settings affecting HTTP, including log formats, request limits, caching, backend groups, and virtual hosts.

~~~nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    log_format gateway '$remote_addr "$request" $status '
                       'rt=$request_time urt=$upstream_response_time';
    access_log /var/log/nginx/access.log gateway;

    # Define a shared rate-limit zone.
    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

    # Define a shared backend group.
    upstream app_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            # Apply the rate-limit zone declared in http.
            limit_req zone=per_ip burst=20 nodelay;
            proxy_pass http://app_pool;
        }
    }
}
~~~

This example illustrates two layers clearly: **limit_req_zone** is **defined** in http; **limit_req** is **applied** where valid, such as http, server, or location. Similarly, **proxy_cache_path** creates a cache zone in http; **proxy_cache** enables caching in a specific server or location.

**log_format** is also declared in http, while **access_log** can be configured in http, server, or location depending on desired granularity.

### Include Takes the Context of the Insertion Point

~~~nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
~~~

Nginx processes included file contents as if they appeared directly at the **include** line. If include is inside http, included files can declare **server { ... }** or **upstream { ... }**. They must not wrap themselves in another **http { ... }** block at that point.

If include is inside server, the inserted contents must be valid in the server context. Directory names like **conf.d** and **sites-enabled** are merely organizational conventions; the position of the include statement determines the scope.

This is a common cause of **directive is not allowed here** errors when copying a full configuration into a subfile included at the http level.

## 6. server: Virtual Hosts and Domain Selection

An HTTP **server** determines how requests arriving on an address/port and hostname are handled. Multiple servers can listen on the same port:

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        location / {
            return 200 "application";
        }
    }

    server {
        listen 8080;
        server_name docs.example.test;

        location / {
            return 200 "documentation";
        }
    }
}
~~~

Test requests to the same IP/port with two different Hosts:

~~~bash
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/
curl -i -H 'Host: docs.example.test' http://127.0.0.1:8080/
~~~

Nginx uses the listening socket and hostname to select the matching server. If no name matches, the request is handled by the **default server** for that address/port. It can be declared explicitly with **listen 8080 default_server;**.

**server_name does not automatically create DNS records**. For real clients to access by domain name, that name still must resolve to Nginx's address.

For HTTPS, the TLS handshake may select a certificate based on SNI before the HTTP request is parsed; listening address/port, SNI, certificate, and HTTP Host must be configured consistently. Having **server_name** alone does not enable TLS.

Directives commonly placed in server include **listen**, **server_name**, **root**, **index**, **access_log**, **error_page**, and **location** blocks. Do not place **worker_processes** or **upstream { ... }** inside an HTTP virtual host.

## 7. location: Deciding How to Handle URI Paths

**location** matches against the request URI path to select a processing branch. The query string such as **?page=2** does not participate in location matching. Nginx uses the normalized URI according to its URI processing rules.

| Location pattern | Matching behavior |
| --- | --- |
| **location = /health** | Exact match for path /health. |
| **location /api/** | Prefix match for /api/. |
| **location ^~ /assets/** | When this is the longest matching prefix, skip regex locations at the current level. |
| **location ~ \.php$** | Case-sensitive regex. |
| **location ~* \.(png\|jpg)$** | Case-insensitive regex. |
| **location /** | Fallback prefix for general HTTP requests. |

### Selection Order Among Sibling Locations

1. Check **exact** match locations (**=**). If found, use immediately.
2. Find the **longest matching prefix** for the URI.
3. If the longest matching prefix has **^~**, choose this prefix and do not check sibling regexes.
4. Otherwise, check regexes in **declaration order**; the first matching regex is chosen.
5. If no regex matches, use the longest matching prefix.

Example:

~~~nginx
server {
    listen 8080;
    server_name match.example.test;

    location = /health {
        return 200 "exact";
    }

    location ^~ /assets/ {
        return 200 "assets";
    }

    location /api/ {
        return 200 "api";
    }

    location ~* \.png$ {
        return 200 "png";
    }

    location / {
        return 200 "fallback";
    }
}
~~~

| Request | Selected branch | Reason |
| --- | --- | --- |
| **/health** | **= /health** | Exact match. |
| **/assets/logo.png** | **^~ /assets/** | Priority prefix skips .png regex. |
| **/api/users** | **/api/** | Longest prefix, no regex matches. |
| **/api/photo.png** | **~* \.png$** | Regex matches, and /api/ prefix lacks ^~. |
| **/other** | **/** | Fallback prefix. |

This algorithm applies to sibling locations and covers most common configurations. Nginx also supports limited forms of nested locations and named locations (**@name**) for internal redirects; those have additional rules.

### location and proxy_pass Have Two Distinct Responsibilities

~~~nginx
# A: no URI component after the backend address.
location /api/ {
    proxy_pass http://app_pool;
}

# B: has / as the URI part of proxy_pass.
location /service/ {
    proxy_pass http://app_pool/;
}
~~~

In A, a request **/api/users?id=1** usually reaches the backend with path **/api/users?id=1**. In B, a request **/service/users?id=1** usually reaches the backend as **/users?id=1**: the URI prefix matched by location is replaced by the URI part in proxy_pass. Exceptions exist with regex locations, variables, rewrites, and URI normalization, so test in practice after changing proxy_pass.

**location selects the processing block; proxy_pass can determine the actual path sent to the backend.**

## 8. upstream: Backend Groups and Load Balancing

**upstream** is declared directly inside http, as a sibling to server, and referenced by name from location.

~~~nginx
http {
    upstream orders_pool {
        server 127.0.0.1:9001 weight=2;
        server 127.0.0.1:9002 weight=1;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name orders.example.test;

        location /orders/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_pass http://orders_pool;
        }
    }
}
~~~

Nginx's default load-balancing method for HTTP upstreams is **weighted round-robin**. In the example, a 2:1 weight tends to distribute more requests to backend 9001 under equivalent conditions, rather than guaranteeing strictly two out of every three requests.

You can switch algorithms at the upstream level:

~~~nginx
upstream least_busy_pool {
    least_conn;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

upstream sticky_by_ip_pool {
    ip_hash;
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
~~~

- **least_conn** prefers the backend with the fewest active connections, while factoring in weights.
- **ip_hash** attempts to preserve distribution by client address; do not treat this as an absolute session guarantee, especially when many users sit behind NAT/proxies.
- **keepalive 16** sets the idle upstream connection cache limit **per worker**; it does not cap total active connections or concurrent requests at 16.
- Parameters such as **max_fails**, **fail_timeout**, and **backup** help handle failed backends depending on Nginx features and version.

**Common context mistake:** writing **upstream { ... }** inside server or location. Move the upstream declaration to the http level and keep the **proxy_pass http://orders_pool;** reference inside location.

An upstream group is a **logical definition**, not a separate process sitting between Nginx workers and backends. Workers select backends and open or reuse connections themselves.

## 9. Complete Example: HTTP Web Server with Reverse Proxy

The following example is for a testing environment. It assumes an **nginx** user account, appropriate log/PID paths, a **/srv/www** directory, and two HTTP backends listening on ports 3001 and 3002. Adjust for your real machine; this configuration uses port 8080 and does not enable TLS yet.

~~~nginx
# main
user nginx;
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

# events
events {
    worker_connections 2048;
}

# http
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    log_format gateway '$remote_addr - $host "$request" '
                       '$status rt=$request_time upstream=$upstream_addr '
                       'urt=$upstream_response_time';
    access_log /var/log/nginx/access.log gateway;

    limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;

    # upstream is a sibling of server inside http.
    upstream app_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name app.example.test;
        root /srv/www;

        # Nginx returns the response directly.
        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        # Serve static assets.
        location ^~ /assets/ {
            try_files $uri =404;
            expires 1h;
        }

        # Reverse proxy API to app_pool.
        location /api/ {
            limit_req zone=api_rate burst=20 nodelay;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://app_pool;
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Timeline when a client calls **GET /api/products**:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as Nginx worker
    participant B as Backend 3001 or 3002
    C->>W: GET /api/products; Host: app.example.test
    Note over W: Select server by listen and Host
    Note over W: Select location /api/
    Note over W: Apply limit_req and proxy headers
    W->>B: Pick backend from upstream app_pool
    B-->>W: HTTP response
    W-->>C: HTTP response; write access log
~~~

Result:

- **/health** is returned directly by Nginx via the exact location.
- **/assets/logo.png** is looked up under **/srv/www/assets/logo.png**; if missing, 404 is returned.
- **/api/products** goes to one of the two backends in **app_pool**.
- Other requests are handled by location **/**, returning the matching file or 404.

Only **one** pool of workers is needed to operate all these branches; the number of servers, locations, and backends does not dictate the worker count.

## 10. Configuration Inheritance Between http, server, and location

Some directives can be declared at multiple levels, but inheritance depends on **each module and each directive**. You cannot assume every parent value automatically merges with child values.

A notable example is **proxy_set_header**:

~~~nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

With **proxy_set_header**, upper-level directives are inherited only if the current level **does not declare any proxy_set_header**. Because location sets X-Request-ID, you cannot assume Host and X-Forwarded-Proto from http still apply. When all three are needed, declare them completely in location:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://127.0.0.1:3000;
}
~~~

Several important declaration/application pairs:

| Directive | Appropriate context | What to remember |
| --- | --- | --- |
| **worker_processes** | main | Controls the number of Nginx workers. |
| **worker_connections** | events | Connection limit per worker. |
| **log_format** | http | Defines a log template. |
| **access_log** | http, server, location | Applies log destination/template by scope. |
| **root** | http, server, location | Affects path lookup for static content. |
| **listen**, **server_name** | HTTP server | Selects virtual host. |
| **limit_req_zone** | http | Creates a rate-limiting zone. |
| **limit_req** | http, server, location | Applies an existing zone. |
| **proxy_cache_path** | http | Defines cache path and zone. |
| **proxy_cache** | http, server, location | Selects cache zone to use. |
| **proxy_pass** | Typically inside location | Defines proxy to backend. |
| **grpc_pass** | Typically inside location | Forwards to a gRPC backend. |

Additional contexts exist, such as **if in location** or **limit_except**, with their own constraints. Do not infer placement rules from a single example: check the directive's own documentation and run **nginx -t**.

## 11. Extending Contexts for HTTPS, WebSocket, gRPC, and Caching

Advanced features still follow the same context diagram:

| Feature | Typical declaration and application | Notes |
| --- | --- | --- |
| TLS/HTTPS | **listen 443 ssl**, **ssl_certificate**, **ssl_certificate_key** in server (some SSL directives support http) | Requires valid certificate, key, SNI, and file permissions. |
| WebSocket | **map** in http; **proxy_set_header Upgrade/Connection**, **proxy_http_version**, and **proxy_pass** in location | Needs upgrade headers and timeouts suitable for long-lived connections. |
| gRPC | server with appropriate HTTP/2; **grpc_pass** in location | gRPC backend must speak the matching protocol; HTTP/2 syntax depends on version. |
| HTTP cache | **proxy_cache_path** in http; **proxy_cache** in http/server/location | Needs key policy, TTL, and protection for user-specific data. |
| Access control | **allow**, **deny** in http/server/location | Behind an upstream reverse proxy, handle real client IP according to your trust model. |
| Rate limiting | **limit_req_zone** in http; **limit_req** in http/server/location | Distinguish zone declaration from applying the limit. |
| Logging | **log_format** in http; **access_log** in http/server/location; **error_log** at supported levels | Upstream logging helps pinpoint timeouts or backend errors. |

WebSocket example:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    upstream ws_pool {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_read_timeout 3600s;
            proxy_pass http://ws_pool;
        }
    }
}
~~~

**map** must be at the http level. It creates a variable used in location; do not place map inside location. For gRPC using HTTP/2, some Nginx versions enable HTTP/2 via a listen parameter, whereas newer versions have the **http2 on;** directive; use the syntax appropriate for the running version.

## 12. Validating and Diagnosing Context Errors

Check before changing a running configuration:

~~~bash
# Check syntax and ability to load configuration resources.
sudo nginx -t

# View configuration with includes expanded.
sudo nginx -T

# Reload only when nginx -t succeeds.
sudo nginx -s reload

# Test virtual host with Host header.
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/health
~~~

Depending on the installation, commands may require specific Nginx paths, configuration files, or privileges. **nginx -T** may expose sensitive configuration details; review before sharing.

| Symptom | Possible cause | Check or fix |
| --- | --- | --- |
| **worker_connections directive is not allowed here** | Placed worker_connections in http/server. | Move into events. |
| **upstream directive is not allowed here** | Placed upstream in server/location. | Move upstream directly into http. |
| **server directive is not allowed here** | Placed HTTP server inside location or an invalid level. | Place HTTP virtual host directly in http. |
| **http directive is not allowed here** | A file containing an http block was included inside http. | Fix included file structure to match calling context. |
| Hits wrong virtual host | Wrong listen, Host, server_name, default server, or SNI. | Test with curl and proper Host; inspect nginx -T and TLS config. |
| Request hits wrong location | Prefix, ^~, or regex precedence differs from expectations. | Check location selection algorithm against actual URI. |
| Backend receives wrong path | Difference between proxy_pass with and without trailing URI. | Test request with prefix and inspect backend logs. |
| Many HTTP 502 or 504 errors | Backend unavailable, wrong port/protocol, timeout. | Check error log, upstream, connectivity, and response time. |

### Practice Exercise

Given a requirement for a virtual host with three endpoints—**/health** returning directly, **/assets/** serving static files, and **/api/** reverse proxying to two backends—do the following:

1. Identify the contexts for **worker_processes** and **worker_connections**.
2. Place **upstream** so the server can reference the backend pool name.
3. Define per-IP request rate limiting and apply it specifically to **/api/**.
4. Explain why **location ^~ /assets/** is still selected for **/assets/logo.png** even when a regex location matches `.png`.
5. Compare the request received by the backend when **proxy_pass** has versus omits a trailing **/** URI component.
6. Validate the configuration with **nginx -t** and use **curl -H 'Host: ...'** to verify the right virtual host is selected.

## 13. Key Takeaways

- **main** coordinates global settings; **events** sets connection limits/model; **http** contains HTTP configuration.
- **server** is a virtual host; **location** selects URI handling; **upstream** is a backend pool. In HTTP, **server** and **upstream** are sibling blocks inside **http**.
- **include** takes the context of the call site; directory names do not determine scope.
- **Server selection**, **location selection**, and **directive inheritance** are distinct mechanisms. A properly matched server/location can still forward the wrong URI due to proxy_pass.
- Before reloading, run **nginx -t** and, when needed, **nginx -T** to inspect the configuration tree actually being loaded.
