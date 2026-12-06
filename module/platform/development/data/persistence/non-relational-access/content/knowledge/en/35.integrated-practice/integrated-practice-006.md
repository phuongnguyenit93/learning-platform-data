# Storing Data by Partitioned Access Patterns with Cassandra

## Practice Objectives

In Cassandra, table design begins with how the application needs to read data. A table containing all columns may still fail to serve queries if its partition key and clustering key do not align with read patterns.

This integrated lab builds a learning-event store for a Java application. We record events such as lesson started, progress updated, and lesson completed, then read a learner's latest history across a date range. The focus is choosing partitions, writing CQL, using the Java driver, and verifying the design under load and failures.

After this lesson, you will be able to:

- Translate read requirements into concrete partition keys and clustering keys.
- Estimate partition sizes, spot hot partitions, and choose suitable time buckets.
- Write using prepared statements and stable event IDs to handle redeliveries.
- Read within partitions, paginate, and aggregate across bounded buckets.
- Explain consistency levels, TTLs, tombstones, and transactional limits of the model.

## 1. Lock Down Requirements Before Writing CREATE TABLE

Suppose every event carries tenant, learner, course, lesson, occurrence timestamp, event type, and a small payload.

Accepted access patterns:

| Code | Requirement | Constraints |
|---|---|---|
| Q1 | Fetch up to 100 latest events for a learner on one UTC day | Tenant, learner, and date are known |
| Q2 | Continue reading learner history across a date range | At most 7 days per request; time-bounded cursor |
| Q3 | Re-read a single event to reconcile write outcomes | Full tenant, learner, day, timestamp, and event ID provided |

These queries are outside the primary table's contract:

- Find every lesson-completion event across the entire platform in one month.
- Find every learner whose progress exceeds an arbitrary value inside the JSON payload.
- Rank learners by total event count by scanning all partitions.

If the product needs those queries, design dedicated query tables, aggregation pipelines, or suitable analytics engines. Never casually add `ALLOW FILTERING` to force the current table to answer arbitrary queries.

### Event Contract

This lab enforces these rules:

1. `event_id` is assigned once at the producer or ingestion layer and kept identical across all retries of the same event.
2. Fields of an accepted event are immutable. Business corrections emit new compensating events.
3. `occurred_at` is normalized to milliseconds and converted to UTC to determine the partition day.
4. An event ID identifies duplicates only when all remaining components of the primary key also stay identical.
5. Payloads are schema-validated UTF-8 JSON up to 8 KiB; never use them for binary blobs or large documents.
6. The table uses a default 30-day TTL measured from each applied write. Re-writing can shift expiration; this is not an exact deletion 30 days after original occurrence.

The last rule must be stated in the storage contract. If stricter retention anchored to event time is required, the TTL section below explains the extra design needed.

## 2. From Access Patterns to Partition Keys

We choose:

```text
partition key  = (tenant_id, learner_id, event_day)
clustering key = (occurred_at, event_id)
```

Rationale:

- `tenant_id` and `learner_id` scope reads to one learner.
- `event_day` shards the timeline into daily buckets so a partition does not grow forever over years of learning.
- `occurred_at` orders events chronologically.
- `event_id` disambiguates events occurring within the same millisecond.

A composite partition key does not put an entire tenant's data on one node. Cassandra hashes the full tuple of partition key values to route to responsible replicas. Two learners or two days map to different token ranges.

### Why Not Key Only by learner_id?

If the partition key were only the learner, all events for that learner across the system's lifetime accumulate in one partition. Highly active users or buggy producers emitting bursts can create oversized partitions and concentrated load.

### Why Not Key Only by Day?

If keyed solely by `event_day`, all platform events for a single day hit one logical partition. That creates an instant hotspot. Adding more nodes does not split a single logical partition into smaller partitions.

### Why Add event_id to the Clustering Key?

Cassandra's `timestamp` stores millisecond precision. Two events can share the same millisecond. If the primary key stopped at `occurred_at`, a later write would overwrite the same row instead of adding a second event.

UUID acts as a tie-breaker distinguishing rows, not a chronological sequence number. When two events share a millisecond, their relative order follows Cassandra's UUID comparator. If business logic demands strict causal ordering or sequence numbers, model that explicitly instead of relying on random UUIDs.

## 3. Creating Keyspace and Table

The example below assumes three replicas in datacenter `dc1`:

```cql
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};
```

Datacenter names must match actual topology. A single-node machine does not magically gain three replicas just by setting replication factor 3. In a single-node learning setup, RF 1 matches the real topology, though test outcomes do not represent multi-replica fault tolerance.

Primary table:

```cql
CREATE TABLE IF NOT EXISTS learning.events_by_learner_day (
    tenant_id uuid,
    learner_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    course_id uuid,
    lesson_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, learner_id, event_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
) AND default_time_to_live = 2592000;
```

Nested parentheses inside `PRIMARY KEY` carry distinct meaning. `(tenant_id, learner_id, event_day)` forms the composite partition key; columns outside that group are clustering columns.

Default TTL of 2,592,000 seconds equals 30 days. TTL applies to written cells per table rules; it does not turn `event_day` into a physical whole-partition drop precisely at midnight.

Schemas should deploy via controlled migrations. Never run DDL and wait for schema agreement per Java request on the hot business path.

## 4. Writing Data with Prepared Statements

### 4.1. INSERT Is an Upsert Here

```cql
INSERT INTO learning.events_by_learner_day (
    tenant_id, learner_id, event_day,
    occurred_at, event_id,
    course_id, lesson_id, event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
```

If the primary key does not exist, Cassandra creates the row. If the primary key already exists, values are written into that same row via Cassandra's upsert semantics. A plain `INSERT` does not reject duplicate keys like a relational unique constraint.

Consequently:

- Re-sending the same primary key with identical values creates no extra logical event.
- Same `event_id` with a different `event_day` or `occurred_at` creates a separate primary key.
- Re-sending the same primary key with a different payload mutates stored data. The driver cannot tell this violates immutability.

If detecting differing payloads for the same ID is required, design explicit checks and coordination. LWT can be considered where appropriate, but never slap `IF NOT EXISTS` onto every write to "feel safer" without measuring cost and defining semantics.

### 4.2. Java Connection

Examples use the `com.datastax.oss.driver.api` driver line. Pick dependencies compatible with your target Cassandra version; supply production settings such as TLS, authentication, and contact points per environment.

```java
import com.datastax.oss.driver.api.core.CqlSession;

import java.net.InetSocketAddress;

CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("dc1")
    .withKeyspace("learning")
    .build();
```

`CqlSession` is an application-scoped long-lived resource; never create one per event. Close the session on application shutdown. Provide multiple suitable contact points for bootstrap; contact points are not a static cap on which nodes the driver uses after topology discovery.

### 4.3. Writing and Reading One Partition in Java

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class LearningEventStore {
    private static final Set<String> EVENT_TYPES = Set.of(
        "STARTED", "PROGRESS", "COMPLETED"
    );

    public record LearningEvent(
        UUID tenantId,
        UUID learnerId,
        Instant occurredAt,
        UUID eventId,
        UUID courseId,
        UUID lessonId,
        String eventType,
        String payload
    ) {}

    public record Position(Instant occurredAt, UUID eventId) {}

    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement firstPage;
    private final PreparedStatement nextPage;

    public LearningEventStore(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO learning.events_by_learner_day (
                tenant_id, learner_id, event_day,
                occurred_at, event_id,
                course_id, lesson_id, event_type, payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """);

        this.firstPage = session.prepare("""
            SELECT occurred_at, event_id,
                   course_id, lesson_id, event_type, payload
            FROM learning.events_by_learner_day
            WHERE tenant_id = ? AND learner_id = ? AND event_day = ?
            LIMIT ?
            """);

        this.nextPage = session.prepare("""
            SELECT occurred_at, event_id,
                   course_id, lesson_id, event_type, payload
            FROM learning.events_by_learner_day
            WHERE tenant_id = ? AND learner_id = ? AND event_day = ?
              AND (occurred_at, event_id) < (?, ?)
            LIMIT ?
            """);
    }

    private static Instant normalize(Instant value) {
        return Objects.requireNonNull(value)
            .truncatedTo(ChronoUnit.MILLIS);
    }

    private static void checkLimit(int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
    }

    public void write(LearningEvent event) {
        Objects.requireNonNull(event.tenantId());
        Objects.requireNonNull(event.learnerId());
        Objects.requireNonNull(event.eventId());
        Objects.requireNonNull(event.courseId());
        Objects.requireNonNull(event.lessonId());
        Objects.requireNonNull(event.payload());

        if (!EVENT_TYPES.contains(event.eventType())) {
            throw new IllegalArgumentException("Unknown event type");
        }
        if (event.payload().getBytes(StandardCharsets.UTF_8).length > 8192) {
            throw new IllegalArgumentException("Payload exceeds 8 KiB");
        }

        Instant occurredAt = normalize(event.occurredAt());
        LocalDate day = occurredAt.atZone(ZoneOffset.UTC).toLocalDate();

        BoundStatement statement = insert.bind(
            event.tenantId(), event.learnerId(), day,
            occurredAt, event.eventId(),
            event.courseId(), event.lessonId(),
            event.eventType(), event.payload()
        ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
         .setIdempotent(true);

        session.execute(statement);
    }

    public List<LearningEvent> readDay(
            UUID tenantId,
            UUID learnerId,
            LocalDate day,
            Position before,
            int limit) {
        checkLimit(limit);

        BoundStatement statement;
        if (before == null) {
            statement = firstPage.bind(tenantId, learnerId, day, limit);
        } else {
            statement = nextPage.bind(
                tenantId, learnerId, day,
                normalize(before.occurredAt()), before.eventId(), limit
            );
        }

        statement = statement
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setPageSize(limit)
            .setIdempotent(true);

        ResultSet result = session.execute(statement);
        List<LearningEvent> events = new ArrayList<>();
        for (Row row : result) {
            events.add(new LearningEvent(
                tenantId,
                learnerId,
                row.getInstant("occurred_at"),
                row.getUuid("event_id"),
                row.getUuid("course_id"),
                row.getUuid("lesson_id"),
                row.getString("event_type"),
                row.getString("payload")
            ));
        }
        return events;
    }
}
```

The code uses text blocks and records, requiring a supporting Java version. This is the storage layer; the API layer must still validate JSON schemas, tenant/learner authorization, acceptable event lag, and read date ranges. Having tenant in the partition key does not enforce access control by itself.

Prepared statements are created once and reused. Never concatenate request values into CQL strings. When the full partition key is present, token-aware routing metadata on prepared/bound statements also helps the driver route efficiently per configured policies.

### Meaning of setIdempotent(true)

Here we declare that repeating the same write with the same primary key and identical content produces no extra logical event. This flag guides driver retries and speculative executions per configuration; it does not validate that payloads are immutable.

Default TTL can reset on re-writes, so idempotence in event count and content does not mean identical physical expiration timestamps. This lab's contract accepts that limitation. If exact expiration timestamps must never shift, redesign TTL handling and re-evaluate idempotency, retry, and speculation flags.

Never copy this flag onto counter updates or operations with side effects without proving safe replayability.

## 5. Bounded Reads and Pagination

### 5.1. Reading One Day

```cql
SELECT occurred_at, event_id, course_id, lesson_id, event_type, payload
FROM learning.events_by_learner_day
WHERE tenant_id = ?
  AND learner_id = ?
  AND event_day = ?
LIMIT 100;
```

With our clustering order, results flow newest to oldest within a partition. There is no global ordering across different partitions merely because each partition is ordered.

Subsequent pages resume from the last row's position:

```cql
SELECT occurred_at, event_id, course_id, lesson_id, event_type, payload
FROM learning.events_by_learner_day
WHERE tenant_id = ?
  AND learner_id = ?
  AND event_day = ?
  AND (occurred_at, event_id) < (?, ?)
LIMIT 100;
```

Tuple comparison includes both timestamp and event ID, avoiding dropped events sharing the same millisecond when a cursor tracks only `occurred_at`. Descending clustering order pairs with `<` to retrieve tuples strictly after the last position in descending sequence per Cassandra's comparator.

Do not simulate UUID ordering in Java by sorting UUID strings. Preserve the exact server-returned order and pass the exact clustering key values back as the cursor.

### 5.2. LIMIT and Page Size Are Different Concepts

`LIMIT` caps total rows returned by the query. Driver page size primarily controls chunking result fetches over the wire; do not treat it as an absolute business limit for the entire query.

Here, `LIMIT` is capped at 100 and page size matches it to keep memory usage bounded. On unbounded queries, iterating a `ResultSet` fetches subsequent pages automatically. Never call `.all()` on queries that could return massive datasets.

If using the driver's paging state instead of clustering-key cursors, reuse it only with the exact matching query and parameters. Paging state is not an arbitrary offset applicable across different queries.

### 5.3. Reading Across Multiple Days

Because buckets derive from UTC `occurred_at`, every event in a newer day has a later timestamp than events in older days. We can walk day buckets from newest to oldest:

```text
remaining = missing items needed to fill page
currentDay = day from cursor or request end date
position = intra-day position from cursor, if present

While remaining > 0 and currentDay is within allowed range:
    read currentDay with LIMIT remaining and position
    append results in Cassandra's returned order
    if page is full:
        save currentDay and last clustering key into cursor
        stop
    if day is exhausted:
        currentDay = currentDay - 1 day
        position = none
```

If a query returns exactly `remaining` items, we may not yet know whether the bucket is exhausted. The next page continues from the last position; if zero rows come back, it moves to the older day.

API cursors should carry cursor version, tenant/learner scope, date bounds, current day, and last tuple. Encrypt/sign or integrity-protect cursors; never trust client-tampered cursors. Cap maximum date range and bucket count to prevent one request from triggering thousands of queries.

Here, sequential day-by-day reads are usually simple enough. If parallel fan-out is needed, bound concurrent requests and merge results properly. Never use `IN` over huge partition lists to disguise fan-out.

### 5.4. Cursors Do Not Snapshot Across Multiple Requests

While a user paginates, late-arriving events can land ahead of or behind the cursor, and TTL rows can expire. Thus this API offers cursor-based history rather than an immutable snapshot across the entire date range.

Pinning a max `occurred_at` on page one only caps upper timestamps; it does not prevent older-timestamped events from arriving later. If consistent snapshot exports are needed, build dedicated snapshot/export workflows or analytics stores.

## 6. Estimating Partitions Before Increasing Load

An initial estimate:

```text
rows per partition ≈ single learner event rate × seconds in bucket
raw size ≈ row count × average row size
```

Assuming ~1,000 raw bytes per row:

| Single-learner rate | One-day bucket | Approx. raw data |
|---|---:|---:|
| 0.2 events/s | 17,280 rows | 17.28 MB |
| 20 events/s | 1,728,000 rows | 1.728 GB |

These are decimal estimates excluding full metadata, indexes, compression, replication, compaction, and headroom. Replication factor 3 triples total replica storage at cluster level, but does not split one logical partition into three smaller partitions.

Never conclude safety from cluster-wide averages. Measure high percentiles of per-partition rates, large payloads, anomalous learners, and backfill spikes.

### When to Change Buckets?

If one day grows too large, switch to hourly buckets:

```text
partition key = (tenant_id, learner_id, event_hour)
```

At 20 events/s, one hour holds ~72,000 rows, roughly ~72 MB raw under the assumptions above. Conversely, reading one full day may touch 24 buckets.

Bucket sizing balances:

- Data size and write/read load per partition.
- Number of partitions touched per request.
- Concurrent requests, latency, and merge overhead.
- Late-arriving data and retention windows.

No single fixed partition size fits every cluster. Choose operational bounds from your Cassandra version, hardware, read/write workload, and benchmark results.

### When to Add Sharding?

If a single learner inside a single bucket still generates excessive load, add `shard_id` to the partition key. The shard is computed via a deterministic hash of `event_id` modulo a fixed shard count.

This spreads writes yet forces bucket reads to query all shards and merge by clustering key. Track shard-rule versions; changing from 4 to 8 shards without compatibility handling can cause readers to miss older data.

Do not add sharding out of habit if current buckets meet requirements. Every extra partition key dimension adds read and operational cost.

## 7. Consistency Levels and Durability

In our single-datacenter RF=3 example, `LOCAL_QUORUM` requires a local quorum of replicas: two replicas.

Quorum read/write pairs overlap in replica sets and strengthen the likelihood of observing acknowledged writes under Cassandra's consistency model. However, never conclude that ordinary reads/writes become serializable or that conditional updates are automatically protected.

| Choice | Primary effect | Considerations |
|---|---|---|
| `LOCAL_ONE` | Waits for fewer replicas | May return stale data; read/write pair guarantees differ from quorum |
| `LOCAL_QUORUM` | Requires local datacenter quorum | Fails if insufficient replicas are available |
| LWT with proper consistency | Coordinates conditions like `IF NOT EXISTS` within scope | Higher latency and contention cost; not a cross-system SQL transaction |

Consistency level specifies replica acknowledgment count/scope, not a master durability switch. Data flows through commit logs, memtables, and SSTables; fsync timing, storage media, replication, and failure modes determine recoverability.

Never silently downgrade quorum to one on errors when the API contract promises quorum. Lowering acknowledgment levels changes semantics and must be designed, monitored, and documented.

### Write Timestamp Is Not occurred_at

`occurred_at` is a business column. Cassandra's cell write timestamp for conflict resolution is a separate concept. Never casually use business event time as write timestamp hoping it solves arbitrary update ordering.

Clock sync and timestamp assignment still matter with multiple writers. For immutable events, the core defense is keeping primary keys and payloads stable rather than leaning on last-write-wins for business conflict detection.

## 8. Timeouts, Retries, and LWT

An `execute()` timeout may have written data on some or enough replicas while the response never reached Java. Timeouts never prove nothing was written.

Reasonable handling flow:

1. Keep `event_id`, normalized timestamp, and all primary key components unchanged.
2. Classify failures: timeouts or network drops differ from schema, permission, or invalid-value errors.
3. If contract allows retries, reuse identical content within retry count and deadline budgets.
4. Optionally re-read by full primary key at matching consistency to reconcile stored state.
5. If still unknown, retain unknown status or hand off to reconciliation; never mint a fresh `event_id` "just in case".

Reconciliation read:

```cql
SELECT course_id, lesson_id, event_type, payload
FROM learning.events_by_learner_day
WHERE tenant_id = ?
  AND learner_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

An absent row after one read does not reconstruct complete history: it could involve consistency levels, expired TTLs, or failures needing analysis. Existing rows must also be checked for content equality, not merely key presence.

### When to Consider IF NOT EXISTS

If only one writer may create the record for a primary key, you can use:

```cql
INSERT INTO learning.events_by_learner_day (
    tenant_id, learner_id, event_day,
    occurred_at, event_id,
    course_id, lesson_id, event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
```

This triggers LWT and must be evaluated for consistency, serial consistency, latency, and contention load. When the condition does not apply, check `[applied]` and handle existing data per contract.

The condition only guards the exact primary key used. It does not enforce global uniqueness for `event_id` if the same ID appears on another day or learner. Nor does it turn two denormalized tables into an isolated transaction across partitions.

## 9. Batches and Async Execution

Never treat batches as the default way to speed up sending thousands of events across many partitions.

- Single-partition batches can fit related mutations needing scoped atomicity.
- Multi-partition logged batches use a batch log to drive mutation completion, yet provide no global isolation like relational transactions. Readers can still observe intermediate states across partitions.
- Unlogged batches provide no cross-partition atomicity and can create unnecessary coordinator bottlenecks when spanning many partitions.

For independent event streams, start with asynchronous prepared statements with bounded in-flight concurrency. Tune bounds based on latency, throughput, memory, and cluster capacity.

```text
event source
    -> validate contract and normalize primary key
    -> bounded queue
    -> bounded in-flight executeAsync calls
    -> ack / bounded retry / reconciliation
```

Never call `CompletableFuture.allOf` across a million-event file at once. Apply backpressure so producers slow down or buffer within bounds when Cassandra falls behind. Concurrency limits do not replace rate limits when workloads burst heavily.

## 10. TTL, Tombstones, and Compaction

### 10.1. What Does This Lab's TTL Mean?

With table default TTL, an applied re-write can shift expiration. Thus the current contract retains events for roughly 30 days after the last write of that event, not strictly 30 days from `occurred_at`.

If retention must anchor to a fixed deadline, store an immutable `expires_at` and compute remaining TTL on write:

```text
expiresAt = occurredAt + retention duration
remainingTtl = expiresAt - current time
if remainingTtl <= 0: reject writing an already-expired event
if valid: write with USING TTL equal to valid remaining seconds
```

However, relative TTL applies when Cassandra processes the write; network lag, retries, and clock skew introduce drift. An auto-retry reusing a pre-bound TTL can extend retention past the intended deadline. Control retries, refresh TTLs properly, filter expired records on read if required, and state actual precision. Never pass TTL 0 for expired events, since 0 does not mean delete immediately.

If legal or business compliance requires exact physical deletion across replicas, backups, and snapshots on schedule, table TTL alone is insufficient proof.

### 10.2. TTL Expiry Does Not Immediately Erase Bytes

Expired data stops appearing in live query results, yet deletion markers and disk bytes await compaction and safety rules. Heavy deletes or bulk TTL expirations generate tombstones that hurt read performance.

Monitor:

- Tombstones scanned per live row returned.
- Compaction backlog and free disk headroom.
- SSTables and partitions causing high latency.
- Replica health, repair schedules, and node outage durations.

Never slash `gc_grace_seconds` carelessly just to purge tombstones faster. Tombstone grace periods coordinate delete propagation and repairs; misconfiguration can cause zombie data resurrection when nodes fall out of sync.

### 10.3. Time-Window Compaction

Nearly append-only, uniformly TTL'd time-series workloads are candidates for time-window compaction strategies. However, evaluate Cassandra version, late-arriving data patterns, backfills, and updates.

`event_day` and compaction windows are separate mechanisms. Writing an old `occurred_at` into an old partition does not make the new mutation sit inside older SSTables. Late writes and re-writes degrade SSTable expiration efficiency.

Never copy a compaction setting just because a table has a date column. Test against realistic data age distributions and load.

## 11. When New Access Patterns Arrive

Suppose the product needs course-scoped history:

```text
Q4: latest events for a course on one day
```

A dedicated table could use:

```text
partition key  = (tenant_id, course_id, event_day, shard_id)
clustering key = (occurred_at, event_id)
```

Shard counts must reflect course traffic rather than copying the learner table's sharding. Popular courses can run orders of magnitude hotter than individual learners.

Writing the same event to two tables introduces dual-representation maintenance:

- One table may persist the write while the other misses it.
- Retries must keep `event_id` and payload stable across both tables.
- An authoritative event log or reconciliation job is needed to detect and repair gaps.
- If using batches, understand exact semantics and costs rather than assuming global isolation.

Cassandra excels when access patterns are known upfront and denormalizable. For ad-hoc document queries, MongoDB may fit better; for short-lived key-value caches, consider Redis; for relationship traversals, consider Neo4j. Store selection depends on read/write patterns and required guarantees, not merely JSON payload shape.

## 12. Verification Scenarios

### 12.1. Verifying Model Correctness

| Scenario | Outcome to prove |
|---|---|
| Two events in same millisecond, different event IDs | Both rows stored and pagination drops neither |
| Resend same primary key and same payload | No extra logical row created |
| Same event ID with changed day or timestamp | Creates a different primary key; ingestion must reject contract violation if disallowed |
| Events near UTC midnight | Buckets derive from normalized UTC time, independent of host timezone |
| Read past last row of a page | Does not repeat last row and fetches remaining rows |
| Crossing from newer day to older day | Preserves chronological order without skipping buckets |
| Payload exceeding 8 KiB | Rejected prior to write |
| Tampered or cross-tenant cursor | Rejected at API layer |
| TTL expires mid-pagination | API handles vanishing rows per contract without promising a snapshot |

### 12.2. Verifying Performance

Generate data matching varied learner activity levels, including a skewed high-traffic cohort. Measure:

- Write throughput and p50/p95/p99 latencies.
- Read latency on sparse buckets, dense buckets, and heavily expired buckets.
- Actual partition sizes, rows per partition, and hot keys.
- Number of Cassandra requests per history page.
- Impact of daily vs. hourly buckets and sharding if applied.
- Application memory and concurrency as load or latency rises.

Never compare throughput across options with differing consistency levels, payloads, or datasets without stating those differences. Benchmarks must report topology, replication factor, driver settings, and compaction state.

### 12.3. Verifying Failures

In an appropriate test environment:

1. Slow down or stop one replica; observe latency and `LOCAL_QUORUM` behavior.
2. Lose local quorum and verify the app never silently downgrades consistency.
3. Inject a write whose response drops; reconcile by full primary key and retry the same event.
4. Drive producers faster than consumers; verify backpressure and memory bounds.
5. Let data expire via TTL, continue reading, and observe tombstones/compaction over sufficient time.
6. Test late-arriving data and backfills instead of strictly chronological new writes.

A single-node cluster cannot verify quorum behavior or replica loss like a three-node cluster. Conclusions must match the tested topology.

## 13. Deliverables

A complete lab submission includes:

1. Access pattern list alongside queries explicitly excluded from table scope.
2. DDL explaining partition keys, clustering keys, TTL, and assumed topology.
3. Java code using long-lived sessions, prepared statements, and size/pagination limits.
4. Rules for `event_id`, normalized timestamps, retries, and handling unknown outcomes.
5. Partition size estimates and benchmark evidence on skewed data.
6. Policies for consistency, retention, repair/compaction, and operational observability.
7. Design for adding a new query table and repairing partial writes across tables.

The core of the solution is explaining which partitions every read touches, how those partitions grow, and what the application still guarantees under concurrent writes or failures. Answering those questions turns CQL statements in Java from a working snippet into an operable storage design.