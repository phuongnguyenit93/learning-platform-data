# ORDER BY, LIMIT, and PER PARTITION LIMIT in Cassandra CQL

When working with **Spring Data Cassandra**, writing `SELECT ... ORDER BY ... LIMIT ...` easily evokes relational SQL. However, Apache Cassandra does not by default sort results across the entire cluster and pick the first `N` rows. Data is distributed by **partition key** and ordered by **clustering columns within each partition**. Therefore, the three CQL clauses **`ORDER BY`**, **`LIMIT`**, and **`PER PARTITION LIMIT`** must be understood together with the distributed data model.

This lesson belongs to the **CQL and CqlTemplate** chapter of the `SPRING_DATA_CASSANDRA` module. The goal is to understand the meaning of each clause, distinguish overall limits from per-partition limits, write queries with predictable cost, use `CqlTemplate`/`CqlOperations` to pass parameters and map `Row`s, and recognize when pagination or a different table design is needed.

> **Core takeaway:** `ORDER BY` in CQL is tied to **clustering order**, `LIMIT` bounds the **total number of rows returned**, and `PER PARTITION LIMIT` bounds the **number of rows per partition**. None of these clauses automatically fixes a query missing a partition key or a table poorly designed for its access pattern.

## 1. Recap of Partition Key and Clustering Columns

A Cassandra primary key can have two parts:

```sql
PRIMARY KEY (
    (partition_key_1, partition_key_2),
    clustering_1,
    clustering_2
)
```

- **Partition key** determines the partition and replica set storing the data. For a composite key `(a, b)`, **both a and b** must be supplied when locating a partition.
- **Clustering columns** sort rows **within** a partition from left to right as defined in the schema.
- **Clustering order** (default or declared via `WITH CLUSTERING ORDER BY`) determines the `ASC`/`DESC` direction stored and efficiently readable.

For example, suppose we design an order list table by customer and month:

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    placed_at timestamp,
    order_id uuid,
    state text,
    total_minor bigint,
    PRIMARY KEY ((customer_id, bucket_month), placed_at, order_id)
) WITH CLUSTERING ORDER BY (
    placed_at DESC,
    order_id DESC
);
```

In this table, **`(customer_id, bucket_month)`** is the composite partition key, while `placed_at` and `order_id` are clustering columns. Every order for a customer in a given month resides in one logical partition. Within a partition, the most recently placed order appears first via `placed_at DESC`; `order_id` disambiguates orders sharing a timestamp.

Logical data example:

```text
Partition (customer_id = A, bucket_month = 2026-11-01)
  2026-11-25 11:00  O105  PAID      200000
  2026-11-25 09:30  O104  NEW       150000
  2026-11-23 14:00  O103  SHIPPED   300000
  2026-11-21 10:15  O102  PAID       70000

Partition (customer_id = B, bucket_month = 2026-11-01)
  2026-11-25 12:30  O207  NEW       120000
  2026-11-24 18:20  O206  PAID      450000
  2026-11-20 08:00  O205  PAID       55000
```

This is a conceptual representation; real IDs may be UUIDs. Ordering within each partition relies on the clustering key, but **there is no default global chronological order between A and B**.

## 2. Syntax and Ordering of the Three Clauses

General syntax of the `SELECT` statement to learn:

```sql
SELECT column_1, column_2
FROM table_name
WHERE primary_key_conditions
ORDER BY clustering_column DESC
PER PARTITION LIMIT 2
LIMIT 10;
```

These clauses can be used independently under conditions supported by Cassandra:

| Clause | Where Does It Apply? | Question It Answers |
|---|---|---|
| `ORDER BY` | Row ordering by clustering columns within a valid query scope | Within a partition, in which direction should rows be read? |
| `LIMIT n` | Maximum rows for the **entire result** | At most how many rows does the query return? |
| `PER PARTITION LIMIT n` | Maximum rows **from each participating partition** | At most how many rows does each partition contribute? |

Under standard CQL syntax, `ORDER BY` appears before `PER PARTITION LIMIT`, followed by `LIMIT`. `ALLOW FILTERING`, if used, is a separate clause and does not turn these limits into an optimization for improperly keyed data.

Limit values must be valid; when receiving counts from an API, the application should validate `n > 0` and enforce a sensible ceiling. With prepared statements on supported Cassandra versions, you can use a `?` bind marker for limits rather than concatenating input strings into CQL.

## 3. ORDER BY: Only Along Supported Clustering Order

With `orders_by_customer_month`, fetching the newest orders for a customer in a month:

```sql
SELECT order_id, placed_at, state, total_minor
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

**Why is it efficient?**

1. The `WHERE` clause specifies the full partition key: `customer_id` and `bucket_month`.
2. `ORDER BY` uses the exact order of the clustering columns: `placed_at` then `order_id`.
3. Both `DESC` directions match the declared `WITH CLUSTERING ORDER BY`.
4. `LIMIT 20` caps the number of rows returned when the list only needs 20 orders.

With this schema, if you omit `ORDER BY` while still querying a single partition, Cassandra typically returns rows in the **default clustering order** (newest first in this example). Still, writing `ORDER BY` explicitly can make query intent easier to read.

### 3.1. Valid Order Reversal

Cassandra supports reading in the default clustering direction or the **allowed reversed direction**. For example, fetching the 10 **oldest** orders for a customer in a month:

```sql
SELECT order_id, placed_at, state
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
ORDER BY placed_at ASC, order_id ASC
LIMIT 10;
```

This query reverses both `placed_at` and `order_id` simultaneously, corresponding to the schema's `DESC, DESC` order. It does not require Cassandra to re-sort data by a non-key column.

If a schema has mixed clustering directions such as `(placed_at DESC, event_code ASC)`, supported query orderings must **match the declared order or its complete inverse** per CQL rules; you cannot freely choose arbitrary `ASC/DESC` combinations per column.

### 3.2. Do Not Use ORDER BY Arbitrarily on Regular Columns

Unsuitable example:

```sql
-- state is a regular column, not part of the clustering key.
SELECT *
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
ORDER BY state ASC
LIMIT 20;
```

`state` is not a clustering column, so Cassandra has no pre-stored physical order by `state` inside the partition. Simply adding `LIMIT 20` does **not** turn the query into “20 orders sorted by state.” If this is an important access pattern, create another **query-driven table**, e.g., placing `state` into an appropriate partition/clustering key and managing denormalized data.

Similarly, `ORDER BY total_minor DESC` is invalid under the table's clustering model; this is not a general SQL `ORDER BY` across arbitrary columns.

### 3.3. Do Not Omit the Partition Key

```sql
-- Not a valid/efficient global top-20 read path.
SELECT *
FROM orders_by_customer_month
ORDER BY placed_at DESC
LIMIT 20;
```

The table is distributed by `(customer_id, bucket_month)`, not sorted by `placed_at` across the whole cluster. `ORDER BY` cannot ask every node to send its newest rows and automatically merge them into a relational-SQL-style “20 newest orders system-wide.”

For a system-wide dashboard, you may need a dedicated read table bucketed/sharded by time, a separate search/analytics solution, or an aggregation pipeline. The design must explicitly account for load bounds and fan-out cost.

## 4. ORDER BY and WHERE Conditions Must Go Together

A valid `WHERE` condition typically starts with the partition key, then constrains clustering columns as a prefix. For example, fetching orders between two timestamps:

```sql
SELECT order_id, placed_at, total_minor
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
  AND placed_at >= ?
  AND placed_at < ?
ORDER BY placed_at DESC
LIMIT 20;
```

The query filters a range on the **first clustering column** `placed_at` after locating the partition. Using the half-open interval `[from, to)` avoids boundary overlaps when splitting time windows.

However, the following query is not solved merely by `ORDER BY`:

```sql
-- Missing bucket_month, i.e., missing part of the composite partition key.
SELECT order_id, placed_at
FROM orders_by_customer_month
WHERE customer_id = ?
ORDER BY placed_at DESC
LIMIT 20;
```

To read across multiple months, the application must query individual partitions/buckets or design a different table suited to “most recent orders regardless of month.” **`ORDER BY` sorts according to the table's structure**, without automatically stitching monthly partitions into a global timeline.

### Note on the IN Case

Some query patterns use `IN` on the partition key to target a **small set of partitions**. This does not mean Cassandra supports stable global `ORDER BY` across an arbitrary set of partitions. When combining `IN` and `ORDER BY`, CQL and the driver have specific restrictions, notably around paging and sorting; CQL documentation notes cases where `cqlsh` requires disabling paging to run certain such queries.

For large lists or applications needing consistent cross-partition next pages, a more controllable approach is usually to **query each partition separately and merge in the application**. Do not treat `IN` + `ORDER BY` as a cluster-wide pagination solution.

## 5. LIMIT: Capping the Total Number of Rows Returned

CQL:

```sql
SELECT order_id, placed_at, state
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
LIMIT 3;
```

In customer A's partition from the illustrative data, the result contains at most three rows in `placed_at DESC` clustering order: O105, O104, O103. If fewer than three matching rows exist, fewer than three are returned.

`LIMIT 3` means **return no more than three rows** for the query—**not** “skip three rows,” “fetch page three,” or “guarantee only three rows were read from disk.” In Cassandra, actual read cost also depends on SSTables, tombstones, replica synchronization, whether the query is key-served or requires filtering, and special conditions.

```sql
-- Total result at most 20 rows.
SELECT order_id, placed_at
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?
ORDER BY placed_at DESC
LIMIT 20;
```

Common misinterpretations:

- `LIMIT 20` does not mean Cassandra returns 20 rows from **each** partition if the query touches multiple partitions.
- `LIMIT 20` does not create a deterministic order when no explicit sort order exists.
- `LIMIT 20` does not replace the driver's `fetch size`/paging.
- `LIMIT 20` does not turn a query missing its partition key into an efficient query.

A query like `SELECT ... FROM table LIMIT 10` with no `WHERE` may return some rows, but typically has **no SLA or guaranteed global ordering** suitable for applications. Do not use it to build a “10 newest orders cluster-wide” page.

## 6. PER PARTITION LIMIT: Separate Cap per Partition

`PER PARTITION LIMIT k` is designed for queries reading from **multiple partitions** where you want at most `k` rows from **each partition**.

Let's use a separate table for the multi-partition example:

```sql
CREATE TABLE recent_events_by_device (
    device_id uuid,
    occurred_at timestamp,
    event_id uuid,
    metric_value double,
    PRIMARY KEY (device_id, occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

In this model, each `device_id` is a partition; within a partition, events are ordered newest first. This table is used to **illustrate the operation** on a small device set with bounded data. For long-lived event streams in production, keeping a device's entire history in one partition risks creating very wide/hot partitions; consider day/hour bucketing, TTLs, and appropriate fan-out.

Suppose there are two devices A and B, each with multiple events. Query:

```sql
SELECT device_id, occurred_at, event_id, metric_value
FROM recent_events_by_device
WHERE device_id IN (?, ?)
PER PARTITION LIMIT 2;
```

This can return **at most two events from A and two from B**. Since Cassandra selects from each partition in clustering order, those are typically the two newest events **within each device** under this example schema.

Visualize:

```text
Device A: A10 (10:00), A09 (09:00), A08 (08:00), ...
Device B: B12 (12:00), B11 (11:00), B07 (07:00), ...

PER PARTITION LIMIT 2:
  from A → A10, A09
  from B → B12, B11

Up to 4 rows total, but implies no global ordering between A and B.
```

`IN (?, ?)` is an example targeting **two specific partitions**, not a license to fan out across thousands of arbitrary devices. If all devices are needed, most workloads should obtain the device list from another source and execute controlled queries.

### 6.1. What If There Is Only One Partition?

```sql
SELECT *
FROM recent_events_by_device
WHERE device_id = ?
PER PARTITION LIMIT 2;
```

Querying a single partition without complex aggregation returns at most two rows; in this simple case, the capping effect matches `LIMIT 2`. The difference stands out when a query reads **multiple partitions**, because each partition receives its own cap.

### 6.2. Does Not Guarantee “Per Business Group” Unless That Group Is the Partition

`PER PARTITION LIMIT` does not mean “two rows per `state` value” or “two rows per customer” if the table's primary key does not partition by those exact groups.

For example, in `orders_by_customer_month`, each partition is **(customer_id, bucket_month)**. Therefore, if a valid query reads multiple partitions, `PER PARTITION LIMIT 2` means **at most two orders per customer–month pair**, **not two orders across each customer's entire history**.

To get “the two most recent orders per customer regardless of month,” you must design the query set and merge step across buckets; you cannot alter what a partition means by adding a clause to `SELECT`.

## 7. Combining PER PARTITION LIMIT and LIMIT

Cassandra permits using both clauses in the same `SELECT`:

```sql
SELECT device_id, occurred_at, event_id
FROM recent_events_by_device
WHERE device_id IN (?, ?)
PER PARTITION LIMIT 2
LIMIT 3;
```

Combined meaning:

- **`PER PARTITION LIMIT 2`:** A contributes no more than two rows, B no more than two rows.
- **`LIMIT 3`:** the **entire query** returns no more than three rows.
- The result is **not guaranteed** to have strictly two rows from A and one from B; collection order across partitions is not a global ordering contract by `occurred_at`.

| Rows Existing in Examined Partitions | `PER PARTITION LIMIT 2` | Adding `LIMIT 3` |
|---|---|---|
| A has 4, B has 3 | Up to 2 from A + 2 from B = 4 | **At most 3** rows total |
| A has 1, B has 8 | Up to 1 from A + 2 from B = 3 | At most 3 |
| A has 0, B has 8 | Up to 0 from A + 2 from B = 2 | At most 2 |
| Only A queried, A has 4 | Up to 2 from A | At most 2 |

**Do not use `LIMIT 3` when the requirement is “guarantee two rows from every listed partition.”** The overall limit can cut off some partitions from contributing their full quota even when they have data. When every group requires `k` rows, use `PER PARTITION LIMIT k` without an overly small global LIMIT, or run separate per-partition queries to control row counts.

## 8. Classic Case: “Top N per Group” vs. “Global Top N”

These two business questions are not equivalent.

| Requirement | Interpretation | Suitable Design |
|---|---|---|
| “20 newest orders of customer A in month M” | Top N **within one partition** | `orders_by_customer_month` table, `LIMIT 20` |
| “2 newest events of each device in set A, B” | Top N **per partition** | `recent_events_by_device` + `PER PARTITION LIMIT 2` |
| “20 newest orders across all customers system-wide” | **Global** Top N, many partitions | Dedicated table/query projection, or bounded fan-out + merge |
| “2 newest orders per customer across 12 months” | Each customer spans multiple **monthly partitions** | Read buckets, merge per customer, take top 2 after merge |

If you want **system-wide Top N**, `LIMIT N` alone will not deliver it. You need an **access path for global order** or deterministic sharding followed by merging locally sorted sublists. Cassandra does not offer SQL `ORDER BY arbitrary_column` across the entire cluster like a general-purpose analytics engine.

For example, a physical table designed for querying the latest event stream might bucket by time and shard:

```sql
CREATE TABLE recent_events_by_day_shard (
    bucket_day date,
    shard int,
    occurred_at timestamp,
    event_id uuid,
    device_id uuid,
    PRIMARY KEY ((bucket_day, shard), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Knowing the shard list for a day, the application reads a few newest rows from **each shard** and merges on `occurred_at` to obtain the overall top N. Fan-out cost, retry logic, tie-breaking by `event_id`, and rolling over to the previous day must be explicitly designed. If the requirement is multi-dimensional full-history analytics, a dedicated analytics/search tool may be more suitable.

## 9. Using CqlTemplate/CqlOperations for Bounded Queries

`CqlTemplate` is Spring Data Cassandra's CQL-layer component implementing the `CqlOperations` interface. It executes statements, binds parameters, uses `RowMapper` to read `Row`s, and translates certain driver errors into Spring's `DataAccessException` hierarchy.

Unlike `CassandraTemplate`, **`CqlTemplate` does not automatically materialize `@Table` entities like mapping-level `select` operations**; with `RowMapper`, developers explicitly control how each row turns into a DTO.

```mermaid
flowchart TD
    A["Spring service"] --> B["CqlOperations"]
    B --> C["CqlTemplate"]
    C --> D["CqlSession / Driver"]
    D --> E["Cassandra SELECT"]
    E --> F["ResultSet / Row"]
    F --> G["RowMapper"]
    G --> H["Java DTO"]
```

### 9.1. DAO Fetching the 20 Newest Orders by Month

Define a record DTO (requires Java 16+):

```java
import java.time.Instant;
import java.util.UUID;

public record OrderPreview(
    UUID orderId,
    Instant placedAt,
    String state,
    long totalMinor
) {}
```

A DAO using the **`CqlOperations` interface**:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.stereotype.Repository;

@Repository
public class OrderCqlDao {

    private final CqlOperations cql;

    public OrderCqlDao(CqlOperations cql) {
        this.cql = cql;
    }

    public List<OrderPreview> recentOrders(
            UUID customerId, LocalDate bucketMonth, int requestedLimit) {

        int limit = Math.max(1, Math.min(requestedLimit, 100));

        return cql.query(
            "SELECT order_id, placed_at, state, total_minor " +
            "FROM orders_by_customer_month " +
            "WHERE customer_id = ? AND bucket_month = ? " +
            "ORDER BY placed_at DESC, order_id DESC LIMIT ?",
            (row, rowNum) -> new OrderPreview(
                row.getUuid("order_id"),
                row.getInstant("placed_at"),
                row.getString("state"),
                row.getLong("total_minor")
            ),
            customerId, bucketMonth, limit
        );
    }
}
```

This is the API pattern described in Spring Data Cassandra documentation for `CqlOperations.query(String, RowMapper<T>, Object... args)`; Spring Data creates a prepared statement and binds parameters in order. A configured **`CqlOperations` bean** and the target keyspace with the created table are required.

The `total_minor bigint` field is mapped to `long`; the example assumes this column **always has a value**. If the schema allows nulls, use `Long` and check `row.isNull("total_minor")` before calling the primitive getter.

Enforce limits at the API layer to prevent users from requesting millions of results. For a public API, either **reject** invalid `requestedLimit` values or explicitly document the clamping policy instead of silently turning `0` into `1`, depending on the product contract.

### 9.2. PER PARTITION LIMIT Query with CqlOperations

A DTO for `recent_events_by_device`:

```java
import java.time.Instant;
import java.util.UUID;

public record DeviceEvent(
    UUID deviceId,
    Instant occurredAt,
    UUID eventId,
    Double metricValue
) {}
```

CQL targeting at most two specific partitions:

```java
List<DeviceEvent> deviceEvents = cql.query(
    "SELECT device_id, occurred_at, event_id, metric_value " +
    "FROM recent_events_by_device " +
    "WHERE device_id IN (?, ?) " +
    "PER PARTITION LIMIT 2",
    (row, rowNum) -> new DeviceEvent(
        row.getUuid("device_id"),
        row.getInstant("occurred_at"),
        row.getUuid("event_id"),
        row.isNull("metric_value")
            ? null
            : row.getDouble("metric_value")
    ),
    deviceIdA, deviceIdB
);
```

The snippet above is **inside a method** where `cql`, `deviceIdA`, and `deviceIdB` already exist. `CqlTemplate` may return rows in the actual order received from Cassandra, so do not treat this `List` as globally merged by `occurred_at`. If the UI requires a global order, merge/sort by business rules once you know the result set satisfies the requirement.

`RowMapper` here is explicit mapping: if you prefer entity mapping with `@Table`, consider `CassandraTemplate` or a repository. Which template you choose does not change `PER PARTITION LIMIT` semantics on the server.

## 10. CqlTemplate Does Not Mean Every Query Should Return a List

`CqlOperations.query(..., RowMapper, ...)` returning `List` suits a **small bounded** number of rows. If a query might return thousands or millions of rows, consider stream/callback APIs or driver-level paging.

| Reading Approach | Strengths | Risks |
|---|---|---|
| `query(..., RowMapper, ...)` returning `List` | Clear DTOs, easy to use | Accumulates the entire result in RAM |
| `query(..., RowCallbackHandler, ...)` | Processes each row in a callback | Must still bound CQL row volume and downstream resources |
| `queryForResultSet(...)` | Direct access to driver `ResultSet` | Application is responsible for reading/paging and logical lifecycle |
| `CqlSession.execute(statement)` | Control over statement, page size/consistency, paging state | More low-level driver details to handle manually |

Actual overloads depend on your resolved Spring Data Cassandra release; consult that version's Javadoc. An API named `queryForStream` does not make an unbounded query cheap: data may still traverse many pages, nodes, and partitions.

### LIMIT Differs from Fetch Size / Page Size

Java Driver 4.x example for a partition:

```java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT order_id, placed_at, state, total_minor " +
        "FROM orders_by_customer_month " +
        "WHERE customer_id = ? AND bucket_month = ?")
    .addPositionalValues(customerId, bucketMonth)
    .setPageSize(50)
    .build();
```

`setPageSize(50)` adjusts how many rows the driver attempts to retrieve in a single page fetch, **not the total row limit across the whole query**. Conversely, `LIMIT 50` caps the total rows of the query; Cassandra may still fetch them using a smaller page size. They solve two distinct problems.

**Paging state** is an opaque token tied to the query statement and parameters. Do not treat it as an `OFFSET`, a page number, or a guarantee of an immutable snapshot while data changes. Changing `customerId`, `bucketMonth`, limits, or sort order can invalidate an old paging state. To continue reading across another month, the application needs separate logic to query the next bucket.

## 11. Performance and Consistency with ORDER BY / LIMIT / PER PARTITION LIMIT

A syntactically valid CQL query is not guaranteed to meet SLAs. Evaluate all of the following together:

**1. Partition key and load skew.** `LIMIT 10` on a table without a partition key can still trigger distributed reads, and `PER PARTITION LIMIT 2` across thousands of partitions still costs many requests/bytes. Never use limit clauses to mask hot partitions or full scans.

**2. Partition size.** The `recent_events_by_device` table is only an example; a device writing millions of events will create a wide partition without bucketing or TTLs. `LIMIT 2` does not shrink the partition on disk or during compaction.

**3. Tombstones.** If old rows expired via TTL or were deleted, Cassandra may need to scan through tombstones and related SSTables before finding enough live rows. Thus `LIMIT 2` is no promise that only two physical rows were read.

**4. Clustering order.** Reading forward in the designed order typically aligns with “newest first.” Arbitrary `ORDER BY` changes on regular columns are disallowed, and reversing order can have version/storage-dependent performance traits.

**5. Consistency level.** `LOCAL_ONE`, `LOCAL_QUORUM`, and `ALL` affect required replica responses, availability, and latency. Adding `LIMIT` does not lower CL, nor ensure all replicas have identical state. If a client times out, do not assume the query was never executed.

**6. Fan-out.** Reading multiple partitions via `IN` or multiple separate queries increases coordinator, network, and merge costs. Bound the number of partitions queried concurrently, especially in multi-datacenter deployments.

**7. Data freshness.** “Newest” is determined by the clustering timestamp written by the application. Cassandra does not synchronize clocks across producers, nor guarantee global business ordering solely from `ORDER BY occurred_at`.

In operations, monitor p95/p99 read latency, partitions per query, tombstones, partition size, pending compactions, and driver metrics. Query tuning usually begins with **access pattern design**, not lowering `LIMIT` from 100 to 10 while ignoring the root cause.

## 12. Frequently Misunderstood Queries

| Query or Requirement | Common Misconception | Correct Understanding |
|---|---|---|
| `ORDER BY placed_at DESC` with full partition key | “Cassandra sorts the entire cluster.” | Only follows clustering order within a valid query scope |
| `ORDER BY state ASC` when `state` is not clustering | “Any column can be sorted.” | Not a valid `ORDER BY` on the example table |
| `LIMIT 20` | “At most 20 rows per customer.” | Total query result is at most 20 rows |
| `PER PARTITION LIMIT 2` | “Strictly two rows per business group.” | At most two rows **per partition** by primary key |
| `PER PARTITION LIMIT 2 LIMIT 3` | “Guaranteed 2 from A and 1 from B.” | Total at most three; distribution across partitions is not guaranteed |
| `LIMIT 20` instead of paging | “LIMIT is a page number or offset.” | LIMIT is just a total cap; paging state is managed by the driver |
| `SELECT ... LIMIT 10` without WHERE | “Ten newest rows across the cluster.” | A subset of rows with no guaranteed global order |
| `ALLOW FILTERING ... LIMIT 10` | “Only scans ten rows.” | May examine huge amounts of data to find matching rows |
| `ORDER BY` + `IN` | “Always gives global order and simple paging.” | Has CQL/driver limitations; test or query per partition |
| `setPageSize(50)` | “Query returns only 50 rows total.” | This is the fetch page size, not LIMIT |

## 13. Lab: Comparing the Three Clauses on Small Data

Use only a disposable **lab keyspace**. Never run against production tables holding user data.

### Setup

1. Create `recent_events_by_device` from Section 6 and verify the schema.
2. Pick two device UUIDs A and B, and generate distinct `event_id` values per row.
3. Insert at least three events for A and three events for B with different timestamps:

```sql
INSERT INTO recent_events_by_device
(device_id, occurred_at, event_id, metric_value)
VALUES
(11111111-1111-1111-1111-111111111111,
 '2026-11-25T10:00:00Z',
 aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1,
 10.0);

INSERT INTO recent_events_by_device
(device_id, occurred_at, event_id, metric_value)
VALUES
(11111111-1111-1111-1111-111111111111,
 '2026-11-25T09:00:00Z',
 aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2,
 9.0);

INSERT INTO recent_events_by_device
(device_id, occurred_at, event_id, metric_value)
VALUES
(11111111-1111-1111-1111-111111111111,
 '2026-11-25T08:00:00Z',
 aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa3,
 8.0);

INSERT INTO recent_events_by_device
(device_id, occurred_at, event_id, metric_value)
VALUES
(22222222-2222-2222-2222-222222222222,
 '2026-11-25T12:00:00Z',
 bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb1,
 12.0);

INSERT INTO recent_events_by_device
(device_id, occurred_at, event_id, metric_value)
VALUES
(22222222-2222-2222-2222-222222222222,
 '2026-11-25T11:00:00Z',
 bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb2,
 11.0);

INSERT INTO recent_events_by_device
(device_id, occurred_at, event_id, metric_value)
VALUES
(22222222-2222-2222-2222-222222222222,
 '2026-11-25T07:00:00Z',
 bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbb3,
 7.0);
```

These UUIDs and timestamps are for lab use only; the simple table partitioned by `device_id` is a size-bounded exercise. If run directly in `cqlsh`, these `INSERT` statements use literals and need no bind markers.

### Run and Compare

Query 1 — `LIMIT` on one partition:

```sql
SELECT device_id, occurred_at, metric_value
FROM recent_events_by_device
WHERE device_id = 11111111-1111-1111-1111-111111111111
ORDER BY occurred_at DESC
LIMIT 2;
```

**Expected:** from A, receive at most the two newest events: 10:00 and 09:00.

Query 2 — `PER PARTITION LIMIT` on two partitions:

```sql
SELECT device_id, occurred_at, metric_value
FROM recent_events_by_device
WHERE device_id IN (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222
)
PER PARTITION LIMIT 2;
```

**Expected:** from A get 10:00, 09:00; from B get 12:00, 11:00; **up to four rows total**, with no global chronological ordering enforced.

Query 3 — combining both limits:

```sql
SELECT device_id, occurred_at, metric_value
FROM recent_events_by_device
WHERE device_id IN (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222
)
PER PARTITION LIMIT 2
LIMIT 3;
```

**Expected:** at most three rows for the entire query; do not assert how many rows partition A or B will always contribute.

Finally, try `ORDER BY metric_value DESC` on a single partition and observe the CQL error (because `metric_value` is not a clustering column). Try a valid query with `ORDER BY occurred_at ASC` to see the reversed ordering. With only a few rows in the table, results clarify semantics but **cannot predict production performance**.

## 14. Design Scenarios and Self-Check Questions

**Scenario 1 — multiple customers, multiple months.** An API wants to display the two newest orders of each customer across 12 months. The current table partitions by `(customer_id, bucket_month)`. Can you run a single `PER PARTITION LIMIT 2` query and treat the result as the two most recent orders per customer?

**Answer:** No. Each customer–month pair is a partition. `PER PARTITION LIMIT 2` only caps at two orders **per month**. The application must read the relevant buckets, merge per customer, and take the two newest orders, or design a dedicated projection for this access pattern.

**Scenario 2 — company-wide top 10 UI.** Only `orders_by_customer_month` exists. Does adding `ORDER BY placed_at DESC LIMIT 10` without passing customer/month solve it?

**Answer:** No. Clustering order only applies within a partition and does not provide a global top 10. You need a query-driven projection or separate analytics approach.

**Scenario 3 — two devices and fairness requirement.** Given A and B, each with at least ten rows, is using `PER PARTITION LIMIT 2 LIMIT 3` appropriate to return two rows from each device?

**Answer:** No. The total limit of 3 is smaller than the desired 4 rows. Use `PER PARTITION LIMIT 2` without an overly low overall limit, or issue two separate queries with `LIMIT 2`.

**Scenario 4 — paging.** A developer calls `setPageSize(25)` and claims the API will never return more than 25 rows even if code iterates over the entire `ResultSet`. Is that claim true?

**Answer:** False. Page size controls **how fetching happens**; if code keeps iterating `ResultSet`, the driver can fetch subsequent pages. Use `LIMIT` or application logic to cap total rows as needed and manage paging state properly.

## 15. Checklist When Writing ORDER BY / LIMIT via CqlTemplate

1. **Is the query pattern clear?** “Newest for whom, in which bucket, across one or multiple partitions?”
2. **Is the full partition key supplied?** If composite, are all components present?
3. **Does clustering order match UI requirements?** `ORDER BY` can only follow CQL-supported ordering.
4. **Are you filtering a range on the clustering key?** Constrain the proper prefix when filtering.
5. **Use LIMIT or PER PARTITION LIMIT?** Distinguish total rows from per-partition rows.
6. **When combining both, could groups be truncated?** A global LIMIT can prevent a partition from returning all desired rows.
7. **Is a global sort expected?** If so, design a dedicated access path/merge step.
8. **Is fan-out bounded?** Avoid `IN` over huge partition sets.
9. **Are parameters bound safely?** Use prepared statements; bound the `LIMIT` value.
10. **Do CqlTemplate and the driver use the right session/CL?** Check keyspace, consistency, timeouts, and converters.
11. **Is paging state handled properly?** Do not confuse page size with LIMIT, and do not reuse state after changing the query.
12. **Have you benchmarked performance?** Test with representative data, watching tombstones, partition size, and p95/p99 latency.

Remember: **`ORDER BY` leverages clustering order, `LIMIT` controls total query rows, and `PER PARTITION LIMIT` controls rows per partition.** With Spring Data Cassandra, `CqlTemplate` helps bind parameters and transform `Row`s into Java DTOs, but **only Cassandra-appropriate table and access pattern design creates read paths with predictable cost**.

## References

- [Apache Cassandra — Data Manipulation / SELECT](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): syntax and semantics of `ORDER BY`, `LIMIT`, and `PER PARTITION LIMIT`.
- [Apache Cassandra — CQL single-file reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): query rules and result-limiting syntax.
- [Spring Data Cassandra — CQL Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html): `CqlTemplate`, `RowMapper`, parameter binding, and `ResultSet` handling.
- [Spring Data Cassandra — CqlTemplate API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/cql/CqlTemplate.html): `query`, `execute`, and `queryForResultSet` overloads.
