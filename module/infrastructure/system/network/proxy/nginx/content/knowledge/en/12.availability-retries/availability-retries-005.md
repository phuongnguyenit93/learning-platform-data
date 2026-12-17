# Distinguishing Connection Errors, Transfer Errors, and HTTP Error Responses

## 1. The Problem: Three Failures That Look Similar to Users

An API running behind Nginx normally follows this path:

~~~mermaid
flowchart LR
    C["HTTP/HTTPS Client"] --> N["Nginx\nreverse proxy"]
    N --> U["upstream API"]
    U --> A["Backend A"]
    U --> B["Backend B"]
~~~

When a client requests `GET /api/orders/42`, Nginx can encounter three distinct situations:

1. **Connection error:** failed to establish a connection to the backend—for example, the port is not listening, the network refuses it, or the connection times out.
2. **Data transfer error:** communication began, then failed while writing the request, waiting for/reading response headers, or receiving the response body.
3. **HTTP error response:** the backend functioned well enough to **return a valid HTTP response**, such as `HTTP/1.1 503 Service Unavailable` or `404 Not Found`.

These three categories differ in **when they happen**, **what signals Nginx observes**, **retryability**, and **what the client receives**. A 502 from Nginx does not prove the backend returned HTTP 502; conversely, a backend returning HTTP 503 does not prove the TCP connection failed.

This lesson belongs to the **Availability and Retries** chapter of the **NETWORK_PROXY_NGINX** module. Learners apply this knowledge when configuring Nginx as a web server/reverse proxy with virtual hosts, `location`, `upstream`, and load balancing; these conclusions also affect TLS/HTTPS, caching, WebSocket, gRPC, access/rate limits, logging, and service diagnostics.

### Learning Objectives

After this lesson, you will be able to:

1. Pinpoint whether a failure occurred during TCP/TLS connect, sending the request, receiving HTTP response headers, or streaming the response body.
2. Distinguish **Nginx-generated 502/504** from **backend-returned 4xx/5xx statuses**.
3. Use `proxy_next_upstream`, `proxy_next_upstream_tries`, `proxy_next_upstream_timeout`, and timeouts deliberately.
4. Explain why retries can make sense for read requests yet be dangerous for write operations with side effects.
5. Understand the relationship between `max_fails`, `fail_timeout`, `backup`/`down` servers, and passive failures.
6. Read `$status`, `$upstream_status`, `$upstream_addr`, and error logs together to locate the root error.
7. Reproduce failures using an Nginx + Node.js lab with multiple control cases.

## 2. Stages Nginx Passes Through When Proxying a Request

To classify a failure, identify how far the request progressed:

~~~mermaid
flowchart TD
    A["Client request arrives at Nginx"] --> B["Select server/location"]
    B --> C["Select upstream peer"]
    C --> D["TCP connect to backend"]
    D --> E{"Upstream uses TLS?"}
    E -->|"Yes"| F["TLS handshake"]
    E -->|"No"| G["Send HTTP request"]
    F --> G
    G --> H["Wait for and read response headers"]
    H --> I["Receive/forward response body"]
    I --> J["Complete response to client"]
    D -. "Cannot connect" .-> X["Connect error / timeout"]
    F -. "Handshake fails" .-> X
    G -. "Send fails" .-> Y["Send error / timeout"]
    H -. "Timeout, early close, bad header" .-> Z["Read-header error / timeout"]
    H -. "Valid HTTP 4xx / 5xx" .-> W["HTTP error response"]
    I -. "Stream broken / body idle" .-> V["Body transfer interrupted"]
~~~

Not every failure allows Nginx to try another backend. In particular, Nginx cannot "start a fresh response" to the client once it has **already sent response headers or part of the body**.

### Classification by Origin and Evidence

| Scenario type | Example | What Nginx sees | Meaning |
| --- | --- | --- | --- |
| Connection refused | Backend not listening on port | `connect() failed (111: Connection refused)` on Linux, or equivalent code | No HTTP response from backend. |
| Connection timeout | Firewall drops packets / network issue | `upstream timed out ... while connecting to upstream` | Could not establish connection within limit. |
| Upstream TLS failure | Wrong SNI, CA, or certificate | `SSL_do_handshake() failed` or TLS verification error | TCP may have opened, but no valid HTTP response yet. |
| Request send failure | Upstream socket closes while Nginx sends headers/body | Error log during sending request | Backend may have received **part** or all of the request. |
| Missing response headers | Backend hangs or closes early | `upstream timed out ... while reading response header` or `upstream prematurely closed connection` | No complete HTTP response to forward. |
| Invalid response header | Upstream sends non-HTTP bytes | `upstream sent invalid header` / `invalid_header` case | Upstream protocol error, no valid HTTP response. |
| HTTP 503 response | Backend sends valid status line and headers | `$upstream_status` has value 503 | **Application/gateway response**, not necessarily a socket error. |
| Interrupted mid-body | Backend sends 200 and partial body then resets | Upstream read error while response is streaming | Client may see **200 + truncated body**. |
| Client disconnects | Browser closes tab, client-side timeout | Nginx may log `499` | Does not imply upstream failed. |

These error log lines are common illustrative forms, not guaranteed verbatim across all OSes/Nginx versions. To pinpoint the source of a specific 502/504, examine both access logs and error logs.

## 3. Connection Errors: Unable to Exchange HTTP with Upstream

### 3.1. Connection Refused

Suppose Nginx is configured with:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000;
}
~~~

Yet no process is listening on `127.0.0.1:4000`. The OS can reject the TCP connect attempt immediately. Nginx normally generates **502 Bad Gateway** if no usable backend remains to try.

**Investigation signal:**

~~~text
connect() failed (111: Connection refused) while connecting to upstream
~~~

This is a **connection error**. The backend did not send HTTP status 502; the 502 seen by the client was usually generated by Nginx because it could not communicate validly with upstream.

Verify from **Nginx's own network namespace**:

~~~bash
curl -i --connect-timeout 2 http://127.0.0.1:4000/health
sudo ss -ltnp
~~~

If Nginx runs in container A and the API runs in container B, `127.0.0.1` is **container A's** loopback, not B's. Use the service hostname or internal address reachable from container A.

### 3.2. Connect Timeout

If the network drops SYN packets or the path silently drops traffic, Nginx waits up to `proxy_connect_timeout`:

~~~nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_pass http://10.0.1.11:4000;
}
~~~

`proxy_connect_timeout` limits **establishing a connection to upstream**, not total API execution time. Upon expiration, Nginx can generate **504 Gateway Timeout** if no response was sent and no other peer can/will be tried. Actual timing also depends on the OS, protocol, and connection setup.

**Distinctions:**

- **Connection refused:** typically fails fast because the endpoint rejects the connection.
- **Connect timeout:** waits until expiration because connection setup never completes.
- **DNS resolve failure:** fails locating the backend address before or during connection prep; never mislabel this as "API returned 503."
- **TLS handshake failure:** the TCP socket may have connected, yet the secure channel to the backend failed.

### 3.3. When Nginx Proxies HTTPS to a Backend

~~~nginx
location /api/ {
    proxy_pass https://api.internal.example;

    proxy_ssl_server_name on;
    proxy_ssl_name api.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
}
~~~

This example requires real certificates, CA, and DNS, and `proxy_pass` must target the right backend. If the upstream certificate has the wrong name or is untrusted, adjusting `proxy_read_timeout` will not fix the root cause.

**Client → Nginx HTTPS** and **Nginx → backend HTTPS** are two separate hops. A valid public certificate on Nginx does not prove the backend certificate is valid.

## 4. Request Transfer Errors: Nginx Sending Data to the Backend

Errors can occur after a connection is established but before the backend finishes receiving the request.

Suppose a client sends a POST with a large body:

~~~http
POST /api/upload HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream
Content-Length: 10485760
~~~

Nginx must transfer headers/body upstream. If the backend closes the socket mid-transfer or stops reading for too long, Nginx can hit:

- Error while **sending request to upstream**.
- `proxy_send_timeout` expiration.
- Connection reset by peer.
- Cases where upstream already received the body or partially processed it before Nginx noticed the error.

### `proxy_send_timeout` Is Not a Total Upload Timeout

~~~nginx
location /api/upload {
    proxy_pass http://127.0.0.1:4000;
    proxy_send_timeout 30s;
}
~~~

`proxy_send_timeout` measures the wait **between two successive write operations to upstream**. It is not a cap saying "uploads cannot exceed 30 seconds." If upstream keeps reading and Nginx keeps writing successfully, total duration can exceed 30 seconds.

### Request Buffering Changes Retry Capability

Nginx normally can **read and buffer the request body** from the client before sending upstream when `proxy_request_buffering` is on:

~~~nginx
proxy_request_buffering on;
~~~

When set to:

~~~nginx
proxy_request_buffering off;
~~~

Nginx can begin streaming the request body to the backend immediately as it arrives from the client. Once **sending the request body to an upstream has started**, switching to another upstream is constrained: you cannot arbitrarily rewind a partially streamed body.

Even when the body can technically be re-sent, **business safety** is separate. The backend may have created a resource or committed a transaction before the connection broke. Therefore, never automatically retry POST/PUT/PATCH simply because "the connection dropped."

## 5. Response-Header Read Errors: Backend Has Not Returned Valid HTTP

After sending the request, Nginx waits for the upstream's status line and response headers.

### 5.1. Backend Stays Silent Too Long

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000;
    proxy_read_timeout 10s;
}
~~~

If the backend sends no response bytes within `proxy_read_timeout`, Nginx can log:

~~~text
upstream timed out (110: Connection timed out) while reading response header from upstream
~~~

If unable to retry or no suitable upstream remains, Nginx normally generates **504 Gateway Timeout** when headers have not yet been sent to the client.

`proxy_read_timeout` is not the maximum duration of the entire request. It measures the wait **between two successive read operations from upstream**. A stream emitting small chunks continuously can run for hours without hitting this timeout; conversely, an API stalling during processing before sending headers can expire after 10 seconds.

### 5.2. Backend Closes Connection Before Headers

The backend accepts TCP but crashes/closes before sending an HTTP response:

~~~text
upstream prematurely closed connection while reading response header from upstream
~~~

There is no valid HTTP status from the backend. Nginx normally treats this as an upstream error while reading response headers; if unretryable, the client may see 502. **Do not** infer that the application returned HTTP 502.

### 5.3. Invalid Headers

If the backend sends a response violating HTTP syntax—for example, bytes from another protocol on a port Nginx expects to speak HTTP—Nginx cannot parse response headers:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000;
}
~~~

Common causes:

- Proxying plain HTTP to a backend port **expecting TLS**.
- Proxying to a port serving a non-HTTP custom protocol.
- Backend writing malformed status lines/headers to the socket.
- An intermediary proxy sending an incompatible handshake sequence.

This differs from a **valid HTTP 500**: in a valid HTTP 500, upstream sent syntactically valid HTTP status and headers that Nginx can parse. `invalid_header` in `proxy_next_upstream` covers cases where Nginx fails to receive valid response headers.

## 6. HTTP Error Responses: Backend May Still Be Functioning Normally

A backend can intentionally return:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Retry-After: 30

{"error":"maintenance"}
~~~

This is a **valid HTTP response**. Nginx connected, sent the request, and received a status code. Causes can be application maintenance, quotas, unstable dependencies, or deliberate policy.

Examples to distinguish:

| Status returned by backend | Typical meaning | Proves backend lost connectivity? |
| --- | --- | --- |
| `400 Bad Request` | Invalid request per API | No. |
| `401 Unauthorized` | Missing or invalid authentication | No. |
| `403 Forbidden` | Insufficient permission | No. |
| `404 Not Found` | Resource/route not found | No. |
| `429 Too Many Requests` | Policy-based rate limit | No. |
| `500 Internal Server Error` | Application failed to process request | No. |
| `502 Bad Gateway` | Possibly returned by an upstream gateway behind backend | No; distinguish backend-sent 502 vs. Nginx-generated |
| `503 Service Unavailable` | Service temporarily unavailable | No. |
| `504 Gateway Timeout` | An upstream gateway further back may have timed out | No; can be a valid status from a downstream gateway |

**An HTTP 5xx code does not automatically mean "the network is broken."** If a backend returns 503 with `Retry-After`, application behavior and retry decisions should inspect that contract, not just the number 503.

### `$status` Differs from `$upstream_status`

- `$status`: HTTP status Nginx records **on the client side**.
- `$upstream_status`: status associated with **upstream interactions**, if any.
- `$upstream_addr`: upstream addresses Nginx contacted.

Example:

~~~text
status=503 upstream_status=503 upstream_addr=10.0.1.11:4000
~~~

This matches an upstream returning 503 and Nginx forwarding it to the client, though you still verify with error logs, config, and response body.

~~~text
status=502 upstream_status=502 upstream_addr=10.0.1.11:4000
~~~

This is **not enough** by itself to prove the backend sent a 502 status line: Nginx can record a failed upstream attempt and generate the error accordingly. Cross-check error logs (e.g., `connect() failed`), backend logs, and intercept/retry settings.

### `proxy_intercept_errors` Is Not Retry

By default, Nginx HTTP proxy normally forwards backend error responses to the client unless configured otherwise. When using:

~~~nginx
proxy_intercept_errors on;
error_page 503 = @maintenance;
~~~

Nginx can intercept a 503 response from upstream and handle it via `error_page`, for instance:

~~~nginx
location @maintenance {
    default_type text/plain;
    return 503 "Temporarily unavailable\n";
}
~~~

This **replaces response generation inside Nginx**, rather than automatically trying another backend. `proxy_next_upstream` is a separate mechanism for trying another upstream peer when conditions allow.

## 7. Nature of the Three Common Timeouts

Placed inside an HTTP `location`:

~~~nginx
location /api/ {
    proxy_pass http://api_pool;

    proxy_connect_timeout 2s;
    proxy_send_timeout 15s;
    proxy_read_timeout 30s;
}
~~~

| Directive | Stage | When does it expire? | Does not mean |
| --- | --- | --- | --- |
| `proxy_connect_timeout 2s` | Establishing upstream connection | Connection does not complete within limit | Total request may only run 2 seconds |
| `proxy_send_timeout 15s` | Sending request to upstream | Gap between writes grows too long | Upload body max 15 seconds |
| `proxy_read_timeout 30s` | Reading upstream response | No new data arrives across a read interval | Response must complete within 30 seconds |

Besides these three timeouts:

- `client_body_timeout` relates to Nginx reading the request body **from the client**.
- `send_timeout` relates to Nginx **sending the response to the client** when the client stops reading in time.
- `keepalive_timeout` applies to idle keepalive connections between requests; it is not a total timeout for an active SSE stream.
- LBs, CDNs, ingress controllers, and backend frameworks can impose separate **idle timeouts** or **hard deadlines**. A public HTTPS request cut at 60 seconds is not necessarily `proxy_read_timeout` if the backend is still emitting data.

To pinpoint exactly which timeout fired, check the **stage** in the error log, timestamp of the last byte, and every hop on the path.

## 8. proxy_next_upstream: When May Nginx Try Another Peer?

Example configuration:

~~~nginx
upstream api_pool {
    server 10.0.1.11:4000;
    server 10.0.1.12:4000;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;

        proxy_connect_timeout 2s;
        proxy_send_timeout 10s;
        proxy_read_timeout 15s;

        proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
~~~

This is an illustrative configuration; substitute real backend IPs and verify API safety. Nginx can try another server when **the failure matches a condition**, **another suitable server exists**, **no response has been sent to the client**, and **retry limits do not block it**.

### Main Parameters of proxy_next_upstream

| Parameter | Meaning | Category |
| --- | --- | --- |
| `error` | Error connecting to upstream, passing request, or reading response header | Connection/transfer/header error |
| `timeout` | Timeout while connecting, passing request, or reading response header | Wait timeout before valid response |
| `invalid_header` | Upstream returned empty/invalid response header | Response-header protocol error |
| `http_500` | Upstream returned HTTP 500 | Valid HTTP status; retried only if specified |
| `http_502` | Upstream returned HTTP 502 | Valid HTTP status; retried only if specified |
| `http_503` | Upstream returned HTTP 503 | Valid HTTP status; retried only if specified |
| `http_504` | Upstream returned HTTP 504 | Valid HTTP status; retried only if specified |
| `http_429` | Upstream returned HTTP 429 | Valid HTTP status; weigh Retry-After/quotas |
| `non_idempotent` | Permits retrying non-idempotent requests in cases Nginx normally restricts once sent upstream | Duplicate side-effect risk; do not enable blindly |
| `off` | Disables passing requests to the next peer | Disables upstream retries |

An important note on **counting an attempt as failed** for passive health: in the HTTP proxy module, `error`, `timeout`, and `invalid_header` are treated as unsuccessful attempts per upstream management rules even if omitted from `proxy_next_upstream`; statuses such as 500/502/503/504/429 count as failures only when explicitly listed. `http_403` and `http_404` are not counted as failures under that mechanism.

**This does not mean every HTTP 500 is retried by default.** The standard default for `proxy_next_upstream` in HTTP proxying is `error timeout`. Declare explicit statuses only when you have clear operational justification.

### When the Backend Returns 503 Yet Nginx Still Returns 503

If `http_503` is not configured, no suitable peer remains, or response data has started sending to the client, Nginx forwards the 503 to the client instead of retrying. A 503 status **does not automatically force** selecting a `backup` server.

### When an HTTP Status Reflects Intentional Application Errors

For example, 429 expresses a per-user quota. Retrying 429 on another replica can:

- Defeat limits if quota state is not shared.
- Increase cluster-wide load.
- Violate `Retry-After` signals or the API contract.

Therefore, never enable `http_429` merely to "lower 429s" on a dashboard. Understand whether rate limiting lives at Nginx, CDN, or backend, along with its keys and shared state, before deciding.

## 9. Retry Limits: Attempts, Time, and When Response Starts

### `proxy_next_upstream_tries`

~~~nginx
proxy_next_upstream_tries 2;
~~~

Caps the number of upstream attempts for a request, including the initial attempt under the module's counter semantics. A value of 2 **does not mean initial attempt plus two extra retries**. If fewer usable peers exist, actual attempts can be fewer.

### `proxy_next_upstream_timeout`

~~~nginx
proxy_next_upstream_timeout 5s;
~~~

Caps the time allotted to passing the request to the next server under the proxy mechanism, not a global deadline guaranteeing an end-to-end request finishes in exactly 5 seconds. Per-stage timeouts, client limits, retry conditions, and response transmission all affect total duration.

### Cannot Retry After Response Data Has Been Sent to the Client

Suppose backend A sends:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

part-1
~~~

Then A's socket resets before `part-2` arrives. Once Nginx has sent status 200 or part of the body to the client, it **cannot switch to backend B and emit a new HTTP response** on the same request without breaking the protocol.

The client may see **200 with a truncated body**, a stream read error, or premature termination. Nginx can log an upstream error in the error log. Do not expect `proxy_next_upstream error timeout` to rescue mid-body failures.

**With buffered responses**, Nginx may not have flushed every byte to the client immediately, yet you must not generalize that any mid-body error can always be retried safely. HTTP proxy retry rules center on errors prior to receiving/completing response headers and before sending response data to the client; truncated-body behavior depends on module, buffering, and timing.

## 10. Why Retrying GET/HEAD Differs from POST/PATCH

A read request like `GET /products/42` normally **produces no business side effects** per the HTTP contract, so when a connect timeout occurs before a response, retrying on another backend can make sense if both share identical data.

Conversely, `POST /orders` may have already written an order before failing while sending the response:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant B as Backend B
    C->>N: POST /orders
    N->>A: POST /orders
    A->>A: Order written successfully
    A--xN: Connection drops before response
    Note over N: Uncertain whether commit occurred
    N-->>C: Error or uncertain outcome
    Note over N,B: Blind retry to B can create duplicate order
~~~

Even GET is not guaranteed idempotent if an application violates the contract—for instance, a GET endpoint executing a payment. Conversely, a POST API with an **idempotency key**, transaction log, and deduplication can be designed to retry more safely.

### Do Not Enable `non_idempotent` Carelessly

~~~nginx
# Use only if proven business-safe and operationally justified.
proxy_next_upstream error timeout non_idempotent;
~~~

Nginx normally restricts retrying non-idempotent requests (such as POST, LOCK, PATCH) once they have been sent to an upstream, unless `non_idempotent` is explicitly configured. This is a **technical guardrail**, not a guarantee that retrying is safe if the backend partially processed the request.

Checklist before retrying write operations:

1. Does the backend enforce a unique idempotency key per business intent?
2. Do all replicas share the deduplication/transaction state?
3. Does the client handle "commit outcome unknown" and reconcile state?
4. Can the request body be re-sent in full, especially with `proxy_request_buffering off`?
5. Do retry limits and deadlines prevent cascading load during incidents?
6. Does the API return 429/503 with `Retry-After` that proxies should honor?

**Retrying is both a business and a networking decision**, not just a directive to "reduce 5xxs."

## 11. Passive Health, max_fails, fail_timeout, and backup

An Nginx upstream group can track server-selection state based on observed request failures:

~~~nginx
upstream api_pool {
    zone api_pool 64k;

    server 10.0.1.11:4000 max_fails=2 fail_timeout=15s;
    server 10.0.1.12:4000 max_fails=2 fail_timeout=15s;
    server 10.0.1.13:4000 backup;
}
~~~

- `max_fails=2`: threshold of unsuccessful attempts within the server's evaluation window.
- `fail_timeout=15s`: window for counting failures and period during which the server is temporarily deemed unavailable after hitting the threshold.
- `backup`: standby server selected when primary servers are unavailable per selection rules.
- `zone`: shares upstream state across workers where supported by the Nginx edition and module.
- `down`: permanently marks a server excluded by configuration; does not clear automatically when the server recovers.

A single HTTP 404 from backend A **does not** remove A and promote C to active. Conversely, multiple connect/header-read failures counted as unsuccessful can temporarily exclude primaries, after which the backup is used.

### Failover Reasoning Order

~~~mermaid
flowchart TD
    A["Request enters upstream group"] --> B["Select available primary"]
    B --> C{"Attempt failed?"}
    C -->|"No"| D["Return response"]
    C -->|"Yes"| E{"Matches proxy_next_upstream?"}
    E -->|"No"| F["Return error or current response"]
    E -->|"Yes"| G{"Other peer exists, client response unsent,\ntries/deadline left, safe method?"}
    G -->|"Yes"| H["Try next peer"]
    G -->|"No"| F
    H --> I["Another primary; backup if primaries unavailable"]
    I --> C
~~~

**Do not assume** that if A returns 503 once, Nginx will definitely use B or backup C. You must check `proxy_next_upstream`, failure counting, passive health, remaining peers, request method, buffering, and whether response data was already sent to the client.

### When a Pool Has Only One Server

For an upstream group with only a single server as evaluated by Nginx, `max_fails` and `fail_timeout` may not take effect the way they do with multiple candidate peers. Therefore, test passive failures using a pool with multiple candidates or check version documentation; do not infer health tracking from a one-peer pool.

## 12. Observing Failures: What Should Be Logged in the Access Log?

Nginx HTTP proxy exposes variables that distinguish error types:

~~~nginx
# Inside the http context.
log_format upstream_failure_trace
    'host=$host method=$request_method uri="$request_uri" '
    'client_status=$status '
    'upstream_addr="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" response="$upstream_response_time" '
    'total="$request_time"';
~~~

Apply in the server block:

~~~nginx
access_log /var/log/nginx/upstream-failure-trace.log upstream_failure_trace;
error_log /var/log/nginx/upstream-failure-error.log warn;
~~~

| Variable | Interpretation | Pitfall |
| --- | --- | --- |
| `$status` | Status Nginx returned to the client. | May be generated by Nginx or forwarded from upstream. |
| `$upstream_status` | Statuses tied to upstream attempts. | On early upstream errors or retries, format does not always match a single backend HTTP status line. |
| `$upstream_addr` | Actual peers Nginx contacted. | May contain multiple addresses separated per attempt/group. |
| `$upstream_connect_time` | Time to establish upstream connection. | Not total request processing time. |
| `$upstream_header_time` | Time until response headers arrived from upstream. | May be empty if failure occurred before valid headers. |
| `$upstream_response_time` | Time spent receiving/handling upstream response per module measurement. | For long SSE/WebSocket/streams, can be large without each event being slow. |
| `$request_time` | Request lifetime up to log write. | Includes slow clients, retries, streaming, and other hops. |

When Nginx tries multiple upstreams for one request, `$upstream_addr` and `$upstream_*` variables can contain **multiple elements**, matching those attempts. Do not parse the whole string as a single IP or single number in metrics pipelines.

**Pinpointing the root error requires the error log:** an access log with `status=502` cannot distinguish connection refused, reset, invalid HTTP header, and backend-returned HTTP 502. Messages like `while connecting to upstream`, `while sending request to upstream`, or `while reading response header from upstream` provide critical stage evidence.

### Distinguishing 499 from Upstream Failures

Nginx can log `499` when **the client closes the request before Nginx finishes sending the response**. With SSE streams or users closing tabs, 499 can reflect normal user actions; on short APIs, 499 can reflect a client timeout. It does not by itself prove the backend is down.

If the failure occurs on the **Nginx → client** side—for example, client disconnect or failing to read body—inspect downstream-related logs rather than lumping it into upstream read errors.

## 13. Hands-On Lab: Four Reproducible Failure Scenarios

This lab uses an Nginx instance at `127.0.0.1:18080` and a Node.js backend at `127.0.0.1:19081`. Dedicated routes on Node intentionally:

- Return a normal `200` response.
- Return a completely valid HTTP `503` response.
- Delay headers to trigger `proxy_read_timeout`.
- Send a partial body and then disconnect or go silent.

Port `127.0.0.1:19099` is reserved as a **connection-refused target**: verify **no service is listening on this port** before running the lab.

**These are illustrative lesson snippets** for learners to run on a dedicated test machine; do not create extra files inside the module directory beyond the assigned files.

### 13.1. Node.js Backend Generating Failure Scenarios

Save the following as `failure-demo.js` in a practice directory:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/lab/ok") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("backend-ok\n");
    return;
  }

  if (url.pathname === "/lab/http503") {
    res.writeHead(503, {
      "Content-Type": "text/plain",
      "Retry-After": "15"
    });
    res.end("backend-maintenance\n");
    return;
  }

  if (url.pathname === "/lab/slow-headers") {
    // Do not send response headers for 5 seconds.
    const timer = setTimeout(() => {
      if (!res.destroyed) {
        res.writeHead(200, { "Content-Type": "text/plain" });
        res.end("headers-were-delayed\n");
      }
    }, 5000);
    res.on("close", () => clearTimeout(timer));
    return;
  }

  if (url.pathname === "/lab/body-idle") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("part-1\n");
    // Headers + partial body sent; stay silent longer than Nginx timeout.
    const timer = setTimeout(() => {
      if (!res.destroyed) res.end("part-2\n");
    }, 5000);
    res.on("close", () => clearTimeout(timer));
    return;
  }

  if (url.pathname === "/lab/body-cut") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.write("partial-response\n");
    // Simulate upstream resetting the connection mid-response.
    setTimeout(() => res.destroy(), 300);
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain" });
  res.end("backend-not-found\n");
});

server.listen(19081, "127.0.0.1", () => {
  console.log("Backend on http://127.0.0.1:19081");
});
~~~

Run in a lab terminal:

~~~bash
node failure-demo.js
~~~

**Node.js version note:** the example uses `new URL` and the `node:http` module from modern Node releases; older environments may require adjusting the import. This is a test backend without authentication, rate limiting, or production hardening.

### 13.2. Nginx Lab: Intentionally Disable Retry to Classify Errors

Place inside a file `include`d by Nginx within the `http` context:

~~~nginx
log_format failure_lab
    'host=$host request="$request" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'total="$request_time"';

server {
    listen 127.0.0.1:18080;
    server_name failure.lab.test;

    access_log /var/log/nginx/failure-lab-access.log failure_lab;
    error_log  /var/log/nginx/failure-lab-error.log info;

    location /lab/ {
        proxy_pass http://127.0.0.1:19081;

        # Do not mask errors with retries in the classification experiment.
        proxy_next_upstream off;
        proxy_intercept_errors off;

        proxy_connect_timeout 2s;
        proxy_send_timeout 2s;
        proxy_read_timeout 2s;

        # Allows observing partial body immediately at the client.
        proxy_buffering off;
        gzip off;
    }

    location /connect-refused/ {
        # Ensure port 19099 has no listener.
        proxy_pass http://127.0.0.1:19099;
        proxy_next_upstream off;
        proxy_connect_timeout 2s;
    }
}
~~~

Timeouts are kept very short to observe failures quickly in the lab, **not recommended production values**. Disabling response buffering helps reproduce receiving status 200 followed by a truncated body, though it does not guarantee every application write maps 1:1 to a single TCP packet.

If the target file is included inside `http`, do not nest another `http { ... }` block. Avoid conflicting `listen`/`server_name` directives and choose different ports if the lab conflicts.

### 13.3. Syntax Check and Config Reload

On Linux with systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Reload only if `nginx -t` succeeds**; if the service is stopped, start it according to your environment. Containers without systemd require the appropriate reload procedure. Verify Nginx listens on `127.0.0.1:18080`, Node listens on `127.0.0.1:19081`, and **no** listener exists on `19099`.

You can test the backend directly:

~~~bash
curl -i http://127.0.0.1:19081/lab/ok
~~~

### 13.4. Case A: Successful Response

~~~bash
curl -i --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/ok
~~~

Expect HTTP 200 and body:

~~~text
backend-ok
~~~

`$upstream_addr` points to port 19081. This is the control baseline proving Nginx and the backend can communicate normally.

### 13.5. Case B: Connection Error

~~~bash
curl -i --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/connect-refused/
~~~

With nothing listening on port 19099, expect **502 Bad Gateway**. In the error log, look for `connect() failed`. The Node backend never participated in this request.

**Conclusion:** the 502 response was generated by the gateway failing to connect to the backend, not Node returning HTTP 502.

### 13.6. Case C: Backend Returns Valid HTTP 503

~~~bash
curl -i --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/http503
~~~

Expected client output:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: text/plain

backend-maintenance
~~~

Nginx forwards the response from Node because `proxy_intercept_errors off` and `proxy_next_upstream off`. The network path is operating completely normally. In logs, `$upstream_status` shows 503; the error log need not contain connection errors.

**Conclusion:** this is an **HTTP-layer** error with a valid status line from the backend.

### 13.7. Case D: Timeout Before Response Headers

~~~bash
curl -i --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/slow-headers
~~~

Node intentionally waits 5 seconds before sending headers, while Nginx has `proxy_read_timeout 2s`. Nginx normally returns **504 Gateway Timeout** when no response has been sent to the client. The error log may record `upstream timed out ... while reading response header`.

**Conclusion:** Nginx connected to Node, yet did not receive response headers before timeout; Node did not actively return HTTP 504.

### 13.8. Case E: Timeout Mid-Response Body

~~~bash
curl -i -N --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/body-idle
~~~

Node returns HTTP 200, sends `part-1`, and goes silent for 5 seconds. Because Nginx uses `proxy_read_timeout 2s`, it can close the response mid-stream before `part-2`.

You may observe **HTTP 200 with an incomplete body**, while curl reports a truncated stream depending on HTTP framing and version. **Do not expect Nginx to switch status 200 to 504** after response headers have already been sent.

### 13.9. Case F: Upstream Closes Socket Mid-Body

~~~bash
curl -i -N --resolve failure.lab.test:18080:127.0.0.1 \
  http://failure.lab.test:18080/lab/body-cut
~~~

Node sends `partial-response` and actively destroys the socket. Nginx can log `upstream prematurely closed connection` while reading the response body and close the client side. Depending on flushing, the client can see status 200 with a truncated body or a transfer error. This is a **post-headers error**, with no automatic opportunity to retry.

### 13.10. Correlate Results with Logs

~~~bash
sudo tail -n 80 /var/log/nginx/failure-lab-access.log
sudo tail -n 80 /var/log/nginx/failure-lab-error.log
~~~

Expected result table:

| Request | Did backend receive HTTP? | Primary failure source | What client may see |
| --- | --- | --- | --- |
| `/lab/ok` | Yes | No error | 200 with full body |
| `/connect-refused/` | No | Connect refused | 502 generated by Nginx |
| `/lab/http503` | Yes, returned valid 503 | Backend HTTP response | 503 with backend body |
| `/lab/slow-headers` | Received request; headers too slow | Upstream read timeout before headers | 504 generated by Nginx |
| `/lab/body-idle` | Yes, sent 200 and partial body | Upstream read timeout after headers | 200 then stream cut |
| `/lab/body-cut` | Yes, sent 200 and partial body | Upstream reset/close mid-body | 200 then truncated body or stream error |

**Do not treat the exact status of mid-body truncation cases as identical across every environment.** Buffering, client HTTP version, TLS, byte flush timing, and how the backend closes sockets can alter observations. The goal is distinguishing **the failure stage**, not forcing a single status code.

## 14. Lab Extension: Testing Retries Between Two Backends

Once each failure is clear with `proxy_next_upstream off`, you can test failover in **a separate lab** using a second healthy backend.

Example group:

~~~nginx
upstream retry_pool {
    server 127.0.0.1:19099 max_fails=1 fail_timeout=10s;
    server 127.0.0.1:19081 max_fails=1 fail_timeout=10s;
}
~~~

Inside an HTTP location:

~~~nginx
location /retry/ {
    proxy_pass http://retry_pool;

    proxy_connect_timeout 1s;
    proxy_read_timeout 2s;
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
}
~~~

**This illustrates the mechanism and does not guarantee the first request always hits port 19099.** With round robin, upstream state, and multiple workers, some requests land straight on the healthy Node instance. Over enough requests, check `$upstream_addr`: a line can show Nginx contacted 19099 and then tried 19081 when conditions allowed.

Note that because the location's `proxy_pass` has **no URI part**, the backend receives `/retry/...` instead of stripping the prefix. If the lab backend only defines `/lab/...`, design the URI mapping intentionally before claiming failover succeeded. For clear testing, use a URI where Node returns an intentional 404 or configure a shared endpoint across both backends before judging bodies. Never evaluate failover by status 200 alone.

### Why Do Logs Show Multiple Upstream Values?

A single request can try backend A, fail, and then try backend B. Upstream variables can represent the chain:

~~~text
upstream_addr="127.0.0.1:19099, 127.0.0.1:19081"
upstream_status="502, 200"
~~~

This is an **illustrative format**, not guaranteed output: how Nginx logs attempts depends on the failure point and configuration. Use the error log to identify whether the first attempt was connection refused or another error; client status can be 200 if the retry succeeded and nothing had been sent earlier.

## 15. Factors That Complicate Retries and Error Classification

### 15.1. Wrong Virtual Host and URI

A 404 response can hit **the right upstream with the wrong URI**, e.g., an unexpected trailing slash in `proxy_pass`, `rewrite last/break` picking a different location, or an incorrect `Host` header. Do not call every 404 an unhealthy backend.

### 15.2. DNS and Upstream TLS

When `proxy_pass` uses variables for the backend hostname, a runtime `resolver` may be needed. Without a resolver, `nginx -t` can pass yet requests return 502 because name resolution fails. This is a **target resolution/connection** problem, distinct from an application HTTP 503.

With HTTPS upstreams, a wrong certificate/SNI prevents Nginx from obtaining a valid HTTP response. Do not turn certificate verification errors into endless retries to the same target; fix TLS/trust configuration.

### 15.3. Caching Can Hide the Upstream Completely

If Nginx serves a response from `proxy_cache`, the request may not contact the backend at all. Hence HTTP 200 from cache does not prove the backend is healthy; cached error responses per policy can also mislead tests. When debugging, log `$upstream_cache_status` and test with controlled cache bypasses.

### 15.4. WebSocket, SSE, and gRPC Streaming

With WebSocket or SSE, responses/connections stay open long-term. A failure after streaming begins normally needs **client reconnect**, which cannot be fixed by switching servers after sending part of a response.

gRPC uses HTTP/2, statuses, trailers, and `grpc_pass` differently from regular HTTP proxying. Do not extrapolate `proxy_next_upstream` condition lists onto `grpc_next_upstream` without verifying module/version rules and gRPC retry contracts. Seeing HTTP 200 on gRPC does not mean the RPC succeeded; check `grpc-status`.

### 15.5. Rate Limiting and Nginx-Generated Errors

HTTP 429 can come from `limit_req` in Nginx or from the backend. HTTP 403 can come from Nginx `deny` or backend rejection. To distinguish them, check `$upstream_addr`/`$upstream_status` and access-control configs.

Do not retry onto another backend when rejection came from quotas or access controls enforced at Nginx; the request may **never have reached any upstream**.

## 16. Symptom-Based Diagnostic Table

| Symptom | Priority hypothesis | Verification check |
| --- | --- | --- |
| Instant 502, error log has `connect() failed` | Backend not listening, wrong port/namespace, network refused | `ss`/`curl` from Nginx host; IP/port in `$upstream_addr`. |
| 504 after a few seconds, log `while connecting` | Connect timeout | `proxy_connect_timeout`, firewall, routing, TCP SYN. |
| 504 after backend got request, log `while reading response header` | Backend too slow before headers | `proxy_read_timeout`, backend trace, queues/dependencies. |
| 502, log `upstream prematurely closed` before headers | Backend crashed/closed or protocol mismatch | Backend logs, proxy chain, HTTP/TLS port. |
| 502, log `invalid header` | Upstream did not return valid HTTP headers | Protocol, status line, non-HTTP TLS/gRPC port. |
| Client gets 503 with `Retry-After` and JSON body | Backend likely returned 503 intentionally | `$upstream_status`, app logs, maintenance policy. |
| Client gets 502 but backend logs show no 502 | Nginx or another gateway generated 502 | Error logs and proxy chain across hops. |
| Client gets 200 yet JSON/file ends abruptly | Upstream dropped mid-body; sent status cannot change | `curl -N`, body length, upstream error log. |
| One request logs multiple `upstream_addr` | Nginx retried within the same request | `proxy_next_upstream`, tries, per-attempt status. |
| POST may have created data despite client seeing 502 | Uncertain commit state when connection broke | Transaction logs, idempotency keys, resource checks. |
| Client closes connection, Nginx logs 499 | Client-side abort/timeout | Request duration, browser/LB logs; do not jump to upstream fault. |
| 404 only under one prefix | Wrong URI rewrite or `proxy_pass` mapping | `nginx -T`, `$uri`, URI received by backend. |
| Fails only with HTTPS upstream | Wrong SNI/CA/cert or TLS port | `proxy_ssl_*`, backend cert, TLS error log. |
| Retries still fail | No peers left, request already sent, body unreplayable, or tries/deadline spent | Check method, body buffering, headers sent, limits. |
| Backend healthy yet frontend returns 429 | Likely `limit_req` at Nginx | Check Nginx logs, policy, and lack of upstream calls. |

## 17. Safe Operational Workflow

Before enabling retries in production, build a minimal decision table:

| Error type | Retryable? | Critical condition |
| --- | --- | --- |
| Connect refused, request not yet at backend | Usually yes for reads if another peer exists | Cap tries/deadline, avoid retry storms. |
| Connect timeout | Possible, depending on deadline and method | Multiple peers may share the same network outage. |
| Request send failure | Cautious | Backend may have received part or all of the request. |
| Timeout waiting for headers | Possible if response not sent to client and retry rules allow | Backend may have executed side effects. |
| Invalid response header | Possible per policy | Fix protocol mismatch; blind retries may loop uselessly. |
| Valid HTTP 503 | Only when policy explicitly defines it | Check `Retry-After`, capacity, alternative backend readiness. |
| Valid HTTP 429 | Usually do not retry blindly | Quota scope, shared limits across replicas. |
| Valid HTTP 400/401/403/404 | Usually do not retry | Request, permission, or resource error; not a dead server. |
| Body partially sent to client | Cannot seamlessly swap response inside that request | Client reconnect/resume, byte ranges, replay, or app layer. |

### Deployment Checklist

1. **Identify method:** GET/HEAD, POST/PUT/PATCH, or streaming; is idempotency/replay supported?
2. **Distinguish status origin:** Nginx-generated or valid HTTP status from backend?
3. **Select retry conditions:** `error`, `timeout`, `invalid_header`, and specific meaningful statuses.
4. **Cap count and time:** configure `proxy_next_upstream_tries` and `proxy_next_upstream_timeout` aligned to SLOs.
5. **Check capacity:** retries add traffic to surviving peers; do not use retries to compensate for an overloaded cluster.
6. **Standardize timeouts:** align connect/send/read timeouts with LB/CDN and client deadlines.
7. **Test every stage:** refused, header timeout, valid 503, mid-body cut, and client abort.
8. **Observe with logs:** log `$status`, `$upstream_addr`, `$upstream_status`, timings, and error logs.
9. **Verify reload/rollback:** run `nginx -t` before reload, roll out gradually, and keep a rollback path.
10. **Protect data:** use idempotency, transaction audits, and resume strategies for long streams where needed.

~~~mermaid
flowchart TD
    A["Failure or unexpected status detected"] --> B{"Valid HTTP response\nactually from backend?"}
    B -->|"No"| C["Identify connect / send / read-header / body"]
    B -->|"Yes"| D["Inspect status, body, and API contract"]
    C --> E{"Response already sent to client?"}
    E -->|"Yes"| F["No seamless retry\nUse reconnect/resume"]
    E -->|"No"| G["Evaluate method, request body,\nother peers, and retry limits"]
    D --> H{"Status allowed by retry policy?"}
    H -->|"No"| I["Return response / handle in app"]
    H -->|"Yes"| G
    G --> J{"Safe and eligible?"}
    J -->|"Yes"| K["Try next peer within limits"]
    J -->|"No"| I
~~~

## 18. Self-Check Questions and Exercises

**Q1.** Nginx returns 502 because of `connect() failed (111: Connection refused)`. Did the backend necessarily send HTTP status 502?

**Q2.** Nginx receives a valid HTTP 503 and JSON body from the backend. Is this a connection error or an HTTP response?

**Q3.** In which stages do `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout` differ?

**Q4.** Does `proxy_read_timeout 30s` force an SSE stream emitting a heartbeat every 10 seconds to close after exactly 30 seconds?

**Q5.** A backend sends 200 + partial body then resets. Why can `proxy_next_upstream` not always rescue that response?

**Q6.** Does `proxy_next_upstream error timeout;` automatically retry all HTTP 500/503 responses?

**Q7.** When can `http_503` become a retry reason and count as a failure under the HTTP proxy module?

**Q8.** Why should 404 and 403 not be used as default signals that an upstream is broken?

**Q9.** Are `proxy_intercept_errors on` with `error_page` the same as `proxy_next_upstream`?

**Q10.** Does `proxy_next_upstream_tries 2` mean at most two total attempts or "one original attempt + two retries"?

**Q11.** Why can `proxy_request_buffering off` limit retrying an upload request?

**Q12.** For an order-creation POST, the backend may have written data and then lost the connection before responding. What risk does blind retrying pose?

**Q13.** A log line has `status=502` and `upstream_status=502`. Is that enough to conclude the backend actively sent a 502 status line?

**Q14.** Nginx logs `499` when a user closes an SSE tab. Is this necessarily an upstream failure?

**Q15.** A pool has A/B primaries and C backup. A returns a valid HTTP 404. Does that force Nginx to switch to C?

**Q16.** In the lab, why does `/lab/slow-headers` typically result in 504 while `/lab/body-idle` can yield 200 with a truncated body?

**Q17.** In a system with upstream TLS, why should a certificate verification error not be fixed by raising HTTP read timeouts?

**Q18.** When HTTP 200 is served from proxy cache, can we conclude the backend is healthy?

### Reference Answers

1. **No.** 502 was generated by Nginx because TCP connect failed before any HTTP status arrived from the backend.
2. It is a **valid HTTP response**; it may reflect maintenance or policy, not necessarily a socket failure.
3. Connect: establishing the connection; send: writing the request to upstream; read: reading upstream responses between consecutive reads.
4. **No.** `proxy_read_timeout` is generally the silence gap between reads, not total stream lifetime.
5. Because headers/body already went to the client; Nginx cannot emit a fresh seamless HTTP response on the same request.
6. **No.** `error`/`timeout` cover transport/header failures; 500/503 statuses require explicit conditions to retry.
7. When listed in `proxy_next_upstream` and other retry rules allow; a valid 503 from a backend does not trigger retry by default.
8. They can represent nonexistent resources or missing permissions, not a dead server.
9. No. `error_page` controls error responses/routing; `proxy_next_upstream` tries another upstream peer.
10. At most **two upstream attempts** within corresponding limits, not three.
11. A request body partially streamed upstream cannot be arbitrarily rewound for another peer.
12. Duplicate orders or repeated side effects; requires idempotency keys, transaction audits, and valid policy.
13. No. Cross-check error logs and backend logs to tell whether upstream sent 502 or Nginx generated it.
14. No. `499` can indicate the client actively closed the connection before the response finished.
15. No. HTTP 404 does not prove primaries are unavailable.
16. The first had no response headers yet, allowing Nginx to generate 504; the second already sent 200 and cannot rewrite status to report a late timeout.
17. It is a TLS handshake/peer-verification error occurring before any valid HTTP response; fix SNI, CA, certificate, or backend name.
18. No. A cache HIT can bypass upstream completely; check `$upstream_cache_status` and test the backend directly when needed.

**Conclusion:** when Nginx proxying fails, do not start by asking "should we retry 502?" Classify **did it connect → how far was the request sent → were valid response headers received → what HTTP status did the backend return → was response data sent to the client → is retrying safe for the method/body with a usable peer left**. This stage-by-stage classification lets you choose appropriate timeouts, retries, passive health, and recovery strategies without hiding application errors or creating duplicate side effects.
