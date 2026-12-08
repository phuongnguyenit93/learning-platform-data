# Failure Recovery and Observability Within Code Boundaries

## 1. Lesson Objectives

In the **Reliability** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, the central question is: when an operation fails, what can source code do to reduce impact, keep data consistent, and help humans locate the cause? This supports the goal of **understanding the attributes that determine whether source code is reliable, understandable, and easy to change**.

After this lesson, you will be able to:

- Distinguish **failure detection**, **recovery**, and **failure observability** at a code component's boundary.
- Choose appropriate responses for business errors, transient errors, and errors that cannot self-heal.
- Explain conditions for using retries, timeouts, fallbacks, idempotency, and state-consistency mechanisms.
- Design Java error-handling paths with clear behavior, easy testability, and sufficient diagnostic signals.
- Recognize limits: a function can recover from certain scenarios, yet cannot single-handedly guarantee reliability for the entire system.

## 2. What Do Failure, Recovery, and Observability Mean?

In practice, a **failure** occurs when an operation does not produce an outcome or fails to meet its expected contract. Causes can stem from input data, programming bugs, resource exhaustion, network links, or dependent services.

**Recovery** means bringing processing back to an acceptable state per requirements, or stopping cleanly when continuing is unsafe. Recovery does not necessarily mean "making everything succeed": rejecting an invalid transaction, rolling back partial changes, and returning a clear error can be the right handling.

**Failure observability** means generating and preserving signals that let engineering and operations know *what happened, where, and with what impact*; including logs, metrics, traces, outcome statuses, and error causes propagated across layers.

These three steps are related yet serve distinct purposes:

| Capability | Question | Expected outcome |
| --- | --- | --- |
| Detection | Which operation failed to meet its contract? | Recognize the error category at the right boundary. |
| Recovery | Is there a safe way to continue, or should we stop? | Return valid data, conditional fallback, undo, or fail explicitly. |
| Observability | Can others notice and investigate it? | Statuses, causes, and measurable signals without hiding failures. |

For example, a product-description display service cannot reach its data source. If requirements permit a fresh temporary cache, code can return the cached copy and mark **degraded mode**. If the cache is too stale, return an error. Both cases must be recorded so maintainers do not mistakenly think the primary source is healthy.

## 3. Boundaries of Code Responsibility

Code quality lowers failure probability and limits the blast radius of certain errors, yet a single function cannot fix a datacenter power outage, a regional DNS incident, or ambiguous business policies.

| Situation | What code can and should do | What requires coordination outside the function |
| --- | --- | --- |
| Input violates contract | Validate input, return meaningful error; avoid pointless retries. | Clarify specs, validate data at the source. |
| Dependency temporarily failing | Timeouts, bounded retries when safe, rule-based fallback. | Monitor dependency health, adjust capacity, or handle incidents. |
| Write fails mid-way | Transactions, rollback, or proper consistency design; never fake success. | Database design, backups, and data recovery procedures. |
| Traffic spikes suddenly | Limit workload, fail fast under control, avoid unbounded queues. | Load balancing, resource scaling, capacity policies. |
| Unanticipated logic bug | Preserve error context, protect invariants, let error reach a handling boundary. | Investigate, patch code, regression test, deploy fix. |

**Scope of responsibility** should be expressed in the component contract: which errors the component may handle itself, how much degradation is acceptable, which errors must escalate, and who owns data state.

An error-handling path can be illustrated as follows:

```mermaid
flowchart TD
    A[Operation starts] --> B{Contract met?}
    B -->|Yes| C[Return success result]
    B -->|No| D[Classify failure]
    D --> E{Safe recovery possible?}
    E -->|Yes| F[Bounded retry or fallback]
    F --> G{Valid result?}
    G -->|Yes| H[Return result and record recovery mode]
    G -->|No| I[Return contextual error]
    E -->|No| I
    D --> J[Emit observability signals]
    H --> J
    I --> J
```

This diagram depicts decision flow. In practice, signals are typically emitted right at failure detection, during retries, on fallback, and when the operation concludes.

## 4. Classify Errors Before Choosing an Action

Not every exception should be caught and retried.

| Situation type | Example | Typically appropriate handling |
| --- | --- | --- |
| **Rule or input violation** | Blank product code, negative quantity | Reject clearly; fix input or request. |
| **Valid business outcome** | Product not found | Return absent result or defined business error; do not treat every case as infrastructure failure. |
| **Transient error** | Network timeout, HTTP 503 from dependency | May retry if operation is safe, within time and attempt limits. |
| **Persistent or unrecoverable error** | Invalid credentials, incompatible schema | Stop and propagate error; never loop indefinitely. |
| **Undetermined outcome** | Sent payment command, lost connection before response | Need reconciliation or idempotency; never deduce transaction failed. |
| **Programming bug** | Wrong assumption, unexpected `NullPointerException` | Preserve context, report error, fix root cause; avoid swallowing exceptions. |

Most importantly, **distinguish recoverable errors from errors that should not be retried**. For example, retrying a side-effect-free read carries far lower risk than retrying a money transfer. For commands with side effects, timeouts can occur *after* the remote system accepted the command; uncontrolled resending can create duplicate actions.

## 5. Common Recovery Mechanisms

### 5.1. Timeouts and time limits

If an external call can wait indefinitely, threads, connections, or system resources may be held past acceptable bounds. **Timeouts** cap waiting time; multi-step flows need an **overall time budget (deadline)** so retries never exceed the request's limit.

Timeouts stop the caller from waiting, yet **do not prove the receiver never executed the operation**. Especially for writes, verify outcomes via idempotency keys, status queries, or reconciliation.

### 5.2. Controlled retries

Retries help with transient errors when operations can repeat safely. Cap attempt counts, total duration, and eligible error types. When many requests fail together, factor in **backoff** and **jitter** to avoid piling load onto a struggling dependency. Never retry authentication failures or invalid input data.

### 5.3. Fallbacks and deliberate degradation

Fallbacks supply an alternative when the primary source fails: cached data, a minimal answer, or a temporarily disabled feature. Use only when **business rules allow**. Product descriptions a few minutes old may be fine on a catalog screen; stale checkout prices can cause billing errors.

Fallback outputs should carry metadata letting callers see the result is degraded. Silently serving stale data as fresh makes the system "look fine" while serving wrong facts.

### 5.4. Keeping state consistent

Before attempting recovery, code must know how far state mutations went. For changes within one database, transactions support commit or rollback along proper boundaries. Across independent systems, a local transaction **cannot automatically cover everything**; explicit outbox, idempotency, reconciliation, or compensation designs may be needed.

Never promise "exactly once execution" merely because retries or queues exist. When reprocessing messages, code needs rules to recognize and handle duplicate executions.

### 5.5. Releasing resources and stopping safely

Whether an operation succeeds or fails, close resources properly, such as with `try-with-resources` for `AutoCloseable`. When unable to proceed, return a contextual error and let the responsible layer decide the response; never return default values mistakable for valid data.

## 6. Java Example: Reading Product Data with Observable Fallback

Suppose a screen displays a **product name** from an external catalog service. Predefined rules:

- If reading from the primary source succeeds, use fresh data.
- If the primary source hits a **transient error**, allow up to **two calls** in this illustration.
- After two failures, use a cache snapshot **no older than 5 minutes**, and tag the source as `CACHE`.
- If no sufficiently fresh cache exists, throw an exception so the calling layer returns an appropriate error.
- Caching here applies to **display data**; do not extrapolate this policy to payment prices, inventory, or security data.

Example using **Java 17**, separating three dependency boundaries: remote call, cache read, and observability signals.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public final class CatalogReadService {
    private static final int MAX_ATTEMPTS = 2;
    private static final Duration MAX_CACHE_AGE = Duration.ofMinutes(5);

    public record ProductCard(String name) {
        public ProductCard {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("name must not be blank");
            }
        }
    }

    public record Snapshot(ProductCard card, Instant savedAt) {
        public Snapshot {
            Objects.requireNonNull(card, "card");
            Objects.requireNonNull(savedAt, "savedAt");
        }
    }

    public enum Origin { REMOTE, CACHE }

    public record Result(ProductCard card, Origin origin) {}

    @FunctionalInterface
    public interface RemoteCatalog {
        ProductCard fetch(String sku);
    }

    @FunctionalInterface
    public interface SnapshotCache {
        Optional<Snapshot> find(String sku);
    }

    public interface Observability {
        void increment(String metricName);
        void report(String eventName, Throwable cause);
    }

    public static final class TemporaryRemoteFailure
            extends RuntimeException {
        public TemporaryRemoteFailure(String message) {
            super(message);
        }
    }

    public static final class CatalogUnavailable
            extends RuntimeException {
        public CatalogUnavailable(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private final RemoteCatalog remote;
    private final SnapshotCache cache;
    private final Observability signals;
    private final Clock clock;

    public CatalogReadService(RemoteCatalog remote, SnapshotCache cache,
                              Observability signals, Clock clock) {
        this.remote = Objects.requireNonNull(remote);
        this.cache = Objects.requireNonNull(cache);
        this.signals = Objects.requireNonNull(signals);
        this.clock = Objects.requireNonNull(clock);
    }

    public Result lookup(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku must not be blank");
        }

        TemporaryRemoteFailure lastFailure = null;
        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                ProductCard card =
                        Objects.requireNonNull(remote.fetch(sku), "card");
                return new Result(card, Origin.REMOTE);
            } catch (TemporaryRemoteFailure e) {
                lastFailure = e;
                signals.increment("catalog_remote_attempt_failed");
                signals.report("catalog_remote_attempt_failed", e);
            }
        }

        Optional<Snapshot> candidate = cache.find(sku);
        if (candidate.isPresent()) {
            Snapshot snapshot = candidate.get();
            Duration age =
                    Duration.between(snapshot.savedAt(), clock.instant());
            if (!age.isNegative() && age.compareTo(MAX_CACHE_AGE) <= 0) {
                signals.increment("catalog_fallback_used");
                return new Result(snapshot.card(), Origin.CACHE);
            }
        }

        signals.increment("catalog_unavailable");
        throw new CatalogUnavailable(
                "Catalog lookup unavailable", lastFailure);
    }
}
```

**Reading the code by responsibility:**

1. `lookup` catches only `TemporaryRemoteFailure` to handle errors classified as transient; invalid-input and programming bugs are never silently converted to fallbacks.
2. At most two calls go to the primary source. If the second call succeeds, `REMOTE` is returned.
3. Cache age is measured using the injected `Clock`, enabling deterministic boundary tests; future-dated snapshots are also rejected to avoid accepting negative ages.
4. Results include `Origin.CACHE` so callers can display warnings or propagate degraded status per UI contract.
5. Without sufficiently fresh data, it throws `CatalogUnavailable` preserving the initial cause rather than returning a fake product or empty string.
6. Separate signals track remote failures, fallback usage, and final unavailability, ensuring "cache-backed success" is never mistaken for a healthy dependency.

**Intentional limits of the example:** `RemoteCatalog` is an adapter allowing safe repeated reads. Real adapters must configure timeouts, accurately classify HTTP/client errors, and respect deadlines. Two immediate retries here only illustrate the boundary; production environments need backoff, jitter, retry budgets, and load considerations. This sample omits cache population/refresh, which is a separate responsibility needing its own lifecycle contract and tests. Failures in the cache or metrics subsystem itself must be handled/observed at appropriate app boundaries; never assume all errors can be hidden.

## 7. Testing Recovery and Observability

Happy-path tests alone are insufficient. We must deliberately **inject failures** to verify code obeys its contract. Dependency injection via interfaces and `Clock` keeps tests deterministic without real network services.

JUnit 5 example for two cases: primary source fails twice with a fresh cache, and cache is too old.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class CatalogReadServiceTest {
    private static final Instant NOW =
            Instant.parse("2026-11-16T10:00:00Z");

    private static CatalogReadService.Observability noOpSignals() {
        return new CatalogReadService.Observability() {
            @Override
            public void increment(String metricName) {}

            @Override
            public void report(String eventName, Throwable cause) {}
        };
    }

    @Test
    void usesRecentCacheAfterTwoTemporaryFailures() {
        AtomicInteger calls = new AtomicInteger();
        CatalogReadService.RemoteCatalog remote = sku -> {
            calls.incrementAndGet();
            throw new CatalogReadService.TemporaryRemoteFailure("503");
        };
        CatalogReadService.SnapshotCache cache = sku ->
            Optional.of(new CatalogReadService.Snapshot(
                new CatalogReadService.ProductCard("Notebook"),
                NOW.minusSeconds(4 * 60)
            ));
        var service = new CatalogReadService(
            remote, cache, noOpSignals(),
            Clock.fixed(NOW, ZoneOffset.UTC));

        var result = service.lookup("SKU-1");
        assertEquals(CatalogReadService.Origin.CACHE, result.origin());
        assertEquals("Notebook", result.card().name());
        assertEquals(2, calls.get());
    }

    @Test
    void failsWhenCacheIsTooOld() {
        CatalogReadService.RemoteCatalog remote = sku -> {
            throw new CatalogReadService.TemporaryRemoteFailure("timeout");
        };
        CatalogReadService.SnapshotCache cache = sku ->
            Optional.of(new CatalogReadService.Snapshot(
                new CatalogReadService.ProductCard("Notebook"),
                NOW.minusSeconds(6 * 60)
            ));
        var service = new CatalogReadService(
            remote, cache, noOpSignals(),
            Clock.fixed(NOW, ZoneOffset.UTC));

        assertThrows(CatalogReadService.CatalogUnavailable.class,
            () -> service.lookup("SKU-1"));
    }
}
```

These two cases illustrate key branches; **they do not prove the entire design works**. A trustworthy test suite should also cover:

| Scenario | Behavior to confirm |
| --- | --- |
| Primary source succeeds immediately | Returns `REMOTE`; no cache fallback needed. |
| Primary fails once then succeeds | No third call made, no fallback used. |
| Cache age is exactly 5 minutes | Accepted under `<= 5 minutes` rule. |
| Cache is 5 minutes plus a fraction older | Rejected; expired data not served. |
| Empty cache or future timestamp | Fails clearly. |
| Bad input or `RemoteCatalog` throws non-transient error | No retry and no conversion into fake success. |
| Primary fails and cache is valid | Remote failure counter and fallback counter both reflect the event. |
| Primary fails and fallback is impossible | Unavailable counter increments, exception preserves cause. |

A dedicated test should use a **fake observability** double with real counters instead of `noOpSignals()` to verify metric names and emission counts. When integrating real HTTP and caches, add tests for timeouts, connection errors, misclassified HTTP 4xx/5xx responses, and API-layer responses.

## 8. Logs, Metrics, and Traces: Observing Enough Without Noise

Catching an exception is not enough if nobody knows the system fell back to recovery paths. Three signal types typically work together:

| Signal | Answers | Example at code boundary |
| --- | --- | --- |
| **Structured logs** | What exact failure just happened and in what context? | Operation name, error type, attempt count, `traceId`, dependency source. |
| **Metrics** | What is the rate and trend of failures? | Rate of `catalog_remote_attempt_failed`, `catalog_fallback_used`, `catalog_unavailable`. |
| **Distributed traces** | Which step in the call chain originated the failure? | Spans for the request and catalog call, wait duration, status. |

Use **stable metric names** and bounded-cardinality labels such as `outcome=remote|cache|error`, `dependency=catalog`, `error_type=timeout|unavailable`. Never put `sku`, email, tokens, or random request IDs into metric labels, as that explodes cardinality and leaks data. Detailed context belongs in controlled logs/traces subject to data protection rules.

When logging, keep the **root cause** or cause chain, assign severity matching impact, and attach `traceId` from request context. Avoid logging full request bodies, secrets, or personal info. A recovered transient failure may warrant warning level; a final failure failing the request should be logged at the error-returning boundary, avoiding duplicate stack traces at every layer.

For instance, a failed catalog call rescued by fallback should still appear in **dependency failure metrics** and **degradation metrics**. HTTP 200 rates alone would hide this risk. Conversely, paging on every single failed attempt creates noise; evaluate by rates, duration, and impact on service objectives.

## 9. Common Mistakes

**Swallowing exceptions and returning fake values.** `catch (Exception e) { return 0; }` lets `0` be misread as a valid price or real stock level. When no substitute value fits the contract, fail explicitly.

**Retrying every exception.** Invalid data, denied access, or programming bugs rarely heal on retry. Unbounded retries exhaust resources and amplify incidents.

**Treating write timeouts as definite failures.** The receiver may have committed data and lost the return packet. Use idempotency keys and state verification, especially for payments and side-effecting tasks.

**Serving stale fallback data unmarked.** The UI appears to work, yet users or services make decisions on outdated facts. Freshness rules and degraded states must be explicit.

**Logging too much or lacking context.** Printing the same error across five layers clutters investigation; printing `"failed"` with no trace or error type helps nobody. Pick proper observation points and meaningful fields.

**Measuring success by HTTP 200.** Requests can return 200 via continuous fallback while the core dependency is broken. Measure fallback rates and unrecovered errors.

**Assuming library annotations guarantee reliability.** Slapping on a retry or circuit-breaker annotation without designing idempotency, deadlines, load bounds, and failure behavior can introduce new bugs.

## 10. Practical Checklist at a Code Boundary

When reviewing code that calls another service, handles messages, or mutates data, walk through:

1. **State the contract:** how is success defined? On failure, does the caller expect empty, business error, degraded result, or exception?
2. **List likely failure modes:** input, timeout, disconnect, HTTP error, missing data, storage failure, replay, and programming bugs.
3. **Choose handling per category:** reject, bounded retry, conditional fallback, rollback, idempotency, or escalate to the responsible layer.
4. **Protect state and time:** verify side effects are safe to repeat, resources are released, and all work stays within time/load budgets.
5. **Design observability:** capture final outcome, cause, attempts, fallback status, and trace link; never log sensitive data.
6. **Test by injecting faults:** throw exceptions, fix the `Clock`, skew timestamps, simulate transient dependency errors, and assert attempt counts and metrics.
7. **Verify beyond the component:** confirm the API layer or worker responds sensibly, metrics reflect reality, and alerts reach owners when thresholds breach.

These steps make code **more reliable** while staying **understandable and easy to change**: responsibilities stay separated, failure boundaries clear, and behavior verifiable through tests.

## 11. Self-Check Questions

1. Why does catching an exception and returning any value not count as successful recovery?
2. When a data read fails three times and falls back to cache, which signals tell operators degradation is occurring?
3. If calling a payment gateway times out, why shouldn't code automatically send a new request with a different transaction ID?
4. In the Java example, what happens when the cache is older than 5 minutes? If the primary source throws a programming bug instead of `TemporaryRemoteFailure`, should fallback run?
5. Why can including `sku` as a metric label cause problems, even though it is very useful when investigating a specific product?

**Hints:** (1) Outcomes must satisfy the contract without hiding errors; if unable to recover, stop explicitly. (2) Dependency failure counts, fallback rate, final outcome, and trace/log context. (3) The first command may have completed, so a new request risks duplicate processing; use idempotency and reconciliation. (4) Throws `CatalogUnavailable` when no valid cache exists; programming bugs are outside the example's fallback scope. (5) It creates huge label combinations, drives up metric storage cost, and can leak data; keep details in controlled logs/traces.

## 12. Key Takeaways

True failure recovery means **continuing safely per contract or stopping under control**, while emitting signals so issues can be noticed and investigated. Code is responsible for classifying errors, preserving invariants, bounding retries, applying fallbacks when permitted, and supplying observability at its boundary. Product reliability also depends on data, infrastructure, configuration, operations, and external services; therefore test failure paths and observe system-wide outcomes. Well-designed code makes **success, degradation, and failure** all explicit and verifiable.
