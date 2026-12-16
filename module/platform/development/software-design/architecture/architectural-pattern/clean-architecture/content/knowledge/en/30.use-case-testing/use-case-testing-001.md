# Testing Use Cases Through the Input Port and Business Results

## Objectives

After this lesson, learners can:

- Invoke a use case through its **input port** instead of depending on a concrete implementation class.
- Verify business results and critical side effects through output ports.
- Use fakes and deterministic time/ID data to keep tests fast and stable.
- Prove that rejection branches do not cause unintended data writes.
- Distinguish use-case unit tests from adapter integration tests.

## 1. Testing the Contract That Callers Actually Use

The input port is the contract called by inbound adapters. Tests should hold a reference of that interface type to verify public behavior:

~~~java
public interface PlaceOrderInputPort {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
~~~

The use case implements the input port; controllers, CLIs, or message handlers all call the same contract. Unit tests do not need to create HTTP requests, a Spring context, or a database to verify order placement policies.

A good test answers three questions:

1. Given this input, **which business result** does the caller receive?
2. Did the use case call the required output ports with the right data?
3. When rejecting, does the use case avoid unnecessary side effects?

## 2. Order Placement Use Case Example

Assume an illustrative policy: the customer and product must have IDs; the quantity must be positive; an order is created only when stock is sufficient. The use case reads stock through a port and saves the order through a repository port.

~~~java
// application/PlaceOrderCommand.java
package example.application;

public record PlaceOrderCommand(
    String customerId, String productId, int quantity
) {}
~~~

~~~java
// application/PlaceOrderResult.java
package example.application;

public sealed interface PlaceOrderResult
    permits PlaceOrderResult.Placed, PlaceOrderResult.Rejected {
    record Placed(String orderId) implements PlaceOrderResult {}
    record Rejected(Reason reason) implements PlaceOrderResult {}

    enum Reason {
        INVALID_CUSTOMER,
        INVALID_PRODUCT,
        INVALID_QUANTITY,
        OUT_OF_STOCK
    }
}
~~~

~~~java
// application/StockReader.java
package example.application;

public interface StockReader {
    boolean hasAvailable(String productId, int quantity);
}
~~~

~~~java
// application/OrderRepository.java
package example.application;

public interface OrderRepository {
    void save(Order order);
}
~~~

~~~java
// application/Order.java
package example.application;

import java.time.Instant;

public record Order(
    String id, String customerId, String productId,
    int quantity, Instant placedAt
) {}
~~~

~~~java
// application/OrderIdSource.java
package example.application;

public interface OrderIdSource {
    String nextId();
}
~~~

~~~java
// application/PlaceOrderUseCase.java
package example.application;

import java.time.Clock;
import java.util.Objects;

public final class PlaceOrderUseCase implements PlaceOrderInputPort {
    private final StockReader stock;
    private final OrderRepository orders;
    private final OrderIdSource ids;
    private final Clock clock;

    public PlaceOrderUseCase(
        StockReader stock, OrderRepository orders,
        OrderIdSource ids, Clock clock
    ) {
        this.stock = Objects.requireNonNull(stock);
        this.orders = Objects.requireNonNull(orders);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        if (command.customerId() == null || command.customerId().isBlank()) {
            return new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.INVALID_CUSTOMER);
        }
        if (command.productId() == null || command.productId().isBlank()) {
            return new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.INVALID_PRODUCT);
        }
        if (command.quantity() <= 0) {
            return new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.INVALID_QUANTITY);
        }
        if (!stock.hasAvailable(command.productId(), command.quantity())) {
            return new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.OUT_OF_STOCK);
        }

        var order = new Order(
            ids.nextId(), command.customerId(), command.productId(),
            command.quantity(), clock.instant()
        );
        orders.save(order);
        return new PlaceOrderResult.Placed(order.id());
    }
}
~~~

The types above belong to the application layer and use plain Java. This example focuses on how to test the input port; a real system needs to handle inventory contention with an atomic reserve or conditional update operation rather than reading `hasAvailable` first and saving the order afterward.

## 3. Using Fakes to Verify Results and Interactions

A fake is a small implementation of an output port built for testing. It stores state or counts calls so tests can observe the use case's external behavior.

~~~java
// src/test/java/example/application/PlaceOrderUseCaseTest.java
package example.application;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PlaceOrderUseCaseTest {
    static final class FakeStockReader implements StockReader {
        boolean available = true;
        int calls;
        String lastProductId;
        int lastQuantity;

        @Override
        public boolean hasAvailable(String productId, int quantity) {
            calls++;
            lastProductId = productId;
            lastQuantity = quantity;
            return available;
        }
    }

    static final class FakeOrderRepository implements OrderRepository {
        final List<Order> saved = new ArrayList<>();

        @Override
        public void save(Order order) {
            saved.add(order);
        }
    }

    private PlaceOrderInputPort newUseCase(
            FakeStockReader stock, FakeOrderRepository orders
    ) {
        return new PlaceOrderUseCase(
            stock, orders, () -> "order-42",
            Clock.fixed(
                Instant.parse("2026-12-10T10:00:00Z"),
                ZoneOffset.UTC
            )
        );
    }

    @Test
    void availableStockCreatesOrderAndReturnsItsId() {
        var stock = new FakeStockReader();
        var orders = new FakeOrderRepository();
        PlaceOrderInputPort input = newUseCase(stock, orders);

        var result = input.execute(
            new PlaceOrderCommand("customer-7", "book-3", 2)
        );

        assertEquals(
            new PlaceOrderResult.Placed("order-42"), result
        );
        assertEquals(1, stock.calls);
        assertEquals("book-3", stock.lastProductId);
        assertEquals(2, stock.lastQuantity);
        assertEquals(1, orders.saved.size());
        assertEquals("customer-7", orders.saved.get(0).customerId());
        assertEquals(
            Instant.parse("2026-12-10T10:00:00Z"),
            orders.saved.get(0).placedAt()
        );
    }

    @Test
    void outOfStockReturnsBusinessRejectionWithoutSaving() {
        var stock = new FakeStockReader();
        stock.available = false;
        var orders = new FakeOrderRepository();
        PlaceOrderInputPort input = newUseCase(stock, orders);

        var result = input.execute(
            new PlaceOrderCommand("customer-7", "book-3", 2)
        );

        assertEquals(
            new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.OUT_OF_STOCK
            ),
            result
        );
        assertTrue(orders.saved.isEmpty());
    }

    @Test
    void invalidQuantityDoesNotCallOutputPorts() {
        var stock = new FakeStockReader();
        var orders = new FakeOrderRepository();
        PlaceOrderInputPort input = newUseCase(stock, orders);

        var result = input.execute(
            new PlaceOrderCommand("customer-7", "book-3", 0)
        );

        assertEquals(
            new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.INVALID_QUANTITY
            ),
            result
        );
        assertEquals(0, stock.calls);
        assertTrue(orders.saved.isEmpty());
    }
}
~~~

`Clock.fixed` and a fake ID source keep tests independent of wall-clock time or random UUIDs. The tests hold a reference of type `PlaceOrderInputPort`, without calling private methods or inspecting internal fields of `PlaceOrderUseCase`. They observe the result and meaningful interactions with the ports.

## 4. Choosing Fakes, Mocks, and Assertions at the Right Level

| Tool | When appropriate | What to verify |
| --- | --- | --- |
| Fake | Need to simulate small state shared across multiple tests | Saved data, write counts, query results |
| Mock | Need to verify a specific interaction or rare failure | Port called/not called with important arguments |
| Stub | Only need to provide a fixed answer | Corresponding result branch |

There is no need to verify every getter or every internal call. Verify **the contract and important side effects**. If a test breaks solely because private methods were reorganized while behavior remained unchanged, the test is coupled too tightly to the implementation.

## 5. Testing Infrastructure Errors Differently from Business Rejections

`OUT_OF_STOCK` is an expected business outcome. If the repository throws a database error, the use case should not arbitrarily turn that error into `OUT_OF_STOCK` or `Rejected`.

~~~java
import java.time.Clock;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PlaceOrderInfrastructureFailureTest {
    @Test
    void repositoryFailureIsNotConvertedToBusinessRejection() {
        StockReader stock = (productId, quantity) -> true;
        OrderRepository failingRepository = order -> {
            throw new IllegalStateException("database unavailable");
        };
        PlaceOrderInputPort input = new PlaceOrderUseCase(
            stock, failingRepository, () -> "order-42",
            Clock.fixed(Instant.EPOCH, java.time.ZoneOffset.UTC)
        );

        assertThrows(
            IllegalStateException.class,
            () -> input.execute(
                new PlaceOrderCommand("customer-7", "book-3", 1)
            )
        );
    }
}
~~~

If the application defines its own technical error contract, test exceptions or results according to that contract. Never catch a generic `Exception` and pretend the operation succeeded.

## 6. Scope of Unit Tests vs. Integration Tests

Unit tests through the input port prove that the use case coordinates properly with fake output ports. They **do not** prove that:

- SQL mapping or database transactions work correctly;
- inventory is reserved atomically under concurrent requests;
- the controller maps requests, principals, and HTTP statuses properly;
- dependency injection registers the right implementations.

Keep those proofs in their respective tests:

| Test type | Scope |
| --- | --- |
| Use-case unit | Business result, port calls, no side effects on rejection |
| Repository integration | SQL, transactions, unique/optimistic locks |
| HTTP adapter | Request validation, actor mapping, response status/body |
| Composition-root test | Correct wiring of input ports with adapters |
| Concurrency test | Two commands competing for inventory do not oversell |

## 7. Use-Case Test Review Checklist

- [ ] Does the test instantiate the use case with dependencies passed via constructor?
- [ ] Is the variable declared with the input port type used by the inbound adapter?
- [ ] Is the business result compared explicitly rather than only checking non-null?
- [ ] Are important output ports faked/mocked and observed?
- [ ] Do rejection branches verify no unintended writes/side effects occur?
- [ ] Are clock, IDs, and input data deterministic?
- [ ] Are infrastructure errors kept separate from business rejections?
- [ ] Does the test run without Spring, an HTTP server, or a database when not testing adapters?
- [ ] Are there separate integration tests for transactions, concurrency, and wiring?

## Key Takeaways

**Testing a use case through its input port verifies the contract shared by all inbound adapters.** Tests focus on business results and meaningful output port interactions, using small fakes/mocks to stay fast and deterministic. Rejection branches must prove that no unauthorized side effects are produced.

Unit tests do not replace database, HTTP, or composition-root tests. Separating scopes properly allows failures to be pinpointed quickly and protects business policies without forcing tests to depend on frameworks.
