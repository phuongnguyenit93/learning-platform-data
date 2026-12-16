# Implementing an Order Creation Use Case with Input Port, Repository Port, and Payment Gateway

This practical guide builds an order creation flow following Clean Architecture. The HTTP controller receives requests and calls the **input port**; the use case orchestrates order creation rules; the **repository port** persists order state; and the **payment gateway port** asks the payment gateway to authorize the amount. The interfaces are declared on the application side, while the HTTP, database, and payment provider adapters reside in the outer layer.

The illustrated flow uses a `PENDING_PAYMENT` state before calling the gateway. This handles timeouts or process crashes after the gateway has approved but before the final state is saved: a retry uses the same idempotency key to retrieve the payment result and complete the order. Calling the gateway and writing to the database do not form a single atomic distributed transaction; the system must persist a pending state, retry, and reconcile.

## 1. Define Contracts and Processing Flow

The input port describes the action an actor can request. The repository port and payment gateway port describe what the use case requires from infrastructure.

| Component | Responsibility | Independent Of |
| --- | --- | --- |
| `CreateOrderUseCase` | Accepts command and returns creation result | HTTP, SQL, payment SDK |
| `OrderRepository` | Finds orders by idempotency key and saves state | Specific ORM or schema |
| `PaymentGateway` | Requests authorization for an amount using an idempotency key | Specific HTTP client or provider SDK |
| HTTP controller | Maps request/response and calls input port | How the gateway stores data |
| Repository adapter | Maps domain objects to the database | Business policies |
| Payment adapter | Translates payment requests into the provider's protocol | Entities or ORM |

```mermaid
sequenceDiagram
    participant C as HTTP Controller
    participant U as CreateOrderUseCase
    participant R as OrderRepository
    participant P as PaymentGateway
    C->>U: execute(command)
    U->>R: findByIdempotencyKey(key)
    alt Order does not exist yet
        U->>R: save(PENDING_PAYMENT)
    end
    alt Order still PENDING_PAYMENT
        U->>P: authorize(amount, key)
        P-->>U: APPROVED or DECLINED
        U->>R: save(PAID or PAYMENT_REJECTED)
    end
    U-->>C: CreateOrderResult
```

The idempotency key is generated on the client or inbound adapter and stays unchanged across all retries of the same order creation request. It is not the order ID; the repository guarantees one key maps to only one order. You should also store a fingerprint of the normalized payload: if the client resends the same key with a different customer, line items, or amount, the adapter must reject the conflict instead of mistakenly returning the previous request's result.

## 2. Create the Domain Model and Data Types

The domain holds the order invariants. This example requires an order to have at least one line item, positive quantities and unit prices, and all lines using the same currency.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record Money(BigDecimal amount, String currency) {
    Money {
        Objects.requireNonNull(amount);
        if (amount.signum() < 0) throw new IllegalArgumentException("Invalid amount");
        if (currency == null || currency.isBlank()) {
            throw new IllegalArgumentException("Missing currency");
        }
    }

    Money plus(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Cannot add different currencies");
        }
        return new Money(amount.add(other.amount()), currency);
    }

    Money times(int quantity) {
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }
}

record OrderLine(String sku, int quantity, Money unitPrice) {
    OrderLine {
        if (sku == null || sku.isBlank()) throw new IllegalArgumentException("Missing SKU");
        if (quantity <= 0) throw new IllegalArgumentException("Quantity must be greater than 0");
        Objects.requireNonNull(unitPrice);
        if (unitPrice.amount().signum() <= 0) {
            throw new IllegalArgumentException("Unit price must be greater than 0");
        }
    }

    Money subtotal() { return unitPrice.times(quantity); }
}

enum OrderStatus { PENDING_PAYMENT, PAID, PAYMENT_REJECTED }

final class Order {
    private final UUID id;
    private final String customerId;
    private final List<OrderLine> lines;
    private final Money total;
    private final OrderStatus status;
    private final String paymentReference;
    private final String rejectionReason;

    private Order(UUID id, String customerId, List<OrderLine> lines, Money total,
                  OrderStatus status, String paymentReference, String rejectionReason) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.total = total;
        this.status = status;
        this.paymentReference = paymentReference;
        this.rejectionReason = rejectionReason;
    }

    static Order pending(String customerId, List<OrderLine> lines) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Missing customer");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Order must have at least one line");
        }
        String currency = lines.get(0).unitPrice().currency();
        Money total = new Money(BigDecimal.ZERO, currency);
        for (OrderLine line : lines) {
            if (!currency.equals(line.unitPrice().currency())) {
                throw new IllegalArgumentException("Order lines must use the same currency");
            }
            total = total.plus(line.subtotal());
        }
        return new Order(UUID.randomUUID(), customerId, lines, total,
            OrderStatus.PENDING_PAYMENT, null, null);
    }

    Order paid(String reference) {
        requirePending();
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("Missing payment reference");
        }
        return new Order(id, customerId, lines, total,
            OrderStatus.PAID, reference, null);
    }

    Order paymentRejected(String reason) {
        requirePending();
        return new Order(id, customerId, lines, total,
            OrderStatus.PAYMENT_REJECTED, null, reason);
    }

    private void requirePending() {
        if (status != OrderStatus.PENDING_PAYMENT) {
            throw new IllegalStateException("Order is no longer pending payment");
        }
    }

    UUID id() { return id; }
    String customerId() { return customerId; }
    List<OrderLine> lines() { return lines; }
    Money total() { return total; }
    OrderStatus status() { return status; }
    String paymentReference() { return paymentReference; }
    String rejectionReason() { return rejectionReason; }
}
```

State transitions return a new object to avoid mutating an in-memory object when writing the final state fails. In a real application, the domain may use normalized rejection codes rather than storing raw messages from the payment provider.

## 3. Declare Input Port and Output Ports

The command is input data for the use case, not an HTTP request. Adapters can map JSON, CLI, or messages into the same command.

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;

record CreateOrderLine(String sku, int quantity, Money unitPrice) {}
record CreateOrderCommand(
    String customerId,
    List<CreateOrderLine> lines,
    String idempotencyKey
) {
    CreateOrderCommand {
        lines = lines == null ? List.of() : List.copyOf(lines);
    }
}

record CreateOrderResult(
    UUID orderId,
    OrderStatus status,
    Money total,
    String paymentReference
) {}

interface CreateOrderUseCase {
    CreateOrderResult execute(CreateOrderCommand command);
}

interface OrderRepository {
    Optional<Order> findByIdempotencyKey(String key);
    void save(String idempotencyKey, Order order);
}

enum PaymentDecision { APPROVED, DECLINED }
record PaymentRequest(UUID orderId, String customerId, Money amount, String idempotencyKey) {}
record PaymentAuthorization(PaymentDecision decision, String reference, String reason) {}

interface PaymentGateway {
    PaymentAuthorization authorize(PaymentRequest request);
}
```

`OrderRepository` and `PaymentGateway` are output ports: they belong to the contract the application needs. Their implementations reside in the adapter layer. Here, the payment gateway performs authorization; capture or settlement may be a separate step depending on business rules and the provider's contract.

## 4. Write the Order Creation Orchestration Use Case

The use case saves the order in pending state before calling the payment gateway. Once the gateway returns a deterministic result, the use case persists the final state. If the gateway call times out or the connection drops, the order stays in `PENDING_PAYMENT`; retries continue using the same idempotency key.

```java
final class CreateOrderService implements CreateOrderUseCase {
    private final OrderRepository orders;
    private final PaymentGateway payments;

    CreateOrderService(OrderRepository orders, PaymentGateway payments) {
        this.orders = orders;
        this.payments = payments;
    }

    @Override
    public CreateOrderResult execute(CreateOrderCommand command) {
        if (command.idempotencyKey() == null || command.idempotencyKey().isBlank()) {
            throw new IllegalArgumentException("Missing idempotency key");
        }

        Order order = orders.findByIdempotencyKey(command.idempotencyKey())
            .orElseGet(() -> {
                List<OrderLine> lines = command.lines().stream()
                    .map(line -> new OrderLine(line.sku(), line.quantity(), line.unitPrice()))
                    .toList();
                Order pending = Order.pending(command.customerId(), lines);
                orders.save(command.idempotencyKey(), pending);
                return pending;
            });

        if (order.status() == OrderStatus.PENDING_PAYMENT) {
            PaymentAuthorization authorization = payments.authorize(
                new PaymentRequest(order.id(), order.customerId(), order.total(),
                    command.idempotencyKey())
            );

            Order completed = authorization.decision() == PaymentDecision.APPROVED
                ? order.paid(authorization.reference())
                : order.paymentRejected(authorization.reason());

            orders.save(command.idempotencyKey(), completed);
            order = completed;
        }

        return new CreateOrderResult(
            order.id(), order.status(), order.total(), order.paymentReference()
        );
    }
}
```

If the order is already `PAID` or `PAYMENT_REJECTED`, retrying with the same key returns the saved result without calling the gateway again. If the order is still `PENDING_PAYMENT`, the use case calls the gateway again with the same key. The gateway must support idempotency or look up results by key to avoid duplicate authorizations.

## 5. Implement Adapters and Composition Root

The repository adapter maps domain objects to database records. The order table should have a unique constraint on `idempotency_key`; creation must handle concurrent conflicts by reloading the record created by the other request.

```java
final class SqlOrderRepository implements OrderRepository {
    private final OrderDao dao;

    SqlOrderRepository(OrderDao dao) { this.dao = dao; }

    public Optional<Order> findByIdempotencyKey(String key) {
        return dao.findByIdempotencyKey(key).map(OrderMapper::toDomain);
    }

    public void save(String key, Order order) {
        dao.insertOrUpdate(key, OrderMapper.toRow(order));
    }
}
```

The payment adapter translates the application contract to the provider's SDK or HTTP API:

```java
final class HttpPaymentGateway implements PaymentGateway {
    private final PaymentProviderClient client;

    HttpPaymentGateway(PaymentProviderClient client) { this.client = client; }

    public PaymentAuthorization authorize(PaymentRequest request) {
        ProviderAuthorization response = client.authorize(
            request.orderId().toString(),
            request.amount().amount(),
            request.amount().currency(),
            request.idempotencyKey()
        );
        return new PaymentAuthorization(
            response.approved() ? PaymentDecision.APPROVED : PaymentDecision.DECLINED,
            response.reference(),
            response.reasonCode()
        );
    }
}
```

The composition root instantiates implementations and wires them to the use case:

```java
CreateOrderUseCase createOrder = new CreateOrderService(
    new SqlOrderRepository(orderDao),
    new HttpPaymentGateway(paymentProviderClient)
);
```

The HTTP controller only validates request structure, maps to `CreateOrderCommand`, calls `createOrder.execute(...)`, and maps `CreateOrderResult` to the response. Do not let the controller directly invoke the repository or payment client.

## 6. Test the Use Case with Fake Ports

Unit tests require no Spring, database, or network. A fake repository stores orders by idempotency key; a fake gateway lets tests configure outcomes and simulate timeouts.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class CreateOrderServiceTest {
    static class FakeOrders implements OrderRepository {
        final Map<String, Order> data = new HashMap<>();

        public Optional<Order> findByIdempotencyKey(String key) {
            return Optional.ofNullable(data.get(key));
        }

        public void save(String key, Order order) { data.put(key, order); }
    }

    static class FakePayments implements PaymentGateway {
        PaymentAuthorization response = new PaymentAuthorization(
            PaymentDecision.APPROVED, "auth-42", null
        );
        boolean timeoutFirstCall;
        int calls;
        final List<String> keys = new java.util.ArrayList<>();

        public PaymentAuthorization authorize(PaymentRequest request) {
            calls++;
            keys.add(request.idempotencyKey());
            if (timeoutFirstCall && calls == 1) throw new PaymentTimeout();
            return response;
        }
    }

    static class PaymentTimeout extends RuntimeException {}

    private CreateOrderCommand command(String key) {
        return new CreateOrderCommand(
            "customer-7",
            List.of(new CreateOrderLine(
                "BOOK-1", 2, new Money(new BigDecimal("50000"), "VND")
            )),
            key
        );
    }

    @Test
    void creates_order_and_saves_payment_authorization() {
        var orders = new FakeOrders();
        var payments = new FakePayments();
        var useCase = new CreateOrderService(orders, payments);

        var result = useCase.execute(command("request-100"));

        assertEquals(OrderStatus.PAID, result.status());
        assertEquals(new BigDecimal("100000"), result.total().amount());
        assertEquals("auth-42", result.paymentReference());
        assertEquals(1, payments.calls);
        assertEquals(OrderStatus.PAID,
            orders.findByIdempotencyKey("request-100").orElseThrow().status());
    }

    @Test
    void declined_payment_is_saved_and_returned_on_retry() {
        var orders = new FakeOrders();
        var payments = new FakePayments();
        payments.response = new PaymentAuthorization(
            PaymentDecision.DECLINED, null, "LIMIT_EXCEEDED"
        );
        var useCase = new CreateOrderService(orders, payments);

        var first = useCase.execute(command("request-101"));
        var second = useCase.execute(command("request-101"));

        assertEquals(OrderStatus.PAYMENT_REJECTED, first.status());
        assertEquals(first.orderId(), second.orderId());
        assertEquals(1, payments.calls);
    }

    @Test
    void timeout_keeps_order_pending_and_retry_reuses_same_key() {
        var orders = new FakeOrders();
        var payments = new FakePayments();
        payments.timeoutFirstCall = true;
        var useCase = new CreateOrderService(orders, payments);

        assertThrows(PaymentTimeout.class,
            () -> useCase.execute(command("request-102")));
        assertEquals(OrderStatus.PENDING_PAYMENT,
            orders.findByIdempotencyKey("request-102").orElseThrow().status());

        var result = useCase.execute(command("request-102"));

        assertEquals(OrderStatus.PAID, result.status());
        assertEquals(2, payments.calls);
        assertEquals(List.of("request-102", "request-102"), payments.keys);
    }
}
```

The three tests protect the core contracts: success persists the authorization code; decline is saved and retries do not call the gateway a second time; timeout leaves the order pending and retries reuse the key. Additional tests can cover commands missing a key, empty line lists, mixed currencies, repository failures before calling the gateway, and failures saving the final state.

## 7. Adapter Testing and Operational Scenarios

Unit tests do not prove SQL, transactions, or provider protocols work properly. Boundary tests are needed:

- **Repository integration test:** use a production-compatible database; verify unique constraints on the idempotency key, status mapping, totals, and reloading orders after a restart.
- **Payment adapter contract test:** verify request, currency, amount, idempotency key, approve/decline code mapping, and timeouts. Use a sandbox or mock server matching the provider's contract.
- **Composition test:** construct the real graph and confirm the controller invokes the right use case and adapters.
- **Recovery test:** simulate the gateway authorizing payment while the application stops before saving `PAID`; a retry must retrieve the same result without creating a new authorization.

Several operational rules must be decided before production:

1. **Uniqueness:** the database has a unique index on the idempotency key; concurrent requests with the same key must reload the same order.
2. **Unknown timeout outcomes:** never treat a timeout as a declined payment. Keep `PENDING_PAYMENT`, retry, or query status by key.
3. **Save failure after authorization:** the order remains pending in the database; a retry with the same key completes the update. Run a reconciliation job for orders stuck pending too long.
4. **Key retention window:** the gateway's idempotency key retention must cover the system's retry and reconciliation window.
5. **Security:** do not store or log card data/tokens; keep only the payment reference and necessary result codes.

Do not hold a database transaction open across a long network call. Save the pending state in a short transaction, call the gateway outside any transaction, and then save the outcome in another transaction. For more complex requirements, turn this processing into a workflow/saga with retries, timeouts, and compensating actions.

## 8. Completion Checklist

- Controller invokes the input port and knows nothing about the repository or payment SDK.
- Use case depends only on the `OrderRepository` and `PaymentGateway` ports.
- Domain validates line items, amounts, currencies, and valid states.
- Pending order is persisted before calling the gateway.
- All retries of the same request use the same idempotency key.
- Tests cover approve, decline, timeout/retry, and preventing duplicate authorization after a final outcome.
- Adapters are tested against an appropriate database and gateway contract.
- Unique constraints, pending order monitoring, and reconciliation procedures are in place.

The result of this practical exercise is an independently testable order creation use case, where the input port defines application capabilities, the repository port isolates storage, and the payment gateway port isolates the payment provider. The composition root wires concrete adapters, while pending state and idempotency handle failures between the database and payment service in a controlled manner.
