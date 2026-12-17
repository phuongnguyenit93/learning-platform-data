# Enabling or Disabling `proxy_buffering` When Receiving Responses from Upstream

## 1. The Problem: Fast Responses, Slow Data Arrival

A web application produces many kinds of responses:

- `GET /api/orders` returns a few kilobytes of JSON; the client only needs the complete result.
- `GET /download/report` returns a file of tens of megabytes; the client may be on a slow network.
- `GET /events` opens **Server-Sent Events (SSE)** and sends events every second.
- `GET /stream/chat` sends incremental chunks as soon as the backend generates them, such as progressive output from a task.
- WebSocket or gRPC connections have distinct bidirectional/streaming transport characteristics.

When Nginx sits between the client and the application, a key question is: **should Nginx read the response from the upstream as fast as possible and hold data temporarily, or forward each part to the client as soon as it arrives?**

The `proxy_buffering` directive controls that choice for **responses from HTTP upstreams** via `proxy_pass`.

```nginx
proxy_buffering on;   # Enable buffering responses from upstream.
proxy_buffering off;  # Disable the standard response buffering mechanism.
```

This is a topic in the **Data Streaming** chapter of the **NETWORK_PROXY_NGINX** module, where Nginx is practiced as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. The lesson connects buffering with caching, WebSocket, gRPC, access control, traffic limiting, logging, and troubleshooting in front of the backend, with a primary focus on **the mechanism of reading and sending HTTP responses**.

After this lesson, learners can:

1. Distinguish buffered responses from responses forwarded as a stream.
2. Understand impacts on **data arrival latency**, **RAM**, **temporary disk**, **backend connections**, and **slow clients**.
3. Know when to prefer `proxy_buffering on` versus `off`.
4. Configure `proxy_buffer_size`, `proxy_buffers`, and temporary files in the right scope.
5. Use `X-Accel-Buffering` so the backend can control behavior per response when appropriate.
6. Distinguish `proxy_buffering` from `proxy_request_buffering`, caching, HTTP/2, and streaming applications.
7. Build a small SSE backend and verify results with `curl -N` and Nginx logs.

## 2. Two Data Directions: Request and Response

In a reverse proxy, data flows in two opposite directions:

```mermaid
flowchart LR
    C["Client<br/>browser / curl"]
    N["Nginx reverse proxy"]
    U["Upstream<br/>HTTP application"]
    C -->|"Request body<br/>upload, POST"| N
    N -->|"Request to backend"| U
    U -->|"Response headers + body"| N
    N -->|"Response to client"| C
```

Two similarly named directives are not synonymous:

| Directive | Controls which direction? | Question |
| --- | --- | --- |
| `proxy_request_buffering` | Client → Nginx → upstream | Should Nginx read/buffer the request body from the client before sending to the backend? |
| `proxy_buffering` | Upstream → Nginx → client | Should Nginx proactively read/buffer the response from the backend before sending to the client? |

Example:

```nginx
location /upload/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_request_buffering off;
    proxy_buffering on;
}
```

This configuration can **stream the request body to the backend** while still **buffering the response from the backend**. There is no contradiction: the two directives manage two separate directions.

Throughout most of this lesson, the unprefixed term "buffering" refers to **`proxy_buffering` for responses**.

## 3. When `proxy_buffering on`: Nginx Reads from Upstream Early

When `proxy_buffering on` is enabled, Nginx tries to **receive data from the upstream as soon as possible** and holds it in buffers. If the response does not fit completely in memory and conditions allow, Nginx may write part of it to a **temporary file**.

```mermaid
flowchart LR
    U["Upstream<br/>returns response"]
    R["Nginx<br/>proxy_buffer_size<br/>proxy_buffers"]
    D["Temporary file<br/>when needed and allowed"]
    C["Client"]
    U -->|"Fast read"| R
    R -->|"Send per client capacity"| C
    R -->|"Spill when buffers insufficient"| D
    D -->|"Read back to send"| C
```

General mechanism:

1. Nginx receives response headers from the upstream, using the buffer allocated for the initial part of the response.
2. For the body, Nginx reads chunks from the upstream into configured buffers.
3. Simultaneously, Nginx sends available data to the client according to write capacity on the client-side connection.
4. If the client is slow and accumulated data exceeds available buffers, Nginx can write the excess to a temporary file (if policy permits).
5. As the client continues receiving, Nginx fetches data from memory/temp files to keep sending.

**Enabling buffering does not mean Nginx must wait to receive the entire response before sending the first byte.** Nginx can still forward data from buffers to the client while continuing to read from upstream. How much small chunks are delayed depends on how buffers are utilized, response size, client speed, proxy layers, and how the backend flushes data.

### Why Is Buffering Useful?

- **Reduces how long upstreams are tied up by slow clients:** Nginx can read the response quickly from the backend so the backend finishes serving the request sooner.
- **Leverages Nginx's I/O and buffer handling:** Nginx paces delivery for many clients at varying speeds.
- **Fits most standard JSON/HTML APIs** that do not require partial display the instant the backend generates data.
- **Useful for downloads** when the backend produces data fast while clients download slowly, provided buffer/temp-file resources are managed.
- **Decouples pacing between backend and client** to a degree, though it does not eliminate all backpressure on the upstream.

### Costs Paid

- Consumes RAM for buffers of active requests.
- Can trigger temporary disk writes/reads, increasing I/O and consuming filesystem space.
- Small chunks from a streaming app may **not be seen by the client in time**, even when the backend called `write`/flush.
- When buffers or temporary files hit limits, a fast-producing upstream may still have to wait; buffering does not create infinite memory.

## 4. When `proxy_buffering off`: Forwarding Data at the Reception Pace

When `proxy_buffering` is turned off, Nginx does not try to read the entire response to accumulate it in the buffer system as in `on` mode. Instead, it **forwards the response to the client synchronously with receiving data from the upstream**, governed by how fast it can send to the client.

```mermaid
flowchart LR
    U["Upstream<br/>SSE / stream / chunk"]
    N["Nginx<br/>proxy_buffering off"]
    C["Client<br/>reads incrementally"]
    U -->|"chunk 1"| N -->|"chunk 1"| C
    U -->|"chunk 2 later"| N -->|"chunk 2"| C
    U -->|"chunk 3 later"| N -->|"chunk 3"| C
```

Important points:

- Nginx still uses **a buffer to read data**, with size related to `proxy_buffer_size`. `off` **does not mean zero buffer memory**.
- Nginx intentionally avoids storing the whole response in memory or temporary files just to serve the standard proxy response buffering mechanism.
- **Slow clients can cause Nginx to slow down upstream reads**, forcing the backend to hold the response/connection open longer.
- `off` removes one source of delay for SSE and HTTP streaming, yet **does not guarantee each backend `write` immediately becomes one TCP packet or one rendered line at the client**.
- Kernel/TCP, TLS, HTTP/2 framing, compression, backend buffering, load balancers/CDNs, and client libraries can all affect when data is displayed.

### Why Is Streaming Not Just Toggling One Line?

For an SSE event to appear immediately, a chain of conditions must hold:

```text
Backend creates event
  -> backend truly flushes data
  -> Nginx receives it
  -> proxy_buffering does not hold chunks too long
  -> gzip/compression does not coalesce chunks unintentionally
  -> LB/CDN at other hops do not buffer on their own
  -> client actually reads and renders as a stream
```

If you only turn off `proxy_buffering` while the backend waits 30 seconds before flushing, the client still waits 30 seconds. If the backend flushes well but a CDN in front of Nginx buffers the response, the final delivery can still be delayed.

## 5. `on` vs. `off` Decision Table

| Aspect | `proxy_buffering on` | `proxy_buffering off` |
| --- | --- | --- |
| Goal | Read from upstream early, hold temporarily, pace client delivery | Keep forwarding pace closer to when upstream sends |
| RAM for response | Can use multiple buffers when needed | Mainly uses an appropriate read buffer; does not mean 0 RAM |
| Temporary file | Can be used if response exceeds buffers and permitted | Does not use the standard proxy response buffering spool-to-temp mechanism |
| Slow clients | Can release backend earlier via read-ahead; may need disk | Clearer backpressure to upstream; backend/connections can be held longer |
| SSE / event streaming | Can increase arrival latency of small events | Usually more suitable |
| Short JSON / HTML | Usually suitable | Can be used, though not necessarily beneficial |
| Large downloads | Useful to decouple backend from slow clients, trading off I/O | Reduces buffer/spooling, but upstream may have to transmit longer |
| `proxy_limit_rate` | Directive limiting upstream read rate takes effect when buffering is on | This rate limit does not operate as expected when buffering is off |
| Backend header `X-Accel-Buffering` | Can alter behavior per response | Can be re-enabled by backend, unless `proxy_ignore_headers` is used |

**Neither `on` nor `off` is optimal for every application.** Choose based on response characteristics, client speeds, concurrent request count, RAM/disk resources, and data visibility requirements.

## 6. Syntax, Contexts, and Default

`proxy_buffering` belongs to the HTTP proxy module:

```nginx
proxy_buffering on;
proxy_buffering off;
```

Common contexts: `http`, `server`, and `location`. The default value of the directive is **`on`**.

Inheritance/override example:

```nginx
http {
    proxy_buffering on;

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:3000;
            # Inherits on.
        }

        location /events/ {
            proxy_pass http://127.0.0.1:3000;
            proxy_buffering off;
            # Disabled only for this branch.
        }
    }
}
```

In practice, if a site file lives under `conf.d` and is included by `nginx.conf` **inside `http`**, place only `server` (and directives permitted in `http` such as `upstream`/`log_format`) in the included file; do not insert an `http { ... }` block inside `http`.

**To inspect the real configuration**, run:

```bash
nginx -t
nginx -T
```

`nginx -t` validates syntax and certain accessible resources; `nginx -T` prints the included configuration. `-T` output alone does not explain all backend or CDN behaviors; combine it with live testing. Do not publicly share `-T` output if it contains sensitive config data.

## 7. Related Buffers When `proxy_buffering on`

In many situations, `proxy_buffering on` works alongside the following directives:

```nginx
proxy_buffering on;

proxy_buffer_size 8k;
proxy_buffers 8 16k;
proxy_busy_buffers_size 32k;

proxy_temp_file_write_size 32k;
proxy_max_temp_file_size 64m;
```

| Directive | Example | Meaning |
| --- | --- | --- |
| `proxy_buffer_size` | `8k` | Size of the buffer receiving the first part of the response (usually headers) from upstream; when `off`, also affects read chunk size |
| `proxy_buffers` | `8 16k` | Pool of 8 buffers, 16 KiB each, for reading the response when buffering is enabled |
| `proxy_busy_buffers_size` | `32k` | Limits total size of buffers busy sending response to client while buffering is on; not a total response size limit |
| `proxy_temp_file_write_size` | `32k` | Amount of data Nginx writes to a temp file per write operation under buffering |
| `proxy_max_temp_file_size` | `64m` | Limits the proxy response temporary file size per module policy; not an HTTP response size limit |
| `proxy_temp_path` | filesystem path | Directory storing temp files during spill-to-disk |

### Calculating Sample Buffer Capacity

`proxy_buffers 8 16k;` means **8 × 16 KiB = 128 KiB** for that buffer group. Adding `proxy_buffer_size 8k;` yields roughly 136 KiB of configured buffer capacity for a request using all of those buffers.

This is a **sizing estimate**, not a guarantee that every request always consumes exactly 136 KiB: Nginx allocates dynamically, uses buffers for different purposes, and also incurs overhead for headers, request structs, sockets, SSL, backend/client connections, caches, and other modules' resources.

Suppose 2,000 responses are active simultaneously and all use nearly the full configured buffer group; response buffer RAM alone could reach hundreds of MiB before counting other resources. Do not raise `proxy_buffers` across the board solely to cut temp-file writes without measuring concurrency, worker RSS, and disk pressure.

### `proxy_buffer_size` and Oversized Upstream Header Errors

Nginx can report an error such as `upstream sent too big header while reading response header from upstream` if upstream headers exceed what the appropriate buffer can hold.

Raising `proxy_buffer_size` within a reasonable range can help a specific case, but first check whether the backend is emitting oversized headers or too many cookies. Turning off `proxy_buffering` is not a reliable substitute for handling header limits: Nginx still must read and parse HTTP headers before sending the response.

## 8. Temporary Files: `proxy_temp_path` and `proxy_max_temp_file_size`

When a response exceeds RAM buffers or the client is slow, Nginx can write data to disk:

```nginx
proxy_temp_path /var/cache/nginx/proxy_temp 1 2;
proxy_max_temp_file_size 64m;
proxy_temp_file_write_size 32k;
```

Items to verify:

1. **The filesystem exists and Nginx workers have write permission** to the temporary file directory.
2. Disk capacity and inodes are sufficient for concurrent requests.
3. The disk supports the IOPS and throughput needed by the workload.
4. Limits apply per data type: response buffering does not mean a long-term caching system.
5. If running in a container, the temp directory may sit on the writable layer; consider container storage capacity and policies.

### Does Disabling Temp Files Disable Buffering?

No. For example:

```nginx
proxy_buffering on;
proxy_max_temp_file_size 0;
```

`proxy_max_temp_file_size 0` disables writing proxy responses to **temporary files** in scenarios where this directive applies. Nginx **still buffers in RAM**. If memory buffers fill up and the client is too slow, Nginx may have to throttle reading from upstream to stay within available capacity.

**Important boundary:** the `proxy_max_temp_file_size` threshold must not be interpreted as a global quota for all data Nginx can store. Responses belonging to caching or file storage under other directives may not share the same limit. Distinguish `proxy_temp_path` from `proxy_cache_path` and other disk-writing mechanisms.

### Does a Response Larger Than the Temp File Limit Trigger HTTP 413?

Do not assume so. `413 Content Too Large` generally relates to the **client request body** (for instance `client_max_body_size`), not "upstream response exceeded `proxy_max_temp_file_size`." When buffers or temp files cannot accept more data, Nginx may throttle upstream reads, hit I/O errors, or encounter timeout behavior under specific conditions; the outcome is not simply returning `413` for a response threshold.

## 9. SSE and `proxy_buffering off`

**Server-Sent Events (SSE)** uses a long-lived HTTP response, typically with:

```http
Content-Type: text/event-stream
Cache-Control: no-cache
```

The backend sends data in SSE-formatted lines, each event ending with a blank line:

```text
event: status
data: processing

event: status
data: completed

```

Unlike a complete JSON response, **SSE's usefulness depends on clients receiving events early**. Thus, if Nginx buffers too much, the UI may appear frozen and then suddenly receive many events at once.

An appropriate Nginx config for an SSE branch:

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:3000/;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_read_timeout 75s;

    # Prevent Nginx from compressing/coalescing small events on this branch.
    gzip off;

    # If the backend honors Accept-Encoding, request uncompressed output.
    proxy_set_header Accept-Encoding "";

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

In this example, a request to `/events/live` becomes `/live` at the backend because `proxy_pass` has a trailing `/`. If the backend expects `/events/live`, use `proxy_pass http://127.0.0.1:3000;` with no URI component.

`proxy_read_timeout 75s` mainly limits the **wait interval between read operations from upstream**, not the total lifetime of the SSE connection. For sparse event streams, the backend can emit comment-style heartbeat lines (starting with `:`) at a suitable interval to keep the connection alive, while also accounting for load balancer/CDN timeouts.

**Disabling `gzip` at the location only stops Nginx's own gzip on that branch**; it does not force other proxies or the backend to stop compressing. If the backend ignores `Accept-Encoding` or a CDN still compresses/buffers, adjust each layer.

## 10. `X-Accel-Buffering`: Backend Decides Per Response

In many applications, the same `location /api/` serves both regular JSON endpoints and streaming endpoints. Turning buffering off for **the entire `/api/`** may be unnecessary.

Nginx allows the backend to send a response header:

```http
X-Accel-Buffering: no
```

When processed by Nginx, this header can **disable buffering for that specific response** even when the location declares `proxy_buffering on;`. The backend can also send:

```http
X-Accel-Buffering: yes
```

to re-enable buffering where appropriate.

Example:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering on;
}
```

Backend at `/api/stream` returns:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
X-Accel-Buffering: no
Cache-Control: no-cache
```

Nginx can handle this request in unbuffered mode, while `/api/orders` continues using default buffering.

### Important Rules

- `X-Accel-Buffering` must appear in the **response headers from upstream to Nginx**, not as a request header attached by a browser.
- Sending `X-Accel-Buffering: no` from **client to Nginx** does not give the client control over buffering.
- This header is normally consumed internally by Nginx and **is not automatically forwarded verbatim to the client**. Hence, not seeing `X-Accel-Buffering` in `curl -i` is **not sufficient to conclude the backend did not send it**.
- If configuration includes `proxy_ignore_headers X-Accel-Buffering;`, Nginx ignores control via this header; local buffering configuration remains the option to inspect.
- The header must be sent **before the body starts**, per HTTP rules. Sending it after response headers have flushed is too late to control initial handling.

### When to Use `proxy_ignore_headers`?

If infrastructure policy requires fixed buffering behavior and forbids applications from changing it dynamically, you can declare:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering on;
    proxy_ignore_headers X-Accel-Buffering;
}
```

This is **not equivalent to stripping the header from client responses**. It tells Nginx not to use `X-Accel-Buffering` from upstream to alter processing behavior. If you want both consistent policy and real-time SSE, split routes and explicitly declare `proxy_buffering off` in the intended streaming location.

## 11. Complete Configuration to Compare Both Paths

Assume an HTTP backend at `127.0.0.1:3000`. In the lab, expose two public URLs:

- `/buffered/events` → backend `/events`, using `proxy_buffering on`.
- `/stream/events` → backend `/events`, using `proxy_buffering off`.

Both call the **same backend endpoint**, so any observed difference can be attributed to proxy handling and intermediate layers rather than two different backend implementations.

Configuration placed in the `http` context:

```nginx
upstream demo_backend {
    server 127.0.0.1:3000;
    keepalive 16;
}

log_format stream_diag
    '$remote_addr "$request" status=$status '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time '
    'upstream_accel="$upstream_http_x_accel_buffering"';

server {
    listen 127.0.0.1:8080;
    server_name streaming.example.test;

    access_log /var/log/nginx/stream-access.log stream_diag;
    error_log  /var/log/nginx/stream-error.log warn;

    # Test branch: buffering enabled.
    location /buffered/ {
        proxy_pass http://demo_backend/;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;

        proxy_buffering on;
        proxy_buffer_size 8k;
        proxy_buffers 8 16k;
        proxy_busy_buffers_size 32k;
        proxy_temp_file_write_size 32k;
        proxy_max_temp_file_size 64m;

        proxy_read_timeout 75s;
    }

    # Test branch: buffering disabled, suitable for SSE.
    location /stream/ {
        proxy_pass http://demo_backend/;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;

        proxy_buffering off;
        proxy_read_timeout 75s;

        gzip off;
        proxy_set_header Accept-Encoding "";
    }
}
```

This is an **illustrative lab configuration**, not a complete production template. To run it, the Node backend in the next step must be running and port 8080 on the host loopback must be free. Nginx workers must have permission to write logs/temp per the active configuration; if log paths differ, adjust accordingly.

If Nginx runs inside a separate container, `127.0.0.1:3000` points to the **Nginx container**, not another backend container. With Docker Compose, change the upstream to the **service name on the same network**, e.g., `server app:3000;`, and ensure the backend listens on an appropriate interface.

**Note when testing the two values separately:** if the backend emits `X-Accel-Buffering`, that header can override the location's on/off choice. The Node lab below **does not emit this header by default**, so the baseline comparison remains meaningful.

## 12. Building a Small SSE Backend to Observe Each Chunk

If Node.js is available on the machine, learners can create a test backend. This example is for lab practice only; do not use it to serve user data in production.

Create `sse-demo.js` in a dedicated practice directory:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (url.pathname === "/events") {
    res.statusCode = 200;
    res.setHeader("Content-Type", "text/event-stream; charset=utf-8");
    res.setHeader("Cache-Control", "no-cache, no-transform");

    // Allow testing upstream-initiated buffering control.
    // Use only explicit yes/no values in the lab.
    const accel = url.searchParams.get("accel");
    if (accel === "yes" || accel === "no") {
      res.setHeader("X-Accel-Buffering", accel);
    }

    // Send response headers early.
    res.flushHeaders();
    res.write(": stream started\n\n");

    let count = 0;
    const timer = setInterval(() => {
      count += 1;
      const event = "event: tick\n" +
                    "data: " + count + "\n\n";
      res.write(event);

      if (count === 6) {
        clearInterval(timer);
        res.end("event: done\ndata: complete\n\n");
      }
    }, 1000);

    // Client closed early: clean up timer.
    res.on("close", () => clearInterval(timer));
    return;
  }

  if (url.pathname === "/bulk") {
    const body = Buffer.alloc(2 * 1024 * 1024, 0x41);
    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "Content-Length": body.length
    });
    res.end(body);
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("Not Found\n");
});

server.listen(3000, "127.0.0.1", () => {
  console.log("SSE demo listening on http://127.0.0.1:3000");
});
```

Run:

```bash
node sse-demo.js
```

On `/events`, the backend sends response headers immediately and emits **6 events spaced roughly one second apart**. Because timing is not exact down to the millisecond under OS scheduling, do not treat six seconds as a millisecond-precision benchmark.

The `/bulk` endpoint returns 2 MiB in one shot, used to observe normal responses; it is **not SSE** and does not demonstrate streaming latency.

### Testing the Backend Directly

Before adding Nginx, verify the endpoint emits events over time:

```bash
curl -N -i http://127.0.0.1:3000/events
```

- `-N`/`--no-buffer` tells `curl` not to hold chunks in its own output buffer.
- `-i` prints response headers as well.
- Lines of `event: tick` and `data: ...` will appear sequentially in the terminal if the backend flushes as shown.

If the backend directly already delivers data in a single lump, **do not blame Nginx yet**. Check how the server flushes, compresses data, uses its SSE framework, and whether the client itself is buffering.

## 13. Comparing Through Nginx Using `curl -N`

After saving the Nginx lab config in your environment's proper include path, verify:

```bash
sudo nginx -t
sudo nginx -T
```

If valid, reload per your environment:

```bash
sudo systemctl reload nginx
```

These two commands call the same backend `/events` through the two locations:

```bash
curl -N -i \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/buffered/events
```

```bash
curl -N -i \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/stream/events
```

Observe:

1. When does the client receive **response headers**?
2. Do `event: tick` lines appear roughly every second or tend to clump together?
3. What is the total time to complete the response?
4. At what pace did the backend actually emit events?
5. Are any CDNs, other proxies, compressors, or terminal/filters still buffering?

**Do not expect `proxy_buffering on` to always batch all 6 events and return them at once.** Nginx can send data sitting in buffers before upstream finishes, depending on conditions. Lab results show **tendencies and possibilities**, whereas concrete conclusions require evidence of chunk arrival timestamps.

### Printing Timestamps Per Line in Bash

A simple measurement using `curl -N` and Bash:

```bash
curl -N -sS \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/stream/events |
while IFS= read -r line; do
  printf '%s %s\n' "$(date +%H:%M:%S)" "$line"
done
```

This prints the local clock time on the `curl` host before each line received. It suits one-second resolution observation, yet **does not measure accurate network latency** and does not replace distributed tracing or a client recording per-event timestamps.

For PowerShell, pipeline reading, buffering, and time commands differ; implement an equivalent approach or use a dedicated SSE client program.

### Why `time_starttransfer` Is Not Enough

`curl -w '%{time_starttransfer}'` measures time to first byte (typically tied to response headers). With SSE, the backend may send headers immediately while event bodies are delayed. Therefore, **low TTFB does not prove events arrive at the expected pace**.

To analyze SSE, examine **when each event reaches the client**, not just total response duration.

## 14. Testing `X-Accel-Buffering` Per Response

The lab backend supports `accel=yes` or `accel=no` query params and emits the `X-Accel-Buffering` header from upstream.

Test on the branch that enables buffering:

```bash
curl -N -i \
  -H 'Host: streaming.example.test' \
  'http://127.0.0.1:8080/buffered/events?accel=no'
```

If Nginx allows upstream control, this response can be processed in **off** mode regardless of `proxy_buffering on` in the location. Test the reverse on the `/stream/` branch:

```bash
curl -N -i \
  -H 'Host: streaming.example.test' \
  'http://127.0.0.1:8080/stream/events?accel=yes'
```

If the upstream header is honored, the backend can **turn on** buffering for that response even though the location declares `off`.

To eliminate the upstream header's effect in a test, add to **both lab locations**:

```nginx
proxy_ignore_headers X-Accel-Buffering;
```

Then validate and reload. This prevents the `on`/`off` state in each location from being overridden by that response header.

**What to observe when `curl -i` does not show `X-Accel-Buffering`?** Nginx typically uses this header internally and does not forward it to the client. Inspect `$upstream_http_x_accel_buffering` in logs or backend logs to confirm the backend sent it. In the `stream_diag` log format above, `upstream_accel` shows the upstream response header value if received by Nginx.

Do not use `add_header X-Accel-Buffering no;` on **client-facing responses** expecting it to replace `proxy_buffering off` in Nginx itself. `add_header` sets headers sent **down to the client**, whereas Nginx interprets `X-Accel-Buffering` on **responses arriving from upstream**.

## 15. Comparing Large Downloads, Slow Clients, and Resource Pressure

The SSE lab focuses on **per-chunk latency**. The download lab helps observe impacts on memory, temporary files, and how long the backend is held.

Using the same `/bulk` backend:

```bash
curl -sS -o /dev/null \
  -w 'TOTAL=%{time_total}s SIZE=%{size_download} bytes\n' \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/buffered/bulk

curl -sS -o /dev/null \
  -w 'TOTAL=%{time_total}s SIZE=%{size_download} bytes\n' \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/stream/bulk
```

Over fast loopback, both results can look nearly identical. That does not prove the two buffering modes are meaningless: you need an environment with **slow clients or high concurrency** to see clear differences.

You can simulate a slow-reading client using `curl --limit-rate`:

```bash
curl --limit-rate 64k -o /dev/null \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/buffered/bulk
```

```bash
curl --limit-rate 64k -o /dev/null \
  -H 'Host: streaming.example.test' \
  http://127.0.0.1:8080/stream/bulk
```

`--limit-rate 64k` is a **client-side curl option**, not an Nginx directive. When a client reads slowly, `on` lets Nginx read more upstream data into RAM/temp files before the client finishes, whereas `off` more readily pushes backpressure to the backend.

**Do not stress-test thousands of connections against shared systems** or flood temp files just to demonstrate buffering. Practice in an authorized environment with proper quotas and resource monitoring.

### Resource Signals to Monitor

- RAM/RSS of Nginx workers during many concurrent responses.
- Disk space and inodes of `proxy_temp_path`.
- Response times and throughput at upstream/client.
- Number of connections held open to backends.
- Error/warning log messages regarding temp files, buffers, closed connections, timeouts, or disk.
- If using containers: writable layer size, volumes, and cgroup/memory limits.

A message such as `an upstream response is buffered to a temporary file` shows Nginx used a temp file for the response in practice. This is not necessarily a critical error, though it can signal a need to review buffer sizing, client speeds, or large-file serving strategy.

## 16. Caching, Rate Limiting, and Timeouts Are Not Buffering

### `proxy_cache` Is Not `proxy_buffering`

| Mechanism | Primary purpose | Replaces `proxy_buffering`? |
| --- | --- | --- |
| `proxy_buffering` | Regulates reading response from upstream and delivering to client within **one request** | No |
| `proxy_cache` | Stores eligible responses so **subsequent requests** can reuse them | No |
| `proxy_temp_path` | Temporary files during proxy response handling | Not a policy cache directory |
| `proxy_cache_path` | Disk storage structure for cached responses and RAM metadata | Not just a temporary buffer |

A response can both be evaluated for caching and undergo other Nginx buffering/storage mechanisms. Do not infer that `proxy_buffering off` disables all disk writes from `proxy_cache` or other file-saving directives.

**Do not accidentally cache SSE or per-user data.** For `text/event-stream`, applications usually send `Cache-Control: no-cache, no-transform`; infrastructure must verify actual cache policies. For APIs with Authorization/cookies, carefully design cache keys, bypasses, and privacy.

### `proxy_limit_rate` Differs from `limit_rate`

- `proxy_limit_rate` caps **the rate at which Nginx reads data from upstream**, and this rate limit depends on response buffering being enabled.
- `limit_rate` caps **the rate at which Nginx sends the response to the client** per request; that is a different hop.

Example:

```nginx
location /download/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_buffering on;
    proxy_limit_rate 1m;  # Upstream read rate.
    limit_rate 512k;      # Client send rate.
}
```

Both numbers may use `m`/`k` notation, representing **bytes per second** in two different directions. Do not expect `proxy_limit_rate` to throttle as intended when `proxy_buffering off`.

### Timeouts and SSE Heartbeats

```nginx
proxy_read_timeout 75s;
send_timeout 30s;
```

- `proxy_read_timeout` is the wait interval between read operations from upstream, not the ceiling for the entire response duration.
- `send_timeout` relates to the wait interval between response writes to the client, not total download time.
- For long-lived streams, these timeouts must be evaluated alongside SSE heartbeats, proxy/CDN idle timeouts, client disconnects, and keepalive policies.

Raising timeouts alone does not fix clumped data caused by buffering; conversely, disabling buffering does not fix a backend that stops sending events for too long.

## 17. WebSocket, gRPC, and HTTP Versions: Avoid Misapplying Directives

### Traditional WebSocket

HTTP/1.1-style WebSocket uses `Upgrade` and `Connection` to convert the connection into a tunnel after a `101 Switching Protocols` response. Typical configuration:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

Here, the core requirement is **WebSocket proxying and tunneling**, not merely `proxy_buffering off`. After upgrading, the link follows its own handling mechanism; do not treat it like a normal SSE response and apply a buffering-off snippet while omitting handshake headers.

### gRPC and HTTP/2

gRPC normally uses HTTP/2; Nginx supports it via `grpc_pass` and directives from `ngx_http_grpc_module`:

```nginx
location /acme.EchoService/ {
    grpc_pass grpc://127.0.0.1:50051;
    grpc_read_timeout 1h;
}
```

`proxy_buffering` belongs to the **HTTP proxy module** used with `proxy_pass`, not a universal toggle for all upstream types. When working with gRPC, read the buffering/timeout directives of the **gRPC module** and application HTTP/2 requirements; do not expect `proxy_buffering off` to alter how `grpc_pass` behaves.

### Client-Side HTTP/2 Does Not Remove Upstream-Hop Buffering

A browser may use HTTP/2 or HTTP/3 to Nginx while Nginx uses HTTP/1.1 to the backend via `proxy_pass`. Nginx can still buffer the response on the proxy hop. Client-side HTTP/2 multiplexing does not ensure SSE events appear immediately if the backend, Nginx, or another proxy holds data.

## 18. Diagnostics: Pinpointing the Real Source of Delay

When receiving reports that "the backend sent it, yet the frontend sees it late," check in order:

1. **Does the backend flush?** Call the backend directly in the lab with `curl -N`; log timestamps before/after each `write`.
2. **Does Nginx hit the right location?** Check `server_name`, `location`, `proxy_pass`, and rewrites.
3. **Is Nginx buffering effectively on or off?** Inspect config at `http`, `server`, `location` levels, upstream `X-Accel-Buffering` headers, and `proxy_ignore_headers`.
4. **Is compression active?** Check `Content-Encoding`, Nginx `gzip`, backend, and CDN.
5. **Are there intermediate layers?** Call Nginx directly to compare against going through LB/CDN.
6. **Is the client itself buffering?** Try `curl -N` or a standard SSE client; some middlewares/frameworks hold the body.
7. **Are there network errors or timeouts?** Read error logs, active sockets, idle timeouts, and disconnect signals.
8. **Is there a RAM/disk bottleneck?** Check temp files, disk space, memory pressure, and concurrent traffic.

### Error Table and Appropriate Responses

| Symptom | Likely cause | Check/solution |
| --- | --- | --- |
| SSE arrives late in batches of events | Nginx buffering, backend/compression/CDN buffering | `curl -N` directly to backend/Nginx; check `proxy_buffering` and `X-Accel-Buffering` |
| `proxy_buffering off` set, still seeing delay | Backend not flushing, gzip, CDN, client buffer | Test hop by hop, inspect event timestamps |
| `on` enabled, yet client sees events immediately | Nginx may flush buffer before full; small response, fast client | Do not treat as a bug; measure actual behavior under workload |
| `off` enabled, yet RAM still used | `proxy_buffer_size` and system buffers remain | Do not expect buffering = 0 bytes |
| Nginx logs temporary file | Body didn't fit buffers, slow client, or large response | Check buffer sizing, temp directory, disk, response |
| `proxy_max_temp_file_size 0` set, response still buffered | Only disables spool-to-temp per directive scope, not RAM buffering | Need `proxy_buffering off` if streaming is the goal |
| `/api/` branch sometimes streams, sometimes buffers | Backend varies `X-Accel-Buffering` per endpoint | Log `$upstream_http_x_accel_buffering`, app policy |
| `proxy_read_timeout` triggers mid-stream | Idle period without upstream data too long | Heartbeat/ping, adjust timeout appropriately |
| Backend connections held long on slow client downloads | `proxy_buffering off` pushes backpressure | Consider `on` for downloads and temp resources |
| Upload held before backend receives | Confused with `proxy_request_buffering` | Check request buffering, HTTP version, and body transfer |
| API returns `502` or `504` | Upstream error/protocol mismatch/timeout; not necessarily buffering | `error_log`, backend logs, connections, and timeouts |
| Buffers too large during peak hours | `proxy_buffers` oversized for concurrency, many slow clients | Measure memory, active requests, temp I/O; reduce sizing appropriately |

### Suggested Logging

You can use this format:

```nginx
log_format response_trace
    '$remote_addr "$request" '
    'status=$status bytes=$body_bytes_sent '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time '
    'upstream=$upstream_addr '
    'accel="$upstream_http_x_accel_buffering"';
```

Logs show the upstream endpoint and total times, yet **a single access log line written after request completion does not show per-chunk SSE timestamps**. To measure per-event latency, instrument logging/tracing in the backend and client, or observe the stream at each hop.

## 19. Scenario Exercises

**Exercise 1 — JSON API.** An API returns 20 KiB JSON, clients normally receive quickly and do not need chunks. Should you start with `proxy_buffering on` or `off`?

*Hint:* `on` usually makes sense; do not disable it server-wide without a specific streaming requirement.

**Exercise 2 — Per-Second SSE.** The backend sends `text/event-stream` every second, yet the browser sees a batch after several seconds. What are at least three things to check?

*Hint:* Backend actually flushes, `proxy_buffering`/`X-Accel-Buffering`, gzip/CDN/client buffering; test `curl -N` at each hop.

**Exercise 3 — Distinguishing Request and Response.** An upload endpoint needs large bodies forwarded to the backend immediately, while the response is a complete JSON object. Does `proxy_buffering off` directly solve upload streaming?

*Hint:* No; inspect `proxy_request_buffering` for the client → upstream direction, whereas `proxy_buffering` controls the response.

**Exercise 4 — Buffers and Temp Files.** How many total KiB does `proxy_buffers 8 16k` allocate as a buffer pool? Does `proxy_max_temp_file_size 0` disable RAM buffers?

*Hint:* 128 KiB for the `proxy_buffers` group; `0` on temp files only disables saving responses to temporary files per directive scope, not memory buffering.

**Exercise 5 — Upstream Decides.** A location sets `proxy_buffering on`, yet the backend returns `X-Accel-Buffering: no`. What behavior can occur?

*Hint:* Nginx can disable buffering for that response unless `proxy_ignore_headers X-Accel-Buffering;` is present.

**Exercise 6 — Header from Client.** A client sends request header `X-Accel-Buffering: no`. Can this force Nginx to turn off buffering on any endpoint?

*Hint:* No. Nginx processes the buffering control directive from **upstream response headers**, not by treating a client request header as control authority.

**Exercise 7 — Slow Client.** When using `proxy_buffering off` with large file downloads, how can upstream connection hold time change?

*Hint:* The upstream may be held longer because Nginx reads less ahead; backpressure from the client can propagate back to the backend.

**Exercise 8 — TTFB Misconception.** `curl` reports 30 ms TTFB for SSE, yet the first event appears after 2 seconds. Does that prove Nginx streams well?

*Hint:* No. TTFB can reflect response headers; you must measure when the **event body** arrives.

**Exercise 9 — Caching.** Does `proxy_buffering off` mean the response cannot be stored by any cache or file mechanism?

*Hint:* No. Check `proxy_cache` and other storage mechanisms; do not generalize response buffering to all disk/caching behavior.

**Exercise 10 — WebSocket.** A team turns off `proxy_buffering`, yet the WebSocket handshake still fails. What components are missing?

*Hint:* Usually `proxy_http_version 1.1`, `Upgrade`, `Connection`, and a backend supporting `101 Switching Protocols` are needed; treat this as a tunnel, not merely SSE buffering.

**Exercise 11 — Protocols.** Does `proxy_buffering off` configure streaming for `grpc_pass`?

*Hint:* That is an HTTP proxy module directive; consult the gRPC module and appropriate gRPC directives instead of applying it mechanically.

**Exercise 12 — Resources.** Nginx frequently writes temporary files when clients download slowly. Is switching the entire site to `off` always optimal?

*Hint:* Not necessarily. `off` can lengthen upstream connection hold times and strain the backend; group routes, measure resources, and tune buffers/temp per workload.

## 20. Deployment Checklist

Before finalizing configuration in a live environment, check off:

- [ ] Identify which endpoints need **immediate per-event delivery** (SSE, chunked streaming) and which only need complete responses.
- [ ] Place `proxy_buffering` in the right `location`; avoid disabling it across `http` out of habit.
- [ ] Verify `proxy_pass`, trailing `/`, and backend-received URIs to ensure requests hit the right endpoint.
- [ ] Check whether the backend emits `X-Accel-Buffering`; intentionally allow or ignore the header.
- [ ] Test `curl -N` directly against the backend, through Nginx, and through LB/CDN if present.
- [ ] Ensure the backend **flushes events**, rather than leaving data inside a framework memory buffer.
- [ ] Check `gzip`, `Content-Encoding`, caches, and intermediate proxy layers.
- [ ] Size `proxy_read_timeout`, `send_timeout`, and SSE heartbeats for real idle durations.
- [ ] With `on`, review RAM, `proxy_buffer_size`, `proxy_buffers`, `proxy_temp_path`, and temp space/I/O.
- [ ] With `off`, monitor long-lived upstream connections, backend resource usage, and slow-client behavior.
- [ ] Do not confuse with `proxy_request_buffering` or modules dedicated to gRPC/WebSocket.
- [ ] Measure **when each chunk reaches the client**, not just HTTP 200 status or TTFB.

## 21. Conclusion

`proxy_buffering` is a choice about **the pace of reading responses from upstream and sending data to the client**, not an all-layer streaming toggle.

- **`on`:** Nginx can read upstream early, using RAM and, when needed, temporary files to cushion slow clients. Suits most JSON/HTML and many download scenarios, trading off resources and potential delay in displaying small chunks.
- **`off`:** Nginx forwards data closer to the upstream arrival pace, generally fitting SSE and low-latency HTTP streaming, though slow clients can push backpressure to upstream.
- **`X-Accel-Buffering`:** the backend can select behavior per response, unless Nginx policy ignores that header.
- **Request buffering, caching, compression, TLS, HTTP/2, WebSocket, gRPC, and timeouts** are distinct mechanisms. Achieving good results requires inspecting the entire data path.

In real Nginx reverse proxy deployments, an effective approach is **keeping default buffering on normal routes and disabling it selectively for streaming**, then verifying with a real backend, streaming client, and operational metrics before scaling out.

### Official References

- [NGINX — ngx_http_proxy_module: proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering).
- [NGINX — ngx_http_proxy_module: proxy_buffer_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffer_size).
- [NGINX — ngx_http_proxy_module: proxy_buffers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffers).
- [NGINX — ngx_http_proxy_module: proxy_max_temp_file_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_max_temp_file_size).
- [NGINX — ngx_http_proxy_module: proxy_ignore_headers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_headers).
- [NGINX — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering).
- [NGINX — ngx_http_proxy_module: proxy_limit_rate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_limit_rate).
- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html).
- [NGINX — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html).
