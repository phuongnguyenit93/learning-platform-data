# Choosing the Composition Order of Resilience Policies

## 1. The Problem: Same Policies, Different Order

In an HTTP integration application, adding `Retry`, `CircuitBreaker`, `Bulkhead`, `RateLimiter`, `TimeLimiter`, and `Fallback` is often treated like toggling six independent switches. In reality, **the nesting order of policies** is a critical part of the operational contract.

Suppose a catalog service returns 503 twice and then 200 for a single GET. If retry sits **outside** the circuit breaker, the breaker may record **two failures and one success**; if the breaker sits **outside** retry, it may record **one success** for the entire logical operation. The exact same three HTTP attempts yield different dashboards and circuit-opening speeds.

Similarly, retry inside a bulkhead can **hold a permit across backoff waits**, whereas a bulkhead inside retry typically holds a permit only during each active attempt. If a rate limiter sits outside retry, multiple attempts can leave using **one quota token** even if the partner bills quota per HTTP request. If timeouts exist only inside retry, total duration multiplies by the attempt count.

This lesson belongs to the **Circuit Breakers and Isolation** chapter in **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, supporting reliable HTTP client design: URIs, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing.

### Objectives

After this lesson, you will be able to:

1. Read decorator pipelines using outer-to-inner notation.
2. Distinguish measurements by **logical operation** vs. **HTTP attempt**.
3. Analyze ordering impacts across Retry, CircuitBreaker, Bulkhead, RateLimiter, TimeLimiter, and Fallback.
4. Select resilience chains for GET requests, side-effecting POST commands, and streaming.
5. Compose Resilience4j in Java and with Spring AOP/Reactor without getting execution order wrong.
6. Classify exceptions properly and manage deadlines, idempotency, and cancellation.
7. Design tests confirming ordering via actual HTTP attempt counts and metrics.

**Technical scope:** Java 17, Spring Framework 6.x, Spring Boot 3.x, Resilience4j 2.x, and Project Reactor 3.x. With Resilience4j 3.x, JDK requirements and APIs may differ; verify your actual version. A circuit breaker itself never replaces transport timeouts in JDK HttpClient, Apache HttpClient 5, Spring RestClient, or WebClient.

## 2. Each Policy Has a Distinct Responsibility

| Policy | Primary goal | When limit is hit | Does not guarantee by itself |
|---|---|---|---|
| **Retry** | Re-send transient failures | Waits backoff or stops when attempts run out | Idempotent POSTs, total deadline |
| **CircuitBreaker** | Pause calling degraded upstream | `OPEN` rejects, `HALF_OPEN` runs probes | Concurrency limits while `CLOSED` |
| **SemaphoreBulkhead** | Cap concurrent calls | Bounded permit wait or `BulkheadFullException` | Requests/second and TCP pooling |
| **ThreadPoolBulkhead** | Isolate executor and queue | Rejects when executor/queue full | Cancel equals stopping blocking network I/O |
| **RateLimiter** | Cap permit issuance rate | Bounded wait or `RequestNotPermitted` | Max active HTTP calls |
| **TimeLimiter/deadline** | Stop waiting too long | Timeout/cancellation per API | Server rollback, immediate socket close |
| **Fallback** | Return degraded result | Cached/default result or domain error | Fixing upstream, preserving data integrity |

**Logical operation:** one business request (e.g., fetching order details) that may issue multiple HTTP attempts. **HTTP attempt:** one effort to send an exchange to upstream after passing admission gates. An attempt rejected by CB/BH/RL before hitting the network **is not a request received by upstream**.

In operations, distinguish `logical_operation_total` from `outbound_http_attempt_total`. Hidden retries can also exist in transports, load balancers, or gateways, so attempts visible in service code may not equal actual requests reaching upstream.

## 3. Common Notation: `Outer(Inner(HTTP))`

We write compositions as:

```text
OuterPolicy(
  MiddlePolicy(
    InnerPolicy(
      HTTP-call
    )
  )
)
```

Calls travel **from outside inward**, and results/errors travel **from inside outward**. Outer checks execution permission first and sees only the outcomes emitted by inner policies.

Example:

```text
CircuitBreaker(
  Retry(
    RateLimiter(
      Bulkhead(
        HTTP GET
      )
    )
  )
)
```

Flow:

1. CB checks if the operation is permitted to enter.
2. Retry initiates attempt 1.
3. RateLimiter grants a per-attempt permit.
4. Bulkhead grants a concurrency permit for the HTTP exchange.
5. HTTP client leases a connection from the pool, sends the request, and reads/decodes the response.
6. After an error classified as transient, the bulkhead permit releases, Retry waits backoff, then loops back to step 3.
7. Upon success or exhausted retry budget, CB records the outcome of the **entire logical operation**.

```mermaid
flowchart TD
    A["Logical operation"] --> B["CB: operation gate"]
    B --> C["Retry: attempt coordinator"]
    C --> D["RateLimiter: per-attempt quota"]
    D --> E["Bulkhead: per-attempt concurrency"]
    E --> F["HTTP transport"]
    F --> G{"Outcome?"}
    G -->|"Transient error + budget left"| H["Release, backoff"]
    H --> C
    G -->|"Finished"| I["CB records logical outcome"]
    I --> J["Caller or fallback"]
```

This is a general synchronous model. With reactive publishers, operators execute on subscription and release resources on completion/error/cancel; placing a decorator at the wrong scope can acquire/release permits prematurely. Always test against real transports.

## 4. Retry Outside CircuitBreaker: CB Counts Attempts

Expression:

```text
Retry( CircuitBreaker( HTTP ) )
```

When upstream returns 503, 503, 200:

| Attempt | HTTP | CB records | Retry |
|---|---|---|---|
| 1 | 503 | 1 failure | Starts attempt 2 |
| 2 | 503 | 1 failure | Starts attempt 3 |
| 3 | 200 | 1 success | Returns result |
| **One operation** | 3 requests | **2 failures + 1 success** | Final success |

Pros: CB observes the health of **every HTTP exchange** and can open quickly when upstream degrades. Cons: one failing operation generates multiple samples, filling the sliding window faster than logical operation counts. CB can also transition to `OPEN` mid-retry.

If the retry predicate matches every exception, it will retry `CallNotPermittedException` once CB is OPEN. That is futile: the circuit already rejected calls, and further attempts do not help recovery. Always **exclude circuit rejections from retries**.

Placing CB inside Retry also affects `HALF_OPEN`: one retrying operation can consume multiple breaker probes instead of a single probe representing an operation.

## 5. CircuitBreaker Outside Retry: CB Counts Operations

Expression:

```text
CircuitBreaker( Retry( HTTP ) )
```

For the same 503, 503, 200 sequence, CB records **one success** after retries. If all three attempts return 503, CB records **one failure**, assuming the final exception counts as a failure.

Pros: CB measures the completion rate of logical operations after recovery attempts, aligning closely with caller experience. Cons: the breaker can stay CLOSED even while upstream handles massive failing attempts prior to eventual success; retry amplification can overload upstream.

| What you want to measure/control | Consider |
|---|---|
| Per-HTTP-request health | `Retry(CB(HTTP))` |
| Logical operation health after recovery | `CB(Retry(HTTP))` |
| Fast-fail protection when upstream is overloaded | Per-attempt CB paired with low retry count and strict classification |
| Caller-facing SLO tracking | Per-operation CB, **plus** separate per-attempt metrics |
| POST lacking idempotency contract | Never auto-retry, regardless of CB position |

No order is "always best." Document explicitly **the failure unit CB should track** and the load upstream can tolerate. Never tweak breaker thresholds to mask misordered policies.

## 6. CircuitBreaker OPEN/HALF_OPEN: Probe Meaning Shifts with Order

Standard CBs have three states:

- `CLOSED`: admits requests and measures failure/slow-call rates in a sliding window.
- `OPEN`: fails fast with `CallNotPermittedException`.
- `HALF_OPEN`: grants a limited number of permits for probe calls, then decides to close or reopen.

A breaker **outside Retry** treats one probe as one logical operation, potentially spanning multiple HTTP attempts. A breaker **inside Retry** can treat every attempt as a separate probe. Thus one caller could consume multiple `permittedNumberOfCallsInHalfOpenState` slots or reopen the breaker before enough independent operations were tried.

Decide explicitly:

1. Does a probe represent one HTTP attempt or a whole operation?
2. Should retries be **disabled or reduced in HALF_OPEN** for cleaner upstream signal?
3. When CB is OPEN, is `Retry` blocked from looping on `CallNotPermittedException`?
4. Under low traffic, does `minimumNumberOfCalls` gather enough samples to activate?
5. While a probe sleeps in backoff, are logical resources and deadlines held too long?

Load-test `failureRateThreshold`, `slidingWindowSize`, `minimumNumberOfCalls`, and `permittedNumberOfCallsInHalfOpenState` under realistic traffic distributions. CB is not a bulkhead: when CLOSED, it imposes no concurrency cap.

## 7. Bulkhead Outside Retry: Holding Permits Across the Chain

```text
Bulkhead( Retry( HTTP ) )
```

When a Bulkhead grants a permit at the start of a logical operation, the permit stays held across **all attempts and backoff waits** in synchronous retries.

Suppose `maxConcurrentCalls=5`:

- Five operations hold permits.
- All five just received 503 and sleep for a 1-second backoff.
- The HTTP connection pool may sit idle while Bulkhead reports FULL.
- New operations reject or queue depending on `maxWaitDuration`.

This makes sense when bounding **live logical operations**, including those waiting to retry. However, if the bulkhead aims to cap **active HTTP exchanges**, holding permits during backoff sleeps wastes network capacity unnecessarily.

## 8. Retry Outside Bulkhead: One Permit per Attempt

```text
Retry( Bulkhead( HTTP ) )
```

Each attempt acquires its own permit. Once an attempt succeeds or fails, the bulkhead releases the permit before Retry enters backoff. Other callers can make progress meanwhile.

This is typically better for **network concurrency caps**. Still, logical operations pending retry can grow very large—especially in reactive workloads; add an outer admission limit or bounded queue when needed.

**Never immediately retry `BulkheadFullException`.** That is a local capacity rejection, not an upstream 503; immediate retry adds contention. Depending on the product, return 429/503 to callers, queue boundedly, or offload to another workflow.

### 8.1. Two Levels of Bulkhead May Be Appropriate

```text
LogicalBulkhead(
  Retry(
    NetworkBulkhead(
      HTTP
    )
  )
)
```

- `LogicalBulkhead` spans retries/backoffs to cap in-memory workflows.
- `NetworkBulkhead` protects only concurrent upstream attempts.
- Each bulkhead has its own name and metrics.

Two layers are optional. Every extra queue/bulkhead adds latency and operational complexity; if using two layers, **never** introduce deadlocks or hold permits past caller deadlines.

## 9. RateLimiter Outside Retry: Counting Only Logical Operations

```text
RateLimiter( Retry( HTTP ) )
```

RateLimiter issues **one permit per operation**; inner retries consume no extra permits. If a partner limits traffic to 100 HTTP requests/second and each operation can issue three attempts, this placement can emit **up to 300 HTTP requests/second** even though the logical rate is 100 operations/second.

Use this only when quotas are defined per **new logical operation**, not per network request. Upstream contracts almost always count every HTTP request reaching the server—retries included—against quota.

## 10. RateLimiter Inside Retry: Counting Quota per Attempt

```text
Retry( RateLimiter( HTTP ) )
```

Every attempt passes through the limiter. With 100 operations/second averaging 1.5 attempts each, per-send limiting prevents 150 outbound requests/s from exceeding a 100/s partner quota on **a single instance**.

Two caveats remain:

- RateLimiter can throw `RequestNotPermitted`; Retry must **not** immediately loop on this exception.
- Per-instance limits are not cluster-wide quotas. Five pods each configured for 100/s can emit 500/s total. Cluster-wide partner quotas require gateway/distributed limiters or replica-scaled budgets.

In addition to time-based rate limits, partners may enforce separate **concurrency quotas**, so Bulkheads remain necessary. A rate-limiter permit is not an HTTP connection.

## 11. Ordering Between RateLimiter and Bulkhead

Compare:

```text
Bulkhead( RateLimiter( HTTP ) )
```

Bulkhead holds a concurrency slot while waiting on the RL token, reducing network throughput if the rate limiter allows long waits.

```text
RateLimiter( Bulkhead( HTTP ) )
```

RateLimiter grants a permit first, then Bulkhead grants an execution slot. Usually preferable when you want to **avoid tying up network slots while waiting on rate quota**.

Tradeoff: if Bulkhead rejects right after RL issued a token, that token yields no outbound send—causing quota **underutilization**, not quota overrun. For ultra-tight quotas, coordinate admission or manage tokens/slots through a unified gateway.

With synchronous HTTP clients, `RateLimiterConfig.timeoutDuration(Duration.ZERO)` and `BulkheadConfig.maxWaitDuration(Duration.ZERO)` enable fail-fast instead of blocking threads on permits; decide based on latency SLOs and backpressure needs.

## 12. TimeLimiter and Retry: Per-Attempt Timeout vs. Overall Deadline

Two layouts:

```text
Retry(
  PerAttemptTimeout( HTTP )
)
```

and:

```text
OverallDeadline(
  Retry(
    PerAttemptTimeout( HTTP )
  )
)
```

In the first layout, if each attempt gets 2 seconds and Retry runs three attempts plus backoff, the operation can take over 6 seconds. **Per-attempt timeouts alone do not protect overall business SLOs.**

In the second layout, an overall deadline bounds attempts, backoffs, and final completion. With a 4-second deadline:

1. Attempt 1 waits 2 seconds and fails.
2. Backoff takes 400 ms.
3. Attempt 2 has only ~1.6 seconds of budget left.
4. Once 4 seconds elapse, attempt 3 is prevented from starting despite `maxAttempts=3`.

**Distinguishing TimeLimiter from HTTP transport timeouts:**

| Limit | Phase or scope |
|---|---|
| Acquire timeout | Waiting for a connection from the pool |
| Connect timeout | Establishing TCP connection |
| TLS/response timeout | Handshake, waiting for headers/reading body per backend |
| Resilience4j TimeLimiter | Waiting for async operation/`CompletionStage`/reactive pipeline completion |
| Overall business deadline | From logical operation receipt across attempts, backoff, decoding, and fallback if required by SLO |

Especially with synchronous blocking calls, a timed-out/cancelled Future does not always abort an active blocking socket read. Always configure transport timeouts and test cancellation/resource cleanup under real conditions. **Cancelling a POST does not mean the server rolled back the transaction.**

### 12.1. CircuitBreaker Position Relative to Timeout

```text
CircuitBreaker(
  OverallTimeout(
    Retry(HTTP)
  )
)
```

When the overall timeout propagates an exception through the breaker, it can be recorded as a logical operation failure.

```text
OverallTimeout(
  CircuitBreaker(
    Retry(HTTP)
  )
)
```

A timeout outside CB might not feed into CB failure recording as expected; cancellation/event propagation and adapters dictate actual behavior. To make breakers observe deadline violations, **test breaker metrics under timeouts** rather than guessing from annotation names.

Long-lived streaming responses (SSE) may legitimately never complete; never apply short GET-JSON deadlines that classify stream termination as an upstream outage. For `Flux`, separate read-idle timeouts, inter-event timeouts, and session lifetimes.

## 13. Fallback Outside or Inside Policies?

### 13.1. Fallback Inside Breaker Can Hide Failures

```text
CircuitBreaker(
  Fallback(
    HTTP
  )
)
```

If Fallback catches every exception and returns a cached `BookDto`, the outer circuit breaker sees **success** even though upstream just failed. Breaker failure rates look artificially low, keeping traffic flowing to a broken dependency.

This placement makes sense only when **intentionally** measuring end-to-end feature success *including fallback*, paired with separate metrics tracking upstream health. It is a poor default when CB is meant to protect upstream.

### 13.2. Fallback Outside Lets Breaker See Original Errors

```text
Fallback(
  CircuitBreaker(
    Retry(
      RateLimiter(
        Bulkhead(
          HTTP
        )
      )
    )
  )
)
```

The breaker receives the final error from the HTTP chain; the outer Fallback then decides whether to return a replacement result to callers. Valid examples:

- Catalog GET fails: return cache within stale TTL, **marked degraded**.
- Recommendation service returns 503: return empty list when business/UX accepts it.
- Optional enrichment fails: return contract-approved safe default.

Cases that must **never** return fake success:

- Payment POST timeout: never return "paid" when state is uncertain.
- Auth/permission service error: never grant access by default.
- Stock availability or credit limit check failure: never assume sufficient balance.

Fallbacks also need time bounds, memory/concurrency budgets, and dedicated observability. A fallback calling upstream B can trigger cascading failures without its own bulkhead or if B is also degraded. Separate caller "degraded success" from "upstream success" in metrics.

### 13.3. Fallback Inside Retry Can Suppress Retries

```text
Retry( Fallback( HTTP ) )
```

If Fallback catches 503 and returns default data, Retry sees success and **issues no further attempts**. This might be intentional, yet should never happen accidentally when the goal is retrying transient faults before falling back to cache.

Hence, Fallback usually belongs at the **outermost boundary of the logical operation**, barring an explicit exception in the contract.

## 14. Choosing Pipelines by Endpoint Type

### 14.1. Cacheable JSON GET

Reference structure:

```text
Fallback(read-only cache, stale TTL)(
  CircuitBreaker(logical operation)(
    OverallDeadline(4s)(
      Retry(maxAttempts=3, backoff+jitter)(
        RateLimiter(per HTTP attempt)(
          Bulkhead(per HTTP attempt)(
            HTTP GET + transport timeouts
          )
        )
      )
    )
  )
)
```

This is an **intent model**; not every library expresses deadlines identically across sync and async APIs.

- CB measures the **logical result**, while HTTP attempt metrics measure individual send errors.
- RateLimiter issues permits per attempt to respect upstream quotas.
- Bulkhead also acts per attempt so permits release during backoff.
- Transport timeouts cap acquire/connect/response/body; overall deadline caps the entire retry chain.
- Fallback sits outside so CB still observes upstream failures.
- Retry targets only 503/429 per contract or recoverable network errors—never blindly retrying 400/401/403/404/422.
- Cache fallbacks must enforce tenant isolation, authorization checks, TTLs, and staleness bounds.

If CB should measure individual attempts instead, move CB **inside Retry**, while testing `HALF_OPEN` and excluding `CallNotPermitted` from retries.

### 14.2. Payment/Order Creation POST

Side-effecting commands require stricter policies:

```text
OverallDeadline(
  LogicalBulkhead(
    CircuitBreaker(
      RateLimiter(
        HTTP POST + transport timeout
      )
    )
  )
)
→ If response uncertain: query status / reconciliation.
```

**Never auto-retry after an ambiguous timeout** unless the API supports idempotency. Only when upstream enforces idempotency keys, deduplication, and replayable bodies should bounded retries with the same operation ID be considered. Policies must guarantee one logical operation cannot create two business transactions.

Never attach a Fallback returning "SUCCESS" merely because a circuit breaker is OPEN. Appropriate outcomes are `PENDING`, `UNKNOWN`, or an error requiring reconciliation.

### 14.3. SSE/NDJSON Streaming

A stream designed to stay open for hours cannot use a 4-second `Mono.timeout(4s)` waiting for the entire response body. Separate:

- Initial connect and response-headers timeout.
- Read-idle/heartbeat timeout.
- Cursor/event-ID reconnect with backoff.
- Cap on concurrent active subscriptions/streams.
- Cancellation when downstream disconnects.
- Breaker policies distinguishing handshake failures, stream drops, and uptime semantically.

Never retry live one-shot request bodies or replay already emitted events unless the stream supports cursors/replay.

## 15. Java Resilience4j: Composing Decorators Explicitly

The following example uses synchronous `RestClient`. Create policy instances **once** per upstream or shared-SLO endpoint group; never recreate breakers/retries/bulkheads inside every method call, or sliding windows and quotas reset.

### 15.1. Initializing Policies

```java
CircuitBreakerConfig breakerConfig = CircuitBreakerConfig.custom()
    .slidingWindowType(
        CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
    .slidingWindowSize(20)
    .minimumNumberOfCalls(10)
    .failureRateThreshold(50.0f)
    .slowCallRateThreshold(70.0f)
    .slowCallDurationThreshold(Duration.ofSeconds(2))
    .waitDurationInOpenState(Duration.ofSeconds(15))
    .permittedNumberOfCallsInHalfOpenState(3)
    .ignoreExceptions(
        BulkheadFullException.class,
        RequestNotPermitted.class,
        CallNotPermittedException.class
    )
    .build();

CircuitBreaker breaker =
    CircuitBreaker.of("catalog-logical", breakerConfig);

RetryConfig retryConfig = RetryConfig.custom()
    .maxAttempts(3)
    .waitDuration(Duration.ofMillis(200))
    .retryOnException(error ->
        error instanceof ResourceAccessException
        || (error instanceof HttpServerErrorException ex
            && ex.getStatusCode().value() == 503)
    )
    .build();

Retry retry = Retry.of("catalog-attempts", retryConfig);

Bulkhead bulkhead = Bulkhead.of(
    "catalog-network",
    BulkheadConfig.custom()
        .maxConcurrentCalls(8)
        .maxWaitDuration(Duration.ZERO)
        .build()
);

RateLimiter rateLimiter = RateLimiter.of(
    "catalog-outbound",
    RateLimiterConfig.custom()
        .limitRefreshPeriod(Duration.ofSeconds(1))
        .limitForPeriod(20)
        .timeoutDuration(Duration.ZERO)
        .build()
);
```

`CircuitBreaker`, `Retry`, `Bulkhead`, `RateLimiter`, and `...Config` reside in `io.github.resilience4j.*`; `ResourceAccessException` and `HttpServerErrorException` are Spring HTTP exceptions. This code illustrates policy composition, not universal optimal thresholds.

**Production adjustments needed:**

- `ResourceAccessException` covers many I/O errors, including unrecoverable TLS/certificate faults; inspect causes/network phase before retrying.
- CB ignores **local rejection exceptions**, yet you must also decide whether to ignore 404, 409, 412, 422, or domain exceptions. Otherwise they can mark a healthy upstream unhealthy.
- `maxAttempts(3)` means **3 total attempts**, not "3 retries after the initial attempt."
- `timeoutDuration(Duration.ZERO)` and `maxWaitDuration(Duration.ZERO)` enforce fail-fast; any waits must fit within the deadline.

### 15.2. Composing in the Intended Order

```java
public BookDto getBook(String id) {
    Supplier<BookDto> httpAttempt = () ->
        restClient.get()
            .uri("/api/books/{id}", id)
            .retrieve()
            .body(BookDto.class);

    Supplier<BookDto> limitedByConcurrency =
        Bulkhead.decorateSupplier(bulkhead, httpAttempt);

    Supplier<BookDto> limitedByRate =
        RateLimiter.decorateSupplier(
            rateLimiter, limitedByConcurrency);

    Supplier<BookDto> retried =
        Retry.decorateSupplier(retry, limitedByRate);

    Supplier<BookDto> guarded =
        CircuitBreaker.decorateSupplier(breaker, retried);

    return guarded.get();
}
```

Equivalent to:

```text
CircuitBreaker(
  Retry(
    RateLimiter(
      Bulkhead(
        HTTP GET
      )
    )
  )
)
```

- CB measures one **logical operation** after Retry completes.
- Each HTTP attempt requires a RateLimiter token and a Bulkhead permit.
- During retry backoff, the previous attempt's Bulkhead permit is already released.
- The Retry predicate excludes `RequestNotPermitted`, `BulkheadFullException`, and `CallNotPermittedException`.
- This snippet **does not yet** enforce a hard overall deadline; add it at the caller/transport layer or switch to async/reactive where cancellation fits.

### 15.3. To Have CB Count Each Attempt, Swap Positions

```java
Supplier<BookDto> guardedAttempt =
    CircuitBreaker.decorateSupplier(breaker, limitedByRate);

Supplier<BookDto> retriedLogical =
    Retry.decorateSupplier(retry, guardedAttempt);

return retriedLogical.get();
```

Execution becomes `Retry(CB(RL(BH(HTTP))))`. Test `OPEN`, `HALF_OPEN`, and thresholds to ensure Retry never loops on breaker rejections.

### 15.4. Fallback at the Outermost Layer

```java
try {
    return guarded.get();
} catch (CallNotPermittedException ex) {
    return staleCache.getIfAllowed(id);
} catch (ResourceAccessException ex) {
    return staleCache.getIfAllowed(id);
}
```

`staleCache` is an application-defined adapter shown solely for read-only GETs. Distinguish cache misses, stale TTLs, and authorization; never return an empty default object on cache miss. Disallowed fallback errors should keep propagating.

## 16. Resilience4j Spring Annotations Have Their Own Aspect Order

A method may be annotated with:

```java
@Retry(name = "catalog")
@CircuitBreaker(name = "catalog")
@RateLimiter(name = "catalog")
@TimeLimiter(name = "catalog")
@Bulkhead(name = "catalog")
public CompletableFuture<BookDto> getBook(String id) {
    return asyncCatalogAdapter.getBook(id);
}
```

Source-code annotation order **does not dictate runtime order**. Spring AOP aspects follow their own precedence, adjustable via Resilience4j or starter configuration.

Per common Resilience4j Spring Boot integration docs, the typical default order is:

```text
Retry(
  CircuitBreaker(
    RateLimiter(
      TimeLimiter(
        Bulkhead(
          Function
        )
      )
    )
  )
)
```

Thus by default Retry wraps **outside** CB, letting CB observe each individual attempt. Never assume this holds across all versions without verifying running code/config.

### 16.1. Properties Controlling Aspect Order

Common property names:

```properties
resilience4j.retry.retryAspectOrder=...
resilience4j.circuitbreaker.circuitBreakerAspectOrder=...
resilience4j.ratelimiter.rateLimiterAspectOrder=...
resilience4j.timelimiter.timeLimiterAspectOrder=...
resilience4j.bulkhead.bulkheadAspectOrder=...
```

Smaller Spring AOP order numbers usually have higher precedence (wrapping further outside). Binding syntax (camelCase/kebab-case) and defaults vary across releases; check property metadata and test against your actual dependencies.

Changing just one aspect order can accidentally jump that policy to the very front or back of the chain. When the contract demands unambiguous ordering, prefer **functional decorators** as in section 15 over annotations alone.

### 16.2. Self-Invocation and Proxies

AOP applies only when calls cross a Spring proxy. Within the same bean:

```java
public BookDto load(String id) {
    return this.protectedLoad(id);
}

@CircuitBreaker(name = "catalog")
public BookDto protectedLoad(String id) {
    // ...
}
```

`this.protectedLoad(...)` **bypasses the proxy**, leaving decorators inactive. Extract the adapter into a separately injected bean or use functional decorators. Never treat adding annotations as proof every policy is active.

### 16.3. Return Types and Bulkhead Types

`@TimeLimiter` in common integrations works with `CompletionStage`/`CompletableFuture` and reactive types when supported modules are present. A synchronous method blocking on a socket is not cleanly aborted solely by `@TimeLimiter`.

`ThreadPoolBulkhead` changes the thread pool/queue/execution model compared to `SemaphoreBulkhead`, and cancelling a Future does not guarantee immediate blocking I/O termination. Spring Cloud CircuitBreaker and Resilience4j Spring Boot starters may also ship **different bulkhead defaults**; verify which integration you are using.

## 17. Reactor WebClient: Operator Placement vs. `retryWhen`

In Project Reactor, `retryWhen` **resubscribes** to its upstream publisher on matching errors. Consequently, operators **before `retryWhen`** re-run per attempt; operators **after `retryWhen`** observe the retried logical sequence.

Bounded GET example:

```java
Mono<BookDto> operation = Mono.defer(() ->
    webClient.get()
        .uri("/api/books/{id}", bookId)
        .retrieve()
        .bodyToMono(BookDto.class)
)
.transformDeferred(BulkheadOperator.of(bulkhead))
.transformDeferred(RateLimiterOperator.of(rateLimiter))
.retryWhen(
    reactor.util.retry.Retry.backoff(
        2, Duration.ofMillis(200))
        .filter(this::isRetryableHttpFailure)
)
.timeout(Duration.ofSeconds(4))
.transformDeferred(CircuitBreakerOperator.of(breaker));
```

`BulkheadOperator`, `RateLimiterOperator`, and `CircuitBreakerOperator` come from `resilience4j-reactor`. `isRetryableHttpFailure` is an application-defined predicate distinguishing retryable `WebClientResponseException` 503s from non-retryable auth, validation, rate-limiter, bulkhead, and circuit rejections.

Structure:

```text
CircuitBreaker(
  Timeout(4s)(
    ReactorRetry(
      RateLimiter(
        Bulkhead(
          WebClient HTTP GET
        )
      )
    )
  )
)
```

- `Mono.defer` constructs a fresh request spec per subscription.
- `transformDeferred` applies decorators per subscriber; do not confuse pipeline assembly with HTTP execution.
- Bulkhead/RateLimiter sit **before** retry and thus govern each attempt.
- Timeout sits **after** retry, capping the entire finite `Mono` sequence.
- CircuitBreaker wraps outside timeout so timeouts register as outcomes if propagated/recorded per operator semantics.

In production, still configure Reactor Netty acquire/connect/read timeouts and **test real cancellation**. `timeout` errors/cancels the subscription, without proving upstream never processed the command.

### 17.1. Timeout Before or After Retry?

```java
source.timeout(Duration.ofSeconds(2))
      .retryWhen(retrySpec);
```

Each resubscription resets the 2-second timer. Across three attempts, total duration can exceed 2 seconds.

```java
source.retryWhen(retrySpec)
      .timeout(Duration.ofSeconds(4));
```

The whole publisher chain gets 4 seconds to produce an outcome, fitting finite-body GETs. You can combine **both**: one before retry bounding individual attempts and one after retry capping the overall operation.

For NDJSON/SSE `Flux` streams, `Flux.timeout(Duration)` bounds gaps between `onNext` signals, not total lifetime of an actively emitting stream. Use dedicated streaming policies.

### 17.2. Cold Publishers Do Not Make Bodies Replayable

If a request body wraps an already-opened `InputStream` or hot `Flux`, `retryWhen` cannot replay consumed bytes. For POST uploads, snapshot or re-open the source per subscription and retry only under idempotency contracts. `Mono.defer` recreates the pipeline, **it does not turn a consumed stream repeatable**.

### 17.3. Resource Cleanup

A timed-out `Mono` triggers cancellation; verify connections, response bodies, pooled `DataBuffer`s, and semaphore permits release cleanly. If a body already uploaded partially, the server may have committed; never infer transaction state from cancellation.

## 18. Impact of HTTP Backends and Hidden Retries

A decorator layer controls only what it wraps. Inspect underlying layers individually:

| HTTP client | Underlying behavior beneath resilience decorators |
|---|---|
| JDK `HttpClient` | Request timeout, connect timeout, `BodyPublisher` replay, redirects/cancellation |
| Spring `RestClient`/`RestTemplate` | `ClientHttpRequestFactory`, converters, error handlers, pooling, stream lifecycle |
| Spring `WebClient` | `ClientHttpConnector`, Reactor Netty/Jetty resources, subscription/cancellation |
| Spring Cloud OpenFeign | Feign `Retryer`, `ErrorDecoder`, encoder, Feign HTTP transport |
| OkHttp | `ConnectionPool`, `Dispatcher`, `callTimeout`, redirects/`retryOnConnectionFailure` |

Spring Cloud OpenFeign often configures `Retryer.NEVER_RETRY` by default, unlike bare Feign Core; still, apps may layer Spring Retry, Resilience4j, or proxy retries on top. Measure **actual HTTP requests received by upstream**, not just one decorator's retry counter.

Nor does a bulkhead replace connection pool limits. Over HTTP/2, many streams share one socket: `maxConnections=10` does not equal `maxConcurrentCalls=10`. Configure logical concurrency quotas and pool-acquire timeouts separately.

## 19. Classifying Exceptions/Statuses Before Combining Policies

| Result | Retry? | CB marks failure? | Fallback? |
|---|---|---|---|
| 200/201/204 per contract | No | Success | No |
| 400/422 validation | No | Usually ignore/domain outcome | Never fake success |
| 401/403 auth | No; 401 may allow bounded refresh | Usually ignore/domain outcome | Never bypass permissions |
| 404 valid not found | No | Usually ignore | `Optional.empty` per contract |
| 409/412 conflict/ETag | Do not retry as-is | Domain outcome | Conflict resolution workflow |
| 429 | Possibly per `Retry-After`/budget | Depends on health/quota policy | Controlled degradation |
| 502/503/504 | Possibly bounded backoff | Usually failure | Stale cache if suitable |
| Timeout/connect reset | Possibly if operation safe | Usually failure | Per business rules |
| `BulkheadFullException` | **Do not retry blindly** | Ignore if CB measures upstream health | Fast fail or bounded queue |
| `RequestNotPermitted` | **Do not retry blindly** | Ignore if CB measures upstream health | Quota rejection |
| `CallNotPermittedException` | **Do not retry** | CB already OPEN | Safe fallback if available |
| JSON schema mismatch | Usually no | Depends if treated as upstream contract failure | Integration alert needed |

No single mapping fits all APIs. A 404 could mean normal absence or a broken deployment route. Align on status/Problem Details contracts and explicitly set `retryOnException`, `recordException`, and `ignoreException`.

Specifically with `RestClient.retrieve()` and `WebClient.retrieve()`, 4xx/5xx turn into exceptions; using `exchange()` and returning response objects without throwing/reporting statuses can fool CB into counting 503 as success. Feign `ErrorDecoder` can swap exception types, breaking predicates matched to original types.

## 20. Capacity Planning: How Retries Multiply HTTP Load

Estimate:

\[
\text{HTTP attempts/s} \approx \text{logical operations/s}
\times \text{average attempts/operation}
\]

With 100 operations/second averaging 2.4 attempts each, upstream receives **240 HTTP attempts/second**, excluding proxy retries. A limiter outside retry enforcing 100 logical operations/s will fail to prevent 240 attempts/s.

Little's Law:

\[
L = \lambda \times W
\]

Where `L` is average concurrency at the measured boundary, `\lambda` is throughput, and `W` is permit or connection hold time.

For 80 operations/second with 20% retrying once and each HTTP attempt holding a network slot for 100 ms on average:

- Attempt throughput = `80 × 1.2 = 96 attempts/s`.
- Average network concurrency ≈ `96 × 0.1 = 9.6 attempts`.
- With a 300 ms backoff and a bulkhead wrapping the whole retry, logical permit hold time adds roughly `0.2 × 0.3 = 0.06 s` per operation (excluding the second attempt's execution time).

These are **averages**. Set hard caps using bursts, p95/p99, slow calls, queues, and upstream concurrency quotas. Do not raise `maxConcurrentCalls` merely because rejections appear while the server is already overloaded.

### 20.1. Retry Budgets Must Fit Inside Deadlines

With a 5-second SLO:

1. Account for admission/pool waits, connect, TLS, response, and decode.
2. Cap per-attempt timeouts; never let one attempt consume the entire budget.
3. After an error, check remaining deadline before sleeping or retrying.
4. If `Retry-After` exceeds the remaining deadline, stop/defer rather than blocking the thread.
5. Never start a new request past deadline expiration.
6. For POSTs in state `UNKNOWN`, query status instead of adding attempts.

## 21. Testing Order via Metrics and Fake Attempts

### 21.1. CB Outside Retry: One Success

```java
AtomicInteger attempts = new AtomicInteger();

Supplier<String> http = () -> {
    int n = attempts.incrementAndGet();
    if (n < 3) {
        throw new TransientUpstreamException("attempt " + n);
    }
    return "OK";
};

Retry retry = Retry.of(
    "test",
    RetryConfig.custom()
        .maxAttempts(3)
        .waitDuration(Duration.ZERO)
        .retryExceptions(TransientUpstreamException.class)
        .build()
);

CircuitBreaker cb = CircuitBreaker.of(
    "logical",
    CircuitBreakerConfig.custom()
        .slidingWindowSize(10)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .build()
);

Supplier<String> chain = CircuitBreaker.decorateSupplier(
    cb, Retry.decorateSupplier(retry, http));

assertEquals("OK", chain.get());
assertEquals(3, attempts.get());
assertEquals(
    1, cb.getMetrics().getNumberOfSuccessfulCalls());
```

`TransientUpstreamException` is a test-defined `RuntimeException`. Imports and JUnit boilerplate are omitted. `minimumNumberOfCalls=10` keeps the breaker from opening during a three-attempt sample.

### 21.2. CB Inside Retry: Two Failures and One Success

```java
attempts.set(0);

CircuitBreaker attemptCb = CircuitBreaker.of(
    "attempt",
    CircuitBreakerConfig.custom()
        .slidingWindowSize(10)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .build()
);

Supplier<String> chain2 = Retry.decorateSupplier(
    retry,
    CircuitBreaker.decorateSupplier(attemptCb, http)
);

assertEquals("OK", chain2.get());
assertEquals(3, attempts.get());
assertEquals(
    2, attemptCb.getMetrics().getNumberOfFailedCalls());
assertEquals(
    1, attemptCb.getMetrics().getNumberOfSuccessfulCalls());
```

This test directly shows **the exact same three attempts producing different CB metrics**. In production, a breaker with real windows/thresholds could OPEN mid-retry, so test that scenario separately.

### 21.3. Bulkhead Permits During Backoff

Suggested test:

1. Bulkhead with `maxConcurrentCalls=1`, two-attempt retry, controlled backoff.
2. Client A fails attempt 1 and enters backoff.
3. While A sleeps, invoke client B.
4. Under `Retry(Bulkhead(HTTP))`, B acquires the permit since attempt 1 released it.
5. Under `Bulkhead(Retry(HTTP))`, B rejects because A still holds the logical permit.
6. Assert available permits and HTTP attempts.

Use `CountDownLatch`/controlled clocks or schedulers instead of fixed `Thread.sleep`. Give every test a **test deadline** so CI never hangs.

### 21.4. RateLimiter and Retry Attempts

Configure an HTTP stub returning 503 then 200. Set RateLimiter to grant one token per test window with zero wait:

- `Retry(RateLimiter(HTTP))`: second attempt requests a new token and throws `RequestNotPermitted`.
- `RateLimiter(Retry(HTTP))`: inner retry goes through without acquiring a second token.
- Assert request counts **at the server stub**, not just client `Supplier.get()` calls.

### 21.5. Circuit OPEN and HALF_OPEN

- Trigger enough failures to OPEN the breaker.
- While OPEN, assert **zero new HTTP exchanges**.
- Ensure Retry never loops on `CallNotPermittedException`.
- In HALF_OPEN, assert exact probe limits and success/failure accounting.
- With TimeLimiter, test whether timeouts feed breaker metrics and whether network exchanges cancel.
- With fallbacks, test that the breaker still records upstream errors even when callers get degraded results.

## 22. Network and Load Resilience Test Matrix

| Test | Must measure |
|---|---|
| 503, 503, 200 | HTTP attempts count, CB metrics per ordering |
| Sustained 503 | CB opens at threshold, finite retry budget |
| CB OPEN | Zero new HTTP requests |
| HALF_OPEN | Probe count and state transitions |
| 429/`Retry-After` | Wait compliance, quota, deadline |
| Bulkhead full | Permits/rejections, never retries rejection itself |
| RateLimiter exhausted | Tokens per attempt, stays within outbound rate |
| Slow body read | Timeout and permit release on completion/cancel |
| Retry after pool-acquire timeout | Avoid piling queues when pool is saturated |
| POST commits then drops response | Idempotency/reconciliation, no duplicate creation |
| One-shot Multipart/InputStream | Never retries unreplayable bodies |
| Stale cache fallback | Valid TTL/tenant isolation; CB observes upstream failure |
| Fallback also fails | Bounded deadline/capacity, no cascading failure |
| Multiple replicas | Per-instance vs. cluster-wide quotas |
| AOP self-invocation | Policies actually triggered via proxy |
| Client transport auto-retry | Actual upstream attempts, no multiplied retries |
| HTTP/2 streams | Bulkhead bounds logical calls, not confused with socket count |
| Cancel during download | Stream/connection/`DataBuffer` cleanup |
| Flaky CI timing | Latches, controlled clocks/schedulers, bounded deadlines |

Never mock only `Mono.just(dto)` and assume retries, timeouts, and connection releases work. Use real HTTP stubs (MockWebServer, WireMock, or timing-controlled servers) to verify slow bodies, resets, retry attempts, and resource cleanup.

## 23. Observability: Which Metrics Show Policies Are Working?

| Group | What to monitor |
|---|---|
| Logical operations | Rate, success/failure, degraded results, p95/p99 latency |
| HTTP attempts | Actual attempts/operation, statuses, network errors |
| CircuitBreaker | State, failure rate, slow-call rate, not-permitted calls |
| Retry | Retry count, delay/backoff, retry reasons, exhausted attempts |
| Bulkhead | Concurrent calls, available permits, queued/rejected |
| RateLimiter | Granted/denied permissions, wait time |
| Timeout | Pool acquire, connect, headers, read-idle, total deadline |
| Connection pool | Active/leased, idle, pending, max, time-to-acquire |
| Fallback | Usage by reason, stale data age, fallback failure rate |
| Resources | Threads, event-loop blocking, sockets, heap pressure |

**Interpretation note:** CB outside Retry can show a low failure rate even with 2.5 attempts/operation; CB inside Retry can show a high failure rate while most user operations still succeed. Name and describe metrics by **unit of measurement** and compare both layers.

Never put raw URLs, tokens, user IDs, idempotency keys, or request bodies in metric labels. Keep upstream name, HTTP method, route template, and error class low-cardinality; trace IDs belong in secured logs.

## 24. Common Failures from Wrong Ordering

1. **CB opens too quickly:** Retry outside CB causes each multi-attempt failing operation to count multiple times. Decide whether to shift measurement to logical operations.
2. **Pool idle yet Bulkhead full:** Bulkhead outside Retry holds permits during backoff; if capping network calls, consider moving Bulkhead inside Retry.
3. **Partner returns 429 despite limiter:** Limiter outside Retry counts operations, not attempts; limit per outbound request or via gateway quotas.
4. **3-second timeout yet sockets stay held 30 seconds:** Timed-out Future/TimeLimiter fails to stop blocking I/O; configure backend timeouts and test real cancellation.
5. **CB never opens despite continuous fallbacks:** Fallback sits inside measurement; move outside breaker so upstream health stays visible.
6. **Auth failures fall back to success:** Never mask 401/403 with default permissive values.
7. **One 503 spawns hundreds of attempts:** Multi-layer retries (HTTP transport, app, gateway), missing jitter, no retry budget.
8. **POST retry creates duplicate transactions:** Replayable body without server idempotency; add operation keys and reconciliation.
9. **Circuit breaker inactive:** Spring AOP self-invocation or missing integration module.
10. **CB records "success" on 503:** Raw `exchange()` does not throw and decorators fail to classify status codes.

## 25. Production Checklist

- [ ] Documented pipeline explicitly as `Outer(Inner(HTTP))`, never relying on source annotation order.
- [ ] Chosen whether CB measures logical operations or HTTP attempts; metered both separately as needed.
- [ ] Excluded `CallNotPermittedException`, `BulkheadFullException`, and `RequestNotPermitted` from retries.
- [ ] Classified 400/401/403/404/409/412/422 separately from 429/502/503/504.
- [ ] Configured max attempts, exponential backoff + jitter, `Retry-After`, and total deadline.
- [ ] Scoped Bulkhead permits accurately to logical or network boundaries and released per response body lifecycle.
- [ ] Scoped RateLimiter per HTTP attempt when upstream meters requests.
- [ ] Configured acquire/connect/TLS/read timeouts plus overall operation deadlines.
- [ ] Verified TimeLimiter/cancellation against real backends, not just future errors.
- [ ] Placed Fallback outside required measurements, never returning fake payment/auth success.
- [ ] Enabled POST/PATCH retries only when bodies are replayable and idempotency/reconciliation are supported.
- [ ] Eliminated hidden retries exceeding budgets across HTTP client, Feign, gateway, and resilience wrappers.
- [ ] Tested CB `HALF_OPEN` probes and thresholds under realistic traffic.
- [ ] Verified Spring annotations via proxies, aspect order, and return types.
- [ ] Verified WebClient `retryWhen` bodies are replayable and cancel/release lifecycles work cleanly.
- [ ] Assigned separate timeout/reconnect policies to streaming endpoints.
- [ ] Scaled per-pod quotas against replica counts and cluster-wide partner limits.
- [ ] Built dashboards separating operations, attempts, CB state, limiter/bulkhead rejections, timeouts, and fallbacks.
- [ ] Tested 503, 429, OPEN, HALF_OPEN, saturation, slow bodies, and POST after-commit scenarios.
- [ ] Kept tokens, raw bodies, PII URLs, and idempotency keys out of metric labels.

## 26. Self-Check Questions

1. For a GET returning 503, 503, 200, how do `Retry(CB(HTTP))` and `CB(Retry(HTTP))` record metrics differently?
2. Why is retrying `CallNotPermittedException` while CB is OPEN an anti-pattern?
3. Should a `HALF_OPEN` probe represent an HTTP attempt or a logical operation?
4. With a 500 ms backoff, how long does Bulkhead hold permits under `BH(Retry(HTTP))` vs. `Retry(BH(HTTP))`?
5. Against a 20 HTTP requests/s quota, why can `RL(Retry(HTTP))` exceed quota?
6. Under `RL(BH(HTTP))`, when is a token consumed without an outbound request?
7. Does `Retry(TimeLimiter(2s, HTTP))` guarantee a 3-second SLA?
8. Where must CircuitBreaker sit if it should record overall timeouts?
9. Why does `CB(Fallback(HTTP))` mislead a breaker into thinking upstream is healthy?
10. A payment POST times out after sending the body. Why is a replayable body alone not enough to retry?
11. Why is a Bulkhead not a TCP pool, and a RateLimiter not a Bulkhead?
12. On a Spring method with three annotations, does reordering annotations in source change AOP execution?
13. Why does `this.protectedMethod()` risk bypassing resilience annotations?
14. In Reactor, how does timeout before retry differ from timeout after retry?
15. Why does retrying a hot `Flux` upload fail to resend data from the start?
16. Design a test proving a bulkhead releases permits between retry attempts.
17. Why is a 95% breaker success rate with 2.5 attempts/operation still alarming?
18. If 10 pods each allow 20 requests/s while partner quota is 100/s, what must change?
19. Design a pipeline for Catalog GET with stale cache, 3 attempts, max 8 concurrent calls, and a 4-second deadline.
20. Design a flow for Create Order with `Idempotency-Key`, `UNKNOWN` timeout state, and reconciliation.
21. Which metrics separate upstream 503s from local bulkhead rejections?
22. For an SSE stream lasting hours, why should you not wait for full stream completion under a few-second timeout?

## 27. References

- **Resilience4j — Decorators/Getting Started:** combining policies and decorator order. https://resilience4j.readme.io/docs/getting-started
- **Resilience4j — Spring Boot annotations and Aspect Order:** typical defaults and aspect configuration. https://resilience4j.readme.io/docs/getting-started-3
- **Resilience4j — CircuitBreaker:** states, sliding windows, thresholds, HALF_OPEN. https://resilience4j.readme.io/docs/circuitbreaker
- **Resilience4j — Retry:** attempts, exception predicates, backoff. https://resilience4j.readme.io/docs/retry
- **Resilience4j — Bulkhead:** semaphore and thread-pool isolation. https://resilience4j.readme.io/docs/bulkhead
- **Resilience4j — RateLimiter:** tokens, refresh periods, waiting policies. https://resilience4j.readme.io/docs/ratelimiter
- **Resilience4j — TimeLimiter:** completion-stage timeouts and cancellation. https://resilience4j.readme.io/docs/timeout
- **Resilience4j — Decorators source/Javadoc:** `Fallback(Retry(CircuitBreaker(Function)))` ordering example. https://github.com/resilience4j/resilience4j/blob/master/resilience4j-all/src/main/java/io/github/resilience4j/decorators/Decorators.java
- **Spring Cloud CircuitBreaker Resilience4j:** integration, bulkhead implementations, and config. https://docs.spring.io/spring-cloud-circuitbreaker/docs/current/reference/html/spring-cloud-circuitbreaker-resilience4j.html
- **Spring Framework — REST Clients:** RestClient, request factories, and status handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** reactive HTTP request/response and resource lifecycles. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Project Reactor — Core Reference:** `retryWhen`, `timeout`, `transformDeferred`, cold publishers. https://projectreactor.io/docs/core/release/reference/
- **RFC 9110 — HTTP Semantics:** idempotency, 429/503, `Retry-After`, method semantics. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details:** error representation for HTTP APIs. https://www.rfc-editor.org/rfc/rfc9457

**Remember:** Policy ordering determines **what sees each attempt vs. the whole logical operation, what holds permits during backoff, and what observes timeouts/fallbacks**. `Retry(CircuitBreaker(HTTP))` and `CircuitBreaker(Retry(HTTP))` carry distinct measurement semantics; `Retry(Bulkhead(HTTP))` scopes permits per attempt; `Retry(RateLimiter(HTTP))` meters tokens per attempt; and deadlines outside retry cap total time. Express intent via nested expressions, pair with transport timeouts, idempotency, and resource cleanup, and verify against real HTTP stubs and metrics.
