# Comparing Hexagonal Architecture via Ports and Adapters

Hexagonal Architecture, also known as Ports and Adapters, places the application and business policies at the core. The core publishes **ports** describing how it receives requests or needs to communicate with the outside; **adapters** translate specific protocols, frameworks, and technologies into the port's contract. The hexagon shape itself is purely symbolic: what matters is being able to swap an adapter without rewriting business logic.

Clean Architecture and Hexagonal Architecture both point dependencies inward, separate policy from infrastructure details, and rely on Dependency Inversion. Hexagonal Architecture emphasizes communication boundaries through ports/adapters; Clean Architecture more explicitly describes concentric rings of responsibility such as entities, use cases, interface adapters, and frameworks. Ports and adapters can be used to implement the boundaries of Clean Architecture.

## 1. Distinguishing Ports and Adapters

A port is a contract belonging to the application core. An adapter sits outside and translates between that contract and a specific technology or protocol.

| Kind | Role | Example |
| --- | --- | --- |
| Inbound (driving) port | Exposes capabilities for external actors to ask the application to execute business logic | `PlaceOrderUseCase` |
| Inbound adapter | Receives external requests and calls an inbound port | REST controller, CLI command, message broker consumer |
| Outbound (driven) port | Declares services the core needs from the outside | `PaymentPort`, `OrderRepository` |
| Outbound adapter | Implements an outbound port using a concrete technology | HTTP payment client, JPA repository, email sender |

Inbound adapters drive the application; outbound adapters are called by the application through ports. Both live outside the core. A port is not necessarily a network endpoint or a Java interface; it is a contract at a boundary, which can be represented as an interface, a function, or an appropriate API.

## 2. Tracing Flow Through an Example

Suppose an order placement use case needs to collect payment and save the order. The core knows only two outbound ports, without knowing which payment provider or ORM is used.

```mermaid
flowchart LR
    A[REST Controller<br/>Inbound adapter] --> B[PlaceOrderUseCase<br/>Inbound port]
    B --> C[PlaceOrderService<br/>Application core]
    C --> D[PaymentPort<br/>Outbound port]
    C --> E[OrderRepository<br/>Outbound port]
    D --> F[HTTP Payment Adapter]
    E --> G[JPA Repository Adapter]
```

Example of contracts and a use case in Java:

```java
import java.math.BigDecimal;

record PlaceOrderCommand(String orderId, BigDecimal total) {}
record Money(BigDecimal amount) {}
record PaymentResult(boolean approved, String reference) {}
record Order(String id, Money total, String paymentReference) {}
record OrderReceipt(String orderId, String paymentReference) {}

interface PlaceOrderUseCase {
    OrderReceipt place(PlaceOrderCommand command);
}

interface PaymentPort {
    PaymentResult charge(Money amount);
}

interface OrderRepository {
    void save(Order order);
}

final class PaymentDeclined extends RuntimeException {}

final class PlaceOrderService implements PlaceOrderUseCase {
    private final PaymentPort payments;
    private final OrderRepository orders;

    PlaceOrderService(PaymentPort payments, OrderRepository orders) {
        this.payments = payments;
        this.orders = orders;
    }

    @Override
    public OrderReceipt place(PlaceOrderCommand command) {
        if (command.total() == null || command.total().signum() <= 0) {
            throw new IllegalArgumentException("Total must be greater than 0");
        }

        Money total = new Money(command.total());
        PaymentResult payment = payments.charge(total);
        if (!payment.approved()) {
            throw new PaymentDeclined();
        }

        orders.save(new Order(command.orderId(), total, payment.reference()));
        return new OrderReceipt(command.orderId(), payment.reference());
    }
}
```

The REST controller is an inbound adapter calling `PlaceOrderUseCase`. An HTTP client implements `PaymentPort`, while a persistence adapter implements `OrderRepository`. If you switch payment providers or move from JPA to another database, you replace the corresponding adapter; the use case's contract and policy remain stable.

In a real system, charging payment and saving the order must be designed alongside distributed error handling, idempotency, and appropriate compensation or reservation flows. The example above focuses on illustrating dependency direction and boundaries, not an atomic distributed transaction.

## 3. Testing the Core Without Infrastructure

Because the use case depends on ports, fakes can be supplied in unit tests. The test below verifies that an approved payment saves the order properly:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    static class FakePayments implements PaymentPort {
        PaymentResult result = new PaymentResult(true, "pay-42");
        int calls;

        public PaymentResult charge(Money amount) {
            calls++;
            return result;
        }
    }

    static class FakeOrders implements OrderRepository {
        final List<Order> saved = new ArrayList<>();
        public void save(Order order) { saved.add(order); }
    }

    @Test
    void approved_payment_saves_order_and_returns_receipt() {
        var payments = new FakePayments();
        var orders = new FakeOrders();
        var useCase = new PlaceOrderService(payments, orders);

        var receipt = useCase.place(
            new PlaceOrderCommand("order-1", new BigDecimal("125.00"))
        );

        assertEquals("pay-42", receipt.paymentReference());
        assertEquals(1, payments.calls);
        assertEquals(1, orders.saved.size());
        assertEquals("order-1", orders.saved.get(0).id());
        assertEquals("pay-42", orders.saved.get(0).paymentReference());
    }

    @Test
    void declined_payment_does_not_save_order() {
        var payments = new FakePayments();
        payments.result = new PaymentResult(false, null);
        var orders = new FakeOrders();
        var useCase = new PlaceOrderService(payments, orders);

        assertThrows(PaymentDeclined.class, () -> useCase.place(
            new PlaceOrderCommand("order-2", new BigDecimal("125.00"))
        ));

        assertEquals(1, payments.calls);
        assertTrue(orders.saved.isEmpty());
    }
}
```

This test requires no Spring, HTTP server, or database. It verifies use case policy through the ports. Adapters still need separate integration tests to verify HTTP request/response mapping, SQL queries, timeouts, connection errors, and how technical errors are translated into outcomes the core understands.

## 4. Comparison with Clean Architecture

| Perspective | Hexagonal Architecture | Clean Architecture |
| --- | --- | --- |
| Focus | The application core communicates with the outside world through ports and adapters | Business policies organized into rings of responsibility |
| Boundary | Ports describe contracts; adapters convert technologies/protocols | Input/output boundaries, use cases, presenters, gateways, and adapters |
| Dependency | Adapters depend on core ports | The Dependency Rule points toward entities and use cases |
| Presentation | A central core with multiple adapters plugging in around it | Concentric circles from domain outward to frameworks |
| Testing | Replace adapters with fakes or test adapters | Test domain/use cases independently, test adapters at boundaries |

These are two expressions with extensive overlap, not two mutually exclusive rule sets. A system can organize use cases according to Clean Architecture and use ports/adapters to implement inbound/outbound boundaries. The terminology matters less than ensuring contracts are owned by the inside and technical details do not pull dependencies back into policy.

## 5. When to Use the Port/Adapter Approach

Ports and adapters are especially helpful when an application has multiple communication channels or needs swappable infrastructure: the same use case invoked from both REST and a message consumer; the same outbound port having adapters for a real provider and a fake; or needing to switch databases without modifying business rules.

There is no need to create an interface for every class. Create a port where a real boundary exists: communication with external actors, infrastructure resources, or policies that change independently. An abstraction with no clear need for substitution, testing, or isolation only increases class count without improving boundaries.

Review checklist:

- Ports are defined on the core side and describe business needs or application contracts.
- Inbound adapters only translate protocols and invoke inbound ports.
- Outbound adapters implement ports and keep technical details outside the core.
- Use case unit tests use fakes instead of real databases or services.
- Adapters have separate integration/contract tests for specific protocols and technologies.
- No dependencies run from domain/use cases back into frameworks or adapters.

Hexagonal Architecture brings clarity to an application's communication directions. Combined with Clean Architecture's Dependency Rule, ports protect internal contracts while adapters isolate external details, allowing business logic to be tested and changed more independently.
