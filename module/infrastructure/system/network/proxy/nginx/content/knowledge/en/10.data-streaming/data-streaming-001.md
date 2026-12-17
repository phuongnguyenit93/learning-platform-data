# Request Body and Response Body Processing Flow Through Nginx Reverse Proxy

## 1. When a Request Passes Through Nginx, How Does Data Move?

Imagine a user uploading a 500 MiB video to an application through Nginx. The client sends an HTTP request with a **request body** containing the video data. The backend reads the body, processes it, and returns JSON with a **response body** describing the result. In another task, the backend may return partial responses continuously, such as progress notifications over Server-Sent Events (SSE).

Placing Nginx in front of a backend does not just add a routing point. Nginx becomes an intermediary for **two data streams moving in opposite directions**:

1. **Request body:** client → Nginx → backend.
2. **Response body:** backend → Nginx → client.

Nginx can forward data incrementally as it arrives or **buffer** it into memory/temporary files before continuing. Therefore, the backend, client, and filesystem can experience very different loads even when the URL, HTTP status, and final content remain unchanged.

In the **NETWORK_PROXY_NGINX** module, understanding this mechanism helps configure web servers and reverse proxies safely for uploads, downloads, APIs, caching, WebSocket, gRPC, TLS/HTTPS, rate limiting, logging, and troubleshooting errors in front of the backend.

**Objectives:** after this lesson, learners can explain the body's path in both directions, distinguish `proxy_request_buffering` and `proxy_buffering`, choose configurations for large uploads and SSE, predict the impact of slow clients, timeouts, and temporary files, and verify behavior on Nginx and the backend.

## 2. Distinguishing Headers, Bodies, and Connection Hops

An HTTP request has a **request line or pseudo-headers**, headers, and optionally a body. A body is commonly present in POST/PUT/PATCH, but the HTTP method does not by itself determine whether a request has a body. A response has a status, headers, and optionally a body.

Example request:

~~~http
POST /api/files HTTP/1.1
Host: app.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[1 MiB of binary data]
~~~

Example response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":"file-42","status":"stored"}
~~~

The HTTP examples above are conceptual diagrams for understanding, not files that can be sent directly by copying the literal string `[1 MiB ...]`.

### Two Connections, Not One Transparent Pipe

~~~mermaid
flowchart LR
    C["Client"] -->|"Request headers + body"| N["Nginx reverse proxy"]
    N -->|"Request upstream"| B["Backend application"]
    B -->|"Response headers + body"| N
    N -->|"Response client"| C
    N --- M["RAM buffers / temporary files (when used)"]
~~~

Nginx manages the client → Nginx connection and the Nginx → backend connection. The two hops can use different HTTP versions, TCP connections, and timeout configurations. HTTPS on the client hop does not automatically mean the connection to the backend also uses HTTPS.

**Do not confuse the following concepts:**

| Concept | Meaning | Not synonymous with |
| --- | --- | --- |
| Request buffering | Holding/reading the request body at Nginx before or while sending upstream | Response buffering |
| Response buffering | Holding one or multiple parts of the response from upstream before sending to the client | Caching |
| Streaming | Forwarding incrementally as data is received | Requiring one TCP packet per write from the application |
| HTTP chunked transfer encoding | A way to frame the body in HTTP/1.1 when the length is not known in advance | Disabling Nginx buffering |
| HTTP/2 DATA frames | A way to transmit bodies in HTTP/2 | HTTP/1.1's `Transfer-Encoding: chunked` mechanism |
| Cache | Storing responses to serve subsequent requests according to policy | Temporary buffers for the current request/response |
| `sendfile` | An optimization mechanism for sending files from the filesystem in certain cases | Automatically replacing all proxy body handling |

A response can use chunked encoding **while still being buffered by Nginx**. Conversely, a response with `Content-Length` can still be forwarded incrementally. To know whether buffering is enabled, you must read the directives and observe behavior, not just look at headers.

## 3. Default Request Body Flow: Client to Upstream

### 3.1. `proxy_request_buffering on`

For HTTP proxying, `proxy_request_buffering` defaults to `on` on Nginx versions that support this directive. In principle, Nginx **reads the entire request body from the client before starting to send that body to the upstream**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: Request headers
    C->>N: Body part 1
    C->>N: Body part 2
    Note over N: Buffer body in RAM/temp file if needed
    C->>N: Final body part
    N->>B: Request headers + body
    B-->>N: Response
    N-->>C: Response
~~~

Advantages:

- The backend does not need to hold a connection receiving the body from a slow Internet client for the entire upload duration.
- Nginx can absorb uneven upload speeds and send the body to the backend faster if the internal network is fast.
- It can be advantageous for scenarios where another backend needs to be tried before the body has been transmitted to the upstream, though actual retries remain constrained by method, request state, and Nginx policy.

Disadvantages:

- Large request bodies can consume memory and **temporary files** on the Nginx host.
- The backend typically starts receiving the body later, adding time before the application can process individual chunks.
- A slow disk, full disk, or incorrect temporary file permissions can cause uploads to fail right at the proxy layer.

**Subtle point:** `proxy_request_buffering on` does not mean the entire body always stays in RAM. Nginx uses memory buffers and can write to a temporary file when the body exceeds what fits in the appropriate buffers.

### 3.2. `proxy_request_buffering off`

~~~nginx
location /api/upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:8080;
}
~~~

In this mode, Nginx **does not try to read the complete request body before starting to send it to the backend**. As data arrives from the client, Nginx can forward it incrementally to the upstream. This is useful if the backend supports streaming body reads, needs early processing, or if the client sends very large files.

However:

- The backend must hold the connection for the duration of the client upload; very slow clients can increase the number of open connections and resources on the backend.
- Once Nginx has started sending the request body to a backend, that request **cannot simply be forwarded to another backend** if the upstream encounters an error. Retry capability must be considered.
- It does not guarantee every byte passes straight through without RAM or latency; TLS, HTTP framing, socket buffers, and filters still exist.
- When the original request uses HTTP/1.1 **chunked transfer encoding**, Nginx has specific handling conditions: if the upstream proxy protocol does not meet the requirements, the body may still be buffered even when the directive is `off`. Explicitly declaring `proxy_http_version 1.1;` is a useful practice for HTTP/1.1 streaming request scenarios.

**Request streaming is only truly meaningful when the backend is capable of reading the body as a stream.** If the backend framework itself reads the entire body into RAM before processing, we have merely shifted the pressure point from Nginx to the application.

## 4. Response Body Flow: Upstream to Client

### 4.1. `proxy_buffering on`

For normal HTTP proxying, `proxy_buffering` defaults to `on`. Nginx tries to read the response from the backend as soon as possible, holding the data in configured buffers and, when needed, writing part of it to temporary files.

~~~mermaid
sequenceDiagram
    participant B as Fast backend
    participant N as Nginx buffer
    participant C as Slow client
    B-->>N: Response headers
    B-->>N: Body part 1
    B-->>N: Body part 2
    Note over N: RAM buffers; may write temp file
    N-->>C: Deliver gradually at client speed
    B-->>N: Remaining body
    N-->>C: Deliver remaining received data
~~~

The main effect is **decoupling the backend's speed from the client's reading speed**. The backend can finish sending the response and free resources while Nginx continues delivering data to the slow client.

Downsides:

- Consumes RAM for concurrent responses.
- May use disk if the response is larger than the buffers and temporary file writing is enabled.
- Small chunks emitted by the application may arrive at the client later, which harms SSE or responses requiring immediate updates.

### 4.2. `proxy_buffering off`

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_pass http://127.0.0.1:8080;
}
~~~

When buffering is turned off, Nginx forwards the response to the client as data arrives from the backend, instead of proactively reading the entire response into large response buffers. It still uses the memory regions needed to receive, parse, and send data; **`off` does not mean zero-buffer or zero-copy**.

Characteristics:

- Can reduce latency between when the backend produces a body part and when the client receives it.
- Useful for SSE, certain chunked responses, or endpoints that need sequential data delivery.
- If the client reads slowly, backpressure can propagate from client → Nginx → backend; the upstream connection may have to stay open longer.
- Do not enable `off` for every route just because the word "streaming" sounds faster. For normal responses and slow clients, `on` buffering can help release backend connections earlier.

### 4.3. Two Independent Body Buffering Settings

| `proxy_request_buffering` | `proxy_buffering` | Primary behavior |
| --- | --- | --- |
| `on` | `on` | Buffers request before sending to backend; reads/buffers response to decouple backend from slow clients |
| `off` | `on` | Can forward request body incrementally; response is still buffered |
| `on` | `off` | Request is buffered; response can stream incrementally to client |
| `off` | `off` | Both directions prioritize incremental forwarding; backend is more sensitive to slow clients |

No combination is always best. You must choose based on **data type, latency requirements, connection scale, client speed, backend capability, and proxy resources**.

## 5. Memory, Temporary Files, and Resource Pressure

### 5.1. Commonly Used Directives

| Directive | Processing direction | Practical meaning |
| --- | --- | --- |
| `client_max_body_size` | Client → Nginx | Limits request body size; exceeding the threshold can return HTTP 413 |
| `client_body_buffer_size` | Client → Nginx | Size of the buffer used when reading the request body |
| `client_body_temp_path` | Client → Nginx | Location to store temporary files for request bodies when needed |
| `proxy_request_buffering` | Nginx → backend | Chooses whether to read the entire request body first or forward as received |
| `proxy_buffering` | Backend → Nginx → client | Chooses response reading/buffering mode |
| `proxy_buffer_size` | Backend → Nginx | Size of the region reading the first part of the response, usually containing response headers |
| `proxy_buffers` | Backend → Nginx | Number/size of buffers for the response |
| `proxy_busy_buffers_size` | Backend → client | Limits the portion of buffers busy sending while buffering is on |
| `proxy_temp_path` | Backend → Nginx | Directory for temporary files holding responses when needed |
| `proxy_max_temp_file_size` | Backend → Nginx | Limits the response temporary file size in applicable cases |

These values are not a direct way to cap total RAM/disk across all active requests. There are also worker counts, connection counts, caches, filesystems, TLS buffers, and other modules.

### 5.2. Example of Controlling Large Uploads

~~~nginx
# This snippet goes inside the HTTP server of a test system.
location /api/upload/ {
    client_max_body_size 200m;
    client_body_buffer_size 128k;

    proxy_request_buffering on;
    proxy_connect_timeout 5s;
    proxy_send_timeout 120s;
    proxy_read_timeout 120s;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:8080;
}
~~~

The snippet above prioritizes **Nginx receiving and buffering the body before forwarding to the backend**. For a 150 MiB file, you cannot conclude Nginx holds 150 MiB in RAM just because the body is under `client_max_body_size`. Nginx may write the body to a temporary file; you must provision disk space and write permissions.

`client_max_body_size 200m` is a limit at the proxy, not a guarantee that the application accepts a 200 MiB body: the backend, framework, and storage may still enforce lower thresholds. With certain clients, Nginx can reject early based on the declared length or while receiving data.

If you want to test streaming instead of buffering, you can change it separately:

~~~nginx
location /api/upload/ {
    client_max_body_size 200m;
    proxy_request_buffering off;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:8080;
}
~~~

These are **two mutually exclusive alternatives**; do not place two duplicate `location /api/upload/` blocks in the same virtual host. Test with a real backend to compare when the backend starts receiving the body, connection counts, and RAM/disk load.

### 5.3. Example of Response Buffering for Downloads

~~~nginx
location /downloads/ {
    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_temp_path /var/cache/nginx/proxy_temp;
    proxy_max_temp_file_size 256m;

    proxy_pass http://127.0.0.1:8080;
}
~~~

This example illustrates how to choose buffers and a temporary file directory, not standard parameters for every workload. The temporary directory must exist and be writable in the environment; you must measure memory, disk I/O, and concurrent traffic before applying to production.

`proxy_max_temp_file_size` limits the temporary file in applicable cases, **not the HTTP response size limit**: a larger download can still continue to be forwarded according to read/write progress and backpressure capability. For cached responses or other modules, buffering mechanisms may have separate conditions.

### 5.4. Temp Files Are Not the Same as Proxy Cache

Temporary files serve the **request or response currently being processed**. Proxy cache stores responses to serve other requests according to policy. A configuration with `proxy_buffering on` does not mean responses are automatically cached; caching requires `proxy_cache_path`, `proxy_cache`, and appropriate rules.

Conversely, when an endpoint contains cookies, tokens, account data, or personal resources, shared proxy cache should not be enabled indiscriminately. Protecting temporary content on disk also requires proper file permissions, cleanup policies, and storage security.

## 6. SSE: Response Streams That Must Reach the Client Early

**Server-Sent Events (SSE)** is a long-lived HTTP response, typically using `Content-Type: text/event-stream`, in which the backend sends multiple consecutive events to the client over a single response. Example:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: progress
data: {"percent":10}

event: progress
data: {"percent":30}

~~~

Blank lines separate events. In practice, the response stays open and may send heartbeats to maintain the connection.

If Nginx buffers the response in normal mode, many small events may only reach the client after the buffer accumulates enough data or when the backend ends the response. With SSE, that destroys near-real-time updates.

### 6.1. Nginx Configuration for an SSE Route

~~~nginx
# Placed inside an HTTP server.
location /events/ {
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 90s;

    proxy_pass http://127.0.0.1:8080;
}
~~~

Key points:

- `proxy_buffering off;` helps Nginx forward response parts to the client without proactively accumulating them into large response buffers.
- `proxy_cache off;` prevents using proxy cache on the event route, even if a parent level configures caching.
- `proxy_read_timeout 90s;` is the wait interval **between reads from the upstream**; if the backend sends no data for longer than this interval, Nginx may close the connection.
- The backend should send periodic heartbeats if the connection may remain idle for a long time. For example, in SSE, a comment line starting with `:` and ending with a blank line can serve as a heartbeat.
- The backend needs to **flush** data after emitting an event. If a framework, middleware, gzip, CDN, or another upstream/downstream proxy still buffers, changing Nginx alone is not enough for events to arrive on time.

If Nginx sits behind multiple proxies, inspect each layer: there is no guarantee that one application write turns into exactly one TCP packet or an event immediately visible to the client.

### 6.2. The `X-Accel-Buffering` Header

The application can return a header controlling buffering in Nginx:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
X-Accel-Buffering: no
Cache-Control: no-cache
~~~

When Nginx processes this header according to normal behavior, `X-Accel-Buffering: no` asks to disable buffering for the corresponding response. This mechanism can be disabled if `proxy_ignore_headers` is configured to ignore `X-Accel-Buffering`; check the Nginx version/config in use.

Two management approaches can be used:

1. **At Nginx:** set `proxy_buffering off` for known SSE locations.
2. **At the backend:** return `X-Accel-Buffering: no` for specific streaming responses within a location that has mixed behavior.

If the application returns both normal JSON and SSE under different routes, configuring separate locations is easier to read and verify than disabling buffering across the entire API.

### 6.3. Distinguishing SSE from WebSocket and gRPC

| Traffic type | Characteristics | What to check in Nginx |
| --- | --- | --- |
| SSE | One HTTP response with multiple events from server to client | Response buffering, heartbeat, idle timeout, cache/filters |
| WebSocket | Upgraded connection, bidirectional exchange after handshake | `Upgrade`/`Connection`, timeouts, backend support; do not treat as an SSE response |
| gRPC streaming | Message streams over HTTP/2 and the gRPC protocol | `grpc_pass`, HTTP/2, timeouts/buffers per the gRPC module, application flow control |
| File download | Usually one finite response, potentially large | Slow clients, response buffers, temp files, range requests depending on app |

Do not mechanically apply `proxy_request_buffering` or `proxy_buffering` from the **HTTP proxy module** to `grpc_pass` as if all directives and behaviors were identical. The gRPC module has its own directives and rules.

## 7. Backpressure: When One Side Is Faster Than the Other

**Backpressure** occurs when a slow receiver causes the sender to slow down or wait. In a reverse proxy, backpressure can happen in both directions:

| Scenario | How can buffering help? | What if streaming directly? |
| --- | --- | --- |
| Slow client upload, fast backend processing | Nginx can receive the whole body before occupying backend resources | Backend holds the connection waiting for each chunk from the client |
| Fast backend response, slow client download | Nginx reads ahead and buffers to release the backend early | Backend may be slowed down by the slow-reading client |
| Backend emits SSE every 2 seconds, client needs immediate updates | Large buffering can delay events | Disabling response buffering can reduce latency |
| Many large concurrent uploads | Buffering reduces backend hold time but increases temp disk cost | Less storage demand at Nginx, but increases active connections at backend |

There is no free choice: shifting burden from Nginx RAM/disk to backend connections/resources is **an architectural trade-off**. When many clients send or wait slowly, connection limits, rate limits, timeouts, and worker counts must be designed appropriately at each layer.

### Classic Problem: A Very Slow Download Client

Suppose the backend generates a 50 MiB response in one second, but the client can only receive 100 KiB per second. If `proxy_buffering on`, Nginx can receive the response quickly and slowly send it to the client, at the cost of needing space to hold the data (RAM/temp files). If `proxy_buffering off`, Nginx may push backpressure back to the backend; the backend needs to hold the connection longer.

This is an explanatory model, not actual measured timing: HTTP/TCP flow control, OS buffers, temporary file limits, network capacity, and how the application writes the response all affect the outcome.

## 8. Timeouts Are Wait Intervals Between Operations, Not Total Time

When transferring a large body or long-lived response, many `408`, `502`, `504` errors or dropped connections originate from different wait thresholds.

| Directive | Hop | What it monitors |
| --- | --- | --- |
| `client_body_timeout` | Client → Nginx | Wait interval between reads of the request body from the client |
| `client_header_timeout` | Client → Nginx | Wait interval to receive request headers |
| `proxy_connect_timeout` | Nginx → backend | Duration allowed for establishing the upstream connection |
| `proxy_send_timeout` | Nginx → backend | Wait interval between two writes of the request to upstream |
| `proxy_read_timeout` | Backend → Nginx | Wait interval between two reads of the response from upstream |
| `send_timeout` | Nginx → client | Wait interval between writes of data to the client |

Timeouts are usually not total timers from when the request starts until it finishes. For example, an SSE stream lasting hours can work if the backend keeps emitting heartbeats before `proxy_read_timeout` expires. However, if the backend stays silent beyond the threshold, Nginx may close the connection even though the business session is still valid.

A large upload request can also encounter multiple independent issues:

- The client sends too slowly, exceeding `client_body_timeout`.
- Nginx has started sending the body upstream, but the upstream reads slowly, exceeding `proxy_send_timeout`.
- The backend finishes receiving the request, but takes too long between two response writes, exceeding `proxy_read_timeout`.
- The client stops reading the response, triggering `send_timeout`.

**Do not raise every timeout to one hour to fix all errors.** Identify which hop is slow and why—at the client, Nginx, network, or backend.

## 9. Reading Logs to Distinguish "Slow Upload" from "Slow Backend"

Nginx can record the time from request start to completion, upstream connection time, and response reception time. Example declaration in the `http` context:

~~~nginx
log_format body_flow
    '$remote_addr "$request" status=$status '
    'request_length=$request_length bytes_sent=$bytes_sent '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_connect=$upstream_connect_time '
    'upstream_header=$upstream_header_time '
    'upstream_response=$upstream_response_time';
~~~

In the HTTP `server`:

~~~nginx
access_log /var/log/nginx/body-flow.log body_flow;
~~~

| Variable | Meaning |
| --- | --- |
| `$request_length` | Request length as recorded by Nginx, including request line, headers, and body; not only the body |
| `$bytes_sent` | Total bytes sent to the client in the response per variable definition |
| `$request_time` | Total request processing time at Nginx |
| `$upstream_connect_time` | Time to establish a connection to the upstream |
| `$upstream_header_time` | Time until receiving response headers from the upstream |
| `$upstream_response_time` | Time receiving the response from the upstream as measured by Nginx |
| `$upstream_status` | Status code from the upstream when available |

Notes:

1. `$request_time` encompasses multiple phases; being larger than `$upstream_response_time` **does not automatically prove** the fault lies in the client upload.
2. When Nginx tries multiple backends or goes through multiple upstreams, upstream variables can have **multiple values**; do not read them as a single number.
3. Timing numbers alone cannot tell how much of the body was buffered. To be sure, log and measure on the backend: when headers arrive, when the first chunk is read, when the last chunk is received, and when the response is flushed.
4. Do not log the entire request body, authorization tokens, cookies, or sensitive content directly into diagnostic logs.

### How to Read a Scenario

Suppose an upload request takes 50 seconds at Nginx, while the backend reports only about 1 second of processing. With `proxy_request_buffering on`, the client may have spent a long time uploading the body to Nginx, after which Nginx sent it quickly to the backend. However, you must also check connections, waiting, temporary file writes, and how the application measures time before concluding.

Conversely, if each SSE event reaches the client after tens of seconds even though the backend flushes every second, check `proxy_buffering`, response headers, gzip/middleware, and intermediate proxies before adjusting `proxy_read_timeout`.

## 10. Hands-On Verification for Each Transfer Direction

### 10.1. Preparing the Lab Model

Assume:

- Nginx listens on `127.0.0.1:8088` with `server_name lab.example.test`.
- Backend listens via HTTP on `127.0.0.1:9000`.
- Backend has endpoint `POST /upload` that reads the body and logs timestamps of the first/last chunks.
- Backend has endpoint `GET /events` that emits SSE every two seconds.
- This is a test environment, not a production service.

In the `http` context, create the upstream:

~~~nginx
upstream lab_backend {
    server 127.0.0.1:9000;
}
~~~

In the same `http` context, declare an HTTP server:

~~~nginx
server {
    listen 127.0.0.1:8088;
    server_name lab.example.test;

    client_max_body_size 200m;
    client_body_timeout 30s;

    location /upload {
        proxy_request_buffering off;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_pass http://lab_backend;
    }

    location /events {
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 90s;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_pass http://lab_backend;
    }
}
~~~

This is a **conditional** configuration: the backend must provide the exact endpoints, the loopback network must work, and the configuration insertion point must be valid. If the main config already has `http { ... }`, place the `upstream` and `server` blocks inside that block—do not nest another `http`.

### 10.2. Testing the Request Body

With a test file available in the lab environment:

~~~bash
curl -i --http1.1 \
  --resolve lab.example.test:8088:127.0.0.1 \
  --data-binary @sample.bin \
  -H "Content-Type: application/octet-stream" \
  http://lab.example.test:8088/upload
~~~

Test once with `proxy_request_buffering off`, once with `on`, and record:

- When the client starts uploading.
- When the backend receives the first and last parts of the request body.
- Total request time and response status.
- Whether temporary files are created in the Nginx directory.
- Whether the backend holds the connection longer when the client is slow.

To simulate a slow upload in the lab, you can use `curl`'s transfer rate limit:

~~~bash
curl -i --http1.1 --limit-rate 100k \
  --resolve lab.example.test:8088:127.0.0.1 \
  --data-binary @sample.bin \
  http://lab.example.test:8088/upload
~~~

The `--limit-rate` flag limits the tool's transfer rate; it does not replace an accurate load generator. `sample.bin` is a test file prepared by the learner; avoid using real data containing sensitive information.

### 10.3. Testing the SSE Response

~~~bash
curl -i -N --http1.1 \
  --resolve lab.example.test:8088:127.0.0.1 \
  http://lab.example.test:8088/events
~~~

`-N` (`--no-buffer`) disables output buffering in `curl` itself; without it, terminal output may arrive late even when the proxy and backend sent it early.

Compare `proxy_buffering on` and `off`, recording when the backend flushes each event and when `curl` prints it. If there is no difference, that does not prove the directive has no effect: sufficiently large events, buffer conditions, response headers, or other filters/proxies can influence the result.

**Verification sequence when changing configuration:**

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` shows the version and build options; `nginx -t` checks the configuration; `nginx -T` prints the included configuration, which may contain internal details so protect its output. The example commands use the default binary/config: if the lab runs with a custom prefix or config file, pass the appropriate `-p` and `-c` options when checking—do not accidentally check the production instance.

Only reload the test service after `nginx -t` succeeds and you are certain you are targeting the right process. You do not need to run a real Nginx instance to complete paper exercises on buffering theory.

## 11. Upload, Download, SSE, WebSocket: Deliberate Configuration Choices

| Workload | Starting consideration | Why |
| --- | --- | --- |
| Small JSON forms/APIs | Default HTTP proxy request/response buffering | Simple, helps decouple slow clients from the backend |
| Large file upload, backend processes only after receiving everything | Can keep request buffering `on` if temp disk resources suffice | Backend is not held by slow clients |
| Large file upload, backend processes incrementally by chunk | Consider `proxy_request_buffering off` and an appropriate upstream protocol | Reduces wait time before backend processing, trading off backpressure |
| Large downloads, many slow clients | Consider response buffering `on` and RAM/disk capacity | Backend can send quickly and release connections |
| SSE / incremental event data | Usually disable response buffering and proxy cache for that route | Events have a chance to reach clients early |
| WebSocket | Use separate upgrade and timeout configuration | WebSocket after handshake is not a regular HTTP response body |
| gRPC streaming | Use `grpc_pass` and gRPC module settings | HTTP/2 and message framing have their own mechanisms |
| Private endpoints with per-user responses | Restrict shared cache; protect temp/logs | Prevents data leakage across sessions |

**Disabling buffers does not equate to increasing throughput.** It primarily changes **when data is transferred**, where memory/disk burden sits, and the impact of slow clients on the backend. Selection should be based on p95/p99 measurements, concurrent connections, time to first byte/event, and host resources.

## 12. Common Errors and How to Analyze Them

| Symptom | Possibilities to check | Diagnostic step |
| --- | --- | --- |
| Upload returns `413` | `client_max_body_size` at Nginx or another limit | Check effective server/location; check body size and backend limits |
| Nginx log shows temp file write error | Disk full, missing permissions, wrong temp path | Check error log messages, mounts, permissions, and disk usage |
| Large uploads leave many hung backend connections | Request streaming from slow clients | Check `proxy_request_buffering`, body read duration, and limits |
| Good upload speed, but backend starts receiving very late | Request buffering `on` or another layer buffering | Measure when backend receives first chunk; check temp files and framework |
| SSE delivers many events at once | Response buffering in Nginx, app, or another proxy | Check `proxy_buffering`, `X-Accel-Buffering`, flush, gzip, and `curl -N` |
| SSE drops after idle period | `proxy_read_timeout` or idle timeout at another layer | Send heartbeats, inspect timeouts at each hop |
| Slow downloads consume high disk | Response buffer/temp files when clients are slow | Check `proxy_temp_path`, buffer settings, and client counts |
| Streaming downloads increase backend connection time | `proxy_buffering off` and slow clients | Measure connection count and upstream response time |
| Upload gets `502/504` | Backend closed early, didn't read body, connection, or timeout | Check error log, app log, and inter-operation timeouts |
| Nginx reports `499` in access log | Client closed the connection early | Check client timeout/request cancellation, speed, and server-side work |
| One upload request processed twice | Retry at client/proxy or non-idempotent app | Check request ID, retry policy, and idempotency key in the app |

### Limits of Retry with Streaming

If Nginx has already forwarded part of the request body to a backend, switching to another backend is not as simple as resending headers; you must consider whether the body can still be replayed, whether business logic already caused side effects, and the `proxy_next_upstream` policy. Do not blindly enable retries for order-creating POSTs or uploads with side effects. The application needs idempotency or state control mechanisms if an operation must execute only once.

### Client Disconnecting Mid-Flight

A client may cancel an upload or close a tab while downloading. Nginx usually cannot send a complete response to a client that has closed the connection. Mechanisms such as `proxy_ignore_client_abort` can change whether Nginx continues holding the upstream connection in certain cases, but that is not the default choice for every route. Decide based on task nature, resource protection, and the application's ability to finish or cancel work.

## 13. Applied Exercises

### Exercise 1 — Choosing the Buffering Direction

Consider three scenarios:

1. An API receives 80 MiB files from mobile clients; the backend only starts parsing after receiving the full file.
2. A service returns progress events every second in a continuously open response.
3. The backend returns a 200 MiB file very quickly, but many clients download over slow links.

**Suggested answers:**

- (1) Request buffering `on` may be appropriate to protect the backend from slow uploads; size temp file capacity and body limits.
- (2) Response buffering `off` is usually more suitable for SSE, combined with `proxy_read_timeout`, heartbeats, and removing buffering/caching at relevant layers.
- (3) Response buffering `on` can reduce how long backend connections are held; monitor RAM/disk as client counts grow.

### Exercise 2 — Explaining a Slow Flow

A client upload request takes 70 seconds. Nginx logs `request_time` around 71 seconds; the application takes only 0.8 seconds from starting to receive the body until returning the response. Can you conclude with certainty that the backend is very fast and everything else is solely due to the client network?

**Answer:** not enough evidence. With `proxy_request_buffering on`, Nginx may have buffered the body before the backend started receiving it. However, time can also come from temp file writes, upstream waiting, waiting to deliver the response to the client, or how the application logs/measures time. You must cross-check `upstream_connect_time`, `upstream_response_time`, backend traces, and body reception timestamps to isolate the phases.

### Exercise 3 — Reading Config and Predicting Behavior

Suppose three locations sit inside the same HTTP server:

~~~nginx
location /api/upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://backend;
}

location /api/report/ {
    proxy_buffering on;
    proxy_pass http://backend;
}

location /api/events/ {
    proxy_buffering off;
    proxy_read_timeout 90s;
    proxy_pass http://backend;
}
~~~

Answer:

1. Which location allows Nginx to start forwarding the request body to the backend while the client is still sending?
2. Which location proactively buffers the response to reduce backend dependency on client reading speed?
3. Which location is most suitable as a starting point for SSE?
4. If Nginx also has `proxy_buffering on` at the `http` level, does `proxy_buffering off` in the events location take effect?

**Answers:** (1) `/api/upload/` (under appropriate protocol and client conditions); (2) `/api/report/`; (3) `/api/events/`; (4) yes, for this inheritable directive, the location-level setting overrides the parent-level value. However, another proxy or module may still buffer, so actual behavior must be tested.

### Exercise 4 — Designing an SSE Test

The backend sends an event at seconds 0, 2, 4, and 6 and keeps the response open. A tester uses `curl -N` against Nginx but only sees all four events when the connection closes.

**What to check:** does the backend flush after each event? Does the response have `Content-Type: text/event-stream` and `X-Accel-Buffering: no`, or is the route configured with `proxy_buffering off`? Is any proxy/CDN or compression middleware buffering? Is Nginx reading the exact config file that was just edited? Only after checking these factors should you tune buffers or timeouts.

## 14. Operational Principles to Remember

1. **Request body and response body are two independent directions.** `proxy_request_buffering` and `proxy_buffering` control two different behaviors.
2. **Buffering decouples speeds between both sides**, but has RAM/disk costs and can add latency to incrementally emitted content.
3. **Streaming forwards data early**, but exposes the backend more directly to slow clients and limits retry opportunities after the body has been sent.
4. **SSE requires the whole chain to genuinely stream:** the application flushes, Nginx/proxies do not buffer unintentionally, and appropriate heartbeats and timeouts are in place.
5. **Chunked encoding and HTTP/2 framing do not prove buffering is off.** Transport protocol, proxy module, and how the application generates data are separate factors.
6. **Verify at each hop:** effective config, backend first/last chunk timestamps, Nginx logs, client speed, memory/disk, and status codes.

When changing an endpoint from small-body transfers to hundreds-of-MiB uploads or long-lived streaming responses, the right question is not merely "does Nginx proxy it?" but **who holds the data, for how long, using which resources, who absorbs backpressure when the other side is slow, and what happens if the connection drops mid-flight**. Answering those five questions is the foundation for operating a reliable reverse proxy and preserving correct application behavior.
