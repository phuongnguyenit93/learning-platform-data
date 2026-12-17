# What Happens When a Client Cancels a Request While Upstream Is Processing

A user clicks **Cancel**, closes a tab, navigates away, or loses connectivity while an API is processing. At that moment, Nginx might be waiting for the backend to return headers, already sending the response, receiving an upload body, or forwarding a long-lived stream such as Server-Sent Events (SSE). The client stopping its wait **does not mean** backend work stopped or business data was rolled back.

In the **Data Streaming** section of the **NETWORK_PROXY_NGINX** module, this lesson explains the request lifecycle through Nginx when a client disconnects, its impact on upstreams, code `499` in logs, `proxy_ignore_client_abort` configuration, request/response buffering, and the limits of cancellation in distributed systems. Examples apply to Nginx as a web server/reverse proxy in front of backends, including TLS/HTTPS environments, load-balanced upstreams, caching, WebSocket, and gRPC.

After this lesson, you can:

- Distinguish **client no longer waiting**, **Nginx ending processing**, and **backend actually stopping the task**.
- Explain when Nginx normally closes the upstream connection, and why that **does not guarantee** backend logic is canceled.
- Understand `499` is an Nginx-specific log code, not an HTTP response received by the client.
- Predict the impact of `proxy_ignore_client_abort on|off`, `proxy_request_buffering`, and `proxy_buffering`.
- Design long-running or side-effecting endpoints safely when clients cancel or retry requests.
- Analyze canceled requests via access logs, error logs, and application logs instead of looking at HTTP status alone.

## 1. At Which Boundary Is "Client Cancels Request" an Event?

### 1.1. Three Components, Three Independent States

A reverse proxy manages two main connections or communication streams:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: POST /api/jobs
    N->>B: Forward request
    B->>B: Process, access DB
    C-xN: User cancels / closes connection
    Note over N,B: Nginx decides whether to keep or close upstream
    N--xB: May close upstream connection (default)
    Note over B: Running logic may still continue
    B->>B: May commit, stop, or roll back depending on app
~~~

Keep these separate:

| State | Corresponding question | Who decides? |
|---|---|---|
| Client no longer receives response | Did the browser/SDK stop waiting for data? | Client, network link, and fronting proxies |
| Nginx stops forwarding request/response | Does the reverse proxy keep contacting upstream? | Nginx based on processing phase and config |
| Backend stops the task | Does the worker/DB actually abort computation or transaction? | Application, runtime, driver, DB, job system |

For example, the backend executes a debit and commits a database transaction, yet the client loses connectivity **just before** receiving the `200` response. The client sees no success, while the business change persists. A retried request can double-charge if the API is not designed to be idempotent.

**Foundational rule:** disconnecting is a **transport signal**, not a distributed transaction rollback.

### 1.2. How Does a Client Cancel?

Common situations:

- User closes a tab, navigates away, or clicks Cancel; JavaScript calls `AbortController.abort()`.
- Mobile app moves to background, process is killed by OS, or cellular network drops.
- CLI tool `curl` exits due to `--max-time` or user pressing Ctrl+C.
- Load balancer/CDN closes origin connection due to timeout or reset.
- Over HTTP/2, one stream resets while the TCP/TLS connection continues serving other streams.
- With HTTP/3, canceling one QUIC stream does not necessarily close the entire QUIC connection.

From Nginx's viewpoint, the **client-side peer** may actually be a CDN or load balancer, not the end user's browser. When logs show the client closed the connection, also inspect timeouts of layers in front of Nginx.

### 1.3. Client "Stopped Caring" Does Not Mean the Server Knows Immediately

An SDK abort can close a socket, reset a stream, or stop reading. If the network breaks silently without a clean close signal, Nginx may only discover the failure upon a read/write, keepalive, or timeout. Measurements like "user clicked cancel at 2s" and "Nginx logged at 8s" can differ because detection is not instantaneous.

The same holds on the backend: if an app runs a long CPU task without checking disconnect signals or cancellation tokens, it can run to completion even after the upstream socket closed earlier.

## 2. Outcome Changes Based on When the Client Leaves

### 2.1. Canceled Before Nginx Forwards the Request to the Backend

Nginx may be reading the complete request body when `proxy_request_buffering on`. If the client closes before the upload finishes, Nginx may not have begun sending the request to upstream yet. In that case:

- The backend **may not have received the request** or executed anything.
- Nginx may record an incomplete request, often showing a client disconnect notice.
- If prior steps ran before proxying (auth subrequests, external modules, logging), you cannot conclude the entire system did nothing solely because the main backend received no request.

This is one reason to determine **whether the request reached upstream** via logs rather than assuming from client cancellation alone.

### 2.2. Canceled While Backend Is Processing, Before Returning Response Headers

Nginx may have forwarded the request and be waiting on upstream. With default HTTP proxy behavior:

1. Nginx detects the client closed the connection.
2. Nginx **normally terminates** request handling and closes the connection to upstream, unless configured to ignore client aborts.
3. The backend may see socket closure or encounter an error writing the response, yet **is not guaranteed to have aborted** its running work.
4. No connection remains to deliver an HTTP status to the client; Nginx may log `499`.

With `proxy_ignore_client_abort on`, Nginx can continue reading the response from upstream after the client leaves. That keeps upstream work running longer, yet the client still **never receives the missed response**.

### 2.3. Canceled After Nginx Sent Response Headers or Part of the Body

This case matters especially for large files, SSE, and response streaming:

- The client may already have received `200 OK` and part of the body before closing.
- Nginx **cannot retract** the sent status and turn it into an HTTP `499` sent to the client.
- The access log **does not necessarily record 499**; final status can reflect what was sent, while bytes sent or error logs show the body was truncated.
- The backend may already have finished the response if Nginx was buffering, or may still be sending data if streaming.

Therefore, **never use 499 counts as an exact count of all canceled requests**. Compare timestamps, status, bytes, and application logs.

### 2.4. Timing and Expected Consequences Table

| Cancellation timing | Could backend have received request? | What can happen at Nginx | Business risk |
|---|---|---|---|
| Before request body finishes | No, if full body buffered; possibly yes, if streaming request | Stops reading client, skips proxying or closes upstream | Incomplete upload or partial processing |
| Waiting for backend headers | Yes | Closes upstream by default or continues if configured | Backend committed though client doesn't know |
| Backend sending body | Yes | Severs transfer or keeps reading upstream depending on config | Client holds incomplete data |
| Response already sent | Yes or cache hit | Nginx request may already be complete | Client/app might still fail to process result |
| Upgraded WebSocket | Connected tunnel | Closes tunnel/stream per protocol | Messages received earlier may still be processed |

No row guarantees one fixed status code: HTTP/1.1, HTTP/2, buffering, multi-layer proxies, and disconnect-detection timing can all yield different outcomes.

## 3. Code 499 in Nginx: Meaning and Limitations

### 3.1. 499 Is an Nginx Log Code, Not a Standard HTTP Status

Nginx typically logs `499` when the client peer closes the connection **before Nginx finishes returning the response**. This code is commonly called **Client Closed Request**. However:

- `499` is an **Nginx-specific code**, used for logging and internal handling.
- Since the client already closed the connection, Nginx **does not send an HTTP 499 response for the client to read**.
- A CDN or load balancer closing a connection to Nginx can also produce `499` logs at the origin.
- Not every cancellation yields 499; requests that already sent status 200/101 or ended in another phase can show different indicators.

Illustrative log line:

~~~text
"POST /api/jobs HTTP/1.1" status=499
upstream="127.0.0.1:9000" upstream_status="-"
request_time=2.002 upstream_response_time="2.001"
~~~

Reasonable interpretation: Nginx contacted the backend, yet the client left before a successful response was recorded. **You cannot conclude the backend stopped its task.** Actual upstream variable values depend on when the connection closed.

### 3.2. Distinguishing 499 from 408, 502, and 504

| Code/indicator | Typical situation | Key distinction |
|---|---|---|
| `499` in access log | Client peer closed before Nginx finished response | No standard 499 HTTP response sent to client |
| `408 Request Timeout` | Nginx timed out waiting to read client request in that phase | Client-request read timeout expired, not necessarily active client cancel |
| `502 Bad Gateway` | Upstream connection failed or invalid upstream response; backend may also return 502 | Check error log and `$upstream_status` |
| `504 Gateway Timeout` | Timeout waiting on upstream before completing an appropriate response; or backend returned 504 | Check `proxy_connect_timeout`, `proxy_read_timeout`, and error timing |
| `200` yet client got incomplete body | Headers sent before connection broke/dropped | Status log alone doesn't prove full body delivery |
| `101` then tunnel dropped | WebSocket upgraded, later one side closed | Requires WebSocket frame logs and both endpoints |

If a user reports "request timed out," identify **who enforced the timeout**: browser, SDK, CDN, LB, Nginx, or backend. Each timeout cuts a different hop and leaves different clues.

### 3.3. Error Logs Can Pinpoint the Disconnect Phase

Common message, depending on version/context:

~~~text
client prematurely closed connection while reading response header from upstream
~~~

or similar notices while Nginx sends the body. Read the message alongside timestamps, `$request_id`, URI, and upstream to see what Nginx was doing when the link broke.

Do not rely on the absence of an error log line to claim no client abort occurred: `error_log` level, processing phase, and protocol can vary what gets logged.

## 4. Default Behavior and proxy_ignore_client_abort

### 4.1. What Does the Directive Mean?

`proxy_ignore_client_abort` belongs to the HTTP proxy module and controls whether Nginx **closes the connection to upstream when the client closes before receiving the response**.

The normal default is `off`:

~~~nginx
location /api/ {
    proxy_ignore_client_abort off;
    proxy_pass http://127.0.0.1:9000;
}
~~~

When the client closes the connection, Nginx normally closes the upstream instead of continuing to fetch a response only to discard it. This saves resources on requests nobody is waiting for, yet **is not an application transaction cancellation API**.

If enabled:

~~~nginx
location /api/jobs/ {
    proxy_ignore_client_abort on;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nginx can maintain contact with upstream until the backend finishes responding or another error/limit occurs, even though the client left. This directive does not create durable queues, guarantee commits, replay responses to the client, or protect against process crashes.

### 4.2. Comparing off and on

| Aspect | `proxy_ignore_client_abort off;` | `proxy_ignore_client_abort on;` |
|---|---|---|
| After client disconnects | Nginx normally terminates upstream connection | Nginx can continue upstream communication |
| Upstream resources | Chance to free earlier | May continue consuming CPU, DB, memory, connections |
| Is backend guaranteed to cancel? | **No** | **No**; often gets a chance to run to completion |
| Does client receive response after canceling? | No | No |
| For short/read-only requests | Usually keep default unless specially required | Little reason when nobody receives the result |
| For critical side effects | Cannot treat closing a socket as a rollback | Useful in narrow designs, **never replaces idempotency/queues** |
| For long SSE or streams | Helps stop streams with no listeners | Risks keeping useless streams open; weigh carefully |

For incomplete uploads, setting `on` cannot magically conjure bytes the client never sent. If a request is incomplete, the backend still needs its own integrity validation.

### 4.3. Do Not Enable Globally Just to Silence 499 Logs

Setting `proxy_ignore_client_abort on` at the `http` level makes **every** proxied endpoint keep running after clients abort. A user or bot could fire off heavy requests and cancel them immediately, leaving piles of tasks consuming resources.

Safer approach:

1. Identify which endpoints must complete work even if clients leave.
2. Design **queues and idempotency** for long or critical business operations.
3. If upstream connections truly need to stay open, enable `proxy_ignore_client_abort on` **only in the specific location**, paired with resource caps.
4. Log clearly whether the backend completed or aborted, instead of treating 499 counts as an isolated metric to optimize away.

## 5. Request Buffering: How Much Data Did Nginx Send Upstream?

### 5.1. `proxy_request_buffering on` Reads Body Before Proxying

In standard HTTP proxy configs, `proxy_request_buffering` defaults to `on`. Nginx generally reads the entire request body from the client before starting to send the body upstream; large bodies may spill to temp files.

~~~nginx
location /upload/ {
    client_max_body_size 50m;
    proxy_request_buffering on;
    proxy_pass http://127.0.0.1:9000;
}
~~~

If a client cancels mid-way through a large upload, the backend **may never have received that upload request**. That is a major difference from streaming uploads.

Still, buffering does not turn uploads into atomic backend transactions. Once Nginx finishes reading the body and starts sending upstream, the client can still disconnect **after forwarding began**, while the backend validates, writes files, or commits.

### 5.2. `proxy_request_buffering off` Streams Body to Backend

~~~nginx
location /upload-stream/ {
    proxy_http_version 1.1;
    proxy_request_buffering off;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nginx can forward request body chunks to upstream as they arrive. If the client leaves mid-upload:

- The backend **may already have received partial data**.
- Handlers must distinguish complete bodies from truncated ones.
- If writing directly to files or object storage, use temp files, checksums, final atomic commits, and orphan cleanup.
- Once body transfer to an upstream begins, Nginx may not be able to retry the request to another upstream normally.

With HTTP/1.1 chunked requests, buffering behavior still depends on upstream HTTP version and config; do not assume `off` streams every request in every case. Test with a backend that reads bodies chunk by chunk to confirm.

### 5.3. Request Buffering and Response Buffering Are Different Concerns

| Directive | Primary data flow | Meaning |
|---|---|---|
| `proxy_request_buffering` | Client → Nginx → upstream | Should Nginx read/buffer the request body before forwarding upstream? |
| `proxy_buffering` | Upstream → Nginx → client | Should Nginx buffer responses from backend before/while sending to client? |
| `proxy_ignore_client_abort` | When client → Nginx drops | Should Nginx keep the connection to upstream open? |

These three directives cannot substitute for one another. For instance, `proxy_buffering off` makes SSE smoother yet does not cause the backend to automatically cancel processing when a client leaves.

## 6. Response Buffering: Backend Finishing Does Not Mean Client Received All

### 6.1. Response Buffering Enabled

~~~nginx
location /download/ {
    proxy_buffering on;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nginx can read the upstream response quickly into memory and temp files, then send gradually to the client. The backend may **have sent the full body** and closed its connection while the client is still downloading a large file.

If the client cancels at this stage:

- Nginx needs no more work from the backend because the backend may already have finished.
- The client holds incomplete content even though the backend sent everything to Nginx.
- The status sent by Nginx may still be 200/206.
- Nginx logs and backend logs can reflect **two different completion times**.

`proxy_buffering on` does not mean Nginx must wait for **the entire response** before sending the first byte; it can send data while still reading from the backend.

### 6.2. Response Buffering Disabled for Streaming Responses

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_pass http://127.0.0.1:9000;
}
~~~

With SSE, the backend emits events over time; Nginx tends to forward data sooner rather than accumulating in buffers. When a client closes the stream, backpressure and disconnect signals can reach the backend sooner, **though with no strict guarantee** on exact timing or application code cancellation.

If the backend/framework/CDN still buffers, disabling `proxy_buffering` at the origin alone is not enough for real streaming. Check every layer.

### 6.3. Timeouts When Reading and Writing

| Directive | Typical trigger | How does it differ from client abort? |
|---|---|---|
| `client_body_timeout` | No further request body data received from client within wait gap | Nginx terminates proactively because client sends too slowly |
| `proxy_connect_timeout` | Unable to connect upstream within allowed time | Backend connectivity issue, not client leaving |
| `proxy_send_timeout` | Gap between writes to upstream exceeds threshold | Upstream receives request too slowly |
| `proxy_read_timeout` | Gap between reads from upstream exceeds threshold | Backend silent too long; not total request time |
| `send_timeout` | Gap between data writes to client exceeds threshold | Client reads slowly/stops reading; Nginx can close connection |

An API running 90 seconds while emitting data every 10 seconds might never hit `proxy_read_timeout 30s` because it measures **lack of progress between reads**, not total duration. Conversely, a backend waiting 35 seconds on a DB before sending any bytes can trigger a read timeout.

Timeouts can close upstream connections much like some client aborts, yet causes and fixes differ.

## 7. Closing the Connection Does Not Equal Canceling Backend Work

### 7.1. The Backend May Have Passed the Point of No Return

Suppose a payment flow:

~~~mermaid
sequenceDiagram
    participant C as Mobile client
    participant N as Nginx
    participant A as Payment API
    participant DB as Database
    C->>N: POST /payments, idempotency key
    N->>A: Forward request
    A->>DB: BEGIN + write transaction
    DB-->>A: COMMIT succeeded
    C-xN: Client timed out
    N--xA: Upstream may be closed
    Note over A: Commit already occurred; closing socket won't roll back
    C->>N: Retry with same idempotency key
    N->>A: Forward retry
    A-->>C: Return existing transaction result
~~~

The browser can show a network error while the transaction succeeded. Retrying from the client is sensible, and the backend must handle retries safely.

### 7.2. When the Backend Can React to Cancellation

If the runtime/framework/driver provides a **cancellation token** or request context, the backend can notice the closed connection and ask pending steps to stop:

- Stop unnecessary computation or I/O waits.
- Send a cancel signal to a database query if the driver supports it.
- Stop generating stream payloads or break polling loops.
- Release connections, locks, or temporary memory.

Still, signals do not always arrive immediately, and a successful "cancel" call does not prove a transaction did not commit. Steps may already have run, a queue may already hold a job, or work may run in a worker decoupled from the HTTP request. Backends must define clear **commit points** and business states.

### 7.3. Designing Idempotency for Requests with Side Effects

Useful practices:

1. **Idempotency key:** client sends a unique operation key (e.g., `Idempotency-Key` header); backend binds key to result with a unique constraint in storage.
2. **Explicit transactions:** define the commit point; check for duplicates inside the same transaction when appropriate.
3. **Queryable state:** if the client missed the response, it can poll `GET /jobs/{id}` or `GET /payments/{id}`.
4. **Conditional retries:** auto-retry only safe methods/endpoints; never let Nginx/clients duplicate side-effecting POSTs blindly.
5. **Durable persistence:** if work must finish reliably, enqueue into a proper job store rather than relying on an open socket.

A `POST` reusing an idempotency key needs a rule if the body differs from the original request. Normally reject conflicts explicitly rather than silently reusing keys for two different operations.

### 7.4. Asynchronous Job Pattern Suits Long Tasks Better Than Long HTTP Requests

For long-running work:

~~~text
POST /jobs (idempotency key)
    → Backend saves job to durable store
    → Returns 202 Accepted + job_id

GET /jobs/{job_id}
    → Returns queued/running/succeeded/failed status

GET /jobs/{job_id}/result
    → Returns result upon success
~~~

Status `202 Accepted` does not automatically guarantee the job was persisted; the implementation itself must commit the job before acknowledging. If the client disconnects after the job is saved yet before receiving `202`, the idempotency key lets it fetch/receive the existing job without creating a duplicate.

`proxy_ignore_client_abort on` can help a narrow case, yet **provides no durability, job retries, or job state** like an asynchronous architecture.

## 8. Specifics of SSE, WebSocket, gRPC, and Multiple Streams on One Connection

### 8.1. Server-Sent Events (SSE)

SSE is a long-lived HTTP response, typically `Content-Type: text/event-stream`. When the client closes `EventSource` or leaves the page, no listener remains. The backend should free event listeners, timers, and data sources on connection close; leaving `proxy_ignore_client_abort on` keeps upstream emitting events uselessly.

Typical configuration needed:

~~~nginx
location = /events {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Do not mistake `proxy_read_timeout 1h` for a cap on the entire SSE stream; periodic heartbeats from the backend keep the connection alive and detect failures. For streams that already sent HTTP 200 and a few events before the client left, access logs **may still record 200**, not necessarily 499.

### 8.2. WebSocket

WebSocket typically starts with HTTP/1.1 Upgrade and a `101 Switching Protocols` response. After handshake, the connection becomes a bidirectional stream, no longer a normal short request → HTTP body cycle.

~~~nginx
# Inside http { ... }:
map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}
~~~

~~~nginx
# Inside server { ... }:
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
    proxy_read_timeout 1h;
    proxy_pass http://127.0.0.1:9000;
}
~~~

When a client closes WebSocket cleanly, there may be a **Close frame**; when the network breaks, one side may simply see an abrupt socket close. On the backend, unsubscribe, clear session state, and free temporary data when the connection closes. After a successful handshake, Nginx may log status 101 even if the tunnel drops later. Do not equate 499 request counts with WebSocket disconnect counts.

### 8.3. gRPC

gRPC typically runs over HTTP/2, with each RPC on its own stream. A client can cancel an RPC using HTTP/2 mechanics, such as **RST_STREAM**; doing so does not necessarily close the TCP/TLS connection carrying other RPCs.

When Nginx proxies gRPC via `grpc_pass`, forwarding/cancellation must be tested for your module and version. A canceled RPC generally must be handled by the backend via an appropriate cancellation context; you cannot blindly rely on the **HTTP proxy module's** `proxy_ignore_client_abort` to govern every gRPC stream.

Additionally, gRPC returns business outcomes via `grpc-status` (usually in trailers), so an HTTP `:status=200` does not necessarily mean the RPC succeeded. When diagnosing, inspect gRPC client output, status trailers, and application logs—not just one HTTP access log line.

### 8.4. HTTP/2 and HTTP/3: Canceling One Stream Differs from Closing the Connection

In HTTP/2, many concurrent requests share one TLS connection. A client can reset one stream while others keep running. HTTP/3 has an analogous stream model over QUIC. Distinguish:

- **Stream cancellation:** a specific request was canceled.
- **Connection close:** the connection carrying one or more requests is no longer active.
- **Origin upstream connection close:** Nginx may use a different protocol/connection when speaking to the backend.

Do not assume "client canceled request" immediately closes a backend TCP socket at the exact same moment in every protocol model.

## 9. Lab: Comparing Both Client-Abort Policies

Example uses HTTP 8080 and a test backend at `127.0.0.1:9000`. Two endpoints `/slow` and `/slow-continue` both return responses after roughly 8 seconds, differing in whether client abort is ignored.

### 9.1. Standalone Nginx Configuration

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format cancel_trace
        'rid=$request_id request="$request" status=$status '
        'request_time=$request_time client="$remote_addr" '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time" '
        'body_bytes_sent=$body_bytes_sent '
        'request_completion="$request_completion"';

    upstream slow_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name stream.example.test;

        access_log /var/log/nginx/cancel-access.log cancel_trace;
        error_log /var/log/nginx/cancel-error.log info;

        location = /health {
            return 200 "nginx ready\n";
        }

        # Default path: prefer stopping upstream service when client leaves.
        location = /slow {
            proxy_ignore_client_abort off;
            proxy_read_timeout 20s;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://slow_backend;
        }

        # Test path: keep upstream open after client leaves.
        location = /slow-continue {
            proxy_ignore_client_abort on;
            proxy_read_timeout 20s;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://slow_backend;
        }

        # SSE stream: minimize buffering for timely event delivery.
        location = /events {
            proxy_ignore_client_abort off;
            proxy_buffering off;
            proxy_read_timeout 1h;
            proxy_pass http://slow_backend;
        }
    }
}
~~~

This is a **top-level nginx.conf** example. If your Nginx already has `events`/`http`, do not nest top-level blocks inside them. Requires log write permissions and the matching backend. These are **lab** endpoints; never expose `/slow-continue` publicly without access/resource controls.

### 9.2. Node.js Test Backend

You can run a small backend to observe **whether the handler keeps running** or **the upstream socket closed**. This snippet is standalone example code, not a file to create in the lesson module:

~~~javascript
const http = require('node:http');

http.createServer((req, res) => {
  const id = req.headers['x-request-id'] ?? 'no-id';
  console.log('start', req.url, id, Date.now());

  res.on('close', () => {
    // close can fire even when a response finishes normally.
    console.log('response close', req.url, 'finished=', res.writableFinished);
  });

  res.on('finish', () => {
    // finish only indicates writing to the stream system completed,
    // NOT proving the browser received and processed the whole body.
    console.log('response finish', req.url);
  });

  if (req.url === '/events') {
    res.writeHead(200, {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache'
    });
    res.write(': connected\n\n');

    let n = 0;
    const interval = setInterval(() => {
      res.write('data: tick ' + (++n) + '\n\n');
    }, 1000);
    res.on('close', () => clearInterval(interval));
    return;
  }

  setTimeout(() => {
    // Simulated work completes even if client left;
    // socket may be closed so response delivery is not assured.
    console.log('work completed', req.url, id, Date.now());
    if (!res.destroyed) {
      res.writeHead(200, {'Content-Type': 'application/json'});
      res.end(JSON.stringify({ok: true, id}));
    }
  }, 8000);
}).listen(9000, '127.0.0.1');
~~~

In practice, separate **finishing business processing** from **succeeding at writing the response**. This Node example deliberately lets the timer run to completion to prove closing a socket **is not an automatic task-cancellation command**. A production backend must manage resources and handle cancellation per its framework.

### 9.3. Testing with curl

Check configuration:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

If Nginx is managed by systemd and checks pass:

~~~bash
sudo systemctl reload nginx
~~~

First test the normal endpoint:

~~~bash
curl -i -H 'Host: stream.example.test' \
  http://127.0.0.1:8080/health
~~~

Use `--max-time 2` so the client stops waiting before the backend returns after 8 seconds:

~~~bash
curl -v --max-time 2 \
  -H 'Host: stream.example.test' \
  http://127.0.0.1:8080/slow

curl -v --max-time 2 \
  -H 'Host: stream.example.test' \
  http://127.0.0.1:8080/slow-continue
~~~

Expectations to verify, **not hard guarantees**:

| Observation | `/slow` (off) | `/slow-continue` (on) |
|---|---|---|
| Curl after 2s | Exits due to client-set timeout | Exits due to client-set timeout |
| Nginx knows client left | May log 499, depending on phase | May log client abort; finalize timing differs |
| Nginx → backend connection | Usually closed on client abort | May stay held until backend finishes |
| Simulated timer in backend | May still log `work completed` after 8s | May still log `work completed` after 8s |
| Client receives JSON after 8s | No | No |

With SSE:

~~~bash
curl -N -v --max-time 3 \
  -H 'Host: stream.example.test' \
  http://127.0.0.1:8080/events
~~~

The client may receive `data: tick ...` lines before the 3-second limit expires. Because HTTP 200 headers may already have been sent, access logs may not record 499 even though the stream was cut.

### 9.4. What Does the Lab Not Prove?

Even when the demo shows the backend kept running after a client abort, it **does not prove** every framework and database ignores cancellation. Some runtimes fire cancel signals early; others only detect closure on response writes. Conversely, if a backend stops early in a demo, that does not mean an already-committed transaction gets rolled back.

To confirm business safety, inspect **database or job state** after the client leaves and after a request retry.

## 10. Logging and Cross-Layer Tracing

### 10.1. Logging the Same Request ID at Nginx and Backend

A log format can include:

~~~nginx
log_format abort_audit
    'rid=$request_id host="$host" request="$request" '
    'status=$status request_time=$request_time '
    'client="$remote_addr" upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time" '
    'body_bytes_sent=$body_bytes_sent '
    'request_completion="$request_completion"';
~~~

And pass the request header to the backend:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

The backend should log that ID at start, on disconnect detection, before/after commit, and at handler exit. When a customer reports "payment failed," the correlation ID helps verify whether the request **already executed side effects**.

`$request_id` is generated per request at Nginx; a **fresh retry** normally gets a new request ID. Thus request IDs do not replace **idempotency keys**: to link one business operation across retries, use a dedicated business key and proper logging.

### 10.2. How to Read Key Variables

| Variable | What it shows | Inference limits |
|---|---|---|
| `$status` | Status Nginx logged for the request; may be 499 | Insufficient to prove backend stopped |
| `$upstream_status` | Status of upstream attempts | `-` may mean no response header yet; multiple values on retry |
| `$upstream_addr` | Which backend Nginx contacted | Does not state whether handler committed |
| `$request_time` | How long Nginx processed the request per log semantics | Does not necessarily match when user clicked Cancel |
| `$upstream_connect_time` | Time to establish upstream connection | Does not represent backend processing time |
| `$upstream_header_time` | Time until response headers arrived | Missing if response headers never arrived |
| `$upstream_response_time` | Time Nginx exchanged response with upstream; may hold multiple values | Not external business transaction duration |
| `$body_bytes_sent` | Body bytes Nginx logged as sent to client | Does not prove client app read/processed everything |
| `$request_completion` | `OK` if request completed per variable rules, otherwise may be empty | Does not replace app and connection-state checks |

Never impose a rigid rule like "499 always has `upstream_status=-`." Nginx may have received headers, retried, or sent partial body before the client closed; log contents depend on event order.

### 10.3. Illustrative Log Sequence

~~~text
12:00:00 Nginx:  rid=req-a start POST /api/payments
12:00:00 Backend: req-a received, begin transaction
12:00:02 Nginx:  rid=req-a client disconnected (499 may appear)
12:00:03 Backend: req-a transaction COMMIT
12:00:03 Backend: req-a cannot deliver response to former client
12:00:06 Client:  retry same operation with idempotency key
12:00:06 Backend: existing result returned, no second commit
~~~

What matters is not forcing Nginx and backend logs to match statuses, but determining **when side effects occurred**. If the backend committed and the client retries, the right behavior is returning the saved result without creating a second operation.

### 10.4. When 499 Comes from a Load Balancer Instead of the User

If a CDN has a 5-second origin timeout while Nginx/backend needs 10 seconds, the CDN may close the connection to Nginx at second 5. Nginx sees its client peer close and may log 499. In the CDN logs, the request may be **504** or another timeout code; the browser sees that code, **never seeing 499**.

Thus, in multi-tier systems compare:

- Browser/SDK timeouts.
- CDN/LB timeouts between client and Nginx.
- Nginx timeouts between proxy and upstream.
- Backend execution time and DB/worker limits.

Do not adjust Nginx's `proxy_read_timeout` solely because 499 appears if the real cause is an upstream CDN disconnecting sooner.

## 11. Retries, Load Balancing, and Duplicate Processing Risks

An upstream group with multiple backends:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_pass http://api_backend;
}
~~~

`proxy_next_upstream` permits trying another backend under certain conditions. However:

1. The client closing its connection **does not mean** Nginx should try the next backend.
2. Nginx cannot switch to another upstream after already sending part of a response to the client.
3. For non-idempotent requests already sent upstream, retry restrictions apply by default; enabling `non_idempotent` retries without deduplication risks duplicate side effects.
4. Retries across **client, CDN, Nginx, and app** can multiply. Each layer may assume the previous attempt failed upon missing a response even though the backend processed it.

If an API charges payments, creates orders, or sends emails, prioritize idempotency keys, transactions, and queryable status before expanding retry policies.

## 12. Resources, Security, and Operational Decisions

### 12.1. Do Not Keep Work Running Indefinitely After Users Leave

For CPU/DB-heavy endpoints, enabling `proxy_ignore_client_abort on` broadly can raise load from orphaned tasks with nobody waiting. Combine:

- `limit_req`, `limit_conn`, or per-account quotas to cap request volume.
- Request body limits such as `client_max_body_size`.
- Timeouts aligned with backend and client, without treating timeouts as a commit confirmation protocol.
- Worker pools/queues with concurrent job caps and controlled job cancellation.
- Internal networking and authentication on side-effecting endpoints.

These controls limit resource burn; they do not by themselves eliminate duplicate side effects.

### 12.2. Should Backend Work Be Canceled Immediately When a Client Leaves?

This depends on task characteristics:

| Task type | Generally suitable policy | Why |
|---|---|---|
| Search/read-only with immediate UI result | Try stopping early when client stops waiting | Saves CPU, I/O, and cost |
| SSE/subscriptions | Stop emitting, unsubscribe when client closes | No listener left; avoid leaks |
| Large regenerable reports | Cancel on leave or move to async jobs | Avoids long-held HTTP requests |
| Payment transactions | Idempotent, clear transaction, queryable status | Socket closure doesn't indicate commit outcome |
| Large uploads | Validate full body, checksums, temp files, atomic finalize | Avoids partial files/corrupt data |
| Durably accepted jobs | Execute via queue/job state; independent of socket | Users can return to fetch results |

No `on/off` toggle replaces proper business-level design for each case.

### 12.3. Do Not Make Canceled Connections the Sole Metric of "System Failure"

A customer clicking Cancel after changing their mind, a browser discarding prefetch requests, or a CDN closing connections on timeout are distinct cases. Dashboards should break down 499s by endpoint, user agent, upstream latency, network, and proxy tier instead of treating every 499 as a backend outage.

Even so, a sudden spike in 499s **coinciding** with rising backend times, slow DBs, or LB timeouts is a signal worth investigating.

## 13. Diagnostic Workflow Applicable in Production

When seeing many 499s or user reports of "I canceled, yet the task still ran," follow this order:

1. **Locate who left:** real client, CDN, or LB? Cross-check connection layers and timeouts.
2. **Identify timing:** before Nginx finished reading request body, waiting on upstream headers, or after response began?
3. **Compare `$status`, `$upstream_status`, `$upstream_addr`, and timings:** was backend called, were headers received, was body sent?
4. **Check `proxy_ignore_client_abort` in the exact location:** is it off/on, or inherited from a parent scope?
5. **Check buffering:** `proxy_request_buffering` for uploads, `proxy_buffering` for responses/SSE.
6. **Follow trace ID into backend:** when did connection close, did handler see cancellation, did work commit?
7. **Clarify business requirement:** should the task be canceled, run to completion, or move to a queue?
8. **Re-test with controlled abort points:** before backend, mid-processing, and after partial response.
9. **Test retries:** do duplicate side effects happen, and do idempotency keys work?
10. **Adjust timeouts/buffering/client-abort policies only after finding root cause**, monitoring performance and resources afterward.

### 13.1. Common Symptom Table

| Symptom | Possible cause | Next check |
|---|---|---|
| 499 rises alongside backend latency | Users or LB lose patience before backend replies | Compare `request_time`, upstream times, per-layer timeouts |
| 499 yet DB holds a transaction | Backend already committed or lacks cancellation support | Read transaction/idempotency logs; don't infer from socket |
| Upload canceled yet partial file remains | Request body streamed and backend wrote chunks | Checksums, temp files, atomic finalize, cleanup |
| SSE appears clumped | Response buffered at Nginx/framework/CDN | `proxy_buffering off` on exact endpoint, heartbeats |
| SSE cut yet log shows `status=200` | Headers sent before stream broke | Inspect bytes, stream close, and backend logs |
| WebSocket drops after 101 | Tunnel lost connection, timeout, or client closed | Close events, ping/pong, proxy timeouts |
| Backend keeps running with `proxy_ignore_client_abort off` | Closing upstream doesn't auto-abort handler/DB | Backend cancellation token and transaction boundaries |
| Backend stays busy too long with `on` | Nginx keeps upstream alive after client leaves | Enable only on needed endpoints; measure resources |
| Client sees 504 while origin logs 499 | Fronting proxy timed out and closed origin | Compare LB/CDN logs with Nginx and backend |
| 502/504 appears instead of 499 | Upstream error/timeout occurred before or independently of client abort | Error log and `$upstream_status` |
| Duplicate payment after retry | Client missed response even though earlier commit succeeded | Idempotency, unique constraints, job status |
| Cache hit without hitting upstream | Nginx served an eligible response from cache | `$upstream_cache_status`, cache key/TTL |

## 14. Exercises and Self-Check Questions

1. Nginx receives `POST /payments`, the backend commits, yet the client closes the connection before getting the response. Why can Nginx log 499 while the payment succeeded? How would you design retries?
2. Compare the effects of `proxy_ignore_client_abort off` and `on` on **upstream connections**, **backend resources**, and **whether the client receives the result later**.
3. A client cancels when Nginx has only received 20% of an upload body. With `proxy_request_buffering on` versus `off`, what might the backend have seen?
4. The backend finishes sending a 200 MB file to Nginx, yet the client downloads only 30 MB and cancels. Why can the backend report success and the access log not necessarily log 499?
5. Distinguish `proxy_request_buffering`, `proxy_buffering`, and `proxy_ignore_client_abort`. Build a table covering uploads, JSON APIs, and SSE.
6. Does `proxy_read_timeout 30s` mean the entire request must finish under 30 seconds? Explain using SSE emitting one event every 10 seconds.
7. Why can a client abort on HTTP/2 reset just one stream while keeping the TLS connection serving other requests?
8. For an upgraded 101 WebSocket, why can disconnects not always be counted via `$status=499`? Which resources should the backend free?
9. Why can gRPC show HTTP status 200 yet the request was canceled or failed? Which statuses/trailers and logs must be checked?
10. Write a `log_format` containing `$status`, `$upstream_status`, `$request_time`, `$upstream_response_time`, `$body_bytes_sent`, and `$request_id`. Use those fields to distinguish disconnects before headers from disconnects after body starts.
11. Client sets a 2s timeout, LB origin timeout is 5s, Nginx `proxy_read_timeout` is 30s, and backend takes 8s. Where does the connection close first? How can each layer's logs differ?
12. A backend does not check cancellation tokens, yet Nginx closed the upstream. Explain why SQL queries may continue running and what checkpoints can safely halt work.
13. Design a long report-creation API using `POST /jobs` + `GET /jobs/{id}`. When the `202` response is lost, how does the client know the job exists without creating a second job?
14. When `proxy_ignore_client_abort on` is set globally, a user sends 100 heavy compute requests and immediately cancels. Which resources stay occupied? Propose a limiting policy.
15. A request has status 499 yet `$upstream_status=200` in the log. Describe a plausible event sequence leading to this result and why you shouldn't assume the log is buggy.
16. Write a test plan covering three abort milestones: before the request body completes, after upstream starts processing, and after the client received part of the response. Choose Nginx and backend measurements to confirm each milestone.

When practicing, record **when the client canceled**, **when Nginx detected it**, **upstream connection state**, **backend task state**, **business commit point**, and **retry outcome** separately. A system handles cancellation reliably only when these states are designed and observed independently, rather than relying on the assumption that "closing a socket means the work definitely stopped."
