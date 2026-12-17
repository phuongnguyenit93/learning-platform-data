# Observing Long-Lived WebSocket, gRPC, and Stream Connections

## 1. Why do long-lived connections require dedicated observability?

In the **System Observability** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. The module's scope also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

Regular HTTP requests typically finish as soon as the server returns a response. With WebSocket, gRPC streaming, and TCP/UDP proxying via the `stream` module, a connection or session can stay open for minutes, hours, or even longer. Operators must answer different questions:

- How many connections or sessions are currently active?
- How long did a connection last and why did it close?
- How many WebSockets are open, and how many RPCs are running concurrently?
- Is the backend returning data steadily or has it stopped sending?
- Did the connection close due to timeout, client departure, backend error, or worker resource exhaustion?
- Does Nginx have enough connection slots, file descriptors, memory, and bandwidth?
- How many RPC streams is a single HTTP/2 connection carrying?
- Is the access log missing because the request is still open, or because logging is broken?

Looking only at HTTP status codes or TCP connection counts is not enough to answer all of these. You must combine Nginx metrics, application metrics, access logs upon session completion, error logs, traces, and OS metrics.

After this lesson, you will be able to:

1. Distinguish TCP connections, HTTP requests, WebSocket sessions, HTTP/2 streams, gRPC RPCs, and Nginx stream sessions.
2. Observe aggregate connection state using `stub_status`.
3. Monitor WebSocket handshakes, duration, traffic, ping/pong, and reconnects.
4. Monitor gRPC RPC duration, status, deadlines, cancellations, and message streams.
5. Log TCP/UDP sessions via the `stream` module.
6. Understand why access logs for long-lived connections only appear when the request/session ends.
7. Distinguish HTTP status from gRPC status in trailers.
8. Configure timeouts by I/O intervals rather than mistaking them for total duration limits.
9. Monitor `worker_connections`, file descriptors, memory, and upstreams.
10. Design dashboards, alerts, and investigation workflows for long-lived connections.

## 2. Distinguishing connections, requests, streams, and sessions

These concepts are related, not synonymous. If a dashboard lumps them all under one label called `"connections"`, operators easily miscount real load.

| Concept | Description | Example |
| --- | --- | --- |
| TCP connection | Transport channel between two TCP endpoints | Client connects to Nginx port 443 |
| HTTP request | One HTTP request processed with a response | `GET /api/status` |
| WebSocket session | Connection upgraded from HTTP into a bidirectional channel | A user opens live chat |
| HTTP/2 connection | One TCP/TLS connection carrying multiple HTTP/2 streams | A browser sends multiple requests over the same socket |
| HTTP/2 stream | One independent request/response stream inside an HTTP/2 connection | One gRPC method call |
| gRPC RPC | One RPC method invocation; may be unary or streaming | A server-streaming RPC sending many messages |
| Nginx stream session | TCP/UDP session proxied by the `stream` module | Nginx forwards TCP to a database proxy |

### 2.1. WebSocket: one connection with many messages

WebSocket starts with an HTTP handshake. When the upstream accepts the protocol switch with status 101, Nginx switches into a bidirectional tunnel between client and backend. WebSocket messages continue flowing over that connection until one side closes or the connection fails.

A single WebSocket session can transmit thousands of messages. Nginx access logs typically record one handshake request, not individual WebSocket frames. Therefore:

- Access log line count does not equal message count.
- HTTP status 101 shows the handshake switched protocols successfully.
- Open WebSocket counts must be measured by a connection gauge in the application or an appropriate metrics source.
- Message counts, ping/pong RTT, and close codes must be recorded at WebSocket server/client instrumentation layers.

### 2.2. gRPC: one HTTP/2 connection with many RPCs

gRPC runs over HTTP/2. A client can use a single HTTP/2 connection to transmit multiple concurrent RPCs. Each RPC is an HTTP/2 stream; a streaming RPC can also transmit many messages before finishing.

Consequently:

- TCP connection count is not RPC count.
- One server-streaming RPC can stay open a long time even over a single HTTP/2 stream.
- One HTTP/2 connection can hold many RPCs simultaneously.
- Metrics must count RPCs and messages at the gRPC layer rather than inferring them from socket counts.

### 2.3. TCP/UDP via Nginx stream

The `stream` module operates at the transport layer, forwarding TCP or UDP without needing to understand HTTP methods, URLs, or gRPC methods. Stream logs record one session as defined by the module, including protocol, bytes, session duration, and upstream.

A stream session is not an HTTP request. The `$status` variable in stream logs is the stream session status, not an HTTP status code.

### 2.4. Layered observability model

```mermaid
flowchart TD
    C["Client"] --> N["Nginx"]
    N -->|HTTP Upgrade| W["WebSocket backend"]
    N -->|HTTP/2 + gRPC| G["gRPC backend"]
    N -->|TCP / UDP| S["Stream upstream"]

    N --> H["Nginx metrics and logs"]
    W --> A["Application metrics: sessions, messages, close codes"]
    G --> B["RPC metrics: duration, grpc status, messages"]
    S --> D["Stream access log and OS socket metrics"]

    H --> O["Metrics / logs / traces collector"]
    A --> O
    B --> O
    D --> O
```

Nginx observes handshakes, upstream connections, bytes, timings, and proxy errors well. Applications know message/RPC-level content and business reasons for ending sessions. The operating system provides socket, file descriptor, memory, and network views.

## 3. Observing WebSocket

### 3.1. Handshake and tunnel state

WebSocket proxying uses HTTP/1.1's protocol-switch mechanism. `Upgrade` and `Connection` headers are hop-by-hop headers, so Nginx must explicitly forward them to the upstream.

Example:

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 127.0.0.1:9001;
    }

    server {
        listen 443 ssl;
        server_name ws.example.test;

        ssl_certificate     /etc/nginx/tls/ws/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/ws/privkey.pem;

        location /ws/ {
            proxy_pass http://websocket_backend;

            # Explicitly set for compatibility with older Nginx versions.
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
```

If the handshake succeeds, the response is typically `101 Switching Protocols`. If it fails, check:

- Whether the client sent `Upgrade: websocket` and `Connection: Upgrade`.
- Whether Nginx forwarded both headers to the upstream.
- Whether the backend accepts the path and origin.
- Whether TLS/certificates and virtual host match.
- Whether the upstream returned status 101.
- Whether upstream firewalls or load balancers support long-lived connections.

### 3.2. When do WebSocket access logs appear?

Nginx HTTP access logs record a request in the location where processing completes. With WebSocket, the handshake request turns into a tunnel and only completes when the tunnel closes. Therefore, the access log line may appear only after the client or backend closes the connection.

This is critical behavior during investigations:

- A long-lived open WebSocket may not have an access log line yet.
- Dashboards cannot use access log line counts over the past minute to deduce how many sessions are currently open.
- After the connection closes, `$status` usually shows the handshake result, such as 101; `$request_time` can reflect tunnel duration up to when the log is written.
- Access logs do not provide message counts, close reasons, or ping/pong RTT.

To display currently open sessions in real time, you need an application gauge or dedicated metrics system. End-of-session logs are used for historical investigation and durations.

### 3.3. Metrics to collect

| Metric | Meaning | Suitable source |
| --- | --- | --- |
| Active WebSocket sessions | Currently open sessions | WebSocket server |
| Handshake attempts | Number of upgrade requests from clients | Nginx access log / application |
| Handshake success | Successful handshakes, typically receiving 101 | Nginx access log |
| Handshake failure | Rejected or failed handshakes | Nginx and application |
| Session duration | How long a session lasted | Application histogram; Nginx `request_time` as supplementary signal |
| Messages sent/received | Bidirectional message count | WebSocket application |
| Bytes sent/received | Message byte volume | Application and Nginx |
| Ping/pong RTT | Heartbeat latency | WebSocket application/client |
| Close code/reason | Protocol reason for closing connection | WebSocket application |
| Reconnect rate | Rate of client reconnections | Application/client telemetry |
| Upstream connect failures | Errors establishing connections to backend | Nginx error/access log |

Do not use IP, user ID, session ID, or connection ID as high-cardinality metric labels. When a specific client must be investigated, retain identifiers in access-controlled logs.

### 3.4. Timeouts and heartbeats

By default, Nginx closes a connection if the upstream transmits no data within `proxy_read_timeout` (default 60 seconds). This is the timeout between two consecutive reads from the upstream, not a cap on total WebSocket session duration.

If the application needs sessions to stay idle longer, you can:

- Raise `proxy_read_timeout` per policy.
- Configure the backend to send periodic WebSocket Ping frames.
- Monitor Ping/Pong to detect disconnected clients.
- Pick a heartbeat interval shorter than the timeout, leaving safety margin for jitter and load.

Example:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 5m;
    proxy_send_timeout 5m;
}
```

`proxy_read_timeout` measures the interval between reads from the upstream; `proxy_send_timeout` measures the interval between writes of requests to the upstream. These timeouts are not total session lifetime timers.

TCP keepalive, WebSocket Ping/Pong, and application heartbeats are distinct mechanisms. TCP keepalive checks socket state at the OS layer; WebSocket Ping/Pong operates at the protocol layer; application heartbeats can verify business-level liveness. Pick mechanisms matching your monitoring goal.

### 3.5. Logging handshakes and durations

Standard HTTP fields can be recorded:

```nginx
http {
    log_format websocket_diag escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"protocol":"$server_protocol",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"bytes_sent":$bytes_sent,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    server {
        # server configuration...
        access_log /var/log/nginx/websocket-access.json websocket_diag;
    }
}
```

Use `$uri` to log the path and avoid logging query strings that might contain tokens. Upstream variables show which backend was chosen and connect/response times. `$request_time` is processing time from Nginx's viewpoint; for long tunnels, read it alongside the log-write timestamp and application metrics.

Do not add `$http_authorization`, `$http_cookie`, message bodies, or tokens to access logs. Nginx does not decode and count individual WebSocket frames in a standard proxy configuration.

## 4. Observing gRPC

### 4.1. HTTP/2 connections and RPC streams

gRPC requires HTTP/2. One HTTP/2 connection can carry many concurrent streams; each gRPC RPC typically corresponds to one HTTP/2 stream. For server-streaming, client-streaming, or bidirectional-streaming, many messages flow over the same RPC until completion.

When reading metrics, always separate:

- **Connections:** TCP/TLS sockets between clients and Nginx.
- **RPC in-flight:** method calls currently running.
- **RPC completed:** calls that have finished.
- **Message count:** messages sent/received inside streaming RPCs.
- **RPC status:** result at the gRPC layer.

Do not infer RPC in-flight from HTTP/2 connection counts.

### 4.2. gRPC proxy configuration

Example:

```nginx
http {
    log_format grpc_diag escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    upstream grpc_backend {
        server 127.0.0.1:50051;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

        location / {
            grpc_pass grpc://grpc_backend;
            grpc_set_header x-request-id $request_id;

            grpc_connect_timeout 5s;
            grpc_read_timeout 75s;
            grpc_send_timeout 75s;

            access_log /var/log/nginx/grpc-access.json grpc_diag;
        }
    }
}
```

The `http2 on` syntax exists in newer Nginx versions; in older versions, HTTP/2 is usually enabled via the `http2` parameter on the `listen` directive. Check documentation for your installed version and ensure Nginx includes the HTTP/2 module.

`grpc_pass` supports `grpc://` for non-TLS upstreams and `grpcs://` for TLS upstreams. When using TLS to the backend, configure certificate/CA verification and server name per policy; never disable verification just to bypass handshake errors.

### 4.3. HTTP status is not gRPC status

This is the easiest trap to fall into when reading gRPC logs.

gRPC uses HTTP/2 as transport. RPC outcomes are represented by the `grpc-status` trailer and optionally `grpc-message`. An RPC can receive HTTP status 200 while its trailer reports `grpc-status` as `UNAVAILABLE`, `INTERNAL`, or `DEADLINE_EXCEEDED`.

The Nginx gRPC module forwards trailers from upstream to client without interpreting trailer contents. Therefore:

- `$status` in access logs is the HTTP status.
- `$upstream_status` is the HTTP status from the upstream.
- Neither variable replaces `grpc-status`.
- Never conclude an RPC succeeded solely because the access log says 200.
- Metrics/traces at the gRPC server or client are needed to classify RPC results.

For example: HTTP 200 alongside `grpc-status=DEADLINE_EXCEEDED` is an RPC failure at the gRPC layer even though the HTTP transport returned a normal response.

### 4.4. Metrics to collect at the gRPC layer

| Metric | Meaning |
| --- | --- |
| RPC started | Number of started RPCs |
| RPC in-flight | Number of currently running RPCs |
| RPC completed | Number of completed RPCs |
| RPC duration | Histogram of RPC durations |
| RPC status code | Distribution of `OK`, `CANCELLED`, `DEADLINE_EXCEEDED`, `UNAVAILABLE`, `INTERNAL`, etc. |
| Messages sent/received | Message count in streaming RPCs |
| Bytes sent/received | Payload volume |
| Deadline exceeded | RPCs exceeding client deadline |
| Cancelled | RPCs cancelled by client/server |
| Retry attempts | Client or proxy retries |
| Active HTTP/2 connections | Open transport connections |

OpenTelemetry defines stable semantic conventions for gRPC, including the `rpc.server.call.duration` metric and attributes `rpc.status_code`, `rpc.method`, and `rpc.system.name`. Use normalized method names and low-cardinality status codes.

### 4.5. gRPC deadlines differ from Nginx timeouts

A gRPC client can set a deadline on an RPC. The deadline specifies the latest point in time the client will accept a result. Once the deadline expires, the client may cancel the RPC and receive status `DEADLINE_EXCEEDED`.

Nginx's `grpc_read_timeout` and `grpc_send_timeout` directives measure the interval between consecutive reads/writes to the upstream, not total RPC duration. If the upstream transmits no data within `grpc_read_timeout`, Nginx closes the connection. If Nginx cannot continue writing requests to the upstream within `grpc_send_timeout`, the connection may also be closed.

Example:

```nginx
location / {
    grpc_pass grpc://grpc_backend;

    grpc_connect_timeout 5s;
    grpc_read_timeout 2m;
    grpc_send_timeout 2m;
}
```

Values must fit the RPC type, message cadence, and client deadlines. Do not raise timeouts infinitely to mask hung backends. For server-streaming or bidirectional-streaming with legitimate idle periods, design heartbeat/message cadences and timeouts according to the service contract.

### 4.6. Logging gRPC in Nginx and the application

Nginx can record:

- HTTP status.
- Request time.
- Upstream address, connect time, and response time.
- URI path containing service/method if the path is not rewritten.
- Request ID forwarded to the backend.

The gRPC application should additionally log:

- Fully qualified RPC method.
- `grpc-status`.
- RPC duration.
- Deadline/cancellation details.
- Message/byte counters for streaming.
- Trace ID and request correlation ID.

Do not log gRPC payloads by default. Messages can contain personal data, tokens, or sensitive business details. Enable payload logging only in controlled test environments with synthetic data.

## 5. Observing TCP/UDP via the stream module

### 5.1. HTTP logs and stream logs are two separate systems

The `ngx_stream_log_module` module writes session logs in the `stream` context. It has its own `log_format` and variable set; it does not use `log_format` from the `http` context.

The `stream` module can be built statically or dynamically. Check build options with `nginx -V`; if dynamic, confirm `load_module` is configured in the `main` context before `events`, `http`, and `stream` blocks.

### 5.2. Configuring TCP proxy and session logs

Example:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:7001;
    }

    log_format stream_diag escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"server":"$server_addr:$server_port",'
        '"protocol":"$protocol",'
        '"status":"$status",'
        '"session_time":"$session_time",'
        '"bytes_received":"$bytes_received",'
        '"bytes_sent":"$bytes_sent",'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_first_byte_time":"$upstream_first_byte_time",'
        '"upstream_session_time":"$upstream_session_time"}';

    server {
        listen 9000;
        proxy_pass tcp_backend;

        proxy_connect_timeout 3s;
        proxy_timeout 15m;

        access_log /var/log/nginx/stream-access.json stream_diag;
    }
}
```

The `stream` block sits at the `main` level alongside `http`; do not nest it inside `http`. The example assumes Nginx includes the `stream` module and a TCP backend listens on `127.0.0.1:7001`.

### 5.3. Key stream variables

| Variable | Meaning |
| --- | --- |
| `$protocol` | Session protocol, typically TCP or UDP |
| `$status` | Stream session status, not HTTP status |
| `$session_time` | Session duration in seconds with millisecond resolution |
| `$bytes_received` | Bytes received from client |
| `$bytes_sent` | Bytes sent to client |
| `$upstream_addr` | Selected upstream address |
| `$upstream_connect_time` | Time to connect to upstream |
| `$upstream_first_byte_time` | Time to receive first byte from upstream |
| `$upstream_session_time` | Upstream session duration |

Common stream statuses:

| Status | General meaning |
| --- | --- |
| 200 | Session finished normally |
| 400 | Client data could not be parsed, e.g., malformed PROXY protocol header |
| 403 | Access denied by policy |
| 500 | Internal error |
| 502 | Upstream could not be selected or connected |
| 503 | Service unavailable, e.g., connection limit reached |

These statuses belong to stream sessions; do not read them as HTTP response statuses.

### 5.4. Stream access logs only appear when the session ends

A stream access log is a session log. A long-lived TCP session will not produce a log line until the session closes. Therefore, live metrics from the OS, application, or NGINX Plus API (if used in your environment) are required.

`session_time`, bytes, and upstream timings are very useful for post-mortem historical analysis after a connection ends. They do not directly report currently open sessions in real time.

### 5.5. Stream proxy timeouts

The `proxy_timeout` directive defaults to 10 minutes and measures the interval between two consecutive read or write operations on the client or upstream connection. If no data passes within that interval, the session is closed.

Example:

```nginx
stream {
    server {
        listen 9000;
        proxy_pass tcp_backend;

        proxy_connect_timeout 3s;
        proxy_timeout 30m;
    }
}
```

Choose timeouts according to the application protocol. For TCP protocols with heartbeats, the timeout should exceed the heartbeat period plus jitter. For protocols with legitimate long idle windows, explicitly determine timeouts and peer disconnect detection.

For UDP, the session concept depends on how Nginx associates datagrams and session termination conditions. Do not equate a single UDP datagram with a TCP connection or an HTTP request.

## 6. Using stub_status and understanding its limits

### 6.1. Enabling the status endpoint

The `ngx_http_stub_status_module` module provides basic HTTP status. This module is not built by default in all Nginx builds; it requires `--with-http_stub_status_module`.

Example listening only on loopback:

```nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /basic_status {
        stub_status;
    }
}
```

A local agent can scrape the endpoint. If access from another host is required, place the listener on a private interface, use TLS, and restrict by IP/authentication. Do not expose status endpoints publicly.

### 6.2. Field meanings

Example output:

```text
Active connections: 42
server accepts handled requests
  1200 1200 3400
Reading: 1 Writing: 5 Waiting: 36
```

| Field | Meaning |
| --- | --- |
| Active connections | Currently active client connections, including `Waiting` |
| accepts | Total accepted client connections |
| handled | Total handled connections; normally equals `accepts` unless resource limits are hit |
| requests | Total HTTP requests |
| Reading | Connections where Nginx is reading request headers |
| Writing | Connections where Nginx is sending responses |
| Waiting | Idle client connections waiting for the next request |

`Active connections` includes `Waiting`, so do not add `Active` to `Reading`/`Writing`/`Waiting` as a new sum. `Reading`, `Writing`, and `Waiting` are sub-states helping show which phase connections are in.

### 6.3. stub_status does not count WebSocket messages or gRPC status

`stub_status` provides aggregate HTTP connection and request metrics. It does not provide:

- WebSocket message or Ping/Pong counts.
- WebSocket close codes.
- In-flight RPC counts or gRPC status trailers.
- Message counts inside gRPC streaming.
- Per-upstream TCP/UDP stream session counts.
- Duration of individual WebSocket/gRPC sessions.
- Latency histograms by location or method.

A WebSocket handshake may be counted as one HTTP request; messages after the handshake are not new HTTP requests. gRPC RPCs run over HTTP/2 streams, while a single HTTP/2 connection can carry many RPCs. Therefore, application-layer metrics are required.

### 6.4. HTTP stub_status and Nginx Plus API

Nginx Open Source includes `stub_status` with basic metrics. Nginx Plus provides a commercial status API that can expose richer details on server zones, upstream peers, active connections, and stream sessions.

Do not confuse Nginx Plus's status API with Open Source's `stub_status`. Pick the right source for your running edition/modules.

## 7. Timeouts: distinguishing idle gaps from total duration

Nginx timeouts are typically defined as the interval between two reads or writes, not total session duration. This is why a long-lived connection can keep operating normally as long as data flows steadily.

| Directive | Common default | What interval does it measure? | Scope |
| --- | --- | --- | --- |
| `proxy_read_timeout` | 60s | Between two consecutive response reads from upstream | HTTP reverse proxy, including WebSocket tunnels |
| `proxy_send_timeout` | 60s | Between two consecutive request writes to upstream | HTTP reverse proxy |
| `grpc_read_timeout` | 60s | Between two consecutive response reads from gRPC upstream | gRPC |
| `grpc_send_timeout` | 60s | Between two consecutive request writes to gRPC upstream | gRPC |
| `grpc_connect_timeout` | 60s | Time to establish gRPC upstream connection | gRPC |
| `proxy_timeout` | 10m | Between reads/writes on client or upstream | Stream TCP/UDP |
| `keepalive_timeout` | 75s | How long an HTTP keep-alive connection stays idle | HTTP keep-alive |

Default values depend on version and configuration; check the documentation for your exact Nginx version.

### 7.1. Timeouts are not deadlines

- Nginx timeouts govern proxy behavior when an I/O operation fails to make progress within the allowed window.
- A gRPC deadline is the point in time by which the client wants the RPC to finish.
- A WebSocket heartbeat is a protocol/app signal confirming the session is alive.
- TCP keepalive is an OS mechanism to detect unresponsive peers.

Do not substitute one mechanism for another. A gRPC RPC can exceed the client deadline before hitting `grpc_read_timeout`; a WebSocket can be closed by the backend even when `proxy_read_timeout` is still far from expiring.

### 7.2. Choosing timeouts based on heartbeats and SLAs

Suppose a WebSocket server sends a Ping every 25 seconds. If Nginx `proxy_read_timeout` is 60 seconds, ensure the backend actually sends data/Pings across the upstream within that window and leave safety margin for jitter, scheduling, and network delay.

For gRPC streaming, if the application may legitimately stay silent for several minutes, set `grpc_read_timeout` accordingly or design heartbeat messages per service contract. Do not send meaningless heartbeats solely to keep sockets open if they mask a backend that is no longer processing business work.

### 7.3. Avoiding uncontrolled overly long timeouts

Long timeouts retain sockets, file descriptors, and in-memory state longer. When a client loses network connectivity without clean detection, resources can remain pinned until the timeout or TCP stack concludes the connection is dead.

Coordinate across:
- Nginx timeouts.
- Client deadlines/keepalives.
- Application heartbeats.
- OS TCP keepalive if needed.
- Connection and rate limits.
- Graceful shutdown/draining during backend deployments.

## 8. Worker resources and long-lived connection capacity

### 8.1. worker_connections counts more than clients

`worker_connections` sets the maximum number of simultaneous connections a single worker can open. This value includes both client connections and upstream connections, not just client sockets.

A WebSocket proxy normally holds at least:
- One `client → Nginx` connection.
- One `Nginx → WebSocket backend` connection.

A TCP stream proxy likewise holds both a client socket and an upstream socket. Therefore, real proxy session capacity does not equal `worker_processes × worker_connections`. You must also subtract internal connections, regular HTTP traffic, listeners, other upstreams, and file descriptor limits.

### 8.2. File descriptors and OS limits

Monitor:

- `worker_connections` in Nginx.
- `worker_rlimit_nofile` if configured specifically for workers.
- `ulimit -n` or process limits.
- `LimitNOFILE` in systemd service units.
- Open file descriptors per worker.
- Sockets in `ESTABLISHED`, `TIME_WAIT`, and related states.

Inspection examples:

```bash
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
ss -s
ss -tan state established
```

Check open file descriptors for one worker:

```bash
ls /proc/<worker-pid>/fd | wc -l
```

Replace `<worker-pid>` with an actual worker PID. Do not use placeholder PIDs in production commands.

### 8.3. Memory and bandwidth

Long-lived connections hold state in workers, socket buffers, and potentially application buffers. Growing session counts increase:

- Memory for connections and buffers.
- File descriptor counts.
- Context switching and event-loop overhead.
- TLS state and CPU for encryption/decryption.
- Bandwidth when many concurrent sessions transmit messages.
- Queues and threads/async tasks on the backend.

Measure memory per worker and backend, not just total RAM. Measure bytes/sec, packet rates, and RTT to separate bandwidth load from processing load.

### 8.4. HTTP/2 multiplexing changes the math

One HTTP/2 connection can carry many RPC streams. Low TCP connection count does not mean low RPC count; one client connection can generate many parallel calls.

The `http2_max_concurrent_streams` limit controls concurrent HTTP/2 streams per connection. Pick a value suited to resources and client behavior rather than raising it arbitrarily to hide backend overload.

### 8.5. Setting capacity thresholds via load testing

Do not pick maximum connection limits purely by multiplying configuration numbers. Run controlled load tests:

1. Ramp WebSocket sessions in stages.
2. Measure memory, FDs, CPU, and network.
3. Ramp in-flight RPCs and streaming durations.
4. Monitor backend concurrency and queues.
5. Test behavior when a backend slows down or disconnects.
6. Evaluate behavior during Nginx reload/drain.
7. Set alert thresholds below the measured saturation point.

## 9. Metrics, dashboards, and alerts

### 9.1. Dashboards by layer

| Layer | Metrics to display | Operational question |
| --- | --- | --- |
| Nginx HTTP | Active/Reading/Writing/Waiting, accepts/handled/requests, 101, 4xx/5xx | Is the listener busy or hitting limits? |
| WebSocket app | Active sessions, handshake success, duration, messages, ping RTT, close codes, reconnects | Are sessions stable and messages flowing steadily? |
| gRPC app | RPC in-flight, duration histogram, status codes, deadline exceeded, cancellations, message counts | Which RPCs are slow or failing? |
| Nginx stream | Session logs, session duration, bytes, upstream connect/first-byte time | Which TCP/UDP sessions are long-lived or hitting upstream errors? |
| OS | File descriptors, socket counts, memory, CPU, network throughput, retransmits | Are workers or the kernel nearing limits? |
| Backend | Active workers, queues, pools, dependency latency, errors | Is the backend keeping up with connections/RPCs? |

### 9.2. Reading trends, not just instantaneous snapshots

A snapshot showing high `Active connections` may be normal load if many WebSockets are active. Examine:

- Current levels vs. hourly/daily baselines.
- Rate of new session creation.
- Rate of session closures.
- Session duration p50/p95/p99.
- Reconnect rate.
- RPC error ratio and deadline exceeded counts.
- Upstream connect time and first-byte latency.
- FD usage and memory per worker.
- Discrepancies between Nginx session counts and backend-reported session counts.

### 9.3. Alerting suggestions

| Alert | Condition to monitor | Investigation action |
| --- | --- | --- |
| Connection saturation | Active connections/FDs nearing limits over a period | Check `worker_connections`, FDs, session leaks, and traffic spikes |
| Reconnect storm | WebSocket reconnect rate spikes sharply | Check backend restarts, timeouts, network, and client retry policies |
| WebSocket idle disconnect | Many sessions closing right around timeout | Check ping interval and `proxy_read_timeout` |
| Handshake failures | Non-101 handshake rate increases | Check `Upgrade`/`Connection`, origin, auth, and upstream |
| gRPC deadline exceeded | RPC deadline ratio exceeds baseline | Check server latency, dependencies, and client deadlines |
| gRPC unavailable | `UNAVAILABLE` RPC status increases | Check backend health, connection pools, and network |
| Stream session failures | Stream status 502/503 increases | Check upstream, connect timeouts, and connection limits |
| Long session growth | Long-lived sessions grow abnormally | Check unclosed clients, missing backend cleanup, or heartbeats |
| Worker FD pressure | FD usage nears process limit | Check `worker_connections`, OS limits, and socket leaks |
| Disk/log pressure | Log or metrics storage grows rapidly | Check volume, rotation, cardinality, and retention |

Alert thresholds must be grounded in system SLAs and baselines. Avoid hardcoding one fixed number for every environment.

### 9.4. Cardinality and sensitive data

Do not use the following values as metric labels if they vary per user or session:

- Full URLs with query strings.
- User ID, session ID, connection ID.
- Raw client IP.
- Arbitrary gRPC metadata.
- Free-form error messages.

Use stable labels such as service, route template, method, backend pool, protocol, and status code. Keep detailed investigative fields in access-controlled logs with appropriate retention.

## 10. Logs and traces for long-lived connections

### 10.1. HTTP access logs

HTTP access logs can capture:

```nginx
http {
    log_format long_connection escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"server":"$server_name",'
        '"client":"$remote_addr",'
        '"protocol":"$server_protocol",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"bytes_sent":$bytes_sent,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time"}';
}
```

This format works for WebSocket and gRPC HTTP requests. For WebSocket, the log usually appears only when the tunnel closes. For gRPC streaming, the request log usually appears only when the RPC ends. `$status` remains the HTTP status, not the gRPC status trailer.

### 10.2. Stream access logs

Stream log formats are defined separately in the `stream` context:

```nginx
stream {
    log_format stream_json escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"protocol":"$protocol",'
        '"status":"$status",'
        '"session_time":"$session_time",'
        '"bytes_in":"$bytes_received",'
        '"bytes_out":"$bytes_sent",'
        '"upstream":"$upstream_addr",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_session_time":"$upstream_session_time"}';

    access_log /var/log/nginx/stream.json stream_json;
}
```

Do not place `log_format stream_json` inside `http`. Stream access logs are written when sessions end, so another metrics source is needed to inspect currently open sessions.

### 10.3. Trace context

For HTTP/gRPC, standard trace context such as `traceparent` or a trusted gateway-generated request ID can be forwarded. Backends need instrumentation to continue traces and emit spans per method/RPC.

WebSocket typically has only the initial HTTP handshake. If post-handshake activities need tracing, the application must link the connection/session ID to traces or create spans for significant message operations. Do not create one giant span for multi-day sessions without considering cost and trace lifecycle.

### 10.4. End-of-session logs and real-time metrics complement each other

| Source | When data appears | Used for |
| --- | --- | --- |
| Nginx HTTP access log | When request/tunnel ends | Status, bytes, duration, upstream |
| Nginx stream access log | When stream session ends | Protocol, `session_time`, bytes, upstream |
| Application metrics | Continuously per scrape/export interval | Active sessions, RPC in-flight, message rates |
| Application logs | When application emits events | Close codes, `grpc-status`, business reasons |
| Distributed traces | Per sampling and span lifecycle | Linking processing hops across services |

Do not wait for access logs to detect connection leaks. Use real-time gauges and alerts; use end-of-session logs for historical investigation.

## 11. Incident investigation workflows

### 11.1. WebSockets disconnecting periodically

Symptoms:

- Many sessions end after nearly equal durations.
- Access logs appear only when sessions close.
- Clients reconnect repeatedly.
- Error logs may record upstream timeouts.

Check:

1. Compare disconnect timing against `proxy_read_timeout`.
2. Confirm whether the backend sends Ping frames or data within the timeout window.
3. Check whether an upstream load balancer/CDN has a lower idle timeout.
4. Check client networks, NAT, and TCP resets.
5. Correlate close codes and ping/pong RTT in the application.
6. Check whether the backend is restarting or closing sessions by policy.

### 11.2. gRPC HTTP 200 yet client reports error

Symptoms:

- Nginx access log records 200.
- gRPC client receives `UNAVAILABLE`, `INTERNAL`, or `DEADLINE_EXCEEDED`.

The cause may be that the HTTP transport finished while the gRPC trailer reported an RPC failure. Check `grpc-status`, `grpc-message`, application logs, gRPC server metrics, and traces. Do not use `$status` or `$upstream_status` as the sole source for RPC success rate.

### 11.3. Nginx has few HTTP/2 connections yet high RPC in-flight

This may be normal behavior because HTTP/2 multiplexes many streams over one connection. Compare connection counts against RPC in-flight in server metrics. Inspect `http2_max_concurrent_streams`, backend concurrency, and queues if saturation appears.

### 11.4. Stream logs show very long session_time

Check:

- Whether the protocol uses heartbeats.
- Whether `proxy_timeout` is appropriate.
- Whether clients/backends intentionally keep sockets idle.
- Whether the backend cleans up sessions when clients depart.
- Whether OS socket states and file descriptors grow continuously.
- Whether sessions only end during deploys/restarts.

A long session is not necessarily an error. Compare against the protocol contract and baseline.

### 11.5. Connection count rises while request rate stays low

This can be characteristic of WebSocket or TCP streams. Low request rate does not mean low load. Check active sessions, bytes/sec, message rate, RPC in-flight, memory, and FDs.

### 11.6. Distinguishing Nginx errors from application errors

| Symptom | First source to check |
| --- | --- |
| Handshake does not reach 101 | Nginx access/error logs and WebSocket backend |
| Upstream connect refused | Nginx error log, backend listener, network |
| Session timed out while idle | Nginx timeouts and backend heartbeats |
| gRPC HTTP 200 yet error status | gRPC trailers, application metrics |
| RPC deadline exceeded | Client deadline, server duration, dependencies |
| TCP stream 502 | Stream error log, upstream health |
| FDs near limit | Nginx workers, systemd/OS limits |
| Sessions grow without shrinking | Application cleanup, client disconnect detection |

## 12. Reference configuration combining WebSocket, gRPC, and stream

Example illustrating all three traffic types and separate logs. Replace hostnames, certificates, backends, ports, and timeouts for your system. The `stream` block must be at the `main` level and only used when the `stream` module is built/loaded.

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    log_format long_http escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"host":"$host",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"protocol":"$server_protocol",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"bytes_sent":$bytes_sent,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    upstream websocket_backend {
        server 127.0.0.1:9001;
    }

    upstream grpc_backend {
        server 127.0.0.1:50051;
    }

    server {
        listen 443 ssl;
        server_name ws.example.test;

        ssl_certificate     /etc/nginx/tls/ws/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/ws/privkey.pem;

        access_log /var/log/nginx/websocket.json long_http;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_read_timeout 5m;
            proxy_send_timeout 5m;
        }
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

        access_log /var/log/nginx/grpc.json long_http;

        location / {
            grpc_pass grpc://grpc_backend;
            grpc_set_header x-request-id $request_id;
            grpc_connect_timeout 5s;
            grpc_read_timeout 2m;
            grpc_send_timeout 2m;
        }
    }

    server {
        listen 127.0.0.1:8081;
        server_name localhost;

        location = /basic_status {
            stub_status;
        }
    }
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:7001;
    }

    log_format stream_diag escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"protocol":"$protocol",'
        '"status":"$status",'
        '"session_time":"$session_time",'
        '"bytes_received":"$bytes_received",'
        '"bytes_sent":"$bytes_sent",'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_session_time":"$upstream_session_time"}';

    server {
        listen 127.0.0.1:9443;
        proxy_pass tcp_backend;
        proxy_connect_timeout 3s;
        proxy_timeout 15m;
        access_log /var/log/nginx/stream.json stream_diag;
    }
}
```

Notes:

- `http2 on` is modern syntax; older builds may use `listen 443 ssl http2`.
- gRPC requires the HTTP/2 module and `ngx_http_grpc_module`.
- WebSocket requires forwarding `Upgrade`/`Connection` headers.
- Stream requires `ngx_stream_module`.
- `stub_status` provides only aggregate HTTP metrics; it does not replace application metrics.
- WebSocket/gRPC/stream access logs may appear only after requests or sessions end.
- `grpc_status` is not a built-in HTTP log variable; collect gRPC status in the application.
- Log formats do not log query strings, `Authorization`, cookies, or message payloads.

## 13. Lab: observing all three connection types

This lab uses existing backends or test services in an internal environment. Ports are illustrative examples only. Do not expose test endpoints to the Internet without TLS, authentication, and access controls.

### 13.1. Checking modules and configuration

View build options:

```bash
nginx -V 2>&1
```

Verify:
- `--with-http_v2_module` for HTTP/2.
- `--with-http_stub_status_module` for `stub_status`.
- `--with-stream` or `--with-stream=dynamic` for `stream`.

Validate configuration:

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -T` can print internal details; share output only after reviewing and redacting sensitive data.

### 13.2. Checking the status endpoint

If a loopback listener is configured:

```bash
curl -i http://127.0.0.1:8081/basic_status
```

Record `Active connections`, `Reading`, `Writing`, `Waiting`, `accepts`, `handled`, and `requests`. Open several WebSockets to observe active connections changing; close sessions and observe values returning.

Do not use these figures to infer message counts or gRPC RPCs.

### 13.3. Testing WebSocket

If a WebSocket backend and `websocat` are available:

```bash
websocat -v wss://ws.example.test/ws/
```

Connect, send several messages, keep the session open for a period, then close with Ctrl+C. Check:

- Whether the handshake got status 101.
- How active connections changed.
- When the access log entry appeared.
- Whether `request_time` reflects tunnel duration.
- Whether application metrics show session duration, message counts, and close codes.

When using lab certificates, configure CA trust properly in the client instead of disabling TLS verification in real environments.

### 13.4. Testing gRPC

If the backend enables reflection:

```bash
grpcurl -vv grpc.example.test:443 list
```

If reflection is disabled, use a `.proto` file:

```bash
grpcurl -vv -proto service.proto -d '{}' \
  grpc.example.test:443 package.Service/Method
```

Check HTTP access logs and metrics on the gRPC server. Make one successful request and one with an application error; compare the HTTP status with the `grpc-status` received by the client.

For server-streaming, keep the RPC running long enough to observe RPC in-flight and when the access log entry is written after the RPC finishes.

### 13.5. Testing TCP stream

If a TCP echo backend runs on `127.0.0.1:7001`:

```bash
nc -v 127.0.0.1 9443
```

Send data, keep the connection open briefly, then close. Verify the stream access log contains `$session_time`, bytes, and upstream address. If the backend does not echo, connections can still be observed, though a suitable service is needed to verify bidirectional data.

### 13.6. Testing timeouts

In the lab environment:

1. Hold a WebSocket with no Pings/data to observe `proxy_read_timeout`.
2. Enable backend heartbeats and confirm sessions stay alive.
3. Run gRPC streaming with silence intervals shorter and longer than `grpc_read_timeout`.
4. Hold a TCP stream idle past `proxy_timeout`.
5. Compare session close timestamps, error logs, and application close/status metrics.

Run timeout tests only on lab backends. Never generate destructive traffic or shorten production timeouts to test.

### 13.7. Checking resource usage

```bash
ss -s
ss -tan state established
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
df -h /var/log/nginx
```

Inspect worker file descriptors and memory/CPU using OS tools. Afterward, confirm session counts return to baseline and logs are completely written.

## 14. Practice exercises

### Exercise A — Missing access log

A WebSocket handshake succeeded, yet after 10 minutes no access log line appears.

**Answer:** The tunnel is still open. Nginx normally writes access logs when a request completes; the log line may appear only after the WebSocket closes. Use an application gauge to see currently open sessions.

### Exercise B — HTTP 200 yet gRPC failure

Nginx logs HTTP status 200, yet the client receives `UNAVAILABLE`.

**Answer:** HTTP status describes the transport response. The gRPC result is in the `grpc-status` trailer. Inspect trailers, gRPC server metrics, and application logs.

### Exercise C — One connection carrying many RPCs

Nginx has 20 HTTP/2 connections while the backend reports 180 in-flight RPCs.

**Answer:** This can be normal because HTTP/2 multiplexes multiple streams/RPCs over one connection. Monitor RPC in-flight at the gRPC layer instead of inferring from socket counts.

### Exercise D — WebSocket disconnects after about one minute

Many sessions end near 60 seconds of inactivity.

**Answer:** Check the default 60-second `proxy_read_timeout` and whether the backend sends periodic data/Ping frames. The timeout measures the gap between two reads, not total session duration.

### Exercise E — Stream log shows status 502

A TCP stream session logs `$status=502`.

**Answer:** This is a stream session status, usually indicating no upstream could be selected or connected. It is not an HTTP 502 response. Check `$upstream_addr`, connect time, and error logs.

### Exercise F — Connections rise while request rate stays flat

The dashboard shows rising active connections while HTTP request rate stays nearly constant.

**Answer:** Many WebSockets or TCP streams may be open transmitting light data. Check active sessions, message rates, bytes/sec, session durations, FDs, and memory.

### Exercise G — Which timeout should be used for gRPC streaming?

An RPC can legitimately stay silent for 90 seconds between messages, yet `grpc_read_timeout` is 60 seconds.

**Answer:** Tune `grpc_read_timeout` to match legitimate silence gaps and SLAs, or design a heartbeat/message cadence. Also keep client gRPC deadlines; proxy timeouts do not replace RPC deadlines.

## 15. Long-lived connection observability checklist

- [ ] Distinguished TCP connections, HTTP requests, WebSocket sessions, HTTP/2 streams, gRPC RPCs, and stream sessions.
- [ ] Dashboards separate connection counts from RPC/message counts.
- [ ] WebSocket handshakes are verified via status 101 and `Upgrade`/`Connection` headers.
- [ ] Application-layer gauge tracks active WebSocket sessions.
- [ ] Session duration, message rate, byte rate, ping/pong RTT, and close codes are tracked.
- [ ] Factored in that WebSocket access logs appear only when tunnels close.
- [ ] gRPC runs over HTTP/2 with proper module/protocol configuration.
- [ ] RPC in-flight, duration histograms, gRPC status, deadlines, and cancellation metrics exist.
- [ ] HTTP 200 is never used as sole proof of gRPC success.
- [ ] HTTP/2 connections are distinguished from concurrent RPC streams.
- [ ] Stream log format sits in the `stream` context, not inside `http`.
- [ ] Stream `$status` is distinguished from HTTP status.
- [ ] `session_time`, bytes, upstream address, and connect/first-byte timings are recorded for streams.
- [ ] Factored in that stream access logs are written only when sessions end.
- [ ] Timeouts are understood as intervals between I/O operations where specified by directives.
- [ ] Heartbeats, gRPC deadlines, TCP keepalive, and Nginx timeouts serve distinct goals.
- [ ] `worker_connections` and file descriptors are monitored alongside OS limits.
- [ ] Capacity is measured via load tests rather than merely multiplying configured connection counts.
- [ ] Dashboards include Nginx, application, OS, and backend metrics.
- [ ] Alerts rely on baselines and SLAs, covering reconnect storms, deadlines, timeouts, and FD pressure.
- [ ] Metric labels have low cardinality; logs contain no tokens, cookies, or sensitive payloads.
- [ ] Trace/request IDs are forwarded and logged by backends when correlation is needed.
- [ ] Status endpoints are protected and not exposed publicly.
- [ ] Verified `nginx -t`, listeners, logs after connection close, and resource usage.

## 16. References

- [NGINX WebSocket proxying](https://nginx.org/en/docs/http/websocket.html) — handshakes, `Upgrade`/`Connection` headers, and `proxy_read_timeout`.
- [NGINX ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_read_timeout`, `proxy_send_timeout`, and proxy connection behavior.
- [NGINX ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html) — `grpc_pass`, HTTP/2 requirement, gRPC timeouts, and trailer forwarding.
- [NGINX ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html) — HTTP/2 and concurrent streams.
- [NGINX ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — `Active connections`, `accepts`, `handled`, `requests`, `Reading`, `Writing`, and `Waiting`.
- [NGINX ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html) — stream `log_format`, `access_log`, and session variables.
- [NGINX ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html) — `proxy_timeout` and stream proxy behavior.
- [OpenTelemetry semantic conventions for gRPC](https://opentelemetry.io/docs/specs/semconv/rpc/grpc/) — RPC duration, status codes, and trace attributes.

---

### Remember

Observing long-lived connections requires separating connections from requests, sessions, HTTP/2 streams, and RPCs. WebSocket access logs usually appear only when the tunnel closes; gRPC HTTP 200 does not guarantee RPC success because the outcome sits in the `grpc-status` trailer; stream access logs record TCP/UDP sessions when the session ends.

Use Nginx to monitor handshakes, upstreams, bytes, timings, and proxy errors; use application metrics to measure active WebSockets, RPCs in flight, message rates, close codes, and gRPC statuses. Nginx timeouts usually measure idle gaps between I/O operations rather than total duration. Combine those metrics with worker connections, file descriptors, memory, and network to detect saturation before connections drop.
