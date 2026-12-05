# Running Parallel Tests Safely in Spring Modulith

## 1. Why Is Parallel Execution a Test of Architecture and Isolation?

A Spring Modulith test suite can pass cleanly when JUnit executes tests sequentially one by one, yet fail when CI runs multiple tests concurrently. The bug does not necessarily reside in business logic: two scenarios might modify the same test record, share a listener recorder, share a Kafka consumer group, or one test might trigger `@DirtiesContext` while another test is still using beans from that context.

Suppose two tests receive the `PaymentCaptured` event:

- Test A creates order A, publishes event A, and waits for A to become `PAID`.
- Test B creates order B, publishes event B, and waits for B to become `PAID`.
- Both reuse the same `transactionId = "TX-001"` or a static recorder to capture events.
- Both listeners run on an executor and update the database in independent transactions.

When run sequentially, a duplicate transaction ID or leftover state may go unnoticed. When run in parallel, one test can observe the other's event, hit a unique constraint violation, or exceed its timeout because the other test holds a lock. If assertions only check "there is a `PAID` order," the test might even **falsely pass**.

**Running parallel tests safely** is not merely flipping `parallel=true`. It means designing **data, resource, transaction, event, executor, and context boundaries** independently enough that scenarios never interfere with one another, while retaining the ability to test real race conditions that production can encounter.

This lesson belongs to the *Test isolation* chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` unit. The unit builds skills in verifying Spring Modulith architectural boundaries with `ApplicationModules` and dependency rules; practicing `@ApplicationModuleTest`, event testing, database testing, integration testing, and building CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you can:

1. Distinguish **JUnit parallel execution**, **Gradle/JVM forks**, **application async threads**, and **multiple CI jobs**.
2. Use `@Execution`, `@ResourceLock`, and `@Isolated` at the right coordination scope.
3. Design fixtures and assertions independent of ordering or another test's data.
4. Identify the limits of `@Transactional`, the Spring TestContext cache, and `@DirtiesContext` under concurrent runs.
5. Isolate the Event Publication Registry, broker consumers, executors, and post-commit side effects.
6. Write `@ApplicationModuleTest` with `Scenario` waiting on the state of **the exact aggregate/event**.
7. Implement parallel CI with resource limits, diagnostic logs, and structural verification via `ApplicationModules.verify()`.

## 2. Parallelism Happens at Multiple Distinct Layers

Before configuring anything, determine **who is running concurrently with whom**.

| Layer | Example Mechanism | What Is Shared? | What Locks Can Coordinate? |
| --- | --- | --- | --- |
| **Test methods in one JUnit engine** | JUnit Jupiter parallel methods | JVM, static state, possibly Spring context | `@ResourceLock`/`@Isolated` within the relevant Jupiter scheduler |
| **Test classes in one JUnit engine** | Parallel classes | JVM, TestContext cache, datasource/broker if shared | JUnit resource locks if all involved tests declare them accurately |
| **Multiple Gradle test workers/JVMs** | `maxParallelForks` | Do not share Java static fields; may share DB, broker, files, or ports | JUnit resource locks **do not** coordinate across JVMs |
| **Multiple CI jobs/agents** | Matrix builds, shards | May share test services if misconfigured | Requires separate namespaces/environments or distributed coordination |
| **Application executors** | `@Async`, `TaskExecutor`, schedulers | Spring beans, DB, event registry, queues | JUnit locks **do not stop** background tasks after a method finishes |
| **External consumers** | Kafka/RabbitMQ workers, service processes | Topics/queues, offsets, DB, registry | Requires infrastructure isolation rather than JUnit annotations |

```mermaid
flowchart TD
    CI["CI pipeline"] --> JVM1["Gradle test JVM 1"]
    CI --> JVM2["Gradle test JVM 2"]
    JVM1 --> T1["JUnit test A"]
    JVM1 --> T2["JUnit test B"]
    JVM2 --> T3["JUnit test C"]
    T1 --> CTX["Spring context cache in JVM 1"]
    T2 --> CTX
    T1 --> EXEC["@Async executor"]
    T2 --> EXEC
    T1 --> DB[("Shared test database")]
    T2 --> DB
    T3 --> DB
    EXEC --> DB
    T1 --> BROKER["Kafka / RabbitMQ"]
    T3 --> BROKER
```

A resource lock enforced by JUnit in JVM 1 can coordinate test A and B when both declare that lock. It **does not** block test C in JVM 2, nor wait for `@Async` tasks A submitted to an executor.

### 2.1. Concurrency and Parallelism Are Different

*Concurrency* means multiple activities can make progress interleaved; *parallelism* means they can execute simultaneously across multiple workers/cores. Test isolation must hold under both. A race can appear even on a single CPU core when threads context-switch between two operations.

A test **deliberately firing two concurrent requests against the same aggregate** is a concurrency test. That differs from **two independent tests accidentally sharing an aggregate**. The former is essential for verifying idempotency, locking, or invariants; the latter is a test setup bug.

## 3. Core Rule: Independence in Inputs and Observations

An independent scenario must answer:

1. **Baseline:** What data exists right before the stimulus? Did the test itself create and commit it, or did it come from shared state?
2. **Identity:** What scope do `orderId`, `eventId`, `transactionId`, `tenantId`, SKU, and message correlation belong to?
3. **Stimulus:** Who publishes the event or calls the use case, and under what transaction boundary?
4. **Reader:** Which API/module does the assertion read **the exact ID** through, and in which transaction/snapshot?
5. **Completion:** When do handlers/consumers genuinely finish, including retries or downstream side effects?
6. **Cleanup:** Who is authorized to clean the DB/queue/registry, and are old tasks guaranteed to have stopped accessing it?

In parallel tests, leaving any of these six questions unanswered means adding more workers only makes failures harder to trace.

### 3.1. "Generating a Fresh UUID" Is Necessary but Insufficient

Each test should use its own business IDs and event IDs:

```java
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
String transactionId = "CAPTURE-" + eventId;
String sku = "SKU-TEST-" + orderId;
```

Yet two separate order IDs can still **contend over the same default inventory SKU**, same quota, same payment account, or same Kafka group. Isolate *contendable business and infrastructure resources*, not just primary keys.

### 3.2. A Test Must Not Read a Global Oracle

Anti-pattern:

```java
assertThat(orderRepository.findAll())
        .anyMatch(order -> order.getStatus() == PAID);
```

This test can pass because of another test's order. Better, the test retains the ID from its fixture and checks that exact record:

```java
assertThat(orderQueries.statusOf(orderId))
        .contains(OrderStatus.PAID);
```

The same holds for events/registries/brokers: never assert "some event exists," but verify the exact `eventId`, listener target, payload, and transaction key.

## 4. JUnit Jupiter: Configuring Controlled Parallel Execution

JUnit Jupiter supports parallelism, though **enabling parallelism** and **specifying execution modes** are two steps that require reading the project's configuration accurately.

Example Jupiter configuration in `src/test/resources/junit-platform.properties` (illustrative; this lesson does not create this file):

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

In this example, eligible methods/classes can run in parallel and Jupiter uses the fixed parallelism strategy. **`parallelism=4` does not guarantee at most four threads across the entire process:** threads from Spring executors, schedulers, Gradle workers, and external systems are separate layers. Depending on configuration and the JUnit scheduler, actual thread counts may also be governed by other conditions.

When rolling out initially, start with moderate worker counts, monitor CPU, DB connection pools, locks, and latency before scaling up.

### 4.1. `@Execution(CONCURRENT)` and `@Execution(SAME_THREAD)`

A test class can specify its policy:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
class StatelessPolicyTests {

    @Test
    void validatesPaymentAmount() {
        // Uses no shared mutable fixture.
    }

    @Test
    void validatesDeadline() {
        // Independent from the remaining methods.
    }
}
```

For tests that must run sequentially:

```java
@Execution(ExecutionMode.SAME_THREAD)
class LegacyMutableFixtureTests {

    @Test
    void caseOne() {}

    @Test
    void caseTwo() {}
}
```

**Limitation:** `SAME_THREAD` primarily governs execution mode within the Jupiter hierarchy; it is not a global mutex across all test classes/workers, and does not block application background callbacks. When a test shares resources with other classes, use proper ownership/resource locks or environment isolation at the right level.

### 4.2. `PER_CLASS` Lifecycle and `MethodOrderer`

JUnit Jupiter defaults to creating a fresh test instance per method. With `@TestInstance(PER_CLASS)`, methods in the class can share **instance fields**. Ordered methods also follow specific execution-mode rules; in many configurations, Jupiter does not automatically run them concurrently unless explicitly configured.

Do not enable `@Execution(CONCURRENT)` on a `PER_CLASS` class holding a mutable `List<Event> seen` field without knowing how it is reset/isolated. Never use test ordering as a synchronization or data-setup mechanism.

## 5. `@ResourceLock`: Locking the Right Logical Resource

When a resource **cannot be immediately separated** across a group of legacy tests, JUnit Jupiter offers `@ResourceLock`. Tests declaring the same resource name can be coordinated by the scheduler in read/write modes.

Example of a test group temporarily sharing a fake gateway registry:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
        value = "legacy:shared-gateway-registry",
        mode = ResourceAccessMode.READ_WRITE)
class LegacyGatewayRegistryTests {

    @Test
    void changesGatewayMode() {
        // Modifies this resource only under the resource lock.
    }
}
```

In any other test touching the same global registry, declare **the exact same lock name**. If one class declares it and another omits it, there is no full coordination guarantee.

### 5.1. `READ` vs. `READ_WRITE`

| Access Mode | Meaning Under Resource Lock | When to Use |
| --- | --- | --- |
| `READ` | Multiple tests holding read locks can run in parallel | Only reading a resource genuinely not mutated by concurrent tests |
| `READ_WRITE` | Exclusive access by resource name within the Jupiter scheduler | Test mutates a shared resource or requires excluding readers |

Example:

```java
@ResourceLock(
        value = "legacy:shared-configuration",
        mode = ResourceAccessMode.READ)
class ConfigurationReadOnlyTests {
    // Only reads shared config, never mutates.
}

@ResourceLock(
        value = "legacy:shared-configuration",
        mode = ResourceAccessMode.READ_WRITE)
class ConfigurationMutationTests {
    // Mutates config with controlled restore and scope.
}
```

These are two separate Java classes. Annotations only help if every involved test adheres to compatible lock names and access modes.

### 5.2. What `@ResourceLock` Does Not Solve

- Does not synchronize across two **Gradle JVM forks** or two CI jobs.
- Does not stop production code / background workers from accessing the resource outside JUnit scheduling.
- Does not automatically reset `System.setProperty`, static caches, databases, or brokers.
- Does not guarantee test A's async tasks finished before JUnit grants the lock to test B, if A returned too early.
- Does not fix an invalid architectural dependency between modules.
- Does not replace unique constraints or idempotency in production.

**Preferred option:** partition resources per scenario; use locks only when separation is not yet feasible or a test intentionally exercises global configuration.

## 6. `@Isolated`: For Cases Requiring Broader Exclusion

JUnit Jupiter also supports `@Isolated` at the test class level. When Jupiter runs in parallel, an isolated class is scheduled not to run concurrently with other test classes in the same execution scope per Jupiter semantics.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Isolated;

@Isolated("Legacy code modifies JVM-wide default configuration")
class LegacyGlobalConfigurationTests {

    @Test
    void needsExclusiveJupiterExecution() {
        // Tests legacy global state within an isolated scope.
    }
}
```

`@Isolated` does not spawn a fresh JVM, does not stop unfinished `@Async` tasks, does not provision a separate database, and does not coordinate with other CI jobs. If a system property or static field mutates without restoration, the next class still sees stale state even when not running concurrently.

### 6.1. When Should You Separate Test Tasks/JVMs Instead of Annotations?

If a class genuinely needs to alter `TimeZone.setDefault(...)`, SSL trust stores, global system properties, or a hard-to-reset SDK singleton, a **dedicated JVM test task/fork** provides a stronger boundary. This carries startup overhead and does not solve shared databases/brokers.

Whenever business rules allow, refactoring to `Clock`, `ZoneId`, config ports, or test-scoped adapters remains the more durable solution.

## 7. Spring TestContext Cache When Multiple Tests Run Together

The Spring TestContext Framework caches `ApplicationContext` instances with equivalent merged configurations. Two `@ApplicationModuleTest` classes for the same module, profile, and test configuration can share a context per cache policy.

Therefore:

- **Spring singleton beans** can be invoked concurrently by two tests.
- **Test doubles** injected into the context may hold mutable state/stubbing/call history.
- **Event listener beans** receive events from multiple scenarios simultaneously.
- The context's **`TaskExecutor`/`TaskScheduler`** can process tasks from both A and B.
- **`DataSource`/`EntityManagerFactory`** can be shared, though each transaction/persistence context must be managed properly.
- **Separate `ApplicationContext` instances** can still access the same out-of-process database/broker.

Do not assume "every test method gets a fresh context"; nor should you force a new context per method just to dodge a badly designed mutable field.

### 7.1. `@DirtiesContext` Can Break Parallel Reuse If Misused

A test marking a context dirty causes TestContext to evict it from the cache and close it per lifecycle. If another test is using that same context or beans from it, concurrent execution can fail on closed resources.

Accordingly, tests using `@DirtiesContext` or mutating context-wide state are typically **unsuitable for running concurrently with tests reusing that context**; adjust scheduling/isolation per Spring TestContext guidance.

```java
@ApplicationModuleTest
@DirtiesContext(
        classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ContextMutatingTests {
    // Use only when clearly justified.
}
```

This is not a magic "add `@DirtiesContext` to make it safe" recipe. It does not delete committed rows, drain executors, clean the registry, or reset Java static fields.

### 7.2. Different Configs Create Different Contexts, Yet Can Still Share a DB

```text
Test A: profile=module-test-a -> Context A -> jdbc:postgresql://test-db/shop
Test B: profile=module-test-b -> Context B -> jdbc:postgresql://test-db/shop

Contexts differ, yet the database is the same.
```

Never infer from `@ActiveProfiles` or `@TestPropertySource` that data isolation is guaranteed. Check JDBC URLs/schemas, tenants, broker topics/queues, and cleanup policies.

### 7.3. `@MockitoBean`, Test Doubles, and Mutable State

When tests use bean overrides/mocks in a Spring context, the framework manages/resets mocks according to its version. However:

1. Never assume two concurrent scenarios can **re-stub the same mock** and verify interactions without racing.
2. Never use a static recorder or singleton fake with a shared queue as a global oracle.
3. Avoid having one test reconfigure a fake service while another test is calling it.
4. Prefer dedicated test fixtures/IDs, fakes keyed by correlation ID, or separate contexts via test configuration.
5. Verify mock annotation compatibility with your Spring Framework/Boot version; never mix APIs by assumption.

A shared mock may be thread-safe at method invocation level yet still yield wrong results because **stubbing and verifications from two scenarios collide**.

## 8. `@ApplicationModuleTest`: Pick the Narrowest Meaningful Scope

Spring Modulith lets you bootstrap the module under test rather than defaulting to booting the entire application. Common bootstrap modes:

| Mode | Intended Scope | Impact on Parallel Tests |
| --- | --- | --- |
| `STANDALONE` | Only the current module and required Spring infrastructure | Fewer unrelated listeners/beans, reducing cross-effects |
| `DIRECT_DEPENDENCIES` | Current module plus direct dependencies | Additional beans/resources participate in events and DB |
| `ALL_DEPENDENCIES` | Current module and transitive dependencies | Broader scope, more concurrent side effects possible |

Example:

```java
package com.example.shop.orders;

import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.STANDALONE)
class OrderModuleTests {
    // Write orders behavioral tests inside this class.
}
```

Module scope **does not automatically make tests thread-safe**. Two concurrent `orders` tests can still invoke the same Spring singletons, hit the same `DataSource`, or publish events to the same listener.

**Do not switch all tests to `ALL_DEPENDENCIES` just because a bean is missing**: that can mask an improperly designed dependency. Consider ports, public APIs/named interfaces, test doubles, or an appropriate integration-test scope.

## 9. Case Study: Two Payment Scenarios Running Simultaneously

Suppose `payments` publishes `PaymentCaptured`; `orders` consumes it and updates order status.

The following domain types are **defined by the illustrative application**, each `public` declaration in its own Java file:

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
// File: com/example/shop/orders/OrderStatus.java
package com.example.shop.orders;

public enum OrderStatus {
    AWAITING_PAYMENT, PAID, PAYMENT_FAILED
}
```

```java
// File: com/example/shop/orders/OrderPaymentSnapshot.java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaymentSnapshot(
        UUID orderId,
        OrderStatus status,
        UUID capturedEventId,
        String transactionId,
        BigDecimal capturedAmount) {

    public boolean matches(
            UUID expectedEventId,
            String expectedTransactionId,
            BigDecimal expectedAmount) {
        return status == OrderStatus.PAID
                && expectedEventId.equals(capturedEventId)
                && expectedTransactionId.equals(transactionId)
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
    Optional<OrderPaymentSnapshot> paymentOf(UUID orderId);
}
```

Test-support fixture with a contract to create and commit starting data:

```java
// Project-implemented test-support interface.
import java.math.BigDecimal;
import java.util.UUID;

interface OrderFixture {
    UUID awaitingPaymentAndCommit(BigDecimal amount);
}
```

In the `orders` module, an isolated test per scenario:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;

@ApplicationModuleTest
class PaymentEventIsolationTests {

    @Autowired OrderFixture fixture;
    @Autowired OrderQueries orders;

    @Test
    void consumesItsOwnPaymentEvent(Scenario scenario) {
        BigDecimal amount = new BigDecimal("125000.00");
        UUID orderId = fixture.awaitingPaymentAndCommit(amount);
        UUID eventId = UUID.randomUUID();
        String transactionId = "CAPTURE-" + eventId;

        // Target state must not exist prior to the stimulus.
        OrderPaymentSnapshot before =
                orders.paymentOf(orderId).orElseThrow();

        assertThat(before.status())
                .isEqualTo(OrderStatus.AWAITING_PAYMENT);
        assertThat(before.capturedEventId()).isNull();

        scenario.publish(new PaymentCaptured(
                        eventId, orderId, transactionId, amount))
                .andWaitAtMost(Duration.ofSeconds(8))
                .forStateChange(
                        () -> orders.paymentOf(orderId),
                        value -> value.filter(v ->
                                v.matches(eventId, transactionId, amount))
                                .isPresent())
                .andVerify(value -> {
                    OrderPaymentSnapshot result = value.orElseThrow();

                    assertThat(result.orderId()).isEqualTo(orderId);
                    assertThat(result.status()).isEqualTo(OrderStatus.PAID);
                    assertThat(result.capturedEventId())
                            .isEqualTo(eventId);
                    assertThat(result.transactionId())
                            .isEqualTo(transactionId);
                    assertThat(result.capturedAmount())
                            .isEqualByComparingTo(amount);
                });
    }
}
```

**Limitations of the sample code:** the application must implement the listener, fixture bean, repository/query adapter, and appropriate transaction service. `OrderFixture.awaitingPaymentAndCommit` must return after the fixture has genuinely committed. The test imports the event type from the public `payments.events` package; it is not auto-provided by Spring Modulith.

This test is well-designed for parallel runs because IDs, amount, baseline, and assertions are all method-local. Still, it requires:

- A listener handling the right ID in its own transaction when needed.
- No static cache/dedup keyed by a transaction key shared with another test.
- Fixtures never running whole-table `TRUNCATE`.
- Executors never shut down by another test.
- Databases/registries/queues sufficiently isolated from failure/retry scenarios.
- Cleanup occurring after related work completes.

### 9.1. `Scenario` Helps Wait, Not Solve Every Race

`Scenario.publish(...)` and `andWaitAtMost(...).forStateChange(...).andVerify(...)` let you wait for state instead of `Thread.sleep(...)`. However:

- Predicates must read only **the exact order's** state and remain side-effect-free.
- Reaching `PAID` does not guarantee the listener finished sending downstream events or marking publication completion.
- A listener may have committed while a query uses a stale persistence context and sees stale state.
- Timeouts can stem from DB locks, connection pool saturation, task queues, or an uncommitted publishing transaction.
- When a test times out, background handlers **may still be running**; immediate cleanup can break other tests.

The 8-second timeout is illustrative; size it based on your suite's latency and SLAs. Never raise timeouts indefinitely to mask resource contention.

## 10. Test-Managed Transactions Do Not Cover Every Worker

A `@Transactional` test typically runs inside a Spring TestContext test-managed transaction that rolls back by default at method end. Yet `@Async` listeners can run on other threads, and `@TransactionalEventListener(AFTER_COMMIT)` depends on the publishing transaction committing.

```mermaid
sequenceDiagram
    participant T as Test thread
    participant F as Fixture transaction
    participant E as Event publisher
    participant W as Async listener transaction
    participant D as Database
    participant Q as Public query API

    T->>F: Create new order
    F->>D: INSERT and COMMIT
    T->>Q: Check AWAITING_PAYMENT
    T->>E: Publish PaymentCaptured
    E-->>W: Dispatch after transaction phase
    W->>D: UPDATE order PAID, COMMIT
    T->>Q: Poll by orderId
    Q->>D: Read fresh snapshot
    D-->>T: PAID
```

Separate three kinds of transactions:

| Transaction | What Must Be Guaranteed | Concurrent Risk |
| --- | --- | --- |
| **Fixture transaction** | Starting data commits before workers read it | Listener sees missing row or hits locks |
| **Publisher transaction** | Compatible with `AFTER_COMMIT` and registry tracking | Test rollback prevents listener from running |
| **Listener/reader transaction** | Write commits state; reader observes fresh snapshot | Pool exhaustion, lock waits, stale snapshot caches |

Do not wrap an entire async scenario in a long-lived test transaction if an after-commit listener needs a commit that the test prevents. `saveAndFlush(...)` does not replace `commit`.

### 10.1. Independent Fixture Commits May Need `TransactionTemplate`

In test-support of the order-owning module, you can use:

```java
import java.util.UUID;

import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

final class OrderFixtureTransactions {

    private final OrderRepository repository;
    private final TransactionTemplate transactions;

    OrderFixtureTransactions(
            OrderRepository repository,
            PlatformTransactionManager transactionManager) {

        this.repository = repository;
        this.transactions = new TransactionTemplate(transactionManager);
        this.transactions.setPropagationBehavior(
                TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    UUID createAndCommit() {
        return transactions.execute(status -> {
            UUID id = UUID.randomUUID();
            repository.save(OrderEntity.awaitingPayment(id));
            return id;
        });
    }
}
```

`OrderRepository` and `OrderEntity` are implemented by the illustrative application. `REQUIRES_NEW` starts an independent transaction that commits when the callback succeeds; it is **not** always mandatory: if the caller holds no transaction, an `@Transactional` fixture bean with `REQUIRED` may suffice.

**Crucial in parallel runs:** `REQUIRES_NEW` can require an extra database connection while an outer transaction holds one. Many concurrent tests on a small pool can cause connection pool exhaustion. Do not overuse `REQUIRES_NEW`, and do not hold T-test open while awaiting async events unnecessarily.

### 10.2. Never Treat Rollback as Complete Cleanup

Test rollback does not undo transactions committed independently by listeners, durable registry records, or broker messages. If test A finishes while listener A is still running, test B can observe A's side effects even though A had `@Transactional`.

Thus isolation requires **data ownership + completion signals + scoped cleanup**, not just transaction annotations.

## 11. Database Isolation When Many Tests Run Simultaneously

Multiple tests sharing one database is fine if you follow strict rules:

1. Each scenario uses unique business IDs and avoids unnecessary shared global keys.
2. Fixtures create baselines via explicit committed transactions.
3. Never run whole-table `DELETE FROM orders` or `TRUNCATE` in `@AfterEach` while other tests are active.
4. Clean up strictly by ID/namespace **after async tasks are quiescent**.
5. Never assert total row counts in a shared database unless the environment is locked/isolated.
6. Verify unique constraints, foreign keys, and optimistic/pessimistic locking against a real DB.
7. If a resource cannot be partitioned by ID, provision separate schemas/databases or run that group sequentially.

### 11.1. The Shared SKU and Shared Account Trap

Two tests both using `sku = "SKU-DEFAULT"` and each testing "successfully reserves 2 items" can contend on the same inventory row. Even with different order IDs, one test hitting `InsufficientStockException` is valid business behavior, not a framework bug.

Distinguish clearly:

- **Business concurrency test:** intentionally contends on the same SKU to verify no overselling.
- **Isolation test:** creates a dedicated SKU/stock per scenario to avoid unrelated contention.

Do not "fix" a business concurrency test by giving each thread a different SKU—that removes the condition under test. Conversely, do not accidentally share one SKU across module tests that only intend to check payment transitions.

### 11.2. Shared `@Sql` Cleanup Can Delete Another Test's Data

Dangerous example under concurrent runs:

```sql
-- Anti-pattern in a shared database:
TRUNCATE TABLE orders CASCADE;
```

One test can wipe another test's rows right while a listener is updating them. Prefer cleanup by `orderId`/test namespace, dedicated schemas, or dedicated containers. When using `@Sql`, understand the script's transaction mode and execution timing.

### 11.3. Deadlocks Differ from Flaky Assertions

When two transactions acquire locks in opposite orders:

```text
T1: lock Order A -> wait for Inventory X
T2: lock Inventory X -> wait for Order A
```

The DB may detect a deadlock and roll back one transaction. This is concurrency behavior to investigate through lock/order/transaction design—never tweak `assertThat(...)` or bump timeouts to hide it. In production, retries are only valid for operations with idempotent semantics and clear bounds.

## 12. Testcontainers: Which Isolation Level Fits?

Testcontainers can spin up real databases/brokers for integration tests. However, **a shared container does not automatically wipe data between test methods**.

| Organization | Pros | Limitations Under Concurrency |
| --- | --- | --- |
| Single container for the suite, distinct fixture IDs | Fast startup, near production | Requires cleanup and avoiding global resets |
| Database/schema per test class | Strong data separation between classes | Requires migration and connection/schema setup |
| Container per test class | Infrastructure isolation between classes | Startup overhead; context cache must match lifecycle |
| Container per method | Strong isolation | Can become very slow with many parallel methods |
| External shared test environment | Easy CI provisioning | Requires namespaces, quotas, and per-job cleanup |
| Dedicated container for recovery/retry tests | Protects unpredictable failure testing | Must preserve state across two phases of the same scenario |

Example class-scoped PostgreSQL container with Spring Boot service connection support:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class OrdersPostgresTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void verifiesPersistenceBehavior() {
        // Project's actual fixtures/queries must be added.
    }
}
```

This is a **configuration skeleton**, requiring compatible Spring Boot Testcontainers/JUnit dependencies, drivers, and real schemas/migrations. It does not include business assertions.

### 12.1. Containers and the Spring TestContext Cache Need Aligned Lifecycles

Common failure: class A's static container stops after the class, while Spring TestContext keeps caching a context/DataSource pointing to that container's endpoint and reuses it in class B. Random connection errors follow.

Fixes must consider **container scope, context cache keys, dynamic properties, and connection factory lifetimes**. You can:

- Use containers whose lifecycles match the context/suite.
- Separate test configurations/contexts when containers differ.
- Use `@DirtiesContext` deliberately when a context genuinely references an expired resource; avoid running it concurrently against that context.
- Isolate databases/schemas by test job rather than only by Java class name.

Do not blindly trust `@ServiceConnection` or `@DynamicPropertySource` to handle every lifecycle automatically. A supplier can yield a new endpoint while a DataSource was already constructed from the old value.

## 13. Async Executors: Test Completion Does Not Mean Worker Completion

An `@ApplicationModuleTest` can emit an event and return while an `@Async` listener is still running. JUnit can immediately schedule the next test, even when test methods run in `SAME_THREAD` mode.

Risks:

- Old workers write data after cleanup.
- Old workers keep using beans/mocks already reset by another test.
- Mutable test clocks or config beans change while workers are reading them.
- Executor pools/queues saturate because multiple tests submit concurrently.
- Test B sees A's event in a recorder/global listener.
- A producer sends to a broker after the test closed the container.

### 13.1. Wait for Outcomes, Not Fixed Durations

Avoid:

```java
publisher.publishEvent(event);
Thread.sleep(1000);
assertThat(queries.statusOf(orderId))
        .contains(OrderStatus.PAID);
```

One second does not guarantee the listener committed on busy CI runners. Use state-based polling with a finite timeout and distinct IDs like `Scenario`.

Still, remember **quiescence**: if a listener updates `PAID` in step 1 and then sends an email/broker message in step 2, `PAID` does not prove step 2 finished. Cleaning up step 2's resources must wait for its own completion signal.

### 13.2. `CountDownLatch` Used Strictly as a Scoped Probe

A test intentionally creating a race can use a gate:

```java
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class ListenerCheckpoint {

    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);

    void awaitRelease() throws InterruptedException {
        entered.countDown();
        release.await();
    }

    boolean waitUntilEntered(Duration duration)
            throws InterruptedException {
        return entered.await(
                duration.toMillis(), TimeUnit.MILLISECONDS);
    }

    void release() {
        release.countDown();
    }
}
```

This class is test-support, not a Spring Modulith API. When using it in tests:

1. Create a fresh checkpoint per scenario.
2. Wait for the worker to reach the checkpoint with a timeout.
3. Always call `release()` in `finally` even if assertions fail.
4. Wait for the worker to finish after releasing.
5. Never use static checkpoints / shared latches when multiple tests run concurrently.

Calling `future.cancel(true)` or `shutdownNow()` does not guarantee committed transactions roll back; it is only an interruption/cancellation request under Java concurrency contracts.

### 13.3. Pool Sizing and Timeouts Can Be Resource Bottlenecks

If JUnit runs 8 module tests simultaneously, each emitting multiple events, while `ThreadPoolTaskExecutor` has 2 workers/a small queue and the DB connection pool has only 4 connections, latency can spike sharply. Timeouts then do not prove broken listener logic.

Monitor:

- Active/queued tasks and rejected tasks.
- Connection pool usage and wait times.
- DB locks and transaction durations.
- Broker consumer lag and offsets.
- Per-step runtime latencies, not just overall timeout.

A sensible parallelism setup accounts for **total load from JUnit + Spring async workers + Gradle forks**, rather than CPU core count alone.

## 14. Event Publication Registry and Concurrent Resubmission

Spring Modulith provides the Event Publication Registry to track publications to eligible listener targets. With a durable provider, incomplete publications can survive methods, contexts, and restarts and be reprocessed per configured policy.

A cross-contamination scenario:

```text
Test A: eventId=E-A, target=orders listener
  -> listener fails, registry stores incomplete publication E-A.

Test B: eventId=E-B, also uses the registry database.
  -> startup/scheduled resubmission scans incomplete publications.
  -> E-A is reprocessed while B is waiting for E-B.

Result:
  - side effects not belonging to B,
  - resource contention,
  - tests reading global counts may falsely pass.
```

Rules:

- Use distinct event/correlation IDs per scenario.
- When querying the registry, filter by logical event **and target identifier**; never merely count all outstanding entries.
- Never assume one event always spawns exactly one publication (multiple listeners may exist).
- When testing replay of the same logical event, keep the same ID/idempotency key **within that scenario**.
- If whole-DB resubmission scanning is enabled, distinct IDs alone may not suffice: use a dedicated registry DB/schema or run recovery tests sequentially/isolated.
- Never `TRUNCATE` a shared registry while another test's workers are running.
- Wait for replay completion before checking idempotency; an already-existing `PAID` state from the first attempt does not prove the second attempt was handled safely.

`PublishedEvents` in module tests only observes application events published under test mechanics; it **does not** replace tests for registry durability/completion or business state.

## 15. Kafka/RabbitMQ: Out-of-JVM Concurrency Ignores JUnit Locks

### 15.1. Kafka

Kafka has topics, partitions, consumer groups, and committed offsets. Two concurrent tests sharing a group can trigger rebalances and split partitions, causing one test to miss records it expects. Even across different groups, sharing a topic means observers can still receive another test's messages.

| Component | Recommended Test Isolation |
| --- | --- |
| Topic | Dedicated namespace per suite/class when transport isolation is needed |
| Consumer group | Dedicated group ID per test observer or intentional test group |
| Offsets/assignment | Ensure observer readiness and offset policy before stimulus |
| Message key | Use aggregate ID per partitioning contract |
| Logical event ID | Generated uniquely per event, used for filtering/assertions and idempotency |
| Retry/DLT topics | Isolate or clean by scope, never rely on total counts |

Never put an observer in the **same consumer group** as the business consumer if the goal is observing a copy of the stream: it will compete for partitions and cause the business consumer to miss records.

### 15.2. RabbitMQ

RabbitMQ uses exchanges, queues, bindings, and ack/nack. Two observers on the same queue split messages rather than each receiving a copy. Durable queues can retain messages from prior tests, and unacked messages can requeue.

Use dedicated test queues, explicit routing/bindings, owned consumer lifecycles, accurate correlation IDs, and cleanup of queues/retries/DLQs after consumers settle. Never purge a shared queue to "start clean" while multiple tests are running.

### 15.3. Broker Testcontainers Still Need Namespaces

Sharing one Kafka/RabbitMQ container across a suite is acceptable if tests partition topics/queues/groups and manage resource lifecycles. When testing global errors or destructive topology/offset changes, give that test group its own broker or run sequentially. `@DirtiesContext` does not delete topics/queues or committed offsets on an external broker.

## 16. Static State, Clocks, Randoms, System Properties: In-JVM Race Sources

Some shared state does not live in the database:

```java
// Anti-pattern examples when data is mutated between tests.
static final Set<UUID> PROCESSED = ConcurrentHashMap.newKeySet();
static final AtomicInteger EVENT_COUNT = new AtomicInteger();
static final Random RANDOM = new Random(42);
static AdjustableClock CLOCK;
```

`static final` does not mean an immutable object. `ConcurrentHashMap` and `AtomicInteger` provide operation-level thread safety, yet **provide zero isolation between scenarios**. A counter incremented by test A causes B to assert wrongly. A shared RNG with a fixed seed still depends on call ordering.

Rules:

1. Use local/test-scoped objects for mutable recorders, RNGs, fixtures, and adjustable clocks.
2. Use immutable `Clock.fixed(...)` when business time must be deterministic; never use it to measure polling timeouts.
3. Never derive unique IDs solely from a frozen timestamp.
4. Avoid `System.setProperty(...)`/`TimeZone.setDefault(...)` in parallel tests: these are JVM-global state.
5. Use `@TestPropertySource`/`@ActiveProfiles` to configure Spring contexts per class, not mutations between methods.
6. For legacy code forced to mutate globals, isolate the test process or serialize with `finally` restoration.
7. Never use static `ThreadLocal` without `remove()` in executor workers; `ThreadLocal` state leaks across tasks sharing a thread.

### 16.1. Mock/Fake Instance State Can Leak Too

Avoiding `static` does not automatically ensure safety: a Spring singleton fake can be called by two concurrent module tests sharing a context. If A calls `fake.reset()` while B is waiting for an event, B can lose data.

Prefer fakes keyed by event ID or test-scoped fixtures. For tests strictly needing mock interactions, avoid re-stubbing a shared mock concurrently and check reset mechanics for your test framework/version.

## 17. Cleanup in Parallel Suites Needs Clear Ownership

Test data can be cleaned up after tests, provided global resets and races with live workers are avoided.

A safe workflow:

1. **Setup:** define test namespace, resource owners, business/event IDs.
2. **Commit fixture:** ensure data is visible to other transactions.
3. **Stimulus:** publish event / invoke use case per contract.
4. **Await:** wait for state and completion checkpoints needed for resources to be cleaned.
5. **Stop new work:** safely stop test observers/subscriptions and test-owned tasks.
6. **Quiescence:** wait for workers that could still touch scenario data to finish.
7. **Scoped cleanup:** delete by the test's own ID/schema/topic/queue, or destroy dedicated test environments.
8. **Verify:** no test resources remain to affect the next test.
9. **Failure path:** on timeout, never blindly delete shared resources while workers are still running; capture evidence and isolate the environment for investigation.

There is no universal cleanup recipe. For unit tests creating only local objects, GC/method lifecycle is enough. For broker/registry/recovery integration tests, cleanup must protect durable side effects.

### 17.1. Never Use `@AfterEach` to Wipe the Whole DB

Anti-pattern:

```java
@AfterEach
void cleanup() {
    orderRepository.deleteAll();  // May delete another test's data.
    registryAdmin.deleteAll();     // May delete another test's pending items.
}
```

In a concurrent suite, A can wipe data right after B seeded it, causing false negatives, timeouts, or exceptions. Fix by cleaning per test ID, dedicated databases/schemas, or truly isolated test execution strategies. Never delete another module's registry through production APIs just to simplify a test.

### 17.2. Cleanup Failures Must Be Recorded

If stopping a broker consumer fails, a queue cannot be deleted, or a listener remains pending, never silently ignore it. Such errors make subsequent tests fail randomly. CI reports should capture test name, resource owner/ID, completion checkpoint, cleanup exception, and remaining state (without logging secrets).

## 18. True Concurrency Testing: Two Requests Contending on the Same Aggregate

**Running two different tests in parallel** is no substitute for an **intentional concurrency test**. To verify an invariant like "a payment capture must never be recorded twice," write a controlled test with two concurrent threads calling the same use case.

*Conceptual Java skeleton* example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@Test
void duplicateCaptureDoesNotCreateTwoReceipts() throws Exception {
    UUID orderId = fixture.awaitingPaymentAndCommit(amount);
    String transactionId = "TX-" + UUID.randomUUID();

    var start = new CountDownLatch(1);
    var pool = Executors.newFixedThreadPool(2);

    try {
        var first = pool.submit(() -> {
            start.await();
            return captureService.capture(orderId, transactionId, amount);
        });
        var second = pool.submit(() -> {
            start.await();
            return captureService.capture(orderId, transactionId, amount);
        });

        start.countDown();

        // Two outcomes may differ per contract:
        // one success, one valid already-processed / conflict.
        var resultA = first.get(10, TimeUnit.SECONDS);
        var resultB = second.get(10, TimeUnit.SECONDS);

        assertThat(resultA).isNotNull();
        assertThat(resultB).isNotNull();

        // Decisive assertion checks committed data:
        assertThat(receiptQueries.countByTransaction(transactionId))
                .isEqualTo(1);
    } finally {
        start.countDown(); // Do not leave workers hung if setup/assert fails.
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
    }
}
```

This is an **illustrative skeleton**, not a complete test: `captureService`, `fixture`, `amount`, `receiptQueries`, and service return types must be implemented per your project's contract. If the method can throw a valid duplicate exception, capture and assert **each `Future`'s exact outcome** instead of assuming both return normally. Account for transaction/locking behavior and cleanup after workers exit.

Three notes:

- Both workers deliberately share **one transaction ID** inside **the same test** to verify idempotency.
- The test method **does not** wrap itself in a long transaction when workers need to read committed fixtures.
- `CountDownLatch` aligns **start times**, without proving both transactions enter the critical section simultaneously. To pin down an exact race point, use deliberate test gates/instrumentation.

### 18.1. Assert Post-Transaction Invariants, Not Just Status

If both calls return while the ledger gains two entries, the test fails even if the order is `PAID`. Domain invariants to guard include:

- One payment transaction → at most one receipt.
- Inventory is never deducted twice for the same logical reservation.
- Ledger entry totals / balances match after two requests.
- Event idempotency keys are recorded/applied atomically with business effects.
- Final state is observed after commit, never via cached JPA entities.

This tests **application concurrency logic**, whereas test isolation ensures separate tests do not contend unintentionally.

## 19. Finite Resources: Parallelism Does Not Automatically Mean Faster Runs

Raising JUnit worker counts can slow builds down when subsystems bottleneck:

| Resource | Overload Symptom | Mitigation |
| --- | --- | --- |
| CPU | Many runnable threads, rising wall time | Cap parallelism/forks |
| Memory | Heavy GC, OOM | Reduce JVM forks / context counts, optimize fixtures |
| DB connections | Hikari timeouts/waits | Shorten transactions, balance pool size vs. forks |
| DB locks | Deadlocks / lock waits | Partition test data, audit lock ordering |
| Executor queues | Pending tasks / rejections | Bound task load, await completion, size appropriately |
| Kafka/RabbitMQ | Consumer lag / rebalances, channel limits | Separate groups/queues, cap concurrency |
| Testcontainers/Docker | Slow container startups, CPU/RAM pressure | Controlled reuse, sufficient runner capacity |
| CI runners | Timeouts only in concurrent suites | Measure bottlenecks before increasing timeouts |

In particular, if Gradle runs `maxParallelForks = 4` and each JVM enables JUnit parallelism 8, potential test threads multiply significantly—**before even counting** Spring executors. Never multiply two layers of parallelism without sizing databases, containers, and memory.

## 20. Gradle CI: One Way to Enable Controlled Parallelism

Groovy DSL example for projects using Gradle and JUnit Platform:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    // Start with 1 fork so Jupiter @ResourceLock
    // can coordinate tests within the same JVM.
    maxParallelForks = 1

    systemProperty 'junit.jupiter.execution.parallel.enabled', 'true'
    systemProperty 'junit.jupiter.execution.parallel.mode.default', 'concurrent'
    systemProperty 'junit.jupiter.execution.parallel.mode.classes.default', 'concurrent'
    systemProperty 'junit.jupiter.execution.parallel.config.strategy', 'fixed'
    systemProperty 'junit.jupiter.execution.parallel.config.fixed.parallelism', '4'
}
```

This is an **illustrative configuration snippet**, not a modified or executed build. When scaling to multiple forks, `@ResourceLock` and `@Isolated` apply only within each JVM/engine's scheduler. Tests sharing a DB/broker still require cross-process data/namespace isolation.

### 20.1. Classify Suites Instead of Flipping Concurrent Everywhere at Once

A phased rollout:

1. **Stateless unit tests:** enable concurrency first, as they share minimal infrastructure.
2. **Module tests with dedicated fixtures:** enable concurrency once IDs/correlation and transaction commits are explicit.
3. **Persistence tests:** run concurrently if cleanup is scoped and free of global `TRUNCATE`.
4. **Broker/registry recovery tests:** isolate by environment or run sequentially when controlling resubmission/topology.
5. **Legacy global-state tests:** isolate in separate tasks/JVMs or use temporary locks/`@Isolated` with a refactor plan.
6. **Architecture tests:** run early and mandatorily in the quality gate; no real broker needed.

To keep flaky suites from eroding pipeline trust, do not treat "parallelize everything" as an end in itself. The goal is **speed while preserving reliable test evidence**.

### 20.2. Stress Tests Must Not Alter Unit Test Contracts

You can loop integration/concurrency tests repeatedly to uncover rare races. Still, many iterations do not guarantee finding every interleaving. When a race surfaces:

- Preserve the seed, event ID, aggregate ID, and execution configuration.
- Capture start/commit/ack logs and final state.
- Turn the failing case into a regression test with clear synchronization/invariants.
- Avoid "fixing" by retrying failing tests; retries mask state pollution without fixing root causes.

## 21. Protecting Modulith Architecture During Parallel Tests

Running multiple module tests simultaneously does not permit one module to access another module's internal packages. For example, `orders` consumes the public `payments.events` contract via a named interface:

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

If an `orders` test lacks state setup, never import `payments.internal.PaymentRepository` to manipulate another module's data directly. Use public command/query APIs or properly owned/scoped test infrastructure. This both keeps architecture clean and prevents tests from bypassing invariants and causing hard-to-diagnose DB contention.

Verify structure with:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void verifiesDeclaredDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is an illustrative Spring Boot application class; named interfaces and module names must match the real application.

**`ApplicationModules.verify()` does not catch every race, DB deadlock, or data leak**, yet it guarantees the module graph is never broken just to make test setup or parallel execution "pass." Conversely, a green parallel suite does not prove public dependency boundaries hold.

## 22. Diagnosing Flaky Tests by Symptom

| Symptom | First Suspect | Evidence to Collect |
| --- | --- | --- |
| Passes alone, FAILS in full suite | Shared data/beans/statics/queues | Baseline, IDs, config, test ordering |
| Fails only when parallel is enabled | Resource contention, cleanup racing workers | Timeline of test/async/commit/cleanup |
| `PAID` exists before stimulus | Shared aggregate ID or residue | Assert baseline and event ID |
| Random DB unique constraint failures | Duplicate business keys / transaction IDs | Keys and fixture ownership |
| Listener misses new row | Uncommitted fixture | T-fixture boundary, datasource/schema |
| `AFTER_COMMIT` listener does not run | Publishing tx rolled back / uncommitted | Transaction phase and event path |
| `Scenario` times out yet DB is right | Stale JPA reader, snapshot, wrong predicate | Query API, fresh tx, last observed state |
| Subsequent test hits closed bean/context | Concurrent `@DirtiesContext` or bad cleanup | TestContext reuse/eviction timeline |
| Subsequent test loses listener | Earlier test stopped/removed production bean | Listener registration/ownership |
| Kafka test drops records | Shared group/rebalance/offsets | Group ID, topic, assignments, offsets |
| RabbitMQ consumer receives wrong message | Shared queue or requeues | Queue/binding, ack, correlation |
| Registry replays old event | Incomplete publication from prior test | Event ID/target, resubmission policy |
| Deadlocks / connection timeouts | Lock/pool contention | DB lock graph, Hikari wait counts |
| JUnit lock ineffective on CI | Multiple forks/jobs or background work | Worker counts, CI sharding, execution scope |
| JVM fails to exit after suite | Test-created executors/servers unclosed | Thread dumps, test-owned resources |

### 22.1. Seven-Step Investigation Workflow

1. **Reproduce:** run the single method, the class, the full suite, and parallel runs with the same inputs.
2. **Compare IDs:** check `orderId`, `eventId`, `transactionId`, and global business keys.
3. **Check baseline state:** verify starting fixtures are accurate and committed.
4. **Check lifecycles:** which listeners/contexts/executors/registries/brokers remained from earlier scenarios?
5. **Check timelines:** publish → handler start → business commit → completion → query → cleanup.
6. **Check resources:** connection pools, DB locks, consumer lag, executor queues, containers.
7. **Fix the right layer:** fixture/namespace/isolation/transaction/concurrency design, then rerun the full suite and controlled stress tests.

Never start by adding `@DirtiesContext` everywhere or multiplying `Duration.ofSeconds(...)` by ten. Those changes slow CI down without removing the root cause.

### 22.2. Log Enough Without Exposing Sensitive Data

Log test name, module, dummy event/aggregate IDs, transaction/correlation IDs, thread name, test consumer group/topic/queue namespaces, commit timestamps, last observed state, exceptions, and cleanup outcomes.

Never dump all environment variables, secrets, tokens, real payment data, or sensitive message payloads just to debug parallelism.

## 23. CI Quality Gate: Defining "Parallel-Safe" Criteria

A valuable pipeline needs multiple independent layers:

1. **Architecture gate:** `ApplicationModules.of(...).verify()` checking dependency boundaries.
2. **Unit tests:** domain logic, immutable fixtures, deterministic clocks/randoms where needed.
3. **Module tests:** `@ApplicationModuleTest` and `Scenario` verifying state/events by ID and commit.
4. **Persistence tests:** unique constraints, locking, rollback/commit, concurrent writes against an appropriate DB.
5. **Async tests:** listener completion, retries/idempotency, cleanup never racing workers.
6. **Registry tests:** per-target publications, incomplete/completed handling, environment-isolated recovery.
7. **Broker tests:** Kafka groups/offsets or RabbitMQ queues/acks with dedicated namespaces.
8. **Parallel suite:** enabled on sufficiently isolated groups, tested across varied orders and execution configs.
9. **CI evidence:** report correlation IDs, thread/transaction timelines, and resource usage on failure.
10. **No silent retries:** flaky tests require root-cause issues; never turn retries into the default PASS condition.

A criterion for merging:

> The exact same commit, configuration, and test set must yield **consistent business conclusions**, regardless of permitted execution order, supported parallelism, or which independent tests are executing concurrently.

Dedicated concurrency tests may intentionally trigger conflicts; what must remain stable is the **outcome/invariant contract**, not necessarily which thread wins.

### 23.1. Review Checklist

- [ ] Do tests use independent IDs/fixtures and assert baselines before stimuli?
- [ ] Is there no static state / singleton fake mutated concurrently by multiple methods?
- [ ] Are JUnit parallelism, Gradle forks, and Spring async clearly distinguished?
- [ ] Is `@ResourceLock` used only for genuinely shared resources, with every involved test honoring it?
- [ ] Are JUnit locks never expected to coordinate across JVMs or CI jobs?
- [ ] Does `@DirtiesContext` never run concurrently against tests reusing the same context?
- [ ] Do fixture transactions commit explicitly, with matching listener/reader transactions?
- [ ] Do `Scenario` predicates wait for the exact event/aggregate's state?
- [ ] Do async workers finish to the required checkpoint before cleanup?
- [ ] Is DB cleanup scoped by ID/schema rather than global `TRUNCATE` in parallel suites?
- [ ] Do Kafka topics/groups/offsets and RabbitMQ queues/acks have explicit namespaces/correlation?
- [ ] Are incomplete/replayed registry publications isolated from other scenarios?
- [ ] Are Testcontainers lifecycles aligned with context caching and parallel execution?
- [ ] Does CI measure load/pools/locks instead of just bumping timeouts on failure?
- [ ] Does the architecture gate still protect `internal` packages and named interfaces?

## 24. Hands-on Exercises

**Exercise A — Enabling bounded parallelism:** Configure JUnit Jupiter with parallelism = 2 and then 4. Compare runtime, concurrent test counts, and resource usage. Never assume higher parallelism is always faster.

**Exercise B — Static recorders:** Create two tests writing to a `static List<Event>`. Run them concurrently and observe false positives/races; fix with per-test recorders or correlation IDs + explicit ownership.

**Exercise C — `@ResourceLock`:** Have two tests mutate a shared global fake registry. Declare a matching `READ_WRITE` lock and compare against unlocked runs. Then separate fixtures so the lock is no longer needed.

**Exercise D — `@Isolated`:** Write a legacy test changing the JVM-wide timezone in a learning environment. Apply isolation and `finally` restoration; explain why it does not protect another JVM fork and why injecting `Clock` is superior.

**Exercise E — Spring context reuse:** Create two classes sharing the same `@ApplicationModuleTest` profile. Attach a mutable singleton recorder to the context and demonstrate cross-test leakage. Fix scope/IDs instead of applying `@DirtiesContext` everywhere.

**Exercise F — Transaction commits:** Write a fixture calling `saveAndFlush(...)` without committing so an async listener misses the data. Replace with an explicitly committed fixture transaction and verify via the public query API.

**Exercise G — DB resource contention:** Have two tests use different order IDs but the same inventory SKU with limited stock. Run concurrently and distinguish test setup bugs from true concurrency invariants. Separate SKUs for isolation tests.

**Exercise H — Parallel `Scenario`:** Generate independent order/event IDs, await `PAID` for that exact ID, and assert amount/transaction. Never use `findAll().anyMatch(PAID)` as an oracle.

**Exercise I — Retries/idempotency:** Within **one** test, have two workers submit the exact same transaction ID concurrently for the same order; wait for both to finish and verify two receipts are never created.

**Exercise J — Event Publication Registry:** Leave an intentional incomplete publication in an isolated database, enable resubmission, and observe how it can run alongside another test. Fix with separate registry storage namespaces or appropriate test scheduling.

**Exercise K — Kafka:** Run two observers in the same group and observe rebalances/partition sharing. Switch to separate groups and filter by event ID; ensure consumer assignment completes before publishing.

**Exercise L — RabbitMQ:** Run two competing observers on one queue and record message distribution. Provision dedicated test queues or let the business consumer handle messages and read state through the API.

**Exercise M — Testcontainers:** Have two test classes use static containers with context caching. Inspect lifecycle mismatches and data residue. Pick compatible schema/container scopes and test in parallel.

**Exercise N — Executor cleanup:** Pause a listener with a test gate and fail the test before releasing; ensure `finally` releases the gate and waits for the worker before cleaning up. Do not use sleep to assume completion.

**Exercise O — CI/architecture:** Add `ApplicationModules.verify()` and module tests to the same quality gate, running sequential and parallel suites. Try adding a dependency into another module's `internal` package on a learning branch, verify the architecture test blocks it, then revert.

**Completion criteria:** Each scenario owns explicit data, events, and resources; parallel execution never makes assertions order-dependent; intentional concurrency tests still verify invariants; JUnit/Gradle/CI do not coordinate across mismatched scopes; and the architecture gate protects module boundaries.

## 25. Key Takeaways and References

**Safe parallel testing is a property of isolation design, not a feature toggled by a single annotation.** JUnit `@Execution` controls scheduling, `@ResourceLock`/`@Isolated` coordinate within Jupiter's scope, while Spring contexts, databases, executors, the Event Publication Registry, and brokers each have their own lifecycles and state.

An effective strategy for `SPRING_MODULITH_VERIFICATION_TESTING` is: **small, module-scoped tests; fixtures with fresh IDs and explicit commits; event correlation; awaiting state via `Scenario` with finite timeouts; cleanup after involved workers finish; isolating registries/brokers and global resources at the right layer; keeping intentional concurrency tests separate; and running `ApplicationModules.verify()` in CI**.

References:

- [JUnit 5 User Guide — Parallel Execution](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution): parallel modes, `@ResourceLock`, `@Isolated`.
- [JUnit 5 User Guide — Test Instance Lifecycle](https://junit.org/junit5/docs/current/user-guide/#writing-tests-test-instance-lifecycle): `PER_METHOD`, `PER_CLASS`.
- [Spring Framework — TestContext Parallel Test Execution](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/parallel-test-execution.html): conditions and limits for running Spring integration tests in parallel.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): `ApplicationContext` reuse and eviction.
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): transaction rollback/commit in tests.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, and `PublishedEvents`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): listeners, the Event Publication Registry, and resubmission.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and module boundaries.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): test workers/forks and test task configuration.
- [Spring for Apache Kafka — Reference](https://docs.spring.io/spring-kafka/reference/): consumer groups, offsets, concurrency.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): queues, consumers, acks/retries.
- [Testcontainers for Java](https://java.testcontainers.org/): container lifecycles and integration test infrastructure.
