# Large File Uploads, Slow Clients, and Slow-Reading Upstreams

## 1. Why Are Large Uploads Harder Than Raising a Size Limit?

Nginx acting as a web server or reverse proxy can front APIs receiving images, documents, backups, and videos. An upload request traverses several hops:

~~~text
Client (browser/mobile)
      │ HTTPS; fast or very slow link
      ▼
CDN / Load balancer
      │
      ▼
Nginx reverse proxy
      ├── Reads request body
      ├── May buffer body in memory or temp files
      └── Forwards to upstream
                     │
                     ▼
          Backend reads request body
                     │
                     ▼
          Saves file, scans content, returns result
~~~

A configuration like the following solves only **one** piece of the puzzle:

~~~nginx
client_max_body_size 2g;
~~~

Uploads can still fail when many clients send slowly, temp disk fills up, the upstream reads bodies slowly, the backend runs out of connections, file storage bottlenecks, or a CDN enforces lower timeouts than Nginx.

This lesson belongs to the **Data Streaming** chapter of the **NETWORK_PROXY_NGINX** module, practicing Nginx configuration as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. Knowledge of request bodies, backpressure, and timeouts connects directly to logging, rate limiting, access control, WebSocket, gRPC, and troubleshooting errors in front of the backend.

**Expected outcomes:**

1. Explain how request buffering and request-body streaming differ.
2. Select `proxy_request_buffering on/off` based on client, backend, and storage characteristics.
3. Properly use `client_max_body_size`, `client_body_buffer_size`, and `client_body_temp_path`.
4. Distinguish slow-sending clients, slow **body-reading** upstreams, and slow **response-returning** upstreams.
5. Understand wait-interval timeouts, backpressure, retries, and partial-upload risks.
6. Measure in practice using `curl`, Nginx logs, disk/memory metrics, and backend logs.

## 2. Three Different Speeds Along the Path

For a 100 MiB file, there are at least three phases to observe:

| Hop | Scenario example | Consequence |
|---|---|---|
| Client → Nginx | Cellular link sending at 1 MiB/s | Body transfer alone takes at least ~100 seconds |
| Nginx → backend | Fast LAN, yet upstream cannot keep up reading | Upstream send socket can stall |
| Backend → storage/response | Backend finished reading body, yet object write/AV scan takes long | Client waits for final response |

If the backend reads 100 MiB at 0.5 MiB/s, consuming the data alone takes at least ~200 seconds in an ideal model. Numbers are illustrative estimates, excluding TCP, TLS, jitter, metadata, or concurrency.

Crucial distinction: **the backend reading the request body slowly** and **the backend having finished reading yet taking long to process and return a response** are two different failures involving different timelines and timeout limits.

### 2.1. Request and Response Flows Move in Opposite Directions

~~~text
Client ── REQUEST BODY ──> Nginx ── REQUEST BODY ──> Backend
Client <── RESPONSE BODY ── Nginx <── RESPONSE BODY ── Backend
~~~

Key directives:

- `proxy_request_buffering` governs how Nginx receives and sends the **request body**.
- `proxy_buffering` governs how Nginx reads and sends the **response body**.
- `client_body_timeout` relates to reading the request body from the client.
- `proxy_send_timeout` relates to sending the request to upstream.
- `proxy_read_timeout` relates to reading the response from upstream.

Do not turn off `proxy_buffering` just because you want to "stream file uploads" in the client → backend direction.

## 3. `proxy_request_buffering on` Mode

Configuration:

~~~nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering on;
}
~~~

This is the common default mode of Nginx HTTP proxying. Nginx reads the request body from the client before starting to forward the body to the backend, potentially holding data in memory and using temporary files when needed.

~~~text
Phase 1                          Phase 2
Client ── body ──> Nginx        Nginx ── body ──> Backend
                     │
                     └── RAM / client_body_temp_path
~~~

### 3.1. Benefits with Slow Clients

If a client takes three minutes to send a file, the backend **does not have to hold an upload-processing connection open for all three minutes**. Nginx can read the body ahead and send it faster over the internal network once full data is ready.

This mode fits when:

- Clients frequently have slow or unstable links.
- The backend reads bodies quickly and does not need to process starting from the very first bytes.
- The Nginx host has sufficient temporary storage capacity and throughput.
- You want to limit how many backend connections are tied up by slow senders.

### 3.2. Costs of Buffering

Buffering is not free:

- Large bodies exceeding RAM buffers can spill to temp files, generating disk writes/reads.
- Under high concurrency, temp disk can fill up or suffer increased I/O latency.
- The backend starts receiving the body later because it waits for Nginx to finish reading from the client.
- When the backend reads slowly, Nginx still holds the buffered body while forwarding.

Thus, `on` **decouples client speed from backend speed** rather than making the backend faster. Measure temp file volume, disk I/O, and total latency to verify buffering's real value.

### 3.3. Storage Pressure Example

Suppose 100 concurrent clients send 200 MiB files:

~~~text
100 x 200 MiB = 20,000 MiB ≈ 19.5 GiB
~~~

This is the **scale of data that might require holding while receiving uploads**, not a claim that Nginx simultaneously occupies 19.5 GiB at every instant. Actual usage depends on individual request progress, RAM buffers, temp files, and cleanup timing.

If the temp filesystem only has 8 GiB free, such concurrent upload bursts risk failing or creating heavy I/O load. Plan capacity around **concurrency × in-flight upload size**, not just the single largest file size.

## 4. `proxy_request_buffering off` Mode

Configuration:

~~~nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering off;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
}
~~~

Nginx attempts to forward the body to the backend **as data arrives from the client**, instead of waiting to receive the full file.

~~~text
Time       ───────────────────────────────────────────>

Client       [chunk 1]──[chunk 2]──[chunk 3]──...
                 │          │          │
Nginx        recv/send  recv/send   recv/send
                 │          │          │
Backend      read chunk read chunk  read chunk
~~~

### 4.1. When Is Streaming Useful?

- The backend application can write objects or compute checksums as the body arrives.
- Files are huge; storing entire bodies temporarily on the proxy is impractical.
- Early stream processing is needed, cutting latency before the backend starts receiving.
- Policies for concurrency, quotas, and cleanup on canceled uploads are already in place.

### 4.2. Trade-off: Upstream Resources Held Longer

If a client takes several minutes to send, the connection to the backend may have to stay open for nearly that entire span. With hundreds of slow clients, the backend can exhaust connection pools, worker/thread pools, socket limits, or its own temporary resources.

Streaming **does not guarantee zero-copy, zero memory, or zero disk**. TCP buffers, HTTP framing, TLS, and edge conditions still require intermediate data handling. Measure on your actual Nginx version and protocol.

### 4.3. Be Careful with `Transfer-Encoding: chunked` Requests

An HTTP/1.1 request can use:

~~~http
POST /upload/stream/ HTTP/1.1
Host: upload.example.test
Transfer-Encoding: chunked
Content-Type: application/octet-stream
~~~

In certain protocol combinations, chunked bodies are **still buffered** even with `proxy_request_buffering off`, if the upstream proxy protocol does not support required forwarding. Explicitly setting:

~~~nginx
proxy_request_buffering off;
proxy_http_version 1.1;
~~~

helps ensure upstream transmission better matches HTTP/1.1 chunked streams. That does not mean Nginx preserves the client's exact chunk boundaries: Nginx can re-frame between the two hops.

If the frontend accepts HTTP/2 or HTTP/3 while the backend uses HTTP/1.1, test that exact combination separately. Verify behavior directly rather than assuming a given Nginx version's default HTTP behavior.

### 4.4. Comparison Table

| Criterion | Buffering `on` | Buffering `off` |
|---|---|---|
| Nginx starts sending request body to backend | After client body reading phase | Incrementally as body arrives |
| Shielding backend from slow client connection hold | Generally better | Backend can be held longer |
| Proxy temp-file I/O | Can be significant | Usually lower; zero not guaranteed |
| Backend processes before receiving full body | Usually no | Possible, if backend supports it |
| Backpressure from slow backend to client | Can be cushioned by buffers | Can propagate straight back |
| Request body retry capability | More favorable prior to body send | Restricted once body sending begins |
| Best suited for | Normal uploads, weak client networks | Streaming backends, massive files, limited temp disk |
| Notable risks | Disk exhaustion or storage I/O | Long connections, slow upstream impact, complex cleanup |

## 5. Slow-Sending Clients and client_body_timeout

When clients upload over weak networks, separate **total time** from **time without progress**.

~~~nginx
client_body_timeout 60s;
~~~

`client_body_timeout` sets the timeout between consecutive reads from the client while Nginx receives the request body. It is **not a 60-second cap on total upload duration**.

Examples:

- A client sends a small amount of data every 10 seconds and completes in 15 minutes: this may not violate `client_body_timeout 60s`.
- A client pauses mid-upload for 70 seconds without sending more data: this can violate the body read timeout.
- A client actively closes the connection before a response: Nginx may record `499` in the access log (an internal Nginx code, not an HTTP status sent to the client).

On a body read timeout, Nginx may return `408 Request Timeout` if still able to send a response, or the client simply sees a dropped connection. Exact behavior depends on request phase and proxy layers.

### 5.1. Which Timeout Is Acting?

| Directive | Processing phase | Limits total upload time? |
|---|---|---|
| `client_header_timeout` | Waiting for request headers from client | No |
| `client_body_timeout` | Waiting between reads of request body from client | No |
| `proxy_connect_timeout` | Establishing connection to upstream | No |
| `proxy_send_timeout` | Waiting between writes of request to upstream | No |
| `proxy_read_timeout` | Waiting between reads of response from upstream | No |
| `send_timeout` | Waiting while sending response to client | No |

Points to remember:

- `proxy_send_timeout 120s` does not mean "maximum upload is 120 seconds"; it governs wait intervals sending requests to the backend.
- `proxy_read_timeout 120s` does not mean "backend must finish the whole response within 120 seconds"; it governs read intervals between backend writes.
- Individual CDNs/LBs, applications, and clients can impose separate **total deadlines**. Raising only Nginx timeouts may not fix errors from another layer.

### 5.2. Legitimate Slow Clients vs. Abuse Risks

A slow-uploading client can be an ordinary cellular user, yet many connections trickling one byte at a time to pin sockets is also a resource-exhaustion pattern. Proper defenses combine:

- Header/body timeouts so completely stalled connections are not held indefinitely.
- Concurrent upload limits and byte quotas per account/tenant.
- Authentication and quota checks before accepting large data when architecture permits.
- Management of file descriptors, memory, and temp disk.
- Connection/rate limits keyed on trusted identifiers at Nginx, CDN, or application.

`limit_req` limits request frequency per key, **not directly capping upload body byte rates**. `limit_conn` likewise does not replace content quotas and application concurrency policies.

## 6. Slow-Reading Upstreams and Backpressure

### 6.1. When the Backend Cannot Consume Data Fast Enough

Suppose Nginx receives the request body fast, yet the backend reads slowly because NFS, disk, or object storage is congested.

With request streaming:

~~~text
Client sends fast
       │
       ▼
Nginx has data ready to send
       │
       ▼
TCP send buffer to backend
       │
       ▼
Backend reads slowly → buffer fills up
       │
       ▼
Nginx must wait for upstream to accept more
       │
       ▼
Nginx slows or pauses reading client
       │
       ▼
Client perceives upload as slow/stalled
~~~

That is **backpressure**: slowness at the downstream consumer propagates backward through buffers and TCP windows to the producer. It keeps systems from buffering unbounded memory, while stretching upload times.

### 6.2. Distinguishing Slow Body Reads from Slow Response Generation

**Case A — Backend reads the request body slowly:**

~~~text
Client ── body ──> Nginx ── waiting to send body ──> Backend reading slowly
~~~

Inspect body read rate/backend, socket buffers, `proxy_send_timeout`, and storage.

**Case B — Backend finished reading the body, yet processes slowly:**

~~~text
Client ── completed body ──> Backend processes/AV-scans/commits object
                                      │
                                      ▼
                              Slow to return 201 Created
~~~

Inspect application processing time, storage commits, header emission timestamps, and `proxy_read_timeout`.

With `proxy_request_buffering on`, Nginx can receive the full body before the backend starts reading; if the backend is slow, Nginx still holds the buffered body and delivers gradually. With `off`, a slow-reading backend can directly throttle the client.

### 6.3. A Diagnostic Rule

An error report saying only "upload timeout" is **insufficient to pick which timeout to increase**. Ask:

1. Which bytes is the client sending and is it making progress?
2. Has Nginx finished receiving the request body?
3. Has Nginx finished sending the body to upstream?
4. Has the backend finished reading the body and not responded yet, or is it still reading?
5. Does a CDN/LB or client enforce its own deadline?

Only after isolating the stalled phase should you tune `client_body_timeout`, `proxy_send_timeout`, or `proxy_read_timeout`.

## 7. Size Limits, Buffers, and Temporary Files

### 7.1. client_max_body_size

~~~nginx
location /upload/ {
    client_max_body_size 2g;
    proxy_pass http://upload_backend;
}
~~~

`client_max_body_size` sets the maximum request body size Nginx permits. Exceeding it typically yields **413 Content Too Large** (older tools may say *Request Entity Too Large*).

Do not raise the limit globally across Nginx to multiple GiB when only an upload endpoint needs it. `client_max_body_size 0;` disables Nginx's size check, yet should never be used unconditionally: quotas and abuse limits are needed at other layers.

When `Content-Length` is known, Nginx can reject early. For bodies with unknown upfront length, Nginx may receive partial data before catching the limit breach. For `multipart/form-data`, total body includes boundaries, metadata, and form fields—not just file bytes.

### 7.2. client_body_buffer_size

~~~nginx
client_body_buffer_size 128k;
~~~

This directive sets the buffer region for reading the request body; it is not the maximum allowed file size. When buffering applies, bodies exceeding RAM fit can spill to temp files.

Do not set the buffer equal to the largest file size (e.g., 2 GiB) for every request just to avoid disk: high concurrency would drive massive RAM pressure. Pick a buffer suited to typical upload sizes and RAM capacity, then measure.

### 7.3. client_body_temp_path

~~~nginx
client_body_temp_path /var/cache/nginx/client_temp 1 2;
~~~

This directive chooses where request-body temporary files live when Nginx writes bodies to disk; `1 2` configures the hierarchical subdirectory layout for temp files.

Check:

- The directory exists and is usable under configured permissions and process user.
- Free disk bytes, inodes, I/O throughput, and read/write latency.
- Container ephemeral storage limits, overlay filesystems, and volume mounts.
- Cleanup policies and access controls since bodies may contain sensitive data.
- Impact when multiple workers and concurrent uploads run together.

An error log notice like:

~~~text
a client request body is buffered to a temporary file ...
~~~

does not by itself prove failure; it reports Nginx used a temporary file. Cross-check disk pressure, latency, and real errors before redesigning.

### 7.4. Do Not Confuse Other Directives

~~~nginx
proxy_request_buffering off;   # request body: client -> upstream
proxy_buffering on;            # response body: upstream -> client
~~~

`proxy_buffer_size`, `proxy_buffers`, and `proxy_temp_path` primarily govern **responses** from upstream. `client_body_buffer_size` and `client_body_temp_path` govern **request bodies**.

Using `proxy_buffering off` to fix slow uploads is misdirected if the issue occurs while receiving/sending the request body. It only helps responses when streaming response protocols or requirements need early flushes.

## 8. Lab Configuration: Comparing Buffering On and Off

Example HTTP backend on `127.0.0.1:9000` supporting two routes `/upload/buffered/` and `/upload/stream/`. This is a **standalone Nginx config for the lab**, not to be pasted whole inside an existing `http` block.

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    upstream upload_backend {
        server 127.0.0.1:9000;
        keepalive 16;
    }

    log_format upload_lab
        'rid=$request_id status=$status '
        'bytes=$request_length total=$request_time '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'uct=$upstream_connect_time uht=$upstream_header_time '
        'urt=$upstream_response_time';

    server {
        listen 8080;
        server_name upload.example.test;
        access_log /var/log/nginx/upload-lab.log upload_lab;

        client_max_body_size 2g;
        client_body_timeout 60s;
        client_body_buffer_size 128k;
        client_body_temp_path /var/cache/nginx/client_temp 1 2;

        # A. Nginx reads full request body before sending.
        location /upload/buffered/ {
            proxy_pass http://upload_backend;
            proxy_request_buffering on;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_connect_timeout 10s;
            proxy_send_timeout 120s;
            proxy_read_timeout 120s;
        }

        # B. Nginx forwards body incrementally as data arrives.
        location /upload/stream/ {
            proxy_pass http://upload_backend;
            proxy_request_buffering off;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_connect_timeout 10s;
            proxy_send_timeout 120s;
            proxy_read_timeout 120s;
        }

        location / {
            return 404;
        }
    }
}
~~~

**Configuration explanation:**

1. Two different locations to test `on` and `off` with the same request type.
2. `proxy_pass http://upload_backend;` has no URI part so the backend receives the public path, assuming no rewrites. The backend must have matching routes.
3. `proxy_http_version 1.1;` and `Connection "";` explicitly set upstream HTTP behavior independent of Nginx version defaults.
4. Timeouts and the 2 GiB limit are illustrative, not general production recommendations.
5. Ensure temp/log directories have permissions and free space, and ports 8080/9000 do not conflict.
6. The backend should log when requests arrive, when the first byte is read, when the last byte is read, processing duration, and when the response returns.

If the backend framework itself buffers the entire request before invoking your handler, `proxy_request_buffering off` at Nginx **will not make the handler run early**. To confirm end-to-end streaming, instrument both the web server and the backend body parser.

## 9. Testing Large Files and Slow Clients with curl

### 9.1. Validating Configuration Before Applying

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` validates syntax and key references; `nginx -T` prints the loaded configuration, revealing effective locations and directives. **Neither command performs a test upload** nor proves temp disk capacity or backend health.

After testing and reviewing, in systemd environments you can reload:

~~~bash
sudo systemctl reload nginx
~~~

Containers, Kubernetes, or other process managers follow their respective workflows. Test the exact binary, config file, and prefix that will run in deployment.

### 9.2. Sending Raw Request Bodies

Suppose a non-sensitive test file exists at `/path/to/large.bin`:

~~~bash
curl -v --http1.1 \
  -H 'Host: upload.example.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/path/to/large.bin \
  http://127.0.0.1:8080/upload/buffered/
~~~

With the same file:

~~~bash
curl -v --http1.1 \
  -H 'Host: upload.example.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/path/to/large.bin \
  http://127.0.0.1:8080/upload/stream/
~~~

`--data-binary` sends the file bytes as the body. If the backend API expects `multipart/form-data`, use `curl -F 'file=@/path/to/large.bin'` and match the API contract; multipart adds boundaries, fields, and metadata.

### 9.3. Simulating a Low-Bandwidth Client

~~~bash
curl -v --http1.1 --limit-rate 256k \
  -H 'Host: upload.example.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/path/to/large.bin \
  http://127.0.0.1:8080/upload/stream/
~~~

Repeat with `/upload/buffered/`. Observe when the backend sees the request and begins reading the body, concurrent backend connections, Nginx temp files, I/O, response times, and upload success.

`--limit-rate` simulates throughput, not full cellular jitter, packet loss, network handovers, or client sleeps.

### 9.4. Checking Bytes and Timing Seen by the Client

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} total=%{time_total}s uploaded=%{size_upload} bytes\n' \
  -H 'Host: upload.example.test' \
  --data-binary @/path/to/large.bin \
  http://127.0.0.1:8080/upload/buffered/
~~~

`%{http_code}`, `%{time_total}`, and `%{size_upload}` are curl-reported metrics. They do not prove the backend saved the file intact; verify checksums or storage state.

### 9.5. Testing Body Thresholds and Timeouts

In staging, set up a route capped at `client_max_body_size 10m;` and send a body larger than 10 MiB to verify 413. Never lower production limits just to run a test.

To test `client_body_timeout`, simulate a client pausing mid-body completely for longer than the timeout. A client sending steadily albeit slowly may never breach this timeout.

To test a slow-reading upstream, use a lab backend with a controlled mode that reads one block and pauses; never deliberately choke production storage.

## 10. Observing via Logs and Metrics

Key variables:

| Variable | Helps answer | Cannot conclude |
|---|---|---|
| `$request_id` | Request ID Nginx is handling | Does not automatically correlate every hop |
| `$request_length` | Total request bytes including request line, headers, body | Not the standalone file size |
| `$request_time` | Request duration per Nginx | Not solely body reception time |
| `$upstream_addr` | Chosen backend | May contain multiple values on retry |
| `$upstream_connect_time` | Time to establish upstream connection | Does not measure backend body read speed |
| `$upstream_header_time` | Time related to upstream response headers | Does not isolate app processing phase |
| `$upstream_response_time` | Time related to upstream response | Not total client upload duration |
| `$upstream_status` | Upstream HTTP code, when present | May be missing if failure occurred before response |
| `$status` | Final code per Nginx | `499` is an internal log code for early client disconnect |

Suppose `request_time` is 80 seconds while `upstream_response_time` is only 2 seconds in buffered mode. This **can** indicate the client uploaded slowly before the backend received the body, though other causes like disk I/O or slow response delivery to the client are possible. Correlate with client timing and backend logs.

Important metrics:

| Where to measure | Metric | Why |
|---|---|---|
| Nginx | Active connections, file descriptors, CPU/RAM | Pressure from many clients |
| Temp storage | Free bytes/inodes, I/O throughput, latency | Whether buffering bottlenecks disk |
| Network | Socket queues, retransmissions | Backpressure and network link health |
| Backend | Concurrent uploads, body read duration, thread pool | Whether upstream is held too long |
| Storage | File/object write latency, quotas/errors | How fast backend consumes bodies |
| CDN/LB | Body limits, idle/total timeouts | Errors may occur before Nginx |
| Client | Uploaded bytes, progress, timeouts/cancels | Real user experience |

Low CPU does not prove everything is healthy: the backend may be blocked waiting on NFS or object storage while holding connections open.

## 11. Retries, Load Balancing, and Partial Uploads

With Nginx load balancing:

~~~nginx
upstream upload_backend {
    server 10.0.0.21:9000;
    server 10.0.0.22:9000;
}
~~~

Suppose backend A receives 60% of a file and dies. **You cannot assume** Nginx will safely replay the entire request to B.

- With `proxy_request_buffering off`, once the body has started sending to A, the request cannot arbitrarily be moved to another server.
- With `on`, the body may still be buffered at Nginx, giving more favorable retry conditions at certain stages, yet still subject to `proxy_next_upstream`, HTTP method, sent responses, and backend state.
- POST/PUT uploads can produce side effects; A may already have written a partial file, while the client does not know whether commit happened.

**Design guidance:**

1. Use upload session IDs, idempotency keys, and ownership validation.
2. Write `pending`, verify byte count/checksum before committing `completed`.
3. Implement cleanup of incomplete data and TTLs when clients cancel or backends die.
4. Support resumable/multipart uploads with per-part retries for very large files.
5. Design clear responses when commit outcome is uncertain; never blindly retry POSTs.
6. Do not use `X-Request-ID` to infer authorization or replace an idempotency key.

## 12. Security, Resource Limits, and Temporary Data

### 12.1. Slow Clients Can Be Legitimate or Abusive

A user uploading over a slow link is normal. However, many connections trickling tiny chunks to pin sockets can exhaust resources. Necessary defenses combine:

- Per-endpoint `client_max_body_size`; never raise globally to many GiB if only one route needs it.
- Sensible `client_header_timeout` and `client_body_timeout` so completely stalled connections are dropped.
- Caps on concurrent uploads, byte quotas per user/tenant, and storage limits.
- Authentication/authorization before accepting large upload payloads when topology permits.
- Management of file descriptors, memory, buffers, temp disk, and `worker_connections`.
- CDN/WAF/LB edge policies; verify body limits and timeouts across every layer.

`limit_req` mainly limits request rate per key, **not directly capping request body bytes/sec**. `limit_conn` limits concurrency per key under applicable conditions, yet does not replace content quotas. When limiting by IP, verify real client IP via **trusted proxies**, never blindly trusting Internet-supplied `X-Forwarded-For`.

### 12.2. Protecting the Temp Directory

Nginx can write bodies to `client_body_temp_path`, potentially containing user data or sensitive content:

- Grant proper directory/file permissions to Nginx; never turn it into a public web root.
- Choose storage protected per system policy; monitor quotas, inodes, and I/O speed.
- Control retention and cleanup on failed uploads or disconnects; never treat the temp directory as permanent business storage.
- Do not log bodies, bearer tokens, or personal info into access/error logs just for debugging.
- In containers, inspect ephemeral storage limits and volume mounts.

Mechanisms like `client_body_in_file_only` can force bodies into files for specialized integrations. Do not enable by default without understanding file lifecycles, permissions, and data-retention risks.

### 12.3. TLS, Upload Validation, and Application Bug Defenses

TLS protects only the hops that actually use HTTPS. If client → Nginx uses TLS while Nginx → backend uses HTTP, ensure the internal network meets security requirements or configure upstream HTTPS with proper certificates/SNI.

Nginx capping body size does not mean Nginx verifies MIME types, checksums, file contents, filenames, or malware. Those checks belong to the application/storage or dedicated scanners; avoid placing uploaded files in directories where code execution or uncontrolled access is possible.

## 13. Other Upload Patterns and Protocols

### 13.1. multipart/form-data

An HTML form request can include files, fields, boundaries, and per-part headers:

~~~text
Body = boundary + metadata/field + file bytes + closing boundary
~~~

`client_max_body_size` caps the **total body**, not pure file bytes alone. A file exactly 10 MiB under a 10m limit can still trigger 413 once multipart overhead is added.

Basic Nginx HTTP proxying forwards the request body; the application decides how to parse and write the file. If the backend uses a parser that buffers the entire multipart payload before calling the handler, Nginx streaming will not make the handler stream.

### 13.2. Resumable or Multipart Uploads

For multi-GiB files on unreliable networks, a single monolithic request can drop due to client sleep, CDN timeouts, or backend restarts. A more resilient model:

~~~text
Client creates upload session
       │
       ├── Upload part 1 + checksum
       ├── Upload part 2 + checksum
       ├── Upload part 3 + checksum
       │          └── Retry individual failed part
       ▼
Backend verifies all parts
       │
       ▼
Commit/Finalize file
~~~

Each part can have smaller size, clear timeouts, and dedicated retry/idempotency rules. The backend or object storage handles assembly, checksum validation, ownership, and cleanup of incomplete sessions.

Another option is issuing **pre-signed upload URLs** so clients upload directly to object storage, reducing byte volume traversing Nginx/API servers. Control scope, expiration, quotas, CORS, file validation, and the finalization step.

### 13.3. WebSocket, gRPC, and Response Streaming

WebSocket is a bidirectional connection after HTTP Upgrade; `proxy_request_buffering` for HTTP uploads does not replace WebSocket message framing/backpressure and timeouts. Configure Upgrade/Connection and enforce message size limits at the application layer.

gRPC features HTTP/2 streaming, flow control, and protocol deadlines. Nginx typically uses `grpc_pass` with gRPC module directives; **do not mechanically apply `proxy_request_buffering` from `proxy_pass` to gRPC**. Verify with a real gRPC client and observe backend stream reads.

When the backend **returns progress** via SSE/response streaming, that is the upstream → client direction, governed by `proxy_buffering` and response flushing. Do not infer behavior in both directions from a single directive.

## 14. Symptom Table and Diagnostic Workflow

| Symptom | Common possibilities | Check next |
|---|---|---|
| Large upload immediately returns 413 | Body limit at Nginx, CDN, LB, or app | Identify layer returning 413, account for multipart overhead |
| Upload runs slowly then drops | Client/body idle timeout or CDN/LB deadline | Compare timelines and timeouts across layers |
| Nginx logs temp file warning | Request buffering and body larger than buffer | Check disk pressure; warning is not necessarily an error |
| Nginx runs out of disk during concurrent uploads | Insufficient temp quota/inodes/throughput | Calculate total in-flight bytes, cap concurrency, or change design |
| Disabling buffering exhausts backend connections | Slow clients hold upstream connections long | Measure active requests/worker pools; consider re-enabling buffering |
| Client upload stalls when backend reads slowly | TCP backpressure / full socket send buffers | Measure backend body read rate and `proxy_send_timeout` |
| Body finishes sending, then long wait for response | Backend slow writing storage, scanning, committing object | Measure backend processing, storage, and `proxy_read_timeout` |
| Nginx logs status 499 | Client closed connection before response | Check client timeouts, request aborts, backend cleanup |
| 502 error | Upstream closed/unreachable or protocol mismatch | Check error log, upstream, and backend logs |
| 504 error | Upstream timeout in specific phase | Distinguish connect/send/read; don't raise all timeouts blindly |
| One replica fails, others succeed | Differing disk quotas, permissions, backend/storage | Compare nodes, volumes, and `upstream_addr` |
| Duplicate files on retry | Non-idempotent upload | Upload sessions, checksums, commit/cleanup |
| Chunked upload does not stream as expected | Proxy HTTP version/framing or backend buffer | Check `proxy_http_version 1.1` and body parser |
| Nginx streams yet app handler fires late | Web server/framework buffers body | Instrument body reading inside backend |

**Short investigation sequence:**

1. Confirm the error code and timestamp on the client; capture request ID if available.
2. Read Nginx access/error logs, `upstream_addr`, status, and timings.
3. Determine whether the body was held at Nginx, mid-flight to upstream, or fully read by the backend.
4. Check temp disk, memory, sockets/concurrency, and storage latency.
5. Inspect backend logs, CDN/LB logs, and whether the application committed the file.
6. Change one config group at a time and re-test with a control in staging.

Do not raise every timeout and buffer at once, as that inflates resource consumption without knowing the root cause.

## 15. Practice Exercises with Suggested Answers

### Exercise 1 — Slow Client, Backend Processes Only Complete Files

An app receives 300 MiB files. Clients are often on mobile networks, and the backend processes only once the full body arrives. Nginx has ample temp storage and I/O.

**Hint:** Try `proxy_request_buffering on` first, since the backend avoids being held throughout client uploads. Monitor temp disk, latency, and concurrency.

### Exercise 2 — Streaming Multi-GiB Files

The backend can write objects chunk by chunk and supports upload sessions/cleanup. Temporary storage on Nginx is limited.

**Hint:** Try `proxy_request_buffering off`, appropriate upstream HTTP version, quotas, and concurrency caps. Do not assume disabling buffering alone fixes a slow-reading backend.

### Exercise 3 — Client Body Timeout

A client sends small amounts of data every 10 seconds, completing in 15 minutes; configured `client_body_timeout 60s;`.

**Question:** Will it necessarily be cut off after the first minute?

**Hint:** No, because the timeout governs wait intervals between body reads, not total duration. However, the client/CDN/LB may enforce separate deadlines.

### Exercise 4 — Multipart Exceeding Limit

A file of exactly 10 MiB is sent via `multipart/form-data`; `client_max_body_size 10m;`.

**Hint:** The body includes boundaries, fields, and metadata, so it can exceed the limit even when the raw file is exactly 10 MiB.

### Exercise 5 — Backpressure

The backend reads 64 KiB and pauses reading for 2 minutes. Nginx sets `proxy_request_buffering off`; a fast client upload suddenly stalls.

**Hint:** TCP send buffers may fill up; Nginx stops forwarding and slows reading from the client. Inspect backend read rate, sockets, and `proxy_send_timeout`—not just `client_body_timeout`.

### Exercise 6 — Failover After Body Partially Sent

Nginx has streamed 80% of the body to backend A when A dies; backend B is healthy.

**Hint:** Moving the request to B cannot be treated as safe or automatic. You need session IDs, idempotency, checksums, cleanup, and designed client retries.

### Exercise 7 — Temp File Warning

Error logs warn that a request body is buffered to a temp file; the upload returns 201 and latency has not increased.

**Hint:** This can be normal behavior under request buffering. Adjust only if disk-full/inode/latency or storage costs become problematic.

### Exercise 8 — Designing a Test Matrix

A document service supports 1 GiB files over HTTPS CDN and object-storage backend, with many weak-network clients.

**Requirement:** List at least eight test cases.

**Hint:** Small file, right at limit, over limit, multipart overhead, low-bandwidth client, client stalling mid-body, slow-reading upstream, slow post-body backend processing, hundreds of concurrent uploads, client cancel, backend dying mid-upload, retries, one node out of temp disk, CDN timeout, TLS/Host, and checksum/quota enforcement. For each test, measure client output, Nginx logs, backend, and storage.

## 16. Summary

1. Large file uploads are an **end-to-end** problem: client, CDN, Nginx, backend, and storage can each become the bottleneck.
2. `proxy_request_buffering on` generally isolates the backend from slow clients, trading off Nginx RAM/temp files and disk I/O.
3. `proxy_request_buffering off` lets the backend read bodies incrementally, yet lengthens connection holds and allows backpressure to reach the client.
4. `client_max_body_size` limits bodies; `client_body_buffer_size` and `client_body_temp_path` govern where and how data is buffered.
5. `client_body_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` govern wait gaps in different phases, not a single total upload cap.
6. `proxy_request_buffering` differs from `proxy_buffering`: request direction and response direction must not be confused.
7. Upload retries are not automatically safe after sending part of a body; idempotency, sessions, checksums, and cleanup are required.
8. `nginx -t` checks syntax, yet you must test slow clients, slow-reading upstreams, storage I/O, and concurrent load to verify real behavior.

A good configuration is not the one with the largest timeouts and buffers. It places resource limits and backpressure absorption at the right layer, matching client network speeds, upstream read capacity, and concurrent uploads. Only by testing both slow clients and slow upstreams can you choose an upload mode backed by evidence for deployment.
