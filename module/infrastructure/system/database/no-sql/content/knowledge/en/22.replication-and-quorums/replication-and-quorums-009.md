# Replication Lag, Stale Reads, and Replica Progress Tracking in NoSQL

## 1. Opening Scenario: Write Succeeded, Yet Reading Back Misses It

An order management application has one primary writer node and two read replicas. A customer transitions an order from `DRAFT` to `SUBMITTED`:

```text
             WRITE                            READ

Client A -----------------> Primary P
                            order v8
                              |
                            ACK OK
                              |
                 +------------+------------+
                 |                         |
                 v                         v
            Replica R1                 Replica R2
            order v8                   order v7
                 ^                         ^
                 |                         |
              GET -> v8              GET -> v7
```

The app just returned "Order submitted successfully," yet the order history screen hitting R2 displays the old status. The user thinks the action failed and clicks submit again.

This is an example of **replication lag** and **stale reads**. They are related, not identical:

- **Replication lag:** how far behind a replica is relative to progress on the source or leader.
- **Stale read:** an actual read returning an older version than required by the application's read contract.
- **Progress tracking:** tracking the checkpoint each replica has **received, persisted durably, applied, and made servable**.

Lag does not make every read wrong. A replica lagging by 100 events still returns accurate data for an unchanged order. Conversely, even tens of milliseconds of lag causes business bugs if the app uses a stale copy to make reservations, revoke permissions, or process payments.

In the **Replication and Quorums** chapter, our goal is understanding exactly where replicas stand, why reads can be stale, under what conditions a write is truly confirmed, and how to observe, set SLOs, and remediate safely.

## 2. Terminology and Replication Models

A distributed system may use **primary/secondary**, **leader/follower**, or a model without a single leader. Therefore, before saying "lag," state **relative to which checkpoint** and **for which component**.

| Term | Interpretation |
|---|---|
| **Primary/leader** | Node coordinating writes or establishing ordering within a defined scope |
| **Replica/follower** | Node receiving and applying changes from a source or replication protocol |
| **Log position / offset** | Monotonic position in a change log, when the system exposes a log |
| **Commit index / majority commit point** | Point considered committed per protocol in engines with this concept |
| **Received position** | Position received over the network, not necessarily durable or applied yet |
| **Durable position** | Position persisted durably per the replica's storage policy |
| **Applied position** | Position applied to state to serve operations |
| **Visible position** | Point observable through a specific read path, potentially incurring extra refresh/indexing |
| **Watermark** | Marker indicating how far a component has completed processing |
| **Staleness/freshness** | How old or new the data observed by clients is |
| **Replication lag** | Progress gap between a replica and a reference checkpoint |
| **Catch-up** | Process by which a replica processes backlogged changes |
| **Reconciliation/repair** | Detecting and fixing divergence between data copies |

### Not Every NoSQL Engine Has One "Primary"

MongoDB replica sets and Redis primary–replicas have relatively easy-to-picture leader replication streams. Cassandra, however, uses multiple replicas, coordinators, consistency levels, and distinct divergence-repair mechanics; there is no single universal `primaryOffset - replicaOffset` across all partitions.

In DynamoDB, managed service users cannot access all internal logs/offsets. Sometimes only cross-region replication metrics or app-built measurements are available.

Therefore, **never copy a lag formula from one system to another** without matching data models and APIs.

## 3. Four Stages to Distinguish: Received, Durable, Applied, and Visible

A write can pass through multiple checkpoints:

```text
Primary/leader
    |
    | 1. Log record created at source
    v
Network replication
    |
    | 2. Replica RECEIVED
    v
Replica buffer / local log
    |
    | 3. Replica DURABLE per persistence policy
    v
Replica storage / journal
    |
    | 4. Replica APPLIED to state
    v
Read-serving state
    |
    | 5. Index/search REFRESH if required by read path
    v
Client-visible result
```

This diagram is a **conceptual model**, not the exact execution sequence of every engine. Some engines apply to memtables before fsyncing logs; some use snapshots, batching, asynchronous indexing, or other checkpoints. The lesson is that **checkpoints are not synonymous**.

Suppose a replica reports:

```text
received position = 108
durable  position = 106
applied  position = 104
visible  position = 104
leader committed  = 110
```

We can infer:

- The replica has received information up to 108.
- Durability is confirmed only up to 106 per the metric's definition.
- Reads are fresh up to 104, if that is the applied/visible watermark of the read path used.
- Writes at positions 109–110 may not have reached the replica yet.

**Never infer "the replica received v108 so GET must return v108."** Data may not yet be applied, refreshed, or stored under the read mechanism.

### A Log Can Have Multiple Commit Checkpoints

For instance, consensus-based systems may distinguish:

```text
log appended      = 110
majority committed= 108
replica applied   = 105
```

Log entries 109–110 are not yet committed and may behave differently upon leader failover. Thus measuring replica lag against **uncommitted log head** means something different from measuring against **commit point**.

## 4. Three Ways to Measure Replication Lag and Their Applicability

### 4.1. Lag by Version Number or Log Position

If source and replica share **the same monotonic offset space**:

\[
L_{\text{position}}(r)
=
\operatorname{CommittedPosition}_{source}
-
\operatorname{AppliedPosition}_{r}
\]

Example:

```text
Source committed = 10,250
Replica applied  = 10,010
Position lag     = 240 entries
```

This is **240 log entries**, not 240 milliseconds. Each log entry may represent different amounts of work. If the system uses byte offsets, the gap is in **bytes**; one offset need not correspond to one business event.

Subtract offsets only when they belong to **the same log generation/epoch and comparable ordering**. After resharding, failover, truncation, or source changes, numbers may no longer share the same coordinate space.

### 4.2. Lag by Applied Checkpoint Timestamp

In systems recording timestamps/optimes per log entry, a common metric is:

\[
L_{\text{time}}(r)
=
\operatorname{Timestamp}_{source\ checkpoint}
-
\operatorname{Timestamp}_{replica\ checkpoint}
\]

Hypothetical example:

```text
Timestamp of newest entry at source: 10:00:12
Timestamp of newest entry applied at R2: 10:00:08
Reported lag: ~4 seconds
```

**Limitations:** you must know whether timestamps are **logical time, commit timestamps, event time, or wall-clock time**, and whether clocks are synchronized. Two nodes with unreliable clocks can yield skewed positive or negative numbers.

If **the source receives no new writes**, the replica's last entry timestamp can look old even while completely caught up. If both source and replica applied up to 10:00:08 and current time is 10:10:00, "last entry is 9 minutes 52 seconds old" **is not 9 minutes 52 seconds of lag**.

### 4.3. Read Lag by Business Version

If the source maintains per-aggregate versions:

```json
{
  "_id": "ORD-1001",
  "tenantId": "T01",
  "status": "SUBMITTED",
  "version": 8
}
```

and a replica/read model returns version 7, we know **that query is at least one version behind**. Yet you cannot convert 1 version directly into seconds when version intervals vary.

Here:

\[
\Delta version = version_{source} - version_{read}
\]

is a metric for **one monotonically versioned aggregate**, not a distance across arbitrary documents. Version 8 of `ORD-1001` cannot be compared arbitrarily with version 12 of `ORD-2002`.

### When to Use Which Measurement?

| Signal | Best Used When | Cannot Directly Conclude |
|---|---|---|
| Offset/log gap | Shared log with linear order exists | Delay in seconds, per-read correctness |
| Timestamp/optime gap | Timestamps have clear shared semantics | All clients read stale data, hard freshness bounds |
| Applied/commit position | Tracking catch-up and read barriers | Data durability, if metric is applied-only |
| Aggregate version | Single record/read model has canonical versions | Progress of other partitions/records |
| Synthetic probe latency | Measuring write-to-visible delay on a specific read path | Every record updates within that exact bound |

## 5. Stale Read Does Not Mean Lost Data

Distinguish three scenarios:

### Case A — Not Yet Replicated

```text
P: version 8
R: version 7
Network queue: contains update v8
```

The replica has not received or applied the update yet. Once networking/workers recover and backlog drains, it can catch up automatically.

### Case B — Replicated, Yet Not Visible on the Read Path

```text
Source DB: v8
Search sink: already indexed v8 request
Search refresh: not yet complete
_search: still returns v7
```

This may be **search visibility lag**, not source database replication lag. Some search engines refresh near-real-time, so an indexing ACK does not make documents immediately searchable.

### Case C — Write Genuinely Absent After Failover

```text
Primary ACKs local write v8
Secondary has not received v8
Primary fails permanently
Secondary elected new leader with v7
```

If a weak ACK contract allows rolling back writes that missed safety thresholds, v8 may vanish from the surviving history. This is not merely "a slightly lagging replica"; it involves **durability and failover semantics**.

**When investigating, ask:** "Has the new copy not arrived yet, arrived but not yet become visible, or vanished from the authoritative history?"

## 6. Timeline of a Slow Replica and User Experience

Assume A is primary, B and C are secondaries, with no competing writers:

| Time | Primary A | Secondary B | Secondary C | Observation |
|---|---|---|---|---|
| 10:00:00.000 | Order v7 | v7 | v7 | Whole system caught up |
| 10:00:00.010 | Receives update v8 | v7 | v7 | Write in progress |
| 10:00:00.030 | ACKs per chosen policy | v8 | v7 | Write may complete while C lags |
| 10:00:00.040 | v8 | v8 | v7 | GET from C returns v7 |
| 10:00:00.160 | v8 | v8 | v8 | C catches up |

Timestamps are **illustrative numbers**, not benchmarks of any specific engine.

If Client A writes and a follow-up request routes to C, the app can exhibit a **read-your-writes violation** relative to business expectations. If another user reads reference data tolerating 150 ms staleness, the system still meets that API's contract.

### Do Not Lump All Read Paths Together

One system can simultaneously serve:

```text
GET /orders/{id}/authoritative -> primary/strong path
GET /orders/{id}/fast          -> replica, bounded staleness
GET /orders/search             -> search projection, eventual
GET /orders/dashboard          -> aggregation, separate lag
```

A single order can exhibit **multiple independent delays**. Define contracts per API rather than declaring "this MongoDB/Redis/Cassandra cluster is strong or eventual" system-wide.

## 7. Common Symptoms When Reading Lagging Replicas

### 7.1. Broken Read-Your-Writes

```text
Client A: W(order=v8) -> ACK
Client A: R(order)    -> v7
```

If the API promises read-your-writes within the same session, this is a bug. Routing reads to another replica without carrying session context can trigger it.

### 7.2. Broken Monotonic Reads

```text
Client B: READ from R1 -> v8
Client B: READ from R2 -> v6
```

The client saw newer information and then regressed to older state. This happens when a load balancer switches replicas between requests.

### 7.3. Cross-Key Inconsistency

A worker performs:

```text
WRITE approved=true
WRITE published=true
```

A reader hitting two replicas or two partitions sees:

```text
READ published -> true
READ approved  -> false
```

If business rules forbid publishing before approval, reading fields from mismatched points in time breaks invariants. Solutions include **combining invariants into one aggregate/transaction**, using consistent snapshots, or enforcing invariants at the source.

Never assume adding a session token for **one key** automatically creates an atomic transaction across **two separate keys**.

### 7.4. Business Decisions Made on Stale Data

Worrisome example:

```text
R2 reports seat A12 AVAILABLE (v7)
Primary already committed seat HELD (v8)
API confirms seat hold based on R2
```

**Reading from replicas to display suggestions** may be fine. **Confirming a hold** must use conditional updates or transactions at the authoritative source.

### 7.5. Stale Authorization

If document read permissions were revoked at the source yet caches/search retain old ACLs, continuing to serve content leaks data. For strict permission invariants, read paths must check the authoritative source or **fail closed** when current permissions cannot be verified.

**TTL is not a safe substitute for immediate access revocation.**

## 8. Lag and Consistency Differ: "Majority ACK" Does Not Mean All Replicas Are Fresh

Suppose a replica set has three members P, R1, R2:

```text
P:  v8 committed
R1: v8 participated in majority
R2: v7 lagging behind
```

A write meeting **2/3 majority** still **does not force R2 to update immediately**. A read from R2 seeing v7 does not contradict that the write reached majority.

### Distinguish Three Commitments

1. **Write acknowledgment:** did enough nodes/conditions confirm the write?
2. **Read consistency:** must the read path observe previously committed writes in real time or within the session?
3. **Durability:** which crash/failover types do ACKed writes survive?

They are related, yet not the same property.

### Quorum Read/Write and the Intersection Formula

In a simple quorum model with N replicas, if read/write sets have sizes R and W:

\[
R+W>N
\]

then they must share at least one member, assuming **the same replica set and epoch/topology**.

Example N=3, R=2, and W=2:

```text
Write ACK: P + R1
Read from: R1 + R2
Intersection: R1
```

Yet **quorum intersection does not prove linearizability**. The system still needs rules to determine the newest version, handle concurrent writers, timestamps, failovers, read repair, and response eligibility. Especially in timestamp/last-write-wins engines, replicas can hold competing versions governed by specific arbitration rules.

Conversely, a leader/consensus-log system can protect commit history while still permitting **local stale reads** as a separate read mode.

## 9. Tracking Progress Against a Source: Define the Reference Point

Comparing a replica's applied position against **the leader's uncommitted append head** produces different graphs from comparing against **majority committed**.

Example:

```text
Leader appended        = 109
Leader committed       = 106
Replica received       = 108
Replica durable        = 105
Replica applied        = 103
```

We can compute:

```text
Receive backlog vs appended  = 109 - 108 = 1
Apply backlog vs committed   = 106 - 103 = 3
Durable backlog vs committed = 106 - 105 = 1
```

These numbers **are not interchangeable**. If a metric only reports `received`, never label it "read freshness."

### Some Systems Use Terms/Epochs

Index 1,000 in a new log term cannot always be compared directly against 1,001 from a rolled-back old log. Progress markers should carry **log identity/term/epoch** and a stable authoritative reference.

When reinitializing a replica from a snapshot or resharding, offset resets can cause negative lag, infinite lag spikes, or chart jumps if dashboards fail to handle checkpoint resets.

## 10. MongoDB: Tracking Optime, replSet Status, and Secondary Lag

In MongoDB replica sets, replication uses the oplog and corresponding progress states. In `mongosh`, common inspection commands are:

```javascript
rs.status();
rs.printSecondaryReplicationInfo();
```

Or via database command:

```javascript
db.adminCommand({ replSetGetStatus: 1 });
```

Outputs include members, `PRIMARY/SECONDARY` state, optime timestamps, and replication/heartbeat fields depending on MongoDB version.

### 10.1. Reading Optime

An **illustrative** summary, not verbatim JSON output:

```text
Member        State       Last applied optime
P             PRIMARY     10:00:12
R1            SECONDARY   10:00:12
R2            SECONDARY   10:00:08

R2 is behind P by about 4 seconds (under timestamp-based comparison).
```

Read with full context:

- Is this **applied optime**, durable optime, or another timestamp?
- Is the primary receiving continuous new writes?
- Did an election/failover happen recently?
- Is R2 in `INITIAL_SYNC`, `RECOVERING`, or normal `SECONDARY`?
- Does the source oplog still retain enough history for R2 to catch up?

### 10.2. Oplog Window Matters More Than a Single Lag Snapshot

If a replica lags longer than the oplog history retained on the source, it may be unable to replay missing changes incrementally and be forced into **initial sync/resync** per MongoDB procedures.

```text
Oplog retained:
  [position 5,000 ........................ 9,000]

Replica last applied:
   position 4,200

Required entries 4,201..4,999 already evicted from oplog
=> Cannot simply replay the remainder
```

The oplog window is not a fixed hour guarantee independent of workload; write rate and storage sizing dictate how fast it rolls over.

### 10.3. Write Concern and Read Preference

Majority write example:

```javascript
db.orders.insertOne(
  {
    _id: "ORD-1001",
    status: "SUBMITTED",
    version: 8
  },
  {
    writeConcern: {
      w: "majority",
      wtimeout: 5000
    }
  }
);
```

In supported drivers/deployments, reading from a lagging secondary can still return old versions depending on read concern and session settings. **Majority write concern does not mean all secondaries have applied the write.**

MongoDB provides **causally consistent sessions** and read/write concern levels with specific usage rules, such as `majority`, `snapshot`, and `linearizable` on supported paths. To protect read-your-writes on secondaries, check **documentation for sessions, read concern, write concern, and your driver version**, rather than enabling `readPreference: secondary` and expecting automatic guarantees.

### 10.4. Diagnostic Signals

- Oplog/apply lag and member states.
- Replication throughput, network latency, election events.
- Disk I/O, CPU, apply backlogs, storage pressure.
- Initial sync, snapshot, or catch-up duration.
- Gap between applied and durable optimes where exposed.
- Volume of secondary reads and actual staleness observed by the app.

**Measuring replica-wide optimes does not replace testing the app's read path** if requests also pass through Redis caches or search indexes.

## 11. Redis: Replication Offsets, Replica ACKs, and Stale Read Risks

Redis supports primary-to-replica replication, typically asynchronous. Inspection:

```redis
INFO replication
```

Depending on version, output may include:

```text
role:master
connected_slaves:2
master_repl_offset:900000
slave0:... offset=899800,lag=0
slave1:... offset=870000,lag=4
```

**This is an illustrative example of common fields/formats; role/slave names and fields vary by version and tooling.**

### 11.1. Offset Lag Differs from Time Lag

If the primary is at offset 900,000 and replica R1 ACKed offset 899,800:

\[
L_{\text{offset}} = 900000 - 899800 = 200
\]

This is a **stream progress gap in offset units**, not "200 business operations" or "200 ms."

In `slave0:...lag=N`, `lag` typically represents **seconds since the replica's last ACK/heartbeat** under Redis semantics; never assume it equals the staleness age of every key read from the replica.

### 11.2. Replica ACK Does Not Automatically Mean fsync

```redis
WAIT 1 1000
```

This command waits for a number of replicas to acknowledge replication progress for prior writes on that client connection per Redis contract. It returns the count of replicas that actually responded; inspect the return count rather than just checking for no error.

**Limitation:** `WAIT` does not make replica reads linearizable and does not automatically mean data is durable on disk. Some versions add separate persistence-wait features; verify exact version and settings if that commitment is needed.

### 11.3. Failover and Lagging Data

In asynchronous replication, a primary can ACK `SET` before replicas catch up. If the primary fails permanently and an older replica is promoted, recent local changes may disappear under failover policy.

That is a risk involving **ACKs, durability, and authority**, not just a rising lag chart. Do not use Redis as the sole source of truth for sensitive reservations/ledgers without designing proper data policies.

### 11.4. Using Redis as a Cache

When Redis caches MongoDB/DynamoDB data:

- Replication lag between Redis primary and replica is one issue.
- Invalidation lag between the source database and Redis is **another issue**.
- TTLs and stale-write races in app code can leave caches stale **even when Redis replicas have zero lag**.

Map the full data path and monitor every hop rather than blaming all stale hits on Redis replication.

## 12. Cassandra/ScyllaDB: No Single Global Lag for All Keys

In distributed wide-column models, replicas of a partition coordinate via consistency levels. Replicas can diverge because:

- A write ACKed on a subset of replicas, not all replicas.
- A replica was temporarily unreachable.
- Hinted handoff or repair has not run yet.
- A mutation stalled due to overload, compaction, or I/O.
- Conflict resolution, timestamps, and tombstones make state more nuanced than "highest version number."

### 12.1. Why Not Measure Just `primaryOffset - replicaOffset`?

Cassandra lacks a single primary log for **the entire keyspace/cluster** like a simple leader replication stream. Instead, examine **token ranges, replica placement, coordinators, CLs, hints, repair, and specific partitions**.

One node may be fully synced on partition X while missing updates on partition Y. A single "cluster lag = 2 seconds" metric rarely carries the same simple semantics as MongoDB secondary optime.

### 12.2. Read/Write CLs and Freshness

With RF=3:

```text
Replica A: update v8
Replica B: update v8
Replica C: update v7
```

A `QUORUM` write confirms after enough replicas respond. A `ONE` read hitting C can return stale state per operation semantics; a `QUORUM` read intersects, yet requires checking reconciliation rules, concurrent writes, timestamps, and implementation behavior.

\[
R+W>RF
\]

tells us about **quorum intersection** under specific assumptions, without proving all workloads are linearizable or reads are never stale.

### 12.3. Tools to Consult

Depending on version and environment, use:

```text
nodetool status
nodetool netstats
nodetool tablestats
```

plus JMX/metrics/monitoring in Cassandra or ScyllaDB to observe node status, streaming, hints, repair, timeouts, dropped messages, latencies, and compaction. These commands **are not a standard API reporting per-key freshness directly**.

When you must prove an aggregate is visible across all relevant read paths, attach **application-assigned versions** and run synthetic probes per partition/tenant rather than guessing from aggregate queue metrics.

### 12.4. Hinted Handoff and Repair Do Not Replace Backups

Hints have retention/storage limits; repair must run on schedule with accurate topology. If all copies lose an ACKed write before durable persistence, repair among surviving copies cannot recreate that write.

Tracking **lag/anti-entropy convergence** differs from guaranteeing **crash durability**.

## 13. DynamoDB: Base Tables, GSIs, and Cross-Region Replication

DynamoDB is a managed service; internal log offsets are not publicly exposed.

Distinguish these paths:

| Access Path | What You Must Know |
|---|---|
| Base table `GetItem` | Offers strongly consistent reads where supported by API |
| Base table `Query/Scan` | Specify consistency option and scope per API |
| Local secondary index | Offers read options differing from GSIs per docs |
| Global secondary index (GSI) | Updated with potential lag; distinct read semantics |
| Global Tables | Cross-region replication semantics depend on config/version |
| Streams/consumers | Downstream consumer progress differs from base-table freshness |

### 13.1. GSIs Can Lag Behind the Base Table

```text
PUT Order v8 -> ACK at base table
                  |
                  v
             GSI propagation
                  |
                  v
QUERY GSI may still see v7 or miss the item
```

Passing `ConsistentRead=true` on a **supported** base-table API does not make GSI queries strongly consistent. Consult docs for the exact operation.

### 13.2. Measuring Freshness with Version Markers

In a test environment:

1. Write an item with `runId`, `version`, and emit timestamp.
2. Wait for ACK.
3. Read the base table using the specified consistency path.
4. Query the GSI using the appropriate key.
5. Record when the GSI first observes that exact version.
6. Repeat across regions, peak hours, and varying loads.

**This measures end-to-end GSI visibility**, not DynamoDB's "internal replica log lag."

### 13.3. Global Tables

In multi-region deployments, identify the exact **Global Tables type/consistency mode**, as modes and support vary by feature and version. Under asynchronous replication modes, data can appear later in destination regions; CloudWatch exposes replication-latency metrics within service-supported scopes.

Never treat **a write ACK in Region A** as immediate visibility across all regions. Nor should you claim all Global Tables configurations share identical semantics.

### 13.4. Capacity Metrics Are Not Lag

`ConsumedCapacity`, `Count`, and `ScannedCount` measure request work per API, **not replica catch-up time**. Throttling/capacity affects pipeline delays, yet replication or visibility must be measured directly.

## 14. Search/Index Projections: Multi-Hop Latency

Suppose MongoDB is the source, an outbox emits events through a broker, and a consumer updates Elasticsearch.

```text
MongoDB source commit
       |
       | L1: outbox relay delay
       v
Event broker accepted
       |
       | L2: consumer backlog / processing
       v
Search index write ACK
       |
       | L3: search refresh / visibility
       v
_search returns new document
```

Latency until users **see the new copy in search** is roughly:

\[
L_{\text{visible}} \approx L_1 + L_2 + L_3 + L_{\text{network/queue}}
\]

This is a conceptual breakdown using aligned timestamps; stages can overlap, so never assume summing metrics with mismatched start/end points equals exact end-to-end latency.

### Track Three Checkpoints

1. **Outbox pending age:** committed events not yet relayed.
2. **Broker/consumer offset lag:** events in the broker not yet checkpointed by consumers.
3. **Search visible version:** document queryable with the expected `sourceVersion`.

Kafka offset lag, where used, is **unprocessed records/offsets per partition**, not automatically seconds of search lag. Consumer checkpoints may commit before or after indexing per policy; know whether checkpoints mean **read, processed, or durable**.

### Refresh Is Not Durability

In Elasticsearch/OpenSearch, an indexed document may not appear in `_search` before a refresh, even after the write ACKed. Search visibility differs from translog durability and replica recovery.

While the source of truth survives, a broken derived index can be rebuilt. If both outbox/event logs and changes are lost, rebuilding relies on source snapshots.

## 15. Separating Data Sources and Caches Architecturally

An API often traverses multiple layers:

```text
Mobile/Web
   |
   v
API Gateway / HTTP cache
   |
   v
Application
   |
   +---- Redis cache (may be stale)
   |
   +---- Database replica (may lag)
   |
   +---- Search/read model (may refresh late)
   |
   +---- Authoritative database write path
```

When users see stale data, do not immediately blame **database replication lag**. Causes may include:

- HTTP cache/CDN TTL has not expired.
- Redis invalidation was missed.
- A stale reader wrote v7 into Redis after the writer invalidated v8.
- Database secondary has not applied the write yet.
- Search projector lags or applied without refreshing yet.
- Client app retains unrefreshed local state.

**Root cause analysis must follow request traces** and versions at each hop to avoid fixing the wrong layer.

## 16. Putting Watermarks on Data to Tell Which Copy Is Newer

A practical aggregate design:

```json
{
  "_id": "ORD-1001",
  "tenantId": "T01",
  "status": "SUBMITTED",
  "version": 8,
  "updatedAt": "2026-11-14T09:00:00Z"
}
```

Where:

- `version` increments **inside the aggregate's transaction/conditional update**, never picked randomly by clients.
- `updatedAt` aids logging/UI, never used as sole ordering if clocks can skew.
- `tenantId` is bound from the authenticated principal on both writes and reads.
- Deletes may need **tombstones/deletion versions** so late events cannot resurrect documents.

### Versions Belong to the Same Entity

Version 8 of order A cannot be compared against version 5 of order B to judge cluster-wide replica catch-up. If multiple partitions need a shared watermark, use log positions, commit timestamps/vectors, or engine protocols.

### Source Versions Differ from HTTP Cache Versions

Caches may keep their own internal revisions. To compare freshness, propagate **`sourceVersion`** with intact source semantics rather than arbitrary sink-generated counters.

## 17. Read-Your-Writes via Session Tokens or Minimum Versions

A common pattern:

1. Write succeeds at the source, returning `orderId` and `version=8`.
2. Return a token to the client representing **the confirmed checkpoint**.
3. Client passes the token on the follow-up read request.
4. Backend reads only from a replica meeting that mark, waits within a bound, or falls back to an authoritative read path.

```text
WRITE order -> source ACK(version=8)
     |
     v
Client holds minVersion=8
     |
     v
GET order?minVersion=8
     |
     +--> replica has v8  -> return v8
     |
     +--> replica has v7  -> wait / pick another replica
                             |
                             +--> timeout -> fallback or UNAVAILABLE
```

### Tokens Are Consistency Hints, Not Access Credentials

Never let client-supplied `minVersion` **bypass authorization**. Clients can tamper with tokens; if tokens carry internal state or drive privileged routing, sign/verify them by design.

Verify read access for `tenantId/orderId` independently before returning data; `minVersion=8` grants zero right to read someone else's order.

### Never Compare `>=` Versions Across Different Histories

After delete/recreate under the same ID or an epoch shift, a higher version number might belong to another history. Where needed, bind tokens to **entity generation/epoch/namespace** and enforce monotonic versions that never reset against contract.

## 18. Java Example: Reading Replicas with a Minimum Version Watermark

Java 17 example for an API preserving **read-your-writes for one order**, independent of any specific NoSQL SDK:

```java
import java.time.Duration;
import java.util.Optional;

record VersionedOrder(
    String tenantId,
    String orderId,
    long version,
    String status
) {}

interface OrderReader {
    Optional<VersionedOrder> readReplica(
        String tenantId, String orderId
    ) throws Exception;

    Optional<VersionedOrder> readAuthoritative(
        String tenantId, String orderId
    ) throws Exception;
}

final class ConsistentOrderRead {
    private final OrderReader reader;

    ConsistentOrderRead(OrderReader reader) {
        this.reader = reader;
    }

    VersionedOrder readAtLeast(
        String authenticatedTenantId,
        String orderId,
        long minVersion,
        Duration maxReplicaWait
    ) throws Exception {
        if (minVersion < 0 || maxReplicaWait.isNegative()) {
            throw new IllegalArgumentException("Invalid version/wait");
        }

        long deadline = System.nanoTime() + maxReplicaWait.toNanos();

        while (true) {
            Optional<VersionedOrder> replica = reader.readReplica(
                authenticatedTenantId, orderId
            );

            if (replica.isPresent()) {
                VersionedOrder order = replica.get();
                if (order.version() >= minVersion) {
                    return order;
                }
            }

            if (System.nanoTime() >= deadline) {
                break;
            }

            Thread.sleep(25); // illustrative bounded wait
        }

        // Fallback path must carry appropriate read guarantees.
        return reader.readAuthoritative(
            authenticatedTenantId, orderId
        ).filter(order -> order.version() >= minVersion)
         .orElseThrow(() ->
             new IllegalStateException("Required version unavailable")
         );
    }
}
```

### Assumptions and Limits of This Example

1. Illustrates only **one aggregate with non-decreasing versions**. Does not handle tombstones, recreates, or multi-item transactions.
2. `authenticatedTenantId` must come from a trusted identity; `OrderReader` must filter authorization at the source.
3. `readAuthoritative` must actually use a path meeting the desired contract. If fallback also hits a stale replica, nothing is solved.
4. `Thread.sleep` polling explains the algorithm, **not ideal in high-load servlet/event-loop threads**. Production can use async waits, applied-watermark routing, or jittered backoff retries.
5. If the source cannot meet the watermark before the deadline, **never return stale data pretending it is fresh**. Return `503`, `409`, `PENDING`, or another explicitly specified response.
6. The code omits detailed network timeouts and cancellation; production SDKs need **end-to-end deadlines and retry policies**.

**Apps can avoid manual polling via native causal session/read-barrier APIs** when the engine provides them. Do not reinvent manual version tokens when a verified built-in feature fits.

## 19. Read Preference: Balancing Latency and Freshness

Common options:

| Read Strategy | Benefits | Risks/Costs |
|---|---|---|
| Authoritative leader/strong path only | Minimizes staleness per contract | Leader load, latency/availability loss on quorum loss |
| Nearest replica to client | Low latency, load distribution | May be stale |
| Sticky replica/session | Reduces some read regressions | Does not guarantee the replica received session writes |
| Replica + min watermark | Fast when caught up, blocks overly stale reads | May wait or fall back |
| Bounded staleness | Explicit staleness budget if supported | Must understand measurement and breach behavior |
| Quorum/strong read | Stronger guarantees within protocol scope | Coordination and latency |
| Read-your-writes token | Smooth post-write UX | Token/epoch/routing complexity |
| Eventual cache + authoritative confirm | Optimizes UI previews | Never use previews for final decisions |

Do not equate **nearest replica** with **freshest replica**. A network-close replica can lag farther behind in data due to apply load, I/O, or compaction.

## 20. Bounded Staleness: What Does "Max Lag X Seconds" Mean?

Target:

> 99% of order-list reads may lag no more than 5 seconds behind source commit time.

Measuring accurately requires:

- Reliable **`commitAt`** timestamps or source sequence numbers.
- Corresponding **`sourceVersion`** on the read path.
- A way to map versions to commit timestamps.
- Explicit rules for periods with **no new writes**.
- Measurement windows, percentiles, and timeout handling.

Never measure only:

```text
now() - replica.lastAppliedTimestamp
```

and call it read staleness, because that timestamp may reflect **when the last write occurred**, not real-time replication health. During idle periods, that difference grows endlessly even though the replica is 100% caught up.

### Properly Anchored Probe Example

```text
Source commits marker M42 at 10:00:00.000
Replica first returns M42 at 10:00:00.250

Visibility latency for M42 on this path = 250 ms
```

Do not infer every write in every partition always appears within 250 ms. Run many probes across tenants/shards and record the distribution.

### Percentiles Are Not Worst Cases

`p95 = 500 ms` means 95% of measured samples under that statistical method did not exceed 500 ms, **not that lag never exceeds 500 ms**. For permissions, inventory, or payments, decisions cannot rely on "95% fresh enough"; enforce guards at commit/authorization time.

## 21. Measuring Replication Progress with Synthetic Probes

When engines do not expose granular checkpoints, applications can write non-sensitive markers in authorized environments:

```json
{
  "_id": "probe:tenant-demo:run-20261114-001",
  "sourceVersion": 42,
  "emittedAt": "2026-11-14T09:00:00Z",
  "payload": "replication-probe"
}
```

Workflow:

```text
Probe writer:
  write marker M42 to source
  await ACK with chosen write concern
  record monotonic/controlled end time

Probe reader R1:
  repeatedly read marker from intended replica/index path
  record first time sourceVersion=42 visible

Probe reader R2:
  repeat on a different replica/region

Aggregator:
  correlate by probe ID and path
  calculate visibility delay distribution
```

### Important Notes

- **Probes are test data**; never embed PII or secrets.
- One tiny probe does not represent large documents, hot partitions, batch updates, or heavy queries.
- If a write routes to partition X, the probe measures **that path only**, not the entire cluster.
- Do not run probes at QPS high enough to induce lag or major cost.
- Across machines, synchronize clocks or measure via one controller with clear protocols.
- A probe can ACK and its read can time out; log **censored/timeout samples** too rather than cherry-picking successful probes.

### Full-Pipeline Probes Differ from Source Probes

To measure **database replica lag**, read markers directly from the replica. To measure **search projection lag**, send markers through the real `source → outbox/CDC → broker → projector → search` pipeline; never swap the two metrics.

## 22. Distinguishing Throughput, Backlog, and Lag

Suppose in one minute:

```text
Source writes:  3,000 events / minute
Replica apply: 2,000 events / minute
Backlog grows: 1,000 events / minute
```

If rates stay constant, the backlog grows indefinitely even while networking works. Approximate relationship:

\[
\Delta Q \approx (\lambda_{\text{in}}-\mu_{\text{out}})\Delta t
\]

Where:

- \(\lambda_{\text{in}}\): work arrival rate.
- \(\mu_{\text{out}}\): replica apply rate.
- \(Q\): backlog.

This is a simple queuing model. In reality, varying event sizes, batching, worker pools, and I/O limits cause rates to fluctuate.

### Catch-Up Scenario

```text
At T0: backlog 10,000 events
Source rate drops to 500 events/s
Current apply rate reaches 700 events/s

Net drain rate ~200 events/s
Estimated catch-up ~50 seconds if conditions hold.
```

**That is a scenario estimate**, not a real recovery promise. If apply rate drops during catch-up, recovery takes longer. If required log entries expired past retention, the replica needs a full resync rather than incremental catch-up.

### Never Diagnose by CPU Alone

Replica lag can grow due to:

- Network latency or bandwidth saturation.
- Contended apply threads/workers.
- Disk I/O and fsync/flush stalls.
- Compaction/GC pauses.
- Hot partitions or oversized documents.
- Bulk imports, index builds, snapshots.
- Lock/transaction contention.
- Retries/throttling.
- Replica reinitialization or topology changes.
- Slow downstream read-model services.

Low CPU can still hide high lag while waiting on disk/network; high CPU is not always the root cause.

## 23. Designing Dashboards Around Progress and Freshness

A good dashboard has at least **three layers**:

### Layer A — Replication Infrastructure

| Metric | What to Display |
|---|---|
| Replica role/state | Primary/secondary/initial sync/recovering |
| Received/appended/applied/durable positions | Gaps per replica and epoch |
| Reported lag time/bytes | Preserve exact engine units and definitions |
| Replication throughput | Bytes/s, entries/s per system capability |
| Repl network errors | Timeouts, disconnects, retries |
| Catch-up progress | Remaining logs/positions to apply |
| Retained log window | Whether enough history remains to replay |

### Layer B — Query Serving Health

| Metric | What to Separate |
|---|---|
| Strong read success/error | Whether contracts are met |
| Stale read rate | Observed rate of versions below requirement |
| Read-your-writes failures | Clients reading stale immediately after writing |
| Read fallback rate | Requests forced onto the strong path |
| Read barrier wait time | Time spent waiting for replicas to reach watermarks |
| p50/p95/p99 read latency | By API, region, and route |

### Layer C — Read Model / Event Pipeline

| Metric | Meaning |
|---|---|
| Outbox oldest pending age | Committed intents not yet relayed |
| Broker consumer lag | Backlog behind the broker |
| Projector processing time | Time to apply events |
| Search-visible `sourceVersion` | Newest checkpoint observable via search |
| Cache invalidation lag | Delay from source commit to invalidation |
| Reconciliation mismatch | Verified discrepancies |
| Dead-letter/replay backlog | Events needing intervention |

### Never Mix Metric Labels

For example, `redis_replica_ack_lag_seconds` and `order_search_visibility_lag_seconds` **do not measure the same clock**; taking `max()` and labeling it "replication lag" hides the real culprit. Keep names, units, scopes, and panels distinct.

### Avoid High Cardinality

Do not put `orderId` or email into Prometheus metric labels for every event. Use bounded dimensions: `cluster`, `replica`, `region`, `readPath`, `operationName`, tenant tier — keeping specific IDs in properly access-controlled logs and traces.

## 24. SLOs and Alerts: Anchored to User Impact

**Illustrative** targets:

```text
Authoritative order confirmation:
  Never confirm two reservations for the same seat.

Order history read-after-write:
  99.9% of post-ACK requests see at least the just-written version.

Catalog/search projection:
  99% of events become visible within 5 seconds.

Replica health:
  Applied lag p95 < 2 seconds under normal conditions.
  No replica loses enough logs to require unplanned resync.
```

These numbers illustrate the methodology, not default NoSQL SLAs.

### Alert on Trends, Not Just Point Snapshots

A replica at 3 seconds lag and **shrinking steadily** differs completely from one climbing 3 → 10 → 30 seconds. Alerts should track:

- Lag exceeding threshold continuously over a window.
- Significant upward lag slope.
- Time-to-overrun of log retention/oplog windows.
- Abnormal replica state transitions.
- Read errors, fallbacks, and user-visible staleness.
- Impact from repairs or initial syncs.

### When There Are No New Writes

Never alert "lag rising" simply because `now - lastWriteTime` grows on an idle cluster. Use **source-vs.-replica progress** metrics or meaningful heartbeats rather than treating last-event age as replication lag.

## 25. Runbook for Investigating High Replica Lag

### Step 1 — Scope the Issue

Ask:

- Is lag on one replica, one shard, one region, or cluster-wide?
- Is it **received**, **durable**, **applied**, or **visible** lag?
- Which APIs are impacted?
- Was there a recent failover, reshard, or bulk import?

### Step 2 — Check the Reference Source

Identify the current leader/authority, commit position, log epoch, and replica state. Never subtract offsets from two different log generations.

### Step 3 — Check the Receive Path

If `received` lags far behind `source appended`:

- Network/replication connections.
- Bandwidth/latency and packet loss.
- Source replication sender/backpressure.
- Firewalls/TLS or topology changes.
- Retries/reconnects and authentication conditions.

### Step 4 — Check the Apply Path

If the replica received data yet `applied` lags:

- Disk/fsync/compaction bottlenecks.
- CPU/GC/worker pool saturation.
- Index maintenance overhead.
- Large transactions or long-running operations.
- Sink throttling.
- Apply queues and checkpoint logic.

### Step 5 — Check Visibility

If applied is fresh yet clients still see stale data:

- Are reads hitting the right replica?
- Is there an HTTP/Redis cache in front?
- Has search refreshed yet?
- Is the client holding local state?
- Is the read API using an old snapshot/transaction?
- Are session tokens/monotonic read guarantees enabled?

### Step 6 — Assess Catch-Up Capacity

Compare source write rate, replica apply rate, and log retention. If backlog grows toward retention limits, escalate per procedure before losing incremental catch-up capability.

### Step 7 — Mitigate Safely

Engine-dependent options:

- Temporarily route freshness-critical APIs to the authoritative path.
- Stop serving strong reads from replicas below watermark.
- Shed heavy analytical read load off lagging replicas.
- Tune backlog/concurrency in a controlled manner.
- Throttle bulk ingest jobs if permitted.
- Scale resources or resolve network bottlenecks.
- Rebuild/resync the replica per runbook if required logs expired.

**Never delete WAL/oplog, force a secondary to become primary, or disable write-concern protections just to make lag graphs look prettier.** Doing so risks data loss or broken correctness.

### Step 8 — Verify Recovery

Measure:

- Replica caught up to the authoritative checkpoint.
- Read-after-write works per API contract.
- Zero rollbacks/duplicate side effects.
- Search/caches and projections converged.
- p95/p99 latency and error rates back within target.

Seeing a node turn "healthy" alone is insufficient.

## 26. Failover: Which Caught-Up Replica Can Become Leader?

In leader replication, electing a new leader must follow **election and committed-history protocols**, not simply picking the node whose timestamp is closest to `now()`.

```text
Primary P: committed through 105, appended 107
R1:        applied through 105
R2:        applied through 102
```

If P fails, protocols select candidates meeting freshness, term/epoch, and quorum rules. Writes **appended but uncommitted** may not survive into the final history.

### Do Not Equate Low Lag with Leadership Eligibility

A replica with a newer apply timestamp yet lacking quorum or holding a stale term can still be **ineligible** as leader. Conversely, a newly elected leader may still need to catch up/apply entries before serving reads.

### Criteria to Monitor

- Election term/epoch and current leader.
- Commit index or equivalent checkpoint.
- Candidate lag levels.
- Write ACK mode and timed-out requests.
- Rollback events.
- Write/strong-read unavailability windows.

**A write ACKed under a weak mode carries different risk from a majority-committed write.** Replication lag is a risk signal, while RPO assessment requires durability and commit rules too.

## 27. Deletes, Tombstones, and Late-Arriving Events

Lag is especially dangerous around deletes. Suppose:

```text
Product P10 v11: ACTIVE
Product P10 v12: DELETED

Search already processed DELETE v12.
Event UPDATE v11 arrives late.
```

If the projector writes unconditionally, it **resurrects** P10. One strategy keeps logical tombstones:

```json
{
  "_id": "P10",
  "sourceVersion": 12,
  "deleted": true
}
```

Event v11 is rejected as older than v12. Before purging tombstones, account for replay/event retention windows or add safeguards preventing old data from returning.

### Delta Events Are Harder Than Full-State Events

If events are `INCREMENT 1` or `DECREMENT 2`, rejecting older versions is not enough: missing one delta corrupts totals. You need **sequence gap detection**, dedup, replay, or ledger/source rebuilds.

Hence monitoring must track not just "how many seconds of lag," but also **missing events, out-of-order delivery, gaps, duplicates, and mismatches**.

## 28. Controlled Testing: Inducing Replica Lag and Verifying Freshness

Never inject network partitions, disk pressure, or crashes in production just to learn. Use **a lab with synthetic data**, proper permissions, and a rollback plan.

### 28.1. Setup

```text
Cluster: 1 primary + 2 replicas (if supported by engine)
Dataset: orders_demo
Initial state: version=1
Clients: writer, reader-primary, reader-R1, reader-R2
Telemetry: operationId, sessionId, route, version, invoke/complete
```

### 28.2. Baseline

1. Wait for replicas to catch up per engine metrics.
2. Write a new version at the source.
3. Await ACK under the defined write concern.
4. Read from each replica and record when the new version first appears.
5. Repeat many times to capture a distribution, not one data point.

### 28.3. Injecting Controlled Replication Delay in Lab

Introduce controlled latency/packet loss **between source and one replica**, or induce apply backlogs as supported by the test environment.

```text
Source P <---- normal ----> R1
Source P ---- delayed ----> R2

Reader A -> R1
Reader B -> R2
```

Compare:

- Source position vs. R2's received/applied position.
- R2 read results before and after catching up.
- Session regression frequency when switching R1 → R2.
- Fallback/timeout behavior when requesting `minVersion` higher than R2.
- Catch-up time after removing the fault.

### 28.4. Testing Failover Separately

To test primary loss, track **which writes ACKed**, under which ACK mode, and whether the new leader retains them. Never treat a clean process restart as proof of safety against disk or region loss.

### 28.5. Sample Results Table to Record

| Probe | Read Path | Source Version | First Visible Version | Visibility Delay | Finding |
|---|---|---:|---:|---:|---|
| M1 | R1 | 8 | 8 | 20 ms | Example: fast |
| M1 | R2 | 8 | 8 | 240 ms | Example: lagging replica |
| M1 | Search | 8 | 8 | 950 ms | Example: pipeline/refresh |

**Numbers above are illustrative only.** Report numbers as real system results only from verified logs and measurements.

## 29. Interpreting Results Without Over-Extrapolating

| Observation | Valid Conclusion | Cannot Conclude Immediately |
|---|---|---|
| Replica offset 500 bytes behind source | Replica lags in that offset space | Every read is 500 ms stale |
| Last applied timestamp 5m old, source idle 5m | Compare against current source progress | Replica is genuinely 5m behind |
| GSI returns v7, base table returns v8 | GSI lags or read paths sit at different points | Source lost the write |
| MongoDB majority write ACK, secondary returns v7 | That secondary may not have applied v8 per read mode | Majority write was fake |
| Redis `WAIT` returns 1 | One replica ACKed replication per command contract | Write fsynced on all replicas |
| Cassandra CL ONE returns stale | Read may have hit an un-updated replica | All quorum reads are stale |
| Search indexed yet query misses it | Likely refresh/visibility lag | Translog is corrupted |
| Probe lag p95=500ms | 95% of test samples under this method <= 500ms | No read ever exceeds 500ms |
| Worker lag trending down | Likely catching up | Zero errors or data gaps remain |
| Client timeout after write | Commit outcome may be unknown | Write definitely rolled back |

**Never remediate based on a confusingly named metric without reading its exact semantics.**

## 30. Writing a Testable API Contract

Instead of:

> The system always syncs data in real time.

Write:

```yaml
api: GET /orders/{orderId}
readPath: authoritative-or-version-checked-replica
scope: one order in authenticated tenant
minimumVersion:
  source: version returned by last successful write
  behavior: wait up to configured deadline, then fallback/error
onUnavailableFreshRead:
  response: UNAVAILABLE_OR_PENDING
  neverReturnStaleAsFresh: true
staleAllowed: false for confirmed write follow-up
metrics:
  - read_barrier_wait_duration
  - replica_fallback_count
  - required_version_unavailable_count
  - end_to_end_read_latency
```

This is a **sample contract**, not a library config file. It forces teams to answer:

- Which read path is authoritative?
- Which version measures freshness?
- Which token must clients pass?
- If replicas fall behind, what is returned?
- When is fallback allowed vs. erroring?

A catalog endpoint may tolerate bounded staleness without tokens; permission or reservation endpoints require stricter conditions.

## 31. When to Choose Strong Reads Instead of Trying to Shrink Lag

Not every invariant can be solved by "faster replication":

### Reservations and Inventory

Read replicas only serve **previews**. At confirmation time, use conditional updates/transactions at the authoritative source. Even with 1 ms average lag, a race window still exists.

### Payments

Never rely on an eventually consistent projection to decide whether a transaction was charged. Use ledgers, transaction IDs, idempotency, and authoritative state verification.

### Access Revocation

Do not wait for every cache and search index to converge before checking permissions; use authoritative ACL checks or fail-closed epoch/version guards per security SLA.

### Analytics Dashboards

May tolerate seconds/minutes of lag, yet need watermarks, dedup, reconciliation, and displaying "updated as of..." when users rely on figures.

### Displaying Newly Created Orders

Use session consistency or `minVersion` tokens to preserve read-your-writes without forcing every analytical query to be globally linearizable.

**Good design separates decision points that must be right immediately from read models that can converge later.**

## 32. Common Mistakes

| Mistake | Consequence | Better Approach |
|---|---|---|
| "Lag=0 means every read is always fresh" | Metric may measure `received` only while caches/search lag | Inspect `applied`/`visible` and full read paths |
| "Replica ACK means fsynced" | May only be received/applied in RAM | Read the engine's persistence policy |
| "Majority ACK means all replicas caught up" | Minority replicas can still be stale | Separate write ACK from read concern |
| "Lag of 100 offsets = 100 ms" | Unit mismatch | Use time metadata or probes |
| "Last write 10m ago means replica lags 10m" | Source may simply be idle | Compare source vs. replica progress |
| "Higher version is newer across all keys" | Per-aggregate versions are not globally comparable | Use proper scope/versioning |
| "Read nearest guarantees freshest" | Nearest replica can have an apply backlog | Route by watermark when needed |
| "Sticky session guarantees read-your-writes" | Pinned replica may still lack the write | Causal sessions/read barriers |
| "Increase TTL to make caches consistent" | Longer TTL increases staleness | Invalidation/versioned caching |
| "Quorums are always linearizable" | Timestamps, conflicts, failovers, read protocols matter | Check operation contracts |
| "Search misses it = source didn't commit" | Projector/refresh lag | Measure each hop |
| "Redis WAIT is a consensus quorum" | Only waits for replication ACK per command | Understand failover/durability |
| "Cassandra CL QUORUM is globally serializable" | Does not protect multi-partition transactions | Use LWT/transactions where suitable |
| "Green node after failover means data is right" | Rollbacks/read-model mismatches may exist | Compare histories and reconcile |
| "With no writers, lag grows forever" | Last-event age differs from progress gap | Use idle-safe progress metrics |
| "Fix lag by retrying infinitely" | Amplifies load, risks duplicate side effects | Backoff/idempotency/fallback |
| "Fix lag by dropping write concern" | Risks losing writes on failover | Keep invariants, scale capacity |
| "Testing one key proves all partitions" | Misses skew/hotspots | Probe across shards/tenants |
| "Probes saw zero errors = system is strong" | Probes do not cover all concurrent histories | Combine docs, fault injection, histories |
| "Stale read models can check permissions" | Leaks restricted data | Authoritative checks/fail-closed |

## 33. Practice Exercises

### Exercise 1 — Distinguishing Received vs. Applied

A replica reports:

```text
Leader committed = 1000
Replica received = 995
Replica durable  = 992
Replica applied  = 980
```

Compute the gap at each checkpoint, identify which number aligns closest with read-serving backlog, and explain why it cannot be converted directly to seconds.

### Exercise 2 — Caught-Up Replica with High "Lag Time"

Primary and secondary both have last-applied entry timestamp 10:00. Current time is 10:15 with zero new writes. A dashboard shows `now - lastAppliedTimestamp = 15 minutes` and fires a "15m replica lag" alert. Where is this measurement flawed? Which reference checkpoint should be compared instead?

### Exercise 3 — Majority Write, Minority Replica

P and R1 confirmed version 8; R2 remains at version 7. A user reads R2 and sees 7. Does this disprove the majority write? Propose a read policy that lets the user see 8 or wait.

### Exercise 4 — Read-Your-Writes

A client submits an order and gets ACK v8, then routes to replica v7. Design a session token, `minVersion` check, and fallback. What must never be used as proof of authorization?

### Exercise 5 — Monotonic Reads

A client reads version 9 from R1, then version 6 from R2. Assuming no delete/recreate or new write reverting versions, what session violation is this? How can sticky routing, watermarks, or read barriers help?

### Exercise 6 — Redis Offsets

`master_repl_offset=1,200,000`, replica offset 1,175,000. What is the offset lag? Why can you not say "25,000 ms lag"? What does `WAIT 1 1000` guarantee vs. not guarantee?

### Exercise 7 — MongoDB Oplog Retention

A replica sits at oplog position 4,200 while the source retains entries only from 5,000 onward. What blocks incremental catch-up? What operational checks should precede an initial sync/resync?

### Exercise 8 — Cassandra and Quorums

RF=3: two replicas hold the new update, one replica is stale. Compare observability when reading at `CL ONE` vs. `CL QUORUM`. Explain why `R+W>RF` alone does not prove linearizability under concurrent writes.

### Exercise 9 — DynamoDB GSIs

The base-table item is at v8, while a GSI query returns v7. Plan how to measure end-to-end GSI visibility delay. Why is `ConsumedCapacity` not a replication lag metric?

### Exercise 10 — Multi-Region

An app writes an order in Region A and reads in B. Occasionally B returns v7 after v8 ACKed in A. What facts about Global Tables/replication mode, read API, region, and write ACK type must be gathered before declaring a consistency bug?

### Exercise 11 — Search Pipeline

Illustrative timestamps:

```text
Source commit      10:00:00.000
Broker accepted    10:00:00.200
Consumer indexed   10:00:00.350
Search visible     10:00:01.100
```

Compute per-hop and total delays, and identify which stage to investigate first if the visibility SLO is 500 ms. Why is this not source database replication lag?

### Exercise 12 — Building a Synthetic Probe

Design markers with `runId/sourceVersion`, write to the source with a defined ACK, and read from two replicas and a search index. Which fields must be recorded to isolate which path lags? How do you avoid clock skew distortions and probe overload?

### Exercise 13 — Tracking Backlogs

Source emits 3,000 events/minute; replica processes 2,000 events/minute. How fast does the backlog grow per minute? If source later drops to 500 events/s, apply hits 700 events/s, and backlog is 10,000 events, estimate drain time assuming constant rates.

### Exercise 14 — Failover and Rollbacks

Primary ACKs a write under a weak mode and dies before secondaries receive it; the newly elected replica holds older data. Distinguish temporary stale reads from writes evicted from history after failover. Which signals separate them?

### Exercise 15 — Cache Stale-Write Race

Reader A reads source v7; writer commits v8 and invalidates cache; reader B populates cache with v8; reader A writes v7 last. Why is invalidation insufficient? Describe using `sourceVersion` and CAS to reject stale overwrites.

### Exercise 16 — Permissions and Stale Data

An ACL revocation committed at the source at 10:00, yet search does not update until 10:00:20. May users view restricted items based on search ACLs during those 20 seconds? Propose an authoritative permission-check path.

### Exercise 17 — Designing Alerts

Replica R1 has 3 seconds lag and is shrinking; R2 climbs 3 → 10 → 30 seconds over 5 minutes. Oplog retention has ~45 minutes left at current rates. Propose alerts and escalation order without relying solely on a static lag threshold.

### Exercise 18 — Post-Incident Reconciliation

After a network partition, the new leader holds version 20, an old replica holds 18, search holds 19, and cache holds 17. Identify the authoritative source per protocol, catch-up order, invalidation/rebuild criteria, and timed-out requests needing idempotency checks.

## 34. Quick Workflow for Designing Replica Reads

**Step 1 — Pick the access pattern.** Reading close to users, same-session read-after-write, or reading to make reservation decisions?

**Step 2 — Define required freshness.** Is staleness allowed; if so, up to how long and in what version/time unit?

**Step 3 — Choose the guarantee unit.** Single key/aggregate, partition, multi-key transaction, or event-driven read model?

**Step 4 — Choose the write ACK.** Where is commit acknowledged, across how many replicas, and is persistence required?

**Step 5 — Choose the read path.** Primary, secondary, nearest, quorum, session-aware, or authoritative fallback.

**Step 6 — Define progress checkpoints.** Received, durable, applied, visible; log epoch, `sourceVersion`, checkpoints, and comparison rules.

**Step 7 — Attach `requestId`/version.** Enables read-your-writes, idempotency, ordering, and auditing.

**Step 8 — Design lag monitoring.** Progress metrics, p95/p99 freshness, outbox/search/cache pipelines, and alerts approaching retained-log limits.

**Step 9 — Plan for slow replicas.** Bounded waits, path switching, transparent stale flags, or fail-closed rejection.

**Step 10 — Test failover and catch-up.** Test in isolated environments, measure recovery, and reconcile after connectivity returns.

## 35. Conclusion

**Replication lag** is not a single universal number across all NoSQL engines. It can mean a **log/offset** gap, an **applied position** gap, a **durable position** gap, a **timestamp delta between checkpoints**, or **observation delay on a derived read model**. Which metric applies depends on your replication model and the exact API path in use.

Key points to remember:

1. **Received differs from applied, applied differs from durable, and durable differs from search-visible.** Measure against the right checkpoint.
2. **A quorum-ACKed write does not mean all replicas caught up.** Reads from weaker replicas can still observe stale data.
3. **Low lag alone does not protect invariants.** Reservations, payments, and permission revocations need authoritative sources or matching consistency mechanisms.
4. **Read-your-writes and monotonic reads need explicit policies.** Session tokens, `minVersion`, read barriers, or smart routing preserve UX.
5. **Each engine exposes different telemetry.** MongoDB optime/oplog, Redis replication offsets, Cassandra repair/CL, DynamoDB base table/GSI, and search pipelines cannot be forced into one formula.
6. **Measure progress alongside user-observed freshness.** Node metrics, synthetic probes, versioned reads, traces, and SLOs complement each other.
7. **Prolonged lag turns into a recovery problem.** Once needed replay logs expire or failover alters authoritative history, resync/rebuild is required rather than simply waiting.
8. **Reconcile after incidents.** A replica turning green again does not prove caches, search, outboxes, and business side effects are consistent.

Instead of asking only **"how many seconds behind is the replica?"**, ask:

> "Up to which checkpoint has the replica **received, durably stored, applied, and made data servable**? Which **minimum version** does this read require? If not caught up yet, will the system **wait, reroute, or reject**, and how do we prove after failover that all valid acknowledgments remain honored?"

Answering those questions lets you manage replication and quorums based on **actual observable behavior**, rather than staring at a single lag chart or assuming all copies match immediately after an ACK.
