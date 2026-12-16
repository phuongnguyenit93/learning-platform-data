# Testing Resilience4j Fault-Tolerance Configuration When Used by an Application

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), mechanisms such as circuit breakers, retries, rate limiters, bulkheads, and time limiters help Java applications contain the impact when dependencies are slow, failing, or overloaded. However, simply adding annotations or YAML declarations does not prove the application is actually using the intended configuration. Instance names may not match, deployment profiles may override values, annotations may not trigger due to internal self-invocation, or fallbacks may mask errors and return incorrect success responses.

This lesson explains how to test Resilience4j configuration in a Java application—from identifying dependencies and fault-tolerance policies to verifying runtime configuration, behavior under faults, metrics, and recovery. The emphasis is on verifying that the application enforces the right policy per dependency and journey, rather than merely checking that the configuration file is syntactically valid.

After this lesson, you will be able to:

- Explain the roles and limits of commonly used Resilience4j modules.
- Map dependencies and business journeys to appropriate configuration instances.
- Inspect YAML config, active profiles, instance names, and effective startup configuration.
- Design test scenarios for circuit breakers, retries, rate limiters, bulkheads, and time limiters.
- Verify fallbacks, decorator ordering, exception classification, and recovery behavior.
- Write unit and integration tests proving configuration is applied through Spring proxies or decorators.
- Evaluate metrics, logs, traces, and SLIs/SLOs under dependency failure conditions.

## 1. Resilience4j in Reliability Testing

Resilience4j is a Java library providing mechanisms to limit and control failure impact when an application calls external services or executes overload-prone work. Common mechanisms include:

| Mechanism | Purpose | Testing Question |
|---|---|---|
| CircuitBreaker | Temporarily stop calling a dependency when error or slow-call rate exceeds threshold | When does the breaker open, reject calls, and allow probes? |
| Retry | Retry operations deemed recoverable | Does it retry the right number of times, for the right errors, with the right wait? |
| RateLimiter | Cap permission acquisition rate for operations | Is traffic exceeding quota delayed or rejected per policy? |
| Bulkhead | Limit concurrent operations or isolate workers | Can a slow dependency exhaust resources needed by other groups? |
| TimeLimiter | Bound wait duration for asynchronous results | Is timeout reflected properly and how is background work handled? |

Resilience4j provides independent, composable components. Not every application needs all of them. Policies should reflect dependency characteristics, idempotency, journey criticality, and load limits.

For instance, a catalog read call may suit bounded retries and a circuit breaker. A payment operation requires idempotency and reconciliation before retrying. A reporting task may need a dedicated bulkhead so it does not consume threads from interactive requests. Sharing one generic configuration across all dependencies easily yields unsuitable policies.

## 2. Identifying Dependencies and Policies Before Configuring

Before testing Resilience4j, inventory outbound calls and classify them by risk.

For each dependency, document:

- Expected instance name in Resilience4j.
- Business journeys and operations calling the dependency.
- Typical response time and timeout limit.
- Possible error types: transient errors, data errors, auth errors, timeouts, or quota limits.
- Whether the operation is idempotent; whether idempotency keys or transaction references exist.
- Which fallbacks are permitted when the dependency fails.
- Traffic levels, concurrency, and provider limits.
- End-to-end SLIs/SLOs and expected degraded behavior.

Example:

| Dependency | Operation | Policies to Consider | Risks to Test |
|---|---|---|---|
| Inventory API | Read stock | Timeout, bounded retry, circuit breaker | Prolonged timeouts cause request pileups |
| Payment API | Create payment | Timeout, idempotency, reconciliation; very cautious retry | Timeout after the provider already processed it |
| Recommendation API | Fetch suggestions | Bulkhead, circuit breaker, fallback | Slow recommendations consume ordering-flow threads |
| Partner API | Quota-limited lookup | Rate limiter, timeout | Exceeding quota or concurrent client retries |
| Reporting worker | Background reports | Thread-pool bulkhead, bounded queue | Batches exhaust all workers or memory |

Configuration instances should be named meaningfully per dependency. Avoid putting one `default` instance across all calls when they differ in timeouts, criticality, and retryability.

## 3. Verifying Configuration Loaded into the Application

A common bug is a YAML file that looks right while the running application uses different values. Causes include mismatched instance names, wrong prefixes, profile overrides, missing dependencies, or inactive annotations.

### 3.1 Checking versions and dependencies

With Spring Boot, pick the integration artifact matching your Spring Boot major version—such as the starter for Spring Boot 2 or Spring Boot 3 alongside the corresponding Resilience4j version. Manage versions consistently via a BOM or project dependency management, avoiding mixed versions across Resilience4j modules.

Minimum checks:

- The Spring Boot integration module is present on the runtime classpath.
- Required feature modules are in the dependency graph.
- Annotation support and AOP are enabled when using annotations.
- Micrometer or the target metrics system is integrated if metrics export is needed.
- Java, Spring Boot, and Resilience4j versions are compatible.
- No outdated dependencies are pulled in unexpectedly.

Checking the build file alone is not enough. Inspect the resolved dependency graph for the actual build configuration and start the application context under a profile close to the deployment environment.

### 3.2 Checking instance names

The name in an annotation must match the configured instance name. For example, `@CircuitBreaker(name = "inventory")` must point to the `inventory` instance in config. If the annotation uses `inventoryClient` while YAML defines only `inventory`, the application may fall back to default settings or create a separate instance depending on integration behavior.

Standardize naming by dependency and check:

- Instance name in annotations or decorators.
- Instance name in YAML.
- Exported metric names.
- Names shown in logs and dashboards.
- Names used in tests to query registries.

Names must stay consistent from source code to operational observability. If an instance is renamed, update tests and dashboards accordingly.

### 3.3 Spring Boot configuration example

The YAML below illustrates declaring separate policies. Values are illustrative only and must be tuned to actual latency, quotas, load, and business commitments.

~~~yaml
resilience4j:
  circuitbreaker:
    instances:
      inventory:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 20
        minimumNumberOfCalls: 10
        failureRateThreshold: 50
        slowCallDurationThreshold: 2s
        slowCallRateThreshold: 60
        waitDurationInOpenState: 10s
        permittedNumberOfCallsInHalfOpenState: 3
        automaticTransitionFromOpenToHalfOpenEnabled: false
        registerHealthIndicator: true

  retry:
    instances:
      inventory:
        maxAttempts: 3
        waitDuration: 200ms
        enableExponentialBackoff: true
        exponentialBackoffMultiplier: 2
        retryExceptions:
          - java.io.IOException
          - java.util.concurrent.TimeoutException
        ignoreExceptions:
          - com.example.InvalidInventoryRequestException

  ratelimiter:
    instances:
      partnerApi:
        limitForPeriod: 50
        limitRefreshPeriod: 1s
        timeoutDuration: 0

  bulkhead:
    instances:
      recommendations:
        maxConcurrentCalls: 6
        maxWaitDuration: 0

  thread-pool-bulkhead:
    instances:
      reporting:
        coreThreadPoolSize: 2
        maxThreadPoolSize: 4
        queueCapacity: 12
        keepAliveDuration: 20ms

  timelimiter:
    instances:
      inventory:
        timeoutDuration: 2s
        cancelRunningFuture: true
~~~

When using this configuration, verify:

- The circuit breaker collects enough samples before computing failure rates.
- Window size and failure/slow thresholds match real traffic volume.
- Retries apply only to selected transient errors and do not repeat unrecoverable business errors.
- Rate limiter caps match the exact units and quotas enforced by the provider.
- Bulkheads reject or wait according to configured limits.
- Thread-pool bulkheads have bounded queues and total threads stay within budget.
- Time limiters apply to appropriate asynchronous operations.
- Effective values after loading match intended values.

Property names can vary by module or integration version. When upgrading Resilience4j, check version-specific documentation and verify configuration inside the application context rather than assuming identical schemas across versions.

### 3.4 Checking profiles and configuration overrides

Applications may run with `local`, `test`, `staging`, or `production` profiles. Profiles can override timeouts, retry counts, quotas, or worker counts. A test reading only default YAML will not prove the deployed profile enforces the right policy.

Check:

- Which profile is active when tests boot.
- Whether environment variables or command-line properties override YAML.
- Whether a config server or secret/config store injects different values.
- Whether tests use the same prefixes and binding mechanics as deployment.
- Whether config changes take effect at startup or support refresh.
- Whether production configs have safe limits without accidentally inheriting test values.

Never put secrets into Resilience4j configuration or logs. Values like timeouts and quotas are generally not secrets, yet still require environment-scoped management.

## 4. Testing CircuitBreaker

A circuit breaker stops the application from continuing to call a dependency when failure signals cross a threshold. It typically has three primary states:

- **CLOSED:** calls are permitted through; the breaker records outcomes.
- **OPEN:** calls fail fast without invoking the dependency.
- **HALF_OPEN:** only a limited number of probe calls are allowed to check whether the dependency has recovered.

Additional states such as `DISABLED`, `FORCED_OPEN`, or `METRICS_ONLY` may exist depending on configuration and version.

### 4.1 Window and threshold configuration

Circuit breakers typically use count-based or time-based windows. Parameters to verify:

| Parameter | Meaning | What to Verify |
|---|---|---|
| `slidingWindowType` | `COUNT_BASED` or `TIME_BASED` | Calculation fits traffic patterns |
| `slidingWindowSize` | Window size | Sufficient representative samples |
| `minimumNumberOfCalls` | Minimum samples before evaluation | Does not open prematurely on tiny samples |
| `failureRateThreshold` | Failure percentage to open breaker | Matches tolerable failure level |
| `slowCallDurationThreshold` | Threshold classifying a call as slow | Aligns with timeouts and SLOs |
| `slowCallRateThreshold` | Slow-call percentage to open breaker | Protects when dependency slows without failing |
| `waitDurationInOpenState` | Duration spent in `OPEN` | Does not probe too early |
| `permittedNumberOfCallsInHalfOpenState` | Probe call count | Avoids overloading a newly recovered dependency |

Tests must prove the breaker evaluates only after reaching `minimumNumberOfCalls`. Then induce enough failures or slow calls to breach the threshold, verify `OPEN` state, and confirm subsequent calls are rejected without touching the dependency.

### 4.2 Verifying exception and outcome classification

Not every exception indicates the dependency is down. For example, input validation errors or authorization failures should usually not open the breaker. Conversely, timeouts, connection errors, or server errors may count as failures per policy.

Check:

- Which exceptions are recorded as failures.
- Which exceptions are ignored.
- How unlisted exceptions are handled per config.
- Whether a business-result predicate classifies outcomes.
- Whether caller or validation errors are miscounted as dependency failures.

If using `recordExceptions` or `ignoreExceptions`, write tests for both sides of the boundary. Do not test only a single recorded exception. Misclassification can open breakers on client errors or keep them closed when the dependency truly disconnects.

### 4.3 Testing HALF_OPEN and recovery

After `OPEN` duration expires, the breaker can transition to `HALF_OPEN` or transition automatically depending on config. Probe call count is capped to prevent hammering a recovering dependency.

Test scenario:

1. Start breaker in `CLOSED` and verify normal calls succeed.
2. Make the dependency fail enough calls to breach thresholds.
3. Verify the breaker transitions to `OPEN`.
4. Send more requests and verify the dependency receives none of the blocked calls.
5. Wait or advance test time appropriately.
6. Verify `HALF_OPEN` allows only the configured number of probe calls.
7. Have the dependency return success and verify the breaker transitions back to `CLOSED` per conditions.
8. Repeat with failing probes to confirm the breaker returns to `OPEN`.

Do not conclude recovery solely because the breaker state turned `CLOSED`. Verify journey success rates and confirm the dependency actually serves requests.

### 4.4 Unit test example for OPEN state

The following example illustrates testing thresholds with a directly constructed config. Real tests should use the library and test framework versions pinned by the project.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

import org.junit.jupiter.api.Test;

import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;

class InventoryCircuitBreakerTest {

    @Test
    void opensAfterConfiguredFailureThreshold() {
        CircuitBreakerConfig config = CircuitBreakerConfig.custom()
            .slidingWindowSize(4)
            .minimumNumberOfCalls(4)
            .failureRateThreshold(50)
            .waitDurationInOpenState(Duration.ofSeconds(10))
            .build();

        CircuitBreaker breaker =
            CircuitBreaker.of("inventory-test", config);

        for (int i = 0; i < 4; i++) {
            assertThrows(IllegalStateException.class,
                () -> breaker.executeSupplier(() -> {
                    throw new IllegalStateException("simulated dependency failure");
                }));
        }

        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

        assertThrows(CallNotPermittedException.class,
            () -> breaker.executeSupplier(() -> "should not reach dependency"));
    }
}
~~~

This test verifies thresholds and states on a directly constructed instance. It does not prove application YAML or annotations are bound properly. Separate integration tests are needed to verify actual wiring.

## 5. Testing Retry and Load Amplification Risk

Retries help ride out transient faults, yet can amplify traffic when a dependency is overloaded. One logical request can generate multiple physical calls.

Parameters to check:

- `maxAttempts`: total attempts, including the initial call.
- `waitDuration`: wait interval between attempts.
- Exponential backoff and multiplier if used.
- Randomized wait or jitter if supported by configuration.
- Retried exceptions and ignored exceptions.
- Result predicate if the application evaluates business results.
- Total duration of the full retry chain relative to journey timeout.

For example, `maxAttempts` of `3` typically means at most three calls total—not one initial call plus three retries. Tests must verify actual call counts to avoid misunderstandings.

### 5.1 Checking error classification

Use a mock dependency returning in sequence:

- Transient connection errors or timeouts;
- Recoverable server errors;
- Validation or authorization errors;
- Non-retryable business errors;
- Success after a few failures.

Confirm retries occur only for selected error types. A validation error should not be resent repeatedly when the request payload does not change.

### 5.2 Checking idempotency

Retrying write operations can create duplicate side effects. For payments, order creation, or money transfers, verify that idempotency keys or deduplication mechanisms are propagated across retries. If the dependency lacks idempotency support, perform reconciliation before retrying when outcomes are unknown.

Scenarios should simulate the dependency executing the operation while the response is lost. After retry or reconciliation, verify only one business effect occurred.

### 5.3 Checking retry amplification

Measure physical calls per logical request. If 100 logical requests create 300 physical requests because each tries three times, dependency load triples during failure windows.

Track:

- Retry count per dependency;
- Logical versus physical request counts;
- Total latency and per-attempt latency;
- Error rates before and after retries;
- Queues and connection pools;
- Total duration staying within the journey deadline.

Retries must have a budget and an overall deadline. Never let retries exceed user deadlines or hold resources unnecessarily.

## 6. Testing RateLimiter

`RateLimiter` caps permissions granted for operations within a time window. It helps when a dependency enforces per-second/minute quotas or when traffic must be shaped to protect capacity.

Common parameters to verify:

- `limitForPeriod`: permissions per period.
- `limitRefreshPeriod`: refresh period duration.
- `timeoutDuration`: maximum wait time for a permission.

When `timeoutDuration` is zero, requests failing to acquire a permission are usually rejected immediately. If waiting is allowed, verify wait duration fits within business deadlines.

Test scenario:

1. Configure a small quota in tests.
2. Send requests within quota and verify permissions are granted.
3. Send requests exceeding quota in the same period.
4. Verify excess requests are rejected or wait per policy.
5. Wait for the refresh period and verify permissions are replenished.
6. Test concurrent threads to detect over-granting beyond limits.
7. Check per-instance quotas versus aggregate quota if the app runs multiple replicas.

Note that an in-memory `RateLimiter` per instance enforces limits locally. With multiple replicas, total traffic can exceed a single instance's quota. If a provider enforces account-wide quotas, use distributed quota coordination or limits at a shared gateway/service.

Do not treat `RateLimiter` as an unbounded queue. Long waits can expire requests and hold threads. Choose appropriate timeouts or fail fast with retry-later guidance.

## 7. Testing Bulkhead

`Bulkhead` caps concurrent calls or isolates workers so one slow dependency cannot consume all resources.

Resilience4j offers two common types:

- **Semaphore bulkhead:** bounds concurrent operations via permits. Fits callers managing their own threads.
- **Thread-pool bulkhead:** executes work in a dedicated pool with bounded threads and queue. Fits async tasks needing a separate executor.

### 7.1 Semaphore bulkhead

Key parameters are `maxConcurrentCalls` and `maxWaitDuration`.

Scenario:

1. Set a small concurrency limit.
2. Use a latch to hold initial calls incomplete.
3. Send extra calls beyond the limit.
4. Verify excess calls are rejected or wait per configuration.
5. Release the latch and verify permits are returned.
6. Repeat when calls throw exceptions or are cancelled to ensure no permit leaks.

A common bug is failing to release permits along exception or cancellation paths. The bulkhead can then reject all traffic even after the dependency recovers.

### 7.2 Thread-pool bulkhead

Verify:

- Core and max thread counts;
- Queue capacity;
- Rejection policy when the queue is full;
- Thread retention time;
- Active and queued task counts;
- Behavior when tasks throw exceptions or are cancelled;
- Total threads across all instances.

Unbounded queues convert overload into growing latency and memory consumption. Queue capacity must be finite and oldest task age should be observed.

### 7.3 Testing isolation

Inject slow load on one dependency and verify other task groups retain capacity. Do not inspect only thread counts on the impacted bulkhead; measure SLIs of a control journey. An application-level bulkhead will not protect a shared database or CPU if both groups still contend on the same underlying infrastructure resource.

## 8. Testing TimeLimiter and Timeouts

`TimeLimiter` bounds wait time for an asynchronous operation's result, typically via `Future` or `CompletionStage` depending on integration.

Distinguish three time bounds:

- Network or client call timeout;
- `TimeLimiter` timeout;
- Overall user journey deadline.

Values must align. If retries trigger multiple calls, total duration can exceed the overall deadline even if each single attempt obeys its timeout.

`cancelRunningFuture` controls whether future cancellation is requested on timeout. Cancelling a future does not guarantee that underlying I/O or remote server processing stops immediately. The underlying task must support cancellation or enforce its own timeout; otherwise, work continues consuming resources after the caller times out.

Test scenario:

1. Run an async task completing before timeout and verify success.
2. Run a task finishing after timeout and verify the caller receives a timeout per policy.
3. Verify cancellation is requested on the future if configured.
4. Verify background work actually stops or stays resource-bounded.
5. Verify business state is not reported as definitely failed if the dependency effect may have occurred.
6. Measure latency and lingering tasks still running after timeout.

## 9. Testing Decorator Composition

In an application, multiple mechanisms can wrap the same call. Application order alters behavior.

For example, `Retry(CircuitBreaker(call))` sends each retry through the circuit breaker, so the breaker records every attempt. `CircuitBreaker(Retry(call))` treats the entire retry chain as a single outer call. This affects sample counts, error rates, and when the breaker opens.

Similarly, if bulkhead wraps outside retry, a logical request can hold a permit across all attempts and wait intervals. If retry wraps outside bulkhead, each attempt acquires a fresh permit. No single order fits every application; choose based on protection goals and verify with tests.

With Spring annotations, aspects follow configurable execution orders. With functional decorators, nesting order appears directly in code. For critical flows, document the intended order in design and write integration tests proving actual runtime behavior.

A test matrix may include:

| Combination | What to Verify |
|---|---|
| Retry + CircuitBreaker | Does breaker count each attempt or whole operation; do retries stop when breaker is `OPEN`? |
| Retry + TimeLimiter | Does total retry time stay under deadline; are timeouts retried? |
| Bulkhead + Retry | Are permits held or reacquired per attempt; zero permit leaks? |
| RateLimiter + Retry | Do retries consume new quota; do they burst after quota refresh? |
| CircuitBreaker + Fallback | Is fallback called when `OPEN` without hiding business state? |
| TimeLimiter + Bulkhead | Do timed-out tasks actually release bulkhead capacity? |

Do not check return values alone. Count dependency calls, permits, retries, breaker states, and completion durations to confirm decorators operate as designed.

## 10. Testing Fallbacks and Degradation Signals

Fallbacks keep an application responsive when dependencies fail, yet fallbacks must never corrupt business outcomes.

For example, a recommendation service can return an empty list or default content when unavailable. That is a valid fallback if the UI clearly indicates recommendations are temporarily unavailable. For payments, a fallback returning "paid" without confirmation is invalid.

When using `fallbackMethod` in Spring:

- Fallback methods must have compatible return types.
- Business parameters must match the original method; an extra exception parameter may be accepted per fallback contract.
- Verify fallbacks run for intended failures and are not invoked for excluded exceptions.
- Never let a fallback swallow all exceptions and return default success data.
- Record degraded status and classifiable causes.
- Never expose stack traces or sensitive info in user responses.

Illustrative example:

~~~java
@CircuitBreaker(name = "recommendations", fallbackMethod = "fallback")
public RecommendationResult getRecommendations(String customerId) {
    return recommendationClient.fetch(customerId);
}

public RecommendationResult fallback(
        String customerId,
        Throwable cause) {
    return RecommendationResult.unavailable(
        "Recommendations are temporarily unavailable"
    );
}
~~~

Fallback results must explicitly represent `unavailable` or `degraded` state in the data model. Never return an empty object indistinguishable from valid results if clients cannot tell real data from fallback data.

## 11. Testing Annotations and Spring Proxies

When using Resilience4j annotations in Spring, behavior is typically applied via AOP proxies. Therefore, testing invocation through the Spring bean proxy is essential.

A common pitfall is self-invocation: one method in the same class directly calls another annotated method. That internal call bypasses the proxy, so annotations do not execute as expected.

Example:

~~~java
@Service
public class InventoryService {

    public InventoryResult load(String sku) {
        return loadRemote(sku); // internal call
    }

    @CircuitBreaker(name = "inventory", fallbackMethod = "fallback")
    public InventoryResult loadRemote(String sku) {
        return inventoryClient.fetch(sku);
    }

    public InventoryResult fallback(String sku, Throwable cause) {
        return InventoryResult.unavailable();
    }
}
~~~

If `loadRemote` is invoked directly from `load` inside the same bean, tests must verify whether the proxy actually takes effect. A cleaner design is moving the protected call into a separate bean and calling through that bean.

Integration tests should:

1. Boot the application context with test configuration.
2. Inject the service from the Spring container.
3. Invoke methods through the injected bean rather than instantiating with `new`.
4. Use a fake dependency to inject errors or latency.
5. Verify call counts, breaker state, fallbacks, and business results.
6. Verify metrics or events if required.

Unit tests constructing Java objects directly are useful for isolated logic, but do not prove Spring AOP, property binding, or profiles work properly.

## 12. Checking Metrics and Observability

Resilience4j integrates with Micrometer to export metrics. Exact metric names and tags depend on module, version, and integration config; verify against your application's actual registry.

Signal groups to monitor:

| Mechanism | Signals to Track |
|---|---|
| CircuitBreaker | Call counts by outcome, breaker state, rejected calls, slow calls |
| Retry | Attempt counts, success after retry, failed retries |
| RateLimiter | Available permissions, granted permissions, rejected or waiting calls |
| Bulkhead | Concurrent calls, available permits, queue depth, rejections |
| TimeLimiter | Timed-out tasks, completion durations, cancellations |
| Business journey | Completion rate, p95/p99, `UNKNOWN` outcomes, fallbacks, transactions needing reconciliation |

Do not rely on Resilience4j metrics alone. An open breaker may be correct behavior, yet if an essential journey lacks a fallback or unknown states are not reconciled, the system can still violate business requirements.

Logs and traces should carry instance name, operation ID or trace ID, dependency, outcome, and timestamp. Avoid putting high-cardinality IDs into metric labels, as doing so creates excessive time series.

## 13. Workflow for Testing Resilience4j Configuration in an Application

Apply this workflow for each dependency:

1. **Define policy:** document timeouts, retries, breakers, quotas, concurrency, fallbacks, and business completion criteria.
2. **Check dependency graph:** confirm Resilience4j, Spring integration, and AOP modules match compatible versions.
3. **Check config:** verify prefixes, instance names, profiles, and overrides.
4. **Verify runtime config:** inspect registries or beans to confirm which instances exist and which values are active.
5. **Test each mechanism:** inject controlled faults, count calls, measure durations, and check states.
6. **Test composition:** verify decorator order, deadlines, retry budgets, and resources.
7. **Test fallbacks:** verify return payloads accurately reflect degraded, partial, or unknown states.
8. **Test recovery:** restore dependency health, verify half-open/closed transitions, queue drain, and SLI recovery.
9. **Check observability:** confirm metrics, logs, traces, and dashboards reflect actual behavior.
10. **Save evidence:** runtime config, test reports, call counts, fault timeline, metrics, and business outcomes.

### 13.1 Minimum test matrix

| Group | Normal Case | Failure Case | Recovery Case |
|---|---|---|---|
| CircuitBreaker | Healthy dependency, `CLOSED` | Errors/slow calls exceed threshold, `OPEN` | `HALF_OPEN` probes succeed or fail |
| Retry | Succeeds on first attempt | Transient error, non-retryable error, exhausted attempts | Succeeds after retry |
| RateLimiter | Within quota | Exceeds quota | Permissions replenished after period |
| Bulkhead | Concurrency within bounds | Pool/queue full | Permits/workers released |
| TimeLimiter | Completes before timeout | Exceeds deadline | Tasks and resources cleaned up properly |
| Fallback | No fallback needed | Dependency fails or breaker `OPEN` | Returns to primary source results |
| Composition | Normal load | Controlled fault and overload | SLIs and resources recover |

## 14. End-to-End Example: Testing the Inventory API

Suppose a Java application calls the Inventory API to check stock before confirming an order. Intended policy:

- Call timeout shorter than the journey deadline.
- Bounded retries for transient connection errors.
- Circuit breaker opens when failure or slow-call rates exceed thresholds.
- Bulkhead limits concurrent calls to the Inventory API.
- When inventory is unavailable, the application does not assume sufficient stock; orders are held in a pending-verification state if business rules permit.

**Test design:**

1. Boot the app with the test profile and verify the `inventory` instance is registered.
2. Inspect window sizes, thresholds, timeouts, retry attempts, and concurrency from runtime config.
3. Use a mock server returning success to verify the happy path.
4. Have the server return one connection error followed by success; verify retry count and outcome.
5. Have the server keep timing out; verify total duration, breaker state, and rejected requests.
6. Hold in-flight calls to saturate the bulkhead; verify excess calls are rejected per policy.
7. Verify the fallback does not return a fabricated valid stock count.
8. Restore the server; check `HALF_OPEN` probes, `CLOSED` breaker, and successful stock-check journeys.
9. Reconcile pending orders, ensuring none were confirmed with unverified stock.

**Evidence to retain:**

- Active profile and runtime config;
- Instance names and registry state;
- Call counts reaching the mock server;
- Per-request and total durations;
- Breaker state transitions;
- Retry, bulkhead rejection, and timeout metrics;
- API responses and order states;
- Dependency recovery timestamp and SLI recovery timestamp.

## 15. Common Pitfalls

- **Checking only that YAML parses:** does not prove runtime instances use intended values. Inspect registries and actual runtime behavior.
- **Annotation name mismatches config name:** may silently fall back to defaults or create another instance. Standardize and verify names.
- **Testing only directly instantiated objects:** skips Spring property binding and AOP proxies. Add integration tests via injected beans.
- **Overlooking self-invocation:** annotations may not trigger on internal method calls. Verify call paths traverse proxies.
- **Retrying every exception:** validation or business errors repeat pointlessly. Classify exceptions and test ignored cases too.
- **Retrying non-idempotent operations:** can create duplicate payments or transactions. Use idempotency and reconciliation.
- **Ignoring decorator order:** breakers may count unexpected sample counts or retries may hold permits too long. Test composition order.
- **Oversized queues or concurrency:** local protection can exhaust cluster-wide resources. Calculate aggregate limits across all replicas.
- **Assuming timeout cancels the task:** cancelling a `Future` does not guarantee I/O or remote operations stopped. Verify real cancellation and client timeouts.
- **Fallbacks returning fake success data:** hides failures and distorts SLIs. Represent `degraded`, `unavailable`, or `unknown` explicitly.
- **Testing only OPEN state:** skips `HALF_OPEN` and recovery. Test the full lifecycle.
- **Ignoring deployment profiles:** staging or production values may differ from test. Run checks with matching profiles and config sources.
- **Looking only at library metrics:** misses business outcomes. Combine Resilience4j metrics with journey SLIs and reconciled data.

## 16. Completion Checklist

Before concluding Resilience4j configuration works properly, verify:

- [ ] Dependencies and journeys are mapped to clearly named instances.
- [ ] Java, Spring Boot, and Resilience4j versions are compatible.
- [ ] Dependency graph includes required integration and AOP modules.
- [ ] YAML config, profiles, and overrides are inspected.
- [ ] Runtime values are verified via actual registries or beans.
- [ ] Circuit breaker is tested across `CLOSED`, `OPEN`, and `HALF_OPEN`.
- [ ] Exception classification and failure/slow-call thresholds have tests.
- [ ] Retries are bounded with proper error classification and idempotency.
- [ ] Rate limiter is verified against quotas and replica counts.
- [ ] Bulkhead is tested under full pool/queue and after resource release.
- [ ] TimeLimiter is tested for both timeouts and actual cancellation.
- [ ] Decorator order and fallbacks are verified in the application.
- [ ] Annotations execute through Spring proxies; self-invocation is addressed.
- [ ] Metrics, logs, traces, and SLIs reflect actual behavior and business outcomes.
- [ ] Dependency recovers, breakers close, and queued work drains properly.
- [ ] Report includes runtime config, timeline, test results, and remaining limits.

## Conclusion

Testing Resilience4j configuration must prove both runtime configuration and actual application behavior. Each mechanism serves a distinct purpose: circuit breakers stop calling failing dependencies, retries handle transient failures, rate limiters cap request rates, bulkheads isolate resources, and time limiters bound waits. By verifying instance names, profiles, exception classification, decorator order, Spring proxies, fallbacks, and recovery, teams confirm the application degrades gracefully and preserves SLIs/SLOs for essential journeys.
