# Distinguishing the Fetch Plan from Actual SQL Statements Executed

## 1. Why knowing the fetch plan is not enough to predict SQL count

In Jakarta Persistence (JPA), an application can request loading an entity and its relationships in several ways: `FetchType.EAGER`, `FetchType.LAZY`, `JOIN FETCH`, `EntityGraph`, projections, or ORM-specific settings. These choices belong to the **fetch plan**: they describe what data must be present and which relationships may be loaded together or on access.

However, **a fetch plan is not a fixed manifest of SQL statement counts**.

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 101L);
```

A developer might ask:

> `find` is only called once, so the database runs only one `SELECT` statement, right?

You cannot draw that conclusion from the Java line alone. Depending on mappings, graphs, caches, proxies, associations already in the persistence context, ORM configuration, and actual runtime behavior:

- It may run **one SELECT** to fetch the Order.
- It may run **additional SELECTs** to satisfy loading requirements of EAGER relationships.
- It may run **zero SELECTs** if the Order is already in the persistence context.
- It may load relationships via a **JOIN**, or via a **secondary SELECT**.
- Initially there may be one SELECT, yet calling `order.getLines().size()` triggers additional SQL.
- A single collection access may trigger **batch fetching** or **subselect fetching**, changing the statement count.
- Code rendering a list may cause **N+1**, even when the initial JPQL query looks simple.

Conversely, a single SQL query with multiple JOINs is not automatically cheaper than several smaller SQL queries: the result set can be multiplied, very wide, or increase memory and data-transfer cost.

**Key takeaway:** distinguish three layers:

1. **Fetch requirement:** which objects and attributes does the application need?
2. **Execution strategy:** does the ORM satisfy that need via joins, secondary selects, batching, caching, or lazy loading?
3. **Observed SQL:** how many SQL statements actually reach the database across the **entire measured code path**, under specific data and transaction conditions?

This lesson belongs to the **Fetch Plans** chapter in the **Data Persistence Relational Access ORM JPA** topic, focusing on the difference between **fetch declarations/configuration** and **actual SQL execution behavior**.

## 2. A mental model before diving into code

```text
      Annotation / JPQL / EntityGraph / Repository API
                           |
                           v
                  Data fetch requirement
                      (fetch plan)
                           |
                           v
                    JPA provider / ORM
                           |
             +-------------+--------------+
             |             |              |
             v             v              v
        JOIN FETCH    Secondary SELECT   Lazy proxy/
             |             |             collection
             |             |              |
             +-------------+--------------+
                           |
             Persistence context / L1 cache
                           |
                    Shared L2 cache?
                           |
                           v
                  JDBC / database SQL
                           |
                           v
             Actual result in transaction
                           |
              +------------+------------+
              |                         |
              v                         v
       App reads getters        App does not touch
       / serializes DTO         still-lazy association
              |
              v
       May trigger subsequent
       SQL during reading
```

The diagram shows that the same fetch plan can be implemented by the provider using multiple strategies, while the moment the application **touches lazy data** determines whether subsequent SQL statements occur.

We do not guess SQL counts merely by reading annotations. We must observe **a complete execution flow**, from when the query runs until all needed data has been accessed.

## 3. Example data model

Suppose an e-commerce system has four entities:

```text
Customer 1 -------- N PurchaseOrder 1 -------- N OrderLine
                          |                           |
                          |                           N
                          |                           |
                          |                           1
                          |                         Product
                          |
                        status
                        placedAt
```

Business goals:

- List page displays order code, status, and customer name.
- Detail page displays the order, order lines, and product names.
- Report displays only the number of orders per customer.
- Job measures SQL statement counts when loading 20 orders.

### 3.1. Customer

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_name", nullable = false)
    private String name;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getName() { return name; }
    public List<PurchaseOrder> getOrders() { return orders; }
}
```

### 3.2. PurchaseOrder

```java
package com.example.shop.domain;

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

    @Column(name = "order_code", nullable = false, unique = true)
    private String code;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "placed_at", nullable = false)
    private Instant placedAt;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getCode() { return code; }
    public OrderStatus getStatus() { return status; }
    public Instant getPlacedAt() { return placedAt; }
    public Customer getCustomer() { return customer; }
    public List<OrderLine> getLines() { return lines; }
}
```

### 3.3. OrderLine and Product

```java
package com.example.shop.domain;

import jakarta.persistence.*;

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

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public int getQuantity() { return quantity; }
    public Product getProduct() { return product; }
}
```

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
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

Enum:

```java
package com.example.shop.domain;

public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

### 3.4. Why does the example set LAZY explicitly?

By JPA defaults:

| Relationship | Default `fetch` | Notes |
|---|---|---|
| `@ManyToOne` | `EAGER` | Can lead to unintended target loading |
| `@OneToOne` | `EAGER` | Depends on association direction and proxy capability |
| `@OneToMany` | `LAZY` | Typically a collection proxy/wrapper |
| `@ManyToMany` | `LAZY` | Same as collection |
| `@Basic` | `EAGER` | `LAZY` on basic fields may require enhancement/provider support |

In this model, relationships are explicitly written as `LAZY` for ease of observation. This is **not a promise that extra SQL will never occur**. LAZY means the ORM may defer loading data; once the application accesses it, SQL can still be sent.

### 3.5. Illustrative dataset

Suppose there are:

- 10 Orders with 10 **distinct** Customers.
- Each Order has 3 OrderLines.
- Each Line has a Product; some Lines may share a Product.
- No associations are loaded in the persistence context yet.
- Reading from the primary database; ignoring L2 cache for now.

This scenario lets us reason through `1 + N`, `1 + U`, and single multi-row JOIN patterns. Numbers in this lesson are **predictions under experimental conditions**, not fixed guarantees across all providers.

## 4. Distinguishing three concepts: fetch plan, query, and SQL statement

### 4.1. Fetch plan

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

This is part of the **default fetch plan** on the mapping. It tells the provider it **may defer** retrieving Customer state until the application needs it.

Or:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.customer
WHERE o.status = :status
```

This is a **per-query** fetch plan, requesting Customer to be loaded alongside returning Orders.

### 4.2. Query call in Java

```java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    )
    .getResultList();
```

This code is **one JPA query invocation**. It may produce one primary SQL SELECT, yet EAGER relationships or subsequent lazy accesses can generate additional SQL.

### 4.3. Executed SQL statements

A trace might look like:

```sql
SELECT o.id, o.order_code, o.customer_id, o.status, o.placed_at
FROM purchase_orders o;

SELECT c.id, c.customer_name
FROM customers c
WHERE c.id = ?;

SELECT c.id, c.customer_name
FROM customers c
WHERE c.id = ?;
```

That is **three SQL SELECTs** from one root query and two Customer loads in a specific scenario. A JPA provider may generate different aliases, JOINs, and SQL depending on mapping, database, and fetch strategy.

**Do not equate the number of `createQuery` calls in source code with the number of SELECT statements observed on JDBC.**

### 4.4. One SQL query can return many rows

```sql
SELECT o.*, l.*
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
WHERE o.id = ?;
```

Even though it is **one SQL statement**, a single Order with 100 Lines produces 100 result-set rows. Hibernate/JPA must deduplicate repeated Order columns across rows.

Therefore, metrics to distinguish include:

- Number of SQL statements.
- Number of database round-trips.
- Number of rows returned.
- Bytes transferred.
- Database execution time.
- Entity hydration time.
- Number of managed entities/collections.
- Memory and serialization time.

**Fewer SQL statements do not automatically mean lower cost or faster execution.**

## 5. EAGER and LAZY: load requirements, not SQL statement counts

### 5.1. EAGER is a load requirement, not synonymous with JOIN

Suppose we change the mapping:

```java
@ManyToOne(fetch = FetchType.EAGER)
@JoinColumn(name = "customer_id")
private Customer customer;
```

`EAGER` states that Customer must be ready according to the entity's eager fetch contract. However, the provider can fulfill it via:

```sql
-- Option A: join directly in the SQL loading Order.
SELECT o.*, c.*
FROM purchase_orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.id = ?;
```

or:

```sql
-- Option B: separate SQL to load Order then Customer.
SELECT o.*
FROM purchase_orders o
WHERE o.id = ?;

SELECT c.*
FROM customers c
WHERE c.id = ?;
```

Both approaches satisfy the Customer load requirement, yet **the SQL statement counts differ**.

### 5.2. EAGER cannot be used as a default N+1 optimization

If a root query returns 100 Orders with EAGER Customer, the provider may run the root query followed by additional SELECTs for Customers not yet in context. With many distinct Customers, this can lead to `1 + N`, despite the EAGER annotation.

In some configurations, `EntityManager.find` by primary key may use a JOIN, while JPQL `SELECT o FROM PurchaseOrder o` uses secondary selects to satisfy EAGER associations. Never switch `LAZY` to `EAGER` merely to "reduce query counts".

### 5.3. LAZY does not mean zero SQL

```java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    )
    .getResultList();

for (PurchaseOrder o : orders) {
    System.out.println(o.getCustomer().getName());
}
```

When `customer` is LAZY, calling `getCustomer().getName()` usually forces the ORM to load Customer state for uncached identities. With N distinct Customers and no cache, N secondary SELECTs can occur.

### 5.4. LAZY is a hint/capability, not an absolute rule

For many mappings, `FetchType.LAZY` is expressed by the spec as a hint; the provider is permitted to load eagerly. Actual deferral depends on:

- Proxies and bytecode enhancement.
- Association type and owning/inverse side.
- Effective query fetch plan.
- Provider and version.
- Entities already materialized.
- Graphs, custom fetch modes, and caches.

Therefore, **do not write tests like "LAZY must always produce exactly two SELECTs"** across all environments.

### 5.5. Reading the identifier differs from reading other attributes

A proxy for Customer may already know `id` from Order's foreign key, so `getCustomer().getId()` sometimes does not query the DB. However, `getCustomer().getName()` usually requires Customer state.

Do not rely on this ID getter behavior as a portable guarantee: proxies, enhancement, composite IDs, and providers may behave differently.

## 6. One `find` method, many SQL variants

### 6.1. Empty context, loading Order only

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 101L);
```

With Customer/Lines LAZY, an empty context, and cold caches, the provider can usually load Order in one SELECT. Yet that is **one scenario**, not the definition of `find`.

### 6.2. Context already holds Order

```java
PurchaseOrder a =
    em.find(PurchaseOrder.class, 101L);

PurchaseOrder b =
    em.find(PurchaseOrder.class, 101L);

System.out.println(a == b); // true in the same context.
```

The second `find` typically resolves from the L1 identity map without issuing another SELECT for Order. Observed counts may be:

```text
1st find: 1 SELECT
2nd find: 0 additional SELECTs
```

This illustrates **same API, same fetch mapping, yet SQL count changes with context state**.

### 6.3. Fresh context, yet L2 cache has data

If a shared second-level cache is enabled and Product/Order is validly cached, a `find` in a fresh context may also avoid querying the DB for the root entity.

Do not conclude that calling `em.clear()` before `find` forces a SQL SELECT: `clear` wipes L1, not necessarily L2.

### 6.4. `find` with a graph

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    101L,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

Requires importing `jakarta.persistence.EntityGraph` and `java.util.Map`. The graph requests Customer in the fetch plan. It **does not promise** the provider executes only one SQL statement; the provider may use joins or appropriate SELECTs to materialize the graph.

### 6.5. Takeaways for `find`

When measuring, record:

- Is the EntityManager fresh?
- Is the root entity already managed?
- Is the association target already in L1?
- Is shared cache enabled?
- Is there an entity graph or hint?
- Which getters are invoked **after `find`**?
- Over what span does the SQL logger collect statements?

There is no valid answer for SQL count without these conditions.

## 7. JPQL `JOIN FETCH`: requesting loading within the same query

### 7.1. Loading Order with Customer

```jpql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.status = :status
ORDER BY o.id
```

Code:

```java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "JOIN FETCH o.customer " +
        "WHERE o.status = :status " +
        "ORDER BY o.id",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

This statement requests fetching Customer in the root query. With simple mappings and no other EAGER relationships requiring separate loading, the provider can often execute a single SQL query with a JOIN.

### 7.2. INNER and LEFT FETCH JOIN

```jpql
JOIN FETCH o.customer
```

corresponds to an **inner fetch join**: if the association is optional and lacks a matching target, the root can be excluded.

```jpql
LEFT JOIN FETCH o.customer
```

preserves the root even when the association is absent, per left join semantics. In the sample entity where `customer` has `optional=false`, both generally select the same valid Orders; on optional relationships, however, join choice alters root results.

### 7.3. Fetch join is not an arbitrary child filter

```jpql
SELECT o FROM PurchaseOrder o
JOIN FETCH o.lines
```

aims to load the `lines` collection. In portable JPQL, a fetch join should not be used as a regular join alias to arbitrarily filter elements and then treat the collection as complete. For child conditions, use a separate join or a different query depending on the use case.

Example filtering Orders that have at least one Line with large quantity:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.quantity >= :minimum
)
```

If all Lines also need to be displayed, design a separate fetch step or suitable graph. **Filtering and fetching are two distinct responsibilities.**

### 7.4. JOIN FETCH does not guarantee one SQL for every need

Suppose the query fetch-joins Customer, yet code continues accessing `o.getLines()` on each Order. The `lines` collection stays LAZY unless fetched:

```java
for (PurchaseOrder o : orders) {
    System.out.println(o.getCustomer().getName());
    System.out.println(o.getLines().size());
}
```

The root SQL fetched Customer, yet each uninitialized `lines` collection can still trigger a SELECT. Therefore, check **every association the application actually touches**, not just one `JOIN FETCH` in JPQL.

## 8. To-many JOIN FETCH and row multiplication

### 8.1. One Order with multiple Lines

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

If an Order has three Lines, the SQL join can return three rows:

```text
order_id | order_code | line_id
---------+------------+--------
101      | ORD-101    | 1001
101      | ORD-101    | 1002
101      | ORD-101    | 1003
```

One SELECT contains multiple rows duplicating Order columns. The JPA provider can hydrate one managed Order and populate its collection with three OrderLines, yet row-reading cost still exists.

### 8.2. How many times does the same Order appear in the List?

With collection fetch joins, duplicate semantics in result lists differ across JPA/provider versions. A common JPQL expression to avoid duplicate roots is:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.id
```

In modern Hibernate versions, root duplicates from fetch joins may be deduplicated during materialization; even so, do not use that specific behavior as an excuse to ignore **SQL row multiplicity**.

### 8.3. DISTINCT does not erase join cost

`SELECT DISTINCT o` at the JPQL or SQL level helps control root duplicates, yet **the database still must produce/read rows corresponding to the Lines** so the ORM can initialize the collection.

If an Order has 100 Lines, the combined SQL query can repeat Order columns many times. Never conclude "a single-SQL JOIN FETCH is always cheaper than SELECT Order followed by SELECT Lines".

### 8.4. Fetching multiple collections can blow up

Suppose an Order has:

- 5 Lines.
- 4 PaymentRecords.

If fetch-joining both collections simultaneously:

```text
5 lines × 4 payments = 20 SQL rows for a single Order
```

Result-set rows can grow as the product of collection sizes. This is *Cartesian multiplication*, even though every JOIN has valid relational keys.

Some ORM/providers also impose limits on fetching multiple bag collections simultaneously. For example, Hibernate may throw `MultipleBagFetchException` under certain mappings; this is Hibernate-specific behavior, not a portable JPA exception.

### 8.5. Choosing appropriately

- Fetching one small collection on a detail page can be reasonable.
- With multiple large collections, consider selective loading via separate queries.
- If only Line counts are needed, use aggregates/projections rather than fetching all Lines.
- For reports, DTOs are generally better than deep entity graphs.
- Measure **rows/bytes/latency**, not just SELECT counts.

## 9. N+1: one list query and many per-root queries

### 9.1. Simple scenario

```java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    )
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
```

If there are N Orders, each with a lazy, uninitialized `lines` collection, the provider may execute:

```text
1 SELECT fetching N Orders
N SELECTs fetching Lines for each Order
--------------------------------
N + 1 SELECTs
```

With N = 10, a typical pattern is 11 SELECTs.

### 9.2. N+1 is a behavioral pattern, not a rigid formula

Actual SELECT counts can be lower if:

- Some collections are already initialized in L1.
- Batch fetching combines multiple collections into one SQL query.
- The provider uses SUBSELECT fetching.
- Caches hold related collections/associations.
- Code does not access every collection.
- The root query already fetched the collection under another plan.

N+1 describes the risk of **child loads scaling with N**, not a guarantee that running the snippet always issues literally N+1 queries.

### 9.3. Example for to-one

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder o : orders) {
    System.out.println(o.getCustomer().getName());
}
```

If 10 Orders belong to 10 distinct Customers, there can be 1 root SELECT + 10 Customer SELECTs. Yet if all 10 Orders belong to **the same Customer**, the L1 identity map can reduce secondary SELECTs for that Customer to **one**.

Instead of always writing `1 + N`, it is sometimes clearer to express SQL count in terms of **U = number of distinct association targets not yet in context**:

```text
1 Order SELECT + up to U Customer SELECTs for per-target lazy loads
```

Provider settings and caches can still alter this figure.

### 9.4. N+1 can hide inside the serializer

```java
return orderRepository.findAll();
```

If a controller returns entities directly to a JSON serializer, Jackson or another framework may invoke getters on `customer` or `lines` after the repository returns.

When the query runs, logs only show one SELECT. Later during serialization, associations are accessed and extra SQL fires.

If the persistence context stays open, this causes N+1 invisible within the repository snippet. If the context closed, it triggers lazy initialization errors instead of SELECTs.

**Measure until output is fully produced**, not merely through `getResultList()`.

## 10. Timing of SQL execution matters as much as count

### 10.1. LAZY and two distinct moments

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 101L);

// Moment A.
String code = order.getCode();

// Moment B.
int lineCount = order.getLines().size();
```

If `lines` is uninitialized:

- At A, reading `code` typically triggers no extra SQL.
- At B, calling `size()` may trigger a collection SELECT.

Depending on provider/collection optimizations, `size()` may sometimes use a count query without hydrating all elements, though that behavior must not be assumed portable across JPA.

### 10.2. Running the query does not mean the whole graph is loaded

```java
List<PurchaseOrder> orders =
    em.createQuery("SELECT o FROM PurchaseOrder o",
            PurchaseOrder.class)
      .getResultList();
```

After this line, only the query's effective eager requirements may have completed. Unaccessed lazy associations can still be pending.

### 10.3. Transaction boundaries

```java
PurchaseOrder order = loadOrder();

em.close();

order.getLines().size();
```

If the collection was not initialized, the provider may throw a lazy initialization error because the entity/context is detached/closed. This does not mean SQL was optimized to 0; it means **no context remains to perform lazy loading**.

A proper solution is to actively fetch/project required data **before the transaction ends**.

### 10.4. Open Session in View

Some Spring/Hibernate applications enable a mechanism keeping the persistence context open through the web layer, commonly called *Open Session in View*. This allows serializers to trigger lazy SELECTs outside the main business transaction.

It does not optimize N+1 by itself and can hide queries fired from controllers/views. Explicitly decide the application's transaction and fetch-plan policies instead of relying on framework defaults.

## 11. EntityGraph: specifying attributes to load

### 11.1. Creating a dynamic graph

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
        PurchaseOrder.class
    )
    .setParameter("status", OrderStatus.PAID)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

The graph requests Customer as part of the query's fetch plan. Although often executed via JOIN, **the graph does not guarantee a specific SELECT count**.

### 11.2. `fetchgraph` and `loadgraph`

Two standard hints:

```java
"jakarta.persistence.fetchgraph"
"jakarta.persistence.loadgraph"
```

Overview of differences:

- **Fetch graph:** attributes specified in the graph are requested eagerly; unlisted attributes follow fetch graph semantics, essentially lazy.
- **Load graph:** attributes in the graph are requested eagerly; unlisted attributes follow their default or mapping fetch type.
- The JPA provider may load **additional state** beyond the requested attributes, so do not treat a graph as an absolute minimum SQL/column promise.

This matters especially when an entity has default `EAGER` associations: `loadgraph` is not a tool to suppress them. `fetchgraph` expresses tighter load intent, yet actual runtime behavior must be verified per provider.

### 11.3. Graph with a collection

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer", "lines");
```

This plan requests Customer and Lines. The provider can use joins, secondary selects, or suitable strategies. If Lines has many elements, deep graphs can load more data than the screen requires.

### 11.4. Subgraph for a Line's Product

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<OrderLine> linesGraph =
    graph.addSubgraph("lines", OrderLine.class);

linesGraph.addAttributeNodes("product");
```

Requires importing `jakarta.persistence.Subgraph`. The graph expresses intent:

```text
PurchaseOrder
   |
   +-- lines
        |
        +-- product
```

It does not turn `lines` into a DTO collection or always force the ORM to run a single three-table SQL query. Statement count still depends on implementation, caches, and other associations.

### 11.5. Named entity graph

You can declare a named plan on the entity:

```java
@NamedEntityGraph(
    name = "PurchaseOrder.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
@Entity
public class PurchaseOrder {
    // ... fields as in the model above ...
}
```

Then:

```java
EntityGraph<?> graph =
    em.getEntityGraph("PurchaseOrder.withCustomer");

List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).setHint("jakarta.persistence.loadgraph", graph)
 .getResultList();
```

Named graphs help **reuse load intent**, not prove that SQL execution across every repository/query using the graph is identical.

## 12. Static fetch plans vs per-use-case fetch plans

### 12.1. Challenges of mapping-level EAGER

If declared:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

many use cases needing only the Order ID become bound by the mapping's eager requirement, unless overridden or adjusted using mechanisms supported by the provider under JPA.

For example, an API needing only:

```json
{"orderId": 101, "status": "PAID"}
```

If the query returns PurchaseOrder entities, the provider may still process eager associations even though the response never uses Customer.

### 12.2. Default orientation

A common design is:

- Consider `LAZY` for associations that can be deferred.
- Declare fetch plans where exact needs are known: queries, graphs, projections.
- Avoid fetching all collections by default.
- Avoid returning deep entity graphs directly from APIs when DTOs suffice.
- Use benchmarks/traces to confirm the actual execution strategy.

This is a **design guideline**, not a mandate that every application mark every association LAZY. Small entities with always-needed relationships may have valid reasons for EAGER.

### 12.3. Optimizing by screen

| Use case | Data needed | Commonly considered approach |
|---|---|---|
| Order list | ID, code, status, Customer name | DTO projection or to-one Customer fetch |
| Order detail | Order, Lines, Product names | Bounded graph/fetch join or two-step fetch |
| Monthly Order report | Count/SUM grouped by period | Aggregate DTO; no fetch graph |
| Old Order archive job | ID and status | Bulk DML if callbacks/lifecycle aren't needed |
| Edit Order form | Managed Order and required relations | Entity fetch plan matching write operation |

**A fetch plan is a tool for fulfilling the data a use case needs, not a contest to shrink SQL count to 1.**

## 13. DTO projections: eliminating the need for an entity graph

### 13.1. Lists needing only a few columns

If a list screen needs only `code` and `Customer name`, loading full `PurchaseOrder` and `Customer` entities is unnecessary.

```java
package com.example.shop.readmodel;

public record OrderRow(
    Long id,
    String code,
    String customerName
) {}
```

JPQL constructor projection:

```jpql
SELECT new com.example.shop.readmodel.OrderRow(
    o.id, o.code, c.name
)
FROM PurchaseOrder o
JOIN o.customer c
ORDER BY o.id
```

JPA returns DTOs containing the selected fields. No full managed Order and Customer objects need to be instantiated just to read two strings and an ID.

### 13.2. Why do DTOs prevent view-layer N+1?

```java
List<OrderRow> rows = em.createQuery(
        "SELECT new com.example.shop.readmodel.OrderRow(" +
        "o.id, o.code, c.name) " +
        "FROM PurchaseOrder o JOIN o.customer c " +
        "ORDER BY o.id",
        OrderRow.class
    )
    .getResultList();
```

The controller simply serializes `OrderRow`, which holds plain values and no lazy associations that could be touched accidentally afterward.

This does not guarantee every query is fast, yet it makes **loaded data boundaries** crystal clear.

### 13.3. Projections can still produce complex SQL

If a DTO needs 20 fields, multiple aggregates, and joins, the database still has to process them. Projections eliminate unnecessary entity materialization, while performance still depends on SQL and indexes.

### 13.4. DTOs do not become managed entities

`OrderRow` is an independent result object:

- Not managed by `EntityManager.contains` as an entity.
- Modifying the DTO does not auto-flush to the DB.
- Ideal for API read models.

Do not use DTO projections and expect entity callbacks, cascades, or dirty checking.

## 14. Batch fetching: consolidating many lazy loads into fewer SQL queries

### 14.1. Initial problem

With 40 Orders, each having an uninitialized `lines` collection, loading one collection at a time can generate:

```text
1 SELECT Orders
40 SELECT Lines
```

### 14.2. Hibernate `@BatchSize`

A Hibernate-specific configuration:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@org.hibernate.annotations.BatchSize(size = 20)
private List<OrderLine> lines = new ArrayList<>();
```

When one collection is accessed, Hibernate can group pending collections across multiple Orders into batches:

```sql
SELECT l.*
FROM order_lines l
WHERE l.order_id IN (?, ?, ?, ...);
```

The goal is reducing secondary SELECTs. In a 40-Order experiment, a batch size of 20 might yield a handful of SELECTs loading Lines instead of 40, yet **there is no portable formula "always equal to ceil(N / 20)"**: access order, caches, batch algorithms, batch styles, parameter limits, and context state all influence the count.

### 14.3. Batch fetching is not standard JPQL

`@BatchSize` is a Hibernate-specific annotation, not `jakarta.persistence`. Another provider may have a different batching mechanism or none at all.

Using this annotation requires noting the dependency, version, and testing on the real environment.

### 14.4. Larger batch sizes are not always better

With overly large batches:

- SQL statements carry many bind parameters.
- Databases may impose parameter limits or `IN` list caps.
- Large result sets consume more memory.
- Unused collections may be preloaded anyway.

Choose batch sizes based on workload and accessed associations, not simply the largest allowed number.

### 14.5. Batch fetching for to-one

Hibernate can also batch-load proxies for Customer/Product when accessed. As a result, a single `getCustomer().getName()` call may load several other Customers whose uninitialized proxies are held in the context.

Consequently, observed SQL count does not always equal the number of getters invoked.

## 15. Subselect fetching: another strategy

### 15.1. Concept

Instead of issuing multiple `SELECT ... WHERE order_id = ?`, an ORM can populate collections for a group of Orders via a subquery referencing the loaded Order set:

```sql
SELECT l.*
FROM order_lines l
WHERE l.order_id IN (
    SELECT o.id
    FROM purchase_orders o
    WHERE o.status = ?
);
```

This is illustrative SQL, not verbatim SQL Hibernate must generate.

### 15.2. Hibernate `@Fetch(SUBSELECT)`

A Hibernate-specific option:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@org.hibernate.annotations.Fetch(
    org.hibernate.annotations.FetchMode.SUBSELECT
)
private List<OrderLine> lines = new ArrayList<>();
```

When one collection is accessed, Hibernate can load the corresponding collections for the previously queried set of parents via a subselect.

### 15.3. When to be cautious?

Subselect fetching can help when an entire page/group of parents needs the collection, yet it risks pulling many unneeded children or relying on a broader parent set than expected.

It is **not a standard JPA feature** and not equivalent to a `JOIN FETCH`. Verify SQL, row counts, and transaction scope under real data.

### 15.4. Comparing strategies

| Strategy | Common signature | Trade-offs |
|---|---|---|
| Per-association lazy | N secondary SELECTs | Simple, carries N+1 risk |
| JOIN FETCH | One SQL with multi-table JOIN | Can multiply rows / Cartesian multiplication |
| Batch fetch | `WHERE id IN (...)` | Fewer SELECTs, needs batching configuration |
| Subselect fetch | Secondary SELECT based on parent set | Can load many collections per group |
| DTO projection | SELECT exact fields/columns needed | No managed entity graph |
| L2 cache | Some loads skip DB | Cache invalidation and freshness |

The table lists **common patterns**, not immutable SQL count rules.

## 16. Pagination and collection fetch joins

### 16.1. The problem

```java
List<PurchaseOrder> page = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "LEFT JOIN FETCH o.lines " +
        "ORDER BY o.id",
        PurchaseOrder.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

A single Order can produce multiple SQL rows from joining Lines. If the database applies `LIMIT 20` on joined rows, the root Order set can have truncated collections or fewer than 20 Orders.

### 16.2. Provider behavior

Some providers may:

- Paginate in memory rather than pushing limits into SQL when fetching collections.
- Log a warning or throw an error under strict settings.
- Use version/provider-specific strategies.

For example, Hibernate has a configuration to fail when paginating over collection fetch joins. Do not rely on a "single SQL + LIMIT 20" plan as guaranteed safe.

### 16.3. Two-step solution

**Step 1:** fetch the IDs of the exact 20 root Orders to display:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.placedAt DESC, o.id DESC
```

Apply `setFirstResult`/`setMaxResults` in this step.

**Step 2:** fetch needed data by ID:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

In code, preserve `ids` and sort results back into page order using the ID list, because `IN :ids` **does not preserve input ordering**.

### 16.4. Two SQL queries can beat one SQL query

The two-step approach issues **at least two primary SELECTs**, more than the single root query in simple cases. Yet it provides:

- Accurate root pagination.
- Collection loading strictly for Orders on the page.
- Avoidance of in-memory pagination over huge join sets.
- Controlled root count returned.

With EAGER associations or other lazy accesses, extra SQL may still occur. **Correct semantics and total cost outweigh the goal of "one SQL statement".**

### 16.5. Offset and changing data

Two-step pagination must also account for data changing between queries and across pages. For volatile reports or feeds, keyset pagination or appropriate snapshots may be required; choosing a fetch plan alone is not enough.

## 17. Caching: executed SQL also depends on pre-existing data

### 17.1. L1 cache / persistence context

```java
PurchaseOrder one =
    em.find(PurchaseOrder.class, 101L);

PurchaseOrder two =
    em.find(PurchaseOrder.class, 101L);
```

In the same context, `one == two` is normally true. The second call does not necessarily hit the DB because the root is already managed.

### 17.2. L2 / shared cache

JPA allows a shared cache with provider-specific configuration. A fresh context can serve entities from the shared cache when policy permits. Thus:

```text
A find call may:
  -> query the database
  -> or hit cache, issuing no root SELECT
```

To evaluate the SQL count of a fetch plan alone, control caching; otherwise measurements vary across runs.

### 17.3. Query cache

Some providers offer a dedicated query result cache. This is not a default portable feature across every JPA provider. A JPQL query can use cached results when configured, lowering SELECT count.

Even so, a cache hit does not mean all entities/associations are initialized; the provider may still load state for entity/cache misses.

### 17.4. Clearing L1 does not clear L2

```java
em.clear();
```

This detaches entities in the current context; it does not mean the `EntityManagerFactory`'s shared cache was wiped.

JPA cache API:

```java
emf.getCache().evictAll();
```

can be used in controlled experiments to clear cache entries if the provider supports caching. Never put `evictAll()` into production just for measurement or query tuning.

### 17.5. Bypassing cache when testing

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    101L,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
```

Requires importing `jakarta.persistence.CacheRetrieveMode`. The hint bypasses shared cache; it does not turn an entity **already managed in L1** into an unloaded entity. To guarantee a fresh read, use a new context or `refresh`, while accounting for transaction snapshots.

### 17.6. Do not use caching to disguise N+1

If an app is only fast on the second run because the shared cache is warm, cold starts or rarely accessed keys can still suffer severe N+1.

When benchmarking, separate results for:

- Cold context / cold cache.
- Warm L1.
- Warm L2 / query cache.
- Realistic requests with realistic cache-hit distributions.

**Caching can mask N+1 symptoms, not fix a flawed access pattern.**

## 18. Dirty checking and flush also emit SQL outside the fetch plan

### 18.1. Fetch plans only describe reads

If within a transaction the application modifies an entity:

```java
PurchaseOrder order =
    em.find(PurchaseOrder.class, 101L);

// Suppose the entity has a domain method changing status.
order.changeStatus(OrderStatus.PAID);
```

and then executes a query, the provider may flush pending changes before the SELECT depending on flush mode and consistency requirements.

The trace may contain:

```sql
UPDATE purchase_orders
SET status = ?
WHERE id = ?;

SELECT o.*
FROM purchase_orders o
WHERE o.status = ?;
```

If counting **all SQL statements** in the transaction, the UPDATE is an executed statement even though it is not a fetch query.

The `changeStatus` example assumes adding such a method for testing; the base sample entity only displayed getters.

### 18.2. INSERTs to obtain generated IDs

When seeding data, `persist` may trigger immediate INSERTs to obtain IDs depending on key generation strategy. If you start counters before fixture setup, observed SQL counts will include INSERTs, sequence calls, or metadata SELECTs unrelated to the fetch plan.

Therefore, when comparing fetch strategies, **prepare data beforehand and isolate the measurement window**.

### 18.3. FlushModeType.AUTO and COMMIT

Flush modes govern when the ORM synchronizes pending changes with the database. Do not set `COMMIT` merely to log fewer SQL statements if that breaks read-your-writes semantics.

Similarly, calling `em.flush()` manually emits needed UPDATE/INSERT SQL at a chosen moment, yet does not ensure related data is fetched in a single SELECT.

### 18.4. Distinguish counting SELECTs from counting all SQL

A test might ask:

- "How many **SELECTs** does this screen trigger?"
- "How many total **SQL statements** including INSERT/UPDATE/DELETE/SELECT?"
- "How many **round-trips**?"
- "How many **prepared statements** were created?"
- "How many **JPA queries** executed?"

These are different metrics. One statement may be prepared once and executed multiple times with varying parameters; JDBC batching can make round-trips differ from logical updates.

## 19. Measuring actual SQL via logging

### 19.1. Enabling SQL logs during development

For Hibernate 6 in Spring Boot, a common configuration is:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

`org.hibernate.SQL` logs SQL statements generated by Hibernate; `org.hibernate.orm.jdbc.bind` can display bind parameters on Hibernate 6.

Logger names in Hibernate 5 or other providers may differ. Check your actual version.

### 19.2. Beware of sensitive data

Bind logs can capture personal data, identifiers, and sensitive business fields. Enable `TRACE` only in controlled dev/test environments, redact protected fields, and never accidentally write passwords, tokens, or customer PII to production logs.

### 19.3. Extracting SQL within a request

A sample log trace:

```text
Hibernate:
  select ... from purchase_orders ...
Hibernate:
  select ... from customers where id=?
Hibernate:
  select ... from customers where id=?
Hibernate:
  select ... from order_lines where order_id=?
```

When analyzing:

1. Identify the root query.
2. Group SELECTs by entity/association.
3. Check whether WHERE uses single IDs or `IN` batches.
4. Determine whether SQL occurred inside the repository or when serializers accessed getters.
5. Check for duplicate SELECTs and why caches didn't serve them.
6. Correlate with a specific request/transaction to avoid mixing logs from other threads.

### 19.4. SQL logs do not inherently report row counts

SQL loggers typically print the **SQL text**, not total bytes or rows returned by the database in every configuration.

To compare JOIN FETCH vs multiple SELECTs on real cost, inspect database execution plans, driver metrics, datasource instrumentation, or specialized profilers.

### 19.5. SQL logging vs actual execution

Some loggers emit messages at prepare or dispatch time; accurate counts of **executions** should rely on JDBC/DB-layer instrumentation when high precision is needed. Do not treat log line counts as an exact metric if the framework/provider performs batching, reuse, or custom logging.

## 20. Hibernate Statistics: systematic observation

### 20.1. Enabling statistics

A Hibernate setting:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Or Hibernate property `hibernate.generate_statistics=true` depending on your project's bootstrap mechanism.

### 20.2. Reading from SessionFactory

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();

long before = statistics.getPrepareStatementCount();

List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder o : orders) {
    o.getCustomer().getName();
}

long after = statistics.getPrepareStatementCount();

System.out.println("Prepared statements delta = " +
    (after - before));
```

Requires importing `jakarta.persistence.EntityManagerFactory` if `emf` is used in the class.

### 20.3. Understanding metric names properly

`getPrepareStatementCount()` counts **prepared statements** as tracked by Hibernate statistics. It is a useful proxy for activity, yet **not strictly identical to DB execution count** under all statement-reuse/batching scenarios.

Other metrics:

- `getEntityLoadCount()`: entity load count as defined by Hibernate.
- `getEntityFetchCount()`: entity fetch count per statistics definition.
- `getCollectionFetchCount()`: collection fetch count.
- `getSecondLevelCacheHitCount()`: L2 cache hits.
- `getQueryExecutionCount()`: query executions tracked by Hibernate at query-statistics level.

**`getQueryExecutionCount()` is not total SQL SELECT count**: secondary association SELECTs and entity loads may not match query-level execution counts.

### 20.4. When should counters be reset?

`statistics.clear()` resets counters for easy observation in a test, yet statistics belong to `SessionFactory` and can be shared by **multiple threads/tests**. Clearing during parallel tests corrupts other tests' measurements.

In integration tests:

- Run serially or isolate `SessionFactory`/datasets.
- Start measuring after seed/flush/clear.
- Record baseline and delta.
- Keep query plans and data volumes identical across alternatives.
- Also inspect real SQL logs to see which statements were emitted.

### 20.5. Statistics are provider-specific

`SessionFactory`, `Statistics`, and `@BatchSize` are Hibernate APIs, **not portable Jakarta Persistence**. If using EclipseLink or another provider, choose provider-specific tooling or provider-agnostic datasource instrumentation.

## 21. Counting at the JDBC/DataSource layer

### 21.1. Why is instrumentation needed?

If the primary question is **"How many SQL SELECTs actually executed during this request?"**, a JDBC-level counter distinguishes statement executions far better than counting `createQuery` calls.

Practical options include:

- A DataSource proxy capable of counting SQL statements by type.
- P6Spy or appropriate JDBC monitoring tools.
- APM/driver tracing instrumentation.
- Database-side metrics.
- Hibernate SQL logs paired with statistics.

Library names, versions, and exact APIs depend on environment; this is not a standard capability directly offered by JPA `EntityManager`.

### 21.2. Measuring the right interval

Test procedure:

```text
[Seed fixtures and commit]
       |
[Fresh EntityManager; explicit cache policy]
       |
[Start JDBC counter]
       |
[Run root query]
       |
[Access exact getters required by use case]
       |
[Map to DTO / serialize if in scope]
       |
[Stop counter]
       |
[Classify SELECT/INSERT/UPDATE/DELETE and report]
```

If you only count up to `getResultList()` while the UI accesses lazy getters afterward, the test misses crucial SELECTs.

### 21.3. Query-count tests verify concrete behavior

Pseudocode example with a hypothetical recorder wrapper:

```java
// Pseudocode: SqlRecorder provided by project/test utilities.
sqlRecorder.reset();

List<OrderRow> rows =
    orderReadService.listPaidOrders();

long selects = sqlRecorder.selectExecutionCount();

assertTrue(selects <= expectedBudget);
```

`SqlRecorder` here is **not a standard JPA class**. A real integration test must set up suitable datasource instrumentation.

A reasonable SQL budget must align with:

- Mapping configuration and provider/version.
- Number of distinct entities and associations.
- Cache state.
- Service access pattern.
- Query style (DTO/fetch).
- Transaction boundaries.
- Desired test stability.

### 21.4. Do not turn budgets into arbitrary expectations

An `assertEquals(1, sqlCount)` check can be overly brittle if a provider legitimately needs an extra query, or overly lax if a JOIN returns a million rows. Combine:

- Output correctness.
- Bounding query growth as N scales.
- Measured latency and row counts.
- Explicit documentation of measurement scope.

For instance, asserting that SELECT count **does not grow linearly with Order count** expresses anti-N+1 goals better than a single exact magic number.

## 22. Experiment table: same use case, multiple fetch plans

Suppose we need to render **10 Orders, 10 distinct Customer names, and Line count per Order**, starting with cold context and caches.

| Implementation | Fetch plan | Observable SQL | Warning |
|---|---|---|---|
| `SELECT o` then read Customer, Lines | Both associations LAZY | Root + Customer and Lines loads, potentially near `1+10+10` | N+1 across two relationship types |
| `JOIN FETCH o.customer` then read Lines | Customer joined, Lines LAZY | Joined root + Lines SELECTs | Still N+1 on collection |
| `JOIN FETCH o.lines` then read Customer | Lines joined, Customer LAZY | Joined root + Customer SELECTs | Many SQL rows due to Lines join |
| EntityGraph customer + lines | Requests loading both | Provider chooses join/secondary selects | No single-SQL promise |
| Batch fetch Lines | Lines LAZY with batching | Root + a few batched Lines SELECTs | Requires provider config |
| DTO for code, name, Line count | No managed Order graph returned | One aggregate query or designed queries | Different query shape/aggregate |
| Two-step IDs + fetch | Paginate IDs then fetch collection | At least two primary SELECTs; possibly more | More accurate root pagination |

**Numbers only illustrate patterns**. With 10 Orders across 2 Customers, cache hits, or accessing only some Lines, SQL counts differ significantly. Answering "which fetch plan generates fewer SQL statements" requires fixing the **dataset and access pattern** first.

## 23. A step-by-step hands-on experiment

### 23.1. Prepare the dataset

Create:

- 20 PAID PurchaseOrders.
- Each Order has a distinct Customer.
- Each Order has 3 OrderLines.
- Each Line has a Product; Product IDs may repeat.
- Commit fixtures before measuring.

Screen goal: render `orderCode`, `customerName`, and `lineCount`.

### 23.2. Version A: entity query and lazy access

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "WHERE o.status = :paid ORDER BY o.id",
    PurchaseOrder.class
).setParameter("paid", OrderStatus.PAID)
 .getResultList();

List<String> output = new ArrayList<>();

for (PurchaseOrder o : orders) {
    output.add(
        o.getCode() + " | " +
        o.getCustomer().getName() + " | " +
        o.getLines().size()
    );
}
```

Requires importing `java.util.ArrayList` and `java.util.List`.

With a provider loading one association at a time, you may see a root SELECT, multiple Customer SELECTs, and multiple Lines SELECTs. Observation is required because caching/batching can change the numbers.

### 23.3. Version B: fetch-join Customer

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o " +
    "JOIN FETCH o.customer " +
    "WHERE o.status = :paid ORDER BY o.id",
    PurchaseOrder.class
).setParameter("paid", OrderStatus.PAID)
 .getResultList();
```

Use the same rendering logic as A. Compare:

- Customer SELECT count.
- Lines SELECT count.
- Query and render duration.
- Order/root row count.

If Lines remains lazy, B solves only part of the access graph.

### 23.4. Version C: DTO projection

Define:

```java
public record OrderListRow(
    Long id,
    String code,
    String customerName,
    Long lineCount
) {}
```

Query:

```jpql
SELECT new com.example.shop.readmodel.OrderListRow(
    o.id, o.code, c.name, COUNT(l.id)
)
FROM PurchaseOrder o
JOIN o.customer c
LEFT JOIN o.lines l
WHERE o.status = :paid
GROUP BY o.id, o.code, c.name
ORDER BY o.id
```

The query returns each Order with its Line count. Since results are DTOs, rendering needs no lazy loading of Lines merely to compute size.

### 23.5. Fair comparison

Measure all three versions under identical conditions:

1. Same 20 Orders and 3 Lines per Order.
2. Same rendered attributes.
3. Same cache policy.
4. Fresh context per measurement.
5. Keep fixture inserts out of the counter.
6. Measure until output is completely built.
7. Record SQL count, rows, latency, and memory.
8. Do not let version A's first run accidentally warm the cache for version B.

**A plan with more SELECT statements can still run faster on a given dataset; one big JOIN can still perform worse than several small batches.**

## 24. Actual SQL does not always look like JPQL

### 24.1. SQL aliases and JOINs

JPQL:

```jpql
SELECT o FROM PurchaseOrder o JOIN FETCH o.customer
```

SQL may carry provider-generated aliases:

```sql
SELECT o1_.id, o1_.order_code, c1_.id, c1_.customer_name, ...
FROM purchase_orders o1_
JOIN customers c1_ ON c1_.id = o1_.customer_id;
```

Do not rely on specific SQL aliases as a contract across provider versions.

### 24.2. Secondary SELECTs for eager associations

JPQL has no JOIN FETCH, yet entity mappings specify EAGER. The provider must still honor eager requirements; some setups run secondary SELECTs. Thus inspecting JPQL for a single `FROM` is insufficient.

### 24.3. SQL to check FK/proxy/optional associations

Some providers issue extra queries to determine whether a nullable or inverse-side association exists, especially on `@OneToOne` mappings without the FK or without enhancement. Statement counts can change depending on mapping style.

### 24.4. Inheritance

Entities using `JOINED` inheritance may join subclass tables or run extra queries per provider rules. Do not assume fetch SQL from a flat entity stays unchanged after switching to inheritance mapping.

### 24.5. Query hints

Hints like cache bypass, fetch size, graphs, and provider-specific fetch modes can influence the plan, yet no standard hint means "execute strictly one SELECT in every situation".

## 25. Batch queries and better access paths for lists

### 25.1. Avoid looping `find` per ID when you can query an ID set

Example:

```java
for (Long id : ids) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);
    // ...
}
```

For N IDs absent from context/cache, this can generate N Order SELECTs.

If a set of Orders is needed:

```java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o " +
        "WHERE o.id IN :ids",
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
```

Querying an ID set reduces root statements, though an empty `IN :ids` must be handled in the service and results **do not preserve the input ID order**.

### 25.2. Needs and data determine the winner

If `ids` has just one element and the entity is already cached, `em.find` may issue zero SELECTs. Hence `IN` is not automatically faster in every scenario.

### 25.3. Choosing a strategy per screen

- Need 20 parents plus one to-one Customer: consider to-one fetch join or DTO.
- Need 20 parents plus multiple large to-many collections: consider two-phase queries or batch fetching.
- Need only child counts: aggregate projection instead of collection fetching.
- Need to edit one parent: managed entity in a command transaction.
- Need high-volume streaming: projections/batches with proper persistence context management.

## 26. Diagnosing common false conclusions

| False conclusion | Why it is wrong | How to verify or fix |
|---|---|---|
| "One `createQuery` = one SQL." | EAGER or lazy accesses emit secondary SELECTs | Measure full flow through output |
| "EAGER always uses a JOIN." | Providers can run secondary SELECTs | Inspect actual SQL |
| "LAZY never loads relationships." | Getters can trigger SQL | Trace access patterns |
| "LAZY always causes N+1." | Join fetch, batching, caching, subselect change behavior | Check configuration and SQL |
| "`find` always queries the DB." | L1/L2 can serve the entity | Test cold and warm contexts/caches |
| "`clear` forces every entity to read from DB." | Shared L2 cache may still serve | Check cache policy |
| "EntityGraph guarantees strictly one SELECT." | Graphs describe attributes to fetch, not statement counts | Measure provider/dataset |
| "A graph specifying one field forbids loading others." | Providers may fetch extra state | Understand fetchgraph/loadgraph semantics |
| "Collection JOIN FETCH has no N+1 so it is always fast." | Row multiplication adds row/memory overhead | Compare rows, bytes, and latency |
| "`DISTINCT` removes all join cost." | Database still processes many child rows | Inspect execution plan |
| "One Order with many Lines returns one SQL row." | 1-n JOIN duplicates parent columns | Observe result set |
| "Fetching two collections grows only as sum of children." | Can scale as the product of collection sizes | Check Cartesian multiplication |
| "Collection fetch join + pagination is always right." | SQL LIMIT can apply to joined rows | Two-step ID pagination |
| "`getLines().size()` is always a memory read." | Lazy collections can emit SQL | Measure past the getter |
| "Set EAGER everywhere to optimize." | Over-fetching; secondary SELECTs and N+1 | Pick fetches per use case |
| "No extra SQL inside repository means no N+1." | Serializers/views may call getters | Instrument the whole request |
| "Hibernate `queryExecutionCount` = SQL count." | Query-level stats exclude some loads | Check prepared counts/JDBC instrumentation |
| "Prepared count always equals execute count." | Preparation, reuse, and batching differ | Instrument actual JDBC executions |
| "Counting 1 SELECT means good." | That SELECT might return millions of rows | Measure rows, bytes, time |
| "DTOs are always faster than managed entities." | Depends on SQL shape, indexes, and data | Benchmark real workloads |
| "A cold-cache test represents production." | Cache hits and request distributions vary | Measure cold/warm and prod metrics |
| "Lazy associations still load fine after transaction." | Detached entities/closed context fail | Fetch/project before boundary |
| "Low SQL count means no locking issues." | Query may hold locks long or wait on DB | Measure latency/locks/plans |
| "Same JPQL generates identical SQL on all DBs." | Providers/dialects/versions/hints differ | Log on target DB |

## 27. Workflow for selecting and verifying a fetch plan

### Step 1 — Define the output

Write down exactly which fields the UI/service needs:

```text
Order list item:
  - order.id
  - order.code
  - order.status
  - customer.name
  - lineCount
```

Do not pick a fetch graph before understanding the output.

### Step 2 — Identify cardinality

Relationships:

- Order → Customer: to-one.
- Order → Lines: to-many.
- Line → Product: to-one.

To-many fetch joins risk heavy row multiplication; to-one joins usually avoid 1-n multiplication when foreign keys are valid.

### Step 3 — Choose query shape

Options include:

- Root entity + fetch join.
- Entity graph.
- Two-step ID/child fetches.
- Batch/subselect lazy fetching.
- DTO projection with joins/aggregates.

### Step 4 — Choose transaction boundaries

Know:

- Is data rendered inside or outside the transaction?
- Is EntityManager open during serialization?
- Is an extended context used?
- Is L2 cache active?

### Step 5 — Set up instrumentation

Configure representative data, explicit cache state, SQL logging/Statistics/JDBC counters, and start/stop measurement markers.

### Step 6 — Run the full flow

Do not stop measuring right after `getResultList` when callers access associations afterward.

### Step 7 — Compare both SQL count and data cost

Record:

```text
SQL SELECT count
SQL row count
JDBC/database latency
Hydration/serialization time
Heap/memory
Entity/collection loads
Cache hits/misses
```

### Step 8 — Tune minimally as needed

Adjust fetch plans/annotations only for measured bottlenecks; do not turn one rare endpoint into a massive EAGER graph applied system-wide.

### Step 9 — Verify correctness

Optimization must not drop children, break pagination, duplicate roots, or leak lazy exceptions. Correctness is independent of SQL count.

### Step 10 — Monitor in production

Test measurements never fully substitute for production workloads. Larger data, warm caches, and real network latency can shift comparisons.

## 28. Practice exercises

### Exercise 1 — One `find` vs two `find` calls

Create Order ID 101 and its Customer. Within the same EntityManager:

```java
PurchaseOrder first =
    em.find(PurchaseOrder.class, 101L);

PurchaseOrder second =
    em.find(PurchaseOrder.class, 101L);
```

Record SQL counts for each call and explain the role of the L1 identity map. Then open a new EntityManager and repeat.

### Exercise 2 — EAGER is not JOIN

Create a mapping variant setting `Order.customer` to EAGER. Compare:

1. `em.find(PurchaseOrder.class, id)`.
2. JPQL `SELECT o FROM PurchaseOrder o`.

Record actual SQL, especially secondary SELECTs. Do not predict query counts solely from annotations.

### Exercise 3 — N+1 to-one

Create 20 Orders with 20 distinct Customers. Query the Order list, then read `o.getCustomer().getName()`.

Count root SQL and Customer SQL. Repeat when all 20 Orders belong to only 2 Customers; explain why SELECT counts can change.

### Exercise 4 — Collection N+1

Create 20 Orders, 3 Lines each. Query Orders then call `getLines().size()` on all of them.

Measure SQL and try switching to JPQL fetch join. Compare SELECT counts with the number of joined rows returned.

### Exercise 5 — EntityGraph

Create one graph specifying `customer` and another specifying `customer` plus `lines`. Execute the same root JPQL.

Check which getters trigger additional SQL and explain why graphs do not guarantee "one SQL".

### Exercise 6 — Fetchgraph and loadgraph

Create a mapping with a default EAGER association, then apply both `jakarta.persistence.fetchgraph` and `jakarta.persistence.loadgraph`.

Observe SQL on the target provider and describe the semantic difference between the two graph modes. Distinguish graph requirements from extra state the provider may fetch.

### Exercise 7 — Read-only DTO

Build `OrderRow` with ID, code, and Customer name. Return DTOs via JPQL constructor expression.

Compare with an entity query + calling `getCustomer().getName()`. Measure SQL, managed entity count, and column data read.

### Exercise 8 — COUNT instead of fetching collections

A screen only displays `Order.code` and Line count. Compare:

- Fetching `o.lines` then calling `size()`.
- JPQL `LEFT JOIN o.lines l GROUP BY ... COUNT(l.id)` returning a DTO.

Explain why fetching full Lines can be wasteful for a single number.

### Exercise 9 — BatchSize

If using Hibernate, add `@BatchSize(size = 10)` to `lines`. With 50 Orders, read all Lines.

Observe `WHERE order_id IN (...)` SQL, SELECT counts, and bind parameter counts. Do not assume the result is always literally `1 + ceil(50/10)`.

### Exercise 10 — SUBSELECT

With Hibernate, try `@Fetch(FetchMode.SUBSELECT)` on Lines, load 20 Orders, and access one collection.

Observe how the provider loads the parent set's collections and the total child rows. Compare with BatchSize.

### Exercise 11 — Collection fetch join and pagination

Create 30 Orders with varying Line counts. Try fetch-joining Lines combined with `setMaxResults(10)`.

Observe provider warnings/behavior. Redesign with an ID query followed by collection fetch, verifying exact 10 root Orders and complete Lines.

### Exercise 12 — Multiple collections

Simulate an Order with 5 Lines and 4 PaymentRecords. Try fetch-joining both collections if provider/mapping allows.

Count SQL rows and analyze `5×4` multiplication risk. Propose a two-query or suitable read-model design.

### Exercise 13 — L1/L2 cache

Run the same query in:

1. Fresh context, cold cache.
2. Same context after a prior load.
3. Fresh context, populated shared cache.
4. Fresh context with cache bypass applied.

Record SELECT counts and note that `clear` only affects L1.

### Exercise 14 — Hibernate statistics

Enable `hibernate.generate_statistics`, recording deltas for `getPrepareStatementCount`, `getEntityLoadCount`, and `getCollectionFetchCount` for one use case.

Explain why `queryExecutionCount` does not necessarily equal JDBC SELECT count and why global `SessionFactory` counters are awkward in parallel tests.

### Exercise 15 — Request-level query count

Wrap the datasource with a SQL execution counter and invoke an endpoint whose JSON serializer touches lazy associations.

Compare SELECT count measured **only at the repository method** vs **across the whole request**. Identify which queries fire during serialization.

### Exercise 16 — Practical optimization

For a screen of 50 Orders, 10 Lines each, with some repeated Products, evaluate three approaches:

1. Entity query + lazy.
2. JOIN FETCH Customer and Lines.
3. DTO projection / two-step pagination.

Build a table recording SELECT count, SQL rows, total time, memory, and pagination correctness. Choose based on total cost, not SQL count alone.

## 29. Conclusion: reading the fetch plan and measuring SQL complement each other

**A fetch plan expresses what data is needed and how the ORM is instructed to load it; SQL statement count is the observed runtime behavior under a specific provider, context, cache, dataset, and access pattern.** `EAGER` does not default to JOIN, `LAZY` does not mean zero SELECTs, `EntityGraph` does not guarantee one SQL statement, and one `createQuery` call does not equal one database round-trip.

A fetch join query can reduce N+1 while increasing rows and bytes transferred; batch fetching can turn N secondary SELECTs into a few queries; DTO projections can eliminate graph materialization altogether; caching can make SQL vanish in a single run without fixing a flawed access design.

When optimizing, **define output → pick query shape/fetch plan → run the entire flow → measure executed SQL along with rows, latency, and memory → verify results**. Especially with to-many associations, pagination, serializers, and transaction boundaries, **fewer SELECTs do not automatically mean a faster, more accurate, or safer solution**.

Most importantly: **do not deduce SQL statement counts from annotations or a single Java line; measure actual execution behavior under the exact scope and data conditions your application uses.**
