# Changing Keys, Splitting Collections, or Moving Data to New Partitions

A Java application may start with an `orders` collection using `orderId` as its key, then evolve into a multi-tenant service requiring a `(tenantId, orderId)` key. As data grows, a large document may need to be split into specialized collections, or records may need to be redistributed to avoid hot partitions. These changes affect access patterns, uniqueness, update ordering, and data recovery paths.

In NoSQL systems such as MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph), **changing the key model or storage location is typically a true data migration**. Even if a field or collection name can be changed quickly, existing data and running application versions must continue reading and writing correctly. The goal is to execute a safe evolution with measurable progress, clear cutover points, and a recovery plan.

## 1. Three Types of Changes to Distinguish

| Change | Before → After | Reason | Primary Risks |
| --- | --- | --- | --- |
| **Changing identifier key** | `_id = orderId` → `_id = tenantId + orderId` | Multi-tenancy, system consolidation, new identifier rules | Key collisions, broken old references, events updating wrong record |
| **Splitting collections / data model** | `profiles` holding both personal info and preferences → `profiles` + `preferences` | Reduce document size, access control, different update cadences | Desynchronized parts, old queries missing fields |
| **Changing partition key or redistributing** | Cassandra partitioned by `tenantId` → `(tenantId, monthBucket)` | Avoid oversized/hot partitions, serve new query patterns | Old and new records in two locations, out-of-order writes, missed records on scan |

Distinguish **logical key changes** from **physical data movement orchestrated by the database**. For example, adding nodes so Cassandra automatically rebalances token ranges or using MongoDB-supported resharding are topology operations. Changing `tenantId` to `(tenantId, monthBucket)` changes the *application key model*, requiring new data and query design. Do not use these two concepts interchangeably.

For a Java service, every place that depends on the key must be reviewed: entities, repositories, caches, event payloads, APIs, URLs, tenant authorization, message broker keys, indexes, batch jobs, reports, and recovery procedures.

## 2. Defining Invariants Before Migrating

Do not start with copy commands. First, state what must remain true in every system state:

1. **Uniqueness:** a business entity has a single canonical identifier in the new key space. For instance, `(tenantId, orderId)` is unique even if two tenants are allowed to use the same `orderId`.
2. **Data preservation:** every object active at the cutover point can be found in the new structure, including records created, updated, or deleted while backfill runs.
3. **No version regression:** older events must not overwrite newer values; stale deletes must not resurrect records.
4. **Correct access contract:** Java APIs return accurate results and enforce tenant checks; read queries do not depend on the old storage layout.
5. **Forward/recovery capability:** it is clear which phase the system is in, which component is the *source of truth*, and which changes need to be replayed.
6. **Within operational limits:** backfill rate does not breach SLOs, exhaust resources, cause excessive write amplification, or spike latency.

Example changing from `orderId` to a tenant-scoped key:

| Object | Old Key | New Key | Required Contract |
| --- | --- | --- | --- |
| Order | `ORD-42` | `(shop-a, ORD-42)` | No ambiguity with `(shop-b, ORD-42)` |
| Redis Cache | `order:ORD-42` | `order:v2:shop-a:ORD-42` | Old cache must never return another tenant's data |
| Event | `orderId` | `tenantId`, `orderId`, `revision` | Consumers can route and discard stale updates |
| Java Endpoint | `GET /orders/{id}` | `GET /tenants/{tenant}/orders/{id}` | Tenant access permissions must be enforced server-side |

If old data lacks `tenantId`, you need a rule to determine the tenant and an exception-handling queue. **Never fill in a default tenant** when it cannot be proven correct.

## 3. Data Assessment and Target Model Design

A solid migration design has three components:

- **Mapping specification:** how each old record transforms into a new record, including justified defaults, key normalization, data types, reference structures, and invalid-record rules.
- **Read/write plan:** where the application accepts updates in each phase; how changes propagate to the new structure; how to avoid incomplete or erroneous reads.
- **Completion evidence:** coverage metrics, invariant checks, offsets/*watermarks*, cutover criteria, and conditions for removing the old structure.

Survey record counts, sizes, tenant counts, null-key rates, duplicates, skew, TTLs, update/delete traffic, indexes, batch limits, and query paths up front. For example, if 70% of data belongs to one tenant, partitioning solely by `tenantId` will still create a hot partition even after switching from a single key to a composite key.

### Key Normalization and Collision Detection

Concatenating `tenant + ":" + orderId` is only safe if escaping/encoding rules are defined. With two unnormalized strings, `a:b + c` and `a + b:c` can produce the same result. Use the database's native composite key type whenever possible; if a string key is needed for a cache, encode each component.

Java example using URL-safe Base64 to preserve component boundaries:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

public final class OrderKeys {
    private static String component(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("Missing key component");
        }
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(input.getBytes(StandardCharsets.UTF_8));
    }

    public static String cacheKey(String tenantId, String orderId) {
        return "order:v2:" + component(tenantId) + ":" + component(orderId);
    }
}
~~~

This code produces an unambiguous string representation for the received components, but it **does not automatically handle** business rules such as case sensitivity, Unicode normalization, or tenant aliases. Those rules must be agreed upon before backfill. If existing code already uses a safe encoding strategy, maintain compatibility with it.

## 4. Online Migration Workflow: Expand → Sync → Switch → Contract

For systems serving live traffic, the `expand–migrate–contract` model allows old and new application versions to coexist during the transition:

~~~mermaid
flowchart TD
    A[1. Expand: create new structure and indexes] --> B[2. Capture changes: outbox or CDC]
    B --> C[3. Backfill historical data with checkpoints]
    C --> D[4. Catch up on changes and reconcile]
    D --> E{Cutover conditions met?}
    E -- No --> F[Continue replay / fix discrepancies]
    F --> D
    E -- Yes --> G[5. Switch reads, then switch write authority]
    G --> H[6. Monitor and retain rollback window]
    H --> I[7. Retire old paths once dependencies are gone]
~~~

### Phase 1 — Expand: Prepare Before Copying

Create new collections/tables/indexes/schemas, update code to accept both formats, and deploy compatible versions. Old read paths keep working. For multi-tenant data, new access controls must be ready before exposing new endpoints.

Establish a **single source of truth** in each phase. For instance, while MongoDB `orders_v1` remains the source of truth, user updates write to `orders_v1` and change events; `orders_v2` is a rebuildable replica. Both sides must not independently accept business updates without a conflict resolution mechanism.

### Phase 2 — Concurrent Change Capture

Backfills can take hours. If you simply copy at 09:00 and finish at 11:00, all changes between 09:00 and 11:00 may be missing in the target. You must **capture changes starting at or before the snapshot point** and have a strategy to handle overlap between backfill and the change stream.

Common approaches:

- **Transactional outbox:** update source data and write an event to the outbox in **the same database-supported transaction**. A worker relays events to the target; repeated operations must be idempotent.
- **Change Data Capture (CDC):** read changes from a supported oplog/change stream/log, store checkpoints, and monitor the risk of log retention expiring before backfill completes.
- **Application dual write:** write to both places simultaneously; simple to prototype, but can succeed at the source and fail at the target. If used, it requires durable retries, reconciliation, and an explicit designation of which side is the source of truth.

Updating the source and publishing directly to a broker are usually **not atomic**. If the process crashes between the two calls, the event is lost. An outbox inside the source transaction closes this gap, while event delivery and offset acknowledgment are typically *at-least-once*: workers must handle duplicates.

### Phase 3 — Checkpointed Backfill

Scan by a stable key, use cursor/range pagination, and rate-limit operations; keep work units small enough to retry. Avoid offset pagination on a dataset undergoing continuous inserts/deletes because record positions shift; avoid holding a single transaction/snapshot open too long if it creates retention pressure.

Each work unit should record `lastProcessedKey`, snapshot boundary information, processed count, failure count, and program version. On retry, re-applying the same record must yield the same outcome. Structural errors or mismatched data must be logged to a reprocessable reconciliation queue, never silently ignored.

### Phase 4 — Catch-Up and Reconciliation

Replay the log/outbox up to the chosen watermark and monitor source-to-target lag. Because backfill and event order can interleave out of sequence, applying writes at the target must be based on **per-entity ordered versions**, not "whichever job ran later is newer." Then compare counts, keys, canonical content hashes, invariants, and representative data samples.

### Phase 5 — Controlled Cutover

Use feature flags or request routing to switch reads for a small percentage first; monitor diffs and errors. Switch write authority only when the new path is stable, access controls are verified, and the rollback path has been tested. If any application version still writes the old structure, eliminate that write path completely before retiring the old source.

### Phase 6 — Contract: Retire After Observation Window

Delete old data, indexes, aliases, endpoints, or consumers only after verifying no users, background jobs, integrations, or old releases still depend on them; retain backups per policy. Contracting too early turns a simple rollback into data loss.

## 5. Changing Keys in MongoDB: Create New Records Then Switch References

MongoDB's `_id` field is immutable on existing documents. Therefore, when changing an order's `_id`, the standard approach is creating documents with the new key in a target collection, then switching read/write paths; `_id` cannot be updated in place like a regular field.

Example source document:

~~~json
{
  "_id": "ORD-42",
  "tenantId": "shop-a",
  "status": "PAID",
  "revision": 18
}
~~~

Target format:

~~~json
{
  "_id": {"tenantId": "shop-a", "orderId": "ORD-42"},
  "tenantId": "shop-a",
  "orderId": "ORD-42",
  "status": "PAID",
  "revision": 18,
  "schemaVersion": 2
}
~~~

In this example, `_id` is a nested document in MongoDB; ensure mappers/serializers use a **fixed field order** when representing the document key, or choose a stable canonical key value. Create indexes serving real queries and inspect the query planner. The new key structure must be applied consistently across APIs and caches.

If two old orders with the same `orderId` from different tenants were previously collapsed into one record, backfill cannot automatically recover overwritten data; original data must be identified from audit/event logs or flagged for manual handling.

### References and Aliases

When clients or other tables still store the old `orderId`, you can maintain a mapping layer:

| Old Key | Authenticated Tenant | Target Key |
| --- | --- | --- |
| `ORD-42` | `shop-a` | `(shop-a, ORD-42)` |
| `ORD-42` | `shop-b` | `(shop-b, ORD-42)` |

Here it is **impossible** to look up by `ORD-42` alone: lacking the tenant makes the mapping non-unique. Change the API contract or derive the tenant from authenticated context with authorization checks. Aliases are only for the transition window, with a defined expiration and usage metrics to decide when to retire them.

## 6. Splitting Collections: Data Consistency and Read Contracts

Suppose a MongoDB `customer_profiles` collection stores both core info and frequently updated preferences:

~~~json
{
  "_id": "user-73",
  "displayName": "Lan",
  "contactEmail": "lan@example.test",
  "notificationPreferences": {"email": true, "push": false},
  "theme": "dark",
  "revision": 7
}
~~~

After migration:

~~~text
customer_profiles_v2:
  { _id: "user-73", displayName, contactEmail, revision }

customer_preferences:
  { _id: "user-73", notificationPreferences, theme, revision }
~~~

Splitting prevents preference updates from rewriting the profile document, but **two collections do not automatically form an atomic update**. In MongoDB, multi-document transactions can be used if the deployment supports and configures them appropriately. Weigh transaction overhead and contention; do not force transactions on every write path by default.

If profiles and preferences do not require immediate synchronization, a source-of-truth + outbox/projection model is often more suitable. For systems tolerant of bounded lag, the read path can join two records with the same logical `revision` or accept clearly documented eventual consistency. If the business requires identical versions, check markers/versions and retry if the two sides have not converged.

**Data splitting rules** must clarify:

- Which fields belong to which collection; which fields are nullable; defaults starting from which `schemaVersion`.
- Transaction boundaries: how account creation/deletion handles preferences; whether preferences may arrive with lag.
- Indexes and uniqueness: whether old profile indexes still make sense after fields move.
- Security and lifecycle: whether sensitive data, TTLs, deletion policies, and backups across the two collections must share a common boundary.
- Performance: extra reads or `$lookup` may slow endpoints; load test before cutover.

If splitting to reduce hotspots, verify in practice that updates to the two parts actually separate contention. There is no benefit if every request still writes to both collections.

## 7. Moving to a New Partition Key in Cassandra

In Cassandra, `PRIMARY KEY` defines the partition key and clustering columns, constraining efficient query patterns. **A row's partition key cannot be changed in place** with an `UPDATE` statement like a regular attribute. To change the key model, create a new table, write data under the new key, and switch readers/writers.

Suppose the old table groups orders by tenant:

~~~sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    order_id uuid,
    status text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id), order_id)
);
~~~

When a large tenant creates overly wide partitions, you can split by month:

~~~sql
CREATE TABLE orders_by_tenant_month (
    tenant_id text,
    yyyy_mm text,
    order_id uuid,
    status text,
    revision bigint,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, yyyy_mm), order_id)
);
~~~

In the target schema, each `(tenant_id, yyyy_mm)` is a partition. The Java application must know the order's month or have a lookup mechanism to route queries; reading multiple months requires multiple queries or a pre-designed auxiliary table. If one tenant's traffic in a single month is still too hot, add another bucket (such as a hash bucket) tailored to query targets and data volume.

Specific risks:

- **Partitioning and queries:** reading by `tenantId` alone is no longer a query with a full partition key. Do not rely on `ALLOW FILTERING` as a substitute for an access strategy.
- **Replicas and consistency:** backfill may read from a replica that has not received all updates. Choose appropriate consistency levels and repair/reconciliation processes; they do not replace change capture during migration.
- **Timestamps, tombstones, TTLs:** Cassandra reconciles cells by timestamp and tombstones. Changing copy/replay order, rewriting timestamps, or failing to preserve TTLs can resurrect deleted records or cause data to outlive its intended retention.
- **Event ordering:** writing to a new partition does not guarantee global ordering across events from different source partitions. Use per-entity `revision` with conditional writes (e.g., LWT if truly needed) or a per-key ordered worker.
- **Storage management:** migrations can double write/disk volume for extended periods; monitor compaction, GC, latency, and disk capacity.

If the goal is rebalancing token ranges after adding/removing nodes **without changing the primary key**, use Cassandra's supported cluster operational procedures instead of copying to a new table. That task solves a different physical problem.

## 8. Redis and Neo4j: Keys and References Have Distinct Characteristics

### Redis: Safely Changing Keyspaces

Redis typically uses hierarchical keys such as `order:{tenant}:{orderId}`. When changing prefixes or adding a tenant, account for TTLs, data types, encodings, cache stampedes, and clients still reading old keys.

- `SCAN` is suitable for iterating the keyspace incrementally, but it is not a consistent snapshot; keys can change during the scan, duplicates may appear, and concurrent mutations are not guaranteed to be captured. Pair it with mutation capture or rebuild from the authoritative source.
- `RENAME` operates on keys within supported single-node/cluster limits. In Redis Cluster, multi-key operations are generally constrained to the **same hash slot**; do not treat cross-slot renaming as a universal migration mechanism.
- When copying keys, preserve or intentionally recalculate TTLs; cached old data may expire during copy. For rebuildable cache data, deploying code that reads `v2` keys and repopulates from the source of truth is often easier to control than migrating every old key.
- For business data where Redis is the source of truth, require snapshots/backups and an explicit synchronization protocol; never assume caches can simply be flushed and rebuilt.

If both `v1` and `v2` keys exist, set a consistency rule: when `v2` data is preferred, when fallback occurs, and when `v1` reads stop. Prevent serving one tenant's `v1` key value to another tenant.

### Neo4j: Using Stable Business Keys

In Neo4j, prefer business-identifier properties with appropriate unique constraints rather than relying on internal node IDs as stable identifiers for APIs or migrations.

Example identifying tenant-scoped orders in a graph:

~~~cypher
CREATE CONSTRAINT order_business_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Composite-property constraints may depend on the deployed edition/version; verify support in your actual Neo4j instance. A canonical `orderKey` property with a unique constraint on that property can be used when broader compatibility is needed.

When changing business IDs, inspect relationships attached to existing nodes. If keeping the same node and updating properties within an appropriate transaction/constraint, relationships stay attached; if creating a new node and migrating data, re-link relationships before deleting the old node. `MERGE` aids pattern-based identification with suitable indexes/constraints, but it does not automatically resolve conflicts across multiple update sources.

## 9. Backfill and Change Streams: Preventing Lost Updates and Resurrection of Deleted Records

This is the subtlest failure mode in online migrations:

~~~mermaid
sequenceDiagram
    participant Source as Source Data
    participant Copy as Backfill
    participant Events as Change Stream
    participant Target as Target Data
    Copy->>Source: Read order O, revision = 5
    Source->>Events: Order O updated to revision = 6
    Events->>Target: Write revision = 6
    Copy->>Target: Write revision = 5 (arrives late)
    Note over Target: Blind overwrite replaces newer record with stale data
~~~

Therefore, **target application must be conditional**: accept an event only if its version is higher than the version already applied for that key. The check-and-write must be atomic at the target, or at least serialized per entity; a separate "read version then write" across two requests is vulnerable to races.

Java pseudocode describing the protocol (the `applyIfNewer` and `commit` methods must be implemented against the real datastore/broker):

~~~java
record OrderChange(
        String tenantId,
        String orderId,
        long revision,
        boolean deleted,
        String payload) {}

void consume(OrderChange event, String partition, long offset) {
    String key = OrderKeys.cacheKey(event.tenantId(), event.orderId());

    // Atomic CAS or conditional upsert per entity.
    // Even deletions write a tombstone/revision retained long enough.
    target.applyIfNewer(key, event.revision(),
            event.deleted(), event.payload());

    // Ack after target update is durable.
    // If crash occurs before ack, broker redelivers: duplicate handling must be safe.
    checkpoints.commit(partition, offset);
}
~~~

**Do not physically delete immediately** if stale events can still arrive later. For example, if an order at revision 8 was deleted, a late-running backfill carrying revision 5 could write revision 5 back and "resurrect" the order if the target has no record or tombstone. Retain a tombstone with an appropriate revision/cutoff until all old replay sources can no longer return. Tombstone retention must cover backfill duration, retries, log retention, and the rollback window.

A service-generated `updatedAt` from host clocks is a weak ordering basis: clock skew can invert timestamps. Prefer a monotonic per-entity sequence/revision at the source of truth, or well-defined stream tokens/offsets (never compare offsets across different partitions). When concurrent edits occur, define business conflict resolution rules.

### Writing Source Data and Outbox from Java

Conceptual example with Spring Data MongoDB:

~~~java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public OrderApplicationService(
            OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public void changeStatus(String tenantId, String orderId, String status) {
        OrderEntity order = orders.findByTenantIdAndOrderId(tenantId, orderId)
                .orElseThrow();
        order.changeStatus(status);

        // Entity has @Version and appropriate optimistic locking.
        orders.save(order);

        // Same MongoDB transaction as the source update.
        outbox.save(OrderChangedEvent.from(order));
    }
}
~~~

This snippet illustrates the **business concept**, depending on project-defined repository/entity classes. `@Transactional` only behaves as intended when a `MongoTransactionManager` is configured, a transaction-capable deployment is used, and the same resource/session applies. `@Version` prevents lost updates at the source when configured properly; outbox events need stable `eventId` and `revision` values. Do not treat this snippet as a cross-store transaction spanning MongoDB, Redis, Cassandra, and Neo4j.

CDC/outbox workers should record per-partition progress, measure lag, and implement retries with backoff and a dead-letter/reconciliation queue. If changing the **event broker partition key**, the same entity may move to a new partition; ordering within the old partition is no longer automatically preserved across both partitions. Version fencing or an explicit drain/barrier phase is required.

## 10. Switching Reads/Writes Without Causing Split-Brain

An operational state matrix helps prevent both sides from acting as the source of truth simultaneously:

| Phase | App Reads | Business Writes | Synchronization | Exit Criteria |
| --- | --- | --- | --- | --- |
| Preparation | V1 source | V1 | Start outbox/CDC | Change capture ready, V2 schema stable |
| Backfill | V1 | V1 | Copy history + replay to V2 | Coverage meets target, discrepancies resolvable |
| Shadow/canary | Primarily V1; compare V2 results | V1 | Monitor offset/lag | Discrepancies within threshold, p95 meets target |
| Cutover | V2 for migrated cohorts | V2 per authority-switch plan | Block independent V1 writes, keep recovery path | No old writers, checkpoints aligned |
| Stabilization | V2 | V2 | Monitor, reverse-sync if rollback strategy requires | Rollback window closed, V1 dependencies gone |
| Contract | V2 | V2 | Stop old paths | Backup/restore and retention plan verified |

Note on **cutover**: once V2 has accepted new writes, simply "flipping a feature flag back to V1" can lose data. Safe rollback requires one of the tested options: maintaining controlled reverse synchronization, pausing writes to replay changes from V2 back to V1, or keeping an authoritative event log to rebuild. Define a point of no return after which rollback must become a **forward fix**.

For an API accessing across systems, route consistently at the service gateway/repository layer to avoid a single request reading V1 and writing V2 within one business operation without compatibility rules. Across multiple Java instances, configuration versions, schema contracts, and cutover state should be tracked centrally; stale config caches can cause an instance to keep writing to the wrong location.

## 11. Reconciliation: Proving Correctness, Not Just Matching Counts

Comparing `count(*)` or total document counts detects only a subset of errors. Two datasets with identical record counts can still differ in content or mix up tenants.

Verification layers should include:

- **Coverage:** percentage of source keys mapped to target; count of unresolved tenant keys; count of type-conversion failures; count of target duplicates.
- **Freshness:** whether target `revision` or watermark has caught up per key/partition; event lag and retry counts.
- **Correctness:** compare a canonical serialized representation of business fields, bucketed checksums, or stratified samples; check deleted/tombstoned records as well.
- **Business invariants:** each order belongs to the right tenant, no duplicate keys, accurate totals, valid order-payment links, no sensitive data leaking across tenants.
- **Functionality and performance:** key queries return equivalent results and ordering per contract; latency, error rates, hot keys/partitions, index overhead, and disk usage stay within limits.
- **Recoverability:** test restarting workers from checkpoints, replaying duplicate log segments, failing a batch, and restoring data after a controlled rollback.

**Sample reconciliation report** per migration unit:

~~~yaml
migrationId: "orders-tenant-key-v2"
sourceOfTruth: "orders_v1"
target: "orders_v2"
range: "tenant=shop-a; orderId=[0000,1000)"
capturedChangePosition: "checkpoint-from-source-capture"
lastBackfilledKey: "ORD-0999"
sourceRecordsExamined: 1000
targetRecordsVerified: 1000
unresolvedMappings: 0
staleRevisions: 0
missingDeletes: 0
comparisonResult: PASS
~~~

The log positions, counts, and ranges in the example are illustrative; in practice they must come from the real checkpointing mechanism, with a way to reconcile live changing data and record evidence. Never store a bare `PASS` without recording the reconciler code version, scope, and measurement timestamp.

## 12. Key Implementation Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Starting backfill before change capture without a snapshot boundary | Ongoing updates are missed | Set up CDC/outbox with watermark first; verify continuous log coverage |
| Blindly overwriting on copy | Stale-revision backfill replaces newer updates | CAS / monotonic per-entity version at target |
| Physically deleting immediately on delete event | Stale copy resurrects data | Retain tombstones/revision markers long enough |
| Changing keys while forgetting downstream references | APIs, caches, or consumers misread or fail lookups | Dependency inventory and controlled alias phase |
| Directly dual-writing V1 and V2 and ignoring one-sided errors | Persistent divergence between stores | Single source of truth + outbox/CDC, idempotent replay |
| Changing partition key while keeping old queries | Full scans, hotspots, or unsupported queries | Design tables for access patterns and benchmark |
| Shifting all traffic at once | No early warning before overload | Shadow reads, canaries, and rollback thresholds |
| Attempting rollback without accounting for new V2 writes | Post-cutover changes are lost | Rollback window with replay/reverse-sync or forward fix |
| Forgetting TTLs and expiring data | Data outlives retention or expires prematurely | TTL rules at copy time, test expiration |
| Testing only against static data | Misses races under concurrent updates/deletes | Generate concurrent traffic and inject failures in staging |

## 13. Hands-On Lab: From `orderId` Key to `(tenantId, orderId)`

Build a prototype Java application on MongoDB with two collections `orders_v1` and `orders_v2`. Initial data spans multiple tenants and includes orders across two tenants sharing the same `orderId` (note that the V1 structure must validly allow such records, e.g., using an internal key or separate namespaces; two documents cannot share the same `_id` in a single collection).

1. **Design:** specify logical/physical source keys, target mapping, indexes, tenant-scoped APIs, and duplicate-key handling rules; define tenant-isolation security invariants.
2. **Prepare:** create the V2 collection and required indexes; update the application to write V1 and an outbox entry within a supported MongoDB transaction.
3. **Generate load:** run concurrent order create/update/delete streams while a backfill worker scans in batches with checkpoints.
4. **Synchronize:** consume the outbox into V2 ordered by `revision`; intentionally replay stale events and attempt a backfill write after a newer event; verify no version overwrite occurs.
5. **Verify:** reconcile key counts, attribute checksums, tombstones, and tenant alignment; run shadow reads and measure latency.
6. **Switch:** enable V2 reads for a traffic cohort, switch write authority once criteria are met; simulate consumer failure and recover from checkpoint.
7. **Rollback:** test reverting to the V1 source after new V2 writes occur using the designed reverse-sync or replay plan; document the exact point where safe rollback ends.

You can extend the same lab with a Redis cache `order:v2:...` or Cassandra `orders_by_tenant_month` to evaluate impacts on partition keys and queries. If testing on a multi-node setup, run workloads with realistic tenant skew and monitor write amplification.

**Completion criteria:** explain the change-capture boundary, prove records updated/deleted during backfill are not lost, zero cross-tenant key collisions, identify the source of truth in every phase, and provide reconciliation evidence before and after cutover.

## 14. Pre-Operation Decision Checklist

Before running the migration, the deployment team must clearly answer: are the new keys unique and routed correctly; have all writers, readers, and references been inventoried; at what point does the change log begin; is retention long enough for backfill and retries; do revision/tombstone rules prevent stale data overwrites; do Cassandra/MongoDB/Redis/Neo4j support the exact planned operations; has rollback been tested after new writes hit the new structure; and who holds authority to decide cutover if metrics miss targets?

A safe data evolution concludes when **the new model has become the confirmed source of truth**, all update and query flows satisfy invariants, backup/restore has been tested, and no mandatory dependency on the old key or collection remains. The moment the copy job finishes is only one milestone along that journey.
