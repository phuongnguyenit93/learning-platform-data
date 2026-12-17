# Streaming Content and Its Impact on When Clients Receive Data

A backend sends progress updates every second, yet the user sees all five messages appear at once after the job finishes. The backend logs "sent incrementally"; the connection did not error; Nginx returned HTTP 200. So where was the data held?

To answer, you must distinguish **the application producing data**, **each proxy receiving and forwarding bytes**, **the transport protocol on each hop**, and **how the client reads/displays**. In Nginx, `proxy_buffering` is a major factor, yet turning buffering off still **does not guarantee** every application `write()` call immediately turns into a visible notification in the browser.

This lesson belongs to the **Data Streaming** chapter of the `NETWORK_PROXY_NGINX` module. The module focuses on practicing Nginx as a web server and reverse proxy via virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, while extending to caching, WebSocket, gRPC, access control, traffic limiting, logging, and troubleshooting. This lesson focuses on **response streaming** and **when the client actually receives data**.

After this lesson, you can:

- Explain the differences among **streaming**, **buffering**, **chunking**, and **flushing**.
- Distinguish arrival times of the **first byte**, **first message**, subsequent parts, and **response completion**.
- Understand `proxy_buffering on/off`, `X-Accel-Buffering`, buffers/temp files, and why their effects vary across endpoints.
- Distinguish `proxy_buffering` for **responses** from `proxy_request_buffering` for **request uploads**.
- Configure and test SSE, text data streams, and progress-update APIs behind Nginx.
- Recognize the effects of HTTP/1.1 chunked, HTTP/2, compression, caching, multiple proxies, backpressure, and timeouts.
- Measure, observe, and select appropriate settings without disabling buffering indiscriminately across the entire system.

## 1. What Is Streaming Really?

With a standard response, the backend may build the full JSON before sending:

```text
t=0s   Receive request
t=1s   Compute part
t=2s   Compute more
t=3s   Finish building JSON
t=3s   Send full body
t=3s+  Client reads result
```

With **response streaming**, the backend actively emits partial data while still processing:

```text
t=0s   Receive request
t=0s   Send response headers
t=1s   Send "processed 20%"
t=2s   Send "processed 40%"
t=3s   Send "processed 60%"
t=4s   Send "processed 80%"
t=5s   Send "complete", end response
```

The goal of streaming is that the client can **consume data early**, rather than waiting for the body to finish. Common examples:

| Case | Data emitted incrementally | Benefit when client receives on time |
| --- | --- | --- |
| Server-Sent Events (SSE) | `data: ...` events | Near-real-time display of progress, status, notifications |
| NDJSON / JSON Lines | Each line is a complete JSON object | Process records incrementally without waiting for the entire dataset |
| Long text generation | Ready text segments or tokens | Users see the answer appear progressively |
| Large data exports | Byte blocks of a file | Start downloading early, reduce RAM needed to hold the entire dataset |
| Long polling / event stream | Info when new events occur | Avoids constantly re-calling APIs on tiny intervals |
| gRPC streaming | Messages inside an HTTP/2 stream | Exchange multiple messages on one RPC, with flow control |

**Streaming does not mean that simply holding an HTTP connection open long gives the client new data.** A server can keep a connection open for 60 seconds without sending a single byte. Conversely, a response with a short total duration can still be emitted in multiple parts.

## 2. Key Milestones: First Byte, First Event, and Final Response

In a streaming request, measure at least four milestones:

1. **Request starts** — client connects and sends the request.
2. **Response headers/first byte reaches client** — typically reflected as **TTFB (Time to First Byte)** in observation tools.
3. **First application message reaches client** — e.g., first SSE event or first JSON record.
4. **Response ends** — server sends the rest of the body or closes the stream.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: GET /events
    N->>B: GET /events
    B-->>N: HTTP 200 + headers
    N-->>C: HTTP 200 + headers
    B-->>N: event #1
    N-->>C: event #1
    B-->>N: event #2
    N-->>C: event #2
    B-->>N: event #3
    N-->>C: event #3
    B-->>N: End
    N-->>C: End
```

The diagram depicts the desired flow, without promising zero latency at any hop.

### 2.1. Low TTFB Does Not Prove Streaming Works Well

If the backend emits response headers immediately and then holds the **body** for five seconds, `curl` may report a low `time_starttransfer`, yet the user still receives no useful message. Conversely, the client might receive bytes of an event without yet having the `\n\n` delimiter needed for the SSE parser to dispatch the event.

Therefore, distinguish:

- **TTFB:** time to the first byte of the response.
- **Time to first useful event:** time until the first application message arrives **complete enough for the parser to use**.
- **Inter-event latency:** actual interval between events reaching the client.
- **Total time:** entire lifetime of the response.

When measuring user-perceived latency, observe **when events are rendered by the application**, not just proxy metrics.

## 3. Response Buffering in Nginx: Why Does Data Arrive Late?

The Nginx reverse proxy receives responses from the backend via `proxy_pass`. With proxy buffering **on**, Nginx tries to read the upstream response as quickly as possible into configured buffers. If the response exceeds usable buffer capacity, Nginx can write part of it to temporary files on disk per configuration conditions.

With proxy buffering **off**, Nginx forwards response data to the client more synchronously as it arrives from upstream, without attempting to read the whole content ahead into the response proxy buffer system.

```mermaid
flowchart LR
    B["Backend<br/>write / flush"] --> N{"Nginx"}
    N -->|"proxy_buffering on"| M["Nginx Buffers<br/>may read ahead, coalesce data"]
    M --> C["Client"]
    N -->|"proxy_buffering off"| D["Forward at reception pace<br/>still subject to TCP/TLS/client"]
    D --> C
```

The exact point to remember: **`proxy_buffering on` does not mean Nginx always waits for the full response before sending.** Nginx can still send data before the body finishes. However, for small, sparse chunks needing low latency, read-ahead/buffering can cause client reception timing to diverge from the backend's emission cadence.

Conversely, **`proxy_buffering off` does not guarantee every backend `write()` call produces a separate network packet or client callback**. Data can still be coalesced/delayed in the application, HTTP library, TLS, OS, other proxies, CDNs, or the client program.

### 3.1. Key Directives

| Directive/header | Main effect | Notes |
| --- | --- | --- |
| `proxy_buffering on;` | Nginx uses upstream response buffering; usually enabled by default | Can boost efficiency with slow clients; does not mean waiting for entire body |
| `proxy_buffering off;` | Forwards response to client as received from backend with less read-ahead | Fits SSE/progress streams; not an absolute real-time guarantee |
| `proxy_buffer_size` | Buffer size used when reading initial part of upstream response, usually headers | Still relevant when buffering is off; not a per-event flush switch |
| `proxy_buffers` | Count and size of buffers when buffering is on | Affects memory footprint; do not raise blindly to "fix" coalesced events |
| `proxy_busy_buffers_size` | Caps buffers busy sending when buffering is on | Does not determine whether app emits events |
| `proxy_max_temp_file_size` | Caps temp files when buffering responses; `0` disables temp-file writes for this mechanism | Does not mean disabling RAM buffering |
| `proxy_temp_path` | Directory for proxy response temp files when needed | Watch disk space, inodes, permissions, and I/O |
| `X-Accel-Buffering: no` | Upstream response header asking Nginx to turn off buffering for that response | Effective only if Nginx is not configured to ignore this header |
| `proxy_ignore_headers X-Accel-Buffering;` | Ignores buffering control from upstream header | Useful in control-group labs, but can disable app streaming intent |
| `proxy_cache` | Response caching layer when configured | Can alter path and delivery timing; evaluate separately |
| `gzip` | Compresses body per module rules | Compression stream may coalesce data; test live |
| `proxy_read_timeout` | Timeout between consecutive data reads from upstream | **Not** a limit on total request duration |
| `send_timeout` | Timeout between data writes toward client | Not a limit on total stream lifetime |

**Configure per endpoint.** Event-emitting services prioritize data cadence, whereas static file downloads and normal JSON APIs can benefit from buffering so Nginx releases upstreams early and shields backends from slow clients.

### 3.2. Enabling and Disabling Can Be Scoped to Different Contexts

```nginx
http {
    # Most standard APIs can use default buffering.
    proxy_buffering on;

    server {
        listen 8080;
        server_name stream.example.test;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }

        location /events/ {
            # Only the streaming route prioritizes early delivery.
            proxy_buffering off;
            proxy_pass http://127.0.0.1:9001;
        }
    }
}
```

Do not set `proxy_buffering off` in `http` for all backends just because one SSE endpoint needs early updates. With thousands of slow clients, disabling buffering keeps upstream connections open and exposes backends to backpressure longer.

### 3.3. RAM Buffers and Temp Files Are Not the Same Issue

When buffering is on:

- Some data is held in Nginx buffers.
- Data exceeding appropriate buffer capacity can be written to temporary files, subject to limits and runtime conditions.
- Nginx can still **deliver data down to the client before the entire response completes**.

Do not infer "seeing a `proxy_temp` file means the client hasn't received any bytes." Likewise, `proxy_max_temp_file_size 0;` **is not equivalent to** `proxy_buffering off;` — it governs writing one type of temp file, not eliminating memory buffer usage.

## 4. The Application Must Actually Emit and Flush Data

Disabling buffering at Nginx does not help when the upstream only sends the response **after finishing computation**. Verify the backend steps:

1. When does the program **generate the first piece of data**?
2. Does the framework **hold the body in a buffer** before sending to the socket?
3. Has the backend **sent response headers** and **flushed the body**?
4. Does a library **compress** or batch data before forwarding?
5. Do bytes actually appear on the link between backend and Nginx at each milestone?

For instance, an app generating 100 messages in RAM and then calling a single `res.end(allMessages)` is just **one end-of-work response**—it will not become streaming simply because Nginx sets `proxy_buffering off`.

### 4.1. Flush Is Not One TCP Packet Per Write

Some frameworks provide `flush()`, `flushHeaders()`, or `write()`; API names depend on runtime. They typically mean **pushing data out of library buffers or asking the OS to send**, not guaranteeing data has reached the UI.

- One application message may be split into **multiple** TCP packets or HTTP/2 frames.
- Multiple application messages may be coalesced into **one** client read.
- TLS records and congestion control can also alter transmission pacing.
- The client might buffer output when writing to a terminal, file, or before a parser receives full delimiters.

Therefore, rely on **application protocol message boundaries** — such as NDJSON lines or an SSE event terminated by a blank line — rather than assuming one `write()` matches one `read()`.

## 5. SSE: An Easy Case to Observe Response Buffering Effects

**Server-Sent Events (SSE)** uses an HTTP response typically with content type `text/event-stream`. The server continuously emits text event blocks, and the client uses `EventSource` or an equivalent parser to receive notifications.

Example body:

```text
: connected

event: progress
data: {"percent":20}

event: progress
data: {"percent":40}

event: complete
data: {"percent":100}

```

In SSE:

- `data:` carries payload; an event may span multiple data lines.
- `event:` specifies an optional event type name.
- `id:` can support reconnection via `Last-Event-ID`.
- A **blank line** ends an event and lets the parser dispatch it.
- Lines starting with `:` are comments, commonly used as heartbeats.
- SSE connections are unidirectional: server → client over HTTP response; client → server requires another request or protocol.

If the backend writes `data: hello` without a trailing blank line to terminate the event, the browser may still not invoke listeners even though the proxy delivered bytes to the client. That is **parsing-layer latency**, not necessarily proxy buffering.

### 5.1. Nginx Configuration for SSE

Assume the SSE HTTP app runs on `127.0.0.1:9001` and lab Nginx listens on port `8080`:

```nginx
upstream sse_backend {
    server 127.0.0.1:9001;
}

server {
    listen 8080;
    server_name stream-lab.example;

    location = /events {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_set_header X-Request-ID $request_id;

        # Forward content to client at the pace upstream sends.
        proxy_buffering off;

        # SSE endpoints should not use proxy cache for this stream.
        proxy_cache off;

        # Read timeout between two consecutive upstream sends.
        proxy_read_timeout 90s;

        # Lab practice: exclude compression from timing comparisons.
        gzip off;
    }
}
```

Notes:

- `proxy_pass http://sse_backend;` has **no URI component**, so `/events` reaches upstream with the same path in this scenario.
- `proxy_http_version 1.1` and `Connection ""` avoid sending unsuitable hop-by-hop `Connection` headers to HTTP/1.1 upstreams.
- `proxy_read_timeout 90s` measures time between two upstream sends that Nginx can read, **not** that the SSE connection must terminate within 90 seconds.
- Do not enable `proxy_cache` on SSE endpoints requiring immediate updates; even with no-cache response headers, check other cache layers at edge/CDN.
- `gzip off` in the lab removes one source of data coalescing; in production, whether to compress requires measuring bandwidth savings vs. live latency.
- With multiple Nginx servers, define `upstream` in the `http` context and `server` in the appropriate context; avoid port collisions with existing sites.

### 5.2. Upstream Can Use X-Accel-Buffering

A backend wanting most endpoints to keep default buffering while disabling buffering solely for SSE can return:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no
```

Nginx proxy recognizes `X-Accel-Buffering` in supported setups and can disable buffering **for that response**. This is convenient when the upstream knows which endpoints stream, yet it only works if the proxy has not set `proxy_ignore_headers X-Accel-Buffering;`.

In multi-proxy/CDN topologies, this header is **not a universal standard forcing every hop** to stop buffering. Nor does it replace real response streaming setup on the backend.

### 5.3. Content-Type Does Not Automatically Disable Buffering

`Content-Type: text/event-stream` helps clients parse data as SSE, yet **does not automatically substitute for** `proxy_buffering off` in every Nginx instance. Conversely, `proxy_buffering off` does not add `Content-Type` or valid SSE formatting.

Proper design requires **application formatting**, **sending mechanics**, **proxy configuration**, and **client parsing** together.

## 6. Hands-On Lab: Backend Emitting Five Events One Second Apart

This lab uses Node.js with its built-in `node:http` module, needing no external packages. The example uses a local backend on port 9001 and local Nginx on port 8080. Run only on a lab machine you control; never expose test endpoints or debug output to the Internet.

### 6.1. Node.js Backend Simulating an SSE Stream

Optional demo file content, e.g., `sse-demo.js` in **the learner's own lab directory**:

```javascript
const http = require('node:http');

const server = http.createServer((req, res) => {
  if (req.url.split('?')[0] !== '/events') {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('not found\n');
    return;
  }

  res.writeHead(200, {
    'Content-Type': 'text/event-stream; charset=utf-8',
    'Cache-Control': 'no-cache, no-transform',
    'X-Accel-Buffering': 'no',
  });

  // Send headers and an initial comment to allow observing TTFB.
  res.flushHeaders();
  res.write(': connected\n\n');

  let count = 0;
  const timer = setInterval(() => {
    count += 1;

    const payload = JSON.stringify({
      step: count,
      at: new Date().toISOString()
    });

    res.write('event: tick\ndata: ' + payload + '\n\n');

    if (count >= 5) {
      clearInterval(timer);
      res.end();
    }
  }, 1000);

  res.on('close', () => clearInterval(timer));
});

server.listen(9001, '127.0.0.1', () => {
  console.log('SSE lab running at http://127.0.0.1:9001/events');
});
```

Run in the lab terminal:

```bash
node sse-demo.js
```

The app emits a comment at startup, followed by five events roughly one second apart. That is the **application's** emission schedule, not a guarantee the client sees them at exact 1, 2, 3, 4, 5-second marks in every environment.

You can test the upstream directly:

```bash
curl -i -N http://127.0.0.1:9001/events
```

`-N` (or `--no-buffer`) asks `curl` not to buffer its own display output. Omitting `-N` can batch terminal output, leading to false conclusions that the backend or Nginx is holding data.

### 6.2. Lab Proxy with Two Paths for Comparison

Add comparison `location` blocks inside a single lab Nginx `server`; requires `sse_backend` defined as in section 5:

```nginx
upstream sse_backend {
    server 127.0.0.1:9001;
}

server {
    listen 8080;
    server_name stream-lab.example;

    # No response buffering: latency-sensitive event case.
    location = /events {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";

        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 90s;
        gzip off;
    }

    # Control branch: buffering enabled.
    location = /buffered-events {
        # Point to backend /events URI for the control URL.
        proxy_pass http://sse_backend/events;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";

        proxy_buffering on;

        # Demo upstream sends X-Accel-Buffering: no;
        # ignore it here so buffering on can actually be tested.
        proxy_ignore_headers X-Accel-Buffering;

        proxy_cache off;
        proxy_read_timeout 90s;
        gzip off;
    }
}
```

Without `proxy_ignore_headers X-Accel-Buffering;` in the control route, the `X-Accel-Buffering: no` header sent by Node can make **both routes unbuffered**, rendering the comparison meaningless.

Also note that on the buffered route, Nginx **does not necessarily hold all five events before sending**. Exact results depend on chunk sizes, buffers, client speed, and other layers; the goal is measuring differences **in a live environment**, not forcing one fixed result.

### 6.3. Testing Both Routes with curl

Once the demo backend is running and Nginx config is valid on the right instance:

```bash
sudo nginx -t
sudo nginx -s reload
```

Test:

```bash
# Streaming-priority route
curl -i -N \
  -H 'Host: stream-lab.example' \
  http://127.0.0.1:8080/events

# Control route with response buffering
curl -i -N \
  -H 'Host: stream-lab.example' \
  http://127.0.0.1:8080/buffered-events
```

Record **when events appear**, not just the text printed after curl finishes. You can add timestamp tracing:

```bash
curl --no-buffer --trace-time --trace-ascii - \
  -H 'Host: stream-lab.example' \
  http://127.0.0.1:8080/events
```

`--trace-ascii -` prints trace details to stdout, including send/receive info and timestamps via `--trace-time`; output is much more verbose than plain SSE. Timestamps reflect client observation, **not** when bytes left the backend.

To measure TTFB and total request duration:

```bash
curl -sS -o /dev/null \
  -w 'TTFB=%{time_starttransfer}s TOTAL=%{time_total}s\n' \
  -H 'Host: stream-lab.example' \
  http://127.0.0.1:8080/events
```

Because the demo app sends headers and a comment right away, TTFB can be low while total duration is several seconds. **Do not use those two numbers alone to claim each event arrived early**; check traces or client callbacks.

### 6.4. Checking Upstream Headers and Loaded Config

```bash
nginx -v
sudo nginx -t
sudo nginx -T
```

Check on the Nginx instance receiving requests:

- Does `location = /events` have `proxy_buffering off;`?
- Does `location = /buffered-events` have `proxy_buffering on;`?
- Does the backend emit `X-Accel-Buffering: no`?
- Does the control route have `proxy_ignore_headers X-Accel-Buffering;`?
- Are `proxy_cache`, `gzip`, `try_files`, `error_page`, or internal redirects altering the final handler?
- Is there a CDN/proxy in front of Nginx that curl is actually traversing?

## 7. HTTP/1.1 Chunked Differs from Application Streaming

When an HTTP/1.1 response lacks a fixed `Content-Length` and must transfer its body incrementally before finishing, `Transfer-Encoding: chunked` can be used.

Illustrative **wire-level syntax** example of a chunked body:

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
6
 world
0

```

The numbers `5` and `6` are chunk sizes in hexadecimal (in reality separated by protocol CRLFs). `0` marks the end of the chunked body.

However:

- **Chunked transfer encoding is an HTTP/1.1 body-framing mechanism**, not an application message format.
- One HTTP chunk may contain **multiple SSE events**, or one SSE event may be split across multiple transmission parts.
- HTTP clients usually **decode chunked framing** before passing the body to the application, so apps do not normally see the `5`/`6` markers.
- Having `Transfer-Encoding: chunked` **does not guarantee** proxies do not coalesce data.
- Nginx may **re-frame** between upstream and client: chunking on one hop does not necessarily stay identical on the next hop.

### 7.1. HTTP/2 and HTTP/3 Do Not Use HTTP/1.1 Chunked

HTTP/2 transmits data via **DATA frames** inside an HTTP/2 stream; HTTP/3 uses corresponding framing over QUIC. HTTP/1.1's `Transfer-Encoding: chunked` header is **not** how body streaming is expressed in HTTP/2/HTTP/3.

Hence, do not use "presence of chunked header" as the sole test for SSE or response streaming over HTTP/2. What needs verification is **whether application data arrives at the client progressively over time**.

### 7.2. Content-Length Is Not the Sole Deciding Signal

A response with `Content-Length` can still be transmitted incrementally over time; knowing body length upfront does not mean the server sends the entire body at once. Conversely, a response without `Content-Length` can still be held by a server or proxy until completion.

Observing **when bytes/events reach the client** matters more than inferring from `Content-Length` or `Transfer-Encoding` alone.

## 8. Request Streaming: proxy_request_buffering Is a Different Mechanism

So far we have discussed **responses from backend to client**. Yet uploads or live ingestion flow in the opposite direction:

```text
Client --request body--> Nginx --request body--> Backend
```

`proxy_request_buffering` controls whether Nginx **reads and buffers the request body from the client** before forwarding to an HTTP upstream:

- With `proxy_request_buffering on` (normally default), Nginx reads/buffers the request body before sending it to the backend. This may use RAM or temporary files depending on size and related directives.
- With `proxy_request_buffering off`, Nginx can forward the request body to upstream **as it arrives from the client**, reducing how long the backend waits before receiving the first byte.
- Disabling request buffering **does not automatically stream responses**, and conversely `proxy_buffering off` **does not stream uploads early**.

Example ingest endpoint with a backend that genuinely reads streams:

```nginx
location /upload-stream/ {
    proxy_pass http://127.0.0.1:9002;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header Connection "";

    # Request body can be forwarded while arriving.
    proxy_request_buffering off;

    # Does not automatically force responses to stream too.
    proxy_buffering on;

    client_max_body_size 100m;
}
```

### 8.1. Known Caveat with Chunked Requests

In some version/configuration combinations, if the client request uses HTTP/1.1 **chunked transfer encoding**, Nginx may still buffer the request body despite `proxy_request_buffering off`, unless the upstream proxy protocol is configured at a supported version (e.g., HTTP/1.1 or HTTP/2 as supported by the proxy module).

Therefore, **check documentation for your running Nginx version** and test with real clients/uploads, rather than assuming every chunked upload streams automatically from one directive.

### 8.2. Request Buffering Trade-offs

When request buffering is on, Nginx can read the entire request from the client, sparing the backend from being held too long by a very slow uploader. When off, the backend may have to maintain the connection and receive data incrementally; if the client aborts mid-way, part of the body may already have reached the backend.

Therefore:

- The backend must handle **incomplete uploads**, verify integrity, and clean up temporary data.
- Set appropriate size limits, timeouts, concurrency caps, authentication, and quotas.
- Ability to **fail over to another upstream for retry** can be restricted once Nginx begins sending the request body to one upstream; do not blindly design retries for requests with side effects.
- Distinguish app upload responses from app file downloads in monitoring.

Disabling request buffering is not universally better; it fits when the backend must process **immediately while the body uploads** and can tolerate backpressure, disconnects, and harder retries.

## 9. Backpressure: Slow Clients Can Hold Upstreams Longer

**Backpressure** happens when the receiver reads slower than the sender sends. For instance, the backend produces 1 MB/s while a cellular client receives only 100 KB/s. Data must be buffered somewhere, or the sending rate must slow down.

```mermaid
flowchart LR
    B["Fast backend"] --> N["Nginx"]
    N --> C["Slow client"]
    C -. "slow read" .-> N
    N -. "when buffers full, backpressure" .-> B
```

With response buffering on, Nginx can read upstream quickly and hold part of the response in memory/temp files, letting the backend finish sooner. With buffering off, Nginx reads ahead less; when the client cannot keep up, the backend can remain connected and feel backpressure longer.

**This is an operational trade-off, not a bug in either choice.**

| Priority | Generally suitable approach | Cost/risk |
| --- | --- | --- |
| Low-latency events | `proxy_buffering off` on stream route | Upstream connections held long, sensitive to slow clients |
| Regular JSON/API | Default buffering; tune only upon measured issues | May not optimize partial responses |
| Large downloads with slow clients | Can benefit from buffering/caching/file serving | Consumes RAM, I/O/temp files depending on config |
| Uploads needing immediate processing | Consider `proxy_request_buffering off` | Backend sees partial bodies, harder retries, must defend against slow uploads |
| High-fan-out SSE to many clients | Stream config + capacity planning for connections/FDs/workers/backend | Long-lived connection per client; resource monitoring required |

If an application emits thousands of messages continuously, verify whether the write API provides backpressure signals. For example, in Node.js, `res.write()` can return `false` when the write buffer is full; production apps must manage generation pace and `drain` events instead of writing endlessly into RAM.

The Node.js lab example only sends a few tiny events; it **is not a template that automatically solves backpressure for high-throughput streams**.

## 10. Timeouts, Heartbeats, and Mid-Stream Disconnects

Streaming often creates connections lasting minutes or even hours. If a proxy treats the link as "idle," it may close it even though the application still plans to emit events.

### 10.1. proxy_read_timeout Measures Gaps Between Reads

Example:

```nginx
location = /events {
    proxy_pass http://127.0.0.1:9001;
    proxy_buffering off;
    proxy_read_timeout 90s;
}
```

Nginx generally applies `proxy_read_timeout` to the **wait interval between consecutive reads from upstream**. If the upstream sends zero bytes longer than the threshold, the proxy may disconnect. An SSE stream living an hour with steady data can still operate under a 90-second timeout.

How to manage:

- If events are sparse, emit comment-style SSE heartbeats at an appropriate cadence:
  `: ping\n\n`.
- Choose `proxy_read_timeout` large enough for actual send intervals and network jitter.
- Check idle timeouts at CDNs, load balancers, and clients as well.
- Do not set timeouts to infinity to mask hung apps/backends.
- Distinguish `proxy_connect_timeout` (connecting upstream), `proxy_send_timeout` (sending request upstream), and `proxy_read_timeout` (reading response).

### 10.2. Once Headers Are Sent, Status Cannot Be Changed Arbitrarily

Suppose the backend already sent:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
```

and two successful events, then hits an error at second three. The backend **can no longer simply change the HTTP status to 500** once headers have reached the client. Instead, use an **application-protocol** error mechanism (e.g., SSE `event: error`) and/or close the connection.

Thus, a stream can log HTTP 200 yet **terminate abnormally**. Monitoring relying purely on 2xx/5xx statuses will miss mid-stream errors.

In some cases Nginx can return 502/504 if upstream fails **before response headers reach the client**. If an error happens **after** part of the response has been sent, the proxy cannot normally "rewind" and replace the already-transmitted response with a clean error page. Monitor connection resets, stream lifetimes, event counts, and application errors.

### 10.3. SSE Reconnect Does Not Automatically Guarantee Zero Lost Events

`EventSource` has built-in reconnect, and SSE can use `id:` and the `Last-Event-ID` header to assist resumption. Yet to **never miss events**, the backend must store/order events and implement replay or checkpointing.

Do not conclude "enabling SSE + proxy_buffering off means every event is delivered exactly once." Disconnects and retries can drop or duplicate events depending on application design.

## 11. Caching, Compression, and Multiple Proxy Layers

A request may traverse multiple hops:

```text
Browser → CDN → Edge load balancer → Nginx → Service mesh → Backend
```

Even if the final Nginx sets `proxy_buffering off`, an upstream CDN or sidecar in front of the client can still buffer responses or cache content. When data arrives late, check every segment of the chain.

### 11.1. Caching

For streaming responses with personalized or continuously changing content:

- Typically avoid proxy caching on stream endpoints, e.g., `proxy_cache off;` in the appropriate location.
- The backend should emit appropriate cache headers, such as `Cache-Control: no-cache, no-transform` for SSE (per requirements).
- Check caching at CDNs, browsers, service workers, and other reverse proxies; each layer can have its own rules.
- Responses tied to cookies, tokens, or tenants need strict cache policies to prevent data leaks via shared caches.

Do not assume a single `Cache-Control` forces every proxy across every stack to behave identically. Test against your live topology and config.

### 11.2. Compression

Compression saves bandwidth, yet some compression pipelines buffer internally and may not flush immediately after every tiny event. In timing labs, disabling compression for the stream endpoint helps isolate factors:

```nginx
location = /events {
    proxy_pass http://127.0.0.1:9001;
    proxy_buffering off;
    gzip off;
}
```

This is not advice to disable gzip across an entire website. Static files and standard JSON benefit significantly from compression. Measure **actual event latency** and bandwidth usage before choosing production policy.

### 11.3. HTTP Versions and Intermediate Proxies

A client may speak HTTP/2/HTTP/3 to the edge, while the edge speaks HTTP/1.1 to Nginx and Nginx speaks HTTP/1.1 to the backend. Each hop may frame differently. True streaming can still work, but never rely on a wire-level header at one hop staying unchanged across all hops.

If a stream works directly against the backend yet lags through a CDN, check CDN response-transformation/buffering policies rather than tuning Nginx alone. If it already lags directly at the backend, inspect application flushing first.

## 12. WebSocket and gRPC Streaming Do Not Use Identical SSE Configurations

### 12.1. WebSocket

Traditional WebSocket uses HTTP/1.1 Upgrade; after `101 Switching Protocols`, Nginx switches to tunnel mode between client and upstream. This differs from **SSE responses** using `text/event-stream` over a regular HTTP response.

Directional WebSocket configuration example:

```nginx
# Inside http {}:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://127.0.0.1:9003;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
    }
}
```

Here, focus on the handshake, Upgrade/Connection, idle timeouts, and ping/pong cadence. **Do not mechanically apply "turn off proxy_buffering for streaming" to WebSocket** while ignoring protocol upgrade mechanics.

### 12.2. gRPC Server-Streaming and Bidirectional Streaming

gRPC typically runs over HTTP/2 with its own message framing, flow control, and RPC statuses. Nginx configures gRPC using directives like `grpc_pass`, `grpc_read_timeout`, `grpc_send_timeout`, and gRPC module options.

```nginx
server {
    listen 8443 ssl http2;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/certs/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/grpc-privkey.pem;

    location / {
        grpc_pass grpc://127.0.0.1:50051;
        grpc_read_timeout 90s;
    }
}
```

This example only shows where settings belong; it is not sufficient for a production gRPC deployment. **`proxy_buffering` belongs to the HTTP proxy module for `proxy_pass`, not a switch controlling all `grpc_pass` streams**. Verify modules, HTTP/2 backends, TLS, gRPC status, timeouts, and flow control per protocol.

## 13. Measuring Nginx Logs: Inspecting Upstream and Client at Different Milestones

In the `http` context, you can configure logging for streaming labs:

```nginx
log_format stream_trace
    'request="$request" status=$status '
    'rt=$request_time '
    'uct="$upstream_connect_time" '
    'uht="$upstream_header_time" '
    'urt="$upstream_response_time" '
    'bytes=$body_bytes_sent '
    'upstream="$upstream_addr"';

access_log /var/log/nginx/stream-trace.log stream_trace;
```

| Variable | Interpretation | What not to infer |
| --- | --- | --- |
| `$request_time` | Request processing time at Nginx up to log write | Does not tell when event #1 reached the client |
| `$upstream_connect_time` | Time Nginx spent establishing upstream connection | Not when backend started emitting events |
| `$upstream_header_time` | Time until Nginx received response headers from upstream | Not when client parser dispatched an event |
| `$upstream_response_time` | Time interacting with upstream for the response | Not a per-chunk/event schedule |
| `$body_bytes_sent` | Body bytes Nginx sent to the client | Does not directly reflect per-event values |
| `$upstream_addr` | Upstream target that handled the request | Does not prove response flushed promptly |

A 30-minute SSE stream writes its access log **after the connection ends**, not immediately per event. To track progress latency inside a stream, instrument **backend emission timestamps** and **client receipt/dispatch timestamps**, correlating request IDs with proxy logs.

### 13.1. How to Pinpoint the Layer Causing Delay

Proceed step by step:

1. **Call the backend directly** (in the lab network) with `curl -N` and observe event cadence.
2. **Call via internal Nginx** with the same request; check location, `proxy_buffering`, `X-Accel-Buffering`, and `proxy_cache`.
3. **Call via edge/CDN** like a real client; check differences versus internal Nginx.
4. **Inspect the client/browser program** for buffering, proper SSE delimiter parsing, or incremental stream reading.
5. **Compare backend send timestamps** with client receive timestamps; do not guess from HTTP status alone.

If direct backend calls already clump data, focus on framework/flushing. If the backend is steady yet Nginx clumps, inspect response buffering/compression. If direct Nginx works yet CDN lags, check CDN/edge. If curl displays steadily yet the UI updates only at the end, examine client-app parsing/state rendering.

## 14. Common Errors and How to Diagnose Them

| Symptom | Likely cause | Check and resolution |
| --- | --- | --- |
| All SSE events appear after backend finishes | App doesn't flush, proxy buffering, compression, or client buffer | Test direct backend with `curl -N`, then hop by hop |
| `proxy_buffering off` yet still no events | App hasn't emitted body, another proxy in chain, missing SSE delimiter, or client buffer | Compare byte traces and event callbacks |
| Low TTFB yet UI shows no progress | Headers/comment sent early; incomplete event or UI batches renders | Measure time-to-first-useful-event, check `\n\n` |
| `X-Accel-Buffering: no` has no effect | `proxy_ignore_headers` or another hop ignores the header | Read `nginx -T` and compare lab endpoints |
| Disabling buffering site-wide causes many waiting backend connections | Slow clients push backpressure upstream | Disable only on streaming routes; monitor resources |
| Stream drops after period without events | `proxy_read_timeout` or LB/CDN idle timeout | SSE heartbeats and per-hop timeout configuration |
| Stream returns HTTP 200 yet loses final data | Backend crashed/closed mid-stream, client disconnect | Error logs and event counts; design reconnect/replay |
| Chunked seen yet data still arrives late | Chunked is framing, not a flush guarantee | Measure real byte/event receipt; check buffering |
| `Transfer-Encoding: chunked` missing over HTTP/2 | HTTP/2 does not use HTTP/1.1 chunked | Observe DATA frames/streams; do not rely on TE |
| Large downloads use too much disk | Response buffering writing proxy temp files | Check `proxy_temp_path` and buffer/limit settings |
| Large uploads reach backend only after client finishes | `proxy_request_buffering` on or upstream/app buffers | Check request buffering and protocol support |
| Request buffering off yet chunked upload still held | Upstream protocol/version limits or client/framework | Check `proxy_http_version`, Nginx version, measure request body |
| SSE works internally yet batches through CDN | CDN/edge buffering, compression, or caching | Compare direct vs. CDN; inspect streaming policies |
| JSON Lines fails parsing | Parser assumes one network chunk equals one JSON object | Split on newlines; handle split/coalesced chunks |
| Proxy reads upstream early yet client is very slow | Backpressure, bandwidth, sockets, or proxy buffers | Measure client reception time, not just upstream completion |
| Backend fails after sending partial body (502?) | Usually cannot change already-sent status; may reset/error stream | Observe live status, disconnects, logs, and in-band signaling |

## 15. Self-Check and Applied Exercises

**Question 1.** The backend emits an event every second, yet the UI updates only after 5 seconds. Can you conclude with certainty that `proxy_buffering` is enabled?

**Answer:** No. You must check backend flushing, Nginx buffering, other proxies/CDNs, gzip, client stdout buffering, and parser/UI behavior. One symptom has multiple causes.

**Question 2.** If `proxy_buffering on`, must Nginx wait for the entire response to finish before transmitting the first byte?

**Answer:** No. Nginx can forward data before the response completes. Buffering changes read-ahead and data holding; behavior with small events must be measured in a live environment.

**Question 3.** Does `proxy_buffering off` also turn off `proxy_request_buffering`?

**Answer:** No. They control two separate directions: **response** and **request body**.

**Question 4.** Why is `curl -N` useful when testing SSE?

**Answer:** It disables curl's own output buffering, helping separate cases where data reached the client yet the display tool held it back.

**Question 5.** Is `Content-Type: text/event-stream` enough to make Nginx automatically disable buffering?

**Answer:** Do not rely on that. Verify `proxy_buffering off` or an accepted `X-Accel-Buffering: no` mechanism, along with end-to-end path behavior.

**Question 6.** The backend sends SSE `data: hello` without a trailing blank line. The client reports no event; is this definitely proxy buffering?

**Answer:** No. SSE parsers normally wait for the event-terminating delimiter. Data may already have reached the client without forming a complete event.

**Question 7.** Why is a `proxy_buffering on` control route meaningless if the upstream returns `X-Accel-Buffering: no`?

**Answer:** Nginx can honor the upstream header and disable buffering for that response, erasing any difference between the two routes. The lab uses `proxy_ignore_headers X-Accel-Buffering;` on the control route to isolate modes.

**Question 8.** An SSE response lasts 20 minutes with `proxy_read_timeout 90s`. Will Nginx always cut it off right at 90 seconds?

**Answer:** No. The timeout applies to idle intervals between upstream reads; sending regular data or heartbeats can keep the stream alive longer. Check timeouts at other hops too.

**Question 9.** A stream has sent HTTP 200 and two events, then the backend errors. Can Nginx replace the response with HTTP 500 as if nothing was sent?

**Answer:** Not normally, because response headers/body have already begun transmitting. The app must signal an error in-band or close the connection, and the client must handle/retry.

**Question 10.** An upload request requires the backend to process the file while the client is still sending. Which directive should be inspected?

**Answer:** `proxy_request_buffering off`, combined with an appropriate `proxy_http_version`, a streaming-capable backend, size/timeout limits, handling aborted uploads, and live testing.

**Question 11.** Nginx returns streaming data over HTTP/2 without `Transfer-Encoding: chunked`. Does that prove it is not streaming?

**Answer:** No. HTTP/2 uses DATA frames, not HTTP/1.1 chunked transfer encoding; observe whether application data arrives incrementally.

**Question 12.** Why can turning off buffering keep the backend busier even when users get events sooner?

**Answer:** Slow clients can create backpressure; Nginx reads less ahead, so upstreams must hold connections open longer. This is a trade-off between event latency and resource usage.

## 16. Streaming Design and Testing Checklist

1. **Identify data type:** SSE, NDJSON, download, WebSocket, or gRPC; do not apply identical directives across all protocols.
2. **Map the path:** client → CDN/edge → Nginx → backend, marking every proxy that may buffer/cache/compress.
3. **Verify backend first:** emit headers/body incrementally, flush, and format message delimiters properly.
4. **Select `proxy_buffering` per route:** disable for low-latency responses; retain/evaluate buffering for regular APIs and slow clients.
5. **Check `X-Accel-Buffering`:** whether upstream sets/clears it, and whether Nginx ignores it.
6. **Do not confuse request/response:** for streaming uploads, inspect `proxy_request_buffering` separately.
7. **Check caching/compression:** for real-time streaming, test against live caches, gzip, and CDNs.
8. **Choose timeouts/heartbeats:** assess event cadence, idle timeouts per hop, and long-lived connection counts.
9. **Design backpressure:** control emission rate, memory, and client disconnect handling.
10. **Track mid-stream errors too:** status 200 does not guarantee stream success; use event IDs and reconnect/replay when needed.
11. **Measure real milestones:** TTFB, first event, event cadence, completion time; compare direct backend vs. Nginx/CDN.
12. **Test with unbuffered tools:** `curl -N`, timestamp traces, client parsers; use `nginx -t`/`nginx -T` to confirm the right instance.

**Conclusion:** streaming is an **end-to-end** property. The backend must truly emit and flush incrementally; Nginx must forward appropriately; any CDN/proxy in front must not hold data unexpectedly; and the client must read/parse properly. `proxy_buffering off` is a vital tool for low-latency responses, yet final choices must rest on **when useful data reaches the client** and resource trade-offs—not a single directive line or protocol header.

## Reference Documentation

- [Nginx — ngx_http_proxy_module: proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)
- [Nginx — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering)
- [Nginx — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Nginx — ngx_http_proxy_module: proxy_ignore_headers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_headers)
- [Nginx — ngx_http_core_module: send_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#send_timeout)
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html)
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
