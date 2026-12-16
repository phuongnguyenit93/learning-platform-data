# Designing Business Behavior Instead of Public Getters and Setters

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an entity in Clean Architecture must protect **identity, state, and business invariants**, rather than merely holding data with getters/setters.
2. Detect an **anemic domain model** and show how public setters allow external code to produce invalid states.
3. Design methods around **business-meaningful behavior**, with clear preconditions, postconditions, error reporting, and state transitions.
4. Distinguish the responsibilities of an entity from those of use cases, domain services, DTOs, ORM entities, adapters, and the composition root under the **Dependency Rule**.
5. Test behavior and invariants with unit tests independent of HTTP, databases, and frameworks; assess the limits of encapsulation regarding concurrency and external integrations.

## 1. An Entity Is an Object with Identity and Behavior

In Clean Architecture, **entities** represent highly stable business rules and concepts. Under a domain modeling approach, an entity is identified by an **identity** preserved across state changes; two orders with identical details are still two distinct orders if they have separate order IDs.

For example, an order has:

- **Identity:** the order ID.
- **Lifecycle status:** draft, placed, shipped, or cancelled.
- **Business data:** line items, finalized unit prices, quantities.
- **Behavior:** adding an item, changing quantity while still in draft, placing the order, marking it as shipped, cancelling a valid order.
- **Invariants:** cannot place an empty order; cannot modify quantities after placing; cannot ship a cancelled order; total amount cannot exceed the representable numeric range.

An entity does not necessarily require a user interface, database table, or dedicated API. It expresses **what the system permits to happen to a business object**. Which ORM, HTTP library, or framework is used is an implementation choice in the outer rings.

Comparison with closely related concepts:

| Concept | Key Question | Example |
| --- | --- | --- |
| **Entity** | Is this the same business object over time? | Order O-102 remains O-102 after transitioning to shipped |
| **Value object** | Are two values equivalent in content? | Two amounts of 100,000 VND with the same currency |
| **Use case** | Which steps must the application coordinate to achieve a goal? | Load the order, apply the place command, save the result |
| **Domain service / policy** | Where do rules that do not naturally belong to a single entity live? | Rules for allocating limits across multiple accounts |
| **Transport DTO** | What shape does data take across a protocol boundary? | JSON order-placement request, JSON response |
| **Persistence entity / row** | By what mechanism is data mapped for storage? | Row in the `orders` table or a JPA entity |

**Entity and aggregate root are not synonyms.** In this example, `Order` can act as an aggregate root controlling its internal line items; an entity such as `OrderShipment` might belong to a different aggregate depending on consistency boundaries. Aggregate decisions should be based on invariants and business lifecycle, not on whether a class has a primary key.

## 2. Why Do Public Getters and Setters Easily Cause Bugs?

Consider a design where the entity is just a bag of data:

~~~java
// Deliberate example illustrating a weak design
class Order {
    private String id;
    private String status;
    private long totalVnd;
    private java.util.List<OrderLine> items;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public long getTotalVnd() { return totalVnd; }
    public void setTotalVnd(long totalVnd) { this.totalVnd = totalVnd; }

    public java.util.List<OrderLine> getItems() { return items; }
    public void setItems(java.util.List<OrderLine> items) {
        this.items = items;
    }
}
~~~

If an external service calls:

~~~java
order.setStatus("SHIPPED"); // without confirming the order was placed
order.setTotalVnd(-50_000); // negative total amount
order.getItems().clear();   // clears all line items
~~~

then the entity fails to protect important rules on its own. Validation code can scatter across HTTP controllers, use cases, batch jobs, message consumers, or repositories. One flow performs the check while another might forget, resulting in corrupted data.

A model containing only data fields and accessors, while business logic lives almost entirely in external services, is commonly called an **anemic domain model**. Its flaw is not the existence of getters; the flaw is that **authority over how state changes lives in too many places**.

### Getters Are Not Forbidden

Read-only getters can be entirely reasonable—such as retrieving the order ID, current status, total amount, or an immutable list for display. What to avoid is **returning a mutable reference** to internal structures, or exposing setters for state that only a business behavior should be permitted to alter.

For example:

- You can provide **order.status()** so a use case can display the status.
- You should provide **order.place()** instead of **order.setStatus(PLACED)**.
- You should provide **order.changeQuantity(sku, quantity)** instead of letting external code mutate line items directly.
- You can provide **order.items()** if the result is a snapshot or safe read-only view.

This captures the spirit of **"Tell, Don't Ask"**: ask an object to perform a behavior it is responsible for, rather than reading several properties and manipulating its state from the outside.

## 3. Start from Invariants and Lifecycle, Not from a Field List

Before writing code, a designer should ask:

1. Which entities have independent identity? What is merely an accompanying value?
2. What are the valid states? Which state transitions are permitted?
3. What conditions must hold **before** executing a behavior?
4. What must hold **after** the behavior succeeds?
5. If a condition is not met, how must the system preserve the prior state?
6. Which rules can the entity decide itself, and which require the use case to coordinate with external collaborators?

Consider an e-commerce order with **assumed policies**:

- A new order starts in **DRAFT** status; only `DRAFT` allows adding, removing, or changing line-item quantities.
- A line item has a non-blank product SKU, a positive integer unit price in VND, and a positive integer quantity.
- In this example, a product appears in **only one line**; users adjust quantity via a dedicated behavior.
- An order can only transition **DRAFT → PLACED** when it has at least one valid line item and a representable total amount.
- A **PLACED** order can transition to **SHIPPED** or **CANCELLED**.
- **SHIPPED** and **CANCELLED** are terminal states within this example's scope; content or status cannot be changed via those methods.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT: create
    DRAFT --> DRAFT: addItem / changeQuantity / removeItem
    DRAFT --> PLACED: place (at least 1 line)
    PLACED --> SHIPPED: markShipped
    PLACED --> CANCELLED: cancel
    SHIPPED --> [*]
    CANCELLED --> [*]
~~~

Each arrow is a **behavior with a business name**. There is no arrow from `SHIPPED` back to `DRAFT`; adding a setter for `status` would allow any transition to happen unchecked.

### Precondition and Postcondition Matrix

| Behavior | Preconditions | Postconditions on Success | When Rejected |
| --- | --- | --- | --- |
| **addItem** | DRAFT, new SKU, valid price and quantity | Adds exactly one line; total remains valid | List remains unchanged |
| **changeQuantity** | DRAFT, SKU exists, valid new quantity | Updates exactly one line | Line item unchanged |
| **removeItem** | DRAFT, SKU exists | Removes the line item | List remains unchanged |
| **place** | DRAFT, at least one line, valid total | Status becomes PLACED | Status stays DRAFT |
| **markShipped** | PLACED | Status becomes SHIPPED | Status remains unchanged |
| **cancel** | PLACED | Status becomes CANCELLED | Status remains unchanged |

Note: real shipping policies must also check payment, inventory, shipping documents, carrier handoff, and actor permissions. Those rules must be analyzed before adding them to use cases/entities; the example intentionally scopes a small, easily verifiable lifecycle.

## 4. Designing a Rich Entity in Java

The following example uses Java 17+ and only standard JDK types. Each snippet has a filename comment; in a real project, place the classes in an appropriate **domain** package. There are no HTTP requests, JPA annotations, SQL, or framework-specific types in the domain classes.

### 4.1. Value Objects Holding Valid Values

~~~java
// domain/OrderId.java
public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid OrderId");
        }
    }
}
~~~

~~~java
// domain/OrderLine.java
public record OrderLine(String sku, long unitPriceVnd, int quantity) {
    public OrderLine {
        if (sku == null || sku.isBlank()
                || unitPriceVnd <= 0 || quantity <= 0) {
            throw new DomainRuleViolation("INVALID_LINE");
        }
    }

    public OrderLine withQuantity(int newQuantity) {
        return new OrderLine(sku, unitPriceVnd, newQuantity);
    }

    public long lineTotalVnd() {
        try {
            return Math.multiplyExact(unitPriceVnd, quantity);
        } catch (ArithmeticException ex) {
            throw new DomainRuleViolation("AMOUNT_OVERFLOW");
        }
    }
}
~~~

`OrderId` and `OrderLine` are **immutable value objects** in this example: once created, they cannot be mutated directly. Changing quantity creates a new `OrderLine` via **withQuantity**, and the entity is responsible for deciding when the old line may be replaced.

### 4.2. Business Errors with Stable Reason Codes

~~~java
// domain/DomainRuleViolation.java
public final class DomainRuleViolation extends RuntimeException {
    private final String code;

    public DomainRuleViolation(String code) {
        super(code);
        this.code = code;
    }

    public String code() {
        return code;
    }
}
~~~

This error class belongs to the domain; the HTTP adapter maps it to an appropriate response, while a CLI can render a text message. The domain does not need to know HTTP 400, 409, or any specific exception-handling library. In production systems, structured error types or result types may be used to represent expected failures.

### 4.3. Order Encapsulates State and Exposes Controlled Behavior

~~~java
// domain/OrderStatus.java
public enum OrderStatus {
    DRAFT, PLACED, SHIPPED, CANCELLED
}
~~~

~~~java
// domain/Order.java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private OrderStatus status = OrderStatus.DRAFT;
    private final Map<String, OrderLine> lines = new LinkedHashMap<>();

    private Order(OrderId id) {
        this.id = Objects.requireNonNull(id);
    }

    public static Order start(OrderId id) {
        return new Order(id);
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    // Snapshot: callers cannot delete/edit lines stored inside the entity.
    public List<OrderLine> items() {
        return List.copyOf(lines.values());
    }

    public long totalVnd() {
        long total = 0;
        for (OrderLine line : lines.values()) {
            total = checkedAdd(total, line.lineTotalVnd());
        }
        return total;
    }

    public void addItem(String sku, long priceVnd, int quantity) {
        requireDraft();
        OrderLine candidate = new OrderLine(sku, priceVnd, quantity);
        if (lines.containsKey(sku)) {
            throw new DomainRuleViolation("ITEM_ALREADY_EXISTS");
        }

        // Check overflow before mutating internal state.
        checkedAdd(totalVnd(), candidate.lineTotalVnd());
        lines.put(sku, candidate);
    }

    public void changeQuantity(String sku, int quantity) {
        requireDraft();
        OrderLine original = lines.get(sku);
        if (original == null) {
            throw new DomainRuleViolation("ITEM_NOT_FOUND");
        }

        OrderLine replacement = original.withQuantity(quantity);
        long otherItems = Math.subtractExact(
            totalVnd(), original.lineTotalVnd()
        );
        checkedAdd(otherItems, replacement.lineTotalVnd());
        lines.put(sku, replacement);
    }

    public void removeItem(String sku) {
        requireDraft();
        if (!lines.containsKey(sku)) {
            throw new DomainRuleViolation("ITEM_NOT_FOUND");
        }
        lines.remove(sku);
    }

    public void place() {
        requireDraft();
        if (lines.isEmpty()) {
            throw new DomainRuleViolation("EMPTY_ORDER");
        }
        totalVnd(); // Verify that the total amount is representable.
        status = OrderStatus.PLACED;
    }

    public void markShipped() {
        requirePlaced();
        status = OrderStatus.SHIPPED;
    }

    public void cancel() {
        requirePlaced();
        status = OrderStatus.CANCELLED;
    }

    private void requireDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new DomainRuleViolation("ORDER_NOT_EDITABLE");
        }
    }

    private void requirePlaced() {
        if (status != OrderStatus.PLACED) {
            throw new DomainRuleViolation("INVALID_TRANSITION");
        }
    }

    private static long checkedAdd(long a, long b) {
        try {
            return Math.addExact(a, b);
        } catch (ArithmeticException ex) {
            throw new DomainRuleViolation("AMOUNT_OVERFLOW");
        }
    }
}
~~~

Key highlights:

1. **No `setStatus`, `setItems`, or `setTotalVnd`.** State changes only through defined behaviors.
2. **Immutable identifier.** No external operation can alter the order's identity.
3. **Invariants protected before mutation.** For instance, `addItem` and `changeQuantity` validate quantity, SKU, and total amount before modifying the map.
4. **No mutable collection exposed.** `items()` returns a snapshot list; `OrderLine` is an immutable record. Callers can read it, but cannot mutate `Order` through that collection.
5. **Total amount is derived data.** There is no `totalVnd` field that could be assigned arbitrarily out of sync with the line items.
6. **Business-named transitions.** `place`, `markShipped`, and `cancel` have clear preconditions.
7. **Zero technical dependencies.** Swapping frameworks or databases does not alter the domain method signatures in this example.

Monetary amounts use **integer VND as `long`** to illustrate avoiding floating-point rounding errors. For systems with multiple currencies, rounding policies, tax/fee caps, or foreign exchange, use a `Money` value object and an appropriate pricing/fee model. In this example, `Math.addExact` and `Math.multiplyExact` guard against integer overflow.

### Why Create a `place()` Method Instead of `setStatus()`?

With a generic setter, a caller could transition `DRAFT` straight to `SHIPPED`. With **place()**, the entity itself verifies order state and validity. If a rule such as "must include shipping details" is later confirmed as an order invariant, the team updates **place** and its unit tests rather than hunting down every `setStatus` call site.

Behaviors should not merely be renamed setters. A **setPlaced()** method that checks no preconditions creates no business encapsulation either. Design around **the meaning of the decision** and **post-decision guarantees**.

## 5. "Tell, Don't Ask" and Separating Responsibilities

Compare two ways of placing an order:

~~~java
// Weak approach: use case interprets state and mutates data itself.
if (order.getStatus().equals("DRAFT")
        && !order.getItems().isEmpty()) {
    order.setStatus("PLACED");
}
~~~

~~~java
// Better approach: use case asks the entity to perform the behavior.
order.place();
~~~

In the second approach, the use case does not need to know details such as "empty orders are rejected" or how status is stored. When business rules change, the entity expresses the policy and unit tests verify it directly.

However, **do not push everything into the entity**. Responsibilities that usually belong to use cases or adapters:

| Task | Proper Location | Why |
| --- | --- | --- |
| Check order is still DRAFT before adding items | Entity | Internal state invariant |
| Check positive quantity and non-overflowing total | Value object and entity | Value and order invariants |
| Retrieve authorized unit price from a trusted catalog | Use case calling an output port | Entities should not query APIs or databases |
| Authenticate the actor and authorize placing an order | Inbound adapter authenticates; use case/domain policy evaluates authorization | Requires context beyond the order itself |
| Orchestrate inventory checks, saving order, emitting events | Use case and output ports | Coordinates resources and step ordering |
| Translate domain error into HTTP status/JSON | Interface adapter/presenter | HTTP protocol dependency |
| Build JPA entity, SQL, transaction manager | Persistence adapter/composition root | Framework/database detail |

The **PlaceOrder** use case can be expressed using application-owned types:

~~~java
// application/OrderRepository.java
public interface OrderRepository {
    Order load(OrderId id);
    void save(Order order);
}

// application/PlaceOrder.java
public final class PlaceOrder {
    private final OrderRepository orders;

    public PlaceOrder(OrderRepository orders) {
        this.orders = orders;
    }

    public PlaceOrderResult execute(OrderId id) {
        Order order = orders.load(id);
        order.place();                // Rules live in the entity.
        orders.save(order);           // Storage mechanism sits behind the port.
        return new PlaceOrderResult(
            order.id(), order.totalVnd(), order.status()
        );
    }
}

public record PlaceOrderResult(
    OrderId orderId,
    long totalVnd,
    OrderStatus status
) {}
~~~

These are illustrative per-file code fragments: place each public class/interface/record in its proper Java file with matching imports and packages when integrating. The **OrderRepository** port belongs to the application layer; the persistence adapter implements it with SQL, an ORM, or another storage backend. This obeys the **Dependency Rule**: inner code imports no outer adapter types.

**Source of unit prices:** the add-item use case must obtain unit prices from a trusted source, such as a `ProductCatalog` port, and pass the verified price into `addItem`. If you pass a `priceVnd` submitted directly by a browser without verification, the entity can only guarantee the price is positive—**it cannot know on its own whether that price matches sales policy**. Internal invariants and input-source trustworthiness are two distinct responsibilities.

### Role of Domain Services

Not every rule belongs naturally to one entity. For example, transferring funds between two accounts involves limits and balances of both; calculating insurance premiums may require a policy independent of individual contracts. When a rule does not naturally belong to a single specific entity, consider a pure **domain service** or policy, and let the use case orchestrate data loading and persistence.

What to avoid is shifting all business logic into an all-purpose **OrderService** while `Order` merely holds fields. A domain service should solve a clear business problem rather than becoming a home for setters acting on the entity's behalf.

## 6. Encapsulation Is More Than the `private` Keyword

A class with all `private` fields can still be manipulated if it exposes setters for every field. Conversely, a getter returning an immutable value object generally does not break invariants. Encapsulation quality is measured by **which states external code can produce**, not by access modifiers alone.

Subtle pitfalls to watch for:

### 6.1. Returning Internal Collection References

~~~java
public List<OrderLine> items() {
    return internalItems; // Easily leaks a mutable collection
}
~~~

If `internalItems` is an `ArrayList`, callers can call `clear()`, `add()`, or `remove()` without going through `Order`'s behavior. In the main example, **List.copyOf(lines.values())** returns an unmodifiable snapshot. You must also ensure elements inside the snapshot are immutable; a `List` that blocks `add/remove` is still unsafe if its elements are publicly mutable objects.

### 6.2. Mutating Fields Before Validating

If `changeQuantity` updates the quantity first and checks the total amount afterward, an exception can leave the entity in an inconsistent intermediate state. To prevent this:

- Construct and validate new values first.
- Compute the effect of the change using temporary data.
- Update state only after all internal checks succeed.

This principle ensures **a domain method does not leave broken state behind when it fails**. It is distinct from atomicity across multiple entities or multiple databases, which requires transaction policies at the use-case/infrastructure layer.

### 6.3. Using Meaningless Primitives

If a method takes two `String` parameters, callers can easily swap `orderId` and `readerId`. Types like `OrderId`, `ReaderId`, `Money`, and `Quantity` express intent, enforce validity checks, and reduce mix-ups. You do not need a value object for every single value; prioritize places with invariants or important domain terminology.

### 6.4. Allowing Invalid Entities to Be Created

Constructors/factories must establish initial invariants. If a new entity may legitimately be an empty `DRAFT` according to the business, that is a **valid initial state**, not an exception. Only when the entity transitions to `PLACED` does policy require at least one line item.

Clearly separate invariants that **always hold in every state** (non-blank ID, valid line items, representable total) from preconditions that **only apply when executing a behavior** (a placed order must have items). Do not force `DRAFT` state to satisfy every constraint meant for `PLACED`.

## 7. Persistence, ORMs, and Restoring Entities

With Clean Architecture, domain entities should remain independent of database schemas and frameworks. A JPA entity may require a no-arg constructor, proxies, and `@Entity` annotations; those are persistence requirements, not necessarily business requirements.

One implementation path:

~~~mermaid
flowchart LR
    UI["HTTP controller"] --> UC["PlaceOrder use case"]
    UC --> D["Order entity"]
    UC --> P["OrderRepository port"]
    A["JpaOrderRepository adapter"] -->|implements| P
    A --> M["OrderRow / JPA entity"]
    M --> DB[("Database")]
~~~

The adapter is responsible for mapping:

1. Reading rows from the database or ORM.
2. Converting stored values into valid value objects and domain states.
3. Restoring `Order` via a dedicated **rehydration** mechanism that validates historical data and state constraints.
4. After the use case invokes behavior, mapping domain state back to storage data and committing.

**Do not expose public `setStatus`/`setItems` just so an ORM can assign values easily.** You can create a separate persistence model and a controlled restoration factory. That factory should reject impossible states—such as a `SHIPPED` order with no line items—and preserve identity. Restoration should never re-trigger business side effects such as sending emails or emitting past events.

If a project requires sharing the domain entity and JPA entity due to project constraints, treat that as a **conscious architectural trade-off** and verify whether annotations, proxies, or lazy loading distort the core contract. Do not assume that using an ORM prevents having a rich domain model; the difference lies in isolation and dependency control.

## 8. Limits of Entities: Access Control, Concurrency, and Consistency

An entity can uphold invariants **within a single in-memory snapshot of state**. One object alone cannot guarantee correctness across the entire system.

### Concurrent Update Contention

Two requests may read the same `DRAFT` order simultaneously. Request A calls `place()`; Request B calls `addItem()` on a stale copy. If the repository overwrites blindly without version checks, the final persisted state can violate an already-completed business decision.

Use cases and persistence adapters need an appropriate consistency mechanism, such as **optimistic concurrency** with versioning, transactions/locking, or conditional updates. On a save conflict, the use case must handle it per requirements: return an error, reload and reapply behavior, or perform bounded retries. Replacing setters with methods cannot solve this on its own.

### Actor Permissions

`Order.place()` can protect order state, but by itself it does not know whether the caller is authorized to place the order unless the domain model requires passing relevant authorization context. The use case typically verifies identity/authorization before invoking the entity. Authorization rules with domain meaning can be expressed as domain policies; decoding tokens or reading HTTP sessions belongs in adapters.

### Side Effects and External Collaborators

An entity should not invoke SMTP, payment SDKs, or raw SQL itself. It can decide **under what conditions a behavior is allowed**, return results, or record domain events. Use cases/adapters orchestrate side effects and transaction policies. If strict consistency between saving an order and publishing an event is required, outbox, retries, and idempotency may be necessary.

## 9. Testing Behavior Instead of Testing Getters/Setters

Valuable entity tests focus on **pre-behavior state → outcome or error → post-behavior invariants**. There is little value in writing tests solely to confirm a getter returns the exact field just assigned.

### JUnit 5 Example

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    @Test
    void cannotPlaceEmptyOrder() {
        Order order = Order.start(new OrderId("O-1"));

        DomainRuleViolation error = assertThrows(
            DomainRuleViolation.class, order::place
        );

        assertEquals("EMPTY_ORDER", error.code());
        assertEquals(OrderStatus.DRAFT, order.status());
    }

    @Test
    void cannotEditAfterPlaced() {
        Order order = Order.start(new OrderId("O-2"));
        order.addItem("BOOK-1", 120_000, 2);
        order.place();

        DomainRuleViolation error = assertThrows(
            DomainRuleViolation.class,
            () -> order.changeQuantity("BOOK-1", 5)
        );

        assertEquals("ORDER_NOT_EDITABLE", error.code());
        assertEquals(240_000, order.totalVnd());
        assertEquals(2, order.items().get(0).quantity());
    }

    @Test
    void cannotShipCancelledOrder() {
        Order order = Order.start(new OrderId("O-3"));
        order.addItem("BOOK-1", 100_000, 1);
        order.place();
        order.cancel();

        assertThrows(DomainRuleViolation.class, order::markShipped);
        assertEquals(OrderStatus.CANCELLED, order.status());
    }

    @Test
    void returnedItemsCannotMutateOrder() {
        Order order = Order.start(new OrderId("O-4"));
        order.addItem("BOOK-1", 50_000, 1);

        assertThrows(UnsupportedOperationException.class,
            () -> order.items().clear());
        assertEquals(1, order.items().size());
    }
}
~~~

Boundary tests should also be added: zero quantity, blank SKU, duplicate SKU lines, modifying a nonexistent item, total overflow, placing after cancellation, cancelling after shipping, and summing multiple line items. If the domain has time-based policies, pass timestamps or a business clock from the outside so tests stay deterministic.

**Layered Testing:**

- **Entity/value object unit tests:** instantiate objects and invoke behavior directly; no Spring context or database needed.
- **Use case tests:** replace repository/catalog/payment gateway with fake ports; verify coordination and error handling.
- **Adapter integration tests:** test mapping, transactions, and version conflicts against real storage or a suitable test environment.
- **Architecture tests:** verify the `domain` package does not depend on HTTP, JPA, SQL drivers, or adapters.

If an `Order` unit test has to invoke HTTP or boot an ORM just to test "an empty order cannot be placed," that is a sign to revisit dependency boundaries.

## 10. When Might a Rich Entity Be Unnecessary?

Not every piece of data in a system needs to become an entity packed with business methods.

- **Read models / CQRS projections** for reporting views can be read-only DTOs.
- **Simple CRUD workflows** with no substantial invariants can use simple models and small application services, as long as rules and dependency boundaries stay clear.
- **Value objects** like `Money` or `Address` are usually immutable and carry their own calculation/validation behavior, without entity lifecycle identity.
- **Behavior spanning multiple aggregates or external services** may belong in domain services and use cases; forcing everything into one entity creates a "god object."

The goal is **placing rules where the data and decision ownership live**, reducing places where invariants can break. Weigh the cost of abstraction before introducing extra classes or methods.

### Signs You Should Refactor

| Symptom | Question to Ask | Suggested Direction |
| --- | --- | --- |
| `setStatus` called in multiple controllers | Who decides valid state transitions? | Move behavior into the entity |
| Same condition checked across several services | Is this an entity invariant? | Consolidate checks inside business methods |
| `getItems` returns a mutable list | Can callers bypass add/remove checks? | Return a snapshot or safe read-only view |
| Must initialize ORM just to test total calculation | Does domain depend on infrastructure? | Separate domain model from persistence mapping |
| An entity sends emails and calls external APIs | Are rules and side effects mixed? | Move orchestration to use cases, mechanisms to adapters |
| Each behavior just calls a setter and returns | Is any real rule being enforced? | Method names and pre/postconditions must be meaningful |

## 11. Workflow for Migrating from an Anemic Model to a Behavioral Entity

For an existing feature, you can proceed in this order:

1. **List every place mutating the entity:** find `setStatus`, `setTotal`, `setItems`, collection mutations, and state checks preceding edits.
2. **Write down invariants and valid states:** specify exact preconditions/postconditions, rejection cases, error codes, and precedence when multiple conditions fail.
3. **Name behaviors using domain language:** `place`, `cancel`, `changeQuantity` instead of `update`, `setField`, or `saveData`.
4. **Move appropriate validation into the entity/value objects:** design methods that validate before mutating and keep state consistent on failure.
5. **Narrow the public API:** remove dangerous setters, stop exposing mutable collections, keep needed read-only getters; define how historical data is restored.
6. **Keep technical dependencies outside:** use cases coordinate ports, adapters map ORM/HTTP, and the composition root wires implementations.
7. **Lock down behavior with tests:** unit test invariants and transitions, test use cases with fakes, integration test concurrency/persistence, and verify the Dependency Rule.
8. **Refactor incrementally by flow:** verify callers before changing APIs; migrate call sites one by one and delete old setters once every caller uses the new behaviors.

These steps are a practical guide, not a demand to rewrite the entire application at once. If business specifications are ambiguous, ask stakeholders about edge cases first rather than guessing rules inside the entity.

## 12. Self-Assessment Exercise: Digital Wallet

A system has a `Wallet` with `id`, `balanceVnd`, and `status`. A legacy version allowed calls like:

~~~java
wallet.setBalanceVnd(wallet.getBalanceVnd() - amount);
wallet.setStatus("FROZEN");
~~~

Assumed exercise policy:

- A new wallet starts in `ACTIVE` status with a balance of 0 VND.
- Only an `ACTIVE` wallet may deposit or withdraw funds.
- Deposit/withdrawal amounts must be positive integers.
- Withdrawing funds must never make the balance negative.
- Freezing and unfreezing a wallet are two distinct behaviors; a `FROZEN` wallet cannot withdraw.
- Operations involving multiple wallets or payment gateways must be coordinated safely against concurrent update contention.

Tasks:

1. List the invariants that public getters/setters can break.
2. Design at least four business-named methods for `Wallet`.
3. Determine which methods belong on `Wallet` and what requires a use case/port.
4. Write three unit tests covering status and balance, including one failure test where state remains unchanged.
5. Explain why two concurrent withdrawal requests still need optimistic locking or transactions even when `Wallet` has a compliant `withdraw()` method.

### Reference Answer Guide

An appropriate model keeps `balanceVnd` and `status` private, readable only through safe snapshots/getters. Behaviors could include **deposit(amount)**, **withdraw(amount)**, **freeze(reason)**, and **unfreeze()**; each validates status and arguments before mutating. If policy supports permanent closure, add **close()** with proper state transitions rather than allowing arbitrary setters.

`Wallet.withdraw(amount)` checks positive `amount`, `ACTIVE` status, and sufficient balance; if invalid, it throws an error and leaves the balance unchanged. The use case handles ownership authorization, loads the wallet from the repository, calls `withdraw`, saves with version control, and coordinates with payment gateways when needed. The database adapter executes the transaction and concurrency check. Tests can verify a valid withdrawal, rejection of an overdraft withdrawal, rejection when `FROZEN`, and an unchanged balance after failure.

## Key Takeaways

**A good entity protects its own behavior and business invariants.** Read-only getters can be useful, while public setters for every field scatter rules and allow them to be bypassed. Design methods in domain language, check preconditions/postconditions, and keep state valid even when an operation fails. To follow Clean Architecture, entities remain independent of HTTP, ORMs, databases, and frameworks; use cases orchestrate, ports express needs, adapters implement mechanisms, and the composition root wires dependencies per the **Dependency Rule**.
