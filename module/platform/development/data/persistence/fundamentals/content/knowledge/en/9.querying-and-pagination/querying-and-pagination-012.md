# Distinguishing Convenient Query APIs from Actual Access Cost

## 1. How Much Work Can One Line of API Do?

In a Java application, a developer can read a list of orders in one short call:

~~~java
List<OrderEntity> orders = orderRepository.findAll();
~~~

This syntax is readable and convenient, yet **one line of Java does not equal a cheap operation**. Behind that call may lie SQL execution, network transfer, table and index page reads, instantiating thousands of entities, persistence context management, and additional queries triggered when code touches lazy relationships.

Conversely, a longer SQL query with exact filters, tight projection, and a matching index can perform far less work than a terse API returning an entire table.

This lesson sits in the **Querying and Pagination** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module aims to teach persistent data storage and Java persistence boundary design, spanning schemas, queries, indexes, transactions, isolation, concurrency control, and performance. Here, the focus is **distinguishing programming-interface convenience from actual data-access cost**.

After this lesson, you will be able to:

1. Look at a JDBC, JPA, or Spring Data call and identify the data operations *likely* to occur.
2. Separate **database round trips**, **rows read/returned**, **bytes transferred**, **Java memory**, and **database work**.
3. Recognize N+1 queries, over-fetching columns, in-memory filtering, unintended page counts, and row-multiplying JOINs.
4. Pick the right API for single-record reads, small lists, paginated lists, existence checks, and large datasets.
5. Inspect ORM-generated SQL, use **EXPLAIN (ANALYZE, BUFFERS)**, and check operational metrics to test hypotheses.
6. Propose measurable fixes while preserving consistency, access controls, and business semantics.

## 2. Running Example: Order Screen

A system has **purchase_order**, **customer**, and **order_item** tables. Each order belongs to a customer and can contain multiple product lines. An admin screen needs only the 20 most recent paid orders for a tenant, displaying order ID, customer name, total amount, and creation date on each row.

Simplified PostgreSQL schema:

~~~sql
CREATE TABLE customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id   BIGINT NOT NULL,
    full_name   VARCHAR(200) NOT NULL,
    email       VARCHAR(255) NOT NULL,
    UNIQUE (tenant_id, customer_id)
);

CREATE TABLE purchase_order (
    order_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    customer_id  BIGINT NOT NULL,
    status       VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    internal_note TEXT,
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer(tenant_id, customer_id)
);

CREATE TABLE order_item (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id      BIGINT NOT NULL REFERENCES purchase_order(order_id),
    product_code  VARCHAR(64) NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

This schema is for illustration; real systems need status checks, amount checks, deletion policies, and appropriate tenant constraints. Examples assume **order_id** is a globally unique database-generated key, while **tenant_id** always comes from an authorized identity.

The screen requirement translates into SQL:

~~~sql
SELECT
    o.order_id,
    c.full_name,
    o.total_amount,
    o.created_at
FROM purchase_order AS o
JOIN customer AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = ?
  AND o.status = 'PAID'
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 20;
~~~

This SQL tells the database precisely how to **filter rows**, **join data**, **sort**, and **return at most 20 records**. With matching indexes and data distribution, the database can execute it efficiently. Still, from SQL alone you cannot conclude fast or slow without inspecting the execution plan and real data.

## 3. Hidden Cost Layers Behind an API

A repository call can pass through many stages:

~~~mermaid
flowchart LR
    API["Java API / Service"] --> ORM["ORM or JDBC"]
    ORM --> DRIVER["Driver / Connection"]
    DRIVER --> DB["Database Executor"]
    DB --> STORAGE["Tables / Indexes / Buffer Cache"]
    DB --> DRIVER
    DRIVER --> MAP["DTO / Entity Mapping"]
    MAP --> RESPONSE["JSON / API Result"]
~~~

Cost dimensions to separate:

| Cost type | Question to ask | Measurement signal |
| --- | --- | --- |
| **Round trips** | How many DB trips does each operation make? | Statement count, command executions, network latency |
| **DB CPU** | How much filtering, joining, grouping, or sorting does DB perform? | Query time, plan nodes, CPU |
| **I/O and buffer cache** | How many pages/buffers must DB read? | EXPLAIN BUFFERS, cache hit, disk reads |
| **Rows examined** | How many rows must DB scan before producing results? | Actual rows, rows removed by filter |
| **Rows returned** | How many rows cross the driver? | Row count, result size |
| **Row width** | Are wide or sensitive unneeded columns read? | Bytes transferred, row width |
| **Java mapping** | How many objects/collections are allocated? | Allocations, heap, GC |
| **Resource lifecycle** | How long does query/cursor/transaction hold a connection? | Connection pool wait, active sessions |
| **Concurrency impact** | Does the query hold locks or long snapshots? | Wait events, lock waits, long transactions |

**SQL length**, **lines of Java**, and **repository method names** do not directly reveal these costs. For example, one call might emit **1 SQL query returning 200,000 rows**, whereas three small queries might touch far less data. Inspect both call counts and per-call work.

### 3.1. End-to-End Cost Is More Than DB Execution Time

API response time can be approximated as:

~~~text
Total time ≈ connection wait
           + round trip to DB
           + DB execution and data reads
           + network result transfer
           + Java object mapping
           + business logic and JSON serialization
~~~

This is an analytical breakdown, not an exact formula since stages can overlap, buffer, or run asynchronously. Therefore, a fast **EXPLAIN** does not prove the endpoint is fast: the endpoint might still load extra relationships, serialize huge payloads, or stall waiting on the connection pool.

## 4. Convenient API #1: `findAll()` and Filtering in Java

Suppose a developer writes:

~~~java
List<OrderEntity> paidOrders = orderRepository.findAll()
    .stream()
    .filter(o -> o.getTenantId().equals(authorizedTenantId))
    .filter(o -> o.getStatus() == OrderStatus.PAID)
    .sorted(
        Comparator.comparing(OrderEntity::getCreatedAt)
            .thenComparing(OrderEntity::getId)
            .reversed()
    )
    .limit(20)
    .toList();
~~~

The code looks like "filter, sort, take 20" cleanly in Java. Yet **`findAll()` already pulled entities from the store before the Java stream ran**. If the table holds 1 million orders, the app may load massive volumes just to keep 20.

Consequences can include:

- Transferring vast rows and columns over the network.
- Instantiating many entities, increasing heap and GC pressure.
- Managing many objects in the persistence context inside a JPA session.
- Stretching endpoint latency and connection hold times.
- Pulling other tenants' rows into application memory even if filtered out afterward; this is a security-boundary issue, not merely performance.

The right solution for the use case is **pushing filtering, sorting, and limits into the query**:

~~~sql
SELECT order_id, total_amount, created_at
FROM purchase_order
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

If customer names are needed, add a tenant-scoped JOIN as in section 2 and select only display columns.

**Acceptable exceptions:** when the dataset is already tightly bounded, fits cleanly in memory, or a simple filter runs over the 20 already-fetched rows, Java streams fit well. What matters is checking **what dataset gets loaded before the stream runs**.

## 5. Convenient API #2: Relationship-Rich Entities and N+1 Bugs

### 5.1. Lazy Loading Defers Reads, Without Eliminating Cost

Suppose an entity defines an association:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_order")
public class OrderEntity {
    @Id
    @Column(name = "order_id")
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private CustomerEntity customer;

    // status, totalAmount, createdAt, and accessors omitted.
}
~~~

This is an abbreviated mapping example; the app must define **CustomerEntity** and configure appropriate tenant boundaries. **`FetchType.LAZY`** expresses a hint to defer loading the association per provider capabilities; it is not a promise that extra queries will not fire.

A loop like:

~~~java
List<OrderEntity> orders = repository.findTop20ByTenantIdOrderByIdDesc(tenantId);

for (OrderEntity order : orders) {
    String name = order.getCustomer().getFullName();
    // Write customer name to DTO.
}
~~~

can cause the ORM to issue:

~~~text
1 query reading the 20-order list
+ multiple queries reading customers on getCustomer()
= N+1 (or near N+1) scenario
~~~

The exact count of extra queries depends on first-level/second-level caches, whether orders share customers, batch fetching, and fetch plans. Never assume **exactly 21 queries** for every dataset; the pattern to spot is **association queries scaling with parent row count**.

### 5.2. Ways to Address N+1

| Approach | Fits when | Things to check |
| --- | --- | --- |
| **DTO projection + JOIN** | List displays only a few fields from two tables | Row counts, lean column list |
| **JOIN FETCH / EntityGraph** | Need entities and specific associations in ORM | Does it multiply rows? Compatible with pagination? |
| **Batch fetching** | Many lazy associations loaded in chunks | Actual query counts, batch size, and memory |
| **Fetch IDs then batch-load related** | Want explicit two-step control | Must preserve matching IDs and ordering |

Example SQL projection for a list:

~~~sql
SELECT o.order_id, c.full_name, o.total_amount
FROM purchase_order AS o
JOIN customer AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 20;
~~~

Joining many orders to **one customer** normally yields one row per order when FKs hold. However, **joining from orders to an `order_item` collection** multiplies rows by line count and needs different handling.

### 5.3. Do Not Fix N+1 by Eagerly Fetching Every Collection

If an order has 10 lines and a customer has 5 addresses, `JOIN FETCH` on both collections can generate far more intermediate rows than original orders. Paginating entities with collection fetch joins can even push the ORM into in-memory pagination or warnings depending on provider/settings.

Pick a fetch plan matching **the data actually required by the use case**. A screen displaying 20 orders and customer names should not automatically load all line items, status histories, or addresses.

## 6. Convenient API #3: `Page` May Trigger a COUNT Query

In Spring Data JPA, a repository can declare:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<OrderEntity, Long> {
    Page<OrderEntity> findByTenantIdAndStatus(
        Long tenantId,
        OrderStatus status,
        Pageable pageable
    );
}
~~~

**`Page<T>`** suits screens needing **total records** and **total pages**. To provide those numbers, the framework **may execute an extra COUNT query** alongside the data query. In certain situations it may skip or optimize away the count depending on implementation and context; observe the actual SQL.

Conceptually equivalent SQL pair:

~~~sql
-- Current page data
SELECT order_id, status, created_at, total_amount
FROM purchase_order
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 40;

-- Count all matching rows
SELECT COUNT(*)
FROM purchase_order
WHERE tenant_id = ?
  AND status = 'PAID';
~~~

A short COUNT query can still process huge row counts or complex JOIN predicates. Even having an index does not guarantee COUNT is constant-time or free.

### 6.1. When to Use `Slice` Instead of `Page`?

If the screen only has a **"Load more"** button without total page counts, **`Slice<T>`** may fit better:

~~~java
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Pageable;

Slice<OrderEntity> findSliceByTenantIdAndStatus(
    Long tenantId,
    OrderStatus status,
    Pageable pageable
);
~~~

This illustrates a Spring Data repository method shape. **`Slice`** focuses on the current slice and whether another page follows, typically fetching one extra row to compute **`hasNext`** without a total COUNT. Detailed SQL behavior varies by version and query declaration.

| UI requirement | Suggested API | Costs to weigh |
| --- | --- | --- |
| Display "Page 3 / 120" | `Page<T>` | May need COUNT |
| Display only "Load more" | `Slice<T>` or custom cursor | Usually avoids total COUNT |
| Scroll very long lists | Keyset/cursor | Requires sort keys and seek conditions |
| Fetch fixed top 20 records | `List<T>` with LIMIT | No total count needed |

**Note:** picking `Slice` does not automatically turn deep `OFFSET` into keyset. If `Pageable` executes via `LIMIT/OFFSET`, OFFSET drawbacks remain.

### 6.2. COUNT Can Also Miscount Due to JOINs

Suppose each order has many lines. The query:

~~~sql
SELECT COUNT(*)
FROM purchase_order AS o
JOIN order_item AS i ON i.order_id = o.order_id
WHERE o.tenant_id = ?;
~~~

counts **post-JOIN rows**—usually qualifying order-item lines, not distinct orders. To count orders having at least one line, use **`EXISTS`** or **`COUNT(DISTINCT o.order_id)`** per intent; each has different plans and costs.

When a `Page` API uses custom JOIN queries, verify **`countQuery`** and the data query share identical filters, rather than checking only the returned page items.

## 7. Convenient API #4: Single-Record Reads and Existence Checks

### 7.1. `findById` Does Not Have Uniform Cost on Every Call

In JPA, repository **`findById(id)`** typically looks up by primary key. If the entity already sits in the persistence context, no new SELECT may fire; otherwise, the provider hits the database. Caches, mappings, and provider settings govern actual query counts.

Similarly, **`getReferenceById(id)`** may return an uninitialized proxy/reference. Touching a non-identifier property can trigger a SELECT, and in some cases throw an exception if the entity does not exist. **Obtaining a reference does not mean data was loaded or verified to exist.**

Therefore, when reviewing code, inspect **how the return value is used**, rather than stopping at the initial method name.

### 7.2. EXISTS Often Fits Better Than Loading an Entity

If business logic only asks "Does this order exist in the caller's tenant?", there is no need to load the full entity:

~~~sql
SELECT EXISTS (
    SELECT 1
    FROM purchase_order
    WHERE tenant_id = ?
      AND order_id = ?
) AS present;
~~~

Compare:

~~~java
// May load an entire entity just to check existence.
boolean present = repository.findById(orderId).isPresent();
~~~

In multi-tenant systems, bare **`findById(orderId)`** also lacks permission scoping; use a query scoped by **`authorizedTenantId`**. Using `EXISTS` lets the DB stop on the first matching row and skips entity mapping, though performance should still be measured.

If you need **the record itself** immediately afterward, reading the entity once may beat running `EXISTS` followed by a second `SELECT`. Do not micro-optimize individual calls while ignoring the wider business flow.

### 7.3. Read-Then-Write: Query Count and Concurrency Control

A flow like:

~~~text
SELECT whether booking code exists?
If not, INSERT new booking code.
~~~

does not guarantee uniqueness under concurrent writes. Two transactions can both see "does not exist" and then both `INSERT`. Enforce a **`UNIQUE` constraint** and handle conflicts cleanly; an `INSERT` with conflict handling can remove an unsafe pre-read round trip.

Persistence performance tuning must preserve **transactional correctness**, not just shrink statement counts.

## 8. Projection: Rich Entities vs. Small DTOs

An entity often carries many columns and associations to serve diverse operations. A list screen may need only order ID, total amount, and timestamp.

~~~sql
-- Loads all order columns:
SELECT *
FROM purchase_order
WHERE tenant_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 20;

-- Loads only list-view data:
SELECT order_id, total_amount, created_at
FROM purchase_order
WHERE tenant_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

The second statement skips **`internal_note`**, cutting transferred data, mapping work, and risks of leaking sensitive fields into DTOs/logs. Depending on indexes, it can also unlock better scan plans.

A Java DTO:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

public record OrderListItem(
    long orderId,
    BigDecimal totalAmount,
    Instant createdAt
) {}
~~~

Repositories can map rows directly into DTOs instead of always instantiating full managed entities. In JPA, use **constructor projections**, framework interface projections, or dedicated DTO queries.

### 8.1. Projection Does Not Automatically Make a Query Cheap

A SQL query selecting three columns can still:

- Scan and filter millions of rows when `WHERE` lacks an index.
- Sort a huge set to extract the top 20 rows.
- Execute expensive multi-table JOINs.
- Evaluate costly expressions or functions per row.
- Fetch table heap pages when MVCC visibility prevents an index-only scan.

Thus **picking fewer columns is a targeted optimization**, yet you still must inspect execution plans. Never deduce query speed from column count alone.

### 8.2. Why Can `SELECT *` Break API Contracts?

When new columns are added to a table or sensitive fields exist, **`SELECT *`** pulls unexpected data into layers never designed to handle it. In JOINs, two tables sharing column names can confuse mappers if aliases are omitted.

At persistence boundaries, an explicit SELECT list and use-case-specific DTOs reduce schema coupling and simplify role-based read controls.

## 9. JOINs and Actual Result Size

A JOIN query does not just add compute cost; it can also inflate **output row counts**.

Suppose a page holds 20 orders, each with 5 `order_item` rows:

~~~sql
SELECT o.order_id, o.created_at, i.product_code
FROM purchase_order AS o
JOIN order_item AS i ON i.order_id = o.order_id
WHERE o.tenant_id = ?
ORDER BY o.created_at DESC, o.order_id DESC
LIMIT 20;
~~~

**`LIMIT 20`** here caps at **20 post-JOIN rows**, not 20 distinct orders. With 5 lines per order, 20 joined rows represent only a handful of orders. This is a **pagination-semantics bug**, not merely a performance issue.

To paginate 20 orders first and then load details, use a two-step approach:

~~~sql
-- Step 1: select 20 orders in deterministic order.
SELECT order_id, created_at
FROM purchase_order
WHERE tenant_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 20;

-- Step 2: fetch lines for those selected order_ids
-- (app binds ID list safely via SQL array/parameter).
SELECT order_id, product_code, quantity
FROM order_item
WHERE order_id = ANY (?);
~~~

**`ANY(?)`** is PostgreSQL syntax for binding a SQL array parameter; raw JDBC does not automatically bind `List<Long>` directly. Create a **`java.sql.Array`** or use framework/driver binding helpers.

You can also use a CTE to select orders first and then join, remembering to distinguish **parent-row limits** from **result-row limits**.

### 9.1. JOINs Can Blow Up Independent Collections

A customer with 3 addresses and 5 orders produces **3 × 5 = 15 rows** when joining both collections simultaneously. Adding order line items multiplies intermediate rows even further.

When the screen only needs address and order counts, compute aggregates separately, use subqueries, or tailor DTOs rather than loading a Cartesian product and deduplicating in Java.

## 10. OFFSET vs. Keyset: Same Return Shape, Different Cost

### 10.1. OFFSET Is Easy to Use

~~~sql
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 10000;
~~~

With large OFFSETs, the database can read and discard huge numbers of rows before returning the final 20. Passing **`pageNumber = 501`** in Java looks no costlier than **`pageNumber = 2`**, yet DB work can differ dramatically depending on the plan.

Besides cost, INSERTs/DELETEs between requests shift offset positions, causing duplicates or omissions across pages.

### 10.2. Keyset Resumes After the Last Row's Key

With ordering:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

the next-page query uses the previous page's last-row cursor:

~~~sql
SELECT order_id, created_at, total_amount
FROM purchase_order
WHERE tenant_id = ?
  AND (created_at, order_id) < (?, ?)
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

In PostgreSQL, both columns are NOT NULL, so tuple comparison matches DESC/DESC order. **The cursor must include both `created_at` and `order_id`** since multiple rows can share timestamps. With ASC or mixed directions, adjust the seek predicate accordingly—never change only `ORDER BY`.

Keyset shines when scrolling sequentially through large sets. In exchange, it does not naturally jump straight to page 501 without extra state, and requires managing cursors, filters, sorting, and permissions.

**Keyset does not automatically create an immutable snapshot** across requests; new records or sort-key updates can still affect results. For point-in-time report exports, design appropriate snapshots or versioned datasets.

## 11. JDBC: Reading Only Needed Data and Resources

The snippet below uses **Java 17+**, PostgreSQL, and pgJDBC. It fetches at most **`pageSize`** paid orders for the authorized tenant, returning only three fields. Column **`created_at`** is **`TIMESTAMPTZ`**, read as **`OffsetDateTime`** and converted to **`Instant`**.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.util.ArrayList;
import java.util.List;

public final class OrderListingQuery {
    public record OrderRow(long id, java.math.BigDecimal amount, Instant createdAt) {}

    public List<OrderRow> listPaid(
            Connection connection,
            long authorizedTenantId,
            int pageSize
    ) throws SQLException {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be 1..100");
        }

        String sql = """
            SELECT order_id, total_amount, created_at
            FROM purchase_order
            WHERE tenant_id = ?
              AND status = 'PAID'
            ORDER BY created_at DESC, order_id DESC
            LIMIT ?
            """;

        List<OrderRow> rows = new ArrayList<>();

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, authorizedTenantId);
            ps.setInt(2, pageSize);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    OffsetDateTime createdAt =
                            rs.getObject("created_at", OffsetDateTime.class);
                    rows.add(new OrderRow(
                        rs.getLong("order_id"),
                        rs.getBigDecimal("total_amount"),
                        createdAt.toInstant()
                    ));
                }
            }
        }

        return rows;
    }
}
~~~

This snippet illustrates a first-page query; a multi-page API needs cursors/offsets and a consistency contract. **`Connection`** is caller-managed; `try-with-resources` closes only the statement and result set created by the method.

Cost-shaping decisions:

- Tenant and status filters execute **in the database**.
- **`LIMIT`** caps returned rows.
- **`SELECT`** projects only required DTO fields.
- **`ORDER BY`** includes a unique ID for deterministic ordering.
- **`PreparedStatement`** binds values rather than concatenating user input into SQL.
- **`ResultSet`** is consumed immediately while resources remain open.

This structure makes costs far more predictable on large lists; it does not guarantee index usage or specific latencies. Measure on representative data and environments.

## 12. Streaming and Fetch Size: Not Always Cheaper

An API returning **`Stream<OrderEntity>`** or iterating a JDBC **`ResultSet`** sequentially avoids collecting all rows into a `List`. That saves memory **only if the driver fetches in batches and the consumer processes rows immediately**. Yet streaming has its own costs:

- Connections stay pinned throughout the read.
- Long read transactions hold snapshots and can hinder version cleanup (DB-dependent).
- Slow consumers extend DB resource hold times.
- Mid-stream failures can occur after part of the output has been processed.
- Some drivers buffer entire results despite a streaming API surface.

In pgJDBC, cursor-based fetching typically requires **`autoCommit = false`**, forward-only `ResultSet`, and a positive fetch size; details depend on the driver. Calling **`setFetchSize(500)`** is a driver-level hint/configuration, not a guarantee every DB ships exactly 500 rows per trip.

### 12.1. When to Use List, Slice, Cursor, or Stream?

| Read pattern | Pros | Risks or costs |
| --- | --- | --- |
| Small `List` with `LIMIT` | Simple, resources close quickly | Must cap `LIMIT` |
| `Page` | Includes total page counts | May incur `COUNT` |
| `Slice` | Fits "Load more" | May still rely on `OFFSET` |
| Keyset | Scales cleanly to deep pages with matching sort/index | No arbitrary page jumps; must manage cursors |
| DB Stream/cursor | Avoids holding all rows in heap when configured properly | Pins connections/transactions; requires strict closing |
| Batch processing | Releases resources between chunks | Must handle retries, gaps/duplicates, and consistency |

No single API wins everywhere. Start from data size, business requirements, and resource budgets.

## 13. Reading EXPLAIN to See the Real Work

In PostgreSQL, inspect the query plan:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total_amount, created_at
FROM purchase_order
WHERE tenant_id = 10
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

**`EXPLAIN (ANALYZE, BUFFERS)`** executes the query to measure it, so run it in an appropriate environment and window to avoid unexpected load. Watch for:

1. **Scan type:** Sequential Scan, Index Scan, or Index Only Scan? An existing index does not force the planner to pick it.
2. **Estimated vs. actual rows:** wide gaps suggest stale statistics or unmodeled data skew.
3. **Rows Removed by Filter:** how many rows were read only to be discarded?
4. **Sort:** is it sorting a large set, or reading directly in index order?
5. **Buffers:** how many pages came from cache vs. disk I/O?
6. **Join nodes:** input/output row counts per join; is fan-out multiplying rows?
7. **Timing:** per-node and total execution times under the test conditions.

A candidate index for the common read path:

~~~sql
CREATE INDEX idx_order_tenant_status_time_id
ON purchase_order (tenant_id, status, created_at DESC, order_id DESC);
~~~

When queries frequently filter by **`tenant_id`** and **`status`**, then sort by **`created_at, order_id`**, this index lets the DB seek the matching range in order. Yet it adds write and storage cost; queries without `status` may need a different index strategy.

To support projections, PostgreSQL can add **`INCLUDE (total_amount)`**:

~~~sql
CREATE INDEX idx_order_listing_cover
ON purchase_order (tenant_id, status, created_at DESC, order_id DESC)
INCLUDE (total_amount);
~~~

Covering indexes **can** enable Index Only Scans when MVCC/visibility-map conditions permit; avoiding main-table fetches is never guaranteed. The two `CREATE INDEX` statements above are **illustrative alternatives to compare**, not a recommendation to create both simultaneously.

### 13.1. One EXPLAIN Is Not the Final Verdict

A query's plan can change completely when:

- One tenant has 100 orders vs. another with 10 million orders.
- `status = PAID` covers most rows vs. `status = CANCELLED` being rare.
- Caches were just warmed vs. cold data.
- Database settings, statistics, indexes, or engine versions change.
- Concurrent transactions and shared system resources contend.

Measure **across representative parameter sets**, including both tiny and huge tenants, and correlate findings with real endpoint latency.

## 14. Observing ORM SQL and Measuring in the Java Layer

With JPA/Spring Data, the first step to understanding cost is **knowing the exact SQL emitted**. Enable SQL logging and statistics in suitable dev/test environments; never leak sensitive data or secret parameters into unauthorized logs.

Useful metrics:

| Metric | What issue does it expose? |
| --- | --- |
| **SELECTs per request** | N+1, extra COUNTs, redundant queries |
| **Rows returned per request** | Over-fetching, row-multiplying JOINs |
| **p50 / p95 / p99 latency** | Typical latency and tail degradation under load |
| **Connection pool wait time** | Pool exhaustion or overly long connection holds |
| **Query execution time** | Slow SQL, indexes, or DB contention |
| **Heap allocation and GC** | Oversized entity/DTO graphs or unbounded Lists |
| **Rows examined / buffer reads** | DB scanning far more than returned |
| **Timeouts and retry rates** | Unstable queries amplifying system load |

A practical measurement workflow pins a fixed request, logs **SQL count + row count + duration**, applies a single design change, and re-runs under matching data and load. Example:

~~~text
Before: fetch entities and lazily access customer per order
After:  DTO projection joining customer
Measure: SELECT count, row count, p95 latency, memory allocations
~~~

Never declare "optimization succeeded" merely because code got shorter or SELECT count dropped if the endpoint slowed down due to a massive JOIN. Optimize **end-to-end cost and correctness**.

### 14.1. Watch Out for Caching Effects

JPA's first-level cache can satisfy repeated entity reads within a persistence context without emitting new SELECTs. Second-level or application caches also reduce DB hits, while introducing **staleness**, invalidation, memory, and tenant-isolation questions.

When benchmarking, separate cold cache from warm cache. Tests running inside the same transaction that seeded data fail to reflect real production request behavior.

### 14.2. Use Tests Purposefully

Tests can assert semantic correctness—**exact row counts, order, tenant scope**—and check cost invariants such as query counts not growing linearly with record counts. Avoid brittle assertions on exact query counts tied to ORM internals unless that is an explicit managed performance contract.

A test with 3 orders will not expose issues that surface at millions of rows. Evaluate performance with representative data volumes, distributions, controlled cache state, concurrency, and realistic data slices.

## 15. Authorization, Transactions, and Reliability Are Part of Real Cost

An "optimization" is acceptable only if it preserves business boundaries.

### 15.1. Enforce Authorization Inside the Query

~~~sql
-- Wrong if the API may only read the caller's tenant:
SELECT *
FROM purchase_order
WHERE status = 'PAID';

-- Appropriate for the authenticated scope:
SELECT order_id, status, total_amount
FROM purchase_order
WHERE tenant_id = ?
  AND status = 'PAID';
~~~

Reading all tenants into Java and filtering afterward sends unauthorized data across connections, memory, and potentially caches, logs, and serializers. Returning the right JSON at the end does not erase exposure in earlier layers.

**`PreparedStatement`** blocks SQL injection in value positions, yet does not verify whether a client-supplied `tenant_id` is authorized.

### 15.2. Splitting Queries Can Alter Consistency

Suppose two steps load 20 orders and then load their line items. Another transaction can modify orders or lines between the two SELECTs. When a use case requires a consistent snapshot, design matching transaction/isolation boundaries or an alternative read shape.

Under PostgreSQL's default **`READ COMMITTED`**, two statements in the same ordinary transaction can still read different snapshots. Higher isolation changes that behavior at its own cost and retry semantics. Never optimize round trips by silently weakening a use case's consistency guarantees.

### 15.3. Timeouts and Retries Have a Price

Slow queries pin connections and raise pool wait times. Unbounded retries amplify load on an already struggling database. Set timeouts, cap retries on appropriate transient errors, and monitor failure rates.

If a read operation carries side effects such as writing audit rows or calling other services, never assume retrying the whole operation is harmless. Distinguish **retrying a safe SELECT** from **retrying a state-mutating workflow**.

## 16. Workflow for Picking an API Based on Real Needs

Walk through these questions before picking a repository method:

1. **Data contract:** need 0/1 row, a small list, a counted `Page`, or a huge stream?
2. **Authorization filters:** where are tenant, user, and roles applied, and are they enforced in SQL?
3. **Projection:** which columns are actually needed, and do you truly need managed entities?
4. **Relationships:** will lazy properties be touched after fetching? Does a JOIN yield one or many rows per entity?
5. **Ordering:** is there a deterministic `ORDER BY` with a unique tie-breaker matching cursors/offsets?
6. **Limits:** does SQL enforce `LIMIT`, or is Java slicing afterward?
7. **Hidden costs:** are there COUNTs, batch queries, flushes, cache misses, or serialization-triggered queries?
8. **Measurements:** what do SQL logs, EXPLAIN, row counts, buffers, round trips, latency, and memory show?
9. **Consistency:** are there special snapshot, transaction, authorization, or concurrency requirements?

Selection examples:

| Goal | Suggested API / query shape | Check before using |
| --- | --- | --- |
| Find order by key and tenant | Query by ID + tenant, `Optional`/DTO | Permission scope, index, cache |
| Only check existence | `EXISTS` / appropriate `existsBy...` | Avoid loading full entity |
| List 20 newest orders | DTO + `WHERE` + `ORDER BY` + `LIMIT` | Index, sort tie-breaker |
| UI with total page count | `Page` / data + `COUNT` | Count cost, JOINs, filter alignment |
| UI needing only "Load more" | `Slice` or keyset | Skip unneeded COUNT; check OFFSET |
| Display customer name | Projection joining `customer` | Row counts and round trips |
| Show 20 orders with line items | Paginate parents first, batch-load children | Row multiplication, transactions, cache |
| Export millions of orders | Chunking or properly configured streaming | Long connections, snapshots, mid-stream failures |

Method names like **`findTop20...`** or **`findAllBy...`** convey intent clearly; still verify them against actual emitted SQL and execution plans.

## 17. Practical Scenarios

### Scenario A: Pretty Code That Loads Too Much

~~~java
List<OrderEntity> recent = repository.findAll().stream()
    .filter(o -> o.getStatus() == OrderStatus.PAID)
    .limit(20)
    .toList();
~~~

**Question:** Why can this Java snippet be slow even though it returns only 20 orders?

**Hint:** **`findAll()`** fetches all entities before the Java stream executes, and **`limit(20)`** caps only the in-memory stream. Push filtering and `LIMIT` into SQL, add `ORDER BY` if "recent" means newest orders, and scope by the authorized tenant.

### Scenario B: A 20-Order Page Firing Dozens of SELECTs

An endpoint calls **`findTop20...`** and then accesses **`order.getCustomer().getFullName()`** inside a loop.

**Question:** What problem can arise and how do you verify it?

**Hint:** Lazy loading can cause N+1 queries. Log SQL for a single request, counting SELECTs, distinct customers, and cache behavior; then evaluate JOIN projections, `EntityGraph`, or batch fetching while measuring row counts and latency.

### Scenario C: `Page` Slow Despite `LIMIT 20`

A repository returns **`Page<OrderEntity>`** for a screen that only shows "Load more."

**Question:** What cost may be unnecessary?

**Hint:** The COUNT query computing total records/pages can be expensive. Consider **`Slice`** or keyset when the UI omits `totalCount`. If deep OFFSET remains in use, address deep-offset issues separately.

### Scenario D: JOIN Then `LIMIT 20` Returns Only 4 Orders

A query joins `purchase_order` and `order_item` (5 lines per order) and applies `LIMIT 20`.

**Explanation:** `LIMIT` caps 20 **joined rows**, not 20 **orders**. Select 20 orders first and batch-load line items afterward, or structure the query with parent-level pagination semantics.

### Scenario E: Index Exists Yet SQL Remains Slow

A query filters **`tenant_id + status`**, sorts by **`created_at`**, `LIMIT 20`; the table already has a standalone index on **`created_at`**.

**Hint:** An index solely on timestamp may not fit tenant/status filtering; the database may scan many rows only to discard or sort them. Run **`EXPLAIN (ANALYZE, BUFFERS)`** and evaluate a composite index tailored to the query; verify on both small and large tenants.

### Scenario F: Benchmark Reports "0 Queries"

A JPA test reads the same entity repeatedly inside one transaction right after persisting it.

**Explanation:** The persistence context already holds the entity, satisfying reads without new SELECTs. This is valid behavior, yet does not prove a separate production request with a fresh persistence context will skip the database. Test warm/cold caches and representative requests.

### Scenario G: Optimization Breaking Access Control

To cut query counts, a developer loads all orders into a shared cache and filters by user tenant in the service layer.

**Explanation:** Cross-tenant data was read and stored in a shared cache. Push authorization predicates into the DB, partition or scope caches strictly by tenant, and enforce permissions on every access. Saving round trips is never worth breaking authorization boundaries.

## 18. Key Takeaways

**Convenient query APIs express how a developer wants to consume data; they do not advertise the SQL, row counts, round trips, transferred bytes, or memory required.** A short call can load massive entity graphs, trigger N+1 queries, or fire hidden COUNTs; a longer SQL statement with proper filters, projection, and `LIMIT` can be far cheaper.

When designing the Java persistence layer, start from business needs and **the result contract**. Read only required rows, columns, and associations; enforce access boundaries inside SQL; choose `Page`, `Slice`, keyset, or streaming to match real usage; and measure via emitted driver/ORM SQL, **`EXPLAIN`** plans, and endpoint metrics. Performance optimization must simultaneously safeguard data constraints, transactions, and consistency under concurrent load.
