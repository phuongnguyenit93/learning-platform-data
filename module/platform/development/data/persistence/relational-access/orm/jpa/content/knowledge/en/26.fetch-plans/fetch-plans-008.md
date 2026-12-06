# Creating Entity Graphs and Subgraphs by Use Case

In Java applications using JPA, the same entity can be read for many different purposes. An **order list** screen only needs the order code, status, and customer name; an **order detail** screen also needs the order lines and products; and a **reconciliation** job may only need aggregate numbers without loading an object graph.

Always loading every association can make queries heavy, produce many SQL rows, and consume memory. Leaving every association lazy without planning can easily lead to **N+1 queries** or errors when accessing data after the persistence context closes.

JPA provides **Entity Graphs** to describe **per-use-case fetch plans** without permanently modifying entity mappings:

- **`EntityGraph<T>`**: describes which attributes of the root entity need to be fetched.
- **`Subgraph<X>`**: further describes attributes of related entities, and can be nested across multiple levels.
- **`@NamedEntityGraph`** and **`@NamedSubgraph`**: declare named, reusable fetch plans.
- **Dynamic entity graph**: builds a graph in Java at runtime.
- **`jakarta.persistence.fetchgraph`** and **`jakarta.persistence.loadgraph`**: two hints that apply a fetch plan with different semantics.
- **`EntityManager.find(...)`**, JPQL, Criteria API, and Spring Data JPA can use graphs to load entities on demand.

Short example:

```java
EntityGraph<PurchaseOrder> graph =
    entityManager.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

Subgraph<OrderLine> lines = graph.addSubgraph("lines");
lines.addAttributeNodes("product");

PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

In this example, the fetch plan requests loading:

```text
PurchaseOrder
├── customer
└── lines [collection]
    └── product
```

**This is a requirement on the data state to be loaded, not a guarantee that the provider will always execute it with a single SQL JOIN.** How Hibernate, EclipseLink, or another JPA provider executes it can vary depending on mapping, dialect, and configuration.

> **Most important mindset:** An Entity Graph answers the question **“Which associations does this use case need loaded?”**. It **does not replace `WHERE`**, does not handle authorization, does not automatically create DTOs, does not guarantee a single SQL statement, and does not make fetching multiple collections free.

This lesson belongs to the **Fetch Plans** chapter of the **Data Persistence Relational Access ORM JPA** module. We will build an illustrative model, design graphs for list/detail/report screens, declare named graphs and subgraphs, use dynamic graphs, compare `fetchgraph`/`loadgraph`, avoid N+1 and pagination pitfalls, and practice across JPQL, Criteria API, and Spring Data JPA.

---

## 1. Why must fetch plans be per use case?

Suppose a system has three screens:

**Order list screen**

- ID, order code, status, creation date.
- Customer name.
- Does not need the OrderLine list.

**Order detail screen**

- The same information as the list screen.
- All OrderLine items and their corresponding Product.
- May need shipment history depending on the feature.

**Total revenue report**

- Total amount by day or by customer.
- Does not need to instantiate thousands of PurchaseOrder entities and load their associations.

If all relationships are mapped as EAGER to serve the detail screen, list queries and reports also risk loading too much. If only LAZY is used without a fetch plan for the detail screen, loops accessing associations can cause N+1.

A flexible approach:

| Use case | Result type | Fetch plan |
|---|---|---|
| Order list | Entity + mapper or DTO projection | Only customer if the object is truly needed |
| Single order detail | Entity and nested graph | Customer, lines, lines.product |
| Paginated list of 100 orders | Page of IDs/DTO then selective loading | Avoid fetching collections directly in the paginated query |
| Revenue report | DTO/scalar aggregate | No entity graph needed |
| Processing a single order's status | Managed entity and required associations | Small graph per domain operation |
| Exporting many orders | Streaming/batch/DTO | Do not fetch an unbounded wide graph |

Entity Graphs support **changing the fetch strategy per query** without forcing mapping annotation changes to serve every use case.

## 2. Entity model used throughout

Suppose the relationship model is:

```text
Customer (1) ───────── (N) PurchaseOrder (1) ──────── (N) OrderLine
   │                          │                            │
   ├── displayName             ├── orderCode                 ├── quantity
   └── region                  ├── status                    └── product (N:1)
                               ├── createdAt                       │
                               └── shipments (1:N)                 v
                                                                Product
                                                                  ├── sku
                                                                  └── name
```

Two collections `PurchaseOrder.lines` and `PurchaseOrder.shipments` are separated to highlight the risk of **fetching multiple to-many associations**.

Entity `Customer`:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    @Column(name = "region", nullable = false)
    private String region;

    protected Customer() {}

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
    public String getRegion() { return region; }
}
```

Entity `Product`:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    @Column(name = "product_name", nullable = false)
    private String name;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
```

Entity `OrderLine`:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "quantity", nullable = false)
    private Integer quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public Integer getQuantity() { return quantity; }
}
```

Entity `Shipment`:

```java
import jakarta.persistence.*;
import java.time.LocalDateTime;

@Entity
@Table(name = "shipments")
public class Shipment {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "tracking_code", nullable = false)
    private String trackingCode;

    @Column(name = "shipped_at")
    private LocalDateTime shippedAt;

    protected Shipment() {}

    public Long getId() { return id; }
    public String getTrackingCode() { return trackingCode; }
}
```

Main entity:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    @OneToMany(mappedBy = "order")
    private List<Shipment> shipments = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public OrderStatus getStatus() { return status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
    public List<Shipment> getShipments() { return shipments; }
}
```

Enum:

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED, ARCHIVED
}
```

The classes omit business constructors, setters, and other unrelated annotations. The Java snippets use `jakarta.persistence` and `java.util` accordingly, assuming `EntityManager em` is provided within an appropriate transaction/persistence context.

## 3. Database layer and object graph are different

SQL is typically executed on tables:

```sql
SELECT o.*, c.*
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = ?;
```

JPA, on the other hand, returns objects:

```text
PurchaseOrder#100
    customer → Customer#10
    lines → collection<OrderLine>
    shipments → collection<Shipment>
```

A SQL JOIN only proves that the database combined tables for the query. It **does not by itself prove** that the Java attributes `order.customer` or `order.lines` have been fully initialized by the provider, unless the query/fetch plan has the required semantics.

Conversely, an Entity Graph describes the attributes to be fetched without forcing the provider to use a single JOIN: the provider may use secondary SELECTs or batching depending on its implementation.

These are two distinct layers to differentiate:

- **SQL query shape**: the tables/conditions and the number of rows read.
- **Object graph shape**: the entities and associations loaded for the use case.

## 4. Recap of LAZY and EAGER

JPA mappings have important defaults:

| Association | JPA default fetch |
|---|---|
| `@ManyToOne` | `EAGER` |
| `@OneToOne` | `EAGER` |
| `@OneToMany` | `LAZY` |
| `@ManyToMany` | `LAZY` |
| `@ElementCollection` | `LAZY` |

`EAGER` specifies that the data must be loaded eagerly; it **does not promise the provider will use a JOIN**. `LAZY` is a deferral strategy, and some cases require bytecode enhancement/proxies or provider-specific support to achieve the intended effect.

In this lesson's model, the to-one relationship is explicitly declared:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

so that fetch plans can be designed per query.

### Why not switch every relationship to EAGER?

If EAGER is the default at the mapping layer:

- List queries may load too much.
- Large entity graphs appear even when only a single field is needed.
- Without a suitable fetch join, the provider may execute secondary SELECTs.
- Report queries and entity hydration can become slow.
- The shape of returned data is tightly coupled to the mapping.

The common approach is **minimal mapping + per-use-case fetch plans**. However, do not apply LAZY mechanically while ignoring the need to read data immediately within the transaction.

## 5. How do N+1 queries arise?

Example:

```java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o where o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getDisplayName()
    );
}
```

If `customer` has not been loaded yet, the provider may issue:

```sql
SELECT * FROM purchase_orders WHERE status = 'PAID';

SELECT * FROM customers WHERE id = 10;
SELECT * FROM customers WHERE id = 11;
SELECT * FROM customers WHERE id = 12;
-- ...
```

The first query retrieves the orders; the subsequent queries load Customer as the code accesses the association. This is the **N+1** pattern.

There are not necessarily exact N extra queries because first-level/second-level caches and multiple orders referencing the same Customer can reduce the number of SELECTs, yet the risk of round trips scaling with the number of accessed associations remains.

An Entity Graph fetching just `customer` can help the reader obtain the needed data without triggering unexpected individual lazy loads.

## 6. Entity Graph: declaring which attributes to load

The simplest form:

```java
import jakarta.persistence.EntityGraph;

EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");
```

Graph:

```text
PurchaseOrder
└── customer
```

It describes loading Customer for each PurchaseOrder returned when the graph is applied.

Notes:

- `addAttributeNodes("customer")` uses the **Java attribute name**, not the database `customer_id` column.
- The attribute must be mapped on the entity type of the graph.
- Creating the graph does not run SQL by itself. It is runtime metadata used when `find()` or a query executes.
- There is no need to change `fetch = FetchType.LAZY` on the mapping.
- The graph does not add conditions like `customer.region = ...`; filters belong in JPQL/Criteria separately.

## 7. Creating dynamic graphs with `createEntityGraph()`

A complete example:

```java
import jakarta.persistence.EntityGraph;
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.util.List;

public List<PurchaseOrder> findPaidWithCustomer(
        EntityManager em) {

    EntityGraph<PurchaseOrder> graph =
        em.createEntityGraph(PurchaseOrder.class);

    graph.addAttributeNodes("customer");

    TypedQuery<PurchaseOrder> query = em.createQuery(
        """
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """,
        PurchaseOrder.class
    );

    query.setParameter("status", OrderStatus.PAID);
    query.setHint("jakarta.persistence.fetchgraph", graph);

    return query.getResultList();
}
```

When the code calls `getCustomer().getDisplayName()` on the orders after the query, Customer is an association already requested for fetching by the graph.

This is a **dynamic fetch plan (*dynamic graph*)** because Java builds the graph when the method is called; it is not a fixed named graph in annotations.

### When is a dynamic graph appropriate?

- There are many display condition variants.
- The fetch plan depends on an allowed feature set, such as a list with or without customer names.
- You want to isolate graph creation into a factory/helper.
- You want to experiment with a new graph without adding another named annotation.
- Subgraphs need to be assembled according to server-controlled configuration.

However, do not accept arbitrary attribute path strings directly from HTTP requests and pass them to `addAttributeNodes`; a later section explains why.

## 8. A graph fetching only a to-one association

The **order list** use case needs Customer but not OrderLine:

```java
EntityGraph<PurchaseOrder> listGraph =
    em.createEntityGraph(PurchaseOrder.class);

listGraph.addAttributeNodes("customer");
```

Application:

```java
List<PurchaseOrder> list = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.setHint("jakarta.persistence.fetchgraph", listGraph)
.setMaxResults(20)
.getResultList();
```

Because Customer is a **to-one** association of PurchaseOrder, fetching it usually does not multiply root rows by collection size.

Even so, there is no guarantee SQL will always have only one JOIN; the provider may choose another loading mechanism. Also, fetching Customer does not automatically fetch `lines` or `shipments`.

## 9. What is a Subgraph?

An Entity Graph for root PurchaseOrder may want to traverse deeper through an association:

```text
PurchaseOrder
└── lines
    └── product
```

Here `lines` is a collection containing `OrderLine`. If you only add:

```java
graph.addAttributeNodes("lines");
```

JPA is asked to fetch the OrderLine elements, but **not necessarily** `OrderLine.product` if Product is LAZY and not declared in the graph.

To load the Product of each OrderLine, create a **Subgraph<OrderLine>**:

```java
Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");
```

A Subgraph is a **fetch plan description for the entity at a lower-level association**, not an independent SELECT query.

## 10. Creating an EntityGraph with a two-level Subgraph

The **single order detail** use case needs Customer, Lines, and the Product of each line.

```java
import jakarta.persistence.EntityGraph;
import jakarta.persistence.Subgraph;

EntityGraph<PurchaseOrder> detailGraph =
    em.createEntityGraph(PurchaseOrder.class);

detailGraph.addAttributeNodes("customer");

Subgraph<OrderLine> lineGraph =
    detailGraph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");
```

Tree:

```mermaid
flowchart TD
    A["PurchaseOrder: root entity"] --> B["Customer: attribute node"]
    A --> C["OrderLine collection: subgraph"]
    C --> D["Product: attribute node"]
    A -. "not in graph" .-> E["Shipment collection"]
```

When using the `fetchgraph` hint, `shipments` is not specified as eager by the graph, while `customer`, `lines`, and `lines.product` are requested to be fetched.

### Applying to an Order with find

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", detailGraph)
);
```

Usage example in a service:

```java
String customerName =
    order.getCustomer().getDisplayName();

for (OrderLine line : order.getLines()) {
    String sku = line.getProduct().getSku();
    System.out.println(sku + ": " + line.getQuantity());
}
```

This fetches the entire graph **that the use case actually uses**. If the UI does not need Product, remove `lineGraph.addAttributeNodes("product")` to reduce the data loaded.

## 11. Multi-level subgraphs and data loading boundaries

Suppose `Product` has a `category` association, and the detail screen also needs the category name. Extending the model:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "category_id")
private Category category;
```

Then:

```java
Subgraph<OrderLine> lines =
    detailGraph.addSubgraph("lines");

Subgraph<Product> products =
    lines.addSubgraph("product");

products.addAttributeNodes("category");
```

Tree:

```text
PurchaseOrder
└── lines [Subgraph<OrderLine>]
    └── product [Subgraph<Product>]
        └── category
```

`Category` in the example is a hypothetical entity that must actually be declared before the code compiles.

Key distinction:

- `lines.addAttributeNodes("product")`: requests fetching Product without listing deeper associations.
- `lines.addSubgraph("product")`: requests fetching Product and allows describing deeper attributes of Product.
- One subgraph can nest another subgraph according to the model.
- Each level increases the depth of loaded data, which can impact SQL and memory.

Do not create a "fetch everything" graph because a very deep graph can expand across many associations and produce hard-to-control queries.

## 12. How do `addAttributeNodes` and `addSubgraph` differ?

| API | Purpose | Example |
|---|---|---|
| `graph.addAttributeNodes("customer")` | Fetch an attribute of the root | Customer of Order |
| `graph.addSubgraph("lines")` | Fetch an association and further define a graph for its elements | Lines → ... |
| `subgraph.addAttributeNodes("product")` | Fetch an attribute of an element in the subgraph | Product of Line |
| `subgraph.addSubgraph("product")` | Define deeper attributes on Product | Product → Category |
| `graph.addAttributeNodes("status")` | Specify a basic attribute | Usually unnecessary if basic fields are already eager |
| `graph.addAttributeNodes("shipments")` | Fetch a collection | Be careful when querying multiple roots |

When you add a subgraph for an association, that association is included in the fetch plan. You do not need to create a subgraph just to fetch a to-one attribute unless you want to define deeper attributes on it.

### Why are Subgraphs needed?

If EntityGraph only had a flat list of attribute names, you could not accurately express "load Customer but do not load Customer.orders" or "load OrderLine and Product but do not load Product.reviews". Subgraphs let you specify the **fetch shape per branch**, avoiding turning on EAGER globally.

## 13. Not every attribute needs to appear in the graph

Basic scalar fields such as:

```java
private Long id;
private String orderCode;
private BigDecimal totalAmount;
private LocalDateTime createdAt;
```

are usually fetched according to basic mapping and provider behavior, without needing to list every field each time a graph is built.

Entity Graphs focus primarily on **association paths**, especially:

- to-one associations configured as LAZY;
- LAZY collections that a specific use case needs to load;
- nested associations of elements inside collections.

However, Entity Graphs also have semantics for basic attributes and embeddables. If a project uses `@Basic(fetch = LAZY)` for a large field like `@Lob`, you need to understand the specification and the provider's bytecode enhancement capabilities. **An Entity Graph is not a tool to SELECT exact columns like a DTO projection**.

## 14. Declaring named graphs with annotations

Dynamic graphs suit flexibility. When a fetch plan is reused repeatedly, you can declare **`@NamedEntityGraph`** directly on the entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
@NamedEntityGraph(
    name = "PurchaseOrder.list",
    attributeNodes = {
        @NamedAttributeNode("customer")
    }
)
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    // Other attributes omitted.
}
```

The name `PurchaseOrder.list` is a **JPA metadata name**, not a table name or query name.

Retrieving the graph:

```java
EntityGraph<PurchaseOrder> graph =
    em.getEntityGraph("PurchaseOrder.list");
```

Applying to a query:

```java
TypedQuery<PurchaseOrder> query =
    em.createQuery(
        "select o from PurchaseOrder o where o.status = :status",
        PurchaseOrder.class
    );

query.setParameter("status", OrderStatus.PAID);
query.setHint("jakarta.persistence.fetchgraph", graph);
```

Note: the class annotation example is abbreviated; in a real project there is only **one PurchaseOrder definition** containing all necessary fields.

## 15. Declaring multiple named graphs on the same entity

The same PurchaseOrder can have two fetch plans:

- `PurchaseOrder.list`: Customer.
- `PurchaseOrder.detail`: Customer, Lines, and Product.

Using `@NamedEntityGraphs`:

```java
@Entity
@Table(name = "purchase_orders")
@NamedEntityGraphs({
    @NamedEntityGraph(
        name = "PurchaseOrder.list",
        attributeNodes = {
            @NamedAttributeNode("customer")
        }
    ),
    @NamedEntityGraph(
        name = "PurchaseOrder.detail",
        attributeNodes = {
            @NamedAttributeNode("customer"),
            @NamedAttributeNode(
                value = "lines",
                subgraph = "lineWithProduct"
            )
        },
        subgraphs = {
            @NamedSubgraph(
                name = "lineWithProduct",
                type = OrderLine.class,
                attributeNodes = {
                    @NamedAttributeNode("product")
                }
            )
        }
    )
})
public class PurchaseOrder {

    @Id
    private Long id;

    // Attributes and mappings as in the model above.
}
```

In the detail graph:

- `@NamedAttributeNode("customer")` fetches Customer.
- `@NamedAttributeNode(value="lines", subgraph="lineWithProduct")` selects the Lines collection and links it to the named subgraph.
- `@NamedSubgraph(name="lineWithProduct", ...)` describes the attributes to fetch on `OrderLine`.
- `@NamedAttributeNode("product")` inside the subgraph requests fetching Product.

**`lineWithProduct` is only a subgraph reference name inside the graph declaration**, not an independent `@NamedEntityGraph` that can be retrieved directly via `em.getEntityGraph("lineWithProduct")`.

## 16. Comparing named graphs and dynamic graphs

| Criterion | `@NamedEntityGraph` | Dynamic `createEntityGraph` |
|---|---|---|
| Where is it declared? | Annotation/metadata on managed entity | Java runtime |
| Reusable by name? | Yes | Can hold object or use a factory method |
| Suitable for | Stable use cases: list, detail, export | Use cases with allowed variants |
| Subgraph | `@NamedSubgraph` | `addSubgraph(...)` |
| IDE discoverability | Graph name is a string, metadata on entity | Logic sits next to calling code |
| Varies per request | Inconvenient if there are too many variants | More flexible |
| Risks | Long, hard-to-read annotations | Uncontrolled overly wide or dynamic graphs |
| Relationship with query | Attached via query hint/find | Same |

Named graphs are usually suitable when the application has a handful of **clearly defined read shapes**. Dynamic graphs are suitable when the application selects a fetch plan variant based on functionality, though they should be managed via a service/factory to avoid duplicated logic.

## 17. Applying a named graph in EntityManager.find()

Detail screen example:

```java
import java.util.Map;

EntityGraph<PurchaseOrder> graph =
    em.getEntityGraph("PurchaseOrder.detail");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

`find(Class, id, properties)` accepts a map of JPA hints/properties. With the graph hint, the provider knows the fetch plan when looking up the entity.

If `orderId` does not exist, `find()` returns `null`. When writing an API, you must handle not found:

```java
if (order == null) {
    throw new EntityNotFoundException(
        "Order not found: " + orderId
    );
}
```

This example does not include tenant/authorization checks: `find()` by ID **does not automatically filter by tenant** just because a fetch graph is used. In multi-tenant systems, a query with a tenant predicate or reliable isolation mechanism is required.

## 18. Applying a graph to a JPQL query

```java
EntityGraph<PurchaseOrder> graph =
    em.getEntityGraph("PurchaseOrder.list");

TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    PurchaseOrder.class
);

query.setParameter("status", OrderStatus.PAID);
query.setHint("jakarta.persistence.fetchgraph", graph);
query.setMaxResults(50);

List<PurchaseOrder> page = query.getResultList();
```

In this example:

- `WHERE` filters PAID orders.
- `ORDER BY` orders the results.
- `setMaxResults(50)` limits query results.
- `fetchgraph` specifies that Customer should be fetched with the order.
- Because the graph only has the to-one Customer, it avoids the typical risk of collection fetching in pagination.

**An Entity Graph does not add WHERE, ORDER BY, or LIMIT on its own.** If the base query selects the wrong set of orders, the graph cannot fix that logic.

## 19. Applying a graph to the Criteria API

A SELECT CriteriaQuery:

```java
import jakarta.persistence.*;
import jakarta.persistence.criteria.*;
import java.util.List;

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

cq.select(root)
  .where(cb.equal(
      root.get("status"),
      OrderStatus.PAID
  ))
  .orderBy(
      cb.desc(root.get("createdAt")),
      cb.desc(root.get("id"))
  );

EntityGraph<PurchaseOrder> graph =
    em.getEntityGraph("PurchaseOrder.list");

TypedQuery<PurchaseOrder> query =
    em.createQuery(cq);

query.setHint("jakarta.persistence.fetchgraph", graph);
query.setMaxResults(50);

List<PurchaseOrder> orders = query.getResultList();
```

Graph and CriteriaQuery have different roles:

- **Criteria** determines which rows/entities to retrieve and in what order.
- **EntityGraph** determines which associations to fetch for those retrieved entities.

Using both does not mean every Criteria condition goes into the fetch graph or vice versa.

## 20. What does `fetchgraph` mean?

Standard Jakarta Persistence hint:

```java
query.setHint(
    "jakarta.persistence.fetchgraph",
    graph
);
```

JPA-level **fetch graph** semantics:

- Attributes listed in the graph are treated according to fetch graph semantics and requested to be eagerly fetched.
- Attributes not in the graph are treated as lazy under fetchgraph semantics, subject to special specification requirements and the provider's ability to fetch additional data.
- When an association has a subgraph, the fetch plan of the related entity is described by that subgraph.
- Entity IDs/versions needed to manage entities still follow their own loading rules.

Example:

```text
Entity mapping:
  customer: LAZY
  lines: LAZY
  shipments: LAZY

Fetch graph:
  customer
  lines → product

Requirement:
  customer: fetch
  lines: fetch
  product of each line: fetch
  shipments: not requested eager by the graph
```

### Do not interpret `fetchgraph` as "SELECT only the graph columns"

The specification allows the provider to fetch more state than the minimum requested. Furthermore, basic fields, identifiers, versions, proxies/enhancement, and caches have their own semantics.

Therefore:

- Do not rely on `fetchgraph` to hide secret fields from SQL.
- Do not use `fetchgraph` as a JSON response contract.
- Do not assume an unlisted attribute is **guaranteed** absent from memory.
- Do not use `fetchgraph` instead of a DTO projection if you only need 3 columns.

## 21. What does `loadgraph` mean?

Hint:

```java
query.setHint(
    "jakarta.persistence.loadgraph",
    graph
);
```

**Load graph** semantics:

- Attributes declared in the graph are requested to be eagerly fetched.
- Attributes **not in the graph** keep the fetch behavior from the entity's mapping/default fetch plan.

This differs from `fetchgraph` when an entity has `EAGER` associations that are not listed.

Extended model example:

```java
@ManyToOne(fetch = FetchType.EAGER)
private SalesChannel salesChannel;
```

Suppose the graph only declares Customer.

| Attribute | Mapping | Fetchgraph listing Customer | Loadgraph listing Customer |
|---|---|---|---|
| `customer` | LAZY | Requested eager | Requested eager |
| `lines` | LAZY | Not requested eager | Follows LAZY mapping |
| `salesChannel` | EAGER | Not in the graph's minimal eager set | Remains EAGER per mapping |
| `orderCode` | Basic default eager | Subject to fetch-graph/basic semantics | Follows mapping/basic semantics |

`SalesChannel` here is a hypothetical association used to distinguish the two hints; the class and mapping have not been added to the base model.

### Which option is better?

- Use `fetchgraph` when you want to describe an **intentional** eager graph that depends less on unintended EAGER mappings.
- Use `loadgraph` when you want to **supplement** the associations to load while keeping the entity's mapping defaults.
- Across providers/versions, actual handling of EAGER associations under `fetchgraph` can differ; observe SQL and initialization state in integration tests.

The specification dictates fetch behavior according to the graph, but does not guarantee the provider will use only the exact JOINs/SELECTs you infer from a table.

## 22. Comparison table of fetchgraph and loadgraph

| Question | `fetchgraph` | `loadgraph` |
|---|---|---|
| Are attributes in the graph loaded eagerly? | Yes | Yes |
| Attribute not in graph with LAZY mapping? | Not requested eager by graph | Follows LAZY |
| Attribute not in graph with EAGER mapping? | Fetchgraph defines minimal eager scope; provider may fetch more | Follows EAGER mapping |
| Good for a well-defined read model? | Often suitable | Possible |
| Good for adding a few associations to current mapping? | Possible, but semantics differ | Very natural |
| Guarantees fewest SQL statements? | No | No |
| Permanently changes entity annotations? | No | No |
| Filters children inside a collection? | No | No |
| Replaces transactions/DTOs/authorization? | No | No |

These two hints affect **how object state is fetched**, not directly the correctness of a WHERE predicate.

## 23. Prefer small, per-use-case graphs

One naming convention:

```text
PurchaseOrder.list
PurchaseOrder.detail
PurchaseOrder.detailWithShipments
PurchaseOrder.customerSupport
```

Examples:

**PurchaseOrder.list**

```text
PurchaseOrder
└── customer
```

**PurchaseOrder.detail**

```text
PurchaseOrder
├── customer
└── lines
    └── product
```

**PurchaseOrder.detailWithShipments**

```text
PurchaseOrder
├── customer
├── lines
│   └── product
└── shipments
```

The last plan has two collections (`lines` and `shipments`), so you must be cautious about SQL row multiplication and provider limitations.

A graph should reflect **the exact data of a specific use case**. Do not create an "allAssociations" graph and reuse it for every endpoint just to avoid thinking about lazy loading.

## 24. Encapsulating graphs in a factory

When using dynamic graphs, you can create a helper:

```java
public final class OrderGraphs {

    private OrderGraphs() {}

    public static EntityGraph<PurchaseOrder> list(
            EntityManager em) {

        EntityGraph<PurchaseOrder> graph =
            em.createEntityGraph(PurchaseOrder.class);

        graph.addAttributeNodes("customer");

        return graph;
    }

    public static EntityGraph<PurchaseOrder> detail(
            EntityManager em) {

        EntityGraph<PurchaseOrder> graph =
            list(em);

        Subgraph<OrderLine> lineGraph =
            graph.addSubgraph("lines");

        lineGraph.addAttributeNodes("product");

        return graph;
    }
}
```

Usage:

```java
EntityGraph<PurchaseOrder> graph =
    OrderGraphs.detail(em);

TypedQuery<PurchaseOrder> query =
    em.createQuery(
        "select o from PurchaseOrder o where o.id = :id",
        PurchaseOrder.class
    );

query.setParameter("id", orderId);
query.setHint("jakarta.persistence.fetchgraph", graph);
```

Benefits:

- Each graph has a clear name/use case in code.
- Easy to update the fetch plan in one place.
- Avoids copying the same attribute paths across service methods.
- Can create a fresh graph per call to avoid accidental state mutation.
- Makes it easy in code reviews to spot when an endpoint starts fetching another collection.

If you use named graph metadata, a factory like this may be unnecessary. Pick one consistent organization style.

## 25. Dynamic graphs must not accept arbitrary attribute paths from clients

Dangerous:

```java
// Do not accept user input directly
// as a list of association paths to fetch.
for (String attribute : request.getFetchFields()) {
    graph.addAttributeNodes(attribute);
}
```

Risks:

- Users request fetching associations they are not authorized to see.
- Overly deep graphs cause heavy SQL/DB load.
- Can trigger multiple collections and Cartesian explosion.
- Wrong attribute names throw exceptions.
- Persistence model fetch fields leak as a public API.
- Data is loaded even when the DTO/authorization does not permit it.

A better approach:

```java
public enum OrderView {
    LIST,
    DETAIL
}
```

```java
EntityGraph<PurchaseOrder> graph =
    switch (view) {
        case LIST -> OrderGraphs.list(em);
        case DETAIL -> OrderGraphs.detail(em);
    };
```

The client only selects **one of the server-approved use cases**, while server code decides the graph. Allowing a client to choose DETAIL still requires checking permissions to view the order and related data.

## 26. Entity Graphs do not filter rows inside a collection

Suppose PurchaseOrder has three OrderLine items:

```text
Order#100
├── Line#1 → Product SKU-A
├── Line#2 → Product SKU-B
└── Line#3 → Product SKU-A
```

Screen requirement:

> “Find orders that have at least one SKU-A, but when viewing details, display **all lines**.”

Entity Graph:

```java
Subgraph<OrderLine> lines =
    graph.addSubgraph("lines");

lines.addAttributeNodes("product");
```

**There is no `SKU = A` condition inside the graph.** The graph only declares which associations to load.

If you need to **filter orders** having SKU-A, use an appropriate JPQL/Criteria predicate, such as `EXISTS`:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT line.id
    FROM OrderLine line
    WHERE line.order = o
      AND line.product.sku = :sku
)
```

Then apply the detail graph to the query to load the lines of those matching orders.

Do not confuse them:

- **Filter** determines **which orders** appear in the result.
- **Entity graph** determines **which associations** of those orders are loaded.

## 27. Avoid creating a "filtered collection" using conditional fetch joins

An error-prone idea is combining `JOIN FETCH o.lines` with `WHERE line.product.sku = :sku` and treating `o.lines` as the complete collection.

If a provider accepts that query and initializes the collection with only the filtered lines, the application may mistake that subset for the entire relationship. When the entity remains managed, subsequent modifications to the collection can become dangerous.

A clearer design:

- Use `EXISTS` to filter root entities by child conditions.
- Use an Entity Graph to fetch the **entire collection** when the detail use case truly needs it.
- If the UI only wants **lines matching the SKU**, query OrderLine directly into a filtered DTO without **promising** that `PurchaseOrder.lines` is fully initialized.

Entity Graph provides no standard API to attach a WHERE clause to individual `Subgraph` instances to filter collection elements.

## 28. Comparing Entity Graphs with JPQL JOIN FETCH

An explicit fetch join:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.status = :status
```

A query using a graph:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
```

and:

```java
query.setHint("jakarta.persistence.fetchgraph", graph);
```

When the graph only has Customer, both can satisfy the requirement to load Customer.

| Aspect | `JOIN FETCH` | Entity Graph |
|---|---|---|
| Where is the fetch plan placed? | Inside the JPQL query | Separated into annotation/runtime metadata |
| Can change graph without editing WHERE? | Must edit the JPQL string | Easier |
| Can declare nested associations? | Write multiple fetch joins | Subgraph |
| Must SQL be a single JOIN? | Provider's final plan is not guaranteed | Not guaranteed |
| Depends on query type? | Suitable entity SELECT | Suitable entity SELECT/find |
| Risk of fetching overly large collections? | Yes | Yes |
| Good for named reusable fetch plans? | Via named queries | Via @NamedEntityGraph |

**Entity Graph is not a "faster JOIN FETCH"**. It is a different way to declare fetch plans, often helping separate data-fetching policy from query conditions.

## 29. Regular JOIN and FETCH are different

The Criteria API allows:

```java
Join<PurchaseOrder, Customer> customerJoin =
    root.join("customer", JoinType.INNER);
```

to filter:

```java
cq.where(cb.equal(
    customerJoin.get("region"), "HCM"
));
```

However, an ordinary `join()` does not require initializing `root.customer` on the resulting entities.

A proper combination can be:

```java
Join<PurchaseOrder, Customer> customer =
    root.join("customer", JoinType.INNER);

cq.where(cb.equal(customer.get("region"), "HCM"));

TypedQuery<PurchaseOrder> query =
    em.createQuery(cq);

query.setHint(
    "jakarta.persistence.fetchgraph",
    OrderGraphs.list(em)
);
```

Here:

- The Criteria JOIN serves the **region predicate**.
- The Entity Graph requests that **Customer be loaded**.

The provider might reuse the same SQL JOIN or generate extra SQL/joins; you must observe the actual SQL instead of inferring from the number of Java methods called.

## 30. Subgraphs on to-many risk multiplying SQL rows

Suppose:

```text
Order#100 has 3 lines.
Order#101 has 5 lines.
Order#102 has 1 line.
```

If the provider implements the `lines` fetch graph with a JOIN, the SQL result set may contain:

```text
Order#100 + Line#1
Order#100 + Line#2
Order#100 + Line#3
Order#101 + Line#4
...
Order#101 + Line#8
Order#102 + Line#9
```

Three orders but nine SQL rows.

When fetching `lines.product`, Product is to-one from Line, so it usually does not multiply rows further per Product on each Line, though it increases the columns and data to transfer.

**Loading a collection does not mean returning just one SQL row per root entity.** The provider must assemble rows back into the object graph, which has JDBC, CPU, and RAM costs.

### Appropriate cases

- A detail page with one order and a moderate number of lines.
- A small, already identified batch of orders.
- Needing to operate on the entire collection within a transaction.

### Cases to avoid

- Lists of thousands of orders.
- Direct paginated APIs combined with collection graphs.
- Exporting millions of rows when only a few fields are used.
- Fetching multiple large collections simultaneously.

## 31. Pagination issues with graphs containing collections

Risky example:

```java
EntityGraph<PurchaseOrder> graph =
    OrderGraphs.detail(em);

List<PurchaseOrder> page = em.createQuery(
    """
    select o
    from PurchaseOrder o
    order by o.createdAt desc, o.id desc
    """,
    PurchaseOrder.class
)
.setHint("jakarta.persistence.fetchgraph", graph)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

The detail graph includes the to-many `lines`. If the provider executes it via SQL JOIN, a PurchaseOrder with multiple lines produces multiple SQL rows.

SQL `LIMIT 20` applied to SQL rows could cut a collection in half or produce fewer than 20 distinct orders. To keep graph results complete, the provider may:

- Paginate in memory after loading many rows, causing slowness and high RAM usage.
- Apply another secondary loading strategy.
- Emit a warning or error depending on provider settings.
- Use a version-specific execution strategy.

In Hibernate, there is a configuration to detect pagination combined with collection fetching:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

This setting is Hibernate-specific; how it is configured in your Spring Boot/version should be verified against your environment.

**Do not conclude pagination is safe simply because no explicit `JOIN FETCH` was written.** A graph containing a to-many association can lead to the exact same issue when the provider chooses JOIN loading.

## 32. Two-step strategy: paginate root IDs then fetch the graph

When you need the **20 latest orders with full lines**, one pattern is:

1. Query only the root IDs with stable ordering and pagination.
2. Run a second query fetching the entity graph for those exact IDs, **without paginating** over the collection fetch result.
3. Re-sort according to the page's ID order because `IN (:ids)` does not guarantee preserving order.

### Step A: fetch page IDs

```java
List<Long> ids = em.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(pageIndex * pageSize)
.setMaxResults(pageSize)
.getResultList();
```

### Step B: fetch the graph for the ID set

```java
if (ids.isEmpty()) {
    return List.of();
}

EntityGraph<PurchaseOrder> graph =
    OrderGraphs.detail(em);

List<PurchaseOrder> fetched = em.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    where o.id in :ids
    """,
    PurchaseOrder.class
)
.setParameter("ids", ids)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

The `return List.of()` snippet assumes this code is inside a method returning a list, not a standalone class-level fragment.

### Step C: preserve page ordering

```java
Map<Long, PurchaseOrder> byId = fetched.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> orderedPage = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

This snippet uses `java.util.Map`, `Objects`, `java.util.function.Function`, and `java.util.stream.Collectors`.

Because the page IDs were determined upfront, the second query loads the graph for that exact set of roots.

### Limitations

- There are **two SQL/query phases**, not an automatic single-snapshot transaction.
- Data can change between the two statements under common isolation levels.
- Large ID lists may exceed database bind parameter limits.
- Sorting must be stable, such as `createdAt DESC, id DESC`.
- For some systems, keyset pagination may perform better than high offsets.
- Fetching two collections at once can still cause SQL row explosion even when IDs are bounded.

The goal of this pattern is **not paginating directly over a collection JOIN result**, rather than guaranteeing every query problem becomes cheap.

## 33. Count queries must not use fetch graphs containing collections

When building a paginated API, you need:

- Content: the orders on the current page.
- Total: the total number of orders matching the filter.

Count query:

```java
Long total = em.createQuery(
    """
    select count(o)
    from PurchaseOrder o
    where o.status = :status
    """,
    Long.class
)
.setParameter("status", OrderStatus.PAID)
.getSingleResult();
```

Do not apply the detail graph to the `count(o)` query:

```java
// Unnecessary and may be rejected by the provider.
countQuery.setHint(
    "jakarta.persistence.fetchgraph",
    detailGraph
);
```

A count query does not return PurchaseOrder entities to attach fetched data to; loading Customer/Lines/Product makes no sense when the result is just a Long.

If the count must filter by a collection, use `EXISTS` or `COUNT(DISTINCT o)` with a semantic JOIN, **not a collection fetch**.

## 34. Does `DISTINCT` solve every collection-fetching problem?

A JPQL query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
WHERE o.status = :status
```

combined with a graph containing a collection can express the intent that each PurchaseOrder appears once in the result list.

However:

- `DISTINCT` does not eliminate the need to read data for all OrderLines to fetch the full collection.
- SQL can still return multiple rows for one order.
- The provider may deduplicate entity results in the ORM rather than solely in SQL.
- It does not make SQL LIMIT/OFFSET over collection-fetching results safe by default.
- It does not cure Cartesian products when fetching multiple collections.
- If the query uses scalar/DTO projections or complex ordering, `DISTINCT` semantics must be examined separately.

**DISTINCT manages result uniqueness, not graph size or hydration cost.**

## 35. Fetching two collections can cause a Cartesian explosion

Suppose a PurchaseOrder has:

- 5 lines.
- 4 shipments.

Graph:

```java
EntityGraph<PurchaseOrder> graph =
    OrderGraphs.detail(em);

graph.addAttributeNodes("shipments");
```

If the provider join-fetches both `lines` and `shipments`, SQL can generate up to:

```text
5 lines × 4 shipments = 20 rows for one PurchaseOrder
```

With 100 orders, the row count can become very large. This increases:

- data transferred over JDBC;
- CPU spent handling duplicate IDs;
- persistence context memory;
- risk of duplicate collection elements;
- sorting/deduplication time;
- SQL execution plan complexity.

In Hibernate, simultaneously fetching multiple bags can throw `MultipleBagFetchException`. This is a Hibernate-specific error/limitation, not an exception that every JPA provider must throw.

**Do not convert all `List` fields into `Set` just to avoid the multiple bags error.** Changing collection types must follow domain semantics; SQL row multiplication can still occur.

## 36. When multiple collections are needed, load them under control

The detail screen has both lines and shipments. One approach:

1. Load PurchaseOrder with a graph containing Customer and Lines → Product.
2. Load Shipments with a separate query or batch fetching by order IDs.
3. Map everything to DTOs within the transaction.
4. Avoid a single SQL query fetching two large collections at once.

Example shipments query:

```java
List<Shipment> shipments = em.createQuery(
    """
    select s
    from Shipment s
    where s.order.id = :orderId
    order by s.id
    """,
    Shipment.class
)
.setParameter("orderId", orderId)
.getResultList();
```

Or if only tracking codes are needed, return DTOs/scalars instead of full Shipment entities.

The advantage is not that "one query is always slower than two queries", but **controlling cardinality**: two separate queries may transfer 5 + 4 rows instead of 5 × 4 when joining two collections.

Of course, round trips increase; measure on realistic workloads to balance them. For many orders, batch loading can be more efficient than one query per order.

## 37. Entity Graphs do not replace DTO projections

An order list only needs:

```text
orderId, orderCode, customerName, totalAmount
```

A DTO:

```java
public record OrderSummaryDto(
    Long orderId,
    String orderCode,
    String customerName,
    BigDecimal totalAmount
) {}
```

JPQL constructor expression:

```jpql
SELECT NEW com.example.dto.OrderSummaryDto(
    o.id,
    o.orderCode,
    c.displayName,
    o.totalAmount
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :status
```

This query returns DTOs, avoiding instantiating managed PurchaseOrders and eager-fetching Customer only to map them afterward.

### When is a DTO the better choice?

- The API only needs a few columns.
- Many rows are returned.
- Entities do not need updates after reading.
- You want to avoid serializing an object graph.
- The query has aggregates, GROUP BY, or complex projections.
- You need a stable response decoupled from entity mappings.

Entity Graphs fit when the use case **needs entities and their associations**, not when only a few scalar values are required.

## 38. Entity Graphs do not alter how SELECT filters data

A query:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.status = :status
```

combined with the detail graph still **only** fetches orders matching `status`. It does not automatically add filters by Customer.region, Product.sku, or authorization.

If filtering by Customer is needed:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.region = :region
  AND o.status = :status
```

The graph can fetch Customer after the query selects the right orders.

**A graph does not generate WHERE predicates**, nor does it turn a collection association into a request-filtered list.

This matters because some developers confuse "only declaring customer in the graph" with "only selecting orders that have a customer". Fetch plans do not replace join/filter semantics.

## 39. Spring Data JPA: using a named `@EntityGraph`

Spring Data JPA provides the `org.springframework.data.jpa.repository.EntityGraph` annotation to apply graphs directly on repository methods.

Example:

```java
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.util.List;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(
        value = "PurchaseOrder.list",
        type = EntityGraph.EntityGraphType.FETCH
    )
    @Query("""
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """)
    List<PurchaseOrder> findListWithCustomer(
        @Param("status") OrderStatus status
    );
}
```

In this snippet:

- Spring Data's `@EntityGraph` references the declared JPA graph name.
- `EntityGraph.EntityGraphType.FETCH` here is the nested enum inside the Spring Data annotation, not the `jakarta.persistence.EntityGraph` class.
- `@Query` defines conditions and ordering.
- The result is a list of managed entities with the fetch plan applied according to the graph.

Do not confuse the two `EntityGraph` types: **JPA EntityGraph is a runtime metadata object**, whereas **Spring Data @EntityGraph is an annotation on a repository method**.

## 40. Spring Data JPA: ad hoc `attributePaths`

Spring Data also supports declaring paths directly on the method without a named JPA graph:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {
        "customer",
        "lines.product"
    })
    @Query("""
        select o
        from PurchaseOrder o
        where o.id = :id
        """)
    List<PurchaseOrder> findDetail(
        @Param("id") Long id
    );
}
```

In Spring Data JPA, dotted paths like `"lines.product"` can be used to build an ad hoc graph along the association path.

If only one order by ID is needed, the method can return `Optional<PurchaseOrder>` or `List<PurchaseOrder>` depending on the contract; the example above uses `List` to avoid mixing optional handling into the fetch illustration.

Advantages:

- Concise.
- Fetch plan sits right next to the repository query.
- No separate `@NamedEntityGraph` needed for a small method.

Limitations:

- Strings can break during refactoring.
- Multiple methods easily copy paths inconsistently.
- Unsuitable when the graph is very deep/complex.
- If used on a method returning `Page<PurchaseOrder>` with to-many `lines`, the pagination risk remains.

## 41. Spring Data Page with to-many graphs: proceed with caution

A repository method like:

```java
@EntityGraph(attributePaths = {
    "customer",
    "lines.product"
})
Page<PurchaseOrder> findByStatus(
    OrderStatus status,
    Pageable pageable
);
```

can lead to pagination with a fetched collection. Some providers will warn or paginate after loading wide data.

Do not assume Spring Data `Page` solves the problem solely by separating the count query. The **content query** can still fetch the collection and generate many SQL rows.

Options:

- Use a graph fetching only Customer on the Page query.
- Fetch a page of root IDs and then fetch details by IDs.
- Use a DTO projection for the list page.
- Load lines separately by the Order IDs on the page.
- Use batch fetching when appropriate.

The count query also needs attention; do not mechanically apply a detail graph to count queries.

## 42. When to use named graphs in Spring Data?

A guideline:

- **Stable use case repeated across multiple repositories/services** → `@NamedEntityGraph`.
- **Simple method needing a few paths** → `@EntityGraph(attributePaths=...)`.
- **Fetch plan depending on server-controlled runtime conditions** → EntityManager dynamic graph/custom repository.
- **Returning only a few fields** → DTO projection/interface projection.
- **Need a graph containing multiple collections on Page** → revisit the design, usually split queries.

Using the Spring Data annotation does not alter JPA graph semantics; it only configures the fetch hint through the repository abstraction.

## 43. Entity Graphs and native SQL

`createNativeQuery(...)` returns results from SQL written by the developer. A native query can map entities or DTOs via result set mapping, but you should not assume Entity Graph hints have the same capability or effect across all native SQL result styles.

Standard Entity Graphs are designed for **entity load/query fetch plans**. With native SQL:

- The SQL already dictates tables, columns, and JOINs.
- If returning DTOs/scalars, the graph has no owner entity for fetching associations.
- If returning entities, whether a graph/hint applies and hydrates nested associations must be verified per provider/version.
- For specialized SQL needs, you can choose a native query returning DTOs or separate queries to load associations.

When portability across JPA providers is a goal, **prefer using Entity Graphs on `find()`, JPQL, or Criteria entity queries**, which are the use cases more clearly specified by JPA.

## 44. Graphs when the persistence context already contains the entity

Example:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

// Later, want the detail graph with lines/product.
PurchaseOrder again = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", detailGraph)
);
```

Within the same persistence context, `order` and `again` may be the **same managed instance** via the identity map. You should not assume the second `find()` must reload every association as if the entity had never been loaded.

This matters when:

- Units of work are long-lived.
- Multiple services call `find()` with the same ID.
- A query runs after the object is already in the first-level cache.
- An association is already loaded or holds stale state.

If reloading the entity with a graph and ensuring consistency is required, you can consider `refresh()` with properties where supported by the provider/spec:

```java
em.refresh(
    order,
    Map.of("jakarta.persistence.fetchgraph", detailGraph)
);
```

However, `refresh()` can **overwrite unflushed changes**. Do not use it as an arbitrary trick to force a fetch graph. It is better to design the unit of work and fetch plan **properly from the point data is read**, rather than forcing a reload while modifying entities.

## 45. Graphs do not solve every LazyInitializationException

Example:

```java
PurchaseOrder order = orderService.findForList(orderId);

// Persistence context is closed.
order.getLines().size();
```

If the list graph only fetches Customer, `lines` may still be LAZY and unloaded. In Hibernate, accessing the collection after the session closes can throw `LazyInitializationException`.

You should not react by:

- Turning on EAGER for all relationships.
- Automatically using the detail graph for every query.
- Keeping database transactions open throughout serialization without clear need and control.
- Relying on Open Session in View to mask poor query design.

A sensible approach:

1. Determine which fields the response needs.
2. Choose an appropriate graph/DTO **inside the service transaction**.
3. Map to a DTO before leaving the service boundary.
4. Only fetch associations that the DTO/use case actually uses.

An Entity Graph is part of an **intentional fetch plan**, not a guarantee that every lazy getter everywhere is safe.

## 46. Mapping to DTOs directly inside the service

A detail DTO:

```java
public record OrderLineView(
    Long id,
    String sku,
    Integer quantity
) {}

public record OrderDetailView(
    Long id,
    String orderCode,
    String customerName,
    List<OrderLineView> lines
) {}
```

Service:

```java
@Transactional(readOnly = true)
public OrderDetailView getDetail(Long orderId) {

    EntityGraph<PurchaseOrder> graph =
        OrderGraphs.detail(em);

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId,
        Map.of("jakarta.persistence.fetchgraph", graph)
    );

    if (order == null) {
        throw new EntityNotFoundException(
            "Order not found"
        );
    }

    List<OrderLineView> items = order.getLines()
        .stream()
        .map(line -> new OrderLineView(
            line.getId(),
            line.getProduct().getSku(),
            line.getQuantity()
        ))
        .toList();

    return new OrderDetailView(
        order.getId(),
        order.getOrderCode(),
        order.getCustomer().getDisplayName(),
        items
    );
}
```

This example assumes Java packages/imports and Spring transactions are configured. In multi-tenant setups, you must verify permission to view the order before returning details; `find()` by ID alone does not replace authorization.

Benefits:

- The entity graph is used within a valid persistence context.
- The DTO has a clear structure, avoiding accidental serialization of the full entity graph.
- Avoids bidirectional reference cycles `Order ↔ Line`.
- Does not expose proxy/Hibernate-specific types directly to the API.
- Fetch plan and response contract are designed together.

## 47. Do not assume Entity Graphs guarantee collection ordering

Graph:

```java
graph.addSubgraph("lines")
     .addAttributeNodes("product");
```

requests fetching Lines/Product, but **does not sort Lines by ID**.

If ordering in the UI is required, design it explicitly:

- `@OrderBy("id ASC")` or appropriate `@OrderColumn` mapping;
- sort in the DTO mapper if the collection is already loaded and not too large;
- a separate query with an explicit `ORDER BY`;
- or a `displayOrder` field in the domain.

Do not infer from any arbitrary SQL JOIN order that `order.getLines()` will always sort the same way across runs.

Likewise, EntityGraph does not generate `ORDER BY o.createdAt` for the root list. The query must still specify ordering separately.

## 48. Entity Graphs do not govern transactions or locking

A detail graph does not mean:

- Rows are locked.
- The result is an immutable snapshot.
- Another transaction cannot add an OrderLine.
- Phantom reads cannot occur.
- Entities are automatically version-checked at read time.
- Data is authorized for the tenant.

Other tools address those concerns:

- `@Transactional`, isolation levels.
- `LockModeType.OPTIMISTIC` or `PESSIMISTIC_WRITE` when appropriate.
- Database FK/UNIQUE/CHECK constraints.
- Authorization/tenant predicates.
- `@Version` and domain invariants.
- Query result freshness, cache policy.

A fetch plan is not concurrency control.

## 49. Entity Graphs and security/PII

Suppose Product has internal information, or Customer has addresses, email, and sensitive data. Adding Customer to a graph can cause the provider to load Customer state, including basic fields per fetch semantics.

Therefore:

- **Do not use graphs as a mechanism to restrict visible columns.**
- Do not return entities directly from an API when you only want to expose a subset of fields.
- Do not let clients arbitrarily choose graphs/attributes.
- Verify tenant/authorization before returning data.
- Use DTO projections or mappers to control exact output fields.
- Be careful with SQL/bind logging if it contains sensitive data.
- Having an admin detail graph and a user graph does not replace authorization.

A seemingly small graph can still load sensitive data through a to-one association; whether that data is returned is an API/service decision, not a JPA graph decision.

## 50. Graphs and the second-level cache

JPA has a first-level cache inside the persistence context; Hibernate or another provider may support an application-wide second-level cache.

When applying an Entity Graph:

- Some attributes/entities may already be in cache.
- Some require extra database SELECTs.
- Actual SQL plans depend on cache hits/misses and the provider.
- Entity Graphs do not guarantee all data is always read directly from the database.
- Graphs do not invalidate stale second-level cache entries if data is modified outside the ORM.

When evaluating performance, compare both cold cache and warm cache. If the system uses native bulk DML or stored procedures that modify data, consider cache invalidation and refresh according to provider strategy.

**Do not conclude graph A is faster than graph B from a single run when the cache happened to be warm.**

## 51. Overly deep fetches and bidirectional relationship cycles

The model has:

```text
PurchaseOrder.lines
    → OrderLine.order
        → PurchaseOrder.lines
            → ...
```

If a dynamic graph is built by automatically traversing every relation, code can create an overly deep graph structure or loops in graph construction logic.

EntityGraph is metadata with explicitly declared attribute nodes; JPA itself does not force you to traverse back across the entire object graph.

Practical guidelines:

- Define a **maximum depth** for use-case fetches.
- Do not include the back-reference `OrderLine.order` when already loading Lines from that Order.
- Use DTOs to break cycles when returning API responses.
- Limit the number of collections.
- Do not build an uncontrolled recursive graph builder based on reflection over all fields.

A just-enough graph is usually better than a graph trying to cover the whole domain model.

## 52. Fetch plan for list screens

Suppose the UI displays 20 orders:

```text
| Order Code | Created | Status | Customer |
```

Option A — Small Entity Graph:

```java
EntityGraph<PurchaseOrder> graph =
    OrderGraphs.list(em);

List<PurchaseOrder> orders = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    PurchaseOrder.class
)
.setParameter("status", status)
.setHint("jakarta.persistence.fetchgraph", graph)
.setMaxResults(20)
.getResultList();
```

Then map to DTOs inside the service.

Option B — DTO projection:

```jpql
SELECT NEW com.example.dto.OrderSummaryDto(
    o.id,
    o.orderCode,
    c.displayName,
    o.totalAmount
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

If the UI only needs a few columns, a DTO projection can have less overhead. If the service needs to continue operating on managed PurchaseOrder/Customer instances, a small graph can make sense.

**There is no single right choice for every use case.** Choose based on the data needed and actual cost.

## 53. Fetch plan for detail screens

A detail screen returns:

```text
OrderDetailView
├── ID / code / status
├── Customer.displayName
└── Lines[]
    ├── quantity
    └── Product.sku / Product.name
```

Graph:

```java
EntityGraph<PurchaseOrder> graph =
    OrderGraphs.detail(em);
```

Querying a single ID:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

Since there is only one root order, collection fetching can work well if the number of lines is moderate. If a single order has tens of thousands of lines, even the detail screen should not load them all; instead, **paginate OrderLine itself** and return selective slices of data.

A to-many graph does not provide pagination **inside the collection**, so query/API design must change when collections are very large.

## 54. Fetch plan for customer support screens

A support agent may need:

- Order and Customer;
- the latest Shipment status;
- without Product details.

You do not necessarily reuse the existing detail graph if it loads all Lines/Product.

One approach:

```java
EntityGraph<PurchaseOrder> supportGraph =
    em.createEntityGraph(PurchaseOrder.class);

supportGraph.addAttributeNodes("customer");
```

Then fetch the latest Shipment with a separate query:

```java
List<Shipment> latest = em.createQuery(
    """
    select s
    from Shipment s
    where s.order.id = :orderId
    order by s.shippedAt desc, s.id desc
    """,
    Shipment.class
)
.setParameter("orderId", orderId)
.setMaxResults(1)
.getResultList();
```

Goal: avoid fetching all `shipments` when the UI only shows the most recent event. EntityGraph only says **fetch the association**; it does not say "fetch only the single latest element in the collection".

Splitting the query lets the use case be expressed more accurately.

## 55. Fetch plan for large exports and reports

An export of millions of orders may only need:

```text
orderCode, totalAmount, customerName, status
```

If using the detail graph, Hibernate may hydrate PurchaseOrder, Customer, Lines, and Product for **every row**, exhausting memory.

Instead, use DTO/scalar projection, provider-supported streaming, or batch/keyset pagination:

```jpql
SELECT NEW com.example.dto.ExportOrderDto(
    o.orderCode,
    o.totalAmount,
    c.displayName,
    o.status
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.createdAt >= :start
  AND o.createdAt < :end
ORDER BY o.id
```

The DTO `ExportOrderDto` is a hypothetical class with a matching constructor, which must actually be declared to run.

For large exports, also watch out for:

- Application memory limits.
- JDBC fetch size/streaming.
- Transaction snapshots and isolation.
- Batching/chunk boundaries.
- File read/write throughput.
- Authorization and masking sensitive data.

Entity Graphs are not the optimal tool for every kind of report.

## 56. Named graphs with subtypes/subgraphs: advanced concept

In models with inheritance, the same association may reference a base entity while holding multiple subtypes at runtime.

Example:

```text
PaymentMethod
├── CardPaymentMethod
└── BankTransferMethod
```

Some JPA Entity Graph capabilities allow declaring subgraphs by **managed subtype** or adding polymorphic-specific attributes; exact API/annotation details and support depend on the Jakarta Persistence version.

Design principles:

- Root graph must be compatible with the managed entity type.
- A subgraph can only describe attributes valid on that branch's entity/embeddable type.
- Do not write `addSubgraph("nonExistingProperty")` expecting the provider to ignore it.
- With deep inheritance, test fetching subtype associations on the real provider and dialect.
- If responses differ completely by subtype, use-case-specific DTOs/mappings may be easier to maintain than an oversized polymorphic graph.

The more common problem in applications is to-one/to-many subgraphs; only use polymorphic graphs when the model genuinely calls for them.

## 57. Map-valued associations and key subgraphs

JPA Entity Graphs can also describe deeper paths on **map-valued attributes**; in mappings where the map key is a managed entity, you may need a graph for the **map key**, distinct from the graph for the map value.

The APIs look like:

```java
graph.addSubgraph("someMapAssociation");

// When the map key is suitable for creating a subgraph:
graph.addKeySubgraph("someMapAssociation");
```

Important conditions:

- The actual mapping must have a JPA-managed `Map<K,V>`.
- Value vs. key subgraphs must match the element types.
- You cannot expect `addKeySubgraph` to work with a scalar `String` key as if String were an entity with associations.
- Map entry counts can still increase the amount of data loaded.

The example only illustrates the API; the base PurchaseOrder model here does not declare a Map association. Do not add a key subgraph unless the domain actually needs to read nested associations of an entity key.

## 58. When a graph is not applied as expected

Some symptoms:

**A. SELECTs still occur after the query when reading Product**

The graph may only include `lines` without `lines.product`:

```java
graph.addAttributeNodes("lines");
// Missing product subgraph.
```

Solution:

```java
Subgraph<OrderLine> lines = graph.addSubgraph("lines");
lines.addAttributeNodes("product");
```

**B. Graph is right, yet many SQL statements are still seen**

Not necessarily a bug. JPA graphs describe fetch requirements; the provider may use multiple SELECTs, batching, or caching. Measure round trips and compare against a baseline.

**C. Query becomes very slow after adding a graph**

The new graph fetches a large collection or multiple collections, multiplying rows/memory. Shrink the graph or split queries.

**D. List query pagination suddenly becomes slow**

A to-many graph forces the provider to handle pagination in RAM. Switch to a to-one graph, DTO, or two-phase IDs.

**E. `IllegalArgumentException` when building the graph**

Attribute name may be wrong or not a relationship/managed type valid for a subgraph. Check mappings, static metamodel, and paths.

**F. `getEntityGraph(name)` cannot find the graph**

The named graph annotation is not on a managed entity in the persistence unit, the name is wrong, or metadata wasn't redeployed.

**G. JSON response leaks more fields than intended**

The entity was serialized directly; fetch graphs are not security filters. Use explicit contract DTOs.

**H. Fetchgraph does not make an EAGER association disappear from SQL**

Providers are permitted to load additional state/strategies depending on mapping and version. Do not rely on graphs to eliminate every fetch; measure and verify provider behavior.

## 59. Observing SQL and checking for N+1

With Hibernate/Spring Boot in development, you can configure logging:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Warning: SQL bind logging can record emails, customer IDs, or sensitive data. Do not enable it uncontrolled in production.

When testing list/detail graphs, observe:

1. How many SQL statements execute from query to DTO mapping?
2. After iterating `getCustomer()`, are extra SELECTs triggered?
3. After iterating `getLines()`, are extra SELECTs triggered?
4. Does each `line.getProduct()` cause N+1?
5. How many rows does the JOIN result set have compared to root entities?
6. Is `shipments` fetched even though the use case doesn't need it?
7. Does pagination happen in the database or in memory?
8. Are there `MultipleBagFetchException` or pagination-over-collection-fetch warnings?
9. Are large columns repeated many times in SQL?
10. How does performance differ between cold and warm caches?

A reasonable graph usually reduces N+1, though it does not necessarily reduce total bytes in every case. Evaluate **statement count, row count, data size, and execution time** together.

## 60. N+1 does not happen only on Customer

A query that already fetches Customer:

```java
graph.addAttributeNodes("customer");
```

may eliminate N+1 when reading Customer, yet still leave:

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(line.getProduct().getSku());
    }
}
```

N+1 can still occur at the Lines and Product levels if they are absent from the graph, or trigger many collection loads.

Do not fix N+1 by fetching every association every time extra SQL shows up. Ask:

- Does this list use case really need Lines/Product?
- Can we return a DTO projection instead of hydrating collections?
- Can we batch-load Lines by order IDs?
- Should Lines be paginated separately?
- Can Lines/Product be fetched only in single-order detail?

The right solution is **choosing the data shape for the use case**, not expanding the graph endlessly.

## 61. Graphs and batch fetching

Providers like Hibernate support batch loading of LAZY associations, for example via `@BatchSize` or default batch fetch size configuration.

Idea:

```text
Instead of:
  SELECT lines WHERE order_id = 1
  SELECT lines WHERE order_id = 2
  SELECT lines WHERE order_id = 3
  ...

Batching can run:
  SELECT lines WHERE order_id IN (1, 2, 3, ...)
```

**Batch fetching is not Entity Graph.**

- Graph says which associations should be eager for a query.
- Batch fetching says how to group association loads into batches when accessed.
- The two mechanisms can complement each other.

For lists of many orders needing Lines without immediately JOIN-fetching the collection inside a paginated query, batch fetching or secondary queries can be an appropriate strategy.

Measure against the real database because an overly large batch size increases SQL parameter counts and memory.

## 62. Graphs and multi-request cache/state management

Do not cache an `EntityManager` or a global mutable `Stored graph builder` for multiple threads to modify concurrently:

```java
// Design to avoid if requests mutate the graph together:
static EntityGraph<PurchaseOrder> SHARED_MUTABLE_GRAPH;
```

EntityManager is not thread-safe, and dynamic graph structures can be mutated via `addAttributeNodes()/addSubgraph()`.

Instead:

- Use clearly named graph metadata.
- Or build a fresh dynamic graph per request/use case.
- If you want to reuse construction logic, reuse a **factory method** rather than mutating the same graph from multiple threads.
- Do not cache a managed entity from one request and use it in another EntityManager as if it were still managed.
- If using a second-level cache, handle it per the provider contract rather than holding Java object references indefinitely.

Entity Graph is **fetch plan** metadata, not a session-sharing mechanism.

## 63. Comparing EntityGraph, DTO, Fetch Join, and Batch Loading

| Approach | Good when | Risks/limitations |
|---|---|---|
| Dynamic EntityGraph | Fetch plan varies across several use cases | Path strings, risk of accidentally fetching too wide |
| `@NamedEntityGraph` | Stable, frequently reused graph | Verbose metadata, error-prone string names |
| JPQL `JOIN FETCH` | Fixed query needing a few associations | Fetch logic coupled to JPQL; to-many pagination |
| Criteria `fetch()` | Criteria query needing a fixed fetch plan | Fetch is not a portable Join Path; hard for count queries |
| EntityGraph + Criteria | Dynamic query separated from fetch plan | Must manage both query tree and graph |
| DTO projection | Only a few fields/aggregates needed | No managed entity graph for updates |
| Batch fetching | Many lazy associations loaded in groups | Provider-specific config, still extra round trips |
| Query IDs then fetch graph | Root page with collection | Two query phases, must restore ID order |
| Separate child query | Large child list or only a subset needed | Multiple queries, needs transaction coordination |

There is no single "best practice" for every screen. **Correct results, SQL cost, and maintainability** are the real criteria.

## 64. Process for designing a graph by use case

Before writing `addAttributeNodes`, answer these questions:

**Step 1 — Identify the output type**

Returning managed entities for business processing, DTOs for an API, or scalar aggregates?

**Step 2 — Identify the root entity**

For example, an order screen picks `PurchaseOrder`, rather than picking `Customer` and fetching all orders just to find one order.

**Step 3 — Sketch the association paths actually read**

Template:

```text
PurchaseOrder
├── customer.displayName
└── lines[]
    ├── quantity
    └── product.sku
```

**Step 4 — Separate to-one and to-many**

To-one fetches usually have easily controlled cardinality; to-many fetches can multiply SQL rows.

**Step 5 — Choose named or dynamic graph**

Reused frequently → named. Flexible by feature → dynamic factory with controlled variants.

**Step 6 — Choose fetchgraph or loadgraph**

Want an intentional minimal eager graph → fetchgraph. Want to supplement defaults → loadgraph.

**Step 7 — Attach graph to find/JPQL/Criteria/Spring Data**

Do not forget to keep WHERE, ORDER BY, and authorization in the query/service.

**Step 8 — Check pagination**

Does the graph contain to-many? Consider two query phases or batch loading.

**Step 9 — Map to DTO if returning from an API**

Do not serialize the raw entity graph uncontrolled.

**Step 10 — Measure actual SQL**

Inspect statements, rows, duplicates, cache behavior, and latency with representative data.

Diagram:

```mermaid
flowchart TD
    A["What data does the use case need?"] --> B{"Need managed entity?"}
    B -->|"No"| C["Prefer DTO / scalar projection"]
    B -->|"Yes"| D["Sketch association paths"]
    D --> E{"Any to-many collection?"}
    E -->|"No"| F["Small to-one graph"]
    E -->|"Yes"| G{"Multiple roots or pagination?"}
    G -->|"Yes"| H["Page IDs + fetch / batch load"]
    G -->|"No"| I["Detail graph with subgraph"]
    F --> J["Choose named / dynamic"]
    H --> J
    I --> J
    J --> K["fetchgraph or loadgraph"]
    K --> L["Apply to query, keep WHERE/security"]
    L --> M["Map DTO and observe SQL"]
```

## 65. Common errors and how to fix them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Graph not found by name | Annotation not scanned or wrong name | Check managed entity, graph name, and persistence unit |
| `addSubgraph("product")` throws error | Product is not an attribute of current root | Create subgraph from `lines` first |
| `addAttributeNodes("customer_id")` fails | Used SQL column name instead of Java field | Use `"customer"` |
| Customer still causes N+1 | Query lacks hint or graph lacks Customer | Check hint and SQL |
| Product still causes N+1 | Only fetched Lines, missing Product | Add `lines.product` subgraph |
| Fetchgraph doesn't reduce SELECTs as expected | Provider uses secondary selects/cache | Observe execution strategy, don't assume single JOIN |
| Detail graph makes list query slow | Fetching to-many Lines for too many orders | Use list graph/DTO |
| Page misses roots or paginates in RAM | Collection fetch combined with pagination | Two-phase IDs + fetch/batch |
| COUNT query fails | Applied fetch graph to query returning Long | Never apply graph to count queries |
| `MultipleBagFetchException` | Hibernate tries to fetch multiple bag collections | Split collections; don't blindly switch List to Set |
| Duplicate result entities | Collection JOIN multiplies rows | Use DISTINCT when needed, design query for proper cardinality |
| Expected graph to fetch only SKU-matching Lines | Entity graph does not filter collections | Use EXISTS to filter root; query child separately for subsets |
| LazyInitializationException after service | Graph lacked association used post-transaction | Fetch appropriately and map DTO inside service |
| JSON returns extra fields/cycles | Serialized entity graph directly | Use explicit contract response DTOs |
| fetchgraph vs loadgraph yields different output | EAGER mappings not listed in graph | Understand semantics and verify provider behavior |
| Cannot permanently change LAZY/EAGER defaults | Graph is a per-query plan, does not alter annotations | Place graphs/hints appropriately |
| `getEntityGraph(...)` on subgraph name fails | NamedSubgraph is not a top-level graph | Look up the containing NamedEntityGraph name |
| Deeply nested graph causes memory spike | Unbounded multi-level fetching | Reduce depth, split queries |
| Graph doesn't refresh already loaded data | Entity already managed in first-level cache | Load properly upfront; use refresh only when safe |
| Local tests fast but production slow | Warm cache, small dataset, different cardinality | Representative integration/performance tests |
| Graph with native SQL DTO has no effect | No owner entity being fetched | Use appropriate DTO mapping/projection |
| Lines ordering not preserved | Graph does not sort collections | `@OrderBy`/separate query/DTO sorting |
| Cross-tenant data leak | Graph does not filter by tenant | Query/security predicates and DB isolation |
| Spring Data attributePaths breaks on refactor | String paths not updated with fields | Check mappings/integration tests |
| Graph includes two large collections | Cartesian explosion | Batch/separate queries |

## 66. Exercise 1: graph for a list

Requirement: find the 20 latest PAID orders, showing Customer name, without needing Lines.

Answer:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> result = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.setHint("jakarta.persistence.fetchgraph", graph)
.setMaxResults(20)
.getResultList();
```

Because only to-one Customer is fetched, to-many Lines are not unnecessarily pulled into the paginated query.

## 67. Exercise 2: graph for details

Requirement: fetch one PurchaseOrder, Customer, Lines, and the Product of each Line.

Answer:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

Subgraph<OrderLine> lines =
    graph.addSubgraph("lines");

lines.addAttributeNodes("product");

PurchaseOrder detail = em.find(
    PurchaseOrder.class,
    id,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

A two-level graph suffices: root PurchaseOrder and OrderLine subgraph containing the Product node.

## 68. Exercise 3: declare an equivalent named graph

Requirement: convert the dynamic detail graph to metadata.

Abbreviated answer:

```java
@NamedEntityGraph(
    name = "PurchaseOrder.detail",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "linesWithProduct"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "linesWithProduct",
            attributeNodes = {
                @NamedAttributeNode("product")
            }
        )
    }
)
```

Declare the annotation on an appropriate managed entity, then call `em.getEntityGraph("PurchaseOrder.detail")`.

## 69. Exercise 4: fetchgraph vs loadgraph

Suppose:

```text
customer: LAZY
shipments: LAZY
salesChannel: EAGER
```

The graph only declares Customer.

**Question:** What is the difference between `fetchgraph` and `loadgraph`?

**Answer:** Both request fetching Customer. Loadgraph still respects `salesChannel`'s mapping EAGER; fetchgraph defines the minimal eager set from the graph, though the provider may still fetch extra state. Shipments are not requested eager in either mode when mapped LAZY.

## 70. Exercise 5: find orders with SKU-A and load all lines

Requirement: select orders with at least one SKU-A, returning full Lines (not just SKU-A).

**Suggested answer:**

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.product.sku = :sku
)
```

Attach the detail graph containing `lines.product` to the query. The `EXISTS` condition filters the root; the graph describes loading the collection.

## 71. Exercise 6: 20 orders with Lines

A `Page<PurchaseOrder>` method using `@EntityGraph(attributePaths={"lines.product"})` is too slow.

**Suggested answer:**

- Query a page of 20 IDs with stable ordering.
- Run a second query `WHERE id IN :ids` with the detail graph, without limits on the to-many join.
- Reorder the list according to the ID sequence.
- Count query has no fetch.
- If Lines are huge, switch to batch/child pagination rather than loading all of them.

## 72. Exercise 7: customer support needs only the latest Shipment

**Question:** Should we graph all `shipments` and take the last element?

**Answer:** No if the collection is large. Graphs cannot express "only the latest Shipment". Fetching one Shipment with a separate query having `ORDER BY shippedAt DESC, id DESC` and `setMaxResults(1)`, or a DTO projection, is more appropriate.

## 73. Exercise 8: API only needs three scalar fields

The use case only needs Order ID, code, and Customer name.

**Question:** Is using the detail graph good here?

**Answer:** No. Use JPQL `SELECT NEW ...` or Criteria `cb.construct(...)` to return a DTO directly, avoiding hydrating all Lines/Product.

## 74. Exercise 9: encountering MultipleBagFetchException

A graph contains `lines` and `shipments`, both mapped as bag-style Lists in Hibernate.

**Resolution:** Have the graph fetch one collection; load the other via a separate query/batch; consider a DTO. Do not replace List with Set merely to dodge the exception if the domain requires List semantics.

## 75. Exercise 10: graphs do not enforce authorization

A user accesses `/orders/{id}` belonging to another tenant; the service calls `em.find(..., detailGraph)` by ID and returns a DTO.

**Issue:** Fetch graphs do not restrict tenants. The service must verify viewing rights and use a query with a tenant predicate or reliable tenant isolation. Without authorization, return no graph data in the response.

## 76. Summary

**Entity Graph** is an essential tool in JPA fetch planning because it lets the same entity have **different fetch plans per use case**, instead of fixing everything via `LAZY/EAGER` in mappings.

Dynamic pattern:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

Subgraph<OrderLine> lines =
    graph.addSubgraph("lines");

lines.addAttributeNodes("product");

PurchaseOrder detail = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

Named graph pattern:

```java
@NamedEntityGraph(
    name = "PurchaseOrder.detail",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "linesWithProduct"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "linesWithProduct",
            attributeNodes = {
                @NamedAttributeNode("product")
            }
        )
    }
)
```

And the non-negotiable principles:

1. **EntityGraph describes which attributes need fetching**, not WHERE, ORDER BY, authorization, or specific SQL JOINs.
2. **Subgraphs describe multi-level nested associations**, such as `Order → Lines → Product`.
3. **Named graphs** suit stable fetch plans; **dynamic graphs** suit server-controlled variations.
4. **fetchgraph** and **loadgraph** have different semantics for unlisted attributes, especially EAGER mappings.
5. **To-one graphs are usually safe for lists; to-many graphs require cardinality care**, especially with pagination and multiple collections.
6. **Entity Graphs do not filter collection elements**. Use predicates/subqueries to select roots, and separate child queries when a filtered child list is needed.
7. **Do not apply graphs to count or DTO scalar projections** just because another repository query has one.
8. **Solve N+1 per use case**, not by fetching the entire domain model.
9. **Use DTOs at the service boundary** for API responses to prevent lazy access, cycles, and data leaks.
10. **Measure actual SQL, memory, and row counts** because providers may choose different fetch strategies.

Mastering how to **create entity graphs and subgraphs by use case** helps developers design persistence layers that avoid redundant queries without loading overly wide graphs, keeping clear boundaries between **what data to find**, **what data to load**, and **what data is allowed to be returned to users**.
