# Updating Collections Without Exposing Mutable Structure Externally

In Domain-Driven Design (DDD), an Aggregate is the consistency boundary of a group of domain objects. The Aggregate Root is the external entry point and is responsible for protecting the group's invariants. When an Aggregate contains a collection—such as order lines, items in a shopping cart, or invoice line items—how that collection is accessed and updated directly affects the model's ability to enforce business rules.

If a mutable `List` is returned directly, external code can add, remove, or replace elements without going through the Aggregate Root. Rules like "each SKU appears only once," "placed orders cannot edit lines," or "an order must have at least one line when placed" can then be broken. The Aggregate may still appear to own the data, yet in practice it has lost control.

This lesson explains how to encapsulate collections, update elements through Aggregate Root behaviors, copy input and output data, use immutable Value Objects, and weigh costs when collections are large or managed by an ORM.

## 1. Why Should Mutable Collections Not Be Exposed?

Consider an `Order` Aggregate containing a list of `OrderLine`s. The business specifies:

- A SKU appears at most once in an order; if the customer increases quantity, the existing line must be updated.
- Only orders in `DRAFT` status may add, edit, or remove lines.
- An order must have at least one valid line before transitioning to `PLACED`.
- Ordered quantity must be greater than 0.

If `Order` exposes its internal collection directly, callers can bypass all of those rules:

```java
// Dangerous design example: exposing internal collection.
public final class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    public List<OrderLine> getLines() {
        return lines;
    }
}

// External code can mutate the Aggregate's data directly.
order.getLines().clear();
order.getLines().add(null);
order.getLines().add(anotherLineWithSameSku);
```

Those operations invoke none of `Order`'s business behaviors. The Aggregate has no opportunity to check status, uniqueness, or element validity. Errors may only surface in a later processing step, making root-cause debugging harder.

The issue is not using a `List`. A collection is an appropriate structure for representing multiple elements. The issue is granting mutation rights over the collection to code that does not own the invariants.

## 2. The Aggregate Root Must Control Collection Changes

The Aggregate Root is the sole entry point for external changes to an Aggregate. For collections, this principle means:

1. The internal collection is kept private.
2. External callers never receive a mutable reference to the internal collection.
3. All add, update, and remove operations go through methods expressing domain behavior on the Aggregate Root.
4. The Aggregate Root validates relevant invariants before mutating.
5. Read data is exposed as an appropriate copy or read-only view.

For example, instead of providing `getLines()` for callers to manipulate themselves, `Order` provides `addLine()`, `changeQuantity()`, and `removeLine()`. These methods express business intent while keeping collection control inside the Aggregate.

```mermaid
flowchart TD
    A[Application Service] --> B[Order Aggregate Root]
    B --> C{Check state and invariants}
    C -->|Valid| D[Modify internal collection]
    C -->|Invalid| E[Reject change]
    D --> F[Aggregate in valid state]
    E --> G[Return error or rejection result]
```

The Application Service orchestrates the use case and invokes Aggregate behavior. It should not pull out the collection and edit it directly. Organizing code this way keeps rules protected where the protected state is owned.

## 3. Designing Collection APIs Around Business Meaning

### 3.1. Use Behavior Methods Instead of Collection Setters

An API like `setLines(List<OrderLine> lines)` lets callers swap out the entire collection. It obscures intent and easily bypasses rules that apply to individual changes.

Provide meaningful behaviors instead:

| Risky API | Clearer Intent-Expressing API |
|---|---|
| `getLines().add(line)` | `order.addLine(line)` |
| `getLines().remove(line)` | `order.removeLine(sku)` |
| `getLines().set(i, line)` | `order.changeQuantity(sku, quantity)` |
| `setLines(lines)` | A clear business behavior such as `replaceDraftLines(...)`, if the business actually allows replacing everything |

Not every Aggregate needs all three add, edit, and remove methods. APIs should reflect actions permitted by the business. If there is no business concept of "replacing all order lines," do not create a generic collection setter just for framework convenience.

### 3.2. Choose Collection Types According to Domain Rules

Select `List`, `Set`, or `Map` based on the semantics of the elements:

- Use `List` when order matters or insertion order must be preserved.
- Use `Set` when element uniqueness is a natural property of the model.
- Use `Map` when lookup by a domain key such as SKU is needed.

The collection type does not replace invariants. A `Set` only prevents duplicates according to `equals()`/`hashCode()`; if the business defines uniqueness by SKU while `OrderLine` equality includes quantity and unit price, two lines with the same SKU could still coexist in a Set. The Aggregate must check the exact uniqueness key defined by the business.

### 3.3. Methods Should Accept Meaningful Parameters

Instead of taking a positional index like `updateLine(int index, ...)`, use an identifier or key matching the model, such as `changeQuantity(Sku sku, Quantity quantity)`. A `List` index is a structural detail; SKU is a business concept.

If elements are child Entities with their own identity inside the Aggregate, `OrderLineId` can be used. If elements are Value Objects, the lookup key can be a value combination such as SKU. The choice depends on whether order lines have distinct identity and lifecycle in the domain.

## 4. Distinguishing Copies, Read-Only Views, and Internal References

There are several ways to expose collection data externally. They behave differently and should be chosen deliberately.

### 4.1. Returning a Mutable Reference: Unsafe

```java
public List<OrderLine> lines() {
    return lines;
}
```

Callers can add, remove, or replace elements without going through the Aggregate Root. This leaks internal structure and breaks invariant control.

### 4.2. Returning an Unmodifiable View

```java
import java.util.Collections;

public List<OrderLine> linesView() {
    return Collections.unmodifiableList(lines);
}
```

`Collections.unmodifiableList()` creates a view that prevents callers from mutating through that view. However, it is a **live view**: if the Aggregate later mutates its internal collection, callers holding the view observe the new changes. It also only protects operations through the wrapper; if another mutable reference to the underlying collection leaks elsewhere, the collection can still be mutated.

An unmodifiable view fits when the API wants to expose a read-only view always reflecting current state and the view's lifecycle is controlled. It is not a snapshot.

### 4.3. Returning an Immutable Copy

```java
public List<OrderLine> lines() {
    return List.copyOf(lines);
}
```

`List.copyOf()` produces a list that cannot be modified via the returned reference. This list is a point-in-time snapshot at the call site: subsequent changes inside the Aggregate do not alter the list held by the caller.

This is usually the clearest option for small or medium collections when callers need to read point-in-time state. Copying incurs cost proportional to element count, so weigh it for large collections or high-frequency queries.

### 4.4. Shallow Copy vs. Deep Immutability

`List.copyOf()` only protects the list structure. It does not automatically make the elements inside immutable. If elements are mutable objects, callers can still mutate those objects and indirectly alter state held by the Aggregate.

For example, if `OrderLine` has a `setQuantity()` setter, a snapshot of the list still holds references to those exact mutable `OrderLine` instances. Callers could call the setter and violate invariants even though they cannot add or remove list elements.

Therefore, combine two safeguards:

- Do not expose mutable collection structure.
- Use immutable Value Objects for elements when appropriate for the model, or expose read-only projections/DTOs when displaying data.

### 4.5. Do Not Return `subList()` or Streams Tied to the Internal Collection

`List.subList()` is normally a view backed by the original list, not an independent snapshot. Returning `lines.subList(...)` directly can expose coupling to the internal collection and cause unpredictable behavior when the list changes.

Similarly, avoid returning a `Stream` or `Iterator` whose traversal relies directly on the internal mutable collection. If callers need to stream a snapshot, create the snapshot first and stream over that snapshot:

```java
import java.util.stream.Stream;

public Stream<OrderLine> lineStream() {
    return List.copyOf(lines).stream();
}
```

In many cases, returning `List.copyOf(lines)` is simpler and clearer than creating a dedicated stream API.

## 5. Immutable Value Objects Help Protect Collection Elements

Encapsulating the collection is not enough if elements can still be mutated from outside. Value Objects are a natural choice for elements defined by value without needing separate identity.

For example, an order line can be modeled as a record:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

record Sku(String value) {
    Sku {
        Objects.requireNonNull(value, "sku");
        value = value.trim();
        if (value.isEmpty()) {
            throw new IllegalArgumentException("SKU cannot be blank");
        }
    }
}

record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
    }
}

record Money(BigDecimal amount, Currency currency) {
    Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount cannot be negative");
        }
        amount = amount.stripTrailingZeros();
    }
}

record OrderLine(Sku sku, Quantity quantity, Money unitPrice) {
    OrderLine {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(quantity);
        Objects.requireNonNull(unitPrice);
    }

    OrderLine withQuantity(Quantity newQuantity) {
        return new OrderLine(sku, newQuantity, unitPrice);
    }
}
```

`OrderLine` is an immutable record. When changing quantity, the Aggregate creates a new `OrderLine` replacing the old element. `Sku`, `Quantity`, and `Money` are also immutable values in this example, so a list snapshot exposes no backdoor for mutating state through elements.

Rules for non-negative amounts and positive quantities are assumptions for sales order lines. Another bounded context might need negative amounts for adjustment entries or zero quantity for inventory counts. Do not share a single Value Object if domain rules differ.

## 6. Complete Example: Order Aggregate Controlling an Order-Line Collection

Suppose Ordering has these rules:

- `Order` is the Aggregate Root and holds the order-line collection.
- A SKU appears at most once in an order.
- Only `DRAFT` orders can modify order lines.
- An order transitions to `PLACED` only when it has at least one order line.
- Each line's quantity is always greater than 0.

The design below keeps the collection private, copies input data, returns an immutable snapshot on read, and modifies the collection only through `Order` behaviors.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

record OrderId(UUID value) {
    OrderId {
        Objects.requireNonNull(value);
    }
}

enum OrderStatus {
    DRAFT,
    PLACED
}

final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    Order(OrderId id, Collection<OrderLine> initialLines) {
        this.id = Objects.requireNonNull(id);
        Objects.requireNonNull(initialLines);

        // Do not retain caller-owned collection reference.
        for (OrderLine line : List.copyOf(initialLines)) {
            addLine(line);
        }
    }

    public OrderId id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    // Return immutable snapshot; callers cannot modify internal collection.
    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public int lineCount() {
        return lines.size();
    }

    public void addLine(OrderLine line) {
        ensureDraft();
        Objects.requireNonNull(line);

        if (indexOf(line.sku()) >= 0) {
            throw new IllegalArgumentException("SKU already exists in order");
        }

        lines.add(line);
    }

    public void changeQuantity(Sku sku, Quantity newQuantity) {
        ensureDraft();
        Objects.requireNonNull(sku);
        Objects.requireNonNull(newQuantity);

        int index = indexOf(sku);
        if (index < 0) {
            throw new IllegalArgumentException("Order line not found");
        }

        OrderLine current = lines.get(index);
        lines.set(index, current.withQuantity(newQuantity));
    }

    public boolean removeLine(Sku sku) {
        ensureDraft();
        Objects.requireNonNull(sku);

        int index = indexOf(sku);
        if (index < 0) {
            return false;
        }

        lines.remove(index);
        return true;
    }

    public void place() {
        ensureDraft();
        if (lines.isEmpty()) {
            throw new IllegalStateException("Order must have at least one line");
        }
        status = OrderStatus.PLACED;
    }

    private int indexOf(Sku sku) {
        for (int i = 0; i < lines.size(); i++) {
            if (lines.get(i).sku().equals(sku)) {
                return i;
            }
        }
        return -1;
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can modify lines");
        }
    }
}
```

Key points in the example:

- `lines` is `private final`: the collection reference cannot be swapped from outside, yet the Aggregate can still update it internally.
- The constructor accepts a `Collection` and copies it before processing. Callers modifying the original collection after creating `Order` will not mutate the order.
- `lines()` returns `List.copyOf(lines)`, never exposing the internal mutable reference.
- `OrderLine` is immutable, so the list snapshot exposes no mutable child objects.
- `addLine()`, `changeQuantity()`, and `removeLine()` check state and unique keys before mutating.
- `place()` protects the invariant that an order must have at least one line before transitioning state.

In a real system, domain events like `OrderPlaced`, authorization checks, total calculation, and optimistic locking can be added. Those additions follow Ordering's model and workflow; they do not change the principle that the Aggregate Root controls collection updates.

## 7. Copying Input Data: Avoiding Aliasing from Callers

Not only outputs risk exposing a collection. A constructor or method taking a collection from a caller can also inadvertently retain an external mutable reference.

Dangerous example:

```java
final class ShoppingCart {
    private final List<CartLine> lines;

    ShoppingCart(List<CartLine> lines) {
        this.lines = lines; // Retains the caller's reference as-is.
    }
}
```

The caller still holds the original list and can mutate it after `ShoppingCart` is created:

```java
List<CartLine> input = new ArrayList<>();
ShoppingCart cart = new ShoppingCart(input);

input.clear(); // Can alter the collection inside cart.
```

A safer approach is copying the collection:

```java
ShoppingCart(Collection<CartLine> lines) {
    this.lines = new ArrayList<>(lines);
}
```

Copying the structure prevents callers from adding or removing elements via the original list. However, if `CartLine` is mutable, both collections still point to the same child objects. Use immutable elements or deep copy with domain semantics when truly needed.

`List.copyOf(input)` can also produce an unmodifiable copy. If the Aggregate needs to mutate its internal collection, create `new ArrayList<>(input)` to own a private mutable collection; if the collection itself only needs to be immutable, `List.copyOf(input)` can be kept.

## 8. Updating Elements: Replacing Values Instead of Mutating Child Objects

When elements are immutable Value Objects, updating an element means creating a new value and replacing the old element inside the Aggregate Root.

```java
OrderLine current = lines.get(index);
OrderLine updated = current.withQuantity(newQuantity);
lines.set(index, updated);
```

Callers cannot hold onto a reference to `current` and mutate its quantity. The Aggregate can validate before replacing and guarantee rules on status, unique keys, or total quantity.

If an element is a child Entity with its own identity, it can have state-changing methods. Still, external callers must go through the Aggregate Root to obtain or manipulate the child Entity within the consistency boundary. Do not return mutable child Entities to arbitrary code if mutating them could break the Aggregate's invariants.

For example, instead of:

```java
OrderLine line = order.getLine(sku);
line.setQuantity(new Quantity(4));
```

use:

```java
order.changeQuantity(sku, new Quantity(4));
```

The Aggregate Root method can check order status, quantity, purchase limits, and related rules before updating.

## 9. Reading Large Collections Without Copying Everything

`List.copyOf()` is easy to understand and works well for small or medium collections. However, if an Aggregate holds tens of thousands of elements and read APIs are called constantly, creating full snapshots can consume memory and CPU.

First, revisit the model:

- Does the collection genuinely belong to the same consistency boundary?
- Must all elements be loaded to protect the invariants of an operation?
- Could the elements be separate Aggregates referenced by ID?
- Does the caller really need the entire collection, or just a query, a page of data, or a projection?

An Aggregate should not become an unbounded container. If a collection grows without limit, consider splitting elements into separate Aggregates, querying via repositories, or building read models for screens and reports.

### 9.1. Provide Targeted Queries

Instead of always returning the entire collection, an Aggregate can provide small queries without exposing internal structure:

```java
public boolean containsSku(Sku sku) {
    return indexOf(sku) >= 0;
}

public int lineCount() {
    return lines.size();
}

public Optional<OrderLine> lineFor(Sku sku) {
    int index = indexOf(sku);
    return index < 0 ? Optional.empty() : Optional.of(lines.get(index));
}
```

This example is safe because `OrderLine` is immutable. If elements were mutable, `lineFor()` would need to return an immutable projection or an appropriate copy rather than a mutable reference.

For paginated queries or complex searches, consider a query service/read model instead of turning the Aggregate Root into a general-purpose query API.

### 9.2. When to Use an Unmodifiable View?

If a collection is small, only a read-only view is needed, and callers do not hold onto the view for long, an unmodifiable view can fit. If callers need a stable snapshot, use a copy. If a collection is very large, avoid copying everything and provide targeted queries/projections.

There is no single collection-return strategy suited to every case. The choice depends on size, lifecycle, element immutability, read frequency, and API contracts.

## 10. Collections, Aggregate Boundaries, and Consistency

Having a collection inside a class does not automatically mean all elements belong to the same Aggregate. An Aggregate is determined by invariants that must be protected as one consistency unit, not by object graph structure.

For example, `Order` can own its order lines because total amount, quantities, and ordering status must be validated together when confirming an order. Yet millions of transaction log records or shipment tracking events do not need to live inside the Order Aggregate.

Ask:

- Which elements must change together to uphold invariants?
- Who is the single entry point for changing them?
- Must the rule be protected inside one transaction?
- Are collection size and lifecycle bounded?
- Do any elements actually have independent identity and lifecycle?

If a collection grows too large or unrelated operations contend over the same Aggregate Root, the Aggregate boundary may be too wide. When split, Aggregates can reference each other by ID and coordinate via domain events or application services under appropriate consistency rules.

## 11. Persistence and ORMs: Do Not Let Frameworks Break Encapsulation

ORMs like JPA/Hibernate commonly use managed collections (persistent collections) to track changes. That does not mean the domain model must expose mutable collections to application code.

Several principles:

- Keep collection fields `private` and configure the ORM to use field access where appropriate.
- Do not create public collection setters just for framework binding.
- Let the Aggregate Root expose add/remove methods that enforce invariants.
- Avoid letting application services manipulate persistent collections directly.
- Ensure constructors, factories, and ORM reconstitution do not produce states violating invariants.
- Use appropriate transactions and concurrency mechanisms when multiple requests can update the same Aggregate.

For example, `@OneToMany` can map `Order`'s internal collection while the domain API still exposes only `addLine()` and `removeLine()`. Annotation and constructor details depend on the ORM, while the domain model's access boundaries must remain clear.

### 11.1. Optimistic Locking and Concurrent Updates

Encapsulation prevents callers from mutating collections arbitrarily, but it alone does not solve two transactions loading the same Aggregate and updating concurrently. If both add lines or change quantities, the system needs conflict detection—such as optimistic locking with a version field—or an appropriate locking mechanism.

When saving an Aggregate, the transaction must ensure changes are written under the chosen consistency policy. Do not assume `ArrayList` or `List.copyOf()` makes an object thread-safe. Aggregates are typically handled within a transaction scope; cross-request synchronization is the responsibility of the persistence layer or coordination mechanism.

### 11.2. Do Not Let DTOs or Serializers Mutate Aggregates Directly

Some frameworks can bind JSON directly onto fields or setters. If a request contains `lines`, deserializing straight into an internal collection can bypass business behaviors.

Convert input data into commands or DTOs, then have the application service invoke Aggregate Root methods. Similarly, when returning data via an API, construct response DTOs or read projections instead of directly serializing mutable object graphs.

## 12. Testing Collection Encapsulation

Tests should prove callers cannot alter internal state outside the business API and that Aggregate behaviors continue to enforce invariants.

Example with JUnit:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderTest {
    @Test
    void changingInputCollectionDoesNotChangeOrder() {
        List<OrderLine> input = new ArrayList<>();
        input.add(sampleLine("SKU-1", 2));

        Order order = new Order(sampleOrderId(), input);
        input.clear();

        assertEquals(1, order.lineCount());
    }

    @Test
    void returnedSnapshotCannotChangeOrderCollection() {
        Order order = orderWithLine("SKU-1", 2);
        List<OrderLine> snapshot = order.lines();

        assertThrows(UnsupportedOperationException.class, snapshot::clear);
        assertEquals(1, order.lineCount());
    }

    @Test
    void snapshotDoesNotChangeWhenAggregateChangesLater() {
        Order order = orderWithLine("SKU-1", 2);
        List<OrderLine> oldSnapshot = order.lines();

        order.changeQuantity(sku("SKU-1"), quantity(4));

        assertEquals(2, oldSnapshot.get(0).quantity().value());
        assertEquals(4, order.lines().get(0).quantity().value());
    }

    @Test
    void cannotAddDuplicateSku() {
        Order order = orderWithLine("SKU-1", 2);

        assertThrows(IllegalArgumentException.class,
            () -> order.addLine(sampleLine("SKU-1", 3)));
    }

    @Test
    void cannotChangePlacedOrder() {
        Order order = orderWithLine("SKU-1", 2);
        order.place();

        assertThrows(IllegalStateException.class,
            () -> order.removeLine(sku("SKU-1")));
    }
}
```

Helpers `sampleLine`, `sampleOrderId`, `orderWithLine`, `sku`, and `quantity` in this snippet are shared test-suite factory helpers. Real tests should also cover constructors receiving collections with duplicate elements, commands updating nonexistent SKUs, invalid quantities, and preventing placing empty orders.

What needs testing is not only `UnsupportedOperationException`. You must prove that mutating the input collection, output snapshot, or child objects cannot put the Aggregate into an invalid state.

## 13. Common Mistakes

- **Returning mutable collections directly:** callers can bypass the Aggregate Root and break invariants.
- **Using an unmodifiable view while assuming it is a snapshot:** the view still reflects future internal changes.
- **Using `List.copyOf()` with mutable elements:** callers can still mutate shared child objects.
- **Retaining the caller's input collection:** callers can mutate data after the Aggregate is constructed.
- **Using a setter to replace the entire collection:** obscures business intent and validation checks.
- **Allowing direct mutation of child elements:** changes bypass the Aggregate Root.
- **Choosing a Set without defining equality by business key:** business duplicates can still slip into the collection.
- **Using list index as a domain identifier:** positions in a list shift when elements are added or removed.
- **Copying massive collections on every read:** wastes memory and CPU; consider queries/projections or revisiting Aggregate Boundaries.
- **Putting all elements into one Aggregate:** bloats object graphs and transactions and creates needless update contention.
- **Believing private collections make objects thread-safe:** concurrency still requires transactions and conflict control.
- **Letting ORMs or serializers write straight into collections:** frameworks can bypass domain behavior if mappings are uncontrolled.

## 14. Checklist for Designing Collections in an Aggregate

Before finalizing an Aggregate with collections, verify:

- [ ] Collections are kept private and no internal mutable reference is exposed.
- [ ] Constructors or factories copy input collections when independent ownership is needed.
- [ ] Elements are immutable Value Objects or controlled as child Entities.
- [ ] Read APIs clearly distinguish returning snapshots, unmodifiable views, or projections.
- [ ] Update APIs express business behavior instead of providing generic setters.
- [ ] The Aggregate Root checks state and invariants before mutating.
- [ ] Unique keys and duplication rules accurately reflect business semantics.
- [ ] Editing elements uses domain keys or identities, not list indices if indices carry no business meaning.
- [ ] Collection size and consistency scope are bounded sensibly.
- [ ] ORMs, serializers, and application services do not bypass the Aggregate Root.
- [ ] Transactions and optimistic locking handle concurrent updates when needed.
- [ ] Tests verify callers cannot alter Aggregate state via inputs, outputs, or child elements.

## 15. Self-Check Questions

1. Why must the Aggregate Root control adding, editing, and removing elements in a collection?
2. How can returning a mutable `List` directly break invariants?
3. How does `Collections.unmodifiableList()` differ from `List.copyOf()` in live-view vs. snapshot behavior?
4. Why is `List.copyOf()` insufficient if internal elements are mutable?
5. When accepting a collection from a caller in a constructor, why is copying necessary?
6. Why do `addLine()` and `changeQuantity()` express intent better than `getLines().add()` or `setLines()`?
7. When should you use List, Set, or Map for collections in an Aggregate?
8. Why should positional indices not be used as business identifiers for elements?
9. When a collection becomes very large, what options should be considered besides copying everything?
10. What problem does collection encapsulation solve, and why are transactions or optimistic locking still needed for concurrent updates?

## Conclusion

Collections inside an Aggregate are part of the state that the Aggregate Root must control. Keeping collections private, copying input data, returning appropriate snapshots or read-only views, and using immutable elements prevent external code from modifying state without passing through business rules.

All changes should be expressed as behaviors such as adding an order line, changing a quantity, or removing an element. The Aggregate Root checks invariants before updating and keeps state consistent. When collections grow large or have independent lifecycles, revisit Aggregate Boundaries and use appropriate queries/projections or separate Aggregates. The goal is to protect the domain model with an API that is clear, intuitive, and hard to misuse.
