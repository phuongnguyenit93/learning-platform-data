# 500, 502, 503, 504 by Failure Layer

A customer calls a REST API and receives **HTTP 502 Bad Gateway**. The frontend team says the API is broken; the backend team checks Spring Boot logs and sees the request succeeded; ops discovers the API gateway lost its connection to a backend during deployment. In another incident, the customer receives **504 Gateway Timeout**, yet seconds later the system still creates the order. If the client automatically resends POST, the user could get duplicate orders or double-charged.

The codes **500, 502, 503, and 504** all belong to the 5xx server error class, yet describe **different failure conditions at the component generating the HTTP response**. Reading status codes accurately helps design error contracts, diagnose per layer, pick retry strategies, set timeouts, and investigate incidents without losing data.

This lesson belongs to the **Status Codes** chapter of the **INTEGRATION_API_REST** module. Learners apply HTTP Semantics, URIs, HTTP methods, idempotency, standard error handling, and Java/Spring to build observable, resilient APIs. Examples use multi-tier architectures, though principles apply equally to smaller systems or other cloud platforms.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Accurately explain **500 Internal Server Error, 502 Bad Gateway, 503 Service Unavailable, and 504 Gateway Timeout** under HTTP Semantics.
2. Identify which codes can originate from **origin**, **L7 reverse proxy/load balancer**, **API gateway**, or a **facade service**.
3. Distinguish **client-received status**, **per-hop logged status**, and **root cause** of an incident.
4. Design uniform error responses using **Problem Details (RFC 9457)**, correlation/trace IDs, and safe retry info.
5. Apply retry/backoff, timeout budgets, circuit breakers, idempotency, and reconciliation across multi-service systems.
6. Investigate, test, and simulate 5xx scenarios using logs, metrics, traces, and Java/Spring examples.

## 2. Foundations: What 5xx Says About Request Processing

The **5xx** class indicates a server perceives it erred or is incapable of performing the request under current conditions. However, **"server" in HTTP does not mean only a Spring Boot application**. Any intermediary receiving a client request and returning an HTTP response can also generate 5xx codes.

A common path:

~~~mermaid
flowchart LR
    C["Client / Mobile / Browser"] --> CDN["CDN / WAF"]
    CDN --> GW["API Gateway"]
    GW --> LB["L7 Load Balancer"]
    LB --> API["Spring Boot API"]
    API --> SVC["Internal service"]
    SVC --> DB[("Database")]
    API --> PSP["External payment API"]
~~~

A single request may traverse multiple separate HTTP connections. For example:

- Client sends GET to CDN; CDN sends another GET to gateway.
- Gateway sends request to load balancer; load balancer forwards to Spring API.
- Spring API calls payment API or an internal service.
- Each hop has its own **timeouts**, **retry policies**, **resource limits**, and **ability to synthesize responses**.

Therefore, **the final response does not by itself pinpoint the root fault**. The gateway may return 504 after waiting too long for Spring, while Spring stalled on a database lock. Spring may return 503 because a database is temporarily unavailable, while the gateway simply forwards that status to the client.

### 2.1. Standard Definitions of the Four Codes

| Code | Name | Core Meaning Under HTTP Semantics |
|---|---|---|
| **500** | Internal Server Error | Server encountered an unexpected condition preventing it from fulfilling the request |
| **502** | Bad Gateway | Server **acting as a gateway or proxy** received an invalid response from an upstream (inbound server) while attempting to fulfill the request |
| **503** | Service Unavailable | Server is currently unable to handle the request, typically due to temporary overload or scheduled maintenance; may advise retry timing |
| **504** | Gateway Timeout | Server **acting as a gateway or proxy** did not receive a timely response from an upstream server needed to complete the request |

Per **RFC 9110, §15.6**, 500 is the general fallback; 502 and 504 are tied to the gateway/proxy role; 503 describes temporary inability to serve at that moment.

**Avoid mechanical deductions:** 502 does not mean the bug is in the gateway; the gateway may be reporting a communication failure caused by the upstream. 504 does not prove the upstream "died"; the upstream may still finish running after the gateway stopped waiting. 503 can also be emitted by the gateway itself when zero healthy backends remain.

### 2.2. One Request Can Have Different Statuses at Different Hops

Consider two cases:

~~~text
Case A: origin returns the error itself
Client <- 503 <- Gateway <- 503 <- Spring API
Spring API cannot serve because capacity is exhausted.
Gateway forwards the valid 503 response.

Case B: gateway generates the error itself
Client <- 504 <- Gateway     (10-second timeout exceeded)
                        \
                         Spring API keeps processing until second 18
~~~

In Case A, the client sees 503 and the gateway may log **upstream_status=503**. In Case B, the gateway logs **downstream_status=504**, while the upstream may not have sent any status before the deadline expired. Field names depend on the product, so verify actual log/metric semantics.

If an upstream returns a **valid HTTP 500**, gateways normally forward that 500. Never convert every upstream HTTP 500 into 502, because **502 refers to an invalid response or gateway-layer failure**, not simply "the upstream reported an application error."

## 3. HTTP 500 Internal Server Error

### 3.1. When Does It Fit?

**500** fits when a server cannot fulfill a request due to an **unexpected condition** with no more specific code in the contract. Examples inside a Spring application:

- An internal invariant is violated, preventing processing from finishing.
- An unexpected exception occurs during request handling.
- Serialization failure or logic bug during business state transition.
- Misconfigured application component causing an unclassified processing error.

If the request has bad syntax or failed validation, return **400** or an appropriate 4xx; if missing auth or unauthorized, use **401/403**; if a record does not exist, usually **404**. Avoid using 500 for every failure, as clients cannot tell fixable input errors from service outages.

If the cause is **intentional overload shedding** or **maintenance**, **503** describes the state better. If a server acting as a gateway times out waiting on an upstream, **504** describes it more directly. Still, an app's dependency failing does not force it to return 502/504; consider the **endpoint's role** and client contract.

### 3.2. Illustrative HTTP Response

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-8f2b

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "The request could not be completed.",
  "instance": "/v1/orders/ord-19",
  "requestId": "req-8f2b"
}
~~~

The client receives a generic notice and an ID for support; internal logs retain the stack trace with sanitized context. **Never leak** database connection strings, internal hosts, stack traces, SQL, access tokens, payment data, or PII inside external **`detail`** fields.

### 3.3. A 500 Can Be a Symptom of a Lower-Layer Failure

A Spring API throws an exception when a DB query fails and returns 500. From HTTP's perspective, **Spring emitted 500**. Operationally, the **database** or query is the fault source. If the API classifies a dependency outage as "temporarily unable to serve," it may choose 503 per contract. What matters is logging enough **dependency failure** details to separate code bugs from infrastructure incidents.

## 4. HTTP 502 Bad Gateway

### 4.1. Gateway/Proxy Role Is the Semantic Condition

**502** describes when a component acting as a **gateway or proxy** receives an invalid response from an upstream while trying to fulfill a request. In practice, gateways often also emit 502 for connection refused, connection reset before reading an HTTP response, or TLS/handshake failures to upstream. **Exact classification depends on the gateway product**; check upstream connection errors in logs.

Examples:

- Reverse proxy connects to backend on the wrong protocol/port and receives no valid HTTP response.
- Upstream sends malformed HTTP headers or data invalid under the expected protocol.
- Connection between L7 gateway and origin resets before producing a usable response.
- TLS mismatch between gateway and upstream prevents negotiating a valid response.

Sequence illustration:

~~~mermaid
sequenceDiagram
    actor C as Client
    participant G as API Gateway
    participant A as Spring API
    C->>G: GET /v1/products/42
    G->>A: GET /v1/products/42
    A--xG: Connection reset / invalid response
    G-->>C: 502 Bad Gateway
~~~

Illustrative HTTP response:

~~~http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-9bc1

{
  "type": "https://api.example.test/problems/bad-gateway",
  "title": "Bad Gateway",
  "status": 502,
  "detail": "An upstream service returned an invalid response.",
  "requestId": "req-9bc1"
}
~~~

### 4.2. Do Not Equate 502 with Upstream HTTP 500

Two very different cases:

| Upstream State | What Does Gateway Receive? | Usually Appropriate Behavior |
|---|---|---|
| Spring returns **valid HTTP 500** | Structured HTTP status, headers, and message | Normally forward **500** or normalize per explicit error contract |
| Spring drops connection or returns malformed response | No valid upstream HTTP response | Gateway may emit **502** itself |
| Spring returns **valid HTTP 404** | Valid business response | Forward **404**; not a gateway error |
| Spring returns **valid HTTP 503** | Upstream temporarily unavailable | Normally forward **503**; do not blindly convert to 502 |

An API acting as a **facade/gateway** in front of another service can also emit 502 when communicating with its upstream in that role. Yet a business app querying a database and hitting a connection failure is not automatically a "gateway" just for having a dependency.

### 4.3. Investigation Steps

Inspect **upstream host/port**, DNS, service discovery, health checks, TLS, HTTP protocol version, keep-alive, connection pools, and connection resets. Correlate gateway and origin logs via trace ID; check whether the request ever reached origin. If origin logged no request, do not start by debugging controller business logic.

## 5. HTTP 503 Service Unavailable

### 5.1. Service Unable to Serve at This Moment

**503** is normally used when a service is **temporarily** unable to handle requests due to:

- Overload: concurrent requests exceed capacity, resource pools exhausted, or queues full.
- Maintenance / draining traffic for upgrades with no remaining intake capacity.
- All target backends failing health checks, leaving L7 load balancer/gateway with nowhere to route.
- Core dependency outage causing origin to temporarily suspend a capability per designed contract.

Note that 503 **is not guaranteed** to be brief in reality: RFC describes current inability to serve, without promising an exact recovery moment. Never use 503 as a generic label for all 5xx errors because clients use it to drive backoff/retry decisions.

### 5.2. Retry-After and Bounded Retries

The server **may** send **Retry-After** with 503 to suggest how long before the client retries. Its value is non-negative integer seconds or an HTTP-date:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/temporarily-unavailable",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "The service is temporarily unavailable."
}
~~~

Or:

~~~http
Retry-After: Wed, 18 Nov 2026 11:30:00 GMT
~~~

This is a **retry hint**, not a guarantee the service will recover by then. Clients must apply timeouts, exponential backoff, jitter, max retry counts, and respect Retry-After when reasonable. For write commands, verify whether retrying is safe; 503 **does not prove the prior request made no data changes**.

### 5.3. Distinguishing 503, 429, and 500

| Symptom | Code Usually Considered | Meaning |
|---|---|---|
| Service **globally** overloaded or paused for maintenance | **503** | Service currently unavailable |
| **One client/API key** exceeds published quota/rate limit | **429 Too Many Requests** | Client sent too many requests in time window |
| App hits an unexpected exception | **500** | Failed due to internal error |
| Gateway has zero healthy backends | **503** is common | No route target left to serve request |

Different gateway products can emit different codes for one infrastructure failure. Never use this table to guess which device emitted a code without checking—use it to **design and cross-check real logs**.

### 5.4. Readiness, Liveness, and Draining

In container/cluster environments:

- **Liveness** tells whether a process needs restarting.
- **Readiness** tells whether an instance is eligible for new traffic.
- **Draining** lets upgrading instances finish in-flight work or stop taking new connections cleanly.

Overly broad health checks can mark every backend unready and trigger gateway 503s. If one slow dependency leaves parts of the API functional, avoid a sweeping readiness check that pulls the entire fleet out of load balancing unnecessarily.

## 6. HTTP 504 Gateway Timeout

### 6.1. Timeout in the Gateway Role

**504** means a component acting as a **gateway or proxy** did not receive a **timely** response from an upstream needed to complete the request. Example:

~~~mermaid
sequenceDiagram
    actor C as Client
    participant G as L7 Gateway
    participant A as Spring Orders API
    participant D as Database
    C->>G: POST /v1/orders
    G->>A: POST /v1/orders
    A->>D: Save order (may already commit)
    Note over G,A: Gateway deadline: 10 seconds
    G-->>C: 504 Gateway Timeout
    D-->>A: DB returns result at second 12
    Note over A: API may continue or lose response channel
~~~

**504 does not mean the business operation failed.** It only reports that the gateway received no timely response. The backend may continue running and commit a transaction before or after the client gets 504. This is especially hazardous for order-creation POSTs, payments, or non-idempotent jobs.

Illustrative response:

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-c813

{
  "type": "https://api.example.test/problems/upstream-timeout",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "The upstream service did not respond within the required time.",
  "requestId": "req-c813"
}
~~~

### 6.2. Distinguishing 504 from Other Timeout Errors

| Symptom | Meaning / Related Code |
|---|---|
| Gateway times out waiting for upstream | **504** fits gateway/proxy role |
| Server does not receive **complete request from client** in time | Possibly **408 Request Timeout** |
| Client closes connection before server responds | Some proxies log **499**, though **not a standard HTTP status code** |
| App exceeds internal processing budget, not acting as gateway | Does not automatically become 504; classify per contract, often 500 or 503 if temporarily unavailable |
| Upstream returns structured HTTP 503 quickly | **503** generated by upstream; not 504 |
| Proxy cannot parse upstream response | **502** fits better than 504 timeout |

Gateways/CDNs may define **custom extension codes** for timeouts; consult product docs before mapping every log status to a standard code.

### 6.3. Timeout Budgets: Avoiding Inverted Timeouts

Suppose a request flows gateway -> Spring API -> ERP. Minimum design needs measurable budgets:

| Component | Example Deadline | Purpose |
|---|---:|---|
| ERP call from Spring | **3 seconds** | Cap dependency wait |
| Total Spring processing | **6 seconds** | Leave margin to classify errors, save state, and respond |
| Gateway waiting for Spring | **8 seconds** | Buffer for connection/forwarding overhead |
| Client waiting for response | **10 seconds** | Total UX deadline |

These are **illustrative figures**, not universal defaults. When an API makes multiple calls, budget along the **critical path**, accounting for retries, queue/DB locks, network overhead, and cancellation support. Never add arbitrary timeouts and assume end-to-end targets hold.

If the **gateway times out before Spring**, the client can receive 504 while Spring still commits. When requests cancel, backends **cannot always roll back** external side effects; model uncertain states and reconciliation.

### 6.4. Investigation Steps

Compare **request start time, upstream connect time, time to first byte, and total gateway wait**, alongside Spring/DB traces. Pinpoint whether latency lies in queries, connection pools, thread pools, GC, deadlocks, external APIs, or network. A 504 does not justify "just raise the timeout"; raising timeouts can hide bottlenecks and exhaust resources faster.

## 7. Reading 5xx Codes by Failure Layer

The table below is an **investigation guide**, not a strict 1-to-1 mapping from status code to server:

| Response-Emitting Layer | 500 Could Mean | 502 Could Mean | 503 Could Mean | 504 Could Mean |
|---|---|---|---|---|
| **CDN / WAF / HTTP reverse proxy** | Edge internal processing bug | Invalid upstream response or upstream comm error mapped to 502 | Edge overloaded, maintenance, or no healthy origin | Edge timed out waiting for origin |
| **API gateway / L7 load balancer** | Gateway routing/logic/config error | Failed upstream connect/exchange per policy | No healthy targets, overload, or paused route | Upstream missed response deadline |
| **Spring Boot origin** | Unexpected exception/processing failure | When **acting as gateway** and getting invalid upstream response | Service temporarily unable to accept or core dependency unavailable | When **acting as gateway** and upstream HTTP timed out |
| **Downstream HTTP service** | Downstream hit unexpected error | Downstream acting as gateway to another service | Downstream overloaded/maintenance | Downstream acting as gateway whose upstream timed out |
| **Database** | Does not emit HTTP 500 directly | Does not emit HTTP 502 directly | Does not emit HTTP 503 directly | Does not emit HTTP 504 directly |

**Databases, queues, or L4 TCP load balancers do not inherently emit HTTP responses.** Their errors are **translated into** HTTP codes by an HTTP component above them. Saying "the database returned 504" is misleading if the DB only returned an internal driver/timeout error.

### 7.1. Incident Matrix and Client-Visible Codes

| Root Failure | Observed / Emitted At | Client Usually Sees | Why Deeper Inspection Is Needed |
|---|---|---|---|
| NullPointerException in controller | Spring origin | **500** | Gateway may simply forward the valid response |
| Origin in maintenance responds right away | Spring origin | **503** | May carry Retry-After if recovery time is known |
| Gateway has no healthy targets | Gateway/L7 | **503** in many products | Origin may log zero requests |
| Gateway connects to wrong TLS port | Gateway -> origin | **502** in many products | Must confirm handshake/connect errors in logs |
| Origin returns corrupt HTTP headers | Origin -> gateway | **502** | Gateway cannot parse a valid response |
| Spring query outlasts gateway timeout | Gateway waiting on origin | **504** | Spring may keep running and commit |
| Spring calls ERP with Spring's deadline | Spring -> ERP | **500/503** or contract code; **504** if Spring truly acts as gateway | Not every timeout is 504 |
| PSP returns **valid HTTP 500** to Spring | PSP | Depends on facade: usually mapped API error, not blindly 502 | Check contract and retry/reconciliation rules |
| User sends wrong URL | API / router | Usually **4xx**, not 5xx | Separate client errors from server errors |

### 7.2. Investigation Workflow from Actual Response

~~~mermaid
flowchart TB
    A["Client reports request failure"] --> B{"Was an HTTP response received?"}
    B -->|No| N["Check DNS, TLS, TCP, client timeout, cancellation"]
    B -->|Yes| C["Record status, UTC timestamp, route, request/trace ID"]
    C --> D{"Which hop emitted response?"}
    D -->|CDN / Gateway / LB| E["Read edge access logs, upstream status, connect/read timeout, health"]
    D -->|Spring / Origin| F["Read app traces/logs, exceptions, DB/dependency spans"]
    D -->|Unclear| G["Correlate per-hop logs via trace ID and timestamp"]
    E --> H{"Error class"}
    F --> H
    G --> H
    H -->|500| I["Exception / invariant / config in response emitter"]
    H -->|502| J["Invalid upstream response / connection / TLS"]
    H -->|503| K["Overload / maintenance / zero ready instances"]
    H -->|504| L["Deadline / upstream latency / still-running transaction"]
    I --> M["Confirm root cause and business impact"]
    J --> M
    K --> M
    L --> M
~~~

**Critical step:** identify the **response emitter** before interpreting the code. `Server` or `Via` headers sometimes help, yet can be stripped, normalized, or rewritten; never rely on them as sole proof. Trace context may also fail to propagate upstream if middleware lacks configuration.

### 7.3. Data to Capture in Incident Reports

Minimal incident template:

~~~text
Incident: order-checkout-5xx
Observed at: 2026-11-18T10:25:00Z
Client request: POST /v1/orders
Client-visible status: 504
Edge requestId: req-c813
TraceId: 7d2e... (truncated)
Gateway duration: 10000 ms
Gateway upstream status: no response before deadline
Origin observation: request arrived; order commit at 12000 ms
Database: lock wait increased at same time
Customer impact: 18 requests got 504; 11 orders exist in DB
Next action: reconcile by idempotency key before retrying
~~~

This is a hypothetical example. Gather real facts from **trusted timestamped logs**, dashboards, and reconciliation queries. Omit PII/card payloads or secrets from incident records unless strictly required and access-controlled.

## 8. Retries, Idempotency, and Side Effects

The most dangerous mistake is configuring **"on any 5xx, immediately retry every request."** Retries can smooth over transient blips, yet can also amplify overload, create duplicate transactions, and spread outages.

### 8.1. Retryability Depends on Method and Contract

| Request | Property | Strategy on 500/502/503/504 |
|---|---|---|
| **GET / HEAD** | Safe and idempotent under HTTP | Can perform bounded retries on transient errors; obey deadlines and backoff |
| **PUT** | Idempotent in intended effect | May consider retrying if contract-compliant and without uncontrolled side effects |
| **DELETE** | Idempotent in intended effect | Conditional retry possible, though later status may differ; avoid duplicate jobs/refunds |
| **POST** | Not idempotent by default | Auto-retry only with idempotency keys, durable transaction IDs, and/or reconciliation |
| **PATCH** | Not idempotent by default | Retry only if the specific patch has an idempotent contract or deduplication |

**Idempotent does not mean two responses must be identical.** First DELETE returning 204 and second returning 404 can still have the exact same intended effect. Conversely, a POST API accepting the same idempotency key yet creating a different order each time **is not properly idempotent**.

### 8.2. Order Placement and 504 Scenario

Client calls:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Idempotency-Key: checkout-78a1
Content-Type: application/json

{"cartId":"cart-19"}
~~~

After 10 seconds the client gets 504, unsure of the transaction state in Spring. Proper design requires:

1. Generate a unique **idempotency key** scoped by user/action and durably store **key + payload fingerprint + state + resource ID/response** on the server.
2. Persist order state transactionally or via a reconcilable workflow; never create two orders for one key.
3. If the client misses the response, **query status via orderId or published request ID**; if retrying, send **the same idempotency key**, never a fresh key for the same operation.
4. When calling payment gateways, attach a PSP idempotency/payment-intent ID per PSP contract and reconcile uncertain outcomes.
5. Set key retention TTLs matching business policy and define behavior when the same key arrives with a different payload.

Flow illustration:

~~~mermaid
sequenceDiagram
    actor C as Client
    participant G as Gateway
    participant A as Orders API
    participant D as Order DB
    C->>G: POST /orders + key K
    G->>A: POST /orders + key K
    A->>D: Create order linked to key K
    Note over G: Deadline exceeded
    G-->>C: 504
    D-->>A: Commit succeeded
    C->>G: Lookup outcome / retry same key K
    G->>A: Request with same key K
    A->>D: Find recorded result for K
    D-->>A: Order ord-19
    A-->>C: Stable outcome for K / ord-19
~~~

When **payments / inventory / shipping** span external systems, deduplicating only in the Orders table is insufficient. Enforce idempotency and reconciliation at every boundary. Never tell clients "retrying is always safe" unless the contract guarantees it.

### 8.3. Bounded Retry Policy

A practical policy usually includes:

- **Retryable classification:** identify which errors are likely transient; 503 may carry Retry-After; 502/504 require checking request state and deduplication.
- **Exponential backoff + jitter:** keeps all clients from retrying in lockstep once a service recovers.
- **Max attempts and retry budgets:** prevent infinite retries and retry storms; cap total elapsed time too.
- **Circuit breakers and bulkheads:** stop failing downstreams from exhausting upstream workers/threads/connections.
- **Shared timeout/deadline:** retries must fit inside the request budget or transition cleanly to async tracking.
- **Rate limits/load shedding:** under overload, shedding excess requests early beats holding every connection until mass timeouts.

Example for a safe GET without Retry-After:

~~~text
Initial failure: wait ~200 ms + jitter
Retry 1 failure: wait ~400 ms + jitter
Retry 2 failure: stop if retry budget is exhausted
~~~

Durations are illustrative; tune to SLOs, upstream timeouts, and real processing times. When the server returns Retry-After, clients should respect it within application timeout budgets. **Never apply this pattern blindly to payment POSTs.**

### 8.4. Avoid Turning 503 into 504 via Unbounded Queuing

Once a service is overloaded, unbounded queuing makes every request wait until gateway timeouts expire, turning **early, predictable 503s** into **late, hard-to-diagnose 504s**. Use bounded queues, admission control, and load signals to shed early while measuring queue wait and processing time.

This lets clients back off cleanly, saves resources, and speeds recovery. Shedding must prioritize per business SLAs and avoid dropping durably accepted jobs.

## 9. Designing REST API Error Contracts

Clients need to understand **what happened contractually**, **what they can do next**, and **which ID to quote to support**. Use **Problem Details for HTTP APIs (RFC 9457)** to unify 4xx/5xx error responses.

### 9.1. Problem Details Structure

~~~json
{
  "type": "https://api.example.test/problems/upstream-unavailable",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "The service is temporarily unavailable.",
  "instance": "/v1/orders",
  "requestId": "req-0fb7",
  "errorCode": "ORDER_DEPENDENCY_UNAVAILABLE"
}
~~~

Key standard members:

- **type:** URI identifying the problem type; can link to resolution docs.
- **title:** short, stable summary of the error type.
- **status:** HTTP status mirrored in the body, handy when responses are logged/read standalone.
- **detail:** safe explanation for callers without internal leaks.
- **instance:** where the occurrence happened per contract.

**requestId** and **errorCode** are illustrative **extension members**, not mandatory RFC fields. APIs may publish a business **`retryable`** flag, yet should not guess retryability from 5xx digits alone: on writes, completion state may be unknown.

### 9.2. Codes, Content, and Caching

| Code | Response Suggestion | Notes |
|---|---|---|
| 500 | Generic Problem Details, request/trace ID | Expose no exceptions or internals |
| 502 | Bad Gateway, generalized external cause | Expose no upstream addresses/secrets |
| 503 | Service Unavailable, optional Retry-After | Include retry guidance only when grounded |
| 504 | Gateway Timeout, clarify outcome may be uncertain | Guide client to lookup or idempotent retry |

Error responses containing request/user-specific data should set appropriate cache policies, e.g., **Cache-Control: no-store** if storage is undesirable. **Do not assume all 5xx codes are strictly uncacheable by default**: HTTP caching depends on method, status, and cache headers; set explicit policies so temporary errors are never accidentally cached.

### 9.3. Keeping Gateway and Application Compatible

Not every error passes through Spring controllers: 502/503/504 are often emitted at CDNs or gateways before requests touch origin. To give clients a uniform error format, configure **gateway error templates** or tested normalization—not just **`@RestControllerAdvice`** inside Spring.

When gateways emit errors without business context, return generic safe details. Avoid having gateways intercept all upstream 4xx/5xx responses and rewrite them to 500, which breaks the client–API contract.

## 10. Java/Spring Example: Classifying Errors Without Confusing Roles

A Spring app can emit 500/503 directly. If it **acts as a gateway/facade** serving a downstream HTTP API, it can also emit 502/504 when upstream communication breaks or misses deadlines. Error mapping must reflect **architectural role**, not a naive rule of "catch Exception -> 500/502."

### 10.1. Defining Meaningful Error Scenarios

Example **facade API** calling an external quoting service:

~~~text
GET /v1/quotes/{quoteId}
  -> QuoteFacade
     -> HTTP Quote Provider
~~~

The exceptions below make sense specifically in a facade context:

- **UnexpectedApplicationFailure:** unexpected internal bug in the facade -> 500.
- **ServiceTemporarilyUnavailable:** facade sheds load due to overload/maintenance or transient condition -> 503.
- **InvalidUpstreamResponse:** facade acting as gateway gets an invalid upstream response -> 502.
- **UpstreamDeadlineExceeded:** facade acting as gateway, upstream misses deadline -> 504.

If the provider returns **valid HTTP 400/404/500/503**, the facade needs an **explicit mapping or forwarding contract**; do not throw InvalidUpstreamResponse merely because status is 500. Verify whether the provider's response conforms to contract.

### 10.2. Spring REST Controller Advice Using ProblemDetail

Spring Framework 6 / Spring Boot 3 example:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiProblemHandler {
    private static final Logger log =
            LoggerFactory.getLogger(ApiProblemHandler.class);

    @ExceptionHandler(UnexpectedApplicationFailure.class)
    ResponseEntity<ProblemDetail> unexpected(UnexpectedApplicationFailure ex) {
        log.error("Unexpected application failure", ex);
        return respond(
                HttpStatus.INTERNAL_SERVER_ERROR,
                "Internal Server Error",
                "The request could not be completed."
        );
    }

    @ExceptionHandler(ServiceTemporarilyUnavailable.class)
    ResponseEntity<ProblemDetail> unavailable(ServiceTemporarilyUnavailable ex) {
        log.warn("Temporary service unavailability: {}", ex.getMessage());
        // Only send Retry-After when this wait duration is well-grounded.
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .header(HttpHeaders.RETRY_AFTER, "30")
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem(
                        HttpStatus.SERVICE_UNAVAILABLE,
                        "Service Unavailable",
                        "Please try again later."
                ));
    }

    @ExceptionHandler(InvalidUpstreamResponse.class)
    ResponseEntity<ProblemDetail> badGateway(InvalidUpstreamResponse ex) {
        log.error("Invalid response from upstream", ex);
        return respond(
                HttpStatus.BAD_GATEWAY,
                "Bad Gateway",
                "An upstream service returned an invalid response."
        );
    }

    @ExceptionHandler(UpstreamDeadlineExceeded.class)
    ResponseEntity<ProblemDetail> timeout(UpstreamDeadlineExceeded ex) {
        log.warn("Upstream request timed out", ex);
        return respond(
                HttpStatus.GATEWAY_TIMEOUT,
                "Gateway Timeout",
                "An upstream service did not respond in time."
        );
    }

    private static ResponseEntity<ProblemDetail> respond(
            HttpStatus status, String title, String detail) {
        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem(status, title, detail));
    }

    private static ProblemDetail problem(
            HttpStatus status, String title, String detail) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(title);
        String traceId = MDC.get("traceId");
        if (traceId != null && !traceId.isBlank()) {
            body.setProperty("traceId", traceId);
        }
        return body;
    }
}

class UnexpectedApplicationFailure extends RuntimeException {}
class ServiceTemporarilyUnavailable extends RuntimeException {}
class InvalidUpstreamResponse extends RuntimeException {}
class UpstreamDeadlineExceeded extends RuntimeException {}
~~~

**Scope limits of the example:** only illustrates mapping **classified exceptions**; omits exception throwing logic, data access, tracing filters, auth, or circuit breakers. Other uncaught exceptions normally hit framework defaults and return 500. In real apps, configure uniform 500 responses and avoid a **catch-all** accidentally turning valid 4xx errors (like validation or authz) into 500.

The **traceId** field appears only when the app configures propagation and MDC population per observability setup. Never blindly trust client-sent request ID headers without validating and binding to trusted ingress IDs. Returned HTTP status must match **status** inside ProblemDetail.

### 10.3. Why Not Map Every Downstream HTTP Error to 502?

Suppose the facade calls a quoting service:

~~~text
QuoteProvider returns valid HTTP 404  -> facade returns 404 per contract
QuoteProvider returns valid HTTP 503  -> facade considers forwarding 503 or
                                         returning defined business error
QuoteProvider returns valid HTTP 500  -> do not blindly convert to 502
QuoteProvider drops connection mid-flight -> facade may return 502
QuoteProvider misses response deadline -> facade may return 504
~~~

If a service is not acting as a gateway and instead executes a business transaction needing DB/ERP, dependency timeouts should be **modeled at the business and availability level**. Picking 502/504 solely because an HTTP client exists in code misleads operators and breaks contracts.

### 10.4. Do Not Use 503 for All Client High-Load Errors

If the API detects a single user exceeded their published quota, **429 Too Many Requests** usually fits better than 503. If the server is protecting the entire system from overload, **503** fits. When sending Retry-After, clarify who may retry, when, and whether a write might have partially executed.

## 11. Observability, Logs, and Traces to Identify the Emitting Layer

A dashboard showing "5xx rising" is a starting clue, not a diagnosis. In distributed systems, connect **HTTP edge metrics, upstream metrics, application traces, dependency spans, and business metrics**.

### 11.1. Distinguishing Three Status Views in Logs

Suppose a request traverses an L7 gateway:

| Field | Intended Meaning |
|---|---|
| **downstream_status** | HTTP status gateway actually sent to client |
| **upstream_status** | HTTP status gateway received from origin; may be empty if no response arrived |
| **response_origin / failure_reason** | Whether gateway synthesized or forwarded; timeout, reset, no healthy target... |
| **duration_ms** | Total processing time measured at current hop |
| **upstream_connect_ms** | Time to establish upstream connection |
| **upstream_response_ms** | Wait time until upstream response, if received |
| **route / upstream_cluster** | Selected route and backend pool |
| **traceId / requestId** | Key correlating hops and business logs |

Field names vary by product and configuration—**they are not one universal HTTP schema**. Some reverse proxies log upstream statuses across retries as lists; some gateways skip connect time on connection reuse. Understand exact units and field semantics before analyzing.

Two condensed access logs:

~~~json
{
  "timestamp": "2026-11-18T10:25:00Z",
  "route": "POST /v1/orders",
  "downstreamStatus": 504,
  "upstreamStatus": null,
  "failureReason": "upstream_response_timeout",
  "durationMs": 10000,
  "traceId": "trace-001"
}
~~~

~~~json
{
  "timestamp": "2026-11-18T10:25:01Z",
  "route": "GET /v1/products",
  "downstreamStatus": 503,
  "upstreamStatus": 503,
  "failureReason": "upstream_response_forwarded",
  "durationMs": 48,
  "traceId": "trace-002"
}
~~~

In the first log, the gateway synthesized 504 when no timely response arrived. In the second, origin returned a valid 503 and the gateway forwarded it. Both belong to 5xx yet require different owners and carry different retry risks.

### 11.2. Essential Metrics and SLIs

- **Client-facing availability:** success ratio per SLI definition; split by route, method, status, and region.
- **Gateway–origin connectivity:** connect error rate, TLS/handshake failures, resets, zero healthy backends, timeouts, retry counts.
- **Latency:** p50/p95/p99 at gateway, app, and each dependency, including **queue wait** and **time to first byte**.
- **Application health:** thread/connection pools, CPU, memory, GC pauses, error logs by exception class, per-instance readiness.
- **Data layer:** query latency, lock waits, deadlocks, connection saturation, slow queries, and replication lag where relevant.
- **Business invariants:** uncertain-outcome orders, PSP transactions needing reconciliation, duplicate processing, critical job lag.

**Never look only at aggregate 5xx.** The same 1% error rate means something very different for a catalog 503 vs. a 1% checkout 504 where cards were already charged. Pair error rates with **business impact and recoverability**.

When using Prometheus/OpenTelemetry metrics, avoid attaching **user IDs, order IDs, or raw URLs with dynamic IDs** as high-cardinality labels. Use route templates such as **/v1/orders/{id}**, keeping individual request IDs in controlled traces/logs.

### 11.3. Tracing Uncertain Timeout Outcomes

In distributed tracing, a trace may close at the gateway on deadline while Spring or database spans keep running. Ensure **trace context propagation**, error-aware sampling, and clock sync across hosts. Investigate:

1. When did the gateway start and stop waiting?
2. Did origin actually receive the request?
3. Did origin cancel or continue work after the caller disconnected?
4. Did data transactions and external side effects commit?
5. Did automatic gateway retries cause origin to process the request multiple times?

Without proof that a transaction aborted, **never treat a timeout as a guaranteed rollback**.

### 11.4. Alerting Rules to Cut Investigation Time

Split alerts by owning party:

| Alert | Signal | Suggested Action |
|---|---|---|
| **Gateway 502 spike** | 502 rate jumps per upstream cluster | Check health, connect/TLS, rollouts, resets |
| **Gateway 504 + latency** | 504 rises alongside upstream/DB p99 | Check bottlenecks, timeout budgets, post-timeout commits |
| **503 from zero healthy backends** | Healthy target count hits 0 | Check readiness, capacity, bad deploys, autoscalers |
| **Origin 500 spike** | App exception error rate rises | Isolate release, stack trace, triggering inputs |
| **Long-pending payments** | Unreconciled payments exceed threshold | Run reconciliation workflow; do not blindly retry |

Tie thresholds to **SLOs/error budgets and real traffic**; never copy illustrative numbers into production alerts blindly.

## 12. HTTP Testing and Fault Injection Practice

Commands below illustrate calling an API **deployed in a test environment**; **api.example.test** is not a live endpoint.

### 12.1. Inspecting Exact Client-Visible Responses

~~~bash
curl -i --max-time 15 \
  -H "Accept: application/problem+json" \
  -H "X-Request-Id: req-demo-001" \
  "https://api.example.test/v1/products/p-1"
~~~

Check:

- Status line **500/502/503/504** and actual headers.
- Whether Content-Type is **application/problem+json** and body status matches wire status.
- Whether **Retry-After** is present on 503 when retry policy applies.
- Whether returned request/trace ID headers come from trusted sources.
- Whether any sensitive or internal data leaked into the response.

When network errors occur before an HTTP response arrives, curl reports **client/transport errors** rather than an HTTP code. Never record every curl transport error as HTTP 500.

### 12.2. Layer-by-Layer Testing via Fault Injection

| Target | How to Inject in Staging | Expected Observation |
|---|---|---|
| 500 from Spring origin | Inject an unexpected classified failure | Client gets 500; origin log has trace; Problem Details is safe |
| 502 from gateway | Point test upstream to emit invalid HTTP or rejected TLS | Gateway maps per real policy; logs connect/invalid response |
| 503 from origin | Enable maintenance or resource cap on test instance | Origin returns 503; gateway reflects accurately; Retry-After per contract |
| 503 from gateway | Mark all targets on test route unhealthy | Gateway emits 503 itself; origin sees zero requests |
| 504 from gateway | Delay origin response past upstream deadline | Gateway returns 504; check if origin finishes running |
| 504 on write POST | Allow DB commit after gateway timeout | Retrying same idempotency key creates no duplicate row |
| Retry storm | Multiple clients retry on 503 | Backoff/jitter/rate limits protect system |
| DR/rollback | Switch route between versions or restore backend | No accepted tasks dropped, reconciliation intact |

**Only inject faults in authorized test environments and data.** Learners can use stub upstreams or test containers to simulate faults without touching production.

### 12.3. Testing Contracts and Gateway Behavior

A unit test of **`@RestControllerAdvice`** only verifies Spring-generated status/body. Also add:

- **Integration tests:** API calls stub upstream returning valid/invalid/timeout responses; verify code mapping.
- **Gateway tests:** send calls through the actual L7/WAF/CDN path and verify layer-generated error responses.
- **Idempotency tests:** same key, concurrent requests, timeout between commit and response, verifying single business effect.
- **Load tests:** ramp concurrency to observe when the app sheds with 503 vs. when gateways hit mass 504s.
- **Observability tests:** trace a client requestId to backend logs/traces, including cases where origin never received the request.

A **500 returned by backend** and a **500 synthesized by gateway** can look identical on the status line. Tests must verify the **actual emitter and execution path** through reliable logs.

## 13. Real-World Scenario: Cross-Service Checkout Payments

An e-commerce system has these components:

~~~mermaid
flowchart LR
    C["Client"] --> G["API Gateway"]
    G --> O["Orders API / Spring"]
    O --> D[("Order DB")]
    O --> P["Payment Adapter"]
    P --> PSP["Payment Provider"]
    O --> E["Inventory API"]
~~~

A failing checkout can yield several outcomes:

### Scenario A — 500 from Orders API

Orders API received the request yet threw an exception during order state transition. Gateway received a **valid HTTP 500** and forwarded it to the client. App engineers must inspect stack traces and check whether the DB transaction committed. Fixing the exception does not automatically refund an already-captured PSP charge.

### Scenario B — 502 from Gateway

A new Spring release causes backends to drop connections prematurely or fail handshakes. Gateway gets no valid HTTP response and emits **502**. SREs inspect backend targets, TLS, connection resets, rolling deployments, and socket pools before assuming OrderController has a bug.

### Scenario C — 503 from Gateway or Orders

Under overload, all Orders pods fail readiness and the gateway returns **503**. Alternatively, Orders still receives requests yet proactively sheds load with 503. Both give clients 503, yet **remediation differs**: health/readiness/scaling at gateway/cluster vs. admission control/capacity inside the app.

### Scenario D — 504 While Payment May Already Be Captured

Gateway waits 10 seconds for Orders. Orders waits on PSP confirmation; PSP processed the charge yet callbacks/responses arrive slowly, so the gateway returns **504**. If the client retries with a new idempotency key, PSP or Orders could duplicate the charge. Persist a **payment intent**, check status by ID, and reconcile; never conclude from 504 that the charge did not happen.

### 13.1. Representing Uncertain States via API

For async flows, the API can return **202 Accepted** with a tracking resource:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/checkout-requests/chk-78a1
Content-Type: application/json

{
  "requestId": "chk-78a1",
  "status": "PENDING"
}
~~~

The client polls **GET /v1/checkout-requests/chk-78a1** afterward. This is a **deliberate upfront design**, not an automatic fix for every 504. The system must durably store the request ID, reconcile PSP outcomes, and enforce expiration if requests stay pending too long.

### 13.2. Lesson on Business Correctness

**HTTP reflects request handling at one hop; order, inventory, and payment states are separate business states.** A 5xx code can coincide with a completed transaction elsewhere. APIs need transaction IDs, idempotency rules, status lookup endpoints, and compensation workflows when outcomes cannot be confirmed immediately.

## 14. Diagnostic Exercises

Given these facts:

| Case | Investigation Facts | Question |
|---|---|---|
| **A** | Client gets 502; gateway reports TLS handshake failed; Spring has no matching access log | Which layer emitted the response, and what to check first? |
| **B** | Client gets 503 for 4 minutes; all backends fail health checks after rollout | Must Spring have returned the 503? |
| **C** | Client gets 504 after 8 seconds; Spring logs completion at 13 seconds with committed order | Should client re-POST with a new key? |
| **D** | Spring returns valid HTTP 500; gateway logs upstreamStatus=500 and downstreamStatus=500 | Should 500 be rewritten to 502? |
| **E** | Client catalog GET rejected with 429 per user quota while server has free capacity | Why not replace all rejections with 503? |
| **F** | Gateway returns 504 yet origin logs no request; gateway logs connect timeout | Which layer to inspect first? |

Answer each case in four parts: **HTTP response emitter -> likely root cause -> retry risk -> evidence to collect**.

### 14.1. Suggested Solutions

**A:** Gateway emitted 502 because upstream communication failed. Inspect TLS/certs, SNI, port, protocol, target, and route. Lack of Spring logs supports that requests never reached controllers; do not start by debugging repository code.

**B:** 503 could be **synthesized by the gateway** due to zero healthy backends. Check readiness/liveness, rollout, resource pressure, health-check path, and load-balancer events. Roll back deployment or fix broken health criteria if verified faulty.

**C:** Do not mint a new idempotency key for the same operation. Client must check order status or retry with the same idempotency key per contract. 504 describes gateway timeout, not proof the order was not created.

**D:** Upstream returned a valid HTTP 500 and gateway forwarded it; **do not convert to 502**. Root cause still lies in Spring/database, while origin emitted the error response.

**E:** 429 expresses caller-level quota exhaustion, whereas 503 describes global service unavailability. Misusing codes breaks SDK retry logic and skews capacity metrics.

**F:** Gateway failed to connect upstream in time, so check DNS, networking, routing, firewalls, connection pools, and health. Missing origin access logs are a clue; confirm by correlating connection/tracing logs.

### 14.2. Extension Questions

1. If two gateway layers each retry GET twice, how much higher can origin request volume get than expected? Where should a **shared retry budget** live?
2. Why can raising gateway timeout from 10 to 60 seconds **increase** 503/504 errors when a system is overloaded?
3. If upstream returns 503 with Retry-After=30 while the client has 5 seconds left in its total deadline, how should the client behave?
4. Propose a dedicated alert for **PSP captured payment while Orders API returned 504**. Which metric tracks lost revenue or double-charge risk?
5. Can an API return 503 for one temporarily disabled secondary feature while keeping other features running? How does that affect readiness and route-level availability?

## 15. Common Misconceptions

**"500 is a backend bug, 502/504 are DevOps bugs."** Codes reflect response-emitting context, not team ownership. A slow code query causes gateway 504; a bad gateway deploy can cause gateway-emitted 500.

**"502 means upstream returned 500."** Incorrect under standard semantics. A valid HTTP 500 from upstream is a valid error response; 502 describes an invalid upstream response or communication failure mapped by the gateway to Bad Gateway.

**"504 means database timeout."** Not necessarily. 504 is a gateway/proxy timeout waiting on upstream. A DB timeout caught by Spring is mapped by Spring to HTTP per its own contract.

**"503 must always include Retry-After."** Not required. Include Retry-After when the server can estimate retry timing; if unknown, 503 without the header is valid.

**"On 5xx, retrying POST is safe."** False. The server may have executed part or all of the side effects. POST needs an idempotency contract and reconciliation before retrying.

**"Just raise timeouts to eliminate 504s."** Holding connections longer exhausts resources faster. Measure why things are slow—queues, DB, external APIs—and budget deadlines cleanly.

**"Every 5xx comes from Spring."** CDNs, gateways, or proxies can emit them before requests reach the app. Uniform Problem Details requires configuring edge layers too.

**"If the app returns 200, business work definitely succeeded."** Not always, especially in async workflows. Inspect order/PSP state and resource contracts; never return 200 success for unconfirmed operations unless explicitly designed that way.

## 16. Design and Operations Checklist

- [ ] Distinguish all four codes: 500 unexpected, 502 invalid upstream response, 503 unavailable, 504 gateway upstream timeout.
- [ ] Know **which hop emits responses** and log both client-facing and upstream statuses cleanly.
- [ ] Do not blindly rewrite valid upstream HTTP 500s into 502.
- [ ] API uses accurate 4xx/5xx error codes, safe Problem Details, and request/trace IDs.
- [ ] Define timeout budgets across client, gateway, origin, and dependencies; test actual timeouts.
- [ ] Provide Retry-After when grounded, and implement bounded retries with backoff, jitter, and max attempts.
- [ ] Write POST/PATCH operations have idempotency or reconciliation when outcomes are uncertain.
- [ ] Circuit breakers, admission control, bounded queues, and load shedding are tuned to SLOs.
- [ ] Health/readiness and draining do not inadvertently remove all backends from load balancing.
- [ ] Dashboards break down by route, status, response emitter, upstream health, latency, and business impact.
- [ ] Tested origin 500, gateway 502, both 503 types, gateway 504, and post-timeout payment failures.
- [ ] Clear on-call ownership, runbooks, responsibilities, and recovery verification criteria.

## 17. Standards Reference

- **RFC 9110 — HTTP Semantics, §15.6**: defines the 5xx class and 500/502/503/504; https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 9110 — Retry-After**: semantics of retry-delay header; https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after
- **RFC 9457 — Problem Details for HTTP APIs**: machine-readable error representation; https://www.rfc-editor.org/rfc/rfc9457.html
- **RFC 9111 — HTTP Caching**: caching policies and status interactions; https://www.rfc-editor.org/rfc/rfc9111.html
- **Spring Framework — Error Responses / ProblemDetail**: Spring MVC programming docs; https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html

**Core principle:** a 5xx code indicates an **error condition at the component returning the HTTP response**, while the root cause may lie deeper in the stack. Correlate per-hop logs/traces before changing code, enforce budgeted timeouts and retries, and always treat write outcomes after a **504** as **unknown until reconciled**. That is the foundation for REST APIs that both follow standards and protect business data.
