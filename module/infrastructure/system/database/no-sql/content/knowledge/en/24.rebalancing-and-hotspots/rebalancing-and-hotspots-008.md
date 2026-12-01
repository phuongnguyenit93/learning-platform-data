# Accessing Data While It Is Moving in NoSQL

## 1. The Problem: Balancing Shards While Users Still Read and Write

An order-management platform stores orders across three shards. Shard S1 is overloaded because many customers access the same data group. The system decides to **move a key range** holding orders for tenant `T01` from S1 to S3 to balance load.

While data is being copied, requests keep arriving:

```text
                         Client / API
                              |
                         Shard Router
                              |
                   +----------+---------+
                   |                    |
                   v                    v
              Source S1             Destination S3
           orders T01 v100            snapshot v95
                |                         ^
                +---- stream/copy --------+

User A: GET /orders/ORD-1001          -> where to read?
User B: PATCH /orders/ORD-1001        -> where to write?
User C: DELETE /orders/ORD-2002       -> how to handle while copy still exists?
User D: GET /orders?status=PAID       -> will orders be duplicated or missed?
```

Questions far more important than "is the copy done yet?" include:

- **Who currently holds write authority** for the keys being moved?
- Up to **which point** does the destination hold a snapshot, and how are post-snapshot writes synchronized?
- Can routers or application instances still hold **stale routing metadata**?
- What outcome can an in-flight request observe right at ownership handoff?
- Can reads during migration observe **stale data, new data, missing records, or duplicate records**?
- If source/destination crashes, can an **acknowledged write** be lost?
- When moving a hot key, is the hotspot actually solved or merely **relocated to another shard**?

Within the **Rebalancing and Hotspots** chapter of NoSQL, this lesson focuses on **live migration/resharding**: changing data placement without stopping the entire application by default, while preserving consistency boundaries, write authority, and recoverability.

## 2. What Operations Fall Under "Data in Motion"?

Not every movement operation is of the same kind:

| Operation | Goal | What easily affects requests |
|---|---|---|
| **Shard/chunk/range migration** | Move a key range from one shard to another | Stale routing, ownership handoff, retries |
| **Resharding** | Change the shard key or partitioning layout | Nearly any key may move; scans and dual data layouts |
| **Rebalancing** | Balance storage/QPS across nodes | Copy/streaming competes for I/O and network with requests |
| **Replica relocation** | Replace a node holding a replica | Read targets shift, replica catch-up |
| **Node bootstrap/decommission** | Add/remove nodes in the cluster | Token ownership/streaming and routing changes |
| **Search index/shard relocation** | Move index shards/replicas | Search routing, refresh, and query fan-out |
| **Hot partition splitting** | Subdivide or transfer ownership of an overheated slice | May require schema/key changes or aggregate restructuring |
| **Region evacuation** | Move data out of a failure domain | Lag, WAN latency, residency/DR policies |

Different systems call these steps `copy`, `streaming`, `bootstrap`, `relocation`, or `resharding`. The names vary, yet all raise the same question: **how are reads and writes served correctly while multiple locations temporarily hold representations of the same data?**

### "Having Two Copies" Does Not Mean "Having Two Owners"

During migration, it is normal for both S1 and S3 to hold document `ORD-1001`. **Physical copies** and **decision-making write authority** must be separated:

```text
S1: source copy, current write owner
S3: destination copy, not yet authorized to ACK writes independently
```

A safe system can keep multiple copies of data yet must enforce **one valid write authority** (or an explicitly defined multi-writer protocol strong enough for the invariants).

## 3. Three Invariants to Define Before Migration

### 3.1. Never Lose a Committed Write

If the API returned success under the write contract:

\[
ACK(w)\Rightarrow w\text{ belongs to history preserved across ownership transfer}
\]

This requires distinguishing writes that were **received**, **appended**, **committed**, and **durable**. Not every ACK carries the same guarantee; use the engine's proper write concern/consistency level.

### 3.2. Never Have Two Conflicting Authorities

In a single-owner mechanism for range `R`, within a single epoch:

\[
\operatorname{validOwners}(R,epoch)\le1
\]

During ownership transfer, copying can run concurrently, yet **the old and new owners must never both confirm conflicting writes** if invariants demand a single commit order.

### 3.3. Read Paths Honor Their Contracts

- **Strong/linearizable reads:** never return stale state violating real-time committed write order within the promised scope.
- **Read-your-writes:** the same session does not "lose" just-written results when requests switch shards.
- **Eventual reads:** may observe stale data within product-defined bounds; never pretend to be strong reads.
- **Cross-shard transactions/snapshots:** if the API promises a consistent snapshot view, preserve it across migration rather than returning disjoint records.

**Safe migration does not mean every request completes instantaneously**, but rather that every succeeding request upholds its promised guarantees. Some requests may have to wait, retry, redirect, or temporarily report unavailable.

## 4. Basic States of a Range Migration

Suppose key range `[1000, 2000)` moves from S1 to S3:

```text
                 +------------+
                 | PLANNED    |
                 +------+-----+
                        |
                        v
                 +------------+
                 | COPYING    | Source still accepts writes
                 +------+-----+ Destination is shadow
                        |
                        v
                 +------------+
                 | CATCHING_UP| Replay post-snapshot changes
                 +------+-----+
                        |
                        v
                 +------------+
                 | CUTOVER    | Transfer authority/routing atomically
                 +------+-----+ per protocol
                        |
                        v
                 +------------+
                 | VERIFYING  | Reconcile and watch old routers
                 +------+-----+
                        |
                        v
                 +------------+
                 | CLEANUP    | Purge source copy once safe
                 +------------+
```

**This is a conceptual model**, not the literal state machine of a specific product. A system may name steps differently, add checkpoints, or restart copying on failure. In each phase, define **owner, read path, write path, sync watermark, and resume behavior**.

### Behavior Table Across Phases

| Phase | Source S1 | Destination S3 | Router/Client |
|---|---|---|---|
| Planned | Current owner | Absent/preparing | Routes requests to S1 |
| Copying | Continues accepting valid writes | Receives snapshot; no independent write ACKs | Usually routes to S1 |
| Catching up | Continues accepting writes, emits change log | Replays up to watermark | Routes to S1 or per protocol |
| Cutover | Stops/forwards/rejects new writes by epoch | Becomes owner once preconditions hold | Refreshes routing / bounded retries |
| Verifying | May retain old copy for safe rollback/fallback | Serves primary traffic | Follows new metadata |
| Cleanup | No longer owner; cleans old data | Final owner | Never reads stale source via old routes |

These policies illustrate **one single-owner migration style**. Across Redis Cluster, Cassandra, MongoDB, or search shards, parallelism and redirect specifics differ.

## 5. The Snapshot Problem: Finishing the Old Copy Is Not Enough

Suppose at `t0` the source holds:

```json
{
  "_id": "ORD-1001",
  "status": "DRAFT",
  "version": 7
}
```

The copy job grabs snapshot v7. While copying runs:

```text
t0: S3 copies ORD-1001 v7
t1: Client UPDATEs ORD-1001 -> SUBMITTED v8 on S1, ACKed
t2: S3 copy job finishes
t3: Router cuts over to S3
t4: GET ORD-1001 from S3 -> DRAFT v7
```

Looking only at "100% of records copied," the system just **dropped an acknowledged write from the new read path**.

### Combining Snapshot With Ongoing Changes

A common approach:

1. Determine the **snapshot start point** and **corresponding log/CDC position**.
2. Copy records from a source snapshot with well-defined semantics.
3. Concurrently capture/stream new changes during the copy.
4. Replay post-snapshot changes in order, handling duplicates.
5. Verify the destination caught up to the **cutover watermark**.
6. Switch ownership only when the protocol guarantees **zero gap in captured writes**.

```text
                           Source S1
                              |
                   +----------+----------+
                   |                     |
                   v                     v
              Snapshot S0          Change log after S0
                   |                     |
                   v                     v
              Destination S3 <- replay/merge
                        |
                        v
               Applied through watermark W
```

If CDC starts **after** the snapshot was taken without a gap-free overlap mechanism, writes between those two points can be lost. Designs must respect **the engine's exact snapshot and checkpoint semantics**.

## 6. Progress Milestones: Copied, Received, Applied, Durable, Visible

A dashboard might report:

```text
Source committed log position = 12,080
Destination received          = 12,080
Destination durable           = 12,070
Destination applied           = 12,045
Destination visible           = 12,045
Copy progress                 = 100% by documents
```

This is **not enough** to shift all strong reads to S3. Destination received log up to 12,080 yet applied only up to 12,045; a read could return stale state.

| Milestone | Meaning | Does not prove on its own |
|---|---|---|
| `copied_count` | Snapshot records/bytes transferred | Caught up on post-snapshot writes |
| `received_offset` | Log arrived at destination | Persisted durably or applied |
| `durable_offset` | Persisted durably per target policy | Applied to read path |
| `applied_offset` | Changes applied to store | Search refreshes/caches converged |
| `visible_watermark` | Inspected read path sees up to here | Other paths are equally fresh |
| `committed_offset` | Position confirmed by authority | Destination automatically holds it |

### Never Subtract Offsets From Different Coordinate Systems

If a failover starts a new log term or resharding alters log identity, two offset integers may **no longer be directly comparable**. Tie checkpoints to `rangeId`, `migrationId`, and `epoch/term`, not bare integers.

### Systems Without a Single Linear Log

Cassandra-like replication or multi-partition pipelines may need **per-partition/token-range watermarks**, progress vectors, or key-level reconciliation; a simple single "global offset" does not exist.

## 7. Ownership and Routing Epochs: Preventing Dual Write Acceptance

Routers must know which shard owns a range:

```json
{
  "range": "[1000,2000)",
  "ownerShard": "S1",
  "epoch": 41,
  "state": "COPYING",
  "destination": "S3"
}
```

After cutover:

```json
{
  "range": "[1000,2000)",
  "ownerShard": "S3",
  "epoch": 42,
  "state": "ACTIVE"
}
```

**Epochs** (or generations) distinguish **new ownership** from stale metadata. Implementations may use terms, config versions, ownership generations, or token metadata.

### Fencing Rules

```text
Server receives WRITE(key, expectedEpoch=41)
Current owner epoch=42

=> Reject NOT_OWNER / STALE_EPOCH
   or forward per supported protocol
```

S1 **must stop ACKing writes as epoch 41's owner** once epoch 42 is established and servable at S3. If S1 keeps accepting uncoordinated writes:

```text
Client A stale route -> S1 -> UPDATE x=8 ACK
Client B new route   -> S3 -> UPDATE x=9 ACK
```

The system splits into two conflicting histories.

### Fencing Must Be Enforced, Not Just Logged

An `epoch=42` field works only if the server/coordinator **checks it atomically when accepting a write**. If the app reads the epoch in one step and writes in a separate step, routers/cutovers still race in between.

## 8. Cutover: Transferring Ownership Without Data Gaps

A conceptual algorithm for a single-writer range:

```text
Precondition:
  S1 owns range R at epoch E
  S3 is shadow destination

1. Start snapshot + capture all post-snapshot changes.
2. Copy snapshot to S3.
3. Replay changes on S3; continue serving writes at S1.
4. Enter a short write barrier/fencing handoff for R:
     - prevent new E writes from committing at S1
     - finish/resolve in-flight writes
     - determine final committed source position W
5. Apply all committed changes through W at S3.
6. Atomically publish new ownership R -> S3, epoch E+1
   according to cluster coordination protocol.
7. Enable S3 to accept writes/strong reads under epoch E+1.
8. Redirect stale clients from S1; monitor and verify.
9. Cleanup old data only after protocol permits it.
```

**This is pseudocode for required properties**, not literal commands to copy into MongoDB/Cassandra/Redis. Real engines reorder certain steps or use forwarding without completely pausing writes.

### Why Is a Barrier/Handoff Needed?

If the source commits a new write after the destination was verified caught up to W yet before S3 assumes authority, the destination immediately lacks that newest update.

```text
S3 caught up to W=100
S1 ACKs W=101
Router switches to S3 at W=100
=> W=101 temporarily vanishes from the new read/write path
```

Handoff must **lock or bound** writes across the ownership transition, or use a protocol strong enough to forward/replay them without allowing two independent owners.

### You Do Not Always Need to Pause the Entire Cluster

Barriers typically apply only to the **moving range or shard**, not freezing the entire database. Unrelated ranges keep serving normally.

However, if a transaction spans multiple ranges, the coordinator may wait on participants or retry when ownership changes.

## 9. In-Flight Requests: What Happens Right at Cutover?

Suppose an update starts on S1 before cutover and finishes after cutover:

```text
t0 Router epoch 41 -> S1
t1 S1 receives UPDATE R
t2 Coordinator starts cutover
t3 Metadata epoch 42 -> S3
t4 S1 returns response for UPDATE R
```

At least two valid interpretations exist depending on protocol:

1. **The update committed before the handoff barrier** and was included in watermark W replayed to S3; the response simply reached the client after metadata flipped.
2. **The update had not committed before the barrier**, so S1 must reject/redirect or resolve it as pending so the client can safely retry.

Never compare **response arrival time** against route-switch time to conclude a write was lost. Know the migration's **commit point and in-flight policy**.

### Responses and Retries Can Duplicate

```text
Client sends UPDATE operationId=OP-42 to S1
S1 commits, response lost
Router refreshes -> sends OP-42 to S3 again
```

If the update is `balance += 100`, executing twice corrupts state. Routing retries must carry an **idempotency key**, version/CAS, or operation semantics guaranteeing single business application.

### What Does a Timeout Mean?

A timeout may mean:

- Request never reached the owner.
- Old owner rejected due to stale epoch.
- Write committed yet ACK was lost.
- Destination is still catching up and queued/waited.
- Transaction is in-doubt while a participant shifted ownership.

**Never treat every timeout as "write failed, submit a brand-new request."**

## 10. Handling Routing Errors: `NOT_OWNER`, `MOVED`, `ASK`, `RETRY`

Routers or clients may hold stale metadata:

```text
Client metadata: R -> S1, epoch=41
Cluster current: R -> S3, epoch=42

Client -> S1: GET/WRITE key in R
S1 -> Client: NOT_OWNER(R, epoch=42, hint=S3)
Client -> metadata service: refresh route
Client -> S3: retry according to operation semantics
```

### Response Types to Distinguish

| Status | Meaning | What the client should do |
|---|---|---|
| `NOT_OWNER`/`STALE_EPOCH` | Request hit a node that no longer owns the range | Refresh route; retry only if outcome is uncommitted/guarded |
| `MOVED` in Redis Cluster | Slot owner permanently changed per Redis mechanics | Update slot cache and resend to the right node |
| `ASK` in Redis Cluster | Key/slot mid-migration; temporary redirect | Send `ASKING` handshake before next command; do not treat as permanent route change |
| `TRYAGAIN`/`RETRYABLE` | Transient state, possibly due to migration | Backoff, bounded retries |
| `UNAVAILABLE` | Cannot serve while meeting contract | Never return stale as fresh; return error/wait |
| `UNKNOWN_COMMIT` | Unclear whether write committed | Query `operationId` ledger; never blindly re-execute |

Names other than Redis's are **general conceptual labels**, not universal error codes across every NoSQL API.

### Preventing Redirect Loops

If S1 and S3 hold conflicting metadata, clients can bounce back and forth:

```text
S1 -> MOVED S3
S3 -> MOVED S1
...
```

Clients must cap redirect hops, track monotonically increasing epochs if supported, refresh from the metadata authority, and surface clear errors when cluster state is anomalous. **Never retry infinitely and trigger a request storm.**

## 11. Reads During Copy: Strong, Causal, and Eventual

### 11.1. Strong Reads

While S1 remains authoritative, strong reads should be served via the path preserving current freshness guarantees:

```text
GET key at epoch 41
    |
    v
S1 owner / authorized read protocol
    |
    v
Return current committed value
```

Never route strong reads to S3 merely because snapshot copy looks nearly done. S3 may still lack tail logs or lag behind the read barrier.

Post-cutover, S3 is owner; S1 must redirect, wait, or serve only **explicitly permitted stale reads**.

### 11.2. Read-Your-Writes

A client writes `ORD-1001` version 8 before migration and reads right after cutover:

```text
WRITE -> ACK version 8 at S1
Handoff -> S3 owner
GET -> minVersion 8
```

The backend must ensure S3 includes the ACKed write, or wait/fallback appropriately. Returning version 7 breaks both UX and the read-your-writes contract.

Mechanisms include `sessionToken`, `minVersion`, or read barriers if engine-supported. Tokens must bind to the right aggregate/epoch and are **never access-control credentials**.

### 11.3. Eventual Reads

An application may permit reading a slightly stale replica for a **catalog preview**. Yet responses must declare the read path and SLA staleness bounds. Never use stale reads to authorize ticket sales, inventory debits, payments, or permission revocations.

### 11.4. Do Not Equate Read Availability With Correctness

If an old server returns HTTP 200 with version 7 after the source committed version 8, it may be serving a valid **eventual read**, yet **must never count** as a successful strong read.

## 12. Writes During Migration: Single Owner, Forwarding, or Controlled Dual Writes

Common strategies include:

### A. Only Source Accepts Writes Until Cutover

```text
During copy:  Client -> S1 -> commit
                            |
                            +--> stream to S3
At cutover:  fence S1, finish replay, transfer owner
After:       Client -> S3 -> commit
```

Pros: clear single write authority. Trade-off: brief wait/barrier window at cutover.

### B. Source Forwards Requests to Destination per Protocol

After ownership shifts:

```text
Stale client -> S1
S1 verifies no longer owner
S1 forwards/redirects -> S3 (with stable operationId)
S3 commits under epoch=42
```

Forwarding must avoid loops and **never let S1 commit competing writes**. Preserve ID/idempotency metadata.

### C. Controlled Dual-Write / Dual-Replication

Some migration protocols dispatch each update to both source and destination during transition. **Never confuse this with two independent writes ACKed arbitrarily.**

If a system uses dual writes, it must provide:

- **One authoritative commit order**.
- Explicit replica success/failure handling.
- Retry/replay when one side fails.
- Idempotency/versioning preventing duplicate application.
- Barriers and fencing during ownership transfer.

The naive code below does not guarantee atomicity:

```javascript
await writeToS1(document);
await writeToS3(document);
return { ok: true };
```

If S1 succeeds, S3 fails, and the process crashes, the two stores diverge. Reversing the order still leaves a failure window. **You need a commit/recovery protocol**, not just `try/catch`.

## 13. Updates, CAS, and Versions During Movement

A useful pattern stores a version on the aggregate:

```json
{
  "_id": "ORD-1001",
  "tenantId": "T01",
  "status": "DRAFT",
  "version": 7
}
```

Client performs a conditional update:

```javascript
db.orders.updateOne(
  {
    _id: "ORD-1001",
    tenantId: "T01",
    version: 7
  },
  {
    $set: { status: "SUBMITTED" },
    $inc: { version: 1 }
  }
);
```

The version condition blocks **lost updates** on the valid owner. During migration, alongside data versions, you also need **ownership epoch/routing validation** in the engine/router.

### Data Version Differs from Metadata Version

| Version type | Example | Purpose |
|---|---|---|
| `order.version=8` | Aggregate version | CAS, ordering, stale read detection |
| `range.epoch=42` | Ownership version | Fencing stale owners/routers |
| `migrationId=M7` | Single move identifier | Tracing checkpoints, retries, cleanup |
| `logPosition=12080` | Stream/commit watermark | Catch-up and handoff |
| `schemaVersion=3` | Document/event format version | Correct schema transformation |

Never use `order.version` to infer the whole shard finished copying, and never use `range.epoch` as an order's document version.

### Non-Idempotent Operations

```text
INCREMENT inventory by -1
APPEND item to array
CHARGE payment
```

cannot be retried unconditionally after timeouts. Solutions depend on the target: durable operation ledgers, conditional state transitions, unique request IDs, or provider idempotency keys; even a smart router cannot automatically fix semantic duplicates for every operation.

## 14. Deletes and Tombstones: Deleted Data Can Resurrect

Example:

```text
t0 S3 snapshots Product P10 v11 ACTIVE
t1 S1 DELETEs P10 at v12, ACKed
t2 S3 still holds snapshot P10 v11
t3 Cutover
t4 Query S3 -> Product P10 reappears
```

If a pipeline copies only live records without carrying **deletion info**, S3 can resurrect deleted records.

One way to represent versioned deletes:

```json
{
  "_id": "P10",
  "sourceVersion": 12,
  "deleted": true
}
```

Migration/replay must apply deletes in version order; a late v11 update must never overwrite a v12 tombstone.

### TTLs Also Generate Deletes

A record expiring mid-snapshot/copy may be gone at the source while surviving at the target if TTL metadata is dropped or expiration rules differ.

For TTL-managed data, verify:

- Is TTL measured from creation, last update, or an absolute timestamp?
- Does the snapshot preserve **`expiryAt`** or accidentally reset TTL from copy time?
- How are deletions/expirations logged or interpreted at the destination?
- After rebalancing, could records live longer or vanish prematurely?

**Never count rows alone to verify correctness**; verify values, versions, delete states, and expiry semantics.

## 15. Unique Constraints While Shards Relocate

If a business rule enforces unique usernames per tenant, sharding typically uses a unique index or an explicitly owned guard/registry.

During range migration, risk arises:

```text
Old router -> S1: claim username anna
New router -> S3: claim username anna
```

If both shards think they hold claim authority, two owners can emerge. Thus migration must preserve:

\[
\operatorname{claimAuthority}(tenantId,usernameKey)\text{ is singular}
\]

via the epoch transfer protocol.

Local unique indexes on S1 and S3 **do not automatically enforce global uniqueness** if routing can split identical claim requests across two write-accepting nodes.

### Protections

- Route all claims for the same business key to one authority and transfer authority with fencing.
- Use a unique-key registry with its own migration workflow.
- Use engine-supported sharded unique indexes/transactions matching shard-key constraints.
- When ownership transfer is uncertain, **never return two successful claim ACKs**.

## 16. Multi-Shard Transactions While a Participant Migrates

Suppose a transfer spans two accounts on S1 and S2:

```text
Transaction T
  Debit A on S1 (range R migrating to S3)
  Credit B on S2
```

While T is open, range R switches owners. The system must resolve:

- Under which epoch did T read/write on the old owner?
- Where were prepare/lock/commit decisions recorded?
- Did the destination receive all pending/committed transaction state?
- If the coordinator times out, did T commit or abort?
- Can client retries execute the transfer twice?

### Handoff and Transaction Coordinators

Systems supporting distributed transactions may pause migration briefly, drain in-flight transactions, abort/retry conflicting transactions, or transfer transaction state alongside the range. **Exact behavior depends on engine and version.**

There is no reason to assume a simple router refresh makes a transaction half-written on S1 finish cleanly on S3.

### 2PC Is a Protocol Choice, Not Magic

In a 2PC flow:

```text
T -> PREPARE S1, PREPARE S2
Coordinator -> decides COMMIT/ABORT
Participants -> apply decision
```

Migration must respect participant rights and durable decisions. If a node dies or partitions during prepare, transactions can block/`in-doubt`; never assume timeout equals abort.

Cross-shard database transactions **do not atomically commit** external side effects in email providers, Kafka, or Redis unless they participate in a supported protocol. Cross-service workflows need outboxes, idempotency, and sagas as required.

## 17. Range Scans, Pagination, and Cross-Shard Queries Risk Missing/Duplicate Records

Not every request is a `GET by primary key`. An admin page may run:

```text
GET /orders?tenant=T01&createdAfter=...
ORDER BY createdAt
LIMIT 100
```

While S1 copies to S3, a fan-out query might:

1. Read 100 records from S1 before cutover.
2. Router refreshes; the next page reads from S3.
3. Several records switch owners between the two reads.

Result: **duplicates, missing records, or unstable page ordering** if the API lacks proper snapshot/pagination semantics.

### Example: Offset Pagination Meeting Movement

```text
Page 1 on old layout: OFFSET 0 LIMIT 100
Migration + concurrent inserts/deletes
Page 2 on new layout: OFFSET 100 LIMIT 100
```

Offsets tie to positions in a **shifting sorted set**, failing to guarantee each record is visited once.

### Viable Designs

- **Keyset/cursor pagination** over a stable sort key such as `(createdAt, orderId)`.
- **Snapshot timestamps/read transactions** if supported by the engine/API across the query scope.
- Cursors carrying **layout epoch/version** and protocol-safe resume logic.
- Client/aggregator deduplication by `_id` when distributed queries permit.
- Explicit handling of deletes/tombstones, sort tie-breakers, and new inserts.
- When an exact point-in-time export is required, run over a **consistent snapshot**, not merely "GET page by page until empty."

### Keyset Pagination Does Not Automatically Guarantee a Snapshot

Keyset pagination prevents many offset shifts, yet if records change sort keys, get deleted, or appear mid-pagination, anomalies still occur. APIs must declare whether they paginate **live data** or a **fixed snapshot**.

## 18. Secondary Indexes, Caches, and Search During Migration

One shard often feeds multiple structures:

```text
Authoritative document
   |
   +--- local secondary indexes
   +--- materialized views
   +--- Redis cache / invalidation
   +--- CDC / outbox events
   +--- external search index
```

### Internal Secondary Indexes

When a document changes shards, the engine must maintain/rebuild corresponding indexes per its migration protocol. If destination indexes are not ready when routers direct new queries there, queries return incomplete results or slow down.

Never copy a collection via ad-hoc script while forgetting indexes/collations/constraints and declare cutover complete.

### Redis Cache

Caches may hold data **independent of shard location**:

```text
cache key = order:ORD-1001
value = {status: "DRAFT", version: 7}
```

If source updates to v8 and migration cuts over, cache may still hold v7. Use invalidation/version CAS/read barriers—not just shard-routing updates.

If cached values also embed **node addresses/owner shards**, long TTLs keep sending requests to the old node.

### Search Read Models

Elasticsearch/OpenSearch have their own routing/index relocation and often ingest via CDC. Search lag **is not synonymous** with source shard migration lag. Track source commits, projector checkpoints, and search visibility separately.

### Avoid Duplicating Business Events During Copy

If migration replays every copied document as a "Created" event instead of separating snapshot/backfill from business events, downstream consumers may **send emails or charge cards twice**. Snapshots rebuild state; business events carry distinct side-effect semantics.

Tag records with `migrationId`/`sourceVersion` and separate state materialization pipelines from side-effecting event streams where appropriate.

## 19. Hotspots: Moving Data Does Not Guarantee Moving Load Away

A shard can be hot due to:

- **Storage hotspot:** one shard holds too much data.
- **CPU/I/O hotspot:** heavy queries/compaction/index maintenance.
- **Partition hotspot:** many requests hitting one partition/range.
- **Single-key hotspot:** one key like `inventory:SKU-P10` updated nonstop.
- **Skewed tenants:** one tenant driving most workload.
- **Temporal hotspot:** all writes hitting the newest window of ascending keys.

Moving a large chunk can fix storage skew, yet will not cure **single-key write contention**.

### Example: Moving Heat from S1 to S3

```text
Before:
  S1 CPU 95%, hot key K = 20k writes/s
  S3 CPU 30%

After moving K:
  S1 CPU 30%
  S3 CPU 95%, hot key K still 20k writes/s
```

We merely **changed the address of the bottleneck**.

### When One Key Cannot Be Split Directly

Business-dependent options:

- Coalesce updates via batching/aggregation.
- Use sharded counters when arithmetic permits and summing is acceptable.
- Allocate quotas/escrow when a bounded counter is required.
- Shift from single-key fan-in to append-only event logs + aggregators.
- Cache read-heavy items with controlled invalidation.
- Reduce contention via streamlined state machines/conditional writes.
- Split fields not needing shared atomicity out of the hot aggregate.

Never **shard a unique key** into independent write owners while still requiring "only one person holds the seat" or "never oversell stock." Load splitting must preserve business decision boundaries.

## 20. Migration Cost Competes With Live Traffic

During copy/streaming, both source and destination bear extra load:

```text
Source:
  foreground reads/writes
  snapshot scan
  log capture
  network send

Destination:
  normal traffic
  bulk import/index build
  replay/compaction
  validation
```

### Resource Budgets

| Resource | If migration overuses it | Symptom |
|---|---|---|
| Disk I/O | Foreground queries starved of I/O | p99 latency spikes |
| Network bandwidth | Replication/client traffic congested | Timeouts, growing lag |
| CPU | Serialization/compression/index builds | Throughput drops |
| Memory | Buffers/caches evicted | GC/evictions, cache misses rise |
| WAL/oplog retention | Backlog outruns log retention window | Migration must re-snapshot |
| Database locks | Cutover/transactions block each other | Queueing, aborts/conflicts |
| Router metadata service | Many nodes refresh simultaneously | Control-plane overload |

### Traffic Throttling

You can:

- Cap copy MB/s or IOPS.
- Move ranges/batches incrementally with checkpoints.
- Avoid launching multiple huge migrations concurrently.
- Throttle back whenever foreground p99 breaches SLO.
- Prioritize log-tail replay to prevent losing catch-up ability.
- Schedule during off-peak hours while still testing under realistic peak conditions.

**Faster bulk copy does not automatically mean shorter cutover**: if bulk copy starves log-tail replay so backlog balloons, the destination may never catch up for cutover.

## 21. Calculating Catch-Up Time and Estimation Limits

Suppose the source generates new changes at:

\[
\lambda = 40\text{ MB/s}
\]

The destination replays at:

\[
\mu = 55\text{ MB/s}
\]

With an initial backlog $Q_0=3000\text{ MB}$, net drain rate is roughly:

\[
\mu-\lambda=15\text{ MB/s}
\]

If rates stay steady with zero overhead:

\[
T_{\text{catch-up}}\approx\frac{3000}{15}=200\text{ s}
\]

This is an **illustrative estimate only**. In practice:

- Change-log size differs from compressed document bytes.
- Replay can trigger heavy index updates.
- Write rates may climb during peak hours.
- Destination may hit compaction or I/O bottlenecks.
- Cutover also needs barrier/metadata coordination.

If $\mu\le\lambda$ persists, backlog **never shrinks**, so waiting longer never catches up. Lower write rates appropriately, provision more apply capacity, split the migration, or change strategy.

## 22. Reading/Writing With Stale Router Metadata

With many app instances, metadata caches update at different times:

```text
Metadata authority: R -> S3 epoch=42
App A cache:        R -> S1 epoch=41
App B cache:        R -> S3 epoch=42
```

A correct system cannot rely on "every app refreshes routing simultaneously."

### Desired Protocol

1. Routers attach routing version/epoch to requests where supported.
2. Old shard detects it no longer owns the range.
3. Returns redirect/not-owner or forwards per protocol.
4. Client refreshes routes and retries with bounds, **keeping the same operation ID**.
5. If an earlier write outcome is ambiguous, query the idempotency ledger/status rather than blindly replaying.

### Never Hard-Code Shard Addresses in Business Data

Avoid persisting as long-term truth:

```json
{
  "orderId": "ORD-1001",
  "physicalShardAddress": "10.0.0.11:27017"
}
```

if data can migrate. Stable identifiers like `orderId` or logical partition keys should resolve through mutable routers/metadata.

If locations are cached, enforce **versions/TTLs/invalidation and redirect handling**—never treat them as permanent business keys.

## 23. Java Example: Retrying Across Route Changes While Preserving Idempotency

The Java 17 snippet below illustrates a client adapter. It is **not an SDK for any specific database**.

```java
import java.util.Objects;

record Route(String shardId, long epoch) {}
record WriteCommand(
    String tenantId,
    String orderId,
    String operationId,
    long expectedVersion,
    String newStatus
) {}
record WriteResult(
    String orderId,
    long newVersion,
    String operationId
) {}

interface RouteDirectory {
    Route lookup(String tenantId, String orderId) throws Exception;
    void invalidate(String tenantId, String orderId);
}

interface ShardTransport {
    // Requests must be fenced by owner epoch on the server.
    // operationId must be DURABLY deduplicated at the authority.
    WriteResult update(
        Route route, WriteCommand command
    ) throws NotOwnerException, UnknownCommitException, Exception;
}

final class NotOwnerException extends Exception {}
final class UnknownCommitException extends Exception {}

final class RoutedOrderWriter {
    private final RouteDirectory directory;
    private final ShardTransport transport;

    RoutedOrderWriter(
        RouteDirectory directory,
        ShardTransport transport
    ) {
        this.directory = Objects.requireNonNull(directory);
        this.transport = Objects.requireNonNull(transport);
    }

    WriteResult update(WriteCommand command) throws Exception {
        // operationId is derived once per logical request,
        // never generate a new ID on every NOT_OWNER.
        if (command.operationId() == null) {
            throw new IllegalArgumentException("Missing operationId");
        }

        for (int attempt = 0; attempt < 3; attempt++) {
            Route route = directory.lookup(
                command.tenantId(), command.orderId()
            );

            try {
                return transport.update(route, command);
            } catch (NotOwnerException stale) {
                directory.invalidate(
                    command.tenantId(), command.orderId()
                );
                // Per contract: NOT_OWNER is returned when the server
                // has NOT committed the request under this route.
                // Only then retry against the new route.
            } catch (UnknownCommitException unknown) {
                // Ambiguous outcome: must inspect the operation ledger/status;
                // NEVER silently re-execute as a new request.
                throw unknown;
            }
        }

        throw new IllegalStateException(
            "Could not resolve current shard owner"
        );
    }
}
```

### Non-Negotiable Conditions

- `NotOwnerException` must strictly mean **the request did not commit on this node**; if errors can follow commit, treat as `UnknownCommit`.
- `operationId` prevents duplicates only if **the server persists a durable idempotency table/ledger** within the authority and recovery scope.
- `expectedVersion` provides aggregate CAS; it does not replace `epoch` guarding ownership.
- Production code needs bounded retries, backoff/jitter, and overall request deadlines; the example is simplified for clarity.
- `tenantId` must be authenticated from the principal; never trust raw client input to cross tenant/shard boundaries.
- Map real SDK exceptions accurately for your topology. Never translate arbitrary network errors into `NotOwner`.
- For multi-key transactions, retrying individual writes breaks atomicity; retry/resolve **the entire transaction** per coordinator contract.

This separates **routing errors known safe to retry** from **ambiguous write outcomes**, a distinction vital while data changes owners.

## 24. MongoDB: Chunk Migration, Balancer, and Resharding

MongoDB sharded clusters use routing metadata to map shard-key ranges to shards. In proper deployments, `mongos` routes requests, and the **balancer/chunk migration** moves ranges across shards.

### During Range Movement

Verify behavior for your exact MongoDB version:

- Data copy from donor to recipient.
- How ongoing donor mutations are tracked/caught up.
- Ownership metadata transition preconditions.
- How `mongos` detects stale metadata and retries requests.
- Effects on transactions, indexes, and long-running queries.
- Timing/constraints of commit-migration and orphan-range cleanup.

MongoDB handles much of this internally via cluster protocols; **applications should not bypass routers to hit old shards directly** if expecting official migration semantics.

### Distinguishing Chunk Balancing from Resharding

- **Chunk/range migration:** moves a key range across shards within the existing layout.
- **Resharding:** changes the shard key; data redistributes under a new layout with distinct phases and constraints.

Admin commands and limits depend on version. Never assume that because the balancer moves chunks online, every resharding workflow runs with **zero blocking/latency at every stage**.

### Read/Write Concern and Sessions

Writes committed under proper write concern differ from locally ACKed writes that face different failover risks. Causal sessions, transactions, and read concerns have explicit scopes; migration does not automatically make arbitrary secondary reads linearizable.

When an application needs read-your-writes after updates, use driver sessions and read/write options per **MongoDB's contract**, rather than relying on "chunk copy reached 100%."

### Indexes and Shard Keys

When shard keys interact with uniqueness or query routing, migration/resharding must preserve supported index constraints. Never assume a plain email unique index is global across every sharded collection; uniqueness scope depends on the shard key and engine rules.

### Operational Signals

Monitor operation/migration status, balancer activity, shard distribution, router stale-metadata retries, read/write latency/errors, resource utilization, replication lag, transaction aborts, and orphan cleanup **using your exact version's tooling**.

## 25. Redis Cluster: `MOVED`, `ASK`, and Slot Migration States

Redis Cluster routes keys via **hash slots**. When a slot migrates from node A to B, cluster-aware clients must handle specific responses.

### `MOVED` Is a Permanent Redirect

Illustrative flow:

```text
Client -> A: GET key
A -> Client: MOVED <slot> B
Client refreshes slot map
Client -> B: GET key
```

`MOVED` signals that hash slot ownership changed in cluster topology. Clients update their slot routing table.

### `ASK` Is a Temporary Migration Redirect

While a slot is `MIGRATING` on source and `IMPORTING` on destination, requests may be steered temporarily via `ASK`:

```text
Client -> A: command for key in moving slot
A -> Client: ASK <slot> B
Client -> B: ASKING
Client -> B: command
```

**Never permanently update the slot map upon receiving `ASK`**; it differs from `MOVED`. Standard Redis Cluster client libraries handle this handshake automatically.

### Key Presence and Concurrent Requests

During migration, a key may reside on source or already have moved to destination; redirect behavior follows Redis Cluster slot/key state rules. Clients must never query both nodes and pick "whichever has the newer timestamp."

### Multi-Key Operations

Redis Cluster multi-key operations face restrictions when keys sit in **different hash slots**, and during resharding some commands may receive retryable errors even within one slot. When business logic needs atomic multi-key ops, inspect **hash tags, slot co-location, and command specs**.

```redis
MGET {cart:123}:summary {cart:123}:items
```

This uses a hash tag to share a slot when keys are named accordingly, yet **sharing a slot does not create a cross-system transaction with MongoDB/Kafka**.

### Never Copy Keys by Script and Manually Flip Slots

Slot migration must use supported Redis Cluster mechanics to preserve metadata/redirects/TTLs and key state. A standalone `DUMP/RESTORE` script does not handle concurrent writes, client routing, or safe cutover.

## 26. Cassandra/ScyllaDB: Token Ranges and Streaming During Bootstrap/Decommission

In token-partitioned wide-column systems, adding/removing nodes shifts **token range ownership**. Data streams between replicas per token/replication-factor rules.

### Questions to Ask

- Which **bootstrap/normal** state is the new node in?
- Which token ranges are changing ownership?
- What are the configured replication factor and consistency levels?
- Which replicas is a coordinator targeting for reads/writes?
- Are hints, repairs, and streaming keeping up with new mutations?
- Is the old node safe to decommission yet?

There is no single cluster-wide primary log like primary/secondary models, so do not paste the previous section's "S1 is sole write owner" diagram onto every Cassandra setup.

### Consistency Levels and Migration

In Cassandra, read/write correctness during topology changes depends on **replica placement/topology transition protocols, CL, hints/repairs, and failure modes**. For instance, reads at `ONE` can return older replicas, while `QUORUM` has different semantics; **never assume `QUORUM` equals a global linearizable transaction**.

### Streaming Does Not Replace Repair

A newly bootstrapped node receiving snapshots/streaming may miss concurrent updates or lack keyspace-wide consistency until anti-entropy/repairs complete per engine procedures.

Monitor `nodetool status`, `nodetool netstats` or version-supported telemetry, streaming metrics, dropped messages, pending compactions, repair status, and read/write latencies.

### CQL `BATCH` Is Not a "Cluster Lock"

`BEGIN BATCH ... APPLY BATCH` has specific semantics (mostly atomicity within/across partitions via batchlog) yet does not provide a general distributed serializable transaction across partitions. If migration touches a cross-partition invariant, evaluate LWT, partition design, or workflows/ledgers.

## 27. DynamoDB: Scaling and Internal Partition Movement

DynamoDB is a managed service; applications do not directly control **internal partition movement** or see low-level copy steps as in self-managed MongoDB/Cassandra.

What can be managed at the application layer:

- Design partition keys that distribute load well.
- Use conditional writes/transactions matching invariants.
- Monitor throttling/consumed capacity/latency.
- Avoid hot partitions and key-skewed access patterns.
- Separate base tables, GSIs, and Streams/consumers.
- When performing application-level migrations across **tables or regions**, design checkpointed copy + CDC/outbox + cutover.

### Internal Movement vs. Application Migration

DynamoDB rebalancing physical partitions internally does not require manual shard-router edits. However, actively moving records between **two tables**, changing logical partition keys, or copying to another region is an **application-level migration** carrying uniqueness, concurrent-write, TTL, stream, and rollback requirements.

### GSIs Are Not Authorities for Uniqueness Grants

During layout transitions, GSIs may lag behind base writes. Never treat `Query GSI returns no email` as authority to create a user when uniqueness is mandatory. Use guard keys/conditional writes or supported transaction APIs.

### Global Tables and Multi-Region

When shifting traffic across regions, verify the deployment's consistency mode and conflict semantics. An ACKed write in Region A does not mean it is immediately visible in Region B across all modes. If accounts/seats require a single authority, design routing/coordination accordingly instead of relying on eventual replicas.

## 28. Elasticsearch/OpenSearch: Relocation and Query Visibility

Search clusters also allocate **primary/replica shards** and relocate/recover them when balancing or replacing nodes.

Distinguish:

- **Storage recovery/relocation:** moving index shard data between nodes.
- **Search refresh:** making new documents visible to `_search`.
- **Source-to-search projection lag:** propagating changes from the source DB to the search index.

These three timelines can differ completely.

### Queries Running During Shard Relocation

Query coordinators may locate servable shard copies, retry sub-queries, or report partial failures per config/contract. **An HTTP 200 search response does not automatically mean every shard returned data** if partial results are enabled; inspect shard-failure metadata in responses.

### Rebuilding Indexes vs. Relocating Shards

When building a new index layout from a source DB:

```text
Source snapshot -> search_v2
CDC updates     -> search_v2
Catch up        -> watermark W
Switch alias    -> search_v2
```

ensure zero gap between snapshot and CDC and prevent older events from overwriting newer ones. An API-supported index alias switch cuts over queries cleanly, yet **does not automatically synchronize** the source DB or external caches.

## 29. Cross-Region Movement and Data Residency

Moving data across regions/datacenters involves more than bandwidth:

- High RTT slows replay and cutover.
- Egress costs can be substantial.
- Encryption in transit and key management must remain intact.
- Data residency or contractual policies may forbid copying certain fields across regions.
- The target region's read replicas/GSIs may still be warming up.
- Post-cutover rollback must account for new writes existing only in the target region.

### Regional Cutover Needs Clear Ownership

```text
Before: Region A authoritative
During: Region B shadow/replay
After:  Region B authoritative with new epoch
```

Never let two regions accept independent writes on the same key if business logic requires one authoritative order without a compatible multi-writer protocol.

### Rollback Is Not Just Flipping DNS Back

If Region B accepted new writes after cutover, swinging traffic back to Region A without replaying those writes loses client-visible data.

**Rollback requires a data plan**, not merely a routing change.

## 30. When Migration Fails: Resume, Rollback, or Rebuild?

A migration state machine needs failure paths:

```text
COPYING
  |
  +-- network failure -> pause/retry from checkpoint
  +-- source log expired -> resnapshot/rebuild
  +-- bad checksum -> repair/re-copy

CATCHING_UP
  |
  +-- replay lag grows -> throttle/tune/abort plan

CUTOVER
  |
  +-- coordinator unavailable -> follow in-doubt protocol
  +-- stale routers -> redirect/refresh/fence

POST-CUTOVER
  |
  +-- destination failure -> failover/recovery per new authority
  +-- need rollback -> replay new writes before transferring back
```

### Before Cutover

In single-owner designs, the source remains authoritative, so you can **discard the destination's shadow copy** and retry later. Clean up migration state properly without accidentally deleting source data.

### Right at Cutover

Ownership state may appear ambiguous to some clients/workers. **Never guess the owner by intuition or wall-clock time**—consult coordinator authority/term/epoch metadata.

### After Cutover

Destination has already accepted new writes. Rollback is safe only when:

- Every ACKed write on destination is accounted for.
- Ownership transfers back with a new epoch and fencing.
- Handoff creates zero data-loss gap.
- Reads/writes returning to the old source still honor the contract.

Never treat "the source still has an old copy" as an immediately usable consistent backup.

## 31. Post-Move Reconciliation: Row Counts Are Not Enough

A migration might report:

```text
Source count:      1,000,000
Destination count: 1,000,000
```

yet still be corrupt if one record is missing and another duplicated, or if a record's version rolled backward.

### Checks to Consider

| Check type | Example |
|---|---|
| **Key coverage** | Every key in range exists at destination |
| **No extra records** | No out-of-range keys copied by mistake |
| **Version alignment** | Destination versions match source at same watermark |
| **Deletes/tombstones** | Deleted records did not resurrect |
| **TTL/expiry** | Lifetimes not unintentionally extended |
| **Value checksums** | Hash of schema-normalized fields matches |
| **Index readiness** | Index-backed queries return accurate results |
| **Unique constraints** | No two owners share one business key |
| **Transactional effects** | No unmatched debits or duplicate side effects |
| **Routing** | Stale clients redirected; zero stale writes ACKed |

### Never Compare Two Snapshots at Different Instants and Assume Data Loss

While the source keeps accepting updates, `count(S1 at t1)` and `count(S3 at t2)` legitimately differ. Use a **shared watermark/snapshot boundary** or reconciliation aware of in-flight events.

### Safe Repair

Repair jobs must:

1. Identify the authoritative source of truth at the current epoch.
2. Re-read current state before writing.
3. Apply writes conditionally by version/generation only.
4. Never re-trigger side effects when replaying snapshots.
5. Audit `migrationId`, key, and reason.

Never overwrite the new owner from an old copy without verifying commit history.

## 32. Monitoring Migration From Three Perspectives

### 32.1. Data Movement

| Metric | Meaning |
|---|---|
| `migration_bytes_total` | Target volume/work |
| `migration_bytes_copied` | Snapshot/copy progress |
| `migration_records_copied` | Records copied |
| `migration_log_backlog_bytes` | Unreplayed post-snapshot mutations |
| `migration_source_committed_position` | Source authority position |
| `migration_destination_applied_position` | Destination applied position |
| `migration_resume_checkpoint_age` | Age of latest checkpoint |
| `migration_checksum_mismatch_count` | Detected data mismatches |

### 32.2. Routing / Correctness

| Metric | Meaning |
|---|---|
| `stale_epoch_rejection_total` | Requests carrying stale ownership |
| `redirect_total` | Redirects per shard/range |
| `redirect_loop_failure_total` | Retries exceeding hop limits/loops |
| `write_unknown_outcome_total` | Writes with ambiguous commit outcome |
| `idempotent_replay_total` | Retries of the same logical operation |
| `read_required_version_unavailable_total` | Read barrier not yet satisfied |
| `duplicate_key_conflict_total` | Unique-key conflicts |
| `cross_shard_transaction_abort_total` | Transactions aborted during migration |

### 32.3. Service Impact

| Metric | Meaning |
|---|---|
| `read_latency_p99` | Tail latency during routing/copying |
| `write_latency_p99` | Writes waiting on barriers/metadata |
| `read_write_error_rate` | Errors by API and shard |
| `throughput_by_shard` | Post-migration load balance |
| `cpu_disk_network_utilization` | Bottlenecks during copy/replay |
| `hot_partition_qps` | Whether a partition stays hot |
| `foreground_slo_violation_total` | User-facing SLO breaches |
| `migration_duration_seconds` | Total migration duration |

### Bounding Cardinality

Never attach emails, phone numbers, raw keys, or millions of `orderId`s as metric labels. Use `rangeId`, `shardId`, `migrationId`, or bounded tenant groups; keep detailed traces access-controlled separately.

### Metrics Must Share Meaning Across Source and Destination

Never subtract `applied_offset` from `received_offset` and call "lag = 0" if they measure different stages. Clearly define each metric's **unit, epoch, phase, and sampling instant**.

## 33. SLOs for Live Migration

An **illustrative** goal set, not a default product SLA:

```text
Correctness:
  - Zero acknowledged writes lost across cutover
  - Zero duplicate confirmed reservations for same seat
  - No stale owner can commit after new epoch active

Availability:
  - 99.9% foreground GET successful during planned movement
  - Write cutover unavailable window < configured threshold

Latency:
  - Foreground read/write p99 stays within service SLO
  - Routing refresh attempts bounded

Progress:
  - Destination replay backlog decreases before cutover
  - Migration does not outrun source change-log retention

Recovery:
  - Failed migration can resume/abort safely
  - Repair and rollback plans documented
```

"Zero lost ACKed writes" is a **correctness invariant** designed and verified via commit semantics, never replaced by a percentile. Conversely, p99 latency is a statistical SLO, not a per-request hard ceiling.

## 34. Controlled Test Scenarios

Run fault injection strictly in **lab/staging with synthetic data**—never drop networks or force shard moves on production just to learn.

### Setup

```text
Range R: tenant T01, 10,000 fake orders
Source: S1
Destination: S3
Initial owner epoch: 41
Load: 100 read/s + 50 write/s (illustrative)
Operation IDs: unique and stable per logical request
Telemetry: route, epoch, version, commit result, latency
```

### Test A — Continuous Reads During Copy

Record checksums/versions of a sample set. While copying runs, read via the strong/owner path and compare against authoritative state. Never treat an uncaught-up shadow destination as the expected source.

### Test B — Writes Across the Cutover Boundary

Issue sequential conditional updates on the same key before, during, and after cutover. Verify:

- Zero lost ACKed versions.
- Never two owners committing conflicting `expectedVersion`s.
- Safe retries on stale-epoch errors.
- Read-your-writes preserved across ownership transfer per contract.

### Test C — Post-Commit Timeout

Drop responses after write commit (if supported by the harness). Client retries with the same `operationId`; verify the business side effect applies only once.

### Test D — Deletes and TTLs

Delete a record at the source during snapshot copy. Verify the destination does not resurrect it. Test TTL and expiration semantics under clock/streaming lag.

### Test E — Source/Destination Crashes

Kill nodes before/during/after cutover. Observe the coordinator's owner selection and resume/abort decisions without manually hacking metadata blindly.

### Test F — Stale Routers

Deliberately pin epoch 41 metadata on one test client after epoch 42 cutover. Measure redirects, retries, and confirm the stale owner never ACKs new writes.

### Test G — Range Scans / Pagination

While records are inserted/updated/deleted, scan the entire range using cursors/snapshots per contract. Compare IDs against an authoritative snapshot at an equivalent watermark, checking for duplicates/gaps.

### Test H — Hot Key

Move a range containing a hot key. Compare QPS, p99, CPU, and disk I/O before/after. If the hot key simply moves the bottleneck to the destination, change the data/traffic model rather than endlessly relocating.

## 35. Operation History: What Must Be Recorded?

An event record:

```json
{
  "runId": "migration-test-001",
  "operationId": "OP-42",
  "clientId": "C03",
  "kind": "UPDATE",
  "key": "ORD-1001",
  "expectedVersion": 7,
  "returnedVersion": 8,
  "routingEpoch": 41,
  "servingShard": "S1",
  "invokedAt": "2026-11-14T10:00:00.100Z",
  "completedAt": "2026-11-14T10:00:00.190Z",
  "result": "COMMITTED"
}
```

Also log migration coordinator events:

```json
{
  "migrationId": "M07",
  "rangeId": "R1000-1999",
  "state": "CUTOVER",
  "sourceEpoch": 41,
  "destinationEpoch": 42,
  "finalSourceCommitPosition": 12080,
  "destinationAppliedPosition": 12080
}
```

Timestamps are **illustrative data**. When checking linearizability, you must know which operations **completed before** others began; if machines have clock skew, use controller/causal handoffs or synchronized clocks rather than blindly comparing wall-clocks.

### Questions History Answers

- Does a write ACKed on S1 appear in S3's authoritative state after cutover?
- Did two conflicting writes both get ACKed across different epochs without valid ordering?
- Did a read after an ACK under a strong contract ever return a lower version?
- Did retrying `OP-42` apply its side effect twice?
- Did a replayed v8 update ever resurrect a v9 delete?

Do not rely solely on the final snapshot: if an API **returned wrong data for 10 seconds before converging**, only operation history catches the user-visible violation.

## 36. Runbook When Migration Elevates Errors or Latency

### Step 1 — Identify Affected Migration/Range

Record `migrationId`, source, destination, range, current epoch, and state. Confirm errors belong to that range rather than a cluster-wide outage.

### Step 2 — Check the Control Plane

Is the metadata authority healthy? Which epochs are routers using? Are there stale redirect loops or repeated leader elections?

### Step 3 — Check the Data Plane

Inspect copy progress, log-tail backlog, source commit index, destination applied/durable positions, network/replay errors, log retention, and resource saturation.

### Step 4 — Classify API Errors

- Is `NOT_OWNER` safe to reroute per contract?
- Does `UNKNOWN_COMMIT` require ledger lookup?
- Is `READ_STALE` caused by lagging watermarks?
- Are transactions aborting due to ownership shifts?
- Is query pagination missing or duplicating rows?

Never configure clients to retry all 500 errors infinitely.

### Step 5 — Throttle Load or Pause Safely

If copying contends too heavily, lower concurrency/throttle per engine capabilities. If log tails approach retention limits, prioritize deciding **continue catch-up, re-snapshot, or abort** per runbook. Never delete change logs manually to free disk.

### Step 6 — Decide Resume / Abort / Rollback

**Before cutover:** discard shadow state and keep source authority if protocol allows.

**After cutover:** preserve all new writes on destination before transferring authority back—never just flip routers.

### Step 7 — Verify Recovery

Compare key coverage/versions/tombstones at watermark, traffic balance, request errors, p99 latency, and business invariants. Close the incident only once both consistency and critical read/write paths have recovered.

## 37. Common Mistakes

| Mistake | Consequence | Better alternative |
|---|---|---|
| "Copy 100% means ready to switch owner" | Misses post-snapshot writes | Snapshot + log tail + cutover watermark |
| "Both source and target hold data, so both can take writes" | Split-brain, conflicts | Single authority/fencing or proper multi-writer protocol |
| "Router caches update instantaneously" | Requests hit old shard | Epochs, redirects, and refreshes |
| "Retrying any error is harmless" | Double increments/charges | Stable `operationId`, CAS, status lookup |
| "Timeout means the write did not commit" | Retries duplicate side effects | Unknown-outcome handling |
| "`received` offset equals `visible` offset" | Reads miss recent updates | Separate received/durable/applied/visible |
| "No cutover barrier needed" | Source commits past replay point | Safe handoff protocol/forwarding |
| "Stale secondary reads count as strong reads" | Violates read contract | Read barriers/authoritative routes |
| "Copying live records covers deletes" | Deleted records resurrect | Tombstones and delete replay |
| "Resetting TTL during copy is fine" | Premature or delayed expiration | Preserve expiry semantics |
| "Local unique indexes suffice across owner shifts" | Double claims from stale routers | Unique authority and ownership fencing |
| "Distributed transactions ride through any cutover" | In-doubt/aborts/partial logic | Engine coordinator and retry contract |
| "Offset pagination visits every record once" | Missing/duplicate rows under shifts | Snapshot/cursor semantics |
| "Caches and search catch up automatically on route change" | Stale UI and auth state | Monitor projections independently |
| "Moving a hot key removes the hotspot" | Hotspot just moves nodes | Change keys/models/traffic |
| "Fastest possible copy is best" | Foreground p99 climbs, replay falls behind | Throttle by SLO and backlog |
| "Rollback is just pointing DNS back to source" | Loses new writes on destination | Reverse catch-up and ownership handoff |
| "Healthy nodes after migration mean intact data" | Lost writes or broken indexes may hide | Reconciliation and operation history |
| "Use largest timestamp to pick owner" | Clock skew/wrong term | Coordinator epoch/term/commit history |
| "One happy-path test proves online migration safe" | Crashes/partitions expose races | Fault injection and request histories |

## 38. Practice Exercises

### Exercise 1 — Stale Snapshot

Source holds order v7 at copy time, then writes v8 and ACKs. Destination only has v7 when routing switches. Identify the violated invariant and write the snapshot/CDC/cutover steps preventing v8 loss.

### Exercise 2 — Dual Owners

Metadata authority switches `R:S1@41` to `R:S3@42`. A stale app still sends writes to S1. What responses or actions may S1 perform to prevent dual owners? Why is merely logging the epoch insufficient?

### Exercise 3 — In-Flight Update

An update reaches S1 before cutover yet the client receives the ACK after S3 became owner. Is this necessarily a bug? State the commit-watermark condition making this response safe.

### Exercise 4 — Counter Retry

Client sends `INCR points +10` to S1; write commits yet ACK is lost. Client refreshes route to S3 and retries. What can go wrong? Design an operation ID and ledger so one logical request adds only once.

### Exercise 5 — Received vs. Applied

`sourceCommitted=1000`, `destReceived=1000`, `destDurable=985`, `destApplied=970`. Should strong reads route to the destination yet? Explain each gap and prerequisites before cutover.

### Exercise 6 — Deletes and TTL

S3 copies Product P10 v11 ACTIVE; S1 deletes v12; a late v10 update arrives. Design tombstone/version guards and TTL/expiry preservation so P10 never resurrects.

### Exercise 7 — Cursor Queries

An API paginates with `OFFSET` while records switch shards amidst concurrent inserts/deletes. Describe failure modes (gaps/duplicates) and contrast keyset pagination with consistent snapshots.

### Exercise 8 — Unique Constraints

Two routers hold different epoch metadata. One claims a username on S1, another on S3. Analyze why per-shard unique indexes are insufficient and how single-owner guards/fencing protect uniqueness.

### Exercise 9 — Multi-Shard Transactions

A transaction debits A on S1 and credits B on S2; A's range moves to S3 during prepare. Which in-doubt states can occur? Why is retrying individual updates dangerous?

### Exercise 10 — Copy Backlog

Backlog is 3,000 MB, source generates 40 MB/s, and destination replays 55 MB/s. Estimate catch-up time; what happens if destination drops to 35 MB/s? Which metrics must you monitor before cutover?

### Exercise 11 — Redis `MOVED`/`ASK`

A Redis Cluster slot moves A → B. Compare `MOVED` and `ASK`, explaining why `ASK` requires `ASKING` and why clients must not permanently update the slot map immediately.

### Exercise 12 — Cassandra Bootstrap

Adding a node to Cassandra changes a token range's replica placement. List the facts about CL, streaming, hints/repair, and topology needed before concluding new reads are accurate.

### Exercise 13 — MongoDB Resharding

Contrast moving a chunk in the existing layout vs. resharding with a new shard key. Describe likely effects on routing, index uniqueness, transactions, and secondary reads.

### Exercise 14 — Search Indexes

Source cut over, yet search still displays the old version. How do you separate source migration, CDC projector backlog, and search refresh lag? Can search certify the latest access permissions?

### Exercise 15 — Hot Key

A hot key takes 20,000 writes/s. Moving it from S1 to S3 lowers S1 CPU yet drives S3 to 95%. Explain why rebalancing failed to cure the bottleneck and propose two traffic or data-model changes.

### Exercise 16 — Router Loops

S1 redirects to S3, and S3 redirects back to S1. Design redirect limits, epoch checks, and helpful error responses without triggering a retry storm.

### Exercise 17 — Reverse Rollback

Migration cut over S1 → S3, and S3 accepted 100 new writes. Operators want to point routers back to S1. What must happen first to avoid losing writes? Design a reverse handoff with a new epoch.

### Exercise 18 — Verifying Recovery

After network recovery, all nodes report healthy, yet an API returns order v8 while the source holds v10. Describe how to inspect read paths, source versions, replica lag, caches/indexes, and `minVersion` requirements.

### Exercise 19 — Writing a Test Plan

Design a lab scenario moving 10,000 documents from S1 to S3 under concurrent read/write load. Include fault injection, history logging, SLOs, zero-lost-ACK checks, tombstones, stale metadata, transactions, pagination, and cleanup.

### Exercise 20 — Choosing Serving Policies

Three APIs: `GET catalog`, `POST reserve-seat`, and `GET my-order-after-submit`. During cutover, which may be stale, which needs conditional authority, and which needs a `minVersion` token? If unavailable, what should each return?

## 39. Quick Design Checklist

When preparing to move a production range/shard under live traffic, answer:

1. **What is the unit of movement?** Key, range, partition, replica, or full shard-key layout?
2. **Where is the source of truth before and after?** Are owner/epochs maintained by a coordinator?
3. **At snapshot time**, how are all subsequent writes captured without gaps?
4. **How far has destination received, persisted durably, applied, and made visible?** Are watermarks/epochs valid?
5. **Where do strong reads and writes route** in each phase?
6. **How are in-flight requests** completed, waited on, or retried per contract?
7. **What redirect do stale-metadata clients receive?** Are loops and retry storms prevented?
8. **Do non-idempotent operations** have keys/ledgers to resolve unknown commits?
9. **How are deletes, TTLs, unique guards, indexes, and transactions** protected?
10. **Do scans/cursors** have snapshots and stable sort keys?
11. **Will copy/streaming** push p99 or log backlogs past limits?
12. **Is the hotspot** genuinely dispersed or merely relocated to another node?
13. **On failure before cutover**, can you abort safely? **After cutover**, how does rollback replay new writes?
14. **Post-migration**, what proves zero lost ACKed writes, zero resurrected deletes, and zero duplicate business effects?
15. **Do runbooks and metrics** support investigating by `migrationId`/`rangeId`/`epoch`?

If any critical question remains unclear, the migration plan still carries risks to resolve before moving traffic.

## 40. Conclusion

**Accessing data while it is moving** is more than fast copying from shard A to shard B. It is the coordination of **data, ownership, routing, and operation history** while clients keep reading and writing.

Core principles:

- **Snapshots exclude newer writes.** Capture post-snapshot changes, replay in order, and enforce cutover watermarks.
- **Multiple copies must never mean ambiguous authority.** Ownership epochs/fencing or proper multi-writer protocols prevent old and new owners from ACKing conflicting writes.
- **Cutover is not a simple DNS flip.** Handle in-flight operations, write barriers/handoffs, stale routers, redirects, and safe retries.
- **Receiving logs does not mean readable new state.** Distinguish received, durable, applied, and visible.
- **Timeouts can hide committed writes.** Use stable request/operation IDs, CAS, ledgers, and unknown-outcome verification.
- **Deletes, TTLs, unique constraints, range scans, and transactions** require explicit checks; "matching row counts" is insufficient.
- **Rebalancing and hotspots are related yet distinct problems.** Moving a hot key may only relocate the bottleneck to another shard.
- **Engines follow distinct protocols.** MongoDB chunk migration/resharding, Redis Cluster `MOVED`/`ASK`, Cassandra token streaming, and managed services have different routing/consistency semantics.
- **Success is measured by application behavior.** Zero lost ACKed writes, zero conflicting dual owners, contract-compliant read paths, acceptable tail latency, and clean recovery on failure.

Before clicking "move shard," determine:

> "In every phase, **who owns write authority**, up to **which point has the destination applied**, how will stale-metadata clients be handled, and after ownership transfer can we prove **every valid write was kept, every delete stayed deleted, and no retry created duplicate effects**?"

That is the foundation for balancing NoSQL load under live traffic without trading business correctness for a prettier shard-distribution chart.
