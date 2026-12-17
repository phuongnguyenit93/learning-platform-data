# How Connections Are Counted in HTTP/1.1, HTTP/2, and HTTP/3

## 1. One Client Can Have Multiple Counting Units

When limiting traffic at Nginx, you must determine precisely whether you are limiting **network connections**, **concurrently processed requests**, or **incoming request rate**. These three quantities are related but not identical.

- HTTP/1.1 typically handles one request at a time per TCP connection. Keepalive allows reusing the connection for subsequent requests.
- HTTP/2 multiplexes multiple concurrent request streams over one TCP connection.
- HTTP/3 multiplexes multiple concurrent request streams over one QUIC connection running over UDP.
- Nginx HTTP `limit_conn` has its own rule: for HTTP/2 and HTTP/3, each concurrent request is counted as a separate connection for the purposes of this module.

Therefore, an HTTP/2 client may open only one TCP connection yet consume multiple `limit_conn` slots simultaneously. Likewise, one HTTP/3 QUIC connection can carry multiple concurrent requests, and each request is counted individually.

~~~mermaid
flowchart TD
    C["One client"] --> P{"HTTP protocol"}
    P -->|"HTTP/1.1"| H1["Multiple TCP connections\nor one keepalive connection"]
    P -->|"HTTP/2"| H2["One TCP connection\nmultiple request streams"]
    P -->|"HTTP/3"| H3["One QUIC connection\nover UDP, multiple request streams"]
    H1 --> L["Nginx limit_conn"]
    H2 --> L
    H3 --> L
    L --> N["Counts requests in progress\nafter reading full request headers"]
~~~

This lesson belongs to the **Rate Limiting** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

### Learning Objectives

After this lesson, you can:

1. Distinguish TCP connections, HTTP requests, and HTTP/2/HTTP/3 streams.
2. Explain how Nginx counts requests in HTTP/1.1, HTTP/2, and HTTP/3.
3. Understand why idle keepalive does not equal an occupied `limit_conn` slot.
4. Configure `limit_conn_zone` and `limit_conn` by IP, virtual host, or appropriate key.
5. Combine per-client limits with an aggregate limit on a virtual host.
6. Understand the impact of NAT, reverse proxies, and RealIP on counting keys.
7. Distinguish `limit_conn` from `limit_req`, `worker_connections`, and HTTP/2/3 stream limits.
8. Use dry-run and logs to observe before enforcing limits.
9. Test the same policy using HTTP/1.1, HTTP/2, and HTTP/3.
10. Diagnose request rejections, zone memory exhaustion, and inherited limits.

## 2. Three Concepts to Distinguish

### 2.1. Network Connection

A network connection is transport state between two endpoints:

- TCP uses handshakes, sequence numbers, retransmissions, and a byte stream.
- QUIC runs over UDP, providing connections and streams at the QUIC protocol layer.
- A connection can outlive the processing time of a single request.
- A connection can be idle, transferring data, or closing.

A TCP socket is not equivalent to an HTTP request. A UDP datagram is also not equivalent to an HTTP/3 request.

### 2.2. HTTP Request

An HTTP request is an application communication unit consisting of method, target, headers, and optionally a body. Nginx processes requests per HTTP semantics and produces corresponding responses.

A request has a lifetime from the moment Nginx receives full headers and processes the request until completion. A request can still occupy resources while Nginx reads the body, waits on upstream, or sends the response.

### 2.3. HTTP/2 and HTTP/3 Streams

HTTP/2 uses stream IDs to distinguish multiple request/response exchanges over the same TCP connection. Streams can operate concurrently and their data is multiplexed.

HTTP/3 uses QUIC streams. One QUIC connection can carry multiple independent request streams. HTTP/3 runs over QUIC/UDP; it does not turn every UDP datagram into an HTTP request.

For Nginx `limit_conn`, the key rule is that **each concurrently processed request in HTTP/2 or HTTP/3 is counted as a separate connection**. This is the limiting module's logical counting rule, not the kernel's TCP socket count or QUIC connection count.

## 3. When Does Nginx limit_conn Count?

The HTTP `limit_conn` module does not count every connection immediately upon TCP handshake completion.

According to Nginx documentation, a connection is counted only when:

1. The server is processing a request on that connection.
2. All request headers have been read.

Consequences:

- A newly opened TCP connection that has not sent full HTTP headers does not yet occupy a `limit_conn` slot.
- Clients sending headers slowly are not counted yet until Nginx finishes reading headers.
- Idle keepalive connections waiting for the next request are not counted as requests being processed.
- When a request finishes, its corresponding counting slot is freed.
- When HTTP/2 and HTTP/3 carry multiple concurrent requests on the same connection, each request is counted separately.
- Requests with an empty key in `limit_conn_zone` are not counted.

### 3.1. Why Must Full Request Headers Be Read?

Nginx must read the request and evaluate the key before applying a limit to that request. Therefore, `limit_conn` is not a complete defense against clients opening TCP connections and holding them without sending full headers.

To handle connections held open too long, combine timeouts and other limits:

- **client_header_timeout:** limits how long a client is allowed to send request headers.
- **client_body_timeout:** limits the interval between successive reads of the client body.
- **keepalive_timeout:** controls how long keepalive connections stay open while idle.
- **limit_req:** limits request rate per key.
- Firewalls, connection tracking, and network-layer protection: control connection counts or traffic at the appropriate layer.

These timeouts each have their own semantics; do not treat them as one total deadline for the entire request.

### 3.2. Requests Waiting on Upstream Still Occupy Slots

A request whose full headers Nginx has received and that is waiting for a backend response is still a request being processed. It continues occupying a `limit_conn` slot until processing completes.

This helps when you want to cap concurrent requests keeping the backend busy. However, if the backend slows down, many requests can hold slots longer and legitimate clients may be rejected. In that case inspect upstream latency, timeouts, and backend capacity instead of merely raising limits.

## 4. HTTP/1.1: Connections Typically Match Running Requests

### 4.1. One TCP Connection, Sequential Requests

HTTP/1.1 supports persistent connections (keepalive). A client can send a request, receive a response, and reuse the same TCP connection for the next request.

~~~text
TCP connection A
    Request 1  ---->
    <---- Response 1
    (keepalive idle)
    Request 2  ---->
    <---- Response 2
    (keepalive idle)
    Request 3  ---->
    <---- Response 3
~~~

HTTP/1.1 lacks request multiplexing like HTTP/2/3. On a typical connection, requests are processed sequentially; one connection processing one request occupies one `limit_conn` slot for the corresponding key.

After the response completes, the connection can transition to keepalive idle. The completed request's slot is freed even though the TCP connection remains open.

### 4.2. Multiple Concurrent Connections

A browser or client can open multiple TCP connections to the same origin:

~~~text
Client IP 198.51.100.25
    TCP A -> Request /image-1.jpg
    TCP B -> Request /image-2.jpg
    TCP C -> Request /api/profile
    TCP D -> Request /api/orders
~~~

If all four requests are actively processing and share key `$binary_remote_addr`, `limit_conn` counts four concurrent requests for that IP.

With a limit of 2, the first two requests can be accepted; the third and fourth are rejected while both slots remain occupied.

### 4.3. Idle Keepalive Is Not Request Concurrency

Suppose a client has opened 6 TCP keepalive connections with no running requests. Those connections do not automatically occupy 6 `limit_conn` slots.

If the client sends one request on each connection and all six requests are processing simultaneously, then six slots are counted.

This is why `limit_conn` is not a tool to cap total open sockets for an IP. To control sockets, examine network-layer connection limits, listener settings, and OS resources.

### 4.4. HTTP/1.1 Pipelining

HTTP/1.1 has a pipelining mechanism allowing clients to send multiple requests before awaiting prior responses, yet responses must return in order and Nginx does not process them as simultaneously multiplexed independent streams like HTTP/2/3.

Do not equate buffered or queued requests with independent concurrent connections. For `limit_conn`, the counting unit stays tied to connections actively processing requests under HTTP/1.x semantics.

## 5. HTTP/2: One TCP Connection Can Use Many Slots

### 5.1. Multiplexing

HTTP/2 permits multiple concurrent request streams over one TCP connection:

~~~text
One TCP connection
    Stream 1: GET /api/profile      -------->
    Stream 3: GET /api/orders       -------->
    Stream 5: GET /images/logo.png  -------->
    Stream 7: POST /api/checkout    -------->
       Responses may interleave by frame
~~~

Suppose a client has one HTTP/2 TCP connection and is sending 8 concurrent requests. Nginx `limit_conn` treats each concurrent request as a separate connection for limiting purposes.

If the per-IP limit is 5, at most 5 requests in progress for that key can be accepted simultaneously. Requests exceeding the limit receive the configured status, defaulting to 503.

### 5.2. One Connection Does Not Mean One Slot

| Scenario | TCP Connections | Requests in Progress | limit_conn Slots |
| --- | ---: | ---: | ---: |
| HTTP/2 idle, no requests | 1 | 0 | 0 |
| HTTP/2 with 1 active stream | 1 | 1 | 1 |
| HTTP/2 with 5 active streams | 1 | 5 | 5 |
| HTTP/2 with 20 active streams | 1 | 20 | 20 |

The table assumes all requests share the same key and headers have been fully read.

### 5.3. HTTP/2 Stream Limits Are a Different Mechanism

HTTP/2 has a concurrent stream limit negotiated between client and server. This is a per-connection protocol limit.

It differs from `limit_conn`:

- HTTP/2 stream limit: caps how many streams a single connection can open concurrently.
- `limit_conn`: caps requests in progress per key inside a shared memory zone; the same key can span multiple TCP connections.
- A client can open multiple HTTP/2 connections, so per-connection stream limits do not create an aggregate per-IP limit.

Do not treat **http2_max_concurrent_streams** as a replacement for `limit_conn`. Choose both according to your goals and Nginx version.

## 6. HTTP/3: One QUIC Connection Can Use Many Slots

### 6.1. HTTP/3 Runs over QUIC/UDP

HTTP/3 uses QUIC as transport. QUIC runs over UDP while providing connections and streams at the QUIC layer:

~~~text
One QUIC connection (UDP)
    QUIC stream 0: GET /api/profile
    QUIC stream 4: GET /api/orders
    QUIC stream 8: GET /assets/app.js
    QUIC stream 12: POST /api/checkout
~~~

A single UDP datagram can carry data from one or more QUIC streams depending on packetization. A datagram is not a request unit.

### 6.2. limit_conn Rule with HTTP/3

Nginx applies the same rule as HTTP/2: each concurrently processed HTTP/3 request is treated as a separate connection for `limit_conn`.

For example:

- One QUIC connection has 12 active request streams.
- All 12 requests share the same IP key.
- Per-IP limit is 4.
- At that instant, at most 4 requests can be processed concurrently; requests exceeding the limit are rejected.

This is not a limit on QUIC connections, UDP sockets, or UDP datagrams.

### 6.3. http3_max_concurrent_streams Differs from limit_conn

The **http3_max_concurrent_streams** directive caps concurrent HTTP/3 request streams within one QUIC connection. Its default value in current documentation is 128.

The two limits answer different questions:

| Mechanism | Scope | Unit |
| --- | --- | --- |
| `http3_max_concurrent_streams` | Per QUIC connection | Request stream |
| `limit_conn` by IP | All requests sharing key in one Nginx instance | Request in progress |
| `limit_conn` by `server_name` | All requests in virtual server key | Request in progress |
| UDP/network limits | Depends on firewall, kernel, or network appliance | Packet, flow, or transport state |

A client can open multiple QUIC connections. Per-connection stream limits do not replace aggregate per-IP limits.

### 6.4. Conditions for HTTP/3 Support in Nginx

Current Nginx documentation notes that `ngx_http_v3_module` was introduced in Nginx 1.25.0, provides experimental HTTP/3 support, and is not built by default. When building from source, the module must be enabled with **--with-http_v3_module** and requires OpenSSL 1.1.1+ or a supported compatible TLS library.

Conceptual configuration example for Nginx supporting HTTP/3:

~~~nginx
server {
    listen 443 ssl;
    listen 443 quic reuseport;

    http3 on;
    http3_max_concurrent_streams 64;

    ssl_certificate     /etc/nginx/tls/site.crt;
    ssl_certificate_key /etc/nginx/tls/site.key;

    add_header Alt-Svc 'h3=":443"; ma=86400' always;
}
~~~

Keep TCP/TLS listeners for HTTP/1.1 and HTTP/2 while opening UDP/443 for QUIC. The **http2 on** directive was introduced in Nginx 1.25.1; older releases may use the `http2` parameter in `listen`. Check the exact release documentation and `nginx -V` before applying.

## 7. Counting Comparison Table

| Scenario | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| One idle transport connection | 0 slots if no request in progress | 0 | 0 |
| One active request | 1 slot | 1 slot | 1 slot |
| Multiple active requests on one transport connection | No multiplexing like H2/H3; typically sequential | Each active request is 1 slot | Each active request is 1 slot |
| Multiple transport connections from same IP | Each active request across connections counted | Active requests across all connections summed by key | Active requests across all QUIC connections summed by key |
| Request headers not fully read | Not counted yet | Not counted yet | Not counted yet |
| Request finishes, keepalive stays open | Request slot freed | Request slot freed | Request slot freed |
| One UDP datagram | Not applicable | Not applicable | Not a request/slot |

**Rule of thumb:** `limit_conn` limits the number of requests being processed per key. With HTTP/1.1, this unit typically matches the number of connections with active requests. With HTTP/2 and HTTP/3, one connection can hold many active requests and the module counts each request separately.

## 8. Configuring limit_conn_zone and limit_conn

### 8.1. Shared Memory Zone by Client IP

The **limit_conn_zone** directive declares the key and shared memory area for counting state. It can only be placed in the **http** context.

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
}
~~~

In this example:

- `$binary_remote_addr` is the key using the binary IP address.
- `per_ip` is the shared memory zone name.
- `10m` is the memory area size.

Using `$binary_remote_addr` instead of `$remote_addr` typically saves memory because IPv4 is represented in 4 bytes and IPv6 in 16 bytes.

### 8.2. Applying Limits in server/location

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;

    server {
        listen 443 ssl;
        server_name app.example.com;

        limit_conn per_ip 10;
        limit_conn_status 429;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

Each IP key is allowed at most 10 concurrently processed requests within the `server`/`location` receiving this policy. When exceeded, Nginx returns status 429 as configured.

By default **limit_conn_status** is 503. You can pick 429 to show the client exceeded concurrency limits. Status selection should match your API contract, retry behavior, monitoring, and cache policy.

### 8.3. Limiting by IP and Total Virtual Host

Multiple zones and multiple `limit_conn` directives can be declared together:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_conn_zone $server_name zone=per_vhost:10m;

    server {
        listen 443 ssl;
        server_name app.example.com;

        limit_conn per_ip 10;
        limit_conn per_vhost 500;
        limit_conn_status 429;
    }
}
~~~

Requests must satisfy both limits simultaneously:

- No more than 10 requests in progress for the same IP.
- No more than 500 requests in progress for the virtual server key.

Per-vhost limits can protect backends or services from excessive total concurrency, even when requests come from many distinct IPs.

### 8.4. Dedicated Limits for Heavy Endpoints

For example, an upload endpoint can consume more memory, disk I/O, or backend workers than standard read requests:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_conn_zone $server_name zone=per_vhost:10m;

    server {
        server_name files.example.com;

        limit_conn per_ip 12;
        limit_conn per_vhost 300;

        location /upload/ {
            limit_conn per_ip 2;
            limit_conn per_vhost 300;

            client_max_body_size 100m;
            proxy_pass http://upload_backend;
        }
    }
}
~~~

In location `/upload/`, each IP can have at most 2 upload requests in progress; the entire virtual host remains capped at 300 total requests.

**Inheritance warning:** if the current level has any `limit_conn` directive, `limit_conn` directives from the parent level are not inherited. Therefore, a location declaring `per_ip` must redeclare `per_vhost` if both limits are to be retained. This is an easy configuration mistake to miss.

## 9. Choosing Counting Keys: IP, Virtual Host, or Identity?

### 9.1. Key by IP

~~~nginx
limit_conn_zone $binary_remote_addr zone=per_ip:10m;
~~~

Advantages:

- Simple to deploy.
- Does not require knowing whether the user is logged in.
- Suitable for public endpoints or baseline limits.

Limitations:

- Many users behind the same NAT may share one IP.
- One user may have multiple IP addresses across mobile networks/VPNs.
- IPv6 privacy addresses can change.
- When Nginx sits behind a proxy, the remote address may be the proxy IP.

Do not treat IP as user identity. It is a key based on the network source identified by Nginx.

### 9.2. Key by Virtual Host

~~~nginx
limit_conn_zone $server_name zone=per_vhost:10m;
~~~

This key helps limit total concurrency for a virtual host. If many distinct clients call one `server_name`, their active requests accumulate under the same key.

This is a total cap per Nginx instance and zone. It does not automatically share state across independent Nginx nodes.

### 9.3. Key by Authenticated User

You may need limits per user or tenant rather than IP—for example, one user may not open more than 5 concurrent export tasks.

The key must be available before Nginx runs the `limit_conn` check. `limit_conn` is processed in the `preaccess` phase, whereas Basic Auth and many HTTP auth mechanisms run in the `access` phase. Thus, do not assume `$remote_user` works as a `limit_conn` key by default: identity may not yet be authenticated and the variable may lack a value when the module evaluates the key.

One approach is letting a trusted authentication gateway authenticate users before Nginx, strip matching client-supplied headers, and write a stable identity into an internal header. Allow only that gateway to access the Nginx listener:

~~~nginx
limit_conn_zone $http_x_verified_subject zone=per_user:10m;

server {
    location /export/ {
        limit_conn per_user 5;
        proxy_pass http://export_backend;
    }
}
~~~

`X-Verified-Subject` is trustworthy only if the gateway always overwrites client-supplied values and Nginx cannot be called directly from other sources. Requests without identity may have an empty key and go uncounted. Decide explicitly how to handle anonymous requests, unauthenticated users, and keyless requests. If no trusted identity is available prior to `preaccess`, enforce per-user quotas at the gateway or application post-authentication.

Do not use raw bearer tokens, passwords, session cookies, or API secrets as keys. They are sensitive credentials, can have high cardinality, and change often. If per-user/per-tenant limits are needed, supply a stable identity variable from a trusted authentication layer, or use an API gateway/application capable of managing that policy.

### 9.4. Reverse Proxy and RealIP

If Nginx sits behind a load balancer, `$remote_addr` may be the load balancer's address. All clients traversing one proxy can then be counted under a single key.

Trust forwarded addresses only from genuinely managed proxies:

~~~nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_conn_zone $binary_remote_addr zone=per_client:10m;
}
~~~

The CIDR in the example is illustrative only. Use exact CDN/load balancer IP ranges; firewalls must also block direct access paths that could spoof headers.

If the trust list is too broad, clients can spoof addresses to evade limits or cause others to be mistakenly limited. If RealIP is unconfigured, recognize that `limit_conn` counts by the peer Nginx directly sees.

### 9.5. NAT and Fairness

An office, university, or carrier can route hundreds of users to the Internet via a single NAT address. With an IP key, they share one quota.

For example:

- Per-IP limit is 10.
- 20 users behind the same NAT download files concurrently.
- Total active requests exceed 10.
- Some legitimate users get rejected even though each opened only one request.

Solutions depend on requirements:

- Raise the limit to fit the NAT group.
- Combine per-IP with verified per-user identity.
- Use a per-vhost limit to protect aggregate backend capacity.
- Separate heavy endpoints from standard read endpoints.
- Use a gateway/application for per-tenant or subscription quotas.

Do not set overly low IP limits before observing client and NAT distributions.

## 10. How Does limit_conn Differ from limit_req?

Both modules are often used together yet measure two different quantities.

| Mechanism | What Does It Measure? | Example Goal |
| --- | --- | --- |
| `limit_conn` | Concurrently processed requests per key | One IP has at most 10 running tasks |
| `limit_req` | Incoming request rate over time per key | One IP averages no more than 5 requests/second |
| `worker_connections` | Connections one worker can open | Cap worker socket resources |
| `http2_max_concurrent_streams` | Concurrent HTTP/2 streams on one connection | Limit multiplexing per H2 connection |
| `http3_max_concurrent_streams` | Concurrent HTTP/3 request streams on one QUIC connection | Limit multiplexing per H3 connection |
| Network firewall/conntrack | Connections or packets by network-layer rules | Reduce source connections or abnormal traffic |

### 10.1. limit_req Example

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=req_per_ip:10m rate=5r/s;

    server {
        location /api/ {
            limit_req zone=req_per_ip burst=10 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
~~~

`limit_req` uses the leaky bucket algorithm to limit request rate. It handles incoming request frequency, not the count of requests concurrently waiting on the backend.

A client can send 5 requests/second where each takes 10 seconds to complete, creating many active requests. Conversely, a client can send a fast burst and then stay silent. Hence concurrency and rate must be designed independently.

### 10.2. Combining Both

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_req_zone $binary_remote_addr zone=req_rate:10m rate=5r/s;

    server {
        location /api/ {
            limit_conn per_ip 20;
            limit_req zone=req_rate burst=10 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
~~~

Example limits:

- Average rate per key is 5 requests/second.
- Bursts allowed per `limit_req` policy.
- No more than 20 requests processed concurrently.

Actual values must be grounded in backend latency, workload, and client needs. Never copy sample numbers into production.

## 11. limit_conn vs. worker_connections and keepalive

### 11.1. worker_connections

The `worker_connections` directive caps the number of connections each worker can open. It counts both client connections and upstream connections, plus other connections managed by the worker.

This is a process/socket resource limit. It is not a per-IP request quota.

One HTTP/2 TCP connection can carry many request streams while remaining one transport connection at the network layer. `limit_conn` counts each concurrent request for module purposes; never use `limit_conn` slot counts to infer socket or file descriptor counts.

### 11.2. keepalive_timeout and keepalive_requests

- **keepalive_timeout** controls idle wait time on a keepalive connection.
- **keepalive_requests** limits how many requests are served over one keepalive connection before closing it.
- **limit_conn** limits concurrently processed requests per key.

Lowering `keepalive_timeout` is not equivalent to limiting request concurrency. Raising `keepalive_requests` likewise does not raise concurrency limits.

### 11.3. Backend keepalive

An HTTP proxy can keep idle connections open to upstreams for reuse. Idle backend connections are not client requests in progress and must not be interpreted as `limit_conn` slots per client IP.

Monitor separately:

- Client active requests.
- Client keepalive connections.
- Upstream active connections.
- Upstream idle keepalive pool.
- Worker connection slots.
- Backend connection pool.

Each metric answers a distinct operational question.

## 12. Shared Memory Zones and Configuration Inheritance

### 12.1. Zones Store State per Key

Example:

~~~nginx
limit_conn_zone $binary_remote_addr zone=per_ip:10m;
~~~

Nginx stores counting state in a shared memory zone so workers inside the same instance share visibility. Zones do not automatically share state between two independent Nginx machines.

With 4 Nginx replicas each setting a per-IP limit of 10, a client distributing requests across all 4 replicas can achieve total concurrency greater than 10 cluster-wide. Global cluster limits require a layer with distributed state or unified enforcement at a gateway/load balancer.

### 12.2. Zone Capacity

The zone must be large enough for concurrent keys. According to Nginx documentation, on 64-bit platforms each key state uses roughly 64 bytes; 1 MB holds approximately 16 thousand states before accounting for overhead and fragmentation.

If the zone runs out of space, Nginx cannot store new states and new requests may receive errors. Monitor error logs, estimated key counts, and real client/identity counts.

### 12.3. Empty Keys

Requests with empty keys are not recorded. This can happen when using an identity variable that lacks a value for anonymous requests or choosing a variable set in a phase running after `limit_conn`. Ensure the key already has a value when `limit_conn` evaluates the request.

### 12.4. limit_conn Inheritance

Parent-level `limit_conn` directives are inherited if and only if the current level contains no `limit_conn` directive.

Example:

~~~nginx
server {
    limit_conn per_ip 10;
    limit_conn per_vhost 500;

    location /upload/ {
        limit_conn per_ip 2;
    }
}
~~~

In location `/upload/`, declaring a custom `limit_conn` prevents server-level `limit_conn` directives from being inherited. Thus `per_vhost 500` is lost in this location.

Explicit form:

~~~nginx
location /upload/ {
    limit_conn per_ip 2;
    limit_conn per_vhost 500;
}
~~~

This is an inheritance difference to verify whenever splitting policies between `server` and `location`.

## 13. Dry-Run, Status, and Logging

### 13.1. Dry-Run Before Enforcement

The **limit_conn_dry_run on** directive lets you observe over-limit requests without rejecting them. This directive appeared in Nginx 1.17.6.

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;

    server {
        limit_conn per_ip 10;
        limit_conn_dry_run on;
    }
}
~~~

In dry-run:

- Nginx still counts requests.
- Over-limit requests are recorded.
- Requests are not rejected by `limit_conn`.
- You can assess impact on users before enforcing.

Dry-run is not an active limiting state. Once observation ends, actively switch it to `off` to enforce if policy requires.

### 13.2. limit_conn_status

By default when exceeding limits, Nginx returns **503 Service Temporarily Unavailable**.

You can configure:

~~~nginx
limit_conn_status 429;
~~~

429 fits when indicating the client exceeded a request/concurrency limit. 503 can fit when expressing the service temporarily cannot accept more load. Align semantics with clients and monitoring.

### 13.3. $limit_conn_status

The **$limit_conn_status** variable records check status:

- `PASSED`: request did not exceed the limit.
- `REJECTED`: request was limited.
- `REJECTED_DRY_RUN`: request exceeded threshold in dry-run yet was still processed.

Example:

~~~nginx
http {
    log_format concurrency
        '$time_iso8601 client=$remote_addr '
        'request="$request" status=$status '
        'limit_conn=$limit_conn_status '
        'request_time=$request_time';

    access_log /var/log/nginx/concurrency.log concurrency;
}
~~~

Logs help identify which requests are rejected, which keys are active, and whether counts rise after a rollout. Never log tokens or sensitive cookies merely to identify clients.

## 14. HTTP/2 and HTTP/3 Configuration: Limiting Across Multiple Streams

Example per-IP policy configuration:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_conn_zone $server_name zone=per_vhost:10m;

    server {
        listen 443 ssl;
        server_name app.example.com;

        # On modern Nginx, HTTP/2 can be enabled with http2 on;
        # older versions may use listen 443 ssl http2;
        http2 on;

        # Use HTTP/3 only if the binary includes ngx_http_v3_module.
        listen 443 quic reuseport;
        http3 on;
        http3_max_concurrent_streams 64;

        ssl_certificate     /etc/nginx/tls/app.crt;
        ssl_certificate_key /etc/nginx/tls/app.key;

        limit_conn per_ip 12;
        limit_conn per_vhost 1000;
        limit_conn_status 429;

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
~~~

This example illustrates policy; verify Nginx version and build options before using HTTP/2/HTTP/3 directives. The HTTP/3 module is not built by default from Nginx source, and current documentation describes this support as experimental.

### 14.1. Reading the Three Limits Correctly

In this example:

- `http3_max_concurrent_streams 64`: at most 64 concurrent request streams on one QUIC connection.
- `limit_conn per_ip 12`: at most 12 requests in progress for the same IP key on the Nginx instance.
- `limit_conn per_vhost 1000`: at most 1000 requests in progress for the virtual host key.

If one client opens multiple QUIC connections, total active requests from that IP remain governed by `per_ip`. If 100 clients access simultaneously, total active requests on the virtual host remain governed by `per_vhost`.

### 14.2. HTTP/2 Syntax by Version

Some older Nginx releases enable HTTP/2 via a `listen` parameter:

~~~nginx
listen 443 ssl http2;
~~~

Newer releases support a separate directive:

~~~nginx
listen 443 ssl;
http2 on;
~~~

Do not declare both forms mechanically. Check release notes and documentation for your exact version to avoid warnings or unsupported-directive errors.

## 15. Lab: Observing limit_conn with HTTP/1.1, HTTP/2, and HTTP/3

The lab builds a slow-responding Node.js backend so multiple requests coexist in the active state. Nginx limits concurrent requests to 2 per client IP. Learners observe the difference between multiple HTTP/1.1 TCP connections and multiplexed HTTP/2/3 streams.

**Prerequisites:** Linux lab or container with Nginx, Node.js, OpenSSL, `curl`, `h2load`; testing HTTP/3 requires an Nginx build with the HTTP/3 module and an `h2load` build supporting HTTP/3. Ports 18090, 18091, and 18443 are free. Run only on loopback or a private lab network; never point this load generator at public servers.

### 15.1. Create Lab Directories

~~~bash
mkdir -p /tmp/nginx-limit-conn-lab/conf
mkdir -p /tmp/nginx-limit-conn-lab/certs
mkdir -p /tmp/nginx-limit-conn-lab/logs
~~~

### 15.2. Create Slow-Responding Node.js Backend

Create **server.js**:

~~~javascript
const http = require("node:http");
const { URL } = require("node:url");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (url.pathname !== "/slow") {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("not found\n");
    return;
  }

  const delay = Math.min(Number(url.searchParams.get("ms") || 4000), 10000);

  setTimeout(() => {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("completed after " + delay + " ms\n");
  }, delay);
});

server.listen(18091, "127.0.0.1", () => {
  console.log("slow backend listening on 127.0.0.1:18091");
});
~~~

Run:

~~~bash
cd /tmp/nginx-limit-conn-lab
node server.js
~~~

Each `/slow` request remains active for roughly 4 seconds before the response finishes.

### 15.3. Generate Lab Certificate

~~~bash
openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -keyout certs/lab.key \
  -out certs/lab.crt \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
~~~

Self-signed certificates are for lab use only. Benchmark clients may need to skip certificate trust verification. Never use lab private keys in production.

### 15.4. Create Standalone nginx.conf

Create **/tmp/nginx-limit-conn-lab/conf/nginx.conf**:

~~~nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log notice;

events {
    worker_connections 1024;
}

http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_conn_zone $server_name zone=per_vhost:10m;

    log_format limit_test
        '$time_iso8601 client=$remote_addr '
        'protocol=$server_protocol request="$request" '
        'status=$status limit_conn=$limit_conn_status '
        'request_time=$request_time';

    upstream slow_backend {
        server 127.0.0.1:18091;
    }

    # HTTP/1.1 listener.
    server {
        listen 127.0.0.1:18090;
        server_name localhost;

        access_log logs/http1.log limit_test;

        limit_conn per_ip 2;
        limit_conn per_vhost 100;
        limit_conn_status 429;

        location / {
            proxy_pass http://slow_backend;
        }
    }

    # HTTP/2 listener. Modern Nginx uses http2 on;
    # older versions may require listen ... ssl http2.
    server {
        listen 127.0.0.1:18443 ssl;
        http2 on;
        server_name localhost;

        ssl_certificate certs/lab.crt;
        ssl_certificate_key certs/lab.key;

        access_log logs/http2.log limit_test;

        limit_conn per_ip 2;
        limit_conn per_vhost 100;
        limit_conn_status 429;

        location / {
            proxy_pass http://slow_backend;
        }
    }
}
~~~

The HTTP/2 configuration uses modern `http2` directive syntax. If the lab Nginx is older, substitute the corresponding `listen` syntax for that release. Do not place these server blocks outside the `http` context in a complete configuration file.

### 15.5. Validate and Start Lab Nginx

~~~bash
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf
ss -lntp
~~~

Confirm:

- Nginx HTTP/1.1 listens on `127.0.0.1:18090`.
- Nginx TLS/HTTP/2 listens on `127.0.0.1:18443`.
- Node backend listens on `127.0.0.1:18091`.

### 15.6. Test HTTP/1.1 with Multiple Connections

~~~bash
seq 1 8 | xargs -P8 -I{} curl --http1.1 -sS -o /dev/null \
  -w '%{http_code}\n' \
  'http://127.0.0.1:18090/slow?ms=4000'
~~~

Each `curl` process creates a separate HTTP/1.1 request. With 8 requests starting close together and each taking 4 seconds, expect the first two requests to be processed while requests exceeding the limit while both slots are busy receive 429.

Results can vary if requests do not start simultaneously or if the backend responds before remaining requests reach Nginx. Repeat the test and inspect logs.

### 15.7. Test HTTP/2 with One Client and Multiple Streams

~~~bash
h2load -n 8 -c 1 -m 8 -t 1 --insecure https://127.0.0.1:18443/slow?ms=4000
~~~

Meaning:

- `-n 8`: 8 requests total.
- `-c 1`: one client/session.
- `-m 8`: up to 8 concurrent streams on the session.
- `-t 1`: one load-generating thread.
- `--insecure`: skip verification of the self-signed lab certificate.

Even with one HTTP/2 session and 8 concurrent request streams, Nginx `limit_conn` counts requests individually. A per-IP limit of 2 allows at most two active requests sharing that key at a time; over-limit requests receive the configured status.

If your `h2load` build or version does not support an option, run `h2load --help` and use matching syntax. Check Nginx logs to confirm protocol and `limit_conn` outcomes.

### 15.8. Optional: Enable HTTP/3

Perform this step only if Nginx is built with `ngx_http_v3_module` and `h2load` supports HTTP/3.

Add a QUIC listener to the lab HTTP/2 server:

~~~nginx
listen 127.0.0.1:18443 quic reuseport;
http3 on;
http3_max_concurrent_streams 32;
add_header Alt-Svc 'h3=":18443"; ma=3600' always;
~~~

Nginx needs a UDP listener for QUIC alongside the TCP/TLS listener. Ensure lab firewalls permit UDP on port 18443. After editing:

~~~bash
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf -s reload
~~~

Run:

~~~bash
h2load --h3 -n 8 -c 1 -m 8 -t 1 --insecure https://127.0.0.1:18443/slow?ms=4000
~~~

If Nginx or `h2load` does not support HTTP/3, skip this section and note that the environment lacks H3. Never substitute HTTP/2 test conclusions for HTTP/3.

### 15.9. Read Logs

~~~bash
cat /tmp/nginx-limit-conn-lab/logs/http1.log
cat /tmp/nginx-limit-conn-lab/logs/http2.log
~~~

Observe:

- `$server_protocol` indicates HTTP/1.1 or HTTP/2.
- `$status` indicates the response code.
- `$limit_conn_status` indicates `PASSED`, `REJECTED`, or dry-run status.
- `request_time` shows request duration.
- For HTTP/3, add a separate access log or a `log_format` including `$http3` to confirm the negotiated protocol.

### 15.10. Compare Results

| Test | Transport Session | Request Concurrency | How limit_conn Counts |
| --- | --- | ---: | --- |
| HTTP/1.1, 8 parallel `curl` | Typically 8 TCP connections | Up to 8 | Each active request occupies one slot |
| HTTP/2, `h2load -c 1 -m 8` | 1 TCP connection | Up to 8 streams | Each active request occupies one slot |
| HTTP/3, `h2load --h3 -c 1 -m 8` | 1 QUIC connection | Up to 8 streams | Each active request occupies one slot |

All three tests share the same IP key and limit of 2. The difference is that HTTP/2 and HTTP/3 can generate multiple active requests over a single transport connection.

### 15.11. Test Dry-Run

Before enforcing, add to the lab server:

~~~nginx
limit_conn_dry_run on;
~~~

Validate and reload, then re-run the tests. Over-threshold requests are still processed, yet logs can record **REJECTED_DRY_RUN**.

After evaluation, remove dry-run if you want real limiting. Never leave `dry-run on` in production thinking requests are being rejected.

### 15.12. Cleanup

~~~bash
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf -s quit
~~~

After confirming lab Nginx has stopped:

- Stop the Node.js backend.
- Remove `/tmp/nginx-limit-conn-lab` according to lab machine policy.
- Verify no listeners remain on 18090, 18091, or 18443 TCP/UDP.
- Do not send stop commands to production Nginx.

## 16. Symptom-Based Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| HTTP/2 has one TCP connection yet gets 429 | Multiple concurrent request streams counted separately | Check `limit_conn` key and active streams |
| HTTP/3 single QUIC connection still exceeds per-IP limit | Each concurrent request stream is one slot | Read logs and `$http3` variable |
| Idle keepalive appears to consume quota | Confusing socket count with request concurrency | Inspect active requests, not just `ss` |
| Users behind NAT get rejected together | Many users share one IP key | Check `remote_addr`, NAT, and client distribution |
| All clients counted as load balancer | RealIP unconfigured or wrong trust chain | Check `set_real_ip_from` and `real_ip_header` |
| Requests not limited despite configured key | Empty key, directive in wrong context, or headers not yet fully read | Check key, location, and logs |
| Location has limit but drops per-vhost limit | `limit_conn` in location stops inheriting parent `limit_conn`s | Redeclare all `limit_conn`s to keep |
| Dry-run does not return 429 | Dry-run only observes, does not enforce | Check `limit_conn_dry_run` |
| Requests get 503 instead of 429 | `limit_conn_status` unset | Check default status and server/location |
| Requests rejected despite different IPs | Additional per-vhost limit or shared key | Inspect all `limit_conn` directives |
| One Nginx replica unaware of load on another | Shared memory zone is shared only within the same instance | Use global limiter or gateway policy |
| Zone full and new requests fail | Shared memory insufficient for key states | Estimate cardinality, grow zone, or change key |
| Slow request headers not caught by `limit_conn` | Headers not fully read yet, so not counted | Use `client_header_timeout` and network protection |
| Slow request body uploads hold slots long | Request remains in progress after headers are read | Check `client_body_timeout`, body size, and upload policy |
| `limit_conn` does not block high request rate | It is a concurrency limit | Add `limit_req` |
| Raising `worker_connections` still yields 429 | `worker_connections` does not control `limit_conn` policy | Check zone and key limits |
| HTTP/3 test fails to connect | Missing module, UDP listener, certificate, or H3 client | Check `nginx -V`, UDP port, and `h2load` build |
| HTTP/2 config reports invalid directive | Syntax incompatible with version | Check version and `listen`/`http2` syntax |

### 16.1. Diagnostic Procedure

1. Confirm the negotiated protocol: HTTP/1.1, HTTP/2, or HTTP/3.
2. Identify the `limit_conn_zone` key.
3. Identify socket peer and client IP after RealIP.
4. Check all `limit_conn` directives across `http`, `server`, and `location`.
5. Check whether the key can be empty.
6. Confirm request headers were fully read.
7. Check `limit_conn_status` and `limit_conn_dry_run`.
8. Read `$limit_conn_status` in access logs.
9. Correlate request duration and upstream latency.
10. Verify the shared memory zone has sufficient capacity.
11. With multiple Nginx replicas, account for total concurrency spread across instances.
12. Inspect client NAT, proxy chains, and retry behavior.

## 17. Design Checklist

### Defining the Counting Unit

1. Determine whether you need to limit transport connections or request concurrency.
2. For HTTP/1.1, account for multiple TCP connections and keepalive reuse.
3. For HTTP/2, remember each concurrent request stream is one `limit_conn` slot.
4. For HTTP/3, remember each concurrent request stream is one `limit_conn` slot.
5. Do not count UDP datagrams or QUIC connections as one HTTP request.
6. Do not count idle keepalive as active requests.
7. Remember requests are counted only after reading full request headers.

### Choosing Keys and Quotas

8. Choose per-IP, per-vhost, or identity keys according to goal.
9. Evaluate NAT, VPN, CDN, and proxy impacts.
10. Use RealIP only with accurate trusted proxy CIDRs.
11. Never use raw tokens/passwords/cookies as keys.
12. Combine per-IP and per-vhost if protecting both clients and overall backend.
13. Check zone size and expected key counts.
14. Remember zones are not shared across independent Nginx instances.

### Configuration and Operations

15. Place `limit_conn_zone` in the `http` context.
16. Place `limit_conn` in appropriate `server`/`location` blocks.
17. When a location has its own `limit_conn`, redeclare every parent limit to retain.
18. Choose an appropriate `limit_conn_status`; default is 503.
19. Use dry-run before enforcing if traffic baseline is unclear.
20. Log `$limit_conn_status`.
21. Use `limit_req` separately if request rate limiting is needed.
22. Use appropriate timeouts to handle slow headers/bodies and long requests.
23. Distinguish `limit_conn` from `worker_connections` and protocol stream limits.

### Testing

24. Test HTTP/1.1 multiple parallel connections.
25. Test HTTP/2 single connection with multiple streams.
26. Test HTTP/3 single QUIC connection with multiple streams if supported.
27. Test completed requests and idle keepalive.
28. Test multiple clients behind the same NAT.
29. Test RealIP with trusted proxies and spoofed-header requests.
30. Test dry-run and enforcement.
31. Test multiple Nginx replicas to establish quota scope.
32. Run `nginx -t` before reloading and monitor logs post-rollout.

~~~mermaid
flowchart TD
    A["Choose limiting policy"] --> B{"What do you want to limit?"}
    B -->|"Requests in progress"| C["limit_conn"]
    B -->|"Request rate"| D["limit_req"]
    B -->|"Sockets/process"| E["worker_connections / OS"]
    C --> F["Choose key and shared zone"]
    F --> G["Identify HTTP/1.1, H2, H3 protocol"]
    G --> H["Dry-run and logging"]
    H --> I{"False rejections?"}
    I -->|"Yes"| J["Tune key/quota/NAT"]
    I -->|"No"| K["Enforce and monitor"]
~~~

## 18. Self-Check Questions

**Question 1.** Does `limit_conn` count a TCP connection as soon as the handshake finishes?

**Question 2.** Which conditions cause a connection to be counted by HTTP `limit_conn`?

**Question 3.** Why does an idle keepalive connection not occupy a `limit_conn` slot?

**Question 4.** In HTTP/1.1, how is a keepalive connection reused for sequential requests counted?

**Question 5.** How does HTTP/2 multiplexing change `limit_conn` counting?

**Question 6.** An HTTP/2 TCP connection has 8 active request streams. How many `limit_conn` slots if all share the same key?

**Question 7.** Over what transport does HTTP/3 run and what is its multiplexing unit?

**Question 8.** Why can a single QUIC connection with multiple streams still exceed `limit_conn`?

**Question 9.** Is a UDP datagram an HTTP/3 request?

**Question 10.** How does `http3_max_concurrent_streams` differ from `limit_conn`?

**Question 11.** In which context is `limit_conn_zone` placed?

**Question 12.** Why use `$binary_remote_addr` instead of `$remote_addr`?

**Question 13.** Can multiple `limit_conn` directives be set for the same request?

**Question 14.** When a location declares its own `limit_conn`, are limits from `server` inherited?

**Question 15.** What is the default `limit_conn_status`?

**Question 16.** Does `limit_conn_dry_run on` reject over-threshold requests?

**Question 17.** What statuses can `$limit_conn_status` have?

**Question 18.** Why can multiple users behind NAT be limited together?

**Question 19.** When Nginx sits behind a load balancer, what must be configured to count accurately by client IP?

**Question 20.** Why not use raw bearer tokens as `limit_conn` keys?

**Question 21.** How does `limit_conn` differ from `limit_req`?

**Question 22.** How does `worker_connections` differ from `limit_conn`?

**Question 23.** Does a shared memory zone share state across multiple Nginx replicas?

**Question 24.** Why are slow request headers not yet counted by `limit_conn`?

**Question 25.** If the backend is slow, do requests waiting on upstream still occupy slots?

### Reference Answers

1. No. It is counted only when a request is being processed and all request headers have been read.
2. The server is processing a request and has finished reading full headers.
3. Because there is no request actively being processed on that connection.
4. An active request occupies one slot; once complete, the slot is freed even though TCP keepalive remains open.
5. Each concurrent request stream is treated as a separate connection for `limit_conn` purposes.
6. Eight slots, if all eight requests are actively processing and share the same key.
7. HTTP/3 runs over QUIC/UDP and multiplexes request streams.
8. Because the module counts each active request, not merely one QUIC transport connection.
9. No. A datagram is a UDP/QUIC-layer packet, not an HTTP request unit.
10. `http3_max_concurrent_streams` limits streams on one QUIC connection; `limit_conn` limits active requests per key on an Nginx instance.
11. `http` context.
12. Binary addresses have fixed size (4 bytes for IPv4, 16 bytes for IPv6), saving zone memory.
13. Yes. You can simultaneously limit per IP and per virtual host.
14. No; if a location has any custom `limit_conn`, parent `limit_conn`s are not inherited.
15. 503.
16. No. It records the over-threshold status while still letting the request proceed.
17. `PASSED`, `REJECTED`, and `REJECTED_DRY_RUN`.
18. Multiple users share the same source IP address and thus share the same key.
19. Configure RealIP trusting only genuinely managed proxies (e.g., `set_real_ip_from` and `real_ip_header`), while restricting direct origin access.
20. Tokens are sensitive credentials with high cardinality and rotation; use stable authenticated identities.
21. `limit_conn` caps concurrently running requests; `limit_req` caps incoming request rate.
22. `worker_connections` limits sockets/connections opened by a worker; `limit_conn` counts active requests per key.
23. No. Shared memory zones are shared only among workers inside the same Nginx instance.
24. Because the module counts only after reading full request headers; use `client_header_timeout` and network-layer protection for that case.
25. Yes. The request is still processing and thus keeps occupying a slot until completion.

## 19. References

- [Nginx HTTP Limit Conn Module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html) — counting conditions, HTTP/2/HTTP/3 semantics, zones, dry-run, status, and `limit_conn_status` variable.
- [Nginx HTTP Limit Req Module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) — request rate limiting via leaky bucket.
- [Nginx HTTP/2 Module](https://nginx.org/en/docs/http/ngx_http_v2_module.html) — HTTP/2 and concurrent stream limits.
- [Nginx HTTP/3 Module](https://nginx.org/en/docs/http/ngx_http_v3_module.html) — QUIC, HTTP/3, `http3_max_concurrent_streams`, and build conditions.
- [Nginx HTTP RealIP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html) — determining client address through trusted proxies.
- [Nginx Core Module](https://nginx.org/en/docs/ngx_core_module.html) — `worker_connections` and process/connection limits.
- [nghttp2 h2load documentation](https://nghttp2.org/documentation/h2load.1.html) — load generation with one client and multiple concurrent streams; HTTP/3 when built with support.

**Conclusion:** Nginx `limit_conn` limits the number of requests being processed per key after full request headers are read. In HTTP/1.1, active requests generally correspond to one TCP connection; in HTTP/2 and HTTP/3, multiple active requests can reside on a single transport connection and each request still occupies its own slot. Pick appropriate keys, account for NAT and trusted proxies, combine per-client with per-vhost if needed, and distinguish concurrency limits from request rate, socket limits, and protocol stream limits.
