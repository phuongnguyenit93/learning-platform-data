# Offset Pagination and Stable Ordering

## 1. Problem: Long Lists Should Not Be Loaded All at Once

An order management screen may store hundreds of thousands of records, while at any moment the user only needs to view 20 or 50 orders. Loading all entities and slicing the list in Java is not a proper pagination strategy:

```java
// Avoid: loading everything before slicing in memory.
List<PurchaseOrder> all = entityManager.createQuery(
    "from PurchaseOrder o order by o.createdAt desc",
    PurchaseOrder.class
).getResultList();

List<PurchaseOrder> page = all.subList(100, 120);
```

This approach reads and materializes the entire list, keeps many entities in the Persistence Context, and wastes RAM, network bandwidth, and time.

The common solution is **offset pagination**:

- Choose a maximum number of records per page (`pageSize` or `limit`).
- Skip a number of preceding records (`offset`).
- Return the slice of results according to a defined order.

For a 0-based page index:

\[
\text{offset} = \text{pageIndex} \times \text{pageSize}
\]

Example:

| Displayed page | `pageIndex` (0-based) | `pageSize` | `offset` | Sorted result positions |
|---|---:|---:|---:|---|
| Page 1 | 0 | 20 | 0 | 1–20 |
| Page 2 | 1 | 20 | 20 | 21–40 |
| Page 3 | 2 | 20 | 40 | 41–60 |
| Page 6 | 5 | 20 | 100 | 101–120 |

However, **LIMIT/OFFSET without a proper ORDER BY** is a design flaw: the database is not required to return rows in any default order. Even with an `ORDER BY`, if rows share identical sort values, their relative order remains non-deterministic.

This lesson focuses on two aspects that must go together:

1. How to use `setFirstResult()`, `setMaxResults()`, and SQL `OFFSET/LIMIT` through Hibernate.
2. How to design a **stable, deterministic order** to prevent missing or duplicated records across pages on an unchanging dataset, while understanding the limits of offset pagination under concurrent mutations.

## 2. How Does OFFSET Pagination Work?

Suppose a `purchase_orders` table:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(64) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Common SQL on PostgreSQL/MySQL:

```sql
SELECT
    id,
    order_number,
    status,
    total_amount,
    created_at
FROM purchase_orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 40;
```

Meaning:

1. Filter orders with `status = 'PAID'`.
2. Sort by newest `created_at` first; on ties, higher `id` first.
3. Skip the first 40 rows **after filtering and sorting**.
4. Return at most the next 20 rows.

Standard SQL or other dialects may use:

```sql
OFFSET 40 ROWS
FETCH NEXT 20 ROWS ONLY
```

In intent, both express a page from position 41 to 60 of the sorted results. The actual syntax is determined by the database dialect.

### Offset Is Not ID

`OFFSET 40` **does not mean** `WHERE id > 40`. Offset counts **row position in the result set after `WHERE`/`ORDER BY`**, regardless of whether primary key values are contiguous.

For example, IDs might be `1, 10, 100, 500` due to deletions or imports. Offset only skips a row count; it ignores gaps between IDs.

### LIMIT Does Not Guarantee Full Pages

If only 7 matching rows remain after `offset = 40`, `LIMIT 20` returns 7. If the offset exceeds the total number of matching records, the result is an empty list.

## 3. Which APIs Do Hibernate and JPA Use for Pagination?

Jakarta Persistence defines these methods on `Query`/`TypedQuery`:

```java
setFirstResult(int startPosition)
setMaxResults(int maxResult)
```

Example:

```java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(40)
.setMaxResults(20)
.getResultList();
```

- `setFirstResult(40)`: skips the first 40 results, 0-based index.
- `setMaxResults(20)`: caps at most 20 results.
- `getResultList()`: executes the query and returns the page's results.

HQL still describes **filters and ordering**, while pagination is configured on the query object. Hibernate uses the dialect to generate database-appropriate SQL.

### Same Idea with Hibernate Session

```java
List<PurchaseOrder> orders = session.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(40)
.setMaxResults(20)
.getResultList();
```

`EntityManager` is the Jakarta Persistence API, whereas `Session` is the Hibernate API. For standard pagination, `setFirstResult`/`setMaxResults` is clear and fairly portable.

### Does HQL Have Limit/Offset Syntax?

Modern HQL generations may support result-limiting clauses directly in the query. However, support and syntax depend on the Hibernate version; for applications keeping Jakarta Persistence APIs, `setFirstResult` and `setMaxResults` are easier to control.

**Do not both embed dialect-specific `LIMIT/OFFSET` inside SQL/HQL and apply `setFirstResult`/`setMaxResults`** without knowing how the two interact. Pick one clear pagination mechanism per query.

## 4. What Is Stable Ordering and Why Does It Matter?

In SQL, rows in a relation **have no reliable default order**. Without `ORDER BY`, the database is free to return rows according to the current query plan. Indexes, parallelism, statistics, and DB versions can alter that order.

Two executions of:

```sql
SELECT id, order_number
FROM purchase_orders
WHERE status = 'PAID'
LIMIT 20 OFFSET 0;
```

carry no contract that the same 20 orders appear even when data has not changed.

### ORDER BY on a Single Column Is Often Not Enough

Suppose the data has these values:

| id | created_at | status |
|---:|---|---|
| 105 | 2026-11-15 09:00:00 | PAID |
| 104 | 2026-11-15 09:00:00 | PAID |
| 103 | 2026-11-15 09:00:00 | PAID |
| 102 | 2026-11-15 08:50:00 | PAID |
| 101 | 2026-11-15 08:40:00 | PAID |

With:

```sql
ORDER BY created_at DESC
```

rows `105`, `104`, and `103` **tie on the sort key**. The database is allowed to place them in any order within that tied group.

If `pageSize = 2`:

```text
Page 1 query:
  [105, 104]

Page 2 query (database picks a different order within the tied timestamp group):
  [104, 102]

Outcome:
  104 can appear on both pages;
  103 may never appear on any page.
```

This can occur **even when the underlying data has not changed** because the sort key fails to distinguish the three rows.

### Adding a Unique Secondary Key

```sql
ORDER BY created_at DESC, id DESC
```

Since `id` is unique and non-NULL, the order of all matching orders is fully determined:

```text
105, 104, 103, 102, 101

Page 1, size=2: [105, 104]
Page 2, size=2: [103, 102]
Page 3, size=2: [101]
```

**Rule:** an offset pagination query needs an `ORDER BY` defining a **total order** over the paginated rows. Usually this is achieved by pairing the business sort key with a unique primary key as a tie-breaker.

## 5. Primary Sort Key and Tie-Breaker

A business sort field is rarely unique:

- `createdAt`: multiple orders recorded within the same millisecond.
- `status`: thousands of orders sharing a status.
- `totalAmount`: multiple orders with the same price.
- `customerName`: multiple customers with the same name.
- `updatedAt`: records updated in the same batch.

Append a unique key at the end:

```hql
order by o.createdAt desc, o.id desc
```

Or:

```hql
order by o.totalAmount asc, o.id asc
```

If the entity uses a composite primary key, ensure the tie-breaker field set guarantees uniqueness across the paginated domain; a single ID column may not suffice.

### Do Not Rely on HashMap/HashSet Order or Physical Order

Never rely on:

- Insertion order in the table.
- Assuming auto-increment IDs equal chronological creation order.
- Index scan row order without `ORDER BY`.
- Whatever order Hibernate happened to return in one run.
- Java collection order unless guaranteed by the query.

The tie-breaker's uniqueness must be expressed in the `ORDER BY` of the **database query itself**.

### Stable Order Does Not Mean Immutable Results

A unique key removes ambiguity when **comparing rows with identical sort keys**. It does not prevent others from inserting, deleting, or updating records between two page requests. Those are two separate concerns requiring separate handling.

## 6. Examples of Unstable ORDER BY Clauses

| ORDER BY | Problem | Solution |
|---|---|---|
| No `ORDER BY` | No guaranteed order | Business field + unique key |
| `status` | Many records share the same status | `status, created_at DESC, id DESC` |
| `created_at DESC` | Timestamps frequently tie | `created_at DESC, id DESC` |
| `total_amount ASC` | Monetary amounts often tie | `total_amount ASC, id ASC` |
| `lower(customer_name)` | Normalized names can tie | Append root `id` |
| `random()` | Order changes on every run | Do not use for continuous pagination |
| `updated_at DESC` | An update can move a row elsewhere | Append ID; consider snapshot/keyset |
| Nullable sort field | `NULL` placement depends on dialect/defaults | Specify null ordering + ID |

### Random Functions Are Unsuitable for Standard Pagination

`ORDER BY random()` or `ORDER BY rand()` yields a different order on each invocation. Page 2 does not continue Page 1 from a stable list. If a business requirement calls for a paginated randomized list, bind a stable session seed/ranking or materialize the chosen order.

## 7. Illustrative Java Model

Assume:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount",
            precision = 18, scale = 2, nullable = false)
    private BigDecimal totalAmount;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public String getOrderNumber() { return orderNumber; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
```

This model references `Customer`, `OrderLine`, and `ArrayList` for illustration; real classes need appropriate mappings and imports. The key point is that `createdAt` is not unique, while `id` acts as the tie-breaker.

In this example, `PurchaseOrder`'s ID is assumed unique across the table. If a multi-tenant system uses composite keys, tenant filtering and sorting must match the actual key structure.

## 8. HQL Pagination in a Service Method

Define a request:

```java
public record OrderPageRequest(
    OrderStatus status,
    int pageIndex,
    int pageSize
) {}
```

Simple service:

```java
public List<PurchaseOrder> findPage(
        EntityManager em,
        OrderPageRequest request) {

    if (request.pageIndex() < 0) {
        throw new IllegalArgumentException(
            "pageIndex must be >= 0"
        );
    }

    if (request.pageSize() < 1 || request.pageSize() > 100) {
        throw new IllegalArgumentException(
            "pageSize out of range"
        );
    }

    int offset = Math.multiplyExact(
        request.pageIndex(),
        request.pageSize()
    );

    return em.createQuery(
        "select o from PurchaseOrder o " +
        "where o.status = :status " +
        "order by o.createdAt desc, o.id desc",
        PurchaseOrder.class
    )
    .setParameter("status", request.status())
    .setFirstResult(offset)
    .setMaxResults(request.pageSize())
    .getResultList();
}
```

Notable details:

1. `pageIndex` is 0-based.
2. `pageSize` must be positive and capped per API limits.
3. `Math.multiplyExact(...)` catches overflow when computing `pageIndex * pageSize`.
4. The query always has an `ORDER BY` ending in a unique key.
5. `status` is bound via parameter; never concatenate input into HQL.
6. `getResultList()` returns an empty list if no rows exist at that offset.

### Why Not Compute page * size Unconditionally?

Java `int` is bounded. If `pageIndex` is large enough that multiplication exceeds `Integer.MAX_VALUE`, `pageIndex * pageSize` overflows into a negative number or wrong value.

`setFirstResult` takes an `int`. If an API accepts huge page numbers, cap them upfront; that is also a signal to consider **keyset/cursor pagination** instead of huge offsets.

Here `Math.multiplyExact` throws `ArithmeticException` on overflow. The API layer should translate that into an appropriate validation error rather than an opaque server error.

## 9. From 1-Based Page APIs to 0-Based Queries

UIs often display "Page 1, Page 2, Page 3", while `setFirstResult` uses 0-based offsets.

If an HTTP API receives:

```text
GET /orders?page=1&size=20
```

and uses **1-based** page conventions, convert it:

```java
int pageIndex = pageNumber - 1;
int offset = Math.multiplyExact(pageIndex, size);
```

If the API uses **0-based** conventions, do not subtract 1.

**Never mix both numbering conventions** within the same application. Off-by-one bugs commonly skip 20 rows on page 1 or return page 3 when requesting page 2.

### Example

| HTTP page (1-based) | JPA offset (size = 10) |
|---:|---:|
| 1 | 0 |
| 2 | 10 |
| 3 | 20 |

API documentation must state clearly whether `page` starts at 0 or 1, size limits, default sorting, and filter parameter semantics.

## 10. Do Not Confuse LIMIT with Post-JOIN SQL Row Counts

Paginating root entities is straightforward when the query only reads `PurchaseOrder` without multiplying rows.

However, when joining a one-to-many association:

```hql
select o
from PurchaseOrder o
join o.lines l
where l.sku = :sku
order by o.createdAt desc, o.id desc
```

One `Order` can have multiple matching `OrderLine` rows. The SQL `JOIN` can generate **multiple rows for the same Order**:

```text
Order#10  Line#1
Order#10  Line#2
Order#9   Line#3
Order#8   Line#4
```

If the database applies `LIMIT 2` over joined rows, both rows might belong to Order#10. After entity deduplication, the page may contain **only one Order**, even though size = 2 was requested.

### How to Handle This

- When you only need to know whether an `Order` has at least one matching line, prefer `EXISTS`:

```hql
select o
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o and l.sku = :sku
)
order by o.createdAt desc, o.id desc
```

- If a `JOIN` is necessary and unique roots are needed, consider `SELECT DISTINCT o` and inspect the generated SQL and Hibernate/dialect behavior.
- For complex paged queries, paginate root IDs first and then load entities/DTOs for those IDs.

**Determine whether you are paginating SQL rows or entity/domain records.** Never assume a 1:1 ratio when joining a to-many association.

## 11. Why Collection FETCH JOIN Easily Breaks Pagination

Example:

```hql
select o
from PurchaseOrder o
left join fetch o.lines
where o.status = :status
order by o.createdAt desc, o.id desc
```

Because `o.lines` is a collection, each `Order` can appear multiple times in the SQL result set so Hibernate can hydrate its lines.

If `setMaxResults(20)` were applied directly to 20 SQL rows, the page could contain fewer than 20 `Order`s or even truncate the last `Order`'s collection. Therefore Hibernate must handle pagination specially; depending on version, it may **apply pagination in memory** after loading a large result set, accompanied by a warning.

Consequences:

- A 20-Order page can force the database to return tens of thousands of rows.
- Heap usage and hydration spike.
- Fails to limit data at the DB level.
- Query latency becomes unpredictably slow.

### Fail-Fast Configuration

Hibernate provides settings regarding pagination over collection fetches, such as `hibernate.query.fail_on_pagination_over_collection_fetch` in supporting versions. Enabling fail-fast in appropriate environments catches dangerous queries instead of silently paginating in memory.

Check the exact property name and behavior for your Hibernate version.

### Safer Pattern: Two Steps

1. Query a page of `Order` IDs using the filter and stable order.
2. Run a second query to fetch `Order`/lines for **that page's IDs** via fetch join, batch fetching, or an appropriate projection.

Example:

```java
List<Long> ids = em.createQuery(
    "select o.id from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    Long.class
)
.setParameter("status", status)
.setFirstResult(offset)
.setMaxResults(size)
.getResultList();

if (ids.isEmpty()) {
    return List.of();
}

List<PurchaseOrder> loaded = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "where o.id in :ids",
    PurchaseOrder.class
)
.setParameter("ids", ids)
.getResultList();
```

**Note:** The second query with `IN (:ids)` **does not guarantee preserving the order of `ids`**. If the API must keep the first query's page order, either:

- Reorder `loaded` in Java by position in `ids`; or
- Add a matching `ORDER BY` in the second query if all sort fields are available and it does not break mapping.

Example of reordering by page position:

```java
Map<Long, Integer> position = new HashMap<>();

for (int i = 0; i < ids.size(); i++) {
    position.put(ids.get(i), i);
}

loaded.sort(Comparator.comparingInt(
    o -> position.get(o.getId())
));
```

This is a minimal example. In practice, consider transaction/isolation semantics: data can change between fetching IDs and loading details, even within the same transaction depending on isolation level and concurrent activity.

## 12. Why a Unique ORDER BY Is Still Not Enough When Data Mutates

Suppose each page holds three orders, ordered by `created_at DESC, id DESC`:

```text
At time T1:
  [F, E, D, C, B, A]

Page 1, OFFSET 0 LIMIT 3:
  [F, E, D]
```

Before the user opens page 2, a new order `G` arrives at the top:

```text
At time T2:
  [G, F, E, D, C, B, A]

Page 2, OFFSET 3 LIMIT 3:
  [D, C, B]
```

Order `D` **appears on both page 1 and page 2**, even though both queries have a completely deterministic total order in `ORDER BY`.

This is a crucial point:

> **Deterministic ordering eliminates ambiguity among rows with identical sort keys, but it cannot keep `OFFSET` positions fixed when the dataset mutates between queries.**

### When a Row Is Deleted

At T1:

```text
[F, E, D, C, B, A]

Page 1: [F, E, D]
```

Before T2, `E` is deleted:

```text
[F, D, C, B, A]

Page 2, OFFSET 3:
[B, A]
```

Order `C` was skipped: it shifted up to position three after `E` was deleted, while the client requested page 2 starting at offset 3 (fourth position).

### When a Sort Field Is Updated

If `updatedAt` or `priority` is used for sorting and an `Order` changes value between two pages, it can jump from behind the offset to ahead of it or vice versa. This shift also produces duplicates or skips even without `INSERT`/`DELETE`.

## 13. Three Levels of "Stability" to Distinguish

| Level | Goal | Typical measure |
|---|---|---|
| **Deterministic ordering** | Rows with identical primary sort keys are never arbitrarily swapped | `ORDER BY` plus a unique tie-breaker |
| **Consistent dataset within one read** | Data and `COUNT`/details reflect a coherent snapshot | Transaction isolation, shared read boundary, DB checks |
| **Traversing multiple pages under mutating data** | Minimize duplicates/skips when clients request subsequent pages | Keyset/cursor, snapshot/versioned results, or matching API design |

Never say "stable pagination" without specifying which level the requirement refers to. For standard CRUD screens, deterministic ordering plus offset may suffice. For multi-million-row report exports or data syncing, higher guarantees are required.

## 14. Does Transaction Isolation Keep Pages Consistent?

Transactions and isolation govern which changes from concurrent transactions are visible. Yet there is no universal rule that "opening a transaction freezes every page" across all DBMSs.

### READ COMMITTED

In many DBs running `READ COMMITTED`, each statement sees data committed prior to that statement's start. If a user fetches page 1 and page 2 in **two separate HTTP requests/transactions**, dataset drift is very likely.

### REPEATABLE READ / Snapshot Isolation

A transaction reading from a consistent snapshot can let queries **within the same transaction** observe a stable dataset per DB semantics. However:

- Isolation behavior differs across PostgreSQL, MySQL, Oracle, and SQL Server.
- Not every DB or configuration calling a level `REPEATABLE READ` provides identical anomalies/guarantees.
- Holding a transaction open across multiple HTTP requests raises connection, lock, and MVCC costs and complicates operations.
- A transaction snapshot does not span multiple requests if each request starts its own transaction.

### Solutions for Large Data Exports

For export/batch jobs needing a fixed dataset:

- Run the entire process inside a single suitable snapshot transaction if scale permits.
- Capture matching IDs at a single point in time and process against that list.
- Use a staging/snapshot table or materialized job output for long exports.
- Use keyset pagination with a time/ID cutoff and an explicit policy for updates/deletes.

**Never keep a database transaction open across minutes or multiple HTTP requests solely to stabilize offsets** without evaluating impacts on connection pools, MVCC/vacuum, timeouts, and resources.

## 15. OFFSET Pagination vs. Keyset/Cursor Pagination

Offset relies on **position**:

```sql
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 1000;
```

Keyset relies on **the last sort key of the previous page**:

```sql
WHERE
    created_at < :lastCreatedAt
    OR (
        created_at = :lastCreatedAt
        AND id < :lastId
    )
ORDER BY created_at DESC, id DESC
LIMIT 20;
```

If page 1 ends at:

```text
created_at = 2026-11-15T09:00:00Z
id = 105
```

then the next page fetches orders **after that key pair** in descending order, rather than skipping a row count.

### Why Does Keyset Reduce Shifting?

When a new record is inserted **ahead of the viewed page's key**, the keyset cursor still resumes from the previous last row. Its position is not shifted by `OFFSET` due to new rows inserted at the top.

However, keyset is not magic:

- If a sort field is updated, a record can cross the cursor boundary.
- If a record is deleted, the result set changes.
- With complex sorts and `NULL`s, keyset predicates must be constructed carefully.
- APIs cannot easily jump straight to "page 500" using only a cursor.
- Snapshot/time-window bounds may still be needed for consistent-read contracts.

### Comparison Table

| Criterion | Offset pagination | Keyset/cursor pagination |
|---|---|---|
| Jumping directly to page N | Convenient | Unnatural; requires cursor/anchor |
| `page/size` API | Simple | Typically uses `cursor/size` |
| New records inserted at top of list | Prone to duplicates/skips | Largely unaffected if sort key is suitable |
| Very deep offsets | Database typically walks through many rows | Can seek efficiently via index |
| Arbitrary sorting | Easy to express | Must encode all sort keys in cursor |
| Consistency when sort keys mutate | Not solved automatically | Also not solved in all cases |
| Displaying total pages | Easy to pair with `COUNT` | Usually lacks total pages by default |

This lesson focuses on offset pagination; keyset is introduced as the alternative when **deep pages, frequent mutations, or sequential scanning** become key requirements.

## 16. Deep OFFSET: Performance Limits on Very Deep Pages

Offset pagination is simple, but cost typically grows with offset depth. For:

```sql
SELECT id, order_number, created_at
FROM purchase_orders
WHERE status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 200000;
```

the database usually still must locate, sort, or traverse many matching records before discarding the first 200,000 rows. Indexes help, yet large `OFFSET`s can still scan through many entries.

### Exact Cost Cannot Be Inferred from Syntax Alone

Performance depends on:

- Filter selectivity.
- Indexes matching filters and sorting.
- Row count, row width, and cache residency.
- Join cardinality.
- Optimizer and execution plan.
- How the dialect translates pagination.
- Dead/updated tuples and DB statistics.

A good index makes small offsets fast, but does not turn huge offsets into `O(1)` operations on every database.

### Practical Rules

- Short lists and standard admin screens: `OFFSET` is a reasonable choice.
- Exports/batches scanning millions of rows: consider keyset or properly bounded streaming.
- Infinite-scroll feeds: cursors usually fit better than jump-to-page.
- Arbitrary numbered page jumps: offset has the advantage, provided page depth is capped and cost is evaluated.

## 17. Indexes Matching WHERE and ORDER BY

For a common query:

```sql
SELECT id, order_number, status, created_at
FROM purchase_orders
WHERE status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

Illustrative PostgreSQL index:

```sql
CREATE INDEX ix_orders_status_time_id
ON purchase_orders (status, created_at DESC, id DESC);
```

Idea:

- `status` supports the equality filter.
- `created_at DESC, id DESC` supports ordering.
- The database can follow index order without sorting the entire result set in certain execution plans.

### Indexes Do Not Guarantee the Optimizer Uses Them

The database may choose another scan or sort when:

- The `status` predicate has low selectivity.
- The query returns a large fraction of the table.
- The index does not cover needed columns.
- Statistics are stale or skewed.
- `JOIN`s or functions wrap sort keys.
- Actual data distribution differs across parameter values.

Use `EXPLAIN`/`EXPLAIN ANALYZE` on your target DB to verify.

### Sorting Across Multiple Different Criteria

If an API allows sorting by both `totalAmount ASC` and `createdAt DESC`, a single index does not necessarily serve both well. Choose indexes based on workload and common sort paths; do not index every arbitrary permutation, as indexes increase write and storage costs.

## 18. COUNT Query and Page Data Are Two Different Queries

An API returning a `Page` typically needs:

```json
{
  "items": [ /* orders on the current page */ ],
  "pageIndex": 2,
  "pageSize": 20,
  "totalElements": 1538,
  "totalPages": 77
}
```

Page query:

```hql
select o
from PurchaseOrder o
where o.status = :status
order by o.createdAt desc, o.id desc
```

Count query:

```hql
select count(o)
from PurchaseOrder o
where o.status = :status
```

HQL `COUNT` only needs the filter predicates; **it does not need `ORDER BY`**. The count query also does not need to fetch associations just to hydrate entities.

### Never Compute total Using items.size()

If page 2 returns 20 orders, `items.size() = 20` does not mean the total is 20. If the last page returns fewer than `pageSize`, you might infer there is no next page, yet you still lack the exact total across the whole dataset without counting.

### totalPages Formula

Given `totalElements >= 0` and `pageSize > 0`:

\[
\text{totalPages}=
\left\lceil\frac{\text{totalElements}}{\text{pageSize}}\right\rceil
\]

For example, 1,538 records with page size 20:

\[
\lceil 1538/20 \rceil = 77\text{ pages}
\]

Do not compute `totalElements + pageSize - 1` using integers without checking for overflow. With `long`:

```java
long totalPages =
    totalElements / pageSize +
    (totalElements % pageSize == 0 ? 0 : 1);
```

When `totalElements = 0`, the rule is typically `totalPages = 0` in many APIs, though some UIs expect one empty page; define this in the contract.

## 19. COUNT and Data Queries Can Diverge Even in the Same Request

Suppose a service executes:

1. `COUNT(*)` query returns 100.
2. Another transaction inserts three orders.
3. Data page query sees 103 matching orders.

The response reports `totalElements = 100` while page data reflects a different set. Under `READ COMMITTED`, this is valid per database semantics.

### Must Total Always Be 100% Exact?

Not every use case requires it:

- Admin tables can often tolerate slight count drift.
- Activity feeds may only need `hasNext`, not a total.
- Financial reports may require a consistent snapshot.

When count and page must match the same snapshot, choose the transaction/isolation strategy matching your DB and implementation. **Simply annotating `@Transactional(readOnly = true)` does not create a repeatable snapshot on every database.**

### COUNT Is Often Expensive on Large Datasets

`COUNT(*)` across multiple joins/filters can consume substantial I/O and CPU. For infinite scroll, consider returning a `Slice` or `hasNext` rather than counting on every request.

## 20. Fetching size + 1 to Determine hasNext

When you only need to know whether another page follows, fetch one extra row:

```java
int requestedSize = 20;

List<PurchaseOrder> fetched = em.createQuery(
    "select o from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setParameter("status", status)
.setFirstResult(offset)
.setMaxResults(requestedSize + 1)
.getResultList();

boolean hasNext = fetched.size() > requestedSize;

List<PurchaseOrder> visible = hasNext
    ? new ArrayList<>(fetched.subList(0, requestedSize))
    : fetched;
```

This illustrates building a **slice**:

- If 21 rows arrive, display 20 and report a next page exists.
- If at most 20 rows arrive, no next page exists **as of query time**.
- No `COUNT(*)` is executed on each request.

Validate `requestedSize + 1` to avoid overflow and only use this when page size is bounded. Also note `hasNext` can change if rows are added or deleted afterward.

### Slice vs. Page

| Response shape | Needs COUNT? | Result fields |
|---|---|---|
| `Page` | Usually yes | Items, page, size, `totalElements`, `totalPages` |
| `Slice` | Not required | Items, page/cursor, size, `hasNext` |
| Plain `List` | No | Items |

Choose the response shape based on the UI contract rather than assuming every list needs `totalPages`.

## 21. Querying a Page of DTOs Instead of Hydrating Entity Graphs

If a page only displays order number, status, and total amount, there is no need to return full `PurchaseOrder` entities.

DTO:

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant createdAt
) {}
```

HQL constructor projection:

```java
List<OrderSummary> items = em.createQuery(
    "select new com.example.orders.OrderSummary(" +
    "o.id, o.orderNumber, o.status, " +
    "o.totalAmount, o.createdAt) " +
    "from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    OrderSummary.class
)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
```

Benefits:

- Selects only the fields needed for the page.
- Reduces hydration and managed entities in the Persistence Context.
- Prevents accidentally serializing lazy proxies/collections.
- Eliminates N+1 risk from the UI touching association fields.
- Decouples the API contract from schema and entity lifecycles.

If the DTO needs customer name, you can join the to-one association:

```hql
select new com.example.orders.OrderWithCustomerRow(
    o.id, o.orderNumber, c.name, o.totalAmount
)
from PurchaseOrder o
join o.customer c
where o.status = :status
order by o.createdAt desc, o.id desc
```

A to-one join normally does not multiply root rows when each `Order` has one `Customer`. If the association is optional, consider `LEFT JOIN`.

## 22. Criteria API: Paginating with Root and Order

The Criteria API works well when an API has many optional filters.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

Predicate byStatus = cb.equal(
    order.get("status"),
    OrderStatus.PAID
);

cq.select(order);
cq.where(byStatus);
cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);

List<PurchaseOrder> page = em.createQuery(cq)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

Here `jakarta.persistence.criteria.Order` is the sort expression produced by `cb.desc(...)`, not the business entity.

### Dynamic Sorting While Preserving the Tie-Breaker

Suppose the API takes a sort-field enum:

```java
public enum OrderSortField {
    CREATED_AT,
    TOTAL_AMOUNT,
    ORDER_NUMBER
}
```

Builder method:

```java
private jakarta.persistence.criteria.Order buildPrimarySort(
        CriteriaBuilder cb,
        Root<PurchaseOrder> root,
        OrderSortField sortField,
        boolean descending) {

    Expression<?> expression = switch (sortField) {
        case CREATED_AT -> root.get("createdAt");
        case TOTAL_AMOUNT -> root.get("totalAmount");
        case ORDER_NUMBER -> root.get("orderNumber");
    };

    return descending
        ? cb.desc(expression)
        : cb.asc(expression);
}
```

Then:

```java
cq.orderBy(
    buildPrimarySort(cb, order, sortField, descending),
    cb.desc(order.get("id"))
);
```

The tie-breaker is appended in **every** sort mode. Make sure the ID sort direction has a clear contract: for instance, ascending total amount with descending ID is valid if defined as such.

Never pass an arbitrary attribute string straight from a client to `root.get(userInput)`. Use an allow-list of fields to avoid exposing internal properties or causing query errors.

## 23. Criteria COUNT Queries Must Have Their Own Root

Data query:

```java
CriteriaQuery<PurchaseOrder> dataQuery =
    cb.createQuery(PurchaseOrder.class);
Root<PurchaseOrder> dataRoot =
    dataQuery.from(PurchaseOrder.class);
```

Count query:

```java
CriteriaQuery<Long> countQuery =
    cb.createQuery(Long.class);
Root<PurchaseOrder> countRoot =
    countQuery.from(PurchaseOrder.class);

countQuery.select(cb.count(countRoot));
countQuery.where(cb.equal(
    countRoot.get("status"),
    OrderStatus.PAID
));

long total = em.createQuery(countQuery)
    .getSingleResult();
```

Never attach a `Predicate` built against `dataRoot` directly onto `countQuery` with a different root. Query trees have separate roots and paths; rebuild predicates via a helper accepting the target root.

### When Joining To-Many Associations

If the count query joins `OrderLine`:

```java
countQuery.select(
    cb.countDistinct(countRoot.get("id"))
);
```

to count unique `Order`s rather than joined rows; alternatively use `EXISTS` so root row counts do not multiply.

Count queries normally do not need `orderBy`, `fetch`, or complex DTO projections.

## 24. Spring Data JPA: PageRequest and Sort

When using Spring Data JPA, paginate via `Pageable`/`PageRequest`:

```java
Pageable pageable = PageRequest.of(
    2,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<PurchaseOrder> page =
    orderRepository.findByStatus(OrderStatus.PAID, pageable);
```

`PageRequest.of(2, 20, ...)` uses a **0-based page index**: this is the third page, offset 40.

Repository:

```java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByStatus(
        OrderStatus status,
        Pageable pageable
    );
}
```

### Page and Slice in Spring Data

- `Page<T>` typically provides `getTotalElements()`, `getTotalPages()`, and page metadata; it may require a count query.
- `Slice<T>` focuses on `hasNext()`, without requiring a total record count.
- `List<T>` with `Pageable` can return just content without metadata, depending on the repository method.

### Do Not Omit a Default Sort

`PageRequest.of(page, size)` lacks stable ordering unless the repository query declares a suitable `ORDER BY`. Pass a `Sort` with a tie-breaker or a fixed query `ORDER BY`, and avoid combining conflicting sort mechanisms.

When using Spring Data custom queries with projections or to-many joins, verify that the count query is accurate, pagination executes in the database, and roots are not multiplied.

## 25. Sorting by Nullable Fields: NULL Placement Must Be Explicit

Suppose a screen sorts by estimated delivery date:

```text
estimated_delivery_at: nullable
```

Query:

```sql
ORDER BY estimated_delivery_at ASC, id ASC
```

Where `NULL` appears under `ASC`/`DESC` can **differ across databases** or configurations. If the business rule says "orders without an estimated date always appear last", express it explicitly:

```sql
ORDER BY
    CASE WHEN estimated_delivery_at IS NULL THEN 1 ELSE 0 END ASC,
    estimated_delivery_at ASC,
    id ASC;
```

Or use `NULLS FIRST`/`NULLS LAST` when supported by your HQL/dialect version.

### Why Still Append id?

Multiple orders can share the same estimated delivery date, and many rows may share `NULL`. `id` provides the final tie-breaker.

### Performance Trade-Off

`CASE WHEN ...` inside `ORDER BY` can prevent normal indexes from satisfying the sort directly. If sorting by a nullable column is a primary workload, consider an expression index or an appropriate schema/read model on the target database.

## 26. Collation, Text Sorting, and Stable Ordering

Sorting by customer name:

```sql
ORDER BY lower(customer_name) ASC, id ASC
```

`lower(customer_name)` can tie across multiple customers. Moreover, text comparison depends on:

- Database and column collations.
- Unicode normalization.
- Case and diacritic rules.
- DB or collation implementation upgrades.

Appending the ID ensures rows tied under the collation stay deterministically ordered. Still, if **the collation or business sort rules change** across queries or deployments, order can change.

For long-term API stability, define text sorting rules explicitly and test against the real database, especially with multilingual data.

## 27. Sorting by Associations Requires Attention to Cardinality

For example, sorting `Order` by `Customer` name:

```hql
select o
from PurchaseOrder o
join o.customer c
where o.status = :status
order by c.name asc, o.id asc
```

When each `Order` has at most one `Customer`, this sort works deterministically with tie-breaker `o.id`.

However, sorting by a field on a to-many collection:

```hql
select o
from PurchaseOrder o
join o.lines l
order by l.sku, o.id
```

does not define **one** unique sort key per `Order` when an order has multiple lines. Each `Order` can produce multiple SQL rows and appear in multiple positions.

Define an explicit aggregate instead:

- `MIN(line.sku)` to sort by lowest SKU.
- `MAX(line.quantity)` to sort by largest line quantity.
- Total amount or line count via subquery/aggregate.

Only after grouping/selecting roots cleanly should you append ID as a tie-breaker. Adding `id` to `ORDER BY` does not fix a query that multiplies rows.

## 28. Page Transaction and Fetch Plan Must Be Designed Together

A listing use case might need:

```text
Page<Orders>
  ├── orderNumber
  ├── status
  ├── createdAt
  ├── customerName
  └── lineCount
```

You do not need to hydrate the entire `OrderLine` collection just to get `lineCount`. A DTO query with a join, aggregate, or subquery count is much cleaner.

In Hibernate:

- To-one joins are simple and rarely multiply roots.
- To-many joins require checking cardinality.
- Collection fetch joins + pagination can trigger in-memory pagination.
- Batch fetching helps load associations for the orders on a page when details are needed.
- `EntityGraph` expresses which associations to fetch, though it does not solve pagination/fetch-join issues on its own.

**Fetch plans and pagination are not independent decisions.** A fetch plan that multiplies rows alters `LIMIT`/`OFFSET` behavior and page correctness.

## 29. Designing the API Response for Offset Pagination

A common response shape:

```java
public record PageResponse<T>(
    List<T> items,
    int pageIndex,
    int pageSize,
    long totalElements,
    long totalPages,
    boolean hasNext
) {}
```

Or a `SliceResponse` without totals:

```java
public record SliceResponse<T>(
    List<T> items,
    int pageIndex,
    int pageSize,
    boolean hasNext
) {}
```

### Contract Decisions to Document Clearly

- Is `pageIndex` 0-based or 1-based?
- Default and maximum `pageSize`?
- Default sort, with or without ID tie-breaker?
- Are multi-field sorts allowed?
- Do nullable fields sort `NULL`s first or last?
- Is total guaranteed to match the same snapshot as `items`?
- If data mutates between requests, does the API tolerate duplicates/skips or require cursors?
- Past the last page: return an empty page or an error?

Not every API must make identical choices, but **each API must be consistent and documented**.

## 30. Do Not Treat Huge Page Numbers as Free

Suppose:

```text
GET /orders?page=100000&size=100
```

The offset is 10 million rows. Even if the database can execute it, this request can:

- Consume heavy CPU/I/O.
- Contend for resources with normal traffic.
- Time out.
- Re-run expensive counts and sorts.
- Open a vector for resource-exhaustion abuse.

APIs should enforce sensible bounds on `size` and optionally cap large `page`/offset values. When users need exports or full dataset browsing, offer:

- Dedicated export APIs/jobs.
- Cursor/keyset pagination.
- Filters to narrow the dataset.
- Suitable read models and indexes.

Never raise timeouts indefinitely to compensate for overly deep offsets.

## 31. Simple Keyset with `(createdAt, id)`

Even though offset is this lesson's focus, knowing the alternative improves design decisions.

With order:

```sql
ORDER BY created_at DESC, id DESC
```

Suppose the current page ends at `(lastCreatedAt, lastId)`. Next page:

```hql
select o
from PurchaseOrder o
where o.status = :status
  and (
      o.createdAt < :lastCreatedAt
      or (
          o.createdAt = :lastCreatedAt
          and o.id < :lastId
      )
  )
order by o.createdAt desc, o.id desc
```

Then:

```java
List<PurchaseOrder> next = em.createQuery(hql,
    PurchaseOrder.class)
.setParameter("status", status)
.setParameter("lastCreatedAt", lastCreatedAt)
.setParameter("lastId", lastId)
.setMaxResults(pageSize)
.getResultList();
```

There is no `setFirstResult(offset)` because the cursor locates the position via sort keys.

### Tie-Breakers Matter Equally for Keyset

Using only `createdAt` can skip or duplicate orders sharing the boundary row's timestamp. Include **all keys forming the total order** in both the cursor and continuation predicate.

When mixing `ASC` and `DESC`, build the predicate per lexicographic rules. Do not blindly reuse the `<` condition from an all-`DESC` example for `ASC` columns.

## 32. Spring Data and Count Fetching: Avoid Misunderstanding Page

A method:

```java
Page<PurchaseOrder> findByStatus(
    OrderStatus status,
    Pageable pageable
);
```

typically represents a data query plus a potential count query. However:

- Spring Data may optimize away the count in certain situations depending on implementation.
- Explicit `countQuery` may be needed for complex custom JPQL queries.
- `DISTINCT`/fetch joins/grouping require reviewing count semantics.
- `EntityGraph`/fetch strategies still affect data-query performance.

Do not assume every `Page` call always executes **exactly two** SQL queries; inspect logging/statistics for your Spring Data JPA version and specific queries.

If only `hasNext` is needed, consider `Slice`. If total is business-critical, design an accurate count query and specify consistency needs.

## 33. SQL Logs and Query Plans: Verifying Database-Level Pagination

In Spring Boot with Hibernate ORM 6, you can enable logging:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Depending on version and logger setup, parameter-binding logger names can vary. Enable detailed logging only when needed in controlled environments, as bound values can contain sensitive data.

### What to Look For

For an HQL query with:

```java
query.setFirstResult(40);
query.setMaxResults(20);
```

the SQL should reflect dialect limits, such as:

```sql
SELECT ...
FROM purchase_orders o
WHERE o.status = ?
ORDER BY o.created_at DESC, o.id DESC
OFFSET ? ROWS FETCH NEXT ? ROWS ONLY;
```

This is an illustrative shape; a DB may use `LIMIT/OFFSET` or another syntax.

### What If LIMIT/OFFSET Is Missing from SQL?

Check:

1. Does the query have a collection fetch join?
2. Is Hibernate logging an in-memory pagination warning?
3. Is there a custom result transformer, `distinct`, or dialect issue?
4. Are you looking at the exact SQL statement for that request?
5. Was native pagination written directly and handled differently?

Never judge solely by checking that the returned list has 20 elements; it may have loaded far more and sliced in memory.

### EXPLAIN

Measure:

- Index scan vs. sequential/table scan?
- Is there a large sort?
- How many rows must the database walk through to reach a deep page?
- Does join cardinality multiply rows?
- How does `OFFSET 0` compare to `OFFSET 100000`?
- Is the count query slower than the page query?

`EXPLAIN ANALYZE` executes the SQL for real, so use caution with DML and production environments.

## 34. Testing Stable Ordering with Tied Sort Keys

Do not seed only rows with distinct timestamps; doing so hides missing tie-breakers.

Create 12 orders:

```text
createdAt = 2026-11-15T09:00:00Z for all 12 orders
id = 101..112
status = PAID
```

Query:

```hql
select o.id
from PurchaseOrder o
where o.status = :status
order by o.createdAt desc, o.id desc
```

With `pageSize = 5`, expected results:

| Page | IDs |
|---|---|
| 0 | 112, 111, 110, 109, 108 |
| 1 | 107, 106, 105, 104, 103 |
| 2 | 102, 101 |

### Test Assertions

- Each ID appears on at most one page when data is static.
- Concatenating all pages yields all 12 IDs.
- Order matches `createdAt DESC, id DESC`.
- Last page has 2 results.
- Page 3 is empty.

Without `id DESC`, the database has no obligation to keep a stable order across 12 rows sharing a timestamp. Passing by coincidence on one DB does not prove the query is correct.

## 35. Testing INSERT Between Two Page Reads

Scenario with `pageSize = 3`:

1. Seed IDs A–F whose timestamps/IDs order as `[F,E,D,C,B,A]`.
2. Query page 0, record `[F,E,D]`.
3. In another transaction, insert `G` ordered ahead of `F`.
4. Query page 1 with `offset = 3`.
5. Observe `[D,C,B]` and note `D` is duplicated.

### Purpose of This Exercise

Not to "fix" offset to stay immune in all cases, but to **demonstrate its limitation under concurrent inserts** and decide:

- Does the UI tolerate a shifting list?
- Should the user prefer seeing newly added items on refresh?
- Should we switch to a cursor?
- Should reports use a snapshot?

Next, implement keyset pagination on `(createdAt, id)` and repeat the scenario. Compare continuation behavior between the two APIs.

## 36. Testing DELETE and Sort-Key UPDATE Between Pages

### DELETE

1. Seed `[F,E,D,C,B,A]`.
2. Read page 1 `[F,E,D]`.
3. Delete `E` in another transaction.
4. Read page 2 with `OFFSET 3`, receiving `[B,A]`.
5. Note `C` was skipped.

### UPDATE Sort Key

1. Seed orders sorted by `updatedAt DESC, id DESC`.
2. Read page 1.
3. Update `updatedAt` on an order from a later page so it moves to the front.
4. Read page 2.
5. Check for duplicates/skips.

### Conclusion

A unique tie-breaker guarantees rows are unambiguously ordered **within each query against a given snapshot**. It does not keep rows at fixed offsets when contents or sort keys change.

## 37. Multi-Tenant Systems: Pagination Must Keep Authorization Filters

If the table has `tenant_id`:

```sql
SELECT id, order_number
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :size OFFSET :offset;
```

The count query must share the **exact same tenant/security boundary**:

```sql
SELECT COUNT(*)
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND status = :status;
```

If the data query filters by tenant while the count query omits tenant, `totalElements` will both be wrong and leak another tenant's data volume.

### Never Trust Client Sort/Filter Inputs as Access Control

`tenantId` must come from a trusted authenticated context rather than directly using arbitrary query params to widen scope. Authorization predicates are mandatory, never optional conditions in a query builder.

With soft deletes, `deletedAt IS NULL` or the corresponding restriction must also match across data and count queries and be tested against the mapping/dialect.

## 38. Pagination with DISTINCT, GROUP BY, and Aggregates

Suppose a list returns **customers** and their total order counts:

```hql
select c.id, c.name, count(o)
from Customer c
left join c.orders o
group by c.id, c.name
order by count(o) desc, c.id asc
```

Here each result row is **one Customer group**, not an `Order`. Offset/limit paginates **the groups** after `GROUP BY`.

### Tie-Breakers Are Still Needed

Multiple customers can have the same order count, so `ORDER BY count(o) DESC` alone is insufficient. Append `c.id` to distinguish tied groups.

### Counting Total Groups Differs from Counting Source Rows

To compute `totalElements` for a page of **Customer groups**, you cannot use `COUNT(o)` and treat it as the customer count. You must count **the number of groups** matching `WHERE` and `HAVING` in the data query. For complex aggregates, the count query may need `count(distinct customerId)` or a subquery/derived table depending on HQL/native support.

Never copy `count(o)` into `Page` metadata without confirming **what kind of record represents one page element**.

## 39. Can Stable Paginated Queries Sort by updatedAt?

Yes, technically:

```hql
order by o.updatedAt desc, o.id desc
```

This order is **deterministic** for a fixed snapshot. However, `updatedAt` is mutable: updating an `Order` jumps it to the top of the list.

If a screen aims to show "recently updated activity", that behavior may be desired. If an export must visit each `Order` exactly once, sorting by a mutable key is risky.

### An Option for Batch Processing

Sort ascending by an immutable key:

```hql
order by o.id asc
```

Combined with ID-based keyset pagination:

```hql
where o.id > :lastId
order by o.id asc
```

However, sorting by ID does not guarantee reflecting **commit order** across transactions; generated IDs may be allocated before commit and rows can become visible out of order. For data synchronization needing strict completeness, use change tracking/CDC or dedicated snapshots rather than relying solely on IDs.

## 40. Common Mistakes When Building Pagination

### Mistake 1: Missing ORDER BY

Page results can be non-deterministic. Always sort by a meaningful key plus a tie-breaker.

### Mistake 2: ORDER BY createdAt Alone

Tied timestamps let rows swap across pages. Append a unique ID or composite key at the end.

### Mistake 3: Assuming Tie-Breakers Prevent All Duplicates/Skips

`INSERT`/`DELETE`/`UPDATE` between queries still shift offset positions. For steadier multi-request traversal, consider cursors or snapshots.

### Mistake 4: Confusing pageNumber with Offset

`setFirstResult(3)` skips 3 rows; it does not jump to page 3. Offset is `pageIndex * pageSize`.

### Mistake 5: Passing 1-Based Page Directly into 0-Based PageRequest

`PageRequest.of(1, 20)` is the second page. Convert explicitly and document the API contract.

### Mistake 6: Not Validating pageSize or Offset Overflow

Clients may request huge sizes or deep pages. Cap size/page and use overflow-safe arithmetic.

### Mistake 7: Collection Fetch Join While Paginating Roots

SQL multiplies rows and Hibernate may paginate in memory. Split into an ID query and a collection-fetch query.

### Mistake 8: To-Many Join Multiplying Roots

Paginating raw joined rows can yield fewer entities than expected. Use `EXISTS`, appropriate `distinct`, or two-phase loading.

### Mistake 9: Count Query Missing Filters

`totalElements` becomes wrong and may leak tenant counts. Share filter/security logic using separate Criteria roots/predicates.

### Mistake 10: Passing Raw Client Column Names to Dynamic Sort

Can expose internal fields or break queries. Use an allow-list of permitted properties.

### Mistake 11: Not Defining NULL Ordering

Sorting nullable columns varies across DBs. Specify `NULLS FIRST`/`LAST` or a `CASE` expression.

### Mistake 12: Assuming Large OFFSET Is Fast Because an Index Exists

Indexes help, yet the DB may still walk through many rows to reach a deep page. Check `EXPLAIN` and latency.

### Mistake 13: Relying on IN-List Order in the Second Query

`WHERE id IN (:ids)` does not preserve input ID order. Reorder in Java by the selected page IDs or use an explicit `ORDER BY`.

### Mistake 14: Counting on Every Request When UI Only Needs hasNext

Complex counts can be costly. Use `size + 1`/`Slice` when it satisfies the contract.

### Mistake 15: Testing Only with Unique Sort Keys

Fails to catch missing tie-breakers. Seed multiple rows with identical timestamps/amounts/names in integration tests.

## 41. Example Repository Returning PageResponse

DTOs:

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant createdAt
) {}

public record PageResponse<T>(
    List<T> items,
    int pageIndex,
    int pageSize,
    long totalElements,
    long totalPages,
    boolean hasNext
) {}
```

Repository:

```java
@Repository
public class OrderPageRepository {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public PageResponse<OrderSummary> findPaidOrders(
            int pageIndex,
            int pageSize) {

        if (pageIndex < 0) {
            throw new IllegalArgumentException("Invalid pageIndex");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid pageSize");
        }

        final int offset;
        try {
            offset = Math.multiplyExact(pageIndex, pageSize);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                "Page offset is too large", ex
            );
        }

        List<OrderSummary> items = em.createQuery(
            "select new com.example.orders.OrderSummary(" +
            "o.id, o.orderNumber, o.status, " +
            "o.totalAmount, o.createdAt) " +
            "from PurchaseOrder o " +
            "where o.status = :status " +
            "order by o.createdAt desc, o.id desc",
            OrderSummary.class
        )
        .setParameter("status", OrderStatus.PAID)
        .setFirstResult(offset)
        .setMaxResults(pageSize)
        .getResultList();

        long total = em.createQuery(
            "select count(o) from PurchaseOrder o " +
            "where o.status = :status",
            Long.class
        )
        .setParameter("status", OrderStatus.PAID)
        .getSingleResult();

        long totalPages =
            total / pageSize + (total % pageSize == 0 ? 0 : 1);

        boolean hasNext =
            (long) pageIndex + 1 < totalPages;

        return new PageResponse<>(
            items,
            pageIndex,
            pageSize,
            total,
            totalPages,
            hasNext
        );
    }
}
```

### Design Analysis

- `OrderSummary` is a projection: avoids hydrating the full entity graph.
- HQL has deterministic ordering: `createdAt DESC, id DESC`.
- Offset calculation checks for overflow.
- Page size is bounded.
- Count query shares the `status` predicate without sorting or fetch joins.
- `totalPages` uses integer division plus remainder.
- `hasNext` derives from `COUNT` metadata; if data mutates between the two queries, metadata may reflect slightly different snapshots.

**This code is a focused pagination example**, omitting tenant filters, access control, other statuses, cursors, exception translation, and database-specific transaction isolation choices. Add those rules per your real system requirements.

## 42. When to Keep OFFSET vs. When to Switch

### Keep OFFSET When

- The UI displays page numbers and allows jumping directly to page N.
- The dataset is moderate or users mostly view early pages.
- Users accept data mutating between requests.
- `ORDER BY` establishes a total order.
- Indexes and query plans meet latency goals.
- `totalElements`/`totalPages` provide real business value.

### Consider Keyset/Cursor When

- Datasets are very large and users browse sequentially.
- Deep pages become slow.
- Infinite-scroll feeds do not need random page jumps.
- New records are frequently inserted at the top of the list.
- You want fewer duplicates/skips from shifting offsets.
- Sort keys form a clean, stable cursor aligned with business needs.

### Consider Snapshots / Dedicated Batch Jobs When

- The job must export all records exactly once from a fixed set.
- Cross-page consistency matters more than seeing brand-new writes.
- Long-running workflows require checkpoints and restarts.
- Record volume is too large for a single request or transaction.

Do not try to turn a simple `Page` API into a strong data-synchronization protocol if it was never designed for that goal.

## 43. Practice Exercise 1: First, Middle, and Last Pages

Create 53 orders with `status = PAID` and populated sort fields.

Requirements:

1. Paginate with `pageSize = 10`.
2. Verify `pageIndex = 0` returns the first 10 orders.
3. `pageIndex = 2` returns the 10 orders at positions 21–30.
4. `pageIndex = 5` returns the last 3 orders.
5. `pageIndex = 6` returns an empty list.
6. The count query returns 53 and `totalPages = 6`.
7. Test 1-based API conversion if the UI uses 1-based page numbers.

Never assume `OFFSET 20` returns IDs 21 through 30: IDs need not be contiguous.

## 44. Practice Exercise 2: Data Sharing the Same Timestamp

Seed:

```text
Order 101..120
All with createdAt = 2026-11-15T09:00:00Z
status = PAID
```

Compare:

```hql
order by o.createdAt desc
```

against:

```hql
order by o.createdAt desc, o.id desc
```

Read four pages of 5 orders each.

### Expected Outcome

The query with the ID tie-breaker must return sequentially:

```text
Page 0: 120 119 118 117 116
Page 1: 115 114 113 112 111
Page 2: 110 109 108 107 106
Page 3: 105 104 103 102 101
```

The query without the ID tie-breaker offers no contract guaranteeing that outcome, even if a few test runs happen to look right.

## 45. Practice Exercise 3: Impact of Concurrent Inserts

1. Query page 1 ordered by `createdAt DESC, id DESC`.
2. Insert several new orders with timestamps newer than all existing ones.
3. Query page 2 using offset.
4. Observe duplicates/skips relative to page 1.
5. Implement a cursor based on `(createdAt, id)`.
6. Explain why the cursor mitigates shifting when inserts occur ahead of it.

Distinguish clearly between deterministic `ORDER BY` and consistent reads across multiple HTTP requests.

## 46. Practice Exercise 4: Paginating with OrderLine

Create:

```text
Order 1: 5 lines
Order 2: 2 lines
Order 3: 0 lines
Order 4: 10 lines
```

Steps:

1. Write a `JOIN FETCH lines` query with `setMaxResults(2)`.
2. Inspect the SQL, warnings, and rows read.
3. Switch to querying a page of IDs first, then loading lines for those IDs.
4. Reorder the second query's results to match the first page's ID list.
5. If only line count is needed, write a projection/aggregate instead of fetching the whole collection.

If fail-fast for pagination over collection fetch is enabled, verify tests catch the invalid query.

## 47. Practice Exercise 5: COUNT, Slice, and Deep OFFSET

With a sufficiently large table:

1. Create a matching index `(status, created_at DESC, id DESC)`.
2. Measure page 1, page 100, and page 10,000 using offset.
3. Measure `COUNT` with the same filter.
4. Try fetching `size + 1` to compute `hasNext`.
5. Try keyset pagination on `(createdAt, id)`.
6. Compare `EXPLAIN`, buffer reads, and latency.
7. Explain which problems require `totalPages` and which do not.

Do not compare only SQL statement counts; measure actual database work.

## 48. Self-Check Questions

1. Does `OFFSET 40 LIMIT 20` mean IDs 41 to 60 or result positions 41 to 60?
2. Why can a query without `ORDER BY` return different page results?
3. Why is `ORDER BY createdAt DESC` often not stable enough?
4. What problem does appending `id DESC` solve?
5. Why can't a unique tie-breaker prevent duplicates/skips from `INSERT`s between pages?
6. Does `setFirstResult(20)` mean page 20 or skipping 20 results?
7. Under 0-based indexing, which page is `PageRequest.of(1, 20)`?
8. Why is `Math.multiplyExact` helpful when calculating offset?
9. When joining a collection, why can SQL row count exceed the number of `Order`s?
10. Why can `JOIN FETCH` on a collection cause Hibernate to paginate in memory?
11. Why doesn't a second query `WHERE id IN (:ids)` guarantee ID order?
12. When should you use `COUNT` vs. `size + 1`/`Slice`?
13. Why must the `COUNT` query include the same tenant and soft-delete filters?
14. Does `READ COMMITTED` guarantee two HTTP requests observe the same snapshot?
15. How does keyset differ from offset in determining continuation position?
16. Why can deep offset be slow even with an index?
17. What must be specified for nullable sort fields?
18. When sorting by a field on a to-many collection, what is the cardinality issue?
19. Is a query sorted by `updatedAt` stable under concurrent updates?
20. When should exports use snapshots/batches instead of standard API pages?

**Hints:** (1) positions, not IDs; (2) SQL guarantees no default order; (3) timestamps can tie; (4) total order; (5) offset positions shift; (6) skip 20 results; (7) second page; (8) catches overflow; (9) one Order has many lines; (10) LIMIT on joined rows can cut collections/roots; (11) `IN` does not preserve order; (12) when total is needed vs. only `hasNext`; (13) correctness and security; (14) no; (15) by last sort key; (16) must traverse many rows; (17) null ordering; (18) multiple sort keys per root; (19) not across multiple snapshots; (20) when traversing a fixed dataset.

## 49. Key Principles to Remember

1. **OFFSET pagination retrieves a positional window within sorted results.** `offset = pageIndex × pageSize` with 0-based `pageIndex`.
2. **Always include an explicit `ORDER BY`.** Never trust physical order, implicit ID order, or a single run that "looked right".
3. **Add a unique tie-breaker for a total order.** `createdAt DESC, id DESC` is a convenient pattern when ID is unique.
4. **Deterministic ordering does not equal an immutable snapshot.** `INSERT`/`DELETE`/`UPDATE` between requests can still cause duplicates or skips.
5. **HQL/Criteria use `setFirstResult` and `setMaxResults` cleanly.** Check for offset overflow and cap page sizes.
6. **Evaluate to-many JOINs and collection fetch joins before paginating.** Row multiplication can distort root counts or force in-memory pagination.
7. **Count queries are a separate concern.** Keep the same filters, drop sorting/fetching, and count the exact unit of page items.
8. **DTO projections and `Slice` reduce overhead.** Not every screen needs full entity graphs or exact `COUNT` totals.
9. **Deep offset cost grows with the rows traversed.** Inspect indexes and query plans, and switch to keyset/cursor when warranted.
10. **Nullable, text, and mutable sort fields need explicit rules.** Null ordering, collation, and sort-key mutations all impact paging behavior.
11. **Data and `COUNT` queries must share tenant/security scoping.** Pagination must never bypass access boundaries.
12. **Test with tied sort keys and concurrency.** Testing only first and last pages is insufficient to catch subtle bugs.

When designing a paginated Hibernate list, start with **"What is one page element?"**, then define filters, a total-order `ORDER BY`, page size, count cost, and fetch plan. If users need to traverse a continuously mutating dataset, consider cursors or snapshots rather than merely appending `id` to `ORDER BY` and assuming every problem is solved.

### Official References

- [Hibernate ORM Query Language — Limits and offsets](https://docs.jboss.org/hibernate/orm/current/querylanguage/html_single/Hibernate_Query_Language.html)
- [Hibernate ORM User Guide — Query API](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#hql)
- [Hibernate ORM User Guide — Fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM User Guide — Batch fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching-batch)
- [Jakarta Persistence API — Query](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/Query)
- [Jakarta Persistence API — TypedQuery](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/TypedQuery)
- [Spring Data Commons — Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)
- [Spring Data JPA — Paging and Sorting](https://docs.spring.io/spring-data/jpa/reference/repositories/query-methods-details.html)
- [PostgreSQL documentation — LIMIT and OFFSET](https://www.postgresql.org/docs/current/queries-limit.html)
- [PostgreSQL documentation — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html)
