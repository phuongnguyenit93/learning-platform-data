# The Role of Entities in Protecting Core Business Rules

## 1. Why Are Entities Important in Clean Architecture?

Suppose a sales system has the following rules:

> Each order may receive a discount of at most 20% of the item subtotal. An empty order cannot be confirmed. A confirmed order cannot have its line items or discount amount modified.

Initially, the system only had a REST API. Developers checked these conditions directly in the controller before writing to the database. Later, the business added a point-of-sale application and a batch job for importing partner orders. If the two new entry points do not repeat every check identically, the system could persist orders that violate policy: a 35% discount, confirming an empty order, or modifying a finalized order.

This is the problem that **Clean Architecture entities** help solve: **protecting core business rules in a place that every business workflow must go through**, regardless of whether data arrives from HTTP, CLI, a batch job, an ORM, or an external system.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE` module, Clean Architecture is used to separate business policy from the UI, database, and framework according to the **Dependency Rule**. The entity is a central part of this separation: use cases orchestrate work, adapters communicate with the outside world, and entities hold the model and decisions that belong to the essence of the business.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain how an entity protects **business invariants** and why it sits in the innermost policy ring of Clean Architecture.
2. Distinguish an entity/domain model from a database row, ORM entity, DTO, and use case.
3. Design an entity with behavior that prevents callers from arbitrarily creating or mutating invalid state.
4. Use an entity from multiple use cases without making the domain depend on frameworks, databases, or controllers.
5. Test valid cases, boundary cases, and state transitions; understand the limits of entity testing regarding concurrency and transactions.

## 2. What Is an Entity in Clean Architecture?

At the architectural level, **Entities** contain the **business rules with the broadest scope and significance in the system**, often called *enterprise business rules*. They should continue to hold true even if you replace an application, user interface, storage technology, or framework.

An entity can combine **data** and **policy-enforcing behavior**, for example:

- `Order` knows its current status, its line items, and which rules allow confirmation.
- `Account` enforces the rule against spending beyond the available balance under the active account model.
- `Reservation` protects the state transitions of the reservation itself.
- `Invoice` protects how invoice amounts and issuance conditions belonging to invoicing business rules are calculated.

The key point is not the class name or the `entities` folder location. A data structure with only public fields that leaves controllers to compute every policy protects nothing. **An entity plays a protective role when creating, modifying, and using state are constrained by business rules.**

### 2.1. Clean Architecture Entity vs. DDD Entity

The two uses of the word "entity" overlap, but they should not be conflated mechanically:

| Perspective | Core Meaning |
| --- | --- |
| **Clean Architecture – Entities** | The ring containing core-level business policies; can be implemented as objects with methods, data structures paired with functions, or an appropriate domain model. |
| **Domain-Driven Design – Entity** | A business object with a **stable identity** over time, even when its attributes change. An `Order` with a unique order ID is one example. |
| **DDD – Value Object** | Identified by **value**, needing no separate identity; for example `Money`, `Address`, `DateRange`. Can contain validation rules for that value. |
| **DDD – Aggregate Root** | The entry point that protects invariants requiring consistency within an aggregate; internal objects are modified according to rules controlled by the root. |

In this lesson, `Order` is both a DDD entity with an identity and the place where many core Clean Architecture rules reside. However, **not every policy must live inside a single entity class**. For rules spanning multiple objects or not naturally belonging to any single object, a standalone **domain service** or **domain policy** may be more appropriate.

### 2.2. Entity Is Not Synonymous with ORM Entity

A class annotated with JPA's `@Entity` is a *persistence entity* in ORM terms; it describes how the framework maps data. That **does not prove** the class is protecting business rules.

```java
// Has ORM annotations, yet business rules may still be unprotected.
@Entity
public class OrderJpaEntity {
    @Id
    private String id;
    private long discountVnd;
    private String status;

    public void setDiscountVnd(long amount) {
        this.discountVnd = amount; // Allows any value.
    }
}
```

Because calls like `setDiscountVnd(999_999_999)` do not check limits or status, this class does not protect the discount policy. Depending on the project, a domain model may be shared with a persistence model if boundaries and dependencies remain controlled, but **a Clean Architecture design usually isolates ORM/driver types in adapters** so entities can compile and be tested without the framework.

## 3. Business Invariants: What an Entity Must Keep True

A **business invariant** is a condition that must always hold true for a valid state of the model across its designed observation points and state transitions. For our example order:

| Invariant | Valid Example | Example That Must Be Rejected |
| --- | --- | --- |
| Order ID is non-blank | `"ORD-101"` | `""`, `null` |
| Each line quantity is greater than 0 | 2 items | 0 or -1 |
| Unit price is non-negative | 0 VND for promotional items | -10,000 VND |
| Discount is non-negative and at most 20% of item subtotal | Subtotal 200,000 VND, discount 40,000 VND | Subtotal 200,000 VND, discount 40,001 VND |
| Can confirm only when the order has at least one line item | Order with items transitions to `CONFIRMED` | Confirming an empty order |
| Cannot modify line items/discount once confirmed | Viewing a confirmed order | Adding items to a `CONFIRMED` order |

Distinguish invariants from **rules of an application action**:

- "A confirmed order cannot have its line items modified" is a constraint of the order model, so it is protected in the domain.
- "On the website, the user must go through an address confirmation step before submitting the order confirmation command" is orchestration of the use case/UI; the domain only needs the business conditions actually relevant to order validity.
- "An API returns HTTP 409 when requesting to edit a finalized order" is **how the HTTP adapter represents the error**, not the policy itself.
- "Reading data via `SELECT ... FROM orders`" is a mechanism in the persistence adapter, not domain behavior.

### 3.1. Invariants Must Hold Across Every Update Path

If the web controller checks the discount amount but the order import job does not, that **is not a comprehensively protected invariant**. The entity should provide meaningful operations such as `applyDiscount`, `addLine`, and `confirm`, and reject invalid state transitions.

Conversely, do not force every kind of data into a single "all-knowing" entity. Bounded contexts such as sales, warehousing, and accounting may have different order models and policies. The scope of an invariant must be expressed clearly within the **business context it governs**.

## 4. Where Do Entities Sit in the Dependency Direction?

According to the **Dependency Rule**, source code in outer rings may depend on policies in inner rings, but an entity **never depends outward** on use cases, databases, HTTP controllers, ORMs, or DI containers.

```mermaid
flowchart TB
    subgraph Outer["Frameworks & Drivers / Interface Adapters"]
        Web["HTTP Controller"]
        SQL["OrderRepository SQL Adapter"]
        Bootstrap["Composition Root"]
    end
    subgraph App["Application / Use Cases"]
        Confirm["ConfirmOrder"]
        Port["OrderRepository (output port)"]
    end
    subgraph Domain["Entities / Domain"]
        Order["Order (invariants, transitions)"]
        Line["OrderLine (value object)"]
    end
    Web --> Confirm
    Confirm --> Port
    Confirm --> Order
    Order --> Line
    SQL -.->|"implements"| Port
    SQL -->|"restores"| Order
    Bootstrap -->|"wires"| Confirm
    Bootstrap -->|"wires"| SQL
```

In terms of **source code dependencies**:

```text
domain.Order                   -> Java core/domain types
application.ConfirmOrder      -> domain.Order + application.OrderRepository
adapter.jdbc.SqlOrderStore    -> application.OrderRepository + domain.Order + JDBC
adapter.web.ConfirmController -> application.ConfirmOrder + HTTP framework
bootstrap                     -> adapters + use cases + framework configuration
```

In terms of **runtime flow**, the use case can ask the repository to load an order, call `order.confirm()`, and then ask the repository to save it. The call to the SQL adapter goes "outward" at runtime, yet **the dependency type imported by the use case remains the port** owned by the application layer; the entity knows nothing about the database.

This is the relationship among **Entity**, **Use Case**, **Boundary**, **Adapter**, and **Composition Root**: each has its own responsibility. HTTP can be replaced with a CLI or SQL with another storage source without changing the order confirmation rules, provided contracts and semantics are preserved.

## 5. Counterexample: An Entity That Is Just an Open Data Structure

A model with public fields or unrestricted setters encourages logic to scatter:

```java
// Counterexample: any caller can create/modify state arbitrarily.
public class Order {
    public String id;
    public long subtotalVnd;
    public long discountVnd;
    public String status;
}

// Web controller:
if (order.discountVnd <= order.subtotalVnd / 5) {
    order.status = "CONFIRMED";
}

// Another batch job:
order.status = "CONFIRMED"; // Skips the condition.
```

If the maximum discount changes, the team must hunt down every place performing that calculation. If one flow forgets to check for an empty order, corrupted data can result. A class named `Order` that only has properties does not automatically become a behavior-rich entity (*rich domain model*).

Separating data and pure functions can still be a valid Clean Architecture domain design; in that case, **every update path** must go through shared policy functions rather than arbitrary manipulation. For examples with a clear lifecycle and identity, an entity encapsulating state illustrates invariant protection more clearly.

## 6. Java 17 Example: Designing an Entity That Protects Order State

Assumptions:

1. An order is created in `DRAFT` status and has a stable identifier.
2. A line item has a product SKU, a positive quantity, and a non-negative unit price in VND.
3. Total discount cannot exceed 20% of the item subtotal, rounded down to whole VND.
4. Only an order with at least one line item can be confirmed.
5. After `CONFIRMED`, no line items can be added and the discount cannot be changed.

The code snippets are presented as **separate files**, with the domain using neither Spring nor JDBC. This is a teaching example for design: product rules may differ in a real system.

### 6.1. Value Object for a Line Item

```java
// example/domain/OrderLine.java
package example.domain;

public record OrderLine(String sku, int quantity, long unitPriceVnd) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0 || unitPriceVnd < 0) {
            throw new IllegalArgumentException("Invalid quantity or unit price");
        }
        // Detect arithmetic overflow early, before a valid OrderLine is created.
        Math.multiplyExact(unitPriceVnd, quantity);
    }

    public long lineTotalVnd() {
        return Math.multiplyExact(unitPriceVnd, quantity);
    }
}
```

Here `OrderLine` is an immutable **value object**: it has no separate identity, has no setters, and rejects invalid quantities or unit prices on its own. The `Order` entity works with already-valid `OrderLine` instances.

### 6.2. Entity Controlling State-Changing Operations

```java
// example/domain/Order.java
package example.domain;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    public enum Status { DRAFT, CONFIRMED }

    private final String id;
    private final List<OrderLine> lines = new ArrayList<>();
    private long discountVnd = 0;
    private Status status = Status.DRAFT;

    private Order(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        this.id = id;
    }

    public static Order draft(String id) {
        return new Order(id);
    }

    public String id() {
        return id;
    }

    public Status status() {
        return status;
    }

    public List<OrderLine> lines() {
        // Do not expose the modifiable List inside the entity.
        return List.copyOf(lines);
    }

    public long discountVnd() {
        return discountVnd;
    }

    public long subtotalVnd() {
        long total = 0;
        for (OrderLine line : lines) {
            total = Math.addExact(total, line.lineTotalVnd());
        }
        return total;
    }

    public long amountDueVnd() {
        return Math.subtractExact(subtotalVnd(), discountVnd);
    }

    public void addLine(String sku, int quantity, long unitPriceVnd) {
        requireDraft();
        OrderLine candidate = new OrderLine(sku, quantity, unitPriceVnd);
        // Check the new total before mutating state.
        Math.addExact(subtotalVnd(), candidate.lineTotalVnd());
        lines.add(candidate);
    }

    public void applyDiscount(long amountVnd) {
        requireDraft();
        if (amountVnd < 0 || amountVnd > maxDiscountVnd()) {
            throw new IllegalArgumentException("Discount exceeds policy");
        }
        this.discountVnd = amountVnd;
    }

    public void confirm() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Cannot confirm an empty order");
        }
        if (discountVnd > maxDiscountVnd()) {
            throw new IllegalStateException("Invalid discount");
        }
        status = Status.CONFIRMED;
    }

    private long maxDiscountVnd() {
        return subtotalVnd() / 5; // Maximum 20%, rounded down.
    }

    private void requireDraft() {
        if (status != Status.DRAFT) {
            throw new IllegalStateException("Order is already confirmed and cannot be modified");
        }
    }

    // For persistence adapters: restore state while still running validation.
    public static Order restore(String id,
                                List<OrderLine> savedLines,
                                long savedDiscountVnd,
                                Status savedStatus) {
        Objects.requireNonNull(savedLines, "savedLines");
        Objects.requireNonNull(savedStatus, "savedStatus");

        Order order = draft(id);
        for (OrderLine line : savedLines) {
            Objects.requireNonNull(line, "line");
            order.addLine(line.sku(), line.quantity(), line.unitPriceVnd());
        }
        order.applyDiscount(savedDiscountVnd);
        if (savedStatus == Status.CONFIRMED) {
            order.confirm();
        }
        return order;
    }
}
```

Every decision in this design serves to protect invariants:

- **Private constructor and `draft` factory:** callers cannot arbitrarily pass `CONFIRMED` status, negative amounts, or an unexpectedly mutable list.
- **No public `setStatus`, `setLines`, or `setDiscountVnd`:** callers must express business intent through `addLine`, `applyDiscount`, and `confirm`.
- **`requireDraft()` guard:** update operations after confirmation are rejected right inside the entity, whether the caller is an HTTP controller or a batch job.
- **Validate before mutating:** `addLine` tentatively computes the total to detect `long` overflow before adding the element; `applyDiscount` checks bounds before assigning; `confirm` completes checks before transitioning status.
- **`List.copyOf` protects encapsulation:** external code cannot call `order.lines().clear()` to wipe internal data; `OrderLine` itself is also immutable.
- **`restore` passes through domain rules:** data from persistence does not automatically become "valid" merely because it came from the database.

The example does not define a rule merging two lines with the same SKU; if the business requires a SKU to appear only once, the entity must enforce that check and test that invariant. Similarly, the "maximum 20% discount" policy is hardcoded for illustration; when the maximum varies by customer contract or time period, that policy should be modeled explicitly rather than scattering constants across classes.

### 6.3. State Transitions Seen from the Domain

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Order.draft(id)
    DRAFT --> DRAFT: valid addLine / applyDiscount
    DRAFT --> CONFIRMED: confirm() [has items, valid discount]
    CONFIRMED --> [*]: end of example lifecycle
    note right of DRAFT
      Editable with validation
      Cannot confirm empty order
    end note
    note right of CONFIRMED
      Cannot modify line items
      or discount amount
    end note
```

The diagram depicts only **the two states assumed in this lesson**. A real system may need `CANCELLED`, `PAID`, `FULFILLED`, or `RETURNED`; each state transition must have clear preconditions and effects. Avoid adding states just to "make the workflow look complete" when the business does not yet need them.

### 6.4. Why Use Integer VND and Overflow Checks?

Money should generally not be computed with `double` if the business requires exact results down to the smallest currency unit. The example uses whole-number `long` VND so discount limits are easy to follow. `Math.addExact`/`multiplyExact` detect arithmetic overflow instead of silently returning corrupted numbers.

This **is not a general-purpose currency model**. For multi-currency support, fractional units, taxes, or complex rounding rules, create a `Money` value object and corresponding calculation policies. An entity should never guess exchange rates or currency units solely from a number sent by an API.

## 7. Domain Decides "Is It Allowed?", Use Case Orchestrates "How to Do It"

An entity should not open database connections, send emails, or make HTTP calls on its own. A confirm-order use case needs to do three things:

1. Retrieve the order from a repository via a **port** owned by the application layer.
2. Call `order.confirm()` so the domain enforces invariants.
3. Request persistence of the result and manage the outcome or error of the use case.

### 7.1. Application Port Free of ORM Types

```java
// example/application/OrderRepository.java
package example.application;

import example.domain.Order;
import java.util.Objects;
import java.util.Optional;

public interface OrderRepository {
    Optional<LoadedOrder> load(String id);

    // expectedVersion supports optimistic concurrency in the adapter.
    void save(Order order, long expectedVersion);

    record LoadedOrder(Order order, long version) {
        public LoadedOrder {
            Objects.requireNonNull(order, "order");
            if (version < 0) {
                throw new IllegalArgumentException("Invalid version");
            }
        }
    }
}
```

`LoadedOrder` is an **application contract type**, not a `JpaEntity` or `ResultSet`. `version` is simply a version token for concurrent update control; it does not force the domain to import ORM annotations. Placing it on the port when a use case needs a consistency condition is a design choice, not a mandatory template for every repository.

### 7.2. Use Case Invoking Domain Behavior

```java
// example/application/ConfirmOrder.java
package example.application;

import example.application.OrderRepository.LoadedOrder;
import example.domain.Order;
import java.util.Objects;

public final class ConfirmOrder {
    private final OrderRepository orders;

    public ConfirmOrder(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    public void execute(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Missing order ID");
        }
        LoadedOrder loaded = orders.load(id)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found"));
        Order order = loaded.order();

        order.confirm(); // Policy lives in the entity.
        orders.save(order, loaded.version()); // External effect via port.
    }
}
```

The use case knows **the goal of confirming an order and the sequence of steps**, while the entity knows **whether the order can be confirmed in its current state**. Another use case like `ConfirmImportedOrder` may include additional input-processing steps yet still invoke the confirmation behavior of the same domain.

In a real system, the use case often also checks **the actor's permissions**, sets up a transaction, and possibly publishes domain events after a successful save. These operations outside the domain should go through appropriate boundaries/ports. The example above omits them to highlight the entity's responsibility.

### 7.3. Adapters and Composition Root Stay Outside Policy

```text
HTTP Controller:
  receives POST /orders/{id}/confirm
  validates/maps input
  calls ConfirmOrder.execute(id)
  maps result or error to HTTP

SQL OrderRepository Adapter:
  queries order record and line items
  maps data to Order/OrderLine via invariant-checking factory
  UPDATE ... WHERE id = ? AND version = ?
  reports conflict if version no longer matches

Composition Root:
  creates SQL adapter and required configuration
  new ConfirmOrder(repository)
  passes use case into controller or another entry point
```

When replacing SQL with another storage source, the adapter can change while `Order.confirm()` and `ConfirmOrder.execute()` stay intact as long as the contract still fits. You do not need an IoC container to practice proper Dependency Injection: `new ConfirmOrder(repository)` is manual DI.

## 8. Restoring Entities from the Database Must Also Protect Rules

A common mistake is running validation only when creating an order through the web, while the persistence adapter uses an ORM or reflection to assign fields directly when reading data. If legacy data or directly written data contains a 50% discount, an invalid domain object can enter the system.

To reduce this risk, the adapter can map database records to business types and use the defined `Order.restore` factory. For example:

```java
// example/adapter/jdbc/OrderMapper.java
package example.adapter.jdbc;

import example.domain.Order;
import example.domain.OrderLine;
import java.util.List;

// Records inside the adapter represent storage format, not the domain model.
record OrderRow(String id, long discountVnd, String status) {}
record OrderLineRow(String sku, int quantity, long unitPriceVnd) {}

final class OrderMapper {
    Order toDomain(OrderRow row, List<OrderLineRow> rows) {
        List<OrderLine> lines = rows.stream()
                .map(line -> new OrderLine(
                        line.sku(), line.quantity(), line.unitPriceVnd()))
                .toList();

        Order.Status status = Order.Status.valueOf(row.status());
        return Order.restore(
                row.id(), lines, row.discountVnd(), status);
    }
}
```

At the persistence boundary, mapping must validate values such as `status`, missing data, quantities, and unit prices before hydrating the domain. If an unsupported status appears, do not silently coerce it to `DRAFT`. Appropriate responses include reporting corrupted data, executing a controlled migration, or reading under the matching policy version.

**Important limitation:** The current `restore` factory applies **the current business rules**. If the business later lowers the maximum discount from 20% to 10%, orders validly finalized under the old rule might no longer restore. Real systems need **effective dates, policy versions, or stored snapshots** so they do not misrepresent historical business records. Do not assume all historical data must satisfy the rules in force at read time.

Reading through `Order.restore` does not replace write-path checks: if batch jobs or admin scripts can update the database directly, the team must control those paths and consider adding database constraints for invariants the database can enforce.

## 9. Testing Entities: Proving Policies Are Protected

Entity unit tests run on pure domain code. No Spring context, HTTP server, SQL schema, or real database is needed.

### 9.1. Testing Discount Limits and State

```java
// example/domain/OrderTest.java — JUnit 5
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    @Test
    void acceptsDiscountAtExactLimit() {
        Order order = Order.draft("O-100");
        order.addLine("SKU-1", 2, 100_000L);
        order.applyDiscount(40_000L);
        order.confirm();

        assertEquals(Order.Status.CONFIRMED, order.status());
        assertEquals(160_000L, order.amountDueVnd());
    }

    @Test
    void rejectsDiscountAboveLimit() {
        Order order = Order.draft("O-101");
        order.addLine("SKU-1", 2, 100_000L);

        assertThrows(IllegalArgumentException.class,
                () -> order.applyDiscount(40_001L));
        assertEquals(0L, order.discountVnd());
    }

    @Test
    void rejectsEmptyOrderConfirmation() {
        Order order = Order.draft("O-102");

        assertThrows(IllegalStateException.class, order::confirm);
        assertEquals(Order.Status.DRAFT, order.status());
    }

    @Test
    void refusesChangesAfterConfirmation() {
        Order order = Order.draft("O-103");
        order.addLine("SKU-1", 1, 120_000L);
        order.confirm();

        assertThrows(IllegalStateException.class,
                () -> order.addLine("SKU-2", 1, 20_000L));
        assertThrows(IllegalStateException.class,
                () -> order.applyDiscount(10_000L));
        assertEquals(1, order.lines().size());
    }

    @Test
    void doesNotExposeModifiableInternalLines() {
        Order order = Order.draft("O-104");
        order.addLine("SKU-1", 1, 10_000L);

        assertThrows(UnsupportedOperationException.class,
                () -> order.lines().clear());
        assertEquals(1, order.lines().size());
    }
}
```

These tests verify both **outcomes** and **state integrity upon rejection**. A failing case should never leave the entity in a partially mutated state.

Additional tests should cover negative discounts, zero quantities, negative unit prices, blank IDs, integer overflow cases, and restoring invalid data. For the `OrderLine` value object, test constructor preconditions and line-total multiplication directly.

### 9.2. Testing Use Cases with a Fake Repository

```java
// example/application/ConfirmOrderTest.java — JUnit 5
package example.application;

import example.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmOrderTest {
    @Test
    void confirmsAndSavesValidOrder() {
        Order draft = Order.draft("O-200");
        draft.addLine("SKU-1", 1, 100_000L);

        class FakeRepository implements OrderRepository {
            boolean saved;
            long savedExpectedVersion = -1L;

            public Optional<LoadedOrder> load(String id) {
                return Optional.of(new LoadedOrder(draft, 7L));
            }

            public void save(Order order, long expectedVersion) {
                saved = true;
                savedExpectedVersion = expectedVersion;
            }
        }

        FakeRepository fake = new FakeRepository();
        new ConfirmOrder(fake).execute("O-200");

        assertTrue(fake.saved);
        assertEquals(7L, fake.savedExpectedVersion);
        assertEquals(Order.Status.CONFIRMED, draft.status());
    }

    @Test
    void doesNotSaveOrderWhenDomainRejectsConfirmation() {
        Order emptyDraft = Order.draft("O-201");

        class FakeRepository implements OrderRepository {
            boolean saved;

            public Optional<LoadedOrder> load(String id) {
                return Optional.of(new LoadedOrder(emptyDraft, 1L));
            }

            public void save(Order order, long version) {
                saved = true;
            }
        }

        FakeRepository fake = new FakeRepository();
        assertThrows(IllegalStateException.class,
                () -> new ConfirmOrder(fake).execute("O-201"));
        assertFalse(fake.saved);
    }
}
```

Application-layer tests verify **orchestration flow**: if the domain accepts, it requests persistence; if the domain rejects, it does not request persistence. They do not need to mock SQL or HTTP. Integration tests for the repository and composition root must still verify data loading, state saving, version conflict handling, and actual dependency wiring.

## 10. Entities Do Not Solve Concurrency and Transactions on Their Own

Suppose two requests read the same order in `DRAFT` status at time T1:

```text
T1: Request A reads Order(version=7, DRAFT)
T1: Request B reads Order(version=7, DRAFT)
T2: A adds an item, saves version=8
T3: B confirms its version=7 copy and overwrites the newer record
```

B's entity may be completely valid *in B's memory*, yet overwriting the newer version causes a **lost update**. Therefore:

- **Entities** protect invariants within the scope of the state they control.
- **Use cases** establish the business boundary for an operation and coordinate errors and outcomes.
- **Persistence adapters/databases** enforce read/write consistency requirements via transactions, optimistic locking, unique/check constraints, or equivalent mechanisms.

With the `save(order, expectedVersion)` port, a SQL adapter can execute a conditional update:

```sql
UPDATE orders
SET status = :status,
    discount_vnd = :discount,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

If the updated row count is 0, the adapter must signal a conflict so the use case can decide whether to retry or return an error. When persisting an order and its line items across multiple tables, operations must be placed inside a consistent transaction rather than updating a single row as in the abbreviated SQL snippet above.

An invariant such as "no two reservations for the same room overlap in time" depends on **multiple objects and concurrent operations**. Simply putting a `Reservation.confirm()` method on a single object cannot prevent two independent transactions from booking the same room simultaneously. You must design appropriate aggregates/bounded contexts, domain policies, locking or data constraints, and conflict handling.

Similarly, sending emails, calling a payment gateway, or publishing events can fail after the order is saved. A domain entity cannot turn distributed side effects into a single transaction; the use case and mechanisms like outbox, idempotency, or sagas should be considered when the problem actually requires them.

## 11. When to Use an Entity, Value Object, or Domain Service?

Not every "business rule" calls for adding another method to an entity.

| Situation | Usually Reasonable Organization | Why |
| --- | --- | --- |
| Protecting the lifecycle of an order with an identity | `Order` entity/aggregate root | Rules are tied to order state and identity |
| Validating negative amounts or currency units | `Money` value object | Constraints belong to a value, needing no identity |
| Checking that start date precedes end date | `DateRange` value object | Invariant of a date interval |
| Applying a discount policy across multiple product categories | `DiscountPolicy` domain service or policy object | Rules may involve multiple objects and require configuration |
| Loading an order, verifying user permissions, calling `order.confirm()`, saving | `ConfirmOrder` use case | Sequence of steps fulfilling an application goal |
| Calling PostgreSQL/JPA/HTTP to fetch data | Persistence/network adapter | Mechanism outside the domain |

### 11.1. What If a Policy Needs External Data?

For example, "a customer may only use a promotion if their total spend over the past 12 months meets a threshold" requires historical data. The domain should not execute SQL queries or call analytics APIs itself. A clean design:

1. The use case gathers the information via a port such as `CustomerSpendReader`.
2. The adapter translates data from storage/API into a business snapshot, such as `CustomerSpend12Months`.
3. The use case passes the snapshot and the order to `DiscountPolicy`.
4. The domain policy makes the decision according to core rules.

This protects the policy without turning the domain into an I/O coordinator. If the data has latency or inconsistency, the use case and data contract must define acceptable freshness; an arbitrary snapshot cannot be treated as instantaneous truth.

### 11.2. Is a Behavior-Heavy Entity Always Better?

No. An `Order` with hundreds of methods handling payments, inventory, sending emails, multi-country tax calculation, invoicing, and shipping orchestration can turn into a **God Object**. Place behavior where business responsibility is clear: entities protect their own state, value objects protect values, domain services execute cross-cutting policies, and use cases orchestrate components and external effects.

The goal is **consistency, clarity, and bounded change**, not maximizing the lines of code inside an entity.

## 12. Common Mistakes and How to Spot Them

### 12.1. "Every table has an entity, so the domain is done"

An ORM entity mapping a table does not automatically hold rules. In domain design, an aggregate can contain multiple kinds of data and does not have to match a single table. Conversely, a read model for reporting can simply be a DTO, needing no lifecycle entity.

**Review question:** What condition prevents a caller from putting the entity into an invalid state? Does it live in the domain or only in the controller?

### 12.2. "Just validate input at the HTTP layer"

Controllers only guard one entry point. CLIs, jobs, message consumers, or new adapters can bypass them. Adapter-level validation improves error messages, but **core invariants still need protection in the domain** when constructing or mutating the model.

### 12.3. "The entity must call the repository itself to get all needed data"

If `Order.confirm()` imports `JpaRepository` or an HTTP client, the domain now depends on external details. Use the use case to load data beforehand, pass the relevant business data or domain policy, and let the domain decide based on the provided data.

### 12.4. "Having many setters is fine because devs will remember the right call order"

An API might call `setStatus(CONFIRMED)` before `setLines`, or call `setDiscount` after confirmation. If correctness relies on every caller's memory, the design is fragile. Provide **methods expressing business intent** and block invalid operations from the outside.

### 12.5. "Invariants are unit tested, so the database is guaranteed consistent"

Unit tests prove the behavior of **a single entity instance**. They do not prove that concurrent updates, dropped connections, rollbacks, or transactions behave properly. Integration tests, locking/constraint controls, and conflict tests are required when the business demands them.

### 12.6. "When a rule changes, entities must always apply the new rule to old data"

Many policies have **effective dates** or **contract versions**. Historical data valid at creation time does not necessarily conform to new thresholds. The model should explicitly represent time-based applicability rather than retroactively forcing current rules onto all historical records.

## 13. How to Refactor from an Anemic Model to a Policy-Protecting Entity

For an application whose `Order` has only getters/setters and scattered logic:

1. **List invariants in business language.** For example, "do not confirm an empty order", "maximum 20% discount", "do not modify a finalized order".
2. **Inventory all entry points and update paths.** REST APIs, jobs, imports, admin tools, message handlers, SQL scripts; find where checks might be bypassed.
3. **Write tests for current behavior and edge cases.** Identify behaviors to preserve during restructuring and invalid states to reject.
4. **Encapsulate data.** Replace arbitrary setters with methods such as `addLine`, `applyDiscount`, `confirm`; use value objects for data with its own invariants.
5. **Move decisions into the domain.** Use cases invoke shared behavior rather than duplicating calculations; controllers only perform transport mapping.
6. **Design safe restoration.** Persistence adapters convert records into valid entities, handling legacy data and policy versions.
7. **Protect concurrent writes.** Analyze transactions, version checks, or constraints needed for invariants spanning multiple requests.
8. **Check import direction and change scope.** The domain imports neither web nor ORM; changing an adapter does not force entity changes while rules remain the same.

Do not refactor the entire system at once unless necessary. You can pick one high-risk behavior, such as order confirmation or refunds, protect its invariants first, and expand incrementally.

## 14. Self-Assessment Exercises

### Exercise A: Identify Which Rules Belong in the Entity

In a refund system, the requirements are:

1. The total refunded amount for a transaction must not exceed the refund-eligible amount.
2. When the customer clicks "Request Refund", the UI shows a confirmation dialog.
3. The system saves the request to PostgreSQL.
4. An approved refund request cannot revert to "pending review" if the workflow does not define that transition.
5. When an error occurs, the REST API returns `409 Conflict`.

**Hint:** (1) and (4) are candidates for invariants/domain policies; (2) is UI/application flow; (3) is an adapter; (5) is HTTP mapping. For (1), if cumulative refunds span multiple transactions, concurrency control and accurate updated data are required.

### Exercise B: Spot Vulnerabilities in an Entity

An `Account` class has:

```java
public void withdraw(long amount) {
    balance -= amount;
}
```

**Task:** State at least three questions that must be answered before confirming this method protects business rules. Then propose reasonable inputs and rejection conditions.

*Hint:* Can the amount be negative or 0? Does the account allow overdraft? Is `balance` the available balance or are there held funds? Could integer overflow occur? How are concurrent withdrawals persisted consistently? Do not assume "every account must have a non-negative balance" if the product permits an overdraft limit.

### Exercise C: Find What Needs Changing When Requirements Evolve

The business changes the discount threshold from 20% to 15% for **new orders starting next month**, while orders already confirmed before the effective date keep the old policy. Describe:

- What time/version information does the policy need?
- How does the entity or domain policy apply the threshold when creating new orders and when restoring old ones?
- How do the use case and adapter supply effective-date data without letting the domain import frameworks?
- Which tests prove old orders are not wrongly rejected, new orders cannot exceed 15%, and input channels do not bypass the condition?

*Hint:* Do not simply replace the constant `/5` with a new calculation. Design a **policy version/effective date** and preserve evidence of the policy applied to historical orders.

### Exercise D: Draw the Dependency Diagram

Given three components `Order.confirm()`, `ConfirmOrder.execute()`, and `JdbcOrderRepository.save()`, draw:

1. **Source-code import direction** according to the Dependency Rule.
2. **Runtime call sequence** from controller to use case, domain, and repository adapter.

*Hint:* The use case imports the entity and port; the JDBC adapter implements the port; the composition root creates and wires the objects. Calling through the port to the adapter at runtime does not mean the entity or use case imports JDBC.

## 15. Key Takeaways

**An entity protects what must always remain true in the business within the scope of the model it represents.** It pairs identity/state with consistently enforced behavior or policies, preventing callers from arbitrarily creating or mutating invalid state. The domain does not need to know HTTP, SQL, ORMs, or frameworks to enforce these rules.

In Clean Architecture, **entities decide which states are valid**, **use cases orchestrate application goals**, **ports define communication needs**, **adapters perform I/O**, and the **composition root wires components together**. Testing invariants in the domain, testing orchestration in the application layer, and controlling transactions/concurrency in adapters protect core policies when the system changes UI channels, databases, or frameworks.
