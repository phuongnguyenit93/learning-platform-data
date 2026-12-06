# Managing Large Child Collections Without Loading Everything into Memory

In JPA-based systems, one-to-many (`@OneToMany`) relationships model a parent entity owning or linking to many child entities: `PurchaseOrder` has many `OrderLine`s, `Customer` has many `ActivityLog`s, `Project` has many `Task`s. This mapping is very convenient when the element count is small, but becomes problematic when one parent has **tens of thousands, hundreds of thousands, or millions of child records**.

For instance, business logic may only need to display the 30 newest order lines, count pending lines, or cancel expired lines. If you call `order.getLines()` and iterate over the entire collection in Java, the provider may have to read massive volumes of data from the database, instantiate huge numbers of entities, and hold them in the persistence context. The result is increased RAM consumption, query cost, response latency, and risk of `OutOfMemoryError`.

**Core principle of this lesson:** When a child collection is very large, treat the one-to-many association as a **link in the data model**, not a requirement to bring the entire collection into Java. Many operations should be executed using **filtered queries, pagination, projections, bulk updates/deletes, or small database-side batches**.

This lesson covers designing mappings, paginated reads, counting/existence checks, adding/updating/deleting child records, working with transactions and persistence contexts, along with trade-offs regarding consistency, cascading, orphan removal, and performance.

## 1. The Problem: One Parent with a Huge Child Collection

Suppose a `PurchaseOrder` has hundreds of thousands of `OrderLine`s imported from a partner system. An admin endpoint needs to:

1. Fetch the first 50 lines still in `NEW` status for review.
2. Check whether the order still has any unprocessed lines.
3. Update the status of lines matching a condition.
4. Delete old `CANCELLED` lines per retention policy.
5. Import a large batch of lines from a file.

If implemented with a "load everything then process" style:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

for (OrderLine line : order.getLines()) {
    if (line.getStatus() == LineStatus.NEW) {
        // Process each line...
    }
}
```

The provider may need to load the **entire collection** before the loop gets data. With 500,000 lines, the cost is not merely reading 500,000 SQL rows: it also includes Java object allocations, managed entity state, snapshots/dirty checking, potentially other associations, and holding objects in memory until the persistence context is released.

Meanwhile, the business query only needs a small subset or an aggregate calculation.

### Comparing Two Approaches

```mermaid
flowchart TB
    R["Requirement: process NEW lines"]
    A["Load order.getLines()"]
    B["Instantiate all child entities"]
    C["Filter in Java"]
    D["High RAM, heavy state management"]
    E["JPQL querying OrderLine directly"]
    F["WHERE orderId + status + LIMIT/page"]
    G["Fetch only needed data"]
    H["Fewer entities / DTOs in RAM"]

    R --> A --> B --> C --> D
    R --> E --> F --> G --> H
```

The lower path is usually far more suitable when child entity counts are large: **push filter predicates and result limits down to the database**.

## 2. Designing Mappings That Support Querying Directly from the Child Side

In a bidirectional one-to-many relationship, the `@ManyToOne` side is usually the **owning side** of the foreign key. This is very useful: you can look up child records by the parent's ID **without loading the parent's collection**.

### 2.1. Parent Entity

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("orderCode is required");
        }
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }
}
```

In this example, **`PurchaseOrder` does not declare a `List<OrderLine>` field**. This is an intentional choice. JPA does not require relationships to have bidirectional navigation: `OrderLine.purchaseOrder` with `@ManyToOne` alone suffices to represent the foreign key and query lines by parent.

If business logic needs parent-to-child navigation in certain cases, you can also declare `@OneToMany`. Yet with extremely large collections, **not exposing a `getLines()` getter** is sometimes a safer API: other code cannot accidentally invoke a method that triggers loading hundreds of thousands of entities.

### 2.2. Child Entity

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder purchaseOrder;

    @Column(name = "sku", nullable = false, length = 100)
    private String sku;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private LineStatus status;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Version
    private long version;

    protected OrderLine() {
    }

    public OrderLine(PurchaseOrder purchaseOrder, String sku, int quantity) {
        if (purchaseOrder == null || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
        this.purchaseOrder = purchaseOrder;
        this.sku = sku;
        this.quantity = quantity;
        this.status = LineStatus.NEW;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public LineStatus getStatus() {
        return status;
    }

    public int getQuantity() {
        return quantity;
    }

    public void markPacked() {
        if (status != LineStatus.NEW) {
            throw new IllegalStateException("Only NEW lines can be packed");
        }
        status = LineStatus.PACKED;
    }
}
```

Enum:

```java
package example.domain;

public enum LineStatus {
    NEW,
    PACKED,
    CANCELLED
}
```

Relationship diagram:

```text
purchase_orders                 order_lines
+--------------+               +------------------------------+
| id (PK)      |<--------------| order_id (FK, indexed)       |
| order_code   |               | id (PK)                      |
+--------------+               | sku                          |
                               | status                       |
                               | quantity                     |
                               | version                      |
                               +------------------------------+

One PurchaseOrder: 0..N OrderLines.
Each OrderLine: exactly one PurchaseOrder.
```

In this model, `OrderLine.purchaseOrder` is the source of the `order_lines.order_id` foreign key value. You can query the `order_lines` table directly by `purchaseOrder.id` without pulling all lines into memory.

### 2.3. Can You Still Keep `@OneToMany` on the Parent?

Yes. If you need a navigation API for small sets or aggregate business logic:

```java
@OneToMany(mappedBy = "purchaseOrder", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
```

Here:

- `mappedBy = "purchaseOrder"` points to the Java attribute name on the child entity.
- `OrderLine.purchaseOrder` remains the **owning side** of the foreign key.
- `FetchType.LAZY` is the JPA default for `@OneToMany`, though writing it explicitly communicates intent.
- The annotation does not make a million-element list cheap once actually accessed or iterated.

For very large sets, **avoid exposing the collection publicly**, or omit the parent-to-child direction if unnecessary. Most operations can live in repositories/services querying `OrderLine` directly.

## 3. Why `LAZY` Alone Is Not Enough for Large Collections

`FetchType.LAZY` means the provider can defer loading related data until needed. It does not mean the collection will auto-paginate, nor that only Java-filtered elements will be read.

Example:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
List<OrderLine> lines = order.getLines();

for (OrderLine line : lines) {
    // Iterate data. The entire collection may be initialized.
}
```

Even though loading `order` cost only one query, the loop can trigger loading **all** lines of the order. Seemingly simple operations also warrant caution:

```java
int total = order.getLines().size();
boolean hasAny = !order.getLines().isEmpty();
OrderLine first = order.getLines().get(0);
```

With a standard JPA collection, these calls can trigger initialization. Some providers support **extra-lazy** mechanisms to execute `size()` or element checks via separate SQL, but that is a **provider-specific** optimization and not a portable JPA contract for every collection.

If you only need a count or a single element, write a **count/existence/limited-result query**. Do not rely on hidden behavior of a collection wrapper.

### Does `LAZY` Prevent Errors Outside a Transaction?

No. A lazy association needs an active persistence context/session capable of loading data. If an entity is detached and its collection was not initialized, accessing it can fail (e.g., `LazyInitializationException` in Hibernate).

Do not solve this error by turning a huge collection into `EAGER`. Doing so can cause every parent load to pull the entire child set and make performance far worse.

## 4. Querying Child Records Directly Without Going Through the Collection

Suppose the application needs `NEW` lines of an order, sorted by ID.

```java
List<OrderLine> lines = em.createQuery(
        "select l from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "and l.status = :status " +
        "order by l.id",
        OrderLine.class
    )
    .setParameter("orderId", orderId)
    .setParameter("status", LineStatus.NEW)
    .setMaxResults(50)
    .getResultList();
```

Benefits:

1. `WHERE` restricts to the exact owner and status needed.
2. `ORDER BY` establishes deterministic ordering.
3. `setMaxResults(50)` limits how many entities are brought back per request.
4. Avoids executing `order.getLines()`.
5. The database can utilize an index on `(order_id, status, id)`.

The JPA provider generates database-appropriate SQL. With suitable indexes, the database can locate just the needed subset instead of returning all rows.

### 4.1. Does Querying by Parent ID Load the Parent?

Normally there is no need to load the `PurchaseOrder` entity to query its lines:

```java
where l.purchaseOrder.id = :orderId
```

This is a JPQL path from association to ID. The provider can use the foreign key or generate matching SQL from the mapping. Exact SQL depends on the provider, yet **the code does not call `em.find(PurchaseOrder.class, orderId)` just to read the collection**.

You can also pass an entity reference:

```java
PurchaseOrder ref = em.getReference(PurchaseOrder.class, orderId);

List<OrderLine> lines = em.createQuery(
        "select l from OrderLine l " +
        "where l.purchaseOrder = :order " +
        "order by l.id",
        OrderLine.class
    )
    .setParameter("order", ref)
    .setMaxResults(50)
    .getResultList();
```

`getReference` typically obtains a reference by ID without immediately loading all parent data; the provider may defer database access. If the ID does not exist, error behavior may surface when the reference is used per JPA rules. For APIs that only filter by key, passing `orderId` is usually simpler.

### 4.2. Do Not Filter in Java After Loading Everything

Avoid:

```java
List<OrderLine> selected = order.getLines().stream()
    .filter(line -> line.getStatus() == LineStatus.NEW)
    .limit(50)
    .toList();
```

`limit(50)` in a Java Stream runs **after the collection supplies elements**. It does not instruct JPA to read only 50 rows from the database. This risks initializing the whole collection and loses SQL index and optimizer filtering.

In JPA, put `status` and result limits into JPQL before executing the query.

## 5. Pagination with `setFirstResult` and `setMaxResults`

For admin list pages, we typically need a page number and page size.

```java
public List<OrderLine> findPage(
        EntityManager em,
        long orderId,
        LineStatus status,
        int page,
        int pageSize) {

    if (page < 0 || pageSize <= 0 || pageSize > 200) {
        throw new IllegalArgumentException("Invalid pagination");
    }

    long offset = (long) page * pageSize;
    if (offset > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Offset exceeds JPA int range");
    }

    return em.createQuery(
            "select l from OrderLine l " +
            "where l.purchaseOrder.id = :orderId " +
            "and l.status = :status " +
            "order by l.id",
            OrderLine.class
        )
        .setParameter("orderId", orderId)
        .setParameter("status", status)
        .setFirstResult((int) offset)
        .setMaxResults(pageSize)
        .getResultList();
}
```

**Note on ordering:** Pagination requires a stable `ORDER BY`. If you sort only by `status` or `createdAt` where multiple rows share the same value, results across pages can be inconsistent. Add a unique tie-breaker key, such as `order by l.createdAt, l.id`.

### 5.1. Advantages of Offset Pagination

- Easy to understand: page 0, page 1, page 2.
- Easy to integrate with UI data tables with page buttons.
- JPA provides a standard API, independent of database-specific SQL `LIMIT`/`OFFSET` syntax.
- Suitable when accessing early pages and data volume is moderate.

### 5.2. Limitations on Very Deep Pages

If a user requests offset 400,000 and 50 rows, the database may have to scan or sort a huge number of rows before skipping the first 400,000. `setMaxResults(50)` limits **returned data**, not the cost of reaching page 8,001 compared to fetching 50 records.

Furthermore, when rows are inserted or deleted before the offset between queries, pages can duplicate or skip records:

```text
At T1: page 1 = IDs 1 .. 50
Between T1 and T2: a new record is inserted before position 50
At T2: page 2 starts at offset 50
           -> may repeat an ID already seen on page 1
```

For flows **sequentially processing a very large set**, key-based pagination (keyset/cursor pagination) is usually more suitable.

## 6. Keyset Pagination: Continuing After the Last Key

Instead of saying "skip 100,000 rows," keyset pagination says "fetch rows with ID greater than the last processed ID."

First page:

```java
List<OrderLine> page = em.createQuery(
        "select l from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "and l.status = :status " +
        "order by l.id",
        OrderLine.class
    )
    .setParameter("orderId", orderId)
    .setParameter("status", LineStatus.NEW)
    .setMaxResults(100)
    .getResultList();
```

Next page:

```java
Long lastSeenId = page.get(page.size() - 1).getId();

List<OrderLine> nextPage = em.createQuery(
        "select l from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "and l.status = :status " +
        "and l.id > :afterId " +
        "order by l.id",
        OrderLine.class
    )
    .setParameter("orderId", orderId)
    .setParameter("status", LineStatus.NEW)
    .setParameter("afterId", lastSeenId)
    .setMaxResults(100)
    .getResultList();
```

In production code, read `page.get(page.size() - 1)` only when the list is non-empty. When the result is empty, the processing loop ends.

### 6.1. Iterating Pages by Key

Example:

```java
long cursor = 0L; // This example assumes positive IDs.
final int pageSize = 100;

while (true) {
    List<Long> ids = em.createQuery(
            "select l.id from OrderLine l " +
            "where l.purchaseOrder.id = :orderId " +
            "and l.status = :status " +
            "and l.id > :cursor " +
            "order by l.id",
            Long.class
        )
        .setParameter("orderId", orderId)
        .setParameter("status", LineStatus.NEW)
        .setParameter("cursor", cursor)
        .setMaxResults(pageSize)
        .getResultList();

    if (ids.isEmpty()) {
        break;
    }

    // Pass this page's ID list to an appropriate business handler.
    processIds(ids);

    cursor = ids.get(ids.size() - 1);
}
```

`processIds` here is a business method to be defined for your problem. The example only illustrates **reading batches of IDs**, and does not assume `processIds` handles transactions, idempotency, or retry policies. In a real system, bound transactions, manage checkpoints, and track processing state across batches.

Advantages of keyset:

- The database can use an index to seek rows with `id > cursor`.
- No need to skip hundreds of thousands of rows to reach deep pages.
- Avoids many duplication/omission issues caused by shifting offsets.
- The cursor can be persisted as a checkpoint after successful processing.

However, keyset **does not automatically create an immutable snapshot**. If a record is inserted with a key smaller than `cursor`, it will not appear in the current scan. If the filtered `status` field changes during processing, the scanned set may also shift. Decide whether the semantics are "scan all rows existing at start time" or "scan rows matching conditions at each page's moment" to pick proper transaction isolation/snapshots/checkpoints.

### 6.2. Keyset When Sorting by Multiple Columns

If sorting by `createdAt ASC, id ASC`, storing only `lastId` is insufficient. The cursor must include **both values**:

```java
List<OrderLine> page = em.createQuery(
        "select l from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "and (l.createdAt > :lastCreatedAt " +
        "or (l.createdAt = :lastCreatedAt " +
        "and l.id > :lastId)) " +
        "order by l.createdAt, l.id",
        OrderLine.class
    )
    .setParameter("orderId", orderId)
    .setParameter("lastCreatedAt", lastCreatedAt)
    .setParameter("lastId", lastId)
    .setMaxResults(100)
    .getResultList();
```

This snippet assumes the entity has a `createdAt` attribute and the cursor comes from the last item of the previous page. Initially, you can run the query without the cursor predicate. The `(createdAt, id)` ordering must be stable, nullable values need explicit sort rules, and a matching index can be very helpful.

## 7. Fetching Only Needed Display Data with DTO Projections

Even when paginating 50 rows, `select l from OrderLine l` still creates managed entities. If an endpoint only needs to display ID, SKU, quantity, and status, you can use a **constructor projection**.

Immutable DTO:

```java
package example.api;

import example.domain.LineStatus;

public record OrderLineRow(
    Long id,
    String sku,
    int quantity,
    LineStatus status
) {}
```

Query:

```java
List<OrderLineRow> rows = em.createQuery(
        "select new example.api.OrderLineRow(" +
        "l.id, l.sku, l.quantity, l.status) " +
        "from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "order by l.id",
        OrderLineRow.class
    )
    .setParameter("orderId", orderId)
    .setMaxResults(50)
    .getResultList();
```

Benefits:

- Only the properties needed for display are passed to the DTO constructor.
- No managed `OrderLine` is created per result; the persistence context does not have to track changes for these DTOs.
- No accidental lazy association access in the serialization layer.
- Results are ready to return via REST API or render in a data table.

DTOs have no JPA identity/lifecycle, and modifying a DTO **does not** update the database. When a line needs to be modified, invoke a dedicated command/service taking the ID and necessary inputs.

When aggregate summaries are needed, perform calculations in the DB:

```java
List<Object[]> totals = em.createQuery(
        "select l.status, count(l) " +
        "from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "group by l.status",
        Object[].class
    )
    .setParameter("orderId", orderId)
    .getResultList();
```

There is no need to load hundreds of thousands of lines just to compute status breakdowns.

## 8. Counting Elements with `COUNT`, Not `collection.size()`

To find how many lines an order has:

```java
Long count = em.createQuery(
        "select count(l) from OrderLine l " +
        "where l.purchaseOrder.id = :orderId",
        Long.class
    )
    .setParameter("orderId", orderId)
    .getSingleResult();
```

To count only pending lines:

```java
Long pending = em.createQuery(
        "select count(l) from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "and l.status = :status",
        Long.class
    )
    .setParameter("orderId", orderId)
    .setParameter("status", LineStatus.NEW)
    .getSingleResult();
```

With large data, `COUNT` still carries database cost: depending on predicates and the database engine, it may scan many index entries or rows. Yet it is far cheaper than loading all entities into Java and calling `size()`.

**Distinguish "exact count" from "knowing at least one element exists":** if you only need an existence check, you do not have to pay for counting everything.

### 8.1. Checking Existence with a Single-Result Query

```java
boolean hasNewLine = !em.createQuery(
        "select l.id from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "and l.status = :status",
        Long.class
    )
    .setParameter("orderId", orderId)
    .setParameter("status", LineStatus.NEW)
    .setMaxResults(1)
    .getResultList()
    .isEmpty();
```

This returns at most one ID, loads no collection, and does not force the database to count every matching element.

JPQL has an `EXISTS` operator for subqueries, which is also useful for complex existence checks involving other entities. For the simple question "is there at least one child?", a query limited to one result is easy to read.

### 8.2. Does Pagination Need `COUNT` Every Time?

A UI might want to show "page 3 of 11,242," which requires an exact or estimated total count. However, a "Load more" list usually only needs to know **whether there is a next page**.

For instance, to display 50 items, query 51:

```java
List<OrderLineRow> fetched = query
    .setMaxResults(51)
    .getResultList();

boolean hasNext = fetched.size() > 50;
List<OrderLineRow> visible = fetched.subList(
    0, Math.min(50, fetched.size())
);
```

In this example, `query` was built from a projection JPQL query with suitable filters/sorting. Fetching **`pageSize + 1`** reveals whether another row exists at query time without running `COUNT(*)` across the entire set. Consistency across calls still depends on data changes.

## 9. Updating a Single Element: Look Up Directly by Child Key

If a user wants to mark a line as packed, there is no need to load `PurchaseOrder` and iterate `order.getLines()` to find the ID.

```java
OrderLine line = em.find(OrderLine.class, lineId);

if (line == null) {
    throw new IllegalArgumentException("OrderLine not found");
}

if (!line.getPurchaseOrder().getId().equals(orderId)) {
    throw new IllegalArgumentException("Line does not belong to order");
}

line.markPacked();
```

This assumes the entity has a `getPurchaseOrder()` getter; that getter can be added to `OrderLine` as a read-only method. Inside a transaction on a managed entity, the provider detects the change to `status` and updates it via dirty checking.

If authorization, tenant isolation, or ownership policies matter, enforce `line.purchaseOrder.id == orderId` reliably in the business layer, not only in the UI.

### 9.1. Querying the Child with an Owner Filter Avoids Wrong Loads

You can fetch the exact line directly in JPQL:

```java
List<OrderLine> found = em.createQuery(
        "select l from OrderLine l " +
        "where l.id = :lineId " +
        "and l.purchaseOrder.id = :orderId",
        OrderLine.class
    )
    .setParameter("lineId", lineId)
    .setParameter("orderId", orderId)
    .setMaxResults(1)
    .getResultList();

if (found.isEmpty()) {
    throw new IllegalArgumentException("Line not found in this order");
}

found.get(0).markPacked();
```

This pushes the order-ownership predicate into the query and fetches at most one entity, fitting single-item command operations very well.

### 9.2. Optimistic Locking

Our `OrderLine` example has the field:

```java
@Version
private long version;
```

With standard managed-entity updates, the provider can include `version` in the `UPDATE` predicate to detect concurrent updates and throw an optimistic locking error per JPA semantics.

Example:

```text
T1 loads OrderLine #500, version=3
T2 loads OrderLine #500, version=3
T1 updates status and commits -> version=4
T2 commits change based on version=3
  -> provider may throw OptimisticLockException
```

This is an advantage of modifying a managed entity within a transaction, whereas the bulk update strategy in the next section has different semantics.

## 10. Bulk Updates via JPQL Bulk `UPDATE`

If you need to transition **50,000 lines** from `NEW` to `CANCELLED`, you do not have to load 50,000 `OrderLine`s into the persistence context and invoke setters on each.

JPQL supports **bulk updates**:

```java
int affected = em.createQuery(
        "update OrderLine l " +
        "set l.status = :newStatus " +
        "where l.purchaseOrder.id = :orderId " +
        "and l.status = :oldStatus"
    )
    .setParameter("newStatus", LineStatus.CANCELLED)
    .setParameter("orderId", orderId)
    .setParameter("oldStatus", LineStatus.NEW)
    .executeUpdate();

System.out.println("Updated rows: " + affected);
```

This must run inside an appropriate **transaction**. `executeUpdate()` returns the number of affected entities per JPA semantics; it does not return a list of managed entities.

Advantages of bulk updates:

- The database performs the change in SQL instead of the application reading and modifying individual objects.
- No Java entity needs to be instantiated per row.
- `WHERE` predicates can be executed efficiently with suitable indexes.
- Dramatically reduces Java heap and dirty-checking overhead.

However, this choice involves **entity lifecycle trade-offs**.

### 10.1. Bulk Updates Bypass the Persistence Context

Suppose within the same `EntityManager`:

```java
OrderLine managed = em.find(OrderLine.class, lineId);

em.createQuery(
        "update OrderLine l set l.status = :cancelled " +
        "where l.id = :id"
    )
    .setParameter("cancelled", LineStatus.CANCELLED)
    .setParameter("id", lineId)
    .executeUpdate();

// managed.getStatus() may still hold the old value in RAM.
```

Bulk JPQL goes straight to the database and **does not synchronize already managed instances** in the persistence context. Hence, after a bulk update, held Java objects can become **stale**. If subsequent code continues mutating stale entities, it even risks overwriting the bulk update's result.

Ways to structure this:

1. Execute bulk updates in a separate transaction/persistence context without mixing with operations on related managed entities.
2. If the current context has unflushed changes, consider calling `flush()` **before** the bulk operation.
3. After the bulk operation, if working with fresh data, use `clear()` or `refresh(entity)` appropriately; `clear()` detaches **all** managed entities, not only the updated rows.
4. When using a shared second-level cache/query cache, understand your provider's invalidation behavior; do not assume bulk operations keep all application caches immediately synchronized.

An intentional workflow:

```java
em.flush(); // Complete pending changes that must be preserved.

int count = em.createQuery(
        "update OrderLine l " +
        "set l.status = :status " +
        "where l.purchaseOrder.id = :orderId"
    )
    .setParameter("status", LineStatus.CANCELLED)
    .setParameter("orderId", orderId)
    .executeUpdate();

em.clear(); // All managed entities are detached; re-read as needed.
```

Do not insert `clear()` into the middle of a long service method where later steps expect earlier entity references to remain managed; design transaction boundaries and object states accordingly.

### 10.2. Bulk Updates Do Not Automatically Apply Version Checking

Unlike updates through managed-entity dirty checking, JPQL bulk updates **do not automatically apply per-entity optimistic locking version checks** the way normal object updates do.

If logic requires version-based concurrency control:

- Use managed-entity updates with `@Version` for small counts or when business methods must run.
- Write strict conditions on the bulk update, including version/status predicates if suitable.
- Consider explicitly incrementing version columns so transactions using managed entities detect the change.
- Check the affected row count and implement retry/conflict handling.

Do not use bulk updates to bypass critical invariants enforced inside Java business methods.

### 10.3. Bulk Updates Do Not Trigger Entity Callbacks Like Per-Entity Updates

JPQL bulk `UPDATE` does not follow the load-and-mutate entity lifecycle, so callbacks like `@PreUpdate` and per-instance dirty-checking logic are not applied as with normal entity modifications. If business rules require audit logs, event emission, or updating secondary tables per row, design an appropriate database/batch workflow instead of assuming callbacks will fire.

## 11. Bulk Deletes via JPQL Bulk `DELETE`

To delete `CANCELLED` lines of an order without loading the collection:

```java
int deleted = em.createQuery(
        "delete from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "and l.status = :status"
    )
    .setParameter("orderId", orderId)
    .setParameter("status", LineStatus.CANCELLED)
    .executeUpdate();
```

JPQL bulk delete can process many database rows without instantiating entities for each row. However, **it cannot be treated as equivalent to calling `em.remove(line)` thousands of times**.

### 11.1. Differences Between Bulk Delete and Entity Remove

| Feature | `em.remove(line)` | JPQL `delete from OrderLine ...` |
|---|---|---|
| Requires managed entity | Yes | No |
| Can delete many rows directly via WHERE | Not directly | Yes |
| Entity lifecycle callbacks `@PreRemove` | Per normal entity lifecycle | Does not run per entity like `remove` |
| JPA remove cascade | Applies per configured associations | Does not cascade across object graph |
| `orphanRemoval` | Can participate upon valid link removal | Does not run per-object orphan removal semantics |
| Persistence context | Updates managed entity state | Managed instances may become stale |
| Java object cost for many rows | Can be very high | Usually much lower |

If `OrderLine` is referenced via foreign key by tables like `shipment_items` or `audit_entries`, bulk delete can fail with a **foreign-key constraint violation**. Determine:

- Must dependent rows be deleted first?
- Does the database have an intentionally designed `ON DELETE CASCADE` mechanism?
- Is audit/history allowed to be deleted or must it be retained?
- Are per-row callbacks or domain events required?

Do not turn on bulk delete solely for speed and accidentally bypass data lifecycle rules.

### 11.2. Clearing the Entire Child Set via `order.getLines().clear()`

Do not treat this as an optimal delete strategy when a collection has millions of items:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.getLines().clear();
```

If the mapping has `orphanRemoval = true`, the provider may have to process huge numbers of entities and collection changes; the cost can be massive and provider-dependent. Without appropriate orphan removal/cascade, simply clearing an inverse collection may **not even delete the child rows** since the foreign key is managed on the `@ManyToOne` side.

For bulk delete tasks with clear conditions, consider bulk delete or small batched deletion workflows, honoring required data rules.

### 11.3. Deleting in Bounded Batches

A single `DELETE` affecting millions of rows can create long transactions, hold locks for extended periods, generate huge transaction logs, and strain the database. Instead of running everything in one giant transaction, you can **select up to N IDs and delete those IDs** in a short transaction.

EJB service example; each business method call passes through the container with an appropriate transaction:

```java
package example.service;

import example.domain.LineStatus;
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.List;

@Stateless
public class LineCleanupService {
    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    public int deleteNextCancelledBatch(long orderId, int maxRows) {
        if (maxRows <= 0 || maxRows > 1000) {
            throw new IllegalArgumentException("Invalid batch size");
        }

        List<Long> ids = em.createQuery(
                "select l.id from OrderLine l " +
                "where l.purchaseOrder.id = :orderId " +
                "and l.status = :status " +
                "order by l.id",
                Long.class
            )
            .setParameter("orderId", orderId)
            .setParameter("status", LineStatus.CANCELLED)
            .setMaxResults(maxRows)
            .getResultList();

        if (ids.isEmpty()) {
            return 0;
        }

        return em.createQuery(
                "delete from OrderLine l where l.id in :ids"
            )
            .setParameter("ids", ids)
            .executeUpdate();
    }
}
```

In this example `OrderLine` would need to be imported from `example.domain.OrderLine` if referenced directly in Java code; JPQL uses the entity name `OrderLine` so the service may only need the listed imports. The service assumes a JTA persistence unit `shopPU` and default stateless EJB transaction semantics.

The client or background job calls `deleteNextCancelledBatch(...)` **through the container** repeatedly until it returns 0, with each call acting as its own separate transaction. Do not wrap the loop in an outer enclosing transaction if the goal is to split transactions.

Pros: each transaction selects and deletes at most a small ID batch without loading managed entities. Trade-offs: requires multiple round-trips; must handle multiple workers picking the same IDs, contention retries, and idempotency per design. If exactly-once handling and durable checkpoints are needed, add a claim/job-queue mechanism or ID range partitioning.

## 12. Bulk-Adding Children Without Maintaining a Huge Collection

To import 100,000 lines into an order, you do not need:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

for (ImportRow row : allRows) {
    order.getLines().add(new OrderLine(order, row.sku(), row.quantity()));
}
```

Here, `allRows` may already be a huge list, and `order.getLines()` can be initialized or grow huge in RAM. If the mapping cascades, the provider must also manage many entities through the object graph.

### 12.1. Persist Each Child with a Reference to the Parent

```java
PurchaseOrder orderRef =
    em.getReference(PurchaseOrder.class, orderId);

for (ImportRow row : importRows) {
    OrderLine line = new OrderLine(
        orderRef, row.sku(), row.quantity()
    );
    em.persist(line);
}
```

Where `ImportRow` is an input DTO, which could be declared as:

```java
public record ImportRow(String sku, int quantity) {}
```

`importRows` should be a streamed source or bounded iterator/page, not necessarily an in-memory `List` holding all import data. `getReference` expresses the foreign key link to the parent without loading the parent's collection.

### 12.2. Batched `flush()` and `clear()`

Even without loading the parent's collection, each `em.persist(line)` still puts a new entity into the persistence context. Persisting hundreds of thousands of lines inside one transaction without releasing the context can still bloat the heap.

Batch logic example:

```java
int batchSize = 500;
int processed = 0;

PurchaseOrder orderRef =
    em.getReference(PurchaseOrder.class, orderId);

for (ImportRow row : importRows) {
    em.persist(new OrderLine(
        orderRef, row.sku(), row.quantity()
    ));
    processed++;

    if (processed % batchSize == 0) {
        em.flush();
        em.clear();

        // clear() also detached orderRef.
        orderRef = em.getReference(PurchaseOrder.class, orderId);
    }
}

em.flush(); // Sync remaining final batch in context.
```

Explanation:

- `flush()` asks the provider to send pending operations to the database within the transaction.
- `clear()` detaches all managed entities in the persistence context, reducing state tracked by the provider.
- After `clear()`, the reference to the order is no longer managed either; obtaining a fresh reference lets subsequent batches use the association within the current context.
- `flush()` **is not commit**. If the entire snippet runs inside one transaction, that transaction can still be very long, hold many locks, or bloat transaction logs even though Java heap stays bounded.

For massive volumes, consider **multiple small transactions**: each transaction reads N import records, persists N entities, commits, and proceeds to the next batch. This requires per-batch error handling, progress tracking, and restartability. If "all-or-nothing atomicity" is required across the whole import, splitting transactions changes business semantics; design staging tables or compensating mechanisms accordingly.

### 12.3. Watch `GenerationType.IDENTITY` and JDBC Batching

Batched `persist` helps memory, yet does not guarantee the provider sends `INSERT`s as JDBC batches. When primary keys use `GenerationType.IDENTITY`, the provider may need to execute each `INSERT` early to obtain the database-generated ID, limiting insert batching.

On databases supporting sequences, `GenerationType.SEQUENCE` paired with an appropriate allocation/optimizer can yield better throughput. Settings like `hibernate.jdbc.batch_size` or `hibernate.order_inserts` are **Hibernate-specific features**, not standard JPA annotations, and real gains depend on provider, driver, and database.

If extreme import speed is the primary requirement, SQL/JDBC bulk inserts or staging tables may suit better than entity-by-entity ORM. In that case, the application must handle constraints, transactions, auditing, and persistence context consistency itself.

## 13. Streaming Results: Does It Guarantee Memory Savings?

JPA provides `Query.getResultStream()`, so you may encounter code like:

```java
try (var stream = em.createQuery(
        "select l from OrderLine l " +
        "where l.purchaseOrder.id = :orderId " +
        "order by l.id",
        OrderLine.class
    )
    .setParameter("orderId", orderId)
    .getResultStream()) {

    stream.forEach(line -> process(line));
}
```

However, **`getResultStream()` is not a portable guarantee that the database opens a cursor streaming rows in constant RAM**. Depending on provider, driver, and fetch-size settings, the query may still materialize most results; and even when JDBC reads via a cursor, each managed `OrderLine` entity still accumulates in the persistence context.

For streaming to actually be efficient, verify:

- Whether the provider returns results via a JDBC cursor/scrollable result.
- How the JDBC driver and database support fetch size/cursors.
- How long transactions, connections, and resources remain open.
- How streams/results/connections are closed on completion or error.
- Whether the persistence context is periodically cleared or retains every managed entity.
- Whether the query forces a massive sort in the database.

**More portable and controllable option:** query page by page using `setMaxResults`, finish processing the page, end the transaction / `clear()` properly, and advance via keyset cursor. If high-throughput scrolling cursors are needed for huge sets, use provider-specific APIs or JDBC and verify resource lifecycles rather than assuming JPA `Stream` alone suffices.

### Do Not Keep an HTTP Request Open to Read Millions of Entities

A synchronous request lasting minutes holds database connections/transactions open too long and is hard to retry if the client disconnects. For large exports or bulk processing, use managed jobs, batch processing, pagination, and checkpoints. The goal is not just avoiding `OutOfMemoryError`, but also bounding how long DB resources are held.

## 14. Avoid Collection `JOIN FETCH` When Paginating Parents

JPA allows fetch joins to load relationships in a single query:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.lines " +
        "order by o.id",
        PurchaseOrder.class
    )
    .setMaxResults(20)
    .getResultList();
```

This assumes `PurchaseOrder` has `@OneToMany List<OrderLine> lines`. It can be **unsuitable** for paginating 20 orders when each order has hundreds of thousands of lines:

- The SQL join multiplies parent rows by the number of child rows.
- A limit of 20 SQL rows does not equal 20 complete parent entities.
- The provider may have to paginate in memory, emit warnings, or reject the query depending on version/configuration.
- It can pull huge numbers of child rows into the persistence context just to list parents.

When paginating parents, **paginate parents first**:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select o from PurchaseOrder o order by o.id",
        PurchaseOrder.class
    )
    .setMaxResults(20)
    .getResultList();
```

Then load only the **child subset actually needed** for the chosen parents, using a dedicated child query, projection, or parent ID set:

```java
List<Long> orderIds = orders.stream()
    .map(PurchaseOrder::getId)
    .toList();

if (!orderIds.isEmpty()) {
    List<OrderLineRow> lines = em.createQuery(
            "select new example.api.OrderLineRow(" +
            "l.id, l.sku, l.quantity, l.status) " +
            "from OrderLine l " +
            "where l.purchaseOrder.id in :orderIds " +
            "order by l.purchaseOrder.id, l.id",
            OrderLineRow.class
        )
        .setParameter("orderIds", orderIds)
        .getResultList();
}
```

**Warning:** the last query can still return *all* children belonging to those 20 parents. If each parent has huge child counts, you must add a **per-parent limit** or query only aggregates/previews as required. `setMaxResults(50)` on a combined query only limits 50 rows across **the entire group of parents**, not 50 rows **per parent**.

To fetch "the 50 newest lines for each of 20 orders," you normally need window functions (`ROW_NUMBER() OVER (PARTITION BY order_id ...)`), lateral joins, or database-specific queries, or 20 bounded queries depending on scale and caching. Do not assume plain JPQL supports window function syntax identically across all versions/providers.

## 15. Mapping Collections with `@OrderBy` and `@OrderColumn`

On very large child sets, how ordering is defined also impacts performance.

### `@OrderBy`: Sorting on Load

```java
@OneToMany(mappedBy = "purchaseOrder")
@OrderBy("id ASC")
private List<OrderLine> lines;
```

`@OrderBy` requests the collection results be sorted by an entity attribute when loaded. It **does not provide collection pagination**. Calling `getLines()` may still load everything with `ORDER BY`.

### `@OrderColumn`: Persisting Positional Index

```java
@OneToMany
@JoinColumn(name = "order_id")
@OrderColumn(name = "position")
private List<OrderLine> lines;
```

`@OrderColumn` stores element order in a relational table column. Reordering, inserting, or deleting in the middle of a very large list may require updating many position index values. With massive child sets, choosing `@OrderColumn` must weigh reorder and concurrency costs.

If business logic needs order lines sorted, you can model `displayPosition` as an ordinary attribute and query with predicates instead of forcing JPA to maintain full list indices via a Java collection. Still, ensuring unique ordering and preventing collisions under concurrent inserts requires proper DB and transaction design.

## 16. Cascade and `orphanRemoval` When Child Counts Are Large

A common aggregate mapping:

```java
@OneToMany(
    mappedBy = "purchaseOrder",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

When child counts are small and lifecycles are tightly bound, this setup is very handy. With hundreds of thousands of children, understand that these calls **can be very expensive**:

```java
em.remove(order);
order.getLines().clear();
order.getLines().remove(line);
```

Reasons:

- `CascadeType.REMOVE` may force the provider to manage state and deletion of many child entities.
- `orphanRemoval` expresses lifecycle semantics for items detached from the relationship; the provider must track which items were removed.
- Deleting a parent while children exist can involve many statements, callbacks, locks, and FK checks.
- Regardless of provider optimizations, do not treat it as an O(1) deletion of millions of rows.

### 16.1. Choosing According to Business Needs

| Requirement | Usually Suitable Approach |
|---|---|
| Small aggregate with a few lines needing invariants on edit | Collection + controlled cascade/orphanRemoval |
| Owner with hundreds of thousands of children, mostly searched by predicate | Direct child repository queries, `@ManyToOne` association |
| Delete one specific child and must run lifecycle callbacks | Load child by ID and `em.remove(child)` in transaction |
| Delete many children where callbacks are not mandatory | Filtered JPQL bulk delete or SQL batch |
| Delete parent with many children letting DB cascade | DB `ON DELETE CASCADE` FK design, understanding JPA context differences |
| Purge by retention/audit policy | Batched job, checkpoints, and history retention mechanism |

Do not assume "deleting parent deletes children" means enabling `CascadeType.REMOVE` on a massive collection. If this is a data retention and cleanup operation, separate it into a controlled cleanup workflow.

### 16.2. Does Deleting a Parent Require Cleaning Up Children First?

If `order_lines` has an FK to `purchase_orders` without `ON DELETE CASCADE`, the database normally prevents deleting an order that still has child rows.

A workflow design:

1. Mark the order as `DELETING` or close it to new lines.
2. Stop or coordinate flows adding new children.
3. Delete children in batches/by predicate.
4. Check whether any children or other dependent tables remain.
5. Delete the parent in an appropriate final transaction.

Across multiple transactions, there is a window where the parent still exists while some children are already deleted. Business rules must tolerate that intermediate state or use another mechanism (partition drop, database cascade in one transaction, staging/archiving).

## 17. Batch Processing and Persistence Context Limits

Managing a large set typically requires **two independent bounds**:

1. **Record limit in Java/persistence context:** page size, projections, `flush()/clear()`.
2. **Transaction and database lock bounds:** batched commits, timeouts, retries, transaction log size.

Reducing only one of the two is insufficient.

### 17.1. Why Does `clear()` Require Caution?

`em.clear()` detaches every entity in the persistence context, including the parent and other unrelated entities:

```java
em.flush();
em.clear();
```

If a `Customer` entity was previously managed and code continues modifying its fields after `clear()`, the provider will no longer dirty-check it automatically. Therefore, a safe pattern is giving **each batch its own EntityManager/transaction** or ensuring code does not retain managed references across `clear()`.

### 17.2. Checkpoints for Long-Running Jobs

Suppose a job must process 3 million rows over several hours. Instead of "currently on offset page 52,000," you can persist:

```text
job_id       = cleanup-2026-11
order_id     = 42
last_seen_id = 9138421
state        = RUNNING
updated_at   = 2026-11-15T09:00:00Z
```

Each transaction processes at most N IDs, committing data and the checkpoint consistently. After a crash, the job resumes from `last_seen_id`. If operations can replay, design them to be **idempotent**: re-running a batch causes no duplicate side effects.

Do not store checkpoints solely in RAM or console logs if crash recovery is needed. Also, if updating a child's status removes it from the query predicate, analyze how that interacts with the cursor and pagination criteria.

### 17.3. Do Not Run Multiple Workers on the Same Set Without Coordination

If two workers both fetch "the first 100 `NEW` lines" and process them, they may grab the same IDs. When parallelizing:

- Partition ID ranges or shard by a stable key.
- Use a transactional claim/lease/status-transition mechanism.
- Use optimistic/pessimistic locking, conditional updates, or a queue strategy.
- Check affected row counts before treating a record as claimed.

SQL features like `FOR UPDATE SKIP LOCKED` can help on some databases, though it is not portable JPQL syntax across all providers.

## 18. Indexes, Execution Plans, and Choosing Page Size

To query:

```sql
SELECT id, sku, quantity, status
FROM order_lines
WHERE order_id = ?
  AND status = ?
  AND id > ?
ORDER BY id
FETCH FIRST 100 ROWS ONLY;
```

This is **illustrative** SQL; row-limit syntax varies across databases. A suitable index could be:

```sql
CREATE INDEX idx_order_lines_order_status_id
    ON order_lines(order_id, status, id);
```

This index supports equality predicates on `order_id` and `status` and seeking `id > cursor`. Another query such as "50 most recent lines by `created_at`" might need an index on `(order_id, created_at, id)`.

### 18.1. No Single Index Is Optimal for Every Query

Index effectiveness depends on:

- Selectivity of `order_id` and `status`.
- Column order in the index.
- Sort order and keyset predicates.
- Read/write ratio and index maintenance cost on every `INSERT`/`UPDATE`/`DELETE`.
- Database execution plans, statistics, and storage engine behavior.

For example, an index solely on `status` rarely helps much if most rows share status `NEW`. However, a composite index combining `order_id` and `id` can be very effective when querying one owner across a multi-owner dataset.

### 18.2. Choosing Page Size

`pageSize = 10` creates many round-trips; `pageSize = 10000` can pull too much data into heap or prolong transactions. The right size depends on row width, relationship count, DB latency, throughput, per-item processing time, and UI requirements.

More important than any magic number:

- Enforce an **upper bound** in the API so clients cannot request a multi-million-row page.
- Use projections when managed entities are unnecessary.
- Measure latency, SQL query counts, actual rows read, and heap usage.
- In batch jobs, decouple page size from transaction size if needed.

## 19. Spring Data JPA: `Page`, `Slice`, and Query Methods

If the application uses Spring Data JPA, subset queries can be expressed as repository methods.

```java
public interface OrderLineRepository
        extends JpaRepository<OrderLine, Long> {

    Page<OrderLine> findByPurchaseOrderIdAndStatus(
        Long orderId,
        LineStatus status,
        Pageable pageable
    );

    Slice<OrderLine> findByPurchaseOrderId(
        Long orderId,
        Pageable pageable
    );

    long countByPurchaseOrderIdAndStatus(
        Long orderId,
        LineStatus status
    );

    boolean existsByPurchaseOrderIdAndStatus(
        Long orderId,
        LineStatus status
    );
}
```

Example:

```java
Pageable pageable = PageRequest.of(
    0, 50, Sort.by(Sort.Direction.ASC, "id")
);

Slice<OrderLine> slice =
    repository.findByPurchaseOrderId(orderId, pageable);
```

**Important differences:**

- `Page<T>` typically provides total element/page counts, so it may emit an extra **count query** when the framework needs totals.
- `Slice<T>` mainly cares whether a next page exists; it suits "load more" UX and can avoid total counting.
- Derived query methods, paging, and count/exists are just convenient APIs; the database still needs proper indexes and query plans.
- Spring Data's default `Pageable` is usually offset-based; using `Slice` does not automatically turn it into keyset pagination.

To use keyset pagination or specialized projections, write JPQL repository methods, use APIs suited to your Spring Data version, or manage cursors explicitly.

### Spring Data Bulk Updates

A repository can use:

```java
@Modifying
@Query("""
    update OrderLine l
       set l.status = :newStatus
     where l.purchaseOrder.id = :orderId
       and l.status = :oldStatus
    """)
int updateStatus(
    @Param("orderId") Long orderId,
    @Param("oldStatus") LineStatus oldStatus,
    @Param("newStatus") LineStatus newStatus
);
```

The method must run inside an appropriate transaction, such as from a `@Transactional` service. `@Modifying` options `flushAutomatically`/`clearAutomatically` can help manage the persistence context, while remembering that clearing detaches all tracked entities. This is a **Spring Data** mechanism, not a standard JPA annotation.

## 20. When Must You Process Entity by Entity, Even on Huge Sets?

Bulk SQL/JPQL is powerful but does not replace all business workflows. Some scenarios require running through individual entities:

- Every status transition must validate complex invariants via business methods.
- Each entity must emit a domain event or lifecycle audit trail.
- Per-row optimistic locking is required.
- Each item interacts with an external non-database service.
- Depends on cascade/`orphanRemoval`/callbacks that bulk updates/deletes do not run.

In such cases, process **in small pages or by ID batches**, with bounded transaction/`EntityManager` scopes:

```text
Fetch up to 200 IDs
      |
      v
Open transaction for batch
      |
      v
Load entities to process
      |
      v
Call business method + check version
      |
      v
Flush / commit batch
      |
      v
Record checkpoint, continue next batch
```

If external network calls are required, do not keep DB transactions open while waiting for HTTP requests. Use an outbox/event queue or retryable synchronization workflow storing checkpoints and processing states in the database.

### Avoid "Load All IDs Once and Hold Millions of IDs"

Even `select l.id` can consume huge memory if returning 5 million `Long` values at once. When bounding memory, **paginate the ID query too**, not just the entity query.

### Avoid Processing via the Parent Entity's Collection

A loop like:

```java
for (OrderLine line : order.getLines()) {
    line.markPacked();
}
```

may fit when line counts per order are tightly capped (e.g., 10–50). However, when an owner can hold hundreds of thousands of lines, do not use it as the default "process all" API; design an explicit batch job or bulk update.

## 21. Consistency of Screens and Reports While Data Changes

With large child sets, viewing pages spans **multiple transactions or multiple HTTP requests**. Between two pages, data can change:

```text
Request 1: view NEW lines, ID 1..50
Meanwhile: worker transitions some lines NEW -> PACKED
Request 2: view next page
```

With offsets, rows leaving the `NEW` predicate shift positions of remaining records. With keyset, you avoid repeating IDs already past the cursor, yet do not guarantee seeing a consistent point-in-time snapshot.

### Consistency Options

| Need | Approach |
|---|---|
| UI list may change continuously | Accept eventual consistency across pages, use keyset cursor |
| Report must reflect an exact point in time | Consider transaction isolation/snapshots or report from a data snapshot |
| Job must process each row at most once | State claiming, checkpoints, and idempotency mechanisms |
| Must ensure no tasks are lost on crash | Persist job state in database/transactional queue |
| Must maintain business ordering | Use stable locks/sorting and explicit concurrency rules |

Holding a transaction open too long for a snapshot can put MVCC/undo/locking pressure on the database. Balance strong consistency, runtime, and chunking work.

## 22. End-to-End Scenario: Large Order-Line Admin Page

Suppose each `PurchaseOrder` can contain 200,000 `OrderLine`s. The admin screen has three features: view pending lines, count pending lines, and mark all pending lines as cancelled.

### 22.1. Viewing the First 50 Lines

Service returns **DTOs**:

```java
public List<OrderLineRow> findNewLines(long orderId, long afterId) {
    return em.createQuery(
            "select new example.api.OrderLineRow(" +
            "l.id, l.sku, l.quantity, l.status) " +
            "from OrderLine l " +
            "where l.purchaseOrder.id = :orderId " +
            "and l.status = :status " +
            "and l.id > :afterId " +
            "order by l.id",
            OrderLineRow.class
        )
        .setParameter("orderId", orderId)
        .setParameter("status", LineStatus.NEW)
        .setParameter("afterId", afterId)
        .setMaxResults(50)
        .getResultList();
}
```

This example assumes positive IDs and `afterId = 0` for the first page. Real APIs can use an optional cursor instead of forcing every ID scheme to start above 0.

### 22.2. Counting Pending Lines

```java
public long countNewLines(long orderId) {
    return em.createQuery(
            "select count(l) from OrderLine l " +
            "where l.purchaseOrder.id = :orderId " +
            "and l.status = :status",
            Long.class
        )
        .setParameter("orderId", orderId)
        .setParameter("status", LineStatus.NEW)
        .getSingleResult();
}
```

### 22.3. Marking All Pending Lines as Cancelled

```java
public int cancelAllNewLines(long orderId) {
    return em.createQuery(
            "update OrderLine l " +
            "set l.status = :cancelled " +
            "where l.purchaseOrder.id = :orderId " +
            "and l.status = :pending"
        )
        .setParameter("cancelled", LineStatus.CANCELLED)
        .setParameter("pending", LineStatus.NEW)
        .setParameter("orderId", orderId)
        .executeUpdate();
}
```

This requires a transaction. If business rules require per-line auditing, optimistic locking, or event emission, a plain bulk update **is not equivalent** to calling `line.markCancelled()` on each managed entity; use a bounded batch workflow or matching SQL/audit mechanism.

### 22.4. Index Supporting the Queries

```sql
CREATE INDEX idx_order_lines_order_status_id
ON order_lines(order_id, status, id);
```

This index matches the filter predicates and ordering in the queries above. Verify via the database's execution plan and weigh index maintenance overhead if `status` changes frequently.

### 22.5. What Is Absent from the Design

None of the three features calls `order.getLines()`. Whether the table has 200,000, 2 million, or 20 million child rows affects database and index load, yet never forces the Java heap to hold all 20 million entities just to fulfill a small request.

## 23. Common Errors

| Symptom | Likely Cause | How to Handle |
|---|---|---|
| RAM spikes when opening parent detail page | Serializer or service accesses `getLines()` | Return DTOs, query children by page; avoid serializing entity graphs directly |
| `OutOfMemoryError` during import | Persisting too many entities in one context or reading entire input into a list | Stream input, `flush`/`clear` in batches, split transactions |
| Mapping is `LAZY` yet loads thousands of children | Code iterated or initialized the collection | Query child entity directly with JPQL |
| `getLines().size()` is very slow | Collection gets initialized or reads many rows | JPQL `COUNT`; if only existence is needed, use `setMaxResults(1)` |
| Deeper pages get progressively slower | Offset pagination skips many rows | Keyset pagination and suitable indexes |
| Pages have duplicate/skipped rows | Data changed between requests shifting offsets | Use cursor/keyset or snapshot semantics |
| `JOIN FETCH` + pagination returns wrong/slow results | SQL join duplicates parent rows or provider paginates in RAM | Paginate parents first, fetch bounded children separately |
| Reading stale entity state right after bulk update | Bulk operation bypasses persistence context | Manage `flush`/`clear`/`refresh` and transaction scope |
| Bulk delete fails with foreign key error | Another table references child; JPA cascade didn't run | Design delete order / DB cascade appropriately |
| Deleting parent takes very long | Remove cascade across massive collection | Evaluate cleanup workflow or database strategy |
| `@OrderColumn` reordering is too slow | Inserting/deleting mid-list updates many positions | Independent order/ID modeling and DB operations |
| `getResultStream()` still consumes high RAM | Driver/provider materializes results or context accumulates entities | Pagination/keyset, DTOs, or verified streaming API |
| Multiple workers process same child repeatedly | Missing claim/lock/checkpoint | Partition or claim transactionally, retry/idempotency |
| Bulk updates skip version checks | Bulk update does not apply per-row `@Version` automatically | Custom concurrency control or batched entity processing |
| `COUNT(*)` query is slow | Huge dataset or missing suitable index | Check plan, count only when needed, consider app-maintained stats/counters |

### 23.1. Wrong: Treating Java Stream Limits as SQL Limits

```java
order.getLines().stream()
    .filter(l -> l.getStatus() == LineStatus.NEW)
    .limit(50)
    .toList();
```

Filtering and limits must reside in the **database query**, not after a collection supplies elements.

### 23.2. Wrong: Returning a Parent Entity Containing a Collection Directly from a REST API

```java
@GET
public PurchaseOrder getOrder(long orderId) {
    return em.find(PurchaseOrder.class, orderId);
}
```

Serializers can traverse collection getters, trigger lazy loading, hit bidirectional cycles, or fail after the persistence context closes. Return a parent DTO, plus a separate paginated endpoint for children when needed.

### 23.3. Wrong: Keeping Every Entity Managed Despite Paginating

```java
for (int page = 0; page < 10000; page++) {
    List<OrderLine> batch = findPage(page, 100);
    process(batch);
}
```

If every page uses the **same long-lived persistence context** without a release strategy, the managed entity count still grows across all loaded pages. Use per-batch transactions/contexts or deliberate `clear`; for read-only work, DTO projections ease pressure further.

### 23.4. Wrong: Deleting a Child Directly and Expecting the Inverse Collection to Update

If `order.getLines()` was already initialized in the same persistence context, after `em.remove(line)` or bulk delete, the held Java list **does not necessarily match the database immediately**. If in-memory consistency is required, maintain associations properly or re-read after clearing/refreshing the context appropriately. Do not treat a previously loaded collection as truth after bulk operations.

## 24. Quick Choices by Need

| Need | Preferred Approach | Notes |
|---|---|---|
| Display 20–100 children of one parent | JPQL querying child + `setMaxResults` + DTO | Index by FK/sort |
| Jump to first/middle pages | Offset pagination | Include tie-breaker ID |
| Sequentially scan millions of children | Keyset pagination | Cursor, checkpoint, data drift |
| Display total child count | JPQL `COUNT` | May scan DB; avoid calling needlessly |
| Check only whether children exist | ID query limited to one row | Avoids loading collection / full `COUNT` |
| Edit one child needing invariants/version | `find` by child ID + business method | Transaction, `@Version` |
| Simple status change on many children | JPQL bulk `UPDATE` | Bypasses lifecycle callbacks/context/version by default |
| Delete many children | JPQL bulk `DELETE` or ID batches | FKs, audit, transaction size |
| Import large volume of children | `persist` child + batched `flush/clear` | Context, generator, JDBC batching |
| Delete parent with many children | Workflow or DB strategy per business rules | Cascade/orphan removal and FKs |
| Stream massive datasets | Pagination/keyset, or verified cursor | Provider/driver/resource scope |
| Load parents + a few children per parent | Owner-scoped query with per-group limits | Avoid unbounded collection fetch joins |

## 25. Self-Check Questions

**1. Does `FetchType.LAZY` guarantee `order.getLines().size()` won't load the entire collection?**

No. Lazy defers loading; it does not portably turn collection operations into optimized aggregate queries in JPA. Use JPQL `COUNT` when counts are needed.

**2. Is the parent entity required to have `@OneToMany List<OrderLine>`?**

No. Having `OrderLine.purchaseOrder` with `@ManyToOne` and the corresponding FK is sufficient for JPA to represent the association and query children directly. The parent-to-child direction depends on modeling needs.

**3. Why doesn't Java Stream with `filter` and `limit` solve loading large child sets?**

Because predicates run in Java after the collection provides elements; the provider may still initialize the entire collection.

**4. Does `setMaxResults(50)` limit the number of rows the database must examine?**

It limits the number of returned results, yet the database may still scan/sort many rows if indexes are missing or deep offsets are used.

**5. How does keyset pagination differ from offset pagination?**

Keyset relies on the last seen key, e.g., `id > :cursor`. Offset skips N records before the page, which is generally costlier for deep pages and prone to positional drift as data changes.

**6. When should you use DTO projections?**

When reading only selected columns for display/lookup without needing managed entities. DTOs avoid state-tracking overhead and many serialization pitfalls of entity graphs.

**7. Does JPQL bulk `UPDATE` invoke `@PreUpdate` on each entity?**

Not under managed-entity update semantics. Bulk updates go directly to the database and bypass synchronizing individual entities in the persistence context.

**8. After a JPQL bulk `DELETE`, are already managed `OrderLine` objects still consistent?**

Not necessarily. Bulk delete does not update every managed instance's state; manage the context and reload when needed.

**9. Why is `em.flush(); em.clear();` helpful when importing many children?**

`flush` synchronizes pending operations inside the transaction, and `clear` detaches managed entities to bound persistence context state. It does not itself split transactions or commit.

**10. Does `getResultStream()` guarantee constant memory usage?**

No. Incremental streaming depends on the provider, JDBC driver, fetch size, and persistence context lifecycle. Pagination/keyset is usually easier to control.

**11. Why shouldn't you paginate parents together with `JOIN FETCH` on a huge collection?**

The join multiplies parent rows by child counts; the provider may paginate in memory or violate expected parents per page. Paginate parents separately, then query needed children.

**12. If a child entity needs `@PreRemove` for audit logging, can `em.remove` be completely replaced by bulk delete?**

No. Bulk delete does not run per-entity lifecycle callbacks like normal remove; use a workflow meeting audit requirements or a separate database/event mechanism.

**13. Why should `order_lines` have an `(order_id, status, id)` index in the example?**

It matches queries filtering `order_id`, `status`, and continuing orderly by `id`. Still verify actual execution plans and write costs.

**14. Does `orphanRemoval = true` mean deleting a million children is always cheap?**

No. It expresses dependent lifecycle semantics, not a cost or bulk-SQL guarantee. High-volume deletions need a dedicated deletion plan.

## 26. Conclusion

A **`@OneToMany` relationship with huge numbers of child records** does not force the application to hold a matching Java collection in memory. In JPA, the sustainable approach is letting the database do what it excels at: **filtering, counting, sorting, limiting, updating, and deleting by predicate**; the application pulls only enough data for a single business step.

Guiding principles:

1. **Query the child side directly** by foreign key; do not start from `order.getLines()` for every task.
2. **Paginate and limit results** in the database; use keyset/cursors when scanning deep pages.
3. **Use DTO projections** for read-only views; use managed entities when business methods, dirty checking, or optimistic locking are needed.
4. **Use bulk updates/deletes purposefully**, remembering they bypass full lifecycle callbacks, cascades, and managed-entity synchronization.
5. **Bound both the persistence context and transactions**, via `flush`/`clear`, batched commits, checkpoints, and idempotency.
6. **Design indexes, cardinality, and database constraints** aligned with real queries and deletion behavior.
7. **Measure SQL and resources** when optimizing: `LAZY` or `getResultStream()` alone does not guarantee memory efficiency.

By separating the **data relationship** from **Java collections loaded into RAM**, JPA can handle huge child sets while keeping business code clear, scalable, and operationally predictable.
