# WebSocket, SSE, or gRPC Disconnecting After a Period of Time

## 1. Understanding Prematurely Dropped Long-Lived Connections

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and error diagnostics in front of backends. WebSocket, Server-Sent Events (SSE), and gRPC streaming can all keep a request or connection open for extended periods. Therefore, an endpoint returning `200` or a WebSocket handshake returning `101` does not prove the session will stay alive long enough.

When a connection closes after some elapsed time, the cause typically lies in one of these layers:

- The application stops sending data or heartbeats for too long.
- Nginx closes the upstream connection due to read/send timeouts.
- The client cancels the request due to deadlines, read timeouts, or reconnect policies.
- A load balancer, CDN, ingress, API gateway, firewall, or NAT has a shorter idle timeout.
- A TLS/HTTP2 connection closes due to policy or error at an intermediate hop.
- An Nginx worker, container, or Pod restarts/terminates while holding the stream.
- The backend intentionally closes the stream, hits a session limit, or hits an error.
- The client reads too slowly, preventing the proxy from continuing to write data.

Crucially, timeouts measure different intervals. A 60-second timeout might bound gaps between reads, intervals between writes upstream, total RPC duration, or an idle timeout at a load balancer. You cannot fix everything by raising one single directive.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish idle timeouts, connect timeouts, read/send timeouts, and client deadlines.
2. Identify which hop closed a connection from timestamps and logs.
3. Properly understand `proxy_read_timeout`, `proxy_send_timeout`, and `send_timeout`.
4. Configure appropriate WebSocket heartbeats and timeouts.
5. Keep SSE streams alive via comment heartbeats and disabled proxy buffering.
6. Diagnose gRPC stream drops caused by `grpc_read_timeout`, deadlines, or HTTP/2/network policies.
7. Distinguish TCP keepalive, HTTP/2 PING, and application heartbeats.
8. Inspect timeouts at CDNs, load balancers, ingresses, firewalls, and NATs.
9. Analyze Nginx and backend logs for long-lived connections.
10. Test idle streams, slow clients, backend restarts, and graceful shutdowns.
11. Design reconnect/resume flows for stateful applications.
12. Build an explicit bounded timeout matrix instead of setting infinite timeouts.

## 2. Identifying Protocol and Where Connections Close

Before altering configurations, identify the connection type:

| Connection Type | Mechanism | Session-Sustaining Traffic |
| --- | --- | --- |
| WebSocket | HTTP Upgrade over HTTP/1.1 or extended CONNECT where HTTP/2 architecture supports it | Bidirectional frames, ping/pong, and application messages. |
| SSE | One long-lived HTTP response | `text/event-stream` events, comment heartbeats, and event IDs. |
| gRPC unary | One RPC with finite request/response | Single message exchange; normally not a long-lived stream. |
| gRPC server streaming | One request, multiple response messages | Continuous server messages or periodic application heartbeats. |
| gRPC client streaming | Multiple request messages, one response | Client continues sending messages to server. |
| gRPC bidirectional streaming | Bidirectional messages inside one RPC | Client and server exchange messages independently per protocol. |

Multi-hop request path:

~~~text
WebSocket / SSE / gRPC client
             |
             v
       CDN / WAF / LB
             |
             v
        Nginx edge
             |
             v
       Nginx upstream
             |
             v
        Application
             |
             v
         Dependencies
~~~

Each hop can enforce its own timeout. If Nginx sets 10 minutes yet a fronting load balancer closes connections after 60 seconds, clients still disconnect around 60 seconds. If a client sets a 30-second deadline, raising Nginx's timeout to 1 hour will not keep the RPC past the client's deadline.

### 2.1. Collecting Clues Before Editing

Record:

- Protocol, hostname, URI/service/method, and client version.
- Exact elapsed time from start until disconnect.
- Whether data flowed from server to client during that window.
- Whether data flowed from client to server.
- Whether disconnects happen when idle or even while messages flow.
- Whether the client received an HTTP status, gRPC status, WebSocket close code, or raw EOF/reset.
- Whether an Nginx reload, Pod rollout, backend restart, or network change occurred concurrently.
- Whether direct connections to the backend drop in the exact same way.

Repeatable elapsed times hold strong diagnostic value. Many sessions closing right around 60 seconds with zero traffic point to a default idle/read timeout or hop policy. Still, matching timings are only clues; confirm via logs and controlled comparison tests.

## 3. Distinguishing Timeout Types

| Timeout Type | What Interval Does It Measure? | Nginx Example | Symptom |
| --- | --- | --- | --- |
| Connect timeout | Time to establish upstream connection | `proxy_connect_timeout`, `grpc_connect_timeout` | Fails immediately on open or when backend refuses connections. |
| Read timeout | Wait between consecutive reads from upstream | `proxy_read_timeout`, `grpc_read_timeout` | Drops when upstream sends no data for the configured interval. |
| Upstream send timeout | Wait between consecutive writes from Nginx to upstream | `proxy_send_timeout`, `grpc_send_timeout` | Happens when upstream fails to read requests/streams fast enough. |
| Client send timeout | Wait between consecutive writes from Nginx to client | `send_timeout` | Client reads slowly or stops consuming data. |
| Client deadline | Total duration client allows for a request/RPC | Configured in client SDK | Client aborts even while Nginx/backend keep processing. |
| Edge idle timeout | Inactivity duration defined by LB/CDN/firewall | Network platform setting | Closes at a fixed interval outside Nginx. |
| Max connection lifetime | Maximum lifespan of a session | Gateway, proxy, or app policy | Closes despite active traffic. |
| Shutdown/drain timeout | Grace period when process/Pod stops | `worker_shutdown_timeout`, `terminationGracePeriodSeconds` | Closes during reloads, rollouts, or node drains. |

### 3.1. Read Timeouts Are Not Maximum Lifetimes

`proxy_read_timeout` and `grpc_read_timeout` limit the interval between two consecutive read operations from the upstream. They do not default to capping the total lifetime of a stream.

For example, `proxy_read_timeout 75s` lets a session run indefinitely as long as the upstream sends data regularly before silent gaps exceed 75 seconds. A stream can remain alive for hours with active messages/heartbeats if other hops also allow it.

Likewise, `proxy_send_timeout` and `grpc_send_timeout` cap gaps between consecutive writes upstream; `send_timeout` caps gaps between consecutive writes to the client. They are not total request deadlines.

### 3.2. Common Default Values

Many Nginx proxy/gRPC and send timeouts default to 60 seconds; `keepalive_timeout` commonly defaults to 75 seconds. Verify documentation for your exact version and inspect effective configurations, as packages, includes, or locations can override defaults.

Never confuse `keepalive_timeout` with an active stream's timeout. `keepalive_timeout` governs idle HTTP keep-alive connections awaiting the next request; upgraded WebSockets, active SSE responses, and running streaming RPCs rely on their own read/write timeouts.

### 3.3. Client and Application Total Deadlines

A client deadline is the maximum total wait time a caller tolerates. In gRPC, deadlines propagate per RPC and terminate calls even when TCP/HTTP2 stays healthy. Applications may also enforce maximum stream durations or session expirations.

Pick client deadlines matching business budgets covering queuing, backend processing, and data transfer. Avoid infinite deadlines just to hide failures. For WebSocket/SSE, clients usually use reconnect policies rather than RPC deadlines, though browsers, SDKs, apps, or gateways can still impose maximum durations.

## 4. Mapping Timeouts Across Every Hop

Before editing anything, tabulate the actual path:

| Hop | Config to Inspect | Question |
| --- | --- | --- |
| Client | Request timeout, RPC deadline, socket timeout, reconnect policy | Does the client cancel first? |
| CDN/WAF | Origin timeout, idle timeout, maximum connection duration | Does the CDN close idle or aged-out connections? |
| Load balancer | Idle timeout, backend response timeout, drain timeout | Does the LB sustain long-lived connections? |
| Ingress/API gateway | Upstream read/send timeouts, max stream duration | Does the gateway enforce separate timeouts? |
| Nginx HTTP | `proxy_read_timeout`, `proxy_send_timeout`, `send_timeout` | Is Nginx timing out on slow upstream or slow client? |
| Nginx gRPC | `grpc_connect_timeout`, `grpc_read_timeout`, `grpc_send_timeout` | Is the gRPC upstream silent or slow to read? |
| Application | Heartbeats, max session age, request deadlines, stream idle policy | Is the app closing sessions proactively? |
| Network | Firewall/NAT connection tracking, TCP keepalive | Do network devices purge idle state? |
| Runtime | Worker shutdown, Pod termination grace, process restarts | Are sessions killed by deploys/node drains? |

The effective timeout is typically the shortest limit applicable under the connection's live traffic pattern. Some platforms measure idle across bidirectional traffic, some unidirectionally, and others cap absolute lifetimes. Read exact definitions for each platform.

### 4.1. Do Not Set Every Timeout to the Same Number

An illustrative design might use:

- Application heartbeat every 20 seconds.
- Nginx upstream read timeout 75 seconds.
- Edge idle timeout longer than the heartbeat interval with safety margin.
- Client reconnect with exponential backoff and jitter.
- Per-RPC gRPC deadlines instead of infinite lifetimes.

These numbers are examples only. Choose heartbeat intervals based on the shortest hop idle timeout, network latency, load, and message overhead. If the heartbeat interval equals the timeout, jitter or scheduling delays will still drop connections.

## 5. WebSocket: Detecting and Keeping Sessions Alive

WebSocket establishes a bidirectional tunnel after handshake. Over HTTP/1.1, Nginx must forward `Upgrade` and `Connection`. Once upgraded to a tunnel, the primary timeout for upstream-to-Nginx traffic is `proxy_read_timeout`, while Nginx-to-upstream writes follow `proxy_send_timeout`.

### 5.1. Basic Reverse Proxy Configuration

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server app:8080;
    }

    server {
        listen 8080;
        server_name ws.example.test;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
~~~

`map` must reside in the `http` context. This illustrates WebSocket over HTTP/1.1 Upgrade. Do not assume it enables WebSocket extended CONNECT over HTTP/2; verify client, Nginx, and gateway capabilities and versions if using HTTP/2.

### 5.2. Why Client Pings Alone May Not Suffice

`proxy_read_timeout` tracks how long Nginx waits for data coming *from the upstream*. If only the client sends pings up to the backend while the backend remains completely silent, the upstream read timeout can still expire.

Bidirectional heartbeats are far clearer:

1. Backend sends WebSocket ping frames or heartbeat messages to the client.
2. Client replies with protocol pongs or app-level heartbeat acks.
3. Backend monitors pongs/heartbeats to detect dead clients.
4. Nginx receives data from the upstream before `proxy_read_timeout` expires.

WebSocket ping/pong control frames differ from application-level text messages. Use ping/pong frames when client/server libraries support them; if using application messages, define the format and filter them from business handlers.

### 5.3. Choosing a Heartbeat Interval

If the shortest hop idle timeout is 60 seconds, a 20-second heartbeat can serve as a starting point in labs to leave margin. Do not treat this number as a universal standard.

Ensure:

- Server-to-client heartbeats are frequent enough to reset upstream read-idle timers.
- Clients and backends enforce sensible dead-peer detection timeouts.
- Heartbeats do not overwhelm CPU/network across tens of thousands of sessions.
- Load balancers/CDNs actually count heartbeat frames as session activity.
- Clients process ping/pong and reconnect per protocol.
- Applications never mistake heartbeats for business messages.

### 5.4. Distinguishing Timeouts from Close Codes

When WebSockets disconnect, record:

- Close code and close reason if received by the client.
- Whether a valid close frame arrived vs. raw EOF/reset.
- Last time the client sent a frame.
- Last time the backend sent a frame/ping.
- Nginx error and access logs.
- Load balancer and backend logs.

Close codes can be emitted intentionally by server or client. If a connection resets mid-path, the client may see no close frame. Never diagnose from close codes alone if the app maps multiple errors onto one code.

## 6. SSE: Heartbeats, Flushing, and Buffering

SSE holds an HTTP response open while the server streams unidirectional events. Browser `EventSource` automatically reconnects on drops; the `Last-Event-ID` header lets apps replay events after the last received ID if supported by the backend.

### 6.1. Nginx Configuration for SSE

~~~nginx
upstream sse_backend {
    server app:8081;
}

server {
    listen 8080;
    server_name events.example.test;

    location /events/ {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection '';

        proxy_buffering off;
        proxy_cache off;

        proxy_read_timeout 75s;
        send_timeout 75s;
    }
}
~~~

`proxy_buffering off` makes Nginx stream upstream chunks to clients immediately instead of accumulating responses in proxy buffers. `proxy_cache off` prevents caching event streams.

Backends can emit headers:

~~~text
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no
~~~

Nginx honors `X-Accel-Buffering` unless configured to ignore it. Even so, explicitly setting `proxy_buffering off` in the location makes behavior unambiguous.

### 6.2. SSE Heartbeats

SSE allows comment lines starting with a colon—a heartbeat that generates no business event:

~~~text
: keepalive

~~~

Two newlines terminate an event/comment block. The backend must flush output to the socket; writing only into framework internal buffers will not sustain the connection.

For example, the backend emits a heartbeat comment every 20 seconds. With `proxy_read_timeout 75s`, heartbeats arrive steadily with margin before timeout. Tune to the shortest idle timeout along the path.

### 6.3. Checking Buffering at Every Layer

If events arrive in delayed bursts:

1. Verify the application flushes the response after every event.
2. Verify `Content-Type` and event framing.
3. Verify `proxy_buffering` at Nginx.
4. Check whether `X-Accel-Buffering` is ignored.
5. Check buffering/compression at CDNs, ingresses, or gateways.
6. Check whether the client buffers output; test directly with `curl -N`.

`curl -N` disables only `curl`'s output buffering. It does not disable buffering inside Nginx, the application, or a CDN.

### 6.4. Reconnect and Resume

When SSE disconnects:

- Browser `EventSource` automatically reconnects per spec.
- Backends receive `Last-Event-ID` and can replay events after that ID.
- If event IDs are non-unique or the backend retains no history, clients can miss or duplicate events.
- If clients use `fetch` or an `EventSource` polyfill, reconnect behavior may differ.

Design idempotent consumers or deduplication where needed. Nginx only forwards requests/headers; Nginx does not store event history or resume streams itself.

## 7. gRPC Streaming: Timeouts and Deadlines

gRPC runs over HTTP/2. Streaming RPCs can remain open long while clients and servers exchange messages. Nginx uses `grpc_pass` to proxy RPCs upstream.

### 7.1. Nginx gRPC Configuration

~~~nginx
upstream grpc_backend {
    server app:50051;
}

server {
    listen 8443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/server.crt;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        grpc_pass grpc://grpc_backend;

        grpc_connect_timeout 5s;
        grpc_send_timeout 75s;
        grpc_read_timeout 75s;

        grpc_socket_keepalive on;
    }
}
~~~

The `http2 on` directive exists since Nginx 1.25.1. On older versions, syntax was `listen 8443 ssl http2;`. Check documentation for your version before applying.

- `grpc_connect_timeout` bounds connection setup to upstream.
- `grpc_send_timeout` bounds intervals between consecutive writes to upstream.
- `grpc_read_timeout` bounds intervals between consecutive reads from upstream.
- `grpc_socket_keepalive` enables `SO_KEEPALIVE` on TCP sockets toward the upstream.

`grpc_read_timeout` is not a total RPC deadline. If a server stream pauses sending messages past the timeout, Nginx can close the stream even while the RPC remains logically active.

### 7.2. Application-Layer Heartbeats

For server-streaming RPCs, if the app can emit heartbeat messages within its schema, those keep response stream reads active. Define explicit message types separating heartbeats from business payloads.

For bidirectional streaming, both sides can exchange heartbeat messages per protocol contract. Never inject dummy messages into RPCs if the schema/app does not define that message type.

HTTP/2 PING is a transport-layer liveness frame. It differs from application-layer gRPC messages. Never assume client-sent PINGs reset Nginx's `grpc_read_timeout`: that directive tracks reading upstream response activity. Test every hop directly and use application heartbeat messages if the RPC contract requires keeping silent response streams open.

### 7.3. TCP Keepalive Is Not a gRPC Heartbeat

`grpc_socket_keepalive on` enables TCP `SO_KEEPALIVE` on upstream sockets. Probe timings and retries depend on kernel/runtime defaults; it sends no gRPC messages and does not guarantee surviving every load balancer idle timeout.

Comparison:

| Mechanism | Layer | Purpose | Replaces Application Heartbeats? |
| --- | --- | --- | --- |
| TCP keepalive | TCP/kernel | Detects unresponsive TCP peers/paths per OS policy | No. |
| HTTP/2 PING | HTTP/2 transport | Checks HTTP/2 connection liveness | No. |
| gRPC message heartbeat | Application/RPC | Keeps stream active and/or reports status | Potentially, if defined cleanly in protocol. |
| RPC deadline | Client/application | Caps total duration of an RPC | No; this is a time cap, not a heartbeat. |

When using HTTP/2 PING, align keepalive policies across clients, servers, and proxies. Some servers reject overly frequent PINGs; some middleboxes enforce separate idle policies.

### 7.4. Client Deadlines

Clients should set finite deadlines matching the operation budget. If streams need to live long, deadlines must align with product requirements; if a client deadline expires first, the client cancels the RPC even though Nginx did not time out.

Check:

- Does the client apply a default deadline?
- Are deadlines propagated across downstream service calls?
- Do retries create fresh deadlines or share an overall budget?
- Does the server enforce max connection age, max stream age, or idle policies?
- Do Nginx or load balancers enforce shorter timeouts than the deadline?

Common gRPC statuses:

- `DEADLINE_EXCEEDED`: client/server deadline expired.
- `CANCELLED`: caller or framework canceled the RPC.
- `UNAVAILABLE`: connection/service unavailable, reset, or closed by gateway.
- `RESOURCE_EXHAUSTED`: resource limit or message/connection policy hit.
- `UNKNOWN`/`INTERNAL`: transport failure or error mapping; requires client debug logs and server logs.

Do not inspect only HTTP status 200. gRPC status travels in the `grpc-status` trailer and must be read via gRPC clients/tools.

## 8. Configuring Timeouts by Protocol

### 8.1. WebSocket

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 75s;
    proxy_send_timeout 75s;
}
~~~

Set read timeout comfortably above expected silent gaps from the backend. Set send timeout to match backend consumption rates and client speeds. Align heartbeats with the shortest path timeout.

### 8.2. SSE

~~~nginx
location /events/ {
    proxy_pass http://sse_backend;
    proxy_http_version 1.1;
    proxy_set_header Connection '';

    proxy_buffering off;
    proxy_cache off;

    proxy_read_timeout 75s;
    send_timeout 75s;
}
~~~

The backend emits comment heartbeats before read timeout expires. `send_timeout` lets Nginx detect clients that stop reading; for slow clients, inspect event sizes, backpressure, and resource usage.

### 8.3. gRPC

~~~nginx
location / {
    grpc_pass grpc://grpc_backend;

    grpc_connect_timeout 5s;
    grpc_send_timeout 75s;
    grpc_read_timeout 75s;
    grpc_socket_keepalive on;
}
~~~

Connect timeouts are normally shorter than stream timeouts. Pick read/send timeouts matching message cadences in both directions. Very long timeouts do not make backends healthier and hold resources open longer if backends hang.

### 8.4. Never Use Infinite Timeouts as a Default Fix

Huge or infinite timeouts let dead connections hold worker connection slots, sockets, memory, and backend state far longer than intended. Under load spikes or incidents, systems can exhaust resources before connections expire.

Design for:

- Timeouts long enough for legitimate operations.
- Explicit heartbeats or message cadences.
- Client deadlines and reconnect policies.
- Session and resource caps.
- Observability into session age, idle gaps, and disconnect reasons.
- Session cleanup when users leave or tasks finish.

## 9. Timeouts Outside Nginx

Nginx does not control the entire path. Inspect these tiers:

### 9.1. CDNs and Load Balancers

Look for settings governing:

- Client connection idle timeout.
- Origin/backend connection idle timeout.
- Maximum request/response duration.
- WebSocket support and timeouts.
- HTTP/2 stream/connection policies.
- Connection draining upon target deregistration.
- Health checks and backend rotation.

Some platforms reset idle timers on bidirectional traffic, others only unidirectionally or per connection. Check exact vendor definitions and docs.

### 9.2. Firewalls and NAT

Network devices purge TCP connection tracking state after periods of silence. TCP keepalives can help preserve/detect state if intervals align, though not every firewall treats keepalive probes as valid active traffic.

Capture packets on both sides. If packets drop silently at a firewall/NAT, raising `proxy_read_timeout` cannot recover deleted state.

### 9.3. Clients and SDKs

Check:

- Browser tab/background throttling.
- Mobile apps switching between Wi-Fi and cellular.
- SDK read timeouts.
- gRPC deadlines.
- WebSocket ping intervals and pong timeouts.
- SSE `EventSource` reconnect policies.
- App lifecycle events, sleep/suspend, and navigation.
- Client system proxies or VPNs.

If only one client type disconnects while others stay stable, compare SDK configs and network environments before altering Nginx.

## 10. Reloads, Restarts, and Rollouts Can Close Streams

Long connections can terminate not from idle timeouts, but from processes/pods being replaced.

### 10.1. Nginx Reload

When reloading configuration, Nginx starts new workers and tells old workers to shut down gracefully. Active requests continue in old workers; with long-lived WebSocket/SSE/gRPC tunnels, old workers stay alive until streams close.

`worker_shutdown_timeout` bounds graceful shutdown duration for old workers. If set too short, long-lived streams get severed during reloads.

Never rely on reload alone as a timeout test. Record reload timestamps and inspect worker processes/logs before concluding.

### 10.2. Kubernetes Pod Termination

When a Pod terminates or rolls out:

- The Pod enters `Terminating` and leaves service endpoints.
- Any `preStop` hook executes.
- The process receives `SIGTERM`.
- `terminationGracePeriodSeconds` caps graceful shutdown time.
- Afterward, the runtime forcefully kills remaining processes.

Long streams can close during Pod drains. Ensure readiness/endpoint removal, drain durations, and grace periods match; applications still must support reconnect/resume.

### 10.3. Live Streams Cannot Transparently Migrate to Another Backend

Load balancing/retries can pick a backend when starting a request or before response headers begin. Once a WebSocket tunnel or streaming RPC is active, Nginx cannot transparently migrate live session state to another peer.

Applications must implement resume/reconnect, session tokens, cursors/event IDs, or idempotency. `proxy_next_upstream` cannot migrate an already-established stream.

## 11. Analyzing Disconnect Elapsed Times

Disconnect timing helps narrow suspect categories:

| Observed Pattern | Candidate to Inspect | Control Test |
| --- | --- | --- |
| ~60s with zero traffic | Default Nginx read timeout or edge idle timeout | Add 20s heartbeat; raise one timeout in lab and compare. |
| ~75s with no new requests | Confusing `keepalive_timeout` with stream timeout, or edge policy | Check whether a stream was active vs. idle HTTP connection between requests. |
| Drops only when client stops sending | Backend/Nginx/edge fails to see activity in needed direction | Add server-to-client heartbeat and compare. |
| Drops only when backend stays silent | `proxy_read_timeout` or `grpc_read_timeout` | Have backend emit periodic heartbeats/messages. |
| Drops only when client reads slowly | `send_timeout`, backpressure, or buffer limits | Compare fast-reading vs. slow-reading clients. |
| Drops immediately on open | Connect timeout, TLS, DNS, routing, or unavailable backend | Test connect and TLS separately, then test backend directly. |
| Drops right at RPC deadline | Client deadline or caller cancellation | Raise deadline in lab and check gRPC status. |
| Drops during rollout/reload | Worker shutdown or Pod termination | Correlate deploy events, worker PIDs, and termination timestamps. |
| Random intervals under load | Resource exhaustion, backend overload, packet loss | Check CPU, memory, FDs, connection pools, and packet captures. |
| Drops only through CDN/LB | Edge timeout/policy | Test origin directly in controlled environment and compare edge logs. |

Never treat a 60s/75s mark as sole proof. Run at least two controlled tests with/without heartbeats and inspect logs at the suspect hop.

## 12. Logging and Metrics to Pinpoint Who Closed the Connection

### 12.1. HTTP Access Log

Example logging for WebSocket, SSE, and HTTP gRPC:

~~~nginx
http {
    log_format long_connection
        '$time_iso8601 '
        'request_id=$request_id '
        'uri=$uri status=$status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/long-connection.log long_connection;
}
~~~

For long-lived requests, access logs are normally written only when the request/connection finishes. Not seeing a log entry immediately after handshake does not mean the request missed Nginx.

`request_time` and `upstream_response_time` reveal total session duration once closed. For gRPC, HTTP status `200` does not prove RPC success; inspect `grpc-status` in client/application logs.

Never log tokens, `Cookie`, `Authorization`, or sensitive query strings. Use `$uri` rather than `$request_uri` when query strings are unnecessary.

### 12.2. Error Log

Look for:

- `upstream timed out`.
- `upstream prematurely closed connection`.
- `connection reset by peer`.
- `client timed out` or `client prematurely closed connection`.
- Worker shutdown, process exit, or restart messages.
- Upstream connection errors.

Exact phrasing varies by version and failure stage. Read timestamp, request context, and upstream address together; never classify on a single keyword alone.

### 12.3. Backend Logs

Applications should log:

- Session/RPC ID.
- Stream open and close timestamps.
- Application-initiated close reason.
- Last heartbeat timestamp.
- Client cancellations/deadlines.
- Backend shutdowns or deployments.
- Queue/worker/resource limits.

Correlate by request ID or correlation ID. For WebSocket, log close reasons and heartbeats. For SSE, log last event IDs and reconnect cursors. For gRPC, log method, final status, deadlines/cancellations, and stream duration.

### 12.4. Metrics

Track:

- Active WebSockets, reconnects, close codes, and session durations.
- Active SSE streams, event rates, heartbeat gaps, and reconnects.
- Active gRPC RPCs, status codes, `DEADLINE_EXCEEDED`, `CANCELLED`, latencies, and stream durations.
- Nginx active connections, `worker_connections`, and file descriptors.
- Upstream connect failures, timeouts, and resets.
- Client disconnects and slow-client counts.
- CPU, memory, socket usage, and backend queues.
- Pod restarts, rollouts, readiness transitions, and worker reloads.

## 13. Comparing Direct Backend vs. Through Nginx

Always compare identical tests:

1. Connect directly to the backend using the right protocol client.
2. Keep the stream open longer than the usual disconnect interval.
3. Repeat with identical payloads/heartbeats through Nginx.
4. Repeat through CDN/LB if production includes them.
5. Compare close timestamps and per-hop logs.

If direct connections drop too, investigate the app, deadlines, and dependencies. If direct lives yet Nginx drops, inspect proxy/gRPC timeouts and buffering. If Nginx lives yet CDN/LB drops, inspect edge idle/max-duration policies.

Never expose backends directly to the internet just to test. Use lab networks, port-forwarding, or controlled access paths.

## 14. Timeout and Heartbeat Test Matrix

| Test | WebSocket | SSE | gRPC Streaming |
| --- | --- | --- | --- |
| No heartbeat | Leave session idle until closed | Send no events/comments | Server sends no messages |
| Valid heartbeat | Server ping/message before idle timeout | Comment heartbeat with flush | App heartbeat message if schema permits |
| Client not reading | Stop reading frames | Stop reading response | Client reads responses slowly |
| Backend stops | Restart echo server | Restart event producer | Restart gRPC server |
| Client disconnects | Close socket abruptly | Close HTTP stream | Cancel RPC |
| Edge timeout | Through LB/CDN with known idle threshold | Same | Same |
| Nginx reload | Reload during active session | Reload during active stream | Reload during active streaming RPC |
| Pod rollout | Drain Pod with active session | Drain Pod with active stream | Terminate Pod with active RPC |
| Resume | Reconnect and re-verify session state | `Last-Event-ID` | Resume token/cursor or replay per contract |

Document expected behavior before running each test: stays alive, intentional close, client reconnects, events replayed, or specific RPC status returned.

## 15. Step-by-Step Troubleshooting Workflow

1. **Measure elapsed time:** time from handshake/request start to disconnect rather than noting "after a while."
2. **Identify protocol:** WebSocket, SSE, gRPC unary, or streaming.
3. **Identify direction of silence:** server-to-client, client-to-server, or both.
4. **Check client:** deadlines, read timeouts, reconnects, app backgrounding/suspend.
5. **Check Nginx:** `nginx -t`, `nginx -T`, proxy/gRPC read/send/connect timeouts, and buffering.
6. **Check heartbeats:** is the app actually flushing/sending data to the socket?
7. **Check edge:** CDN, LB, ingress, gateway, firewall, and NAT idle/max-duration policies.
8. **Test backend directly:** same client, payload, and duration.
9. **Read logs:** Nginx error/access logs, backend logs, edge logs, and orchestration events.
10. **Check resources:** active connections, file descriptors, memory, CPU, backend pools, and Pod restarts.
11. **Apply one controlled test:** e.g., add heartbeats or raise one read timeout in lab; avoid changing multiple tiers at once.
12. **Re-measure:** run no-heartbeat vs. heartbeat tests and compare close times.
13. **Test failure modes:** backend restarts, slow clients, reloads/rollouts, and reconnects.
14. **Document conclusion:** which hop closed, evidence, effective timeouts, changes, and rollback.

## 16. Lab A: WebSocket Disconnecting After 60 Seconds Idle

### 16.1. Preparing Nginx

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    upstream ws_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_pass http://ws_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_read_timeout 60s;
            proxy_send_timeout 60s;
        }
    }
}
~~~

Start a WebSocket echo backend on port 9101.

### 16.2. Running a No-Heartbeat Test

~~~bash
websocat -v ws://127.0.0.1:8080/ws/
~~~

Open the connection without sending messages. Observe when it disconnects. If near 60 seconds, inspect `proxy_read_timeout`, edge idle timeouts, and backend activity.

### 16.3. Raising Timeout and Enabling Server Heartbeats

In the lab, change `proxy_read_timeout` to `75s`. Configure the backend to send ping frames or heartbeat messages every 20 seconds and flush immediately.

Reconnect and keep the session open for several multiples of the old timeout. Confirm:

- Session stays alive while backend heartbeats flow steadily.
- Client receives pings/messages and handles them cleanly.
- Disabling heartbeats causes the session to close again at the expected timeout.
- Nginx error logs and backend logs match timestamps.

### 16.4. Completion Criteria

Distinguish Nginx timeouts from client or load balancer timeouts. Raising timeouts alone without heartbeats keeps silent connections open longer, yet fails to detect dead peers or survive shorter idle timeouts at other hops.

## 17. Lab B: Buffered SSE Events and Stream Timeouts

### 17.1. Nginx Configuration

~~~nginx
upstream sse_backend {
    server 127.0.0.1:9102;
}

server {
    listen 8080;

    location /events/ {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection '';

        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 75s;
        send_timeout 75s;
    }
}
~~~

The SSE backend emits an event every 10 seconds and a comment heartbeat every 20 seconds. Every write must flush the response.

### 17.2. Testing the Stream

~~~bash
timeout 90s curl -i -N \
  -H 'Accept: text/event-stream' \
  http://127.0.0.1:8080/events/
~~~

Verify:

- Status `200` and `Content-Type: text/event-stream`.
- Events arrive steadily every 10 seconds.
- Comment heartbeats appear or at least traverse the wire.
- Output is not held back until the response terminates.

### 17.3. Simulating Failures

- Remove heartbeats in the backend to trigger idle timeout.
- Enable `proxy_buffering on` in the lab to observe events batching.
- Stop the backend to observe client disconnect behavior.
- Use a slow-reading client to observe `send_timeout`/backpressure.

Do not mistake the 90-second test command timeout for an Nginx timeout. Document the test tool's timeout and stop once enough data is observed.

### 17.4. Completion Criteria

Verify whether the app flushes, whether Nginx buffers, whether heartbeats reach clients, and whether reconnect uses `Last-Event-ID` properly.

## 18. Lab C: gRPC Streaming Failing with DEADLINE_EXCEEDED or UNAVAILABLE

### 18.1. Nginx Configuration

~~~nginx
upstream grpc_backend {
    server 127.0.0.1:50051;
}

server {
    listen 8443 ssl;
    http2 on;

    ssl_certificate /etc/nginx/tls/server.crt;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        grpc_pass grpc://grpc_backend;
        grpc_connect_timeout 5s;
        grpc_read_timeout 60s;
        grpc_send_timeout 60s;
        grpc_socket_keepalive on;
    }
}
~~~

On Nginx older than 1.25.1, check the version-appropriate HTTP/2 syntax. The backend must expose a server-streaming method with configurable delays between messages.

### 18.2. Testing Long Periods Without Messages

Use `grpcurl` or the service's client to call the streaming method. Configure the backend to sleep longer than `grpc_read_timeout` before sending the next message.

Record:

- Timestamp of the last received message.
- Nginx error log.
- Client's final gRPC status.
- Backend logs showing whether the RPC stayed alive or got canceled.

### 18.3. Testing Heartbeats and Deadlines

Have the backend emit application heartbeat messages before `grpc_read_timeout` expires if schema permits. Re-run with a long client deadline to observe multiple cycles.

Then intentionally set a client deadline shorter than processing time and confirm the client receives `DEADLINE_EXCEEDED`. This proves client deadlines operate independently of Nginx read timeouts.

### 18.4. Completion Criteria

- Distinguish `DEADLINE_EXCEEDED` from client deadlines vs. `UNAVAILABLE` from connection/gateway drops.
- Verify `grpc_read_timeout` against upstream silence intervals.
- Understand `grpc_socket_keepalive` enables only TCP keepalive, not gRPC heartbeat messages.
- Inspect final RPC statuses with a gRPC client rather than relying solely on HTTP `200`.

## 19. Common Failures and Remedies

| Symptom | Possible Cause | Inspection / Remediation |
| --- | --- | --- |
| WebSocket always closes near 60s idle | Default `proxy_read_timeout` or edge idle timeout | Compare direct/Nginx/edge; add server pings and set timeout with margin. |
| Client sends WebSocket pings yet upstream read still times out | No server-to-client traffic resetting read timeout | Enable backend ping/message heartbeats and confirm frames traverse Nginx. |
| WebSocket fails only via CDN | CDN idle/max connection duration or improper WebSocket proxying | Check WebSocket support, idle timeouts, and edge logs. |
| WebSocket closes on backend restart | Upstream TCP session lost | Client reconnects, re-authenticates, and restores state per app protocol. |
| SSE returns 200 then goes silent | Backend not flushing or proxy buffering | Check app flush, `Content-Type`, `proxy_buffering off`, and `curl -N`. |
| SSE events arrive in bursts | Buffering in app/Nginx/CDN or compression | Disable buffering at the right layer, test uncompressed, and capture timings. |
| SSE drops after gap with no events | `proxy_read_timeout` or edge idle timeout | Send SSE comment heartbeats and compare per-hop timeouts. |
| SSE reconnects yet loses events | Backend lacks replay by `Last-Event-ID` | Implement event IDs/history and test resume. |
| SSE closes when client reads slowly | `send_timeout`/backpressure or downstream limits | Measure read speed, event sizes, and buffers; avoid infinite timeouts. |
| gRPC server stream drops when server silent | `grpc_read_timeout` | Add app heartbeat messages or adjust timeout per contract. |
| gRPC client receives `DEADLINE_EXCEEDED` | Client/caller deadline expired | Inspect deadline propagation and operation budgets. |
| gRPC client receives `UNAVAILABLE` | Connection reset, unavailable upstream, or proxy closed stream | Cross-reference Nginx/backend/edge logs and test backend directly. |
| gRPC PING still fails to keep RPC open | HTTP/2 PING differs from app response data | Inspect `grpc_read_timeout` and design message heartbeats if needed. |
| gRPC drops on slow request sends | `grpc_send_timeout` or backend not reading requests | Inspect flow control, backend receive loops, and client send cadence. |
| All streams drop during deploy | Worker shutdown or Pod termination | Inspect reloads/rollouts, drains, grace periods, and reconnect/resume. |
| Only mobile clients drop | App sleep, network handoffs, or SDK timeouts | Inspect lifecycle, network transitions, and reconnect policies. |
| Random drops under high load | Exhausted file descriptors, memory, CPU, or backend pools | Monitor metrics and bound concurrency/backpressure. |
| Raised timeout yet still drops at same mark | Timeout sits at another hop or max connection age | Test hop by hop, inspect edge policies, and capture packets. |
| Access log missing while stream is active | Logs are written when requests finish | Check error logs/metrics while active; inspect access logs after disconnect. |

## 20. Pre-Production Change Checklist

### Paths and Timeouts

- [ ] Identified all hops: client → CDN/LB → Nginx → backend.
- [ ] Distinguished connect, read, send, idle, deadline, and max connection age.
- [ ] Verified effective timeouts in Nginx configs and edge platforms.
- [ ] Checked client SDK deadlines/read timeouts.
- [ ] Measured repeatable disconnect durations via timestamps.

### WebSocket

- [ ] `Upgrade`/`Connection` headers and HTTP version correct.
- [ ] Backend server-to-client heartbeats active.
- [ ] `proxy_read_timeout` exceeds heartbeat interval with margin.
- [ ] `proxy_send_timeout` fits client-to-upstream traffic.
- [ ] Client reconnect, re-authentication, and session recovery work properly.

### SSE

- [ ] `Content-Type: text/event-stream`.
- [ ] Backend flushes events and comment heartbeats.
- [ ] `proxy_buffering off` and caching disabled for streams.
- [ ] `proxy_read_timeout` and `send_timeout` aligned.
- [ ] `Last-Event-ID`/replay and duplicate handling tested.

### gRPC

- [ ] HTTP/2 and `grpc_pass` working.
- [ ] `grpc_read_timeout`/`grpc_send_timeout` fit bidirectional message intervals.
- [ ] Client deadlines finite and sufficient for operations.
- [ ] HTTP/2 PING, TCP keepalive, and app heartbeats clearly distinguished.
- [ ] Final gRPC status/trailers verified via gRPC client.

### Edge and Operations

- [ ] CDN/LB/Ingress/firewall/NAT idle policies verified.
- [ ] Nginx reloads and Pod rollouts use suitable drain/grace periods.
- [ ] Backend restarts and client reconnects tested.
- [ ] Active sessions, heartbeat gaps, disconnect reasons, and resources monitored.
- [ ] No-heartbeat/heartbeat and slow-client tests completed.
- [ ] Avoided infinite timeouts or blanket increases without resource budgets.
- [ ] Rollback plan and post-change regression tests prepared.

## 21. Exercises and Self-Check Questions

### Exercise 1. Exact 60-Second Timeout

A WebSocket closes only after ~60 seconds without messages. Design tests to distinguish `proxy_read_timeout`, CDN idle timeout, and backend-initiated close.

### Exercise 2. Wrong-Direction Heartbeat

The client sends pings every 10 seconds yet Nginx still times out reading from upstream. Explain the traffic direction of `proxy_read_timeout` and propose server-to-client heartbeats.

### Exercise 3. Batched SSE Events

The backend emits events every 5 seconds yet the client receives all of them at once. Identify buffering layers and design a test using `curl -N`.

### Exercise 4. SSE Reconnect

SSE reconnects after a drop yet the client misses events. Design event IDs, `Last-Event-ID`, a replay window, and deduplication.

### Exercise 5. gRPC Streaming

A server-streaming RPC stays silent for 90 seconds while `grpc_read_timeout` is 60 seconds. Explain what happens and compare adding heartbeat messages vs. adjusting timeouts.

### Exercise 6. PING and Keepalive

Distinguish TCP `SO_KEEPALIVE`, HTTP/2 PING, and application heartbeats. State which timeouts each mechanism can detect or keep alive.

### Exercise 7. Client Deadlines

Nginx sets `grpc_read_timeout` to 10 minutes yet the client receives `DEADLINE_EXCEEDED` after 30 seconds. Identify which layer to inspect first and why.

### Exercise 8. Slow Clients

SSE disconnects only when users background browser tabs or sit on weak networks. Inspect `send_timeout`, browser throttling, backpressure, and edge timeouts.

### Exercise 9. Pod Rollouts

Active WebSockets/gRPC streams close on every rollout. Build checks for readiness, endpoint removal, `preStop`, `terminationGracePeriodSeconds`, and client resume.

### Exercise 10. Release Test Matrix

Design a test matrix covering idle, heartbeat, slow client, backend restart, edge timeout, and rollout for WebSocket, SSE, and gRPC. Specify measurable expected results.

### Self-Check Questions

1. Does `proxy_read_timeout` measure total request lifetime or gaps between consecutive upstream reads?
2. Which direction does `proxy_send_timeout` govern?
3. How does `send_timeout` differ from `proxy_send_timeout`?
4. How does `grpc_read_timeout` differ from a client RPC deadline?
5. Why can a connection drop at 60 seconds even when Nginx sets a 10-minute timeout?
6. How do server-to-client heartbeats help WebSockets?
7. Do client pings always reset `proxy_read_timeout`?
8. How do WebSocket ping/pong frames differ from application heartbeat messages?
9. Do SSE comment heartbeats trigger business events?
10. Why must an SSE backend flush output?
11. Which layer does `curl -N` disable buffering in?
12. Does `proxy_buffering off` disable buffering at a CDN?
13. What does `Last-Event-ID` help recover?
14. Which mechanism does `grpc_socket_keepalive` enable?
15. Does TCP keepalive send gRPC messages?
16. How does HTTP/2 PING differ from a gRPC message?
17. Why should you not assume PING resets `grpc_read_timeout`?
18. Which limit is `DEADLINE_EXCEEDED` usually tied to?
19. Can `UNAVAILABLE` appear when proxies/backends close connections?
20. Why does HTTP 200 not prove a gRPC RPC status is `OK`?
21. Is `keepalive_timeout` the timeout for a WebSocket tunnel?
22. How can load balancer idle timeouts differ from Nginx timeouts?
23. What can NAT/firewalls do to idle TCP state?
24. Why do access logs for long streams appear only after the stream finishes?
25. How does `worker_shutdown_timeout` affect long connections during reloads?
26. How does `terminationGracePeriodSeconds` affect streams inside Pods?
27. Can `proxy_next_upstream` migrate a running WebSocket to another backend?
28. Why must you test backends directly as well as through each proxy hop?
29. When should you use heartbeats versus capping total session durations?
30. Which metrics detect disconnects before users report errors?

## 22. Key Takeaways

- WebSocket, SSE, and gRPC streaming are long-lived streams; a successful handshake does not guarantee stable session longevity.
- Connect timeout, read timeout, send timeout, client deadline, edge idle timeout, and max connection age measure different limits.
- `proxy_read_timeout` and `grpc_read_timeout` bound gaps between consecutive upstream reads, not default total stream lifetimes.
- `proxy_send_timeout`/`grpc_send_timeout` govern gaps between upstream writes; `send_timeout` governs gaps between client writes.
- WebSockets need heartbeats in the right direction; backend pings/messages generate server-to-client activity preventing upstream read-idle timeouts.
- SSE requires backends to flush events/comment heartbeats, proper `Content-Type`, `proxy_buffering off`, and `Last-Event-ID` reconnect/resume when needed.
- gRPC streaming requires timeouts matching message cadences, finite client deadlines, and checking final RPC statuses via gRPC clients.
- TCP keepalive, HTTP/2 PING, and application heartbeats operate at different layers; none replaces the others.
- CDNs, load balancers, ingresses, firewalls, and NATs can drop connections before Nginx timeouts expire.
- Reloads, Pod rollouts, restarts, and node drains can sever streams; use graceful drains paired with reconnect/resume.
- Active streams cannot be transparently migrated by Nginx to another upstream like fresh requests.
- Inspect timestamps, access/error logs, backend logs, edge logs, and metrics to pinpoint which hop closed the connection.
- Tuning timeouts requires heartbeats, resource budgets, reconnect policies, and no-heartbeat/heartbeat testing; avoid infinite timeouts.

### Official References for Cross-Checking

- Nginx — Proxy module (`proxy_read_timeout`, `proxy_send_timeout`, buffering): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — gRPC module (`grpc_read_timeout`, `grpc_send_timeout`, `grpc_socket_keepalive`): https://nginx.org/en/docs/http/ngx_http_grpc_module.html
- Nginx — Core module (`send_timeout`, `keepalive_timeout`, `worker_shutdown_timeout`): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — WebSocket proxying: https://nginx.org/en/docs/http/websocket.html
- MDN — Server-Sent Events: https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events
- gRPC — Deadlines: https://grpc.io/docs/guides/deadlines/
- gRPC — Keepalive: https://grpc.io/docs/guides/keepalive/
- Kubernetes — Pod lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/

Timeouts, heartbeat intervals, hostnames, ports, and durations in examples are illustrative only. Before production, verify your exact Nginx version and per-hop policies; measure real silence gaps, pick timeouts with margins, test reconnect/resume, and monitor resources across many concurrent streams.
