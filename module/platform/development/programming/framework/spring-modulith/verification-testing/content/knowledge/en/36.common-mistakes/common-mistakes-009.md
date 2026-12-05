# Asserting Directly Against Internal Packages

In the **Common Mistakes** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** module, an anti-pattern that frequently appears when writing tests for Spring Modulith applications is: **tests of one module directly importing entities, repositories, services, or listeners from another module's `internal` package solely to perform assertions**. The test may pass, yet it has turned an implementation detail into a brittle test dependency. When the owning module changes its repository, table structure, or event-handling strategy while keeping its public API intact, tests in another module can still fail unreasonably.

This issue does not mean “all unit tests are forbidden from inspecting internal code.” You must distinguish **testing implementation details belonging to the owning module itself** from **testing the contract between two modules**. This lesson uses `orders` publishing `OrderPlaced` and `invoicing` creating `InvoiceCreated` to show where to assert, where not to assert, and which checks can verify both architecture and behavior.

After this lesson, you will be able to spot assertions crossing module boundaries; design tests around public APIs, events, or business outcomes; apply `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario` in the right places; understand the limits of `ApplicationModules.verify()` regarding test sources; and build a CI checklist that reduces coupling without losing regression detection.

## 1. Anti-Pattern: Tests Using Implementation Details as the Success Criterion

A test placed in `com.example.shop.orders` wants to verify that “when an order is placed, the system creates an invoice.” Rather than observing `invoicing`'s contract, the test author reaches straight for the internal repository:

```java
// WRONG PATTERN — illustrates a public Java repository
// located inside another module's internal package.
package com.example.shop.orders;

import com.example.shop.invoicing.internal.InvoiceJpaRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersLeaksInvoiceInternalsTests {

    @Autowired
    InvoiceJpaRepository invoices;

    @Test
    void placesOrderAndInspectsForeignRepository() {
        // orderService.place(orderId, amount);
        // assertThat(invoices.findByOrderId(orderId)).isPresent();
    }
}
```

This is an **intentional anti-pattern snippet**, assuming a project actually declared a `public InvoiceJpaRepository` inside `invoicing.internal`; that repository **is not part of the complete demo source in later sections**. Do not copy it into a project expecting it to compile. It illustrates the problem even when Java permits importing a `public` type.

Such a test creates at least four unnecessary dependencies:

1. **Package dependency:** `orders` knows the name `invoicing.internal` even though that package is not published as a module API.
2. **Data dependency:** the assertion knows specific entities/tables/indexes instead of the invoice outcome promised by the domain.
3. **Infrastructure dependency:** the `orders` module test may have to bootstrap JPA, datasources, migrations, and repositories of `invoicing`.
4. **Timing dependency:** if the `invoicing` listener executes asynchronously or after commit, reading the repository immediately after `place()` can be premature.

### 1.1. Why Can the Test Still Pass?

An application or integration test scanning all packages can instantiate the internal repository. The test calls `findByOrderId`, sees the row, and passes. Yet “pass” only proves **conditions under the current implementation** hold, not that module boundaries are valid.

When `invoicing` switches from JPA to an event-sourced read model, or replaces the `invoice` table with a different projection while still emitting the same `InvoiceCreated`, the `orders` test breaks even though observable behavior remains valid. This is **false coupling** between a consumer test and a supplier implementation.

### 1.2. Harder-to-Spot Variants

| Boundary-crossing assertion | What is being locked down | Better way to observe |
| --- | --- | --- |
| `assertThat(invoiceJpaRepository.findById(id))` from an `orders` test | `invoicing`'s repository and entity | Public query API or contract result event |
| `assertThat(invoiceEntity.getInternalStatus())` | Internal state machine/entity | Public `InvoiceView`/business status |
| `verify(invoicingInternalService).create(…)` | Internal call graph | Business outcome, event, persisted public state |
| `ReflectionTestUtils.getField(listener, "buffer")` | Private fields and buffer implementation | Callback outcome/appropriate public metric |
| Reading internal tables directly via JDBC from another module's test | Internal physical schema/columns | Query contract or integration test owned by the supplier module |
| `assertThat(publisher.events)` via a private collection | Event publisher mechanism | `PublishedEvents` by type/correlation key |

Not every SQL query in an integration test is wrong: migration and integrity tests **owned by the module itself** are entitled to inspect its schema. The anti-pattern here is **another module treating internal structure as a long-term test contract**.

## 2. Java `public` Differs from Spring Modulith Public API

In Spring Modulith by default, direct subpackages under the root application package are typically application modules. The **root package of each application module** is its default API; subpackages like `internal` are internal details unless intentionally exposed through a mechanism such as `@NamedInterface`.

Example:

```text
com.example.shop
├── orders                       # Root API of orders
│   ├── OrderPlaced.java         # Public contract
│   └── OrderPlacementService.java
└── invoicing                    # Root API of invoicing
    ├── InvoiceQueries.java      # Public query contract
    ├── InvoiceView.java         # Public response DTO
    ├── InvoiceCreated.java      # Public event contract
    └── internal                 # NOT part of the default API
        ├── InvoiceStore.java
        ├── InvoiceRow.java
        ├── InvoiceQueryAdapter.java
        └── OrderInvoicingListener.java
```

**A class being Java `public` only governs Java language accessibility**; it does not mean the class is a valid Spring Modulith API. If `public InvoiceJpaRepository` sits in `invoicing.internal`, Java code in another package can import it on a standard classpath, yet doing so still violates module architectural boundaries.

Conversely, if `InvoiceStore` is package-private, an `orders` test importing it may **fail to compile** due to Java visibility right away. These are two distinct layers of protection:

- **Java compiler/JPMS:** Java visibility, exports, and access rules.
- **Spring Modulith verifier:** dependency and exposure rules under the application module model.
- **Test design:** choosing contract-aligned observables, even when the compiler does not forbid access.

### 2.1. A Named Interface Is an Intentional Exception, Not a Trick to Test into Internals

If a group of types genuinely needs to be consumed by another module, you can move them into a dedicated public package, such as `invoicing.query`, and mark it:

```java
// invoicing/query/package-info.java
@org.springframework.modulith.NamedInterface("query")
package com.example.shop.invoicing.query;
```

Dependent modules can declare the boundary:

```java
// reporting/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "invoicing :: query")
package com.example.shop.reporting;
```

This is an **alternative architectural variant** to the example using `invoicing`'s root API in the following sections. If you move `InvoiceQueries`/`InvoiceView` to `invoicing.query`, update packages and imports accordingly. `query` in `allowedDependencies` is the **logical named interface name**, not a Java package name.

Never slap `@NamedInterface("internal")` onto an entire implementation package solely because a test wants to inject a repository. That **needlessly widens the contract** and encourages long-term coupling.

## 3. Choosing the Right Assertion Level: Input, Contract, and Side Effect

Before writing a test, answer **what the module promises to callers or consumers**. For the order-placement-to-invoicing flow:

```mermaid
flowchart LR
    O["orders public use case"] -->|"OrderPlaced"| E["ApplicationEventPublisher"]
    E -->|"public event"| L["invoicing.internal listener"]
    L --> S["internal InvoiceStore"]
    S --> Q["public InvoiceQueries"]
    L -->|"InvoiceCreated"| R["public result event"]
    T1["orders module test"] -.->|"assert OrderPlaced"| E
    T2["invoicing module test"] -.->|"assert InvoiceQueries / InvoiceCreated"| Q
    T2 -.-> R
```

There are **three contract layers** that should be tested separately:

| Test | Right objective | Must not depend on |
| --- | --- | --- |
| `orders` module test | `OrderPlacementService` emits an `OrderPlaced` with the right payload | `invoicing.internal.InvoiceStore` |
| `invoicing` module test | Processes `OrderPlaced` into `InvoiceView`/`InvoiceCreated` | `orders` controllers/internal repositories |
| Cross-module integration | Full flow caller → publisher → consumer → outcome | Private fields or internal helper call counts outside the contract |

If the `invoicing` module **does not expose any public query** and its contract is solely emitting `InvoiceCreated`, tests should assert **the public event** rather than inventing a query interface **just for testing**. Conversely, if a reporting service genuinely needs to read invoices, `InvoiceQueries` and `InvoiceView` can be a reasonable business-facing API.

### 3.1. Events and State Carry Different Meanings

`PublishedEvents` shows that an event was **published inside the test context**; it does not prove on its own that a listener finished processing, JPA committed, or a message broker ACKed. `Scenario` waits for conditional outcome milestones, whereas a public query can verify the created state.

Match the check to the contract:

- **Publish-only contract** → `PublishedEvents.ofType(…).matching(…)`.
- **Listener producing a result event contract** → `Scenario.andWaitForEventOfType(…)`.
- **Public read-model contract** → `InvoiceQueries.findByOrderId(…)`.
- **Durability/JPA migration contract** → integration test owned by the module, verifying data after commit.

Do not use assertions on `InvoiceRow.internalFlag` to substitute for any of the contracts above.

## 4. Java 17 Example: Decoupled Public Contract and Internal Implementation

The example below uses an **in-memory** repository to focus on module boundaries without requiring a database. Source classes are presented in separate files; when moving to production JPA, add transaction/SQL integration tests.

### 4.1. Root Application Class

File `com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

### 4.2. Producer `orders` Publishes a Public Event

File `orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        BigDecimal amount) {
}
```

File `orders/OrderPlacementService.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacementService {

    private final ApplicationEventPublisher publisher;

    public OrderPlacementService(
            ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void place(UUID orderId, BigDecimal amount) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(amount, "amount");
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "amount must be positive");
        }
        publisher.publishEvent(new OrderPlaced(orderId, amount));
    }
}
```

`OrderPlacementService` **does not import `invoicing`** and does not need to know whether consumers use JPA, SQL, or an event-sourced projection. The `orders` module test only needs to verify its outgoing source event, never reaching into the consumer module's data.

### 4.3. Public API of `invoicing`

File `invoicing/InvoiceStatus.java`:

```java
package com.example.shop.invoicing;

public enum InvoiceStatus {
    PREPARED
}
```

File `invoicing/InvoiceView.java`:

```java
package com.example.shop.invoicing;

import java.math.BigDecimal;
import java.util.UUID;

public record InvoiceView(
        UUID orderId,
        BigDecimal amount,
        InvoiceStatus status) {
}
```

File `invoicing/InvoiceQueries.java`:

```java
package com.example.shop.invoicing;

import java.util.Optional;
import java.util.UUID;

public interface InvoiceQueries {
    Optional<InvoiceView> findByOrderId(UUID orderId);
}
```

File `invoicing/InvoiceCreated.java`:

```java
package com.example.shop.invoicing;

import java.math.BigDecimal;
import java.util.UUID;

public record InvoiceCreated(
        UUID orderId,
        BigDecimal amount) {
}
```

Intentional point: these types describe **invoices by contract**, without exposing JPA entities, transaction managers, repository methods, or table names. `invoicing` can change the implementation of `InvoiceQueries` without breaking assertions on `InvoiceView`.

### 4.4. Internal Row and Store, Hidden Outside the Module

File `invoicing/internal/InvoiceRow.java`:

```java
package com.example.shop.invoicing.internal;

import java.math.BigDecimal;
import java.util.UUID;

record InvoiceRow(
        UUID orderId,
        BigDecimal amount,
        String internalStorageCode) {
}
```

File `invoicing/internal/InvoiceStore.java`:

```java
package com.example.shop.invoicing.internal;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Component;

@Component
class InvoiceStore {

    private final ConcurrentMap<UUID, InvoiceRow> rows =
            new ConcurrentHashMap<>();

    boolean insertIfAbsent(InvoiceRow row) {
        return rows.putIfAbsent(row.orderId(), row) == null;
    }

    Optional<InvoiceRow> find(UUID orderId) {
        return Optional.ofNullable(rows.get(orderId));
    }

    void remove(UUID orderId) {
        rows.remove(orderId);
    }
}
```

`InvoiceStore` and `InvoiceRow` are **package-private**. Outside the `invoicing.internal` package, the compiler prevents direct access. If `ConcurrentHashMap` is replaced with JPA, no test outside the module has to change just because `InvoiceRow` disappears.

### 4.5. Internal Adapter Implementing the Public Query Contract

File `invoicing/internal/InvoiceQueryAdapter.java`:

```java
package com.example.shop.invoicing.internal;

import com.example.shop.invoicing.InvoiceQueries;
import com.example.shop.invoicing.InvoiceStatus;
import com.example.shop.invoicing.InvoiceView;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class InvoiceQueryAdapter implements InvoiceQueries {

    private final InvoiceStore store;

    InvoiceQueryAdapter(InvoiceStore store) {
        this.store = store;
    }

    @Override
    public Optional<InvoiceView> findByOrderId(UUID orderId) {
        return store.find(orderId)
                .map(row -> new InvoiceView(
                        row.orderId(),
                        row.amount(),
                        InvoiceStatus.PREPARED));
    }
}
```

Spring can instantiate and inject the bean through the **public interface `InvoiceQueries`** even though the concrete adapter in the internal package is package-private. Tests in other modules never need to inject `InvoiceQueryAdapter`.

### 4.6. Internal Listener Creating State and Public Outcome

File `invoicing/internal/OrderInvoicingListener.java`:

```java
package com.example.shop.invoicing.internal;

import com.example.shop.invoicing.InvoiceCreated;
import com.example.shop.orders.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderInvoicingListener {

    private final InvoiceStore store;
    private final ApplicationEventPublisher publisher;

    OrderInvoicingListener(
            InvoiceStore store,
            ApplicationEventPublisher publisher) {
        this.store = store;
        this.publisher = publisher;
    }

    @EventListener
    void on(OrderPlaced event) {
        var row = new InvoiceRow(
                event.orderId(),
                event.amount(),
                "ORDER_PLACED_V1");

        if (store.insertIfAbsent(row)) {
            publisher.publishEvent(new InvoiceCreated(
                    event.orderId(), event.amount()));
        }
    }
}
```

The listener consumes the public `OrderPlaced` from `orders`, performs an internal write, and then emits the public `InvoiceCreated`. `internalStorageCode` **is not part of the contract**, so it must not be dragged into cross-module tests just to assert `"ORDER_PLACED_V1"`.

This is a **synchronous** `@EventListener` backed by an in-memory store. There is no JPA transaction or broker; `putIfAbsent` is a duplicate guard **within a single JVM**, not an exactly-once guarantee for a distributed system.

## 5. JUnit `@ApplicationModuleTest`: Testing the Right Public Behavior

Keep producer and consumer tests separate, because `@ApplicationModuleTest` bootstraps **the module containing the test**, rather than automatically loading every consumer when a producer publishes an event.

### 5.1. Test in `orders` Asserts Only `OrderPlaced`

File `src/test/java/com/example/shop/orders/OrderPublisherModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPublisherModuleTests {

    @Autowired
    OrderPlacementService orders;

    @Test
    void publishesPublicEventWithCorrectContract(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");

        orders.place(orderId, amount);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .hasSize(1)
                .allSatisfy(event ->
                        assertThat(event.amount())
                                .isEqualByComparingTo(amount));
    }
}
```

This test is meaningful even when `invoicing` is not bootstrapped at all. It verifies that the `orders` module emits the input event per contract and **remains agnostic** to how many consumers exist.

**Wrong intent:** inside an `orders` `STANDALONE` test, looking up `InvoiceStore` or waiting for `InvoiceCreated` and concluding production is broken when the consumer was not loaded. Publisher tests and consumer tests should follow **module ownership**.

### 5.2. Test in `invoicing` Observes the Public Query and Outcome Event

File `src/test/java/com/example/shop/invoicing/InvoicingModuleContractTests.java`:

```java
package com.example.shop.invoicing;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPlaced;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class InvoicingModuleContractTests {

    @Autowired
    ApplicationEventPublisher publisher;

    @Autowired
    InvoiceQueries queries;

    @Test
    void createsInvoiceVisibleViaPublicContract(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000.00");

        publisher.publishEvent(new OrderPlaced(orderId, amount));

        assertThat(queries.findByOrderId(orderId))
                .contains(new InvoiceView(
                        orderId, amount, InvoiceStatus.PREPARED));

        assertThat(events.ofType(InvoiceCreated.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .hasSize(1)
                .allSatisfy(event ->
                        assertThat(event.amount())
                                .isEqualByComparingTo(amount));
    }

    @Test
    void repeatedSourceEventDoesNotCreateSecondOutcome(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("50000.00");
        var source = new OrderPlaced(orderId, amount);

        publisher.publishEvent(source);
        publisher.publishEvent(source);

        assertThat(queries.findByOrderId(orderId))
                .contains(new InvoiceView(
                        orderId, amount, InvoiceStatus.PREPARED));

        assertThat(events.ofType(InvoiceCreated.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .hasSize(1);
    }
}
```

These assertions observe the exact two things `invoicing` publishes: **`InvoiceView` via `InvoiceQueries`** and **`InvoiceCreated` via events**. The test never imports `InvoiceStore`, `InvoiceRow`, or `OrderInvoicingListener`.

Note on data isolation: the example generates `UUID.randomUUID()` per test because `InvoiceStore` is a Spring singleton that can survive across context caching. With a real DB, design fixtures and cleanup around unique keys/transactions; do not expose a public `deleteForTest()` on the production API just to delete module test data.

### 5.3. Which Assertions Could Still Be Too Rigid?

This snippet:

```java
assertThat(events.ofType(InvoiceCreated.class)
        .matching(e -> orderId.equals(e.orderId())))
        .hasSize(1);
```

makes sense if **the contract explicitly specifies one result event per order**. If the system allows multiple invoice revisions by contract, adapt the assertion around `invoiceVersion` or actual state transitions. Do not assume “one event” universally across every architecture.

Conversely, using only `isNotEmpty()` when the contract demands **exactly one event** can hide duplicates. Base every check on the contract, not internal implementation or syntactic habit.

## 6. With Asynchronous Listeners: Do Not Switch to Reading Internal Repositories

In Section 4's example, the listener is synchronous, so `InvoiceQueries` can be asserted right after `publishEvent`. In real applications, consumers may use `@Async`, `@ApplicationModuleListener`, or `@TransactionalEventListener(AFTER_COMMIT)`; in those cases, state not appearing **immediately** does not mean the listener is broken.

### 6.1. `Scenario` Waiting for Public Outcome by Correlation ID

A consumer test in `com.example.shop.invoicing` can use `Scenario`:

```java
@Test
void waitsForPublicInvoiceOutcome(Scenario scenario) {
    UUID orderId = UUID.randomUUID();
    BigDecimal amount = new BigDecimal("125000.00");

    scenario.stimulate(() ->
                    publisher.publishEvent(
                            new OrderPlaced(orderId, amount)))
            .andWaitForEventOfType(InvoiceCreated.class)
            .matching(event ->
                    orderId.equals(event.orderId()))
            .toArriveAndVerify(event -> {
                assertThat(event.amount())
                        .isEqualByComparingTo(amount);
            });

    assertThat(queries.findByOrderId(orderId))
            .contains(new InvoiceView(
                    orderId, amount, InvoiceStatus.PREPARED));
}
```

This is an **additional method** for `InvoicingModuleContractTests`, requiring `import org.springframework.modulith.test.Scenario`. It waits for the **public result event** and queries the read model for state; it never pokes into the listener's buffer or internal repository.

### 6.2. Distinguishing Event Publication from Committed Side Effects

| Observation | What can be concluded | What cannot be concluded alone |
| --- | --- | --- |
| `PublishedEvents` sees `OrderPlaced` | Producer published the source event in the test | Real listener handled it |
| `Scenario` sees `InvoiceCreated` | Public outcome was emitted and observed by ID | Invoice DB committed if outcome emitted early |
| `InvoiceQueries` returns `InvoiceView` | Public read contract holds data in the observed context/transaction | External broker ACKed |
| `ApplicationModules.verify()` passes | Static module dependencies are valid within verifier scope | All runtime listeners/DB work properly |

If the contract states “the invoice is committed before `InvoiceCreated` is published,” the listener must structure its state-writing transaction properly. Tests must verify **the real commit boundary**; seeing an event arrive does not guarantee all external side effects are durable.

### 6.3. `AFTER_COMMIT` Requires the Source Transaction to Commit, Not Just Saved Fixtures

If the listener is changed to:

```java
@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    // Process after the source transaction commits.
}
```

then publishing outside a transaction with the default `fallbackExecution = false` will not trigger the callback. Conversely, `@Transactional` on the test method can keep the transaction open until method end and roll back, causing `Scenario` to time out waiting for the outcome.

A stimulus pattern **with a commit boundary** for integration tests:

```java
TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

scenario.stimulate(() ->
                tx.executeWithoutResult(status ->
                        publisher.publishEvent(
                                new OrderPlaced(orderId, amount))))
        .andWaitForEventOfType(InvoiceCreated.class)
        .matching(e -> orderId.equals(e.orderId()))
        .toArriveAndVerify(e ->
                assertThat(e.amount())
                        .isEqualByComparingTo(amount));
```

This snippet **is not part of the complete synchronous demo source in Section 4**. It applies only when the real test has a `PlatformTransactionManager`, a corresponding after-commit listener, and a `TransactionTemplate` **that owns a transaction which commits**. If a `REQUIRED` template merely joins an outer unfinished test transaction, the listener still will not run. Do not raise timeouts or import internal repositories to mask a missing commit.

### 6.4. When There Is Only State and No Result Event

If `invoicing` does not publish `InvoiceCreated` yet exposes `InvoiceQueries`, use `Scenario.andWaitForStateChange(…)` (or an equivalent bounded wait):

```java
scenario.stimulate(() ->
                publisher.publishEvent(
                        new OrderPlaced(orderId, amount)))
        .andWaitForStateChange(
                () -> queries.findByOrderId(orderId).orElse(null),
                state -> state != null
                        && state.status() == InvoiceStatus.PREPARED)
        .andVerify(state -> {
            assertThat(state.orderId()).isEqualTo(orderId);
            assertThat(state.amount())
                    .isEqualByComparingTo(amount);
        });
```

The supplier re-reads the public query on every poll; never capture a pre-stimulus snapshot. With JPA, account for transaction isolation, stale persistence contexts, and commit timing. This is an **alternative contract variant**, not something to combine with awaiting a result event that does not exist in the design.

## 7. Valid Exception: Unit-Testing Internal Code of the Owning Module **Itself**

Not every assertion touching `internal` is an anti-pattern. A small test verifying **an algorithm/invariant of the `invoicing` module** can live **inside `invoicing`'s own internal package** so the module does not have to widen its public API.

Example unit test for `InvoiceStore` at `src/test/java/com/example/shop/invoicing/internal/InvoiceStoreTests.java`:

```java
package com.example.shop.invoicing.internal;

import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class InvoiceStoreTests {

    @Test
    void insertIfAbsentPreventsDuplicateInSingleJvm() {
        var store = new InvoiceStore();
        UUID orderId = UUID.randomUUID();
        var row = new InvoiceRow(
                orderId,
                new BigDecimal("125000.00"),
                "ORDER_PLACED_V1");

        assertThat(store.insertIfAbsent(row)).isTrue();
        assertThat(store.insertIfAbsent(row)).isFalse();
        assertThat(store.find(orderId)).contains(row);
    }
}
```

This test:

- Resides in the same module and package as the implementation under test.
- Does not cause `orders` to depend on `invoicing.internal`.
- Does not require making `InvoiceStore` `public` or adding a fake `@NamedInterface`.
- Uses plain JUnit because no Spring context is needed to test atomic `putIfAbsent` within a single JVM.

Limitation: this is an **implementation unit test**, so replacing `InvoiceStore` with a JPA repository may require rewriting or deleting it; that is an acceptable cost for an **owning-module test**, unlike a cross-module contract test.

### 7.1. Distinguishing Test Ownership with a Decision Table

| Who writes the test? | What needs asserting? | Allowed to check internals directly? |
| --- | --- | --- |
| Unit test in `invoicing.internal` | Logic of `InvoiceStore` or internal calculators | **Yes**, when intentional and owned by the same module |
| Module contract test in `invoicing` | `OrderPlaced` → `InvoiceView`/`InvoiceCreated` | **Prefer public behavior** to stay resilient to refactoring |
| `orders` module checking if invoice was created | Public contract from `invoicing`, integration outcome | **Must not** import `invoicing.internal` |
| Integration test verifying `invoicing`'s JPA mappings | FKs, migrations, SQL/rollback | **Yes**, when owned by `invoicing`/infrastructure responsibility |
| Black-box E2E test | Public HTTP/API/events | **Must not** use reflection/implementation fields |

### 7.2. When Internals Must Be Tested, Separate Tests by Purpose

Instead of one giant test that opens a database and inspects private fields, maintain:

1. Same-package unit tests for internal algorithms/functions without Spring.
2. Owning-module `@ApplicationModuleTest` suites for business contracts.
3. Owning-module database/integration tests for repositories/migrations.
4. Cross-module integration tests using only public APIs and boundary events.

These tests serve different purposes. **Internal tests are not forbidden**; the rule is to prevent internal details from becoming **mandatory dependencies of other modules**.

## 8. What Does `ApplicationModules.verify()` Catch, and What Does It Miss?

Architecture test required in CI:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Spring Modulith analyzes module structure and dependencies among application types. In the example, `invoicing.internal.OrderInvoicingListener` depends on `orders.OrderPlaced` in **`orders`'s root API**, an intentional dependency direction:

```text
Static dependency: invoicing -> orders
Runtime event:     orders -> invoicing
```

If a **production class** in `orders` imports `invoicing.internal.InvoiceStore`, the verifier can detect crossing into another module's internal package (per configuration and module model). The goal is fixing the dependency and contract, **not** disabling the verifier so runtime tests pass.

### 8.1. Be Careful with the Claim “`verify()` Will Catch Every Import in Tests”

`ApplicationModules.of(ShopApplication.class).verify()` typically analyzes **application classes/the production module model**; test sources in `src/test/java` are not necessarily included in the dependency graph inspected by that call. Therefore:

> A test in `src/test` importing `invoicing.internal.InvoiceJpaRepository` **must not be assumed to be caught automatically by `verify()`**, even though it is test coupling that must be removed.

Combine **code reviews**, package conventions, and—if needed—a **static test architecture rule** that explicitly imports and classifies test classes. Never claim the verifier checked test-only dependencies without verifying the analyzed scope.

### 8.2. Optionally Adding an ArchUnit Rule for Cross-Module Tests

In a project already using `com.tngtech.archunit:archunit-junit5` or compatible ArchUnit, a general JUnit example:

```java
package com.example.shop;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

class CrossModuleTestDependencyRules {

    @Test
    void ordersMustNotDependOnInvoicingInternals() {
        var classes = new ClassFileImporter()
                .importPackages("com.example.shop");

        noClasses()
                .that().resideInAPackage("..orders..")
                .should().dependOnClassesThat()
                .resideInAPackage("..invoicing.internal..")
                .check(classes);
    }
}
```

**Scope to verify when applying:** `ClassFileImporter` must import the compiled test classes to check, not only production classes. Wildcard/package patterns must match your actual package and module names. This is an **optional project-specific rule**, not a replacement for `ApplicationModules.verify()` and not a mandatory standard for all codebases. Nor does it automatically catch dependencies via reflection or raw SQL strings.

If a project uses the Java Module System (JPMS), `exports` can also block certain accesses at compile time. However, many Spring Boot apps do not use JPMS; do not rely on Java `public`/`exports` to enforce all Modulith boundaries.

### 8.3. Never Make a Repository Public Just to Make Architecture Tests Pass

A bad fix:

```text
invoicing.internal.InvoiceJpaRepository
  -> promoted to invoicing.InvoiceJpaRepository
  -> just so orders tests can keep reading it directly
```

That turns an internal persistence API into a permanent public API without any business requirement. Better choices:

- Change the assertion to `InvoiceCreated` or public `InvoiceQueries` **if that is the real contract**.
- If JPA entity mappings must be asserted, place the test in the **`invoicing` module**.
- If only verifying the publisher, isolate the test in **`orders`** and stop at `OrderPlaced`.

## 9. Database Integration Testing Without Locking Down Another Module's Implementation

A practical question: “Once an order is recorded, I want to verify the invoice **committed in the DB**, not just the event.” Integration tests may be needed, yet where internal repositories are checked must still respect **ownership**.

### 9.1. Separating Three Layers of Evidence

| Evidence | Check | Limitation |
| --- | --- | --- |
| **Publisher contract** | `PublishedEvents.ofType(OrderPlaced.class)` by `orderId` | Does not prove the consumer ran |
| **Consumer output contract** | `Scenario` awaits `InvoiceCreated` or `InvoiceQueries.findByOrderId` | Does not prove DB commit if reading an in-memory cache/store |
| **Durable persistence** | `invoicing` integration test reads in a fresh transaction after commit, checking unique/FK/mappings | Requires real DB/schema; owned by the supplier module |

Never use `entityManager.flush()` and conclude the transaction committed. `flush` only synchronizes pending state to the DB inside the current transaction; readers in other transactions might not see it.

### 9.2. Test Template in the **`invoicing` Module** for a Real DB Adapter

The snippet below assumes the project has an *internal* `InvoiceEntity` and `InvoiceJpaRepository` owned by `invoicing`. Place the test directly in `com.example.shop.invoicing.internal` to verify mappings without introducing a dependency from `orders`:

```java
package com.example.shop.invoicing.internal;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

@DataJpaTest
class InvoicePersistenceTests {

    @Autowired
    TestEntityManager entityManager;

    @Autowired
    InvoiceJpaRepository invoices;

    @Test
    void persistsInvoiceForOrder() {
        UUID orderId = UUID.randomUUID();
        InvoiceEntity entity =
                InvoiceEntity.forOrder(orderId);

        entityManager.persistAndFlush(entity);
        entityManager.clear();

        assertThat(invoices.findByOrderId(orderId)).isPresent();
    }
}
```

This is an **application-infrastructure integration template**, **not complete source** from the Section 4 in-memory demo: `InvoiceEntity`, `InvoiceJpaRepository`, mappings, migrations, and drivers must be supplied by the project. Import paths for `@DataJpaTest`/`TestEntityManager` must match your Spring Boot version. This test checks persisted readback within a test-managed transaction, **not durable commits visible across transactions**, because `@DataJpaTest` normally rolls back after each method.

### 9.3. When End-to-End Tests Must Verify the DB After Commit

In an integration test bootstrapping `orders` + `invoicing`:

1. Create valid source data and identify the transaction manager.
2. Trigger the use case in a transaction **that actually commits**.
3. Wait for the consumer to complete or for public result state by correlation ID.
4. Read data through an **appropriate post-commit transaction/read context**.
5. Assert result counts and business keys without depending on non-contract infrastructure fields.

`@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` on **`orders`** does not pull the **`invoicing`** consumer into context by default, because the static dependency in the example is `invoicing → orders`. Never “fix” that by forcing `orders` to import `invoicing.internal` to reverse the dependency. When full E2E is required, use an intentional integration scope containing both producer and consumer.

### 9.4. Distinguishing Boundary-Violating Assertions from Missing Beans

If an `orders` test in `STANDALONE` autowires `InvoiceJpaRepository` from `invoicing` and fails with `NoSuchBeanDefinitionException`, that is a **bootstrap symptom**. Adding `@Import` for the repository to make the test run only fixes bean availability—**it does not make cross-module assertions on internals a healthy contract**.

Even when a full integration test has the bean and turns green, if the test couples deeply to internal schemas/modules, you still need to **redesign the assertion criteria**. Passing at runtime does not validate architecture.

## 10. Review Checklist, Practice Exercises, and CI Quality Gate

### 10.1. Checklist Before Merging a Module Test

- [ ] Test resides in the **module owning the behavior** under verification; package statement reviewed.
- [ ] Producer tests assert only public source events/responses, never importing the consumer's repository.
- [ ] Consumer tests use public events as stimuli and observe public queries/result events per contract.
- [ ] No `*.internal.*` imports **from another module** just to call repositories/services or read entities.
- [ ] When same-module tests inspect internal implementations, they have a **clear unit/integration goal** and do not turn internals into public APIs.
- [ ] `PublishedEvents` filters by exact event type, correlation ID, and expected count.
- [ ] With `Scenario`, predicates and awaited events/states correspond to **outcomes that actually exist**.
- [ ] With `AFTER_COMMIT`, the source transaction commits before waiting; publishing is not confused with listener completion.
- [ ] DB tests do not treat `flush()` as proof of commit; seeded/readback data is isolated.
- [ ] Cross-module test source dependencies are reviewed or covered by appropriate static rules; never assume `verify()` checks every class in `src/test`.
- [ ] `ApplicationModules.verify()` still runs to check production dependencies.
- [ ] No named interfaces/public repositories are added solely to make a test assertion easier to write.

### 10.2. “Smell → Minimal Fix” Table

| Test smell | Consequence | Minimal targeted fix |
| --- | --- | --- |
| `orders` imports `invoicing.internal.InvoiceJpaRepository` | Locks down internal persistence | Separate `invoicing` test, assert `InvoiceCreated` or public query |
| Test injects internal listener and runs `verify(on).handle(…)` | Locks down implementation call graph | Stimulate public event; assert outcome |
| Test reads `InvoiceRow.internalStorageCode` | DB refactors break tests needlessly | Assert public `InvoiceStatus`/DTO |
| Opens app-wide `@ComponentScan` to locate internal beans | Defeats module isolation | Place test in right module/write proper integration test |
| Test in `orders` awaits `invoicing` outcome in `STANDALONE` | Consumer is not bootstrapped | Separate publisher and consumer contract tests |
| `PublishedEvents` sees source, test assumes DB committed | Confuses publication with durability | Post-commit consumer/DB integration gate |
| `verify()` is green, so test imports are assumed valid | Test sources may be outside verifier scope | Review + optional ArchUnit rule for compiled test classes |
| Makes all of `internal` public so tests compile | Bloats API, increases coupling | Public contracts for real needs; internal unit tests in owning module |

### 10.3. CI Quality Gate

| Layer | Where should tests live? | Failure condition |
| --- | --- | --- |
| **Architecture** | `com.example.shop.ArchitectureVerificationTests` | Dependency violations/cycles/module boundaries |
| **Publisher module** | `orders` | Wrong `OrderPlaced` type/count/payload |
| **Consumer module** | `invoicing` | `InvoiceCreated`/`InvoiceView` not observed |
| **Internal unit** | `invoicing.internal` | Broken `InvoiceStore` idempotency/calculation |
| **DB adapter integration** | `invoicing` module | Bad mapping/constraints/transactions |
| **Cross-module static rule** | Intentionally configured test architecture rule | Tests importing another module's implementation |
| **E2E/integration** | Configuration containing both producer/consumer | Real flow fails public contract |

Separating gates ensures an `InvoiceStore` bug is investigated right inside `invoicing`, while a wrong payload emitted by `orders` is caught immediately in the publisher test. Avoid overly broad tests depending on multiple internals that turn red on every refactor.

### 10.4. Short Practice Exercises

1. **Spot the violation:** inspect an `orders` test importing `invoicing.internal.InvoiceJpaRepository`. Identify which public APIs should be asserted instead.
2. **Right scope:** create `OrderPublisherModuleTests` checking only `OrderPlaced` by `orderId`, without depending on `InvoiceStore`.
3. **Consumer contract:** write `InvoicingModuleContractTests` publishing `OrderPlaced`, asserting `InvoiceView` and exactly one `InvoiceCreated`.
4. **Prove internals remain testable:** place `InvoiceStoreTests` in `invoicing.internal` and verify `insertIfAbsent` without widening APIs.
5. **Refactor implementation:** rename `internalStorageCode` or replace `InvoiceStore` with a JPA adapter. Predict which tests **should** need updates and which **should not**.
6. **Bootstrap mode:** switch the `orders` test to `DIRECT_DEPENDENCIES` and explain why it does not load the `invoicing` consumer by default.
7. **Async:** change the listener to execute asynchronously and use `Scenario` to await the public outcome by `orderId`. Do not use `Thread.sleep`.
8. **`AFTER_COMMIT`:** add an after-commit listener and test a genuinely committing stimulus; explain why `PublishedEvents` seeing the source event is not enough.
9. **Static rules:** run `ApplicationModules.verify()` and try a cross-module test importing an internal type; check whether the verifier sees test code and add a custom rule if needed.
10. **DB adapter:** write a JPA test inside `invoicing`, verify flush/readback, and separate an integration test proving durable commits.

**Completion criteria:** learners can explain **who owns the implementation**, **which module verifies which contract**, write assertions without trespassing into another module's internals, and keep internal unit tests scoped appropriately when truly needed.

### Conclusion

The mistake of **asserting directly against internal packages** happens when tests substitute **how another module is implemented** for **what that module promises externally**. Spring Modulith distinguishes API packages from implementations, yet good testing also requires respecting ownership: `orders` verifies `OrderPlaced`, `invoicing` verifies `InvoiceCreated` or `InvoiceQueries`, and internal repositories/entities are tested inside the owning module when needed. Combine `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, persistence tests, and `ApplicationModules.verify()` in CI; when checking test-only imports, explicitly verify the static rule's scope. The goal is not banning every implementation check, but **keeping cross-module contracts resilient to refactoring without turning internals into accidental APIs**.

## References

- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Modulith Javadoc — Scenario](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/Scenario.html)
- [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
