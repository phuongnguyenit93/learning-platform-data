# Distinguishing Duplicate SQL Rows from Duplicate Entities in HQL Query Results

When writing HQL (Hibernate Query Language) or JPQL, you frequently select entities with a query such as:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    """
    select o
    from PurchaseOrder o
    join o.lines l
    where l.quantity >= :minimum
    """,
    PurchaseOrder.class
)
.setParameter("minimum", 2)
.getResultList();
```

If an order has three matching lines, the **SQL `JOIN` can produce three result rows carrying the exact same order primary key**. However, those three SQL rows are not **three distinct Java entities**. Inside a persistence context, Hibernate normally maintains **one managed instance per entity type and primary key**.

The picture becomes subtler at the final step: an HQL result list may contain **the same entity reference multiple times**, or Hibernate may deduplicate root entities depending on the query type and ORM version. Starting in Hibernate 6, especially with **collection `join fetch`**, Hibernate automatically removes duplicate root entities arising from fetch joins when assembling the Java result after reading SQL rows. That **does not mean the SQL `JOIN` stops multiplying rows**, nor does it mean **every projection type is automatically deduplicated**.

This lesson separates three distinct layers:

1. **SQL result rows**: every matching row combination produced by a `JOIN` is a row in the SQL result set.
2. **Entity identity in the persistence context**: the same entity type and ID normally resolve to the exact same managed object.
3. **Element count in the HQL result list**: depends on the `select` clause, fetch joins, `distinct`, projections, and Hibernate version behavior.

Understanding these three layers prevents bugs around `JOIN FETCH`, `DISTINCT`, pagination, counting, collection bags, DTO projections, and performance.

---

## 1. A Concrete Data Example: Two Orders, Four Order Lines

Consider two tables:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_orders(id),
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL
);
```

Sample data:

**purchase_orders**

| id | order_code |
|---:|---|
| 10 | PO-10 |
| 20 | PO-20 |

**order_lines**

| id | order_id | sku | quantity |
|---:|---:|---|---:|
| 101 | 10 | A | 2 |
| 102 | 10 | B | 3 |
| 103 | 10 | C | 1 |
| 201 | 20 | D | 4 |

Relationship: one `PurchaseOrder` has many `OrderLine`s.

```mermaid
erDiagram
    PURCHASE_ORDERS ||--o{ ORDER_LINES : contains
    PURCHASE_ORDERS {
        bigint id PK
        varchar order_code
    }
    ORDER_LINES {
        bigint id PK
        bigint order_id FK
        varchar sku
        integer quantity
    }
```

Now execute:

```sql
SELECT
    o.id AS order_id,
    o.order_code,
    l.id AS line_id,
    l.sku
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id
ORDER BY o.id, l.id;
```

SQL result:

| SQL row | order_id | order_code | line_id | sku |
|---:|---:|---|---:|---|
| 1 | 10 | PO-10 | 101 | A |
| 2 | 10 | PO-10 | 102 | B |
| 3 | 10 | PO-10 | 103 | C |
| 4 | 20 | PO-20 | 201 | D |

Here:

- **4 SQL rows** because there are 4 matching order–line pairs.
- **2 distinct order primary keys**: 10 and 20.
- **4 distinct line primary keys**: 101, 102, 103, 201.

The first three rows all contain `order_id = 10`, yet they are **not three duplicate order records in `purchase_orders`**. They are three distinct `JOIN` combinations.

This is the fundamental distinction: **repeated root-entity column values in a result set do not mean the database contains duplicate root rows with the same ID**.

## 2. Why Does `JOIN` Repeat Parent Entity Columns?

A `JOIN` pairs rows matching a relationship condition. In a one-to-many relationship, every matching child row creates an additional combination with the same parent row.

```mermaid
flowchart LR
    O10["Order 10"] --> L101["Line 101"]
    O10 --> L102["Line 102"]
    O10 --> L103["Line 103"]
    O20["Order 20"] --> L201["Line 201"]
    L101 --> R1["SQL row 1: O10 + L101"]
    L102 --> R2["SQL row 2: O10 + L102"]
    L103 --> R3["SQL row 3: O10 + L103"]
    L201 --> R4["SQL row 4: O20 + L201"]
```

An approximate rule for `INNER JOIN` on a one-to-many relationship:

\[
\text{number of JOIN rows}
=
\sum_{\text{each parent}} \text{matching children}
\]

If a parent has no matching children, `INNER JOIN` excludes that parent from the result. With `LEFT JOIN`, a childless parent produces one SQL row with `NULL` in the child columns.

### 2.1. Joining Multiple Collections Multiplies Across a Cartesian Product

If each order has both `lines` and `payments`:

```sql
SELECT ...
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN payments p ON p.order_id = o.id;
```

Suppose an order has 3 lines and 2 payments; the `JOIN` produces **3 × 2 = 6 rows** for that single order.

```text
Order 10
  Lines:    L1, L2, L3
  Payments: P1, P2

JOIN combinations:
  (L1, P1), (L1, P2)
  (L2, P1), (L2, P2)
  (L3, P1), (L3, P2)
```

There are not 6 orders in the database—there are 6 row combinations of the two associations. This phenomenon is commonly called **Cartesian product expansion** or row multiplication from multi-collection joins.

This explains why reducing SQL count by `JOIN`ing every association at once can make a system **slower**, even though only one query executes.

## 3. Entity Identity in Hibernate Is Not the SQL Row Count

Within the same persistence context, Hibernate tracks entities by an identity key composed of entity type and identifier. When multiple SQL rows point to `PurchaseOrder` ID 10, Hibernate normally reuses the same **managed instance** representing order 10.

```java
PurchaseOrder a =
    entityManager.find(PurchaseOrder.class, 10L);

PurchaseOrder b =
    entityManager.find(PurchaseOrder.class, 10L);

System.out.println(a == b); // true in the same persistence context
```

A join query returning multiple rows with the same `o.id` can reuse that exact instance `a` while materializing rows. This enables Hibernate to:

- Maintain one consistent managed state per entity identity.
- Avoid tracking competing managed instances for the same ID during dirty checking.
- Link Java object references to the same instance rather than duplicating entities per `JOIN` row.

### 3.1. The Same Entity Instance Can Appear Multiple Times in a `List`

A Java `List` can hold the same reference at multiple indices:

```java
PurchaseOrder order10 = ...;
PurchaseOrder order20 = ...;

List<PurchaseOrder> rows = List.of(
    order10,
    order10,
    order10,
    order20
);

System.out.println(rows.size());      // 4
System.out.println(rows.get(0) == rows.get(1)); // true
```

There are **4 `List` elements**, yet only **2 distinct instances by reference**.

An HQL entity query with an ordinary (non-fetch) `JOIN` can produce a similar result when multiple `JOIN` rows match the same root without `DISTINCT` or deduplication.

**Entity identity** and **number of positions in the result `List`** are two different questions.

### 3.2. Comparing Reference, Persistence Identity, and `equals`/`hashCode`

Distinguish three kinds of equality:

| Kind | Question | Example |
|---|---|---|
| Reference identity | Do two variables point to the same object? | `a == b` |
| Persistence identity | Do two objects represent the same entity type + ID? | `a.getId().equals(b.getId())`, plus type |
| Business equality | How does the domain define two values/entities as equal? | `a.equals(b)` |

Within one persistence context, matching managed entity identity generally yields the same Java reference. Yet **across two separate persistence contexts**, two objects with the same type and ID are separate references:

```java
// EntityManager A
PurchaseOrder fromA = emA.find(PurchaseOrder.class, 10L);

// EntityManager B
PurchaseOrder fromB = emB.find(PurchaseOrder.class, 10L);

System.out.println(fromA == fromB); // usually false
```

Never use `==` across contexts to test whether two entities represent the same database record. Nor should you implement `equals`/`hashCode` purely to drop duplicates from a query without accounting for domain semantics and post-persist generated IDs.

## 4. Ordinary HQL `JOIN`: Selecting Root Entities Can Yield Repeated Roots

Illustrative mapping:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(name = "order_code")
    private String orderCode;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    public Long getId() { return id; }
    public String getOrderCode() { return orderCode; }
    public List<OrderLine> getLines() { return lines; }
}

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    private String sku;
    private int quantity;
}
```

Query:

```java
List<PurchaseOrder> result =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        join o.lines l
        where l.quantity > 0
        order by o.id
        """,
        PurchaseOrder.class
    ).getResultList();
```

On the sample data, Hibernate receives SQL rows corresponding to three lines for order 10 and one line for order 20.

**This `JOIN` has no `FETCH`**: it joins rows for filtering/matching rather than requesting eager loading of `o.lines`. Without deduplication, the root entity can appear multiple times in the result list, even though every reference to order 10 points to the exact same managed object.

So when someone asks, "why did my query return four orders when the DB only has two?", check:

1. Does the query `JOIN` a one-to-many or many-to-many association?
2. Does the query select `o` or multiple items in a tuple?
3. Is `DISTINCT` present?
4. Is there a collection `JOIN FETCH`, and which Hibernate version is running?
5. Are the duplicates **root objects in the `List`** or **SQL rows** in the log?

## 5. `JOIN FETCH`: A Different Purpose from Ordinary `JOIN`

`JOIN FETCH` does more than join tables for filtering. It instructs Hibernate to load the association in the same query as part of the fetch plan.

```java
List<PurchaseOrder> result =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        left join fetch o.lines
        order by o.id
        """,
        PurchaseOrder.class
    ).getResultList();
```

SQL still returns 4 rows due to the lines. However, Hibernate uses those rows to:

1. Create or look up the managed `PurchaseOrder`.
2. Create or look up each `OrderLine`.
3. Populate the order's `lines` collection per mapping.
4. Return root entities as the query result.

### 5.1. Hibernate 6 Automatically Deduplicates Root Entities from `JOIN FETCH`

In Hibernate 6, **duplicate root entity results arising from `join fetch`** are automatically eliminated during result assembly after reading SQL rows.

With our two sample orders, a collection fetch-join query returns:

```text
SQL result set: 4 rows
  (Order10, Line101)
  (Order10, Line102)
  (Order10, Line103)
  (Order20, Line201)

HQL List<PurchaseOrder>: 2 entries
  [Order10, Order20]
```

You no longer need to add `distinct` solely to tell Hibernate 6 to deduplicate fetch-joined roots. Verify this behavior against your running Hibernate version; do not apply it blindly to Hibernate 5 or to all HQL projection types.

**Automatic entity result deduplication does not reduce the number of SQL `JOIN` rows returned by the database.** The ORM still reads all rows to populate the collection.

### 5.2. Hibernate 5 and Older Online Examples

In Hibernate 5 and earlier versions, many examples wrote:

```java
select distinct o
from PurchaseOrder o
left join fetch o.lines
```

to prevent duplicate root entities in the result list. Some versions offered the `passDistinctThrough` hint to control whether `DISTINCT` was pushed down into SQL in that context.

In Hibernate 6, fetch-join root results are deduplicated automatically, `distinct` in HQL is handled/pushed down per modern semantics, and legacy hints should not be copied mechanically. When upgrading from Hibernate 5 to 6, update your mental model and inspect actual SQL instead of carrying over old workarounds.

### 5.3. Does `JOIN FETCH` Duplicate Elements Inside the Collection Itself?

Distinguish **duplicate root entities in the result `List`** from **duplicate elements inside an association collection**.

For a collection association, Hibernate uses collection metadata (`List`/bag, `Set`, indexed `List`, `Map`, etc.) to assemble elements from SQL rows. Joining multiple collections simultaneously creates repeated combinations that complicate collection reconstruction.

Hibernate rejects fetching multiple bag collections simultaneously with `MultipleBagFetchException`. That error is not solved by deduplicating the outer root `List` afterward: **the issue lies in reconstructing collections from Cartesian row combinations**.

If a bag legitimately allows duplicate elements per mapping, do not convert it to a `Set` merely to make SQL appear cleaner. Collection semantics must fit the domain.

## 6. Three Counts That Can Differ in the Same Query

Suppose:

```java
List<PurchaseOrder> orders = ...;
```

Three independent counts exist:

| Question | Meaning | Sample value |
|---|---|---:|
| How many SQL rows returned? | Number of `JOIN` combinations in the JDBC `ResultSet` | 4 |
| How many distinct order IDs in SQL? | Number of unique root entity keys | 2 |
| What is `orders.size()`? | Number of elements in the post-processed HQL result | 4 or 2 depending on query/version |

If HQL selects only `o` with a non-fetch `JOIN` and no `distinct`, the `List` may contain 4 elements. If Hibernate 6 deduplicates roots of a collection `join fetch`, the `List` contains 2 elements. If the query is `select o, l`, the `List` contains 4 tuples matching the four pairs.

Therefore, **never look solely at a log reading "4 rows returned" and conclude the code received four distinct `PurchaseOrder` objects**.

## 7. `DISTINCT` in SQL: Deduplicating Across the Entire `SELECT` List

SQL `DISTINCT` removes duplicate rows across **all selected expressions**, not by "the parent entity the developer considers unique."

Example:

```sql
SELECT DISTINCT
    o.id,
    o.order_code
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id;
```

Selected columns contain only order fields:

```text
(10, PO-10)
(10, PO-10)
(10, PO-10)
(20, PO-20)
```

SQL `DISTINCT` reduces this to:

```text
(10, PO-10)
(20, PO-20)
```

Yet if you also select the line ID:

```sql
SELECT DISTINCT
    o.id,
    o.order_code,
    l.id
FROM purchase_orders o
JOIN order_lines l ON l.order_id = o.id;
```

the rows:

```text
(10, PO-10, 101)
(10, PO-10, 102)
(10, PO-10, 103)
(20, PO-20, 201)
```

differ on `l.id`, so `DISTINCT` keeps all four rows.

### 7.1. Why Can SQL `DISTINCT` Fail to Reduce Fetch-Join Row Counts?

To materialize child collections, the ORM must select child columns such as `l.id` and `l.sku`. Even if SQL includes `DISTINCT`, `JOIN` rows still differ on child columns. `DISTINCT` cannot collapse three lines into one while still delivering data for all three items.

When Hibernate 6 removes duplicate root entities after a fetch join, that happens at the **entity result layer**, not because the DB deduplicated away the `JOIN` rows.

### 7.2. `DISTINCT` Has a Cost

Depending on the DBMS and query plan, SQL `DISTINCT` may require sorting or hashing to eliminate duplicates. On wide result sets or large `JOIN`s, CPU, memory, and temp storage costs rise.

Never treat `distinct` as a universally free "patch" for every query. First determine:

- Which `JOIN` caused duplication?
- Do you need unique root entities or unique tuples?
- Does SQL `DISTINCT` actually reduce rows transferred?
- Can the `JOIN` be replaced by `EXISTS` or a separate query?
- Does your Hibernate version already deduplicate roots for fetch joins?

## 8. `DISTINCT` in HQL: Depends on What Is Selected

HQL:

```java
List<PurchaseOrder> uniqueOrders =
    entityManager.createQuery(
        """
        select distinct o
        from PurchaseOrder o
        join o.lines l
        where l.quantity > 0
        """,
        PurchaseOrder.class
    ).getResultList();
```

With a non-fetch join selecting only root `o`, `distinct` clearly requests unique orders. Hibernate translates it to appropriate SQL, usually with SQL `DISTINCT`, avoiding repeated roots across multiple lines.

Yet with a tuple query:

```java
List<Object[]> tuples =
    entityManager.createQuery(
        """
        select distinct o, l
        from PurchaseOrder o
        join o.lines l
        """,
        Object[].class
    ).getResultList();
```

`distinct` applies to the value pair `(o, l)`. The three tuples `(Order10, Line101)`, `(Order10, Line102)`, and `(Order10, Line103)` are distinct. The result still contains multiple tuples referencing the same `o`.

**`DISTINCT` does not mean "each root order appears only once" for every select clause.** It is defined over the **unit of selection**.

### 8.1. Single-Entity Query vs. Tuple Query

| HQL | Result type | Unit of uniqueness |
|---|---|---|
| `select o from PurchaseOrder o` | `PurchaseOrder` | One root entity |
| `select o from PurchaseOrder o join o.lines l` | `PurchaseOrder` | Root entity repeated per `JOIN` row unless deduplicated |
| `select distinct o ...` | `PurchaseOrder` | Unique root entity |
| `select o, l from PurchaseOrder o join o.lines l` | `Object[]`/Tuple | `(order, line)` pair |
| `select distinct o, l ...` | `Object[]`/Tuple | Distinct `(order, line)` pair |
| `select l.sku ...` | `String` | One SKU value |
| `select distinct l.sku ...` | `String` | Distinct SKU |
| `select new Dto(o.id, l.sku) ...` | DTO | One DTO per selected value combination |

### 8.2. Scalar `DISTINCT` Can Collapse Values Belonging to Different Entities

Suppose two lines from two different orders share SKU `"A"`. The query:

```java
select distinct l.sku
from OrderLine l
```

returns `"A"` once for both lines. That is right when asking for **distinct SKUs**, yet it does not mean the two `OrderLine` entities are the same entity.

If a DTO must distinguish individual lines, select IDs or identifying attributes. Selecting only non-unique names/codes with `distinct` can drop distinct business records that the UI wanted kept separate.

## 9. DTO Projections: Duplicate DTOs Do Not Mean Duplicate Entities

Consider a DTO:

```java
public record OrderLineRow(
    Long orderId,
    String orderCode,
    String sku
) {}
```

Query:

```java
List<OrderLineRow> rows =
    entityManager.createQuery(
        """
        select new com.example.OrderLineRow(
            o.id,
            o.orderCode,
            l.sku
        )
        from PurchaseOrder o
        join o.lines l
        order by o.id
        """,
        OrderLineRow.class
    ).getResultList();
```

For order 10 with three lines, the query constructs three DTOs sharing `orderId = 10` with different `sku`s.

Hibernate **should not drop the second and third DTOs** just because a user considers them part of the same root order. Each DTO represents **an order–line pair**, not a managed `PurchaseOrder`.

### 9.1. What If the DTO Selects Only Root Columns?

```java
public record OrderSummary(Long id, String orderCode) {}
```

```java
select new com.example.OrderSummary(o.id, o.orderCode)
from PurchaseOrder o
join o.lines l
```

If order 10 has three lines, three DTOs with `(10, "PO-10")` are produced. These are **duplicate projection results**, not three managed entities.

Adding `distinct` to the projection:

```java
select distinct new com.example.OrderSummary(o.id, o.orderCode)
from PurchaseOrder o
join o.lines l
```

can eliminate duplicate tuples depending on the JPQL/HQL provider and generated SQL. Constructor expression syntax and portability vary across versions; for maximum portability, select distinct scalar tuples and map to DTOs in Java.

### 9.2. DTOs Are Not Merged by the Identity Map

The entity identity map applies to **managed entities**. DTOs instantiated via constructor projections are ordinary Java objects not tracked for identity or dirty checking by Hibernate. Two DTOs with identical field values are not automatically collapsed into one object instance.

If a DTO is a Java `record`, its generated `equals`/`hashCode` compares field values, yet that does not automatically deduplicate the query's result `List`.

### 9.3. Grouping by Root Requires Explicit Data Structures

If the UI requires:

```text
Order 10
  - Line 101
  - Line 102
  - Line 103
Order 20
  - Line 201
```

you can:

- Load an entity graph using an appropriate fetch plan.
- Query flat DTOs (one row per line) and group by `orderId` in application code.
- Query a page of orders first, then fetch lines separately.

Do not call `distinct` on `(orderId, sku)` expecting a tree structure. SQL `DISTINCT` removes duplicate rows; it does not nest one-to-many rows into a DTO collection.

## 10. `LEFT JOIN`: Preserves Childless Roots While Still Multiplying Rows

`INNER JOIN` returns only roots with matching children. `LEFT JOIN` also retains childless roots with null child values.

Suppose we add Order 30 with no lines:

```sql
SELECT o.id, l.id
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
ORDER BY o.id, l.id;
```

Result:

```text
(10, 101)
(10, 102)
(10, 103)
(20, 201)
(30, NULL)
```

There are **5 SQL rows** yet **3 root order IDs**. `LEFT JOIN` does not stop row multiplication when a root has many children; it merely preserves childless roots.

### 10.1. `WHERE` on Child Columns Can Alter `LEFT JOIN` Semantics

```java
select o
from PurchaseOrder o
left join o.lines l
where l.quantity >= 2
```

`WHERE l.quantity >= 2` rejects rows where `l` is null, filtering out childless orders just like an inner join.

To retain all roots while restricting which children join, HQL/JPQL commonly supports `ON` predicates for **ordinary joins**:

```java
select o, l
from PurchaseOrder o
left join o.lines l on l.quantity >= :min
```

The output here is root/child tuples; roots still repeat for each child meeting the condition. Never use `ON` indiscriminately to filter `JOIN FETCH` collections: Hibernate restricts `with`/`on` on fetched associations, and fetching a partially filtered collection can leave the managed collection incomplete.

## 11. HQL `EXISTS`: Filtering Roots Without Multiplying Rows by Children

Some queries use `JOIN` solely to ask "does an order have at least one line matching a condition?", without needing the lines.

Instead of:

```java
select distinct o
from PurchaseOrder o
join o.lines l
where l.quantity >= :min
```

write a correlated `EXISTS`:

```java
List<PurchaseOrder> orders =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        where exists (
            select 1
            from OrderLine l
            where l.order = o
              and l.quantity >= :min
        )
        """,
        PurchaseOrder.class
    )
    .setParameter("min", 2)
    .getResultList();
```

`EXISTS` tests for the existence of at least one matching child; it never creates an extra root output row per matching child in the outer query.

This states intent more clearly and avoids needing `DISTINCT` just to deduplicate roots. The DB optimizer can compile `EXISTS` into a semi-join or equivalent plan; actual performance depends on indexes, DBMS, and data.

### 11.1. When Is `JOIN` Still the Right Choice?

When child values are needed for filtering, sorting, or projection:

```java
select o.id, l.sku, l.quantity
from PurchaseOrder o
join o.lines l
where l.quantity >= :min
```

every `(order, line)` pair is meaningful output. Do not replace `JOIN` with `EXISTS` when the application actually needs each child row.

## 12. `COUNT`, `COUNT(DISTINCT)`, and Root Counts for Pagination

The query:

```java
select count(o)
from PurchaseOrder o
join o.lines l
where l.quantity > 0
```

in SQL typically counts matching **`JOIN` rows**, not unique root orders.

With our initial data:

- Order 10 has 3 lines.
- Order 20 has 1 line.
- `count(o)` over the `JOIN` returns **4**.
- Yet unique root orders total **2**.

To count unique order IDs:

```java
Long totalOrders = entityManager.createQuery(
        """
        select count(distinct o.id)
        from PurchaseOrder o
        join o.lines l
        where l.quantity > 0
        """,
        Long.class
    ).getSingleResult();
```

Result on sample data: **2**.

### 12.1. What Does `COUNT(DISTINCT o.id)` Count?

It counts distinct `o.id` values in the matched row set. This usually equals the count of matching root entities when each entity has a single-column ID and joins/filters align.

If an entity uses a composite primary key, choose an appropriate distinct-identifier counting strategy compatible with HQL/DBMS and portability requirements. Never concatenate ID fields as strings in ways that can collide or lose uniqueness.

### 12.2. `COUNT(*)` Differs from `COUNT(child.id)` in `LEFT JOIN`

Suppose Order 30 has no children:

```sql
SELECT o.id, COUNT(*) AS rows_count, COUNT(l.id) AS line_count
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
GROUP BY o.id;
```

For Order 30:

- `COUNT(*) = 1` because `LEFT JOIN` emits one null-extended row.
- `COUNT(l.id) = 0` because `COUNT(expression)` ignores `NULL`.

To count actual children, use `count(l.id)` instead of `count(*)` per join semantics.

### 12.3. Count Queries Must Not Use `FETCH JOIN`

Do not write:

```java
select count(o)
from PurchaseOrder o
left join fetch o.lines
```

A fetch join requires the owner to be selected so the association can attach to returned entities, whereas `count(o)` returns no root entities to attach to. Hibernate normally rejects this query.

Count queries must be separate queries without fetch joins, sharing the same filter conditions as the paged query so totals match.

## 13. Pagination: Duplicate `JOIN` Rows Break Page Size Expectations

Suppose the UI requests 10 orders per page. If you write:

```java
List<PurchaseOrder> page =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        join o.lines l
        order by o.id
        """,
        PurchaseOrder.class
    )
    .setFirstResult(0)
    .setMaxResults(10)
    .getResultList();
```

If the first order has 10 lines, the first 10 SQL rows all belong to that single order ID. The result will not contain 10 distinct orders as the UI expected.

### 13.1. `DISTINCT` and Pagination

`select distinct o` on a non-fetch join can allow SQL to paginate over unique root projections in suitable cases. Still, consider:

- Does `order by` reference child columns or root columns?
- Does the DBMS allow sorting by expressions absent from the `DISTINCT` select list?
- If one root has multiple children with different sort values, how is the root's page position defined?
- Does the count query use `count(distinct o.id)` or count join rows?

Do not treat `distinct` as a universal fix for every joined pagination query. If sorting by child attributes, define an aggregate (such as min/max child timestamp) or a deterministic "representative child" rule.

### 13.2. Collection Fetch Joins and Pagination

With:

```java
select o
from PurchaseOrder o
left join fetch o.lines
order by o.id
```

and `setMaxResults(10)`, a raw SQL limit could slice through the middle of an order's collection. Depending on version and configuration, Hibernate may load the whole matching result and paginate in memory while logging a warning; when `fail_on_pagination_over_collection_fetch` is enabled, it throws an exception.

**Never combine a collection fetch join directly with database pagination expecting a clean page of roots and complete collections.**

### 13.3. Two-Step Pattern: Paginate IDs First, Fetch Graph Second

Step 1: query a page of root IDs:

```java
List<Long> ids = entityManager.createQuery(
        """
        select o.id
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc, o.id desc
        """,
        Long.class
    )
    .setParameter("status", OrderStatus.CONFIRMED)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

Step 2: load the graph for just those IDs:

```java
List<PurchaseOrder> orders = ids.isEmpty()
    ? List.of()
    : entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        left join fetch o.lines
        where o.id in :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", ids)
    .getResultList();
```

In Hibernate 6, collection fetch joins automatically deduplicate the root list. On older Hibernate or for portability, verify `distinct`/dedup semantics.

**Important:** `IN (:ids)` does not preserve the order of the ID list. After the second query, re-sort results in Java according to the step-1 ID ordering if display order must be preserved.

If step 1 joins to filter roots, use `EXISTS` or `distinct` in the ID query for accurate cardinality. If concurrent writes may alter rows between the two queries, ensure transaction isolation/snapshot semantics fit UI expectations.

### 13.4. Do Not Use `Set` to Paper Over Broken Pagination

An incorrect workaround:

```java
List<PurchaseOrder> raw = queryWithJoinAndLimit(10);
Set<PurchaseOrder> unique = new LinkedHashSet<>(raw);
```

If 10 SQL rows cover only 2 root orders, the `Set` contains just 2 items rather than pulling 8 more orders. The screen displays truncated pages.

Moreover, `Set` relies on entity `equals`/`hashCode`; flawed implementations can drop distinct entities or break when IDs are assigned upon persist. Never use `Set` to mask query cardinality bugs.

## 14. `JOIN FETCH` Across Multiple Collections and Data Explosion

Suppose:

```java
@Entity
class PurchaseOrder {
    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines;

    @OneToMany(mappedBy = "order")
    private List<Payment> payments;
}
```

Query:

```java
select o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.payments
```

If one order has 100 lines and 20 payments, SQL returns **2,000 rows** for a single order, even though Hibernate returns **one root `PurchaseOrder`**.

Consequences:

- Massive redundant data sent over the network.
- High CPU/memory cost in JDBC `ResultSet` processing and entity hydration.
- Repeated root and child association combinations.
- Large sort/hash/join buffers in the database.
- `MultipleBagFetchException` when fetching multiple bag associations concurrently.

### 14.1. Why Does Hibernate Reject Multiple Bags?

Bags lack positional indexes or uniqueness guarantees to distinguish "an element duplicated by a `JOIN`" from "an element legitimately appearing twice in the bag." When fetching multiple bags simultaneously, SQL combinations make safe collection reconstruction ambiguous in many mappings. Hibernate throws `MultipleBagFetchException` instead of silently building corrupt graphs.

Changing `List` to `Set` purely to bypass the exception alters domain semantics and equality. If the domain genuinely models a unique set, `Set` fits; never force every bag into a `Set` solely for query convenience.

### 14.2. Splitting Multi-Collection Fetch Joins into Multiple Steps

A cleaner strategy:

1. Load orders and to-one associations via `JOIN FETCH`.
2. Load `lines` via a separate query or batch fetching.
3. Load `payments` via a separate query or batch fetching.
4. Execute in the same persistence context so managed root entities are reused.
5. Map to DTOs before exposing via APIs.

Example:

```java
List<PurchaseOrder> orders = loadOrders();

List<Long> ids =
    orders.stream().map(PurchaseOrder::getId).toList();

entityManager.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    where o.id in :ids
    """,
    PurchaseOrder.class
).setParameter("ids", ids).getResultList();

entityManager.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    left join fetch o.payments
    where o.id in :ids
    """,
    PurchaseOrder.class
).setParameter("ids", ids).getResultList();
```

This assumes `ids` is non-empty and associations exist in the mapping. Both queries run inside the same persistence context, so root entities are shared. In Hibernate 6, `distinct` is unnecessary merely for fetch-join root dedup, though it appears in older code; understand its SQL cost.

## 15. Batch Fetching and Subselects as Alternatives to Wide Collection Joins

Not every association must load in one SQL statement. With multiple root owners:

- `@BatchSize` batches lazy collection initializations across multiple owners into an `IN (:ids)` `SELECT`.
- `@Fetch(FetchMode.SUBSELECT)` loads the same collection role for previously queried owners via a single SQL subselect.
- Dedicated DTO queries select only displayed columns.

Batch fetching example:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 20)
private List<OrderLine> lines;
```

If an initial query loaded 40 orders, accessing `lines` triggers Hibernate to load collections for batches of orders in secondary `SELECT`s rather than 40 individual `SELECT`s.

Subselect fetching example:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines;
```

When one collection is initialized, Hibernate loads that role for all owners returned by the prior query.

Never confuse `hibernate.jdbc.batch_size` (batching DML `INSERT`/`UPDATE`/`DELETE`) with `hibernate.default_batch_fetch_size` (batching lazy `SELECT` associations). They are completely different mechanisms.

**Important for this topic:** batch/subselect still loads multiple children, yet avoids multiplying root rows in the primary SQL query like collection `JOIN FETCH`. It does not turn a one-to-many relationship into one-to-one.

## 16. `GROUP BY` and Aggregates: Intentionally Producing One Result per Group

If you want each order once alongside its line count, use an aggregate:

```java
public record OrderStats(
    Long orderId,
    Long lineCount
) {}
```

```java
List<OrderStats> stats =
    entityManager.createQuery(
        """
        select new com.example.OrderStats(
            o.id,
            count(l.id)
        )
        from PurchaseOrder o
        left join o.lines l
        group by o.id
        order by o.id
        """,
        OrderStats.class
    ).getResultList();
```

On the sample data, the result is:

```text
OrderStats(10, 3)
OrderStats(20, 1)
```

`GROUP BY` changes the **result grain** to one row per group—unlike using the identity map to strip duplicate roots.

### 16.1. `COUNT` When Joining Two Collections

Joining both `lines` and `payments`:

```java
select o.id, count(l.id), count(p.id)
from PurchaseOrder o
left join o.lines l
left join o.payments p
group by o.id
```

repeats each line per payment and vice versa. `count(l.id)` and `count(p.id)` become inflated.

Consider:

```java
select o.id, count(distinct l.id), count(distinct p.id)
from PurchaseOrder o
left join o.lines l
left join o.payments p
group by o.id
```

or separate subqueries/aggregates per collection to avoid cross-product work. `count(distinct ...)` fixes inflated counts by child identifier, yet SQL still processes the large `JOIN` rows prior to aggregation. On large datasets, separate queries or pre-aggregated read models perform better.

### 16.2. `GROUP BY` Is Not `DISTINCT`

- `DISTINCT` removes result rows having identical selected values.
- `GROUP BY` forms groups and enables `COUNT`, `SUM`, `MIN`, `MAX`, etc.
- ORM root deduplication handles entity result identity; it does not sum or count.

Pick the right tool for the requirement: "each unique order," "line count per order," or "each order–line pair."

## 17. One Query Returning the Same Entity Instance Across Multiple Tuples

HQL:

```java
List<Object[]> tuples =
    entityManager.createQuery(
        """
        select o, l
        from PurchaseOrder o
        join o.lines l
        order by o.id, l.id
        """,
        Object[].class
    ).getResultList();
```

On the sample data, four tuples are returned:

```text
tuple 1 = [Order10, Line101]
tuple 2 = [Order10, Line102]
tuple 3 = [Order10, Line103]
tuple 4 = [Order20, Line201]
```

The first element `o` in the first three tuples is **the exact same object reference**:

```java
PurchaseOrder first =
    (PurchaseOrder) tuples.get(0)[0];

PurchaseOrder second =
    (PurchaseOrder) tuples.get(1)[0];

System.out.println(first == second); // true in the same context
```

This is **correct**. Each tuple represents a distinct line; do not discard the second tuple merely because `Order10` appeared in the first tuple.

### 17.1. Tuple Aliases and Result Transformers

Hibernate provides APIs for tuple/list transformation or DTO mapping. If using a transformer to group results into a tree structure, key root and child identity properly.

Never assume row adjacency implies a new entity. With collection joins, a root can appear non-contiguously depending on `ORDER BY`. Key grouping on root ID and track unique child IDs as domain rules require.

Nor does a custom transformer reduce SQL traffic: joined rows have already crossed JDBC before the transformer runs.

## 18. First-Level Cache Is Neither Query Cache Nor Second-Level Cache

Hibernate's first-level cache is bound to the persistence context and entity identity:

```java
PurchaseOrder a = entityManager.find(PurchaseOrder.class, 10L);
PurchaseOrder b = entityManager.find(PurchaseOrder.class, 10L);
assert a == b;
```

This **differs from**:

- Second-level cache: shares cached entity/collection data across sessions per configuration and consistency policies.
- Query cache: caches query results where supported, usually paired with entity caching and invalidation.
- SQL result sets: actual rows returned over JDBC when a query executes.

A `JOIN` query can read many SQL rows even if the root objects already reside in the persistence context. The identity map stops Hibernate from allocating a fresh managed root instance per row, yet **does not reduce the number of SQL `JOIN` combinations**.

When profiling, separate database `JOIN` execution time, network transfer, entity hydration, root deduplication, and cache lookups.

## 19. Common Misconceptions About HQL `DISTINCT`

### 19.1. "`DISTINCT` always evaluates only the parent entity's primary key"

False across projections. SQL `DISTINCT` evaluates the full select expression set, while HQL `DISTINCT` applies to the result shape. With `select o, l`, two tuples sharing `o` with different `l` remain distinct.

### 19.2. "`JOIN FETCH` in Hibernate 6 no longer produces duplicate SQL rows"

False. The ORM removes duplicate root entities from the result `List` after reading SQL. SQL still returns child rows to populate collections.

### 19.3. "If `List.size()` is 2, the database returned only 2 rows"

Not necessarily. A fetch-join query can return 100 SQL rows and 2 root entities. Inspect SQL logs and driver metrics for actual row counts.

### 19.4. "Three order lines mean the DB has three `Order` entities"

No. Three `JOIN` rows can share one order PK; one order entity paired with three child rows.

### 19.5. "Seeing the same reference three times in a `List` means Hibernate allocated three objects"

No. A Java `List` allows the same object reference at multiple positions.

### 19.6. "ID-based entity equality makes Hibernate auto-deduplicate every query"

No. Domain `equals`/`hashCode` does not alter HQL result list semantics. The ORM applies specific rules for query shape/`distinct`/fetch joins and entity identity.

### 19.7. "`Set` completely solves duplication and pagination"

No. `Set` deduplicates in Java after data is fetched. It never makes the DB return a full page of unique roots and can break ordering or collection semantics.

### 19.8. "`JOIN FETCH` both loads data and safely filters collections"

Never filter a fetched association to build a partially populated managed collection and treat it as complete. Hibernate restricts `on`/`with` on fetch joins; where permitted, take care not to create incomplete collections.

### 19.9. "`SELECT DISTINCT` is always faster than multiple `SELECT`s"

Uncertain. SQL `DISTINCT` adds sorting/hashing; wide `JOIN`s transfer redundant data. Batch fetching or split queries often lower total cost.

### 19.10. "`COUNT(o)` over a `JOIN` equals the order count"

Not when one order matches multiple children. Use `count(distinct o.id)` or `EXISTS`/dedicated count queries for unique roots.

## 20. Observing the Three Duplication Layers in Integration Tests

Assume Hibernate 6, a fixture with Order 10 (three lines) and Order 20 (one line), and an active persistence context.

### 20.1. Non-Fetch Join Selecting Root

```java
List<PurchaseOrder> result =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        join o.lines l
        where l.quantity > 0
        order by o.id
        """,
        PurchaseOrder.class
    ).getResultList();
```

Inspect `result.size()` and compare:

```java
long distinctIds = result.stream()
    .map(PurchaseOrder::getId)
    .distinct()
    .count();

System.out.println(result.size());
System.out.println(distinctIds);
```

You can see `List` size exceeding the count of distinct root IDs. This demonstrates distinguishing `List` elements from entity identity, rather than asserting a universal behavior across all query shapes/versions.

### 20.2. Collection Fetch Join in Hibernate 6

```java
List<PurchaseOrder> fetched =
    entityManager.createQuery(
        """
        select o
        from PurchaseOrder o
        left join fetch o.lines
        order by o.id
        """,
        PurchaseOrder.class
    ).getResultList();
```

In Hibernate 6, collection fetch joins automatically deduplicate root entity results. Expect the root list to hold unique orders by identity, even though SQL returned more rows.

### 20.3. Tuple Projections Keep Every Pair

```java
List<Object[]> pairs =
    entityManager.createQuery(
        """
        select o, l
        from PurchaseOrder o
        join o.lines l
        order by o.id, l.id
        """,
        Object[].class
    ).getResultList();
```

Expect every matching root–line pair, such as four tuples for four lines.

### 20.4. Root Count vs. Join Row Count

```java
Long joinedRows = entityManager.createQuery(
    """
    select count(o)
    from PurchaseOrder o
    join o.lines l
    """,
    Long.class
).getSingleResult();

Long distinctOrders = entityManager.createQuery(
    """
    select count(distinct o.id)
    from PurchaseOrder o
    join o.lines l
    """,
    Long.class
).getSingleResult();
```

On the initial fixture, illustrative values are `joinedRows = 4` and `distinctOrders = 2`.

### 20.5. Enabling SQL Logging

Spring Boot + Hibernate 6 example:

```properties
logging.level.org.hibernate.SQL=DEBUG
spring.jpa.properties.hibernate.generate_statistics=true
```

To inspect bind values:

```properties
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Enable bind tracing only in controlled environments since logs may expose personal or secret data. SQL logs show statements, not automatically the number of JDBC rows returned. To analyze cardinality, inspect query plans, DB metrics, and measurements.

### 20.6. Why Not Test Merely by Counting Instantiated Entity Objects?

Hibernate maintains a persistence context cache, so objects may be reused. Measuring "how many objects a query instantiated" depends on pre-query context state, caches, entity graphs, and mappings. Instead verify:

- SQL `JOIN` cardinality for the fixture.
- Unique root ID count.
- HQL result shape (entity, tuple, scalar, DTO).
- Returned element count after Hibernate post-processing.
- Behavior for your chosen Hibernate version.

Technical tests should seed fixtures with explicit child counts per root so identity is never confused with row multiplicity.

## 21. Measure Actual SQL Row Counts Instead of Inferring from `List.size()`

A systematic check:

1. Seed a known distribution: 10 roots, 10 children each.
2. Run a `JOIN` query projecting both root ID and child ID.
3. Count returned tuples; on clean one-to-many data, expect 100 tuples.
4. Run the entity query and record `List.size()`.
5. Run `count(distinct root.id)` to verify unique root IDs.
6. Run the fetch-join query on Hibernate 6 and observe root deduplication.
7. Measure SQL duration, row count, bytes transferred, and hydration memory.
8. Compare `JOIN FETCH` against batch/subselect/DTO if payloads are large.

Never conclude "`JOIN FETCH` is best because it's one SQL statement" while ignoring result set size. Query count is an important metric, yet **insufficient alone**.

### 21.1. SQL Query Count and SQL Row Count Are Orthogonal Dimensions

| Strategy | Query count | Result rows |
|---|---|---|
| `JOIN FETCH` one collection | Few queries, often one main query | Potentially many rows proportional to children |
| Lazy `SELECT` per collection | One main query + many secondary queries | Few rows per secondary query; still fetches all child data |
| `BATCH` fetch | One main query + a few secondary queries | Avoids repeating root columns in main query |
| `SUBSELECT` fetch | One main query + one secondary query per collection role | Can load many collections together |
| DTO aggregate | Potentially one query | Few rows when grouped/aggregated per root |

There is no universal winner: measure root counts, children per root, indexes, DB latency, and data actually consumed.

## 22. Practical Scenarios and HQL Choices

### 22.1. "Get all orders having at least one high-quantity line"

Appropriate:

```java
select o
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o and l.quantity >= :min
)
```

No `JOIN` is needed to multiply rows per matching line when the goal is solely filtering roots.

### 22.2. "Get each order once together with all its lines"

For a single order or small set:

```java
select o
from PurchaseOrder o
left join fetch o.lines
where o.id = :id
```

In Hibernate 6, fetch-join root duplicates are removed from the entity result `List`. SQL still carries the line rows.

### 22.3. "Get every order–line pair for CSV export"

Appropriate:

```java
select o.id, o.orderCode, l.id, l.sku
from PurchaseOrder o
join o.lines l
order by o.id, l.id
```

Pair-level output is exact here. Do not deduplicate roots, or exported line rows would be lost.

### 22.4. "Get total count of orders matching a line filter"

Appropriate:

```java
select count(distinct o.id)
from PurchaseOrder o
join o.lines l
where l.quantity >= :min
```

Or count roots using `EXISTS`. Never use `count(o)` over a `JOIN` if it counts the same root multiple times.

### 22.5. "Get a page of 20 orders along with their lines"

Prefer paginating root IDs first and fetching lines for those IDs, or using batch fetching/DTOs. Avoid `setMaxResults(20)` directly on a collection fetch join.

### 22.6. "Get orders with multiple collections for a dashboard"

Avoid fetch-joining multiple bags in one query. Split queries, use batch/subselect fetching, or aggregate/project. If only child counts or sums are needed, avoid hydrating full child entities.

## 23. Choosing the Right Deduplication Tool

| Goal | Usually suitable tool | Avoid confusing |
|---|---|---|
| One root entity per ID after non-fetch `JOIN` | `select distinct o` or `EXISTS` | `JOIN` rows are not new root entities |
| One root entity with collection fetch in Hibernate 6 | `JOIN FETCH` for small sets; ORM dedups roots | SQL still multiplies rows |
| Count matching root IDs | `count(distinct o.id)` or `EXISTS` query | `count(o)` over `JOIN` counts rows |
| Count children per root | `group by o.id` + `count(l.id)` | `LEFT JOIN` + `COUNT(*)` counts 1 for empty roots |
| Count two collections simultaneously | `count(distinct child.id)` or separate aggregates | Cross products inflate counts |
| Every root–child pair | Tuple/DTO projection | Do not auto-deduplicate "repeated roots" |
| Paginate roots | Page IDs + fetch graph, or DTO root query | Limits on joined collection rows |
| HQL join solely to check child existence | Correlated `EXISTS` | `JOIN` + `DISTINCT` is not always optimal |
| Avoid huge root-column repetition loading collections | `BATCH`/`SUBSELECT`/split queries | A single wide `JOIN` SQL can still be expensive |
| Multiple bag collections | Split fetch plans | `Set` is not a magic mapping fix |

## 24. Debugging Workflow When Seeing "Duplicate" Results

When query results appear to contain duplicates, follow these steps in order:

1. **Inspect the `select` clause.** Does the query select entity `o`, tuple `o, l`, scalars, or a DTO?
2. **Check `JOIN` cardinality.** How many children match each root?
3. **Check root IDs.** How many rows share the same root PK?
4. **Check Hibernate version.** Is there a collection fetch join running on Hibernate 6?
5. **Separate SQL duplicates from Java `List` duplicates.** Log/JDBC rows differ from `result.size()`.
6. **Check the persistence context.** Same ID in one context resolves to one instance even if the `List` repeats references.
7. **Evaluate `DISTINCT` at the right unit.** Do you want unique roots, unique tuples, or unique scalars?
8. **Check pagination.** Do limit/offset apply to rows or roots?
9. **If `JOIN` only checks child presence, consider `EXISTS`.**
10. **If joining multiple collections, check row multiplication/`MultipleBagFetchException`.**
11. **If returning counts, verify `COUNT` vs. `COUNT(DISTINCT)`.**
12. **Measure real performance.** Reduce SQL and hydration cost where needed, not just `List.size()`.

This workflow prevents "fixing" bugs by wrapping results in `new HashSet<>(results)` and accidentally breaking order, shrinking pages, or hiding expensive SQL `JOIN`s.

## 25. Conclusion

In HQL/Hibernate, **duplicate SQL rows, duplicate entity instances, and duplicate result elements are three distinct concepts**.

A one-to-many `JOIN` creates multiple SQL rows sharing the parent entity's ID because each row represents a **parent–child combination**. Hibernate uses the persistence context to maintain **one managed entity instance per identity**, yet an HQL result `List` can still hold the same reference multiple times when deduplication is not requested. Specifically for **collection `JOIN FETCH` in Hibernate 6**, the ORM automatically removes duplicate root entities after reading SQL; doing so does not eliminate SQL row multiplication or `JOIN` cost.

Use `DISTINCT` when you genuinely want unique result values/tuples, `EXISTS` when only checking child existence, `COUNT(DISTINCT root.id)` when counting root IDs, and `GROUP BY` when aggregating. For collection fetch joins with pagination, paginate root IDs first or switch to batch/subselect/projections so SQL rows are never mistaken for UI page units.

The most effective habit is always asking: **"Is the result unit I want an SQL row, an entity pair, a root entity, or a business group?"** From that answer, choose the appropriate HQL shape, `DISTINCT`, fetch plan, and pagination strategy.

### References

- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — HQL/JPQL querying, fetching, associations, and pagination.
- [Hibernate ORM Query Language Reference](https://docs.jboss.org/hibernate/orm/current/querylanguage/html_single/Hibernate_Query_Language.html) — `JOIN`, `FETCH JOIN`, `DISTINCT`, aggregates, grouping, and select projections.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — query result processing and Hibernate-specific APIs.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — JPQL `DISTINCT`, fetch joins, result semantics, aggregate functions, and persistence context.

Examples of automatic root entity deduplication in fetch joins are based on **Hibernate 6**; older Hibernate releases or different query shapes may behave differently. In practice, verify against your exact Hibernate release, DBMS/Dialect, and actual SQL row counts rather than inferring from result `List` length.
