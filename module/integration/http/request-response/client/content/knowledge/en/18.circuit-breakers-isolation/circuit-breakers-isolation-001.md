# Circuit Breakers and Closed, Open, and Half-Open States

## 1. The Problem to Solve: Errors from One Service Cascading Widely

An Order application makes HTTP calls to the Inventory API to check stock, to the Pricing API to fetch prices, and to the Shipping API to estimate shipping. During a peak period, Inventory starts returning `503 Service Unavailable`, sometimes waiting until the read timeout expires. If every Order API request continues calling Inventory, what can happen?

- Threads or reactive subscriptions spend significant time waiting on a failing dependency.
- Connection pools and pending queues grow, slowing down unrelated requests as well.
- Retry mechanisms in the application, API gateway, or service mesh increase load on Inventory even further.
- Accumulated timeouts turn into widespread Order API failures — a **cascading failure**.
- When Inventory recovers, a new "storm" of requests can overload it all over again.

A **circuit breaker** is a mechanism that lets normal calls pass through, measures failure or slow-call rates according to a policy, and **temporarily rejects new calls** when a dependency shows signs of being unhealthy. After a wait period, it allows a controlled number of **probe calls** to evaluate recovery.

This lesson belongs to the **Circuit Breakers and Isolation** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module. The module's goal is to design reliable HTTP clients for service integration — from URIs, headers, methods, responses, and authentication to timeouts, retries, connection management, observability, and abnormal network testing with JDK HttpClient, Spring RestClient/WebClient.

After this lesson, you will be able to:

1. Explain the **`CLOSED`, `OPEN`, and `HALF_OPEN`** states using concrete events, not just memorized names.
2. Distinguish a **circuit breaker** from timeouts, retries, bulkheads, rate limiters, and fallbacks.
3. Configure **Resilience4j CircuitBreaker** by sliding window, minimum calls, failure/slow-call rates, and HALF_OPEN probes.
4. Wrap a synchronous HTTP call or reactive publisher with a breaker at the right boundary.
5. Classify `404`, `429`, `503`, timeouts, and network errors so the breaker does not open on valid business outcomes.
6. Build safe fallbacks, avoiding **false success** when reading critical data or writing transactions.
7. Test state transitions and prove that **OPEN sends no new requests to the backend**.

> **Version scope:** Examples use Java 17+, Resilience4j 2.x (common Java APIs), and Spring Framework 6.x/Spring Boot 3.x when referring to integration. Annotation/starter configuration, metric naming, exception handling, and resilience decorator ordering depend on actual dependencies; always check your project's locked versions before deployment. The `example.com` URL is illustrative only, not a real service.

## 2. Three States: Easy Names, Often Misunderstood Meanings

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Sufficient samples and failure/slow rate reaches threshold
    OPEN --> HALF_OPEN: Wait duration elapsed, probing permitted
    HALF_OPEN --> CLOSED: Probes satisfy policy
    HALF_OPEN --> OPEN: Probes still fail/slow above threshold
```

| State | Does the breaker allow upstream calls? | What is it observing? | What might the user see? |
| --- | --- | --- | --- |
| **CLOSED** | Yes, unless rejected by another mechanism | Outcomes and durations of permitted calls | Real data or HTTP/transport errors |
| **OPEN** | Normally **no** for new calls | Primarily the wait duration before recovery probing is allowed | Fast-rejected error or intentional fallback |
| **HALF_OPEN** | Only **a limited number of permitted probes** | Whether probe calls succeed, fail, or are slow | Some callers get real data, others may be rejected |

**CLOSED does not mean the dependency is guaranteed healthy.** It only means the policy has not decided to open the circuit. **OPEN does not mean all in-flight requests have been cancelled.** It primarily blocks new calls. **HALF_OPEN does not mean the system has recovered.** It is a sampling phase to decide whether to close again or reopen.

### 2.1. A Circuit Breaker Wraps an Operation

```mermaid
flowchart TD
    A["Caller / OrderService"] --> B["Circuit breaker"]
    B --> C{"Does state permit?"}
    C -->|CLOSED| D["Execute HTTP call"]
    C -->|HALF_OPEN with probe slot left| D
    C -->|OPEN or no probe slot left| E["CallNotPermitted / reject"]
    D --> F{"Outcome per policy"}
    F -->|Success / ignored / failure| G["Update stats, may change state"]
    E --> H["Fallback or business error"]
    G --> I["Return data / propagate exception"]
```

A breaker is a **protective layer around an operation**, not an HTTP request factory. It does not resolve DNS, open TCP sockets, negotiate TLS, or parse JSON itself. Those responsibilities still belong to the HTTP client and transport.

## 3. CLOSED: Permitted State, but Does Not Ignore Errors

When the circuit is **CLOSED**, calls are allowed through the breaker. After a call finishes, the breaker records the result according to configuration, such as:

- **Success:** the operation succeeded under the recording policy.
- **Failure:** an exception configured to count as a failure.
- **Ignored:** an exception that should not contribute to dependency health statistics.
- **Slow call:** duration exceeded `slowCallDurationThreshold`; may count toward the slow-call rate even if the call ultimately succeeded.

Breakers typically use a **sliding window** so they do not retain unbounded history indefinitely. When the failure rate or slow-call rate is high enough **and the sample count has reached the minimum**, the breaker transitions to `OPEN`.

**Example:** with `minimumNumberOfCalls = 5` and `failureRateThreshold = 50%`, after five recorded calls:

| Call | Outcome | Failures out of total recorded |
| --- | --- | --- |
| 1 | Success | 0/1 |
| 2 | HTTP 503 classified as failure | 1/2 |
| 3 | Success | 1/3 |
| 4 | HTTP 503 classified as failure | 2/4 |
| 5 | Timeout classified as failure | 3/5 = 60% |

Before reaching five calls, the breaker **does not evaluate the failure rate threshold under this example configuration**. On the fifth call, the 60% failure rate reaches/exceeds the 50% threshold, and the circuit can transition to **OPEN**. Subsequent calls are rejected until the probing phase or operator intervention.

### 3.1. Should Every Exception Count as a Failure?

No. A `404 Not Found` for a nonexistent SKU can be a normal business outcome. A `400 Bad Request` may reflect invalid data sent by the client. A `401/403` may indicate a credential or permission issue. A policy that counts **every exception** as a failure will open the breaker due to caller mistakes, even when the upstream is working properly.

Outcome classification must be based on the **HTTP contract, error origin, and application rules**, not just status code or exception name.

## 4. OPEN: Fail Fast, Shed Load, but Does Not Fix the Outage Itself

When the breaker is **OPEN**, new calls are normally blocked **before executing an HTTP request**. With Resilience4j, this typically surfaces as `CallNotPermittedException`, which wrappers/integrations may propagate or wrap.

Example:

```text
Order API
   |
   |  inventoryBreaker = OPEN
   v
CircuitBreaker.executeSupplier(...)
   |
   +--> CallNotPermittedException
   |
   +--> Does NOT send a new GET /v1/stocks/SKU-42
   |
   +--> Application handles Unavailable or safe fallback
```

**Benefits:** reduces holding threads in I/O, reduces requests to a failing upstream, and gives the dependency a chance to recover. **Limitations:**

- Calls already admitted before OPEN may still be running.
- OPEN does not automatically free leaked response bodies or connections.
- OPEN does not automatically reduce CPU/queue usage caused by an overly slow fallback.
- OPEN does not automatically enforce timeouts on future probe calls.
- OPEN does not guarantee gateways or other clients stop calling the same upstream.

**An open breaker does not mean total HTTP attempts in the system drop to zero.** Other application instances maintain independent state, and health checks, in-flight calls, and sidecars/service meshes may still generate requests. When testing, count requests at the exact **protected client/operation**.

### 4.1. Should OPEN Always Return Success from Cache?

No. An application can:

1. Return a structured **Unavailable** error asking the caller to retry later.
2. Use a **still-valid cache** for non-critical display info, marked `stale/degraded`.
3. Hide a product recommendations widget and continue core functionality.
4. **Fail closed** for payments, reservation writes, access permissions, and data that must not be stale.

Never return `available=0` just because Inventory could not be checked; **unknown** inventory is different from **verified out of stock**.

## 5. HALF_OPEN: Probing Rather Than Unleashing Full Traffic

Once the open wait duration (`waitDurationInOpenState`) is satisfied, the breaker can transition to `HALF_OPEN`. There, only a limited number of **probe** calls are permitted through.

Suppose the configuration is:

```text
permittedNumberOfCallsInHalfOpenState = 3
failureRateThreshold = 50%
slowCallRateThreshold = 50%
```

If three probes complete with 0 failures and 0 slow calls, the policy can typically close the breaker. If two of the three probes fail, the 66.7% rate exceeds the 50% threshold and the circuit reopens. **A single successful probe is not enough to prove recovery** when the policy waits for the full probe count.

```mermaid
sequenceDiagram
    participant A as Caller A
    participant B as Breaker HALF_OPEN
    participant U as Upstream
    participant C as Next Caller
    A->>B: Probe call 1
    B->>U: Send HTTP
    U-->>B: 200 OK
    C->>B: Request when no probe slots left
    B-->>C: Fast reject
    Note over B: Enough probes completed and rates evaluated
    B->>B: CLOSED if recovered, OPEN if still failing
```

In typical Resilience4j configurations, transitioning from OPEN to HALF_OPEN after the wait duration can be **lazy**: occurring when the next call arrives. There is an option for scheduled automatic transition if enabled; do not assume by default that "after 10 seconds an HTTP probe is sent automatically."

### 5.1. What If a Probe Has Not Completed?

If a probe stalls due to **hanging I/O**, the breaker may still be waiting for its outcome to evaluate state per policy. Therefore, every probe still needs a **real timeout**, an overall deadline, and resource cleanup. Do not increase probe counts while omitting connect/read timeouts.

If exceptions are configured as `ignored`, the number of calls counted for state decisions may differ from actual requests. In tests, verify the exact semantics of ignored exceptions in the Resilience4j version in use.

## 6. Sliding Window: Count-Based or Time-Based?

Resilience4j CircuitBreaker typically supports:

| Sliding window | Mental model | Suitable when | Watch out for |
| --- | --- | --- | --- |
| **COUNT_BASED** | Keeps stats for the last N calls | Request rate is relatively steady, want per-call sampling | Under very sparse traffic, N calls can span a long time |
| **TIME_BASED** | Aggregates calls over the last N seconds | Want to reflect recent incidents over time | Very sparse traffic may not reach `minimumNumberOfCalls` |

For example, **COUNT_BASED 20** does not mean "wait 20 requests before any exception is counted"; it is a **statistics window of up to the last 20 calls**, with a minimum determined by `minimumNumberOfCalls`. Once enough samples exist and threshold conditions are met, the breaker can open **before the window reaches 20**.

### 6.1. Minimum Sample Size Matters More Than Many Think

If only two requests arrive in a minute and one fails, the observed error rate is 50%, but too small a sample size can make the breaker flap erratically. `minimumNumberOfCalls` prevents evaluating thresholds on fewer samples than specified.

Conversely, setting the minimum too high on an endpoint receiving only a few calls per hour means the circuit almost never opens during an outage; in that case, consider **timeouts, alerting, window type, and operation priority**.

### 6.2. Failure Rate and Slow-Call Rate Are Two Different Metrics

- **Failure rate:** percentage of calls recorded as failed per the exception policy.
- **Slow-call rate:** percentage of calls whose duration exceeds the slow-call threshold.

A server that always returns HTTP 200 but takes 8 seconds per call can still exhaust threads/pools. A breaker can open on **slow-call rate** if configured. However, the breaker only learns a call is slow **after the duration/call is recorded per the implementation**; it does not replace a timer to abort a hanging call.

## 7. When Does a Breaker Change State?

| Current state | Event | Typical outcome |
| --- | --- | --- |
| CLOSED | Fewer than minimum calls | Remains CLOSED, collects data |
| CLOSED | Sufficient samples, failure rate reaches threshold | OPEN |
| CLOSED | Sufficient samples, slow-call rate reaches threshold | OPEN |
| OPEN | Wait duration not elapsed | New calls blocked |
| OPEN | Wait duration elapsed + transition condition | HALF_OPEN |
| HALF_OPEN | Probe quota remaining | Permits probe HTTP call |
| HALF_OPEN | Allocated probe quota exhausted | New calls may be blocked |
| HALF_OPEN | Enough probe results, policy healthy | CLOSED |
| HALF_OPEN | Enough probe results, policy failing/slow | OPEN |
| Any state | Operator forces/resets state | Per operational API, not itself an HTTP response |

Resilience4j also supports special states such as **`DISABLED`, `FORCED_OPEN`, and `METRICS_ONLY`** for operational purposes. Do not assume dashboards only ever show three states.

**Do not use the breaker to interpret HTTP status.** `OPEN` is a **client-side protection state**, not an HTTP status returned by upstream. A `CallNotPermittedException` usually happens **without a new HTTP response**, so never record it as a 503 status from Inventory when no such response occurred.

## 8. A Numerical Scenario: When Does It Actually Open?

Suppose a Count-based configuration:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 10
        minimumNumberOfCalls: 5
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 800ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
```

Suppose the first five calls are all recorded, with outcomes:

| Call | Outcome | Duration | Failure? | Slow? |
| --- | --- | ---: | --- | --- |
| 1 | HTTP 200 + valid JSON | 120 ms | No | No |
| 2 | HTTP 503 | 85 ms | Yes | No |
| 3 | HTTP 200 + valid JSON | 950 ms | No | Yes |
| 4 | Timeout waiting for response | 1,200 ms | Yes | Yes |
| 5 | HTTP 200 + valid JSON | 100 ms | No | No |

After five calls:

- Failure rate = **2/5 = 40%** — below the 50% threshold.
- Slow-call rate = **2/5 = 40%** — below the 60% threshold.
- The breaker remains **CLOSED**, even though errors occurred.

If call 6 fails with HTTP 503, the failure rate is **3/6 = 50%**; with the same policy and these samples, the breaker can transition to **OPEN**. Evaluation begins **once minimum calls are met and the threshold is reached/exceeded**, not strictly at the tenth call.

**Condition:** these assumptions hold only when HTTP 503 and timeouts are configured to record as failures, while HTTP 200s count as successes. If `recordException`/`ignoreException` or response handling differs, the counts differ too.

## 9. Timeout, Retry, Bulkhead, Rate Limiter, and Breaker Are Different

| Mechanism | Solves | Does not solve by itself |
| --- | --- | --- |
| Connect/read/response timeout | Not waiting forever on a single HTTP phase | Total duration across retries and multiple hops |
| Overall deadline | Bounds logical operation duration | Rolling back a request already committed by the server |
| **Circuit breaker** | Blocks new calls when dependency error/slow rate exceeds policy | Stopping an already admitted I/O or limiting concurrency |
| Retry | Sends another attempt on retryable errors | Making non-idempotent write requests idempotent |
| Bulkhead | Limits concurrent calls consuming resources | Assessing long-term upstream health |
| Rate limiter | Limits requests per unit of time | Preventing all slow requests from holding threads |
| Fallback | Produces degraded result or intentional error | Guaranteeing replacement data is real or fresh |

**A breaker is not a bulkhead.** When CLOSED, hundreds of requests can enter concurrently if the application does not limit concurrency. Before the breaker gathers enough failure samples to transition OPEN, threads/pools can already saturate.

**A breaker is not a timeout.** A call admitted in CLOSED or HALF_OPEN can hang on the network if the transport lacks connect/read timeouts. The breaker records outcomes, but does not make a socket stop waiting on its own.

**A breaker is not a retry.** When OPEN, immediately repeating calls usually just yields more rejection errors without helping Inventory recover faster.

## 10. The Concept of "Isolation": Placing Breakers at the Right Boundaries

A system might be structured as:

```text
OrderService
  ├── InventoryReadGateway  → inventoryReadBreaker
  ├── InventoryReserveApi   → reservationWriteBreaker
  ├── PricingGateway        → pricingBreaker
  └── ProductSuggestion     → suggestionBreaker
```

If **a single breaker is used for all HTTP calls in the application**, ProductSuggestion failures could block Inventory even while Inventory is healthy. Conversely, creating **a breaker ID per SKU/user/request** can cause state and metric label cardinality to explode.

Principles for choosing granularity:

1. **By dependency or operation group** sharing a failure domain/SLA.
2. Separate **reads** from **writes** when timeouts, retries, fallbacks, and criticality differ.
3. Do not shard unboundedly by dynamic parameters like SKU, account, or request ID.
4. Consider route, deployment region, or tenant isolation **only with sound technical reason and manageable scale**.
5. Keep breaker names **stable and free of sensitive data**, so configuration and dashboards align.

Breakers operate on the caller side. If multiple replicas of Order API exist, each replica usually has its own breaker state **unless the system explicitly shares state via another mechanism**. One replica being OPEN does not prove every replica is OPEN.

## 11. Classifying HTTP Errors Before Recording in Breaker Stats

HTTP responses and network errors must be classified accurately.

| Scenario | Real HTTP status present? | Should it count as a breaker failure? |
| --- | --- | --- |
| `200 OK` + valid data | Yes | Usually success |
| `204 No Content` per contract | Yes | Usually success |
| `400 Bad Request` due to invalid client request | Yes | Usually no — caller/contract error |
| `401/403` missing permission | Yes | Needs dedicated policy; do not silently fallback to success |
| `404 Not Found` when SKU does not exist | Yes | Usually no — valid business outcome |
| `409 Conflict` with business meaning | Yes | Usually no, if contract allows |
| `429 Too Many Requests` | Yes | Needs throttle/quota policy, do not blindly treat upstream as down |
| `500/502/503/504` | Yes | Usually treated as dependency failure |
| DNS/TCP/TLS timeout, connection reset | No, if no response received | Usually network failure |
| `200` but body decode error/invalid schema | Yes | May be dependency/contract failure, must classify |
| `CallNotPermittedException` from OPEN breaker | No new response | **Not a new HTTP failure from backend** |

A `404` could come from Inventory Service or from a **misconfigured gateway route**; its meaning depends on origin and API contract. Do not blindly map status 404 to "SKU missing" in every context.

### 11.1. Ignored Exceptions Are Not Failures

In Resilience4j:

- An exception **recorded as failure** increments the failure count.
- An exception not matching the record predicate may count as **success** for the breaker depending on configuration — even though the application still sees the exception.
- An **ignored** exception does not participate in statistics per the implementation's policy.

Thus, when you only want `StockNotFoundException` **not to affect dependency health**, choose the appropriate ignore/record policy and verify via tests; do not merely rename an exception expecting the breaker to infer its semantics.

## 12. Resilience4j: Configuring a Circuit Breaker in Java

Resilience4j provides `CircuitBreakerConfig`, `CircuitBreaker`, `CircuitBreakerRegistry`, along with decorators for functional interfaces or other integrations. You can create a breaker directly without depending on Spring annotations.

Example configuration for **reading Inventory**:

```java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig.SlidingWindowType;

CircuitBreakerConfig config = CircuitBreakerConfig.custom()
        .slidingWindowType(SlidingWindowType.COUNT_BASED)
        .slidingWindowSize(20)
        .minimumNumberOfCalls(10)
        .failureRateThreshold(50.0f)
        .slowCallRateThreshold(60.0f)
        .slowCallDurationThreshold(Duration.ofMillis(800))
        .waitDurationInOpenState(Duration.ofSeconds(10))
        .permittedNumberOfCallsInHalfOpenState(3)
        .build();

CircuitBreaker inventoryBreaker =
        CircuitBreaker.of("inventory-read", config);
```

This is an **illustrative policy**, not standard values for every system. Depending on request rate, SLA, and failure characteristics, appropriate thresholds can vary widely. The name `inventory-read` must stay consistent across configuration, metrics, and tests.

| Setting | Practical meaning |
| --- | --- |
| `slidingWindowType(COUNT_BASED)` | Tracks the most recent N calls |
| `slidingWindowSize(20)` | Window of up to 20 calls |
| `minimumNumberOfCalls(10)` | Waits for at least 10 counted calls before evaluating rates |
| `failureRateThreshold(50)` | 50% failure rate threshold |
| `slowCallDurationThreshold(800ms)` | Calls over 800 ms count as slow |
| `slowCallRateThreshold(60)` | 60% slow-call rate threshold |
| `waitDurationInOpenState(10s)` | Wait period before HALF_OPEN probing can occur |
| `permittedNumberOfCallsInHalfOpenState(3)` | Number of probes permitted in HALF_OPEN |

### 12.1. Failure Thresholds Do Not Replace HTTP Deadlines

An HTTP call that has been admitted when the server never responds is still subject to transport-configured **connect/read/response timeouts**. The breaker can only measure/receive outcomes per policy; it **does not impose an absolute deadline** or guarantee socket abortion itself.

Under high traffic, setting `minimumNumberOfCalls` too large can delay opening. Under low traffic, setting thresholds too small can cause OPEN from just a few random errors.

## 13. Configuring Exception Recording per the Inventory Contract

Choosing which errors count as **upstream unavailability**, which to ignore in stats, and which must propagate to the application cannot be handled with a blanket "all exceptions fail" rule.

Example with `RestClient`:

```java
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

CircuitBreakerConfig inventoryPolicy =
        CircuitBreakerConfig.custom()
                .slidingWindowSize(20)
                .minimumNumberOfCalls(10)
                .failureRateThreshold(50)
                .recordException(error ->
                        error instanceof HttpServerErrorException
                        || error instanceof ResourceAccessException)
                .ignoreExceptions(HttpClientErrorException.class)
                .build();
```

In this example:

- `HttpServerErrorException` (HTTP 5xx) and `ResourceAccessException` (typically Spring blocking client transport/I/O errors) are evaluated as failures.
- `HttpClientErrorException` subclasses (HTTP 4xx) are **ignored in breaker stats**. **They are still thrown to the caller** along the exception path, not turned into business success.
- Other exceptions not matching the predicate may be treated as successful outcomes by the breaker even though the caller receives an error. This is a **policy decision**, so important decoder/schema errors must be mapped into the recorded group if they truly reflect dependency failures.

**Caution:** ignoring **all 4xx** is only a starting policy. HTTP 429 can reflect quota and require dedicated handling, 401/403 must report credential errors, while 404 may be a valid NotFound. In production, design **typed error classes** or granular predicates and test before deploying.

### 13.1. Breaker Outcome Recording vs. Business Exception Mapping

Sometimes `retrieve().body(...)` throws `HttpClientErrorException.NotFound` by default. The application might want to return `Optional.empty()`:

```java
public java.util.Optional<Stock> findStock(String sku) {
    try {
        return java.util.Optional.ofNullable(
                guardedInventoryHttpCall(sku));
    } catch (HttpClientErrorException.NotFound notFound) {
        return java.util.Optional.empty();
    }
}
```

`guardedInventoryHttpCall(...)` is an adapter method; this snippet is valid only if **404 means the SKU does not exist per contract**. The breaker should wrap the HTTP call and record exceptions per policy before the adapter translates it into Optional. If you **swallow 404 into Optional.empty() inside the supplier** measured by the breaker, the breaker will see a "successful" outcome; that can be acceptable if intentional semantics, but it must be explicit.

## 14. Wrapping Spring RestClient with a Circuit Breaker

To make the boundary clear, use synchronous `RestClient` with `CircuitBreaker.decorateSupplier`:

```java
import java.util.function.Supplier;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import org.springframework.web.client.RestClient;

public record Stock(String sku, int available) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        // requestFactory must have timeouts/pooling configured separately.
        .build();

Supplier<Stock> networkSupplier = () ->
        restClient.get()
                .uri("/v1/stocks/{sku}", "SKU-42")
                .retrieve()
                .body(Stock.class);

Supplier<Stock> guarded =
        CircuitBreaker.decorateSupplier(
                inventoryBreaker, networkSupplier);

Stock result = guarded.get();
```

`inventoryBreaker` was created from `CircuitBreakerConfig` in section 12. This snippet **illustrates component usage**, not a complete Java file to copy top-level statements verbatim.

**Execution flow:**

1. Caller invokes `guarded.get()`.
2. Breaker checks permission.
3. If CLOSED/HALF_OPEN with slot available, supplier executes `RestClient` and makes the HTTP request.
4. If HTTP succeeds, breaker records result per timing/outcome.
5. If supplier throws, breaker applies exception policy.
6. If OPEN, supplier **is not run**, and caller receives `CallNotPermittedException`.

### 14.1. Observing Actual Request Counts

If an interceptor or test HTTP server counts requests actually sent to the backend, when OPEN that count **does not increase** for calls blocked by the breaker. However, the breaker decorator **does not automatically know about retries inside RestClient/transport**. If the transport or gateway retries silently, one permitted supplier invocation can produce multiple network attempts.

### 14.2. Where to Place the Breaker in an Adapter

A structure worth considering:

```text
OrderService (domain)
      |
StockGateway (domain port)
      |
InventoryGatewayAdapter
      |  - validate input
      |  - circuit breaker around HTTP operation
      |  - map HTTP status/DTO to domain result
      |
RestClient/WebClient + timeout + pool + TLS
      |
Inventory HTTP API
```

Do not force business logic to import `CallNotPermittedException` everywhere. The adapter can translate it into **DependencyUnavailable** or a typed result while preserving the cause for observability. Do not map every error to `OutOfStock`.

## 15. Spring Boot: Configuring Breakers via Properties

When using **Resilience4j Spring Boot integration**, instances can be configured via YAML. Example:

```yaml
resilience4j:
  circuitbreaker:
    instances:
      inventoryRead:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallRateThreshold: 60
        slowCallDurationThreshold: 800ms
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: false
```

The instance name must match the exact name used by code/annotations. Configurations can be organized across profiles: local tests with small windows, production with thresholds grounded in SLOs and real traffic.

### 15.1. Annotations Are One Way to Attach a Breaker, Not the Only Way

With a Spring Boot 3-compatible Resilience4j starter/aspect, annotations can be used:

```java
import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public final class InventoryService {
    private final RestClient client;

    public InventoryService(RestClient client) {
        this.client = client;
    }

    @CircuitBreaker(
            name = "inventoryRead",
            fallbackMethod = "whenUnavailable")
    public Stock find(String sku) {
        return client.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .body(Stock.class);
    }

    private Stock whenUnavailable(String sku, Throwable cause) {
        // Do not fake stock quantities!
        throw new InventoryUnavailableException(
                "Unable to verify stock availability", cause);
    }
}

final class InventoryUnavailableException
        extends RuntimeException {
    InventoryUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

In this example, `RestClient` is injected from a transport bean configured with timeouts/pooling. `Stock` was defined in section 14. The **fallback method** takes the same original parameters plus `Throwable`, with a return type compatible with the protected method.

**Spring AOP note:** Annotations work via the appropriate proxy/aspect. **Self-invocation** (a method within the same bean directly calling `this.find(...)`) can bypass the proxy and keep the breaker from running. Verify runtime wiring with integration tests; do not treat the presence of an annotation in source code as proof the circuit actually works.

### 15.2. Fallback Methods Must Still Classify Causes

`whenUnavailable(...)` above conservatively throws an exception. In production, a business `404` may require `NotFound` rather than a generic unavailable error. Using a single catch-all fallback for all exceptions risks masking `401/403`, `400`, or decode errors. Design explicit branches per contract, or keep classification in the adapter.

## 16. Spring WebClient: Protecting a Reactive Publisher

With `WebClient`, HTTP calls normally happen upon **subscription**. To let the breaker measure **reactive signals after subscription**, use the `resilience4j-reactor` integration and the appropriate operator:

```java
import java.time.Duration;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.reactor.circuitbreaker.operator.CircuitBreakerOperator;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();

Mono<Stock> read = webClient.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .timeout(Duration.ofSeconds(2))
        .transformDeferred(
                CircuitBreakerOperator.of(inventoryBreaker));
```

**Why `transformDeferred`?** It applies the decorator per subscription, allowing the breaker to evaluate permission for each subscription. Importing `CircuitBreakerOperator` requires a compatible **`resilience4j-reactor`** dependency; adding `WebClient` without this integration will not automatically protect the publisher with a breaker.

In this example, `timeout(...)` sits **before** `CircuitBreakerOperator` so reactive timeout exceptions pass through the breaker and can be recorded per policy. Reversing operator order may cause the breaker to see only a cancellation signal rather than a timeout exception; hence **operator order affects metrics**.

### 16.1. Do Not Fire-and-Forget Subscribe

Anti-pattern:

```java
public void refresh() {
    webClient.get()
            .uri("/v1/stocks/SKU-42")
            .retrieve()
            .bodyToMono(Stock.class)
            .subscribe(this::saveStock);
}
```

With a `void` return type, the caller cannot manage subscription, deadline, or errors. If the caller has already timed out, the request may still run and update state late. Prefer **returning `Mono/Flux`** so operation cancellation and fallbacks are coordinated in the same pipeline.

### 16.2. Flux Streaming Timeouts

`Flux<T>` can emit elements over a long period. `timeout(Duration)` usually governs the **idle time without signals between emissions**; it is not an absolute deadline for an SSE stream emitting regular heartbeats. A circuit breaker also does not replace byte/stream duration limits or subscription cancellation.

## 17. Managing Fallbacks: Not Equivalent to a Correct Result

A fallback is **application behavior when the HTTP layer/protection cannot produce the desired outcome**. It does not have to be a normal DTO.

| Task | Viable fallback | Dangerous fallback |
| --- | --- | --- |
| Auxiliary product name on UI | Placeholder with `degraded=true` | Faking a verified name |
| Recommendations list | Hide widget, flag no data available | Return empty list as if all results were searched |
| Stock at checkout | `Unavailable`/needs later verification | `available=0` or `available=999` |
| Checkout price | Disallow commit while unverified | Use stale price not permitted by contract |
| Reservation/Payment POST | Uncertain result + lookup/reconciliation | Return fake `SUCCESS` receipt |
| Access permission | Fail closed per policy | Return `allow=true` when auth service fails |

A cache-reading fallback must know **cache timestamp, TTL, tenant scope, and data sensitivity**. If the cache is too stale or lacks provenance/permission, return a safe error rather than fake data.

### 17.1. Result Types Expressing Degradation Explicitly

```java
public sealed interface StockLookup
        permits StockLookup.Found, StockLookup.Missing,
                StockLookup.Unavailable {

    record Found(Stock value) implements StockLookup {}
    record Missing() implements StockLookup {}
    record Unavailable(String reason) implements StockLookup {}
}
```

The application layer must handle all three branches: trustworthy data present, missing per contract, or unable to verify. **Never merge `Missing` and `Unavailable`** just to make code shorter.

### 17.2. Do Not Re-Call the Same Upstream from Fallback When OPEN

If a fallback calls Inventory directly again, it **defeats the purpose of the breaker**; when upstream fails, requests keep piling onto it. A fallback calling dependency B also needs its own timeout, breaker/bulkhead, and deadline to avoid cascading failures across backup layers.

## 18. Retry and Breaker: Using Together Requires Knowing the Order

An HTTP operation can be wrapped as:

```text
Pattern A: Retry outside breaker
  Retry -> CircuitBreaker -> HTTP

Pattern B: Breaker outside retry
  CircuitBreaker -> Retry -> HTTP
```

The two approaches are **not identical**:

| Composition | What the breaker typically sees | Risk |
| --- | --- | --- |
| Retry outside | Each attempt can pass through the breaker and be recorded individually | One logical request generates multiple failure samples |
| Breaker outside | One execution containing multiple retries may be counted as one outcome | Multiple HTTP attempts are masked behind one sample |

Exact semantics depend on decorator implementation and where retries occur (Feign core, Spring Retry, Reactor, gateway, mesh). Do not infer from Java method call counts alone; **count HTTP requests reaching the backend** and inspect breaker metrics to observe reality.

### 18.1. Retry Amplification

```mermaid
flowchart LR
    A["1 logical call"] --> B["App retries up to 3"]
    B --> C["Gateway retries up to 2"]
    C --> D["Mesh retries up to 2"]
    D --> E["Worst case: 12 attempts to backend"]
```

If every layer retries without coordination, an overloaded dependency receives multiplied load. Cap attempts, use backoff with jitter, enforce an overall deadline, and maintain a retry budget.

### 18.2. When the Breaker Is OPEN, Do Not Retry Immediately

A `CallNotPermittedException` usually means the breaker is blocking calls so upstream can rest. Retrying immediately with a tiny delay only creates a chain of exceptions, wasting CPU/threads/metrics without sending HTTP. Depending on the contract, return unavailable or apply bounded probing policies, **without looping in user requests waiting for the breaker to close**.

## 19. Idempotency: A Breaker Does Not Protect Already-Committed Transactions

Suppose the client sends:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.com
Content-Type: application/json
Idempotency-Key: order-842-reserve

{"sku":"SKU-42","quantity":2}
```

The server may have written the reservation while the response was lost. The breaker records a network error and may transition OPEN. **That does not prove the reservation was not created.**

```mermaid
sequenceDiagram
    participant C as Order API
    participant B as CircuitBreaker + HTTP client
    participant S as Inventory
    C->>B: reserve(order, operationKey)
    B->>S: POST /reservations
    S->>S: Commit succeeds
    Note over B,S: Response lost
    B-->>C: Transport error
    Note over C: Result UNKNOWN; breaker may record failure
```

Safe policy:

1. Keep the **same idempotency key** across attempts of the same logical operation if the upstream enforces this contract.
2. Do not fabricate a fake success receipt via fallback.
3. When the outcome is unknown, use status lookup/operation ID/outbox or API reconciliation.
4. Stop sending new attempts when the deadline expires or the breaker is OPEN.
5. Distinguish **logical business result** from **observed HTTP outcome**; network failure does not equate to transaction failure.

## 20. Bulkheads and Pool Limits: Protecting Before the Breaker Opens

An application with `minimumNumberOfCalls=20` can still allow **20 slow HTTP calls** through before gathering enough samples to OPEN. If each call waits 10 seconds, threads and pools can exhaust before state transitions.

```text
Order incoming requests
       |
       v
Bulkhead / concurrency admission (e.g. max 12)
       |
       v
CircuitBreaker inventoryRead
       |
       v
HTTP client / connection pool (timeout + reuse)
       |
       v
Inventory API
```

| Limit | Unit to watch |
| --- | --- |
| Bulkhead | Concurrent operations |
| Connection pool | Available/leased connections and queue |
| Rate limiter | Requests per unit time |
| Circuit breaker | Permission by failure/slow rate and state |
| Deadline | Maximum operation duration |

**Do not increase pool size indefinitely to fix an OPEN breaker or HTTP timeouts**; if upstream is failing, adding sockets only amplifies load. If response streams are not closed, pools will exhaust regardless of how well the breaker policy is tuned.

## 21. Observability: Know Why a Breaker Opened

A good dashboard does not merely show Order API HTTP 5xx rates. Fallbacks can make Order return 200 even while Inventory is down.

You should track:

| Signal | Meaning |
| --- | --- |
| Circuit breaker state | CLOSED, OPEN, HALF_OPEN, and special states |
| Failure rate / slow-call rate | Which threshold was exceeded |
| Call outcomes | Successful, failed, ignored, not permitted |
| Rejected calls | How many requests were blocked before transport |
| Fallback invocations | How many requests received degraded/exception outcomes |
| HTTP status from upstream | `404`, `429`, `503`, `504` when a response arrived |
| Transport exceptions | DNS/TLS/connect/read timeout/reset |
| Pool leased/pending | Whether resource contention exists |
| Logical operation duration | Whether SLA is exceeded |
| Retry attempts per operation | Whether retry amplification is occurring |
| Probe result/transition event | Whether HALF_OPEN recovered or reopened |

**Exact metric names** depend on Resilience4j, Micrometer, Spring Boot, connectors, and versions. Do not assume every metric is available merely by adding a dependency.

### 21.1. Listening to State Transition Events in Resilience4j

```java
inventoryBreaker.getEventPublisher()
        .onStateTransition(event -> {
            // Use structured logging and appropriate metrics.
            System.out.println(
                    "Circuit state: "
                    + event.getStateTransition());
        });
```

This example only prints transitions for illustration. In production:

- Do not log every rejected request unconditionally at ERROR level, flooding logs.
- Use normalized dependency/operation names; never put request IDs, SKUs, or tokens in metric labels.
- Never log credentials, cookies, full URIs with sensitive queries, or raw error bodies.
- Ensure observability callbacks are **fast and non-blocking**, so event handlers do not become bottlenecks themselves.

## 22. Recovery Phase: Avoiding "Thundering Herd"

When the breaker enters HALF_OPEN and probes succeed, state can return to CLOSED. If thousands of requests are waiting across gateways/services simultaneously, a newly recovered dependency may get hit by a **sudden traffic surge**.

A breaker is not an automatic **traffic ramp-up** mechanism. To mitigate thundering herds:

1. Keep bounded rate limiters/bulkheads active even when the breaker is CLOSED.
2. Retry with exponential backoff and jitter rather than retrying simultaneously.
3. Consider caching for appropriate read data to avoid redundant requests.
4. Tune thresholds/half-open probes based on SLOs and actual capacity.
5. Monitor p95/p99, timeout rates, and pool saturation upon returning to CLOSED.
6. Avoid excessive synthetic health checks to "force" HALF_OPEN, as they also generate load.

**Probes should represent the actual protected operation.** A `/health` endpoint always returning 200 does not prove `/v1/reservations` can process database transactions. If using a dedicated probe, understand what it measures and avoid conflating it with all dependency APIs.

## 23. Unit Testing: From CLOSED to OPEN with Controlled Calls

State-transition tests should use a fake supplier, **without network calls or sleep**. The goal is to verify thresholds, actual supplier invocations, and that OPEN rejects new calls.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import org.junit.jupiter.api.Test;

class CircuitBreakerStatesTest {

    @Test
    void opensAfterFailureThresholdAndSkipsSupplier() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .slidingWindowType(
                        CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
                .slidingWindowSize(4)
                .minimumNumberOfCalls(4)
                .failureRateThreshold(50.0f)
                .build();

        CircuitBreaker breaker = CircuitBreaker.of(
                "inventory-test-open", config);

        AtomicInteger actualInvocations = new AtomicInteger();
        Supplier<String> guarded = CircuitBreaker.decorateSupplier(
                breaker, () -> {
                    int n = actualInvocations.incrementAndGet();
                    if (n == 2 || n == 4) {
                        throw new IllegalStateException("upstream error");
                    }
                    return "ok";
                });

        assertEquals("ok", guarded.get());                   // 1
        assertThrows(IllegalStateException.class, guarded::get); // 2
        assertEquals("ok", guarded.get());                   // 3
        assertThrows(IllegalStateException.class, guarded::get); // 4

        // 2/4 = 50% and minimumNumberOfCalls reached.
        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());
        assertEquals(4, actualInvocations.get());

        assertThrows(CallNotPermittedException.class, guarded::get);
        // Supplier does not run a fifth time: rejected before network.
        assertEquals(4, actualInvocations.get());
    }
}
```

**What does this test prove?**

- A 50% rate across four recorded samples leads to `OPEN`.
- The fifth call throws `CallNotPermittedException`.
- The protected supplier **does not run** again — modeling not sending a new HTTP request.

**This test does not prove** Feign, RestClient, WebClient, or real connectors are wired to the breaker properly. Integration tests with a test HTTP server are needed to confirm request counts, headers, and network behavior.

### 23.1. Ignored Errors Need Dedicated Tests

Configure `ignoreExceptions(StockNotFoundException.class)` and have the supplier throw that exception. Verify:

1. The exception still reaches the caller/adapter to become NotFound.
2. Breaker metrics do not count it as a dependency failure.
3. Multiple missing SKUs per contract do not open the breaker.
4. When mixed with `503`, counted failures alone can still trip the breaker.

Do not test with an HTTP `404` from a server without knowing which exception class the client converts it into; `RestClient`, Feign, and WebClient may throw different exception types.

## 24. Unit Testing: Deterministic HALF_OPEN Probing and Closing

A way to test the state machine without wall-clock timers is **controlled state transitions via test API**. Example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import org.junit.jupiter.api.Test;

class HalfOpenProbeTest {

    @Test
    void closesWhenAllPermittedProbesSucceed() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
                .permittedNumberOfCallsInHalfOpenState(3)
                .failureRateThreshold(50.0f)
                .build();

        CircuitBreaker breaker = CircuitBreaker.of(
                "inventory-test-halfopen", config);
        breaker.transitionToOpenState();

        // Use direct state transitions only in unit tests.
        breaker.transitionToHalfOpenState();
        assertEquals(CircuitBreaker.State.HALF_OPEN,
                breaker.getState());

        AtomicInteger probes = new AtomicInteger();
        Supplier<String> guarded = CircuitBreaker.decorateSupplier(
                breaker, () -> {
                    probes.incrementAndGet();
                    return "recovered";
                });

        for (int i = 0; i < 3; i++) {
            assertEquals("recovered", guarded.get());
        }

        assertEquals(3, probes.get());
        assertEquals(CircuitBreaker.State.CLOSED,
                breaker.getState());
    }
}
```

`transitionToOpenState()` and `transitionToHalfOpenState()` serve **deterministic unit testing** here. In production, avoid forcing state manually to "bypass" thresholds unless governed by an operational runbook and proper access controls.

### 24.1. Testing Concurrent Probe Quota

To verify a fourth probe request does not exceed a quota of three:

1. Set `permittedNumberOfCallsInHalfOpenState = 3`.
2. Create three probes with a latch/barrier, holding them **in flight**.
3. Send a fourth call while all three slots are occupied.
4. Assert the fourth call fails with `CallNotPermittedException` and never touches upstream.
5. Release the three probes, verifying CLOSED/OPEN based on outcomes.

Do not rely on arbitrary `Thread.sleep` calls to guess that three probes started; **latches** keep tests reproducible across varying CI speeds.

### 24.2. When Probes Keep Failing

In another test, fail two of three probes; with `failureRateThreshold = 50%`, once enough outcomes are collected, the circuit can reopen. Verify:

- State returns to `OPEN` after sufficient probes and policy evaluation.
- New calls continue being rejected before transport.
- No additional HTTP requests occur even when the application invokes the proxy method.
- Upon reopening, wait duration/HALF_OPEN transition behavior applies per configuration.

## 25. Integration Testing: Verifying Backend Request Count

To prove the breaker **is genuinely wired into the HTTP client**, use a real socket test server such as MockWebServer or WireMock with the configured HTTP client and breaker. Example scenario:

```text
Setup:
  Breaker: COUNT_BASED window=4, minimumCalls=4,
           failureRateThreshold=50%
  HTTP test server: 4 queued responses:
           200, 503, 200, 503
  HTTP transport: small, finite connect/read timeouts

Execution:
  Send 4 requests sequentially through the same breaker
  Verify breaker transitions to OPEN
  Invoke 5th request

Assert:
  5th call is rejected or takes permitted fallback
  Test server received only 4 HTTP requests, not 5
  Total attempts accounted for HTTP client/gateway retries
  No connection/pool lease remains held after cleanup
```

When using Resilience4j Spring annotations, tests must exercise the **real proxy bean**; direct constructor calls or self-invocation within the same bean can bypass the aspect. When using WebClient publishers, tests must **subscribe** for requests to execute.

### 25.1. Watch Out for Automatic Retries

If RestClient/Feign/HTTP transport or a gateway retries `503`, "calling four times" may generate **more than four HTTP requests**. To test the breaker in isolation, disable retries or explicitly configure attempts. Then write a separate combined retry test measuring both **logical calls** and **network attempts**.

### 25.2. Zero Requests at Server Is Not Always the Breaker

No requests arriving at a test server can also happen due to DNS failure, unsubscribed publishers, unsent requests, pool acquire timeouts, or broken test wiring. To prove it was caused by an OPEN breaker, check **breaker state**, `CallNotPermittedException`/fallback execution, and **supplier/HTTP call counters**, not just a backend counter alone.

## 26. Testing When the Dependency Recovers

A complete recovery test needs to:

1. Generate enough failures to OPEN the breaker.
2. Verify new calls are blocked.
3. Transition the breaker to HALF_OPEN via test API or wait for timeout condition per configuration.
4. Permit the exact configured number of probes.
5. Return HTTP 200 with a valid body for probes.
6. Verify CLOSED after enough successful outcomes.
7. Send a new request and verify it actually reaches the backend.

**Do not assert only the final CLOSED state.** Prove rejections occurred during OPEN and that HALF_OPEN did not exceed probe quota. If using virtual time in tests, remember that **Reactor's virtual-time scheduler does not automatically advance Resilience4j's clock**; do not assume `StepVerifier.withVirtualTime` will transition breaker states without proper clock integration.

### 26.1. A Probe Is a Real Request and Can Cause Side Effects

If a breaker protects an order-creation POST, a HALF_OPEN probe can be **a real POST**, not a harmless health check. It requires idempotency and side-effect controls like any other POST. Never send a "fake probe" to a write endpoint just to check network connectivity unless upstream explicitly provides a test/read-only mode.

## 27. Testing Abnormal Network Conditions

Circuit breakers are often needed when upstream **does not just return 5xx**, but also exhibits TCP/TLS/DNS/timeout errors.

| Fault injection | Symptom at HTTP client | What should the breaker do? |
| --- | --- | --- |
| Unresponsive DNS server | Resolve timeout/unknown host | Record failure per transport policy |
| Blocked TCP connect | Connect timeout | Record failure if dependency/network failure |
| Invalid TLS certificate | TLS handshake/validation exception | Report security error; do not disable validation, policy may record failure |
| TCP connect succeeds, TLS server silent | Handshake timeout | Record timeout, do not treat as HTTP status |
| Server accepts request, never sends headers | Response timeout | Record failure and release task/connection |
| Immediate HTTP `503` | Actual HTTP status | Record failure per 5xx policy |
| Gateway returns `504` | HTTP status from gateway | Do not confuse with local socket timeout |
| HTTP `200` with invalid JSON schema | Decoder/contract exception | Decide failure recording per contract |
| Server returns `200` then truncates body | Body read error | Do not record success from headers alone |
| Very slow body transfer | Slow-call duration | May increase slow-call rate |
| Pool acquire expires | No HTTP request sent | Separate client resource saturation from backend outage in record policy |
| Breaker OPEN | Call rejected | Do not emit new HTTP attempts |
| HALF_OPEN probe drops mid-body | Probe failure | May reopen, must clean up response |

A useful test records both **error origin** and **actual backend HTTP request count**. Do not assert solely on total duration or the word `timeout` in an exception message.

## 28. Races and Cancellation: OPEN Does Not Recall In-Flight Requests

Suppose requests A, B, and C were admitted while CLOSED. B and C return 503, enough to trip the breaker OPEN. Meanwhile, A is reading a very slow body.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as CircuitBreaker
    participant U as Inventory
    A->>B: Request permission while CLOSED
    B-->>A: Permitted
    A->>U: HTTP GET
    Note over B,U: Other requests fail -> breaker OPEN
    Note over A,U: A may still be slowly reading body
    A-->>B: Completes or times out later
    Note over B: Breaker records outcome per A's lifecycle
```

**An OPEN breaker does not force A to stop.** You still need transport timeouts/deadlines, async/Reactive Streams cancellation, and explicit response lifecycle management. Otherwise, the pool still holds `leased` connections and threads stay blocked even while all new requests are rejected.

### 28.1. Distinguishing Fast Rejection from Caller Timeout

- **CallNotPermittedException**: breaker rejected a new call due to state/permission, usually without creating a network request.
- **Connect/read timeout**: transport attempted an I/O phase that did not finish within the limit.
- **Overall deadline exceeded**: logical operation exhausted its budget, potentially while waiting on pools/retries/processing.

These have different metrics and retry semantics. Do not map them all to a fake upstream `HTTP 503`.

## 29. When Should You Not Share a Single Breaker?

Consider an Inventory API with two endpoints:

```text
GET  /v1/stocks/{sku}     -> lookup, cacheable per policy
POST /v1/reservations     -> write transaction, with idempotency key
```

If they share one breaker, frequent GET errors could block critical reservation POSTs, or validation-related POST errors could open the breaker and impact GETs. Separating `inventoryRead` and `reservationWrite` can make sense **when they have different SLAs, error semantics, and fallback policies**.

However, both endpoints might share a single dead database; there is no single right answer for every system. Identify failure domains and operation criticality to decide:

| Criterion | Separate breakers | Shared breaker |
| --- | --- | --- |
| Endpoints have different retry policies | Usually sensible | Easy to mix policies |
| Reads and writes differ in criticality | Usually sensible | Risk of blocking wrong functionality |
| Same dependency, same SLA and error semantics | May be redundant | Can be simpler |
| Very low rate per endpoint | Windows may lack samples | Shared samples steadier, though masks local faults |
| Too many instances | Metrics/cardinality hard to manage | Simpler |

**Do not create breakers per SKU** to reduce noise; dynamic names can generate millions of breaker/metric series. Fix identities by dependency/operation and treat input as request data, not metric dimensions.

## 30. Special States and Operational Actions

Beyond CLOSED/OPEN/HALF_OPEN, Resilience4j can have:

| State | High-level operational meaning | Caution |
| --- | --- | --- |
| `DISABLED` | Normal protection/measurement bypassed | Failing dependency may still receive traffic |
| `FORCED_OPEN` | Forces call rejection regardless of thresholds | Needs runbook to revert |
| `METRICS_ONLY` | Collects metrics without opening to block calls | Does not shed load when dependency fails |

These states are **not HTTP responses** and should not be arbitrarily equated with `HTTP 503`. Manual state transitions must be access-controlled and audited, especially in payments or critical dependencies.

### 30.1. Resetting Metrics Can Erase Incident Context

Resetting/recreating a breaker alters state and statistics. Never run "reset all breakers" as a default incident response: it can unleash requests onto an unhealthy upstream and destroy diagnostic context. Keep an audit trail, target the exact instance, and plan load shedding.

## 31. Circuit Breaker Design Checklist

1. **Boundary:** Does the breaker wrap the right dependency/operation, neither overly broad nor per-SKU?
2. **Name:** Is the ID stable and aligned across config, tracing, metrics, and code?
3. **Closed:** Do window and minimum calls match traffic, avoiding opening on tiny samples?
4. **Failure policy:** Are business HTTP 4xx, 429, 5xx, timeouts, decode errors, and `CallNotPermitted` clearly classified?
5. **Slow calls:** Are duration and slow-rate thresholds grounded in p95/p99/SLO?
6. **Open:** Is it understood that OPEN blocks new calls without cancelling in-flight ones?
7. **Half-open:** Are probes capped, timed out, and handled if unfinished?
8. **Recovery:** Are traffic/bulkhead/rate limits active when returning to CLOSED?
9. **Timeouts:** Are connect, pool lease, read/response timeouts, and overall deadlines set on the HTTP stack?
10. **Retries:** Are attempt budgets, backoff/jitter, and decorator ordering explicit?
11. **Fallbacks:** Do fallbacks return degraded/cached results with timestamp/source when permitted, never fake outcomes?
12. **Side effects:** Do payment/reservation POSTs have idempotency keys and reconciliation on lost responses?
13. **Resources:** Are response bodies/streams consumed/closed on all branches, and is connection pooling healthy?
14. **Observability:** Are state transitions, outcomes, rejections, fallbacks, HTTP/transport statuses, and retry counts metered?
15. **Tests:** Are there unit tests for CLOSED→OPEN, HALF_OPEN probes, and integration tests for **backend request count**?
16. **Versions:** Are Resilience4j integrations, Spring Boot/Cloud, JDK HttpClient/Apache/Netty aligned without deprecated APIs?
17. **Runbook:** When a circuit stays OPEN, does the team have procedures for checking downstream, recovery, and manual overrides?

## 32. Decision Summary Table

| When you observe this | State/action | What **not** to do |
| --- | --- | --- |
| A few calls fail below minimum samples | CLOSED; keep measuring | Force circuit open with ad-hoc non-policy logic |
| Enough samples, 5xx/timeouts reach threshold | Transition OPEN, reject new calls | Retry infinitely to "check if recovered" |
| OPEN and probe time not reached | Fail fast / conditional fallback | Bypass breaker to call same upstream |
| OPEN wait elapsed and new call arrives | Permit HALF_OPEN per policy | Unleash all traffic at once |
| HALF_OPEN has a few successful probes | Continue gathering full probe count | Declare recovered after a single 200 |
| HALF_OPEN probes healthy | CLOSED | Immediately turn off rate limiters/bulkheads |
| HALF_OPEN probes fail | Reopen to OPEN | Treat as auth/404 without classification |
| Caller times out while HTTP still runs | Cancel/close per transport, watch cleanup | Assume breaker OPEN frees sockets |
| POST times out after send | Result unknown, idempotency/lookup | Return fake success or retry with a new key |
| Fallback returns cache | Attach source, age, and policy | Use stale cache as real checkout price/stock |

## 33. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "CLOSED means the dependency is definitely healthy." | It is merely the state admitting calls; scattered failures may still occur. |
| "OPEN means all running requests are stopped." | Primarily rejects new calls; in-flight calls need separate timeouts/cancellation. |
| "HALF_OPEN means recovered." | Merely a bounded probing phase. |
| "Breakers automatically enforce network timeouts." | HTTP transport and overall operations need independent timeouts. |
| "Breakers count all 4xx as outages." | 404/400 are often business/caller results; 429 has its own quota policy. |
| "HTTP 200 always means business success." | Bodies can violate schemas, truncate, or fail business rules. |
| "Upstream `503` must always be retried immediately." | Can amplify load; consider idempotency, backoff, and deadlines. |
| "`CallNotPermittedException` is an HTTP 503 from backend." | Usually no new HTTP request/response occurred. |
| "Circuit breakers control connection counts." | Connection pools/bulkheads manage resource limits. |
| "The very first failure definitely opens the breaker." | Needs sufficient samples and threshold attainment unless specially configured/forced. |
| "Setting window=20 means waiting 20 calls before opening." | If minimum is smaller, policy can evaluate once minimum is reached. |
| "One successful probe closes the circuit." | Depends on probe count and policy; usually requires full probe results. |
| "After 10 seconds OPEN sends an HTTP health probe." | Transitions can be lazy; no synthetic requests without callers unless configured. |
| "Fallback returning an object means dependency is healthy." | Object may be degraded or stale. |
| "POST timeout guarantees server did not commit." | Response can be lost after commit; reconciliation is required. |
| "Increasing max pool fixes an open circuit breaker." | Can simply overload upstream faster. |
| "Resilience4j annotations on private/internal self-calls always work." | Spring AOP/proxy wiring and self-invocation must be verified. |
| "Having Resilience4j dependencies automatically protects HTTP calls." | Decorators/operators/annotations must be active with matching instance names. |
| "HTTP 200 metrics on Order API mean all upstreams are healthy." | Fallbacks can mask outages; monitor breakers and fallbacks separately. |
| "One breaker per request ID improves isolation." | Dynamic IDs cause state and metric cardinality explosions. |

## 34. Summary

**A circuit breaker is a caller-side state machine** designed to contain cascading failures when an HTTP dependency fails or slows down:

- **`CLOSED`:** lets calls pass, collects sufficient outcomes, and measures failure/slow-call rates over a sliding window.
- **`OPEN`:** rejects new calls before issuing requests, relieving pressure on an unhealthy dependency.
- **`HALF_OPEN`:** permits a small number of probes, transitioning to **CLOSED** if recovered or **OPEN** if still failing policy.

With **Resilience4j**, `minimumNumberOfCalls`, `slidingWindowSize`, `failureRateThreshold`, `slowCallRateThreshold`, `waitDurationInOpenState`, and `permittedNumberOfCallsInHalfOpenState` govern state transitions. **HTTP status/exception classification** is equally critical: a business `404` or quota `429` does not automatically prove backend outage.

Within **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, a breaker is **only one component of a reliable HTTP client**. Combine it with transport timeouts, overall deadlines, bounded retries, bulkheads/rate limiters, connection pooling, cancellation, labeled fallbacks, and idempotency for writes. Tests must prove that **OPEN sends no new requests**, **HALF_OPEN caps probes**, and **in-flight requests still clean up resources**. When these boundaries are clear, circuit breakers improve fault tolerance without hiding business truth.
