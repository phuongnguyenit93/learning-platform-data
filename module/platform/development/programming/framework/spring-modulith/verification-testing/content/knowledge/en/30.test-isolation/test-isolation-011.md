# Deleting Data After Failed Tests in Spring Modulith

## 1. Main Question: After an Assertion FAILS, Who Cleans Up Committed Data?

An `@ApplicationModuleTest` creates order `O-1`, emits `PaymentCaptured(E-1)`, and waits for `PAID`. The listener hits an error, `Scenario` times out, and the test FAILS. The database still holds the order committed by the fixture; the Event Publication Registry may hold an incomplete publication; and the executor may still be running the listener or retries.

If data deletion sits **after the assertion**:

```java
UUID orderId = fixture.createAndCommit();
scenario.publish(event)
        .andWaitAtMost(Duration.ofSeconds(5))
        .forStateChange(() -> orders.statusOf(orderId),
                value -> value.contains(OrderStatus.PAID))
        .andVerify(value ->
                assertThat(value).contains(OrderStatus.PAID));

// Not guaranteed to execute when assertion/timeout throws.
fixture.delete(orderId);
```

then an exception skips the cleanup call. The next run can run into stale data, and another test might pass falsely by reading the state left behind by the failed test.

**This lesson focuses directly on ensuring cleanup is *attempted* when a test fails, without deleting data at the wrong time while asynchronous workers have not yet stopped.** Two requirements must hold together:

1. **Failure-safe invocation:** teardown still runs when the test method throws an exception, fails an assertion, times out, or setup created partial data.
2. **Safe effect:** cleanup touches only data/resources owned by the test and follows appropriate transaction/lifecycle semantics, without breaking other tests or corrupting the Event Publication Registry.

This is a *Test isolation* topic in the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit emphasizes verifying architectural boundaries with `ApplicationModules`, `@ApplicationModuleTest`, event testing, database/integration testing, and CI quality gates against invalid dependencies and regressions. Accordingly, cleanup must also respect module ownership: never use a consumer test to arbitrarily delete another module's internal tables.

**Completion criteria:** simulate a failing assertion, confirm cleanup is invoked, remove data safely after workers reach quiescence, and ensure subsequent tests see no leftover failure data.

## 2. Three Outcomes to Measure Separately: Cleanup Invoked, Cleanup Completed, Data Clean

In tests with exceptions, "entered `@AfterEach`" is not yet "database is clean."

| Level | Evidence | What Can Still Go Wrong |
| --- | --- | --- |
| **Cleanup invoked** | `@AfterEach` or `finally` callback executes. | Wrong ID deleted, delete rolled back, FK error hit. |
| **Cleanup completed** | Delete/close commits or returns success. | A live worker can write data back right after cleanup. |
| **Isolation restored** | No scenario side effects remain and no producer/consumer can still write to that resource. | An external broker/registry still holds stale state. |

Example with an async listener:

```mermaid
sequenceDiagram
    participant T as Test thread
    participant F as Fixture DB
    participant W as Async listener
    participant C as Cleanup
    participant R as Registry / broker

    T->>F: Commit order O1
    T->>W: Publish E1
    T->>T: Await PAID -> timeout
    T->>C: @AfterEach starts
    W->>R: Retry / publication still pending
    C->>F: DELETE order O1
    W->>F: UPDATE order O1 (late)
    F-->>W: Row missing / foreign-key error
```

**Deleting the right ID too early is still faulty cleanup.** On timeout, there must be a policy for unfinished workers (bounded wait, halting test-scoped stimuli/retries, isolating the DB/container, or failing and preserving resources for diagnosis). Never blindly run `deleteAll()` in every `@AfterEach`.

## 3. Choosing the Right Callback When a Test FAILS

### 3.1. `@AfterEach` for Data Owned by Each Test Method

JUnit Jupiter runs `@AfterEach` during test-method teardown even when the test body throws normal assertion errors/exceptions. Use this callback for resources living for the duration of the method.

```java
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;

class PaymentScenarioTests {

    // Default JUnit PER_METHOD: instance fields are not shared across methods.
    private final Set<UUID> ownedOrderIds = new LinkedHashSet<>();

    @AfterEach
    void cleanupOwnedData() {
        for (UUID orderId : ownedOrderIds) {
            // Delete by ID within the right scope via a valid cleanup adapter.
            // Never call global deleteAll().
        }
    }
}
```

This is a **methodological skeleton**, not a standalone runnable test. Keep `ownedOrderIds` only on a method-scoped instance; if using `@TestInstance(PER_CLASS)`, the set persists across methods and requires updating ownership/reset design.

**Limitation:** JUnit cannot guarantee callbacks run if the JVM is killed, the process crashes/halts, the CI machine loses power, or the environment dies abruptly. For durable storage, you still need isolated test resources/namespaces and operational janitors with clear TTL/ownership to handle aborted runs.

### 3.2. `try/finally` When Cleanup Must Sit Right Next to the Stimulus

If a resource is created inside a short block, use `try/finally` so cleanup runs when an assertion throws:

```java
UUID orderId = fixture.createAndCommit();

try {
    publishAndVerify(orderId);
} finally {
    cleaner.deleteOwnedOrder(orderId);
}
```

This works well for synchronous operations where the resource belongs solely to the test and **no workers are still writing**. For async events, `finally` must invoke a coordinator that enforces quiescence before deleting, rather than deleting immediately upon timeout.

### 3.3. `try-with-resources` for Listener/Consumer/Fixture Handles

When the resource implements `AutoCloseable`:

```java
try (var observer = testBroker.openObserverFor(eventId)) {
    publishAndVerify();
} // close() runs even if the try body throws an exception.
```

`testBroker` is project-defined test support. `close()` should perform appropriate actions like unsubscribing/stopping the observer, without **by default** deleting an entire shared broker topic/queue.

### 3.4. Which Callbacks Are Not the Right Choice?

| Mechanism | Fits | Misconception to Avoid |
| --- | --- | --- |
| `@AfterEach` | Per-test cleanup even on assertion failure | Does not guarantee quiescence or DB commits. |
| `@AfterAll` | Releasing resources owned by the whole test class | Does not separate per-method data; a failing method can still leave state for the next method. |
| `try/finally` / `AutoCloseable` | Cleanup tied to a specific registration/resource | Does not automatically resolve pending retries/async work. |
| `@Sql(AFTER_TEST_METHOD)` | Clearly scoped SQL cleanup | Transaction mode, ordering, and whole-table effects must be checked. |
| `@DirtiesContext` | Evicting/recreating an unsafe context | Does not wipe DBs/brokers/registries or static state. |
| `TestWatcher` extension | Recording pass/fail status for reporting | Should not be the primary cleanup owner; exception handling in watchers has different semantics. |

## 4. Register Ownership **Before** Setup Steps That Can Fail

A subtle bug: setup inserts rows and then throws an exception **before saving the ID** that needs cleanup.

Anti-pattern:

```java
UUID orderId = fixture.createAndCommit(); // May commit and then throw.
ownedOrderIds.add(orderId);                // May never execute.
```

If the helper created rows and failed after commit / before returning the ID, teardown does not know which row to delete. Generate the **ID in the test first** and register ownership before the side-effecting call:

```java
UUID orderId = UUID.randomUUID();
ownedOrderIds.add(orderId);          // Record upfront.
fixture.createAndCommit(orderId);    // If it fails, the ID is still known for inspection/cleanup.
```

This design requires the fixture to accept a caller-provided ID, or return a handle that registers cleanup **atomically upon resource creation** within the test-support lifecycle.

### 4.1. Multi-Step Setup Must Clean Up Already-Completed Steps

Suppose setup consists of:

1. Creating an order.
2. Creating a reservation.
3. Starting a broker observer.
4. Emitting an event.

If step 3 fails, the order and reservation still need cleanup. Maintain a test-scoped cleanup stack, pushing actions right alongside each resource creation. Closing data sources/consumers is typically performed in **reverse creation order**, subject to real resource dependencies.

Do not register cleanup only after **all** of setup succeeds. A failure-path test must exercise partial-setup failure as well.

## 5. JUnit Example Verifying Cleanup When Assertions Throw

Never commit an always-FAILING test to CI just to prove `finally` works. Simulate the failure with `assertThrows(...)` so the verification test itself PASSES:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;

class CleanupOnFailureContractTests {

    @Test
    void closesOwnedResourceWhenAssertionFails() {
        AtomicBoolean closed = new AtomicBoolean();

        AssertionError original = assertThrows(
                AssertionError.class, () -> {
                    try (AutoCloseable owned =
                                 () -> closed.set(true)) {
                        throw new AssertionError(
                                "simulated assertion failure");
                    }
                });

        assertThat(original.getMessage())
                .isEqualTo("simulated assertion failure");
        assertThat(closed).isTrue();
    }
}
```

This test demonstrates **Java try-with-resources** and exception safety, not JUnit `@AfterEach` or databases. To test JUnit-managed teardown lifecycles, write a fixture test class with `@AfterEach`, execute it via JUnit Platform TestKit or a dedicated test-engine harness, and assert both the engine report and post-execution database state. Never leave an intentionally FAILING test active in the main quality gate.

### 5.1. Testing Cleanup When Setup Fails Mid-Way

A small two-step fixture where step two throws:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;

class PartialSetupCleanupTests {

    @Test
    void releasesTheFirstResourceIfSecondSetupStepFails() {
        AtomicBoolean firstClosed = new AtomicBoolean();

        IllegalStateException failure = assertThrows(
                IllegalStateException.class, () -> {
                    try (AutoCloseable first =
                                 () -> firstClosed.set(true)) {
                        throw new IllegalStateException(
                                "second step failed");
                    }
                });

        assertThat(failure.getMessage())
                .isEqualTo("second step failed");
        assertThat(firstClosed).isTrue();
    }
}
```

Note: this test has no database because its sole goal is verifying **cleanup still executes along the exception path**. Follow-up integration tests are what prove committed transactions/rows are deleted.

## 6. Transaction Rollback Is Not a Universal Data-Deletion Strategy

Spring TestContext with `@Transactional` tests typically rolls back the **test-managed transaction** when the method finishes. That works for synchronous tests writing inside that same transaction, but does not cover all side effects.

| Data / Side Effect | Automatically Undone by Test Rollback? | Notes |
| --- | --- | --- |
| DB writes inside the test-managed transaction itself | Usually yes | Unless the test explicitly commits or configures otherwise. |
| Fixture committed using `REQUIRES_NEW` | No | Committed independently of the outer test transaction. |
| `@Async` listener on another thread/transaction | No | Transaction context does not cross threads automatically. |
| `@TransactionalEventListener(AFTER_COMMIT)` after real commit | Not guaranteed | Callback may open and commit its own transaction. |
| Kafka/RabbitMQ message already accepted by broker | No | Outside JDBC transactions. |
| Committed Event Publication Registry record | No | Requires understanding transactions/providers/retention. |
| Static recorder or singleton fake | No | Not transactional. |
| HTTP call to external service | No | Out-of-process side effect. |

### 6.1. Trap: Cleanup in `@AfterEach` Can Also Run Inside the Test Transaction

Under Spring TestContext mechanics, test-level lifecycle methods such as `@BeforeEach` and `@AfterEach` normally execute inside the **test-managed transaction** when the test is annotated with `@Transactional`. Therefore:

```java
@AfterEach
void cleanup() {
    orderRepository.deleteById(orderId);
}
```

may modify a transaction **about to be rolled back**. If the row needing cleanup was committed by a fixture or listener in another transaction, the delete above can also get rolled back, leaving the row behind.

This is a frequent reason tests FAIL only on reruns or after a failed test.

When deleting **committed data**, the cleanup adapter should use an explicitly committed separate transaction or run after the test-managed transaction finishes via appropriate test infrastructure. Never put `@Transactional` on every test assuming `@AfterEach` commits cleanup.

### 6.2. Never Use `saveAndFlush(...)` as Proof of Commit

`flush` pushes SQL to the database inside the transaction without ending the transaction. If a listener runs on another thread, it may miss uncommitted rows. Cleanup works the same way: `deleteAllInBatch(...)` or `flush()` does not make deletion durable if the enclosing transaction later rolls back.

### 6.3. When Is `REQUIRES_NEW` Needed?

A cleanup adapter in test infrastructure can use `TransactionTemplate` with `PROPAGATION_REQUIRES_NEW` to delete committed test data in a fresh transaction. However:

- Delete only IDs owned by the test.
- Select **the exact transaction manager / DataSource** for the records being cleaned.
- If an outer transaction holds a connection/lock, `REQUIRES_NEW` may need a second connection or get blocked.
- Never run cleanup before async workers finish.
- Do not mix deleting business data with deleting external registries/brokers without understanding transaction boundaries.

## 7. Pattern for a Cleanup Adapter with Its Own Transaction and Scoped IDs

This is an illustrative **test-support** adapter: PostgreSQL database, hypothetical business schema with `orders` and `payment_receipts`. Table/column names must match your project; these are **not** default Spring Modulith tables.

```java
import java.util.Collection;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

final class OrderTestDataCleaner {

    private final JdbcTemplate jdbc;
    private final TransactionTemplate transactions;

    OrderTestDataCleaner(
            JdbcTemplate jdbc,
            PlatformTransactionManager transactionManager) {
        this.jdbc = jdbc;
        this.transactions = new TransactionTemplate(transactionManager);
        this.transactions.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    void deleteOwnedOrders(Collection<UUID> orderIds) {
        if (orderIds.isEmpty()) {
            return;
        }

        transactions.executeWithoutResult(status -> {
            for (UUID orderId : orderIds) {
                jdbc.update(
                        "DELETE FROM payment_receipts WHERE order_id = ?",
                        orderId);
                jdbc.update(
                        "DELETE FROM orders WHERE id = ?",
                        orderId);
            }
        });
    }

    long countRemaining(UUID orderId) {
        Long count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE id = ?",
                Long.class, orderId);
        return count == null ? 0L : count;
    }
}
```

**Assumptions and limitations** of the example:

- `OrderTestDataCleaner` is supplied by an appropriate test configuration / integration-test fixture; it is not a Spring bean by itself.
- Tables `orders`, `payment_receipts`, and foreign keys exist as assumed.
- `countRemaining(...)` must be called outside any transaction holding a stale snapshot if you want to verify committed post-conditions.
- Deleting receipts before orders only applies if foreign keys match the sample schema.
- If audits, outboxes, reservations, registries, or queues exist, clean them according to **their own ownership and lifecycle**, rather than adding a global `TRUNCATE`.
- Cleaning test data of another module requires a valid integration-test cleanup owner; production modules must never import another module's `internal` repository.

If the schema uses cascades or soft deletes, deletions and post-conditions must follow real data policies. Some compliance/audit systems disallow hard deletes even in production, whereas dedicated test environments can tear down **the entire test schema/container** instead of bending domain logic.

### 7.1. Why Not `deleteAll()`?

```java
@AfterEach
void cleanup() {
    orderRepository.deleteAll(); // Dangerous with a shared DB.
}
```

If test A FAILS while test B is running, A can wipe B's data. Even in sequential suites, `deleteAll()` can wipe seeded data needed by the next test or destroy incomplete publications needed for a recovery test.

**Rule:** clean up by **orderId/eventId/tenant/test namespace** owned by the scenario. If resetting an entire DB, do so only on a **database/schema/container dedicated to tests**, after workers are stopped and no other test is using it.

## 8. `@ApplicationModuleTest` Pattern with Cleanup Even When Assertions Fail

Suppose `orders` receives the public event `PaymentCaptured` from `payments.events`. The following types are **contracts defined by the example application**, each public type in its own Java file:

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
    AWAITING_PAYMENT, PAID, FAILED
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
        UUID processedEventId,
        String transactionId,
        BigDecimal amount) {

    public boolean matches(
            UUID expectedEventId,
            String expectedTransactionId,
            BigDecimal expectedAmount) {
        return status == PaymentStatus.PAID
                && expectedEventId.equals(processedEventId)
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

A test fixture accepting an ID whose **ownership is already registered**:

```java
// File: test-support OrderFixture.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

interface OrderFixture {
    void createAndCommit(UUID orderId, BigDecimal amount);
}
```

A test-only coordinator managing the safety checkpoint before cleanup:

```java
// File: test-support ScenarioCleanupCoordinator.java
package com.example.shop.orders;

import java.time.Duration;
import java.util.Set;
import java.util.UUID;

interface ScenarioCleanupCoordinator {

    // Stops new test-created stimuli and synchronizes involved handlers.
    // Contract must be implemented by the project, not a Spring Modulith API.
    void awaitQuiescence(
            Set<UUID> eventIds, Duration timeout);

    // Cleans up exact test-owned DB rows in a committed transaction.
    void deleteCommittedOrders(Set<UUID> orderIds);
}
```

The test focusing on **the cleanup path when an assertion/timeout FAILS**:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.UUID;

import com.example.shop.payments.events.PaymentCaptured;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentFailureSafeCleanupTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries queries;
    @Autowired ScenarioCleanupCoordinator cleanup;

    private final Set<UUID> ownedOrders = new LinkedHashSet<>();
    private final Set<UUID> publishedEvents = new LinkedHashSet<>();

    @Test
    void paysTheCurrentOrder(Scenario scenario) {
        BigDecimal amount = new BigDecimal("125000.00");

        UUID orderId = UUID.randomUUID();
        ownedOrders.add(orderId); // Register before DB write.
        fixture.createAndCommit(orderId, amount);

        UUID eventId = UUID.randomUUID();
        publishedEvents.add(eventId);
        String transactionId = "TX-" + eventId;

        assertThat(queries.paymentOf(orderId).orElseThrow().status())
                .isEqualTo(PaymentStatus.AWAITING_PAYMENT);

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, transactionId, amount))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> queries.paymentOf(orderId),
                        value -> value.filter(v ->
                                v.matches(eventId, transactionId, amount))
                                .isPresent())
                .andVerify(value -> {
                    OrderPaymentView paid = value.orElseThrow();
                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.processedEventId())
                            .isEqualTo(eventId);
                    assertThat(paid.transactionId())
                            .isEqualTo(transactionId);
                });
    }

    @AfterEach
    void removeDataEvenWhenTestFails() {
        // If handlers are still live, coordinator must fail explicitly or
        // isolate resources; DO NOT delete while they are still writing.
        cleanup.awaitQuiescence(
                Set.copyOf(publishedEvents),
                Duration.ofSeconds(10));

        cleanup.deleteCommittedOrders(
                Set.copyOf(ownedOrders));
    }
}
```

### 8.1. What Makes This Example Verifiable?

- Each test gets its own `ownedOrders`/`publishedEvents` instance fields under JUnit's default `PER_METHOD` lifecycle.
- IDs are recorded **before** the fixture writes to the DB or publishes the event.
- The test verifies the baseline before the stimulus so it cannot pass on leftover data.
- `Scenario` waits for the state of the exact event/transaction/amount instead of any arbitrary row.
- `@AfterEach` runs during test-method teardown even if `andVerify(...)` throws normal assertion errors.
- Cleanup is separated into **awaiting quiescence** followed by **deleting by ID in a separate transaction**.

**What must be implemented for real:** the listener, fixture, query adapter, coordinator, bean registration, and transaction manager. `ScenarioCleanupCoordinator` **is not a Spring Modulith API**; the application must have a way to observe/control completion by event ID. Without that signal, `Thread.sleep(...)` must never be treated as a valid implementation.

### 8.2. What If `awaitQuiescence(...)` Times Out?

When the coordinator cannot prove workers have stopped, `@AfterEach` above throws an error and **skips the DB delete step** to avoid a race. This is a deliberate choice for environments able to isolate data by ID/schema. CI must report a cleanup failure and never pretend data is clean.

Leaving test data behind forever is not acceptable either. The complete strategy is:

1. Log correlation IDs and why quiescence failed.
2. Prevent this resource from affecting follow-up tests using a **dedicated** namespace/schema/container per test or test class.
3. Stop/cancel workers via their owner's API if safe.
4. Once resources are closed/quiescent, clean up or destroy the entire isolated environment.
5. If cleanup still fails, mark the job FAILED and report lingering resources without deleting shared resources.

**Never use `finally { deleteAll(); }` to force "cleanliness" while background tasks are still running.**

## 9. Cleanup Stack Mechanism for Multi-Resource Setups

When a test creates a broker observer, manual listener, HTTP stub, and DB rows, maintain a cleanup stack owning **the exact created resources**, closing in reverse creation order.

```java
import java.util.ArrayDeque;
import java.util.Deque;

final class CleanupStack implements AutoCloseable {

    private final Deque<AutoCloseable> owned = new ArrayDeque<>();

    <T extends AutoCloseable> T register(T resource) {
        owned.push(resource);
        return resource;
    }

    @Override
    public void close() throws Exception {
        Exception firstFailure = null;

        while (!owned.isEmpty()) {
            try {
                owned.pop().close();
            } catch (Exception cleanupFailure) {
                if (firstFailure == null) {
                    firstFailure = cleanupFailure;
                } else {
                    firstFailure.addSuppressed(cleanupFailure);
                }
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }
}
```

Usage example:

```java
try (var owned = new CleanupStack()) {
    var observer = owned.register(
            testBroker.openObserverFor(eventId));
    var registration = owned.register(
            testEvents.registerListenerFor(eventId));

    // Create fixture, trigger event, await outcome.
    // If assertion FAILS, close() is still invoked.
}
```

`testBroker`/`testEvents` and returned handles are **hypothetical test support**, not Spring Modulith APIs. The cleanup stack closes test-owned observers/listeners; it **does not** automatically wipe DBs, broker topics, or publication registries. Each resource wrapper must have a valid lifecycle.

**Ordering note:** if an observer must stay alive until a terminal message arrives, do not close it before awaiting completion. When closing one resource throws an error, the stack continues closing the remaining resources and rethrows; this matters on failure paths so one cleanup error never leaves other resources leaked.

### 9.1. Original Error and Cleanup Error

If an assertion FAILS and cleanup also throws, logs must preserve **both**. With `try-with-resources`, Java preserves cleanup failures as suppressed exceptions when the `try` body also throws. In JUnit `@AfterEach`, lifecycle callback errors must also be surfaced per Jupiter/extension semantics.

Never write:

```java
try {
    // Test
} finally {
    try {
        cleanup();
    } catch (Exception ignored) {
        // Anti-pattern: ignoring every cleanup failure.
    }
}
```

If cleanup fails and the suite silently continues, later tests can get polluted, making CI results untrustworthy.

## 10. Deleting DB Rows Under Fault Injection: Testing with PASSING Cases

A test verifying post-exception cleanup can use a real test transaction, deliberately throw an exception **inside a test-controlled scope**, and verify the row was deleted. No always-FAILING `@Test` is needed.

Assume test-support `OrderFixture` and `OrderTestDataCleaner` run against an isolated test DB. A cleanup verification test:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;

import org.junit.jupiter.api.Test;

class CleanupAfterExceptionalFlowTests {

    @Test
    void removesCommittedRowWhenAssertionFails() {
        UUID orderId = UUID.randomUUID();
        fixture.createAndCommit(orderId);

        AssertionError failure = assertThrows(
                AssertionError.class, () -> {
                    try {
                        throw new AssertionError("simulated failure");
                    } finally {
                        cleaner.deleteOwnedOrders(
                                java.util.List.of(orderId));
                    }
                });

        assertThat(failure.getMessage())
                .isEqualTo("simulated failure");
        assertThat(cleaner.countRemaining(orderId))
                .isZero();
    }
}
```

The code is a **test snippet**: `fixture`/`cleaner` must be injected or declared, using an appropriate test DB and post-commit read transaction; against a real schema, failures can arise from FKs or other transactions.

This test proves **cleanup after an exception**, not automatically that `@AfterEach` runs after a FAILING test method. To verify JUnit's callback mechanics directly, write a fixture test class with `@AfterEach`, run it via JUnit Platform TestKit, and assert both the engine report and post-execution database state. That is an integration test of **the test framework lifecycle** requiring its own dependencies/engine execution.

### 10.1. Observing the Failure Path Without Turning Main CI Red

To simulate an actual `Scenario` timeout:

1. In a **suite dedicated to testing the test harness**, configure a listener to intentionally fail for one unique event ID.
2. Run the inner test case through the JUnit engine in an isolated scope with its own database/schema and real teardown.
3. Confirm the inner test case reports FAIL as designed.
4. After the engine finishes, query the database from a valid connection/context to verify the fixture ID was cleaned up.
5. The outer harness test PASSES if it observes both the expected inner failure **and** successful cleanup.

Never leave an always-FAILING test method in the main unit-test task while relying on CI ignore-failures. The goal is verifying the harness, not hiding errors.

## 11. Cleaning Up Properly After Failure with Asynchronous Listeners

A common timeline:

```text
T0: Test creates order O1 and commits.
T1: Test publishes PaymentCaptured(E1).
T2: Listener receives E1 and is writing payment.
T3: Scenario times out or assertion fails.
T4: @AfterEach runs.
T5: Listener commits or retries E1.
```

If cleanup at T4 ignores T5, the database can be written again, and brokers/registries may replay the event when the next test starts.

### 11.1. Wait by Event ID, Not Active Thread Count

A test-only completion probe can track futures/terminal outcomes by logical event ID or listener target. If background processes have not signaled completion:

- `Executor.getActiveCount() == 0` is insufficient because tasks may remain queued or handed off to another executor.
- `Order.status == PAID` is insufficient if the listener still sends broker messages, writes audits, or marks publication completion.
- `Thread.sleep(1000)` provides no guarantee about completion timing.
- `future.cancel(true)` does not undo committed transactions; tasks may not stop immediately either.

Require an **explicit completion signal from the side-effect owner**. For a listener that only updates an order, a transaction-confirmed terminal state may suffice. For a listener also publishing downstream, require matching send/ack/registry completion signals.

### 11.2. Cleanup When a Listener Hangs or Cannot Be Cancelled

If a test deliberately injects a hang into a worker, do not let teardown wait forever. After a finite timeout:

1. Attempt to release any test-owned gates/latches in `finally`.
2. Stop test-owned executors/consumers via their APIs, verifying termination where possible.
3. Never stop the Spring context's shared production executor just to handle one test.
4. Flag the failure and isolate the environment so the worker cannot write into other tests' data.
5. Run controlled cleanup only after the worker can no longer access those resources.

A dedicated database/container for the fault-injection suite is very helpful: when needed, you can close **the entire application/workers of that suite** and destroy the container, instead of deleting rows in a shared database while workers remain alive.

## 12. Cleaning Up the Event Publication Registry When Tests FAIL

Spring Modulith's Event Publication Registry can store incomplete publications for events published to each listener target. If a test FAILS because a listener did not finish, an incomplete publication **may be the exact failure evidence needed for debugging** or might get retried in a subsequent run.

Check carefully:

| Test Goal | How to Handle the Registry After Failure |
| --- | --- |
| Happy-path event test | Wait for listener completion, verify no outstanding entry remains for **that event/target** if contracted, then clean per provider policy. |
| Listener failure / incomplete-publication test | Keep the publication until after failure-path assertions; **do not delete before verifying**. |
| Resubmission / restart test | Preserve registry data across both phases **of the same scenario**, while isolating the DB from other tests. |
| Subsequent independent test | Never let stale incomplete publications get unexpectedly resubmitted into it. |
| Timeout test with unknown worker state | Never purge the registry while retry workers are still running. |

### 12.1. Never Use One Generic `SQL DELETE` Across All Providers

Providers (e.g., JDBC/JPA or application-chosen persistence) differ in schema and retention. Do not assume identical table/column names, primary keys, or completed status representations.

If publications must be cleaned, use **provider-aware test infrastructure** configured for your exact version, querying by event/correlation and target, and cleaning only after retries/resubmission are controlled. When a provider does not safely support per-event cleanup, use a **dedicated database/schema** and tear down the entire environment at suite end.

### 12.2. Never Treat an Empty Registry as Proof a Listener Never Failed

A completed publication can be deleted/purged per retention policy. "No row found" does not prove a publication completed or never existed. When verifying failure paths, combine listener/transaction signals with provider-accurate registry observations.

## 13. Cleaning Up Message Brokers and External Resources After Failure

### 13.1. Kafka: Offsets and Retry Topics Persist as State

Suppose test A FAILS after a producer sends to Kafka; test teardown deletes only the order. The topic still holds the record and the consumer group may not have committed its offset. Test B reusing the group/topic may read A's event, or skip its expected record because of A's offset.

Safe cleanup:

- Dedicated topic/consumer-group namespaces per test class/suite when needed.
- Test-created observers must be closed even when assertions FAIL.
- Wait for relevant producer send futures/acks per contract before tearing down broker resources.
- Never reset offsets or delete **shared** topics while other tests are running.
- Include retry/DLT topics in cleanup scope.
- When recovery tests need state across restarts, preserve topics/groups across both phases of the scenario and release afterward.

### 13.2. RabbitMQ: Unacked Queues Can Requeue

A RabbitMQ consumer failing before ack can cause message redelivery. Deleting business DB rows while ignoring queues can feed stale messages to a later test's listener.

- Close test-owned consumers/observers.
- Wait for ack/nack/requeue to settle into the right state.
- Clean/delete the test's **dedicated queue** once no consumers are in flight.
- Never purge production/shared-test queues or global DLQs.
- When using durable queues to test retries, record correlation IDs and preserve state until assertions finish.

### 13.3. Listener Subscriptions, HTTP Stubs, and Testcontainers

These resources also need cleanup when assertions FAIL:

- Test-added `ApplicationListener` via `addApplicationListener(...)`: remove **the exact instance** added.
- Reactor `Disposable`: dispose test-owned subscriptions.
- Spring Integration `SubscribableChannel`: unsubscribe the exact handler.
- HTTP mock servers / test servers: close per fixture lifecycle.
- Testcontainers: stop once no contexts/clients/workers still use the endpoint; never destroy a suite-shared container just because one method failed.

**`@DirtiesContext` does not replace the steps above.** It modifies the Spring context cache; durable storage and out-of-context resources still persist.

## 14. When Cleanup Itself Can Fail: Prioritize Diagnostic Evidence

A cleanup failure can happen because:

- The database connection pool is exhausted by a hung listener.
- Foreign keys from receipts/ledgers/outboxes were not deleted in order.
- The delete transaction rolled back or deadlocked.
- A retry worker holds a lock on the publication/aggregate.
- A broker observer failed to stop.
- The context closed prematurely so cleaner beans no longer work.
- The container was destroyed before cleanup accessed the database.

**Never mask the original error with an untracked cleanup exception.** Test results should report both the assertion failure and the cleanup failure, along with IDs/resource namespaces. Never dump entire event payloads or secrets for diagnosis.

### 14.1. Minimal Report

```text
testCase: PaymentFailureSafeCleanupTests.paysTheCurrentOrder
module: orders
eventId: E1
orderId: O1
assertionOutcome: TIMEOUT
lastObservedStatus: AWAITING_PAYMENT
cleanupInvoked: true
workerQuiescence: NOT_CONFIRMED
databaseDelete: SKIPPED_TO_AVOID_RACE
registryOutstanding: UNKNOWN_OR_PENDING
brokerNamespace: isolated-payment-tests
testEnvironmentAction: quarantine/teardown-after-worker-stop
overallResult: FAILED
```

This is a **report template**, not real events. A job must never report `cleanup=PASS` merely because it called a method without verifying post-conditions.

### 14.2. Never Log Sensitive Data

In cleanup reports, use dummy IDs and technical statuses. Never print API keys, database passwords, payment card details, cookies, or all of `System.getenv()`.

## 15. `@Sql(AFTER_TEST_METHOD)`: Useful, Yet Not a "Clean Everything" Button

Spring TestContext supports `@Sql` after a test method:

```java
import org.springframework.test.context.jdbc.Sql;

@Sql(
    scripts = "/cleanup/owned-fixtures.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
class SqlCleanupExampleTests {
    // Illustrative tests.
}
```

This is only an annotation example; this lesson **does not create** that SQL file. The script must exist on the classpath and target the exact right data scope.

Drawbacks of a static SQL file:

- Hard to target random `orderId` values created per method without a test namespace/owner column.
- A whole-table `TRUNCATE` breaks parallel tests.
- Transaction mode and execution order between listeners and cleanup must be controlled.
- Post-test SQL does not wait for async workers or resubmission jobs.
- Database cleanup does not clear Kafka offsets or RabbitMQ queues.

### 15.1. `ISOLATED` Transaction Mode Does Not Fix Ownership Bugs

Spring's `@SqlConfig(transactionMode = ISOLATED)` runs scripts in a new transaction that commits independently per the configured listener/transaction manager. This may be needed when rows committed in another transaction, yet you must still ensure:

1. The script deletes only data belonging to the test.
2. It never deletes while workers still access rows.
3. The provider/data source and transaction manager match.
4. You never assume the script leaves everything "clean" when side effects exist outside the DB.

Do not slap `ISOLATED` onto a global-delete script and treat it as a solution.

## 16. Deciding When **Not to Delete Immediately**

Some "cleanup after test failure" cases are best handled by **destroying an isolated environment**, rather than deleting rows immediately.

| Situation | Preferred Action |
| --- | --- |
| Unit test creating only local objects | No DB cleanup needed; fresh fixtures per method. |
| Synchronous test writing only in test-managed tx | Rollback usually suffices; verify no separate commits occurred. |
| Committed fixture/listener, no pending workers | Delete by IDs in a separate committed transaction. |
| Test timed out, workers not quiescent | Defer delete, stop workers / isolate namespace, report cleanup failure. |
| Test intentionally leaves incomplete publication | Retain for assertions/recovery, then clean by provider/scope. |
| Fault injection mutates global DB schema/topics | Use dedicated schema/container/broker, then destroy environment. |
| CI job killed, `@AfterEach` never ran | TTL/janitor by job namespace or container lifecycle. |
| Two tests running in parallel on shared DB | No global reset; ID/namespace/test-owned cleanup. |

**Principle:** "leave no leaks" does not mean "delete recklessly within the same millisecond." It means ensuring one test's resources never affect another test, and having a plan to end resource lifecycles even when tests FAIL.

## 17. Multi-Module Cleanup Must Preserve Modulith Boundaries

An `orders` test must not import `payments.internal.PaymentRepository` or `notifications.internal.OutboxRepository` just to clean up data. That breaks architectural boundaries and can bypass owning modules' invariants.

Separate responsibilities:

- **Module tests:** invoke public command/query APIs to establish baselines and observe state.
- **Fixture/cleanup test-support in the owning module:** may interact with *that module's own* internal repository within valid scope.
- **Integration-test infrastructure:** manages database schemas/containers, registry providers, and broker namespaces at the environment level without turning admin APIs into cross-module production contracts.
- **Architecture verification:** ensures production dependencies never bypass public APIs / named interfaces.

Example event contract:

```java
// File: com/example/shop/payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

And `orders` depends solely on that public interface:

```java
// File: com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payments::events")
package com.example.shop.orders;
```

Structural test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void publicDependenciesAreRespected() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is a hypothetical Spring Boot application class. `verify()` checks the module dependency graph; it **does not** verify cleanup or committed delete transactions. Combine architecture tests with behavioral/isolation tests.

## 18. CI Quality Gate: Testing Both Failures and Cleanup

A trustworthy pipeline tests more than happy paths. Include:

1. **Test lifecycle contracts:** JUnit tests proving `finally`/`AutoCloseable` still cleans up on exceptions.
2. **Failure-path harness:** intentionally fail an inner test, confirm `@AfterEach` executes, and verify database/resource post-conditions.
3. **Module behavior:** `@ApplicationModuleTest` + `Scenario` verifying event-specific state and baselines.
4. **Committed DB cleanup:** test adapters deleting rows by ID in proper transactions; run after setup errors/timeouts too.
5. **Async quiescence:** failure-path tests with pending tasks verifying data is not deleted before workers finish.
6. **Registry recovery:** incomplete publications retained across required phases without leaking to other tests.
7. **Broker isolation:** Kafka/RabbitMQ consumers/groups/queues and retry/DLQs never left behind.
8. **Parallel safety:** failing and passing tests running side by side never delete each other's data.
9. **Architecture gate:** `ApplicationModules.of(...).verify()` keeps PASSING.
10. **Cleanup evidence:** CI flags incomplete cleanup as a failure, never green because retries masked failures.

With a Gradle project containing the `test` task:

```bash
./gradlew test
```

If the project has separate integration/recovery tasks, CI must run those tasks too. This lesson only describes how to organize quality gates; it **does not** execute Gradle or Content QA.

### 18.1. Pre-Merge Checklist

- [ ] Can tests FAIL an assertion while teardown is still invoked?
- [ ] Are IDs/resource owners recorded before operations that may commit and then fail?
- [ ] Does cleanup avoid relying on the test body reaching its final line?
- [ ] Is committed data cleaned up by an actually committed transaction?
- [ ] Is "`@Transactional` rollback" never assumed to cover workers outside the test thread?
- [ ] Are `deleteAll()/TRUNCATE` avoided on shared databases?
- [ ] Is there a completion/quiescence signal before deletion when listeners are async?
- [ ] Are cleanup timeouts finite, flagging failures/quarantines when unsafe?
- [ ] Are incomplete Event Publication Registry entries managed by event/target?
- [ ] Are Kafka/RabbitMQ retries/offsets/queues cleaned up within test scope?
- [ ] Do all test-created observers/subscriptions/executors have owners that close them?
- [ ] Does cleanup avoid deleting data belonging to parallel tests?
- [ ] Do tests verify state via public module APIs without importing `internal` across boundaries?
- [ ] Does CI preserve both assertion failures and cleanup failures for diagnosis?

## 19. Practical Verification Exercises

**Exercise A — Skipped cleanup after assertion:** Write a test creating a committed row, use `assertThrows` to simulate an assertion failure before the delete call, and observe the row remains. Fix with `try/finally` and assert row count = 0 in an isolated test DB.

**Exercise B — `@AfterEach` lifecycle:** Create a fixture test class that intentionally FAILS in a test method while teardown records execution. Use JUnit Platform TestKit or an engine harness to verify the inner result FAILS and the callback ran; the outer harness must PASS upon observing both.

**Exercise C — Partial setup:** Have a fixture create an order and then throw when initializing an observer. Compare recording the order ID before vs. after creation. Fix so cleanup still has the ID even when setup only partially succeeds.

**Exercise D — Cleanup transaction rollback:** Have a `REQUIRES_NEW` fixture commit an order in a `@Transactional` test. Try deleting the row in `@AfterEach` inside that same rolled-back test transaction and observe the row persists. Fix with an independent cleanup transaction or post-transaction infrastructure.

**Exercise E — Async tail:** Have a listener update the order and then perform audit/broker work. Fail the test after observing the initial state. Show how immediate DB deletion causes a race; add a completion signal so cleanup waits for quiescence.

**Exercise F — Failed retry:** Have a listener fail so the registry retains an incomplete publication. Verify the scenario's registry event/target, then clean up per provider scope or destroy the dedicated test DB. Prevent subsequent tests' resubmission from processing the old event.

**Exercise G — Kafka:** Have a producer send a message before an assertion fails; ensure the observer closes and topic/group namespaces are cleaned/released by ownership. Subsequent tests must not receive messages from the prior scenario.

**Exercise H — RabbitMQ:** Fail a consumer before ack so the message requeues. Test cleaning the DB while the queue still holds the message and observe redelivery risk. Fix with queue/consumer lifecycles and dedicated namespaces.

**Exercise I — Parallel failures:** Run two tests concurrently where test A intentionally fails and cleans up. Verify A deletes only A's row without touching B's row. Avoid shared `TRUNCATE` SQL.

**Exercise J — Double failure in cleanup:** Have an assertion throw `AssertionError` while cleanup also throws `IOException`. Use `AutoCloseable`/`try-with-resources` and verify neither the original failure nor the suppressed cleanup exception is lost.

**Exercise K — Architecture:** Verify `ApplicationModules.verify()` in the same CI; try having a production cleanup adapter import another module's `internal` repository on a learning branch, confirm the architecture gate catches it, then revert.

**Completion criteria:** Failed tests never let their resources affect other tests; learners distinguish callback invocation from committed deletion; safe strategies exist when workers haven't stopped; cleanup uses accurate IDs/transactions/providers; and post-conditions are verified.

## 20. Summary and References

**To delete data after failed tests, ensure teardown runs when assertions throw, and even more importantly, delete *the exact data, in the right transaction, at the right time*.** `@AfterEach`/`finally` triggers cleanup; `TransactionTemplate` or test infrastructure determines whether deletion commits; completion signals and resource ownership determine whether deletion is safe.

In Spring Modulith, event-driven tests also involve async listeners, publication registries, message brokers, and module boundaries. On timeouts, never use global `deleteAll()` to force a clean suite; prefer ID-scoped data, dedicated environments/schemas/namespaces, and quiescence before teardown. Pair `@ApplicationModuleTest`, `Scenario`, and `ApplicationModules.verify()` with CI failure-path tests to keep test quality high even when tests fail.

References:

- [JUnit 5 — Lifecycle Methods](https://junit.org/junit5/docs/current/user-guide/#writing-tests-annotations): `@AfterEach`, `@AfterAll`, and JUnit lifecycles.
- [JUnit 5 — Extension Model](https://junit.org/junit5/docs/current/user-guide/#extensions): lifecycle callbacks, test watchers, and resource management.
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): rollbacks, transaction boundaries, and lifecycle methods.
- [Spring Framework — Executing SQL Scripts](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/executing-sql.html): `@Sql`, execution phases, and transaction modes.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context lifetimes, caching, and `@DirtiesContext`.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and event/state testing.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): Event Publication Registry, listeners, and recovery.
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Testcontainers for Java](https://java.testcontainers.org/): destroying isolated DB/broker environments after failures.
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/): consumers, offsets, retries/DLT.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): RabbitMQ queues, acks/retries, and lifecycles.
