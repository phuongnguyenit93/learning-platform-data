# Reusing upstream connections with keepalive and proper headers

## 1. Why should a reverse proxy reuse connections to the backend?

In the **NETWORK_PROXY_NGINX** module, Nginx acts as a web server and reverse proxy in front of backends, covering virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, traffic limiting, logging, and troubleshooting. Every time Nginx opens a new TCP connection to a backend, it can incur connection setup overhead, TLS negotiation if using HTTPS upstream, and socket resource consumption on both ends.

When an API receives thousands of short requests, opening and closing an upstream connection for every single request can cause excessive TCP handshakes, repeated TLS handshakes, many sockets lingering in close-wait states, and unnecessary load on the backend. Nginx can **keep a number of upstream connections that have completed requests in an idle state for reuse** on subsequent requests.

Minimal configuration:

~~~nginx
http {
    upstream app_pool {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;

        keepalive 32;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;

            proxy_pass http://app_pool;
        }
    }
}
~~~

Two parts must work together:

- **keepalive 32** in `upstream`: allows each Nginx worker to keep up to 32 idle upstream connections in the group's cache.
- **proxy_http_version 1.1** and **proxy_set_header Connection ""**: enables the HTTP proxy leg to upstream to use HTTP/1.1 persistent connections without sending the default `Connection: close` header.

Merely declaring **keepalive** while still sending **Connection: close** to the backend prevents connections from being kept open for reuse as intended.

### Learning objectives

After this lesson, you will be able to:

1. Explain the difference between client → Nginx connections and Nginx → upstream connections.
2. Configure upstream keepalive with **keepalive**, **proxy_http_version**, and appropriate headers.
3. Understand that `keepalive` is a per-worker idle connection cache, not a total connection limit.
4. Distinguish HTTP keepalive from TCP `SO_KEEPALIVE`, TLS session resumption, and timeouts.
5. Tune **keepalive_requests**, **keepalive_time**, and **keepalive_timeout** according to version and load.
6. Understand the impact of `keepalive` on **max_conns**, `least_conn`, multiple workers, and backends.
7. Verify reuse via logs/backend connection metrics rather than looking only at `curl -v`.
8. Identify WebSocket, SSE, and gRPC cases that require separate configurations.

## 2. Client connections and upstream connections are two independent hops

A reverse proxy request typically involves two connections:

~~~text
Browser / API client
        |
        | TCP + HTTP(S) connection A
        v
      Nginx
        |
        | TCP + HTTP(S) connection B
        v
   Backend application
~~~

Nginx terminates the client connection on one side, then creates or reuses a separate connection to the upstream on the other side.

| Hop | Connection | Commonly related directives |
| --- | --- | --- |
| Client → Nginx | Client keepalive | `keepalive_timeout`, `keepalive_requests` in HTTP client context |
| Nginx → HTTP upstream | Upstream keepalive cache | `keepalive`, `keepalive_requests`, `keepalive_time`, `keepalive_timeout` in `upstream`; `proxy_http_version`, `proxy_set_header` |
| Nginx → TCP peer | TCP-level keepalive probes | `proxy_socket_keepalive` |
| Nginx → HTTPS upstream | TCP + TLS connection | Upstream keepalive and `proxy_ssl_*` |
| Client → HTTPS Nginx | TLS connection/session | Server-side `ssl_*`, TLS session cache/tickets per configuration |

A client keeping its connection open to Nginx does not mean Nginx also keeps a corresponding connection open to the backend. Likewise, Nginx reusing an upstream connection does not require the client to keep the same HTTP connection open.

**Upstream keepalive** in this lesson refers to the HTTP proxy module with `proxy_pass`. The FastCGI, uwsgi, SCGI, gRPC, and stream modules have their own directives and mechanisms; do not assume all HTTP proxy settings apply verbatim to them.

## 3. TCP handshakes, TLS handshakes, and the cost of new connections

### 3.1. When opening a new TCP connection

A new TCP connection must complete the connection setup process between client and server, typically illustrated as a three-way handshake:

~~~text
Nginx                         Backend
  |                              |
  | -------- SYN --------------> |
  | <----- SYN + ACK ------------ |
  | -------- ACK --------------> |
  |                              |
  | ===== HTTP request =========>|
~~~

When the upstream uses HTTPS, after TCP there is also a TLS handshake to negotiate security parameters and verify certificates as configured.

~~~text
Nginx                         HTTPS backend
  |                              |
  | ===== TCP established =====> |
  | ===== TLS handshake =======> |
  | <==== TLS handshake ======== |
  | ===== HTTP request =========>|
~~~

When a persistent HTTP/1.1 connection is kept open after a response, the next request can travel over the **same TCP/TLS connection** without establishing it from scratch.

### 3.2. Practical benefits

Reusing upstream connections can:

- Reduce the number of TCP handshakes.
- Reduce the number of TLS handshakes for HTTPS upstreams.
- Reduce socket allocation/closure overhead and connection handling on the backend.
- Reduce short-lived connections and ephemeral port pressure on proxy/backend.
- Improve latency for short requests where no prior connection to the backend existed.
- Make traffic between Nginx and the backend steadier when requests arrive continuously.

Actual benefits depend on request rate, connection hold time, backend behavior, TLS, worker count, and configuration. If requests are very long or traffic is sparse, the idle cache may see little reuse; if the backend closes connections early, Nginx still has to open new ones.

### 3.3. Keepalive does not eliminate every handshake

When an idle connection expires, the backend closes the socket, Nginx evicts the connection from cache, or a worker has no matching connection, the next request will need a new connection. Keepalive **reduces new connection openings**, not guaranteeing that new connections will never be opened.

## 4. Configuring upstream keepalive properly

### 4.1. Common HTTP/1.1 configuration pattern

~~~nginx
http {
    upstream orders_backend {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;

        # Maximum idle upstream connections cached per worker.
        keepalive 32;
    }

    server {
        listen 8080;
        server_name orders.example.test;

        location /api/ {
            proxy_http_version 1.1;

            # Remove Connection: close from the request sent to upstream.
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://orders_backend;
        }
    }
}
~~~

Three key parts:

1. **keepalive 32** resides inside the `upstream` block.
2. **proxy_http_version 1.1** resides in the appropriate HTTP proxy context; it sets the HTTP version on the Nginx → upstream leg.
3. **proxy_set_header Connection ""** prevents Nginx from sending the `Connection` header to the upstream. HTTP/1.1 supports persistent connections by default unless asked to close.

### 4.2. Why must Connection be cleared?

Nginx's legacy default for requests sent to upstream is:

~~~nginx
proxy_set_header Connection close;
~~~

The **Connection** header is a hop-by-hop header controlling the connection of the current HTTP hop. If the request sent to the backend includes **Connection: close**, the backend may close the connection after the response, preventing reuse.

For an HTTP/1.1 upstream, configuring:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Connection "";
~~~

strips the `Connection` header from the forwarded request. Persistent connections can then be used according to HTTP/1.1 rules and Nginx's keepalive mechanism.

You do not need to set:

~~~nginx
# Usually unnecessary and not the recommended pattern:
# proxy_set_header Connection "keep-alive";
~~~

HTTP/1.1 already supports persistent connections by default. Clearing the hop-by-hop `Connection` header is cleaner and avoids passing an inappropriate `Connection` value.

### 4.3. proxy_http_version and Nginx version differences

The **proxy_http_version** directive controls the HTTP version used when proxying requests to upstream.

- In older Nginx versions, the default value was **1.0**.
- Starting with **Nginx 1.29.7**, the default was changed to **1.1**.
- Explicitly declaring **proxy_http_version 1.1;** keeps the configuration readable and consistent across deployed Nginx versions.

Do not rely on a development machine's default and assume all production containers/VMs run the same version. Check the actual binary with:

~~~bash
nginx -v
nginx -V
~~~

### 4.4. Host and forwarded headers

A reverse proxy configuration typically needs:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

| Header | Purpose | Notes |
| --- | --- | --- |
| `Host` | Tells the backend which hostname the client requested | `$host` is usually suitable when the backend expects the public hostname; some backends require a different internal host. |
| `X-Real-IP` | Passes the client IP from Nginx's perspective | Requires proper RealIP/trusted proxy config if Nginx sits behind a load balancer. |
| `X-Forwarded-For` | Passes the chain of proxy addresses | Does not authenticate IPs automatically; requires a trust boundary. |
| `X-Forwarded-Proto` | Passes the client-side scheme to Nginx | If TLS terminates at an earlier proxy, normalize according to topology. |
| `Connection` | Hop-by-hop header controlling the connection | For typical HTTP/1.1 upstream keepalive, clear using an empty value. |

**Host** and forwarded headers do not enable keepalive on their own. They carry request context for the application. **Connection ""** is what ensures a close instruction is not sent to the upstream.

One note on inheritance: if any **proxy_set_header** is declared at the `location` level, parent-level **proxy_set_header** directives are not automatically inherited line by line. Place all required headers at the appropriate level to avoid accidentally dropping `Host` or forwarded headers.

## 5. What does keepalive 32 mean?

The directive:

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
    keepalive 32;
}
~~~

**keepalive 32** sets the maximum number of idle connections stored in each worker process's cache for that upstream group.

It does **not** mean:

- Nginx as a whole opens at most 32 connections to the backend.
- Each backend receives at most 32 connections.
- Nginx can process at most 32 concurrent requests.
- 32 active connections are held in the cache.
- Each client is pinned to one connection.
- The backend is forced to keep connections open for any specific duration.

A connection is only kept in the cache when it has **finished its request/response and become idle**, the backend has not closed it, and Nginx can reuse it.

### 5.1. The cache is counted per worker

Suppose:

~~~nginx
worker_processes 4;

http {
    upstream app_pool {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
        keepalive 32;
    }
}
~~~

Each worker has its own idle cache. Assuming all workers fill their caches, the total number of retained idle connections **can reach roughly 4 × 32 = 128** for this upstream group.

| Worker | Idle cache limit |
| --- | ---: |
| Worker 1 | 32 |
| Worker 2 | 32 |
| Worker 3 | 32 |
| Worker 4 | 32 |
| Theoretical total | 128 |

This is the **per-worker maximum idle cache limit**, not the active connection count and not a prediction of actual sockets. Traffic distribution, backend closures, timeouts, and concurrent request volume determine actual numbers.

### 5.2. The keepalive cache is scoped to the upstream group

If an upstream group has multiple servers, the cache holds idle connections to servers within that group. **keepalive 32** does not mean "32 connections per individual server." When idle connections exceed the limit, Nginx closes the least recently used connections according to the cache mechanism.

### 5.3. keepalive does not alter the load-balancing algorithm

~~~nginx
upstream app_pool {
    least_conn;

    server 10.20.1.11:8080;
    server 10.20.1.12:8080;

    keepalive 32;
}
~~~

Here:

- **least_conn** chooses a peer based on active connection counts per the algorithm's rules.
- **keepalive** decides whether to retain idle connections for reuse.

Similarly, keepalive can be combined with default round-robin, **ip_hash**, or **hash** where configuration and modules support it. Keepalive **does not create sticky sessions**; requests are still routed to upstreams according to the active balancing algorithm.

## 6. Three directives governing connection lifecycle in upstream

In addition to **keepalive**, the HTTP upstream module has three directives that manage request counts and lifetime for idle/reused connections.

### 6.1. keepalive_requests

~~~nginx
upstream app_pool {
    keepalive 32;
    keepalive_requests 1000;
}
~~~

**keepalive_requests** sets the maximum number of requests that can be served through one keepalive connection. Once the limit is reached, the connection is closed after processing the final request.

- Common default: **1000**.
- Introduced in **Nginx 1.15.3**.
- Setting it too high can cause per-connection memory usage to grow over time in some cases.
- Setting it too low rotates connections more often and increases handshake overhead.

Do not set an arbitrarily huge value hoping to "never close connections." Intentional connection rotation frees resources and reduces the impact of overly long-lived connections.

### 6.2. keepalive_time

~~~nginx
upstream app_pool {
    keepalive 32;
    keepalive_requests 1000;
    keepalive_time 1h;
}
~~~

**keepalive_time** sets the maximum duration for which a keepalive connection can be used to process requests. After this duration elapses, the connection is closed following the next processed request.

- Default: **1 hour**.
- Available since **Nginx 1.19.10**.
- Not an idle wait timeout between two requests.
- Not the total duration of a single request.
- Not the expiration time of a TLS certificate or TLS session ticket.

This directive limits the lifetime of reused connections. It can be helpful during backend rollouts or when periodic connection rotation is desired.

### 6.3. keepalive_timeout

~~~nginx
upstream app_pool {
    keepalive 32;
    keepalive_requests 1000;
    keepalive_time 1h;
    keepalive_timeout 30s;
}
~~~

**keepalive_timeout** sets the maximum time an idle upstream connection stays in the cache before Nginx closes it.

- Default: **60 seconds**.
- This is connection idle time, not maximum request processing time.
- If the backend closes the connection sooner, Nginx cannot force the backend to keep it open.
- The value needs to be compatible with idle timeouts on the backend, load balancer, or firewalls along the path.

To reduce the chance of Nginx picking up a connection that the backend or a middlebox already closed due to an idle timeout, it is common to consider setting upstream **keepalive_timeout shorter** than the backend/intermediate infrastructure's idle timeout. This reduces risk, though it does not eliminate every race condition: the peer may still close the connection right after Nginx checks it.

### 6.4. Comparing the three directives

| Directive | Controls | Default | Version milestone |
| --- | --- | --- | --- |
| `keepalive_requests` | Maximum requests over one keepalive connection | 1000 | 1.15.3 |
| `keepalive_time` | Maximum time a connection is used to process requests | 1h | 1.19.10 |
| `keepalive_timeout` | Maximum time an idle connection stays in the cache | 60s | Since 1.1.4 |

Version milestones and defaults should be checked against the documentation for the **running binary**. If an older Nginx does not recognize a directive, **nginx -t** will report an error; do not remove directives by guesswork without reviewing the operational objective.

## 7. Complete configuration for an HTTP API behind Nginx

A reference configuration:

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    upstream api_nodes {
        least_conn;

        server 10.20.1.11:8080 max_fails=2 fail_timeout=10s;
        server 10.20.1.12:8080 max_fails=2 fail_timeout=10s;

        keepalive 64;
        keepalive_requests 1000;
        keepalive_time 1h;
        keepalive_timeout 30s;
    }

    log_format upstream_timing
        'client=$remote_addr request="$request" '
        'status=$status upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/api-upstream.log upstream_timing;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;

            proxy_pass http://api_nodes;
        }
    }
}
~~~

Key takeaways:

- Two backends sit in one upstream group and are selected using **least_conn**.
- **keepalive 64** is the maximum idle connections cached per worker.
- Headers are sent to the backend to convey hostname and client context.
- **proxy_http_version 1.1** and **Connection ""** allow persistent connections on the upstream hop.
- Timeouts govern communication phases and do not replace keepalive timeouts.
- Logs provide upstream addresses and timings for investigation.

The example uses illustrative private addresses. In production, replace them with real backend endpoints, verify firewalls, routing, health, authentication, and log write permissions. Do not copy **64**, timeouts, or worker counts without measuring load.

## 8. The backend must also support persistent connections

Nginx cannot keep a connection alive if the backend actively closes it or if the response protocol fails to signal proper message boundaries.

### 8.1. HTTP/1.1 persistence

HTTP/1.1 supports persistent connections by default unless either side requests closure. The backend must:

- Not send **Connection: close** if the connection should continue to be reused.
- Return responses with valid framing, typically via **Content-Length** or chunked transfer encoding.
- Read and process the full request body before reusing the connection.
- Not allow a failed request to leave the parser out of sync for the next request.
- Have an idle timeout aligned with Nginx.

If the backend uses HTTP/1.0 or the framework closes connections after every response, Nginx's keepalive pool will not be able to retain connections for reuse.

### 8.2. Backend connection closure is not always an error

A server may close a connection because:

- Its idle timeout expired.
- The per-connection request limit was reached.
- A graceful restart/deploy is occurring.
- A protocol error occurred or the server actively declined reuse.
- A network middlebox closed the socket.

Nginx needs to open a new connection when no usable connection remains in the cache. That is normal behavior and does not automatically mean the keepalive configuration is wrong.

### 8.3. Coordinate idle timeouts on both sides

Example:

~~~text
Nginx upstream keepalive_timeout: 20s
Backend idle timeout:             30s
Load balancer idle timeout:       25s
~~~

Setting Nginx shorter than downstream idle timeouts can let Nginx proactively close connections before the backend or middlebox closes them. However, network devices may have varying timeouts or connections can reset unexpectedly. Measure via logs and testing rather than treating illustrative numbers as universal rules.

## 9. keepalive and max_conns: which limit is being counted?

A common misconception is thinking:

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080 max_conns=20;
    keepalive 20;
}
~~~

means the backend has at most 20 TCP connections. In reality, the two directives differ:

- **max_conns** limits the number of active connections to an upstream server within its applicable scope.
- **keepalive** limits the number of cached idle connections for the upstream group per worker.

With a shared memory zone, active connection state and **max_conns** limits can be coordinated across workers. Even so, with idle keepalive connections across multiple workers, **total active + idle TCP connections can exceed max_conns**.

Example:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;

        server 10.20.1.11:8080 max_conns=20;
        server 10.20.1.12:8080 max_conns=20;

        keepalive 32;
    }
}
~~~

Do not interpret **max_conns=20** and **keepalive 32** as a total socket cap of 20 or 32. To protect backends, monitor active/idle connections, limits on the backend/load balancer, and capacity planning.

### 9.1. Keepalive does not make least_conn see CPU

**least_conn** uses active connection counts; it does not directly measure CPU, RAM, database query count, or request complexity. Idle connections in the cache are not active requests being processed.

If backend A takes 10 ms per request while backend B takes 30 seconds, counting only request rate may not reflect load. Keepalive reduces connection setup overhead, while the load-balancing algorithm still uses its own criteria.

### 9.2. Multiple workers increase total sockets

If Nginx has 8 workers and **keepalive 32**, the theoretical maximum idle cache can reach 256 connections in the upstream group. If the backend also holds connections from other Nginx instances, actual socket counts are even higher.

Do not set overly large idle caches for every upstream if the backend has low file descriptor or connection limits. Calculate the total as **workers × instances × upstream groups**, then verify with metrics.

## 10. keepalive differs from TCP SO_KEEPALIVE

Both terms contain "keepalive" but serve two different purposes.

### 10.1. HTTP upstream keepalive

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080;
    keepalive 32;
}

location / {
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_pass http://app_pool;
}
~~~

Nginx keeps HTTP connections that have completed requests in an idle state to reuse for future requests. This is **connection reuse at the HTTP application layer**.

### 10.2. TCP SO_KEEPALIVE

~~~nginx
location / {
    proxy_socket_keepalive on;
    proxy_pass http://app_pool;
}
~~~

**proxy_socket_keepalive on;** enables the **SO_KEEPALIVE** option on the outbound TCP socket to the upstream. The operating system can send TCP keepalive probes to check whether an idle TCP connection is still alive according to system timers.

It:

- Does not create a cache of HTTP idle connections.
- Does not neutralize **Connection: close**.
- Does not replace **keepalive 32**.
- Is not a business heartbeat or HTTP health check.
- Does not determine whether the backend is processing requests properly.

TCP keepalive probe timing and retry counts are typically governed by the OS kernel. Enabling this directive does not mean Nginx sends probes after a few seconds of your choosing.

### 10.3. Comparison table

| Mechanism | Layer | Goal |
| --- | --- | --- |
| upstream `keepalive` | HTTP upstream | Reuse connections that have completed requests. |
| `proxy_http_version 1.1` + empty `Connection` | HTTP | Allow persistence on the proxy hop. |
| `proxy_socket_keepalive on` | TCP | Enable OS `SO_KEEPALIVE`/probes on the socket. |
| `keepalive_timeout` in `upstream` | HTTP upstream cache | Close idle connections after the specified time. |
| `keepalive_timeout` in `server`/`http` | Client → Nginx | Wait time for idle client connections. |
| TLS session resumption | TLS | Reduce handshake cost for a new TLS connection when supported. |

Do not use **proxy_socket_keepalive** as a fix when Nginx fails to reuse HTTP connections. First check upstream keepalive and HTTP headers.

## 11. TLS upstream: connection reuse vs. TLS session resumption

If Nginx connects to the backend over HTTPS:

~~~nginx
http {
    upstream secure_api {
        server api.internal.example:8443;
        keepalive 32;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.example;

            proxy_ssl_verify on;
            proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

            proxy_pass https://secure_api;
        }
    }
}
~~~

An upstream keepalive connection can reuse the **same established TCP connection and TLS connection**, avoiding starting a new TLS handshake for subsequent requests on that connection.

Distinguish:

- **Connection reuse:** keeping an open connection and continuing to use it.
- **TLS session resumption:** opening a new TLS connection while abbreviating the handshake via session/ticket if client and server support it.
- **TLS certificate verification:** still required to verify backend identity when establishing the connection; keepalive does not make an invalid certificate valid.

The group name **secure_api** differs from the hostname in the certificate. Therefore, configure SNI, verification name, and CA trust properly. Do not disable **proxy_ssl_verify** to "speed up keepalive."

## 12. Cases requiring separate mechanisms: WebSocket, SSE, and gRPC

### 12.1. WebSocket

WebSocket starts with an HTTP Upgrade and then becomes a long-lived bidirectional connection:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    upstream ws_pool {
        server 10.20.1.11:9000;
        server 10.20.1.12:9000;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_read_timeout 1h;
            proxy_pass http://ws_pool;
        }
    }
}
~~~

Here **Connection: upgrade** is part of the WebSocket handshake and must not be replaced by **Connection ""** as in normal HTTP requests. After Upgrade succeeds, the active connection is not an idle connection in the upstream keepalive cache.

**Do not apply typical HTTP keepalive settings to a WebSocket location and wipe the Connection header**, as that can break the Upgrade handshake.

### 12.2. Server-Sent Events (SSE)

SSE is a streaming HTTP response from backend to client. A connection transmitting events is active, not an idle connection waiting for reuse.

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_pass http://events_pool;
}
~~~

**proxy_buffering off** relates to response buffering, not upstream keepalive. When the stream finishes, the connection can be handled under HTTP rules and may be reused if persistence conditions are met; while the stream is open, it does not reside in the idle cache.

### 12.3. gRPC

gRPC uses HTTP/2 and has its own module and directives such as **grpc_pass**. Do not assume **proxy_http_version 1.1** or **proxy_set_header Connection ""** from HTTP proxy is how you configure a gRPC upstream.

**proxy_socket_keepalive** is also a TCP-level socket option that can relate to long-lived TCP connections, but it is not HTTP/2 stream keepalive or gRPC health checking. For gRPC, use the gRPC module configuration, deadlines, client/server keepalive/health policies, and the corresponding version's documentation.

## 13. Keepalive and timeouts: do not confuse idle timeout with processing time

Different timeouts govern different stages.

| Directive | Scope | Meaning |
| --- | --- | --- |
| `keepalive_timeout` in `upstream` | Nginx → upstream | Duration an idle connection is kept in cache. |
| `keepalive_time` in `upstream` | Nginx → upstream | Maximum age a connection is used to process requests before closing after the next request. |
| `keepalive_requests` in `upstream` | Nginx → upstream | Maximum requests over one connection. |
| `proxy_connect_timeout` | Nginx → upstream | Wait time to establish a connection. |
| `proxy_send_timeout` | Nginx → upstream | Wait interval between request writes to upstream. |
| `proxy_read_timeout` | Upstream → Nginx | Wait interval between response reads from upstream. |
| `client_body_timeout` | Client → Nginx | Wait interval between request body reads from client. |
| `keepalive_timeout` in `http`/`server` | Client → Nginx | Wait time for idle client connections. |

**proxy_read_timeout** is not the total time limit for a backend to process a request. It is the wait interval between successive reads; if the backend keeps sending data periodically, a streaming response can last longer than this value.

Example:

~~~nginx
upstream api_pool {
    server 10.20.1.11:8080;
    keepalive 32;
    keepalive_timeout 20s;
}

location /api/ {
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;

    proxy_pass http://api_pool;
}
~~~

**keepalive_timeout 20s** does not mean a request is allowed at most 20 seconds to process. It is how long Nginx retains the connection after it becomes idle.

## 14. Logging and observing connection reuse

### 14.1. Logging upstream timings

~~~nginx
http {
    log_format upstream_keepalive
        'client=$remote_addr request="$request" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/upstream-keepalive.log upstream_keepalive;
}
~~~

Useful variables:

| Variable | Meaning |
| --- | --- |
| `$upstream_addr` | Upstream address(es) attempted/selected; may contain multiple values if retried. |
| `$upstream_status` | HTTP status of the upstream per attempt. |
| `$upstream_connect_time` | Time spent establishing the upstream connection. |
| `$upstream_header_time` | Time to receive response headers from upstream. |
| `$upstream_response_time` | Time to receive the upstream response. |
| `$request_time` | Overall request processing time in Nginx. |

When a connection is reused, connect time may be tiny or represented differently depending on the situation and version. **Do not use `$upstream_connect_time` alone to conclusively claim a request reused a connection**.

### 14.2. The backend should log connection ID or remote port

A good verification method is having the backend log:

~~~text
timestamp
request path
remote address
remote source port
connection ID
request sequence on connection
response status
~~~

If consecutive requests arrive from the same Nginx source port and the backend records them on the same connection, that is better evidence of reuse than looking only at client-side `curl -v`.

With HTTP/1.1, multiple requests can traverse the same TCP connection sequentially. If the backend supports another concurrent protocol or multiple connections, identification should match the protocol.

### 14.3. Inspecting sockets on the backend host

On Linux, you can inspect existing TCP connections:

~~~bash
# List established TCP sockets.
sudo ss -tnp state established

# View socket and process info according to current permissions.
sudo ss -tnp
~~~

Filter by the backend's address/port in the actual environment to observe connections from Nginx. Open socket counts alone do not reveal which sockets are idle in cache vs. actively serving requests; combine them with application logs and request timestamps.

### 14.4. curl -v only observes the client → Nginx hop

~~~bash
curl -v http://127.0.0.1:8080/api/health
~~~

Lines such as **Connection #0 left intact** refer to the connection between curl and Nginx. They **do not prove** Nginx reused a connection to the backend. To measure upstream reuse, use logs or metrics on the backend, Nginx, and the OS.

## 15. Common errors and troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Nginx still opens a new connection per request | Missing `keepalive`, wrong context, or `Connection: close` still sent | Check `upstream`, `proxy_http_version`, `proxy_set_header Connection`. |
| `keepalive 32` does not reduce sockets as expected | Sparse requests, backend closes connections, different workers, or short idle timeout | Check remote port, backend close logs, and per-worker cache. |
| Backend logs `Connection: close` | Nginx sends `close` header or configuration/backend forces closure | Check received headers and response headers. |
| Backend returns errors after reusing a connection | Backend/middlebox closed the idle socket, race condition, or misaligned keepalive timeout | Compare idle timeouts on both sides, reset/close logs, try shorter timeout. |
| `nginx -t` reports `unknown directive keepalive_time` | Older Nginx version does not support the directive | Check `nginx -v`, `nginx -V`, and version-specific docs. |
| HTTP/1.1 enabled yet no reuse | `Connection: close` still present, backend not persistent, or invalid response framing | Check request/response headers and backend connection logs. |
| Total sockets exceed `max_conns` | Idle keepalive, multiple workers/instances; confusing active with total connections | Count active and idle separately; check shared zone and workers. |
| Increasing `keepalive` leaves backend with too many idle connections | Per-worker cache too large and many Nginx instances | Multiply `workers × instances × cache`; lower `keepalive` and monitor. |
| 502 after an idle period | Upstream or middlebox closed connection before Nginx reused it | Check error log, idle timeouts, stale connections, and backend. |
| WebSocket handshake fails | Deleted `Connection` or missing `Upgrade` headers | Use dedicated `Upgrade`/`Connection` config for WebSocket. |
| SSE does not deliver events immediately | Response buffering or unsuitable `proxy_read_timeout` | Check `proxy_buffering`, heartbeats, and timeouts. |
| gRPC errors after copying HTTP proxy config | Wrong module/directives or HTTP version | Use `grpc_pass` and corresponding gRPC configuration. |
| `curl -v` shows client keepalive, yet backend still opens new sockets | Observing the wrong hop (client → Nginx) | Check remote port/connection ID on the backend. |
| Latency does not improve despite keepalive | Backend/DB/CPU cost dominates or traffic cannot be reused | Measure connect time, TLS handshakes, p95/p99, and backend metrics. |

### Diagnostic workflow

1. Identify which upstream group Nginx is proxying to.
2. Verify **keepalive** is inside the right upstream group.
3. Confirm **proxy_http_version 1.1** on the HTTP proxy location.
4. Confirm **proxy_set_header Connection ""** is not overridden by a lower-level config.
5. Check whether the backend response has **Connection: close** and valid body framing.
6. Compare idle timeouts across Nginx, backend, and load balancer.
7. Count worker processes and estimate maximum idle cache size.
8. Cross-check **max_conns**, shared zone, and actual socket counts.
9. Use backend connection logs to confirm reuse.
10. Check whether WebSocket/SSE/gRPC routes have dedicated mechanisms or had standard HTTP configs applied.

## 16. Lab: proving Nginx reuses HTTP upstream connections

This lab uses an Nginx reverse proxy and an HTTP backend capable of logging **remote port/connection ID**. The goal is to observe multiple requests from Nginx to the backend traversing the same TCP connection.

### 16.1. Lab diagram

~~~text
Client (curl or HTTP test client)
       |
       | HTTP/1.1
       v
Nginx :8080
       |
       | HTTP/1.1 persistent
       v
Backend :3000
       |
       +-- Log remote source port
       +-- Log connection ID / request sequence
~~~

Assuming the lab backend supports HTTP/1.1 persistent connections, returns valid response framing, and **does not send `Connection: close`**. If the backend closes after every response, Nginx cannot reuse connections even with valid keepalive settings.

### 16.2. Nginx configuration

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format keepalive_lab
        'request="$request" status=$status '
        'upstream="$upstream_addr" '
        'connect="$upstream_connect_time" '
        'response="$upstream_response_time"';

    upstream backend_lab {
        server 127.0.0.1:3000;

        keepalive 16;
        keepalive_requests 100;
        keepalive_time 10m;
        keepalive_timeout 20s;
    }

    server {
        listen 127.0.0.1:8080;
        server_name keepalive.lab.test;

        access_log /var/log/nginx/keepalive-lab.log keepalive_lab;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;

            proxy_connect_timeout 3s;
            proxy_read_timeout 10s;

            proxy_pass http://backend_lab;
        }
    }
}
~~~

Values in the lab are kept small for easier observation. **keepalive_requests 100** and **keepalive_time 10m** are test values, not production recommendations. If your binary does not support **keepalive_time**, check the version and omit that directive only in the lab config—never modify production configs blindly.

### 16.3. Validating and loading configuration

~~~bash
# Validate configuration.
sudo nginx -t

# View effective configuration if needed.
sudo nginx -T

# Reload only in the lab environment.
sudo nginx -s reload
~~~

Do not run reload on a user-facing production service just to practice. In containers, commands and log paths may differ.

### 16.4. Sending multiple requests over the same client connection

Use an HTTP/1.1 test client capable of sending **multiple sequential requests over the same connection to Nginx**. Send multiple requests to `/health` or an echo endpoint. Do not run separate curl invocations and assume they share a client connection.

An example curl request to verify the response:

~~~bash
curl -v --http1.1 \
  -H 'Host: keepalive.lab.test' \
  http://127.0.0.1:8080/health
~~~

The command above observes the curl → Nginx connection. To prove **Nginx → backend** reuse, the backend needs to log remote port/connection ID across multiple requests.

### 16.5. Observing the backend and Nginx

Record:

- Number of new TCP connections accepted by the backend.
- Remote source port seen by the backend from Nginx.
- Number of requests processed per connection.
- Number of idle connections remaining after requests complete.
- When the backend or Nginx closes connections.
- Nginx logs including upstream address, status, and connect time.

**Expected result:** when multiple requests hit the same worker and the backend does not close the connection, subsequent requests can reuse the same remote source port/connection ID. Not every single request is guaranteed to use the same connection: other workers have separate caches, requests may land on different workers, and connections can expire.

### 16.6. Properly disabling keepalive for comparison

In a separate lab run, change `upstream`:

~~~nginx
upstream backend_lab {
    server 127.0.0.1:3000;
}
~~~

and the proxy configuration:

~~~nginx
location / {
    # Connection close causes the backend to close after the response.
    proxy_http_version 1.1;
    proxy_set_header Connection close;

    proxy_pass http://backend_lab;
}
~~~

After **nginx -t** and reloading the lab, send the same volume of requests. The backend will typically record significantly more new connections than in the reuse configuration.

This is a control test. **Do not deploy `Connection close` in production configs just to simplify things**, because it eliminates the benefits of upstream keepalive.

### 16.7. Testing idle timeouts and backend-initiated closure

If the backend allows configuring its idle timeout in the lab:

1. Set the backend idle timeout longer than Nginx's.
2. Send a request, wait while idle, send another request.
3. Observe the same remote port reused if the connection is still alive.
4. Reverse it: set the backend idle timeout shorter than Nginx's.
5. Wait for the backend to close the connection, send a new request, and observe Nginx opening another connection or handling a connection error depending on timing.

Do not assume Nginx can always detect a socket closed by a middlebox before writing the next request. Monitor the error log and test against a reproducible lab backend.

## 17. Exercises and self-check questions

### Exercise 1. Fixing a config missing headers

Given the configuration:

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080;
    keepalive 32;
}

location /api/ {
    proxy_pass http://app_pool;
}
~~~

Explain why adding only **keepalive 32** is not enough. Rewrite the location with **proxy_http_version 1.1**, **proxy_set_header Connection ""**, and appropriate Host/forwarded headers.

### Exercise 2. Calculating per-worker idle cache

Nginx has **6 workers**, and one upstream group sets **keepalive 24**.

1. What is the theoretical maximum idle cache for the whole instance?
2. If only one worker receives traffic, do other workers automatically share its idle cache?
3. If there are three identical Nginx pods, how does the theoretical maximum idle cache change?
4. Why should that result not be treated as a limit on total TCP sockets to the backend?

### Exercise 3. Distinguishing three timeouts

A configuration has:

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080;
    keepalive 32;
    keepalive_timeout 20s;
    keepalive_time 1h;
    keepalive_requests 1000;
}
~~~

Explain:

- When is a connection closed due to **keepalive_timeout**?
- When is a connection rotated due to **keepalive_time**?
- When does a connection close after **keepalive_requests**?
- Why should you not simply raise all of them to huge values?

### Exercise 4. max_conns and keepalive

An upstream uses **max_conns=20**, has a shared zone and four workers, each with **keepalive 32**. Why can the backend still see more than 20 total TCP sockets? Distinguish active connections from idle keepalive connections.

### Exercise 5. Backend closes connections early

Nginx keeps idle connections for 60 seconds, while the backend keeps them for only 15 seconds. After waiting 20 seconds, Nginx attempts to reuse an old connection. Explain the possible outcomes and propose timeout adjustments, logging, and testing. Why does setting Nginx shorter than the backend reduce risk without giving an absolute guarantee?

### Exercise 6. HTTP keepalive and TCP keepalive

A colleague enabled **proxy_socket_keepalive on;** yet still sees each request creating a new TCP connection. Explain why TCP `SO_KEEPALIVE` does not replace upstream keepalive. Write the configuration required for HTTP/1.1 connection reuse.

### Exercise 7. TLS upstream

Nginx proxies to an HTTPS backend. Explain the benefit of reusing the same TLS connection, compared with TLS session resumption. Write a configuration with **proxy_ssl_server_name**, **proxy_ssl_name**, **proxy_ssl_verify**, and CA trust suitable when the backend uses a certificate for an internal hostname.

### Exercise 8. WebSocket

A WebSocket location is configured as:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Connection "";
proxy_pass http://ws_pool;
~~~

Why can this configuration cause the Upgrade handshake to fail? Write an appropriate **map**, **Upgrade**, and **Connection** configuration for WebSocket, and explain why an open connection does not sit in the idle keepalive cache.

### Self-check questions

1. Where is **keepalive 32** placed, and which kind of connection does it count?
2. Why use **proxy_http_version 1.1** and **proxy_set_header Connection ""** in the common HTTP/1.1 pattern?
3. Is `Connection` an end-to-end header or a hop-by-hop header?
4. Does **keepalive 32** limit total active connections to the backend?
5. Is the idle cache shared across workers or does each worker have its own cache?
6. How do **keepalive_requests**, **keepalive_time**, and **keepalive_timeout** differ?
7. Is **proxy_read_timeout** the idle timeout of the upstream keepalive cache?
8. Does **proxy_socket_keepalive on** reuse HTTP connections?
9. Why does curl reporting "Connection #0 left intact" not prove upstream reuse?
10. How can a backend prevent Nginx from reusing connections?
11. Why can total TCP sockets exceed **max_conns**?
12. Are open WebSocket and SSE connections counted as idle connections in the cache?
13. How does upstream HTTPS keepalive differ from TLS session resumption?
14. With multiple upstream servers, does **keepalive 32** mean 32 idle connections per server?
15. Why should Nginx's idle timeout be aligned with backend and load balancer timeouts?

## 18. Key takeaways

- **Upstream keepalive** is a cache of idle HTTP connections that have completed requests, maintained for reuse between Nginx and the backend.
- With HTTP/1.1, the common configuration pattern requires **keepalive in upstream**, **proxy_http_version 1.1**, and **proxy_set_header Connection ""**. Having only the `keepalive` directive while still sending **Connection: close** defeats the goal.
- **keepalive 32 is the maximum number of idle connections cached per worker**, not a limit on total active connections or total TCP sockets per instance.
- **keepalive_requests** limits requests per connection; **keepalive_time** limits how long a connection is used to process requests; **keepalive_timeout** limits how long an idle connection remains in the cache.
- **max_conns** and **keepalive** count different states. Idle connections, multiple workers, and multiple Nginx instances can push total sockets above `max_conns`.
- HTTP keepalive differs from **TCP SO_KEEPALIVE**, client keepalive, and TLS session resumption. Each mechanism operates at its own layer with its own purpose.
- The backend must support persistent HTTP/1.1, proper response framing, and not actively close connections after each response. Timeouts on both ends must be coordinated.
- WebSocket, SSE, and gRPC have their own stream/connection lifecycles; do not blindly apply standard HTTP keepalive settings.
- Verify reuse via **backend connection IDs/remote ports**, socket metrics, upstream logs, and load tests; do not rely solely on `curl -v`.

### Official references

- Nginx HTTP upstream module — `keepalive`, `keepalive_requests`, `keepalive_time`, `keepalive_timeout`, `max_conns`: https://nginx.org/en/docs/http/ngx_http_upstream_module.html
- Nginx HTTP proxy module — `proxy_http_version`, `proxy_set_header`, `proxy_socket_keepalive`: https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — HTTP proxying and connection handling: https://nginx.org/en/docs/http/ngx_http_proxy_module.html

In real deployments, verify the running Nginx version, backend HTTP capabilities, and idle timeouts of intermediate load balancers/firewalls. Do not copy worker counts, cache sizes, or timeouts verbatim from examples into production without measuring resources and traffic.
