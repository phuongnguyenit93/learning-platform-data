# Resetting State in Every Scenario in Spring Modulith Testing

## 1. Why Must Every Scenario Start From a Reproducible State?

A state-change test typically performs three steps: **prepare initial state**, **trigger behavior**, and **observe the expected state**. In a Spring Modulith application, this behavior may flow through application events, asynchronous listeners, separate transactions, and the database. If initial state is not recreated per scenario, test outcomes can depend on which test ran earlier, execution order, or leftover data in the CI environment.

For example, test A transitions order `ORDER-1` from `AWAITING_PAYMENT` to `PAID`; test B reuses `ORDER-1` intending to verify `PaymentCaptured` handling. Because the order is already `PAID`, the `status == PAID` predicate can evaluate to true **right before test B's listener even runs**. Test B passes falsely even though the event → listener path is broken.

**Resetting state in every scenario** means each scenario has independently established inputs, starting state, and observation environment—sufficient to run alone or alongside other scenarios without depending on previous test outcomes. It does not necessarily mean restarting the entire Spring context or spinning up a fresh physical database for every method; what matters is *isolating data and side effects that could alter a test's conclusion*.

This is the *State change* chapter of `SPRING_MODULITH_VERIFICATION_TESTING`: practicing `@ApplicationModuleTest`, events, databases, and integration testing, while using `ApplicationModules` and module dependency rules as a CI quality gate to catch both behavioral and architectural regressions.

After this lesson, you will be able to:

- Identify which components make up a scenario's **initial state**.
- Write fixtures that create **isolated, explicitly stated, and committed** data for each test.
- Distinguish test rollback from commits performed by asynchronous or `AFTER_COMMIT` listeners.
- Avoid shared data, implicit test ordering, and cleanup running before background work finishes.
- Use `Scenario.andWaitForStateChange(...)` to verify state transitions from an accurate baseline.
- Enforce data-isolation rules and module boundary checks in CI.

## 2. "State" Is More Than Just One Database Field

When resetting a scenario, do not merely set `Order.status = AWAITING_PAYMENT` and assume the environment is clean. State can include:

| Component | Example in an ordering system | Risk if not isolated |
| --- | --- | --- |
| **Domain data** | Order, payment, inventory reservation, receipt | New scenario reads records from a prior scenario. |
| **Identifiers and correlation** | `orderId`, `transactionId`, `eventId` | Listener updates wrong record; test passes from an unrelated event. |
| **In-flight events** | Async tasks, incomplete publications, message queues | Old event keeps running while a new test starts. |
| **Transactions and persistence context** | EntityManager, uncommitted fixtures, read snapshots | Listener cannot see data or reader sees stale state forever. |
| **Caches and read models** | Projections, application caches, replicas | Read API returns stale results even after DB updates. |
| **Shared resources** | Stock per SKU, account balances, business locks | Another test alters the scenario's preconditions. |
| **Time and configuration** | Clock, expiration dates, feature flags, retry policies | Behavior varies by time of day or previous test config. |
| **External systems** | Brokers, outbox, email fakes, HTTP stubs | Leftover side effects skew test outcomes. |

Not every scenario needs to reset every item. Identify **the states that actually participate in the scenario's contract**, then choose matching isolation: per-ID data, transactions/cleanup, test-double resets, Testcontainers, or isolated integration environments.

### 2.1. Baseline, Stimulus, and Oracle

An independent test needs three clear concepts:

- **Baseline:** what must be true *before* the stimulus, e.g., order X is `AWAITING_PAYMENT`, with no capture and no receipt.
- **Stimulus:** the behavior or event under test, e.g., `PaymentCaptured(orderId = X, transactionId = Y)`.
- **Oracle:** the evidence determining the outcome, e.g., public query API returns `PAID` with capture reference Y, matching amount, and no duplicate receipt.

```mermaid
flowchart TD
    A["Scenario starts"] --> B["Generate fresh ID, seed data, and commit"]
    B --> C["Verify baseline via read API"]
    C --> D["Trigger event/use case"]
    D --> E["Listener and transaction process"]
    E --> F["Re-read state by unique ID"]
    F --> G{"State + invariant satisfied?"}
    G -->|"Not yet, time left"| F
    G -->|"Yes"| H["Final assertions"]
    G -->|"Expired"| I["Timeout with diagnostic details"]
    H --> J["Cleanup or isolate after processing finishes"]
```

**Never skip baseline verification.** A predicate satisfied early because data from a previous scenario lingered is not proof that the current listener works.

## 3. Anti-Patterns That Create Inter-Test Coupling

### 3.1. Using a Single Entity or Static ID for the Entire Test Class

```java
// Anti-pattern: sharing a mutable domain object across multiple tests.
static UUID orderId = UUID.fromString(
        "00000000-0000-0000-0000-000000000123");

@BeforeAll
static void seedOneOrderForAllTests() {
    // Prepare one shared order and let every scenario reuse it.
}
```

The first test can move the order to `PAID`; the second no longer has its intended baseline. It passes in isolation, yet fails or passes falsely when the full suite runs.

**Alternative:** create a fresh order per scenario with its own ID; reuse the same *fixture builder function*, never the same *mutated record*.

### 3.2. Relying on JUnit Execution Order

```java
@Test
void createOrder() {
    // Create order, store ID in a test class field.
}

@Test
void capturedPayment() {
    // Assumes createOrder() already ran first.
}
```

JUnit must not be used as a workflow engine where tests pass state to one another. A test must run cleanly when invoked individually, when the runner reorders tests, and when CI shards the suite. If the problem genuinely represents a multi-step dependent workflow, place those steps **inside a single test scenario**, with fixtures and assertions at each necessary checkpoint.

### 3.3. Checking Only Final State Without Knowing the Starting Point

```java
scenario.publish(new PaymentCaptured(orderId, "TX-701"))
        .andWaitForStateChange(
                () -> queries.statusOf(orderId),
                status -> status.filter(s -> s == OrderStatus.PAID).isPresent());
```

This snippet can stop immediately if `orderId` was already `PAID` before the event. Verify `AWAITING_PAYMENT` before the stimulus and verify the correlation/transaction reference afterward. Better still, each scenario creates its own data rather than reading an ID from a shared variable.

### 3.4. "Cleaning Up" Data via Test Rollback While Listeners Commit Independently

A `@Transactional` test is normally rolled back by Spring Test upon completion. However, an `@Async` or after-commit listener can write in **a separate transaction** and commit outside the test's transaction. Rolling back the test transaction does not roll back those independent commits. Conversely, if an event listener requires `AFTER_COMMIT` while the test never commits the event-publishing transaction, the listener may **never be invoked**.

Therefore, do not assume "annotating a test with `@Transactional` automatically isolates everything" in asynchronous scenarios.

## 4. Defining Input Data with Semantically Clear Fixtures

Suppose the `orders` module owns orders and the `payments` module publishes `PaymentCaptured`. We want to verify that `orders`'s listener updates state upon receiving the event.

The following domain types are **application-defined illustrative examples**, not classes generated by Spring Modulith. Each `public` declaration belongs in its own Java file:

```java
// File: com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// File: com/example/shop/payments/events/PaymentCaptured.java
package com.example.shop.payments.events;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID orderId,
        String transactionId,
        BigDecimal amount,
        String currency) {}
```

```java
// File: com/example/shop/orders/OrderPaymentSnapshot.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentSnapshot(
        UUID orderId,
        OrderStatus status,
        BigDecimal expectedAmount,
        BigDecimal capturedAmount,
        String transactionId,
        String currency) {

    public boolean paidAndConsistent() {
        return status == OrderStatus.PAID
                && expectedAmount != null
                && capturedAmount != null
                && capturedAmount.compareTo(expectedAmount) == 0
                && transactionId != null && !transactionId.isBlank()
                && currency != null && !currency.isBlank();
    }
}
```

```java
// File: com/example/shop/orders/OrderQueries.java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderQueries {
    Optional<OrderPaymentSnapshot> paymentOf(UUID orderId);
}
```

`OrderPaymentSnapshot` is a public DTO owned by the `orders` module. Module tests or integration tests read state via `OrderQueries` instead of importing a repository from another module's `orders.internal` package.

**Key point on money:** use `BigDecimal.compareTo(...)` to compare numeric values; `125000.0` and `125000.00` should not become two different amounts just because of scale. Tests still need to verify currency codes against the expected currency.

### 4.1. Fixtures Should Accept Key Domain Inputs as Parameters

Instead of an opaque helper like `seedEverything()`, use a fixture API with clear intent:

```java
public interface OrderFixture {
    UUID createAwaitingPaymentAndCommit(
            BigDecimal totalAmount, String currency);
}
```

This lets each scenario explicitly define its amount, currency, and starting state, without relying on global seeds or uncontrolled randomness. Use the `AndCommit` name only when the implementation genuinely performs a **full commit before returning**.

## 5. Creating Committed Fixtures in an Independent Transaction

For listeners running on another thread or transaction, input records must be ready to read. A `saveAndFlush(...)` call inside an uncommitted transaction is **not enough**. Example test-support implementation of `OrderFixture` using `TransactionTemplate`:

```java
// Example inside a test-support package authorized to access the repository
// of the orders module itself; do not put this repository into the public API.
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

final class JpaOrderFixture implements OrderFixture {

    private final OrderRepository repository;
    private final TransactionTemplate transactions;

    JpaOrderFixture(
            OrderRepository repository,
            PlatformTransactionManager transactionManager) {

        this.repository = repository;
        this.transactions = new TransactionTemplate(transactionManager);
        this.transactions.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    @Override
    public UUID createAwaitingPaymentAndCommit(
            BigDecimal amount, String currency) {

        return transactions.execute(status -> {
            UUID id = UUID.randomUUID();
            OrderEntity order = OrderEntity.awaitingPayment(
                    id, amount, currency);

            repository.save(order);
            return id;
        });
    }
}
```

`OrderRepository`, `OrderEntity.awaitingPayment(...)`, and the domain methods above are **project-assumed**. This is an example fixture implementation, not a standalone runnable class without the repository, entity, and test bean registration. Place test-support classes inside the data-owning module or use an appropriate public command API; never let a consumer module import `orders`'s internal repository.

`TransactionTemplate.execute(...)` starts a new transaction with `PROPAGATION_REQUIRES_NEW`. Once the callback returns normally, that transaction commits before `execute(...)` returns; if the callback throws, the transaction rolls back. This does not depend on whether the outer test has a transaction, though it has a consequence: committed data **is not automatically rolled back** with the test's transaction.

**Prefer simpler designs when applicable:** if the test method is not wrapped in `@Transactional`, a `@Transactional` fixture on a Spring bean invoked via proxy can also create/commit data cleanly. `REQUIRES_NEW` is a technique when an isolated transaction commit is needed, not something to attach to every production service.

### 5.1. Registering the Fixture in the Test Context

Test helpers in `src/test/java` are not necessarily component-scanned automatically like application beans. You can declare the bean in `@TestConfiguration` and import it into tests:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

@TestConfiguration(proxyBeanMethods = false)
class OrderFixturesConfiguration {

    @Bean
    OrderFixture orderFixture(
            OrderRepository orders,
            PlatformTransactionManager manager) {

        return new JpaOrderFixture(orders, manager);
    }
}
```

The configuration class and repository must reside in **valid packages/visibility** to compile. If a repository belongs to another module that the test is forbidden to depend on, replace it with a fixture using a public API or build integration-test setup in the owning module. Never make an internal repository `public` just so another module's test can seed data.

## 6. A Complete Scenario Always Checks the Baseline

The sample test below lives inside the `orders` module. The `PaymentCaptured` listener, query adapter, and database must be present in the test context. `@Import` brings the test-support fixture into the context:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
@Import(OrderFixturesConfiguration.class)
class PaymentScenarioIsolationTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries queries;

    @Test
    void capturedPaymentStartsFromFreshAwaitingOrder(Scenario scenario) {
        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId = fixture.createAwaitingPaymentAndCommit(
                amount, "VND");

        // Baseline: this order has not received any capture from any scenario.
        OrderPaymentSnapshot before = queries.paymentOf(orderId)
                .orElseThrow();

        assertThat(before.status())
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);
        assertThat(before.capturedAmount()).isNull();
        assertThat(before.transactionId()).isNull();

        // Stimulus: ID and data dedicated to the current scenario.
        scenario.publish(new PaymentCaptured(
                        orderId, "TX-701", amount, "VND"))
                .andWaitAtMost(Duration.ofSeconds(5))
                .forStateChange(
                        () -> queries.paymentOf(orderId),
                        value -> value.filter(
                                OrderPaymentSnapshot::paidAndConsistent)
                                .isPresent())
                .andVerify(value -> {
                    OrderPaymentSnapshot paid = value.orElseThrow();
                    assertThat(paid.orderId()).isEqualTo(orderId);
                    assertThat(paid.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(paid.capturedAmount())
                            .isEqualByComparingTo(amount);
                    assertThat(paid.transactionId())
                            .isEqualTo("TX-701");
                    assertThat(paid.currency()).isEqualTo("VND");
                });
    }
}
```

This example is **not yet a directly runnable project** because the illustrative application's fixture, entity, repository, and event listener types must be implemented. The key lies in **ordering and responsibilities**:

1. **Create fresh** records with an ID never used by another scenario.
2. **Commit** the baseline so listeners and readers in other transactions can observe it.
3. **Assert baseline** through the read API before publishing the event.
4. **Publish stimulus** carrying the test's own correlation ID and data.
5. **Poll fresh state** from the public query API without holding an old JPA entity.
6. **Assert invariants** of the target state.
7. **Clean up or isolate side effects** after processing finishes, matching your test environment strategy.

Spring Modulith's `Scenario` **does not automatically reset all tables, queues, or caches** just because you call `scenario.publish(...)`. Data setup and isolation remain the responsibility of test design.

### 6.1. Why Waiting for Just Any Value Is Not Enough

If the predicate is merely `snapshot -> snapshot.isPresent()`, the order already exists at the baseline so the scenario can exit immediately. If it waits only for `status == PAID`, the test could pass on leftover state from an old test or right status from the wrong transaction.

Use **fresh ID + explicit baseline + business predicate + correlation assertions**:

```java
value -> value.filter(OrderPaymentSnapshot::paidAndConsistent)
              .isPresent()
```

and inside `andVerify(...)`, cross-check `orderId`, `transactionId`, amount/currency. These are two complementary lines of defense: independent fixtures prevent data contamination; predicates and verification prove current behavior.

## 7. Multiple Scenarios in the Same Test Class Must Never Share State

Suppose you need to test both successful capture and declined capture. Each scenario creates its own initial order:

```java
@Test
void successfulCapture(Scenario scenario) {
    UUID id = fixture.createAwaitingPaymentAndCommit(
            new BigDecimal("99000.00"), "VND");

    assertThat(queries.paymentOf(id).orElseThrow().status())
            .isEqualTo(OrderStatus.AWAITING_PAYMENT);

    scenario.publish(new PaymentCaptured(
                    id, "TX-702", new BigDecimal("99000.00"), "VND"))
            .andWaitForStateChange(
                    () -> queries.paymentOf(id),
                    state -> state.filter(
                            OrderPaymentSnapshot::paidAndConsistent)
                            .isPresent())
            .andVerify(state ->
                    assertThat(state.orElseThrow().status())
                            .isEqualTo(OrderStatus.PAID));
}

@Test
void rejectedCapture(Scenario scenario) {
    UUID id = fixture.createAwaitingPaymentAndCommit(
            new BigDecimal("76000.00"), "VND");

    // PaymentDeclined is an example event with its own application listener.
    scenario.publish(new PaymentDeclined(id, "TX-703", "DECLINED"))
            .andWaitForStateChange(
                    () -> queries.paymentOf(id),
                    state -> state.filter(s ->
                            s.status() == OrderStatus.PAYMENT_FAILED)
                            .isPresent())
            .andVerify(state ->
                    assertThat(state.orElseThrow().status())
                            .isEqualTo(OrderStatus.PAYMENT_FAILED));
}
```

`PaymentDeclined` is a hypothetical application event requiring a handler updating `PAYMENT_FAILED` in the test context. The two tests do not read or write the same `orderId`; they can run individually or in any order.

If fixtures differ only by ID while both tests **contend for the same finite SKU inventory, the same receiving account, or the same quota**, they can still affect each other. When preparing baselines, isolate the business resources actually used by handlers as well.

### 7.1. A Prior Test Must Not Be a Precondition for a Later Test

A useful check: try running only the `rejectedCapture()` method. If the outcome depends on `successfulCapture()` having run first, the scenario is not self-contained. Do not "fix" it with `@TestMethodOrder` unless it is an intentional workflow test and does not pretend the tests are independent.

## 8. Test, Listener, and Fixture Transactions: Distinct Commit Paths

Distinguish:

- **Transaction T-fixture:** writes starting data and commits.
- **Transaction T-event:** use case publishes event, potentially committing before an `AFTER_COMMIT` listener runs.
- **Transaction T-listener:** listener updates the aggregate and commits.
- **Transaction T-reader:** query API reads committed values for predicate evaluation.

```mermaid
sequenceDiagram
    participant Test
    participant Fixture
    participant DB
    participant Publisher
    participant Listener
    participant Reader

    Test->>Fixture: createAwaitingPaymentAndCommit()
    Fixture->>DB: INSERT Order AWAITING_PAYMENT
    Fixture->>DB: COMMIT T-fixture
    Test->>Reader: Read baseline by orderId
    Reader->>DB: SELECT
    DB-->>Test: AWAITING_PAYMENT
    Test->>Publisher: publish PaymentCaptured
    Publisher-->>Listener: Event after matching dispatch/commit
    Test->>Reader: Poll state
    Reader->>DB: SELECT
    DB-->>Test: AWAITING_PAYMENT
    Listener->>DB: UPDATE Order PAID
    Listener->>DB: COMMIT T-listener
    Test->>Reader: Re-poll by orderId
    Reader->>DB: SELECT
    DB-->>Test: PAID
```

The diagram shows one possible execution order with an asynchronous listener, not a rule that every system always follows this exact sequence.

### 8.1. The `@Transactional` Pitfall on Test Methods

A test method wrapped entirely in `@Transactional` is typically rolled back by Spring Test when finished. If an event is published inside that uncommitted test transaction, a `@TransactionalEventListener(phase = AFTER_COMMIT)` listener may never run; if the fixture uses `PROPAGATION_REQUIRED`, it may join the test's transaction instead of committing independently.

**Preference:** do not wrap an entire test waiting for async/after-commit listeners in `@Transactional` if that blurs commit boundaries. When a transaction is needed to seed data, run a separate transaction that finishes before the stimulus. If using `TestTransaction` in Spring tests to explicitly end a test transaction, design every commit/rollback point and cleanup step deliberately; that is a specialized technique, not the default.

### 8.2. The `saveAndFlush(...)` Pitfall

```java
repository.saveAndFlush(order);
```

This call may push SQL to the database, yet **is not equivalent to commit**. Another listener thread may still not see the order, and after-commit events have not reached the listener invocation phase. If a test times out, verify actual transaction commits rather than just searching logs for `flush`.

### 8.3. The State Reader Also Needs Fresh Observations on Each Poll

If a test holds onto a JPA entity from before the listener updates:

```java
OrderEntity cached = repository.findById(orderId).orElseThrow();

scenario.publish(event)
        .andWaitForStateChange(cached::isPaid, done -> done);
```

then each poll may keep querying **the exact same object**. A stale JPA persistence context or long-lived snapshot transaction can likewise cause stale reads on re-query. Use a fresh query/projection from the public API with appropriate transaction/isolation settings, rather than letting the supplier depend on a baseline object.

## 9. Post-Scenario Cleanup: Timing Matters More Than the Statement

Generating unique data per scenario does not mean you can skip cleanup. Over long suite runs, leftover seed data and publications can bloat the DB, increase latency, cause constraint conflicts, or interfere with retry processors.

However, **premature** cleanup is even more dangerous: the test publishes an event, times out, and `@AfterEach` deletes the order while the listener is still running. The listener then reads a missing record and throws exceptions, polluting subsequent tests.

| Strategy | When suitable | Limitations / points to remember |
| --- | --- | --- |
| **Unique ID per scenario** | Most DB/event tests. | Isolates records, yet does not clean DB/cache/brokers automatically. |
| **Test transaction rollback** | Synchronous CRUD tests where all writes share one transaction. | Does not undo commits in async listeners/other transactions; after-commit may not trigger. |
| **Cleanup by ID after work completes** | Suites with controlled side effects. | Must handle deletion order and transactions; timeouts may leave running tasks. |
| **Reset schema/data between test classes or suites** | Integration tests that cannot fully isolate by ID. | Higher cost; can conflict under parallel execution. |
| **Isolated Testcontainers/DB** | Real DB integration and strict persistence constraints. | A container is often reused across tests; not clean per method by default. |
| **Reset fake/stub/broker/clock per test scope** | Behavior involving external state or caches. | Must check pending listeners and corresponding transactions. |
| **`@DirtiesContext` when genuinely needed** | Tests intentionally mutating Spring context configuration or bean state. | Rebuilds context; **does not clean out-of-process DBs**; expensive. |

If a test fails before the handler finishes, a safe option for the suite is isolating environments at the class/suite level so dirty data is not reused by later tests, while logging pending publications/tasks. Never arbitrarily delete data while a worker is still using it.

### 9.1. A Responsible Cleanup Process

1. Identify every resource a scenario can modify: orders, receipts, ledgers, outbox/registry, caches, queues.
2. Tie side effects to a unique `orderId`/transaction ID so they remain traceable.
3. Wait for an **appropriate completion signal** before cleaning up, rather than relying on arbitrary sleeps.
4. Delete data in an order respecting foreign keys and transactions, or discard an isolated test environment.
5. For non-DB side effects, scope test doubles/brokers/Testcontainers separately or reset via supported mechanisms.
6. When cleanup fails, report the error with diagnostic details instead of silently swallowing exceptions.

Cleanup inside `@AfterEach` is appropriate when the scenario guarantees related tasks finished before the test exited. That is not guaranteed merely because **one** `PAID` predicate became true if other asynchronous steps are still running.

## 10. Isolating Data When Tests Run in Parallel

Two tests using different IDs can still interfere with each other through **shared resources**:

- Both reserve the same SKU with finite stock.
- Both use the same `transactionId` hitting a unique constraint.
- Both write to the same cache key or share a topic/consumer group.
- Both mutate a feature flag or global fake clock.
- One runs `TRUNCATE` on a table while the other is running.

For tests capable of running in parallel, prefer a **per-test data namespace**: unique `orderId`, unique test SKU, unique test account/tenant, unique correlation ID. When a global resource cannot be partitioned, serialize execution or use completely isolated environments instead of hoping the scheduler picks a friendly order.

For example:

```java
UUID orderId = UUID.randomUUID();
String sku = "SKU-TEST-" + orderId;
String transactionId = "CAPTURE-" + orderId;
```

Generated test values can be logged into failure messages for replay and investigation; never reuse a single static value across every invocation. Using UUIDs does not replace unique constraints or concurrency control in the application.

### 10.1. Parallel Execution vs. Test Independence

**Independent:** a test's outcome does not depend on another test's data or ordering.

**Parallel-safe:** beyond independence, two concurrent tests do not contend for resources that alter each other's conclusions.

A suite can be independent when run sequentially yet unsafe in parallel. Decide parallel-execution policies based on real shared resources, not just because tests have different names.

## 11. Time, Randomness, and Reproducible Inputs

Not every scenario input lives in the DB. If business rules depend on time (for example, an order expires after 15 minutes), calling `Instant.now()` directly across code causes test outcomes to vary with the environment.

A solid strategy is injecting `Clock` into domain services and using a controllable clock in tests:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-01-15T10:00:00Z"), ZoneOffset.UTC);
```

This is a **clock setup example**. For the service to use it, configure a corresponding `Clock` bean in the test context or pass it via constructor injection per application design. If multiple tests share a mutable clock bean and advance time independently, they can still pollute each other; an immutable clock scoped per test is usually easier to reproduce.

Regarding randomness, avoid picking random amounts or SKUs without recording the inputs. Use business-meaningful test data, generate unique IDs, and print IDs in logs on failure. "Reproducible" means **able to reconstruct the exact same preconditions and behavior**, not necessarily reusing the exact same literal ID across every run.

## 12. Event Publication Registry and Queues Are Also State to Account For

Spring Modulith supports the Event Publication Registry to track configured publications, including incomplete publications and reprocessing. If an earlier test leaves behind an incomplete publication, a resubmission/retry sweep can fire the old event while a new scenario is running.

Therefore:

- Keep `eventId`/`transactionId` distinct across scenarios.
- Check the scope/persistence of the Event Publication Registry configured in tests.
- When retries are needed, verify the **completion checkpoint** and listener idempotency.
- Never assume every completed publication means all read models have converged.
- Clean up test publications via infrastructure-supported mechanisms, avoiding wiping registry rows while listeners are still active.

Similarly for external brokers: consumer groups, partitions, topics, and leftover messages need an isolation strategy. Testcontainers can provide real brokers/DBs for integration tests, yet do not automatically guarantee clean queues between two test methods sharing the same container.

### 12.1. When Replaying Events, How Must the Baseline Differ?

An **idempotency** test intentionally sending the same event again is an intentional exception to the "unique ID per scenario" rule: within *the same scenario*, the replayed event must carry **the same idempotency key** to test deduplication.

Exact rule:

- Across **two independent scenarios**: generate different aggregate/correlation IDs.
- Inside **one duplicate-handling scenario**: intentionally reuse the event ID/transaction ID per the retry contract.
- Before asserting "not written twice", obtain a reliable signal that the replay finished processing; the `PAID` status from the first delivery is not enough.

## 13. Reproducing Failure and Rollback Scenarios

Scenarios are not limited to happy paths. For a payment flow, different starting states may be needed:

| Scenario | Independent baseline | Stimulus | Main expectation |
| --- | --- | --- | --- |
| Valid capture | Fresh order in `AWAITING_PAYMENT`; no capture yet. | `PaymentCaptured` with right amount/currency. | `PAID` with accurate reference and amount. |
| Declined payment | Fresh order in `AWAITING_PAYMENT`. | `PaymentDeclined` with valid reason. | `PAYMENT_FAILED`, no successful receipt created. |
| Event with wrong order ID | Order A exists; event targets non-existent B. | Event for B. | A does not move to `PAID`; handler reports/handles error per contract. |
| Listener rollback | Fresh order; handler transaction intentionally fails. | `PaymentCaptured`. | No `PAID` state committed; test receives appropriate error evidence. |
| Duplicate event | Fresh order, event not yet handled. | Emit same event twice in **one test**. | Valid state, no duplicate side effects. |
| Two concurrent events | Two separate orders, or same order for concurrency testing. | Emit concurrent events. | Invariants/locking hold and no lost updates. |

For **negative assertions** like "no receipt created", you need a synchronization point strong enough to know the handler finished or the failed transaction completed; reading right after publish can falsely pass simply because the worker hasn't run yet. Avoid fixed `Thread.sleep(...)` to assume processing finished.

If the test expects the listener to roll back and state to remain unchanged, `Scenario.andWaitForStateChange(...)` waiting for `PAID` is not an appropriate oracle, since it will only time out. Check exceptions/publication errors, transaction outcomes, or terminal failure signals according to the application contract, then verify state stayed intact once execution genuinely finished.

## 14. Module Boundaries: Internal Fixtures and Public Assertions

Spring Modulith's goal is keeping dependencies intentional. For tests inside the `orders` module, a test-support fixture may use **the owning module's own** repository to seed specialized data; however, tests outside the module must not import `orders.internal.OrderRepository`.

You can organize as follows:

- **Module-internal setup:** fixture works with aggregates/repositories owned by the module; used only by tests of that module.
- **Cross-module setup:** use a public command API or a cleanly designed, authorized integration-test fixture without adding invalid production dependencies.
- **Contract assertions:** read through `OrderQueries.paymentOf(orderId)` or related public APIs.
- **Event paths:** listeners depend on published event types; subpackages can be exposed with `@NamedInterface` if needed.
- **Structural verification:** run `ApplicationModules.verify()` in CI to catch rule-violating dependencies.

Example boundary test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundariesTests {

    @Test
    void dependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative application class. When a project uses `@ApplicationModule(allowedDependencies = ...)` and `@NamedInterface`, those rules restrict permitted dependencies. A passing state test **does not prove** code refrained from accessing `internal` packages improperly; architecture tests and behavioral tests complement each other.

## 15. When to Reuse the Spring Context and When to Reset

Spring Test can cache and reuse the application context across multiple tests, reducing startup overhead. This **does not mean the database or mutable bean state is reset** between methods.

| Artifact | Reusable? | What must be isolated |
| --- | --- | --- |
| Spring application context | Yes, if configuration is compatible. | Mutable singletons/test doubles/caches causing cross-test pollution. |
| Database schema | Yes, if fixtures/cleanup isolate data. | Records and constraints/locks per scenario's data. |
| Testcontainer database | Yes, per class/suite per test policy. | Leftover data inside container and pending transactions. |
| Event publisher/listener beans | Yes, if stateless or appropriately reset. | Internal queues, callbacks, pending work, counters. |
| Public query adapter | Yes, if it reads fresh state each poll. | Caches, transaction snapshots, or ID-scoped data. |
| Fixture API | Yes, as a **data factory function**. | Never reuse **already-mutated entities/IDs**. |

`@DirtiesContext` helps when a test alters Spring context state beyond safe reuse. Yet it is expensive and does not automatically clean data in external databases. Prefer per-scenario data, idempotent fixtures, and deliberate cleanup before reaching for full context resets.

## 16. Diagnosing Tests That Fail Only in the Full Suite or in CI

A hallmark of non-reproducible state is **a test that passes in isolation yet fails or passes falsely when run together**.

| Symptom | Likely hypothesis | Priority check |
| --- | --- | --- |
| Test passes immediately after publish | Reused ID; baseline already in target state. | Assert baseline before stimulus; generate unique business ID. |
| Test fails only when full class runs | Previous test method mutated fixture, cache, or DB. | Run method alone/reorder; locate shared mutable state. |
| Listener does not see new order | Uncommitted fixture; event ran in another transaction. | Verify actual commit, not just `flush`. |
| Order A's state changes while test B runs | Shared ID, shared SKU/account, or wrong event correlation. | Log ID per scenario; isolate shared resources. |
| CI times out occasionally | Lingering async tasks, premature cleanup, busy DB, ungrounded timeout. | Measure event → commit → visible and queue status. |
| Later test fails with unique constraint | Leftover receipt/publication/`transactionId` from prior test. | Seed unique IDs, cleanup, and per-scenario unique keys. |
| DB is right yet reader still sees old state | Stale JPA persistence context/cache/snapshot. | Query fresh snapshot with proper transaction. |
| Side effects remain after test rollback | Listener committed in another transaction. | Design independent cleanup for async commits. |
| Changing test order changes outcomes | Hidden dependency between scenarios. | Separate baseline and stimulus; remove shared global state. |
| Duplicate-event test passes too early | Read state already achieved from first delivery. | Wait for replay-completion signal before asserting side effects. |

Useful facts to capture on timeout: test/scenario name, `orderId`, `transactionId`, observed baseline, published event, listener/transaction commit, last state observed by supplier, timeout, and pending publications. Never log real payment credentials or sensitive personal data.

## 17. CI Quality Gate for Reproducibility

Make scenario independence a review and pipeline criterion:

1. **Architecture verification:** `ApplicationModules.of(...).verify()` checks the dependency graph, public APIs/named interfaces, and allowed dependencies.
2. **Module tests:** `@ApplicationModuleTest` verifies event → state with unique-ID fixtures, commits, and baseline assertions.
3. **Integration tests:** use real DB/broker/executor as needed, isolating publications and cleaning up side effects.
4. **Isolated execution:** critical tests must pass when selecting just that single method, without relying on another test to prepare state.
5. **Full-suite execution:** catches cross-scenario state contamination, data constraints, or cache pollution.
6. **Parallel verification when enabled:** avoid shared resources capable of altering test conclusions.
7. **Actionable failures:** timeouts, assertions, or architecture violations fail CI, retaining enough information to reproduce.

For a Gradle project with JUnit tests configured in the `test` task, you can use:

```bash
./gradlew test
```

If integration tests belong to a separate task, the pipeline must run that task too. Never use unconditional retries to mask flaky tests; track down shared data, broken transaction boundaries, or improper cleanup.

### 17.1. Pre-Merge Review Checklist

- Does the scenario generate **fresh** aggregates and its own correlation IDs?
- Does the fixture genuinely commit before the listener needs to read?
- Does the test assert the unprocessed baseline before publishing the event?
- Does the predicate wait for **target state and invariants** rather than merely `isPresent()`?
- Does the test observe through a boundary-compliant public API?
- Can any async transaction or listener continue running after the test finishes or times out?
- Might cleanup accidentally delete data while another worker is still processing?
- Are there caches, queues, registries, clocks, or global resources that need resetting?
- Is the test stable when run alone, in the suite, and (if enabled) in parallel?
- Does CI run both module structural tests and behavioral tests?

## 18. Practice Exercises

**Exercise A — Detecting a shared baseline:** write two tests sharing one static order, letting the first transition it to `PAID`. Observe that the second can pass before its listener runs. Fix by creating a fresh order per scenario and asserting `AWAITING_PAYMENT` before the stimulus.

**Exercise B — Fixture transactions:** build a fixture that only calls `saveAndFlush(...)` inside the test transaction alongside an `AFTER_COMMIT` listener. Explain why the listener may not run or see the data. Move the fixture to an explicitly committed transaction and re-verify.

**Exercise C — Isolated vs. full-suite runs:** run the declined-payment test alone, then run the full class. If outcomes differ, locate shared state (ID, inventory, cache, test double). Refactor until execution order does not affect results.

**Exercise D — Stale state reader:** hold an `OrderEntity` from before the stimulus, use a getter inside the supplier, and compare against `OrderQueries.paymentOf(id)` on each poll. Explain the risks of JPA persistence contexts and transaction snapshots.

**Exercise E — Premature cleanup:** in an isolated exercise environment, simulate a slow async listener alongside `@AfterEach` deleting the order. Spot the race causing errors, then introduce an appropriate synchronization point or isolation strategy before cleanup. Do not fix with arbitrary `Thread.sleep`.

**Exercise F — Parallel resources:** create two tests with separate order IDs yet sharing the same finite-stock SKU, and run them in parallel. Observe the interference, then update fixtures to use unique SKUs/stock or isolated environments.

**Exercise G — Duplicate events:** within a single scenario, publish an event with one idempotency key twice. After confirming the second processing finished, verify ledger entry/receipt counts did not increase. Explain why an existing `PAID` status alone is insufficient.

**Exercise H — Architecture and CI:** add `ApplicationModules.verify()` and module tests to the pipeline. Temporarily introduce a dependency on `orders.internal` from another module on a learning branch, verify the gate catches it, and revert the change.

**Passing criteria:** every scenario has explicit, self-constructed, committed starting data; zero test-order dependency; proper handling of async side effects, caches, queues, and cleanup; all assertions scoped by ID and domain state; and quality gates catch both boundary and behavioral defects.

## 19. Takeaways and References

**Resetting state in every scenario is more than resetting an enum.** It means establishing an **independent, observable starting point**: fresh business IDs, accurate domain data, committed transactions, and events/side effects uncontaminated by other tests. `Scenario` coordinates behavior and waits for state; it **does not replace fixtures, transaction isolation, cleanup, or test-environment strategy**.

A strong test always knows **what the state is before publishing the event**, **which exact ID the event targets**, and **which state and invariants the public API must return after processing**. Pairing these tests with `ApplicationModules.verify()` and CI quality gates ensures that refactoring listeners, databases, or module bootstrapping exposes real regressions instead of flaky shared-data failures.

References:

- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and state changes.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners and the Event Publication Registry.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and dependency rules.
- [Spring Framework — TestContext Framework: Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): test transactions, rollbacks, and transaction boundaries.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener`, `AFTER_COMMIT`, and commits.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): `REQUIRED` and `REQUIRES_NEW`.
- [Testcontainers for Java](https://java.testcontainers.org/): isolated database/broker infrastructure for integration testing.
