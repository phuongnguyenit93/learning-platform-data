# Designing Repeatable Tests in Spring Modulith

## 1. Verification Standard: Same Test, Multiple Runs, Same Conclusion

A `PaymentCapturedScenarioTests` test passes on the first run yet FAILS on the second run due to a duplicate `transactionId`, or PASSES immediately on the second run because the order was already `PAID` before publishing the event. In both cases, the result is **untrustworthy**.

The standard for this lesson:

> Every run creates its own preconditions, sends its own stimulus, observes the right committed post-conditions, and leaves behind no state that alters the next run's conclusion.

UUIDs, infrastructure timestamps, or async scheduling order do not need to be identical across runs. What must remain stable are **business contracts, invariants, and how the test verifies them**.

This lesson belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit's goal is verifying Spring Modulith architectural boundaries with `ApplicationModules` and dependency rules, testing `@ApplicationModuleTest` with events, databases, and integrations, and placing those checks in a CI quality gate to prevent invalid dependencies and regressions.

Distinguish these immediately:

| Action | Meaning | Do Not Infer |
| --- | --- | --- |
| **Repeating a JUnit test** | Re-running an independent scenario with its own fixture | Does not mean resending the same logical event ID |
| **Rerunning a test task/build** | Re-launching the same test in a fresh JVM/CI run | Does not mean external DBs/brokers are clean |
| **Retrying a test on FAIL** | Re-running a failing test to diagnose or mask flakiness | A passing retry does not prove the earlier run was right |
| **Event replay / redelivery** | Redelivering **the same logical event** to a consumer | Not the same as creating a fresh event per test repetition |

With repeated tests, always ask: **if the current run's event were not processed, could the test still pass on data from the previous run?** If yes, the test oracle is not strong enough.

## 2. Five Conditions for Every Run

| Milestone | Required Condition | How to Prove |
| --- | --- | --- |
| **Fresh baseline** | Aggregate belongs to the current run, starting state is valid | Fresh `orderId`, `AWAITING_PAYMENT`, `processedEventId == null` |
| **Distinct stimulus** | Event and transaction key do not collide with other runs | Record `eventId`, `transactionId` of this run |
| **Right outcome** | Consumer processed the exact logical event | Query by `orderId`, matching `eventId`, transaction, and amount |
| **Strong completion** | Side effects slated for cleanup are no longer writing | Visible commit, corresponding completion/ack/registry target |
| **Safe release** | Next run is unaffected by this run's data/resources | Owner-scoped cleanup or dedicated environment/schema |

A test checking only outcomes often passes falsely. A test checking baseline and outcome without handling completion/release can pass before the old run's listener, retry worker, or broker observer finishes.

### 2.1. Do Not Equate Deterministic Inputs with Hardcoded Fixed IDs

You can keep amounts, `Clock`, and business rules identical across every run. However, **identities** of independent orders, events, and transactions must differ when sharing a database/broker.

```java
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
String transactionId = "CAPTURE-" + eventId;
```

UUIDs can differ across runs while conclusions remain deterministic: tests always use **the exact IDs just created** for fixtures, events, and assertions. Never rely on `orderId == 1` or `eventId` matching yesterday's value.

## 3. Anti-Pattern: Sharing One ID Across Repetitions

Deliberately broken example:

```java
import java.util.UUID;
import org.junit.jupiter.api.RepeatedTest;

class BrokenRepeatabilityTests {

    private static final UUID ORDER_ID =
            UUID.fromString("00000000-0000-0000-0000-000000000001");

    @RepeatedTest(3)
    void createsOrderWithSharedId() {
        repository.save(new Order(ORDER_ID, "AWAITING_PAYMENT"));
        // Subsequent runs may hit unique constraints,
        // overwrite rows, or read stale PAID status.
    }
}
```

`Order` and `repository` are illustrative application-implemented components. If the first run commits the row without cleanup, the second run fails on a unique key. If the repository upserts, the bug can even be masked.

Fix:

```java
@RepeatedTest(3)
void createsFreshOrder() {
    UUID orderId = UUID.randomUUID();
    fixture.createAndCommit(orderId);

    assertThat(queries.findById(orderId)).isPresent();

    // Resource scope owns teardown for that exact ID.
}
```

**Switching to fresh IDs only resolves key collisions.** You must still ensure baselines are verified, queries return state for that exact ID, and data/workers from prior runs do not pollute.

### 3.1. Never Derive Unique IDs from a Frozen Clock

```java
String id = "ORDER-" + clock.instant().toEpochMilli();
```

If the business clock uses `Clock.fixed(...)`, every run generates the exact same ID. Even with a live clock, two calls can fall in the same millisecond. Keep timestamps as metadata and use an ID generator with an appropriate uniqueness contract.

## 4. JUnit `@RepeatedTest`: A Runnable Java Example

JUnit Jupiter provides `@RepeatedTest(n)` along with `RepetitionInfo`. By default Jupiter creates a new test instance per `PER_METHOD`, yet this **does not reset** Spring contexts, databases, static fields, or external brokers.

The self-contained unit test below repeats 32 times with independently seeded inputs per repetition:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.SplittableRandom;

import org.junit.jupiter.api.RepeatedTest;
import org.junit.jupiter.api.RepetitionInfo;
import org.junit.jupiter.api.Test;

class PaymentDeadlineRepeatabilityTests {

    private static final Instant DEADLINE =
            Instant.parse("2026-11-26T10:00:00Z");

    record PaymentDeadlinePolicy(Clock clock) {
        boolean expired(Instant deadline) {
            return clock.instant().isAfter(deadline);
        }
    }

    @RepeatedTest(
            value = 32,
            name = "deadline check {currentRepetition}/{totalRepetitions}")
    void checksGeneratedOffset(RepetitionInfo repetition) {
        long seed = 20261126L + repetition.getCurrentRepetition();

        // Each invocation gets a fresh PRNG; never consumes a static Random.
        var random = new SplittableRandom(seed);
        long deltaMillis = random.nextLong(-1000, 1001);
        Clock clock = Clock.fixed(
                DEADLINE.plusMillis(deltaMillis),
                ZoneOffset.UTC);

        boolean actual =
                new PaymentDeadlinePolicy(clock).expired(DEADLINE);

        assertThat(actual)
                .as("repetition=%s seed=%s delta=%s",
                        repetition.getCurrentRepetition(),
                        seed, deltaMillis)
                .isEqualTo(deltaMillis > 0);
    }

    @Test
    void exactlyAtDeadlineIsNotExpired() {
        var policy = new PaymentDeadlinePolicy(
                Clock.fixed(DEADLINE, ZoneOffset.UTC));

        assertThat(policy.expired(DEADLINE)).isFalse();
    }
}
```

Repeatability guarantees:

- No repetition consumes random state from an earlier repetition.
- Failing seeds and inputs can be logged and replayed.
- The business clock is independent of when CI executes.
- The exact deadline boundary is tested explicitly, rather than hoping randomness hits 0.
- No Spring context or DB is needed to verify domain policy.

A 32-repetition test **is not** full property-based testing, does not shrink failures automatically, and does not cover every worker interleaving. It verifies repeatable single-invocation design, not absence of races across the whole system.

### 4.1. Can Repetitions Run Concurrently?

When JUnit parallel execution is enabled with matching policy, multiple invocations can run concurrently. Initially run repetitions **sequentially** to catch state leaks, then test concurrently as a separate isolation check. Never use a `static int currentRepetition` to count runs, as it both holds mutable state and races.

## 5. Scoping Fixtures to Each Invocation

A common mistake:

```java
static UUID sharedOrderId;

@BeforeAll
static void seedOnceForTheWholeClass() {
    sharedOrderId = fixture.createOrderAndCommit();
}
```

An order already `PAID` in run 1 no longer has the `AWAITING_PAYMENT` baseline for run 2. If you want to test a multi-step workflow on one order, write **one deliberate multi-phase scenario**, rather than calling it a repeated independent test.

Instead, use a handle managing **each case**:

```java
// Project-defined test-support API.
import java.math.BigDecimal;
import java.util.UUID;

interface RepeatableOrderCase extends AutoCloseable {

    UUID orderId();

    void createAwaitingPaymentAndCommit(BigDecimal amount);

    void trackEvent(UUID eventId);

    // Quiescence + cleanup of case-owned data or failure reporting.
    @Override
    void close();
}

interface RepeatableOrderCaseFactory {
    RepeatableOrderCase openCase();
}
```

A proper implementation must:

1. Assign a fresh `orderId` when opening the case and record ownership before any side effects.
2. If setup fails after creating partial resources, roll back or clean up owned parts.
3. Commit the fixture before listeners in other threads/transactions read it.
4. Record `eventId` before publishing so it knows which callbacks to await.
5. Clean up by ID or destroy an isolated namespace; never run `deleteAll()` on a shared DB.
6. Never stop Spring-context-managed production listeners/executors.
7. If worker quiescence cannot be confirmed, fail teardown and quarantine lingering resources rather than deleting recklessly.

`RepeatableOrderCase` **is not built into Spring Modulith**. It is an illustrative test-support API showing how to encapsulate ownership. The benefit of `AutoCloseable` is that Java still calls `close()` when assertions inside `try-with-resources` throw normal exceptions. That alone does not prove deletion committed or workers stopped; the implementation must enforce it.

## 6. `@ApplicationModuleTest` Example Repeated 25 Times Without False Passes

Suppose `payments` publishes `PaymentCaptured`, while `orders` handles it and updates status. The public types below are **APIs of the example application**, not generated by Spring Modulith; each public type must live in its own Java file.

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
// File: com/example/shop/orders/PaymentStatus.java
package com.example.shop.orders;

public enum PaymentStatus {
    AWAITING_PAYMENT, PAID, REJECTED
}
```

```java
// File: com/example/shop/orders/OrderPaymentView.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentView(
        UUID orderId,
        PaymentStatus status,
        UUID lastEventId,
        String transactionId,
        BigDecimal capturedAmount) {

    public boolean paidFor(
            UUID expectedEvent,
            String expectedTransaction,
            BigDecimal expectedAmount) {

        return status == PaymentStatus.PAID
                && expectedEvent.equals(lastEventId)
                && expectedTransaction.equals(transactionId)
                && capturedAmount != null
                && capturedAmount.compareTo(expectedAmount) == 0;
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

Repeated test:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import com.example.shop.payments.events.PaymentCaptured;

import org.junit.jupiter.api.RepeatedTest;
import org.junit.jupiter.api.RepetitionInfo;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentCaptureRepeatabilityTests {

    @Autowired RepeatableOrderCaseFactory cases;
    @Autowired OrderQueries queries;

    @RepeatedTest(25)
    void eachRepetitionHasItsOwnPayment(
            Scenario scenario, RepetitionInfo repetition) {

        BigDecimal amount = new BigDecimal("125000.00");

        try (RepeatableOrderCase current = cases.openCase()) {
            UUID orderId = current.orderId();
            current.createAwaitingPaymentAndCommit(amount);

            OrderPaymentView baseline =
                    queries.paymentOf(orderId).orElseThrow();
            assertThat(baseline.status())
                    .as("baseline repetition %s",
                            repetition.getCurrentRepetition())
                    .isEqualTo(PaymentStatus.AWAITING_PAYMENT);
            assertThat(baseline.lastEventId()).isNull();

            UUID eventId = UUID.randomUUID();
            String transactionId = "TX-" + eventId;
            current.trackEvent(eventId);

            scenario.publish(new PaymentCaptured(
                            eventId, orderId, transactionId, amount))
                    .andWaitAtMost(Duration.ofSeconds(8))
                    .forStateChange(
                            () -> queries.paymentOf(orderId),
                            state -> state.filter(view ->
                                    view.paidFor(
                                            eventId, transactionId, amount))
                                    .isPresent())
                    .andVerify(state -> {
                        OrderPaymentView paid = state.orElseThrow();

                        assertThat(paid.orderId()).isEqualTo(orderId);
                        assertThat(paid.status())
                                .isEqualTo(PaymentStatus.PAID);
                        assertThat(paid.lastEventId())
                                .isEqualTo(eventId);
                        assertThat(paid.transactionId())
                                .isEqualTo(transactionId);
                        assertThat(paid.capturedAmount())
                                .isEqualByComparingTo(amount);
                    });
        }
    }
}
```

### 6.1. Implementation Assumptions That Must Be Verified

- `RepeatableOrderCaseFactory` is a test bean registered in the context creating a fresh scope per invocation.
- The fixture genuinely commits the `AWAITING_PAYMENT` row before returning. `saveAndFlush(...)` in an uncommitted transaction is insufficient.
- The `orders` listener is bootstrapped inside the module test scope, consumes the right event contract, and writes state in a valid transaction.
- `OrderQueries` reads **freshly committed** data; it does not return a JPA entity cached before the stimulus.
- With `@TransactionalEventListener(AFTER_COMMIT)`, the event-publishing transaction must commit per contract. Never assume every publish path satisfies this automatically.
- `RepeatableOrderCase.close()` waits for completion of work slated for cleanup; if quiescence cannot be proven, it must fail and quarantine the environment.
- The 8-second timeout is illustrative and should be tuned to real latency and test responsibility.

### 6.2. Why Does This Assertion Catch Data Reuse?

Each repetition generates its own `orderId` and `eventId`, verifies the baseline, and finishes only when state matches **the exact event ID, transaction ID, and amount**. If the listener fails to run on repetition 12, a `PAID` order from repetition 11 cannot satisfy repetition 12's predicate.

Conversely, an assertion:

```java
assertThat(orderRepository.findAll())
        .anyMatch(order -> order.getStatus() == PAID);
```

can pass because of an earlier repetition. When testing public module behavior, read through `OrderQueries` with the exact ID rather than importing another module's `internal` repository.

### 6.3. Repetition 26 and Beyond

`@RepeatedTest(25)` only runs 25 invocations inside one JUnit execution. When launching Gradle a second time, JVM static state disappears while databases/brokers remain. Tests must stay independent of auto-increments, pending registry publications, Kafka offsets, and external service state.

## 7. Repeating a Test Differs from Replaying a Logical Event

Distinguish identity clearly:

| Scenario | Aggregate | Logical Event | Expected Outcome |
| --- | --- | --- | --- |
| Repetition 1 | O1 | E1 | O1 processed for E1 |
| Repetition 2 | O2 | E2 | O2 independent of O1 |
| Second replay of E1 **inside repetition 1** | O1 | **Still E1** | No duplicate side effects created |
| New business event on the same aggregate | O1 | Fresh E3 | Follows state/domain contract |

An idempotency test can publish **the same E1** twice, yet must wait for **the second redelivery pass to finish** before asserting no extra receipt exists. Seeing `O1.status == PAID` already present from the first pass can pass before the second listener run finishes.

Intentional test skeleton:

```java
PaymentCaptured event = new PaymentCaptured(
        eventId, orderId, transactionId, amount);

publisher.publishEvent(event);
awaitBusinessCompletion(eventId);

publisher.publishEvent(event);
awaitDeliveryAttemptCompleted(eventId, 2);

assertThat(receipts.countByTransaction(transactionId)).isEqualTo(1);
```

`publisher`, `awaitBusinessCompletion`, `awaitDeliveryAttemptCompleted`, and `receipts` are application test-harness helpers. Do not infer that `Scenario` observing `PAID` the first time proves the second pass finished processing.

**Test-runner retry plugins do not test idempotency**: a test rerun typically creates a brand-new event ID, not redelivery of the same logical event.

## 8. Controlling Clocks, Randomness, and Configuration at the Right Scope

Inputs of a repeated test should be deterministic, without sharing a mutable singleton.

| Source | Risk Across Multiple Runs | How to Design |
| --- | --- | --- |
| Direct `Instant.now()` | Deadlines shift with CI/timezone | Inject `Clock` and fix time for test rules |
| `static Random(42)` | Later runs consume next numbers in the stream | Fresh generator instance per repetition, log seed |
| Adjustable clock singleton | Run 2 reads time mutated by run 1 | Immutable clock or separate scope/context |
| Global system property | Run 1 alters property, run 2 beans bind wrong | `@TestPropertySource`/`@ActiveProfiles` per class |
| Timestamp-based ID | Frozen clock generates duplicate IDs | ID generator with proper uniqueness contract |
| Static counter/mock recorder | Assertions count earlier runs too | Event-specific IDs, scoped recorders |

Example test clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class FixedBusinessClockConfiguration {

    @Bean
    @Primary
    Clock businessClock() {
        return Clock.fixed(
                Instant.parse("2026-11-26T10:00:00Z"),
                ZoneOffset.UTC);
    }
}
```

Import this configuration bean into tests when needed:

```java
@ApplicationModuleTest
@Import(FixedBusinessClockConfiguration.class)
class DeadlineModuleTests {
    // Tests time rules under a deterministic clock.
}
```

Verify that the service actually injects the created `Clock` bean. JPA auditing, SQL `CURRENT_TIMESTAMP`, Kafka timestamps, and schedulers can have their own time sources. Nor should a fixed business clock be used to measure polling timeouts if it never advances.

## 9. Transactions: Rollback Does Not Clean Up All Side Effects

A repeated DB test easily gets polluted when listeners/fixtures run transactions outside the test-managed transaction.

| State | Cleaned by Test Method Rollback? | Action on Rerun |
| --- | --- | --- |
| Entities written solely in test-managed tx and rolled back | Usually yes | Still check caches/async |
| Fixture committed via `REQUIRES_NEW` | No | Delete by ID in a committed transaction |
| `@Async` listener in its own transaction | No | Wait for completion, clean up after worker stops |
| `@TransactionalEventListener(AFTER_COMMIT)` | May not run if publisher rolls back | Publish in a committed transaction per contract |
| Persisted Event Publication Registry | Cannot assume yes | Provider-aware cleanup or separate schema |
| Sent broker messages | No | Dedicated queue/topic/group namespaces and lifecycles |

Example test fixture using `TransactionTemplate`:

```java
import java.util.UUID;

import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

final class OrderFixtureWriter {

    private final TransactionTemplate transactions;
    private final OrderRepository repository;

    OrderFixtureWriter(
            PlatformTransactionManager manager,
            OrderRepository repository) {
        this.transactions = new TransactionTemplate(manager);
        this.repository = repository;
    }

    void createAndCommit(UUID orderId) {
        transactions.executeWithoutResult(status ->
                repository.save(Order.awaitingPayment(orderId)));
    }
}
```

`OrderRepository`/`Order` are illustrative application code. With `TransactionTemplate`'s default `PROPAGATION_REQUIRED`, the callback **commits on its own only when no surrounding transaction exists**. If the test method already has an open test-managed transaction, the template joins that transaction and does not commit before returning. When listeners need to read baselines from other threads, define propagation explicitly rather than substituting `saveAndFlush(...)` for a commit.

### 9.1. Queries Can Also Cause Failure on Repetition N

A JPA entity loaded before the stimulus can hold stale state in the persistence context. `Scenario` suppliers should read fresh state via a public query API with an appropriate transaction/snapshot:

```java
// Do not poll on an entity cached before the stimulus:
Order cached = repository.findById(orderId).orElseThrow();
() -> cached.getStatus();

// Use a query API reading freshly committed state:
() -> queries.paymentOf(orderId);
```

If the query adapter uses a long-lived persistence context, merely calling the method again may not suffice. When `Scenario` times out even though the database actually updated, diagnose the reader's snapshot and transaction before increasing timeouts.

## 10. The Event Publication Registry Can "Outlive" Repetitions

Spring Modulith's Event Publication Registry can track publications to each listener target through a configured provider. An earlier failing repetition can leave an incomplete publication that gets resubmitted during a later repetition.

```text
Repetition 7:
  E7 -> listener fails
  Registry keeps publication E7 / orders target.

Repetition 8:
  E8 -> listener is processing
  Retry/resubmission worker concurrently picks up E7.
  Global event count / shared read model can become wrong.
```

Countermeasures:

1. Record the `eventId` and listener target belonging to each repetition.
2. Never assert total DB-wide incomplete publications when storage is shared.
3. When testing failure/recovery, keep the publication across phases **within the same scenario**.
4. Isolate the registry DB/schema for recovery tests whose resubmission scans everything.
5. Wait for exact event/target completion before cleanup.
6. Never `TRUNCATE` a shared registry in `@AfterEach`.
7. Never assume an event always produces one publication or that completed rows are stored/deleted identically across all providers.

`PublishedEvents` verifies producer publication; the Event Publication Registry verifies tracking/durability; public query APIs verify business state. One source does not replace evidence from another.

## 11. Kafka and RabbitMQ Do Not Restart Just Because Tests Rerun

An integration test may start in a fresh JVM while the broker still retains messages/offsets from the previous run.

### 11.1. Kafka

| Resource | Failure Mode on Rerun | Countermeasure |
| --- | --- | --- |
| Topic | Records from prior run remain | Dedicated topic/namespace per suite when needed |
| Consumer group | Offsets already committed; observer reads unexpectedly | Dedicated test group, right assignment/offsets |
| Retry/DLT | Old failed messages keep getting processed | Isolate retry topics, owner-scoped cleanup |
| Async producer | Send unfinished at teardown | Wait for send result/ack per contract |
| Message payload | Test reads another case's message | Filter by correlation/event ID |

`auto.offset.reset=earliest` does not reset a group that already holds valid committed offsets. An observer sharing **the same consumer group** as a business consumer can steal partitions; when observing outbound messages, use a dedicated group and wait for proper assignment before the stimulus.

### 11.2. RabbitMQ

Durable queues can retain unacked messages, and new consumers can receive redeliveries from an earlier test. Two observers on the same queue split messages per consumer semantics rather than each receiving a copy.

Provision dedicated queues for test observers/namespaces, track correlation IDs, and manage ack/nack/requeues and DLQs. Never purge a shared queue to "start clean" while other tests or old workers remain active.

### 11.3. Does Testcontainers Reduce State Leaks?

Yes, if ownership and lifecycles are clear. A PostgreSQL/Kafka/RabbitMQ container static per class **still retains data across repetitions in that class**. To test recovery or destructive topology changes, use a dedicated schema/container. Avoid having cached Spring contexts retain datasources/clients pointing to a container stopped after another class.

Do not spin up a new container per method just to mask JVM static/singleton state leaks. Run both **shared-context repetitions** and **fresh-environment reruns** to catch both classes of risks.

## 12. Spring Context Cache, Singleton Fakes, and Global Recorders

`@ApplicationModuleTest` can reuse a Spring `ApplicationContext` via the TestContext cache. Even without `static`, a mutable fake bean can still remember events from an earlier repetition.

```java
@Component
class RecordingNotificationPort implements NotificationPort {

    private final List<UUID> seen = new CopyOnWriteArrayList<>();

    @Override
    public void send(UUID eventId) {
        seen.add(eventId);
    }

    boolean saw(UUID eventId) {
        return seen.contains(eventId);
    }
}
```

`NotificationPort` is an example application port. `seen.size() == 1` only holds if the fake resets safely per scope; when contexts are reused, tests may observe 2, 3, or 25. Filtering by `eventId` helps, while still requiring entry cleanup after related callbacks finish.

Avoid these anti-patterns:

- Static dedup sets as business sources of truth; crashes/restarts or multiple JVMs yield different outcomes.
- Static PRNGs/clocks/counters mutated across tests.
- Static listeners/subscriptions retaining references to closed contexts.
- Re-stubbing/resetting a mock bean while another repetition is still using it.
- Calling `System.setProperty(...)` between methods expecting already-bound `@ConfigurationProperties` to update.
- Blanket `@DirtiesContext` just to cover up test fixture state.

`@DirtiesContext` only evicts the Spring context from the cache; it **does not automatically reset** static fields, database rows, the Event Publication Registry, or broker offsets. Match isolation to the actual resource.

## 13. When One Repetition FAILS, the Next Must Not Be Polluted

A good repeated test does not repeat only the happy path:

```text
Repetition 12:
  Commit order O12
  Publish event E12
  Scenario times out -> test FAILS
  Listener E12 is still working

Repetition 13:
  Commit O13, publish E13
  Retry of E12 runs concurrently and causes unrelated side effects.
```

When using `try-with-resources` to close case scope:

- `close()` must execute along normal assertion failure paths.
- Implementation must await/coordinate **the exact event IDs** and side effects being cleaned.
- Reaching `PAID` does not guarantee broker sends, audits, or registry completions finished.
- If quiescence cannot be confirmed, halt unsafe deletion, report failure, and isolate the environment.
- Never stop Spring-context production executors/listeners just to rescue one case.
- Never use `Thread.sleep(...)` as proof workers finished.
- Never swallow cleanup exceptions just because the primary assertion already FAILED.

**Limitation:** an abrupt JVM crash may skip `close()`/`@AfterEach`. For durable resources, maintain CI-managed job namespaces, TTL/janitors, or container lifecycles to reclaim leaked resources.

### 13.1. ID-Based Cleanup Instead of Global Deletes

```java
// Wrong when multiple tests share a database:
@AfterEach
void cleanup() {
    orderRepository.deleteAll();
}
```

If test A runs cleanup after an assertion FAILURE while B is running, A can delete B's order. The right approach is deleting **IDs owned by test A** inside a committed transaction only once A's work is quiescent, or tearing down A's dedicated schema/container.

## 14. Rerunning with Gradle to Avoid False Confidence from Up-To-Date Checks

`@RepeatedTest` repeats inside a single Jupiter execution. To detect state leaks across JVM/Gradle runs, execute the test task multiple times:

```bash
./gradlew test --tests "com.example.shop.orders.PaymentCaptureRepeatabilityTests" --rerun-tasks
./gradlew test --tests "com.example.shop.orders.PaymentCaptureRepeatabilityTests" --rerun-tasks
./gradlew test --tests "com.example.shop.orders.PaymentCaptureRepeatabilityTests" --rerun-tasks
```

These are illustrative commands only; this lesson **does not** run Gradle. `--rerun-tasks` prevents the task from being skipped as up-to-date. If the project defines a separate `integrationTest` task, target the exact task containing the test.

Test two distinct conditions:

- **Fresh infrastructure:** each Gradle run gets a fresh test DB/broker, proving clean initialization of fixtures and app config.
- **Intentionally shared test infrastructure:** multiple runs share a test DB/broker under strict ownership, exposing residue/registries/offsets; never point to production.

Never report "test ran 3 times and PASSED" if Gradle actually skipped 2 runs via build cache / up-to-date checks.

## 15. Repeatability Matrix to Run in CI

| Check | JVM/Context | DB/Broker | Bug Class Detected |
| --- | --- | --- | --- |
| Sequential `@RepeatedTest(25)` | Context may reuse | Kept in class | Mutable beans/statics, fixture reuse |
| Repeat same class in full suite | Context cached across classes | Shared | Cross-class pollution |
| Rerun Gradle with fresh container | Fresh JVM | Fresh | Deterministic startup/test contracts |
| Rerun Gradle with shared test DB | Fresh JVM | Intentionally shared | Durable residue, registries, offsets |
| JUnit random order, parallel OFF | May reuse | Shared | Polluter/victim order dependencies |
| JUnit parallel | Context/beans may be shared | Shared | Races, cleanup interference |
| Multiple Gradle forks / CI jobs | Independent JVMs | Possibly shared | Cross-process resource collisions |
| Fault injection then rerun | Per harness | Isolated | Post-error teardown/recovery |

A random-order seed does not freeze interleaving of async workers or brokers. A test passing 25 repetitions inside its own class can still FAIL when class A runs before it: that is **another order dependency** requiring randomized class ordering and polluter hunting.

### 15.1. How Should You Bound Repetition Counts?

There is no magic number. For pure unit logic, many repetitions are cheap, yet **boundary tests and property-based invariants** still provide higher value than endlessly raising counts. For module/broker tests, a few runs with proper fixtures/namespaces beat hundreds of runs hitting shared resources. For concurrency bugs, use explicit gates/latches and invariants rather than hoping "1,000 runs might hit the race."

## 16. Checking the Right Oracle Every Time

| Assertion | Trustworthy Repeatability? | Reason |
| --- | --- | --- |
| Query by `orderId` and `lastEventId == eventId` | Strong | Proves outcome of that exact run |
| Matching `transactionId` and `amount` | Strong | Binds to current business event |
| `receipt.countByTransaction(id) == 1` after completion | Strong for idempotency | Verifies no duplicate side effects |
| `PublishedEvents.ofType(...).matching(...orderId)` | Strong for producers | Does not replace consumer state |
| `findAll().anyMatch(PAID)` | Weak | Can read a previous run's row |
| `events.size() > 0` | Weak | Singleton recorder holds stale events |
| `orderId == 1` | Weak | Depends on DB sequences |
| `Kafka offset == 0` | Weak | Depends on topic/group history |
| `Instant.now() == savedTimestamp` | Weak | Clock, precision, and scheduling drift |
| `Thread.sleep(500); assertReady()` | Weak | Does not guarantee commit/handler completion |

Use `Scenario.andWaitAtMost(...).forStateChange(...).andVerify(...)` to await outcomes for the exact event. Still, if a listener publishes downstream events after reaching `PAID`, tearing down downstream resources needs **a separate completion signal** rather than inferring it mechanically from business state.

## 17. Never Break Architectural Boundaries for Fast Setup/Cleanup

Suppose `orders` receives an event contract from `payments.events` via a named interface:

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

An `orders` test must not import `payments.internal.PaymentRepository` just to reset payment rows before each repetition. Use public APIs respecting ownership, fixtures inside the owning module, or integration-test infrastructure authorized to manage DBs/schemas in test scope.

Structural verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesDeclaredDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an example Spring Boot application class. `ApplicationModules.verify()` catches invalid dependencies; it **does not** automatically catch state leaks. Nor does a PASSING repeated test legitimize boundary-violating dependencies. Both architecture and behavioral tests belong in the `SPRING_MODULITH_VERIFICATION_TESTING` CI quality gate.

## 18. If Repetition N FAILS: What Evidence to Collect?

| Symptom | Suspect Source | Verify Immediately |
| --- | --- | --- |
| Run 1 PASSES, run 2 hits unique key error | Fixed ID / transaction key | Query existing rows and fixture IDs |
| Run 2 baseline is already `PAID` | Reused aggregate or dirty fixture | Assert pre-stimulus status/`lastEventId` |
| Timeouts grow as repetitions climb | Async backlog, DB pool, leaked listeners | Queue depth, active tasks, pool waits |
| Previous run's event appears in next run | Registry retry / subscription / singleton recorder | Correlation/target IDs, lifecycles |
| FAILS only across JVM restarts | Durable DB/broker state, pending registry | Compare fresh vs. shared environments |
| FAILS only in parallel | Shared fakes, locks, global cleanup | Compare sequential vs. concurrent timelines |
| JPA query keeps seeing old state | Persistence context/snapshot | Reader transactions and fresh queries |
| Kafka misses new events | Consumer group/offsets | Assignment/offsets before publishing |
| RabbitMQ delivers old events | Unacked/requeued messages | Queues/correlation/acks |
| Test PASSES after adding retries | Flakiness masked, root cause unfixed | Keep seed, failure trace, and pre-retry state |

Investigation workflow:

1. Record **repetition index, seed, `orderId`, `eventId`, `transactionId`**, and last observed state.
2. Run the test alone, sequentially inside the same JVM/context.
3. Verify each run's baseline before the stimulus.
4. Check static/singleton state, committed DB rows, incomplete registry entries, broker offsets, and async task completion.
5. Change exactly one isolation factor at a time and replay.
6. Add a regression case with an ID-scoped oracle and bounded wait; never change seeds or bump timeouts just to turn red into green.

Reports should use dummy IDs/metadata and never dump secrets or entire environment variables.

## 19. CI Quality Gate for Repeatability

A pragmatic quality gate:

1. **Architecture:** `ApplicationModules.of(...).verify()`.
2. **Domain unit tests:** deterministic `Clock`/PRNG per invocation, boundaries, and business invariants.
3. **Repeated module tests:** `@RepeatedTest` with `@ApplicationModuleTest`, fresh fixtures, baselines, and event-specific state.
4. **Persistence:** committed fixtures, fresh readers, scoped cleanup after handler completion.
5. **Registry/recovery:** incomplete publication and resubmission tests in isolated storage.
6. **Brokers:** Kafka/RabbitMQ topics/groups/queues/acks and Testcontainers lifecycles.
7. **Order sweep:** sequential randomized ordering with logged seeds; never mixed simultaneously with parallelism.
8. **Parallel suite:** run separately on sufficiently isolated groups with bounded pools/forks.
9. **Cross-run:** actually repeat Gradle tasks across both fresh environments and intentionally shared test resources.
10. **Failure paths:** one failing invocation must never let leftover data/tasks break the next invocation.
11. **Diagnostics:** iteration/seed/IDs, transaction/commit/ack timelines, and cleanup outcomes.
12. **No masking flakiness:** test retries gather evidence only, never erase root causes.

A PASSING test must prove **the current run's own event** produced the expected outcome. A pipeline looking only at "last retry PASSED" while earlier runs failed is insufficient evidence.

## 20. Pre-Merge Checklist

- [ ] Does every invocation have its own preconditions and fixtures without relying on prior runs' data?
- [ ] Are aggregate/event/transaction IDs scoped properly and never derived solely from a frozen timestamp?
- [ ] Are `AWAITING_PAYMENT` baseline and null event ID asserted before publishing?
- [ ] Does the `Scenario` predicate check the exact committed event/transaction/amount?
- [ ] Is it impossible for the test to PASS if the current run's event is not processed?
- [ ] Does the fixture commit before listeners/readers in other transactions read it?
- [ ] Does the reader avoid relying on a JPA entity cached before the stimulus?
- [ ] Are timeouts finite without substituting sleep for completion signals?
- [ ] Are random/clock/test configurations deterministic without sharing mutable singletons?
- [ ] Are static counters/recorders/dedup sets never used as global oracles?
- [ ] Is the cleanup handle invoked even when assertions FAIL?
- [ ] Are DBs or registries never wiped while workers can still write to them?
- [ ] Is cleanup scoped by owner/ID/namespace rather than global `TRUNCATE` on shared resources?
- [ ] Do incomplete registry publications never replay erroneously into the next repetition?
- [ ] Do Kafka groups/offsets and RabbitMQ queues/acks use proper namespaces/correlations?
- [ ] Are Testcontainers and Spring context cache lifecycles aligned?
- [ ] Are both in-JVM repetitions and fresh-JVM reruns tested at their declared scopes?
- [ ] Are sequential order dependencies and concurrent races tested **separately**?
- [ ] On failure, are repetition index, seed, IDs, and cleanup outcomes captured for reproduction?
- [ ] Does `ApplicationModules.verify()` still enforce module boundaries?

## 21. Hands-on Exercises

**Exercise A — Fixed IDs:** Create a `@RepeatedTest(3)` with a hardcoded `orderId` and committed fixture; observe unique-key/stale-state errors. Fix with fresh IDs and scoped cleanup.

**Exercise B — Domain seeds:** Run `PaymentDeadlineRepeatabilityTests` and log the seed/delta of one repetition. Try replacing local `SplittableRandom` with a static mutable RNG and explain the order dependency.

**Exercise C — Singleton recorders:** Create a fake bean holding `List<Event>`. Repeat 10 times asserting total count and point out the false conclusion. Fix with event-ID-scoped observations and clear lifecycles.

**Exercise D — Module behavior:** Implement `PaymentCaptureRepeatabilityTests` from Section 6 and run 25 repetitions sharing the Spring context. Verify baselines and exact event-specific outcomes on every run.

**Exercise E — False positives:** Change the oracle to `findAnyPaidOrder().isPresent()` and seed a `PAID` order from a prior run. Prove the test PASSES falsely; fix via ID-scoped public queries.

**Exercise F — Transactions/JPA:** Use a fixture that flushes without committing while an async listener needs to read the order. Observe the timeout, fix the transaction boundary, and verify fresh reader state.

**Exercise G — Failure tails:** On one deliberate repetition, make the listener fail or run slowly. Confirm teardown does not delete DB rows before the worker becomes quiescent; ensure the next run is unaffected by the old event.

**Exercise H — Event Publication Registry:** Leave an incomplete publication in a dedicated test registry and test resubmission across a restart. Wait for exact event/target completion before destroying the environment.

**Exercise I — Kafka/RabbitMQ:** Run an integration test twice against a shared test broker. Observe offsets/requeues; fix with group/queue namespaces and correlation IDs.

**Exercise J — Gradle reruns:** Run the same test task three times with `--rerun-tasks`; compare fresh containers vs. shared test DBs/brokers. Never conclude PASS if the task did not execute.

**Exercise K — Order vs. parallel:** Run repeated tests in a random-order suite, then in a controlled parallel run. Distinguish polluter/victim dependencies from two-worker races.

**Exercise L — Architecture:** Try importing `payments.internal.*` from `orders` on a learning branch, verify `ApplicationModules.verify()` catches it, then revert.

**Completion criteria:** The exact same test produces consistent conclusions across runs, a failing run never pollutes subsequent runs, side effects have clear owners, and CI provides separate evidence for repeatability, order dependencies, races, and architectural boundaries.

## 22. Key Takeaways and References

**Repeatable tests must repeat the verification itself, not replay leftover data from the previous run.** Every run needs fresh fixtures, distinct identities, exact stimuli, post-commit state, and failure-safe teardown. `@RepeatedTest` catches in-JVM state leaks; Gradle reruns and multi-scope Testcontainers/DB/broker runs expose durable state; and logical-event idempotency belongs in its own dedicated test.

In the `SPRING_MODULITH_VERIFICATION_TESTING` unit, pair `@ApplicationModuleTest`, `Scenario`, and `ApplicationModules.verify()` so CI protects behavior, isolation, and dependency boundaries together.

References:

- [JUnit 5 — Repeated Tests](https://junit.org/junit5/docs/current/user-guide/#writing-tests-repeated-tests): `@RepeatedTest`, `RepetitionInfo`, and lifecycles.
- [JUnit 5 — Test Instance Lifecycle](https://junit.org/junit5/docs/current/user-guide/#writing-tests-test-instance-lifecycle): `PER_METHOD`, `PER_CLASS`.
- [JUnit 5 — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution): concurrent tests and isolation.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and `PublishedEvents`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, Event Publication Registry, and retries.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context reuse.
- [Spring Framework — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): transaction boundaries in tests.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): rerunning tasks and test filtering.
- [Testcontainers for Java](https://java.testcontainers.org/): test database/broker lifecycles.
- [Java SE — Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html): business time in tests.
- [Java SE — SplittableRandom](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/SplittableRandom.html): seedable PRNG.
