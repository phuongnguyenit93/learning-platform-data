# Recording Diagnosable Timeout Causes

> **Chapter:** Async verification  
> **Training Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Practical Goal:** When an asynchronous test expires, the report must show **what was observed, which boundary it stalled at, and which step to inspect next**, rather than merely printing `ConditionTimeoutException` after N seconds. Applies to Spring Modulith after-commit event flows, listeners, databases, retries, and CI.

## 1. A Timeout Is Only a Symptom: Identify the Diagnostic Question

Consider the test:

~~~java
UUID orderId = orders.place("CUS-42");

await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() ->
                assertThat(fulfillment.find(orderId))
                        .isPresent());
~~~

On failure, “condition was not fulfilled within 5 seconds” **does not reveal the cause**. The underlying faults can be completely different:

| Cause category | Signal to look for | Valid conclusion form |
| --- | --- | --- |
| Producer T1 not committed | Transaction still open, or `@Transactional` test will roll back | After-commit listener has no trigger condition yet |
| Producer committed yet did not publish | No `OrderPlaced` with matching ID in `PublishedEvents` | Inspect publication path |
| Event published yet listener unregistered | Missing bean / excluded from module bootstrap; no callback | Check bootstrap and event handler |
| Listener scheduled yet not started | Executor backlog, queue/rejection, thread starvation | Inspect executor rather than blaming DB immediately |
| Listener started then threw exception | Trace `ENTERED → FAILED`; error and correlation ID | Inspect handler and transaction T2 |
| Listener returned yet T2 rolled back | `RETURNED` recorded yet no committed row visible | Never call `RETURNED` `COMMITTED` |
| T2 committed yet test reads stale state | Primary DB has row; query via cache/long tx/replica is empty | Check read consistency |
| Publication pending / retrying | Registry adapter shows incomplete, work item `RETRY_WAIT` | Event may still be in flight; do not assume lost |
| External API slow or rate-limited | Last attempt, error class/code, next retry time | Waiting on external/retry; not a Spring transaction bug |
| Test caused self-deadlock | Unreleased latch, lock held during await, exhausted pool | Test fixture bug, not necessarily product bug |

**Never write “root cause: listener missing” when you only know data was not found.** Use labels distinguishing: `OBSERVED` (seen), `INFERRED` (conditionally inferred), `UNKNOWN` (lacking evidence).

### Output Contract on Timeout

A good report contains at minimum:

- **Identity:** `testCase`, `orderId`/`eventId`/`testRunId`; IDs usable to correlate T1 and T2 logs.
- **Expected:** business state required, e.g., `fulfillment READY`.
- **Observed:** latest snapshot from public API, listener probe status, latest error, publication/retry status if adapter supports it.
- **Time:** timeout budget, monotonic elapsed time, interval from event to last observation.
- **Interpretation:** stage **not confirmed**, without asserting an unproven root cause.
- **Next action:** check T1 transaction, bean registration, executor, T2 error, DB visibility, or registry depending on stage.

Example:

~~~text
ASYNC_OUTCOME_TIMEOUT
test=OrderFulfillmentDiagnosticIT.records_useful_timeout
orderId=fa90...
expected=READY
awaitBudgetMs=3000
elapsedMs=3008
lastCommittedView=NOT_OBSERVED
lastReadFailure=NONE
listenerProbe=FAILED
listenerErrorType=DataIntegrityViolationException
listenerThread=shop-async-2
eventPublication=UNKNOWN (adapter not inspected)
interpretation=Listener failed; no committed READY observation
next=Inspect T2 constraint/duplicate event and registry status
~~~

This is a **lesson-proposed diagnostic format**, not fields auto-emitted uniformly by Spring Modulith.

## 2. Capture the Timeline Across True Transaction Boundaries, Not Guesses

An `orders → fulfillment` flow spans multiple milestones:

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant O as orders T1
    participant E as Spring events
    participant X as Async executor
    participant F as fulfillment T2
    participant DB as Database

    T->>O: place(orderId)
    O->>DB: INSERT order
    O->>E: publish OrderPlaced
    O->>DB: COMMIT T1
    O-->>T: Return orderId
    E-->>X: Schedule AFTER_COMMIT listener
    X-->>F: Enter listener
    F->>DB: INSERT fulfillment_task
    F->>DB: COMMIT T2
    T->>DB: Fresh query READY
    DB-->>T: READY
~~~

| Milestone | Concrete evidence | Insufficient to conclude |
| --- | --- | --- |
| `PUBLISHED` | Producer-only test has `PublishedEvents` with matching ID | T1 committed, listener started |
| `T1_COMMITTED` | `@Transactional` service completes via proxy without outer tx; read-committed confirms | T2 completed |
| `LISTENER_ENTERED` | Test probe / structured log right at callback start | Handler succeeded |
| `LISTENER_RETURNED` | Listener method ran to end | Transaction T2 committed |
| `T2_COMMITTED` | Fresh query via public API reads `READY` row/state | Downstream external steps finished |
| `REGISTRY_COMPLETED` | Adapter reports completed per its semantics | All business workflows DONE |
| `EXTERNAL_DONE` | Receipt/terminal status from provider | No further post-processing remains |

**Specifically:** Spring Modulith's `@ApplicationModuleListener` is typically an after-commit, asynchronous listener with its own transaction. If the listener logs “done” **inside the method body**, the transaction interceptor may **not have committed yet**. Commit/flush/constraint failures occurring after that log line can still roll back T2. To confirm business outcomes, use a public read API with a fresh read transaction; to confirm listener publication completion, query the registry adapter separately.

### Clocks and Ordering

- Use `System.nanoTime()` to compute elapsed time **within the same JVM**, never subtracting `Instant.now()` across machines with skewed clocks to infer exact latency.
- Use UTC `Instant` in logs to correlate events; in multi-node systems, include trace/span IDs and avoid asserting absolute ordering from wall-clock timestamps alone.
- Measure time from a **clearly defined milestone** (start of await or right after producer return), without mixing “Spring context startup” into “consumer delay”.
- A listener can run and commit very fast before the test thread even begins polling; tests must not require observing every intermediate state.

### Do Not Let Logging Alter Test Semantics

Adding `Thread.sleep` inside a listener “so the logger has time to flush” can hide races. Never make a test await `LISTENER_ENTERED` and infer `READY`; those are two different oracles. Never pause the system just to capture a brief snapshot if doing so prevents the transaction from committing.

## 3. Designing Informative Snapshots Without Exposing Module Internals

Tests should query `fulfillment`'s **public API** to inspect committed state. A module diagnostic port can return a lightweight snapshot without exporting JPA entities or `internal` repositories.

**`src/main/java/com/example/shop/fulfillment/FulfillmentState.java`**

~~~java
package com.example.shop.fulfillment;

public enum FulfillmentState {
    PENDING,
    RETRY_WAIT,
    READY,
    FAILED
}
~~~

**`src/main/java/com/example/shop/fulfillment/FulfillmentSnapshot.java`**

~~~java
package com.example.shop.fulfillment;

import java.time.Instant;
import java.util.UUID;

public record FulfillmentSnapshot(
        UUID orderId,
        FulfillmentState state,
        int attempt,
        String lastFailureCode,
        Instant nextAttemptAt,
        Instant updatedAt) {}
~~~

**`src/main/java/com/example/shop/fulfillment/FulfillmentQueries.java`**

~~~java
package com.example.shop.fulfillment;

import java.util.Optional;
import java.util.UUID;

public interface FulfillmentQueries {

    Optional<FulfillmentSnapshot> find(UUID orderId);
}
~~~

With `Optional.empty()`, diagnostics report `NOT_OBSERVED`, **never asserting terminal `FAILED`**. `lastFailureCode` and `nextAttemptAt` may be null before retries; if the project uses `Optional` or dedicated types, keep the API contract consistent.

### JPA Query Reading Fresh Snapshots

**Internal implementation skeleton**:

~~~java
package com.example.shop.fulfillment.internal;

import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.FulfillmentSnapshot;

@Service
class FulfillmentQueryService implements FulfillmentQueries {

    private final FulfillmentTaskRepository repository;

    FulfillmentQueryService(FulfillmentTaskRepository repository) {
        this.repository = repository;
    }

    @Override
    @Transactional(readOnly = true)
    public Optional<FulfillmentSnapshot> find(UUID id) {
        return repository.findById(id)
                .map(task -> new FulfillmentSnapshot(
                        task.orderId(),
                        task.state(),
                        task.attempt(),
                        task.lastFailureCode(),
                        task.nextAttemptAt(),
                        task.updatedAt()));
    }
}
~~~

`FulfillmentTaskRepository` and entity getters are **ports/adapters to implement per actual schema**, not runnable standalone without the JPA model. The goal is illustrating **reading a committed read model** via public API. In tests, avoid outer `@Transactional` holding a stale snapshot/first-level cache across polls; use short read transactions appropriate to isolation.

### Which Fields Should Not Be Emitted?

- Never log request bodies containing PII, tokens, emails, or raw external exception messages that might leak secrets.
- Prefer publishable `errorCode`/exception class names over stringifying full exceptions into CI reports.
- `threadName`, `attempt`, `nextAttemptAt`, and `publicationId` are technical details; emit only when needed with proper access control.
- `READY` must correspond to a **specific business step**. If the listener only enqueues a work item, `PENDING` proves ingress succeeded while `READY` belongs to the downstream worker.

## 4. Adding a Test-Only Listener Probe to Surface Async Thread Errors

A test calling `orders.place(...)` does not receive exceptions from an asynchronous listener the way synchronous Java calls do. With Awaitility alone, worker exceptions often appear as vague timeouts. Add a **handler-boundary probe** to capture progress without **altering retry/rollback logic**.

**`src/main/java/com/example/shop/fulfillment/internal/ListenerProbe.java`**

~~~java
package com.example.shop.fulfillment.internal;

import java.util.UUID;

interface ListenerProbe {
    void entered(UUID orderId);
    void returned(UUID orderId);
    void failed(UUID orderId, RuntimeException exception);
}
~~~

**`src/main/java/com/example/shop/fulfillment/internal/NoOpListenerProbe.java`**

~~~java
package com.example.shop.fulfillment.internal;

import java.util.UUID;

import org.springframework.stereotype.Component;

@Component
class NoOpListenerProbe implements ListenerProbe {

    @Override
    public void entered(UUID orderId) {}

    @Override
    public void returned(UUID orderId) {}

    @Override
    public void failed(UUID orderId, RuntimeException exception) {}
}
~~~

**`src/main/java/com/example/shop/fulfillment/internal/OrderPlacedListener.java`**

~~~java
package com.example.shop.fulfillment.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;

@Component
class OrderPlacedListener {

    private final FulfillmentProcessor processor;
    private final ListenerProbe probe;

    OrderPlacedListener(
            FulfillmentProcessor processor,
            ListenerProbe probe) {
        this.processor = processor;
        this.probe = probe;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        probe.entered(event.orderId());

        try {
            processor.createTask(event.orderId());
            probe.returned(event.orderId());
        } catch (RuntimeException failure) {
            probe.failed(event.orderId(), failure);
            throw failure; // IMPORTANT: do not swallow errors.
        }
    }
}
~~~

`FulfillmentProcessor.createTask(id)` is an internal service/port needing a JPA implementation; listener and processor execute under Spring Modulith's configured transaction boundary. No knowledge of repository types in other modules is needed. Carry `event.orderId()` through all logs and callbacks.

### Probes Have No Authority to Claim COMMITTED

`returned()` is called **before the proxy completes transaction T2**. If Hibernate flush/commit fails *after* the method returns, `returned()` can still appear. Therefore:

- `ENTERED`: handler started.
- `RETURNED`: handler body finished, **not necessarily T2 committed**.
- `FAILED`: exception caught in body; **not every proxy/commit failure** is seen by the probe.
- `READY` via fresh public read: committed side effect observed per contract.
- Pending/completed registry and transaction logs: supplementary sources for failures outside the body.

**Never catch and return normally** just to log. That can trick the event registry into treating the handler as successful and forfeiting recovery. Catch to record evidence, then rethrow.

### Thread-Safe Test Probe

Place the test in the same `com.example.shop.fulfillment.internal` package to access package-private `ListenerProbe`:

~~~java
package com.example.shop.fulfillment.internal;

import java.time.Instant;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

final class RecordingListenerProbe implements ListenerProbe {

    record Observation(
            String stage,
            String failureType,
            String thread,
            Instant observedAt) {}

    private final ConcurrentHashMap<UUID, Observation> events =
            new ConcurrentHashMap<>();

    @Override
    public void entered(UUID id) {
        save(id, "ENTERED", "NONE");
    }

    @Override
    public void returned(UUID id) {
        save(id, "RETURNED", "NONE");
    }

    @Override
    public void failed(UUID id, RuntimeException failure) {
        save(id, "FAILED", failure.getClass().getSimpleName());
    }

    String describe(UUID id) {
        Observation observed = events.get(id);
        return observed == null
                ? "NOT_OBSERVED"
                : observed.toString();
    }

    private void save(UUID id, String stage, String error) {
        events.put(id, new Observation(
                stage,
                error,
                Thread.currentThread().getName(),
                Instant.now()));
    }
}
~~~

**Limitation:** The map retains only the **latest observation** per ID. If the same event retries and hits `ENTERED` a second time, the first attempt's error can be overwritten. When analyzing retries, use a bounded per-ID history/ring buffer with `attempt` and timestamps; never create unbounded log buffers. Create test fakes/probes inside the test context; avoid static global state that mixes IDs under parallel tests.

## 5. Awaitility With Final Evidence: Wrapping Timeouts While Preserving Cause

Instead of:

~~~java
await()
        .atMost(Duration.ofSeconds(5))
        .until(() -> fulfillment.find(orderId)
                .map(s -> s.state() == FulfillmentState.READY)
                .orElse(false));
~~~

build a helper recording the **latest polled snapshot**, query error, listener status (if available), and elapsed time. The helper must not query the DB endlessly during cleanup; it uses data already observed during polling.

**`src/test/java/com/example/shop/fulfillment/internal/DiagnosticAwaiter.java`**

~~~java
package com.example.shop.fulfillment.internal;

import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Supplier;

import org.awaitility.core.ConditionTimeoutException;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.FulfillmentState;

final class DiagnosticAwaiter {

    private final FulfillmentQueries queries;
    private final Supplier<String> listenerEvidence;

    DiagnosticAwaiter(
            FulfillmentQueries queries,
            Supplier<String> listenerEvidence) {
        this.queries = queries;
        this.listenerEvidence = listenerEvidence;
    }

    void awaitReady(UUID id, Duration budget) {
        var lastState = new AtomicReference<>("NO_POLL_YET");
        var lastQueryFailure = new AtomicReference<>("NONE");

        long started = System.nanoTime();

        try {
            await()
                    .alias("fulfillment READY orderId=" + id)
                    .atMost(budget)
                    .pollInterval(Duration.ofMillis(50))
                    .until(() -> {
                        var snapshot = queries.find(id);

                        String observed = snapshot
                                .map(Object::toString)
                                .orElse("NOT_OBSERVED");

                        lastState.set(observed);

                        if (snapshot.isPresent()
                                && snapshot.get().state()
                                == FulfillmentState.FAILED) {
                            // Fail fast: terminal FAILED is not an error
                            // that will turn into READY by polling.
                            throw new TerminalFulfillmentFailure(
                                    "Terminal FAILED for " + id);
                        }

                        return snapshot.isPresent()
                                && snapshot.get().state()
                                == FulfillmentState.READY;
                    });

        } catch (RuntimeException failure) {
            // Includes Awaitility ConditionTimeoutException,
            // terminal failure, or read-model failure.
            if (!(failure instanceof ConditionTimeoutException)
                    && !(failure
                    instanceof TerminalFulfillmentFailure)) {
                lastQueryFailure.set(
                        failure.getClass().getSimpleName());
            }

            long elapsedMs = Duration.ofNanos(
                    System.nanoTime() - started).toMillis();

            String probe = safeEvidence(listenerEvidence);

            String report = """
                    ASYNC_VERIFICATION_FAILURE
                    orderId=%s
                    expected=READY
                    awaitBudgetMs=%d
                    elapsedMs=%d
                    lastCommittedView=%s
                    lastReadFailure=%s
                    listenerProbe=%s
                    causeType=%s
                    """.formatted(
                    id,
                    budget.toMillis(),
                    elapsedMs,
                    lastState.get(),
                    lastQueryFailure.get(),
                    probe,
                    failure.getClass().getSimpleName());

            throw new AssertionError(report, failure);
        }
    }

    private static String safeEvidence(
            Supplier<String> supplier) {
        try {
            return supplier.get();
        } catch (RuntimeException e) {
            return "PROBE_READ_FAILED:"
                    + e.getClass().getSimpleName();
        }
    }

    static final class TerminalFulfillmentFailure
            extends RuntimeException {
        TerminalFulfillmentFailure(String message) {
            super(message);
        }
    }
}
~~~

### Techniques Inside This Helper

- `AtomicReference` preserves the latest polled info instead of showing only the expected condition.
- `System.nanoTime()` measures wait duration **monotonically**.
- `ConditionTimeoutException` is preserved as the cause in `AssertionError(report, failure)`, keeping its stack trace.
- When observing terminal `FAILED`, the helper **throws an exception not treated as a retryable assertion** rather than waiting out the timeout. This assumes `FAILED` is truly terminal per workflow contract; if the application supports recovery from `FAILED`, use a different enum/condition.
- `lastReadFailure` reveals when the predicate threw a runtime exception; if transient query errors must be retried, configure a separate policy and log reasons explicitly instead of unconditional `ignoreExceptions()`.
- `listenerEvidence` reads an in-memory test probe rather than making slow network/DB calls inside `catch`. If the probe fails, it reports `PROBE_READ_FAILED` while keeping the original timeout.
- If queries succeed and return `NOT_OBSERVED` until expiration, the report **does not fabricate a cause**; it provides evidence for the next investigative step.

### A Note on Awaitility

By default, `until(...)` does not swallow and retry every exception. On unignored `RuntimeException`s, Awaitility normally propagates them; the helper wraps the cause and snapshot. If your version/app turns on global `ignoreExceptions`, DB or terminal errors can turn into timeouts, losing fail-fast behavior. Therefore, **never enable ignore-all exceptions** for these tests; if a specific transient exception truly must be ignored, declare its exact type and still preserve diagnostics.

### Do Not Create a “Double Timeout” with the Helper

A test with a method-wide `@Timeout` and an Awaitility budget must leave enough room for cleanup. `ConditionTimeoutException` **does not stop listener threads**; never shut down Spring-managed executors in `finally`. Use unique `orderId`s, diagnostics, and fixture isolation if consumers may still retry.

## 6. JUnit Verifying the Quality of the Timeout Report Itself

Diagnostic tests need **negative controls**: intentionally create an unachievable `READY` situation, yet assert the report contains ID, last state, evidence, and cause. Otherwise a later refactor might regress error messages back to an unhelpful “timed out”.

### Short Unit Test for Timeout Paths

**`src/test/java/com/example/shop/fulfillment/internal/DiagnosticAwaiterTest.java`**

~~~java
package com.example.shop.fulfillment.internal;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Duration;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.Test;

import com.example.shop.fulfillment.FulfillmentQueries;
import com.example.shop.fulfillment.FulfillmentSnapshot;
import com.example.shop.fulfillment.FulfillmentState;

class DiagnosticAwaiterTest {

    @Test
    void timeout_report_has_identity_last_view_and_listener_evidence() {
        UUID id = UUID.randomUUID();

        FulfillmentQueries noCommittedTask =
                ignored -> Optional.empty();

        var awaiter = new DiagnosticAwaiter(
                noCommittedTask,
                () -> "stage=FAILED, failureType=IllegalStateException");

        assertThatThrownBy(() ->
                awaiter.awaitReady(
                        id, Duration.ofMillis(180)))
                .isInstanceOf(AssertionError.class)
                .hasMessageContaining("ASYNC_VERIFICATION_FAILURE")
                .hasMessageContaining("orderId=" + id)
                .hasMessageContaining("expected=READY")
                .hasMessageContaining(
                        "lastCommittedView=NOT_OBSERVED")
                .hasMessageContaining("listenerProbe=stage=FAILED")
                .hasCauseInstanceOf(
                        org.awaitility.core.ConditionTimeoutException.class);
    }

    @Test
    void terminal_failure_is_not_disguised_as_timeout() {
        UUID id = UUID.randomUUID();

        FulfillmentQueries terminal = ignored -> Optional.of(
                new FulfillmentSnapshot(
                        id,
                        FulfillmentState.FAILED,
                        3,
                        "RETRY_EXHAUSTED",
                        null,
                        Instant.now()));

        var awaiter = new DiagnosticAwaiter(
                terminal,
                () -> "stage=RETURNED");

        assertThatThrownBy(() ->
                awaiter.awaitReady(
                        id, Duration.ofSeconds(2)))
                .isInstanceOf(AssertionError.class)
                .hasMessageContaining("state=FAILED")
                .hasMessageContaining(
                        "causeType=TerminalFulfillmentFailure");
    }
}
~~~

These two checks verify diagnostic report quality without starting a Spring context, Kafka, or PostgreSQL. When receiving terminal `FAILED`, the helper must surface `TerminalFulfillmentFailure` instead of disguising the error as a routine timeout.

### Integration Test With Real Listener and Test-Only Failure Probe

Inside `com.example.shop.fulfillment.internal`, use a nested `@TestConfiguration` to swap the no-op probe for the recorder and inject a processor failure **only in the test context**:

**`src/test/java/com/example/shop/fulfillment/internal/AsyncTimeoutDiagnosticIT.java`**

~~~java
package com.example.shop.fulfillment.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;

import com.example.shop.ShopApplication;
import com.example.shop.orders.OrderCommands;
import com.example.shop.fulfillment.FulfillmentQueries;

@SpringBootTest(
        classes = ShopApplication.class,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(AsyncTimeoutDiagnosticIT.FailureConfig.class)
class AsyncTimeoutDiagnosticIT {

    @Autowired OrderCommands orders;
    @Autowired FulfillmentQueries fulfillment;
    @Autowired RecordingListenerProbe recorder;

    @Test
    void reports_listener_failure_instead_of_anonymous_timeout() {
        UUID id = orders.place("CUS-" + UUID.randomUUID());

        // Wait for probe to record the async callback failure.
        await()
                .atMost(Duration.ofSeconds(3))
                .until(() ->
                        recorder.describe(id).contains("stage=FAILED"));

        var awaiter = new DiagnosticAwaiter(
                fulfillment, () -> recorder.describe(id));

        assertThatThrownBy(() ->
                awaiter.awaitReady(id, Duration.ofMillis(250)))
                .isInstanceOf(AssertionError.class)
                .hasMessageContaining("orderId=" + id)
                .hasMessageContaining("listenerProbe=")
                .hasMessageContaining("stage=FAILED")
                .hasMessageContaining(
                        "failureType=IllegalStateException");
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class FailureConfig {

        @Bean
        @Primary
        RecordingListenerProbe recordingListenerProbe() {
            return new RecordingListenerProbe();
        }

        @Bean
        @Primary
        FulfillmentProcessor failingProcessor() {
            return id -> {
                throw new IllegalStateException(
                        "Simulated listener failure");
            };
        }
    }
}
~~~

To complete the code, `FulfillmentProcessor` is an internal interface:

~~~java
package com.example.shop.fulfillment.internal;

import java.util.UUID;

interface FulfillmentProcessor {
    void createTask(UUID orderId);
}
~~~

A real JPA adapter implements `FulfillmentProcessor` and persists the task; in the test above, the `@Primary` bean replaces that behavior with an exception. The test does not enable automatic resubmission during the run; if the registry replays immediately, the recorder needs per-ID history rather than only the last snapshot to avoid overwriting the `FAILED` signal.

### Why Is a Negative-Control Integration Test Valuable?

If a bug stops the listener from bootstrapping, the recorder never sees `FAILED` and the test fails at the **listener never ran** milestone. If the listener runs yet swallows exceptions, the recorder/registry exposes the mismatch. If the listener throws as designed, the test confirms **ID, phase, and failure class** appear in the error report without needing `Thread.sleep(5_000)`.

**Because this test intentionally expects a failure, the suite stays green** when the report contains the right details. Never leave an unconditionally failing test in CI merely “to inspect logs”.

### Wiring Caveats

- Requires real implementations of `OrderCommands`, the read model, and Spring Modulith events/JPA in the project to execute integration code.
- `@Primary` selects the bean only if injection uses the `FulfillmentProcessor` interface without a overriding qualifier.
- If a production processor bean already shares the test bean's name, resolve naming/overrides explicitly; never enable global bean overriding purely for convenience.
- Never put an outer `@Transactional` on the test method; after-commit events need T1 to commit for real.
- Diagnostic tests do not automatically verify a persistent Event Publication Registry. Registry verification is covered separately in section 8.

## 7. Failure Injection Must Produce Distinct Evidence Patterns

A good report is valuable only if two different causes produce **distinct footprints**.

### Test-to-Cause Cross-Reference Matrix

| Injection | Producer | Probe | Read model | Right conclusion |
| --- | --- | --- | --- | --- |
| Remove `publishEvent` | T1 commits | `NOT_OBSERVED` | `NOT_OBSERVED` | Insufficient publication evidence; check producer test |
| Listener not bootstrapped | Published | `NOT_OBSERVED` | `NOT_OBSERVED` | Check bean registration / module slice |
| T1 rolls back after publish | ROLLBACK | After-commit listener never entered | No committed row/task | Check transaction boundaries and phase |
| Executor blocked before callback | T1 commits | `NOT_OBSERVED` or queued signal | No READY yet | Scheduling/backlog, not handler failure |
| Handler throws inside body | T1 commits | `FAILED` + class | Likely `NOT_OBSERVED` | T2 handler failed; check registry and DB |
| Constraint fails at T2 commit | T1 commits | May show `RETURNED` | No READY visible | Body probe cannot observe commit failures |
| Gateway timeout, retry pending | T1 commits | `ENTERED/RETURNED` per design | `RETRY_WAIT`, attempt/nextRetryAt | Retrying; do not assume lost event |
| Reader holds stale transaction/cache | T1/T2 committed | Probe may show `RETURNED` | Public query still stale | Read consistency / transaction caching |
| Test holds commit gate unreleased | T1 still open | Not entered | Not READY | Test-induced deadlock |
| Test uses 1-connection pool for two threads | T1 holds connection | Unknown | Query blocked | Pool starvation, not event loss |

Never rely on the `@ApplicationModuleListener` annotation to **guess** every milestone. Record at least one oracle for the producer, one for the listener, and one for committed business state. If you cannot instrument the listener, report “listener status UNKNOWN; check logs/traces” rather than fabricating `NOT_STARTED`.

### Separate Producer Test With PublishedEvents

~~~java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublicationTest {

    @Autowired OrderCommands orders;

    @Test
    void publishes_order_placed(PublishedEvents events) {
        UUID id = orders.place("CUS-PUBLICATION");

        assertThat(events.ofType(OrderPlaced.class))
                .anySatisfy(e ->
                        assertThat(e.orderId()).isEqualTo(id));
    }
}
~~~

Requires importing `java.util.UUID` and public contract `orders.OrderPlaced`. `anySatisfy` only proves **at least one** matching event. An `@ApplicationModuleTest` in the producer module may **not bootstrap consumers**; never use this publication test as proof the listener or T2 succeeded.

### Unintended Rollback From @Transactional on Test

Anti-pattern:

~~~java
@Transactional
@Test
void waits_for_after_commit_but_test_transaction_rolls_back() {
    UUID id = orders.place("CUS-ROLLBACK");

    await().atMost(Duration.ofSeconds(5))
            .until(() -> fulfillment.find(id)
                    .map(s -> s.state() == FulfillmentState.READY)
                    .orElse(false));
}
~~~

If `orders.place` joins the outer test transaction with `REQUIRED` propagation, Spring Test rolls it back when the test finishes; the `AFTER_COMMIT` listener never gets a chance to run. Diagnostics should say **“T1 commit not confirmed / outer test transaction active”**, rather than claiming a missing listener.

### Listener RETURNED Yet DB Not READY

A test can log `RETURNED` and still time out if the consumer transaction commit fails **after the method body**. Diagnostics:

1. Check exceptions from transaction interceptors / async execution.
2. Check database constraints, rollback logs, deadlocks/connection timeouts.
3. If a persistent publication registry exists, inspect incomplete records.
4. Re-query business state in an independent transaction; avoid stale persistence contexts.
5. Conclude DB failure as root cause only with supporting evidence.

**Never rename `RETURNED` to `COMMITTED` just to make reports look cleaner.**

### Latch Technique to Distinguish “Never Invoked” from “Blocked”

With a test-only processor:

~~~java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

FulfillmentProcessor blocked = orderId -> {
    entered.countDown();
    try {
        if (!release.await(3, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Test-controlled worker gate expired");
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
                "Worker interrupted", interrupted);
    }
};

try {
    UUID id = orders.place("CUS-BLOCKED");

    assertThat(entered.await(2, TimeUnit.SECONDS)).isTrue();
    // Probe=ENTERED yet READY is not confirmed.
    // Diagnostics can report execution is inside the handler.
} finally {
    release.countDown();
}
~~~

This is a **skeleton wired into a test context**, not a standalone program. `finally` must release the gate; otherwise the test leaks background work and affects Testcontainers teardown. Never use latches as a “fix” for timeouts on production listeners.

## 8. Extracting Evidence From Retries and Event Publication Registry Without Inventing APIs

Spring Modulith's Event Publication Registry tracks incomplete event publications and marks them complete per listener/adapter contracts. Persistent registry configuration, inspect/recovery APIs, and table names **vary by version and adapter**.

### Separating States

| Evidence | Valid conclusion | Invalid inference |
| --- | --- | --- |
| `PublishedEvents` has `OrderPlaced` | Producer published in test | T1 committed, listener ran |
| Registry has pending publication | Not marked completed per adapter | Event definitely “lost” |
| Registry completed | Handler finished per registry semantics | External async worker is `READY` |
| Probe `ENTERED` | Listener method began | T2 committed |
| Probe `FAILED` | Exception observed inside body | Every post-proxy commit error captured |
| Read model `RETRY_WAIT` | Workflow awaiting retry per persisted state | Scheduler definitely fires on time |
| Read model `READY` | Business outcome visible | No duplicates/replays remain |
| Test timeout | Observation deadline expired | Listener was canceled |

### Controlled Adapter Diagnostics

A **test-only / observability facade** should provide bounded claims, for example:

~~~java
// Pseudocode: implement according to your adapter and version.
record PublicationDiagnostic(
        UUID orderId,
        String state,
        String targetListener,
        int knownAttemptCount,
        Instant lastUpdatedAt) {}

interface PublicationDiagnosticReader {
    Optional<PublicationDiagnostic> byOrderId(UUID orderId);
}
~~~

The `byOrderId` API in the example **is not a built-in method always present in Spring Modulith**. If the adapter does not store attempt counts, report `UNKNOWN` instead of guessing 0; if one event fans out to multiple listeners, there may be **multiple publication records for the same event ID**, so group by listener target and publication ID.

### Retry Timeline Separated Across Three Layers

~~~text
T1_COMMIT OrderPlaced(orderId)
  publication target=fulfillment created
  listener invocation #1 -> failure in T2
  publication still pending (if supported/configured)
  listener invocation #2 after resubmit -> returned
  registry completed for this target
  work item RETRY_WAIT (gateway attempt 2)
  external provider success -> READY
~~~

- **Listener invocation count** differs from **gateway attempt count**.
- **Publication completed** differs from **work item READY**.
- `FAILED` can be terminal or transient depending on the state machine; reports need the exact policy.
- An event may run multiple times; `orderId`, event ID, and idempotency keys stitch traces across attempts.
- If a handler catches an exception and fails to rethrow, the registry may erroneously mark it completed, forfeiting recovery.

### Never Erase Root Causes by Deleting Publications

If the registry shows pending when a test times out, **never delete pending records for cleanup** before capturing state. Doing so destroys diagnostic evidence and breaks reliability tests. In disposable test environments, clean up per isolated lifecycle and only after saving diagnostics.

### Pinpointing Failures at the Right Level

| Failure location | How to diagnose |
| --- | --- |
| Producer before event | Assertion/exception on producer thread |
| Listener method body | Test-only probe + structured logs; preserve exception |
| Transaction commit after listener return | Transaction/JPA logs + pending registry + fresh DB read |
| External gateway | HTTP status/timeout class, attempt, idempotency key; never log tokens |
| Retry scheduler | `nextAttemptAt`, due job count, scheduling telemetry |
| Event replay | Publication ID, listener target, completed/pending |
| Read path | DataSource / read replica / cache / isolation diagnostics |

**Principle:** Report only what evidence supports. `UNKNOWN` is a far better engineering conclusion than a wrong “root cause”.
## 9. Structured Logs, Tracing, and CI Quality Gates

JUnit failure messages are the **starting point for investigation**, not the whole observability system. When listeners run on other threads or after resubmission, correlation IDs must survive across those boundaries.

### Structured Logging Right at the Event Boundary

Example inside a listener handling public `OrderPlaced`:

~~~java
private static final Logger log =
        LoggerFactory.getLogger(OrderPlacedListener.class);

@ApplicationModuleListener
void on(OrderPlaced event) {
    UUID id = event.orderId();

    log.info("async_stage={} orderId={} eventType={} thread={}",
            "LISTENER_ENTERED",
            id,
            "OrderPlaced",
            Thread.currentThread().getName());

    probe.entered(id);

    try {
        processor.createTask(id);

        log.info("async_stage={} orderId={}",
                "LISTENER_RETURNED_NOT_YET_COMMIT_CONFIRMED", id);
        probe.returned(id);
    } catch (RuntimeException e) {
        log.error("async_stage={} orderId={} errorType={}",
                "LISTENER_FAILED_IN_BODY",
                id,
                e.getClass().getSimpleName());

        probe.failed(id, e);
        throw e;
    }
}
~~~

Requires importing `org.slf4j.Logger`, `org.slf4j.LoggerFactory`, and `java.util.UUID`; this snippet replaces the listener body in section 4. Name stages **accurately**: never log `T2_COMMITTED` while the method is still inside the transaction interceptor. When stack traces are permitted in internal logs, pass the throwable as the final argument while respecting your team's redaction/retention policies.

### MDC and @Async

SLF4J `MDC` is typically thread-local; **never assume MDC from the producer thread automatically propagates to async listeners**. You can use a `TaskDecorator` when the application controls the executor, or appropriate tracing instrumentation to propagate context. Still:

- Event payloads should carry business correlation `orderId` or event ID so tracing survives restarts/resubmissions rather than trusting MDC alone.
- `TaskDecorator` must copy/restore/clear context cleanly so IDs from an earlier task never leak into the next task.
- For persisted/replayed events, re-read correlation from event metadata/payload; thread-locals do not survive restarts.
- Never place PII, access tokens, card numbers, or raw request bodies into MDC or build failure messages.

### Log Levels by Stage

| Stage | Common level | Data |
| --- | --- | --- |
| Producer accepted/published | INFO/DEBUG | `orderId`, event type, trace ID |
| Listener entered | DEBUG | `orderId`, handler target, thread |
| Listener failed | ERROR/WARN per retry policy | Error **class/code**, ID, attempt |
| Retry scheduled | INFO/DEBUG | `nextAttemptAt`, attempt, delay |
| T2 outcome | INFO/DEBUG or metric | `READY`/`FAILED`, committed state |
| Test timeout | ERROR in CI output | Last state, phase, elapsed, diagnostics |
| Registry pending | Metric/health signal | Count, age, target listener |

For high-volume consumers, avoid INFO logging on every Awaitility poll (which floods logs and slows tests). Have the helper retain the **last snapshot** in memory and print **one report on failure**. When full timelines are needed, use a bounded ring buffer per ID.

### CI Artifacts Must Suffice for Reproduction

Example failure artifact containing no secrets:

~~~text
case=AsyncTimeoutDiagnosticIT.records_useful_timeout
runId=ci-4821
orderId=...
expected=READY
awaitBudgetMs=3000
lastCommittedView=FulfillmentSnapshot[state=PENDING,attempt=1]
listenerStage=FAILED
listenerFailure=IllegalStateException
publicationState=PENDING
replayAttempts=1
nextRetryAt=2026-11-26T03:25:00Z
readError=NONE
readSource=primary-db
classification=OBSERVED_LISTENER_FAILURE
followUp=Inspect handler exception and publication target
~~~

`publicationState`, `replayAttempts`, and `readSource` are **populated only when instrumentation/adapters actually supply them**. Otherwise write `UNKNOWN`. To avoid misleading reports, separate **expected**, **observed**, and **inferred** fields.

### Timeout Layers Must Be Measured Separately

| Budget | Bounds | Must not be confused with |
| --- | --- | --- |
| Spring context bootstrap | Context start, bean wiring, migrations | Listener execution time |
| Testcontainers readiness | Database/container ready | Business event latency |
| Producer transaction | T1 commit/rollback | Consumer T2 completion |
| Awaitility `atMost` | Window to observe business outcome | Listener cancellation |
| Gateway call timeout | Single HTTP/JDBC call | Full retry lifecycle |
| Retry due time | When next attempt becomes due | Lost event |
| JUnit `@Timeout` | Test method scope per JUnit | Shutting down global Spring executor |
| CI job timeout | Entire pipeline step | Root cause of individual events |

If JUnit's timeout fires before the helper builds its report, the outer budget may be too tight for producer + await + cleanup; configure budgets with justification. **Never raise every timeout** to hide handler failures, DB locks, or unreleased test latches.

### Evidence-Driven Quality Gates

~~~mermaid
flowchart LR
    P["Pull request"] --> A["ApplicationModules.verify()"]
    A --> PUB["@ApplicationModuleTest PublishedEvents"]
    PUB --> IT["Async state + diagnostic IT"]
    IT --> FI["Failure-injection diagnostic tests"]
    FI --> REG["Retry/registry reliability"]
    REG --> G{"Gates and diagnostics pass?"}
    G -- "Yes" --> OK["Merge / release"]
    G -- "No" --> FIX["Investigate via correlation ID"]
~~~

Architecture verification remains independent:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifies_public_module_boundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

In the module codebase, `fulfillment` should import public `orders.OrderPlaced` instead of `orders.internal.persistence.OrderRepository`. `ApplicationModules.verify()` protects package/dependency boundaries; it does **not** prove listeners succeed. CI needs **both architecture gates and async diagnostic integration**.

### Negative Controls for Quality Gates

1. Remove `publishEvent`: producer `PublishedEvents` test must fail; diagnostic listener may show `NOT_OBSERVED`.
2. Replace listener with an unscanned bean: diagnostic integration must distinguish no callback from `FAILED` callback.
3. Make processor throw an exception: `FAILED` probe must appear and exception must rethrow.
4. Break a constraint on T2 commit: probe may show `RETURNED` while `READY` stays invisible; diagnostics must not claim T2 committed.
5. Make reader stale: test must reveal discrepancy between primary DB and read path.
6. Await a long retry: diagnostics must report `RETRY_WAIT`/`nextRetryAt` instead of “event lost”.
7. Block the worker: report must show `ENTERED` stage and timeout point without shutting down the global executor during cleanup.

**Never leave negative-control tests deliberately red on the main branch.** Write intentional tests expecting the failure/diagnostic report so CI stays green when the system detects the intended error class.

## 10. Troubleshooting, Practice Exercises, and Completion Checklist

### Five-Branch Diagnostic Workflow

When a test times out, do not reach for `Thread.sleep` first. Follow this order:

~~~mermaid
flowchart TD
    T["Timeout: READY not seen"] --> P{"T1 committed and published?"}
    P -- "No / unknown" --> A["Check producer transaction, PublishedEvents"]
    P -- "Yes" --> L{"Listener ENTERED?"}
    L -- "No / UNKNOWN" --> B["Check module bootstrap, executor, listener registration"]
    L -- "Yes" --> F{"FAILED in body?"}
    F -- "Yes" --> C["Check exception, T2 rollback, pending publication"]
    F -- "No or RETURNED" --> D{"READY via primary read?"}
    D -- "Yes" --> E["Fix stale read, cache/replica/transaction"]
    D -- "No" --> R["Check T2 commit, retry/backoff, DB locks"]
~~~

**Missing-information branch:** If the test lacks probes/registry data, write `UNKNOWN`, preserve IDs, and note the corresponding next step. “No record found” does not by itself prove “the listener never ran”.

### Symptom ↔ Verification Table

| Report shows | Possible cause | Next check |
| --- | --- | --- |
| `lastCommittedView=NOT_OBSERVED`, probe `UNKNOWN` | Producer uncommitted, listener unbootstrapped, executor queue, missing event | `PublishedEvents`, service tx, listener bean |
| Probe `ENTERED` yet view unchanged | Handler stuck waiting on lock/external API or uncommitted tx | Thread dump, DB locks, transaction logs |
| Probe `RETURNED` yet `READY` never appears | T2 commit failure, wrong DB write, stale reader | Constraint logs, primary DB query |
| Probe `FAILED` with `DataIntegrityViolationException` | Unique constraint, duplicate/replay, invalid data | Key constraints, idempotency, registry |
| `RETRY_WAIT`, future `nextRetryAt` | Retrying per policy, not lost event | Attempt schedule and deadline |
| Registry pending, business `NOT_OBSERVED` | Handler failed or incomplete per adapter | Pending publication ID/target, recovery |
| Registry completed, business `PENDING` | Listener only enqueued work | Test downstream worker separately |
| Producer test green, consumer IT red | Producer publication ok, consumer/bootstrap broken | Listener registration and T2 |
| Local passes, CI times out | Pool starvation, slow I/O, shared fixture, context/container race | Queue metrics, DB pool, Testcontainers lifecycle |
| Row appears late after timeout | Awaitility does not cancel workers | Correlation ID, fixture isolation |
| `@Transactional` test never fires `AFTER_COMMIT` | Outer test transaction rolls back | Remove outer tx or commit explicitly |
| Query reads stale snapshot | First-level cache, long transaction, read replica | Fresh read/primary, isolation |
| CI logs missing correlation ID | MDC not propagated across async threads | Event metadata, `TaskDecorator`/tracing |
| Handler failure turns into timeout | Async exception never reaches test thread | Probe/rethrow, adapter failure state |

### Practice Exercises

**Exercise A — Ensure Timeouts Provide Evidence**

Use `DiagnosticAwaiterTest` from section 6. Change expected `READY` to an unachievable result and confirm the report includes `orderId`, last state, listener evidence, and `ConditionTimeoutException` as cause. Never assert exact wall-clock durations with `assertThat(elapsed).isEqualTo(...)`.

**Exercise B — Listener Failure and Rollback**

Run `AsyncTimeoutDiagnosticIT` with the processor throwing `IllegalStateException`. Confirm probe shows `FAILED` while public reads stay `NOT_OBSERVED`. Explain why rethrowing is required so the registry/transaction knows the invocation failed.

**Exercise C — RETURNED Without Commit**

Use a constraint or failure injection at T2 DB commit in an isolated test. Confirm the probe can show `RETURNED` before the transaction fails; the report must never upgrade stage to `COMMITTED`. Only public queries serve as the oracle of committed side effects.

**Exercise D — Missing Listener**

Temporarily exclude the listener from a dedicated test context. Producer `PublishedEvents` can still pass while async integration expires; diagnostics must report `listenerProbe=NOT_OBSERVED` and suggest inspecting module bootstrap rather than claiming a listener exception.

**Exercise E — Deliberate Retry Wait**

Create a `RETRY_WAIT` work item with `attempt=2` and a future `nextAttemptAt`. Assert diagnostics display all three fields without sleeping until that timestamp merely to observe current state.

**Exercise F — Testing Stale Reads**

Have T2 commit a task in PostgreSQL while the test holds a stale read transaction / cached view. Compare with a fresh/primary read transaction; distinguish reader bugs from listener bugs. Never bypass public module APIs in production code.

**Exercise G — MDC and Correlation**

Log the producer on the test thread and listener on the async thread. Confirm `orderId` appears in both via event payload even when MDC does not propagate. If using `TaskDecorator`, verify context cleanup between tasks.

**Exercise H — Retry / Publication Registry**

Fail the listener and inspect pending publications via the real adapter. Record publication ID/target and diagnostics; trigger recovery using the project-supported API rather than waiting for production timers. Never delete pending records before saving evidence.

**Exercise I — Quality Gates**

Run `ApplicationModules.verify()`, producer module tests, async integration, and negative-control diagnostic tests. Temporarily make the consumer import `orders.internal` so the architecture gate fails; then revert.

### Timeout Test Review Checklist

- [ ] Test uses a unique correlation `orderId`/event ID per execution.
- [ ] Report records **expected** and **last observed** separately.
- [ ] Records `elapsedMs` from `System.nanoTime()` and explicit timeout budget.
- [ ] Never conflates producer publish, T1 commit, listener entered, and T2 commit.
- [ ] `RETURNED` is never mislabeled as `T2_COMMITTED`.
- [ ] Read-model snapshot is fetched fresh on every poll rather than reusing a stale boolean.
- [ ] `NOT_OBSERVED` is never labeled as terminal `FAILED`.
- [ ] DB read errors are not hidden by unconditional `ignoreExceptions`.
- [ ] Async handler failures are safely recorded and rethrown.
- [ ] Probes are thread-safe, keyed per event ID, with no unisolated static shared state.
- [ ] Bounded retry history is used when needed, avoiding unbounded maps/logs.
- [ ] Report preserves original cause instead of replacing stack traces with strings.
- [ ] If the listener probe fails, the report still preserves the original timeout.
- [ ] Tests verify the quality of **the report itself**, not only happy outcomes.
- [ ] Distinguishes missing listeners, executor queues, T2 exceptions, and stale DB reads.
- [ ] With a persistent registry, status comes from the real adapter/version; `UNKNOWN` if unavailable.
- [ ] Registry completion is never equated with full external workflow completion.
- [ ] Never logs PII, tokens, or unredacted raw exception messages.
- [ ] MDC/thread-locals are handled properly across `@Async`.
- [ ] Never uses `Thread.sleep` in place of instrumentation/synchronization.
- [ ] Awaitility timeout is distinct from worker cancellation.
- [ ] Shared Spring executors are never shut down from single-method teardown.
- [ ] DB/Testcontainers/fixtures are isolated if workers may still retry.
- [ ] `@ApplicationModuleTest` + `PublishedEvents` protect the producer contract.
- [ ] `ApplicationModules.verify()` and CI quality gates remain independent.

**Key takeaway:** A diagnosable timeout is a **bounded evidence report**, not a guess. Correlate `orderId` across transaction T1, event publication, executor, listener T2, and the public read model; retain the last snapshot and handler failure; preserve the original exception; and report `UNKNOWN` when infrastructure does not supply a status. This systematically distinguishes scheduling, rollback, retry, stale-read, and test-fixture faults without slowing down Spring Modulith tests or masking architectural regressions.




