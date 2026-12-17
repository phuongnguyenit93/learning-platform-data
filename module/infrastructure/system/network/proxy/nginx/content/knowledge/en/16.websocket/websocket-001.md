# WebSocket HTTP Upgrade Handshake Mechanism and Bidirectional Connection

## 1. Why Do Applications Need WebSocket?

In the **WebSocket** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. Extended topics include caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends. WebSocket is well suited when a client needs to receive data immediately as soon as the server has new events, such as chat, notifications, real-time dashboards, task status updates, or online games.

Traditional HTTP request/response typically requires the client to send a request and then wait for a response. When using polling, the client must continuously send new requests. WebSocket establishes a **bidirectional (full-duplex)** connection: after a single HTTP-based handshake, the client and server can send data at any time over the same connection.

When Nginx sits in front of a WebSocket backend, it must properly forward the HTTP Upgrade process and maintain the bidirectional stream. If the `Upgrade` or `Connection` header is missing, the backend may handle the request as plain HTTP instead of returning `101 Switching Protocols`.

After this lesson, you will be able to explain how WebSocket differs from HTTP request/response; read the handshake and 101 response; understand frames, masking, ping/pong, and close; configure Nginx proxying; distinguish WS/WSS; choose timeouts, heartbeats, load balancing, connection limits, and logging; and test bidirectional traffic and troubleshoot errors.

> **Scope:** This lesson focuses on classic WebSocket over HTTP/1.1 per RFC 6455 and Nginx HTTP reverse proxy. WebSocket over HTTP/2 uses Extended CONNECT (RFC 8441), which is a different mechanism; do not assume an HTTP/1.1 Upgrade configuration automatically supports that path.

## 2. How Does WebSocket Differ from HTTP Request/Response?

### 2.1. Standard HTTP

The client sends a request, and the server returns a response. When new data is needed, the client typically sends another request or uses long polling/SSE.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Application
    C->>N: GET /api/messages
    N->>A: Proxy HTTP request
    A-->>N: HTTP 200 + JSON
    N-->>C: HTTP 200 + JSON
    Note over C,A: Client sends another request to fetch new data
```

### 2.2. WebSocket

WebSocket begins with an HTTP handshake, then transitions to a bidirectional framing protocol:

```mermaid
sequenceDiagram
    participant C as WebSocket Client
    participant N as Nginx
    participant A as WebSocket Backend
    C->>N: HTTP GET + Upgrade: websocket
    N->>A: Forward HTTP Upgrade
    A-->>N: 101 Switching Protocols
    N-->>C: 101 Switching Protocols
    Note over C,A: Connection is upgraded to a WebSocket tunnel
    C->>N: WebSocket frame
    N->>A: Forward frame
    A-->>N: WebSocket frame
    N-->>C: Forward frame
    A-->>N: Server proactively sends event
```

| Characteristic | Standard HTTP | WebSocket |
| --- | --- | --- |
| Initiation | HTTP request | HTTP Upgrade handshake |
| Communication | Request/response | Bidirectional, full-duplex |
| Server-initiated push | Requires polling, long polling, SSE, or another mechanism | Can send frames at any time |
| Termination | Request/response completes | Close frame or connection closed |
| Connection | Keepalive can be reused | One session holds the connection for its lifetime |
| Proxy | Processes request/response | Forwards bidirectional stream after 101 |

WebSocket does not replace HTTP for every endpoint. Applications typically use HTTP for login, initial data loading, and CRUD, and then use WebSocket for real-time events.

## 3. HTTP Upgrade Handshake per RFC 6455

### 3.1. Request from the Client

A classic WebSocket client sends an HTTP/1.1 GET with specific headers:

```http
GET /ws/chat HTTP/1.1
Host: app.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
```

- `GET`: classic handshake uses HTTP GET.
- `Upgrade: websocket`: the client requests switching the protocol to WebSocket.
- `Connection: Upgrade`: indicates that Upgrade applies to the current hop connection.
- `Sec-WebSocket-Key`: Base64-encoded random nonce used to verify the handshake.
- `Sec-WebSocket-Version: 13`: the standard WebSocket version per RFC 6455.
- `Origin`: origin of the web page initiating the connection in the case of a browser; the backend can validate it against an allowlist.

The client may send `Sec-WebSocket-Protocol` to propose subprotocols and `Sec-WebSocket-Extensions` to negotiate extensions such as frame compression.

### 3.2. 101 Response from the Server

If the handshake is accepted, the backend returns:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

`101 Switching Protocols` confirms the HTTP/1.1 handshake succeeded. Afterward, both sides exchange WebSocket frames over the upgraded connection.

### 3.3. Sec-WebSocket-Accept Confirms the Handshake

The server computes `Sec-WebSocket-Accept` from the client's `Sec-WebSocket-Key`, concatenates it with the GUID per RFC 6455, computes SHA-1, and Base64-encodes the result:

```text
Sec-WebSocket-Accept =
  Base64(SHA1(Sec-WebSocket-Key + WebSocket-GUID))
```

This value confirms that the server processed the handshake according to the protocol. It is **not a password, a user authentication signature, or proof of TLS encryption**. Server authentication relies on TLS/WSS and certificates; user authentication is a separate layer.

### 3.4. If the Backend Does Not Upgrade

If the backend returns `200 OK`, `400 Bad Request`, `401 Unauthorized`, or another status instead of `101`, the connection has not become a WebSocket tunnel. Check the route, version support, Upgrade/Connection headers reaching the backend, Origin, cookies/tokens, and intermediate proxies. You cannot look only at an HTTP 200 on a web page and conclude that WebSocket works.

## 4. Why Must Nginx Forward Upgrade and Connection?

`Upgrade` and `Connection` are HTTP/1.1 hop-by-hop headers. Standard HTTP proxies do not automatically forward them like end-to-end headers. Nginx must be explicitly configured to send the required values to the upstream.

Declare `map` in the `http` context:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

When the client sends Upgrade, the `$connection_upgrade` variable becomes `upgrade`. When there is no Upgrade, the variable is empty and Connection is set to `close`. This avoids unconditionally setting `Connection: upgrade` for every request.

### 4.1. Nginx WebSocket Reverse Proxy Configuration

Example of the sections needed in an existing HTTP configuration:

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /ws/ {
            # No URI suffix: preserve request URI per proxy configuration.
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
```

If the configuration already has `http { ... }`, only add `map` and `upstream` inside the HTTP context, and `server` in the appropriate context. Do not nest a new `http` block inside an existing `http` block.

Key points to note:

1. `proxy_http_version 1.1` is explicitly set so the configuration behaves consistently across Nginx versions.
2. `Upgrade` and `Connection` are forwarded as required by the handshake.
3. `proxy_read_timeout` limits the idle interval when reading from upstream; it is not the maximum lifetime of the session.
4. `proxy_send_timeout` limits the interval between writes to upstream; it is not the maximum duration of the WebSocket.
5. `Host` and `X-Forwarded-*` pass the original hostname/scheme information according to the application contract.
6. The example uses plain HTTP to a loopback backend on port 9000. If the upstream uses TLS, configure `proxy_pass https://...`, SNI, and certificate verification.

### 4.2. Why Not Set Connection upgrade for Every Request?

The following short configuration can make the handshake work:

```nginx
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
```

However, every request in the location sends `Connection: upgrade`, even requests without Upgrade. Using `map` to choose the value per request is a cleaner approach.

### 4.3. The proxy_pass URI

If the backend expects the path `/ws/chat`, the configuration:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
}
```

normally preserves the original URI when there is no rewrite. If written as `proxy_pass http://websocket_backend/;`, Nginx replaces the matched `/ws/` prefix with `/`; the backend may receive `/chat` instead of `/ws/chat`. Align the route between Nginx and the application.

## 5. After 101: Frames and Bidirectional Connection

### 5.1. Nginx Forwards the Stream, Not Application Logic

After the 101 response, Nginx forwards data bidirectionally between the client and the upstream. It does not need to understand JSON contents, chat events, or business messages to operate the tunnel.

```mermaid
flowchart LR
    C["Browser / Client"] <-->|"TCP/TLS + WebSocket frames"| N["Nginx tunnel"]
    N <-->|"TCP + WebSocket frames"| A["WebSocket application"]
```

Nginx does not automatically validate the meaning of each message, synchronize application sessions, or check whether a message is authorized to perform a business operation. Those responsibilities belong to the backend/application layer.

### 5.2. Frames, Masking, and Control Frames

WebSocket transmits data in frames. The main fields include FIN (end of message), Opcode (text/binary/continuation/close/ping/pong), payload length, mask bit, masking key, and payload.

Per RFC 6455, frames **sent from client to server must be masked**; frames sent from server to client are unmasked under normal rules. Masking is not encryption and does not replace TLS.

Ping/Pong helps check connection health; a Close frame signals session termination. A single message can be split across multiple frames, so not every frame is a complete business message.

### 5.3. Subprotocols and Extensions

The client may propose:

```http
Sec-WebSocket-Protocol: chat.v2, notifications.v1
```

The backend selects an appropriate protocol and returns `Sec-WebSocket-Protocol` in the 101 response. Extensions such as `permessage-deflate` can compress payloads, reducing bandwidth while increasing CPU usage and potentially introducing side-channel risks if secrets and attacker-controlled data are compressed together. Enable them only when needed and after a security review.

## 6. WSS: WebSocket over TLS

| Scheme | Meaning | Transport Protection |
| --- | --- | --- |
| `ws://` | WebSocket without TLS | No transport-layer encryption |
| `wss://` | WebSocket over TLS | Encrypted and server-authenticated via certificate |

A browser loading an HTTPS page generally should not open `ws://` because mixed content may be blocked. Use `wss://` for public applications over HTTPS.

### 6.1. TLS Termination at Nginx, HTTP to Backend

```text
Browser -- WSS/TLS --> Nginx -- internal WS/HTTP --> Backend
```

Illustrative configuration:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_backend {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_read_timeout 75s;
    }
}
```

Clients connect to `wss://app.example.com/ws/`. The leg from Nginx to the backend is plain HTTP; use this only when the internal network path is protected and security policy permits it.

### 6.2. TLS on Both Hops

```text
Browser -- WSS/TLS --> Nginx -- WSS/TLS --> Backend
```

```nginx
location /ws/ {
    proxy_pass https://secure_websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host ws.internal.example.com;

    proxy_ssl_server_name on;
    proxy_ssl_name ws.internal.example.com;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;

    proxy_read_timeout 75s;
}
```

The backend needs a matching certificate, proper CA trust, matching SNI, and compatible TLS. Do not disable `proxy_ssl_verify` in production just to bypass certificate errors. Client-side TLS and upstream-side TLS are two separate connections.

## 7. Load Balancing WebSocket Connections

### 7.1. Balancing by Connection, Not by Message

A WebSocket session is established to one backend at handshake time. After 101, all frames in the session are forwarded to **the same backend** until the connection closes. Nginx does not distribute individual messages to different backends.

```text
Handshake A -> backend-1
Frame 1    -> backend-1
Frame 2    -> backend-1
Frame 3    -> backend-1
Close      -> backend-1

Handshake B -> backend-2
Frame 1    -> backend-2
```

### 7.2. least_conn Fits Long-Lived Sessions

```nginx
upstream websocket_backend {
    least_conn;
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    server 10.0.0.13:9000;
}
```

`least_conn` selects the peer currently holding fewer active connections. It does not measure CPU, memory, queue length, or business workload. Default round robin can distribute handshake counts relatively evenly, but does not guarantee equal numbers of open sessions if connection lifetimes vary.

### 7.3. Sticky Sessions and Application State

If session state lives in backend RAM, a reconnect may land on another peer and lose state. You can store session/state in Redis or a shared system; use a token/session ID so the new backend can restore state; use affinity when explicitly required; use pub/sub so instances receive shared events; and design clients to reconnect and resubscribe.

`ip_hash` or hashing by client address can keep some clients on the same peer, but many users behind NAT may concentrate on a single backend. Sticky routing does not replace a durable state store.

### 7.4. A Failed Backend Cannot Migrate an Open Session

`proxy_next_upstream` may allow trying another peer in certain situations **before the handshake completes**, depending on error and retry conditions. Once 101 has been sent and the tunnel is active, Nginx cannot migrate a running session to another backend.

When a backend disconnects, the current session is dropped; clients must reconnect with backoff/jitter; the new handshake is balanced to an available peer; and the application restores subscriptions/state if needed.

## 8. Timeouts, Heartbeats, and Long-Lived Connections

Nginx typically defaults `proxy_read_timeout` to 60 seconds. This directive limits the time interval between two consecutive reads from the upstream. If the backend sends no data within that window, Nginx may close the connection. It is **not the maximum lifetime of the session**.

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
}
```

`1h` is an example; do not raise timeouts to extremely long durations if the application lacks heartbeats, session limits, or a dead-connection cleanup policy.

If the backend sends a WebSocket Ping every 30 seconds and Nginx has `proxy_read_timeout 75s`, the ping frames from upstream keep data flowing across the connection and reset the read timeout. The heartbeat should be shorter than the timeout of **every intermediate layer**, not just Nginx. If a load balancer has a 60-second idle timeout, setting Nginx to 1 hour will not stop the load balancer from closing the session after 60 seconds.

| Mechanism | What Does It Check? |
| --- | --- |
| WebSocket Ping/Pong | Whether the peer still responds at the WebSocket layer |
| TCP keepalive | Whether an idle TCP socket still responds at the network layer |
| Application heartbeat | Whether the application is still processing logic |
| `proxy_read_timeout` | Whether the upstream sent data within the allowed interval |
| CDN/LB timeout | Whether the connection across intermediate layers has been idle too long |

TCP keepalive does not prove the backend is healthy in business logic terms. WebSocket Ping/Pong likewise does not prove that the server-side database or dependencies are working properly.

When removing a peer from upstream, already-open WebSockets can still persist on old workers/connections. Marking a peer `down` and reloading Nginx only stops selecting the peer for new handshakes under the active configuration; it does not migrate old sessions. The application must stop accepting new handshakes, notify sessions of impending closure if supported, let clients reconnect and restore state, and wait for active sessions to drain or reach the maintenance deadline.

## 9. Resources and Scalability

One proxied WebSocket connection typically requires two sockets/file descriptors in Nginx:

```text
Client socket <----> Nginx worker <----> Upstream socket
                       |    |
                       |    +-- one FD for upstream
                       +------- one FD for client
```

This is a baseline estimate for capacity planning; there are also management connections, DNS, logs, normal HTTP traffic, and other resources.

```nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}
```

`worker_connections` limits the number of concurrent connections **each worker** can open, including both client and upstream connections. The actual capacity is also constrained by OS/service manager file descriptor limits, RAM, CPU, and the network stack.

You cannot say "8 workers × 8192 means exactly 65,536 WebSocket clients." One proxied tunnel typically requires two connections in the worker; you must subtract other connections and account for load distribution.

You can use `limit_conn` to limit active connections:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=ws_per_ip:10m;

    server {
        listen 8080;
        location /ws/ {
            limit_conn ws_per_ip 20;
        }
    }
}
```

WebSocket holds the request open, so it can be counted as an active connection in the zone. Limiting by IP can affect multiple users sharing the same NAT. `limit_req` can limit the rate of new handshakes; this is a request rate limit, distinct from concurrent session count.

## 10. WebSocket Security

### 10.1. Origin Validation

Browsers send the `Origin` header during the WebSocket handshake. The backend should validate the origin against an allowlist if the application only accepts specific websites.

```nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.com" 1;
    "https://admin.example.com" 1;
}
```

Inside the location:

```nginx
location /ws/ {
    if ($ws_origin_allowed = 0) {
        return 403;
    }

    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
```

This `if ... return` pattern rejects disallowed origins. Decide whether to allow clients that do not send `Origin`, such as native clients. The backend should still check the origin according to the application contract.

**Origin is not user authentication.** Non-browser clients can forge the Origin header. You must authenticate sessions/tokens and enforce authorization on every action/message.

### 10.2. Authentication and Authorization

Ways to authenticate WebSocket connections include: an authenticated session cookie over HTTPS/WSS; a token in a subprotocol or explicitly designed authentication mechanism; a handshake endpoint validating the session before 101; and the backend binding the connection to a user identity and authorizing each message.

The browser WebSocket API does not let applications arbitrarily attach every HTTP header like a regular HTTP client. By default, you cannot send an arbitrary `Authorization` header from the JavaScript WebSocket constructor. If using a token in the query string, the token may appear in access logs, history, or telemetry; restrict logging and enforce TTL/rotation. Cookies need appropriate `Secure`, `HttpOnly`, and `SameSite` policies as well as Cross-Site WebSocket Hijacking protection.

The Nginx proxy tunnel does not inspect message schemas on its own. The backend must limit message/buffer sizes, message rates, and connections per user; validate formats and permissions; handle malformed payloads; close abnormal sessions; and avoid logging tokens or sensitive payloads.

## 11. HTTP/2, Extended CONNECT, and Configuration Scope

Classic WebSocket per RFC 6455 uses HTTP/1.1 `Upgrade` and a 101 response. WebSocket over HTTP/2 uses **Extended CONNECT** per RFC 8441, with different pseudo-headers and flow; it is not simply sending `Connection: Upgrade` over an HTTP/2 stream.

The configuration in this lesson uses:

```nginx
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
```

This is the **HTTP/1.1 Upgrade** path to upstream. Enabling HTTP/2 on the client listener does not prove Nginx will proxy WebSocket via Extended CONNECT. Support depends on Nginx, modules, versions, clients, and backends; verify documentation and test end-to-end.

## 12. Logging and Monitoring WebSocket Connections

A WebSocket request can stay open for hours. Nginx typically writes the access log entry when the request finishes, so the handshake log line may **appear only after the session closes**.

```nginx
log_format websocket_access
    '$time_iso8601 "$request" '
    'status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'bytes_sent=$bytes_sent '
    'request_length=$request_length '
    'connection=$connection '
    'connection_requests=$connection_requests';

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/websocket-access.log websocket_access;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 75s;
    }
}
```

| Variable | Meaning |
| --- | --- |
| `$status` | Handshake status; a successful HTTP/1.1 WebSocket is typically 101 |
| `$upstream_addr` | Backend that received the handshake |
| `$upstream_status` | Upstream status, typically 101 on success |
| `$request_time` | Processing time until completion; may be close to session duration |
| `$bytes_sent` | Bytes Nginx sent to the client as recorded |
| `$request_length` | Length of the request sent by the client, mainly reflecting the initial HTTP handshake |
| `$connection` | Worker connection sequence number |
| `$connection_requests` | Number of requests processed on the connection |

Do not treat `$request_length` as the total WebSocket bytes sent by the client during the entire session. To obtain message counts, message types, user identities, and processing latency, instrument metrics/logs in the backend.

Monitor 101/400/401/403/404/426/5xx handshake rates, open sessions per peer, new connections per second, session duration, abnormal closes, Ping/Pong timeouts, reconnect rates, message rate/size, queue lag, CPU/memory/file descriptors, and network throughput. Do not log cookies, tokens, authorization headers, or full payloads without a controlled need.

## 13. Troubleshooting WebSocket Through Nginx

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Browser reports handshake failed | Backend did not return 101, wrong path, auth/origin rejected | DevTools Network, status, and response headers |
| Nginx returns 200 instead of 101 | Backend handled plain HTTP or Upgrade was not forwarded | Check Upgrade, Connection, and backend route |
| Nginx returns 400/426 | Missing headers, unsupported version, or invalid handshake | Handshake request and server logs |
| Nginx returns 502 | Backend unreachable or closed before handshake | Error log, upstream address, port/process |
| Nginx returns 504 | Timeout waiting for upstream handshake response | Connect/read timeouts and backend |
| Connection closes after ~60 seconds idle | Default `proxy_read_timeout` or LB/CDN timeout | Server heartbeat and per-hop timeouts |
| WSS fails while lab WS works | Certificate, SNI, TLS termination, or mixed content | TLS handshake, SAN, browser console |
| Only some clients fail to connect | Origin, cookie, client proxy, IPv4/IPv6, TLS | Compare requests/headers and network paths |
| Active sessions drop during deploy | Backend restart or worker shutdown | Drain, session metrics, reconnect policy |
| Reconnects cause traffic spikes | Clients reconnecting without backoff/jitter | Client backoff and handshake rate limit |
| Connections unevenly distributed across backends | Long sessions, round robin on handshake, affinity/NAT | `least_conn`, connection metrics, sticky policy |
| Unknown Origin can still handshake | Missing allowlist/validation | Check backend and Origin policy |
| No access log while socket stays open | Access log waits for request completion | Check current connections and backend metrics |

Investigation workflow: inspect URL/Origin at the client; virtual host/TLS/route at Nginx; DNS/IP/port/headers/timeouts to upstream; endpoint/auth/subprotocol at the backend; frames, Ping/Pong, and close; then CDN/LB/WAF and capacity. Test the backend directly first, then through Nginx with the same URL/Origin/credentials.

## 14. Lab: WebSocket Echo Server Behind Nginx

The lab uses a Python WebSocket backend and an isolated Nginx instance on loopback. Run only in a lab environment using dedicated ports, without modifying production configuration. Package versions are pinned so API examples stay consistent.

### 14.1. Install Packages and Create the Echo Server

```bash
python3 -m venv /tmp/ws-venv
/tmp/ws-venv/bin/python -m pip install "websockets==12.0"
```

Create `/tmp/ws_echo.py`:

```python
import asyncio
from websockets.server import serve

async def echo(websocket, path):
    print(f"connected path={path}")
    try:
        async for message in websocket:
            print(f"received: {message!r}")
            await websocket.send(f"echo: {message}")
    except Exception as exc:
        print(f"connection ended: {exc!r}")

async def main():
    async with serve(
        echo,
        "127.0.0.1",
        19000,
        ping_interval=20,
        ping_timeout=20,
    ):
        print("WebSocket backend listening on 127.0.0.1:19000")
        await asyncio.Future()

asyncio.run(main())
```

Run the backend:

```bash
/tmp/ws-venv/bin/python /tmp/ws_echo.py
```

The server listens on loopback port 19000, echoes messages, and sends periodic Pings. This is an educational server with no authentication, authorization, or production Origin controls.

### 14.2. Isolated Nginx Configuration for the Lab

Create `/tmp/nginx-websocket-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-websocket-lab.pid;
error_log /tmp/nginx-websocket-lab-error.log info;

events {
    worker_connections 512;
}

http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    log_format websocket_lab
        '$time_iso8601 "$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    access_log /tmp/nginx-websocket-lab-access.log websocket_lab;

    upstream ws_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location /ws/ {
            proxy_pass http://ws_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
```

This is a standalone `main`-level configuration for the lab. If your existing Nginx already has `events`/`http`, do not paste those two blocks directly into the existing configuration. Ports 18080/19000 and the PID/log files must not already be in use by another instance.

Test and start this specific instance:

```bash
sudo nginx -t -c /tmp/nginx-websocket-lab.conf
sudo nginx -c /tmp/nginx-websocket-lab.conf
```

### 14.3. Create a Client to Send and Receive Messages

Create `/tmp/ws_client.py`:

```python
from websockets.sync.client import connect

url = "ws://127.0.0.1:18080/ws/"

with connect(url, open_timeout=5) as websocket:
    websocket.send("xin chao tu client")
    print(websocket.recv())

    websocket.send("message thu hai")
    print(websocket.recv())
```

Run:

```bash
/tmp/ws-venv/bin/python /tmp/ws_client.py
```

Expected output:

```text
echo: xin chao tu client
echo: message thu hai
```

This proves that the handshake and bidirectional data transfer through Nginx work in the lab.

### 14.4. Check Logs and Timeouts

After the client closes the session, read:

```bash
tail -n 30 /tmp/nginx-websocket-lab-access.log
tail -n 30 /tmp/nginx-websocket-lab-error.log
```

Expect the access log to show `status=101` and upstream `127.0.0.1:19000`. The log line may be written **only after the client closes the connection**.

Try lowering `proxy_read_timeout` to 5 seconds and disabling backend pings or configuring a longer ping interval. Observe the connection closing when the upstream sends no data within the timeout. Restore a heartbeat shorter than the timeout and test again.

### 14.5. Stop the Lab Instance

```bash
sudo nginx -s quit -c /tmp/nginx-websocket-lab.conf
```

Stop the Python server with Ctrl+C in the backend terminal. Do not use `systemctl restart nginx` to clean up a lab instance with its own PID file.

## 15. Practice Exercises

### Exercise A — Reading the Handshake

The client sends Upgrade and Sec-WebSocket-Version 13, but the backend returns `HTTP/1.1 200 OK` instead of `101`.

**Question:** Has the connection become a WebSocket? What needs to be checked?

**Answer:** No. Check the backend route, Upgrade/Connection headers reaching upstream, authentication, version, Origin, and backend response. A 200 may be a normal HTTP page rather than a tunnel.

### Exercise B — Fixing a Configuration Missing Headers

Configuration:

```nginx
location /ws/ {
    proxy_pass http://ws_backend;
    proxy_http_version 1.1;
}
```

Add:

```nginx
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
```

And declare `map` in the `http` context:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

### Exercise C — Connection Automatically Closes After 60 Seconds

WebSocket works normally, but idle sessions are closed after about 60 seconds. The backend sends no messages or pings.

**Answer:** The default `proxy_read_timeout` or an LB/CDN timeout may be 60 seconds. Increase the timeout as required and design periodic server Pings/heartbeats shorter than the shortest idle timeout along the entire path. Do not increase only Nginx if an upstream/downstream layer still closes the connection.

### Exercise D — Backend Restarts Mid-Session

A backend holding 5,000 WebSockets is restarted. Nginx has two other healthy backends.

**Answer:** Nginx does not migrate the 5,000 open sessions to the second backend. The tunnels were bound to the original peer; clients must reconnect and the new backend must restore state/subscriptions if the application supports it.

### Exercise E — Choosing a Load-Balancing Algorithm

Two backends receive roughly the same number of handshakes, but sessions on backend A average 10 minutes while backend B averages 20 seconds.

**Answer:** Round robin balances selections at handshake time, not session lifetimes; A can accumulate more connections. Evaluate `least_conn` and measure actual session counts and load.

### Exercise F — Origin Security

A backend authenticates only via session cookies and does not validate Origin. Another website can cause a logged-in user's browser to open a WebSocket to the endpoint.

**Answer:** There is a Cross-Site WebSocket Hijacking risk if the browser automatically sends matching cookies. Enforce an Origin allowlist, cookie policy, server-side authentication, and authorization. Origin does not replace authentication because non-browser clients can spoof the header.

### Exercise G — Preliminary Capacity Calculation

An Nginx instance has 4 workers with `worker_connections 4096` per worker. One proxied WebSocket requires two sockets at Nginx.

**Answer:** You cannot claim it serves exactly 8,192 sessions. `4 × 4096` is the nominal connection limit before subtracting other connections; one tunnel usually requires two connections, plus there are FD limits, worker distribution, HTTP traffic, other upstreams, memory, and OS limits. This is only an initial estimate; you must load test and measure.

## 16. Nginx WebSocket Deployment Checklist

- [ ] Backend has the WebSocket endpoint on the right path and supports the required version.
- [ ] Client handshake sends valid `Upgrade: websocket`, `Connection: Upgrade`, and `Sec-WebSocket-Version`.
- [ ] Backend returns `101 Switching Protocols` with valid handshake headers.
- [ ] Nginx sets `proxy_http_version 1.1` for the HTTP/1.1 Upgrade path.
- [ ] `proxy_set_header Upgrade` and `Connection` controlled by `map` are configured.
- [ ] `proxy_pass` preserves/transforms the URI to match the backend route.
- [ ] Host and `X-Forwarded-*` are passed per the application contract.
- [ ] Use `wss://` for public applications; certificate, SNI, and TLS are valid.
- [ ] If TLS to upstream is used, verify CA, SAN, SNI, and certificates.
- [ ] `proxy_read_timeout` matches heartbeat and idle timeouts across all layers.
- [ ] Backend/client handle Ping/Pong, Close, and reconnect with backoff/jitter.
- [ ] Load-balancing algorithm suits long-lived sessions; measure active connections per peer.
- [ ] Application restores session/state after reconnect without relying on the old tunnel.
- [ ] Accounted for worker connections, two sockets per tunnel, FDs, memory, and network capacity.
- [ ] Reasonable handshake/session limits exist and do not choke post-incident reconnects.
- [ ] Origin is validated against an allowlist; authentication and authorization are enforced by the application.
- [ ] Message size/rate/schema are enforced at the backend.
- [ ] Logs capture status 101, upstream, duration, and errors without exposing tokens/payloads.
- [ ] Tested handshake, bidirectional messaging, idle timeout, backend restart, and CDN/LB behavior.
- [ ] Run `nginx -t` before reload and observe logs/metrics after deployment.

---

### Key Takeaway

**WebSocket begins with an HTTP/1.1 Upgrade handshake and only becomes a WebSocket connection after a valid `101 Switching Protocols` response.** An Nginx reverse proxy must explicitly forward `Upgrade` and `Connection`; use `map` to properly handle requests with and without Upgrade. After the handshake, Nginx forwards frames bidirectionally over a tunnel bound to one backend.

Because WebSockets often keep connections open for a long time, coordinate `proxy_read_timeout`, Ping/Pong heartbeats, and CDN/LB timeouts. Load balancing happens at handshake time, not per message; Nginx cannot automatically migrate an open tunnel to another backend. Client reconnect, state recovery, authentication, Origin validation, connection limits, and resource monitoring are essential design elements for running a real-time service reliably.
