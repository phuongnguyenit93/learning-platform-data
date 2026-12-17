# HTTP Method Idempotency and Duplicate-Action Risks on Retry

## 1. The Problem: One Button Click Can Create Two Orders

Suppose a user clicks **Pay** in an application:

~~~text
Client                  Nginx gateway                    Orders API
   │ POST /orders            │                                │
   ├────────────────────────>│───────────────────────────────>│
   │                         │                  Create order #501
   │                         │                  Deduct inventory
   │                         │<──── response 201 ─────────────┤
   │                         X  Connection lost / incomplete   │
   │                         │     response received          │
   │  502 or timeout         │                                │
   │<────────────────────────┤                                │
   │                         │                                │
   │  Retry POST /orders     │                                │
   ├────────────────────────>│───────────────────────────────>│
   │                         │                  Create order #502
   │                         │                  Deduct inventory 2nd time
   │                         │                                │
~~~

The first request **may have been processed successfully on the backend** even though the client received 502/504, lost connectivity, or got no response. If the client or proxy layer retries an order-creation operation without deduplication, the system can create two orders, deduct inventory twice, or send two payment charges.

Conversely, a pure read **GET** request can generally be retried on connection errors if the server genuinely only reads. The difference comes down to **idempotency** of HTTP methods and how the application executes business logic.

This lesson belongs to the **Availability and Retries** chapter of the **NETWORK_PROXY_NGINX** module. Learners practice Nginx as a web server and reverse proxy with `server`, `location`, `upstream`, load balancing, and TLS/HTTPS; topics also connect to caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting.

**After this lesson, learners will be able to:**

1. Distinguish **safe**, **idempotent**, and **cacheable** HTTP methods.
2. Explain why repeating PUT/DELETE typically differs from repeating POST/PATCH, and why responses may differ even when operations are idempotent.
3. Read and configure `proxy_next_upstream`, attempt limits, and conditions for switching to another upstream.
4. Distinguish errors **before the backend receives a request** from **uncertain outcomes after the backend may have committed**.
5. Design `Idempotency-Key` to prevent duplicate order creation or payments.
6. Test retries, timeouts, failover, body buffering, request IDs, and logging across multiple backends.

## 2. Three HTTP Properties Frequently Confused

### 2.1. Safe: Requests Not Intended to Alter Business State

A method is **safe** when the client's request semantics are essentially read/observation, asking for no state modification on the target resource. Examples: `GET /products/42` or `HEAD /products/42`.

A server may still write access logs, increment counters, or update metrics while handling GET. Such operational side effects do not make GET an intentional "write an order" action. However, any API using `GET /delete?id=42` to delete data **violates safe semantics**; it is dangerous because caches, crawlers, browsers, or monitors can issue GET automatically.

Commonly defined safe methods are **GET, HEAD, OPTIONS, and TRACE**. TRACE carries security considerations, so many systems disable or omit it; it is unnecessary for ordinary web applications.

### 2.2. Idempotent: Repeating the Operation Does Not Multiply Intended Effects

A method is **idempotent** when the **intended effect on server state** of N identical requests equals the effect of a single request.

Writing `f` for the operation on state `S`, the intuition of idempotency is:

\[
f(f(S)) = f(S)
\]

Example:

~~~http
PUT /users/42/preferences HTTP/1.1
Content-Type: application/json

{"theme":"dark"}
~~~

If the server implements PUT properly as replacing/setting a specific state, sending this request 5 times leaves the user's preferences at `theme=dark`. That is idempotency of the **requested effect**.

Conversely:

~~~http
POST /wallets/42/transactions HTTP/1.1
Content-Type: application/json

{"type":"debit","amount":100}
~~~

If each POST creates a debit transaction of 100, sending it twice reduces the balance by 200. This request is **not idempotent under normal implementation**.

**Do not confuse with "identical responses":** the first DELETE may return `204 No Content` and the second DELETE may return `404 Not Found`, yet the resource state after both is "deleted." Idempotency does not require identical status codes or response bodies across calls.

### 2.3. Cacheable Is a Distinct Property

Some GET/HEAD responses can be cached depending on headers and policy. Specifications define cases where POST responses can be cacheable, yet not every proxy caches POST by default.

- **Safe** speaks to requests not intending business-state changes.
- **Idempotent** speaks to the effect of repeated requests.
- **Cacheable** speaks to reusing responses under caching rules.

Do not conclude "retryable" simply because a response is cached, or "idempotent" simply because a URL has `Cache-Control`.

## 3. Semantics Table of HTTP Methods

| Method | Safe by semantics? | Idempotent by semantics? | Proper example | Pitfall |
|---|---|---|---|---|
| **GET** | Yes | Yes | Reading a product list | Using GET to delete or record transactions |
| **HEAD** | Yes | Yes | Reading response metadata without body | Handler accidentally creates data |
| **OPTIONS** | Yes | Yes | Discovering supported methods/options | Inconsistent CORS handling |
| **TRACE** | Yes | Yes | Diagnostics when allowed | Should not be enabled unnecessarily for security reasons |
| **PUT** | No | Yes | Setting resource content to a defined state | Every PUT also increments counters or sends emails as a new transaction |
| **DELETE** | No | Yes | Ensuring a resource no longer exists | Every DELETE triggers an independent side effect |
| **POST** | No | Not guaranteed | Creating orders, payments | Retries can create two tasks |
| **PATCH** | No | Not guaranteed | Partial resource modification | Incrementing stock is non-idempotent; setting a value can be idempotent |

This table describes **standard semantics**, not a promise that every real application implements them faithfully. A poorly written API can still make GET alter business state or make PUT insert duplicate records continuously.

### 3.1. PUT: Sending the Target State Again

~~~http
PUT /devices/15/config HTTP/1.1
Content-Type: application/json

{"enabled":true,"mode":"standard"}
~~~

If PUT expresses "set config to exactly this value," repeating the identical request will not toggle state multiple times. Returning `200` first and `204` later remains valid.

However, if the server treats each PUT as "spawn a new config job" and calls an external service every time, that business side effect can repeat. In that case, fix the design or add deduplication rather than trusting the method name.

### 3.2. DELETE: Identical Final State

~~~http
DELETE /sessions/abc HTTP/1.1
~~~

The first call deletes the session; the next sees the session does not exist. The final state—"session abc no longer exists"—is identical.

**Note:** If DELETE also charges a fee, sends an email, or triggers a refund on every invocation, that business logic is not automatically idempotent. Idempotency must be verified across **meaningful business effects**, not merely whether the resource remains.

### 3.3. POST: Can Be Made Idempotent at the Application Layer

POST is not guaranteed idempotent by method semantics. However, **a specific POST API can be designed to behave idempotently** using an idempotency key or known operation identifier.

For instance, two order-creation POSTs sharing the same `Idempotency-Key` and payload can produce a single order even though the HTTP request was sent twice. This is an **application-provided contract**, not an inherent guarantee of Nginx or POST.

### 3.4. PATCH: Depends on the Transformation

These two requests differ:

~~~text
PATCH set stock = 20       → repeated many times, stock stays 20
PATCH increment stock + 5  → repeated twice, stock increases by 10
~~~

PATCH is not declared idempotent in general; a specific patch document may be idempotent depending on the operations. In JSON Patch, `replace` with a fixed value differs from `add` to an array, while `test` can check preconditions.

## 4. Why a Timeout Does Not Mean the Operation Failed

Consider two timelines.

### 4.1. Failure Before Backend Receives the Request

~~~text
Client     Nginx            Backend A           Backend B
   │          │                   │                   │
   │ GET      │                   │                   │
   ├─────────>│ TCP connect error X                   │
   │          │──────────────────>X                   │
   │          │ retry before processing               │
   │          ├──────────────────────────────────────>│
   │          │                    200                │
   │<─────────┴───────────────────────────────────────┤
~~~

When Nginx cannot open a connection to A, the request has not reached application A. Trying another backend can avoid a client error without causing side effects on A (assuming nothing else ran pre-connect).

### 4.2. Failure After Backend May Have Committed

~~~text
Client        Nginx              Backend A
   │ POST       │                    │
   ├───────────>│───────────────────>│
   │            │                    ├─ write transaction
   │            │                    ├─ commit database
   │            │                    └─ send response 201
   │            │<── connection lost X
   │            │                    │
   │<── 502/504 │                    │
   │            │                    │
   │ Retry POST │                    │
   ├───────────>│───────────────────>│
   │            │                    └─ risk creating 2nd time
~~~

Not receiving a response at the client **does not imply** the backend failed to execute business logic. A 502/504, connection reset, or client timeout can leave the outcome in an **ambiguous state** (*ambiguous outcome*).

This is the root cause of many "customer charged twice" or "API returned error yet order still exists" incidents.

### 4.3. What Do HTTP Codes Reflect?

| Code / symptom | Cautious interpretation | Auto-retry? |
|---|---|---|
| `502 Bad Gateway` | Gateway got an invalid response or failed communicating upstream | Depends on cause, method, and potential side effects |
| `503 Service Unavailable` | Service temporarily unavailable | Possible per `Retry-After` and policy; check idempotency |
| `504 Gateway Timeout` | Gateway did not get upstream response in time | Backend may still be processing or already committed |
| `429 Too Many Requests` | Being rate-limited | Honor `Retry-After`/backoff; do not burst-retry immediately |
| `408 Request Timeout` | Request did not complete within server timeout | Verify state and client behavior |
| `499` in Nginx log | Client closed before server finished responding | Not a formal HTTP response; backend may still be running |
| Client timeout without status | No response arrived within client deadline | Insufficient evidence to conclude operation did not run |
| `400/401/403/404` | Usually bad request, auth, permission, or missing resource | Do not retry blindly, absent specific justified cases |

Even when retrying read requests, cap time and frequency so overloaded backends are not pushed further down.

## 5. Retries in Nginx: proxy_next_upstream

### 5.1. When Does Nginx Try Another Backend?

In HTTP reverse proxying, `proxy_next_upstream` defines when Nginx can pass a request to the next upstream server. Example:

~~~nginx
upstream catalog_backend {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /catalog/ {
        proxy_pass http://catalog_backend;

        proxy_connect_timeout 2s;
        proxy_read_timeout 15s;

        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
~~~

This permits Nginx to **consider** trying another backend on listed connection errors, timeouts, or status codes. It does not mean Nginx **always** retries twice: another usable backend must exist, limits must not be exhausted, response data must not have been sent to the client, and request/method/body rules must allow it.

- `proxy_next_upstream error`: error communicating with upstream across Nginx-supported phases.
- `timeout`: timeout in those corresponding phases.
- `http_502 http_503 http_504`: treat these response codes as eligible conditions to switch to another upstream.
- `proxy_next_upstream_tries 2`: caps total upstream attempts per directive.
- `proxy_next_upstream_timeout 5s`: caps the time window for switching to a next server; not an end-to-end client deadline.
- `proxy_connect_timeout 2s`: limits time to establish an upstream connection.

In this setup `proxy_read_timeout 15s` still applies per read phase; client, LB, and application limits must be evaluated together.

### 5.2. Default Does Not Mean Every 5xx Is Retried

`proxy_next_upstream` commonly defaults to:

~~~nginx
proxy_next_upstream error timeout;
~~~

This means connection/timeout errors can trigger trying another upstream; it **does not automatically include 500/502/503/504** just for being 5xx. Status-based retries must be configured explicitly.

Conditions such as `error`, `timeout`, and `invalid_header` count as failed upstream attempts under health/fail accounting rules; optional HTTP codes like 500/502/503/504/429 count only when explicitly configured. `403` and `404` are never treated as "unsuccessful attempts" under this server-switching mechanism.

Distinguish:
- **Picking another upstream** for an in-flight request;
- **Temporarily marking a server failed** via `max_fails`/`fail_timeout`;
- **Active health checks** in certain products/editions;
- **Client sending a brand-new request** after receiving 502/504.

These are distinct mechanisms that can occur back-to-back.

### 5.3. Crucial Limit: Response Already Sent to the Client

Nginx can try a next server only if **nothing has been sent to the client** for the current response. Once the backend sent response headers or part of the body and Nginx forwarded it to the client, those bytes cannot be retracted and transparently replaced by a new response from another backend.

This relates to `proxy_buffering` on the **response path**, though you should not assume enabling buffering makes every mid-response error retryable. Request state, method, and sent bytes must all be checked separately.

### 5.4. Non-Idempotent Methods Are Restricted from Retry

Nginx handles methods not considered idempotent cautiously—for example **POST, PATCH, LOCK**. Such requests are normally not passed to a next server **if the request has already been sent to the first upstream**.

The directive provides:

~~~nginx
proxy_next_upstream error timeout non_idempotent;
~~~

which relaxes the retry guardrail for such methods when other conditions are met. **Do not enable `non_idempotent` arbitrarily** on endpoints creating orders, payments, transfers, or sending emails, because a request processed by one backend whose response failed in transit can execute a second time on another server.

At the same time, do not claim "POST is never retried" solely because `non_idempotent` is absent: if an error happens **before the request is sent to upstream**, Nginx can still try another server per policy.

### 5.5. Request Buffering Also Affects Retryability

For large POST uploads:

~~~nginx
proxy_request_buffering on;
~~~

Nginx can store the body before sending upstream, enabling retries when the body hasn't been streamed irreversibly.

Conversely:

~~~nginx
proxy_request_buffering off;
~~~

streams the body to the backend immediately, yet once Nginx **begins sending the request body** to an upstream, switching the request and body to another upstream is severely constrained. Adding `proxy_next_upstream http_502;` does not make Nginx safely replay already-streamed bytes.

**Remember:** buffering only handles storing/re-transmitting bytes at the proxy; it **creates zero business idempotency on the backend**.

## 6. Sample Config: Conservative Retries for Reads, Restricted Retries for Writes

Suppose the same app exposes a catalog read route and a payment creation route. This is a **policy-oriented sample** to place inside an existing `http` block; backend IPs are illustrative:

~~~nginx
upstream app_backend {
    server 10.0.0.11:9000 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:9000 max_fails=2 fail_timeout=10s;
}

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/api-access.log;

    # Read endpoint; verify the app truly performs reads only.
    location /catalog/ {
        proxy_pass http://app_backend;
        proxy_set_header Host app.internal.test;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 2s;
        proxy_read_timeout 10s;
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 4s;
    }

    # Sensitive side-effecting endpoint.
    location = /payments {
        proxy_pass http://app_backend;
        proxy_set_header Host app.internal.test;
        proxy_set_header X-Request-ID $request_id;

        proxy_request_buffering on;
        proxy_connect_timeout 2s;
        proxy_read_timeout 20s;

        # Do not automatically pass the same request to another server.
        proxy_next_upstream off;
    }

    location / {
        return 404;
    }
}
~~~

This sample shows two **different** decisions:

- `/catalog/` prioritizes availability by trying another backend on matching errors. Even on a read route, ensure the server never uses GET for write actions.
- `/payments` avoids automatic Nginx retries. However, it **does not prevent clients, SDKs, CDNs, or upstream LBs from re-sending the request**. The payment application still needs business deduplication.

`proxy_next_upstream off` trades some single-request availability to lower the chance of the proxy replaying a dangerous operation. The final choice depends on the API contract and business requirements, not a blanket rule that every POST must turn off all retries.

**Separate policies by method when one route handles both reads and writes:** Nginx `location` matches URIs, not splitting GET and POST into separate business paths automatically. If `/catalog/` also accepts POSTs that create data, do not treat every request under that prefix as safe merely because the path suggests "catalog." Enforce policies per API contract, restrict methods, or split routes cleanly.

## 7. Retry Is Not a Single Decision Made Only at Nginx

A request can be retried at **multiple tiers**:

~~~text
Browser / mobile SDK (retry 3)
           │
           ▼
CDN / Load balancer (retry 2)
           │
           ▼
Nginx gateway (tries 2)
           │
           ▼
Application SDK calling payment provider (retry 3)
~~~

In the worst case, nested retry loops amplify backend calls. For example, three tiers with up to three tries each can generate up to **27 attempts** at the deepest tier during an outage if retries nest directly. This illustrates *retry amplification*, not an exact prediction for every Nginx config.

### 7.1. Why Excessive Retries Hurt Availability

When a backend is overloaded:

1. The first request times out.
2. Client or proxy retries immediately.
3. The backend receives extra requests while old ones may still be running.
4. Queues, connection pools, and databases saturate further.
5. More new requests time out, fueling a retry amplification loop.

Mitigations:

- Cap **attempt counts** and total time/budget.
- Prefer retrying at **one clearly governed tier** instead of letting every tier max out retries.
- Use **exponential backoff and jitter** in appropriate clients/SDKs; `proxy_next_upstream` is not a general-purpose backoff library with jitter.
- Honor `Retry-After` on appropriate responses, especially 429/503 per service contract.
- Consider circuit breakers, concurrency caps, and load shedding at proper layers.
- Enforce an end-to-end deadline: retries should not outlive the time the client still wants a result.

### 7.2. Illustration of Backoff with Jitter

A client receiving 503 on an operation **eligible for retry** can use an example schedule:

~~~text
Initial:   send request immediately
Retry #1:  wait randomly between 0–0.5 seconds
Retry #2:  wait randomly between 0–1.0 seconds
Retry #3:  wait randomly between 0–2.0 seconds
Stop when deadline or max attempts are reached
~~~

Intervals are illustrative; real values must fit SLOs, latencies, and upstream guidance. For write POSTs, apply retry schedules only after the backend supports idempotency and outcome verification.

## 8. Idempotency-Key: The Foundation of Business Deduplication for POST

### 8.1. What in a Request Identifies a Single Operation?

The client generates **one unique key per business intent**, such as creating an order:

~~~http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: "order-2f6e1b3d-4a9c-4e02-8d5d-10c2f850be0c"

{"sku":"BK-42","quantity":1}
~~~

If no response arrives, the client **retries with the same key and identical payload**, never minting a fresh key merely because it is the second attempt.

~~~text
Logical operation: create one order with sku BK-42
         │
         ├─ Attempt 1  Idempotency-Key = K
         ├─ Attempt 2  Idempotency-Key = K
         └─ Attempt 3  Idempotency-Key = K

Desired outcome: at most one order committed for K.
~~~

Many APIs use `Idempotency-Key`, yet exact semantics must be **specified in the API contract**: key format, scope, retention TTL, duplicate responses, mismatched-payload handling, and in-progress behavior.

Never use `X-Request-ID` auto-generated per request by Nginx as an idempotency key. Each client retry gets a new request ID, whereas an idempotency key must **remain constant across attempts of the same logical operation**.

### 8.2. Key Scope Must Be Tightly Bound

A key is normally bound to:

- Authenticated user/tenant or owner.
- Side-effecting action/endpoint name.
- Client-supplied `Idempotency-Key`.
- Fingerprint of request content (body and relevant parameters).
- Idempotency record retention TTL per contract.

Example logical key:

~~~text
(scope) = tenant=acme, operation=create_order
key     = 2f6e1b3d-4a9c-4e02-8d5d-10c2f850be0c
hash    = SHA-256(canonicalized relevant request)
~~~

If the same tenant, operation, and key are reused with a **different payload**, the backend should neither silently treat the new request as the old one nor create a different operation. Return a conflict error (e.g., 409/422 per contract) requiring a new key for a new business operation.

**Do not treat the key as an authentication credential.** A key does not prove the caller owns the order. Authorization must be verified from a valid principal/tenant.

### 8.3. Persisting Idempotency State Durably and Atomically

Minimal processing flow:

~~~text
POST /orders (key=K, body=B)
         │
         ▼
Authenticate user/tenant and validate request
         │
         ▼
Look up (tenant, operation, K)
         │
         ├── Missing ──> Atomically claim processing lock
         │                 │
         │                 ▼
         │              IN_PROGRESS
         │                 │
         │                 ▼
         │              Execute business logic
         │                 │
         │                 ▼
         │              COMMITTED + result reference
         │                 │
         │                 └── Return 201/200
         │
         ├── Already COMMITTED, fingerprint matches
         │                 └── Return stored result per contract
         │
         ├── IN_PROGRESS
         │                 └── Controlled wait or tell client to retry later
         │
         └── Fingerprint mismatch
                           └── Report key/payload conflict
~~~

The decisive point is **the key and business effect must be coordinated atomically**. It is insufficient to write:

~~~text
if key not found:
    create_order()
    insert_key()
~~~

Two concurrent requests can both see "key missing," both create orders, and only then insert the key. You need unique constraints, transactions, locking, or equivalent concurrency control in the data store. The idempotency table and order record may need updating inside the same database transaction.

If business logic calls **external services** such as a payment gateway, an internal DB transaction cannot automatically make the external call atomic. Use the payment provider's idempotency support, outbox/saga patterns, transaction references, and reconciliation jobs to avoid double charges.

### 8.4. Responses for Repeated Calls

An API may define:

| Scenario | Sensible behavior |
|---|---|
| New key + valid payload | Execute operation, return 201/202 or appropriate status |
| Existing key + matching payload + committed | Return stored result or reference to original operation |
| Existing key + different payload | Conflict/validation error per API contract |
| Existing key + operation still running | 409/202 or controlled wait/status endpoint per contract |
| Expired key | Explicitly documented as eligible to act as new key; avoid accidental duplication |

There is no single mandatory HTTP status across all idempotency-key implementations. What matters is consistency between API documentation and client/backend behavior.

### 8.5. Expired Keys and Very Late Retries

If a system stores keys for 24 hours, yet a client retries after 48 hours, the backend may no longer recognize the old key and create a new operation. For financial workflows, use sufficiently long key retention and outcome-verification mechanisms, sometimes backed by long-lived transaction references.

Besides keys, expose a status lookup endpoint by **business operation ID** so clients can ask "was this order created?" instead of blindly re-POSTing after a timeout.

## 9. A Request ID Is Not an Idempotency Key or Trace ID

| ID type | Who typically creates it? | Purpose | Preserved across attempts? |
|---|---|---|---|
| `X-Request-ID` | Edge Nginx/gateway or app | Correlate logs for one request | Usually differs across separate HTTP requests |
| `Idempotency-Key` | Client per logical operation | Prevent duplicate side effects | **Must remain identical** across attempts of the same operation |
| Trace ID | Instrumentation/tracer | Link spans in distributed tracing | Depends on client trace propagation; not a business dedup key |
| Business operation ID | Application | Look up order/transaction status | Typically durable long-term |

Example:

~~~text
operation ID = order-intent-882
idempotency key = K

attempt 1: request_id=R1, key=K, operation=882, timeout
attempt 2: request_id=R2, key=K, operation=882, 200 cached result

Backend: created order #501 only once.
~~~

If the backend logs only request ID R1 without linking the business operation, looking up R2 may fail to reveal the original root cause. Structured logging should therefore record `request_id`, a **controlled/redacted** form of `idempotency_key`, business operation ID, and commit state.

Avoid logging raw keys if they may contain sensitive details or enable abuse; log hashes or truncated tokens per security policy.

## 10. Client Retries and Server Retries Are Different

### 10.1. Clients Can Send New Requests After Receiving 502/504

Even when Nginx is configured with `proxy_next_upstream off;`, clients or mobile SDKs can still retry:

~~~http
POST /payments HTTP/1.1
Idempotency-Key: "payment-K"
Content-Type: application/json

{"order_id":"501","amount":100}
~~~

If the client lacks keys or status-lookup logic, the backend still faces duplicate-execution risk. Never assume "Nginx doesn't retry, so nobody retries."

### 10.2. Automatic Retries in HTTP Client Libraries

Some HTTP clients retry only methods deemed idempotent and certain network errors by default, though behavior varies by library, version, and options. When writing clients:

- Read the retry policy of every SDK, reverse proxy, and CDN in use.
- Never auto-retry auth or validation errors such as 401/403/400.
- On 429/503, honor `Retry-After` and retry budgets.
- On timeouts after sending a body, treat the outcome as **unknown** until confirmed by the server.
- Keep the idempotency key and payload consistent for one write intent.
- When a client cancels a request, the backend may still continue partway; provide a status verification API.

### 10.3. Retrying at One Layer Does Not Guarantee Exactly-Once Processing

In distributed systems, layers drop packets, lose responses, or crash post-commit. Turning **at-least-once attempts** into **one unique business effect** requires deduplication, data constraints, and verification flows.

Do not promise "exactly-once network delivery" merely from `Idempotency-Key` or `proxy_next_upstream off`. The practical target is **effectively-once business outcome** within the API's documented scope and retention window.

## 11. Logging and Observing Individual Upstream Attempts

### 11.1. Suggested Lab Log Format

Place in `http`:

~~~nginx
log_format retry_audit
    'rid=$request_id method=$request_method host=$host uri="$request_uri" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_ct="$upstream_connect_time" '
    'upstream_rt="$upstream_response_time" '
    'rt=$request_time';
~~~

In `server`/`location`:

~~~nginx
access_log /var/log/nginx/retry-audit.log retry_audit;
~~~

These two snippets go in their **respective contexts**—do not nest another `http` block. Never log raw request bodies, tokens, or sensitive payment info in access logs.

### 11.2. One Request Can Produce Multiple Upstream Entries in Logs

Suppose Nginx tries server A then B:

~~~text
rid=R1 method=GET status=200
upstream="10.0.0.11:9000, 10.0.0.12:9000"
upstream_status="502, 200"
upstream_rt="0.004, 0.021"
~~~

Values are illustrative. Nginx represents multiple attempts/upstreams as comma-separated lists or other delimiters across internal redirects/upstream groups.

**A final `status=200` does not mean no attempt failed.** When investigating retries, read `$upstream_addr` and `$upstream_status` together; correlate backend logs by request ID/context to see which backend received and processed the request.

### 11.3. Which Variables Aid Diagnostics?

| Variable | Meaning | Notes |
|---|---|---|
| `$request_id` | ID of the HTTP request at current Nginx | Each client retry typically creates a new request and new ID |
| `$request_method` | GET/POST/PUT/DELETE... | Does not prove the application is idempotent |
| `$upstream_addr` | Backends tried | Can hold multiple values |
| `$upstream_status` | Status of each upstream if any | Not every failure yields a valid HTTP response |
| `$upstream_connect_time` | Connect time per upstream | Not equal to business execution time |
| `$upstream_response_time` | Response time per upstream | Can reflect timeouts/retries |
| `$request_time` | Total request duration in Nginx | Can include client wait time |
| `$status` | Final status logged by Nginx | Client cancel may show 499 |

For sensitive POSTs, add business event logs: key checked, conflict status, order ID, commit timestamp, and provider response. Never rely solely on access logs to conclude no side effect occurred.

## 12. Testing with curl and Staging Environments

### 12.1. Verify the Right Nginx Is Configured

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` validates syntax and file/reference preconditions; `nginx -T` prints loaded configuration, helping review `proxy_next_upstream` and `include`s. Neither command tests live failover or proves backend deduplication logic.

After reviewing, apply via your environment's mechanism, e.g., systemd:

~~~bash
sudo systemctl reload nginx
~~~

In containers/Kubernetes, test configuration inside the exact image and confirm config rollout across replicas; never assume production runs a new config merely because `nginx -T` passed on a lab machine.

### 12.2. Test GET When One Upstream Fails

Suppose **simulated backend** A returns 502 for `GET /catalog/items` and backend B returns 200; Nginx is set to retry `http_502`, max two attempts.

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/catalog/items
~~~

The result can be 200 if Nginx tries B after A. Because upstreams are picked by load-balancing algorithm and server state, **there is no guarantee every call hits A first**. Inspect `$upstream_addr`/`$upstream_status` to confirm a retry occurred rather than looking only at `200`.

### 12.3. Test the Same Idempotency-Key Across Two POSTs

This is a **staging backend test** once the API supports idempotency; never use live payment gateways or real money transactions:

~~~bash
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "test-order-001"' \
  -d '{"sku":"BK-42","quantity":1}' \
  http://127.0.0.1:8080/orders
~~~

Resend **the exact same request and key**:

~~~bash
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "test-order-001"' \
  -d '{"sku":"BK-42","quantity":1}' \
  http://127.0.0.1:8080/orders
~~~

Check the database/backend state, not just HTTP status: there must be **only one business order** for that key within contract scope.

Next, keep the key but change the payload:

~~~bash
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: "test-order-001"' \
  -d '{"sku":"BK-42","quantity":2}' \
  http://127.0.0.1:8080/orders
~~~

The API must respond per its conflict policy, never creating a second order using a key already bound to another payload.

### 12.4. Test Two Concurrent Requests

Two POSTs with the same key arriving nearly simultaneously are a critical test: if the app checks `key exists` without a unique constraint/transaction, both can enter order creation together.

On staging, use a concurrency test tool or two simultaneous clients sending the same key. Observe `IN_PROGRESS` handling, unique constraints, committed transaction count, and the response returned to the trailing request. Never send such tests against live transactional systems unless explicitly authorized with mock data.

### 12.5. Test Post-Commit Lost-Response Scenario

The most valuable scenario proving deduplication:

1. Backend receives POST and **commits** the order.
2. Backend or connection fails **before the client receives the response**.
3. Client assumes failure and resends with the same key.
4. Backend detects the existing key and returns the recorded status/result instead of creating a second order.

Simulating this requires a controlled test harness/backend fixture, not `curl` alone. Afterward, audit the database, event logs, provider calls, and client responses.

## 13. Risks with Large Uploads or Streamed Request Bodies

A POST upload may transmit hundreds of MiB or several GiB:

~~~nginx
location /upload/ {
    proxy_pass http://upload_backend;
    proxy_request_buffering off;
    proxy_next_upstream error timeout;
}
~~~

With `proxy_request_buffering off`, Nginx streams body bytes gradually as the client uploads. If backend A already received part of the bytes, Nginx has no guarantee it can re-send the whole body to B. Even if the client retries the whole request, backend A may already have written a partial temp file.

Upload design requires:

- Upload session ID and session ownership.
- Multipart/resumable uploads with per-part checksums.
- An idempotent commit/finalize step.
- Cleanup of incomplete uploads; TTLs and temp storage quotas.
- Status querying so the client knows how many bytes were received or whether commit occurred.

**Do not confuse request retry with upload resume:** retrying a monolithic request replays the entire operation; resuming sends only missing parts per an agreed protocol.

## 14. Interaction with Cache, Rate Limits, TLS, WebSocket, and gRPC

### 14.1. Caching Does Not Prove Idempotency

GET is usually cacheable, yet a GET backend performing business writes remains dangerous even when cached. Caching hides how often the backend is invoked, making surface tests miss side effects.

Do not blindly include `Idempotency-Key` in public cache keys; per-operation keys kill cache hit rates or risk leaking data if caches fail to isolate users/authorization. POST deduplication belongs in the application/data store, not standard proxy response caching.

### 14.2. Rate Limits and Retry-After

When backends return `429` or `503`, immediate retries from thousands of clients worsen congestion. Honor `Retry-After`, cap attempts, and add jitter. `limit_req` in Nginx can shed per-key load, yet can also push retrying attempts from a client over the limit sooner.

### 14.3. TLS and Connection Errors

A failed TLS handshake to upstream can prevent the HTTP request from reaching the backend. However, a TLS read failure or connection reset **after sending the request** can occur after the backend already processed it.

Do not lump every "TLS error" into a safe-to-retry bucket. Separate pre-request connect/handshake failures from post-body failures, and check SNI, certificates, `proxy_ssl_verify`, timeouts, and backend state.

### 14.4. WebSocket

WebSocket begins with an HTTP handshake and becomes a bidirectional channel. "Retrying" a WebSocket connection **does not automatically replay sent messages safely**. If a client reconnects and re-sends an order-creation message, the app still needs message/operation IDs, deduplication, and an ack protocol.

### 14.5. gRPC

gRPC has its own status codes, deadlines, and retry mechanisms; Nginx uses `grpc_pass` with dedicated directives rather than applying HTTP proxy `proxy_next_upstream` as a universal recipe. Review **gRPC retry policies, method idempotency, and streaming semantics** for the service; a state-mutating gRPC method can still execute twice if replayed at another layer.

## 15. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using GET to delete data | Crawlers/prefetch/retries can trigger action | Use proper methods, auth, and CSRF protection |
| Assuming POST is never re-sent | Clients/SDKs/CDNs can still retry | Use idempotency keys + server-side dedup |
| Enabling `non_idempotent` on all routes | May replay side-effecting POST/PATCH | Enable only when API truly deduplicates |
| Assuming 504 means backend never committed | Retrying can charge twice | Query status or retry with same key |
| Generating a fresh key per attempt | Backend treats each as a new operation | Keep key constant per business intent |
| Caching responses without transactions/unique constraints | Two concurrent POSTs create two records | Atomic locking and durable state persistence |
| Using `$request_id` as idempotency key | Every HTTP retry gets a different request ID | Separate request ID from operation key |
| Unlimited multi-tier retries | Amplifies load during backend overload | Retry budgets, backoff/jitter, single coordinator |
| No overall deadline | Retries continue after client gave up | Cap attempt count and retry window |
| Retrying streamed POST uploads | Corrupt or duplicate files | Sessions, checksums, resumable uploads |
| Treating identical responses as idempotency's definition | Misses business side effects | Verify real state and side effects |
| Reading only final `$status` | Hides failed upstream attempts | Log `$upstream_addr`/`$upstream_status` |
| Testing only on one healthy backend | Misses failover/duplicate bugs | Use staging injecting pre/post-commit failures |
| Idempotency TTL too short | Late retries create duplicate actions | Set retention window and status lookup endpoint |

## 16. Practice Exercises and Suggested Answers

### Exercise 1 — GET Creating Tasks?

Endpoint `GET /send-invoice?id=42` both returns info and sends an invoice email on every call. HTTP clients auto-retry GET after timeouts.

**Question:** Is this semantically safe/idempotent GET?

**Hint:** No, if every GET actively sends another email. Move email creation/sending to a dedicated authenticated operation with an idempotency key; GET should only read state.

### Exercise 2 — DELETE Returns 204 Then 404

The first `DELETE /files/7` returns 204; the second returns 404 because the file is gone.

**Question:** Do differing responses prove DELETE is non-idempotent?

**Hint:** No. The target state "file 7 does not exist" remains identical. Still check whether secondary side effects repeat.

### Exercise 3 — PUT and Secondary Side Effects

`PUT /users/7/preferences` sets `theme=dark` yet increments a "change fee" on billing every time it is called.

**Question:** Is the system business-idempotent?

**Hint:** No, because billing increments on each request. Redesign business logic/dedup; relying on PUT's standard name is insufficient.

### Exercise 4 — Nginx Tries Two Upstreams

A GET to `/catalog/items` logs:

~~~text
upstream_addr="10.0.0.11:9000, 10.0.0.12:9000"
upstream_status="502, 200"
status=200
~~~

**Question:** Did a retry happen, and what did the client see?

**Hint:** Two upstream attempts occurred in the example. First 502, then 200, and Nginx finally returned 200. Check multi-attempt logs, not only final status.

### Exercise 5 — Timeout After Commit

An order-creating POST committed on the backend, yet the response was lost. The client timed out.

**Question:** Should it send a POST with a brand-new key?

**Hint:** No, if it represents the same order intent. Query operation status or retry with the **same** idempotency key and payload per contract to avoid a second order.

### Exercise 6 — Two Concurrent POSTs with the Same Key

Two requests with the same tenant, key, and payload arrive nearly simultaneously. The backend merely runs `SELECT key` then `INSERT order`.

**Question:** Where is the risk?

**Hint:** Race condition between key check and order insertion. Use unique constraints/transactions/locking and atomic state updates.

### Exercise 7 — non_idempotent

An operator adds:

~~~nginx
proxy_next_upstream error timeout http_502 non_idempotent;
~~~

to a reverse proxy in front of a payment endpoint lacking idempotency keys.

**Question:** Is this sound?

**Hint:** Risk of replaying requests after the backend received them, creating duplicate transactions. Never enable without deduplication and an explicit retry contract.

### Exercise 8 — Retry Amplification

Three tiers each allow up to three attempts for the same operation on timeout.

**Question:** Why can this prolong an outage?

**Hint:** Nested retries multiply backend requests—up to 27 deep attempts in the theoretical model. Enforce retry budgets, deadlines, backoff/jitter, and coordinate which tier retries.

### Exercise 9 — Streaming POST Upload

Nginx has sent 80% of a file body to backend A when A dies; backend B is healthy.

**Question:** Can the identical request simply be retried on B?

**Hint:** Never assume so. Backend A may have written partial data, and the body cannot be arbitrarily replayed. Use resumable uploads, checksums, sessions, cleanup, and status-check endpoints.

### Exercise 10 — Pre-Deployment Test Checklist

A `POST /payments` API sits behind a CDN, Nginx, and two backends, calling an external payment provider.

**Task:** List at least eight test scenarios.

**Hint:** New request; retry with same key/payload; same key with different payload; two concurrent requests; pre-connect timeout; post-DB-commit timeout; provider commit followed by app crash; CDN/client retry; expired key; backend A dying mid-request; DB disconnect; logger recording operation ID without leaking secrets; proper backoff and quotas. Reconcile **actual provider transaction counts**, not just HTTP statuses.

## 17. Summary

1. **Safe** means the client requests no state change; **idempotent** means repeating the operation does not multiply intended effects; **cacheable** is a separate property.
2. GET/HEAD/OPTIONS/TRACE have safe and idempotent semantics; PUT/DELETE are idempotent but not safe; POST/PATCH carry no method-level idempotency guarantee.
3. **Idempotency does not require identical responses.** DELETE may return 204 then 404 while final state matches.
4. **502/504/timeout does not prove the backend failed to commit.** Blindly retrying POST can create two orders or two charges.
5. **`proxy_next_upstream`** sets conditions to try another backend; bounded by request/body transmission progress, response state, method, tries, and timeouts. `non_idempotent` is risky unless backends deduplicate.
6. **`Idempotency-Key`** must be created per business intent and kept constant across attempts, backed by durable dedup, atomicity, request fingerprinting, and appropriate TTL.
7. **`X-Request-ID`, trace IDs, and Idempotency-Key differ.** Request IDs link logs; idempotency keys prevent duplicate side effects.
8. **Retries need budgets and backoff**; simultaneous multi-tier retries can overload backends further.
9. **Verify in staging:** pre/post-commit failures, concurrency, HTTP retries, streaming uploads, multi-attempt upstream logs, and final business state.

Good retry policies do not aim to send as many requests as possible, but to **improve availability within safe business boundaries**. Nginx can try another backend, yet only the application and its dependencies—with explicit state persistence and idempotency—guarantee that network glitches or retries never turn one user action into multiple unintended effects.
