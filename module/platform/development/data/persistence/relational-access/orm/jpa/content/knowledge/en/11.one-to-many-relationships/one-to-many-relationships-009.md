# Preventing Infinite Loops When Representing Bidirectional Graphs in JPA One-to-Many Relationships

## 1. The Problem: Object Graphs Have Cycles, Whereas JSON Is Usually a Tree

In JPA, a **bidirectional one-to-many** relationship allows a parent entity to hold a list of child entities while each child entity references back to the parent entity. For example, an order has many order lines; each order line knows which order it belongs to:

~~~text
PurchaseOrder
  ├── id = 100
  └── lines = [OrderLine #1, OrderLine #2]
                  │             │
                  └── order ─────┴──> PurchaseOrder #100
~~~

This graph has **completely valid reference cycles** in Java. However, when program code tries to represent the entire object by following every attribute, it can loop:

~~~text
order
  -> order.lines[0]
  -> order.lines[0].order
  -> order.lines[0].order.lines[0]
  -> order.lines[0].order.lines[0].order
  -> ...
~~~

This phenomenon easily arises when:

- Returning JPA entities directly from a REST API and letting Jackson serialize them to JSON.
- Writing custom recursive methods to convert entities into Maps, XML, or JSON.
- Auto-generating **`toString()`** on both sides of the relationship, then logging or debugging.
- Auto-generating **`equals()` / `hashCode()`** across all attributes, causing comparisons to walk the bidirectional relationship.
- Rendering, logging, or diagramming tools attempt to traverse the entire graph without tracking visited objects.

Symptoms can include **`StackOverflowError`**, serialization exceptions, nesting-depth errors, or queries loading excessive data. Exact messages depend on Jackson, the provider, modules, and traversal logic.

> **A bidirectional JPA relationship itself is not a bug.** The failure occurs when a representation algorithm tries to expand every edge of a **cyclic graph** into an infinitely nested structure. You must define the output shape and traversal stopping points explicitly.

## 2. How Are Bidirectional Relationships Mapped in JPA?

A common relationship consists of:

- **@OneToMany(mappedBy = "order")** on the parent side: list of order lines.
- **@ManyToOne** on the child side: reference back to the order, normally the side owning the foreign key.
- **@JoinColumn(name = "order_id")** on the child side: physical foreign key column in the order lines table.

Database-layer diagram:

~~~text
purchase_orders                     purchase_order_lines
----------------                   --------------------
id (PK)          <---------------- order_id (FK)
order_number                       id (PK)
                                   sku
                                   quantity
~~~

In the database, the relationship is typically **a single foreign key from the child table to the parent table**. JPA provides references on both sides so Java code can navigate conveniently, without requiring two physical foreign key columns. **`mappedBy`** indicates that the parent-side collection mirrors the relationship owned by the **`order`** field on the child.

### 2.1. `PurchaseOrder` Entity

~~~java
package com.example.orders;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
        // Constructor for JPA
    }

    public PurchaseOrder(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(OrderLine line) {
        if (line == null) {
            throw new IllegalArgumentException("line must not be null");
        }
        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalStateException("line belongs to another order");
        }
        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.attachToOrder(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.attachToOrder(null);
        }
    }
}
~~~

### 2.2. `OrderLine` Entity

~~~java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order_lines")
public class OrderLine {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {}

    public OrderLine(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    void attachToOrder(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

The example intentionally uses the table name **purchase_orders** instead of **order**, because `ORDER` is a reserved keyword in SQL. ID generation setup, dependencies, persistence unit initialization, and transactions are assumed to exist in the application.

**CascadeType.ALL** and **orphanRemoval = true** are appropriate choices only when order lines belong to the order's lifecycle, not requirements of bidirectional relationships themselves. If a child entity can belong to multiple aggregates or live independently, adjust cascade and orphan removal to match business rules.

### 2.3. Both Sides Must Stay Synchronized in Memory

After creation:

~~~java
PurchaseOrder order = new PurchaseOrder("PO-2026-001");
OrderLine line = new OrderLine("SKU-100", 2);

order.addLine(line);

System.out.println(order.getLines().contains(line)); // true
System.out.println(line.getOrder() == order);          // true
~~~

The **`addLine()`** method updates both the **`order.lines`** collection and the **`line.order`** reference. This keeps the object model consistent in memory and respects **`OrderLine.order`** being the side owning the foreign key.

If a design allowed calling **`order.getLines().add(line)`** directly without setting **`line.order`**, the foreign key might not be persisted as intended. Conversely, setting only **`line.order`** without updating the parent collection leaves the in-memory Java model out of sync until reloaded.

Key point: **keeping both sides of a relationship consistent** and **preventing recursion when representing data** are two separate concerns. Do not remove the reverse reference from entities just to hide JSON bugs if business logic truly needs bidirectional navigation.

## 3. When Does Infinite Looping Occur?

### 3.1. Returning Entities Directly from a REST Controller

In Spring Web, a controller might be written as:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderRepository repository;

    public OrderController(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    public PurchaseOrder getOrder(@PathVariable Long id) {
        return repository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"
            ));
    }
}
~~~

This snippet assumes **OrderRepository** is an appropriate JPA repository, Spring classes are imported, and Jackson is the JSON serializer. If the JSON serializer tries to serialize the full object from its getters, the structure it attempts to build is recursive:

~~~json
{
  "id": 100,
  "orderNumber": "PO-2026-001",
  "lines": [
    {
      "id": 900,
      "sku": "SKU-100",
      "quantity": 2,
      "order": {
        "id": 100,
        "orderNumber": "PO-2026-001",
        "lines": [
          {
            "id": 900,
            "order": "keeps cycling back to parent and child..."
          }
        ]
      }
    }
  ]
}
~~~

This is an **illustration of the traversal path**, not a real fully generated JSON output. Without a stopping mechanism, the serializer keeps bouncing from child to parent and back to child. Jackson may throw nesting depth errors, direct self-reference errors, or another serialization exception depending on version and configuration; custom traversals can overflow the stack.

### 3.2. `toString()` and Logging

Even without JSON output, **`toString()`** can traverse the graph:

~~~java
// Dangerous design example:
public String toString() {
    return "PurchaseOrder{lines=" + lines + "}";
}

// And on OrderLine:
public String toString() {
    return "OrderLine{order=" + order + "}";
}
~~~

When logging **`order.toString()`**, Java repeatedly invokes `OrderLine.toString()` and then `PurchaseOrder.toString()`. Loggers or debuggers inspecting objects can trigger the exact same loop.

Therefore, a `StackOverflowError` during **object logging** is not necessarily caused by Jackson or JPA. Check the stack trace to see if it passes through serialization, `toString`, `equals`/`hashCode`, or a custom traversal method.

### 3.3. `equals()` and `hashCode()`

An `equals()` comparing the full parent collection while the child's `equals()` compares the `order` field can cause mutual recursion. Similarly, parent `hashCode()` hashing `lines` while line `hashCode()` hashes `order` can loop infinitely.

This is also a risk of auto-generating `equals`/`hashCode` across all entity fields without excluding associations. Beyond `StackOverflowError`, accidentally traversing lazy associations can emit extra queries, degrade performance, or fail on detached entities.

### 3.4. Loops in Custom Algorithms

An object-graph visitor like this is unsafe on cyclic graphs:

~~~java
void visit(Object current) {
    for (Object related : relationshipsOf(current)) {
        visit(related);
    }
}
~~~

Even without Jackson, the algorithm needs a visited-object set or traversal depth/edge rules. When the goal is presenting business data, select the specific attributes to output rather than walking every reachable relationship.

## 4. Preferred Approach: Designing DTOs for APIs

For REST APIs requiring a clear output contract, a **Data Transfer Object (DTO)** is usually the most controllable way to represent a bidirectional JPA graph.

Instead of exposing raw entities:

~~~text
PurchaseOrder <--> OrderLine
~~~

define a finite JSON tree:

~~~text
OrderResponse
  ├── id
  ├── orderNumber
  └── lines[]
        ├── id
        ├── sku
        └── quantity
~~~

Each line in the response no longer embeds a **`PurchaseOrder`**. This **shapes returned data per use case**, without stripping relationships from entities or the database.

### 4.1. Defining Java DTOs

Example using Java records (Java 16+):

~~~java
package com.example.orders.api;

import java.util.List;

public record OrderLineResponse(
    Long id,
    String sku,
    int quantity
) {}

public record OrderResponse(
    Long id,
    String orderNumber,
    List<OrderLineResponse> lines
) {}
~~~

On older Java versions, use regular DTO classes with constructors and getters. DTOs need no `@Entity`, `@OneToMany`, or `@ManyToOne`. They describe **the data the API wants to return**, not the entire persistence mapping.

### 4.2. Mapping Entities to DTOs in the Service Layer

~~~java
package com.example.orders;

import com.example.orders.api.OrderLineResponse;
import com.example.orders.api.OrderResponse;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.List;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderQueryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public OrderResponse findOrder(long id) {
        List<PurchaseOrder> found = em.createQuery(
            "select distinct o from PurchaseOrder o " +
            "left join fetch o.lines where o.id = :id",
            PurchaseOrder.class
        ).setParameter("id", id)
         .getResultList();

        if (found.isEmpty()) {
            throw new IllegalArgumentException("Order not found");
        }

        PurchaseOrder order = found.get(0);
        List<OrderLineResponse> lineDtos = order.getLines().stream()
            .map(line -> new OrderLineResponse(
                line.getId(),
                line.getSku(),
                line.getQuantity()
            ))
            .toList();

        return new OrderResponse(
            order.getId(),
            order.getOrderNumber(),
            lineDtos
        );
    }
}
~~~

This snippet assumes Spring transaction manager, persistence unit, DTOs, and entities are configured properly. **`Stream.toList()`** requires Java 16+; `Collectors.toList()` can be used on older versions.

**`left join fetch`** loads `lines` within the query so the DTO can be constructed inside the transaction. This example fetches **a single order by ID**, not a recommendation to combine collection fetch joins with whole-table pagination: collection fetch joins plus pagination can yield unexpected results or poor performance depending on the provider. For large lists, consider projections, separate pagination, and appropriate loading strategies.

Notice one detail: the service **never reads `line.getOrder()`** when mapping to the DTO. The child-to-parent reference still exists on the entity, yet is omitted from JSON output.

### 4.3. Controller Returns Only the DTO

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQueryService service;

    public OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderResponse getOrder(@PathVariable long id) {
        return service.findOrder(id);
    }
}
~~~

Expected output:

~~~json
{
  "id": 100,
  "orderNumber": "PO-2026-001",
  "lines": [
    {
      "id": 900,
      "sku": "SKU-100",
      "quantity": 2
    },
    {
      "id": 901,
      "sku": "SKU-200",
      "quantity": 1
    }
  ]
}
~~~

The JSON terminates cleanly after each line's fields. There is no cycle because the DTO has no back-link to `OrderResponse`.

### 4.4. What If the API Needs a Link Back to the Parent?

You do not have to embed the whole parent. An order line DTO can include **`orderId`**:

~~~java
public record OrderLineDetailResponse(
    Long id,
    String sku,
    int quantity,
    Long orderId
) {}
~~~

When building the DTO from an entity, read **`line.getOrder().getId()`** inside an active transaction, or query the ID directly with a projection. The response looks like:

~~~json
{
  "id": 900,
  "sku": "SKU-100",
  "quantity": 2,
  "orderId": 100
}
~~~

An ID is a scalar value; it does not send the serializer back into the entire `PurchaseOrder`. This is usually a better way to represent links for APIs needing relationship context without expanding every entity.

## 5. Jackson Option: `@JsonIgnore`

If an application accepts returning entities directly in simple scenarios, you can break the serialization cycle using **`@JsonIgnore`** on one edge of the relationship. For example, keep `lines` in `PurchaseOrder` while ignoring `order` when serializing `OrderLine`:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnore;

@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
@JsonIgnore
private PurchaseOrder order;
~~~

When serializing `PurchaseOrder`, Jackson traverses `lines`, while each line skips outputting `order`. The JSON graph stays finite:

~~~json
{
  "id": 100,
  "orderNumber": "PO-2026-001",
  "lines": [
    { "id": 900, "sku": "SKU-100", "quantity": 2 }
  ]
}
~~~

**`@JsonIgnore` is a Jackson annotation**, not JPA. It controls which attributes Jackson sees; the association in the persistence context remains intact and JPA still saves the foreign key normally.

Considerations:

- The ignored field is omitted whenever serializing the entity under this configuration, even if an `OrderLine` detail endpoint wants to show its parent.
- Depending on annotation placement and Jackson setup, `@JsonIgnore` can affect both serialization and deserialization.
- Hiding a field from JSON does not make the field immutable or secure entity data access.
- If two endpoints need different shapes, DTOs are generally more flexible than constantly tweaking entity annotations.

### 5.1. `@JsonIgnoreProperties`

You can ignore one or more attributes with:

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties({"order"})
public class OrderLine {
    // JPA mappings as in earlier examples.
}
~~~

Or apply Jackson configuration on a reference whose fields should be restricted. Make sure it is placed accurately to avoid hiding unintended fields. If both sides must appear in different contexts, DTOs or view-based serialization setups are usually better.

Do not treat **`@JsonIgnoreProperties({"hibernateLazyInitializer", "handler"})`** as a fix for reference cycles. Those names relate to certain Hibernate proxies/internals; hiding them does not cut the **`order -> lines -> order`** path, and couples you to provider internals.

## 6. Jackson Option: `@JsonManagedReference` and `@JsonBackReference`

Jackson offers a pair of annotations tailored for parent–child relationships:

- **`@JsonManagedReference`** on the parent-to-child edge you want rendered.
- **`@JsonBackReference`** on the child-to-parent back edge. Jackson omits this back edge in the corresponding JSON.

Placement example on entities:

~~~java
// In PurchaseOrder
@OneToMany(mappedBy = "order", cascade = CascadeType.ALL, orphanRemoval = true)
@JsonManagedReference("order-lines")
private List<OrderLine> lines = new ArrayList<>();

// In OrderLine
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
@JsonBackReference("order-lines")
private PurchaseOrder order;
~~~

Required imports:

~~~java
import com.fasterxml.jackson.annotation.JsonManagedReference;
import com.fasterxml.jackson.annotation.JsonBackReference;
~~~

When serializing from `PurchaseOrder`, `lines` appears while `order` inside each line is skipped. The loop stops at the line. When deserializing supported structures, Jackson can also re-establish the back-reference to the owning object.

Typical output format:

~~~json
{
  "id": 100,
  "orderNumber": "PO-2026-001",
  "lines": [
    { "id": 900, "sku": "SKU-100", "quantity": 2 }
  ]
}
~~~

### 6.1. When Does This Fit?

The managed/back reference pair feels natural when JSON always flows **parent → child**, such as order containing lines, post containing comments, or department containing employees.

Limitations:

- In responses rooted at **`OrderLine`**, parent info is omitted via the field marked back-reference.
- An object with multiple bidirectional relationships needs distinct **logical reference names**, such as `"order-lines"` and `"invoice-lines"`, so Jackson tells the pairs apart.
- The back-reference typically must be a compatible object/bean property, not trivially applied to arbitrary collections or Maps on the inverse side.
- Do not slap `@JsonManagedReference` and `@JsonBackReference` everywhere just to silence exceptions without defining the API's data direction.
- This is a Jackson mechanism; XML serializers, GraphQL, or other exporters follow their own rules.

When an API needs to expose multiple traversal directions, locking entities to one managed/back reference setup can limit extensibility. DTOs still express each use case more precisely.

### 6.2. Two Bidirectional Relationships on the Same Entity

Suppose a `Task` has two collections: `comments` and `attachments`. If both pairs use Jackson's default logical name, conflicts can occur distinguishing back-references across multiple relationships.

Assign explicit names:

~~~java
@JsonManagedReference("task-comments")
private List<Comment> comments;

@JsonManagedReference("task-attachments")
private List<Attachment> attachments;
~~~

On `Comment`:

~~~java
@JsonBackReference("task-comments")
private Task task;
~~~

On `Attachment`:

~~~java
@JsonBackReference("task-attachments")
private Task task;
~~~

Each pair shares the exact same name. Never rename one side and forget the other.

## 7. Jackson Option: `@JsonIdentityInfo`

Instead of always dropping the back-link, Jackson can represent previously seen objects by **ID** using **`@JsonIdentityInfo`**.

Example on both entity classes:

~~~java
import com.fasterxml.jackson.annotation.JsonIdentityInfo;
import com.fasterxml.jackson.annotation.ObjectIdGenerators;

@Entity
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class PurchaseOrder {
    // id, orderNumber, lines, ...
}

@Entity
@JsonIdentityInfo(
    generator = ObjectIdGenerators.PropertyGenerator.class,
    property = "id"
)
public class OrderLine {
    // id, sku, quantity, order, ...
}
~~~

For a graph with stable IDs, Jackson can serialize the first occurrence of an object in full and subsequent references by ID. An illustrative result:

~~~json
{
  "id": 100,
  "orderNumber": "PO-2026-001",
  "lines": [
    {
      "id": 900,
      "sku": "SKU-100",
      "quantity": 2,
      "order": 100
    }
  ]
}
~~~

Here, `order` inside the line is the reference value **100**, so Jackson does not expand it into a full `PurchaseOrder` again.

### 7.1. Advantages

- Preserves the fact that the child references the parent.
- Represents an **object-identity graph** rather than strictly a tree.
- Can help when multiple objects share the same target entity.

### 7.2. Limitations and Risks

- **IDs of new entities** may still be null before persist/flush or key generation. A generator based on `"id"` requires valid values to identify objects consistently.
- `PurchaseOrder` and `OrderLine` IDs might collide numerically; when using identity annotations, check scope and how Jackson tracks object IDs under your actual configuration.
- JSON can emit a **full object on first visit** and a **bare ID later**, forcing clients to parse two shapes depending on traversal order.
- Hibernate proxies, lazy collections, complex cycles, and identity handling can make outputs unpredictable unless thoroughly tested.
- Putting annotations on entities couples JSON layout to ORM internals and does not solve sensitive fields, pagination, or N+1.

If JSON requires a clean, strongly typed schema, a DTO with an **`orderId`** field is usually simpler than having Jackson manage identity across the whole graph.

## 8. Comparing Representation Approaches

| Approach | JSON Output | Strengths | Limitations |
|---|---|---|---|
| **DTO/projection** | Exact chosen fields | Clear API contract, controls data and performance | Requires DTO classes and mapping code |
| **`@JsonIgnore`** | Drops an attribute completely | Quick for simple scenarios | Ignored field missing on other endpoints sharing the Jackson setup |
| **`@JsonManagedReference` / `@JsonBackReference`** | Parent → child tree, omits back edge | Fits hierarchical structures | Awkward when API needs reverse direction or many relations |
| **`@JsonIdentityInfo`** | Full object once, then ID references | Represents graphs with shared objects | Complex JSON shapes, requires IDs and careful testing |
| **`@JsonIgnoreProperties`** | Omits listed fields | Concise configuration | Depends on placement; may hide more than intended |
| **Custom serializer with visited set** | Custom rules | Handles specialized graph algorithms | Error-prone, high maintenance, rarely needed for REST CRUD |

**Guidance by use case:** Public, long-lived APIs with varied response shapes should favor DTOs. Simple internal apps with fixed parent–child endpoints can use Jackson annotations. If you genuinely must export graph topologies, consider explicit ID references with a clear schema.

## 9. Lombok: Be Careful with `@Data`, `@ToString`, and `@EqualsAndHashCode`

Many projects use Lombok to cut boilerplate:

~~~java
@Data
@Entity
public class PurchaseOrder {
    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}

@Data
@Entity
public class OrderLine {
    @ManyToOne
    private PurchaseOrder order;
}
~~~

**`@Data`** generates **`toString()`, `equals()`, and `hashCode()`** from entity fields. When those methods walk `lines` and `order`, logging, comparing, or storing entities in collections can trigger infinite recursion or lazy loading.

### 9.1. Controlling `toString()`

Example including only essential scalar info in `toString`:

~~~java
import lombok.Getter;
import lombok.ToString;

@Getter
@ToString(onlyExplicitlyIncluded = true)
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    @ToString.Include
    private Long id;

    @ToString.Include
    private String orderNumber;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}
}
~~~

This snippet illustrates Lombok on a simplified entity version, not alongside the full `PurchaseOrder` class from earlier. The `lines` field is excluded from `toString`.

Alternatively, if using regular **`@ToString`**, place **`@ToString.Exclude`** on associations:

~~~java
@ToString.Exclude
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
~~~

On the child side, also consider excluding `order` from `toString`. Excluding only one side still allows another generated method to trigger a traversal loop.

### 9.2. Controlling `equals()` and `hashCode()`

**`@EqualsAndHashCode.Exclude`** excludes an association from Lombok-generated `equals`/`hashCode`:

~~~java
@EqualsAndHashCode.Exclude
@ManyToOne(fetch = FetchType.LAZY)
private PurchaseOrder order;
~~~

However, designing `equals`/`hashCode` for **JPA entities** must also account for new entities with null IDs, post-persist generated IDs, proxies, and entity lifecycles. Do not assume an entity is safe if `equals`/`hashCode` is generated from all scalar fields or solely from a mutable ID.

A common strategy is implementing `equals`/`hashCode` around durable identity suited to your model and provider, or using reference semantics if business logic permits. Never feed relationship collections or mutable business keys directly into `hashCode` for entities stored in a `HashSet`.

### 9.3. Logging and Debugging

Instead of:

~~~java
log.info("Order: {}", order);
~~~

log scalar values:

~~~java
log.info(
    "Order id={}, orderNumber={}, lineCount={}",
    order.getId(),
    order.getOrderNumber(),
    order.getLines().size()
);
~~~

Even **`getLines().size()`** can trigger lazy loading if the collection is uninitialized; weigh the logging purpose and transaction state. If you only need ID and order number, log just those two fields to avoid touching the association unnecessarily.

## 10. Recursion, Lazy Loading, and N+1 Are Separate Problems

When returning entities directly, an application can encounter simultaneously:

1. **Reference cycles:** parent holds child, child holds parent, serializer loops.
2. **`LazyInitializationException` or equivalent:** serializer accesses an unloaded association after the persistence context closes.
3. **N+1 queries:** serializer walks many associations, firing extra queries per entity.
4. **Unintended data exposure:** JSON leaks internal fields, relationships, or sensitive user attributes.
5. **Oversized payloads:** large collections or deep graphs expand uncontrollably.

Breaking the cycle with **`@JsonIgnore`** may solve the first issue without fixing the rest.

### 10.1. Do Not Switch Every Relationship to `EAGER`

A common knee-jerk fix is changing to:

~~~java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
~~~

Eager loading **does not break the cycle** `order → lines → order`. It can also increase loaded data, JOINs, or extra queries. Pick fetch plans by **use case**, not to escape recursion.

### 10.2. Open Session in View Does Not Fix Recursion

Some frameworks keep the persistence context open during response serialization. That keeps lazy associations readable, yet **does not bound the graph**. The serializer may even pull more relationships as it traverses deeper.

Using DTOs and loading needed data inside transactions makes database access boundaries explicit. If using Open Session in View, understand its costs and limits; do not enable it just to mask infinite-loop errors.

### 10.3. Jackson Hibernate Modules Do Not Replace API Design

Jackson provides integration modules for lazy proxies/collections of corresponding Hibernate versions. They can alter how serializers handle uninitialized proxies, yet **do not automatically design a clean JSON tree for bidirectional cycles**.

Module versions must match Hibernate/Jakarta Persistence versions. Do not use such modules as a substitute for explicitly choosing which relationships and fields an API exports.

### 10.4. Choosing a Purpose-Built Fetch Plan

For an order with order lines, options include:

- JPQL **join fetch** for a specific aggregate, as in the service example above.
- **Entity graphs** to declare which relationships to load for a use case.
- Querying DTOs/projections directly from the database.
- Paginating orders and batch-loading lines for large lists.

If combining collection fetch joins with pagination, verify how your provider handles SQL row duplication and result limits. Never trade away controlled queries just to dodge JSON cycles.

## 11. Graph Traversal Algorithm with a Visited Set

In some internal utilities, the real goal is **traversing an entity or domain object graph**, not just producing a REST response. In that case, you must track visited nodes.

An example walker for `Order` and `OrderLine` using a set keyed by **JVM object identity**:

~~~java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

public final class OrderGraphWalker {

    private final Set<Object> visited =
        Collections.newSetFromMap(new IdentityHashMap<>());

    public void walkOrder(PurchaseOrder order) {
        if (order == null || !visited.add(order)) {
            return;
        }

        System.out.println("orderId=" + order.getId());
        for (OrderLine line : order.getLines()) {
            walkLine(line);
        }
    }

    private void walkLine(OrderLine line) {
        if (line == null || !visited.add(line)) {
            return;
        }

        System.out.println("lineId=" + line.getId());
        walkOrder(line.getOrder());
    }
}
~~~

Here, **`IdentityHashMap`** uses Java reference comparison instead of calling entity `equals`/`hashCode`, avoiding loops from potentially complex `equals`/`hashCode` implementations. Checking **`visited.add()`** occurs before recursing over outgoing edges, so revisiting the same object terminates immediately.

Limitations to keep in mind:

- Two distinct Java objects can represent the same DB row if loaded from different persistence contexts; JVM-reference visited tracking differs from DB primary-key visited tracking.
- If identifying nodes by entity ID, account for type, composite keys, null IDs on new entities, and proxies.
- Traversing unloaded lazy relationships can emit SQL or fail if the context is closed.
- On extremely deep graphs, recursion can still overflow the stack even without cycles; an iterative stack/queue and node limits may be needed.
- For ordinary REST APIs, building structured DTOs is simpler than writing a general-purpose graph walker.

## 12. Do Not Break JPA Relationships by Nulling Fields Before Serializing

A dangerous workaround:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, id);

for (OrderLine line : order.getLines()) {
    line.attachToOrder(null); // Avoid doing this just to produce JSON.
}

return order;
~~~

If entities are managed, setting **`line.order = null`** can be interpreted by JPA as modifying the owning relationship, leading to FK `UPDATE`s, `NOT NULL` errors, or unintended data corruption on flush. With cascade and orphan removal, it can cause other side effects depending on collection mutations.

Do not touch **managed entity state** just to shape JSON output. Break the cycle in the **presentation layer**: DTOs, appropriate Jackson annotations, or structured serialization rules.

Similarly, do not drop **`@ManyToOne`** or **`mappedBy`** from mappings when the application needs bidirectional relationships. That changes how JPA interprets the association and can alter data or SQL from your original design.

## 13. Testing JSON Shape and Termination

Once a representation strategy is chosen, write tests focused on the **output contract** and **graph termination**. Here is a DTO test independent of any JPA provider:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderResponseSerializationTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void childResponseDoesNotEmbedParentAgain() throws Exception {
        OrderResponse response = new OrderResponse(
            100L,
            "PO-2026-001",
            List.of(new OrderLineResponse(900L, "SKU-100", 2))
        );

        String json = mapper.writeValueAsString(response);
        JsonNode root = mapper.readTree(json);

        assertEquals(100L, root.get("id").asLong());
        assertEquals(1, root.get("lines").size());
        assertEquals("SKU-100", root.get("lines").get(0).get("sku").asText());
        assertFalse(root.get("lines").get(0).has("order"));
    }
}
~~~

This assumes Jackson databind, JUnit 5, and the DTOs are on the classpath. With Jackson versions supporting Java records, serialization works cleanly. This snippet checks JSON shape without needing Spring or a database connection.

### 13.1. Scenarios to Verify with Real Entities

In real applications, test scenarios such as:

| Scenario | What to Verify |
|---|---|
| Order with 0 lines | Valid JSON, empty collection per contract |
| Order with 1 or more lines | Accurate data, no infinite parent loop |
| Line returned from dedicated endpoint | Has expected `orderId` or designed parent info |
| Entity loaded with lazy relationships | No error when serializing outside transaction |
| Large collection | No unbounded payload or unexpected N+1 |
| New entity with null ID | `@JsonIdentityInfo` handling is unambiguous |
| Multiple bidirectional relations on one entity | No collision among managed/back reference pairs |
| Logging entities | Does not recursively call `toString`/`equals`/`hashCode` or load too much |
| Deserializing input data | Does not accidentally alter ownership or overwrite sensitive fields |
| Different user permissions | Does not expose unauthorized fields or relationships |

In real tests, beyond avoiding `StackOverflowError`, verify **JSON structure, query count, data authorization, and response size**. A response that succeeds without throwing yet dumps a graph of thousands of entities is still a design defect.

## 14. Diagnosing Errors from Stack Traces

When an error occurs, first pinpoint **where the loop originates** instead of looking solely at the exception name:

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Jackson error during `writeValueAsString` | Traversing parent → child → parent | DTO, `@JsonIgnore`, managed/back reference, or identity reference |
| `StackOverflowError` when logging entity | Both sides' `toString` include each other | Log scalars only; exclude associations from `toString` |
| `StackOverflowError` in `contains`/`hashCode` | `equals`/`hashCode` walks relationships | Design sensible identity/equality; omit associations from hash |
| `LazyInitializationException` | Serializer accesses association after context closes | Fetch needed data inside transaction and map to DTO |
| Many `SELECT`s when serving API | Serializer triggers per-entity lazy loading | Projections, fetch plans, or structured queries |
| Huge JSON without `StackOverflowError` | Graph expands too many edges | Define finite API responses and pagination |
| Missing or conflicting back-reference | Mismatched Jackson annotation pairs/names | Match managed/back pair and give distinct names |
| `@JsonIdentityInfo` outputs null ID or awkward shape | Entity lacks ID or identity config is unsuitable | Check lifecycle, use DTO or assigned IDs |
| SQL `UPDATE order_id` to `NULL` after serializing | Code mutated managed relation to dodge recursion | Never alter entities for presentation purposes |
| Data leak from endpoint | Returning raw entity with sensitive fields/relations | DTO with explicit allowed field list |

If the stack trace repeats **`BeanSerializer`**, getters of `PurchaseOrder`/`OrderLine`, or collection traversals, inspect Jackson cycles. If it repeats **`toString`**, **`hashCode`**, or **`equals`**, the fix belongs in Java methods or Lombok annotations, not necessarily Jackson.

## 15. Inappropriate Workarounds

### 15.1. Replacing All `LAZY` with `EAGER`

`EAGER` loads relationships sooner, yet **does not break graph cycles**. It also inflates queries and payloads.

### 15.2. Turning Off Every Association in JSON

Slapping `@JsonIgnore` carelessly on both `lines` and `order` strips needed API data. Pick the right representation direction per endpoint.

### 15.3. Dropping `mappedBy` to "Remove the Cycle"

Removing `mappedBy` alters DB ownership/mapping, potentially generating join tables or altered DDL depending on setup. That is not a fix for serializers walking cyclic object references.

### 15.4. Returning a DTO That Still Embeds Entities

Example:

~~~java
public record OrderResponse(Long id, List<OrderLine> lines) {}
~~~

This does not actually cut the graph: `OrderLine` still holds **`order`** and can walk back to `PurchaseOrder`. DTOs should contain **child DTOs or deliberate scalar fields**, not wrap raw entities.

### 15.5. Letting the Serializer Decide Response Size

Even if JSON loops are capped by identity references while still serializing thousands of unneeded associations, the API remains unwieldy and resource-heavy. Response shapes and pagination belong in the use-case layer.

### 15.6. Using `@JsonIgnore` as Access Control

Hiding a field from JSON does not replace authorization checks. Endpoints must verify which orders and fields the user is allowed to view. Another serializer or access path can still leak unprotected fields in the business layer.

### 15.7. Skipping Input Validation

When Jackson deserializes directly into JPA entities, clients can send full collections and parent references. Without strict update rules, the application may inadvertently alter ownership or trigger cascades. Request DTOs should normally stay separate from response DTOs and entities.

## 16. Separating Request and Response Designs

An order-creation business operation can accept tree-shaped input:

~~~json
{
  "orderNumber": "PO-2026-001",
  "lines": [
    { "sku": "SKU-100", "quantity": 2 },
    { "sku": "SKU-200", "quantity": 1 }
  ]
}
~~~

Request definition:

~~~java
public record CreateOrderLineRequest(
    String sku,
    int quantity
) {}

public record CreateOrderRequest(
    String orderNumber,
    List<CreateOrderLineRequest> lines
) {}
~~~

Service creates entities and keeps both sides consistent:

~~~java
@Transactional
public Long create(CreateOrderRequest request) {
    PurchaseOrder order = new PurchaseOrder(request.orderNumber());

    for (CreateOrderLineRequest item : request.lines()) {
        order.addLine(new OrderLine(item.sku(), item.quantity()));
    }

    em.persist(order);
    em.flush();
    return order.getId();
}
~~~

This snippet assumes EntityManager and a transaction manager are configured. `@OneToMany` has `PERSIST` cascade (the lesson's entity example uses `CascadeType.ALL`), so persisting `order` propagates to the lines. **Request objects carry no back-reference to the order**, while the resulting entities maintain a proper bidirectional relationship per mapping.

In a real system, validate order creation permissions, SKU validity, quantities, unique order numbers, and business constraints before committing. For a creation API, return an ID or `OrderResponse` rather than returning the multi-directional entity directly.

## 17. Practice Exercises

### Exercise 1: Identify the Loop

A `Department` entity has a list of `employees` via `@OneToMany(mappedBy = "department")`, and `Employee` has `@ManyToOne Department department`.

**Question:** When serializing `Department` without special Jackson annotations, what path can loop?

**Hint:** `Department → employees[0] → department → employees[0] → ...` This is a valid Java reference cycle that cannot be expanded into infinitely nested JSON.

### Exercise 2: Design a Finite Response

Endpoint `GET /departments/10` needs `id`, `name`, and a list of employees containing only `id` and `fullName`.

**Task:** Propose DTOs.

**Hint:**

~~~java
public record EmployeeResponse(Long id, String fullName) {}
public record DepartmentResponse(
    Long id,
    String name,
    List<EmployeeResponse> employees
) {}
~~~

`EmployeeResponse` does not contain `Department`. The cycle is broken at the API contract layer.

### Exercise 3: Pick the Right Jackson Annotation Pair

Given:

~~~java
@OneToMany(mappedBy = "post")
private List<Comment> comments;

@ManyToOne
private Post post;
~~~

**Question:** If JSON needs `Post` containing `comments` without a `post` field inside each comment, which annotations apply?

**Hint:** `@JsonManagedReference("post-comments")` on `comments` in `Post`; `@JsonBackReference("post-comments")` on `post` in `Comment`. Keep the pair name consistent.

### Exercise 4: Child Detail Endpoint

`GET /comments/50` needs parent post information without serializing the entire list of comments on that post.

**Question:** Should you just put `@JsonBackReference` on `Comment.post` and return `Comment` directly?

**Hint:** That omits `post` from the JSON. A `CommentDetailResponse` containing **`postId`**, **`postTitle`**, or an API-defined `PostSummaryResponse` is usually more appropriate.

### Exercise 5: Lombok and Logging

A `@Data` entity holds `List<OrderLine>`, and a `@Data` `OrderLine` entity holds `PurchaseOrder order`.

**Question:** Why can simply calling `log.info` on the entity trigger `StackOverflowError`?

**Hint:** Lombok can generate a `toString` walking the collection and the reverse association, creating a cycle. `equals`/`hashCode` must also be designed safely. Do not automatically put `@Data` on bidirectional entities.

### Exercise 6: Distinguish Lazy Errors from Recursion

A controller returns `PurchaseOrder` after the transaction closes. Jackson accesses `getLines()` and throws `LazyInitializationException`.

**Question:** Will adding `@JsonManagedReference` guarantee fixing this error?

**Hint:** No. Managed/back annotations primarily handle JSON cycles; `getLines()` can still be an unloaded lazy collection. Use a service transaction to load needed data and map to DTOs, or design an appropriate fetch plan.

### Exercise 7: Do Not Mutate Entities to Build JSON

A developer sets each `line.order = null` before returning `order`. Why is that dangerous?

**Hint:** If `line` is managed, JPA may interpret it as changing the owning relationship and attempt to `UPDATE` the foreign key to `NULL`, causing `NOT NULL` errors or data corruption. Break cycles in DTOs/serialization, not by altering entities.

### Exercise 8: Large Graphs with Multiple Cycles

An application has `Company → Departments → Employees` and `Employee → Manager → Department`, and wants to export an org chart to clients.

**Hint:** Define a clear schema such as `CompanyResponse` containing `departments`, `DepartmentResponse` containing `employees`, and `EmployeeResponse` containing `managerId`. Depth limits and pagination may be needed. Do not automatically serialize every association merely because `@JsonIdentityInfo` handles some cycles.

## 18. Reference Summary Table

| When You Encounter | What to Do |
|---|---|
| `@OneToMany` and `@ManyToOne` mutually referencing | Keep proper bidirectional mapping; break the path only when representing data |
| REST API needing clean JSON | Use DTOs/projections with a finite field list |
| Only want parent to contain children | Use `@JsonManagedReference` & `@JsonBackReference`, or `@JsonIgnore` on child |
| Want to expose reverse link | Include ID in DTO or consider controlled `@JsonIdentityInfo` |
| Multiple Jackson relationship pairs | Assign distinct logical reference names per pair |
| `StackOverflowError` when logging | Inspect `toString`, Lombok, and collections |
| `StackOverflowError` in `equals`/`hashCode` | Exclude associations from equality/hashing |
| `LazyInitializationException` | Check transactions, fetch plans, and DTO mapping |
| N+1 when serializing | Do not let serializers load the whole graph; use targeted queries |
| Need general graph traversal | Track visited nodes and bound traversal scope |
| Want parent omitted from JSON | Cut the edge at serialization, never set null on managed entities |
| Returning entities directly exposes data | Switch to DTOs and enforce access control in business layer |

## 19. Summary

Bidirectional JPA relationship graphs **can validly contain cycles**. Trouble arises when Java, Jackson, or another tool tries to represent the entire graph as nested objects without a stopping rule. Loops can happen in JSON serializers, `toString`, `equals`/`hashCode`, or custom traversal algorithms.

For REST APIs, the most maintainable option is usually **creating use-case-specific DTOs**, outputting only required fields and using IDs for reverse links when needed. Jackson annotations such as **`@JsonIgnore`**, **`@JsonManagedReference`/`@JsonBackReference`**, and **`@JsonIdentityInfo`** remain useful in fitting contexts, though each carries trade-offs for output contracts and scalability.

Keep **JPA relationships and owning sides consistent in memory**, and design **finite, safe, intentional data representations**. That prevents infinite loops without distorting the business meaning of bidirectional one-to-many relationships.
