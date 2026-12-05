# Fixture Failing to Produce Valid State Errors

## Lesson Objectives

In the **Test failure** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**, an `@ApplicationModuleTest` can start up cleanly yet still fail even when the code under test has no bug. The cause often lies in the **Arrange** step: the fixture created an object or database row, yet **failed to establish the business state required by the use case**.

For example, the test expects `OrderPaid` to be emitted on payment, yet the order prepared by the fixture is still in `DRAFT` status, lacks valid order lines, or has not been confirmed. `PaymentService` rejects the operation per business rules, so zero events appear. Looking solely at the `PublishedEvents` assertion makes it very easy to misdiagnose this as "the publisher failed to publish the event".

After this lesson, you will be able to:

- Identify **use-case preconditions** and verify them right at the fixture boundary.
- Distinguish a **fixture creating an object**, a **fixture creating valid business state**, and a **fixture saved/committed so code under test can read it**.
- Reproduce fixture failures at three stages: *creating data*, *invoking the use case*, and *observing outcomes*.
- Build intent-revealing fixture factories like `confirmedOrder(…)`, instead of builders with contract-breaking defaults.
- Write Java/JUnit 5 tests using `@ApplicationModuleTest`, `PublishedEvents`, and AssertJ to prove fixture validity before checking `OrderPaid`.
- Diagnose errors from JPA constraints, parent–child relationships, test transactions, `flush()`, `clear()`, visibility, and shared data.
- Choose the right way to seed data when dependencies belong to another module without importing internal implementations across boundaries.
- Design CI quality gates that catch bad fixtures early, produce informative messages, and do not depend on system wall clocks.

**Scope:** Focuses on fixture correctness and reproducibility without repeating introductory Spring Boot concepts. Sections on events, databases, and architecture verification serve solely to **determine which fixtures satisfy the test contract**.

## 1. Failure Pattern: Test Expects PAID Yet Fixture Only Created DRAFT

Sample business rules of the `orders` module:

```text
      Create order
         │
         ▼
       DRAFT
         │ addLine(sku, quantity, unitPrice)
         │ confirm(): must have at least one valid line
         ▼
     CONFIRMED
         │ pay(paymentId)
         │ → publish OrderPaid
         ▼
        PAID
```

**Contract of `pay(…)`**: the order must be `CONFIRMED`, have at least one valid line item, and have no prior payment recorded. When it succeeds, it changes status to `PAID` and emits exactly one `OrderPaid` for `orderId`.

A typical broken fixture:

```java
// Arrange is missing an essential step.
Order order = Order.draft(orderId, customerId);
order.addLine(new OrderLine(
        "SKU-BOOK", 2, new BigDecimal("75.00")));
orders.save(order);

// Act: the use case rightly rejects it because order is still DRAFT.
paymentService.pay(orderId, paymentId);
```

If the test then writes:

```java
assertThat(events.ofType(OrderPaid.class)
        .matching(e -> orderId.equals(e.orderId())))
        .hasSize(1);
```

the assertion can fail with **actual = 0**. Yet the sample data was already wrong before reaching the publisher: the fixture never called `order.confirm()`.

### 1.1. “Valid” Has Multiple Levels

| Level | Example | Enough to test payment? |
| --- | --- | --- |
| **Valid by Java type** | `Order` instantiated, has `UUID` | Not yet |
| **Valid by field validation** | SKU non-blank, positive quantity | Not yet |
| **Valid by aggregate invariants** | Has line items, positive total | Not yet, if status is still DRAFT |
| **Valid by state machine** | `status == CONFIRMED` | Possibly, if other preconditions hold |
| **Valid by persistence** | `Order` saved and queried back | Needed if service reads repository |
| **Valid by transaction visibility** | Service's reader sees committed row | Needed for independent transactions/threads |
| **Valid by module scope** | Bean/repository/fixture dependencies bootstrapped properly | Needed when running inside module context |

A non-null object or an existing row is not enough to be called a **valid fixture**. Always start from the preconditions of the use case under test.

## 2. Three Places a Test Can Fail Because of a Fixture

### A. Failure Right Inside Arrange

```java
var line = new OrderLine(
        "SKU-BOOK", 0, new BigDecimal("75.00"));
```

If `OrderLine` enforces `quantity > 0`, the constructor throws `IllegalArgumentException` **before the use case ever runs**. This is a fixture failure, not a payment service regression.

In JPA tests, this kind of failure can surface during `persistAndFlush` because `@NotNull`, foreign keys, or unique constraints are unmet.

### B. Arrange Succeeds Yet Act Rejects

```java
Order draft = Order.draft(orderId, customerId);
draft.addLine(validLine);
repository.save(draft);

paymentService.pay(orderId, paymentId); // Fails: expected CONFIRMED.
```

Errors like `IllegalStateException("Only CONFIRMED orders can be paid")` surface **inside the use case**, yet the immediate cause is test data failing the precondition.

### C. Act Runs Yet Assertions Observe No Outcome

Some service designs return `false` or a `REJECTED` business result instead of throwing exceptions. Then the test reaches `PublishedEvents` or `Scenario` and finds zero expected events/state. Always inspect **Act's return value and source state**, not just event counts.

```mermaid
flowchart TD
    A["Test fails"] --> B{"Arrange created data cleanly?"}
    B -->|"No"| C["Validation, FK, unique, builder defaults"]
    B -->|"Yes"| D{"Fixture satisfies use-case preconditions?"}
    D -->|"No"| E["Fix domain lifecycle and fixture factory"]
    D -->|"Yes"| F{"Service reads right state?"}
    F -->|"No"| G["Check repo, transaction, cache, module scope"]
    F -->|"Yes"| H{"Act actually accepts operation?"}
    H -->|"No"| I["Inspect business rules and inputs"]
    H -->|"Yes"| J["Check publish, matching, async/commit"]
```

**Diagnostic rule:** prioritize verifying **preconditions before Act**; never change event expectations to compensate for wrong Arrange data.

## 3. Java Example: Domain Model with Explicit Invariants

The example uses Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, and AssertJ. To test fixtures in isolation, the sample repository is **in-memory**, with no JPA/transactions; real persistence pitfalls are covered in later sections.

```text
src/main/java/com/example/shop/
├── ShopApplication.java                 # @SpringBootApplication
└── orders/
    ├── OrderStatus.java
    ├── OrderLine.java
    ├── Order.java
    ├── OrderRepository.java
    ├── InMemoryOrderRepository.java
    ├── OrderPaid.java
    └── OrderPaymentService.java

src/test/java/com/example/shop/orders/
├── OrderFixtures.java
├── OrderFixtureContractTests.java
└── OrderPaymentModuleTests.java
```

The example classes sit in the `orders` package to focus on fixtures and state machines. In real projects, aggregate/repository implementations can move into the module's internal package while keeping required public events/APIs at the proper boundary.

### 3.1. Status and Line Item

File `OrderStatus.java`:

```java
package com.example.shop.orders;

public enum OrderStatus {
    DRAFT, CONFIRMED, PAID
}
```

File `OrderLine.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(
        String sku,
        int quantity,
        BigDecimal unitPrice) {

    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.signum() <= 0) {
            throw new IllegalArgumentException(
                    "unitPrice must be positive");
        }
    }

    public BigDecimal subtotal() {
        return unitPrice.multiply(
                BigDecimal.valueOf(quantity));
    }
}
```

The constructor enforces **line-item invariants**: a fixture with quantity 0 is rejected immediately during Arrange. For monetary amounts, use `BigDecimal(String)` instead of `new BigDecimal(double)` to avoid `double` representation inaccuracies.

### 3.2. Aggregate Enforcing State Transitions

File `Order.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public class Order {

    private final UUID id;
    private final UUID customerId;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;
    private UUID paymentId;

    private Order(UUID id, UUID customerId) {
        this.id = Objects.requireNonNull(id, "id");
        this.customerId =
                Objects.requireNonNull(customerId, "customerId");
    }

    public static Order draft(UUID id, UUID customerId) {
        return new Order(id, customerId);
    }

    public void addLine(OrderLine line) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Lines can only be added in DRAFT");
        }
        lines.add(Objects.requireNonNull(line, "line"));
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only DRAFT orders can be confirmed");
        }
        if (lines.isEmpty()) {
            throw new IllegalStateException(
                    "Cannot confirm an empty order");
        }
        status = OrderStatus.CONFIRMED;
    }

    public void markPaid(UUID newPaymentId) {
        Objects.requireNonNull(newPaymentId, "paymentId");
        if (status != OrderStatus.CONFIRMED) {
            throw new IllegalStateException(
                    "Only CONFIRMED orders can be paid");
        }
        paymentId = newPaymentId;
        status = OrderStatus.PAID;
    }

    public BigDecimal total() {
        return lines.stream()
                .map(OrderLine::subtotal)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public UUID id() {
        return id;
    }

    public UUID customerId() {
        return customerId;
    }

    public OrderStatus status() {
        return status;
    }

    public UUID paymentId() {
        return paymentId;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }
}
```

**Key point for fixtures:** There is no public `setStatus(CONFIRMED)` setter. To get a valid order in `CONFIRMED` status, fixtures must go through **`addLine(…)` and `confirm()`**. This forces tests to respect invariants rather than forcing an enum directly while skipping other conditions.

### 3.3. In-Memory Repository

File `OrderRepository.java`:

```java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderRepository {

    Optional<Order> findById(UUID id);

    void save(Order order);

    void deleteById(UUID id);
}
```

File `InMemoryOrderRepository.java`:

```java
package com.example.shop.orders;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.stereotype.Repository;

@Repository
class InMemoryOrderRepository implements OrderRepository {

    private final ConcurrentMap<UUID, Order> data =
            new ConcurrentHashMap<>();

    @Override
    public Optional<Order> findById(UUID id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public void deleteById(UUID id) {
        data.remove(id);
    }
}
```

The demo repository holds **references to mutable objects**, so it does not simulate JPA dirty checking, transaction isolation, or rollbacks. That keeps tests directly reflecting fixture invariants; real persistence tests must separately prove records flushed/committed and can be read back.

### 3.4. Payment Use Case and Domain Event

File `OrderPaid.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPaid(
        UUID orderId,
        UUID paymentId,
        BigDecimal amount) {
}
```

File `OrderPaymentService.java`:

```java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    public void pay(UUID orderId, UUID paymentId) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(paymentId, "paymentId");

        Order order = orders.findById(orderId)
                .orElseThrow(() ->
                        new IllegalArgumentException(
                                "Order not found: " + orderId));

        order.markPaid(paymentId);
        orders.save(order);

        publisher.publishEvent(new OrderPaid(
                order.id(), paymentId, order.total()));
    }
}
```

This is a demo service for a **synchronous module behavior test**. In database-backed applications, state updates and event publications need transactions/outboxes or appropriate event mechanisms; this method **does not guarantee atomicity between database and event**. Here we are verifying that **the fixture establishes valid preconditions** for the use case to run.

## 4. Fixture Factory: Names Expressing Guaranteed State

Instead of writing an `OrderBuilder` defaulting to `status = DRAFT` and forcing every test to remember calling `confirm()`, create a test factory whose **method names state the resulting business state**.

File `src/test/java/com/example/shop/orders/OrderFixtures.java`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

final class OrderFixtures {

    private OrderFixtures() {
    }

    static Order draftWithOneLine(
            UUID orderId, UUID customerId) {

        Order order = Order.draft(orderId, customerId);
        order.addLine(new OrderLine(
                "SKU-BOOK", 2, new BigDecimal("75.00")));
        return order;
    }

    static Order confirmedOrder(
            UUID orderId, UUID customerId) {

        Order order = draftWithOneLine(orderId, customerId);
        order.confirm();
        return order;
    }
}
```

The two methods are **intentionally named differently**:

- `draftWithOneLine(…)` creates a **DRAFT order with a line item**, suitable for testing order confirmation.
- `confirmedOrder(…)` creates a **CONFIRMED order with a valid line item**, suitable for testing payment.

Do not add arbitrary flags like `boolean valid` or `int stateCode` forcing readers to guess. Fixtures should express **business language**, not just technical state.

### 4.1. Verifying the Fixture Itself Before Using It

File `src/test/java/com/example/shop/orders/OrderFixtureContractTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderFixtureContractTests {

    @Test
    void confirmedFixtureHasPaymentPreconditions() {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        Order order = OrderFixtures.confirmedOrder(
                orderId, customerId);

        assertThat(order.id()).isEqualTo(orderId);
        assertThat(order.customerId()).isEqualTo(customerId);
        assertThat(order.status()).isEqualTo(OrderStatus.CONFIRMED);
        assertThat(order.lines()).hasSize(1);
        assertThat(order.total())
                .isEqualByComparingTo(new BigDecimal("150.00"));
        assertThat(order.paymentId()).isNull();
    }

    @Test
    void draftFixtureDoesNotPretendToBeConfirmed() {
        Order order = OrderFixtures.draftWithOneLine(
                UUID.randomUUID(), UUID.randomUUID());

        assertThat(order.status()).isEqualTo(OrderStatus.DRAFT);
        assertThat(order.total()).isPositive();
    }

    @Test
    void invalidLineFailsDuringArrange() {
        assertThatThrownBy(() ->
                new OrderLine(
                        "SKU-BOOK", 0, new BigDecimal("75.00")))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("quantity must be positive");
    }

    @Test
    void emptyOrderCannotBeConfirmed() {
        Order order = Order.draft(
                UUID.randomUUID(), UUID.randomUUID());

        assertThatThrownBy(order::confirm)
                .isInstanceOf(IllegalStateException.class)
                .hasMessage("Cannot confirm an empty order");
    }
}
```

These tests need no Spring context: they verify the **fixture contract** and aggregate invariants using plain JUnit. If someone edits `OrderFixtures.confirmedOrder(…)` and accidentally deletes `confirm()`, the failure surfaces immediately in the fixture test instead of indirectly failing a `PublishedEvents` assertion.

## 5. Module Test: Verify Fixture Before Act, Then Assert Event

File `src/test/java/com/example/shop/orders/OrderPaymentModuleTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderPaymentModuleTests {

    @Autowired
    OrderRepository orders;

    @Autowired
    OrderPaymentService paymentService;

    @Test
    void validConfirmedFixtureCanBePaidAndPublishesOneEvent(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        UUID paymentId = UUID.randomUUID();

        Order fixture =
                OrderFixtures.confirmedOrder(orderId, customerId);

        try {
            orders.save(fixture);

            // Arrange assertion: catch fixture errors before Act.
            Order stored = orders.findById(orderId).orElseThrow();
            assertThat(stored.status())
                    .as("payment prerequisite")
                    .isEqualTo(OrderStatus.CONFIRMED);
            assertThat(stored.lines()).isNotEmpty();
            assertThat(stored.total())
                    .isEqualByComparingTo(new BigDecimal("150.00"));

            // Act
            paymentService.pay(orderId, paymentId);

            // Assert actual state from the use case.
            Order after = orders.findById(orderId).orElseThrow();
            assertThat(after.status()).isEqualTo(OrderStatus.PAID);
            assertThat(after.paymentId()).isEqualTo(paymentId);

            // Assert count, correlation key, and event payload.
            var paid = events.ofType(OrderPaid.class)
                    .matching(event ->
                            orderId.equals(event.orderId()));

            assertThat(paid)
                    .hasSize(1)
                    .allSatisfy(event -> {
                        assertThat(event.paymentId())
                                .isEqualTo(paymentId);
                        assertThat(event.amount())
                                .isEqualByComparingTo(
                                        new BigDecimal("150.00"));
                    });
        } finally {
            orders.deleteById(orderId);
        }
    }

    @Test
    void draftFixtureIsRejectedBeforePublishing(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        UUID paymentId = UUID.randomUUID();

        try {
            orders.save(OrderFixtures.draftWithOneLine(
                    orderId, customerId));

            assertThat(orders.findById(orderId)
                    .orElseThrow().status())
                    .isEqualTo(OrderStatus.DRAFT);

            assertThatThrownBy(() ->
                    paymentService.pay(orderId, paymentId))
                    .isInstanceOf(IllegalStateException.class)
                    .hasMessage(
                            "Only CONFIRMED orders can be paid");

            assertThat(events.ofType(OrderPaid.class)
                    .matching(event ->
                            orderId.equals(event.orderId())))
                    .isEmpty();
        } finally {
            orders.deleteById(orderId);
        }
    }

    @Test
    void missingOrderDoesNotPublishPaymentEvent(
            PublishedEvents events) {

        UUID orderId = UUID.randomUUID();
        UUID paymentId = UUID.randomUUID();

        assertThatThrownBy(() ->
                paymentService.pay(orderId, paymentId))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("Order not found: " + orderId);

        assertThat(events.ofType(OrderPaid.class)
                .matching(event ->
                        orderId.equals(event.orderId())))
                .isEmpty();
    }
}
```

### 5.1. Interpreting the Three Tests

| Test | Fixture | What it proves | When failing, first suspect |
| --- | --- | --- | --- |
| `validConfirmedFixtureCanBePaidAndPublishesOneEvent` | `confirmedOrder` | CONFIRMED → PAID and one `OrderPaid` | Arrange invariants, persist/readback, then service/publisher |
| `draftFixtureIsRejectedBeforePublishing` | `draftWithOneLine` | DRAFT rejected, zero `OrderPaid` | Only if service accepts wrongly is it a business bug |
| `missingOrderDoesNotPublishPaymentEvent` | No order seeded | Nonexistent order cannot be paid | Repository lookup or error handling |

**Never** keep a happy-path test using `draftWithOneLine` while expecting payment to succeed. Using a broken fixture and "fixing" the test by deleting the status assertion merely hides the cause.

### 5.2. Why Must Negative Tests Intentionally Create Invalid State?

`DRAFT` status is **not invalid across the entire system**; it is simply **invalid for the payment use case**. Therefore:

- Happy paths use the `confirmedOrder` fixture.
- Negative paths intentionally use the `draftWithOneLine` fixture to verify rejection.

"Invalid fixture" must always be understood **relative to the action under test**. A `DRAFT` order is valid for a cart-editing screen yet invalid for emitting `OrderPaid`.

### 5.3. Are Assertions in Arrange Re-Testing the Implementation?

Do not copy all business validation into test fixtures. Brief assertions about **the use case's input state** produce far clearer error messages:

```java
assertThat(stored.status())
        .as("payment prerequisite")
        .isEqualTo(OrderStatus.CONFIRMED);
```

That does not force the test to inspect every line of `Order.confirm()`. Unit tests for invariants and module tests for behavior still hold distinct responsibilities.

## 6. Pre-Use-Case Invariant Checklist

For `pay(…)` in our example, checklist:

| Precondition | Immediate post-fixture check | Common mistakes |
| --- | --- | --- |
| Order record exists | `orders.findById(id).isPresent()` | Forgot to save seed, wrong ID |
| Correct customer | `stored.customerId().equals(customerId)` | Builder assigns different customer |
| At least one line | `!stored.lines().isEmpty()` | Forgot to add line or cascade skipped |
| Positive line quantities | Enforced by `OrderLine` constructor | Builder defaults quantity = 0 |
| Order confirmed | `status == CONFIRMED` | Forgot to call `confirm()` |
| Total matches | `total == 150.00` via `BigDecimal.compareTo` | Using `double`, wrong quantity/unitPrice |
| No prior payment | `paymentId == null` | Fixture reuses PAID state |
| Service reads right ID | Lookup with seeded `orderId` | Queries wrong UUID or another test's data |
| Data visible in transaction | Readback post-commit when needed | Seeded inside uncommitted transaction |

**How to reduce errors:** Put the required state right into the **fixture name**, and turn key invariants into self-running unit tests. Avoid a "kitchen-sink builder" that silently defaults to arbitrary states.

## 7. Broken Builder Defaults: Harder to Spot Than Throwing Constructors

A test data builder may look convenient:

```java
class OrderTestBuilder {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    String sku = "SKU-BOOK";
    int quantity = 0; // Wrong: invalid default.
    BigDecimal unitPrice = new BigDecimal("75.00");
}
```

If `build()` calls `new OrderLine(sku, quantity, unitPrice)`, the test fails in Arrange. If the builder bypasses validation and persists entities directly, errors may surface only at `flush()` or when the service computes totals. Each failure mode requires reading logs at a different stage.

### 7.1. Use Valid Defaults; Make Invalid Variants Explicit

```java
final class OrderLineFixtures {

    static OrderLine validBookLine() {
        return new OrderLine(
                "SKU-BOOK", 2, new BigDecimal("75.00"));
    }

    static OrderLine oneBook() {
        return new OrderLine(
                "SKU-BOOK", 1, new BigDecimal("75.00"));
    }
}
```

If a test needs an invalid quantity, construct it directly inside a **negative test** with `assertThatThrownBy`. Never create a shared fixture defaulting `quantity = 0`, because every happy-path test would depend on an invalid value mysteriously.

### 7.2. Avoid “Valid Flags” Uncoupled from Transitions

For example:

```java
Order order = builder.valid(true).build();
```

It is unclear what `valid(true)` means: enough lines, `CONFIRMED` status, payment created, or DB foreign keys present? Replace it with business naming:

```java
Order order = OrderFixtures.confirmedOrder(orderId, customerId);
```

When a complex future state is needed, add a `paidOrder(…)` factory stepping through **valid transitions** (or seed a snapshot with an explicit contract for read-model tests), instead of letting every test mutate invariant fields arbitrarily.

### 7.3. Never Share One Mutable Fixture Across Tests

```java
static final Order SHARED_ORDER = ...; // Discouraged.
```

If test A calls `markPaid()`, test B reusing the same object observes `PAID` instead of `CONFIRMED`. Tests fail depending on ordering or parallel execution.

Create a **fresh fixture per test** with a unique ID and clean up saved repository state. Spring Test's context cache can retain singleton repositories, making data isolation even more critical.

## 8. JPA: Fixture Valid in Java Yet Invalid in the Database

The Java section above uses an in-memory repository. In projects using JPA, fixtures must also satisfy:

- `@NotNull` and `NOT NULL` columns.
- Foreign keys to `customer`/`product`.
- Unique constraints such as `order_number` or `payment_id`.
- Relationship ownership, cascades, and entity lifecycles.
- Enum/status mappings and any database check constraints.
- Data required by join queries or domain rules.
- Transaction commit/rollback and readability from the use case's context.

### 8.1. Why Is save() Not Enough?

Hypothetical JPA example:

```java
OrderEntity order = new OrderEntity();
order.setCustomer(customer); // customer must be managed/persisted.
order.setStatus(OrderStatus.CONFIRMED);
orderRepository.save(order);
```

This snippet illustrates entities/repositories from a **real project**, not the in-memory `Order` classes in section 3. Calling `save(…)` does not prove all constraints were checked by the database at that instant. SQL may execute on `flush()` or commit, surfacing failures later.

When debugging JPA fixtures:

1. Persist required parent rows first.
2. Link child rows on the proper **owning side** and cascade setup.
3. `flush()` to force constraint failures during Arrange.
4. `clear()` if needed to evict stale objects from the first-level cache.
5. Re-query via the repository to inspect the exact state the use case will read.

### 8.2. @DataJpaTest Pattern Verifying Fixture Persistence

This is a **pattern for projects with their own entities/repositories**; `CustomerEntity`, `OrderEntity`, and `OrderJpaRepository` are assumed to exist with matching constructors/fields:

```java
@DataJpaTest
class OrderJpaFixtureTests {

    @Autowired
    TestEntityManager entityManager;

    @Autowired
    OrderJpaRepository orders;

    @Test
    void confirmedOrderFixtureCanBePersistedAndReadBack() {
        var customer = new CustomerEntity("customer-001");
        entityManager.persistAndFlush(customer);

        var order = OrderEntity.confirmedFor(customer);
        order.addLine("SKU-BOOK", 2, new BigDecimal("75.00"));
        entityManager.persistAndFlush(order);
        entityManager.clear();

        OrderEntity stored = orders.findById(order.getId())
                .orElseThrow();

        assertThat(stored.getStatus())
                .isEqualTo(OrderStatus.CONFIRMED);
        assertThat(stored.getLines()).hasSize(1);
    }
}
```

The snippet uses `org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest`, `org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager` on Spring Boot versions supporting those packages, and JUnit/AssertJ. Because entities/repositories are **application-design-dependent**, substitute your project's real APIs; do not drop this snippet into a project lacking those types and expect it to compile.

**Key lesson:** Readback after `persistAndFlush` and `clear` tests that **the fixture survives persistence**, rather than merely asserting fields on a newly instantiated object. Still, `flush()` does not equal **commit**; `@DataJpaTest` typically runs in a transaction and rolls back, so this is **not yet** a test of cross-transaction visibility.

### 8.3. Exceptions That Pinpoint Fixture Failures

| Exception / symptom | What to inspect first |
| --- | --- |
| `jakarta.validation.ConstraintViolationException` | Missing/invalid Bean Validation fields, validation groups |
| `org.hibernate.PropertyValueException` | Null required property or transient reference |
| `org.hibernate.TransientPropertyValueException` | Child references unpersisted parent without matching cascade |
| `org.springframework.dao.DataIntegrityViolationException` | FK, NOT NULL, unique/check constraints, SQL constraints |
| `org.hibernate.exception.ConstraintViolationException` | SQL/Hibernate constraint; distinct from Jakarta Bean Validation |
| `org.springframework.orm.jpa.JpaObjectRetrievalFailureException` | Relationship references nonexistent DB row |
| `jakarta.persistence.EntityNotFoundException` | Referenced entity absent upon access |
| `org.hibernate.LazyInitializationException` | Lazy association read outside an active persistence context |
| `NoSuchBeanDefinitionException` before test | Test context lacks bean/repository, **not** invalid fixture state yet |

Exact exception names, wrapping layers, and timing vary by Spring/Hibernate/driver. When seeing `DataIntegrityViolationException`, read the **SQL constraint root cause** and inspect matching fixture fields rather than assuming the production repository is broken.

## 9. Parent–Child and @Sql: Data Seeded in the Wrong Order

Suppose the test database has three tables:

```text
customers(id)
    │
    └── orders(id, customer_id, status)
             │
             └── order_lines(id, order_id, sku, quantity, unit_price)
```

An SQL fixture inserting only `orders` without `customers` violates the foreign key:

```sql
-- Wrong: customer 'C1' does not exist yet.
INSERT INTO orders(id, customer_id, status)
VALUES ('O1', 'C1', 'CONFIRMED');
```

A proper **seeding order** (assuming schema/test DB permits text IDs):

```sql
INSERT INTO customers(id) VALUES ('C1');

INSERT INTO orders(id, customer_id, status)
VALUES ('O1', 'C1', 'CONFIRMED');

INSERT INTO order_lines(
    id, order_id, sku, quantity, unit_price
) VALUES (
    'L1', 'O1', 'SKU-BOOK', 2, 75.00
);
```

**This is an illustrative schema**, not an existing SQL file in the project. If real IDs are UUIDs, use valid UUIDs and proper column types; any other `NOT NULL` columns must also be seeded. Never copy raw SQL without checking your test database's DDL.

### 9.1. Using @Sql in Tests with Clear Fixture Contracts

```java
@Sql(
        scripts = "/fixtures/confirmed-order.sql",
        executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD)
@Test
void testWithSeededConfirmedOrder() {
    // Verify CONFIRMED readback before pay.
}
```

This snippet applies when the project actually has an SQL file on the test classpath, and requires importing `org.springframework.test.context.jdbc.Sql`. In this lesson we **do not create SQL files** since the scope covers only the assigned Markdown and YAML files. Do not assume the referenced SQL file already exists.

Key points:

- SQL fixtures must be **idempotent or cleaned up deterministically**.
- Under parallel test runs, hardcoded IDs like `O1` can collide.
- If the script runs inside an uncommitted transaction, a use case on another thread may not see it.
- Running `@Sql` before a test does not mean entities went through domain lifecycle methods; clarify whether you intentionally seed a **read-model snapshot**.

## 10. Saved State Yet Use Case Still Cannot See It: Transaction Visibility

This is a fixture failure frequently misdiagnosed as "repository cannot find order".

### 10.1. @Transactional on a Test Can Hold Data Uncommitted

For example:

```java
@Test
@Transactional
void paymentFixtureNotVisibleToAsyncListener() {
    // Arrange: insert confirmed order in test-managed transaction.
    // Act: publish event so an async listener on another thread loads order.
    // The listener has its own transaction/thread and may not see
    // the test's uncommitted row.
}
```

Spring Test usually rolls back the test's transaction when the method exits. If an async listener on another thread uses a separate DB connection, it may **not see uncommitted seeded data** under standard isolation levels. An `AFTER_COMMIT` listener may also **not run** because the test transaction never committed.

Bottom line: the fixture has valid fields/status yet is **not visible under the transaction contract**, so the test still fails.

### 10.2. Create Committed Seeds with TransactionTemplate When Needed

In an integration test using a real transaction manager and **no outer transaction**:

```java
TransactionTemplate tx =
        new TransactionTemplate(transactionManager);

tx.executeWithoutResult(status -> {
    // Use the project's real JPA repositories.
    customerRepository.save(customer);
    orderRepository.save(confirmedOrderEntity);
});

// Once the template-owned transaction commits cleanly,
// tests/async listeners in another transaction can query it back.
var actual = orderRepository.findById(orderId).orElseThrow();
assertThat(actual.getStatus()).isEqualTo(OrderStatus.CONFIRMED);
```

`customerRepository`, `orderRepository`, `confirmedOrderEntity`, and `transactionManager` are components required in a **real integration test**; this snippet is not standalone code. If the test already has an outer `@Transactional`, `TransactionTemplate` with default `REQUIRED` propagation merely **joins** that transaction and **does not commit independently**.

Never use `REQUIRES_NEW` as a blind trick ignoring source data: if the new transaction needs parent rows from an uncommitted transaction, it still will not see them. Determine **who owns transactions and when commits happen** along the flow under test.

### 10.3. Flush Is Not Commit, Clear Is Not Cross-Transaction Reload

- `entityManager.flush()`: sends pending SQL operations; **does not end the transaction**.
- `entityManager.clear()`: detaches entities from the current persistence context; **does not commit**.
- `repository.findById(…)` inside the same transaction: can see uncommitted data written by that transaction itself.
- A reader in another transaction/connection: governed by transaction isolation and commit timing.

Thus, `assertThat(repo.findById(id)).isPresent()` inside a test transaction **does not prove** an async listener will see that row. To prove visibility, verify with a reader transaction after commit.

## 11. Fixtures in Another Module: Seed Across the Right Boundary

In a modular application, `orders` may require an **active customer** or **reserved stock** from `customers`/`inventory`. A fixture error happens when a test calls a public use case while prerequisite state in another module was never prepared.

For example:

```text
orders.OrderPaymentService
  └── customers.CustomerEligibility (public API)
         └── checks whether customer is ACTIVE

Fixture only creates CONFIRMED order,
yet customer is not ACTIVE → pay rejected
→ zero OrderPaid events.
```

### 11.1. Module Contract Tests: Use Test Doubles for Public APIs

If the goal is **payment logic in `orders`** and customer eligibility is an external module dependency, the test can supply a stub via `@TestConfiguration`.

Pattern:

```java
@ApplicationModuleTest
@Import(PaymentModuleTests.CustomerTestConfiguration.class)
class PaymentModuleTests {

    @TestConfiguration(proxyBeanMethods = false)
    static class CustomerTestConfiguration {

        @Bean
        CustomerEligibility eligibleCustomer() {
            return customerId -> true;
        }
    }
}
```

This is an **illustrative configuration example**: `CustomerEligibility` is a hypothetical public interface of `customers`, not a type defined in the earlier orders example. When applying it, the service under test must inject this port, and the test double must match the contract.

When using a stub, never claim the fixture proved **the real customer database** holds `ACTIVE` status. It solely establishes the precondition for the `orders` module test.

### 11.2. Integration Tests: Bootstrap Dependencies and Seed Real State

If the goal is testing **`orders` + `customers`** against a database, write an integration test including the real dependency, such as `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` when `orders` directly depends on `customers` in the module graph.

Seed the customer via **a public API or intentionally designed test-support adapter**, never importing `customers.internal.CustomerJpaRepository` in production code just to turn a test green. Also verify `customers` has its database/schema/beans bootstrapped properly.

**Never confuse these two failures:**

- `ApplicationModules.verify()` fails because `orders` imports an internal implementation from `customers` → architectural violation.
- `@ApplicationModuleTest` runs yet payment is rejected because the customer fixture is not ACTIVE → test state setup failure.

Widening bootstrap may require extra fixtures/DB infrastructure; it does not automatically seed **the right business data**.

## 12. Fixtures Dependent on System Time Can Flip Between Valid and Invalid

Some valid states depend on time:

- An order can only be paid before `expiresAt`.
- A promotion is active only within an allowed window.
- A token must remain unexpired.
- Payment windows open according to the customer's timezone.

A fixture like:

```java
Instant expiresAt = Instant.now().plusMillis(100);
```

can be valid during Arrange yet already expired when CI reaches Act. This is a **time-expiring fixture**, not necessarily a service bug.

### 12.1. Use a Controllable Clock

If the domain service genuinely checks expiry, inject `java.time.Clock` (or a time port) into the service:

```java
public class PaymentWindow {

    private final Clock clock;

    public PaymentWindow(Clock clock) {
        this.clock = clock;
    }

    public boolean isOpen(Instant expiresAt) {
        return Instant.now(clock).isBefore(expiresAt);
    }
}
```

Test:

```java
@Test
void fixtureHasStablePaymentWindow() {
    Instant now = Instant.parse("2026-01-15T10:00:00Z");
    Clock fixed = Clock.fixed(now, ZoneOffset.UTC);
    PaymentWindow window = new PaymentWindow(fixed);

    Instant expiresAt =
            now.plus(Duration.ofHours(2));

    assertThat(window.isOpen(expiresAt)).isTrue();
}
```

Both snippets require importing `Clock`, `Instant`, `ZoneOffset`, and `Duration` from `java.time`, plus JUnit/AssertJ. Fixing the clock prevents **time-dependent invariants** from drifting during tests; it **does not** automatically drive async listeners or commit transactions.

Do not hardcode `LocalDateTime` assuming CI's timezone matches your laptop. For business contracts using absolute instants, prefer `Instant` and explicit timezones.

## 13. “Dirty” Fixtures Left Over from Previous Tests

Spring Test can cache `ApplicationContext` to speed up execution. If a repository/fixture bean is a singleton (like `InMemoryOrderRepository`), data from an earlier test can linger.

Symptoms:

- Test A creates `orderId = CONSTANT_ID` and leaves the order `PAID`.
- Test B expects to seed `CONFIRMED` with the same ID, yet the repository already holds `PAID` or hits a unique constraint from the prior run.
- Test B reports a precondition violation even though it passes when run alone.
- Parallel tests mutate the same business key unexpectedly.

### 13.1. Isolate with Unique IDs and Cleanup

The main example uses `UUID.randomUUID()` per test and cleanup:

```java
try {
    orders.save(fixture);
    paymentService.pay(orderId, paymentId);
    // assertions...
} finally {
    orders.deleteById(orderId);
}
```

With a database, cleanup must respect **foreign-key ordering** and transaction semantics; do not delete parent rows while child rows remain. Use default rollbacks for purely synchronous repository tests, dedicated test schemas, data resets, `@Sql` teardowns, or container/DB isolation as appropriate.

**With async:** cleanup in `finally` may run before a worker actually finishes when a test times out. Use a completion checkpoint or fixture isolation so leftover work cannot pollute the next test.

### 13.2. Never Rely on JUnit Execution Order

A fixture must never assume "Test A ran earlier and created the customer/order". Each test must arrange its own preconditions or use controlled, order-independent setup. That lets CI detect real bugs instead of hidden test dependencies.

## 14. When a Fixture Fails Due to DB Yet Looks Like an Event Bug

Suppose an `@ApplicationModuleTest` expects `OrderPaid`, yet the database setup failed to save line items. When `paymentService.pay(…)` queries back:

```text
Arrange:
  order row: CONFIRMED
  order_lines rows: 0  ← missing due to cascade/owning side

Act:
  service validates lines/total
  -> rejects pay

Assert:
  events.ofType(OrderPaid).hasSize(1)
  -> actual 0
```

Looking only at the final assertion leads you to hunt for a publisher bug. **Minimum diagnostic technique**:

1. Verify the source row exists.
2. Verify status and parent relations.
3. Verify line-item count **from a query/readback**, not just on the in-memory object when created.
4. Verify total/quantity/price.
5. Only then invoke the use case and check events.

### 14.1. Do Not Force Tests Green by Mocking the Publisher

Mocking `ApplicationEventPublisher` and verifying an invocation cannot produce valid data when the service already rejected before calling the publisher. Nor does mocking solve missing child rows or uncommitted transactions.

Keep focus on the **fixture contract**: the service should emit the event only when the transition succeeds.

## 15. Distinguishing Fixture Errors from @ApplicationModuleTest, Scenario, and Architecture

| Symptom | Most likely first cause | How to isolate |
| --- | --- | --- |
| `OrderLine` constructor throws `IllegalArgumentException` | Invalid fixture field | Fix builder/defaults or negative test |
| `pay` throws "Only CONFIRMED…" | Fixture is still DRAFT | Assert status after Arrange |
| `pay` throws "Order not found" | Unsaved, wrong ID, or transaction visibility | Find/readback by exact ID |
| `DataIntegrityViolationException` during `flush` | FK/NOT NULL/unique/check | Inspect constraints and seed order |
| `PublishedEvents` lacks `OrderPaid` | Use case may have rejected | Check preconditions, Act outcome before publisher |
| `PublishedEvents` has event yet `Scenario` times out | Missing listener/uncommitted/wrong predicate | Check consumer, transactions, async |
| `Failed to load ApplicationContext` | Bean/bootstrap failure | Read `Caused by`; test has not even arranged |
| `ApplicationModules.verify()` fails | Invalid module dependency | Refactor APIs, cycles, `allowedDependencies` |
| Passes alone, fails in suite | Shared fixture/ID, context cache, race | Data isolation and cleanup |

### 15.1. Event Exists Yet Side Effects Missing Can Also Stem from Downstream Fixtures

For instance, `OrderPaid` is published yet `billing`'s listener needs an `ACTIVE` `InvoiceTemplate`. If the fixture seeds only the order without seeding the template, `Scenario` waiting for `InvoiceCreated` can time out. Here the publisher did not drop the event; **the consumer's fixture** lacked prerequisites.

Put consumer tests in the right module, seed or stub public dependencies as intended, verify which data the listener queries, and inspect exceptions/logs by correlation ID.

### 15.2. Post-Commit Events Need Committed Fixtures

If a consumer uses `@TransactionalEventListener(phase = AFTER_COMMIT)`, publishing inside an open test-managed transaction will not fire the callback at the right phase. Fixtures may also remain invisible to listener threads.

Therefore, for real integration tests, define completeness explicitly:

```text
Valid fixture state in domain
    +
Fixture persisted with proper relations
    +
Source transaction committed
    +
Listener bootstrapped and triggered
    =
Conditions ready to verify post-commit outcomes
```

Do not assume `@ApplicationModuleTest` automatically commits fixtures or loads every dependent module. Base expectations on the actual bootstrap mode and transaction boundaries.

## 16. Diagnostic Template Ready to Paste into a Pull Request

```text
Test: OrderPaymentModuleTests.validConfirmedFixture...
Module under test: orders
Expected transition: CONFIRMED -> PAID
Expected event: OrderPaid(orderId=<uuid>, paymentId=<uuid>, amount=150.00)
Fixture source: OrderFixtures.confirmedOrder(...)

Arrange verification:
  order exists: yes/no
  status: DRAFT/CONFIRMED/PAID
  line count: <n>
  total: <amount>
  customer relation valid: yes/no/not applicable
  DB flush: pass/fail/not applicable
  committed for separate reader: yes/no/not applicable

Act:
  return/exception: <result>
  post-status: <status>

Assert:
  OrderPaid count by orderId: <n>
  event payload: <details>

Root cause: <confirmed evidence, not a guess>
Fix: <fixture factory/seed/transaction change>
Validation: <actual tests rerun, if any>
```

A good report never claims "service bug" when Arrange failed preconditions. If an observation has not been checked, mark it **unknown** rather than filling in "no".

## 17. Eight-Step Workflow to Fix Fixture Errors

### Step 1 — Read the Business Rules of Act

Identify prerequisite states, dependent data, and required relationships. For example, `pay` requires `CONFIRMED`, at least one line, and no prior payment.

### Step 2 — Inspect the Exact Test Fixture Being Used

`draftWithOneLine` or `confirmedOrder`? Are there invalid constructor/builder defaults? Which IDs are created and saved? Never guess from a variable named `validOrder`.

### Step 3 — Verify Arrange Before Act

Use AssertJ to check status, lines, total, and repository readback. If entity creation itself fails, investigate the Arrange exception rather than the final event assertion.

### Step 4 — With JPA, Force Persistence Failures Early

Use `persistAndFlush` or `saveAndFlush` where contract/schema permit, then re-query if needed. Read SQL constraints/association mappings. Remember `flush` is not commit.

### Step 5 — Check Transactions and Visibility

Which transaction does the service read from? Has the fixture committed? Can an async listener see the row? Should the seed happen in a separate committed transaction?

### Step 6 — Fix the Factory Instead of Patching Individual Tests

If multiple tests miss `confirm()`, fix or add `OrderFixtures.confirmedOrder` and unit-test the fixture contract. Never change production code to accept invalid data just to accommodate broken test setup.

### Step 7 — Re-run the Smallest Test, Then Related Tests

Example commands **when execution is permitted in the project**:

```bash
./mvnw -Dtest=OrderFixtureContractTests,OrderPaymentModuleTests test
```

Or Gradle:

```bash
./gradlew test --tests "com.example.shop.orders.OrderFixtureContractTests" --tests "com.example.shop.orders.OrderPaymentModuleTests" --stacktrace
```

These are **reference commands**, not commands executed while authoring this lesson. After fixing fixture logic, run related module, persistence/integration, and architecture gate tests.

### Step 8 — Add a Regression Test for the Setup Bug

Keep unit tests on fixture factories or precondition helpers. They catch anyone accidentally altering default statuses/quantities/relationships before unrelated business tests fail mysteriously.

## 18. Anti-Patterns and Replacements

| Anti-pattern | Why it is dangerous | Replace with |
| --- | --- | --- |
| Fixture named `validOrder` yet status is DRAFT | Confuses which use case it satisfies | Separate `confirmedOrder`, `draftWithOneLine` |
| Using a setter to force CONFIRMED status | Bypasses transitions/invariants | Call `addLine` then `confirm()` |
| Builder defaulting `quantity = 0` | Happy paths fail right in Arrange | Valid defaults, explicit invalid variants |
| Asserting newly created object without readback | Hides whether data persisted properly | Appropriate `flush`/`clear`/repository query |
| Assuming `save`/`flush` is commit | Other readers may not see rows | Verify transaction commit |
| Seeding parent and child out of order | FK or transient reference failures | Seed parent first, verify cascade/owning side |
| Hardcoded single UUID across tests | Unique collisions, state leakage | Unique IDs and controlled cleanup |
| Relying on Test A to create fixtures for Test B | Fails on ordering/CI | Each test arranges its own preconditions |
| `Instant.now().plusMillis(100)` in fixtures | Expires unexpectedly | Inject `Clock` and use fixed time |
| Mocking service under test to skip preconditions | Stops testing real use case | Stub out-of-boundary dependencies, keep real service |
| Editing publisher first when event count fails | Fixture may have been validly rejected | Inspect Arrange/Act before Assert |
| Enabling `DIRECT_DEPENDENCIES` to auto-seed data | Bootstrapping beans does not seed state | Seed/stub per business contract |
| Deleting `ApplicationModules.verify()` to pass tests | Loses architecture gate without fixing fixture | Keep gate independent |

## 19. CI Quality Gates for Fixtures

For a Spring Modulith system to guard not just architecture but also prevent event, database, and integration regressions, organize these test layers:

| Gate | Goal | When it should fail |
| --- | --- | --- |
| **Fixture contract (plain JUnit)** | `confirmedOrder` always has right state and invariants | Builder omits `confirm()`, invalid line, wrong total |
| **Module behavior** | `@ApplicationModuleTest` runs `pay` with valid fixture | Transition unexpectedly rejected, missing `OrderPaid` |
| **Negative business path** | DRAFT/nonexistent order emits zero events | Service accepts invalid state |
| **JPA fixture integration** | FK relations, NOT NULL, cascades, persisted readback | Fixture cannot save/query cleanly |
| **Transaction visibility** | Readers/consumers see fixture post-commit | Data uncommitted/rolled back |
| **Event/async integration** | `PublishedEvents` and `Scenario` hit milestones | Consumer misses event/state, wrong correlation |
| **Architecture verification** | `ApplicationModules.of(…).verify()` | Cross-module internal access, cycles, rule violations |

### 19.1. Minimal Architecture Test

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the root `@SpringBootApplication` class of the sample app. This check **does not prove fixtures are valid**. It protects **dependency direction and APIs between modules**: when a test fixture needs data from another module, never alter production code to import that module's internal repository just for seeding convenience.

### 19.2. Designing a Low-Flake Test Suite

- Factories create **fresh objects** every call; avoid mutable singleton fixtures.
- Name fixtures after **business state**; give each fixture a minimal unit test.
- Use unique IDs or DB data isolation for parallel tests.
- Every readback/assertion uses the same business key as Act.
- Keep transaction scopes explicit; never treat first-level cache hits as committed proof.
- Test timestamps via `Clock`, never waiting with `Thread.sleep`.
- Give async listeners checkpoints whenever outcomes are asserted.
- Preserve Arrange exception logs, not just final assertion failure messages.

## 20. Practice Exercises

1. **Reproduce bad fixture:** pass `draftWithOneLine` into `pay` while expecting `OrderPaid`; identify where the exception arises.
2. **Fix state:** switch to `confirmedOrder`, verify `CONFIRMED` and total before Act; assert exactly one `OrderPaid`.
3. **Constructor validation:** construct a line with `quantity = 0` and negative `unitPrice`; verify early failure via `assertThatThrownBy`.
4. **Fixture contract:** remove `confirm()` inside `confirmedOrder`; note which test catches the bug fastest.
5. **Targeted negative test:** intentionally seed `DRAFT` and verify the service rejects it and emits zero events.
6. **Missing row:** call `pay` with a nonexistent `orderId`; distinguish missing data from wrong status.
7. **Wrong total data:** change `quantity` or `unitPrice` in the fixture; verify event amount matches actual total.
8. **State leak:** share one hardcoded `orderId` across two tests and run repeatedly; analyze lingering singleton data.
9. **JPA constraints:** seed order before customer, fix FK/order, and observe `flush()` throwing exceptions.
10. **Cascade:** save parent order without child rows; prove via readback rather than inspecting in-memory objects.
11. **Commit:** use an uncommitted test transaction and let an async listener query the order; contrast with a genuinely committed fixture.
12. **Fixed clock:** add `expiresAt` to orders, inject `Clock.fixed`, and test before/after deadline boundaries.
13. **Module dependency:** stub `customers` eligibility via a public port in module tests; contrast with integration tests using real customers.
14. **Event assertion:** when `OrderPaid` is absent, record preconditions and Act's exception/result before blaming publisher vs. fixture.
15. **CI:** place fixture contract tests ahead of module/database integration tests and explain the fail-fast benefit.

**Completion criteria:** the learner specifies **which state Act accepts**, builds fixtures through valid transitions, verifies persisted/read-visible state, and separates pre-Act data errors from post-Act event/transaction errors.

## 21. Self-Check Questions

**Question 1.** An order has a UUID and a valid line item yet remains in `DRAFT`. Is it a valid fixture for `pay`?

**Answer:** No. Field validity is insufficient; `pay` requires `CONFIRMED` status. This is a fixture failure relative to the use case.

**Question 2.** `PublishedEvents` shows zero `OrderPaid` when the service throws "Only CONFIRMED orders can be paid". Should you fix the publisher?

**Answer:** Not yet. The service rejected due to preconditions, so emitting nothing follows the contract. Fix Arrange or adjust expectations if it is a negative test.

**Question 3.** Why should fixture factory `confirmedOrder(…)` have its own unit test?

**Answer:** When the helper is broken (e.g., forgetting `confirm`), the fixture test fails directly with a clear message rather than causing multiple module tests to fail indirectly on event assertions.

**Question 4.** `repository.save(order)` returned normally. Does that prove data is valid and committed?

**Answer:** Not yet. With JPA, constraints may surface only at flush/commit; uncommitted transactions may remain invisible to other readers. Verify via readback and proper transaction boundaries.

**Question 5.** A fixture in `@DataJpaTest` calls `entityManager.flush()`. Will an async listener on another connection definitely see the row?

**Answer:** No. Flushing does not commit and `@DataJpaTest` typically rolls back transactions, so other readers may not see the data.

**Question 6.** An `orders` test needs an `ACTIVE` customer from `customers`. Should it import `customers.internal.CustomerJpaRepository`?

**Answer:** No. Module contract tests use public APIs/purposeful test doubles; integration tests seed real data across appropriate boundaries. Maintain `ApplicationModules.verify()`.

**Question 7.** Why does a fixture using `Instant.now().plusMillis(100)` easily make CI flaky?

**Answer:** The deadline can expire between Arrange and Act due to slow CI schedulers. Inject a controllable `Clock` and choose test times per contract.

**Question 8.** If a test passes alone yet fails in the full suite, what should you investigate?

**Answer:** Shared test data, hardcoded IDs, singleton repositories/context caching, transaction cleanup, late async workers, and test order dependencies.

**Question 9.** `OrderPaid` was published yet the billing listener failed to create an invoice due to a missing `ACTIVE` template. Where is the fixture bug?

**Answer:** The **consumer's** fixture lacks required state. Do not assume the publisher dropped events; inspect the billing listener's preconditions and corresponding transaction.

## Conclusion

**Fixture failing to produce valid state errors** are failures in **the test's input preconditions**, not necessarily in the business logic under test. In our `orders` example, a `DRAFT` order with line items is still **not** a `CONFIRMED` order eligible for payment; `OrderPaymentService` rejecting it and emitting zero `OrderPaid` events is correct behavior. The reliable remedy is: **name fixtures after business state**, **go through valid domain transitions**, **assert preconditions before Act**, and for JPA **flush/readback/commit across proper boundaries**. Never use mocks or widen component scanning to mask missing data. Combine fixture contract tests, `@ApplicationModuleTest` + `PublishedEvents`, integration tests, and `ApplicationModules.verify()` in CI to separate Arrange flaws from behavioral or architectural regressions.

## References

- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — ApplicationModuleTest](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Spring Boot Reference — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring Framework Reference — Test-managed Transactions](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Data JPA Reference — Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html)
- [Hibernate ORM Documentation — Flush](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing)
