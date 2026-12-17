# Distinguishing Timeout, Retry, Circuit Breaker, Bulkhead, and Rate Limiter

An HTTP integration application can face many types of failure: an upstream fails to reply on time, a gateway returns **503 Service Unavailable**, a partner system returns **429 Too Many Requests**, a slow endpoint saturates the connection pool, or a prolonged outage causes callers to keep piling requests onto an already overloaded service. Simply increasing timeouts or adding retries cannot solve every situation. In fact, an unbounded retry configuration can amplify an incident.

Five mechanisms are frequently used together, yet each has a **different objective**:

- **Timeout / deadline** limits how long work is allowed to wait.
- **Retry** re-attempts an operation that is recoverable and safe to replay.
- **Circuit breaker** temporarily stops sending new calls when error/slow-call history indicates upstream trouble.
- **Bulkhead** isolates and limits concurrent work so one slow component cannot consume all resources needed by others.
- **Rate limiter** caps the rate at which requests are admitted/sent per unit time or quota.

This lesson belongs to the **Circuit Breakers and Isolation** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, aiming to design reliable HTTP clients: from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and abnormal network testing. This section focuses on **separating boundaries of responsibility and coordinating overload-protection policies**, applicable to JDK HttpClient, OkHttp, Spring RestClient, and WebClient.

After this lesson, you will be able to:

1. Explain when to use a timeout, retry, breaker, bulkhead, or rate limiter rather than misusing one mechanism in place of another.
2. Distinguish HTTP statuses **429/503/504** from DNS/TCP/TLS errors, local timeouts, deserialization errors, and domain errors like 400/409.
3. Design retries with **idempotency, Retry-After, exponential backoff, jitter, max attempts, retry budget, and overall deadline**.
4. Describe the **CLOSED → OPEN → HALF_OPEN** state machine of a circuit breaker and what failure-rate/slow-call-rate measurements mean.
5. Choose between semaphore and thread-pool bulkheads based on workload; avoid blocking Netty event loops or creating unbounded queues.
6. Distinguish concurrency limits from requests/second limits, and recognize when distributed quotas across instances are needed.
7. Order mechanisms cleanly to measure logical operations vs. attempts, avoid misrecording breaker failures, and prevent multi-hop retry amplification.
8. Test overload, self-recovery, cancellation, and resource protection using socket-backed mock servers.

> **Technology scope:** Examples use Java 17+, Spring Framework 6.x, Reactor Core, Resilience4j 2.x, and compatible HTTP transports where specified. APIs and auto-configuration depend on Spring Boot/Resilience4j versions; check your project's JavaDoc/BOM before use. Numbers such as 10 calls, 100 requests/second, or 2 retries are **illustrative assumptions**, not default production thresholds. The host `api.example.com` is an example address only.

## 1. Five Mechanisms Answer Five Different Questions

| Mechanism | Question it answers | Unit of limit | Primary signal | If missing |
| --- | --- | --- | --- | --- |
| **Timeout** | "How long at most will I wait?" | Time/phase/call | Clock, stage duration, deadline | Requests can hang past SLA. |
| **Retry** | "Is this error worth trying again?" | Attempt count and total retry budget | Recoverable exception/status | Transient glitches cause unnecessary failures. |
| **Circuit breaker** | "Upstream looks broken; should we keep calling it?" | State based on observation window | Failure/slow-call rate and sample size | Keeps piling load onto failing downstream. |
| **Bulkhead** | "How many operations may run concurrently?" | In-flight operations/permits/threads | Concurrency, queue fullness | One slow upstream exhausts all threads/connections. |
| **Rate limiter** | "How many requests are allowed over time?" | Request tokens/quota per interval | Requests/s or quota | Exceeds rate limits, triggering 429/throttling. |

**Do not use timeouts to replace a bulkhead.** Even if each call has a 5-second timeout, an application can still start 10,000 concurrent calls, exhausting pools and memory. **Do not use a bulkhead to replace a rate limiter.** A semaphore allowing only 10 concurrent calls can still emit thousands of requests/second when upstream responds very quickly.

### 1.1. Layered Protection Flow Diagram

~~~mermaid
flowchart TD
    A["Business caller and overall deadline"] --> B["Admission: rate limiter / bulkhead"]
    B --> C{"Does circuit breaker permit?"}
    C -->|No: OPEN| D["Fail-fast or valid fallback"]
    C -->|Yes| E["HTTP attempt with timeout"]
    E --> F["DNS / pool / TCP / TLS / HTTP"]
    F -->|"Success"| G["Validate response and return result"]
    F -->|"Error / timeout"| H{"Safe to retry? Budget left?"}
    H -->|Yes| I["Backoff + jitter + Retry-After"]
    I --> B
    H -->|No| J["Return semantic error"]
~~~

This diagram shows **one possible arrangement**, not a mandatory order across all libraries. Where bulkheads and rate limiters sit relative to retries has major impact: each attempt might request fresh quota, or one logical operation might hold a permit across backoff. We will analyze this in detail later.

### 1.2. Distinguishing One Logical Operation from HTTP Attempts

A logical operation **getInventory("SKU-42")** might execute:

~~~text
Logical operation: GET inventory/SKU-42, overall deadline 3s
  Attempt 1 -> HTTP 503
  Backoff 200ms
  Attempt 2 -> HTTP 200
Result: success; 1 logical operation, 2 HTTP attempts.
~~~

**Overall timeout** usually applies across the entire logical operation; **per-attempt timeout** applies to one network request. **Rate limiters** may count per HTTP attempt to protect upstream; **bulkheads** may bound attempts or logical operations; **breakers** may measure individual attempts or final outcomes depending on decorator placement. If metrics blur these concepts, a retried success might be misread as "upstream is always healthy."

## 2. Picking the Right Mechanism from Real Symptoms

| Symptom | Mechanism to examine first | Additional factors |
| --- | --- | --- |
| A request hangs indefinitely; upstream never finishes response body. | **Read timeout and overall deadline**. | Cancel/cleanup response, streaming limit. |
| Occasional GET hits 502 for 100 ms then recovers. | **Bounded retry**. | Jitter, idempotency, deadline, breaker. |
| 90% of requests to payment gateway consistently get 503. | **Circuit breaker** to fail-fast with sufficient evidence. | Backoff, rate limiter, safe fallback. |
| 20 long stream exports block all threads/pools serving lookups. | **Bulkhead/isolation**. | Separate pools, cap downloads, cancellation. |
| Partner API allows 100 requests/second; client sends 500 requests/second. | **Rate limiter**. | Per-API-key quota, Retry-After, distributed coordination. |
| HTTP 429 with `Retry-After: 30`. | **Rate limiter and hint-respecting retry policy**. | Deadline and quota checks. |
| Pool acquire timeouts rise as concurrent calls increase. | **Bulkhead/admission control**, response body cleanup, pool sizing. | Do not immediately retry when local pool is saturated. |
| POST times out after sending body; server may have created order. | **Deadline + idempotency/reconciliation**. | Never auto-retry without deduplication guarantees. |
| Persistent DNS/TLS misconfiguration. | **Error classification and config fix**. | Breaker can shed load, but retries will not fix a bad certificate. |

None of these five mechanisms solve **SSRF, auth, validation, encryption, or upstream's own circuits**. Even with breakers and limiters, the HTTP client must validate URIs, redirects, TLS certificates, and avoid leaking `Authorization` headers to untrusted hosts.

## 3. Timeout: Protects Time, Does Not Cap Load Automatically

A timeout is a limit on how long to wait; in practice an HTTP call spans several distinct phases:

~~~text
Start logical call
  -> admission queue / bulkhead wait
  -> HTTP pool acquire wait
  -> DNS resolution
  -> TCP connect
  -> TLS handshake
  -> upload request headers/body
  -> wait response headers
  -> read response body
  -> decode/validate
  -> maybe retry + backoff
End logical call
~~~

| Timeout | Primary scope | Common issue if misconfigured/missing |
| --- | --- | --- |
| **Pool acquisition timeout** | Waiting for a connection from the pool. | Internal backlog exhausts caller SLA before any request goes out. |
| **Connect timeout** | TCP connection establishment. | Thread/operation hangs on unreachable network. |
| **TLS handshake timeout** | TLS handshake, transport-dependent. | Peer accepts TCP but never completes TLS. |
| **Read/response timeout** | Waiting for response data, potentially idle interval. | Server stops sending body while call stays open. |
| **Write/upload timeout** | Waiting on network writes or upload progress. | Large body upload stalls because peer stops reading. |
| **Per-attempt timeout** | One HTTP attempt. | One slow attempt stalls the retry loop. |
| **Overall deadline** | Entire logical operation, including retries/backoff if placed properly. | Total elapsed time exceeds SLA even though each attempt met its own timeout. |

### 3.1. A Timeout Is Not HTTP 408 or 504

- **HTTP 408 Request Timeout** is a status returned by an HTTP peer.
- **HTTP 504 Gateway Timeout** is a status returned by a gateway when upstream fails to respond in time.
- **Client connect/read timeout** is usually a transport error with no real HTTP status.
- **Bulkhead/limiter rejection** is a local admission failure and can occur before opening a TCP connection.
- **Circuit breaker OPEN** is an application-side rejection; it is not an HTTP 503 response from upstream.

If a gateway translates local errors into a 503 response for **its own callers**, it must still preserve the **original `failure_kind`** in metrics and error objects. Never let a pool misconfiguration show up in stats as "partner returned 503."

### 3.2. Overall Deadline Covering Multiple Attempts

Suppose a GET has a 2-second response timeout, policy allows up to three attempts, and backoff between attempts is 500 ms:

~~~text
Attempt 1: wait 2.0s -> timeout
Backoff 1: 0.5s
Attempt 2: wait 2.0s -> timeout
Backoff 2: 0.5s
Attempt 3: wait 2.0s -> timeout
Total: ~7.0s, excluding pool/connect/decode.
~~~

If the SLA is 3 seconds, an **overall 3-second deadline** must cap the entire retry loop. A good approach is computing the **remaining deadline** before each attempt and bounding waits across bulkhead, rate limiter, pool, connect, retry delay, and response read.

### 3.3. WebClient Example: Timeout Placed Outside Retry

~~~java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<ProductDto> result = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .bodyToMono(ProductDto.class)
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(error ->
                        error instanceof WebClientResponseException ex
                                && (ex.getStatusCode().value() == 502
                                || ex.getStatusCode().value() == 503
                                || ex.getStatusCode().value() == 504)))
        .timeout(Duration.ofSeconds(3));
~~~

**`Retry.backoff(2, ...)`** means at most **two retries after the initial attempt**. **`timeout(3s)`** sits **after `retryWhen`**, thus covering the entire publisher including attempts and backoff. This code deliberately **does not retry every exception**, does not retry 400/401/404/409, and does not automatically replay POST. It does not yet handle `Retry-After`; the retry section below adds necessary policies.

With synchronous RestClient/JDK HttpClient/OkHttp, transport-level timeouts do not automatically cover an application-written retry loop. If using a thread waiting on a Future to enforce an overall deadline, cancel/interrupt may be best effort; it **does not guarantee** the server stops processing or resources release immediately.

### 3.4. Timeout Is Not a Circuit Breaker

A request taking 2 seconds does not prove upstream is broken. Threads might be blocked on pools, DNS, local CPU saturation, or an overly aggressive caller deadline. If a breaker records **all timeouts** as upstream failures, it can open due to the **client's own configuration**. Classify the cause, route, and layer behind timeouts before counting them in a breaker.

## 4. Retry: Only Re-Attempt When Recoverable and Safe

Retries generate extra HTTP attempts to survive transient faults, but **are not a cure for every exception**. For each attempt, answer:

1. **Is the error recoverable?** 502/503/504 may be transient; 400, 401, 403, 409, 412, and JSON decode errors usually require fixing conditions.
2. **Is the method/operation safe to replay?** GET/HEAD are typically easy to retry; POST/PUT/DELETE require checking idempotency and the API contract.
3. **Is the request body replayable?** A one-shot `InputStream` may not be replayable.
4. **Is there a server-supported idempotency key?** Adding a header unilaterally creates no guarantee.
5. **Do overall deadline and retry budget remain?** Do not start an attempt doomed to miss the deadline.
6. **Is there a valid `Retry-After`?** Do not retry earlier than requested by the partner.
7. **Could multiple instances retry simultaneously?** Use exponential backoff + jitter and bound system-wide retries.

### 4.1. Retryability Depends on More Than HTTP Status Codes

| Scenario | Recommended policy | Why |
| --- | --- | --- |
| GET + HTTP 502/503/504 | Bounded retry if deadline remains and upstream can recover. | Gateway/server fault may be short-lived. |
| GET + HTTP 429 | Retry after `Retry-After` if deadline/quota permit. | Immediate retry will keep getting throttled. |
| GET + HTTP 404 | Usually do not retry; sometimes poll per eventual-consistency contract. | Missing resources rarely turn successful through blind retries. |
| GET + HTTP 400/401/403 | Do not unconditionally retry the same request. | Invalid input/auth/permission. |
| HTTP 501 Not Implemented | Do not retry merely because it is 5xx. | Server normally still lacks support for the operation. |
| POST order creation + 504 or client timeout | Outcome unknown; do not retry without deduplication guarantees. | Server may have committed before response was lost. |
| Connect timeout before sending body | May consider retry after classifying cause. | Still needs deadline, DNS/TLS policy, and storm avoidance. |
| Pool acquire timeout | Usually do not retry immediately; inspect local capacity. | Retrying worsens pending queues. |
| Malformed codec/JSON | Do not retry by default. | Contract mismatches rarely heal on repetition. |

**HTTP method semantics do not replace business contracts.** PUT and DELETE are defined as idempotent by specification, yet partner APIs may attach side effects, or requests may carry `If-Match`/sequence conditions requiring fresh state. POST can be retried if the server supports an **idempotency key** with clear scope and retention.

### 4.2. Exponential Backoff and Jitter

An illustrative formula:

\[
\text{backoff}_k=\min(B_{\max},\,B_0 2^{k-1})
\]

With base delay \(B_0=200\text{ ms}\) and maximum \(B_{\max}=2\text{ s}\):

| Retry attempt | Nominal backoff | With jitter |
| --- | ---: | --- |
| 1 | 200 ms | Pick a value per defined policy. |
| 2 | 400 ms | Prevent all clients from retrying at exactly 400 ms. |
| 3 | 800 ms | Continue spacing attempts. |
| 4 | 1,600 ms | Ensure overall deadline is not exceeded. |
| 5 onward | Max 2,000 ms | Still requires max attempts and budget. |

**Jitter** prevents instances from retrying in lockstep. Never apply jitter in a way that retries **earlier than a valid `Retry-After`** requested by the server.

### 4.3. `Retry-After` Is a Signal from the Server

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2015 07:28:00 GMT
~~~

This header can be a **non-negative decimal number of seconds** or an **HTTP-date**. When retrying is allowed, use the rule:

\[
\text{delay}=\max(\text{local backoff with jitter},\ \text{valid Retry-After})
\]

If the server asks to wait **30 seconds** while the deadline is **2 seconds**, fail the logical call or schedule a stateful deferred job if business rules allow. Do not shrink the delay to 1 second "just to try your luck." Validate HTTP-dates, cap absurdly large values to avoid overflow, and avoid negative delays for dates in the past.

### 4.4. Retry Storms and Retry Amplification

~~~mermaid
flowchart LR
    A["Upstream begins slowing down"] --> B["Client requests time out"]
    B --> C["Immediate simultaneous retries"]
    C --> D["More attempts hit upstream"]
    D --> E["Queues grow, latency rises"]
    E --> B
~~~

Suppose a logical request traverses **gateway A**, **service B**, and **client C**. If each layer retries twice more, the worst case can generate **3 × 3 × 3 = 27 attempts** at the final tier for one incoming request. Usually **one layer should own retries** for a given error class, bounding budgets and propagating a shared deadline.

Do not stuff retry loops inside RestClient or WebClient **status handlers**. Status handlers should classify structured responses, while the retry layer evaluates method, idempotency, body replay, `Retry-After`, quota, and deadline.

## 5. Circuit Breaker: Protection When Upstream Shows Prolonged Failure

A **circuit breaker** is neither a timeout nor a retry scheduler. It observes call outcomes and **blocks most new calls** when failures or slow calls exceed thresholds over a meaningful window. This allows the application to fail fast, spare the partner system from futile traffic, and free capacity for other work.

### 5.1. The Classic Three States

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call rate exceeds threshold after min samples
    OPEN --> HALF_OPEN: Wait duration elapsed, probes permitted
    HALF_OPEN --> CLOSED: Probes indicate upstream recovered
    HALF_OPEN --> OPEN: Probes still failing/slow
~~~

| State | Behavior | Sends requests to upstream? |
| --- | --- | --- |
| **CLOSED** | Allows requests through, updates sliding window with outcomes. | Yes, unless rejected by another layer. |
| **OPEN** | Rejects almost immediately; stops piling on load. | No for breaker-blocked calls. |
| **HALF_OPEN** | Allows a **limited number of probes** to check if upstream is healthy. | Only permitted probes. |

Some implementations such as Resilience4j also include special states (**DISABLED**, **FORCED_OPEN**, **METRICS_ONLY**) for operations/testing. Do not assume these special states are mandatory across every circuit breaker.

### 5.2. Failure-Rate Thresholds Must Pair with Minimum Samples

Suppose configuration:

~~~text
slidingWindowSize = 20 calls
minimumNumberOfCalls = 10 calls
failureRateThreshold = 50%
waitDurationInOpenState = 30s
permittedNumberOfCallsInHalfOpenState = 3
~~~

After **2 failures out of 2 calls**, the breaker **should not jump to OPEN** before reaching `minimumNumberOfCalls=10`. Once enough samples exist—for instance **6/10 calls counted as failures**—the 60% failure rate exceeds 50%, so the breaker can OPEN per rule.

These values depend on real configuration. If the threshold is 50% and the application only receives 5 requests per hour, consider time-based windows and sample requirements; a breaker opening prematurely on sparse data can obscure real behavior.

**A sliding window is not a concurrency limit.** Count-based or time-based breakers record completed call outcomes to make decisions; they do not cap simultaneous in-flight requests. Even when CLOSED, 10,000 concurrent calls can still launch without a bulkhead or rate limiter.

### 5.3. Slow-Call Rate vs. Timeout

A breaker can record **slow calls** when execution exceeds a threshold, even if the final status is 200. Distinguish carefully:

- **Slow call**: completes past the breaker's duration threshold, possibly succeeding.
- **Timeout**: caller decides to stop waiting, usually throwing an exception or cancelling.
- **HTTP 503**: real upstream response status.
- **Pool acquire timeout**: may never have sent anything upstream; local capacity error.
- **Circuit breaker rejection**: new call blocked at client; no upstream request.

If all local queue delays count as "upstream slow," the breaker might OPEN simply because the client's own pool is too small. Define the measurement boundary clearly: measure **from requesting the bulkhead** or **from acquiring a connection and sending the request**? There is no universal answer; what matters is that metrics and policy share the same definition.

### 5.4. Resilience4j CircuitBreaker Example

~~~java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig.SlidingWindowType;

CircuitBreakerConfig config = CircuitBreakerConfig.custom()
        .slidingWindowType(SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallRateThreshold(70.0f)
        .slowCallDurationThreshold(Duration.ofSeconds(2))
        .waitDurationInOpenState(Duration.ofSeconds(30))
        .permittedNumberOfCallsInHalfOpenState(3)
        .recordException(error ->
                error instanceof PartnerTransientHttpException)
        .build();

CircuitBreaker breaker = CircuitBreaker.of(
        "catalog-http", config);
~~~

**`PartnerTransientHttpException`** is an integration-defined exception thrown only for errors classified as transient; this example intentionally avoids counting every `RuntimeException` as an upstream error. If upstream has specific network errors to count, extend the predicate deliberately. Depending on version, Resilience4j also supports `ignoreExceptions` or predicates; do not attach validation/domain errors to failure rates.

To wrap a synchronous supplier with the breaker:

~~~java
import java.util.function.Supplier;

Supplier<ProductDto> original = () -> fetchProductFromUpstream("SKU-42");

Supplier<ProductDto> guarded =
        CircuitBreaker.decorateSupplier(breaker, original);

ProductDto result = guarded.get();
~~~

**`fetchProductFromUpstream`** is the gateway function making the actual HTTP call. When OPEN, the guard may throw **`CallNotPermittedException`** before calling `original`. **This exception is not an HTTP status from upstream**; track it separately, e.g., as **`breaker_rejected`**.

### 5.5. HALF_OPEN Is a Limited Trial Phase

Once the OPEN duration expires, the breaker normally does not unleash all requests at once. It enters HALF_OPEN and grants a limited number of probe calls. If probes succeed quickly enough per threshold, the breaker can become CLOSED; if they fail, it returns to OPEN.

**Do not treat OPEN 30 seconds as "sleep 30 seconds then automatically recover all requests."** Understand whether your implementation transitions actively or lazily on new calls, how many probes are allowed, whether slow probes time out, and how decisions behave before all probes finish.

### 5.6. Choosing Breaker Boundaries

| Breaker scope | Pros | Risks |
| --- | --- | --- |
| One breaker per entire upstream domain | Simple; prevents piling onto a common failing system. | One broken endpoint can block healthy ones. |
| One breaker per endpoint/operation group | Preserves isolation: `payment-write` separate from `payment-status-read`. | More breakers complicate metrics/config. |
| One breaker per URL with dynamic IDs | Almost always unsuitable. | High cardinality, insufficient samples per breaker, high memory. |
| One shared breaker across multiple upstreams | Usually discouraged. | Upstream A failing blocks healthy upstream B. |

Prefer stable **`upstream + operation group`** names: **`catalog-read`**, **`payment-create`**, **`payment-status`**. If every instance maintains its own breaker, one instance being OPEN does not mean the whole cluster is OPEN. This local-state behavior must be factored into multi-instance designs.

### 5.7. Breakers Do Not Replace Input Validation

If a service sends invalid IDs and repeatedly gets **400**, opening a breaker will not fix the IDs. If an mTLS certificate expires, a breaker may shed traffic during prolonged failure, yet you still need alerts and certificate renewal. A breaker is a **damage-containment mechanism**, not self-healing for all fault types.

## 6. Bulkhead: Limiting Concurrency and Isolating Resources

The name **bulkhead** comes from watertight compartments on a ship: one flooded compartment does not sink the whole vessel. In software, a bulkhead **bounds the number of operations competing for resources** of a downstream or business group so they cannot starve threads, connection pools, CPU, or queues for everything else.

### 6.1. Semaphore Bulkhead vs. Thread-Pool Bulkhead

| Aspect | **Semaphore bulkhead** | **Thread-pool bulkhead** |
| --- | --- | --- |
| Mechanism | Bounds concurrent calls using permits. | Uses a dedicated worker thread pool and bounded queue. |
| Best suited for | Sync or async calls with clear permit lifecycles; reactive if acquire/release is non-blocking. | Blocking tasks needing isolation off caller threads. |
| Extra resources | Spawns no new threads. | Creates threads and queues needing monitoring. |
| When full | Rejects or waits up to policy limit. | Rejects when workers and queue reach capacity. |
| Risks | Holding permits too long, blocking on semaphore on event loop. | Long queues, context propagation, thread exhaustion. |
| Does not do | Does not add automatic rate limits or timeouts. | Does not turn blocking network calls non-blocking. |

A **thread-pool bulkhead** does not make a blocking HTTP transport truly non-blocking; it simply moves blocking work onto an isolated thread pool. With Spring WebClient/Reactor Netty, **never block the event loop** waiting for a permit. If using a semaphore in a reactive pipeline, use a non-blocking acquire/release strategy or appropriate module operator rather than blocking `acquire` on an event-loop thread.

### 6.2. Resilience4j Semaphore Bulkhead Example

~~~java
import java.time.Duration;
import java.util.function.Supplier;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;

BulkheadConfig config = BulkheadConfig.custom()
        .maxConcurrentCalls(12)
        .maxWaitDuration(Duration.ZERO)
        .build();

Bulkhead catalogBulkhead = Bulkhead.of("catalog-read", config);

Supplier<ProductDto> call =
        () -> fetchProductFromUpstream("SKU-42");

Supplier<ProductDto> guarded =
        Bulkhead.decorateSupplier(catalogBulkhead, call);

ProductDto product = guarded.get();
~~~

With **`maxConcurrentCalls(12)`**, at most 12 concurrent protected calls hold permits. **`maxWaitDuration(Duration.ZERO)`** configures a fail-fast policy when permits are exhausted. Rejected calls may throw **`BulkheadFullException`**, **not HTTP 429 or 503 from upstream**.

When the protected supplier completes or throws, the decorator releases the permit per the synchronous lifecycle. For reactive/async operations, ensure permits **remain held until terminal signal/cancellation**, rather than releasing right when creating an incomplete `Mono` or `Future`.

### 6.3. A Bulkhead Is Not an HTTP Connection Pool

Suppose WebClient has **`maxConnections=20`** while a bulkhead permits only **12 concurrent logical GETs**:

- The bulkhead prevents launching too many requests into the pool.
- The pool manages physical sockets and transport pending acquisitions.
- With HTTP/2, 12 requests may share very few sockets.
- With streaming, how long a call holds a permit depends on the decorated scope; releasing the permit before reading the body finishes means the bulkhead does not actually cap in-flight downloads.

Conversely, a pool limited to 20 connections **is not equivalent** to a bulkhead of 20 logical operations: requests may wait on the pool, multiplex over HTTP/2, or perform multiple exchanges due to retries/redirects.

### 6.4. Partitioning Bulkheads by Business Group

~~~mermaid
flowchart TD
    A["OrderService"] --> B["Catalog read bulkhead: 12"]
    A --> C["Export download bulkhead: 3"]
    A --> D["Payment create bulkhead: 6"]
    B --> E["Catalog HTTP client / pool"]
    C --> E
    D --> F["Payment HTTP client / pool"]
~~~

A 5-minute export should not monopolize capacity meant for a 200 ms lookup SLA. However, if `catalog-read` and `export` have separate bulkheads yet share a pool with only 12 HTTP/1.1 connections, downloads can still occupy sockets and stall lookups. True isolation requires looking at **bulkheads, pools, upstream quotas, and any other shared resources**.

### 6.5. Wait for a Permit or Fail Fast?

A bulkhead can be configured to wait for a permit for a bounded duration, however:

- Time spent waiting for a permit **consumes the overall deadline**.
- If upstream is persistently slow, large queues only accumulate latency.
- If threads wait synchronously for permits, the system may run out of threads before protection kicks in.
- If the caller already cancelled, queued work should not start after deadline expiration.

For low-SLA request/response APIs, **fail-fast or very short waits** are easier to reason about. For durable background work, consider durable job queues and worker concurrency rather than turning in-memory HTTP pools/bulkhead queues into storage for tens of thousands of jobs.

### 6.6. `BulkheadFullException` Is Not Proof Upstream Is Broken

When a bulkhead rejects a request, upstream may have **received nothing at all**. Do not count every `BulkheadFullException` toward a circuit breaker's upstream health failure rate. If the breaker sits **outside the bulkhead**, configure appropriate ignore/local error mapping. Monitor **`bulkhead_available_permissions`**, rejected calls, and wait duration as local capacity metrics.

## 7. Rate Limiter: Protects Rate and Quota, Does Not Directly Cap In-Flight Calls

A rate limiter decides whether a request may start **based on frequency or quota**. A token-bucket limiter refills tokens at a steady rate; a fixed-refresh-period limiter grants quota per interval. Their burst semantics differ.

Suppose a partner allows **100 requests/second** per API key:

- A pool of just 10 connections can still generate over 100 requests/second if responses are very fast.
- A bulkhead allowing 10 concurrent calls can still start well over 100 calls within a second.
- A CLOSED breaker does not imply the partner permits arbitrary rates.
- Only a **rate limiter** directly enforces outbound start rates against quota.

### 7.1. Types of Rate Limits

| Model | Intuitive mechanism | Watch out for |
| --- | --- | --- |
| **Fixed window** | Permits N requests within a fixed window. | Bursting right across two window boundaries. |
| **Sliding window** | Counts requests over a rolling time window. | Needs state/precision suited to load. |
| **Token bucket** | Accumulates tokens at a rate, consuming one per request. | Allows controlled bursts up to bucket capacity. |
| **Leaky bucket** | Smooths output into a steady consumption rate. | May enqueue requests requiring bounded wait. |
| **Resilience4j RateLimiter** | Grants quota per refresh period per configuration. | Not automatically a distributed limiter or cluster-wide token bucket. |

**Per-API-key rate limits** differ from per-instance or per-route limits. If 10 instances each configure **100 requests/second**, total outbound rate can hit roughly **1,000 requests/second**, breaching partner quotas shared across the tenant/API key. You need a **distributed rate limiter**, per-instance allocated budgets, or a centralized egress layer.

### 7.2. Resilience4j RateLimiter Example

~~~java
import java.time.Duration;
import java.util.function.Supplier;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;

RateLimiterConfig config = RateLimiterConfig.custom()
        .limitForPeriod(100)
        .limitRefreshPeriod(Duration.ofSeconds(1))
        .timeoutDuration(Duration.ZERO)
        .build();

RateLimiter catalogLimiter = RateLimiter.of(
        "catalog-api-key", config);

Supplier<ProductDto> original =
        () -> fetchProductFromUpstream("SKU-42");

Supplier<ProductDto> limited =
        RateLimiter.decorateSupplier(catalogLimiter, original);

ProductDto product = limited.get();
~~~

**`limitForPeriod(100)`** and **`limitRefreshPeriod(1s)`** establish a quota within that limiter instance according to the library's algorithm, **without guaranteeing uniform spacing at exactly 100 requests/second**. **`timeoutDuration(Duration.ZERO)`** fails fast when no permit is available; rejected calls may throw **`RequestNotPermitted`** before sending an HTTP request.

If policy allows waiting for a rate-limit permit, wait time must fit within the overall deadline. Never hold a request at a limiter for 30 seconds when the caller only has 2 seconds left. Avoid stacking three long queues: application queue, limiter wait, and pool acquire pending.

### 7.3. Upstream HTTP 429 vs. Local Rate Limiter Rejection

| Scenario | Who rejects? | Does an HTTP response arrive? | Signal |
| --- | --- | --- | --- |
| **Local RateLimiter out of permits** | Client/gateway. | No upstream response needed. | `RequestNotPermitted` or domain capacity error. |
| **HTTP 429 Too Many Requests** | Upstream server/API gateway. | Yes. | Status 429; may include `Retry-After`. |
| **HTTP 503 under overload** | Upstream/proxy. | Yes. | Status 503; may include `Retry-After`. |
| **BulkheadFullException** | Local bulkhead. | Usually no. | Local concurrency rejection. |
| **CircuitBreaker OPEN** | Local breaker. | Not for blocked requests. | `CallNotPermittedException`. |

Never catch `RequestNotPermitted` and throw an exception claiming **"upstream HTTP 429."** If the application server itself returns 429 to its callers per its public API contract, distinguish clearly in logs/metrics between **your own 429 response** and a **429 received from upstream**.

### 7.4. Rate Limiters Must Respect Quota Scopes

Quotas may apply by:

- API key or tenant, not solely hostname.
- Entire endpoints or specific individual operations.
- Per-second, per-minute, or daily windows.
- Request count, byte volume, tokens, or weighted expensive operations.
- Region, IP, or account.
- Concurrent sessions **combined with** requests/second.

If upstream returns headers describing remaining quota/reset per contract, you can safely use them to inform limiter state. However, **never assume standardized header names across all APIs**, and never trust extreme reset values enough to stall threads or cause integer overflows.

### 7.5. Quotas, Bursts, and Fairness

A limit of **100 requests/second** does not guarantee upstream can survive **100 requests firing in a single millisecond**. When smoothing is needed, use token-bucket/leaky-bucket or appropriate pacing. When multiple tenants share a client, combine per-tenant limiters with a global cap so a noisy tenant cannot starve smaller ones.

Nor can a rate limiter fix a single request taking 90 seconds; for that you need timeouts and likely a bulkhead to bound in-flight work.

## 8. Order of Composition: One Swap Can Change All Semantics

When combining the five mechanisms, clarify **whether they protect the logical operation or individual HTTP attempts**. In many decorator libraries, outer layers execute first and delegate inward. Example:

~~~text
Caller
  -> Retry (may execute multiple attempts)
     -> Rate limiter (each attempt needs quota)
        -> Bulkhead (each attempt needs concurrency permit)
           -> Circuit breaker (observes each attempt)
              -> HTTP client (per-attempt timeout)
  -> Overall deadline spans entire logical operation
~~~

In this layout, a logical operation retried three times will:

- Consume **three rate limiter permits** because three HTTP attempts are issued.
- Acquire/release a separate **bulkhead permit** for each attempt.
- Contribute **three outcomes to the circuit breaker's sliding window**, e.g., 503, 503, 200.
- Spend total time across **three HTTP attempts plus two backoffs**.

If the circuit breaker sits **outside Retry**, it may observe only the **final outcome of the logical operation**, e.g., success after two transient failures. That makes the breaker's failure rate appear lower than the actual failing attempts upstream handled. Depending on goals, some systems want the breaker to measure **per-attempt upstream health**, while business dashboards track **logical success rate**. Make an explicit choice rather than relying on accidental decorator ordering.

### 8.1. Ordering Tradeoff Matrix

| Order / boundary | Behavior | Risk to avoid |
| --- | --- | --- |
| **Retry outside RateLimiter** | Each attempt can request fresh quota. | Accurate for outbound attempt limits, though retries can hit local limiter rejections; do not blindly retry rejections. |
| **RateLimiter outside Retry** | Logical call requests quota once. | One call retrying three times hits upstream three times while counting as one local quota unit. |
| **Retry outside Bulkhead** | Permits can release between backoffs. | Other attempts interleave; still needs max retries/overall limit. |
| **Bulkhead outside Retry** | One logical operation holds a permit across retries/backoff. | Reduces effective capacity during long backoffs, though bounds in-progress operations. |
| **Breaker inside Retry** | Breaker observes each attempt. | Can OPEN mid-logical-call; subsequent retries may be blocked. |
| **Breaker outside Retry** | Breaker can observe final outcome. | Masks transient upstream faults hidden by retries. |
| **Timeout outside Retry** | Total duration is capped. | Requires propagating cancellation to running attempts. |
| **Timeout inside Retry** | Each attempt has its own limit. | Total time can breach SLA without an outer deadline. |

There is no single order right for every workload. For a system with tight API-key quotas needing the breaker to reflect **failing HTTP attempts**, **Retry → RateLimiter → Bulkhead → CircuitBreaker → HTTP** paired with an outer **overall deadline** is a clear starting point. Still check performance if a limiter consumes a token for a call subsequently blocked by an OPEN breaker; to fail fast before consuming quota, adjust breaker placement or inspect state while assessing metric impact.

### 8.2. Example Resilience4j Decorator Chain

Suppose the gateway already maps **502/503/504** to **`PartnerTransientHttpException`** and ignores domain errors:

~~~java
import java.time.Duration;
import java.util.function.Supplier;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.retry.Retry;
import io.github.resilience4j.retry.RetryConfig;

RetryConfig retryConfig = RetryConfig.custom()
        .maxAttempts(3)
        .waitDuration(Duration.ofMillis(200))
        .retryOnException(error ->
                error instanceof PartnerTransientHttpException)
        .build();

Retry retry = Retry.of("catalog-retry", retryConfig);

Supplier<ProductDto> rawAttempt =
        () -> fetchProductFromUpstream("SKU-42");

Supplier<ProductDto> protectedAttempt =
        CircuitBreaker.decorateSupplier(breaker, rawAttempt);
protectedAttempt =
        Bulkhead.decorateSupplier(catalogBulkhead, protectedAttempt);
protectedAttempt =
        RateLimiter.decorateSupplier(catalogLimiter, protectedAttempt);

Supplier<ProductDto> logicalCall =
        Retry.decorateSupplier(retry, protectedAttempt);

ProductDto product = logicalCall.get();
~~~

This snippet assumes **`breaker`**, **`catalogBulkhead`**, and **`catalogLimiter`** were initialized in earlier sections; **`fetchProductFromUpstream`** is a gateway method and **`PartnerTransientHttpException`** is a properly classified exception. Variable names are illustrative; in production, initialize policies once and inject them as dependencies.

**Key limitation of this example:** Synchronous supplier retries hold the thread during waits/backoffs, and this snippet **does not yet enforce a real overall deadline**. When applied to blocking services, manage deadlines in the orchestrator/caller layer alongside per-attempt transport timeouts; do not treat decorators as automatically fulfilling all production requirements.

### 8.3. Do Not Retry Protection-Layer Rejections

Three exception types must stay distinct:

- **`CallNotPermittedException`**: breaker is OPEN and blocks sending.
- **`BulkheadFullException`**: concurrent permits exhausted.
- **`RequestNotPermitted`**: limiter denied quota.

A sensible default is **not immediately retrying** these rejections. They are not evidence of a transient server response. Immediate retries can create a tight loop:

~~~text
Breaker OPEN -> CallNotPermittedException
    -> Immediate retry -> CallNotPermittedException
    -> Immediate retry -> CallNotPermittedException
~~~

A retry policy matching **`error instanceof RuntimeException`** is far too broad. Build a unified failure taxonomy and filter by **semantics**, not exception superclasses.

### 8.4. Timeout and Cancellation Boundaries

With reactive WebClient, a pipeline can place **`Mono.timeout(totalBudget)`** outside retry operators; cancellation must propagate down to the HTTP subscription. Even then, the client cannot guarantee upstream rolls back an already-sent POST.

With synchronous RestClient/JDK/OkHttp, enforcing an exact overall deadline across multiple attempts requires orchestration tracking remaining time, accounting for queue waits, and refusing new attempts once budget runs out. Future timeouts or interrupts can request cancelling network operations, yet **do not guarantee immediate interruption of blocking I/O on every transport**.

### 8.5. Avoid Stacking Multiple Queue Layers

~~~text
Application queue
  -> rate limiter wait
     -> bulkhead wait
        -> connection pool pending acquire
           -> TCP/network
~~~

A request can expire before even leaving the first queue. Designate a **clear primary admission point**, keep other queues minimal or zero, propagate cancellation, and measure **wait duration at each layer**. For background jobs needing durability, use stateful durable queues; never use in-memory HTTP pending queues as long-term work queues.

## 9. Failure Taxonomy: Do Not Lump All Errors into One Breaker and Retry

A gateway should classify errors by origin and whether an HTTP response arrived:

| Failure kind | Example | Real HTTP response? | Record in upstream breaker? | Immediate retry? |
| --- | --- | --- | --- | --- |
| **`http_transient`** | 502, 503, 504 | Yes | Can record if policy chooses. | Only after backoff, with idempotency/deadline. |
| **`http_rate_limited`** | 429 + Retry-After | Yes | Usually track separately via metrics/quota; do not blindly assume upstream outage. | Only when hint and deadline allow. |
| **`http_auth`** | 401, 403 | Yes | Usually no; credential/permission error. | Do not retry with same bad token. |
| **`http_validation`** | 400, 422 | Yes | Usually no. | No. |
| **`http_conflict`** | 409, 412 | Yes | Usually no. | Do not retry blindly. |
| **`http_not_found`** | 404 | Yes | Contract-dependent; usually no. | Usually no. |
| **`connect_failure`** | TCP connect timeout/refused, DNS failure | Usually no | Can record if reflecting upstream/network; classify carefully. | Conditionally. |
| **`tls_configuration`** | Expired cert/hostname mismatch | Usually no | Alert separately; retries are futile. | Not until config is fixed. |
| **`pool_acquire_timeout`** | Client pool has no free connections | No | Should not automatically blame upstream. | Usually no. |
| **`bulkhead_rejected`** | `BulkheadFullException` | No | No, local admission limit. | Not immediately. |
| **`rate_rejected`** | `RequestNotPermitted` | No | No, local quota limit. | Not immediately. |
| **`breaker_rejected`** | `CallNotPermittedException` | No | Must never count as a new failed HTTP attempt. | Not immediately. |
| **`decode_contract_error`** | 200 but malformed JSON/missing required fields | Maybe 200 | Usually classify separately; contract errors persist. | Not by default. |
| **`response_body_failure`** | 200 headers, stream reset mid-body | Headers received | Depending on cause, may record failure. | Depends on operation/idempotency. |
| **`caller_cancelled`** | User closed screen | Uncertain | Usually do not count as upstream failure. | No. |

### 9.1. Why Not Treat 429 Like 503 by Default?

**429** can indicate upstream is actively enforcing quotas; opening a breaker on every 429 could block traffic for other tenants who still have quota. A per-API-key/tenant rate limiter plus `Retry-After` policy is typically the primary response. Still, in some upstream contracts 429 indicates global overload; in that case a breaker may be appropriate if operational data justifies it.

### 9.2. Local Pool Exhaustion Is Not Upstream Outage

If a client configures **`maxConnections=2`** while a healthy server handles 100 concurrent requests, the client will suffer massive pool acquire timeouts. If the breaker counts every acquire timeout as an upstream failure, it will OPEN despite zero requests reaching the server. Fix this by:

1. Measuring active/idle/pending connections and acquire waits.
2. Ensuring response bodies are always consumed/closed.
3. Limiting concurrency before requests reach the pool.
4. Sizing pools for actual capacity.
5. Never reporting local pool faults as upstream 503s.

### 9.3. Caller Cancellation Timeout Does Not Mean Upstream Is Slow

If a caller cancels a request after 30 ms because the user navigated away, that is normal behavior. Circuit breakers should not blindly count every cancellation toward slow or failure rates. Distinguish **deadline exhausted** from **voluntary cancellation**, and track whether a request reached the server.

### 9.4. Classification as a Cross-Layer Contract

A minimal error model might carry:

~~~text
operation = catalog.getProduct
upstream = catalog
failure_kind = http_transient
http_status = 503
attempt = 2
max_attempts = 3
retry_after = 2s
remaining_deadline = 800ms
correlation_id = opaque-id
~~~

Not every field belongs inside a Java exception; some belong in tracing/metrics contexts. Never put **`Authorization`, `Cookie`, signed URLs, or raw error bodies containing PII** in exception messages or metric labels.

## 10. Fallbacks: Returning Replacement Data Only When the Contract Permits

When a breaker is OPEN or a bulkhead is full, it is tempting to write **`fallback -> null`** or **`fallback -> success`** across all endpoints. That is especially dangerous for financial or side-effecting workflows.

| Endpoint | Potentially valid fallback | Dangerous fallback |
| --- | --- | --- |
| GET catalog display | Use recent cache marked **stale** with update timestamp. | Return price 0 or stock 0 as authoritative truth. |
| GET recommendations | Return a business-approved default list. | Fabricate nonexistent products. |
| GET feature flags | Use tested, safe fail-safe defaults. | Enable sensitive capabilities without checking permissions. |
| POST payment | Return **unknown/pending reconciliation** if outcome uncertain. | Return "payment succeeded" without confirmation. |
| POST create order | Reject semantically or enqueue durable deduplicated job. | Create local order ignoring upstream consistency. |
| GET balance/quota | Report temporarily unavailable. | Return stale cache as current balance unlabeled. |

### 10.1. Distinguishing Cache Fallbacks from Retries

A fallback returns a **replacement result** per contract; it makes no new HTTP attempt and cannot verify upstream recovery. A retry **re-sends the request** and risks side effects. When caching stale data, expose freshness, TTL/ETag, invalidation policies, and cases where stale reads are forbidden.

### 10.2. Fallbacks Under OPEN Must Stay Bounded

If a `catalog-read` breaker is OPEN, falling back to local cache preserves UX. However, if fallback code calls the same OPEN upstream via another unprotected client, it **nullifies load shedding**. Verify via tests that fallbacks never loop back through other retries or breakers to create uncontrolled traffic.

### 10.3. Returning Semantic Errors to Callers

An internal gateway may translate protection rejections into its own HTTP responses, which is an inbound API decision:

- Breaker OPEN may map to service temporarily unavailable.
- Bulkhead full may map to local capacity exhaustion.
- Inbound rate limiter may return 429 per contract.
- Upstream 429/503 remains its own distinct origin.

Preserve **`failure_kind`**, **`operation`**, **`retry-after` hints**, and **`trace ID`** in logs/metrics. Keep full topology details and stack traces out of public responses.

## 11. Observing All Five Mechanisms via Metrics and Tracing

A solid dashboard answers **"why did the request fail, and did it reach upstream?"**

| Layer | Key metrics/signals | Warning signs to investigate |
| --- | --- | --- |
| **Timeout** | Stage durations, deadline exhausted, timeout types. | High read timeouts, rising overall latency. |
| **Retry** | Attempts/logical operation, retryable errors, backoff, retries exhausted. | Attempts rise while success rate stays flat. |
| **Circuit breaker** | State, failure rate, slow-call rate, not-permitted calls, transitions. | Prolonged OPEN, failing HALF_OPEN probes, heavy call blocking. |
| **Bulkhead** | Available permits, concurrent calls, rejected calls, wait duration. | Rejections rise while upstream remains healthy. |
| **Rate limiter** | Available permissions/tokens, local rejections, granted permits, wait. | Upstream 429s rise despite supposedly active local quota. |
| **Connection pool** | Active, idle, pending, acquire p95/p99, acquire timeouts. | Pool saturation causing latency despite fast upstream responses. |
| **HTTP transport** | DNS/connect/TLS latency, response statuses, body duration. | Upstream 5xx, TLS errors, truncated bodies. |
| **Business operation** | Logical success/failure, SLA, fallback served, reconciliation. | Retries hiding high failure rates or rising stale cache usage. |

### 11.1. One Logical Call with Multiple Attempts

~~~text
Logical operation span: getProduct(SKU-42)
  request_deadline = 3s
  attempt 1: HTTP 503, 130ms
  retry_backoff: 240ms
  attempt 2: HTTP 200, 160ms
  total = 530ms
  outcome = success
~~~

Metrics should reflect:

- **`logical_success = 1`** for the caller.
- **`upstream_http_503_attempts = 1`** and **`upstream_http_200_attempts = 1`**.
- **`retry_attempts = 1`**.
- **Circuit breaker** observations matching decorator placement.
- **Rate limiter** consumption matching actual attempts.

Looking solely at logical success lets retries conceal a degrading upstream. Looking solely at HTTP attempts obscures real business failure rates.

### 11.2. Counting Rejections by Source

A request rejected by a **local RateLimiter** sent zero HTTP bytes. A request rejected by an **OPEN CircuitBreaker** likely never hit the server either. Recording either under **`upstream_http_503_count`** misdirects alerts. Use stable, low-cardinality labels like:

~~~text
upstream = catalog
operation = getProduct
failure_kind = breaker_rejected
breaker_name = catalog-read
http_status = absent
~~~

Never put raw product IDs, emails, API keys, tokens, or sensitive query URLs in metric labels. Use **route templates**, operation names, and status classes.

### 11.3. Alerting Requires Correlating Metrics

| Observed pattern | Hypothesis to verify |
| --- | --- |
| Breaker OPEN, preceded by rising upstream 503s | Prolonged upstream outage. |
| Bulkhead rejections high, pool pending low | Bulkhead cap too tight or concurrency burst, not necessarily socket shortage. |
| Pool pending high, breaker failure rate rising from local timeouts | Failure taxonomy may be miscounting local errors. |
| Local rate-limit rejections 0, upstream 429s high | Quota misconfigured, multiple instances, or server enforces different quota. |
| Retry attempts triple while HTTP 503 rate still climbs | Retry storm and upstream overload. |
| Logical success stays high while attempt error rate climbs | Retries masking upstream trouble; investigate early. |
| HALF_OPEN repeatedly flips back to OPEN | Upstream not recovered or probes too aggressive. |
| 401/403 rising while breaker stays CLOSED | Likely correct behavior; inspect credentials rather than opening breaker. |

### 11.4. Trace Context and Security

With Spring RestClient/WebClient, Micrometer Observation/Tracing can record HTTP timing and trace context if **`ObservationRegistry`, tracing bridges, and exporters** are configured. Resilience4j offers metrics/event hooks; never assume enabling one decorator automatically gives full distributed tracing.

Traces should distinguish logical operations from HTTP attempts and preserve correlation IDs from upstream when provided. **Never log `Authorization`, `Cookie`, signed URLs, error bodies with PII, or unauthorized tenant identifiers.** Rejection metrics do not need request payloads.

## 12. Testing Each Mechanism Individually Before Testing Combinations

To prove resilience policies work, tests must check **evidence at the exact layer**:

- Timeout: inspect elapsed time, exception/cause, and how far the response body got.
- Retry: count requests actually sent, inspect delays and deadlines.
- Breaker: once OPEN, **server receives no further blocked requests**.
- Bulkhead: once concurrent protected operations hit limit, new calls reject or wait per config.
- Rate limiter: calls exceeding quota reject/wait even when prior calls completed instantaneously.

A test mocking only **HTTP 503** proves nothing about connect timeouts, pool acquisition, TLS handshakes, cancellation, or bulkheads. Separate **policy unit tests** from **real-socket integration tests**.

### 12.1. Testing CircuitBreaker CLOSED → OPEN → HALF_OPEN

Example using JUnit 5 and Resilience4j:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

class CircuitBreakerPolicyTest {
    @Test
    void opensAndClosesAfterSuccessfulProbes() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .slidingWindowSize(2)
                .minimumNumberOfCalls(2)
                .failureRateThreshold(50.0f)
                .waitDurationInOpenState(Duration.ofSeconds(30))
                .permittedNumberOfCallsInHalfOpenState(2)
                .build();

        CircuitBreaker breaker = CircuitBreaker.of("test", config);

        Supplier<String> failing =
                CircuitBreaker.decorateSupplier(breaker, () -> {
                    throw new IllegalStateException("HTTP 503 demo");
                });

        assertThrows(IllegalStateException.class, failing::get);
        assertThrows(IllegalStateException.class, failing::get);
        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

        assertThrows(CallNotPermittedException.class, failing::get);

        // Manually transition state to test probe logic
        // without waiting 30 real seconds.
        breaker.transitionToHalfOpenState();
        assertEquals(CircuitBreaker.State.HALF_OPEN,
                breaker.getState());

        Supplier<String> success =
                CircuitBreaker.decorateSupplier(breaker, () -> "ok");

        assertEquals("ok", success.get());
        assertEquals("ok", success.get());
        assertEquals(CircuitBreaker.State.CLOSED, breaker.getState());
    }
}
~~~

This test proves the **state machine and probe policy**, not real upstream behavior or time-based **OPEN → HALF_OPEN** transitions. Using manual transition avoids a 30-second `Thread.sleep`. Another test can verify clock/transition behavior if critical, with a bounded test timeout.

**Note:** By default in this test, the breaker records `IllegalStateException` as a failure. In production, use classified **`recordException`/`ignoreExceptions`**; never record local rejections or validation errors as upstream failures.

### 12.2. Testing Breaker with MockWebServer: No Network Request After OPEN

JUnit 5 example using MockWebServer 4.x and Spring RestClient:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.function.Supplier;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.RestClient;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

class BreakerHttpIntegrationTest {
    @Test
    void openBreakerStopsFurtherHttpRequests() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse().setResponseCode(503));
            server.enqueue(new MockResponse().setResponseCode(503));

            RestClient http = RestClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            CircuitBreakerConfig config =
                    CircuitBreakerConfig.custom()
                            .slidingWindowSize(2)
                            .minimumNumberOfCalls(2)
                            .failureRateThreshold(50.0f)
                            .build();
            CircuitBreaker breaker = CircuitBreaker.of(
                    "catalog-test", config);

            Supplier<String> guarded =
                    CircuitBreaker.decorateSupplier(
                            breaker,
                            () -> http.get()
                                    .uri("/v1/items")
                                    .retrieve()
                                    .body(String.class));

            assertThrows(HttpServerErrorException.class, guarded::get);
            assertThrows(HttpServerErrorException.class, guarded::get);
            assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

            assertThrows(CallNotPermittedException.class, guarded::get);
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Crucially, **`server.getRequestCount() == 2`** after the third call is blocked by the breaker. That proves the breaker prevented an HTTP attempt; asserting only the exception without counting network requests can miss miswired decorators.

### 12.3. Testing Bulkhead While a Permit Is Held

A bulkhead test needs no HTTP server to prove concurrency limits; latches and an executor suffice:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.bulkhead.BulkheadFullException;

class BulkheadPolicyTest {
    @Test
    void rejectsWhenOnlyPermitIsBusy() throws Exception {
        BulkheadConfig config = BulkheadConfig.custom()
                .maxConcurrentCalls(1)
                .maxWaitDuration(Duration.ZERO)
                .build();
        Bulkhead bulkhead = Bulkhead.of("one-at-a-time", config);

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService executor = Executors.newSingleThreadExecutor();

        Runnable holding = Bulkhead.decorateRunnable(bulkhead, () -> {
            entered.countDown();
            try {
                if (!release.await(3, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Test gate expired");
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
        });

        Future<?> first = executor.submit(holding);
        try {
            assertTrue(entered.await(2, TimeUnit.SECONDS));

            Runnable next = Bulkhead.decorateRunnable(
                    bulkhead, () -> {});
            assertThrows(BulkheadFullException.class, next::run);
        } finally {
            release.countDown();
            first.get(4, TimeUnit.SECONDS);
            executor.shutdownNow();
        }
    }
}
~~~

**Verification point:** while the first call holds the permit, the next call is rejected immediately. This is a **local concurrency rejection**, not an upstream error. In an HTTP integration test, replace the gate with MockWebServer holding a body and verify the second request **never reaches the server**, and verify permit release after timeout/cancellation.

When testing multiple threads racing to acquire, use barriers/latches to synchronize rather than arbitrary `Thread.sleep`. Give the test itself generous timeout bounds so CI will not hang if assertions fail.

### 12.4. Testing RateLimiter When Requests Complete Yet Quota Is Exhausted

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import io.github.resilience4j.ratelimiter.RateLimiter;
import io.github.resilience4j.ratelimiter.RateLimiterConfig;
import io.github.resilience4j.ratelimiter.RequestNotPermitted;

class RateLimiterPolicyTest {
    @Test
    void rejectsSecondFastCallInSamePeriod() {
        RateLimiter limiter = RateLimiter.of(
                "quota-test",
                RateLimiterConfig.custom()
                        .limitForPeriod(1)
                        .limitRefreshPeriod(Duration.ofMinutes(5))
                        .timeoutDuration(Duration.ZERO)
                        .build());

        Runnable operation =
                RateLimiter.decorateRunnable(limiter, () -> {});

        operation.run(); // Finished; no call currently in flight.
        assertThrows(RequestNotPermitted.class, operation::run);
    }
}
~~~

Because the first operation already finished, this is not a concurrency rejection. The limiter rejects the second call because the period quota is exhausted. The test does not need to wait 5 minutes for refresh; if testing time-based replenishment, write a separate test suited to the implementation's timing mechanism.

### 12.5. Testing Retries and Overall Timeout Using Response Sequences

A GET integration test can enqueue responses:

~~~java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("{\"id\":\"SKU-42\",\"name\":\"Demo\"}"));
~~~

Then, with **`maxAttempts=3`** retrying only 503:

- Assert the logical operation succeeds with the expected DTO.
- Assert the server received exactly **3 requests**, not 1 or 9.
- Record timestamps between attempts to verify backoff/jitter within expected bounds.
- Verify **rate limiter** consumed quota per attempt if designed that way.
- Verify whether **breaker** recorded three results or only the logical outcome per decorator placement.
- Set an overall deadline shorter than total planned retry/backoff and verify no attempt occurs past the deadline.

Never assert solely "returned HTTP 200" — the client might have made far more calls than intended. For POST, assert side-effect counters and idempotency keys rather than just comparing responses.

### 12.6. Testing HTTP 429 and `Retry-After`

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(429)
        .addHeader("Retry-After", "2"));
server.enqueue(new MockResponse().setResponseCode(200).setBody("ok"));
~~~

If the caller's remaining deadline is only 500 ms, a correct policy must **not send the second request** because the server asked for at least 2 seconds. Assert server request count stays at 1. If the workflow supports deferred jobs, test that separately as durable scheduling rather than blocking threads indefinitely.

### 12.7. Test Categorization

| Test type | Tests well | Does not prove by itself |
| --- | --- | --- |
| **Resilience4j unit tests** | Thresholds, breaker transitions, permit/rejection, retry filters. | TCP/TLS, pooling, real HTTP status processing. |
| **MockRestServiceServer** | RestClient URI/headers/status mapping. | Real network connect/read timeouts and pool saturation. |
| **MockWebServer/WireMock over socket** | HTTP 429/503, delayed headers/body, request count, cancellation. | DNS/SYN drops and TLS stalls unless extra network layer configured. |
| **Reactor Netty HttpServer** | Reactive socket I/O, delayed bodies, cancellation, pools. | Every production-path network fault. |
| **Controlled network fault injection** | DNS/TCP/TLS/proxy stalls, packet loss, real timeouts. | Should not run on production networks or alter host firewalls. |
| **Load/soak tests** | Throughput, p95/p99 latency, retry amplification, breaker oscillation. | Do not replace deterministic unit assertions. |

## 13. Operational Scenario: Catalog, Export, and Payment in One Application

Suppose a commerce service integrates three request groups:

~~~text
Catalog GET /v1/products/{id}
  - High frequency; small JSON response.
  - Cacheable with short-lived stale allowance.
  - GET safe to retry within contract.

Export GET /v1/exports/{jobId}
  - Long download, may hold HTTP connection for minutes.
  - Must not slow down fast lookups.

Payment POST /v1/payments
  - Monetary and transactional side effects.
  - Timeout/lost response does not prove failure.
  - Requires idempotency and reconciliation.
~~~

A reference design:

| Mechanism | Catalog read | Export download | Payment create |
| --- | --- | --- | --- |
| **Timeout** | Short connect, response/overall SLA per lookup. | Longer idle read timeout and overall job deadline. | Operation deadline, transitioning to unknown status for reconciliation. |
| **Retry** | Conditional GET on 502/503/504 or 429. | Range + ETag resume/retry if contract supports. | Only with clear server idempotency key/contract. |
| **Circuit breaker** | `catalog-read` group. | Optional dedicated breaker so export faults do not block lookups. | Separate `payment-create` breaker, very cautious probes/fallbacks. |
| **Bulkhead** | Higher concurrent reads. | Few downloads, isolated pool/bulkhead. | Bounded in-flight payment attempts. |
| **Rate limiter** | Per catalog API-key quota. | Per download/byte quota if applicable. | Per payment quota and burst protection. |
| **Fallback** | Cache with freshness notice. | Job status retry-later or unavailable error. | Unknown/pending reconciliation, never fake success. |
| **Metrics** | Hit rate, retries, breaker open, stale cache. | Active streams, bytes, cancellations, job duration. | Idempotency hits, pending reconciliation, double-charge prevention. |

### 13.1. Catalog Suffers a Prolonged Wave of 503s

Suppose catalog upstream receives 200 requests/second across six instances and starts returning frequent 503s:

1. **Per-attempt timeouts** stop requests from hanging forever.
2. **Retry filters** re-attempt only safe GET 503s with backoff/jitter and max attempts.
3. **Rate limiters** cap outbound request rate within quota, **including retry-generated attempts**.
4. **Bulkheads** keep in-flight catalog calls bounded, sparing threads/pools for payments.
5. **Circuit breakers**, once sampled sufficiently, can OPEN to reject most new requests so upstream can recover.
6. **Fallback caches** can serve parts of the UI if stale data is allowed by contract.
7. Once wait time expires, HALF_OPEN allows bounded probes; if still failing, reopens.
8. Metrics separate user successes served from cache, upstream 503 rates, and local breaker rejections.

If code merely added **3 immediate retries** with no limiter/breaker/bulkhead, HTTP attempts could triple while upstream is overloaded, worsening the incident.

### 13.2. Long Exports Starving Connections

Suppose 12 downloads hold HTTP/1.1 connections in a shared pool of only 16 connections; catalog lookups end up waiting. A catalog breaker **cannot fix the root cause** if the server is healthy and the bottleneck is the local pool. You need:

- Bulkheads bounding export concurrency.
- Separate pools for exports if upstream capacity and overall connection quotas permit.
- Streaming response body consumption; never buffer entire files in RAM.
- Cancellation when callers abort exports, closing responses and cleaning temp files.
- Active/idle/pending connection metrics to verify reduced pool starvation.

Never raise `maxConnections` unboundedly; if upstream also caps connections, that can spike 503s.

### 13.3. Payment Response Times Out After Server Commit

A payment POST is processed by the server, yet the response drops on the return path. The client sees a timeout and has an **uncertain outcome**:

~~~mermaid
sequenceDiagram
    participant App as PaymentGateway
    participant API as Payment upstream
    App->>API: POST /payments with Idempotency-Key
    API->>API: Commit transaction
    API--xApp: Response lost / timeout
    App->>App: Mark status UNKNOWN
    App->>API: Lookup status by key/id
    API-->>App: Confirmed status
    App->>App: Reconcile, avoid double charge
~~~

Circuit breakers shed load during prolonged payment outages, bulkheads bound concurrent payment attempts, rate limiters enforce quotas, and timeouts bound waits. Yet **none of the five mechanisms by itself guarantees exactly-once monetary transactions**. You need idempotency contracts, business state machines, deduplication locks, and reconciliation.

### 13.4. Multiple Instances Complicate Quotas

If a partner quota is **300 requests/second per API key** and the service runs 6 instances, configuring a local limiter at **300/second per instance** can send up to 1,800 requests/second total. You can budget per instance, e.g., 40 requests/second each to leave headroom; however, uneven traffic across instances wastes capacity under static splits.

In larger systems, consider a **distributed limiter** or centralized egress gateway alongside attempt counters and autoscaling awareness. Never assume an OPEN breaker on one instance syncs across all instances; breakers are normally independent unless shared state is explicitly designed.

## 14. Common Implementation Pitfalls

| Pitfall | Consequence | Correct approach |
| --- | --- | --- |
| Setting a **read timeout** and assuming requests cannot exceed SLA. | Pool wait, DNS, TLS, and retries/backoff can push total time far higher. | Enforce an **overall deadline** outside per-stage/per-attempt timeouts. |
| Retrying every `RestClientException`/`WebClientException`/`IOException`. | Retries 400s, codec errors, TLS certs, local overload. | Filter by **failure kind + operation safety**. |
| Retrying POST because "timeout means server didn't get it." | Can create duplicate orders/payments. | Server-supported idempotency key and status reconciliation. |
| Retrying HTTP 429 immediately. | Keeps breaching quota, triggering stricter upstream throttling. | Parse/validate `Retry-After`, respect backoff and deadline. |
| Letting every hop in a service chain retry three times. | Exponentially amplifies attempt counts. | Assign retry ownership to one layer with a shared budget. |
| Using a circuit breaker as a semaphore. | A CLOSED breaker still admits massive concurrency. | Use a bulkhead or concurrency limiter. |
| Using a bulkhead as a requests/second limiter. | Fast requests still breach upstream rate quotas. | Use a time- and quota-based rate limiter. |
| Using a rate limiter as a timeout. | An admitted call can still hang indefinitely. | Use timeouts and cancel/cleanup. |
| Concluding OPEN breaker means upstream returned HTTP 503. | Requests may never have been sent, skewing upstream stats. | Distinguish `CallNotPermittedException` from real 503 responses. |
| Counting `BulkheadFullException` in upstream failure rates. | Breakers can OPEN due to local concurrency limits. | Separate local capacity rejections; never record as upstream faults. |
| Counting 401/403/404 as transient HTTP failures. | Breakers open due to invalid inputs, auth issues, or missing resources. | Classify business/auth errors; design dedicated fallbacks. |
| Omitting `minimumNumberOfCalls` on breakers. | Breakers oscillate on tiny sample counts. | Choose sample windows and thresholds matching real traffic. |
| Letting all requests flood through right after OPEN expires. | Slams recovering upstream with a surge. | Bounded HALF_OPEN probes, evaluate results, then decide. |
| Sharding breakers by raw URL with dynamic IDs. | High cardinality, sparse stats, hard to monitor. | Group by stable upstream/operation names. |
| Putting limiter outside retry while expecting per-attempt caps. | One permit enables multiple retries past quota. | Explicitly decide per-attempt vs. per-logical-operation permits. |
| Putting bulkhead outside retry with long backoffs. | Holds permits during sleep, shrinking throughput. | Consider per-attempt bulkheads or separate overall bulkheads per workload. |
| Three stacked queues: limiter, bulkhead, pool. | Requests expire before hitting the network. | Shared admission control and deadline-driven cancellation. |
| Increasing pools/concurrency when upstream 503s rise. | Pushes even more load onto an overloaded system. | Measure server capacity; cut rate/retries when needed. |
| Falling back every error to null or success. | Hides uncertain payments and spreads bad data. | Contract-driven fallbacks; never fake transaction states. |
| Configuring circuit breakers without metrics. | Blind to when/why OPEN happens or how much traffic was shed. | Instrument states/transitions, exception groups, and denied calls. |
| Testing only custom exceptions without counting HTTP attempts. | Misses unintended retries or unblocked network traffic. | Test against socket-backed servers and count requests. |

## 15. Choosing Policies Along a Request's Path

A short decision tree for an **outbound HTTP operation**:

~~~mermaid
flowchart TD
    A["Operation wants to call upstream"] --> B{"Enough deadline left?"}
    B -->|No| X["Stop: deadline_exhausted"]
    B -->|Yes| C{"Quota/rate available?"}
    C -->|No| L["Local rate rejection or deferred work"]
    C -->|Yes| D{"Bulkhead permit available?"}
    D -->|No| U["Local capacity rejection"]
    D -->|Yes| E{"Breaker allows attempt?"}
    E -->|OPEN| O["Breaker rejection; fallback if contract allows"]
    E -->|Yes| F["Send HTTP attempt with timeout"]
    F --> G{"Outcome"}
    G -->|Valid 2xx| S["Return success"]
    G -->|4xx/domain| H["Map domain error; usually no retry"]
    G -->|Transient HTTP / network| I{"Safe to retry? Attempts & deadline left?"}
    I -->|No| J["Return classified error"]
    I -->|Yes| K["Backoff, jitter, Retry-After"]
    K --> B
~~~

**Ordering note:** This decision tree prioritizes clarity. In real implementations, rate limiters, bulkheads, and breakers may be ordered differently to achieve desired semantics. Do not assume a framework enforces this exact sequence automatically.

### 15.1. Questions Before Enabling Retries

A reviewer should ask:

- Is this GET/HEAD, PUT/DELETE, or POST? Does the server contract guarantee idempotency?
- Can the request body be replayed byte-for-byte?
- Is the failure an actual HTTP status or a local timeout/rejection?
- For 429/503, is `Retry-After` valid and does enough deadline remain to wait?
- How many network attempts can one logical call produce at most?
- If all instances retry simultaneously, will aggregate rate exceed quota?
- Which layer owns retries; are other layers retrying too?
- If the caller cancels, do pending/backoff requests stop?
- If the server commits POST yet the response drops, what is the reconciliation path?

### 15.2. Questions Before Enabling a Breaker

- Which failures count: upstream 5xx, connect failures, slow responses, or all?
- Are local rate/bulkhead rejections, validation errors, and voluntary cancellations ignored?
- Do sliding window/count, `minimumNumberOfCalls`, and thresholds fit real traffic?
- Does the breaker protect one upstream or an operation group sharing recovery characteristics?
- In HALF_OPEN, how many probes are allowed and do they have deadlines?
- Can state be toggled manually during maintenance, and who holds permission?
- When OPEN, is there a contract-approved fallback?
- Do metrics/logs distinguish breaker rejections from upstream HTTP 503s?

### 15.3. Questions Before Enabling a Bulkhead or Limiter

- Are we bounding **requests/second**, **concurrent calls**, **connections**, or a combination?
- What is the quota scope: per instance, per tenant, per API key, or cluster-wide?
- Are permits released **after response body completion/cancel** rather than prematurely on headers?
- If permit waits are allowed, does waiting fit within the overall deadline?
- Is anything blocking on a Reactor/Netty event loop?
- Are queues bounded and cleaned up properly on caller cancellation?
- If the service autoscales more replicas, does aggregate quota multiply?
- Do pool/connection manager limits render the bulkhead ineffective?

## 16. Production Rollout Checklist

1. **Write policies per upstream/operation**: avoid one global timeout/retry/breaker config across all APIs.
2. **Configure per-stage/per-attempt timeouts** on the appropriate request factory/connector.
3. **Enforce an overall deadline** covering admission, pooling, I/O, retry/backoff, and decoding if needed.
4. **Separate HTTP statuses from transport faults**: real 429/503/504 differ from pool acquire timeouts, connect timeouts, and local rejections.
5. **Filter retries strictly**, never retrying all exceptions; enforce max attempts, jitter, budgets, and deadlines.
6. **Respect `Retry-After`**, never sending earlier than a valid hint just because the SLA is running short.
7. **Verify idempotency/body replayability** before retrying POSTs or side-effecting operations.
8. **Size breaker parameters to traffic**, ensuring enough samples to prevent flapping.
9. **Define breaker `record`/`ignore` predicates** so local limits, auth, invalid input, and cancellations are not misattributed.
10. **Protect HALF_OPEN with bounded probes**, never unleashing the entire backlog simultaneously.
11. **Apply bulkheads by resource group**: catalog lookups, long exports, payments; never block event loops.
12. **Apply rate limiters at the right quota scope**, counting retry attempts if upstream bills per request.
13. **Align limiter/bulkhead/pool capacities**; understand the scope and impact of every queue.
14. **Never default fallbacks to success/null**; use caches/stale data/reconciliation only per contract.
15. **Manage resource lifecycles**: response bodies, connection pools, thread pools, subscriptions, and cancellation.
16. **Record metrics at both logical-call and attempt levels**, separating timeouts, HTTP errors, and local rejections.
17. **Keep credentials/PII out** of logs, metric tags, exception messages, and tracing attributes.
18. **Run controlled fault-injection tests**: 429/503, slow bodies, breaker OPEN, full queues, cancellations, and retry storms.
19. **Test multi-instance aggregate quotas**, never mistaking a per-instance cap for a system-wide limit.
20. **Review policies after load tests and incidents**: verify configs protect the system rather than shifting failure load onto upstreams.

### Self-Check Questions

1. Why does a 2-second response timeout fail to guarantee a three-attempt logical call finishes within 2 seconds?
2. If upstream returns 429 with `Retry-After: 30` seconds while only 3 seconds remain on the deadline, what should happen?
3. How does a circuit breaker differ from a bulkhead when upstream responds very slowly without returning errors yet?
4. Does a semaphore capping 10 concurrent calls guarantee staying below 100 requests/second?
5. When a breaker is OPEN, is upstream actually returning HTTP 503 for every blocked request?
6. If a retry decorator sits outside a rate limiter, how many permits can a three-attempt logical call consume?
7. Why can placing a breaker outside retries mask the rate of failing upstream attempts?
8. Why should `BulkheadFullException`, `RequestNotPermitted`, or `CallNotPermittedException` not count as upstream HTTP errors?
9. How do `Bulkhead` outside retry vs. inside retry differ in how long permits are held?
10. If a GET succeeds on retry, how many logical successes and how many HTTP attempts should be metered?
11. Why does a POST API with an `Idempotency-Key` still require verifying whether the server actually supports deduplication?
12. In a 10-instance cluster, what happens if each instance configures a rate limiter equal to the entire tenant quota?
13. Could a breaker opening after 2 failures out of 2 calls indicate an overly sensitive config? How does `minimumNumberOfCalls` relate?
14. A slow stream export is delaying lookups; should you prioritize bulkhead/pool isolation or raise the breaker failure threshold?
15. What can a MockWebServer receiving only 2 requests after 3 proxy invocations prove when the breaker is OPEN?

**Conclusion:** **Timeouts** bound wait time; **retries** safely re-attempt recoverable operations; **circuit breakers** stop piling onto persistently failing upstreams; **bulkheads** bound concurrency and isolate resources; **rate limiters** enforce rate/quota caps. None replace the others. A reliable HTTP client needs **accurate error classification, overall deadlines, idempotency controls, deliberate decorator ordering, bounded queues everywhere, and observability across both logical operations and network attempts**.

### References

- [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker) — states, sliding windows, thresholds, and failure/slow-call recording.
- [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry) — max attempts, interval functions, exception predicates.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead) — semaphore/thread-pool bulkheads and rejected calls.
- [Resilience4j — RateLimiter](https://resilience4j.readme.io/docs/ratelimiter) — periods, permissions, and local rate rejection.
- [Resilience4j — TimeLimiter](https://resilience4j.readme.io/docs/timeout) — execution time limits with Future/CompletionStage per API.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, WebClient adapters, and HTTP status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP client, status/body handling, and cancellation.
- [Reactor Core — Error Handling](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — `retryWhen`, backoff, and `onError` operators.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connect/response timeouts, pooling, pending acquisition, and metrics.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html) — observation registry, metrics, and tracing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — methods, idempotency, 4xx/5xx, and `Retry-After`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585#section-4) — 429 Too Many Requests.
