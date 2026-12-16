# Combining Domain-Driven Design When Business Logic Needs a Rich Domain Model

Domain-Driven Design (DDD) helps development teams model complex business logic using a ubiquitous language, bounded contexts, and building blocks such as entities, value objects, aggregates, domain services, and domain events. Clean Architecture organizes dependencies so models and business policies do not depend on frameworks or infrastructure. The two approaches complement each other: DDD helps determine *which model needs to be represented*, while Clean Architecture helps determine *where that model lives and how it is protected from external details*.

Not every application needs a rich domain model. For simple CRUD screens with few rules and minimal lifecycle, a simpler model may fit better. DDD delivers value when there are many rules, states, domain terms, or teams needing to own different parts of the model.

## 1. Start from Bounded Contexts and Ubiquitous Language

A bounded context defines the scope within which a domain model and language have a consistent meaning. The same word can carry different meanings in two contexts: `Customer` in sales may represent a buyer, whereas in accounting it may represent an accounts-receivable entity. Do not force every team to share one massive entity just because they both call it a customer.

Before designing classes, agree on:

- Domain terms and their definitions within the context.
- Which rules and decisions belong to that context.
- Which context owns the data and API for each concept.
- How contexts integrate: APIs, events, a controlled shared kernel, or an anti-corruption layer.

For example, `Sales` emits an `OrderPlaced` event; `Shipping` receives the event and creates a shipment using its own model. Shipping does not need to import Sales' entire `Order` aggregate. Integration adapters translate external contracts into a model the Shipping context understands.

## 2. Place DDD Building Blocks at the Right Boundaries

| Building Block | Responsibility | Typical Location in Clean Architecture |
| --- | --- | --- |
| Entity | Has identity and lifecycle; protects state-transition rules | Domain |
| Value object | Describes immutable values, compared by value, and self-validates | Domain |
| Aggregate | Consistency group of objects; the aggregate root controls mutations | Domain |
| Domain service | Holds domain rules that do not naturally belong to a specific entity | Domain |
| Domain event | Records that something business-meaningful happened | Domain; forwarded by use cases/adapters |
| Repository port | Contract for loading and saving aggregates | Domain or application, depending on where the need is owned |
| Application service/use case | Orchestrates operations, transactions, and ports | Application |

An aggregate defines a consistency boundary. Rules that must hold immediately within an aggregate should be checked at the aggregate root. Rules spanning multiple aggregates or contexts typically require use case orchestration, domain services, or asynchronous workflows; do not create a giant aggregate just to pull all data together.

## 3. Example: Order Model with Business Rules

Suppose an order can only be confirmed when it has at least one order line; lines cannot be added after confirmation; and totals must share the same currency. These rules belong to the domain model and do not depend on REST, JPA, or frameworks.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record Money(BigDecimal amount, String currency) {
    Money {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Currency is required");
        }
    }

    Money plus(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Cannot add different currencies");
        }
        return new Money(amount.add(other.amount()), currency);
    }

    Money times(int quantity) {
        if (quantity < 0) throw new IllegalArgumentException("Invalid quantity");
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }

    static Money zero(String currency) {
        return new Money(BigDecimal.ZERO, currency);
    }
}

record OrderId(UUID value) {}
record OrderConfirmed(OrderId orderId, Money total) {}
enum OrderStatus { DRAFT, CONFIRMED }

record OrderLine(String sku, int quantity, Money unitPrice) {
    OrderLine {
        if (sku == null || sku.isBlank()) throw new IllegalArgumentException("SKU is required");
        if (quantity <= 0) throw new IllegalArgumentException("Quantity must be positive");
        Objects.requireNonNull(unitPrice);
        if (unitPrice.amount().signum() <= 0) {
            throw new IllegalArgumentException("Unit price must be greater than 0");
        }
    }

    Money subtotal() { return unitPrice.times(quantity); }
}

final class DomainRuleViolation extends RuntimeException {
    DomainRuleViolation(String message) { super(message); }
}

final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    Order(OrderId id) { this.id = Objects.requireNonNull(id); }

    void addLine(OrderLine line) {
        requireDraft();
        Objects.requireNonNull(line);
        if (!lines.isEmpty() && !lines.get(0).unitPrice().currency()
                .equals(line.unitPrice().currency())) {
            throw new DomainRuleViolation("Order must use a single currency");
        }
        lines.add(line);
    }

    Money total() {
        String currency = lines.isEmpty() ? "VND" : lines.get(0).unitPrice().currency();
        return lines.stream().map(OrderLine::subtotal)
            .reduce(Money.zero(currency), Money::plus);
    }

    OrderConfirmed confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new DomainRuleViolation("Order must have at least one line");
        }
        status = OrderStatus.CONFIRMED;
        return new OrderConfirmed(id, total());
    }

    OrderId id() { return id; }
    OrderStatus status() { return status; }
    List<OrderLine> lines() { return List.copyOf(lines); }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new DomainRuleViolation("Only DRAFT orders can be modified");
        }
    }
}
```

`Order` is the aggregate root; callers do not receive the internal list to mutate directly. `Money` is an immutable value object, and `OrderId` represents identity. Checks are enforced in constructors or public behaviors, preventing adapters from putting the aggregate into an invalid state.

## 4. Let Use Cases Orchestrate Repositories and Domain Events

The use case loads the aggregate, invokes domain behavior, persists changes, and records domain events via ports. With an outbox in the same database, saving the aggregate and appending the event must happen in the same transaction so you never end up with a confirmed order whose event was lost.

```java
import java.util.Optional;
import java.util.function.Supplier;

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

interface EventOutbox {
    void append(OrderConfirmed event);
}

interface TransactionBoundary {
    <T> T inTransaction(Supplier<T> work);
}

final class ConfirmOrder {
    private final TransactionBoundary transaction;
    private final OrderRepository orders;
    private final EventOutbox outbox;

    ConfirmOrder(TransactionBoundary transaction, OrderRepository orders,
                 EventOutbox outbox) {
        this.transaction = transaction;
        this.orders = orders;
        this.outbox = outbox;
    }

    void execute(OrderId id) {
        transaction.inTransaction(() -> {
            Order order = orders.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));
            OrderConfirmed event = order.confirm();
            orders.save(order);
            outbox.append(event);
            return null;
        });
    }
}
```

The repository interface is a port; the JPA adapter maps between `Order` and the persistence model. `TransactionBoundary` is a port implemented by the transaction adapter. Domain does not call databases, brokers, or loggers directly. An event relay reads the outbox after commit to forward events to other contexts; the relay needs retry and idempotency because messages may be delivered more than once.

## 5. Testing Aggregate Invariants and Behavior

Domain tests call public behavior directly without needing a database or mocking framework:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderTest {
    private Order newOrder() {
        return new Order(new OrderId(UUID.randomUUID()));
    }

    private OrderLine line(String sku, int quantity, String price) {
        return new OrderLine(
            sku, quantity, new Money(new BigDecimal(price), "VND")
        );
    }

    @Test
    void cannot_confirm_an_empty_order() {
        var order = newOrder();

        assertThrows(DomainRuleViolation.class, order::confirm);
        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void confirms_order_and_calculates_total() {
        var order = newOrder();
        order.addLine(line("BOOK-1", 2, "50000"));
        order.addLine(line("PEN-1", 3, "10000"));

        var event = order.confirm();

        assertEquals(OrderStatus.CONFIRMED, order.status());
        assertEquals(new BigDecimal("130000"), event.total().amount());
        assertEquals("VND", event.total().currency());
    }

    @Test
    void cannot_add_line_after_confirmation() {
        var order = newOrder();
        order.addLine(line("BOOK-1", 1, "50000"));
        order.confirm();

        assertThrows(
            DomainRuleViolation.class,
            () -> order.addLine(line("PEN-1", 1, "10000"))
        );
        assertEquals(1, order.lines().size());
    }

    @Test
    void money_rejects_mixed_currencies() {
        var vnd = new Money(new BigDecimal("100"), "VND");
        var usd = new Money(new BigDecimal("10"), "USD");

        assertThrows(IllegalArgumentException.class, () -> vnd.plus(usd));
    }

    @Test
    void order_rejects_a_line_with_a_different_currency() {
        var order = newOrder();
        order.addLine(line("BOOK-1", 1, "50000"));
        var usdLine = new OrderLine(
            "PEN-1", 1, new Money(new BigDecimal("2"), "USD")
        );

        assertThrows(DomainRuleViolation.class, () -> order.addLine(usdLine));
        assertEquals(1, order.lines().size());
    }
}
```

Beyond domain tests, use case tests use fake `OrderRepository`, `EventOutbox`, and transactions to verify that the aggregate is saved and the event is appended exactly once. Integration tests verify the adapter saving/loading the aggregate, mapping value objects, and running transactions/outbox against a real database. Each testing layer protects a different contract.

Example of a use case test with fakes verifying both required side effects and forbidden side effects:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;

class ConfirmOrderTest {
    static class FakeOrders implements OrderRepository {
        Order loaded;
        Order saved;
        public Optional<Order> findById(OrderId id) { return Optional.ofNullable(loaded); }
        public void save(Order order) { saved = order; }
    }

    static class FakeOutbox implements EventOutbox {
        final List<OrderConfirmed> events = new ArrayList<>();
        public void append(OrderConfirmed event) { events.add(event); }
    }

    private TransactionBoundary directTransaction() {
        return new TransactionBoundary() {
            public <T> T inTransaction(Supplier<T> work) { return work.get(); }
        };
    }

    @Test
    void saves_confirmed_order_and_appends_one_event() {
        var orders = new FakeOrders();
        orders.loaded = new Order(new OrderId(UUID.randomUUID()));
        orders.loaded.addLine(new OrderLine(
            "BOOK-1", 1, new Money(new BigDecimal("50000"), "VND")
        ));
        var outbox = new FakeOutbox();
        var useCase = new ConfirmOrder(directTransaction(), orders, outbox);

        useCase.execute(orders.loaded.id());

        assertSame(orders.loaded, orders.saved);
        assertEquals(OrderStatus.CONFIRMED, orders.saved.status());
        assertEquals(1, outbox.events.size());
        assertEquals(orders.loaded.id(), outbox.events.get(0).orderId());
    }

    @Test
    void invalid_order_is_not_saved_and_emits_no_event() {
        var orders = new FakeOrders();
        orders.loaded = new Order(new OrderId(UUID.randomUUID()));
        var outbox = new FakeOutbox();
        var useCase = new ConfirmOrder(directTransaction(), orders, outbox);

        assertThrows(DomainRuleViolation.class, () -> useCase.execute(orders.loaded.id()));

        assertNull(orders.saved);
        assertTrue(outbox.events.isEmpty());
        assertEquals(OrderStatus.DRAFT, orders.loaded.status());
    }
}
```

## 6. Handling Rules Across Multiple Aggregates

Not every rule can be checked inside a single aggregate. For instance, a customer's credit limit and an order total may belong to two different aggregates. A use case can coordinate `CreditPolicyPort` and `OrderRepository`, or a domain service can execute pure business rules. If a decision spans multiple contexts and cannot be updated atomically in one database, use domain events, process managers/sagas, and eventual consistency handling rather than assuming a global transaction.

An anti-corruption layer protects internal models when integrating with systems that use different terminology or structures. Adapters translate external DTOs or events into commands/value objects of the bounded context; never let partner data types and terminology leak into the domain.

## 7. Checklist for Combining DDD and Clean Architecture

- Bounded contexts and ubiquitous language have clear boundaries and owners.
- Aggregate roots protect invariants and expose only valid behaviors.
- Value objects are immutable, validate values, and have no framework dependencies.
- Use cases orchestrate aggregates, repository ports, transactions, and events.
- Adapters keep mapping, databases, brokers, and protocols on the outside.
- Domain tests verify rules; use case tests verify orchestration; integration tests verify adapters.
- Cross-aggregate/cross-context rules have appropriate consistency, retry, and idempotency strategies.

DDD provides sufficient business modeling depth when the domain is truly complex; Clean Architecture keeps that model independent of infrastructure. When bounded contexts, aggregates, and ports are placed properly, the team can swap adapters without weakening core invariants and ubiquitous language.
