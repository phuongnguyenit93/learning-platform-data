# Reading One Record vs. Reading a Result Set

## 1. Why distinguish these two read patterns?

In a Java order-processing system, two common requests are:

- **Open order details:** the user supplies **order_id**, and the system fetches that exact order or reports it does not exist.
- **List a customer's orders:** the user supplies **customer_id**, and the system fetches a list that may be empty or contain thousands of orders, usually sorted and paginated.

Both use SQL **SELECT**, yet they have different data contracts, error-handling rules, and performance requirements. Reading one record typically yields **0 or 1 valid row**; reading a result set can yield **0 to N rows**, or a data stream processed incrementally. A business query expecting "exactly one" can encounter **multiple rows** due to non-unique data or an unintended JOIN, so you cannot arbitrarily pick the first row and declare success.

This lesson belongs to the **Data Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. It supports designing the Java persistence layer: defining query contracts, reading from durable databases, mapping rows/columns, managing connections, handling transactions, and optimizing common read paths.

After this lesson, learners can:

1. Distinguish **zero-row**, **single-row**, and **multi-row** outcomes and their meaning for Java APIs.
2. Write SQL queries reading by primary key, business predicates, and ordered result sets.
3. Use JDBC **PreparedStatement** and **ResultSet** safely to read one row or many rows.
4. Handle **NULL** columns, mapping errors, resource closing, and parameter binding.
5. Read bounded lists using offset pagination and cursor/keyset pagination, and recognize consistency limits.
6. Read results with JPA, distinguishing single-entity methods from collection methods.
7. Know when to load full lists into memory, when to process incrementally, and when to optimize SQL/indexes.

## 2. One table, multiple read contracts

Suppose a PostgreSQL database manages customers and orders:

~~~sql
CREATE TABLE customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email       VARCHAR(255) NOT NULL UNIQUE,
    full_name   VARCHAR(200) NOT NULL
);

CREATE TABLE purchase_order (
    order_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id   BIGINT NOT NULL REFERENCES customer(customer_id),
    status        VARCHAR(20) NOT NULL
                  CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total_amount  NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

The **purchase_order** table might contain:

| order_id | customer_id | status | total_amount | created_at (UTC) |
| ---: | ---: | --- | ---: | --- |
| 101 | 7 | PAID | 300000.00 | 2026-11-20 09:00 |
| 102 | 7 | NEW | 150000.00 | 2026-11-20 09:00 |
| 103 | 7 | PAID | 90000.00 | 2026-11-19 15:30 |
| 104 | 8 | NEW | 200000.00 | 2026-11-20 10:00 |

Given this data:

| Need | Result contract | Common Java representation |
| --- | --- | --- |
| Find order **101** by primary key | 0 or 1 | **Optional<OrderSummary>** |
| Find customer by unique email | 0 or 1 | **Optional<Customer>** |
| Find order by code required to exist | Exactly 1 per business rules; absence is an error | Object or business exception |
| List orders for customer **7** | 0 to many rows | **List<OrderSummary>** |
| List customer 7's orders, 20 per page | 0 to 20 rows/page | Custom **Page** or **Slice** |
| Export multi-million-row report | Large result set | Bounded batching or streaming |
| Check only whether an order exists | Boolean | **EXISTS** or bounded query |

**No record found** is normal when looking up an ID or listing rows, yet it can be a business error when a workflow requires an entity to exist. Decide at the service layer rather than letting a repository fabricate a dummy object when absent.

### 2.1. Reading by primary key vs. reading "the first row"

~~~sql
SELECT order_id, customer_id, status, total_amount, created_at
FROM purchase_order
WHERE order_id = 101;
~~~

Because **order_id** is a PRIMARY KEY, the database guarantees at most one matching row. If the ID does not exist, 0 rows return.

In contrast:

~~~sql
SELECT order_id, status
FROM purchase_order
WHERE customer_id = 7
LIMIT 1;
~~~

This is **not** a "read unique order" query. Customer 7 has three orders; **LIMIT 1** merely truncates to one arbitrary row without specifying which row when **ORDER BY** is missing. If business logic wants the latest order, specify a deterministic sort order:

~~~sql
SELECT order_id, status
FROM purchase_order
WHERE customer_id = 7
ORDER BY created_at DESC, order_id DESC
LIMIT 1;
~~~

Adding **order_id DESC** as a tiebreaker keeps ordering deterministic even when two orders share the same **created_at**.

## 3. Result contracts: 0, 1, or multiple rows

For an operation designed to return **at most one record**, handle each case:

| Rows found | Query by unique key | Query expected unique by business rule |
| ---: | --- | --- |
| 0 | Return `Optional.empty` or throw "not found" in service | Return empty or error per contract |
| 1 | Return the record | Return the record |
| 2 or more | Assumption violated or JOIN multiplied rows; investigate | Report non-unique data error; never silently take the first row |

For list queries, the sensible contract is an **empty `List`** when no rows match. Returning **null** for "no results" forces callers to handle two empty representations needlessly: **null** and **List.of()**.

### 3.1. Why shouldn't LIMIT 1 hide duplicate data?

An administrator looks up a user by **employee_code**, on a column lacking a UNIQUE constraint:

~~~sql
SELECT user_id, full_name
FROM app_user
WHERE employee_code = ?;
~~~

If two users share the code, adding **LIMIT 1** masks the data bug and returns an arbitrary user. The proper fix is:

1. Clarify whether employee codes must be globally unique or unique per tenant.
2. Add **UNIQUE(employee_code)** or **UNIQUE(tenant_id, employee_code)** per business rules.
3. Distinguish zero, one, and multiple matches during bug detection or data cleanup.
4. Clean up existing duplicates before enforcing the constraint.

To detect multiple matches without reading unbounded rows, you can use **LIMIT 2** and check for 0, 1, or 2 rows. However, **LIMIT 2** still does not replace a database unique constraint under concurrent writes.

### 3.2. One SQL row is not always one entity

This SQL can return multiple rows for the same order:

~~~sql
SELECT o.order_id, o.status, oi.product_id, oi.quantity
FROM purchase_order AS o
JOIN order_item AS oi ON oi.order_id = o.order_id
WHERE o.order_id = 101;
~~~

This assumes an **order_item** table with one row per item in the order. If order 101 has three items, the JOIN returns **three rows with `order_id = 101`** even though **purchase_order** has only one row 101.

Therefore, distinguish:

- **One SQL result row**: one row produced after a JOIN.
- **One order entity**: one parent row with a single business identity.
- **One aggregate containing many lines**: an order plus its list of `order_item`s, requiring appropriate grouping or separate reads.

Never call **getSingleResult()** on a one-to-many JOIN merely because `WHERE` filters to one order.

## 4. Reading one record with JDBC

### 4.1. Using PreparedStatement and Optional

With **order_id** as primary key, a repository can return **Optional<OrderSummary>**:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.Optional;

public final class OrderQueries {
    public record OrderSummary(
            long id,
            long customerId,
            String status,
            BigDecimal totalAmount,
            Instant createdAt
    ) {}

    public static Optional<OrderSummary> findById(
            Connection connection,
            long orderId
    ) throws SQLException {
        String sql = """
                SELECT order_id, customer_id, status,
                       total_amount, created_at
                FROM purchase_order
                WHERE order_id = ?
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, orderId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }

                OrderSummary order = mapOrder(rs);
                return Optional.of(order);
            }
        }
    }

    static OrderSummary mapOrder(ResultSet rs) throws SQLException {
        OffsetDateTime timestamp =
                rs.getObject("created_at", OffsetDateTime.class);

        return new OrderSummary(
                rs.getLong("order_id"),
                rs.getLong("customer_id"),
                rs.getString("status"),
                rs.getBigDecimal("total_amount"),
                timestamp.toInstant()
        );
    }
}
~~~

This snippet uses **Java 17+** (records and text blocks), JDBC, PostgreSQL, and a driver supporting **TIMESTAMPTZ** mapping to **OffsetDateTime**, such as pgJDBC. The method receives an existing **Connection**; the caller owns connection and transaction lifecycles.

Key steps:

1. **prepareStatement(sql)** creates a parameterized statement executor.
2. **setLong(1, orderId)** binds the ID to the first **?** rather than concatenating input into SQL.
3. **executeQuery()** returns a **ResultSet** containing the SELECT rows.
4. **rs.next()** advances the cursor and returns **false** when no rows remain.
5. When the first **rs.next()** is false, **Optional.empty()** cleanly expresses "not found."
6. When a row exists, map each column to a DTO and return **Optional.of(...)**.
7. **try-with-resources** closes **ResultSet** and **PreparedStatement**, even if mapping throws.

This reads one row because **order_id has a PRIMARY KEY**. If the query lacked uniqueness guarantees, check **a second `rs.next()`** before assuming uniqueness.

### 4.2. Reading an exact single row under business rules

Sometimes the app requires "an existing order must be found" and does not treat absence as normal. Keep the repository returning **Optional**, then translate to a domain exception in the service:

~~~java
OrderQueries.OrderSummary order =
        OrderQueries.findById(connection, requestedOrderId)
                .orElseThrow(() ->
                        new OrderNotFoundException(requestedOrderId));
~~~

**OrderNotFoundException** is a business exception defined by the application. Avoid returning an empty/zero-filled DTO when no row exists; that blurs "does not exist" with "exists with valid zero values."

Never turn every **SQLException** into "not found." **SQLException** can mean lost connectivity, timeouts, permission errors, or SQL syntax bugs—fundamentally different from an empty result.

### 4.3. Reading NULL columns intentionally

Suppose an optional column is added:

~~~sql
ALTER TABLE purchase_order
ADD COLUMN approved_by BIGINT NULL;
~~~

In JDBC, **getLong("approved_by")** returns **0** for SQL NULL because primitive **long** cannot hold null. To distinguish them, check **rs.wasNull()** immediately after the getter call:

~~~java
long approvedByValue = rs.getLong("approved_by");
Long approvedBy = rs.wasNull() ? null : approvedByValue;
~~~

Some drivers support **getObject("approved_by", Long.class)** for boxed types, though portability and exact mapping should be verified against your driver. For **VARCHAR**, **getString(...)** normally returns null on SQL NULL; for **NUMERIC**, **getBigDecimal(...)** can return null. Mappers must reflect column **NULLability** and Java contracts.

If a column declared `NOT NULL` frequently turns up null in Java, investigate schema/query/JOIN/mapping mismatches rather than masking the issue with an arbitrary default.

## 5. Reading a result set with JDBC

Reading multiple rows iterates over **ResultSet** until exhausted. Example listing a customer's orders:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

public final class CustomerOrderQueries {
    public static List<OrderQueries.OrderSummary> findByCustomer(
            Connection connection,
            long customerId
    ) throws SQLException {
        String sql = """
                SELECT order_id, customer_id, status,
                       total_amount, created_at
                FROM purchase_order
                WHERE customer_id = ?
                ORDER BY created_at DESC, order_id DESC
                """;

        List<OrderQueries.OrderSummary> result = new ArrayList<>();

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, customerId);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    result.add(OrderQueries.mapOrder(rs));
                }
            }
        }

        return result;
    }
}
~~~

**while (rs.next())** loops through each row. If the customer has no orders, the loop body does not execute and an **empty List** is returned, not null. Putting **ORDER BY** in SQL gives every caller an explicit, deliberate order.

With **customer_id = 7**, orders sort by **created_at descending**, then **order_id descending**; because orders 101 and 102 share the same timestamp, ID breaks the tie.

### 5.1. Why must sorting happen in SQL?

Without **ORDER BY**, SQL promises no row order. Even if a query happens to return rows in ID order today, adding an index or a different query plan tomorrow can scramble the order.

When results are paginated, sorting is even more critical: pages require a **deterministic total order**, ideally ending with a unique tiebreaker column for equal values.

### 5.2. Query only the columns needed

If a list screen shows only **order_id**, **status**, and **total_amount**, do not read every column or JOIN all detail tables unnecessarily. For example:

~~~sql
SELECT order_id, status, total_amount
FROM purchase_order
WHERE customer_id = ?
ORDER BY created_at DESC, order_id DESC;
~~~

A focused list DTO cuts network transfer and mapping overhead. Querying per use case is clearer and more efficient than always hydrating a massive aggregate only to discard most fields.

### 5.3. When reading the entire list no longer fits

A **List** buffers every row in application heap. Returning dozens of rows is simple and fine; returning millions can overwhelm heap and GC.

For large result sets, consider:

- **Pagination** so APIs bound rows per call.
- **Batch reads** for imports/exports or periodic jobs.
- **Streaming/cursors** to read and process row-by-row while DB resources remain open.
- **Database aggregation** when callers only need counts or sums rather than every detail row.

Never return a huge **List** from a repository expecting the controller to slice out 20 rows; you already paid query, transfer, and heap allocation costs beforehand.

## 6. Existence checks and counts differ from fetching records

When business logic only asks **"Does customer 7 have any order in status NEW?"**, loading an entire list and checking in Java wastes work.

PostgreSQL example:

~~~sql
SELECT EXISTS (
    SELECT 1
    FROM purchase_order
    WHERE customer_id = 7
      AND status = 'NEW'
) AS has_new_order;
~~~

**EXISTS** returns a boolean directly matching the question. Depending on the plan, the database can stop scanning as soon as one matching row is found.

If you need the **count of orders**:

~~~sql
SELECT COUNT(*) AS order_count
FROM purchase_order
WHERE customer_id = 7;
~~~

Counting and listing are different contracts. **COUNT(*)** returns one row with the count even when zero orders match (returning 0), whereas **SELECT ... WHERE customer_id=7** returns zero or many rows.

When using a JOIN, **COUNT(*)** counts *post-JOIN rows*, not parent entities. Joining orders with order items multiplies rows per order; consider **COUNT(DISTINCT o.order_id)** or counting the parent table directly depending on the question.

## 7. Pagination: bounding rows read

Data grows over time, so list APIs bound how many records each request reads. Two common patterns are **OFFSET pagination** and **keyset/cursor pagination**.

### 7.1. Pagination with LIMIT and OFFSET

~~~sql
SELECT order_id, customer_id, status, total_amount, created_at
FROM purchase_order
WHERE customer_id = 7
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 40;
~~~

This fetches at most **20 rows**, skipping the **first 40 rows** in the sort order. At 20 items per page, that is page 3 under 1-based indexing.

Keep in mind:

- Validate **pageSize > 0** and cap it at a sensible maximum such as 100 or 200 per system limits.
- Validate **offset >= 0** and guard **(pageNumber - 1) × pageSize** against integer overflow.
- Never allow users to pass raw SQL `ORDER BY` snippets directly. For dynamic sorting, map an **allowlist of fields** to controlled SQL fragments.
- With large offsets, the database still typically scans or discards many leading rows before returning the target page; this slows down on large tables.
- When rows are inserted or deleted between calls, items can repeat or be skipped as offsets shift.

**LIMIT** caps returned rows, yet does not guarantee minimal read work under every plan. Without an index matching WHERE/ORDER BY, the database may still scan and sort a huge set.

### 7.2. Keyset (cursor) pagination

When scrolling newest-to-oldest, rather than saying "skip 10,000 rows," say "fetch rows coming after the last record of the previous page."

First page:

~~~sql
SELECT order_id, customer_id, status, total_amount, created_at
FROM purchase_order
WHERE customer_id = 7
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
~~~

If the UI displays 20 rows, fetching **21 rows** reveals whether a next page exists while returning 20. Take **created_at** and **order_id** from the 20th row as the cursor.

Suppose the last displayed row is:

~~~text
created_at = 2026-11-20T09:00:00Z
order_id   = 101
~~~

Next page:

~~~sql
SELECT order_id, customer_id, status, total_amount, created_at
FROM purchase_order
WHERE customer_id = 7
  AND (
      created_at < TIMESTAMPTZ '2026-11-20 09:00:00+00'
      OR (
          created_at = TIMESTAMPTZ '2026-11-20 09:00:00+00'
          AND order_id < 101
      )
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 21;
~~~

Because sorting is descending on **created_at** and **order_id**, the **<** tuple condition advances to rows following the cursor. PostgreSQL also supports tuple comparison like **(created_at, order_id) < (?, ?)**, though syntax and NULL behavior must be checked if targeting other DBs.

In real Java apps, **bind cursor values as parameters**; literals are used here for readability. Include both timestamp and ID in the cursor because two orders can share the same `created_at`.

**Crucial requirement:** keyset pagination needs a stable sort key. If a sorted field can mutate while a user pages through, records can jump across pages. Keyset reduces OFFSET drift when new items appear at the top, **but does not automatically create a consistent snapshot across HTTP requests**.

### 7.3. Page, Slice, and total counts

If the screen displays **"Page 3 of 57"**, you typically need total counts via a separate `COUNT` query or another suitable technique.

If the screen only needs a **"Load more"** button, reading **pageSize + 1** to compute **hasNext** is usually enough and avoids counting the entire dataset on every request.

| Desired UI | Suggested contract | Trade-off |
| --- | --- | --- |
| Page numbers and total count | **Page(items, totalCount, pageNumber)** | Extra counting work; data can shift between the two queries |
| Infinite scroll, "load more" | **Slice(items, nextCursor)** | No total count needed; hard to jump directly to page N |
| Full report export | Batching / streaming | Must manage runtime and open resources |

Under concurrency, **SELECT COUNT(*)** and **SELECT list** at two instants can observe different data states. When strict consistency is required, design transaction/isolation or snapshot boundaries accordingly.

## 8. Mapping multiple rows into Java structures

Not every SQL row maps to a full entity. Common shapes include:

| Query type | Reasonable Java shape | Notes |
| --- | --- | --- |
| SELECT by primary key | **Optional<OrderSummary>** | Distinguishes 0 vs 1 |
| SELECT multiple orders | **List<OrderSummary>** | List may be empty |
| SELECT COUNT(*) | **long** | A count, not a List |
| SELECT EXISTS | **boolean** | No need to read full rows |
| SELECT GROUP BY status | **List<StatusCount>** | Each row is an aggregate bucket |
| SELECT JOIN order_item | **List<OrderLine>** or grouped aggregate | Multiple rows can belong to one order |
| SELECT millions of rows | Batched consumer or lifecycle-managed stream | Avoid buffering everything on heap |

Aggregate DTO example:

~~~java
public record StatusCount(String status, long count) {}
~~~

Mapping query:

~~~sql
SELECT status, COUNT(*) AS order_count
FROM purchase_order
WHERE customer_id = ?
GROUP BY status
ORDER BY status;
~~~

Each row is a **status group**, not an individual order. Name DTOs after the actual result shape to avoid confusion and keep APIs resilient as schemas evolve.

### 8.1. Avoid SELECT * in stable API layers

**SELECT \*** is handy for quick experiments, yet repository code should name columns deliberately:

- DDL changes can add sensitive or large columns that list views do not need.
- Extra columns increase transfer size and mapping cost.
- Multi-table JOINs can introduce duplicate column names and ambiguous mappings.
- Results feeding a DTO are best described by an explicit column list with clear aliases.

Not every use of **SELECT \*** is wrong; still, in persistence APIs needing stable contracts, explicit column selection is far easier to maintain.

## 9. Reading very large datasets: cursors and streaming

A query returning 1,000,000 orders strains memory if a method always allocates a **List** holding all results. Instead, iterate and pass each row to a **Consumer**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.function.Consumer;

public final class OrderExportQueries {
    public static void forEachByCustomer(
            Connection connection,
            long customerId,
            Consumer<OrderQueries.OrderSummary> consumer
    ) throws SQLException {
        String sql = """
                SELECT order_id, customer_id, status,
                       total_amount, created_at
                FROM purchase_order
                WHERE customer_id = ?
                ORDER BY created_at, order_id
                """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, customerId);
            ps.setFetchSize(500);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    consumer.accept(OrderQueries.mapOrder(rs));
                }
            }
        }
    }
}
~~~

**Note:** **setFetchSize(500)** is a hint to the driver, not a universal guarantee that only 500 rows are buffered at a time. With **pgJDBC**, cursor-based streaming normally requires **autoCommit = false**, a forward-only ResultSet, and specific driver settings. The snippet assumes the caller configured the connection/transaction appropriately; otherwise the driver may fetch the entire result set into memory.

### 9.1. Resource lifecycles are part of the contract

While iterating a **ResultSet**, resources remain open:

- Pooled connection.
- Driver Statement and ResultSet.
- Read transaction and database snapshot if held.
- Server-side cursor or database buffers.

Never return a **Stream** after closing the connection/result set and expect the caller to read it later. If an API returns a stream, define clearly who closes it, the transaction scope, and error handling. For exports, a **forEach** callback consuming data inside the resource scope is usually easier to manage safely.

Avoid holding streaming transactions open for many minutes on high-write systems, as long snapshots can impede row-version cleanup depending on the engine. Instead, chunk by ID or bounded cursor, write outputs incrementally, and release connections regularly.

### 9.2. Handling failures mid-stream

A stream can succeed for the first 100,000 rows and hit a connection drop on row 100,001. By then, the app may have streamed part of a response or written part of a file.

When designing exports:

1. Decide whether partial output is acceptable.
2. If an atomic final file is required, write to a temp file or staging area and publish only on completion.
3. For retries, define how to skip already-processed rows without duplicating them.
4. When underlying data mutates during export, define snapshot or consistency guarantees.

These are lifecycle and business-contract concerns, not solvable by `ResultSet.next()` loops alone.

## 10. Reading one record and result sets with JPA

JPA provides entity mapping rather than writing every **PreparedStatement** by hand. Example mapping **purchase_order**:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.OffsetDateTime;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrderEntity {
    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private OffsetDateTime createdAt;

    protected PurchaseOrderEntity() {}

    public Long getId() { return id; }
    public String getStatus() { return status; }
}
~~~

This is a simplified read mapping. Production applications must manage entity lifecycles, ID strategies if writing, provider/driver temporal compatibility, and how **customer_id** associations are modeled.

### 10.1. Reading by primary key with EntityManager.find

~~~java
PurchaseOrderEntity entity =
        entityManager.find(PurchaseOrderEntity.class, 101L);

if (entity == null) {
    // No matching record.
}
~~~

**find** takes a primary key and returns the entity if present, or **null** if absent. Wrap it with **Optional.ofNullable(...)** at the repository so services see a uniform contract.

Reads through `EntityManager` involve the **persistence context** and first-level cache; do not assume every `find` emits a SQL SELECT, or that cached entities automatically reflect external writes immediately.

### 10.2. getSingleResult and its exceptions

~~~java
import jakarta.persistence.TypedQuery;
import jakarta.persistence.NoResultException;
import jakarta.persistence.NonUniqueResultException;

TypedQuery<PurchaseOrderEntity> query = entityManager.createQuery(
        "SELECT o FROM PurchaseOrderEntity o " +
        "WHERE o.customerId = :customerId AND o.status = :status",
        PurchaseOrderEntity.class
);

query.setParameter("customerId", 7L);
query.setParameter("status", "PAID");

try {
    PurchaseOrderEntity one = query.getSingleResult();
    // Use single result.
} catch (NoResultException missing) {
    // No result found.
} catch (NonUniqueResultException duplicated) {
    // More than one result: violates single-record contract.
}
~~~

In JPA, **getSingleResult()** enforces exactly one result per query semantics: it throws **NoResultException** on zero matches and **NonUniqueResultException** on multiple matches. Only use `getSingleResult` above if business rules truly guarantee at most one PAID order for customer 7; normally a customer can have many PAID orders, so that contract would need revision.

Some Jakarta Persistence versions/providers offer methods returning a single result or null to avoid exception flow, though non-unique results must still be handled explicitly. When reading by primary key, **EntityManager.find** expresses intent more clearly.

### 10.3. getResultList for result sets

~~~java
import java.util.List;

List<PurchaseOrderEntity> orders = entityManager.createQuery(
        "SELECT o FROM PurchaseOrderEntity o " +
        "WHERE o.customerId = :customerId " +
        "ORDER BY o.createdAt DESC, o.id DESC",
        PurchaseOrderEntity.class
).setParameter("customerId", 7L)
 .setMaxResults(20)
 .getResultList();
~~~

**getResultList()** returns a list, which is empty when no rows match. **setMaxResults(20)** bounds returned rows. Always pair it with **ORDER BY** to avoid nondeterministic pages.

**setFirstResult(offset)** supports OFFSET pagination, with the same large-offset and shifting-data trade-offs. Queries combining `JOIN FETCH` over collections with paging must be checked carefully against your ORM: many providers load large row sets and paginate in memory with a warning.

### 10.4. Reading entities vs. DTOs

Managed entities trigger dirty checking, lazy loading, and extra associations. When a screen needs only ID, status, and total amount, **DTO projections** reduce overhead:

~~~java
public record OrderListItem(Long id, String status, BigDecimal total) {}
~~~

~~~java
List<OrderListItem> items = entityManager.createQuery(
        "SELECT new com.example.OrderListItem(" +
        "o.id, o.status, o.totalAmount) " +
        "FROM PurchaseOrderEntity o " +
        "WHERE o.customerId = :customerId " +
        "ORDER BY o.createdAt DESC, o.id DESC",
        OrderListItem.class
).setParameter("customerId", 7L)
 .setMaxResults(20)
 .getResultList();
~~~

This assumes **OrderListItem** resides in package **com.example** with a matching record constructor. In real code, use the actual fully qualified class name. JPQL queries **entity properties**, not SQL column names directly.

DTO projections are especially useful for read-only endpoints that do not need entity lifecycle management.

## 11. Relationship between reads and transactional consistency

A single SELECT reads valid data as of its execution point, yet **two consecutive SELECTs** within one business operation do not necessarily observe the same state if another writer commits in between.

Example:

1. Service SELECTs order **101**, seeing `status = NEW`.
2. Another transaction updates that order to `CANCELLED` and commits.
3. Service SELECTs line items of order 101.
4. Service combines both reads to build the API response.

Depending on isolation level and transaction boundaries, the service can stitch together data from different points in time. Under PostgreSQL's default **READ COMMITTED**, each statement gets its own snapshot at statement start. If business rules require a consistent view across multiple statements, use appropriate read transaction isolation or combine into a single query.

No single isolation level is always best. Higher levels add overhead, can trigger serialization conflicts needing retries, and increase lock/snapshot durations. Product catalog listings can usually tolerate minor changes; reads driving money transfers or state confirmations need stronger contracts.

### 11.1. Read-before-write is not automatically safe

A flow:

~~~text
SELECT available_stock
if stock >= quantity:
    UPDATE stock
~~~

can break when two concurrent requests read the same stock and both deduct. **Reading a record successfully** does not mean its value still holds when `UPDATE` executes.

Use appropriate concurrency control, such as:

- Conditional update **UPDATE ... WHERE available_stock >= ?**, checking affected rows.
- Row locking with **SELECT ... FOR UPDATE** inside an appropriate transaction.
- Optimistic locking with a version column, when suited.

While this lesson focuses on reading, this boundary shows that **fetching data** and **acting on data** must be designed with concurrency awareness.

## 12. Security and read authorization

A valid ID does not mean the caller is allowed to view the record. Account A might probe customer B's order IDs:

~~~sql
-- Filtering by ID alone can return another customer's order unless upper layers enforce permissions.
SELECT order_id, customer_id, status
FROM purchase_order
WHERE order_id = ?;
~~~

In multi-tenant or multi-user systems, queries generally add the authorized scope:

~~~sql
SELECT order_id, customer_id, status
FROM purchase_order
WHERE order_id = ?
  AND customer_id = ?;
~~~

This simple example restricts users to viewing orders matching their authenticated `customer_id`. Real systems may include admin, support, or shared roles; filter predicates must reflect actual business policies.

**Never take `customer_id` from a request body or query parameter and treat it as authenticated.** Access scope must come from verified identity, session/credentials, and authorization policies.

Likewise, **list reads** must filter in SQL by tenant or permission scope. Never load every customer's orders into Java and filter in memory, which risks leaks via logs, caches, pagination bugs, or shared memory.

### 12.1. Parameterized SQL does not replace authorization

**PreparedStatement** secures parameter passing against SQL injection when used properly. It does not determine which records a caller may read. Those are two separate layers solving different problems.

Also avoid exposing SQL errors, stack traces, or connection details in API responses. Operational logs should minimize personal data and sensitive row values.

## 13. Performance: reading the right rows and columns

Slow read paths can stem from:

- Filtering on columns lacking appropriate indexes.
- SELECTing excessive columns or JOINing unneeded tables.
- Deep OFFSET pagination over huge tables.
- Iterating rows in Java when only COUNT/EXISTS is needed.
- ORM N+1 query cascades when traversing associations.
- Buffering huge result sets in a `List`.
- Holding connection pools open too long with slow streams or long read transactions.

For listing customer orders:

~~~sql
SELECT order_id, customer_id, status, total_amount, created_at
FROM purchase_order
WHERE customer_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

Consider an index supporting both filter and sort order:

~~~sql
CREATE INDEX idx_order_customer_created_id
ON purchase_order (customer_id, created_at DESC, order_id DESC);
~~~

In PostgreSQL, **PRIMARY KEY** automatically creates a unique index; **FOREIGN KEY** on referencing tables does not automatically create an index. Indexing `(customer_id, created_at, order_id)` can help this query pattern, at the cost of storage and write overhead. Decide only after inspecting actual data and execution plans.

You can run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, status, total_amount, created_at
FROM purchase_order
WHERE customer_id = 7
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

**EXPLAIN ANALYZE** actually executes the SELECT to measure performance; run it only where safe regarding load and data. Inspect row estimates vs actuals, execution time, sort steps, index usage, and buffer hits/reads. Never assume an index is always faster across all data distributions.

### 13.1. N+1 queries when reading JPA associations

If a service loads 100 orders and each order triggers **order.getCustomer()**, the ORM may execute **1 + 100** queries. That is the **N+1 problem**.

Ways to address it depending on needs:

- **JOIN FETCH** when association cardinality and pagination allow.
- **DTO projections** fetching columns across joined tables in one query.
- **Batch fetching** or equivalent ORM fetch strategies.
- Reading IDs first and fetching related rows in batches.

Combining `JOIN FETCH` on a one-to-many collection with pagination can multiply rows and force in-memory limits. No single fetch option fits every endpoint; measure actual SQL emitted, row counts, and memory usage.

## 14. Read errors and handling abnormal outcomes

In production, reads can fail for many reasons:

| Situation | Symptom | Handling |
| --- | --- | --- |
| Record not found | First `rs.next()` returns false | `Optional.empty` or service business exception |
| Expected 1, got multiple | Non-unique query, `getSingleResult` fails | Fix model/constraints; never mask with `LIMIT 1` |
| SQL NULL in primitive column | `getLong` returns 0 | Use `wasNull()` or boxed type when nullable |
| Cannot obtain connection | `SQLException` | Monitor pool, DB, network; retry if policy allows |
| Query timeout | `SQLException` or provider error | Tune SQL/indexes; enforce query timeouts |
| Missing read permission | Database error or filtered rows | Verify authorization and DB grants |
| Column or type mismatch | `SQLException`, conversion error | Align DDL, queries, and DTOs |
| ResultSet already closed | Failure on subsequent read | Extract values before closing resources |
| Result set too large | High heap, GC pauses, or OOM | Pagination, streaming, batching |
| Data shifts during pagination | Duplicate or skipped items across pages | Keyset/snapshot, explicit consistency contract |

**Retrying read queries** can be safe on transient connection errors when side-effect-free, provided attempts, timeouts, and error metrics are bounded. A "read request" in an application might still record audits, increment counters, or call downstream services; never auto-retry an entire endpoint without checking side effects.

### 14.1. Closing resources by proper owner

If a repository **receives a `Connection` from outside**, it should close the statements and result sets it creates, leaving the caller to manage the connection. If the repository acquires the connection itself from a **DataSource**, it must close it (returning it to the pool), typically via `try-with-resources`.

Never close a connection managed by an outer transaction framework prematurely, and never let statements/result sets outlive a closed connection.

## 15. Hands-on exercises and self-check

### Exercise 1: single record or list?

Design method signatures for:

1. **findById(101)** where `order_id` is PRIMARY KEY.
2. **findByCustomerId(7)**.
3. **countByCustomerId(7)**.
4. **existsOpenOrder(7)** needing only whether a NEW order exists.

**Suggested answers:** **Optional<Order>**, **List<OrderSummary>**, **long**, and **boolean**. When a customer has no orders, an empty list and count = 0 are normal results.

### Exercise 2: counting JOIN rows

Order 101 has three line items. How many rows does a query joining `purchase_order` with `order_item` `WHERE order_id = 101` return?

**Hint:** usually **three rows**, one per `order_item`, assuming all three satisfy the JOIN. That does not mean three order 101s exist. To construct one `Order` object containing its lines, group by `order_id` or use controlled parent–child queries.

### Exercise 3: duplicate data

A query by `employee_code` should return at most one person, yet currently returns two. Should you add `LIMIT 1`?

**Hint:** Do not treat `LIMIT 1` as a fix. Clarify uniqueness rules, clean up duplicate data, and add a properly scoped `UNIQUE` constraint. While detecting issues, read up to two rows to flag non-unique results.

### Exercise 4: NULL and JDBC

`approved_by` allows NULL. Calling **getLong("approved_by")** returns 0. Does that prove the approver's ID is 0?

**Hint:** No. Call **wasNull()** immediately after `getLong`, or use a driver-supported boxed read.

### Exercise 5: unstable result pages

An API executes:

~~~sql
SELECT order_id, status
FROM purchase_order
WHERE customer_id = ?
LIMIT 20 OFFSET 20;
~~~

Why can the same query return different rows after adding an index or inserting new orders?

**Hint:** Missing `ORDER BY` means no guaranteed ordering. Even with `ORDER BY`, `OFFSET` shifts when rows are inserted or deleted between calls. Use a deterministic sort order and keyset pagination when appropriate.

### Exercise 6: writing an existence-only query

Requirement: determine whether customer 7 has any `PAID` order. Write SQL returning only a boolean.

~~~sql
SELECT EXISTS (
    SELECT 1 FROM purchase_order
    WHERE customer_id = 7 AND status = 'PAID'
) AS has_paid_order;
~~~

This expresses intent directly without loading all PAID orders into Java memory.

### Exercise 7: choosing an export strategy

You need to export 5 million orders to a file. Why shouldn't you use **List<Order> findAll()**?

**Hint:** `List` retains the entire result in heap, risking OOM. Chunk via keyset/cursor or stream with controlled transactions, driver fetch size, and resource lifecycles; define how mid-export failures are handled.

## 16. Takeaways

**Reading one record** usually targets a primary or unique key with a **0 or 1** contract; in Java, **Optional<T>** expresses "not found" cleanly. When business rules require **exactly one**, handle both zero and more-than-one matches. **Reading a result set** returns multiple rows, typically as a possibly empty **List<T>**, or a batched/streamed process for large datasets.

In JDBC, **ResultSet.next()** tells whether another row exists, and **try-with-resources** closes resources cleanly. In JPA, **EntityManager.find**, **getSingleResult**, and **getResultList** carry distinct semantics that must match query contracts. For lists, always specify **ORDER BY**, bound row counts, paginate, and enforce read authorization; across multiple queries, account for transactional consistency.

A reliable Java persistence layer returns **the exact data shape the business needs**, separates "not found" from infrastructure errors, avoids over-fetching, and protects integrity under concurrent updates.
