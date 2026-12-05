# Timeouts Caused by Uncommitted Transactions

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, a misleading failure occurs when `Scenario` waits for an event or post-listener state, yet times out even though `PublishedEvents` already recorded the source event. If the listener uses `@TransactionalEventListener(phase = AFTER_COMMIT)`, the cause may simply be that **the transaction containing the publish call has not committed yet**. The listener is not yet eligible to run; raising the timeout will not create a commit.

After this lesson, you will be able to:

- Distinguish **publishing an event**, **committing the source transaction**, **triggering the post-commit listener**, **the listener's outcome-writing transaction**, and **observing side effects from tests**.
- Diagnose `Scenario` timeout situations when an `@Transactional` test keeps the transaction open or auto-rolls back.
- Explain why `PublishedEvents` containing the source event **does not prove** the `AFTER_COMMIT` listener ran.
- Understand the prerequisites for `@TransactionalEventListener(AFTER_COMMIT)` to fire, including default `fallbackExecution` and publishing outside a transaction.
- Use `TransactionTemplate` to create a **real commit boundary** in tests; avoid outer transactions that cause `REQUIRED` propagation to merely join an unfinished transaction.
- Write `@ApplicationModuleTest` and `Scenario` tests waiting for outcome events by correlation key, or waiting on post-commit state when the listener only writes to the database.
- Distinguish uncommitted-transaction failures from listeners outside bootstrap scope, wrong predicates, `@Async` errors, and wrong event types.
- Understand why a post-commit callback writing to the database usually needs a **new transaction**, especially when persisting data inside a synchronous callback.
- Combine event assertions, database/integration tests, and `ApplicationModules.verify()` in CI quality gates.

## 1. Symptom: Source Event Exists Yet Scenario Still Waits

Consider a simple business flow:

1. The `payments` module captures a payment and publishes `PaymentCaptured`.
2. After the payment-capture transaction **commits successfully**, the `receipts` module prepares a receipt.
3. The `receipts` listener emits the outcome event `ReceiptPrepared`.
4. The test waits for `ReceiptPrepared` using `Scenario`.

```text
PaymentCaptured published?                 YES
Payment capture transaction committed?     NO
ReceiptListener AFTER_COMMIT executed?     NO
ReceiptPrepared published?                 NO
Scenario waiting for ReceiptPrepared?      TIMEOUT
```

Key distinction: **`publishEvent(…)` does not mean the transaction has committed**. Spring can notify observation hooks immediately upon publishing, whereas an `AFTER_COMMIT` callback fires only when the transaction bound to the event reaches a successful commit phase.

### 1.1. Timeline Diagrams

```mermaid
sequenceDiagram
    participant T as JUnit / Scenario
    participant TX as Source Transaction
    participant P as EventPublisher
    participant R as ReceiptListener AFTER_COMMIT
    participant S as ReceiptStore

    T->>TX: Begin transaction
    T->>P: publish PaymentCaptured
    P-->>T: publishEvent returns
    Note over T,P: PublishedEvents may already see source event
    T->>T: Wait for ReceiptPrepared
    Note over TX,R: Transaction still open, listener not yet invoked
    T-->>T: Timeout
    Note over TX,R: If test rolls back afterwards, AFTER_COMMIT never runs
```

The proper flow should be orchestrated as:

```mermaid
sequenceDiagram
    participant T as JUnit / Scenario
    participant TX as TransactionTemplate
    participant P as EventPublisher
    participant R as Listener AFTER_COMMIT
    participant S as ReceiptStore

    T->>TX: Begin transaction
    TX->>P: publish PaymentCaptured
    P-->>TX: publish returns
    TX->>TX: Commit succeeds
    TX-->>R: Trigger AFTER_COMMIT callback
    R->>S: Save receipt state
    R->>P: publish ReceiptPrepared
    P-->>T: Scenario observes outcome event
    T->>S: Verify state by paymentId
```

In the second diagram, the listener may run asynchronously, so `R`'s actual execution can occur after `TransactionTemplate` returns. `Scenario` helps wait for the outcome conditionally with a finite timeout; **commit** remains a prerequisite before the post-commit listener is allowed to run.

## 2. Milestones That Must Be Verified Independently

| Milestone | Evidence | Does not prove on its own |
| --- | --- | --- |
| **Source event published** | `PublishedEvents.ofType(PaymentCaptured.class)` by `paymentId` | Source transaction committed |
| **Source transaction committed** | `TransactionTemplate` boundary finishes cleanly / source data visible post-commit | Listener finished |
| **Post-commit listener triggered** | Log/spy in callback, registry per supported mechanism | Listener's side effects committed |
| **Outcome event arrived** | `Scenario.andWaitForEventOfType(ReceiptPrepared.class)` | Email/broker/external DB durably processed |
| **Outcome state durable** | Repository reads state from a new post-commit transaction | No future retries or duplicate events |

A passing `PublishedEvents` check and a `Scenario` timeout do not contradict each other: they observe **two different stages**.

### 2.1. Three Closely Related Situations

| Situation | `PaymentCaptured` published? | `AFTER_COMMIT` callback |
| --- | --- | --- |
| Published **inside an open transaction** | May already be recorded | Waiting for commit |
| Published inside transaction then **rolled back** | May already be recorded | Not triggered |
| Published **outside a transaction** with `fallbackExecution = false` | May already be recorded | Not triggered under default configuration |
| Published inside transaction that **commits cleanly** | Published | Triggered after commit |

Note: `PublishedEvents` observes event publication in tests; it is not a record guaranteeing post-commit event delivery and not proof that a database transaction committed.

## 3. How Does @TransactionalEventListener(AFTER_COMMIT) Work?

Spring Framework supports listeners bound to transaction phases. For example:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(PaymentCaptured event) {
    // Only executes after the source transaction commits cleanly.
}
```

The snippet above requires these imports:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
```

**Key semantics:**

- `AFTER_COMMIT` is the phase after the **source transaction** commits; not "immediately upon publish".
- If the transaction **rolls back**, the `AFTER_COMMIT` callback does not run.
- If **there is no active transaction** and `fallbackExecution` keeps its default `false`, the transaction-bound listener **is not invoked**.
- If `fallbackExecution = true` is set, the callback can execute even when published outside a transaction; this is a **business semantics change**, not a default timeout fix.
- Other phases such as `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION` have distinct meanings and should not be swapped arbitrarily.

### 3.1. Why Does Publishing Outside a Transaction Also Make Tests Hang?

```java
// No active transaction:
publisher.publishEvent(new PaymentCaptured(
        paymentId, orderId, amount));

// An AFTER_COMMIT listener with fallbackExecution=false will not handle it.
```

Verify **which transaction exists at publish time**. Having a DataSource or `@EnableTransactionManagement` in an application does not mean every `publishEvent(…)` call occurs inside a transaction.

In particular, an `@Transactional` method called via **self-invocation** within the same bean may bypass the Spring proxy, so the expected transaction never opens. If a listener fails to run despite seeming to use `@Transactional`, trace the call path as well.

### 3.2. How Does @ApplicationModuleListener Relate?

In Spring Modulith, `@ApplicationModuleListener` provides a convenient way to declare listeners under the application module communication model; its execution semantics tie into async/transactional event processing depending on library version and configured infrastructure.

When testing a listener using this mechanism, likewise verify **the source event and transaction** satisfy the actual trigger conditions, and confirm the listener exists in the test context. Do not assume synchronous `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener` share identical callback timing.

## 4. Classic Failure Case: @Transactional Test Keeping the Transaction Open

Consider a test written like this:

```java
@ApplicationModuleTest
class ReceiptScenarioTests {

    @Test
    @Transactional
    void waitsForReceiptPrepared(Scenario scenario) {
        UUID paymentId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        scenario.stimulate(() ->
                        publisher.publishEvent(
                                new PaymentCaptured(
                                        paymentId, orderId,
                                        new BigDecimal("100000.00"))))
                .andWaitForEventOfType(ReceiptPrepared.class)
                .matching(e -> paymentId.equals(e.paymentId()))
                .toArriveAndVerify(e ->
                        assertThat(e.orderId()).isEqualTo(orderId));
    }
}
```

This is an **intentionally broken test sample**, omitting the fields/injections/imports required for a complete class. Assume the test runs under a **test-managed transaction** due to `@Transactional` on the method:

1. Spring Test opens a transaction when the method begins.
2. `Scenario.stimulate(…)` publishes `PaymentCaptured` inside that transaction.
3. The method enters the wait step for `ReceiptPrepared` **before the test's transaction ends**.
4. The `AFTER_COMMIT` listener has not fired because no commit has happened.
5. `Scenario` times out; after the method exits with an error, Spring Test typically **rolls back** the transaction.

The test created an **impossible wait cycle**:

```text
Scenario waits for listener to finish
  ↳ listener waits for transaction to commit
       ↳ transaction only ends when test method exits
            ↳ test method is blocked inside Scenario
```

### 4.1. Is @Commit Enough to Fix It?

Not necessarily. `@Commit` on a test transaction changes Spring Test's end-of-test action from rollback to commit at the **end of the test method**. However, if `Scenario` still waits for the `AFTER_COMMIT` listener **inside the method**, that end-of-method commit has not occurred yet while the wait is running.

To test post-commit callbacks, create a **commit point before the wait step** or explicitly end the test-managed transaction at the right moment, for example using `TestTransaction.flagForCommit()` / `TestTransaction.end()` when genuinely using test-managed transactions and understanding their lifecycle.

Usually, for this specific test case, the simpler approach is **removing `@Transactional` from the test method** and creating an explicit transaction inside the stimulus with `TransactionTemplate`.

### 4.2. TransactionTemplate Inside an @Transactional Test Can Still Fail to Commit

`TransactionTemplate` defaults to `REQUIRED` propagation. If a transaction is already open:

```text
@Transactional test opens transaction T1
    └── TransactionTemplate(REQUIRED) joins T1
           └── publish PaymentCaptured
       TransactionTemplate returns yet T1 remains open
           └── AFTER_COMMIT still has not run
```

Thus, **merely adding `TransactionTemplate` is not enough** if you keep an open outer transaction. Inspect propagation and transaction ownership boundaries. Do not mechanically switch to `REQUIRES_NEW` if real business semantics require the event to commit with the source transaction; test transaction setup must reflect the contract.

## 5. Spring Modulith Example: Listener Runs Only After Commit

The following example illustrates a model that reproduces and fixes the timeout. It uses Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, AssertJ, Spring JDBC, and H2 for **transaction testing**.

### 5.1. Module Structure

```text
com.example.shop
├── ShopApplication.java             # @SpringBootApplication
├── payments
│   └── PaymentCaptured.java         # Public event contract
└── receipts
    ├── ReceiptStatus.java
    ├── ReceiptState.java
    ├── ReceiptStateStore.java
    ├── ReceiptPrepared.java
    ├── ReceiptAfterCommitListener.java
    └── ReceiptAsyncConfiguration.java

src/test/java/com/example/shop/receipts/
    └── ReceiptAfterCommitScenarioTests.java
```

The test sits in the **consumer module `receipts`** and directly publishes the public `PaymentCaptured` event as stimulus. That way, `@ApplicationModuleTest` bootstraps the listener in the module under test without needing to start all services of `payments`.

Illustrative Maven dependencies:

```xml
<!-- Inside Maven project dependencies -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>com.h2database</groupId>
    <artifactId>h2</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Include the Spring Boot test/JUnit/AssertJ dependencies appropriate for your project's testing stack. The Spring Modulith version should be managed through a BOM compatible with Spring Boot. H2 in this example solely provides a **transaction manager with real commit/rollback in tests**, not yet a persistent store for receipts.

### 5.2. Public Event from payments

File `src/main/java/com/example/shop/payments/PaymentCaptured.java`:

```java
package com.example.shop.payments;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentCaptured(
        UUID paymentId,
        UUID orderId,
        BigDecimal amount) {
}
```

`paymentId` is a stable correlation key. The test uses this ID to observe only the event and state belonging to **the exact payment**, avoiding false matches from other tests.

### 5.3. Outcome Event, State, and Store

File `src/main/java/com/example/shop/receipts/ReceiptPrepared.java`:

```java
package com.example.shop.receipts;

import java.util.UUID;

public record ReceiptPrepared(
        UUID paymentId,
        UUID orderId,
        String templateCode) {
}
```

File `src/main/java/com/example/shop/receipts/ReceiptStatus.java`:

```java
package com.example.shop.receipts;

public enum ReceiptStatus {
    READY,
    FAILED
}
```

File `src/main/java/com/example/shop/receipts/ReceiptState.java`:

```java
package com.example.shop.receipts;

import java.util.UUID;

public record ReceiptState(
        UUID paymentId,
        UUID orderId,
        ReceiptStatus status,
        String templateCode) {
}
```

File `src/main/java/com/example/shop/receipts/ReceiptStateStore.java`:

```java
package com.example.shop.receipts;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
public class ReceiptStateStore {

    private final ConcurrentMap<UUID, ReceiptState> receipts =
            new ConcurrentHashMap<>();

    public void markReady(
            UUID paymentId, UUID orderId, String templateCode) {
        receipts.put(paymentId, new ReceiptState(
                paymentId, orderId, ReceiptStatus.READY, templateCode));
    }

    public Optional<ReceiptState> findByPaymentId(UUID paymentId) {
        return Optional.ofNullable(receipts.get(paymentId));
    }

    public void remove(UUID paymentId) {
        receipts.remove(paymentId);
    }
}
```

`ConcurrentHashMap` lets the listener worker thread and JUnit thread exchange state within the same JVM without sleeps. The store is an **in-memory demo**, carries no transaction of its own, and does not prove durable persistence. Section 10 describes testing with a database.

### 5.4. Post-Commit and Async Listener

File `src/main/java/com/example/shop/receipts/ReceiptAfterCommitListener.java`:

```java
package com.example.shop.receipts;

import com.example.shop.payments.PaymentCaptured;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class ReceiptAfterCommitListener {

    private final ReceiptStateStore store;
    private final ApplicationEventPublisher publisher;

    public ReceiptAfterCommitListener(
            ReceiptStateStore store,
            ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @Async
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(PaymentCaptured event) {
        String templateCode = "PAYMENT_CAPTURED";

        store.markReady(
                event.paymentId(),
                event.orderId(),
                templateCode);

        publisher.publishEvent(new ReceiptPrepared(
                event.paymentId(),
                event.orderId(),
                templateCode));
    }
}
```

File `src/main/java/com/example/shop/receipts/ReceiptAsyncConfiguration.java`:

```java
package com.example.shop.receipts;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class ReceiptAsyncConfiguration {
}
```

Conditions for the listener to run as in the example:

1. `ReceiptAfterCommitListener` is a Spring bean in the context under test.
2. `@EnableAsync` is bootstrapped so `@Async` executes as configured.
3. `PaymentCaptured` is published **while the source transaction is active**.
4. The source transaction **commits cleanly**.
5. The listener worker executes and publishes `ReceiptPrepared`.

In this example, the outcome event only proves the **in-memory store** recorded `READY`; it does not prove a JPA commit, sent email, or broker ACK.

## 6. Proper Test: TransactionTemplate Commits Before Waiting for Outcome

File `src/test/java/com/example/shop/receipts/ReceiptAfterCommitScenarioTests.java`:

```java
package com.example.shop.receipts;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.payments.PaymentCaptured;
import java.math.BigDecimal;
import java.util.UUID;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.modulith.test.Scenario;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
@Import(ReceiptAfterCommitScenarioTests.TestTransactions.class)
class ReceiptAfterCommitScenarioTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    PlatformTransactionManager transactionManager;

    @Autowired
    ReceiptStateStore store;

    @TestConfiguration(proxyBeanMethods = false)
    static class TestTransactions {

        @Bean
        DataSource testDataSource() {
            // JDBC/H2 only provides the source transaction for the test.
            return new EmbeddedDatabaseBuilder()
                    .generateUniqueName(true)
                    .setType(EmbeddedDatabaseType.H2)
                    .build();
        }

        @Bean
        PlatformTransactionManager testTransactionManager(
                DataSource dataSource) {
            return new DataSourceTransactionManager(dataSource);
        }
    }

    @Test
    void preparesReceiptOnlyAfterSourceCommit(
            Scenario scenario,
            PublishedEvents events) {

        UUID paymentId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");
        var captured = new PaymentCaptured(
                paymentId, orderId, amount);

        TransactionTemplate tx =
                new TransactionTemplate(transactionManager);

        try {
            // Do not put @Transactional on the test method:
            // TransactionTemplate owns and commits this transaction.
            scenario.stimulate(() ->
                            tx.executeWithoutResult(status ->
                                    publisher.publishEvent(captured)))
                    .andWaitForEventOfType(ReceiptPrepared.class)
                    .matching(result ->
                            paymentId.equals(result.paymentId()))
                    .toArriveAndVerify(result -> {
                        assertThat(result.orderId()).isEqualTo(orderId);
                        assertThat(result.templateCode())
                                .isEqualTo("PAYMENT_CAPTURED");
                    });

            assertThat(events.ofType(PaymentCaptured.class)
                    .matching(event ->
                            paymentId.equals(event.paymentId())))
                    .hasSize(1)
                    .allSatisfy(event -> {
                        assertThat(event.orderId()).isEqualTo(orderId);
                        assertThat(event.amount())
                                .isEqualByComparingTo(amount);
                    });

            assertThat(store.findByPaymentId(paymentId))
                    .contains(new ReceiptState(
                            paymentId,
                            orderId,
                            ReceiptStatus.READY,
                            "PAYMENT_CAPTURED"));
        } finally {
            store.remove(paymentId);
        }
    }
}
```

### 6.1. Why Does This Example Solve the Timeout?

**Real transaction source:** `TransactionTemplate` is constructed from the JDBC/H2 `PlatformTransactionManager`. `publishEvent(captured)` happens inside a real Spring-managed transaction.

**Commit occurs before outcome:** `executeWithoutResult(…)` returns after the template-owned transaction finishes and commits. No outer `@Transactional` on the test holds the transaction open.

**Waiting for the right event:** `Scenario` waits for `ReceiptPrepared` published by the consumer, not confusing it with the published `PaymentCaptured`.

**Correlation key:** `matching(result -> paymentId.equals(result.paymentId()))` guarantees the outcome belongs to the exact payment.

**Separated assertions:** `PublishedEvents` verifies the source event; `Scenario` verifies the outcome event; `ReceiptStateStore` verifies the side effect created in the demo.

**Limitation:** The sample assumes the app has no other `DataSource`/transaction manager bean causing multiple candidates. If the project already configures JDBC/JPA infrastructure, **use the project's real transaction manager** instead of importing a second `EmbeddedDatabaseBuilder`. The test uses H2 in this example to supply a **transaction**, not yet to verify saving receipts into SQL.

### 6.2. Must the Test Use Scenario?

If an `@TransactionalEventListener(AFTER_COMMIT)` listener executes **synchronously**, the transaction template can trigger the post-commit callback before returning. In that case, a direct assertion after `tx.executeWithoutResult(…)` can be appropriate.

However, our example listener uses `@Async`, so the callback is handed to an executor and can keep running **after** the transaction template returns. `Scenario` is a meaningful way to wait for a **business outcome** without relying on arbitrary sleeps.

## 7. Testing Post-Commit State When There Is No Outcome Event

Some listeners only write `READY` state without **publishing `ReceiptPrepared`**. In that case, `Scenario` waiting for an outcome event times out **by design**; wait on the state that business logic actually creates.

Within the same test class holding `store`, `publisher`, and `transactionManager`, pattern:

```java
@Test
void waitsForReadyStateAfterCommit(Scenario scenario) {
    UUID paymentId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    var captured = new PaymentCaptured(
            paymentId, orderId, new BigDecimal("300000.00"));
    TransactionTemplate tx =
            new TransactionTemplate(transactionManager);

    try {
        scenario.stimulate(() ->
                        tx.executeWithoutResult(status ->
                                publisher.publishEvent(captured)))
                .andWaitForStateChange(
                        () -> store.findByPaymentId(paymentId)
                                .orElse(null),
                        state -> state != null
                                && state.status() == ReceiptStatus.READY)
                .andVerify(state -> {
                    assertThat(state.paymentId()).isEqualTo(paymentId);
                    assertThat(state.orderId()).isEqualTo(orderId);
                });
    } finally {
        store.remove(paymentId);
    }
}
```

The snippet uses the demo store yet adapts cleanly to a real repository. It emphasizes that **the supplier must read fresh state every time**, never returning a stale snapshot:

```java
// Wrong: before is read prior to the stimulus.
ReceiptState before = store.findByPaymentId(paymentId).orElse(null);

// Supplier always returns the same stale snapshot.
() -> before

// Right: re-read state by ID on each evaluation.
() -> store.findByPaymentId(paymentId).orElse(null)
```

Note when moving to JPA: avoid reading through a long-lived persistence context or open transaction that prevents the supplier from seeing state committed by the listener.

## 8. Contrast: Rollback and Publishing Outside a Transaction

Two negative paths help learners understand **why commit is a prerequisite for the listener**, though asserting "no event" with async workers requires careful design.

### 8.1. Rolled-Back Transaction

Example in a test using `TransactionTemplate`:

```java
UUID paymentId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
var captured = new PaymentCaptured(
        paymentId, orderId, new BigDecimal("50000.00"));
TransactionTemplate tx = new TransactionTemplate(transactionManager);

tx.executeWithoutResult(status -> {
    publisher.publishEvent(captured);
    status.setRollbackOnly();
});

// Rollback does not trigger AFTER_COMMIT callbacks.
// An immediate read only reflects the moment of reading;
// proving no callback fired requires synchronized testing.
assertThat(store.findByPaymentId(paymentId)).isEmpty();
```

This is an **illustrative test snippet** requiring appropriate variables/imports and cleanup. It shows the rollback rule for `AFTER_COMMIT`, yet because listeners may be async in other setups, **an immediate `isEmpty()` check alone does not prove a side effect will never happen**. For rigorous negative tests, use a synchronous observable listener or verify transaction synchronization registration via a controlled mechanism, while keeping unique IDs to prevent interference.

### 8.2. Publishing Outside a Transaction

```java
// No test-managed transaction and no TransactionTemplate.
publisher.publishEvent(new PaymentCaptured(
        paymentId, orderId, new BigDecimal("50000.00")));

// Default TransactionalEventListener AFTER_COMMIT has
// fallbackExecution=false so it is not triggered.
```

If the original test publishes directly like above and waits for `ReceiptPrepared`, `Scenario` may time out even though the source event was recorded.

### 8.3. Do Not “Fix” Arbitrarily with fallbackExecution=true

For example:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT,
        fallbackExecution = true)
public void on(PaymentCaptured event) {
    // ...
}
```

Setting `fallbackExecution = true` lets the listener process events when no transaction exists per Spring semantics, yet it also **alters the contract**: the listener no longer requires the source to have committed on all paths. For business logic issuing receipts only after payment commits, this can be a severe design bug.

Similarly, changing the annotation to synchronous `@EventListener` to make tests pass can cause side effects to run **before commit**, even if the source transaction later rolls back. Choose listener phases according to business rules, not how quickly you want a test to pass.

## 9. When TransactionTemplate Still Is Not Enough: Checking Real Boundaries

### 9.1. Wrapped by an Outer Test Transaction

If the test method has `@Transactional`:

```java
@Test
@Transactional
void problematic(Scenario scenario) {
    TransactionTemplate tx =
            new TransactionTemplate(transactionManager);

    scenario.stimulate(() ->
                    tx.executeWithoutResult(status ->
                            publisher.publishEvent(captured)))
            .andWaitForEventOfType(ReceiptPrepared.class)
            .matching(e -> paymentId.equals(e.paymentId()))
            .toArriveAndVerify(e -> { /* ... */ });
}
```

`TransactionTemplate` defaults to `PROPAGATION_REQUIRED`: it can join the transaction already opened by Spring Test. Returning from `tx.executeWithoutResult(…)` **does not mean** the outer transaction committed. The fix is removing `@Transactional` from the test method if unnecessary, or explicitly coordinating termination of the test-managed transaction before waiting.

### 9.2. @Transactional Method Bypassing the Proxy

In Spring proxy-based transaction management:

```java
@Service
class PaymentService {

    public void accept() {
        // Self-invocation may not open confirm()'s transaction.
        confirm();
    }

    @Transactional
    public void confirm() {
        publisher.publishEvent(captured);
    }
}
```

This snippet illustrates self-invocation mechanics, not a complete class. If calling `confirm()` bypasses the transactional proxy, the expected transaction may not exist. Fix it by designing service boundaries properly so invocations pass through the bean proxy, or using a transaction template per contract; do not sprinkle annotations on every method assuming they automatically work.

### 9.3. Multiple Transaction Managers

Projects using both JPA and JDBC, or multiple datasources, can have multiple `PlatformTransactionManager` beans. When a test injects the wrong manager or one not bound to where source data is written, **the "commit" under test may not be the needed commit**.

Determine:

- Which transaction manager does the source transaction use?
- In which transaction is the `AFTER_COMMIT` listener registered?
- Which datasource/schema does the repository read from?
- Is there a `@Qualifier`/`transactionManager` on `@Transactional`?
- Does a test-created transaction manager diverge from production?

The H2 example in section 6 only illustrates transaction boundaries; for multi-datasource systems, write integration tests reflecting actual production transactions.

## 10. Post-Commit Listener Writing to the Database: Needs Its Own Transaction

A crucial point: an `AFTER_COMMIT` callback can run once the source transaction committed while **transactional resources have not yet fully cleaned up**. If inside a synchronous callback you invoke a repository to write data without opening a proper new transaction, operations can cling to the already-completed transaction and fail to commit anew as expected.

### 10.1. Design Pattern Separating Listener and Persistence Service

The illustration below uses a JPA repository implemented in the project:

```java
@Service
public class ReceiptPersistenceService {

    private final ReceiptRepository receipts;

    public ReceiptPersistenceService(ReceiptRepository receipts) {
        this.receipts = receipts;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void storeReceipt(PaymentCaptured event) {
        receipts.save(ReceiptEntity.from(event));
    }
}
```

Listener:

```java
@Component
public class ReceiptDatabaseListener {

    private final ReceiptPersistenceService persistence;
    private final ApplicationEventPublisher publisher;

    public ReceiptDatabaseListener(
            ReceiptPersistenceService persistence,
            ApplicationEventPublisher publisher) {
        this.persistence = persistence;
        this.publisher = publisher;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(PaymentCaptured event) {
        // REQUIRES_NEW is invoked via a separate bean/proxy.
        persistence.storeReceipt(event);

        publisher.publishEvent(new ReceiptPrepared(
                event.paymentId(),
                event.orderId(),
                "PAYMENT_CAPTURED"));
    }
}
```

This is a **design pattern**, not a complete project: `ReceiptRepository`, `ReceiptEntity`, JPA imports, and transaction annotations must be defined accordingly. Do not run this concurrently with `ReceiptAfterCommitListener` from section 5 without controlling two listeners handling the same event; the two snippets represent **two different implementation approaches**.

Why separate the beans?

1. `ReceiptPersistenceService` carries `@Transactional(propagation = REQUIRES_NEW)`.
2. The listener invokes the method through another bean's **Spring proxy**, avoiding self-invocation issues.
3. When `storeReceipt(…)` returns cleanly, the new transaction has had the chance to commit before the listener publishes the outcome event.
4. Database tests can re-read data from an independent transaction and verify durable state.

If an async listener runs on its own thread, the publisher's transaction is not inherited automatically; you still need to define the write transaction boundary rather than assuming "having `@Async` means the DB will commit".

### 10.2. Do Not Infer DB Commit from Outcome Event if Published Early

Compare:

```text
Violates durability contract:
listener starts write transaction
  → save entity
  → publish ReceiptPrepared
  → transaction later rolls back

Better when contract requires durable result:
listener calls persistence service in new transaction
  → commit succeeds
  → publish ReceiptPrepared
```

Even the second approach has a risk window: the process can crash **after the database commits yet before publishing the outcome event**. Production should consider a **transactional outbox** or suitable publication/retry mechanism. Tests can only prove contracts at simulated points, not guarantee exactly-once delivery from a single assertion.

### 10.3. When Repository Tests Must Read from a New Transaction

One way to wait for post-commit state with Awaitility (in an integration test with a real repository):

```java
await()
        .atMost(Duration.ofSeconds(5))
        .untilAsserted(() -> {
            var receipt = receiptRepository.findByPaymentId(paymentId);

            assertThat(receipt).isPresent();
            assertThat(receipt.orElseThrow().getStatus())
                    .isEqualTo(ReceiptStatus.READY);
        });
```

The snippet assumes `receiptRepository`, `ReceiptStatus`, `org.awaitility.Awaitility.await`, `java.time.Duration`, and AssertJ imports exist. Repository reads must genuinely observe **committed** data, avoiding long test transactions holding a stale persistence context or isolation preventing snapshot updates.

`flush()` only syncs SQL to the database inside the transaction and **does not replace commit**. Never fix a timeout by calling `entityManager.flush()` expecting the `AFTER_COMMIT` callback to have fired.

## 11. Other Errors That Also Cause Scenario Timeouts

Once a real commit exists, if the test still times out, re-check the event flow:

| Symptom | Likely cause | What to verify |
| --- | --- | --- |
| `PublishedEvents` lacks `PaymentCaptured` | Publisher did not execute emit branch | Inputs, validation, matching IDs |
| Source event exists yet no transaction | Published outside transactional boundary | Self-invocation, direct publisher call, transaction manager |
| Source transaction rolled back | Exception or rollback-only | Error logs, rollback flag, test behavior |
| Transaction committed yet listener missing | `@ApplicationModuleTest` bootstrapped wrong module | Listener registration, package, profile |
| Listener exists, waiting for wrong event class | Test waits for `ReceiptSent` while listener emits `ReceiptPrepared` | Event contract, type |
| Outcome event has different `paymentId` | `matching(…)` filters out valid result | Correlation IDs, mapping |
| `@Async` listener failed | Worker threw exception not propagated to test thread | Logs, exception handler, registry |
| Listener callback ran yet DB state invisible | Write tx uncommitted or stale read tx | `REQUIRES_NEW`, isolation, persistence context |
| Test waits for event not in contract | Listener only updates state | Wait on repository state instead of event |
| Timeout too tight in CI | Worker/DB genuinely slow | Bounded wait conditions, executor, performance |
| `ApplicationModules.verify()` fails | Cross-module dependency violated | Refactor API, named interface, cycles |

### 11.1. @ApplicationModuleTest Scope Can Be the Cause

Suppose `receipts` listens to `payments.PaymentCaptured`. In terms of static dependencies, consumer `receipts` imports the public event of producer `payments`:

```text
receipts → payments
```

If the test is placed in `payments` under `STANDALONE` mode, the `receipts` listener is typically absent from the test context. Enabling `DIRECT_DEPENDENCIES` on `payments` **does not automatically pull modules that depend on payments** into the context.

Instead:

- Test the publisher independently in `payments` with `PublishedEvents`.
- Test the consumer in `receipts` by publishing the public event as stimulus and waiting for the outcome.
- Use an integration test bootstrapping both publisher and consumer when verifying the real end-to-end flow from initial service to final outcome.

Do not open app-wide component scanning just to "find the listener" while bypassing Spring Modulith's architectural boundaries.

### 11.2. Wrong Wait Predicate

```java
.andWaitForEventOfType(ReceiptPrepared.class)
.matching(e -> orderId.equals(e.paymentId())) // Wrong ID field.
```

Even when the listener publishes the exact `ReceiptPrepared`, this predicate can stay `false` forever. Compare `paymentId` against `paymentId`, then assert `orderId` in the verification step.

With state waiting:

```java
.andWaitForStateChange(
        () -> store.findByPaymentId(paymentId).orElse(null),
        state -> state != null
                && state.status() == ReceiptStatus.READY)
```

The supplier must **read fresh data each time**, never closing over a snapshot captured before stimulating.

## 12. Evidence-Driven Timeout Debugging Workflow

### Step 1 — Identify the Event and Wait Condition

Record whether `Scenario` is waiting for `ReceiptPrepared` or `READY` state, and with which correlation key. Do not stop at the "timeout" message.

### Step 2 — Verify the Source Event

In a publisher test, assert with `PublishedEvents` that exactly one `PaymentCaptured` exists for `paymentId` with the right payload. If there is no source event, there is no reason to investigate `AFTER_COMMIT` yet.

### Step 3 — Inspect Transactions **at Publish Time**

Questions:

- Inside which transaction was the publisher invoked?
- Did `@Transactional` pass through a proxy?
- Does the test method have `@Transactional` creating an outer transaction?
- Did `TransactionTemplate` create an independent transaction or merely join an open one?
- Did the transaction commit, roll back, or remain pending?

During diagnosis you can inspect transaction status with `TransactionSynchronizationManager.isActualTransactionActive()` at publish time, though this is purely **technical telemetry**: an active transaction **does not** prove a subsequent commit succeeded.

### Step 4 — Verify the Listener Is in the Context

Check whether `@ApplicationModuleTest` resides in the producer or consumer module, its bootstrap mode, `@Component`/`@Profile`, and `@EnableAsync` configuration. Publishing an event does not require Spring to have a listener; hence a missing listener often causes a timeout rather than a bean error.

### Step 5 — Inspect Phase and fallbackExecution

`@TransactionalEventListener(AFTER_COMMIT)` will not run before commit. When publishing outside a transaction, `fallbackExecution` defaults to `false`. Do not casually change it to `@EventListener` when the contract requires post-commit execution.

### Step 6 — Check Worker Errors and Event/Result

Trace whether the listener started, threw an exception, or published an outcome. With `@Async`, errors can sit in worker threads. Use logs tagged by `paymentId` to link source and outcome.

### Step 7 — Inspect Post-Commit DB State

If the listener writes via JPA, verify the listener's transaction and read from a fresh persistence context/independent transaction. Distinguish database commits from outcome event emission.

### Step 8 — Re-run the Smallest Test

When permitted to execute in the project, illustrative command:

```bash
./mvnw -Dtest=ReceiptAfterCommitScenarioTests test
```

Or:

```bash
./gradlew test --tests "com.example.shop.receipts.ReceiptAfterCommitScenarioTests" --stacktrace
```

These are **reference commands**, not commands executed in this lesson. Only after identifying the cause and applying a targeted fix should you re-run the full suite/CI; never raise timeouts indefinitely or insert `Thread.sleep` as a fix for uncommitted transactions.

## 13. Decision Flowchart for Scenario Timeouts

```mermaid
flowchart TD
    A["Scenario timeout"] --> B{"Source event published?"}
    B -->|"No"| C["Fix publisher, inputs, matching"]
    B -->|"Yes"| D{"Listener in context?"}
    D -->|"No"| E["Fix bootstrap scope/profile"]
    D -->|"Yes"| F{"Listener requires AFTER_COMMIT?"}
    F -->|"No"| G["Check event type, async, exceptions"]
    F -->|"Yes"| H{"Published inside active tx?"}
    H -->|"No"| I["Fix transactional boundary or fallback contract"]
    H -->|"Yes"| J{"Source transaction committed?"}
    J -->|"No"| K["Fix @Transactional test, rollback, or commit point"]
    J -->|"Yes"| L{"Listener completed?"}
    L -->|"No"| M["Check worker, exceptions, retries"]
    L -->|"Yes"| N{"Event/state and predicate match?"}
    N -->|"No"| O["Fix matching, data, read visibility"]
    N -->|"Yes"| P["Test passes or timeout needs real latency investigation"]
```

If a database sits underneath, add a step checking **whether the listener's write transaction committed** before assuming the final state is durable.

## 14. Anti-Patterns and Fixes

| Anti-pattern | Risk | Replace with |
| --- | --- | --- |
| `@Transactional` on test then waiting for `AFTER_COMMIT` inside the method | Commit only comes after the method ends | Avoid outer test transaction; commit stimulus before waiting |
| Adding `@Commit` yet still waiting inside the method | End-of-test commit still has not occurred | Coordinate an explicit commit point |
| `TransactionTemplate(REQUIRED)` inside a test transaction assuming commit | Template joins the open transaction | Clarify ownership and propagation |
| Publishing outside a transaction and waiting for `AFTER_COMMIT` | Default callback does not run | Publish inside an appropriate transaction |
| Enabling `fallbackExecution=true` just to turn tests green | Changes post-commit semantics | Keep contract; fix stimulus/transaction |
| Switching `@TransactionalEventListener` to `@EventListener` | Consumer may run before rollback | Keep listener phase per business rules |
| `Thread.sleep(1000)` or huge timeout | Does not create a commit; slow/flaky CI | Create a real commit and wait on condition |
| Asserting only `PublishedEvents` has source event | Does not prove callback ran | Wait for outcome or post-commit state |
| Believing `flush()` is a commit | Data invisible outside transaction | Verify transaction commit and isolation |
| Writing JPA in AFTER_COMMIT without a new transaction | Side effects may lack a new commit | Use proper transaction boundary, e.g., REQUIRES_NEW |
| Calling `@Transactional` method via self-invocation | Proxy may not open transaction | Design proper bean call paths |
| Opening all modules to find a consumer | Loses isolation, masks invalid dependencies | Test consumer or properly scoped integration |
| Deleting architecture gate when event tests fail | Loses module boundary verification | Keep `ApplicationModules.verify()` independent |

## 15. Quality Gates in CI

For **SPRING_MODULITH_VERIFICATION_TESTING** to safeguard both architecture and behavior, separate checks into layers:

| Gate | Contract | Errors caught |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(…).verify()` | Dependency cycles, accessing implementation details, `allowedDependencies` violations |
| **Publisher module test** | `@ApplicationModuleTest` + `PublishedEvents` | Missing/wrong/duplicate source events |
| **Listener transaction test** | Event published in a real committed tx | `AFTER_COMMIT` never fired due to uncommitted transaction |
| **Scenario outcome test** | `andWaitForEventOfType` or `andWaitForStateChange` | Listener fails to reach business milestone |
| **Database integration test** | Repository reads side effects post-commit | Mapping/DDL/transaction/visibility bugs |
| **Retry/idempotency test** | No duplicate side effects on redelivery | Duplicate processing and races |

### 15.1. Principles for Stable CI

1. **Isolate tests:** generate unique `paymentId`s; never rely on state from prior tests.
2. **Control transactions:** place commits at explicit points before waiting for post-commit callbacks.
3. **Do not hold test transactions open too long:** avoid stale visibility/caching and blocked callbacks.
4. **Bound wait durations:** use finite timeouts meaningful for async/DB; never turn them into a workaround for uncommitted transactions.
5. **Observe the right outcome:** wait for outcome events or repository state per contract.
6. **Log by correlation ID:** record source publish, transaction commit/rollback, listener start/fail/finish, and outcome.
7. **Also run the architecture gate:** green runtime tests do not prove valid API dependencies.

### 15.2. Distinguishing Architecture Errors from Transaction Errors

Illustrative architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the example's `@SpringBootApplication` class. `receipts` imports `payments.PaymentCaptured` via `payments`'s public API; `verify()` checks whether that dependency and other rules are valid.

**Uncommitted-transaction errors** are **runtime/test orchestration** bugs. A passing architecture gate does not mean the listener will be called; conversely, a full working context with `@Async` does not authorize a consuming module to access another module's internal package.

## 16. Practice Exercises

Use `PaymentCaptured`, `ReceiptAfterCommitListener`, and `ReceiptAfterCommitScenarioTests`:

1. **Happy path:** use `TransactionTemplate` to publish the event inside a real transaction, commit it, then wait for `ReceiptPrepared` by `paymentId`. Assert `ReceiptState.READY`.
2. **Reproduce timeout:** add `@Transactional` to the test method and use a `REQUIRED` template inside. Explain why the `AFTER_COMMIT` callback has not run while `Scenario` is waiting.
3. **Check @Commit:** try adding `@Commit` while still waiting inside the method; describe the real commit time and why it does not resolve the wait cycle.
4. **Publish outside transaction:** call `publisher.publishEvent(…)` directly without a template. Predict whether a listener with `fallbackExecution=false` handles it.
5. **Rollback:** publish the event inside the template then mark rollback-only. Verify via a controlled test that the `AFTER_COMMIT` callback does not run.
6. **Wrong transaction boundary:** create an `@Transactional` method invoked internally within the same bean; examine proxy/self-invocation and its effect on the callback.
7. **Remove @EnableAsync:** change the async config and analyze the difference between synchronous and asynchronous post-commit callbacks.
8. **Wrong predicate:** switch matching from `paymentId` to `orderId` to observe how a timeout can occur even when the listener finishes.
9. **State instead of event:** stop publishing `ReceiptPrepared`; use `andWaitForStateChange` to wait for `READY`. Note the limitations of an in-memory store.
10. **Real repository:** replace the map with a JPA repository and a new transaction in the persistence service. Read post-commit state via an independent transaction.
11. **Crash window:** assume the process crashes after DB commit yet before publishing the outcome event. Propose an outbox/retry/idempotency design instead of trusting a single test to prove exactly-once.
12. **Architecture:** run `ApplicationModules.verify()` to check the `receipts → payments` dependency via the public event.
13. **CI:** record upon failure: whether the source event exists, whether a transaction was active, whether commit occurred, whether the listener is in context, and what the outcome event/state showed.

**Completion criteria:** the learner can reproduce a timeout caused by an open test transaction, fix it with a real commit before waiting, distinguish source publishing from post-commit callbacks, and verify committed side effects when using a database.

## 17. Self-Check Questions

**Question 1.** `PublishedEvents` sees `PaymentCaptured`. Is that enough to conclude the `AFTER_COMMIT` listener ran?

**Answer:** No. The source event may have been published inside an open transaction, a rolled-back transaction, or outside any transaction; post-commit listeners have separate activation requirements.

**Question 2.** Why can an `@Transactional` test method waiting in `Scenario` time out even when production code is correct?

**Answer:** The test transaction stays open while the wait executes. An `AFTER_COMMIT` callback fires only after commit, which normally does not happen until the test method exits; if rolled back, the callback never runs.

**Question 3.** Does merely adding `@Commit` to the test make the callback run while `Scenario` is waiting?

**Answer:** Not automatically. `@Commit` applies when the test-managed transaction ends; the method may still be waiting before that point.

**Question 4.** Does `TransactionTemplate` returning guarantee the transaction committed?

**Answer:** Only when the template **owns the transaction** and commits cleanly. With `REQUIRED` propagation beneath an outer transaction, the template merely joins that transaction and returns while the outer transaction stays open.

**Question 5.** An event is published outside a transaction, and an `@TransactionalEventListener(AFTER_COMMIT)` listener has `fallbackExecution=false`. Will it run?

**Answer:** No. That is the default semantics of transaction-bound listeners. Tests must trigger the transaction per contract rather than increasing timeouts.

**Question 6.** A post-commit listener published `ReceiptPrepared`. Does that prove the database committed the receipt record?

**Answer:** Not necessarily. Check when the outcome is published relative to the write transaction, and inspect the repository from an independent post-commit transaction.

**Question 7.** Does `entityManager.flush()` replace a commit?

**Answer:** No. Flushing syncs changes within the transaction, yet does not end the transaction and does not trigger `AFTER_COMMIT` callbacks for the source transaction.

**Question 8.** Is enabling `fallbackExecution=true` to turn tests green always right?

**Answer:** No. It alters processing rules when no transaction exists, potentially producing side effects even when the source never committed per the business contract.

**Question 9.** A test in `payments` under `STANDALONE` mode lacks the `receipts` listener. Should you conclude the transaction never committed?

**Answer:** No. Verify the listener exists in the context first. Missing-consumer timeouts and uncommitted-transaction timeouts are two independent causes.

**Question 10.** Why must `ApplicationModules.verify()` run even when post-commit integration tests pass?

**Answer:** Verification protects module dependency structure, whereas post-commit tests protect runtime processing behavior. Neither test replaces the other's role.

## Conclusion

**Timeouts caused by uncommitted transactions** typically arise when a test has published a source event yet **waits for a listener triggered only after commit**, while the transaction remains open or will roll back. To diagnose, trace in order: **source event → transaction at publish time → commit/rollback → listener in context → async outcome → committed state**. In `@ApplicationModuleTest`, use `TransactionTemplate` to establish a genuine commit boundary **before waiting in `Scenario`**, avoiding outer test-managed transactions that inadvertently block callbacks. When listeners write to a database, verify the new transaction and post-commit visibility; when using events, filter by correlation ID. Maintain `ApplicationModules.verify()` alongside event and database quality gates in CI to protect both architectural boundaries and transaction lifecycles.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework Reference — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Framework Reference — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework Reference — Annotation-driven Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html)
- [Spring Framework Reference — Asynchronous Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
- [Awaitility — Usage](https://github.com/awaitility/awaitility/wiki/Usage)
