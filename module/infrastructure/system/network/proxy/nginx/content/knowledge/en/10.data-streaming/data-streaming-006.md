# Configuring proxy_buffer_size, proxy_buffers, and proxy_busy_buffers_size

## 1. Objectives and Context

In the **Data Streaming** chapter of the **NETWORK_PROXY_NGINX** module, Nginx can act as a reverse proxy sitting between a client and an HTTP application:

```text
HTTP Backend -- response --> Nginx -- response --> Client
                  fast?             receives slowly?
```

The backend may return data quickly while the client has a slow connection. Nginx uses **response buffering** to read data from the upstream into buffers and forward it to the client at an appropriate pace. This can reduce how long the backend must wait on the client, trading off memory and sometimes temporary file I/O at Nginx.

The three core directives in this lesson are:

- **`proxy_buffer_size`**: size of the buffer used to read the initial part of the response from upstream, usually containing the status and HTTP response headers.
- **`proxy_buffers`**: number and size of buffers for reading responses from upstream.
- **`proxy_busy_buffers_size`**: limits the portion of buffer capacity busy sending the response to the client while Nginx is still reading data from upstream.

These directives belong to **`ngx_http_proxy_module`**, directly tied to `proxy_pass`. They are **not** response size limits, not data transfer rate limits, and not synonymous with `proxy_cache`. FastCGI, uWSGI, SCGI, or gRPC modules have their own separate buffering directives.

After this lesson, learners can:

1. Accurately explain the role and relationship among the three directives.
2. Compute a configured buffer budget and recognize the limits of that estimate.
3. Choose valid configurations and detect errors using `nginx -t`.
4. Test large response headers, large bodies, and streaming data with `curl`.
5. Read logs and distinguish response buffering from temporary files, caching, and request buffering.
6. Tune per `location` rather than blindly increasing memory system-wide.

This lesson builds a foundation for operating Nginx as a web server and reverse proxy with virtual hosts, `location`, upstream/load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, traffic limiting, and logging.

## 2. How Does Nginx Response Buffering Work?

An HTTP response consists of a status, headers, and a body:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 17

{"status":"okay"}
```

Nginx must read the first part of the response from the backend to learn the status and headers, then continue reading the body. When **`proxy_buffering on`**, it can read from the backend faster than the client receives, storing data in RAM and in some cases spilling onward to temporary files.

```text
             HTTP Backend
                  |
          proxy_buffer_size
          +---------------+
          | Header / data | 16 KiB
          +---------------+
                  |
          proxy_buffers: 8 x 16 KiB
          +------+------+------+------+
          | 16k  | 16k  | 16k  | ...  |
          +------+------+------+------+
                  |
             Nginx output
                  |
        "busy" <= 32 KiB (example)
                  |
                Client

       If needed: temporary file on disk
```

Conceptual diagram: Nginx manages multiple buffers, some busy sending down to the client while others continue receiving data from the backend. Temporary files appear only when live conditions require and allow them; not every response creates a file.

**When `proxy_buffering off`**, Nginx forwards data relatively synchronously as received instead of trying to read the entire response ahead of time. `proxy_buffer_size` still defines the maximum data Nginx can read from upstream in one read, while `proxy_buffers` and `proxy_busy_buffers_size` are no longer used to coordinate the response buffering path as when buffering is on.

| Scenario | Generally suitable approach |
| --- | --- |
| Regular JSON APIs, HTML, files | Keep response buffering enabled unless special requirements exist |
| Slow client downloads, fast backend responses | Buffering can cut backend hold time; monitor RAM/disk |
| SSE needing immediate event delivery | Usually disable buffering on the streaming endpoint |
| WebSocket | Requires dedicated Upgrade/tunnel config; not just tuning these three buffers |
| Cross-request reusable cache | Use dedicated caching policy such as `proxy_cache` |

## 3. proxy_buffer_size: Size of the First Buffer

Syntax:

```nginx
proxy_buffer_size 16k;
```

It sets the buffer capacity for reading the **first part of the response** from upstream. That first part usually holds the status line and headers, though the buffer can also hold initial body bytes if space remains.

The default value is described in Nginx documentation as **`4k` or `8k`**, depending on the platform's memory page size.

### 3.1. Why Can Large Backend Headers Cause a 502?

Suppose the backend sends:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
X-Lab-Large: [12 KiB of dummy characters]

ok
```

If Nginx only has `proxy_buffer_size 4k;`, the headers do not fit in the initial buffer. The error log may show:

```text
upstream sent too big header while reading response header from upstream
```

The client typically receives **502 Bad Gateway**, even though the actual body is tiny.

In that case:

- Check whether the backend is emitting many `Set-Cookie` headers or headers carrying excessive data.
- If large headers have a valid reason, consider increasing `proxy_buffer_size` specifically for that location.
- **Do not merely raise `proxy_buffers`** and assume the header error is fixed.
- Do not print tokens, cookies, or headers containing secrets into public logs.

**Distinction:** `large_client_header_buffers` adjusts **client-to-Nginx request headers**, and does not directly resolve **backend-to-Nginx response header** errors.

## 4. proxy_buffers: Number and Size of Buffers

Syntax:

```nginx
proxy_buffers 8 16k;
```

This means Nginx can use **8 buffers, 16 KiB each**, when reading the response for a proxied request:

```text
8 x 16 KiB = 128 KiB
```

The default value is **`8 4k` or `8 8k`** depending on platform. This count and size represent a configuration budget, not meaning all buffers are allocated in full for every request even if the response is only a few bytes.

Example declaring both:

```nginx
proxy_buffer_size 16k;
proxy_buffers 8 16k;
```

A conceptual calculation can be written:

```text
First buffer:        16 KiB
8 extra buffers:    128 KiB
---------------------------
Model total:        144 KiB / response
```

This is **not** exact RSS and **not** Nginx's total RAM limit: there is also overhead from connections, TLS, sockets, modules, data structures, and other buffers. Conversely, small requests may not consume the full 144 KiB.

Note: `k` in `16k` denotes capacity in KiB (1024 bytes), **not KiB/s**.

## 5. proxy_busy_buffers_size: Limiting Buffers Busy Sending to Client

Syntax:

```nginx
proxy_busy_buffers_size 32k;
```

When buffering is on and Nginx is still reading from upstream, this directive limits the **total size of buffers busy sending downward to the client**. The remaining buffers stay available to read the response or hold data queued to send.

The default value typically equals roughly **two buffers** based on `proxy_buffer_size` and `proxy_buffers` (commonly 8k or 16k depending on platform). Verify on your actual version/configuration.

Important facts:

- `proxy_busy_buffers_size 32k` **does not allocate an extra 32 KiB** on top of the buffers already mentioned.
- It does not cap the total HTTP body at 32 KiB.
- It is not a 32 KiB/sec transfer rate.
- It does not determine how many clients Nginx is allowed to handle.

### 5.1. Configuration Constraints

Let:

```text
H = proxy_buffer_size
N = number of buffers in proxy_buffers
B = size of each buffer in proxy_buffers
U = proxy_busy_buffers_size
```

Nginx's common configuration checks can be summarized as:

```text
U >= max(H, B)
U <= (N - 1) * B
```

With:

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 32k;
```

We have `32 >= 16` and `32 <= 7 x 16 = 112`, so the constraints are satisfied.

**Invalid example because busy is too small:**

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 8k;
```

`8k` is smaller than the largest single buffer size (16k).

**Invalid example because busy is too large:**

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 128k;
```

`128k` is larger than `(8 - 1) x 16k = 112k`.

Do not apply both invalid configuration sets at once. After each edit, run:

```bash
sudo nginx -t
```

Nginx will report why a configuration is invalid. After fixing, reload only when `nginx -t` succeeds. Live verification on your active Nginx version is always the final authority.

## 6. Building an HTTP Backend for Testing

To distinguish header buffers, body buffers, and streaming, use a sample Node.js HTTP backend on the lab machine. The application exposes four endpoints:

| Endpoint | Behavior | Purpose |
| --- | --- | --- |
| `/health` | 200, short body | Verify connectivity |
| `/header` | A dummy header ~12 KiB long | Test `proxy_buffer_size` |
| `/bulk` | 256 KiB body | Test buffering on larger bodies |
| `/stream` | Five SSE events, 1 second apart | Compare buffering on/off |

Create `app.js` **in a dedicated lab directory**:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const path = new URL(req.url, "http://localhost").pathname;

  if (path === "/header") {
    res.writeHead(200, {
      "Content-Type": "text/plain",
      "X-Lab-Large": "x".repeat(12 * 1024)
    });
    res.end("large header from backend\n");
    return;
  }

  if (path === "/bulk") {
    res.writeHead(200, {
      "Content-Type": "application/octet-stream",
      "X-Lab-Route": "bulk"
    });
    for (let i = 0; i < 16; i++) {
      res.write(Buffer.alloc(16 * 1024, 0x41));
    }
    res.end();
    return;
  }

  if (path === "/stream") {
    res.writeHead(200, {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache"
    });

    let i = 0;
    const timer = setInterval(() => {
      res.write("data: event-" + i + "\n\n");
      i++;
      if (i === 5) {
        clearInterval(timer);
        res.end();
      }
    }, 1000);

    res.on("close", () => clearInterval(timer));
    return;
  }

  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("backend alive\n");
});

server.listen(3000, "127.0.0.1", () => {
  console.log("HTTP backend on 127.0.0.1:3000");
});
```

This backend is strictly for learning: it intentionally produces oversized headers, has no authentication, and should never be exposed publicly. The `X-Lab-Large` header only holds `x` characters, not real secrets.

Run:

```bash
node app.js
```

From another terminal, test the backend directly first:

```bash
curl --noproxy '*' -i http://127.0.0.1:3000/health

curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} header_bytes=%{size_header}\n' \
  http://127.0.0.1:3000/header
```

The second command reports the large header size received by the client. With standard HTTP-compliant Node.js versions as shown, total headers slightly exceed 12 KiB due to status and other headers.

## 7. Configuring Three Comparable Nginx Locations

Assume Nginx includes `/etc/nginx/conf.d/buffering-lab.conf` inside the `http` context. Confirm with `sudo nginx -T` before placing the config; include paths can vary across distributions. Do not place an extra `http { ... }` block inside a file already included inside `http`.

Use loopback port `18086` to avoid affecting services on ports 80/443.

```nginx
server {
    listen 127.0.0.1:18086 default_server;
    server_name buffer.lab.test;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx ready\n";
    }

    # A: Small header buffer.
    location /tiny/ {
        proxy_pass http://127.0.0.1:3000/;
        proxy_set_header Host $host;

        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 8 4k;
        proxy_busy_buffers_size 8k;
    }

    # B: Larger header and body buffers.
    location /buffered/ {
        proxy_pass http://127.0.0.1:3000/;
        proxy_set_header Host $host;

        proxy_buffering on;
        proxy_buffer_size 16k;
        proxy_buffers 8 16k;
        proxy_busy_buffers_size 32k;
        proxy_read_timeout 30s;
    }

    # C: Prioritize early event delivery to client.
    location /streaming/ {
        proxy_pass http://127.0.0.1:3000/;
        proxy_set_header Host $host;
        proxy_http_version 1.1;

        proxy_buffering off;
        proxy_buffer_size 16k;
        proxy_read_timeout 30s;
    }
}
```

**Meaning of the trailing `/` in `proxy_pass`:** in prefix locations, `/tiny/header` becomes `/header` when sent to the backend; `/buffered/bulk` becomes `/bulk`; `/streaming/stream` becomes `/stream`. Omitting `/` after `:3000` causes the backend to receive the prefix as well and return different results. A URI mismatch error is not a buffer error.

Validate and reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -lntp
```

If the system does not use systemd, use the appropriate service manager. If port 18086 is occupied, pick another lab port and update the config and curl commands consistently. Since this example only listens on `127.0.0.1`, run curl on the same machine.

## 8. Experiment A: Oversized Header from Backend

### 8.1. Location with 4k Buffer

```bash
curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} header_bytes=%{size_header}\n' \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/tiny/header
```

The backend response header contains roughly 12 KiB of `x` characters, which does not fit in `proxy_buffer_size 4k`. Expect **502 Bad Gateway** in the lab.

Inspect the error log:

```bash
sudo tail -n 100 /var/log/nginx/error.log
```

You should see something like:

```text
upstream sent too big header while reading response header from upstream
```

This does **not** mean the backend sent an oversized body. The body is just one short line; the error occurred in the response header section.

### 8.2. Location with 16k Buffer

Keep the backend running and call:

```bash
curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} header_bytes=%{size_header}\n' \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/buffered/header
```

Expect HTTP **200**, since the ~12 KiB header fits inside the 16 KiB initial buffer along with small extra headers.

If a real upstream sends even more headers and the total still exceeds 16 KiB, Nginx can still fail. Raise the buffer based on measured sizes and eliminate abnormal headers; do not raise infinitely to mask application bugs.

**Takeaway:** adjusting `proxy_buffer_size` targets the right mechanism. Increasing `proxy_buffers` to 100 buffers does not enlarge the 4k initial header-read region.

## 9. Experiment B: 256 KiB Body and Slow Client

The backend returns 16 blocks × 16 KiB = **262,144 bytes**. Normal request:

```bash
curl --noproxy '*' -sS -o /dev/null \
  -w 'status=%{http_code} downloaded=%{size_download} bytes\n' \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/buffered/bulk
```

Expect status 200 and `262144` downloaded bytes.

Throttle receive speed at curl to simulate a slow client:

```bash
curl --noproxy '*' --limit-rate 64k \
  -sS -o /dev/null \
  -w 'status=%{http_code} bytes=%{size_download} total=%{time_total}s\n' \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/buffered/bulk
```

`--limit-rate` acts on the curl client, **not** changing Nginx's speed or buffer byte limits. With `proxy_buffering on`, Nginx can keep reading data from the backend before curl finishes downloading. If buffered data exceeds available buffers and configuration permits, Nginx may write part of the response to a temporary file.

**Do not conclude with certainty that a temp file was written** solely from status 200 or curl's total time. Check I/O activity, logs, and Nginx's temporary file path.

### 9.1. Estimating Impact at High Request Concurrency

With configuration:

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 32k;
```

The model buffer budget is **16 + 8 × 16 = 144 KiB/response**. If 1,000 concurrent responses all use nearly that full budget, the model figure alone is:

```text
144 KiB x 1000 = 144000 KiB ≈ 140.6 MiB
```

This is **not measured RSS**, because there are also other allocations, sockets, TLS, caches, temp files, and most requests may not exhaust all buffers. `proxy_busy_buffers_size` caps a **subset of existing buffers**, so do not add 32 KiB into the calculation.

From this follows an operational rule: do not raise limits excessively across all of `http` when only one endpoint has unusual headers. Check concurrency, response sizes, worker RAM, client speeds, and real I/O before tuning.

## 10. Experiment C: Server-Sent Events and Buffering

Endpoint `/stream` sends five events, one second apart. Test the location with buffering **disabled**:

```bash
curl --noproxy '*' -N \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/streaming/stream
```

Lines `data: event-0`, `data: event-1`, ... typically appear roughly one second apart.

In this command:

- `proxy_buffering off` adjusts Nginx.
- `curl -N` / `--no-buffer` disables curl's own output buffering.

They are two separate mechanisms. Disabling only curl's buffer while Nginx still accumulates data will still delay event delivery to the client.

Test the same backend through the buffered location:

```bash
curl --noproxy '*' -N \
  --resolve 'buffer.lab.test:18086:127.0.0.1' \
  http://buffer.lab.test:18086/buffered/stream
```

Small events **may** arrive late or in batches, because Nginx is permitted to buffer the response. Do not claim Nginx always holds all five events: backend flushing, TCP, buffer thresholds, and other proxies all matter.

### 10.1. Backend Requesting Per-Response Adjustment

Nginx supports internal control headers such as:

```http
X-Accel-Buffering: no
```

The backend can send this header to ask to disable buffering for a specific response, unless Nginx is configured to ignore it via `proxy_ignore_headers`. This is an option when one location serves both streaming and standard responses.

This control header is not necessarily forwarded to the client; to know it took effect, check the configuration and **actual event arrival timestamps**.

### 10.2. Why Not Disable Buffering Everywhere?

When buffering is off, the backend may have to hold connections open longer at the client's reading pace. With many slow clients, that can consume backend resources. Conversely, for SSE, per-event latency is a functional requirement. Select configuration by **endpoint type**, for example:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering on;
}

location /events/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering off;
    proxy_read_timeout 1h;
}
```

These endpoints must actually exist on the backend. The SSE backend needs to emit heartbeats regularly enough not to trip `proxy_read_timeout`. This timeout is the wait **between reads from upstream**, not the stream's total lifetime.

## 11. RAM Buffers, Temp Files, and Cache Are Three Different Things

Related directives:

| Directive | Function |
| --- | --- |
| `proxy_buffering` | Enables or disables response buffering |
| `proxy_max_temp_file_size` | Limits temporary file size for a buffered response |
| `proxy_temp_file_write_size` | Limits data written to a temporary file per write operation |
| `proxy_temp_path` | Location for proxy temporary files |
| `proxy_cache` | Mechanism for caching responses reusable across requests |
| `proxy_request_buffering` | Buffers request body in the client → upstream direction |

For example, on a large-file download endpoint:

```nginx
location /downloads/ {
    proxy_pass http://127.0.0.1:3000;
    proxy_buffering on;
    proxy_buffer_size 16k;
    proxy_buffers 8 16k;
    proxy_busy_buffers_size 32k;
    proxy_max_temp_file_size 64m;
}
```

`proxy_max_temp_file_size 64m` **does not cap the maximum response at 64 MiB**. It caps the temporary file used for buffering in this mechanism; Nginx can still continue transferring larger responses by throttling upstream reads.

Setting `proxy_max_temp_file_size 0;` disables writing responses to temp files, yet **is not equivalent to `proxy_buffering off`**. `proxy_temp_path` must point to a directory with appropriate permissions for Nginx processes; avoid changing the path and deleting files actively held by workers without a plan.

**Core differences:**

- **Buffering:** serves a single response currently in flight, not stored for future requests by default.
- **Cache:** stores responses per policy and key to serve subsequent requests.
- **Request buffering:** buffers data sent from client to backend; does not resolve oversized response headers.

Do not use `client_body_buffer_size`, `client_max_body_size`, or `large_client_header_buffers` to fix oversized response header errors from upstream, as they govern different directions and limits.

## 12. Observing with curl and Logs

### 12.1. What Do curl Commands Answer?

| Test | What can be observed |
| --- | --- |
| `curl -i .../buffered/health` | Status, headers, body |
| `curl -w '%{size_header}' .../buffered/header` | Header size **received by client after Nginx processing** |
| `curl -w '%{size_download}' .../buffered/bulk` | Response body bytes downloaded by client |
| `curl --limit-rate 64k .../buffered/bulk` | Download time when client is slow |
| `curl -N .../streaming/stream` | Display latency of SSE events |
| `curl -v ...` | Connected IP/port, Host, protocol, and network errors |

Headers received by the client may differ slightly from upstream headers because Nginx adds/strips/modifies headers while proxying. To conclude about upstream header limits, check error logs and what the backend actually emits.

### 12.2. Timing and Upstream Logs

Define in the `http` context:

```nginx
log_format buffer_lab
    'request="$request" status=$status '
    'body_bytes=$body_bytes_sent '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time '
    'upstream_length=$upstream_response_length '
    'upstream_addr=$upstream_addr';
```

Apply inside the lab `server`:

```nginx
access_log /var/log/nginx/buffer-lab-access.log buffer_lab;
```

Variables:

- `$request_time`: time Nginx spent processing the request.
- `$upstream_response_time`: time receiving the response from upstream.
- `$upstream_response_length`: response bytes Nginx received from upstream.
- `$body_bytes_sent`: body bytes sent to the client, excluding headers.
- `$upstream_addr`: backend address contacted.

When a client receives slowly, `request_time` can exceed `upstream_response_time`. Still, from these two values alone you cannot state with certainty that a temp file was written.

A message may appear:

```text
an upstream response is buffered to a temporary file
```

This does not by itself prove an error: it can happen with large bodies and slow clients. Combine request counts, disk I/O, latency, and RAM pressure.

### 12.3. Inspecting Configuration and Logs

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Log paths may differ by distribution or container setup. `nginx -T` can print hostnames, internal addresses, and configs containing sensitive details, so never post full output publicly.

## 13. Diagnosing Common Symptoms

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| 502 with `upstream sent too big header` | Response headers exceed `proxy_buffer_size` | Inspect backend headers and initial buffer size |
| 502, `Connection refused` | Backend not running or wrong port | Call HTTP backend directly, `ss -lntp`, logs |
| `nginx -t` fails | Invalid relationship between busy buffers and other buffers | Compute constraints from section 5 |
| RAM rises after tuning | Buffer budget across concurrent requests grew | Measure concurrency, RSS, body sizes, and config scope |
| Frequent temp file writes | Upstream responds fast, client downloads slowly, or tight buffers | Monitor temp I/O, logs, and resources |
| SSE displays in bursts | Buffering at Nginx or another layer; curl also buffers stdout | `proxy_buffering off`, `curl -N`, upstream flush |
| Backend returns 404 in lab | Trailing `/` on `proxy_pass` alters path | Compare client URI and backend URI |
| Body cut off, 504 | Upstream timeout or slow backend | `proxy_read_timeout` and error log |
| Upload fails with 413 | Request body exceeds limit | `client_max_body_size`, not `proxy_buffers` |
| Large client request headers | Limit in client → Nginx direction | `large_client_header_buffers` |
| Proxy tuning has no effect on FastCGI/gRPC | Different upstream module | Check corresponding `fastcgi_*`, `grpc_*` directives |

**Analysis sequence:** test backend directly → verify correct `server`/`location` → compare upstream URI → check HTTP status and error log → confirm buffers are relevant → measure request counts and live resources.

## 14. Comprehensive Practice Exercises

### Exercise 1 — Distinguishing the Three Directives

Explain the role of each line:

```nginx
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 32k;
```

Calculate the model buffer budget for one response. Why should the 32 KiB of `proxy_busy_buffers_size` not be added? If 500 concurrent responses use that entire budget, estimate the buffer capacity alone and list factors omitted from the estimate.

### Exercise 2 — Spotting Two Invalid Configurations

Analyze each set separately (do not place both in the same location):

```nginx
# Set A: busy too small.
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 8k;

# Set B: busy too large.
proxy_buffer_size       16k;
proxy_buffers           8 16k;
proxy_busy_buffers_size 128k;
```

Predict the errors and verify with `nginx -t`. Fix each set into a valid config, and explain the lower and upper bounds of busy buffers.

### Exercise 3 — Long Upstream Header

Call `/tiny/header` and `/buffered/header`. Record the status, header size, and error log. Why does merely increasing `proxy_buffers` fail to fix `upstream sent too big header`? In production, how should oversized headers from the backend be reduced?

### Exercise 4 — Large Body and Slow Client

Call `/buffered/bulk` normally, then with `--limit-rate 64k`. Record status, downloaded bytes, duration, and any temp-file signs. Explain why a 256 KiB response is not blocked by a total buffer budget of around 144 KiB.

### Exercise 5 — SSE

Use `curl -N` to call `/streaming/stream` and `/buffered/stream`. Record when events appear and explain the differences or why results might look similar if other layers also affect buffering.

### Exercise 6 — Choosing Strategy for a Real System

Evaluate three workloads: a small JSON API with large Cookie headers; a file download service with slow clients; and SSE emitting events every second. Select buffering on/off per endpoint, decide whether to increase `proxy_buffer_size` or `proxy_buffers`, and list metrics to measure before and after changes.

**Completion criteria:**

- Understand the distinct functions of all three directives without confusing them with caching/rate limiting.
- Verify size constraints mathematically and with `nginx -t`.
- Reproduce and explain oversized response header errors.
- Verify large bodies, slow clients, and SSE using curl results rather than guesswork.
- Distinguish RAM buffers, proxy temp files, proxy cache, and request buffering.
- Understand capacity formulas as estimates, not guaranteed RSS numbers.
- Base tuning decisions on logs, latency, concurrent requests, and resources.

## 15. Official Documentation

- [NGINX proxy_buffer_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffer_size): buffer for reading the initial part of the upstream response.
- [NGINX proxy_buffers](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffers): number and size of buffers.
- [NGINX proxy_busy_buffers_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_busy_buffers_size): portion of buffers busy sending to client.
- [NGINX proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering): enabling/disabling buffering and `X-Accel-Buffering`.
- [NGINX proxy_max_temp_file_size](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_max_temp_file_size): temp file limit when buffering.
- [NGINX proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering): buffering requests in the opposite direction.
- [NGINX access log](https://nginx.org/en/docs/http/ngx_http_log_module.html): observing responses and upstreams.
- [curl manual](https://curl.se/docs/manpage.html): `--resolve`, `-N`, `--limit-rate`, and `-w`.
