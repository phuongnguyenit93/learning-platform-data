# Practice Project 008: Verifying That Events Fire Only After Transaction Commit

> **Chapter:** Practice Project  
> **Scope:** Spring Modulith Verification & Testing — verifying event transaction boundaries across modules, committed data visibility, and rollback behavior.

## 1. Problem Statement and Completion Criteria

In a sales system, the **orders** module confirms an order inside a transaction. After the order is confirmed successfully, another module may send notifications, record an audit log, or update a read model based on the `OrderConfirmed` event. If the transaction fails, those tasks must absolutely never process the order as if it were confirmed.

The project defines four verifiable outcomes:

| Scenario | Was Event Published? | Did `AFTER_COMMIT` Listener Run? | Is Confirmation Data Durably Persisted? |
|---|---|---|---|
| Inside transaction, before commit | Yes | **Not yet** | Not visible from another transaction |
| Transaction commits successfully | Yes | **Yes** | Yes |
| Transaction rolls back | Possibly, before rollback | **No** | No |
| Published outside a transaction | Yes | **No**, with `fallbackExecution=false` | Not applicable |

**Passing criteria:** JUnit 5 runs green for commit, rollback, exception, and out-of-transaction publishing; the test also confirms the listener sees the committed state from **an independent transaction**. That is stronger evidence than merely counting listener invocations.

## 2. Pinpointing Timing: Publishing vs. Event Handling

In Spring Framework, calling `ApplicationEventPublisher.publishEvent(event)` can happen **right inside the business transaction**. That call notifies the event infrastructure, whereas a listener annotated with `@TransactionalEventListener(phase = AFTER_COMMIT)` **waits for the transaction to commit successfully** before executing its method.

~~~text
T0  BEGIN TRANSACTION
T1  Read/update orders; call publishEvent(OrderConfirmed)
T2  PublishedEvents can see OrderConfirmed; AFTER_COMMIT listener has not run yet
T3  COMMIT succeeds; order data is durable
T4  AFTER_COMMIT listener runs (synchronous without @Async)

If ROLLBACK at T3: skip AFTER_COMMIT listener.
~~~

In this lesson, "events fire only after commit" is verified in the sense that **consumer effects are never executed before commit**. Do not mistakenly think Spring defers the `publishEvent(...)` call itself until after commit. If the requirement is to **publish messages to Kafka/RabbitMQ** reliably, you need a transactional outbox / event publication registry; merely annotating a listener does not prevent message loss on process crash.

Mechanisms commonly confused:

- `@EventListener`: executes synchronously on publish (unless configured async), even before commit.
- `@TransactionalEventListener`: defaults to `AFTER_COMMIT`, executes after successful commit; skipped if there is no active transaction unless `fallbackExecution` is enabled.
- Spring Modulith's `@ApplicationModuleListener`: combines `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`. Because it is asynchronous, the consumer may complete **later** than when the service returns.

## 3. Preparing the Project and Module Boundaries

The example uses Java 17+, Spring Boot 3.x/4.x compatible with your project's Spring Modulith version, JUnit Jupiter, Spring Data JPA, and H2. Use your existing project's Spring Modulith dependency management/BOM to manage versions; the following Gradle declarations list the required dependencies:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    runtimeOnly 'com.h2database:h2'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Example layout: the application class is in the root package `com.example.shop`, while the test and observed beans sit under the `orders` module. Keeping **CommitProbe** in the same module is strictly for this lab; when moving the real listener to a `notification` module, test the consumer module or the full application so both producer and consumer are booted.

~~~text
com.example.shop
  ShopApplication.java
  orders/
    OrderConfirmed.java
    OrderEntity.java
    OrderRepository.java
    OrderService.java
    CommitProbe.java
    AsyncAudit.java
src/test/java/com/example/shop/orders/
    OrderCommitBoundaryTests.java
~~~

`ShopApplication.java`:

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;

@SpringBootApplication
@EnableAsync
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

In `src/test/resources/application.properties`, use an isolated H2 schema for the test:

~~~properties
spring.datasource.url=jdbc:h2:mem:after_commit_lab;DB_CLOSE_DELAY=-1
spring.datasource.driver-class-name=org.h2.Driver
spring.jpa.hibernate.ddl-auto=create-drop
spring.jpa.open-in-view=false
~~~

## 4. Implementing the Producer and Business Transaction

The event carries only an ID and never attaches a JPA entity bound to a persistence context. Post-commit consumers can query persisted state themselves.

**`orders/OrderConfirmed.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(UUID orderId) {}
~~~

**`orders/OrderEntity.java`**

~~~java
package com.example.shop.orders;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.UUID;

@Entity
@Table(name = "shop_orders")
class OrderEntity {

    @Id
    private UUID id;

    private boolean confirmed;

    protected OrderEntity() {} // JPA

    OrderEntity(UUID id) {
        this.id = id;
    }

    void confirm() {
        confirmed = true;
    }

    boolean isConfirmed() {
        return confirmed;
    }
}
~~~

**`orders/OrderRepository.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {}
~~~

**`orders/OrderService.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(OrderRepository orders, ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public UUID create() {
        UUID id = UUID.randomUUID();
        orders.save(new OrderEntity(id));
        return id;
    }

    @Transactional
    public void confirm(UUID id) {
        OrderEntity order = orders.findById(id).orElseThrow();
        order.confirm();
        publisher.publishEvent(new OrderConfirmed(id));
    }
}
~~~

Both `public @Transactional` methods are called from another bean through a Spring proxy. In the test, `confirm(id)` joins the transaction opened by `TransactionTemplate`; the event is published before the outermost transaction finishes. That is precisely what needs to be proven.

## 5. A Listener Measuring Both Execution Timing and Committed Data

Checking `probe.called(id)` **after** commit is not enough: a listener misconfigured as `BEFORE_COMMIT` can still pass a "was called" assertion. The probe below intentionally opens a **`REQUIRES_NEW` transaction** to read the order's state at the exact moment the listener runs.

**`orders/CommitProbe.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.support.TransactionTemplate;

@Component
public class CommitProbe {

    private final OrderRepository orders;
    private final TransactionTemplate independentRead;
    private final ConcurrentHashMap<UUID, Boolean> observed = new ConcurrentHashMap<>();

    public CommitProbe(OrderRepository orders, PlatformTransactionManager txManager) {
        this.orders = orders;
        this.independentRead = new TransactionTemplate(txManager);
        this.independentRead.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRES_NEW
        );
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        Boolean persisted = independentRead.execute(ignored ->
            orders.findById(event.orderId())
                  .map(OrderEntity::isConfirmed)
                  .orElse(false)
        );
        observed.put(event.orderId(), Boolean.TRUE.equals(persisted));
    }

    public boolean called(UUID id) {
        return observed.containsKey(id);
    }

    public boolean sawCommittedState(UUID id) {
        return Boolean.TRUE.equals(observed.get(id));
    }

    public void clear() {
        observed.clear();
    }
}
~~~

In H2 with the default `READ_COMMITTED` isolation level, a new transaction **cannot see** uncommitted updates from the source transaction. Therefore, `sawCommittedState(id)` distinguishes `BEFORE_COMMIT` from `AFTER_COMMIT`, even when both execute before `executeWithoutResult` returns.

The probe uses in-memory state and belongs to this lab. For a real listener writing to the database, you need a separate post-commit transaction (such as `@ApplicationModuleListener`); never rely on the old transaction because the commit has already completed.

## 6. JUnit: Four Checks Right at the Commit Boundary

**`src/test/java/com/example/shop/orders/OrderCommitBoundaryTests.java`**

~~~java
package com.example.shop.orders;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@ApplicationModuleTest
class OrderCommitBoundaryTests {

    @Autowired OrderService orders;
    @Autowired OrderRepository repository;
    @Autowired CommitProbe probe;
    @Autowired ApplicationEventPublisher publisher;
    @Autowired PlatformTransactionManager transactionManager;

    private TransactionTemplate transactions;

    @BeforeEach
    void prepare() {
        transactions = new TransactionTemplate(transactionManager);
        probe.clear();
    }

    @Test
    void publishesInsideTransaction_butDeliversOnlyAfterCommit(
        PublishedEvents published
    ) {
        UUID id = orders.create(); // create() has already committed upon return

        transactions.executeWithoutResult(tx -> {
            orders.confirm(id);

            // Publisher already emitted the event while the transaction is still open.
            assertThat(published.ofType(OrderConfirmed.class)
                    .matching(OrderConfirmed::orderId, id))
                .hasSize(1);

            // AFTER_COMMIT consumer must not run yet.
            assertThat(probe.called(id)).isFalse();
        });

        // Template returns after commit and synchronous callbacks finish.
        assertThat(probe.called(id)).isTrue();
        assertThat(probe.sawCommittedState(id)).isTrue();
        assertThat(repository.findById(id).orElseThrow().isConfirmed()).isTrue();
    }

    @Test
    void rollback_discardsDeliveryAndDatabaseChange() {
        UUID id = orders.create();

        transactions.executeWithoutResult(tx -> {
            orders.confirm(id);
            assertThat(probe.called(id)).isFalse();
            tx.setRollbackOnly();
        });

        assertThat(probe.called(id)).isFalse();
        assertThat(repository.findById(id).orElseThrow().isConfirmed()).isFalse();
    }

    @Test
    void exception_rollsBackAndDoesNotDeliver() {
        UUID id = orders.create();

        assertThatThrownBy(() -> transactions.executeWithoutResult(tx -> {
            orders.confirm(id);
            throw new IllegalStateException("simulated failure");
        })).isInstanceOf(IllegalStateException.class);

        assertThat(probe.called(id)).isFalse();
        assertThat(repository.findById(id).orElseThrow().isConfirmed()).isFalse();
    }

    @Test
    void outsideTransaction_doesNotRunTransactionalListener() {
        UUID id = UUID.randomUUID();
        publisher.publishEvent(new OrderConfirmed(id));

        // fallbackExecution defaults to false.
        assertThat(probe.called(id)).isFalse();
    }
}
~~~

**Why does this test verify a real commit?**

1. `orders.create()` completes its order-creation transaction **before** the test begins verifying confirmation; the baseline row can be queried independently.
2. `TransactionTemplate` creates a test-controlled commit boundary. `OrderService.confirm()` uses default `REQUIRED` propagation and joins the open transaction.
3. While still inside the callback, `PublishedEvents` already sees the event, yet `CommitProbe` has not run. After the callback exits cleanly, Spring commits the transaction and then invokes the `AFTER_COMMIT` listener.
4. Inside the listener, `REQUIRES_NEW` reads `confirmed=true` **from a different transaction**. Changing the probe's annotation to `BEFORE_COMMIT` makes this read `false` (under the noted isolation) and fails the commit test.
5. In the rollback and exception branches, `confirmed` remains `false`; no `AFTER_COMMIT` callback runs.

Do not annotate this JUnit class or method with `@Transactional`: Spring Test normally rolls back the test transaction when it finishes, so calling the service inside it would not produce the commit you want to verify.

## 7. Interpreting Evidence and Running Negative Probes

| Assertion | What It Proves | What It Does Not Prove |
|---|---|---|
| `PublishedEvents` contains `OrderConfirmed` inside callback | Producer called publish | Listener ran |
| `probe.called(id) == false` before commit | Listener did not run prematurely | Listener will definitely run later |
| `probe.called(id) == true` after commit | Listener ran | Listener ran at `AFTER_COMMIT` vs. `BEFORE_COMMIT` |
| `probe.sawCommittedState(id) == true` | Data read by an independent transaction after commit | Event was reliably sent to an out-of-process broker |
| Rollback neither invokes probe nor saves data | Listener does not process failed transactions | Async listener retry mechanism |

To self-evaluate test quality, try **mutations** on a scratch copy:

- Change `@TransactionalEventListener` to `@EventListener`: the commit test must fail immediately at the "not called yet" assertion.
- Change phase to `BEFORE_COMMIT`: the probe may run as commit begins, yet **cannot see committed data from an independent transaction**; the `sawCommittedState` assertion must fail.
- Remove `@Transactional` from `OrderService.confirm` while still calling it inside `TransactionTemplate`: the test may **stay green** because the outer transaction is open. Add a test calling the service directly to verify the service's annotation, or check transactions via dedicated instrumentation. Do not assume the current suite covers all invocation paths.

If the mutation test remains green after changing the phase, verify whether the listener is actually loaded in `@ApplicationModuleTest` and whether the independent transaction shares a persistence context with the original transaction.

## 8. Extending to Asynchronous `@ApplicationModuleListener`

After verifying commit boundaries with a synchronous listener, add an asynchronous consumer to verify real Spring Modulith behavior. In this lab, the consumer stays inside `orders` so it is bootstrapped by default `@ApplicationModuleTest`.

**`orders/AsyncAudit.java`**

~~~java
package com.example.shop.orders;

import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class AsyncAudit {

    private final Set<UUID> processed = ConcurrentHashMap.newKeySet();

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        processed.add(event.orderId());
    }

    public boolean processed(UUID id) {
        return processed.contains(id);
    }
}
~~~

Because `@ApplicationModuleListener` executes asynchronously, **never** write `assertThat(asyncAudit.processed(id)).isTrue()` immediately after `orders.confirm(id)`: the callback may not have finished even though the commit completed. Use Spring Modulith's `Scenario` instead:

~~~java
// Add import to OrderCommitBoundaryTests:
import org.springframework.modulith.test.Scenario;

// Add field:
@Autowired AsyncAudit asyncAudit;

// Add test method:
@Test
void asyncConsumerEventuallyProcessesCommittedEvent(Scenario scenario) {
    UUID id = orders.create();

    scenario.stimulate(() -> orders.confirm(id))
        .andWaitForStateChange(
            () -> asyncAudit.processed(id),
            Boolean.TRUE::equals
        )
        .andVerify(handled -> assertThat(handled).isTrue());

    assertThat(probe.sawCommittedState(id)).isTrue();
}
~~~

`Scenario.stimulate(...)` opens a transaction for the stimulus and **commits before waiting** for outcomes; avoid writing tests expecting changes to be rolled back automatically by the test. Because each test here generates a fresh ID and no consumer reuses IDs, in-memory state does not bleed across tests. For long-lived DB tests, clean up rows explicitly or use appropriate `andCleanup(...)` hooks.

When extracting `AsyncAudit` into a **notification** module, place the integration test in the consumer's package and enable `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` **if** the consumer declares a dependency on the producer module. That mode boots the current module and its dependencies; it does not automatically boot event-listening modules if the test lives in the producer.

## 9. Transaction Branches That Commonly Mislead Tests

**Nested transactions:** `REQUIRED` normally joins an existing transaction; only committing the **outermost** transaction triggers `AFTER_COMMIT`. If a producer uses `REQUIRES_NEW`, its event binds to the inner transaction and may fire before the outer transaction commits. Align this choice with business boundaries.

**Same-class calls:** calling `this.confirm(id)` from another method in the same class bypasses the Spring AOP proxy, so `@Transactional` on `confirm` has no independent effect. Tests should invoke the service through the injected bean, matching production.

**Non-transactional events:** with default `@TransactionalEventListener`, events without an active transaction are ignored. Never turn on `fallbackExecution=true` just to turn a test "green," as that alters the after-commit requirement.

**Async races:** `Thread.sleep(...)` does not make asynchronous tests deterministic. Use `Scenario`/Awaitility to wait on bounded conditions and assert only observable state or side effects.

**Reading data inside callbacks:** right after commit, original transaction resources may still be bound to the thread; accessing the DB via the old transaction can be misleading. The `REQUIRES_NEW` pattern in the probe enforces an isolated read scope; for production listeners, design for idempotency and failure retries.

## 10. Module Boundaries, Databases, and Event Delivery Reliability

Spring Modulith organizes modules by package. The `OrderConfirmed` event should belong to the `orders` module's public API, with consumers never importing internal producer entities or repositories. When moving the consumer to a `notification` module, pass only identifiers in the event so the consumer queries via exposed APIs or maintains its own module-local data.

`@ApplicationModuleTest` tests the behavior of bootstrapped modules and can automatically verify architectural boundaries. However, passing commit/rollback tests **do not prove** crash-safe delivery: a process can terminate after the DB commits yet before the async listener runs.

For workflows where events must never be lost, add **Spring Modulith's Event Publication Registry** with appropriate storage (JPA/JDBC/MongoDB depending on the project). The registry records publications for transactional listeners inside the source transaction and tracks completion; design resubmission and idempotent consumers to avoid duplicate effects on redelivery. Testing this layer requires scenarios where listeners throw exceptions, observing incomplete publication records, and triggering resubmission using your version's API. This lesson focuses on the **commit boundary** and does not claim in-memory tests prove durable retries.

For requirements like "push to Kafka only after commit," separate three things: the transaction saving the order, writing the outbox/registry in the same transaction, and sending to the broker after commit. Writing a bare `@TransactionalEventListener(AFTER_COMMIT)` that sends directly to a broker without an outbox can still lose messages on crash.

## 11. Running Tests, Quality Gate, and Acceptance Criteria

In a Gradle project configured with Spring Boot and a compatible Spring Modulith BOM, run:

~~~bash
./gradlew test --tests '*OrderCommitBoundaryTests'
~~~

To lock down cross-module dependency boundaries in CI, add a separate architecture test (placed in the application's root package):

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {
    @Test
    void modulesRespectDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

The task is accepted when: (1) commit tests prove **not processed before commit, processed after commit, and committed state observed from an independent transaction**; (2) rollback and exception tests ensure no processing and unchanged data; (3) the non-transactional test demonstrates `fallbackExecution=false`; (4) the `Scenario` test proves the async consumer completes eventually; (5) the architecture test finds no invalid dependencies; (6) CI runs JUnit and fails the build when any assertion fails.

**Self-check questions:** If you switch the listener from `AFTER_COMMIT` to `BEFORE_COMMIT`, which assertion catches it? If the listener moves to the **notification** module while the test still boots only **orders**, why might the test stay "green" even though the production consumer was never created? If an event is sent to a broker after commit, during what window can messages still be lost?

**Official references:** [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html), [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html), [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html).
