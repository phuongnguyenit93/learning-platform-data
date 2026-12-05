# Querying Across Many Tombstones and Signs of Performance Degradation

In **Apache Cassandra**, deleting data or letting a value hit its **TTL** expiration usually does not make old data vanish immediately from SSTable files. Cassandra records deletion state as **tombstones** so replicas can reconcile deleted data with older copies or versions. Tombstones are an essential part of the distributed data model, not "garbage" you can arbitrarily switch off.

Problems arise when a query must **read, reconcile, and skip huge numbers of tombstones** before finding enough live rows. An endpoint returning only 20 records can still consume heavy resources, leading to rising p95/p99 latency, Cassandra warnings, timeouts, CPU/heap pressure, and in some cases query failures triggered by server safety thresholds.

This lesson belongs to the **TTL and tombstones** chapter of the **SPRING_DATA_CASSANDRA** module: accessing Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL, alongside query-driven table design, partition keys, consistency, paging, and distributed data performance. The specific focus is **"Querying Across Many Tombstones and Signs of Performance Degradation"**: why it happens, which tools reveal it, how to interpret symptoms accurately, and how to adapt the data model.

> **Guiding principle:** `LIMIT 20` caps returned rows; it does **not** guarantee Cassandra inspects only 20 rows or 20 tombstones. To fix the root cause, examine write/delete patterns, data distribution, read paths, compaction, and operational conditions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain tombstone creation from **DELETE, TTL expiration, and NULL writes**, distinct from physical removal.
2. Describe why the read path can encounter many tombstones even when the CQL query includes the complete partition key.
3. Distinguish **returned row count**, **examined rows/cells**, **page size**, and **`LIMIT` bounds**.
4. Spot symptoms via **tombstone warnings**, query tracing, metrics, `nodetool tablestats`, read latency, and timeouts.
5. Understand the roles of **compaction**, `gc_grace_seconds`, repair, and the risk of deleted data reappearing if tombstones are purged prematurely.
6. Evaluate when **TimeWindowCompactionStrategy (TWCS)** helps time-series TTL data and when TWCS is a poor fit.
7. Design partitions/buckets and retention so queries do not routinely traverse expired ranges.
8. Write CQL and Java Driver/Spring Data code to inspect read warnings without misinterpreting results.
9. Write integration tests involving TTL/deletes and conditions that slow reads, while recognizing single-node Testcontainers limitations.
10. Build a diagnostic checklist before altering schemas, compaction, or Cassandra protective thresholds.

## 2. Example Table: Student Activity Log

Suppose a learning platform exposes an endpoint:

```text
GET /tenants/{tenantId}/students/{studentId}/activities?limit=20
```

It shows recent events: `LESSON_STARTED`, `LESSON_COMPLETED`, `COURSE_OPENED`. To cap storage costs, the system retains events for a fixed window and lets them expire automatically.

The table is designed around reading one student's feed:

```sql
CREATE TABLE IF NOT EXISTS learning.activity_by_student (
    tenant_id uuid,
    student_id uuid,
    event_at timestamp,
    event_id uuid,
    event_type text,
    event_payload text,
    PRIMARY KEY ((tenant_id, student_id), event_at, event_id)
) WITH CLUSTERING ORDER BY (event_at DESC, event_id ASC);
```

Assume keyspace `learning` was created by migrations before the application boots.

| Component | Type | Impact on Queries |
| --- | --- | --- |
| `(tenant_id, student_id)` | **Composite partition key** | Locates events for one student in one tenant |
| `event_at` | Clustering column 1, descending | Newer events appear first within the partition |
| `event_id` | Clustering column 2 | Distinguishes events sharing the same timestamp |
| `event_type` | Regular column | Display data that can expire |
| `event_payload` | Regular column | Detail data that can expire |

CQL to read the 20 latest rows:

```sql
SELECT event_at, event_id, event_type
FROM learning.activity_by_student
WHERE tenant_id = ? AND student_id = ?
LIMIT 20;
```

The query includes the **complete partition key**. That is necessary for a well-routed read path, yet **insufficient** to guarantee every partition stays small or low in tombstones.

### 2.1. Writing Events with TTL

An `INSERT` with a one-week TTL:

```sql
INSERT INTO learning.activity_by_student (
    tenant_id, student_id, event_at, event_id,
    event_type, event_payload
) VALUES (?, ?, ?, ?, ?, ?)
USING TTL 604800;
```

`604800` is in **seconds** (7 days). This is a retention example, not a universal TTL recommendation for every product.

TTL applies to **TTL-supporting column values** written by the mutation; it does not turn the partition key into an automatic business timer. When live values expire, they stop returning as live data; the system still manages deletion markers so stale values on other replicas do not "resurrect".

### 2.2. Deleting an Event by Complete Key

```sql
DELETE FROM learning.activity_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND event_at = ?
  AND event_id = ?;
```

This deletes one row given the complete primary key. Never omit `event_at` and `event_id` just to "delete one activity", because a statement specifying only the partition key deletes the **entire partition**. Each deletion type generates tombstones at a different scope.

### 2.3. Why `event_at` Is Not When TTL Starts

`event_at` is the **business event time** and a clustering key. It does not determine when a value's TTL expires. TTL attaches to the written mutation/value and follows write timing and write timestamps under Cassandra semantics.

If the application backfills old events today with `USING TTL 604800`, never assume those events are already expired just because `event_at` is from last year. Distinguish **event time**, **write timestamp**, and **expiration policy**, especially during batch imports.

## 3. What Is a Tombstone and Where Does It Come From?

A **tombstone** records a deletion or value invalidation. Because replicas may not have seen the exact same sequence of mutations, Cassandra needs this marker for reconciliation: simply dropping data without a deletion marker would let a recovering replica reintroduce old values.

```mermaid
flowchart TD
    A["Application writes data"] --> B["Replicas store data versions"]
    C["DELETE / TTL expiration / NULL write"] --> D["Data no longer live; deletion marker present"]
    B --> E["Read and reconcile across SSTables/replicas"]
    D --> E
    E --> F["Return only live values/rows"]
    D --> G["Compaction + safe GC conditions"]
    G --> H["May remove old data and tombstones when eligible"]
```

### 3.1. Common Tombstone Sources

| Source | Example | Key Takeaway |
| --- | --- | --- |
| `DELETE` a column | `DELETE event_payload FROM ...` | Deletes a specific value, typically leaving a cell deletion marker |
| `DELETE` a row | `DELETE FROM ... WHERE` full key | Marks the row deleted |
| `DELETE` partition or clustering range | Deletes multiple rows in a partition | Can create partition/range tombstones; wide impact |
| TTL expiration | `INSERT ... USING TTL 604800` | Value stops being live upon expiration; handled like deleted data |
| Writing CQL `NULL` | `UPDATE ... SET event_payload = null` | In Cassandra, typically means deleting the value rather than "no change" |
| Collection updates | Replacing/removing elements or rewriting a collection | Can create tombstones depending on collection type and operation |

Not all tombstones carry equal cost: **cell, row, partition, and range tombstones** affect read paths differently. Impact depends on their placement relative to the queried slice, how many SSTables hold older versions, and compaction progress.

### 3.2. Tombstones Are Not Data Corruption

An application using TTL or legitimate deletes **will create tombstones**. The goal is not achieving "zero tombstones" at any cost, but rather:

- Avoiding dense deleted/expired data sitting directly on hot read paths.
- Ensuring safe cleanup via compaction and repair.
- Avoiding queries that must examine huge numbers of tombstones to return a few rows.
- Monitoring growth rather than judging performance solely from live row counts.

### 3.3. Logical Deletion and Physical Deletion Are Two Phases

When a value is deleted or hits TTL:

1. It should no longer appear in read results under active semantics.
2. Deletion markers and old versions can still sit in SSTables.
3. Compaction evaluates tombstones alongside shadowed data and garbage-collection safety rules.
4. Only when safe can those records be physically dropped.

**A successful `DELETE` does not mean disk space is reclaimed immediately.** Likewise, an expired TTL does not guarantee `nodetool tablestats` or SSTable size shrinks right away.

## 4. Why Can a Query Traverse Many Tombstones?

Cassandra's read path merges data from relevant storage structures and reconciles versions using timestamps and tombstones. Positions along the query's path that were deleted or expired do not count toward the live rows returned to the application.

Timeline example:

```text
Partition (tenant=T, student=S), ordered event_at DESC:

[01] expired event        -> tombstone
[02] expired event        -> tombstone
[03] DELETEd event        -> tombstone
...
[950] expired event       -> tombstone
[951] live event          -> row A
[952] live event          -> row B
...
[970] live event          -> row T

CQL: SELECT ... WHERE tenant_id=T AND student_id=S LIMIT 20

HTTP result: 20 live rows.
Read work: may have to process many deletion markers to find them.
```

This is a **logical simulation**, not a claim that Cassandra scans exactly 950 tombstones in every configuration. Actual items examined depend on SSTable layout, compaction, data placement, slice bounds, and server version.

### 4.1. `LIMIT` Does Not Mean "Read at Most `LIMIT` Rows"

```sql
SELECT event_id, event_at, event_type
FROM learning.activity_by_student
WHERE tenant_id = ? AND student_id = ?
LIMIT 20;
```

`LIMIT 20` caps rows **returned by the query**, not how many tombstones must be reconciled to find enough live rows.

A small `LIMIT` shrinks payload size and sometimes cuts read work, yet **does not eliminate the cost of scanning past deleted rows**. Never treat `LIMIT` as a fix for tombstone scanning.

### 4.2. Page Size Does Not Guarantee Small Read Cost Either

Java Driver page size controls the target row count per fetch. When a queried range holds many tombstones:

- The query may still inspect many deleted entries to assemble a page of live rows.
- A page with few live rows does not mean the server did little work.
- Iterating through a `ResultSet` synchronously can automatically fetch further pages, touching more data than expected.
- Paging state continues **the same CQL and parameters**, not an independent offset.

**Do not treat `rows.size()` or `getAvailableWithoutFetching()` as "scanned tombstone count".** Both reflect returned/buffered rows, not total server work performed.

### 4.3. Queries with a Partition Key Can Still Be Slow

Having the full `(tenant_id, student_id)` locates the partition. Yet if that partition:

- is oversized from holding years of events;
- has a high delete/update/TTL rate;
- spans many SSTables with overlapping versions;
- routinely reads across expired regions;
- is a hot partition with heavy concurrent readers/writers;

latency can still spike sharply.

**Query-driven design does not stop at picking the partition key.** You must also design each partition's size, lifecycle, clustering ranges, and traffic profile.

## 5. Signs Your Application and Cluster Are Degrading

Tombstone-heavy reads surface in multiple ways:

| Symptom | Which Layer? | Accurate Interpretation |
| --- | --- | --- |
| Rising p95/p99 read latency | API, Java Driver, Cassandra | Queries are growing costlier; not always tombstones alone |
| Server warnings on scanned tombstones | Cassandra query logs / response warnings | Reads traversed high deletion-marker counts |
| `tombstone_warn_threshold` crossed | Cassandra server | Configured warning threshold exceeded |
| `tombstone_failure_threshold` crossed | Cassandra server | Query may be aborted/failed to protect nodes, depending on version/path |
| Rising read timeouts | Driver / API | Coordinator/replicas missed deadline; investigate root cause |
| High CPU/GC or sluggish nodes | Cassandra JVM | Overhead processing many versions/tombstones or other pressure |
| Large compaction backlog | Cassandra storage | Tombstones/old values may wait longer before cleanup |
| Growing partition size / tombstone histograms | Metrics, `nodetool` | Pinpoint offending tables and queries |
| Disk stays high after TTL expires | SSTables | Physical removal needs compaction and safety checks |
| `LIMIT 20` requests still slow | API / Cassandra | May be scanning lots of dead data to return 20 rows |

### 5.1. Two Commonly Cited Tombstone Thresholds

In many Apache Cassandra releases, server config includes parameters such as:

- `tombstone_warn_threshold`: threshold emitting a **warning** when a read processes too many tombstones.
- `tombstone_failure_threshold`: **protective** threshold that can fail a read under certain conditions.

Defaults, warning messages, counted tombstone types, and exact behavior **vary across Cassandra versions and distributions**. Never copy threshold numbers from a blog post assuming they match production; inspect **your actual cluster configuration**.

More importantly than exact numbers: **never raise thresholds just to silence warnings.** If a query scans too much data, raising the threshold lets nodes take heavier load and makes requests time out later.

### 5.2. A Warning Is Not Proof of a Single Root Cause

Slow queries can stem from:

- Large partitions made mostly of live data;
- Fan-out across many partitions/indexes;
- Network and replica latency;
- Too many SSTables, compaction backlogs, or disk I/O bottlenecks;
- GC/heap pressure;
- Hot partitions;
- Consistency level and topology;
- High tombstone density.

Always **correlate warnings with CQL, latency, row counts, partition sizes, and compaction metrics**, instead of seeing one log line and immediately changing schema.

## 6. Observing with CQL and Query Tracing

### 6.1. Inspect the Query Itself

An endpoint showing recent activity might run:

```sql
SELECT event_at, event_id, event_type
FROM learning.activity_by_student
WHERE tenant_id = ?
  AND student_id = ?
LIMIT 20;
```

To narrow read scope, if the business only cares about events since a cutoff:

```sql
SELECT event_at, event_id, event_type
FROM learning.activity_by_student
WHERE tenant_id = ?
  AND student_id = ?
  AND event_at >= ?
LIMIT 20;
```

Both queries supply the full partition key. A range predicate on the **first clustering column** bounds the slice; it **can** reduce traversed tombstones if deletion markers lie mostly outside that interval.

However, `event_at >= ?` **does not guarantee every query is fast**, especially if many recent entries just expired or were deleted. Benchmark on realistic data and account for `DESC` clustering order.

### 6.2. Using `cqlsh` `TRACING` Carefully

In test environments, you can enable query tracing for representative queries:

```sql
TRACING ON;

SELECT event_at, event_id, event_type
FROM learning.activity_by_student
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND student_id = 22222222-2222-2222-2222-222222222222
LIMIT 20;

TRACING OFF;
```

Tracing reveals replica/read-path events, work performed, and version-appropriate notices. **Trace output is not a stable API for parsing tombstone counts in application code**.

Never enable tracing on all production requests when a cluster is overloaded. Tracing adds overhead and writes trace data; use **sampling, targeted queries, and proper access controls**.

### 6.3. Observing Warnings from Responses

Cassandra can attach **server-side warnings** to responses when queries hit warning conditions, and Java Driver 4.x exposes them via `ExecutionInfo.getWarnings()`.

Warnings help correlate specific queries with tombstone scanning, yet **not every slow query produces a warning**, and not every warning is about tombstones.

Never leak raw internal warnings directly in HTTP responses to end users. Convert them into controlled observability events with a query ID and scrubbed metrics.

## 7. Observing via `nodetool`, Metrics, and Compaction

### 7.1. `nodetool tablestats`

On Cassandra nodes, `nodetool tablestats` provides keyspace/table statistics, e.g.:

```text
nodetool tablestats learning.activity_by_student
```

Depending on version, output can include **average/max tombstones per slice**, **live cells per slice**, partition size, SSTable count, read latency, and table disk usage.

These measurements are **per node, per table, over a stats window**, not a full explanation of individual HTTP requests. A low average can mask an ultra-hot partition packed with tombstones.

### 7.2. `tablehistograms`

```text
nodetool tablehistograms learning activity_by_student
```

In supporting versions, this reports percentile histograms such as read/write latency, SSTables per read, and partition/cell sizes. Field names and availability vary by version, so verify against your running version before building parsers or alerts.

**Do not interpret `tablehistograms` as a direct tombstone count if the output has no such metric.** It puts tombstones in context alongside read latency and storage layout.

### 7.3. Tombstone-Related Metrics

Some Cassandra builds expose table-level metrics such as:

- `TombstoneScannedHistogram`: distribution of tombstones processed during reads.
- `LiveScannedHistogram`: distribution of live cells/rows examined during reads.
- `ReadLatency` and related latency histograms.
- `SSTablesPerReadHistogram`, pending compaction tasks, and SSTable counts.

Exact JMX/Prometheus metric names and counting scopes vary by server/distribution, exporter, and version. Check your live metrics schema before building dashboards.

Instead of plotting one metric in isolation, correlate:

```text
Query: activity_by_student / recent-activities
  p95, p99 request latency
  tombstones scanned per read
  live cells/rows scanned
  SSTables per read
  compaction backlog
  read timeouts and request rate
  hot partitions / tenant distribution
```

If p99 climbs alongside scanned tombstones, that is strong evidence to investigate the read path. Still, correlation alone does not prove a single cause.

### 7.4. `compactionstats` and Logs

```text
nodetool compactionstats
```

This inspects running/pending compactions. Having tombstones does not mean compaction can drop them right away; consider **`gc_grace`, overlapping SSTables, repair state, compaction strategy**, and other safety checks.

In server logs, messages resembling "scanned over ... tombstones" help trace offending tables and queries, though exact wording depends on version. Log a **query fingerprint** rather than raw student UUIDs/PII.

## 8. Java Driver Example: Reading Results and Inspecting Warnings

When direct visibility into server warnings is needed, call `CqlSession` via Java Driver 4.x. The example below caps a request at 20 rows and returns DTOs plus warnings for operations telemetry.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public record ActivityItem(
        Instant eventAt,
        UUID eventId,
        String eventType) {
}

public record ActivityQueryResult(
        List<ActivityItem> items,
        List<String> serverWarnings) {
}

public class ActivityReadDao {

    private final CqlSession session;
    private final PreparedStatement recent;

    public ActivityReadDao(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.recent = session.prepare("""
            SELECT event_at, event_id, event_type
            FROM learning.activity_by_student
            WHERE tenant_id = ? AND student_id = ?
            LIMIT 20
            """);
    }

    public ActivityQueryResult recentForStudent(
            UUID tenantId, UUID studentId) {

        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(studentId, "studentId");

        BoundStatement statement = recent
            .bind(tenantId, studentId)
            .setPageSize(20);

        ResultSet result = session.execute(statement);
        List<ActivityItem> items = new ArrayList<>();

        for (Row row : result) {
            items.add(new ActivityItem(
                row.getInstant("event_at"),
                row.getUuid("event_id"),
                row.getString("event_type")));
        }

        return new ActivityQueryResult(
            List.copyOf(items),
            List.copyOf(result.getExecutionInfo().getWarnings()));
    }
}
```

**Note on the example:** each `public record`/class belongs in its own Java file in real projects. The query is bounded by `LIMIT 20`, so iteration reads at most 20 returned rows. On a query **without `LIMIT`**, iterating to the end of `ResultSet` triggers driver fetches for subsequent pages and can impose heavy load.

`ExecutionInfo.getWarnings()` returns warnings attached to **the current execution info**. If a query spans multiple pages, inspect execution info per page using the appropriate driver API rather than assuming page one's warnings describe every page.

### 8.1. Do Not Drive Business Logic from Warnings

Do not write:

```java
// Bad: discarding valid data just because a warning was observed.
if (!result.getExecutionInfo().getWarnings().isEmpty()) {
    return List.of();
}
```

Warnings are **operational signals**, not authorization filters or business filtering logic. If Cassandra throws an exception or times out, apply the API's real error policy; if warnings appear, emit metrics and internal alerts.

### 8.2. Do `CassandraRepository` and `CassandraTemplate` Change These Rules?

No. `CassandraRepository` and `CassandraTemplate` provide Spring Data entity mapping on top of Cassandra/the driver. A query scanning many tombstones **never becomes cheaper** just because it was invoked through a repository method instead of `CqlSession`.

If an API needs specific metrics/warnings not exposed directly by the abstraction, add a **driver-based read DAO** or observe server-side metrics. You do not need to replace every repository just to inspect a warning.

## 9. Using Spring Data Cassandra with Proper Query Modeling

Define the composite key matching the activity table:

```java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class ActivityKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "student_id", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private UUID studentId;

    @PrimaryKeyColumn(name = "event_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED)
    private Instant eventAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    protected ActivityKey() {}

    // Constructor, getters/setters, equals/hashCode for all key fields.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("activity_by_student")
public class ActivityByStudent {

    @PrimaryKey
    private ActivityKey key;

    @Column("event_type")
    private String eventType;

    @Column("event_payload")
    private String eventPayload;

    protected ActivityByStudent() {}

    public ActivityKey getKey() { return key; }
    public String getEventType() { return eventType; }
    public String getEventPayload() { return eventPayload; }

    // Constructor and setters or persistence constructor per project conventions.
}
```

Repository with explicit CQL method:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface ActivityRepository
        extends CassandraRepository<ActivityByStudent, ActivityKey> {

    @Query("""
        SELECT *
        FROM learning.activity_by_student
        WHERE tenant_id = ?0 AND student_id = ?1
        LIMIT 20
        """)
    List<ActivityByStudent> recent(
        UUID tenantId, UUID studentId);
}
```

This read method aligns with the partition key. Still, if TTL/delete behavior builds up many tombstones in the queried partition, the query **can still trigger warnings and high latency**.

### 9.1. When Per-Write TTL Control Is Needed

In Spring Data Cassandra, some releases allow setting TTL via `@TimeToLive` or write options. Because APIs and semantics vary across versions, when exact per-mutation TTL control is needed, **CQL with `USING TTL` is an easy-to-verify baseline**.

Never assume every `repository.save(...)` uses the business TTL without checking the emitted statement and mapping/write options.

### 9.2. Avoid Reading Too Much and Filtering in Java

Anti-pattern example:

```java
List<ActivityByStudent> all =
    repository.findByKey_TenantIdAndKey_StudentId(
        tenantId, studentId);

// Then filter all rows in Java.
```

If this returns a whole large partition, Java-side filtering inflates read cost and heap usage. Conversely, adding `WHERE event_type = ?` directly when `event_type` is only a regular column is **not inherently valid or efficient either**.

Solutions must follow **query-driven design**: choose a table matching the read path, or filter within a genuinely bounded partition using proper paging semantics.

## 10. TTL Expired Yet Tombstones Remain High: Why?

Suppose retention is 7 days. On day 8, values written on day 1 are no longer live. Yet cleanup does not happen like immediately unlinking a file or deleting a row from disk.

Contributing factors:

1. **Immutable SSTables:** Cassandra writes versions to SSTables; merging/dropping requires compaction.
2. **Replica reconciliation:** nodes may not have seen the exact same mutations/deletions.
3. **`gc_grace_seconds`:** safety window keeping tombstones before collection, depending on strategy and conditions.
4. **Overlapping SSTables:** a tombstone may have to stay if older shadowed data still resides in another SSTable.
5. **Repair and node downtime:** old data on absent replicas creates resurrection risks if cleaned too early.
6. **Compaction strategy and backlog:** determines which SSTables merge, when, and at what I/O cost.

### 10.1. TTL Is Not a "No Compaction Needed" Feature

A TTL-only table can still accumulate many expired cells/tombstones and suffer slow reads if compaction falls behind or reads traverse SSTables holding expired data.

Never attach a short TTL and assume Cassandra maintains flat storage footprint and read latency automatically. Monitor **SSTable counts, compaction health, tombstone ratios, and query characteristics**.

### 10.2. Different Column TTLs in the Same Row

If `event_type` expires in 7 days while `event_payload` expires in 30 days, rows can enter states where **some columns are live and some are expired**.

This affects:

- Queries selecting only `event_type` or `event_payload`.
- Row/column liveness and which columns appear in results.
- Reading partial projections.
- TWCS's ability to drop whole SSTables by time window.

**Never equate "row expired" with "every cell vanished at the exact same instant"** when columns are written across separate mutations with differing TTLs.

## 11. `gc_grace_seconds` and the Risk of Deleted Data Resurrecting

`gc_grace_seconds` is a key part of tombstone safety. Under traditional replica models, a node can be offline during a delete and still hold the old version when it returns.

Scenario:

```text
T0: Replicas A, B, C all hold event X.

T1: Client runs DELETE X.
    A and B record tombstone.
    C is offline and misses the deletion.

T2: Compaction purges the tombstone too early
    before C is repaired/synchronized.

T3: C returns and responds with the old version of X.

Risk:
    X can be reintroduced into the cluster
    because no sufficiently new tombstone remains to shadow the old copy.
```

That is **zombie data** or resurrection, which tombstone retention rules and repair are meant to prevent.

### 11.1. Never Lower `gc_grace_seconds` to "Fix Timeouts"

Lowering `gc_grace_seconds` can make tombstones eligible for earlier collection under certain conditions. However, it is **not** a side-effect-free latency knob.

Before changing it, evaluate:

- Replication factor and failure model.
- Repair schedule and risk of long node outages.
- Compaction strategy and SSTable overlap.
- Repair-based tombstone GC (if supported by your server) and its specific constraints.
- Retention, restore, backup, and mandatory deletion requirements.
- Operational guidance for your Cassandra version/distribution.

**Never recommend setting `gc_grace_seconds: 0` across production.** Certain tightly constrained workloads/architectures may consider alternatives, only after review and testing with operations specialists.

### 11.2. Repair and Compaction Are Different Jobs

- **Repair** reconciles and fixes data divergence across replicas in a cluster.
- **Compaction** merges SSTables and can purge tombstones once safe.

Repair **does not** instantly remove tombstones; compaction **does not replace** repair for ensuring offline replicas received deletions.

When tombstone warnings climb, simply running manual compaction right away rarely cures the root cause; check write/delete patterns, table design, SSTable counts, repair history, and read workloads.

## 12. Compaction Strategies: STCS, LCS, TWCS

**Compaction strategies** govern when SSTables merge, write amplification, read costs, and when tombstones can be purged. No single strategy fits every dataset.

| Strategy | Orientation | Tombstone Considerations |
| --- | --- | --- |
| **STCS** — SizeTieredCompactionStrategy | Groups SSTables of similar size | Can accumulate overlapping SSTables; cleanup depends on compaction cycles |
| **LCS** — LeveledCompactionStrategy | Organizes SSTables into levels, bounding overlap for many read workloads | Can cut SSTables per read, at higher compaction/write cost |
| **TWCS** — TimeWindowCompactionStrategy | Groups SSTables into time windows, often fitting mostly immutable time-series data with uniform TTLs | Can drop expired SSTables by window; sensitive to late writes and skewed timestamps/TTLs |
| **UCS / newer strategies** | Available in newer Cassandra releases | Check version support and docs; never copy configs across releases blindly |

### 12.1. When TWCS Is Worth Evaluating

Example activity feed:

- Events are **appended**, with few updates to previously written values.
- Event TTLs are **relatively uniform**.
- Write timestamps align closely with wall-clock occurrence order.
- Retention is time-based; data expires in groups.
- Read workloads focus on recent data.

Under those conditions, TWCS groups data into windowed SSTables and makes SSTables containing entirely expired data easier to drop once eligible.

**TWCS does not remove the need for repair/`gc_grace`.** Nor does it fix oversized partitions or keyless queries.

### 12.2. When TWCS Can Surprise You

- Backfill jobs write historical events with explicit timestamps far in the past.
- The app repeatedly updates/deletes older rows.
- Heterogeneous TTLs or non-TTL columns mixed in.
- Frequent out-of-order writes.
- Values from different time windows mixed inside SSTables due to workload/compaction.
- Non-time-based retention and query patterns.

In those cases, SSTables fail to become "completely expired" as hoped. Picking TWCS purely because of the name `TimeWindow` without checking **timestamp sources, TTL policies, and update patterns** is a common mistake.

### 12.3. Do Not Switch Strategies Without Measuring

Changing compaction strategy can shift disk I/O sharply and create temporary compaction backlogs. Before rollout:

1. Pick a test environment with production-like data and TTLs.
2. Measure SSTables per read, p95/p99, compaction throughput, and disk usage.
3. Verify repair, backup, and rollback plans.
4. Observe across multiple TTL and compaction cycles.
5. Roll out incrementally and evaluate impact on neighboring workloads.

Never trigger reckless major compactions during peak traffic just to "clear tombstones". It creates heavy resource pressure and can even hurt expiration isolation in strategies like TWCS.

## 13. Redesigning Partitions and Retention to Avoid Reading Past Tombstones

A `(tenant_id, student_id)` partition can balloon if each student generates millions of activity events. A standard remedy is adding a **time bucket** to the partition key:

```sql
CREATE TABLE IF NOT EXISTS learning.activity_by_student_day (
    tenant_id uuid,
    student_id uuid,
    day_bucket date,
    event_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, student_id, day_bucket),
                 event_at, event_id)
) WITH CLUSTERING ORDER BY (event_at DESC, event_id ASC);
```

Query for **one day**:

```sql
SELECT event_at, event_id, event_type
FROM learning.activity_by_student_day
WHERE tenant_id = ?
  AND student_id = ?
  AND day_bucket = ?
LIMIT 20;
```

Benefits:

- Each partition holds events for **one student on one day**.
- Older partitions are rarely queried when the UI shows recent items.
- Easier to enforce retention and track sizes per day.
- Daily queries still hit the exact partition key.

### 13.1. Bucketing Does Not Solve Every Tombstone Problem

If a single student emits 10 million events in one day, daily partitions are still too large. Evaluate **finer buckets, sharding, or workload bounds** based on real numbers.

If most days have very few events, daily buckets force traversing many partitions, adding orchestration cost. Pick bucket granularity from **event rate, row size, retention, and read patterns**.

### 13.2. "20 Latest Activities" Across Multiple Days

With daily tables, the UI may need to:

1. Read today's partition in `DESC` clustering order.
2. If fewer than 20 live rows exist, read the previous day.
3. Stop once enough rows are gathered or the retention/day limit is reached.
4. Return an application cursor tracking **current `day_bucket` + paging state** for within-day queries.
5. Reset the cursor whenever filters or tenant/student change.

You cannot reuse a raw Cassandra paging state from day A as a token for day B's partition. Tokens bind to **the exact CQL statement and bound values**, including the date in the partition key.

### 13.3. Match Query Time Window to Product Contract

If the product only needs the past 7 days of activity, encode that bound in queries/keys. There is no reason for an endpoint to wander through 5 years of TTL-expired history when users shouldn't see old data anyway.

At the same time, never "optimize" by checking only page one and calling it complete. If recent ranges contain tombstones, still page across pages/buckets with load caps and a clear completeness contract.

## 14. TTL, `DELETE`, and Data-Level Alternatives

### 14.1. TTL Fits Predictable Lifecycles

TTL is well suited for:

- Temporary events/logs.
- Cache-like records with fixed retention.
- Session/activity data allowed to auto-expire.
- Append-only time-series queried by time windows.

On tables with **constant updates, mixed per-column TTLs, heavy `DELETE`s, or long historical scans**, TTL can generate heavy tombstones requiring careful evaluation.

### 14.2. Avoid Mass `DELETE`s on Hot Partitions

A cleanup job that reads every `event_id` and issues per-row `DELETE`s regularly generates heavy tombstones, write load, and read amplification.

Consider instead:

- Modeling retention directly via tables/time buckets.
- Issuing keyed deletes only when business logic truly requires them.
- Avoiding large collection tombstones from frequent collection edits.
- Separating hot active data from archive/history tables when helpful.
- When purging large time slices, evaluating partition design and safe drop/truncate/migration workflows instead of millions of row deletes.

**Never drop tables/keyspaces or partitions just to look good in a benchmark** if user data must be preserved. Any "fast cleanup" option must match lifecycle and recovery requirements.

### 14.3. Do Not Use `ALLOW FILTERING` to "Dodge" Tombstones

If a query lacks the partition key:

```sql
-- Not a default solution:
SELECT *
FROM learning.activity_by_student
WHERE event_type = 'LESSON_COMPLETED'
ALLOW FILTERING;
```

Adding `ALLOW FILTERING` widens Cassandra's scan; it does not eliminate tombstones. Secondary indexes/SAI also do not automatically remove high-tombstone scan costs; benchmark on your actual version/distribution.

For frequent lookups by `event_type`, consider a dedicated read-model table with an aligned partition key and consistent TTL/update/retention rules.

## 15. `NULL`, `UNSET`, and Partial Updates

In Spring Data Cassandra, entity mapping reduces boilerplate CQL, yet still requires understanding **`NULL` semantics** in mutations.

Suppose a PATCH API updates only `event_type` without sending `event_payload`. If code builds a partial entity leaving `event_payload = null`, Cassandra may treat it as **deleting the column**, creating unwanted tombstones.

Distinguish:

| Intent | Appropriate Action |
| --- | --- |
| Field omitted from PATCH | **Leave column untouched** (omit from UPDATE or bind `UNSET` where supported) |
| Field sent with new value | Write that value |
| Field sent as null meaning delete | Write deletion/tombstone per contract |
| Row has separate TTLs | Keep expiration policy and affected columns explicit |

Example updating exactly one regular column:

```sql
UPDATE learning.activity_by_student
SET event_type = ?
WHERE tenant_id = ?
  AND student_id = ?
  AND event_at = ?
  AND event_id = ?;
```

Do not write `event_payload = null` unless deletion is requested.

Cassandra provides **`UNSET`** for supported bind variables to skip values in statements, though exact support and behavior must be verified on your CQL/Java Driver version. Never treat `null` as a synonym for "no change".

### 15.1. Do Not Read a Partial Projection and `save()` as a Full Entity

If a query does `SELECT event_type` solely to display a DTO, never construct an entity missing `event_payload` and pass it blindly to `save()`. Depending on Spring Data version, write path, and null handling, that can emit unintended mutations.

Read-only DTOs/projections paired with explicit column-targeted CQL `UPDATE`s are far easier to verify.

## 16. Effects of Consistency, Retries, and Multiple Replicas

### 16.1. Consistency Does Not Remove Tombstones from the Read Path

Switching consistency from `LOCAL_ONE` to `LOCAL_QUORUM` changes replica participation and acknowledgment requirements, yet **does not erase tombstones from SSTables** or make skipping deleted rows free.

Raising consistency can even increase query wait times when a cluster is strained. Choose consistency from replication factor, SLAs, read/write requirements, and failure models.

### 16.2. Timeouts and Retries Can Add Tombstones

A `DELETE` or `NULL`-writing `UPDATE` may already have applied on some replicas even when the client sees a timeout. Retries require idempotent keys/IDs and safety rules:

- Never generate new clustering keys on retry.
- Never repeat wide-range deletions uncontrollably.
- Never treat a timeout as proof a mutation did not happen.
- Never retry endlessly when the cluster is already under compaction/read pressure.
- Coordinate repair and reconciliation across replicas/projections.

Note: **retrying a `DELETE` with the exact same key does not create an independent "new row tombstone" logically**, yet the mutation, timestamp, and write workload still carry cost. Do not deduce exact physical tombstone counts from API call counts.

### 16.3. Historical Data and Consistency During Backfills

When ingesting older events, values may carry different write timestamps/TTLs, placing them at older clustering positions while not yet expired relative to the new write time. If a backfill accidentally uses future timestamps or wrong TTLs, cleanup/compaction becomes erratic.

Document clearly:

- Is `event_at` a business timestamp or write timestamp?
- Is TTL measured from **event retention** or **import time**?
- Should remaining TTL be computed during backfills?
- Should already-expired events be skipped instead of imported?
- Do live writers and replay pipelines share the same timestamp policy?

The **Timestamps and Conflicts** topic connects closely here: tombstones use timestamps for mutation reconciliation, so wrong timestamps can resurrect deleted data or shadow valid updates.

## 17. Testing Tombstone-Heavy Reads

A unit test mocking a repository cannot simulate SSTables, TTL expiration, compaction, warning thresholds, or replica reconciliation. Write **integration tests** against real Cassandra, and run performance tests under representative data and load.

### 17.1. Functional Test Case with Short TTL

Recommended flow:

1. Start an isolated test Cassandra instance with keyspace and `activity_by_student` table.
2. Use fresh UUIDs to isolate a test partition.
3. Write several events with short TTL (e.g., a few seconds) and some without TTL.
4. Wait past TTL within a bounded test timeout—never an unbounded sleep.
5. Query the same partition; verify expired events are no longer returned as live values.
6. Write/delete more events and verify `LIMIT` counts live results rather than returning tombstoned rows.
7. Verify CQL projections, paging, and isolation from other tenants/students.
8. Clean up test fixtures and stop the container; never run against production.

**TTL expiration does not mean tombstones were compacted.** A short functional test checks logical read output; it cannot measure cleanup efficiency or SSTable counts in just a few seconds.

### 17.2. Test Skeleton with Java Driver

The test body below assumes `CqlSession session`, `UUID tenantId`, `UUID studentId`, and the test schema are already initialized:

```java
import java.time.Instant;
import java.util.UUID;

import com.datastax.oss.driver.api.core.cql.SimpleStatement;

UUID expiredId = UUID.randomUUID();
UUID liveId = UUID.randomUUID();
Instant expiredAt = Instant.parse("2026-11-25T09:00:00Z");
Instant liveAt = Instant.parse("2026-11-25T08:59:00Z");

session.execute(SimpleStatement.newInstance(
    """
    INSERT INTO learning.activity_by_student
        (tenant_id, student_id, event_at, event_id,
         event_type, event_payload)
    VALUES (?, ?, ?, ?, ?, ?)
    USING TTL 2
    """,
    tenantId, studentId, expiredAt, expiredId,
    "LESSON_STARTED", "temporary"
));

session.execute(SimpleStatement.newInstance(
    """
    INSERT INTO learning.activity_by_student
        (tenant_id, student_id, event_at, event_id,
         event_type, event_payload)
    VALUES (?, ?, ?, ?, ?, ?)
    """,
    tenantId, studentId, liveAt, liveId,
    "LESSON_COMPLETED", "persistent"
));

// Real test waits with bounded expiration polling, then queries again;
// use Awaitility or bounded polling fitting your project.
```

After the first event's TTL expires, querying the partition returns only `liveId`. In real tests, assert the row count and absence of `expiredId`, without **extrapolating stable latency from a two-row fixture**.

### 17.3. Test Case with Dense Tombstones

To build a representative workload:

- Seed thousands or more TTL-expired rows inside **the same clustering region**.
- Place a group of live rows behind that range.
- Run `LIMIT 20` read queries repeatedly after warm-up and measure the latency distribution.
- Observe warnings, tracing, `TombstoneScannedHistogram`, and SSTables per read.
- Compare against the same live row count with minimal tombstones.
- Experiment with time windows/buckets to measure the effect of query-driven redesign.

Never generate millions of tombstones on production just for a demo. Single-node Testcontainers validates CQL/TTL correctness, yet is **insufficient** for drawing p99 conclusions about multi-replica, multi-node clusters.

### 17.4. Warning Checks Can Be Unstable on Tiny Tests

A test with 5 or 20 tombstones may **not trip warning thresholds**. Threshold defaults and warning protocols vary by server version. Never write an assertion requiring a warning after inserting a few TTL rows and conclude the system is broken if none appears.

To test warning thresholds, configure the test server explicitly and **measure via metrics/tracing**. Ensure tests do not generate load affecting shared workers or services.

## 18. Diagnostic Runbook When p99 Climbs

When endpoints begin timing out, proceed in order:

### Step 1: Isolate the Query

Record the query fingerprint (e.g., `recent-activities-by-student`), keyspace/table, parameter shapes, page size, and consistency. Never log raw tenant/student PII in public logs.

### Step 2: Inspect the Query Path

Check the actual `PRIMARY KEY`:

- Is the full partition key supplied?
- Is an appropriate clustering range used?
- Does the query use `ALLOW FILTERING` or unintended index fan-out?
- Is it scanning years of a partition when the UI needs only a few days?

### Step 3: Inspect Warnings and Metrics

Check tombstone warnings, read timeouts, p95/p99, and distributions of partition size / SSTables per read. Run controlled tracing on one representative query if needed.

### Step 4: Identify Tombstone Sources

Inspect the write workload: TTL lengths, `DELETE` frequency, `NULL` writes in partial updates, repeated collection edits, and event replay/backfill behavior.

### Step 5: Inspect Compaction and Repair

Check:

- Active strategy (STCS/LCS/TWCS/other).
- Compaction backlog and disk headroom.
- `gc_grace_seconds` and repair schedule.
- Offline nodes / replica lag.
- TTL windows, overlapping SSTables, and late writes.

### Step 6: Fix at the Root Cause

Depending on findings:

- Narrow CQL with clustering time ranges.
- Introduce time buckets and tighten retention.
- Fix `NULL`/`DELETE` write paths or TTL policies.
- Tune compaction strategy **if workload and server align**.
- Build dedicated read tables for hot queries instead of `ALLOW FILTERING`.
- Bound traffic, page sizes, and API deadlines.

### Step 7: Re-Measure and Watch for Regressions

Compare before/after on representative data and identical topology:

| Metric | Before | After — Target |
| --- | --- | --- |
| p95/p99 read latency | Measured | Reduced and stable within SLA |
| Tombstones scanned/read | Measured | Reduced on hot queries |
| Live cells/rows scanned | Measured | Proportional to returned rows |
| SSTables per read | Measured | Bounded, not growing unchecked |
| Read timeouts/errors | Measured | Back to acceptable levels |
| Compaction backlog | Measured | Stable, not accumulating |
| Disk/SSTable size | Measured | Consistent with retention |
| Repair completion | Observed | On schedule for data safety |

**Never claim "p99 dropped 80%" before measuring.** Tombstone behavior is highly sensitive to data distribution, timing, SSTable layout, and topology.

## 19. Common Mistakes

| Symptom | Possible Explanation | Resolution |
| --- | --- | --- |
| `LIMIT 20` query still times out | Must scan many tombstones to find 20 live rows | Check query slice, metrics, and partition layout |
| Tombstone warnings after a DELETE wave | Many deletion markers on a hot read path | Review DELETE scope; fix retention/bucketing |
| TTL expired yet disk stays high | SSTables remain; compaction/grace conditions not met | Check compaction, TTL windows, and repair |
| Changing page size didn't help latency | Page size does not remove tombstones to inspect | Shrink read scope / tombstone density |
| `nodetool tablestats` averages look fine yet one tenant is slow | Skew / hot partition hidden in averages | Measure worst-case partition and trace queries |
| Raising `tombstone_failure_threshold` cleared errors | Removed safety guard without cutting read work | Return to root cause and benchmark |
| Setting `gc_grace_seconds` too low | Risk of zombie data from unsynced replicas | Review repair/offline policy; don't tweak blindly |
| Enabled TWCS yet SSTables don't drop in groups | Mixed TTLs or old updates/backfills | Check time windows/timestamps and workload |
| Testcontainers shows no warnings | Too few tombstones or different thresholds | Check test config; test with larger dataset |
| Spring Data query slow despite valid PK | Wide partition, heavy tombstones, or high I/O | Check partition size and read path |
| `@Query` filtering by `event_type` rejected | Regular column is not an access path | Design a vetted read table or index |
| PATCH generates unwanted tombstones | Writing NULL instead of skipping column | Fix write path; separate absent from null |
| Read after DELETE still sees old data | Replica lag/consistency or unsafe tombstone GC | Investigate repair, timestamps, and consistency |
| Next-page cursor fails when switching buckets | Paging state binds to query and bound values | Version cursors and reset across partitions |
| p99 degrades as table ages | Retention/compaction not keeping steady state | Monitor data across multiple TTL windows |

## 20. Practice Exercises

Given the table:

```sql
CREATE TABLE learning.notifications_by_user (
    tenant_id uuid,
    user_id uuid,
    created_at timestamp,
    notification_id uuid,
    notification_type text,
    body text,
    PRIMARY KEY ((tenant_id, user_id), created_at, notification_id)
) WITH CLUSTERING ORDER BY (created_at DESC, notification_id ASC);
```

A system sends many notifications, each with a 3-day TTL. The UI displays only the 20 latest notifications. After a few months, p99 rises and some requests log warnings for scanning many tombstones.

Answer the following:

1. Why can `WHERE tenant_id = ? AND user_id = ? LIMIT 20` still scan many tombstones?
2. Is TTL-expired data erased immediately from SSTables the moment day four begins?
3. Distinguish returned row count from tombstones processed by Cassandra.
4. What are tombstone warning/failure thresholds for? Why shouldn't you raise them indefinitely?
5. Does `pageSize=20` prevent a query from traversing more than 20 tombstones?
6. What categories of metrics does `nodetool tablestats` expose?
7. Which Java Driver 4.x API exposes server warnings?
8. When should you enable `cqlsh` `TRACING ON`? Why not enable it for all production traffic?
9. If only the last 3 days of notifications are needed, how can a clustering condition on `created_at` help?
10. If a user receives 1 million notifications per day, is adding `day_bucket` alone enough?
11. When using `notifications_by_user_day`, what state must an API cursor track?
12. Why can setting `gc_grace_seconds` too low cause deleted data to "resurrect"?
13. How do repair and compaction serve different roles?
14. When does TWCS fit a notification table with relatively uniform TTL?
15. If old non-TTL rows are backfilled, is TWCS still always a good fit?
16. How does `UPDATE ... SET body = null` differ from "omitting `body` in PATCH"?
17. If queries switch to filtering by `notification_type`, should you default to `ALLOW FILTERING`?
18. Why doesn't `LOCAL_QUORUM` remove tombstones from SSTables?
19. Can a repository-mocked unit test verify tombstone performance?
20. Which metrics should you compare before and after changing schema/retention?

**Hint:** `LIMIT` counts live results, not examined tombstones. TTL creates logical expiration while physical cleanup depends on SSTables, compaction, repair, and safety rules. Metrics/tracing plus p99 distinguish causes. Daily bucketing reduces partition size, yet must match real traffic; TWCS fits append-only time-series with uniform TTL. Never rely on `ALLOW FILTERING`, raising thresholds, or slashing `gc_grace_seconds` as quick fixes.

## 21. Code Review and Operations Checklist

- [ ] Queries provide complete partition keys and appropriate clustering bounds.
- [ ] Team understands `LIMIT`/page size do not cap traversed tombstones.
- [ ] TTLs match business retention, not arbitrary numbers.
- [ ] Event time, write timestamp, and TTL expiration time are clearly distinguished.
- [ ] Mass `DELETE`s on hot read paths are avoided when better schema models exist.
- [ ] `NULL` is never written when the intent is "leave column unchanged".
- [ ] p95/p99, tombstone scans, and SSTables per read are measured.
- [ ] Dashboards and controlled tracing cover critical queries.
- [ ] Actual warning/failure thresholds are verified for the running server version.
- [ ] Thresholds are never raised simply to hide load.
- [ ] Repair schedule aligns with tombstone GC policies.
- [ ] `gc_grace_seconds` is never lowered without evaluating zombie data risks.
- [ ] Compaction strategy matches workload and TTL policy.
- [ ] If using TWCS, late updates, backfills, and heterogeneous TTLs have been checked.
- [ ] Partition/bucket sizing accounts for growth, hot users, and retention.
- [ ] Cursors are never reused across different tables, queries, bind values, or buckets.
- [ ] Integration tests run against real Cassandra with TTL/deletes, not just mocks.
- [ ] Benchmarks use representative topology and data.
- [ ] Migration, rollout, monitoring, and rollback plans are in place.
- [ ] Spring Data repository APIs are never treated as an automatic cure for tombstone-heavy reads.

## 22. Key Takeaways

**Tombstones are deletion markers essential to distributed Cassandra.** `DELETE`, `NULL` writes, and TTL expiration can force read paths to process many tombstones before returning live rows. Thus, **a query returning 20 rows does not mean Cassandra read only 20 rows**.

**Key signals to investigate** include climbing p95/p99, read timeouts, server tombstone warnings, scanned-tombstone histograms, SSTables per read, hot partitions, and compaction backlogs. Measure with controlled query tracing, metrics, and `nodetool`—never merely bump warning/failure thresholds.

**Sustainable solutions start from data modeling and write/delete lifecycles**: sound partitions/buckets, tight clustering ranges, sensible TTLs, avoiding unnecessary deletes/`NULL`s, workload-matched compaction strategies, and safe repairs. `gc_grace_seconds` is not a fast-cleanup switch; lowering it carelessly risks bringing deleted data back to life.

### Official References

- [Apache Cassandra — Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html)
- [Apache Cassandra — TimeWindowCompactionStrategy](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/twcs.html)
- [Apache Cassandra — Compaction](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/overview.html)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — Repair](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/repair.html)
- [Apache Cassandra Java Driver 4 — Paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
