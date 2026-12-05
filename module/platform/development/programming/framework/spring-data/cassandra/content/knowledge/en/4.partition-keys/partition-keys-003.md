# Clustering order and sort scope within a partition

In **Apache Cassandra**, rows are distributed by the **partition key**. Inside each partition, rows are organized in the order of the **clustering columns**. Therefore, choosing clustering keys does not only identify a row—it also determines **which lists can be read in what order, over what data scope, and with which CQL queries**.

When using **Spring Data Cassandra**, you can map keys with annotations, read via repositories or `CassandraTemplate`, and control CQL queries. However, regardless of which Java API you use, Cassandra still enforces the constraints of partition keys, clustering order, and query shapes. Understanding those constraints is the foundation for query-driven table design, choosing partition keys, pagination, and performance control in a distributed database.

This lesson belongs to the **Keys and Partitioning** chapter and focuses on the question: *Why does an `ORDER BY` clause work well on rows for one customer on one day, yet cannot be used as an arbitrary sort across the entire cluster?*

## 1. Distinguishing partition key, clustering key, and result order

Consider the requirement: "Display the 20 latest events for an account on a given day, with a stable order for loading more."

A candidate design:

```sql
CREATE TABLE events_by_account_day (
    tenant_id uuid,
    account_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    summary text,
    PRIMARY KEY (
        (tenant_id, account_id, bucket_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

Each component has a distinct responsibility:

| Component | In the example | Role |
| --- | --- | --- |
| Composite **partition key** | `(tenant_id, account_id, bucket_day)` | Selects a partition containing events for one account on one day |
| First clustering column | `event_time` | Primary ordering by event timestamp |
| Second clustering column | `event_id` | Distinguishes concurrent events and provides a deterministic order |
| Regular columns | `event_type`, `summary` | Payload data read out; does not automatically create optimal filter or sort paths |
| `CLUSTERING ORDER BY` | `event_time DESC, event_id DESC` | Declares the default clustering order direction inside a partition |

The primary key here is the combination of **the entire partition key and all clustering columns**. Two events with the same `tenant_id`, `account_id`, `bucket_day`, and `event_time` can still coexist if `event_id` differs.

A partition is identified when **all** partition key components are known. Cassandra hashes the partition key to locate the replica group; each replica stores the partition's rows in clustering order. Replica distribution, replication factor, or consistency level does not turn clustering order into cluster-wide order.

### Visualizing data inside a partition

Suppose the same `tenant_id`, `account_id`, and `bucket_day = '2026-11-25'`:

```text
Partition: (tenant_01, account_07, 2026-11-25)

event_time               event_id    event_type
------------------------------------------------
2026-11-25 09:30:00Z     f...        LOGIN
2026-11-25 09:30:00Z     7...        VIEW
2026-11-25 09:12:00Z     9...        PAYMENT
2026-11-25 08:40:00Z     4...        LOGOUT
```

This is a logical illustration: `event_time` descends; when equal, `event_id` decides the subsequent order. It should not be interpreted as a guarantee about physical ordering across replicas or global cluster-wide order.

## 2. Clustering order is order *within a partition*

Look at how a table is split into multiple partitions:

```mermaid
flowchart TB
    Q["Read events by tenant + account + day"]
    PK["Partition key"]
    P1["Partition A: account_07, 2026-11-25"]
    P2["Partition B: account_07, 2026-11-24"]
    P3["Partition C: account_08, 2026-11-25"]
    A1["09:30 → 09:12 → 08:40"]
    A2["23:40 → 21:10 → 07:00"]
    A3["13:00 → 11:45 → 08:00"]
    Q --> PK
    PK --> P1
    PK --> P2
    PK --> P3
    P1 --> A1
    P2 --> A2
    P3 --> A3
```

Each partition has its own clustering sequence. Cassandra does not maintain a single "list of latest events across all accounts and all days" across these partitions.

Three consequences follow:

1. **Reading within one partition** can exploit clustering order without loading everything and sorting in memory.
2. **Reading across multiple partitions** requires orchestration/merging rules if the UI expects a globally sorted list.
3. **Changing the partition key** can completely alter the sorting problem, even when the clustering columns stay identical.

For example, a table keyed by account and day fits a daily event list. It does not automatically support "20 latest events across the entire tenant" or "all events for an account across the entire year" with a single `ORDER BY` query.

## 3. Default order: ASC, DESC, and multi-column composite order

### When `CLUSTERING ORDER BY` is omitted

If you create a table:

```sql
CREATE TABLE demo_events_asc (
    account_id uuid,
    event_time timestamp,
    event_id uuid,
    description text,
    PRIMARY KEY ((account_id), event_time, event_id)
);
```

Cassandra uses **ASC** as the default clustering direction for clustering columns. Inside a partition, rows with smaller `event_time` come first; rows with equal `event_time` are distinguished by `event_id`.

### When newest-first is needed

In the `events_by_account_day` table, two clustering columns are declared:

```sql
WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
```

The data in *each partition* is maintained in lexicographic order of the clustering columns with their declared directions. You can think of the comparison rule as:

1. Compare `event_time`; larger values come first because of `DESC`.
2. If `event_time` values are equal, compare `event_id`; larger values come first because of `DESC`.

Thus `event_id` acts as a **tie-breaker** so events sharing the same timestamp still have a deterministic order. Do not use `event_time` alone as the clustering key if business logic allows multiple events at the same instant: writes with the same full primary key will target the same logical row.

### Mixed directions are an intentional schema choice

Cassandra allows declaring the direction per clustering column, for example:

```sql
CREATE TABLE leaderboard_by_group (
    group_id uuid,
    score int,
    player_id uuid,
    display_name text,
    PRIMARY KEY ((group_id), score, player_id)
) WITH CLUSTERING ORDER BY (score DESC, player_id ASC);
```

This table serves descending score order, followed by ascending player ID within **one group**. When querying with `ORDER BY`, do not assume every combination of ASC/DESC is accepted. Cassandra restricts query ordering to the schema: typically the declared order or the **exact full reverse order** across the corresponding clustering columns, along with other CQL constraints. If you need to sort by an arbitrary order, you usually need to design a separate read model.

> Simply having a `score` column does not mean you can run `ORDER BY score` on any table. That column must sit in the right position within the clustering structure of the read path.

## 4. When can `ORDER BY` be used in CQL?

With `events_by_account_day`, a typical query is:

```sql
SELECT event_time, event_id, event_type, summary
FROM events_by_account_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND account_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25'
ORDER BY event_time DESC, event_id DESC
LIMIT 20;
```

The query **fully specifies the partition key** using equality while matching the clustering schema order. Cassandra can read directly from the head of that partition's clustering sequence.

With a table declared `DESC, DESC`, you can also read in the reverse direction:

```sql
SELECT event_time, event_id, event_type
FROM events_by_account_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND account_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25'
ORDER BY event_time ASC, event_id ASC
LIMIT 20;
```

Reverse reads can be served by scanning the clustering order backward. Even when valid, the actual cost of different read directions can vary depending on data, version, and workload; benchmark critical read paths.

### Practical rules

- **Specifying the exact partition** is the simplest, most predictable, and most optimizable case for queries with `ORDER BY`.
- Cassandra's `ORDER BY` is tied to **clustering columns**, not an arbitrary sort option like relational SQL.
- The columns appearing in `ORDER BY` and their directions must conform to the table's **clustering order and CQL rules**.
- Certain forms of `IN` or partition key restrictions have version-specific rules in Cassandra; do not use them to assume a global order across multiple partitions.
- `LIMIT 20` bounds the number of rows returned for the query; it does not turn a multi-partition scan into a globally ordered query.

### Invalid or unsuitable examples

**Wrong target 1 — missing full partition key:**

```sql
-- Cannot be used as a "20 latest events system-wide" query
SELECT *
FROM events_by_account_day
ORDER BY event_time DESC
LIMIT 20;
```

**Wrong target 2 — sorting on a regular column:**

```sql
-- event_type is not a clustering column of this table
SELECT *
FROM events_by_account_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND account_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25'
ORDER BY event_type ASC;
```

**Wrong target 3 — mixing directions arbitrarily:**

```sql
-- Matches neither DESC/DESC nor the reversal of both directions
SELECT *
FROM events_by_account_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND account_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25'
ORDER BY event_time DESC, event_id ASC;
```

These examples show that the same column names with different **access paths** require a different table design or processing flow. `ALLOW FILTERING` does not add general-purpose sorting capabilities to a table.

## 5. Equality and range conditions on clustering columns

Clustering order also enables reading a **contiguous slice within a partition**. For example, on Nov 25, fetch only events from 09:00 until before 10:00:

```sql
SELECT event_time, event_id, event_type
FROM events_by_account_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND account_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25'
  AND event_time >= '2026-11-25T09:00:00Z'
  AND event_time < '2026-11-25T10:00:00Z'
LIMIT 100;
```

Cassandra locates the partition using the three equality fields, then scans the required `event_time` range in clustering order. **The `DESC` direction in the schema does not invert the mathematical meaning of `>=` or `<`**: conditions still compare timestamp values normally.

### Prefix rule for clustering keys

With the clustering key `(event_time, event_id)`:

- You can use a range on `event_time` because it is the first clustering column.
- If you want to constrain `event_id` as an independent clustering column, you normally need appropriate constraints on preceding clustering columns. In the simple case, that means `event_time = ...` before filtering `event_id`.
- Once a range is used on an earlier clustering column, you cannot arbitrarily chain filters on later columns like a multi-dimensional index. Certain **tuple restriction** forms have their own rules; verify against your schema and CQL version.
- `event_type` is a regular column, not on the clustering axis; using it as a condition requires a different access path or an appropriate index mechanism, not a "free range".

Example of equality on the first column and range on the next:

```sql
SELECT event_time, event_id, event_type
FROM events_by_account_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND account_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25'
  AND event_time = '2026-11-25T09:30:00Z'
  AND event_id > 00000000-0000-0000-0000-000000000010;
```

A requirement to "filter all events with `event_id` greater than X in a day, regardless of time" should not be assumed efficient just because `event_id` is in the primary key. It is a clustering column **after** `event_time`.

### Diagram of readability along the clustering key

```mermaid
flowchart LR
    P["Equality: tenant_id + account_id + bucket_day"]
    C1["Clustering 1: event_time"]
    C2["Clustering 2: event_id"]
    R["Matching rows in partition"]
    P --> C1
    C1 -->|"equality / range per CQL rules"| C2
    C2 --> R
```

The diagram depicts key ordering; it does not mean every condition on the second column is valid when the first column only has a range condition.

## 6. What happens if you change the order of clustering columns?

Compare two candidate schemas:

**Design A — newest first within an account/day:**

```sql
PRIMARY KEY ((tenant_id, account_id, bucket_day), event_time, event_id)
-- prioritizes time-range queries and chronological ordering
```

**Design B — group by event type before time:**

```sql
PRIMARY KEY ((tenant_id, account_id, bucket_day), event_type, event_time, event_id)
-- prioritizes queries by event type, then time
```

In Design B, data is grouped by `event_type` first, and then ordered by time **within each type group**. This table can serve queries with `event_type = 'LOGIN'`, but it does not automatically produce a single timeline mixing all event types ordered by `event_time`.

| Need | Design A | Design B |
| --- | --- | --- |
| 20 latest events, any type | Natural | No shared time axis at the front |
| 20 latest `LOGIN` events | No direct `event_type` filter path | Good if type filter is mandatory |
| Events in an arbitrary time window | Good within partition | Requires appropriate type constraint to read along the time axis |
| Timeline grouped by event type | May require application processing | Closer to key order |

There is no single clustering order that is optimal for every combination of filters and sorts. Cassandra commonly embraces **multiple tables designed around read patterns**; the trade-off is updating multiple read models when data changes.

## 7. Composite partition key vs. composite clustering key

Two easily confused declarations:

```sql
-- tenant_id and account_id are both in the partition key
PRIMARY KEY ((tenant_id, account_id), event_time, event_id)
```

```sql
-- tenant_id is the partition key; account_id is a clustering column
PRIMARY KEY (tenant_id, account_id, event_time, event_id)
```

In the first form, each tenant–account pair has an independent partition; one account's events do not share a partition with another account just because they share a tenant.

In the second form, the **entire tenant** is grouped into one logical partition, and `account_id` is the first clustering column. That can create a very large or hot partition if a tenant has many accounts and events. Meanwhile, a "latest across the whole tenant" query still is not solved by `event_time` alone because rows are grouped first by `account_id`.

Therefore, distinguish:

- **Double parentheses `((...))` in a composite partition key**: decides which data is grouped into the same partition.
- **Order of columns after the partition key**: decides how data is ordered *inside* that partition.

Getting clustering right while picking the wrong partition key can still lead to high latency, hot partitions, or unsuitable queries.

## 8. Partition size, bucketing, and sorting limits

If all events for an account are stored in one partition without time bounds:

```sql
PRIMARY KEY ((tenant_id, account_id), event_time, event_id)
```

reading the 20 latest events may seem convenient. Over several years, however, a highly active account can create an oversized partition and cause issues with storage, compaction, repair, and queries.

Adding `bucket_day` to the partition key splits history by day:

```sql
PRIMARY KEY ((tenant_id, account_id, bucket_day), event_time, event_id)
```

Trade-offs:

1. **Each day is a separate partition**.
2. Listing the "20 latest events in a day" remains straightforward.
3. Listing the "20 latest events of the month" requires querying across multiple buckets or having another suitable read model.
4. Buckets can still run hot if one account generates high traffic in a single day; examine histograms/real metrics to decide between daily buckets, hourly buckets, or other splitting strategies.

### No global `ORDER BY` across buckets

Suppose we need to read two days:

```text
Partition 2026-11-25: 09:30, 09:12, 08:40, ...
Partition 2026-11-24: 23:50, 22:00, 18:10, ...
```

The two individual sequences are already sorted, yet Cassandra does not automatically combine them into one sequence using an `ORDER BY` across all partitions. The application must know which buckets to scan, bound each read, and merge/concatenate according to business order. With consecutive daily buckets and descending time queries, you can exhaust the newer day before moving to the older day. With multiple sources that may overlap in time, an explicit ordered merge algorithm is required.

Do not confuse **`IN` on the partition key** with safe, cheap, scalable global sorting. Performance and `ORDER BY` rules when touching multiple partitions have specific limitations.

## 9. Pagination in clustering order

A common scenario: an API returns the 20 latest events, and the user clicks "Load more".

```sql
SELECT event_time, event_id, event_type, summary
FROM events_by_account_day
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND account_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25'
LIMIT 20;
```

`LIMIT 20` is not equivalent to `OFFSET 0 LIMIT 20` in some SQL engines; Cassandra is not designed for pagination by arbitrarily skipping N rows.

Two concepts to distinguish:

| Concept | Purpose | Notes |
| --- | --- | --- |
| **Driver paging state** | Continue the same query from where the driver left off | Opaque token; keep the exact query, parameters, and relevant settings; do not decode it manually |
| **Application cursor** | Mark a business position, e.g. `(bucket_day, event_time, event_id)` | The application defines the next boundary condition and handles data changes between reads |

Driver paging is convenient when a user steps sequentially through pages of **the same query**. The paging token should be securely bound to the same user/tenant/filters and must not be treated as a data access permission.

For a business cursor based on clustering keys, carefully construct the boundary condition, especially with **two clustering columns**, `DESC` direction, and newly arriving writes. You cannot just use `event_time < last_event_time` if multiple events share the same timestamp: you could skip remaining events with that timestamp.

### Changing scope or order requires changing the cursor

When a user switches from:

- Nov 25 to Nov 24;
- newest-first to oldest-first;
- all events to payment events only;

that becomes a different query or read model. Do not reuse the old query's paging state; nor can you assume a cursor on the old clustering key makes sense for the new filter/sort.

### Data mutations during pagination

If new events are inserted at the top of the list after the user loads the first page, subsequent pages do not automatically become a "frozen snapshot". If strict no-duplicates, no-gaps, or point-in-time snapshot guarantees are required, design an explicit paging contract and test under concurrent writes.

## 10. Mapping clustering order in Spring Data Cassandra

Spring Data Cassandra allows representing composite keys and clustering order via annotations on the entity key. The example below illustrates the mapping structure used in **Spring Data Cassandra**; getters/setters and constructors can be added per project conventions.

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "account_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID accountId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "event_time", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructor, getters/setters, and equals/hashCode matching project conventions.
}
```

Entity containing the primary key:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_account_day")
public class EventByAccountDay {

    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("summary")
    private String summary;

    // Constructor and getters/setters matching project conventions.
}
```

In the mapping:

- Fields with `PrimaryKeyType.PARTITIONED` make up the **partition key** in ordinal order.
- Fields with `PrimaryKeyType.CLUSTERED` are **clustering columns** in ordinal order.
- `Ordering.DESCENDING` specifies the desired clustering direction for each column.
- The Java entity must match the **actual CQL schema**. Java annotations are not a mechanism to automatically alter the clustering order of an existing Cassandra table.
- If tables are created via migrations/scripts, treat the schema in Cassandra as the source of truth for the deployed structure.

**Implementation note:** The mapping snippet focuses on annotations; for direct use in an application, add constructors, accessors, proper `equals/hashCode`, and Spring Data configuration matching your project version. For property/annotation names or schema generation behavior, always check the exact Spring Data Cassandra and Cassandra driver versions in use.

### Repository expressing the matching read path

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventByAccountDayRepository
        extends CassandraRepository<EventByAccountDay, EventKey> {

    @Query("""
        SELECT tenant_id, account_id, bucket_day,
               event_time, event_id, event_type, summary
        FROM events_by_account_day
        WHERE tenant_id = ?0
          AND account_id = ?1
          AND bucket_day = ?2
        LIMIT 20
        """)
    List<EventByAccountDay> findLatestInDay(
        UUID tenantId,
        UUID accountId,
        LocalDate bucketDay
    );
}
```

Because the table declares `DESC, DESC` clustering, this simple query leverages the default order when reading rows in the partition. A repository method named like `findByEventTypeOrderByEventTimeDesc(...)` **without the partition key** will not become a good query merely because it is valid Java syntax.

When the application needs custom paging, statements, or query options, you can use `CassandraTemplate` or appropriate driver capabilities. Either way, the resulting CQL must obey the defined partition key and clustering order.

### Do not confuse framework `Sort` with arbitrary `ORDER BY`

An API accepting a client-supplied sort field, such as `sort=summary,asc`, may be a common experience with SQL databases. With Cassandra, do not directly translate any arbitrary field into an `ORDER BY`. Publish a **supported set of sort options** backed by actual CQL tables; remaining options require another read model or engine.

If the UI genuinely requires many different sort orders over the same data, weigh the cost of maintaining multiple tables against product needs rather than exposing an open-ended sort API and handling query failures at runtime.

## 11. Clustering order and consistency are two separate decisions

Suppose a keyspace has RF = 3 and the event query runs with `LOCAL_QUORUM`. Cassandra requires a local replica quorum to respond per the consistency policy; **clustering order remains the order of rows within a partition**.

- **Partition key**: determines the partition and where replicas live.
- **Clustering columns/order**: determines the ordering and read range *within a partition*.
- **Consistency level**: determines the acknowledgment condition for a request when interacting with replicas.
- **Paging**: determines how multi-page results are returned without changing keys or consistency.

Results sorted properly by clustering key do not guarantee that every DC holds the latest data at that exact instant. For critical requirements, choose the appropriate CL and understand cluster convergence latency. Conversely, raising CL does not make `ORDER BY summary` a valid query.

## 12. Evaluating performance of an ordered query

"Can run" and "runs well at real scale" are two different levels. For an account/day table, check:

| Question | Performance implication |
| --- | --- |
| Is there full equality on the partition key? | Avoids querying too many partitions |
| Does clustering order match screen order? | Minimizes out-of-database sorting |
| Can results be bounded via `LIMIT`/page size? | Reduces data and memory per read |
| How does rows/partition grow? | Detects large partitions |
| Are some accounts overly "hot"? | Detects token/partition load skew |
| Does the query frequently read in reverse order? | Requires measuring actual latency for that workload |
| Must multiple buckets be read and merged? | Increases request count and cursor complexity |
| Must multiple read models be synchronized? | Increases write amplification and divergence risk |

A practical verification process:

1. Write down **real read patterns**: inputs, sort, filters, page size.
2. Write the CQL query against the candidate schema, not just a repository method.
3. Verify query validity on the target Cassandra version.
4. Test across varying partition sizes and concurrent load; record p95/p99, read timeouts, returned payload sizes, and node load.
5. Adjust keys/buckets or add read models if requirements are not met.

Do not use `ALLOW FILTERING` as a substitute for designing clustering keys; it does not provide a general-purpose distributed sorting mechanism.

## 13. Typical design patterns

### Pattern A — device logs

**Requirement:** view temperature readings for a device on a given day, newest first.

```sql
CREATE TABLE readings_by_device_day (
    device_id uuid,
    bucket_day date,
    recorded_at timestamp,
    reading_id uuid,
    temperature double,
    PRIMARY KEY ((device_id, bucket_day), recorded_at, reading_id)
) WITH CLUSTERING ORDER BY (recorded_at DESC, reading_id DESC);
```

Strengths: uses `device_id`/`bucket_day` equality, ranges on `recorded_at`, and reads the head of the partition efficiently. Limitation: cannot fetch "top 100 highest temperatures across all devices" with `ORDER BY temperature` on this table.

### Pattern B — document version history

**Requirement:** latest version over time for a document.

```sql
CREATE TABLE versions_by_document (
    document_id uuid,
    version_no bigint,
    created_at timestamp,
    author_id uuid,
    PRIMARY KEY ((document_id), version_no)
) WITH CLUSTERING ORDER BY (version_no DESC);
```

`version_no` is the clustering column; querying the exact partition with `LIMIT 1` yields the record with the highest version. This example shows that clustering order does not have to be chronological: it should follow the **business sort key**. Ensure version number assignment does not collide under concurrent writes.

### Pattern C — group leaderboard

**Requirement:** top 50 highest-scoring players in a tournament/group.

```sql
CREATE TABLE scores_by_group (
    group_id uuid,
    score int,
    player_id uuid,
    updated_at timestamp,
    PRIMARY KEY ((group_id), score, player_id)
) WITH CLUSTERING ORDER BY (score DESC, player_id ASC);
```

This table serves rankings **within a single group**. When `score` changes, the clustering key also changes, meaning the update workflow must delete the record at the old key and write the record at the new key, accounting for idempotency and consistency. If all players share one oversized/hot group, revisit the model and volume.

## 14. Common misconceptions

| Misconception | Consequence | Correct understanding |
| --- | --- | --- |
| "Having `CLUSTERING ORDER BY` means cluster-wide sorting." | Broken API design for system-wide top N | Clustering order exists **only within each partition** |
| "Any column in the table can be put in `ORDER BY`." | CQL rejected or large external sort needed | `ORDER BY` is constrained by the clustering schema |
| "`ORDER BY` can flip each column independently." | Invalid direction combination | Choose the declared order or its exact full reversal |
| "Two clustering columns can be filtered arbitrarily regardless of order." | Invalid or inefficient query | Follow prefix and range rules |
| "Using the same column names while changing the partition key changes nothing." | Data gets dumped into an oversized partition | The partition key determines the scope being sorted |
| "`LIMIT 20` is enough to build page 2." | No position to resume from | Use paging state or a business cursor |
| "ASC/DESC determines whether data is fresh or stale." | Confusing sort order with data freshness | It is display order; freshness still depends on writes, CL, and replicas |
| "Spring Data supports `Sort`, so Cassandra supports every sort." | Runtime errors or unsuitable queries | Design sort options around CQL capabilities |
| "Reading across days then `ORDER BY` produces a sorted monthly list." | Incorrect display order | Design multi-bucket merging and cursors |

## 15. Practice exercises

### Exercise 1 — identify partition and order

Given the table:

```sql
CREATE TABLE comments_by_post (
    post_id uuid,
    created_at timestamp,
    comment_id uuid,
    author_id uuid,
    body text,
    PRIMARY KEY ((post_id), created_at, comment_id)
) WITH CLUSTERING ORDER BY (created_at DESC, comment_id ASC);
```

Answer:

1. Can you fetch the 10 latest comments of **a single post**?
2. Can you fetch the 10 latest comments **across the entire system** with a single `ORDER BY created_at DESC`?
3. With this schema, what is the valid reverse order reversing both clustering columns?
4. How are two comments with the same `created_at` ordered?

<details>
<summary>Suggested answers</summary>

1. Yes, using `WHERE post_id = ... LIMIT 10` within the exact partition.
2. No. Posts belong to different partitions and there is no system-wide clustering order.
3. `ORDER BY created_at ASC, comment_id DESC` is the corresponding reverse order.
4. By `comment_id ASC` when `created_at` is equal.

</details>

### Exercise 2 — evaluate filters and sorts

For the `events_by_account_day` table from the beginning of the lesson, evaluate these requirements:

| Read pattern | Fits the current schema? | Why? |
| --- | --- | --- |
| View 20 latest events for an account in a day | ... | ... |
| View events for an account in a day from 08:00 to 10:00 | ... | ... |
| View all `LOGIN` events across all accounts in a tenant | ... | ... |
| Sort events for an account in a day by `summary ASC` | ... | ... |

<details>
<summary>Suggested answers</summary>

- The first two requirements fit because the full partition key is known and the `event_time` clustering column is used.
- The third requirement needs another access path/read model or a suitable indexing system after analyzing the data.
- The fourth requirement is not supported by the current clustering order; `summary` is a regular column.

</details>

### Exercise 3 — choose key order

Problem: a task management system displays tasks for a team with `status = 'OPEN'`, sorted by descending priority, then ascending creation time.

Propose a partition key and clustering columns, and explain what happens when a task changes status or priority.

<details>
<summary>Suggested answers</summary>

A candidate read model:

```sql
CREATE TABLE tasks_by_group_status (
    group_id uuid,
    status text,
    priority int,
    created_at timestamp,
    task_id uuid,
    title text,
    PRIMARY KEY ((group_id, status), priority, created_at, task_id)
) WITH CLUSTERING ORDER BY (
    priority DESC,
    created_at ASC,
    task_id ASC
);
```

Querying with exact `group_id` and `status` reads in `priority DESC`, then `created_at ASC` order. If a task transitions status or changes priority, the row's key in the read model changes; you must handle deleting the old entry/writing the new entry and managing consistency. For very large teams, add a partition splitting strategy or business limits.

</details>

## 16. Design checklist before writing a repository

- [ ] Identified the specific read pattern and confirmed the partition key is supplied in every request.
- [ ] Distinguished **partition key fields** from **clustering column order**.
- [ ] Chosen ASC/DESC directions matching the most common read pattern.
- [ ] Added a tie-breaker if sort key values can collide.
- [ ] Verified range requirements against clustering column order.
- [ ] Confirmed optional sort/filter fields are actually supported by the schema.
- [ ] Defined partition/bucket boundaries and cases requiring multi-result merging.
- [ ] Prepared a paging state/cursor solution for long lists.
- [ ] Considered partition size, hot partitions, latency, and concurrent write impact.
- [ ] Verified entity mapping, clustering order annotations, and actual CQL emitted/executed by Spring Data Cassandra.
- [ ] Separated replica consistency requirements from data ordering requirements.
- [ ] Tested queries with near-production data volumes and the CQL constraints of the target version.

**Key takeaway:** The partition key answers *"within which data set are we sorting?"*; clustering columns answer *"along which axis are rows in that set ordered?"*; `CLUSTERING ORDER BY` answers *"what is the default direction along that axis?"*. When query scope crosses a single partition, the application must have a proper read/merge design. When sort requirements exceed clustering order, adjust the read model instead of assuming a repository can synthesize a distributed sort.
