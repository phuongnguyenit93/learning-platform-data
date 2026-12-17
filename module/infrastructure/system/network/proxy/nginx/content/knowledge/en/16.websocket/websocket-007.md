# Balancing Long-Lived Connections and the Impact of Upstream Redeployments

## 1. Why Does WebSocket Change How Load Balancing Works?

A standard HTTP request typically completes quickly: the client sends a request, Nginx forwards it to a backend, receives a response, and finishes. WebSocket starts with an HTTP handshake, yet once upgraded successfully, the connection stays open so both sides can exchange bidirectional data over a long period.

For example, a chat application has 12,000 users keeping WebSockets open through Nginx. Each connection is bound to a specific backend:

~~~text
Client A ── WebSocket ──> Nginx ──> API instance 1
Client B ── WebSocket ──> Nginx ──> API instance 2
Client C ── WebSocket ──> Nginx ──> API instance 1
~~~

When deploying a new version, backend instance 1 is replaced. Open connections to that instance do not automatically move to the new instance. Nginx cannot migrate TCP state, WebSocket sessions, and in-flight application data to another backend as if no interruption occurred.

Therefore, the problem has two distinct parts:

1. **Balancing new connections:** choosing an appropriate backend when a client initiates a WebSocket handshake.
2. **Handling existing connections:** draining, controlled closure, reconnecting, and restoring state when upstreams are redeployed.

In the **NETWORK_PROXY_NGINX** module, this content helps design WebSocket reverse proxying, upstream load balancing, timeouts, connection limits, logging, rolling deployments, and troubleshooting when backends change.

**Learning objectives:** after this lesson, learners can configure a WebSocket proxy, explain why long-lived connections make load distribution differ from short HTTP requests, select appropriate upstream algorithms, plan connection draining during deploys, handle client reconnects, and monitor the health of both Nginx and backends.

## 2. WebSocket Handshake and When a Connection Becomes a Tunnel

### 2.1. Handshake Starts with HTTP

For WebSocket over HTTP/1.1, the client sends a request with protocol-upgrade headers:

~~~http
GET /ws/ HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.test
~~~

If the backend accepts the handshake, the response typically includes:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: ...
~~~

After the `101 Switching Protocols` response, the connection switches to exchanging bidirectional WebSocket frames. Nginx operates as a proxy tunnel between client and backend.

### 2.2. One Handshake Is Load Balanced; Subsequent Frames Are Not Rebalanced

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    C->>N: HTTP GET /ws/ + Upgrade
    N->>A: Forward handshake
    A-->>N: 101 Switching Protocols
    N-->>C: 101 Switching Protocols
    loop Throughout WebSocket lifetime
        C->>N: WebSocket frame
        N->>A: Forward frame
        A-->>N: WebSocket frame
        N-->>C: Forward frame
    end
~~~

Nginx picks a backend during handshake processing. Once the tunnel is open, subsequent frames on that connection continue passing through the same upstream. Algorithms such as `round_robin`, `least_conn`, or `hash` are not re-evaluated for each WebSocket message.

This is a major difference from short HTTP APIs: a backend might receive few new handshakes while still holding many long-running connections.

### 2.3. Upgrade Headers Must Be Forwarded

`Upgrade` and `Connection` are hop-by-hop headers. Nginx does not automatically forward them like standard headers in all reverse proxy configurations; they must be explicitly re-set to enable the WebSocket tunnel.

In the `http` context:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

Inside `server`:

~~~nginx
location /ws/ {
    proxy_pass http://ws_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
}
~~~

`map` must be declared in the `http` context, not inside `server` or `location`. `proxy_http_version 1.1` is stated explicitly so the handshake configuration is compatible with HTTP/1.1 upstreams.

If headers are missing or the backend does not support WebSocket, the client may receive a normal HTTP response instead of `101`, or the handshake fails. Never try to fix those errors by raising timeouts.

### 2.4. HTTP/2 and WebSocket

The `Upgrade` pattern above describes WebSocket handshakes over HTTP/1.1. WebSocket over HTTP/2 uses the Extended CONNECT mechanism per RFC 8441, which has separate support requirements on client, proxy, and server. Do not assume that merely enabling HTTP/2 on a virtual host makes an HTTP/1.1 `Upgrade` configuration cover every method of connecting WebSocket over HTTP/2. Verify your Nginx version, frontend protocol, and deployed backend.

## 3. Why Can Round Robin Distribute WebSockets Unevenly?

Suppose Nginx has three backends A, B, and C and uses round robin:

~~~nginx
upstream ws_pool {
    server 10.10.0.11:8080;
    server 10.10.0.12:8080;
    server 10.10.0.13:8080;
}
~~~

With short HTTP requests, each request finishes quickly, so distributing requests evenly tends to equalize handled requests. However, WebSockets hold connections open for a long time:

| Backend | New Connections in 1 Minute | Connections Still Open After 30 Minutes |
| --- | ---: | ---: |
| A | 1,000 | 4,500 |
| B | 1,000 | 2,200 |
| C | 1,000 | 1,100 |

Figures are illustrative only. Even though each backend received the same number of new connections in an interval, varying connection lifetimes can produce wide skew in open connection counts.

One user may keep a WebSocket open for hours while another closes a tab after seconds. Round robin distributes only **new handshakes**; it never rebalances existing connections.

### 3.1. `least_conn` Usually Fits Long-Lived Connections Better

`least_conn` selects the peer with fewer active connections in the group, based on the state observed by Nginx:

~~~nginx
upstream ws_pool {
    least_conn;
    server 10.10.0.11:8080;
    server 10.10.0.12:8080;
    server 10.10.0.13:8080;
}
~~~

When a new handshake arrives, Nginx favors the backend currently holding fewer connections. This usually balances open WebSocket counts better than plain round robin.

However, `least_conn` does not fully know:

- How much CPU or memory each connection consumes.
- Whether a connection sends messages continuously or sits mostly idle.
- Whether a backend is waiting on a database, queue, or dependency.
- Whether a few connections carry far heavier message traffic than many others.

If workloads vary heavily, enforce per-user/tenant limits, measure backend resource usage, or design application-layer admission control.

### 3.2. Sharing Upstream State Across Workers Using `zone`

Nginx can use a shared memory zone for an upstream:

~~~nginx
upstream ws_pool {
    zone ws_pool 64k;
    least_conn;
    server 10.10.0.11:8080;
    server 10.10.0.12:8080;
    server 10.10.0.13:8080;
}
~~~

`zone` allows workers within the same Nginx instance to share runtime state of the upstream group. This is useful when multiple workers select backends concurrently and need a consistent view of connection counts.

This `zone` is not a distributed state store across multiple Nginx servers. If you run multiple edge nodes, each node still has its own upstream state unless another mechanism is designed.

### 3.3. Limiting Connections Per Peer

You can set `max_conns` to cap active connections to a backend:

~~~nginx
upstream ws_pool {
    zone ws_pool 64k;
    least_conn;

    server 10.10.0.11:8080 max_conns=2000;
    server 10.10.0.12:8080 max_conns=2000;
    server 10.10.0.13:8080 max_conns=2000;
}
~~~

For WebSocket, each upgraded tunnel is an active upstream connection for its entire lifetime. Once a peer reaches the limit, Nginx must pick another peer if available; if no eligible peer remains, new handshakes can fail.

Several points to keep in mind:

- Use `zone` so connection count state is shared across workers; without a shared zone, limits apply per worker and actual totals can exceed the configured number.
- `max_conns` is not the system-wide file descriptor limit.
- Set limits below measured backend capacity, leaving headroom for normal HTTP requests or internal tasks.
- `max_conns` does not automatically close existing WebSockets when you lower the limit.

Never use `max_conns=2000` just because an example uses that number. Size it from memory, CPU, socket limits, backend worker count, and actual concurrency.

## 4. A Load-Balanced Nginx WebSocket Configuration

The following example describes Nginx doing TLS termination on the frontend and forwarding WebSockets over HTTP to three backends. Place `map` and `upstream` in the `http` context; `server` also belongs in the `http` context.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream ws_pool {
        zone ws_pool 64k;
        least_conn;

        server 10.10.0.11:8080 max_conns=2000;
        server 10.10.0.12:8080 max_conns=2000;
        server 10.10.0.13:8080 max_conns=2000;
    }

    server {
        listen 443 ssl;
        server_name ws.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        location /ws/ {
            proxy_pass http://ws_pool;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 5s;
            proxy_send_timeout 75s;
            proxy_read_timeout 75s;
            send_timeout 45s;
        }
    }
}
~~~

This is an illustrative configuration and will not run as-is without valid certificates, actual backends listening at the declared addresses, and an application supporting WebSocket at `/ws/`.

Purpose of each choice:

1. `least_conn` distributes **new handshakes** based on active connection count.
2. `zone` shares peer state across workers of an Nginx instance.
3. `max_conns` caps active connections per backend via the upstream mechanism.
4. `Upgrade` and `Connection` forward the protocol-upgrade request.
5. `proxy_read_timeout` limits the interval between Nginx reads from upstream.
6. `proxy_send_timeout` limits the interval between Nginx writes to upstream.
7. `send_timeout` limits the interval between Nginx response/data writes to the client.

These timeouts are intervals between consecutive read/write operations, not maximum durations for the entire WebSocket. If the backend sends no data for a long period, the tunnel can be closed by `proxy_read_timeout`.

## 5. Heartbeats and Timeouts for Long-Lived Connections

### 5.1. Why Does WebSocket Need Heartbeats?

A WebSocket may send no application messages for several minutes. During that time, Nginx, firewalls, NATs, or intermediate load balancers can consider the idle connection unneeded and close it.

WebSocket defines control frames:

- **Ping:** sent by one side to verify the peer is still active.
- **Pong:** sent by the receiver in response to ping.
- **Close:** both sides perform the connection-closing handshake.

The backend can send periodic pings. Nginx receives data from upstream and forwards the frames to the client; this resets the upstream read wait timer. Nginx documentation notes that `proxy_read_timeout` can be extended either by raising the timeout or by having the WebSocket server send periodic ping frames.

For example, the backend sends ping every 25 seconds and Nginx sets `proxy_read_timeout 75s`. The interval must be short enough not to exceed the timeout and should account for jitter, system load, and timeouts of other proxies.

**Note for browsers:** the standard JavaScript WebSocket API does not provide a method for web apps to proactively send Ping control frames. Browsers typically reply Pong automatically upon receiving Ping from the server. If the app needs message-layer heartbeats, it can send dedicated application messages, while distinguishing them from WebSocket Ping/Pong control frames.

### 5.2. Timeouts Have Directional Meaning

| Directive | What Nginx Is Waiting On | Impact |
| --- | --- | --- |
| `proxy_connect_timeout` | Establishing connection to backend | Primarily affects handshake startup |
| `proxy_send_timeout` | Interval between data writes to backend | Triggers when client sends data and upstream cannot accept fast enough |
| `proxy_read_timeout` | Interval between data reads from backend | Closes tunnel if upstream fails to send data/heartbeats on time |
| `send_timeout` | Interval between data writes to client | Closes connection if client stops receiving data long enough |

`client_body_timeout` applies primarily before an HTTP request completes; it is not a timeout governing the entire WebSocket lifecycle after the handshake upgrades.

### 5.3. Do Not Reflexively Set Infinite Timeouts

Raising `proxy_read_timeout` to many hours reduces idle disconnects, yet also lets dead connections or hung backends linger longer if proper heartbeat/health detection is absent.

A solid design combines:

- Periodic Ping/Pong or heartbeats.
- Timeouts long enough for the heartbeat interval and expected latency.
- Checks verifying clients are truly active.
- Concurrent connection limits.
- Procedures to close connections on deploy or when user access is revoked.

## 6. Upstream Redeployment: What Happens to Open Connections?

### 6.1. Changing IPs or Replacing Containers Does Not Migrate WebSockets

Suppose a client connected through Nginx to backend A at `10.10.0.11:8080`. Then the system replaces container A with container A2 at a new IP.

DNS or service discovery may update the service name to the new IP, yet the current WebSocket tunnel is established on a TCP connection to the old IP. Nginx cannot simply change the destination address mid-stream and continue forwarding frames while keeping the session intact.

Possible outcomes:

- The old connection keeps working if the old backend stays running during a drain phase.
- The connection closes when the old backend stops or the network socket resets.
- The client receives a close frame if the application closes cleanly in a controlled manner.
- The client detects the dead connection only after some delay if heartbeats are absent.

**DNS updates affect only address resolution for new connections**, not the peer of an already-open TCP connection.

### 6.2. Failover Differs from Reconnect

~~~mermaid
flowchart TD
    C["Open client WebSocket"] --> N["Nginx tunnel"]
    N --> A["Backend A"]
    A --> D{"A deployed/terminated"}
    D --> E["Current tunnel closes"]
    E --> F["Client detects close/disconnect"]
    F --> G["Client reconnects with backoff"]
    G --> H["Nginx selects an available backend"]
    H --> B["Backend B or A2"]
    B --> I["App authenticates and restores state"]
~~~

Upstream failover can select another backend for a new handshake if the initial request fails before upgrading. Once `101 Switching Protocols` is received, however, the connection is a tunnel; Nginx cannot forward subsequent frames to another peer like retrying a new HTTP request.

A client reconnect is **a new WebSocket connection**, with a new handshake that can be balanced onto a different backend.

## 7. Backend Draining Procedure Before Deployment

The goal of draining is stopping new connections on the backend about to be replaced, giving open connections a chance to finish cleanly, and only then stopping the process.

A typical workflow includes:

1. **Mark the backend not ready for new connections.** In Kubernetes, readiness and EndpointSlice/Service update endpoint state; with static Nginx upstreams, update membership or control traffic per deployment method.
2. **Wait for distribution layers to stop routing new handshakes to the old backend.** Verify propagation across service discovery, load balancers, or Nginx config.
3. **Notify open WebSocket connections.** The application can emit a maintenance event or a close frame with an appropriate code, e.g., `1012 Service Restart`.
4. **Let clients reconnect in a controlled manner.** Clients use exponential backoff with jitter to avoid thousands returning simultaneously.
5. **Wait for the configured drain window.** Monitor remaining connections, in-flight messages, and unfinished tasks.
6. **Stop the old backend after the deadline.** If connections remain, policy decides whether to force-close or extend drain within allowed bounds.
7. **Confirm new backends are ready.** Then monitor handshake success, connection distribution, and application errors.

### 7.1. Readiness Does Not Automatically Close Old Connections

When a Kubernetes pod transitions to NotReady, the Service can stop picking that pod for new connections per endpoint state. However, already-established TCP connections to the pod can remain open.

Thus, readiness solves only half the problem: **stopping new connections from reaching the backend**. The application still needs to drain and handle existing connections before process termination.

In Docker Compose or VM environments with static Nginx upstreams, IP/membership updates also depend on how Nginx is updated. Never assume Nginx automatically detects every container change just because the service name stayed the same.

### 7.2. Intentional Close Frames

A WebSocket application can send a Close frame before shutting down. For example:

~~~text
Close code: 1012
Reason: Service restart
~~~

Code `1012` denotes Service Restart. Clients can use this signal to start their reconnect workflow. If the app does not send close frames or the backend crashes abruptly, clients may see only abnormal closure or a network error.

Do not send a maintenance notice and close immediately while messages are still in flight. Allow time to finish active message processing and delivery acknowledgements.

### 7.3. Deadline-Bounded Draining

A backend should not wait forever for all clients to close on their own. Policy example:

| Phase | Action |
| --- | --- |
| T-60 seconds | Mark backend unavailable for new connections |
| T-45 seconds | Send impending maintenance notice to open WebSockets |
| T-30 seconds | Send Close `1012` to connections not yet ended |
| T-0 | Drain deadline reached; stop backend per procedure |

Timings are examples only. Real systems choose intervals based on message processing times, SLOs, connection counts, and allotted shutdown windows.

## 8. Nginx Graceful Reload and WebSocket Connections

### 8.1. Reloading Config Differs from Force Restart

When Nginx receives a reload signal (e.g., `nginx -s reload`), the master process validates configuration and spawns new workers if valid. New workers begin accepting connections under the new config; old workers stop accepting new connections and continue handling existing connections during graceful shutdown.

For WebSocket:

- Open connections generally stay attached to old workers.
- New workers receive new handshakes.
- Old workers continue holding tunnels until connections finish or the shutdown deadline applies.
- With thousands of long-lived WebSockets, old workers can stay alive long after reload.

This is intentional behavior of graceful reload to minimize disruption during config changes. It does not mean connections migrate to new workers.

### 8.2. `worker_shutdown_timeout`

Nginx provides the `worker_shutdown_timeout` directive in the main context:

~~~nginx
worker_processes auto;
worker_shutdown_timeout 30s;

events {
    worker_connections 8192;
}
~~~

This directive sets a deadline for worker graceful shutdown. When the deadline expires, Nginx attempts to close open connections to finish shutting down.

If set too short, many WebSockets may close simultaneously upon reload. If set too long or left unbounded, old workers can linger while holding resources. Balance drain duration against deployment needs and resource limits.

`worker_shutdown_timeout` is not a normal WebSocket timeout and does not replace heartbeats or upstream timeouts. It applies only while workers are shutting down.

### 8.3. Updating Upstream Membership

When removing an old backend from a pool:

1. Prepare new backends and verify readiness.
2. Update upstream configuration so new workers stop picking the old backend for new handshakes.
3. Validate configuration with `nginx -t`.
4. Reload Nginx per deployment procedure.
5. Monitor old workers and remaining WebSockets pinned to the old backend.
6. Stop the old backend only after drain completes or the deadline expires.

If the backend stops before Nginx stops sending new handshakes, users see errors. If stopped right after reload while old workers still hold many tunnels, existing connections drop.

## 9. Client Reconnect and State Recovery

### 9.1. Reconnect Must Use Backoff and Jitter

When a backend restarts, thousands of clients may lose connections together. If all reconnect immediately, the newly started backend can be overwhelmed by a handshake surge (thundering herd).

A common strategy:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
~~~

Example:

| Attempt | Base Wait | Effective Wait |
| ---: | ---: | --- |
| 1 | 1 second | 1–2 seconds |
| 2 | 2 seconds | 2–4 seconds |
| 3 | 4 seconds | 4–6 seconds |
| 4 | 8 seconds | 8–10 seconds |

Numbers are illustrative only. Clients should enforce a max delay cap, a policy to reset retry counts once the connection stays healthy, and handling for close codes indicating unrecoverable errors.

### 9.2. Reconnect Does Not Automatically Recover Lost Messages

WebSocket provides a bidirectional channel, not application-level exactly-once delivery. When a connection closes while sending or processing a message, the client may not know whether the backend processed it successfully.

Applications must decide:

- Which messages were acknowledged by the server?
- Can the client resend unacknowledged messages?
- Do messages carry unique IDs/sequence numbers?
- Can the backend detect duplicate messages?
- Can clients resume from the last event/message offset?
- Does session state live on the old backend or is it shared across instances?

For example, a chat client can send `last_received_event_id` on reconnect so the server replays missing events. For commands with side effects, use message IDs/idempotency keys to avoid duplicate execution.

### 9.3. Re-Authenticating on Reconnect

A new connection must perform a handshake and authenticate under current policy. Cookies may have expired, access tokens may have expired while the WebSocket was open, or user permissions may have been revoked.

Never allow reconnects to bypass authentication automatically just because the client previously held a valid connection. The application must verify identity/permissions on the new handshake and enforce re-authentication or closure when permissions change.

## 10. Session Affinity and Application State

### 10.1. When Is Affinity Needed?

Some systems hold connection state in backend memory. If a client reconnects to a different backend, the new backend lacks the old session.

Affinity can be considered, for example:

~~~nginx
upstream ws_pool {
    hash $remote_addr consistent;
    server 10.10.0.11:8080;
    server 10.10.0.12:8080;
    server 10.10.0.13:8080;
}
~~~

`hash $remote_addr consistent` hashes by client IP address using consistent hashing to minimize remappings when membership changes.

However, affinity has trade-offs:

- Many users behind the same NAT/proxy concentrate onto one backend.
- Clients switching networks map to different backends.
- When a backend leaves the pool, mappings for some clients change.
- Affinity does not restore state if the backend holding the session was deleted.
- It does not balance based on actual per-connection resource consumption.

`ip_hash` can also provide IP-based affinity in matching cases, yet does not solve all issues above. Never use affinity to replace a shared session store or message broker if the application needs true cross-backend resilience.

### 10.2. Shared State and Pub/Sub

For multi-replica chat, notification, or live dashboard apps, a common architecture is:

~~~mermaid
flowchart TB
    C1["Client A"] --> N["Nginx"]
    C2["Client B"] --> N
    N --> A["WebSocket backend A"]
    N --> B["WebSocket backend B"]
    A <--> Q["Shared pub/sub broker"]
    B <--> Q
    A <--> DB["Shared state / database"]
    B <--> DB
~~~

When a client reconnects from backend A to B, B restores state from shared storage/broker. Backends still manage subscriptions, access permissions, and message ordering.

Publishing a message to a broker does not automatically guarantee clients received it; applications need acknowledgements, replay, or persisted offsets when high reliability is required.

### 10.3. Handshake Security and Long-Lived Connections

The initial WebSocket handshake is still an HTTP request, so the application must verify identity and access permissions from the start. For browsers, validate the `Origin` header against an allowlist; do not accept every origin simply because the request passed through Nginx.

`Origin` signals the initiating web page, **not user authentication**. Standard CORS policies also do not replace WebSocket Origin validation and authorization. Use session cookies or tokens per proper design, avoiding placing sensitive bearer tokens in query strings since URLs appear in logs and observability tools.

A connection can outlive the initial access token or the duration of a user's permissions. Applications must decide how to re-authenticate, renew permissions, or proactively close connections when sessions expire or are revoked. Every message must still be authorized by user, tenant, and action type; authentication at handshake does not mean all subsequent messages are authorized.

For public deployments, use `wss://` to protect data on the client → Nginx hop. If Nginx also uses TLS to upstream, verify backend certificates and identity separately; frontend TLS does not automatically protect the Nginx → backend hop.

## 11. Resource Limits When Holding Thousands of Connections

### 11.1. `worker_connections` and File Descriptors

Example:

~~~nginx
worker_processes auto;

events {
    worker_connections 8192;
}
~~~

`worker_connections` is the maximum number of concurrent connections one worker can open per config. For WebSocket reverse proxying, each tunnel typically requires at least:

1. One socket from client to Nginx.
2. One socket from Nginx to upstream.

Therefore, actual connection capacity is lower than `worker_connections` when counted in proxied WebSockets. This is only an upper bound estimate; normal HTTP connections, listening sockets, other upstreams, and file descriptors also consume resources.

Also verify process/OS file descriptor limits such as systemd `LimitNOFILE`, container limits, and kernel capacity. Raising `worker_connections` without raising file descriptor limits accordingly may fail to yield expected connection counts.

### 11.2. Per-Client `limit_conn`

You can cap concurrent connections from a single IP:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=ws_per_ip:10m;

    server {
        listen 8088;

        location /ws/ {
            limit_conn ws_per_ip 20;
            proxy_pass http://ws_pool;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
        }
    }
}
~~~

A limit of 20 connections per IP address is just a sample policy. If many users share a NAT or corporate proxy, they share one IP and hit the shared cap. In multi-tenant systems, limiting by authenticated user ID may be more accurate, provided the variable and authentication timing are designed properly.

`limit_conn` does not replace total backend connection caps, admission control, or application message rate limiting.

### 11.3. Connection Count Does Not Reflect Total Load

A backend holding 1,000 idle WebSockets may be lighter than one holding 200 connections continuously sending large messages and querying databases. Monitor:

- Open connections per backend and per tenant.
- Messages/second, bytes/second, and message sizes.
- CPU, RAM, event loop lag, and file descriptor count.
- Ping/Pong RTT and connection close rates.
- Reconnect rates, handshake failures, and message delivery delays.
- Pub/sub queues and database latency.

`least_conn` is a helpful balancing signal, not a model quantifying full application cost.

## 12. Logging and Observing WebSocket Connections

### 12.1. Handshake and Connection Duration Logs

In the `http` context:

~~~nginx
log_format ws_trace
    '$remote_addr "$request" status=$status '
    'connection=$connection requests=$connection_requests '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect="$upstream_connect_time"';
~~~

In `server`:

~~~nginx
access_log /var/log/nginx/websocket-access.log ws_trace;
error_log /var/log/nginx/websocket-error.log warn;
~~~

For WebSocket, access logs are typically written when the request completes or connection closes. Hence `$request_time` can approximate the tunnel's lifetime, not just handshake duration.

Useful fields:

| Variable | Meaning |
| --- | --- |
| `$status` | Handshake/response status, usually 101 when upgrade succeeds |
| `$request_time` | Request processing time until log write; for tunnels, reflects connection lifetime |
| `$upstream_addr` | Backend that received the handshake |
| `$upstream_status` | Upstream status, usually 101 if handshake succeeded |
| `$upstream_connect_time` | Time to connect to the backend |
| `$connection` | Per-worker connection sequence number |
| `$connection_requests` | Number of requests on one connection |

Access logs do not record individual WebSocket frames. To track message delivery, close codes, user IDs, or rooms/subscriptions, the application must provide suitable instrumentation; never log tokens or private contents carelessly.

### 12.2. Distinguishing Handshake Errors from Post-Upgrade Errors

| Symptom | Phase | Where to Check |
| --- | --- | --- |
| Did not receive `101` | HTTP handshake | Upgrade/Connection headers, path, auth, backend route |
| Received `502` opening WebSocket | Upstream connect/handshake | Error log, backend listener, peer availability |
| Connection opened then closed after ~60 seconds | Idle tunnel | `proxy_read_timeout`, ping/heartbeat, intermediate proxies |
| Connection dropped immediately on deploy | Old backend stopped or socket reset | Drain, termination grace, close frames |
| Only one backend accumulates connections | Unbalanced handshake distribution | Upstream algorithm, `least_conn`, peer health |
| Reconnect storm after rollout | Clients lack backoff/jitter | Client reconnect policy and rollout pacing |
| Connection reconnects yet loses state | Session/message state lived only on old backend | Shared state, replay, affinity, and application logs |

### 12.3. Request ID and Correlation

You can forward request IDs from Nginx to the backend:

~~~nginx
location /ws/ {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    # Upgrade headers configured as shown earlier.
}
~~~

For long-lived WebSockets, one request ID identifies only the initial handshake. To correlate later messages, the application should generate its own connection/session ID linked to the initial request ID and handle sensitive data safely.

## 13. Hands-On Lab Testing

### 13.1. Preparing the Topology

Assume:

- Lab Nginx listens on `127.0.0.1:8088`.
- Backend A listens on `127.0.0.1:9001`.
- Backend B listens on `127.0.0.1:9002`.
- Both backends expose the same `/ws/` WebSocket endpoint and return their instance name in messages.
- A client tool such as `websocat` or `wscat` is installed in the lab environment.

Both backends must be real WebSocket applications. An HTTP server returning JSON cannot prove a `101` handshake or bidirectional frame relaying.

### 13.2. Upstream and Server Configuration

~~~nginx
# Place in the http context.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_lab {
    zone ws_lab 64k;
    least_conn;
    server 127.0.0.1:9001 max_conns=100;
    server 127.0.0.1:9002 max_conns=100;
}

server {
    listen 127.0.0.1:8088;
    server_name localhost;

    location /ws/ {
        proxy_pass http://ws_lab;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 75s;
        proxy_send_timeout 75s;
        send_timeout 45s;
    }
}
~~~

This is a lab configuration. If Nginx already has an `http { ... }` block, place `map`, `upstream`, and `server` inside it rather than nesting another `http` block. `zone` and `max_conns` must be verified against your Nginx version/build.

### 13.3. Testing Configuration and Handshakes

~~~bash
nginx -V 2>&1
nginx -t
nginx -T
~~~

If the lab uses a dedicated prefix/config, pass `-p` and `-c` properly; `nginx -T` can contain internal information, so never share output carelessly.

Connect using `websocat`:

~~~bash
websocat -v ws://127.0.0.1:8088/ws/
~~~

Or using `wscat`:

~~~bash
wscat -c ws://127.0.0.1:8088/ws/
~~~

Send a message and confirm the backend responds. Open new connections repeatedly to observe `$upstream_addr` and how Nginx selects peers. Never conclude round robin or `least_conn` behavior from just two tries; open enough connections and watch active connection counts.

### 13.4. Simulating Backend Deployment

In the lab:

1. Open several WebSockets and record which backend instance each connection uses.
2. Stop assigning new connections to backend A using the appropriate membership/control mechanism.
3. Keep A running during the drain window; open new connections and confirm they route to the remaining backend.
4. Send Close `1012` from A or close remaining sessions cleanly.
5. Observe clients reconnect, re-authenticate, and restore state.
6. Stop A after the drain deadline; verify connections to B keep working.
7. Start a new instance A and confirm new handshakes can route to it once ready.

Immediately killing A only proves connections drop rather than verifying the drain workflow. Never stop production backends for lab exercises.

### 13.5. Simulating a Client Without Heartbeats

Temporarily configure `proxy_read_timeout 10s` and keep the backend from sending data for a long period. Observe the connection closing when no upstream data arrives within the timeout.

Then enable periodic Pings from the backend, e.g., every 3 seconds in the lab, and repeat. The connection stays open as long as intermediate layers allow. Never use overly aggressive ping intervals in production without evaluating load and client behavior.

## 14. Design Mistakes and Fixes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using round robin and assuming connection counts stay balanced | Backends holding long-lived connections accumulate more sessions | Consider `least_conn`, shared zones, and per-backend metrics |
| Treating each WebSocket message as a newly balanced request | Misunderstanding Nginx peer selection | Remember peers are selected at handshake; tunnels stick to one backend |
| Restarting backends immediately on deploy | Drops all open tunnels pinned to that instance | Drain, close frames, and client reconnects |
| Updating only DNS after IP changes | Existing connections do not switch backends; Nginx may retain old IPs for new handshakes depending on resolver | Design service discovery/re-resolution and separate draining |
| Raising `proxy_read_timeout` without heartbeats | Dead connections can linger longer | Ping/Pong, timeouts, and dead-client detection |
| Setting `max_conns` too low | New handshakes may find no available peer slots | Calculate capacity and monitor active connections |
| Raising only `worker_connections` | Exhausts file descriptors or OS limits before hitting target | Verify `LimitNOFILE`, workers, and kernel resources |
| Treating IP affinity as shared sessions | Clients reconnecting to another backend still lose state | Shared session/store, broker, or resume mechanism |
| Clients reconnect immediately | Thundering herd after outages/deploys | Exponential backoff and jitter |
| Assuming Nginx graceful reload moves tunnels to new workers | Old connections remain attached to old workers | Drain and wait/close cleanly; understand `worker_shutdown_timeout` |
| Measuring only final HTTP status | Fails to reveal backend failures or rising reconnects | Log upstream, handshake rates, close codes, and app metrics |

## 15. Scenario Exercises and Solutions

### Exercise 1 — Why Is Round Robin Still Skewed?

Three backends receive the same number of new handshakes over 10 minutes. After one hour, backend A holds 5,000 WebSockets, B holds 2,000, and C holds 1,000.

**Answer:** Different connection lifetimes produce unequal open connection counts. Round robin distributes new handshakes and does not move already-open connections. Consider `least_conn` for new handshakes and monitor actual load.

### Exercise 2 — Does `least_conn` Balance Individual Messages?

A client sends 10,000 messages over an already-open WebSocket to backend A.

**Answer:** No. Nginx does not re-select an upstream peer for individual messages inside an upgraded tunnel. All frames stay on the connection bound to A until it closes.

### Exercise 3 — DNS Changes IP After Deploy

The name `ws-api` previously resolved to IP A and after deploy resolves to IP B. A client holds an open WebSocket to A.

**Answer:** New DNS can affect only new connections after Nginx resolves/applies the new address. Existing TCP/WebSocket tunnels stay on A; drain or close sessions and let clients reconnect.

### Exercise 4 — Readiness Is False Yet Backend Still Holds Sockets

A pod is marked NotReady and stops receiving new connections from the Service. It still holds 300 open WebSockets.

**Answer:** Readiness prevents or reduces selecting the pod for new connections, but does not automatically close established sockets. The backend must drain, send notices/Close frames, and let clients finish or reconnect before termination.

### Exercise 5 — Nginx Reloaded Yet Old Workers Have Not Exited

After `nginx -s reload`, old worker processes stay alive for 20 minutes.

**Answer:** Old workers may be holding open WebSockets or long-lived connections. Graceful reload lets old workers finish existing connections. Check remaining tunnel counts and `worker_shutdown_timeout`; never force-kill workers before understanding the impact.

### Exercise 6 — Why Is Jitter Needed?

After a deploy, 8,000 clients disconnect together and reconnect immediately.

**Answer:** Simultaneous handshakes can overload Nginx and backends. Exponential backoff with random jitter spreads reconnects over time; backends still need admission limits and authentication.

### Exercise 7 — Does Affinity Solve Lost Sessions?

An app uses `hash $remote_addr consistent`, yet backend A is removed from the pool.

**Answer:** Consistent hashing reduces remappings when membership changes, yet affected clients still map to another backend. If sessions live only in A's RAM, state is still lost. Shared state or session recovery is required.

### Exercise 8 — 60-Second `proxy_read_timeout`

The backend sends no frames for 70 seconds. The client keeps the tab open without sending messages.

**Answer:** Nginx may close the tunnel because the upstream read wait exceeded the common 60-second default timeout. Raise the timeout or have the backend send periodic Pings/heartbeats; also check CDN, load balancer, and firewall timeouts.

## 16. Checklist Before Deploying WebSocket Upstreams

### Handshake and Proxy

- [ ] Backend supports WebSocket on the matching route.
- [ ] Nginx forwards `Upgrade` and `Connection`.
- [ ] `proxy_http_version 1.1` is explicitly set for HTTP/1.1 upstreams.
- [ ] Virtual hosts and TLS certificates match hostnames.
- [ ] Authentication and `Origin` checks run at the appropriate layers.

### Load Balancing and Capacity

- [ ] Choose round robin, `least_conn`, or affinity matching the workload.
- [ ] Use `zone` if peer state must be shared across workers.
- [ ] `max_conns` matches backend capacity.
- [ ] `worker_connections` and file descriptors suffice for both client and upstream sockets.
- [ ] Enforce per-IP/user/tenant limits and monitor concurrent connections.

### Timeouts and Heartbeats

- [ ] `proxy_read_timeout` matches the Ping/heartbeat interval.
- [ ] `proxy_send_timeout` and `send_timeout` are evaluated separately per direction.
- [ ] Backend emits Pings or heartbeats if connections can stay idle long-term.
- [ ] Dead-client detection and session cleanup are in place.

### Deployment and Recovery

- [ ] New backends reach readiness before receiving connections.
- [ ] Old backends stop accepting new handshakes prior to termination.
- [ ] Drain window and connection-closure policy exist.
- [ ] Clients reconnect with exponential backoff and jitter.
- [ ] Message IDs/sequences or resume mechanisms exist if data recovery is needed.
- [ ] Essential state is shared or reconstructible on new backends.

### Observability

- [ ] Handshake statuses, upstream addresses, and connection durations are logged.
- [ ] Metrics track active connections per backend.
- [ ] Close codes, reconnect rates, ping RTT, and message throughput are monitored.
- [ ] Tokens, cookies, and private contents are never written to logs.

## 17. Conclusion

WebSocket turns a reverse proxy into a manager of **long-lived connections**, not merely a forwarder of short HTTP requests. Nginx selects an upstream at handshake time; after receiving `101 Switching Protocols`, every frame in the tunnel continues to the same backend. Consequently, round robin does not guarantee balanced open connections, whereas `least_conn`, shared zones, and connection limits help distribute new handshakes more evenly.

During upstream redeployments, DNS or new pool membership cannot migrate an already-open WebSocket. Reducing disruption requires coordinating readiness, draining, close frames, shutdown deadlines, backoff/jitter reconnects, and application state restoration. Nginx's graceful reload likewise keeps old workers alive for existing connections until they close or hit the shutdown timeout.

**A well-operated WebSocket system measures both open connections and message load, manages connection lifecycles, and designs reconnects into the application protocol.** Only when those three elements work together with Nginx upstreams can backend rollouts proceed smoothly without assuming long-lived connections magically jump to new servers.
