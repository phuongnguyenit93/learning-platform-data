# Avoiding Row Multiplication When Fetching Multiple Collection Associations

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Performance

A JPA application can cut SQL statement count from hundreds down to just one by using `JOIN FETCH`. However, **fewer SQL queries does not automatically mean less data transferred or faster execution**. When a parent entity has multiple independent collection associations—such as `PurchaseOrder.lines` and `PurchaseOrder.shipments`—fetch-joining both collections simultaneously can cause **row multiplication** (often called a *Cartesian product* across child collections per parent).

For example, if an order contains **10 order lines** and **8 shipments**, a query joining both collections can produce **80 SQL rows** for just **1 order**, **10 order lines**, and **8 shipments**. If loading 100 orders of similar shape, the database may have to process/transfer roughly **8,000 rows**, whereas the logical data consists only of 100 orders + 1,000 order lines + 800 shipments.

In Hibernate, there is also an important error: simultaneously fetching multiple collections mapped with **bag semantics** can throw `MultipleBagFetchException`. Even if the error is avoided by mapping as a `Set` or indexed `List`, **row multiplication still exists**; changing the collection type does not cure the performance problem by itself.

This lesson shows how to identify, measure, and solve these issues in JPA/Hibernate, especially when combined with **pagination, DTO projections, batch fetching, subselect fetching, and loading via multiple queries within the same persistence context**.

Examples are based on Jakarta Persistence (`jakarta.persistence.*`), JPQL, and selected Hibernate ORM extensions. Whenever behavior depends on Hibernate version, the lesson explicitly states so rather than claiming it as a portable JPA guarantee.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the **N+1 query problem** from **row multiplication when `JOIN FETCH`ing multiple collections**.
2. Explain why two independent `@OneToMany` relationships produce roughly the product of their element counts in rows.
3. Estimate SQL row counts before choosing a fetch plan.
4. Distinguish **SQL rows** from **Java entity instances** and collection elements.
5. Understand why `DISTINCT` can deduplicate entity references in the result list yet does not eliminate SQL `JOIN` cost.
6. Distinguish Hibernate's `MultipleBagFetchException` from row explosion itself.
7. Understand bags, `Set`s, `List`s with order columns, and the limits of each choice.
8. Know why you should not change `List` to `Set` merely to "make the exception go away".
9. Use `JOIN FETCH` on one collection paired with secondary queries for the remaining collection.
10. Leverage the first-level cache / persistence context to merge multiple loads of the same parent entity.
11. Design an approach that **pages IDs first and loads the graph afterward**.
12. Preserve accurate pagination order when the second query uses `WHERE id IN :ids`.
13. Avoid fetch-joining a collection directly with `setFirstResult`/`setMaxResults` without understanding its limitations.
14. Understand Hibernate's `hibernate.query.fail_on_pagination_over_collection_fetch` setting.
15. Explain `@BatchSize`, `hibernate.default_batch_fetch_size`, and batch-fetching trade-offs.
16. Understand Hibernate's `@Fetch(FetchMode.SUBSELECT)` and its memory/session scope limits.
17. Distinguish `@EntityGraph` from `JOIN FETCH` regarding fetch-plan intent vs. SQL row count.
18. Use DTO projections and multiple flat queries to avoid data multiplication.
19. Avoid N+1 when assembling a response DTO containing multiple collections.
20. Use `EXISTS` to filter parents by children without unnecessarily expanding parent rows.
21. Understand the impact of `@ManyToOne`, single-valued relationships, and nested relationship chains.
22. Measure SQL statement count, row count, bytes transferred, entity loads, and latency rather than timing alone.
23. Write integration tests with fixtures that verify child record counts after loading.
24. Spot risks from dirty collections, duplicate objects, and `equals`/`hashCode` when using `Set`.
25. Design fetch plans matching list endpoints, detail endpoints, reports, and exports.
26. Recognize when to use aggregate queries, pagination, or dedicated read models instead of loading full object graphs.
27. Evaluate consistency across multiple queries within a transaction.
28. Distinguish entity graph loading from the actual full data needs of an API.

---

## 2. Example Model: One Order, Two Independent Collections

Suppose a domain:

```text
                  PurchaseOrder
                  id, code, status
                     /      \
                    /        \
                   v          v
              OrderLine     Shipment
              id, sku       id, trackingNo
              quantity      carrier
```

Relationships:

- A `PurchaseOrder` has many `OrderLine`s.
- A `PurchaseOrder` has many `Shipment`s.
- Each `OrderLine` belongs to exactly one `PurchaseOrder`.
- Each `Shipment` belongs to exactly one `PurchaseOrder`.
- `OrderLine` and `Shipment` **have no positional one-to-one correspondence**. For example, line #1 is not exclusively tied to shipment #1.

The last point is central. These two collections are **two independent dimensions**, so joining across both forces SQL to emit every `(line, shipment)` combination per order.

### 2.1. A Small Dataset

```text
PurchaseOrder #42: PO-2026-042

OrderLine:
  L1: SKU-A, qty=2
  L2: SKU-B, qty=1
  L3: SKU-C, qty=4

Shipment:
  S1: DHL, tracking=DH-001
  S2: UPS, tracking=UP-002
  S3: DHL, tracking=DH-003
  S4: VNPOST, tracking=VN-004
```

The business data comprises **1 Order + 3 Lines + 4 Shipments = 8 logical objects**.

If SQL joins both collections simultaneously, the result row count is not 8.

---

## 3. How Does SQL Row Multiplication Occur?

An illustrative join:

```sql
SELECT
    o.id AS order_id,
    o.code,
    l.id AS line_id,
    l.sku,
    s.id AS shipment_id,
    s.tracking_no
FROM purchase_orders AS o
LEFT JOIN order_lines AS l
       ON l.order_id = o.id
LEFT JOIN shipments AS s
       ON s.order_id = o.id
WHERE o.id = 42
ORDER BY l.id, s.id;
```

Rows:

| Order | Line | Shipment |
|---|---|---|
| #42 | L1 | S1 |
| #42 | L1 | S2 |
| #42 | L1 | S3 |
| #42 | L1 | S4 |
| #42 | L2 | S1 |
| #42 | L2 | S2 |
| #42 | L2 | S3 |
| #42 | L2 | S4 |
| #42 | L3 | S1 |
| #42 | L3 | S2 |
| #42 | L3 | S3 |
| #42 | L3 | S4 |

**12 SQL rows**, because:

\[
3\ \text{lines} \times 4\ \text{shipments} = 12\ \text{rows}
\]

The Order's columns repeat 12 times; each Line appears 4 times; each Shipment appears 3 times.

### 3.1. Why Is It Called a Cartesian Product?

For each order, `order_lines` and `shipments` are joined independently via `order_id`. Combinatorially, each Line pairs with every Shipment belonging to that order. This is not an SQL optimizer bug; SQL faithfully evaluates the requested `JOIN` relation.

### 3.2. What If There Are No Children?

With `LEFT JOIN`, if a collection is empty, a NULL-extended group is still used to preserve the parent. For a parent with:

- 0 Lines, 4 Shipments: usually 4 rows.
- 3 Lines, 0 Shipments: usually 3 rows.
- 0 Lines, 0 Shipments: usually 1 row.
- 3 Lines, 4 Shipments: 12 rows.

We can estimate:

\[
R_{\text{parent}} \approx
\max(1,\lvert Lines\rvert)
\cdot
\max(1,\lvert Shipments\rvert)
\]

This formula considers two **simple, independent `LEFT JOIN`s**, without extra filters, `DISTINCT`, aggregation, or other complex relationships.

### 3.3. Same Total Child Entities, Very Different Cost

| Lines | Shipments | Two `LEFT JOIN`s | Total child objects |
|---:|---:|---:|---:|
| 1 | 1 | 1 row | 2 |
| 3 | 4 | 12 rows | 7 |
| 10 | 8 | 80 rows | 18 |
| 100 | 100 | 10,000 rows | 200 |
| 1,000 | 50 | 50,000 rows | 1,050 |

**Linear growth in each collection turns into multiplicative growth when joining both.**

---

## 4. Cost Is Not Only in the Number of Java Objects

A Hibernate persistence context has an identity map, so an entity with ID #42 is materialized into one managed instance within the context. That does not stop the database from generating and transferring the joined rows.

### 4.1. Separate Three Quantities

1. **SQL result rows:** number of rows returned on the JDBC result set.
2. **Entity instances:** number of entities actually managed by the persistence context.
3. **Collection members:** number of logical elements inside `lines` and `shipments`.

When joining two collections:

```text
SQL result rows:    12
Unique Order:        1
Unique OrderLines:   3
Unique Shipments:    4
```

If the provider handles deduplication per the mapping, the result graph may have the right entity counts while still paying the full cost of processing 12 rows.

### 4.2. Sources of Cost

- The database must read, join, sort, or hash rows according to the execution plan.
- The JDBC driver receives more rows and bytes.
- Parent values repeat, including wide columns.
- The ORM must read every row, compare entity keys, and assemble association state.
- Temporary memory holds row buffers, collection loading state, and results.
- Network/serialization costs rise.
- GC pressure and hydration CPU can increase.
- When many orders are processed, request latency can spike unpredictably.

### 4.3. Why SQL Statement Count Can Mislead

A request with **1 SQL `SELECT` loading 100,000 rows** can be heavier than a request with **3 SQL `SELECT`s totaling 2,000 rows**.

The goal is not **the fewest SQL statements**, but **the right data, at the right consistency level, for an acceptable total cost**.

---

## 5. N+1 and Row Multiplication Are Two Ends of the Fetch Problem

### 5.1. N+1

One query fetches N orders:

```jpql
SELECT o FROM PurchaseOrder o
ORDER BY o.id
```

Then:

```java
for (PurchaseOrder order : orders) {
    order.getLines().size();
}
```

If collections are `LAZY` and no batch/cache optimization applies, N additional `SELECT`s may fire to load Lines.

```text
1 SELECT orders
N SELECT order_lines by order_id
--------------------------------
N+1 statements
```

### 5.2. Fetch-Joining Multiple Collections

Developers react by fetching everything:

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.shipments
```

`SELECT` count may drop, yet:

- SQL rows grow by the product of collection sizes.
- Hibernate may reject it when both are bags.
- Paginating a collection fetch can become inaccurate or run in memory.

### 5.3. Find a Middle Ground Between the Extremes

A generally better solution:

```text
1 SELECT page orders
1 SELECT lines for those order IDs
1 SELECT shipments for those order IDs
--------------------------------------
3 SQL queries, no lines × shipments multiplication
```

Or batch/subselect fetching reduces `SELECT` count without joining everything.

---

## 6. Sample Entities: PurchaseOrder

The following examples use a simple entity mapping.

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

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

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "status", nullable = false)
    private String status;

    @Version
    private long version;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<Shipment> shipments = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getCode() { return code; }
    public Instant getCreatedAt() { return createdAt; }
    public String getStatus() { return status; }
    public List<OrderLine> getLines() { return lines; }
    public List<Shipment> getShipments() { return shipments; }
    public long getVersion() { return version; }
}
```

With Hibernate and a `List` mapping lacking a persistent order index, collections can have **bag semantics**. The Java type `List` does not guarantee Hibernate stores order in the database.

### 6.1. OrderLine

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
```

### 6.2. Shipment

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "shipments")
public class Shipment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "tracking_no", nullable = false)
    private String trackingNumber;

    protected Shipment() {}

    public Long getId() { return id; }
    public PurchaseOrder getOrder() { return order; }
    public String getTrackingNumber() { return trackingNumber; }
}
```

### 6.3. Who Owns the Relationship?

In both collections, `mappedBy = "order"` indicates the child side holds `@ManyToOne order` and the foreign key. In this demo, we focus on reads; when building full APIs to create orders/lines/shipments, helper methods are needed to keep both in-memory sides consistent along with proper transactions/`cascade`.

### 6.4. Examples Require Fixture Data

The sample entity code omits public constructors for adding children in each snippet; fixtures can be created via repository factories, test builders, SQL setup, or appropriate domain constructors in a real project. The performance concepts do not depend on how data is seeded.

---

## 7. Logical DDL and Baseline Indexes

An illustrative schema:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(80) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);

CREATE TABLE shipments (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    tracking_no VARCHAR(120) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);

CREATE INDEX idx_order_lines_order_id
    ON order_lines(order_id);

CREATE INDEX idx_shipments_order_id
    ON shipments(order_id);

CREATE INDEX idx_orders_status_created_id
    ON purchase_orders(status, created_at, id);
```

The DDL omits specific ID generation; the provider/DBMS can use IDENTITY/sequences per dialect. FK indexes help `WHERE order_id IN (...)` queries and joins by parent ID, yet **do not make result multiplication vanish**.

### 7.1. Indexes Improve I/O, Not Logical Combination Count

Even when every child table is well indexed, 3 Lines × 4 Shipments still has 12 combinations. The optimizer may execute faster, yet cannot turn 12 distinct tuples into 7 rows while preserving the original projection.

---

## 8. JOIN FETCHing One Collection: When Is It Reasonable?

JPQL:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

If Order #42 has 3 Lines, the SQL result typically has about 3 rows for this parent.

This is a useful way to load a needed part of an aggregate when child counts are small and a single detail fetch query is bounded.

### 8.1. Why `SELECT DISTINCT o`?

JPQL `DISTINCT` asks to deduplicate entity results per query semantics. A `LEFT JOIN FETCH o.lines` can cause each parent to appear across multiple SQL rows. `DISTINCT` clearly expresses the intent that each Order appears once in the result list.

Different Hibernate versions handle duplicate root entity references with slightly different details. In Hibernate 6, duplicate root entity references caused by join fetching can be deduplicated automatically in memory; `DISTINCT` is not always needed solely to resolve duplicate roots. However, **no version automatically eliminates the cost of SQL rows already joined**.

### 8.2. One-to-One or Many-to-One Is Usually Safer

`LEFT JOIN FETCH o.customer` when each Order has at most one Customer does not multiply Order rows along the Customer dimension. Fetch-joining multiple **to-one** associations generally carries far less risk of row explosion than multiple **to-many** collections, though it still widens each SQL row.

### 8.3. Not Every To-Many `JOIN FETCH` Is Bad

An Order with at most 3 Lines on an endpoint loading only 1 Order can be very reasonable to join-fetch. The issue lies in **cardinality**, number of independent collections, parent count, and row width.

---

## 9. JOIN FETCHing Two Collections: A Performance Design Flaw

A tempting query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.shipments
WHERE o.id = :id
```

There are two separate issues:

1. **Row multiplication**: SQL relational data inflates multiplicatively.
2. **Bag semantics**: in Hibernate, multiple bag fetches in the same query may be rejected.

### 9.1. Two Issues, Not One

If you alter the mapping so Hibernate accepts the query, SQL may still return 12 rows for 3 × 4. If the query hits `MultipleBagFetchException`, you have not yet seen row multiplication because Hibernate rejected it at query-plan construction; yet the cardinality risk remains a decisive reason to change the fetch plan.

### 9.2. Why Is `DISTINCT` Not Enough?

Even with SQL:

```sql
SELECT DISTINCT
    o.id,
    o.code,
    l.id,
    l.sku,
    s.id,
    s.tracking_no
...
```

the tuples `(o,L1,S1)` and `(o,L1,S2)` **differ in `s.id`**, so `DISTINCT` does not eliminate them.

### 9.3. Summary Table for 100 Orders

Suppose each order has 10 Lines and 8 Shipments:

| Loading Approach | SQL Queries | Estimated Relational Rows |
|---|---:|---:|
| `JOIN FETCH` two collections | 1 | ~8,000 |
| Query Orders, query Lines, query Shipments | 3 | ~100 + 1,000 + 800 = 1,900 |
| Join Orders–Lines, query Shipments separately | 2 | ~1,000 + 800 = 1,800 |
| `LAZY` per order without batching | ~201 | ~1,900, yet many round trips |

These figures are simplified examples omitting to-one joins, filtering, and provider-specific extra loads. They illustrate that **2–3 queries can transfer less data than 1 query**.

---

## 10. `MultipleBagFetchException` in Hibernate

When two `List`s are mapped by Hibernate as bags, a query fetching both can throw:

```text
org.hibernate.loader.MultipleBagFetchException:
cannot simultaneously fetch multiple bags
```

Exact exception wrapping in JPA/Spring and stack traces vary across Hibernate versions.

### 10.1. What Is a "Bag"?

A bag is a collection that can contain duplicate elements and **lacks a persistent collection index sufficient to distinguish positions**. A Java `List` without `@OrderColumn` in many Hibernate configurations is a bag.

`@OrderBy` only specifies the SQL order on load; **it does not turn a bag into an indexed `List` with a position key**. Do not treat `@OrderBy` as a fix for every `MultipleBagFetchException`.

### 10.2. Why Does the ORM Struggle?

When SQL rows cross-multiply, each Line and each Shipment repeats multiple times. For bags lacking index/identity semantics per element in the collection model, reconstructing exact contents without accidentally inserting duplicates is nontrivial.

### 10.3. Two Meaningful Solutions

- **Fix the fetch plan**: load each to-many collection in a separate query or via batching; this is usually the preferred approach.
- **Change collection semantics for a business reason**: if the relation is genuinely a `Set` or indexed `List`, map it as such. Still, you must control row multiplication.

Do not convert `List` to `Set` just to make Hibernate "stop throwing the error" without evaluating equality, ordering, and side effects.

---

## 11. Why Changing `List` to `Set` Is Not a Cure-All

You may see a suggestion:

```java
@OneToMany(mappedBy = "order")
private Set<OrderLine> lines = new HashSet<>();

@OneToMany(mappedBy = "order")
private Set<Shipment> shipments = new HashSet<>();
```

If semantics are valid, Hibernate may handle multiple `Set` fetch joins differently than multiple bags. However:

- The `JOIN` still produces up to `lines × shipments` rows.
- `Set` does not preserve `List` ordering under its standard contract.
- Entity `equals`/`hashCode` must be designed carefully.
- With generated IDs, flawed `equals`/`hashCode` can cause a `Set` to lose elements or change behavior after persist.
- Memory/hash computation has overhead.
- If the domain allows duplicate elements or fixed ordering, `Set` changes the meaning.
- Hibernate/the provider can still emit huge SQL even when Java collections hold no duplicates.

### 11.1. When `Set` Is Right

A relationship representing a set of unique memberships without position, where domain logic relies on uniqueness, can suit `Set`.

### 11.2. When `List` Is Right

A collection with business ordering (such as lines by display position) may need an indexed `List` with `@OrderColumn` or a `lineNumber` field. However, an order column adds `UPDATE` cost on reorder and requires proper ownership mapping.

### 11.3. When Collection Types Do Not Need to Change

If the only goal is preventing fetch explosion, **splitting queries** is more effective and changes domain semantics less.

---

## 12. `@OrderColumn` Does Not Equal Fetch Optimization

A `List` can be mapped with a persistent index:

```java
@OneToMany
@OrderColumn(name = "line_position")
private List<OrderLine> lines;
```

This is a conceptual structural example requiring concrete owner/join-column/join-table mapping. Do not blindly apply this annotation to the `mappedBy` relationship in Section 6 without verifying the mapping.

### 12.1. Role of `@OrderColumn`

It tells the provider each element's position in the `List` in persistent storage. This differs semantically from an unordered bag.

### 12.2. Trade-Offs

- Reordering can update multiple row positions.
- The database must store an extra index column.
- SQL joining two indexed `List`s still multiplies rows.
- Must remain consistent with business sorting/pagination of child entities.

### 12.3. `@OrderBy` Differs from `@OrderColumn`

`@OrderBy("lineNumber ASC")` orders by an attribute; `@OrderColumn` persists the `List`'s positional index. The two concepts are not synonymous and do not both resolve `MultipleBagFetchException`.

---

## 13. `DISTINCT` in JPQL and `DISTINCT` in SQL

Consider a query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.shipments
WHERE o.id = :id
```

### 13.1. `DISTINCT` in Entity Results

JPA `DISTINCT` expresses that duplicate root entities are unwanted in the query result. When the result graph is materialized, the same `Order` identity can span multiple rows.

### 13.2. `DISTINCT` Does Not Change `JOIN` Multiplicity

Even if the provider passes `DISTINCT` down to SQL, rows with differing child columns remain distinct. You cannot expect `DISTINCT` to shrink 80 rows down to 1 while still fetching all 10 Lines and 8 Shipments from the same query.

### 13.3. Hibernate 5 and Hibernate 6 Differ on Duplicate Root Handling

In Hibernate 6, duplicate root entity references from `JOIN FETCH` are deduplicated automatically in memory by query processing. Earlier versions relied on `SELECT DISTINCT` practices and pass-through `DISTINCT` hints. Do not copy old hints/version-specific workarounds into newer Hibernate without checking documentation for your version.

### 13.4. Do Not Measure Efficiency by `result.size()`

`result.size() == 1` says nothing about how many JDBC rows the database returned. Measure rows/bytes/CPU/SQL execution plans to see the real issue.

---

## 14. Solution 1: JOIN FETCH One Collection, Load the Other Separately

For an Order detail view, a practical strategy:

1. Query Order + Lines.
2. In the same `EntityManager`, query Order + Shipments.
3. Return the same managed Order instance with both collections initialized.

JPQL:

```java
PurchaseOrder order = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    WHERE o.id = :id
    """,
    PurchaseOrder.class
).setParameter("id", orderId)
 .getSingleResult();

em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.shipments
    WHERE o.id = :id
    """,
    PurchaseOrder.class
).setParameter("id", orderId)
 .getResultList();
```

### 14.1. Why Can the Second Query Populate the Same Object?

The JPA persistence context manages entity identity. Since `Order#42` is already managed, when the provider re-materializes the same entity identity in the second query within the same persistence context, it references the same managed entity; the fetch join can initialize `shipments` on that instance.

### 14.2. Do Not `clear` Between the Two Queries

If you call `em.clear()` after the first query, `Order` becomes detached and the second query returns a different managed instance; the code will no longer merge both collections onto the same object as intended.

### 14.3. Use One Persistence Context / Appropriate Transaction

The example code must run inside the same persistence context. In Spring, this is typically placed in a `@Transactional(readOnly=true)` service method or an equivalent transaction boundary; do not split each repository call onto a separate `EntityManager` when relying on the identity map.

### 14.4. Row Cost

With 3 Lines and 4 Shipments:

```text
Query 1: ~3 rows
Query 2: ~4 rows
Total:   ~7 rows
```

Instead of one ~12-row query. Using 2 SQLs, yet rows are not multiplied.

### 14.5. Must the Second Query's Return List Be Used?

In this pattern, the query runs to fetch the collection; if `Order#42` exists, its managed state is populated. Even if code ignores the second returned list, ensure the query executes completely in context before using/serializing the graph.

---

## 15. Solution 2: Fetch Page Parent IDs First, Then Fetch Collections

This is an essential approach for paginated list endpoints.

Example request:

```http
GET /orders?status=PAID&page=2&size=20
```

### 15.1. Step 1: Query Only IDs for Pagination

```java
List<Long> orderIds = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.status = :status
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    Long.class
)
.setParameter("status", "PAID")
.setFirstResult(page * pageSize)
.setMaxResults(pageSize)
.getResultList();
```

Pagination now operates on **parent rows**, not rows multiplied by collection `JOIN`s.

### 15.2. Step 2: Check for Empty Page

```java
if (orderIds.isEmpty()) {
    return List.of();
}
```

Do not execute `WHERE o.id IN :ids` on an empty list assuming every provider/DBMS accepts `IN ()`.

### 15.3. Step 3: Fetch Lines for Those Exact Parents

```java
List<PurchaseOrder> ordersWithLines =
    em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        LEFT JOIN FETCH o.lines
        WHERE o.id IN :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", orderIds)
    .getResultList();
```

### 15.4. Step 4: Fetch Shipments Separately

```java
em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.shipments
    WHERE o.id IN :ids
    """,
    PurchaseOrder.class
)
.setParameter("ids", orderIds)
.getResultList();
```

### 15.5. Step 5: Restore Page Order

SQL `WHERE id IN (...)` does not guarantee returning rows in `orderIds` order. Preserve order in Java:

```java
Map<Long, PurchaseOrder> byId =
    ordersWithLines.stream()
        .collect(Collectors.toMap(
            PurchaseOrder::getId,
            Function.identity()
        ));

List<PurchaseOrder> ordered =
    orderIds.stream()
        .map(byId::get)
        .filter(Objects::nonNull)
        .toList();
```

Imports:

```java
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.stream.Collectors;
```

If data did not change and no differing filters apply between phases, every ID from step 1 should have a matching parent. `filter(Objects::nonNull)` is merely defensive against concurrent deletion; in production, decide on **retry, partial page, snapshot consistency, or error** rather than silently dropping items if the contract demands a stable page.

### 15.6. Slightly More Complex, Yet Safe for Pagination

This approach takes roughly three queries per page (IDs, Lines fetch, Shipments fetch) without multiplying rows across child collections. It is a good trade-off for many workloads.

---

## 16. Why Must the Second Fetch Query Not Control Pagination?

Do not put:

```java
.setFirstResult(20)
.setMaxResults(20)
```

on a `LEFT JOIN FETCH o.lines` query expecting "20 orders". Limiting SQL rows can slice mid-collection on an Order.

### 16.1. Example

The first Order has 100 Lines. SQL `LIMIT 20` on joined rows might contain only 20/100 Lines. If the provider treated the collection as initialized from that slice, an incomplete graph would result; thus ORMs generally avoid naive SQL row pagination when fetching collections.

### 16.2. Hibernate Can Paginate in Memory

In some cases, Hibernate detects pagination combined with a collection fetch and loads all matching result rows before applying pagination in memory. This can consume huge memory/latency even when the API only asked for `size=20`.

### 16.3. Fail Fast Rather Than Suffering Surprise Performance

You can configure Hibernate:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

When a query attempts unsupported pagination over a collection fetch, Hibernate can throw an error instead of silently paginating in memory. This is a Hibernate property; check exact name/behavior for your version.

### 16.4. Parent IDs First Is Usually the Right Way

Paginate parent IDs (or keyset) and then fetch the graph for those exact IDs, as in Section 15. Do not try to fix it by adding `DISTINCT` to a paginated fetch join.

---

## 17. Filtering Parents by Children Without Pointlessly Multiplying Rows

For example, finding Orders that have at least one Line with SKU `"JAVA-BOOK"`.

A query using `JOIN`:

```jpql
SELECT DISTINCT o.id
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku = :sku
ORDER BY o.id
```

If an Order has multiple Lines with that SKU, the `JOIN` returns the same Order ID multiple times before `DISTINCT`.

### 17.1. Use `EXISTS` When Only Checking a Condition

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku = :sku
)
ORDER BY o.id
```

`EXISTS` expresses the exact question "does at least one matching child exist?" without requiring all matching child rows to be joined into the top-level result.

### 17.2. Combining with Pagination

```java
List<Long> ids = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.status = :status
      AND EXISTS (
          SELECT l.id
          FROM OrderLine l
          WHERE l.order = o
            AND l.sku = :sku
      )
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    Long.class
)
.setParameter("status", "PAID")
.setParameter("sku", "JAVA-BOOK")
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

Then fetch collections for those IDs as in the previous section.

### 17.3. When Filtering Fetched Child Collections

Do not assume that `JOIN FETCH` with a `WHERE` condition on the child will return **the complete collection**. It may retain only child rows matching the condition, misleading code into thinking the collection was initialized with all children.

If business logic needs both to filter parents by a child predicate **and fetch all children**, use `EXISTS` to filter parents and then fetch the collection independently.

---

## 18. Splitting Queries While Preserving Transaction Boundaries

With multiple queries, data can change between steps.

```text
T1: Query parent IDs [42, 43]
T2: Another transaction inserts a Shipment for Order#42, commits
T3: Query Lines
T4: Query Shipments
```

Under some isolation levels, the response may reflect states from different timestamps.

### 18.1. Do Not Promise Snapshot Consistency from `@Transactional(readOnly=true)`

Spring `@Transactional(readOnly=true)` is mainly a transaction hint/config appropriate to the stack; it does not automatically elevate isolation to `REPEATABLE READ` or `SERIALIZABLE`. Consistency depends on the DBMS, transaction settings, and concurrency.

### 18.2. Choose a Freshness Contract per Endpoint

- Near-real-time dashboards may accept a non-strict snapshot.
- An order detail page used to process payment may need version/locks or transaction-level consistency.
- Financial exports may need a stable snapshot or a reporting job.
- Multi-page paginated APIs facing concurrent inserts/updates need a keyset/snapshot strategy.

### 18.3. One Large Query Does Not Solve Every Consistency Issue Either

A single `JOIN FETCH` query does not guarantee an entire multi-request workflow shares the same snapshot. True consistency requires designing transaction and concurrency policies, not merely picking one SQL statement.

---

## 19. Solution 3: LAZY Collections Combined with Batch Fetching

When Orders per page are moderate and you do not want to write explicit fetch queries for every association, Hibernate supports **batch fetching**.

Example:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@org.hibernate.annotations.BatchSize(size = 32)
private List<OrderLine> lines;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@org.hibernate.annotations.BatchSize(size = 32)
private List<Shipment> shipments;
```

### 19.1. Conceptual Mechanism

Instead of:

```text
SELECT lines WHERE order_id=1
SELECT lines WHERE order_id=2
...
SELECT lines WHERE order_id=20
```

Hibernate can batch collection loads:

```sql
SELECT *
FROM order_lines
WHERE order_id IN (1,2,...,20);
```

Thus, accessing `LAZY` collections of multiple Orders in the same persistence context can require fewer `SELECT`s.

### 19.2. `BatchSize` Does Not Make Collections `EAGER`

It only changes **how loading is optimized when a collection is accessed** per Hibernate's mechanism. There is no need to fetch every collection on every endpoint.

### 19.3. Can Be Configured Globally

```properties
hibernate.default_batch_fetch_size=32
```

This is a Hibernate property, not a JPA standard. The config applies to proxies/collections per mapping/version. Measure real SQL and tune batch size to the workload.

### 19.4. Costs and Limitations

- Large batch sizes create long `IN` lists; DBMSs limit placeholders/bind parameters.
- If the persistence context holds very many entities, batch-fetch targets can be unintuitive.
- SQL count still depends on owner counts, sizes, and batch strategy.
- If the application accesses collections outside the transaction/persistence context, `LAZY` loading still fails; batch size does not cure `LazyInitializationException`.

### 19.5. When Does It Fit?

Endpoints paging 20–100 parents that conditionally read a few collections without wanting to join-fetch multiple sets are strong candidates to benchmark.

---

## 20. Batch Fetching and N+1: How to Measure

Suppose 50 Orders, each with Lines/Shipments.

Without batching:

```text
1 SELECT orders
50 SELECT lines
50 SELECT shipments
-------------------
~101 SQL statements
```

Batch size 25, accessed in the same context:

```text
1 SELECT orders
~2 SELECT batched lines
~2 SELECT batched shipments
---------------------------
~5 SQL statements (illustrative)
```

This is only an **idealized estimate**; Hibernate version, session state, loading patterns, filters, and caches can produce different `SELECT` counts. Tests must rely on observed SQL/metrics.

### 20.1. Batching Cuts Round Trips Without Multiplying Collections

Each Lines query returns Lines; each Shipments query returns Shipments, never creating `Lines × Shipments` in the same row set.

### 20.2. Access Order Affects Behavior

If code accesses `order.getLines()` after the session closes, batch fetching does not happen. If separate `EntityManager`s are used per Order, batching opportunities shrink.

### 20.3. Larger Batch Size Is Not Always Better

Test 16/32/64/128 against your target data and DB. Measure bytes, query latency, parameter counts, and memory. Choose by workload, not a "magic" number.

---

## 21. Solution 4: Hibernate SUBSELECT Fetching

A Hibernate extension:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@org.hibernate.annotations.Fetch(
    org.hibernate.annotations.FetchMode.SUBSELECT
)
private List<OrderLine> lines;
```

### 21.1. Idea

When a collection on one Order is accessed, Hibernate can load collections of the same role for many parent entities selected in the same context using SQL containing a subselect mirroring how the parents were fetched.

```text
SELECT orders WHERE status='PAID'
          |
          v
Access order#42.lines
          |
          v
SUBSELECT-based load lines for selected parents
          |
          v
Several orders' lines initialized
```

### 21.2. Benefit

Reduces collection-loading N+1 without joining multiple collections simultaneously. Useful when reading the same collection role across most of the recently queried parents.

### 21.3. Limitations

- Hibernate-specific, not portable JPA.
- Can load more collections than the application actually needs.
- Behavior depends on parent selection/subselect scope and persistence context.
- Not suitable by default for sessions holding huge numbers of parent entities.
- With pagination, inspect actual SQL to verify which parents the subselect includes and its memory/I/O impact.
- Filters/tenants/session state can affect it.

### 21.4. Batch Fetch vs. SUBSELECT

Batch fetching uses groups of parent IDs; subselect ties into the parents' selection query per provider mechanics. Both reduce queries for `LAZY` collections yet have different cost profiles. Choose based on actual SQL, not just annotations.

---

## 22. Solution 5: DTO Projections and Multiple Flat Queries

Many APIs only need a JSON summary rather than managed entities with lifecycles/cascades/dirty checking.

Example response:

```json
{
  "id": 42,
  "code": "PO-2026-042",
  "lines": [
    {"sku": "JAVA-A", "quantity": 2},
    {"sku": "JAVA-B", "quantity": 1}
  ],
  "shipments": [
    {"trackingNumber": "TRK-001"},
    {"trackingNumber": "TRK-002"}
  ]
}
```

Instead of loading the entire entity graph, you can query **three flat datasets** and group them in the service.

### 22.1. DTO Records

```java
package demo.dto;

public record OrderRow(
    Long id,
    String code
) {}

public record LineRow(
    Long orderId,
    Long lineId,
    String sku,
    int quantity
) {}

public record ShipmentRow(
    Long orderId,
    Long shipmentId,
    String trackingNumber
) {}
```

These records are three illustrative declarations; in real Java, each public record typically lives in its own matching file.

### 22.2. Query Orders Page

```jpql
SELECT NEW demo.dto.OrderRow(o.id, o.code)
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

### 22.3. Query Lines by Order IDs

```jpql
SELECT NEW demo.dto.LineRow(
    l.order.id,
    l.id,
    l.sku,
    l.quantity
)
FROM OrderLine l
WHERE l.order.id IN :ids
ORDER BY l.order.id, l.id
```

### 22.4. Query Shipments by Order IDs

```jpql
SELECT NEW demo.dto.ShipmentRow(
    s.order.id,
    s.id,
    s.trackingNumber
)
FROM Shipment s
WHERE s.order.id IN :ids
ORDER BY s.order.id, s.id
```

### 22.5. Benefits

- No need for Hibernate to materialize an entire managed graph.
- No need to fetch-join two bags.
- No `Line × Shipment` product generated.
- Avoids serializing lazy proxies.
- Selects only necessary columns.
- Easy to control response shape/size.
- Easy to control child row ordering.

### 22.6. JPQL Constructor Expression Notes

The DTO class name must be package-qualified, and its constructor / canonical record constructor must have parameter types matching the query results. If a project uses a JPQL/JPA version with limits on certain expressions, check provider/version compatibility.

---

## 23. Assembling the DTO Graph from Three Result Lists

Example:

```java
Map<Long, List<LineRow>> linesByOrder =
    lineRows.stream()
        .collect(Collectors.groupingBy(
            LineRow::orderId));

Map<Long, List<ShipmentRow>> shipmentsByOrder =
    shipmentRows.stream()
        .collect(Collectors.groupingBy(
            ShipmentRow::orderId));

List<OrderResponse> response =
    orderRows.stream()
        .map(order -> new OrderResponse(
            order.id(),
            order.code(),
            linesByOrder.getOrDefault(
                order.id(), List.of()),
            shipmentsByOrder.getOrDefault(
                order.id(), List.of())
        ))
        .toList();
```

Response type:

```java
public record OrderResponse(
    Long id,
    String code,
    List<LineRow> lines,
    List<ShipmentRow> shipments
) {}
```

### 23.1. Data-Grouping Complexity

Using hash maps keyed by parent ID joins the child result lists in memory without **producing an SQL Cartesian product**. Cost scales with total child rows, not the product of the two collection sizes.

### 23.2. Avoid Unnecessary Nested Loops

Do not write:

```java
for (OrderRow order : orderRows) {
    for (LineRow line : allLines) {
        // find matching order
    }
    for (ShipmentRow shipment : allShipments) {
        // find matching order
    }
}
```

when you can group by ID once. Nested loops incur unnecessary `O(orders × children)` CPU cost.

### 23.3. Response DTOs and Authorization

Do not drop tenant/user authorization checks just because you use DTO projections. The Orders query must be filtered properly; child queries use IDs from the authorized set. For sensitive data, also add the tenant predicate to each child query as defense-in-depth.

---

## 24. Computing Child Counts Without Loading Child Objects

If a list endpoint only shows:

```text
PO-042
  10 items
  8 shipments
```

there is no need to load `lines` and `shipments` just to call `.size()` on each Order.

### 24.1. A Separate `GROUP BY` Query for Lines

```jpql
SELECT l.order.id, COUNT(l.id)
FROM OrderLine l
WHERE l.order.id IN :ids
GROUP BY l.order.id
```

### 24.2. A Separate `GROUP BY` Query for Shipments

```jpql
SELECT s.order.id, COUNT(s.id)
FROM Shipment s
WHERE s.order.id IN :ids
GROUP BY s.order.id
```

Then map `orderId -> count`, defaulting to `0` if no aggregate row exists for an ID.

### 24.3. Do Not Fetch Collections Just to Get Counts

Loading 10,000 `OrderLine`s just to display the number `10,000` is expensive. Aggregate queries reduce transferred data.

### 24.4. `COUNT(DISTINCT child.id)` with Two Joins Still Has Cost

A query:

```jpql
SELECT o.id,
       COUNT(DISTINCT l.id),
       COUNT(DISTINCT s.id)
FROM PurchaseOrder o
LEFT JOIN o.lines l
LEFT JOIN o.shipments s
GROUP BY o.id
```

can return accurate counts, yet the database **still has to process join multiplication** before aggregation depending on the plan. With large collections, two independent aggregate queries can be faster; measure on the target database.

---

## 25. EntityGraph: Convenient Yet Still Expands Rows

JPA `EntityGraph` lets you specify attributes to load in a use case:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("lines");
graph.addAttributeNodes("shipments");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

### 25.1. EntityGraph Expresses Fetch Intent, Not SQL Shape

Providers may use joins or secondary selects depending on mapping/provider/version. Never claim a graph with two collections always emits one SQL query or always avoids Cartesian multiplication.

### 25.2. Graphs Fetching Two Collections Still Carry Risk

If Hibernate implements the graph via fetch joins over two bags, `MultipleBagFetchException` or row explosion can occur. Rewriting JPQL `JOIN FETCH` as a graph does not automatically cure the problem.

### 25.3. Graphs Fit Describing Needed Attribute Sets

For example, a detail view needing Customer and Payment (to-one) can be a good candidate. If the graph has multiple to-many relationships, inspect actual SQL and consider splitting graphs/secondary loads.

### 25.4. `@EntityGraph` in Spring Data JPA

`@EntityGraph(attributePaths={"lines","shipments"})` on a repository method is a convenient way to request fetching, yet the cardinality issues remain identical. Do not treat the annotation as a performance guarantee.

---

## 26. `FetchType.EAGER` Is Not a Solution

One reaction to `LazyInitializationException` is switching every collection to `EAGER`:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.EAGER)
private List<OrderLine> lines;
```

### 26.1. The Problem

`EAGER` specifies that data must be loaded per the mapping contract, yet the provider may fulfill it via joins or secondary selects. It can force **every endpoint** to load Lines even when only the Order code is needed.

### 26.2. N+1 Can Still Happen

`EAGER` does not mean "automatically one SQL statement". A JPQL query that does not fetch-join an `EAGER` association may require extra selects to satisfy eager-loading semantics, depending on the provider.

### 26.3. Usually Better Strategy

Keep collections `LAZY` per use case and design explicit fetch plans per service/endpoint. For to-one relationships, also decide by access pattern rather than leaving `EAGER` by default when unneeded.

### 26.4. Do Not Use Open Session in View Instead of Design

Keeping the persistence context open across web serialization can hide lazy loading in the controller while generating surprise queries / N+1 during JSON rendering. Load or project needed data **before returning the response**, with clear transaction boundaries and fetch plans.

---

## 27. Independent One-to-Many vs. Nested One-to-Many

Consider two models:

**Two sibling collections:**

```text
Order
  +-- Lines
  +-- Shipments
```

Join row count is roughly:

\[
\lvert Lines\rvert \cdot \lvert Shipments\rvert
\]

**A nested chain:**

```text
Order
  +-- Lines
          +-- Discounts
```

When join-fetching `order.lines` and `line.discounts`, rows are roughly the total number of discounts across each Line (with `LEFT JOIN` keeping Lines without Discounts):

\[
R \approx
\sum_{\text{line}}
\max(1,\lvert Discounts(line)\rvert)
\]

### 27.1. Not Every Two-To-Many JOIN Multiplies Two Independent Totals

A parent → child → grandchild chain has different cardinality than two collections attached to the same parent. Still, overly deep graphs can explode data if each hop has large fan-out.

### 27.2. Adding Shipments to the Chain

If you fetch both `Lines → Discounts` and `Order.shipments`, rows for the `Lines/Discounts` branch will multiply by the number of Shipments.

### 27.3. Estimate from the Graph

Before every fetch plan, sketch the association graph and mark:

- To-one: 0 or 1.
- To-many: average/maximum count.
- Independent to-many branches.
- Depth of nested collections.
- Tables with large columns / LOBs.
- Pagination/filters.

---

## 28. LOBs and Wide Columns Magnify the Damage

A parent has a large `description TEXT` column:

```text
Order.description ~ 20 KB
Lines = 10
Shipments = 8
JOIN rows = 80
```

If `description` repeats on every row, the parent description alone may be transferred repeatedly depending on SQL projection/driver behavior. This is an example of **row width amplification**.

### 28.1. Do Not Fetch Unneeded LOBs

If a list endpoint only needs Order ID/code/status, the projection should select only those fields. Do not pull `@Lob` content into query results the UI ignores.

### 28.2. `@Basic(fetch=LAZY)` on LOBs Does Not Guarantee Laziness

Lazy basic attribute loading can require bytecode enhancement / provider support. Inspect actual SQL; projections are a reliable way to select only needed columns for read-only APIs.

### 28.3. Pair Row Count with Bytes

When measuring, do not count rows alone. 1,000 rows × 5 KB can cost more than 5,000 rows × 50 bytes. Network/heap/CPU must be evaluated together.

---

## 29. Pagination Also Requires Stable Ordering

ID-query step:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

### 29.1. Why Add `id` to `ORDER BY`?

If multiple Orders share the same `createdAt`, sorting by timestamp alone does not give deterministic paging order. The ID acts as a tie-breaker.

### 29.2. Offset Pagination Under Concurrent Writes

If a new Order is inserted at the top of the list between page 1 and page 2, offset-based pages can duplicate or skip records. This is a pagination semantics issue independent of fetch strategy.

### 29.3. Keyset Pagination

You can use the last seen `(createdAt, id)` as a cursor:

```jpql
SELECT o.id
FROM PurchaseOrder o
WHERE o.status = :status
  AND (
       o.createdAt < :lastCreated
       OR (
           o.createdAt = :lastCreated
           AND o.id < :lastId
       )
  )
ORDER BY o.createdAt DESC, o.id DESC
```

Then fetch the child graph by page IDs. The query illustrates `DESC` sorting with a valid cursor; handle the first page, nulls, and input validation in production code.

### 29.4. Keyset Does Not Automatically Avoid Join Multiplication

Even with a cursor, still separate the parent IDs step from to-many fetches. Keyset solves traversal/offset issues, not Cartesian products.

---

## 30. When You Must Sort Parents by Child Data

For example: "Orders with the most recent shipment first".

If a query joins multiple Shipments and orders by `s.createdAt`, one Order has multiple shipment timestamps. What is **the Order's** position in the list?

### 30.1. An Aggregate Sort Key Must Be Defined

For example:

- Max shipment timestamp.
- Min shipment timestamp.
- Shipment count.
- Total quantity.
- A precomputed status.

### 30.2. Separate the Parent-ID Selection Query

Use aggregation/grouping or an appropriate view/reporting table to select IDs by the aggregate sort key. Then fetch collections for those selected IDs.

### 30.3. Avoid Paginating Directly Over Joined Child Rows

If SQL returns 20 rows representing only 5 unique Orders after deduplication, `LIMIT 20` does not mean "20 Orders". You need proper parent-level selection.

---

## 31. Query Chunking with `WHERE IN`

A page of 20–50 IDs is usually simple. However, when exporting 50,000 Orders and using:

```jpql
WHERE o.id IN :ids
```

with 50,000 bind values, you can hit:

- DB parameter limits.
- SQL length/preparation overhead.
- Unstable execution plans.
- Network/driver memory limits.
- Provider parameter expansion limits.

### 31.1. Split IDs into Chunks

```text
IDs [1..50000]
  -> chunk 1: 500 IDs
  -> chunk 2: 500 IDs
  ...
```

Each chunk loads Lines and Shipments per its fetch plan.

### 31.2. Do Not Use Unbounded Chunk Sizes

Choose based on DBMS/driver, connection pool, memory, latency, and query plans. You can start benchmarking with 100–1,000 IDs without treating that as a fixed rule.

### 31.3. Preserve Original Parent Order

Across multiple chunk queries, collect results into a `Map` by ID and reorder according to the original parent IDs. `IN` does not guarantee order.

### 31.4. Large Exports May Need Streaming

Instead of loading all Orders and collections into the persistence context and holding them until the end, read in pages/chunks, convert to DTOs, and release memory across appropriate transaction boundaries. If calling `em.clear()`, ensure no detached managed instances are needed later; process each chunk independently.

---

## 32. Separate Count Query for `Page`

A paginated UI may need:

```text
content: 20 Orders
totalElements: 6,420 Orders
```

### 32.1. Count on the Parent

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :status
```

If filtering by child:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.status = :status
  AND EXISTS (
      SELECT l.id
      FROM OrderLine l
      WHERE l.order = o
        AND l.sku = :sku
  )
```

### 32.2. Do Not `COUNT` Over a Fetch Join

JPQL fetch joins exist to load associations of selected entities; using a fetch join in a count query is inappropriate and can cause errors. Count queries should be independent of fetch graphs.

### 32.3. Spring Data JPA `Pageable`

With complex custom `@Query` joins/filters, verify the count query matches parent-level semantics. Do not let the framework infer an incorrect count query from a content query containing fetch joins or multiple joins.

### 32.4. When Total Count Is Not Needed

A `Slice` or fetching `pageSize + 1` IDs avoids an expensive count query if the API only needs to know `hasNext`.

---

## 33. Flat Projections via SQL: When Is JDBC Needed?

JPA/JPQL suffices for most read flows. Yet complex reports may use:

- Native SQL projections.
- JDBC / `JdbcTemplate`.
- jOOQ or an equivalent SQL query builder.
- Database views / materialized views.
- Reporting read models.

### 33.1. Benefits

Allows using SQL aggregation/window functions, JSON aggregation, and DBMS-specific strategies to cut round trips or return the exact required shape.

### 33.2. JSON Aggregation Must Be Measured

A PostgreSQL query using `json_agg` to aggregate Lines and Shipments independently can return one row per Order, yet if you join two collections directly and then call `json_agg`, JSON arrays can still receive duplicate elements from row multiplication.

Usually you must aggregate **each collection in an independent subquery/lateral query** and then join the aggregates onto `Order`.

### 33.3. Database-Side Aggregation Is Not Free

It shifts assembly work onto the DB, potentially raising DB CPU/memory. Compare against three flat queries plus Java grouping; never assume native JSON aggregation is always faster.

### 33.4. When JPA Entity Management Is Unnecessary

For read-only reports, DTO/SQL projections can be clearer and cheaper than managed entity graphs, especially when responses are wide.

---

## 34. Do Not Overuse Direct Entity-Graph Serialization

A controller:

```java
@GetMapping("/orders")
public List<PurchaseOrder> listOrders() {
    return repository.findAll();
}
```

can cause the JSON serializer to access many `LAZY` collections. Depending on persistence context/OSIV, outcomes include:

- `LazyInitializationException` if the context is closed.
- N+1 queries if the context remains open.
- Overly broad graph data.
- Cyclic associations causing recursion.
- Larger payloads than required.
- Exposure of fields that should not be public.

### 34.1. Separate Read Models

Use `OrderCardResponse` for lists, `OrderDetailResponse` for detail, and `OrderExportRow` for exports. Each use case has its own fetch plan.

### 34.2. Do Not Fix by Making All Associations `EAGER`

`EAGER` defaults can force every request to load overly large graphs.

### 34.3. Define Response Bounds

For example, if an Order has 100,000 Lines, the detail endpoint may need separate child pagination:

```http
GET /orders/42
GET /orders/42/lines?page=0&size=100
GET /orders/42/shipments?page=0&size=50
```

Avoid expecting a single detail response to hold unbounded data.

---

## 35. Strategy Comparison Table

| Strategy | Query Count | Row Multiplication | Parent Pagination | Portability |
|---|---|---|---|---|
| `JOIN FETCH` one to-many | Few | Proportional to one collection | Careful with paging | JPQL/JPA |
| `JOIN FETCH` two to-many | Very few | **High: product of sizes** | Prone to issues | Valid JPQL depending on mapping; Hibernate has multiple-bag limit |
| Split fetch per collection | Usually 2–3 | Avoids product across sibling collections | Good when IDs selected first | JPA |
| `LAZY` + batch fetching | Cuts N+1 | Does not join sibling collections | Good | Hibernate-specific config |
| `SUBSELECT` fetching | Fewer than N+1 in matching cases | Does not join sibling collections | Needs scope measurement | Hibernate-specific |
| `EntityGraph` multiple collections | Provider-dependent | **Can be high** | Must verify | JPA graph API, provider-dependent execution |
| DTO flat queries | Usually 2–3 | No sibling cross-product | Good | JPQL/JPA |
| Aggregated counts | Few | Avoids loading children | Good | JPQL/JPA |
| Independent JSON aggregation | Potentially 1 | None if SQL is right | Design-dependent | DBMS-specific |
| Secondary child pagination | Per endpoint | Optional | Parent and child paging separated | JPA/SQL |

**The preferred choice depends on cardinality, query frequency, response type, transaction consistency, and database workload**, not pure query count alone.

---

## 36. Case Study: Order Detail Endpoint

### Requirements

```text
GET /orders/42
Display:
  code, status, customerName
  3 Lines
  4 Shipments
```

### 36.1. Inefficient Approach

Fetch `customer` (to-one), `lines` (to-many), and `shipments` (to-many) in one query. If Hibernate permits it, rows may be 12; if bags, it may throw an exception.

### 36.2. Recommended Approach

- Query Order + Customer + Lines.
- Query Order + Shipments.
- Map to DTO inside the service transaction.

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
WHERE o.id = :id
```

Note that `customer` is a to-one association **assumed added to the Order model**; Section 6 did not declare that property. The query works only after adding the corresponding mapping.

Second query:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.shipments
WHERE o.id = :id
```

### 36.3. When Are Lines Not Needed?

If the endpoint only displays order header/status, do not fetch Lines/Shipments merely because the mapping exists. A DTO projection of Order headers can be cheapest.

---

## 37. Case Study: Page of 50 Orders

### Requirements

```text
GET /orders?status=PAID&page=0&size=50

Each row displays:
  id, code, createdAt, totalLines, totalShipments
```

### 37.1. Poor Approach

Fetch 50 Orders along with all Lines and Shipments just to call `.size()`.

With an average of 20 Lines and 5 Shipments:

```text
Join rows ≈ 50 × 20 × 5 = 5,000
Logical children ≈ 50 × (20 + 5) = 1,250
```

### 37.2. Better Approach

1. Query 50 Order IDs + headers.
2. Query `COUNT(lines) GROUP BY orderId`.
3. Query `COUNT(shipments) GROUP BY orderId`.
4. Merge counts by ID.
5. Do not load collection entities.

### 37.3. Measure the Break-Even Point

If payloads have only a few columns and Order count is small, many approaches may be fast enough. Benchmarks remain necessary; do not overcomplicate before a bottleneck exists.

---

## 38. Case Study: Exporting 10,000 Orders

### Requirements

Export a report file containing Orders, Lines, and Shipments.

### 38.1. Do Not Join Everything and Hold a Managed Graph

Join rows averaging 10 × 8 can generate ~800,000 result rows. Adding one more to-many association scales size exponentially.

### 38.2. A Feasible Pipeline

```text
Get next 200 Order IDs by keyset
        |
        v
Fetch flat Order data
        |
        v
Fetch Lines WHERE order_id IN chunk
        |
        v
Fetch Shipments WHERE order_id IN chunk
        |
        v
Write output for chunk
        |
        v
Release chunk memory
        |
        v
Next cursor / chunk
```

### 38.3. Memory and Transaction Boundaries

For long exports, design snapshot/freshness policies, streaming output, chunk boundaries, and retryability. Do not hold an `EntityManager` with tens of thousands of managed entities indefinitely when unneeded.

### 38.4. Do Not Clear If Lazy Fields Are Still Needed

After detaching entities, unloaded lazy associations become inaccessible. With flat DTO projections, reducing reliance on the persistence context makes chunk processing easier.

---

## 39. Query Plans and Optimizer When Joining Multiple Collections

A multi-join query can use:

- Nested loop joins.
- Hash joins.
- Merge joins.
- Index scans.
- Sequential scans.
- Sorts/aggregates.

Execution depends on the DBMS, statistics, indexes, and cardinality estimates.

### 39.1. What Does EXPLAIN Help Identify?

- Estimated vs. actual cardinality at each step.
- Join algorithm.
- Row counts before/after joins.
- Filter selectivity.
- Sort/hash memory.
- Table/index access.
- Timing/I/O when using `EXPLAIN ANALYZE` per DBMS.

### 39.2. PostgreSQL Example

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, l.id, s.id
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN shipments s ON s.order_id = o.id
WHERE o.status = 'PAID';
```

Run `EXPLAIN ANALYZE` only in permitted environments/volumes because it **executes the query**. For `SELECT`s it is normally safe for data, yet can still consume substantial resources in production.

### 39.3. Bad DBA Statistics Can Make It Worse

If the optimizer underestimates the size of a `JOIN` result, it may pick a poor plan. Indexes/stats can improve the plan, yet you must fix the **fetch shape** when logical cardinality is too high.

---

## 40. Measuring Properly: Query Count and Row Count

Metrics to collect:

1. Number of SQL statements emitted.
2. Actual rows read by JDBC or returned by the DB.
3. SQL payload size / bytes.
4. Endpoint p50/p95/p99 latency.
5. DB execution time and plans.
6. Database CPU/I/O.
7. Entity load / collection fetch counts.
8. JVM heap/GC/hydration cost.
9. Result entity IDs and collection sizes.
10. Pagination/ordering correctness.
11. Cache hit rate and cold/warm effects.
12. Concurrent load / connection pool behavior.

### 40.1. Hibernate Statistics

Hibernate provides `SessionFactory.getStatistics()` and counters such as query execution count, entity load count, and collection fetch/load counts depending on version.

```java
org.hibernate.SessionFactory sf =
    emf.unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics stats =
    sf.getStatistics();

stats.setStatisticsEnabled(true);
stats.clear();

// Execute the test workload here.

System.out.println(
    "Statements prepared: "
        + stats.getPrepareStatementCount());

System.out.println(
    "Entity loads: "
        + stats.getEntityLoadCount());

System.out.println(
    "Collection loads: "
        + stats.getCollectionLoadCount());
```

These APIs/counters are Hibernate-specific. Cross-check your version and understand that they **do not always directly provide JDBC row counts** for every SQL query.

### 40.2. Measuring SQL Rows Requires the Right Tool

Use a JDBC proxy/instrumentation, SQL logging paired with a DB profiler, execution statistics, driver instrumentation, or query plans with actual rows. Enabling `hibernate.show_sql=true` alone does not tell you how many rows each query returned.

### 40.3. Do Not Look Only at the Java Result List

A multi-join query might return a `List` of only 20 unique Orders while JDBC processed 10,000 rows.

### 40.4. Fair Comparisons

Hold constant the dataset, DB statistics, transaction isolation, fetched columns, page size, cache warmth, and concurrency. If approach A returns all children while B returns only counts, they are **not functionally equivalent** and must not be compared as two ways of doing the same job.

---

## 41. Experiment A: Reproducing Row Multiplication in SQL

Fixture:

```text
Order #42
  3 OrderLines
  4 Shipments
```

Run:

```sql
SELECT COUNT(*) AS joined_rows
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN shipments s ON s.order_id = o.id
WHERE o.id = 42;
```

Expected `joined_rows = 12` if data is valid and no other filters exist.

### 41.1. Compare with Split Queries

```sql
SELECT COUNT(*)
FROM order_lines
WHERE order_id = 42;

SELECT COUNT(*)
FROM shipments
WHERE order_id = 42;
```

Expected 3 and 4.

### 41.2. Test Empty Cases

- 0 Lines / 4 Shipments.
- 3 Lines / 0 Shipments.
- 0 Lines / 0 Shipments.
- 1 Line / 1 Shipment.

Confirm the formula `max(1, lines) × max(1, shipments)` for simple `LEFT JOIN` cases.

### 41.3. Do Not Use `COUNT(*)` Over the `JOIN` to Count Lines

If the query also joins Shipments, `COUNT(l.id)` counts Lines repeatedly per Shipment. Use an appropriate aggregation strategy or query Lines separately.

---

## 42. Experiment B: `MultipleBagFetchException`

Use Hibernate with two collections having bag semantics.

```jpql
SELECT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.shipments
WHERE o.id = :id
```

### 42.1. What to Record

- Hibernate ORM version.
- Whether `List` mappings have `@OrderColumn`.
- Exception type / root cause.
- Whether the exception fires before or after SQL.
- Whether another fetch-join query already ran.
- Whether `@EntityGraph` changes behavior.

### 42.2. What to Conclude

The exception reflects a Hibernate restriction when fetching multiple bag collections simultaneously, not a portable JPA exception that every provider is required to throw under the same class.

### 42.3. Do Not Use Set Conversion as the Sole "Optimal Answer"

You can test `Set` mapping in a separate model **with proper equality**, and measure SQL row count. If the query runs yet still returns 12 rows, it proves the two problems are distinct.

---

## 43. Experiment C: `DISTINCT` Does Not Eliminate `JOIN` Cost

Prepare a mapping/query valid for the provider to join two collections, such as two `Set` associations in a sandbox with proper test `equals`/`hashCode`.

1. Run the query without `DISTINCT`.
2. Record SQL and rows.
3. Run the query with `DISTINCT`.
4. Record SQL and rows.
5. Compare unique Order ID counts.
6. Compare actual collection sizes.
7. Record Hibernate version.
8. Measure latency/memory.

### 43.1. Conceptual Expectation

`DISTINCT` can keep the root entity result list unique per semantics, yet when child columns differ, SQL join rows can still equal the product.

### 43.2. Do Not Assume SQL `DISTINCT` Is Pushed Down Everywhere

Providers/versions handle duplicate root references via different mechanisms. Inspect actual SQL and plans rather than guessing from JPQL text.

---

## 44. Experiment D: Loading Two Collections via Two Queries

1. Use the same `EntityManager`.
2. Query `LEFT JOIN FETCH o.lines`.
3. Query `LEFT JOIN FETCH o.shipments`.
4. Verify both collections are initialized.
5. Assert each collection has the exact element count.
6. Record SQL statement count.
7. Record total SQL rows.
8. Try calling `em.clear()` between queries and explain the differing behavior.
9. Try swapping the order of the two fetch queries.
10. Compare against a single multi-collection `JOIN` query.

### 44.1. Logical Result

An Order with 3 Lines + 4 Shipments must have exact child IDs:

```text
lines: [L1, L2, L3]
shipments: [S1, S2, S3, S4]
```

List duplicates caused by join explosion are unacceptable.

### 44.2. Correctness Before Performance

A test succeeds only when the data graph is accurate; only then compare SQL rows. Do not trade an incomplete graph for a fast response.

---

## 45. Experiment E: Page IDs Then Fetch Graph

Dataset:

```text
100 Orders
each Order has 10 Lines
each Order has 8 Shipments
```

Procedure:

1. Pick page size 20.
2. Query 20 Order IDs ordered by `createdAt DESC, id DESC`.
3. Fetch Lines for those IDs.
4. Fetch Shipments for those IDs.
5. Restore Java result ordering.
6. Assert the result has exactly 20 unique Orders.
7. Assert each Order has 10 Lines and 8 Shipments.
8. Record statement count / row count / memory.
9. Try page 2.
10. Compare against pagination over a collection fetch join (sandbox only).

### 45.1. Expected Row Counts

Multi-join fetching 20 Orders:

```text
20 × 10 × 8 = 1,600 joined rows
```

Split fetch:

```text
20 parent ID rows
200 line-join rows
160 shipment-join rows
total ~380 rows
```

If queries fetch Lines and Shipments by joining with parent, each collection query returns its corresponding row count (with empty collections adding preserved-parent rows), without cross-multiplication.

---

## 46. Experiment F: Fail-on-Pagination Guard

1. Enable `hibernate.query.fail_on_pagination_over_collection_fetch=true`.
2. Write a JPQL query `LEFT JOIN FETCH o.lines`.
3. Call `setFirstResult(0)` and `setMaxResults(20)`.
4. Execute against a test DB with multiple Orders/Lines.
5. Record Hibernate exception/warning behavior.
6. Replace with two-step parent IDs.
7. Confirm the guard no longer triggers.
8. Assert exact unique parent count.

### 46.1. Why Failing Fast Matters

It turns a silent performance bug (in-memory pagination) into a test failure caught early.

### 46.2. Not Mandatory on Every JPA Provider

The property is Hibernate-specific. On other providers, look for equivalent settings or write integration tests enforcing pagination semantics.

---

## 47. Experiment G: Batch Fetching

Fixture of 60 Orders and two `LAZY` collections.

1. Disable batch fetching.
2. Load 60 Orders.
3. Access `lines` and `shipments` in the same context.
4. Record SQL count.
5. Enable `hibernate.default_batch_fetch_size=16`.
6. Repeat with equivalent `EntityManager`/cache state.
7. Record batched `SELECT` count.
8. Try batch sizes 32 and 64.
9. Inspect SQL `IN` clauses.
10. Measure latency / DB plan / parameter count.
11. Compare against explicit split queries.

### 47.1. Do Not Use `sleep` to Measure "Faster"

Use warm-up and multiple repetitions with an appropriate profiler/benchmark harness, not a single wall-clock reading to claim performance.

---

## 48. Experiment H: SUBSELECT Fetching

1. Map Lines with Hibernate `@Fetch(SUBSELECT)`.
2. Load 50 Orders via one query.
3. Access Lines of one Order.
4. Observe which collections are loaded alongside it.
5. Access Lines of the remaining Orders.
6. Record SQL statements.
7. Repeat with a small page size.
8. Repeat with a persistence context holding many additional Orders.
9. Evaluate overfetch and memory.
10. Compare against batch fetching.

### 48.1. Key Point

`SUBSELECT` can cut N+1, yet does not guarantee loading only the exact Orders you intend to serialize. Observe actual SQL, role, and session scope.

---

## 49. Experiment I: DTO Projection with Three Flat Queries

1. Create `OrderRow`, `LineRow`, and `ShipmentRow`.
2. Query a page of `OrderRow`s.
3. Query `LineRow`s by IDs.
4. Query `ShipmentRow`s by IDs.
5. Group by `orderId`.
6. Assemble `OrderResponse`.
7. Assert exact Orders/Lines/Shipments counts.
8. Verify responses contain no JPA proxies.
9. Measure memory and JDBC rows.
10. Compare with the managed-graph approach.
11. Try large child data selecting only needed columns.
12. Try zero children to verify empty arrays.

### 49.1. Ordering Note

`Collectors.groupingBy` does not express business ordering of Lines/Shipments by itself. Query `ORDER BY lineNumber` or `id` and preserve insertion order in lists, or sort explicitly after grouping per business rules.

---

## 50. Experiment J: Counts-Only Dashboard

1. Create 1,000 Orders.
2. Give each Order 100 Lines and 5 Shipments.
3. Build a page needing only `lineCount` and `shipmentCount`.
4. Try fetching the graph and calling `getLines().size()`.
5. Try two `COUNT GROUP BY` queries.
6. Compare SQL rows/bytes/latency.
7. Assert identical counts.
8. Test a parent without children.
9. Test filtering by child using `EXISTS`.
10. Compare `EXPLAIN` plans.

---

## 51. Experiment K: Nested To-Many vs. Sibling To-Many

Build:

```text
Order
  Lines
     Discounts
  Shipments
```

1. With 3 Lines, each Line having 2 Discounts, join `Order → Lines → Discounts`.
2. Count rows: around 6 for this branch.
3. Add `JOIN Order → Shipments` with 4 Shipments.
4. Count rows: potentially around 24.
5. Explain why the sibling branch multiplies the nested branch's result.
6. Design a fetch split: one query for Lines/Discounts, one query for Shipments.
7. Test high fan-out and observe cardinality.
8. Compare batch/subselect strategies.

### 51.1. Do Not Force Every Graph into One Formula

`JOIN` types, filters, conditions, and optionality change actual row counts. Formulas are estimation tools, not substitutes for SQL `EXPLAIN`/testing.

---

## 52. Experiment L: Checking Consistency Between Two Queries

1. Query page IDs in Transaction A.
2. Before fetching Shipments, have Transaction B insert a Shipment and commit.
3. Query Shipments in A.
4. Observe results under `READ COMMITTED`.
5. Repeat under `REPEATABLE READ` per DBMS.
6. Compare MVCC/locking semantics.
7. Determine freshness requirements for the endpoint.
8. If needed, apply suitable snapshot / transaction isolation / optimistic version policies.
9. Do not just use `readOnly=true` and assume the same snapshot.

---

## 53. Experiment M: Limits of the `Set` Workaround

1. Create mappings with `Set<OrderLine>` and `Set<Shipment>`.
2. Choose an equality/`hashCode` strategy suited to entity lifecycle.
3. Fetch-join both `Set`s.
4. Assert collection element counts.
5. Measure SQL row count.
6. With 10×8 children, verify ~80 rows.
7. Refactor to two queries while keeping `Set` semantics.
8. Compare SQL rows/memory.
9. Evaluate whether sort order is needed.
10. Document that "does not throw an exception" does not mean "optimal".

---

## 54. Experiment N: Query Filtering Parents with `EXISTS`

1. Create Orders with multiple Lines sharing the same SKU.
2. Query parent IDs using `JOIN` + `DISTINCT`.
3. Query parent IDs using `EXISTS`.
4. Assert identical ID sets.
5. Measure SQL plans/row counts.
6. Paginate 20 IDs.
7. Fetch full Lines/Shipments separately.
8. Verify parent filtering does not leave collections containing only SKU-matching Lines.
9. Record behavior when no matching child exists.

---

## 55. Experiment O: Chunked Export

1. Create 10,000 Orders in the test database.
2. Use keyset pagination of 200 IDs/chunk.
3. Query flat `OrderRow`s, `LineRow`s, and `ShipmentRow`s.
4. Build output chunk by chunk.
5. Release chunk buffers.
6. Measure peak memory.
7. Simulate mid-chunk failure and resume-cursor policy.
8. Verify no duplicated or skipped IDs when dataset is stable.
9. Evaluate isolation/freshness under concurrent writes.
10. Compare against one multi-join fetching all data.

---

## 56. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | Fix Direction |
|---|---|---|
| One query very slow despite SQL count=1 | Joining multiple to-many generates too many rows | Split fetch, DTO, measure rows |
| `MultipleBagFetchException` | Fetching multiple bags at once in Hibernate | Split queries, review mapping semantics |
| `DISTINCT` fails to reduce network | Child tuples differ so SQL rows stay high | Avoid sibling joins |
| Page size=20 yet Hibernate loads thousands of Orders/Lines | Collection fetch + in-memory pagination | Page IDs first, enable fail-on-pagination guard |
| Page returns fewer than 20 Orders | Paginating `JOIN` rows then deduplicating parents | Paginate parent IDs |
| `Set` lets query run yet remains slow | Does not cure row multiplication | Split queries |
| `List` loses ordering after switching to `Set` | Changed domain semantics | Use proper collection type |
| `Set` loses child after persist | Broken `equals`/`hashCode` with generated IDs | Design stable equality |
| `@OrderBy` does not fix bag exception | No persistent list index | Do not rely on `@OrderBy` as `@OrderColumn` |
| `@EntityGraph` still generates huge SQL | Provider joins multiple collections | Inspect SQL; split fetch |
| `EAGER` triggers unexpected `SELECT`s | Mapping mandates broad fetch | `LAZY` + use-case fetch plans |
| Controller throws `LazyInitializationException` | DTO/entity reads `LAZY` outside context | Load in service transaction, DTO |
| N+1 during JSON serialization | Serializer accesses `LAZY` | DTO + batch/split fetching |
| Second query fails to populate collections on existing object | Different EM or `clear`/`detach` between queries | Keep same persistence context |
| Orders returned out of order after `IN` query | SQL `IN` does not guarantee order | Reorder by original page IDs |
| `IN` has too many params | Page/export chunk too large | Chunk IDs, benchmark |
| Parent filtered by child yet collection misses rows | Misusing fetch join + child filter | `EXISTS` to filter parent, fetch collection separately |
| Count query inflates numbers | `COUNT` over multi-join | Aggregate separately or appropriate `DISTINCT` |
| Cache hits yet SQL query remains heavy | Query plan/fetch shape produces many rows | Measure JDBC rows, do not rely on cache |
| `SUBSELECT` loads too many collections | Broad parent selection / session scope | Benchmark, use batch/explicit queries |
| `READ COMMITTED` returns different snapshots across queries | Concurrent writes | Define isolation/freshness contract |
| Hibernate stats omit SQL row count | Counter is not row count | JDBC proxy / DB profiler |
| Index exists yet SQL still bloats | Index does not change join cardinality | Fix fetch strategy |
| Multiple bag missed in H2 tests | Different mapping/provider/config | Integration test on target stack |
| DTO query throws constructor error | Mismatched types/FQCN | Check JPQL constructor projection |
| Page sort by `createdAt` unstable | Multiple parents share timestamp | Add unique ID tie-breaker |
| Spring Data `countQuery` wrong | Content query has joins/fetches altering count semantics | Write dedicated `countQuery` |

---

## 57. Pre-Merge Fetch-Plan Design Checklist

| Question | Confirm |
|---|---|
| Which parent fields does the endpoint need? | Select only needed fields |
| How many child collections does the endpoint need? | Can they be split or paginated? |
| Are collections independent siblings? | Risk of cardinality product |
| Average/max child counts? | Use realistic data distributions |
| Can one parent hold an enormous collection? | Separate pagination/chunking |
| Do `List` mappings have bag semantics? | Test on target Hibernate version |
| Is there a `MultipleBagFetchException`? | Split fetch / evaluate mapping |
| Using `Set` just because of the exception? | Do not alter semantics lightly |
| Using `@OrderColumn`/`@OrderBy`? | Understand the difference |
| Does the query use `DISTINCT`? | Do not assume it cures row explosion |
| Does the query paginate parents? | IDs first, never `LIMIT` join rows |
| Is Hibernate pagination guard enabled? | Recommended to verify |
| Is parent ordering restored after `IN`? | Sort/map by IDs |
| Does the query filter by child? | `EXISTS` or parent-level selection |
| Need full children or only counts? | Aggregate if counts suffice |
| Can to-one associations be fetched with parent? | Consider single-valued joins |
| Does `@EntityGraph` span multiple collections? | Inspect actual SQL |
| Measured `BatchSize`/`default_batch_fetch_size`? | Compare SQL count/rows |
| Is `SUBSELECT` scope clear? | Test parent selection |
| Does DTO projection fit? | Avoid managed graph if read-only |
| Are collections loaded in the same persistence context? | Do not `clear` between queries |
| Risk of `LazyInitializationException`? | DTO inside transaction |
| Are cache layers present? | Isolate cache effects when measuring |
| Measured SQL row count? | JDBC/DB execution metrics |
| Measured p95/p99 latency? | Measure under realistic load |
| Inspected database `JOIN` plan? | `EXPLAIN` |
| Are foreign keys properly indexed? | Helps split queries |
| Are LOB columns duplicated? | Projections limit row width |
| Is page count query accurate? | Count parents |
| Is concurrency across queries acceptable? | Isolation/freshness |
| Is tenant authorization enforced on child queries? | Prevent data leaks |
| Are exports chunked? | Bounded memory |
| Integration tested against target DB? | Avoid relying solely on H2 |
| Regression tested with large cardinality? | 10×8, 100×100 fixtures |
| Tested empty collections? | `LEFT JOIN` behavior |
| Any duplicate child IDs in results? | Assert set/sequence per business rules |
| Tested deterministic sort/order? | Yes |
| Does code return only business-required data? | No overfetch |

---

## 58. Misconceptions to Avoid

### 58.1. "One SQL is always faster than three SQLs"

False. A single SQL `JOIN` can transfer and hydrate tens of thousands of duplicated rows, whereas three queries transfer linear total data.

### 58.2. "`JOIN FETCH`ing every collection permanently fixes N+1"

It can swap N+1 for row explosion and multiple-bag issues. Fetch optimization must control both statement count and cardinality.

### 58.3. "`DISTINCT` removes all duplicated `JOIN` rows"

False. When Line/Shipment columns differ, SQL rows are distinct tuples. Root entity deduplication does not eliminate network/DB work.

### 58.4. "Result list having one Order means SQL returned only one row"

False. The entity identity map can materialize one Order from many JDBC rows.

### 58.5. "Hibernate `MultipleBagFetchException` is an error in every JPA provider"

False. It is a Hibernate limitation/exception. JPA does not require every provider to throw the same exception class.

### 58.6. "Changing `List` to `Set` fixes all performance problems"

False. It changes collection semantics and may avoid the exception, yet SQL rows still multiply.

### 58.7. "`@OrderBy` and `@OrderColumn` are the same"

False. `@OrderBy` sorts by an attribute; `@OrderColumn` maintains a persistent `List` index/position.

### 58.8. "`@EntityGraph` always avoids Cartesian products"

False. `EntityGraph` describes attributes to fetch; the provider still decides SQL shapes.

### 58.9. "`FetchType.EAGER` always executes one SQL"

False. `EAGER` can use secondary selects and overfetch data across all use cases.

### 58.10. "Paginated collection `JOIN FETCH` always `LIMIT`s the exact parent count in DB"

False. Hibernate may paginate in memory or error out; an SQL `LIMIT` on `JOIN` rows does not equate to `LIMIT`ing parent count.

### 58.11. "Adding `DISTINCT` to a paginated fetch join fixes paging"

False. You must design parent-level pagination (IDs/keyset) before fetching collections.

### 58.12. "`WHERE IN :ids` guarantees ID order"

False. SQL does not guarantee ordering without `ORDER BY`. Restore order by page IDs or use DBMS-appropriate `CASE` ordering.

### 58.13. "Splitting into two queries creates two different Order objects"

False if the same persistence context manages the same entity identity. `em.clear()` / transaction boundaries can alter that.

### 58.14. "Batch fetching makes collections `EAGER`"

False. It optimizes how `LAZY` collection loads are batched when accessed.

### 58.15. "`SUBSELECT` loads only the single needed collection"

Not by default. It can load the same collection role for many parents in context / subselect selection.

### 58.16. "DTO projections must always pass through an entity graph first"

False. JPQL constructor queries can return scalar fields directly from the DB without hydrating a managed entity graph.

### 58.17. "To count Lines, you must load all Lines"

False. Use a `COUNT`/`GROUP BY` query.

### 58.18. "`COUNT(DISTINCT)` always lets the database skip row multiplication"

False. The database may still have to process join combinations prior to aggregation. Measure plans.

### 58.19. "An index on FK eliminates row multiplication"

False. Indexes speed up access, not the number of combinations in an SQL `JOIN`.

### 58.20. "`readOnly` transactions automatically create a consistent snapshot across queries"

False. Isolation semantics belong to DBMS/transaction configuration, not the `readOnly` hint alone.

### 58.21. "`LazyInitializationException` should be fixed with OSIV or all-`EAGER`"

Not a sustainable performance solution. Use DTOs / explicit service-level fetch plans.

### 58.22. "Joining parent→child→grandchild is always like joining two sibling collections"

False. A nested chain scales with child grandchildren; independent sibling branches multiply each other.

### 58.23. "One latency measurement is enough to choose a fetch strategy"

False. Warm/cold cache, dataset cardinality, DB plans, concurrency, and GC all matter.

### 58.24. "If JSON has 20 Orders, the `JOIN` cost is small"

False. One Order with thousands of child records can multiply massively even on a small page.

---

## 59. Review Questions

1. What is the N+1 problem?
2. How does row multiplication differ from N+1?
3. Roughly how many `LEFT JOIN` rows do two independent collections of 3 and 4 elements produce?
4. Why do 3 Lines and 4 Shipments not produce 7 `JOIN` rows?
5. What is the estimation formula for two sibling `LEFT JOIN` collections?
6. How do empty collections affect `LEFT JOIN` results?
7. Why can unique Java entities be far fewer than SQL rows?
8. What types of overhead increase as JDBC rows grow?
9. Why is SQL statement count not the sole performance metric?
10. When is `JOIN FETCH` of a single collection appropriate?
11. What are the two risks of `JOIN FETCH`ing two collections?
12. Is `MultipleBagFetchException` a standard JPA exception?
13. What are bag semantics?
14. Is a Java `List` always an indexed persistent `List`?
15. How does `@OrderColumn` differ from `@OrderBy`?
16. Why does changing `List` to `Set` not remove SQL multiplication?
17. What must be considered for `Set` entity `equals`/`hashCode`?
18. What does `SELECT DISTINCT root` do in JPQL?
19. Why does SQL `DISTINCT` not remove rows that have differing Line/Shipment IDs?
20. How does Hibernate 6 differ from older versions in root duplicate handling?
21. How do you load Lines and then Shipments within the same `EntityManager`?
22. Why must you not call `em.clear()` between the two fetch queries?
23. When splitting into two queries, how do row counts change for 3×4 collections?
24. Why is paginating directly on a collection `JOIN FETCH` dangerous?
25. Which Hibernate property helps fail fast on pagination over collection fetch?
26. What is the first step of two-phase page fetching?
27. Why sort by both `createdAt` and ID?
28. Does `IN :ids` guarantee order?
29. How do you restore the order of parent page IDs?
30. Why must an empty IDs list be handled before an `IN` query?
31. When must an `IN` list be split into chunks?
32. What problem does `BatchSize` solve?
33. What is `hibernate.default_batch_fetch_size` used for?
34. Does batch fetching turn fetch type into `EAGER`?
35. What is `SUBSELECT` fetching?
36. How can `SUBSELECT` overfetch?
37. Does `EntityGraph` guarantee a join strategy?
38. Does `EAGER` completely eliminate N+1?
39. Why do flat DTO queries usually fit read-only responses?
40. How do you group `LineRow` and `ShipmentRow` by `orderId`?
41. Why is fetching Lines unnecessary to display `lineCount`?
42. What cost can `COUNT DISTINCT` with two joins still incur?
43. When filtering parents by a matching child, what benefit does `EXISTS` provide?
44. Why can filtering children directly on a fetch join leave the collection incomplete?
45. How does parent-to-child-to-grandchild differ from two sibling branches?
46. If a third sibling collection is added, how does row explosion grow?
47. Why do LOB columns worsen duplicated-row costs?
48. What information does `EXPLAIN ANALYZE` help observe?
49. Does Hibernate Statistics directly report exact JDBC row counts for every query?
50. What tools measure actual rows/bytes?
51. What is the sequence for benchmarking two fetch plans fairly?
52. Why is returning entities directly from a controller risky?
53. When should separate child pagination be used?
54. When are counts-only DTOs an appropriate choice?
55. How should a large export organize memory and pages/chunks?
56. Can inconsistent responses happen between two `SELECT`s under `READ COMMITTED`?
57. Does `@Transactional(readOnly=true)` guarantee `REPEATABLE READ`?
58. Why does keyset pagination still need split child fetches?
59. How do you test child counts properly after multi-query loads?
60. For 50 Orders, each with 20 Lines and 5 Shipments, estimate `JOIN` rows vs. split-fetch rows.
61. Why can a query that throws no exception still be very slow?
62. Should a `COUNT(parent)` query contain `FETCH JOIN`?
63. Why do cache hits not fix a query shape causing data multiplication?
64. When is `JOIN`ing one collection + secondary select better than DTO projection?
65. How do you determine the best fetch plan for your endpoint?

---

## 60. End-of-Lesson Cheat Sheet

| Situation | Principle | Direction |
|---|---|---|
| 1 parent, 1 small collection | `JOIN FETCH` can be reasonable | Measure rows |
| 1 parent, 2 sibling collections | Rows ≈ product of child counts | Split fetch |
| Hibernate two bags | `MultipleBagFetchException` | Do not multi-join bags |
| Change `List` to `Set` | Does not fix row explosion | Change only if domain semantics fit |
| Use `DISTINCT` | Deduplicates roots, does not cut `JOIN` work | Optimize query shape |
| Page parents + collections | Never paginate SQL join rows | Page IDs first |
| `WHERE id IN :ids` | Does not preserve order | Reorder by original IDs |
| N+1 across many `LAZY` collections | Batch / Subselect / explicit fetch | Benchmark |
| JPA `EntityGraph` multiple to-many | No guarantee against multiplication | Inspect SQL |
| Summary endpoint needs only counts | Never load full collections | `COUNT GROUP BY` |
| API needs only a few fields | Do not hydrate managed graph | DTO projection |
| Filter parent by child | Avoid multiplying top-level rows | `EXISTS` |
| One to-many chain | Cardinality follows nested branch | Calculate from graph |
| Large LOB on parent | Row width amplification | Projection |
| Export many Orders | Do not hold huge managed graph | Chunk + DTO |
| Need consistent snapshot | Multiple queries can see differing data | Isolation / transaction policy |
| Realistic analysis | SQL count is not enough | Rows, bytes, plan, heap, latency |
| Hibernate pagination warning | May paginate in memory | Fail-on-pagination guard |
| Suspected child duplicates | Check IDs/sizes in tests | Verify mapping/queries |

### Decision Diagram

```text
                  NEED TO LOAD ORDER AND RELATIONS
                              |
                              v
                     Need only a few columns?
                         /          \
                       YES           NO
                        |              |
                        v              v
                 DTO projection   How many to-many?
                        |          /           \
                        |       0 or 1       2 or more
                        |          |             |
                        |          v             v
                        |       Consider    Sibling sets?
                        |       JOIN FETCH       |
                        |                        v
                        |                 Avoid simultaneous JOIN
                        |                        |
                        |                        v
                        |              Parent pagination?
                        |                 /             \
                        |               YES             NO
                        |                |                |
                        |                v                v
                        |          Query page IDs      Split fetch
                        |                |             / batch
                        |                v
                        |        Fetch collections
                        |        in separate queries
                        |                |
                        +----------------+
                              |
                              v
                 Verify complete/accurate data
                              |
                              v
                  Measure SQL rows, query count,
                    network, heap, latency
                              |
                              v
                   Select fetch plan based on
                      realistic workload
```

**Final principle:** The goal of JPA performance is not stuffing every relationship into **a single `SELECT` statement**, but **returning accurate data with reasonable total rows, round trips, and memory**. When multiple independent to-many collections are `JOIN FETCH`ed simultaneously, SQL row counts can grow multiplicatively even though Java holds a single managed parent and `DISTINCT` deduplicates the result list. Hibernate's `MultipleBagFetchException` is another symptom of the same fetch-plan risk, yet changing `List` to `Set` does not remove `JOIN` cost. For paginated endpoints, **page parent IDs first**, then **fetch each collection independently within the same persistence context** or use batching/subselect; for read-only APIs, consider **DTO/aggregate projections** and load only genuinely needed fields. Finally, prove your choice with **SQL row counts, query plans, cache-aware benchmarks, and high-cardinality integration tests**, rather than optimizing by SQL statement count alone.
