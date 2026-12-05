# Determining Timeouts, Retries, and Observability Levels in Spring Modulith Testing

## 1. Lock Down Three Contracts Before Writing Tests

In an event-driven flow, **timeouts**, **retries**, and **observability** must be designed together. If you merely slap `andWaitAtMost(Duration.ofSeconds(30))` to "give CI enough time," a test may pass even though the listener retried uncontrollably, wrote duplicate rows, or passed from a leftover event. Conversely, too small a timeout makes a valid business flow fail due to connection pool warmup or worker startup on CI.

Consider the `payments` module emitting `PaymentCaptured` while `orders` records payment and may emit `OrderPaid`. A trustworthy check must answer **three distinct questions**:

1. **Timeout:** which operation must finish before which deadline? Is that deadline a connection timeout, a single remote call, the entire retry strategy, transaction commit, consumer processing, or total test runtime?
2. **Retry:** which errors are retried, who owns retrying, what is the maximum attempt count, which logical ID is reused, and what condition counts as finished?
3. **Observability:** what signals do tests or operators observe to distinguish *event not yet received*, *retrying*, *DB committed*, *registry still incomplete*, and *broker not yet acked*?

This lesson belongs to the **Choosing a Testing Strategy** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` track, where we verify architectural boundaries with `ApplicationModules` and module dependency rules; use `@ApplicationModuleTest` for events, databases, and integration; and place appropriate checks into **CI quality gates** against bad dependencies and regressions.

### 1.1. Defining testable contracts

| Concrete requirement | Illustrative value, not a universal standard | Evidence the test must collect |
| --- | --- | --- |
| A single gateway call must not hang forever | 700 ms/attempt deadline | Real client configured and enforcing deadline, or fake clock/scheduler for policy tests |
| Retry on transient failures | Max 3 attempts, two 150 ms backoffs | Attempt count, identical idempotency key, terminal outcome |
| Never retry permanent business failures | Declined / malformed request | Exactly one attempt; business state does not turn `PAID` |
| Order transitions state | Wait up to 6 s in the illustrative test env | Public query by exact `orderId/eventId` post-commit |
| Unprocessed errors | Must not report PASS merely because published | Terminal failure / incomplete publication / DLQ per contract |
| Failure diagnostics | Event ID, order ID, listener, attempt, outcome | Correlated logs/traces; counters/timers without leaking sensitive IDs |

Numbers used throughout this lesson are **illustrative budget examples**, not recommendations to set every system to 700 ms or 6 s.

**Decision rule:** every timeout must bind to a boundary and every retry must have an owner. Observability must reveal *which boundary* expired and *which attempt* completed; otherwise raising timeouts only hides bugs deeper.

## 2. Splitting Timeouts Across Layers and Calculating Sound Budgets

A single test may traverse: Spring command → remote adapter → transaction → Spring event listener → database/registry → eventual-state assertion. Each step has a distinct deadline and consequence.

| Tier | Whose timeout/budget is it? | What to do upon expiration? |
| --- | --- | --- |
| **Connect timeout** | HTTP client, JDBC driver, broker client | Report connection failure; do not conclude the business request was declined |
| **Request/response timeout** | External adapter | Distinguish server rejection from **unknown outcome** when client receives no response |
| **Single attempt** | Caller/gateway policy | Stop attempt within limit; capture outcome/error type |
| **Total retries** | Policy owner | Never retry infinitely; return terminal outcome / reconcile |
| **DB lock/statement/transaction** | Persistence adapter and database | Understand rollback/commit and deadlocks; inspect real state |
| **Listener/consumer completion** | Receiving module | Mark post-commit state; ack/registry completion may be a separate milestone |
| **Test await** | JUnit/`Scenario`/Awaitility | Time out with last observed state, event IDs, and attempt count |
| **CI job** | Pipeline and runner | Fail job/report on overrun, collect diagnostics; never treat aborted tests as PASS |

### 2.1. A simple budget calculation

Suppose the gateway policy allows **up to 3 attempts**, each bounded at 700 ms, with two 150 ms backoffs between attempts:

```text
Worst-case gateway budget (illustrative):
  3 x 700 ms + 2 x 150 ms = 2,400 ms

DB commit and publication bookkeeping:    <= 600 ms
Dispatch, scheduling, and CI headroom:    <= 400 ms

Total before observer sees state: ~3,400 ms

Test await 6,000 ms:
  leaves headroom while still catching infinite hangs.
```

Design expression:

\[
T_{\text{test-await}} >
\sum_{i=1}^{N} T_{\text{attempt},i}
+ \sum_{i=1}^{N-1} T_{\text{backoff},i}
+ T_{\text{commit}}
+ T_{\text{dispatch}}
+ T_{\text{poll-margin}}
\]

This is a **conservative budget**, not proof that latency is always below the sum above. Pool wait times, thread queues, broker rebalances, or resource contention must be included if present on the execution path. If the caller retries and the consumer/registry also retries **uncoordinated**, actual attempt counts can multiply well beyond `N`.

### 2.2. Avoid setting every timeout to "5 seconds across the board"

- An expired remote call does not mean the whole transaction rolled back cleanly.
- `Scenario.andWaitAtMost(...)` bounds **how long the test waits**, not HTTP/DB/broker timeouts inside the application.
- A test finishing when `state = PAID` does not guarantee the broker producer got acked or the registry publication was marked completed.
- CI job timeouts must exceed reasonable suite duration, without replacing per-operation timeouts.
- Timeouts must be reported with **boundary name, attempt index, and last observed state**, not just "timeout after 6s."

### 2.3. Timeout clocks differ from business clocks

Use `Clock.fixed(...)` to test domain deadlines (e.g., which `Instant` a payment expires at). For elapsed-time budgets, use the waiting library's monotonic mechanism or `System.nanoTime()`; never build polling timeouts on a frozen business clock.

```java
long startedAtNanos = System.nanoTime();

try {
    performOperation();
} finally {
    long elapsedNanos = System.nanoTime() - startedAtNanos;
    // Record elapsed into metrics/logging with explicit units.
}
```

`System.nanoTime()` is suited for measuring elapsed durations inside the JVM; never use its absolute value as a wall-clock timestamp or correlation ID.

## 3. Assigning Retry Owners, Error Types, and Idempotency

**Retrying is a stateful business/infrastructure responsibility**, not "catch any exception and call again." Retries appear in many layers: HTTP clients, use-case services, Spring listeners, the Event Publication Registry, Kafka/RabbitMQ consumers, retry topics/DLQs, and sometimes CI test plugins.

### 3.1. Classify errors first

| Scenario | Retryable? | Mandatory conditions |
| --- | --- | --- |
| Connection refused **before request is sent** | Usually yes, if dependency is briefly unavailable | Bounded backoff, no retry storm |
| HTTP 429/503 with retry-supporting contract | Conditional | Budget, `Retry-After` if present, idempotency |
| Gateway returns "card declined" | **Never** auto-retry | Terminal business outcome |
| Invalid payload, schema mismatch | **Never** auto-retry verbatim | Fix request/contract first |
| Read timeout after remote may have processed | **Unknown outcome**, do not blindly retry | Query status/reconcile or PSP-enforced idempotency key |
| DB deadlock/serialization conflict | Conditional | Retrying the **whole transaction** safely without repeating external charges |
| Listener throws transient error | Yes if listener retry policy permits | Idempotent business effects and clear retry ownership |
| Registry incomplete publication | Resubmittable per configuration | Do not mistake resubmission for exactly-once processing |

Never collapse all errors into one `TransientException`. In particular, **a response timeout after a charge call** can be an *unknown outcome*, not proof the PSP did not charge.

### 3.2. One retry owner per boundary

For example, if an HTTP adapter retries 3 times and the service also retries calling the adapter 3 times, a single business request can emit **up to 9 HTTP attempts** (plus broker redeliveries). Service unit tests that mock the adapter easily miss this multiplication.

Pick clear owners: the adapter handles transient HTTP errors per policy, the domain/service decides unknown outcomes or reconciliation, and the listener/registry guarantees idempotent redelivery once events are published. Document total cross-layer budgets rather than attempt counts in a single class.

### 3.3. Identity must remain stable when retrying the same logical request

```text
Logical payment: order O-7, idempotency key K-7

Attempt 1: send K-7 -> transient failure
Attempt 2: send K-7 -> success
Attempt 3: no need to send

Wrong: Attempt 2 generates a fresh key K-8; PSP may treat it as a new charge.
```

Likewise, replaying the same event must preserve the business **logical event ID** or idempotency key. Publication record IDs in the Event Publication Registry are a separate concept; one event can have multiple publications across listener targets.

## 4. Java/JUnit Example: Verifying Retry Policy Without Real Sleeps

To test **retry decisions** in isolation, abstract the network behind a `RemoteCaptureGateway` port. The demo below uses `RetryDelay` so tests assert backoffs without calling real `Thread.sleep(...)`. This is a **minimal educational policy model**, not advice to rewrite a production retry library; real systems may use Spring Retry, Resilience4j, or broker/registry mechanisms.

### 4.1. Illustrative policy Java types

All types below can sit in the same test/demo package as package-private types; real projects should split them by module ownership.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

record CaptureReceipt(String providerReference) {}

interface RemoteCaptureGateway {
    CaptureReceipt capture(
            UUID orderId,
            BigDecimal amount,
            String idempotencyKey);
}

interface RetryDelay {
    void beforeAttempt(int nextAttempt, Duration backoff);
}

final class TemporaryGatewayUnavailable extends RuntimeException {
    TemporaryGatewayUnavailable(String message) {
        super(message);
    }
}

final class PaymentDeclined extends RuntimeException {
    PaymentDeclined(String message) {
        super(message);
    }
}

final class RetryingCaptureGateway {

    private final RemoteCaptureGateway remote;
    private final RetryDelay delay;
    private final int maxAttempts;
    private final Duration backoff;

    RetryingCaptureGateway(
            RemoteCaptureGateway remote,
            RetryDelay delay,
            int maxAttempts,
            Duration backoff) {

        if (maxAttempts < 1 || backoff.isNegative()) {
            throw new IllegalArgumentException("Invalid retry policy");
        }
        this.remote = remote;
        this.delay = delay;
        this.maxAttempts = maxAttempts;
        this.backoff = backoff;
    }

    CaptureReceipt capture(
            UUID orderId,
            BigDecimal amount,
            String key) {

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                // Same logical key across every attempt.
                return remote.capture(orderId, amount, key);
            } catch (TemporaryGatewayUnavailable failure) {
                if (attempt == maxAttempts) {
                    throw failure;
                }
                delay.beforeAttempt(attempt + 1, backoff);
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
```

`PaymentDeclined` and any error other than `TemporaryGatewayUnavailable` are **not caught**, so they are never retried. `maxAttempts` counts **including the initial attempt**, not "retry count." The code intentionally omits timeouts with **unknown outcomes**: those need dedicated PSP contracts and reconciliation rather than being blindly turned into `TemporaryGatewayUnavailable`.

### 4.2. JUnit + Mockito: transient, permanent, and exhausted budget

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RetryingCaptureGatewayTests {

    @Mock RemoteCaptureGateway remote;
    @Mock RetryDelay delay;

    RetryingCaptureGateway policy;

    @BeforeEach
    void setUp() {
        policy = new RetryingCaptureGateway(
                remote, delay, 3, Duration.ofMillis(150));
    }

    @Test
    void retriesTransientOnceWithSameBusinessKey() {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");
        String key = "capture-" + UUID.randomUUID();

        when(remote.capture(orderId, amount, key))
                .thenThrow(new TemporaryGatewayUnavailable("503"))
                .thenReturn(new CaptureReceipt("psp-accepted"));

        CaptureReceipt actual = policy.capture(orderId, amount, key);

        assertThat(actual.providerReference()).isEqualTo("psp-accepted");
        verify(remote, times(2)).capture(orderId, amount, key);
        verify(delay).beforeAttempt(2, Duration.ofMillis(150));
        verifyNoMoreInteractions(delay);
    }

    @Test
    void neverRetriesPermanentDecline() {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");
        String key = "capture-" + UUID.randomUUID();

        when(remote.capture(orderId, amount, key))
                .thenThrow(new PaymentDeclined("declined"));

        assertThatThrownBy(() ->
                policy.capture(orderId, amount, key))
                .isInstanceOf(PaymentDeclined.class);

        verify(remote, times(1)).capture(orderId, amount, key);
        verifyNoInteractions(delay);
    }

    @Test
    void failsAfterExactlyThreeAttempts() {
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");
        String key = "capture-" + UUID.randomUUID();

        when(remote.capture(orderId, amount, key))
                .thenThrow(new TemporaryGatewayUnavailable("unavailable"));

        assertThatThrownBy(() ->
                policy.capture(orderId, amount, key))
                .isInstanceOf(TemporaryGatewayUnavailable.class);

        verify(remote, times(3)).capture(orderId, amount, key);
        verify(delay).beforeAttempt(2, Duration.ofMillis(150));
        verify(delay).beforeAttempt(3, Duration.ofMillis(150));
        verifyNoMoreInteractions(delay);
    }
}
```

**Evidence upon PASS:** the policy retries the right error class, the right number of attempts, with **the same key**, and adds no backoff after the final attempt. The test is deterministic because `RetryDelay` is mocked, independent of CI runner speed.

**Not yet proven:** that the real HTTP client respects connect/read deadlines, the real PSP enforces idempotency, DB commits succeed, or brokers retry properly. Those contracts require separate adapter/transport integration tests.

### 4.3. Do not test backoffs by measuring thread milliseconds

If a policy uses jitter, verify **formulas/bounds** using a seeded or local random source rather than asserting `Thread.sleep(150)` took **exactly** 150 ms. CI timers and schedulers exhibit jitter and contention. When using a production retry library, test configuration/policy through its adapter API rather than relying on non-contract implementation details.

## 5. `@ApplicationModuleTest`: Waiting for an ID-Matched Event/State with Bounded Timeouts

At the Spring Modulith tier, the most important timeout is typically **how long to wait for state after an async event**. Tests must keep real listeners and query adapters; if mocked, `Scenario` merely verifies mock-fabricated data.

Example where `orders` consumes the public contract `payments.events.PaymentCaptured`.

### 5.1. Events/read models are application APIs, not Modulith types

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID eventId,
        UUID orderId,
        String transactionId,
        BigDecimal amount) {}
```

```java
// File: com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentView(
        UUID orderId,
        String status,
        UUID processedEventId,
        String transactionId,
        BigDecimal amount) {

    public boolean paidBy(
            UUID eventId,
            String expectedTransactionId,
            BigDecimal expectedAmount) {

        return "PAID".equals(status)
                && eventId.equals(processedEventId)
                && expectedTransactionId.equals(transactionId)
                && amount != null
                && amount.compareTo(expectedAmount) == 0;
    }
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentView> paymentOf(UUID orderId);
}
```

```java
// Test-support interface for the orders module.
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

interface OrderFixture {
    UUID awaitingPaymentAndCommit(BigDecimal amount);
}
```

These types require matching application/test infrastructure implementations, schemas, and listeners. `awaitingPaymentAndCommit(...)` must produce **committed** data, not merely `saveAndFlush(...)` inside an open transaction.

### 5.2. Module test with anti-false-PASS assertions

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import com.example.shop.payments.events.PaymentCaptured;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentEventCompletionTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries queries;

    @Test
    void commitsOnlyTheExpectedEventWithinBoundedWait(
            Scenario scenario) {

        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId = fixture.awaitingPaymentAndCommit(amount);
        UUID eventId = UUID.randomUUID();
        String key = "capture-" + eventId;

        OrderPaymentView before =
                queries.paymentOf(orderId).orElseThrow();

        assertThat(before.status()).isEqualTo("AWAITING_PAYMENT");
        assertThat(before.processedEventId()).isNull();

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, key, amount))
                .andWaitAtMost(Duration.ofSeconds(6))
                .forStateChange(
                        () -> queries.paymentOf(orderId),
                        result -> result.filter(view ->
                                view.paidBy(eventId, key, amount))
                                .isPresent())
                .andVerify(result -> {
                    OrderPaymentView paid = result.orElseThrow();

                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.processedEventId())
                            .isEqualTo(eventId);
                    assertThat(paid.transactionId()).isEqualTo(key);
                    assertThat(paid.amount())
                            .isEqualByComparingTo(amount);
                });
    }
}
```

Here `andWaitAtMost(6s)` is **the assertion's budget**, not the listener's retry/timeout config. The predicate reads public state by `orderId` and matches `eventId`/idempotency key; it cannot pass from a `PAID` order left by another test.

**Limitations to state explicitly:**

- `Scenario.publish(...)` emits a **Spring application event**, not automatically Kafka/RabbitMQ.
- If the listener is `@TransactionalEventListener(phase = AFTER_COMMIT)`, the publisher path needs a **genuinely committing** transaction; if a test-managed transaction rolls back or publishes without a matching transaction, the listener may not run. Use a committing command/fixture publisher per contract or configure the listener accordingly.
- `OrderQueries` must read fresh committed state; if its JPA persistence context holds a stale entity, retry polling sees a stale snapshot.
- Reaching `PAID` does not prove audit/outbox/broker ack or Event Publication Registry completion finished; those require separate oracles.

### 5.3. Never treat timeout as the sole business criterion

When a test times out, you should know **what the last read saw**, which event ID is pending, and whether the listener started. A timeout alone does not distinguish among:

1. Event never dispatched.
2. Publishing transaction never committed.
3. Listener failing/retrying.
4. Listener committed, yet reader holds a stale snapshot.
5. Listener finished primary state, yet downstream side effects haven't finished.
6. DB connection pool/lock contention or thread pool backlog.

Observability in section 7 distinguishes those cases; do not blindly raise 6 s to 60 s.

## 6. Testing Consumer Replay/Retry: Wait for the **Second Attempt**, Not Old State

For event-driven applications, delivery must generally be **tolerant of redelivery**. Tests should check at least two questions:

- Are transient errors retried per policy without dropping events?
- When the same logical event is processed **a second time**, are duplicate receipt/inventory/ledger side effects prevented?

### 6.1. Why checking `PAID` twice is wrong

```java
publisher.publishEvent(event);
await().until(() -> queries.paymentOf(orderId)
        .filter(view -> "PAID".equals(view.status()))
        .isPresent());

publisher.publishEvent(event);

// Wrong: PAID already exists from attempt 1, so this can PASS immediately
// before attempt 2 is ever processed by the consumer.
await().until(() -> queries.paymentOf(orderId)
        .filter(view -> "PAID".equals(view.status()))
        .isPresent());
```

An idempotency test must wait for **the signal that attempt 2 completed**, and only then assert side-effect counts.

### 6.2. JUnit skeleton with a test probe and real committing publisher

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;

class PaymentRedeliveryIT {

    // Types implemented by test/application:
    CommittedPaymentEventPublisher publisher;
    AttemptCompletionProbe attempts;
    PaymentReceiptQueries receipts;
    OrderFixture fixture;

    @Test
    void sameLogicalEventNeverCreatesTwoReceipts() {
        UUID orderId = fixture.awaitingPaymentAndCommit();
        UUID eventId = UUID.randomUUID();
        String key = "capture-" + eventId;

        PaymentCaptured event =
                new PaymentCaptured(eventId, orderId, key, amount);

        // Use test/app API publishing inside a committed transaction.
        publisher.publishAndCommit(event);

        await().atMost(Duration.ofSeconds(6))
                .untilAsserted(() ->
                        assertThat(attempts.completed(eventId))
                                .isGreaterThanOrEqualTo(1));

        publisher.publishAndCommit(event); // Keep the same logical event ID.

        await().atMost(Duration.ofSeconds(6))
                .untilAsserted(() ->
                        assertThat(attempts.completed(eventId))
                                .isGreaterThanOrEqualTo(2));

        assertThat(receipts.countCommittedByTransaction(key))
                .isEqualTo(1);
    }
}
```

This is an **integration test skeleton**, not drop-in code runnable in any project: `CommittedPaymentEventPublisher`, `AttemptCompletionProbe`, `PaymentReceiptQueries`, `fixture`, `amount`, and `PaymentCaptured` must be implemented/imported per application. The probe must record **completed attempts after the right terminal milestone**, not merely "listener method entered." If the probe records before commit, count 2 does not prove side effects persisted; still query committed state after completion.

### 6.3. Testing failure → recovery separately via Event Publication Registry

Spring Modulith's Event Publication Registry tracks publication state per listener target and supports reprocessing incomplete publications **depending on provider and configuration**. Never assume the framework automatically executes three retries with the same delay as section 4.

Proper verification scenario:

1. Use database/registry storage **isolated** from other tests.
2. Create event `E1` and a listener target with an intentional transient fault; publish in a valid transaction.
3. Confirm application behavior has not finished and publication `E1 + target` is recorded as incomplete via the appropriate provider/API.
4. Trigger/await the resubmission mechanism **actually configured in the application**; never invent retry API names.
5. Await terminal recovery/attempt and the business state for that exact `E1`.
6. Assert zero duplicate side effects; distinguish whether completed rows are retained or deleted per provider retention settings.
7. Safely stop retry workers / test-owned resources, then clean up the test's registry namespace.

**Never wipe the whole publication registry in `@AfterEach`** while workers from other tests may still be running. One logical event can spawn multiple publications across listener targets; never equate `eventId` with the publication row's primary key.

## 7. Determining Observability Levels: Every State Needs Its Own Signal

Good observability does not mean logging every poll iteration. The goal is **distinguishing states that otherwise look identical to the test**.

### 7.1. Minimal flow signal table

| Milestone | Structured log | Useful metrics | Trace/span | Which test oracle verifies it? |
| --- | --- | --- | --- | --- |
| Command received | `orderId`, `correlationId` | Requests by result | Command span | Public API outcome |
| Event published | `eventId`, event type, module | Events published count | Producer span/link | `PublishedEvents` |
| Registry publication created | Event ID, target ID, publication status | Incomplete count per target | Registry span (if instrumented) | Provider-aware registry query |
| Listener attempt started | `eventId`, listener, attempt no. | Attempts counter | Consumer span | Attempt probe |
| Transient failure/backoff | Error class, attempt, next eligible time | Retry counter, backoff histogram | Error status | Retry policy / recovery test |
| DB transaction committed | `orderId`, event ID, state | Commit latency | DB span | Public query for fresh committed state |
| Broker ack/offset commit | Topic/queue, consumer group, event ID | Ack/retry/DLQ metrics | Transport span | Broker integration test |
| Terminal outcome | Completed/exhausted/dead-letter/reconcile | Outcomes counter, latency histogram | Final span status | State + completion/registry oracle |

Not every system already has every span/metric in the table. **Choose observability depth by risk:** policy unit tests need only inputs/attempt counts; after-commit module tests need event/state/attempt signals; broker recovery needs ack/offset/DLQ and durable registry visibility.

### 7.2. Correlation must cross every boundary

Three IDs must never be conflated:

- **Aggregate ID** (`orderId`): the affected business entity.
- **Logical event/request ID** (`eventId` or `idempotencyKey`): identifies retries/redeliveries of the same logical work.
- **Trace/span ID**: links observability activities; may vary across deliveries/processes and is not a business uniqueness key.

An example log record:

```json
{
  "module": "orders",
  "listener": "PaymentCapturedListener",
  "eventId": "E-73",
  "orderId": "O-26",
  "attempt": 2,
  "outcome": "RETRYABLE_FAILURE",
  "errorType": "DatabaseTemporarilyUnavailable",
  "durationMs": 183,
  "traceId": "example-trace-id"
}
```

This is an **illustrative log payload**, not captured output. In real applications, use structured logging/MDC or equivalent context propagation; remember to clear `ThreadLocal/MDC` inside `finally` on executor workers so correlation never leaks from test A to B.

### 7.3. Metrics must never use `eventId` as a label

A counter/histogram tagged with `eventId`, `orderId`, or `transactionId` suffers unbounded cardinality, inflating memory/storage costs and breaking operations. Use low-cardinality labels instead:

- `module=orders`, `listener=payment-captured`.
- `outcome=completed|retryable|permanent|exhausted`.
- `dependency=payment-gateway|postgres|broker`.

Keep specific IDs inside access-controlled **logs/traces**, never in metric labels; never log sensitive payloads or real payment credentials.

### 7.4. JUnit verifying instrumented metrics independently

Example of a small metrics wrapper with Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;

final class ListenerAttemptMetrics {

    private final MeterRegistry registry;

    ListenerAttemptMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void recorded(String outcome) {
        registry.counter(
                "modulith.listener.attempts",
                "listener", "payment-captured",
                "outcome", outcome)
                .increment();
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class ListenerAttemptMetricsTests {

    @Test
    void recordsOutcomesWithoutHighCardinalityLabels() {
        try (var registry = new SimpleMeterRegistry()) {
            var metrics = new ListenerAttemptMetrics(registry);

            metrics.recorded("retryable");
            metrics.recorded("completed");

            double retryable = registry
                    .get("modulith.listener.attempts")
                    .tag("listener", "payment-captured")
                    .tag("outcome", "retryable")
                    .counter().count();

            double completed = registry
                    .get("modulith.listener.attempts")
                    .tag("listener", "payment-captured")
                    .tag("outcome", "completed")
                    .counter().count();

            assertThat(retryable).isEqualTo(1.0);
            assertThat(completed).isEqualTo(1.0);
        }
    }
}
```

This test checks **the metrics wrapper**, without proving the real listener invokes the wrapper or trace context propagates over a broker. For integration tests, instrument the real listener using an isolated test registry/probe; avoid asserting global counters on a Spring singleton shared by other tests.

## 8. Testing Failure Paths: Timeouts and Negative Assertions Need Terminal Signals

A failure-path test should never be written like:

```java
publisher.publishEvent(event);
assertThat(queries.paymentOf(orderId)).isEmpty();
// Wrong: listener may simply not have run or committed yet.
```

To assert "no side effect after a permanent failure," first await **the terminal state** of that attempt: e.g., `REJECTED`, a completed failure event, a DLQ entry, or a completion probe matching that event ID. Only then assert zero duplicate receipts / no `PAID` state.

### 8.1. Testing timeout mechanics independently of domain logic

JUnit and Awaitility support testing deadlines with different semantics. Example of a test **deliberately triggering a wait timeout** without keeping a permanently failing test in the suite:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicBoolean;

import org.awaitility.core.ConditionTimeoutException;
import org.junit.jupiter.api.Test;

class BoundedWaitContractTests {

    @Test
    void reportsTimeoutIfConditionNeverBecomesTrue() {
        var finished = new AtomicBoolean(false);

        assertThatThrownBy(() ->
                await()
                    .pollInterval(Duration.ofMillis(20))
                    .atMost(Duration.ofMillis(300))
                    .untilTrue(finished))
                .isInstanceOf(ConditionTimeoutException.class);
    }
}
```

**Evidence:** the test harness uses bounded waiting and produces an identifiable failure type. It **does not** prove the business listener handles timeouts properly. To test the listener, run a fault-injection/timeout test with its own event ID and await the listener/registry terminal outcome as shown below.

### 8.2. `assertTimeout` and `assertTimeoutPreemptively` differ

- JUnit's `assertTimeout(...)` **does not interrupt** the executable on expiration; it checks elapsed duration after the executable finishes.
- `assertTimeoutPreemptively(...)` runs the executable on **a different thread** to abort at the timeout. In Spring integration tests using **thread-bound test-managed transactions**, that thread may execute outside the test transaction and commit unwanted data.
- For event/DB tests, prefer bounded waiting APIs like `Scenario.andWaitAtMost(...)` or Awaitility paired with real app timeouts and owned cleanup, rather than relying on preemptive timeouts to "kill" an entire test.

A test-level timeout **does not automatically roll back** remote charges, sent broker messages, committed listener transactions, or persisted registry publications.

### 8.3. After a timeout, account for still-running workers

When `Scenario` or Awaitility expires, an async listener may still be executing. If teardown immediately runs `TRUNCATE` on shared tables or purges shared queues, subsequent tests suffer data races from the lingering worker. A solid failure-path harness must:

1. Log correlation/event ID, attempt count, and last observed state.
2. Stop new stimuli / test-owned observers per lifecycle.
3. Wait for bounded quiescence if completion APIs exist.
4. If worker termination cannot be confirmed, **isolate the test namespace/container**, report cleanup failure, and never wipe shared resources blindly.
5. Clean up owned DB/registry/broker resources only after a safe checkpoint.

## 9. Selecting Integration Evidence and CI Quality Gates for Timeouts/Retries

A Mockito policy test as in section 4 suffices for retry decision logic, yet **is insufficient for transport/transaction semantics**. Add complementary tests wherever real risk lies.

| Goal | Test type to use | Oracle | Needs real dependencies? |
| --- | --- | --- | --- |
| Max attempts, retryable/permanent errors, unchanged key | Unit policy test | Mockito call counts + terminal exception | No |
| HTTP connect/read deadlines, 429/503 statuses, idempotency headers | Adapter contract test with stub server | Request/response mapping, deadline config | Real HTTP client; stub server usually suffices |
| Application event listener updates order | `@ApplicationModuleTest` + `Scenario` | Public state for exact event ID post-commit | Spring context and SUT storage; not necessarily a broker |
| Database locks/deadlocks/statement timeouts | PostgreSQL integration | Transaction outcome, uniqueness/invariants | Real DB engine when semantics matter |
| Registry incomplete → resubmission → completion | Spring Modulith integration with real provider | Publication per event/target + business state | Real registry storage/provider |
| RabbitMQ ack/requeue/DLQ | Broker integration | Queue + ack/terminal state with correlation | RabbitMQ container if real transport needed |
| Kafka consumer groups/offsets/retry topics | Broker integration | Group/offset, payload, DLQ/retry | Kafka container if broker semantics needed |
| Trace/span context across executors/brokers | Instrumented integration | Context propagation, span relationships | May need real executor/broker paths |
| Verifying module graph | `ApplicationModules.of(...).verify()` | Rules/cycles/named interfaces | No Docker needed |

### 9.1. Do not confuse Spring events with broker delivery

Spring Modulith's `Scenario.publish(...)` and `PublishedEvents` verify **Spring application events** inside the test context. They do not prove Kafka topics/partitions/offsets or RabbitMQ queues/acks. If the production flow uses an outbox/broker bridge, write adapter/broker integration tests for that segment.

For the registry, one event can spawn multiple publications across targets; tests should observe **event ID + target** and states based on configured provider/retention. Never rely on a global `countIncomplete()` when the database holds publications from other tests.

### 9.2. Architecture verification remains an independent gate

A timeout fix might accidentally make `orders` import `payments.internal.PaymentRepository` to poll status, breaking boundaries even while integration tests stay green. Expose event contracts via named interfaces and verify the graph:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void keepsDependenciesWithinDeclaredContracts() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the illustrative application class. `ApplicationModules.verify()` protects dependency rules; it **does not** verify retry timings or listener commits.

### 9.3. Recommended CI pipeline

1. **Architecture + policy unit tests:** fast, Docker-free; catch bad error classification / max attempts.
2. **Module event tests:** `@ApplicationModuleTest`, bounded waits, and event-specific state assertions.
3. **Adapter contract tests:** HTTP timeouts, idempotency headers, and status mapping against stub servers.
4. **Persistence/registry tests:** real DB when transactions, constraints, or recovery are central.
5. **Broker retry tests:** Kafka/RabbitMQ transport, acks/requeues/DLQs only where needed.
6. **Failure injection:** transient→success, permanent→no retry, exhausted→terminal, redelivery→idempotent.
7. **Observability gate:** every failure carries error code, correlation, and attempt/terminal signals; metric labels control cardinality.
8. **Isolation gate:** reruns and parallel checks on well-scoped subsets; timeouts never let stale workers/registries/queues pollute other tests.
9. **Never swallow flakiness:** CI test retries are for diagnosis only, never replacing root-cause fixes.
10. **When dependencies are missing:** report integration `NOT_RUN`/`FAILED` explicitly; never turn "Docker unavailable" into test PASS evidence.

### 9.4. Timeout reports must contain actionable information

```text
test: PaymentEventCompletionTests.commitsOnlyTheExpectedEvent...
module: orders
eventId: E-73
orderId: O-26
testAwaitBudget: 6s
lastObservedState: AWAITING_PAYMENT
listenerStarted: true
completedAttempts: 1
lastAttemptOutcome: RETRYABLE_FAILURE
registryStatusForTarget: INCOMPLETE
brokerAck: NOT_APPLICABLE (Spring in-process event)
dbTransactionOutcome: UNKNOWN
cleanupQuiescent: NOT_CONFIRMED
classification: listener/retry path needs investigation
```

This is an **illustrative output template**, not real run data. If a signal is missing, record **UNKNOWN** rather than guessing "listener failed" from the timeout alone. Never log tokens, secrets, or real payment payloads.

## 10. Review Checklist, Verification Exercises, and References

### 10.1. Timeout, retry, and observability checklist

- [ ] Does every timeout have a clear **owner/boundary**: connect, request, attempt, retry, listener, test await, CI?
- [ ] Is the test await budget derived from reasonable attempt/backoff/commit/dispatch timings rather than picked arbitrarily?
- [ ] Are application timeouts configured separately without confusing `andWaitAtMost` for HTTP/DB timeouts?
- [ ] Are **permanent failures**, **retryable transients**, and **unknown outcomes** clearly distinguished?
- [ ] Does max attempts include the first attempt, with defined terminal behavior on exhaustion?
- [ ] Are backoff/jitter bounded, without uncontrolled multi-layer retry multiplication?
- [ ] Do retries of the same logical request preserve the idempotency key / event ID?
- [ ] After a second redelivery, does the test await **attempt 2 completed** before asserting zero duplicate side effects?
- [ ] Does `Scenario` filter by exact `orderId`, `eventId`, transaction key, and business amount?
- [ ] Do fixtures/publishers commit for real when listeners require `AFTER_COMMIT`?
- [ ] Do readers fetch fresh committed state instead of asserting on cached JPA entities?
- [ ] Do tests avoid treating `PublishedEvents` as proof of consumer commit or broker ack?
- [ ] Are registry failures/recoveries tested per provider, event ID, and listener target?
- [ ] Do logs include correlation IDs/attempt/outcome without leaking secrets?
- [ ] Do metric tags maintain low cardinality without using event/order IDs as labels?
- [ ] Are async worker quiescence and cleanup handled safely upon timeout?
- [ ] Are dedicated adapter/broker/Testcontainers tests present when real protocol behavior must be proven?
- [ ] Does CI distinguish `FAIL`, `UNKNOWN`, and `NOT_RUN`, without masking flakiness behind retries?
- [ ] Does `ApplicationModules.verify()` still block unauthorized cross-module dependencies?

### 10.2. Exercises A–I

**Exercise A — Budget calculation:** with 3 attempts × 700 ms, 2 backoffs × 150 ms, 600 ms DB, and 400 ms scheduling, compute the upper estimate. Explain why waiting 6 s in tests provides headroom yet is not a production SLA.

**Exercise B — Transient policy:** run `RetryingCaptureGatewayTests`, swap the first transient failure for permanent `PaymentDeclined`. Verify zero backoffs and exactly one attempt.

**Exercise C — Exhausted attempts:** make remote always throw `TemporaryGatewayUnavailable`. The test must receive the terminal exception after 3 attempts with exactly 2 backoffs.

**Exercise D — Unknown payment outcome:** simulate a response timeout after the request may have reached the PSP. Discuss why retrying with a fresh key risks double charging and when reconciliation is required instead of retrying.

**Exercise E — Module state:** implement `PaymentEventCompletionTests`, intentionally change `processedEventId` in the listener to another ID. The predicate must time out rather than passing merely on `PAID`.

**Exercise F — After-commit:** write an `@TransactionalEventListener(AFTER_COMMIT)` listener, publish inside a rolled-back transaction, then publish via a real committing command. Compare completed-attempt signals and state queries.

**Exercise G — Redelivery idempotency:** send the same logical event twice, using an attempt-completion probe to ensure the second attempt finished. Assert receipt count equals 1 without accepting "order already `PAID` from first run" as proof.

**Exercise H — Registry/broker:** cause an incomplete publication in isolated registry storage tests and trigger resubmission per configuration. With Kafka/RabbitMQ, run a **separate** transport ack/DLQ check rather than inferring from Spring event tests.

**Exercise I — Observability + CI:** add low-cardinality attempt outcome metrics, structured logs keyed by event ID, and a timeout report showing last observed state. Disable the listener: the test must FAIL diagnostically rather than just printing "timeout after 6 s." Keep the architecture test running without Docker.

### 10.3. Quick self-check

1. **Does a `Scenario` waiting 6 s guarantee the HTTP client times out after 6 s?** No. The two budgets live at different boundaries.
2. **Should a gateway returning permanent decline be retried because CI is sometimes slow?** No. Retries follow the error contract, not red tests.
3. **Does a response timeout after charging prove the PSP didn't charge?** No. That may be an unknown outcome requiring idempotency/reconciliation.
4. **Does an order being `PAID` prove a second redelivery attempt finished?** No; await the completion signal of attempt 2.
5. **Does a passing `PublishedEvents` check prove registry completion or Kafka ack?** No; each is a separate oracle.
6. **Why not use `eventId` as a metric label?** Because high cardinality causes severe operational/storage cost; keep IDs in logs/traces.
7. **Should `assertTimeoutPreemptively` be used with Spring test-managed transactions?** Use extreme caution: the executable runs on another thread, so the transaction context may not propagate.
8. **What is needed to claim "the timeout is a listener bug"?** Evidence of listener start/attempt outcomes plus transaction/reader status, not merely a polling timeout.

### 10.4. References

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, `PublishedEvents`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): Event Publication Registry, listeners, and resubmission.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and dependency rules.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and `AFTER_COMMIT`.
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): thread-bound test transactions.
- [JUnit 5 User Guide — Assertions](https://junit.org/junit5/docs/current/user-guide/#writing-tests-assertions): `assertTimeout` and `assertTimeoutPreemptively`.
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage): bounded asynchronous assertions.
- [Mockito — JUnit Jupiter](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/index.html): stubbing and verification.
- [Micrometer — Documentation](https://docs.micrometer.io/micrometer/reference/): counters, timers, tags, and instrumentation.
- [Micrometer Observation — Documentation](https://docs.micrometer.io/micrometer/reference/observation.html): observations, spans, and context.
- [Testcontainers for Java](https://java.testcontainers.org/): database/broker integration tests.
- [Java SE — System.nanoTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()): elapsed-time measurement.

**Strategy takeaway:** timeouts only have value when you know **which boundary is being awaited**; retries are only safe when you know **error types, ownership, and idempotency**; observability only suffices when you can link **event → attempt → commit/ack → terminal outcome**. Unit policy tests verify retry decisions, module tests verify eventual state, and integration tests prove the transaction/transport semantics that mocks cannot replace.
