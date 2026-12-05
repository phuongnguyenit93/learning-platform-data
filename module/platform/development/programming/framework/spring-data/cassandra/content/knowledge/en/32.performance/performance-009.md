# Impact of Tombstones, Large Collections, and Expired Data

## 1. Why Can a Table with Little Visible Data Still Be Slow?

In **Spring Data Cassandra**, repositories, `CassandraTemplate`, and `CqlSession` let applications read and write Cassandra via entity mapping or CQL. However, query response time does not depend solely on **how many rows remain visible**. Cassandra is a distributed database built around memtables, SSTables, and compaction. Deletion markers (**tombstones**), **TTL expiration**, and unbounded collections can make actual storage work far larger than the number of returned records.

For example, an app stores a user's notification history. The API asks for only 20 active notifications, yet most older notifications have already expired via TTL. To locate 20 live rows, Cassandra may have to scan past large volumes of expired data. If the entire history is stuffed into a huge `list` column on a single row, reading, serializing, and updating it also become expensive.

This lesson belongs to the **Performance** chapter and focuses on three questions:

1. How are tombstones created, read, and purged?
2. Why do oversized `list`, `set`, and `map` columns strain heap, I/O, network, and compaction?
3. How do you design tables around queries, partition keys, TTLs, and paging to prevent these issues upfront?

The goal is not eliminating every tombstone. Tombstones are essential for Cassandra to preserve deletion correctness across replicas. What needs optimization is the **number of tombstones scanned per query, partition size, and the cost of retaining expired data**.

## 2. What Is a Tombstone?

When deleting data, Cassandra does not immediately seek and physically erase every copy across all SSTables. Instead, a **tombstone** records that the corresponding data was deleted at a specific timestamp. This marker tells a recovering replica that older data is no longer valid.

Operations that commonly create or lead to tombstones include:

| Source | Example | What to Watch Out For |
|---|---|---|
| Deleting a row or partition | `DELETE FROM event_by_user WHERE ...` | Writes a range/partition deletion marker inspected during reads and compaction. |
| Deleting a column or collection element | `DELETE labels['obsolete'] ...` | Writes a deletion marker for that cell or element. |
| Writing `null` via mapping or explicit CQL | Updating a column to null | In Cassandra, null generally acts as a column deletion; check how your mapper generates CQL. |
| TTL-expired values | `INSERT ... USING TTL 3600` | Data stops appearing after expiration; underlying storage still awaits safe cleanup. |
| Overwriting/removing collection elements | Replacing or removing part of a collection | Can increase cells/tombstones merged on read. |

Example:

```sql
-- Delete a row by full primary key.
DELETE FROM notification_by_user
WHERE user_id = ?
  AND notification_id = ?;

-- Insert with a one-hour time to live.
INSERT INTO notification_by_user (
    user_id, notification_id, message
) VALUES (?, ?, ?)
USING TTL 3600;
```

In the first statement, a tombstone is written so stale replicas cannot resurrect the old row. In the second, once TTL expires, the data becomes logically invalid over time; disk space reclamation does not happen simultaneously at expiration time.

### 2.1. Lifecycle of a Tombstone

```mermaid
flowchart TD
    A[Write DELETE or TTL expiration] --> B[Tombstone / expired data]
    B --> C[Read: merge versions and filter invalid data]
    B --> D[Compaction: evaluate data records and tombstones]
    D --> E{Eligible for safe removal?}
    E -->|No| F[Retain in new SSTables]
    E -->|Yes| G[Drop eligible data and tombstones]
    F --> D
```

**Key point:** "No longer returned by `SELECT`" and "no longer occupying disk space" are two different milestones. A tombstone continues participating in read work or compaction until it qualifies for safe removal.

### 2.2. Why Can't Tombstones Be Erased Immediately?

Cassandra distributes data across replicas. Suppose one replica goes offline:

1. Replicas A and B hold `status = ACTIVE`.
2. The application deletes the record; replica A receives the delete, while replica B is offline.
3. If replica A purged the tombstone immediately and replica B later came back with the old value, the deleted value could be restored during synchronization.

This phenomenon is known as **zombie data**. That is why tombstone eviction depends on retention grace periods, repairs, and compaction rules; tombstones cannot be treated as harmless garbage safe to delete the instant they appear.

## 3. How Do Tombstones Affect Query Performance?

Cassandra optimizes queries by partition key and clustering key. When reading a partition, it may read and merge data from the memtable and multiple SSTables, compare timestamps to determine live state, and discard deleted cells or rows.

A query returning 20 rows may scan far more than 20 logical rows:

```text
User A's partition (clustering-key read order)
[TTL expired] [deleted] [live] [TTL expired] [TTL expired]
[deleted] [live] [deleted] ... [live]

SELECT ... LIMIT 20
=> Must find 20 live rows; LIMIT does not guarantee scanning only 20 slots.
```

Costs show up in:

- **CPU:** reconciling cell versions, checking tombstones and TTLs.
- **I/O:** opening/reading multiple SSTables or data slices to find live entries.
- **Memory and allocation:** buffering intermediate results or large partitions.
- **Tail latency (`p95/p99`):** specific partitions accumulating far more tombstones than average.
- **Compaction:** extra work processing deleted records and obsolete versions.
- **Availability:** queries scanning excessive tombstones can trigger warnings or fail under Cassandra's configured safety thresholds.

Supported Cassandra versions expose settings like `tombstone_warn_threshold` and `tombstone_failure_threshold`. They warn or abort individual queries scanning too many tombstones; **they are not limits on total tombstones allowed in a table**. Verify exact values and behavior on your running Cassandra version.

### 3.1. Why Does the Partition Key Govern Impact?

Consider a notifications table with primary key `((user_id), created_at)`. If one user accumulates millions of notifications, all of them sit in one partition. Fetching the latest notifications may run into a wide partition filled with deleted/expired rows.

Splitting data by **user + time bucket** keeps each time-bounded query tightly scoped. In exchange, the application must know which buckets to read and potentially merge results across buckets. Choose bucket width based on write rate, record count, and query patterns; no single day count or row count is universally optimal.

### 3.2. Tombstones Are Not the Only Cause of Slow Queries

A query can be slow because of hot partitions, poorly keyed queries, many SSTables, compaction backlogs, CPU saturation, network congestion, GC, consistency level, or retries. Seeing tombstones in a trace is **not enough** to blame all latency on tombstones. Correlate tombstones scanned, partition size, returned rows, compaction activity, and observed latency.

## 4. TTL-Expired Data: Functionally Convenient, Operationally Non-Free

TTL tells Cassandra to treat expired data as dead automatically. TTL can be set per write statement or as a table default depending on the data model.

```sql
CREATE TABLE session_by_id (
    session_id uuid PRIMARY KEY,
    user_id uuid,
    state text
) WITH default_time_to_live = 86400;

-- Write with a 600-second TTL for values written by this statement.
INSERT INTO session_by_id (session_id, user_id, state)
VALUES (?, ?, 'ACTIVE')
USING TTL 600;

-- Check remaining TTL on an existing column.
SELECT state, TTL(state)
FROM session_by_id
WHERE session_id = ?;
```

In this example, `default_time_to_live = 86400` sets a 24-hour default TTL; `USING TTL 600` overrides TTL for values written by that statement. TTL is measured in seconds and applies to regular cell values, not to primary key columns as an independent row liveness counter.

### 4.1. Three Distinct Moments in Time

Suppose an application writes an event at 09:00 with a one-hour TTL:

| Time | Business State | Likely Storage State |
|---|---|---|
| 09:00 | Event is active | Data is written into storage. |
| 10:00 | Event TTL expires; no longer returned as live data | Expired data may still remain inside SSTables. |
| After 10:00 | Event remains invisible | Compaction purges data/tombstones once safety conditions are met. |

Never assume "one-hour TTL" means disk space is reclaimed exactly one hour later. Disk usage depends on compaction strategy, SSTable age, ratio of expired data, replica repairs, and temporal data distribution.

### 4.2. Rewriting Can Shift Expiration Time

```sql
UPDATE session_by_id
USING TTL 600
SET state = 'ACTIVE'
WHERE session_id = ?;
```

If a client retries after a timeout, TTL on rewritten cells can reset relative to the new write. That can unintentionally extend a session. If business logic demands "expires strictly at 10:00," store an **absolute deadline** and check it during reads/processing instead of relying solely on identical retry timestamps.

### 4.3. TTL Does Not Replace Storage Lifecycle Design

TTL fits caches, bounded-lifetime events, and self-expiring state. Still consider:

- Do different data types in the same table need different TTLs?
- Do updates to old data or late-arriving writes mix timestamps across SSTables?
- Are there audit, history, or recovery requirements after TTL expiration?
- Do reads frequently scan across long time spans packed with mostly expired data?
- Should partitions be time-bucketed or historical data moved to another model?

TTL caps logically live data; it cannot fix a flawed partition key or queries scanning long stretches of expired records.

## 5. Large Collections: More Than Just Byte Size

Cassandra provides `list`, `set`, and `map` collections. They work well when a collection is **small, strictly bounded**, and fetched alongside its entity. Problems arise when applications use collections to accumulate logs, notifications, change histories, or unbounded time-ordered lists.

Risky design example:

```sql
CREATE TABLE user_activity_by_id (
    user_id uuid PRIMARY KEY,
    recent_actions list<text>,
    labels set<text>,
    attributes map<text, text>
);
```

If `recent_actions` keeps getting appended endlessly, a single row can swell over time.

### 5.1. Collection Types Have Distinct Characteristics

| Type | Valid Use Case | Risk When Unbounded |
|---|---|---|
| `list<text>` | Small, bounded ordered list | Appending/prepending grows history, reads many cells, element deletes create tombstones; positional updates add read/write cost. |
| `set<text>` | Small group of unique tags | Too many items raise read/comparison/storage cost; element removals generate tombstones. |
| `map<text,text>` | Small, relatively stable attributes | Using dynamic event keys turns the map into an unbounded store; key deletes and overwrites add merge work. |
| `frozen<...>` | Small composite value updated as a whole | Cassandra treats it as a single blob; modifying one part usually rewrites the entire value—unfit for large, frequently updated sets. |

For **non-frozen** collections, Cassandra stores elements as separate cells. Cost comes not only from returned bytes, but also cell count, metadata, version reconciliation, and tombstones. With `frozen`, the value is handled atomically as a single cell, sacrificing partial element updates.

### 5.2. Removing Elements Still Generates Tombstones

```sql
UPDATE user_activity_by_id
SET labels = labels + {'spring-data', 'cassandra'}
WHERE user_id = ?;

-- Remove an element from a set.
UPDATE user_activity_by_id
SET labels = labels - {'deprecated'}
WHERE user_id = ?;

-- Remove an entry from a map.
DELETE attributes['obsolete']
FROM user_activity_by_id
WHERE user_id = ?;
```

Removing an item from a collection does not immediately purge old copies from SSTables. Continuous additions and removals on a collection accumulate tombstones that must be reconciled on read.

### 5.3. Why Avoid Using `list` as an Event Log?

```sql
UPDATE user_activity_by_id
SET recent_actions = recent_actions + ['opened-booking']
WHERE user_id = ?;
```

Problems that emerge:

1. Row and collection size grow with user age, creating load skew.
2. An API needing only the 20 newest events still deserializes/processes a much larger collection structure.
3. Retries after timeouts are not naturally idempotent: the same element can be appended multiple times.
4. No time-based partition/bucket exists to bound history scans.
5. Paginating events by time becomes awkward and unnatural compared to one row per event.

**Practical rule:** Whenever items can grow per event/day/month, favor **one row per event** ordered by clustering keys rather than an unbounded list in one row.

## 6. Redesigning the Table Around Queries and Time

Suppose the requirement is: "Display a user's 100 newest notifications, supporting pagination to older pages; retain data for 30 days."

This is a time-ordered query by `user_id` with retention. Instead of a collection, model a table:

```sql
CREATE TABLE notification_by_user_day (
    user_id uuid,
    bucket_day date,
    created_at timestamp,
    notification_id uuid,
    category text,
    message text,
    PRIMARY KEY ((user_id, bucket_day), created_at, notification_id)
) WITH CLUSTERING ORDER BY (created_at DESC, notification_id DESC)
  AND default_time_to_live = 2592000;
```

Here:

- `(user_id, bucket_day)` is the **composite partition key**: all notifications for one user on one day live in one partition.
- `created_at` and `notification_id` form the **clustering key**: newest-first order with ID tie-breaking for identical timestamps.
- `default_time_to_live = 2592000` equals 30 days for values written using the default TTL, matching the retention requirement.
- Every notification is an independent row; new events append without rewriting a giant collection.

Querying a single bucket:

```sql
SELECT notification_id, created_at, category, message
FROM notification_by_user_day
WHERE user_id = ?
  AND bucket_day = ?
LIMIT 100;
```

This targets one partition and reads in clustering order. If one day has fewer than 100 notifications, the service advances to earlier daily buckets until enough items are gathered. Design paging state to track the active bucket alongside that bucket's page cursor; avoid relying on a global `OFFSET`.

**Trade-off:** Daily buckets fit many systems yet may still grow too large if a user generates millions of events/day; conversely, overly small buckets multiply partition counts and multi-bucket reads for history views. Pick day/hour/other groupings from real partition sizes, write rates, and read patterns.

### 6.1. When Should Partition Size Bounds Be Clarified?

Measure:

- Maximum rows and cells per partition.
- Partition byte size at `p50/p95/p99` and worst-case max.
- Growth rate over time and event volume for the hottest user.
- Number of days/buckets an API reads to assemble one page.
- Ratio of live rows per bucket and tombstones scanned per query.

A huge partition can still be slow even with few tombstones; conversely, tombstones elsewhere in a table may not hurt reads that never scan that slice. Always evaluate on a **real workload**.

### 6.2. Avoid Bulk Deletes Just to Purge Aged Data

When retention is fixed and TTL applies, letting records expire automatically is usually cleaner than periodic bulk-delete jobs:

```sql
DELETE FROM notification_by_user_day
WHERE user_id = ?
  AND bucket_day = ?;
```

Partition-level `DELETE` also writes a tombstone. It does not reclaim disk immediately and can impact reads over that bucket if older replicas/data remain. Still, user-requested, privacy, or business deletions may be mandatory; in those cases, design explicit deletion paths, repairs, and measure cost rather than trying to avoid deletes altogether.

## 7. Compaction and When Disk Space Is Reclaimed

Cassandra writes immutable SSTables, and compaction later merges SSTables and drops expired/deleted data once safety conditions hold. Effectiveness depends on **compaction strategy**, timestamp distribution, overlapping SSTables, `gc_grace_seconds`, and replica health.

### 7.1. `gc_grace_seconds`: A Safety Window, Not a Garbage-Collection Timer

`gc_grace_seconds` defines how long Cassandra retains tombstones to protect replicas that may have missed a delete. It is **not a timer** promising tombstones disappear the instant that interval elapses.

Illustrative syntax example:

```sql
ALTER TABLE notification_by_user_day
WITH gc_grace_seconds = 864000;
```

Ten days above only illustrates syntax. **Do not copy this setting as a universal recommendation.** Choosing a value must consider repair schedules, maximum replica downtime, topology, and Cassandra version behavior. Setting `gc_grace_seconds = 0` solely to purge tombstones faster risks resurrecting deleted data if safety prerequisites are unmet.

Even after the grace period passes, expired/deleted data can still occupy disk until an eligible compaction runs and safety rules permit removal.

### 7.2. When Does `TimeWindowCompactionStrategy` (TWCS) Fit?

For **mostly append-only time-series data** with relatively uniform TTLs where records from the same period arrive together, `TimeWindowCompactionStrategy` (**TWCS**) groups SSTables into time windows, allowing whole expired SSTables to be dropped cleanly.

Example configuration to study and benchmark:

```sql
ALTER TABLE notification_by_user_day
WITH compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
```

**Prerequisites to review before adopting:**

1. Workload is predominantly append-only with minimal random updates/deletes.
2. TTLs and write timestamps are relatively uniform within each window.
3. Minimal late-arriving historical writes, repairs, or overwrites mixing timestamps across SSTable windows.
4. Window size matches write rate and retention; monitor compaction backlogs and actual SSTable sizes.

TWCS is not a blanket default for every TTL table. For workloads with frequent updates or overwrites of old cells, benchmark alternative compaction strategies on representative environments; changing strategies strongly affects read/write amplification.

### 7.3. Why Avoid Triggering Major Compaction as a Quick Fix?

Major compaction can consume heavy I/O, CPU, and temporary disk space; under certain strategies and workloads, it can also reshape SSTable layout unexpectedly. Consider manual compaction operations only after diagnosing root causes, evaluating side effects, and planning operations safely. Sustainable fixes usually begin with **data modeling, TTLs, query paths, and partition distribution**.

## 8. Symptoms and Observation Methods

When reads gradually degrade over weeks of operation, collect evidence from both the application and Cassandra.

| Observation | Likely Signal | Next Check |
|---|---|---|
| `p99` latency rises while returned rows stay small | Scanning many tombstones or hitting a hot partition | Query tracing, tombstones scanned, partition size. |
| Disk usage does not drop right after TTL expires | Expired data still sits in SSTables | Compaction strategy, SSTables, grace/repairs. |
| Tombstone scan warnings | A query scans large amounts of deleted/expired data | Exact CQL, partition key, clustering range, TTL/delete history. |
| Certain users are dramatically slower | Skew into hot/large partitions | Partition byte size, cell count, bucket count. |
| Reading entities with huge collections is slow | Excessive cells/bytes returned or decoded | Element count per record; whether full collection is truly needed. |
| Compaction backlog and disk I/O climb | Heavy SSTable merge workload | Pending compactions, write rate, TTL distribution. |

### 8.1. Common Diagnostic Tools

In test environments, start with:

```bash
# Table statistics; exact flags depend on Cassandra release.
nodetool tablestats my_keyspace.notification_by_user_day

# Active and pending compaction status.
nodetool compactionstats

# Internal thread-pool statistics.
nodetool tpstats
```

Use controlled `cqlsh` tracing:

```sql
TRACING ON;

SELECT notification_id, created_at
FROM my_keyspace.notification_by_user_day
WHERE user_id = ?
  AND bucket_day = ?
LIMIT 100;

TRACING OFF;
```

In real `cqlsh`, replace placeholders with valid UUID/date literals or run a bound statement via the driver; the snippet illustrates the query shape to measure. Tracing adds overhead, so enable it selectively in test/staging or under production troubleshooting procedures.

Other version-dependent telemetry sources include Cassandra system tables and JMX/metrics for **tombstones scanned per read**, read latency, SSTable counts, and compaction stats, paired with Java Driver metrics for latency, timeouts, retries, and in-flight counts. Exact metric names and paths vary by Cassandra and driver version.

### 8.2. Interpreting Signals Accurately

If a query returns 20 rows in 800 ms, do not immediately blame tombstones. Record:

- The query and bind parameters, especially partition/bucket values.
- Live rows returned vs. tombstones/cells scanned (if tracing reports them).
- SSTable count/size and data fragmentation.
- `p50`, `p95`, `p99` latency across repeated runs after warm-up.
- Concurrency, read consistency, CPU, I/O, GC, and compaction state during measurement.

Only after correlating deleted/expired data volume with execution cost do you have solid grounds to tune TTLs, buckets, or read paths.

## 9. Spring Data Cassandra: Impact on Repositories, Templates, and Paging

Spring Data Cassandra provides entity-to-table mapping, repositories, and `CassandraTemplate`. However, the mapper **neither turns a huge collection into cleanly paginated rows** nor eliminates storage-layer tombstone cost.

Entity example matching the one-row-per-notification table:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class NotificationKey {
    @PrimaryKeyColumn(name = "user_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID userId;

    @PrimaryKeyColumn(name = "bucket_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketDay;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "notification_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED)
    private UUID notificationId;

    // Getters/setters and equals/hashCode must be implemented properly.
}

@Table("notification_by_user_day")
public class Notification {
    @PrimaryKey
    private NotificationKey key;

    private String category;
    private String message;

    // Getters/setters/constructors for Spring Data mapping.
}
```

These classes illustrate mapping layout; in a real Java project, put each public class in its own file, complete constructors/getters/setters/`equals`/`hashCode`, and configure the keyspace. Entity field names must match your active naming strategy or declare `@Column(name = "...")` explicitly.

### 9.1. Repository `findAll()` Is Unsuitable for Unbounded History

If an API needs only the latest page of 100 notifications, never load an entire partition/history via `findAll()` and call `subList(0, 100)` in the JVM. That pushes cost onto Cassandra, the network, and heap while solving neither collection bloat nor tombstones.

Instead:

1. Resolve the partition key from the request: `user_id` and `bucket_day`.
2. Query CQL using the exact key and clustering order.
3. Cap returned results and use appropriate paging state/fetch size; keep the query and bind parameters identical across pages using that paging state.
4. When crossing day boundaries, explicitly advance to the next bucket and merge streams as needed.
5. Track how many buckets must be read to serve a single page—this is a key health indicator for your partitioning scheme.

Cassandra does not support efficient `OFFSET` pagination like many relational databases; driver paging state resumes result scans, yet it cannot make a partition-less query cheap. If total page counts are requested, avoid running `COUNT(*)` over huge datasets on every request.

### 9.2. Setting Page Size on a Java Driver Statement

Driver-level example when controlling CQL and page size directly:

```java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public ResultSet loadRecentNotifications(
        CqlSession session, UUID userId, LocalDate day) {

    SimpleStatement statement = SimpleStatement.builder("""
            SELECT notification_id, created_at, category, message
            FROM notification_by_user_day
            WHERE user_id = ? AND bucket_day = ?
            """)
        .addPositionalValues(userId, day)
        .setPageSize(100)
        .build();

    return session.execute(statement);
}
```

`setPageSize(100)` is the **driver's requested page size**, not a cap on total returned records. With the synchronous driver, `ResultSet` can automatically fetch subsequent pages as the app iterates. If the API may emit at most 100 items, enforce explicit stop/limit logic rather than iterating through the entire `ResultSet` blindly. With reactive APIs, manage backpressure and subscriber demand explicitly.

In Spring Data Cassandra, whether choosing repositories, templates, or direct CQL, verify how your exact version handles paging, `Slice`, and limits. Data access abstractions never replace partition design and read bounds.

## 10. Repeatable Performance Testing Workflow

Never judge a strategy from "it ran fast once." Prepare datasets modeling realistic distributions and compare quantitatively.

### 10.1. Three Data Scenarios

| Scenario | Dataset | What to Prove |
|---|---|---|
| A — Few tombstones | Many live rows, well-sized partitions/buckets | Baseline latency of properly partitioned queries. |
| B — Heavy TTL expiration and deletes | Same live row count as A, plus large deleted/expired history | Differences in tombstones scanned, latency, and compaction. |
| C — Bloated collections | Each user accumulates many `list`/`map` items; baseline against one-row-per-event | Read/write cost, payload size, heap/GC, and pagination. |

Hold conditions constant across comparisons: node count/replication, consistency, hardware, concurrency, payloads, read/write traffic, partition counts, and driver settings. Run enough iterations after warm-up and compare percentiles rather than averages alone.

### 10.2. Metrics to Collect

- **Read latency:** `p50`, `p95`, `p99` per query and across partition sizes.
- **Tombstones scanned:** deleted markers or expired cells inspected per read, where provided by metrics/tracing.
- **Rows scanned vs. rows returned:** gap between actual storage work and API items delivered.
- **SSTable count / bytes / pending compactions:** storage pressure indicators.
- **Allocation, GC, CPU, I/O, and network:** spots bottlenecks outside Cassandra itself.
- **Write latency, timeouts, and retries:** catches design changes that unintentionally inflate write load.
- **Upper-percentile partition size / cell count:** crucial for hot users or wide buckets.

Never apply one rigid `p99` or partition-size threshold to every application; targets depend on SLOs, hardware limits, and workloads. Any compaction or TTL adjustment must evaluate **both read latency and write cost**.

### 10.3. Measuring Before and After Changes

```mermaid
flowchart LR
    A[Define SLOs and target queries] --> B[Generate realistic data distribution]
    B --> C[Capture baseline and traces]
    C --> D[Identify bottleneck]
    D --> E[Adjust one factor: bucket, TTL, collection, or compaction]
    E --> F[Re-run under identical load; compare P95/P99, CPU, I/O]
    F --> G{Meets SLO without added risk?}
    G -->|No| D
    G -->|Yes| H[Roll out with monitoring]
```

Usually prioritize reviewing queries, partitions, and data bounds first, before touching complex operational tuning like compaction.

## 11. Real-World Scenarios and How to Handle Them

### 11.1. "We Deleted 80% of Data, Yet Disk Usage Barely Dropped"

**Interpretation:** Cassandra marked the data deleted, yet old SSTables remain; space reclamation waits on compaction and safety conditions. Deletes themselves also generate extra write work.

**How to investigate:** check deletion timing, `gc_grace_seconds`, repair schedule, pending compactions, strategy, SSTable age, and data distribution. Avoid rushing to set grace to 0 or triggering major compaction in production merely to shrink a disk chart.

**Sustainable fix:** if data has a fixed retention window, evaluate TTL paired with time bucketing and an appropriate compaction strategy. If on-demand deletes are required, design controlled deletion workflows and account for side effects.

### 11.2. "A `LIMIT 20` Query Still Times Out Even Though It Needs Only 20 Notifications"

**Interpretation:** `LIMIT 20` caps returned live rows; it does not guarantee Cassandra inspects only 20 positions. If rows at the front of the clustering range all expired via TTL, the query must skip over them.

**How to handle:** measure tombstones scanned and check for wide partitions; query via `user_id + bucket` or avoid scanning across expired time ranges. If very long history is required, consider time-segmented lookup and archiving policies.

### 11.3. "Everything Is Fast Except for Users with Huge Numbers of Tags"

**Interpretation:** User `set` or `map` columns can grow unchecked. The API fetches the whole entity even when the UI needs only a subset.

**How to handle:** define strict business bounds for small tag sets. If items grow continuously, move to an indexed/clustered table keyed appropriately like `tag_by_user` or a query-specific lookup table. Avoid stuffing tens of thousands of items into one collection just for mapping convenience.

### 11.4. "We Enabled TTL, Yet Queries Keep Getting Slower"

**Interpretation:** TTL expires data logically without guaranteeing immediate SSTable cleanup; reading across TTL-expired regions still costs work. Frequent updates to older records can also overlap SSTables across time windows.

**How to handle:** partition by time buckets, verify compaction strategy compatibility with the write model, and measure expired data per window and partition. Enable TTL only when retention matches business semantics—never as a blind "performance toggle."

## 12. Misconceptions to Avoid

**"Tombstones are a design bug so all of them must be eliminated."** False. Tombstones let replicas know data was deleted. The problem occurs when queries scan too many tombstones or overhead breaches SLOs.

**"Once TTL expires, disk space is freed immediately."** False. TTL governs visibility; disk reclamation depends on compaction and safety conditions.

**"`LIMIT 10` always reads only 10 rows."** False. Cassandra may skip through deleted/expired entries or multiple cell versions to gather enough live rows.

**"A collection sits in one column so reading it is always cheap."** False. Collections can hold many cells, huge byte sizes, and tombstones; they are especially unsuited for unbounded history.

**"Switching every collection to `frozen` fixes performance."** False. `frozen` manages the entire value as a single unit and usually rewrites everything on update; it is a trade-off, not a data-splitting mechanism.

**"Just raising `tombstone_failure_threshold` stops slow queries."** False. Raising thresholds only alters guardrails/alerts in certain versions without reducing the data scanned.

**"Setting `gc_grace_seconds = 0` is the default optimization for TTL tables."** Unsafe as a general rule. Understand repairs, offline replica windows, deletion patterns, and safety prerequisites before changing it.

**"TWCS is optimal for all tables."** False. TWCS shines on compatible time-series workloads; overwriting old data or mixing TTLs can undermine expected gains.

**"Spring Data repositories automatically handle large partitions and paging."** No. Repositories and templates simplify access, yet they never replace designing partition keys, clustering keys, and query bounds.

## 13. Pre-Production Feature Review Checklist

| Question | Action If Answer Is Unclear |
|---|---|
| Does every API have a concrete CQL query using the proper partition key? | Derive queries from read needs; avoid using `ALLOW FILTERING` to patch missing keys. |
| Can partition row or cell counts grow without bound? | Add suitable bucketing, caps/archival plans, and measure max partitions. |
| Are collections bounded by strict business limits? | If storing history, convert to separate rows ordered by clustering keys. |
| What is the live-vs.-TTL-expired ratio in hot read ranges? | Measure on real workloads; avoid scanning across large expired spans. |
| Do retries or rewrites shift TTL expiration deadlines? | Store explicit business deadlines when absolute expiration is required. |
| Does `gc_grace_seconds` align with repair schedules and max offline windows? | Coordinate with operations; never lower grace on intuition. |
| Does the compaction strategy fit write patterns, TTLs, and timestamps? | Test on representative data before tuning. |
| Are `p95/p99`, tombstones scanned, and partition sizes monitored? | Add SLO-backed metrics and alerts. |
| Does paging cap the data actually consumed? | Use suitable fetch sizes, limits, and paging flows; avoid full-table `findAll()`. |
| Have design changes been benchmarked under concurrent reads and writes? | Run repeatable tests under identical conditions and check both read and write amplification. |

## 14. Self-Practice Exercises

### Exercise A — TTL and Returned Row Counts

Create an event table with `created_at` as a clustering key, insert 100 events with a short TTL and 20 newer non-expiring events. After the first group's TTL expires, run a `LIMIT 20` query on that partition. Compare timing and traces against another partition containing only 20 live rows. Explain why returned row counts match while execution cost differs.

**What to verify:** tombstones scanned ratio, clustering order positions, and SSTable/compaction state at measurement time. Never infer causality from a single run.

### Exercise B — Large `list` vs. Bucketed Table

Build two models holding the same notification history: a `list<text>` in one row versus a `notification_by_user_day` table with one row per notification. Simulate heavy-notification users; measure the cost of appending an event, reading the 50 newest events, and fetching the next page.

**Question:** Which model bounds returned data more naturally? Which allows time-partitioning and clean range queries?

### Exercise C — Deletes and Compaction

Load data into a table, delete a significant portion, and measure disk usage and latency before and after deletion. Observe that visible data changes immediately while disk usage may barely drop. Analyze why that happens and why `gc_grace_seconds` should not be changed hastily.

### Exercise D — Choosing a Compaction Strategy

Two workloads share a 30-day TTL: (1) daily append-only logs; (2) user profiles updated repeatedly where older fields are frequently overwritten. For each workload, list the assumptions to verify before picking TWCS, metrics to measure, and risks if time-window compaction groups mismatched timestamps.

## 15. Remember

- **Tombstones** are necessary deletion markers in distributed Cassandra; too many tombstones on the **read path** inflate scan work and latency.
- **TTL** expires data logically over time without guaranteeing immediate disk reclamation. Compaction and `gc_grace_seconds` govern when records can be safely purged.
- **Large collections** fit poorly for histories or unbounded sets; `frozen` does not solve unbounded growth either.
- **Query-driven design** using partition keys, clustering keys, time buckets, size caps, and paging is usually the highest-leverage fix.
- **Evidence-based tuning:** correlate tracing, tombstones scanned, partition sizes, `p95/p99`, SSTables/compaction, and real load before changing configuration.
- **Spring Data Cassandra** simplifies mapping and data access; the application remains responsible for structuring data and queries properly for a distributed model.

When facing a slow query on a table full of deleted or expired data, start with one question: **to return the exact rows the API asked for, how much data did Cassandra have to scan, and in which partition?** That answer leads directly to grounded design or performance fixes.
