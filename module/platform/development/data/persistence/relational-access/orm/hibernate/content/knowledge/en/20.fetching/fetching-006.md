# Entity Graphs and Fetch Profiles for Defining Data to Load in Hibernate ORM

An order detail screen may need the customer, order lines, and each line's product. An order list screen may only need the order code, status, and customer name. If every query loads the same large object graph, the application easily over-reads data, emits extra SQL, or retains too many entities in the persistence context. If defaults load too little, code ends up touching lazy associations one by one and can trigger N+1 queries.

Hibernate ORM and Jakarta Persistence provide ways to **define what data to load per use case**. Two important mechanisms are:

- **Entity graph**: a Jakarta Persistence mechanism to describe which attributes should be fetched when loading an entity. You can declare named graphs or build dynamic graphs in code, applying them to a query or entity find operation.
- **Fetch profile**: a Hibernate-specific mechanism to enable a set of fetch-strategy overrides for associations when a Hibernate `Session` loads entities.

Both decouple the **fetch plan** from default mappings. However, they differ in scope, portability, syntax, and how Hibernate executes SQL. Nor are they projection tools: entity graphs and fetch profiles define which associations to load, whereas DTO projections determine the exact data selected to return.

This lesson progresses from the data-loading problem through declaring and using entity graphs, Hibernate fetch profiles, comparing both mechanisms, and performance limits to keep in mind.

## 1. Why define data to load per use case?

Suppose a sales system has the model:

```text
PurchaseOrder
    |
    +---- customer
    |
    +---- lines
             |
             +---- product
             |
             +---- product
```

Entities can be mapped as follows:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();
}
```

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY)
    private Product product;
}
```

One use case may only need `PurchaseOrder.id` and `status`. Another needs `customer.name`. A detail page may need both `lines.product.name` and `lines.quantity`.

If all associations are declared eager in mappings, every query can pull in unneeded data. If all are lazy, sequentially accessing associations can generate many queries.

### 1.1. N+1 example without an appropriate fetch plan

```java
List<PurchaseOrder> orders = em.createQuery("""
    select o
    from PurchaseOrder o
    order by o.createdAt desc
    """, PurchaseOrder.class)
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
```

If the list has 100 orders and each customer is unloaded, reading names can produce one query for orders plus many queries for customers. Identity maps or caches may reduce query counts when multiple orders share a customer, yet the N+1 pattern remains a risk.

### 1.2. Mappings and fetch plans answer two different questions

- **Mapping** describes relationships and default behavior: which entity references which, which collections are lazy, where foreign keys live.
- **Fetch plan** describes what data to retrieve for a specific read: this time we need `customer` and `lines`, another time only `customer`.

Entity graphs and fetch profiles let you express fetch plans without altering mapping annotations for every screen.

### 1.3. Fetching is not filtering

A fetch plan determines which associations are initialized alongside entity loading. It does not determine:

- Which orders are selected.
- Whether to filter by status or creation date.
- Which attribute to sort by.
- How many rows to paginate.
- Whether the user is authorized to view the order.

Those concerns still belong to the application's queries, specifications, predicates, and authorization checks.

## 2. What is an entity graph?

An **entity graph** describes the entity attribute structure an application wants fetched during a load operation. It is a Jakarta Persistence feature, so it works not only with Hibernate but also with other JPA providers.

An entity graph consists of:

- **Root entity**: the entity type where the graph starts.
- **Attribute nodes**: attributes to be fetched.
- **Subgraphs**: deeper descriptions of attributes on nested associations or embedded attributes inside the graph.
- **Key subgraphs**: descriptions of key attributes when an association is a `Map`, if needed.

For example, a graph for an order detail page:

```text
PurchaseOrder
    |
    +---- customer
    |
    +---- lines
             |
             +---- product
```

The graph can express that when fetching `PurchaseOrder`, the application needs `customer` and `lines`; and for each line, it needs `product`.

An entity graph **does not force** Hibernate to emit exactly one SQL `JOIN`. The provider may use joins, secondary selects, or other suitable strategies to satisfy fetch semantics. Treat the graph as a data requirement, not an SQL blueprint.

## 3. Named entity graphs via annotations

Jakarta Persistence allows declaring named graphs with `@NamedEntityGraph` on an entity.

Example:

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Entity
@Table(name = "purchase_orders")
@NamedEntityGraph(
    name = "PurchaseOrder.detail",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "line-with-product"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "line-with-product",
            attributeNodes = {
                @NamedAttributeNode("product")
            }
        )
    }
)
public class PurchaseOrder {

    @Id
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public UUID getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public List<OrderLine> getLines() {
        return lines;
    }
}
```

The graph named `PurchaseOrder.detail` specifies:

1. Fetch the `customer` attribute of `PurchaseOrder`.
2. Fetch the `lines` collection.
3. For each `OrderLine` in the collection, fetch the `product` attribute.

`@NamedAttributeNode` references **the Java attribute name on the entity**, not the SQL column name. For instance, if the field is `customer` while the column is `customer_id`, the graph still specifies `customer`.

### 3.1. Subgraphs are needed when traversing deeper associations

Writing only:

```java
@NamedAttributeNode("lines")
```

requests fetching the `lines` association. When you also need to specify the `product` attribute on each `OrderLine`, declare a subgraph:

```java
@NamedAttributeNode(
    value = "lines",
    subgraph = "line-with-product"
)
```

and:

```java
@NamedSubgraph(
    name = "line-with-product",
    attributeNodes = @NamedAttributeNode("product")
)
```

To go deeper, declare further subgraphs following the mapping structure. Avoid stuffing every association in the entire domain into one giant graph; each graph should reflect a meaningful read requirement.

### 3.2. Multiple named graphs on the same entity

You can declare multiple graphs for different use cases:

```java
@Entity
@NamedEntityGraphs({
    @NamedEntityGraph(
        name = "PurchaseOrder.summary",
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
                subgraph = "line-product"
            )
        },
        subgraphs = {
            @NamedSubgraph(
                name = "line-product",
                attributeNodes = @NamedAttributeNode("product")
            )
        }
    )
})
public class PurchaseOrder {
    // Entity mapping.
}
```

Here:

- `PurchaseOrder.summary` suits lists needing customer information.
- `PurchaseOrder.detail` suits detail pages needing both order lines and products.

Declaring a graph does not execute a query by itself. Code must retrieve the graph and apply it to a read operation.

## 4. Using named entity graphs with EntityManager

Retrieve a graph by name:

```java
EntityGraph<?> graph = em.getEntityGraph(
    "PurchaseOrder.detail"
);
```

Apply it to a JPQL query using the `jakarta.persistence.fetchgraph` hint:

```java
PurchaseOrder order = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.id = :id
    """, PurchaseOrder.class)
    .setParameter("id", orderId)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getSingleResult();
```

When the query returns, the graph requests that declared attributes be fetched per fetch graph semantics. If you want load graph semantics, switch the hint to `jakarta.persistence.loadgraph`.

### 4.1. Applying a graph to find operations

`EntityManager` also accepts a property map in `find`:

```java
EntityGraph<?> graph = em.getEntityGraph(
    "PurchaseOrder.detail"
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    java.util.Map.of(
        "jakarta.persistence.fetchgraph",
        graph
    )
);
```

This is useful when looking up a single entity by primary key while specifying a fetch plan for that load.

If the entity already exists in the persistence context, `find` may return the existing managed instance. Do not expect applying a graph to revert an already-initialized entity back to unloaded or always issue a fresh query. When testing fetch behavior, use a fresh persistence context or explicitly control entity/cache state.

### 4.2. Using graphs in repository methods

With Spring Data JPA, repositories can use the `@EntityGraph` annotation:

```java
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    @EntityGraph(
        value = "PurchaseOrder.detail",
        type = EntityGraph.EntityGraphType.FETCH
    )
    Optional<PurchaseOrder> findDetailedById(UUID id);
}
```

Spring Data retrieves the named graph and applies it to the query generated for the repository method. This keeps the fetch plan name close to the method expressing the use case.

You can also use an ad-hoc graph via `attributePaths` without declaring a named graph:

```java
@EntityGraph(
    attributePaths = {
        "customer",
        "lines.product"
    },
    type = EntityGraph.EntityGraphType.FETCH
)
Optional<PurchaseOrder> findWithCustomerAndProductsById(UUID id);
```

`attributePaths` uses Java property paths. For example, `lines.product` corresponds to the `lines` collection and the `product` association inside each line.

This feature is a Spring Data JPA integration. If using plain Jakarta Persistence or another repository framework, use the corresponding `EntityGraph` API instead of importing Spring annotations.

## 5. Dynamic entity graphs in Java

Not every fetch plan needs a fixed name. You can construct graphs in code when the structure to load depends on the use case.

Example:

```java
import jakarta.persistence.EntityGraph;
import jakarta.persistence.Subgraph;

EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");
```

Applying it:

```java
PurchaseOrder order = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.id = :id
    """, PurchaseOrder.class)
    .setParameter("id", orderId)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getSingleResult();
```

Dynamic graphs are helpful when:

- One use case has fetch plan variants.
- Graph structure is built from controlled internal configuration.
- You want to reuse a base graph and conditionally add nodes.
- You want to avoid declaring graph annotations for every combination.

However, never build graphs directly from client-supplied field lists without whitelisting. That could let an API inadvertently load sensitive associations or massive object graphs. Fetch plans should be an application decision based on use cases and access permissions.

### 5.1. Reusing and composing subgraphs

You can take a named graph as a base and create a copy to customize:

```java
EntityGraph<?> base = em.getEntityGraph(
    "PurchaseOrder.summary"
);

EntityGraph<?> copy = em.createEntityGraph(base);
copy.addAttributeNodes("lines");
```

Graph copying capabilities and exact return types depend on the Jakarta Persistence API version. If you need complex or multi-level reusable graphs, build an internal factory to keep structures readable and avoid duplicating attribute name strings.

### 5.2. Map key subgraphs

If an entity has a `Map` attribute:

```java
@ElementCollection
@CollectionTable(name = "localized_labels")
@MapKeyColumn(name = "locale")
private Map<String, Label> labels;
```

or a map association with entity keys/values, graphs can use key subgraphs to describe which key attributes to load when applicable. Exact structure depends on mapping kind and key/value types; add key subgraphs only when the use case truly needs attributes of an entity key.

## 6. How do fetch graphs and load graphs differ?

Jakarta Persistence provides two ways to interpret an entity graph via hints:

- `jakarta.persistence.fetchgraph`
- `jakarta.persistence.loadgraph`

The key difference lies in how attributes **not declared in the graph** are treated.

| Criterion | Fetch graph | Load graph |
|---|---|---|
| Attributes in the graph | Treated as eager for this load | Treated as eager for this load |
| Attributes not in the graph | Treated as lazy per graph semantics | Keep the mapping's default fetch behavior |
| Mapping defaults to `EAGER` | Graph may treat undeclared attributes as lazy per semantics; provider may still fetch more | Undeclared attributes continue following `EAGER` mapping |
| Mapping defaults to `LAZY` | Undeclared stays treated as lazy | Undeclared remains lazy |
| Typical intent | Define a specific fetch plan for a use case | Add extra attributes onto the default fetch plan |

### 6.1. Example with default EAGER mappings

JPA defaults `@ManyToOne` and `@OneToOne` to `EAGER` if unspecified; `@OneToMany` and `@ManyToMany` collections default to `LAZY`.

Suppose:

```java
@ManyToOne
private Customer customer; // Defaults to EAGER per JPA.

@OneToMany(mappedBy = "order")
private List<OrderLine> lines; // Defaults to LAZY.
```

A fetch graph declares only `lines`. Under fetch graph semantics, attributes absent from the graph are treated as lazy for that fetch, even though the mapping default is `EAGER`. The provider is still allowed by the specification to fetch additional data outside the graph, so never treat a graph as a guarantee that "SQL will strictly retrieve nothing else".

With a load graph declaring only `lines`, unmentioned `customer` continues to follow the default mapping, which is `EAGER`.

### 6.2. Choosing the graph type by intent

Use **fetch graph** when you want to explicitly define the attribute set a use case needs, treating omitted attributes as lazy under graph semantics.

Use **load graph** when you want to keep default mapping fetch behavior and add certain associations to eager-load for that read.

In applications with many default-`EAGER` to-one associations, fetch graphs are often useful for controlling query fetch plans. Even so, confirm via SQL logs and tests that the provider executes as intended.

### 6.3. Entity graphs cannot guarantee everything else stays unloaded

Jakarta Persistence permits providers to fetch additional state outside the graph. Furthermore:

- Basic attributes may be loaded per mapping/provider.
- Other eager associations may trigger secondary queries.
- An entity already in the persistence context may already be initialized.
- Caches may supply state without issuing SQL.
- The provider may choose multiple `SELECT` statements instead of one `JOIN`.

Therefore, a graph is **a minimum fetch requirement and fetch semantics hint**, not a security filter or an absolute guarantee on SQL column counts.

## 7. Multi-level nested named entity graphs

For example, an order detail page needs:

- Customer.
- Order lines.
- Each line's product.
- Each product's category.

Multiple subgraphs can be declared:

```java
@Entity
@NamedEntityGraph(
    name = "PurchaseOrder.fullDetail",
    attributeNodes = {
        @NamedAttributeNode("customer"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "line-detail"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "line-detail",
            attributeNodes = {
                @NamedAttributeNode(
                    value = "product",
                    subgraph = "product-detail"
                )
            }
        ),
        @NamedSubgraph(
            name = "product-detail",
            attributeNodes = {
                @NamedAttributeNode("category")
            }
        )
    }
)
public class PurchaseOrder {
    // ...
}
```

Structure:

```text
PurchaseOrder
  |
  +-- customer
  |
  +-- lines
        |
        +-- product
              |
              +-- category
```

A multi-level graph can be helpful for a detail page, yet that does not mean loading every other association of `category`, `customer`, or `product`. Subgraphs expand only the specified nodes.

### 7.1. Do not turn a graph into the entire object graph

If `category` has parent/children, `product` has reviews, and `customer` has orders, adding everything into the graph can create an enormous object graph, complex joins, or many secondary queries.

Pick the exact depth the use case requires. If another screen needs a substantially different dataset, create a dedicated graph or DTO projection rather than reusing a "full" graph everywhere.

### 7.2. Watch out for entity cycles

Domains can have bidirectional relationships:

```text
PurchaseOrder -> lines -> order -> lines -> ...
```

Entity graphs do not require declaring infinite loops. Only describe the attribute paths needing to be loaded. Do not add subgraphs looping back to the root just to "ensure complete objects".

## 8. What is a fetch profile?

A **fetch profile** is a Hibernate ORM-specific mechanism for defining a group of association fetch-strategy overrides. When a profile is enabled on a Hibernate `Session`, associations declared in the profile can be fetched using the overridden mode, commonly `FetchMode.JOIN`.

Differences from entity graphs:

- Entity graph is part of Jakarta Persistence and works across JPA providers.
- Fetch profile is Hibernate-specific.
- Entity graph describes attribute nodes and subgraphs.
- Fetch profile defines specific associations whose fetch strategy should be overridden.
- Entity graph is usually applied per query/`find` call.
- Fetch profile is enabled/disabled on a `Session` and affects eligible loads within that `Session` while active.

Fetch profiles are useful when a group of associations are frequently loaded together in a Hibernate-specific workflow and the application wants to toggle that configuration at the `Session` scope.

## 9. Declaring fetch profiles with Hibernate annotations

Example of `Customer` with an `orders` collection:

```java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

import org.hibernate.annotations.FetchMode;
import org.hibernate.annotations.FetchProfile;

@Entity
@Table(name = "customers")
@FetchProfile(
    name = "customer-with-orders",
    fetchOverrides = {
        @FetchProfile.FetchOverride(
            entity = Customer.class,
            association = "orders",
            mode = FetchMode.JOIN
        )
    }
)
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public List<PurchaseOrder> getOrders() {
        return orders;
    }
}
```

Components:

- `@FetchProfile(name = ...)` defines the profile name.
- `@FetchProfile.FetchOverride` identifies the entity and association to override.
- `entity = Customer.class` indicates the mapped entity containing the association.
- `association = "orders"` is the Java association attribute name on the entity.
- `mode = FetchMode.JOIN` tells Hibernate to use the `JOIN` strategy for the association when the profile is active.

`FetchProfile` and `FetchMode` come from `org.hibernate.annotations`, not Jakarta Persistence.

### 9.1. Association name is the mapped attribute name

If an entity has:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> purchaseOrders;
```

the profile must use:

```java
association = "purchaseOrders"
```

not the table name `purchase_orders` or column name `customer_id`.

### 9.2. Fetch profiles can declare multiple overrides

One profile can bundle multiple associations:

```java
@FetchProfile(
    name = "customer-dashboard",
    fetchOverrides = {
        @FetchProfile.FetchOverride(
            entity = Customer.class,
            association = "orders",
            mode = FetchMode.JOIN
        ),
        @FetchProfile.FetchOverride(
            entity = PurchaseOrder.class,
            association = "customer",
            mode = FetchMode.JOIN
        )
    }
)
```

This example only illustrates override-grouping syntax; whether placing both paths in one profile makes sense depends on the real graph and queries. Avoid adding duplicate associations or creating join cycles unnecessarily.

## 10. Enabling and disabling fetch profiles on a Session

Because fetch profiles are Hibernate-specific, the application unwraps a `Session` from `EntityManager`:

```java
import org.hibernate.Session;

Session session = em.unwrap(Session.class);

session.enableFetchProfile("customer-with-orders");

Customer customer = session.find(Customer.class, customerId);
```

When the profile is enabled, Hibernate applies declared overrides to eligible loads in the `Session`.

You can disable the profile:

```java
session.disableFetchProfile("customer-with-orders");
```

Or check its state:

```java
boolean enabled = session.isFetchProfileEnabled(
    "customer-with-orders"
);
```

These APIs are Hibernate-native. There is no standard Jakarta Persistence equivalent for fetch profiles.

### 10.1. Session scope

A fetch profile is enabled on the active `Session`. Therefore:

- Subsequent loads in that `Session` can be affected by the profile.
- A profile is not a permanent global default for every request in the application.
- Disable the profile once the workflow no longer needs it.
- Do not share a `Session` across threads.
- Do not assume a profile changes the initialized state of associations on entities that were already loaded earlier.

In Spring applications, a Hibernate `Session` is usually bound to the transaction/request persistence context per configuration. Enable profiles inside a service/use case with clear boundaries, and avoid mutating `Session` state unpredictably across multiple layers.

### 10.2. Hibernate-specific service example

```java
import jakarta.persistence.EntityManager;
import org.hibernate.Session;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerDashboardService {

    private final EntityManager em;

    public CustomerDashboardService(EntityManager em) {
        this.em = em;
    }

    @Transactional(readOnly = true)
    public Customer loadDashboard(Long customerId) {
        Session session = em.unwrap(Session.class);

        session.enableFetchProfile("customer-with-orders");

        try {
            return session.find(Customer.class, customerId);
        } finally {
            session.disableFetchProfile("customer-with-orders");
        }
    }
}
```

This example assumes the profile is declared and recognized by Hibernate. Returning entities outside a transaction can still leave uninitialized associations lazy; in real APIs, convert to a DTO inside the transaction or explicitly define the returned data.

Disabling the profile in `finally` prevents leaving the `Session` with the profile enabled beyond the intended block. However, if the `Session` is transaction-bound and used solely for that use case, keep profile management consistent with your framework's lifecycle.

## 11. FetchMode.JOIN does not always mean one SQL statement

A fetch profile can override `FetchMode.JOIN`, yet it must not be interpreted as a guarantee that "all data is loaded in a single SQL query".

Final SQL also depends on:

- Association type (to-one vs. collection).
- Other active fetch plans.
- Specific query and participating tables.
- Database dialect.
- Whether the persistence context already holds the entity.
- Hibernate version and fetch handling.

If a profile requests joining a collection, the SQL result can produce multiple rows per root. If multiple collections must be loaded, joins can multiply row counts by the product of each collection's element count.

### 11.1. Fetch profiles change association fetch strategies

They do not change:

- `WHERE` conditions.
- Access permissions.
- Sort order.
- Page size.
- DTO serialization.
- Entity lifecycle.
- Database constraints.

A profile is solely a fetch tool; it does not replace queries or aggregate boundaries.

## 12. Comparing EntityGraph and FetchProfile

| Criterion | Entity graph | Hibernate fetch profile |
|---|---|---|
| API source | Jakarta Persistence | Hibernate ORM |
| Portability | Works with other JPA providers | Hibernate only |
| Structure | Attribute nodes, subgraphs, key subgraphs | Association fetch overrides |
| Application scope | Specific query/`find` via hint or API | Hibernate `Session` while profile is enabled |
| Declaration | Named graph annotation or dynamic graph | `@FetchProfile` |
| Activation | `fetchgraph` / `loadgraph` | `enableFetchProfile` |
| Semantics | Specifies attributes to fetch per graph semantics | Overrides association fetch strategy |
| Guarantees one SQL `JOIN`? | No | No |
| Spring Data integration | `@EntityGraph` | Usually needs Hibernate `Session`/native integration |
| When to use | Want per-use-case fetch plans and portability | Want to toggle a set of fetch overrides within a Hibernate `Session` |

### 12.1. When to choose EntityGraph?

- The application uses JPA abstractions and wants portability.
- Fetch plans attach to repository methods or specific queries.
- You need to describe nested paths such as `lines.product.category`.
- You want reusable named graph declarations.
- You want to use Spring Data JPA `@EntityGraph`.

### 12.2. When to choose FetchProfile?

- The application intentionally depends on Hibernate.
- A group of associations needs fetch-strategy overrides within a `Session` scope.
- A workflow performs multiple entity loads and wants one profile active across that scope.
- You need Hibernate-specific features and accept provider lock-in.

### 12.3. Should you use both at the same time?

Some applications may use both mechanisms, yet you should not stack multiple fetch policies arbitrarily. When entity graphs, fetch profiles, mapping `EAGER`/`LAZY`, and query fetch joins interact, check how Hibernate combines them in your specific version.

Pick one primary fetch plan per use case, add another mechanism only with clear justification, then inspect SQL and association initialization results.

## 13. How do Entity Graph, Fetch Profile, and JOIN FETCH differ?

Another way to define data to load is writing `JOIN FETCH` directly in JPQL/HQL:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.customer
    left join fetch o.lines l
    left join fetch l.product
    where o.status = :status
    """, PurchaseOrder.class)
    .setParameter("status", "SUBMITTED")
    .getResultList();
```

`JOIN FETCH` states directly inside the query which associations to load. Comparison:

| Mechanism | Where fetch is described | Strengths |
|---|---|---|
| JPQL/HQL `JOIN FETCH` | Directly inside the query | Clear SQL intent, easy to read for specific queries |
| `EntityGraph` | Graph metadata, applied via hint | Decouples fetch plan from query predicates |
| `FetchProfile` | Hibernate `Session` profile | Enables group of association overrides per `Session` scope |
| Mapping `EAGER`/`LAZY` | Annotation/XML mapping | Sets defaults for associations |

### 13.1. JOIN FETCH fits specialized queries

If only one query needs `customer` and `lines`, `JOIN FETCH` can be very readable. However, if multiple repository methods need the same graph, an entity graph helps reuse it without repeating paths in JPQL.

### 13.2. EntityGraph does not replace WHERE/JOIN logic

An entity graph does not filter only certain children by condition directly the way a query join with predicates can. If you need "orders and only undelivered lines", design an appropriate query/DTO; do not treat a graph as a collection filter.

### 13.3. FetchProfile does not replace queries

A fetch profile changes how associations load when the `Session` loads entities, yet the query still determines root rows. If you only want orders in status `SUBMITTED`, that condition must live in the query.

## 14. Fetching multiple collections and Cartesian product risk

Suppose an order has:

- 5 lines.
- 4 payments.
- 3 shipments.

If all three collections are joined simultaneously, SQL row count for a single order can grow by the product of element counts: `5 × 4 × 3 = 60` rows, even though there is only one root entity.

```text
PurchaseOrder
    |
    +-- lines (5)
    |
    +-- payments (4)
    |
    +-- shipments (3)

JOIN all three collections:
    can produce 5 × 4 × 3 = 60 row combinations
```

Consequences:

- Repeated data in root/to-one columns.
- Increased data transferred from the DB.
- Memory spent hydrating and deduplicating.
- Queries can be slow even when root counts are small.
- Hibernate may reject fetching multiple bags concurrently with `MultipleBagFetchException` depending on mapping.

Entity graphs can also trigger fetch strategies producing joins/secondary selects; using a graph does not eliminate this risk.

### 14.1. Do not fetch all collections just because it is a detail page

You can load the order and lines with products, while loading payments or shipments in separate queries if the UI renders them on separate tabs. This is usually a better trade-off than one massive graph.

### 14.2. Splitting queries by data slice

Example:

```java
PurchaseOrder order = loadOrderWithLines(orderId);
List<Payment> payments = paymentRepository.findByOrderId(orderId);
List<Shipment> shipments = shipmentRepository.findByOrderId(orderId);
```

If parts must be read consistently, execute them within an appropriate read transaction; if concurrent changes are possible, consider isolation and snapshot semantics. Splitting queries does not necessarily mean splitting transactions.

## 15. Pagination and collection fetches

A common mistake is using collection fetching in a paginated query:

```java
Page<PurchaseOrder> page = repository.findAllWithLines(
    pageable
);
```

When joining a collection, one order with multiple lines produces multiple SQL rows. The database paginates on **joined result rows**, not always by root entity as developers expect. Hibernate may be forced to paginate in memory, log a warning, or reject the query depending on configuration/version.

### 15.1. Two-step reading is usually easier to control

Common approach:

1. Paginate IDs/root entities first.
2. Load the required graph for that page's ID set.

Example:

```java
Page<UUID> ids = em.createQuery("""
    select o.id
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id
    """, UUID.class)
    .setParameter("status", "SUBMITTED")
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

Then load the needed data:

```java
List<PurchaseOrder> orders = em.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.customer
    where o.id in :ids
    """, PurchaseOrder.class)
    .setParameter("ids", ids)
    .getResultList();
```

The example above only fetches to-one `customer` in the second query; if `lines` are needed, use a subsequent query by order ID or an appropriate graph. `IN` does not preserve the ID list's order, so re-sort to match page order or specify ordering in an appropriate query.

### 15.2. Do not load huge collections via graphs

If an order has tens of thousands of lines, using an entity graph to load the entire collection can cause memory issues. Use a separate paginated query or DTO projection for the line list.

## 16. Entity graphs are not DTO projections

A common misconception: "The graph only declares `customer.name`, so Hibernate selects only `id` and `name` from `customer`?"

Not necessarily. An entity graph defines **entity attribute fetch state**, not an exact projection column list. When loading an associated entity, the provider typically loads entity state per mapping and required attributes; SQL may select more columns than the UI actually displays.

If the use case only needs a few values, a DTO projection is usually clearer and lighter.

Example:

```java
public record OrderListRow(
    UUID id,
    String status,
    String customerName
) {}
```

Query:

```java
List<OrderListRow> rows = em.createQuery("""
    select new com.example.orders.OrderListRow(
        o.id,
        o.status,
        c.name
    )
    from PurchaseOrder o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc
    """, OrderListRow.class)
    .setParameter("status", "SUBMITTED")
    .getResultList();
```

DTO projections:

- Return only the fields declared in the constructor/record.
- Do not build an entity graph for serializers to traverse.
- Avoid holding many entities in the persistence context.
- Suit read models/lists/reports.

In return, DTOs are not managed entities for dirty checking. If the use case needs to mutate an aggregate, load a managed entity and apply appropriate domain operations.

## 17. Do entity graphs and fetch profiles change default mappings?

Normally, graphs/profiles are **temporary fetch plans for a read operation**, not global rewrites of mapping annotations.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

The mapping still describes `customer` as lazy by default. A query applying a graph containing `customer` or a `Session` with an enabled profile can request loading `customer` for that corresponding load.

After the operation completes:

- Associations already initialized in the persistence context remain initialized.
- Unloaded associations can still be lazy if the context remains active and the mapping supports it.
- Graphs/profiles do not permanently turn an association into an eager mapping.
- Detached entities cannot continue lazy-querying without an appropriate context mechanism.

Do not constantly alter mapping fetch modes to serve individual screens; keep sensible mapping defaults and define fetch plans at the query/use-case level.

## 18. Fetch plans and entities already in the persistence context

`EntityManager` maintains a persistence context with an identity map: the same entity type + ID in the same context typically maps to one managed instance.

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

// Reload via a query with an entity graph.
PurchaseOrder same = em.createQuery("""
    select o from PurchaseOrder o where o.id = :id
    """, PurchaseOrder.class)
    .setParameter("id", orderId)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getSingleResult();
```

`same` is typically the existing managed instance already in the persistence context. The provider may initialize associations per the fetch plan when needed, though you should not assume the graph creates a new object or resets current state.

When testing fetch plans:

- Use a fresh `EntityManager` per scenario.
- Call `clear()` before querying if changes needing retention were flushed.
- Control second-level cache and query cache.
- Observe association initialization and SQL.
- Do not treat a Java getter returning a value as proof that SQL just ran.

### 18.1. Checking whether an association is initialized

With Hibernate:

```java
import org.hibernate.Hibernate;

boolean initialized = Hibernate.isInitialized(
    order.getLines()
);
```

`Hibernate.isInitialized` is a Hibernate-specific API for checking proxy/collection state. It is useful for debugging or writing integration tests, though it should not become domain business logic.

## 19. Combining fetch plans with transactions and DTOs

A repository method can load an entity graph inside a transaction, and then the service converts it to a DTO:

```java
@Transactional(readOnly = true)
public OrderDetailView getDetail(UUID orderId) {
    PurchaseOrder order = repository.findDetailedById(orderId)
        .orElseThrow(() -> new OrderNotFoundException(orderId));

    List<OrderLineView> lines = order.getLines().stream()
        .map(line -> new OrderLineView(
            line.getProduct().getName(),
            line.getQuantity()
        ))
        .toList();

    return new OrderDetailView(
        order.getId(),
        order.getCustomer().getName(),
        lines
    );
}
```

The DTOs/exceptions are application-defined types. With a detail graph containing `customer`, `lines`, and `product`, the service can read attributes inside the transaction and return an independent DTO.

Benefits:

- Serializers do not decide the fetch graph.
- No reliance on the `Session` staying open after the service ends.
- The API exposes only selected fields.
- Queries/fetch plans can change without altering the JSON contract.

There is no need to enable Open Session in View just so controllers can read lazy associations. Load required data and build DTOs at the service boundary.

## 20. Fetch profiles and EntityGraph in Spring Data JPA

Spring Data JPA integrates directly with entity graphs:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    @EntityGraph(
        attributePaths = {"customer", "lines.product"},
        type = EntityGraph.EntityGraphType.FETCH
    )
    Optional<PurchaseOrder> findDetailedById(UUID id);

    @EntityGraph(
        attributePaths = {"customer"},
        type = EntityGraph.EntityGraphType.FETCH
    )
    Page<PurchaseOrder> findByStatus(
        String status,
        Pageable pageable
    );
}
```

The second example only fetches to-one `customer`, so it is far less prone to pagination problems from collection joins. Even so, inspect SQL and Spring Data's count query per version/provider.

Fetch profiles have no equivalent standard Spring Data annotation. You can enable a profile in a service by unwrapping `Session`:

```java
Session session = em.unwrap(Session.class);
session.enableFetchProfile("customer-with-orders");

try {
    return session.find(Customer.class, customerId);
} finally {
    session.disableFetchProfile("customer-with-orders");
}
```

If a repository is called within the same `Session` while the profile is enabled, eligible loads can be affected. Keep profile activation scope explicit; do not enable it in one method and leave the `Session` using the profile unexpectedly in another workflow.

## 21. Limitations when using EntityGraph

### 21.1. The provider may fetch more than the graph

A graph describes attributes needing fetching, yet the provider retains the right to fetch more. Therefore, never use graphs as a data-protection mechanism or an absolute guarantee that sensitive associations will not load.

Authorization and DTOs must still control exposed data.

### 21.2. No guarantee on SQL count

A graph can be executed via joins or secondary selects. If associations involve multiple collections, the provider may choose a strategy avoiding a huge join.

Inspect actual SQL rather than judging efficiency solely from annotations.

### 21.3. Complex subgraphs make graphs hard to maintain

Multi-level graphs can grow into large, hard-to-read structures. Name them by use case such as `PurchaseOrder.summary`, `PurchaseOrder.detail` rather than generic `full`/`all`.

### 21.4. Does not replace fetch join when queries have custom logic

If you need joins to filter by association attributes, group, sort, or aggregate, the query still must express that logic. Entity graphs specify fetching; they do not replace predicates.

### 21.5. Entity graphs are not tools for selecting partial collections

If you need only certain collection elements by condition, write a dedicated query/DTO. Do not use a graph expecting Hibernate to load only children matching a predicate the graph does not describe.

## 22. Limitations when using FetchProfile

### 22.1. Hibernate dependency

Code enabling profiles uses `org.hibernate.Session` and `@org.hibernate.annotations.FetchProfile`. This introduces provider coupling; if the application needs to switch JPA providers, equivalent mechanisms must replace it.

### 22.2. Session scope

Profiles are enabled per `Session` and can affect multiple loads. If a `Session` spans multiple operations, forgetting to disable a profile can cause subsequent queries to load unexpected data.

### 22.3. Profiles describe association overrides, not projections

Profiles do not restrict scalar columns like a DTO. They override the fetch strategy of mapped associations; they are not a mechanism for picking a few attributes.

### 22.4. JOINing collections can still bloat data

Using `FetchMode.JOIN` for multiple collections can still cause Cartesian products or multiple-bag issues. Profiles do not remove SQL database limits.

### 22.5. Profiles do not "unload" already-initialized associations

If an association is already initialized in the persistence context, enabling a profile afterwards does not make it lazy again. To observe profile behavior, account for entity state and when activation occurs.

## 23. Avoiding over-fetching: signs and adjustments

An overly broad fetch plan can show up as:

- SQL having more `JOIN`s than necessary.
- One root repeating dozens/hundreds of times in the result set.
- Entity counts in the persistence context climbing rapidly.
- Slow responses even when displaying only a few fields.
- Many collections initialized that the use case never reads.
- In-memory pagination or pagination warnings.
- Rising memory usage on detail screens.

An overly narrow fetch plan can show up as:

- N+1 queries when traversing associations.
- `LazyInitializationException` when code reads outside a transaction.
- Many small queries for a single screen.
- Serializers triggering lazy loading.

How to adjust:

1. Explicitly document what data the use case needs.
2. Use entity graphs / fetch profiles for genuinely needed entity associations.
3. Use DTO projections if only scalar fields are needed.
4. Load large collections via separate paginated queries.
5. Avoid fetching multiple bags/collections simultaneously.
6. Measure SQL, statement counts, and returned data volume.
7. Test in a fresh persistence context so caches do not skew conclusions.

## 24. Choosing a strategy by use case

| Use case | Typically suitable mechanism | Reason |
|---|---|---|
| Order list page needing customer name | DTO projection or to-one `EntityGraph` for `customer` | Avoids loading lines/products when unneeded |
| Order detail page needing customer, lines, product | Named/dynamic `EntityGraph` or JPQL fetch join | Clearly describes multi-level graph |
| Hibernate-specific workflow needing orders with customers across a `Session` | `FetchProfile` | Enables association override group per scope |
| Query needing to filter/sort by association | JPQL/HQL join + appropriate fetch strategy | Fetch plan does not replace predicates |
| Report needing a few columns across multiple tables | DTO projection / native SQL | No managed object graph needed |
| Collection with thousands of elements | Separate paginated collection query | Avoids loading entire collection into memory |
| API returning JSON | DTO built inside transaction | Prevents serializers from traversing lazy graphs |
| Application needing portability across JPA providers | `EntityGraph` | Jakarta Persistence standard |
| Application tied to Hibernate wanting Session-scoped fetch-mode overrides | `FetchProfile` | Hibernate-specific |

There is no single annotation optimal for every query. Start with what data the use case needs and pick the mechanism that expresses it cleanly.

## 25. How to observe SQL and fetch state

To confirm a graph/profile behaves as expected, run checks in dev/test environments.

### 25.1. Enable SQL logging

In Hibernate configuration, enable SQL and bind parameter logging matching your version/framework. Configuration syntax can vary across Spring Boot/Hibernate versions.

Observe:

- How many `SELECT`s run?
- Does the query `JOIN` `customer`/`lines`/`product`?
- Are there secondary selects after the root query?
- Do any queries trigger only when calling getters?
- Do SQL row counts jump sharply due to collection joins?

Do not enable bind parameter logging containing sensitive data in production without log protection policies.

### 25.2. Inspect initialized state

```java
PurchaseOrder order = repository.findDetailedById(orderId)
    .orElseThrow();

boolean customerLoaded =
    Hibernate.isInitialized(order.getCustomer());

boolean linesLoaded =
    Hibernate.isInitialized(order.getLines());
```

If the graph has a `product` subgraph, you can check each line:

```java
for (OrderLine line : order.getLines()) {
    boolean productLoaded =
        Hibernate.isInitialized(line.getProduct());
}
```

These checks are meaningful only within the appropriate context/provider. Do not use them as substitutes for API contracts or authorization.

### 25.3. Compare in a fresh EntityManager

If the order was previously loaded and associations initialized, a subsequent graph query may not reveal differences properly. Each scenario should use a fresh persistence context and controlled cache state.

### 25.4. Measure statement counts

Hibernate can provide statistics if appropriate statistics settings are enabled. Prepared statement / entity fetch / collection fetch counts help compare fetch plans.

Measure at realistic use-case scale, including varied orders, line counts, distinct customers, and data sizes; a test with a single order typically hides N+1.

## 26. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a graph yet expecting strictly one SQL `JOIN` | May actually issue secondary `SELECT`s | Inspect SQL and treat graph as a fetch requirement |
| Confusing column names with attribute node names | Graph cannot find mapped attribute | Use Java field/property names |
| Forgetting subgraph for nested paths | Target entity loads yet deeper associations stay lazy | Declare subgraphs for needed paths |
| Using `loadgraph` when wanting to skip undeclared `EAGER` mappings | Default `EAGER` associations may still fetch | Consider `fetchgraph` and verify |
| Fetching multiple collections at once | Cartesian product, duplicate roots, multiple bags | Split queries or use DTOs |
| Paginating with collection fetch joins | Broken/hard-to-tune pagination or in-memory processing | Paginate root IDs then load needed associations |
| Treating `EntityGraph` like a DTO | Loads more columns/entities than needed | Use projections |
| Enabling fetch profile and forgetting to disable | Later queries may load extra associations | Limit scope and disable in `finally` |
| Enabling profile after entity is already loaded | Previously initialized associations are not "unloaded" | Enable before loading; use fresh context in tests |
| Using fetch profiles in portable JPA code | Coupled to Hibernate `Session` | Use `EntityGraph` when provider portability matters |
| Using graphs as authorization | Extra data can still be fetched and unprotected | Check permissions and map DTOs explicitly |
| Passing entities directly to serializers | Lazy loads / N+1 / closed-context errors | Convert to DTOs inside transaction |
| One oversized graph used for every endpoint | Over-fetching, complex queries, rising memory | Separate graphs per use case |
| Using fetch plans to filter collections | Graphs do not express arbitrary collection predicates | Write dedicated queries/DTOs |

## 27. Comprehensive example: two fetch plans for the same entity

Suppose `PurchaseOrder` has `customer` and `lines`; `OrderLine` has `product`.

### List page

Only needs order ID, status, and customer name:

```java
public record OrderSummary(
    UUID id,
    String status,
    String customerName
) {}
```

```java
List<OrderSummary> summaries = em.createQuery("""
    select new com.example.orders.OrderSummary(
        o.id,
        o.status,
        c.name
    )
    from PurchaseOrder o
    join o.customer c
    where o.status = :status
    order by o.createdAt desc
    """, OrderSummary.class)
    .setParameter("status", "SUBMITTED")
    .getResultList();
```

No need to load the full entity graph since the screen only needs scalar fields.

### Detail page

Needs customer, lines, and products:

```java
EntityGraph<?> graph = em.getEntityGraph(
    "PurchaseOrder.detail"
);

PurchaseOrder order = em.createQuery("""
    select o
    from PurchaseOrder o
    where o.id = :id
    """, PurchaseOrder.class)
    .setParameter("id", orderId)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getSingleResult();
```

Within the same transaction, the service converts to a DTO:

```java
List<OrderLineView> lineViews = order.getLines().stream()
    .map(line -> new OrderLineView(
        line.getProduct().getName(),
        line.getQuantity()
    ))
    .toList();

OrderDetailView detail = new OrderDetailView(
    order.getId(),
    order.getCustomer().getName(),
    lineViews
);
```

Two use cases read the same aggregate with different data requirements. **There is no need for a single `EAGER` mapping to serve both.**

## 28. Fetch plan design workflow

When creating a new query/use case, follow this sequence:

1. **Define output data.** Which root, associations, and how many levels deep does the screen/API need?
2. **Distinguish entities from DTOs.** If only a few scalars are needed, choose a projection before building an object graph.
3. **Keep sensible mapping defaults.** Avoid global eagerness just to satisfy one endpoint.
4. **Pick the fetch mechanism.** `EntityGraph` for JPA fetch plans; `FetchProfile` when Hibernate-specific `Session` overrides are needed; `JOIN FETCH` for specialized queries.
5. **Declare nested paths intentionally.** Add subgraphs only for associations that must be read.
6. **Check cardinality.** To-one rarely multiplies rows; multiple collections can create Cartesian products.
7. **Check pagination.** Avoid collection fetch joins directly on root pages unless consequences are understood.
8. **Maintain appropriate transaction scopes.** Read lazy associations and map DTOs inside the right persistence context.
9. **Inspect SQL in a fresh context.** Measure statement counts, rows, and timings.
10. **Verify authorization separately.** A fetch plan is not a security policy.
11. **Name graphs/profiles by use case.** E.g., `summary`, `detail`, `dashboard` instead of one all-purpose graph.
12. **Review as the domain evolves.** Adding a new association does not mean every graph needs that node.

## 29. Key takeaways

- **`EntityGraph`** is a Jakarta Persistence mechanism describing attribute nodes and subgraphs to fetch for an entity load.
- Entity graphs can be declared with `@NamedEntityGraph` or built dynamically via `EntityManager.createEntityGraph`.
- Use `jakarta.persistence.fetchgraph` when attributes in the graph should be treated as eager and omitted attributes as lazy per graph semantics.
- Use `jakarta.persistence.loadgraph` when fetching attributes in the graph while retaining default mapping fetch settings for omitted attributes.
- Providers may still fetch more; entity graphs do not guarantee SQL contains only listed columns/associations or only one `JOIN`.
- **Subgraphs** describe deeper association paths such as `lines.product.category`.
- Spring Data JPA provides `@EntityGraph` to apply named graphs or `attributePaths` to repository methods.
- **`FetchProfile`** is a Hibernate-specific mechanism defining association fetch overrides, activated with `Session.enableFetchProfile`.
- Fetch profiles are `Session`-scoped and commonly use `FetchMode.JOIN` to override association fetching; they are not portable JPA APIs.
- Both entity graphs and fetch profiles define fetch plans; they do not replace query predicates, authorization, or DTO projections.
- Fetching multiple collections simultaneously can cause Cartesian products, duplicate roots, or `MultipleBagFetchException`.
- Paginating roots with collection fetches needs careful design; you can paginate IDs first and load associations in batches.
- DTO projections fit when only certain fields are needed; entity graphs fit when use cases need managed entities and associations.
- Inspect SQL, initialized states, and statement counts in a fresh persistence context; caches and already-managed entities can mask fetch behavior.
- Choose graphs/profiles per use case to avoid both N+1 and over-fetching.

**Conclusion:** Entity graphs and fetch profiles let an application specify **what data to load at read time** without making every association eager in mappings. `EntityGraph` fits when you want standard JPA fetch plans attached to queries; `FetchProfile` fits when deliberately using Hibernate and toggling override groups per `Session`. Choosing the right graph per use case, combining DTO projections when only scalar fields are needed, and checking actual SQL keeps N+1, payload size, and persistence context footprint under control.
