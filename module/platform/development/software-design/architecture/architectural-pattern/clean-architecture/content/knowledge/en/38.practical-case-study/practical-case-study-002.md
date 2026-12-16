# Building an Order Entity, Money Value Object, and State Transition Rules

## 1. Start from Business Rules

An order is not just a record containing an ID, a total amount, and a status. It is an entity with identity, containing order lines and responsible for protecting consistency rules throughout its lifecycle.

For example, a sales system must ensure:

- An order has a valid identifier and customer.
- Each order line has a product ID, positive quantity, and positive unit price.
- The total amount is computed from order lines rather than accepting an arbitrary value from the caller.
- Monetary addition is only valid for the same currency.
- Only a `DRAFT` order can have lines added.
- Only a `DRAFT` order with at least one line can be confirmed.
- Only a `CONFIRMED` order can transition to `SHIPPED`.
- A `SHIPPED` or `CANCELLED` order cannot be cancelled again.

If these rules are scattered across controllers, services, and repositories, each caller may enforce them differently. Placing invariants inside the domain entity and Value Objects ensures every use case follows the same contract.

```mermaid
classDiagram
    class Order {
        -OrderId id
        -String customerId
        -String currency
        -List~OrderLine~ lines
        -OrderStatus status
        +addLine(OrderLine) Order
        +total() Money
        +confirm() Order
        +ship() Order
        +cancel() Order
    }
    class OrderId {
        +String value
    }
    class OrderLine {
        +String productId
        +int quantity
        +Money unitPrice
        +lineTotal() Money
    }
    class Money {
        +String currency
        +long minorUnits
        +plus(Money) Money
        +multiply(int) Money
    }
    class OrderStatus {
        <<enumeration>>
        DRAFT
        CONFIRMED
        SHIPPED
        CANCELLED
    }
    Order *-- OrderId
    Order *-- OrderLine
    OrderLine *-- Money
    Order --> OrderStatus
```

This lesson belongs to the **Practical Case Study** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module focuses on separating business policy from UI, database, and framework under the Dependency Rule; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system stays easy to change.

After this lesson, you will be able to distinguish an Entity from a Value Object, calculate monetary totals safely, protect order invariants, and test valid and invalid state transitions without any framework.

## 2. Entity and Value Object Have Different Roles

An **Entity** is identified by its identity across its lifecycle. Two `Order` objects with the same `OrderId` represent the same order even if the status or line items have changed. Therefore, entity equality in this example is defined by `OrderId`, not by all fields.

A **Value Object** is identified by its value. `Money("VND", 125000)` equals another `Money` with the same currency and minor units; it has no separate identity. Value Objects should be immutable so they can be compared and reused safely.

| Type | Classification | Reason |
| --- | --- | --- |
| `Order` | Entity | Has identity and lifecycle |
| `OrderId` | Value Object | Identifying value, compared by content |
| `Money` | Value Object | Compared by currency and minor units |
| `OrderLine` | Value Object in this model | Identified by the line item values within the order |
| `OrderStatus` | Enum | Finite set of states |

A system that needs to track individual line-item identity can turn `OrderLine` into a child entity with an `OrderLineId`. The decision is based on lifecycle and business rules, not on whether a class has many or few fields.

## 3. Build the Value Objects

The example uses Java 17 `record` to represent immutable objects. `Money` stores an integer in the currency's smallest unit, avoiding `double` or `float` for money. For VND, the minor unit is typically dong; for currencies with fractional parts, the minor unit convention must be defined consistently.

### 3.1. OrderId

```java
// src/main/java/example/domain/OrderId.java
package example.domain;

public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid Order ID");
        }
    }
}
```

### 3.2. Money

```java
// src/main/java/example/domain/Money.java
package example.domain;

import java.util.Objects;

public record Money(String currency, long minorUnits) {
    public Money {
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Currency must be a 3-letter uppercase code");
        }
        if (minorUnits < 0) {
            throw new IllegalArgumentException("Money cannot be negative");
        }
    }

    public static Money zero(String currency) {
        return new Money(currency, 0);
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                    "Cannot add two different currencies");
        }
        return new Money(currency, Math.addExact(minorUnits, other.minorUnits));
    }

    public Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Quantity cannot be negative");
        }
        return new Money(currency, Math.multiplyExact(minorUnits, quantity));
    }
}
```

`Math.addExact` and `Math.multiplyExact` detect integer overflow instead of silently producing an incorrect total. Adding two different currencies is rejected; currency conversion must be a separate use case/policy with an explicit exchange rate and timestamp.

`Money` allows zero to represent the total of an order with no lines yet. However, `OrderLine` requires a unit price greater than zero. That way, rules for a monetary value and rules for an order line are not mixed together.

## 4. Model Order Lines and Status

### 4.1. OrderLine

```java
// src/main/java/example/domain/OrderLine.java
package example.domain;

import java.util.Objects;

public record OrderLine(
        String productId,
        int quantity,
        Money unitPrice) {

    public OrderLine {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Invalid Product ID");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.minorUnits() <= 0) {
            throw new IllegalArgumentException("Unit price must be greater than 0");
        }
    }

    public Money lineTotal() {
        return unitPrice.multiply(quantity);
    }
}
```

### 4.2. OrderStatus and State Transition Error

```java
// src/main/java/example/domain/OrderStatus.java
package example.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    SHIPPED,
    CANCELLED
}
```

```java
// src/main/java/example/domain/InvalidOrderTransition.java
package example.domain;

public final class InvalidOrderTransition extends RuntimeException {
    public InvalidOrderTransition(OrderStatus current, String action) {
        super("Cannot perform " + action
                + " when order is in status " + current);
    }
}
```

The enum constrains the representable set of states. A dedicated exception lets callers distinguish invalid state transition errors from technical errors like database unavailability.

## 5. Build an Order Entity That Protects Invariants

`Order` holds identity, customer, currency, line items, and status. The constructor is restricted so the object can only be created through the factory and domain behaviors.

```java
// src/main/java/example/domain/Order.java
package example.domain;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final String customerId;
    private final String currency;
    private final List<OrderLine> lines;
    private final OrderStatus status;

    private Order(
            OrderId id,
            String customerId,
            String currency,
            List<OrderLine> lines,
            OrderStatus status) {
        this.id = Objects.requireNonNull(id, "id");
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Invalid Customer ID");
        }
        this.customerId = customerId;
        Money.zero(currency); // validate currency using Money's rule
        this.currency = currency;
        this.lines = List.copyOf(lines);
        this.status = Objects.requireNonNull(status, "status");

        for (OrderLine line : this.lines) {
            if (!currency.equals(line.unitPrice().currency())) {
                throw new IllegalArgumentException(
                        "All order lines must match the order currency");
            }
        }
    }

    public static Order create(
            OrderId id, String customerId, String currency) {
        return new Order(
                id, customerId, currency, List.of(), OrderStatus.DRAFT);
    }

    public Order addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT, "add line");
        Objects.requireNonNull(line, "line");
        if (!currency.equals(line.unitPrice().currency())) {
            throw new IllegalArgumentException(
                    "Order line currency does not match order currency");
        }

        List<OrderLine> updatedLines = new ArrayList<>(lines);
        updatedLines.add(line);
        return new Order(id, customerId, currency,
                updatedLines, status);
    }

    public Money total() {
        return lines.stream()
                .map(OrderLine::lineTotal)
                .reduce(Money.zero(currency), Money::plus);
    }

    public Order confirm() {
        requireStatus(OrderStatus.DRAFT, "confirm");
        if (lines.isEmpty()) {
            throw new InvalidOrderTransition(
                    status, "confirm empty order");
        }
        return new Order(
                id, customerId, currency, lines, OrderStatus.CONFIRMED);
    }

    public Order ship() {
        requireStatus(OrderStatus.CONFIRMED, "ship");
        return new Order(
                id, customerId, currency, lines, OrderStatus.SHIPPED);
    }

    public Order cancel() {
        if (status != OrderStatus.DRAFT && status != OrderStatus.CONFIRMED) {
            throw new InvalidOrderTransition(status, "cancel");
        }
        return new Order(
                id, customerId, currency, lines, OrderStatus.CANCELLED);
    }

    private void requireStatus(OrderStatus expected, String action) {
        if (status != expected) {
            throw new InvalidOrderTransition(status, action);
        }
    }

    public OrderId id() { return id; }
    public String customerId() { return customerId; }
    public String currency() { return currency; }
    public List<OrderLine> lines() { return lines; }
    public OrderStatus status() { return status; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Order order)) return false;
        return id.equals(order.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

Behaviors return a new `Order`. The line list is copied and cannot be mutated from outside. Therefore, a caller cannot add items to a confirmed order by holding onto a reference to the old list.

State transition rules in this example:

| Current Status | Action | New Status |
| --- | --- | --- |
| `DRAFT` with lines | `confirm()` | `CONFIRMED` |
| Empty `DRAFT` | `confirm()` | Rejected |
| `CONFIRMED` | `ship()` | `SHIPPED` |
| `DRAFT` or `CONFIRMED` | `cancel()` | `CANCELLED` |
| `SHIPPED` or `CANCELLED` | `cancel()` | Rejected |
| Any status other than `DRAFT` | `addLine()` | Rejected |

This is an example policy. A real system might need `PAID`, `PACKING`, `DELIVERED`, or `RETURNED`. Only add a status when the business needs to distinguish it and clearly defines valid transitions.

## 6. Test Value Objects with JUnit 5

Value Objects are tested through their values, operations, and invariants. No database or framework is needed:

```java
// src/test/java/example/domain/MoneyTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MoneyTest {
    @Test
    void addsAmountsInSameCurrency() {
        var total = new Money("VND", 12_500)
                .plus(new Money("VND", 7_500));

        assertEquals(new Money("VND", 20_000), total);
    }

    @Test
    void rejectsDifferentCurrencies() {
        var vnd = new Money("VND", 10_000);
        var usd = new Money("USD", 100);

        assertThrows(IllegalArgumentException.class, () -> vnd.plus(usd));
    }

    @Test
    void multipliesWithoutFloatingPointRounding() {
        var lineTotal = new Money("VND", 12_500).multiply(3);

        assertEquals(new Money("VND", 37_500), lineTotal);
    }

    @Test
    void detectsArithmeticOverflow() {
        var money = new Money("VND", Long.MAX_VALUE);

        assertThrows(
                ArithmeticException.class,
                () -> money.plus(new Money("VND", 1)));
    }

    @Test
    void rejectsNegativeMoneyAndInvalidCurrency() {
        assertAll(
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> new Money("VND", -1)),
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> new Money("vnd", 1)));
    }
}
```

## 7. Test Order Invariants and State Transitions

Tests should go through the entity's public behavior. Do not mutate fields with reflection or inspect private details:

```java
// src/test/java/example/domain/OrderTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    private Order draftWithOneLine() {
        return Order.create(new OrderId("O-100"), "C-10", "VND")
                .addLine(new OrderLine(
                        "SKU-1", 2, new Money("VND", 15_000)));
    }

    @Test
    void calculatesTotalFromOrderLines() {
        var order = draftWithOneLine()
                .addLine(new OrderLine(
                        "SKU-2", 1, new Money("VND", 20_000)));

        assertEquals(new Money("VND", 50_000), order.total());
    }

    @Test
    void rejectsLineWithDifferentCurrency() {
        var order = Order.create(new OrderId("O-101"), "C-10", "VND");

        assertThrows(
                IllegalArgumentException.class,
                () -> order.addLine(new OrderLine(
                        "SKU-USD", 1, new Money("USD", 100))));
    }

    @Test
    void confirmsNonEmptyDraftOrder() {
        var draft = draftWithOneLine();

        var confirmed = draft.confirm();

        assertEquals(OrderStatus.CONFIRMED, confirmed.status());
        assertEquals(OrderStatus.DRAFT, draft.status());
        assertEquals(draft, confirmed); // same identity even though state changed
        assertEquals(draft.hashCode(), confirmed.hashCode());
    }

    @Test
    void cannotConfirmEmptyOrder() {
        var empty = Order.create(new OrderId("O-102"), "C-10", "VND");

        assertThrows(InvalidOrderTransition.class, empty::confirm);
    }

    @Test
    void followsConfirmedToShippedTransition() {
        var shipped = draftWithOneLine().confirm().ship();

        assertEquals(OrderStatus.SHIPPED, shipped.status());
    }

    @Test
    void cannotShipDraftOrder() {
        var draft = draftWithOneLine();

        assertThrows(InvalidOrderTransition.class, draft::ship);
    }

    @Test
    void cannotAddLineAfterConfirmation() {
        var confirmed = draftWithOneLine().confirm();

        assertThrows(
                InvalidOrderTransition.class,
                () -> confirmed.addLine(new OrderLine(
                        "SKU-2", 1, new Money("VND", 5_000))));
    }

    @Test
    void cannotCancelShippedOrder() {
        var shipped = draftWithOneLine().confirm().ship();

        assertThrows(InvalidOrderTransition.class, shipped::cancel);
    }

    @Test
    void canCancelConfirmedOrder() {
        var cancelled = draftWithOneLine().confirm().cancel();

        assertEquals(OrderStatus.CANCELLED, cancelled.status());
    }
}
```

Tests verify observable outcomes: total amount, new status, previous object's status, and rejected behaviors. This protects the domain contract without locking tests into internal implementation details.

## 8. Integrate the Entity into Clean Architecture

An application use case receives a command, loads the aggregate via an output port, invokes domain behavior, and persists the result via the repository. The database adapter implements the repository; it never decides business transitions itself.

```java
// application/ConfirmOrderInputPort.java
package example.application;

public interface ConfirmOrderInputPort {
    void execute(String orderId);
}
```

```java
// application/OrderRepository.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

```java
// application/OrderNotFound.java
package example.application;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound(OrderId id) {
        super("Order not found: " + id.value());
    }
}
```

```java
// application/ConfirmOrderInteractor.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Objects;

public final class ConfirmOrderInteractor
        implements ConfirmOrderInputPort {
    private final OrderRepository orders;

    public ConfirmOrderInteractor(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public void execute(String orderId) {
        OrderId id = new OrderId(orderId);
        Order order = orders.findById(id)
                .orElseThrow(() -> new OrderNotFound(id));
        orders.save(order.confirm());
    }
}
```

Application depends only on the `OrderRepository` it defines. Domain knows nothing about the repository, ORM, or transaction manager. In production, reading and saving should be enclosed in an appropriate transaction; concurrency may require optimistic locking/versioning to prevent two requests from transitioning state based on a stale version.

If the repository adapter persists the entity with an ORM, consider mapping between the domain model and the persistence model. There is no need to attach JPA annotations to the domain merely for storage convenience if doing so couples the domain to the framework. Mapping is the adapter's responsibility.

## 9. Common Design Mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Using `double` for money | Rounding errors in arithmetic | Use minor units or decimal with explicit rounding rules |
| Comparing `Money` only by amount | Accidentally mixing two currencies | Include currency in equality and arithmetic |
| Letting caller pass an arbitrary total | Total does not match line items | Compute total from `OrderLine` |
| Public setter for status | Bypasses valid transitions | Use domain methods like `confirm`, `ship`, `cancel` |
| Allowing external mutation of lists | Invariants can be broken after validation | Defensive copies and immutable collections |
| Putting all rules in the controller | Other callers can bypass rules | Enforce invariants inside entity/value objects |
| Using an enum without transition checks | Enum still allows arbitrary transitions | Check current status in every behavior |
| Attaching ORM to domain without consideration | Domain gets coupled to persistence framework | Let the adapter map when keeping domain independent |

## 10. Design and Testing Checklist

1. Does the entity have a stable identity and take responsibility for protecting invariants?
2. Are Value Objects immutable and is equality based on value?
3. Does `Money` always carry a currency, and does addition verify currency?
4. Does monetary arithmetic detect overflow and avoid floating point?
5. Is the order total computed from order lines?
6. Are quantity, unit price, and customer/order IDs validated?
7. Does each transition have explicit preconditions based on current status?
8. Does a rejected behavior leave the original entity unchanged?
9. Do unit tests cover both valid and invalid transitions?
10. Does application depend on the repository port while domain has no dependency on ORM/framework?

## 11. Self-Assessment Exercises

**Exercise A — Entity or Value Object?** Why is `Order` an entity while `Money` is a Value Object?

*Hint:* `Order` has identity and a lifecycle; `Money` is completely determined by its currency and minor units.

**Exercise B — Currencies.** Why is adding `Money("VND", 10000)` to `Money("USD", 100)` disallowed?

*Hint:* The amounts do not share the same unit of measurement; a conversion use case with a defined exchange rate and timestamp is required.

**Exercise C — Transitions.** Can an empty `DRAFT` order transition to `CONFIRMED`? Where should this rule be checked?

*Hint:* Under the example policy, no. The `Order` entity must protect this rule so all callers share it.

**Exercise D — Persistence.** Should a JPA adapter change status from `DRAFT` to `SHIPPED` on its own when saving?

*Hint:* No. The adapter persists the state decided by the domain; the use case invokes domain behavior before saving.

## 12. Key Takeaways

**Entities protect identity and lifecycle; Value Objects protect value correctness.** `Order` manages order lines, computes totals, and allows only valid transitions. `Money` holds currency and minor units, validates arithmetic, and avoids floating point.

Place invariants in the domain so every use case obeys them; test them directly with JUnit without a framework. Application coordinates via repository ports, while adapters handle persistence and mapping. This organization keeps ordering policy independent of databases and frameworks in accordance with the Dependency Rule.
