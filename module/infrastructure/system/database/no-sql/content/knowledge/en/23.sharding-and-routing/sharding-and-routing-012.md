# Changing Shard Keys and Limits of Moving Live Data

In distributed NoSQL systems, the **shard key** (partitioning key / routing key) determines which partition a record or group of records belongs to, directly governing **storage placement, read targeting, parallelism, partition hotness, and transaction cost**. Early shard key decisions often rest on small datasets and light workloads; as the application grows, the chosen key can overload one shard while leaving others idle.

Yet **changing a shard key** is nothing like renaming a field in JSON. When key values dictate data location, changing the key definition can trigger **redistributing millions or billions of records**, rebuilding indexes, updating routers, shifting read/write paths, migrating traffic, and handling concurrent mutations **while data remains live**.

This lesson belongs to **Database No SQL → Sharding and Routing**, focusing on two tightly linked questions:

1. **When and how should you change a shard key?** Distinguishing changing a key value on a single entity, changing the key definition for an entire collection/table, refining key components, rebalancing shards, and moving a dataset across clusters.
2. **Which limits make moving live data hard?** Copy throughput, incoming write rates, temporary disk space, dual-write/backfill correctness, routing cutover, cross-shard transactions, TTL/deletes, retries, rollbacks, and engine-specific behaviors.

The goal is not memorizing a “reshard” command, but designing a transition that is **measurable, resource-bounded, recoverable on failure, and safe from silently losing or duplicating data**.

> Online resharding APIs and capabilities **vary by product and version**. MongoDB offers direct resharding mechanisms in supported releases; DynamoDB does not allow modifying a table's primary key as an in-place schema change; Cassandra/ScyllaDB, Redis Cluster, and Elasticsearch each organize partitions differently. Never apply one engine's runbook to another.

## 1. What Does a Shard Key Determine?

A large dataset is divided across multiple **shards**:

```text
Client
   |
   v
Router / Coordinator
   |
   +--- Shard A: a portion of data
   |
   +--- Shard B: a portion of data
   |
   +--- Shard C: a portion of data
```

Given a record like:

```json
{
  "tenantId": "T1",
  "orderId": "O-1042",
  "createdAt": "2026-11-14T08:00:00Z",
  "status": "PAID"
}
```

A system can route by `tenantId`, by `orderId`, by `(tenantId, orderId)`, by a hash value, by a time window, or by an engine-specific partition/routing key.

The shard key affects:

- **Data placement:** which shard stores the record.
- **Query targeting:** whether query filters pinpoint the target shard(s).
- **Write distribution:** whether requests spread evenly or pile onto one shard.
- **Locality:** whether data used together sits close together.
- **Transaction cost:** whether business operations must span multiple shards.
- **Movement cost:** how much data must be copied during redistribution.
- **Unique constraints and key semantics:** some databases restrict cross-shard uniqueness.
- **Security/isolation:** whether a large tenant inflicts hotspots on other tenants.

**A shard key is not automatically synonymous with a primary key or business ID.** One system uses `_id` for document identity while routing on another field; another embeds the partition key inside the primary key; another uses an optional index routing key.

## 2. Distinguishing Operations Often Lumped Together as “Changing the Shard Key”

| Operation | What Changes? | Must Data Move? |
| --- | --- | --- |
| **Change a shard key value on one record** | One order moves its routing value from A to B | Record placement may need to move; not all engines support direct updates |
| **Change a collection/table shard key definition** | From `tenantId` to `(tenantId, orderId)` or hashed key | Usually requires redistributing data or building a new structure |
| **Refine shard key** | Append a suffix field under supported mechanisms | May not trigger immediate full-data resharding; does not automatically cure every hotspot |
| **Rebalance chunks/ranges/slots** | Keep the key function, change which shard owns part of key space | Moves data ranges without changing the key definition |
| **Add a shard/node** | Add storage/compute capacity | May trigger rebalancing; key stays identical |
| **Split out a large tenant/collection** | Change topology or ownership unit | Copies a subset of data |
| **Build a new table/index** | Create an access model with a different partition key | Requires backfill and syncing incoming writes |
| **Rename an ordinary field** | Schema/document representation | Does not inherently alter routing keys |

A very common production mistake: operations teams spot a hot shard and demand “change the shard key”, when all that is needed is **splitting a range, rebalancing, isolating a tenant, or adding shard capacity**. Conversely, if all writes for one tenant still route to a single indivisible partition, adding servers without changing the key **may fail to fix the hotspot**.

## 3. Example: A Shard Key That Works Early On but Fails at Scale

Suppose an e-commerce app has an `orders` table:

```text
orders:
    tenantId
    orderId
    customerId
    status
    createdAt
    totalMinor
```

Initially chosen:

```text
shardKey = tenantId
```

Reason: APIs typically query all data for one tenant, giving good locality.

After a year, however:

```text
Tenant T1: 60% write traffic.
Tenant T2: 15%.
Other tenants: 25%.
```

If all of tenant T1 is bound to a single shard/partition range indivisible under the current key definition, several symptoms appear:

- One shard/partition stays persistently hot.
- Write queues and p99 latency climb.
- Other shards sit with spare CPU/IOPS.
- Maintenance/moves for tenant T1 become massive.
- Queries by `orderId` without tenant scope must fan out.
- A write burst from T1 degrades co-located tenants.

A revised design can route by:

```text
tenantId + orderId
```

or an added **bucket/hash** value following explicit rules. Yet changing keys does not improve every query automatically: “all orders of tenant T1 by time” queries may now have to aggregate across multiple partitions.

## 4. When Is Changing the Shard Key Truly Necessary?

Signals worth investigating:

1. **Persistent hotspot:** the same partition/shard stays overloaded over time.
2. **Uneven distribution:** adding shards fails to relieve the bottleneck.
3. **Excessive scatter-gather:** critical queries hit far too many shards.
4. **Too-low key cardinality:** insufficient distinct values to split load.
5. **Monotonic keys:** writes always hit the trailing range.
6. **Asymmetric tenant growth:** one tenant outgrows original distribution assumptions.
7. **Shifting business access patterns:** previously queried by tenant, now mostly by order ID.
8. **Prolonged move operations:** chunks/ranges are too huge for balancing to make progress.
9. **Multi-shard transactions on hot paths:** co-updated data sits apart.
10. **Cost/scalability ceiling reached:** tuning alone cannot meet p99 and headroom goals.

Before resharding, verify: are query plans/indexes wrong, is imbalance due to a disabled balancer, are compaction/GC/network issues present, is traffic experiencing an unusual burst, or can a hot operation switch to an **atomic primitive** instead of read-modify-write on a hot key?

**Resharding is a data-architecture change, not the default answer to every latency spike.**

## 5. Build a Query Inventory Before Changing Keys

A design table:

| Query/operation | Primary input | Traffic share | SLO | Locality requirement |
| --- | --- | ---: | --- | --- |
| `GET order` | tenantId + orderId | 45% reads | Low p99 | Target one shard |
| `LIST customer orders` | tenantId + customerId, by time | 25% reads | Paginated | Needs index/read model |
| `LIST pending by store` | tenantId + storeId + status | 15% reads | Near real-time | Route by store |
| `UPDATE order status` | tenantId + orderId + version | 60% writes | Safe CAS | One authority per order |
| `COUNT daily revenue` | tenantId + day | 10% reads | Minutes of lag allowed | Aggregate |
| `DELETE tenant` | tenantId | Rare | Complete with audit | Enumerate all keys/ranges |

Figures are illustrative. From this table, answer:

- Which queries **must target an exact shard**?
- Which queries can use a **secondary index, materialized view, or search engine**?
- Which operations must atomically update multiple items?
- Is tenant isolation required at the shard level or only logically per tenant?
- Do any reads require read-your-writes or strong consistency?
- Which keys offer high enough cardinality, and how is traffic distributed across them?
- Should we change the key of the **source of truth**, or merely add a read model?

Changing the shard key just to relieve one hotspot while turning 80% of reads into scatter-gather is usually a poor trade-off.

## 6. Choosing a New Key: Dispersion vs. Targeting

A good shard key must match a **specific workload**, not merely possess many unique values.

Evaluation criteria:

- **Cardinality:** enough distinct values to divide load?
- **Skew:** is the key distribution severely skewed?
- **Write rate per key:** does a single hot key exceed one partition's ceiling?
- **Read locality:** do queries supply the key, or must they scatter?
- **Mutability:** does the key value change over an entity's lifecycle?
- **Growth:** will future data/traffic maintain a healthy distribution?
- **Time correlation:** does a monotonically increasing key create a hot trailing range?
- **Security:** does the key expose PII directly or leak tenant scope?
- **Uniqueness:** where must uniqueness constraints be enforced?
- **Operational migration:** how many bytes must move and what must be rebuilt?

Examples:

```text
Key A = tenantId:
    Easy tenant listing, yet whale tenants cause hotspots.

Key B = hash(tenantId, orderId):
    Better point-operation spread; tenant listing may fan out.

Key C = tenantId + bucket:
    Splits one tenant into multiple buckets; tenant reads scan buckets.

Key D = createdAt:
    Convenient time-range scans, yet new writes concentrate.
```

**No shard key is optimal for every query.** In NoSQL, you normally accept serving secondary queries via read models instead of forcing one key to serve everything.

## 7. Hash Sharding vs. Range Sharding During Key Changes

### Hash-Based Distribution

```text
partition = hash(key) mod numberOfBuckets
```

This is a conceptual formula; real systems may use virtual nodes, token ranges, consistent hashing, or distinct slot-to-shard mappings.

Pros: relatively even spread when inputs have good entropy. Cons: range scans on business fields do not follow shard order.

### Range-Based Distribution

```text
Shard A: customerId < 100000
Shard B: 100000 <= customerId < 200000
Shard C: customerId >= 200000
```

Pros: matching range queries target relevant spans. Cons: monotonic keys concentrate writes into the trailing range, or a range holds one ultra-hot value indivisible under the current key.

### Switching from Range to Hash

This can improve write distribution, yet forces data to **relocate** and alters range-query structure. Re-evaluate secondary indexes, sorting, pagination, and batch access—not write throughput alone.

## 8. Changing a Key Value on One Record vs. Changing the Whole Collection's Definition

Suppose an order contains:

```json
{
  "orderId": "O-100",
  "tenantId": "T1",
  "storeId": "S1"
}
```

If the routing key is `storeId`, moving the order from `S1` to `S2` can mean relocating that record.

In some engines, the key is part of an **immutable primary key**, requiring creating the new row and deleting the old row per protocol. In others, updating a shard key is supported subject to routing, upsert, and transaction conditions.

Compare that with:

```text
Collection is currently sharded by storeId.
We want the entire collection switched to tenantId + orderId.
```

That is **changing the routing function**, affecting nearly every record, metadata structure, index, and client. A single-record update mechanism does not solve a collection-wide redesign.

## 9. Rebalancing Does Not Change the Shard Key Definition

Suppose key range 1000..1999 currently lives on shard A, and the balancer moves it to B:

```text
Before:
    range [1000, 1999] -> Shard A

After:
    range [1000, 1999] -> Shard B

Every record's routing key:
    unchanged.
```

The goal is balancing load/storage across existing shards.

Engines provide **chunk migration, token ownership shifts, or hash-slot migrations**. None inherently create new keys or change application key schemas.

**When is rebalancing insufficient?** If a single shard-key value receives most traffic and that unit cannot split under the current key, moving it to another shard merely **relocates the hotspot** rather than splitting internal traffic.

## 10. “Online” Does Not Mean Zero Impact

When a system advertises **online resharding**, it typically means at least some operations keep running during the move under documented conditions.

It **does not automatically guarantee**:

- Zero increase in p95/p99 latency.
- Zero brief read/write pause during cutover.
- Zero spike in disk/network usage.
- No restrictions on transactions, indexes, or operations.
- Zero aborted or retried requests.
- No need for extra temporary capacity.
- Effortless rollback at any point.
- Support for resharding any collection on every version.
- Apps using direct shard routing keep working unchanged.

When reading product docs, check the **exact definition of online**: which operations continue, critical-section windows, disallowed concurrent commands, resource budgets, and failure recovery.

## 11. The Problem of Copying a Continuously Mutating Source

A collection holds 2 TiB of data. A migration job starts copying at T0:

```text
T0:
    Source snapshot captures record versions at T0.

T1:
    Application continues INSERT, UPDATE, DELETE.

T2:
    Snapshot copy finishes.

T3:
    Cut over to new target.
```

If you only copy the T0 snapshot and cut over, mutations between T0 and T3 **do not appear automatically** on the target. For live data, you need:

- **Change capture** from source (log/CDC/event stream) replayed to target; or
- **Dual-write** under a consistency and recovery protocol; or
- **Stop-the-world write pause** long enough for a final copy, if downtime is allowed; or
- **Engine-managed online resharding** handling copy, catch-up, and cutover internally.

A “copy then flip router” approach that ignores writes arriving during copy is **unsafe**, even if the copy tool reports 100% completion.

## 12. Four Common Strategies

| Strategy | How It Works | Best Fit | Main Risks |
| --- | --- | --- | --- |
| **Engine-managed online resharding** | Engine handles copy, catch-up, metadata swap | Product supports your exact use case | Version limits, resources, critical section |
| **New table/collection + snapshot + CDC** | Build new target, stream deltas, cut over | Major primary-key/schema overhaul | Event gaps, lag, consistency, transforms |
| **Dual-write application migration** | App writes source and target during phases | No suitable CDC or custom protocol | Partial success, ordering, rollback |
| **Offline/bounded maintenance migration** | Pause writes, copy, switch | Small workloads or maintenance windows | Downtime / queue backlog |

Some migrations combine approaches—such as snapshot + CDC paired with dual reads for verification—but never layer mechanisms without making **who is the source of truth** explicit in every phase.

## 13. Online Resharding State Machine

A typical workflow:

```mermaid
flowchart TD
    A[Plan: new key and capacity] --> B[Prepare target/routing metadata]
    B --> C[Snapshot & bulk copy]
    C --> D[Replay live changes from matching checkpoint]
    D --> E{CDC lag still high?}
    E -->|Yes| F[Throttle/catch-up, continue processing]
    F --> D
    E -->|No| G[Validate target and routing]
    G --> H[Bounded critical section / cutover]
    H --> I[Route traffic to target]
    I --> J[Observe, reconcile, and rollback window]
    J --> K[Retire old source once proven safe]
```

Exact stages depend on the engine. You need **observable states** and **phase transition gates**, not a checkpoint-less cron script running for hours hoping to finish.

## 14. Consistent Snapshots: Pinpointing the Exact Copy Boundary

A valid snapshot ties cleanly to a position where the change stream can resume.

Example:

```text
T0: Source snapshot tagged with LSN/clusterTime S.
T0..T1: Bulk copy data at snapshot S.
T1..T2: Replay changes after S.
T2: Catch up to watermark W.
T3: Cut over once consistency/lag contract holds.
```

If the “snapshot” is really an **inconsistent multi-hour scan**, keys may be read at differing points in time. Algorithms exist to tolerate fuzzy scans, yet require replay/dedup/ordering rules so changes are never missed or overwritten. Never assume an ordinary table scan equals a collection-wide transactional snapshot.

### Handling Engines Without Global Snapshots

- Record the CDC offset before scanning and replay from there per protocol.
- Attach revisions to every record for conditional apply on target.
- Run multiple scan passes until mismatches converge below rules.
- Apply a brief write freeze after catch-up to finalize state.
- Cut over per entity/tenant rather than whole collection if single-owner routing is guaranteed.

Prove these mechanisms with **invariants and tests**, not merely equal record counts.

## 15. Change Data Capture (CDC) for Post-Snapshot Writes

A CDC stream may carry:

```text
seq 100: INSERT O-1, revision 1
seq 101: UPDATE O-2, revision 8
seq 102: DELETE O-3, revision 6
seq 103: UPDATE O-1, revision 2
```

Target replay must satisfy:

1. Every relevant event is captured from the proper checkpoint.
2. No event drops due to expired log retention.
3. Duplicate events process safely.
4. Updates to the same entity never apply out of order.
5. Deletes are never resurrected by stale events.
6. All transformations compute the exact new shard key.
7. When keys change, stale data at old locations is handled cleanly.
8. Checkpoints allow gap-free restarts.

**“At-least-once” CDC does not automatically yield exactly-once state.** Target writes need idempotency and conditional revision guards.

## 16. Dual-Write Does Not Automatically Create Atomicity Between Two Stores

A seemingly simple path:

```text
Application writes old store.
Application writes new store.
```

Failure cases arise immediately:

```text
Write old: SUCCESS.
Write new: TIMEOUT.

Or:
Write new: SUCCESS.
Write old: FAIL.
```

And reordering:

```text
Request A updates v10 -> v11.
Request B updates v11 -> v12.

Target receives B before A.
```

If target lets v11 overwrite v12, migration introduces a **state regression**.

### Requirements for Dual-Write

- Define **which store is authoritative** for commits.
- Carry an **operationId** or sequence for replay/dedup.
- Record every write in a **durable change log/outbox** or repairable recovery log for target failures.
- Enforce **version/generation guards** when applying to target.
- Maintain retry budgets, dead-letter/repair workflows, and gap monitoring.
- Never acknowledge “committed in both” when only one side succeeded.
- Specify behavior for deletes, TTLs, batches, and multi-item transactions.

**Two sequential API calls are not a distributed transaction.** If business rules demand atomicity across both, use a supported distributed protocol or pick another migration strategy.

## 17. Why Outbox Often Beats Blind Dual-Write

One pattern:

```text
[Client command]
       |
       v
[Source transaction]
    update authoritative record
    append outbox event with operationId/revision
       |
       v
[Outbox consumer]
    apply to target new shard layout
    checkpoint after safe apply
```

When the source can atomically persist data plus an outbox record, post-commit evidence exists for the target to catch up even across temporary target outages.

Issues still needing design:

- Consumers can receive duplicate events.
- Events can arrive out of key order.
- Outbox/streams have retention and capacity limits.
- Source transactions have size ceilings.
- Target projections require atomic compare-and-apply.
- If the source lacks atomic outbox support, pick an equivalent mechanism or explicitly handle dual-write failures.

Outbox does not magically create “exactly-once across two databases”. It enables **reliable eventual migration** when paired with idempotency and replay.

## 18. Cutover: Shifting the Entire System to New Routing

**Cutover** is the moment applications/routers treat the new layout as the authoritative serving owner.

The tricky race:

```text
T1: A request routed to the old shard before cutover.
T2: Metadata flips to the new shard.
T3: Request T1 finally commits on the old shard.
```

If deltas after T2 stop replaying, T1's change is lost on the target.

A cutover protocol must address **in-flight writes**:

- Fence/drain writes belonging to the old generation.
- Continue CDC up to a verified boundary.
- Use routing epochs/fencing to reject old writers post-cutover.
- Only ACK operations after authoritative commit confirmation.
- Coordinate consistent router metadata rollouts.
- Allow retries/redirects to the new owner carrying the original `operationId`.
- Distinguish unreceived requests from committed requests whose responses dropped.

Flipping a config flag on one node and letting others drift gradually invites **split-brain routing**.

## 19. Epochs and Fencing Write Authority After Migration

One model:

```text
Routing epoch 41:
    Order O-100 owner = shard A.

Routing epoch 42:
    Order O-100 owner = shard B.
```

After cutover:

```text
Write request with epoch 41:
    must not commit autonomously on old owner once epoch 42 is authoritative.

Write request with epoch 42:
    processed per protocol on shard B.
```

Generation tokens only work when **storage/routers actively validate them**. Simply updating `epoch=42` in a cache never stops a long-running worker from still writing to shard A.

**Never bolt custom application-level fencing onto an engine already running its own online migration protocol**, as it can conflict with internal metadata. Conversely, when building a custom migration between independent stores, an authority/epoch mechanism is often essential to prevent dual authoritative writers.

## 20. Stale Routers and Metadata Caches

Requests rarely address physical shards directly; they pass through routers or client libraries:

```text
Client -> Router cache -> Shard map
```

When data moves:

```text
Old:
    key range R -> Shard A

New:
    key range R -> Shard C
```

Stale routers must:

- Return redirect/retry signals if engine-supported.
- Detect stale metadata and refresh.
- Safely reroute requests.
- Account for requests already in flight at the old owner.
- Prevent A→C→A bounce loops from version-skewed caches.

Measure **routing metadata propagation lag** and **stale route errors**. Updating a central map while clients hold long cache TTLs can cause minutes of errors or misrouted writes.

Never let clients compute shard IDs straight from business keys if the system provides an official router/partition map.

## 21. Dual Read Paths During Transition

A phased plan might look like:

```text
Phase 1: reads old, writes authoritative old -> target catching up.
Phase 2: shadow reads new for comparison, production returns old.
Phase 3: cut over reads/writes to new.
Phase 4: keep old read-only for rollback/audit window.
Phase 5: retire old.
```

**Shadow reads** catch broken schema transforms, missing records, or altered query semantics. Yet never declare “new is valid” solely from:

```text
COUNT(old) == COUNT(new)
```

Two sets can have matching counts yet differ in keys or statuses. Compare:

- Key sets per tenant/range.
- Revisions/generations.
- Canonical content hashes post-transform.
- Tombstones/deletes.
- Secondary index/query results.
- Pagination and sort order.
- Critical business invariants.

Shadow reads must never trigger side effects or overload production SLOs.

## 22. Dual-Read Fallbacks Can Mask Bugs

Some migrations implement:

```text
GET key:
    try new;
    if not found -> try old.
```

This compatibility trick carries two major risks:

**First:** if a record was **deleted on new** while a copy lingers on old, fallback resurrects deleted data in API responses.

**Second:** if new suffers an infrastructure error, fallback may serve stale data on an API requiring strong consistency.

Any fallback must know:

- Does missing mean **never existed** or **deleted**?
- Is new currently authoritative?
- Does the business contract allow reading old?
- How do versions/generations compare across copies?
- Which migration state/epoch governs selection?

Never treat a bare `null` as permission to read old and copy back into new.

## 23. Deletes and TTL During Migration

Suppose:

```text
T0: Backfill copies user U to target.
T1: User requests deletion of U on source.
T2: CDC delete lags behind.
T3: Cutover.
```

If target misses the DELETE at T3, user U reappears after cutover.

Requirements:

- Copy **tombstones/delete markers** or replay delete events.
- Ensure CDC watermarks cover all pre-cutover deletes.
- Retain generations/revisions to reject stale replays.
- Never blindly reset TTLs on copy if policy mandates original expiration timestamps.
- Distinguish soft deletes from hard deletes and GDPR/privacy workflows.
- Record deletion audit trails when required.
- Never retire the old dataset until contract-compliant delete propagation is verified on new.

TTL is typically a **lifecycle property**, not just a static column. Copying a nearly expired record with a fresh full TTL accidentally extends retention.

## 24. Idempotency Across Live Writes and Cutover

A request can replay across cutover:

```text
T0: Client sends Reserve(orderId=R1).
T1: Old source commits.
T2: Response drops.
T3: Cutover to new.
T4: Client retries Reserve(R1).
```

If new lacks the operation record, stock may be deducted twice.

Design requirements:

1. Stable `operationId` supplied by client/caller.
2. Idempotency records included within migration scope.
3. Prior outcomes migrated and queryable on target after cutover.
4. Same `operationId` triggers business effects at most once.
5. Retries can replay the committed result.
6. Ambiguous commit outcomes get reconciled rather than assumed “failed”.

**Migration must never break idempotency contracts** merely because shard layouts changed.

## 25. Event Ordering and Version Guards

Suppose target receives:

```text
event rev=10: status PENDING
event rev=12: status PAID
event rev=11: status PROCESSING (arrives late)
```

Applying blindly leaves target stuck at `PROCESSING` while source is `PAID`.

A full-state guard rule:

```text
IF event.generation = currentGeneration
   AND event.revision > target.revision
THEN apply event snapshot;
ELSE ignore stale event.
```

For **delta** events, you cannot simply skip intermediate revisions and stay correct; you must detect **gaps**, fetch a fresh snapshot, or replay strictly in order.

Never assume `updatedAt` is a reliable ordering token under clock skew and multi-primary writes. Pick a **revision/sequence** with clear authority and scope.

## 26. Moving Data Is More Than Business Payloads

A 1 TiB business collection also brings along:

- Primary and secondary indexes.
- Local replication factor.
- Materialized views or lookup tables.
- CDC/outbox logs.
- TTL/tombstone metadata.
- Search indexes and analytics projections.
- Backups/snapshots.
- Routing metadata and chunk maps.
- Transaction/session state.
- Cache keys.
- Idempotency/uniqueness records.
- Schema validation, encryption, and configuration.
- Monitoring tags and operational dashboards.

**Migration cost often exceeds live payload size.** Especially during old/new overlap, index builds, replica copies, write logs, and compaction consume substantial temporary space.

Estimate capacity using **physical bytes moved and rewritten**, not raw business JSON size.

## 27. Limit #1: Effective Available Bandwidth

Minimum bulk copy duration under a simple model:

\[
T_{\min} =
\frac{D_{\text{must-copy}}}
{B_{\text{effective}}}
\]

Where:

- \(D_{\text{must-copy}}\): bytes that must actually transfer under topology/replica policy.
- \(B_{\text{effective}}\): sustainable bandwidth left for migration after reserving headroom for normal workloads.

For **6 TiB** over **100 MiB/s** effective throughput:

\[
T_{\min}
=
\frac{6 \times 1024 \times 1024\ \text{MiB}}
{100\ \text{MiB/s}}
\approx 62,915\ \text{s}
\approx 17.5\ \text{hours}.
\]

This is an **ideal lower bound for bulk copy alone**, excluding:

- Network protocol overhead.
- Compression/serialization.
- Index rebuilds, replicas, and scratch space.
- CDC catch-up.
- Retries/rate limiting.
- Cutover and validation time.
- Hot ranges slower than average.
- Internal cluster moves crossing multiple network/disk paths.

If spare capacity drops to 40 MiB/s during peak hours, a 17.5-hour estimate no longer holds.

## 28. Limit #2: Data Continues Mutating During Copy

Suppose source emits mutations:

```text
Data transfer capacity: 100 MiB/s.
Change stream rate:      40 MiB/s.
```

In a simple shared-pipeline model, post-copy drain leaves **around 60 MiB/s net headroom** if sharing the same resource path with proportional replay cost. If the change rate rises to 120 MiB/s while target apply capacity caps at 100 MiB/s, backlog **keeps growing** and never converges for cutover.

Rule:

\[
\text{Sustainable apply throughput}
>
\text{Incoming change rate}
\]

so steady-state backlog shrinks, measured in **normalized equivalent cost units**.

Real systems are nuances-heavy: bulk copy and CDC may use separate workers/paths, writes carry variable size and index amplification, and one update can generate multiple index writes. Measure **actual lag**, not two raw mismatched byte counters.

### Example

```text
Initial CDC backlog:     180 GiB
Net drain rate:          30 MiB/s

Minimum drain time:
    180 * 1024 MiB / 30 MiB/s
    = 6144 seconds ≈ 1.7 hours
```

A write burst in the next hour shifts that estimate. Cutover gates should never rely naively on “100 events left” when those events could be huge batch mutations or uncommitted writes.

## 29. Limit #3: Disk Headroom and Duplication

During online migration, storage may concurrently hold:

```text
Old source data
    +
New target data
    +
Target indexes
    +
Migration logs / CDC retention
    +
Temporary compaction/snapshot outputs
    +
Replicas/backups per policy
```

Illustrative breakdown:

```text
Old data + index:          5 TiB
New data + index:          5 TiB
Migration temp/log:        1 TiB
Compaction/repair headroom:1 TiB

Peak total footprint:     12 TiB
```

This does not mean 12 TiB on **one single node**; account accurately per donor, recipient, shard, and replica. Yet failing to calculate **peak per node and per volume** risks filling a recipient disk mid-copy and stalling resharding.

Monitor:

- Free bytes and fill percentage per node.
- Newly built index size.
- Temporary file overhead.
- WAL/oplog/CDC log retention.
- Compaction backlog.
- Snapshots pinning old files.
- Backup quotas and object storage costs.

**Never plan at 100% disk utilization** hoping cleanup runs before space runs out.

## 30. Limit #4: Impact on Foreground Traffic

Migration competes with live users for resources:

| Resource | Used by Migration | Potential Impact |
| --- | --- | --- |
| CPU | Hashing/serialization/transform/index build | Query CPU, GC pauses |
| Disk reads | Snapshot scans, SSTable/page reads | GET p99, cache eviction |
| Disk writes | Target inserts, WAL, compaction | PUT latency / write stalls |
| Network | Bulk transfer, replication, CDC | Cross-region latency |
| Memory | Buffers, sorting, caches | Eviction / OOM risk |
| Connections | Copy workers / transactions | Pool exhaustion |
| Metadata/locks | Chunk maps, index/routing coordination | Routing/cutover pauses |
| Storage quota | Old + new copies | Throttling / full disks |

A job hitting maximum migration throughput in an isolated benchmark can break **production service SLOs**. In production, aim for the **fastest transfer rate that preserves p95/p99 and error budgets**, not reckless speed at any cost.

## 31. Throttling, Admission Control, and Backpressure

A practical strategy:

```text
Migration controller:
    maxReadMiBps: 80
    maxWriteMiBps: 60
    maxConcurrentRanges: 4
    minDiskFreePercent: 25
    maxForegroundP99Ms: 300
    maxCDCBacklogAgeSeconds: configured
```

Numbers illustrate policy knobs, not universal defaults available in every engine.

The controller dials down or pauses workers when:

- Foreground p99 breaches SLO.
- Disk write queues grow abnormally deep.
- Replica/CDC lag crosses thresholds.
- CPU/IOPS saturate.
- Recipients approach disk limits.
- Metadata/routing errors spike.

When throttling bulk copy, retain enough CDC capacity so delta backlog does not grow unbounded. Throttling without watching **convergence** risks dragging migration past log retention limits.

## 32. Why Ultra-Hot Keys Are Harder to Move Than Cold Keys

A hot partition might receive:

```text
1,000 updates/s on one logical key.
```

While copying that key's span, target state mutates constantly throughout snapshot and CDC catch-up. While clients still hit the old route, transferring authority must cleanly resolve **in-flight writes**.

Engine-dependent solutions:

- Per-key write serialization.
- Bounded pause/fencing at cutover.
- Conditional versioning and idempotency.
- Copying immutable history first, mutable state last.
- Epoch/metadata-consensus owner handoffs.
- Splitting hot aggregates or switching to atomic primitives pre-migration.
- Avoiding repeated back-and-forth moves of the same hot range.

If a single logical counter is red-hot, moving it to another shard merely **relocates the bottleneck**. You may need data-model changes, sharded counters, or single-writer queues matching invariants.

## 33. Jumbo Chunks, Indivisible Ranges, and Size Limits

In some range/chunk-sharding engines, a chunk/range grows huge or contains many documents sharing one shard-key value, making splitting difficult or impossible.

Symptom:

```text
Shard key = tenantId
Tenant T1 holds 500 GiB of data

Every row has tenantId = T1.
```

If routing only splits along `tenantId` boundaries, T1's data cannot split cleanly merely by adding nodes. Some engines provide alternate ways to move/balance or manage ranges depending on version.

Changing the key to `(tenantId, orderId)` or adding buckets introduces split points, **requiring migration** and re-evaluating query locality and uniqueness.

Never try fixing a “jumbo chunk” merely by cranking up balancer frequency when the root cause is an **indivisible partitioning unit**.

## 34. Range Moves Can Trigger Migration Churn

A cluster under shifting load may loop:

```text
Move range R from A -> B.
Minutes later, B runs hotter.
Move range R from B -> C.
Then move back again.
```

This is **thrashing/churn**. Constant data movement burns network/disk, causes cache misses, and spikes p99—often worse than the original skew.

Balancing policies need:

- **Hysteresis:** move only when imbalance is large enough and sustained long enough.
- **Cool-down periods** for recently moved ranges.
- **Hotspot detection** based on QPS/CPU, not bytes alone.
- **Move cost models** factoring bytes and write churn.
- **Per-node concurrency limits.**
- **Data locality/zone placement rules.**
- **Observability:** bytes moved, aborted moves, repeat moves.
- **Avoiding concurrent balancing** alongside heavy backups or index builds whenever possible.

**Storage balance does not equal traffic balance.** A tiny range absorbing 80% of writes runs far hotter than a huge cold range.

## 35. MongoDB: `reshardCollection`, `refine`, and Chunk Migration

Supported MongoDB releases offer distinct capabilities:

- **Collection sharding:** choosing the initial shard key.
- **Chunk/range migration and balancer:** changing data ownership **while keeping the key**.
- **`refineCollectionShardKey`:** extends an existing shard key by appending suffix fields in supported ways; not equivalent to reordering or dropping fields arbitrarily.
- **`reshardCollection`:** changes a sharded collection's shard key via supported server-coordinated copy, catch-up, and cutover.
- **Updating a document's shard-key value:** carries specific restrictions; distinct from resharding an entire collection.

Illustrative **command syntax** for discussion—not an instruction to run blindly:

```javascript
db.adminCommand({
  reshardCollection: "shop.orders",
  key: { tenantId: 1, orderId: 1 }
});
```

Exact syntax, preconditions, required indexes, version/FCV compatibility, concurrency limits, and hashed/range reshard support **must be verified against your target cluster**.

### Pre-Flight Checklist

1. Do MongoDB version and FCV support old and new keys?
2. Is the collection in a supported topology and sharding mode?
3. Does the new key have required indexes and healthy distribution?
4. Are any unique indexes/constraints affected?
5. Are there special queries, transactions, bulk writes, or change streams?
6. Do collection size and write rates fit resource budgets?
7. Do donor/recipient shards have spare capacity and healthy metadata?
8. Do apps route cleanly via `mongos`/drivers without hardcoding shards?
9. Is there a pause/recovery/cutover runbook?
10. Is there a post-run validation and p99 monitoring plan?

**Refining does not immediately redistribute all existing data.** If the goal is fixing old skew, verify balancer/range behavior and split preconditions. Neither does **`reshardCollection` optimize every query automatically**; it changes the key function, so access patterns must match.

## 36. MongoDB: Uniqueness and Targeting After Changing Shard Keys

A collection previously queried:

```javascript
db.orders.findOne({
  tenantId: "T1",
  orderId: "O-100"
});
```

When the shard key changes, verify whether filters still allow the router to **target the right shard(s)**. Omitting a key component can trigger scatter queries.

For unique indexes on sharded collections, cluster-wide uniqueness carries **shard-key rules and limits** depending on version. Never assume `{orderId: 1}` enforces global uniqueness under every shard layout.

A design typically requires:

```text
Business identity = (tenantId, orderId).
Routing key = chosen field(s).
Uniqueness authority = index/guard/service with clear contract.
```

If the new shard key omits fields required for uniqueness, redesign duplicate prevention explicitly instead of hoping shard placement happens to catch conflicts.

### Commonly Missed Paths

- Background jobs querying solely by `orderId`.
- Admin scripts updating an old shard directly.
- Bulk imports/upserts missing the shard key.
- Multi-shard transactions routed under old assumptions.
- Delete jobs scanning only one shard.
- TTL/index maintenance jobs.
- Monitoring and backup filters keyed on the old layout.

## 37. DynamoDB: Table Partition Keys Cannot Change In Place

In DynamoDB, a table's **primary key** (partition key and optional sort key) is fixed at table creation and cannot be swapped in place like an ordinary schema edit.

Given an old table:

```text
Table: OrdersV1
PK = tenantId
SK = orderId
```

Wanting a new layout:

```text
Table: OrdersV2
PK = orderId
SK = tenantId
```

the standard strategy is **creating a new table**, migrating data, syncing live mutations, and switching applications to the new key schema. Adding a GSI for a new access path **does not alter the base table's physical partition key**.

### Conceptual Workflow

```text
1. Create OrdersV2 with matching PK/SK/indexes/capacity.
2. Establish source snapshot/backfill baseline.
3. Capture all post-snapshot mutations.
4. Scan/export/import/backfill data per contract.
5. Replay DynamoDB Streams or a reliable event source.
6. Use revisions/idempotency to prevent stale overwrites.
7. Shadow read and compare.
8. Switch app routing/table name.
9. Retain old table during rollback window, then retire.
```

**DynamoDB Streams have specific retention and ordering semantics.** If backfill outlasts stream retention without a fallback, targets miss updates. Verify stream view types, checkpoints, throttling, item sizes, GSI costs, capacity, and cutover.

`UpdateItem` cannot alter primary-key attributes like ordinary columns to move partitions inside the same table. Moving an entity's identity key requires create-and-delete flows per protocol.

## 38. DynamoDB: Hot Partitions and Adaptive Capacity

If a table's partition key has low distinction:

```text
PK = tenantId
```

and one tenant dominates traffic, it can hit **hot partition key** limits even when overall table capacity looks sufficient.

DynamoDB applies managed partitioning and adaptive capacity, yet never assume arbitrary hot keys automatically disperse infinitely. Constraints depend on item collections, access patterns, partition layouts, and service behavior.

Options:

- Design PKs with higher entropy.
- Add a **write sharding suffix** or bucket when query semantics permit.
- Use GSIs or read models for alternate queries.
- Use atomic operations to avoid read-modify-write contention.
- Address transaction/counter hotspots.
- If changing table PK, plan a full table migration as above.

Write sharding example:

```text
PK = TENANT#T1#BUCKET#00
PK = TENANT#T1#BUCKET#01
...
PK = TENANT#T1#BUCKET#15
```

Tenant-wide queries must then read and merge across buckets, and changing bucket counts later requires routing/migration/versioning if older data used a different bucket scheme. Never add buckets casually without defining **how records are retrieved**.

## 39. Cassandra and ScyllaDB: Primary/Partition Keys Define Storage Identity

In CQL, the partition key is part of a table's **PRIMARY KEY**:

```sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id text,
    status text,
    PRIMARY KEY ((tenant_id), order_id)
);
```

To adopt a different partition key:

```sql
CREATE TABLE orders_by_id (
    order_id text,
    tenant_id text,
    status text,
    PRIMARY KEY ((order_id))
);
```

you typically create a **new table**, backfill, sync live mutations, and switch queries. Ordinary `ALTER TABLE` statements cannot swap the primary key of an existing table like altering a regular column.

Cassandra/ScyllaDB handle token/range ownership, vnodes, node streaming, and balancing, yet **shifting token ownership never alters the partition key schema**.

### Query-First Modeling

A design might maintain:

```text
orders_by_id
orders_by_customer
orders_by_store_status
```

giving each major query its own tailored key. That is **access-pattern denormalization**, introducing write fan-out and cross-table consistency concerns you must explicitly manage. Never assume three separate tables auto-repair like replicas of one SSTable.

### Moving a Row Between Partition Keys

If a partition-key column changes, you must insert under the new key and delete the old row with proper **idempotency, ordering, and tombstones**. Two mutations across separate partitions are not automatically a serializable SQL transaction; define the transition window, failure recovery, and read behavior.

## 40. Cassandra/Scylla: Topology Streaming vs. Logical Migration

Adding a node:

```text
Cluster before:
    Node A owns token ranges R1,R2.
    Node B owns R3,R4.

Add Node C:
    Node C receives a subset of token ranges.
```

The engine streams data for reassigned ranges to maintain replication placement. Every row's partition key **stays unchanged**.

By contrast, changing:

```text
PRIMARY KEY ((tenant_id), order_id)
```

to:

```text
PRIMARY KEY ((order_id))
```

requires logical table migration, because tokens hash from **different key bytes**. Topology streaming cannot turn a row in table A into a row under schema B.

### Backfill Caveats

- Tombstones and TTLs can cause expired/deleted items to copy improperly if lifecycle rules are omitted.
- Mutation timestamps can affect reconciliation.
- Secondary read tables require state synchronization.
- LWT/CAS on the old table does not guard the new table.
- Counters, collection types, and large partitions have distinct semantics.
- Repair/compaction competes with migration for resources.
- Live writes require a source event protocol or valid write freeze.

## 41. Redis Cluster: Hash Slot Migration Is Not Renaming Keys

Redis Cluster distributes keys across **16384 hash slots**, computed via CRC16 of the key (or the **`{...}` hash tag** per Redis Cluster rules), then maps slots to nodes.

Example:

```text
user:{T1}:profile
user:{T1}:orders
```

Keys sharing hash tag `T1` land in the same slot, enabling valid same-slot multi-key operations.

Distinct operations:

1. **Slot migration:** moves ownership of a hash slot from node A to node B; key names stay identical.
2. **Changing key names/hash tags:** alters target slots, requiring copy/move and updating all clients.
3. **Topology changes:** adding nodes and rebalancing slots.
4. **Hot-key data redesign:** splitting one key into many new keys with custom merge semantics.

During slot migration, clients may see **MOVED** or **ASK** redirects depending on state; client libraries must refresh slot maps and retry per protocol.

### Key Limitations

- Multi-key commands/scripts generally cannot span arbitrary slots.
- Changing hash tags can break co-location of related keys.
- Moving a slot never splits a single hot key internally.
- TTL, data type, value, and concurrent updates must carry over cleanly on rename/migration.
- Never run `GET old` then `SET new` under load without synchronizing concurrent writes.
- Replica failover mid-slot-move requires proper recovery protocols.

**Moving a slot ≠ changing logical partition keys.** Splitting `{T1}` keys across slots demands changing key design, queries, and accepting fan-out.

## 42. Elasticsearch/OpenSearch: Routing and Index Primary Shard Counts

In search-oriented NoSQL engines, documents route to primary shards via `_id` or `_routing` per index rules.

Changing a document's routing essentially requires **reindexing under the new route** and cleaning up the old copy; updating fields inside `_source` alone does not relocate it.

Primary shard count is a core index property. Changing layout in Elasticsearch/OpenSearch usually involves:

- Creating a **new index** with desired shard count, routing, and mappings.
- **Reindexing** from the source index.
- Syncing live updates via idempotent pipelines or dual-indexing.
- Performing an **alias cutover** where fitting.
- Or running specific split/shrink operations if index preconditions allow.

### Alias Cutover

```text
Alias "orders-search" -> index orders-v1

Reindex + catch-up:
    orders-v1 -> orders-v2

After validation:
    Alias "orders-search" -> orders-v2
```

Ensure **writers switch targets too**, not only read aliases. If ingestion keeps indexing into `orders-v1` post-cutover, the new search index falls behind.

Watch refresh/search visibility, sequence numbers, deletes, versioning, and atomic alias updates per API. **A search index is not a transactional store for inventory/payments**; its freshness contract differs from the source of truth.

## 43. Managed/No-Code Resharding Does Not Eliminate Application Concerns

Cloud services can rebalance partitions and manage replica placement automatically. That spares apps from manually shuffling bytes, yet does not automatically solve:

- Hot logical entities.
- Cross-partition transactions.
- Query scatter when partition keys are absent from filters.
- Uniqueness across owner domains.
- Schema and data-model migrations.
- Cache/read-model consistency.
- Tenant fairness.
- Unsupported in-place primary key changes.
- Export/import/CDC load and financial cost.
- Client retries and idempotency across cutover.

Separate **managed physical repartitioning** from **logical shard-key redesign**. “Auto-scaling” never guarantees every key choice works well.

## 44. Uniqueness While Switching Shard Keys

An invariant:

```text
Each (tenantId, orderId) has at most one valid order.
```

Mid-migration, both may exist:

```text
Old location: O-100.
New location: O-100.
```

Two physical copies can be acceptable **temporarily** if exactly one is authoritative and produces zero duplicate business effects. Yet if apps treat both as separate orders, reports or revenue double-count.

You need:

- An immutable **canonical business identity**.
- Unique constraints or idempotent guards covering real scopes.
- Routing/owner generations to designate authority.
- Deduplication in read models and reporting.
- Deleting or tombstoning the old copy once safe.
- Preventing migration copies from firing “CREATE ORDER” business logic.
- Ensuring batch jobs never scan old and new concurrently and double-count.

If the database lacks global unique indexes under the new shard key, build a dedicated **identity authority** rather than trusting local unique indexes.

## 45. Cross-Shard Transactions After Key Changes

Before migration:

```text
Two items of the same tenant sit on the same shard.
```

After migration:

```text
Item A sits on shard 1.
Item B sits on shard 3.
```

An operation previously confined to one partition can turn into a **cross-shard transaction**, bringing:

- Extra network round trips.
- Transaction coordinator overhead.
- Commit/abort recovery complexity.
- Extended lock or validation windows.
- Higher retry rates under contention.
- Altered isolation guarantees depending on product/API.
- Participant/item count limits.
- Higher p99 whenever one shard lags.

Conversely, a new layout may shrink transaction fan-out for another access path.

**Never benchmark a shard-key migration using point GET/PUTs alone.** Include multi-item transactions, bulk ops, app-layer joins, and full workflows.

## 46. Multi-Tenant: Never Make Small Tenants Pay the Migration Tax for Whales

One approach:

```text
Tenant T1 is huge, driving 80% of traffic.
Tenants T2..T100 are small.
```

Copying T1 first with uncapped bandwidth can spike p99 for all tenants. Instead:

- Split migrations per tenant or range.
- Migrate small/cold tenants first to validate the protocol.
- Reserve dedicated headroom for foreground traffic.
- Apply per-tenant rate limits.
- Enforce fairness among migration workers.
- Isolate whale tenants into separate shards/pools when business rules permit.
- Verify tenant-specific uniqueness and security.
- Migrate under per-tenant routing epochs only after handling any cross-tenant interactions.

**Per-tenant cutover** shrinks blast radius while increasing concurrent layout states (tenant A on new layout, tenant B on old). Every service must rely on one unified routing contract instead of guessing from tenant IDs.

## 47. Routing Registry for Gradual Per-Tenant Migration

A conceptual record:

```json
{
  "tenantId": "T1",
  "layoutVersion": 2,
  "authority": "orders-v2",
  "migrationState": "CUTOVER_COMPLETE",
  "routingEpoch": 42
}
```

States:

```text
OLD_ACTIVE
BACKFILLING
CATCHING_UP
VALIDATING
CUTTING_OVER
NEW_ACTIVE
RETIRED
```

Specify upfront:

- Who is authorized to mutate state?
- With what consistency do routers read the registry?
- When registry caches go stale, do redirects/fencing apply?
- How are requests started before an epoch flip resolved?
- Does dual-write continue after `NEW_ACTIVE`?
- Up to which phase is rollback permitted?
- How do cross-tenant queries route across mixed layouts?

If the routing registry itself lacks availability, it becomes a bottleneck. Use caching carefully, yet **never allow caches to authorize writes on a deposed owner**.

## 48. Rollback: Turning Back Is Not Just Flipping an Alias

A dangerous assumption:

```text
If the new system has bugs:
    point the app back to the old table.
```

Post-cutover, the new store may have already committed:

```text
Order O-100 revision 20.
Order O-101 new.
Delete O-099.
```

The old store lacks those updates. Simply pointing reads/writes back to old **rolls state backward**, losing new orders or resurrecting deleted records.

Safe rollback requires:

- Limiting the window during which old stays synced.
- Reverse CDC or write-back protocols when needed.
- Proving old caught up with all commits on new.
- Snapshot/backup and recovery procedures when reverse sync is impossible.
- Routing epochs/fencing preventing dual active writers.
- Evaluating whether **rolling forward** is safer than rolling back.
- Separating query/index mapping bugs from source-data corruption.

**Technical rollback is never just reverting a config toggle** once live commits land after cutover.

## 49. Retiring Old Data: Only After Responsibility Ends

Even after target stabilizes, never wipe the old source prematurely just to reclaim disk:

```text
Cutover complete
    -> watch period
    -> reconcile source/target
    -> verify deletes and operation IDs
    -> ensure backups/retention
    -> retire old read/write paths
    -> delete old data per policy
```

Prerequisites:

- Zero remaining in-flight legacy requests.
- Zero legacy consumers or cron jobs reading old routes.
- Reverse CDC or rollback window officially closed.
- Target holds complete data, indexes, and TTL/tombstones.
- Idempotency records and audit trails preserved.
- Target backup/restore verified within allowed scope.
- Sensitive data on old purged per retention/privacy policy.

Old datasets consume real space, yet **reclaiming disk early must never sacrifice recoverability**.

## 50. Copy Capacity: Read, Write, and Network Have Distinct Ceilings

Suppose:

```text
Source spare read bandwidth:   250 MiB/s
Network spare bandwidth:       100 MiB/s
Target spare write bandwidth:  140 MiB/s
```

In a simple model, copy throughput is capped by the tightest bottleneck:

\[
B_{\text{copy}} \leq \min(250, 100, 140) = 100\ \text{MiB/s}
\]

Yet target write amplification from secondary indexes and replication means **140 MiB/s of physical write headroom does not equal 140 MiB/s of logical payload**. Normalize measurements to the same layer.

Cross-region migrations often hit network egress and latency bottlenecks; intra-node moves often bottleneck on disk IO and compaction.

**Adding more workers cannot breach a saturated physical limit**; it only deepens queues and intensifies contention.

## 51. Pacing Migration by p99 Latency and Lag

A migration controller can enforce:

```text
If foreground p99 > SLO:
    reduce concurrent copy ranges.

If target disk free < safety threshold:
    pause bulk copy, inspect headroom.

If CDC lag keeps rising:
    scale apply capacity or shed non-critical scope
    per safety policy.

If both p99 and lag meet targets:
    step up throughput gradually.

If failover or topology change occurs:
    pause/abort per runbook; never force cutover.
```

Avoid twitchy control loops: tweaking concurrency every second triggers oscillation. Use **hysteresis, minimum hold times, moving averages**, and event alerts.

Never equate “CDC lag equals zero” with full target correctness: logs might have missed events before the checkpoint, or a transformer may have applied data wrongly.

## 52. Which Metrics Should Observe Migration?

```text
# Progress
migration_state
migration_started_at
migration_bytes_scanned
migration_bytes_copied
migration_records_copied
migration_ranges_completed
migration_ranges_failed
migration_estimated_remaining_bytes

# Live changes
cdc_events_received
cdc_events_applied
cdc_events_failed
cdc_oldest_pending_age_seconds
cdc_lag_seconds
cdc_gap_detected_total
duplicate_event_suppressed_total

# Routing
routing_epoch
stale_router_requests_total
redirects_total
misrouted_writes_total
cutover_pause_seconds
inflight_old_owner_writes

# Consistency
source_target_missing_keys
source_target_revision_mismatch
source_target_hash_mismatch
delete_mismatch_count
idempotency_duplicate_effects
unique_constraint_violations

# Capacity
donor_read_iops
recipient_write_iops
migration_network_mibps
foreground_latency_p95_p99
db_write_stalls
disk_free_bytes
compaction_backlog_bytes
log_retention_remaining_seconds

# Business
double_booking_violations
payment_reconciliation_backlog
order_state_mismatch
per_tenant_error_rate
```

Metric names vary by engine. Whenever an exact counter is unavailable, label it explicitly as a **proxy or estimate** instead of reporting “100% copied” from an inconclusive query.

### Questions an Effective Dashboard Must Answer

- How much of the **total scope** is copied?
- How much live delta is the source still generating?
- Is target lag shrinking or growing?
- How many key/delete/version mismatches exist?
- Are retries spiking from stale routers?
- Are foreground SLOs still met?
- How much disk and CDC log headroom remains?
- Is cutover still valid, or must we delay?

## 53. Alerts When Migration Fails to Converge

Key signals:

| Signal | Meaning | Response |
| --- | --- | --- |
| CDC lag climbing steadily | Apply throughput trails write rate | Add apply capacity or reduce load/scope |
| Oldest CDC event near retention | Risk of unreplayable delta loss | Halt cutover, preserve/rebuild source stream |
| Target disk nearly full | Copy risks failing | Throttle/pause, add headroom safely |
| Steep p99 latency spike | Migration starves foreground traffic | Lower concurrency/bandwidth |
| Mismatches fail to clear post-catch-up | Bug in transform, ordering, or gaps | Investigate; block cutover |
| Stale route errors rising | Routing metadata fails to converge | Refresh, verify epoch/fencing |
| Same range re-copied repeatedly | Churn or hotspot | Enforce cooldown, revise strategy |
| Unique violations on target | Key/constraint breaks contract | Pause migration, audit identity |
| Delete resurrection | Correctness incident | Block bad routes, inspect tombstones |
| Rising unknown commit outcomes | Retry/cutover race | Reconcile `operationId` and coordinate writes |

Tune thresholds to traffic and severity: idempotency violations may demand an immediate incident, whereas minor query mismatches might reflect expected shadow-read lag.

## 54. Pre-Production Migration Test Matrix

A verification matrix:

| Test | Scenario | Expectation |
| --- | --- | --- |
| **T1 – Baseline** | Normal workload on old layout | Baseline SLO/throughput numbers |
| **T2 – Bulk copy** | Dataset larger than RAM | Zero disk/IO exhaustion |
| **T3 – Concurrent updates** | Update same key during backfill | Target never regresses revisions |
| **T4 – Insert during copy** | Insert entity post-snapshot | Zero missed records via CDC |
| **T5 – Delete during copy** | Delete already-copied record | Zero resurrection post-cutover |
| **T6 – TTL** | Near-expiry record | Retention never extended improperly |
| **T7 – Out-of-order CDC** | rev=12 arrives before rev=11 | Version guard / gap protocol holds |
| **T8 – Duplicate CDC** | Redelivered event | No double-apply |
| **T9 – Timeout after write** | Commit succeeds, response drops | `operationId` prevents duplicates |
| **T10 – Stale router** | Client holds old shard map | Safe redirect/fencing |
| **T11 – Failover** | Donor/recipient/router restarts | Resumes cleanly from checkpoint |
| **T12 – Network partition** | CDC stalls or slows | Cutover blocked while deltas lag |
| **T13 – Cross-shard transaction** | Business write spanning owners | Contract isolation/atomicity holds |
| **T14 – Unique key** | Competing inserts for same ID | At most one valid entity exists |
| **T15 – Rollback rehearsal** | Writes committed post-cutover | No loss of post-cutover commits |
| **T16 – Hot tenant** | One tenant drives 80% traffic | Fairness/throttling prevents starvation |
| **T17 – Query targeting** | Query filter omits new key | Measure scatter and p99 impact |
| **T18 – Partial backfill failure** | Job crashes mid-range | Checkpointed restart loses zero keys |

Test in environments matching production semantics, never just mocked `copy()` calls. Base conclusions on operation histories and source-target reconciliation.

## 55. Checking Safety Histories Across Cutover

A test case targeting a single order:

```text
Given:
    O-100 revision 7 on old source.

Worker A:
    reads revision 7;
    prepares UPDATE to revision 8.

Migration:
    copying O-100;
    cutover triggers mid-flight.

Worker B:
    uses new route;
    prepares UPDATE revision 8 -> 9.
```

Must prove:

- Two authoritative owners never both accept the same `expectedRevision`.
- Revision 8 never disappears from target once committed.
- Revision 9 is never overwritten by a stale rev7 snapshot.
- Client timeouts can look up `operationId`.
- Post-commit reads under strong contracts never move backward.
- Old owners reject stale writes after epoch advancement.
- In-flight transactions know how to complete, abort, or retry safely.

Tests should inject barriers, network pauses, or process restarts where supported; inspecting only final state can miss stale reads served mid-cutover.

## 56. Pseudocode: Applying Events to Target with Revision Guards

A consumer might implement:

```java
public interface TargetProjection {
    ApplyResult applyIfNewer(
            String entityId,
            long generation,
            long revision,
            EventPayload payload,
            boolean deleted);
}

public final class MigrationConsumer {
    private final TargetProjection target;

    public MigrationConsumer(TargetProjection target) {
        this.target = target;
    }

    public ApplyResult handle(ChangeEvent event) {
        if (event.revision() < 0) {
            return ApplyResult.invalid();
        }

        // The method below MUST execute an atomic compare-and-write.
        // Never read the version and issue an unconditional PUT.
        return target.applyIfNewer(
                event.entityId(),
                event.generation(),
                event.revision(),
                event.payload(),
                event.deleted());
    }
}
```

This is **illustrative pseudocode**; types like `ChangeEvent`, `EventPayload`, and `ApplyResult` are undefined, so it is not a runnable program.

### Key Rules

- Generations/revisions come from an explicit authority.
- For delta events, detect missing revisions or use an ordered replay protocol.
- Retain delete events as tombstones/generation markers long enough.
- `applyIfNewer` must be atomic on target.
- Once target is authoritative, backfill writers must never bypass revision guards.
- Checks may also cover `operationId` and schema version.
- If an event applies before its checkpoint flushes, retries must remain safe.

## 57. Pseudocode: Epoch-Based Layout Routing

A minimal application router:

```java
public interface LayoutRegistry {
    RoutingInfo resolve(String tenantId);
}

public interface OrderStore {
    OrderReadResult read(String tenantId, String orderId);
    OrderWriteResult conditionalWrite(
            String tenantId,
            String orderId,
            long expectedVersion,
            long routingEpoch,
            UpdateCommand command);
}

public final class OrderRouter {
    private final LayoutRegistry registry;
    private final OrderStore oldStore;
    private final OrderStore newStore;

    public OrderRouter(
            LayoutRegistry registry,
            OrderStore oldStore,
            OrderStore newStore) {
        this.registry = registry;
        this.oldStore = oldStore;
        this.newStore = newStore;
    }

    public OrderWriteResult update(
            String tenantId,
            String orderId,
            long expectedVersion,
            UpdateCommand command) {

        RoutingInfo route = registry.resolve(tenantId);

        OrderStore selected = route.isNewAuthority()
                ? newStore : oldStore;

        // Storage/authority must validate the real routingEpoch.
        return selected.conditionalWrite(
                tenantId, orderId,
                expectedVersion,
                route.epoch(),
                command);
    }
}
```

This alone **does not guarantee safety**: between `resolve()` and `conditionalWrite()`, the epoch can advance. Both old and new stores must enforce ownership/fencing checks; otherwise this merely illustrates a **TOCTOU race**. In production, prefer routing protocols natively supported by the database.

## 58. Case Study: Changing Layout for a Large Tenant

### Context

```text
Source orders collection:
    shard key = tenantId.

Dataset:
    4 TiB total.
    Tenant T1 = 2.5 TiB.
    T1 drives 70% of writes.

Goals:
    Stop T1 from remaining a single hot partition.
    Keep GET order by tenant+orderId fast.
    Preserve customer order LIST p99 SLOs.
```

### Options to Evaluate

**Option A – Add shards and rebalance:** likely fails if T1 stays indivisible under the current shard key.

**Option B – Refine key:** enables finer splits via appended fields if engine-supported, though verify actual layout redistribution.

**Option C – Reshard to compound/hashed key:** spreads writes better, yet tenant-wide lists may touch many shards or require a read model.

**Option D – Isolate T1 onto its own table/cluster/pool:** reduces noisy-neighbor impact without splitting internal hot keys inside T1.

**Option E – Build new read/write models:** source keyed by ID, secondary tables per customer/store; raises write fan-out and sync overhead.

### Recommended Conceptual Progression

1. Measure live per-tenant QPS, hot partitions, and target/query distributions.
2. Confirm business identity and unique constraints.
3. Choose target layout from real access patterns.
4. Estimate bytes moved, indexes, scratch disk, and CDC backlog.
5. Rehearse migration against representative data and load.
6. Prepare routing/authority plan and stale-write fencing.
7. Run backfill + catch-up and shadow compare per tenant/range.
8. Cut over on lag/version/capacity gates.
9. Verify new orders, deletes, payments, and pagination.
10. Track p99, error rates, and distribution post-cutover.
11. Retire old storage only after rollback obligations expire.

**Never decide from storage GB balance alone.** Measure traffic, transactions, and query behavior.

## 59. Case Study: IoT Events with a Time-Ordered Shard Key

### Initial Design

```text
Partition key = eventDate
Sort = eventTimestamp
```

Having one partition for today directs every incoming event into one span, creating a write hotspot.

An alternative:

```text
partition key =
    deviceGroup + dateBucket + hashBucket
```

This distributes ingestion better, yet:

- “All events today” queries must scan multiple buckets.
- Historical data uses the old layout, needing migration or multi-generation routing.
- TTLs must keep original expiration times.
- Late-arriving events need accurate bucket routing and replay.
- One ultra-hot device can still skew load if buckets are too few.
- Scaling bucket counts later needs versioned routing; never mutate modulo blindly and break lookups.

Some time-series workloads prefer **time-window tables/partitions with rolling retention** over resharding all history at once, balancing query SLOs and lifecycle simplicity.

## 60. Case Study: Scaling Hash Bucket Count from 8 to 32

Suppose an app uses:

```text
bucket = hash(orderId) mod 8
```

And wants:

```text
bucket = hash(orderId) mod 32
```

This is a major routing shift: most orders change buckets. If clients immediately read `mod 32` while bytes still sit under `mod 8`, existing orders appear “missing”.

### Dangerous Approach

```text
1. Edit constant NUM_BUCKETS = 32.
2. Deploy all services.
```

Nothing moves existing data into the new buckets.

### Safer Approach

- Define `layoutVersion` and a migration plan.
- Snapshot/copy data into 32 buckets.
- Catch up changes from a compatible checkpoint.
- Preserve versions, tombstones, and idempotency.
- Run shadow reads comparing source and target.
- Cut over authority at a fenced boundary.
- Only then roll out updated routers/clients.
- Keep controlled old access temporarily, then retire.

If records store their **creation-time bucket ID** alongside lookup metadata, hybrid layouts can avoid moving everything at once. Yet every query and uniqueness check must support multiple generations—a deliberate trade-off, not free.

## 61. Common Migration Design Mistakes

**“Changing a shard key is just editing one field.”** It often spans relocating data, indexes, routing metadata, and transaction boundaries.

**“Adding shards fixes hotspots automatically.”** An indivisible hot logical key or range stays hot.

**“Rebalancing and resharding are identical.”** Rebalancing shifts range owners under the old key; resharding changes the routing function itself.

**“Online means zero latency impact.”** Copy, CDC, index builds, and cutover compete for I/O, CPU, and network.

**“Snapshot copy success is enough.”** Post-snapshot writes need CDC, dual-write protocols, or bounded write freezes.

**“Dual-writing two APIs is atomic.”** One side can succeed while the other fails; recovery and idempotency are mandatory.

**“Having CDC means zero lost events.”** Retention limits, checkpoints, and ordering bugs can still introduce gaps.

**“Equal record counts mean target matches source.”** Keys, payloads, revisions, or deletes can still differ.

**“Post-cutover, just refresh the router cache.”** In-flight requests and old writers must be fenced or coordinated.

**“If missing on new, read old.”** Can resurrect deleted data or serve stale state.

**“Switching modulo from 8 to 32 is enough.”** Lookups break for existing records.

**“Alter DynamoDB table primary key in place.”** Requires building a new table and migrating.

**“Adding a GSI repartitions the base DynamoDB table.”** A GSI is a secondary access structure, leaving the table PK unchanged.

**“Cassandra `ALTER TABLE` swaps the partition key.”** Primary key schema changes require table migration.

**“Redis resharding slots changes key hashing.”** Slot moves keep key names intact; changing tags/keys is a separate migration.

**“Updating an Elasticsearch alias switches all writers.”** You must also move ingest routes and catch up live writes.

**“Higher concurrency always copies faster.”** Saturated bandwidth/IOPS cap speed and threaten foreground SLOs.

**“Rollback just means switching back to the old table.”** Post-cutover commits on new would be lost.

**“Delete old as soon as new serves queries.”** In-flight writes, rollback windows, and audit/delete rules may still depend on old.

## 62. Exercise 1: Distinguishing Moves from Key Changes

A system is sharded by `tenantId` across 4 shards. Events:

1. Add shard E and move several chunks from A to E.
2. Change the key from `tenantId` to `(tenantId, orderId)`.
3. Update `order.storeId` from S1 to S2 when the shard key is `storeId`.
4. Create a secondary collection keyed by `(customerId, createdAt)`.
5. Change `hash(orderId) mod 8` to `mod 32`.

**Task:** classify each as rebalancing, record relocation, full-collection resharding, or adding a read model. For each, note whether live writes must replay during copy and whether routing lookups change.

**Hint:** (1) rebalance under the old key; (2) full key redesign; (3) record-level key mutation possibly requiring relocation; (4) read-model build; (5) dataset-wide application partition change unless supporting multiple generations.

## 63. Exercise 2: Calculating Copy Limits

Suppose:

```text
Data must copy:        3 TiB
Spare source read:    240 MiB/s
Spare network:         80 MiB/s
Spare target write:   160 MiB/s
```

Ignoring overhead, max copy throughput:

\[
B \leq \min(240,80,160)=80\ \text{MiB/s}.
\]

Minimum copy time:

\[
T \geq \frac{3\times1024\times1024}{80}
= 39,321.6\ \text{s}
\approx 10.9\ \text{hours}.
\]

**Open questions:**

- If CDC produces 50 MiB/s of changes over the same network, can copy sustain 80 MiB/s?
- If the target has 3 secondary indexes plus replication, how does write amplification shift the estimate?
- If p99 latency doubles at 80 MiB/s copy speed, what copy rate target is realistic?
- If log retention lasts only a few hours while copying takes over 10 hours, how should snapshot/stream checkpoints be designed?

Answers require evaluating **foreground traffic, shared resources, and CDC log durability**, not a single number.

## 64. Exercise 3: Spotting the Cutover Race

Suppose:

```text
10:00:00  Router on old epoch=7.
10:00:01  Writer A starts updating O-1 on old.
10:00:02  Target catches up CDC to watermark W.
10:00:03  Router flips to new epoch=8.
10:00:04  Writer A commits on old and gets ACK.
10:00:05  Client B reads new, missing update A.
```

**Question:** why is verifying target reached watermark W at 10:00:02 insufficient? Which mechanisms handle in-flight writes and fencing?

**Hint:** A entered old before cutover yet committed past the watermark. You need barrier/epoch protocols plus replay/commit ordering so valid old-source writes are never dropped—or A must be rejected/rerouted with an unambiguous outcome.

## 65. Exercise 4: Deletes, TTL, and Source of Truth

Timeline:

```text
T0: Snapshot copies user U revision 10.
T1: Source executes DELETE U revision 11.
T2: Target has not received DELETE yet.
T3: API switches READs to target.
T4: Target returns user U as active.
```

Analyze:

- Where did this break?
- Why is `GET new miss -> fallback old` not always safe?
- If U was close to TTL expiry on source, what TTL should the copy get?
- How do tombstones/generation markers defeat stale replays?
- Which precondition must block cutover?

Expected outcome: committed deletes must reach target per consistency guarantees before cutover; post-cutover reads must never resurrect deleted entities.

## 66. Exercise 5: Matching Strategy to NoSQL Engine

| Scenario | Strategy to Consider |
| --- | --- |
| MongoDB sharded collection needs new shard-key fields | Evaluate `reshardCollection` for version, resources, and compatibility |
| MongoDB just needs chunk/range rebalancing | Balancer/range migration; key unchanged |
| DynamoDB table needs a different PK | New table + bulk copy + live change capture/cutover |
| Cassandra table needs a different partition key | New table + backfill + mutation replay/dual-write protocol |
| Redis Cluster needs to move hash slots across nodes | Slot migration and client redirection protocol |
| Redis key naming/hash tags must change globally | App-level key migration with routing/generations |
| Elasticsearch index needs new routing/shard count | New index/reindex + live sync + alias cutover |
| Hot tenant driven by one immutable counter | Atomic primitive/aggregate redesign or per-key serialization, not just moving |

For each row, explain why you must validate **live read/write paths**, not data copying alone.

## 67. Acceptance Criteria for Safe Migration

| ID | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | Zero missed post-snapshot INSERTs | Insert-during-backfill test |
| AC-02 | New UPDATEs never overwritten by stale snapshots | Revision-order test |
| AC-03 | DELETE/TTL never resurrected | Delete/expiry test |
| AC-04 | Duplicate `operationId` executes business logic once | Timeout/retry test |
| AC-05 | Two authoritative owners never commit conflicting state | Epoch/fencing cutover test |
| AC-06 | Stale routers handled safely | Cached-routing test |
| AC-07 | Source and target match keys/revisions/content in scope | Hash/keyset reconciliation |
| AC-08 | New unique constraints preserve business identity | Concurrent-create test |
| AC-09 | Query targeting and p99 meet SLO | Query-plan/load benchmark |
| AC-10 | Cross-shard transactions preserve invariants | Multi-item concurrency test |
| AC-11 | Migration never exhausts disk/network | Peak-space/load test |
| AC-12 | CDC lag drains down to cutover threshold | Sustained-write test |
| AC-13 | Crash/restart resumes cleanly from checkpoint | Recovery test |
| AC-14 | Rollback or roll-forward preserves post-cutover commits | Failure rehearsal |
| AC-15 | Old data retires only after backup/audit/retention checks | Decommission checklist |
| AC-16 | Tenant fairness stays intact | Skewed-tenant benchmark |
| AC-17 | Alerts cover lag, disk, p99, and mismatches | Observability test |
| AC-18 | Zero leftover writers/consumers on old key layout | Dependency inventory/traffic check |

Exact thresholds depend on workloads, retention, RPO/RTO, business SLOs, and engine ceilings. Never enforce identical arbitrary numbers across every cluster.

## 68. Phased Execution Runbook

### Phase A – Design

1. Document why the key must change with measurable targets: hotspot, query targeting, p99, scale.
2. Inventory every writer, reader, admin job, CDC consumer, and secondary index.
3. Define business identity, uniqueness, idempotency, and delete semantics.
4. Pick the new key from cardinality, skew, locality, and splittability.
5. Verify product/version capabilities and online vs. offline windows.
6. Measure physical size, write rate, CDC retention, and headroom.

### Phase B – Preparation

7. Provision target structures, routing metadata, and indexes per contract.
8. Enable CDC/outbox from a valid baseline with sufficient retention across backfill.
9. Build version/generation guards and checkpoints.
10. Rehearse on staging with representative data and traffic.
11. Define abort gates, recovery steps, and phase owners.
12. Communicate any SLO or routing impacts as needed.

### Phase C – Data Movement

13. Run checkpointed, throttled range snapshots/backfill.
14. Replay live deltas while tracking lag, mismatches, and deletes.
15. Shadow read and compare keys, hashes, revisions, and query outputs.
16. Throttle back whenever p99/disk/network cross limits; never trade correctness for speed.
17. Enter cutover only when scope and invariant gates pass.

### Phase D – Cutover

18. Set barriers, resolve in-flight writes, and advance routing epochs.
19. Lock down the replay watermark.
20. Shift authority per protocol—never just flip caches.
21. Watch error/redirect rates, p99, transactions, and idempotency.
22. Execute halt or roll-forward plans if unknown outcomes climb.

### Phase E – Post-Cutover Verification

23. Reconcile data and business invariants, including deleted keys.
24. Verify backups/restores and downstream consumers.
25. Keep old read-only through the defined retention/rollback window.
26. Delete old data only after routing, rollback, retention, and audit obligations close.
27. Record actual cost, bottlenecks, and lessons for future migrations.

## 69. Quick Checklist Before Clicking “Start Resharding”

```text
[ ] Metrics prove the current key is a real bottleneck.
[ ] New shard key resolves the hotspot without breaking query SLOs.
[ ] Business identity and uniqueness do not rely wrongly on old owners.
[ ] Every writer, reader, batch job, and index consumer is inventoried.
[ ] Exact product/version/API support is verified.
[ ] Live writes during bulk copy have a capture/replay plan.
[ ] Snapshot boundaries and CDC replay align cleanly.
[ ] Versions, tombstones, generations, and idempotency are preserved.
[ ] Network/IOPS/CPU/disk headroom budgets are validated.
[ ] CDC apply throughput exceeds incoming write rate.
[ ] Range-level progress metrics and checkpoints exist.
[ ] Rules cover in-flight writes and stale routers.
[ ] Cutover authority/epoch or engine-managed protocol is in place.
[ ] Validation compares keysets, revisions, hashes, and invariants.
[ ] Chaos/load tests cover failovers and whale tenants.
[ ] Stop conditions, recovery, and rollback/roll-forward plans exist.
[ ] Decommission, retention, and audit steps are documented.
```

## Conclusion

**Changing a shard key** alters the relationship among **access keys, data placement, and routing paths**, often forcing record redistribution alongside new query and transaction costs. Distinguish **changing key definitions**, **updating an entity's key value**, **rebalancing range/slot owners**, and **building a new table/read model**: these four operations differ sharply in data movement and protocol complexity.

The hardest challenge with live data is not merely copying terabytes, but handling **writes arriving during the copy** alongside races across **snapshots/CDC, deletes, idempotency, routing metadata, and cutover**. A safe migration requires an **explicit source of truth, consistent checkpoints, gap-free replay, revision guards, in-flight write handling, crash recovery, and business-identity reconciliation**. Respect physical ceilings across **disk, network, and IOPS**, keep headroom for foreground workloads, and ensure CDC drains down ahead of cutover.

In **MongoDB**, resharding, refining, and balancing are distinct tools; in **DynamoDB** or **Cassandra/ScyllaDB**, altering primary/partition keys usually demands creating new tables; in **Redis Cluster**, moving hash slots differs from renaming keys/tags; in **Elasticsearch/OpenSearch**, routing, reindexing, and aliases obey search-specific semantics. No universal “online change shard key” button exists across all NoSQL engines.

Good design selects keys fitting your **most critical access paths**, respects the **limits of moving live data**, and transfers serving authority only when you can verify **zero lost updates, zero resurrected deletes, zero duplicate side effects, and compliance with operational budgets**.
