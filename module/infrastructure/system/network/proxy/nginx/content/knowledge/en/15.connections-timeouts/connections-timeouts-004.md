# Distinguishing connection setup, read timeout, and write timeout

## 1. Why distinguish the different timeout types?

In the **Connections and timeouts** chapter of the **NETWORK_PROXY_NGINX** module, Nginx is used as a web server and reverse proxy in front of one or more backends. Operators configure virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, traffic limiting, logging, and troubleshooting. Applications behind the proxy may respond very quickly, serve large multi-minute file downloads, accept slow uploads, or hold streaming connections open for extended periods. A timeout value suited for short APIs can break those long-running data flows.

Consider an HTTP proxy request traversing these stages:

```text
Client
  |
  | 1. TCP/TLS setup to Nginx
  v
Nginx
  |
  | 2. Read request headers/body from client
  |
  | 3. Establish connection to upstream
  v
Backend
  |
  | 4. Nginx sends request to upstream
  |
  | 5. Nginx reads response from upstream
  v
Nginx
  |
  | 6. Nginx sends response to client
  v
Client
```

Each stage can stall for a different reason:

- TCP connection to the backend fails to complete: relates to `proxy_connect_timeout`.
- Nginx sends the request body to the backend, but the backend reads too slowly: relates to `proxy_send_timeout`.
- The backend fails to send a response or stops sending data for too long: relates to `proxy_read_timeout`.
- The client reads the response too slowly: relates to `send_timeout`.
- The client sends request headers/body too slowly: relates to `client_header_timeout` and `client_body_timeout`.

These directives are **not a single total timer** for the entire request. Many directives measure the wait interval between two consecutive I/O operations; therefore, a response can last many minutes as long as data continues transferring within the allowed interval.

### Learning objectives

After this lesson, you will be able to:

1. Diagram and explain the connect, send, and read stages between client, Nginx, and upstream.
2. Distinguish `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, and `send_timeout`.
3. Distinguish proxy timeouts from client header/body receive timeouts and keepalive idle times.
4. Understand whether a timeout measures **inactivity gaps** or **total duration**, and pick appropriate values accordingly.
5. Configure tailored timeouts for APIs, uploads, downloads, SSE, WebSocket, and gRPC.
6. Coordinate timeouts with buffering, retries, size limits, keepalive connections, and timeouts at CDN/load balancer/backend layers.
7. Use logs and tools such as `curl` to pinpoint the exact stage causing slowness.

> **Scope:** Main examples use HTTP reverse proxying with `proxy_pass`. gRPC has its own timeout directives in the `grpc_pass` module. Default values reflect common Nginx builds; check documentation and the running version before applying.

## 2. Where do timeouts sit in the request lifecycle?

### 2.1. Separating client and upstream connections

A request through Nginx usually involves **two independent network connections**:

1. **Client → Nginx** connection: the client establishes TCP (and TLS if HTTPS), sends the request, and then receives the response.
2. **Nginx → upstream** connection: Nginx picks a backend, establishes a separate connection, sends the request, and reads the response.

Nginx can keep the client connection open longer or shorter than the upstream connection. It can also reuse an upstream connection for another request if keepalive is properly configured.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant U as Upstream

    C->>N: TCP/TLS and HTTP request
    Note over C,N: client_header_timeout / client_body_timeout
    N->>U: Establish connection
    Note over N,U: proxy_connect_timeout
    N->>U: Send request/header/body
    Note over N,U: proxy_send_timeout
    U-->>N: Send response/header/body
    Note over N,U: proxy_read_timeout
    N-->>C: Send response
    Note over N,C: send_timeout
```

Do not see a "request timeout" message and raise every timeout at once. First identify **which hop is waiting on whom**.

### 2.2. Four core proxy timeouts

| Directive | Hop measured | Meaning |
| --- | --- | --- |
| `proxy_connect_timeout` | Nginx → upstream | Maximum time to establish a connection to the proxied server |
| `proxy_send_timeout` | Nginx → upstream | Time between two successive write operations when transmitting a request to upstream |
| `proxy_read_timeout` | Upstream → Nginx | Time between two successive read operations when receiving a response from upstream |
| `send_timeout` | Nginx → client | Time between two successive write operations when transmitting a response to the client |

The three `proxy_*_timeout` directives apply to activity between Nginx and the backend; `send_timeout` applies to Nginx sending data back to the client.

### 2.3. Client-side request send timeouts

Nginx also has directives covering data **sent by the client**:

| Directive | What it measures | Example scenario |
| --- | --- | --- |
| `client_header_timeout` | Time to wait for receiving complete request headers | Client sends headers too slowly |
| `client_body_timeout` | Wait interval between two successive reads of the request body | Client uploads then stops sending data |
| `client_max_body_size` | Request body size limit, **not a timeout** | Rejects uploads exceeding capacity |
| `keepalive_timeout` | Duration an idle client connection stays open for the next request | Browser reuses a TCP connection |

Distinguish size from time: increasing `client_max_body_size` does not allow slower uploads, and increasing `client_body_timeout` does not allow uploads exceeding the size limit.

## 3. proxy_connect_timeout: connection setup time to upstream

### 3.1. What does it measure?

`proxy_connect_timeout` limits how long Nginx waits to establish a connection to an upstream server when opening a new connection. Example:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_connect_timeout 3s;
}
```

If the backend cannot be reached or the TCP handshake does not complete within the allowed time, Nginx can abort that attempt and handle it per upstream/retry policies.

Common causes:

- Backend is down or not listening on the port.
- Firewall or network policy silently drops packets.
- Route, NAT, security group, or DNS leads to an unreachable IP.
- Backend is overloaded and cannot accept new connections fast enough.
- TLS connection to upstream fails to complete or has handshake/certificate errors (read the exact error log to distinguish timeout errors from TLS verification failures).

### 3.2. Connection refused vs. connection timeout

These two scenarios are not identical:

| Scenario | What happens | Typical observed outcome |
| --- | --- | --- |
| **Connection refused** | IP is reachable, but port has no listener or an intermediary actively rejects | Error returns quickly without waiting out the timeout |
| **Connection timeout** | Packets are dropped, route does not respond, or handshake never completes | Nginx waits until the time limit before concluding timeout |
| **Network unreachable** | OS has no matching route | Can fail almost immediately |
| **DNS resolution failure** | Backend hostname fails to resolve per active mechanism | DNS resolution error, not purely a TCP connect timeout |

If you shut down the backend in a lab and see an immediate error, that proves the connection was refused; it **does not prove** `proxy_connect_timeout` expired. To truly test a timeout, you need an isolated environment capable of simulating packet drops or an unresponsive network path.

### 3.3. Choosing a connect timeout value

Internal APIs on the same network usually need short connection setup times. If set too long, each dead backend can stall requests for a long time before retrying or returning an error. If set too short, a brief network hiccup can be treated as a failure.

Example for an internal API on a stable network:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_connect_timeout 2s;
}
```

The value `2s` is only an example illustrating the decision; measure actual connection time distributions and account for DNS, TLS, network path, retry count, and SLA. Do not pick timeouts simply by raising numbers until errors disappear.

### 3.4. Connect timeout is not backend processing time

A backend may accept a connection in 5 ms yet take 30 seconds to build a report. In that case, `proxy_connect_timeout` is not the directive to raise; examine **response wait time** (`proxy_read_timeout`) or design an asynchronous/streaming workflow instead.

## 4. proxy_send_timeout: sending the request from Nginx to upstream

### 4.1. Data direction is Nginx → backend

`proxy_send_timeout` limits the interval between **two successive write operations** when Nginx transmits a request to the upstream. It can relate to:

- Request headers and body forwarded by Nginx.
- Large client uploads passing through Nginx to the backend.
- Backend reading the request body too slowly, causing Nginx's write socket to block.
- Network path issues between Nginx → upstream.

Example:

```nginx
location /upload/ {
    proxy_pass http://upload_backend;

    proxy_send_timeout 120s;
}
```

This is not "the entire upload file must finish sending within 120 seconds." As long as each write makes progress before the gap exceeds 120 seconds, an upload can take longer overall.

### 4.2. How does request body buffering affect it?

By default, Nginx typically **reads and buffers the request body** before sending it to upstream. With `proxy_request_buffering on;`, the client uploads the body into Nginx first, and Nginx then sends the body to the backend. With `proxy_request_buffering off;`, Nginx streams the body to upstream as it arrives from the client.

```nginx
location /upload/ {
    proxy_pass http://upload_backend;

    client_body_timeout 60s;
    proxy_send_timeout 120s;

    # Stream body to upstream as received; suitable when
    # the backend supports streaming uploads and has been tested.
    proxy_request_buffering off;
}
```

Both approaches have trade-offs:

| Setting | Characteristic | Considerations |
| --- | --- | --- |
| `proxy_request_buffering on` | Nginx reads client body first before sending upstream | Uses buffers/temp files; backend may only begin receiving after client finishes sending |
| `proxy_request_buffering off` | Body is streamed to upstream while client is uploading | Backend holds connections longer; retrying after body bytes are sent is usually unsafe/infeasible |

Once body data has started being sent to upstream, Nginx cannot arbitrarily replay the full request to another backend as if no bytes were sent. Especially for POSTs creating orders or writing state, implement idempotency keys and duplicate-processing guards in the application.

### 4.3. Distinguishing slow client uploads from slow upstream reads

- If the **client** stops sending bytes, check `client_body_timeout`.
- If Nginx already has data but the **backend** does not read/consume it fast enough, check `proxy_send_timeout`.
- If the backend finished receiving the request but takes a long time processing before the first response byte, check `proxy_read_timeout`.

A slow upload can encounter multiple sequential timeouts. Do not raise `proxy_send_timeout` if logs show Nginx is waiting for the next byte from the client.

## 5. proxy_read_timeout: waiting to read the response from upstream

### 5.1. This is the interval between two reads

`proxy_read_timeout` defines the maximum time between **two successive read operations** from upstream. If upstream transmits nothing during this period, Nginx considers the connection timed out.

Example:

```nginx
location /reports/ {
    proxy_pass http://report_backend;
    proxy_read_timeout 90s;
}
```

A common default is `60s`. However, `90s` does not mean the whole response must complete in 90 seconds.

For instance, a response lasting 5 minutes where the backend sends more data every 10 seconds has a gap of only 10 seconds between reads. It can finish even though total duration exceeds 90 seconds.

Conversely, a backend taking 95 seconds to send its first byte can exceed `proxy_read_timeout 90s` even if the final response size is only 1 KiB.

### 5.2. Waiting for first byte vs. silence between chunks

Distinguish:

```text
Case A: backend slow to start
  Request --------------------- 95s with no data ----> first byte
                                      ^ proxy_read_timeout 90s may expire

Case B: streaming backend
  Request --> chunk --> 10s --> chunk --> 10s --> chunk --> ...
               <10s           <10s

  Total time 5 minutes, yet no silent gap exceeds 90s.
```

`proxy_read_timeout` acts as an **upstream read idle timeout**, not a total business deadline. If you need a total time limit, implement deadlines at the application/client/API gateway or use dedicated job management.

### 5.3. Read timeouts often produce 504

If Nginx waits on upstream and receives no data within the timeout, the client typically receives `504 Gateway Timeout` when Nginx has not yet started sending an unchangeable response. The error log may show messages similar to:

```text
upstream timed out (110: Connection timed out) while reading response header from upstream
```

or:

```text
upstream timed out ... while reading upstream
```

Exact wording varies by situation and version. Distinguish waiting for **response headers** from waiting for body/chunks. Once Nginx has sent part of a response to the client, it cannot go back to replace the status line with 504 or retry another backend to rewrite already sent body bytes.

### 5.4. Long-running APIs do not necessarily need huge timeouts

If a synchronous API takes 10 minutes to process, raising `proxy_read_timeout` to 15 minutes ties up connections and workers/resources for a long time. Consider switching the workflow to:

1. Client submits a job creation request.
2. Backend returns `202 Accepted` with a job ID.
3. Client polls status or receives events via SSE/WebSocket.
4. Once complete, client downloads the result from a dedicated endpoint.

If the business truly requires a long synchronous response, measure p95/p99 processing time, set a sensible timeout budget, and ensure client, CDN, load balancer, Nginx, and backend agree.

## 6. send_timeout: sending the response from Nginx to client

`send_timeout` applies to the **Nginx → client** direction. It sets the timeout between two successive write operations to the client; if the client does not accept data for too long and sending stalls, Nginx closes the connection.

```nginx
location /downloads/ {
    root /srv/www;
    send_timeout 60s;
}
```

This is not a total time limit on how long a client can take to download a file. A 10 GiB download can take over an hour as long as the client keeps receiving data without a stall exceeding the threshold.

### 6.1. Slow-reading clients

Examples:

- Client connects over a weak cellular network.
- Client pauses reading the socket or the device goes to sleep.
- A downstream proxy in front of the client stops consuming the response.
- Nginx buffers fill up and eventually cannot write more because the send socket is full.

`send_timeout` prevents Nginx from holding stalled connections indefinitely. Setting it too short disconnects slow-network users; setting it too long lets hung connections retain resources for a long time.

### 6.2. Do not confuse with proxy_read_timeout

| Symptom | Directive to check first |
| --- | --- |
| Backend stops sending new bytes to Nginx | `proxy_read_timeout` |
| Nginx has the response, but client fails to receive/read it | `send_timeout` |
| Client uploads body then stops sending | `client_body_timeout` |
| Nginx sends upload to backend, but writing stalls | `proxy_send_timeout` |

An API can have a very large `proxy_read_timeout` and still be disconnected by `send_timeout` if the client is too slow reading the response.

## 7. Client request timeouts: headers and body

### 7.1. client_header_timeout

`client_header_timeout` limits the time allowed to receive the **entire request header** from the client. If the client sends header pieces very slowly, Nginx can close the connection when time runs out.

```nginx
server {
    listen 8080;
    server_name api.example.test;

    client_header_timeout 15s;
}
```

This directive helps reduce the risk of clients holding connections open by trickling headers. It does not limit backend processing time or response send time.

### 7.2. client_body_timeout

`client_body_timeout` limits the wait interval between **two successive reads** of the request body from the client:

```nginx
location /upload/ {
    client_body_timeout 60s;
    client_max_body_size 2g;
}
```

Here:

- `client_body_timeout 60s` handles clients that stop sending bytes for too long between reads.
- `client_max_body_size 2g` limits maximum body size (if exceeded, Nginx typically returns `413 Request Entity Too Large`).

Setting `client_body_timeout` too low can cut off uploads over slow links even when the client is still making progress. Setting it too high can hold resources long for inactive clients.

### 7.3. An upload can face three types of waits

```text
Client --sends body slowly--> Nginx --sends body slowly--> Backend
          |                           |
          |                           +-- proxy_send_timeout
          +-- client_body_timeout

Backend --processes/prepares response--> Nginx
                                          |
                                          +-- proxy_read_timeout
```

Do not simply raise `client_body_timeout` when the backend is the slow reader. Use logs and metrics to locate which segment is stalling.

## 8. keepalive timeout is not an active request timeout

### 8.1. Persistent HTTP connections with clients

`keepalive_timeout` defines how long the server keeps a client-side HTTP keepalive connection open in an idle state waiting for the next request. Common default is `75s`.

```nginx
server {
    listen 8080;
    server_name app.example.test;

    keepalive_timeout 30s;
}
```

Once a response finishes, the client can reuse the TCP connection for another request. If no new request arrives within the idle retention period, Nginx can close the connection.

**It is not** the maximum time allowed for an active file download or backend processing request to finish. An active request is governed by its own timeouts.

### 8.2. Keepalive to upstream

When Nginx proxies many requests to the same backend, it can reuse idle upstream connections:

```nginx
upstream api_backend {
    server 127.0.0.1:9000;
    keepalive 32;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_backend;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

`keepalive 32;` sets a limit on **cached idle upstream connections per worker** in the configured group; it does not limit total active connections to the backend. Actual total connections also depend on concurrency, workers, requests, and system limits.

Explicitly setting `proxy_http_version 1.1` and clearing `Connection` as shown avoids sending `Connection: close`, which would prevent connection reuse. Check the documentation for your Nginx version because proxy protocol defaults can change across releases.

### 8.3. HTTP keepalive and TCP keepalive differ

| Mechanism | Layer | Purpose |
| --- | --- | --- |
| HTTP keepalive | HTTP/application | Reuse a connection for multiple requests; hold idle connection for an interval |
| `keepalive 32` in `upstream` | Nginx upstream connection pool | Cache a number of idle upstream connections for reuse |
| TCP keepalive | TCP/kernel | Send probes on idle connections to detect certain dead connections per OS policy |
| `proxy_socket_keepalive on;` | Nginx → upstream socket | Request enabling TCP `SO_KEEPALIVE` option on upstream sockets when supported |

Example:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_socket_keepalive on;
}
```

`proxy_socket_keepalive on;` does not replace `proxy_read_timeout`, is not an HTTP ping, and does not guarantee instant failure detection. TCP probe intervals are typically controlled by the OS and must be evaluated separately.

### 8.4. Upstream keepalive and connection counts

With 4 workers and `keepalive 32`, do not interpret that as "the backend receives at most 32 connections." That is the number of **idle connections cached per worker**, not total active + idle connections and not a cluster-wide cap. If you want to limit concurrency to upstream, consider proper connection-limiting mechanisms, backend limits, or orchestration layers.

## 9. Comparison table of common timeout directives

| Directive | Direction/hop | Timing type | Common default |
| --- | --- | --- | --- |
| `proxy_connect_timeout` | Nginx → upstream | Connection setup | `60s` |
| `proxy_send_timeout` | Nginx → upstream | Between request writes | `60s` |
| `proxy_read_timeout` | Upstream → Nginx | Between response reads | `60s` |
| `send_timeout` | Nginx → client | Between response writes | `60s` |
| `client_header_timeout` | Client → Nginx | Receiving request headers | `60s` |
| `client_body_timeout` | Client → Nginx | Between request body reads | `60s` |
| `keepalive_timeout` | Client ↔ Nginx | Idle connection wait for next request | `75s` |
| `proxy_next_upstream_timeout` | Nginx upstream retry | Time window allowed to try next server | `0` (unlimited by this directive) |

Default values are reference information for common Nginx builds; configuration in `http`/`server`/`location`, build options, or other proxy layers may alter final behavior. Check the running configuration and version documentation before relying on defaults.

### 9.1. Configuration contexts

The directives in this lesson have different valid contexts:

| Directive | Commonly used contexts |
| --- | --- |
| `proxy_connect_timeout` | `http`, `server`, `location` |
| `proxy_send_timeout` | `http`, `server`, `location` |
| `proxy_read_timeout` | `http`, `server`, `location` |
| `send_timeout` | `http`, `server`, `location` |
| `client_header_timeout` | `http`, `server` |
| `client_body_timeout` | `http`, `server`, `location` |
| `keepalive_timeout` | `http`, `server`, `location` |
| `proxy_next_upstream_timeout` | `http`, `server`, `location` |
| `keepalive` in upstream | `upstream` |

Place directives in valid contexts. If a `location` declares its own setting, check the actual effective value in that `location` instead of looking only at `http`-level settings.

## 10. Total timeouts and multi-layer time budgets

### 10.1. Gap timeouts are not total deadlines

Suppose:

```nginx
proxy_read_timeout 30s;
```

The backend sends one chunk every 20 seconds and the total response takes 10 minutes. Because the wait between reads remains under 30 seconds, the response can proceed. That matches read timeout semantics.

If you want the request to finish within 2 minutes, you need a **total deadline** in the application or a gateway that supports deadlines. You cannot turn `proxy_read_timeout 30s` into a total deadline simply by reinterpreting the directive.

### 10.2. Multiple layers have independent timeouts

A real system may look like:

```text
Browser / SDK
   |
   v
CDN / WAF
   |
   v
External Load Balancer
   |
   v
Nginx edge
   |
   v
Service mesh / Internal proxy
   |
   v
Application backend
   |
   v
Database / Object storage
```

A request can be terminated by whichever layer has the shorter deadline or idle timeout. For example:

| Layer | Example timeout | Question to answer |
| --- | --- | --- |
| Client SDK | 45s total | How long will the client wait at most? |
| CDN | 60s origin idle | Will the CDN close the connection if the origin stays silent? |
| Nginx | `proxy_read_timeout 90s` | How long does Nginx wait between two reads? |
| Backend | 120s business deadline | Does the backend keep running after the client leaves? |
| Database | 30s statement timeout | Is the DB query canceled before the backend returns? |

These numbers are purely illustrative; if the client has a 45s total deadline, raising Nginx to 90s will not make the client wait 90s. Conversely, if the backend keeps running after the proxy closes, resources are consumed on work nobody will receive.

### 10.3. Choosing timeouts using a deadline budget

One design approach:

1. Determine the maximum duration users tolerate for the operation.
2. Subtract buffer time for client, CDN/LB, connection setup, and response transmission.
3. Set appropriate application/backend deadlines so the backend does not run indefinitely.
4. Set proxy idle timeouts large enough to permit valid silent gaps.
5. Keep retry windows smaller than the remaining budget so retries do not fire when the deadline is nearly gone.
6. Measure p95/p99 and timeout errors to tune using real data.

For synchronous APIs, client total timeout and backend deadline should have a clear relationship. For streams, idle timeouts and heartbeats matter more than a short total deadline; design them separately.

### 10.4. proxy_next_upstream_timeout is not proxy_read_timeout

`proxy_next_upstream_timeout` defines the time window during which a request can be passed to the next upstream server. It does not replace the response wait time from the current peer. `proxy_next_upstream_tries` limits attempt count; `proxy_connect_timeout` and `proxy_read_timeout` still govern the connect and read stages respectively.

With multiple retries, total client wait time can include multiple connect/read cycles plus overhead. Do not naively add timeout values and treat the sum as an exact deadline; measure real behavior and set a clear budget.

## 11. Choosing timeouts by workload type

### 11.1. Short APIs with small requests/responses

Characteristics: fast backend responses, no long streams.

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_connect_timeout 2s;
    proxy_send_timeout 10s;
    proxy_read_timeout 15s;
    send_timeout 15s;
}
```

The goal is quickly detecting unreachable or unresponsive backends while giving reasonable headroom for API processing. Compare with actual SLAs and p99 latencies; do not copy these numbers blindly everywhere.

### 11.2. Large file uploads

```nginx
location /upload/ {
    proxy_pass http://upload_backend;

    client_max_body_size 2g;
    client_body_timeout 120s;

    proxy_connect_timeout 5s;
    proxy_send_timeout 120s;
    proxy_read_timeout 120s;

    # Enable only when the backend genuinely supports streaming request bodies.
    proxy_request_buffering off;
}
```

Analysis:

- `client_body_timeout` allows gaps between client body sends.
- `proxy_send_timeout` allows gaps between Nginx request writes to the backend.
- `proxy_read_timeout` covers the backend response after upload or during processing.
- `client_max_body_size` caps upload size.
- `proxy_request_buffering off` streams the body to upstream as received; test retries, authentication, and backend streaming support.

If the backend processes only after receiving the whole file, consider default buffering and temporary storage location; if upload progress is needed, the application should expose explicit status or events.

### 11.3. Large downloads

```nginx
location /downloads/ {
    proxy_pass http://file_backend;

    proxy_read_timeout 5m;
    send_timeout 60s;

    # Suitable for certain direct-delivery flows;
    # measure impact on upstream connections and slow clients.
    proxy_buffering on;
}
```

`proxy_read_timeout` must be large enough that upstream silence between chunks does not trigger it. `send_timeout` protects Nginx against clients that stop receiving data for too long. Do not treat either as a "total download time"; multi-GiB files can take much longer if transfer keeps progressing.

If the backend supports Range requests and Nginx can serve static files, consider an architecture that avoids tying up backend connections for every download. Ensure validators, Range handling, and file versions stay consistent.

### 11.4. Server-Sent Events (SSE)

SSE keeps an HTTP response open and sends periodic events. Illustrative configuration:

```nginx
location /events/ {
    proxy_pass http://event_backend;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_read_timeout 1h;
    send_timeout 1m;
}
```

The backend should emit periodic heartbeats/comments or events **shorter** than `proxy_read_timeout`. If upstream goes silent for over an hour, Nginx can close the connection; raising the timeout cannot substitute for heartbeats if intermediate networks have shorter idle timeouts.

### 11.5. WebSocket

After handshake, WebSocket can maintain a long-lived connection. Basic configuration:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_backend {
    server 127.0.0.1:9001;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://ws_backend;
        proxy_http_version 1.1;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_read_timeout 1h;
        proxy_send_timeout 1h;
    }
}
```

`proxy_read_timeout` can expire if the backend sends no data over the connection for the configured duration; heartbeats/ping-pong keep the stream alive when required by the application. `proxy_send_timeout` also matters if Nginx cannot write data to upstream. Do not assume a 1h timeout suffices if a front CDN/LB enforces a 60-second idle limit.

### 11.6. gRPC

gRPC uses its own module and directives, for example:

```nginx
location / {
    grpc_pass grpc://grpc_backend;

    grpc_connect_timeout 3s;
    grpc_send_timeout 30s;
    grpc_read_timeout 30s;
}
```

`grpc_connect_timeout`, `grpc_send_timeout`, and `grpc_read_timeout` carry analogous meanings for connecting, sending, and reading with a gRPC upstream. Do not use `proxy_read_timeout` in place of gRPC directives in a `grpc_pass` location. For streaming RPCs, protocol-level heartbeats/keepalives and client/server deadlines must also be coordinated.

## 12. Buffering and timeouts: understanding the relationship

### 12.1. Response buffering

`proxy_buffering` controls how Nginx reads responses from upstream and buffers them before sending to the client:

```nginx
location /stream/ {
    proxy_pass http://stream_backend;
    proxy_buffering off;
    proxy_read_timeout 5m;
}
```

- When buffering is enabled, Nginx can read from upstream faster than the client's pace using memory/temporary files.
- When buffering is disabled, data transfer is tied more tightly to the client send rate; the backend may hold its connection longer if the client is slow.
- `proxy_read_timeout` still relates to silent intervals reading from upstream; disabling buffering does not turn it into a total deadline.
- Enabling buffering does not mean the entire large response must fit into RAM.

### 12.2. Request buffering

`proxy_request_buffering` controls how Nginx receives the body from the client before forwarding to the backend. It is distinct from `proxy_buffering`, which governs responses from the backend.

| Directive | Body direction | Question |
| --- | --- | --- |
| `proxy_request_buffering` | Client → Nginx → upstream | Does Nginx buffer the upload or stream it progressively? |
| `proxy_buffering` | Upstream → Nginx → client | Does Nginx buffer the response or stream it progressively? |

A streaming upload endpoint can disable request buffering while keeping response buffering enabled. An SSE endpoint can keep request buffering enabled (no large request body) while disabling response buffering. Choose each per workload.

## 13. Coordinating timeouts with retries and HTTP errors

### 13.1. Timeouts can trigger retries

Example:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;

    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

When connecting to or reading from upstream encounters an eligible timeout error, Nginx can try another peer if conditions still allow. However:

- `proxy_next_upstream_timeout` is not the response read duration.
- `proxy_next_upstream_tries` does not guarantee another healthy peer is available.
- Once response bytes have been sent to the client, Nginx cannot switch upstreams to rewrite the response.
- Retrying POST/LOCK/PATCH and requests with side effects requires idempotency; do not enable `non_idempotent` carelessly.
- A successful retry can make the client see 200 even though logs record a timeout on the first peer.

### 13.2. Status codes and log indicators

| Symptom | Common cause | Where to investigate |
| --- | --- | --- |
| `408 Request Timeout` | Client sent request headers/body too slowly or incompletely | `client_header_timeout`, `client_body_timeout` |
| `502 Bad Gateway` | Error connecting/sending/reading upstream, invalid response, or gateway error | Error log, connect/send, upstream status |
| `504 Gateway Timeout` | Nginx waited too long on upstream per corresponding timeout | `proxy_connect_timeout`, `proxy_read_timeout` |
| `499` in access log | Client closed request before Nginx finished | Client, CDN/LB timeout, user cancel |
| Connection reset/closed | One side closed socket or network dropped | Both ends, error log, and network |
| Client receives truncated response | Timeout/disconnect after part of body was already sent | `send_timeout`, upstream logs, client logs |

`499` is a non-standard status code Nginx uses in logs to indicate the client closed the request; do not treat it as an HTTP response status received by the client.

## 14. Lab: observing proxy_read_timeout with a slow streaming backend

This lab uses a local Python HTTP backend and a separate Nginx proxy. It illustrates **the silent interval between reads**, not a full production workload.

### 14.1. Chunk-emitting backend

Create `/tmp/slow_backend.py` in a Linux lab environment:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/slow":
            self.send_error(404)
            return

        chunks = [b"chunk-1\n", b"chunk-2\n", b"chunk-3\n", b"chunk-4\n"]
        body_length = sum(len(chunk) for chunk in chunks)

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(body_length))
        self.end_headers()

        for chunk in chunks:
            time.sleep(1)
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
            except BrokenPipeError:
                break

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))

ThreadingHTTPServer(("127.0.0.1", 19000), Handler).serve_forever()
```

Run the backend:

```bash
python3 /tmp/slow_backend.py
```

The backend emits one chunk per second. To test a timeout, change `time.sleep(1)` to `time.sleep(4)` and restart the backend. Make edits only inside the lab file.

### 14.2. Nginx proxy configuration

Save a separate configuration as `/tmp/nginx-timeout-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-timeout-lab.pid;
error_log /tmp/nginx-timeout-lab-error.log info;

events {
    worker_connections 256;
}

http {
    log_format timeout_lab
        '$time_iso8601 "$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /tmp/nginx-timeout-lab-access.log timeout_lab;

    upstream slow_backend {
        server 127.0.0.1:19000;
        keepalive 8;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_pass http://slow_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_connect_timeout 2s;
            proxy_send_timeout 5s;
            proxy_read_timeout 2s;
        }
    }
}
```

Test and start the dedicated lab instance:

```bash
sudo nginx -t -c /tmp/nginx-timeout-lab.conf
sudo nginx -c /tmp/nginx-timeout-lab.conf
```

Do not paste the full `events`/`http` blocks into a production Nginx configuration that already defines those contexts; this file uses its own PID, logs, and port for the lab.

### 14.3. Testing with chunks 1 second apart

```bash
curl -i http://127.0.0.1:18080/slow
tail -n 30 /tmp/nginx-timeout-lab-access.log
```

With `proxy_read_timeout 2s` and the backend sending data every 1s, the response typically completes because the silent gap between reads is smaller than the timeout. Total response time can still exceed 2 seconds.

### 14.4. Testing with chunks 4 seconds apart

Change the backend to `time.sleep(4)` and restart it. Call:

```bash
curl -i --max-time 15 http://127.0.0.1:18080/slow
tail -n 50 /tmp/nginx-timeout-lab-error.log
tail -n 50 /tmp/nginx-timeout-lab-access.log
```

Because the wait interval between reads exceeds `proxy_read_timeout 2s`, Nginx can terminate the upstream request before the next chunk arrives. The client may see 504 or a closed response depending on whether headers/body bytes were already sent.

`--max-time 15` is **curl's total operation limit**, a client-side clock distinct from Nginx's read timeout.

### 14.5. Testing connection refused vs. connection timeout

Stop the Python backend and call:

```bash
curl -i http://127.0.0.1:18080/slow
```

A closed port typically produces a fast connection refused error. That is a connection setup failure, yet it does not necessarily wait the full `proxy_connect_timeout 2s`.

To simulate a real connect timeout, you need a lab network that drops TCP packets to a test IP/port; never modify firewalls or routes on a production machine to induce errors. Record connection times and error logs to distinguish the two scenarios.

### 14.6. Stopping the lab process properly

```bash
sudo nginx -s quit -c /tmp/nginx-timeout-lab.conf
```

Stop Python with Ctrl+C in the terminal running the backend. Do not use `systemctl restart nginx` to clean up a lab instance running with its own PID.

## 15. Testing tools and reading metrics

### 15.1. curl has its own client-side timeouts

`curl` provides helpful options:

```bash
# Maximum time for curl's connection setup phase.
curl --connect-timeout 2 -i https://api.example.test/health

# Maximum time for the entire curl operation.
curl --max-time 20 -i https://api.example.test/report

# Limit receive rate to simulate a slow-reading client.
curl --limit-rate 10k -o /tmp/download.bin \
  https://download.example.test/large.bin
```

`--connect-timeout` and `--max-time` belong to **curl**, not Nginx directives. If curl times out after 20 seconds, you cannot conclude from that alone that Nginx has `proxy_read_timeout 20s`; the client may have hit its deadline first.

### 15.2. Logging upstream phases

Example in `http`:

```nginx
log_format upstream_timing
    '$time_iso8601 "$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time"';

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/upstream-timing.log upstream_timing;

    location /api/ {
        proxy_pass http://api_backend;
    }
}
```

How to read:

| Variable | Meaning |
| --- | --- |
| `$request_time` | Total Nginx request processing time starting from reading the first byte from the client |
| `$upstream_connect_time` | Time spent establishing the connection to upstream |
| `$upstream_header_time` | Time until receiving upstream response headers |
| `$upstream_response_time` | Time interacting with upstream until response completion |
| `$upstream_addr` | Backend address(es) attempted; may contain multiple values on retries |
| `$upstream_status` | Status codes of upstream attempts if any |

`$upstream_*` variables can contain multiple values when retries occur; read them together. A large `$upstream_header_time` suggests the backend was slow returning the first header or Nginx waited on upstream; a large `$upstream_response_time` can include streaming a long body. Do not attribute every difference solely to application processing time: network latency, buffering, and retries also contribute.

### 15.3. Reading error logs by phase

Common messages:

```text
while connecting to upstream
while sending request to upstream
while reading response header from upstream
while reading upstream
while sending to client
client timed out while reading client request headers
client timed out while reading client request body
```

These phrases pinpoint the stage:

- `while connecting to upstream`: check DNS/IP/port, routing, firewall, and `proxy_connect_timeout`.
- `while sending request to upstream`: check if the backend reads requests, large uploads, `proxy_send_timeout`.
- `while reading response header/body`: check backend processing time, response streaming, and `proxy_read_timeout`.
- `while sending to client`: check slow client, network path, and `send_timeout`.
- `reading client request headers/body`: check trickling clients and client-side timeouts.

Exact wording depends on version, state, and OS. Never simply grep for "timeout" while ignoring the phase description.

## 16. Common configuration mistakes and diagnostics

| Symptom | Common misconception | Investigation direction |
| --- | --- | --- |
| Raised `proxy_connect_timeout`, yet API still 504s after slow backend processing | Error lies in response read phase | `proxy_read_timeout`, header time logs, backend trace |
| Raised `proxy_read_timeout`, yet uploads still drop | Client paused sending body or Nginx cannot write to backend | `client_body_timeout`, `proxy_send_timeout` |
| Raised `send_timeout`, yet backend still times out | Nginx is waiting on backend, not client | `proxy_read_timeout` and upstream logs |
| Large file drops even with short total duration | Client paused receiving longer than send timeout | Measure client speed and silent gaps |
| Streaming API runs longer than timeout yet succeeds | Intervals between reads never exceeded threshold | Expected behavior of `proxy_read_timeout` |
| WebSocket closes automatically when idle | Missing heartbeats or proxy/LB timeout | Ping/pong, `proxy_read_timeout`, CDN timeouts |
| Nginx returns 504 while backend eventually completes | Proxy timed out before backend | Deadline/cancel propagation, backend logs |
| Client logs timeout, yet Nginx access log shows 200 | Client had shorter deadline or closed after receiving response | Curl/client timeouts, timestamps across layers |
| Many upstream connections despite healthy backend | Missing keepalive or upstream closing idle sockets | `upstream keepalive`, HTTP version, `Connection` header |
| Upload retry causes errors/duplicate data | Partial request body already sent to upstream | Buffering, idempotency, transactions |
| Nginx holds many idle connections | `keepalive_timeout` or idle pool too long | Distinguish idle from active; check workers and pools |
| `nginx -t` succeeds, yet requests still time out | Syntax valid, runtime issue or timeout at another layer | Error log, metrics, network trace, backend trace |

### 16.1. Ordered investigation procedure

1. Record the request ID, start time, and end time.
2. Determine whether the client stayed connected or closed first.
3. Inspect `$upstream_addr` and attempt count.
4. Identify whether the timeout happened during **connect, send, read, or send-to-client**.
5. Compare `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, and `$request_time`.
6. Check application/backend logs to see whether the request arrived and how far it progressed.
7. Check CDN/LB/client/database timeouts and the overall deadline.
8. Change one targeted value, run a test, and observe p95/p99 and timeout rates before/after.

Do not raise all timeouts simultaneously because that may only hold hung connections longer, exhaust workers/sockets, and mask a congested backend.

## 17. Practice exercises

### Exercise A — Pick the right directive

A request encounters these symptoms:

1. Nginx fails to complete TCP connect to backend within 2 seconds.
2. Backend accepted upload, yet Nginx stalls writing body to upstream.
3. Backend sends no new response bytes for 45 seconds.
4. Client fails to read response for 90 seconds.
5. Client uploads body then stops sending bytes for 70 seconds.

**Task:** match each scenario to the appropriate directive.

**Answer:**

| Scenario | Directive |
| --- | --- |
| 1 | `proxy_connect_timeout` |
| 2 | `proxy_send_timeout` |
| 3 | `proxy_read_timeout` |
| 4 | `send_timeout` |
| 5 | `client_body_timeout` |

### Exercise B — Total time or silent gap?

Nginx configures `proxy_read_timeout 30s`. The backend streams 1 chunk every 20 seconds for 8 minutes.

**Question:** Will the request necessarily time out after 30 seconds?

**Answer:** No. The timeout measures the gap between two consecutive reads; as long as each chunk arrives within 30 seconds, the response can continue for 8 minutes.

### Exercise C — Backend slow before first byte

A report-generation API takes 75 seconds before returning response headers. Nginx uses `proxy_connect_timeout 2s` and `proxy_read_timeout 30s`.

**Task:** which directive is likely causing the timeout and why?

**Answer:** `proxy_read_timeout` because the backend sends no response within the read wait interval. Connection setup already succeeded; raising `proxy_connect_timeout` does not address processing time. Review the business deadline, move the task to async, or adjust the read timeout with justification.

### Exercise D — Distinguishing HTTP keepalive

A team sets `keepalive_timeout 10s` and concludes every request must finish within 10 seconds.

**Task:** explain the misunderstanding.

**Answer:** `keepalive_timeout` keeps idle client connections open waiting for the next request after a response; it is not a deadline on an in-flight request. Active requests have their own timeouts.

### Exercise E — Upload buffering

A client uploads a 4 GiB file. The team disables `proxy_request_buffering` while keeping `proxy_send_timeout 10s`.

**Question:** why might the upload still drop even if the client sends steadily?

**Answer:** Nginx streams the request body to upstream; if the backend does not read fast enough and the gap between write operations exceeds 10s, `proxy_send_timeout` can expire. Measure backend read speed and choose suitable timeouts/buffering rather than looking only at client upload speed.

### Exercise F — Retry after timeout

A transaction-creating POST was processed by the backend, yet the response was lost. Nginx retries to a second backend.

**Task:** risks and mitigations?

**Answer:** Can create duplicate transactions if the first backend already committed. Use idempotency keys, transactions, and safe retry design; do not enable uncontrolled `non_idempotent` retries.

### Exercise G — Finding the shortest timeout layer

Client SDK has a 20s deadline, CDN idle timeout is 30s, Nginx `proxy_read_timeout` is 60s, and backend deadline is 50s.

**Question:** why won't raising Nginx to 120s make the client wait longer?

**Answer:** The client still has a 20s total deadline and will abort the request sooner. The client deadline is an independent constraint; design a cross-layer budget and propagate deadlines/cancellation properly.

## 18. Timeout deployment checklist

- [ ] Clearly identified whether the timeout belongs to client connection or Nginx → upstream connection.
- [ ] `proxy_connect_timeout` matches actual connection establishment times.
- [ ] `proxy_send_timeout` fits wait intervals when Nginx writes requests to the backend.
- [ ] `proxy_read_timeout` chosen according to maximum valid backend silent intervals.
- [ ] `send_timeout` tolerates reasonably slow clients without holding hung sockets forever.
- [ ] `client_header_timeout` and `client_body_timeout` protect Nginx from trickling clients.
- [ ] `client_max_body_size` configured separately for upload size, not confused with timeouts.
- [ ] `keepalive_timeout` understood as idle retention time, not a request deadline.
- [ ] Upstream HTTP keepalive configured properly if connection reuse is needed; idle pool not confused with total connection limit.
- [ ] TCP keepalive (`proxy_socket_keepalive`) not confused with HTTP keepalive or read timeouts.
- [ ] Uploads/streams/downloads/WebSocket/gRPC have workload-specific policies.
- [ ] `proxy_buffering` and `proxy_request_buffering` chosen according to response/request directions.
- [ ] Retries bounded and prevent duplicate actions on POST/writes.
- [ ] Client, CDN, LB, Nginx, backend, and database timeouts aligned under a deadline budget.
- [ ] Logs include request ID, upstream address/status, and timings; error logs identify the failing stage.
- [ ] Tested connection refused, slow backend, slow client, and streams with heartbeats in a lab environment.
- [ ] Run `nginx -t` before reload, inspect logs after reload, and monitor p95/p99.

---

### Key takeaway

**`proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, and `send_timeout` measure different stages.** Connect timeout waits for establishing the connection to upstream; proxy send timeout waits between request writes to the backend; read timeout waits between response reads from the backend; `send_timeout` waits between response writes to the client. Meanwhile, `client_header_timeout` and `client_body_timeout` protect the client request-sending direction.

Many Nginx read/write timeouts are **wait intervals between I/O operations**, not total request times. Thus, a long streaming response can be valid if data keeps progressing, while a backend silent for too long before its first byte can still time out. Identify the exact hop, workload, cross-layer deadlines, and log evidence before changing values; raising every timeout together usually just holds failing connections longer without fixing the root cause.
