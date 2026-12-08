# Testing Business Rules, Behaviors, and Invariants Independently of Infrastructure

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at helping learners organize software using a layered architecture. In the **Testing Strategy** chapter, we focus on testing the domain model without starting Spring, connecting to a database, or calling external services. The goal is to verify the behaviors and invariants the domain must protect so rule defects are caught quickly and do not depend on how the application implements infrastructure.

## 1. What needs to be tested in the domain model?

The domain model represents the concepts, state, behaviors, and policies of the domain the software serves. A domain object does not merely hold data; it must ensure operations that mutate data comply with the rules.

For example, with orders, rules may include:

- An order must have at least one order line.
- The quantity of each order line must be greater than 0.
- Monetary amounts in the same calculation must use the same currency.
- A shipped order cannot be cancelled.
- Only a paid order can transition to the shipped state.
- The total amount must equal the sum of the line values according to the chosen rounding policy.

These are business conditions that must hold regardless of whether requests come from a REST API, background job, message consumer, or admin interface. Therefore, testing them directly on entities, aggregates, value objects, or domain services verifies rules where they are owned.

An **invariant** is a condition that must always hold true for an object or defined domain scope. Invariants are checked on creation and after every public behavior that can modify state. For instance, `Order` must never enter a state with an empty list of order lines after it has been created.

## 2. Why should domain tests be independent of infrastructure?

Testing domain rules usually only requires creating objects, invoking behavior, and checking the result. If a unit test has to start Spring, spin up a database, run migrations, and send an HTTP request just to verify that a shipped order cannot be cancelled, the boundary between business logic and infrastructure is likely blurred.

Independent domain tests provide several benefits:

- **Fast feedback:** no need to boot an application container or supporting services.
- **Stable results:** little dependence on networks, database state, system clocks, or environment configuration.
- **Easy fault localization:** when an `Order.cancel()` test fails, the cause usually lies within that model's behavior or rules.
- **Cleaner design:** the domain model does not need to call repositories, read HTTP requests, or fetch data from a Spring context to protect invariants.
- **Broad case coverage:** you can test boundaries and input combinations without environment setup overhead.

Independence from infrastructure does not mean every domain class must have zero dependencies. A domain service may need an injected clock or policy. What to avoid is making rules depend directly on a database, web framework, message broker, or external service when those dependencies are not part of the rule's essence.

## 3. Test public behavior instead of implementation details

A good unit test describes behavior observable by a model consumer or caller. Tests should call public methods such as `cancel()`, `reserve()`, or `calculateTotal()`, then verify the result, state, or error according to the contract.

Do not directly test `private` methods, how many times an internal getter was called, or the order of statements inside a method if that order is not meaningful behavior to the caller. Such tests often break during refactoring even when business rules have not changed.

For example, instead of checking whether `Order` called an internal method named `validateStatus()`, verify that a shipped order is rejected when calling `cancel()` and that its status remains `SHIPPED`.

## 4. Example domain model and invariants

Suppose an order has order lines and a status. We define the behavior and invariants directly in the model:

```java
package com.example.orders.domain;

import java.util.List;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private OrderStatus status;

    private Order(OrderId id, List<OrderLine> lines) {
        if (id == null) {
            throw new IllegalArgumentException("Order ID is required");
        }
        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }

        this.id = id;
        this.lines = List.copyOf(lines);
        this.status = OrderStatus.PLACED;
    }

    public static Order place(OrderId id, List<OrderLine> lines) {
        return new Order(id, lines);
    }

    public void cancel() {
        if (status != OrderStatus.PLACED) {
            throw new OrderCannotBeCancelledException(id, status);
        }
        status = OrderStatus.CANCELLED;
    }

    public void markAsPaid() {
        if (status != OrderStatus.PLACED) {
            throw new InvalidOrderTransitionException(status, OrderStatus.PAID);
        }
        status = OrderStatus.PAID;
    }

    public void ship() {
        if (status != OrderStatus.PAID) {
            throw new InvalidOrderTransitionException(status, OrderStatus.SHIPPED);
        }
        status = OrderStatus.SHIPPED;
    }

    public OrderId id() { return id; }
    public List<OrderLine> lines() { return lines; }
    public OrderStatus status() { return status; }
}
```

`OrderId`, `OrderLine`, `OrderStatus`, and the exceptions are domain types assumed to be already defined. The private constructor forces callers to create orders through the `place` factory, ensuring the requirement that an order must have lines is checked upon creation. `List.copyOf` prevents callers from mutating the list after the order is created. Public methods control state transitions.

We can write unit tests using JUnit 5:

```java
package com.example.orders.domain;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTest {
    @Test
    void placingOrderCreatesPlacedOrderWithItsLines() {
        OrderLine line = anOrderLine("BOOK-1", 2);

        Order order = Order.place(new OrderId("ORD-1"), List.of(line));

        assertEquals(OrderStatus.PLACED, order.status());
        assertEquals(1, order.lines().size());
        assertEquals("ORD-1", order.id().value());
    }

    @Test
    void cannotPlaceOrderWithoutLines() {
        assertThrows(EmptyOrderException.class,
            () -> Order.place(new OrderId("ORD-2"), List.of()));
    }

    @Test
    void placedOrderCanBeCancelled() {
        Order order = anOrder();

        order.cancel();

        assertEquals(OrderStatus.CANCELLED, order.status());
    }

    @Test
    void shippedOrderCannotBeCancelledAndKeepsItsState() {
        Order order = anOrder();
        order.markAsPaid();
        order.ship();

        assertThrows(OrderCannotBeCancelledException.class, order::cancel);

        assertEquals(OrderStatus.SHIPPED, order.status());
    }

    private static Order anOrder() {
        return Order.place(new OrderId("ORD-1"),
            List.of(anOrderLine("BOOK-1", 2)));
    }

    private static OrderLine anOrderLine(String productId, int quantity) {
        return new OrderLine(new ProductId(productId), quantity);
    }
}
```

These tests do not need `@SpringBootTest`, mock repositories, or a database. Each test sets up a clear initial state, invokes one behavior, and verifies the result. The `shippedOrderCannotBeCancelledAndKeepsItsState` test checks both the rejection and that state is not altered when the action fails.

## 5. Testing invariants across boundary points

Do not test only valid cases. Invariants are often broken at boundary values or when an operation is invoked in the wrong order. For each behavior, identify:

- Minimum and maximum valid conditions.
- Values just below, right at, and just above the threshold.
- State prior to invoking the behavior.
- Expected state after success.
- State that must remain unchanged when the action is rejected.
- Null, empty, or incompatible data cases if the contract allows callers to pass them.

For example, when order quantity must be greater than 0 and must not exceed available stock:

| Input | Expected result |
|---|---|
| `quantity = -1` | Rejected because quantity is negative |
| `quantity = 0` | Rejected because quantity must be positive |
| `quantity = 1`, stock `1` | Succeeds, remaining stock `0` |
| `quantity = 2`, stock `1` | Rejected due to insufficient stock; stock unchanged |

A test can verify both conditions at once: the right exception type and that state is not partially updated.

```java
@Test
void reserveMoreThanAvailableDoesNotChangeStock() {
    Stock stock = new Stock(new ProductId("BOOK-1"), 4);

    assertThrows(InsufficientStockException.class,
        () -> stock.reserve(5));

    assertEquals(4, stock.available());
    assertEquals(0, stock.reserved());
}
```

This test verifies that a rejected action does not leave partial state behind. If a method performs multiple update steps, the model should validate all preconditions before mutating state or be designed so the operation is atomic at the object level.

## 6. Testing Value Objects and calculations

Value objects typically enforce rules at construction and inside operations. For example, `Money` has an amount and a currency; addition is only valid when both values share the same currency.

```java
public record Money(long minorUnits, Currency currency) {
    public Money {
        if (currency == null) {
            throw new IllegalArgumentException("Currency is required");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new CurrencyMismatchException(currency, other.currency());
        }
        return new Money(minorUnits + other.minorUnits, currency);
    }
}
```

Tests should cover adding the same currency, rejecting mismatched currencies, whether negative values are permitted by business rules, and precision boundary cases. For money, do not use `double` for exact arithmetic; choose integer minor units or `BigDecimal` with a well-defined scale/rounding policy.

```java
@Test
void addingMoneyWithDifferentCurrenciesIsRejected() {
    Money vnd = new Money(100_000, Currency.getInstance("VND"));
    Money usd = new Money(500, Currency.getInstance("USD"));

    assertThrows(CurrencyMismatchException.class, () -> vnd.add(usd));
}
```

For immutable value objects, tests can also verify that operations produce a new value without mutating the original operands. Check value semantics of `equals` and `hashCode` if they are used as keys in collections.

## 7. Testing Domain Services and business policies

A rule may involve multiple objects without naturally belonging to a specific entity. In that case, you can place it in a domain service or policy. For example, a discount policy depending on membership tier and cart total.

```java
public final class DiscountPolicy {
    public Percentage discountFor(
            MembershipLevel level,
            Money cartTotal) {
        if (cartTotal.isNegative()) {
            throw new InvalidCartTotalException();
        }

        return switch (level) {
            case BASIC -> Percentage.ZERO;
            case SILVER -> cartTotal.amountAtLeast(100_00)
                ? Percentage.of(5) : Percentage.ZERO;
            case GOLD -> cartTotal.amountAtLeast(100_00)
                ? Percentage.of(10) : Percentage.of(5);
        };
    }
}
```

This is an illustrative example; `Money`, `Percentage`, and comparison methods must use consistent currency units. Unit tests for the policy only pass domain values in and verify the discount level. There is no need to load the member from a database in this test. Fetching data and coordinating repositories belong to the use case in the application layer.

If a domain service genuinely depends on a data source or external service, consider separating the pure decision logic from data retrieval. You can pass already-loaded values into the policy, or define a suitable port when the dependency is an unavoidable part of the contract. The goal is to test rules without standing up external systems.

## 8. Testing time, randomness, and non-deterministic sources

Rules can depend on time, such as an order only being cancellable within 24 hours. If the model calls `Instant.now()` or `LocalDate.now()` directly, tests may depend on when they run and become non-repeatable.

Pass `Clock` or the current timestamp into the behavior:

```java
public boolean canCancel(Instant requestedAt) {
    return status == OrderStatus.PLACED
        && !requestedAt.isAfter(cancellationDeadline);
}
```

Or inject `Clock` into a domain service if reading time is that service's responsibility. In tests, use `Clock.fixed(...)` or pass a specific `Instant` to verify right at the deadline, before the deadline, and after the deadline.

Similarly, if a rule needs to generate random IDs, inject an `IdGenerator` or create the ID in the application layer and pass it to the factory. Tests can use a fixed generator so results are reproducible. Do not rely on `Thread.sleep`, the machine clock, or random collection iteration order to verify rules.

## 9. Parameterized tests and property-based testing

For rules with many input values, parameterized tests avoid code duplication and highlight boundary cases.

```java
@ParameterizedTest
@CsvSource({
    "1, true",
    "0, false",
    "-1, false"
})
void quantityMustBePositive(int quantity, boolean valid) {
    if (valid) {
        assertDoesNotThrow(() -> new OrderLine(
            new ProductId("BOOK-1"), quantity));
    } else {
        assertThrows(InvalidQuantityException.class,
            () -> new OrderLine(new ProductId("BOOK-1"), quantity));
    }
}
```

For large input spaces, **property-based testing** can automatically generate many values to verify a general property. For example, for any positive quantity not exceeding stock, `reserve(quantity)` must decrease `available` by exactly `quantity` and increase `reserved` accordingly; the sum `available + reserved` must remain constant if the model has no stock-issue operation.

Property-based testing is useful when there are many state combinations or arithmetic operations. However, it complements concrete examples rather than replacing them. Important business scenarios such as right at the deadline, past expiration, shipped status, or policy discount tiers should still have clearly named tests so readers understand their meaning.

## 10. Writing readable test data

Tests should highlight the important conditions. If every test must declare dozens of unrelated fields, readers struggle to see what drives behavior changes.

Some ways to organize test data:

- Use small factories like `anOrder()` or `aPaidOrder()` to create common states.
- Use builders when an object has many optional fields, keeping valid defaults and making explicit only the fields altered in each test.
- Use value objects instead of meaningless strings or integers when they prevent confusion.
- Avoid shared fixtures that one test could mutate and affect another test.
- Do not build a test framework larger than the model under test; helpers should stay simple and close to the tests.

Test names can follow `given...when...then...` or `should...when...` patterns. For instance, `shippedOrderCannotBeCancelled` clearly communicates initial state and rejected behavior. A name like `testCancel2` tells readers nothing about which rule is being protected.

## 11. What should not be checked in domain unit tests

Domain unit tests are not the place to verify JPA mapping, SQL, Spring transactions, HTTP serialization, or broker connectivity. Those belong to integration tests or contract tests at the corresponding boundaries.

| Question to verify | Suitable test type |
|---|---|
| Is a shipped order rejected when cancelled? | Domain model unit test |
| Which rounding rule is used to calculate the total? | Value object / domain model unit test |
| Does the use case load the order, check permissions, and call behavior in order? | Application layer unit test with fake ports |
| Does the JPA adapter map status and save the order properly? | Repository/adapter integration test |
| Does the endpoint translate domain errors into the right HTTP response? | Controller/API test |
| Does the transaction roll back when persistence fails? | Integration test with real transactions |

Do not mock the domain object itself to test its behavior. If `Order` is mocked, the test only verifies how a caller interacts with the mock rather than checking `Order`'s actual invariants. Instantiate real objects and invoke real behavior; only substitute dependencies at boundaries when needed.

## 12. Organizing tests by behavior for long-term maintenance

A good test suite focuses on meaningful rules rather than chasing assertion counts or lines of code. When a rule changes, tests should pinpoint which old behavior no longer holds and which new behavior must be protected.

Helpful principles:

1. Each test should verify one behavior or a tightly related group of outcomes.
2. Establish clear initial state; avoid execution-order dependencies.
3. Verify success outcomes, rejected cases, and state after rejection.
4. Prefer public behavior and observable outcomes over private methods.
5. Use boundary values and meaningful business cases, not just "happy" data.
6. Keep tests independent of frameworks and environments when testing pure rules.
7. When a test is hard to write without booting infrastructure, check whether the model has unnecessary infrastructure dependencies.

Not every getter or assignment statement needs its own test. Prioritize rules whose failure would cause the system to make wrong business decisions, corrupt state, or harm users.

## 13. Checklist for a domain unit test suite

Before wrapping up tests for an aggregate, entity, value object, or policy, ask:

1. What invariants must hold when creating the object?
2. Which public behaviors can modify state?
3. For each behavior, which states are allowed and which must be rejected?
4. When an action is rejected, does the object preserve its prior state?
5. Have boundary values, nulls, empty values, currencies, timestamps, and limits been tested?
6. Are there non-deterministic sources such as clocks or ID generators that should be injected for test stability?
7. Do the tests create real domain objects and run without Spring/database?
8. Do the tests focus on observable behavior rather than implementation details?

## 14. Takeaways

Testing rules, behaviors, and invariants directly on the domain model verifies valid state without depending on Spring, databases, or external services. Test public behaviors of entities, aggregates, value objects, and domain services, covering valid cases, boundaries, rejected cases, and post-error state. Use deterministic data, controllable clocks or generators, parameterized tests, and property-based testing where appropriate. Domain unit tests do not replace integration tests for repositories, transactions, or APIs; each test type must verify its proper boundary. A solid test suite protects key business decisions and enables the model to evolve while preserving its committed invariants.
