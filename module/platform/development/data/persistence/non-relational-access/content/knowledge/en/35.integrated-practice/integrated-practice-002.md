# Choosing Data Stores by Query, Durability, and Consistency Requirements

Choosing a NoSQL database does not begin with "which system is fastest?". A choice only makes sense when tied to concrete queries, conditions under which writes may report success, what data may be lost under failure, and what state users are allowed to see after a write.

This integrated practice belongs to module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Learners design the data access path for a Java application, compare MongoDB, Redis, Cassandra, and Neo4j, and justify decisions using sample queries and failure scenarios. The output must be a verifiable design, not a list of product features.

## 1. Objectives and Deliverables

After this lab, you should be able to:

- Turn functional requirements into read/write patterns with keys, filters, ordering, and result bounds.
- Distinguish consistency, durability, and availability; specify guarantees per operation.
- Choose document, key-value, wide-column, or graph models fitting each query group.
- Clearly identify the authoritative data source, query replicas/projections, and how to recover them.
- Choose Java driver usage, indexes, partition keys, timeouts, and handling of unknown write outcomes.
- Explain why an alternative option is rejected in this context.

Deliverables include a requirements matrix, a data flow diagram, minimal storage models, illustrative commands, a verification plan, and a concise architecture decision record. Implementing all four database engines is not mandatory; the number of stores must be justified by requirements and operational capacity.

## 2. Problem Context

You are building a Java backend for a single-tenant online learning platform. The system supports:

1. Reading and editing course information with flexible content structure.
2. Recording course enrollment after processing a verified payment notification.
3. Displaying frequently accessed summary data.
4. Recording learning activities and viewing a learner's recent history.
5. Finding prerequisite courses before recommending a learning path.

The following numbers are **assumptions for design and load testing**, not guaranteed capacities of any product:

| Data group | Assumed scale and load | Primary queries | Notable requirements |
|---|---|---|---|
| Course catalog | 50,000 courses; documents up to 200 KB; 1,000 reads/s, 10 edits/s | Read by ID; list published courses by topic and timestamp | Public pages may lag by 60 seconds; editors must see their own edits |
| Enrollments | 30 writes/s | Check entitlement by learner and course; reprocess identical payment notifications | No duplicate enrollments; never lose confirmed records within committed failure model |
| Summary data | 10,000 reads/s | Read by a specific key | Rebuildable; never use stale cache to decide enrollment entitlement |
| Learning activities | Average 2,000 events/s, ~1 KB/event; 30-day retention | 100 most recent activities of a learner within a time range | Can lag by a few seconds; tolerates redelivery and must deduplicate |
| Prerequisite relationships | ~100,000 edges | Find prerequisites within at most 5 hops | Recommendation data may lag 30 seconds; never use stale projection for mandatory gating |

A business assumption caps prerequisite depth at 5 and enforces this limit when relationships change. If that assumption is dropped, a 5-hop bounded query no longer satisfies the requirement completely.

Before selecting stores, note missing inputs: peak load, max daily activities per learner, node degree limits, actual payload sizes, deployment topology, budget, and required fault tolerance. These values can change the design.

## 3. Turning Requirements into Data Contracts

### 3.1. Write Query Questions Before Drawing Schemas

A requirement like "store learning activities" is not enough to design Cassandra tables or index MongoDB. Write specifics:

```text
Q1: Fetch course by courseId.
Q2: Fetch 20 PUBLISHED courses for a topic,
    sorted by publishedAt descending, with stable pagination.
Q3: Does learner learnerId currently have access to courseId?
Q4: Has this paymentEventId notification already been applied?
Q5: Fetch the 100 most recent activities of learnerId in the last 7 days.
Q6: Find prerequisite courses of courseId within at most 5 hops.
```

Include operational queries as well. For example: do you need to find failed events for replay, export all data for a learner, and which keys are needed to delete data on request? A model that only serves main screens without supporting recovery or administration creates future costs.

### 3.2. Define What "Success" Means

For enrollment grants, a success response must mean the entitlement has been durably persisted per the committed configuration, or a durable job has been accepted and the API returns a pending status. Never return "enrolled" merely because a message sits in process memory.

Distinguish clearly:

| Concept | Question to answer |
|---|---|
| Consistency | Which version can readers observe, and in what order? |
| Durability | After reporting write success, which failures does the data survive? |
| Availability | When nodes are missing or links drop, can the operation still be served? |
| RPO | Within a defined incident and recovery path, how much data loss is acceptable? |
| RTO | How long is acceptable to restore the required service level? |

An RPO of zero is meaningful only when stating the failure model and recovery scope. No single configuration guarantees zero data loss against simultaneous multi-component failures, software bugs, accidental deletion, and total infrastructure loss.

### 3.3. Split Consistency Requirements by Operation

The entire system need not share one consistency level:

- Editors must read back content they just saved; achievable via primary source and an appropriate session.
- Catalog viewers accept public views lagging up to the defined budget.
- Enrollment checks must rely on the authoritative source or a mechanism designed to guarantee accurate entitlement.
- Activity history and path recommendations tolerate lag, but lag must be measured and stale projections detected.

"Eventual consistency" does not automatically impose a 30-second bound. That bound is a target for the whole pipeline, requiring monitoring, testing, and handling when breached.

## 4. Comparing the Four Models Against This Problem

| Data store | Where it fits | What needs careful design | What must not be assumed automatically |
|---|---|---|---|
| MongoDB | Course documents; filters and indexes; transactional writes when needed | Document size, query-aligned indexes, write/read concern, sessions, transactions, and shard keys if scaling | Document means every query is cheap; majority reads always return latest across all read paths |
| Redis | Key-based cache and access state; atomic data-structure operations | TTL, eviction, cache misses, persistence if needed, replication, and hot keys | Fast means durable; replica failover guarantees zero loss of acknowledged writes |
| Cassandra | High-throughput activity writes, partition-and-time-range reads | Query-driven design, partition sizing, consistency levels, commit log, TTL, repair, and deletes | Adding nodes fixes any partition key; QUORUM turns any read-modify-write into a transaction |
| Neo4j | Multi-hop relationship queries, path predicates | Cardinality, indexed entry points, traversal limits, transactions, routing, and read-your-writes | Graph is always needed for any relationship; depth limits prevent every query from blowing up |

These systems can take on broader roles than shown here. This table evaluates fit specifically for this lab's requirements.

Using MongoDB for catalog, enrollments, and activities can be sensible early on. Adding Cassandra or Neo4j is only worthwhile when measured queries, load, or operational needs deliver benefits large enough to offset distributed system and sync pipeline costs.

## 5. Reference Design and Authoritative Sources

An expanded architecture for the full exercise:

```mermaid
flowchart LR
    API[Java Backend] --> M[(MongoDB: courses, enrollments, outbox)]
    API --> R[(Redis: cache)]
    API --> C[(Cassandra: activities by learner and day)]
    API --> G[(Neo4j: prerequisite projection)]
    M --> W[Outbox worker]
    W --> R
    W --> G
    E[Replayable event stream] --> I[Activity consumer]
    I --> C
```

This is a reference option for analysis, not a mandate to deploy four databases from day one.

| Data | Authoritative source | Secondary read store | When the secondary store fails |
|---|---|---|---|
| Course content | MongoDB | Redis | Read source within rate limits, then repopulate cache |
| Enrollments | MongoDB | Optionally cached under separate contract | Fall back to source; never infer entitlement from cache misses |
| Prerequisites | Authoritative data in MongoDB | Neo4j | Rebuild from snapshot plus post-snapshot changes |
| Recent activities | Cassandra for online queries; retained event stream supports replay within committed window | Optional summary views | Replay data still within the retention window |

If the event stream retains only 7 days while Cassandra keeps 30 days, you cannot claim replay rebuilds all 30 days. That capability requires matching retention or another verified backup and restore path.

## 6. Designing Concrete Read/Write Paths

### 6.1. MongoDB for Catalog and Enrollments

Course documents can group fields commonly read together:

```json
{
  "_id": "course-101",
  "title": "Java và truy cập NoSQL",
  "topic": "data",
  "status": "PUBLISHED",
  "publishedAt": "2026-11-01T08:00:00Z",
  "summary": "...",
  "version": 12
}
```

In real implementations, `publishedAt` should use the driver's native date/time type rather than treating an illustrative string as mandatory schema. Do not stuff unbounded learning activities or learner rosters into the course document.

The index for Q2 must align with both filter and sort:

```javascript
db.courses.createIndex({
  status: 1,
  topic: 1,
  publishedAt: -1,
  _id: -1
})
```

Use `_id` as a tie-breaker when multiple courses share `publishedAt`. Cursor pagination must filter on the `(publishedAt, _id)` pair, not just the timestamp. Verify the execution plan on data with realistic cardinality before concluding the index fits.

Enrollments can use a deterministic key derived from learner and course or a unique index on that pair. Payment event IDs also need deduplication constraints. If a single processing step must record event receipt, update enrollment, and write an outbox entry together, use an appropriate transaction or an equivalent atomic single-document unit.

Illustrative settings for critical operations in the Java Sync Driver:

```java
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> durableEnrollments = database
    .getCollection("enrollments")
    .withWriteConcern(WriteConcern.MAJORITY.withJournal(true))
    .withReadConcern(ReadConcern.MAJORITY);
```

This snippet only illustrates collection concerns. Configure topology, read preference, timeouts, transactions, and sessions for actual execution paths. `majority` read concern avoids reading uncommitted/non-majority data per system semantics; it does not mean reads on any replica always see the latest real-time value.

To satisfy the editor read-your-writes requirement across sequential operations, consider causally consistent sessions with appropriate concerns, or direct primary reads meeting the contract. The session must be passed through all related operations.

If an outage prevents satisfying the write concern, the API must never silently downgrade to a weaker write level just to return success. A write concern timeout also does not prove the write failed; the outcome may be unknown and require reconciliation by operation ID.

### 6.2. Redis for Rebuildable Cache

Cache course summaries by key:

```redis
SET course:summary:course-101 "<serialized-summary>" EX 60
GET course:summary:course-101
```

Cache-aside flow:

1. Read the key in Redis.
2. On hit with valid data, return it.
3. On miss, read MongoDB, build the summary, and write the cache with TTL.
4. When source data changes, emit an invalidation request over a retryable pipeline.

A 60-second TTL does not by itself prove data lags at most 60 seconds. If the read source filling the cache is also stale, or a stale read repopulates the cache after invalidation, total lag can be larger. Account for source lag, request time, and refill races; consider storing versions in cached values and using safe fill/eviction strategies.

When Redis fails, do not let all requests stampede MongoDB unchecked. Use concurrency limits, single-flight coalescing per key, short timeouts, and defined degradation policies. Public data may be served stale if the contract allows; enrollment checks need their own path.

In this design, losing the cache does not lose authoritative data. Thus Redis persistence criteria depend on recovery time and refill load. If Redis is changed to hold non-rebuildable data, re-evaluate persistence, fsync, replication, failover, eviction, and RPO; do not carry over caching conclusions.

### 6.3. Cassandra for Query-Keyed Activity History

A table serving Q5:

```sql
CREATE TABLE activity_by_learner_day (
    learner_id text,
    activity_day date,
    occurred_at timestamp,
    event_id uuid,
    course_id text,
    activity_type text,
    payload text,
    PRIMARY KEY ((learner_id, activity_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

The partition key is `(learner_id, activity_day)`. The clustering key supports time-ordered queries within a partition. `event_id` distinguishes events sharing the same timestamp, but does not automatically deduplicate across arbitrary inputs: replays must preserve day, timestamp, and event ID so the same event hits the same primary key.

Querying a single day:

```sql
SELECT occurred_at, event_id, course_id, activity_type, payload
FROM activity_by_learner_day
WHERE learner_id = ?
  AND activity_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 100;
```

To fetch the latest 100 events across 7 days, the application walks day buckets from newest to oldest, reading only as needed and preserving stable ordering rules. Do not run unbounded cluster-wide queries to compensate for an ill-suited partition key.

The Java driver should reuse `CqlSession`, prepare statements once for stable query shapes, bind parameters, and apply appropriate consistency/timeouts. Under heavy load, bound in-flight requests rather than opening connections or creating sessions per HTTP request.

This design still needs answers for:

- Can a very active learner create an oversized partition in a single day?
- If one learner creates a hot partition, how much complexity do smaller time buckets or sharding add to the read path?
- Does TTL assignment maintain an exact 30-day retention from event time? Replaying old events with a fresh full TTL may retain data longer than expected.
- Are compaction, tombstones, and repair compatible with TTL-heavy workloads?

With replication factor 3 in one datacenter, `LOCAL_QUORUM` generally requires two replicas in that datacenter to respond. This level does not turn multiple statements into a transaction or resolve all write conflicts. Nor does it solely define power-loss durability: inspect `durable_writes`, commit log, log sync mode, storage type, and failure models.

### 6.4. Neo4j for Prerequisite Relationship Projections

Graph model:

```text
(:Course {courseId: "course-advanced"})
    -[:REQUIRES]->
(:Course {courseId: "course-basic"})
```

ID constraint ensures a deterministic starting point:

```cypher
CREATE CONSTRAINT course_id_unique IF NOT EXISTS
FOR (c:Course) REQUIRE c.courseId IS UNIQUE;
```

Prerequisite query:

```cypher
MATCH (c:Course {courseId: $courseId})-[:REQUIRES*1..5]->(p:Course)
RETURN DISTINCT p.courseId AS prerequisiteId;
```

The 5-hop bound relies on the problem's business rule. Even so, path count can grow very large in dense graphs. Check execution plans, cardinality, timeouts, and high-fanout datasets; never assume a query is cheap simply because final output uses `DISTINCT`.

The Java driver should be reused at application scope; sessions/transactions are scoped to appropriate units of work. In a routed cluster, read-after-write paths require bookmarks and matching access modes. Managed transactions can be retried by the driver, so do not put non-idempotent external side effects inside transaction callbacks.

Projections should carry versions or event checkpoints so consumers ignore stale updates and track lag. If the graph lags past 30 seconds, recommendation screens must indicate status or follow a defined degradation strategy. If business rules change to enforce prerequisites strictly before enrollment, re-evaluate whether a lagging projection is acceptable for that decision.

## 7. Never Treat Two Separate Writes as One Transaction

A common mistake is:

```text
1. Write course to MongoDB.
2. Write relationship to Neo4j.
3. Delete Redis cache.
4. Return success.
```

If the process dies between steps 1 and 2, the three stores diverge. Wrapping Java code in a transaction annotation does not magically create a distributed transaction across independent drivers.

An outbox-based approach:

1. Write the authoritative change and an outbox record inside the same MongoDB transaction.
2. Workers read the outbox and update the graph/cache.
3. Workers record progress via a crash-recoverable mechanism.
4. Consumers process duplicates safely using event IDs, versions, and idempotent updates.

Outbox does not automatically guarantee end-to-end exactly-once execution. A worker can crash after writing Neo4j but before marking the outbox entry done. Hence consumers must tolerate redelivery. Per-aggregate event ordering must also be protected; deduplication alone does not ensure proper ordering.

When rebuilding the graph from a snapshot, capture the snapshot watermark and apply subsequent changes. Never rebuild from a multi-hour snapshot and claim the graph is up to date without a catch-up step for concurrent changes.

## 8. Capacity Estimation Before Load Testing

For learning activities, if the sustained average truly is 2,000 events/s at 1,000 bytes each:

```text
Raw data / day
= 2,000 × 86,400 × 1,000
= 172,800,000,000 bytes ≈ 172.8 GB

Raw data / 30 days
≈ 5.184 TB

With replication factor 3
≈ 15.552 TB of replicated data before other overhead
```

These numbers use decimal GB/TB. They exclude keys, metadata, indexes, commit logs, compaction space, operational headroom, backups, and compression ratios. They are not final disk sizing estimates. If 2,000 is only peak load, do not treat it as the 24-hour average.

Next, estimate storage and write rates **per partition**, not just cluster-wide. A cluster with plenty of spare capacity can still slow down because one partition or one key absorbs disproportionate traffic.

For caches, measure serialized entry sizes and actual Redis memory overhead. For graphs, edge count, branching factor, and path counts affect queries more than node count alone. For MongoDB, index sizes and working sets must be evaluated alongside documents.

## 9. Decision Verification Plan

### 9.1. Verifying Queries and Latency

Generate datasets with realistic skew: cold courses and hot courses, low-activity learners and hyper-active learners, sparse graphs and dense graphs.

For each access path, measure:

- Throughput and p50/p95/p99 latency at steady-state and peak loads.
- Result sizes, connection wait times, and queued requests.
- Actual indexes/partitions hit, data scanned, and network round trips.
- Cache hit ratio, source load spikes on misses, and projection lag.

SLOs are set by the team from user experience and budget constraints. Do not fabricate numbers to validate the reference design; an option only passes after measurement.

### 9.2. Verifying Consistency and Retries

| Scenario | Expected observation |
|---|---|
| Two requests edit the same course version | Conflict detected per contract; no silent lost updates |
| Duplicate delivery of same payment notification | No duplicate enrollment or side effects |
| Read after editor saves successfully | Read path satisfies read-your-writes commitment |
| Outbox reprocessed | Graph and cache stay accurate; no duplicate edges or version regressions |
| Out-of-order events | Older update does not overwrite newer state |
| Activity replayed | No duplicate rows created by altering key or timestamp |

### 9.3. Verifying Failures and Durability

Run in a controlled test environment:

1. Stop nodes or partition links within the failure model; record which operations succeeded and which timed out.
2. Restart and reconcile acknowledged data against an independent test ledger.
3. Wipe Redis data; measure cache rebuild time and load hitting MongoDB.
4. Stop the graph consumer; measure lag growth and catch-up time after restart.
5. Simulate worker crash after writing target store but before marking outbox complete.
6. Restore from backup into an isolated environment and measure actual RPO/RTO.

A process-kill test does not fully represent power loss, disk corruption, or full-region outages. Reports must distinguish tested failure modes from untested ones.

## 10. Decision Matrix to Complete

Use this template for each data group:

| Criterion | Team decision |
|---|---|
| Queries and access keys | Specify filters, ordering, limits, and pagination path |
| Authoritative source | Identify which store decides truth |
| Model and schema | Document/key/partition/graph with concrete examples |
| Index or partition key | Justify via queries and data distribution |
| Consistency | State guarantees per read/write path and relevant settings |
| Durability | Define success criteria, topology, and survivable failures |
| RPO/RTO | State scope, backups, and restore evidence |
| Java driver | Client/session lifecycle, timeouts, pools, concurrency bounds |
| Retries | Which ops are safe to retry, dedup keys, handling unknown outcomes |
| Scaling | Hot keys/partitions, data growth, and query cost |
| Alternative | One alternative and conditions where it would win |
| Evidence | Measurements, sample queries, execution plans, and fault tests |

A good decision record can be brief while connecting requirements directly to verification:

> Choose Redis for public key-based course summaries because the data is rebuildable and tolerates lag. MongoDB remains the content source. Use TTL, outbox-driven invalidation, and refill rate limits on cache failures. The decision is accepted when cache-loss tests stay within source load budgets and summary staleness stays within budget.

## 11. Variants to Test Adaptability

Update your design when given one of these new requirements:

- **Only two operations engineers and low activity traffic:** consider one primary store plus Redis, deferring graph/wide-column until queries or load prove the need.
- **Activities require ad-hoc analytics across all learners:** a learner/day table cannot serve arbitrary reports; add an analytics pipeline and store instead of forcing full scans onto online APIs.
- **Prerequisites are single-level and rarely change:** MongoDB can store an ID list cleanly; Neo4j's operational cost may not be justified.
- **Users span multiple regions and enrollments must stay writable during inter-region partitions:** clarify conflict handling, write ownership, lag bounds, and which actions may continue. Changing database names alone does not solve the requirement.
- **Activity history becomes audit evidence that must never be lost after acknowledgment:** re-evaluate durable ingestion points, write settings, retention, backups, and end-to-end acknowledgments; tolerating a few seconds of lag does not mean tolerating data loss.

The lab passes when every store choice answers three questions: which queries make it fit, what data can be lost under which failures, and what state readers are allowed to see. Product names are merely the outcome of those three answers.