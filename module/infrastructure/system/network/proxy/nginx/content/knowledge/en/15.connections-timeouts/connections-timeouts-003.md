# Connection lifetime and request count limits

## 1. Problem: a single connection can serve many requests

Nginx typically keeps an HTTP connection open after returning a response so the client can send the next request without establishing a new TCP/TLS connection. This mechanism is called **HTTP keep-alive** or persistent connections. It reduces handshake overhead, lowers latency, and helps when browsers/API clients send multiple requests to the same hostname.

However, keeping connections open too long can increase idle sockets and file descriptors; closing too early forces clients to reconnect and perform TLS handshakes frequently. A connection should also not serve an unlimited number of requests if resources need to be rotated or new backends deployed.

With a reverse proxy, Nginx manages two independent connection hops:

~~~text
Browser / API client
       │
       │ Client -> Nginx
       │ keepalive_timeout
       │ keepalive_requests
       │ keepalive_time
       ▼
     Nginx
       │
       │ Nginx -> upstream
       │ keepalive pool
       │ keepalive_timeout / requests / time
       ▼
Backend service
~~~

Client-side limits do not automatically apply to Nginx → backend connections. A client may keep its connection to Nginx open for 60 seconds while idle, whereas Nginx keeps idle connections to the backend for 20 seconds. A request received on a client connection can be forwarded over a different upstream connection.

This lesson belongs to the **Connections and timeouts** chapter of the **NETWORK_PROXY_NGINX** module, tied to practical Nginx usage as a web server and reverse proxy in front of virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. Keep-alive also affects WebSocket, gRPC, caching, rate limits, logging, and backend error diagnostics.

**Learning objectives:**

1. Distinguish idle time, maximum lifetime, and maximum request count on a keep-alive connection.
2. Configure `keepalive_timeout`, `keepalive_requests`, and `keepalive_time` on the client side.
3. Enable Nginx → upstream connection reuse with `keepalive` and understand pool limits.
4. Distinguish keep-alive from `worker_connections`, `limit_conn`, and TCP keepalive.
5. Estimate connection/file descriptor demand and recognize signs of overload.
6. Test connection reuse, HTTP/2, timeouts, and connection closure using curl, logs, and metrics.

## 2. Three different limits on a keep-alive connection

| Directive | What does it limit? | Question it answers |
|---|---|---|
| `keepalive_timeout` | Duration an idle connection is kept open | After a response, how long does Nginx wait if the client sends no new request? |
| `keepalive_requests` | Number of requests processed over one connection | At most how many requests can one connection serve? |
| `keepalive_time` | Maximum time a connection is used to process requests | How long can a connection keep being reused before retirement? |

Example:

~~~nginx
keepalive_timeout 65s;
keepalive_requests 1000;
keepalive_time 1h;
~~~

- If the client sends no new request within the idle timeout, Nginx can close the connection after 65 seconds.
- If the connection has served up to the 1000-request limit, Nginx closes the connection after processing the request that hits the limit per the directive's rules.
- If the connection has been in use up to the 1-hour lifetime, Nginx closes it after the next applicable request finishes; this is not a timer that cuts off an in-flight request.

**None of these three directives is a total deadline for a single request.** Long uploads or long responses are still governed by separate read/write timeouts. Distinguish connection lifecycle from request processing time.

## 3. Client → Nginx keepalive_timeout

### 3.1. Function

In `http`, `server`, or `location` context:

~~~nginx
keepalive_timeout 65s;
~~~

`keepalive_timeout` specifies how long Nginx keeps an idle client connection open after completing a request. A common default is 75 seconds; check the documentation for your exact version and actual configuration.

~~~text
Client                         Nginx
   │ GET /a                       │
   ├─────────────────────────────>│
   │ 200 OK                       │
   │<─────────────────────────────┤
   │                              │
   │       Connection idle        │
   │<============================>│
   │                              │
   │ GET /b before timeout        │
   ├─────────────────────────────>│
   │ 200 OK                       │
   │<─────────────────────────────┤
   │                              │
   │ Idle too long                │
   │<──────── connection close ───┤
~~~

If the next request arrives before the connection hits its idle timeout, the connection can be reused. If the client sends no new request within the configured period, Nginx closes the connection.

### 3.2. Second parameter and the Keep-Alive header

You can configure:

~~~nginx
keepalive_timeout 65s 60s;
~~~

- The first value is how long Nginx keeps the connection idle on the server side.
- The second value controls the timeout value advertised in the `Keep-Alive: timeout=...` response header when that header is sent.

The value advertised to the client should be shorter than or equal to the duration the server intends to keep the connection open, accounting for operational conditions. The `Keep-Alive` header is only an informational hint to the peer; it does not guarantee intermediate proxies will keep the connection open until that exact time.

### 3.3. When to increase or decrease?

**Keeping longer** can help when browsers load many assets from the same hostname, API clients send bursts of sequential requests, or TLS handshakes are costly. **Keeping shorter** can help when many clients open connections without sending follow-up requests, a load balancer has a shorter idle timeout, or the system needs frequent connection rotation.

Setting it too short increases TCP/TLS handshakes and latency. Setting it too long can leave many idle sockets open, especially with many inactive clients.

### 3.4. Value 0

~~~nginx
keepalive_timeout 0;
~~~

A value of `0` disables keeping client connections open in HTTP keep-alive state after a response; clients generally have to open a new connection for the next request. This is not a generic fix for all connection errors. If you only want to limit idle duration, pick an appropriate interval rather than disabling connection reuse.

## 4. keepalive_requests: limiting requests per connection

### 4.1. Function

~~~nginx
keepalive_requests 1000;
~~~

This directive sets the maximum number of requests that can be served through one keep-alive connection. A common default in modern versions is 1000; verify against the documentation of the exact Nginx version in use.

Once the threshold is reached, Nginx closes the connection after processing the corresponding request per the directive's rules. The client can open a new connection for the next request.

~~~text
Connection A
  Request 1
  Request 2
  ...
  Request 1000
      │
      └── Nginx retires connection A

Connection B
  Request 1001
  Request 1002
  ...
~~~

### 4.2. Why not set a huge number?

A long-lived keep-alive connection can retain associated resources and state inside the worker. Request limits allow connections to be rotated periodically. Setting it too high can cause per-connection memory usage to grow; setting it too low forces clients to open new connections frequently and loses keep-alive benefits.

For example, `keepalive_requests 1;` essentially eliminates HTTP connection reuse benefits for sequential requests.

### 4.3. This is a request count, not a rate

`keepalive_requests 1000` does not mean 1000 requests per second, 1000 MiB of data, 1000 concurrent requests, or 1000 requests per user. It limits **the number of requests on a single connection**.

One connection can process many small requests or requests with large bodies. This directive does not replace `client_max_body_size`, rate limiting, or concurrency limits.

## 5. keepalive_time: maximum connection lifetime

### 5.1. Differs from idle timeout

~~~nginx
keepalive_time 1h;
~~~

`keepalive_time` limits the maximum duration during which requests can be processed through one keep-alive connection. Once that duration passes, the connection is closed after processing the next applicable request.

- `keepalive_timeout` measures idle time after processing a request.
- `keepalive_time` limits connection usage lifetime measured by elapsed time.
- `keepalive_requests` limits request count on the connection.

~~~text
10:00  Connection A begins being used
10:05  Request 1 finishes
10:10  Request 2 finishes
...
11:00  Connection reaches keepalive_time
11:02  Next request finishes; connection is retired
       Client opens a new connection when needed
~~~

This is an illustrative diagram, not a rule that terminates an active request at exactly 11:00. The directive lets the request finish and then closes the connection according to Nginx's mechanism.

### 5.2. Why limit lifetime?

This limit rotates connections, avoids holding one socket indefinitely, and helps roll out backend/certificate/policy changes gradually over time. However, it does not perform health checks, check new certificates on an already open TLS session, or migrate connections to new backends. An established connection stays with its original peer until closed.

### 5.3. Check version support

`keepalive_time` requires a compatible Nginx version; do not assume an older installation includes this directive.

~~~bash
nginx -v
nginx -V
~~~

Check the documentation for the deployed binary and run `nginx -t`. If your Nginx version does not recognize the directive, do not replace it with `keepalive_timeout` because the two do not share the same semantics.

## 6. Upstream keepalive: reusing Nginx → backend connections

### 6.1. Enabling the upstream idle pool

To reuse HTTP upstream connections, configure an `upstream` group with `keepalive` and matching HTTP proxy settings.

~~~nginx
upstream app_backend {
    server 10.20.0.11:9000;
    server 10.20.0.12:9000;

    keepalive 32;
}

server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

`keepalive 32` creates a cache of up to 32 **idle** upstream connections in each worker process for this upstream group. It does not limit total active connections to the backend.

For HTTP/1.1 connection reuse to work as expected, avoid sending `Connection: close` to the upstream. Common pair of settings:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Connection "";
~~~

Some newer Nginx versions changed the default `proxy_http_version`; declaring it explicitly makes the configuration clearer and more compatible across deployed versions. If a location requires WebSocket Upgrade, use a dedicated Upgrade/Connection config instead of blindly clearing the header.

### 6.2. keepalive 32 is not a limit of 32 total connections

The directive `keepalive 32` means Nginx keeps at most 32 **idle connections in each worker's cache** for the upstream group. Under high load, a worker can still open more than 32 active connections; when requests finish, some connections can be placed into the cache if space remains.

If Nginx has 4 workers, the cached idle connection count can theoretically reach around 4 × 32 = 128 for that upstream group, in addition to active connections and other limits. This is only a per-worker and per-pool estimate, not a hard cap on total backend sockets.

When the idle pool is full, the least recently used idle connection can be closed to make room. Active connections are not closed simply because the idle cache limit is reached.

### 6.3. Upstream keepalive does not replace load balancing

Nginx still picks upstream peers according to the configured algorithm, such as round-robin or `least_conn`. The keepalive pool helps reuse sockets to the chosen peer; it does not create sticky sessions or guarantee that subsequent requests from the same client go to the same backend.

If the application requires session affinity, use an appropriate load-balancing policy. Do not rely on connection reuse to route subsequent requests to the right node for business logic.

## 7. Upstream keepalive limits

Inside an `upstream` block, you can configure:

~~~nginx
upstream app_backend {
    server 10.20.0.11:9000;
    server 10.20.0.12:9000;

    keepalive 32;
    keepalive_requests 500;
    keepalive_time 30m;
    keepalive_timeout 20s;
}
~~~

| Directive in upstream | Meaning |
|---|---|
| `keepalive 32` | Maximum idle connections cached per worker |
| `keepalive_requests 500` | Maximum requests served over one upstream keepalive connection |
| `keepalive_time 30m` | Maximum time a connection is used to process requests before retirement |
| `keepalive_timeout 20s` | Duration an idle upstream connection is kept in the cache |

Directives with the same name in `http`/`server` and in `upstream` apply to **two different hops**. Default values and version support depend on the Nginx release; check the documentation for the exact binary before deploying.

### 7.1. Aligning idle timeouts with the backend

Suppose the backend or a downstream load balancer closes idle connections after 30 seconds. If Nginx keeps idle connections cached for 60 seconds, this can happen:

~~~text
Nginx                         Backend
  │ connection idle             │
  │<===========================>│
  │                             │
  │                     closes socket after 30s
  │<──────── TCP close/reset ───X
  │
  │ Nginx still has the stale cache entry
  │ next request picks that connection
  ├──────── writes request ────>X
  │
  └── connection error / retry per policy
~~~

One configuration approach is setting Nginx's idle timeout shorter than the backend/LB timeout with a safety margin:

~~~nginx
upstream app_backend {
    server 10.20.0.11:9000;
    keepalive 32;
    keepalive_timeout 20s;
}
~~~

There is no single universal value for every system. You must know the timeouts of the backend, service mesh, load balancer, and firewall; races can still happen if both sides close nearly simultaneously.

### 7.2. Upstream keepalive over HTTPS

~~~nginx
upstream secure_backend {
    server 10.20.0.11:8443;
    keepalive 32;
}

location / {
    proxy_pass https://secure_backend;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_ssl_server_name on;
    proxy_ssl_name app.internal.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
}
~~~

Nginx can reuse idle upstream TLS connections in the pool. Once the connection is established, multiple requests can traverse the same connection without performing a new TLS handshake for every request.

TLS session resumption and HTTP keepalive connection reuse are two different mechanisms:

- **HTTP keepalive reuse:** reusing the same TCP/TLS connection for multiple requests.
- **TLS session resumption:** establishing a new TLS connection while resuming a session to reduce handshake overhead.

Replacing a certificate on the backend does not cause already open TLS connections to immediately pick up the new certificate. Have a connection retirement/rotation strategy and verify new connections after changes.

## 8. Sample configuration for both connection sides

This standalone example illustrates both inbound and upstream; addresses, certificates, and paths must match your environment:

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    upstream app_backend {
        server 10.20.0.11:9000;
        server 10.20.0.12:9000;

        # Upstream pool: each worker keeps at most 32 idle connections.
        keepalive 32;
        keepalive_requests 500;
        keepalive_time 30m;
        keepalive_timeout 20s;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;
        ssl_protocols TLSv1.2 TLSv1.3;

        # Client -> Nginx.
        keepalive_timeout 65s 60s;
        keepalive_requests 1000;
        keepalive_time 1h;

        location / {
            proxy_pass http://app_backend;

            # Nginx -> upstream HTTP/1.1 reuse.
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host app.internal.test;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;
        }
    }
}
~~~

### 8.1. Reading per hop

| Setting | Connection | Effect |
|---|---|---|
| `keepalive_timeout 65s 60s` in `server` | Client → Nginx | Idle timeout and advertised timeout value |
| `keepalive_requests 1000` in `server` | Client → Nginx | Maximum requests per client connection |
| `keepalive_time 1h` in `server` | Client → Nginx | Maximum active service lifetime of a client connection |
| `keepalive 32` in `upstream` | Nginx → backend | Idle connections cached per worker |
| `keepalive_timeout 20s` in `upstream` | Nginx → backend | Idle timeout of connections in the pool |
| `keepalive_requests 500` in `upstream` | Nginx → backend | Maximum requests per upstream connection |
| `keepalive_time 30m` in `upstream` | Nginx → backend | Maximum lifetime of an upstream connection |
| `proxy_connect_timeout` | Nginx → backend | Connection establishment time |
| `proxy_send_timeout` | Nginx → backend | Wait interval between request writes |
| `proxy_read_timeout` | Backend → Nginx | Wait interval between response reads |

### 8.2. Pre-deployment checklist

- Certificates and private keys must exist, match the hostname, and be protected.
- Backends must listen on the right address/port; firewalls and routing must allow connections.
- The `Host` sent to the backend must match the application's virtual host.
- Timeouts must be compatible with client, CDN/LB, service mesh, and backend.
- `worker_connections 4096` must align with file descriptor limits and resources.
- WebSocket, gRPC, long uploads, or streaming responses require separate evaluation.
- Check the Nginx version before using `keepalive_time` and corresponding upstream directives.

## 9. worker_connections and file descriptors

### 9.1. worker_connections is not simply maximum clients

~~~nginx
events {
    worker_connections 4096;
}
~~~

`worker_connections` limits the number of simultaneous connections that **each worker process** can open. This includes both client connections and upstream connections, not just browser sockets.

An active reverse-proxied request can require one client socket and one upstream socket. In addition, Nginx uses listener sockets, DNS, cache, or other internal operations. Therefore, maximum concurrent clients cannot simply be calculated as `worker_processes × worker_connections`.

### 9.2. Rough estimation

Suppose there are 4 workers, each with `worker_connections 4096`:

~~~text
Theoretical configured connection slots = 4 x 4096 = 16384
~~~

If most proxied requests simultaneously require one client socket and one upstream socket, active request capacity can be substantially lower than 16,384. Idle upstream keepalive connections also consume connection slots. Listeners, cache, and other sockets also consume resources.

This is a capacity estimate, not a guarantee of concurrent users. Check file descriptors, memory, connection reuse, traffic mix, HTTP/2, and enabled modules.

### 9.3. worker_rlimit_nofile and operating system limits

~~~nginx
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
}
~~~

`worker_rlimit_nofile` sets the limit on file descriptors a worker can use via OS mechanisms. Actual limits are also governed by the service manager, containers, user limits, and kernel.

If `worker_connections` exceeds the file descriptors the OS can allocate, configuring a high number adds no real socket capacity. Check actual process ulimit/limits and startup logs.

### 9.4. Signs of overload

| Sign | Possible meaning | What to check |
|---|---|---|
| `worker_connections are not enough` | Worker hit connection slot limit | Active/idle connections, `worker_connections` |
| `Too many open files` | File descriptors exhausted or OS limit too low | `worker_rlimit_nofile`, systemd/container limits |
| Upstream connect timeout/error | Backend/network unresponsive or out of sockets | Backend capacity, network, pool |
| Many idle connections | Long keepalive timeout or clients not reusing | Distinguish client idle from upstream idle |
| Low CPU yet high connections | Many sockets waiting on I/O or idle clients | Connection states, latency, concurrency |

Increasing `worker_connections` without checking file descriptors and backend capacity may simply shift the bottleneck elsewhere.

## 10. HTTP/2 and multi-stream connections

### 10.1. One TCP connection can carry multiple concurrent requests

HTTP/1.1 keepalive typically reuses a connection for requests sequentially over the same connection. HTTP/2 supports multiplexing: multiple streams/requests can be active simultaneously on a single TCP/TLS connection.

~~~text
One HTTP/2 connection
       │
       ├── Stream 1: GET /index
       ├── Stream 3: GET /app.js
       ├── Stream 5: GET /style.css
       ├── Stream 7: GET /api/user
       └── Stream 9: GET /api/orders
~~~

This reduces the number of TCP connections needed for concurrent requests from the same client. However, every stream still consumes resources in Nginx and upstream.

### 10.2. keepalive_requests still matters

`keepalive_requests` limits the number of requests processed over a keep-alive connection. With HTTP/2, one connection can serve many streams; do not misunderstand this directive as the number of TCP connections or maximum concurrent streams.

Maximum concurrent streams is a separate HTTP/2 concern, governed by protocol/config limits such as `http2_max_concurrent_streams` in supported versions. That limit differs from total lifetime or total request count on a connection.

### 10.3. Idle timeout and active streams

An HTTP/2 connection may have active streams running. The connection's idle timeout should not be understood as a timer that cancels every running stream after that exact number of seconds. Active requests/streams have their own read/write timeouts, and connection closure must follow protocol rules.

HTTP/3 is based on QUIC/UDP; do not mechanically apply every HTTP/1.1/2 TCP assumption. Check the capabilities and directives of your exact Nginx version when deploying HTTP/3.

## 11. keepalive differs from limit_conn and rate limiting

### 11.1. keepalive controls lifecycle/reuse

`keepalive_timeout` and `keepalive_requests` determine when a connection is kept or retired. They do not mean each IP can open only 10 connections or each user gets only 100 requests per minute.

If you need to limit concurrency per key, you can use `limit_conn`:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;

    server {
        location /api/ {
            limit_conn perip 20;
            proxy_pass http://app_backend;
        }
    }
}
~~~

`limit_conn` controls concurrency levels per the module's mechanism and chosen key. In HTTP/2 and HTTP/3, each concurrent request counts as a connection for the purpose of this directive. Verify against your version's documentation and choose keys based on trusted identities.

### 11.2. limit_req limits request rate

~~~nginx
limit_req_zone $binary_remote_addr zone=req_per_ip:10m rate=10r/s;

server {
    location /api/ {
        limit_req zone=req_per_ip burst=20 nodelay;
        proxy_pass http://app_backend;
    }
}
~~~

`limit_req` throttles request rate by key. It differs from:

- `keepalive_requests`: total requests on one connection;
- `keepalive_timeout`: connection idle time;
- `limit_conn`: concurrency level;
- `client_max_body_size`: request body size;
- `proxy_read_timeout`: wait interval reading upstream responses.

Do not use keepalive request counts as a form of rate limiting. A client can simply open a new connection to continue sending requests once the old one reaches the threshold.

## 12. TCP keepalive is not HTTP keep-alive

The similar naming easily causes confusion:

| Mechanism | Layer | Goal |
|---|---|---|
| HTTP keep-alive | HTTP/application connection reuse | Keep connection open to send multiple requests |
| TCP keepalive probes | TCP/socket option | Detect unresponsive peers or paths after an idle period |
| TLS session resumption | TLS | Reduce handshake cost when creating a new TLS connection |

Nginx provides the `proxy_socket_keepalive` directive for sockets connecting to upstreams in supported configs:

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_socket_keepalive on;
}
~~~

This directive enables the TCP keepalive socket option for upstream connections. It does **not** create an HTTP persistent connection pool, replace `keepalive 32`, or limit requests per connection.

When TCP keepalive probes are sent and how many retries occur typically depend on the kernel/operating system. Enabling socket keepalive does not mean dead peers are detected within a few seconds if the OS probe interval remains long.

## 13. Idle connections, deployments, and backend changes

### 13.1. Client idle connections

A client may keep a connection to Nginx open after completing a response. When `keepalive_timeout` expires, Nginx closes the connection. Clients should handle closed sockets and open a new connection for the next request.

Do not assume clients always receive close events synchronously; networks, NATs, or load balancers may close earlier, or a client may send a request just as the peer is retiring the connection.

### 13.2. Upstream idle connections

Nginx keeps connections to the backend in the idle cache. Backends, load balancers, or firewalls may close connections per their own idle timeouts. Therefore, coordinate timings:

~~~text
Nginx upstream keepalive_timeout = 20s
Backend/LB idle timeout         = 30s
~~~

This is an example with a buffer margin, not a mandatory value. If the backend closes after 10 seconds while Nginx keeps connections for 60 seconds, there is a risk of reusing a socket closed by the peer. If Nginx keeps them too short, reuse drops and connection setups increase.

### 13.3. Backend deployments or IP changes

- Active connections processing requests do not automatically migrate to a new backend.
- Idle connections in the pool may still point to old IPs/backends until closed or evicted from the cache.
- `keepalive_time` and `keepalive_timeout` retire connections over time, but they are not service discovery.
- Readiness, health checks, and backend/LB draining policies remain necessary.

During rolling deployments, backends should stop accepting new connections, let in-flight requests finish within a drain window, and then close old connections cleanly. Changing DNS TTL does not affect already open TCP connections.

### 13.4. Connection reuse is not sticky sessions

An HTTP connection may continue hitting the same backend during its lifetime, yet clients can open multiple connections, and requests can also be multiplexed or load-balanced per separate rules. Do not store business sessions solely in local backend memory and rely on keepalive to ensure subsequent requests reach the right node.

Use a shared session store, tokens, or explicit session affinity when needed.

## 14. Logging and observing connections

Nginx provides useful variables:

- `$connection`: sequential connection number assigned.
- `$connection_requests`: number of requests processed over the current connection.
- `$connection_time`: time elapsed since the connection was established until request logging, in supported versions.
- `$request_time`: request processing time as defined by Nginx.
- `$upstream_addr` and `$upstream_status`: upstream backend and result.

Example log format placed in `http`:

~~~nginx
log_format connection_audit
    'time=$time_iso8601 '
    'conn=$connection conn_reqs=$connection_requests '
    'conn_time=$connection_time '
    'remote=$remote_addr host=$host '
    'request="$request" status=$status '
    'request_time=$request_time '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/connection-audit.log connection_audit;

    keepalive_timeout 65s;
    keepalive_requests 1000;
    keepalive_time 1h;

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

### 14.1. Reading the log

~~~text
conn=41 conn_reqs=1 conn_time=0.012 status=200 request_time=0.010
conn=41 conn_reqs=2 conn_time=1.240 status=200 request_time=0.008
conn=41 conn_reqs=3 conn_time=5.612 status=200 request_time=0.011
conn=42 conn_reqs=1 conn_time=0.004 status=200 request_time=0.003
~~~

Lines with the same `conn` show requests recorded on the same client connection. Increasing `conn_reqs` shows the connection served multiple requests.

`$connection_time` is the age of the connection at log write time, not the idle time before the request. Nor does it directly state which upstream connection was reused; observing the upstream pool requires backend metrics/logs or suitable telemetry.

### 14.2. Metrics to monitor

- Nginx active/reading/writing/waiting connections (e.g., via stub status if enabled).
- Worker file descriptor counts and socket states.
- Active/idle connection counts to each upstream.
- Connection rate and TLS handshake rate.
- Requests/connection ratio, connection age, connect/reset/timeout errors.
- CPU, memory, network retransmissions, and backend connection pools.

A high `waiting` metric alone does not prove an error; evaluate traffic patterns, HTTP versions, keepalive timeouts, and backend load.

## 15. Testing connection reuse with curl

### 15.1. Multiple HTTP/1.1 requests

With a server supporting HTTP/1.1 keep-alive, test multiple URLs on the same host:

~~~bash
curl -v --http1.1 \
  http://127.0.0.1:8080/health \
  http://127.0.0.1:8080/catalog \
  http://127.0.0.1:8080/profile
~~~

Inspect verbose output for connection reuse messages such as `Re-using existing connection`, or Nginx logs showing the same `$connection` with incrementing `$connection_requests`.

Curl may open a new connection depending on server responses, redirects, options, and build; do not infer reuse solely because three URLs appear in one command.

### 15.2. Forcing connection closure

~~~bash
curl -v --http1.1 \
  -H 'Connection: close' \
  http://127.0.0.1:8080/health
~~~

A request with `Connection: close` asks to close the connection after the response. Compare logs against requests without this header.

### 15.3. Testing request count limits

In a lab, set:

~~~nginx
keepalive_requests 3;
~~~

Send multiple sequential requests on the same connection. Observe Nginx retiring the connection once the limit is reached and the client opening a new connection for the next request.

For reliable testing, use a client that keeps a connection open and sends requests sequentially, or check `$connection`/`$connection_requests` logs. A single curl command with multiple URLs can still open another connection depending on responses, so verify via logs.

### 15.4. Testing idle timeout

Set `keepalive_timeout 5s;` in a lab. Send a request, wait longer than 5 seconds, then send the next request. Observe the old connection closing and the subsequent request needing a new connection.

Actual timing can be affected by schedulers, clients, intermediaries, and TCP; the goal is confirming idle close behavior, not demanding exact millisecond precision.

### 15.5. Testing upstream keepalive

Frontend access logs with `$connection_requests` reflect **client connections** only. They do not prove upstream connection reuse. To check the upstream hop:

- Inspect connection/request logs on the backend.
- Measure new TCP connects to the backend.
- Inspect sockets on the backend or proxy host.
- Compare with and without `keepalive` in `upstream`, `proxy_http_version 1.1`, and `proxy_set_header Connection ""`.
- Keep traffic, backend, and concurrency comparable across both measurement runs.

### 15.6. Warning about curl --keepalive-time

Curl's `--keepalive-time` option controls timing for TCP keepalive probes on the socket when enabled/supported; it does **not** control Nginx's HTTP `keepalive_timeout`. Likewise, curl's `--no-keepalive` relates to TCP keepalive, not sending HTTP `Connection: close`.

To test HTTP keep-alive, send multiple requests over the same client connection, inspect verbose logs, and check Nginx connection variables. To test TCP keepalive, observe OS socket options and probe behavior separately.

## 16. Tuning by traffic type

| Traffic type | Considerations | Settings/observations |
|---|---|---|
| Website with many assets on one host | Keep client connections long enough for reuse | `keepalive_timeout`, `keepalive_requests` |
| High-traffic short API requests | Reduce connect/TLS overhead while avoiding long idle sockets | Client and upstream keepalive, connection rate |
| Mobile clients on changing networks | NAT/LB may close idle connections before Nginx | Timeouts across layers, safe retries |
| Backend with expensive connection setup | Upstream pool aids reuse | `keepalive`, HTTP/1.1, backend idle timeout |
| Backend with low connection limits | Overly large idle pool holds many sockets | `workers × keepalive cache`, active connections |
| WebSocket | Long-lived connections carrying many messages | Timeouts, draining, concurrency limits |
| gRPC streaming | Long streams over HTTP/2 | Deadlines, stream limits, graceful drain |
| Large uploads | Requests can span long body transfers | Body timeout, proxy send timeout, buffering, cleanup |
| Backend rolling deploy | Old connections may linger after node swaps | Draining, connection retirement, health/readiness |

There is no single optimal set of keepalive values for every traffic profile. Separate `server`/`location` or `upstream` groups by workload if policies differ significantly; avoid creating many separate pools solely for minor tuning without data backing it up.

## 17. Common errors and diagnosis

| Symptom | Possible cause | Check |
|---|---|---|
| Client opens a new connection almost every request | `Connection: close` header, `keepalive_timeout 0`, peer closing | Curl verbose output, response headers, Nginx config |
| Many idle clients holding sockets | `keepalive_timeout` too long or clients not reusing | Connection states, active/waiting, timeouts |
| High upstream TCP connects despite steady traffic | Missing upstream keepalive or `Connection: close` | `keepalive`, `proxy_http_version`, `Connection` header |
| Upstream stale connection/reset | Nginx keeps idle longer than backend/LB | Compare idle timeouts on both ends, error log |
| Worker reports `connections are not enough` | `worker_connections` exhausted | Active/idle sockets, worker count |
| `Too many open files` | Low OS/file descriptor limit | `worker_rlimit_nofile`, systemd/container limits |
| Backend connection pool exhausted | Active requests holding connections long | Backend metrics, active vs. idle |
| Connections closed after a fixed request count | `keepalive_requests` reached | `$connection_requests`, context-appropriate config |
| Connections rotated periodically despite ongoing traffic | `keepalive_time` or peer timeout | `$connection_time` and server/LB policies |
| Raised keepalive yet latency did not decrease | Bottleneck elsewhere in app/database/TLS | Benchmark connect time, upstream latency, CPU |
| HTTP/2 high concurrent requests keeping workers busy | Multiplexing raises concurrency on one connection | Stream limits, backend concurrency, request metrics |
| WebSocket closed per keepalive expectations | Confusing HTTP request lifecycle with long WebSocket tunnels | Upgrade route, read/send timeouts, drain policy |

### 17.1. Investigation sequence

1. Determine whether the issue is on client → Nginx or Nginx → upstream.
2. Check HTTP versions, `Connection` headers, and idle timeouts across layers.
3. Inspect `$connection`, `$connection_requests`, connection age, and active/idle counts.
4. Check upstream keepalive pool and backend/LB timeouts.
5. Check `worker_connections`, file descriptors, memory, and socket states.
6. Correlate access/error logs, backend connection metrics, and deployment timestamps.
7. Retest with a single isolated change on one side to pinpoint the cause.

Do not blindly increase every timeout when seeing resets or timeouts. Peers may legitimately close connections per policy; understand why and whether requests can be safely retried.

## 18. Practice exercises with suggested answers

### Exercise 1 — Distinguish three directives

~~~nginx
keepalive_timeout 30s;
keepalive_requests 200;
keepalive_time 10m;
~~~

A client sends a new request every 5 seconds. When can the connection be closed?

**Hint:** Not due to the 30-second idle timeout while requests arrive every 5 seconds; the connection can be retired upon hitting 200 requests or 10 minutes of service lifetime according to post-request closure rules. Peers or the network can still close it sooner.

### Exercise 2 — Does increasing keepalive_timeout always improve performance?

A website has 100,000 clients holding idle connections for long periods. Operations increases the timeout from 30 seconds to 10 minutes.

**Hint:** Reuse rates may rise, but idle sockets and file descriptors can also climb significantly. Measure idle connections, request reuse, TLS handshake rate, and OS limits before deciding.

### Exercise 3 — Does keepalive 32 mean at most 32 backend connections?

~~~nginx
upstream api {
    server 10.0.0.11:9000;
    keepalive 32;
}
~~~

**Hint:** No. That is at most 32 **idle connections cached per worker** for the group; it does not limit total active connections.

### Exercise 4 — Why does the upstream not reuse connections?

~~~nginx
upstream api {
    server 10.0.0.11:9000;
    keepalive 32;
}

location / {
    proxy_pass http://api;
}
~~~

**Hint:** Check the HTTP version and `Connection` header sent upstream. For HTTP/1.1, explicitly configure `proxy_http_version 1.1;` and `proxy_set_header Connection ""`. Verify using backend connection metrics.

### Exercise 5 — Nginx holds upstream longer than backend

Nginx keeps upstream connections idle for 60 seconds, while the backend closes after 15 seconds.

**Hint:** Nginx may try to reuse sockets the backend has already closed. Set Nginx's idle timeout shorter than the backend/LB timeout with a buffer margin, then monitor resets/stale connections.

### Exercise 6 — worker_connections

A worker has `worker_connections 2048`. Can we conclude Nginx serves up to 2048 concurrent proxied clients?

**Hint:** No. A proxied request usually needs both a client socket and an upstream socket; other sockets, file descriptors, and OS limits also apply. This is a per-worker connection slot limit, not a user count.

### Exercise 7 — HTTP/2 multiplexing

A browser uses one HTTP/2 connection and opens 50 concurrent streams.

**Hint:** Nginx can handle multiple streams/requests over the same TCP connection. `keepalive_requests`, concurrent stream limits, and upstream capacity are distinct limits.

### Exercise 8 — TCP keepalive and HTTP keepalive

Operations enabled `proxy_socket_keepalive on` yet still sees Nginx opening a new TCP connection for every upstream request.

**Hint:** TCP keepalive only enables socket probes; it does not enable an HTTP connection pool. You need `keepalive` in `upstream` and matching HTTP/1.1/`Connection` proxy settings.

### Exercise 9 — Backend rolling deployment

An old backend's IP changed and DNS updated, yet Nginx still sends requests to the old node.

**Hint:** Already open active/idle connections can still point to the old node. DNS TTL does not migrate existing sockets; proper readiness, draining, and connection retirement policies are required.

### Exercise 10 — Test matrix

A public API runs HTTPS, HTTP/2, and HTTP/1.1 upstream with 4 workers and two backends; traffic includes short GETs, long uploads, and WebSockets.

**Task:** List at least eight test scenarios before changing keepalive settings.

**Hint:** Multiple GETs on one HTTP/1.1 connection; HTTP/2 multiple streams; `Connection: close`; client idle exceeding timeout; reaching `keepalive_requests`; connection reaching `keepalive_time`; upstream reuse with/without `Connection` header; backend closing idle before Nginx; rolling deploy; `worker_connections` near threshold; FD exhaustion; long-lived WebSocket; slow upload body; slow upstream response; full backend pool. Measure connection rate, reuse ratio, latency, 4xx/5xx, socket/FD counts, and backend concurrency.

## 19. Pre-deployment checklist

- **Separate both sides:** have client → Nginx and Nginx → upstream been distinguished?
- **Idle timeout:** do client and upstream `keepalive_timeout` values align with CDN/LB/backend timeouts?
- **Request count:** is `keepalive_requests` high enough for reuse without keeping connections indefinitely?
- **Lifetime:** is `keepalive_time` needed to retire connections over time? Does the binary support it?
- **Upstream pool:** `keepalive` is idle connections per worker; have you estimated across worker count and upstream groups?
- **HTTP protocol:** do `proxy_http_version` and `Connection` allow reuse? Do WebSocket routes have separate settings?
- **Capacity:** are `worker_connections`, `worker_rlimit_nofile`, and OS/container limits compatible?
- **Concurrency/rate:** are `limit_conn`/`limit_req` used for their intended purposes?
- **HTTP/2/gRPC/WebSocket:** do long streams and multiplexing have dedicated limits/timeouts/draining?
- **TLS:** are session resumption, connection reuse, and certificate rotation properly distinguished?
- **Observability:** are `$connection`, `$connection_requests`, connection age, upstream logs, and socket metrics available?
- **Testing:** have reuse, idle close, request counts, stale upstreams, rolling deploys, and overload been tested?
- **Rollout:** have you run `nginx -t`, checked `nginx -T`, and planned canary/rollback?

## 20. Summary

1. **`keepalive_timeout`** limits connection idle time; it is not a request processing deadline.
2. **`keepalive_requests`** limits requests on a single connection; it is not a rate limit or concurrency limit.
3. **`keepalive_time`** limits connection usage duration; connections retire according to post-request rules without cutting off in-flight requests.
4. **Client keepalive and upstream keepalive are two independent hops.** Directives with the same name in `http/server` and `upstream` have different scopes.
5. **`keepalive` in `upstream` is a per-worker idle connection cache**, not a cap on total active connections to the backend.
6. **HTTP/1.1 upstream reuse** requires proper version and `Connection` header configuration; WebSocket Upgrade requires a separate policy.
7. **`worker_connections` counts both client and upstream sockets**, while file descriptors and OS limits further constrain capacity.
8. **TCP keepalive differs from HTTP keepalive**, and TLS session resumption is likewise a separate mechanism.
9. **Measure before tuning:** connection reuse, idle sockets, worker/file descriptors, backend pools, latency, and deployment errors should guide value selection.

Limiting connection lifetime and request count balances **connection setup cost, idle resource usage, rotation capability, and upstream capacity**. Good configuration examines each hop individually, recognizes that the pool stores only idle connections, and verifies behavior with logs/metrics and realistic load rather than tuning timeouts or keepalive counts by guesswork.

**Official references:**

- [Nginx HTTP core module — keepalive_timeout, keepalive_requests, keepalive_time](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [Nginx HTTP upstream module — keepalive and upstream connection settings](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx HTTP proxy module — proxy_http_version and proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx HTTP/2 module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
