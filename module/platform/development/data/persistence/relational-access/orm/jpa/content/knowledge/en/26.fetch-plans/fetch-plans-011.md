# Avoiding Fetching Multiple Collections That Multiply Result Rows

In JPA, optimizing a **fetch plan** is not simply a matter of adding as many `JOIN FETCH` clauses as possible. A single query loading a parent entity together with **two or more collection relationships** can produce far more SQL rows than the number of entities actually needed. This phenomenon is commonly known as **row multiplication**, **per-root Cartesian product**, or **Cartesian explosion**.

For example, an order has 8 order lines and 5 payments. When using two `LEFT JOIN FETCH` clauses in the same query:

```sql
select distinct o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
where o.id = :id
```

the database may return **8 × 5 = 40 SQL rows** to represent **1 order, 8 order lines, and 5 payments**. If the same query retrieves 1,000 similarly structured orders, total intermediate data can reach around **40,000 rows** even though actual child entities number only around 13,000 plus 1,000 parents. With larger collections or a third collection, row counts escalate rapidly.

In Hibernate, the issue has another manifestation: simultaneously fetching multiple collections mapped with **bag** semantics may cause the provider to reject the query with `MultipleBagFetchException`. Switching `List` to `Set` solely to bypass the exception does not eliminate the SQL multiplication; it can merely trade an **immediate visible error** for a **silent data explosion**.

This lesson covers how to recognize the problem, estimate cost from element counts, distinguish bag/list/set, understand `DISTINCT` limits, design controlled multi-query fetch plans, combine safe pagination, use batch/subselect fetching and DTO projections, and verify actual JPA provider behavior. This content belongs to the **Fetch Plans** section of the **Data Persistence Relational Access ORM JPA** topic.

## 1. Two seemingly opposite problems: N+1 and row multiplication

When optimizing JPA, we often encounter **N+1 queries**:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select o from PurchaseOrder o",
        PurchaseOrder.class)
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
```

If `lines` is loaded lazily without batch fetching, the provider may execute:

```text
1 query to fetch the list of orders
+ 1 query for order 1's lines
+ 1 query for order 2's lines
+ ...
+ 1 query for order N's lines
```

Seeing many SQL queries, a common reflex is switching all associations to EAGER or stuffing everything into `JOIN FETCH`:

```sql
select o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
```

This can reduce round-trips yet introduces another problem: **SQL rows get multiplied**, bandwidth rises, database/JDBC/ORM CPU spikes, RAM grows, and pagination becomes unreliable.

The optimization goal is not:

> Always execute the fewest queries possible.

Rather, it is:

> **Load the exact data needed in a reasonable number of queries, keeping intermediate row counts and object graph size within controlled bounds.**

### 1.1. Comparing the two extremes

| Fetch plan | Statement count | Intermediate rows/volume | Risks |
|---|---:|---|---|
| Individual lazy loads, no batch | Potentially N+1 or 1+2N | Each query is usually small | Many round-trips, high latency |
| JOIN FETCH two collections | Potentially one query | Size near product of collection sizes | Cartesian explosion, bag exception, broken pagination |
| Root query + separate collection queries | Typically a small fixed count | Near sum of collection sizes | Requires managing persistence context and ID bounds |
| Root query + batch fetching | Scales by batch count | Near total requested elements | Multiple batch queries, provider-dependent |
| Selective DTO projection | Depends on query | Strictly needed columns/rows | No managed entities; requires result mapping |

No single fetch configuration is optimal for every endpoint. Fetch plans must follow the **use case**.

## 2. Data model used throughout

Suppose an order has:

- General `PurchaseOrder` info.
- Multiple `OrderLine` items.
- Multiple `Payment` records.

Diagram:

```text
                     PurchaseOrder
                       id, code
                       /      \
                      /        \
                     v          v
                OrderLine     Payment
                quantity      amount
                productSku    method

                  1:N          1:N
```

### 2.1. Parent entity

```java
package example.shop;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "order_code", nullable = false)
    private String orderCode;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<Payment> payments = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getOrderCode() { return orderCode; }
    public Instant getCreatedAt() { return createdAt; }
    public List<OrderLine> getLines() { return lines; }
    public List<Payment> getPayments() { return payments; }
}
```

### 2.2. OrderLine entity

```java
package example.shop;

import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_sku", nullable = false)
    private String productSku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public Long getId() { return id; }
    public String getProductSku() { return productSku; }
    public int getQuantity() { return quantity; }
}
```

### 2.3. Payment entity

```java
package example.shop;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "payments")
public class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "amount", precision = 15, scale = 2,
            nullable = false)
    private BigDecimal amount;

    @Column(name = "method", nullable = false)
    private String method;

    protected Payment() {}

    public Long getId() { return id; }
    public BigDecimal getAmount() { return amount; }
    public String getMethod() { return method; }
}
```

In this example, neither `List` has `@OrderColumn`. In Hibernate, they normally have **bag semantics**: database rows store no element position allowing the provider to reliably distinguish repeated occurrences of the same element when simultaneously fetching two bags.

**Note:** `List` in Java does not automatically mean every JPA `List` mapping is an indexed list. Check the exact mapping, `@OrderColumn`, provider configuration, and version.

## 3. How SQL row multiplication works

Suppose:

```text
purchase_orders
ID = 10

order_lines
L1 -> order 10
L2 -> order 10
L3 -> order 10

payments
P1 -> order 10
P2 -> order 10
```

A SQL query equivalent to two fetch joins:

```sql
SELECT o.id, o.order_code,
       l.id AS line_id, l.product_sku,
       p.id AS payment_id, p.amount
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN payments p ON p.order_id = o.id
WHERE o.id = 10;
```

Result:

| order_id | line_id | payment_id |
|---:|---|---|
| 10 | L1 | P1 |
| 10 | L1 | P2 |
| 10 | L2 | P1 |
| 10 | L2 | P2 |
| 10 | L3 | P1 |
| 10 | L3 | P2 |

**One order, three lines, two payments → six SQL rows.**

Reason: `order_lines` and `payments` are two **independent sets both joined to order**. For each line, the database must emit every matching payment in the JOIN output. Every `(line, payment)` pair appears even though the domain model has no "each line linked to each payment" relationship.

### 3.1. Formula for two LEFT JOINs

Let:

- `L_i`: number of lines for the i-th order.
- `P_i`: number of payments for the i-th order.

With two independent `LEFT JOIN`s, each order's row contribution is typically:

\[
R_i = \max(1,L_i)\times\max(1,P_i)
\]

Total SQL rows:

\[
R_{\text{total}} = \sum_{i=1}^{N}
     \max(1,L_i)\times\max(1,P_i)
\]

Whereas actual entity records needed are approximately:

\[
E_{\text{total}} = N + \sum_i L_i + \sum_i P_i
\]

These two quantities grow at drastically different rates.

Example with 1,000 orders, 8 lines and 5 payments each:

```text
Simultaneous JOIN FETCH:
    1000 x 8 x 5 = 40,000 SQL rows

Actual entities:
    1000 orders
    8000 order lines
    5000 payments
    total = 14,000 entities

Separate collection fetches:
    root query:     around 1000 rows
    lines query:    around 8000 rows
    payments query: around 5000 rows
```

At scale, the gap isn't just row counts: each JOIN row repeats parent columns and the other branch's child columns, inflating **bytes transferred over the network**.

### 3.2. What if there is a third collection?

An order has:

- 10 lines.
- 6 payments.
- 4 shipments.

Three independent `LEFT JOIN`s can produce:

\[
10 \times 6 \times 4 = 240
\]

rows for **just one order**.

Loading the three collections separately has child row counts `10 + 6 + 4 = 20`, plus the parent. This multiplicative effect can make a single SQL query vastly more expensive than several small queries.

### 3.3. Empty collection case

With `LEFT JOIN`, an empty collection still retains the parent with null child columns. For example, 5 lines and 0 payments:

```text
max(1,5) x max(1,0) = 5 SQL rows
```

With `INNER JOIN` instead of LEFT, the parent **can be dropped completely** when either collection is empty. Thus distinguish two separate questions:

1. Does joining multiply rows?
2. Does inner vs. outer join alter the set of returned parents?

These are two distinct issues.

## 4. Why can JPA still return just one parent entity?

Inside a persistence context, JPA applies an **identity map**: the same entity type and primary key within one persistence context normally correspond to a single managed entity instance.

Given the six SQL rows above:

```text
Row 1: Order#10, Line#1, Payment#1
Row 2: Order#10, Line#1, Payment#2
Row 3: Order#10, Line#2, Payment#1
...
```

the provider can recognize Order#10 and reuse one managed object instead of creating six separate `PurchaseOrder` instances. When materializing collections, the provider also deduplicates repeated child rows caused by the JOIN.

Yet this **does not eliminate intermediate row cost**:

- The database still executes the JOIN.
- The JDBC driver still processes the result set.
- Duplicate column data still travels across the network.
- The ORM still scans and decodes rows to identify entities/collections.
- Memory and CPU can rise even if the final parent object count is small.

Therefore:

> **The number of Java objects in the result does not directly reflect the SQL/JDBC cost required to produce them.**

### 4.1. Duplicate root references vs. duplicate database rows

A query `select o from PurchaseOrder o join o.lines l` can produce multiple result rows pointing to the same parent; whether the Java list repeats parent references depends on JPQL `DISTINCT`, query type, and provider version behavior.

Hibernate 6 automatically deduplicates root entity duplicates caused by `join fetch` when building entity results per its internal mechanics. Hibernate 5 and other providers may have different behaviors/recommendations. Still, **no version turns 40,000 SQL rows into 1,000 rows merely by deduplicating in Java**.

## 5. `JOIN FETCH`: powerful tool needing proper scope

JPQL `JOIN FETCH` requests loading an association alongside the root in the query:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.lines " +
        "where o.tenantId = :tenantId",
        PurchaseOrder.class)
    .setParameter("tenantId", tenantId)
    .getResultList();
```

This can be a solid plan if:

- Order count is reasonably bounded.
- Each order has a moderate number of lines.
- The use case truly needs `lines` immediately.
- The query does not paginate roots in a correctness-breaking way.

Problems emerge when adding **multiple independent to-many associations**:

```sql
select distinct o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
```

The query author asks the database to return data at the **granularity of `(line, payment)` combinations**, even though the domain wants two separate sets.

### 5.1. To-one fetches do not cause similar multiplication

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

Query:

```sql
select o
from PurchaseOrder o
join fetch o.customer
```

still usually has **one matching customer per order**, avoiding to-many cardinality multiplication (though row width and join cost still exist).

When loading substantial data, a common strategy is:

- **JOIN FETCH appropriate to-one associations**.
- **Load to-many collections in batches or separate queries**.

### 5.2. One to-many JOIN still increases row count

Even a single `LEFT JOIN FETCH o.lines` still creates roughly `max(1, L_i)` rows per order. That is often a fair trade-off when lines are needed and counts are small. The hazard is the **product of multiple collections**, not banning every to-many join.

## 6. Does `DISTINCT` solve Cartesian explosion?

A frequent reaction:

```sql
select distinct o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
```

`DISTINCT` can yield a list of **unique root entities** under JPQL semantics, yet it is no cure for row multiplication cost.

In the SQL output:

```text
Order#10, Line#1, Payment#1
Order#10, Line#1, Payment#2
Order#10, Line#2, Payment#1
Order#10, Line#2, Payment#2
```

every row genuinely has a distinct combination of columns. Even if the database performs `SELECT DISTINCT` over the full projection, it **cannot collapse** rows made distinct by Line/Payment IDs.

### 6.1. Two levels of DISTINCT

| Level | Meaning | Reduces cross-collection multiplication? |
|---|---|---|
| SQL `DISTINCT` | Eliminates rows completely identical across SQL projection | Cannot eliminate distinct child combinations |
| JPQL `select distinct o` | Requests unique root entities in result | Does not prevent SQL row multiplication |
| Provider hydration deduplication | Reuses entity identity, may filter root duplicates | Does not reduce rows returned by the DB |

Providers/versions vary in whether they push `DISTINCT` down to SQL. Never rely on an optimizer hint or provider-specific property to "fix" an inherently multiplicative join.

### 6.2. `DISTINCT` still has its uses

It is appropriate when querying with a collection JOIN and wanting unique roots in the returned list. Avoid **equating a deduplicated root list with a cheap SQL query**.

## 7. What is Hibernate's `MultipleBagFetchException`?

With the initial mapping:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@OneToMany(mappedBy = "order")
private List<Payment> payments;
```

if Hibernate treats both as **bags**, the query:

```java
em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "left join fetch o.payments",
    PurchaseOrder.class).getResultList();
```

may fail with:

```text
org.hibernate.loader.MultipleBagFetchException:
cannot simultaneously fetch multiple bags
```

Exact message wording and when the exception is thrown can vary by Hibernate version. This is a **Hibernate limitation on simultaneously fetching multiple bags**, not an exception mandated by Jakarta Persistence across all providers.

### 7.1. What is a bag?

In Hibernate collection semantics, a **bag** permits duplicate elements and has no persistent index distinguishing positions like an indexed list does.

Example:

```text
Bag:
    [A, A, B]  (duplicates permitted)
    no order index stored as part of the mapping

Indexed List:
    position 0 -> A
    position 1 -> A
    position 2 -> B

Set:
    {A, B}     (unique under equality semantics)
```

When joining two bags, a child element can appear repeatedly across result rows due to pairing with the other bag. Without an index or sufficient identity metadata to distinguish genuine duplicates from JOIN-induced repetition, reconstructing two bag collections from a flat result set becomes ambiguous.

### 7.2. `List` is not automatically an indexed list

In many Hibernate mappings, a `List` without `@OrderColumn` is treated with bag semantics, even though Java `List` has iteration order.

`@OrderBy`:

```java
@OrderBy("id ASC")
private List<OrderLine> lines;
```

only specifies the **sort order** by attribute/column when loading; it does not create a **position column** turning a bag into an indexed list for multiple-bag fetching.

With `@OrderColumn`:

```java
@OrderColumn(name = "line_position")
private List<OrderLine> lines;
```

the provider can persist element positions in the database, giving non-bag semantics. However, this **changes mappings, schema, and DML behavior**: inserts, deletes, and reordering trigger position updates, constraints, and migrations.

**Do not add `@OrderColumn` solely to silence an exception** if the domain does not genuinely need persistent list ordering.

### 7.3. The bag exception is not the only metric

A query fetching two `Set` collections may **not throw `MultipleBagFetchException`** yet still produce severe row multiplication.

Never conclude:

> No exception means the fetch plan is optimal.

Measure SQL rows, bytes, duration, memory, and actual entity/collection element counts.

## 8. Should you change `List` to `Set` to avoid the error?

A frequently shared trick is:

```java
@OneToMany(mappedBy = "order")
private Set<OrderLine> lines = new HashSet<>();

@OneToMany(mappedBy = "order")
private Set<Payment> payments = new HashSet<>();
```

In Hibernate, two `Set` collections can be fetched in one query without hitting the **multiple bag** error. Still, SQL can return `L_i × P_i` rows.

### 8.1. `Set` alters domain semantics

`Set` carries specific traits:

- Disallows duplicates per `equals()/hashCode()`.
- Lacks positional ordering like `List`.
- Collection mapping and Java iteration semantics can differ.
- For entities whose IDs are generated after `persist`, `equals`/`hashCode` must be carefully designed.

If business logic permits duplicate entries, `Set` may be unsuitable. Changing collection types to hide a SQL error without considering the domain can introduce subtle bugs or alter API behavior.

### 8.2. `Set` still burns CPU/memory deduplicating

Suppose `OrderLine#1` appears 5 times across SQL rows. The provider still has to detect and filter those duplicates when assembling the `Set`. Hydration cost remains.

### 8.3. Selection rule

Choose `List` when the domain requires ordering or list duplicate semantics; choose `Set` when the domain truly requires a unique set. **Fixing a fetch plan means changing query strategy**, not arbitrarily altering domain collections.

## 9. `FetchType.EAGER` is not a fix

In JPA:

```java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
```

does not mean "always fetch with one fast JOIN". EAGER requires the association to be preloaded via whichever mechanism the provider picks; the provider may use JOINs, secondary SELECTs, or a mix. EAGER reduces per-use-case control.

In practice, global EAGER across multiple to-many associations can:

- Slow down endpoints needing only the parent.
- Trigger N+1 or redundant queries depending on provider.
- Pull unneeded collections.
- Cause multiple bag exceptions or row explosions whenever plans combine JOINs.

The JPA default for `@OneToMany` and `@ManyToMany` is LAZY; usually **keep collections LAZY** and decide loading per query/use case.

**Also remember:** `FetchType.LAZY` does not mean "never loaded". Accessing the collection inside a transaction/session still issues SQL to load it.

## 10. The most common fix: splitting collection fetches

Suppose a use case needs **one order with lines and payments**. Instead of fetching both in a single SQL JOIN:

```java
PurchaseOrder order = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.lines " +
        "where o.id = :id",
        PurchaseOrder.class)
    .setParameter("id", orderId)
    .getSingleResult();

em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.payments " +
        "where o.id = :id",
        PurchaseOrder.class)
    .setParameter("id", orderId)
    .getResultList();

// Access after both queries run:
order.getLines();
order.getPayments();
```

Both queries here must execute in the **same persistence context**. JPA's identity map ensures the `PurchaseOrder` with that ID resolves to the exact same managed instance in that context; each query initializes its respective collection.

### 10.1. Why do two queries move less data?

With 8 lines and 5 payments:

```text
One query JOINing both:
    8 x 5 = 40 rows

Two queries:
    lines query:    8 rows
    payments query: 5 rows
    total:          13 rows
```

You pay one extra round-trip in exchange for far fewer intermediate rows. With larger collections, the savings can be dramatic.

### 10.2. Consistency between two queries

Because they are two SQL statements:

- Concurrent updates/inserts/deletes may occur between loading lines and loading payments.
- Within a transaction, isolation level determines whether both see the same snapshot.
- If business rules require a strict consistent snapshot, choose database isolation, locking, or workflow guarantees accordingly.

Splitting fetch queries does not automatically guarantee a **transaction-level snapshot**, yet it remains a primary technique for avoiding row multiplication.

### 10.3. Never use two separate EntityManagers expecting collections to merge

If query 1 runs on `EntityManager` A and query 2 on `EntityManager` B, parent instances are not shared. Once A closes, `order` is detached and B will not populate its collection.

To leverage the identity map, execute queries for the same entity graph inside **one shared persistence context and appropriate transaction**.

## 11. Lists of many orders: loading by an ID set

Typical use case: a screen needs the 50 latest orders along with lines and payments.

Plan:

1. Find the **IDs of the exact 50 parents** matching criteria and ordering.
2. Fetch orders + lines in a query bounded by those IDs.
3. Fetch orders + payments in another query bounded by the same IDs.
4. Combine results and **restore parent ordering** to match the original ID page.

This is **two-phase pagination + split collection fetching**. It may issue three SQL statements (one ID query plus two collection queries).

### 11.1. Phase 1 — Select the page of root IDs

```java
List<Long> ids = em.createQuery(
        "select o.id from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "order by o.createdAt desc, o.id desc",
        Long.class)
    .setParameter("tenantId", tenantId)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

Key points:

- The ID query fetches no collections, so pagination applies at **parent-row granularity**.
- `ORDER BY createdAt DESC, id DESC` includes a tie-breaker to avoid non-determinism on matching timestamps.
- Validate `pageIndex` and `pageSize`, guard multiplication overflow, and cap maximum page size.
- For very large datasets, keyset pagination can outperform OFFSET; the core rule remains **pick the parent page first**.

### 11.2. Phase 2 — Fetch the first collection

```java
if (ids.isEmpty()) {
    return List.of();
}

List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.lines " +
        "where o.id in :ids",
        PurchaseOrder.class)
    .setParameter("ids", ids)
    .getResultList();
```

Do not apply `setMaxResults(pageSize)` on the query with `JOIN FETCH o.lines`. The limit was already applied when **selecting parent IDs**, not when rows multiply across lines.

### 11.3. Phase 3 — Fetch the second collection

```java
em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.payments " +
        "where o.id in :ids",
        PurchaseOrder.class)
    .setParameter("ids", ids)
    .getResultList();
```

This query returns the parent objects already managed in the persistence context and populates their `payments`.

### 11.4. Phase 4 — Restore the page ID ordering

SQL `IN (:ids)` **does not guarantee rows return in the order of `ids` elements**.

To restore exact page ordering:

```java
Map<Long, PurchaseOrder> byId = orders.stream()
    .collect(Collectors.toMap(
        PurchaseOrder::getId,
        Function.identity()
    ));

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

Requires importing `java.util.*`, `java.util.function.Function`, and `java.util.stream.Collectors`. Here each ID maps to one parent; because `distinct o` was used, the collector avoids duplicate-key collisions. If a race deletes an order after phase 1, `byId` may miss that ID; `filter(Objects::nonNull)` illustrates skipping missing items, though production systems should establish a **clear policy for page drift/empty rows** instead of silently dropping entries blindly.

### 11.5. Are two fetch queries after the ID query mandatory?

No. Depending on the use case, you may:

- Have Phase 2 simply run `select o from PurchaseOrder o where o.id in :ids` for parents.
- Use lazy batch fetching to populate lines/payments on demand.
- Fetch one collection via JOIN and batch-load the other.

The aim is not hitting a fixed query count, but **bounding intermediate rows** and preserving pagination granularity.

## 12. Complete service example: paging IDs then fetching two collections

This example uses Spring and `@Transactional(readOnly = true)` to keep one persistence context throughout a service call. Transaction configuration is illustrative; Jakarta EE or resource-local JPA applications manage transactions differently.

```java
package example.shop;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

@Service
public class OrderReadService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<PurchaseOrder> findPageWithChildren(
            String tenantId, int pageIndex, int pageSize) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        if (pageIndex < 0 || pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid page");
        }

        long offset = (long) pageIndex * pageSize;
        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Page offset too large");
        }

        List<Long> ids = em.createQuery(
                "select o.id from PurchaseOrder o " +
                "where o.tenantId = :tenantId " +
                "order by o.createdAt desc, o.id desc",
                Long.class)
            .setParameter("tenantId", tenantId)
            .setFirstResult((int) offset)
            .setMaxResults(pageSize)
            .getResultList();

        if (ids.isEmpty()) {
            return List.of();
        }

        List<PurchaseOrder> roots = em.createQuery(
                "select distinct o from PurchaseOrder o " +
                "left join fetch o.lines " +
                "where o.id in :ids and o.tenantId = :tenantId",
                PurchaseOrder.class)
            .setParameter("ids", ids)
            .setParameter("tenantId", tenantId)
            .getResultList();

        em.createQuery(
                "select distinct o from PurchaseOrder o " +
                "left join fetch o.payments " +
                "where o.id in :ids and o.tenantId = :tenantId",
                PurchaseOrder.class)
            .setParameter("ids", ids)
            .setParameter("tenantId", tenantId)
            .getResultList();

        Map<Long, PurchaseOrder> byId = roots.stream()
            .collect(Collectors.toMap(
                PurchaseOrder::getId,
                Function.identity()
            ));

        return ids.stream()
            .map(byId::get)
            .filter(Objects::nonNull)
            .toList();
    }
}
```

### 12.1. Why repeat the tenant predicate in both fetch queries?

The IDs were already filtered by tenant, yet repeating `o.tenantId = :tenantId` in subsequent queries serves as a **defense-in-depth guard**. Multi-tenant apps must derive tenant identity from authenticated context, never trusting raw client-supplied values blindly.

For data needing strict visibility rules, apply database/application authorization and appropriate concurrency checks.

### 12.2. Why not use `getSingleResult()` in the fetch step?

`ids` can hold multiple orders, so `getResultList()` is right. These collection fetch queries return **0..N root entities**. Querying a single ID may use `getSingleResult()` when business rules expect existence, though no-result cases must still be handled.

### 12.3. What happens if associations are already initialized?

The plan above relies on **the same EntityManager** and collections not yet loaded under a conflicting plan. If the application already initialized a collection with filtered contents, or holds stale cache/context state, running another fetch query does not necessarily "replace" collection contents cleanly. Dedicate one clean read transaction per use case and avoid mixing inconsistent fetch shapes.

### 12.4. Is `DISTINCT` needed?

JPQL `distinct o` documents wanting each root once; useful for portability and clarity. Hibernate 6 may auto-deduplicate parents from fetch joins, yet `DISTINCT` syntax **does not remove SQL multiplication cost**. Here there is only one to-many fetch per query, eliminating the `lines × payments` product.

## 13. Pagination combined with collection fetching: a major trap

Query:

```java
List<PurchaseOrder> page = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.lines " +
        "order by o.createdAt desc",
        PurchaseOrder.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

is risky because the SQL JOIN emits **multiple rows per parent**. If the database applies `LIMIT 20` on SQL rows, it can slice the last parent's lines and return too few parent entities. To preserve collection fetch semantics, some providers (such as Hibernate in common scenarios) must **read many rows and paginate in memory**, creating performance issues.

### 13.1. Why does Hibernate warn?

A typical Hibernate warning relates to:

```text
firstResult/maxResults specified with collection fetch
applying in memory
```

Hibernate also offers a configuration:

```properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
```

to surface the issue as an error instead of silently paginating in memory in applicable cases. Exact property name and behavior depend on Hibernate version; this is **Hibernate-specific**, not a standard Jakarta Persistence setting.

### 13.2. `DISTINCT` does not make pagination safer

`DISTINCT` can deduplicate roots in the Java result, yet the database still processes child rows to keep collections intact. Never add `DISTINCT` and assume `setMaxResults(20)` guarantees the DB reads only 20 parents' worth of rows.

### 13.3. Rule

**Paginate parent roots first, then fetch collections by IDs.**

Phase 1 query has no collection fetch; phase 2/3 queries filter by `WHERE o.id IN :ids` without applying pagination on the fetch query.

## 14. OFFSET pagination and keyset pagination

At deep pages, OFFSET can become slow:

```sql
select o.id
from PurchaseOrder o
order by o.createdAt desc, o.id desc
```

with `setFirstResult(100000)` may force the database to scan and discard many rows before reaching the page.

Keyset pagination uses the sort tuple from the previous page's last item:

```sql
select o.id
from PurchaseOrder o
where o.tenantId = :tenantId
  and (
      o.createdAt < :lastCreatedAt
      or (
          o.createdAt = :lastCreatedAt
          and o.id < :lastId
      )
  )
order by o.createdAt desc, o.id desc
```

After `setMaxResults(pageSize)`, we still obtain the parent ID list to fetch collections separately as before.

### 14.1. Must use the full sort key

If sorting by `createdAt DESC, id DESC` yet filtering only `WHERE id < :lastId`, keyset pagination can skip or return wrong rows because ID order may not match `createdAt`.

### 14.2. Keyset does not freeze data

Concurrent inserts/updates can shift order between requests. If the application needs a consistent snapshot across pages, design snapshot tokens, as-of timestamps, or dedicated transactions/isolation; a keyset predicate alone does not guarantee immutable data.

## 15. Batch fetching: reducing N+1 without multiplying collections

If you prefer not to write two separate fetch joins, keep collections lazy and use **batch fetching**.

Idea:

```text
Load 60 orders
    |
    +-- When accessing lines of one order:
    |      SELECT lines WHERE order_id IN (60 IDs or chunks)
    |
    +-- When accessing payments:
           SELECT payments WHERE order_id IN (chunks)
```

Instead of one SELECT per order, the provider loads the same collection type for multiple owners in a batch.

### 15.1. Hibernate `@BatchSize`

Provider-specific example:

```java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<Payment> payments = new ArrayList<>();
```

Within a persistence context holding 60 loaded orders, accessing one lazy collection allows Hibernate to batch owners into `WHERE order_id IN (...)` queries. With size 32, intuitively a couple of queries per collection type run instead of 60, though exact counts depend on caches, access order, provider version, and batching algorithms.

### 15.2. Hibernate default configuration

```properties
hibernate.default_batch_fetch_size=32
```

This is a Hibernate-specific property configuring default batch fetch size for supported lazy associations. In Spring Boot, pass it via Hibernate/JPA provider properties:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=32
```

Do not treat this as a portable JPA property or a universal value for every workload.

### 15.3. Advantages of batch fetching

- Reduces N+1 round-trips.
- Avoids combining two to-many collections in one SQL query.
- Keeps associations lazy: only accessed endpoints pay to load them.
- Integrates smoothly with root pagination.
- Reusable across many use cases without writing custom fetch joins.

### 15.4. Trade-offs

- Not "a single SQL query for everything".
- Overly large batch sizes create SQL with too many parameters, straining query planning, memory, and driver bind limits.
- Unread collections incur no fetch; yet if serialization touches them automatically, unexpected queries still fire.
- Effectiveness depends on initialization timing and how many owners sit in the persistence context.

**Batch fetching controls N+1; it is not guaranteed to beat every split-query design.** Measure on real workloads.

## 16. Subselect fetching: a Hibernate-specific option

Hibernate offers:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines = new ArrayList<>();
```

The idea of `FetchMode.SUBSELECT`: when a lazy collection needs initialization, the provider loads that collection for multiple parent entities in an owner group via **a secondary query** derived from the parents' selection context.

### 16.1. When is it useful?

- A group of parents was loaded with an appropriate query.
- Most parents will access the same collection.
- Group size is reasonable.
- You want to avoid N individual selects.

### 16.2. When to be cautious?

- Initial parent selection is overly broad.
- Only a few parents actually need the collections.
- Queries involve complex filtering, scrolling, or pagination.
- Multiple entity classes/contexts have differing batch selections.
- Provider subselect details vary across versions.

Do not slap `@Fetch(SUBSELECT)` blindly onto every collection; if parent scope is large, one subselect load can pull many unneeded child rows.

### 16.3. Batch vs subselect

| Criterion | Batch fetching | Subselect fetching |
|---|---|---|
| Idea | Load collections for owners in ID chunks | Load collections for parents matching original parent selection |
| Typical SQL | `WHERE parent_id IN (...)` | Query with subselect/group selection |
| Size tuning | `@BatchSize`/default size | Driven by parent set size |
| Best suited for | Many owners, chunked initialization | Bounded parent set where most need the collection |
| Risks | Many batches/bind parameters | Accidentally fetching an overly wide set |
| Portability | Hibernate-specific annotations/properties | Hibernate-specific |

## 17. Do entity graphs help avoid row multiplication?

A JPA entity graph describes **which attributes to load** in a fetch plan:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("lines");
graph.addAttributeNodes("payments");

List<PurchaseOrder> orders = em.createQuery(
        "select o from PurchaseOrder o " +
        "where o.tenantId = :tenantId",
        PurchaseOrder.class)
    .setParameter("tenantId", tenantId)
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

Entity graphs are useful, yet **they do not guarantee the provider loads each collection via separate SQL**. A provider may decide to JOIN multiple collections, triggering row explosion or multiple-bag restrictions.

### 17.1. Entity graphs say "what is needed", not always "which SQL to run"

Distinguish:

- **Fetch graph:** which attributes must be present per query requirements.
- **Fetching strategy:** JOIN, SELECT, BATCH, SUBSELECT, or provider execution mechanics.
- **Result shape:** what root entities/DTOs are returned.

Adding both `lines` and `payments` to a graph **expands the loaded data** without preventing multiplicative joins if the provider picks a single combined JOIN.

### 17.2. Cautious usage

For a screen needing only:

```text
PurchaseOrder
    customer (to-one)
    lines (to-many)
```

a graph with `customer` and `lines` makes sense. For a screen also needing `payments`, consider separate queries or batch fetching instead of defaulting every to-many association into one graph.

### 17.3. `fetchgraph` and `loadgraph`

The two Jakarta Persistence hints:

```java
"jakarta.persistence.fetchgraph"
"jakarta.persistence.loadgraph"
```

have different semantics for handling listed/unlisted attributes alongside fetch defaults. However, **neither is an automatic Cartesian-product optimizer**; SQL strategy remains up to the provider.

## 18. One collection fetch + one to-one fetch is usually a good combination

Domain example:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

Query:

```sql
select distinct o
from PurchaseOrder o
join fetch o.customer
left join fetch o.lines
where o.id in :ids
```

To-one `customer` does not multiply rows like an independent collection. Row count stays close to `lines` count rather than `lines × customers`, because each order normally has one customer.

Watch out for:

- If the to-one is optional and uses `INNER JOIN`, roots without that association are dropped; `LEFT JOIN FETCH` may be needed.
- Customer columns widen each row, adding some network overhead.
- Deep to-one chains make wide, harder-to-maintain joins.
- Deeper nested to-many branches further down will multiply rows with data.

Not every fetch join is bad; **the number of independent collection branches** and each branch's cardinality are the main warning signs.

## 19. "Nested collection" vs "sibling collections"

Compare two shapes:

**Two sibling collections:**

```text
Order
 ├── lines    (5)
 └── payments (4)

5 × 4 = 20 combinations
```

**Nested collection:**

```text
Order
 └── lines (5)
       └── adjustments (2 per line)

Total adjustment rows ~ 5 × 2 = 10
```

In the nested chain `Order → lines → adjustments`, rows reflect genuine parent-child relationships at each level. Still, it can grow large from child multiplicity. If each line also has an independent `taxes` collection, joining both `adjustments` and `taxes` resumes multiplying branches **at the line level**.

### 19.1. Conceptual rule

If a node has multiple **independent to-many branches**, JOIN cost at that node approximates the **product of branch cardinalities**.

If it is a **single nested to-many chain**, cost follows the leaf path count of the tree, which can still be large without multiplying sibling sets on the root.

### 19.2. Layered fetch plan

For deep graphs:

1. Select parent page/IDs.
2. Fetch parent lines.
3. Fetch adjustments for the selected lines (by IDs/batch).
4. Fetch parent payments separately.

This avoids forcing the database to build `adjustments × payments` combinations for each order when they are independent.

## 20. Avoid filtering collections directly inside FETCH JOIN

Suppose you want **all orders having at least one line with SKU A** while still needing the **full lines** of those orders.

A query like:

```sql
select distinct o
from PurchaseOrder o
join fetch o.lines l
where l.productSku = :sku
```

is problematic:

1. In standard JPQL, a fetch join is not defined as a free join alias for filtering fetched elements; many forms of aliasing/filtering on the fetched side are **non-portable**.
2. Even when permitted by a provider, `WHERE l.productSku = :sku` can cause `o.lines` to contain **only matching elements**, leaving a **partially loaded collection**.

### 20.1. Filter roots with EXISTS

If business rules select parents matching SKU A while fetching **all lines**:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.lines " +
        "where exists (" +
        "  select l.id from OrderLine l " +
        "  where l.order = o " +
        "  and l.productSku = :sku" +
        ")",
        PurchaseOrder.class)
    .setParameter("sku", "A-001")
    .getResultList();
```

`EXISTS` decides **which orders match**, while `LEFT JOIN FETCH o.lines` loads **the lines of those orders**. The two tasks remain separated.

### 20.2. Paginating with EXISTS

When pagination is needed:

```sql
select o.id
from PurchaseOrder o
where exists (
    select l.id from OrderLine l
    where l.order = o and l.productSku = :sku
)
order by o.createdAt desc, o.id desc
```

Select paginated IDs, then fetch lines/payments by IDs **without filtering child elements**. This preserves parent cardinality and avoids partial collection loads.

### 20.3. If only matching lines are needed, do not pretend it is the full collection

An endpoint needing only order IDs and SKU-A lines can query DTO rows directly:

```sql
select l
from OrderLine l
where l.order.id in :orderIds
  and l.productSku = :sku
```

Avoid populating filtered results into `PurchaseOrder.lines` as if it were the complete relationship in the persistence context.

## 21. When only a list is needed, use DTO projections instead of entity graphs

An order list screen typically needs only:

```text
id
orderCode
createdAt
lineCount
totalPaid
```

It **does not need full OrderLine and Payment entities**.

### 21.1. Parent DTO

```java
package example.shop.api;

import java.time.Instant;

public record OrderListRow(
    Long id,
    String orderCode,
    Instant createdAt
) {}
```

JPQL:

```java
List<OrderListRow> page = em.createQuery(
        "select new example.shop.api.OrderListRow(" +
        "o.id, o.orderCode, o.createdAt) " +
        "from PurchaseOrder o " +
        "where o.tenantId = :tenantId " +
        "order by o.createdAt desc, o.id desc",
        OrderListRow.class)
    .setParameter("tenantId", tenantId)
    .setMaxResults(50)
    .getResultList();
```

Benefits:

- Avoids hydrating a full entity graph.
- Query granularity matches parents, making pagination straightforward.
- Skips loading lines/payments just to show three columns.
- Avoids returning JPA managed entities from APIs.

### 21.2. Counting children with aggregates

If `lineCount` is needed:

```java
List<Object[]> counts = em.createQuery(
        "select l.order.id, count(l) " +
        "from OrderLine l " +
        "where l.order.id in :ids " +
        "group by l.order.id",
        Object[].class)
    .setParameter("ids", ids)
    .getResultList();
```

This query returns one group per order ID, **without fetching all line entities**. For orders with zero lines, `GROUP BY` on `OrderLine` produces no row, so the application fills `0` for missing IDs when assembling the DTO.

### 21.3. Two aggregate queries instead of JOINing both collections

Count lines and sum payments using two separate queries:

```sql
select l.order.id, count(l)
from OrderLine l
where l.order.id in :ids
group by l.order.id
```

```sql
select p.order.id, sum(p.amount)
from Payment p
where p.order.id in :ids
group by p.order.id
```

Why not write:

```sql
select o.id, count(l), sum(p.amount)
from PurchaseOrder o
left join o.lines l
left join o.payments p
group by o.id
```

? Joining both collections multiplies **`count(lines)` and `sum(payments)`**. If an order has 3 lines and 2 payments, `count(l)` over the JOIN becomes 6 and each payment amount gets summed 3 times.

`COUNT(DISTINCT l.id)` partially fixes the count, yet **`SUM(DISTINCT p.amount)` is wrong whenever two separate payments share the same amount**. Splitting aggregates per collection or using database-appropriate pre-aggregated subqueries is much safer.

## 22. Real cost: SQL query count is not enough to measure

To evaluate a fetch plan, track multiple metrics:

| Metric | Meaning |
|---|---|
| Statement count | Number of database round-trips |
| Rows returned | How many rows SQL/JDBC must transfer |
| Bytes transferred | Amount of repeated data in result sets |
| Query wall time | Database + network + driver + hydration |
| JDBC/result processing CPU | Decoding and row hydration overhead |
| Heap allocations | Entity objects, collections, temporary structures |
| Managed entity count | Objects tracked by the persistence context |
| Pagination correctness | Exact page root counts and ordering |
| DB plan | JOIN order, scans, sorts, indexes, cardinality estimates |
| Cache hit/miss | Whether collections load from cache or DB |

One query returning 250,000 rows can be slower than 3 queries totaling 20,000 rows. Conversely, when round-trip latency is very high and collections are tiny, a single fetch join may win.

### 22.1. Design rules of thumb

Before optimizing "SELECT count", ask:

1. How many children per association does each root have?
2. Is the distribution skewed (e.g., one root with 100,000 lines)?
3. Are all children genuinely used?
4. How many times do SQL rows duplicate parent/child columns?
5. Does the endpoint paginate parents or export everything?
6. Does the endpoint need managed entities or just DTOs?

## 23. Logging and observing provider-generated SQL

JPQL:

```sql
select distinct o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
```

does not reveal full SQL, aliases, or execution plans directly. Enable controlled SQL logging in dev/test.

Hibernate-specific properties example:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.generate_statistics=true
```

In production, avoid enabling indiscriminate SQL/parameter logging due to overhead and sensitive data exposure. Depending on your logging framework, dedicated logger categories for SQL and bind values exist, though exact names vary by Hibernate version.

### 23.1. Look beyond SQL text

A long SQL query is not necessarily bad, and a short SQL query is not necessarily cheap. Run execution plans (`EXPLAIN`/`EXPLAIN ANALYZE` for SELECTs when appropriate) to measure actual rows, join cardinality, and timing.

With 8 lines × 5 payments, a plan might estimate 40 rows for one order; across many orders, cost spikes. If optimizer estimates are off, the chosen plan can degrade further.

### 23.2. Use `EXPLAIN ANALYZE` with cost awareness

For SELECTs, `EXPLAIN ANALYZE` on many databases actually executes the query and measures real cost. While read-only for SELECTs, it still consumes CPU/IO and holds snapshots/locks per DB rules. Do not run a massive query on production solely "to see" without a plan.

### 23.3. Inspect collection size distributions

An `avg(lines per order) = 5` can mislead when some orders contain 20,000 lines. Under `JOIN FETCH`, **outliers** dominate total row count. Inspect percentiles (p50, p95, p99, max) of collection cardinality when designing fetch plans at scale.

## 24. Observing Hibernate statistics

Hibernate provides provider-specific statistics tools such as `SessionFactory.getStatistics()` to track statement executions, loaded/fetched entities and collections, cache hits, and more depending on version.

Illustrative snippet:

```java
org.hibernate.SessionFactory sessionFactory =
    em.getEntityManagerFactory().unwrap(
        org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics statistics =
    sessionFactory.getStatistics();

long statements =
    statistics.getPrepareStatementCount();

long entitiesLoaded =
    statistics.getEntityLoadCount();

long collectionsFetched =
    statistics.getCollectionFetchCount();
```

Notes:

- Statistics must be enabled and carry some overhead.
- Counters are scoped to the entire `SessionFactory` and reflect concurrent workloads.
- `getPrepareStatementCount()` does not estimate DB rows transferred.
- `getCollectionFetchCount()` and similar counters do not substitute for observing SQL rows and execution plans.
- Unwrapping to Hibernate types is **provider-specific** and non-portable.

To compare two fetch plans, measure under controlled workloads, identical data, cache states, and transaction boundaries.

## 25. Memory and persistence context trade-offs

Fetching 1,000 orders + 8,000 lines + 5,000 payments as managed entities leaves the persistence context holding tens of thousands of objects and collection wrappers.

If a query produces 40,000 SQL rows, the provider also processes row-level state and duplicate references during hydration. Row explosion doesn't necessarily allocate 40,000 entity instances, yet **consumes significant CPU and temporary heap**.

### 25.1. Avoid stuffing huge graphs into long-lived EntityManagers

Batch/report jobs can iterate by pages or chunks:

```text
Page 1 -> fetch roots + needed collections -> map DTO/export
Page 2 -> fetch roots + needed collections -> map DTO/export
...
```

In a long-lived EntityManager, managed entities accumulate. Structure transactions/contexts per batch or call `clear()` intentionally **after mapping needed data**, keeping in mind:

- `clear()` detaches all entities.
- Uninitialized lazy collections cannot load after context closes.
- Calling `clear()` before flushing pending changes loses uncommitted managed edits.
- For read-only exports, DTOs or streaming JDBC/SQL often fit better.

### 25.2. Open Session in View is not the answer

Keeping a session open through REST serialization lets lazy associations load outside the service, yet risks:

- Unexpected SQL fired inside serializers.
- N+1 hidden from service code.
- Hard-to-control transactions and read consistency.
- Overly wide graphs dragged in by recursive serialization.

It is better to assemble response DTOs and intentionally fetch required associations inside a well-defined service boundary.

## 26. Fetch plans must match the use case

A `PurchaseOrder` entity has many associations, yet each screen needs a different subset:

| Use case | What is needed? | Suitable plan |
|---|---|---|
| Order list | ID, code, createdAt, status | Parent DTO projection, pagination |
| Order detail | One order + lines + payments | Two collection fetch queries in one context, or batching |
| Simplified order detail | Order + customer + lines | To-one fetch + one collection fetch |
| Financial dashboard | Line count, payment sum | Separate per-collection aggregate queries |
| Export 1M orders | Selected fields | Verified paged DTOs/streaming, no full graph hydration |
| Customer account history | Order page + payment summary | Page IDs + payment aggregates, avoid full collections |
| Admin search | Dynamic filter on lines, return orders | `EXISTS` root predicate + page IDs + fetch needed data |

Never mark every association `FetchType.EAGER` simply because **one** endpoint needs broad data.

### 26.1. Row multiplication is sometimes acceptable

For literally **one order** with 2 lines and 1 payment, a combined query is tiny. Yet reusing that same pattern across 10,000 orders having 30 lines and 20 payments each creates massive rows. Optimize based on **real data size and distribution**.

## 27. Are split queries always accurate when data changes?

Not necessarily. Example:

```text
T1: SELECT page order IDs
T2: An order is deleted / a payment is added
T1: SELECT orders + lines WHERE id IN (...)
T1: SELECT orders + payments WHERE id IN (...)
```

A transaction running under `READ COMMITTED` can see different commits across statements. When consistency between lines and payments is required:

- Select database isolation levels or snapshot semantics accordingly.
- Use one transaction for the read logic if framework/provider requires it.
- Consider versioning or as-of timestamps for reporting.
- For financial workflows, use point-in-time read models or materialized views.

**A single SQL JOIN is not automatically "more business-accurate", nor are split SQL queries automatically "inconsistent".** Determine snapshot requirements and database mechanisms explicitly.

### 27.1. Do not chase minimal round-trips, full graphs, and strong snapshots simultaneously without measuring

Three competing goals:

1. Few statements.
2. Few rows/bytes.
3. Strong snapshot consistency.

Trade-offs are often required, along with deliberate choices of transaction isolation or read-model architecture. No single annotation satisfies all three at once.

## 28. Limits of `IN (:ids)` when fetching by page

Queries like:

```sql
where o.id in :ids
```

work well when `ids` is a moderate page. With thousands or tens of thousands of IDs:

- Databases may enforce limits on `IN` list elements or bind parameters.
- SQL planning and parsing overhead grows.
- JDBC drivers/providers may split parameter lists internally.
- Query text and plan caching vary with `IN` list size.

Cap page sizes and batch sizes accordingly. For large reports, chunk IDs or use staging/temp tables or DB-native joins.

### 28.1. Never pass an empty list

When Phase 1 yields no IDs:

```java
if (ids.isEmpty()) {
    return List.of();
}
```

Do not assume `IN ()` with an empty list is valid or portable across all DBs and JPA providers.

### 28.2. SQL result order does not follow `IN` order

`WHERE id IN (10, 5, 7)` does not mean the DB returns parents in 10, 5, 7 order. Use `ORDER BY` or restore order in Java from the page ID list.

## 29. Hibernate fetch hints and configs do not alter the math

Certain settings/hints influence how the provider loads data:

- `@BatchSize` or `hibernate.default_batch_fetch_size`.
- `@Fetch(FetchMode.SUBSELECT)`.
- Fetch entity graphs.
- Query-specific fetch joins.
- Hibernate read-only/stateless processing where appropriate.

These tools have distinct purposes. **No hint stops a SQL JOIN across two independent to-many collections from generating combination rows** as long as the database joins both into a flat result set.

### 29.1. Changing `List` to `Set` does not fix SQL

It may bypass Hibernate's multiple-bag restriction, yet `L×P` still happens.

### 29.2. Adding `DISTINCT` does not fix SQL

It deduplicates roots without shrinking child combinations.

### 29.3. Adding indexes does not fix multiplicative rows

Indexes speed up lookups, yet output cardinality still follows the joins. When 8 lines and 5 payments match, SQL JOIN must emit 40 combinations.

### 29.4. Switching to native SQL does not automatically fix it

A native `SELECT ... LEFT JOIN lines ... LEFT JOIN payments` still multiplies rows. Advanced SQL such as JSON/ARRAY aggregation, lateral joins, or pre-aggregation changes the result shape, though those techniques are **database-specific** and require dedicated mapping and size controls.

## 30. When to use SQL JSON aggregation or a read model?

In some systems, an API wants output structured like:

```json
{
  "orderId": 10,
  "lines": [
    {"id": 1, "sku": "A"},
    {"id": 2, "sku": "B"}
  ],
  "payments": [
    {"id": 50, "amount": 100.00}
  ]
}
```

Modern RDBMS engines offer JSON aggregation or composite structures to return one row per parent with two independently aggregated arrays. However:

- SQL syntax differs across PostgreSQL, Oracle, MySQL, SQL Server, etc.
- You must **pre-aggregate each collection independently** before joining to prevent duplicate nested JSON entries.
- Huge children counts can produce oversized JSON blobs.
- Null/empty arrays, ordering, and encoding must be handled explicitly.
- It leaves standard JPA entity-fetch semantics, becoming a DTO/native projection.

Another option for aggregate-heavy dashboards is a controlled read-model table or materialized view. Use only when workload and consistency needs justify it, not by rewriting every ORM query into native JSON.

## 31. Why can `GROUP BY` queries still produce wrong aggregates?

Example computing payment total and line count:

```sql
select o.id, count(l), sum(p.amount)
from PurchaseOrder o
left join o.lines l
left join o.payments p
group by o.id
```

For Order#10 with 3 lines and 2 payments, the JOIN yields 6 rows. If the payments are 100 and 200:

```text
Raw join rows:
L1-P1 (100)
L1-P2 (200)
L2-P1 (100)
L2-P2 (200)
L3-P1 (100)
L3-P2 (200)

count(l) = 6        (should be 3 lines)
sum(p.amount) = 900 (should be 300)
```

`COUNT(DISTINCT l.id)` can recover 3 lines, yet **`SUM(DISTINCT p.amount)` must not be used as a general fix**: if two payments share amount 100, `SUM(DISTINCT)` counts 100 only once.

**The right approach is aggregating each collection before combining**, such as running two separate aggregate queries over parent IDs, or using appropriate SQL subquery pre-aggregation. Row multiplication harms not only performance, but **aggregate accuracy**.

## 32. Integration testing fetch plans

Fetch plans should be verified with concrete data scenarios.

### 32.1. Sample dataset

Prepare:

| Order | Lines | Payments | Purpose |
|---|---:|---:|---|
| A | 0 | 0 | Two empty collections |
| B | 1 | 0 | One empty child collection |
| C | 0 | 2 | Other collection empty |
| D | 3 | 2 | 3×2 row multiplication |
| E | 8 | 5 | 8×5 row multiplication |
| F | 100 | 80 | Outlier: 8,000 combinations |

### 32.2. Things to verify

- Exact root entity count returned without unintended duplicates.
- Accurate `lines.size()` and `payments.size()` per order.
- No lost children from aliasing/filtering a fetched collection.
- Page size and root order preserved after fetching children.
- Presence/absence of `MultipleBagFetchException` per provider/mapping.
- Reasonable SQL statement counts.
- SQL row counts / JDBC bytes do not explode relative to plan.
- No `LazyInitializationException` when mapping DTOs inside the service.
- No N+1 when accessing both collections on the page.
- Proper transaction and context boundaries.

### 32.3. JUnit test skeleton

```java
@Test
void loadsBothCollectionsWithoutMultiplyingResults() {
    // Fixture: Order D has 3 lines and 2 payments.
    // Call service using split-fetch plan.

    List<PurchaseOrder> result =
        orderReadService.findPageWithChildren(
            "TENANT_A", 0, 10);

    PurchaseOrder orderD = result.stream()
        .filter(o -> "D".equals(o.getOrderCode()))
        .findFirst()
        .orElseThrow();

    assertEquals(3, orderD.getLines().size());
    assertEquals(2, orderD.getPayments().size());
}
```

This is only a skeleton: proper fixtures, transactions, and Spring/JPA test configuration are required. Asserting child entity counts **is not enough** to prove SQL avoids Cartesian explosion; combine with SQL logging, statistics, execution plans, or JDBC instrumentation in integration tests.

### 32.4. Do not mock the database when testing JOIN behavior

A mocked repository can return prebuilt Java lists, yet cannot simulate:

- SQL join cardinality.
- Hibernate multiple bag restrictions.
- Pagination over collection fetches.
- JDBC row hydration.
- Transaction isolation / identity maps.

Verify these traits against a real provider/database or equivalent test environment.

## 33. Common errors and resolutions

| Symptom | Common cause | Resolution |
|---|---|---|
| `MultipleBagFetchException` | Fetching multiple bags simultaneously in Hibernate | Split collection queries, batch/subselect, or adjust mapping appropriately |
| One SELECT yet very slow response | Joining multiple to-many collections multiplies rows | Inspect SQL rows/plan, split queries |
| Parent list contains duplicates | Collection JOIN multiplies root result rows | `DISTINCT`/provider deduplication for roots; still control SQL rows |
| `DISTINCT` fails to reduce load | Child combinations remain distinct | Do not JOIN multiple independent collections |
| Switching `List` to `Set` is no faster | SQL row multiplication still occurs | Design fetch plan by use case |
| Page of 20 roots loads thousands of SQL rows | Pagination over collection fetch | Select page IDs first, fetch children afterward |
| Hibernate warns of in-memory pagination | Collection fetch + `setMaxResults` | Two-phase pagination; enable fail-fast setting when appropriate |
| N+1 after removing JOIN FETCH | Lazy collections accessed per parent | `@BatchSize`/default batch fetching or split-fetch |
| Wrong page order | `IN (:ids)` query does not preserve order | Restore order using page IDs |
| Collections missing elements | Filtered alias on fetched side | `EXISTS` selects parents; fetch full collection separately |
| Wrong DTO totals | Joined two collections before aggregating | Aggregate per collection separately / pre-aggregate |
| Lazy error during REST serialization | Session closed before accessing collection | Build DTOs and load within service transaction |
| RAM spikes sharply | Huge managed graph / hydrating too many rows | Bound pages/DTOs, process transactions in batches |
| Same ID yet parent doesn't "merge" collections | Two queries used separate persistence contexts | Use the same EntityManager/context |
| `IN` list too large | Many bind parameters / driver limits | Chunk IDs or use staging strategy |
| Reading two collections sees inconsistent snapshots | Concurrency/isolation between two SELECTs | Choose transaction isolation / consistency policy |
| Switching to `@OrderBy` still fails multiple bag | `@OrderBy` is not a persistent index | Do not use as a workaround; split queries |
| Adding `@OrderColumn` increases DML | Reordering updates positions in DB | Only use if domain needs an indexed list |
| Entity graph fetching everything stays slow | Graph does not dictate SQL join strategy | Limit attributes, check SQL, split collections |
| Low SQL query count yet high CPU | JDBC hydrates many duplicate rows | Measure rows/bytes, not just query count |

## 34. Practice exercises

### Exercise 1 — Compute row multiplication

An order has 12 lines and 7 payments.

**Tasks:**

1. Compute the SQL rows that two independent `LEFT JOIN`s can produce.
2. Compute actual parent/child record counts.
3. Compute approximate row counts if fetching both collections with two queries.
4. Explain why transferred byte cost can grow faster than entity count.

**Hint:** `12 × 7 = 84` JOIN rows for a single parent.

### Exercise 2 — Empty collection

An order has 5 lines and 0 payments. Compare the results of:

```sql
left join fetch o.lines
left join fetch o.payments
```

versus:

```sql
join fetch o.lines
join fetch o.payments
```

**Question:** why does left join keep the parent while inner join can exclude it?

### Exercise 3 — Is `DISTINCT` enough?

Given 3 lines and 2 payments, write out the table of six SQL rows. Add `select distinct o` to JPQL and explain what is deduplicated in root results vs. what still occurs in the database/JDBC.

### Exercise 4 — Hibernate multiple bags

Given:

```java
private List<OrderLine> lines;
private List<Payment> payments;
```

both mapped with `@OneToMany` and no `@OrderColumn`. Write a query that can trigger Hibernate's multiple-bag restriction; propose a fix **without altering domain semantics**.

### Exercise 5 — Build a split-fetch plan

Write two JPQL queries: the first loads Order and lines, the second loads Order and payments for the same `:id`. Explain the role of the persistence context and why separate EntityManagers must be avoided.

### Exercise 6 — Paginating 20 parents

Design:

1. JPQL selecting the 20 latest IDs ordered by `createdAt DESC, id DESC`.
2. Query `WHERE o.id IN :ids` fetching lines.
3. Query `WHERE o.id IN :ids` fetching payments.
4. Restoring page ID ordering.

Explain why `setMaxResults(20)` must not sit on the collection-fetching query.

### Exercise 7 — N+1 after removing JOIN FETCH

A screen loads 100 orders and iterates `getLines()` for every order. Propose:

- A Hibernate `@BatchSize` approach.
- A split fetch query approach.
- Which metrics to measure when choosing between them.

### Exercise 8 — Broken aggregates

An order has 4 lines and payments of 100, 100, 50.

**Task:** explain why `COUNT(l)` and `SUM(p.amount)` on the same JOIN go wrong; why `SUM(DISTINCT p.amount)` is also wrong; write two separate aggregate JPQL queries over order IDs.

### Exercise 9 — Find orders with SKU A while loading all lines

Write a query using `EXISTS` to pick orders matching SKU A while fetching the **full lines collection**. Explain why filtering an alias on the fetched collection can yield a partially initialized collection.

### Exercise 10 — EntityGraph

Create an `EntityGraph<PurchaseOrder>` with `lines` and `payments`. Evaluate:

- Which attributes does the graph request to load?
- Does JPA guarantee running two separate SQL SELECTs?
- If the provider chooses two JOINs in one SQL query, what risks arise?
- What is a controlled alternative?

### Exercise 11 — Multi-level tree

An order has 5 lines; each line has 3 adjustments and 4 taxes; the order also has 6 payments.

**Task:** predict why joining every branch explodes; partition the fetch plan across root page, lines, adjustments/taxes, and payments.

### Exercise 12 — Integration test

Build fixtures for orders with 0/0, 3/2, 8/5, and 100/80 children. Verify exact graph results while monitoring SQL row count, statement count, memory, and pagination. Do not rely solely on `List<PurchaseOrder>` size.

## 35. Self-check questions

**1. When does row multiplication occur?**

When a SQL result set JOINs multiple one-to-many/many-to-many associations and each root has multiple elements across independent branches; combinations of child rows multiply SQL rows.

**2. How many rows do two collections of 8 and 5 elements produce when LEFT JOINed simultaneously?**

Typically 40 rows for that root, assuming each collection has 8 and 5 matching rows.

**3. What happens if one collection is empty?**

With LEFT JOIN, the parent is kept; row count is close to `max(1, L) × max(1, P)` for two branches.

**4. Is JOIN FETCHing one collection always bad?**

No. With a bounded root set and small collections, fetching one collection via join can be efficient.

**5. Does a to-one JOIN FETCH multiply rows like to-many?**

Usually no, because each root has at most one matching target on a to-one association.

**6. Does `DISTINCT` fix database row multiplication?**

No. It can deduplicate roots in Java/JPQL, yet child combinations still produce distinct SQL rows.

**7. Is `MultipleBagFetchException` a standard JPA error or Hibernate-specific?**

Hibernate-specific; it relates to simultaneously fetching multiple bag collections.

**8. Why can a `List` without `@OrderColumn` be a bag?**

Hibernate may map that collection without a persistent index, making repeated occurrences ambiguous when fetched alongside other bags.

**9. Is `@OrderBy` the same as `@OrderColumn`?**

No. `@OrderBy` specifies sorting order at load time; `@OrderColumn` persists element positions in the database.

**10. Should every `List` be converted to `Set` to dodge the exception?**

No. It changes domain semantics and does not remove SQL row multiplication.

**11. Does `FetchType.EAGER` guarantee a single fast JOIN?**

No. The provider may pick another SQL strategy; EAGER can also load unneeded data.

**12. What must two split-fetch queries share?**

The same persistence context/EntityManager inside an appropriate unit of work, so managed parents share identity and collections populate the exact same objects.

**13. Why doesn't `WHERE id IN :ids` preserve ID order automatically?**

Because SQL makes no row-order guarantee without `ORDER BY`; order must be restored explicitly or handled appropriately.

**14. Why shouldn't root pagination be mixed casually with collection fetch joins?**

Because SQL rows multiply by children, so DB LIMIT can slice collections and force providers into in-memory pagination.

**15. What is the standard safe pagination pattern?**

Select paginated root IDs first, then fetch each collection bounded by that ID list.

**16. Which Hibernate setting helps detect pagination over collection fetches?**

`hibernate.query.fail_on_pagination_over_collection_fetch`, depending on version/configuration.

**17. What problem does batch fetching solve?**

Reduces N+1 queries by loading the same collection type for multiple owners in batches, without JOINing two independent collections in one result set.

**18. Is `@BatchSize` standard JPA?**

No, it is a Hibernate-specific annotation.

**19. Is `FetchMode.SUBSELECT` required to be portable across all JPA providers?**

No, it is a Hibernate-specific feature.

**20. Does an Entity Graph force the provider to run multiple SELECTs?**

No. Entity graphs specify which attributes to load; SQL strategy is chosen by the provider.

**21. How do you filter roots with a SKU-A line while still loading full lines?**

Use `EXISTS` or an ID query to pick matching roots, then fetch full collections without filtering on the fetched side.

**22. Why is filtering directly on a fetch-join alias risky?**

It is non-portable in standard JPQL in many forms and can leave loaded collections holding only a subset.

**23. Why can `SUM(payment.amount)` be wrong when joining lines too?**

Each payment amount is repeated once per line belonging to the same order.

**24. Does `SUM(DISTINCT amount)` always fix it?**

No. Two distinct payments with equal amounts are separate transactions, yet `DISTINCT` collapses them into one value.

**25. What is a safer way to compute line counts and payment sums?**

Run aggregates per collection separately or pre-aggregate before joining using DB-appropriate SQL.

**26. Is counting SQL statements alone enough to evaluate fetch plan performance?**

No. You must inspect rows, bytes, hydration CPU, memory, SQL plans, and pagination accuracy.

**27. Does `getResultList()` returning exact 20 orders prove SQL only read 20 rows?**

No. A collection-fetching query may read many rows and deduplicate/paginate afterward.

**28. Should a whole graph be fetched when a list page only shows ID/code/date?**

No; DTO projections usually fit better.

**29. Can split queries observe inconsistent snapshots?**

Yes, depending on transaction isolation and concurrent writes.

**30. When should read models / JSON aggregation be considered?**

When read-heavy use cases need nested DTOs or specialized aggregates and can accept database-specific SQL, mapping, and trade-offs.

## 36. Fetch plan selection checklist

Before adding an association to `JOIN FETCH` or an entity graph, ask yourself:

1. **Does the use case actually use this collection?** If not, keep it lazy/unfetched.
2. **Is this to-one or to-many?** To-many changes SQL cardinality.
3. **How many independent to-many branches are JOINed together?** Two or more signals checking cardinality products.
4. **What are collection sizes at p50/p95/p99/max?** Don't look only at averages.
5. **Is the collection a bag, indexed list, or set?** Keep domain semantics; don't alter blindly over provider exceptions.
6. **Is there root pagination?** If yes, pick root IDs first then fetch children.
7. **What is `DISTINCT` being used for?** Never mistake Java deduplication for SQL performance tuning.
8. **Is the fetched child filtered directly?** Avoid partial collections; use `EXISTS`/ID selection.
9. **Can DTOs or aggregates replace a full entity graph?**
10. **Can batch/subselect fetching replace JOINing multiple collections?**
11. **Do split queries share a persistence context and consistency policy?**
12. **Have SQL rows/bytes and statement counts been measured on a representative dataset?**
13. **Do caches or serializers accidentally trigger lazy loads?**
14. **Does the query preserve parent page order?**
15. **Are page sizes, `IN`-list sizes, transaction memory, and outliers bounded?**
16. **Are Hibernate-specific APIs clearly documented with version/provider notes?**

A sound fetch plan satisfies **object graph correctness, pagination correctness, reasonable SQL/JDBC cost, and the use case's data contract** simultaneously.

## 37. Summary

**Fetching multiple collections with a single `JOIN FETCH` is not necessarily fast.** With two independent to-many associations, SQL row counts can approach the product of collection sizes; with three branches, the explosion is even worse. JPA/Hibernate may coalesce root entities into shared managed instances, yet the database, JDBC driver, and ORM still process every row combination.

Key points to remember:

1. **N+1 and Cartesian explosion are two sides of fetch planning.** Minimizing query count at all costs can cause row and byte counts to explode.
2. **`JOIN FETCH` on one to-many collection** is often fine for small root scopes, whereas **JOIN FETCHing multiple independent collection branches** requires careful scrutiny.
3. **Hibernate `MultipleBagFetchException`** flags the restriction against fetching multiple bags simultaneously. Switching `List` to `Set` or adding `@OrderColumn` merely to dodge errors is not proper optimization.
4. **`DISTINCT` handles root duplicates, not SQL row multiplication.** Never judge performance solely by Java List size.
5. **Splitting fetch queries per collection** is the primary strategy: one query for lines, one for payments, sharing the persistence context and bounded ID scope.
6. **For pagination, pick parent IDs first**, then fetch each collection by IDs; never apply `setMaxResults` directly onto a collection-fetching query expecting the database to slice root rows accurately.
7. **Batch fetching and subselect fetching** mitigate N+1 without requiring one flat JOIN across multiple collections; `@BatchSize`/`@Fetch(SUBSELECT)` options belong to Hibernate.
8. **Entity graphs define what data to load without guaranteeing exact SQL join strategy.** Inspect real SQL.
9. **DTO/aggregate queries** usually outperform full entity graphs for lists and reporting. Joining two collections also breaks `COUNT` and `SUM` due to duplicated rows.
10. **Measure on representative data**: SQL statements, rows, network bytes, memory, query plans, pagination accuracy, and outliers to choose the right fetch plan.

Shortest practical rule: **every time you plan to fetch another collection, ask whether it increases row count additively or multiplicatively**. If the answer is **multiplicatively**, look into split queries, batch fetching, or projections before shipping to production.
