# Conditions Where Nginx Cannot Retry After Sending Data

## 1. Can a Failing Request Always Switch to Another Backend?

In the **NETWORK_PROXY_NGINX** module, Nginx serves as a web server and reverse proxy in front of HTTP/HTTPS backends, utilizing virtual hosts, locations, upstreams, load balancing, TLS, caching, WebSocket, gRPC, rate limiting, access control, and logging. When a backend fails, Nginx can **try another upstream server** under certain conditions through directives like **proxy_next_upstream**. However, this feature has an important boundary: **a request cannot be replayed or safely rerouted at every point in time**.

Consider two backends A and B serving the same API:

~~~text
Client
  |
  v
Nginx reverse proxy
  |
  +----> Backend A (fails mid-flight)
  |
  +----> Backend B (still healthy)
~~~

There are three very different scenarios:

1. **Nginx has not sent any response to the client yet**, the request can be replayed, and the error is in the allowed retry list: Nginx *can* try B.
2. **Nginx has already sent headers or part of the response to the client**: already-sent bytes cannot be retracted to pretend the request was never processed. Retrying within the same response is impossible under standard mechanics.
3. **Nginx has begun streaming an unbuffered request body to A**, or already sent a non-idempotent request such as POST/PATCH: Nginx may be unable or disallowed from trying B, even if no response has been sent to the client yet.

Example upload request:

~~~http
POST /api/upload HTTP/1.1
Host: upload.example.test
Content-Length: 104857600
Content-Type: application/octet-stream

...100 MiB...
~~~

If backend A received 40 MiB and then dropped the connection, Nginx cannot simply send the remaining 60 MiB to B and treat it as complete. If Nginx did not retain the body to restart, replaying is even less possible. If A already wrote data, resending the whole request could also create duplicate side effects.

**Core principle:** retrying is not mere "network switching." It is **a fresh execution of the request on another upstream**, so you must account for request state, response state, and application correctness.

### After This Lesson, You Will Be Able To

- Explain retry boundaries once Nginx has sent data to the **client** or **upstream**.
- Distinguish connection failures prior to sending a request from failures during upload or response streaming.
- Read **proxy_next_upstream**, **proxy_next_upstream_tries**, and **proxy_next_upstream_timeout** accurately.
- Understand how **proxy_request_buffering**, **proxy_buffering**, and HTTP methods affect retryability.
- Design policies for GET, POST/PATCH, large uploads, Server-Sent Events (SSE), and WebSockets.
- Use upstream logs to verify which backends Nginx actually tried and when retry capability stopped.

## 2. Distinguishing Three Data Flows and Two Points of No Return

A proxied request does not involve just one data stream. Watch both legs:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant B as Backend B
    C->>N: Request headers and body
    N->>A: Request headers and body
    alt Failure before client response, retry allowed
        A--xN: Connection error / retryable status
        N->>B: A fresh request (if replayable)
        B-->>N: Response
        N-->>C: Response
    else Response already sent to client
        A-->>N: Response headers + partial body
        N-->>C: Response headers + partial body
        A--xN: Connection drops mid-body
        Note over N,C: Cannot swap partial sent response with response from B
    end
~~~

Two boundaries to remember:

- **Boundary A — data already sent to the client:** once Nginx sends any part of the response, it cannot make the client "forget" what it already received. Switching to another upstream for *that same response* is infeasible via HTTP proxy retry.
- **Boundary B — request data already sent to upstream:** depending on HTTP method and buffering, the request may be unreplayable or unsafe to replay. With **proxy_request_buffering off**, once Nginx begins sending the request body to upstream, it cannot switch that request to another server.

These two boundaries **are not equivalent**. Nginx may not have sent a single response byte to the client yet still be unable to retry because the body already streamed to A or because a POST was already transmitted to A.

### 2.1. A Quick Decision Table

| Scenario | Can try another backend? | Condition or reason |
| --- | --- | --- |
| Connection to A fails before sending request | **Possible** | Another backend exists, error permitted, retry budget left. |
| GET to A receives HTTP 503 before client response sent | **Possible** | Config allows **http_503**, another backend exists. |
| GET received partial response and Nginx sent it to client | **No** | Cannot replace a response already started. |
| POST already sent to A, A fails before replying | **Blocked by default** | Non-idempotent methods are guarded once sent upstream. |
| POST already sent to A, **non_idempotent** enabled | **Config-possible, yet risky** | Other conditions must hold and duplicate execution must be prevented. |
| Upload with **proxy_request_buffering off**, started sending body to A | **No** | Request can no longer switch to another upstream. |
| A returns valid 404, config only retries **error timeout** | **No** | HTTP 404 is outside configured retry conditions. |
| A fails, yet all other upstreams are unavailable | **No** | No other target left to try. |
| **proxy_next_upstream_tries/timeout** exhausted | **No** | Retry budget spent despite matching error type. |

This table describes capability *in principle*, not a promise that a request will definitely be retried. Actual behavior also depends on internal request state, method, Nginx directives, and running version.

## 3. proxy_next_upstream: Enables Conditions, Does Not Erase Limits

The **proxy_next_upstream** directive belongs to the HTTP proxy module and determines **under which circumstances** Nginx passes a request to the next upstream server.

~~~nginx
proxy_next_upstream error timeout;
~~~

This is the common default. It does not mean "retry all HTTP 5xx codes." The example below adds certain response statuses:

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_pass http://api_pool;
        }
    }
}
~~~

Meaning:

- **error**: error establishing a connection, passing a request, or reading response headers from upstream per module scope.
- **timeout**: timeout during those stages.
- **http_502/http_503/http_504**: allows retrying when upstream returns those statuses, provided other boundaries still allow.
- **proxy_next_upstream_tries 2**: caps upstream attempts for the request, including the first attempt under the attempt-count model.
- **proxy_next_upstream_timeout 5s**: caps total time allotted to passing the request to the next upstream.
- **proxy_pass**: sends the HTTP request to **api_pool**; upstream peer selection still applies.

**Configuring a failure type for retry does not guarantee retry succeeds.** Once Nginx has sent response data to the client or lacks the request body to replay, these conditions cannot reverse that state.

### 3.1. Parameters and Cases to Know

Key parameters of **proxy_next_upstream**:

| Parameter | Role | Notes |
| --- | --- | --- |
| **error** | Error during upstream connection/communication per module rules | Errors after response transmission started cannot be fixed by retry. |
| **timeout** | Timeout at retryable stages | Meaningful only while the request remains passable. |
| **invalid_header** | Upstream returned an empty or invalid response header | Different from invalid JSON payload with valid HTTP headers. |
| **http_500**, **http_502**, **http_503**, **http_504** | Permits retrying listed HTTP statuses | Not all enabled by default. |
| **http_429** | Permits retrying rate-limit responses if configured | Be careful not to turn 429s into retry storms. |
| **http_403**, **http_404** | Can permit switching upstream on those statuses | They are **not** counted as "unsuccessful attempts" to mark a peer failed. |
| **non_idempotent** | Permits considering retries for methods like POST, LOCK, PATCH already sent upstream | Does not make side-effecting operations safe. |
| **off** | Disables passing requests to the next server | No retries/failover under this directive. |

Do not assume every HTTP 404, 429, or 500 proves a server is broken. They can be valid business responses from the application. Match retry configuration to endpoint semantics.

### 3.2. Attempt Count and Time Limits

~~~nginx
location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;

    # Never try backends without bound.
    proxy_next_upstream_tries 2;

    # Cap time spent attempting next-upstream failover.
    proxy_next_upstream_timeout 3s;

    proxy_connect_timeout 1s;
    proxy_read_timeout 10s;

    proxy_pass http://api_pool;
}
~~~

With three servers in the pool, **tries 2** does not mean the request tries all three. Nginx tries at most two peers and then returns an error. If the time budget expires, having another healthy server remaining still does not guarantee the request reaches it.

A **value of 0** on these limiting directives means imposing no limit via that directive, not "disable retries." In production, choose finite bounds to prevent added load and inflated tail latency from multiple attempts.

## 4. First Boundary: Response Already Sent to the Client

This is a **protocol-level constraint**. Once Nginx has sent HTTP response headers or part of the response body to the client, switching mid-stream to backend B's response produces corrupt content or conflicting HTTP metadata.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120

{"items":[{"id":1},{"id":2},
~~~

Suppose the client received those bytes and backend A disconnects. If Nginx switched to backend B, B might return different JSON, a different status, or a different length. Nginx cannot emit new valid response headers for the already-started HTTP response, nor guarantee splicing two bodies into valid output.

**Practical outcome:** the client sees a connection error, truncated body, or incomplete response; Nginx cannot patch it by continuing with content from B.

### 4.1. Does proxy_buffering Change This Limit?

~~~nginx
location /api/ {
    proxy_buffering on;
    proxy_pass http://api_pool;
}
~~~

**proxy_buffering on** lets Nginx read upstream responses into buffers, using temp files when needed. This can **delay** sending part of the data to the client under some conditions, yet **does not turn the entire response into an atomic transaction**.

Nginx can still start sending the response to the client before reading the entire body. If the backend fails mid-way after response transmission began, retrying cannot hide the error.

Conversely:

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_pass http://api_pool;
}
~~~

With **proxy_buffering off**, response data is pushed to the client earlier; once initial events are delivered, switching backends for **that HTTP response** is no longer possible. This is standard with Server-Sent Events (SSE).

### 4.2. Why Can Logs Still Show HTTP 200?

Nginx may have already sent **HTTP 200** to the client before upstream failed. When the body breaks mid-stream, **$status** in the access log can still be 200, even though the response is incomplete. Monitoring solely HTTP 5xx counts will miss truncated streams.

Compare **$body_bytes_sent**, **$upstream_response_time**, error logs, and client observations; if the application sends `Content-Length`, missing bytes at the client are a clear signal. Never assume "200 means full data arrived" for streaming responses.

### 4.3. error_page Cannot Recall an Already-Sent Response

~~~nginx
server {
    listen 8080;
    error_page 502 503 504 /fallback.html;

    location = /fallback.html {
        internal;
        root /srv/www;
    }

    location /api/ {
        proxy_pass http://api_pool;
    }
}
~~~

A fallback error page works when Nginx can still craft a fresh response, but **cannot replace response data already sent to the client**. Once a response stream has started, a 502 fallback cannot rewind the client back to its starting state.

**error_page** and **proxy_intercept_errors** deal with generating or routing error responses; they are **not the same** as trying another upstream via **proxy_next_upstream**.

## 5. Second Boundary: Nginx Started Streaming Request Body Upstream

Another case arises even **before Nginx sends any response to the client**: the request body has already begun streaming to the backend.

### 5.1. proxy_request_buffering on vs. off

~~~nginx
http {
    upstream uploads_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /buffered-upload/ {
            proxy_request_buffering on;
            proxy_pass http://uploads_pool;
        }

        location /streamed-upload/ {
            proxy_request_buffering off;
            proxy_http_version 1.1;
            proxy_pass http://uploads_pool;
        }
    }
}
~~~

| Characteristic | Buffering **on** | Buffering **off** |
| --- | --- | --- |
| Nginx reads client body | Typically reads full body before sending upstream | Can stream body concurrently while client uploads |
| Data for replay | Nginx normally holds full body in memory/temp file | May hold only part of it, not stored in full |
| When upstream fails pre-response | Retry **may** be feasible if method/other rules permit | Once body sending started, **cannot switch request to next upstream** |
| Backend receives body | After proxy read/buffer step | Earlier, exposed to slow uploads |
| Trade-off | Uses RAM/temp files, delays start of upstream send | Holds upstream connection longer, reduces mid-body failover |

**proxy_request_buffering on** is the default. For large uploads, buffering adds temp-file I/O, yet retaining the body enables retries when safe.

### 5.2. Failing Streaming Upload Timeline

~~~mermaid
sequenceDiagram
    participant C as Client upload 100 MiB
    participant N as Nginx (request buffering off)
    participant A as Backend A
    participant B as Backend B
    C->>N: Start POST /upload
    N->>A: Request headers
    C->>N: Body 0–40 MiB
    N->>A: Body 0–40 MiB
    A--xN: Connection closed
    Note over N,B: Cannot send 40–100 MiB as a fresh request to B
    N-->>C: Error / connection drop depending on timing
~~~

Backend B lacks the first 40 MiB. One HTTP request cannot be "resumed" across two backends using **proxy_next_upstream** alone. Nor does Nginx know how far backend A wrote or committed.

**Resumable uploads** must be designed at the application/protocol layer: upload IDs, independent chunks with offsets, checksums, idempotency, and progress verification. This is not an automatic feature of proxy retries.

### 5.3. HTTP/1.1 Chunked Encoding and Observation Limits

When a client sends **Transfer-Encoding: chunked**, Nginx HTTP proxy may still buffer the request despite **proxy_request_buffering off** if the configured upstream HTTP version does not support streaming it as needed. Thus streaming examples explicitly specify:

~~~nginx
location /upload/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://uploads_pool;
}
~~~

Do not assume from directive names alone that every request streams chunk-by-chunk untouched. Nginx may re-frame HTTP; backend frameworks may buffer bodies internally too. Test when the backend sees the first byte and what request state applies on retry.

## 6. Third Boundary: Non-Idempotent Method Already Sent to Backend

Even when Nginx **holds the entire request body**, retrying POST/PATCH still risks re-executing operations. Nginx therefore enforces special rules for non-idempotent methods.

### 6.1. Distinguishing Idempotency and Protocol Safety

By HTTP semantics:

- **GET**, **HEAD** retrieve information and are designed safe regarding unintended side effects.
- **PUT**, **DELETE** are defined *idempotent* in intended resource state effect when repeated; however, apps can still log, emit notifications, or misimplement them.
- **POST**, **PATCH**, and **LOCK** belong to the group Nginx shields from retries once sent upstream because they are non-idempotent by default.

**Idempotent** means executing the same operation once or multiple times leaves the same intended resource state—not that every call returns the same status, latency, or payload.

An order-creation POST:

~~~http
POST /api/orders HTTP/1.1
Host: shop.example.test
Content-Type: application/json

{"sku":"ABC-42","quantity":1}
~~~

If backend A **created the order** and lost the connection before replying, Nginx does not know the order exists. Retrying on B can create a second order unless the system deduplicates.

### 6.2. Default Behavior for POST/PATCH

~~~nginx
location /api/orders {
    proxy_request_buffering on;
    proxy_next_upstream error timeout http_503;
    proxy_next_upstream_tries 2;
    proxy_pass http://api_pool;
}
~~~

Even with buffered request bodies and healthy B, a **POST already sent to upstream A** is normally **not passed to B by Nginx** without the special flag. This guardrail blocks retrying non-idempotent methods that may have already caused side effects.

Read that milestone precisely: **request already sent to upstream**, not "backend replied" or "Nginx sent response to client." Simply lacking a response **does not prove** a request is safe to resend.

### 6.3. non_idempotent: Deliberate Exception, Not a Safety Switch

Nginx offers the option:

~~~nginx
location /api/orders {
    proxy_request_buffering on;

    # Option illustration only; DO NOT copy to production
    # without backend deduplication for side effects.
    proxy_next_upstream error timeout http_503 non_idempotent;
    proxy_next_upstream_tries 2;

    proxy_pass http://api_pool;
}
~~~

**non_idempotent** lets Nginx **consider retrying** methods in this group even after sending the request upstream. It **does not** make POST idempotent, synchronize transactions, or tell whether the first backend committed.

Before enabling it, have one or more application-layer guarantees:

1. A unique **idempotency key** for the operation, validated and persisted by the backend.
2. **Unique constraints or transactions** preventing duplicate records.
3. An **idempotent-by-design API** for that specific action with concurrency control.
4. An **operation status lookup** when clients/edge are unsure if the first call succeeded.
5. Attempt caps and backoff at whichever layers execute retries.

**Important:** `non_idempotent` removes only one barrier. It **cannot** override an already-sent client response or an unreplayable streamed request body.

## 7. Scenarios That Look Retryable Yet Are Not

### 7.1. Upstream Returns HTTP 500 Without http_500 Configured

~~~nginx
proxy_next_upstream error timeout;
~~~

If the backend returns a valid HTTP 500, Nginx **does not try another backend by default** just because multiple servers exist. To retry on 500, specify **http_500**, and evaluate whether 500 stems from local infrastructure or a shared business bug across every backend.

If bad input data causes every backend running the same code to fail, retrying only adds load.

### 7.2. Upstream Returned a Partial Body

Backend A returns HTTP 200, transmits half a file, and closes the connection. Nginx already sent the first half to the client. Even with:

~~~nginx
proxy_next_upstream error timeout http_502 http_503 http_504;
~~~

Nginx cannot swap the tail with another body from backend B to produce a consistent response.

### 7.3. Body Already Sent to A Without Request Buffering

Backend A received part of an upload. Nginx no longer holds a complete request to restart as a fresh attempt. **Retrying only the remaining bytes** must be designed in the application, not via proxy retry.

### 7.4. POST Already Sent Upstream Without non_idempotent

Nginx stops retrying even though backend B is available, avoiding duplicate POST execution. Nginx **does not verify** whether A actually committed.

### 7.5. Exhausted Tries or Retry Timeout

Even for a GET with no response sent to the client, Nginx stops trying once **proxy_next_upstream_tries** or **proxy_next_upstream_timeout** is reached.

### 7.6. No Eligible Peers Remaining

If the upstream has one server, or all others are temporarily excluded, `down`, or ineligible, there is nowhere left to forward. **zone**, **max_fails**, or **fail_timeout** affect peer eligibility, yet cannot invent a healthy server when none exist.

### 7.7. Cached or Internally Handled Proxy Responses

If served from proxy cache, Nginx may skip contacting upstream altogether. Mechanisms like **proxy_cache_use_stale**, **error_page**, or internal fallbacks are distinct availability strategies with their own conditions; they do not mean Nginx "retried an already-sent response."

## 8. Which Errors Count as Backend Failures and Why That Differs from Retry?

Nginx tracks **unsuccessful attempts** to drive upstream server **max_fails** and **fail_timeout**. Not every error-like response counts equally.

Example:

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3001 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:3002 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_next_upstream error timeout http_502 http_503;
            proxy_pass http://api_pool;
        }
    }
}
~~~

Conceptual rules:

| Event | Usable as retry condition? | Counted as a peer failure? |
| --- | --- | --- |
| Connection error (**error**) | Yes, if boundaries not crossed | Usually counted. |
| Upstream-scope communication timeout | Yes, if retry still eligible | Usually counted. |
| Invalid response header | When **invalid_header** enabled | Counted per module rules even when not enabled for failover. |
| HTTP 500/502/503/504/429 | When corresponding status listed | Counted when configured as a condition per module rules. |
| HTTP 403/404 | Possible if listed | Never counted as an "unsuccessful attempt" to mark peer failed. |
| JSON containing **"error": true** with HTTP 200 | No, under standard `proxy_next_upstream` conditions | Not automatically recognized as peer failure. |

**max_fails/fail_timeout** govern whether a server is temporarily considered unavailable based on failed attempts. **proxy_next_upstream** governs when to try the next server for a request. They are related yet distinct.

With a **single-server** upstream, Nginx applies special handling for marking a server unavailable. Do not test a single backend and extrapolate exact multi-backend behavior.

## 9. Combining Request Buffering and Response Buffering: Four-Case Table

Two easily confused Nginx directives:

- **proxy_request_buffering**: buffers bodies from **client to upstream**.
- **proxy_buffering**: buffers responses from **upstream to client**.

They are independent and configurable per location:

| Request buffering | Response buffering | Meaning for retries and streaming |
| --- | --- | --- |
| **on** | **on** | Nginx normally buffers the full request body before sending; response is buffered per proxy rules, with no guarantee of holding until completion. |
| **on** | **off** | Request may have a copy for replay, yet response streams to client early; once sent, no retry. |
| **off** | **on** | Request body can stream early; once body is sent upstream, cannot switch servers even if response is buffered. |
| **off** | **off** | Both upload and download can stream; suits certain services, with stricter proxy recovery limits. |

Example ingest-and-progress scenario:

~~~nginx
location /api/ingest/ {
    proxy_request_buffering off;
    proxy_buffering off;
    proxy_http_version 1.1;

    proxy_connect_timeout 3s;
    proxy_send_timeout 60s;
    proxy_read_timeout 120s;

    proxy_pass http://ingest_pool;
}
~~~

This configuration **is not a default recommendation for every API**. It requires backends that handle streaming, size limits, connection concurrency, client aborts, and application recovery.

**Buffering directives do not decide whether POST is safe to retry.** That is a separate question involving idempotency and business state.

## 10. SSE, WebSocket, and gRPC: Cannot "Silently Swap Backends" Mid-Stream

### 10.1. SSE: Once Response Starts, Clients Must Reconnect

Server-Sent Events (SSE) typically use streamed responses:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream

id: 101
data: {"progress":30}

id: 102
data: {"progress":40}

~~~

Once Nginx forwards those events to the client, it cannot open a new connection to backend B and splice subsequent events as a single consistent stream. Backend B may lack the last event, miss data, or emit duplicates.

Instead, SSE applications typically need:

- **Event IDs** and **Last-Event-ID** support on client reconnect.
- Recoverable or properly replayable event sources.
- Timeouts/limits and stale connection cleanup.
- Tracking reconnect counts and outage durations, not just HTTP status.

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_pass http://events_pool;
}
~~~

This illustrates response streaming only. Choose timeouts based on heartbeats and operational needs; never set **1h** without bounding connections and resources.

### 10.2. WebSocket: After 101 Switching Protocols, It Is a Tunnel

WebSocket starts with an HTTP Upgrade, and the backend returns **101 Switching Protocols** on a successful handshake. Afterward, the connection becomes a bidirectional data tunnel, no longer a normal HTTP request/response replayable on another backend.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        "" close;
    }

    upstream ws_pool {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_read_timeout 3600s;
            proxy_pass http://ws_pool;
        }
    }
}
~~~

Once WebSocket upgrades, **proxy_next_upstream cannot migrate a live WebSocket to another backend while keeping the client session intact**. Recovery belongs in client and application logic: reconnect, re-authenticate, resume tokens, or event sequences.

### 10.3. gRPC and HTTP/2

gRPC uses HTTP/2 streams and supports unary or streaming requests/responses. Nginx uses **grpc_pass** and gRPC module directives rather than plain HTTP **proxy_pass** in all cases. Retry rules in the gRPC module and client protocols have distinct details.

The shared principle: once stream data has been forwarded to the client or a streaming request causes side effects, a proxy cannot guarantee a new RPC on backend B continues seamlessly from the old one. Account for **deadlines**, cancellation, application state, and gRPC client/service retry/resume mechanisms.

**Never copy proxy_next_upstream into a grpc_pass location assuming identical syntax and behavior.** Check that specific module's directives and test unary vs. streaming calls separately.

## 11. 502/503/504 Do Not All Mean Retry Is Needed

When Nginx sits in front of backends, error codes can originate from multiple layers:

| Symptom | Example | How to handle |
| --- | --- | --- |
| **502 Bad Gateway** | Unreachable backend, invalid upstream headers, or upstream error response | Check error log, TCP/DNS/Unix socket connectivity, and backend health. |
| **503 Service Unavailable** | Backend shedding overload or maintenance; or Nginx returning 503 per policy | Distinguish upstream-returned 503 from Nginx-generated 503. |
| **504 Gateway Timeout** | Nginx timed out communicating with backend | Distinguish connect/send/read timeouts; never blindly raise all timeouts. |
| **429 Too Many Requests** | App or proxy enforcing rate limits | Blind retries can make overload worse. |
| **500 Internal Server Error** | Business or application bug | Retrying another backend may repeat the bug or side effects. |
| **200 OK with stream cut mid-way** | Backend dropped after response started | Client receives incomplete response; requires reconnect/resume. |

Pay attention to **when the failure happens**. An HTTP 502 before sending a client response can be handled by valid retry or fallback; a socket drop after part of an HTTP 200 reached the client cannot normally be converted into a fresh 502.

**Retry storms:** if every proxy, client, and backend retries repeatedly, a minor glitch multiplies into a request flood. Cap tries, total timeout, add backoff/jitter where appropriate, and prioritize idempotency.

## 12. Timeouts: Where a Timeout Fires Determines Retry Opportunity

Three timeouts on the Nginx → upstream leg:

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;

    proxy_next_upstream error timeout http_502 http_503;
    proxy_next_upstream_tries 2;

    proxy_pass http://api_pool;
}
~~~

| Timeout | Primary scope | Impact on retryability |
| --- | --- | --- |
| **proxy_connect_timeout** | Establishing upstream connection | Before request is sent, can try another backend if conditions allow. |
| **proxy_send_timeout** | Wait between request writes to upstream | With buffering off and body streaming, may be unreplayable; for sent POSTs, non-idempotent guardrail applies. |
| **proxy_read_timeout** | Wait between upstream response reads | If client response started, cannot retry; if not yet sent, check error stage and conditions. |

These timeouts are normally **not total request duration limits**. A stream delivering periodic data can stay open longer than `proxy_read_timeout` as long as idle gaps never exceed the threshold.

To cap total time spent trying alternative backends, use **proxy_next_upstream_timeout** alongside external timeouts and application deadlines. **Raising timeouts can mask symptoms without fixing a hung backend.**

## 13. Lab: One Backend Returns 503, the Other Returns 200

This lab lets you observe **retries before sending a response to the client** and compare GET vs. POST. No separate backend process is needed: two HTTP backends are simulated via loopback Nginx server blocks in the same instance.

Assume ports **8080**, **9001**, **9002** are free and Nginx has write permission at the configured log paths. **Do not use lab configurations directly in production.**

### 13.1. Complete Configuration

~~~nginx
worker_processes 2;

events {
    worker_connections 1024;
}

http {
    log_format retry_trace
        'request="$request" method=$request_method '
        'status=$status '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_header="$upstream_header_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    upstream demo_pool {
        # max_fails=0 only keeps the peer in the lab while intentionally returning 503;
        # not a production health-config recommendation.
        server 127.0.0.1:9001 max_fails=0;
        server 127.0.0.1:9002 max_fails=0;
    }

    server {
        listen 127.0.0.1:8080;
        server_name retry.lab.test;

        access_log /var/log/nginx/retry-trace.log retry_trace;

        location /api/ {
            proxy_request_buffering on;

            proxy_next_upstream error timeout http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 3s;

            proxy_set_header Host $host;
            proxy_pass http://demo_pool;
        }

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }
    }

    # Backend A: intentionally returns 503 before any successful body.
    server {
        listen 127.0.0.1:9001;
        server_name backend-a.lab.test;

        location /api/ {
            default_type text/plain;
            return 503 "backend=A unavailable\n";
        }
    }

    # Backend B: returns 200 when selected initially or retried.
    server {
        listen 127.0.0.1:9002;
        server_name backend-b.lab.test;

        location /api/ {
            default_type text/plain;
            return 200 "backend=B ok\n";
        }
    }
}
~~~

In this configuration:

- When a **GET** reaches A and receives **503**, Nginx can try B because **http_503** is enabled, one attempt remains, and no client response was sent.
- If a **GET** lands on B initially, it returns 200 with no retry.
- For a **POST** already sent to upstream A, Nginx normally does not try B because **non_idempotent** is off, even with request buffering on. If POST hits B first, it can still return 200.
- **max_fails=0** disables failure counting in the lab deliberately so A stays eligible across repeated observations. Production should configure proper failing-peer detection/exclusion.

Seeing a 200 response **is not proof** a retry happened: Nginx might have picked B first. Inspect **$upstream_addr** and **$upstream_status**.

### 13.2. Validate and Send Requests

~~~bash
# Validate before loading configuration.
sudo nginx -t

# Print configuration after includes; share only after redacting secrets.
sudo nginx -T

# Reload only in an environment authorized for changes.
sudo nginx -s reload

# GET: run multiple times since initial selected peer can vary.
for i in 1 2 3 4 5 6; do
  curl -i -H 'Host: retry.lab.test' \
    http://127.0.0.1:8080/api/items
done

# POST: observe difference for non-idempotent requests.
for i in 1 2 3 4; do
  curl -i -X POST \
    -H 'Host: retry.lab.test' \
    -H 'Content-Type: application/json' \
    --data '{"sku":"ABC","quantity":1}' \
    http://127.0.0.1:8080/api/orders
done

sudo tail -f /var/log/nginx/retry-trace.log
~~~

This lab uses small JSON bodies; it **does not demonstrate** request streaming boundaries. Testing streamed bodies requires a dedicated backend capable of reading partial bodies and closing sockets in a controlled manner.

### 13.3. Reading Logs to Verify Whether a Retry Occurred

Illustrative lines:

~~~text
request="GET /api/items HTTP/1.1" method=GET status=200
upstream_addr="127.0.0.1:9001, 127.0.0.1:9002"
upstream_status="503, 200"

request="GET /api/items HTTP/1.1" method=GET status=200
upstream_addr="127.0.0.1:9002"
upstream_status="200"

request="POST /api/orders HTTP/1.1" method=POST status=503
upstream_addr="127.0.0.1:9001"
upstream_status="503"
~~~

These lines **illustrate possible outcomes**, not live execution output. Seeing two addresses/statuses provides evidence Nginx tried two backends. Seeing only one can mean the first backend succeeded, retry criteria were not met, tries expired, or no other peer was available.

### 13.4. Test Disabling Retries

In the isolated lab, replace:

~~~nginx
proxy_next_upstream error timeout http_503;
~~~

with:

~~~nginx
proxy_next_upstream off;
~~~

After syntax check and reload, GETs hitting A return 503 directly instead of retrying on B.

### 13.5. Test a Status Not in the List

If you change backend A from HTTP 503 to HTTP 500 while keeping **proxy_next_upstream error timeout http_503**, Nginx normally does not switch to B on 500 because **http_500** is not enabled.

This is a simple way to confirm that "matching error type" is a prerequisite for retries. Before testing on live systems, evaluate user impact and alerting.

## 14. Diagnosing When Nginx Cannot Retry

| Symptom | Primary hypothesis | How to check |
| --- | --- | --- |
| HTTP 503 from backend despite other servers in pool | **http_503** not enabled or retry no longer possible | Check **proxy_next_upstream**, upstream logs, peer state. |
| POST fails over not at all while GET does | POST already sent upstream, **non_idempotent** absent | Check method and when request was sent; never enable blindly. |
| Streaming upload fails mid-way | **proxy_request_buffering off** and body already sent upstream | Check request body streaming, backend logs, resume support. |
| Client receives truncated response yet log says 200 | Headers/body already transmitted to client before upstream dropped | Check **$body_bytes_sent**, error logs, and Content-Length/event IDs. |
| SSE drops after a few events | Stream already open; proxy cannot swap backends seamlessly | Design reconnect/Last-Event-ID on client and backend. |
| WebSocket closes when upstream dies | Established tunnel connection, no live migration | Monitor reconnects, session resume, health, and capacity. |
| `http_502` enabled yet still returns 502 | Tries/time spent, no peers left, non-retryable stage, or Nginx-generated 502 after attempts | Read **$upstream_addr**, **$upstream_status**, error logs. |
| A GET tries multiple nodes while POST hits one | Non-idempotent method guardrail | Compare request state and buffering. |
| Too many retries overload API | Unlimited tries or multi-tier retries | Bound budgets, deadlines, backoff, and circuit breaking where apt. |
| 404 retried yet backend never marked unhealthy | **http_404** can trigger retries yet never counts as unsuccessful attempt | Distinguish status-based routing from peer-failure marking. |
| Client response unsent yet no retry occurred | Prerequisites unmet: unreplayable body, blocked method, or budget spent | Inspect all boundaries and conditions. |
| Backend A wrote data and request repeated on B | `non_idempotent` enabled or retried by client/another tier | Check idempotency keys, transactions, audit trail. |

### Ordered Log-Reading Workflow

1. **Which method did the client send?** GET/HEAD or side-effecting POST/PATCH/PUT/DELETE?
2. **Which location handled the request in Nginx?** Which directives apply after inheritance/rewrites?
3. **Was the request body sent upstream?** Is **proxy_request_buffering off** set? Is the body streamed?
4. **Was any response sent to the client?** For streams, check bytes sent and connection state.
5. **What type of failure occurred?** Connection error, timeout, invalid header, or which HTTP status?
6. **Does proxy_next_upstream include that condition?** Is **non_idempotent** set?
7. **What are tries/timeout and peer availability?**
8. **Which peers did Nginx try?** Check **$upstream_addr**, **$upstream_status**, **$upstream_connect_time**, **$upstream_response_time**.
9. **Did the backend execute side effects?** Check app logs and reconciliation mechanisms; Nginx cannot know for sure.
10. **At which layer should recovery happen?** Proxy retry, client retry with backoff, resumable upload, or app status lookup?

## 15. Designing Retries for Correctness Rather Than Raw Availability

### 15.1. Read-Only GET APIs

For genuinely side-effect-free GETs, bounded retries can be used:

~~~nginx
location /api/catalog/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 3s;

    proxy_connect_timeout 1s;
    proxy_read_timeout 5s;

    proxy_pass http://catalog_pool;
}
~~~

This is a reasonable starting point for many GET APIs, **with no guarantee it suits every service**. Measure p95/p99 latency, retry rate, backend state, and deadline budgets. A request can succeed on a subsequent attempt yet take noticeably longer.

### 15.2. Data-Creating POST APIs

For POSTs creating orders, transferring money, sending emails, or calling external services, avoid uncontrolled retries once the request has been sent. If proxy or client retries are still needed:

- Require clients to send an application-defined and validated **Idempotency-Key**.
- Persist processing results by key for an appropriate duration, including when responses drop.
- Use transactions/unique constraints to prevent race conditions when duplicate requests hit two nodes.
- Provide a status-query or transaction-reconciliation endpoint when unsure whether the first call committed.
- Keep retry attempts bounded, track side effects, and distinguish transient vs. permanent errors.

**Never infer that merely sending a key header suffices:** the backend must enforce the full contract—checking payload/subject, key scope, and concurrency.

### 15.3. Large Uploads and Continuous Streams

For interruptible uploads:

- Use upload sessions, chunk indices/offsets, and checksums when resume is needed.
- Enforce size limits, expirations, quotas, and cleanup of incomplete uploads.
- Have the backend report how many bytes arrived or which chunks committed.
- Test dropping connections at 10%, 50%, and 90% to verify retry/resume correctness.
- Never rely on **proxy_next_upstream** to "switch to node B and continue the remaining half of the file."

For SSE/WebSocket/gRPC streaming, design reconnects, sequence numbers, cursors, or resume tokens per protocol and business requirements.

### 15.4. Retry Storm Warning

If every client retries three times, the gateway retries twice, and service A calls service B three more times, one user request can cause unexpected backend call multiplication. Every retry tier adds load precisely when the system is failing.

Pick **one primary tier owning retries** where possible, propagate deadlines end-to-end, apply backoff and jitter at appropriate tiers, and add concurrency limits and circuit breakers where needed. Proxy retries do not replace capacity planning, health checks, and overload protection.

## 16. Practice Exercises

### Exercise 1. Distinguishing the Two Boundaries

Given four scenarios:

1. GET has not sent the request to backend A; TCP connect times out.
2. GET received headers and 200 KiB body from A; Nginx sent 100 KiB to the client and A disconnects.
3. POST with **proxy_request_buffering on** already sent the request to A with no response yet; A disconnects.
4. POST with **proxy_request_buffering off** streamed 40% of the body to A; A disconnects.

State which cases **can be evaluated for retry** and what conditions remain. Contrast **data sent to the client** with **request sent to upstream**.

### Exercise 2. Writing a Retry Config for a GET API

A read API has two backends, requiring at most two attempts, retrying only on connection errors, timeouts, and HTTP 502/503/504. Write the configuration for **upstream**, **location**, **proxy_next_upstream**, **proxy_next_upstream_tries**, and **proxy_next_upstream_timeout**.

Explain why a request can still fail if both backends return 503 or once partial response data has streamed.

### Exercise 3. Log Analysis

Log entry:

~~~text
method=GET status=200
upstream_addr="10.20.1.11:8080, 10.20.1.12:8080"
upstream_status="503, 200"
~~~

Explain the execution order and identify the evidence proving a retry happened. Then compare with:

~~~text
method=POST status=503
upstream_addr="10.20.1.11:8080"
upstream_status="503"
~~~

Why can we not conclude with certainty that the POST retry was blocked solely from one log line without knowing configuration and peer state?

### Exercise 4. Idempotency and Payments

A backend handling `POST /payments` committed a transaction yet died before responding. Nginx has backend B ready. Analyze the danger of enabling **non_idempotent**, and propose an idempotency key, transaction/unique constraint, and reconciliation endpoint to prevent double charges.

### Exercise 5. Streaming and Recoverability

A client uploads a 2 GiB file via **proxy_request_buffering off**; Nginx forwarded 1.2 GiB to backend A when A disconnected. Explain:

- Why the proxy cannot automatically send the remaining 0.8 GiB to B.
- Which offsets/checksums a multipart upload protocol needs to store.
- Why backend B needs access to shared state or shared storage to resume.
- Why retrying the entire POST is not automatically safe.

### Exercise 6. SSE and Truncated 200

An SSE endpoint sent three events to a browser before the connection dropped. Nginx access log shows HTTP 200. Design **Last-Event-ID** and reconnect handling so clients neither lose events nor process duplicates. Explain why **proxy_next_upstream http_502** cannot splice an already-started stream.

### Self-Check Questions

1. Which error types does **proxy_next_upstream** normally allow by default?
2. Why does HTTP 500 not automatically trigger retries?
3. Is "response not yet sent to client" **necessary** or **sufficient** for retrying?
4. Does **proxy_buffering on** hold the entire response until complete?
5. Why can Nginx not replace half of a JSON response with a body from another backend?
6. How does **proxy_request_buffering off** affect request body replay?
7. Why might a POST not be retried even when the entire body is buffered?
8. Which guardrail does **non_idempotent** relax, and which does it not?
9. How does **proxy_next_upstream_tries 2** affect attempt counts?
10. Can status **404** be configured for retry, and does it count toward peer failures?
11. Why can the access log still record status 200 when a response body is truncated?
12. Can Nginx "live-migrate" an active SSE/WebSocket stream to another backend?
13. When is application-level resumable upload needed instead of proxy retries?
14. Why can multiple layers retrying independently overload a system?

## 17. Key Points to Remember

- **proxy_next_upstream** permits retrying only under **configured error conditions**; it never promises a request will always switch backends.
- **Once response data starts sending to the client, Nginx cannot replace or splice that response with one from another backend** via HTTP proxy retry.
- **When proxy_request_buffering is off and Nginx has begun sending the request body upstream**, it cannot pass that request to a next upstream server; no complete body copy exists for standard replay.
- **POST, LOCK, PATCH** already sent upstream are normally not retried by default; **non_idempotent** can lift this guardrail, yet does not prevent duplicate execution.
- **proxy_request_buffering** applies to the request path; **proxy_buffering** applies to the response path. Enabling response buffering does not make an already-transmitted response retractable.
- **proxy_next_upstream_tries/timeout**, available peers, per-stage timeouts, and backend state still constrain failover.
- **Final HTTP status never tells the whole story**: log **$upstream_addr**, **$upstream_status**, upstream timings, response bytes sent, and connection errors.
- **Correctness outweighs retrying at all costs**: rely on idempotency, session/resumable uploads, client reconnects, and observability when the proxy cannot safely replay a request.
