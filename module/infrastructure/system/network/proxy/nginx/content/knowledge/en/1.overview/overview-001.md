# What Is Nginx and What Problems Does the Nginx Proxy Solve?

## 1. The Big Picture

When a web application has only a few users, you can expose the application's port directly (such as port 3000 or 8080) to accept HTTP requests. As the system needs to serve domain names, HTTPS, multiple applications, multiple backend replicas, and higher traffic volumes, this approach quickly shows its limitations: each service has to handle Internet connections, certificates, routing, and part of the operational work on its own.

**Nginx** (pronounced roughly like *engine-x*) is web server and proxy software built on an event-driven connection-handling architecture. In common deployments, Nginx sits in front of applications to receive HTTP/HTTPS from clients, handle certain requests directly at Nginx, and forward the remaining requests to the appropriate backend.

Nginx can take on multiple roles:

- **Web server:** directly serves HTML, CSS, JavaScript, images, and static files.
- **Reverse proxy:** accepts requests on behalf of one or more application servers.
- **Load balancer:** distributes requests across multiple backends within the same group.
- **TLS terminator:** establishes HTTPS connections with clients and manages certificates at the entry point.
- **HTTP cache:** temporarily stores eligible responses to reduce load and latency for the backend.
- **Traffic control gateway:** applies rate limits, connection limits, access rules, and centralized logging.

Nginx can also proxy several other protocols, such as WebSocket, gRPC, and TCP/UDP when configured with the proper modules and protocols. However, Nginx **does not replace business logic, databases, application authentication mechanisms, or the entire security system**.

### After This Lesson, Learners Can

1. Explain how Nginx differs from a backend application and distinguish a reverse proxy from a forward proxy.
2. Describe the request path through domain name, virtual host, location, and upstream.
3. Choose the right role for Nginx for HTTPS, static file serving, routing, load balancing, and caching needs.
4. Read a basic reverse proxy configuration, predict which URI the backend receives, and check common errors.
5. Recognize the limits of Nginx to design systems that are operable, scalable, and diagnosable.

## 2. Where Does a Reverse Proxy Sit in the System?

Suppose a system has a web UI running on port 3000 and an API running on two machines on port 8080. Users only need to access a single public address. Nginx receives the request, chooses how to handle it based on the domain name and path, and then returns the response to the client.

~~~mermaid
flowchart LR
    C["Browser / Client"] -->|"HTTPS: 443"| N["Nginx<br/>Virtual host + location"]
    N -->|"/static/*"| S["Static files<br/>on server"]
    N -->|"/"| W["Frontend<br/>127.0.0.1:3000"]
    N -->|"/api/*"| U["Upstream API"]
    U --> A1["API 1<br/>10.0.0.11:8080"]
    U --> A2["API 2<br/>10.0.0.12:8080"]
    A1 --> D[("Database")]
    A2 --> D
~~~

Typical processing flow:

1. The client resolves the domain name to an IP address and connects to Nginx.
2. If HTTPS is used, Nginx and the client perform a TLS handshake; Nginx presents the appropriate certificate.
3. Nginx selects the server configuration block by the listening port and domain name; then it selects the <code>location</code> rule.
4. For static files, Nginx can read and send the file itself. For dynamic requests, Nginx opens or reuses a connection to the backend.
5. The backend returns a response to Nginx; Nginx forwards the response to the client and may add headers, write logs, or cache it if configured.

Users usually do not know which port or which machine the application actually runs on. Nginx itself creates **a stable entry point** so that backends can change independently of the public URL.

### Reverse Proxy vs. Forward Proxy

| Criterion | Reverse proxy | Forward proxy |
| --- | --- | --- |
| Acts on behalf of | One or more destination servers | One or more clients |
| Typical deployment side | Application-serving infrastructure | User / organizational network |
| Externally visible as | A single public service address | A proxy address for outbound Internet access |
| Example | Nginx forwards <code>/api</code> to an API cluster | Corporate proxy for employee machines browsing the web |

In this module, Nginx is primarily examined in the role of a **reverse proxy**. TCP/UDP proxying via <code>stream</code> belongs to a different scope from HTTP routing by <code>Host</code> or URI.

## 3. Real-World Problems Solved

| Problem | Nginx mechanism | Value delivered |
| --- | --- | --- |
| Need one domain for multiple apps | <code>server_name</code> and <code>location</code> | Consolidates frontend, API, and static assets under one entry point |
| Backend listens only on internal ports | <code>proxy_pass</code> | Avoids exposing every backend port directly to the public |
| Multiple backend replicas | <code>upstream</code> and load-balancing algorithms | Distributes traffic and increases serving capacity |
| Browsers require HTTPS | <code>listen ... ssl</code>, TLS certificate and key | Encrypts connections between client and entry point |
| Static files consume app resources | <code>root</code> or <code>alias</code> | Nginx serves files without calling the backend |
| Public content is read repeatedly | <code>proxy_cache</code> | Reduces backend processing count while cache is valid |
| Need bidirectional, long-lived connections | WebSocket Upgrade and appropriate timeouts | Supports chat and real-time updates |
| Service uses gRPC | <code>grpc_pass</code>, HTTP/2 | Exposes gRPC services through a single entry point |
| Clients send too many requests | <code>limit_req</code>, <code>limit_conn</code>, <code>allow</code>/<code>deny</code> | Absorbs traffic bursts and enforces access policies |
| Hard to tell where slowness occurs | Access log, error log, upstream timing metrics | Separates latency at proxy, connection, and backend |

These mechanisms solve different groups of problems. For example, load balancing helps distribute work but does not by itself make the database handle more load; caching speeds up reads but risks serving stale data if expiration rules are wrong; TLS at Nginx encrypts the client → Nginx hop, and does not automatically encrypt the Nginx → backend hop.

## 4. Configuration Blocks to Understand

Nginx organizes configuration by **context** (scope where directives are placed):

- <code>events</code>: connection-handling settings.
- <code>http</code>: settings used for HTTP processing, such as log formats, cache zones, upstreams, and virtual hosts.
- <code>upstream</code>: defines a group of backends and how to select the machine receiving a request.
- <code>server</code>: a virtual host, typically bound to a port and domain name.
- <code>location</code>: rules for handling a group of URIs inside a virtual host.

A simplified structure looks like this:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream app_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://app_pool;
        }
    }
}
~~~

This is a structural diagram, not an instruction to insert another <code>http</code> block into every configuration file. In many Linux installations, <code>nginx.conf</code> already contains <code>http</code> and <code>include /etc/nginx/conf.d/*.conf;</code> inside it; files in <code>conf.d</code> usually only need <code>upstream</code> and <code>server</code> blocks. Check the active configuration layout before pasting examples.

Two target-selection steps should be kept distinct:

1. **Virtual host:** Nginx picks the <code>server</code> configuration matching the listening address/port and sent domain name; <code>default_server</code> handles cases that do not match any configured name.
2. **Location:** inside the selected server, Nginx evaluates path rules. There are exact matches (<code>=</code>), prefix matches, priority prefix matches (<code>^~</code>), and regular expressions (<code>~</code>/<code>~*</code>). Selection rules are not simply "first declared wins".

For example, a <code>GET /api/users</code> request can go to the API pool, while <code>GET /static/logo.svg</code> is read from disk. Same domain, completely different processing lifecycle.

## 5. First Reverse Proxy Configuration

Suppose this is the illustrative environment:

- Domain name: <code>app.example.test</code> (example-only domain).
- Frontend: <code>127.0.0.1:3000</code>.
- Two APIs: <code>10.0.0.11:8080</code> and <code>10.0.0.12:8080</code>.
- Static files: <code>/srv/www/app/static/</code>.

The example below is placed **directly inside the <code>http</code> context** (such as a <code>conf.d</code> file already included there):

~~~nginx
upstream frontend_pool {
    server 127.0.0.1:3000;
    keepalive 16;
}

upstream api_pool {
    least_conn;
    server 10.0.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

server {
    listen 80;
    server_name app.example.test;

    access_log /var/log/nginx/app.access.log;
    error_log /var/log/nginx/app.error.log warn;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_connect_timeout 3s;
    proxy_read_timeout 30s;

    location /static/ {
        alias /srv/www/app/static/;
        expires 1d;
    }

    location /api/ {
        proxy_pass http://api_pool;
    }

    location / {
        proxy_pass http://frontend_pool;
    }
}
~~~

Reading the configuration by actual behavior:

| Request | How does Nginx handle it? |
| --- | --- |
| <code>GET /static/logo.svg</code> | Looks up file <code>/srv/www/app/static/logo.svg</code> |
| <code>GET /api/users?page=1</code> | Forwards to an API in <code>api_pool</code>, preserving URI <code>/api/users?page=1</code> |
| <code>GET /dashboard</code> | Forwards to the frontend on port 3000 |

<code>proxy_pass</code> sends the request to the backend. <code>upstream</code> names a group of targets and lets Nginx select a server in the pool. With <code>least_conn</code>, Nginx prefers the backend with fewer active connections according to the algorithm's mechanics; if no algorithm is specified, HTTP load balancing defaults to weighted round robin.

### One Slash Can Change the URI the Backend Receives

For the same request <code>/api/users</code>, the two **mutually alternative** configuration options below produce different URIs at the backend (do not put both in the same <code>server</code>):

~~~nginx
# Option A: backend receives /api/users
location /api/ {
    proxy_pass http://api_pool;
}

# Option B: backend receives /users
location /api/ {
    proxy_pass http://api_pool/;
}
~~~

In Option B, <code>proxy_pass</code> has a URI component of a trailing <code>/</code>, so Nginx replaces the prefix matched by <code>location /api/</code> with <code>/</code>. Exact behavior also depends on location type and rewrites, so you must verify the actual URI received by the backend when changing rules.

Similarly, <code>root</code> and <code>alias</code> are not interchangeable arbitrarily: <code>root</code> appends the URI to the root directory, whereas <code>alias</code> replaces the path portion matched by the location. With <code>location /static/</code> and <code>alias /srv/www/app/static/;</code>, the trailing <code>/</code> ensures directory mapping works as expected.

### Headers to Pay Attention To

| Header | Why is it commonly forwarded? |
| --- | --- |
| <code>Host</code> | Lets the backend know the public domain requested by the client |
| <code>X-Real-IP</code> | Provides the IP address Nginx observed for the direct sender |
| <code>X-Forwarded-For</code> | Records the chain of addresses across proxies for logging and IP-identification mechanisms |
| <code>X-Forwarded-Proto</code> | Tells the backend whether the client-side request used HTTP or HTTPS, useful for redirects and absolute URLs |

<code>X-Forwarded-*</code> values are only trustworthy when the backend has a clear **proxy trust model**. The backend should block direct Internet access or only trust headers injected by authorized proxies. If a CDN/load balancer sits in front of Nginx, <code>$remote_addr</code> may be that layer's IP; when the real client IP is needed, <code>set_real_ip_from</code> and <code>real_ip_header</code> must be configured for the proper trusted proxy ranges.

## 6. HTTPS and Load Balancing Do Not Solve Everything

### TLS Termination

HTTPS enables clients to verify the server and protects data in transit. Common model:

~~~text
Client --HTTPS--> Nginx --HTTP in trusted network--> Backend
~~~

To switch from the HTTP example to HTTPS, replace the application HTTP server with one redirect server and one server handling port 443. Abbreviated configuration:

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name app.example.test;

    ssl_certificate     /etc/ssl/app/fullchain.pem;
    ssl_certificate_key /etc/ssl/app/privkey.pem;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://frontend_pool;
    }
}
~~~

Certificate paths are illustrative; replace them with valid certificates/keys and add the application locations from the previous example. The <code>http2 on;</code> directive applies to Nginx versions that support it (since 1.25.1); older versions typically declare HTTP/2 on the <code>listen</code> directive. HTTPS can be configured from Nginx to the backend if the environment requires encrypting the internal hop as well. Nginx **does not automatically issue or renew certificates** unless integrated with an appropriate certificate management mechanism.

### Load Balancing and Availability

An upstream can use round robin, <code>least_conn</code>, <code>ip_hash</code>, or weights depending on the problem and Nginx version. However:

- Distributing requests does not mean session state is automatically synchronized. Backends need to be stateless, use a shared session store, or use an appropriate session affinity strategy.
- Parameters such as <code>max_fails</code>/<code>fail_timeout</code> support passive failure detection in suitable upstream configurations; they should not be mistaken for full active health checking in every Nginx edition.
- Retrying to another backend can have side effects for non-idempotent operations if retry conditions are not controlled.
- A single Nginx machine remains a single point of failure. High availability at the entry point requires Nginx redundancy or an upstream load balancer in front.

Nginx can distribute requests very efficiently, but overall system performance ultimately still depends on the database, application CPU, network links, queues, and each downstream dependency.

## 7. Capabilities Extended from Reverse Proxy

### HTTP Caching

When a backend produces public responses that change infrequently, Nginx can store the response for a specified period. Subsequent eligible requests are served from cache without calling the backend.

~~~nginx
# Placed in the http context:
proxy_cache_path /var/cache/nginx/public
    levels=1:2
    keys_zone=public_cache:10m
    max_size=1g
    inactive=10m;

# Placed inside the appropriate server:
location /public/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 1m;
    add_header X-Cache $upstream_cache_status always;
    proxy_pass http://api_pool;
}
~~~

The example uses two snippets in **two different contexts**, not a standalone configuration file. The <code>X-Cache</code> header helps observe statuses such as MISS or HIT. Only cache when you thoroughly understand rules for differentiating users, query parameters, cookies, authorization headers, and consistency. Never blindly cache private responses or account data.

### WebSocket

WebSocket typically starts with an HTTP/1.1 Upgrade and then maintains a bidirectional connection. The reverse proxy must forward the protocol upgrade headers and set suitable timeouts for long-lived connections:

~~~nginx
# Placed in the http context:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Placed inside server:
location /ws/ {
    proxy_pass http://frontend_pool;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
}
~~~

Nginx only forwards the protocol properly; the backend must still implement WebSocket. Note: when adding <code>proxy_set_header</code> inside a location, inheritance of directives of the same type from the server level can change; re-declare required headers such as <code>X-Forwarded-For</code> if the backend relies on them.

### gRPC

gRPC typically uses HTTP/2. Nginx can accept HTTP/2 connections from clients and forward requests to the backend using <code>grpc_pass</code>:

~~~nginx
# Placed in the http context:
upstream grpc_pool {
    server 127.0.0.1:50051;
}

# Placed in an HTTPS server with HTTP/2 enabled:
location / {
    grpc_pass grpc://grpc_pool;
}
~~~

The example above is for a virtual host serving gRPC; in practice, a dedicated domain or appropriate routing configuration can be used. <code>grpc://</code> is a non-TLS gRPC connection to the upstream; <code>grpcs://</code> is for gRPC upstreams using TLS. You cannot substitute a regular HTTP/1.1 backend for a gRPC server merely by changing the directive.

### Traffic and Access Limiting

Rate limiting helps reduce load from clients sending many requests in a short window:

~~~nginx
# http context: create a state zone keyed by IP address
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

# Inside server, in the location to protect:
location /api/ {
    limit_req zone=per_ip burst=20 nodelay;
    limit_req_status 429;
    proxy_pass http://api_pool;
}
~~~

This limit keys on the IP Nginx perceives and **does not equal** per-user-account quota. When there are proxies in front or multiple Nginx instances, you must determine the real IP accurately and the scope of shared state. You can add <code>allow</code>/<code>deny</code> for internal networks, <code>limit_conn</code> for connection counts, and appropriate authentication mechanisms. Nginx is an additional layer of protection, not a complete anti-attack system for the application on its own.

## 8. Logging and Troubleshooting

To know whether slow requests are caused by Nginx or the backend, collect both HTTP outcomes and upstream processing times.

~~~nginx
# Declare log_format in the http context:
log_format upstream_timing
    '$remote_addr "$request" status=$status '
    'request_time=$request_time '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'upstream_time=$upstream_response_time';

# Placed inside server:
access_log /var/log/nginx/app.access.log upstream_timing;
error_log  /var/log/nginx/app.error.log warn;
~~~

In the log above, <code>$request_time</code> is the time Nginx spent handling the request, while <code>$upstream_response_time</code> reflects the time to receive a response from the upstream (there may be multiple values when retries occur). These two metrics help narrow down the cause, though they do not replace application-level tracing and metrics. Control logging so tokens, cookies, and personal data are not written into logs.

| Symptom | First investigation direction |
| --- | --- |
| **502 Bad Gateway** | Backend refused connection, protocol error, premature close; check error log, IP/port, and backend |
| **504 Gateway Timeout** | Backend did not respond in time or connection issue; check timeouts and slow processing |
| **503 Service Unavailable** | Backend or rate/service rejection configuration; check upstream and limiting policies |
| **404 Not Found** | Wrong location, forwarded URI, <code>root</code>/<code>alias</code>, or application route |
| **403 Forbidden** | File read permissions, directory index, or <code>allow</code>/<code>deny</code> policy |
| **413 Content Too Large** | Request body exceeds configured <code>client_max_body_size</code> |
| **429 Too Many Requests** | Rate limit rejecting requests if <code>limit_req_status 429</code> is set |
| **499 in Nginx access log** | Client closed connection before Nginx finished returning the response; investigate cause, do not blame backend by default |
| HTTP ↔ HTTPS loop | Application misinterprets scheme or proxy chain; check redirects and <code>X-Forwarded-Proto</code> |

Compact verification workflow on a Linux machine running Nginx via systemd:

~~~bash
# Check syntax and configuration references before reload
sudo nginx -t

# Only reload after validation succeeds
sudo systemctl reload nginx

# Simulate domain pointing to local Nginx
curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/api/health

# Check static file path
curl -I --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/static/logo.svg
~~~

The example commands assume the backend is already running, files exist, and domain/port match the HTTP configuration in section 5. If you switched to the HTTPS configuration in section 6, test over port 443 with a valid certificate. On errors, read the corresponding error log, test connecting directly to the backend from the Nginx host, and compare the URI/backend received. Do not increase timeouts before knowing why the upstream is slow.

## 9. Limits, Trade-offs, and Common Misconceptions

1. **Nginx does not automatically fix a slow application.** Caching, keepalive, or load balancing can reduce load in some spots; missing database indexes still cause slowness.
2. **A proxy layer adds configuration surface.** Wrong headers, URIs, timeouts, buffers, or TLS can break the system even when the backend works normally.
3. **Not every request should be cached.** Responses depending on login sessions, access permissions, and recently mutated data require dedicated cache rules.
4. **Putting Nginx in front of a backend does not automatically block direct access.** Firewalls, network policies, and backend listening addresses must still be configured properly.
5. **Nginx does not guarantee high availability by itself.** Backend health, entry-point redundancy, and data dependencies must be addressed in the overall design.
6. **A proxy does not inherently understand user identity.** IP-based rate limiting, application authentication, and per-account quotas are distinct mechanisms.
7. **WebSocket, gRPC, and large uploads need tailored configuration.** Long-lived or streaming requests involve protocol, timeout, and buffering behavior; you cannot assume one short-HTTP config fits every traffic type.

## 10. Thought Exercise

A development team has three components: an admin UI on port 3000, an API on two machines on port 8080, and a static image directory. They want to serve everything under <code>https://app.example.test</code>, while backend ports are reachable only from the internal network.

**Step 1 — Design the paths:** draw a mapping table for <code>/</code> → frontend, <code>/api/</code> → upstream API, and <code>/static/</code> → image directory. Clarify whether the API expects URIs starting with <code>/api/</code> or needs that prefix stripped.

**Step 2 — Select capabilities:** use a virtual host and locations for routing, upstream for the two APIs, TLS termination for HTTPS, and access/error logs for observability. Only add caching once you know which data is public and safe to cache.

**Step 3 — Predict failures:**

- If <code>/api/users</code> returns 404 while calling the backend directly with <code>/users</code> succeeds, inspect the URI rules of <code>proxy_pass</code>.
- If all API paths return 502, check upstream addresses/ports, process status, and network connectivity from the Nginx host.
- If users are redirected repeatedly between HTTP and HTTPS, inspect the TLS termination hop and the scheme information trusted by the backend.

**Step 4 — Verify:** check syntax with <code>nginx -t</code>, reload, test each URL group, inspect access/error logs, and compare the actual request received at the backend with the expected path.

Once completed, learners should be able to answer the core question: **"Where is a request received by Nginx, which rule decides its destination, what shape does the request have when it reaches the backend, and where are errors observed?"** That is the foundation for diving deeper into virtual hosts, upstreams, HTTPS, caching, WebSocket, gRPC, access control, and performance in subsequent lessons.
