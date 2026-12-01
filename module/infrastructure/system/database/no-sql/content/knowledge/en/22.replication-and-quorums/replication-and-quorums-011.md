# Read Repair, Anti-Entropy, and Corresponding Reconciliation Mechanisms per System

In a distributed NoSQL database, the same record may reside on multiple replicas to survive node outages, scale reads, and serve multiple geographic regions. Yet **replication does not mean all replicas are identical at every instant**. A replica can go down temporarily, networks can partition, write messages can arrive late, and copies can hold differing versions of the same key.

Suppose order `O-100` has the latest status `PAID` on two replicas yet remains `PENDING` on the third replica. When an application reads from the stale replica, it sees outdated data. Even once the system recovers, waiting passively does not always guarantee full convergence — especially for cold keys rarely read, delete operations, prolonged snapshots, or lingering transmission faults.

Three commonly cited mechanism groups are:

- **Read repair:** detects divergence among copies while servicing a read and syncs stale copies per the system's protocol.
- **Anti-entropy repair:** proactively compares data ranges across replicas to find and repair divergence regardless of whether a key is actively read.
- **Corresponding reconciliation/resynchronization:** other product- or application-layer mechanisms such as log copying, initial/full resync, rollback/recovery, event replay, CDC backfills, and business-data reconciliation.

This lesson belongs to **NoSQL Databases → Replication and Quorums**. The goal is understanding **what is detected, what is fixed, who decides the valid version, when repairs run, and what they cost**. Specifically, **quorums do not replace anti-entropy**; **read repair does not fix every key**; and **syncing storage replicas does not guarantee all business invariants hold**.

> Always distinguish products and versions. Cassandra, ScyllaDB, Riak, MongoDB, DynamoDB, Redis, Couchbase, and search engines do not share one repair protocol. Operational commands below are conditional examples, not runbooks to execute in production without verifying version, topology, load, and change approvals.

## 1. Why Can Replicas Diverge?

Assume replication factor 3:

```text
             Coordinator
              /   |   \
             /    |    \
           R1     R2    R3

Initial:
    R1: order O-100 = PENDING
    R2: order O-100 = PENDING
    R3: order O-100 = PENDING
```

Client updates:

```text
UPDATE O-100 SET status = PAID
```

Meanwhile R3 loses connectivity:

```text
R1: PAID
R2: PAID
R3: PENDING  <- missed update
```

This is **replica divergence**: copies no longer represent the exact same state for an entity or data range.

Causes can include:

1. **Temporarily offline node** missing writes.
2. **Network partitions** dropping replication messages.
3. **Replication lag** in asynchronous replication architectures.
4. **Writes ACKed on a subset of replicas** while others have not applied yet.
5. **New nodes bootstrapping/restoring** from older snapshots.
6. **Concurrent writes** across regions and conflict resolution behavior.
7. **TTLs/deletes/tombstones** arriving at different times.
8. **Backlogged, aborted, or under-scoped repairs**.
9. **CDC/event consumers** missing or reordering events.
10. **Materialized read models** updating behind the source via separate pipelines.

Not every discrepancy is a bug: eventually consistent systems permit **temporary divergence within published bounds**. Yet the system must converge per its guarantees, and stale copies must never make decisions requiring authoritative data.

## 2. Four Easily Confused Mechanisms

| Mechanism | Trigger | Scope Examined | Typical Role |
|---|---|---|---|
| **Read repair** | A read detects a mismatch | Keys/partitions and replicas involved in that read | Fix stale copies during read traffic |
| **Anti-entropy** | Ops schedule, background job, or proactive repair | Token ranges, partition ranges, files/chunks, or datasets | Find mismatches including "cold" unread data |
| **Hinted handoff / delayed delivery** | A write fails to reach target replica at write time | Temporarily held mutations per policy | Deliver missed writes when the replica returns |
| **Log replay / catch-up** | Replica or projection lags behind | Event stream/oplog/WAL/replication log | Replay unapplied changes |

These four mechanisms can coexist, yet **are not interchangeable**.

For instance, hinted handoff delivers missed writes within retention bounds, yet proves nothing about full key convergence. Read repair fixes actively read keys, leaving millions of unqueried keys untouched. Anti-entropy locates divergent ranges, yet still needs conflict-resolution rules to choose the valid state.

## 3. Which Replica Is Right?

The answer **is not always "the value with the largest version"** unless the database defines that version as its reconciliation basis.

Common models:

- **Leader-based replication:** the leader/commit log and entry order define authoritative state; followers replay logs or resync.
- **Dynamo-style replication:** multiple copies can accept writes, reconciled by timestamps/version vectors/siblings or specific policies.
- **Cassandra-family LSM:** cell/row mutations reconcile per storage-engine timestamp and tombstone rules plus engine semantics.
- **Application projections:** business sources may use event sequences or aggregate revisions to decide freshness rather than consumer timestamps.
- **Active-active multi-region:** concurrent operations may both succeed locally; conflict resolution or invariant-preserving rules are needed.

An application field such as:

```json
{
  "status": "PAID",
  "version": 8
}
```

does not automatically make replicas pick the right record during repair. Know **whether the replication protocol uses this `version` for reconciliation**. If it is merely an app-level OCC counter, the engine uses its own internal metadata to pick winners.

## 4. How Does Read Repair Work?

In Dynamo/Cassandra-style replication, a coordinator contacts multiple replicas during a read. Upon detecting mismatch, it sends repair mutations to lagging copies per policy.

```mermaid
sequenceDiagram
    participant C as Client
    participant Q as Coordinator
    participant R1 as Replica R1
    participant R2 as Replica R2
    participant R3 as Replica R3
    C->>Q: READ key K
    Q->>R1: Read K
    Q->>R2: Read K / digest
    R1-->>Q: K = v8
    R2-->>Q: K = v7 (or differing digest)
    Note over Q: Detect mismatch per protocol
    Q->>R1: Fetch data/metadata for reconciliation
    Q->>R2: Fetch data/metadata for reconciliation
    Note over Q: Pick winning state per engine rules
    Q->>R2: Send repair mutation to stale copy
    Q-->>C: Result per read consistency and repair policy
    Note over R3: May not have participated in this read
```

This diagram is a **conceptual model**, not claiming every engine fetches full payloads or waits for repair before replying. Some use digests, some read multiple replicas, some offer **blocking** options or different policies; repair scope may cover only replicas contacted by that query.

### Read Repair Solves Two Separate Things

1. **Returning a valid result for the current request** per protocol and consistency level.
2. **Fixing divergent copies** so future reads encounter fewer discrepancies.

Returning the right answer in step 1 **does not prove** all replicas were fixed in step 2, especially uncontacted replicas.

## 5. Read Repair Does Not Check All Replicas on Every Read

Suppose three replicas exist:

```text
R1: K = v8
R2: K = v8
R3: K = v7
```

A read contacting only R1 and R2 sees two identical copies, returns v8, and **never detects that R3 is stale**.

When an app reads from one replica (`ONE` in some models), it may get v7 if it hits R3. At other levels, the coordinator contacts more copies, while exact algorithms, speculative requests, topology, digest handling, and return semantics vary by product.

Therefore:

- Read repair **depends on read traffic**.
- Does not necessarily inspect every replica on every read.
- Does not guarantee convergence for rarely accessed data.
- Can increase **read latency** when mismatches occur.
- Typically needs **periodic anti-entropy** or another catch-up mechanism to clear lingering divergence.

Never rely on "the app reads heavily so all data must be repaired" as an operational guarantee.

## 6. How Do Read Consistency Levels Relate to Read Repair?

Suppose replication factor \(N=3\). In some systems, quorum reads require replies from at least two replicas; quorum writes also require two confirmations.

Intersection rule:

\[
R + W > N
\]

where \(R\) is replicas in the read quorum, \(W\) in the write quorum, and \(N\) in the relevant replica set.

For example, \(R=2, W=2, N=3\) ensures any read quorum and write quorum share at least one replica **if membership and quorum assumptions hold**.

Yet this **is not sufficient to declare the whole system linearizable**. Check:

- Do reads and writes use the exact same replica set and membership?
- How do concurrent writes resolve (timestamps/terms/consensus)?
- Does a write ACK imply durable commit per protocol?
- Does the read fetch the newest state from the intersecting replica?
- Do mixed read/write levels yield consistent histories?
- Are sloppy quorums, hinted handoff, failovers, or stale leaders involved?
- Are multi-key updates protected by transactions?

**Quorums decide operation completion conditions; repair fixes lingering replica divergence.** They complement each other without replacing one another.

## 7. Digests Detect Divergence Without Always Sending Full Payloads

A replica can return a **hash/digest** representing the requested data/version rather than sending the full payload.

Example:

```text
R1: K = {status: "PAID", timestamp: t8}
    digest = A7...

R2: K = {status: "PENDING", timestamp: t7}
    digest = B2...

A7 != B2 -> mismatch detected, needs investigation/reconciliation.
```

Digests cut network traffic when copies match. When digests differ, the coordinator fetches full data from relevant replicas and sends repair mutations.

Key points:

- Digests compare **protocol-defined representations**, not arbitrary JSON hashes.
- Requires consistent canonical encoding, timestamps, tombstones, and versions.
- Hash collisions remain theoretically possible, making digests strong probabilistic checks rather than mathematical proofs of byte equality.
- Extra reads after mismatches can raise p95/p99 latency.
- Never use app-level digests to overwrite storage replicas outside the database's protocol.

## 8. Blocking Read Repair and Latency Trade-Offs

Some read-repair mechanisms require repairing participating replicas before the read completes per policy. This protects certain cross-read observation properties at the cost of waiting on extra network/write ACKs.

Example:

```text
Normal read:
    matching responses -> return to client.

Read hitting mismatch:
    fetch full versions;
    reconcile;
    send repair mutations;
    wait for repair condition per policy;
    then return to client.
```

Potential impacts:

- **Tail latency:** divergent keys require extra round trips.
- **I/O:** read repair triggers writes from read requests.
- **Read amplification:** reading extra replicas/metadata.
- **Retries/timeouts:** slow repair targets can push requests past deadlines.
- **Monotonicity and read atomicity:** repair policies can influence these per product.

Returning fast after determining the newest value does not always provide the same guarantees as **waiting for repair completion**. Read your engine version's exact contract.

## 9. Cassandra: Per-Table and Per-Version Read Repair

Apache Cassandra is a classic example combining **quorum reads**, **replica reconciliation**, **hints**, and **anti-entropy repair**.

Modern Cassandra versions expose table options such as:

```sql
ALTER TABLE shop.order_state
WITH read_repair = 'BLOCKING';
```

or:

```sql
ALTER TABLE shop.order_state
WITH read_repair = 'NONE';
```

**Note:** options, defaults, and exact semantics **depend on version**. Never run commands merely from a lesson; check your version, table state, workload, and official docs. Older versions used background read-repair settings with different knobs.

In supported models, `BLOCKING` prioritizes properties like **monotonic quorum reads** when repair triggers; `NONE` avoids read-triggered repair of that style while changing specific observable guarantees.

A subtle trade-off: if a write updates multiple rows in one partition while a read accesses only a subset, read repair fixes the queried subset without **simultaneously repairing the entire row batch**, affecting **partition-level write atomicity** expected by some workloads. Never evaluate repair configs on single-key examples alone.

### Not Every Read Is a Repair

Cassandra's read path uses digest comparison, reconciliation, and repair per CL/config/query. Reads with zero mismatches or missing the stale replica repair nothing. That differs entirely from proactive token-range repair.

## 10. CQL Example: Application Versions vs. Replica Repair

Illustrative schema:

```sql
CREATE KEYSPACE shop
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE shop.order_state (
    tenant_id text,
    order_id text,
    status text,
    version bigint,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

This schema is **illustrative only**; match datacenter names to your real topology. Sample data:

```sql
INSERT INTO shop.order_state (
    tenant_id, order_id, status, version, updated_at
) VALUES (
    'T1', 'O-100', 'PAID', 8,
    '2026-11-14 08:30:00+0000'
);
```

In `cqlsh`, set consistency level:

```sql
CONSISTENCY QUORUM;

SELECT status, version
FROM shop.order_state
WHERE tenant_id = 'T1'
  AND order_id = 'O-100';
```

This is **a read query at a consistency level**, not a command forcing full-replica repair. Some copies may read-repair conditionally; unread token ranges/keys still require dedicated repair.

**Important:** the `version` column is **application metadata**. Cassandra replica reconciliation does not pick the largest `version` column as its storage winner. Storage uses mutation timestamps/tombstones and rules; if the app needs CAS on `version`, use LWT/conditional semantics.

## 11. What Is Anti-Entropy?

**Anti-entropy** is a process where replicas proactively compare data and shrink divergence without waiting for client reads to hit those exact keys.

Goal:

```text
Replica A: millions of partitions.
Replica B: millions of partitions.

Find:
    which partitions are missing;
    which partitions hold stale versions;
    which partitions differ in tombstones;
    which data ranges are out of sync.

Then:
    stream needed mutations/data,
    reconcile per engine semantics,
    verify repair progress and completion.
```

Anti-entropy typically runs by **ranges**, such as token ranges or key ranges, rather than scanning and streaming full payloads of every record every time.

It excels at fixing **cold** data: a key that missed an update months ago and is never read will never trigger read repair; anti-entropy catches it when its range is reconciled.

## 12. How Does Anti-Entropy Commonly Use Merkle Trees?

A **Merkle tree** is a hash tree comparing partitioned datasets. Leaf nodes hold hashes of data groups; parent nodes combine hashes of children.

Example:

```text
Replica A                          Replica B

         H(root)                           H(root)'
        /      \                          /       \
      H01      H23                       H01      H23'
     /  \     /  \                      /  \     /   \
   H0   H1  H2   H3                   H0   H1  H2'   H3

A and B match on branch H01.
Branch H23 differs -> inspect this subrange deeper.
```

When two branches share identical digests under matching snapshots/encodings, the system skips transferring that branch's data. When digests differ, it descends to pinpoint the exact range needing streaming/repair.

### Merkle Trees Do Not "Pick the Right Data" for Apps

Hash trees answer "**do two datasets match under this hashing scheme?**" — not "**which mutation is business-valid?**"

After detection, the system still must:

1. Read relevant data/metadata.
2. Apply version/timestamp/tombstone reconciliation rules.
3. Send mutations or stream the affected range.
4. Record success/failure and checkpoints.

Snapshot/time windows during tree construction must also be controlled. If replicas mutate continuously while hashes build without snapshot consistency, mismatches can include transient diffs rather than real divergence.

## 13. Token-Range Anti-Entropy Workflow

Conceptual workflow:

```mermaid
flowchart TD
    A[Select keyspace/table and token range] --> B[Verify replica ownership/topology]
    B --> C[Build snapshot/digest/Merkle per protocol]
    C --> D[Compare hashes across replicas for same range]
    D --> E{Mismatch?}
    E -->|No| F[Record matched range and checkpoint]
    E -->|Yes| G[Locate divergent subrange/partition]
    G --> H[Stream or send repair mutations]
    H --> I[Reconcile timestamps/versions/tombstones]
    I --> J[Await completion and emit metrics]
    J --> K[Re-evaluate or verify per policy]
    K --> F
```

Real implementations vary: some stream SSTable files, some do row-level repair, and some use incremental metadata or log-based anti-entropy. Never treat this diagram as the exact internal pipeline of a specific vendor.

### Why Split by Range?

If a table holds billions of rows, comparing everything at once overwhelms I/O, CPU, and network. Range-based repair lets you:

- Partition work by token/partition ownership.
- Bound concurrency.
- Retry failed subranges instead of restarting from scratch.
- Schedule outside peak hours.
- Track which ranges remain overdue.
- Coordinate around topology changes.

## 14. Full Repair vs. Incremental Repair

In supporting engines, distinguish:

**Full repair:** reconciles all data within the chosen scope per protocol, without assuming any subset was already marked repaired.

**Incremental repair:** tracks repaired metadata/state to skip already-reconciled data per policy.

Trade-offs:

| Criterion | Full Repair | Incremental Repair |
|---|---|---|
| Scope | Full requested set/range | Unrepaired data per metadata |
| Resources | Can be heavy | Often lighter in steady state |
| Coordination state | Conceptually simpler, still resource-heavy | Depends on repaired flags/checkpoints |
| When metadata corrupts/goes missing | Recovery tool per engine docs | Must scrutinize trust in old state |
| Cadence | Depends on scale and SLA | Depends on version and engine |
| Operational risks | Disk/network spikes | Metadata/backlog edge cases |

Repair syntax and stability vary across Cassandra/ScyllaDB and versions. Never assume **incremental repair is always cheaper or better** for every workload.

## 15. Hinted Handoff: Assists Delayed Delivery, Does Not Replace Repair

Suppose R3 is briefly offline when a coordinator processes a write:

```text
Client -> Coordinator -> R1: applied
                      -> R2: applied
                      -> R3: unavailable
```

A system with hinted handoff stores a **hint** of the mutation for R3:

```text
T1: WRITE K=v8
T2: R3 offline
T3: Hint stored on eligible node
T4: R3 comes back online
T5: Hint sent so R3 applies mutation
```

This shrinks divergence windows during brief outages, yet is insufficient because:

- Hints have retention deadlines and storage caps.
- The hint-holding node itself can fail.
- Some writes may skip hints per policy.
- Replicas offline past retention miss hints.
- Topology changes complicate hint replay.
- Hints are not a full key-by-key comparison across all replicas.
- Tombstones/TTLs and conflict semantics still require handling.

**Hinted handoff ≠ anti-entropy repair.** Operations need scheduled repair per product guarantees even when hint delivery looks healthy.

## 16. Log-Based Catch-Up Differs from Merkle-Based Repair

Another mechanism family starts from **ordered logs**:

```text
Leader:
    log index 100 -> PUT K=v7
    log index 101 -> PUT K=v8
    log index 102 -> DELETE M

Follower:
    lastApplied = 100

Catch-up:
    receive 101 and 102;
    apply in order and verify checkpoint.
```

If a follower falls behind while logs 101–102 remain retained, replay suffices. If it falls past log truncation/retention, it needs a **snapshot/full sync** followed by replay from a compatible offset.

| Mechanism | Based On | Best Suited For |
|---|---|---|
| Merkle anti-entropy | State/range comparison | Finding divergence when missed events are unknown |
| Ordered log replay | Offsets/sequences/terms | Followers catching up unapplied changes |
| Snapshot + log catch-up | Point-in-time snapshot + trailing log | Brand-new or overly stale replicas |
| CDC backfill | Source snapshot + change stream/offsets | Rebuilding read models/secondary indexes |
| Periodic business reconciliation | Invariants, ledgers, source of truth | Catching business bugs invisible to storage replication |

One system may combine different mechanisms across layers. Never call every form of data copying "read repair."

## 17. Tombstones: Deletions Must Be Replicated Too

Suppose initially:

```text
R1: K = value
R2: K = value
R3: K = value
```

Client deletes K while R3 is offline:

```text
R1: K = TOMBSTONE(delete at t9)
R2: K = TOMBSTONE(delete at t9)
R3: K = old value
```

If R1/R2 simply erased **the old value** without preserving proof that K was deleted, when R3 returns it can cause K to **reappear**.

Hence anti-entropy cannot compare only live rows. It must track **delete markers/tombstones** and engine retention rules to prevent resurrection.

### Why "Physically Purge ASAP" Is Dangerous

A tombstone must remain long enough for involved replicas to learn of the deletion per protocol. If purged prematurely while an offline replica still holds the old value, later repair lacks proof distinguishing the old value from valid live data.

Never lower tombstone retention solely to reclaim disk without verifying repair, replication, and failure semantics.

## 18. Cassandra: gc_grace_seconds and Repair Cadence

In Cassandra, settings like `gc_grace_seconds` govern how long tombstones must be kept conditionally before compaction may purge them.

Operational scenario:

```text
T0: DELETE K written, tombstone created.
T1: One replica stays offline, missing DELETE.
T2: Tombstone ages enough to become eligible for purge.
T3: Offline replica returns.
```

Without repair and safety checks before the tombstone purges, K risks **resurrection** from the stale copy.

Principles to remember:

- Repair cadence must fit **tombstone grace, plausible offline durations, and data lifecycles**.
- Never assume running repair once right before expiration always suffices.
- Track which nodes/ranges actually completed repair, not just jobs started.
- Failed repairs or prolonged partitions require monitoring and action.
- Different products/versions have cleanup optimizations and exceptions; never copy `gc_grace_seconds` blindly across clusters.
- If a replica was down too long to prove safety, controlled **rebuild/replace** per runbook may be necessary.

**Read repair on hot keys cannot replace full-range repair covering tombstones.**

## 19. TTL, Expiry, and Repair

A key with a TTL:

```text
K = "temporary"
TTL = 3600 seconds
```

After one hour, the key is logically expired per system semantics. Yet physical bytes may remain on disk until cleanup/compaction.

Distinguish:

1. **Logical expiry:** API stops returning the value as live.
2. **Expiry marker/tombstone:** metadata allowing replicas to reconcile stale values.
3. **Physical reclaim:** disk space freed once safe.

Mixed TTLs across rows/cells, clock skew, late writes, and compaction policies interact with repair. In some systems, client-supplied timestamps or TTLs create edge cases when comparing versions and tombstones.

Never use "TTL expired" to skip delete-metadata repair, nor treat un-reclaimed disk space immediately as TTL failure.

## 20. Timestamp Conflicts and Clock Skew

In timestamp-reconciled systems:

```text
Replica R1: K=v8, timestamp=100
Replica R2: K=v9, timestamp=99
```

If the rule picks the higher mutation timestamp, **v8 beats v9** despite the app version names implying the reverse. This highlights that one key can carry **application versions** and **storage timestamps** with completely different meanings.

Risks:

- Node/client clock skew.
- Clients injecting past/future timestamps.
- Two writes sharing identical timestamps needing tie-breakers.
- Late-arriving mutations with larger timestamps winning.
- Tombstones needing proper precedence.
- Service A committing writes under one rule while read model B uses another conflict rule.

**Repair cannot fix bad application timestamps or broken authority.** It can converge every replica onto **the exact same business-incorrect state** precisely because it obeys engine reconciliation rules.

## 21. Compaction, Repair, and I/O Cost

Repair and compaction are separate activities that interact heavily:

- **Repair:** finds and fixes divergence across replicas.
- **Compaction:** merges files/versions on **one node** per storage rules.
- **Flush:** persists memtables to durable files.
- **Cleanup:** drops data for ranges a node no longer owns after topology changes.
- **Scrub/verify:** checks or fixes local files per product tools; not replica repair.

In LSM engines, repair can:

```text
Read SSTables/metadata
    -> compute digests/hashes
    -> stream divergent partitions/ranges
    -> write new data/files
    -> trigger subsequent compaction
```

Thus a repair run can increase:

- Hashing and serialization CPU.
- Disk reads across many files.
- Cross-node/cross-region network traffic.
- Disk writes and temporary files.
- Compaction backlogs.
- Foreground read/write tail latency.

**"Repair finished" is not good enough** if the job pushed p99 past SLOs or exhausted disk headroom. Throttle resources and schedule wisely.

## 22. Cassandra: Repair Commands and Operational Boundaries

Familiar `nodetool` syntax in supported Cassandra versions:

```bash
nodetool repair -full shop order_state
```

This command is only a **formal illustration** of full repair on a keyspace/table. Never run in production without checking:

- Exact product and version? Are flags valid?
- Which node runs it, which ranges are repaired, and does it overlap other nodes?
- Concurrency, streaming, and compaction headroom?
- Repair all datacenters or a specific scope?
- Any topology changes, replacements, or bootstraps active?
- Current repair state/incremental metadata?
- Sufficient temporary disk space and network bandwidth?
- Rollback/recovery runbook if a job fails?

Operations need **completion status per range and replica**, not just a shell exit code. If repair aborts midway, track which ranges finished and how to resume.

### Example Does Not Mean "Repairs After Every GET"

`nodetool repair` is proactive anti-entropy; it differs from query-triggered read repair. They have distinct lifecycles, costs, and coverage.

## 23. ScyllaDB: Same Goal, Different Operational Mechanics

ScyllaDB is CQL-compatible in many areas, with its own **replica reconciliation**, **repair**, and orchestration tools. Features such as **row-level repair**, repair schedulers/managers, and tooling differ from Apache Cassandra.

Verify for **your exact version**:

- Is read repair enabled by default or configured via options?
- Should repairs run via `nodetool`, REST API, or cluster manager?
- How are full/incremental/row-level repairs supported and recommended?
- Are repair tasks auto-throttled by shard/node load?
- How do repairs interact with topology operations?
- What guarantees govern tombstone grace and cleanup?
- Do management tools handle retries, checkpoints, and failure alerts?

**Never copy Cassandra `read_repair` configs verbatim to ScyllaDB** without verifying product specifics. Even with shared CQL, implementation and operational guidance differ noticeably.

## 24. Riak KV: Read Repair, Active Anti-Entropy, and Siblings

Riak KV is often used to illustrate **Dynamo-style replication**:

- Nodes can read multiple replicas and **read repair** mismatches.
- **Active anti-entropy** uses hash/Merkle structures to identify out-of-sync data.
- Delayed writes can use **hinted handoff**-style mechanisms.
- Under **concurrent updates**, some configs retain **siblings/version vectors** for apps or policies to resolve conflicts.

Example:

```text
Replica A:
    shoppingCart = {apple}

Replica B:
    shoppingCart = {banana}

Two concurrent changes:
    No single shared observed order.
```

If both versions stay as siblings, the app may merge them into `{apple, banana}` per cart semantics. Yet for a shipping address, a set union makes no sense; a clear policy is required.

Riak KV does not automatically merge every data type right. Using CRDTs or proper conflict resolution decides **which intents survive**.

**Caution:** active anti-entropy makes replicas identical once a value is chosen, yet **does not prove** multi-key invariants hold.

## 25. MongoDB: Oplog Replication and Resync, Not Cassandra Read Repair

MongoDB replica sets rely primarily on **oplog replication**, primary/secondaries, initial sync, and replica-set rollback/recovery. This differs from Dynamo-style multi-replica read anti-entropy.

A normal secondary:

```text
Primary:
    op 100: update O-100 -> PAID
    op 101: create O-101

Secondary:
    applied through op 99

Catch-up:
    applies op 100, then op 101 per replication mechanism.
```

If a secondary lags past retained oplog history, it needs **initial sync/resync** per runbook. When an old primary accepted operations not preserved across failover, **rollback** discards the unselected branch.

### What Not to Do

- Never query secondaries from the app and copy documents from primary to secondary to "read repair" storage replicas.
- Never treat `readPreference: secondary` as a strong read right after a committed write.
- Never call **change streams** an internal replication self-healing mechanism; they serve application consumers/read models.
- Never treat `mongod --repair` (if seen in docs) as cross-replica anti-entropy; local file repair and replica resync serve completely different purposes.

### When External Reconciliation Is Needed

If MongoDB is the source of truth and OpenSearch is a read model, use **snapshot/backfill + change streams + reconciliation** to fix the search index. That is **application-tier projection reconciliation**, not replica-set read repair.

## 26. DynamoDB: Managed Replicas and Application-Layer Reconciliation

DynamoDB is a managed storage service. Users generally have **no `nodetool repair`-like command** to run Merkle/replica reconciliation over internal storage.

Distinguish three scopes:

1. **Internal service replicas/storage:** operated by the provider, with no Cassandra-style read-repair API.
2. **Global tables/multi-Region:** replication and conflict resolution follow the active global-table mode, with potential lag and concurrent-write behavior; consult exact version/mode docs.
3. **App-maintained projections:** GSIs, Streams consumers, OpenSearch indexes, materialized summaries; may need backfills/replays/reconciliation.

### Global Multi-Region Example

```text
Region A:
    profile.nickname = "An"

Region B:
    profile.nickname = "Anh"

Two concurrent writes occur while regions disconnect.
```

Never assume Global Tables preserve both intents. Many modes use **last-writer-wins or specific conflict-resolution policies**; apps must define valid outcomes and whether operation logs or single-writer authority are needed.

### Streams and Projections

If a Streams consumer updates a summary table or search index:

```text
DynamoDB source mutation
    -> DynamoDB Streams
    -> consumer
    -> projection
```

Consumers face retries, duplicate deliveries, cross-key out-of-order events, expired retention, or gaps after long outages. Projections need idempotency, sequence/watermarks, and **source reconciliation**. Never treat Streams as "system-wide exactly-once" without deduplication.

**GSIs follow the service's own replication semantics**; you do not repair individual GSI replicas like Cassandra storage nodes.

## 27. Redis: Replication Resynchronization, Not Multi-Replica Read Repair

Redis commonly runs primary/replica with asynchronous replication. A disconnected replica catches up via **partial resynchronization** if backlog/offsets suffice, or **full synchronization**.

Example:

```text
Primary replication offset: 1200
Replica last received:     1100

If backlog still retains 1101..1200:
    partial resync possible.

If required history is gone:
    full resync/snapshot per protocol.
```

This is **log/offset catch-up**, not read repair where a GET compares multiple replicas.

Notes:

- Replica reads can be stale.
- Replication ACKs and persistence policies are separate axes.
- Failover can drop writes not protected by config.
- Redis Cluster slot/migration management differs from Cassandra read repair.
- Redis Enterprise Active-Active (if used) has its own CRDT/conflict semantics; never extrapolate them to Redis OSS.

### Redis as a Cache

When Redis caches MongoDB/PostgreSQL/DynamoDB, reconciliation typically uses:

```text
Source update
    -> invalidate/version cache
    -> cache miss reload
```

or TTL-based rebuilds. Never treat reading a cache key and overwriting it as repairing **source database replication**.

## 28. Couchbase: Replication, DCP, and XDCR

Couchbase uses product-specific replication and data-change streaming, such as **DCP** for change streams and **XDCR** for cross-cluster/cross-site replication in supported setups.

Distinguish:

- Intra-cluster replica sync/catch-up.
- Cross-datacenter replication lag and conflict resolution.
- Index query paths having different freshness semantics from KV access.
- Rollback/recovery on failover.
- Index rebuild/catch-up after disconnections.

An app letting two datacenters concurrently edit the same document must inspect its exact version/config conflict-resolution policy; **"XDCR is enabled" does not mean two updates merge with business correctness**. Never infer from one N1QL/index query that all KV replicas are repaired.

## 29. Elasticsearch/OpenSearch: Shard Recovery Differs from Read Repair

Search engines have primary/replica shards, translogs, sequence/operation metadata, and dedicated shard recovery. When a replica shard lags, it catches up or copies segments within retention limits.

However:

- **Refresh** making documents searchable is not replica anti-entropy repair.
- **Replica recovery** differs from fixing authoritative business data.
- **Reindex** rebuilds search projections, not source-DB transaction repair.
- **Cross-cluster replication** carries its own lag, checkpoints, and limits.
- **Query count mismatches** can stem from refresh/indexing lag, filter mappings, or consumer bugs — not solely replica divergence.

When OpenSearch updates from DynamoDB/MongoDB via CDC, proper reconciliation **compares source vs. projection by key/version**, with checkpointed backfills and replays rather than manually poking shard replicas.

## 30. Side-by-Side System Comparison Table

| System / Family | Primary Convergence Mechanism | Cassandra/Dynamo-Style "Read Repair"? | What Apps / Ops Must Watch |
|---|---|---|---|
| **Apache Cassandra** | Read repair, hints, anti-entropy repair, repair schedules | Yes, per version/config | CL, table options, tombstone grace, full/incremental repair |
| **ScyllaDB** | Replica reconciliation and row-level/repair tools | Corresponding mechanism, separate implementation | Scylla version, manager, task schedules, I/O |
| **Riak KV** | Read repair, active anti-entropy, hints/siblings | Yes, by design/config | Conflict siblings, version vectors, merges |
| **MongoDB replica set** | Oplog replay, initial sync, rollback/recovery | Uses a different protocol | Majority concerns, replica lag, resync |
| **DynamoDB** | Managed replication and global tables policies | No `nodetool`-style replica repair API | GSI/Streams/global-table conflicts, projection consistency |
| **Redis** | Replication offsets, partial/full resync | Not in standard primary/replica | Replica staleness, persistence, cache invalidation |
| **Couchbase** | Replica catch-up, DCP, XDCR, recovery | Differs from Cassandra mechanisms | Cross-site lag and conflict resolution |
| **Elasticsearch/OpenSearch** | Shard recovery, translog/sequence, index rebuilds | Not GET-driven multi-replica repair | Refresh vs. recovery; source-projection reconciliation |

This table is a **conceptual map**; details depend on edition, version, topology, and APIs. Newer releases may add or alter repair mechanisms. In production, always verify against official technical docs for your exact deployed version.

## 31. Two Reconciliation Layers: Storage Replicas vs. Read Models

A NoSQL application may look like:

```text
[Authoritative orders database]
          |
          | CDC / Outbox events
          v
      [Event bus]
        /     \
       v       v
[Search index] [Daily revenue projection]
```

The storage engine may ensure all three source replicas converged, yet:

- The search index still lacks new orders.
- The revenue projection has not processed payment events.
- A consumer applied the same event twice.
- Late events arrived out of order with a snapshot backfill.
- Stale field mappings cause search to return wrong results.

**Database-internal anti-entropy never fixes structures outside the database.** Applications need **separate reconciliation between the source of truth and each projection**.

Conversely, reading from search indexes to overwrite the source "to sync" can turn a lagging projection into a corrupt authority.

## 32. Identify the Source of Truth Before Reconciling

Data ownership table:

| Data | Authoritative Source | Projections / Replicas |
|---|---|---|
| Order status | Committed Order aggregate | Search indexes, dashboards |
| Confirmed stock | Inventory authority/ledger | Catalog availability caches |
| Cash balances | Ledger or account transaction authority | Balance views |
| Profile info | Profile store with OCC | Caches/search |
| Historical events | Retained & deduped event log | Analytics tables |
| Access permissions | Auth/policy authority | Token claims/TTL caches |

Without defining who wins, reconciliation turns into "two systems overwriting each other" in an endless loop.

Answer:

1. Who is authorized to create/update/delete an entity?
2. Which version/sequence represents commit order?
3. Do deleted records carry tombstones or delete events?
4. Up to which point must projections rebuild?
5. When both source and projection update, what prevents dual-write drift?

## 33. Comparing Source vs. Projection by Key and Version

Suppose the authoritative order is:

```json
{
  "orderId": "O-100",
  "status": "PAID",
  "aggregateRevision": 18,
  "deleted": false
}
```

Search projection:

```json
{
  "orderId": "O-100",
  "status": "PENDING",
  "sourceRevision": 17
}
```

Reconciliation detects the projection is lagging:

```text
Source revision = 18.
Projection sourceRevision = 17.
    -> advance projection to revision 18.
```

Yet **comparing version numbers alone is insufficient** if:

- Versions do not belong to the same entity/generation.
- The projection is missing the record altogether.
- Source and projection use differing schemas/transforms.
- Revisions reset after delete/recreate.
- A missed event left the projection at the latest revision with miscalculated fields.
- Per-key event ordering was not preserved.

Comprehensive reconciliation uses **key diffs, revision diffs, and canonical content hashes**. For aggregated data, recompute aggregates from the proper source rather than comparing single-row revisions.

## 34. Snapshot + CDC: Rebuilding Read Models Without Missing Changes

Rebuilding a projection usually combines **snapshots** and **change streams**.

Suppose:

```text
Source continuously accepts writes.
Projection must rebuild from scratch.
```

If you scan the source for hours and then start the consumer from "now," writes occurring between scan start and stream start are lost.

Conceptual plan:

1. Establish a **log checkpoint/watermark** or consistent snapshot point per source API.
2. Ensure all events from that compatible point remain readable.
3. Scan and export the **source snapshot**.
4. Load the snapshot into the new projection idempotently.
5. Replay change events starting from the chosen checkpoint.
6. Preserve per-entity ordering or enforce revision guards.
7. Monitor lag until the projection catches up.
8. Diff keys/hashes/counts per scope and verify business queries.
9. Cut over aliases/traffic to the new projection in a controlled manner.
10. Keep a rollback plan if mapping or transformer bugs appear.

**Snapshot and stream checkpoints must be compatible.** Not all databases offer identical snapshot tokens or retention. If event logs expire before replay finishes, rebuild/recover via supported procedures rather than assuming more retries recover lost events.

## 35. Idempotency and Handling Out-of-Order Events

Consumers can receive duplicate events via retries or redeliveries:

```text
Event e18: Order O-100 changed to PAID at revision 18.
Event e18: redelivered.
```

If a consumer blindly **adds revenue on every receipt**, totals double-count. Safe designs bind `eventId` or `aggregateRevision` with **atomic projection writes**.

Pseudocode example:

```text
applyProjection(event):
    atomic conditional operation:
        if eventId already processed:
            return DUPLICATE

        if event.aggregateRevision <= storedRevision:
            return STALE_OR_DUPLICATE

        if event requires contiguous revisions
           and event.revision != storedRevision + 1:
            return GAP_DETECTED

        compute projection state from event
        update projection + storedRevision
        record eventId if needed
        commit
```

Specifically:

- Check-then-write as **two separate operations** races.
- "Higher version" is insufficient if an intermediate cumulative event was skipped.
- Full-state **snapshot events** can jump revisions differently from delta events.
- Key generations and tombstones must be handled across delete/recreate.
- Multi-partition event buses may not guarantee global order.

## 36. Java Pseudocode: Version-Guarded Reconciler

The following is **interface-style Java pseudocode** illustrating principles; classes/repositories are not runnable as-is.

```java
public final class OrderProjectionReconciler {
    private final SourceOrders source;
    private final SearchProjection target;

    public OrderProjectionReconciler(
            SourceOrders source,
            SearchProjection target) {
        this.source = source;
        this.target = target;
    }

    public ReconcileResult reconcile(
            String tenantId,
            String orderId) {

        // Read from authoritative source with appropriate consistency.
        SourceOrder authoritative =
                source.readCurrent(tenantId, orderId);

        // Must distinguish NOT_FOUND from DELETED and transient read errors.
        if (authoritative == null) {
            return ReconcileResult.needsDeletionProof();
        }

        // Atomic operation on the projection:
        // Apply only if source revision/generation is newer
        // per defined rules.
        return target.applyIfSourceNewer(
                authoritative.tenantId(),
                authoritative.orderId(),
                authoritative.generation(),
                authoritative.revision(),
                authoritative.isDeleted(),
                authoritative.toSearchDocument()
        );
    }
}
```

`SourceOrders`, `SearchProjection`, `SourceOrder`, and `ReconcileResult` must be implemented for the real product. `applyIfSourceNewer` must **check revisions and apply atomically** on the projection; a naive `GET` followed by unconditional `PUT` risks overwriting newer events with stale snapshots.

### Why Is `null` Dangerous?

When the source returns `null`, it could mean:

- The record never existed.
- It was deleted.
- Insufficient read permissions.
- Lagging read replica.
- Query error or timeout.
- Schema/migration querying the wrong key.

Never delete from the target projection solely on an ambiguous `null`. Require **an authoritative delete marker/tombstone** or a source query contract strong enough to prove absence.

## 37. Reconciliation Must Handle Deletes and Recreates

A sequence of operations:

```text
Generation 3:
    O-100 revision 20 = ACTIVE.

Delete:
    O-100 generation 3, revision 21 = DELETED.

Recreate:
    O-100 generation 4, revision 1 = ACTIVE.
```

If the target compares only `revision`, stale generation 3/revision 20 looks "newer" than generation 4/revision 1 and overwrites it wrongly.

Define a clear total order, such as:

```text
(entityId, generation, revision)
```

or a source-issued opaque token compared strictly per contract.

On delete:

- Emit tombstones/delete events with identity and generation.
- Ensure search/caches delete the corresponding record.
- Retain delete markers long enough to reject late events.
- Block stale events from resurrecting deleted entities.
- If using TTLs on projections, verify TTLs do not purge replay-guard metadata too early.

**Reconciliation can resurrect deleted data if lifecycles and versions are mismanaged.**

## 38. Counts and Checksums Are Only a First Step, Insufficient for All Errors

Reconciliation pipelines often begin with:

```text
Source record count = 1,000,000
Projection count    = 1,000,000
```

Matching counts **do not prove** identical key sets. The source might lack key A while the projection holds key B, leaving totals equal.

Similarly, matching monetary sums do not prove every order is right: -100 on one row and +100 on another cancel out.

A deeper strategy:

1. Compare total counts per tenant/bucket.
2. Compare counts and checksums per key range/time bucket.
3. Isolate mismatched ranges.
4. Diff key sets.
5. Diff revisions/generations/tombstones.
6. Diff canonical contents where needed.
7. Repair conditionally — never overwrite blindly.
8. Verify post-repair.

Hashes/checksums require identical canonical formats, schema transforms, and consistent snapshots/windows. Never diff live changing outputs across two different instants and call it data loss.

## 39. Operational Costs and Risks of Read Repair

Read repair adds work **inside or around the read path**:

- Detecting digest mismatches.
- Fetching full payloads.
- Sending repair mutations.
- Writing repairs on replicas.
- Potentially awaiting acknowledgments.
- Adding future compaction work in LSM engines.

A dashboard might show:

```text
Normal key:
    read latency = 3 ms.

Mismatched key:
    read + fetch + repair = 25 ms.
```

These are purely illustrative numbers. What matters is **mismatch rate** and **tail latency**, not two fixed numbers.

When thousands of keys diverge after a long replica outage, concurrent read repairs can cause a **repair storm**. Measure write load from foreground repairs, bound resources, and run proactive repair rather than relying on client reads to heal everything.

## 40. Anti-Entropy Can Slow the System Down Too

A full-table anti-entropy run can scan terabytes of data and stream gigabytes of diffs. Running alongside peak traffic:

```text
Hashing/snapshot CPU climbs
Disk read bandwidth nears saturation
Network streaming surges
Compaction backlog grows
Foreground read/write p99 spikes
```

Therefore plan:

- Repair windows/schedules.
- Token-range concurrency limits.
- Streaming bandwidth caps.
- Per-node CPU/IO budgets.
- Free disk space and temp outputs.
- Isolate cross-DC traffic when WAN links are costly or slow.
- Prioritize ranges approaching tombstone/hint expiration.
- Pause/cancel/resume semantics under overload.
- Monitor progress by **completed ranges**.

Never "max out parallel repair on all nodes at once" just to finish fast: it degrades availability and worsens backlogs.

## 41. Risk-Based Repair Scheduling, Not Just Weekends

Key variables:

| Factor | Question |
|---|---|
| **RF and topology** | How many replicas per range, in which DCs? |
| **Expected outage duration** | How long can a replica stay offline? |
| **Tombstone grace** | Which deletion deadlines require safe repair coverage? |
| **Mutation rate** | How many writes/deletes/TTLs occur daily? |
| **Dataset size** | How many hours does a full repair cycle take? |
| **Repair throughput** | How much streaming/CPU/IO can nodes sustain? |
| **Background load** | Do compaction, backups, or snapshots overlap? |
| **Hot/cold partitions** | Are there many cold keys never read-repaired? |
| **Network partitions** | How long can regions/DCs disconnect? |
| **Operational coverage** | Can you tell which ranges have gone unrepaired longest? |
| **Business loss tolerance** | What is the impact of a missed delete or stale order? |

Repair schedules must **cover all required ranges within safe deadlines** derived from engine policies, rather than setting a blind "every 7 days" cron job and assuming safety.

## 42. Bringing Back a Very Stale Node: Do Not Simply Run Repair Immediately

A replica offline for a long time may have missed:

- Expired hints.
- Pruned replay logs.
- Tombstones already purged on surviving copies.
- Schema and topology changes.
- Mutations absent from old snapshots.

Rejoining an ancient node blindly risks data corruption or resurrection.

Runbooks should:

1. Identify the node's **last healthy sync/repair**.
2. Check offline duration against log/hint retention and tombstone grace.
3. Assess whether the node qualifies for **safe catch-up**.
4. If not, choose **rebuild/replace/initial sync** per system guidelines.
5. Keep the overly stale node out of authoritative reads/writes until safe.
6. Monitor bootstrap, streaming, compaction, and repair state.
7. Validate sample live keys, deleted keys, and data ranges.
8. Admit traffic only after passing health/consistency checks.

**No universal repair command rescues every replica that has been offline too long.**

## 43. When All Replicas Agree on the Wrong Value, Repair Cannot Help

Suppose all three replicas hold:

```text
O-100.status = PAID
```

yet business reality should be `CANCELLED` because a refund event never reached the source.

```text
R1: PAID
R2: PAID
R3: PAID
```

Read repair and anti-entropy see **identical replicas**, finding zero mismatch to fix. Data remains wrong against business invariants.

Similarly:

- A buggy script updated all replicas identically.
- A source event was dropped before entering the database.
- A multi-object transaction half-committed outside a proper protocol.
- An LWW policy dropped a meaningful update.
- A payment gateway recorded a charge absent from the app DB.

This requires **business-level reconciliation** against ledgers/event sources/authorities, not another Merkle repair pass.

## 44. Business Reconciliation: Ledgers vs. Actual State

Payment example:

```text
Payment gateway:
    chargeId = CH-101
    status = SUCCEEDED

Application orders DB:
    orderId = O-100
    paymentStatus = PENDING
```

The payment authority may be the gateway/ledger per contract; reconciliation must:

1. Look up payment by **idempotency key/`chargeId`**.
2. Verify amount, currency, merchant/tenant, and order mapping.
3. Compare committed states and timestamps.
4. Write an audited reconciliation record.
5. Apply a conditional/idempotent update to order state.
6. Emit outbox/events so projections catch up.
7. Investigate unprovable states.
8. Never re-charge merely because the order DB says `PENDING`.

This is **business reconciliation**, not Cassandra partition read repair. Both "fix divergence," yet their sources of truth and rules differ completely.

## 45. Never Overwrite Newer Versions During Repair

A classic race in application-layer reconciliation:

```text
T1: Reconciler reads source O-100 revision 18.
T2: Another request writes O-100 revision 19.
T3: Event revision 19 updates projection.
T4: Reconciler blindly writes revision 18 onto projection.
```

The projection regresses from revision 19 back to 18.

Enforce a guard:

```text
Apply source snapshot revision 18
    ONLY IF target revision < 18
    AND generation matches.
```

Compare-and-write must be atomic on the projection database. If revisions match yet content hashes differ, never silently ignore it; inspect mappings/transforms and resolve.

Likewise, in engine storage repair, never copy an arbitrary replica over another manually. Engines must follow their own **reconciliation and recovery rules**.

## 46. Incremental Watermark-Based Reconciliation

In event pipelines, `watermark/checkpoint` marks progress per contract.

```text
Source stream partition P:
    offset 100 -> event A
    offset 101 -> event B
    offset 102 -> event C

Consumer:
    lastFullyAppliedOffset = 100
```

Upon receiving 101:

```text
Apply event B.
Commit projection mutation.
Checkpoint 101 per safe protocol.
```

If the checkpoint saves **before** the projection commits, a crash skips event 101 on restart at 102. If the projection commits first and the checkpoint is lost, event 101 replays; **idempotency** is mandatory.

This yields a core principle:

> Without an atomic transaction spanning event checkpoints and target projections, design replay to be duplicate-safe and gap-detecting.

Watermarks alone do not prove projection content is right. A bug in a transformer can advance checkpoints to the latest offset while corrupting target payloads.

## 47. Metrics Framework for Repair and Convergence

```text
# Read path / mismatch
read_repair_attempts_total
read_repair_success_total
read_repair_failure_total
replica_digest_mismatches_total
read_latency_p95_p99
sstables_consulted_per_read
stale_read_observations_total

# Anti-entropy
repair_jobs_started_total
repair_jobs_completed_total
repair_jobs_failed_total
repair_ranges_completed
repair_ranges_overdue
repair_bytes_scanned
repair_bytes_streamed
repair_duration_seconds
repair_last_success_age_seconds
pending_repair_tasks

# Resource and retention
compaction_pending_bytes
disk_read_bytes_per_sec
disk_write_bytes_per_sec
network_replication_bytes_per_sec
disk_free_bytes
tombstone_age_distribution
hints_pending_and_expired

# Projection / application
source_projection_revision_lag
cdc_consumer_lag_seconds
projection_missing_keys
projection_stale_keys
delete_replay_conflicts
reconciliation_backlog
reconciliation_time_to_converge
duplicate_event_suppressed_total

# Business
ledger_mismatch_count
double_booking_violations
unknown_operation_outcomes
reconciliation_manual_review_count
```

Metric names vary by engine and may not all exist. Quantities like tombstone bytes or stale-read counts are sometimes proxies or samples. Never attribute precision to dashboards that underlying instrumentation lacks.

### Three Especially Critical Metrics

- **Repair coverage:** share of replica data ranges successfully repaired vs. total ranges needing repair.
- **Time since last successful repair:** age of the oldest unreconciled range/table.
- **Convergence lag:** how long source changes take to appear accurately across replicas/projections per contract.

Counting "repair jobs completed" alone misleads if one job covers very few ranges.

## 48. Alerting and Severity Management

Example alert tiers:

| Signal | Risk | Priority |
|---|---|---|
| Occasional read-repair mismatch | Temporary divergence may be normal | Monitor trends |
| Digest mismatch spike post-outage | Replica missed many writes | Check repair/backlog |
| Range repair overdue past tombstone safety | Resurrection/deletion risk | Urgent investigation |
| Hints expiring while replica stays offline | Missed mutations | Plan repair/rebuild |
| CDC consumer near retention expiry | Risk of unreplayable gap | Prioritize catch-up/backfill |
| Prolonged source/projection count mismatch | Stale search/reporting data | Reconcile and assess query impact |
| Deleted item reappears after repair | Potential correctness violation | Incident: block bad writes and fix |
| Payment ledger mismatch | Financial risk | Business incident, audited reconciliation |
| Repair pushes p99 past SLO | Background load too high | Throttle/reschedule, never disable repair indefinitely |

Exact thresholds and windows depend on retention, RPO/RTO, query SLOs, business risk, and actual repair speed.

## 49. Benchmarking Read Repair and Anti-Entropy

A sound benchmark induces **controlled divergence** in a test environment.

### Setup

```text
Replication factor: 3 (hypothetical).
Dataset: millions of keys.
Workload:
    70% point reads
    20% updates
    10% deletes/TTLs
```

Test flow:

1. Take R3 offline.
2. Write a subset of keys under allowed consistency policies.
3. Bring R3 back online.
4. Measure **read repair on queried keys**.
5. Measure **anti-entropy on unread keys too**.
6. Measure deletes/tombstones requiring preservation.
7. Observe p95/p99 latency and resource costs during repair.
8. Sample-compare across all replicas post-completion using supported tools.

### Comparison

| Test Configuration | What to Observe |
|---|---|
| Normal read traffic only | How much do hot keys heal? Do cold keys stay diverged? |
| Policy-configured read repair | Read latency, mismatches, write overhead |
| Throttled anti-entropy | Coverage, duration, foreground p99 |
| Aggressive anti-entropy (test only) | CPU/network contention and write stalls |
| Hints delivered successfully | How many mutations caught up? |
| Hints past retention | Does repair fix remaining divergent keys? |
| Deletes while one replica offline long | Tombstone semantics and resurrection risk |
| Projection consumer paused | Do snapshots/CDC backfills recover completeness? |

Never alter production storage files manually to "induce divergence." Fault injection must use supported tools, bounded blast radius, and verified backups/recovery.

## 50. Testing Read Repair on Queried vs. Unqueried Keys

A basic test:

```text
Given:
    R1: K1=v8, K2=v8
    R2: K1=v8, K2=v8
    R3: K1=v7, K2=v7

Action:
    READ K1 via a path capable of detecting stale R3.
    Never READ K2.

Expected conceptually:
    K1 can be read-repaired per policy if R3 participates.
    K2 is not fixed solely by reading K1.
```

Then run anti-entropy over the range containing K2:

```text
Repair range containing K2.
```

Divergent copies should be detected and converge per engine protocol once repair succeeds.

**Note:** a specific engine might run background processes that catch K2 up before the test finishes. Control background tasks before drawing conclusions about read repair; never infer purely from final state.

## 51. Testing Deletion Resurrection

Model:

```text
T0: R1/R2/R3 all hold K=value.
T1: R3 offline.
T2: Delete K on R1/R2 under appropriate policy.
T3: Wait per approved test scenario.
T4: R3 returns.
T5: Repair/replay/catch-up.
```

The test must confirm:

- Contract-compliant GETs never return K alive after confirmed deletion.
- Repair never resurrects K from R3.
- Tombstones are retained and purged per real policy.
- If R3 exceeded safety windows, the runbook rebuilds rather than blindly merging old data.
- Replicas are declared converged only after completion.

Never shorten `gc_grace_seconds` in production to run tests. In test environments, understand exact mechanics and never treat one passing run as universal proof.

## 52. Case Study: After an Outage, Some Orders Show Old Status

Context:

```text
Cluster has 3 replicas.
One replica was offline for 2 hours.
During that time:
    100,000 orders transitioned PENDING -> PAID.
    2,000 orders were CANCELLED or DELETED.
Old replica comes back online.
```

An app spots mismatches when reading some orders:

```text
R1: O-100 = PAID
R2: O-100 = PAID
R3: O-100 = PENDING
```

### Layer-Accurate Remediation Workflow

**Step 1 – Classify:** is this source-DB replica divergence or projection/search lag?

If authoritative source reads are right while UI search shows `PENDING`, reconcile the search projection. If source replicas differ, use supported internal repair.

**Step 2 – Inspect metadata:** node status, replication lag, hints, repair status, tombstone age, topology.

**Step 3 – Assess offline duration:** eligible for catch-up/repair or past safe retention limits?

**Step 4 – Run controlled repair/resync:** prioritize affected ranges, throttle I/O, and track coverage.

**Step 5 – Verify:** not just one `PAID` order, but also **`CANCELLED/DELETED`** orders and unread cold keys.

**Step 6 – Fix projections if needed:** CDC replay or revision-guarded snapshot/backfill.

**Step 7 – Business reconciliation:** if the payment gateway recorded a charge absent from order authority, resolve via `operationId` and ledger rather than poking replicas directly.

**Step 8 – Prevent recurrence:** repair schedules, long-offline alerts, retention sizing, recovery runbooks, and load tests.

Never react by "issuing reads across all orders in a loop to self-heal" — that floods traffic without guaranteeing full coverage.

## 53. Safe Divergence Investigation Runbook

A practical runbook includes:

1. **Identify symptoms:** stale reads, missing keys, duplicate state, resurrected deletes, or read-model lag?
2. **Locate the layer:** storage replicas, external projections, caches, analytics, or business ledgers?
3. **Record scope:** cluster, version, RF, DC, table, token range, operation IDs, incident window.
4. **Assess safety:** are APIs confirming bad decisions? Which paths must be blocked, rerouted, or failed closed?
5. **Check quorum/leader/consistency:** read/write CLs, replication lag, hints, and authority.
6. **Check retention:** tombstone grace, CDC logs, oplogs, backlogs, snapshots.
7. **Choose the right mechanism:** read repair, scheduled anti-entropy, log catch-up, full resync, projection rebuild, or business reconciliation.
8. **Estimate resources:** disk headroom, CPU, network, streaming, compaction, foreground p99.
9. **Execute with bounds:** by range/tenant with checkpoints.
10. **Watch convergence:** per-key/range metrics, mismatches, and last success.
11. **Check deletes/TTLs and invariants:** not just live data.
12. **Report outcomes:** repaired, pending, unknown, manual review, and unverified areas.
13. **Postmortem:** why did the replica miss mutations, and why did monitoring not catch it sooner?

**Never edit storage replica files directly to "sync" data** when the engine has replication/recovery protocols. Bypassing the protocol corrupts metadata, timestamps, tombstones, and commit ordering.

## 54. Common Mistakes

**"Quorum reads/writes are enabled, so repair is unnecessary."** Overlapping quorums support read/write guarantees per protocol; replicas that missed mutations still need convergence.

**"Read repair fixes the whole table."** Read repair touches only queried keys/ranges and participating replicas per policy.

**"Hinted handoff is all we need."** Hints have finite retention/coverage and are not full-dataset anti-entropy.

**"Merkle trees know which data is right."** Hashes detect mismatches; reconciliation rules pick the effective value.

**"Picking the largest app `version` field is always right."** Storage engines use their own timestamps/terms/tombstones; app versions have separate scopes.

**"Purging tombstones early speeds up divergence cleanup."** Risks resurrecting deleted data from stale replicas.

**"Run repair as parallel as possible."** Saturates disk/network, spikes p99, and starves headroom.

**"Repair succeeded means all read models are right."** Search indexes, caches, and aggregate tables have separate pipelines/consistency.

**"Equal row counts across two tables mean identical data."** Disjoint key sets can share identical counts.

**"Every NoSQL database has read repair and `nodetool`."** MongoDB, DynamoDB, Redis, Couchbase, and search engines use different mechanisms.

**"Redis `PSYNC` is Merkle anti-entropy."** `PSYNC` replays offsets/backlogs, not range hash comparisons.

**"GSIs/CDC always update synchronously with source transactions."** Follow actual API/service semantics, never assumptions.

**"Post-commit timeout means uncommitted; retry with a new `operationId`."** Causes duplicate business side effects.

**"Matching versions mean matching content."** Transformer bugs, event gaps, or schema mismatches can yield identical revisions with wrong payloads.

**"Any long-offline node can always be safely repaired."** Some require rebuilds once hints/logs/tombstones expire.

**"Once replicas match, business state is definitely right."** All copies can converge onto the same wrong state; business-authority reconciliation is required.

## 55. Lab Exercise 1: Three Replicas and Read Repair

Given:

```text
N = 3
R1: K = value@t8
R2: K = value@t8
R3: K = value@t7

Read 1: contacts R1 and R2.
Read 2: contacts R2 and R3.
```

Questions:

1. Must Read 1 detect that R3 is stale?
2. How can Read 2 detect the mismatch?
3. If repair updates only R3 for K, are other keys in the range fixed?
4. If `value@t7` is actually a tombstone with a timestamp newer than `t8`, is checking the value suffix enough?

**Hints:**

- Read 1 never contacts R3, so it need not detect it.
- Read 2 compares data/digests and reconciles per engine rules.
- Other keys are untouched; anti-entropy is needed.
- Must evaluate real **mutation/tombstone ordering**, never suffixes in value strings.

## 56. Lab Exercise 2: Choosing Repair vs. Resync

A system includes:

```text
A. Cassandra table diverged after a brief node outage.
B. MongoDB secondary lagged past oplog retention.
C. Redis replica still within valid replication backlog.
D. Redis replica lost required backlog.
E. OpenSearch projection missed CDC events.
F. Payment order status differs from gateway ledger.
```

Pick the mechanism at the right layer:

| Scenario | Mechanism to Consider |
|---|---|
| A | Hints/read repair/anti-entropy per Cassandra policy |
| B | Initial sync/resync/recovery per MongoDB runbook |
| C | Redis partial resync/offset catch-up |
| D | Redis full resync/snapshot per protocol |
| E | CDC replay if logs remain; otherwise snapshot/backfill and reconciliation |
| F | Business reconciliation via `operationId`/ledger |

Explain why no single universal `repair` command fits every scenario.

## 57. Lab Exercise 3: Tombstones and Offline Windows

Suppose:

```text
T0: X is alive on R1/R2/R3.
T1: R3 goes offline.
T2: DELETE X on R1/R2.
T3: R3 stays offline across multiple compaction cycles.
T4: R3 comes online.
```

Questions:

1. Why must DELETE metadata be retained in some systems?
2. What can happen if tombstones purge before R3 learns of DELETE?
3. Does hinted handoff always retain delete mutations after a very long outage?
4. When should a node be rebuilt instead of normally repaired?
5. Which metrics should alert before crossing safety thresholds?

**Answer outline:** tombstones prevent resurrection; hint retention is finite; repair cadence, delete age, replica offline duration, and range coverage must be monitored together.

## 58. Lab Exercise 4: Rebuilding a Search Projection

Source:

```json
{
  "orderId": "O-100",
  "generation": 3,
  "revision": 21,
  "status": "CANCELLED",
  "deleted": false
}
```

Projection:

```json
{
  "orderId": "O-100",
  "generation": 3,
  "revision": 19,
  "status": "PAID"
}
```

While the reconciler reads source revision 21, event revision 22 also reaches the projection.

Tasks:

1. Write an **atomic conditional apply** predicate so snapshot revision 21 never overwrites revision 22.
2. Explain why `generation` must be checked.
3. Explain why snapshots and event logs need compatible checkpoints.
4. If revision 22 is a delta and revision 20 was lost, is jumping straight 19→22 safe?
5. If the source hard-deleted a record and a GET returns not-found, how do you avoid accidental deletion from a stale read?

**Hint:** use source revision/generation, `eventId`, gap detection, tombstones, and source-of-truth semantics; never blindly overwrite.

## 59. Acceptance Criteria for a Convergence Strategy

| Code | Criterion | Evidence |
|---|---|---|
| AC-01 | Replica recovering from an outage converges per policy | Replica comparison/repair test |
| AC-02 | Unread cold keys still have a repair mechanism | Anti-entropy coverage test |
| AC-03 | Expired hints do not leave data permanently diverged | Repair/rebuild scenario |
| AC-04 | Deletes do not resurrect after recovery within promised bounds | Tombstone/failover test |
| AC-05 | Stale copies never overwrite newer mutations | Concurrent repair/write test |
| AC-06 | Repair completes across all required token ranges | Range completion/checkpoint |
| AC-07 | Repair does not push p99/storage past limits | Mixed-load benchmark |
| AC-08 | Projections support safe backfills/replays | Snapshot+CDC test |
| AC-09 | Duplicate CDC events never repeat business side effects | Idempotency test |
| AC-10 | Event gaps are detected rather than silently skipped | Missing-sequence test |
| AC-11 | Source/projection reconciliation checks keys/content, not just counts | Key-hash diff test |
| AC-12 | Ambiguous commit outcomes never blindly retry | Operation status/idempotency test |
| AC-13 | Uncertain fixes route to manual review | Reconciliation case review |
| AC-14 | Overly stale nodes trigger rebuild procedures | Expired-retention recovery drill |
| AC-15 | Repair age, lag, and coverage metrics have active alerts | Monitoring/alert test |

Specific bounds for convergence time, network bandwidth, p99, and projection lag must be set per project based on RPO/RTO, retention, workload, and business risk.

## 60. Workflow for Choosing the Right Mechanism per System

```mermaid
flowchart TD
    A[Detect data divergence] --> B{Where is the divergence?}
    B -->|Source replicas| C{Which replication family?}
    C -->|Dynamo/LSM repair| D[Read repair / anti-entropy / hints]
    C -->|Leader log| E[Log catch-up / initial sync / recovery]
    C -->|Managed service| F[Inspect service replication and contract]
    B -->|Read model/cache| G[Snapshot + CDC replay / versioned rebuild]
    B -->|Business ledger| H[Reconcile operationId, invariants, and source of truth]
    D --> I[Check deletes/tombstones and retention]
    E --> I
    F --> I
    G --> J[Version/generation guards and idempotency]
    H --> J
    I --> K[Assess safety, durability, repair headroom]
    J --> K
    K --> L[Execute with checkpoints and rate limits]
    L --> M[Verify post-repair diffs, p99, and invariants]
    M --> N[Track lag, coverage, and repair age]
```

Adoption steps:

1. Classify whether divergence lives in **source replicas, projections, caches, or business state**.
2. Identify the exact product's **source of truth** and conflict resolution rules.
3. For Cassandra/Scylla/Riak, plan read repair, hints, and anti-entropy per version docs.
4. For leader/log-based systems, plan oplog/log catch-up, resync/rollback, and snapshots.
5. For managed services, rely on published APIs/metrics rather than assuming direct replica-repair access.
6. For CDC projections, use snapshot+replay, revision guards, gap detection, and idempotency.
7. For business mismatches, use ledgers/`operationId`/invariants and audit workflows.
8. Before repairing, verify **tombstone grace, log retention, offline duration, and topology**.
9. Throttle resources, split scope by range, and track checkpoints and resumability.
10. Verify **hot/cold keys, deleted records, snapshots, and business correctness**.
11. Alert on repair age, lag, expiry risks, and pending backlogs.
12. Never declare convergence merely because one read looked right or a job exited 0.

## Conclusion

**Read repair** and **anti-entropy** both aim to converge replicas, yet they are not the same. Read repair detects and fixes divergence **on read traffic** within the scope of queried replicas; anti-entropy proactively reconciles **even unread cold keys**, typically by token range using **Merkle trees** or equivalent digest structures. Hinted handoff, log replay, partial/full resync, and snapshot recovery assist convergence yet differ in **coverage and retention bounds**.

In **Cassandra, ScyllaDB, or Riak**, read repair and anti-entropy are direct operational concerns; in **MongoDB, Redis, DynamoDB, Couchbase, and Elasticsearch/OpenSearch**, you must follow each system's replication/catch-up/recovery protocol rather than applying a generic "repair" command mechanically. At the application layer, **CDC read models, search indexes, caches, and ledgers** require **separate reconciliation** grounded in the source of truth, versions, idempotency, and checkpointed snapshots/replays.

**Quorums do not repair all replicas automatically; Merkle trees do not pick business truth; repair does not replace backups, durability, or transactional consistency.** A trustworthy strategy protects **deletes/tombstones and acknowledged writes**, maintains **scheduled cold-data repair, stale-node rebuild procedures, coverage metrics, and convergence tracking**, and stays within foreground p99 budgets. The ultimate goal is not merely making copies "identical," but ensuring **they converge per protocol and uphold committed business guarantees**.
