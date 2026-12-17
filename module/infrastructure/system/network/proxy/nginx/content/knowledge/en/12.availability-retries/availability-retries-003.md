# Configuring Failover Conditions with proxy_next_upstream

An Nginx reverse proxy receives `GET /products/42` and forwards it to backend A. Backend A refuses the connection, returns HTTP 502, or responds slowly. Should Nginx try backend B? If a client sends `POST /payments` and backend A already created the transaction before the connection dropped prior to returning a result, retrying on backend B could charge the customer twice. Both scenarios involve **retries**, yet safe handling cannot be identical.

In Nginx HTTP reverse proxying, the **`proxy_next_upstream`** directive specifies **which error types or statuses permit passing a request to another upstream server**. Forwarding also depends on limits on attempt count, time, peer health state, HTTP method, ability to replay the request body, and whether the response has already begun sending to the client.

This lesson belongs to the **Availability and Retries** chapter of the `NETWORK_PROXY_NGINX` module. The module covers Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; related topics include caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting in front of backends. The focus here is **choosing retry conditions with `proxy_next_upstream` to raise availability without duplicating side effects or causing request storms against failing systems**.

After studying this lesson, you will be able to:

- Distinguish connection errors, timeouts, invalid response headers, and HTTP statuses 500/502/503/504/429/403/404 in retry decisions.
- Explain `proxy_next_upstream` syntax, default values, `off`, and `non_idempotent` parameters.
- Bound retry loops using `proxy_next_upstream_tries` and `proxy_next_upstream_timeout`, separate from per-attempt connect/read/send timeouts.
- Recognize when retries cannot happen because **the response has already been sent to the client** or **streaming the request body has started**.
- Assess impacts of request idempotency, rate limits, passive upstream failures, session state, and retry storms.
- Build a multi-backend Nginx lab, using `curl` and `$upstream_addr`/`$upstream_status` logs to inspect actual attempt counts.

## 1. What Happens When Proxying to an Upstream Group?

Basic configuration:

```nginx
upstream app_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}

server {
    listen 8080;
    server_name app.example.test;

    location / {
        proxy_pass http://app_pool;
    }
}
```

`upstream` holds **the backends eligible for selection**. Suppose Nginx initially picks `127.0.0.1:9001`. If that attempt encounters an error for which `proxy_next_upstream` permits retrying, Nginx can select another available peer, such as `127.0.0.1:9002`.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx reverse proxy
    participant A as Backend A
    participant B as Backend B
    C->>N: GET /products/42
    N->>A: Attempt 1
    A-->>N: HTTP 502
    Note over N: Is http_502 in proxy_next_upstream?
    N->>B: Attempt 2 (if permitted)
    B-->>N: HTTP 200 + body
    N-->>C: HTTP 200 + body from B
```

**Clients normally see one final HTTP response** rather than every upstream attempt. If no retry occurs or all attempts fail, the client may see an error response. If the second attempt succeeds, the final response can be 200 even though upstream A earlier returned 502.

However, **having multiple backends does not mean Nginx automatically retries every error**, and declaring `proxy_next_upstream` does not guarantee a request will be re-sent. Nginx needs another usable peer and must remain within retry limits.

## 2. Which Conditions Does proxy_next_upstream Control?

Syntax in the HTTP proxy module:

```nginx
proxy_next_upstream error timeout;
```

This value is the **default** per Nginx documentation: permits considering switching to another upstream server when an **error** or **timeout** occurs in the specified phases.

An expanded configuration:

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_next_upstream error timeout invalid_header
                        http_500 http_502 http_503 http_504;
}
```

Key parameters:

| Parameter | When Nginx considers trying another upstream | Notes |
| --- | --- | --- |
| `error` | Error establishing upstream connection, passing request, or reading response header | Covers various network/I/O errors, not synonymous with HTTP 500 |
| `timeout` | Timeout while connecting, passing request, or reading response header | Each phase's timeout has its own directive |
| `invalid_header` | Upstream returns an empty or invalid response header | Related to HTTP/header formatting, not "malformed JSON body" |
| `http_500` | Upstream returns HTTP 500 | **Not retried by default** unless specified |
| `http_502` | Upstream returns HTTP 502 | Must be declared to retry based on **HTTP 502 from upstream** |
| `http_503` | Upstream returns HTTP 503 | Can reflect overload or maintenance; avoid amplifying load |
| `http_504` | Upstream returns HTTP 504 | Not every timeout is safe for replaying a request |
| `http_429` | Upstream returns HTTP 429 Too Many Requests | Careful: switching nodes can bypass intended rate limiting |
| `http_403` | Upstream returns HTTP 403 Forbidden | Can be configured for retry evaluation, **but is not counted as an unsuccessful attempt to mark a peer failed** |
| `http_404` | Upstream returns HTTP 404 Not Found | Same as 403; most APIs **should not retry** when a resource is not found |
| `non_idempotent` | Permits evaluating retries for non-idempotent methods after the request was sent to upstream | **Risk of repeating an operation with side effects** |
| `off` | Disables passing requests to another upstream under this mechanism | Does not mean backends stop returning errors or health checks are disabled |

```nginx
# Example: do not pass the request to another peer.
location /must-fail-directly/ {
    proxy_pass http://app_pool;
    proxy_next_upstream off;
}
```

By default, `proxy_next_upstream` **does not enable** `http_500`, `http_502`, `http_503`, `http_504`, or `http_429`. Hence there is a difference between:

- Connection to upstream refused → can fall under `error` and be retried by default.
- Upstream **returned a valid HTTP 502 response** → requires `http_502` to retry based on status.
- Nginx generates 502 when unable to connect to upstream → a consequence of upstream failure; deciding whether to try another peer happens based on the **network error** before sending the final response.

**Do not equate "final response code is 502" with "the directive received an `http_502` event from the backend."** To know what happened, inspect upstream status, error logs, and the list of attempts.

### 2.1. Different Stages of error and timeout

`error` and `timeout` span several phases:

```mermaid
flowchart TD
    A["Nginx selects backend"] --> B["TCP/TLS connect to upstream"]
    B --> C["Send request headers/body"]
    C --> D["Wait for and read response headers"]
    D --> E["Read response body, send to client"]
    B --> F["error/timeout: retry may be considered"]
    C --> F
    D --> F
    E --> G["Response already started to client?<br/>Retry may no longer be possible"]
```

A request can fail due to:

- **Connection refused**, reset, or connection error before the backend receives the request.
- **Connect timeout** when the backend fails to complete handshake in time.
- **Send timeout** when Nginx cannot send the request upstream at the required pace.
- **Read timeout** while waiting for response headers.
- **HTTP status** from the backend after it has processed the request.

Safety levels differ: connection errors **before sending the request** generally carry less risk of duplicating side effects than timeouts **after the backend has received and processed it**. Even so, the stage at which Nginx detects an error is not proof that the backend **did nothing**.

## 3. Two Often-Confused Concepts: Retrying vs. Marking a Backend Failed

`proxy_next_upstream` both describes when a request may move to another peer and influences how Nginx classifies an **unsuccessful attempt** used in upstream passive failure statistics.

Not every HTTP status eligible for retry causes Nginx to treat the peer as "failed" in passive counters.

| Condition | Usable for retry if configured? | Counted as an unsuccessful attempt when judging peer failure? |
| --- | --- | --- |
| `error` | Yes | Yes, even if not explicitly listed in `proxy_next_upstream` |
| `timeout` | Yes | Yes, even if not explicitly listed |
| `invalid_header` | Yes | Yes, even if not explicitly listed |
| `http_500`/`http_502`/`http_503`/`http_504` | Yes, if listed | Only if listed |
| `http_429` | Yes, if listed | Only if listed |
| `http_403`/`http_404` | Yes, if listed | **Never** counted as an unsuccessful attempt under this mechanism |

**Consequence:** you can configure trying another backend on HTTP 404, but you should not conclude that 404s put the backend into an unhealthy state like a connection failure. This distinction matters when reading `max_fails` and `fail_timeout`.

### 3.1. Upstream Server max_fails and fail_timeout

Example:

```nginx
upstream app_pool {
    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;
}
```

In a multi-peer group, `max_fails=2` and `fail_timeout=10s` track unsuccessful attempts within a window and can temporarily mark a server unavailable via passive failure detection. Which attempts count depends on the classification in the table above.

Distinguish:

- **Current-request retry:** trying another peer per `proxy_next_upstream` and attempt limits.
- **Passive failure tracking:** recording failures to temporarily avoid a peer on subsequent requests.
- **Active health checks:** proactively probing backends if supported by the product/edition/deployment; not an automatic result of a `proxy_next_upstream` line.

For an upstream with only **one server**, picking "another server" is meaningless; passive fail parameters have exceptions per Nginx documentation for single-peer groups. Always verify the exact runtime version and configuration.

### 3.2. Retry Does Not Always Mean a Healthy Alternative Exists

If all backends are failing, retries may only waste time. If backend A returns 503 because a shared database is overloaded, moving to B may also yield 503 and increase total load. Do not treat retries as a cure for logic bugs or shared-infrastructure outages.

## 4. Setting Retry Policy for GET and HEAD

For read endpoints, you can start with a **bounded** configuration:

```nginx
upstream read_api_pool {
    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;
    keepalive 16;
}

server {
    listen 8080;
    server_name api.example.test;

    location /catalog/ {
        proxy_pass http://read_api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 2s;
        proxy_send_timeout 5s;
        proxy_read_timeout 8s;

        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 12s;
    }
}
```

Explanation:

1. `error` and `timeout` allow considering another peer on failures during those respective stages.
2. `http_502`/`http_503`/`http_504` permit considering retries when **upstream returns those HTTP statuses**.
3. `proxy_next_upstream_tries 2` caps **at most two attempts in total**, including the initial attempt, provided enough peers exist.
4. `proxy_next_upstream_timeout 12s` caps the time window spent passing the request to next upstreams under this mechanism; it **does not** replace per-stage timeouts.
5. `proxy_read_timeout 8s` governs waiting between successive upstream reads, not requiring an entire attempt to complete within eight seconds.
6. `max_fails`/`fail_timeout` influence peer eligibility over time and do not replace `proxy_next_upstream_tries`.

This is a **policy example** for read endpoints; do not copy 2s/5s/8s/12s directly into production without measuring latency, SLOs, application timeouts, and other hops.

### 4.1. Why Not Enable Every HTTP 5xx Code?

An HTTP 500 response can stem from a programming bug or input data; resending the same request to another backend will usually fail too. HTTP 503 can reflect maintenance or intentional overload shedding. HTTP 429 can signal a system-wide rate limit rather than "only this node is broken."

Choose retried statuses based on **endpoint contract and failure nature**:

| Response type | Example cause | Consideration |
| --- | --- | --- |
| 502/504 from backend gateway | Inner backend behind gateway had a transient failure | Bounded retry can help if peers are independent |
| 503 from a node under maintenance | Node is not accepting more requests | Retry is reasonable if other nodes have capacity |
| 500 from shared logic bug | Same app version fails across all nodes | Retry usually increases load without raising success rate |
| 429 from account quota | Client exceeded system-wide quota | Retrying another node can bypass quota intent |
| 403 from authorization | Request is forbidden | Normally return 403, do not probe other nodes |
| 404 from missing resource | Valid API response | Normally return 404, do not retry |

**Operational recommendation:** start narrow, measure in practice, and add a condition only when there is evidence the failure is transient and an alternative peer has a meaningful chance of succeeding.

## 5. proxy_next_upstream_tries and proxy_next_upstream_timeout

The two most important directives for preventing unbounded retries:

```nginx
proxy_next_upstream_tries 2;
proxy_next_upstream_timeout 5s;
```

### 5.1. tries Is Total Attempts, Not Extra Retries

In typical usage:

| Value | Practical explanation |
| --- | --- |
| `proxy_next_upstream_tries 1;` | Only one attempt, no switching to another peer |
| `proxy_next_upstream_tries 2;` | At most one initial attempt and one additional attempt |
| `proxy_next_upstream_tries 3;` | At most three attempts, if other peers and conditions allow |
| `proxy_next_upstream_tries 0;` | Imposes no limit via this directive; still subject to other limits and usable peers |

`0` is the documented default for `proxy_next_upstream_tries`, **not "no retries."** To disable passing requests to another peer, use `proxy_next_upstream off;` or set appropriate limits.

Do not confuse `proxy_next_upstream_tries 2;` with `max_fails=2`:

- `tries` caps total attempts **for a single client request**.
- `max_fails` tracks unsuccessful attempts **for an upstream peer within a time period**.

### 5.2. timeout Is the Retry Window, Not Total HTTP Timeout

`proxy_next_upstream_timeout 5s;` sets a time limit for passing a request to the next upstream. The default `0` **disables this dedicated retry time limit**, without disabling connect/read/send timeouts.

Conceptual flow:

```text
Client request
    |
    +-- Attempt 1: connect + send + read headers
    |        |
    |        +-- timeout/error eligible for retry
    |
    +-- Attempt 2: only if time remains in retry window,
    |              tries remain, usable peer exists, and request is retryable
    |
    +-- Final response or error
```

Do not design using naive addition of timeouts. Actual timing also depends on per-operation timeouts, peer selection, when response data is sent, and scheduler/transport behavior. To protect client-side latency, align **end-to-end deadlines** across the application and proxy layers.

### 5.3. Connect/Send/Read Timeouts Differ

```nginx
proxy_connect_timeout 2s;
proxy_send_timeout 5s;
proxy_read_timeout 10s;
```

| Directive | Which wait does it bound? | Not synonymous with |
| --- | --- | --- |
| `proxy_connect_timeout` | Waiting to establish an upstream connection | Total time backend executes business logic |
| `proxy_send_timeout` | Waiting between successive request writes to upstream | Overall deadline for the entire request body |
| `proxy_read_timeout` | Waiting between successive upstream response reads | Requiring the entire response to finish within this window |
| `proxy_next_upstream_timeout` | Time window allotted for trying alternative upstreams | An individual socket timeout |
| `proxy_next_upstream_tries` | Maximum upstream attempts | Number of user requests or existing backends |

A backend emitting SSE or streaming responses can transmit periodic data longer than `proxy_read_timeout` without breaching the silence interval. Mid-stream retries are instead blocked by **whether the response has already been sent to the client**, analyzed next.

## 6. Retries Are Only Possible Before Sending Response Data to the Client

A critical Nginx technical rule: **passing a request to another server is feasible only if response data has not yet been sent to the client** in an irreversible way.

```mermaid
flowchart TD
    A["Request from client"] --> B["Attempt 1 to backend A"]
    B --> C{"Started sending response to client?"}
    C -->|No| D{"Error in retry list?<br/>Peers/tries/time left?"}
    D -->|Yes| E["Next attempt to backend B"]
    D -->|No| F["Return current error/response"]
    C -->|Yes| G["Cannot retract sent bytes"]
    G --> H["Finish/close stream per actual error"]
    E --> I["Send final response to client"]
```

Examples:

- Backend A has sent no headers and the connection resets → Nginx can try B if conditions permit.
- Backend A returns `HTTP 503` and Nginx **has not forwarded the response** to the client → can try B if `http_503` is enabled.
- Backend A sent `HTTP 200` and part of an SSE stream, then dies → Nginx **cannot silently swap the rest of the in-flight response with body from backend B** pretending it is one consistent stream.

The same applies to large file downloads and streamed HTML responses: bytes already sent to the client cannot be "recalled." Design **resume/reconnect** in the application if recovery from broken streams is required.

### 6.1. Response Buffering Affects When Data Leaves Nginx

With `proxy_buffering on`, Nginx can read part of the upstream response ahead of time. This sometimes creates a different window to handle errors before forwarding. However, buffering **does not turn every error after the backend begins responding into a safe retry**, nor is there any promise Nginx will wait for the entire body before sending to the client.

With `proxy_buffering off` (SSE, certain streaming APIs), Nginx typically forwards data earlier; once the client receives the first byte, transparent retry is generally no longer viable. Handle stream errors and reconnect at the application protocol level.

### 6.2. WebSocket and gRPC Streaming Also Require Separate Handling

- **WebSocket:** once the HTTP Upgrade succeeds, the connection becomes a tunnel. You cannot switch backends mid-tunnel via `proxy_next_upstream` alone.
- **gRPC:** uses `grpc_pass` and corresponding `grpc_next_upstream`/limit directives in the gRPC module where supported; do not treat `proxy_next_upstream` as a universal switch for all protocols.
- **SSE:** the initial HTTP request might be retried before the stream starts in some cases, but once events reach the client, the application needs replay, event IDs, or reconnect to recover.

Do not mechanically apply short GET JSON retry policies to **long-lived data streams**.

## 7. Idempotency: Risk of Duplicating Operations on Retry

An **idempotent** request is one where executing it multiple times produces the same intended state effect as executing it once, according to method semantics or application contract. This differs from "only one response succeeds."

Commonly distinguished method groups:

| Method | Idempotent by HTTP semantics? | What to verify |
| --- | --- | --- |
| `GET` | Yes | Do not design GET to trigger dangerous side effects; requests may still log or increment secondary counters |
| `HEAD` | Yes | No response body; can still suffer transient errors |
| `PUT` | Yes by standard semantics | Application must implement properly; do not assume every real PUT is side-effect-free |
| `DELETE` | Yes by standard semantics | Second call's status/result may differ, yet intended resource state remains idempotent |
| `POST` | Not by default | Typically creates orders/payments; retries can duplicate |
| `PATCH` | Not by default | Some patches may be designed idempotent, but not all |
| `LOCK` | Not by default among methods Nginx restricts from retry | Verify application semantics |

**Nginx cannot automatically tell whether a `POST /payments` carries an idempotency key.** Therefore, by default Nginx avoids passing certain non-idempotent methods to another upstream **after the request has been sent to an upstream**.

### 7.1. The non_idempotent Condition Lowers That Guardrail

```nginx
# RISKY ILLUSTRATION ONLY, do not blindly enable on write routes:
proxy_next_upstream error timeout http_502 http_503 non_idempotent;
```

Adding `non_idempotent` allows evaluating retries for requests with non-idempotent methods **even after the request has been sent to upstream**, provided other conditions also allow.

Risk example:

```text
Client POST /payments (order=123)
    |
    v
Backend A receives POST, writes payment to database
    |
    +-- Connection fails before response reaches Nginx
    |
    v
Nginx retries on Backend B (with non_idempotent enabled)
    |
    v
Backend B writes payment a second time
```

**Not every network error means the backend did not process the request.** A response read timeout can occur after the backend committed a transaction. Automatically retrying POSTs based solely on 502/504 risks duplicating side effects.

### 7.2. Safe Retries for POST Require an Application-Level Contract

If retrying a creation operation is mandatory, design:

1. **An idempotency key** generated by the client or issued by the system, stable for the same logical operation.
2. **A shared deduplication store** across all backends, not a single worker's local variable.
3. **Transactional constraints** so only one request executes side effects while duplicates return the recorded result.
4. **TTL, user scope, and request fingerprint** for the idempotency key to prevent accidental collisions or misuse.
5. **Retry budget/deadline** and handling for "outcome unknown" responses.
6. **Testing failure after commit but before response** — the most dangerous scenario.

Even with an idempotency key, **Nginx does not generate or enforce the deduplication contract**. The backend, database, and payment/queue systems must ensure correctness.

### 7.3. PUT/DELETE Do Not Mean Every Retry Is Harmless

Under HTTP Semantics, PUT and DELETE are idempotent regarding **intended state effect**. Yet custom handlers might send emails, call external services, increment counters, or emit non-deduplicated events. Retries can still trigger extra unintended side effects.

Therefore, inspect **endpoint design**, not just the method name, before widening retries on write requests.

## 8. Request Body Buffering Determines Replay Capability

Beyond the method, another constraint is **whether Nginx can still replay the request body**.

With default `proxy_request_buffering on`, Nginx normally reads and buffers the request body before sending upstream. This gives Nginx the ability to re-send the body to another peer, **provided retries are allowed by other conditions**.

```nginx
location /imports/ {
    proxy_pass http://app_pool;

    proxy_request_buffering on;
    proxy_next_upstream error timeout http_502;
    proxy_next_upstream_tries 2;
}
```

Conversely, with streaming uploads:

```nginx
location /upload-stream/ {
    proxy_pass http://app_pool;
    proxy_http_version 1.1;

    # Stream request body while client is uploading.
    proxy_request_buffering off;

    # May NOT be able to switch to another peer
    # once sending the request body has started.
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
}
```

When `proxy_request_buffering off` and Nginx **has started sending the request body to an upstream**, Nginx may **no longer be able to pass that request to the next server**, even if `proxy_next_upstream` permits that error type. This is a practical limit of streaming request bodies: the data may not have been retained in full for replay.

Certain combinations of transfer encoding and upstream HTTP versions can still cause request buffering even when set to `off`. Always test with real clients and your exact Nginx version.

**Do not assume `non_idempotent` solves unreplayable bodies.** `non_idempotent` relaxes the method-based guardrail once a request is sent; it **does not recreate lost body bytes** or prevent duplicate transactions.

### 8.1. Method and Buffering Combination Table

| Situation | Can retry be considered? | Remaining requirements |
| --- | --- | --- |
| GET, connect error before sending request | Usually yes | `error`, peer left, tries, time |
| GET, upstream returns HTTP 503, response not yet sent to client | Yes if `http_503` enabled | Peer left, budget, no other blocks |
| POST, error before Nginx sends request to upstream | Possible | Allowed error type and another peer |
| POST, upstream already received request, `non_idempotent` off | Normally blocked | Not retried merely for status or timeout |
| POST, request sent, `non_idempotent` on | Can be considered | Very risky unless side effects are deduplicated |
| Upload with `proxy_request_buffering off`, partial body sent | Usually cannot replay to another peer | Body-replay limitation independent of HTTP method |
| SSE GET, client already received events | Cannot silently swap backend to continue same response | Needs client reconnect/resume |
| Nginx already sent response headers/body | Cannot replace already-sent response | Must handle stream failure |

## 9. Sample Config: Bounded Retries for Read Endpoints, Protecting Write Endpoints

Within an API, not every `location` needs the same policy.

```nginx
upstream api_pool {
    server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;
    keepalive 16;
}

server {
    listen 8080;
    server_name api.example.test;

    # Example read API without significant side effects.
    location /public/catalog/ {
        proxy_pass http://api_pool;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;

        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 8s;
    }

    # Payment creation route: do not pass request to another peer.
    location /payments/ {
        proxy_pass http://api_pool;

        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_next_upstream off;
    }
}
```

At `/payments/`, `off` **does not** automatically make the payment system highly reliable; it merely avoids one form of automatic Nginx retry. The application still needs idempotency, handling for post-timeout ambiguity, transactional outbox where appropriate, and controlled retries where business logic is understood.

At `/public/catalog/`, the configuration applies to **every method entering that location**, not just GET. Under Nginx's default rules for non-idempotent methods, many write requests will not retry **after being sent**, though retries can still happen if an error occurs before sending. If an endpoint supports both GET and POST with differing side effects, split routes/handlers or apply policies matching the contract; do not assume a location's name restricts HTTP methods.

### 9.1. Forwarded Headers and Host Do Not Control Retries

`proxy_set_header Host $host;` and `X-Request-ID` help backends and tracing, but do not directly affect `proxy_next_upstream` condition matching. If the reverse proxy sits behind another proxy, normalize Host/IP/`X-Forwarded-*` according to your trust boundary; never rely on client-supplied headers to drive retry decisions.

`proxy_set_header` directives **inherit as a group**. When a `location` defines any `proxy_set_header`, it does not inherit the full set from the parent context. Verify all required upstream headers on the final handler.

## 10. http_403, http_404, and http_429: Why Extra Caution Is Needed

### 10.1. Not Every Valid Error Is a Backend Failure

`403 Forbidden` typically indicates unauthorized access. `404 Not Found` typically indicates a missing resource. Retrying on another peer can:

- Add useless load.
- Mask data inconsistencies across replicas, returning 404 sometimes and 200 other times.
- Cause inconsistent authorization if nodes have mismatched policies.
- Hide deployment/synchronization bugs instead of fixing them.

If configured:

```nginx
proxy_next_upstream http_403 http_404;
```

Nginx can evaluate moving to another upstream on those statuses (subject to remaining conditions), yet **neither status counts as an unsuccessful attempt to mark a peer unavailable**. Thus "retrying on 404" and "marking a backend broken on 404" are two separate statements.

### 10.2. 429 Is Usually a Rate-Limit Signal, Not a Server Failure

`429 Too Many Requests` may include `Retry-After` from the application. When a client has exceeded a system-wide quota, switching to backend B instead of A **does not make the request valid**. If every backend reports 429, Nginx retries amplify downstream requests and overload the system.

Consider `http_429` only when rate limiting is genuinely per-node and policy permits another node to serve **without bypassing security/business quotas**. Normally let clients receive 429, honor retry hints, and back off at a layer that understands the quota.

### 10.3. Retries Do Not Replace Circuit Breakers or Capacity Planning

When backends are overloaded, immediate retries can nearly double total attempts relative to legitimate requests if two attempts are enabled. That can cause:

- Growing upstream queues.
- Extra CPU and connection consumption while failing.
- Sharp spikes in p95/p99 tail latency.
- Heavier load on shared databases/queues.
- Small incidents cascading into otherwise healthy nodes.

Bound attempts, timeouts, and concurrency; monitor retry rates and availability. Improving availability via retries must be evaluated alongside **retry storm protection**, load shedding, and degradation policies.

## 11. Nginx Lab: One Backend Returns 502, Another Returns 200

This lab demonstrates **whether an upstream status is configured for retry**. No external app is required, because both backends are simulated by Nginx itself on loopback ports.

**Lab assumptions:**

- `127.0.0.1:19001` is backend A, returning HTTP 502 for a test route.
- `127.0.0.1:19002` is backend B, returning HTTP 200.
- `127.0.0.1:18080` is the reverse proxy in front of both backends.
- Configuration sits inside the `http` context of **a dedicated lab instance**; ports must be free.
- Tested over loopback; do not expose diagnostic endpoints to the Internet.

### 11.1. Two Simulated Backends

```nginx
server {
    listen 127.0.0.1:19001;
    server_name backend-a;
    default_type text/plain;

    location / {
        add_header X-Backend "A-failing" always;
        return 502 "backend A: simulated failure\n";
    }
}

server {
    listen 127.0.0.1:19002;
    server_name backend-b;
    default_type text/plain;

    location / {
        add_header X-Backend "B-healthy" always;
        return 200 "backend B: success\n";
    }
}
```

Backend A **returns a valid HTTP 502**; this is not a connect timeout or connection refused test. Therefore, for Nginx to switch to another backend **based on upstream status 502**, `http_502` must be configured in `proxy_next_upstream`.

### 11.2. Upstream and Two Control Locations

```nginx
upstream retry_demo_pool {
    # In this lab, max_fails=0 avoids having backend A
    # temporarily excluded by passive failure after a few requests,
    # making retry behavior easier to observe.
    server 127.0.0.1:19001 max_fails=0;
    server 127.0.0.1:19002 max_fails=0;
}

log_format retry_demo_log
    'uri="$request_uri" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_response_time="$upstream_response_time"';

server {
    listen 127.0.0.1:18080;
    server_name retry-lab.example;

    access_log /var/log/nginx/retry-demo.log retry_demo_log;

    # Control: no retry on HTTP status.
    location /no-retry/ {
        proxy_pass http://retry_demo_pool;

        proxy_next_upstream off;
    }

    # May switch to another peer if backend returns HTTP 502.
    location /with-retry/ {
        proxy_pass http://retry_demo_pool;

        proxy_next_upstream error timeout http_502;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
```

**Why not promise node A or B for each individual request?** Nginx chooses the initial peer using the upstream's load-balancing method (round robin here). A request may be sent straight to B without needing a retry. If it starts at A and successfully switches to B, the log will show **two upstream attempts**. `max_fails=0` in the lab prevents A from being temporarily excluded while repeating tests; it **does not** mean disabling passive failure tracking in production.

### 11.3. Run and Test with curl

After placing the lab configuration in the proper context and starting Nginx:

```bash
sudo nginx -t
sudo nginx -s reload
```

Send multiple requests to both routes:

```bash
# No retry: some requests can see HTTP 502 from backend A.
curl -i -H 'Host: retry-lab.example' \
  http://127.0.0.1:18080/no-retry/test

curl -i -H 'Host: retry-lab.example' \
  http://127.0.0.1:18080/no-retry/test

# Enable http_502 and at most two attempts.
curl -i -H 'Host: retry-lab.example' \
  http://127.0.0.1:18080/with-retry/test

curl -i -H 'Host: retry-lab.example' \
  http://127.0.0.1:18080/with-retry/test
```

With an upstream pool where one node always returns 502 and the other always returns 200, requests entering `/with-retry/` can switch to B when A is picked first; if B is picked initially, it returns 200 immediately. With no other limits and both backends reachable, **the result is typically 200 from B**.

On `/no-retry/`, requests starting on A return 502 and do not move to B. Requests starting on B return 200. This directly illustrates the difference between `off` and `http_502`.

### 11.4. Observing Two Attempts in Access Logs

Illustrative log example (not live capture):

```text
uri="/no-retry/test" status=502 upstream_addr="127.0.0.1:19001" upstream_status="502" upstream_response_time="0.001"
uri="/no-retry/test" status=200 upstream_addr="127.0.0.1:19002" upstream_status="200" upstream_response_time="0.001"
uri="/with-retry/test" status=200 upstream_addr="127.0.0.1:19001, 127.0.0.1:19002" upstream_status="502, 200" upstream_response_time="0.001, 0.001"
uri="/with-retry/test" status=200 upstream_addr="127.0.0.1:19002" upstream_status="200" upstream_response_time="0.001"
```

Read **`$upstream_addr` and `$upstream_status` together**, not just the final `$status`. The third line indicates the request initially hit 502 on A, then 200 on B. Looking solely at final access-log status = 200 can hide that a backend is continuously returning errors.

Cases involving multiple upstream groups, internal redirects, or complex retries format log entries differently; correlate specific variables and requests.

### 11.5. Experimenting with Policy Changes

Practice step-by-step in the lab environment:

1. Remove `http_502`, keeping only `error timeout` on the retry route. Observe when A returns a **valid HTTP 502**.
2. Restore `http_502`, change to `proxy_next_upstream_tries 1;`. Observe requests starting on A make no second attempt.
3. Change to `proxy_next_upstream_tries 2;`, verify logs show at most two attempts when retry is allowed.
4. Add a backend route returning `404` and test `proxy_next_upstream http_404;`; distinguish retry from unsuccessful attempt.
5. Make backend A **stop listening** on a test port to produce connection refused, then compare against an HTTP 502 sent by a backend.
6. Increase a backend's response-header delay and lower `proxy_read_timeout` to observe `timeout`, then check total latency and budget.

Do not run simulated failures in production, and never configure retries on side-effecting POSTs just to "see how many times Nginx switches."

## 12. Real Logs: What to Read to Know How Many Retries Happened?

For production upstreams, you can define logging:

```nginx
log_format upstream_retries
    'request_id="$request_id" method=$request_method '
    'uri="$request_uri" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/upstream-retries.log upstream_retries;
```

| Variable | Used to observe | Notes |
| --- | --- | --- |
| `$upstream_addr` | Which peers were tried, in logged order | Can contain multiple values on retries |
| `$upstream_status` | Status per attempt/upstream | Separates A's failure from B's final outcome |
| `$upstream_connect_time` | Time to establish connection to each upstream | Not total request time |
| `$upstream_header_time` | Time to receive response headers from upstream | Useful for spotting timeouts/slow first byte |
| `$upstream_response_time` | Upstream response time per attempt | Can hold matching multi-values |
| `$request_time` | Total time Nginx processed the request | Retries can increase client latency |
| `$status` | Final HTTP status | 200 can conceal preceding 5xx attempts |
| `$request_id` | ID for correlating logs | Forward to backends for end-to-end tracing when appropriate |

There is no standard built-in Nginx variable named `$retry_count` that automatically increments for default use. To count attempts, parse `$upstream_addr`/`$upstream_status` or use properly instrumented tracing/metrics. Multi-value fields may contain commas, colons, or other separators during internal redirects; do not split strings naively in log pipelines.

### 12.1. Metrics to Monitor

At minimum, monitor:

- **Retry attempt rate:** upstream attempts per client request.
- **Retry success rate:** proportion of requests rescued by a subsequent peer.
- **Per-node upstream failure rate:** a node returning 502s continually can be masked by final 200s.
- **Tail latency:** p95/p99 rises when multiple attempts occur.
- **In-flight requests/connections:** retry storms inflate load and hold connections.
- **HTTP method:** detect if POST/PUT/PATCH requests are retried contrary to policy.
- **Client errors:** client disconnects, request deadline expirations, timeouts at load balancers ahead of Nginx.
- **Duplicate operations:** application-level idempotency-key metrics for write endpoints.

A dashboard plotting only post-Nginx `$status` 200/500 can give an overly optimistic view of backend health.

## 13. Common Mistakes When Configuring proxy_next_upstream

| Symptom | Possible cause | Verification and fix |
| --- | --- | --- |
| Backend returns HTTP 502 yet Nginx does not try another node | Only `error timeout` set, `http_502` not enabled | Check `$upstream_status` and `proxy_next_upstream` |
| Nginx itself returns 502 on connection refused | No other peer or retry capped; not necessarily missing `http_502` | Check error log, `$upstream_addr`, and peer list |
| Retry configured, yet only one backend exists | No alternative upstream peer exists | Add a real backend or accept failing fast |
| `proxy_next_upstream_tries 2` yet only one attempt occurs | Error type disallowed, no peers left, response/body already sent, or budget exhausted | Check event type, timings, and request method |
| POST does not retry after backend received request | Default guardrail on non-idempotent methods | Do not enable `non_idempotent` without safe deduplication |
| `non_idempotent` enabled yet streaming upload does not retry | Body partially sent, no copy to replay | Check `proxy_request_buffering` and upload architecture |
| User gets duplicate orders on retry | Side effects committed before timeout, request replayed | Use idempotency keys and transactional dedup |
| HTTP 404 increases latency or yields inconsistent results | `http_404` enabled despite 404 being a normal business response | Return 404 directly, fix replica consistency if needed |
| HTTP 429 increases load instead of shedding it | Cross-node retries bypass rate limits or amplify overload | Remove `http_429` unless policy explicitly justifies it |
| Retries succeed yet a node keeps receiving traffic and failing | `max_fails`/`fail_timeout` unsuitable, disabled, or error uncounted | Check passive failure settings and peer state |
| Node appears marked down after timeout bursts | Timeouts/errors counted as unsuccessful attempts | Inspect `max_fails`, `fail_timeout`, and time window |
| Partial SSE sent before backend dies, no retry | Response already sent to client | Design reconnect/replay, do not expect transparent retry |
| Fast backend GET still shows high latency | First attempt waits a long timeout before switching peers | Reduce timeouts based on latency budget, do not blindly raise tries |
| HTTP 500 repeats across all backends | Shared logic bug or database failure | Fix root cause, avoid retry storms |
| Added `proxy_next_upstream` in `server` while location overrides | Scope/inheritance differs from expectation | Run `nginx -T` to inspect active directives on the handler |
| Proxy already sent response to client before upstream failed | Cannot recall already-sent response | Log mid-stream failure, recover at application level |

## 14. Designing a Retry Budget for a Real Service

Instead of "two backends means try twice," design retries around latency and availability goals.

Suppose a read API targets most requests completing under 500 ms. If `proxy_read_timeout` is 10 seconds, waiting 10 seconds on the first attempt before trying B can **save the response while violating the latency SLO**. A request succeeding after 10 seconds fails the desired user experience.

Planning steps:

1. Measure normal backend latency and p95/p99 tail latency.
2. Identify errors likely to resolve on another peer: connection errors, connect timeouts, certain 502/503/504s.
3. Choose **at most 2 attempts** when per-attempt success probability is high and added load is acceptable; do not treat this number as a universal standard.
4. Set connect/read/send timeouts per attempt aligned with SLOs and real behavior.
5. Configure `proxy_next_upstream_timeout` if you need to cap the retry chain.
6. Align deadlines across browser/API client, edge CDN, and Nginx/backend; avoid leaving upstreams working long after clients abandon requests where possible.
7. Assess retry storms when multiple clients or proxy tiers retry together.

### 14.1. Multiplicative Retries Across Multiple Layers

If the client SDK retries twice, the CDN retries twice, and Nginx also tries two upstreams, one logical operation can create more downstream attempts than expected.

```text
Client retry layer:       up to 2 requests
Edge retry layer:         up to 2 attempts / request
Nginx upstream attempts:  up to 2 attempts / edge attempt

Theoretical ceiling in a simple model:
2 × 2 × 2 = 8 backend attempts for one logical operation
```

Not every request hits this ceiling, which is still why **retry budgets must be coordinated across layers** rather than having each layer add retries independently.

### 14.2. Where Do Circuit Breakers, Load Shedding, and Backoff Belong?

`proxy_next_upstream` enables peer switching, but by itself does not provide:

- Exponential backoff for an operation.
- Distinguishing shared-infrastructure failures from single-backend errors.
- Per-user/account retry limits.
- Transaction deduplication.
- Active health checks across every Nginx edition.
- Mid-stream recovery.

When a system requires richer policies, combine upstream failure tracking, connection/rate limits, circuit breakers at the gateway or application, and client retry strategies. All layers must align on one **retry budget** to avoid amplifying incidents.

## 15. Verifying Configuration and Behavior Before Production

Minimum testing checklist:

1. **Identify the actual route:** which `server_name`/`location` handles the request, and which upstream group `proxy_pass` targets.
2. **Inspect effective values:** `proxy_next_upstream`, `_tries`, `_timeout`, connect/send/read timeouts, `proxy_request_buffering`.
3. **Check peers:** backend count, weights, `down`, `max_fails`, `fail_timeout`, and connectivity.
4. **List simulated conditions:** TCP refused/reset, pre-header timeouts, HTTP 500/502/503/504/429/403/404, mid-response failures.
5. **Check methods:** GET/HEAD, side-effecting POST, PUT/PATCH/DELETE per contract.
6. **Check request bodies:** small buffered bodies and streaming uploads; do not assume identical retry behavior.
7. **Measure final results and attempts:** `$status`, `$upstream_addr`, `$upstream_status`, per-attempt timings, request IDs.
8. **Test backend down, recovery, and maintenance:** verify requests move to proper peers and health state recovers.
9. **Watch SLOs:** latency, retry rate, node CPU/connections, impact on normal traffic.
10. **Review business risk:** every transactional route needs explicit policy; never turn on `non_idempotent` broadly.

Nginx verification commands:

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T

# Reload only the right instance after valid checks:
sudo nginx -s reload
```

`nginx -t` validates syntax and config loading preconditions; `nginx -T` shows included files and where directives are declared. Neither **proves** a route retries safely under real failures: run controlled failure injection in a test environment you manage.

## 16. Practice Questions with Answers

**Q1.** Nginx has `proxy_next_upstream error timeout;`. Backend A returns a valid HTTP 502. Will Nginx automatically retry on B solely due to status 502?

**Answer:** No. `error`/`timeout` do not automatically include **HTTP 502 returned by upstream**. You need `http_502` to retry based on that status.

**Q2.** An upstream TCP connection is refused, and Nginx returns a final 502. Must `http_502` always be added to try another peer?

**Answer:** No. Connection refused falls under connection errors (`error`), which is distinct from a backend intentionally sending HTTP 502. Check alternative peers and tries/time limits.

**Q3.** Does `proxy_next_upstream_tries 2;` mean Nginx will try two more backends after the initial attempt?

**Answer:** No. It limits to **two total attempts** in typical usage, i.e., at most one additional retry after the initial attempt.

**Q4.** If `proxy_next_upstream_tries 0;` is set, does that disable retries?

**Answer:** No. `0` disables the attempt cap of this specific directive; conditions, peers, and other limits still apply. Use `proxy_next_upstream off;` to disable switching to another peer.

**Q5.** HTTP 404 is configured in `proxy_next_upstream`. Does Nginx mark that backend unhealthy under `max_fails` solely from 404s?

**Answer:** No. HTTP 403/404 are never counted as unsuccessful attempts for this mechanism, even when configured to allow status-based retries.

**Q6.** Nginx has already sent HTTP 200 and three SSE events to the client, then backend A fails. Can `proxy_next_upstream` seamlessly continue from B?

**Answer:** No. Already-sent response data cannot be retracted. Application-level reconnect/replay or in-band error handling is required.

**Q7.** `POST /payments` was committed by backend A, but Nginx did not receive the response. If `non_idempotent` is enabled, what danger arises?

**Answer:** Nginx could resend the request to B and create a duplicate transaction. You must have idempotency keys and durable deduplication before allowing retries.

**Q8.** `proxy_request_buffering off;` is used for large uploads and Nginx already sent part of the body to A. Can `proxy_next_upstream` always replay the body to B?

**Answer:** No. Once the request body has begun streaming in unbuffered mode, Nginx may be unable to pass the request to another peer, regardless of other retry settings.

**Q9.** An API receives 429 due to an account-wide quota. Should `http_429` be enabled to switch backends until hitting a node that returns 200?

**Answer:** Typically no. Retrying across nodes can bypass quotas and trigger retry storms. Consider only when architecture, quota scope, and load are explicitly designed for it.

**Q10.** A final request returns 200, yet the log shows `upstream_status="502, 200"`. Can we conclude backend A is always healthy?

**Answer:** No. The request suffered an unsuccessful HTTP 502 attempt before being rescued by another peer. Analyze per-node upstream stats and retry rates, not just final status.

**Q11.** Does adding `proxy_next_upstream_timeout 5s;` turn `proxy_read_timeout 10s;` into 5 seconds?

**Answer:** No. The two directives bound different aspects: the retry window versus the upstream read interval. Evaluate both within the end-to-end deadline.

**Q12.** Why can retrying HTTP 500s caused by a shared database outage worsen the system?

**Answer:** All backends may share the failing database. Retries multiply attempts, connections, and load, increasing latency without improving success rates.

## 17. Key Reminders for Operating Multi-Upstream Nginx

When a request fails, walk through these questions:

1. **What actually failed?** Connection, timeout, invalid header, or upstream HTTP status?
2. **Does `proxy_next_upstream` permit that failure type?**
3. **Is the request retryable?** Response not yet sent to client, request body replayable, method not blocked by non-idempotent safeguards?
4. **Are budget and another peer still available?** Tries, retry timeout, backend state.
5. **Is retrying business-safe?** Read GET differs from payment POST; 429/403/404 usually carry specific meanings.
6. **Are attempts observable?** Inspect `$upstream_addr`/`$upstream_status` and timings, not only final `$status`.

**Conclusion:** `proxy_next_upstream` helps Nginx improve availability during transient peer failures, but is safe only when configured with proper **conditions, attempt counts, timeouts, HTTP methods, and request replay capability**. Retries must be treated as part of session, transaction, traffic-management, and error-handling architecture—not a "more tries is always better" switch.

## References

- [Nginx — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [Nginx — ngx_http_proxy_module: proxy_next_upstream_tries](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_tries)
- [Nginx — ngx_http_proxy_module: proxy_next_upstream_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream_timeout)
- [Nginx — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering)
- [Nginx — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Nginx — ngx_http_upstream_module: server / max_fails / fail_timeout](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server)
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html)
- [RFC 9110 — HTTP Semantics (idempotent methods)](https://www.rfc-editor.org/rfc/rfc9110)
