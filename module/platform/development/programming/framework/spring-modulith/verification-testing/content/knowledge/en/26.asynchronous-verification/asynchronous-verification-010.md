# Testing Retries Without Slowing Down the Entire Test Suite

> **Chapter:** Async verification  
> **Module:** `SPRING_MODULITH_VERIFICATION_TESTING`  
> **Focus:** Proving that Spring Modulith consumer retry policies work accurately **without forcing every JUnit test to wait out real-time exponential backoff**. Covers failure injection, deterministic backoff, retry budgets, post-commit listener verification, idempotency, and layered CI quality gates.

## 1. Defining Exactly What to Verify When Saying “Retries Work”

**Problem:** The `shipping` consumer handles `OrderPlaced(orderId)` and calls a shipping-label creation service. That API may return transient failures (429/503/network timeout), permanent failures (bad payload / non-retryable 4xx), or success. Production uses this policy:

- At most **3 calls** per **single processing attempt** (`maxAttempts = 3`, including the initial attempt).
- Wait 100 ms after the first transient failure, 200 ms after the second, capped at 500 ms.
- **No waiting after the final attempt** since no further attempts remain.
- Permanent errors propagate immediately without retry.
- When retries exhaust: preserve the exception or an appropriate `FAILED` outcome so outer mechanisms (publication recovery, dead-letter, workflow state) decide next steps.
- Once label creation succeeds: persist the business effect keyed by `orderId` idempotently.

For this lesson, these numbers are an **illustrative contract**, not Spring Modulith defaults.

### Why Do Retry Tests Easily Slow Down a Suite?

A test like this only happens to verify that the workflow produced a result:

~~~java
@Test
void eventually_issues_label() throws Exception {
    placeOrderAndMakeGatewayFailTwice();

    Thread.sleep(5_000);

    assertThat(labelWasCreated()).isTrue();
}
~~~

It **always takes at least 5 seconds**, fails to assert the exact attempt count, fails to distinguish error categories, and can still flake under CI load. Many similar tests add up and conceal broken retry policies.

Instead, ask based on **the evidence needed**:

| Claim | Right oracle | Need real-time wait? |
| --- | --- | --- |
| 503 twice then success | Success result, call count = 3 | **No** |
| Backoff grows 100 → 200 ms | List of requested durations | **No** |
| Fails all 3 attempts | Final exception, call count = 3, only 2 backoffs | **No** |
| 400 does not retry | Single call, zero pauses | **No** |
| Interrupt during backoff | Worker stops per policy and preserves interrupt | **No** |
| `OrderPlaced` published | `PublishedEvents` matching payload | **No** |
| Consumer handles after commit | Public business state after T2 commit | **Bounded eventual wait**, short budget, no fixed sleep |
| Pending publication replayed after restart | Persistent adapter + recovery outcome | **May take longer**; isolated to dedicated reliability suite |
| Retries create no duplicate side effects | Unique key / idempotent business oracle | No need to wait full backoff; needs concurrency/replay tests |

**Learning goal:** After this lesson, you can design tests that distinguish retry-policy bugs, scheduling bugs, transaction bugs, and event publication registry bugs without forcing the whole suite to simulate every second of production delays.

## 2. Separate Three Retry Layers Before Writing Tests

In a modular application, the same event may be retried across multiple layers:

~~~mermaid
flowchart TD
    E["OrderPlaced committed T1"] --> M["@ApplicationModuleListener"]
    M --> Q["Create/keep PENDING work item in T2"]
    Q --> W["Worker processing: call LabelGateway"]
    W --> X{"Gateway outcome"}
    X -- "Transient" --> B["Backoff + next attempt"]
    B --> W
    X -- "Success" --> S["Write READY label via short transaction"]
    X -- "Exhausted/permanent" --> F["FAILED / pending retry per policy"]
    F --> R["Recovery / replay per contract"]
~~~

**Do not treat these retry layers as one:**

1. **Call-level retry:** A single worker execution invokes `LabelGateway.createLabel` multiple times. This is where you verify `maxAttempts`, backoff, and exception classification.
2. **Workflow retry:** A `PENDING` work item is scheduled to run again later, potentially after restart. Verify durable state, `nextAttemptAt`, terminal outcome, and zero duplicates.
3. **Event publication replay:** The Event Publication Registry can track an incomplete publication and permit resubmission depending on adapter/configuration/version. This is a **new handler invocation**, not necessarily a “fourth attempt” of gateway retries.

**Attempt-multiplication trap:** If each handler invocation calls the gateway up to 3 times, and the registry replays the handler 3 times, total gateway calls **can reach 9** in one scenario. Asserting “at most 3 calls” globally at the event level is wrong when the contract applies per invocation. Enforce idempotency and budgets at the right layer.

### Layering Tests to Avoid Slowing the Suite

| Test type | Scope | Environment | How time is saved |
| --- | --- | --- | --- |
| Policy unit | Max attempts, delay cap, transient/permanent | No Spring | Fake `WaitStrategy`; no sleeping |
| State machine unit | PENDING → RETRY_WAIT → READY/FAILED | In-memory | Fake clock/scheduler |
| `@ApplicationModuleTest` | Producer emits right event | Module bootstrap | No waiting for out-of-scope consumers |
| Worker integration | Fake gateway + DB state/idempotency | Spring/JPA | Fake wait; assert calls and committed state |
| Cross-module integration | `@ApplicationModuleListener` and T1/T2 | Spring + DB | Bounded `Awaitility`, targeted scenarios only |
| Testcontainers recovery | Pending publications, restart/resubmit | Persistent DB | Dedicated CI stage, never copied into every unit test |
| Critical E2E | Final API sees terminal outcome | Web/container | Just a few required happy/failure paths |

**Design principle:** Instead of shrinking Awaitility thresholds too tightly to “speed up”, eliminate **unnecessary simulated waiting in the logic layer** and spend real time only at async boundaries that must be proven.

## 3. Designing the Retry Core with Substitutable Wait Time

This section builds a **pure Java** retry executor with no Spring context dependency. It accepts a `WaitStrategy` so production can perform real waits while tests simply **record requested durations**.

### RetryPolicy: Counting Attempts and Backoff

**`src/main/java/com/example/shop/shipping/internal/retry/RetryPolicy.java`**

~~~java
package com.example.shop.shipping.internal.retry;

import java.time.Duration;
import java.util.Objects;

public record RetryPolicy(
        int maxAttempts,
        Duration firstDelay,
        Duration maxDelay) {

    public RetryPolicy {
        Objects.requireNonNull(firstDelay);
        Objects.requireNonNull(maxDelay);

        if (maxAttempts < 1
                || firstDelay.isZero()
                || firstDelay.isNegative()
                || maxDelay.compareTo(firstDelay) < 0) {
            throw new IllegalArgumentException(
                    "Invalid retry attempts/delays");
        }
    }

    /**
     * failedAttempt = 1 means the first attempt just failed.
     * Do not call this once maxAttempts has been reached.
     */
    public Duration delayAfter(int failedAttempt) {
        if (failedAttempt < 1 || failedAttempt >= maxAttempts) {
            throw new IllegalArgumentException(
                    "No retry after attempt " + failedAttempt);
        }

        Duration current = firstDelay;

        for (int i = 1; i < failedAttempt; i++) {
            // Avoid doubling past the cap and avoid Duration overflow.
            if (current.compareTo(maxDelay.dividedBy(2)) >= 0) {
                return maxDelay;
            }
            current = current.multipliedBy(2);
        }

        return current.compareTo(maxDelay) > 0
                ? maxDelay
                : current;
    }
}
~~~

Definition here: `maxAttempts` **includes the initial attempt**. With `maxAttempts=3`, there can be **three calls but only two delays**. For example, `firstDelay=100ms` and `maxDelay=500ms` yields requested waits of **100ms, 200ms**. With more attempts, delays double up to the cap.

This policy intentionally **omits jitter** so boundary tests are deterministic. If production adds jitter, test the algorithm with an injected/seeded randomness source rather than comparing wall-clock milliseconds on CI.

### WaitStrategy: Boundary Replacing Wall-Clock Time

**`src/main/java/com/example/shop/shipping/internal/retry/WaitStrategy.java`**

~~~java
package com.example.shop.shipping.internal.retry;

import java.time.Duration;

@FunctionalInterface
public interface WaitStrategy {
    void waitFor(Duration delay) throws InterruptedException;
}
~~~

**`src/main/java/com/example/shop/shipping/internal/retry/ThreadWaitStrategy.java`**

~~~java
package com.example.shop.shipping.internal.retry;

import java.time.Duration;

public final class ThreadWaitStrategy implements WaitStrategy {

    @Override
    public void waitFor(Duration delay)
            throws InterruptedException {
        Thread.sleep(delay.toMillis());
    }
}
~~~

`ThreadWaitStrategy` is an **illustrative adapter for synchronous call-level retries**, not the best default in every Spring listener. For long backoffs or high throughput, **never hold a JPA transaction open while sleeping**; decouple scheduling from transactions using durable work items, `TaskScheduler`, or an appropriate queue. In particular, `@ApplicationModuleListener` typically runs in its own transaction: never place long production backoffs inside that handler transaction just because unit tests use this code.

### RetryExecutor: Retrying Only Classified Failures

**`src/main/java/com/example/shop/shipping/internal/retry/RetryExecutor.java`**

~~~java
package com.example.shop.shipping.internal.retry;

import java.util.Objects;
import java.util.function.Supplier;

public final class RetryExecutor {

    private final RetryPolicy policy;
    private final WaitStrategy waitStrategy;

    public RetryExecutor(
            RetryPolicy policy,
            WaitStrategy waitStrategy) {
        this.policy = Objects.requireNonNull(policy);
        this.waitStrategy = Objects.requireNonNull(waitStrategy);
    }

    public <T> T run(Supplier<T> operation) {
        Objects.requireNonNull(operation);

        for (int attempt = 1; ; attempt++) {
            try {
                return operation.get();
            } catch (TransientGatewayFailure failure) {
                if (attempt >= policy.maxAttempts()) {
                    // Preserve final failure; do not sleep after last attempt.
                    throw failure;
                }

                try {
                    waitStrategy.waitFor(policy.delayAfter(attempt));
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new RetryInterruptedFailure(
                            "Retry interrupted after attempt "
                                    + attempt,
                            interrupted);
                }
            }
            // IllegalArgumentException, auth/permanent failures,
            // Errors... are not caught for retry.
        }
    }

    public static final class TransientGatewayFailure
            extends RuntimeException {
        public TransientGatewayFailure(String message) {
            super(message);
        }
    }

    public static final class RetryInterruptedFailure
            extends RuntimeException {
        public RetryInterruptedFailure(
                String message,
                Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

Failure classification is a **business decision**: timeouts, rate limits/503s may be transient; invalid credentials or invalid payloads normally should not retry indefinitely. Catch only `TransientGatewayFailure`, never every `RuntimeException`. Retries after dropped connections can encounter cases where the remote system processed the request yet the response was lost; an **idempotency key equal to `orderId`** is required to prevent duplicate labels.

### Boundaries to Keep in Mind

- `Thread.sleep(Duration.toMillis())` truncates sub-millisecond parts; for nanosecond policies, use higher-precision implementations or a scheduler. The examples assume millisecond delays.
- Synchronous retry executors occupy a thread while waiting; for minute-scale delays, use asynchronous/durable scheduling rather than blocking a thread.
- The retry executor does not manage Spring transactions, define a retry registry, or guarantee exactly-once delivery.
- Each `run` call has its own budget. If a handler replays multiple times, enforce workflow-level caps/recovery policies and idempotency.

## 4. JUnit 5 Thoroughly Testing Retry Behavior Without Sleeping

**`src/test/java/com/example/shop/shipping/internal/retry/RetryExecutorTest.java`**

~~~java
package com.example.shop.shipping.internal.retry;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;

import com.example.shop.shipping.internal.retry.RetryExecutor.RetryInterruptedFailure;
import com.example.shop.shipping.internal.retry.RetryExecutor.TransientGatewayFailure;

class RetryExecutorTest {

    private static final RetryPolicy POLICY = new RetryPolicy(
            3,
            Duration.ofMillis(100),
            Duration.ofMillis(500));

    @Test
    void transient_twice_then_success_without_real_wait() {
        var waits = new ArrayList<Duration>();
        var calls = new AtomicInteger();

        var retry = new RetryExecutor(
                POLICY,
                waits::add); // Return value of List.add is ignored.

        String result = retry.run(() -> {
            if (calls.incrementAndGet() <= 2) {
                throw new TransientGatewayFailure("503");
            }
            return "LABEL-OK";
        });

        assertThat(result).isEqualTo("LABEL-OK");
        assertThat(calls.get()).isEqualTo(3);
        assertThat(waits).containsExactly(
                Duration.ofMillis(100),
                Duration.ofMillis(200));
    }

    @Test
    void exhaustion_throws_on_third_call_without_third_delay() {
        List<Duration> waits = new ArrayList<>();
        AtomicInteger calls = new AtomicInteger();

        var retry = new RetryExecutor(POLICY, waits::add);

        assertThatThrownBy(() -> retry.run(() -> {
            calls.incrementAndGet();
            throw new TransientGatewayFailure("503");
        })).isInstanceOf(TransientGatewayFailure.class)
          .hasMessage("503");

        assertThat(calls.get()).isEqualTo(3);
        assertThat(waits).containsExactly(
                Duration.ofMillis(100),
                Duration.ofMillis(200));
    }

    @Test
    void permanent_failure_is_not_retried() {
        var waits = new ArrayList<Duration>();
        var calls = new AtomicInteger();

        var retry = new RetryExecutor(POLICY, waits::add);

        assertThatThrownBy(() -> retry.run(() -> {
            calls.incrementAndGet();
            throw new IllegalArgumentException("invalid payload");
        })).isInstanceOf(IllegalArgumentException.class);

        assertThat(calls.get()).isEqualTo(1);
        assertThat(waits).isEmpty();
    }

    @Test
    void backoff_is_capped_without_wall_clock_assertion() {
        var policy = new RetryPolicy(
                5,
                Duration.ofMillis(100),
                Duration.ofMillis(250));

        assertThat(policy.delayAfter(1))
                .isEqualTo(Duration.ofMillis(100));
        assertThat(policy.delayAfter(2))
                .isEqualTo(Duration.ofMillis(200));
        assertThat(policy.delayAfter(3))
                .isEqualTo(Duration.ofMillis(250));
        assertThat(policy.delayAfter(4))
                .isEqualTo(Duration.ofMillis(250));

        assertThatThrownBy(() -> policy.delayAfter(5))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

**Important note:** `waits::add` is a method reference for a `void`-returning functional interface; Java allows discarding `List.add`'s boolean return in this context. For extra clarity, write `delay -> { waits.add(delay); }`.

### Why Is This Test Fast Without Losing Evidence?

Because it asserts **how long the policy asked to wait**, not **how long a thread was physically paused**. These checks distinguish:

- Exactly 3 calls when failing twice and succeeding on the third.
- Exactly 2 delays, with no extra delay after success or exhaustion.
- Permanent errors not retried.
- Exponential backoff cap enforced.

**Do not write `assertThat(System.nanoTime() - start).isLessThan(...)` to prove the algorithm.** Measuring wall-clock execution suffers from CI noise; the proper measurement here is the sequence emitted by the policy.

### Testing Interruption Separately Without Polluting Other Tests

A fake `WaitStrategy` can throw `InterruptedException`. `RetryExecutor` must restore the interrupt flag and throw `RetryInterruptedFailure`. Because this sets the interrupt flag on the executing thread, **run it inside a test-owned worker thread** so the JUnit thread is not left interrupted. Pseudocode:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();

try {
    Future<Boolean> f = pool.submit(() -> {
        var retry = new RetryExecutor(
                POLICY,
                delay -> {
                    throw new InterruptedException("cancel");
                });

        try {
            retry.run(() -> {
                throw new TransientGatewayFailure("503");
            });
            return false;
        } catch (RetryInterruptedFailure expected) {
            return Thread.currentThread().isInterrupted();
        }
    });

    assertThat(f.get(2, TimeUnit.SECONDS)).isTrue();
} finally {
    pool.shutdownNow();
    assertThat(pool.awaitTermination(
            2, TimeUnit.SECONDS)).isTrue();
}
~~~

Requires Java concurrency, JUnit, and AssertJ imports. This test verifies interruption handling policy only, not a long-running retry timer.

## 5. Testing Time via Virtual Scheduling Instead of Real Clocks

`WaitStrategy` helps when **call-level retries are synchronous**. When production uses delayed tasks (recommended for long backoffs), tests should substitute the clock/scheduler rather than **making production workers sleep for minutes to test a state transition**.

### State Machine Model with Injected Time

~~~text
PENDING (attempts=0)
   -> RUNNING (attempts=1)
   -> Transient error
   -> RETRY_WAIT (attempts=1, nextAttemptAt = now + 100ms)
   -> Clock advances 100ms (virtual)
   -> RUNNING (attempts=2)
   -> Transient error
   -> RETRY_WAIT (attempts=2, nextAttemptAt = now + 200ms)
   -> Clock advances 200ms (virtual)
   -> RUNNING (attempts=3)
   -> Success -> READY
~~~

Components to separate:

| Component | Production | Test |
| --- | --- | --- |
| `Clock` | `Clock.systemUTC()` | `Clock.fixed(...)` or `Clock.offset(...)` |
| Delayed execution | `TaskScheduler` / durable queue | Manual scheduler / virtual-time driver |
| Backoff policy | Configured duration + jitter | Deterministic jitter/seed if used |
| Gateway | Real HTTP client | Scripted fake: 503, 503, OK |
| Work state | DB PENDING/RETRY_WAIT/READY/FAILED | Query state; assert version/attempt count |
| Event publication | Spring events + registry per config | Producer test + targeted integration |

### Sample Virtual-Time Assertion

~~~java
// Pseudocode: TestClock/TestScheduler/WorkDriver are
// project-designed abstractions, not built-in
// default Spring Modulith APIs.
var clock = new TestClock("2026-01-01T00:00:00Z");
var scheduler = new TestScheduler(clock);
var gateway = scriptedGateway(503, 503, "LABEL-OK");

var worker = new WorkDriver(clock, scheduler, gateway, policy);
worker.start(orderId);

assertThat(worker.attempts(orderId)).isEqualTo(1);
assertThat(worker.nextAttemptAt(orderId))
        .isEqualTo(clock.instant().plusMillis(100));

scheduler.advanceBy(Duration.ofMillis(100));
assertThat(worker.attempts(orderId)).isEqualTo(2);

scheduler.advanceBy(Duration.ofMillis(200));
assertThat(worker.status(orderId)).isEqualTo(READY);
assertThat(worker.attempts(orderId)).isEqualTo(3);
~~~

This is **test-design pseudocode** illustrating the mechanism, not runnable standalone copy-paste code. Core idea: verify **scheduled timestamps** and **state-transition order** without waiting a real 300ms in every test.

### Do Not Confuse Virtual-Time Mechanisms

- Injecting `java.time.Clock` **only** changes what time code reads as “now”. It **does not automatically make `Thread.sleep`, `TaskScheduler`, or Spring `@Scheduled` run faster**.
- Reactor virtual time (e.g., `StepVerifier.withVirtualTime`) only helps compatible pipelines with properly controlled schedulers; it does not control JUnit, JDBC, or Spring application events.
- When the production framework only offers real schedulers, test the backoff policy in pure Java and keep **one** targeted real scheduling smoke test rather than trying to “virtualize” the entire application.
- Avoid assertions like “the second retry must run within 100 ± 2 ms” on shared CI; use generous windows in smoke tests when timing SLAs truly exist, never to test core algorithm math.

## 6. Spring Modulith Design: Listener Receives Work, Worker Retries

Do not turn `@ApplicationModuleListener` into a place holding a JPA transaction open for seconds while calling `Thread.sleep` between remote calls:

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Anti-pattern if the listener's transaction spans long backoff:
    String labelRef = retry.run(
            () -> remoteGateway.issue(event.orderId()));
    receipts.save(new Receipt(event.orderId(), labelRef));
}
~~~

`@ApplicationModuleListener` in common Spring Modulith setups runs **after the producer transaction commits**, asynchronously, and in a new transaction. Sleeping on retries inside the listener holds connections/locks/T2 open longer than needed. Fake-wait tests will mask this cost unless production architecture is reviewed.

### Putting Three Responsibilities in the Right Places

~~~mermaid
sequenceDiagram
    participant O as orders T1
    participant L as shipping listener T2
    participant D as Work-item database
    participant S as Worker/Scheduler
    participant G as LabelGateway

    O->>O: publish OrderPlaced(id)
    O->>O: COMMIT T1
    O-->>L: @ApplicationModuleListener AFTER_COMMIT
    L->>D: create PENDING if absent
    L->>D: COMMIT T2
    Note over L,S: Event accepted; label not necessarily READY yet
    S->>D: claim PENDING job
    S->>G: issue(id, idempotencyKey)
    G-->>S: transient 503
    S->>S: schedule backoff / retry
    S->>G: issue(id, same key)
    G-->>S: LABEL-OK
    S->>D: short transaction mark READY
~~~

- **Event ingress:** Public `OrderPlaced` arrives at consumer `shipping`; the listener writes a `PENDING` work item. The listener does not need to retry the remote API immediately.
- **Retry orchestration:** A worker processes due items, applies section 3's `RetryPolicy`, and talks to the external gateway. For second/minute backoffs, the scheduler should store `nextAttemptAt` rather than holding threads/DB transactions asleep.
- **State persistence:** Another bean records `READY` or failure state in a **short transaction**, keyed by `orderId`. Never combine remote calls and DB updates into one long transaction.

### Illustrative Public API and Internal Ports

**`src/main/java/com/example/shop/orders/OrderPlaced.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
~~~

**`src/main/java/com/example/shop/shipping/LabelStatus.java`**

~~~java
package com.example.shop.shipping;

public enum LabelStatus {
    NOT_FOUND,
    PENDING,
    RETRY_WAIT,
    READY,
    FAILED
}
~~~

**`src/main/java/com/example/shop/shipping/LabelStatusQueries.java`**

~~~java
package com.example.shop.shipping;

import java.util.UUID;

public interface LabelStatusQueries {
    LabelStatus stateFor(UUID orderId);
}
~~~

**`src/main/java/com/example/shop/shipping/internal/LabelGateway.java`**

~~~java
package com.example.shop.shipping.internal;

import java.util.UUID;

public interface LabelGateway {
    String issue(UUID orderId, String idempotencyKey);
}
~~~

**`src/main/java/com/example/shop/shipping/internal/PendingLabelCommands.java`**

~~~java
package com.example.shop.shipping.internal;

import java.util.UUID;

public interface PendingLabelCommands {
    void createPendingIfAbsent(UUID orderId);
}
~~~

**`src/main/java/com/example/shop/shipping/internal/LabelStateWriter.java`**

~~~java
package com.example.shop.shipping.internal;

import java.util.UUID;

public interface LabelStateWriter {
    void markReady(UUID orderId, String labelReference);
}
~~~

These are **contract ports for the example**, requiring real JPA adapters and schemas. `createPendingIfAbsent` must tolerate duplicate delivery (unique keys, conditional insert/upsert), not merely `existsById` then `save` since two concurrent listeners could both observe absence.

### Short Listener Without Backoff

**`src/main/java/com/example/shop/shipping/internal/OrderPlacedListener.java`**

~~~java
package com.example.shop.shipping.internal;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

import com.example.shop.orders.OrderPlaced;

@Component
class OrderPlacedListener {

    private final PendingLabelCommands pending;

    OrderPlacedListener(PendingLabelCommands pending) {
        this.pending = pending;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        pending.createPendingIfAbsent(event.orderId());
    }
}
~~~

### Worker Without an Outer @Transactional Wrapping Remote Calls

**`src/main/java/com/example/shop/shipping/internal/LabelWorkProcessor.java`**

~~~java
package com.example.shop.shipping.internal;

import java.util.UUID;

import org.springframework.stereotype.Service;
import com.example.shop.shipping.internal.retry.RetryExecutor;

@Service
class LabelWorkProcessor {

    private final LabelGateway gateway;
    private final LabelStateWriter writer;
    private final RetryExecutor retries;

    LabelWorkProcessor(
            LabelGateway gateway,
            LabelStateWriter writer,
            RetryExecutor retries) {
        this.gateway = gateway;
        this.writer = writer;
        this.retries = retries;
    }

    // One worker processing pass; no long outer transaction.
    void process(UUID id) {
        String key = id.toString();

        String labelReference = retries.run(
                () -> gateway.issue(id, key));

        // Writer adapter implements short @Transactional,
        // persisting READY with unique orderId.
        writer.markReady(id, labelReference);
    }
}
~~~

**Limitation:** `LabelWorkProcessor.process` is not yet a durable scheduler. Production needs work-item claiming/reclaiming, `RETRY_WAIT` state, terminal `FAILED`, and crash handling. When `retries.run` throws after exhaustion, the caller/scheduler must record the outcome per policy. Synchronous short retries can handle transient 503s, yet never block a worker thread on long backoffs merely because this API accepts a `WaitStrategy`.

## 7. Fast Cross-Module Integration Test That Still Verifies DB Commit

A **focused integration test** keeps real Spring components (producer, event handoff, consumer listener, repository, transactions) while replacing two sources of unrelated cost/noise: **external providers** and **real-time backoff sleeps**.

Assumes the project has public `OrderCommands.place(customerId)` returning a `UUID`, plus implementations of `LabelStatusQueries`, `PendingLabelCommands`, `LabelStateWriter`, and `RetryExecutor` matching section 6's ports. The example below is an **integration skeleton to wire into a project**, not a standalone full application.

**`src/test/java/com/example/shop/shipping/internal/LabelRetryIntegrationTest.java`**

~~~java
package com.example.shop.shipping.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;

import com.example.shop.ShopApplication;
import com.example.shop.orders.OrderCommands;
import com.example.shop.shipping.LabelStatus;
import com.example.shop.shipping.LabelStatusQueries;
import com.example.shop.shipping.internal.retry.RetryExecutor;
import com.example.shop.shipping.internal.retry.RetryExecutor.TransientGatewayFailure;
import com.example.shop.shipping.internal.retry.RetryPolicy;

@SpringBootTest(
        classes = ShopApplication.class,
        webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(LabelRetryIntegrationTest.FakeConfig.class)
class LabelRetryIntegrationTest {

    @Autowired OrderCommands orders;
    @Autowired LabelStatusQueries labels;
    @Autowired LabelWorkProcessor worker;
    @Autowired ScriptedGateway gateway;

    @Test
    void transient_twice_then_ready_after_commit() {
        UUID id = orders.place("CUS-" + UUID.randomUUID());

        // @ApplicationModuleListener runs after T1 commit.
        // Await work item in T2; do not assert immediately.
        await()
                .atMost(Duration.ofSeconds(4))
                .pollInterval(Duration.ofMillis(50))
                .untilAsserted(() ->
                        assertThat(labels.stateFor(id))
                                .isEqualTo(LabelStatus.PENDING));

        // Drive one worker pass manually (no timer wait).
        worker.process(id);

        // READY recorded inside a short transaction.
        assertThat(labels.stateFor(id))
                .isEqualTo(LabelStatus.READY);
        assertThat(gateway.callsFor(id)).isEqualTo(3);
        assertThat(gateway.keysFor(id))
                .containsExactly(
                        id.toString(),
                        id.toString(),
                        id.toString());
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class FakeConfig {

        @Bean
        @Primary
        RetryExecutor zeroWaitRetryExecutor() {
            return new RetryExecutor(
                    new RetryPolicy(
                            3,
                            Duration.ofMillis(100),
                            Duration.ofMillis(500)),
                    ignoredDelay -> {
                        // Do not sleep real time in tests.
                    });
        }

        @Bean
        @Primary
        ScriptedGateway scriptedGateway() {
            return new ScriptedGateway();
        }
    }

    static final class ScriptedGateway implements LabelGateway {

        private final ConcurrentHashMap<UUID, AtomicInteger> counts =
                new ConcurrentHashMap<>();
        private final ConcurrentHashMap<
                UUID, ConcurrentLinkedQueue<String>> keys =
                new ConcurrentHashMap<>();

        @Override
        public String issue(UUID id, String idempotencyKey) {
            keys.computeIfAbsent(
                    id, ignored -> new ConcurrentLinkedQueue<>())
                    .add(idempotencyKey);

            int attempt = counts.computeIfAbsent(
                    id, ignored -> new AtomicInteger())
                    .incrementAndGet();

            if (attempt <= 2) {
                throw new TransientGatewayFailure("503");
            }
            return "LABEL-" + id;
        }

        int callsFor(UUID id) {
            var count = counts.get(id);
            return count == null ? 0 : count.get();
        }

        ConcurrentLinkedQueue<String> keysFor(UUID id) {
            return keys.getOrDefault(
                    id, new ConcurrentLinkedQueue<>());
        }
    }
}
~~~

### Where Is This Test Fast, and What Does It Not Prove?

- `FakeConfig` supplies a `RetryExecutor` using a **zero-wait strategy** while **preserving retry count and delay policy** (delay policy is already unit tested in section 4).
- `ScriptedGateway` deterministically throws transient failures on the first two attempts then succeeds; asserts **3 gateway calls** and the **same idempotency key** across all three attempts.
- `Awaitility` only waits for the after-commit event to create the `PENDING` work item. It does not sleep a fixed guessed duration.
- `worker.process(id)` is invoked directly, so the test **does not verify the production scheduler triggers on time automatically**. Add **one targeted scheduling smoke test** with controlled triggers/clocks for that.
- `labels.stateFor(id) == READY` should run a fresh query after the writer transaction commits; if the adapter writes asynchronously, switch to bounded Awaitility.
- `@Primary` replaces the right bean only if qualifiers or other bean resolution rules do not override it. Check actual dependency wiring.
- **Disable/freeze automatic schedulers** in the test profile or use a controlled scheduler so it does not claim `PENDING` before the test checks it. Never assume a property like `shipping.scheduler.enabled=false` exists unless defined in the project.

**Never put an outer `@Transactional` on the test method**: it can keep T1 uncommitted and suppress the `AFTER_COMMIT` listener. This test deliberately verifies publication → `PENDING` transaction, then worker → `READY` transaction.

### Comparing Three Decoupled Tests

| Test | Claim | How it stays fast |
| --- | --- | --- |
| Producer `@ApplicationModuleTest` with `PublishedEvents` | `OrderPlaced` has right ID/payload | Does not bootstrap consumer |
| Listener integration | T1 commit → one `PENDING` work item | Bounded Awaitility after commit |
| Worker retry integration | 503, 503, OK → one `READY`, 3 calls | Scripted gateway + zero wait |

**Never use `PublishedEvents` to conclude retries finished.** It only confirms the producer emitted the event; both label attempts and DB outcomes sit at different boundaries.

## 8. Event Publication Registry, Recovery, and Idempotency: Test the Right Layer

Spring Modulith includes an Event Publication Registry with persistence adapters; when a handler fails, the publication **may remain incomplete** depending on adapter/version/configuration, and can be resubmitted via supported mechanisms. That is **replaying a handler invocation**, distinct from call-level retries inside `RetryExecutor`.

### Registry Boundary in This Lesson's Design

`@ApplicationModuleListener` only writes `PENDING` and returns. The registry may record the publication **as processed by the listener**, while the external label is still not `READY`. Therefore:

- **Registry completed** proves the event was processed by the listener per registry semantics.
- **Work item PENDING** proves the request is durably recorded for the scheduler to process.
- **Label READY** proves label creation finished per business oracle.
- **Retry exhaustion** does not govern registry status if failure occurs in the worker **after the listener returned**.

### Do Not Wait Multi-Minute Maintenance Timers Inside JUnit

For recovery tests, use an **explicit resubmission trigger per the real API of your version**, rather than `Thread.sleep` for an entire production recovery interval.

~~~java
// Pseudocode: not standard API names across every
// Spring Modulith version. Requires real configured adapter/registry.
UUID id = publishAndForceListenerFailure();

assertThat(publications.pendingFor(id))
        .as("Failed listener publication is recoverable")
        .isTrue();

disableFailureInjection();

// Invoke supported resubmission mechanism instead of waiting for timer.
recovery.resubmitIncomplete();

await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            assertThat(workItems.existsFor(id)).isTrue();
            assertThat(publications.pendingFor(id)).isFalse();
        });
~~~

`pendingFor` and `resubmitIncomplete` above are **pseudocode interfaces**, not claimed to exist with those signatures in every Spring Modulith version. If an adapter lacks manual triggers, use a test profile with a short interval for **only** the recovery test, never across every unit test.

### One Retry Does Not Mean One External Effect

~~~text
Attempt 1: POST /labels key=orderId
           provider already created LABEL-42
           response lost -> local timeout

Attempt 2: POST /labels key=orderId
           provider returns LABEL-42 by idempotency key

Local DB: only one READY row (orderId)
~~~

In the fake provider, keep a map `idempotencyKey → labelRef`; when the same key is sent again, return the existing label. Assert **one external label** and **one DB row**. Asserting only `gateway.callsFor(id) == 2` does not prove no duplicate effect occurred.

### Reliability Bugs Easily Masked

| Symptom | Risk |
| --- | --- |
| Inner retry 3 times, outer registry replay 3 times | Up to 9 remote calls without cross-layer limits |
| T1 commits yet listener fails | Publication pending if tracked by adapter; needs recovery |
| Listener writes PENDING and returns | Registry completed while label still not READY |
| Worker fails after 2 attempts | Work item needs separate `RETRY_WAIT`/`FAILED` policy |
| Provider processed request yet client timed out | Needs idempotency key / reconciliation |
| Two workers claim same PENDING item | Needs atomic claim, unique constraints, concurrency tests |

Never claim exactly-once delivery from a single `READY` test. **Exactly-once business effects** must be protected by idempotency, unique keys, duplicate handling, and replay tests.

## 9. CI Budget: Many Non-Sleeping Tests, Few Real-Scheduler Tests

There is no “one standard timeout” for everything. Choose oracles and deadlines by layer:

| Group | Evidence | Reasonable wait cost |
| --- | --- | --- |
| Unit retry | Calls, delays, classification, exhaustion | Zero real sleep |
| Unit state machine | `PENDING`/`RETRY_WAIT`, `nextAttemptAt` | Virtual clock/scheduler |
| Module publication | Producer event accuracy | No consumer wait |
| Worker + DB integration | `READY`/`FAILED`/idempotency | Fake gateway, zero-wait |
| Cross-module IT | Post-commit listener and T2 visibility | Bounded Awaitility |
| Scheduler smoke | Right job triggered when due | Small test-profile delay |
| Registry/DB recovery | Persisted publication, restart/resubmit | Dedicated stage |
| E2E | Client observes terminal state | A few critical cases |

### When to Use Real Durations?

Only when the claim under proof is **integration with a real scheduler** or a latency target. Even then, never assert “executed at exactly 100 ms” on CI with scheduling jitter; use generous windows and log event/attempt timelines. The exponential backoff math is already unit-tested via history.

### Timeout Layers Do Not Substitute for Each Other

~~~text
per-call gateway timeout
    -> retry policy maxAttempts
    -> scheduled work item deadline
    -> Awaitility atMost for terminal business state
    -> JUnit @Timeout for test method
    -> CI job timeout
~~~

`Awaitility.atMost` **does not cancel workers** on expiration. When a test fails, preserve diagnostics: `orderId`, attempt count, failure classification, `nextAttemptAt`, last gateway error, DB state, registry state. Never delete `PENDING` publications or work items just to turn the suite green.

### Quality Gates Linking Architecture and Behavior

~~~mermaid
flowchart LR
    P["Pull request"] --> U["Retry unit + virtual time"]
    U --> A["ApplicationModules.verify"]
    A --> M["@ApplicationModuleTest publication"]
    M --> I["Fast worker & listener integration"]
    I --> S["Targeted scheduler smoke"]
    S --> G{"Required gates pass?"}
    G -- "Yes" --> OK["Merge/release policy"]
    G -- "No" --> FIX["Fix retry/timing/transaction"]
    I --> R["Registry recovery stage when needed"]
~~~

**Independent architecture test:**

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithBoundaryTest {

    @Test
    void modules_respect_public_apis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`shipping` imports public `orders.OrderPlaced`, without accessing `orders.internal.persistence`. `verify()` detects dependency cycles and access outside module APIs per config, **not** retry attempts. Keep both quality gates rather than replacing them with one large E2E test.

### Troubleshooting by Symptom

| Symptom | Possible cause | Right check |
| --- | --- | --- |
| Retry unit test takes seconds | Using production `Thread.sleep` | Fake `WaitStrategy` |
| 3 calls yet 3 delays | Waiting even after last attempt | Assert history has exactly 2 durations |
| 400 still retries | Catch clause too broad | Permanent-failure test |
| 503 calls only once | Wrong retry config/proxy/classifier | Count attempts, bean wiring |
| Wrong backoff cap | Multiplication overflow / bad cap check | Policy unit test |
| `Clock.fixed` yet scheduler still waits real time | Clock does not virtualize scheduler | Controlled scheduler / manual advance |
| Producer `PublishedEvents` green, label not READY | Listener/worker out of scope | Cross-module IT |
| Label READY yet registry pending | Replay differs from call-level outcome | Separate registry state |
| Registry completed yet label PENDING | Listener only writes work item | Expected boundary; test worker |
| `PENDING` test flaky | Real scheduler claims too fast | Pause scheduler in test |
| Test times out after Spring event | Outer `@Transactional` rolls back T1 | Let producer commit for real |
| CI fails only in parallel | Shared fake/data/UUID collisions | Test-scoped state, correlation IDs |
| Provider creates two labels | Missing idempotency key | Fake provider/history, unique DB key |

## 10. Practice Exercises and Checklist

### Focused Practice Exercises

1. **Transient + success:** Script 503, 503, OK. Assert exactly 3 calls and delay list `[100ms, 200ms]` without sleeping in the test.
2. **Exhaustion:** Script permanent 503s; assert final exception and no wait after the third attempt.
3. **Permanent failure:** Script invalid payload / misconfigured 401; assert 1 call, 0 delays.
4. **Policy cap:** Use 5 attempts with 250 ms cap; assert delay sequence `[100ms, 200ms, 250ms, 250ms]`.
5. **Virtual scheduler:** Use a fake clock + controlled due-job driver; verify `nextAttemptAt` and state transitions. Do not assume `Clock.fixed` drives timers on its own.
6. **Listener and transactions:** Commit `OrderPlaced`, await one `PENDING` work item with Awaitility, then drive the worker with a fake gateway; confirm `READY` via public query.
7. **Duplicate events / idempotency:** Re-send the same event and simulate a lost response after the provider side effect; verify only one label reference and one DB row.
8. **Registry recovery:** Inject a listener failure, query pending publication, and trigger resubmission per your version's real API without waiting out maintenance intervals.
9. **CI:** Add retry unit, module publication, listener/worker integration, and scheduler smoke/recovery gates per risk. Measure suite duration before and after removing fixed sleeps.

### Pre-Merge Checklist

- [ ] `maxAttempts` is clearly defined as total calls **including the initial attempt**.
- [ ] Tests cover transient failure → success and exhausted outcomes.
- [ ] Tests cover permanent fail-fast, unexpected exceptions, and interruption.
- [ ] No delay after final attempt/success; wait counts asserted separately from call counts.
- [ ] Backoff/cap/jitter verified using deterministic data.
- [ ] Unit tests never wait on production `Thread.sleep`.
- [ ] Fake `Clock` is not mistaken for a virtual scheduler unless the scheduler is injected too.
- [ ] `@ApplicationModuleListener` never holds a transaction open across long backoffs.
- [ ] `PENDING` work item is created idempotently after T1 commits.
- [ ] Worker gateway retries and DB writer transactions have separate boundaries.
- [ ] Cross-module tests use bounded Awaitility, never fixed sleeps.
- [ ] Test profile controls schedulers to avoid racing with manual drivers.
- [ ] `PublishedEvents` is never confused with worker completion.
- [ ] Gateway-level, work-item-level, and registry-level retries are distinguished.
- [ ] Idempotency key remains invariant across all attempts and replays.
- [ ] External effects do not duplicate when responses are lost.
- [ ] Recovery tests use the exact real adapter/version/API without inventing APIs.
- [ ] Test data, fake counts, and retry queues are isolated across tests.
- [ ] A scheduler smoke test still exists even when most tests use virtual time.
- [ ] `ApplicationModules.verify()` and CI quality gates continue to run.
- [ ] Timeouts provide diagnostics on attempts, state, failures, and publications.

**Key takeaway:** Fast retry testing does not mean skipping backoff—it means **turning time into verifiable data** using `WaitStrategy`, fake clocks, or controlled schedulers. Use unit tests for attempt counts and failure classification, targeted integration for post-commit events and `READY` state, and a reliability suite for registry recovery and idempotency. That prevents Spring Modulith retry regressions **without slowing down the entire test suite**.

