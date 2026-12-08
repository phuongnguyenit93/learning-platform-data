# Placing Behavior with Related Data to Maintain Valid State

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aiming to help learners organize software using layered architecture. In the **Business Layer** chapter, we examine how to place behavior together with the data it manages to protect the rules and valid states of the business domain.

## 1. Why must data and behavior stay together?

A business object typically holds data describing its current state along with the permitted actions that can change that state. For example, inventory for an item has an available quantity that can be reserved and a quantity already reserved for orders. Business rules require non-negative quantities and prohibit reserving more than what is available.

If data is exposed publicly for any class to modify directly, any caller can accidentally put the object into an invalid state. One class might deduct stock while forgetting to check availability; another class might increase the reserved count without reducing the available count. When rules live only in external services, every flow using the data must remember to execute the exact same steps in the exact same order.

Placing behavior with its related data means the object owning the state also provides the business operations to change that state. The object validates preconditions, applies the change, and preserves its invariants. Calling code requests a meaningful action such as `reserve(3)` rather than assigning fields directly like `available = available - 3` and `reserved = reserved + 3`.

This is one way to apply encapsulation in a domain model. The goal is not merely hiding fields, but ensuring every change passes through a behavior with business meaning.

## 2. Valid state and invariants

An **invariant** is a condition that must always remain true for an object or group of objects within a defined business scope. For the inventory example, we can choose the following invariants:

- Available quantity is non-negative.
- Reserved quantity is non-negative.
- Only a positive quantity not exceeding the available quantity can be reserved.
- Only a quantity already reserved can be released or shipped.

Suppose an SKU currently has 12 available units and 4 reserved units. Reserving 3 more units yields 9 available and 7 reserved. Releasing 2 units yields 11 available and 5 reserved. At every step, the object must uphold the chosen invariants.

| Action | Precondition | State Change |
|---|---|---|
| Reserve (`reserve`) | Quantity greater than 0 and not exceeding available quantity | Decrease available, increase reserved |
| Release (`release`) | Quantity greater than 0 and not exceeding reserved quantity | Decrease reserved, increase available |
| Ship (`ship`) | Quantity greater than 0 and not exceeding reserved quantity | Decrease reserved quantity |

These conditions are policies of the inventory domain. They must be protected in the business object regardless of whether the action is triggered from an ordering API, a background job, or an admin interface.

## 3. Object model retaining authority over state changes

The following Java example shows a `Stock` object encapsulating data and the behaviors that mutate that data:

```java
package com.example.inventory.domain;

public class Stock {
    private final String sku;
    private int available;
    private int reserved;

    public Stock(String sku, int initialAvailable) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (initialAvailable < 0) {
            throw new IllegalArgumentException("Initial stock cannot be negative");
        }

        this.sku = sku;
        this.available = initialAvailable;
        this.reserved = 0;
    }

    public void reserve(int quantity) {
        requirePositive(quantity);
        if (quantity > available) {
            throw new InsufficientStockException(sku, available, quantity);
        }

        available -= quantity;
        reserved += quantity;
    }

    public void release(int quantity) {
        requirePositive(quantity);
        if (quantity > reserved) {
            throw new QuantityNotReservedException(sku, reserved, quantity);
        }

        reserved -= quantity;
        available += quantity;
    }

    public void ship(int quantity) {
        requirePositive(quantity);
        if (quantity > reserved) {
            throw new QuantityNotReservedException(sku, reserved, quantity);
        }

        reserved -= quantity;
    }

    private void requirePositive(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }

    public String sku() {
        return sku;
    }

    public int available() {
        return available;
    }

    public int reserved() {
        return reserved;
    }
}
```

Domain exceptions such as `InsufficientStockException` and `QuantityNotReservedException` have their declarations omitted to keep focus on behavior. In real applications, they can carry the SKU, current available quantity, and requested quantity so the application or presentation layer can translate them into an appropriate outcome.

Several points are worth noting:

- State fields are `private`; external code cannot arbitrarily assign `available` or `reserved`.
- The constructor establishes a valid initial state.
- `reserve`, `release`, and `ship` express business actions instead of exposing arithmetic operations.
- Each method checks preconditions before mutating fields. If a condition fails, the method throws an error and performs no partial mutation.
- Getters only provide necessary information; they do not grant authority to mutate state.

With this design, a caller cannot decrease `available` while forgetting to increase `reserved`. The consistency rule between the two fields is maintained inside the very object that manages them.

## 4. Coordinating with the application layer and data access layer

Placing behavior in the domain does not mean domain objects query the database or call HTTP APIs themselves. The application layer remains responsible for orchestrating the use case: loading the object, asking the object to perform behavior, and saving the result through a persistence contract.

For example, the reserve-stock use case can be written as follows:

```java
package com.example.inventory.application;

import com.example.inventory.domain.Stock;
import com.example.inventory.domain.StockRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReserveStockService {
    private final StockRepository stocks;

    public ReserveStockService(StockRepository stocks) {
        this.stocks = stocks;
    }

    @Transactional
    public void handle(ReserveStockCommand command) {
        Stock stock = stocks.findBySku(command.sku())
            .orElseThrow(() -> new StockNotFoundException(command.sku()));

        stock.reserve(command.quantity());
        stocks.save(stock);
    }
}
```

`StockRepository` is the stock access contract. Depending on how the architecture is organized, the contract may be placed in the Domain or Application package; an adapter in the infrastructure layer implements that contract using JPA, SQL, or another storage technology. The application service does not compute the available quantity itself. It orchestrates loading the object, calling `reserve`, and saving the change within a transaction.

Overall flow:

```mermaid
flowchart TD
    H[HTTP Controller or other actor] --> A[ReserveStockService]
    A --> R[StockRepository port]
    R --> P[Stock aggregate]
    P --> V{Conditions met to reserve?}
    V -->|Yes| C[Update state inside object]
    V -->|No| E[Return business error]
    C --> S[Save via repository adapter]
    S --> DB[(Database)]
```

In this diagram, `Stock` decides whether the reservation action is valid based on current domain state. The application service determines when to invoke that action and coordinates persistence. The repository adapter handles mapping and communicating with the database.

## 5. From object encapsulation to Aggregate

When a rule spans multiple objects, you need to identify which group of data must change consistently together. In domain design, an **aggregate** is a cluster of objects managed through a single entry point called the **aggregate root**. The aggregate root protects invariants belonging to that cluster's scope and controls how external code requests changes.

The inventory example above can be modeled as a `Stock` aggregate with SKU, available quantity, and reserved quantity. External code loads the aggregate via the repository and asks the root to perform behaviors. If the model later adds allocation records by warehouse or batch, you must decide whether they must reside in the same aggregate to enforce an immediate invariant or can be coordinated via another process.

Do not put all data related to a business area into one giant aggregate. Large aggregates increase lock scope, the amount of data loaded, and contention when multiple users update concurrently. Group only the data that must be controlled consistently within the same transaction boundary; other parts can be linked by ID and coordinated through application services or domain events.

A rule involving a single object usually fits a method on that entity or value object. A rule coordinating multiple domain concepts that does not naturally belong to one entity can be placed in a domain service or domain policy. There is no need to force every behavior into an aggregate root if doing so makes the model harder to understand.

## 6. When to use a Value Object or Domain Service?

Placing behavior with related data does not mean all data must become an entity with an ID and independent lifecycle.

A **Value Object** represents a value defined by its content and is usually immutable. For example, `Money` can hold an amount and currency while providing addition or comparison with currency checking. Putting behavior on value objects avoids arbitrary monetary calculations scattered across services.

```java
public record Money(long minorUnits, Currency currency) {
    public Money {
        if (currency == null) {
            throw new IllegalArgumentException("Currency is required");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(minorUnits + other.minorUnits(), currency);
    }
}
```

This example uses the smallest currency unit (such as cents) to avoid floating-point inaccuracies. A real application needs to specify rounding and currency unit representation according to business requirements.

A **Domain Service** suits a business decision with domain meaning that does not naturally belong to a single entity or value object. For instance, a policy allocating an order across multiple warehouses may need to compare fulfillment capacity across several warehouses. This service should accept the required domain concepts and return a domain decision or result. Loading data and coordinating repositories usually remain the application layer's job.

## 7. Why are getter-and-setter-only models error-prone?

A data-only model, often called an *anemic domain model*, can fit some simple CRUD-oriented applications. However, when there are many state rules, it tends to make external services the only places that know how to mutate data safely.

For example, a `Stock` that only exposes `getAvailable()`, `setAvailable(...)`, `getReserved()`, and `setReserved(...)` forces every service to remember to decrement one field, increment the other, verify a positive quantity, and prevent over-reservation. One flow forgetting a step can persist an invalid state. When a rule changes, you must find and update every place modifying those fields.

A behavioral model lets callers state their intent (`reserve`, `release`, `ship`) and lets the object enforce the preconditions itself. Still, not every setter is wrong and not every data class needs many methods. DTOs used to transfer data across HTTP, messaging, or query boundaries may contain only data. What should be avoided is treating a DTO or persistence entity as a domain model that can be mutated arbitrarily across multiple layers.

## 8. Protecting state under concurrent requests

Domain methods protect invariants within a single execution on an object. Yet in a multi-user application, two transactions can read the same stale stock count at the same time. If both see sufficient stock, both might reserve stock and push the total reserved beyond actual inventory.

Therefore, encapsulation in the domain model must be paired with consistency mechanisms in the persistence layer. Common options include:

- **Optimistic locking:** uses a version (`@Version` in JPA) to detect whether another transaction updated the same record earlier. Conflicting transactions must be retried or return an appropriate result.
- **Pessimistic locking:** locks the record for the duration of the transaction to restrict concurrent updates, at the cost of higher wait times and lock contention risk.
- **Conditional database updates:** uses atomic statements—for example, decrementing quantity only if `available >= quantity`—and checking the number of updated rows.

Which option to choose depends on contention levels, performance requirements, and database capabilities. Transactions and locks protect consistency across transactions; they do not replace business rules in the model. Conversely, having a `reserve` method in Java alone cannot solve multiple processes updating the same data simultaneously.

## 9. Testing behavior and invariants

Because rules live with data, domain objects can be tested directly without booting Spring or connecting to a database.

```java
class StockTest {
    @Test
    void reserveMovesQuantityFromAvailableToReserved() {
        Stock stock = new Stock("SKU-1", 12);

        stock.reserve(3);

        assertEquals(9, stock.available());
        assertEquals(3, stock.reserved());
    }

    @Test
    void cannotReserveMoreThanAvailable() {
        Stock stock = new Stock("SKU-1", 2);

        assertThrows(InsufficientStockException.class,
            () -> stock.reserve(3));

        assertEquals(2, stock.available());
        assertEquals(0, stock.reserved());
    }

    @Test
    void releaseReturnsReservedQuantityToAvailable() {
        Stock stock = new Stock("SKU-1", 10);
        stock.reserve(4);

        stock.release(2);

        assertEquals(8, stock.available());
        assertEquals(2, stock.reserved());
    }
}
```

These tests verify both valid outcomes and that the object does not mutate state when an action is rejected. In addition, you should have:

- Application service tests to verify the use case loads the right aggregate, invokes behavior, and saves when appropriate.
- Repository integration tests to verify data is mapped, saved, and read back properly.
- Concurrency integration tests if the business has update contention risks, to verify optimistic locking, locks, or conditional updates behave as expected.

## 10. How to decide where to place behavior

When adding a rule or data-mutating operation, ask yourself:

1. Which pieces of data must change together to maintain an invariant?
2. Which object or aggregate has enough information and semantics to decide whether the operation is valid?
3. Can we provide a method expressing business intent instead of letting callers modify individual fields?
4. Is the rule protected when the same action is invoked from multiple different use cases?
5. If the rule involves multiple aggregates or external data, does it need a domain service, application orchestration, or an asynchronous workflow?
6. What transaction and concurrency-control mechanisms are needed to protect persisted data?

Do not cram everything into one massive object merely to claim that data and behavior always stay together. Good boundaries clarify who owns state, who has authority to change it, and which invariants must hold in each transaction.

## 11. Takeaways

Placing behavior with related data helps a business object control how its state changes. Instead of letting multiple services read and then mutate public fields, provide meaningful actions like `reserve`, `release`, or `ship` that validate preconditions and update state in one place. Use aggregates to protect invariants that must stay consistent together, value objects for value-based concepts, and domain services for decisions that do not naturally belong to a single object. The application layer still orchestrates use cases, and the infrastructure layer still persists data; transactions and concurrency controls protect consistency when multiple requests update together. The degree of encapsulation and aggregate boundaries should match the real rules of the system.
