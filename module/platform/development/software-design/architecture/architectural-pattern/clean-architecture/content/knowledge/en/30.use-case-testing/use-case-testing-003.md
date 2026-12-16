# Covering Success Flows, Rejected Conditions, and Missing Data

## 1. Testing Use Cases Across Boundaries

A use case typically has three groups of outcomes that need to be tested independently:

1. **Success:** Input data is valid, business rules allow the action, and output ports receive the right write requests.
2. **Rejected:** The data exists, but its state or business conditions forbid the action.
3. **Not found:** Required data does not exist in the system; the use case returns the appropriate error and produces no side effects.

The running example in this lesson is an order cancellation use case. Orders in `CREATED` or `CONFIRMED` status can be cancelled; orders already `SHIPPED` cannot be cancelled; an order ID absent from the repository must return `OrderNotFound`.

Use-case tests should invoke the **input port** just like a real caller and replace **output ports** with fakes or mocks. Tests do not need to start an HTTP server, Spring context, database, or message broker to verify business policy.

This lesson belongs to the **Use Case Testing** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module focuses on separating business policy from UI, database, and frameworks under the Dependency Rule; learners design entities, use cases, boundaries, adapters, the composition root, and dependency tests so systems remain easy to change.

After this lesson, you can design tests for success flows, rejected conditions, and missing data; choose suitable fakes/mocks; verify results and side effects across boundaries; and recognize when integration tests are required.

## 2. Identifying Behavior to Protect

| Scenario | Input / state | Expected result | Side effect |
| --- | --- | --- | --- |
| Successful cancellation | Order exists, status `CONFIRMED` | Returns `CANCELLED` result | Saves cancelled order exactly once |
| Rejected | Order exists, status `SHIPPED` | Throws `OrderCancellationRejected` | Saves no changes |
| Not found | Repository cannot find order ID | Throws `OrderNotFound` | Saves no changes |

These three scenarios are not interchangeable. `SHIPPED` represents real data where the action violates a rule; `OrderNotFound` means there is no subject to apply the rule to. Do not collapse all errors into a single generic exception or return a false success.

A good test describes what callers observe: the return value, errors specified by the contract, and meaningful calls across output ports. It does not need to inspect private methods, internal helper call ordering, or class internals outside the contract.

## 3. Designing the Example with Clean Architecture

```mermaid
flowchart LR
    TEST["JUnit test / caller"]
    INPUT["CancelOrderInputPort"]
    UC["CancelOrderInteractor"]
    REPO["OrderRepository output port"]
    FAKE["Fake / Mockito"]
    TEST --> INPUT --> UC --> REPO
    REPO -. test double .-> FAKE
```

| Component | Layer | Role |
| --- | --- | --- |
| `CancelOrderInputPort` | Application | Contract used by callers |
| `CancelOrderInteractor` | Application | Orchestrates the use case |
| `OrderRepository` | Application output port | Contract for reading/writing orders |
| `Order.cancel()` | Domain | Decides which statuses can be cancelled |
| Fake/mock repository | Test | Replaces persistence adapter in unit tests |

### 3.1. Domain Model and Rules

```java
// example/domain/OrderId.java
package example.domain;

public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
    }
}
```

```java
// example/domain/OrderStatus.java
package example.domain;

public enum OrderStatus {
    CREATED, CONFIRMED, SHIPPED, CANCELLED
}
```

```java
// example/domain/OrderCancellationRejected.java
package example.domain;

public final class OrderCancellationRejected extends RuntimeException {
    public OrderCancellationRejected(OrderStatus currentStatus) {
        super("Cannot cancel order in status " + currentStatus);
    }
}
```

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(OrderId id, OrderStatus status) {
    public Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(status, "status");
    }

    public Order cancel() {
        if (status != OrderStatus.CREATED
                && status != OrderStatus.CONFIRMED) {
            throw new OrderCancellationRejected(status);
        }
        return new Order(id, OrderStatus.CANCELLED);
    }
}
```

The domain owns state transition rules because they are business invariants. `Order.cancel()` returns a new object; if cancellation is disallowed, it throws a domain error and leaves the original object unchanged.

### 3.2. Application Ports and Interactor

```java
// example/application/CancelOrderCommand.java
package example.application;

import example.domain.OrderId;
import java.util.Objects;

public record CancelOrderCommand(OrderId orderId) {
    public CancelOrderCommand {
        Objects.requireNonNull(orderId, "orderId");
    }
}
```

```java
// example/application/CancelOrderResult.java
package example.application;

import example.domain.OrderId;
import example.domain.OrderStatus;

public record CancelOrderResult(OrderId orderId, OrderStatus status) {}
```

```java
// example/application/OrderRepository.java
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
// example/application/CancelOrderInputPort.java
package example.application;

public interface CancelOrderInputPort {
    CancelOrderResult execute(CancelOrderCommand command);
}
```

```java
// example/application/OrderNotFound.java
package example.application;

import example.domain.OrderId;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound(OrderId id) {
        super("Order not found: " + id.value());
    }
}
```

```java
// example/application/CancelOrderInteractor.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class CancelOrderInteractor implements CancelOrderInputPort {
    private final OrderRepository orders;

    public CancelOrderInteractor(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public CancelOrderResult execute(CancelOrderCommand command) {
        Objects.requireNonNull(command, "command");

        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));
        Order cancelled = order.cancel();
        orders.save(cancelled);

        return new CancelOrderResult(cancelled.id(), cancelled.status());
    }
}
```

The use case depends on `OrderRepository` defined by the application. A JDBC/JPA adapter implements this interface in production; tests can supply a fake or mock without changing the interactor.

## 4. Fake Repository for Behavior Testing

A **fake** is a simple implementation that behaves realistically enough for tests, typically storing data in memory. Fakes are useful when you want to verify before/after state and multiple interactions without setting up extensive stubbing.

```java
// test/example/application/FakeOrderRepository.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();
    private int saveCalls;

    void add(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Order order) {
        saveCalls++;
        data.put(order.id(), order);
    }

    int saveCalls() {
        return saveCalls;
    }

    Optional<Order> stored(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

The fake implements only the contract needed by the use case. It does not simulate SQL, transaction isolation, indexes, or concurrency; those properties belong to persistence adapter integration tests.

## 5. Three Core Unit Tests with JUnit 5

```java
// test/example/application/CancelOrderInteractorTest.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import example.domain.OrderStatus;
import example.domain.OrderCancellationRejected;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CancelOrderInteractorTest {
    @Test
    void cancelsConfirmedOrderAndPersistsNewState() {
        var id = new OrderId("O-100");
        var repository = new FakeOrderRepository();
        repository.add(new Order(id, OrderStatus.CONFIRMED));
        CancelOrderInputPort useCase =
                new CancelOrderInteractor(repository);

        CancelOrderResult result =
                useCase.execute(new CancelOrderCommand(id));

        assertEquals(id, result.orderId());
        assertEquals(OrderStatus.CANCELLED, result.status());
        assertEquals(
                OrderStatus.CANCELLED,
                repository.stored(id).orElseThrow().status());
        assertEquals(1, repository.saveCalls());
    }

    @Test
    void rejectsShippedOrderWithoutSaving() {
        var id = new OrderId("O-200");
        var repository = new FakeOrderRepository();
        repository.add(new Order(id, OrderStatus.SHIPPED));
        CancelOrderInputPort useCase =
                new CancelOrderInteractor(repository);

        assertThrows(
                OrderCancellationRejected.class,
                () -> useCase.execute(new CancelOrderCommand(id)));

        assertEquals(
                OrderStatus.SHIPPED,
                repository.stored(id).orElseThrow().status());
        assertEquals(0, repository.saveCalls());
    }

    @Test
    void reportsMissingOrderWithoutSaving() {
        var id = new OrderId("O-404");
        var repository = new FakeOrderRepository();
        CancelOrderInputPort useCase =
                new CancelOrderInteractor(repository);

        assertThrows(
                OrderNotFound.class,
                () -> useCase.execute(new CancelOrderCommand(id)));

        assertTrue(repository.stored(id).isEmpty());
        assertEquals(0, repository.saveCalls());
    }
}
```

These three tests confirm the three outcomes at the use-case level:

- Success: the caller receives a `CANCELLED` result, the repository holds the new state, and `save` is called once.
- Rejected: the domain exception propagates out, the previous state remains untouched, and no save occurs.
- Not found: the application exception propagates out, no new data is created, and no save occurs.

Assertions on `saveCalls` verify a meaningful side effect on the output port. They do not depend on private methods or internal helper call order.

## 6. When Should You Use a Mock?

A **mock** fits when what needs verification is a specific interaction with a boundary: for example, the use case must read the repository but must never call `save` if the domain rejects. Mocks are also helpful when an output port takes many parameters or produces side effects that are hard to simulate with a fake.

```java
// test/example/application/CancelOrderBoundaryTest.java — JUnit 5 + Mockito
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import example.domain.OrderStatus;
import example.domain.OrderCancellationRejected;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class CancelOrderBoundaryTest {
    @Mock
    OrderRepository orders;

    @Test
    void rejectedOrderNeverCrossesSaveBoundary() {
        var id = new OrderId("O-300");
        when(orders.findById(id))
                .thenReturn(Optional.of(new Order(id, OrderStatus.SHIPPED)));
        CancelOrderInputPort useCase = new CancelOrderInteractor(orders);

        assertThrows(
                OrderCancellationRejected.class,
                () -> useCase.execute(new CancelOrderCommand(id)));

        verify(orders).findById(id);
        verify(orders, never()).save(any(Order.class));
    }
}
```

This test verifies the critical condition at the output boundary: the use case reads the order, the domain rejects, and no write command is issued. It complements fake-based tests; there is no need to mock every dependency.

### 6.1. How Do Fakes and Mocks Differ?

| Test double | Characteristics | When to use |
| --- | --- | --- |
| Fake | Simple working implementation that stores/returns data | Need to inspect before/after state or multiple operations |
| Mock | Configured responses and call verification | Need to verify a specific boundary interaction |
| Stub | Returns prebuilt data without verifying interactions | Need to steer an input branch |
| Spy | Wraps a real object and tracks certain calls | Only when behavior cannot be observed via normal assertions |

Do not mock `Order` or call `Order.cancel()` directly as a substitute for testing the use case. The goal is to test the flow from the input port through the interactor to the output port and the outcome received by the caller. Domain rules should still have their own unit tests if the logic is complex.

## 7. Checking Branches That Tests Often Miss

Beyond the three basic tests, consider:

- `CREATED` orders can also be cancelled if policy allows.
- `CANCELLED` orders cannot be cancelled again unless the domain treats the operation as idempotent.
- Null `command` or `orderId` is rejected immediately at the constructor boundary.
- The repository returns the right order ID and status per the contract.
- When `save` throws a persistence error, the use case does not return a success result.
- If the use case emits a domain event or outbox record, tests verify the event is appended only after domain rules permit it and within the required unit of work.

There is no need to write tests for every combination of data. Pick representative cases for each decision branch, risky boundaries, and rules with business consequences.

### 7.1. Parameterized Tests for Domain Rules

When multiple statuses are disallowed, JUnit 5 parameterized tests help avoid duplication:

```java
// test/example/domain/OrderCancellationTest.java
package example.domain;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import static org.junit.jupiter.api.Assertions.*;

class OrderCancellationTest {
    @ParameterizedTest
    @EnumSource(
            value = OrderStatus.class,
            names = {"SHIPPED", "CANCELLED"})
    void rejectsStatusesThatCannotBeCancelled(OrderStatus status) {
        var order = new Order(new OrderId("O-500"), status);

        assertThrows(OrderCancellationRejected.class, order::cancel);
        assertEquals(status, order.status());
    }
}
```

A parameterized test focuses only on domain rules. It does not replace use-case tests because it does not test `OrderNotFound`, the input port, or the repository boundary.

## 8. Unit Tests Do Not Replace Integration Tests

Unit tests using fakes/mocks answer the question: **does the use case orchestrate policy and call boundaries properly?** They do not prove that production adapters execute valid SQL or map data accurately.

For the persistence adapter, add integration tests using a test database to verify:

1. `findById` returns `Optional.empty()` when no row exists.
2. `save` updates the status and commits the transaction properly.
3. Constraint/connection errors are translated according to the defined contract.
4. Transactions roll back if writing fails.

For the inbound adapter/controller, verify:

1. Valid requests are mapped to commands and invoke the input port.
2. `OrderNotFound` errors map to HTTP 404 per the API contract.
3. Rejected business errors map to the documented status/error code.
4. No stack traces or database details leak to the client.

Do not boot the entire application for every unit test. Use integration tests at the exact boundaries that need verification; keep unit tests fast and isolated for rapid feedback when business rules change.

## 9. Common Mistakes When Testing Use Cases

| Practice | Problem | Improvement |
| --- | --- | --- |
| Testing only the happy path | Rejection/not-found branches break easily | Have at least one test per outcome category |
| Asserting only generic exceptions | May accidentally mask wrong errors or wrong layers | Assert the exact contract exception |
| Asserting message text instead of error type | Messages change easily due to wording edits | Prefer type, error code, and behavior |
| Mocking every object | Tests couple tightly to implementation and become hard to read | Use fakes for state, mocks for interactions requiring verification |
| Verifying every internal call | Minor refactors break tests | Verify only meaningful boundaries |
| Testing private methods directly | Fails to verify caller contract | Invoke via the input port |
| Using fakes instead of database integration tests | Fails to catch SQL/transaction bugs | Add adapter tests against a real database |
| Catching exceptions and returning default success | Hides business failures | Let contract errors propagate to inbound adapters |

## 10. Test Suite Design Checklist

1. Does the test invoke the use case through the input port?
2. Does each test cover one behavior with one clear failure reason?
3. Is there a happy-path test checking both result and persisted state?
4. Are rejected business conditions covered with the expected exception?
5. Is missing data covered with the expected application error?
6. Do failure branches verify no unintended side effects occur?
7. Do fakes/mocks replace output ports rather than domain rules?
8. Do assertions check contracts/behavior rather than internal helpers?
9. Do separate integration tests verify adapters, database, and transactions?
10. Are tests independent, with isolated data, yielding identical results across repeated runs?

## 11. Self-Check Exercises

**Exercise A — Success flow.** Given a `CONFIRMED` order, identify the minimum three assertions to prove the cancel order use case works properly.

*Hint:* The result has status `CANCELLED`, the repository stores the new status, and the `save` output port is called exactly once.

**Exercise B — Rejected condition.** A `SHIPPED` order exists. Why is this not `OrderNotFound`? Check which side effect must not occur.

*Hint:* The repository finds the order; the domain rejects the state transition; `save` is not called.

**Exercise C — Missing data.** The repository returns `Optional.empty()`. What should the use case return, and why must `save` not be called?

*Hint:* Throw `OrderNotFound`; there is no aggregate to modify.

**Exercise D — Choosing a test double.** You need to verify the post-save state and the number of `save` calls. Should you use a fake or a mock?

*Hint:* A fake repository with a map and counter makes state verification straightforward; a mock is suitable if you only need to verify a specific boundary call.

## 12. Key Takeaways

**A use-case test suite must protect both successful outcomes and business-meaningful failure branches.** Invoke through the input port, replace output ports with fakes/mocks, verify results or exceptions, and confirm proper side effects. Distinguish missing data from existing data that violates a rule.

Fakes help verify state with minimal implementation; mocks help verify intentional boundary interactions. Keep unit tests independent of frameworks and databases, then add integration tests for SQL, transactions, and HTTP mapping. That way, tests verify the use-case contract while allowing adapters to be swapped or internals to be refactored.
