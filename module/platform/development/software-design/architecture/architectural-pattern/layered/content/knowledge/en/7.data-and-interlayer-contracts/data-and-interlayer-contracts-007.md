# Controlling object mutability and avoiding mutable state leaks

In a layered application, an object often passes through several components: the controller receives data, the application service orchestrates the use case, the domain enforces rules, and the repository persists state. If one layer hands a mutable object directly to another layer, the receiver can accidentally alter the data without going through the owner's rules. This bug is often hard to track down because the state-mutating code can sit far away from where the object was created.

This lesson belongs to the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED`, focusing on how to organize software using layered architecture. In the chapter **Data and contracts between layers**, we explore how to control object mutability, encapsulate state, and design data contracts so each component only has authority to modify what it genuinely owns.

## What is a mutable state leak?

An object has mutable state when its contents can be changed after creation. Common examples include `ArrayList`, `HashMap`, arrays, `Date`, or an entity with public setters. A leak occurs when a component exposes a reference to that internal state externally. The receiver holds the reference and can mutate the underlying data without invoking the owning object's controlling methods.

Simple example:

```java
class ShoppingCart {
    private final List<CartLine> lines = new ArrayList<>();

    public List<CartLine> getLines() {
        return lines;
    }
}
```

The code looks like it only reads the list, yet `getLines()` returns the internal `ArrayList` instance itself. Anywhere receiving the list can call `clear()`, `remove()`, or `add()`:

```java
ShoppingCart cart = new ShoppingCart();
cart.getLines().clear(); // Directly mutates internal state of the shopping cart
```

If `ShoppingCart` must ensure the cart is non-empty or that every line has a positive quantity, direct mutation like this can break those rules. The object loses control over its own state.

The risk is not limited to collections. A layer can hold a reference to an array, a mutable date/time object, a nested map, or an ORM entity. Whenever two components hold references to the same mutable object, they can inadvertently share mutation rights.

## Mutation authority must belong where rules are protected

A useful principle is that only the component owning a piece of state may modify that state, through operations with business meaning. Other layers request an action or read a snapshot of data; they must not arbitrarily mutate internal fields.

```mermaid
flowchart TD
    A[Controller / API] -->|Immutable command| B[Application service]
    B -->|Invokes permitted behavior| C[Domain aggregate]
    C -->|Protects invariants and updates state| C
    B -->|Saves aggregate| D[Repository]
    D --> E[(Database)]
    B -->|DTO / read model| A
```

The controller should not hold a mutable reference to an entity to edit directly. The application service orchestrates commands. The domain aggregate protects invariants and changes state only via its methods. The repository handles persistence. When returning data outward, the application uses appropriate DTOs or read models instead of letting callers operate directly on aggregates.

This does not mean every object in the program must be immutable. An aggregate may need to change state over its lifecycle. What must be controlled is who has the authority to mutate and through which paths mutations occur.

## Encapsulating state inside domain objects

The example below keeps the order lines list private. External callers can only add lines through `addLine`, where the object validates state and input data:

```java
public record OrderLine(UUID productId, int quantity, Money unitPrice) {
    public OrderLine {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }
    }
}
```

```java
public final class Order {
    private final UUID id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public Order(UUID id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    public UUID id() {
        return id;
    }

    public OrderStatus status() {
        return status;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public void addLine(OrderLine line) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only draft orders can be modified");
        }
        lines.add(Objects.requireNonNull(line, "line"));
    }

    public void confirm() {
        if (lines.isEmpty()) {
            throw new IllegalStateException("Cannot confirm an empty order");
        }
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is not in draft state");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

`lines` is a mutable list inside `Order`, yet no getter returns the original reference. `lines()` returns an unmodifiable structural copy. `OrderLine` elements are records holding immutable values in this example, so callers cannot mutate an order line through the returned elements either.

Meaningful changes like adding a line or confirming an order happen through `Order` methods. This enables the aggregate to check current state and maintain invariants. In a real system, there may also be methods to remove lines, adjust quantities, or compute totals; each method must enforce its corresponding rules.

## Defensive copies and unmodifiable collections

There are two common ways to prevent receivers from modifying the underlying collection, though their behaviors differ:

```java
public List<OrderLine> unmodifiableView() {
    return Collections.unmodifiableList(lines);
}

public List<OrderLine> snapshot() {
    return List.copyOf(lines);
}
```

`Collections.unmodifiableList(lines)` creates a view that disallows the receiver from calling mutating operations through that view. However, the view still reflects mutations made to the underlying list. If `Order` adds a new line, a party holding the view will see the new line.

`List.copyOf(lines)` creates an unmodifiable list detached from the original list structure at call time. If `Order` modifies its list afterward, the earlier snapshot does not change automatically. This suits contracts requiring callers to receive a point-in-time snapshot of data.

Both approaches above only protect collection structure shallowly. If elements inside remain mutable, receivers can still modify those elements. For example:

```java
List<MutableLine> snapshot = List.copyOf(lines);
snapshot.get(0).setQuantity(0); // Still mutates the element if MutableLine has setters
```

To prevent deep leaks, use immutable elements or map to immutable DTOs. When returning nested structures, inspect both outer collections and inner child objects, maps, lists, or arrays.

## Shallow immutability vs. deep immutability in Java

`final` only prevents reassigning the reference variable; it does not make the referenced object immutable:

```java
private final List<String> tags = new ArrayList<>();
```

The `tags` variable cannot point to another list, yet items can still be added to or removed from the list. Similarly, `record` automatically generates accessors, but does not automatically copy or make mutable objects passed into it immutable.

For example, a record accepting a list should create a copy in its constructor:

```java
public record OrderSummary(UUID orderId, List<String> productNames) {
    public OrderSummary {
        Objects.requireNonNull(orderId, "orderId");
        productNames = List.copyOf(productNames);
    }
}
```

Once created, callers cannot modify the internal list via the original list or the accessor. This example is safe because `String` is immutable. If `productNames` contained mutable objects, each element would also need to be copied or converted.

For arrays or mutable types like `Date`, copy both on input and on output:

```java
public final class DocumentPayload {
    private final byte[] content;

    public DocumentPayload(byte[] content) {
        this.content = content.clone();
    }

    public byte[] content() {
        return content.clone();
    }
}
```

If you only clone in the constructor and return the internal array directly from the accessor, callers can still mutate the contents after retrieving it. Copying in both directions protects the state. For dates and times, prefer immutable types like `Instant`, `LocalDate`, or `OffsetDateTime` instead of `Date` when the contract permits.

## Designing interlayer contracts with DTOs and commands

DTOs allow communication layers to receive and return data under clear contracts without exposing internal entities. Requests describe data the caller is allowed to provide; commands describe requests the application layer must execute; responses or read models hold data to present.

```java
public record AddOrderLineRequest(UUID productId, int quantity) {}

public record AddOrderLineCommand(UUID productId, int quantity) {
    public AddOrderLineCommand {
        Objects.requireNonNull(productId, "productId");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }
    }
}

public record OrderLineResponse(UUID productId, int quantity, String unitPrice) {}

public record OrderResponse(UUID orderId, String status, List<OrderLineResponse> lines) {
    public OrderResponse {
        lines = List.copyOf(lines);
    }
}
```

The controller can map the request into a command and build the response from query results:

```java
@PostMapping("/orders/{orderId}/lines")
ResponseEntity<Void> addLine(
        @PathVariable UUID orderId,
        @Valid @RequestBody AddOrderLineRequest request) {

    addOrderLine.handle(
        orderId,
        new AddOrderLineCommand(request.productId(), request.quantity())
    );
    return ResponseEntity.noContent().build();
}
```

The client sends the necessary data to request an action. The application service loads the aggregate, calls `order.addLine(...)`, and persists the changes. The client does not send the entire entity with every internal field and ask the system to overwrite it. Accepting an entity directly from JSON can introduce mass assignment vulnerabilities: callers submit extra fields like `status`, `approvedBy`, or `creditLimit` that they are not authorized to change.

Responses should also be deliberate representations. Avoid returning JPA entities directly over HTTP: serializers can expose internal fields, trigger lazy loading, or cause circular references. Mapping to DTOs lets you control which fields are exposed and which data types belong to the API contract.

## Repositories also need to control references

Repositories typically return aggregates or data objects. If a repository returns a reference to an entity managed by the persistence context, the caller can mutate fields and cause data changes to be flushed when the transaction completes. That may be valid when the caller is executing a use case permitted to modify the aggregate, but it becomes dangerous if the reference is passed to a read-only component.

For update flows, the application service should load the aggregate, call business methods, and let the repository save state after rules are applied. For read-only flows, projections or read models containing only display data can be used. A read-only DTO should never hold references to internal mutable entities.

Example mapping an aggregate to a read model:

```java
public OrderResponse toResponse(Order order) {
    List<OrderLineResponse> lines = order.lines().stream()
        .map(line -> new OrderLineResponse(
            line.productId(),
            line.quantity(),
            line.unitPrice().toString()
        ))
        .toList();

    return new OrderResponse(
        order.id(),
        order.status().name(),
        lines
    );
}
```

`OrderResponse` contains only presentation values. Modifying the list the caller originally used to create the response does not change the internal list because the constructor used `List.copyOf`. Element types are also records holding immutable values in this example.

## Common design mistakes

| Practice | Risk | Appropriate remedy |
|---|---|---|
| Getter returns internal `ArrayList` directly | Callers can add, remove, or alter structure | Return a snapshot or unmodifiable view; prefer immutable elements |
| Using only `final` on collection fields | Reference is fixed but contents remain mutable | Combine encapsulation, copying, and behavioral APIs |
| Putting a mutable list inside a record without copying | Callers can mutate the list after creating the record | Copy in compact constructor and inspect nested elements |
| Returning JPA entities directly via API | Field leaks, lazy loading, and unintended updates | Map to a response DTO or projection |
| Request carries full entity with public setters | Clients can update fields they are not allowed to modify | Use commands containing only permitted mutable fields |
| Using `Collections.unmodifiableList` assuming it is a snapshot | View still reflects changes to the underlying list | Use `List.copyOf` when a snapshot is required |

## Testing against state leaks

Tests should verify that callers cannot mutate internal state through read contracts:

```java
@Test
void returnedLinesCannotModifyOrderState() {
    Order order = new Order(UUID.randomUUID());
    order.addLine(new OrderLine(productId, 2, unitPrice));

    List<OrderLine> exposed = order.lines();

    assertThrows(UnsupportedOperationException.class, exposed::clear);
    assertEquals(1, order.lines().size());
}
```

For snapshots, also verify that a received list does not change as the aggregate continues mutating:

```java
@Test
void returnedLinesAreSnapshot() {
    Order order = new Order(UUID.randomUUID());
    order.addLine(firstLine);

    List<OrderLine> snapshot = order.lines();
    order.addLine(secondLine);

    assertEquals(1, snapshot.size());
    assertEquals(2, order.lines().size());
}
```

Beyond domain object unit tests, test request/response contracts: internal fields cannot be overwritten unexpectedly via requests, responses do not hold entities or mutable collections, and application services invoke only valid mutating methods. Persistence integration tests can confirm state is saved only after the use case completes in accordance with rules.

## Choosing the right level of protection

Encapsulation and copying help control mutability, but they come with costs. Copying large collections repeatedly consumes memory and CPU; creating too many duplicate DTOs increases mapping code. Do not copy every object mechanically. Identify boundaries where data is shared, who owns the state, and whether receivers need a snapshot or merely read access.

For small datasets, `List.copyOf` or immutable records are usually simple and efficient. For large datasets, projections, cursors, or dedicated read APIs can avoid copying everything. For aggregates that need to mutate, keep mutable state internal and expose controlled behavioral methods. For contracts across layers or over the network, favor commands and DTOs with clear values while avoiding leaking internal references outward.

In layered architecture, controlling mutability is part of contract design: the layer owning data protects invariants; calling layers receive read access or request actions via published APIs; repositories and adapters transfer data deliberately across boundaries. This ensures a state change cannot silently occur somewhere without responsibility for validating it.
