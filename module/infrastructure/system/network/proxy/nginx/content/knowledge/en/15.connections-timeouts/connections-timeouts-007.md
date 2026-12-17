# Distinguishing I/O wait intervals from total request duration limits

## 1. Why can a request run longer than the configured timeout?

An API running behind Nginx can receive a request, process it in the backend, and return a response to the client:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Upstream API
    C->>N: HTTP request
    N->>A: Connect and forward request
    A-->>N: Response headers
    loop While data remains
        A-->>N: Response body bytes
        N-->>C: Forward data
    end
    Note over C,A: Request completes only when response ends
~~~

An operator sets:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_read_timeout 30s;
}
~~~

Later they observe a response taking 2 minutes yet succeeding, and assume Nginx ignored the setting. In reality, if the upstream continuously sends data with gaps between reads smaller than 30 seconds, the response can last far longer than 30 seconds.

The opposite also happens frequently: a request has only been running for 10 seconds yet Nginx times out even though the total time limit desired by operations was 60 seconds. The reason may be that the backend was silent for more than 30 seconds between two data transmissions.

**Many Nginx timeouts are timeouts on the interval between successive I/O operations (idle/gap timeouts), not limits on total request duration (absolute/total deadlines).** Controlling total duration requires understanding the roles of the application, client, load balancer, and other proxy layers.

This lesson belongs to the **Connections and timeouts** chapter of the **NETWORK_PROXY_NGINX** module. Learners apply this knowledge when configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; while also handling caching, WebSocket, gRPC, access control, traffic limiting, logging, and backend troubleshooting.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish timeouts for connecting, sending requests, reading responses, and sending responses to clients.
2. Explain why `proxy_read_timeout 30s` does not mean every request must finish within 30 seconds.
3. Distinguish timeouts between I/O operations from hard/total deadlines enforced by applications, clients, or gateways.
4. Configure `client_header_timeout`, `client_body_timeout`, `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, and `send_timeout` for their exact purposes.
5. Understand the impact of request/response buffering, slow uploads, slow-reading clients, and streaming connections.
6. Design heartbeats for SSE/WebSocket and understand the limitations of TCP keepalive.
7. Read `$request_time` and `$upstream_*` variables without mistaking them for timeout enforcement.
8. Reproduce in an Nginx + Node.js lab both a case where total duration exceeds the I/O timeout yet succeeds, and a case that times out mid-stream.

## 2. Two distinct concepts of time

### 2.1. Timeout between two I/O operations

An I/O operation can be:

- Nginx reading request header/body bytes from the client.
- Nginx writing request header/body bytes to upstream.
- Nginx reading response header/body bytes from upstream.
- Nginx writing response bytes to the client.

Several directives limit the **wait interval between successive operations**. As long as data keeps arriving or being written frequently enough, total duration can exceed the timeout value.

~~~text
Timeout = 5 seconds

Successful I/O:   t=0s       t=4s       t=8s       t=12s
Silent interval:      4s         4s         4s
Result:               did not exceed timeout

Total duration: 12 seconds > 5 seconds
Yet no silent interval > 5 seconds.
~~~

### 2.2. Total duration limit

A total deadline sets the final point by which the entire task must finish, regardless of how many bytes were transferred in the meantime.

~~~text
Total deadline = 10 seconds

t=0s        Request begins
t=2s        Backend sends data
t=4s        Backend sends data
t=6s        Backend sends data
t=8s        Backend sends data
t=10s       Deadline expires if response is not complete
~~~

A system may need both kinds:

- **Idle timeout** to detect hung connections, missing data, or stalled peers.
- **Total deadline** to bound resources and ensure requests do not run indefinitely.
- **Hard lifetime** to limit the lifespan of a long session/connection, such as requiring a WebSocket to re-authenticate after a period.
- **Application deadline** so the backend aborts database queries or dependency calls once the allowed business budget expires.

No single Nginx directive can represent all four requirements.

## 3. Request lifecycle through Nginx and timeout points

~~~mermaid
flowchart TD
    A["Client opens connection"] --> B["Nginx reads request headers\nclient_header_timeout"]
    B --> C["Nginx reads request body\nclient_body_timeout"]
    C --> D["Nginx connects to upstream\nproxy_connect_timeout"]
    D --> E["Nginx sends request to upstream\nproxy_send_timeout"]
    E --> F["Nginx reads upstream response\nproxy_read_timeout"]
    F --> G["Nginx sends response to client\nsend_timeout"]
    G --> H["Request completes / access log"]
~~~

This diagram is a conceptual model. Request buffering can cause Nginx to read the client body before forwarding it in full to upstream; when buffering is disabled, reading from the client and writing to upstream can interleave. Response buffering can likewise change when bytes are delivered to the client.

| Stage | Commonly related directive | Direction |
| --- | --- | --- |
| Reading request headers | `client_header_timeout` | Client → Nginx |
| Reading request body | `client_body_timeout` | Client → Nginx |
| Establishing upstream connection | `proxy_connect_timeout` | Nginx → upstream |
| Writing request to upstream | `proxy_send_timeout` | Nginx → upstream |
| Reading response from upstream | `proxy_read_timeout` | Upstream → Nginx |
| Sending response to client | `send_timeout` | Nginx → client |
| Client connection waiting for next request | `keepalive_timeout` | Client ↔ Nginx, idle state |

These directives do not substitute for one another. Raising `proxy_read_timeout` does not fix slow client uploads hitting `client_body_timeout`; raising `send_timeout` does not fix a backend that fails to return response headers.

## 4. proxy_connect_timeout: time to establish upstream connection

Example:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_connect_timeout 3s;
}
~~~

`proxy_connect_timeout` limits how long Nginx spends establishing a connection to the selected server in the upstream group. It applies to the **connection establishment phase**, not backend request processing time after connecting.

### Common scenarios

| Scenario | Possible symptom | Investigation direction |
| --- | --- | --- |
| Backend not listening on port | Connection refused quickly | IP, port, listener, and network namespace. |
| Firewall drops packets | Connection waits until timeout | Routing, firewall, security group, packet path. |
| DNS fails to resolve | Nginx cannot determine upstream address | Static/runtime resolver config, DNS server, cache. |
| Backend overloaded, backlog full | Slow connect or failure depending on OS | Listen backlog, CPU, connection limits. |
| Upstream connection reused | No new TCP setup needed for that request | Check keepalive pool and connection state; connect timeout does not measure response processing. |

A connection refused usually occurs faster than a timeout. Therefore **not every 502/504 waits out the full `proxy_connect_timeout`**.

### Practical limit

Nginx documentation notes that `proxy_connect_timeout` usually cannot exceed roughly 75 seconds due to operating system limits/behaviors. Do not use a huge value to mask routing issues or an unlistening backend; check real OS, LB, and environment timeouts.

## 5. proxy_send_timeout: wait interval between writing requests to upstream

Example:

~~~nginx
location /upload/ {
    proxy_pass http://upload_api;
    proxy_send_timeout 20s;
}
~~~

`proxy_send_timeout` specifies the timeout **between two successive write operations** when Nginx transmits a request to upstream. It is not the maximum total time to send the entire request body.

Suppose a 200 MB upload takes 3 minutes, yet Nginx always succeeds in writing the next piece within 5 seconds. `proxy_send_timeout 20s` does not terminate the request just because total duration exceeded 20 seconds.

Conversely, if upstream stops reading, the socket buffer fills, and Nginx cannot write again for more than 20 seconds, the write operation can time out.

### How does request buffering affect it?

By default, Nginx typically enables `proxy_request_buffering`:

~~~nginx
proxy_request_buffering on;
~~~

Nginx reads the request body from the client first, storing it in memory buffers or temporary files, and then sends the body to upstream. When disabled:

~~~nginx
proxy_request_buffering off;
~~~

Nginx forwards the request body to upstream while reading from the client. This can reduce latency and avoid storing large bodies on Nginx, yet it also interleaves client reads with upstream writes.

| Setting | What can happen | What to monitor |
| --- | --- | --- |
| Buffering enabled | Client finishes uploading into Nginx before Nginx sends full body to upstream. | `client_body_timeout`, temporary file storage, disk I/O. |
| Buffering disabled | Body is streamed to upstream while client uploads. | `client_body_timeout`, `proxy_send_timeout`, upstream's ability to read continuously. |

Once Nginx has begun sending the request body to an upstream, the request generally cannot be retried to another server as if no body had been sent. Some bytes or the whole request may have already reached the backend; retrying can cause duplicate side effects.

**Do not confuse `proxy_send_timeout` with application processing timeout.** The backend may have received the entire body and be processing while Nginx waits for a response; at that point `proxy_read_timeout` is the relevant directive.

## 6. proxy_read_timeout: wait interval between reading responses from upstream

Example:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_read_timeout 30s;
}
~~~

`proxy_read_timeout` limits the interval between **two successive read operations from upstream**. If upstream transmits no data during that interval, Nginx can close the connection.

This is one of the most frequently misunderstood directives:

- Not a total deadline for the entire request.
- Applies while waiting for response headers from upstream.
- Continues to apply while receiving the response body.
- A long response can continue if upstream sends data more frequently than the timeout interval.
- If upstream stops sending data for too long between two reads, the request can time out even when total duration is still small.

### Example: 2 minutes total without timing out

With `proxy_read_timeout 30s`, the backend sends one chunk every 10 seconds 12 times:

~~~text
0s    Response starts
10s   Chunk 1
20s   Chunk 2
30s   Chunk 3
...
110s  Chunk 11
120s  Chunk 12 and response ends
~~~

Total duration of 120 seconds exceeds 30 seconds, yet the interval between reads is only 10 seconds. The request can complete normally.

### Example: 8 seconds total yet timing out

~~~text
0s    Backend sends response headers + first chunk
1s    No data
2s    No data
3s    No data
4s    No data
5s    proxy_read_timeout expires
8s    Backend intended to send next chunk
~~~

Nginx can close the upstream connection at second 5, even though the backend intended to finish the response at second 8. If headers/first body bytes were already sent to the client, the client may have received status 200 followed by a truncated body; Nginx cannot seamlessly turn an already started response into a fresh 504 response.

### Timeout before headers vs. after headers

| Point in time | What the client may see | Meaning |
| --- | --- | --- |
| Upstream has not sent response headers, `proxy_read_timeout` expires | May receive 504 generated by Nginx if not retried | No HTTP response from upstream yet to forward. |
| Upstream sent 200 headers and part of body, then stayed silent too long | May see 200 with incomplete body or transfer error | Status already sent; cannot replace with 504 in the same response. |
| Upstream sends heartbeats/chunks steadily, long total time | Response can continue | No silent gap exceeds timeout. |

This is why diagnostics must inspect the **timestamp of the last byte** and the failure phase, not just total request seconds.

## 7. send_timeout: wait interval between sending responses to client

Example:

~~~nginx
location /downloads/ {
    send_timeout 20s;
}
~~~

`send_timeout` applies to Nginx writing responses to the client. It limits the interval between successive write operations, not the total file download duration or total response time.

A client downloading a 1 GB file over 10 minutes can still finish if it reads steadily enough for Nginx to keep writing. A client that stops reading or faces downstream network congestion severe enough that Nginx cannot write new data within the timeout can have its connection closed.

### Distinguishing send_timeout and proxy_read_timeout

- Backend sends response steadily, client cannot read: check `send_timeout`.
- Backend stops sending new response bytes: check `proxy_read_timeout`.
- Backend sends steadily, Nginx receives, client also reads steadily: neither idle gap exceeds timeout despite a very long total response.

If response buffering is enabled, Nginx can keep reading upstream into buffers while the client is slow; once buffers fill, downstream writes and upstream reads may be throttled. Therefore, investigating slow downloads requires checking `proxy_buffering`, buffers/temp files, client speed, and upstream logs.

## 8. client_body_timeout and client_header_timeout: client-side timeouts

### 8.1. client_body_timeout

~~~nginx
server {
    client_body_timeout 15s;
}
~~~

`client_body_timeout` limits the wait interval between reads of the request body from the client. If the client continuously uploads a large body, total duration can exceed 15 seconds without timing out. If the client stops sending the body mid-transfer for too long, Nginx can close the request.

It matters for:

- Large file uploads.
- Clients on unstable cellular networks.
- Streamed request bodies.
- Clients trying to hold connections open without sending further data.

Do not use `client_body_timeout` as a total upload time limit. To limit body size, use a different directive:

~~~nginx
client_max_body_size 20m;
~~~

`client_max_body_size` limits **request body size**, not upload speed or duration.

### 8.2. client_header_timeout

~~~nginx
server {
    client_header_timeout 10s;
}
~~~

`client_header_timeout` specifies how long Nginx waits for the client to transmit the complete request header. If the client fails to finish sending headers within the allowed interval, Nginx can return `408 Request Time-out`.

This protects the **receiving request headers** stage, unlike backend API processing timeouts. It reduces the risk of clients holding connections open too long while trickling headers (slow-header/slowloris style).

Do not set it too low if clients use slow links or legitimate proxies; measure real conditions and apply to the right listener/virtual host.

### 8.3. Separating client timeouts from upstream timeouts

| Scenario | Directive to check first |
| --- | --- |
| Client connects then sends headers very slowly | `client_header_timeout` |
| Client sends upload body then goes silent | `client_body_timeout` |
| Nginx cannot open connection to backend | `proxy_connect_timeout` |
| Nginx cannot write request to backend | `proxy_send_timeout` |
| Backend sends no new response bytes | `proxy_read_timeout` |
| Nginx cannot write response to client | `send_timeout` |

A request can time out at multiple layers; error logs and access logs must be cross-referenced to determine **who closed the connection first**.

## 9. keepalive_timeout: idle connection between requests

Example:

~~~nginx
http {
    keepalive_timeout 30s;
}
~~~

`keepalive_timeout` in HTTP core controls how long a keep-alive client connection stays open **after the previous request/response finished**, while waiting for the next request.

It is not:

- A total timeout for an actively streaming response.
- A timeout waiting for the backend to return headers.
- A mandatory lifetime limit on an active SSE request.
- A TCP connect timeout to upstream.

### Comparing states

~~~text
Client TCP connection
    |
    +-- Request 1 processing ----------> not keepalive idle
    |
    +-- Response 1 transmitting -------> not keepalive idle
    |
    +-- Response 1 completes
    |
    +-- Waiting for Request 2 ---------> keepalive_timeout applies
    |
    +-- Request 2 starts --------------> idle timer ends
~~~

HTTP keep-alive allows multiple sequential requests on one connection (HTTP/1.1) or multiple multiplexed streams on one HTTP/2 connection. HTTP/2 lifecycle details are more complex than the simple HTTP/1.1 model; do not use a connection idle timeout to deduce per-stream deadlines.

### Do not confuse with the upstream keepalive cache

In Nginx, `keepalive` in the `upstream` context configures a cache of idle upstream connections for reuse. That is a different mechanism from `keepalive_timeout` in HTTP core controlling client-side idle connections. When configuring upstream keepalive, follow the documentation for your exact version and related upstream module directives; do not regard an upstream connection currently waiting on a response as "idle" simply because the backend has not sent a body yet.

## 10. Upstream retry timeout is not a total deadline

Example:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 4s;
}
~~~

Three retry-related directives:

- `proxy_next_upstream` defines the conditions under which Nginx can pass a request to the next peer.
- `proxy_next_upstream_tries` limits the number of upstream attempts.
- `proxy_next_upstream_timeout` limits the time window during which a request can be passed to the next server.

`proxy_next_upstream_timeout` is **not** a total deadline spanning every phase from when the client starts connecting to when the response finishes downloading. It controls the peer-switching/retry window; connect/read/send timeouts and whether the response has already been sent to the client still have their own effects.

Nginx cannot switch backends arbitrarily once a response has started going to the client. Retrying requests with bodies or write operations also risks duplicate side effects; do not enable `non_idempotent` unless idempotency/deduplication is designed.

### Simple timing example

Suppose a client sends a GET:

1. Nginx tries backend A; connection fails.
2. Condition `error` allows trying backend B.
3. B returns headers and body within limits.
4. Response is sent to the client.

Actual duration includes those attempts plus response reception time. `proxy_next_upstream_timeout` only applies to the attempt/peer-switching phase per module rules; it does not replace a full API deadline.

## 11. Where should a total deadline be enforced?

Nginx HTTP proxy provides several stage-specific timeouts, yet has no single universal directive equivalent to "every request must finish in exactly 30 seconds from the client's first byte to the last byte sent to the client" across all request/streaming types.

If the system needs a total duration limit, decide which layer is responsible:

### 11.1. Client deadline

Clients can enforce a total operation deadline themselves. Example:

~~~bash
curl --max-time 20 https://api.example.com/report
~~~

`--max-time 20` sets a total time limit for curl's transfer. It differs from `--connect-timeout`, which focuses on connection setup. When curl times out, the client closes the connection; Nginx/backend may record a client abort.

A client timeout does not automatically ensure the backend stops work it already started. The backend must handle cancellation/disconnect appropriately to free queries or tasks.

### 11.2. Application deadline

The application knows whether the request is waiting on a database, calling a payment service, or generating a report. It can enforce internal deadlines for each step and the total business operation.

Logical example (not a universal standard API):

~~~javascript
const deadlineAt = Date.now() + 20000;

function remainingBudgetMs() {
  return Math.max(0, deadlineAt - Date.now());
}

// Before each dependency call, check remaining budget.
// Pass timeout/cancellation to database or HTTP client accordingly.
~~~

The application should stop work when the budget expires and return a meaningful error if a response can still be sent. A header like `X-Request-Deadline` only works when components agree on format, trust boundary, and interpretation; Nginx does not automatically treat an arbitrary header as a deadline.

### 11.3. Load balancer, CDN, and external gateways

A system may look like:

~~~text
Browser → CDN → Load Balancer → Nginx → Application → Database
~~~

Each layer may enforce:

- Idle timeout.
- Hard connection lifetime.
- Timeout waiting for response headers.
- Total processing time or separate deadline.
- Request/response size limits.

A request cut off at the CDN after 60 seconds is not necessarily caused by Nginx `proxy_read_timeout`. Conversely, Nginx may return 504 before an external LB expires.

**Design rule:** clearly assign which layer returns the final error, which layer cancels backend work, and which layer enforces the hard deadline. Avoid conflicting deadlines that make clients wait longer than the backend is allowed to execute.

### 11.4. Total deadlines and idle timeouts must work together

| Workload | Idle timeout | Total/hard deadline |
| --- | --- | --- |
| Short read API | Prevents backend from staying silent indefinitely. | Limits total processing per SLO. |
| Large upload | Allows reasonable network pauses. | Limits total upload duration if business rules require it. |
| Large download | Allows continuous transfer, handles slow clients. | May use separate session/transfer deadline. |
| SSE | Heartbeat shorter than hop idle timeouts. | Can set stream lifetime and reconnect policy. |
| WebSocket | Ping/pong/data to avoid idle disconnect. | Can require reconnect/re-auth after hard lifetime. |
| gRPC streaming | Keep data/heartbeats per gRPC protocol and settings. | RPC/client/app deadline; do not infer from HTTP proxy timeouts. |

## 12. Long-lived connections: SSE, WebSocket, and gRPC

### 12.1. SSE: heartbeats must pass through every hop

SSE keeps an HTTP response open so the backend can send events. With:

~~~nginx
location = /events {
    proxy_pass http://event_service;
    proxy_buffering off;
    proxy_read_timeout 75s;
}
~~~

If the backend sends an event or heartbeat comment every 15 seconds, the upstream read silent interval stays shorter than 75 seconds. Make sure heartbeat bytes are actually flushed and traverse every proxy.

Example SSE heartbeat:

~~~text
: keepalive

~~~

This is an SSE comment ending with a blank line. It generates response bytes without emitting a business event. If middleware/backend buffers output or another Nginx/CDN holds data, heartbeats may fail to reach the hop that needs them.

**`proxy_read_timeout` is an idle read timeout, not the total stream lifetime.** An SSE stream running for hours remains valid if bytes flow steadily and all other layers permit it. To cap a session at 1 hour, use a dedicated hard lifetime/reconnect policy.

### 12.2. WebSocket: ping frames and upstream timeouts

Example WebSocket location:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";

    proxy_read_timeout 1h;
    proxy_send_timeout 1h;
}
~~~

This is a minimal example; in systems supporting both regular HTTP and WebSocket, `map` is typically used to assign `Connection` conditionally rather than always sending `upgrade`.

After upgrading, the connection is tunneled. `proxy_read_timeout` can close the tunnel if the backend transmits no data within the configured period. The backend can send periodic WebSocket ping frames; Nginx does not generate application pings on the backend's behalf.

TCP keepalive is a TCP-layer mechanism and does not completely replace WebSocket ping/pong. Ping frames must be handled properly across proxies and client/server; any external hard lifetime can still close the connection.

### 12.3. gRPC has its own directives

With Nginx's gRPC module and `grpc_pass`, directives such as:

~~~nginx
grpc_connect_timeout 5s;
grpc_send_timeout 30s;
grpc_read_timeout 60s;
~~~

govern the corresponding stages per gRPC proxy module semantics. Do not assume HTTP proxy `proxy_*` directives apply to a `grpc_pass` location. Read the exact version/module docs, especially when handling streaming RPCs and client deadlines.

HTTP/2 PING, TCP keepalive, gRPC messages, and application heartbeats are distinct mechanisms. Do not assume a connection-layer PING always resets every HTTP body/proxy idle timeout.

## 13. Timeouts, buffering, and partial transfers

### 13.1. Request buffering

~~~nginx
proxy_request_buffering on;
~~~

When enabled, Nginx typically reads the request body before sending it to upstream. This can aid retries in some scenarios because the body was saved, yet **does not guarantee business-safe retries** if the backend already executed side effects.

When disabled:

~~~nginx
proxy_request_buffering off;
~~~

the request body is forwarded while being read. Once Nginx has sent part of the body to upstream, you cannot assume it can replay the entire body to another peer. Streaming uploads can last a long time while still remaining subject to their respective idle timeouts.

### 13.2. Response buffering

~~~nginx
proxy_buffering off;
~~~

For streaming, disabling response buffering delivers data to clients sooner. It also exposes truncated-body behavior when upstream stops sending for too long.

If 200 response headers were already sent and an upstream read timeout happens mid-body, the client may see **200 with an incomplete body**. Status cannot be changed to 504 after status 200 has already been emitted.

When buffering is enabled, Nginx can hold the response in buffers or temporary files before sending to the client. This changes timing and how much data reaches the client on failure, yet does not turn an idle timeout into a total deadline.

### 13.3. Slow upload and slow backend processing are two distinct waits

~~~text
Client --(upload body)--> Nginx --(send request)--> Backend
                                                   |
                                                   +-- business processing
                                                   |
Backend --(response)--> Nginx --(response)-------> Client
~~~

- Client stops sending body: check `client_body_timeout`.
- Nginx cannot write body to backend: check `proxy_send_timeout`.
- Backend received request yet stays silent before headers: check `proxy_read_timeout`.
- Client fails to receive response fast enough: check `send_timeout` and outer-hop timeouts.

Do not set all four timeouts to the same huge value "just to avoid errors"; identify the **exact direction and exact stage**.

## 14. Sample configurations for short APIs and long streams

### 14.1. Typical API with bounded processing time

~~~nginx
upstream api_pool {
    server 10.0.2.21:3000;
    server 10.0.2.22:3000;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 20s;

        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 3s;
    }
}
~~~

Numbers only illustrate a relatively short-response API; replace them using real SLOs and latencies. `proxy_read_timeout 20s` means Nginx refuses to wait on silent upstream reads beyond 20 seconds—**not** that the API has an exact 20-second deadline.

Total business deadlines must be enforced in the application/gateway/client per system contract. If the API includes transaction-creating POSTs, retries require idempotency and deduplication.

### 14.2. SSE endpoint with heartbeats

~~~nginx
location = /events {
    proxy_pass http://event_service;

    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_cache off;
    gzip off;

    proxy_read_timeout 75s;
    send_timeout 75s;
}
~~~

The backend should emit real heartbeats at an interval shorter than the shortest idle timeout across all layers. `send_timeout` protects the client-sending leg; if the browser stops reading the response for long enough, Nginx can still close the connection.

### 14.3. Large download to a slow client

~~~nginx
location /downloads/ {
    proxy_pass http://file_service;

    proxy_connect_timeout 5s;
    proxy_read_timeout 60s;
    send_timeout 30s;

    proxy_buffering on;
}
~~~

`proxy_read_timeout` controls upstream silent gaps; `send_timeout` controls intervals where Nginx cannot write to the client. A slow-reading client can fill buffers, create backpressure, and affect upstream reads. If a total download deadline is needed, enforce it in a layer managing sessions/transfers or the application.

### 14.4. Upload with size limit and idle timeouts

~~~nginx
location /upload/ {
    client_max_body_size 100m;
    client_body_timeout 30s;

    proxy_request_buffering on;
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 60s;

    proxy_pass http://upload_service;
}
~~~

`client_max_body_size` caps size, `client_body_timeout` protects against clients pausing body uploads too long, `proxy_send_timeout` protects writing requests to upstream, and `proxy_read_timeout` governs waiting for the response. None of the directives in this example automatically enforces a 2-minute total upload deadline.

## 15. Observing request and upstream timings in logs

Nginx can record timings via a log format:

~~~nginx
log_format timeout_trace
    'request="$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time"';

server {
    listen 8080;
    server_name timeout.lab.test;

    access_log /var/log/nginx/timeout-trace.log timeout_trace;
    error_log /var/log/nginx/timeout-error.log warn;

    location / {
        proxy_pass http://127.0.0.1:19081;
    }
}
~~~

Meaning:

| Variable | Use to understand | Do not misinterpret as |
| --- | --- | --- |
| `$request_time` | Request processing duration from Nginx reading the first client byte until logging after processing/sending response. | A timeout or total deadline enforced by Nginx. |
| `$upstream_connect_time` | Time spent establishing the upstream connection. | Backend business processing time. |
| `$upstream_header_time` | Time until receiving upstream response headers. | Time to finish downloading the whole body. |
| `$upstream_response_time` | Upstream response time as measured by the module. | Solely backend CPU processing time. |
| `$upstream_addr` | Upstream peer address contacted. | Always a single value if retries occurred. |
| `$upstream_status` | Status codes from upstream attempts if any. | Definitive proof of error origin from status alone. |

For SSE/WebSocket or long responses, access logs generally appear **only when the request finishes**. A large `$request_time` can reflect a long-lived connection rather than meaning the user waited that long for the first byte.

To measure true latency, use backend/client timestamps, trace IDs, and metrics for time to first byte (TTFB), inter-event/chunk intervals, and completion time. Request-level access logs do not replace per-event telemetry.

### Log reading examples

~~~text
request="GET /api/report HTTP/1.1" status=200 request_time=42.010
upstream_addr="10.0.2.21:3000" upstream_status="200"
connect_time="0.001" header_time="1.205" response_time="42.008"
~~~

This indicates Nginx connected quickly, received headers after roughly 1.2 seconds, and the entire upstream response spanned roughly 42 seconds. That **does not prove a 20-second timeout was ignored** if `proxy_read_timeout` is 20 seconds, because upstream could have sent data more frequently than every 20 seconds.

Conversely:

~~~text
status=504 request_time=20.003
upstream_addr="10.0.2.21:3000"
upstream_status="504"
~~~

Check the error log to know whether Nginx timed out before headers or a downstream gateway/backend actually returned 504. Never infer the error source solely from two 504 values.

## 16. Lab: a response longer than proxy_read_timeout that still succeeds

This lab uses a Node.js backend producing three response behaviors:

- `/lab/slow-headers`: waits long before sending response headers.
- `/lab/slow-body`: sends multiple chunks steadily, with total duration exceeding `proxy_read_timeout`.
- `/lab/idle-body`: sends headers and one chunk, then goes silent too long before the next chunk.

An Nginx on loopback proxies to the backend. The goal is comparing **wait gaps between reads** against **total duration**.

**Prerequisites:** Node.js and Nginx available on the lab machine; ports 19081 and 18080 free; permissions to create separate lab files and edit/reload Nginx config on the test machine. The commands below are learner instructions; this lesson creates no lab files outside the assigned Markdown/YAML files.

### 16.1. Node.js backend

Create `timeout-demo.js` in a practice directory:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/lab/quick") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("quick-response\n");
    return;
  }

  if (url.pathname === "/lab/slow-headers") {
    // Wait 8 seconds before sending response headers.
    const timer = setTimeout(() => {
      if (!res.destroyed) {
        res.writeHead(200, { "Content-Type": "text/plain" });
        res.end("headers-arrived-after-8-seconds\n");
      }
    }, 8000);

    res.on("close", () => clearTimeout(timer));
    return;
  }

  if (url.pathname === "/lab/slow-body") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("stream-start\n");

    let count = 0;
    const timer = setInterval(() => {
      if (res.destroyed) {
        clearInterval(timer);
        return;
      }

      count += 1;
      res.write("chunk-" + count + " at " + new Date().toISOString() + "\n");

      if (count === 6) {
        clearInterval(timer);
        res.end("stream-complete\n");
      }
    }, 2000);

    res.on("close", () => clearInterval(timer));
    return;
  }

  if (url.pathname === "/lab/idle-body") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("first-chunk\n");

    // 8-second pause exceeds 5-second proxy_read_timeout.
    const timer = setTimeout(() => {
      if (!res.destroyed) res.end("second-chunk\n");
    }, 8000);

    res.on("close", () => clearTimeout(timer));
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("not-found\n");
});

server.listen(19081, "127.0.0.1", () => {
  console.log("Timeout lab backend on 127.0.0.1:19081");
});
~~~

Run:

~~~bash
node timeout-demo.js
~~~

The backend is strictly for a loopback lab, without authentication, quotas, hardening, or production safeguards. When Nginx closes a connection due to timeout, Node receives socket close lifecycle events as expected and cleans up timers.

### 16.2. Nginx reverse proxy lab

Place the following config in a file included inside `http`:

~~~nginx
log_format timeout_lab
    'request="$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect="$upstream_connect_time" '
    'upstream_header="$upstream_header_time" '
    'upstream_response="$upstream_response_time"';

server {
    listen 127.0.0.1:18080;
    server_name timeout.lab.test;

    access_log /var/log/nginx/timeout-lab-access.log timeout_lab;
    error_log  /var/log/nginx/timeout-lab-error.log info;

    location /lab/ {
        proxy_pass http://127.0.0.1:19081;

        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 5s;

        # So the first chunk is visible before upstream goes silent.
        proxy_buffering off;
        gzip off;
    }
}
~~~

The file must be included inside the `http` context; do not nest another `http { ... }` if already included inside an HTTP block. The 2/5-second timeouts are solely to reproduce failures, not production recommendations.

### 16.3. Validating configuration and listeners

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Reload only if `nginx -t` succeeds. If Nginx is not running yet, start it; if inside a container without systemd, use the matching management command. Confirm Nginx listens on `127.0.0.1:18080` and Node listens on `127.0.0.1:19081`.

### 16.4. Testing the fast endpoint

~~~bash
curl -i --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/quick
~~~

Expect 200 and `quick-response`. This control test verifies the virtual host, location, upstream connection, and backend all work.

### 16.5. Testing waiting too long for headers

~~~bash
curl -i --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/slow-headers
~~~

Node waits 8 seconds before sending headers while `proxy_read_timeout` is 5 seconds. Nginx typically returns **504 Gateway Timeout** because it received no response headers within the allowed interval. The error log can show `upstream timed out ... while reading response header from upstream`.

Total time had not reached 8 seconds yet the idle gap exceeded 5 seconds; this is a silent-interval timeout.

### 16.6. Testing a 12-second response without timing out

~~~bash
curl -i -N --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/slow-body
~~~

The backend sends an initial chunk and then 6 chunks spaced 2 seconds apart. Total response lasts over 12 seconds while `proxy_read_timeout` is only 5 seconds.

Expected:

- Client receives HTTP 200.
- Chunks arrive roughly 2 seconds apart.
- Response finishes after more than 5 seconds.
- Nginx does not time out because upstream reads keep receiving data before the 5-second idle gap expires.

**This test directly proves** `proxy_read_timeout` is not a total deadline.

### 16.7. Testing a shorter client-imposed total deadline

~~~bash
curl -i -N --max-time 6 \
  --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/slow-body
~~~

This time curl sets a **6-second total transfer deadline**. Although upstream sends chunks steadily and Nginx never exceeds `proxy_read_timeout 5s` between reads, curl proactively stops when total transfer hits its limit.

The client may receive a 200 response and partial body before reporting a client-side timeout. Nginx/backend may observe the client closing the connection; Nginx access logs are typically written once the request ends.

**Distinction:** the timeout in the curl command is the client's deadline, not Nginx enforcing a total request deadline.

### 16.8. Testing an idle gap mid-response body

~~~bash
curl -i -N --resolve timeout.lab.test:18080:127.0.0.1 \
  http://timeout.lab.test:18080/lab/idle-body
~~~

The backend sends headers + `first-chunk` and then goes silent for 8 seconds. Because of `proxy_buffering off`, the client can see status 200 and the first chunk. After 5 seconds without reading new data, Nginx can close the connection before the backend sends `second-chunk`.

The result is usually **200 with an incomplete body**, or curl reports a transfer error depending on framing/version. Do not expect Nginx to replace a 200 response with 504 once headers have been sent.

### 16.9. Comparing logs after requests finish

~~~bash
sudo tail -n 80 /var/log/nginx/timeout-lab-access.log
sudo tail -n 80 /var/log/nginx/timeout-lab-error.log
~~~

Use `$request_time` to see actual duration; use `$upstream_header_time` to check time to headers; use `$upstream_response_time` and error logs to identify the ending stage.

Logs for `slow-body` may show `request_time` above 5 seconds with no errors; logs for `slow-headers` may be near 5 seconds followed by 504; logs for `idle-body` may show request 200 ending after body truncation. Exact numbers depend on scheduler, read/write timing, and version.

### 16.10. Restoring and cleaning up the lab

After finishing practice:

- Remove the test server block from included configs.
- Run `nginx -t` and reload the right instance.
- Stop the Node lab process.
- Remove lab certificates/logs/files if no longer needed per test-host policy.
- Confirm no test loopback listeners remain if stopped.

Do not leave a 5-second timeout in a production location simply because the lab worked.

## 17. Testing uploads and slow clients

The main lab focused on upstream responses to demonstrate idle timeouts, yet other directions should also be tested.

### 17.1. Slow client uploads

Configuration:

~~~nginx
location /upload/ {
    client_body_timeout 5s;
    proxy_request_buffering on;

    proxy_connect_timeout 2s;
    proxy_send_timeout 5s;

    proxy_pass http://upload_api;
}
~~~

If the client sends the body in multiple batches spaced under 5 seconds apart, total upload can exceed 5 seconds without violating the idle timeout. If the client stops sending mid-transfer for more than 5 seconds, Nginx can close the request.

You can generate a test file and use an upload rate-limiting tool, yet **limiting average speed is not the same as a silent pause**. To reproduce accurately, use a test client that sends part of the body, pauses beyond the threshold, and then resumes; do not use a `curl --limit-rate` command as proof that `client_body_timeout` triggered.

### 17.2. Upstream not reading request body

If the backend stops reading the request body, Nginx can experience backpressure writing the body to the upstream socket. When the interval between writes exceeds `proxy_send_timeout`, the request can fail. Test with a body large enough to fill buffers and a test backend designed not to read; a tiny request usually won't reproduce it because data fits in kernel socket buffers.

### 17.3. Client not reading response

`send_timeout` can close the connection if Nginx cannot write the response to the client within the configured interval. To reproduce, use a slow-receiving client or one that stops reading long enough, paired with a response large enough to backpressure Nginx. A 20-byte response over loopback finishes immediately and cannot demonstrate this behavior.

**Do not use ping or plain TCP connect checks to evaluate client response read speed.** This is a downstream data-flow issue.

## 18. Diagnosing by symptom

| Symptom | Timeout/layer to inspect | Check |
| --- | --- | --- |
| Nginx returns 504 after backend stays silent before headers | `proxy_read_timeout` | Error log shows `while reading response header`, backend trace. |
| 200 response begins then cuts off | `proxy_read_timeout` mid-body or upstream reset | Check last byte, buffering, error log, client output. |
| Upload request closed when client pauses | `client_body_timeout` | Client body send timestamps, body timeout config. |
| Backend receives incomplete body or Nginx logs upstream timeout | `proxy_send_timeout` | Backend read behavior, socket/backpressure, request buffering. |
| Nginx cannot connect to backend | `proxy_connect_timeout` | TCP routing, port, refusal vs. timeout, DNS. |
| Client downloads file slowly then disconnects | `send_timeout` or LB/client timeout | Client receive rate, downstream socket, response size. |
| API runs 90s yet succeeds with `proxy_read_timeout 30s` | Can be completely valid if data arrives steadily | Measure gaps between bytes/chunks, not only total duration. |
| Request dies at exactly 60s even while backend keeps sending | Likely hard lifetime/idle timeout at another LB/CDN/client | Compare per-hop logs and connection timestamps. |
| SSE/WebSocket drops when idle | Idle timeout of one of the hops | Real heartbeats, buffering, shortest timeout. |
| Curl stops after 6s while Nginx timeout is 30s | Client total deadline | Check `curl --max-time` and client logs. |
| Request cut off after Nginx reload | Worker shutdown/drain policy | Graceful reload, long-lived connections, worker shutdown timeout. |
| Very large `$request_time` in logs | Only shows request lived long | Separate TTFB, inter-chunk intervals, upstream timings, client send. |

### 18.1. Distinguishing failures before vs. after response headers

| Error log/scenario | Response client may see | Why |
| --- | --- | --- |
| Timeout during connect or reading headers, nothing sent to client yet | Usually 502/504 if not retried | Nginx can construct a new error response. |
| Upstream returns valid HTTP 503 | 503 from upstream, unless intercepted/retried | Nginx already received a valid status line. |
| Timeout after sending response headers/body | Status already sent (e.g., 200), body may be truncated | Cannot change status mid-HTTP response. |
| Client closes connection before response finishes | Access log may show 499 | Client abort, not necessarily upstream timeout. |

### 18.2. 499 is not automatically an upstream error

Nginx can log `499` when the client closes the request before Nginx completes the response. With SSE or WebSocket, a user closing a browser tab can be normal behavior. With short APIs, 499 can point to a timeout in the browser, SDK, or an LB in front of Nginx.

Combine:

- `$request_time`.
- `$upstream_addr` and `$upstream_status`.
- Client/LB/CDN logs.
- Backend disconnect/cancellation logs.
- Reconnect frequency and open connection counts.

Do not change `proxy_read_timeout` just because you see 499 if the client was the side closing the connection first.

## 19. Graceful reload and long-lived connections

When reloading Nginx, the master process spawns new workers with the new config while old workers enter graceful shutdown. Open connections like SSE, WebSocket, long polling, or large downloads can keep old workers alive longer than normal requests.

`worker_shutdown_timeout` can limit how long old workers are allowed to gracefully shut down before Nginx attempts to close remaining connections (where directive/version and context apply). It is **not a total timeout applied to every request during normal operation**.

A deployment plan should consider:

1. Do clients automatically reconnect?
2. Does SSE support `Last-Event-ID` and replay/snapshots?
3. Does WebSocket handle reconnect/re-auth and session recovery?
4. Do gRPC clients retry/resume per RPC semantics?
5. Can the backend drain new connections and finish old ones?
6. Which streams would a hard shutdown timeout interrupt?
7. Does the new Nginx have routes, certificates, and upstreams ready?

Do not set `worker_shutdown_timeout` too low if the service relies on long-lived connections without recovery; nor let old workers linger indefinitely without resource monitoring.

## 20. Principles for consistent timeout design

### 20.1. Start from business goals

Determine:

- How fast must the API respond for the client to find it useful?
- Is the backend allowed to run longer as long as progress continues?
- What upload/download sizes and speeds are expected?
- How long can a stream stay idle with no events?
- What hard deadlines/idle timeouts exist on clients and external LBs?
- On timeout, can backend work be safely canceled?

Only then choose per-stage timeouts.

### 20.2. Example for a bounded API request

An illustrative design:

~~~text
Application processing deadline:       18s
Nginx proxy_read_timeout (idle):         22s
External load balancer total deadline:  25s
Client total deadline:                  28s
~~~

These numbers are **examples only**. The idea is letting the application stop and return a result before outer layers expire; giving Nginx an idle timeout wide enough not to cut valid responses over a brief backend pause; and giving the client time to receive the final error/result.

If the backend emits bytes periodically for 2 minutes, `proxy_read_timeout 22s` will still let the stream live past 22s. If a hard 18s deadline is required, the application/gateway must enforce it; do not infer from the sequence above that Nginx enforces a 22s total cap.

### 20.3. Example for a long stream

~~~text
Heartbeat interval:                    15s
Nginx proxy_read_timeout:               60s
External proxy idle timeout:            90s
Client idle policy:                     suited to stream
Stream hard lifetime:                   4h (application-managed)
~~~

Heartbeats should be markedly shorter than the shortest idle timeout across hops and must actually traverse the network. A 4-hour hard lifetime is a separate policy; upon expiry, the application can close the stream intentionally and let the client reconnect.

### 20.4. Avoiding retry storms

When an upstream is overloaded, overly large timeouts retain many simultaneous requests; overly broad retries multiply requests to surviving backends. One request trying A, B, and then C consumes extra connections and capacity.

Measures:

- Limit `proxy_next_upstream_tries`.
- Set `proxy_next_upstream_timeout` to fit the retry window.
- Do not blindly retry every 5xx/429 status.
- Use deadlines/cancellation in applications and clients.
- Enforce rate limiting/backpressure and capacity planning.
- Monitor active connections, queues, response times, and retry counts.
- Preserve idempotency for write operations.

### 20.5. Small timeouts do not mean fast responses

A 1-second timeout can trigger bursts of 504s when the backend normally needs 1.5 seconds. A 10-minute timeout can hide a hung dependency and tie up resources long. Pick timeouts from latency distributions, SLOs, networks, and business needs; verify p95/p99 and high-load behavior rather than picking arbitrary numbers.

## 21. Checklist before changing timeouts

1. Determine whether the request is timing out on **client → Nginx**, **Nginx → upstream**, or **Nginx → client**.
2. Identify the corresponding directive: header/body/connect/send/read/send-to-client.
3. Distinguish silent gaps between I/O from total duration/hard lifetimes.
4. Check request and response buffering; streaming changes I/O timing.
5. Cross-reference stage-specific error logs, `$request_time`, and `$upstream_*` variables.
6. Inventory timeouts across client, CDN, LB, ingress, service mesh, and application.
7. For SSE/WebSocket/gRPC, design protocol-appropriate heartbeats and reconnect/replay.
8. For large uploads/downloads, inspect size, speed, backpressure, and temporary files.
9. Enforce deadlines in layers that understand the work; do not substitute idle timeouts for total deadlines.
10. Evaluate impacts on connection counts, memory, workers, backend concurrency, and retry storms.
11. Test fast cases, slow-progressing cases, pre-header silence, mid-body silence, and client aborts.
12. Run `nginx -t` before reload, test in a suitable environment, and monitor after rollout.

~~~mermaid
flowchart TD
    A["Request stalls or is cut off"] --> B{"Who is waiting for data?"}
    B -->|"Nginx waits on client"| C["client_header_timeout /\nclient_body_timeout"]
    B -->|"Nginx waits on upstream"| D{"Which stage?"}
    B -->|"Nginx sends to client"| E["send_timeout"]
    D -->|"Connect"| F["proxy_connect_timeout"]
    D -->|"Write request"| G["proxy_send_timeout"]
    D -->|"Read response"| H["proxy_read_timeout"]
    C --> I["Measure silent intervals and buffering"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Need total duration cap?"}
    J -->|"Yes"| K["Application / client / gateway deadline"]
    J -->|"No"| L["Pick appropriate idle timeouts and heartbeats"]
~~~

## 22. Self-check questions

**Q1.** Does `proxy_read_timeout 30s` force responses to finish within 30 seconds?

**Q2.** A backend sends a chunk every 10 seconds for 2 minutes, with `proxy_read_timeout` at 30 seconds. Why can the request finish?

**Q3.** A backend sends headers + first chunk, then goes silent for 40 seconds with `proxy_read_timeout 30s`. Why might the client see 200 with a truncated body instead of 504?

**Q4.** What stage does `proxy_connect_timeout` measure? Does it limit how long the backend runs SQL after connecting successfully?

**Q5.** Does `proxy_send_timeout` mean uploading the entire body must finish within the configured value?

**Q6.** A client stops sending the request body mid-upload. Which directive should you inspect?

**Q7.** Nginx receives responses steadily from the backend, yet the client fails to read data. Which timeout should you inspect?

**Q8.** Will `keepalive_timeout` close an active SSE response after the configured duration?

**Q9.** Is `proxy_next_upstream_timeout` a total request deadline?

**Q10.** How does `curl --max-time 6` differ from `proxy_read_timeout 6s`?

**Q11.** Why does `client_max_body_size` not solve overly slow client uploads?

**Q12.** How can disabling `proxy_request_buffering` affect upload retries?

**Q13.** Why does TCP keepalive not replace SSE/WebSocket heartbeats?

**Q14.** A request logs `$request_time=120s` with `proxy_read_timeout=30s`. Can you conclude Nginx is misconfigured?

**Q15.** Why do SSE access logs usually appear only when the stream ends?

**Q16.** When a client hits its total deadline and closes the socket, is the backend guaranteed to automatically cancel its database query?

**Q17.** Why can a huge timeout make an overload incident worse?

**Q18.** For an API needing a 20-second business deadline, which layer should enforce the deadline?

### Reference answers

1. No. It is the wait interval between successive read operations from upstream.
2. The 10-second pause is under 30 seconds, so the idle read timeout is never violated despite a 2-minute total response.
3. Nginx already sent status/headers 200; when upstream goes silent too long, the body may truncate, yet the status cannot be changed mid-response.
4. Establishing the connection to upstream; it does not limit business processing after connecting.
5. No. It measures the wait interval between request writes to upstream, not total upload time.
6. `client_body_timeout`, because Nginx is waiting for the body from the client.
7. `send_timeout`, along with backpressure, buffers, and client read speed.
8. No. It applies primarily to idle client keep-alive connections between requests.
9. No. It limits the window for switching requests to another peer, not the entire request.
10. `curl --max-time` caps total client-side transfer; `proxy_read_timeout` caps silent gaps between upstream reads at Nginx.
11. `client_max_body_size` caps size, not transfer time or speed.
12. Once the body has partially streamed to upstream, Nginx cannot assume it can replay the full body to another peer.
13. Network-layer TCP keepalive does not replace application-layer heartbeat/ping bytes expected by proxies.
14. No. Upstream can send data more frequently than every 30 seconds, making a 120-second total duration completely valid.
15. The request remains open; Nginx normally writes access logs once the request completes.
16. No. The backend must handle cancellation/disconnect and cancel dependency work explicitly.
17. Hung requests retain connections, memory, and worker/backend capacity, growing queues and overload.
18. In the application or a gateway/client that understands business deadlines; Nginx still uses idle timeouts to protect I/O legs.

**Conclusion:** before raising a timeout, identify **who Nginx is waiting on, in which direction, and at which I/O stage**. `proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`, `client_body_timeout`, and `send_timeout` primarily guard I/O wait intervals; `keepalive_timeout` manages idle client connections; `proxy_next_upstream_timeout` caps retry windows. If the requirement is "the entire business operation must complete within N seconds," enforce the deadline in the right application/client/gateway layer, then coordinate idle timeouts, heartbeats, buffering, retries, and logging so the system both detects hung connections and serves valid long requests.
