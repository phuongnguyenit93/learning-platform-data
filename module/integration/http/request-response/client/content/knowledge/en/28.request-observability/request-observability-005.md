# Distinguishing a Business Operation from Underlying Retry Attempts

## 1. Opening Incident: 90% of Price Lookups Succeed, Yet the HTTP Dashboard Reports 64%

An integration application calls a partner catalog service to look up prices before creating an order. The system processes **100 business operations** of `lookupPrice`. The retry policy allows up to three **HTTP attempts** on transient errors.

Suppose there are three outcome groups:

| Operation group | Operations | HTTP attempts | Business outcome |
|---|---:|---|---|
| Succeeded immediately | 70 | One per operation: `200` | 70 succeeded |
| Transient failure, succeeded on retry | 20 | `503 → 200` | 20 succeeded |
| Exhausted retry budget | 10 | `503 → 503 → 503` | 10 failed |
| **Total** | **100** | **140 HTTP attempts** | **90 succeeded, 10 failed** |

Looking at the dashboard at the **HTTP attempt layer**: 90 `200` responses and 50 `503` responses give an HTTP attempt success rate of only `90/140 ≈ 64.3%`. Looking at the **business operation layer**: 90 out of 100 `lookupPrice` calls returned a valid result, i.e., **90% success**. Both numbers can be accurate, yet they answer **two different questions**.

Measuring at the wrong layer leads to three pitfalls: false alarms from counting one operation multiple times; masking flaky upstream behavior by watching only final outcomes; and cranking up retries infinitely to keep business success high while overloading the partner.

This lesson belongs to the **Request Observability** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, aimed at designing reliable HTTP clients from URIs, headers, methods, responses, and authentication to timeouts, retries, connection management, and abnormal network testing with JDK `HttpClient` and Spring `RestClient`/`WebClient`. The direct topic here is **distinguishing a business operation from underlying retry attempts** to measure reliability and load impact accurately.

### Learning Outcomes

After studying this lesson, you can:

1. Clearly define `logical operation`, `attempt`, `wire request`, `retry`, `resend`, `redirect`, and `cache hit`.
2. Accurately compute success rate, retry rate, attempts per operation, retry amplification, latency, and error budget at the **right layer**.
3. Trace a single operation across multiple outbound HTTP attempts without emitting duplicate “HTTP client logical spans” that violate semantic conventions.
4. Configure Spring `RestClient`/`WebClient` Micrometer Observation and explicitly measure **business operations** separately.
5. Recognize attempts hidden by Resilience4j, Reactor retry operators, Apache HttpClient, OkHttp, JDK transport, or proxies.
6. Design budgets, deadlines, backoff, `Retry-After`, idempotency, and cancellation without distorting telemetry.
7. Decide which data is permitted in metrics/traces/logs without leaking tokens, raw IDs, or exploding cardinality.
8. Build HTTP stub tests checking logical calls, HTTP attempts, final outcomes, and spans after retries.

**Example scope:** Java 17, Spring Framework 6.2 / Boot 3.x, Micrometer Observation/Tracing, Project Reactor 3.x, Resilience4j 2.x where chosen, Apache HttpClient 5.x, OkHttp 4.x/5.x. Measurement APIs and semantic conventions can vary across versions; verify exact runtime dependencies and instrumentations in use. Addresses like `example.invalid` are illustrative only, not real services.

## 2. Each Layer Has a Different Unit of Counting

| Name | Unit | Starts / ends when | Example |
|---|---|---|---|
| **Business operation** | One business-meaningful request | Adapter receives command until final result/error/cancel | `lookupPrice(productId)` |
| **Logical client call** | One call to the HTTP facade API | Calling `RestClient.get...` or one `WebClient` subscription depending on instrumentation | `GET /prices/{id}` |
| **Retry execution** | One policy invocation managing 1..N attempts | First attempt until success or retry exit condition | Resilience4j `Retry` |
| **Retry attempt** | One re-execution of the decorated action | Each supplier/publisher execution or subscription | 1/2/3 |
| **HTTP exchange** | One request and response/exception per client instrumentation | May measure headers or body depending on transport | `GET→503` |
| **Wire request** | One request actually sent onto the network/peer | Recorded when transport transmits; may not reach origin | HTTP/2 stream |
| **Origin request** | One request actually reaching the origin server | Beyond proxies/CDN/network middleboxes | CDN miss hitting origin |
| **TCP connection** | One connection/HTTP/2 transport | Connect → close/reuse | N requests sharing one connection |
| **Trace** | Causal graph across spans | Subject to sampling/propagation | One inbound request causing 3 HTTP attempts |
| **Cache hit** | Serving a stored representation | May emit zero wire requests | OkHttp disk HTTP cache |
| **Queue wait** | Waiting for permit/bulkhead/pool | Before issuing attempt or before socket | Pool acquire 200ms |

**One code-level request does not equal one packet, connection, or origin call.** An HTTP client may follow redirects, re-authenticate, revalidate caches, or auto-retry connections. Intermediaries can also retry requests invisibly to the caller.

### 2.1. Metric Names Should Reflect Their Unit

A system can define **application-specific metrics** such as:

- `integration.operation.total` — **once per final outcome**.
- `integration.operation.duration` — timer for the **entire operation**, including attempts and backoff within scope.
- `integration.http.attempts.total` — **once per attempt observed at the defined layer**.
- `integration.retry.scheduled.total` — when policy decides to schedule a retry (excluding first attempt).
- `integration.retry.exhausted.total` — when policy exhausts quota and the operation fails finally.
- `integration.http.network.requests.total` — when a true network hook exists, not just facade calls.
- `integration.operation.inflight` — open operations gauge.
- `integration.http.attempt.inflight` — active attempts gauge.

These are **suggested names**, not metrics auto-published by Java/Spring. Throughout this lesson, always state which layer is counted; never assume Spring's `http.client.requests` equals wire-level network attempts on every HTTP backend.

## 3. Three-Layer Diagram: Operation → Retry Policy → Outbound Exchanges

```mermaid
flowchart TD
    A["Business caller: lookupPrice"] --> B["Operation boundary: auth + final outcome + duration"]
    B --> C["Retry policy: eligibility, max attempts, backoff, deadline"]
    C --> D["Attempt 1: GET -> 503"]
    C --> E["Attempt 2: GET -> 503"]
    C --> F["Attempt 3: GET -> 200"]
    D --> G["HTTP client observation / transport"]
    E --> G
    F --> G
    G --> H["DNS / pool / TLS / proxy / network"]
    I["Operation metric: one final success"] -.-> B
    J["Retry metric: two retries"] -.-> C
    K["Attempt metric: three exchanges"] -.-> G
```

For an operation succeeding on the third attempt:

```text
logical operation:   1
retry-policy calls:  1
attempts observed:   3
scheduled retries:   2
final business result: SUCCESS
intermediate HTTP:   503, 503
final HTTP:          200
connection creations: 0..3 (reused / already pooled)
origin requests:     0..3+ (proxy/cache behavior)
```

Connection and origin request counts **cannot be inferred directly** from attempt count when pooling, redirects, proxies, or caches are involved. Never claim “3 attempts = 3 TCP connections”.

## 4. Attempt Outcome Differs from Operation Outcome

An HTTP attempt returning `503` is a **failed attempt**, yet if a subsequent retry returns `200` with a valid body, the operation can still be `SUCCESS`.

Conversely, an HTTP attempt returning `200` is not necessarily a business success:

- Body fails to parse because the partner schema changed.
- JSON contains `{"success":false,"errorCode":"PAYMENT_REJECTED"}`.
- `202` response only accepts async processing, without confirming completion.
- Body belongs to the wrong tenant or invalid data version.
- HTTP `204` when the operation strictly requires a generated ID.
- The operation must persist to DB after the response, and the DB commit fails.

**An HTTP status cannot replace a domain outcome.** The gateway/adapter knows when an operation succeeds; the low-level HTTP client only knows the state of a single exchange.

### 4.1. Implementable Final Outcome Convention

| Operation outcome | Description |
|---|---|
| `success` | Returned valid business-contract result |
| `business_rejected` | Command processed and validly rejected by domain rules; distinct from infra outage |
| `not_found` | Resource absent per contract; may be an expected result |
| `failed_dependency` | Exhausted attempts or hit a non-retryable dependency error |
| `failed_validation` | Unable to read or validate payload |
| `timed_out` | Total deadline expired before operation produced a result |
| `cancelled` | Caller aborted operation (does not automatically mean error or rollback) |
| `unknown_outcome` | Unknown whether remote side effect committed |
| `blocked_policy` | Rejected by bulkhead/circuit/destination policy before network |

This is a **suggested classification**; depending on SLO, `not_found` or `business_rejected` may count as expected/“successful” for reliability. Never lump everything into `500` just to simplify charting.

### 4.2. Business Operation Success Rate

With `N_ops` SLO-eligible final operations and `N_success` ending in outcomes defined as successful:

\[
S_\mathrm{operation} = \frac{N_\mathrm{success}}{N_\mathrm{ops}}.
\]

Never use `N_http_2xx / N_http_attempts` as a business SLO when an operation can issue multiple HTTP calls.

## 5. Which Metrics Should Count Transient Failures?

Observability aims to answer **simultaneously**:

1. Are users and business flows being served?
2. How badly are partners and the network misbehaving?
3. Is the retry policy healing errors or amplifying load?

| Question | Appropriate metric | Unit |
|---|---|---|
| What % of customers succeed? | Final operation success ratio | Operations |
| How many 5xxs is the partner returning? | HTTP attempts by status | Exchanges |
| How many operations needed retries? | Retry incidence / operations with retries | Operations |
| How many extra calls did retries generate? | Scheduled/executed retry count | Extra attempts |
| Are retries rescuing operations? | Recovered operations / retried operations | Operations |
| How many fail after retries? | Exhausted operations | Operations |
| Are proxies/CDNs reducing origin calls? | Peer/origin logs + cache hits | Requests |
| What p95 do users experience? | End-to-end operation duration | Operations |
| Is the delay in connect or response? | Transport phase timers | Phases |
| Are we overloaded? | In-flight, queues, pool acquire, 429, concurrency | Concurrency / counts |

Rising attempt errors while operation failures stay flat can be a valuable **early warning**. Conversely, watching only final success hides that the system is burning through its retry budget and nearing collapse.

## 6. Clean Math: Retry Amplification and Recovery Effectiveness

Notation:
- `O`: logical operations started/completed in the defined measurement window.
- `A`: HTTP attempts actually counted at the **measurement layer under consideration**.
- `R`: retry attempts after the first attempt.
- `T`: operations that experienced at least one retry.
- `Q`: operations that retried and recovered successfully.
- `E`: operations that exhausted retries and failed.

If **every operation executes at least one attempt, with zero redirects/cache hits/internal resends, and every attempt is instrumented**, then:

\[
A = O + R,\qquad \text{amplification} = \frac{A}{O}.
\]

In the 100-operation, 140-HTTP-exchange example:
- `A/O = 1.4` attempts/operation.
- `R = 140 - 100 = 40` retry attempts.
- `T = 20+10 = 30` retried operations; retry incidence = `30%`.
- `Q=20` recovered operations; rescue rate among retried operations = `20/30 ≈ 66.7%`.
- `E=10` ultimately failed.
- `90/100 = 90%` business success.
- `90/140 ≈ 64.3%` HTTP-attempt success.

**Do not compute `R=A−O` when zero-attempt short circuits exist** (cache hits, open circuit breakers), across incomplete in-flight window boundaries, transport resends, redirects, or mismatched instrumentation scopes. In practice, record `executedRetries` and `attempts` directly, treating `A≈O+R` only as a sanity check when its assumptions hold.

### 6.1. Distinguishing `retry scheduled` from `retry executed`

A policy can emit “wait 5 seconds then retry”, yet the caller cancels after 2 seconds. The retry was **scheduled** but **never sent** an HTTP attempt. Counting `onRetry` events as `network_requests` overcounts. Separate:
- `retry_scheduled` when decided.
- `retry_executed` at the start of the subsequent attempt.
- `http_network_requests` when transport actually transmits.
- `operation_cancelled` when caller cancels.

### 6.2. An Operation Can Have 0 Network Attempts

Examples include an OPEN CircuitBreaker before connect or an app-layer cache hit. A business operation might return a successful fallback without issuing HTTP, or fail fast with a policy-rejection error. Never put these under `HTTP 503 attempts`; tag `blocked_policy` or `cache_hit` at the operation layer.

## 7. Latency: Summing Attempt Durations Is Not Enough

Consider an operation with three attempts:

```text
t=0ms        operation start
t=0..120     attempt 1 (503)
t=120..320   retry backoff 200ms
t=320..700   attempt 2 (503)
t=700..1200  retry backoff 500ms
t=1200..1500 attempt 3 (200)
t=1500..1550 decode/validate DTO
t=1550       operation success
```

Then:
- Attempt durations = `120ms, 380ms, 300ms`.
- Backoff time = `700ms`.
- Decode/validation = `50ms`.
- **Operation duration = 1,550ms**.
- Average attempt = `800/3 ≈ 267ms`, which **does not** represent perceived latency.

```mermaid
gantt
    title One operation with network, backoff, and decode
    dateFormat X
    axisFormat %L ms
    section Operation
    HTTP attempt 1        :a1, 0, 120
    Backoff 1             :b1, 120, 320
    HTTP attempt 2        :a2, 320, 700
    Backoff 2             :b2, 700, 1200
    HTTP attempt 3        :a3, 1200, 1500
    Decode/validate       :d1, 1500, 1550
```

Mermaid Gantt numeric timestamps may require renderer tuning depending on the Markdown processor; the text timeline above is the primary explanation.

### 7.1. Operation Time Has Additional Components

\[
T_\mathrm{operation}
= T_\mathrm{queue}
+ \sum_i T_{\mathrm{attempt},i}
+ \sum_j T_{\mathrm{backoff},j}
+ T_\mathrm{transform}
+ T_\mathrm{persistence}
+ T_\mathrm{other}.
\]

This formula models a **sequential** flow: with parallel fan-out, end-to-end duration **does not** equal the sum of branch durations, but follows the critical path. When an operation calls three services concurrently and merges results, never sum child span durations to derive total latency.

### 7.2. Histograms and Percentiles Must Measure at the Right Layer

- p95 of `http.client.requests` reflects the distribution of **instrumented HTTP client exchanges**.
- p95 of `integration.operation.duration` reflects the **business operation** including retries/backoff/validation.
- p95 **cannot** be obtained by averaging individual attempt p95s, and percentiles cannot be directly added or subtracted.
- A retry policy can improve business success while degrading operation p95/p99 latency. SLOs must monitor **both success and latency**.

## 8. “Retries” Can Happen at Multiple Hidden Layers

An operation can traverse:

```mermaid
flowchart TD
    A["Application operation"] --> B["Resilience4j / Reactor Retry"]
    B --> C["RestClient / WebClient exchange"]
    C --> D["HTTP library automatic retry / redirect / auth challenge"]
    D --> E["Client HTTP cache or proxy"]
    E --> F["Service mesh / gateway retry"]
    F --> G["Origin"]
```

The numbers:
- Application sees `1 logical operation`.
- Resilience4j sees `1 decorated call` with, say, `3 supplier invocations`.
- The HTTP backend may follow a redirect and send `2 network exchanges` per invocation.
- An egress proxy may retry the origin twice for one client request.
- The origin may receive more calls than the “attempts” counted by the application.

If two independent retry layers each allow up to **3 attempts**, the simple worst case is **3 × 3 = 9** network requests for one logical operation (barring short-circuits), even before proxies or redirects. That is why you must inventory retries across every layer and disable or bound redundant policies.

### 8.1. “HTTP Client Call” and “Wire Attempt” Are Not Always 1:1

- OkHttp application interceptors normally run once per high-level Call, while network interceptors run per network exchange.
- Apache HttpClient protocol hooks can fire differently from exec-chain hooks during retries/redirects.
- Spring Observation is scoped to the **HTTP client exchange** abstraction; it does not guarantee every hidden socket-level resend is recorded separately.
- JDK `HttpClient` can have transport-specific retry/redirect behavior, and lacks generic Spring-style builder interceptors.
- Cache hits may emit zero network exchanges while still returning a response to the caller.

When dashboards require **physical attempts**, add matching transport/network instrumentation and cross-check with HTTP stub, proxy, and origin logs.

## 9. Retry Budgets: A Single Request Must Not Multiply Unboundedly

There are three distinct bounds:

1. **Maximum attempts**: e.g., up to three total attempts including the initial call.
2. **Total duration**: e.g., a 2.5-second operation deadline including backoff.
3. **Upstream load/cost**: e.g., a partner allows only 200 outbound attempts/s and concurrency 40.

A policy with `maxAttempts=3` does not guarantee three executions: if the first attempt succeeds, it stops; if the caller cancels or the deadline expires, it stops; if the error is non-retryable, it stops; if quota/circuit refuses, it fails or short-circuits.

### 9.1. `maxAttempts` vs. `maxRetries` Across Libraries

- **Resilience4j Retry `maxAttempts(3)`:** normally includes **the initial call** plus up to 2 retries.
- **Reactor `Retry.backoff(2, ...)`:** count of **additional retries**, yielding up to 3 total subscriptions/attempts when eligible.
- **Transport retry strategies:** have their own conventions around execution counts, idempotency, and exception classes.
- **Feign/OpenFeign:** retry defaults/configs can differ from Spring Cloud OpenFeign; never guess solely from interface names.

To avoid off-by-one bugs, always write a test returning “503, 503, 503” and assert the **exact** request count at the HTTP stub.

### 9.2. Traffic-Based Retry Budgets

If 1,000 logical operations/s have an average amplification of 1.4, that layer generates ~**1,400 attempt invocations/s**. A partner capped at 1,100 requests/s will return more 429s, triggering a feedback loop:

```text
partner slow → more retries → higher attempt QPS
             → more queuing/429 → more retries
```

You need rate limiting on **actual attempts**, adaptive concurrency, jitter, and error/latency budgets. Never raise attempts unconditionally when a partner is overloaded.

## 10. Safe Retries: Timing Out Does Not Mean the Request Had No Side Effect

For a catalog HTTP GET (safe/idempotent per contract), retrying after `503` is usually acceptable. For `POST /orders`, a timeout can happen **after the server created the order**, before the client received the response.

```mermaid
sequenceDiagram
    participant B as Business
    participant C as Client retry policy
    participant P as Partner API
    B->>C: createOrder(opId=order-42)
    C->>P: POST /orders Idempotency-Key=order-42
    Note over P: Partner commits order
    P--xC: Response lost / read timeout
    Note over C: Outcome UNKNOWN
    C->>P: Retry SAME key + replayable body
    P-->>C: Prior result / deduplicated receipt
    C-->>B: One business order result
```

If the partner **does not** enforce idempotency keys or lookup-by-business-ID, retrying can create two orders. An interceptor generating a fresh UUID per attempt completely defeats deduplication.

**Three outcomes to distinguish:**
- `HTTP attempt failed`: the client did not receive a complete response.
- `Business operation unknown_outcome`: the remote side effect may already have committed.
- `Business operation failed`: confirmed per contract that the operation did not complete.

Never report “order failed, safe to retry” merely because a request timed out, without reconciliation or idempotency.

### 10.1. Idempotency Key Differs from Trace ID and Attempt ID

| ID | Preserved across retries? | Bound to what? |
|---|---|---|
| `business operation ID` | **Yes** | One business intent |
| `Idempotency-Key` | **Yes** | One logical side effect deduplicated by the partner |
| `trace ID` | Usually **yes** within the same distributed trace when parent context exists | Causal relationship |
| `operation span ID` | One span for the logical business operation | Business boundary |
| `HTTP client span ID` | **Different per attempt span** | One attempt/exchange |
| `HTTP attempt ID` | May differ per attempt | Network debugging |
| `request server ID` | Issued per request by the partner | Server exchange |
| `retry ordinal` | 0, 1, 2… by convention | Attempt order, not globally unique |

Never put raw idempotency keys containing PII or order numbers into metric labels; only include them in protected audit stores if genuinely required with redaction and retention controls.

## 11. HTTP 429, 503, and `Retry-After`: Short-Term Status Is Not Final Outcome

A `429 Too Many Requests` may include `Retry-After` as **delay seconds** or an **HTTP-date**. `503 Service Unavailable` can also return `Retry-After` per HTTP semantics.

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/problem+json
```

The HTTP layer should record:
- Attempt status `429`.
- Partner and approved endpoint.
- Bounded `Retry-After` delay bucket if permitted, never raw untrusted high-cardinality headers.
- Attempt duration.
- Properly consumed/released error body.

The retry layer decides:
- Is this operation permitted to retry?
- Does remaining deadline allow ≥ 2s?
- Do RateLimiter/bulkhead still have capacity?
- Have total attempts hit the budget?
- Is the request body replayable?
- How does the partner scope 429 quotas (per user, tenant, or client registration)?

The operation layer records **one final outcome**, regardless of one or more preceding 429s.

### 11.1. Do Not Mark a Scheduled Retry as a Network Request

When `Retry-After` requests a 30-second wait while the caller deadline has only 5 seconds left, policy may abort the retry. The operation metric records `timed_out`/`failed_dependency`, retry scheduled/executed may be **0** depending on decision timing, and first HTTP attempt is 1. Never “pre-count” a second attempt just upon reading `Retry-After`.

### 11.2. 401, 403, 409, 422 Are Not Default Transient Network Failures

- `401` may require token refresh; if permitted, retry within strict bounds and for the same user identity.
- `403` is usually an authorization/scope issue; do not retry blindly.
- `409/412` typically require reconciliation or optimistic concurrency logic.
- `422` is usually a persistent validation error.
- `404` on a catalog lookup may be an expected not-found; on another API it may indicate misconfiguration.

Retry classification belongs to the **API contract**, not just the status code class.

## 12. Traces: Causal Graph Rather Than Counting Spans as KPIs

An inbound `POST /checkout` request may invoke gateway `lookupPrice`, retrying across three HTTP attempts:

```text
Trace T1
  HTTP SERVER POST /checkout               (server span)
    INTERNAL partner.catalog.lookup_price    (business operation span)
      HTTP CLIENT GET /prices/{id} #1 503    (client span)
      HTTP CLIENT GET /prices/{id} #2 503    (client span, resend_count=1)
      HTTP CLIENT GET /prices/{id} #3 200    (client span, resend_count=2)
```

**Important for OpenTelemetry:** HTTP semantic conventions favor emitting **one HTTP CLIENT span per wire send**, using `http.request.resend_count` on resends (covering redirects and auth retries per spec), and **not simultaneously emitting an encompassing “HTTP client logical span”** overlapping the attempt spans. **A business `SpanKind.INTERNAL` span is valid by design** when it genuinely represents a business operation distinct from “logical HTTP client request”.

### 12.1. When Instrumentation Only Sees the High-Level Call

If the transport does not expose per-wire-attempt hooks, OTel allows a single high-level HTTP client span. **Never fabricate** per-attempt spans without evidence that each span actually measures one send. When a backend performs hidden auto-retries or redirects, the trace may show one client span while the origin logs multiple server spans. Document instrumentation limits and cross-check transport events or server logs when investigating.

### 12.2. Span Status vs. Final Business Status

- A `503` attempt may mark its HTTP client span as `Error`.
- The final operation can be `success` if a later attempt succeeds; the internal operation span can stay `OK` or unset per instrumentation policy.
- A `404` need not be an error at the business layer when looking up an optional resource.
- Caller cancellation is not automatically a dependency error; OTel recommends not marking intentional cancellation as an HTTP client span error when known.
- Status `200` with a JSON mapping exception can still produce a business operation error.

**Never divide “Error spans / total spans” to get the business operation failure rate.** One operation often produces multiple spans, sampling drops traces, and span hierarchies do not match the logical denominator.

## 13. OpenTelemetry HTTP Spans: Per-Send and `resend_count`

Under OpenTelemetry HTTP semantic conventions, an HTTP client span should represent **a single request send over the wire** when instrumentation supports it. `http.request.resend_count` records how many times the request was resent since the initial send, typically:

| HTTP send within the same logical client request | `resend_count` |
|---|---:|
| Initial send | Absent or 0 per implementation/spec |
| First resend | 1 |
| Second resend | 2 |

**Do not** mistake `http.request.resend_count` for the count of retried operations, and **do not** assume every HTTP client instrumentation already emits this attribute fully. Resend semantics can include **redirects and authorization retries**, not only resilience-layer retries. OpenTelemetry also documents cases where an HTTP client can only emit one high-level client span; check actual span relationships against your exact library version.

### 13.1. Three Reasonable Trace Shapes

**A — Manual operation span + per-attempt HTTP spans:**

```text
SERVER POST /checkout
└── INTERNAL partner.catalog.lookup
    ├── CLIENT GET /prices 503
    ├── CLIENT GET /prices 503
    └── CLIENT GET /prices 200
```

**B — Manual operation span + one abstraction-layer client span:**

```text
SERVER POST /checkout
└── INTERNAL partner.catalog.lookup
    └── CLIENT GET /prices 200  (HTTP library did hidden retries)
```

In B, a single `200` client span **does not prove** zero resends occurred underneath.

**C — No parent transaction trace (scheduled background job):**

```text
INTERNAL partner.catalog.lookup (new root trace)
├── CLIENT GET /prices 503
└── CLIENT GET /prices 200
```

A scheduled job can start an explicit root business span and propagate context across the retry chain; never fabricate an inbound SERVER span when there is no HTTP caller.

### 13.2. Span Status Is Not an SLO Counter

An HTTP 503 span marks that specific HTTP attempt as failed. If the client returns 200 on retry, the operation span can succeed. If an operation has 10 spans and one is sampled out, the ratio of error spans does not reflect the failure rate of business operations. **SLOs must come from operation-level metrics with explicit denominators**; traces primarily serve causal diagnostics.

### 13.3. Be Careful During Semconv Migration

OpenTelemetry evolved several names:
- `http.method` → `http.request.method`.
- `http.status_code` → `http.response.status_code`.
- `http.client.duration` → `http.client.request.duration`, units changing from milliseconds to seconds.

Some instrumentations provide `OTEL_SEMCONV_STABILITY_OPT_IN` and may emit old, new, or duplicated semconv during transition. **Do not** rewrite dashboards blindly just after reading new docs; verify exporter, collector, and runtime versions, and prevent double counting when both old and new metrics are emitted.

## 14. Micrometer Observation in Spring HTTP Clients

Spring Framework 6.2 supports `ObservationRegistry` to emit observations named **`http.client.requests`** for `RestTemplate`, `RestClient`, and `WebClient`. Spring documentation notes that HTTP client exchange observations cover the request/response exchange, potentially including body deserialization.

In Spring Boot, Boot-configured `RestClient.Builder` and `WebClient.Builder` may already have the registry/handlers attached; if you manually call `RestClient.builder()`/`WebClient.builder()` outside auto-configuration, verify registry attachment.

**Configuration pattern** (when the app provides `ObservationRegistry`):

```java
@Configuration(proxyBeanMethods = false)
class PartnerHttpObservabilityConfig {

    @Bean
    RestClient priceRestClient(
            RestClient.Builder builder,
            ObservationRegistry observations) {

        return builder.clone()
            .baseUrl(
                "https://prices.partner.example.invalid")
            .observationRegistry(observations)
            .build();
    }

    @Bean
    WebClient orderWebClient(
            WebClient.Builder builder,
            ObservationRegistry observations) {

        return builder.clone()
            .baseUrl(
                "https://orders.partner.example.invalid")
            .observationRegistry(observations)
            .build();
    }
}
```

In real systems, TLS, OAuth2, pooling, proxies, redirect policies, and timeouts remain mandatory. `ObservationRegistry` **does not** make a client more secure, nor does it automatically create a business-level operation metric.

### 14.1. `ObservationRegistry` Is Not `MeterRegistry`

`ObservationRegistry` manages observation lifecycles; `MeterRegistry` manages metrics. Observations require registered handlers (such as Micrometer metrics/tracing handlers) to record timers/spans. With properly configured Spring Boot Actuator/Tracing, handlers are usually provided by Boot. If you call `ObservationRegistry.create()` inside a unit test without adding handlers, starting/stopping observations **produces zero metrics**.

### 14.2. HTTP Client Low-Cardinality Tags

Per Spring Framework 6.2 reference, HTTP client observations typically include:
- `method`.
- `uri` as request URI template (or fallback).
- `client.name`.
- `status` (or `IO_ERROR`/`CLIENT_ERROR` when no status exists).
- `outcome`.
- `error` class (depending on instrumentation).

`http.url` is a **high-cardinality context**; absolute URLs can contain queries or signed tokens. **Never** copy high-cardinality values to Prometheus tags or logs. Keep URI templates like `/v1/prices/{id}`, never `/v1/prices/12345?token=...`.

### 14.3. Spring Metrics Are Not Custom Business Metrics

`http.client.requests` reports **outbound HTTP exchanges** per Spring client instrumentation. Your `integration.operation.duration` reports the whole operation including attempts, backoff, app validation, fallback, and final outcome.

Never reuse the name `http.client.requests` for an application operation timer, as semantic mismatch breaks dashboards and creates conflicting series.

## 15. Micrometer Timer for a Synchronous Business Operation

Create one `Timer.Sample` **once** before retrying and stop it **once** when the operation completes. Example using Spring Boot-managed `MeterRegistry`:

```java
public final class OperationMetrics {
    private final MeterRegistry registry;

    public OperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T record(
            String partner,
            String operation,
            Supplier<T> work) {

        // partner/operation MUST come from a fixed allowlist.
        Timer.Sample sample = Timer.start(registry);
        String outcome = "failed_dependency";

        try {
            T result = work.get();
            outcome = "success";
            return result;

        } catch (PartnerBusinessException ex) {
            outcome = "business_rejected";
            throw ex;

        } catch (RuntimeException ex) {
            outcome = "failed_dependency";
            throw ex;

        } finally {
            sample.stop(
                Timer.builder("integration.operation.duration")
                    .description("Whole logical operation duration")
                    .tag("partner", partner)
                    .tag("operation", operation)
                    .tag("outcome", outcome)
                    .register(registry));

            Counter.builder("integration.operation.total")
                .tag("partner", partner)
                .tag("operation", operation)
                .tag("outcome", outcome)
                .register(registry)
                .increment();
        }
    }
}
```

`PartnerBusinessException` is an application-defined exception class. This is a **synchronous happy/error sample**; it does not yet handle checked exceptions, `Error`, cancellation, typed timeouts/unknown-outcomes, or caller disconnects fully. Production requires a reviewed typed/closed-enum classifier and an explicit decision on whether metrics include domain validation/persistence.

### 15.1. One `Timer.Sample` Wrapping the Entire Retry

Wrong:

```java
return retry.executeSupplier(() ->
    metrics.record("catalog", "read_product", callHttp));
// -> records one 'operation' per attempt because the wrapper is inside retry.
```

Better:

```java
return metrics.record("catalog", "read_product",
    () -> retry.executeSupplier(callHttp));
// -> records one logical operation; retries happen inside.
```

`retry` and `callHttp` are application objects/suppliers. Verify actual decorator ordering when using Spring AOP `@Retry`, Resilience4j aspects, and annotations; **proxy advice order determines scope**. `@Timed` on a retried method can fire per attempt if advice ordering runs inside retry; test the metric count.

### 15.2. Do Not Count Operation Success Before Decoding

If `callHttp` only returns `ClientHttpResponse`/`ClientResponse`, `metrics.record` can stop when headers arrive before parsing the body. For an SLO up to a usable `ProductDto`, wrap **the method/gateway** returning the validated domain value, not just `execution.execute`.

### 15.3. Counters and Timers Do Not Replace Each Other

`Timer` already tracks count and total time, while a `Counter` provides a convenient outcome breakdown. If both measure the operation, **never add `Timer.count + Counter.count`**; those are two measurements of the same events. Pick one source of truth for SLOs and align dashboards/rules to it.

## 16. `RestClient` + Resilience4j: One Operation, Up to Three Attempts

Example of a price GET eligible for transient retries; body returns DTO after `retrieve`. Spring `RestClient` applies default status handling for 4xx/5xx; check exception classification for your version.

```java
RetryConfig retryConfig = RetryConfig.custom()
    .maxAttempts(3) // 1 initial + max 2 retries.
    .waitDuration(Duration.ofMillis(200))
    .retryExceptions(
        HttpServerErrorException.class,
        ResourceAccessException.class)
    .build();

Retry catalogRetry =
    Retry.of("catalog.read_price", retryConfig);

Supplier<PriceDto> oneHttpAttempt =
    () -> priceRestClient.get()
        .uri("/v1/prices/{productId}", productId)
        .retrieve()
        .body(PriceDto.class);

Supplier<PriceDto> withRetry =
    Retry.decorateSupplier(
        catalogRetry, oneHttpAttempt);

PriceDto result = operationMetrics.record(
    "catalog",
    "read_price",
    withRetry);
```

`PriceDto`, `productId`, `priceRestClient`, and `operationMetrics` are application components. `ResourceAccessException` typically wraps I/O/timeouts in Spring's blocking client; `HttpServerErrorException` represents 5xx. **Never blindly retry all 5xx/IOExceptions** in production: consider restricting to 502/503/504, `Retry-After`, deadlines, partner quotas, body replayability, and idempotency. For catalog GETs this is typically valid; for payment POSTs it is dangerous.

### 16.1. Expected Measurement Table

If the mock server returns `503, 503, 200`:

| Measurement | Expected value |
|---|---:|
| `integration.operation.total{outcome=success}` | +1 |
| `integration.operation.duration` sample count | +1 |
| `http.client.requests` if Spring observation records per facade exchange | +3 |
| Actual retry attempts | 3 |
| Retry executions after initial attempt | 2 |
| `Retry` invocation succeeding after retry | +1 in corresponding category |
| Final business result | Valid `PriceDto` |

When the HTTP backend or proxy adds hidden retries, **wire HTTP request count may differ from 3**. Verify against an HTTP stub.

### 16.2. Resilience4j `maxAttempts` and Exception Mapping

`maxAttempts(3)` includes the initial call; never label dashboards “3 retries” when at most 2 retries occur. Listing `HttpServerErrorException` retries every 5xx default exception, whereas 429 is `HttpClientErrorException.TooManyRequests` and **is excluded** in this snippet. To retry 429, add an explicit classifier and honor `Retry-After` per business contract.

### 16.3. Avoid Retries at Both Transport and Service Layers

If Apache HttpClient auto-retries `IOException` inside the request factory while Resilience4j also retries, three supplier invocations can send more than three wire requests. Audit transport retry strategies and knobs, not just `@Retry` annotations.

## 17. Resilience4j Metrics and Events Differ from HTTP Attempt Counts

Resilience4j `Retry` exposes statistical outcome categories such as:

- Successful calls without retry attempt.
- Successful calls after one or more retry attempts.
- Failed calls without retry attempt.
- Failed calls after all applicable retries.

When `resilience4j-micrometer` is enabled and `TaggedRetryMetrics` is bound, metrics typically export as `resilience4j.retry.calls` tagged with `name` and `kind`. Per current Resilience4j docs, `kind` values look like `successful.with.retry`, `successful.without.retry`, `failed.with.retry`, `failed.without.retry`; **older releases or Prometheus conversions may format separators differently**. Check the actual metrics endpoint on your deployed version.

### 17.1. Category “Successful with Retry” Is Not “2 Extra Requests”

If one Retry call tries 3 times and succeeds, it counts as **one** `successful.with.retry` call, even though the operation sent **two extra attempts**. Therefore:
- Use Retry library metrics to inspect *retry invocation outcomes*.
- Use HTTP attempt metrics to inspect actual traffic.
- Use operation metrics to inspect final business SLOs.

**Never sum** `successful.with.retry` as network attempts to report downstream QPS.

### 17.2. What Signal Is the Retry Event `onRetry`?

`retry.getEventPublisher().onRetry(event -> ...)` indicates the policy decided to schedule a retry, not that the next HTTP attempt started (the caller might cancel or hit a deadline first). Count **executed** attempts at actual start, and keep a separate metric for `retry_scheduled`.

Example:

```java
catalogRetry.getEventPublisher().onRetry(event -> {
    Counter.builder("integration.retry.scheduled.total")
        .tag("partner", "catalog")
        .tag("policy", "read_price")
        .register(meterRegistry)
        .increment();
});
```

`meterRegistry` can be injected from Boot. Never attach `event.getLastThrowable().getMessage()` as a tag or log raw errors, as they can leak URLs or tokens. If multiple singleton `Retry` instances register listeners repeatedly, you can double-count; bind metrics listeners once per lifecycle.

### 17.3. Bind Library Metrics Once

```java
TaggedRetryMetrics.ofRetryRegistry(retryRegistry)
    .bindTo(meterRegistry);
```

This requires the corresponding Micrometer module; if Spring Boot Actuator / Resilience4j starter already auto-binds it, do not bind twice. Track `resilience4j.retry.calls` as a library metric rather than quietly relabeling its semantics to imitate `integration.operation.total`.

## 18. `WebClient`: Emitting One Operation Metric Per Subscription

`WebClient` normally returns a **cold publisher**: subscribing twice to the same un-memoized `Mono` fires two HTTP exchanges. In reactive code, the `logical operation` unit binds to **an executed subscription/command**, not to calling the Java method that builds the publisher.

Example using `Mono.defer` to start the timer at subscription, **outside retry**:

```java
Mono<PriceDto> readPrice(String productId) {
    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(meterRegistry);
        AtomicReference<String> outcome =
            new AtomicReference<>("failed_dependency");

        Mono<PriceDto> source = priceWebClient.get()
            .uri("/v1/prices/{id}", productId)
            .retrieve()
            .bodyToMono(PriceDto.class)
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Missing price body")));

        return source
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(150))
                    .filter(this::isRetryablePriceError))
            .doOnSuccess(value -> outcome.set("success"))
            .doOnError(error ->
                outcome.set(classifyFinalError(error)))
            .doFinally(signal -> {
                if (signal == SignalType.CANCEL) {
                    outcome.set("cancelled");
                }
                sample.stop(
                    Timer.builder("integration.operation.duration")
                        .tag("partner", "catalog")
                        .tag("operation", "read_price")
                        .tag("outcome", outcome.get())
                        .register(meterRegistry));

                Counter.builder("integration.operation.total")
                    .tag("partner", "catalog")
                    .tag("operation", "read_price")
                    .tag("outcome", outcome.get())
                    .register(meterRegistry)
                    .increment();
            });
    });
}
```

`isRetryablePriceError` and `classifyFinalError` are **application methods to define**. Classify based on typed errors; never retry every `Throwable`. `Retry.backoff(2,...)` allows up to **two extra retries**. In Reactor, `doFinally` observes `onComplete`, `onError`, and `cancel`; it does not know whether remote side effects committed.

### 18.1. Why Must `Timer.Sample` Sit Inside `Mono.defer`?

Wrong:

```java
Timer.Sample sample = Timer.start(meterRegistry);
return priceWebClient.get()
    .uri("/v1/prices/{id}", id)
    .retrieve().bodyToMono(PriceDto.class)
    .doFinally(signal -> sample.stop(timer));
```

If a caller holds the `Mono` for 5 seconds before subscribing, the timer measures **idle time before any operation ran**. If two subscribers subscribe to the same `Mono`, both callbacks stop **the exact same sample**. `Mono.defer` allocates per-subscription state and samples, keeping counts accurate.

### 18.2. Reactive Error / Empty / Cancellation Classification

- `bodyToMono` can complete empty if the body carries no value; this snippet adds `switchIfEmpty` so “200 with missing price body” is not treated as success.
- `doOnError` sits after `retryWhen` → sees the **final error**, avoiding counting each intermediate 503 as an operation failure.
- `doFinally(CANCEL)` is not a dependency failure by default; record `cancelled` separately and define SLO eligibility explicitly.
- Complex chains can race between cancellation, completion, and side effects across layers; stress-test and ensure two instrumentation mechanisms do not count the same subscription twice.
- For multi-hour streaming `Flux` calls, define “operation duration” specifically around subscription lifetime, time-to-first-byte, and bytes delivered.

### 18.3. `Mono.cache` and Multiple Subscribers

`Mono.cache()` can share one execution and replay its result. Measuring **inside** `cache` records one operation for two callers receiving the cached response. Measuring outside `cache` counts two logical reads and **one** HTTP attempt. Both are valid under different definitions; pick one owner and distinguish `business read` from `origin fetch`. **Never** cache a `Mono` returning user-specific data and share it across principals.

## 19. Use Observation for Business Spans Instead of Reusing HTTP Client Spans

In systems with Micrometer Observation/Tracing, a separate operation-level `Observation` is preferable to creating a redundant nested “HTTP client logical span”:

```java
public PriceDto lookupPrice(String productId) {
    Observation observation =
        Observation.createNotStarted(
                "integration.operation", observationRegistry)
            .lowCardinalityKeyValue("partner", "catalog")
            .lowCardinalityKeyValue("operation", "read_price")
            .start();

    try (Observation.Scope scope = observation.openScope()) {
        PriceDto result = retryingReadPrice(productId);
        observation.lowCardinalityKeyValue(
            "outcome", "success");
        return result;

    } catch (RuntimeException ex) {
        observation.error(ex);
        observation.lowCardinalityKeyValue(
            "outcome", "failed_dependency");
        throw ex;

    } finally {
        observation.stop();
    }
}
```

This is a **blocking** example: `retryingReadPrice` is an app-defined method while `RestClient` carries its own HTTP instrumentation. `ObservationRegistry` requires metrics/tracing handlers; `Observation.Scope` closes on leaving the `try` block. Name and tag by business operation; do not emit a nested HTTP CLIENT span **just to mirror the same HTTP request**.

### 19.1. Do Not Pass `ThreadLocal` Scopes Wrongly Across Reactive Chains

Writing `try (Observation.Scope...) { return webClient...bodyToMono(...); }` **does not** keep the scope active until the `Mono` is subscribed; the scope closes as soon as the method returns the publisher. With `WebClient`, use reactive context propagation/instrumentation supported by Micrometer/Spring, or place business observations inside `Mono.defer` using a version-appropriate reactive Observation pattern rather than wrapping synchronous `try` scopes around publisher construction.

### 19.2. Avoid Double Counting When Combining Observation and Manual Timers

If an `ObservationHandler` already emits metrics for `integration.operation` while you also create a manual `Timer.builder("integration.operation.duration")`, you risk duplicate series or diverging semantics. **Choose one mechanism as the source of truth** for operation duration. The manual `Timer` example and `Observation` example in Sections 15 and 19 are **alternatives**, not instructions to enable both.

## 20. JDK `HttpClient`: Method Wrapper Only, Not Automatic Wire-Send Visibility

Java 17 `java.net.http.HttpClient` lacks a Spring-style generic `requestInterceptor(...)` on its builder. To measure operations/attempts, use a wrapper/gateway or an appropriate instrumentation agent.

```java
HttpRequest req = HttpRequest.newBuilder(
        URI.create(
            "https://catalog.partner.example.invalid/v1/prices/p-42"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

long started = System.nanoTime();
HttpResponse<String> response;
try {
    response = http.send(
        req, HttpResponse.BodyHandlers.ofString());

    attemptMetrics.record(
        "catalog",
        response.statusCode(),
        System.nanoTime() - started);

} catch (IOException | InterruptedException ex) {
    attemptMetrics.recordFailure(
        "catalog",
        ex.getClass().getSimpleName(),
        System.nanoTime() - started);
    throw ex;
}
```

`attemptMetrics` is a helper you implement accepting bounded tags only. This wraps **one invocation of `http.send`**, which is not guaranteed to be a single physical wire request if the backend auto-redirects, handles auth resends, or proxies retry. `BodyHandlers.ofString` waits for the body as a `String` so this timer includes body consumption; with `BodyHandlers.ofInputStream`, `send` can return **before the caller reads the stream**. Never combine both `BodyHandler` types into the same “end-to-end body latency” series with mismatched semantics.

### 20.1. `sendAsync` and Completion Timing

```java
long started = System.nanoTime();

CompletableFuture<HttpResponse<String>> future =
    http.sendAsync(
        req, HttpResponse.BodyHandlers.ofString());

return future.whenComplete((response, error) -> {
    long elapsed = System.nanoTime() - started;
    if (error != null) {
        attemptMetrics.recordFailure(
            "catalog", "async_http_failure", elapsed);
    } else {
        attemptMetrics.record(
            "catalog", response.statusCode(), elapsed);
    }
});
```

This illustrates a helper method returning `CompletableFuture`; integrate it into a real class/service. `whenComplete` does not swallow exceptions or turn a failure into success; deserializing the body into a domain object can happen **after** the `HttpResponse<String>` future completes and must be measured in a separate operation scope. Unwrap/normalize `CompletionException` wrappers in the classifier; never put raw messages containing URLs/tokens into tags.

### 20.2. Check JDK Resends and Redirects Further

When accurate attempt metrics matter, consider `followRedirects(HttpClient.Redirect.NEVER)` and explicit auth policies to minimize hidden sends; however, the transport may still have implementation-specific retry behaviors. HTTP stub/proxy logs prove wire request counts, while the JDK gateway wrapper proves application invocation counts. Do not assume `HttpClient.send` performs exactly one TCP connect.

## 21. Apache HttpClient 5 and OkHttp: Hooks See Different Layers

### 21.1. Apache HC5

Classic Apache HttpClient 5 provides protocol `HttpRequestInterceptor`/`HttpResponseInterceptor` and execution chain `ExecChainHandler`. These hooks observe different points than Spring's `ClientHttpRequestInterceptor` when `RestClient` uses an Apache request factory. Internal retry/redirect execution strategies determine how many times a protocol interceptor fires.

**When measuring:** separate
- Gateway/`RestClient` call.
- Apache request execution/redirect/retry.
- Socket/connection events.

Never sum event counts from all three layers as three separate requests.

When using Resilience4j retries in the gateway, check `HttpClients.custom().disableAutomaticRetries()` (if policy disables automatic retries) and redirect policy to prevent hidden amplification. Disabling auto-retries does not replace idempotency or network timeout handling.

### 21.2. OkHttp Application vs. Network Interceptors

`OkHttpClient.Builder.addInterceptor(...)` normally runs once per logical OkHttp `Call`. `addNetworkInterceptor(...)` runs per **network exchange**, potentially multiple times on redirects or cache revalidation, and **does not** run when served completely from cache.

```java
AtomicLong applicationCalls = new AtomicLong();
AtomicLong networkExchanges = new AtomicLong();

Interceptor appCount = chain -> {
    applicationCalls.incrementAndGet();
    return chain.proceed(chain.request());
};

Interceptor networkCount = chain -> {
    networkExchanges.incrementAndGet();
    return chain.proceed(chain.request());
};

OkHttpClient client = new OkHttpClient.Builder()
    .addInterceptor(appCount)
    .addNetworkInterceptor(networkCount)
    .followRedirects(false)
    .build();
```

Aggregate counters here are **test/diagnostic hooks**, not partitioned by tenant or URL. Under concurrency, `AtomicLong` provides thread-safe counting, yet **does not** isolate per-identity credentials. Never read response bodies inside interceptors just to count. Application interceptors measure Call scope; network interceptors measure calls hitting the network stack; server/proxy logs are still needed for true origin counts.

### 21.3. OkHttp `EventListener` for Phases

`okhttp3.EventListener` offers callbacks such as DNS start/end, connect start/end, secure-connect TLS, request headers/body, response headers/body, and call failure/end depending on version. Use it when analyzing **pool acquire, DNS, TLS, request write, and response read**; never try to estimate phases from a single timestamp in an application interceptor.

### 21.4. Caching Skews Network vs. Exchange Counts

With OkHttp `Cache` enabled:
- An application call served from fresh disk cache may trigger **0 network interceptor invocations**.
- Conditional revalidation may perform one `304` network exchange while the app receives a **stored `200` body** merged by the HTTP cache.
- Adding `@Cacheable` at the DTO layer can skip the HTTP client completely even though the business method is called.

Track `cache_hit`/`miss` and define each counter explicitly.

## 22. Instrumentation Capability Matrix by Client

| HTTP client | Auto Observation when configured with Spring? | External hook to distinguish network attempts | Caveat |
|---|---|---|---|
| Spring `RestClient` | `http.client.requests` via `ObservationRegistry` | Underlying HTTP backend/proxy instrumentation | One `RestClient` exchange is not guaranteed to equal one wire send |
| Spring `RestTemplate` | Yes when registry configured | Request factory/backend | Does not record business SLOs automatically |
| Spring `WebClient` | `http.client.requests` per subscription/exchange | Reactor Netty / connector metrics/tracing | Reactive cancellation / body lifecycle |
| JDK `HttpClient` | Not part of Spring Observation automatically if using raw JDK | Gateway wrapper, JDK/agent transport hooks | `sendAsync` and `BodyHandler` completion semantics |
| Apache HttpClient 5 | Depends on instrumentation/library integration | Protocol/exec chain + transport diagnostics | Hidden retries/redirects |
| OkHttp | Depends on instrumentation/agent | Application vs. network interceptors, `EventListener` | Cache hits/redirects alter counts |
| Spring Cloud OpenFeign | Depends on Micrometer Capability/Feign config | Feign client/underlying transport | `Retryer`/defaults vary by environment |
| Service mesh / egress proxy | Not Spring application metrics | Envoy/gateway metrics/logs | Origin retries may be hidden from app |
| CDN / shared HTTP cache | Not an application operation | CDN hit/miss/origin metrics | Origin load differs from edge requests |

“Yes” means the framework **supports it when configured**—not that the registry is attached, handlers/exporters work, traces are sampled, or metrics already reach monitoring. Test `/actuator/metrics` or a test `MeterRegistry` directly.

## 23. Metric Cardinality, Sampling, and Security

### 23.1. Safer Tags

| Tag | Example | Rule |
|---|---|---|
| `partner` | `catalog`, `billing` | Allowlist |
| `operation` | `read_price`, `create_order` | Allowlist |
| `http.method` | `GET`, `POST` | Closed set |
| `route` | `/v1/prices/{id}` | URI template, never raw URL |
| `status_class` | `2xx`, `4xx`, `5xx`, `none` | Bounded |
| `outcome` | `success`, `failed_dependency` | Enum |
| `retry_policy` | `catalog_read` | Fixed names |
| `attempt_bucket` | `initial`, `retry_1`, `retry_2plus` | Bounded |
| `error_type` | `timeout`, `connect`, `rate_limited` | Normalized |
| `transport` | `jdk`, `reactor_netty` | Low cardinality |

Never put raw `productId`, `orderId`, `userId`, `tenantId`, `traceId`, `Idempotency-Key`, bearer tokens, cookie SIDs, full URL queries, or exception messages into **metric labels**. One million order IDs × 20 label combinations spawns millions of time series, inflates costs, and leaks PII.

### 23.2. Traces and Logs Have Different Data Policies Than Metrics

Tracing often carries higher-cardinality span attributes (such as correlation IDs), yet **never permits putting secrets or PII** into attributes or span events. Enforce redaction, sampling, retention, and access controls at both application instrumentation and collector layers. Never log `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, or signed `url.full`.

### 23.3. Sampling Makes Trace Counts Unrepresentative of Total Traffic

10% head sampling keeps roughly 1 in 10 traces, yet error distribution need not be uniform, and tail sampling biases toward error traces. **Never** divide retained span counts to compute exact retry rates or SLOs. Use unsampled/properly aggregated **metrics**, reserving traces as investigation samples. If metrics are derived from sampled traces (`spanmetrics`), document sampling effects explicitly.

### 23.4. W3C `traceparent` Is Not a Credential

`traceparent` links requests in a distributed trace; it never replaces `Authorization` or `Idempotency-Key`. Avoid overwriting the parent trace on each retry; continue the causal operation context and emit distinct HTTP client spans per attempt where supported. Tracing baggage can cross services — never put PII or raw user identifiers into baggage just to filter traces.

## 24. Connection Reuse, DNS/TLS, and Timeouts Alter Latency Metrics

One attempt can spend time in:
1. Waiting for Bulkhead/RateLimiter.
2. Waiting for HTTP connection pool acquire.
3. DNS lookup.
4. TCP connect.
5. TLS handshake.
6. Sending request headers/body.
7. Waiting for response headers.
8. Reading/deserializing response body.
9. Validating business DTO.
10. DB commit/finalization.

### 24.1. A Single HTTP Timer Cannot Pinpoint the Bottleneck

`http.client.requests` p95 of 2s could be 1.9s waiting to acquire from the pool, or 1.9s streaming the body. To isolate the bottleneck, use transport phase metrics/traces such as Reactor Netty connection provider pending/active/acquire, OkHttp `EventListener`, Apache pool metrics, plus operation-level queueing metrics.

### 24.2. HTTP/2 Streams and Sockets Are Not 1:1

A single HTTP/2 connection can carry many concurrent streams; `maxConnections=10` does not mean at most 10 concurrent requests. Attempt count measures requests/streams, connection count measures sockets, and bulkheads measure logical operations. Never use socket count as an absolute proxy for load or retries.

### 24.3. Timeouts Do Not Guarantee Zero Side Effects

When a deadline expires or the caller cancels, the server may already have processed the HTTP request. Operation outcome should record `timed_out` or `unknown_outcome` per business semantics; the transport attempt records `cancelled`/I/O error. Never treat cancellation as operation success or auto-retry an unsafe POST.

## 25. Total Deadlines, Backoff, and Retry Limiters: Measuring “Waiting” Properly

When an operation has a 2s deadline, one attempt took 1.5s, and `Retry-After` says 5s, another retry is futile absent an explicit override contract. The operation timer must encompass:
- Permit/bulkhead waiting.
- HTTP attempts.
- Backoff.
- Response parsing/validation.
- Fallback/reconciliation when part of the same business contract.

Set per-phase timeouts and an **overall deadline**. Never configure `responseTimeout(5s)` per attempt and assume a 2s SLO holds automatically.

### 25.1. Bulkhead Queues Can Also Fail Before HTTP

An operation can be rejected by a Bulkhead with **0 HTTP attempts** sent. On dashboards:
- `integration.operation.total{outcome=blocked_policy}` +1.
- `integration.http.attempts.total` +0.
- `bulkhead.calls{kind=rejected}` per library (if enabled).

Never fabricate an `HTTP 503` to make charts “consistent” when no HTTP response arrived from the network.

### 25.2. Cancelling During Backoff

A retry is scheduled and the operation is sleeping. If the user disconnects or cancels:
- Final operation outcome is `cancelled`.
- One attempt ran; no second attempt should run.
- `retry_scheduled` may be +1; `retry_executed` does not increment.
- End-to-end timer stops.
- Bulkhead permits and reactive subscriptions release cleanly.
- Never log the second retry as “sent” if no wire exchange occurred.

## 26. Define SLOs by Business Outcome, Not HTTP Status

`createOrder` might call a partner three times, receive `202 Accepted`, and wait for async completion. A business SLO must define its unit and completion boundary explicitly:

| Decision | Question to answer |
|---|---|
| Start boundary | Upon receiving command, after authorization, or after queue? |
| End boundary | Receiving tracking ID, remote commit, local ledger commit, or whole workflow? |
| Result categories | `success`, `business_rejected`, `not_found`, `failed_dependency`, `timed_out`, `cancelled`, `unknown_outcome` |
| Eligible denominator | Include user cancellations, validation rejects, and synthetic health checks? |
| Fallback policy | Does a stale public catalog response count as success? |
| Time window | Operations started or completed within the window? |
| Sampling | Is the SLO independent of trace sampling? |
| Error budget | Does one final failed operation burn budget once or per HTTP attempt? |

A `404` can be a normal outcome when looking up a non-existent product; a `202` may only confirm receipt of a long-running job. Never standardize every API around `2xx=success`. If an operation returns a bounded fallback, tag `success_with_fallback` and track upstream degradation separately. **The source of truth for SLOs must sit at the operation boundary**, not error span counts or HTTP attempts.

## 27. Instrumentation Map: Count at a Layer, Interpret at That Layer

```mermaid
flowchart TB
    C["Caller / business command"] --> O["Operation instrumentation"]
    O --> A["Authorization + domain policy"]
    A --> R["Retry policy / backoff"]
    R --> H["HTTP facade / Spring observation"]
    H --> T["HTTP transport"]
    T --> P["Proxy / service mesh / CDN"]
    P --> U["Origin"]
    O -. "final outcome + duration" .-> M1["integration.operation"]
    R -. "retry scheduled/exhausted" .-> M2["retry policy metrics"]
    H -. "client exchange observations" .-> M3["http.client.requests"]
    T -. "wire sends + DNS/TLS" .-> M4["transport metrics"]
    P -. "origin request counts" .-> M5["proxy/provider metrics"]
```

These measurements are **different projections** of one flow, not disjoint events to add together.

### 27.1. Counters Inside a Retry Lambda Can Overcount

```java
Retry retry = retryRegistry.retry("partnerPrice");

// WRONG: each supplier invocation is an attempt,
// not a new logical operation.
Supplier<PriceDto> wrong = Retry.decorateSupplier(
    retry, () -> {
        operationCounter.increment();
        return fetchPriceOnce();
    });
```

Better:

```java
Supplier<PriceDto> attempted = () -> {
    attemptInvocationCounter.increment();
    return fetchPriceOnce();
};

Supplier<PriceDto> withRetry =
    Retry.decorateSupplier(retry, attempted);

return operationMetrics.record(
    "catalog", "read_price", withRetry);
```

`retryRegistry`, `attemptInvocationCounter`, `fetchPriceOnce`, and `operationMetrics` are application components. A counter inside the supplier counts **supplier invocations**, which need not equal wire sends if the HTTP backend redirects, handles auth challenges, or auto-retries.

### 27.2. An Unsubscribed Reactive Publisher Has Sent No HTTP Request

```java
attempts.incrementAndGet(); // WRONG: increments when building Mono.
Mono<PriceDto> pending = webClient.get()
    .uri("/v1/prices/p-42")
    .retrieve()
    .bodyToMono(PriceDto.class);
return pending;
```

The caller might never subscribe, yet the counter already incremented. Put it inside `Mono.defer` at subscription time, or instrument the connector if you need true **wire sends**.

## 28. Retry Amplification, Concurrency, and Induced Load

If 1,000 operations/s average 1.4 attempts/operation, the system emits ~1,400 attempt invocations/s. When a partner only handles 1,100 requests/s, 429s rise and trigger further retries:

```text
partner latency/5xx rises
  → clients retry
  → attempt QPS exceeds capacity
  → pool acquire/queue slows and 429s climb
  → latency + retries keep rising
```

Enforce max attempts/deadlines, exponential backoff + jitter, `Retry-After` compliance, attempt-based rate limiters, concurrency bulkheads, circuit breakers, and total per-partner retry budgets. Never let service, HTTP transport, and proxy all auto-retry unrestrainedly.

### 28.1. Little's Law Requires Consistent Units

\[
L = \lambda \cdot W
\]

In steady state, `L` is average in-flight items, `λ` is throughput, and `W` is the corresponding duration. `operation throughput × operation duration` yields in-flight operations; `attempt throughput × attempt duration` yields in-flight attempts. Never multiply attempt QPS by operation duration and call it network concurrency.

### 28.2. Final Success Can Look Good While p99 Is Terrible

Retries may keep operation success above 99% while p99 breaches the caller's deadline. A `200 after 8 seconds` does not help if the user timed out at 2 seconds. Track **operation success + p95/p99 + retry amplification + timeout/cancel rate**.

## 29. One Operation Can Call Multiple Dependencies

`checkout` calls Inventory, Pricing, and Shipping, where Pricing retries:

```mermaid
flowchart TD
    B["checkout operation"] --> I["inventory reserve"]
    B --> P["pricing lookup"]
    B --> S["shipping create"]
    I --> I1["HTTP inventory #1"]
    P --> P1["HTTP pricing #1 503"]
    P --> P2["HTTP pricing #2 200"]
    S --> S1["HTTP shipping #1"]
    S --> S2["HTTP shipping retry (idempotent-only)"]
```

There can be **one checkout**, **three logical dependency calls**, and **five HTTP attempts**. Use bounded tags `business.operation=checkout`, `dependency.operation=price_lookup`/`inventory_reserve`/`shipping_create`, `partner=...`; never turn each HTTP attempt into a separate checkout.

### 29.1. Parallel Latency Follows the Critical Path

Inventory takes 300ms, Pricing including retry takes 850ms, and Shipping starts after both and takes 400ms. End-to-end duration is roughly `max(300,850)+400=1250ms` plus overhead, **not** `300+850+400=1550ms`. Concurrent spans overlap; never add their durations to derive operation latency.

### 29.2. Hedging Differs from Sequential Retries

Hedging sends two concurrent attempts to replicas and takes the faster response. One operation succeeds and cancels the losing attempt; losing-attempt cancellation is not automatically a dependency outage. For operations with side effects, hedging requires special idempotency/coordination or should be avoided.

## 30. HTTP Caching, Redirects, and Proxies Shift Counters

| Scenario | Business ops | Facade calls | Client wire sends | Origin requests |
|---|---:|---:|---|---|
| Normal GET | 1 | 1 | Usually 1 | Usually 1 |
| App cache hit before HTTP | 1 | 0 | 0 | 0 |
| HTTP client fresh cache hit | 1 | 1 | 0 | 0 |
| Gateway retry 503→200 | 1 | 2 | At least 2 when each invocation sends | Depends on proxy |
| Auto redirect 302→200 | 1 | Possibly 1 | Possibly 2 | Depends on proxy |
| CDN cached response | 1 | 1 | 1 to CDN | 0 |
| Egress proxy resend | 1 | 1 | 1 to proxy | May exceed 1 |
| CircuitBreaker OPEN | 1 | 0 | 0 | 0 |

This is a **model**, not a guarantee for every implementation. To measure true origin QPS, read origin/proxy metrics/logs rather than client observations alone. A conditional `If-None-Match` can emit `304` on the wire while the app receives a cached `200` body. Measure cache hits/revalidations separately.

### 30.1. Do Not Leak Credentials via Redirects or Retries

A redirect or retry changing URIs can send tokens to a different origin. Enforce HTTPS, allowlisted hosts/ports/paths, TLS hostname verification, and egress restrictions. Redact `Authorization`, `Cookie`, and signed URL queries from metrics, tracing, and logging.

## 31. PromQL: Correct Numerator and Denominator Ratios

Suppose the exporter exposes these **sample counters**; verify exact post-exporter names at runtime due to Micrometer/Prometheus suffix rules:

```text
integration_operation_completed_total{partner="catalog",outcome="success"} 900
integration_operation_completed_total{partner="catalog",outcome="failed_dependency"} 100
integration_http_attempts_total{partner="catalog",status_class="2xx"} 900
integration_http_attempts_total{partner="catalog",status_class="5xx"} 500
integration_retry_executed_total{partner="catalog"} 400
```

### 31.1. Business Operation Success Ratio

```promql
sum(rate(integration_operation_completed_total{
  partner="catalog",outcome="success"}[5m]))
/
sum(rate(integration_operation_completed_total{
  partner="catalog"}[5m]))
```

If `cancelled`/`business_rejected` are excluded from SLO per policy, filter them consistently on both sides. Guard against zero denominators during low traffic.

### 31.2. Observed Attempt Amplification in a Window

```promql
sum(rate(integration_http_attempts_total{
  partner="catalog"}[5m]))
/
sum(rate(integration_operation_completed_total{
  partner="catalog"}[5m]))
```

This reflects window-level attempt vs. completed-operation intensity, not an exact cohort average: operations started before the window and completed inside it, zero-attempt cache hits, and multi-dependency calls all affect it. For exact per-operation counts, record `attempts_used` in a histogram once when the operation finishes; never use raw `operationId` as a label.

### 31.3. HTTP Attempt 5xx Ratio

```promql
sum(rate(integration_http_attempts_total{
  partner="catalog",status_class="5xx"}[5m]))
/
sum(rate(integration_http_attempts_total{
  partner="catalog"}[5m]))
```

This is not the customer failure ratio. Network exceptions without HTTP responses need `status_class="none"` and a bounded `error_type`; never fabricate HTTP 504 for connect timeouts.

### 31.4. Business Duration p95

If the exporter provides histogram `integration_operation_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le, operation) (
    rate(integration_operation_duration_seconds_bucket{
      partner="catalog"}[5m])
  )
)
```

Ensure histogram buckets, seconds units, scrape/window alignment, and minimum traffic gates are set. Operation p95 differs from attempt p95, and percentiles cannot be added or subtracted.

### 31.5. Alert Along Three Dimensions

- **Business:** operation failure ratio, operation p95/p99, timeouts/cancellations.
- **Dependency:** attempt 429/503s, retry exhaustion, error types.
- **Capacity:** attempts/operation, pool acquire wait, bulkhead queues, rate limiter denials.

Base thresholds on SLOs, traffic, and partner quotas; never apply a blanket `attempts/operation > 1.5` rule to workflows that intentionally fan out across multiple dependencies.

## 32. Start vs. Completion Timing Metrics and Process Crashes

An operation starts at 12:59:59, retries three times, and finishes at 13:00:03:
- `operation.started` increments before 13:00.
- `operation.completed` increments after 13:00.
- HTTP attempts fall on both sides of the window boundary.
- `operation.inflight` rises at start and drops at completion.
- `retry_scheduled` may increment without `retry_executed` incrementing if the caller cancels during backoff.

Do not expect `started == completed` or `attempts - completed == retries` inside **every 5-minute window**; only apply such identities after checking cohorts, in-flight state, and all layer assumptions.

### 32.1. Telemetry Is Not a Durable Ledger

A hard process kill can record `operation.started` while `finally`/`doFinally` never runs, dropping `operation.completed`. Metric exports may also lag or be lost when a pod dies. For long-running tasks, use database job statuses/checkpoints/outboxes and reconciliation for durable outcomes—never rely on the last trace span as a transaction log.

### 32.2. Per-Operation IDs Belong in Logs/Traces, Never Metric Labels

An operation ID stitches attempts together in structured logs or audit records, but never attach raw UUIDs, order IDs, or customer IDs as Prometheus tags. Trace IDs can be sampled out; use a durable idempotency ledger when accounting or exactly-once side effects are required.

## 33. `MockWebServer`: One Operation, Two HTTP Attempts

The JUnit test below illustrates `503→200` with one caller and one retry. The code uses an explicit retry loop **solely to illustrate counter assertions**; production integration tests must exercise the real Resilience4j/Reactor policy configured in production.

```java
@Test
void oneOperationCanProduceTwoHttpRequests()
        throws Exception {

    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
            .setResponseCode(503)
            .setHeader("Retry-After", "0")
            .setBody("temporarily unavailable"));
        server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "text/plain")
            .setBody("129000"));
        server.start();

        RestClient client = RestClient.builder()
            .baseUrl(server.url("/").toString())
            .build();

        AtomicInteger operationCompleted = new AtomicInteger();
        AtomicInteger attemptInvocations = new AtomicInteger();
        AtomicInteger retriesExecuted = new AtomicInteger();

        String result = null;

        for (int attempt = 1; attempt <= 2; attempt++) {
            if (attempt > 1) {
                retriesExecuted.incrementAndGet();
            }

            attemptInvocations.incrementAndGet();

            try {
                result = client.get()
                    .uri("/v1/prices/p-42")
                    .retrieve()
                    .body(String.class);
                break;

            } catch (HttpServerErrorException ex) {
                if (attempt == 2 ||
                        ex.getStatusCode().value() != 503) {
                    throw ex;
                }
            }
        }

        operationCompleted.incrementAndGet();

        assertEquals("129000", result);
        assertEquals(1, operationCompleted.get());
        assertEquals(2, attemptInvocations.get());
        assertEquals(1, retriesExecuted.get());
        assertEquals(2, server.getRequestCount());

        RecordedRequest first =
            server.takeRequest(5, TimeUnit.SECONDS);
        RecordedRequest second =
            server.takeRequest(5, TimeUnit.SECONDS);
        assertNotNull(first);
        assertNotNull(second);
        assertEquals("/v1/prices/p-42", first.getPath());
        assertEquals("/v1/prices/p-42", second.getPath());
    }
}
```

Requires JUnit 5, Spring Framework `RestClient`, and matching `MockWebServer` version; `MockWebServer` 4.x vs. 5.x have different artifacts/packages. Do not use this test to claim production Resilience4j honors `Retry-After`, jitter, or deadlines. If HTTP requests traverse a proxy, the local stub count only proves behavior on that direct test path.

### 33.1. `503→503` Exhausted Quota Scenario

Configure `maxAttempts=2`:
- `operation_completed{outcome=failed_dependency}` +1.
- Attempt invocations = 2.
- Retries executed = 1.
- HTTP stub receives 2 requests, zero third request.
- Operation timer count = 1.
- Caller receives the final failure exception matching the typed mapping.

### 33.2. Test Real Retry Nesting

Replace the test loop with the production `Retry.decorateSupplier`/`@Retry` path; inject `RestClient` pointing at the stub and assert counts. Writing a test-only retry loop skips catching layered retries across Spring AOP, Apache transport, Feign `Retryer`, or proxies.

### 33.3. Test Constant Idempotency Key When POST Retries Are Allowed

If a partner truly supports idempotency and you enable POST retries, send the same `Idempotency-Key` and canonical payload bytes across all attempts, asserting the server stub sees one logical operation ID. If the partner lacks deduplication, never test “POST retry succeeds” as a desired feature; use reconciliation and `unknown_outcome` workflows instead.

## 34. Micrometer Observation Test: Registry Needs a Handler and Tag Series

`ObservationRegistry.create()` emits no timers unless an `ObservationHandler` records metrics. In tests, connect Micrometer Observation to `SimpleMeterRegistry`:

```java
SimpleMeterRegistry meters =
    new SimpleMeterRegistry();

ObservationRegistry observations =
    ObservationRegistry.create();

observations.observationConfig()
    .observationHandler(
        new DefaultMeterObservationHandler(meters));

RestClient client = RestClient.builder()
    .baseUrl(server.url("/").toString())
    .observationRegistry(observations)
    .build();
```

`server` is the HTTP stub fixture; `DefaultMeterObservationHandler` lives in `io.micrometer.core.instrument.observation` depending on Micrometer version. Execute two exchanges returning 503 and 200, then sum **all series** of the metric:

```java
long observedExchanges = meters
    .find("http.client.requests")
    .timers()
    .stream()
    .mapToLong(Timer::count)
    .sum();

assertEquals(2L, observedExchanges);
```

**Why not call `meters.find("http.client.requests").timer().count()`?** Different `status`/`outcome` values create **two separate time series**. `find().timer()` returns only one arbitrary matching `Timer`, easily returning `1` and causing false test failures. When asserting a specific status, filter with `.tag("status","503")` matching your version's metric convention.

### 34.1. Combining Operation Metrics Without Double Counting

When `OperationMetrics.record` wraps retries:
- Total `integration.operation.total` = 1.
- Total HTTP client observation timer counts = 2.
- HTTP status-tagged series show `503` and `200`.
- Operation outcome-tagged series shows only `success`.

If Spring Boot already auto-configures Observation handlers, never register a second `DefaultMeterObservationHandler` in production, or metrics will double-count. Run unit tests with an isolated private registry to prevent auto-configuration interference.

### 34.2. HTTP Exchange Count Does Not Equal Origin QPS

Two Spring observations do not guarantee two origin requests if the connector resends or a CDN/proxy caches. For proof, use local HTTP stub counts, proxy logs, or transport instrumentation.

## 35. Reactor `StepVerifier`: Testing Retry Subscriptions and Cancellation

A fake `ExchangeFunction` can return `503` on the first exchange and `200` on the second. The code below uses no network, so it tests **client exchange subscriptions**, not wire requests.

```java
@Test
void reactorRetryHasTwoExchangesOneFinalResult() {

    AtomicInteger exchanges = new AtomicInteger();

    ExchangeFunction fake = request ->
        Mono.defer(() -> {
            int n = exchanges.incrementAndGet();

            if (n == 1) {
                return Mono.just(
                    ClientResponse.create(
                            HttpStatus.SERVICE_UNAVAILABLE)
                        .body("temporarily unavailable")
                        .build());
            }

            return Mono.just(
                ClientResponse.create(HttpStatus.OK)
                    .header(
                        HttpHeaders.CONTENT_TYPE,
                        MediaType.TEXT_PLAIN_VALUE)
                    .body("129000")
                    .build());
        });

    WebClient client = WebClient.builder()
        .exchangeFunction(fake)
        .build();

    Mono<String> read = client.get()
        .uri("https://catalog.partner.example.invalid/v1/prices/p-42")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(
            Retry.backoff(1, Duration.ofMillis(100)));

    StepVerifier.withVirtualTime(() -> read)
        .thenAwait(Duration.ofSeconds(2))
        .expectNext("129000")
        .verifyComplete();

    assertEquals(2, exchanges.get());
}
```

`Retry` here is `reactor.util.retry.Retry`, not `io.github.resilience4j.retry.Retry`; when mixing both libraries, keep imports/qualified names explicit. If the test framework already initialized schedulers before `withVirtualTime` swaps the scheduler, construct `Mono`/`Retry` inside the `withVirtualTime` supplier or inject schedulers for deterministic tests. Testing a fake `ExchangeFunction` does not verify Netty pool cleanup or body streaming.

### 35.1. Place `doFinally` After `retryWhen` to Count Final Outcome Once

```java
AtomicInteger finalOps = new AtomicInteger();

Mono<String> oneOperation = read
    .doFinally(signal -> finalOps.incrementAndGet());
```

For `503→200`, `finalOps=1`; for `503→503` exhausting retries, `finalOps=1`; for cancel during backoff, `finalOps=1` per lifecycle. Placing `doFinally` **before `retryWhen`** runs it on every source subscription/attempt and can count twice.

### 35.2. Cancelling During Backoff

Make the first exchange return 503 with `Retry.backoff(1, Duration.ofSeconds(5))`, and cancel the subscriber after 2s virtual time. Assert:
- One operation cancelled.
- Only one fake exchange executed.
- One retry **may have been scheduled**, yet zero second attempt ran.
- No timer or in-flight gauge remains stuck after cancellation.

Distinguish subscriber cancellation from remote side effects already dispatched; cancelling does not prove the server did not process the request.

## 36. Trace Tests: One INTERNAL Span and Multiple HTTP Client Attempts

An in-memory tracing exporter can verify a `lookupPrice` operation produces spans:

```text
INTERNAL partner.catalog.lookup_price
  CLIENT GET /v1/prices/{id} 503
  CLIENT GET /v1/prices/{id} 200
```

Assertions appropriate for **instrumentation emitting per-attempt spans**:

1. **One** business `INTERNAL` span with a bounded operation name.
2. Two HTTP `CLIENT` attempt spans with statuses 503 and 200.
3. Shared trace and causal parent when operation context exists.
4. Second attempt carries `http.request.resend_count=1` **if** supported by instrumentation.
5. No duplicate enclosing HTTP `CLIENT` span alongside per-send spans.
6. Zero bearer tokens, cookies, raw signed URLs, bodies, or PII in span attributes/events.
7. Business final outcome records success exactly once.
8. Sampling out traces does not lose SLO metrics in the separate metrics pipeline.

If the backend **lacks** per-wire-attempt hooks and only emits a high-level HTTP client span, the HTTP span count can be 1 even when the server stub sees 2 wire sends. That is an **instrumentation limit**, not proof of missing retries. Check instrumentation docs and verify server-side/transport counts.

### 36.1. Background Jobs Need an Operation Root Span to Connect Retries

For scheduled jobs without an incoming server span, starting an `INTERNAL` root span for the logical operation keeps retries in one trace. Never fabricate a fake HTTP `SERVER` span. Ensure Context Propagation works across Reactor/`CompletableFuture`/executors; a blocking method's `ThreadLocal` scope does not automatically cover a reactive subscription started afterward.

## 37. Eight Real-World Incidents Caused by Reading the Wrong Unit

### 37.1. HTTP 503s Spike Yet Customers Still Succeed

**Symptom:** `http.client.requests{status=503}` jumps while operation success remains 99.5%.

**Cause:** retries are recovering transient failures. HTTP attempt error ratio is not business error ratio.

**Action:** monitor attempts/operation, retry recovered/exhausted, p99, quotas, and 429s. Never hide 503s from HTTP metrics just to make dashboards look green.

### 37.2. Success Rate Looks Great While Users Time Out

**Symptom:** retry succeeds after 8s, yet caller deadline is 2s.

**Cause:** business outcome marked `success` without checking caller deadline/cancellation.

**Action:** enforce total operation deadlines; measure p95/p99 including backoff/queue/body; classify `timed_out`/`cancelled` accurately. Remote success after deadline expiration does not save an expired request's SLO.

### 37.3. One Command Fires Nine HTTP Requests

**Symptom:** Resilience4j `maxAttempts=3`, while the underlying HTTP backend/mesh also auto-retries three times.

**Cause:** nested retry policies multiplying attempts 3×3.

**Action:** audit every layer, disable/cap hidden retries, enforce a total retry budget, count requests at the HTTP stub/proxy, and apply partner rate limits.

### 37.4. Adding an Interceptor Doubles Metrics

**Symptom:** manual HTTP timer and Spring Observation emit metrics under the same name, or two observation handlers get registered.

**Action:** establish one owner per scope, using `integration.operation` for business and `http.client.requests` for client exchanges; verify one HTTP request → one expected observation under config.

### 37.5. Retry Event Fires Yet Origin Sees No New Request

**Symptom:** `onRetry` emitted before backoff, then caller cancelled prior to retry.

**Cause:** scheduled retry differs from executed retry.

**Action:** separate `retry_scheduled`, `retry_executed`, network sends, and final cancelled operations; never count unexecuted intent as a sent request.

### 37.6. Trace Shows One HTTP CLIENT Span Even Though Partner Received Multiple Requests

**Symptom:** hidden auto-retries/redirects in Apache/OkHttp/proxy while instrumentation measures the high-level call.

**Action:** use transport-level hooks, HTTP stubs, and server/proxy metrics to confirm wire/origin counts; never infer “zero retries” from one span. OTel allows a high-level span when per-send hooks are unavailable.

### 37.7. Operation QPS Is Low Yet Origin Is Overloaded

**Symptom:** every checkout fans out to three dependencies and Pricing retries; service mesh may add even more attempts.

**Action:** inspect per-dependency attempt QPS, fan-out concurrency, pool wait, and proxy/origin counts; never size upstream quotas from `checkout` QPS alone.

### 37.8. POST Timeout Reported as Failed Even Though Remote Committed

**Symptom:** operator retries and creates duplicate orders.

**Cause:** read timeout happened after the remote side effect; true outcome was `unknown_outcome`.

**Action:** stable `Idempotency-Key`, durable ledger/outbox, reconciliation, and partner contracts. Never equate timeouts with remote rollbacks or automatic retry eligibility.

## 38. Test Matrix for Counting Right Scopes and Handling Errors

| Scenario | Final operation | HTTP attempt invocations | Notes |
|---|---|---|---|
| GET 200 immediately | 1 success | 1 | No retry |
| GET 503→200 | 1 success | 2 | 1 retry executed |
| GET 503→503→503 | 1 `failed_dependency` | 3 | Exhausted |
| GET 404 expected | 1 `not_found`/expected | 1 | No retry |
| GET 422 | 1 `business_rejected` | 1 | Validation |
| GET 429→`Retry-After`→200 | 1 success | 2 | Backoff inside operation duration |
| Deadline expires before next retry | 1 `timed_out` | 1 | Scheduled ≠ executed |
| Cancel during backoff | 1 `cancelled` | 1 | Second retry never sent |
| CircuitBreaker OPEN | 1 `blocked_policy` | 0 | No fake HTTP status |
| Bulkhead reject | 1 `blocked_policy` | 0 | No network |
| App cache hit | 1 success | 0 | Dedicated cache metric |
| HTTP cache hit | 1 success | 1 facade call | Wire sends may be 0 |
| Auto redirect | 1 success | Possibly 1 facade call | Possibly 2 wire sends |
| Hidden proxy retry | 1 operation | 1 facade call | Origin may receive 2 |
| HTTP 200, DTO parse error | 1 `failed_validation` | 1 | Attempt 2xx, op failure |
| HTTP body read reset | 1 `failed_dependency` | 1 | Status present or absent depending on phase |
| POST timeout after remote commit | 1 `unknown_outcome` | 1 | Reconciliation |
| Idempotent POST retry | 1 final result | 2+ | Same key, one durable business effect |
| Reactive `Mono` created, unsubscribed | 0 executed operations | 0 | Do not count prematurely |
| `Mono` subscribed twice | Usually 2 consumer operations | Usually 2 exchanges | Unless shared/cached |
| `Mono.cache` hit | Per consumer-vs-origin definition | Possibly 0 new HTTP | Scope and identity |
| Hard process kill | May miss final metric | Attempts already occurred | Durable ledger needed to reconcile |
| Two-layer retry max=3 | 1 operation | Up to 9 wire sends | Nested policy |
| 100 callers all hitting 503 | 100 operations | >100 attempts | Jitter, limiter, bulkhead |

### 38.1. Redaction and Cardinality Tests

Use fixtures containing `Authorization: Bearer fake-secret`, `Cookie: SID=fake-secret`, `?signed=fake-secret`, and error JSON with fake PII. Capture logs, traces, and metric labels and assert zero secrets appear; only bounded partner, URI template, status class, and error type enum should exist. Never use real credentials in tests.

### 38.2. Cancellation and Pooled Resource Tests

A fake `ExchangeFunction` does not prove `DataBuffer` or Netty pools are released. Use a local server emitting a slow streaming response:
1. Subscribe, read a few chunks, cancel.
2. Verify active/pending pool metrics return to baseline within a deadline.
3. No new retries run after cancellation.
4. Operation finishes as `cancelled` once; never `success` on an incomplete body.
5. No growing memory or file handles across repeated cycles.

### 38.3. Multi-Tenant Concurrency Tests

A and B call the singleton `RestClient`/`WebClient` concurrently; tokens derive strictly from authenticated identity without a global mutable `lastToken`. Assert headers and traces match each caller with zero raw tenant IDs or tokens in labels, and verify business results are never cached/shared across user scopes.

## 39. Fifty Common Misconceptions

1. “One `RestClient` method call is always one network request.” Backend may retry, redirect, or cache.
2. “An HTTP 503 is a business failure.” Retries may succeed.
3. “An HTTP 200 is a business success.” DTO/schema/side effect may fail.
4. “HTTP status suffices to define SLOs for every API.” Domain contracts are required.
5. “Error span ratio equals customer failure ratio.” One operation has many spans.
6. “Trace sampling still lets you count attempts accurately.” No.
7. “Resilience4j `maxAttempts(3)` means three extra retries.” No, it includes the initial call.
8. “Reactor `Retry.backoff(2)` means two total attempts.” No, two additional retries.
9. “HTTP 503 automatically becomes `onError` in `ExchangeFunction`.” No, status mapping determines that.
10. “`successful.with.retry` metric counts extra HTTP attempts.” It counts retry execution categories.
11. “`onRetry` event means the next HTTP attempt was sent.” Not guaranteed.
12. “`Timer.Sample` created when building a `Mono` always starts at the right time.” No.
13. “`Mono.defer` has no effect on counting.” It isolates state per subscription.
14. “`doFinally` before `retryWhen` runs only once.” It can run per subscription/attempt.
15. “Caller cancellation is always a dependency error.” No.
16. “Timeout/cancellation rolls back a remote POST.” Not guaranteed.
17. “Each retry should generate a new `Idempotency-Key`.” Breaks deduplication.
18. “`Idempotency-Key` and Trace ID are the same thing.” No.
19. “There must be only one HTTP `CLIENT` span per logical call.” OTel prefers per-wire send.
20. “You need an extra logical HTTP `CLIENT` span wrapping per-send HTTP spans.” Can double-count/violate guidance.
21. “`resend_count` only reflects Resilience4j retries.” Can include redirects/auth resends.
22. “Every instrumentation emits `resend_count`.” No.
23. “An `INTERNAL` business span duplicates the HTTP client span.” Not when modeling genuine business scope.
24. “Attempt latency p95 equals user latency p95.” Excludes backoff/queue/validation.
25. “Parallel branch p95s can be summed.” No.
26. “HTTP/2 pool size equals max concurrent requests.” Multiple streams share a connection.
27. “Attempt QPS × operation duration yields HTTP concurrency.” Mismatched units.
28. “`Attempts - operations` always equals retries.” Only under strict assumptions.
29. “Spring HTTP metrics give exact origin QPS.” Not across proxies/caches/retries.
30. “HTTP cache hits always fire network interceptors.” No.
31. “Redirects remain a single wire request.” Usually emit extra sends.
32. “A final 200 after the deadline saves the operation SLO.” No.
33. “Retries add no load since they only run on errors.” They can cause storms.
34. “Adding more attempts always improves reliability.” Can cause overload and worse p99.
35. “`ObservationRegistry.create` emits metrics automatically.” Requires handlers.
36. “Finding one `Timer` by name sums all status series.” No.
37. “10% trace sampling yields exact success SLOs.” No.
38. “`Exception.getMessage` is a safe tag.” Can leak tokens/PII.
39. “Raw `orderId`/`tenantId` make metrics more helpful.” High cardinality and security risk.
40. “Operation started and completed match every 5 minutes.” In-flight work spans boundaries.
41. “Hard crashes still run `doFinally`/`finally` to record completion.” No.
42. “Bulkhead rejections should log a fake HTTP 503.” No HTTP response exists.
43. “Fallback cache success means upstream is healthy.” No.
44. “Mock method counts suffice to prove wire attempts.” Network stub required.
45. “An HTTP timeout proves the remote side did not commit.” No.
46. “Retrying POST is just like retrying GET.” Needs idempotency and replayability.
47. “`http.client.requests` equals `integration.operation.duration`.” Different scopes.
48. “Spring `CLIENT_ERROR`/`IO_ERROR` are origin HTTP statuses.” They are fallback labels.
49. “Operation metrics alone suffice; attempts are unnecessary.” Misses early dependency degradation.
50. “Attempt metrics alone suffice; operations are unnecessary.” Fails to measure true user experience.

## 40. Production Checklist

### 40.1. Definitions and Boundaries

- [ ] Fixed business operation names per gateway/adapter.
- [ ] Defined start/end boundaries, timeouts, SLO denominator, and final outcomes.
- [ ] Business success does not rely solely on HTTP 2xx.
- [ ] One logical operation emits exactly one final outcome metric.
- [ ] Dependency logical calls are separated from overall business workflows.
- [ ] Retry policy and HTTP/transport metrics have distinct names and scopes.
- [ ] Fallbacks and unknown outcomes are tracked explicitly without inflating success.
- [ ] Inventory documented for retry layers across client/transport/proxy/mesh.

### 40.2. Retries, Deadlines, and Correctness

- [ ] Resilience4j `maxAttempts` vs. Reactor `maxRetries` semantics understood.
- [ ] Per-attempt timeout separated from total operation deadline.
- [ ] Sensible retry budgets, backoff+jitter, `RateLimiter`, and `Bulkhead`.
- [ ] `retry scheduled` separated from `executed`/`network send`.
- [ ] 429/503 `Retry-After` parses seconds/date and respects remaining deadline.
- [ ] HTTP statuses 400/401/403/404/409/412/422 are not blindly retried.
- [ ] POST side effects enforce stable idempotency keys, replayable bodies, and reconciliation.
- [ ] Cancellation/timeout never assumed to roll back the server.
- [ ] Nested auto-retries cannot multiply attempts past quota.
- [ ] Metrics/alerts detect retry amplification and p99 increases.
- [ ] Circuit breaker/bulkhead rejections never fabricate HTTP statuses.

### 40.3. Observability and Data

- [ ] Spring `RestClient`/`WebClient` `ObservationRegistry` attached properly at runtime.
- [ ] `ObservationHandler`s/`MeterRegistry` not registered twice.
- [ ] Manual operation instrumentation wraps outside retries.
- [ ] Reactor `Timer.Sample` created on subscription, not `Mono` construction.
- [ ] `doFinally`/cancel/error paths do not double-count operations.
- [ ] HTTP attempts and network origin metrics are not conflated.
- [ ] OTel HTTP per-send semantics applied where supported.
- [ ] No duplicate nested logical HTTP `CLIENT` span.
- [ ] `INTERNAL` business spans carry causal context where needed.
- [ ] Trace sampling is not the SLO source of truth.
- [ ] Prometheus labels exclude raw IDs, URL queries, tokens/cookies/PII.
- [ ] URI templates, partner names, and outcome enums have bounded cardinality.
- [ ] Histogram units/buckets/windows verified for p95/p99 at the right scope.
- [ ] Started/completed/in-flight metrics interpreted properly across time windows.
- [ ] Durable job/operation ledger exists where post-crash state is needed.

### 40.4. Testing and Operations

- [ ] HTTP stub tests 200, 503→200, 503→503→503 with exact counts.
- [ ] Tested 429 + `Retry-After` and cancellation during backoff.
- [ ] Tested that 404/409/422 are not retried by generic predicates.
- [ ] Tested POST unknown outcome, idempotency, and reconciliation.
- [ ] Micrometer test sums all `Timer` series across status/outcome tags.
- [ ] Tested reactive cold publisher, double subscribe, `Mono.cache`, and cancellation.
- [ ] Trace counts match instrumentation capabilities, separate from stub wire counts.
- [ ] Verified hidden retry behavior across redirects/caches/proxies.
- [ ] Large streaming responses/cancellations leak zero buffers or connections.
- [ ] Tested multi-user credential isolation and redaction.
- [ ] Dashboard displays operation SLO, attempt failures, retries, and pool capacity.
- [ ] Alerts separate business impact from early dependency warnings.
- [ ] Runbook explains how to throttle retry budgets during upstream overload.
- [ ] Re-verify metric names and semconv when upgrading Micrometer/OTel/HTTP clients.

## 41. Self-Check Questions and Exercises

1. Define business operation, retry attempt, HTTP exchange, wire send, and origin request.
2. If 100 operations have 70 first-attempt successes, 20 second-attempt successes, and 10 failures after three attempts, compute successful operations, HTTP attempts, and retry amplification.
3. Why does `90/140 HTTP 2xx` not equal `90/100 business success`?
4. A GET returns 503 then 200: by how much should the operation failure counter increment?
5. A POST times out after the remote side already committed: before reconciliation, which outcome should be recorded?
6. How do `Idempotency-Key`, trace ID, operation ID, and attempt ID differ in scope and lifetime?
7. How many extra retries does Resilience4j `maxAttempts(3)` allow?
8. What is the maximum number of subscriptions/attempts for Reactor `Retry.backoff(2,...)` on an eligible cold source?
9. Does Resilience4j's `onRetry` event prove the next HTTP request was sent?
10. Does library metric `successful.with.retry` count retry executions or extra network requests?
11. Where should `Timer.Sample` sit in `RestClient` + Retry decorator to measure one logical operation?
12. Why is `Mono.defer` useful for timing per subscription in `WebClient`?
13. What bug occurs if two `Mono` subscribers share a single `Timer.Sample`?
14. How does placing `doFinally` before `retryWhen` differ from placing it after?
15. When can an HTTP 200 produce operation `failed_validation`?
16. Does Spring `http.client.requests` always equal requests reaching the origin?
17. Why might `ObservationRegistry.create()` emit no metrics?
18. Why should tests sum `meters.find("http.client.requests").timers()` instead of reading just one timer?
19. What does OTel HTTP span semantics recommend when a client has per-wire-send hooks?
20. Should you wrap per-send HTTP `CLIENT` spans inside an additional logical HTTP `CLIENT` span?
21. How does an `INTERNAL` business span differ in meaning from an HTTP client span?
22. Does `http.request.resend_count` cover only Resilience4j retries, or also redirects?
23. What bias does trace sampling introduce if span counts are used for SLOs?
24. Which fields must never enter Prometheus metric labels?
25. When should an operation timer include queueing, backoff, and body decoding?
26. Why does HTTP attempt p95 not represent user-perceived latency p95?
27. With parallel fan-out, can you sum span durations to calculate total latency?
28. How can retries inflate QPS and increase upstream 429 responses?
29. When two retry layers each allow three attempts, what is the simple worst-case wire send count?
30. How does an HTTP cache hit affect OkHttp application interceptor vs. network interceptor counts?
31. When a CDN serves cached content, does the application still issue an HTTP request to the CDN?
32. Which metrics should count CircuitBreaker OPEN and bulkhead rejections?
33. How do you distinguish `retry_scheduled` from `retry_executed`?
34. When a caller cancels during backoff, what are the final operation outcome and executed attempt count?
35. Design a `MockWebServer` 503→200 test and name three counters to assert.
36. Design a Resilience4j `maxAttempts=3` test to catch off-by-one errors.
37. Design a `StepVerifier` virtual-time test for cancellation between two attempts.
38. Why can two HTTP status tags create two Micrometer timer series?
39. When DTO parsing fails after HTTP 200, what do HTTP metrics and operation metrics record?
40. When a service mesh retries invisibly, can you deduce origin requests from Spring client spans alone?
41. When OTel semantic conventions migrate versions, which metric names/units can change?
42. Design a payment client dashboard covering operation, retry, HTTP, and pool metrics.
43. Set a retry budget keeping origin load under 1,100 requests/s given 1,000 business ops/s.
44. Define an SLO for `createOrder` returning 202 and completing via callback.
45. Design a trace for a scheduled job with no incoming HTTP span that retries three times.
46. Why can operation completed metrics be lost on a pod hard-kill?
47. Should intentional caller cancellation mark an HTTP client span as error by default?
48. Design a redaction test using `Authorization`, `Cookie`, signed URLs, and response bodies.
49. Outline a runbook when amplification jumps from 1.1 to 2.8 in one hour.
50. Why is increasing retries not the universal solution to upstream overload?

### 41.1. Data Analysis Exercise with Guided Answers

A system records over 10 minutes:

```text
Operations completed = 10,000
Operations success   = 9,700
Operations final fail= 300
HTTP facade attempts = 13,000
HTTP 2xx attempts    = 9,700
HTTP 429 attempts    = 800
HTTP 5xx attempts    = 2,500
```

Compute:
- Operation success ratio = `9700/10000 = 97%`.
- HTTP 2xx attempt ratio = `9700/13000 ≈ 74.6%`.
- Observed attempt amplification = `13000/10000 = 1.3` **strictly under the assumption that each operation has one outbound dependency chain and every attempt is counted**.
- HTTP 429 ratio = `800/13000 ≈ 6.15%`.
- HTTP 5xx ratio = `2500/13000 ≈ 19.23%`.
- Operation final failure = 3%.

These numbers alone do not tell you **how many operations actually retried**, how many proxy auto-resends happened, or operation latency, because attempts-per-operation distribution and duration histograms are missing. Propose two additional metrics to compute retry rescue rate and user-perceived p95.

## 42. Official References

- **Spring Framework 6.2 — Observability Support:** `http.client.requests`, `RestClient`/`WebClient`, `ObservationRegistry`, and tags. https://docs.spring.io/spring-framework/reference/6.2/integration/observability.html
- **Spring Framework — REST Clients:** `RestClient` request factories, response/error handling, interceptors. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** outbound reactive HTTP API, request/response lifecycle. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework — WebClient Exchange:** `exchangeToMono`, status and body consumption/release. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Micrometer — Observation Introduction:** `ObservationRegistry`/handlers, start/stop/error/scope. https://docs.micrometer.io/micrometer/reference/observation/introduction.html
- **Micrometer — Timers:** `Timer.Sample`, histograms, percentiles/count/totalTime. https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- **Micrometer — Counters:** counter rates and why timer count differs from another counter. https://docs.micrometer.io/micrometer/reference/concepts/counters.html
- **Micrometer — Context Propagation:** context handoff across threads/reactive flows. https://docs.micrometer.io/context-propagation/reference/
- **Resilience4j — Retry:** `maxAttempts` includes initial call, wait, retry predicates, and event publisher. https://resilience4j.readme.io/docs/retry
- **Resilience4j — Micrometer:** Retry metrics, outcome categories, and `TaggedRetryMetrics`. https://resilience4j.readme.io/docs/micrometer
- **Project Reactor — Retry API:** `Retry.backoff` max retries, filtering, and exhaust behavior. https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html
- **Project Reactor — Mono API:** `defer`, `retryWhen`, `doFinally`, cancellation, and `cache` semantics. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **Project Reactor — Testing:** `StepVerifier` and virtual-time retry tests. https://projectreactor.io/docs/core/release/reference/testing.html
- **OpenTelemetry — HTTP Span Semantic Conventions:** client send spans, `http.request.resend_count`, redirects, intentional cancellations, and span status. https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- **OpenTelemetry — HTTP Metric Semantic Conventions:** `http.client.request.duration` and stable HTTP attributes. https://opentelemetry.io/docs/specs/semconv/http/http-metrics/
- **OpenTelemetry — HTTP Semconv Migration:** old/new metric names, units, and opt-in mode. https://opentelemetry.io/docs/specs/semconv/non-normative/http-migration/
- **W3C Trace Context:** `traceparent` and `tracestate` propagation. https://www.w3.org/TR/trace-context/
- **Prometheus — Histograms and Summaries:** aggregation and `histogram_quantile` caveats. https://prometheus.io/docs/practices/histograms/
- **Java SE 17 — java.net.http.HttpClient:** synchronous/asynchronous send, `BodyHandlers`, redirects, and client lifecycle. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE 17 — HttpRequest.Builder:** request URI, method, timeout, body publisher. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **OkHttp — Interceptors:** application vs. network interceptors, redirects, and caching. https://square.github.io/okhttp/features/interceptors/
- **OkHttp — EventListener:** DNS, connection, TLS, headers/body, and failure events. https://square.github.io/okhttp/features/events/
- **Apache HttpClient 5 — HttpClientBuilder:** automatic retries, protocol/exec interceptors, redirects, and configuration. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html
- **RFC 9110 — HTTP Semantics:** safe/idempotent methods, 429/503, `Retry-After`, and status codes. https://www.rfc-editor.org/rfc/rfc9110
- **OWASP — Logging Cheat Sheet:** sensitive data masking and logging injection prevention. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- **OWASP — SSRF Prevention Cheat Sheet:** outbound destination and redirect restrictions. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html

## 43. Summary: Each Observation Layer Answers a Different Question

| Layer | Question | How to measure |
|---|---|---|
| **Business operation** | Did the user/business finally receive a valid result within the deadline? | One outcome and end-to-end timer per operation |
| **Retry policy** | How many extra attempts occurred, and how many recovered or exhausted quota? | Retry events, executed retries, recovered/exhausted categories |
| **HTTP client/transport** | Which exchanges/wire sends actually executed and what errors hit them? | Spring `http.client.requests`, network hooks, proxy/origin metrics |

**Key takeaway:** A `503` on the first attempt **is not a final business failure** if a subsequent attempt returns a valid result; likewise, a `200` is not a business success if DTO/validation/commit fails. **Measure SLOs at the operation boundary**, while using **HTTP attempts to observe upstream health and retry amplification**. Resilience4j `maxAttempts` differs from Reactor `maxRetries`; `retry scheduled` is not a network send; traces must preserve causal context without duplicating HTTP `CLIENT` spans. Establish **one measurement owner** per scope, enforce retry budgets/deadlines, and verify numbers with HTTP stubs plus failure/cancellation tests—that is the foundation of reliable request observability.
