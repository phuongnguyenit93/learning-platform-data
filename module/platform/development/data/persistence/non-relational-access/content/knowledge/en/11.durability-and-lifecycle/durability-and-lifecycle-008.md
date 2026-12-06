# Designing Retention Periods and Historical Data Readability

## 1. Why Does "Being Able to Store Data" Not Mean "Being Able to Read History"?

A Java application may store orders in MongoDB, cache current state in Redis, record events in Cassandra, and sync customer–product relationships into Neo4j. Everything may run smoothly today, yet six months later difficult questions arise:

- A customer needs to see **the order as it was at checkout time**, not its current state.
- Operations wants to reconstruct why a product cost 120,000 VND on a past date.
- A Cassandra event table grows continuously and becomes too large; online data must be bounded while still querying one year of history.
- Redis cache TTL expires, and users assume the original data was deleted.
- A data-deletion request arrives, yet copies linger in backups, archives, logs, or graphs.

These scenarios fall under the **Durability and Lifecycle** chapter of module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, where Java accesses document, key-value, wide-column, and graph NoSQL models via MongoDB, Redis, Cassandra, and Neo4j. Designing reads/writes, indexes, consistency, transactions, scaling, and error handling must go hand in hand with a verifiable **retention contract** and **historical read path**.

After this lesson, you should be able to:

1. Distinguish current state, historical records, events, snapshots, caches, archives, and backups.
2. Design retention policies by data category, usage purpose, and tenant scope.
3. Explain why **TTL does not automatically create history** and **backups do not replace historical lookup APIs**.
4. Build `as-of` queries (state at time T) or time-range event queries.
5. Choose storage and deletion methods tailored to MongoDB, Redis, Cassandra, and Neo4j, including impacts on indexes, partitions, and compaction.
6. Define processes for archiving, restoration, deletion, testing, and monitoring data durability.

> **Principle:** Decide *which data still needs to be read*, *via which queries*, *for how long*, and *what happens after expiry* **before** setting TTLs or scheduling purge jobs.

## 2. Separating Six Easily Confused Concepts

| Concept | Purpose | Enough to read past states? |
|---|---|---|
| **Current state** | Serves active operations, usually one latest record per entity | **No** if updates overwrite without preserving old versions |
| **History / audit record** | Preserves changes or past states and their context | **Possibly**, if sufficient detail, order, timestamps, and access controls are stored |
| **Event log** | Stores immutable events by identity, version, or offset | **Possibly**, if events suffice to reconstruct state without gaps |
| **Snapshot** | Records state at a milestone to speed up recovery or reads | Reflects only the snapshot point; reading in between requires deltas/events |
| **Cache / projection** | Optimizes reads for one access pattern; usually rebuildable | Should not serve as authoritative history without preservation contracts |
| **Backup** | Recovers from data loss or disasters with RPO/RTO and copy retention | Usually **does not** support direct product-API historical queries |
| **Archive** | Stores infrequently accessed data long-term at suitable cost | **Possibly**, if backed by catalogs, formats, indexes, permissions, and query/restore flows |

**Durability** answers "after a write is acknowledged and a fault happens, to what degree is the data preserved?" **Retention** answers "until when is data permitted or required to exist?" **Historical readability** answers "how can authorized users locate and interpret past data?" The three properties are related yet not identical.

For example, `UPDATE orders SET status="PAID"` can be durably acknowledged while overwriting `PENDING`; durable writes do not preserve `PENDING`. Conversely, a log holding full history can still be purged under policy once retention ends.

## 3. Starting from the Retention Contract and Historical Queries

### 3.1. Policies Defined per Data Category

An illustrative policy table for a retail service:

| Data type | Authoritative source | Online data | Historical read path | When online retention expires |
|---|---|---|---|---|
| Active order records | MongoDB `orders` | For order lifecycle per business rules | Read current + revision/event store | Do not auto-delete while still needed by business |
| Order change events | Authoritative event store | e.g., 90 days for fast lookup | Archive by `tenantId, orderId, occurredAt` | Delete online copy only after verifying complete archive |
| Order detail cache | Redis | e.g., 5-minute TTL | **Never use cache to serve history** | Expire and reload from source when needed |
| Sensor events | Cassandra | e.g., 30 days by bucket | Time-range archives/events | Suitable TTL/retention while monitoring tombstones |
| Purchase links in graph | Neo4j | Per query goal, possibly current-only | Temporal graph or source event data | Remove links/projections per policy; rebuildable while source lasts |
| Backups | Independent backup system | Per RPO/RTO and ops policy | Restore into isolated environment when needed | Age out backups per controlled process |

**Numbers like 5 minutes, 30 days, and 90 days are training placeholders**, not universally recommended lifetimes. Real retention durations must reflect business needs, legal/contractual obligations, security, cost, recoverability, and approved deletion policies.

For personal data or disputed records, normal deletion requests, mandatory retention periods, and deletion freezes (*legal holds*) can conflict. Systems need approval workflows and access controls—never apply one blanket TTL mechanically to all records.

### 3.2. A History Contract Must Answer Sufficient Questions

Suppose the API is `GET /orders/{id}/history?from=...&to=...` or `GET /orders/{id}/as-of?at=...`:

1. **Scope:** only one order's history, all orders in a tenant, or graph relationship history?
2. **Time span:** last 24 hours, 90 days, or any day across 7 years?
3. **Time semantics:** should state at time T reflect business effective time or system recording time?
4. **Ordering:** if two events share the same timestamp, do `sequence` or `eventId` break ties?
5. **Completeness:** can the API prove no events are missing due to projection lag, retention purging, or ingestion failures?
6. **Query latency:** do users expect sub-300 ms responses, or is an asynchronous archive search acceptable?
7. **Authorization:** are tenant, role, and historical data access policies enforced?
8. **Absent-data responses:** how do you distinguish no events, outside retention window, erased by request, and archive unavailable?

An endpoint authorized to report "history is only available from date X onward" is far more trustworthy than silently returning an empty list that misleads users into thinking the entity never changed.

## 4. Choosing the Right Time Dimensions and Identifiers

### 4.1. Event Time, Ingest Time, and Expiration Time

| Field | Meaning | Notes |
|---|---|---|
| `occurredAt` / event time | When the event actually happened in the domain | May be producer-supplied, delayed, or skewed by clock drift |
| `recordedAt` / ingest time | When the authoritative source recorded the event | Useful for tracing late arrivals and audit ordering |
| `effectiveFrom` / valid time | From when a state version takes business effect | Can be backdated when entering corrective data |
| `effectiveTo` | When a version stops being in effect | Use half-open intervals `[from, to)` to prevent boundary overlaps |
| `expiresAt` | Timestamp when online data becomes eligible for deletion | Does not prove physical deletion happened at that instant |
| `archivedAt` | When an archive copy was written per workflow | Does not prove archive readability without checksum/catalog verification |

**Do not overload `createdAt` ambiguously** for three different jobs: event ordering, retention calculation, and answering "past valid state." Each field needs an explicit definition.

For example, a payment event occurs on a phone at 10:02 and reaches the server at 10:10; if policy retains data for 30 days from ingestion, compute `expiresAt` consistently from `recordedAt` rather than trusting the phone's clock.

### 4.2. Business Time vs. System Time: Bitemporal Modeling

Two distinct historical questions exist:

- **Valid-time:** "Under current knowledge, what product price was effective on Oct 1?"
- **Transaction/recorded-time:** "On Oct 2, what price *had the system known and recorded*?"

Suppose on Oct 5 an admin enters a correction effective retroactively from Oct 1. Querying solely by `effectiveFrom <= Oct 1` returns the corrected value, whereas answering "what did the system know on Oct 2" must exclude records not yet entered then. When both are needed, **bitemporal** models track both the business validity interval and the system recording interval.

You do not need complex bitemporal modeling for every product; before promising "accurate as-of queries," simply establish which time axis is meant.

### 4.3. UTC, Precision, and Reproducible Ordering

- Accept offset/ISO-8601 timestamps in APIs and normalize to `Instant` in Java; avoid treating timezone-less `LocalDateTime` as an absolute instant.
- Compute Cassandra buckets in **UTC** or a single agreed timezone rule. Every writer and reader must use identical math.
- MongoDB BSON Date stores millisecond precision, whereas Java `Instant` holds nanoseconds; control rounding/precision on save and query.
- Timestamps can collide. Use `(eventTime, sequence)` or `(eventTime, eventId)` with consistent sort and cursor rules.
- For event logs needing strict per-entity business order, an `aggregateVersion` incremented via conditional source updates is generally more reliable than independent producer clocks.

## 5. Data Models for History: Snapshots, Revisions, and Events

### 5.1. Storing Only Current State

~~~json
{
  "orderId": "O-108",
  "status": "PAID",
  "totalMinor": 150000,
  "updatedAt": "2026-11-29T10:02:00Z"
}
~~~

This model optimizes current-state reads yet loses prior states, actors, and reasons. **You cannot reconstruct history that was never recorded** from the current document alone.

### 5.2. Revisions Containing Full State

~~~json
{
  "tenantId": "TENANT-A",
  "orderId": "O-108",
  "revision": 8,
  "effectiveAt": "2026-11-29T10:02:00Z",
  "recordedAt": "2026-11-29T10:02:01Z",
  "state": {
    "status": "PAID",
    "totalMinor": 150000
  }
}
~~~

Each revision is an ordered immutable **state snapshot**. `as-of(T)` reads can fetch the latest revision with `effectiveAt <= T` when history is linear without complex retroactive edits and revisions are complete. Handle tie-breaking timestamps, deletes, permissions, and schema versions.

Trade-off: storing full state per revision increases storage cost. For large entities, consider periodic snapshots + delta events.

### 5.3. Immutable Event Log

~~~json
{
  "eventId": "evt-8f04",
  "tenantId": "TENANT-A",
  "orderId": "O-108",
  "aggregateVersion": 8,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-29T10:02:00Z",
  "recordedAt": "2026-11-29T10:02:01Z",
  "payload": {
    "paymentId": "PAY-51"
  },
  "schemaVersion": 2
}
~~~

Event logs record **what happened** rather than only current values. State can be reconstructed by replaying along `aggregateVersion`. Each event needs a stable ID so retries/redeliveries do not trigger duplicate side effects; versioned payloads enable reading old data across schema changes.

Never treat arbitrary technical logs as business event logs: technical logs may lack sequence guarantees, retention contracts, sufficient fields, or rotate away silently.

### 5.4. Snapshots + Deltas to Bound Replay

~~~mermaid
flowchart LR
    E1["Events v1 ... v99"]
    S["Snapshot v100"]
    E2["Events v101 ... v130"]
    R["Reconstruct state at v130"]
    E1 --> S
    S --> R
    E2 --> R
~~~

To read state at revision 130:

1. Pick the latest snapshot **not exceeding** the target revision.
2. Load events with versions strictly greater than the snapshot and up to the target.
3. Verify contiguous events with no duplicates or gaps; apply schema upcasters as needed.
4. Verify checksums or output invariants if the system provides reconciliation checks.

If snapshot v100 survives yet events v101–v105 were deleted, you cannot accurately derive v130 if those deltas are required. **Snapshot and delta retention must be coordinated**; never TTL away source events before durable, readable snapshots or archives exist.

## 6. Hot–Warm–Cold Architecture for History

~~~mermaid
flowchart TB
    API["Java API / authorized history query"]
    C["Hot: current state + recent events\nMongoDB / Cassandra / Redis cache"]
    W["Warm: partitions / collections\nfrequent historical reads"]
    A["Cold archive: object storage / file store\nmanifest, schema, checksum, encryption"]
    L["Catalog: tenant, entity, time range,\narchive location, retention class"]
    J["Retention + archive worker\nidempotent, checkpointed"]
    R["Historical reader / restore job"]
    API -->|"current & recent"| C
    API -->|"history window"| W
    API -->|"older history"| R
    J -->|"copy/verify"| A
    J -->|"index metadata"| L
    R --> L
    R --> A
    C -->|"eligible batches"| J
    W -->|"eligible batches"| J
~~~

**Hot** serves frequent low-latency operations. **Warm** targets indexed/partitioned historical queries. **Cold** lowers storage cost, typically using batch reads or restores with higher latency.

The cold tier is usable only with a **catalog/manifest and retrieval workflow**. Writing files without consistent naming by tenant/time range and then purging online sources leaves data practically unqueryable even though bytes remain.

Example manifest:

~~~json
{
  "archiveId": "orders-TENANT-A-2026-09",
  "dataClass": "order-events",
  "tenantId": "TENANT-A",
  "fromInclusive": "2026-09-01T00:00:00Z",
  "toExclusive": "2026-10-01T00:00:00Z",
  "schemaVersion": 2,
  "format": "parquet-or-jsonl",
  "objectLocation": "archive/location/from-catalog",
  "recordCount": 128400,
  "checksumSha256": "...",
  "verifiedAt": "2026-11-01T00:00:00Z"
}
~~~

This is a **conceptual structure**, not a built-in MongoDB/Cassandra/Redis/Neo4j API. Keep archive paths and encryption keys secure; never expose raw locations directly to clients.

## 7. MongoDB: Keeping Revisions and Using TTL Appropriately

### 7.1. Dedicated Collection for History

To read individual order versions, separate:

~~~javascript
// orders: current state, one document per order
{
  _id: "O-108",
  tenantId: "TENANT-A",
  status: "PAID",
  version: 8
}

// order_revisions: each version is a document
{
  tenantId: "TENANT-A",
  orderId: "O-108",
  revision: 8,
  effectiveAt: ISODate("2026-11-29T10:02:00Z"),
  recordedAt: ISODate("2026-11-29T10:02:01Z"),
  state: { status: "PAID", totalMinor: 150000 },
  expiresAt: ISODate("2027-02-27T10:02:01Z")
}
~~~

Create indexes matching primary queries:

~~~javascript
db.order_revisions.createIndex(
  { tenantId: 1, orderId: 1, revision: 1 },
  { unique: true }
);

db.order_revisions.createIndex(
  { tenantId: 1, orderId: 1, effectiveAt: -1, revision: -1 }
);
~~~

For domains **without retroactive effective-date edits**, `as-of` state can be queried:

~~~javascript
db.order_revisions.find({
  tenantId: "TENANT-A",
  orderId: "O-108",
  effectiveAt: { $lte: ISODate("2026-11-29T12:00:00Z") }
}).sort({ effectiveAt: -1, revision: -1 }).limit(1);
~~~

To answer "which version did the system know by 10:00?", include `recordedAt` and bitemporal rules; querying `effectiveAt` alone will not exclude corrections recorded the next day.

**Every revision must have complete provenance.** Writing current state and revisions as two independent commands risks updating current while failing to write the revision. When both must coexist, use a MongoDB transaction on supporting deployments, or a transactional outbox with idempotent consumers and gap monitoring. Read-as-of models must also define how late revisions are handled.

### 7.2. TTL Index Handles Online Expiry Only

MongoDB supports TTL indexes on date fields. For instance, deleting revisions once `expiresAt` passes:

~~~javascript
db.order_revisions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0, name: "expire_online_revisions" }
);
~~~

Meaning: documents with a valid date `expiresAt` become **eligible for deletion** once that time arrives. TTL deletion runs in the background without guaranteeing removal at the exact millisecond. Standard MongoDB TTL indexes sit on a single date field; do not expect arbitrary compound indexes to enforce TTL. Verify behavior for time-series collections, partial TTLs, and version limits if used.

**Never enable TTL before proving history is preserved.** If policy requires 3 years of history while online keeps 90 days, a 90-day TTL on the sole collection destroys historical queries after 90 days unless archives or another source exist.

TTL also never guarantees "wiped from every backup, replica, snapshot, log, and archive." Erasure requirements must govern **the entire copy lifecycle**.

### 7.3. Java: Reading Latest State Prior to a Point in Time

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import java.time.Instant;
import java.util.Date;
import java.util.Optional;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.lte;
import static com.mongodb.client.model.Sorts.descending;

public final class MongoOrderHistoryReader {
    private final MongoCollection<Document> revisions;

    public MongoOrderHistoryReader(MongoCollection<Document> revisions) {
        this.revisions = revisions;
    }

    public Optional<Document> findAsOf(
            String authenticatedTenantId,
            String orderId,
            Instant asOf
    ) {
        Document row = revisions.find(and(
                eq("tenantId", authenticatedTenantId),
                eq("orderId", orderId),
                lte("effectiveAt", Date.from(asOf))))
                .sort(descending("effectiveAt", "revision"))
                .limit(1)
                .first();
        return Optional.ofNullable(row);
    }
}
~~~

`authenticatedTenantId` must derive from an authenticated context; the method should also bound query time ranges, enforce historical read permissions, and honor retention rules. Returning `Optional.empty()` does not distinguish **no revision existed** from **revision archived or purged**: the service should inspect catalog/retention metadata and respond accurately.

When an entity accumulates many revisions, watch document sizes, cardinality, shard keys, index direction, pagination, and `explain` plans. Never embed an unbounded `history[]` array inside the current-state document.

## 8. Redis: TTL Is for Caches, Not a Default Durable History Store

### 8.1. Key TTL vs. Per-Element Retention

For per-order caching:

~~~text
SET order:O-108 "<serialized current state>" EX 300
~~~

This assigns a 300-second expiry to **the whole key**; it does not retain prior states when values are overwritten. Overwriting with `SET` leaves prior states unqueryable. Once expired, the API reloads from the authoritative source or handles a cache miss per design.

For a Redis Sorted Set holding recent events:

~~~text
ZADD recent-events:tenant-A:order-O-108 1795946400000 evt-8f04
ZADD recent-events:tenant-A:order-O-108 1795946460000 evt-8f05
~~~

Here scores are **epoch milliseconds** of events; members are event IDs while payloads live elsewhere. `EXPIRE` on the Sorted Set expires **the whole key**. To keep a sliding 7-day window, trim **expired members** by score via `ZREMRANGEBYSCORE`, or design daily buckets and expire whole buckets. Enforce periodic cleanup and size caps.

Redis Streams also support trimming by count or stream ID; trimming does not replace archiving and **does not guarantee keeping every event forever**. Distinguish stream IDs from business event timestamps, particularly for late arrivals.

### 8.2. Redis Should Not Govern Critical Business History Alone

Redis offers various persistence and replication options, yet caches or memory-bounded deployments can lose keys on TTL expiry, eviction, or failover. A system required to query years of payment history should not hold history solely inside a capped Redis List.

In Java, use shared thread-safe `JedisPool` or Lettuce clients, fetching authoritative history from appropriate stores. Example cache with an **explicit contract that cached state is non-authoritative**:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class CurrentStateCache {
    private final JedisPool pool;

    public CurrentStateCache(JedisPool pool) {
        this.pool = pool;
    }

    public void cacheCurrent(String tenantId, String orderId, String json) {
        String key = "order:v1:" + tenantId + ":" + orderId;
        try (Jedis jedis = pool.getResource()) {
            jedis.setex(key, 300, json);
        }
    }
}
~~~

This assumes `tenantId`/`orderId` are validated and escaped per namespace rules; production requires TLS/credentials and cache size bounds. `cacheCurrent` serves current state and **must not** be treated as a historical retention API. When concurrent requests update cache, also check versions to prevent stale loaders from overwriting newer state.

## 9. Cassandra: Time Buckets, TTL, and Tombstones

### 9.1. Avoid Partitions Holding an Entity's Entire History

A Cassandra table with partition key `(tenantId, deviceId)` alone can accumulate millions of events. `SELECT ... LIMIT 50` caps returned rows yet **does not bound partition size**, hurting reads, compaction, and repairs.

To bound online history cleanly, bucket by day:

~~~sql
CREATE TABLE device_events_by_day (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, device_id, bucket_day),
        event_time, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id DESC
);
~~~

`bucket_day` must be **computed in the application from `event_time` in UTC** or an agreed ingest-time rule. For ultra-hot devices, daily buckets may still grow too large; switch to hourly buckets or add shard suffixes, noting cross-shard reads must merge results.

Querying within a selected day:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM device_events_by_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND event_time >= ?
  AND event_time < ?
LIMIT 100;
~~~

The range uses a half-open interval `[from, to)` so events at boundaries are never duplicated across consecutive queries. Multi-day queries must read the spanned buckets and **merge by `(event_time DESC, event_id DESC)`**. `LIMIT 100` applies per query, not globally across multiple buckets.

### 9.2. TTL Keeps Data Live Only Within the Online Window

Cassandra allows write-time TTL:

~~~sql
INSERT INTO device_events_by_day (
    tenant_id, device_id, bucket_day, event_time, event_id,
    event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
~~~

Cassandra TTL runs from **write time**, not automatically "30 days after `event_time`" if an event arrives late. If policy anchors expiry to event date, the app must compute remaining TTL against the target expiry and decide how to handle already-expired arrivals. Check TTL limits and precision for your version/deployment.

Once TTL expires, cells/rows cease to be valid for reads; data can create **tombstones** and persist in SSTables until compaction permits cleanup. Never infer "TTL expired so disk shrank immediately" or "physically erased safely across all replicas."

### 9.3. TWCS, Compaction, Repair, and Late Arrivals

For TTL-governed time-series written largely in chronological order, **TimeWindowCompactionStrategy (TWCS)** can group SSTables by time windows to drop expired data more efficiently when workloads fit. However:

- TWCS uses **write/compaction timestamps** per Cassandra mechanics, not automatically regrouping by business `event_time`.
- Late-arriving data or updates to older partitions mix data ages across windows/SSTables, impeding clean file drops.
- `gc_grace_seconds`, repairs, tombstones, and deletion strategies must align to minimize "resurrection" risks on replicas under failures.
- Never drop `gc_grace_seconds` to 0 solely to purge faster without understanding operational/repair preconditions and deletion mechanics.
- Heavy TTL churn in hot partitions stresses queries and compaction; monitor tombstone warnings, read latency, partition sizes, and disk usage.

Configuring TWCS is part of **table design and operations**, not an automatic promise that TTL data vanishes physically at exact deadlines. Benchmark with realistic late-arrival rates, bucket sizes, TTLs, and repair schedules.

### 9.4. Java Driver: Binding Partition and Time Range

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public final class DeviceHistoryReader {
    private final CqlSession session;
    private final PreparedStatement byDay;

    public DeviceHistoryReader(CqlSession session) {
        this.session = session;
        this.byDay = session.prepare(
                "SELECT event_time, event_id, event_type, payload " +
                "FROM device_events_by_day " +
                "WHERE tenant_id = ? AND device_id = ? " +
                "AND bucket_day = ? AND event_time >= ? AND event_time < ? " +
                "LIMIT 100"
        );
    }

    public ResultSet readOneDay(
            UUID authenticatedTenantId,
            UUID deviceId,
            Instant fromInclusive,
            Instant toExclusive
    ) {
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("empty/invalid time range");
        }
        LocalDate day = fromInclusive
                .atZone(ZoneOffset.UTC).toLocalDate();
        LocalDate lastDay = toExclusive.minusNanos(1)
                .atZone(ZoneOffset.UTC).toLocalDate();
        if (!day.equals(lastDay)) {
            throw new IllegalArgumentException("query must fit one UTC day");
        }
        return session.execute(byDay.bind(
                authenticatedTenantId, deviceId, day,
                fromInclusive, toExclusive));
    }
}
~~~

This covers **one partition within a single day**. Production code must verify device authorization, online retention limits, page sizes, parallel query limits, timeouts, and pagination—never return unbounded history via an API. When `toExclusive` sits at exact 00:00 UTC next day, the half-open interval spans one day bucket cleanly; boundary checks in real code must also match timestamp precision.

**Note:** Driver `ResultSet` fetches subsequent pages automatically; avoid materializing millions of events into an unbounded list. APIs need service-managed cursors/checkpoints plus caps on how many buckets may be scanned.

### 9.5. Where Is History Read After TTL Expires?

If queries require history beyond 30 days, a 30-day online Cassandra TTL **is insufficient**. Events must be shipped to an archive or secondary history store prior to expiry, with query routing across date ranges.

For late arrivals, archive workers need a **grace window** or delta-archive update rules; otherwise September's archive gets sealed and a September event arriving in October goes missing.

## 10. Neo4j: Retaining Relationship History, Not Just Active Edges

### 10.1. Deleting and Recreating Edges Loses Past Information

Suppose the graph contains:

~~~cypher
MATCH (u:User {id: "U-19"})-[r:MEMBER_OF]->(g:Group {id: "G-2"})
DELETE r;
~~~

After deletion, ordinary graph queries no longer know **the user used to be a member**. Neo4j does not automatically turn node/relationship mutations into an `as-of`-queryable business history store.

When membership history is required, use **versioned relationships** (via intermediate state nodes):

~~~text
(:User {id:"U-19"})
  -[:HAS_MEMBERSHIP]->
(:MembershipVersion {
   groupId:"G-2",
   validFrom: 2026-09-01T00:00:00Z,
   validTo:   2026-11-01T00:00:00Z,
   role:"EDITOR"
})
~~~

Or model immutable `MembershipGranted`/`MembershipRevoked` event nodes and build validity projections. Which model fits depends on whether queries ask for relationships at time T, change history, or both.

### 10.2. As-Of Query Using Validity Intervals

~~~cypher
MATCH (u:User {tenantId: $tenantId, id: $userId})
      -[:HAS_MEMBERSHIP]->(m:MembershipVersion)
WHERE m.groupId = $groupId
  AND m.validFrom <= datetime($asOf)
  AND (m.validTo IS NULL OR datetime($asOf) < m.validTo)
RETURN m.role AS role, m.validFrom AS validFrom
ORDER BY m.validFrom DESC
LIMIT 1;
~~~

The query relies on a **half-open interval `[validFrom, validTo)`**. Enforce the invariant "at most one effective role version per user and group at any point in time" via authoritative transactions/write guards. Indexing `validFrom` alone **does not prevent overlapping intervals**.

To scale, denormalize `tenantId, userId, groupId` onto the version node, index to match queries, and inspect plans with `PROFILE`. For supernodes with millions of edges, never fetch the neighborhood and filter in Java; push time and identity filters into Cypher with selective entry paths.

### 10.3. Retention and Removing Permissions in Graphs

Distinguish requirements:

- **Hide current state:** close the relationship via `validTo` or update the current projection.
- **Keep permission history logs:** accessible only to authorized auditors within approved retention.
- **Delete data upon expiry:** purge expired version nodes/edges and projections in batches with idempotency, checkpoints, and reconciliation.

Never treat a graph as permanent history storage merely because traversal is convenient. Once source events expire or get deleted, lingering graph projections can become unauthorized retained copies.

## 11. Safe Archiving: Copy -> Verify -> Expose -> Delete

A sound pipeline never deletes source data as soon as an upload starts:

~~~mermaid
flowchart TD
    A["Select eligible buckets/partitions\nretention + legal-hold checks"]
    B["Export data in batches\nwith checkpoints"]
    C["Write staging archive\nand manifest"]
    D["Verify record count,\nchecksum, schema, sample reads"]
    E{"Fully verified?"}
    F["Publish catalog / archive READY"]
    G["Enable historical queries from archive"]
    H["Delete online per policy\nand confirm progress"]
    I["Keep online / idempotent retry\ndo not delete source data"]
    A --> B --> C --> D --> E
    E -->|"Yes"| F --> G --> H
    E -->|"No"| I --> B
~~~

### 11.1. Detailed Pipeline Steps

1. **Choose clear archive units:** closed daily/monthly buckets or partitions past the late-arrival contract. Avoid vague "everything older than now" without stable checkpoint anchors.
2. **Read source with consistent snapshots/boundaries:** avoid exports missing records shifting between pages; if writes continue, use high-watermarks or delta passes.
3. **Write files and manifests with idempotent IDs:** retrying a batch must not create conflicting duplicate archives; write to staging paths prior to publishing.
4. **Verify:** check record counts, stored data checksums, schema version, decryptability, sample lookups, and access controls.
5. **Conditionally publish catalog:** only `READY` status routes API reads to archive. Guard catalog updates against version overwrites.
6. **Grace period before online delete:** ensure readers have switched to archive or fallback paths exist.
7. **Periodic reconciliation:** detect missing buckets, corrupted archives, revoked decryption keys, late arrivals, and manifest mismatches.

Never assume successfully exporting a file guarantees readability five years later. Maintain **formats, schema versions/upcasters, encryption keys, permissions, catalogs, and periodic restore tests**.

### 11.2. Unified Read Path Across Hot and Cold

A history API can route across retention boundaries:

~~~text
GET /devices/D-19/events?from=2026-08-01&to=2026-11-01

1. Validate tenant, device, range, and max span.
2. Split range into:
   - Online portion: Cassandra or MongoDB history.
   - Archived portion: catalog + batch/object reader.
3. Query each tier with cursor/page size.
4. Merge by (eventTime, eventId), deduplicate by eventId across overlaps.
5. Return page and cursor carrying stable version/catalog boundaries.
6. If archive is not READY or gaps exist, return error/partial status
   per contract; never silently return incomplete lists.
~~~

Cursors must encode full context (range, source position, ordering, catalog version) and be signed/validated if returned to clients. Never expose internal archive paths or let callers query arbitrary tenants.

## 12. Durability, Backups, and Disaster Recovery Differ from As-Of Queries

**RPO (Recovery Point Objective)** is the maximum acceptable data loss upon recovery; **RTO (Recovery Time Objective)** is target recovery duration. Both must be tested, never assumed from "the database uses replication."

| Technique | Primarily solves | Does not solve by itself |
|---|---|---|
| Replication | Availability/fault tolerance per model and config | Accidental deletes propagate to replicas; does not keep business versions |
| Snapshot/backup | Recovery after data corruption or loss | API looking up arbitrary past time T; historical access controls |
| Point-in-time recovery | Recovering to a supported timestamp in log retention | Fast interactive multi-point queries; business semantics reconstruction |
| Event/revision store | Querying/rebuilding past state per contract | System-wide RPO/RTO if the store itself lacks protection |
| Verified archive | Long-term retention and cold retrieval paths | Online-DB query latency; automatic encryption/permission correctness |

For example, a MongoDB replica set still replicates an accidental delete; Cassandra RF=3 does not recover TTL-expired history; Redis replication does not turn a cache into an audit log. Backup/restore, durability testing, and historical storage must be **designed separately yet coordinated**.

### 12.1. Historical Data Needs RPO/RTO Measurement Too

If an archive worker runs nightly and online data is lost in the evening before export, recent history can be lost. Designs must identify where data resides during that window and which backups/replication protect it.

Restore drills must confirm rebuilding a snapshot plus complete deltas up to the target timestamp. Taking hours to restore may satisfy offline audits yet fail an API needing 200 ms history reads.

## 13. Data Deletion and Access Rights: Retention Is Not Only TTL

### 13.1. Paths a Record Travels

A personal record can exist in:

~~~text
MongoDB current + revisions
  -> Redis cache
  -> Cassandra query projections
  -> Neo4j relationships
  -> search indexes / object archives
  -> backups / snapshots / logs / traces
~~~

When retention expires or a valid erasure request arrives, policy must govern **every copy** and any approved exceptions. Deleting a MongoDB document does not clear caches, graphs, logs, or archives. Conversely, never purge data subject to a legal hold without proper authorization.

### 13.2. Cleanup Must Leave Evidence

A retention job should record:

- `policyVersion`, `dataClass`, `tenantId`, or authorized partition scope.
- Time boundaries and selection reason; hold/exception states.
- Counts of selected, archived, verified, online-deleted, failed, and retried records.
- Archive catalog entries and associated checksums/manifests.
- Checkpoints, completion timestamps, and reconciliation proof per separate log policy.

**Never dump full sensitive payloads into a "deletion proof log"**, as doing so creates a fresh sensitive copy needing erasure. Log minimal identifiers and metadata with bounded retention.

Across databases using replication, compaction, TTL, or backup rotation, records vanishing from queries does not always equal instant byte erasure across every layer. Deletion promises must state system capabilities and processing cycles honestly.

### 13.3. Archives Must Preserve Decryptability and Schema Compatibility

Long-lived archive files can become unreadable if:

- Encryption keys are destroyed prematurely or decryption access is lost.
- Legacy file formats lack compatible reader libraries.
- Fields/enums were renamed without upcasters or migrations.
- Data dictionaries omit currency units, timezones, or schema versions.
- The catalog is lost or fails to map queried IDs to partitions.

Periodic restore drills must therefore **read and reconcile actual contents**, not merely verify file existence.

## 14. Testing Retention and Historical Readability

### 14.1. Test Matrix

| Scenario | How to test | Expected result |
|---|---|---|
| Retention boundary | Events 1s before/after `expiresAt` | Eligibility matches policy; do not expect instant physical TTL deletion |
| MongoDB revisions | Write versions 7, 8; query `as-of` at two timestamps | Correct version returned within retained span |
| Bitemporal correction | Enter retroactive correction the next day | "Valid at" and "known at" return distinct results per contract |
| Redis cache expiry | All keys expire via TTL | API falls back to authoritative source without assuming lost history |
| Cassandra buckets | Query across 23:59:59–00:00:01 UTC | Zero missing or duplicate events across boundary |
| Cassandra late event | September event arrives in October | Writer assigns right bucket; archive/delta updates per policy |
| Tombstone/compaction | High-volume TTL expiration | Observe disk/latency/repair; do not assume immediate space drop |
| Neo4j temporal | Role A valid until T, Role B from T | `as-of(T)` returns exactly one role under half-open interval |
| Mid-archive failure | Upload finishes yet checksum check fails | Source stays intact; batch retries idempotently |
| Delete after archive | Catalog READY, online data purged | History query routes to archive and returns full data |
| Missing checkpoint | Event missing between snapshot and target | Integrity error raised; never silently return fabricated state |
| Permissions & deletion | Cross-tenant history query; valid deletion request | Zero cross-tenant leak; deletion propagates within scope |
| Recovery | Load old archive/manifest via upgraded schema reader | Sample data readable; checksums and counts match |

### 14.2. Using Controlled Clocks in Java Tests

Never test retention by calling `Thread.sleep(30 days)`. For application-owned `expiresAt` calculations, inject `Clock` and assert boundaries:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RetentionCalculator {
    private final Clock clock;
    private final Duration onlineRetention;

    public RetentionCalculator(Clock clock, Duration onlineRetention) {
        this.clock = Objects.requireNonNull(clock);
        if (onlineRetention == null || onlineRetention.isZero()
                || onlineRetention.isNegative()) {
            throw new IllegalArgumentException("retention must be positive");
        }
        this.onlineRetention = onlineRetention;
    }

    public Instant expiresAtForNewRecord() {
        return Instant.now(clock).plus(onlineRetention);
    }
}
~~~

In tests, pass `Clock.fixed(...)` and assert calculations and boundaries. Background TTLs, compaction, restores, and replication still require **integration tests against real databases**; mocking Java's clock does not advance clocks inside MongoDB, Cassandra, or Redis.

### 14.3. Which Metrics Should Be Monitored?

- Daily event/document volumes by tenant and data class; online data growth rate.
- Lag between `recordedAt` and `archivedAt`; buckets awaiting archive prior to TTL eligibility.
- Archive successes/failures, checksum mismatches, missing/duplicate record counts, catalog coverage.
- `historical_query_latency` p95/p99, cold-tier query ratio, pages/buckets scanned.
- Redis misses/evictions, MongoDB TTL deletes/index health, Cassandra tombstones/compaction/partition sizes, Neo4j traversals/plans.
- Backup sizes, restore drill outcomes, measured RPO/RTO, legacy-data decryptability.
- Deletion requests, cross-copy completion times, and approved holds/exceptions.

If archiving lags while TTL keeps deleting, trigger alerts **before online data becomes unretrievable**, or pause/adjust deletion per approved policy.

## 15. Practical Exercises and Reference Solutions

### Exercise 1 — Does TTL Replace History?

Order `O-108` is updated in place from `PENDING` to `PAID` in MongoDB. The collection has a 90-day TTL. After 60 days, can the API query the initial `PENDING` state?

**Hint:** No unless revisions, events, or snapshots were captured. TTL only governs deletion eligibility; it does not preserve old versions. Design a history store and keep sufficient data to query.

### Exercise 2 — Oversized Cassandra Partitions

Table `device_events` has partition key `device_id`, writing 2 million events daily, retained 30 days online. Does `SELECT ... LIMIT 50` stop partitions from growing too large?

**Hint:** No. Bucket by day/hour based on actual size and traffic, adding shard keys if needed. TTL and compaction govern retention, yet tombstones, late arrivals, and multi-bucket reads must still be measured. Archive before expiration if queries go past 30 days.

### Exercise 3 — Archives Missing Late Events

A job exports all September `event_time` records on Oct 1 and deletes them from Cassandra. On Oct 3, a producer delivers an event that occurred on Sept 30. How do you avoid missing history?

**Hint:** Configure a grace window or watermark based on producer lateness; do not seal buckets prematurely. Alternatively, support delta archives / manifest versioning and late-event reconciliation. Anchor buckets and retention to a unified contract.

### Exercise 4 — Redis ZSET and Retention

Each user has a `ZSET recent-events` holding a year of events. Does setting `EXPIRE key 7 days` keep exactly "the latest 7 days of events"?

**Hint:** No. `EXPIRE` drops **the entire key** once elapsed and does not filter individual members by event time. Use bounded time buckets or `ZREMRANGEBYSCORE`/explicit trimming; long-term history belongs in an authoritative store.

### Exercise 5 — Neo4j and As-Of

An app deletes the `MEMBER_OF` edge when a user leaves a group. A month later, it needs to answer "who held EDITOR permission at 10:00 on Oct 1?". Can the current graph answer directly?

**Hint:** No if all traces were deleted. Model versioned memberships with `validFrom, validTo` or grant/revoke event nodes; retain per approved retention, query half-open intervals, and prevent overlapping intervals.

### Exercise 6 — Backups vs. History API?

Product requires support staff to look up order state on any day over 2 years in under 1 second. The system keeps nightly backups only. Is this sufficient?

**Hint:** Unproven/insufficient. Backups serve recovery with gaps between points; restores take time and do not serve interactive sub-second lookups. Build an indexed history/revision/event store or archive reader meeting SLAs and permissions, and test it realistically.

### Exercise 7 — Personal Data Deletion

A profile is deleted in MongoDB, yet Redis, Neo4j, Cassandra, and archives still hold copies. Can you report "completely deleted"?

**Hint:** No. Audit every storage tier, retention/holds, replication, backups, and logs; execute deletions or approved restrictions across copies, record minimal proof, and report exact scope and progress accurately.

## 16. Design Checklist

Before finalizing storage design, answer:

1. **Why retain it?** Which product, audit, reconciliation, or recovery requirement mandates it?
2. **How long per tier?** Do current, online history, caches, archives, backups, and logs have distinct lifecycles?
3. **Which historical questions?** Event lists, state as-of, known-as-of, or full change logs?
4. **Is reconstruction complete?** Are snapshots, events, schema versions, ordering, IDs, and checksums all present?
5. **Are time boundaries clear?** UTC, event vs. ingest time, half-open intervals, late arrivals, and purge timing?
6. **Which queries do indexes/partitions serve?** Do you avoid scanning entire documents, ZSETs, Cassandra partitions, or graphs?
7. **Could TTL drop needed data?** Enable TTL only after verifying archive pipelines and post-expiry read paths.
8. **Are archives readable long-term?** Manifests, catalogs, checksums, encryption keys, upcasters, and restore drills?
9. **Do deletions and permissions propagate everywhere?** How are caches, projections, graphs, archives, backups, and logs governed?
10. **Tested mid-pipeline failures?** Does copy–verify–delete preserve source data on archive failure, retry idempotently, and surface gaps?

**Conclusion:** Designing retention periods is not merely picking a TTL number. A dependable Java/NoSQL system separates **current state**, **ordered history**, **caches/projections**, **backups**, and **readable archives**. MongoDB supports revisions/indexes and background TTLs; Redis suits caches with clear limits; Cassandra requires bucketing, TTL, compaction, and tombstone management; Neo4j requires temporal modeling to answer "who was connected to whom in the past." Across all four stores, always define authoritative ownership, retention contracts, archive pipelines, and verify historical readability **before permitting online data deletion**.
