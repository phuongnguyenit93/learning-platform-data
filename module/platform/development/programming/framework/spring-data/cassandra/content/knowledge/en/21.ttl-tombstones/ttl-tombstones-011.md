# Testing TTL and Column- or Partition-Scoped Deletion in Spring Data Cassandra

**TTL (time to live)** and **DELETE** can both cause data to disappear from Apache Cassandra `SELECT` results, yet neither equals immediate physical disk reclamation. TTL applies to written cells, causing them to expire after a duration; DELETE writes deletion metadata (*tombstones*) for the specified scope. Tombstones must persist long enough so replicas that missed earlier mutations do not cause deleted data to reappear.

With **Spring Data Cassandra**, developers encounter TTL via `CassandraTemplate`/`CassandraOperations`, write options, `@TimeToLive` in supporting releases, or CQL `USING TTL`. Deletions can occur at column, row, clustering-range, or entire-partition scope; repository APIs like `deleteById` only make sense when inspecting the entity's exact primary key structure. Testing must clarify **what scope disappeared**, **TTL/tombstone metadata**, **replica convergence**, and **read/write cost**.

This lesson belongs to the **TTL and tombstones** chapter of the `SPRING_DATA_CASSANDRA` module. It combines entity mapping, repositories, `CassandraTemplate`, `CqlTemplate`, CQL/Java Driver, query-driven table design, partition keys, consistency, paging, and performance control in distributed data models.

> **Core principle:** When saying "deleted", specify **cell delete, row delete, clustering-range delete, or partition delete**. When saying "TTL expired", verify **which cells actually had a TTL**; never assume the whole row or partition expires together. Never use absence in a single `SELECT` as proof that tombstones were compacted and purged from all replicas.

## 1. Learning Objectives and Questions to Answer

After this lesson, learners should be able to explain and implement:

1. Which data TTL applies to, and how it starts and ends.
2. How CQL `TTL(column)` differs from `WRITETIME(column)` and a business `expires_at` column.
3. Which records `DELETE column`, `DELETE row`, and `DELETE partition` affect.
4. Why DELETE or TTL expiration creates tombstones instead of erasing disk bytes immediately.
5. Why `gc_grace_seconds`, compaction, repair, and replica outages relate to data "resurrection" risks.
6. Which Spring Data operations fit writing TTL or deleting at the right scope.
7. How to write automated tests when TTL depends on clocks and replicas may not respond simultaneously.
8. How to evaluate tombstones, read latency, and partition/clustering queries in real environments.

Two test categories must stay separate: **CQL/application behavior tests** (whether a column/row/partition is visible on reads) and **distributed operations tests** (replicas, compaction, repair, storage). A single-node lab proves basic semantics, not fault tolerance of an RF=3 cluster.

## 2. Example Table with Clear Partition and Clustering Keys

A system collects device events by day. An API fetches the latest events for one device on one day. Query-driven table:

```sql
CREATE TABLE events_by_device_day (
    device_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    note text,
    severity int,
    PRIMARY KEY ((device_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
)
AND default_time_to_live = 0;
```

In this schema:

- **Partition key** is `(device_id, event_day)`. One partition holds one device's events for one day.
- **Clustering columns** are `occurred_at` and `event_id`. They distinguish rows and provide time ordering inside the partition.
- **Regular columns** are `payload`, `note`, and `severity`. Each can carry TTL or be deleted independently.
- `default_time_to_live = 0` means the table **applies no default TTL**; only mutations specifying an explicit TTL expire on that schedule.

Example of a clean read path:

```sql
SELECT occurred_at, event_id, payload, note, severity
FROM events_by_device_day
WHERE device_id = ?
  AND event_day = ?
LIMIT 20;
```

This query uses the **complete partition key** and clustering order to fetch the 20 newest events. It is not a cross-device/cross-day aggregation query. If you want to filter `severity > 3` cluster-wide, neither TTL nor DELETE creates that access path; you still need an appropriate table or search engine.

### Two Rows in One Partition

In the lab, use simple IDs:

```text
Partition: (device_id = D1, event_day = 2026-11-25)

Clustering row R1:
  occurred_at = 2026-11-25T08:00:00Z
  event_id    = E1
  payload     = "temp=27"
  note        = "important"
  severity    = 2

Clustering row R2:
  occurred_at = 2026-11-25T09:00:00Z
  event_id    = E2
  payload     = "temp=31"
  note        = "review"
  severity    = 4
```

When deleting `payload` from R1, R1's `note` and `severity` must remain. When deleting R1, R2 must remain. When deleting **partition** `(D1, 2026-11-25)`, neither R1 nor R2 should remain visible under normal read semantics.

## 3. TTL in Cassandra Operates at Cell Level

TTL is specified in **seconds** using CQL `USING TTL n` on supported mutations. Normally, TTL applies to cells **written by that mutation**, without automatically attaching to every column in the row or other rows in the partition.

Example writing initial data **without TTL**:

```sql
INSERT INTO events_by_device_day (
    device_id, event_day, occurred_at, event_id,
    payload, note, severity
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T08:00:00Z',
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1,
    'temp=27',
    'important',
    2
);
```

Then rewrite only `payload` with a 60-second TTL:

```sql
UPDATE events_by_device_day
USING TTL 60
SET payload = 'temp=28'
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

Expected outcome:

- `payload` gets a TTL and will expire after ~60 seconds under Cassandra mechanics.
- `note` and `severity` **do not get a TTL merely by sharing the same row**.
- Partition keys and clustering keys are **not** regular data cells you put a TTL on so a "key self-expires".
- After `payload` expires, the row remains readable because `note` and `severity` stay live.

That final point is critical: one column disappearing does not prove the entire row was deleted. If a row has no regular/static cells or row liveness marker left, whether it appears after TTL depends on how mutations created row markers and schema details; never assume "one TTL always wipes the whole row" when cells have different TTLs.

### TTL Is Not Event Time

TTL is evaluated from write semantics and stored expiration metadata, not automatically computed as `occurred_at + n` from the event date. A late-arriving event can still live 60 seconds from the TTL-tagged mutation. If business rules require retention anchored to **event occurrence time**, design explicit TTL calculation / retention window policies instead of blindly passing `USING TTL 60` for every event.

## 4. `USING TTL` Syntax for `INSERT` and `UPDATE`

### `INSERT` with TTL on Written Values

```sql
INSERT INTO events_by_device_day (
    device_id, event_day, occurred_at, event_id,
    payload, note, severity
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T09:00:00Z',
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2,
    'temp=31',
    'review',
    4
)
USING TTL 120;
```

Regular cells written by this `INSERT` receive a 120-second TTL. Once all cells keeping the row visible expire, the row stops appearing in read results. To verify, inspect `TTL(payload)`, `TTL(note)`, and `TTL(severity)` **before expiration**.

### `UPDATE` of Selected Columns with TTL

```sql
UPDATE events_by_device_day
USING TTL 30
SET payload = 'volatile-data',
    severity = 3
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

`payload` and `severity` in this mutation receive TTL, while `note` is not rewritten. If `note` holds a live value, it survives after the other two cells expire.

### `USING TTL 0` and Overwriting TTL

For a column previously written with TTL, a new mutation with TTL 0 can **rewrite the value without an explicit TTL**:

```sql
UPDATE events_by_device_day
USING TTL 0
SET payload = 'retained'
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

This is **not** a command to "cancel expiration for the whole row", but rather **rewriting** the `payload` cell in a new mutation. On tables with non-zero `default_time_to_live`, verify interaction rules between explicit TTL and table defaults for your Cassandra version; never blindly transpose a `default_time_to_live = 0` example onto a table with default retention.

**Never attach TTL to counters** or primary-key components as if they were regular columns. Cassandra has specific TTL limitations for collections, static columns, and mutation types; verify CQL and supported behavior on your deployed version.

## 5. `TTL(column)`, `WRITETIME(column)`, and What `SELECT` Can Prove

Cassandra offers `TTL(column)` to view **remaining TTL seconds** of a live cell, and `WRITETIME(column)` to view its **write timestamp** at microsecond resolution where supported.

```sql
SELECT payload,
       TTL(payload) AS payload_ttl_s,
       WRITETIME(payload) AS payload_written_us,
       note,
       TTL(note) AS note_ttl_s,
       severity,
       TTL(severity) AS severity_ttl_s
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

Right after setting `TTL 60` on `payload`:

| Column | Expected `TTL(column)` | Meaning |
|---|---|---|
| `payload` | Counting-down positive integer, typically near 60 right after write | Cell has expiration |
| `note` | `null` (if no TTL) | Cell is not bounded by TTL |
| `severity` | `null` if never given TTL; positive integer if UPDATE set TTL | TTL reflects latest winning mutation |

Never rigidly assert `TTL(payload) = 60`: between write execution, network, coordinator, and `SELECT`, seconds may elapse. In integration tests, assert **`0 < TTL(payload) <= configuredTTL`** while the cell is live and unrefreshed.

After TTL expires, `payload` stops appearing as a live cell; if other columns persist, the row still returns with `payload` as null/absent per mapping. **`TTL(payload) = null` alone does not prove the cell expired**, since non-TTL or never-written cells also return null; inspect both **cell value and context**.

`WRITETIME` is not `occurred_at` or `updated_at`, and these functions do not build audit history. Never call `WRITETIME` on partition/clustering keys or unsupported types as if every entity property were a regular cell.

## 6. Tables with `default_time_to_live`: Effect and Limits

Cassandra supports setting a default TTL in the **table schema**:

```sql
CREATE TABLE events_with_retention (
    device_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((device_id, event_day), occurred_at, event_id)
) WITH default_time_to_live = 86400;
```

`86400` seconds equals one day. Values written to this table inherit the default policy per server semantics unless the statement sets an explicit TTL allowed by your version. Remember:

- Table default is **not** a background job running `DELETE FROM ...` every 24 hours.
- TTL on a table or cell does not mean Cassandra physically drops all related SSTables the instant expiration hits.
- A new mutation changes TTL only on **the cells it writes**, without updating prior TTL history on other columns.
- Having `default_time_to_live` does not make `event_day` auto-delete by calendar schedule.
- Altering default TTL on an existing table requires evaluating impact on **old data, new data, row liveness, and server version**; never treat schema edits as simple retroactive updates.

Never alter `default_time_to_live` on a production table just to simulate fast expiration. In labs, use a **separate table or test keyspace** to contrast explicit TTL with table defaults.

## 7. `DELETE` Has Multiple Scopes, Not One Uniform Operation

Cassandra stores deletion info at multiple granularities. For `events_by_device_day`:

| Deletion Scope | Key Condition | Logical Effect |
|---|---|---|
| **One column (cell)** | Complete row primary key + regular column name | Column deleted; other columns in row can survive |
| **One row** | Full partition key and complete clustering key | Cells/row at that clustering key are deleted |
| **Clustering range** | Full partition key + valid clustering range condition | Rows in the range deleted via range tombstone |
| **Entire partition** | Full partition key, no single-row clustering restriction | All rows in partition logically deleted |
| **Entire table** | `TRUNCATE`/`DROP TABLE` | Broad scope and different semantics; **not** a partition DELETE |

Diagram:

```mermaid
flowchart TD
    A["Partition (device_id, event_day)"] --> B["Row R1: 08:00 / E1"]
    A --> C["Row R2: 09:00 / E2"]
    B --> D["payload"]
    B --> E["note"]
    B --> F["severity"]
    G["DELETE payload WHERE full key"] -. "Affects cell" .-> D
    H["DELETE WHERE full key"] -. "Affects row" .-> B
    I["DELETE WHERE partition key"] -. "Affects all rows" .-> A
```

**Scope is determined by the primary key**, not how many rows happen to appear in `SELECT`. With composite partition key `(device_id, event_day)`, passing only `device_id` is incomplete—not "delete all days for this device". To truly erase multi-day history, the application must enumerate/coordinate matching day buckets or design bucketed retention workflows.

## 8. Deleting Exactly One Column Without Touching Others

CQL:

```sql
DELETE payload
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

This targets the **regular column `payload` of one row**. If the row still has `note` and `severity`, reading by full key still returns those values:

```sql
SELECT payload, note, severity
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

**Expected:** `payload` is null/absent; `note = 'important'`; `severity` retains its latest written live value.

Common pitfalls:

- `DELETE payload ...` is a **delete mutation**, not assigning an empty string.
- `UPDATE ... SET payload = null` in Cassandra can create deletion metadata instead of storing Java null like a normal value; verify how converters/drivers treat `null` vs `UNSET`.
- If a row had only one live cell left, deleting that cell may make the row vanish from reads, yet that **does not** mean a partition delete ran.
- `DELETE payload` does not permit deleting primary-key columns as if they were regular columns.

If a table has **static columns**, deleting a static cell follows separate key-scope rules because static cells live at partition scope; do not extrapolate from regular-column examples here. Build dedicated tests for static columns if used.

## 9. Deleting One Row Using the Complete Primary Key

For a table with two clustering columns:

```sql
DELETE FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

This is a **row delete**. It targets row R1 identified by both `occurred_at` and `event_id`; it **must not remove** row R2 at a different timestamp, even within the same `device_id + event_day`.

Verify by querying the partition:

```sql
SELECT occurred_at, event_id, payload, note, severity
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

After row delete, expect R1 absent from normal results while R2 remains (unless expired or previously deleted).

**Warning:** in Cassandra, an `UPDATE`/`DELETE` on a non-existent primary key can write a mutation/tombstone without throwing a "row not found" error. Never treat a non-throwing DELETE as proof the row existed beforehand. If existence checks are required, use conditional statements/LWT with their associated trade-offs.

## 10. Deleting an Entire Partition Using the Exact Partition Key

Broader scope:

```sql
DELETE FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

This statement specifies **one partition** via both partition key components and omits clustering constraints. Every clustering row in that partition is shadowed by a **partition deletion marker/tombstone** according to mutation timestamp and Cassandra semantics.

Verify:

```sql
SELECT occurred_at, event_id, payload
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

**Expected:** zero live rows returned unless newer writes or abnormal state exist. However, this **does not** delete partitions `(D1, 2026-11-24)` or `(D2, 2026-11-25)`.

A severe mistake is confusing a partition delete with a repository row delete:

- `deleteById(new CompositeKey(...))` generally expects **a full row's key**, per entity mapping.
- To delete all clustering rows under `device_id + event_day`, use an **explicit CQL partition delete** or a verified equivalent API.
- Never write a `deleteDay(deviceId)` method that omits `event_day` expecting to delete one day.

**Never use `TRUNCATE` to delete a partition.** `TRUNCATE events_by_device_day` wipes the **entire table**, carrying vastly different operational scope and recovery risk.

## 11. Deleting a Clustering Range: Range Tombstones

When deleting events older than a cutoff within **one specific partition**, certain `DELETE` forms support range predicates on clustering columns:

```sql
DELETE FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at < '2026-11-25T09:00:00Z';
```

The intent is deleting clustering rows in the `2026-11-25` partition with `occurred_at` before 09:00. With `((device_id, event_day), occurred_at, event_id)`, `occurred_at` is the first clustering column, so a range on it matches the structural prefix. **Exact support for DELETE range variants and prefix rules must be verified on your running Cassandra version**; never extrapolate to arbitrary filters on regular columns.

A range tombstone can shadow many rows without storing per-row deletion markers. Still, reading partitions packed with range tombstones can be expensive, especially combined with TTLs, compaction, and many SSTables.

**Distinguish:**

- `DELETE payload WHERE full row key`: deletes one regular cell.
- `DELETE WHERE full row key`: deletes one row.
- `DELETE WHERE partition key + clustering range`: deletes a row slice within the partition, when valid.
- `DELETE WHERE partition key only`: deletes the entire partition.

Never use `ALLOW FILTERING` to "force" an invalid primary-key `DELETE` condition; instead, model retention cleanly with buckets/partitions.

## 12. How Tombstones Are Created and Reclaimed

A tombstone records deleted or expired state so older replicas/SSTables do not reintroduce old data during reads and convergence.

```mermaid
flowchart TD
    A["Write cell with TTL / DELETE"] --> B["Mutation and metadata persisted"]
    B --> C{"TTL expired or DELETE?"}
    C -->|Yes| D["Data no longer returned as live cell"]
    D --> E["Tombstone participates in reads/reconciliation"]
    E --> F["Repair/replica convergence, compaction conditions"]
    F --> G{"Safe to purge?"}
    G -->|Not yet| E
    G -->|Yes| H["Compaction can drop tombstone & shadowed data"]
```

Do not interpret this diagram as a timer guaranteeing tombstones vanish after `TTL + gc_grace_seconds` seconds. Cassandra must also satisfy **compaction conditions, SSTable relationships, replica states, and repair rules**, depending on compaction strategy, version, and configuration.

For instance, an expired cell can leave metadata/liveness/tombstones inside SSTables. `SELECT` returning no live cells **does not prove** the cell's disk space was reclaimed. Disk usage drops or gets reused only after appropriate compaction/storage operations.

### Tombstones Come in Multiple Forms

| Conceptual Type or Scope | Common Source | Effect |
|---|---|---|
| Cell tombstone | Deleting a single column | Shadows old cell value |
| Row deletion marker | Deleting a row by full primary key | Shadows corresponding row data |
| Range tombstone | Deleting a clustering slice | Shadows rows across the clustering range |
| Partition deletion marker | Deleting by partition key without clustering bounds | Shadows rows in that partition |
| Expiring cell / TTL tombstone | TTL finishes | Expired value treated as no longer live |

Internal representations vary across mutation types and storage versions. This table aims to **distinguish logical scopes**, not claim each type always equals one physical tombstone record in every SSTable.

## 13. `gc_grace_seconds`, Repair, and Zombie Data Risk

The historical purpose of `gc_grace_seconds` is retaining deletion markers long enough for replicas that missed a `DELETE` to converge via mechanisms like repair. If tombstones purge too early, a stale replica holding live data can send it back during sync and cause deleted data to reappear — **zombie data**.

Example:

```text
Replica R1: receives DELETE state=X, holds tombstone at timestamp T
Replica R2: temporarily offline, still holds old state=X
R1: tombstone purges before R2 receives DELETE
R2: rejoins and exchanges data with R1

If convergence safeguards fail:
  old data from R2 can reappear.
```

**Never set `gc_grace_seconds` to 0 in production** merely to watch disk shrink faster. Certain architectures, versions, and workflows have specialized tombstone rules, yet decisions must account for RF, node outage durations, repair cadence, compaction, TTL patterns, and version-specific operations guides.

Hinted handoff **does not replace anti-entropy repair** across extended outages. Schedule repairs, verify node health, and monitor tombstones before changing retention/GC settings.

### Single-Node Tests Cannot Prove Zombie Safety

An RF=1 lab shows `DELETE` hiding data and TTL expiring; it cannot prove which replicas received markers or whether repair prevents zombie data. That requires a **dedicated cluster with RF > 1**, controlled offline/repair drills, and proper measurements—never synthetic fault injection on production.

## 14. Write Timestamps, Mutation Ordering, and `DELETE`

Cassandra reconciles competing values via **write timestamps** at microsecond precision. When a `DELETE` carries a higher timestamp than an earlier mutation, its tombstone shadows the old value. Conversely, a valid newer mutation with an even higher timestamp after `DELETE` makes data live again.

Lab-only example:

```sql
UPDATE events_by_device_day
USING TIMESTAMP 1760000000000100
SET note = 'before-delete'
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;

DELETE note FROM events_by_device_day
USING TIMESTAMP 1760000000000200
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

After `DELETE`, a new `note` write with timestamp `1760000000000150` (lower than the tombstone) must not win. **Request arrival order at the coordinator is not an absolute business ordering.**

**Crucial lab note:** Once using fixed `USING TIMESTAMP` values, never mix them randomly with driver-generated wall-clock timestamps and expect run order to dictate results. If a manual timestamp is lower than a prior value, a "newly executed" mutation stays invisible. Timestamp tests should use dedicated tables/keyspaces or fresh keys with one consistent timestamp rule.

TTL and timestamps solve two different problems:

- **TTL** decides when a cell expires under expiration semantics.
- **Write timestamp** decides which value wins under competing mutations.

An expired cell never reverts to "the previous data state"; TTL does not resurrect older versions underneath a cell. If history tracking is needed, design a dedicated event/history table.

## 15. Consistency and Correctness of TTL/DELETE Tests

The same `DELETE` or TTL update can be observed differently if reads/writes use overly weak CL before replicas converge.

| Context | What to Know |
|---|---|
| Write `LOCAL_ONE`, read `LOCAL_ONE` right away | May miss new mutation if read hits an un-updated replica |
| Write `LOCAL_QUORUM`, read `LOCAL_QUORUM` in same RF=3 DC | Replica sets overlap under healthy assumptions; still account for timestamps and concurrency |
| Read in DC2 right after local write in DC1 | Do not assume DC2 converged instantaneously |
| RF=1 cluster | Cannot simulate quorum or replica lag |
| Reading across pages in one partition | Paging state is not an immutable data snapshot |

**A TTL test doing one `SELECT` right after a CL=ONE write easily yields false negatives.** When testing TTL semantics:

1. Check keyspace/RF and pick CL fitting the test objective.
2. Write with fixed keys and verify the value is readable before waiting for TTL.
3. Use bounded polling with a deadline instead of a short fixed sleep.
4. Check post-expiry outcomes, distinguishing column disappearance from row/partition disappearance.
5. When needed, verify tracing/replica convergence in a dedicated multi-node lab.

Never assume `LOCAL_QUORUM` makes TTL expire faster or tombstones purge sooner; CL controls response rules, not compaction.

## 16. Spring Data Cassandra: Entity and Composite Key Model

Mapping the example table to Java:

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
public class DeviceEventKey implements Serializable {

    @PrimaryKeyColumn(name = "device_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructor, getters/setters, equals/hashCode per key semantics.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {

    @PrimaryKey
    private DeviceEventKey key;

    @Column("payload")
    private String payload;

    @Column("note")
    private String note;

    @Column("severity")
    private Integer severity;

    // Constructor, getters/setters; watch null fields on updates.
}
```

A repository typed with the composite key ID:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {
}
```

**Important consequence:** `deleteById(DeviceEventKey)` targets **one row**, because the key class includes **both partition key and clustering columns**. It is not an API to delete every row for `deviceId + eventDay`.

These Java classes are intentionally condensed to highlight mapping; in real projects, provide constructors and accessors matching the mapping framework, `equals/hashCode` on keys, and round-trip tests. For real tables using static columns or UDTs, mutation/TTL scopes have additional details requiring verification.

## 17. Spring Data Write Options, `@TimeToLive`, and Version Limits

Spring Data Cassandra provides APIs to configure TTL for mapped mutations. Common write paths include:

| Write Path | Role | Things to Watch |
|---|---|---|
| `CassandraOperations.insert(entity)` | Inserts entity using mapping/driver defaults | Does not automatically attach TTL to all fields |
| `InsertOptions` | TTL and insert options in supported versions | TTL applies to inserted cells |
| `UpdateOptions` | Update options in supported APIs | Does not automatically turn whole-entity updates into single-column updates |
| `@TimeToLive` | TTL metadata on an entity property in supporting Spring Data versions | Verify annotation/property types and exact write behavior |
| `CqlOperations` / `CqlTemplate` | Executes explicit CQL with `USING TTL ?` | Ideal when writing only one or a few columns |
| `CqlSession` | Prepared/bound statements in Java Driver | Full control over CQL, TTL, consistency, paging, and timeouts |

Example intent using the insert builder in supporting releases:

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.InsertOptions;

// Verify exact builder/overloads for your Spring Data Cassandra version.
InsertOptions options = InsertOptions.builder()
    .ttl(Duration.ofSeconds(120))
    .build();

operations.insert(event, options);
```

`event` is a complete `DeviceEvent` with a valid key. **This mainly illustrates entity-level TTL configuration**; verify exact syntax/overloads in the Javadoc of your project's library version. Never assume inserting an entity with `InsertOptions` sets TTL only on `payload`: the entity has multiple regular columns and the converter may write multiple values.

When requirements say "only `payload` gets TTL while `note` persists", an explicit `UPDATE ... USING TTL ? SET payload = ? WHERE full-key` is much clearer.

### Why Null and `UNSET` Are Common Pitfalls

If an entity has `payload = null` and a service calls `save(entity)` or `update(entity)`, the emitted SQL/CQL depends on mapping, converters, and null/unset rules. Cassandra distinguishes:

- **NULL**: can emit a cell deletion/tombstone mutation.
- **UNSET**: typically means "do not write this column" in supporting statements/driver versions.

Never assume "a null field means leave the column untouched" without verifying. On tables with TTLs and tombstones, an unintended whole-entity update can inflate tombstones or overwrite TTLs on unrelated columns. Prefer column-targeted updates verified with integration tests on your actual version.

## 18. `CqlOperations`: Explicit API for Column and Partition Deletion

`CqlOperations` sits at Spring Data Cassandra's CQL layer (commonly implemented by `CqlTemplate`), fitting operations scoped by **exact CQL keys** rather than ambiguous mapped-entity saves.

Example DAO:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.CqlOperations;
import org.springframework.stereotype.Repository;

@Repository
public class EventMaintenanceDao {
    private final CqlOperations cql;

    public EventMaintenanceDao(CqlOperations cql) {
        this.cql = cql;
    }

    public void updatePayloadWithTtl(
            UUID deviceId, LocalDate day, Instant occurredAt,
            UUID eventId, String payload, int ttlSeconds) {

        if (ttlSeconds < 1 || ttlSeconds > 3600) {
            throw new IllegalArgumentException("ttl must be 1..3600");
        }
        cql.execute(
            "UPDATE events_by_device_day USING TTL ? " +
            "SET payload = ? " +
            "WHERE device_id = ? AND event_day = ? " +
            "AND occurred_at = ? AND event_id = ?",
            ttlSeconds, payload, deviceId, day, occurredAt, eventId
        );
    }

    public void deletePayload(
            UUID deviceId, LocalDate day, Instant occurredAt, UUID eventId) {
        cql.execute(
            "DELETE payload FROM events_by_device_day " +
            "WHERE device_id = ? AND event_day = ? " +
            "AND occurred_at = ? AND event_id = ?",
            deviceId, day, occurredAt, eventId
        );
    }

    public void deleteEventRow(
            UUID deviceId, LocalDate day, Instant occurredAt, UUID eventId) {
        cql.execute(
            "DELETE FROM events_by_device_day " +
            "WHERE device_id = ? AND event_day = ? " +
            "AND occurred_at = ? AND event_id = ?",
            deviceId, day, occurredAt, eventId
        );
    }

    public void deleteDayPartition(UUID deviceId, LocalDate day) {
        cql.execute(
            "DELETE FROM events_by_device_day " +
            "WHERE device_id = ? AND event_day = ?",
            deviceId, day
        );
    }
}
```

This uses `CqlOperations.execute(String, Object... args)` in supporting versions: Spring prepares/binds arguments; verify Javadoc for your dependency. Validate `deviceId`, `day`, `occurredAt`, and `eventId` and authorize actor ownership.

**These three delete methods have vastly different scopes** even though all start with `DELETE`. In particular, `deleteDayPartition` wipes all events for a device on an entire day; never expose it alongside ordinary single-event delete endpoints.

**Idempotency:** re-executing a `DELETE` with the same key is typically acceptable logically ("data remains absent"), yet each new mutation can carry a fresh timestamp and emit extra deletion state. For post-timeout retries, define clear ID and timestamp policies rather than assuming every `DELETE` is completely side-effect-free.

## 19. Java Driver Prepared Statements and a Polling Integration Test

With Java Driver 4.x, pre-prepare CQL templates:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class TtlDriverDao {
    private final CqlSession session;
    private final PreparedStatement withTtl;
    private final PreparedStatement byKey;

    public TtlDriverDao(CqlSession session) {
        this.session = session;
        this.withTtl = session.prepare(
            "UPDATE events_by_device_day USING TTL ? " +
            "SET payload = ? WHERE device_id = ? AND event_day = ? " +
            "AND occurred_at = ? AND event_id = ?"
        );
        this.byKey = session.prepare(
            "SELECT payload, note, TTL(payload) AS ttl_s " +
            "FROM events_by_device_day " +
            "WHERE device_id = ? AND event_day = ? " +
            "AND occurred_at = ? AND event_id = ?"
        );
    }

    public void setPayload(
            int seconds, String payload, UUID deviceId, LocalDate day,
            Instant occurredAt, UUID eventId) {
        session.execute(
            withTtl.bind(seconds, payload, deviceId, day, occurredAt, eventId)
        );
    }

    public boolean payloadHasExpired(
            UUID deviceId, LocalDate day, Instant occurredAt, UUID eventId) {
        var row = session.execute(
            byKey.bind(deviceId, day, occurredAt, eventId)
        ).one();
        return row != null
            && row.isNull("payload")
            && "important".equals(row.getString("note"));
    }
}
```

This illustrative DAO assumes an existing row holding `note = 'important'` **without TTL** at the matching key. `payloadHasExpired` checks one specific condition: `payload` is no longer live while `note` survives. It **cannot** distinguish "payload never existed" from "payload expired" unless data was verified **before** waiting.

### Integration Tests Should Avoid Fixed Sleeps

If your project uses Awaitility and a dedicated Cassandra test instance, follow this pattern:

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import org.junit.jupiter.api.Test;

@Test
void onlyPayloadExpiresAndNoteSurvives() {
    // Setup: seed row with note="important" (no TTL) and payload="initial".
    // Verify row before update, using full primary key.

    dao.setPayload(12, "temporary", deviceId, day, occurredAt, eventId);

    // Before expiration, confirm payload was actually written.
    assertEquals("temporary", readPayloadByFullKey());

    await()
        .atMost(Duration.ofSeconds(45))
        .pollInterval(Duration.ofSeconds(1))
        .untilAsserted(() -> {
            // readPayloadByFullKey() should return null once cell TTL expires.
            assertEquals(null, readPayloadByFullKey());
            assertEquals("important", readNoteByFullKey());
        });
}
```

This is a **test skeleton**: place it inside an actual test class declaring `dao`/`deviceId`/`day`/`occurredAt`/`eventId` and helpers, seeding data, with Awaitility on the classpath. Do not treat this excerpt as a standalone runnable Java file.

Why poll? TTL has second-level granularity, and exact expiry depends on write receipt time, node clocks, and network latency. Doing `Thread.sleep(12_000)` then asserting immediately causes flaky tests. Bounded-deadline polling with clear before/after checks holds up much better in CI.

**Avoid overly short TTLs** like 1 second in integration tests with variable startup and request overhead; 10–30 seconds makes behavior reliably observable despite slightly longer test duration.

## 20. Lab: Independently Verifying TTL, Cell Delete, Row Delete, and Partition Delete

Practice only in a **disposable lab keyspace**—never in production or shared keyspaces. To keep tests from interfering with one another, **each test case must use fresh IDs or partitions**, rather than rewriting keys carrying high tombstone timestamps from earlier runs.

### 20.1. Preparing the Keyspace and Table

```sql
CREATE KEYSPACE IF NOT EXISTS ttl_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS ttl_lab.events_by_device_day (
    device_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    note text,
    severity int,
    PRIMARY KEY ((device_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
)
AND default_time_to_live = 0;
```

`dc1` and RF=1 are only for a single-node Cassandra test instance whose DC is named `dc1`. On RF>1 clusters, set RF to match topology, replication strategy, and chosen consistency. **Never enable destructive schema actions** like `RECREATE_DROP_UNUSED` on keyspaces holding non-lab data.

To keep subsequent queries short, select the keyspace in `cqlsh`:

```sql
USE ttl_lab;
```

### 20.2. Seed Two Rows in the Same Partition

```sql
INSERT INTO events_by_device_day (
    device_id, event_day, occurred_at, event_id,
    payload, note, severity
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T08:00:00Z',
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1,
    'initial-r1', 'important-r1', 2
);

INSERT INTO events_by_device_day (
    device_id, event_day, occurred_at, event_id,
    payload, note, severity
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T09:00:00Z',
    aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2,
    'initial-r2', 'important-r2', 4
);
```

Verify both rows exist:

```sql
SELECT occurred_at, event_id, payload, note, severity
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

**Expected:** R1 and R2 share the daily partition, ordered newest first by clustering order. If you ran earlier labs with the same IDs, old data/tombstones can alter state; clean **only the lab keyspace** and use fresh IDs for a reliable baseline.

### 20.3. Single-Column TTL Case

```sql
UPDATE events_by_device_day
USING TTL 30
SET payload = 'temporary-r1'
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

Immediately after writing, read:

```sql
SELECT payload, TTL(payload) AS payload_ttl_s,
       note, TTL(note) AS note_ttl_s, severity
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

**Expected before expiration:** `payload = 'temporary-r1'`, `payload_ttl_s` is positive, `note = 'important-r1'`, and `note_ttl_s = null`.

After 30 seconds pass and reads reflect expiration, re-run the same `SELECT`. **Expected:** `payload` is null, while `note` and `severity` persist and R1 remains readable. You do not need to wait for compaction to verify logical expiry.

### 20.4. Single-Column `DELETE` Case

On a **fresh row or after re-seeding an isolated test**:

```sql
DELETE note
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T09:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2;
```

Read R2:

```sql
SELECT payload, note, severity
FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T09:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa2;
```

**Expected:** `note` is gone; R2's `payload` and `severity` are not deleted just because they sit in the same row.

### 20.5. Single-Row `DELETE` Case

```sql
DELETE FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25'
  AND occurred_at = '2026-11-25T08:00:00Z'
  AND event_id = aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaa1;
```

Check the whole partition: **R1 vanishes, R2 remains** (assuming R2 wasn't deleted). Never use `DELETE payload` to simulate a row delete.

### 20.6. Full-Partition `DELETE` Case

```sql
DELETE FROM events_by_device_day
WHERE device_id = 11111111-1111-1111-1111-111111111111
  AND event_day = '2026-11-25';
```

After this statement, querying the partition from Section 20.2 must return zero live rows. Seed **another partition** such as `(D1, 2026-11-26)` or `(D2, 2026-11-25)` and verify it is **unaffected**. This step is vital for catching accidental DELETE scope bugs.

### Summary Expectation Table

| Operation | R1.payload | R1.note | R2 |
|---|---|---|---|
| After seed | `initial-r1` | `important-r1` | Intact |
| TTL 30 only on R1.payload, pre-expiry | `temporary-r1` | `important-r1` | Intact |
| TTL expired, no other deletes | null | `important-r1` | Intact |
| DELETE R2.note | Per current TTL state | `important-r1` | R2 survives with note null |
| DELETE entire R1 | Row R1 gone | Row R1 gone | R2 survives |
| DELETE partition | Row R1 gone | Row R1 gone | Row R2 gone |

These rows depend on the **sequence of lab steps** above. In automated tests, give each case its own keys so TTL timing, tombstone timestamps, and other tests never interfere.

## 21. Negative Tests: Also Verify What Must Be Disallowed

Beyond "successful deletion", test requests that could accidentally destroy data:

1. **Missing composite partition key component:** only `device_id` provided, missing `event_day`; the app must never silently wipe all days.
2. **Missing clustering key when deleting one row:** service receives `event_id` without `occurred_at`; never fall back to deleting the partition just to "make it run".
3. **Missing authorization:** user does not own `device_id`; `DELETE` must be blocked before reaching Cassandra.
4. **Negative / zero / huge TTL:** API enforces clear contracts rather than silently turning them into "delete now" or "keep forever" unintentionally.
5. **Non-existent row:** `DELETE` may return no error; enforce explicit business semantics if the API distinguishes 404 from idempotent delete.
6. **Overwrite after tombstone:** a newer mutation with a lower timestamp than the deletion marker must not resurrect the cell.
7. **TTL does not leak to sibling columns:** verify `TTL(note)` is null and `note` remains readable.
8. **Multi-bucket isolation:** deleting one `event_day` does not touch adjacent days.
9. **Retry after timeout:** verify retries never accidentally widen from column delete to partition delete.
10. **Production tables:** forbid using `TRUNCATE`/`DROP TABLE` in place of keyed deletes.

When testing CQL errors or bad input, identify whether failure belongs to **service validation**, **binding/mapping**, **Cassandra primary-key rules**, or **consistency/replicas**. Never assert brittle exception text that varies across versions.

## 22. How Do Tombstones Affect Paging and Performance?

A query with `LIMIT 20` requests **at most 20 live rows**, not a promise Cassandra checks only 20 physical entries in memtables/SSTables. If thousands of expired or deleted rows sit interleaved with live rows, Cassandra may traverse many tombstones to find 20 valid rows.

For example, a daily partition holds 100,000 events, yet 99% of `payload` values expired and most rows hold no live data. Reading the 20 latest rows can incur significant cost from:

- Multiple SSTables containing differing cell/tombstone versions.
- Range/row/partition tombstones applied during reads.
- Non-uniform TTLs keeping rows alive via one remaining cell even though most data expired.
- Uncompacted shadowed data.
- Hot partitions or heavy concurrent reads on one large bucket.

Design measures matter far more than tweaking `LIMIT`:

| Problem | Direction |
|---|---|
| Overly wide partition | Bucket by day/hour or shard appropriately; cap partition size |
| Heavy simultaneous TTLs | Evaluate retention patterns, write amplification, and compaction strategy |
| Need to delete whole days | Partition by day so DELETE has an exact scope |
| Excessive range tombstones | Avoid piling range deletes into giant partitions |
| Stale data lingering long | Manage compaction/repair and monitor tombstones |
| Scanning all partitions | Design tables around access patterns; avoid `ALLOW FILTERING` |
| Long lists | Use proper paging state/page sizes and cap responses |
| Deletions/TTLs across projections | Build dedicated sync, reconciliation, and monitoring |

Compaction strategies like TWCS can fit certain TTL-enabled time-series workloads, yet time windows, late-arrival handling, and timestamps must be carefully validated. Never enable a strategy solely because you see many tombstones.

## 23. System Observability: Metrics to Collect

To see the real load imposed by DELETE/TTL, use tools matching your running Cassandra and driver versions:

- **Read latency p50/p95/p99** by table, statement, and partition-key hotspots (without logging sensitive data).
- **Tombstones scanned per read** and tombstone-threshold warnings/failures if exposed by Cassandra metrics/logs.
- **SSTable counts, pending compactions, disk usage, live/total space** to understand uncollected physical storage.
- **Partition sizes** and clustering row counts, especially for hot partitions.
- **Node up/down, hinted handoff, repair status** when RF>1.
- **Write latency, timeouts, retries** on TTL/DELETE mutations.
- **Actual TTLs on live cells**, selectively verified via `TTL(column)`.

Commands like `nodetool tablestats`, `nodetool compactionstats`, Cassandra/Prometheus metrics, and server logs aid monitoring; exact syntax/metrics vary by version, and **there is rarely an exact "live tombstone count" column from a simple CQL query**.

Never run full-table `COUNT(*)` or scan huge numbers of partitions in production to "count tombstones". Never use `DESCRIBE TABLE` as proof storage compacted—it shows schema only.

## 24. Typical Misconceptions

| Claim | True or False? | Explanation |
|---|---|---|
| "TTL 30 deletes the whole partition after 30 seconds." | **False** | TTL attaches to cells written by the mutation |
| "`TTL(column)` returning null proves it just expired." | **False** | Non-TTL or non-existent cells also return null |
| "Deleting one column deletes every column in the row." | **False** | Cell deletion has its own scope |
| "Deleting by partition key deletes only the newest row." | **False** | Targets the entire partition |
| "`deleteById(compositeKey)` deletes the entire partition." | **False** | Key includes clustering columns representing one row |
| "After DELETE, disk usage drops immediately." | **False** | Tombstones, SSTables, and compaction have their own lifecycles |
| "`LIMIT 20` always reads at most 20 physical values." | **False** | May traverse many tombstones to find 20 live rows |
| "Lowering `gc_grace_seconds` to 0 is always better." | **False** | Risks zombie data if replicas fail to converge |
| "`QUORUM` consistency makes TTL expire sooner." | **False** | CL and TTL solve two unrelated problems |
| "One empty `SELECT` proves every replica wiped everything." | **False** | Logical reads do not prove physical purging |
| "Updating an entity with null always keeps the DB column." | **False** | Must check NULL/UNSET and converters |
| "A DELETE without errors means the row existed beforehand." | **False** | Cassandra mutations do not report missing rows by default |
| "Row delete and `TRUNCATE` share the same scope." | **False** | `TRUNCATE` wipes the entire table |
| "TTL expiration restores the cell's previous version." | **False** | TTL is not a version stack with undo |

## 25. Checklist Before Shipping TTL or Data-Deletion Features

1. **Access pattern:** do the table's partition/clustering keys fit the required deletion operations?
2. **Exact scope:** cell, row, range, or partition; do method/API names reflect the exact scope?
3. **Authorization:** is the actor authorized for the specific device/tenant/bucket?
4. **Where TTL is set:** table default, `InsertOptions`, `UpdateOptions`, annotations, or explicit CQL?
5. **Remaining columns:** must any cells live longer; were per-column TTLs tested separately?
6. **Timing:** TTL uses seconds; use polling tests and avoid asserting exact wall-clock expiration instants.
7. **Writetime:** do you understand competition among new writes, deletes, and higher/lower timestamps?
8. **Null/UNSET:** can the mapper create unexpected tombstones when saving partial entities?
9. **Retry/idempotency:** on timeout, are mutations safely retried with identical keys?
10. **Replicas:** are RF/CL sufficient for testing semantics and convergence?
11. **Tombstone lifecycle:** are repair cadence, GC grace, and compaction aligned?
12. **Performance:** have partition sizes, row counts, scanned tombstones, paging, and p95/p99 been measured?
13. **Retention:** do default TTL changes impact old/new data and projection sync?
14. **Non-destructive safeguards:** are tests isolated without production `TRUNCATE`/`DROP`?
15. **Schema and versions:** are Spring Data Cassandra, driver, and CQL DELETE/TTL behaviors verified on real dependencies?
16. **Observability:** do logs use safe query codes/IDs without exposing sensitive payloads?
17. **Post-verification:** after deletion, verify both what disappeared **and** what had to stay.
18. **Recovery plan:** do you understand accidental partition-delete risks and suitable backup/restore procedures?

**Conclusion:** With Spring Data Cassandra, testing TTL and `DELETE` must start from the **primary key structure** and **mutation scope**. TTL expires only TTL-tagged cells; `DELETE column` targets a cell, `DELETE` with a full primary key targets a row, and `DELETE` with a full partition key and no clustering keys targets the **entire partition**. These actions create/retain tombstones under Cassandra's rules and do not guarantee immediate disk reclamation. A sound system relies on a **query-driven data model**, proper statements via `CassandraTemplate`/`CqlTemplate` or the driver, polling-based timing tests, authorization guards, and disciplined management of compaction, repair, consistency, and paging.

## References

- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `INSERT`/`UPDATE` with TTL, `DELETE`, clustering restrictions.
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): primary keys and `default_time_to_live`.
- [Apache Cassandra — Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html): tombstone concepts and operational impact.
- [Apache Cassandra — Repair](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/repair.html): replica synchronization, anti-entropy repair.
- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): `@Table`, `@PrimaryKeyClass`, and object mapping.
- [Spring Data Cassandra — Template API](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): entity-level insert, update, and delete operations.
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html): `CqlOperations`, statement binding, and query APIs.
- [Java Driver — Prepared statements](https://apache.github.io/cassandra-java-driver/4.18.1/core/statements/prepared/): preparing statements and binding parameters.
