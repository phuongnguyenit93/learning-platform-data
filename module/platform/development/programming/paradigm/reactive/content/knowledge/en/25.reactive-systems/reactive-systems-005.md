# Fault Isolation with Bulkheads and Circuit Breaking

A reactive service can handle many concurrent requests on a small number of threads. That improves resource efficiency, yet it also allows a slow or failing dependency to consume all of the application's connections, processing slots, and waiting memory. Two mechanisms commonly used to limit blast radius are the **bulkhead** and the **circuit breaker**. A bulkhead limits the number of operations permitted to run concurrently; a circuit breaker stops sending new requests to a dependency showing signs of failure.

This lesson belongs to the **Reactive Systems** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is applying bulkheads and circuit breakers with Reactor, and understanding how operators interact with backpressure, timeouts, fallbacks, and cancellation.

After this lesson, you will be able to:

- Explain how bulkheads and circuit breakers protect different parts of a system.
- Limit concurrent requests using a Resilience4j semaphore bulkhead.
- Configure a circuit breaker with a sliding window, failure rate, and half-open state.
- Set timeouts so slow calls have an opportunity to be recorded as slow calls or failures.
- Order operators so bulkhead rejections are not miscounted as dependency failures.
- Choose fallbacks and retries without masking errors or amplifying load.
- Test bulkhead rejections, circuit breaker open states, and permit release upon cancellation.

## 1. Two Mechanisms, Two Kinds of Risk

Suppose a WebFlux API calls a product catalog service. When the catalog service slows down, requests can wait a long time and hold connections, buffers, or processing slots. When the service repeatedly returns errors, the application keeps sending new requests, adding load to an already struggling dependency.

Bulkheads and circuit breakers address two different problems:

| Mechanism | Question Answered | Primary Behavior |
|---|---|---|
| Bulkhead | How many calls are allowed to use this resource concurrently? | Grants permits for calls within the limit; rejects or waits when permits are exhausted. |
| Circuit breaker | Is the dependency healthy enough to receive new calls? | Monitors outcomes and slowness; opens the circuit when failure thresholds are met. |

A bulkhead protects local processing capacity. A circuit breaker protects the system from continuing to call a failing dependency. They are commonly used together alongside timeouts and queue limits.

```text
                         Request
                            |
                            v
                    +---------------+
                    |   Bulkhead    |
                    | limits        |
                    | concurrency   |
                    +---------------+
                            |
                            v
                    +---------------+
                    | Circuit       |
                    | Breaker       |
                    | decides       |
                    | whether to    |
                    | call dep      |
                    +---------------+
                            |
                            v
                    Remote dependency
```

The diagram depicts one common arrangement. Operator ordering in code determines which mechanism receives and observes errors from the other; choose the order deliberately.

## 2. Bulkhead: Limiting Concurrent Calls

Bulkheads take their name from ship compartments: a flooded compartment should not sink the entire ship. In software, we bound resources or concurrency per dependency so an incident on one branch does not exhaust the application's entire capacity.

For example, a service calls three dependencies:

- Catalog: at most 30 concurrent calls.
- Recommendation: at most 8 concurrent calls.
- Audit: at most 12 concurrent calls.

If Recommendation slows down and consumes all 8 permits, Catalog calls can still continue using their own pool. This isolates incidents across dependencies.

### Semaphore Bulkhead vs. Thread-Pool Bulkhead

Resilience4j provides two common bulkhead models:

| Type | Mechanism | Characteristics |
|---|---|---|
| Semaphore bulkhead | Grants a permit per active call | Limits concurrency; does not create dedicated threads and does not switch schedulers. |
| Thread-pool bulkhead | Uses a bounded thread pool and queue | Isolates execution via a dedicated pool with bounded threads and queue. |

With Reactor, `BulkheadOperator` integrates a semaphore bulkhead into a Publisher. It does not turn a blocking call into a non-blocking one and does not move execution onto another thread. If a dependency uses a blocking API, schedule it on an appropriate scheduler such as `Schedulers.boundedElastic()`, or replace it with a reactive client.

A thread-pool bulkhead is a different execution model. When integrating with Reactor, use Resilience4j's compatible API/adapter to convert a `CompletionStage` or submitted task into a Publisher. Do not mistakenly pass a `ThreadPoolBulkhead` into the operator meant for a semaphore `Bulkhead`.

## 3. Configuring a Semaphore Bulkhead with Resilience4j

Examples use Resilience4j 2.x and Reactor. Manage dependencies with a consistent BOM/version in your project:

```xml
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-reactor</artifactId>
</dependency>
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-bulkhead</artifactId>
</dependency>
<dependency>
    <groupId>io.github.resilience4j</groupId>
    <artifactId>resilience4j-circuitbreaker</artifactId>
</dependency>
```

Create a shared bulkhead for the Catalog dependency:

```java
BulkheadConfig config = BulkheadConfig.custom()
    .maxConcurrentCalls(30)
    .maxWaitDuration(Duration.ZERO)
    .build();

Bulkhead catalogBulkhead = Bulkhead.of("catalog", config);
```

- `maxConcurrentCalls(30)` caps concurrent permit-holding calls at 30.
- `maxWaitDuration(Duration.ZERO)` rejects immediately when permits are exhausted instead of waiting in the bulkhead queue.

Apply it to a Publisher:

```java
Mono<Product> product = webClient.get()
    .uri("/products/{id}", productId)
    .retrieve()
    .bodyToMono(Product.class)
    .transformDeferred(BulkheadOperator.of(catalogBulkhead));
```

Upon subscription, the operator attempts to acquire a permit before allowing the call to proceed. The permit is released when the Publisher finishes with complete or error, or when the subscription is canceled. If a permit cannot be acquired under the configured wait policy, downstream receives `BulkheadFullException`.

### A Bulkhead Must Be Shared Across Requests Requiring the Same Limit

Do not create a new `Bulkhead` inside every controller invocation:

```java
// Avoid: each request gets its own limit, so no shared limit is enforced.
Mono<Product> find(String id) {
    Bulkhead bulkhead = Bulkhead.ofDefaults("catalog");
    return callCatalog(id).transformDeferred(BulkheadOperator.of(bulkhead));
}
```

Create an application-scoped instance per dependency, such as a singleton Spring bean:

```java
@Configuration
class ResilienceConfiguration {
    @Bean
    Bulkhead catalogBulkhead() {
        BulkheadConfig config = BulkheadConfig.custom()
            .maxConcurrentCalls(30)
            .maxWaitDuration(Duration.ZERO)
            .build();
        return Bulkhead.of("catalog", config);
    }
}
```

A shared instance lets subscriptions within the same process share the limit. This bulkhead is still per application instance; if you run 5 replicas, cluster-wide concurrency can reach up to 5 times the per-instance limit. If a cluster-wide quota is required, coordinate at a gateway, service mesh, or distributed coordinator.

## 4. How Bulkheads Differ from `flatMap` Concurrency and Schedulers

Reactor has several throttling tools with different scopes:

| Tool | Scope of Limit | Shared Across Multiple Requests? |
|---|---|---|
| `flatMap(mapper, concurrency)` | Active inner Publishers within a specific pipeline | No; the limit is bound to that pipeline execution. |
| Semaphore bulkhead | Calls concurrently using a dependency within a process | Yes, if pipelines share the instance. |
| `Schedulers.parallel()` | Execution context for CPU-bound tasks | Not a dependency request limit. |
| `Schedulers.boundedElastic()` | Thread resources for blocking work | Does not replace per-dependency concurrency policies. |

`flatMap` example:

```java
Flux<Product> products = productIds
    .flatMap(id -> callCatalog(id), 10);
```

`10` limits concurrent inner Publishers in this pipeline. If 100 independent HTTP requests execute the pipeline simultaneously, each request can have up to 10 inner Publishers; total calls can still exceed 10. Only a shared bulkhead establishes a process-wide concurrency cap per dependency.

A scheduler is not a bulkhead either. `publishOn(Schedulers.parallel())` switches the execution context without guaranteeing an upper bound on Catalog calls. Conversely, a semaphore bulkhead caps permits without switching execution threads.

## 5. Circuit Breaker: Stopping Calls to a Failing Dependency

A circuit breaker monitors call outcomes and transitions state based on configured thresholds. Three primary states:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure rate / slow call rate reaches threshold
    OPEN --> HALF_OPEN: wait duration elapses and probe arrives (or auto transition enabled)
    HALF_OPEN --> CLOSED: probe calls succeed
    HALF_OPEN --> OPEN: probe calls fail
```

- **CLOSED:** permits calls to pass through and records outcomes.
- **OPEN:** rejects new calls immediately.
- **HALF_OPEN:** permits a limited number of probe calls to assess whether the dependency has recovered.

If probe calls are healthy enough, the breaker closes; if they keep failing, the breaker reopens.

Circuit breakers may also have additional operational states such as `DISABLED`, `FORCED_OPEN`, or `METRICS_ONLY`, depending on the library and configuration. The three states above represent the standard self-healing lifecycle.

### Sliding Window and Failure Thresholds

A circuit breaker typically evaluates a statistical window:

- **Count-based window:** the most recent N calls.
- **Time-based window:** outcomes within a time duration.
- **Minimum number of calls:** minimum sample count before evaluating rates.
- **Failure rate threshold:** failure percentage high enough to open the circuit.
- **Slow call rate threshold:** slow-call percentage high enough to open the circuit.

For example, a window of 20 calls, minimum 10 samples, and a 50% failure rate threshold means the breaker only begins evaluating once at least 10 outcomes exist. If the failure rate in the window reaches or exceeds 50%, the breaker transitions to OPEN.

### A Circuit Breaker Is Not a Timeout or Bulkhead

- A circuit breaker does not limit concurrent in-flight calls while CLOSED.
- A circuit breaker does not terminate a hanging request on its own; timeouts are required to bound wait duration.
- When transitioning to OPEN, the breaker rejects new calls; previously permitted calls typically continue until completion or cancellation by another mechanism.
- A circuit breaker does not retry on its own and does not generate fallback data.

Therefore, circuit breakers are usually combined with timeouts, bulkheads, and a dedicated fallback policy.

## 6. Configuring a Circuit Breaker

Example configuration of a breaker for Catalog:

```java
CircuitBreakerConfig config = CircuitBreakerConfig.custom()
    .slidingWindowType(CircuitBreakerConfig.SlidingWindowType.COUNT_BASED)
    .slidingWindowSize(20)
    .minimumNumberOfCalls(10)
    .failureRateThreshold(50)
    .slowCallDurationThreshold(Duration.ofSeconds(2))
    .slowCallRateThreshold(60)
    .waitDurationInOpenState(Duration.ofSeconds(5))
    .permittedNumberOfCallsInHalfOpenState(3)
    .build();

CircuitBreaker catalogCircuitBreaker =
    CircuitBreaker.of("catalog", config);
```

Parameters should be tuned to real latency and traffic:

- `slidingWindowSize(20)`: evaluates the last 20 calls.
- `minimumNumberOfCalls(10)`: requires at least 10 outcomes before evaluation.
- `failureRateThreshold(50)`: opens the circuit when the failure rate reaches 50% or higher.
- `slowCallDurationThreshold(2s)`: calls taking longer than two seconds count as slow calls.
- `slowCallRateThreshold(60)`: opens the circuit if the slow-call rate reaches threshold after minimum samples.
- `waitDurationInOpenState(5s)`: waits at least five seconds before allowing HALF_OPEN probes. With default settings where automatic transition is disabled, the next call after the wait triggers the transition; if automatic transition is enabled, the breaker transitions automatically when the timer expires.
- `permittedNumberOfCallsInHalfOpenState(3)`: allows at most three concurrent probe calls as configured.

### Choosing Which Exceptions Count as Failures

Not every exception indicates a broken dependency. For example, validation errors or business `404` responses may be normal request outcomes and should not trip the breaker.

Resilience4j lets you configure `recordExceptions`, `ignoreExceptions`, or a failure-recording predicate. When `recordExceptions` is specified, exceptions not matching that list are treated as successful outcomes under configuration semantics; `ignoreExceptions` excludes specified exceptions from the calculation. Explicitly specify which errors signify dependency failures, such as network timeouts, connection errors, or upstream server errors.

`BulkheadFullException` reflects a local application limit, not evidence that Catalog is failing. If operator ordering passes this exception through the circuit breaker, either exclude it from failure statistics or adjust operator order so the breaker only measures calls actually sent to the dependency.

## 7. Applying CircuitBreakerOperator to Mono and Flux

Resilience4j provides a Reactor operator to wrap Publishers. For `Mono`:

```java
Mono<Product> protectedCall = webClient.get()
    .uri("/products/{id}", productId)
    .retrieve()
    .bodyToMono(Product.class)
    .transformDeferred(CircuitBreakerOperator.of(catalogCircuitBreaker));
```

`transformDeferred` applies the operator per subscription. On subscribe, the circuit breaker checks whether the call is permitted. If OPEN, downstream receives `CallNotPermittedException` without invoking the remote source. If permitted, the Publisher's completion or error updates breaker statistics per configuration.

For `Flux`, the operator can wrap a multi-element stream:

```java
Flux<PriceUpdate> updates = webClient.get()
    .uri("/prices/stream")
    .retrieve()
    .bodyToFlux(PriceUpdate.class)
    .transformDeferred(CircuitBreakerOperator.of(priceCircuitBreaker));
```

Exercise caution when wrapping long-lived or infinite streams such as SSE/WebSocket. A subscription may only be recorded when a terminal signal arrives; a non-terminating stream can hold an active call for a long time without producing completion samples like a typical request-response. A bulkhead would also hold a permit for the entire stream lifetime. For long-lived streams, design protection around connections or individual operations/messages rather than applying short-HTTP-request configs verbatim.

## 8. Timeouts Must Sit Inside the Circuit Breaker's Observation Scope

A circuit breaker can only evaluate a slow call once the call finishes and execution duration is measured. If a dependency hangs indefinitely, it produces no outcome for the breaker to record. Place the timeout inside the region wrapped by the breaker so timeouts become error signals observed by the breaker:

```java
Mono<Product> remoteCall = webClient.get()
    .uri("/products/{id}", productId)
    .retrieve()
    .bodyToMono(Product.class)
    .timeout(Duration.ofSeconds(2))
    .transformDeferred(CircuitBreakerOperator.of(catalogCircuitBreaker));
```

Here, the circuit breaker wraps the timeout operation. If two seconds pass with no result, `TimeoutException` propagates through the breaker scope and can be counted as a failure if configured to record that exception.

If the timeout is placed outside the circuit breaker:

```java
Mono<Product> remoteCall = webClient.get()
    .uri("/products/{id}", productId)
    .retrieve()
    .bodyToMono(Product.class)
    .transformDeferred(CircuitBreakerOperator.of(catalogCircuitBreaker))
    .timeout(Duration.ofSeconds(2));
```

the timeout occurs outside the breaker boundary. The breaker may only see downstream cancellation rather than `TimeoutException` as an error of the wrapped Publisher. If the goal is to count dependency timeouts toward the failure rate, place the timeout inside the breaker and verify exception recording settings.

Reactor's timeout also does not replace connect/read timeouts at the HTTP client. Configure timeouts at both the transport layer and the Publisher layer aligned with the total request deadline.

## 9. Combining Bulkheads and Circuit Breakers in the Right Order

A useful arrangement places the timeout inside the circuit breaker scope and the semaphore bulkhead outside the circuit breaker:

```java
Mono<Product> primary = webClient.get()
    .uri("/products/{id}", productId)
    .retrieve()
    .bodyToMono(Product.class)
    .timeout(Duration.ofSeconds(2))
    .transformDeferred(CircuitBreakerOperator.of(catalogCircuitBreaker))
    .transformDeferred(BulkheadOperator.of(catalogBulkhead));
```

With this arrangement:

1. The bulkhead acquires a permit before the subscription enters the circuit breaker.
2. The circuit breaker checks state and allows the call to proceed only if permitted.
3. The timeout lies inside the Publisher observed by the circuit breaker.
4. When the source completes, errors, or cancels, the bulkhead releases the permit.
5. If the bulkhead rejects due to exhausted permits, `BulkheadFullException` is emitted outside the circuit breaker and is not miscounted as a Catalog failure.

Reversing operator order changes error observation scope. For instance, when the circuit breaker wraps outside the bulkhead, `BulkheadFullException` can pass through the circuit breaker and affect statistics unless ignored. Explicitly decide whether the breaker should measure dependency failures only or local coordination rejections as well.

## 10. Fallbacks After Guard Operators Have Recorded Failures

Fallbacks should sit after the operators guarding the primary call. That way, the circuit breaker can record primary-source failures before the application falls back to cache or a default value.

```java
Mono<Product> findProduct(String productId) {
    Mono<Product> primary = webClient.get()
        .uri("/products/{id}", productId)
        .retrieve()
        .bodyToMono(Product.class)
        .timeout(Duration.ofSeconds(2))
        .transformDeferred(CircuitBreakerOperator.of(catalogCircuitBreaker))
        .transformDeferred(BulkheadOperator.of(catalogBulkhead));

    return primary
        .onErrorResume(CallNotPermittedException.class,
            error -> productCache.find(productId))
        .onErrorResume(BulkheadFullException.class,
            error -> productCache.find(productId))
        .onErrorResume(TimeoutException.class,
            error -> productCache.find(productId));
}
```

The example uses cache for three cases: circuit breaker OPEN, bulkhead permits exhausted, and primary call timed out. In production applications, avoid duplicating fallback code by extracting a helper method and only fall back when cached data meets freshness, tenant, and authorization requirements. The cache itself also needs its own timeouts and resource bounds so it does not become the next overloaded dependency.

Do not place `onErrorResume` inside the Publisher measured by the circuit breaker if you want the breaker to record primary-source failures. If a fallback succeeds before the error reaches the breaker, the breaker may see only a successful completion and fail to detect that the primary dependency is down.

### Fallback Is Not Retry

- Fallback switches to an alternative source or result.
- Retry resubscribes to the primary source under a policy.
- Circuit breaker rejects new calls while in the OPEN state.

Do not retry `CallNotPermittedException`: the breaker has already decided to pause calling the dependency. Repeated retries only create local load. To try again, wait for a permitting state or use a controlled fallback.

## 11. Combining Retries with Circuit Breakers

Retries and circuit breakers interact depending on operator order. A common setup retries transient errors inside the circuit breaker scope so the breaker observes the outcome of a logical operation including retries:

```java
Mono<Product> primary = webClient.get()
    .uri("/products/{id}", productId)
    .retrieve()
    .bodyToMono(Product.class)
    .timeout(Duration.ofSeconds(2))
    .retryWhen(Retry.max(1)
        .filter(TransientNetworkException.class::isInstance))
    .transformDeferred(CircuitBreakerOperator.of(catalogCircuitBreaker));
```

In this structure, the breaker measures a Publisher that already includes one retry. If the final retry succeeds, the breaker can record a successful call; if it still fails, the breaker records the final failure. The alternative ordering causes each attempt to be counted as a separate call. Choose semantics matching how you want dependency statistics tracked.

Retries increase request volume sent upstream. Only retry transient errors, cap attempts, add backoff/jitter when appropriate, and ensure operations are safe to repeat. Do not retry validation errors, authorization errors, or rejections from a bulkhead or circuit breaker.

## 12. Testing Bulkhead Rejection and Permit Release

You can test a semaphore bulkhead using a never-ending Publisher to hold the first subscription's permit:

```java
Bulkhead bulkhead = Bulkhead.of(
    "test-catalog",
    BulkheadConfig.custom()
        .maxConcurrentCalls(1)
        .maxWaitDuration(Duration.ZERO)
        .build()
);

Flux<String> guarded = Flux.<String>never()
    .transformDeferred(BulkheadOperator.of(bulkhead));

Disposable first = guarded.subscribe();

StepVerifier.create(guarded)
    .expectError(BulkheadFullException.class)
    .verify();

first.dispose();

assertThat(bulkhead.getMetrics().getAvailableConcurrentCalls())
    .isEqualTo(1);
```

The first subscription holds the permit because the `never` source has not terminated. The second subscription is rejected due to `maxConcurrentCalls(1)`. When the first subscription is disposed, cancellation propagates to the operator and the permit is released. The test verifies available permits return to one.

## 13. Testing Circuit Breaker Transition to OPEN

For deterministic testing, use a small window and low minimum call count:

```java
CircuitBreakerConfig config = CircuitBreakerConfig.custom()
    .slidingWindowSize(2)
    .minimumNumberOfCalls(2)
    .failureRateThreshold(50)
    .waitDurationInOpenState(Duration.ofSeconds(30))
    .build();

CircuitBreaker breaker = CircuitBreaker.of("test-catalog", config);

Mono<String> failing = Mono.<String>error(new IOException("upstream down"))
    .transformDeferred(CircuitBreakerOperator.of(breaker));

StepVerifier.create(failing)
    .expectError(IOException.class)
    .verify();

StepVerifier.create(failing)
    .expectError(IOException.class)
    .verify();

assertThat(breaker.getState()).isEqualTo(CircuitBreaker.State.OPEN);

StepVerifier.create(
        Mono.just("should-not-run")
            .transformDeferred(CircuitBreakerOperator.of(breaker))
    )
    .expectError(CallNotPermittedException.class)
    .verify();
```

Two failures satisfy the minimum sample size and produce a 100% failure rate, so the breaker transitions to OPEN. The next subscription is rejected with `CallNotPermittedException`. In this test, the failing Publisher is cold, so each subscription creates a distinct call recorded by the breaker.

Additional tests should verify:

- Successes are recorded as success.
- Business exceptions are ignored or not recorded as dependency failures per config.
- Timeouts count toward failure/slow-call rates per policy.
- After `waitDurationInOpenState`, the breaker permits a limited number of probes in HALF_OPEN.
- Fallbacks execute only after appropriate failures and are not mistakenly recorded as primary-source successes by the circuit breaker.

## 14. Observability and Operations

Bulkheads and circuit breakers must be observed via metrics and events, not only error logs. Useful signals include:

| Component | Metrics or Events to Track | Warning Signs |
|---|---|---|
| Bulkhead | Available concurrent calls, maximum allowed calls, rejected calls | Permits frequently at 0 or rising rejection rate. |
| Circuit breaker | State, failure rate, slow call rate, buffered calls | Repeated OPEN states or HALF_OPEN failing to recover. |
| Dependency | Latency, timeouts, HTTP statuses, connection errors | Rising p95/p99 or increasing upstream errors. |
| Fallback | Fallback count, fallback latency, cache hit/miss | Fallback becoming a prolonged primary path. |
| Pipeline | Cancellations, queue sizes, in-flight calls | Tasks held too long or failing to release resources. |

Resilience4j provides a metrics/event API and integrates with Micrometer/Actuator when corresponding dependencies are configured. Avoid creating a new breaker/bulkhead instance per request, as metrics become fragmented and limits are no longer shared.

Resilience4j instances inside an application typically manage state in-process. When running multiple replicas, each replica maintains its own breaker and bulkhead. Dashboards should distinguish metrics by instance and dependency; if cluster-wide decisions are needed, use an appropriate distributed-layer mechanism.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming a bulkhead switches threads | Blocking calls can still block the event loop. | Use non-blocking clients or an appropriate scheduler for blocking work; bulkheads only cap permits. |
| Creating a new bulkhead/breaker per request | Each request gets its own limit, failing to protect the shared dependency. | Use a singleton instance per dependency within the process. |
| Using `flatMap` concurrency as an app-wide limit | Each pipeline has its own cap, so total requests can still grow large. | Use a shared bulkhead when a per-dependency cap is required. |
| Assuming a circuit breaker limits concurrency | CLOSED still allows many concurrent requests. | Combine a bulkhead with a circuit breaker. |
| Omitting timeouts on potentially hanging dependencies | Calls never finish and fail to generate slow/failure samples in time. | Place timeouts inside the breaker's observation scope and configure transport timeouts. |
| Letting `BulkheadFullException` count as a dependency failure | The breaker can open because the local app ran out of permits. | Choose operator ordering carefully or ignore local exceptions. |
| Placing fallbacks before the circuit breaker | The breaker may only see successful fallback outcomes. | Place fallbacks outside the breaker scope to record primary-source failures. |
| Retrying `CallNotPermittedException` | Generates extra load while the breaker is open. | Do not retry rejections from circuit breakers or bulkheads. |
| Wrapping infinite streams like short requests | Permits stay held long-term and the breaker lacks terminal samples. | Design protection per connection, message, or short operation. |
| Assuming one instance protects the entire cluster | Each replica maintains independent state and limits. | Use a gateway/service mesh or distributed mechanism for cluster-wide quotas. |

## 16. Dependency Resilience Design Checklist

Before shipping bulkheads and circuit breakers to production, verify:

- Does each dependency have a concurrency cap aligned with its capacity and connection pool?
- Is the bulkhead shared across requests within the process?
- When permits run out, should calls fail fast or wait; is any wait within the overall deadline?
- Does the circuit breaker have reasonable sliding window and minimum sample settings?
- Which exceptions are recorded as failures, and which should be ignored?
- Is the timeout inside the circuit breaker's observation scope?
- Does the slow-call threshold reflect the dependency's SLO?
- Does operator ordering prevent bulkhead errors from being miscounted as dependency failures?
- Does the fallback have its own bounds and respect tenant, security, and freshness rules?
- Do retries have appropriate bounds, backoff, and idempotency?
- Does cancellation release permits and upstream resources?
- Do metrics distinguish breaker state, bulkhead rejections, timeouts, and fallbacks?
- Are per-process limits aligned with replica count and cluster-wide capacity?

A bulkhead bounds how much concurrent resource capacity a dependency can consume; a circuit breaker stops the system from continuing to call a dependency when statistics show it is failing or too slow. When combined with timeouts, controlled fallbacks, and lifecycle-aware cancellation, a `Mono`/`Flux` pipeline can isolate incidents while preserving backpressure, observability, and application resource bounds.
