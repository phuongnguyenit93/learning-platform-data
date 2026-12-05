# Collection Size Limits and Update Costs

> **Chapter:** Data Types  
> **Technologies:** Apache Cassandra, CQL, Spring Data Cassandra, and Java Driver.  
> **Focus:** choosing `list`, `set`, and `map` for the right purpose; controlling size and update rates; recognizing tombstone and compaction costs; knowing when to model each element as a separate row.

## 1. Problem Statement: Device State and Event Streams

Suppose an IoT system has two requirements:

- Display a device's state, including 5–20 tags (e.g., `outdoor`, `critical`), a small set of attributes such as `firmware`, `zone`, and `owner`, and the last active timestamp.
- Store tens of thousands of events per day, supporting fetching the 50 most recent events by device/day and paginating through older events.

Both requirements involve "multiple values," yet only the first fits a collection in a single row. The second grows continuously over time and requires its own partition key, ordering, and pagination.

An illustrative status table:

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE TABLE IF NOT EXISTS telemetry.device_snapshot (
    device_id        uuid PRIMARY KEY,
    tags             set<text>,
    labels           map<text, text>,
    recent_event_ids list<uuid>,
    last_seen        timestamp
);
~~~

`SimpleStrategy` with RF=1 is only for single-node learning environments. Multi-node production clusters normally use `NetworkTopologyStrategy` with replication factors aligned to the actual topology.

In this table, `device_id` is the partition key, making single-device state lookups efficient. Collections must be **bounded in element count, value size, and mutation frequency**. Continuously appending events to `recent_event_ids` without a cap turns the collection into an unbounded history store.

**Key takeaway:** collections are useful for a **small, bounded group of data** attached to a parent row, but they do not replace a Cassandra table designed around access patterns.

## 2. What You Will Learn in This Lesson

You will be able to explain:

1. When to choose `set<T>`, `map<K,V>`, `list<T>`, or `frozen<...>`.
2. Why theoretical size limits are not safe thresholds for production data.
3. How partial updates differ from rewriting an entire collection.
4. Why element deletions, TTLs, and collection overwrites generate tombstones that slow down reads.
5. Why `list` is usually unsuitable for storing event logs or acting as a queue.
6. How Spring Data Cassandra maps Java collections and when to use `CqlSession` for targeted mutations.
7. How to design an alternative table with partition keys, clustering columns, and paging.
8. Which metrics to measure before choosing a collection in a production system.

Conclusions must be grounded in **actual workloads, data, and Cassandra/driver versions**, not merely whether a CQL statement executes cleanly on a few sample rows.

## 3. The Three Collection Types and Storage Characteristics

| CQL Type | Characteristics | Suitable Examples | Warning Signs to Avoid |
| --- | --- | --- | --- |
| `set<text>` | Deduplicated values; no business-level ordering | Device tags | Hundreds of thousands of IDs, or needing per-tag creation timestamps |
| `map<text,text>` | Key-based entry lookup within a collection | 10–30 display attributes | Timestamp-based keys or needing to query devices by value |
| `list<uuid>` | Ordered, allows duplicate elements | Very short lists with few writers | Long event logs, queues, multiple concurrent writers appending |
| `frozen<map<...>>` | Entire collection stored/written as one value | Small configurations replaced wholesale | Updating a single key every second in a large map |

**Non-frozen** collections are generally stored as multi-cell structures, allowing Cassandra to update or delete individual entries via supported CQL operations. That convenience does not mean updates are free: repeated changes to the same collection still create mutations, SSTables, tombstones, and read-time reconciliation overhead.

**Frozen** collections are treated as a monolithic value: modifying a single element typically requires rewriting the entire value. `frozen` is useful for small, immutable, or versioned structures; it is not automatically better for large collections.

### Do Not Confuse Uniqueness with Business Correctness

`set` prevents duplicate elements, yet **does not** provide exactly-once semantics for an entire pipeline. `map` keeps one entry per key, yet two writers updating the same key can still overwrite each other. `list` allows duplicates, so retrying an append after a timeout can insert the same ID twice.

## 4. Size Limits: Multiple Thresholds to Consider

Do not judge a "small collection" by element count alone. A map of 10 entries where each value is a 2 MB JSON blob can be heavier than a map of 2,000 entries holding a few bytes each. Likewise, never treat theoretical protocol or cell limits as target capacity: safe operational thresholds are far lower and depend on the workload.

Metrics to profile:

- **Element count:** average, P95, P99, and maximum per device/tenant.
- **Byte size:** key/value bytes, serialized row size, total bytes per partition.
- **Mutation rate:** updates/second; ratio of adds, replacements, and deletes; peak bursts.
- **Retention:** TTL, retention policies, and compaction strategy.
- **Read paths:** do queries always fetch the entire collection or only one entry/field?
- **Concurrency pattern:** how many writers update the same row or key concurrently?
- **Replication/consistency:** write and read overhead across replicas.
- **Query requirements:** do you need filtering, sorting, or pagination per entry?

An illustrative **business budget**—not a Cassandra hard limit:

| Field | Assumed Threshold | Rationale |
| --- | --- | --- |
| `tags` | Max 20 elements, each tag ≤ 64 characters | Small tag catalog |
| `labels` | Max 32 keys; each value ≤ 256 characters | Current metadata, no history |
| `recent_event_ids` | Max 10 IDs, rarely updated | Used as a UI shortcut, not an event store |
| Event history | Tens of thousands/day | Must be stored as rows in time-bucketed partitions |

Even when character count is capped, watch **UTF-8 byte length**: Vietnamese characters and emojis occupy multiple bytes. `maxCount` or `maxValue` limits must be enforced on every ingestion path, not just in REST controllers.

### Rough Size Estimate

A device has 1,000 metadata entries, with average 20-byte keys and 200-byte values:

~~~text
Raw key/value bytes = 1,000 × (20 + 200)
                    = 220,000 bytes ≈ 214.8 KiB
~~~

This excludes cell metadata, tombstones, SSTable overhead, replication, compaction, serialization/network framing, and JVM heap overhead. To validate safety, measure during reads and mixed update/delete workloads on representative data.

## 5. Creating Sample Data

~~~sql
INSERT INTO telemetry.device_snapshot (
    device_id, tags, labels, recent_event_ids, last_seen
) VALUES (
    11111111-1111-4111-8111-111111111111,
    {'outdoor', 'active'},
    {'firmware': '1.2.3', 'zone': 'north'},
    [
      22222222-2222-4222-8222-222222222222,
      33333333-3333-4333-8333-333333333333
    ],
    '2026-11-25T08:00:00Z'
);
~~~

Reading state via the partition key:

~~~sql
SELECT tags, labels, recent_event_ids, last_seen
FROM telemetry.device_snapshot
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

With this query, Cassandra pinpoints the partition. However, "find every device with tag `outdoor`" is a different access pattern. Having a `tags` column does not make Cassandra search cluster-wide efficiently. When genuinely needed, evaluate a tag-keyed read table or an index appropriate to your platform/version and test it on realistic data.

## 6. Partial Updates on `set`

Adding a tag:

~~~sql
UPDATE telemetry.device_snapshot
SET tags = tags + {'maintenance'}
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Removing a tag:

~~~sql
UPDATE telemetry.device_snapshot
SET tags = tags - {'active'}
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

**Benefit:** the operation targets only the relevant element, avoiding loading and rewriting the entire set each time. However:

- Removing elements generates deletion markers (tombstones) that must be reconciled during reads and compaction.
- Repeatedly adding and removing the same tag still writes mutations; a set currently holding only a few items may carry heavy mutation history.
- A set does not preserve display order, insertion timestamps, or "which tag was added first." If per-tag timestamps are needed, model them separately.
- Retrying with the same tag yields deduplicated logical state in the set, yet you still must reason about timestamps, TTLs, contention, and side effects outside Cassandra.
- A "max 20 tags" invariant is not automatically enforced by the database when concurrent writers check the count and insert simultaneously.

A `set` works well for small tag lists, not millions of event IDs.

## 7. Partial Updates on `map` and Lost-Update Bugs

Writing one entry:

~~~sql
UPDATE telemetry.device_snapshot
SET labels['firmware'] = '1.2.4'
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Adding/updating multiple entries:

~~~sql
UPDATE telemetry.device_snapshot
SET labels = labels + {
    'firmware': '1.2.5',
    'owner': 'operations'
}
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Deleting one entry:

~~~sql
DELETE labels['zone']
FROM telemetry.device_snapshot
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

With non-frozen maps, partial updates are valuable when concurrent writers touch different keys. Compare:

~~~text
Initially labels = {firmware: 1.2.3}

Writer A reads the full map, adds owner=ops
Writer B reads the full map, adds zone=south

A saves full map: {firmware:1.2.3, owner:ops}
B saves full map: {firmware:1.2.3, zone:south}
~~~

If B overwrites the whole map after A, the `owner` entry can be lost. Having each writer run CQL targeting **only its own key** avoids clobbering unrelated entries. Still, two writers **modifying `firmware` concurrently** will conflict; partial updates do not turn mutations into transactions or compare-and-swap operations.

A map whose keys are timestamps (e.g., `reading_2026_11_25_08_00`) grows unboundedly in cardinality. That is a clear signal to move the data into a time-series table with a clustering key rather than stretching map limits.

## 8. `list`: Ordered Data, Unsafe Append Under Retries

Appending to the end of a list:

~~~sql
UPDATE telemetry.device_snapshot
SET recent_event_ids = recent_event_ids + [
    44444444-4444-4444-8444-444444444444
]
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Prepending to the front:

~~~sql
UPDATE telemetry.device_snapshot
SET recent_event_ids = [
    55555555-5555-4555-8555-555555555555
] + recent_event_ids
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Removing elements by value:

~~~sql
UPDATE telemetry.device_snapshot
SET recent_event_ids = recent_event_ids - [
    22222222-2222-4222-8222-222222222222
]
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Updating by **index** and deleting list items by value may require reading existing state to locate elements, incurring read-before-write overhead depending on operation type and Cassandra version. Append/prepend also provides no queue semantics such as acknowledgments, offsets, or cross-writer business ordering.

A classic failure mode:

~~~text
1. Client appends event E.
2. Server processes it, but client receives no response before timeout.
3. Client retries the same append statement.
4. List contains [..., E, E].
~~~

`list` permits duplicates. Never mark a list append as an idempotent retry just because the event ID is constant. Furthermore, continuous appending does not prune old entries: a "last 10 events" list can grow to millions of entries without an active trimming mechanism.

**Never use a Cassandra `list` as the backing store for an unbounded event log or message queue.** Use a time-partitioned table or a purpose-built queuing system with proper delivery semantics.

## 9. Frozen vs. Non-Frozen: Choose by Update Pattern

Example table with regular non-frozen collections:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.device_ui_settings (
    device_id uuid PRIMARY KEY,
    tags      set<text>,
    labels    map<text, text>
);
~~~

Example storing versioned configuration replaced wholesale:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.device_config_versions (
    device_id uuid,
    version   int,
    labels    frozen<map<text, text>>,
    PRIMARY KEY ((device_id), version)
);
~~~

| Aspect | Non-frozen | Frozen |
| --- | --- | --- |
| Storage/update unit | Individual cells/elements can be updated separately | Entire collection is a single serialized value |
| Partial updates | Supported via type-specific CQL operations | Typically requires rewriting the entire value |
| Frequent single-key edits | Often advantageous for small collections | Causes write amplification by rewriting the whole blob |
| Immutable versioned config | Possible, though unnecessarily complex | A clean fit for small, immutable snapshots |
| Huge datasets | Still unsuitable | Also unsuitable |

Ordering, element types, nested collections/UDTs, and `frozen` rules must be verified against your **Cassandra version**. Do not assume a non-frozen column can be switched to `frozen` with a simple `ALTER TABLE` without data migration. In many designs, you must create a new column or table and migrate data.

Do not mistake a Java `Map<String,String>` field for proof of whether the underlying column is frozen or non-frozen. Inspect the CQL schema alongside entity annotations and converters.

## 10. The Cost of Replacing an Entire Collection

Both statements update firmware, yet their operational profiles differ.

**Updating only the target key:**

~~~sql
UPDATE telemetry.device_snapshot
SET labels['firmware'] = '1.2.6'
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

**Replacing the entire map:**

~~~sql
UPDATE telemetry.device_snapshot
SET labels = {
    'firmware': '1.2.6',
    'zone': 'north',
    'owner': 'operations'
}
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

Replacing an entire collection can generate a collection-level tombstone/deletion marker for the prior state alongside all new cells; repeated full replacements increase read and compaction overhead. More importantly, two writers submitting different full-map snapshots can overwrite each other's changes.

For tiny, rarely updated configs with a single writer, full replacement can be acceptable. For maps with many keys or concurrent writers, prefer targeted entry mutations or move to a key-value table under an explicit partition key. **Never apply one rule blindly to every workload; measure.**

## 11. Tombstones, TTL, and Compaction

Cassandra uses a log-structured storage engine built on memtables and SSTables. Deleting data does not immediately erase it from disk: Cassandra writes deletion markers (tombstones) to reconcile state across replicas and purges them during compaction once eligibility conditions are met.

Collections can generate tombstones when:

- Deleting entries in a map, set, or list.
- Overwriting or deleting an entire collection.
- Cell or mutation TTLs expire.
- Operations repeatedly overwrite or replace existing elements over many writes.

Example updating a temporary tag with a TTL:

~~~sql
UPDATE telemetry.device_snapshot
USING TTL 3600
SET tags = tags + {'temporary'}
WHERE device_id = 11111111-1111-4111-8111-111111111111;
~~~

With non-frozen collections, the TTL attaches to the updated cells/mutations according to CQL semantics and Cassandra version. Do not infer from this statement that all other tags expire in one hour. Test your exact scenarios, including TTL overrides and entry deletions.

**Why is a map that currently holds only 5 keys still slow to read?** It may have gone through tens of thousands of earlier inserts and deletes. Reads may still need to scan tombstones and older cell versions across SSTables before reconciling the result. Monitor tombstones scanned per read, p95/p99 latency, SSTables per partition, and compaction backlog.

Never set `gc_grace_seconds` aggressively low just to "clear tombstones faster" without accounting for repair schedules, node downtime, and the risk of resurrected deleted data. That is a cluster-level operational decision.

## 12. Mapping Java Collections in Spring Data Cassandra

An entity mapping CQL collections to Java:

**`DeviceSnapshot.java`**

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("device_snapshot")
public class DeviceSnapshot {
    @PrimaryKey("device_id")
    private UUID deviceId;

    @Column("tags")
    private Set<String> tags;

    @Column("labels")
    private Map<String, String> labels;

    @Column("recent_event_ids")
    private List<UUID> recentEventIds;

    @Column("last_seen")
    private Instant lastSeen;

    public DeviceSnapshot() { }

    public UUID getDeviceId() { return deviceId; }
    public void setDeviceId(UUID v) { deviceId = v; }

    public Set<String> getTags() { return tags; }
    public void setTags(Set<String> v) { tags = v; }

    public Map<String, String> getLabels() { return labels; }
    public void setLabels(Map<String, String> v) { labels = v; }

    public List<UUID> getRecentEventIds() { return recentEventIds; }
    public void setRecentEventIds(List<UUID> v) { recentEventIds = v; }

    public Instant getLastSeen() { return lastSeen; }
    public void setLastSeen(Instant v) { lastSeen = v; }
}
~~~

Repository:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DeviceSnapshotRepository
        extends CassandraRepository<DeviceSnapshot, UUID> {
}
~~~

Standard correspondence:

| Java | CQL |
| --- | --- |
| `Set<String>` | `set<text>` |
| `Map<String,String>` | `map<text,text>` |
| `List<UUID>` | `list<uuid>` |
| `Instant` | `timestamp` |
| `UUID` primary key | `uuid` partition key |

Mapping can be altered by custom converters, naming strategies, or other annotations; inspect the actual schema rather than guessing from Java types. Note that `@Table("device_snapshot")` resolves the table in the session's configured keyspace. Spring Boot can set `spring.cassandra.keyspace-name: telemetry` when migrations have created that keyspace and table.

### Beware of Read–Modify–Save

~~~java
DeviceSnapshot snapshot = repository.findById(deviceId).orElseThrow();
snapshot.getLabels().put("firmware", "1.2.4");
repository.save(snapshot);
~~~

This is a read-entity, mutate, and save cycle. Never assume `repository.save` automatically optimizes this into a single-entry partial update. Depending on mapping and generated statements, it may rewrite entire columns/collections and overwrite changes from concurrent writers. When changing a single key, use targeted CQL or a verified template/update API.

## 13. Updating a Single Entry with the Java Driver

The Spring Boot starter for Spring Data Cassandra exposes the Java Driver in its dependency graph. When targeted CQL mutations are needed, create a service using `CqlSession`:

~~~java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Service;

@Service
public class DeviceLabelService {
    private final CqlSession session;
    private final PreparedStatement changeFirmware;

    public DeviceLabelService(CqlSession session) {
        this.session = session;
        this.changeFirmware = session.prepare(
            "UPDATE telemetry.device_snapshot "
          + "SET labels[?] = ? WHERE device_id = ?");
    }

    public void setFirmware(UUID deviceId, String version) {
        if (deviceId == null || version == null || version.isBlank()
                || version.length() > 128) {
            throw new IllegalArgumentException("Invalid firmware data");
        }
        session.execute(changeFirmware.bind("firmware", version, deviceId));
    }
}
~~~

This updates `labels['firmware']` directly without downloading and rewriting the full map. A prepared statement avoids concatenating user input into CQL while keeping bound parameter types explicit.

Adding a tag to a set using a prepared statement:

~~~java
import java.util.Set;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class DeviceTagWriter {
    private final CqlSession session;
    private final PreparedStatement addTag;

    public DeviceTagWriter(CqlSession session) {
        this.session = session;
        this.addTag = session.prepare(
            "UPDATE telemetry.device_snapshot "
          + "SET tags = tags + ? WHERE device_id = ?");
    }

    public void add(UUID deviceId, String tag) {
        if (deviceId == null || tag == null || tag.isBlank()
                || tag.length() > 64) {
            throw new IllegalArgumentException("Invalid tag data");
        }
        BoundStatement statement = addTag.bind()
            .setSet(0, Set.of(tag), String.class)
            .setUuid(1, deviceId);
        session.execute(statement);
    }
}
~~~

**Important:** capping tag counts via a "read size then add" check does not preserve invariants under concurrent writes. If `maxCount` is a strict invariant, add a synchronization strategy or redesign the data model. In multi-tenant systems, verify `deviceId` ownership before writing.

Reading a row via `CassandraTemplate`:

~~~java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public class DeviceSnapshotLookup {
    private final CassandraTemplate template;

    public DeviceSnapshotLookup(CassandraTemplate template) {
        this.template = template;
    }

    public Optional<DeviceSnapshot> find(UUID deviceId) {
        Query q = Query.query(
            Criteria.where("device_id").is(deviceId));
        return Optional.ofNullable(
            template.selectOne(q, DeviceSnapshot.class));
    }
}
~~~

Repositories, `CassandraTemplate`, and `CqlSession` all obey the same partitioning model; switching APIs never makes a query missing its partition key fast.

## 14. Moving Event History Out of a `list` into a Separate Table

Instead of an unbounded list:

~~~text
device_snapshot:
  device_id = D
  recent_event_ids = [E1, E2, ... E2000000]
~~~

Design the table around the query "events for a device on a UTC day, newest first":

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.events_by_device_day (
    device_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY ((device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
~~~

Reading the timeline:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM telemetry.events_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

Benefits:

- `(device_id, event_day)` routes queries and bounds partition size via bucketing.
- `event_time DESC` gives "newest first" **within a partition**; `event_id` disambiguates events sharing a timestamp.
- Rows can be paginated using the driver's paging state, or Spring Data Cassandra `Slice` with `CassandraPageRequest`.
- When retries preserve the stable key `(deviceId, day, eventTime, eventId)`, rewrites typically update the same row. Normalize `Instant` to Cassandra's millisecond resolution.
- Retention can be managed via TTLs and appropriate compaction policies while monitoring tombstones.
- Reading across multiple days spans multiple buckets: the application must merge results rather than relying on a global cross-partition `ORDER BY`.

Cassandra paging state paginates **CQL result rows**, not entries inside a giant collection. Increasing or adjusting page size cannot fix the wrong data model.

A high-volume device can still produce oversized daily partitions; in that case, measure real data and consider hourly buckets or an appropriate sharding strategy.

## 15. Large Metadata Maps May Also Need Their Own Table

If metadata ceases to be a small set of attributes and grows to thousands of dynamic keys updated independently, choose:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry.device_attributes (
    device_id   uuid,
    attr_key    text,
    attr_value  text,
    updated_at  timestamp,
    PRIMARY KEY ((device_id), attr_key)
);
~~~

Looking up one attribute:

~~~sql
SELECT attr_value, updated_at
FROM telemetry.device_attributes
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND attr_key = 'firmware';
~~~

This structure supports querying attributes **for a single device** via the clustering key. It does not solve "all devices running firmware X": that query requires a new access pattern and table/index.

If a single device accumulates an enormous number of attributes, partitioning solely by `device_id` can also become too large. Splitting a collection into a table is the first step; you must still evaluate cardinality, bucketing, and partition size.

## 16. Consistency, Concurrency, and Retry Costs

Suppose Cassandra uses RF=3 in a local datacenter and the service writes with `LOCAL_QUORUM`. Two replicas acknowledging a mutation satisfy quorum, yet:

- Quorum does not create a transaction spanning two repository calls or multiple partitions.
- Two writers updating the **same map key** race under last-write-wins timestamp/mutation resolution.
- A client timeout does not prove the mutation failed; the write may have succeeded even though the reply never arrived in time.
- Retrying a `list append` risks creating duplicate elements.
- Partial updates do not enforce "max 20 tags" invariants under concurrent writers.
- LWT/conditional updates have their own semantics and latency overhead, so use them only when conditional constraints are truly required, and verify compatibility for your write path and version.

Risk illustration:

~~~text
Client appends E → timeout → retries appending E
Result may be [E, E].

Client writes event with stable key (D, day, time, E) → timeout → retries
Result is usually still a single row with the same key.
~~~

Design idempotency at the event-generation layer rather than relying on collection types.

## 17. Enforcing Size Controls in APIs and Background Jobs

An explicit contract can be documented as rules:

~~~text
device_snapshot.tags
  maxCount = 20
  maxTagBytes = 128
  allowed = normalized tags

device_snapshot.labels
  maxCount = 32
  maxKeyBytes = 128
  maxValueBytes = 512

device_snapshot.recent_event_ids
  maxCount = 10
  purpose = UI shortcut, not the source of truth for events

event history
  table = events_by_device_day
  retention = separate business policy
~~~

Every write path must enforce the contract: APIs, batch imports, workers, admin tools, and replay pipelines. If the REST API rejects a 21st tag while an internal job inserts thousands, the contract breaks down.

Beyond cardinality, evaluate **mutation churn**. A set staying at 10 elements that undergoes 1,000 add/delete cycles per minute generates heavy tombstones and I/O. A 20-key map edited once a month rarely causes trouble.

Set thresholds based on **end-to-end cost** (latency, disk, compaction, replication), not merely the collection's instantaneous size.

## 18. Benchmarking: What to Measure Before Finalizing Design

Generate test data on a cluster and version matching production:

- Cardinality distribution: 1, 10, 100, 1,000 entries, including large values.
- Read load tests: fetching the whole collection vs. scalar columns only.
- Write load tests: single-entry add/update/delete, full-collection replacement, multiple concurrent writers.
- List append with simulated retries to test for duplicates.
- TTL expiration and add/delete churn cycles to observe tombstones.
- Measure during active compaction with real replication and consistency settings.

| Measurement Group | Metrics | Purpose |
| --- | --- | --- |
| Read | p50/p95/p99 latency, timeouts, bytes returned | Does reading the collection inflate tail latency? |
| Write | p95/p99 latency, timeouts, pending/dropped mutations | Do mutations create hotspots under concurrent writers? |
| Storage | bytes/row, bytes/partition, SSTable count | Does it exceed practical size bounds? |
| Tombstone | Tombstones scanned, delete/TTL expiration rates | Is deleted data causing read amplification? |
| Cluster | CPU, disk I/O, compaction backlog, GC | Is cost shifting into background cluster overhead? |
| Application | Response payload size, retry rate, duplicate events | Are business bugs occurring despite successful CQL? |

Run A/B tests comparing single-key map updates against full-map read–modify–save. Compare not only latency but also lost updates under concurrent writers. If collections can grow unboundedly, benchmark the separate-table model alongside them.

Never declare an "absolute safe collection threshold" without measurement; actual data, topology, Cassandra version, and access patterns decide.

## 19. Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| `list<uuid>` storing all events | Unbounded collection growth, duplicate appends on retry | Timeline table keyed by device/day |
| `map` keyed by timestamp | Continuously growing cardinality | Time-series table with time clustering |
| Rewriting entire map when editing one key | Write amplification, lost updates | Partial map mutation |
| Frequent set adds and deletes | Tombstones and compaction backlog | Reduce churn or change data model |
| Large `frozen<map>` with frequent single-key edits | Forces rewriting the whole collection | Small non-frozen collection or key-value table |
| Map is currently small yet slow to read | Past deletes/overwrites left tombstones | Measure tombstones scanned and compaction |
| Scanning snapshots to find all devices with a tag | Query lacks partition key | Tag-keyed read table or verified index |
| Assuming page size 50 splits a map into 50-entry pages | Driver paginates by row | Model entries as individual rows |
| Capping collection size only in the controller | Workers/imports still write unboundedly | Enforce contract across every write path |
| Raising timeouts to rescue oversized rows | Masks the root cause | Shrink collections and redesign queries/schema |

## 20. Practice Exercises

### Exercise A — Choosing Structures

A device has 12 tags, 15 attributes, and 30,000 events/day. Choose the appropriate structure for each and explain why.

**Hint:** `set` for small tags; `map` for small metadata; UTC-bucketed event table. Never store events in a long `list`.

### Exercise B — Estimating Size

A map has 2,000 entries averaging 24-byte keys and 120-byte values. What is the raw key/value byte size, and what overhead is missing?

**Hint:** `2,000 × (24 + 120) = 288,000 bytes` (about 281.25 KiB), excluding cell metadata, replication, compaction, tombstones, serialization/network framing, and stale cell versions in SSTables.

### Exercise C — Retries and `list`

A client appends event E, hits a timeout, and resends E. Why can the list end up containing E twice? Write a solution using an event table with a stable primary key.

**Hint:** `list` allows duplicates and append is not idempotent. A `((device_id, event_day), event_time, event_id)` table reuses the same primary key on replay, avoiding duplicate rows.

### Exercise D — Frozen vs. Non-Frozen?

Compare an 8-entry config replaced monthly against a 10,000-entry map updating 100 keys/minute. Choose a strategy for each.

**Hint:** `frozen` fits small value objects replaced wholesale; a large map with high key churn should avoid `frozen` and consider a separate table instead.

### Exercise E — Tombstones

A set currently has 5 tags but underwent 100,000 add/delete operations. Explain why reads may still be slow and list the metrics to collect.

**Hint:** Tombstones and older versions can remain across SSTables until compaction can purge them; monitor tombstones scanned, SSTables per partition, compaction backlog, and p99 latency.

### Exercise F — Querying by Tag

Product wants "100 devices tagged `maintenance` at branch S." Why is having `tags set<text>` in `device_snapshot` insufficient?

**Hint:** Querying by site/tag is a different access pattern from querying by device ID. You may need a read table keyed by `(tenant_id, site_id, tag)` clustered by `device_id`; evaluate partition size, sync when tags are added/removed, and access permissions.

### Exercise G — Concurrency

Two writers both read a map at time T and modify two different keys. Write the CQL partial updates and analyze when LWT/conditional logic is still required.

**Hint:** `SET labels['firmware'] = ...` and `SET labels['zone'] = ...` avoid overwriting the whole map, but if both modify the same key or enforce cross-key invariants, a dedicated conflict-resolution mechanism is required.

**Passing criteria:** accurately distinguish `list`/`set`/`map` and `frozen` characteristics; identify cardinality/byte limits; explain partial updates, tombstones, TTLs, and retries; map Java collections properly; convert a large event list into a table with appropriate partition keys, clustering, and paging.

## 21. Pre-Collection Checklist

- [ ] Element count has a **business cap** enforced across every write path?
- [ ] Key/value sizes are measured in **bytes** and tested with large elements?
- [ ] Does the data grow over time? Should it live in a bucketed/partitioned table?
- [ ] Do you need search, filtering, sorting, or pagination **per element** rather than reading the whole collection?
- [ ] Do `list`/`set`/`map` and `frozen`/non-frozen match the mutation pattern?
- [ ] Could a single-entry edit accidentally trigger saving the entire collection?
- [ ] Are idempotency rules defined for retries, timeouts, and concurrent updates?
- [ ] Are TTL, tombstones, compaction, and repair accounted for in operational plans?
- [ ] Do you have p95/p99, partition size, and tombstones scanned measurements from realistic workloads?
- [ ] Do you have a migration path to a separate table if cardinality or access patterns change?

## References

- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/cql_singlefile.html): collection types, `frozen`, `UPDATE`, `DELETE`, and TTL.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): partition keys and query-driven table design.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): mapping collections and Java types.
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): queries and mutations with Spring Data.
- [Spring Data Cassandra — Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): key-based and query-method repositories.
- [Java Driver 4 — Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/): prepared statements, bind values, and retries/timeouts.
