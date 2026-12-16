# Translating Invariants and State Transition Rules into Test Cases

In Clean Architecture, the domain holds the core business rules. An invariant is a condition that must always hold true for a valid entity or value object; a state transition rule defines how an action is allowed to change the current state. Translating these two kinds of rules into test cases catches defects directly in the domain—where policy is owned—rather than discovering them only through APIs or databases.

## 1. Separating Invariants from State Transition Rules

Consider an order example:

- **Invariant:** the total amount must be greater than 0; an order always has a valid status.
- **State transition rule:** only a paid order can be shipped; only an unshipped order can be cancelled.
- **Forbidden behavior:** shipping a newly created order, paying a cancelled order, or modifying a delivered order.

Invariants must hold after entity creation and after every successful public operation. State transition rules decide which operations are valid in the current state. When an operation is invalid, the domain rejects it and preserves the previous state.

Write the rules out as a table before writing tests. The table below is the contract for the order example:

| Current State | Action | Next State | Outcome |
| --- | --- | --- | --- |
| CREATED | pay | PAID | Allowed |
| CREATED | cancel | CANCELLED | Allowed |
| PAID | ship | SHIPPED | Allowed |
| PAID | cancel | CANCELLED | Allowed |
| SHIPPED | deliver | DELIVERED | Allowed |
| DELIVERED or CANCELLED | Any change | — | Rejected |
| CREATED | ship or deliver | — | Rejected |

## 2. Modeling the Rules in the Domain

An entity should protect its own state. Do not expose public setters that let adapters arbitrarily assign a new state. Each action checks preconditions before updating state:

```java
import java.math.BigDecimal;

enum OrderStatus {
    CREATED, PAID, SHIPPED, DELIVERED, CANCELLED
}

final class DomainRuleViolation extends RuntimeException {
    DomainRuleViolation(String message) {
        super(message);
    }
}

final class Order {
    private final BigDecimal total;
    private OrderStatus status;

    Order(BigDecimal total) {
        if (total == null || total.signum() <= 0) {
            throw new DomainRuleViolation("Total amount must be greater than 0");
        }
        this.total = total;
        this.status = OrderStatus.CREATED;
    }

    BigDecimal total() { return total; }
    OrderStatus status() { return status; }

    void pay() {
        requireStatus(OrderStatus.CREATED);
        status = OrderStatus.PAID;
    }

    void ship() {
        requireStatus(OrderStatus.PAID);
        status = OrderStatus.SHIPPED;
    }

    void deliver() {
        requireStatus(OrderStatus.SHIPPED);
        status = OrderStatus.DELIVERED;
    }

    void cancel() {
        if (status != OrderStatus.CREATED && status != OrderStatus.PAID) {
            throw new DomainRuleViolation("Cannot cancel order in status " + status);
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new DomainRuleViolation(
                "Expected status " + expected + ", actual is " + status
            );
        }
    }
}
```

Checking preconditions before assigning state ensures a failed operation never leaves the entity in a half-updated state. In a real application, error messages can be replaced with stable domain error codes so adapters can map them to HTTP or other protocols. The domain does not need to know HTTP status codes or request-handling frameworks.

## 3. Writing Tests for Invariants

Test the constructor to confirm the entity cannot be created with data that violates an invariant:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderInvariantTest {
    @Test
    void rejects_zero_total() {
        assertThrows(
            DomainRuleViolation.class,
            () -> new Order(BigDecimal.ZERO)
        );
    }

    @Test
    void rejects_negative_total() {
        assertThrows(
            DomainRuleViolation.class,
            () -> new Order(new BigDecimal("-10.00"))
        );
    }

    @Test
    void valid_order_starts_in_created_state() {
        var order = new Order(new BigDecimal("100.00"));

        assertEquals(OrderStatus.CREATED, order.status());
        assertEquals(new BigDecimal("100.00"), order.total());
    }
}
```

For value objects such as `Email`, `Money`, or `DateRange`, apply the same approach: test boundary values, empty/null inputs, and invalid combinations at instantiation time. Each test should describe one concrete business condition.

## 4. Writing Tests for Allowed and Forbidden Transitions

Test valid paths to verify that a sequence of actions updates state in the expected order:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderTransitionTest {
    @Test
    void follows_created_paid_shipped_delivered_path() {
        var order = new Order(new BigDecimal("100.00"));

        order.pay();
        assertEquals(OrderStatus.PAID, order.status());

        order.ship();
        assertEquals(OrderStatus.SHIPPED, order.status());

        order.deliver();
        assertEquals(OrderStatus.DELIVERED, order.status());
    }

    @Test
    void cannot_ship_before_payment_and_keeps_original_state() {
        var order = new Order(new BigDecimal("100.00"));

        assertThrows(DomainRuleViolation.class, order::ship);

        assertEquals(OrderStatus.CREATED, order.status());
    }

    @Test
    void cannot_cancel_after_shipping() {
        var order = new Order(new BigDecimal("100.00"));
        order.pay();
        order.ship();

        assertThrows(DomainRuleViolation.class, order::cancel);

        assertEquals(OrderStatus.SHIPPED, order.status());
    }
}
```

Include tests for both allowed and rejected branches: cancelling while `CREATED`, cancelling while `PAID`, shipping before payment, paying twice, shipping twice, and modifying a finalized order. For every rejected action, assert that the state remains unchanged. This verifies both the rejection rule and entity integrity after failure.

## 5. Organizing Test Cases from Business Rules

A practical workflow:

1. List entity and value object invariants, including construction preconditions and post-operation conditions.
2. List states and actions, then build a table of allowed and forbidden state transitions.
3. Write tests for boundary values, each valid transition, each group of invalid transitions, and terminal states.
4. For failed operations, assert that the entity was not partially mutated.
5. Place tests in the domain layer, calling the public API of the entity or value object with deterministic data.

Domain tests typically do not need a database, web server, mocking framework, or Spring context. If a rule depends on time, pass `Clock` or a time source through an abstraction so tests can fix the instant. If a rule depends on an external policy, test the domain decision and the corresponding port contract separately.

Tests should focus on observable outcomes and ubiquitous language, avoiding coupling to private method names, internal collection types, or helper call counts. When rules change, the state transition table and tests must be updated together.

## 6. Definition of Done

- Each important invariant has at least one test for the valid case and one for the violation case.
- Each allowed state transition has a test verifying the next state.
- Risky or forbidden transitions have tests verifying that the domain rejects them.
- Failed operations never leave the entity in an invalid state.
- Tests run independently, deterministically, and without external infrastructure.

When invariants and state transitions are expressed as tests, the domain test suite becomes an executable specification of business policy. Adapters can change with frameworks or protocols while core rules remain protected.
