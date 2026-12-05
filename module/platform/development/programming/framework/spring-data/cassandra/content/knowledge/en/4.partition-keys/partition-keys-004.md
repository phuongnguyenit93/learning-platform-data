# Clustering prefix constraints when range-filtering in Cassandra

In Apache Cassandra, a `SELECT` statement cannot arbitrarily place conditions on primary key columns the way it can when querying a relational table with multiple indexes. Data is first distributed by the **partition key**, and then organized in the order of the **clustering columns** within each partition. Therefore, when range-filtering (`>`, `>=`, `<`, `<=`), a column's position in the **clustering order** determines whether Cassandra supports the query efficiently.

This lesson in the **Keys and Partitioning** chapter of `SPRING_DATA_CASSANDRA` focuses on the **clustering prefix** rule: preceding columns must be properly constrained before applying a range filter to the next column. This knowledge directly affects query-driven table design, repositories, CassandraTemplate, pagination, and performance in Spring Data Cassandra applications.

## 1. Why does Cassandra require a clustering prefix?

Consider a primary key with a partition key and three clustering columns:

```sql
PRIMARY KEY (
    (account_id, bucket_day), -- composite partition key
    event_type,               -- clustering 1
    occurred_at,              -- clustering 2
    event_id                  -- clustering 3
)
```

Inside a partition identified by `account_id + bucket_day`, rows are organized left-to-right by the clustering key: **`event_type` → `occurred_at` → `event_id`**. That ordering is like sorting a list by event type, then by timestamp, and finally by event ID to distinguish rows with matching timestamps.

Cassandra leverages this ordering to locate contiguous slices of data. For example, once `event_type = 'PAYMENT'` is known, events of the same type sit in a time-ordered group, so filtering `occurred_at` from time A to B is straightforward. Conversely, if `event_type` is omitted, events in the same time window are scattered across different `event_type` values.

```text
Partition: account_id = A, bucket_day = 2026-11-25

event_type   occurred_at          event_id
------------------------------------------------
LOGIN        10:30:00             L-03
LOGIN        10:00:00             L-02
LOGIN        08:45:00             L-01
PAYMENT      11:15:00             P-03
PAYMENT      09:20:00             P-02
PAYMENT      07:10:00             P-01
VIEW         11:10:00             V-02
VIEW         09:00:00             V-01
```

This is a logical representation to explain clustering order; actual SSTables and storage structures are more complex. Because `event_type` is the first clustering column, `PAYMENT` rows are contiguous within the partition, whereas all rows for that day in the 09:00–11:00 range **do not form a single contiguous chronological group across all event types**.

> **Core rule:** For standard CQL queries on clustering keys, supply the **full partition key**, bind preceding clustering columns with **equality**, and then you may place a **range condition on the next clustering column**. After a column using a range condition, do not continue constraining subsequent clustering columns as standard independent filters.

This rule is the safe design guideline for efficient read paths. Special syntax forms such as tuple relations, `IN`, indexes, or engine-supported filtering have their own conditions; they do not replace understanding primary key order.

## 2. A running example table

Suppose the platform needs to query an account's event log by day:

```sql
CREATE TABLE events_by_account_day (
    account_id uuid,
    bucket_day date,
    event_type text,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (account_id, bucket_day),
        event_type,
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_type ASC,
    occurred_at DESC,
    event_id DESC
);
```

Key components:

| Component | Role | Query impact |
|---|---|---|
| `account_id`, `bucket_day` | Two columns forming the **partition key** | Targeted queries must pass **both** to identify the partition |
| `event_type` | First clustering column | Can filter `event_type = ?` or a range on this column itself |
| `occurred_at` | Second clustering column, descending order | Efficient time-range filtering requires `event_type = ?` before it |
| `event_id` | Third clustering column | Distinguishes two events sharing a timestamp; range filtering it requires equality on preceding columns |

The `bucket_day` value is computed according to the defined business timezone, such as taking the UTC date of `occurred_at`. The application must compute that value consistently on writes and queries; `bucket_day` is not automatically derived from `occurred_at` by `CREATE TABLE`.

This example assumes event IDs are stable and unique per timestamp within the partition. When generating a new `event_id`, the application must avoid regenerating a different ID on retries of the same business event.

## 3. Prefix rule: equality first, range later

Denote the clustering order in the table as:

```text
C1 = event_type, C2 = occurred_at, C3 = event_id
```

Common and efficient filter patterns can be mapped in a table:

| Pattern on clustering key | Example | Result |
|---|---|---|
| No clustering constraint | Only full `account_id`, `bucket_day` | Reads the partition; `LIMIT` can be used; partition size must be controlled |
| `C1 = ?` | `event_type = ?` | Valid |
| `C1 = ? AND C2 = ?` | `event_type = ? AND occurred_at = ?` | Valid |
| `C1 = ? AND C2 >= ? AND C2 < ?` | Event type + time range | Valid; very common pattern |
| `C1 = ? AND C2 = ? AND C3 > ?` | Type + exact timestamp + ID range | Valid |
| `C1 >= ?` | Range on the first clustering column | Valid in principle; bound data volume |
| `C2 >= ?` without `C1` | Time filter across all event types | Violates clustering prefix |
| `C1 = ? AND C2 > ? AND C3 = ?` | Constraining a later column after a range on `C2` | Does not match standard clustering restriction pattern |
| `C1 = ? AND C3 = ?` skipping `C2` | Skipping a middle clustering column | Violates clustering prefix |

**Every row in the table above assumes the query also supplies both `account_id` and `bucket_day`.** If a partition key component is missing, having clustering conditions alone does not make the query an efficient point lookup. Restricted queries may be rejected by Cassandra or require special mechanisms/extra filtering; `ALLOW FILTERING` should not be treated as a fix for data modeling issues.

You can remember this with a flowchart:

```mermaid
flowchart TD
    P["Is full partition key known?"] -->|No| X["Redesign access path or table"]
    P -->|Yes| C1{"Condition on C1?"}
    C1 -->|No| A["Read partition with appropriate bounds"]
    C1 -->|"C1 = value"| C2{"Condition on C2?"}
    C1 -->|"C1 in a range"| R1["Range on C1; stop constraining subsequent clustering columns"]
    C2 -->|No| B["Read C1 group"]
    C2 -->|"C2 = value"| C3{"Condition on C3?"}
    C2 -->|"C2 in a range"| R2["Range on C2; stop constraining subsequent clustering columns"]
    C3 -->|No| D["Read C1, C2 group"]
    C3 -->|"C3 = or in a range"| E["Filter by C3"]
```

## 4. Valid CQL queries

### 4.1. All events of one type in a day

```sql
SELECT event_type, occurred_at, event_id, payload
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND event_type = ?
LIMIT 50;
```

Both partition key components are complete; `event_type` is the first clustering column and uses equality. Results within the `event_type` group are ordered by `occurred_at DESC, event_id DESC` per schema.

### 4.2. Time-range filtering: typical case

```sql
SELECT occurred_at, event_id, payload
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND event_type = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 100;
```

This example uses the half-open interval **`[start, end)`** from 09:00:00 until before 11:00:00 on the chosen day. Using `>= start` and `< end` cleanly separates adjacent windows without double-counting items right at the `end` boundary.

The `event_type = ?` condition precedes `occurred_at` in the clustering key and uses equality, so Cassandra can locate the time slice to read inside that event type group. Even though `occurred_at` is configured as **DESC**, the `>=` and `<` operators still compare **timestamp values**, rather than flipping meaning to "greater in physical position".

### 4.3. Range filtering on the first clustering column

```sql
SELECT event_type, occurred_at, event_id
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND event_type >= 'LOGIN'
  AND event_type < 'VIEW'
LIMIT 100;
```

In terms of clustering order, a range on `event_type` can be treated as a contiguous range. However, string comparison relies on lexicographic value order, and **has no business meaning** like "event types from LOGIN to VIEW" unless the system strictly defines and controls the value set. This pattern mainly illustrates the rule; in practice, use equality on event type when the requirement is "a specific type".

### 4.4. Filtering the third column when the first two are equal

```sql
SELECT event_id, payload
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND event_type = ?
  AND occurred_at = ?
  AND event_id >= ?;
```

Here both `event_type` and `occurred_at` are constrained with `=`, so a range can be placed on `event_id`. However, `uuid` typically carries no meaningful business time ordering; range querying on IDs only makes sense if the requirement genuinely relies on the value ordering of that ID type. Do not mechanically replace paging state with `event_id > ?`.

### 4.5. Querying one specific row

```sql
SELECT *
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND event_type = ?
  AND occurred_at = ?
  AND event_id = ?;
```

When all primary key components are known, the query identifies one specific row. This is the fullest example of an **equality chain** on the clustering prefix.

## 5. Problematic queries and their causes

### 5.1. Skipping the first clustering column

```sql
-- Does not satisfy the clustering prefix query model.
SELECT *
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?;
```

The query omits `event_type`. Because data at the same timestamp with different `event_type` values resides in separate groups, a single contiguous time slice cannot be read under the current structure.

**Solution:** if the application frequently needs "all event types in a time range", create a table serving that query with `occurred_at` at the front of the clustering key. See section 8 for an example.

### 5.2. Skipping a middle clustering column

```sql
-- Missing occurred_at between event_type and event_id.
SELECT *
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND event_type = ?
  AND event_id = ?;
```

Knowing `event_type` and `event_id` is not equivalent to knowing `occurred_at`. Rows sharing `event_type` are first ordered by timestamp, so there is no direct lookup path by `event_id` in the third position if timestamp is skipped.

**Solution:** if looking up an event solely by ID is common, create an `events_by_id` table with `event_id` as the partition key, or adjust the projection's primary key to match the actual pattern.

### 5.3. Filtering another clustering column after a range condition

```sql
-- C2 is already a range; constraining C3 independently violates normal prefix rules.
SELECT *
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND event_type = ?
  AND occurred_at >= ?
  AND event_id = ?;
```

`event_id` cannot be used as an efficient independent filter across the whole time range just because it is in the primary key. It is sorted **within each timestamp value**; finding an ID across all timestamps requires a different data layout.

**Solution:** if the exact timestamp is known, replace `occurred_at >= ?` with `occurred_at = ?`. If searching by `event_id` across all timestamps is needed, use a lookup table keyed by ID.

### 5.4. Missing partition key

```sql
-- Missing account_id, cannot determine target partition.
SELECT *
FROM events_by_account_day
WHERE bucket_day = ?
  AND event_type = ?
  AND occurred_at >= ?;
```

`bucket_day` is only **one component** of the composite partition key. `event_type` and `occurred_at`, even though they are clustering columns, cannot compensate for the missing component.

**Solution:** based on real query patterns, choose a different partition key, add a projection table, or use a dedicated search/analytics engine if arbitrary cluster-wide queries are required.

### 5.5. Why not use `ALLOW FILTERING` for everything?

```sql
-- Example of a dangerous workaround as data grows:
SELECT *
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
ALLOW FILTERING;
```

In some cases, Cassandra allows queries requiring extra filtering to run when `ALLOW FILTERING` is supplied, but this keyword **does not rebuild clustering order** by `occurred_at`. To return a few rows, the node may still have to inspect a huge number of rows in the partition. Cost scales with total data size and condition selectivity rather than primarily with the number of rows actually returned.

Do not use `ALLOW FILTERING` to paper over key-modeling flaws on read paths with strict SLAs. If considering it for a small, bounded, and controlled dataset, still benchmark on representative data.

## 6. "Prefix" does not mean "must filter every column"

Given primary key `((account_id, bucket_day), event_type, occurred_at, event_id)`, it is completely valid to:

- Filter only the **partition key**: read part or all of a partition with reasonable bounds.
- Filter the partition key and **`event_type = ?`**: read one event type group.
- Filter the partition key, `event_type = ?`, and an **`occurred_at` range**: read a time slice.
- Filter the partition key, `event_type = ?`, `occurred_at = ?`, and a condition on **`event_id`**: read a sub-slice under one timestamp.

These are **contiguous prefixes** of the clustering order, and do not require trailing columns to have conditions. Problems arise when an earlier column is skipped, or when you try to continue filtering later columns after opening a range without narrowing the preceding column via equality.

In particular, a range condition **may include both a lower and an upper bound on the same clustering column**, such as `occurred_at >= ? AND occurred_at < ?`. That is still **a single column being range-filtered**, and does not violate the rule.

## 7. Common edge cases: `IN`, tuples, `ORDER BY`, and paging

### 7.1. `IN` does not automatically substitute for an equality chain

Sometimes an application wants to fetch `event_type IN ('LOGIN', 'PAYMENT')` at once. `IN` has its own rules and limits when combined with other clustering conditions; do not assume changing `event_type = ?` to `event_type IN (...)` while keeping trailing range conditions will always be valid or optimal across all Cassandra versions.

If querying by **a small known set of types** is a stable need, a clear strategy is running separate `event_type = ?` queries on the same partition and merging results in the application when needed. Measure the cost of this fan-out and cap the number of types; if the main pattern is "all types over time", consider a new table with `occurred_at` first.

### 7.2. Tuple comparisons are special syntax

CQL supports certain multi-column clustering conditions using tuples when permitted by the engine/version. For example, `(occurred_at, event_id)` can be compared in **lexicographic order** of the two values, rather than as two arbitrary independent filters.

This multi-column syntax is **different** from writing `occurred_at > ? AND event_id > ?`: the latter enforces both independent conditions, which can exclude rows within the desired ordered range. When using tuples for seek pagination, you must also account for schema `ASC/DESC` directions, duplicate timestamps, and version limits. For most Cassandra pagination flows, **driver paging state** is safer than hand-rolling tuple comparisons.

### 7.3. `ORDER BY` cannot fix the wrong clustering order

With the given schema, within an `event_type` group, events are stored in `occurred_at DESC` order. A prefix-compliant query can leverage this order.

```sql
SELECT occurred_at, event_id
FROM events_by_account_day
WHERE account_id = ?
  AND bucket_day = ?
  AND event_type = ?
LIMIT 20;
```

You cannot arbitrarily append `ORDER BY payload` to turn `payload` into an efficient sort column: Cassandra only supports `ORDER BY` forms compatible with the clustering order and corresponding partition constraints. If a screen needs sorting by a field outside the clustering key, consider a dedicated read table or sorting small result sets in the application.

### 7.4. `LIMIT` and paging state solve different problems

`LIMIT 20` bounds the number of rows returned; it does **not** make a query with the wrong access path efficient. For long lists, use page size and the driver's paging state to fetch subsequent pages of **the same query and same conditions**, avoiding the `OFFSET 10000` mindset common in relational SQL.

For example, the window `[09:00, 11:00)` containing 500 `PAYMENT` events can be read in pages of 50 rows. If a requirement spans days 24 and 25, each day has a different partition key; the application must manage queries per bucket and handle ordering/results when crossing bucket boundaries.

Paging state is not a row index, should not be manually modified, and should not be reused arbitrarily with another query or after changing key query parameters.

## 8. When you need time filtering without knowing `event_type`: design another table

Suppose a history screen wants to fetch the **50 latest events for an account in a day, regardless of type**. The current table has `event_type` before `occurred_at`, so it is unsuitable for a time range across all event types.

Design an additional projection:

```sql
CREATE TABLE events_by_account_day_time (
    account_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (account_id, bucket_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Now, `occurred_at` is the **first clustering column**:

```sql
SELECT occurred_at, event_id, event_type, payload
FROM events_by_account_day_time
WHERE account_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 50;
```

This is a prefix-compliant query for the new table. However, if you need **only PAYMENT events**, the new table does not have `event_type` in its primary key to filter efficiently across arbitrary time ranges. Thus, you may need **two read tables** for the two query patterns:

| Query pattern | Suitable read table | Why |
|---|---|---|
| Event type + day + time range | `events_by_account_day` | `event_type = ?` followed by range on `occurred_at` |
| All event types + day + time range | `events_by_account_day_time` | Direct range on the first clustering column `occurred_at` |

**Trade-off:** the same event may be written to both tables. The application needs write/synchronization mechanisms, idempotent retries, projection lag monitoring, and matching delete/TTL rules. A consistency level like `LOCAL_QUORUM` defines how **each mutation** is acknowledged among replicas, but does not turn two writes to two tables into an isolated multi-partition ACID transaction.

Another option is moving `event_type` into the **partition key** instead of the clustering key:

```sql
CREATE TABLE events_by_account_type_day (
    account_id uuid,
    event_type text,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (account_id, event_type, bucket_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

This option separates event types into distinct partitions, which helps if the original table's `account_id + bucket_day` partition becomes too large or hot. When querying a type, you must supply **all of `account_id`, `event_type`, `bucket_day`**, then range-filter `occurred_at`. It does not satisfy the "all types" query pattern without knowing `event_type`.

## 9. Choosing clustering order based on priority queries

Suppose there are three requirements:

- **Q1:** PAYMENT events for an account in a day, from time A to B.
- **Q2:** all events for an account in a day, from A to B.
- **Q3:** look up a single event by `event_id` alone.

One primary key does not necessarily serve all three optimally:

```mermaid
flowchart LR
    Q1["Q1: By type + time"] --> T1["((account, day), type, time, id)"]
    Q2["Q2: All types + time"] --> T2["((account, day), time, id)"]
    Q3["Q3: By event_id"] --> T3["(event_id)"]
```

If Q3 is a very frequent query, you can create a lookup table:

```sql
CREATE TABLE events_by_id (
    event_id uuid PRIMARY KEY,
    account_id uuid,
    bucket_day date,
    event_type text,
    occurred_at timestamp,
    payload text
);
```

If Q3 is rarely needed and the remaining keys are already known, you can use the original table instead of creating a new one. The decision depends on storage cost, extra mutation count, SLAs, and ability to maintain data copies.

**Key takeaway:** changing the clustering order changes **which queries can run efficiently**. Appending a column to the end of the clustering key does not grant arbitrary filtering on that column; to read independently by that column, it usually needs to appear earlier in another primary key.

## 10. Clustering constraints in Spring Data Cassandra

Spring Data Cassandra provides **entity mapping**, **repositories**, **`CassandraTemplate`**, and CQL query execution. These APIs do not relax Cassandra's prefix rules: a Java method is only efficient when the resulting CQL aligns with the partition/clustering keys.

### 10.1. Mapping a composite primary key

Example mapping for `events_by_account_day`:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class AccountDayEventKey implements Serializable {

    @PrimaryKeyColumn(name = "account_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID accountId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "event_type", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private String eventType;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Add constructors, getters/setters, and equals/hashCode.
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_account_day")
public class AccountDayEvent {

    @PrimaryKey
    private AccountDayEventKey key;

    @Column("payload")
    private String payload;

    // Add constructors and getters/setters.
}
```

In a Java project, `public` classes go in separate files. This mapping example focuses on primary key order and omits keyspace configuration, driver/session setup, and object instantiation code. `AccountDayEventKey` must fully implement `equals/hashCode` to represent a stable key.

### 10.2. Repository: writing prefix-compliant CQL

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface AccountDayEventRepository
        extends CassandraRepository<AccountDayEvent, AccountDayEventKey> {

    @Query("SELECT * FROM events_by_account_day " +
           "WHERE account_id = ?0 AND bucket_day = ?1 " +
           "AND event_type = ?2 " +
           "AND occurred_at >= ?3 AND occurred_at < ?4 " +
           "LIMIT 50")
    List<AccountDayEvent> findEventsInRange(
            UUID accountId,
            LocalDate bucketDay,
            String eventType,
            Instant fromInclusive,
            Instant toExclusive);
}
```

The sequence `account_id + bucket_day` (partition), `event_type = ?` (clustering prefix), `occurred_at >= ? AND occurred_at < ?` (range) matches the schema. `LIMIT 50` illustrates fetching at most 50 rows; if you need to read all results page by page, design a dedicated paging query rather than treating this `List` as a general pagination mechanism.

Conversely, a derived method named like `findByOccurredAtBetween(...)` **cannot automatically turn** a condition missing `event_type` into an optimal read path. If the query generated by Spring Data omits a required clustering prefix or partition key, Cassandra may reject the query or force you to choose another filtering strategy.

### 10.3. CassandraTemplate and driver

When you need dynamic query building, page size settings, or statement-level consistency, you can use `CassandraTemplate`/Spring Data query APIs and the driver. Regardless of the layer used, always inspect the **actual CQL** sent to Cassandra.

Example using the Java Driver illustrating key conditions and page size:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

SimpleStatement query = SimpleStatement.builder(
        "SELECT event_type, occurred_at, event_id, payload " +
        "FROM events_by_account_day " +
        "WHERE account_id = ? AND bucket_day = ? AND event_type = ? " +
        "AND occurred_at >= ? AND occurred_at < ?")
    .addPositionalValues(accountId, bucketDay, eventType, from, to)
    .setPageSize(50)
    .build();

ResultSet result = session.execute(query);
```

`session` is a preconfigured `CqlSession`; input variables are supplied by the application. In production code, prepare/cache prepared statements for repeated queries, handle paging state via the appropriate driver API, and set timeout/CL according to business requirements. `setPageSize(50)` sets the fetch page size, which is **different** from `LIMIT 50` capping the total rows returned by the query.

If using `CassandraTemplate` to express the same conditions, the `Criteria` must also preserve the full partition key and `event_type = ?` before bounding `occurred_at`. No abstraction layer can automatically fix a table model poorly designed for its access patterns.

## 11. Performance and limits even with a valid prefix

Having valid, prefix-compliant CQL is a **necessary condition**, not sufficient to guarantee low latency. You must also evaluate:

| Aspect | Risk | Mitigation |
|---|---|---|
| Overly wide partition | One `account_id + bucket_day` holds millions of events | Bucket by hour or add an appropriate distribution key; accept multi-partition read logic |
| Hot partition | An account with traffic spikes concentrates load | Inspect real write distribution; consider adding a shard component to the partition key |
| Overly wide range | Reads nearly the whole partition despite valid CQL | Enforce bounded time windows, paginate results |
| `LIMIT` on the wrong key | May still scan/filter lots of data | Design proper keys, avoid relying on `ALLOW FILTERING` |
| Heavy TTL/deletes | Tombstones make read paths expensive | Design appropriate TTLs, manage repair/compaction, and monitor tombstones |
| Duplicated data across tables | Extra writes, storage, synchronization complexity | Create projections only for important patterns; implement retries and reconciliation |
| Paging across multiple buckets | One partition's cursor does not span another partition | Manage per-bucket cursors and merge rules at the application layer |

For instance, a daily partition holds 2 million events for one account. Even if `event_type = ? AND occurred_at >= ?` is valid, asking for "all PAYMENT events in 24 hours" can still return huge amounts of data. The clustering prefix helps the query **locate the right slice**, not cap the slice's size or keep partitions small.

Query-driven table design must coordinate **partition key**, **clustering prefix**, **time windows**, **rows/page**, **consistency level**, and **load distribution**. Benchmark latency, rows read, tombstones, SSTables, compaction, and node resources with production-like data before finalizing a schema.

## 12. Practice scenario: choosing the right query

Given the `events_by_account_day` table defined above, assuming `account_id` and `bucket_day` are always supplied:

| Requirement | How to write clustering conditions | Valid? | Explanation |
|---|---|---|---|
| A. Fetch LOGIN from 10:00 to 11:00 | `event_type = 'LOGIN' AND occurred_at >= t1 AND occurred_at < t2` | Yes | Equality on C1 before range on C2 |
| B. Fetch all event types from 10:00 to 11:00 | `occurred_at >= t1 AND occurred_at < t2` | No under current schema | Skips C1 |
| C. Fetch PAYMENT events at exactly 10:15 | `event_type = 'PAYMENT' AND occurred_at = t` | Yes | Equality chain C1, C2 |
| D. Find an `event_id` without knowing timestamp | `event_type = 'LOGIN' AND event_id = id` | No under current schema | Skips C2 |
| E. Find IDs in a range at a fixed timestamp | `event_type = 'LOGIN' AND occurred_at = t AND event_id >= id` | Structurally yes | C1 and C2 use equality, range on C3 |
| F. Take a timestamp range and filter a specific ID across it | `event_type = 'LOGIN' AND occurred_at >= t1 AND event_id = id` | No under normal prefix | Independent constraint on C3 after range on C2 |

**Exercise:** product requirements ask to find an event solely by `event_id` across all accounts and all days with low latency. Can you reorder the `WHERE` clauses to make it run fast on the current table?

**Answer:** no. The order in which `WHERE` clauses are written does not change the order of components in the primary key. The current table partitions by `account_id + bucket_day` and orders inside each partition by `event_type`, `occurred_at`, `event_id`. You should create a lookup table keyed by `event_id` or revise the requirement so the application supplies the designed keys. A new table requires clear write, update, delete, and projection synchronization workflows.

## 13. Checklist when designing range queries on clustering keys

1. **Is the partition key complete?** With a composite partition key, are all of its components supplied?
2. **What position does the range column hold in the clustering key?** Are all preceding clustering columns bound with appropriate equality conditions?
3. **Are any columns filtered after the range?** If so, re-examine the design; do not assume arbitrary conditions can be placed on the primary key.
4. **Does the range have explicit bounds?** Prefer `[start, end)` for contiguous time windows and consistent bucket calculation.
5. **Does result ordering match the schema?** Do the `ASC/DESC` clustering directions serve real display/paging needs?
6. **Can any partition become too large or too hot?** Evaluate write rates, key skew, row sizes, and TTL.
7. **Is a query needed in a different order?** Consider an appropriate projection table instead of scanning an entire partition.
8. **Which API does the application use?** Ensure `@Query`, repositories, `CassandraTemplate`, and the driver emit key-aligned CQL.
9. **How are pagination and consistency handled?** Use paging state in the right context; distinguish per-mutation CL from cross-table data synchronization.
10. **Has it been tested under realistic load?** Check p95/p99, row counts, tombstones, and partition distribution.

Keep the mental sequence in mind: **partition key locates where to read → preceding clustering columns are fixed by equality → the next clustering column defines the range to read**. When a query pattern does not follow that sequence, re-evaluate the primary key design or create a new read table. Spring Data Cassandra helps express queries in Java, but Cassandra's distributed data architecture determines whether a query is correct and efficient.
