# Distinguishing Fetch Graph and Load Graph

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Group:** Fetch Plans

One of the hardest questions when optimizing JPA queries is: **When loading an entity, which relationships should be loaded immediately, and which should only be loaded when actually needed?** Choosing poorly can generate hundreds of SELECT statements (N+1), produce redundant data via JOINs, consume excessive memory, or cause errors when accessing lazy associations outside the persistence context.

**Entity graphs** allow describing a **fetch plan** per use case. In JPA, the exact same entity graph can be used with two different semantics:

- **Fetch graph** — uses the **jakarta.persistence.fetchgraph** hint: attributes included in the graph are treated as eager fetch requests; attributes not in the graph are **treated as LAZY** under graph semantics.
- **Load graph** — uses the **jakarta.persistence.loadgraph** hint: attributes included in the graph are treated as eager fetch requests; attributes not in the graph keep the **fetch type declared in the mapping**, such as EAGER or LAZY.

The distinction does not lie in the shape of the graph's Java object, but in the **rule applied to unlisted attributes**. Also remember: JPA allows providers to load **more state** than the graph requests. Therefore, a fetch graph **does not guarantee** that every undeclared attribute is definitely unloaded, and an entity graph **does not force** the provider to use a single SQL JOIN.

Example:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);
graph.addAttributeNodes("lines");

// Same graph, but different treatment of unlisted attributes.
TypedQuery<PurchaseOrder> query = em.createQuery(
    "select o from PurchaseOrder o where o.id = :id",
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setHint("jakarta.persistence.fetchgraph", graph);
PurchaseOrder order = query.getSingleResult();
~~~

If the hint is replaced with **jakarta.persistence.loadgraph**, existing EAGER associations in the mapping continue to be requested eagerly, even when they are not in the graph.

This lesson explains the exact definitions, how to declare and apply graphs via annotations or Java APIs, differences from JPQL JOIN FETCH, Spring Data JPA scenarios, testing, and query optimization practices.

## 1. Why is a fetch plan needed?

An entity often links to many objects:

~~~text
PurchaseOrder
    |
    +-- customer (ManyToOne)
    |       |
    |       +-- preferredAddress (ManyToOne)
    |
    +-- invoice (OneToOne)
    |
    +-- lines (OneToMany)
    |       |
    |       +-- product (ManyToOne)
    |
    +-- attachments (OneToMany)
~~~

An order management screen may need:
- **List**: order number, status, customer name;
- **Detail**: customer info, order lines, product names, invoice;
- **Export**: order lines and some summary statistics;
- **Status update**: only the order itself, without all relationships.

If every relationship is declared EAGER, merely opening a list of 100 orders can pull a huge amount of data. If all relationships are LAZY and the service loops over each order to read customer/lines, N+1 SELECTs can happen.

### 1.1. What is N+1?

Suppose the first statement loads 50 PurchaseOrders:

~~~sql
SELECT ...
FROM purchase_orders
WHERE status = 'CREATED';
~~~

Then in Java:

~~~java
for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

If `customer` has not been loaded and the provider has to query each order separately, the application may issue one SELECT for orders plus many SELECTs for customers. **N+1** is the name for this pattern of query generation proportional to element count, not necessarily literally 51 queries in every environment (because first-level cache, second-level cache, batch fetching, or multiple orders sharing a customer can reduce the statement count).

### 1.2. EAGER does not mean JOIN FETCH

The mapping:

~~~java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
~~~

states that the association must be ready per eager fetching requirements. It **does not promise** every PurchaseOrder query will become a single SQL SELECT with a LEFT JOIN on customer. The provider may issue secondary queries to satisfy eager state depending on query type, caches, mappings, and configuration.

Therefore:
- Multiple SELECT statements can still occur with EAGER associations;
- Blindly switching every association to EAGER is not an optimal solution;
- Fetch plans must be decided per use case.

### 1.3. What does an entity graph provide?

An entity graph describes the **attribute nodes** to load, optionally adding **subgraphs** for attributes of linked entities.

Example plan for a detail screen:

~~~text
PurchaseOrder graph
    +-- customer
    +-- invoice
    +-- lines
           +-- product
~~~

This graph answers the question: *Which parts of the entity graph need to be requested eagerly?*

It does **not** by itself answer:
- How many rows are in the result?
- Which orders does WHERE filter?
- How many SQL statements run?
- Is a relationship JOINed or loaded by secondary SELECTs?
- Which DTO should the API return?
- Is the user authorized to view the order?

Those questions are decided by the query, transaction, provider, and application design.

## 2. Consistent example model

The code snippets use Jakarta Persistence (the **jakarta.persistence** namespace) with an order system. Examples assume running inside a project configured with a JPA provider (such as Hibernate) and an appropriate database.

### 2.1. Customer

~~~java
package com.example.orders;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, unique = true)
    private String email;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "preferred_address_id")
    private Address preferredAddress;

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getEmail() { return email; }
    public Address getPreferredAddress() {
        return preferredAddress;
    }
}
~~~

### 2.2. Address and Product

~~~java
@Entity
@Table(name = "addresses")
public class Address {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String city;
    private String street;

    protected Address() {}

    public Long getId() { return id; }
    public String getCity() { return city; }
    public String getStreet() { return street; }
}
~~~

~~~java
@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(nullable = false)
    private String name;

    protected Product() {}

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
}
~~~

The entities are shown as standalone code blocks; when implementing in Java, each public class must reside in its own file according to language rules.

### 2.3. Invoice

~~~java
@Entity
@Table(name = "invoices")
public class Invoice {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String invoiceNumber;

    protected Invoice() {}

    public Long getId() { return id; }
    public String getInvoiceNumber() {
        return invoiceNumber;
    }
}
~~~

### 2.4. PurchaseOrder and OrderLine

~~~java
package com.example.orders;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String orderNumber;

    @Column(nullable = false)
    private String status;

    @Column(nullable = false)
    private Instant createdAt;

    // ManyToOne defaults to EAGER; declared explicitly for emphasis.
    @ManyToOne(fetch = FetchType.EAGER, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    // OneToOne defaults to EAGER; association may be nullable.
    @OneToOne(fetch = FetchType.EAGER)
    @JoinColumn(name = "invoice_id")
    private Invoice invoice;

    // OneToMany defaults to LAZY; declared explicitly for clarity.
    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderAttachment> attachments = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public String getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Customer getCustomer() { return customer; }
    public Invoice getInvoice() { return invoice; }
    public List<OrderLine> getLines() { return lines; }
    public List<OrderAttachment> getAttachments() {
        return attachments;
    }
}
~~~

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}
~~~

~~~java
@Entity
@Table(name = "order_attachments")
public class OrderAttachment {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    private String filename;

    protected OrderAttachment() {}

    public Long getId() { return id; }
    public String getFilename() { return filename; }
}
~~~

These declarations show minimal examples. In a real application, you must add constructors/domain methods, data constraints, and manage both sides of bidirectional relationships. For this lesson on fetch plans, the key point is that **customer/invoice are EAGER**, while **lines/attachments are LAZY**.

### 2.5. Sample data

Suppose there are 3 orders:

| Order | Customer | Invoice | Order lines | Attachments |
|---|---|---|---:|---:|
| PO-001 | An | INV-001 | 2 | 1 |
| PO-002 | Binh | None yet | 3 | 0 |
| PO-003 | An | INV-003 | 1 | 2 |

Query:

~~~java
select o from PurchaseOrder o
~~~

returns **3 PurchaseOrders**, while how the related relationships get loaded depends on mappings, fetch plans, provider, persistence context/caches, and execution path.

## 3. JPA Defaults: FetchType.EAGER and FetchType.LAZY

Before distinguishing the two graph types, you must understand the **static fetch plan** defined at the mapping level.

| Mapping | JPA Default | Meaning |
|---|---|---|
| @Basic | EAGER | Basic attribute is requested eager |
| @ManyToOne | EAGER | Many-to-one relationship is requested eager |
| @OneToOne | EAGER | One-to-one relationship is requested eager |
| @OneToMany | LAZY | Collection is requested lazy |
| @ManyToMany | LAZY | Collection is requested lazy |
| @ElementCollection | LAZY | Value collection is requested lazy |

**EAGER** is treated as a requirement that the provider must have the state loaded per semantics; **LAZY** is a hint to the provider that loading can be deferred until access. Providers are allowed to load eagerly to satisfy mapping constraints or optimizations.

### 3.1. State example according to mapping

In PurchaseOrder:

~~~java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;

@OneToOne(fetch = FetchType.EAGER)
private Invoice invoice;

@OneToMany(fetch = FetchType.LAZY, mappedBy = "order")
private List<OrderLine> lines;
~~~

According to the static plan:
- Customer EAGER;
- Invoice EAGER;
- Lines LAZY.

Without any entity graph, the provider executes the fetch strategy per the mapping requirements and other applicable mechanisms.

### 3.2. EAGER does not mean all deep links are loaded

Even when `PurchaseOrder.customer` is EAGER, `Customer.preferredAddress` is mapped as LAZY. You cannot deduce that the preferred address is loaded merely because `customer` was loaded.

~~~text
PurchaseOrder.customer             EAGER
Customer.preferredAddress          LAZY
PurchaseOrder.lines                LAZY
OrderLine.product                  LAZY
~~~

Fetch plans should be described at **each relationship level** rather than saying "Order is EAGER so the entire graph is available".

### 3.3. Execution limitations of LAZY

In certain providers/configurations:
- To-one LAZY relationships may use proxies or bytecode enhancement;
- Inverse `@OneToOne` relationships can be harder to defer;
- `@Basic(fetch=LAZY)` may require bytecode enhancement;
- The provider has the right to load additional state.

Therefore, **FetchType.LAZY is expected fetch behavior**, not a SQL guarantee that it definitely won't load. An application should not rely on unloaded attributes for security; all secrets must be protected through authorization/DTOs/API contracts.

## 4. What is an entity graph?

**EntityGraph<T>** represents a set of attribute nodes on entity type T that the application wants to load according to a plan.

~~~text
EntityGraph<PurchaseOrder>
    |
    +-- attributeNode("customer")
    +-- attributeNode("lines")
             |
             +-- subgraph("product")
~~~

Entity graphs have two primary sources:

1. **Named entity graph**: declared via annotations, retrieved by logical name.
2. **Dynamic entity graph**: built at runtime via `EntityManager.createEntityGraph` and adding attribute nodes/subgraphs.

Entity graphs can also contain **subgraphs** for nested associations, not limited to one relationship level.

### 4.1. Graphs only list fetch requirements

A graph does not contain WHERE. For example:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("lines");
~~~

defines what to load for selected PurchaseOrders, but **does not mean only Orders with Lines are selected**. To filter orders by status, you must use JPQL/Criteria predicates:

~~~java
select o
from PurchaseOrder o
where o.status = :status
~~~

Graphs and WHERE solve two different problems.

### 4.2. Graphs do not alter entity mappings

Calling:

~~~java
graph.addAttributeNodes("lines");
~~~

does not permanently change `@OneToMany(fetch=LAZY)` into EAGER. It only describes the fetch plan for the read operation using the graph.

As a result, the same PurchaseOrder can have:
- A graph for the list page;
- A graph for the detail page;
- A graph for exports;
- A graph for audit jobs.

Without modifying the whole mapping for one special endpoint.

### 4.3. A graph is not a DTO projection

A graph returns entities and relationships loaded according to graph semantics. If an endpoint only needs `orderNumber` and `customerName`, using a DTO projection is sometimes better because graphs remain entity-oriented fetching.

Example:

~~~java
select new com.example.orders.dto.OrderSummary(
    o.id, o.orderNumber, c.name
)
from PurchaseOrder o
join o.customer c
where o.status = :status
~~~

DTO projections address the **output data shape**; EntityGraph addresses the **entity loading plan**. Both mechanisms can coexist in one system, but should not be considered equivalent.

## 5. Fetch graph: undeclared attributes are treated as LAZY

A **fetch graph** is applied via the hint:

~~~java
"jakarta.persistence.fetchgraph"
~~~

JPA rule: attributes specified by the graph as needing to be fetched are requested **EAGER**; attributes not in the graph are **treated as LAZY** under fetch graph semantics.

### 5.1. Fetch graph example with only lines

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("lines");

TypedQuery<PurchaseOrder> query = em.createQuery(
    """
    select o
    from PurchaseOrder o
    where o.id = :id
    """,
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setHint("jakarta.persistence.fetchgraph", graph);

PurchaseOrder order = query.getSingleResult();
~~~

Per the mapping in section 2:

| Attribute | Static fetch type | In fetch graph? | Fetch graph semantics |
|---|---|---|---|
| PurchaseOrder.lines | LAZY | Yes | Requested eager |
| PurchaseOrder.customer | EAGER | No | Treated as LAZY |
| PurchaseOrder.invoice | EAGER | No | Treated as LAZY |
| PurchaseOrder.attachments | LAZY | No | Treated as LAZY |

Key takeaway: **customer and invoice are EAGER in the mapping but absent from the fetch graph**, so for this request they are **treated as LAZY** under fetch graph semantics.

However, from that rule you **must not conclude** the provider is forced to keep customer/invoice uninitialized. The specification permits providers to load extra state not requested by the graph. Some providers also have limitations deferring certain EAGER associations.

### 5.2. Why is fetch graph useful?

Fetch graphs let a screen deal with **an explicitly listed set of relationships** without inheriting every EAGER association declared in the model.

Examples:
- A line-item export page only needs Order with Lines;
- A data audit page wants customer loaded without needing invoice;
- An internal endpoint with overly broad EAGER defaults wants to narrow the fetch plan.

That is the benefit for **loading intent**, though actual results must be verified on the specific provider and mapping.

### 5.3. Fetch graph does not delete or NULL associations

If `customer` is absent from the graph:

~~~java
PurchaseOrder order = ...;
Customer customer = order.getCustomer();
~~~

the association **still exists according to database data**. It is not set to null and the link is not deleted. If unloaded, accessing it can trigger lazy loading while the persistence context remains active.

If the session/context is closed, accessing an unloaded relationship depends on the provider and may trigger lazy initialization errors. Do not use fetch graphs as a way to intentionally strip sensitive data from entity objects when users could traverse the association.

### 5.4. Basic attributes are not necessarily excluded SQL columns

Fetch graphs control fetch semantics; they are **not SELECT-list projections**. Even when listing only `lines`, the provider can still select PurchaseOrder's basic columns to instantiate valid entities.

Do not read the name "fetchgraph" and assume SQL contains only columns listed in the graph. If you need to select exact 3 fields to return from an API, use DTO/scalar projections.

### 5.5. Primary keys and entity identity

An entity managed by JPA still requires proper identity. Graphs are not a mechanism to produce "ID-less" entities. Even if a graph specifies only one relationship, the provider must have enough information to identify/map the entity per contract.

Omitting `id` from a graph **does not mean the ID is unreadable** or removed from the managed entity.

### 5.6. Fetch graph is not always an "absolute EAGER override"

An inaccurate phrasing is:

> Using fetchgraph guarantees skipping loading all EAGER associations not written in the graph.

A more accurate phrasing is:

> Unlisted attributes are **treated as LAZY under graph semantics**, but the provider is **allowed** to load additional state, and specific mappings may restrict deferral capabilities.

Thus, a fetch graph is a tool to **state the minimal load plan**, not a promise to "only load these exact fields".

## 6. Load graph: undeclared attributes follow static mapping

A **load graph** is applied via the hint:

~~~java
"jakarta.persistence.loadgraph"
~~~

Rule:
- Attributes **present in the graph** are requested eagerly.
- Attributes **absent from the graph** keep the fetch type configured in the mapping.

### 6.1. Same graph with only lines, switched to loadgraph

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("lines");

TypedQuery<PurchaseOrder> query = em.createQuery(
    "select o from PurchaseOrder o where o.id = :id",
    PurchaseOrder.class
);

query.setParameter("id", orderId);
query.setHint("jakarta.persistence.loadgraph", graph);

PurchaseOrder order = query.getSingleResult();
~~~

Per mapping:

| Attribute | Static fetch type | In load graph? | Load graph semantics |
|---|---|---|---|
| PurchaseOrder.lines | LAZY | Yes | Requested eager |
| PurchaseOrder.customer | EAGER | No | Remains EAGER |
| PurchaseOrder.invoice | EAGER | No | Remains EAGER |
| PurchaseOrder.attachments | LAZY | No | Remains LAZY |

**Key difference from section 5:** customer and invoice are not in the graph yet are still requested eagerly due to the initial mapping.

### 6.2. Load graph is an extension of the default load plan

If the entity currently has:
- customer EAGER;
- invoice EAGER;
- lines LAZY;
- attachments LAZY;

and the detail screen wants to add `lines`, a **load graph** is suitable when you still want to preserve the default EAGER requirements.

~~~text
Static plan:
    customer EAGER
    invoice  EAGER
    lines    LAZY
    attachments LAZY

Load graph { lines }:
    customer EAGER (kept from mapping)
    invoice  EAGER (kept from mapping)
    lines    EAGER (due to graph)
    attachments LAZY
~~~

### 6.3. Do not treat loadgraph as loading the entire graph

A load graph can add just one new association. Unspecified LAZY relationships continue to follow their LAZY mapping.

For example, **attachments** is not in the graph and is already LAZY, so there is no new eager requirement for attachments. The provider can still load additional state if deemed necessary, though the application should not rely on it.

### 6.4. Differences in model maintenance

Suppose a developer later changes:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

With a graph containing only `lines`:
- **Fetch graph**: customer was already treated as LAZY because it wasn't in the graph — the graph's intent is unchanged.
- **Load graph**: customer changes from EAGER to LAZY following the new mapping — the effective fetch requirements of the graph change as well.

This helps weigh the choice:
- Fetch graphs can express clearer fetch boundaries per use case;
- Load graphs are convenient when you want to **add onto** the static plan and accept changes alongside mapping updates.

Both remain subject to the JPA provider's conditions and optimization rules.

### 6.5. Load graph does not fix existing excessive EAGER issues

If many to-one associations are mapped EAGER and a screen only needs `lines`, using **loadgraph {lines}** still retains those eager requirements. It is not a tool to shrink overly wide EAGER mappings.

For new models, consider whether placing EAGER in static mappings lacks flexibility; many projects intentionally map to-one associations as LAZY and choose graphs per screen. However, evaluate the provider's lazy to-one support and trade-offs before switching mappings.

## 7. Direct comparison: fetch graph and load graph

Both hints take the **exact same EntityGraph object**, but differ in their effect on attributes outside the graph.

### 7.1. Core rules table

| Static mapping | In graph? | Fetch graph | Load graph |
|---|---|---|---|
| EAGER | Yes | EAGER | EAGER |
| LAZY | Yes | EAGER | EAGER |
| EAGER | No | Treated as LAZY | EAGER |
| LAZY | No | Treated as LAZY | LAZY |

From this table:

- Both graph modes are **identical for listed attributes**: both request eager.
- The two modes **differ for unlisted EAGER attributes**.
- For unlisted LAZY attributes, neither adds a new eager requirement.
- Neither graph mode guarantees "never loaded", because providers may fetch additional state.

### 7.2. Illustrative example using the same graph

~~~java
EntityGraph<PurchaseOrder> linesOnly =
    em.createEntityGraph(PurchaseOrder.class);
linesOnly.addAttributeNodes("lines");
~~~

Run two separate queries:

~~~java
TypedQuery<PurchaseOrder> fetchQuery = em.createQuery(
    "select o from PurchaseOrder o where o.id = :id",
    PurchaseOrder.class
);
fetchQuery.setParameter("id", orderId);
fetchQuery.setHint(
    "jakarta.persistence.fetchgraph", linesOnly);
PurchaseOrder byFetchGraph = fetchQuery.getSingleResult();
~~~

~~~java
TypedQuery<PurchaseOrder> loadQuery = em.createQuery(
    "select o from PurchaseOrder o where o.id = :id",
    PurchaseOrder.class
);
loadQuery.setParameter("id", orderId);
loadQuery.setHint(
    "jakarta.persistence.loadgraph", linesOnly);
PurchaseOrder byLoadGraph = loadQuery.getSingleResult();
~~~

**Both Java results are PurchaseOrder**. The difference lies in fetch requirements, not the result class.

Important: if you run both queries in the **same EntityManager** and the first row is already loaded, the identity map can cause the second query to reuse the same managed instance. Therefore, **do not use the snippet above verbatim as a fair benchmark** between the two graphs. When testing performance, clear the persistence context or use separate EntityManagers, and control caches.

### 7.3. Scenario table

| Goal | Graph typically worth considering | Reason |
|---|---|---|
| Only request adding lines while keeping default EAGERs | Load graph | Preserves static EAGER requirements outside graph |
| Explicitly request essential associations for an endpoint | Fetch graph | Unspecified attributes are treated as LAZY |
| Treat undeclared EAGER associations as LAZY | Fetch graph | This is the core difference |
| Avoid N+1 when reading lines | Both | Both request `lines` to be fetched |
| Need only a few scalars, no entities | DTO projection | Graphs do not replace SELECT projections |
| Need strictly a single SQL JOIN | Neither graph guarantees it | Provider decides SQL shape |
| Need to paginate a to-many list | Usually two-step query/DTO | Collection graphs can multiply rows |
| Avoid changing static entity annotations | Both | Per-query fetch hints |

### 7.4. Do not call loadgraph "eager everything"

The phrase "load graph preserves mapping" does **not** mean loading every association across the whole graph. It simply preserves the **inherent fetch type** of each unlisted attribute.

### 7.5. Do not call fetchgraph "lazy everything else" in absolute terms

At the fetch graph semantics level, saying "outside the graph is treated as LAZY" is accurate. When speaking about **actual SQL execution**, however, add the caveat: the provider may still eagerly fetch unlisted state.

### 7.6. Neither writes data to the database

Choosing loadgraph or fetchgraph performs no UPDATE/DELETE/INSERT on tables. Their purpose is defining a fetch plan for read operations; they do not modify entity relationships or fetch annotations.

## 8. Declaring named entity graphs with annotations

When a fetch plan is shared by multiple repositories/services, declaring **@NamedEntityGraph** on the entity gives it a stable logical name.

### 8.1. Graph fetching only customer

In the PurchaseOrder declaration, you can add:

~~~java
@NamedEntityGraph(
    name = "PurchaseOrder.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
~~~

The annotation **@NamedAttributeNode("customer")** specifies one association to fetch. The annotation goes on the entity class, not on a repository method as a runtime operation.

### 8.2. Multiple named graphs on the same entity

~~~java
@NamedEntityGraphs({
    @NamedEntityGraph(
        name = "PurchaseOrder.withCustomer",
        attributeNodes = {
            @NamedAttributeNode("customer")
        }
    ),
    @NamedEntityGraph(
        name = "PurchaseOrder.withLines",
        attributeNodes = {
            @NamedAttributeNode("lines")
        }
    )
})
@Entity
public class PurchaseOrder {
    // Attribute mappings as described in section 2.
}
~~~

This illustrates the annotation placement; when integrating into a project, merge into the existing PurchaseOrder class rather than creating a duplicate entity class.

### 8.3. Detail graph with nested subgraphs

A detail screen needs:
- Customer and `preferredAddress`;
- Invoice;
- Lines and Product for each line.

~~~java
@NamedEntityGraph(
    name = "PurchaseOrder.detail",
    attributeNodes = {
        @NamedAttributeNode(
            value = "customer",
            subgraph = "customerWithAddress"
        ),
        @NamedAttributeNode("invoice"),
        @NamedAttributeNode(
            value = "lines",
            subgraph = "lineWithProduct"
        )
    },
    subgraphs = {
        @NamedSubgraph(
            name = "customerWithAddress",
            attributeNodes = {
                @NamedAttributeNode("preferredAddress")
            }
        ),
        @NamedSubgraph(
            name = "lineWithProduct",
            attributeNodes = {
                @NamedAttributeNode("product")
            }
        )
    }
)
~~~

Tree view:

~~~text
PurchaseOrder.detail
    |
    +-- customer
    |       +-- preferredAddress
    |
    +-- invoice
    |
    +-- lines
            +-- product
~~~

The detail graph excludes `attachments`. Under **fetchgraph**, attachments are treated as LAZY; under **loadgraph**, attachments remain LAZY per mapping. For `Customer.preferredAddress`, which is mapped LAZY, the subgraph requests it eagerly.

### 8.4. Subgraph names are reference names within the annotation

In:

~~~java
@NamedAttributeNode(
    value = "lines",
    subgraph = "lineWithProduct"
)
~~~

**lineWithProduct** is the name of the `@NamedSubgraph` declared inside the graph, not a table name or JPQL alias. The attribute node **lines** must actually be a persistent attribute on PurchaseOrder.

### 8.5. Retrieving a graph by name

~~~java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.detail");
~~~

If the name does not exist in the persistence unit, the provider may throw an exception. Graph names are scoped across the persistence unit; prefix names with entity/use case to avoid collisions.

### 8.6. includeAllAttributes

`@NamedEntityGraph` has an **includeAllAttributes** property:

~~~java
@NamedEntityGraph(
    name = "PurchaseOrder.allDirectAttributes",
    includeAllAttributes = true
)
~~~

This means including all direct persistent attributes of the entity in the graph. For entities with many LAZY collections, this can create very broad fetch requirements.

**`includeAllAttributes=true` does not mean infinitely loading all deeply nested associations.** For nested relationships, subgraphs and target default fetch graphs still apply. It is usually better to list attribute nodes intentionally than to use `includeAllAttributes` indiscriminately.

## 9. Creating dynamic entity graphs via Java API

Not every fetch plan needs an annotation. EntityManager can build a **dynamic EntityGraph** tailored to each screen.

### 9.1. Adding attribute nodes

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes(
    "customer",
    "invoice",
    "lines"
);
~~~

Strings must be **persistent attribute names** of the entity, not SQL columns. Graphs have no WHERE and do not permanently alter mappings.

### 9.2. Subgraph for lines.product

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");
~~~

This graph requests loading `OrderLine.product` as well:

~~~text
PurchaseOrder
   +-- lines
         +-- product
~~~

**`addSubgraph("lines")`** defines the `lines` node while allowing deeper branch declarations; you do not need to repeat `"lines"` via `addAttributeNodes`.

### 9.3. Subgraph for customer.preferredAddress

~~~java
Subgraph<Customer> customerGraph =
    graph.addSubgraph("customer");

customerGraph.addAttributeNodes("preferredAddress");
~~~

In the model, `preferredAddress` is LAZY; the subgraph requests fetching it according to the graph.

### 9.4. Dynamic graph for the detail screen

~~~java
EntityGraph<PurchaseOrder> detail =
    em.createEntityGraph(PurchaseOrder.class);

detail.addAttributeNodes("invoice");

Subgraph<Customer> c =
    detail.addSubgraph("customer");
c.addAttributeNodes("preferredAddress");

Subgraph<OrderLine> lines =
    detail.addSubgraph("lines");
lines.addAttributeNodes("product");
~~~

Equivalent tree:

~~~text
PurchaseOrder.detail
   +-- customer
   |      +-- preferredAddress
   +-- invoice
   +-- lines
          +-- product
~~~

### 9.5. Building a graph with controlled options

~~~java
public EntityGraph<PurchaseOrder> buildGraph(
        boolean includeLines,
        boolean includeInvoice) {

    EntityGraph<PurchaseOrder> graph =
        em.createEntityGraph(PurchaseOrder.class);

    graph.addAttributeNodes("customer");

    if (includeLines) {
        Subgraph<OrderLine> lines =
            graph.addSubgraph("lines");
        lines.addAttributeNodes("product");
    }

    if (includeInvoice) {
        graph.addAttributeNodes("invoice");
    }

    return graph;
}
~~~

Never take arbitrary attribute names from a request to pass to `addAttributeNodes`: the application must **whitelist** which relationships may be fetched and exposed. Do not share a single mutable dynamic graph across concurrent requests; build locally or use fixed named graphs.

## 10. Applying graphs with find and JPQL queries

### 10.1. Fetch graph with EntityManager.find

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("lines");

Map<String, Object> properties = Map.of(
    "jakarta.persistence.fetchgraph",
    graph
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    properties
);
~~~

`Map.of` requires Java 9+; older Java can use `HashMap`. **`EntityManager.find(Class<T>, Object, Map<String,Object>)`** applies properties/hints to the find operation.

### 10.2. Load graph with EntityManager.find

~~~java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.loadgraph",
    graph
);

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    properties
);
~~~

With the graph containing only `lines`:
- FETCH: unlisted `customer`/`invoice` are **treated as LAZY**.
- LOAD: unlisted `customer`/`invoice` keep their **EAGER** mapping.

### 10.3. Fetch graph with JPQL TypedQuery

~~~java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.detail");

TypedQuery<PurchaseOrder> query =
    em.createQuery(
        """
        select o from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """,
        PurchaseOrder.class
    );

query.setParameter("status", "CREATED");
query.setHint(
    "jakarta.persistence.fetchgraph",
    graph
);

List<PurchaseOrder> orders =
    query.setMaxResults(20).getResultList();
~~~

The graph does not replace WHERE, ORDER BY, or row limits. Because the detail graph contains to-many **lines**, direct pagination like this can be inefficient; we analyze optimizations below.

### 10.4. Switching to loadgraph

~~~java
query.setHint("jakarta.persistence.loadgraph", graph);
~~~

Same Java graph; the **application mode** is what differs.

### 10.5. Jakarta vs legacy Java EE namespaces

Modern hints:

~~~java
"jakarta.persistence.fetchgraph"
"jakarta.persistence.loadgraph"
~~~

Legacy JPA applications using the **javax.persistence** namespace have hints:

~~~java
"javax.persistence.fetchgraph"
"javax.persistence.loadgraph"
~~~

Do not mix imports and hint namespaces carelessly; verify your project's JPA/Hibernate/Spring Boot versions.

### 10.6. Do not apply both hints to the same query

Do not set both `fetchgraph` and `loadgraph` simultaneously and expect the provider to merge them. The two hints represent different semantics; pick one mode per fetch operation unless a provider explicitly documents extended precedence.

### 10.7. Caution when an entity is already managed

~~~java
PurchaseOrder first =
    em.find(PurchaseOrder.class, orderId);

PurchaseOrder second = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

Due to the identity map, **`second` may be the exact same object as `first`**. The second find does not guarantee a completely fresh load to compare graphs.

For experiments:
- Use a separate EntityManager per case;
- Or call `clear` noting it detaches **every** managed entity;
- Control second-level and query caches;
- Use statistics and SQL logs rather than measuring two back-to-back queries in a warmed context.

### 10.8. Find with a graph is not a refresh

Graphs describe fetch plans. If a managed instance already holds stale state from the database, **calling find with a graph does not guarantee refreshing state**. When you need to sync state from DB, use `refresh` on managed entities per appropriate transaction/lifecycle rules.

### 10.9. Graphs are not a security layer

A fetch graph can load Customer and Invoice, yet **it does not decide which orders a user may view**. Queries still need authorization, tenant isolation, soft-delete predicates, and appropriate output DTOs.

A scalar query:

~~~java
select o.orderNumber
from PurchaseOrder o
~~~

returns String, not PurchaseOrder; a graph does not convert scalar projections into entity selection. When only a few columns are needed, DTO/scalar projections are often worth choosing over entity graphs.

## 11. Subgraphs and default fetch graphs at linked levels

When an EntityGraph has an association node, do not assume **every deeper attribute of the target entity** will be fetched.

### 11.1. Customer only

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);
graph.addAttributeNodes("customer");
~~~

The `customer` node requests loading Customer. When no subgraph is declared for that relationship, Customer's **default fetch graph** is used according to entity graph rules: it includes attributes with EAGER mapping semantics and required identity info, without automatically expanding indefinitely across LAZY associations.

Per the model:
- `Customer.name` and `email` are default EAGER basic attributes.
- `Customer.preferredAddress` is LAZY.

A graph with only `customer` **does not automatically request** `Customer.preferredAddress`.

### 11.2. Customer and preferredAddress

~~~java
Subgraph<Customer> customer =
    graph.addSubgraph("customer");
customer.addAttributeNodes("preferredAddress");
~~~

`preferredAddress` is now explicitly listed in the subgraph, so it is requested eagerly.

### 11.3. Lines and Product

~~~java
graph.addAttributeNodes("lines");
~~~

requests OrderLines without automatically requesting `OrderLine.product`, which is LAZY. If code iterates:

~~~java
for (OrderLine line : order.getLines()) {
    System.out.println(line.getProduct().getName());
}
~~~

it can still trigger extra queries. To express that requirement:

~~~java
Subgraph<OrderLine> lines =
    graph.addSubgraph("lines");
lines.addAttributeNodes("product");
~~~

### 11.4. Multi-level graphs do not force a single JOIN

~~~text
PurchaseOrder
   +-- customer
   |      +-- preferredAddress
   +-- lines
          +-- product
~~~

may be executed by the provider using JOINs, secondary SELECTs, batch fetching, or caching. Graphs define **fetch requirements**, not the exact number of SQL statements. Measure real SQL when troubleshooting N+1.

### 11.5. Map key subgraph

JPA also has a key subgraph API for certain Map-valued associations with entity keys, distinct from regular target/value subgraphs. Do not use key subgraphs when Map keys are just basic Strings/enums without entity mappings.

## 12. Spring Data JPA @EntityGraph

Spring Data JPA provides the **org.springframework.data.jpa.repository.EntityGraph** annotation on repository methods. Do not confuse it with the runtime **jakarta.persistence.EntityGraph** interface.

### 12.1. Using a named graph with FETCH

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(
        value = "PurchaseOrder.detail",
        type = EntityGraph.EntityGraphType.FETCH
    )
    @Query("""
        select o from PurchaseOrder o
        where o.id = :id
        """)
    Optional<PurchaseOrder> findDetailed(
        @Param("id") Long id
    );
}
~~~

**value** is the graph name registered on the entity; FETCH corresponds to `fetchgraph` semantics.

### 12.2. Using LOAD

~~~java
@EntityGraph(
    value = "PurchaseOrder.detail",
    type = EntityGraph.EntityGraphType.LOAD
)
@Query("""
    select o from PurchaseOrder o
    where o.id = :id
    """)
Optional<PurchaseOrder> findWithLoadGraph(
    @Param("id") Long id
);
~~~

EAGER relationships outside the graph continue following the mapping. In many Spring Data JPA versions, **FETCH** is the default type; writing it explicitly is easier to maintain.

### 12.3. Ad hoc attributePaths

~~~java
@EntityGraph(
    attributePaths = {
        "customer",
        "lines.product"
    },
    type = EntityGraph.EntityGraphType.FETCH
)
@Query("""
    select o from PurchaseOrder o
    where o.id = :id
    """)
Optional<PurchaseOrder> findWithProductLines(
    @Param("id") Long id
);
~~~

**attributePaths** is a Spring Data JPA convenience that can express nested paths depending on version. It is not standard `@NamedAttributeNode` syntax.

### 12.4. Choosing value or attributePaths

- **value**: points to a named graph.
- **attributePaths**: the framework builds a dynamic graph from the paths.

When `attributePaths` is non-empty, Spring Data may prioritize the dynamic graph and ignore `value` as a named graph reference; avoid declaring both without confirming version precedence.

### 12.5. Pagination with collection graphs

~~~java
@EntityGraph(attributePaths = "lines")
Page<PurchaseOrder> findByStatus(
    String status, Pageable pageable
);
~~~

If fetching a to-many collection with `Pageable`, SQL JOINs can multiply rows, and the provider may paginate in memory or emit a warning. **`Page` does not guarantee collection fetches are paginated efficiently at the database.** For large volumes, page IDs first, then fetch the graph for that page of IDs.

### 12.6. @Transactional remains important

A repository returning an entity with a graph does not mean LAZY relationships outside the graph remain usable after the session closes. Map entities to DTOs/responses inside an appropriate transaction; avoid letting JSON serializers accidentally access unloaded relationships.

## 13. How do EntityGraph and JPQL JOIN FETCH differ?

### 13.1. JOIN FETCH lives inside JPQL

~~~java
List<PurchaseOrder> result = em.createQuery(
    """
    select o
    from PurchaseOrder o
    left join fetch o.customer
    where o.status = :status
    """,
    PurchaseOrder.class
)
.setParameter("status", "CREATED")
.getResultList();
~~~

The query specifies fetching `customer` via a JOIN FETCH path.

### 13.2. Graphs separate fetch plans from queries

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> result = em.createQuery(
    """
    select o from PurchaseOrder o
    where o.status = :status
    """,
    PurchaseOrder.class
)
.setParameter("status", "CREATED")
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
~~~

The graph can be reused across queries, while JPQL focuses mainly on WHERE/ORDER BY.

### 13.3. Comparison table

| Factor | JOIN FETCH | EntityGraph |
|---|---|---|
| Where declared | JPQL statement | Named/dynamic graph and hint |
| Controlling to-one/to-many | JOIN FETCH path | Attribute nodes/subgraphs |
| fetchgraph vs loadgraph modes | No | Yes |
| INNER/LEFT join semantics | Explicitly choose JOIN/LEFT JOIN FETCH | Does not enforce SQL JOIN shape |
| Reuse across queries | Usually requires repeating query fragments | Named graphs can be reused |
| Guaranteed SQL statement count | Do not assume absolutely | No single-statement guarantee |
| Collection fetch pagination | Carries risks | Similar risks |
| Selecting only DTO fields | Not primary purpose | Not primary purpose |

### 13.4. JOIN FETCH can alter the root row set

~~~java
select o
from PurchaseOrder o
join fetch o.invoice
~~~

is an INNER JOIN FETCH; if `invoice` is optional and missing, that order can be excluded from selection. Use **left join fetch o.invoice** to retain orders without an invoice.

An entity graph requests that `invoice` be fetched without filtering out orders lacking an invoice.

### 13.5. To-many collections and duplicate SQL rows

If a PurchaseOrder has 10 lines, `JOIN FETCH lines` can emit 10 SQL rows for the same root. The provider handles entity identity/deduplication per semantics and version, yet still transfers and processes those rows.

An EntityGraph on `lines` can likewise lead to JOINs and the same impact. With collection fetches, consider pagination and cardinality; do not assume graphs avoid Cartesian products.

### 13.6. Combining mechanisms requires intent

A query with both JOIN FETCH and a graph with overlapping or differing associations can produce an unpredictable fetch plan. Do not add both simply "for speed". Pick one primary strategy, then measure SQL and test on the target provider.

### 13.7. Selection rule

**JOIN FETCH** suits specialized queries needing a few associations with explicit JOIN/LEFT JOIN control. **EntityGraph** suits reusable fetch plans, dynamic requirements, or distinguishing FETCH/LOAD relative to static mappings. **DTO projections** suit scalar fields/read-only API responses when no managed entity graph is needed.

## 14. Entity graphs do not solve every N+1 problem

Entity graphs are a key tool for clarifying association load needs, but they **do not replace inspecting actual SQL**.

### 14.1. N+1 on Customer

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getCustomer().getName());
}
~~~

Because `customer` is EAGER in the model, the provider must fulfill the eager requirement; however, it may use secondary SELECTs instead of a JOIN. An application can still encounter many queries.

Graph:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);
graph.addAttributeNodes("customer");
~~~

explicitly states customer is needed, yet the provider still decides the fetch technique. Results may improve; measure to confirm.

### 14.2. N+1 on Lines/Product

~~~java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(
            line.getProduct().getName()
        );
    }
}
~~~

This can produce:
- N SELECTs loading Lines;
- Many SELECTs loading Products;
- In addition to the initial SELECT loading orders.

A better graph:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<OrderLine> lines =
    graph.addSubgraph("lines");
lines.addAttributeNodes("product");
~~~

Do not add only **lines** if the UI actually reads **product.name**.

### 14.3. When a graph causes extra unneeded data

If the UI only shows **orderNumber, status, and customerName**, a graph containing:
- Lines;
- Product;
- Invoice;
- Attachments;

risks loading lots of unnecessary data. The optimal fetch plan is not "as many nodes as possible".

### 14.4. Never claim a graph always produces a single query

A graph describes state that must be ready when fetched per semantics; the provider may use multiple SQL statements to satisfy it. Efficiency must be evaluated across:
- Round trips;
- SQL row count;
- Total bytes transferred;
- Time to first row;
- Heap/GC;
- Secondary statements from lazy associations;
- Database execution plans and indexes.

### 14.5. Entity graphs and batch fetching can complement each other

Some providers, such as Hibernate, support **@BatchSize** or **hibernate.default_batch_fetch_size** to group lazy association loads. This is a provider-specific mechanism, distinct from graphs.

You do not always need to put a massive collection into a graph to avoid N+1. Sometimes keeping it LAZY with properly sized batch fetching yields fewer duplicated SQL rows.

### 14.6. Overly wide EAGER mappings still carry cost

If `PurchaseOrder.customer` and `invoice` are EAGER by default, every use case can incur unwanted eager loading. Under `loadgraph`, unlisted EAGER requirements remain active.

`fetchgraph` can attempt to narrow fetch requirements for a use case, though the provider is still permitted to fetch extra state; long term, if you control the model, consider intentional LAZY mappings on to-one associations and pick graphs per screen. Mapping changes must be tested because features like lazy inverse one-to-one may require bytecode enhancement depending on the provider.

## 15. Pagination and collection fetching: avoiding runaway cardinality

Consider a list of 1,000 orders, averaging 20 lines each. If a query fetches `lines` via JOIN, SQL may have to return around **20,000 rows** to represent 1,000 orders, before counting other joins.

### 15.1. Why LIMIT/OFFSET struggles with collections

Suppose a SQL JOIN yields:

~~~text
Order#1 Line#1
Order#1 Line#2
Order#1 Line#3
Order#2 Line#4
Order#2 Line#5
Order#3 Line#6
...
~~~

If the DB applies `LIMIT 3` **rows**, the result contains only one Order#1 with three lines. Yet the API wants `LIMIT 3` **orders**, each with its full collection. The provider must pick a strategy to avoid incomplete data, such as paginating in memory, running multiple queries, or emitting errors/warnings.

**The SQL row count is not the entity root count.** This is why fetching to-many collections with pagination requires special design.

### 15.2. Two-step workflow

**Step 1:** fetch the page of root entity IDs:

~~~java
List<Long> pageIds = em.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.status = :status
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("status", "CREATED")
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

**Step 2:** fetch the graph for those IDs:

~~~java
if (pageIds.isEmpty()) {
    return List.of();
}

EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<OrderLine> lines =
    graph.addSubgraph("lines");
lines.addAttributeNodes("product");

List<PurchaseOrder> loaded = em.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    where o.id in :ids
    """,
    PurchaseOrder.class
)
.setParameter("ids", pageIds)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
~~~

The second query applies no LIMIT/OFFSET to the collection JOIN; it only fetches the small page of order IDs.

### 15.3. Restoring page ordering

The **IN :ids** condition does not guarantee ordering by `List<Long> pageIds`. You can build a Map and sort back to the original page order:

~~~java
Map<Long, PurchaseOrder> byId = loaded.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> ordered = pageIds.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
~~~

Corresponding imports: **java.util.Map**, **java.util.stream.Collectors**, **java.util.function.Function**, **java.util.Objects**. In older Java versions without `toList()`, use `collect(Collectors.toList())`.

If data changes concurrently between the two steps, an Order might be deleted or modified; the application must define its consistency policy. Do not treat two independent queries as an automatic transaction snapshot.

### 15.4. Separate COUNT query

To display total pages:

~~~java
Long total = em.createQuery(
    """
    select count(o)
    from PurchaseOrder o
    where o.status = :status
    """,
    Long.class
)
.setParameter("status", "CREATED")
.getSingleResult();
~~~

Do not let the count query fetch Lines: count roots matching the filter, not SQL rows after a to-many JOIN.

### 15.5. Should you fetch two collections at once?

If a graph includes both **lines** and **attachments** (both Lists), joining both simultaneously can cause Cartesian multiplication:

~~~text
1 order × 20 lines × 5 attachments = 100 rows
~~~

Some Hibernate configurations can also throw **MultipleBagFetchException** when simultaneously fetching multiple bag-valued collections.

This is **Hibernate-specific behavior**, not a standard JPA exception. In such cases, consider:
- Splitting queries to fetch each collection;
- Batch fetching;
- Querying root + projections;
- Limiting relationships in the graph;
- Dedicated read models for the screen.

### 15.6. DISTINCT does not eliminate data transfer cost

~~~java
select distinct o
from PurchaseOrder o
where o.id in :ids
~~~

can request distinct root results, yet does not guarantee the DB transfers only one physical row per order when fetching a collection. Root deduplication does not remove intermediate rows, memory usage, or join cost.

### 15.7. Keyset pagination when data is volatile

When tables have many rows, large OFFSETs can cause scan costs and shifting results under concurrent inserts/deletes. An alternative is keyset pagination on **(createdAt, id)** with clear cursor conditions.

Graphs only govern fetch shape, not pagination strategies. For stable ordering, complete `ORDER BY` clauses and matching cursor logic are needed.

## 16. Persistence context, lazy loading, and transaction lifecycle

### 16.1. Graphs do not keep EntityManager open

An entity with unloaded attributes after EntityManager closes or the persistence context ends may fail to access lazy relations. With Hibernate, **LazyInitializationException** is common; this is a provider exception, not a standard exception every provider must share.

Suppose:

~~~java
PurchaseOrder order = service.findOrder(orderId);

// If lines are unloaded and session is closed:
order.getLines().size(); // May fail with lazy initialization error.
~~~

### 16.2. Mapping DTOs inside the transaction

~~~java
@Transactional(readOnly = true)
public OrderDetailDto getDetail(long id) {
    EntityGraph<PurchaseOrder> graph =
        em.createEntityGraph(PurchaseOrder.class);

    Subgraph<OrderLine> lines =
        graph.addSubgraph("lines");
    lines.addAttributeNodes("product");

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        id,
        Map.of("jakarta.persistence.fetchgraph", graph)
    );

    if (order == null) {
        throw new IllegalArgumentException(
            "Order not found");
    }

    return OrderDetailDto.from(order);
}
~~~

The example assumes `OrderDetailDto` with a `from` factory method. During mapping, only read relationships that the DTO actually requires. **Graphs do not auto-generate DTOs**.

### 16.3. Do not return entities directly and rely on JSON serializers

Entity associations can be bidirectional, such as `Order → Lines → Order`. If a serializer traverses every getter:
- It may trigger unexpected lazy queries;
- It may hit reference cycles;
- It may expose unintended data;
- It may fail after the persistence context closes.

EntityGraph does not define JSON serialization boundaries. Use response DTOs, Jackson annotations, or controlled serializers depending on your architecture; never treat graphs as authorization.

### 16.4. Open Session In View is not the default fix

Some Spring applications use Open Session/EntityManager In View to keep the persistence context open through response rendering. It can reduce lazy initialization errors in controllers, but easily causes queries to run **outside business service boundaries**, making SQL and performance hard to control.

A clean design typically defines fetch plans and maps DTOs inside the service transaction. Decide on OSIV architecturally, rather than viewing it as a substitute for EntityGraph.

### 16.5. Graphs do not alter managed/detached state

Entities retrieved by a query using a graph remain managed in the persistence context. After **`em.clear()`**, those instances become detached; the graph does not prevent detachment.

~~~java
PurchaseOrder order = em.find(
    PurchaseOrder.class, id, properties
);

em.clear();

// order is a detached reference.
~~~

Already loaded associations may still be readable as Java objects depending on state; unloaded associations can no longer be initialized. Do not call `em.clear` expecting the graph to keep the entity managed.

### 16.6. Using refresh with properties requires caution

JPA provides a `refresh` overload accepting properties. However, `refresh` can overwrite pending changes on a managed entity. If the goal is merely fetching a specific LAZY association, applying the graph on the initial query or separating read models is usually clearer.

Do not use `refresh` as an automatic patch for every fetch plan mismatch: it carries state-synchronization semantics with the database, distinct from choosing a projection.

## 17. Common misconceptions about FETCH and LOAD

### 17.1. "Fetch graph loads strictly the listed nodes"

False if taken absolutely. The right rule: **unlisted nodes are treated as LAZY**, though the provider is still allowed to fetch extra state. SQL may include basic columns or eager associations outside the graph.

### 17.2. "Load graph ignores all EAGER annotations"

False. **Load graph preserves mapping fetch types for unlisted attributes**. That is its defining difference from fetch graph.

### 17.3. "Fetch graph makes all nested relationships EAGER"

False. A relationship node without a subgraph only applies the target's default fetch graph under JPA semantics. To load `OrderLine.product`, declare **`lines → product`**.

### 17.4. "A graph is always a single JOIN statement"

False. The provider may use multiple SELECTs, batch fetching, or joins depending on mapping and dialect. Measure real SQL.

### 17.5. "A graph is essentially a DTO"

False. A graph is a plan for loading **entity attributes/associations**; a DTO defines the returned data shape. Graphs do not strictly restrict SQL columns like constructor projections do.

### 17.6. "Using @EntityGraph means N+1 can never happen"

False. Deeper subgraphs may be missing, or the provider may use secondary SELECTs. Graphs do not guarantee a fixed query count.

### 17.7. "Fetching collections is always fine for pagination"

False. To-many JOINs can multiply rows, causing in-memory pagination or Hibernate's `MultipleBagFetchException`. Query IDs first or use a dedicated read model.

### 17.8. "If a second find uses a different graph, I benchmarked fairly"

False within the same persistence context or with warm caches. Identity maps and cached attributes can prevent the second fetch from doing equivalent work.

### 17.9. "Graphs modify associations in the database"

False. Graphs affect only the fetch plan during read operations. They do not UPDATE relationships or alter annotations.

### 17.10. "Graphs are enough to protect sensitive data"

False. Graphs do not apply authorization, tenant filtering, or public API field selection. Never rely on lazy state as a security barrier.

## 18. Testing fetch graphs and load graphs

Entity graphs are a persistence provider feature; test them via **integration tests** rather than merely mocking EntityManager.

### 18.1. Checking loaded state

JPA provides **PersistenceUnitUtil**:

~~~java
boolean loaded = em.getEntityManagerFactory()
    .getPersistenceUnitUtil()
    .isLoaded(order, "lines");
~~~

Or:

~~~java
PersistenceUtil util = Persistence.getPersistenceUtil();
boolean loaded = util.isLoaded(order, "lines");
~~~

These APIs verify whether an attribute is loaded, not whether the provider used one or multiple SQL statements.

### 18.2. Testing an attribute included in the fetch graph

~~~java
@Test
void fetchGraphLoadsOrderLines() {
    em.clear();

    EntityGraph<PurchaseOrder> graph =
        em.createEntityGraph(PurchaseOrder.class);
    graph.addAttributeNodes("lines");

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        testOrderId,
        Map.of("jakarta.persistence.fetchgraph", graph)
    );

    assertNotNull(order);
    assertTrue(em.getEntityManagerFactory()
                 .getPersistenceUnitUtil()
                 .isLoaded(order, "lines"));
}
~~~

This example assumes JUnit 5, a valid EntityManager, and `testOrderId`. Fixtures must be persisted in an appropriate transaction.

### 18.3. Do not assert unlisted attributes are always unloaded

An assertion such as:

~~~java
assertFalse(
    util.isLoaded(order, "customer")
);
~~~

is not portable when `customer` is outside the fetch graph. Providers **are allowed to load extra** state, especially EAGER associations. Test the attributes requested by the graph and measure actual SQL separately; do not turn optimization goals into conditions the JPA spec does not guarantee.

### 18.4. Testing nested subgraphs

~~~java
@Test
void graphLoadsProductsOfOrderLines() {
    em.clear();

    EntityGraph<PurchaseOrder> graph =
        em.createEntityGraph(PurchaseOrder.class);

    Subgraph<OrderLine> lines =
        graph.addSubgraph("lines");
    lines.addAttributeNodes("product");

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        testOrderId,
        Map.of("jakarta.persistence.fetchgraph", graph)
    );

    for (OrderLine line : order.getLines()) {
        assertTrue(
            em.getEntityManagerFactory()
              .getPersistenceUnitUtil()
              .isLoaded(line, "product")
        );
    }
}
~~~

The fixture must include at least one OrderLine; otherwise an empty loop does not test the subgraph.

### 18.5. Benchmarking the two graphs with isolated contexts

Do not run `fetchgraph` then `loadgraph` for the same ID inside one EntityManager and treat the second run's SQL count as comparable to the first. Identity maps, already-initialized associations, and L2 caches skew results.

Procedure:
1. Write fixtures and commit the setup transaction.
2. Open a fresh EntityManager for `fetchgraph`.
3. Clear/reset statistics within the measurement scope; execute and access the same target data.
4. Close context, managing L2/query caches if cold runs are required.
5. Open a new context for `loadgraph` and repeat.
6. Compare statements, rows, duration, and heap.

### 18.6. Tests should not demand a single SQL statement

A graph can be satisfied with JOINs or secondary SELECTs. Asserting SQL count equals 1 is a **performance expectation for a specific provider/configuration**, not a portable entity graph guarantee.

More important is testing that **required fields are loaded properly**, queries return the right entities, and N+1 is controlled.

### 18.7. Testing pagination with collections

Create 30 orders, each with multiple lines:
- Page 10 IDs by `(createdAt, id)`;
- Fetch the `lines.product` graph for those 10 IDs;
- Assert the exact root ID set;
- Restore order per page IDs;
- Assert collections contain all elements;
- Monitor SQL to ensure all 30 orders weren't loaded and sliced in RAM.

### 18.8. Flush/clear to prevent fixtures from masking results

After setup:

~~~java
em.flush();
em.clear();
~~~

ensures old instances are no longer managed. However, `flush` **is not commit**; if tests switch to another EntityManager, ensure the setup transaction has committed so data is visible under isolation.

## 19. Designing graphs per use case

### 19.1. List page needing only three fields

UI: `orderNumber`, `status`, `customerName`.

Choose:
- DTO projection if read-only;
- EntityGraph with only `customer` if entity results are required.

Do not load `lines`/`invoice`/`attachments` when unused by the UI. If unlisted attributes should be treated LAZY, choose FETCH; if keeping static EAGERs, choose LOAD.

### 19.2. Detail of a single order

UI needs:
- Customer and `preferredAddress`;
- Invoice;
- Lines with Product names.

Graph:

~~~text
PurchaseOrder
    +-- customer
    |     +-- preferredAddress
    +-- invoice
    +-- lines
          +-- product
~~~

Both `fetchgraph` and `loadgraph` request fetching the nodes inside the graph. They differ on any unlisted EAGER attributes.

### 19.3. Exporting one million orders

When exporting only scalar fields, use DTO/tuple projections and page/stream as designed. Do not create one million managed PurchaseOrders with a graph containing every relationship.

### 19.4. Job processing lines

If business logic must iterate every OrderLine and Product, a `lines.product` graph can help per chunk. Still, avoid holding many large collections in the persistence context; use pagination, appropriate `flush/clear`, and memory monitoring.

### 19.5. Choosing among FETCH, LOAD, and DTO

| Use case | Option to consider | Reason |
|---|---|---|
| Need customer, don't want unlisted EAGERs per semantics | Fetch graph | Unspecified attributes treated LAZY |
| Want to add lines while preserving EAGER mappings | Load graph | Supplements static plan |
| Need details including lines/product | Graph with subgraph | Requests fetching at exact levels |
| Only 3 scalar fields | DTO projection | Avoids building unnecessary entity graphs |
| Specialized query needing LEFT JOIN | LEFT JOIN FETCH | Expresses join semantics directly |
| Paginated list and to-many collection | Two-step: page IDs, fetch graph | Reduces pagination risks |
| Screen using multiple collections | Split graphs/batch/DTO | Avoids Cartesian multiplication |

## 20. Common troubleshooting table

| Symptom | Cause | Resolution |
|---|---|---|
| Loadgraph still loads Invoice | Invoice is mapped EAGER | That is load graph semantics |
| Fetchgraph still shows Invoice loaded | Provider fetched extra state | Do not assert unspecified must be unloaded |
| Lines loaded but Products cause N+1 | Missing `lines.product` | Add subgraph |
| Customer loaded but Address is lazy | Missing `customer.preferredAddress` | Add subgraph |
| SQL count does not drop | Provider uses secondary SELECTs/cache | Measure SQL, consider batch fetching |
| Graph generates many SQL rows | To-many JOIN | Narrow graph, split queries |
| Page is slow/in-memory | Collection fetch inside Pageable | Page IDs first |
| MultipleBagFetchException | Hibernate fetches multiple bags | Split fetches, reduce collections |
| Second find changes nothing | Entity already managed | Measure with a fresh context |
| Named graph not found | Wrong name or entity metadata not scanned | Check graph name/scanning |
| Wrong attribute name | Used column name instead of Java property | Use persistent attribute name |
| @EntityGraph import error | Confused Spring annotation/Jakarta interface | Fix import |
| Cannot apply nested path | API/version lacks support | Use JPA subgraphs or upgrade framework |
| Lazy error after transaction | Missing branch to fetch/context closed | Map DTO inside transaction |
| JSON returns too much data | Serialized entity graph directly | Use DTOs |
| Graph fails to block cross-tenant access | Fetch plan is not authorization | Apply WHERE/security policies |
| includeAllAttributes makes query heavy | Fetches too many nodes | List only needed nodes |
| Test expecting SQL count=1 fails | Graph does not dictate SQL shape | Verify semantics + provider-specific metrics |
| Inconsistent benchmarks hard to explain | Warm context/cache/fixtures | Control measurement environment |

## 21. Practice exercises

The exercises use `PurchaseOrder`, `Customer`, `OrderLine`, `Product`, `Invoice`, `Address`, and `OrderAttachment` from section 2. To run the code, create real fixtures in a database and test with a compatible Jakarta Persistence provider.

### Exercise 1. Predict the default fetch plan

PurchaseOrder mapping:
- `customer`: EAGER;
- `invoice`: EAGER;
- `lines`: LAZY;
- `attachments`: LAZY.

Without an EntityGraph, write down the fetch requirements produced by static mapping and explain why **you cannot deduce the exact number of SQL SELECT statements from them**.

### Exercise 2. Fetch graph with only lines

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);
graph.addAttributeNodes("lines");
~~~

Apply hint **jakarta.persistence.fetchgraph**. State the semantics of `customer`, `invoice`, `lines`, and `attachments`.

**Guidance:** `lines` is requested EAGER; attributes outside the graph are treated as LAZY under fetch graph semantics. The provider is still allowed to fetch more.

### Exercise 3. Load graph with only lines

Use the exact graph from Exercise 2 but apply **jakarta.persistence.loadgraph**. Fill in the fetch requirements status table.

**Guidance:** `customer`/`invoice` remain EAGER per static mapping; `lines` is EAGER due to the graph; `attachments` is LAZY.

### Exercise 4. Compare both graph modes via table

Complete the table:

| Mapping | In graph? | Fetch graph | Load graph |
|---|---|---|---|
| EAGER | Yes | ? | ? |
| EAGER | No | ? | ? |
| LAZY | Yes | ? | ? |
| LAZY | No | ? | ? |

Add a sentence explaining why **treated as LAZY** does not mean **guaranteed unloaded**.

### Exercise 5. Graph with only customer

Create a fetch graph containing `customer` without a subgraph. `Customer.preferredAddress` is LAZY. Is `preferredAddress` guaranteed to be fetched? Explain the default fetch graph of target `Customer`.

### Exercise 6. Nested subgraph

Write the graph:

~~~text
PurchaseOrder
  +-- customer
        +-- preferredAddress
~~~

using `EntityManager.createEntityGraph` and `Subgraph<Customer>`. Call `EntityManager.find` with `fetchgraph`.

### Exercise 7. Lines and Product

A service iterates orders and prints `Product.name` for each `OrderLine`. A graph with only `lines` still executes many SELECTs to Product. Fix the graph by adding `lines.product` and explain why the `lines` node does not automatically pull all associations of `OrderLine`.

### Exercise 8. Named entity graph

Declare:

~~~text
PurchaseOrder.detail
  customer
  invoice
  lines -> product
~~~

using **@NamedEntityGraph**, **@NamedAttributeNode**, and **@NamedSubgraph**. Then use `getEntityGraph(name)` and `setHint` with `fetchgraph`.

### Exercise 9. Distinguish logical graph name from entity name

The entity name is `PurchaseOrder`; the named graph has `name="PurchaseOrder.detail"`. Why might:

~~~java
em.getEntityGraph("PurchaseOrder");
~~~

fail to find the desired graph? Which name must be used?

### Exercise 10. Ad hoc graph

Write a method accepting `boolean includeLines`/`includeInvoice` to build the corresponding dynamic EntityGraph. Do not allow clients to pass arbitrary field names. When `includeLines=true`, `lines.product` must be included.

### Exercise 11. Named graph or dynamic graph?

A system has three fixed screens: list/detail/export. Another reporting tool lets users pick arbitrary columns. Decide whether to use named graphs, dynamic graphs, or DTO projections for each case, and explain.

### Exercise 12. Applying a graph to EntityManager.find

Write:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.loadgraph", graph
);
~~~

and call `em.find(PurchaseOrder.class, id, hints)`. Switch to `fetchgraph`. Analyze the EAGER attributes outside the graph.

### Exercise 13. Hint namespace

A project uses Jakarta Persistence, yet the code calls `setHint` with **javax.persistence.fetchgraph**. Explain how to verify the namespace matching your JPA/provider version and why you should not mix the two API families.

### Exercise 14. Query when the entity is already managed

A service calls `find(PurchaseOrder.class, id)` and then calls it again with `fetchgraph` in the same EntityManager. Why should the second call not be used to benchmark graph efficiency? Propose a fair test setup.

### Exercise 15. Spring Data EntityGraphType

Write two repository methods using the named graph `PurchaseOrder.detail`:
- `type=FETCH`;
- `type=LOAD`.

Explain how the two methods differ in fetch requirements for an EAGER association unlisted in the graph.

### Exercise 16. Nested attributePaths

Write a Spring Data JPA repository method:

~~~java
@EntityGraph(
    attributePaths = {"customer", "lines.product"}
)
~~~

Explain the dot in the path and the difference between Spring Data's `attributePaths` and standard JPA `@NamedAttributeNode`/`@NamedSubgraph`.

### Exercise 17. @EntityGraph import

In the same Java file, a developer imports **jakarta.persistence.EntityGraph** yet writes:

~~~java
@EntityGraph(attributePaths = "customer")
~~~

on a repository method. Why won't the code compile? Fix the import to the Spring Data annotation.

### Exercise 18. JOIN FETCH with optional invoice

Compare:

~~~java
select o from PurchaseOrder o
join fetch o.invoice
~~~

and:

~~~java
select o from PurchaseOrder o
left join fetch o.invoice
~~~

Suppose `PO-002` has no Invoice yet. Which query may exclude `PO-002` from the root results? Does EntityGraph apply such INNER JOIN semantics automatically?

### Exercise 19. N+1 and query count

Create 50 PurchaseOrders, each with a Customer and Lines. Measure:
1. Query without graph then iterate lines;
2. Query with `lines` graph;
3. Query with `lines.product` subgraph then read product names.

Count SQL statements on your specific provider. Why shouldn't you assert that **every graph must always use just one SELECT**?

### Exercise 20. Paging Orders with Lines

There are 100 Orders and 1,000 Lines. The API requires `pageSize=10` Orders, each with its Lines. Design:
1. ID query with stable `orderBy`;
2. Graph fetch query for the page IDs;
3. Page order restoration;
4. Separate count query.

Explain why `LIMIT 10` SQL rows when JOINing Lines does not always yield 10 complete Orders.

### Exercise 21. Two collection bags

PurchaseOrder has `List<OrderLine> lines` and `List<OrderAttachment> attachments`. A graph loads both. With Hibernate, what error can arise? Beyond the exception, what cardinality issue occurs if a JOIN produces 10 × 5 rows per Order? Propose two alternatives.

### Exercise 22. Entity graph is not a DTO

An endpoint only returns `orderNumber`, `status`, and `customerName`. Compare:
- `EntityGraph(customer)`;
- JPQL constructor DTO projection;
- `JOIN FETCH customer` followed by entity mapping.

When can DTOs save cost and offer a clearer API contract?

### Exercise 23. Lazy outside transaction

A service returns PurchaseOrder after closing the persistence context. The controller calls `getLines().size()`. What error can occur when `lines` is unloaded? Propose a fetch plan and DTO mapping inside a `@Transactional` service.

### Exercise 24. Loaded state in JPA

Write an integration test using:

~~~java
emf.getPersistenceUnitUtil().isLoaded(
    order, "lines"
);
~~~

to verify the `lines` node requested by the graph. Why shouldn't you assert `customer` outside `fetchgraph` must be unloaded across all providers?

### Exercise 25. Static mapping changes

Initially `customer` is EAGER, then refactored to LAZY. The graph containing only `lines` does not change:
- How does `fetchgraph` semantics change?
- How does `loadgraph` semantics change?
- Why does `loadgraph` depend more heavily on static mappings outside the graph?

### Exercise 26. Testing correctness and performance

Design a test matrix for three options:
- Static mapping;
- Fetch graph;
- Load graph.

Fixtures include Orders with/without Invoices, empty/many Lines, and Products shared across Lines. Verify:
- Returned root set;
- Requested nodes are loaded;
- Ability to read data within the transaction;
- SQL count/row count;
- Pagination;
- Effects of warm first-level/L2 caches.

### Exercise 27. Data security

An API only allows role VIEWER to read `orderNumber` and `customerName`. A developer uses `fetchgraph {customer}` and returns the PurchaseOrder entity directly as JSON.

Explain why graphs do not prevent other fields/associations from being serialized or loaded on access. Propose row-level authorization and response DTOs.

### Exercise 28. Choose a solution per goal

Pick one of **FETCH graph / LOAD graph / JOIN FETCH / DTO projection / batch fetching** for each case:
1. Displaying only three scalar fields;
2. Single Order detail needing Lines and Products;
3. Keeping `customer`/`invoice` EAGER while also loading Lines;
4. Treating EAGER associations outside the graph as LAZY;
5. Large page with Lines;
6. A simple query needing a LEFT JOIN on one to-one;
7. A long list with a frequently accessed LAZY relation where JOIN bloats row count.

Explain trade-offs regarding fetch semantics and SQL performance.

## 22. Quick reference table

| Need | Mechanism |
|---|---|
| Fetch listed nodes, treat unspecified as LAZY | `jakarta.persistence.fetchgraph` |
| Fetch listed nodes, follow static mapping for unspecified | `jakarta.persistence.loadgraph` |
| Create dynamic graph | `em.createEntityGraph(EntityClass.class)` |
| Add one/multiple nodes | `graph.addAttributeNodes(...)` |
| Add nested relationship | `graph.addSubgraph("relationship")` |
| Add deeper attribute | `subgraph.addAttributeNodes("targetAttribute")` |
| Name a graph on entity | `@NamedEntityGraph` |
| Attribute in named graph | `@NamedAttributeNode` |
| Nested named graph | `@NamedSubgraph` |
| Retrieve named graph | `em.getEntityGraph("LogicalName")` |
| Apply graph to query | `query.setHint("jakarta.persistence.fetchgraph", graph)` |
| Apply graph to find | `em.find(Entity.class, id, Map.of(hint, graph))` |
| Spring Data named graph | `@EntityGraph(value="Name", type=FETCH/LOAD)` |
| Spring Data ad hoc graph | `@EntityGraph(attributePaths={"a", "a.b"})` |
| Check loaded state | `emf.getPersistenceUnitUtil().isLoaded(entity, attributeName)` |
| Fetch relation via JPQL | `JOIN FETCH` / `LEFT JOIN FETCH` |
| Select only a few fields | Constructor DTO/scalar projection |
| Avoid paged to-many fetch | Page IDs then fetch graph for IDs |
| Reduce many lazy SELECTs | Graph subgraphs or provider batch fetching |
| Avoid multiple bags in one JOIN | Split fetch queries/collections |
| Compare SQL performance | Isolated contexts + statistics + query plans |

### 22.1. Quick recall of the core table

| Unspecified attribute | Fetch graph | Load graph |
|---|---|---|
| Mapping EAGER | **Treated as LAZY** | **EAGER** |
| Mapping LAZY | **Treated as LAZY** | **LAZY** |

For **specified attributes**, both request **EAGER**. This is the fastest way to remember the difference.

## 23. Project adoption checklist

Before adding an EntityGraph or switching between FETCH and LOAD, verify:

1. **What is the root entity?** PurchaseOrder or another entity?
2. **Which attributes does the endpoint actually use?** Do not fetch every possible field.
3. **Are default mappings clear?** Especially ManyToOne/OneToOne EAGER.
4. **Keep EAGERs outside the graph or treat them as LAZY?** This distinguishes LOAD from FETCH.
5. **Understood that fetchgraph doesn't forbid providers from loading extra state?** Avoid asserting unsupported guarantees.
6. **Which deeply nested relationships are accessed?** Proper subgraphs are needed.
7. **Are there relationship nodes without subgraphs?** Check the target's default fetch graph.
8. **Are graph names and attribute names exact?** Use Java property names, not DB columns.
9. **Selected Jakarta vs javax hint namespace matching version?**
10. **Does Spring `@EntityGraph` import the repository annotation properly?**
11. **When using a named graph, was `attributePaths` accidentally added?** Check precedence.
12. **Are there to-many collections in the graph?** Evaluate join cardinality.
13. **Are multiple List bags fetched?** Watch out for Hibernate's `MultipleBagFetchException`.
14. **Is there Pageable/OFFSET with collection fetching?** Consider a two-step query.
15. **Is there stable `orderBy` for paging?** Use an ID tie-breaker if needed.
16. **Is a DTO projection better than an entity graph?** Especially for read-only APIs.
17. **Is there N+1 in deeper branches?** Loading `lines` does not guarantee `product` is loaded.
18. **Have actual SQL statements and rows been measured?** Graphs do not promise a single JOIN.
19. **Would provider-specific batch fetching fit better?** Not every collection should be eager.
20. **Tested with a clean persistence context?** Identity maps can mask differences.
21. **Is L2 cache skewing benchmarks?** Control cache warm-up.
22. **Are graph-requested nodes actually loaded?** Check with `PersistenceUnitUtil`.
23. **Do tests assume unspecified attributes are always unloaded?** Remove non-portable assertions.
24. **Are transaction boundaries clear?** Map DTOs before the context closes.
25. **Is the graph being misused as a security barrier?** That is the wrong tool.
26. **Are tenant/owner/soft-delete predicates applied in WHERE?**
27. **Are dynamic graphs built independently per request?** Avoid shared mutable state.
28. **Do performance metrics reflect identical work?** Compare equivalent data usage.

### 23.1. Decision tree

~~~text
Need to load data with JPA
       |
       +-- Only need a few scalar fields?
       |       |
       |       +-- Yes → DTO / scalar projection
       |
       +-- Need entities and associations?
               |
               +-- Fetch plan tied to one specific query?
               |       |
               |       +-- Need explicit LEFT/INNER semantics?
               |               → JOIN FETCH (watch pagination)
               |
               +-- Want to use EntityGraph?
                       |
                       +-- Must unspecified EAGERs still follow mapping?
                       |       |
                       |       +-- Yes → LOAD graph
                       |       |
                       |       +-- No, treat as LAZY → FETCH graph
                       |
                       +-- Any nested associations?
                       |       → Add subgraph
                       |
                       +-- Any to-many with pagination?
                               → Page root IDs first
                                 then fetch graph for page
~~~

## 24. Summary

**Fetch graph** and **load graph** are two ways to apply an EntityGraph in Jakarta Persistence. Both request eager loading of specified attribute nodes, but have a decisive difference:

- **Fetch graph:** attributes outside the graph are **treated as LAZY** under graph semantics, regardless of whether their static mapping was EAGER or LAZY.
- **Load graph:** attributes outside the graph **keep their mapping fetch type**; EAGER stays EAGER and LAZY stays LAZY.
- **Both:** the provider may fetch extra state and chooses the appropriate SQL strategy; graphs **do not guarantee loading strictly the listed nodes or using a single SQL JOIN**.

To use them properly in projects, design fetch plans **per use case**, add **subgraphs** for nested relationships, weigh **JOIN FETCH vs DTO projections**, and specifically avoid broad to-many collection fetches during pagination. Testing with **PersistenceUnitUtil**, SQL statistics, and integration tests on your target provider confirms both semantics and performance.

Quick summary:

~~~text
Specified attributes:
    FETCH graph → EAGER
    LOAD graph  → EAGER

Unspecified EAGER mapping:
    FETCH graph → treated as LAZY
    LOAD graph  → EAGER

Unspecified LAZY mapping:
    FETCH graph → treated as LAZY
    LOAD graph  → LAZY

Provider may fetch more state than the graph requests.
Entity graph specifies WHAT is needed, not EXACT SQL HOW.
~~~

**Practical rule:** choose **load graph** when you want to *supplement* needed associations on top of the static mapping; choose **fetch graph** when you want to *explicitly state the fetch scope of the use case*, especially regarding unlisted EAGER associations. Never use either as a security mechanism, DTO projection, or promise that lazy fields will remain unloaded.
