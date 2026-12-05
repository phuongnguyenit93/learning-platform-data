# `gc_grace_seconds`, Repair, and the Risk of Deleted Data Reappearing

In **Spring Data Cassandra**, calling `repository.deleteById(...)`, `CassandraTemplate.delete(...)`, or a `DELETE` via `CqlTemplate` can return success, yet that **does not mean every copy of the data was physically erased immediately**. Apache Cassandra is a distributed database: each partition has multiple replicas, a replica may be temporarily unreachable, and data is reconciled by mutation timestamp. For replicas to eventually agree that a value was deleted, Cassandra uses **tombstones**.

Tombstones also need cleanup to avoid wasting disk and slowing down queries. However, purging them too early—before an absent replica receives the deletion—can cause **zombie data**, where deleted data unexpectedly reappears. Three tightly coupled concepts govern this: **`gc_grace_seconds`**, **anti-entropy repair**, and **compaction**.

This lesson belongs to the **TTL and tombstones** chapter of the `SPRING_DATA_CASSANDRA` module. After this lesson, you should be able to explain why tombstones exist, distinguish "eligible for tombstone removal" from "physically erased", identify a zombie scenario, design a safe repair schedule, and evaluate `gc_grace_seconds` changes in multi-node/multi-datacenter clusters.

## 1. Tombstone: A Propagatable Deletion Across Replicas

Suppose a keyspace is configured with replication factor (RF) 3. A partition has replicas at R1, R2, and R3. When the application deletes a cell or row, Cassandra writes a **deletion marker (tombstone)** with timestamp metadata. This marker can propagate between replicas and participate in version reconciliation.

| State | Accurate Understanding |
| --- | --- |
| Live cell value | Holds a data version with write timestamp and associated metadata |
| Cell deleted via `DELETE` | Tombstone records that older versions must not be treated as live |
| TTL-expired value | Expiration creates delete semantics; expired data participates in tombstone/compaction handling |
| Replica temporarily missed the deletion | That replica may still hold the **old version** |
| Tombstone purged after compaction conditions are met | Marker is no longer present to shadow old data if old data resurfaces |

Crucially, **deletion is not simply erasing bytes from one file when the request arrives**. In a distributed system, deletion markers must persist long enough that stale copies cannot accidentally become a source restoring deleted data.

```mermaid
flowchart TD
    A["DELETE or TTL expiration"] --> B["Tombstone / deletion metadata"]
    B --> C["Replicas converge"]
    B --> D["Retain tombstone during grace window"]
    C --> E["Anti-entropy repair reconciles replicas"]
    D --> F["Compaction checks purge eligibility"]
    E --> F
    F --> G["May purge tombstone when safe"]
    H["Stale replica still holds live cell"] --> I["Zombie risk if tombstone is gone"]
    G --> I
```

This diagram shows **logical relationships**; it does not mean Cassandra checks "did repair finish" as a mandatory gate before every purge. Under traditional settings, passing the grace window and compaction conditions can suffice for tombstone removal; therefore, **running timely repairs is an operational responsibility**.

## 2. Example Table and Partition-Distributed Data

Suppose a telemetry system stores device events by tenant and UTC day. An illustrative keyspace uses `NetworkTopologyStrategy`:

```sql
-- Example for a cluster with datacenter named dc1.
-- RF and DC names must match actual topology when deploying.
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
```

Table:

```sql
CREATE TABLE telemetry.events_by_device_day (
    tenant_id    text,
    device_id    text,
    event_day    date,
    occurred_at  timestamp,
    event_id     uuid,
    event_type   text,
    payload      text,
    PRIMARY KEY ((tenant_id, device_id, event_day),
                 occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC)
  AND gc_grace_seconds = 864000;
```

Here `(tenant_id, device_id, event_day)` is the **composite partition key**; `occurred_at` and `event_id` are **clustering columns**. Replicas are determined by the **partition key**, not by `event_type` or `payload`.

Example reading latest events:

```sql
SELECT occurred_at, event_id, event_type
FROM telemetry.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
LIMIT 50;
```

This CQL query binds the complete partition key and leverages clustering order inside the partition. Tombstone issues can slow this read path even though the CQL is completely valid: Cassandra must distinguish live cells, deleted cells, deleted rows, and expired data while assembling results.

**Note:** The DDL above is a learning model only. Do not create or modify production keyspaces or tables from this article; schema migrations require review, testing, and scheduled rollout.

## 3. What Does `gc_grace_seconds` Actually Control?

`gc_grace_seconds` is a **table-level property**, in seconds, defining a retention window for deletion markers before tombstones become eligible to be **purged** by compaction under your Cassandra version's mechanics.

```sql
ALTER TABLE telemetry.events_by_device_day
WITH gc_grace_seconds = 864000;
```

With value `864000`:

\[
864000\ \text{seconds} = 10\ \text{days}
\]

In many traditional Cassandra configurations, 10 days is a common default; **never assume it applies** to every table, version, or managed service. Inspect actual cluster metadata and settings.

### `gc_grace_seconds` Is Not TTL

| Property | Applies To | Meaning |
| --- | --- | --- |
| `USING TTL 3600` | Cells written by a CQL statement with TTL | Value has a one-hour lifespan, then expires |
| `default_time_to_live` | Values written to the table under default TTL policy | Creates a table-level expiration policy, with limits and overrides |
| `gc_grace_seconds` | Grace duration related to the table's tombstones | Provides safety window when tombstones are evaluated for purging |
| Compaction timing | SSTables and compaction strategy | Influences **when** data/tombstones can be physically dropped |
| Anti-entropy repair | Replicas / token ranges | Reconciles diverging data versions across replicas |

For example, a cell with a one-hour TTL **does not mean** all bytes vanish from disk after one hour. After TTL, the value is no longer returned as live once expired, yet expired data/tombstones must still go through storage and eligible compaction.

### Three Dangerous Misconceptions

1. `gc_grace_seconds = 864000` **does not guarantee tombstones are deleted after exactly 10 days**.
2. Grace having elapsed **does not mean absent replicas were repaired**.
3. Raising read/write consistency levels **does not replace repair** and does not ensure unreachable replicas received deletions.

A tombstone can survive past grace because its SSTable hasn't compacted, overlaps with older data, or hits other safety checks. Conversely, **never rely on compaction "probably running slowly" as an excuse for late repairs**.

## 4. Zombie Data: How Does Deleted Data Reappear?

Consider a partition with three replicas R1, R2, and R3. Initially all three store:

```text
K = (tenant-a, device-7, 2026-11-25, t1, event-1)
event_type = "SENSOR_ALERT"
```

A risky sequence of events:

| Illustrative Time | R1 | R2 | R3 |
| --- | --- | --- | --- |
| Day 0, before delete | Holds live cell | Holds live cell | Holds live cell |
| Day 0, R3 disconnects | Online | Online | Offline, keeps old live cell |
| Day 0, DELETE accepted | Receives tombstone | Receives tombstone | Misses tombstone |
| Days 1–10 | Tombstone remains | Tombstone remains | Still offline |
| Day 11, eligible compaction | Tombstone **may** purge | Tombstone **may** purge | Still holds old live cell |
| Day 12, R3 returns and syncs/reads | No deletion left to beat it | No deletion left to beat it | May propagate old version |

Once deletion metadata is purged from healthy replicas while R3 still holds the pre-delete live version, subsequent data exchange or repair can **restore the old version**. This is *zombie resurrection*.

```mermaid
sequenceDiagram
    participant App
    participant R1
    participant R2
    participant R3
    Note over R3: Offline, still holds old data
    App->>R1: DELETE K (day 0)
    R1->>R2: Replicate mutation/tombstone
    R2-->>App: Enough ACKs for CL
    Note over R1,R2: Tombstone retained during grace
    Note over R1,R2: After grace, compaction may purge
    Note over R3: Returns after deletion purged elsewhere
    R3->>R1: Old live version
    Note over R1,R3: Risk of old data returning due to missing tombstone
```

This is a **conditional scenario**, not a claim that "past day 11 zombies are guaranteed". If the tombstone hasn't purged yet, or R3 received the deletion through earlier synchronization, data remains protected. What creates the risk is **a replica holding old data + missing the deletion + tombstones elsewhere having vanished**.

### Why Consistency Level Alone Is Insufficient

With RF = 3 and `QUORUM`/local quorum writes in a DC, a delete succeeds on R1 and R2 even while R3 is offline. Quorum gives clear acknowledgment semantics, yet **does not guarantee R3 received the tombstone**. If tombstones purge before reconciling R3, the issue can still occur.

Even a `SELECT` returning empty results from R1/R2 does not prove the deletion safely reached every replica that might still hold old data.

## 5. How Does Repair Prevent Zombies?

**Anti-entropy repair** is Cassandra's mechanism for comparing data across replicas for requested token ranges, detecting discrepancies, and synchronizing necessary versions. Cassandra provides different repair modes/tools depending on version and operations stack, yet the core principle here is: **a replica that missed a deletion must receive the deletion info while the tombstone still exists**.

If repair succeeds before the tombstone becomes purge-eligible, R3 receives the deletion. Later, when compaction cleans tombstones across replicas under proper conditions, no replica holds an old copy capable of resurrecting the data.

```mermaid
flowchart LR
    A["A replica missed DELETE"] --> B{"Tombstone still exists?"}
    B -->|Yes| C["Repair reconciles token range"]
    C --> D["Stale replica receives deletion"]
    D --> E["Post-grace compaction under safety rules"]
    B -->|No| F["Risk: no deletion left to beat old live cell"]
```

### Difference Between Repair and Other Mechanisms

| Mechanism | What Does It Help With? | Why Doesn't It Replace Periodic Repair? |
| --- | --- | --- |
| **Hinted handoff** | Stores/delivers some mutations when a replica is briefly unavailable | Hints have retention windows, caps, and operational limits; long-offline nodes miss them |
| **Read repair / read reconciliation** | Can sync discrepancies spotted during some read operations | Covers only queried ranges; won't cover all data before grace expires |
| **Anti-entropy repair** | Reconciles selected token ranges across replicas | Must run **full scope, on schedule, and succeed**; one command skipping ranges isn't enough |
| **Compaction** | Merges SSTables and cleans eligible data/tombstones | Never contacts offline replicas to deliver missed deletions |
| **`QUORUM` consistency** | Controls required ACK/response count | Does not require every replica to have received the deletion |

Do not rely on a **single mechanism** like hints or "the app does lots of SELECTs" in place of a repair plan. In multi-DC systems, understand the replication strategy and which DCs/replicas are actually covered.

## 6. Repair Schedule and Its Relationship to `gc_grace_seconds`

A classic operational rule is **completing full-scope repair across all protected data within less time than `gc_grace_seconds`**, leaving buffer for job failures, node downtime, and retries.

For example, if `gc_grace_seconds = 10` days:

- Running repair **once every 7 days** is only a scheduling starting point, not a guarantee; a failed or stalled job can stretch the gap beyond 10 days.
- Track the **last successful repair time** for every critical data range/replica, not just "when cron last triggered".
- If a replica was down too long, restarting it straight into normal traffic **is not always safe**. Follow version- and data-appropriate recovery/rebuild playbooks.
- With many nodes and DCs where repair splits by ranges, schedules must verify **real coverage**, not just that a cron job exists.

### Mental Formula for Safety Margin

Let:

- `G`: table grace period;
- `I`: maximum interval between **successful, full-scope** repairs;
- `F`: buffer time for failure detection, retries, slow nodes, and maintenance.

A useful operational target is:

\[
I + F < G
\]

This is a **buffered scheduling rule**, not an absolute theorem: also account for replicas offline past grace, repairs skipping token ranges, skewed timestamps, or special SSTable/compaction behavior.

If operations cannot meet this condition, do not set `gc_grace_seconds = 0` to make things "lighter"; consider increasing grace, boosting repair capacity, adjusting retention architecture, or updating node-replacement procedures.

## 7. Full Repair, Incremental Repair, and Execution Scope

Cassandra supports multiple repair modes and tools; defaults, CLI flags, and interactions between repair and repaired/unrepaired SSTables vary across versions. Design around **coverage outcomes**, not memorizing a single flag name.

Reference command example:

```bash
# Illustrates common syntax; DO NOT run on production
# before checking version-specific docs and runbooks.
nodetool repair --full telemetry events_by_device_day
```

`--full` requests a **full repair** in versions supporting that flag. Do not assume invoking it once on one node always guarantees every partition across all replicas and DCs was repaired. Verify token ranges, primary-range scope, parallelism, incremental/full strategy, job status, and excluded nodes.

Checkpoints to control:

1. **Scope:** keyspace/table, token ranges, primary ranges, datacenters, and participating nodes.
2. **Success:** job completed cleanly; no failed or aborted ranges.
3. **History:** last successful completion per range, not merely cron trigger timestamps.
4. **Absent nodes:** were nodes offline during repair reconciled afterward?
5. **Load:** repair consumes CPU, disk I/O, and network, potentially affecting API p95/p99.
6. **Version:** incremental/repair implementations evolved across releases with known caveats; verify runbooks for your cluster.

**Repair is not a backup.** If data was already purged or stale live cells resurrected deleted data, repair cannot deduce business history to "re-delete correctly" without markers or a trusted source of truth. Recovery may need independent sources of truth and reconciliation workflows.

## 8. Compaction Determines When Tombstones Are Purged

Cassandra writes data into immutable SSTables. Compaction merges SSTables and can drop unneeded data, including **eligible** tombstones. Yet purge safety depends on more than tombstone age.

### Things to Remember

- **`gc_grace_seconds` is a time threshold**, not a timer that deletes files after exactly `G` seconds.
- **SSTable overlap** and other existing data versions can keep tombstones around longer to avoid exposing older values.
- **Compaction strategy** affects when SSTables are evaluated and compaction scope; not all aged tombstones purge in the same cycle.
- **Dense tombstones** raise scan cost, memory/CPU, and read latency, especially on wide partitions and queries crossing deleted ranges.
- Certain versions/configs add extra tombstone-purge controls; verify real behavior and metrics rather than assuming all versions act alike.

| Situation | Guaranteed Immediate Tombstone Purge? | Reason |
| --- | --- | --- |
| TTL just expired | **No** | Expiration does not mean compaction has run |
| `DELETE` just ACKed | **No** | Marker must remain so replicas converge |
| Just passed `gc_grace_seconds` | **No** | Needs compaction and purge safety conditions |
| Repair just succeeded | **No** | Repair and compaction are separate processes |
| Tombstone purge-eligible and suitable compaction runs | **Possible** | Depends on SSTable scope and implementation rules |

### For TTL-Heavy Workloads

If a table holds time-bucketed data where **most rows expire in the same cycle**, a time-based compaction strategy (e.g., TWCS where appropriate) can drop expired SSTables more efficiently. Effectiveness still depends on out-of-order writes, window size, TTLs, late updates, and Cassandra version. **Never set `gc_grace_seconds = 0` solely because TWCS is enabled**.

Repeatedly rewriting old data or landing late writes into past time windows complicates dropping expired SSTables. Design retention and write paths up front instead of relying solely on compaction to fix them.

## 9. TTL and `DELETE` Examples in CQL

Inserting an event with a one-day TTL:

```sql
INSERT INTO telemetry.events_by_device_day
    (tenant_id, device_id, event_day,
     occurred_at, event_id, event_type, payload)
VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL 86400;
```

TTL applies to written non-primary-key values per CQL semantics. `event_day` is a partition key, **not something TTL shifts across partitions**. TTL gives written cells a lifespan, yet **does not make physical deletion instantaneous**.

Deleting a row by **full primary key**:

```sql
DELETE FROM telemetry.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

And deleting a single column:

```sql
DELETE payload FROM telemetry.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

`DELETE payload` emits deletion semantics for the **`payload` cell**; `DELETE FROM` emits deletion markers at the matching row scope. Different marker scopes change how Cassandra scans older values, though both require proper lifecycle management for consistency.

### Reading Remaining TTL

```sql
SELECT event_type, payload,
       TTL(payload) AS payload_ttl,
       WRITETIME(payload) AS payload_write_us
FROM telemetry.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

`TTL(payload)` checks remaining seconds when the cell has TTL. `WRITETIME(payload)` returns the microsecond write timestamp of a **matching live cell**, not a history of purged tombstones. If the value expired/was deleted, results may be `null` or the row may disappear. You cannot claim "no tombstones exist" just because this query found no `payload`.

## 10. Spring Data Cassandra: Delete Operations Do Not Bypass Tombstones

Spring Data provides convenient abstraction layers, yet tombstone mechanics **belong to Cassandra** and do not change across Java APIs.

| Write/Delete Path | Example | Can Generate Tombstones? |
| --- | --- | --- |
| Repository | `repository.deleteById(key)` | **Yes**, per CQL deletion semantics |
| `CassandraTemplate` | `template.delete(entity)` | **Yes**, with matching delete operation |
| `CqlTemplate`/Java Driver | CQL `DELETE` | **Yes** |
| Insert/update with TTL | `INSERT ... USING TTL ...` | Expired cells are handled via expiration/tombstone metadata |
| Update writing `null` to a cell | `UPDATE ... SET column = null` | Typically carries cell-deletion semantics |
| Statement leaving parameter **UNSET** | Skips field in a supported operation | Not equivalent to sending `null` to delete |

### Entity with Composite Key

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
public class EventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private UUID eventId;

    public EventKey() {}
    // In practice add constructor, getters/setters,
    // equals(), and hashCode() for all key properties.
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public DeviceEvent() {}
    // In practice add constructor and getters/setters.
}
```

These classes are illustrative **mapping skeletons**, not standalone runnable source. Because `occurred_at` has type `timestamp`, `Instant` should be normalized to millisecond precision when part of the key. `event_day` must be computed using consistent UTC bucketing rules across writers and readers.

Repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, EventKey> {
}
```

When a service calls:

```java
// key was validated for full tenantId, deviceId, eventDay,
// occurredAt, and eventId; tenant authorization was verified.
repository.deleteById(key);
```

...this API **does not automatically guarantee every replica received the delete**. It issues the deletion via Spring Data's access path and active consistency/options. Tombstone retention, repair, and replica recovery must still be handled at Cassandra operations level.

### `CqlTemplate`: Binding TTL Values Instead of String Concatenation

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public void writeWithTtl(
        CqlTemplate template, String tenantId, String deviceId,
        LocalDate day, Instant occurredAt, UUID eventId,
        String eventType, String payload, int ttlSeconds) {

    if (tenantId == null || tenantId.isBlank()
            || deviceId == null || deviceId.isBlank()
            || day == null || occurredAt == null || eventId == null
            || ttlSeconds < 1 || ttlSeconds > 7 * 86400) {
        throw new IllegalArgumentException("Invalid data or TTL");
    }

    SimpleStatement statement = SimpleStatement.builder(
            "INSERT INTO telemetry.events_by_device_day " +
            "(tenant_id, device_id, event_day, occurred_at, event_id, " +
            " event_type, payload) VALUES (?, ?, ?, ?, ?, ?, ?) " +
            "USING TTL ?")
            .addPositionalValues(
                    tenantId, deviceId, day, occurredAt, eventId,
                    eventType, payload, ttlSeconds)
            .build();

    template.execute(statement);
}
```

This shows **bounding TTL at the service edge** and using bound values. `ttlSeconds` needs a business contract; do not pass `0` arbitrarily expecting "delete record". `CqlTemplate` uses statements/driver but **does not govern repair schedules or purge timing**. Verify keyspace/session configuration and consistency handling separately.

## 11. Warning About `gc_grace_seconds = 0`

Setting:

```sql
-- Illustrates a dangerous setting on a multi-replica table.
-- DO NOT run without dedicated operational review.
ALTER TABLE telemetry.events_by_device_day
WITH gc_grace_seconds = 0;
```

...aggressively shrinks the grace window so tombstones qualify for early cleanup. On **replicated tables where nodes may become unavailable**, this raises zombie risk if tombstones purge before stale replicas holding old data reconcile.

Some specialized workloads and versions may justify ultra-low grace—such as strictly TTL-only data under tight operational/compaction guarantees—yet **that is a provable exception**, not a generic disk-saving tip. Even on TTL-only tables, check late updates, replica outages, compaction strategy, and whether expired data could ever be replayed from old sources.

If your goal is cutting tombstone scans, **find the root cause**: APIs repeatedly doing `DELETE` then `INSERT`, oversized partitions, mixed TTLs, queries reading across deleted row spans, or mismatched compaction strategies. Tweaking grace merely to mask workload flaws can turn a performance problem into **data correctness loss**.

## 12. Monitoring, Investigation, and Response

Monitor **both data health and repair progress**:

| Signal | Operational Meaning |
| --- | --- |
| Time of **last full-scope successful repair** | Evidence replicas/ranges reconciled before grace expired |
| Failed, interrupted, or skipped repair ranges | Can create protection gaps for deletions |
| Node down longer than repair cycle or grace | Needs a recovery playbook, not blindly reopening traffic |
| Pending compactions, disk/IO, SSTable count | Impacts tombstone purge speed and ability |
| Tombstones scanned / warning/abort metrics | Signals queries expending heavy work skipping deletion markers |
| Read p95/p99, timeouts, retries | May climb during heavy tombstone scans or slow replicas |
| TTL/DELETE rate by table/partition | Locates primary sources of tombstones |
| Deleted data reappearing | Correctness incident requiring immediate reconciliation, not just query tuning |

Exact metric names, tools, and check commands vary by Cassandra release/distribution. Use dashboards, `nodetool`, repair orchestration, and logs matching your running version. Never trigger `major compaction` or mass rebuilds during peak hours just to "tidy up" without understanding the cost.

### When Suspecting Zombie Data

1. **Scope** the affected keyspace, table, full primary key, replicas/DCs, and timestamps.
2. **Verify the business source of truth**: was the deletion actually requested and ACKed? Did any replay/backfill rewrite the data?
3. Inspect **repair history and node outage logs**, especially outages longer than grace.
4. Check `gc_grace_seconds` changes, compaction, TTLs, and when nodes rejoined the cluster.
5. **Stop stale data from propagating further** per operational runbooks; never put stale nodes back in the serving path without evaluation.
6. Plan data recovery consistent with timestamps/conflict rules, control replaying deletions, and monitor affected partitions.
7. Post-incident, update **repair schedules, offline-node alerts, and recovery playbooks** to prevent recurrence.

You cannot prove zombie data from a single query returning a previously deleted row: a **valid new writer** may have re-inserted the row, or a replay pipeline may have re-ingested old data. Gather evidence from timelines and write sources.

## 13. Decision Scenarios

### Scenario A: Is Repair Every Seven Days Safe?

A cluster uses `gc_grace_seconds = 10` days; a cron runs repair every seven days. Run 1 succeeds, Run 2 fails silently without alerting, and Run 3 runs on day 14.

**Analysis:** Relying solely on a cron is unsafe. The gap between **full-scope successful repairs** can exceed grace. Alert on failures, track coverage, and build schedule headroom/retries.

### Scenario B: Will Hints Save a Replica Offline for 12 Days?

R3 disconnects for 12 days while `gc_grace_seconds = 10` days. Several mutations occur during this window.

**Analysis:** Never assume hints survive and deliver every deletion. Hints have bounded retention windows and storage caps; follow recovery/rebuild/repair playbooks matching R3's state. Letting R3 serve unconditionally risks zombies.

### Scenario C: One-Day TTL, 10-Day Grace

An event has a one-day TTL. After exactly 24 hours, `SELECT` stops returning it. Can you conclude bytes were physically erased and grace has no effect?

**Analysis:** No. Logical expiration and physical cleanup are separate processes. Compaction and TTL/tombstone metadata still govern data removal.

### Scenario D: Dropping Grace to 0 to Cut Latency

A multi-replica table accumulates many tombstones from frequent status-change API writes. A developer wants `gc_grace_seconds = 0` so queries run "lighter".

**Analysis:** Do not do this. Measure partitions/query paths, DELETE/TTL sources, and compaction behavior, and fix the workload or schema. Zero grace can turn a performance bug into resurrected data during replica outages.

### Scenario E: `QUORUM` for Both DELETE and READ

RF=3; R3 is offline while R1/R2 acknowledge `DELETE` at QUORUM. On day 12, R3 rejoins after tombstones purged on R1/R2. Is there still zombie risk?

**Analysis:** Yes. QUORUM requires only two ACKs, not proof R3 received the delete. Without deletion markers left to beat old data, R3 can contribute to resurrecting the value.

### Scenario F: Repairing Only One Token Range

A repair job reports "success" after repairing only a small subset of token ranges, leaving many other ranges unreconciled past grace.

**Analysis:** Insufficient. Verify **coverage across all protected data**, replicas, and DCs; an exit code 0 alone does not prove every deletion propagated.

## 14. Checklist Before Changing `gc_grace_seconds`

1. **Identify RF and topology:** replica count per partition, DCs, and how the app routes coordinators.
2. **Confirm retention:** TTL, DELETEs, tombstone volume, and business data retention windows.
3. **Measure repair coverage:** success history, max gap, skipped ranges, and node offline durations.
4. **Define margin:** sufficient buffer to detect job failures, retry, and recover replicas before grace expires.
5. **Evaluate compaction strategy:** SSTable overlap, TTL patterns, late writes, disk, and I/O.
6. **Never treat grace as a purge schedule:** compaction may retain markers longer, yet never rely on that luck to delay repairs.
7. **Test fault scenarios:** DELETE with offline replica, repair before/after grace, TTL expiration, and node rejoin in staging.
8. **Review DDL authority:** schema changes must go through approved migrations with rollback/operational plans.
9. **Monitor post-rollout:** repair errors, node outages, tombstone metrics, p95/p99, and signs of reappearing data.
10. **Preserve source of truth:** keep logs or reconciliation sources for recovery cases Cassandra cannot deduce on its own.

## Conclusion

**`gc_grace_seconds`** establishes a grace window so tombstones continue protecting deletions before becoming eligible for purging; **compaction** governs physical data cleanup under SSTable conditions, while **anti-entropy repair** brings replicas that missed deletions back into consistency while deletion markers still exist. If a replica holding stale data returns **after tombstones were purged** elsewhere, deleted data can **reappear**.

In Spring Data Cassandra, `deleteById`, `CassandraTemplate`, and `CqlTemplate` are merely ways to emit mutations; they do not replace replica operations policies. Follow the sequence **query-driven table design → sensible retention/TTL and grace → full-scope, timely repair → node outage and compaction control → tombstone/latency monitoring → recovery testing**. The goal is not merely shrinking disk usage, but ensuring **deleted data never comes back to life** in your distributed system.
