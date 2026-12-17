# Timeouts When a WebSocket Connection Has No Data

## 1. Why Does a WebSocket Disconnect Even After Connecting Successfully?

A chat app, real-time dashboard, or game can open a WebSocket connection through Nginx:

~~~mermaid
flowchart LR
    C["Browser / WebSocket client"] -->|"HTTP Upgrade"| N["Nginx reverse proxy"]
    N -->|"HTTP/1.1 Upgrade"| B["WebSocket backend"]
    B -->|"101 Switching Protocols"| N
    N -->|"101"| C
    C <-->|"WebSocket frames"| N
    N <-->|"WebSocket frames"| B
~~~

The client receives the `101 Switching Protocols` response, the protocol upgrades to WebSocket, and the application works normally. After a period without messages, the connection closes. Users may see "connection lost," an abnormal close code, or have to reconnect manually.

A frequent cause is Nginx reaching **the upstream read timeout**. In HTTP proxying, `proxy_read_timeout` defaults typically to 60 seconds and is measured **between two consecutive read operations from the proxied server**, not the total lifetime of the response. After the WebSocket upgrade, Nginx forwards data bidirectionally; if the backend sends no bytes for longer than the timeout, Nginx may close the tunnel.

This means:

- A WebSocket active for hours can remain connected as long as data from the backend to Nginx arrives more frequently than the idle timeout.
- A WebSocket that just completed its handshake can still be dropped after ~60 seconds if the backend stays completely silent and Nginx keeps the default timeout.
- Increasing `proxy_read_timeout` permits a longer silent period, but does not generate heartbeats, does not detect dead clients, and does not cap total session duration.
- Ping/Pong, application heartbeats, TCP keepalive, and reconnects are distinct mechanisms; choose the right ones for application requirements.

This lesson belongs to the **WebSocket** chapter of the **NETWORK_PROXY_NGINX** module: practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while connecting caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Describe the HTTP Upgrade handshake and when a connection becomes a WebSocket tunnel.
2. Explain why an idle WebSocket can be closed by `proxy_read_timeout`.
3. Distinguish `proxy_read_timeout`, `proxy_send_timeout`, `send_timeout`, `keepalive_timeout`, and intermediate-layer timeouts.
4. Understand the direction of Ping/Pong traffic and why heartbeats from the backend keep the upstream stream active.
5. Distinguish WebSocket Ping/Pong control frames from application-level heartbeats and TCP keepalive.
6. Configure Nginx to forward `Upgrade`/`Connection` properly, set timeouts aligned with idle policy, and protect long-lived connections.
7. Design dead-peer detection, reconnects, re-authentication, and session recovery.
8. Practice testing WebSockets with and without heartbeats using Nginx and Node.js.

## 2. WebSocket Handshake and the Tunnel After Upgrade

WebSocket typically starts with an HTTP/1.1 request containing protocol-upgrade headers:

~~~http
GET /ws HTTP/1.1
Host: realtime.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
~~~

The server accepts the upgrade with a response:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

After the 101 response, both sides exchange **WebSocket frames** over the same connection. There is no longer an independent HTTP request and HTTP response per message. The connection can stay open long-term and carry traffic in both directions.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as WebSocket backend
    C->>N: GET /ws + Upgrade: websocket
    N->>B: GET /ws + Upgrade headers
    B-->>N: 101 Switching Protocols
    N-->>C: 101 Switching Protocols
    loop Connection kept open
        C->>N: WebSocket data / Ping
        N->>B: Frame from client
        B-->>N: Data / Pong / Ping
        N-->>C: Frame from backend
    end
~~~

Nginx must forward the hop-by-hop headers needed for the upgrade. `Upgrade` and `Connection` are not forwarded automatically like normal headers; proxy configuration must set them explicitly.

**Crucial state transition:** before 101, Nginx is proxying an HTTP handshake and waiting for response headers from the backend. After 101, the connection becomes a bidirectional tunnel. An error before 101 can surface as HTTP 4xx/5xx; an idle timeout after 101 typically surfaces as a closed WebSocket connection, not a new HTTP 504 response.

## 3. Which Timeouts Track WebSocket Silence?

WebSocket traffic through Nginx flows in two directions:

- Client → Nginx → upstream.
- Upstream → Nginx → client.

Timeouts apply to different directions:

| Directive | Direction/Stage | Primary Role in Proxy | Is It Total WebSocket Lifetime? |
| --- | --- | --- | --- |
| `proxy_connect_timeout` | Nginx → upstream, establishing connection | Limits time to connect to backend before handshake. | No. |
| `proxy_read_timeout` | Upstream → Nginx | Wait interval between two consecutive reads from upstream. After upgrade, this is the idle timeout that commonly closes silent WebSockets. | No. |
| `proxy_send_timeout` | Nginx → upstream | Wait interval between two consecutive writes when sending request/frames to upstream. | No. |
| `send_timeout` | Nginx → client | Wait interval between two consecutive writes when sending data to client. | No. |
| `keepalive_timeout` | Client ↔ Nginx, waiting for next HTTP request | How long an idle HTTP keep-alive connection stays open between requests. | Does not apply as a WebSocket tunnel idle timer. |
| CDN/LB/firewall timeouts | Varies by hop | Can enforce idle connection or hard connection lifetimes. | Depends on that hop's policy. |

### 3.1. proxy_read_timeout Is the Key Timeout for Silent Backends

Configuration:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_read_timeout 60s;
}
~~~

If after the handshake the backend sends no data toward Nginx for 60 seconds, Nginx may close the connection. This is **the interval between reads**, not a cap on the entire session.

Example with a 60-second timeout:

~~~text
WebSocket connection upgraded successfully
  |
  +-- Backend sends message at 10s
  +-- Backend sends Ping at 30s
  +-- Backend sends message at 55s
  +-- Backend sends Ping at 80s
  +-- ...
  |
Each upstream read interval < 60 seconds
Connection can live longer than 60 seconds
~~~

Conversely:

~~~text
WebSocket connection upgraded successfully
  |
  +-- Backend sends 101 response
  +-- Backend sends no frames for 60 seconds
  |
Nginx hits proxy_read_timeout
Tunnel may be closed
~~~

Users will not necessarily observe exactly 60.000 seconds: timers, schedulers, byte arrival timing, buffering across hops, and versions can shift the observed close time.

### 3.2. proxy_send_timeout on the Nginx-to-Backend Write Direction

If the client sends messages continuously, but the backend stops reading and Nginx cannot write the next bytes to upstream within `proxy_send_timeout`, the write operation may time out.

This is not a general idle timeout for every quiet connection. If there is no data to write, there is no pending write operation for pure silence to trigger this timeout. Treat it as a limit on **whether data writes make progress**.

### 3.3. send_timeout on the Nginx-to-Client Direction

If the backend sends lots of data while the client stops reading, Nginx can experience backpressure writing to the client. `send_timeout` limits the wait between consecutive writes to the client.

For WebSocket, this covers upstream → Nginx → client. It does not replace `proxy_read_timeout`, because upstream-read timeouts and downstream-write timeouts have different causes.

### 3.4. keepalive_timeout Does Not Keep WebSockets Alive

HTTP core's `keepalive_timeout` governs idle client connections **between HTTP requests**. Once a WebSocket upgrades, the connection becomes a tunnel. Do not raise `keepalive_timeout` expecting to fix a WebSocket closed by `proxy_read_timeout`.

## 4. Ping/Pong: Control Data at the WebSocket Layer

The WebSocket protocol defines control frames, including:

- **Ping**: sent by an endpoint to check the peer or keep the connection active.
- **Pong**: peer response to Ping; payload is normally echoed back identically.
- **Close**: both sides execute protocol connection closure.

~~~mermaid
sequenceDiagram
    participant B as Backend
    participant N as Nginx
    participant C as Browser
    B->>N: WebSocket Ping frame
    N->>C: WebSocket Ping frame
    C-->>N: WebSocket Pong frame
    N-->>B: WebSocket Pong frame
    Note over B,N: Backend sent data from upstream
    Note over N,C: Tunnel continues operating
~~~

In browsers, the WebSocket API automatically replies with Pong upon receiving Ping; JavaScript has no standard `ws.ping()` method on the browser `WebSocket` object to craft control Pings itself. Web apps commonly use an **application-level heartbeat** when sending a heartbeat message from JavaScript.

### 4.1. Why Should the Backend Proactively Send Ping?

`proxy_read_timeout` waits for data **from upstream**. When the backend sends a Ping frame, that frame travels from the backend through Nginx to the client, generating an upstream read event. The client replies with Pong back toward the backend.

Common pattern:

1. The backend proactively sends a WebSocket Ping on an interval.
2. The client automatically replies with Pong per protocol (for browser WebSockets).
3. The backend monitors Pongs to detect disconnected clients.
4. Nginx receives frames from upstream regularly, avoiding silent gaps longer than `proxy_read_timeout`.

A heartbeat every 20–30 seconds is a common starting point when the shortest idle timeout along the path is 60 seconds; measure and leave margin. These are illustrative values, not mandatory standards.

### 4.2. Client Ping Does Not Replace Backend Heartbeat in All Cases

Suppose the client sends a Ping frame, but the backend does not reply with Pong. Nginx sees client → upstream write activity, yet receives no new data read from upstream. `proxy_read_timeout` can still expire.

If the backend receives Ping and returns Pong, Pong is upstream data and can keep the read stream active. However, browser JavaScript cannot initiate control Pings directly, and custom clients may behave differently.

**Do not ask only "did the client send something?"** Verify whether data actually flows in the **upstream → Nginx** direction within the timeout window.

### 4.3. Application Heartbeat Differs from Control Ping/Pong

Some applications send a JSON message:

~~~json
{"type":"heartbeat","timestamp":1730000000}
~~~

The backend responds:

~~~json
{"type":"heartbeat-ack","timestamp":1730000000}
~~~

This is an application message, not a WebSocket control frame. It can help:

- Verify the session or user state.
- Measure application latency.
- Synchronize time or connection state.
- Detect a hung backend unable to process messages even though TCP remains open.

If the backend sends an ACK, upstream data traverses Nginx and resets the read timer. If the client sends heartbeats while the server **does not reply**, the message proves only client → backend activity; it does not ensure `proxy_read_timeout` is reset.

### 4.4. Nginx Does Not Generate WebSocket Pings Itself

An Nginx reverse proxy forwards frames between client and upstream. Do not assume Nginx sends periodic Ping/Pong frames on behalf of the application. Implement heartbeats in the WebSocket server/client or a protocol-aware application layer.

## 5. TCP Keepalive Is Not the Same as a WebSocket Heartbeat

TCP keepalive is an OS-level mechanism that probes a TCP peer when a connection is idle per socket/kernel configuration. It is not a WebSocket Ping frame and carries no business meaning.

| Mechanism | Layer | Purpose | Can It Replace `proxy_read_timeout`? |
| --- | --- | --- | --- |
| WebSocket Ping/Pong | WebSocket | Check peer liveness and keep protocol-layer activity. | Does not replace the directive; Ping from upstream generates traffic Nginx reads. |
| Application heartbeat | Application | Confirm application session/logic still works. | Does not replace the directive; ACK from upstream can generate readable data. |
| TCP keepalive | TCP/kernel | Detect some dead peers/networks while idle. | No. TCP probes are not generally treated as WebSocket data read by the proxy to reset the timer. |
| `proxy_read_timeout` | Nginx HTTP proxy | Close connection if no upstream data arrives within configured interval. | This is the timeout to configure per idle policy. |

Nginx provides TCP keepalive options such as `proxy_socket_keepalive` for upstream sockets in supported versions, or `so_keepalive` on listeners. They configure TCP socket behavior; they do not generate WebSocket Ping frames or replace application-layer heartbeats.

## 6. Configuring Nginx to Proxy WebSocket

A basic configuration:

~~~nginx
# Place in the http context.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_backend {
    server 127.0.0.1:19081;
}

server {
    listen 80;
    server_name realtime.example.com;

    location /ws/ {
        proxy_pass http://websocket_backend;

        # WebSocket Upgrade over HTTP/1.1.
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        # Host and client info for the application.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Idle/read-write gap timeouts for the tunnel.
        proxy_read_timeout 75s;
        proxy_send_timeout 75s;
    }
}
~~~

### 6.1. Why Is map Needed for Connection?

`Upgrade` and `Connection` are hop-by-hop headers. Nginx does not forward them automatically the way a WebSocket app expects, so they must be explicitly set:

~~~nginx
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
~~~

`map` enables:

- When the client sends an `Upgrade` header, upstream receives `Connection: upgrade`.
- When the request lacks Upgrade, the Connection value can be `close` per the standard pattern.

If a location strictly serves WebSockets and always requires upgrade, a static `Connection "upgrade"` can work, though `map` is more flexible if the server/location also handles other HTTP requests.

### 6.2. Why Declare proxy_http_version 1.1?

Explicit configuration:

~~~nginx
proxy_http_version 1.1;
~~~

ensures Nginx speaks HTTP/1.1 to upstream to carry out the traditional Upgrade mechanism. Some older Nginx versions defaulted upstream connections to HTTP/1.0; defaults and protocol behavior change across versions. Writing the directive explicitly makes the config portable and easier to audit.

The lab uses HTTP/1.1 Upgrade. HTTP/2 WebSocket mechanisms such as extended CONNECT have separate support requirements; do not assume this Upgrade config automatically covers all HTTP/2 WebSocket methods.

### 6.3. proxy_pass and URI

In the example:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
}
~~~

`proxy_pass` has no URI component, so Nginx forwards the request URI per proxy rules; the backend must serve `/ws/...`.

If the backend only listens on `/socket`, design the URI mapping accurately. A trailing slash on `proxy_pass` changes how location prefixes are replaced; inspect the actual request path at the backend before misdiagnosing a route error as a timeout.

### 6.4. Timeout Must Exceed the Heartbeat Interval, Yet Remain Bounded

Example:

~~~nginx
proxy_read_timeout 75s;
proxy_send_timeout 75s;
~~~

The backend might send a Ping every 20 seconds. The heartbeat interval must be smaller than **the smallest idle timeout** along the path, including CDNs, load balancers, ingress controllers, firewalls, and Nginx. Setting Nginx to 1 hour while an upstream LB closes connections after 60 seconds still will not keep the connection open for 1 hour.

Setting excessively large timeouts also does not replace heartbeats. A dead backend whose TCP socket failure is not yet detected can hold connections and resources longer; combine ping/pong, dead-peer detection timeouts, and a reconnect policy.

## 7. Choosing Heartbeat Intervals and Timeouts

Suppose the path has:

| Component | Example Idle Timeout |
| --- | ---: |
| CDN | 90 seconds |
| Load balancer | 75 seconds |
| Nginx `proxy_read_timeout` | 75 seconds |
| Firewall/NAT | 120 seconds |
| Client policy | 100 seconds |

The shortest idle timeout is **75 seconds**. Sending a backend Ping every 20 seconds leaves generous margin, provided frames traverse every hop.

A starting rule:

~~~text
Heartbeat interval < smallest idle timeout
~~~

Example:

~~~text
Smallest idle timeout: 75s
Server → client heartbeat: 20s
Margin: ~55s
~~~

There is no mandatory percentage formula. Account for jitter, event loop pauses, GC, CPU pressure, network congestion, and delayed timers. With a 70-second heartbeat and a 75-second timeout, a minor delay can cause disconnects.

### 7.1. Heartbeats Have a Cost

A system with 100,000 WebSocket connections sending a Ping every 20 seconds generates roughly 5,000 Pings per second, plus Pongs and framing overhead. That is significant traffic and processing work.

Balance:

- Frequent enough heartbeats to beat idle timeouts.
- Not so frequent as to waste CPU/network bandwidth.
- Jitter so all connections do not emit Pings at the exact same instant.
- Using heartbeats to detect dead peers, not merely to reset timers.
- Tracking connection counts, ping timeouts, RTT, and reconnect rates.

With many clients, stagger heartbeat schedules per connection rather than using a single synchronized tick.

### 7.2. Heartbeats Should Not Be Business Messages

Do not use fake chat events or fake transactions as heartbeats when Ping/Pong works. Control frames do not pollute the event stream and have standard semantics. If you must test application logic, use a dedicated application heartbeat with clearly defined ACKs, timeouts, and permissions.

## 8. Silent Connections, Dead Peers, and Detection

Several states look identical from Nginx's perspective:

1. **Healthy backend with no events:** the real-time application simply has no new data.
2. **Client asleep or offline:** the backend still believes the socket is open.
3. **Hung backend process:** TCP stays open, but no frames are sent.
4. **NAT/firewall drops state:** packets fail in one or both directions.
5. **Network partition:** client and server cannot communicate, yet neither received FIN/RST.
6. **Dead backend:** the kernel may not notify the remote peer right away.

`proxy_read_timeout` knows only that **no upstream data arrived within the interval**; it does not know which business condition occurred.

A WebSocket server can track liveness state:

~~~text
connection opened
    |
    +-- send Ping
    |
    +-- receive Pong before deadline?
          |
          +-- yes: mark peer alive; schedule next Ping
          |
          +-- no: terminate connection; release session/resources
~~~

When a client vanishes without sending a Close frame, the backend may detect it only after a Ping/Pong timeout or socket error. If the server only waits for application messages without heartbeats, zombie connections can linger longer than desired.

### 8.1. Not Every Quiet Connection Is Dead

A rarely updated dashboard might have no events for several minutes yet still need its subscription kept open. If timeouts are low, send appropriate heartbeats. If the app does not need to keep quiet connections open, it can proactively close them and let clients reconnect when needed.

**Idle does not mean unhealthy.** Heartbeats check peer responsiveness; business health requires separate checks.

## 9. Reconnect and Failover: Open Tunnels Do Not Migrate Backends

Nginx selects an upstream when starting the WebSocket handshake. After `101 Switching Protocols` succeeds, the connection tunnels to the chosen peer.

~~~mermaid
flowchart TD
    A["Client starts WebSocket"] --> B["Nginx selects upstream A"]
    B --> C["101 handshake succeeds"]
    C --> D["Bidirectional tunnel to A"]
    D --> E{"A fails / tunnel timeout?"}
    E -->|"No"| D
    E -->|"Yes"| F["Connection closes"]
    F --> G["Client reconnects"]
    G --> H["Nginx selects upstream under current config"]
~~~

Nginx cannot move an open tunnel from backend A to backend B while preserving WebSocket state, message sequences, and sessions. If A dies or the tunnel times out:

- The client must detect `close`/`error` and reconnect.
- The new handshake request can be routed by Nginx to another upstream.
- The new backend may know nothing of the old session, subscriptions, or message state.
- The application must re-authenticate and restore state as appropriate.

### 9.1. Reconnect Needs Backoff and Jitter

Do not let thousands of clients reconnect simultaneously when a backend or Nginx recovers. A common strategy:

- Retry after ~1 second.
- Increase delay via exponential backoff.
- Cap the delay, e.g., 30 seconds.
- Add random jitter to spread load.
- Reset backoff once the connection stays healthy long enough.

Values are examples; balance user experience against backend recovery capacity.

### 9.2. Sessions and Message Replay

If clients need to resume from previous state:

- Use verified user/session tokens.
- Use sequence numbers or event IDs.
- Store subscriptions/state where a new backend can read them.
- Have clients send a cursor/last-seen ID on reconnect.
- Have the server return a snapshot or replay missing data.
- Handle messages sent just before disconnect with unclear outcome via idempotency/deduplication.

WebSocket provides only a bidirectional transport channel; it does not guarantee exactly-once message delivery across reconnects.

## 10. TLS: WebSocket and WSS Through Nginx

WebSocket can use:

- `ws://`: unencrypted WebSocket over HTTP.
- `wss://`: WebSocket over TLS.

A public Nginx can terminate TLS and proxy internal HTTP:

~~~nginx
server {
    listen 443 ssl;
    server_name realtime.example.com;

    ssl_certificate /etc/nginx/tls/realtime.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/realtime.key;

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
~~~

This is client → Nginx TLS; Nginx → backend stays HTTP. If the internal network needs end-to-end TLS or trust boundaries demand it, use an HTTPS upstream:

~~~nginx
location /ws/ {
    proxy_pass https://websocket_backend_tls;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;

    proxy_ssl_server_name on;
    proxy_ssl_name websocket.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_read_timeout 75s;
    proxy_send_timeout 75s;
}
~~~

TLS name, CA, and certificate must match the backend. Valid frontend TLS does not mean upstream TLS is verified. If an upstream group has multiple servers, every selectable peer must hold a certificate matching the verification name, or trust/naming must be designed accordingly.

When using WSS, WebSocket Ping/Pong runs inside the TLS connection; TLS does not alter the meaning of tunnel idle timeouts.

## 11. WebSocket Security and Related Headers

### 11.1. Origin Validation

Browsers send `Origin` during the handshake. The server should check origin against an appropriate allowlist to mitigate Cross-Site WebSocket Hijacking, especially when authentication depends on automatically sent cookies.

Application-level logic example:

~~~javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function isAllowedOrigin(origin) {
  return allowedOrigins.has(origin);
}
~~~

Do not treat `Origin` as authentication; non-browser clients can forge this header. The server must still verify tokens/sessions and authorize every action.

### 11.2. Host and Forwarded Headers

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

These headers tell the backend the hostname/scheme/IP per the proxy model, but trust boundaries must be defined. If Nginx sits behind a CDN/LB, `$remote_addr` can be the preceding proxy's IP; trust forwarded headers only from authorized proxies. Never rely on arbitrary client-supplied headers for authorization.

### 11.3. Tokens in Query Strings Can Leak into Logs

Some clients place access tokens in the query string:

~~~text
wss://realtime.example.com/ws?token=secret
~~~

This can expose tokens in access logs, tracing, analytics, or diagnostic history. Prefer platform-appropriate authentication (secure cookies, headers when the client supports them, short-lived single-use tickets); if query tokens are unavoidable, limit lifetimes and strip/redact queries from logs.

### 11.4. Rate Limits and Connection Limits

WebSockets may generate few HTTP requests while holding many long-lived connections. `limit_req` limits HTTP handshake request rates, whereas messages are not independent HTTP requests, so `limit_req` does not limit message rates inside the tunnel.

To limit messages per user/tenant, the WebSocket backend must enforce quotas, message sizes, authorization, and rate policies at the application layer. `limit_conn` can cap concurrent connections by an appropriate key, though keys must be chosen carefully to avoid grouping many legitimate users behind NAT into too tight a bucket.

Monitor:

- Total open WebSockets.
- Connections per user/tenant/normalized IP.
- Handshake failures and HTTP statuses.
- Ping/Pong timeouts and close reasons.
- Reconnect rates and session restore failures.
- Message rates, message sizes, and queue/backpressure.

## 12. Logging and Diagnosing Idle Timeouts

Nginx usually writes access logs when a request completes. For WebSockets, the access log may appear only after the tunnel closes; while the connection remains open, the unfinished request log may not yet exist.

A useful log format:

~~~nginx
log_format websocket_trace
    'time=$time_iso8601 '
    'remote=$remote_addr host=$host request="$request" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time"';

server {
    listen 8080;
    server_name realtime.lab.test;

    access_log /var/log/nginx/websocket-access.log websocket_trace;
    error_log /var/log/nginx/websocket-error.log info;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 75s;
    }
}
~~~

This is an illustrative example; if the server also handles normal HTTP requests, use `map` as in Section 6 instead of setting `Connection "upgrade"` for every request.

### 12.1. What Do the Log Variables Tell Us?

| Variable | Meaning | Limitation |
| --- | --- | --- |
| `$status` | Client-side handshake/response status, usually `101` on successful upgrade. | Does not reflect application-layer WebSocket close codes. |
| `$request_time` | How long the request existed until log write. | Does not show when individual messages or heartbeats arrived. |
| `$upstream_addr` | Selected backend. | Does not show full backend session state. |
| `$upstream_status` | Status from upstream, usually `101` on successful upgrade. | Not a WebSocket close code. |
| `$upstream_connect_time` | Time to establish upstream connection. | Does not measure tunnel duration. |
| `$upstream_header_time` | Time to upstream response headers. | For WebSocket, usually relates to the `101` handshake, not individual frames. |
| `$upstream_response_time` | Upstream response/tunnel duration as measured by the module. | Not per-message latency. |

After a successful upgrade, seeing `status=101` in the access log followed by a closed connection does not mean the HTTP handshake failed. Inspect error logs, backend heartbeat logs, client close/error events, and configured timeouts.

### 12.2. WebSocket Close Codes Differ from HTTP Statuses

Common standard close codes:

- `1000`: normal closure.
- `1001`: endpoint going away, such as server shutdown or client navigating away.
- `1006`: abnormal status when the connection closes without receiving a Close frame; this code is reserved for local observation and must not be sent in a Close frame.
- `1008`: policy violation.
- `1011`: server error.

If Nginx closes a TCP tunnel due to a timeout, the client may report `1006` because it did not receive a valid WebSocket Close frame. That is not HTTP 1006, and you should not search for `status=1006` in Nginx access logs.

## 13. Lab: Comparing WebSocket With and Without Heartbeat

The lab uses:

- Nginx loopback at `127.0.0.1:18080`.
- Node.js WebSocket backend at `127.0.0.1:19081`.
- `proxy_read_timeout 60s`.
- Backend sends Ping every 20 seconds in heartbeat mode.
- `?heartbeat=off` mode where the backend sends no periodic frames.

The goal is to prove that a connection without upstream data is closed by the idle timeout, while a connection with periodic Pings stays alive longer than the timeout.

**Prerequisites:** a Linux lab machine with Nginx, Node.js, and npm; ports 18080/19081 free; permissions to create lab files and reload Nginx. The commands below are hands-on guidance for learners; do not create extra files in the learning material directory beyond the assigned lesson files. Bind only to loopback; never expose test endpoints to the Internet.

### 13.1. Install Dependencies and Create the Node.js WebSocket Server

Create the lab directory and install packages:

~~~bash
mkdir -p websocket-timeout-lab
cd websocket-timeout-lab
npm init -y
npm install ws wscat
~~~

Create `server.js`:

~~~javascript
const http = require("node:http");
const { WebSocketServer, WebSocket } = require("ws");

const server = http.createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("backend-ok\n");
    return;
  }

  res.writeHead(404);
  res.end("not found\n");
});

const wss = new WebSocketServer({
  server,
  path: "/ws"
});

function markAlive() {
  this.isAlive = true;
}

wss.on("connection", (socket, req) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const heartbeatOff = url.searchParams.get("heartbeat") === "off";

  socket.isAlive = true;
  socket.on("pong", markAlive);

  socket.on("message", (data) => {
    if (socket.readyState === WebSocket.OPEN) {
      socket.send("echo: " + data.toString());
    }
  });

  console.log(
    "WebSocket connected; heartbeat=",
    heartbeatOff ? "off" : "on"
  );

  if (!heartbeatOff) {
    const timer = setInterval(() => {
      if (socket.readyState !== WebSocket.OPEN) {
        clearInterval(timer);
        return;
      }

      if (socket.isAlive === false) {
        console.log("Pong not received; terminating peer");
        clearInterval(timer);
        socket.terminate();
        return;
      }

      socket.isAlive = false;
      socket.ping();
    }, 20000);

    socket.on("close", () => clearInterval(timer));
    socket.on("error", () => clearInterval(timer));
  }

  socket.on("close", (code, reason) => {
    console.log("WebSocket closed:", code, reason.toString());
  });
});

server.listen(19081, "127.0.0.1", () => {
  console.log("WebSocket backend on 127.0.0.1:19081");
});
~~~

The backend uses the `ws` package to emit Ping control frames. Browser WebSocket clients and `wscat` automatically reply with Pong under normal WebSocket client behavior. `heartbeat=off` skips the Ping timer to simulate a silent backend.

Run the backend:

~~~bash
node server.js
~~~

### 13.2. Nginx Configuration

Create a file included inside the `http` context. If placed in `conf.d/*.conf` already included from `http`, do not nest `http { ... }`.

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_lab_backend {
    server 127.0.0.1:19081;
}

log_format websocket_lab
    'time=$time_iso8601 host=$host request="$request" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status"';

server {
    listen 127.0.0.1:18080;
    server_name websocket.lab.test;

    access_log /var/log/nginx/websocket-lab-access.log websocket_lab;
    error_log  /var/log/nginx/websocket-lab-error.log info;

    location = /health-nginx {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }

    location /ws {
        proxy_pass http://websocket_lab_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }
}
~~~

`proxy_read_timeout 60s` is intentionally kept low for quick observation. The backend heartbeat runs every 20 seconds, providing margin for the tunnel. These timeouts are lab values, not recommendations for every production service.

### 13.3. Check Configuration and Listeners

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Reload only if `nginx -t` passes. If Nginx is not running, use your environment's start procedure. In containers without systemd, use the corresponding Nginx management mechanism.

Verify the Nginx listener `127.0.0.1:18080` and Node listener `127.0.0.1:19081`. If a port is in use, choose another port and update every lab config/command consistently.

### 13.4. Test HTTP Before Upgrading

~~~bash
curl -i http://127.0.0.1:18080/health-nginx
curl -i http://127.0.0.1:19081/health
~~~

These two health endpoints confirm Nginx and Node are running. They do not prove WebSocket Upgrade works; you must test the handshake using a WebSocket client.

### 13.5. Test Connection Without Heartbeat

Open a second terminal in the lab directory:

~~~bash
npx wscat -c "ws://127.0.0.1:18080/ws?heartbeat=off"
~~~

Expect the connection to succeed. `wscat` typically shows Connected. Send no messages and ensure the backend sends no frames after the handshake.

After ~60 seconds idle, Nginx may close the tunnel because `proxy_read_timeout` expired. The client may report disconnected/abnormal closure; without a WebSocket Close frame, many clients show code `1006`.

**Key observation:** the HTTP handshake succeeded (101), yet the tunnel terminated later. This is an idle issue in the WebSocket phase, not Nginx lacking Upgrade support.

### 13.6. Test Connection With Heartbeat

Reconnect:

~~~bash
npx wscat -c "ws://127.0.0.1:18080/ws"
~~~

The backend sends Ping every 20 seconds. `wscat` replies with Pong automatically. Leave the connection open longer than 60 seconds (e.g., 2 minutes) without typing a message.

Expect the connection to stay alive because the backend periodically sends Ping frames and Nginx reads data from upstream before the 60-second window expires.

Try sending a message in the terminal:

~~~text
hello
~~~

The backend echoes back:

~~~text
< echo: hello
~~~

The echoed message is application data; Ping/Pong remains separate control frames. Both types of data keep activity flowing, though they serve different purposes.

### 13.7. Test Heartbeat When the Client Does Not Return Pong

To test dead-peer detection on the backend, you need a test client that does not auto-reply Pong or actively blocks control-frame handling. Standard `wscat` replies with Pong automatically, so it is not suitable for that test.

When the server sends Ping and receives no Pong before the next cycle, the lab Node server marks `isAlive=false` and terminates the socket. This is **server-side unresponsive peer detection**, distinct from Nginx closing the tunnel due to `proxy_read_timeout`.

### 13.8. Inspect Logs

~~~bash
sudo tail -n 80 /var/log/nginx/websocket-lab-access.log
sudo tail -n 80 /var/log/nginx/websocket-lab-error.log
~~~

After the tunnel closes, the access log may show:

- `status=101`: Upgrade handshake succeeded.
- `request_time` near 60 seconds when the backend had no heartbeat.
- `upstream_addr` showing the backend that handled the connection.

With heartbeats enabled, `request_time` can be much longer and is written only when the connection closes. The error log may mention upstream timed out or peer closed connection, though exact wording depends on Nginx version and closing stage.

### 13.9. Test Raising Timeout Without Heartbeat

In the lab, change:

~~~nginx
proxy_read_timeout 180s;
~~~

Run `nginx -t`, reload, and try `heartbeat=off` again. The connection can stay open longer before closing, yet it can still time out after ~180 seconds of silence.

This proves that raising the timeout only **extends the allowed silence window**. It creates no heartbeat, does not verify peer liveness, and can keep zombie connections around longer.

### 13.10. Restore and Clean Up the Lab

- Remove the test server block from included configuration.
- Run `nginx -t`, then reload the right instance.
- Stop the Node server and `wscat` clients.
- Clean up logs, package directories, and lab files per test machine policy.
- Confirm no test listeners remain.

Do not accidentally leave the 60s lab timeout or loopback listener in production configuration.

## 14. Common WebSocket Configuration Mistakes

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Handshake returns 400/426 or no 101 | Missing Upgrade/Connection, backend lacks WebSocket support, wrong URI. | Check handshake request/response and backend logs. |
| Handshake returns 502 | Backend unreachable, upstream DNS/TCP/TLS failure. | `$upstream_addr`, error log, connect directly to backend. |
| Handshake 101 then closes after ~60 seconds | Default `proxy_read_timeout` or idle timeout at a hop. | Measure idle time, backend heartbeats, LB/CDN timeouts. |
| Client → server messages sent yet still times out | Backend sends nothing back; client traffic does not guarantee resetting read timer. | Observe upstream → Nginx direction; verify Pong/ACK. |
| Backend sends Ping yet still closes | Heartbeat interval too long, delayed event loop, another hop has lower timeout. | Ping timestamps, shortest timeout, per-layer logs. |
| WebSocket works only with static `Connection "upgrade"` | Map/header forwarding misconfigured or request lacked Upgrade. | Check `$http_upgrade`, `$connection_upgrade`, handshake headers. |
| Normal HTTP routes break when Upgrade is hardcoded | `Connection: upgrade` sent for non-upgrade requests. | Use `map` and forward only when Upgrade is present. |
| Only some clients drop | Network/NAT, browser sleep, LB/CDN policy, client idle policy. | Compare client versions/networks and per-hop timeouts. |
| Reconnect succeeds yet state is lost | New backend lacks old session/subscription/message cursor. | Shared state, resume tokens, replay/snapshots. |
| Old connections drop after Nginx reload | Worker graceful/hard shutdown, deploy/drain. | Worker lifecycle, `worker_shutdown_timeout`, reconnect. |
| Many connections close simultaneously | Synchronized heartbeats, LB maintenance, Nginx reload, or network event. | Correlate timestamps, heartbeat jitter, node events. |
| Nginx returns 200 instead of 101 | Request not handled as WebSocket or routed to standard HTTP handler. | Check Upgrade headers, location, and backend route. |

### 14.1. 101 Does Not Mean the Session Will Live Forever

`101 Switching Protocols` only confirms the handshake was accepted. It does not promise:

- The backend stays available.
- The connection never hits an idle timeout.
- The client never sleeps or switches networks.
- A load balancer never closes the connection.
- Session state survives reconnects.
- Messages are processed exactly-once.

Monitoring must track both **handshake success** and **connection lifetime, close reasons, ping timeouts, and reconnect success**.

### 14.2. Do Not Confuse HTTP Statuses with WebSocket Close Codes

HTTP statuses appear during the handshake. After upgrade, the connection is governed by WebSocket frames and the close handshake. A client reporting `1006` is observing an abnormal transport closure; it does not mean the backend sent HTTP 1006 or Nginx returned status 1006.

## 15. Performance and Scalability of Long-Lived Connections

A WebSocket holds one TCP connection and typically one upstream connection for the session's duration. 50,000 concurrent users can correspond to tens of thousands of sockets on Nginx and the backends, even with low messages per second.

Pay attention to:

- `worker_connections` and Nginx worker count.
- OS/process file descriptor limits.
- Upstream/backend sockets and connection pools.
- Per-connection memory, TLS state, and buffers.
- Message queues, backpressure, and slow readers.
- CPU for heartbeats, serialization, and authorization.
- Network bandwidth and concurrent reconnect spikes.
- Connection limits at CDNs, LBs, firewalls, and Kubernetes ingress.

Do not mechanically set `worker_connections` equal to expected user count: every client connection, upstream connection, and other connection consumes slots. Load test and monitor actual socket counts.

### 15.1. Handshake Rate Limiting Differs from Message Limiting

`limit_req` in Nginx limits HTTP handshake request rates. After WebSocket upgrade, messages are not independent HTTP requests, so `limit_req` does not throttle message rates inside the tunnel.

To limit messages per user/tenant, the WebSocket backend must enforce quotas, message sizes, authorization, and rate policies at the application layer. `limit_conn` can help cap concurrent connections using a suitable key, but choose keys carefully to avoid unfairly grouping legitimate users behind NAT.

### 15.2. Load Balancing Picks a Backend Only at Handshake

Once Nginx selects a peer for a WebSocket, the tunnel stays pinned to that peer. `least_conn` or round robin can influence which backend is chosen for **new connections**, but does not distribute frames of an existing tunnel across backends.

If a node becomes overloaded or dies, connections on that node must close and clients reconnect so Nginx can pick another peer. Systems need shared session state or a resume mechanism for seamless continuity.

## 16. Step-by-Step Troubleshooting

When a WebSocket disconnects unexpectedly, investigate in order:

1. **Did the handshake receive 101?** If not, check routing, Upgrade headers, backend availability, and TLS.
2. **After how long did the connection close?** A repeatable drop near 60 seconds suggests default `proxy_read_timeout`, though each hop must be checked.
3. **Did the backend send upstream frames within that window?** Check Ping, Pong, messages, and timestamps.
4. **Did the client send data?** Distinguish client → upstream from upstream → Nginx.
5. **What is the shortest timeout in the proxy chain?** CDN/LB/firewalls may be shorter than Nginx.
6. **Is there a server/client heartbeat?** Check interval, jitter, event loop, and Pong replies.
7. **Was there an Nginx reload/deploy or backend restart?** Correlate connection close timestamps.
8. **Did clients reconnect and restore state?** Check sessions, tokens, cursors, and replay.

### Log Examples and Interpretation

~~~text
status=101 request_time=60.002 upstream_addr="127.0.0.1:19081"
~~~

This can show the handshake succeeded and the request lasted ~60 seconds. It **does not prove** with certainty that `proxy_read_timeout` was the cause; cross-check the error log and backend heartbeat timestamps.

~~~text
upstream timed out (110: Connection timed out) while reading upstream
~~~

Messages of this form suggest Nginx received no upstream data within the timeout window. Exact wording varies by version and phase. Check routes, heartbeats, and `proxy_read_timeout` configuration.

~~~text
client prematurely closed connection
~~~

The client may have closed the connection before Nginx finished; inspect browser/app logs, reconnects, client network, and LB. Do not assume a backend timeout solely from this message.

## 17. Production Deployment Checklist

### Handshake and Routing

- Correct `location` and WebSocket URI.
- `proxy_http_version 1.1` for the traditional Upgrade mechanism.
- Proper `Upgrade` and `Connection` forwarding using `map`.
- Backend returns `101 Switching Protocols`.
- Clear policies for Host, Origin, authentication, and forwarded headers.

### Timeouts and Heartbeats

- Identify the shortest idle timeout along the entire path.
- Set `proxy_read_timeout` large enough for heartbeat interval plus jitter.
- Set `proxy_send_timeout`/`send_timeout` according to write throughput and backpressure.
- Backend proactively Pings or returns upstream heartbeat ACKs.
- Monitor Pongs and close dead peers in the application.
- Do not rely on TCP keepalive as a replacement for WebSocket heartbeats.
- Do not confuse idle timeout with hard connection lifetime.

### Availability and Recovery

- Clients reconnect with exponential backoff and jitter.
- Re-authentication occurs after reconnect.
- Sequence IDs, replay/snapshots, or resume exist where required by business logic.
- Backends share state if new connections can land on another node.
- Controlled drain/rollout policy exists for long-lived connections.
- Connection/message limits and reconnect-storm protection are in place.

### Observability and Security

- Log handshake status, request time, upstream peer, and proxy errors.
- Track connection counts, lifetimes, Ping/Pong timeouts, and reconnect rates.
- Never log secret tokens or cookies in access logs.
- Verify Origin, sessions/tokens, and authorization for every message.
- Load test connection counts, memory, file descriptors, and heartbeat traffic.
- Run `nginx -t` before reloading and test both heartbeat-on and heartbeat-off connections in a controlled environment.

~~~mermaid
flowchart TD
    A["WebSocket disconnects"] --> B{"Did handshake return 101?"}
    B -->|"No"| C["Check Upgrade, route,\nTLS, and backend"]
    B -->|"Yes"| D{"Closes after fixed idle interval?"}
    D -->|"Yes"| E["Measure shortest timeout\nand upstream heartbeat"]
    D -->|"No"| F["Check client/network,\nreloads, and backend lifecycle"]
    E --> G{"Does backend send upstream\nframes regularly?"}
    G -->|"No"| H["Add Ping/heartbeat\nand check flushing"]
    G -->|"Yes"| I["Check LB/CDN/firewall,\njitter, and per-hop logs"]
    H --> J["Test reconnect and session recovery"]
    I --> J
    C --> J
    F --> J
~~~

## 18. Self-Test Questions

**Question 1.** What does HTTP `101 Switching Protocols` prove, and what does it not prove?

**Question 2.** Why can a silent WebSocket be closed by Nginx after ~60 seconds even when the handshake succeeded?

**Question 3.** Is `proxy_read_timeout 60s` total WebSocket lifetime or the wait interval between reads?

**Question 4.** A backend sends Ping every 20 seconds while `proxy_read_timeout` is 60 seconds. Why can the connection stay alive longer than 60 seconds?

**Question 5.** A client sends a message every 10 seconds, but the backend sends nothing back. Does that guarantee resetting `proxy_read_timeout`?

**Question 6.** Which two write directions do `proxy_send_timeout` and `send_timeout` apply to?

**Question 7.** Does `keepalive_timeout` replace `proxy_read_timeout` after WebSocket upgrade?

**Question 8.** Why does TCP keepalive not replace WebSocket Ping/Pong?

**Question 9.** Does the browser WebSocket API provide a standard JavaScript method to send a control Ping?

**Question 10.** If the backend Pings without receiving a Pong, how can the backend detect a dead peer?

**Question 11.** Does Nginx automatically emit periodic WebSocket Pings to keep the tunnel alive?

**Question 12.** Why does setting `proxy_read_timeout 1h` not guarantee a WebSocket lives for one hour?

**Question 13.** When backend A dies after the handshake, can Nginx transparently shift the open tunnel to backend B without disconnecting?

**Question 14.** Why might a reconnecting client be routed to a different backend and lose its session?

**Question 15.** Can the access log record `status=101` when the connection eventually times out?

**Question 16.** Is WebSocket code `1006` an HTTP status returned by Nginx?

**Question 17.** Does `limit_req` throttle individual WebSocket messages after upgrade?

**Question 18.** If a CDN idle timeout is 45 seconds while Nginx `proxy_read_timeout` is 300 seconds, which threshold should govern heartbeat design?

### Reference Answers

1. It confirms the Upgrade handshake was accepted; it does not promise the tunnel will stay open forever or that the application/backend is healthy.
2. Default `proxy_read_timeout` is typically 60 seconds and Nginx received no data from upstream in that window.
3. It is the wait interval between consecutive reads from upstream, not total lifetime.
4. Each Ping produces upstream data passing through Nginx before the idle interval expires.
5. No. Client traffic goes in the Nginx-to-upstream write direction; `proxy_read_timeout` waits for data in the opposite direction.
6. `proxy_send_timeout`: Nginx writing to upstream; `send_timeout`: Nginx writing responses to the client.
7. No. `keepalive_timeout` primarily handles idle client connections between HTTP requests; an upgraded WebSocket is a tunnel.
8. Kernel TCP keepalive does not carry WebSocket frames and does not substitute for the application activity the proxy awaits.
9. There is no standard `ping()` method on the browser WebSocket API; the browser automatically replies Pong on receiving Ping.
10. Send Ping, set a pending-Pong flag, and if no reply arrives before the deadline, terminate the connection and free state.
11. No. Heartbeats must be implemented at the backend/client or application layer.
12. CDNs/LBs/firewalls/clients may have shorter idle timeouts; the backend may also crash or restart.
13. No. The tunnel is bound to the selected peer; the client must reconnect to open a new handshake.
14. Nginx selects a new peer for the new connection, whereas old session/state may live on the prior backend.
15. Yes. `101` records the handshake; access logs are typically written when the request/tunnel finishes.
16. No. `1006` is a local observation code for abnormal closure without a valid Close frame.
17. No. `limit_req` limits HTTP handshakes/requests; message rates require backend policy.
18. Use the shortest idle timeout (45 seconds) as the baseline and set a heartbeat with clear margin, such as 10–15 seconds after testing the full path.

**Conclusion:** A successful WebSocket handshake only starts a long-lived tunnel. When a connection carries no data, check **the upstream → Nginx direction**, the silent gap, and the shortest idle timeout across the entire path. `proxy_read_timeout` is an I/O read gap timeout; backend Pings or application ACKs keep the upstream stream active, whereas TCP keepalive and `keepalive_timeout` cannot replace WebSocket heartbeats. When a tunnel closes, clients must reconnect and applications must recover sessions/state by design; Nginx cannot migrate an open WebSocket to another backend while keeping the same session.
