# Changing Shard Keys, Bucketing Schemes, or Document Structures

A Java service manages orders for multiple tenants. Initially, the database placed all Orders of a tenant into a single partition keyed by `tenantId`, while embedding status history inside an `events` array on the Order document. Two years later, one large tenant generates most of the traffic, that tenant's partition gets throttled, documents have overly long history arrays, and listing Orders scans millions of records. The team proposes switching to `tenantId + hashBucket(orderId)` and splitting `events` into a separate collection.

Conceptually, this change can reduce hot-partition load and document read costs. However, you cannot simply change the hash function in Java and deploy: millions of records still reside in the old locations, old clients are still writing, change events arrive during copying, and many indexes and transactions depend on the original model. One small mistake can make Orders "vanish" from queries, get created twice, lose acknowledged updates, or reappear after deletion.

This lesson belongs to the chapter **Migration and Evolution** of the **Database NoSQL** module. It guides changing three closely related layers:

1. **Shard/partition key:** changing routing keys or how logical entities are distributed.
2. **Bucketing:** adding buckets, changing bucket counts, changing hash/time buckets, or shifting ownership between virtual buckets and physical shards.
3. **Document structure:** splitting, merging, altering fields/nested arrays, moving from embedded to referenced documents, and managing multiple schema versions.

The goal is understanding how to plan, backfill historical data, apply live writes, lock in the authoritative source, verify results, and retire old data while preserving business invariants.

> **Principle:** Migration is a transfer of data ownership between two models. While the system continues taking writes, you must always know **who holds official write authority**, **which version is newest**, and **where to read at each stage**. Copying data successfully does not by itself prove the transition succeeded.

## 1. Foundational Concepts

| Term | Role | Risk When Changed |
|---|---|---|
| Shard | Group storing a physical or logical slice of data per engine | Load balancing, routing, capacity |
| Shard key | Field or field combination used by the engine to distribute documents | Moves/resharding, query targeting |
| Partition key | Key defining data placement and consistency scope per product | Hot partitions, transaction scope |
| Application bucket | Group computed by the app from ID/hash/time | Key mapping, fan-out, migration |
| Virtual bucket | Stable logical bucket mapped to a physical owner | Ownership, mapping epochs |
| Physical shard | Actual server/partition/cluster serving data | Rebalancing, availability |
| Document | Unit containing fields and nested objects/arrays | Read/write amplification |
| Aggregate | Business boundary within which invariants must hold | Transactions and concurrency |
| Routing directory | Mapping from logical keys/buckets to owners | Stale clients, split-brain |
| Backfill | Copying historical data to the target model | Missing/duplicate/wrong versions |
| Change capture | Capturing writes/deletes occurring during migration | Gaps, duplicates, reordering |
| Cutover | Officially switching reads/writes | Fencing, rollback |

### 1.1. Shard Keys Differ from Shard Addresses

An `orderId` is a stable identifier; shard names A or B are merely current storage locations. If clients embed shard names into business IDs, relocation becomes difficult and breaks references.

### 1.2. Application Bucketing Differs from Internal Database Sharding

The application may compute `bucket = hash(orderId) mod 32` before writing a key. Meanwhile, the database may hash the primary key internally and manage partition movement. Understand both—never assume adding a bucket layer solves every bottleneck automatically.

### 1.3. Schema-Flexible Does Not Mean Automatic Migration

Document stores allow v1 and v2 to coexist, yet Java readers, indexes, validators, CDC consumers, and security policies must still understand the semantics of each version.

## 2. Three Types of Changes and Their Costs

### 2.1. Changing the Shard/Partition Key

Before:

~~~text
PK = tenantId
SK = orderId
~~~

After:

~~~text
PK = tenantId + "#" + bucket(orderId)
SK = orderId
~~~

Orders must now be looked up at a different location; every read/write method using keys, indexes, and query plans must adjust. When engines do not allow mutating keys in place, new records or containers/tables must be created.

### 2.2. Changing Bucket Count or Bucketing Algorithm

Increasing from 8 to 32 buckets by changing `mod 8` to `mod 32` routes many Orders to empty buckets. This requires data migration or a versioned routing layer.

### 2.3. Changing Document Structure

Before:

~~~json
{
  "tenantId": "T1",
  "orderId": "O7",
  "status": "PAID",
  "version": 15,
  "events": [
    {"sequence": 1, "type": "CREATED"},
    {"sequence": 2, "type": "PAID"}
  ]
}
~~~

After:

~~~text
orders_v2:
  tenantId, orderId, status, version, summary

order_events_v2:
  tenantId, orderId, sequence, eventId, type, payload
~~~

Summary reads become faster and events can be paginated, yet updating an Order and appending an event may no longer sit inside one atomic document.

### 2.4. Changing All Three at Once

Doing all three simultaneously raises failure risk and complicates rollback. Whenever feasible, split into backward-compatible steps to isolate impact; if they must be combined, use a plan with clear checkpoints, versions, and cutover gates.

## 3. Identify the Real Problem Before Migrating

A hot shard can stem from too many entities, or from one single entity updated relentlessly. These two cases demand different fixes:

~~~text
Case A:
    100,000 orders, each with light writes
    All on tenant A's partition
    -> Can split by orderId/bucket

Case B:
    One inventory item takes 30,000 CAS writes/s
    -> Hashing item ID still lands in one bucket
    -> Must revisit invariant/serialization boundaries
~~~

### 3.1. Measure per Partition, Not Cluster Averages

Low cluster-wide CPU while a single partition throttles is still real saturation. Observe per-shard QPS, write capacity, hot keys, sizes, p99, retries, and conflicts.

### 3.2. Measure Query Costs

If `listOrdersByTenant` scans too many records due to a missing index, fixing the access path may be far cheaper than full resharding.

### 3.3. Measure Document Size and Growth

Histograms of p50/p95/p99 bytes, array element counts, write amplification, request/response bytes, and GC pauses tell you whether document splitting is warranted.

### 3.4. Do Not Migrate Just Because a New Algorithm Looks "Cleaner"

Require concrete targets: lower p99, reduced throttling, fewer partitions touched, preserved RPO/RTO, and intact invariants.

## 4. Design the Target Model from Access Patterns

| Access Path | Key `tenantId` | Key `(tenantId,bucket(orderId))` |
|---|---|---|
| Get Order by tenant+ID | Can target tenant | Compute bucket to target |
| List all tenant Orders | Usually has locality | Needs fan-out or read model |
| Get Order events | Embedding bloats document | Query event collection by Order |
| Update one Order | Contends with other Orders on same key | Spreads load by Order |
| Update one hot inventory item | Still hot at item | Still hot if same item |
| Tenant-wide uniqueness/quota | Can share partition | Needs separate authority/registry |
| Query by month | Needs index | Can add time bucket/index |

### 4.1. Write the Query Matrix Before the Schema

For every API, record partition predicates, ranges/sorts, record counts, consistency requirements, and transaction scope. A key great for point GETs may perform poorly for chronological listing.

### 4.2. Hashing Distributes Evenly Yet Reduces Locality

Hashing `orderId` mitigates hot partitions, yet reading the 50 newest Orders for a tenant may force fanning out across 32 buckets and merging. Consider a materialized view or secondary index.

### 4.3. Time Buckets Fit Retention Well

`tenantId + yyyyMM` simplifies monthly cleanup and queries, yet the current month's bucket can run hot. Combining a controlled hash suffix can help.

### 4.4. Choose Keys by Atomicity

If same-partition transactions are needed across Order and Outbox, verify whether the new partitioning still fits the engine's transactional boundary. Never trade correctness for performance.

## 5. Why Changing Bucket Count Is Not a Minor Config Tweak

A fixed hash for Order O9 yields 29:

~~~text
Old: 29 mod 8  = 5
New: 29 mod 32 = 29
~~~

The record currently resides in bucket 5. If the whole application immediately switches to 32, requests look in bucket 29 and return not found even though the data still exists.

### 5.1. Hash Versions Are Part of the Persisted Data Contract

Version, encoding, normalization, and bucket count must stay stable across deployments. All Java services and migration workers must compute the exact same IDs.

### 5.2. Consistent Hashing Reduces Movement, Not Migration

It reduces how many keys change owners when adding nodes, yet bytes still move and concurrent writes during movement still require coordination.

### 5.3. Rendezvous Hashing Also Needs Versioning

Changing node lists or weights shifts owners for a subset of keys. Never let two service versions choose different owners and write concurrently.

### 5.4. Decouple Logical Buckets from Physical Nodes

A better pattern uses many fixed virtual buckets mapped to physical shards; adding a server only reassigns ownership of selected buckets.

## 6. Virtual Buckets and Routing Directories

~~~mermaid
flowchart LR
  K["tenantId + orderId"] --> H["Stable hash"]
  H --> V["Virtual bucket 0..255"]
  V --> DIR["Versioned bucket directory"]
  DIR --> A["Shard A"]
  DIR --> B["Shard B"]
  DIR --> C["Shard C"]
~~~

Suppose there are 256 virtual buckets. Initially, A owns 0–85, B owns 86–170, and C owns 171–255. When shard D is added, the control plane reassigns a subset of bucket IDs to D without altering the Orders' virtual bucket IDs.

### 6.1. Adding Physical Shards Differs from Increasing Virtual Buckets

If bucket 42 is hot because all writes target one single Order, moving bucket 42 to node D merely relocates the bottleneck. Splitting bucket 42 into sub-buckets is a new key migration.

### 6.2. The Directory Is a Critical Control Plane

An entry may hold `keyspace`, `bucketId`, `owner`, `region`, `epoch`, `state`, and `schemaVersion`. Ownership updates must use proper compare-and-set, transactions, or consensus.

### 6.3. Reader Caches Can Go Stale

Applications cache mappings yet must handle `STALE_EPOCH` or `MOVED`, refresh routes, and retry idempotently. Never fail over to another shard without authority.

### 6.4. Residency Overrides Placement

If a tenant is restricted to region R, the router must never place that tenant's bucket into another region for load-balancing convenience.

## 7. Changing Document Structures and Aggregate Boundaries

### 7.1. Benefits of Embedded Data

An Order with at most 10 line items that are always read together and updated atomically fits cleanly inside one document.

### 7.2. Unbounded Arrays Drive Up Costs

An `orderEvents[]` array growing over years bloats documents: reading summaries loads full history, updates rewrite/re-serialize huge payloads, and writes risk hitting engine size limits.

### 7.3. Splitting Reduces Read Amplification

Keep `orders` for summaries and `order_events` keyed by `(orderId, sequence)` for pagination. However, old readers must be updated, and indexing/reconciliation must cover the new collection.

### 7.4. Atomicity Can Change

Previously, one Order document update modified both status and event. After splitting, those two writes may span two transactions/partitions. Use supported transactions or an outbox/materialization protocol.

### 7.5. Do Not Silently Swap the Source of Truth

Event history might be the authoritative source with Order summary as a projection, or vice versa. The migration plan must state clearly which source governs versions and valid business transitions.

## 8. Frequently Overlooked Dependencies

| Component | Aspect Requiring Updates |
|---|---|
| CRUD repositories | Key builders, queries, conditional writes |
| API pagination | Cursors encoding buckets/shards/versions |
| Indexes | Query targeting, uniqueness scopes |
| Jobs/ETL | Scan ranges, old schema readers |
| Kafka/CDC consumers | Ordering, resume tokens, duplicates |
| Caches | Key formats, invalidation |
| Outbox/event publishers | Transaction scope, event identity |
| Authentication/authorization | Trusted tenant scoping |
| Analytics/reporting | Old and new data layouts |
| Backups/PITR | Schema/placement version on restore |
| Retention/TTL | `expiresAt`, deletes, tombstones |
| Monitoring | Metrics by cohort, old/new routes |

### 8.1. Clients Should Not Know Shard Names

Business keys `(tenantId, orderId)` should remain stable; physical routing belongs to the router. External references embedding old shard names require aliases or migration.

### 8.2. Do Not Overlook Support Scripts

An Order-timeout job still writing to the old table after cutover breaks convergence. Inventory every writer, including manual/admin tools.

### 8.3. Old Backups Still Hold Old Schemas

Restoring a v1 snapshot after code only understands v2 leaves the application unable to read it. Retain compatibility/migration tooling throughout the backup retention window.

## 9. Breaking the Process Into States

~~~mermaid
flowchart TD
  P["PREPARED"] --> B["BACKFILLING"]
  B --> C["CATCHING_UP"]
  C --> S["SHADOW_READING"]
  S --> F["CUTOVER_PENDING"]
  F --> N["NEW_PRIMARY"]
  N --> D["DRAINING_OLD"]
  D --> R["OLD_RETIRED"]
  P --> X["ABORTED"]
  B --> X
  C --> X
  S --> X
~~~

### 9.1. PREPARED

Target schemas/indexes/keys are ready; backups verified; capacity, metrics, feature flags, and rollback plans approved.

### 9.2. BACKFILLING

Copy historical records from a consistent snapshot. The old source still holds official write authority.

### 9.3. CATCHING_UP

Apply new inserts/updates/deletes from CDC/outbox with proper watermarks, ordering, and idempotency.

### 9.4. SHADOW_READING

Read the target for comparison without returning target data in business responses until authority switches.

### 9.5. CUTOVER_PENDING

Fence/drain old writes, lock watermark, verify target, and commit the new route epoch.

### 9.6. NEW_PRIMARY, DRAINING, RETIRED

Target accepts authoritative writes; old source accepts zero writes and is retained per recovery policy before retirement.

## 10. Authoritative Source by Stage

| Stage | Old Data | New Data | Public Reads |
|---|---|---|---|
| Backfill | Authoritative read/write | Receives copies, not authoritative | Old |
| Catch-up | Authoritative | Replayed changes | Old |
| Shadow | Authoritative | Validation reads | Old |
| Cutover pending | Fenced/draining | Ready at watermark | Pause/bounded retry if needed |
| New primary | Rejects new writes | Authoritative | New |
| Retire | Archived/deleted per policy | Authoritative | New |

### 10.1. Two Independent Writers Are the Top Risk

If both old and new accept authoritative writes post-cutover, split-brain and version regressions occur. For Orders/Inventory, timestamp-based conflict resolution is usually insufficient.

### 10.2. Dual-Write Is Not Safe by Default

If old write succeeds and target times out, retrying with a new ID creates duplicates. Use stable `commandId`s and outbox/change replay or an appropriate transactional protocol.

### 10.3. Read Fallbacks Can Resurrect Data

After cutover, target lacks a record because it was deleted, yet falling back to old returns the stale record. Use fallback only with tombstone/version guards and clear authority rules.

## 11. Offline vs. Online Migration

### 11.1. Offline Migration

Stop writes, take a consistent export, transform/import, verify, switch routing, and reopen writes. Easier to reason about, though downtime may be unacceptable.

### 11.2. Online Migration

Keep the service running, copy an old snapshot, and catch up live changes. Harder because writes/deletes arrive during copying; requires watermarks and fencing.

### 11.3. "Zero Downtime" Must Be Defined

A migration may pause writes for a few seconds to lock authority. Never claim zero downtime without defining user-facing errors, stale reads, and SLOs.

### 11.4. Not All Engines Offer the Same Features

Some databases have native resharding; others require new tables/containers. Vendor online tools have version-specific limits on transactions, indexes, load, and rollback.

## 12. Capturing Consistent Snapshots and Watermarks

~~~mermaid
flowchart LR
  SRC["Old authoritative source"] --> SNAP["Consistent snapshot S"]
  SRC --> FEED["Changes from position W"]
  SNAP --> BULK["Backfill transform"]
  BULK --> DEST["Target"]
  FEED --> APPLY["Ordered idempotent apply"]
  APPLY --> DEST
~~~

### 12.1. Application Timestamps Are Not Database Checkpoints

`System.currentTimeMillis()` does not prove snapshot and CDC stream connect seamlessly. Use a snapshot token/position/transaction boundary supported by the source or tool.

### 12.2. Gaps Between Snapshot and CDC

A snapshot at W1 with a stream starting at W2 > W1 drops writes in between. Use a consistent capture protocol or capture changes first and deduplicate afterward.

### 12.3. Multi-Shard Snapshots

Taking independent per-shard snapshots does not guarantee global transactional consistency. Backup/migration tools must support a coherent point if the application requires it.

### 12.4. Resume Tokens Expire

CDC retention or oplog windows can expire before backfill finishes. Monitor lag and the oldest readable history timestamp.

## 13. Historical Backfill: Checkpoints and Backpressure

~~~text
read durable migration checkpoint

for each stable source range:
    read bounded batch at snapshot S
    transform records deterministically to schema v2
    conditionally apply to target by entity version
    wait for durable acknowledgement
    persist checkpoint for completed range

after all ranges:
    consume changes after W
    reconcile source vs target at an agreed watermark
~~~

### 13.1. Persist Checkpoints After Target Writes

If a checkpoint saves first and the worker crashes, missing records get skipped. If target commits before the checkpoint saves, re-running must be idempotent.

### 13.2. Use Stable Ranges/Cursors

Offset pagination on a source with ongoing inserts/deletes can skip or repeat records. Pick stable snapshots, partition ranges, or continuation tokens supported by the engine.

### 13.3. Limit Concurrency

Backfill needs max in-flight operations, batch byte caps, retry budgets, and adaptive throttling so production requests stay within p99 SLOs.

### 13.4. Classify Worker Errors

Timeouts may be retried, malformed documents need quarantine, conditional version conflicts may mean a newer target already exists, and permission errors must halt. Never infinitely retry a permanent error.

## 14. CDC and Change Ordering

### 14.1. Capture Inserts, Updates, and Deletes Alike

Copying only currently existing records fails to preserve deletes or TTLs. A record deleted mid-backfill can reappear without a tombstone.

### 14.2. Event IDs Differ from Business Command IDs

`commandId` deduplicates business requests; `eventId` deduplicates deliveries; `aggregateVersion` blocks state regressions. Never substitute them arbitrarily.

### 14.3. Ordering Is Usually Scoped

A change stream may guarantee order per partition/key rather than globally across all entities. Never rely on global timestamps to resolve concurrent updates unless the source guarantees it.

### 14.4. Backlog Grows When Source Writes Outpace Apply

If the source emits 50,000 changes/s and target applies only 30,000/s, backlog grows by 20,000 changes/s; increase effective throughput or shed load before history expires.

### 14.5. Late Events Must Not Corrupt Target

Target applies arriving out of order must use conditional/version semantics.

## 15. Monotonic Version Apply

Suppose:

~~~text
10:00 snapshot contains Order v7
10:02 user commits Order v8
10:03 CDC applies v8 to target
10:04 backfill attempts to write v7
~~~

### 15.1. Never Blindly Upsert

If backfill replaces v8 with v7, an acknowledged update is lost. The target must accept a record only if the incoming version is newer than the current version per authority contract.

### 15.2. Equal Versions

Same version with identical canonical state may be a duplicate. Same version with differing content signals conflict/corruption and requires quarantine/reconciliation.

### 15.3. Check at the Write Boundary

Reading current version in Java and then putting is non-atomic under concurrent writers. Use database conditional writes/CAS/transactions within supported scope.

### 15.4. Cross-Entity Invariants

Per-Order versions alone cannot protect unique reservations on a Property or tenant-wide quotas; use appropriate transactions, registries, or authorities.

## 16. Deletes, TTL, and Tombstones

### 16.1. Deletes Are Versioned Changes

A tombstone `deleted=true, version=9` must block a v7 snapshot backfill from recreating the record.

### 16.2. TTL Must Preserve Meaning

If a session expires at 12:00, copying it at 11:59 must not set a fresh 24-hour TTL from copy time, extending the session illegally.

### 16.3. Hard Deletes and Erasure

Source, target, staging, and backups may hold sensitive copies. Migration must obey retention/erasure policies and prevent resurrection via replay.

### 16.4. Tombstone Retention

GC tombstones only once all consumers, replicas, and migration workers have passed the required watermark. Never purge them "to save disk" while backfill is still running.

## 17. Dual-Write and Unknown Commits

~~~text
Command C (idempotencyKey=K)
    -> Old write: COMMITTED
    -> New write: TIMEOUT

Unknown: New may have committed, response may be lost.
~~~

### 17.1. Retrying with a New Key Is Wrong

Retrying an Order/Payment/Inventory command with a different `commandId` can double-execute side effects.

### 17.2. Bridge via Outbox/Change Log

Old remains authority; write the outbox intent atomically per engine contract; consumers update target idempotently. Still verify versions, ordering, and tombstones.

### 17.3. If Forced to Dual-Write

Explicitly design partial-failure states, reconciliation, retries, ownership, invariants, and recovery. Never call it "safer because there are 2 copies" without a protocol.

### 17.4. Post-Cutover

The new owner holds authority. The old route must only reject or forward by epoch—never continue writing an independent history.

## 18. Cutover: Transferring Authority, Not Just Swapping Endpoints

~~~text
1. Declare cutover for bucket/tenant cohort.
2. Fence old owner against new writes.
3. Drain in-flight operations or resolve unknown outcomes.
4. Apply source changes through committed watermark W.
5. Verify target data and business invariants at W.
6. Atomically advance routing directory epoch.
7. Allow target owner authoritative writes.
8. Monitor stale routes, p99, errors, divergence.
~~~

### 18.1. Fencing at the Data Plane

Flipping a flag in Java clients is insufficient; the old owner/router must actively reject stale writes once it loses authority.

### 18.2. Monotonically Increasing Epochs

Moving from epoch 15 to 16 forces stale clients on 15 to refresh. If migrating back, advance to a new epoch—never reuse 15.

### 18.3. In-Flight Writes

A request started before the fence that commits after the route switch can be lost if the target never sees it. The procedure must drain or coordinate the commit boundary.

### 18.4. Canaries

Migrate one tenant or a subset of virtual buckets first to observe. Note that cross-bucket queries/transactions may require the whole topology to be ready together.

## 19. Reads During Transition

### 19.1. Public Reads Old, Shadow Reads New

The primary read path stays on old; the new path compares at matching logical versions/watermarks. Never return shadow results in business responses before sign-off.

### 19.2. New-Only Reads Post-Cutover

Once authority shifts, target is the official read source. Falling back to old without tombstone guards can return stale deleted state.

### 19.3. Careful with Read Repair

Seeing old/new differ and "copying whichever has the newer timestamp" fails under clock skew or unknown commits. Rely on source authority and monotonic versions/sequences.

### 19.4. Cursors Change with Routing

Continuation tokens embedding old buckets or shards break after migration. Version cursors, define expiry/restart behavior, and avoid silently skipping or duplicating pages.

## 20. Querying After Bucketing: Fan-Out and Pagination

Before:

~~~text
listOrders(tenantId)
  -> one partition query ordered by createdAt
~~~

After:

~~~text
listOrders(tenantId)
  -> query B virtual buckets
  -> merge by (createdAt DESC, orderId DESC)
  -> return bounded page
~~~

### 20.1. Stable Tie-Breakers

Multiple Orders share the same `createdAt`; include `orderId` for deterministic sorting. Cursors must track bucket positions and routing versions.

### 20.2. Avoid Scanning All Buckets per Page When Possible

A materialized view or index keyed by `(tenantId, createdAt)` may fit, while weighing write amplification and eventual consistency.

### 20.3. Aggregations and Unique Constraints

When Orders no longer share a partition, tenant-wide unique `orderNumber`, quotas, and counters may require a dedicated registry or transactional authority.

### 20.4. Query Consistency

Cursors spanning buckets updated concurrently can observe duplicates or skips without snapshot consistency. Document actual API semantics rather than promising strict stability.

## 21. Identities, References, and Uniqueness

### 21.1. Preserve Business IDs

`orderId` should not change just because shards changed. Payment receipts, external webhooks, and CDC events often reference the original ID.

### 21.2. Never Turn Shard Addresses Into Identities

Storing references like `shardA/order123` creates physical coupling. Use logical IDs plus a router, or versioned aliases during transitions.

### 21.3. Unique Key Scope Can Shift

If uniqueness was previously enforced inside a tenant partition, splitting into 16 buckets makes bucket-local uniqueness insufficient. Use an appropriate registry or transaction.

### 21.4. Deterministic Event IDs

Historical backfill must not generate fresh random UUIDs on each run, as retries will duplicate events. Use stable source event identities or controlled deterministic derivation.

## 22. Schema Evolution: Expand, Migrate, Contract

### 22.1. Expand

Deploy readers supporting both v1 and v2; add new indexes/fields and versioned converters. Never deploy v2 writers before old readers understand v2 or are routed away from v2.

### 22.2. Migrate

Backfill documents, capture live changes, and compare source vs. target on a canonical model. Lazy upgrades may be paired with background jobs if appropriate.

### 22.3. Contract

Remove v1 readers/fields only after all jobs/clients/consumers have migrated and old backups retain compatible recovery tooling.

### 22.4. Do Not Guess Versions from Optional Fields

If `customer` is absent because a business null is valid, do not infer the document is v1 solely from that absence. Use an explicit `schemaVersion` when needed.

### 22.5. Conversions Must Preserve Semantics

Money precision, timezones, Unicode, encryption, TTL, null/missing, and defaults must be mapped explicitly—never merely renaming fields.

## 23. Java: Stable Virtual Bucket Assignment Function

Java 17 example:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

public final class OrderBucketing {
    public static final int BUCKETS = 256;
    public static final String HASH_VERSION = "sha256-v1";

    private OrderBucketing() {}

    public static int bucket(String tenantId, String orderId) {
        if (tenantId == null || tenantId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("invalid key");
        }
        String encoded = tenantId.length() + ":" + tenantId
            + orderId.length() + ":" + orderId;
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(encoded.getBytes(StandardCharsets.UTF_8));
            long hash = ByteBuffer.wrap(digest, 0, 8).getLong();
            return (int) Long.remainderUnsigned(hash, BUCKETS);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
~~~

### 23.1. Do Not Change Bucket Counts Silently

`BUCKETS=256` and the hash version are part of the persisted routing contract; changing them is a migration, not a trivial config tweak.

### 23.2. Cross-Language Standardization

This example uses Java `String.length()` in UTF-16 units. If Go or Python also computes buckets, standardize canonical byte framing and Unicode normalization, and share golden test vectors across all runtimes.

### 23.3. Test Under Realistic Workloads

Uniform hashes over random IDs do not guarantee uniform QPS if a handful of IDs receive most requests. Measure per-bucket heat.

## 24. Java: Epoch-Based Routing Directory

~~~java
public record BucketRoute(
    int bucket,
    String ownerCluster,
    String allowedRegion,
    long epoch,
    State state
) {
    public enum State { ACTIVE, MOVING, FENCED }
}

public interface BucketDirectory {
    BucketRoute resolve(int bucket);

    boolean compareAndAdvance(
        int bucket,
        long expectedEpoch,
        BucketRoute proposedRoute
    );
}

public record OrderWrite(
    String trustedTenantId,
    String orderId,
    String commandId,
    long expectedVersion,
    String newStatus
) {}

public enum WriteStatus {
    COMMITTED, VERSION_CONFLICT, STALE_EPOCH, UNKNOWN
}

public interface FencedOrderRepository {
    WriteStatus apply(
        OrderWrite command,
        BucketRoute route
    );
}
~~~

### 24.1. Methods Do Not Guarantee Safety on Their Own

`compareAndAdvance` must be atomic in the control plane; write targets must enforce the fencing token rather than merely trusting client caches.

### 24.2. UNKNOWN Outcomes Require Reconciliation

A timeout does not prove the write failed to commit. Retry with the same `commandId` if the protocol permits, or check an authoritative receipt—never generate a new `commandId`.

### 24.3. Region Is a Security Constraint

Never route a tenant to an owner in a disallowed region; even if the routing directory returns a route, authorization/residency policies must still verify it.

## 25. Java: Transforming Document v1 to v2

~~~java
import java.util.List;

public record LegacyEvent(
    long sequence, String eventId, String type) {}

public record LegacyOrder(
    String tenantId,
    String orderId,
    String status,
    long version,
    List<LegacyEvent> events
) {}

public record OrderV2(
    String tenantId,
    String orderId,
    String status,
    long version,
    int schemaVersion
) {}

public record OrderEventV2(
    String tenantId,
    String orderId,
    long sequence,
    String eventId,
    String type
) {}

public final class OrderTransform {
    public static OrderV2 summary(LegacyOrder source) {
        if (source == null || source.version() < 0) {
            throw new IllegalArgumentException("invalid order");
        }
        return new OrderV2(
            source.tenantId(), source.orderId(),
            source.status(), source.version(), 2);
    }

    public static List<OrderEventV2> events(
            LegacyOrder source) {
        return source.events().stream()
            .map(e -> new OrderEventV2(
                source.tenantId(),
                source.orderId(),
                e.sequence(), e.eventId(), e.type()))
            .toList();
    }
}
~~~

### 25.1. Pure Converters Should Be Deterministic

Never send emails, charge payments, or generate random `eventId`s inside a converter. Retrying backfill on the same input must yield identical output.

### 25.2. Writing Orders and Events May Not Be Atomic

The transformation only constructs outputs; target writers need engine-appropriate transaction, outbox, or reconciliation protocols.

### 25.3. Examples Do Not Replace Full Schema Mapping

Applications must add all fields, null validation, event ordering, precision, and encryption. Huge documents may require chunked streaming.

## 26. Java JUnit: Testing Stability and Retries

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class OrderBucketingTest {
    @Test
    void sameIdentityGetsSameBucket() {
        int first = OrderBucketing.bucket("T1", "O9");
        int second = OrderBucketing.bucket("T1", "O9");
        assertEquals(first, second);
        assertTrue(first >= 0 && first < 256);
    }

    @Test
    void blankTenantIsRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> OrderBucketing.bucket("", "O9"));
    }
}
~~~

### 26.1. Golden Vectors Need Fixed Expected Values

The test above checks determinism only within one runtime. In production, pin expected buckets across diverse keys, Unicode, and byte encodings to catch accidental algorithm shifts on deploy.

### 26.2. Test Mid-Page Failures

A worker writes 90/100 documents and crashes before checkpointing. Restarting must recopy without creating duplicate events or overwriting newer versions.

### 26.3. Test Tombstone Races

Snapshot v4, CDC delete v5, then stale backfill v4 arrives; target must remain deleted at version 5.

### 26.4. Test Stale Epochs

An old writer holds route epoch 10 while the directory is at epoch 11; the write must be rejected/redirected per protocol without creating parallel write histories.

## 27. MongoDB: Resharding and Schema Refactoring

MongoDB sharded clusters distribute data by shard keys. Modern versions include native resharding/migration tools, yet exact features, prerequisites, unique indexes, transaction behavior, and operational limits must be verified for your exact version and deployment.

### 27.1. Moving Chunks Differs from Changing Shard Keys

Moving/splitting chunks changes physical placement under the same key definition; resharding changes how data is partitioned by key. Never confuse the two.

### 27.2. There Is No Blanket Rule That "Shard Keys Can Never Change"

Some shard-key value updates and collection resharding operations are conditionally supported in specific versions. Never infer API capabilities or limits from outdated advice.

### 27.3. Native Resharding Does Not Split Embedded Event Arrays

The engine may support changing the shard key, yet splitting embedded documents, updating Java readers, old indexes, CDC, and aggregate boundaries remain application migrations.

### 27.4. Change Streams

Verify resume tokens, retention, and consumer behavior across topology changes; never assume a long-paused CDC consumer can resume from an old token.

### 27.5. Operational Readiness

Verify disk headroom, data skew, zone constraints, long transactions, canary queries, backup compatibility, and rollback plans.

## 28. DynamoDB: Changing Primary Keys Usually Needs New Items or Tables

In DynamoDB, an item's primary key defines its identity. You cannot update a partition/sort key via `UpdateItem` like an ordinary attribute; create an item under the new key and handle the old item per protocol.

### 28.1. Table Schemas

Changing the partition key schema across an entire table typically requires a new table or a supported migration tool. Adding a GSI does not alter base-table item primary keys.

### 28.2. Source-to-Target

Controlled Export/Scan, transform `PK/SK`, conditional writes, source Streams/outbox catch-up, and application routing cutover.

### 28.3. Per-Partition Hot Keys

A throttled `PK=TENANT#T1` can be spread across `TENANT#T1#B07`; however, listing by tenant requires fan-out and uniqueness is no longer local.

### 28.4. Transaction Limits

`TransactWriteItems` has strict API item/size limits and cannot bundle millions of item moves into a table-wide transaction.

### 28.5. Streams Retention Is Finite

Long backfills must monitor capture positions and catch-up margins; if history expires, rebootstrap per source semantics.

## 29. Cosmos DB for NoSQL: Partition Keys and Containers

Partition keys are foundational modeling choices. Whether a partition key can be changed via API/tools depends on account features and versions; the standard path is creating a target container and migrating data.

### 29.1. RU Budgets

Bulk copying, cross-partition queries, and change feed consumption all consume RUs; throttle workers so production avoids 429s.

### 29.2. Transactional Scope

Transactional batches and stored procedure semantics are typically scoped to a single logical partition. Changing partition keys can break old atomic scopes.

### 29.3. Unique Keys

Uniqueness is scoped to the partition. If the application requires tenant-wide unique `orderNumber`, verify how it is enforced after bucketing.

### 29.4. Change Feed Deletes

Change feed modes/configurations vary in delete tracking; never assume physical deletes emit full events automatically. Domain tombstones or an outbox may be needed.

### 29.5. Data Residency

Migration workers may move data across containers/regions; ensure every tenant stays strictly within permitted regions.

## 30. Cassandra/ScyllaDB: Primary Keys Drive Tables

In Cassandra/ScyllaDB, partition keys and clustering keys dictate token locality, query shapes, and row identity. Changing primary keys usually means creating new tables and migrating data.

### 30.1. Query-Driven Tables

`orders_by_id` and `orders_by_tenant_time` can serve distinct access patterns. One table need not satisfy every query.

### 30.2. Time Bucketing

`(tenantId, monthBucket, hashSuffix)` bounds partition width, yet the current month may still run hot and monthly queries must fan out.

### 30.3. Do Not Patch Key Changes with `ALLOW FILTERING`

If API queries do not match the primary key, `ALLOW FILTERING` can trigger heavy scans; design proper access paths instead.

### 30.4. LWT / Batches / CDC

Lightweight transactions, batches, and CDC differ in semantics and scope across products and versions; never treat a logged batch as an arbitrary multi-partition ACID transaction.

### 30.5. TTL, Tombstones, Repairs

Preserve delete/retention semantics when moving data; never manually delete SSTables or commit logs to clean up old schemas.

## 31. Redis Cluster: Changing Key Patterns and Hash Slots

Redis Cluster uses hash slots. Changing key names or hash tags can move keys to different slots:

~~~text
Old: order:T1:O9
New: order:{T1}:O9
~~~

### 31.1. Renaming Keys Is Not Just Editing Strings

Records still live under the old keys; copy/restore/rekey with accurate TTLs and types, handle live writes, and verify consistency.

### 31.2. Hash Tags and Locality

Sharing `{T1}` places multi-key operations into one slot, yet can concentrate a large tenant onto a single hot slot.

### 31.3. Cluster Slot Migration Differs from Application Migration

Moving physical slot ownership via Redis Cluster mechanisms differs from changing key formats in Java code.

### 31.4. TTL Preservation

Copying keys without preserving exact `expiresAt` either extends lifetimes illegally or expires sessions prematurely. Test thoroughly in staging.

## 32. Multi-Tenant Shared to Dedicated Placement

Not every hotspot requires changing shard keys. A whale tenant can be moved from a shared cluster to a dedicated cluster while keeping old logical IDs and schemas.

### 32.1. Per-Tenant Directory

`tenantId -> region, cluster, epoch, state`. Run tenant-scoped backfill, catch up, fence old owner, and switch routing per tenant.

### 32.2. Hot Items Still Need Separate Attention

A dedicated cluster does not let a single inventory item handle unbounded conditional writes. Aggregate invariants still constrain concurrency.

### 32.3. Cross-Collection Data

Moving a tenant must migrate Orders, Events, Payment receipts, idempotency records, indexes, outboxes, and backup configs—not just the main table.

### 32.4. Policy

Dedicated clusters may have distinct encryption keys, regions, or retention rules; migration must preserve tenant contracts.

## 33. Reconciliation: Counts Are Not Enough

Source and target having the exact same one million records while 100 carry the wrong version is still a failed migration.

### 33.1. Compare by Logical ID

Compare `(tenantId, orderId)`, version, status, amount, delete state, event sequence, and `expiresAt`.

### 33.2. Canonical Transform and Hashing

Convert v1 into a canonical v2 representation before computing digests, excluding approved transient fields. Matching hashes do not prove every business invariant, yet catch data drift fast.

### 33.3. Compare at the Same Point

If source is at v11 while target is at v10 due to CDC lag, immediate comparison reports false mismatches. Use watermark/version-aware reconciliation.

### 33.4. Per-Tenant/Per-Bucket Stats

Per-bucket counts, bytes, and checksums pinpoint missing key ranges rather than hiding issues behind cluster totals.

### 33.5. Domain Invariants

No duplicate orders, non-negative inventory, monotonic versions, balanced ledgers, valid event sequences, and tenant isolation must be checked independently.

## 34. Metrics and Quality Gates

| Category | Metrics |
|---|---|
| Backfill | Records/bytes completed, checkpoints |
| CDC | Lag, oldest event, retention horizon |
| Routing | Stale epochs, old-owner writes |
| Data | Missing/extra IDs, version mismatches |
| Deletes | Tombstones applied, resurrection cases |
| Business | p95/p99, errors, conflicts, duplicate orders |
| Capacity | CPU, I/O, RU/RCU/WCU, disk/network |
| Query | Fan-out, scanned/returned, index usage |
| Compatibility | v1/v2 reads, stale clients/jobs |
| Security | Cross-tenant/residency violations |
| Cost | Backfill requests, extra storage/egress |

### 34.1. Verifiable Cutover Gates

For example: target applied CDC through $W$, zero unexplained gaps, full required data reconciliation passed, old-owner fencing verified active, and APIs meet SLOs in canary.

### 34.2. Business-Driven Quality Gates

Define mismatch budgets and owners. A misaligned debug field differs from a wrong status/amount/balance; never strip critical fields just to display a "0 mismatch" chart.

### 34.3. Low Average Lag May Still Not Suffice

Average lag of 1 second can hide a single partition stuck for 30 minutes; track max lag and oldest unapplied age per partition.

## 35. Capacity and Migration Costs

### 35.1. Extra Source Reads

Backfill scans can trigger cache misses, disk I/O spikes, and higher user p99. Enforce rate budgets and suitable maintenance windows.

### 35.2. Extra Target Writes

Bulk imports, indexes, compaction, and replication can demand far more disk/RUs than steady-state live footprints. Provision target headroom.

### 35.3. Network Egress

Cross-region copying incurs egress charges and data-residency constraints; account for more than just DB ops.

### 35.4. Prolonged Migrations Double Storage

Old and new stores hold data concurrently for days or weeks, multiplying snapshot/backup, index, and CDC costs.

### 35.5. $N-1$ Failures

A target barely sufficient under normal load may collapse on node loss. Cutover readiness must size capacity for degraded states.

## 36. Rollback Before and After Cutover

### 36.1. Before Cutover

Old remains authoritative; stop backfill/shadow traffic and keep public reads/writes on old. Clean up staging per retention and supported APIs.

### 36.2. After Cutover

New has accepted fresh writes. Routing back to old without reverse-copying those writes loses ACKed data. Rollback becomes another migration—or you must roll forward by fixing target.

### 36.3. Reverse Migration

If forced to revert, build reverse capture, sync target→old, fence the new owner, lock a watermark, and advance to a new epoch. Never reopen old writers freely.

### 36.4. Data Retention

Retain old copies for the agreed recovery window, not indefinitely. When deleting, obey privacy/legal holds, backups, and restore requirements.

## 37. Runbook for Changing Shard Keys/Buckets/Schemas

1. Identify pain points, workloads, and SLO/correctness requirements.
2. Inventory controllers, consumers, scheduled jobs, indexes, caches, backups, tenants, and IAM.
3. Design v2 keys/buckets/schemas, versioning, routing epochs, and transaction invariants.
4. Validate query matrices, uniqueness, fan-out, partition skew, and expected costs.
5. Prepare target indexes, quotas, routing directory, capacity, and verified backups.
6. Deploy compatible readers/writers, converters, and feature flags.
7. Capture source changes under a consistent snapshot/watermark protocol.
8. Backfill in checkpointed batches with idempotent/versioned writes.
9. Catch up CDC, preserve deletes/TTLs, quarantine errors, and reconcile.
10. Run shadow reads/canaries with production-shaped workloads and tenant isolation checks.
11. Fence/drain old writes, lock watermark, and advance routing epoch.
12. Monitor new authority, stale clients, p99, conflicts, divergence, and costs.
13. Ramp cohorts gradually while maintaining recoverability and rollback/roll-forward runbooks.
14. Retire old schemas/data only after all consumers, backups, and retention gates pass.

### 37.1. Every Step Needs Exit Criteria

Never jump from "100% records copied" to "safe to cut over" while CDC lag, deletes, or legacy writers remain active.

### 37.2. Runbooks Must Name Owners

Who can advance the epoch? Who approves dropping the old table? Who reconciles Orders and Payments? Who halts migration if SLOs degrade? Avoid letting one automated job decide everything.

## 38. Case Study: Whale Tenant

In a booking SaaS, tenant A accounts for 60% of Order writes. The team introduces 32 hash buckets for Orders.

### 38.1. Benefits

Writes spread across more logical keys, relieving `tenantId`-only hotspots when traffic spans many independent Orders.

### 38.2. Risks

`listOrdersByTenant` becomes a multi-bucket merge; Property-level reservations still need an authority preventing double-bookings.

### 38.3. Migration

Backfill Orders, capture events, validate versions, shadow-read, switch tenant routing epoch, and monitor skew.

### 38.4. Lesson

Do not equate "splitting Orders across buckets" with "allowing concurrent writes to race on the same reservation."

## 39. Case Study: Switching to Time Buckets

An IoT system stores events partitioned by `deviceId` over many years. The new design uses `(deviceId, yearMonth)` for recent queries and retention.

### 39.1. Which Timestamp Determines the Bucket?

Event time or ingest time? Late events can arrive days later; define explicit rules and standardize on UTC or a consistent business timezone.

### 39.2. The Current Bucket Can Run Hot

Devices sending 10k events/s all land in the current month. A hash suffix can help, at the cost of fanning out single-month queries.

### 39.3. TTL

Retention anchored to `event occurred at` differs from `copied at`. Preserve original `expiresAt` rather than extending data lifetimes.

### 39.4. Verification

Check min/max event times, event IDs, duplicates, chronological ordering, late arrivals, and archive policies.

## 40. Case Study: Splitting a History Array

Order v1 embeds `events[]` and constantly rewrites the whole document. Order v2 splits summary and event records.

### 40.1. Converter

Keep `(tenantId, orderId, sequence, eventId)` deterministic rather than minting random IDs on each backfill run.

### 40.2. Consistency

Status transitions and event appends need a single source of truth with transaction/outbox guards—never write two collections independently and hope for the best.

### 40.3. Read APIs

`getOrderSummary` reads v2 summary; `listOrderEvents` paginates; clients expecting full history inline require an API contract update.

### 40.4. Old Data

Drop embedded v1 events only after verifying event sequences, hashes, and recovery—never by checking Order summaries alone.

## 41. Case Study: Increasing 8 to 64 Buckets

A system hardcodes `hash(orderId) % 8` in keys. After switching to 64, many lookups fail.

### 41.1. Cause

New services compute a bucket different from where existing records live. If some services stay on 8, two client sets write the same Order to two places.

### 41.2. Fix

Freeze v1 mappings, establish v2 keyspace/route versions, backfill + catch up, and switch authority per cohort. Reconcile duplicates and missing IDs.

### 41.3. With Virtual Buckets

Adding physical shards only updates owner mappings, avoiding logical bucket-count changes if virtual buckets are sufficiently fine-grained.

### 41.4. Prevention

Version hash and routing contracts, maintain golden vectors, reject writes from stale-route clients, and document migration runbooks.

## 42. Common Misconceptions

### "Changing a shard key is just changing an annotation"

False: data placement, routing, and query plans all need migration.

### "Changing the modulus scales buckets for free"

False: many logical IDs change location.

### "Even hashes mean even write load"

False: hot entities and hot tenants have skewed access frequencies.

### "Adding shards fixes a single hot counter"

Not when an invariant requires serializing updates on one entity.

### "Finished copying means safe"

Not when live writes occur without snapshots and CDC.

### "Starting CDC anytime after snapshot is fine"

False: it creates a gap.

### "Backfill upserts are always idempotent"

Not if they overwrite newer versions or mint new IDs per attempt.

### "Timestamps alone pick the newest record"

Not under clock skew or non-timestamp source ordering.

### "Deletes don't need migrating"

False: deleted records risk resurrection.

### "Dual-write gives two safe copies"

False: partial failures, reordering, and unknown commits cause drift.

### "Cutover is just swapping endpoints"

False: fencing, draining, watermarks, and authority transfer are also required.

### "Post-cutover rollback is just flipping a flag"

False once the target has ACKed new writes.

### "Equal record counts mean correctness"

False: values, versions, and events can still diverge.

### "Splitting documents is always better"

Not when an aggregate needs atomic updates or read locality.

### "Native engine resharding solves everything"

False: business transactions, authorization, indexes, CDC, and schemas still need verification.

### "Schema-less NoSQL needs no versioning"

False when multiple app versions and stored document shapes coexist.

### "Changing keys doesn't affect security"

False: tenant routing and data residency can change.

## 43. Pre-Cutover Checklist

1. Are migration goals measured by SLOs and correctness?
2. Are hot partitions distinguished from hot entities?
3. Has the access-pattern / read-write matrix been reviewed?
4. Are logical IDs kept stable?
5. Are bucket hashing, encoding, and versioning locked down?
6. Does the routing directory enforce owners and epochs?
7. Is fencing enforced at the write target?
8. Are v2 indexes and unique constraints in place?
9. Are aggregate and transaction scopes preserved?
10. Have all producers, consumers, jobs, and caches been inventoried?
11. Are compatible v1/v2 readers and writers deployed?
12. Have backups and restores been verified?
13. Does the target have sufficient capacity for live load plus migration?
14. Did backfill read from a consistent snapshot?
15. Does CDC join seamlessly to the snapshot via a valid watermark?
16. Do backfill/checkpoints support idempotent retries?
17. Do versioned CAS guards prevent state regressions?
18. Are deletes, TTLs, and tombstones handled?
19. Do shadow reads compare at matching logical versions?
20. Are counts, hashes, and invariants verified per tenant/bucket?
21. Are canaries and representative load profiles tested?
22. Are old in-flight writes drained and fenced?
23. Can stale routes refresh and retry safely?
24. Do read pagination/cursors align with the new version?
25. Are data residency, IAM, and tenant isolation verified?
26. Is there a plan for `UNKNOWN` commits and partial failures?
27. Is there a post-cutover roll-forward/reverse-migration plan?
28. Are alerts, owners, and sufficient CDC retention margins ready?
29. Is old data retained per retention/backup/privacy policies?
30. Is there a formal sign-off workflow for retiring the old source?

## 44. Practice Exercises

### Exercise 1 — Identifying Three Change Types

Distinguish moving physical shards, changing partition keys, increasing hash buckets, changing virtual bucket owners, and splitting embedded arrays. Which ones require re-keying data?

### Exercise 2 — Hot Partitions

A 12-shard cluster averages 35% CPU, yet one shard hits 98%; tenant A drives 60% of writes. Which metrics should you gather before deciding on migration?

### Exercise 3 — Hot Entities

One inventory item suffers thousands of conditional decrements/s. Why doesn't bucketing by `itemId` solve the contention?

### Exercise 4 — Hash Modulo

Given `hash=29`, `B=8` and `B=32`. Compute old/new buckets and describe what breaks if configs switch simultaneously across services.

### Exercise 5 — Virtual Buckets

Design 256 virtual buckets across 4 shards; after adding a fifth shard, how do you transfer ownership without changing Order IDs?

### Exercise 6 — Routing Epochs

Client holds epoch 10 while directory is at epoch 11. Write a protocol handling stale writes, route refreshes, and idempotency.

### Exercise 7 — Tenant-Scoped Keys

Compare PKs `tenantId`, `tenantId#orderId`, `tenantId#bucket`, and `tenantId#month` for get, list, and range queries.

### Exercise 8 — Fan-Out

A tenant spans 64 buckets and the API returns the 20 newest Orders. Design merge sorting, cursors, and concurrency caps.

### Exercise 9 — Uniqueness

`orderNumber` must be unique within a tenant, yet Orders span multiple buckets. Design a registry or transactional authority.

### Exercise 10 — Quotas

A tenant has a quota of 1,000 active jobs spread across buckets. Why can eventual counting before allowing writes exceed the quota?

### Exercise 11 — Document Splits

An Order has an unbounded `events[]` array. Propose a `summary + events` schema and state transaction/outbox semantics.

### Exercise 12 — Avoiding Over-Splitting

An Order always contains at most five line items and every GET needs them. Should you split? Explain the aggregate tradeoff.

### Exercise 13 — Schema Versioning

Rename `customerName` to `customer.displayName`; design v1/v2 readers and expand–migrate–contract.

### Exercise 14 — Regressing Upserts

Snapshot v7 backfill arrives after CDC already wrote v8. Write a safe apply condition.

### Exercise 15 — Tombstones

Source deletes at v9 while backfill v7 arrives late. Why must the target never resurrect the record?

### Exercise 16 — TTL

A session's original `expiresAt` is 12:00. What goes wrong if it is copied at 11:59 and given a 24-hour TTL from copy time?

### Exercise 17 — Watermarks

Snapshot at W1, CDC starts at W2 > W1. Explain the gap and how to establish a consistent handoff.

### Exercise 18 — CDC Reordering

Target receives v10 and then v9 for the same Order; define monotonic apply and duplicate handling.

### Exercise 19 — Crash After 90 Writes

A worker commits 90/100 target records and crashes before checkpointing. How do you resume without duplicates?

### Exercise 20 — Unknown Commits

Old write succeeds while target times out; propose outbox/idempotency/reconciliation instead of retrying with a new command.

### Exercise 21 — Cutover Fencing

An old writer starts before the route switch yet commits afterward. Design a drain/epoch protocol.

### Exercise 22 — Backlogs

Source emits 50k events/s while consumer applies 30k/s. Compute backlog growth and conditions needed to catch up.

### Exercise 23 — MongoDB

Distinguish chunk movement, resharding, and document schema migration. What can't native resharding fix automatically?

### Exercise 24 — DynamoDB

Moving from `PK=tenantId` to `tenantId#bucket`: plan the new table, conditional copy, Streams, and cutover.

### Exercise 25 — Cosmos DB

Changing a container's partition key: detail RU budgets, transaction scopes, unique keys, and change feed delete risks.

### Exercise 26 — Cassandra

Moving from `orders_by_tenant` to `orders_by_tenant_month`: choose partition widths, clustering order, and TTL/tombstones.

### Exercise 27 — Redis Cluster

Changing `order:T1:O9` to `order:{T1}:O9`: analyze hash slots, hot tenants, and TTL preservation.

### Exercise 28 — Java Transforms

Write a pure converter from `LegacyOrder` to `OrderV2 + EventV2` with deterministic event IDs.

### Exercise 29 — Golden Vectors

Write hash output tests for Unicode and punctuation; why must canonical byte formats be pinned between Java and Go?

### Exercise 30 — Security

A worker reads tenant A and writes into B's bucket. Design tenant/region checks and credential scoping.

### Exercise 31 — Reconciliation

Source and target both have 1 million records, yet 100 carry the wrong status. Design ID/version/hash checks and business invariants.

### Exercise 32 — Shadow Reads

Source is at v11 while target is at v10 due to CDC lag. How do you compare at matching watermarks before flagging errors?

### Exercise 33 — Rollback

Target accepted 20k writes post-cutover. Why is flipping routing back to old unsafe? Propose a reverse migration.

### Exercise 34 — SLO Regression

Get-Order p99 drops, yet list-by-tenant p99 jumps 8×. Choose SLO/cost gates based on workload mix.

### Exercise 35 — Restore Compatibility

An old backup holds schema v1 while the application only runs v2. Design restore/migration and retain compatible tooling.

### Exercise 36 — Comprehensive

Write a runbook for 100 million Orders: design virtual buckets, indexes, consistent snapshots, CDC, backfill, quality gates, fencing, canary, cutover, and retirement.

### Exercise 37 — Catching Flawed Chains

A team changes `B=8` to `B=32`, runs non-idempotent dual-writes, drops tombstones, and uses stale cursors. List at least eight risks and fixes.

### Exercise 38 — Booking

A booking platform has a whale tenant, one hot property, and oversized Order events. Which parts need bucketing, which need document splitting, and which must keep a dedicated no-double-booking invariant?

---

**Conclusion:** **Changing shard keys, bucketing schemes, or document structures** migrates **storage placement, read/write protocols, and consistency boundaries** all at once. Hashing and bucketing require stable contracts; changing bucket counts never moves records automatically. Splitting documents changes both read costs and transaction/outbox semantics. When live writes continue, you need snapshots and change capture bridged by watermarks, checkpointed/idempotent backfills, version guards and tombstones, comparisons at aligned logical versions, and **fencing the old owner before advancing the routing epoch**. Post-cutover, rollback is no longer a simple flag flip once the target has accepted new writes. Retire old data only after queries, tenants, caches, CDC, backups, permissions, and business invariants are all verified. The aim is better distribution and access **without losing, duplicating, mis-scoping, or resurrecting business data**.
