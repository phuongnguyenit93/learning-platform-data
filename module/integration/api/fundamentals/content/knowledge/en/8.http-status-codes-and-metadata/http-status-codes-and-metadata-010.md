# Distinguishing 500, 502, and 504 by Failure Origin and Timeout Boundary

> **Chapter:** HTTP Status Codes and Response Metadata  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning objectives

An application calls a shipment-creation API and receives `500 Internal Server Error`. Another time, the exact same endpoint returns `502 Bad Gateway` or `504 Gateway Timeout`. All three belong to the **5xx** class and indicate the provider side failed to complete the exchange as desired, yet they **do not describe the same root cause**. The differences lie in **the role of the component emitting the response**, **the failure point along the call chain**, and specifically **whether a gateway received a timely and valid upstream response**.

In integration architectures, requests typically traverse clients, reverse proxies, API gateways, load balancers, business services, databases, and downstream dependencies. Without a clear model of these boundaries, teams debug the wrong layer, configure ineffective timeouts, or retry resource-creation commands in ways that cause duplicates.

This lesson belongs to `INTEGRATION_API_FUNDAMENTALS`, focusing on designing APIs as **communication contracts between systems**. Consequently, you must understand not only status codes, but also request–response flows, metadata, errors, security, reliability, performance, and compatibility.

After this lesson, you will be able to:

1. Explain the standard semantics of `500`, `502`, and `504`, avoiding conflating the three codes.
2. Distinguish an **internal server processing error** from a **gateway/proxy encountering upstream communication trouble**.
3. Separate **client timeouts**, **gateway timeouts**, and **service/downstream timeouts**.
4. Inspect evidence such as request IDs, traces, per-hop response codes, durations, and logs to isolate failures.
5. Design error responses, retry classification, and safe idempotency when business outcomes remain uncertain.
6. Write tests accurately reproducing all three failure modes without coupling to one specific gateway vendor.

## 1. Three error codes in one table

| HTTP status | Name | Core semantics | Typical emitting component |
| --- | --- | --- | --- |
| **500** | **Internal Server Error** | The server encountered an unexpected condition that prevented it from fulfilling the request. | Application service **or any server** processing the request, including a proxy/gateway experiencing an internal fault itself. |
| **502** | **Bad Gateway** | A server acting as a gateway/proxy received an **invalid response** from an upstream server while attempting to fulfill the request. | Gateway, reverse proxy, or intermediary proxy. |
| **504** | **Gateway Timeout** | A server acting as a gateway/proxy **did not receive a timely response** from an upstream server needed to complete the request. | Gateway, reverse proxy, or intermediary proxy. |

Key takeaways:

- **500** refers to an error **inside the handling server itself**, which need not be the final backend service.
- **502** highlights an **invalid upstream response** observed by a component acting as a gateway/proxy.
- **504** highlights **exceeding an upstream wait deadline** enforced by a gateway/proxy.

This distinction follows **protocol semantics**. In practice, specific proxies may map low-level events like connection refused, resets, or TLS handshake failures to `502` per product policy. Never conclude the exact low-level failure solely from the status code.

### 1.1. 500 does not mean “definitely a business-code bug”

A service can return 500 on an unhandled exception. Yet a gateway can also return 500 due to an internal gateway module failure or misconfiguration. Therefore, **500 alone cannot assign incident ownership** without knowing which component generated the response.

### 1.2. 502 does not mean “upstream definitely returned HTTP 502”

A gateway can **generate 502 itself** when upstream emits malformed HTTP, drops the connection abnormally, or fails to establish communication per implementation rules. In such cases upstream **never even sent an HTTP response**. Check gateway logs: did it receive any upstream response, hit a connection error, or hit a parse error?

### 1.3. 504 does not mean “the server definitely has not processed it”

A gateway returns 504 because it did not receive an upstream response **within the gateway's timeout**. Upstream might not have received the request yet, might be computing, waiting on a DB, already finished writing data while responding slowly, or already sent a response delayed on some hop. **You cannot infer business state from 504**.

## 2. Placing the three codes on a request–response path diagram

A hypothetical shipment-creation architecture:

```mermaid
flowchart LR
    C[Sales Client] -->|HTTPS request| G[API Gateway]
    G -->|HTTP request| S[Shipping Service]
    S -->|Query / commit| D[(Database)]
    S -->|HTTP request| P[Carrier Provider API]
    D --> S
    P --> S
    S -->|HTTP response| G
    G -->|HTTP response| C
```

Components can fail in multiple ways:

- **Client → Gateway:** DNS failure, TLS handshake failure, connection reset. The client may receive **no HTTP status at all**.
- **Gateway internal processing:** the gateway itself hits an unexpected fault. It may emit **500**.
- **Gateway → Shipping Service:** upstream returns malformed response data, resets, or refuses connection. Gateway may emit **502**.
- **Gateway → Shipping Service:** waiting on upstream exceeds timeout without a valid response. Gateway may emit **504**.
- **Shipping Service business logic:** unhandled exception. Service may emit **500**, which the gateway passes through or wraps per configuration.
- **Shipping Service → Carrier Provider API:** the shipping service itself acts as a **client** to another upstream; carrier errors may be caught and mapped by shipping service to public API statuses.

**The “upstream” role is relative per hop.** To the gateway, shipping service is upstream; when shipping service calls a third-party carrier, the provider is the downstream/upstream target of that outbound HTTP call. There is no single “upstream” across an entire architecture.

### 2.1. Two nested gateways: where did 502/504 originate?

```text
Client → CDN/Edge Proxy → API Gateway → Application → Database
```

If the API gateway loses the application response and returns 504, the edge proxy may **forward 504** to the client. Yet if the edge proxy fails to get a valid response from the API gateway, the edge itself can originate 502 or 504. A client observing a status at the outer edge **cannot tell for sure which layer emitted it**.

You need per-hop telemetry: the HTTP code sent to the client, upstream code if any, duration, error reason, and request/trace IDs propagated through trusted components.

## 3. HTTP 500: internal error of the handling server

### 3.1. Typical scenario

The service receives `POST /v1/shipments`, authenticates and parses JSON, yet an internal component throws an unexpected exception while constructing the response. The server returns:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-c9b1

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "requestId": "req-c9b1"
}
```

This is an **illustrative schema** using Problem Details; `code` and `requestId` are API-defined extension fields. Never emit stack traces, SQL, internal hostnames, or tokens in error bodies.

### 3.2. Common causes

- Unhandled exceptions in application code.
- Misconfiguration or internal dependency issues causing unexpected states.
- Failure processing a data structure the server committed to support.
- DB connection errors treated by the service as internal failures unable to satisfy the request.
- Serialization errors while building the response after business logic already ran.

**500 states only the HTTP outcome**, not the specific cause. A mature service may translate transient DB outages into `503 Service Unavailable` or another managed error when semantically appropriate; not every exception must yield 500.

### 3.3. 500 can happen after writing data

Example:

```text
T0  Service receives shipment-creation POST.
T1  Service writes shipment data and commits DB successfully.
T2  Service crashes while building an optional field in the response.
T3  Service returns 500 Internal Server Error.
```

The client sees 500 **yet the shipment may already exist**. If the client immediately sends a fresh POST with a new intent ID, duplicates can result. Look up by a stable business identifier or retry with the same idempotency key when supported by the provider.

**Conclusion:** 500 neither proves rollback nor proves success. Check evidence of the transaction and business state.

## 4. HTTP 502: gateway did not receive a valid upstream response

A reverse proxy receives a valid request from the client, forwards it to an upstream, and fails to obtain a valid response meeting expectations.

### 4.1. Response example

```http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-c9b2

{
  "type": "https://api.example.test/problems/upstream-response-error",
  "title": "Upstream response error",
  "status": 502,
  "code": "UPSTREAM_BAD_RESPONSE",
  "requestId": "req-c9b2"
}
```

This is an **illustrative gateway-generated response**, not a raw error string necessarily sent by upstream. The gateway should log detailed technical diagnostics in a secured store; the client receives a generic actionable message.

### 4.2. Deployment situations causing 502

| Situation on Gateway → Upstream hop | Likely gateway response | What to verify |
| --- | --- | --- |
| Upstream sends invalid status line/headers for the protocol used by gateway. | `502` fits Bad Gateway semantics. | How far did gateway parse; protocol mismatch; offending header? |
| Upstream closes or resets connection before delivering a valid response. | Many proxies map this to `502`. | Upstream crash, premature close, restart, network drop, or proxy policy? |
| Gateway cannot open connection to upstream due to connection refused. | Many products return `502`; mapping depends on config. | Is service listening on port; is target healthy? |
| TLS handshake between gateway and upstream fails. | May map to `502` or proxy-specific error. | Trust store, SNI, certificates, TLS configuration. |
| Upstream response violates gateway protocol/size limits. | May yield `502` or gateway-chosen status. | Header size, protocol, configured limits. |
| Upstream **actually returned a valid HTTP 500**. | Gateway usually forwards `500`, not necessarily rewriting to `502`. | Is any status rewrite/intercept policy configured? |

Never conclude “502 = the API returned HTTP 502” without confirming whether the gateway generated it. If the service returned a valid 500, having the gateway rewrite it to 502 is not an HTTP rule and must be checked against proxy config.

### 4.3. Distinguishing 502 from authentication errors

If the client lacks a token and **the gateway can read/validate the request normally**, the proper status is usually `401` or `403` per policy, **not 502**. If the gateway cannot talk to an external auth service due to a connection failure, that can cause a server/gateway error depending on architecture. Confirming root cause requires per-dependency logs rather than reading only the final status.

## 5. HTTP 504: gateway waited on upstream past its timeout

### 5.1. Semantics of gateway-hop timeouts

Suppose the API gateway sets an upstream response timeout of **3 seconds** for the shipping service. The shipping service is waiting **7 seconds** on a DB or external provider. When the gateway receives no timely response per config, it can return:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-c9b3

{
  "type": "https://api.example.test/problems/upstream-timeout",
  "title": "Upstream did not respond in time",
  "status": 504,
  "code": "UPSTREAM_TIMEOUT",
  "requestId": "req-c9b3"
}
```

Thresholds of 3 and 7 seconds are **illustrative only**, not recommended targets. A gateway can have several timeouts (connect, read/response header, idle, overall exchange), and products define them differently. Identify **which timeout expired**, not just 504.

### 5.2. Upstream can keep running after 504

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant S as Shipping Service
    participant D as Database
    C->>G: POST /v1/shipments
    G->>S: Forward request
    S->>D: Process shipment creation
    Note over G,S: Gateway waits at most 3 seconds
    G-->>C: 504 Gateway Timeout
    Note over S,D: Service may continue processing
    D-->>S: Commit succeeds at second 5
    S--xG: Response arrives too late / connection closed
```

If a client receives 504, **never infer that the DB did not commit or that the job stopped**. Even when the gateway closes the connection, whether service work stops depends on cancellation propagation, transactions, runtime, and work already completed.

### 5.3. 504 does not mean every kind of timeout

Distinguish these cases:

- **Client total timeout**: client stops waiting before an HTTP response arrives; usually a **transport/client exception**, **no HTTP 504 status**.
- **Gateway upstream timeout**: gateway waits on upstream beyond deadline and **may emit HTTP 504**.
- **Service DB timeout**: service catches DB timeout and returns 500, 503, a custom business error, or a designed response. **Does not automatically become 504** unless the service acts as a semantic gateway and chooses that mapping.
- **Timeout reading request from client**: a server not receiving the full request in time may return `408 Request Timeout` per HTTP semantics; different from a gateway waiting on upstream.
- **Connection closed with no response**: client sees only a connection/EOF error, with no HTTP status at all.

## 6. Comparing causes by observable symptoms

| Symptom | 500 | 502 | 504 |
| --- | --- | --- | --- |
| Typical response emitter | Service or handling server hit internal error. | Gateway/proxy saw invalid upstream response. | Gateway/proxy timed out waiting on upstream. |
| Did upstream definitely send a valid HTTP response? | Not applicable; 500 comes from the server handling the request. | **No**: upstream may not have sent any valid response. | **No**: gateway lacked a timely response. |
| Can occur before business service runs? | Yes, if fault is inside gateway. | Yes, e.g. cannot connect to upstream. | Yes, e.g. stalled waiting to connect/respond in infra. |
| Can occur after DB commit? | Yes. | Yes. | Yes. |
| Proves request rolled back? | **No.** | **No.** | **No.** |
| Automatically proves retry is needed? | **No.** | **No.** | **No.** |
| Technical clues to check | Exception/transaction status on the server emitting 500. | Upstream parse/connection/TLS/reset/protocol errors in proxy. | Which timeout, gateway wait time, and upstream state. |
| Remediation direction | Fix internal bug or dependency causing 500; improve error handling. | Fix connectivity/protocol/health of upstream. | Reduce latency, inspect dependencies, tune timeout budgets/async design. |

### 6.1. Two questions more important than “which code?”

1. **Who generated the final response?** Application, gateway, CDN, reverse proxy, or an intermediate service?
2. **What failed at that layer?** Internal exception, malformed upstream data, dropped connection, or wait timeout?

A response saying only `HTTP/1.1 504 Gateway Timeout` cannot answer these two questions alone; combine logs, traces, metrics, and infrastructure state.

## 7. Timeout boundaries from client to database

One request can cross multiple independent timers:

```mermaid
flowchart TD
    C[Client: total deadline 8s] --> G[Gateway: upstream response timeout 3s]
    G --> S[Service: processing deadline 5s]
    S --> DB[DB query timeout 2s]
    S --> P[Provider HTTP timeout 4s]
    G --> R[HTTP 504 if gateway threshold exceeded per config]
```

Numbers above are **illustrative**. Notice: the gateway waits only 3 seconds, whereas the service might wait 4 seconds on a provider or hold a 5-second total deadline. Thus, the gateway can expire before the service has a chance to return.

### 7.1. End-to-end time budgets

Total client-observed time can be modeled conceptually across hops:

\[
T_{\text{client-observed}}
\approx T_{\text{connect}}+
T_{\text{gateway}}+
T_{\text{queue}}+
T_{\text{service}}+
T_{\text{return}}
\]

This is a mental model, **not a literal sum of every metric recorded across layers**, because intervals overlap or run in parallel. With connection pooling, connect time does not appear on every request.

When designing:

- Pick an **end-to-end deadline** matching user/consumer expectations.
- Allocate budgets across hops with headroom for network, gateway, and serialization/deserialization.
- Avoid setting gateway timeouts **tighter than** the synchronous processing time promised by the API.
- Avoid making “raise every timeout” the sole fix; analyze bottlenecks, resource limits, hop counts, and moving to asynchronous `202 Accepted`.
- Control multi-layer retries so slow upstreams do not suffer multiplied traffic.

### 7.2. Same slow task, different observed codes

| Execution path | What client likely observes | Why |
| --- | --- | --- |
| Client expires at 2s; gateway waits 5s; service takes 4s. | Client-side timeout error, **not necessarily an HTTP response**. | Client stopped waiting before gateway responded. |
| Client waits 8s; gateway waits 3s; service takes 5s. | Gateway may return **504**. | Gateway timed out waiting on upstream. |
| Gateway waits 8s; service has 2s query timeout and throws unhandled exception. | May see **500**. | Internal error when service fails to handle query timeout. |
| Gateway cannot connect to service due to refused connection. | Many gateways return **502**. | Upstream communication fault; depends on proxy mapping. |
| Service returns valid HTTP 503 after detecting overload. | Gateway usually forwards **503**. | Upstream produced a valid HTTP response, not a gateway timeout. |

Outcomes depend on **deadlines and timing order**. Never label 500/502/504 based on a vague statement like “slow request”.

## 8. Distinguishing 500, 502, and 504 from neighboring codes

| Code / outcome | Name or characteristic | Core distinction |
| --- | --- | --- |
| **500** | Internal Server Error | Server hit an unexpected internal fault. |
| **502** | Bad Gateway | Gateway/proxy received an invalid upstream response. |
| **503** | Service Unavailable | Service temporarily unable to process, e.g. overload or maintenance; may include `Retry-After`. |
| **504** | Gateway Timeout | Gateway/proxy did not receive a timely response from upstream. |
| **408** | Request Timeout | Server did not receive complete request from client within wait time per HTTP. |
| **429** | Too Many Requests | Client exceeded rate policy; may include `Retry-After`. |
| **Other 4xx** | Request errors like 400, 401, 403, 409, 422. | Typically fix request, permissions, or state; never blindly retry identically. |
| **No HTTP response** | DNS/TLS/connect/EOF/client timeout. | **Cannot assign an HTTP status** when no valid response arrived. |
| **499** or **524** | Vendor-specific codes, **not universal standard HTTP statuses**. | Consult vendor docs and logs; never assume universal gateway support. |

For instance, `499` often appears in certain proxy logs to denote the client closing the connection. It is not a standard response status seen by every client. For vendor codes, always clarify source and policy.

### 8.1. Should you return 503 instead of 500?

When a service knowingly detects it is **temporarily unable** to serve due to maintenance or overload, `503 Service Unavailable` communicates better than a generic `500`. `Retry-After` can guide client wait times when permitted by contract. Yet **not every 500 should become 503**; 500 remains valid for unexpected internal conditions.

### 8.2. Why doesn't an upstream HTTP 500 automatically become 502?

A gateway can receive a **protocol-valid HTTP response** with status 500 from the app. That is not an “invalid upstream response” in the 502 sense. Gateways normally pass 500 through. Only if an explicit policy rewrites/intercepts statuses will the client see something else; verify via logs during investigations.

## 9. Using metadata to identify where the response originated

A public API should help consumers and operators **correlate errors to exchanges** without exposing internal topology.

### 9.1. Helpful diagnostic fields

| Field | What it helps with | Limitations |
| --- | --- | --- |
| **Request ID** | Locate request logs in gateway/service. | Requires consistent generation, propagation, and logging; does not prove whether side effects occurred. |
| **Trace context** (e.g. `traceparent`) | Link spans across gateway and services. | Requires proper trust, sampling, and propagation; traces may be missing. |
| **Timestamp** | Align start/end moments. | Clocks across hosts can skew; record timezone and precision. |
| **Gateway downstream status** | Status returned to client. | Does not directly reveal upstream status/exceptions. |
| **Upstream status** | HTTP status proxy received from upstream, if any. | Empty if no response arrived; depends on proxy logging. |
| **Upstream connect/response time** | Separate connect failures from slow responses. | Must understand exact proxy metric definitions. |
| **Route/service target** | Identify processing hop and owner. | Never expose private hostnames or sensitive details to clients. |
| **Business request ID / idempotency key** | Reconcile business operation across attempts. | Distinct from request ID and trace ID; avoid logging raw keys if sensitive. |

`Server` or `Via` headers sometimes hint at intermediaries, yet **are unreliable as sole proof**: infrastructure may strip, alter, add, or hide them. Client-supplied trace IDs must also be validated/sanitized under trust policies before logging.

### 9.2. Example of a correlatable error response

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-8245-03

{
  "type": "https://api.example.test/problems/gateway-timeout",
  "title": "The service did not respond in time",
  "status": 504,
  "code": "UPSTREAM_TIMEOUT",
  "requestId": "req-8245-03"
}
```

Fields such as `code` and `requestId` are **application conventions**, not all mandated by HTTP or Problem Details. For clients, the body should classify transient failures and provide a support reference. For operators, that ID links directly to internal traces/logs.

**Never include** stack traces, SQL queries, credentials, internal hostnames, or sensitive raw upstream responses in the body.

### 9.3. HTTP status and business status are two layers

`HTTP/1.1 202 Accepted` can accompany `processingStatus: "PENDING"`; `HTTP/1.1 200 OK` can return `processingStatus: "FAILED"` when a client **queries status** of an earlier failed task. Do not confuse the query's `200` with success of the underlying task. Likewise, `504` on the initial request does not tell you whether the task finished afterward.

## 10. Three hypothetical traces and how to reason from them

### 10.1. Trace A: application-originated 500

```text
client     request_id=req-A, POST /v1/shipments
gateway    request_id=req-A, upstream_status=500, response_status=500
service    request_id=req-A, unhandled_exception=ResponseSerializationError
database   request_id=req-A, transaction=COMMITTED
```

**Interpretation:** gateway received a valid HTTP 500 from upstream and forwarded it. Service threw while serializing after committing. Fix the application bug and inspect the created shipment by ID/intent key; **never retry with a fresh intent**.

### 10.2. Trace B: gateway 502 from no valid upstream response

```text
client     request_id=req-B, POST /v1/shipments
gateway    request_id=req-B, upstream_status=none, response_status=502
gateway    upstream_error=connection_refused
service    no matching request log observed
```

**Interpretation:** in a deployment with this mapping convention, the gateway failed to connect upstream and generated 502. Most likely the service never received the request on that hop, yet **never assume all other attempts went unprocessed**. Check service discovery, host/port, health, deployments, restarts, and connection pools.

`upstream_status=none` and `upstream_error` are **illustrative log field names**, not universal across all proxies.

### 10.3. Trace C: 504 while service kept running

```text
client     request_id=req-C, POST /v1/shipments, received_status=504
gateway    request_id=req-C, response_status=504, upstream_wait=3.0s
service    request_id=req-C, processing_started=10:00:00
database   request_id=req-C, commit_success=10:00:05
service    request_id=req-C, finished=10:00:05.3
```

**Interpretation:** gateway timed out before the service finished. If the provider supports idempotency and intent lookup, the client must check the outcome before deciding to resend. Never use a 504 response to conclude no side effects happened.

### 10.4. Missing traces do not prove non-execution

Logs/traces can be sampled, dropped, delayed, or stored elsewhere. “Not seeing the request ID in logs” does not prove the service never received it. Technical conclusions require combining infrastructure telemetry, business persistence, audits, and log coverage.

## 11. Basing retries on the operation, not just 5xx

A major bug is writing: “If status >= 500, resend immediately.” For read-only requests, retries carry lower risk. For creating orders, charging payments, reserving stock, or creating shipments, **retrying can duplicate side effects** unless the provider supports recognizing the same intent.

### 11.1. Retry decision matrix

| Request type | On encountering 500/502/504 | Conditions for retrying |
| --- | --- | --- |
| **Lookup GET** | Bounded retries allowed for transient errors. | Apply deadline, backoff, jitter, and avoid overloading. |
| **HEAD** | Same as GET regarding safe semantics. | Bounded, monitor error rates. |
| **PUT / DELETE** | Idempotent per HTTP, yet contract and concurrency states still matter. | Retry only when matching business semantics, conditions/ETag, and time budget. |
| **Create-resource POST** | Never blindly auto-retry. | Require idempotency key, stable business request ID, or lookup/reconciliation path. |
| **Charge-payment POST** | High side-effect risk. | Require provider idempotency/reconciliation, accounting rules, and final state verification. |
| **PATCH** | Not inherently idempotent. | Know whether the change can repeat safely; consider `If-Match` and deduplication. |

`500`, `502`, and `504` are **server/gateway error signals**, not unconditional commands to “retry”. During prolonged outages, retrying only adds load and generates more errors.

### 11.2. Shipment creation example with idempotency key

```http
POST /v1/shipment-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ship-order-8245-attempt-1

{
  "shipmentRequestId": "shipreq-8245-1",
  "orderId": "ord_8245",
  "packageWeightGrams": 850
}
```

If this request encounters 504, the client should:

1. **Never generate a new intent ID/key** merely because the response failed.
2. Record `shipmentRequestId` and an “outcome unknown” state.
3. Call the outcome lookup API by ID if supported by the provider.
4. If allowed by contract, resend the **same intent and same idempotency key** with suitable backoff/limits.
5. Escalate to reconciliation/operations if budgets exhaust with outcome still unknown.

Idempotency keys have **scope, retention duration, and payload comparison rules** set by the provider. Once expired, resending may no longer count as the same request. Simply keeping a key string does not guarantee retries stay safe forever.

### 11.3. Timeouts and cancellations do not equal rollbacks

When a client aborts or a gateway returns 504, the upstream may not automatically halt. Depending on runtime, an in-flight DB or provider call may finish and commit. If business needs true cancellation, provide an explicit cancel API or compensating transaction—never treat “disconnect” as rollback.

## 12. What should error responses and API contracts guarantee?

Beyond HTTP status codes, agree upon:

| Aspect | What to publish |
| --- | --- |
| **Error schema** | `type`, `title`, `status`, stable app error code, correlation ID if present. |
| **Error origin** | May distinguish processing vs. gateway path at a safe level without leaking internal details. |
| **Retry guidance** | Which errors are retryable, delay/backoff, idempotency rules, timeout budgets. |
| **Outcome lookup** | For side-effecting commands, how to verify acceptance/completion after a lost response. |
| **Timeout contract** | Synchronous deadline, async alternatives, where timers start, and exceptions. |
| **Request / trace IDs** | How to obtain and share support correlation details on failure. |
| **Caching** | Prevent caching sensitive errors or inappropriate responses via explicit cache policies. |
| **Versioning** | Maintain compatibility when adding error codes, changing messages, or swapping gateways. |

### 12.1. Should you reveal “which server crashed” to consumers?

Not necessarily. Return enough for the client to react and file support tickets, while **never exposing internal hostnames, private IPs, DB names, stack traces, or secret queries**. Those belong in access-controlled logs/traces, not public contracts.

### 12.2. Do not turn error responses into brittle contracts

If clients match literal `detail: "Database xyz unavailable"` or exception class names in responses, migrating DBs breaks integrations. Provide **stable application error codes**, meaningful error types, and doc links; human-readable descriptions can evolve or localize by design.

## 13. Performance and operations: locating the real bottleneck

Seeing `504` tempts operators to simply raise timeouts. That helps **only when the deadline was genuinely too tight**, never as a blanket fix.

### 13.1. Signals worth measuring

| Metric / log | Purpose |
| --- | --- |
| **500 rate by service/route/version** | Spot application bugs or mishandled dependencies. |
| **502 rate by gateway/target** | Spot upstream connection/protocol/health anomalies. |
| **504 rate and upstream wait duration** | Spot gateway timeouts, slow paths, or congestion. |
| **Connection / reset / TLS errors** | Distinguish connection-layer 502s from malformed upstream responses. |
| **p95/p99 latency per hop** | Reveal whether delay sits in gateway, service, DB, or downstream APIs. |
| **Connections, queue depth, thread saturation** | Catch resource exhaustion or growing backlogs. |
| **Retry counts and amplification** | Detect cascading load amplification from SDK/gateway/service retries. |
| **Idempotency hits / duplicate catches** | Confirm retried identical intents produced no extra side effects. |
| **Business reconciliation mismatches** | Catch requests reporting errors whose DB mutations committed, or vice versa. |

Do not measure only aggregate `5xx`: slice by **status, route, upstream target, and emitting layer** to investigate effectively.

### 13.2. Moving slow operations to an asynchronous model

If shipment creation regularly takes tens of seconds, one option is:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant S as Shipping API
    participant Q as Queue / Worker
    C->>G: POST /v1/shipment-requests
    G->>S: Forward request
    S->>Q: Durably persist request
    S-->>G: 202 Accepted + requestId
    G-->>C: 202 Accepted + statusUrl
    Q->>Q: Create shipment asynchronously
    C->>G: GET /v1/shipment-requests/{id}
    G->>S: Query status
    S-->>G: SUCCEEDED + shipmentId
    G-->>C: 200 OK + final result
```

The initial **202** response must define precisely what acceptance means—**not final business success**. Status APIs, terminal error shapes, idempotency, and reconciliation still must be designed. Switching to async decouples HTTP response time from execution time, yet **does not automatically fix** worker or dependency failures.

### 13.3. Assigning ownership by failure point

- **500 at service:** service owners check exceptions, data, deployments, DB, and dependencies.
- **500 at gateway:** gateway team checks internal gateway bugs/configurations.
- **502 at gateway:** joint gateway–service check of networking, TLS, service discovery, and protocol versions.
- **504 at gateway:** joint review of timeout budgets, upstream processing latency, backlogs, DB/provider waits, and business SLAs.
- **Client timeout with no status:** check client network and deadlines before blaming gateway responses.

These are **triage starting points**, not rigid blame assignments: one application bug can surface as 502 or 504 if it crashes workers or stalls upstream responses.

## 14. Security in 5xx diagnostics

During failures, careless logs and error messages often expose sensitive data. Ensure:

- **HTTPS/mTLS** or proper transport security across hops; never disable certificate validation to “fix” a TLS-caused 502.
- Never log bearer tokens, API keys, cookies, passwords, raw card numbers, or unnecessary PII.
- Role-based access controls on logs/traces, with clear retention and deletion policies.
- Never return stack traces, internal paths, SQL queries, or private network addresses in 500/502/504 bodies.
- Protect client-supplied request/trace IDs against spoofing or abuse; enforce length/format bounds and trust rules.
- Enforce auth/authorization on status-lookup APIs when clients reconcile post-failure outcomes.
- Never treat headers injected by untrusted proxies as proof of caller identity.

**Never “fix” 502 by disabling TLS verification** or **“fix” 504 by removing API limits**. Security shortcuts introduce worse risks than the original incident.

## 15. Step-by-step investigation workflow for a failed request

A practical workflow covers these steps:

### Step 1 — Determine whether the client received an HTTP response

- Were there status line, headers, and body? Record the exact status and request ID.
- Or was it DNS failure, TLS error, connection reset, or socket timeout? With no HTTP response, **never assign 500/502/504**.
- Across multiple proxies, identify which tier emitted the edge-observed code.

### Step 2 — Identify method and potential side effects

- `GET`/`HEAD` are typically read-only.
- `POST`, `PATCH`, `PUT`, `DELETE` can mutate state; check semantics and idempotency.
- Are business IDs, idempotency keys, and final-outcome lookups available?

### Step 3 — Correlate gateway logs and upstream logs

Use request ID/trace ID to inspect:

- Which upstream target did the gateway pick?
- Did it connect to upstream?
- Did it receive valid response headers/status?
- Did timeout hit during connect, header wait, or body streaming?
- Did upstream log the request; what was the service/DB fault?

### Step 4 — Reconcile business outcomes

For side-effecting commands, check whether the **same intent** already created a shipment, stock hold, or charge. Never assume rollback from a 5xx code. In event/webhook architectures, remember outcomes can arrive after the error response.

### Step 5 — Choose bounded remediation

- Service bug: fix code, data, or dependency.
- Gateway connect error: fix upstream health, discovery, TLS/protocol, pooling.
- Timeout error: cut latency, tune queries, shed load, align budgets, or move async.
- Retry with bounded backoff **only when contract-safe**; for uncertain write outcomes, prefer lookup and idempotency.

### Step 6 — Record evidence and preventive tests

Document status, emitting component, timestamp, route, trace, root cause, whether side effects occurred, remediation, and acceptance criteria. A 504 incident is not resolved merely by bumping timeouts without measuring performance or verifying downstream impact.

## 16. Tests reproducing each error code cleanly

The criteria below assume a **test environment** with controllable service/gateway stubs. Never inject faults into production without formal safety controls.

### AC-01 — Internal service fault returns 500

```gherkin
Given the test service has a branch simulating an unexpected internal error
And the gateway can receive a valid HTTP response from the service
When a client calls the failing branch endpoint
Then the client receives HTTP 500 per the test contract
And the system logs requestId to trace the service error
And the response contains no stack trace or sensitive data
```

To distinguish service 500 from gateway 500, verify **both service logs and gateway logs**.

### AC-02 — Invalid upstream response produces 502

```gherkin
Given the gateway is configured to call a test upstream
And the test upstream emits malformed HTTP rejected by the gateway
When a client calls the endpoint through the gateway
Then the gateway returns 502 Bad Gateway per verified configuration
And gateway logs record an invalid upstream response error
And the client receives an error schema exposing no internal details
```

You can also test upstream connection refusal, provided you document **which status the specific gateway maps it to** rather than generalizing across all products.

### AC-03 — Upstream slower than gateway deadline yields 504

```gherkin
Given the gateway has an upstream response timeout of T seconds in the test environment
And the test upstream intentionally delays responses past T per configuration
And the client waits long enough to receive the gateway reply
When a client calls the endpoint through the gateway
Then the gateway returns 504 Gateway Timeout
And metrics/logs confirm upstream wait exceeded T
And business state is not inferred from 504 alone
```

### AC-04 — Client timeout before gateway has no automatic 504

```gherkin
Given the client deadline is shorter than the gateway's expected upstream wait
When the client stops waiting before an HTTP response arrives
Then the client records a library timeout or abort error
And the client does not fabricate HTTP status 504 when none was received
And business outcome is determined via lookup or reconciliation if needed
```

### AC-05 — 504 does not create duplicate shipments

```gherkin
Given the provider supports idempotency for a shipment-creation intent
And the provider recorded the request yet the gateway returned 504 before the client learned the result
When the consumer resends the same intent with the idempotency key per contract
Then the provider does not create a second shipment for the same delivery
And the client can look up the outcome by stable identifier
```

### AC-06 — Valid upstream HTTP 500 is not confused with 502

```gherkin
Given upstream returns a valid HTTP 500 response
And the gateway in test is configured to pass statuses through verbatim
When a client calls the endpoint through the gateway
Then the client receives HTTP 500
And gateway logs record upstream_status equal to 500
And it is not classified as a malformed upstream response
```

### AC-07 — Gateway errors never leak internal configuration

```gherkin
Given the gateway encounters an upstream failure and generates 502 or 504
When the client receives the error response
Then the response contains a correlation ID and error info per contract
And contains no private hostnames, internal IP addresses, SQL, or access tokens
And access-controlled internal logs retain troubleshooting details
```

## 17. Practice exercise: investigating a certificate issuance API incident

**Context:** A learning platform calls a certificate service via a gateway. The system stores certificate requests in a database, enqueues PDF generation, and returns a tracking ID. During a rollout, three incidents occur:

- **Incident A:** API returns `500` almost immediately for certain payloads containing special characters.
- **Incident B:** API returns `502` while a new batch of service replicas starts up.
- **Incident C:** API returns `504` after roughly 3 seconds under high load, yet some certificates still appear later.

### Tasks

1. For each incident, trace client → gateway → service → DB/queue and mark **the layer likely emitting the response**.
2. List at least three technical hypotheses per incident, **never asserting a single cause from status alone**.
3. Propose logs/metrics/traces needed to confirm or rule out each hypothesis.
4. Distinguish client no-HTTP-response cases from gateway HTTP 504 cases.
5. Write a retry policy for `POST /v1/certificate-requests` with `Idempotency-Key`, covering lost responses after DB persistence.
6. Describe splitting long tasks into `202 Accepted` and `GET /v1/certificate-requests/{id}` with `PENDING`, `SUCCEEDED`, and `FAILED` states.
7. Define two separate SLIs/metrics: initial HTTP latency and end-to-end certificate completion time. Threshold figures must be agreed upon by business owners and operations.

### 17.1. Analysis hints

| Incident | Where to start investigating | Conclusion warnings |
| --- | --- | --- |
| **A: early 500** | Validation/encoding, parse or serialization failure, service vs. gateway exception, correlated request logs. | 500 does not prove the client payload was invalid; a valid payload can trigger a server bug. |
| **B: 502 during replica startup** | Readiness/health checks, service discovery, listening ports, connection refused, TLS/protocol mismatch. | Confirm whether the gateway actually generated 502 and whether upstream ever received the request. |
| **C: 504 at 3s** | Gateway upstream timeout, queue/backlog, query latency, slow downstream provider, service continuing post-timeout. | Certificates appearing afterward mean **never retry by creating a fresh intent**. |

A reliable design pairs a stable `issuanceRequestId`, idempotency per **valid fulfillment**, a status-lookup API, and reconciliation. Increasing gateway timeouts may shift symptoms yet fixes neither backlogs nor duplicate-issuance risk without idempotency.

### 17.2. Example responses for reconciliation

If certificate creation is accepted asynchronously:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_5R1T

{
  "issuanceRequestId": "cerq_5R1T",
  "processingStatus": "PENDING"
}
```

When the client checks later:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "issuanceRequestId": "cerq_5R1T",
  "processingStatus": "SUCCEEDED",
  "certificateId": "cert_7X3B"
}
```

Here `200 OK` proves **the status query succeeded**, while `SUCCEEDED` in the body expresses **certificate issuance completed** per contract. Verify data freshness and read permissions rather than inferring business meaning solely from the HTTP code.

## 18. Misconceptions to avoid

| Misconception | Why it is wrong | Clarification |
| --- | --- | --- |
| “500 is definitely a business-code bug.” | Gateways are also servers and can emit 500 themselves. | Identify emitting layer via logs/traces. |
| “502 means upstream sent HTTP 502.” | Gateway can generate 502 with no valid upstream response. | Check upstream status and gateway error. |
| “504 means the API never processed it.” | Upstream may commit after the gateway deadline. | Query business outcome before retrying. |
| “Any client timeout is HTTP 504.” | Client may have received zero status codes. | Separate transport exceptions from HTTP responses. |
| “Raising timeouts cures every 504.” | Can mask congestion and lengthen waits. | Measure dependency latency, backlogs, and time budgets. |
| “Any 5xx makes retrying POST safe.” | Risks duplicating side effects. | Use idempotency, outcome lookup, and bounded backoff. |
| “Gateways always convert upstream 500 to 502.” | No such rule exists; gateways usually forward 500. | Check status rewrite/intercept config. |
| “502 and 504 always belong to the same team.” | Gateway symptoms can stem from service or network issues. | Route by hop and technical evidence. |
| “Having a request ID proves it didn't commit.” | IDs only link evidence. | Check DB/audit/business state. |
| “Returning stack traces helps debugging.” | Leaks sensitive data and creates brittle coupling. | Return error code + request ID; keep details in secured logs. |
| “Every 500 must be changed to 503.” | Unexpected internal bugs genuinely fit 500. | Pick status matching true incident semantics. |
| “Missing service log proves service never saw request.” | Sampling or dropped logs can omit evidence. | Cross-check multiple telemetry and business records. |

## 19. Checklist before closing 500, 502, and 504 investigations

- [ ] Distinguished 500, 502, and 504 by **HTTP semantics** and **emitting component role**.
- [ ] Confirmed whether the client received an HTTP response or only DNS/TLS/socket/timeout errors.
- [ ] Mapped how many proxies/gateways exist and which hops requests traverse.
- [ ] Propagated request IDs, trace contexts, and log correlation across gateway, service, and dependencies.
- [ ] Gateway logs record client-returned status, upstream status if any, and connect/parse/timeout error types.
- [ ] Never treated 502 as proof that upstream emitted an HTTP response.
- [ ] Never treated 504 or 500 as proof that business work did not commit.
- [ ] Separated client, gateway, service, and DB timeouts; identified which deadline expires first.
- [ ] Defined end-to-end time budgets and per-hop latency metrics, not just one global timeout.
- [ ] Distinguished 503 overload/maintenance, 408 client request timeout, 429 rate limiting, and no-response failures.
- [ ] Error responses carry stable schemas/correlation IDs without leaking sensitive data.
- [ ] Clients retry only recoverable faults where operations are **contract-safe**.
- [ ] Resource creation/charging/reservation commands support idempotency and outcome lookup/reconciliation.
- [ ] Bounded retries, backoff, jitter, and load-amplification controls are enforced.
- [ ] For long-running work, evaluated `202 Accepted` with a status API instead of long synchronous waits.
- [ ] Tracked 500/502/504 rates by route, service, upstream, and time—not just aggregate 5xx.
- [ ] Added tests reproducing internal faults, malformed upstream responses, gateway timeouts, and client timeouts.
- [ ] Managed all status/error schema, retry guidance, and timeout changes as **API contract changes**.

**Takeaway:** **500** describes a server hitting an unexpected internal condition; **502** describes a gateway/proxy receiving an invalid upstream response; **504** describes a gateway/proxy waiting on upstream past its deadline. Isolating the root cause requires knowing **who emitted the response, how far the request traveled, and which timer expired**. None of the three codes proves business work did not occur. A reliable API contract supports tracing, error handling, safe retries, idempotency, security, and performance control so integrations stay correct even when networks or services falter.