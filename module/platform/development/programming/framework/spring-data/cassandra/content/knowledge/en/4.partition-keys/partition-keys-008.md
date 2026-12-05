# Adding shards to the key and the cost of reading multiple partitions

In **Spring Data Cassandra**, primary key design determines how the application distributes data, reads records, and absorbs load on Apache Cassandra. When one partition receives too many rows or too many operations in a short period, a commonly considered solution is **adding a shard to the partition key** to split the write stream across multiple partitions. In return, a query that previously read one partition may have to read **all shards**, merge, and sort results in the application.

This is a lesson in the **Keys and Partitioning** chapter. It focuses on deciding *when sharding is needed, how to choose a shard, and what the write benefits and read costs are*, then expresses the design in CQL, entity mapping, and repositories in Spring Data Cassandra. Concerns such as consistency, paging, and scalability must be evaluated alongside table design; they cannot be solved merely by switching from `Repository` to `CassandraTemplate` or `CqlTemplate`.

## 1. Recap: partition key vs. clustering column

Consider a table storing the newest events for a tenant within an hour:

```sql
CREATE TABLE events_by_tenant_hour (
    tenant_id   text,
    bucket_hour text,
    occurred_at timestamp,
    event_id    text,
    event_type  text,
    payload     text,
    PRIMARY KEY ((tenant_id, bucket_hour), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

- **Partition key** is `(tenant_id, bucket_hour)`. Cassandra hashes the entire partition key to determine the token and where the corresponding replicas reside. For each tenant and hour, records belong to the same logical partition.
- **Clustering columns** are `occurred_at` and `event_id`. They define row order *inside* the partition, while also allowing multiple records at the same timestamp to keep distinct row keys.
- **Primary key** consists of the partition key and clustering columns. Changing clustering columns can alter ordered result retrieval; changing the partition key also changes how data distributes across the cluster and how queries must route.

The query below supplies the full partition key, so the read path has a clear scope:

```sql
SELECT * FROM events_by_tenant_hour
WHERE tenant_id = ? AND bucket_hour = ?
LIMIT 20;
```

For tenants with moderate traffic, this table can handle both writes and the latest-events list. However, if one tenant generates massive event volume, all events in the same hour converge on one partition; the replicas owning that partition must absorb heavy write and read load. That is a form of **hot partition**.

## 2. When is adding a shard needed?

**A shard here is an application-computed value** placed into the partition key to create extra logical partitions. It is not a physical shard managed automatically by Cassandra, nor is it synonymous with a Cassandra token.

Several symptoms worth evaluating:

| Symptom | What to inspect | How does a shard help? |
| --- | --- | --- |
| One tenant writes far more than others | Write rate per partition, largest-tenant distribution | Splits writes of a hot key across multiple partitions |
| Large partition due to long retention | Row count, partition size, TTL, and time bucket | Reduces rows/bytes per partition if uniformly distributed |
| Latency rises on very hot partitions | Latency by access pattern, replica load, queues, and compaction | Spreads load, though must be benchmarked on cluster |
| An API already reads multiple days/hours | Number of buckets read per request | Adding shards can **worsen fan-out** |
| High write rate, yet events are looked up by ID | Are bucket and shard known on readback? | Only effective if the system can route to the exact partition |

There is no single optimal shard count for every system. If the real cause of slowness is oversized payloads, queries missing the partition key, excessive retries, or cluster-wide capacity exhaustion, adding shards may not help and can even increase read operations.

## 3. Adding a shard to the partition key

From the initial table, add `shard_id` to the **partition key group**:

```sql
CREATE TABLE events_by_tenant_hour_shard (
    tenant_id   text,
    bucket_hour text,
    shard_id    int,
    occurred_at timestamp,
    event_id    text,
    event_type  text,
    payload     text,
    PRIMARY KEY (
        (tenant_id, bucket_hour, shard_id),
        occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

With `shard_id` in `0..15`, one tenant in one hour can use **16 partitions** instead of one. `occurred_at` and `event_id` still sort *only inside each shard*.

```mermaid
flowchart TB
    W["Write event for tenant A in hour H"] --> H["shard = hash(eventId) mod 16"]
    H --> P0["(A, H, 0)"]
    H --> P1["(A, H, 1)"]
    H --> PX["..."]
    H --> P15["(A, H, 15)"]
    P0 --> DB[("Apache Cassandra")]
    P1 --> DB
    PX --> DB
    P15 --> DB
    Q["Read 20 newest events of A in H"] --> F["Read shards 0..15"]
    F --> P0
    F --> P1
    F --> PX
    F --> P15
    F --> M["Merge by occurred_at + event_id"]
    M --> OUT["Return up to 20 events"]
```

In the diagram, `hash(eventId) mod 16` is **application-side logical routing**. After the application selects `shard_id`, Cassandra still applies the cluster's partitioner to the **composite partition key** `(tenant_id, bucket_hour, shard_id)` for replica placement. The two hashes serve two different purposes.

### 3.1. Write routing must be deterministic

For every event, the same ID and the same shard configuration must produce the same `shard_id`. A simple illustrative implementation when IDs are random version-4 UUIDs:

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.UUID;

public final class EventPartitioning {
    private static final DateTimeFormatter HOUR_FORMAT =
            DateTimeFormatter.ofPattern("uuuuMMddHH")
                    .withZone(ZoneOffset.UTC);

    private EventPartitioning() {}

    public static String hourBucket(Instant occurredAt) {
        return HOUR_FORMAT.format(occurredAt);
    }

    public static int shardFor(UUID eventId, int shardCount) {
        if (shardCount <= 0) {
            throw new IllegalArgumentException("shardCount must be > 0");
        }
        return Math.floorMod(eventId.hashCode(), shardCount);
    }
}
```

Example writing an event:

```java
UUID eventId = UUID.randomUUID();
Instant occurredAt = Instant.now();
String bucketHour = EventPartitioning.hourBucket(occurredAt);
int shardId = EventPartitioning.shardFor(eventId, 16);

// Persist tenantId, bucketHour, shardId, occurredAt,
// eventId.toString(), eventType, and payload into the table.
```

`UUID.hashCode()` is deterministic for the same UUID. This example assumes IDs are well-distributed v4 UUIDs; if IDs come from patterned sources or mixed formats, use a **stable, well-distributed hash function** and measure actual event distribution across shards. Do not use `hash(tenantId)` if the goal is splitting load for *one hot tenant*: the same tenant would always map to the same shard.

Generate `eventId`, `occurredAt`, and `shardId` **once per event**, then reuse them on retries to avoid creating unwanted duplicate rows. With CQL schemas using `timestamp`, the system must also standardize millisecond precision when building keys/cursors.

### 3.2. Shard by ID, user, or time?

| Shard strategy | Advantage | Trade-off |
| --- | --- | --- |
| `hash(eventId) mod S` | Well-distributed event IDs typically spread evenly | Listing events by tenant/hour must read S partitions |
| `hash(actorId) mod S` | Queries for one actor can find the shard fast | A hyperactive actor can create a hot shard; uneven across actors |
| Random shard | Can spread write load | Reading back a specific row requires storing or knowing the chosen shard; retries must stay stable |
| Hourly/daily bucket, no shard | Simple; reads a bounded set of buckets | Insufficient if traffic within a single bucket remains too high |
| Time bucket **and** ID-based shard | Caps growth over time and spreads load within a bucket | Querying across B buckets may touch `B × S` partitions |

Do not treat sharding as mandatory. Prefer adjusting the **time bucket** first if the main issue is oversized partitions from long retention and reads only need a narrow time window. Add shards when **a single bucket still runs hot**, while accepting higher read costs.

## 4. The cost of reading multiple partitions: fan-out

Without shards, the query "20 newest events for tenant A in hour H" hits a single partition:

```sql
SELECT * FROM events_by_tenant_hour
WHERE tenant_id = ? AND bucket_hour = ?
LIMIT 20;
```

Once `shard_id` becomes part of the partition key, a query without a shard is no longer a valid single-partition read in this design. The application must specify the shards to read, for example:

```sql
-- Loop over shard_id = 0, 1, ... 15; pass the full key for each statement.
SELECT tenant_id, bucket_hour, shard_id,
       occurred_at, event_id, event_type, payload
FROM events_by_tenant_hour_shard
WHERE tenant_id = ?
  AND bucket_hour = ?
  AND shard_id = ?
LIMIT 20;
```

Then the application **merges** the sorted lists to take the global top 20 events. Because each shard has its own clustering order, you cannot simply take shard `0`'s results or concatenate arrays in shard order. Ordering inside one partition **does not equal** ordering across all S partitions.

### 4.1. Estimating fan-out

Let:

- `S`: number of shards per bucket.
- `B`: number of time buckets to query.
- `K`: number of results to return to the client.
- `N`: number of partitions read.

In a model where each bucket has S shards:

\[
N = B \times S
\]

To compute an exact **top K** over a stable dataset, each partition can return at most K rows before merging; hence:

\[
\text{Rows the application may receive} \le B \times S \times K
\]

This is an **upper bound**; not every query has K rows in every shard. The reasoning is: a record ranked outside a shard's own top K cannot belong to the global top K, because at least K records in that same shard already precede it. Therefore, fetching up to K candidates from each shard and merging suffices to find the top K, provided all queries share the exact global sort criteria and every partition succeeds. Under concurrent writes, this does not constitute a cross-partition snapshot.

Examples:

| Requirement | Buckets `B` | Shards `S` | Top `K` | Partitions read | Max candidates |
| --- | ---: | ---: | ---: | ---: | ---: |
| 20 newest events in 1 hour, unsharded | 1 | 1 | 20 | 1 | 20 |
| 20 newest events in 1 hour, 16 shards | 1 | 16 | 20 | 16 | 320 |
| 20 newest events in 24 hours, 16 shards/hour | 24 | 16 | 20 | 384 | 7,680 |

The last case is striking: an API returning only **20 records** could theoretically read up to **384 partitions and 7,680 candidates** before picking the results. That is the trade-off when designing primarily to spread write load.

### 4.2. Costs hidden from the API output

1. **Request count and round trips:** each partition must be routed, executed, and returned; one business request can generate many CQL requests.
2. **Tail latency:** when data from all shards is required, the slowest shard can dominate response time. Parallel execution helps compared to sequential calls, yet does not eliminate fan-out risk.
3. **Client/cluster load:** in-flight statements, connections, memory buffering candidates, network traffic, and merge CPU all increase.
4. **Retries and partial failures:** if one shard times out, the top-K list may miss leading entries. You need bounded retry policies and a clear contract to either flag partial results or fail the entire request.
5. **Complex pagination:** resuming from the exact position across multiple shards requires per-shard cursors or a composite cursor mechanism.
6. **Tenant authorization:** the service must bind `tenant_id` from authenticated context and cap the number of shards/buckets a client can request.

Never assume more shards is always better. The write-load reduction per partition yields diminishing returns while read cost generally scales with the number of partitions touched.

## 5. Size and throughput estimation example

Suppose a large tenant generates **160 events/second**, averaging **1 KiB raw payload/event**, and the application provides a latest-events view:

| Design | Events/partition in the chosen window | Estimated raw data/partition | Average write rate/partition |
| --- | ---: | ---: | ---: |
| 1 partition/tenant/day | 13,824,000/day | ~13.2 GiB | 160 events/sec |
| 1 partition/tenant/hour | 576,000/hour | ~562.5 MiB | 160 events/sec |
| 16 shards/tenant/hour | ~36,000/hour/shard | ~35.2 MiB | ~10 events/sec |

These numbers merely illustrate uniform division under steady load, **excluding overhead, indexes, compression, replicas, tombstones, or peak bursts**. Cassandra has no single "safe" partition size threshold for all workloads; load-test against a representative schema and cluster.

Initial estimation formulas:

\[
\text{Rows/shard/bucket} \approx
\frac{\text{Events/second} \times \text{Seconds/bucket}}{S}
\]

\[
\text{Writes/second/shard} \approx
\frac{\text{Writes/second of hot key}}{S}
\]

If a partition must stay below a load or size budget determined by testing, pick S to satisfy **both constraints**, then re-check the total fan-out of hot queries. The division above does not guarantee perfectly balanced shard ratios; measure real distribution and per-read-path p95/p99.

## 6. Mapping in Spring Data Cassandra

Keeping the CQL structure from section 3, use `@PrimaryKeyClass` to map the entire composite key. The first three columns belong to the **partition key** and the last two belong to the **clustering key**:

```java
import java.io.Serializable;
import java.time.Instant;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "bucket_hour", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String bucketHour;

    @PrimaryKeyColumn(name = "shard_id", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private int shardId;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private String eventId;

    public EventKey() {}

    // Complete constructors, getters/setters, equals(), and hashCode().
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_tenant_hour_shard")
public class EventRecord {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public EventRecord() {}

    // Complete constructors and getters/setters, including getKey().
}
```

These snippets are mapping skeletons; complete the noted methods before compiling. `EventKey` must implement value-based `equals()` and `hashCode()` as the entity key. Both `occurred_at` and `event_id` share descending order; `event_id` is stored as a lowercase canonical UUID string to ensure consistent tie-breaking when multiple events share the same millisecond.

### 6.1. Repository requires callers to supply the shard

```java
import java.util.List;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface EventRepository
        extends CassandraRepository<EventRecord, EventKey> {

    @Query("SELECT * FROM events_by_tenant_hour_shard " +
           "WHERE tenant_id = ?0 AND bucket_hour = ?1 " +
           "AND shard_id = ?2 LIMIT ?3")
    List<EventRecord> findRecentInShard(
            String tenantId, String bucketHour,
            int shardId, int limit);
}
```

The method takes all of `tenantId`, `bucketHour`, and `shardId`—the full partition key. Spring Data maps returned rows into `EventRecord`; it **does not automatically query remaining shards** when the service needs tenant-wide results. Nor should you define a `findByTenantIdAndBucketHour(...)` method assuming omitting `shardId` still reads one partition efficiently.

### 6.2. Service fan-out and top-K selection

A simple illustrative implementation:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public class EventFeedService {
    private final EventRepository repository;

    public EventFeedService(EventRepository repository) {
        this.repository = repository;
    }

    public List<EventRecord> latestInHour(
            String tenantId, String bucketHour,
            int shardCount, int limit) {

        if (shardCount < 1 || shardCount > 128
                || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid read configuration");
        }

        List<EventRecord> candidates = new ArrayList<>();

        for (int shard = 0; shard < shardCount; shard++) {
            candidates.addAll(repository.findRecentInShard(
                    tenantId, bucketHour, shard, limit));
        }

        candidates.sort(Comparator
                .comparing((EventRecord e) ->
                        e.getKey().getOccurredAt())
                .thenComparing(e ->
                        e.getKey().getEventId())
                .reversed());

        return List.copyOf(candidates.subList(
                0, Math.min(limit, candidates.size())));
    }
}
```

This example only shows the **query each shard → gather candidates → sort → slice top K** logic. It assumes `occurred_at` maintains consistent millisecond precision across writes/reads and `event_id` is a normalized UUID string, so Java ordering matches the two CQL clustering columns.

The implementation above queries shards **sequentially**, suitable for explaining the algorithm rather than large production fan-out. For production, you need to:

- Bound concurrency and use controlled async/reactive driver calls rather than firing unbounded parallel requests.
- Consider a **k-way merge** over already-sorted streams to cut work and memory compared to collecting and sorting all `S × K` candidates.
- Configure proper timeouts/retries and decide explicitly whether a failed shard fails the API or returns a flagged incomplete result.
- Read `shardCount` from trusted configuration **for that specific bucket**, never blindly from client input; cap `limit` and queried bucket count.
- Verify performance under realistic data and load; many shards can rapidly escalate network/CPU costs.

`CassandraTemplate` can run these per-partition reads via `Query`/`Criteria`, while `CqlTemplate` or `CqlSession` fits when fine-grained control over statements, page size, or driver options is needed. **Switching API layers does not remove fan-out cost**, because every layer still reads the same partitions.

## 7. Paging across multiple shards: an often-overlooked challenge

For a single partition, Cassandra supports **paging state** to resume reading; there is no arbitrary `OFFSET N` as in traditional SQL. When results span multiple shards, pagination must also preserve **global** ordering.

Suppose page one contains 20 events. To return page two accurately:

1. Know the last sort key of page one, such as `(occurred_at, event_id)`, or store each shard's consumed position.
2. Resume reading from the proper position across **all shards** that could still hold newer results.
3. Merge using the shared comparator and return the next 20 records.
4. Bind the cursor to the tenant, bucket, shard config version, filters, and caller permissions.

A composite cursor can encapsulate **per-shard continuation state**, but never confuse one Cassandra paging state with the state of an entire cross-shard query. When paginating by time key, use a **stable tie-breaker**: tracking only `occurred_at` skips or duplicates events when multiple records share the same millisecond. With `(occurred_at, event_id)` clustering, retain both key components and apply continuation predicates matching the chosen CQL order.

Additional notes:

- There is no atomic cross-partition snapshot: new events arriving between pages can shift the result set. Agree on whether UX expects a **live-updating feed** or **results anchored to a point in time**.
- If point-in-time consistency is desired, you can anchor the upper time bound from page one; this mitigates but does not eliminate all concurrency and clock-skew issues.
- `LIMIT K` caps rows returned by a single CQL query; the driver's `page size` tunes network fetch chunks. Neither replaces a global pagination algorithm.
- With large `B × S`, supporting "jump to page 1000" is usually an expensive API contract; revisit the UX or data model.

## 8. Consistency and failures during fan-out reads

Each single-partition query uses the statement/driver **consistency level**, such as `LOCAL_ONE` or `LOCAL_QUORUM` per configuration. For example, choosing `LOCAL_QUORUM` may require more replicas in the local datacenter to respond than `LOCAL_ONE`. The right choice depends on replication factor, topology, SLA, and read-after-write requirements.

However, **per-query consistency does not create a consistent cross-shard snapshot**. If events are continuously written, different shards may be read at slightly different instants. Consequently:

- The returned top K can reflect slightly staggered read times, especially with wide fan-out and retries.
- If one shard fails while others succeed, you cannot assume the top-K set is complete.
- When writing data to multiple tables for different access patterns, you need idempotency, partial-write handling, and reconciliation; batches are not arbitrary ACID transactions across all tables.

Therefore, choosing consistency and failure handling is part of the **query contract**, not an afterthought once repositories are written.

## 9. Changing shard count: risk of misrouting old data

Suppose day one uses `S = 8`, and later increases to `S = 16`. The formula:

```text
shard = hash(eventId) mod S
```

produces **different** outcomes for the same `eventId` when S changes. If new code uses S=16 to look up an old event written under S=8, it can target the wrong partition. Meanwhile, a history feed reading all 16 shards might still stumble upon some old records in overlapping shard names 0–7, yet that cannot be relied upon as a controlled ID-based read/write routing strategy.

Clearer management strategies:

| Strategy | Implementation | What must be managed |
| --- | --- | --- |
| Fix S per bucket | E.g. `bucket_hour=2026112509` always uses 8 shards; new buckets use 16 | Historical S config per bucket, applied consistently by writers and readers |
| Put routing version in partition key | E.g. add `shard_epoch` or namespace versions separately | Reading time spans across epochs requires querying each version's partitions |
| Store partition address by ID | Lookup table `eventId → bucket, shard, version` | Extra table writes/reads, eventual consistency, and retries |
| Controlled data migration | Repartition/backfill data into new keys | Migration cost, dual-write/dual-read phase, and completion verification |

For time-series data, it is usually easiest to **pin S per bucket**, change S only on future buckets, and persist config across deployments. If multiple writer versions run concurrently, prevent them from choosing different S values for the same bucket.

## 10. When should you change the read model instead of adding shards?

If an API for "20 newest events in 30 days" is called frequently, a `tenant × hour × shard` design could touch thousands of partitions. Re-evaluate the **access pattern**:

- **Create a dedicated read-feed table:** maintain a bounded recent-events list or one bucketed on a wider window, accepting write-sync cost and monitoring feed hotness.
- **Limit the default time span:** default the UI to an hour/day and require explicit user action to expand.
- **Read newest buckets first:** for time-series top K, read buckets chronologically and stop early once proven no older record can beat the current top K; never stop just because a few shards gave K items without checking remaining shards in the same bucket.
- **Move heavy queries async:** large exports or reports belong in background jobs rather than scanning hundreds of partitions in one synchronous HTTP request.
- **Shard by a different access dimension:** if screens mainly query by `actorId`, a table keyed by `(tenant_id, actor_id, bucket)` may make more sense than event-ID sharding, provided actors themselves do not run hot.

Each option shifts the balance between **write amplification** (how many tables receive each event), **read amplification** (how many partitions/rows an operation touches), and operational complexity.

## 11. Pre-implementation decision checklist

1. **Measure the actual hot partition:** identify which tenant/bucket causes trouble and whether the bottleneck is write rate, row count, payload size, or missing-key queries.
2. **Try adjusting bucket width first if suitable:** smaller buckets shrink partitions but increase bucket count for historical reads.
3. **Choose S from load and data distribution:** set per-partition write/size budgets and measure hash skew; avoid picking a generic "standard" shard count.
4. **Make write routing deterministic:** the same ID, bucket, and config version must always map to the same shard, including on retries.
5. **Verify every read path:** shard-aware lookups hit one partition; shard-less feeds must account for `B × S` and merging.
6. **Design top-K and cursors:** comparator must match clustering order, include a tie-breaker, and preserve continuation across all shards.
7. **Cap concurrency and handle failures:** timeouts, retries, backpressure, partial-shard error policy, and CQL requests per API call.
8. **Plan S changes/migrations:** retain historical configuration to route older data accurately.
9. **Measure both read and write performance:** read/write p95/p99, partitions/request, rows fetched/request, partition size, tombstones, timeouts, and node load after changes.
10. **Enforce tenant/consistency boundaries:** server-computed shard values and access policies must always be enforced in the service.

## 12. Reasoning exercises

**Exercise 1.** A table uses `PRIMARY KEY ((tenant_id, event_day, shard_id), occurred_at)` with `S=32`. An API needs the 10 newest events over 7 days. If every day reads all 32 shards and each shard returns up to 10 rows, how many partitions and at most how many candidates are read?

**Answer:** `B × S = 7 × 32 = 224` partitions; at most `224 × 10 = 2,240` candidates before selecting 10 results. That is the upper bound, excluding subsequent pages or other query-serving tables.

**Exercise 2.** A developer uses `shard = tenantId.hashCode() mod 16` aiming to cool down tenant A. Does this achieve the goal?

**Answer:** No. Every event for tenant A shares the same `tenantId`, hence the same shard. Choose a value that varies per event (such as an event's v4 UUID) or a distribution strategy with controlled skew.

**Exercise 3.** A system changes S from 8 to 16 while all writers are running, without storing version or shardCount for older data. What problems can arise?

**Answer:** Readers recomputing shards under the new S can miss records written under the old S; concurrent writers can also write the same event to different partitions. Pin configuration per bucket/epoch or build a compatible routing and migration plan.

## Conclusion

**Adding a shard to the partition key** is a technique for spreading load and bounding partition size when a key grows too hot. It only pays off if the hashing strategy is deterministic, the shard count matches traffic, and read queries can tolerate the fan-out cost. With S shards and B buckets, one request may have to read `B × S` partitions and merge results; pagination, timeouts, consistency, and changing shard counts all become more complex.

In Spring Data Cassandra, **design the query contract and keys first**, and only then build entities, repositories, or template queries. The critical question is not "can we split partitions?" but **"how much write load did we reduce, at the cost of how many partitions touched per read, and can the system sustain that cost?"**
