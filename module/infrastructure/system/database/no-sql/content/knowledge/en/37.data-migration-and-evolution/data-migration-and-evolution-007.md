# Expand/Contract and Compatibility Across Multiple Application Versions

Changing data structures in NoSQL is rarely like editing a Java class and redeploying the entire service at once. In reality, **multiple application versions can access the same collection, table, or keyspace concurrently over an extended period**: one group of pods already runs the new release while others still run the old one; a background worker has not been upgraded; a mobile app stays offline for weeks; a CDC job is still draining old events; or one region has not finished its rolling deployment.

Deploying a breaking change too early causes subtle failures:

- New Java code reads only `renterName`, while most existing documents still hold `customerName`.
- Legacy code calls `replaceOne()` and accidentally **erases the new field** written by the new release.
- Backfill reaches 99%, then an old job runs and writes stale values into already-migrated records.
- A new search index is built, yet the CDC consumer still has a 30-minute backlog.
- The new app writes enum value `CONFIRMED_V2`, causing the old app to fail parsing.
- Two writer groups update different fields with conflicting values; after rollback, nobody knows which field is right.
- An old index or column is dropped while a pod, batch job, or mobile client still depends on it.

**Expand/contract** is a pattern for rolling out changes **across overlapping compatibility phases**. We **expand** read/write capabilities and storage structures first, **migrate** data and traffic measurably, and only **contract** (remove) legacy structures once zero remaining dependencies are proven.

This lesson belongs to the chapter **Migration and Evolution** of the **Database NoSQL** module. You will learn to design contracts between old and new readers/writers, manage backfills, CDC, versioning, concurrency, indexes, rollouts, rollbacks, and engine-specific nuances across MongoDB, Cassandra, DynamoDB, Redis, and search systems.

> **Core Principle:** For every change, do not ask merely "Does the new code work?" Ask **"At every stage, can all coexisting reader–writer–data-version combinations understand and preserve one another's data?"** Only `contract` once legacy paths genuinely no longer serve workloads or rollback windows.

---

## 1. What Problem Does Expand/Contract Solve?

A system never upgrades instantaneously across all runtimes. You may have:

```text
Time ------------------------------>

App v1: [========== running =========]
App v2:               [========== running =========]
Worker v1:        [===============]
Worker v2:                        [========]
Documents v1: [========================= ...]
Documents v2:           [====================== ...]
```

Throughout the overlap window, all components must interact safely.

### 1.1. Goals

1. Avoid service downtime just to change schemas.
2. Prevent old readers from crashing on new data.
3. Prevent old writers from silently dropping new fields.
4. Transform massive datasets incrementally in batches.
5. Expose clear signals showing what has converted and what has not.
6. Maintain a bounded, well-defined rollback window.
7. Remove legacy structures only with evidence.

### 1.2. What This Pattern Does Not Guarantee Automatically

Expand/contract **does not create atomic cross-system migration by itself**, cannot fix every semantic business change automatically, and does not turn NoSQL into a globally transactional system. You must still design idempotency, ordering, source-of-truth rules, and invariants for your specific case.

---

## 2. Running Example: Renaming a Renter Name Field

The `bookings` collection previously stored:

```json
{
  "_id": "booking-1001",
  "tenantId": "rental-a",
  "customerName": "Nguyen Van A",
  "status": "CONFIRMED",
  "revision": 17
}
```

New requirement: the standard field name is `renterDisplayName`.

Desired state after completing migration:

```json
{
  "_id": "booking-1001",
  "tenantId": "rental-a",
  "renterDisplayName": "Nguyen Van A",
  "status": "CONFIRMED",
  "revision": 23
}
```

This is not a simple rename when multiple app versions run concurrently. An old pod may keep writing `customerName`; a new API may read `renterDisplayName`; and a backfill may run alongside both.

### 2.1. Dangerous Rollout

```text
Deploy v2 reading only renterDisplayName
-> reads old documents, finds no name
-> API returns null or errors

Rename the field across all documents immediately
-> running v1 apps cannot find customerName
-> errors or writes back stale data
```

### 2.2. Safe Approach

1. Analyze all writers, readers, and data scope.
2. Expand readers and writers to understand **both fields**.
3. Explicitly designate which field is canonical in each phase.
4. Backfill old documents with concurrency guards.
5. Shift traffic/reads to the new field once exit criteria pass.
6. Stop writes to the old field.
7. Delete the old field/index only after compatibility and rollback windows expire.

---

## 3. Defining the Three Phases

**Expand:** Add new structures/capabilities while continuing to serve legacy code and data.

**Migrate/Transition:** Backfill, dual-read/dual-write where needed, transfer ownership, and monitor compatibility health.

**Contract:** Remove old fields, indexes, endpoints, or behaviors once no dependencies remain.

```mermaid
flowchart LR
    A[Old schema and old apps] --> B[EXPAND: add new fields and compatible code]
    B --> C[MIGRATE: backfill, dual-write, observe]
    C --> D[SWITCH: new field is authoritative]
    D --> E[CONTRACT: retire old field and code]
    E --> F[New schema only]
```

### 3.1. Expand Before Deploying Dependent Code

If new code depends on a new index or table, create and verify it **before** enabling features that use it. If new code must run while an index is still building, establish fallbacks and performance budgets.

### 3.2. Contract Is the Final Step, Usually a Separate Release

Removing old structures early destroys rollback paths. Many teams isolate contraction into a subsequent release or change window after all old versions have stopped.

### 3.3. Migrate Is Not Necessarily a Single Job

A migration may span initial scans, CDC catch-up, canaries, dual-writes, verification, cutover, and cleanup; each step needs its own checkpoints and completion criteria.

---

## 4. Backward and Forward Compatibility

**Backward compatibility** in design typically means **new readers can understand data written by old writers**, within a defined scope.

**Forward compatibility** typically means **old readers can still process data created by new writers**, at least by ignoring unknown parts without corrupting business behavior.

### 4.1. Parsing Without Crashing Is Not Full Compatibility

App v1 may ignore a new field when reading, yet if it calls `replaceOne()` to write the whole document back, the new field gets wiped out. That is **write-preservation incompatibility**, even though deserialization succeeded.

### 4.2. Compatibility Dimensions

| Dimension | Question |
| --- | --- |
| Structural | Do new fields break old parsers? |
| Type | If `int` becomes `string`, can it still be read? |
| Semantic | Does `status=PAID` retain the exact same meaning? |
| Write-preservation | Do old writers preserve fields they do not understand? |
| Query | Do indexes, sorts, filters, and partition keys remain valid? |
| Contract | Do API/event schemas accept both shapes? |
| Security | Are ACLs and tenant scopes preserved? |
| Performance | Do dual-writes/backfills breach SLOs? |

---

## 5. Reader–Writer–Data-Version Matrix

Let:

- `R1`: v1 reader, understands only `customerName`.
- `R2`: bridge reader, understands both `customerName` and `renterDisplayName`.
- `R3`: final reader, understands only `renterDisplayName`.
- `W1`: v1 writer, writes only `customerName`.
- `W2`: bridge writer, keeps both fields synchronized.
- `W3`: final writer, writes only `renterDisplayName`.
- `D1`: document with only the old field.
- `D2`: document with both fields.
- `D3`: document with only the new field.

| Reader | D1 | D2 | D3 |
| --- | --- | --- | --- |
| R1 | Readable | Reads old field if still accurate | Unreadable |
| R2 | Readable | Reads per priority/consistency rules | Readable |
| R3 | Unreadable without fallback | Reads new field | Readable |

### 5.1. This Matrix Is Incomplete Without Writer Behavior

If `W1` updates `D2` and drops the new field, the data regresses to `D1`. If `W2` does not know which field is authoritative, the two values can diverge. A **writer behavior** matrix is also required.

### 5.2. Goal of the Rollout

In any given phase, permit only compatible combinations. Never deploy `R3` to production while `D1` still exists on read paths `R3` must serve.

---

## 6. Data Contracts Must Be Written Explicitly

Before changing a field, define:

```yaml
entity: Booking
fieldOld: customerName
fieldNew: renterDisplayName
semantics: "Renter display name at booking time"
canonicalDuringTransition: customerName
canonicalAfterCutover: renterDisplayName
nullable: false_for_confirmed_booking
normalization: trim_preserve_unicode
tenantScope: tenantId
retention: business_policy
migrationOwner: booking-platform
```

This is an **illustrative design artifact**, not an engine configuration file.

### 6.1. A Field Name Is Not the Entire Contract

Document how values are normalized, nullability rules, authorized writers, PII status, date/currency formats, and whether the field participates in indexes, shard keys, or authorization.

### 6.2. Do Not Silently Alter Semantics

If `customerName` holds the user's current profile name whereas `renterDisplayName` is a snapshot at booking time, copying old to new directly may violate semantics. Migrations need approved transformation rules.

---

## 7. Classifying Changes by Breaking Risk

| Change | Risk | Typical Strategy |
| --- | --- | --- |
| Add optional field | Low–Medium | Readers tolerate missing, add writer |
| Add required field | Medium–High | Add as optional, backfill, enforce later |
| Rename field | High under rolling deploy | Dual-read/write, backfill, contract |
| Change data type | High | New typed field, transform/verify |
| Change enum semantics | High | Reader fallback, gated emission |
| Split large document | High | Read bridge and new lookup path |
| Embed → reference | High | Dual model/read projection |
| Change partition/shard key | Very high | New table/collection, backfill/cutover |
| Change secondary index | Medium | Build first, switch queries, drop later |
| Change TTL/retention | High data risk | Explicit expiry/deletion policy |
| Change event schema | High due to async consumers | Producer–consumer compatibility window |
| Remove legacy field | High if old consumers remain | Contract after telemetry confirmation |

### 7.1. "Schema-Less" Does Not Mean "No Schema"

NoSQL may accept documents of varying shapes, yet Java apps, indexes, validators, stream schemas, and queries still depend on a **data contract**. Omitting schema declarations only delays failures until runtime.

---

# Part I — Designing Multi-Version Rollouts

## 8. A Realistic Rolling Deployment

Suppose 30 Booking API pods roll out gradually:

```text
00:00  30 pods v1
00:05  25 pods v1 + 5 pods v2
00:10  15 pods v1 + 15 pods v2
00:15   5 pods v1 + 25 pods v2
00:20  30 pods v2
```

During the 15-minute overlap, `v1` and `v2` read and write the exact same documents concurrently.

### 8.1. Look Beyond API Pods to Workers and Integrations

Besides API pods, account for:

- Schedulers and batch jobs.
- CDC/outbox consumers.
- Kafka consumers replaying older events.
- Cron jobs in other regions.
- CLI/admin scripts.
- Offline mobile clients calling older APIs.
- ETL/reporting/indexing pipelines.
- Lagging replicas and read models.
- Outdated disaster-recovery deployments.

Miscounting writers and readers invalidates contraction criteria.

### 8.2. Defining "Old Version Gone"

It is not merely Kubernetes reporting 100% new pods. Account for active sessions, queued tasks, cron jobs, client versions, delayed events, retries, and rollback binaries still in rotation.

---

## 9. Choosing When the New Field Becomes Canonical

A clear phased progression:

```text
Phase E0: old field canonical, old apps active
Phase E1: bridge code reads both, writes both; old canonical
Phase M1: backfill new field from canonical old field
Phase M2: old writers drained, verify equality and coverage
Phase S1: new field canonical; bridge readers still understand old
Phase S2: emit new-only writes after no old readers/writers
Phase C1: delete old field/index; remove bridge code later
```

### 9.1. Never Let Both Fields Be Independent Sources of Truth

If API A edits `customerName` and API B edits `renterDisplayName`, merging by "whichever is non-null" does not resolve conflicts. Each phase must have **one authority** and rules updating both representations together.

### 9.2. Use a Migration Epoch

When shifting authority from old to new, store the migration phase, feature flag, or versioned release decision in a coordination plane. A slow worker must never flip authority backward.

### 9.3. Phases May Span Days or Weeks

With mobile/offline clients or rare batch jobs, plan explicit compatibility retention windows rather than contracting right after the server rollout finishes.

---

## 10. Phase 0: Inventory All Consumers

Before changing code:

1. Find everywhere `customerName` is read across APIs, workers, and reports.
2. Find everywhere it is written.
3. Audit whole-document replacements vs. field-level updates.
4. Inspect indexes, sorts, filters, validators, exports, and backup schemas.
5. Check stream/event transforms and search mappings.
6. Check mobile clients and external integrations.
7. Measure data age, document counts, and null/missing rates.
8. Define the release rollback horizon.
9. Measure baseline SLOs and backfill headroom.
10. Assign an owner and dashboard for the migration.

### 10.1. Read-Only Consumers Are Easy to Miss

A quarterly export job may still depend on the old field even when the last 30 days of runtime logs show zero reads. Contracts require code and dependency inventories, not short-term runtime observation alone.

---

## 11. Expand Phase: Deploy Compatible Readers First

New readers should handle both old and new shapes during transition:

```text
Document D1: {customerName: "A"}
Document D2: {customerName: "A", renterDisplayName: "A"}
Document D3: {renterDisplayName: "A"}
```

### 11.1. Which Field Takes Precedence?

While the **old field remains canonical**, readers must prefer the old field when both exist; reading the new field first risks returning a stale value after `W1` updated `customerName` without touching `renterDisplayName`.

A phase-aware rule:

```text
OLD_CANONICAL:
  read customerName if present
  otherwise read renterDisplayName if valid

NEW_CANONICAL:
  read renterDisplayName if present
  otherwise use documented legacy fallback
```

### 11.2. Never Fall Back Silently When Two Fields Disagree Without Measuring

When both exist with differing values, emit a mismatch metric and sample trace. If the app quietly picks one with `??` and hides divergence, migration may look complete "on paper" while serving corrupt data.

---

## 12. Expand Phase: Compatible Writers and Field Preservation

New writers can update both fields together:

```javascript
db.bookings.updateOne(
  { _id: "booking-1001", tenantId: "rental-a" },
  {
    $set: {
      customerName: "Nguyen Van B",
      renterDisplayName: "Nguyen Van B"
    },
    $inc: { revision: 1 }
  }
);
```

This `mongosh` example assumes identity/tenant verification and application-level revision control.

### 12.1. A Single-Document Update Beats Two Network Calls

In MongoDB, a single-document update is atomic at document scope. Updating both fields in one statement avoids partial updates where one field succeeds and the other fails.

### 12.2. Atomic Single Writes Do Not Always Span Two Stores

If the new field lives in a separate table or index, dual-writing across two requests can partially succeed. Use outbox/CDC/reconciliation or engine-supported transactions within documented limits.

### 12.3. Old Writers Can Break Dual-Writes

If `W1` still updates `customerName` while `W2` syncs both, `renterDisplayName` goes stale. Keep the old field canonical—or drain old write paths—before switching read priority.

---

## 13. Whole-Document Replacement Is a Major Trap

Legacy writer:

```javascript
db.bookings.replaceOne(
  { _id: "booking-1001" },
  {
    _id: "booking-1001",
    tenantId: "rental-a",
    customerName: "Nguyen Van C",
    status: "CONFIRMED"
  }
);
```

If the document previously held `renterDisplayName`, `replaceOne` wipes out the new field.

### 13.1. Solutions

- Prefer field-level updates.
- Ensure old writers cannot replace newer documents.
- Roll out bridge code before enabling new fields.
- Where replacement is unavoidable, preserve unknown fields per contract or guard with optimistic concurrency.
- Monitor the count of documents "regressing" to the old schema.

### 13.2. `save()` Is Not Automatically Safe

An ORM/ODM re-serializing an entire entity may issue full-document replacements depending on library behavior. Inspect actual generated queries and serialization semantics rather than guessing from method names.

### 13.3. Unknown Fields and Security

Preserving unknown fields in storage does not mean letting clients submit arbitrary fields over HTTP. APIs must enforce allowlists and authorization; repository-level unknown-field preservation is distinct from HTTP mass assignment.

---

## 14. Feature Flags Decouple Deployment from Authority Transfer

Never tie all migration behavior to a single boolean `newSchema=true`.

A better flag structure:

```yaml
bookingName:
  readerMode: old_preferred
  writerMode: dual_write
  backfillEnabled: true
  mismatchSamplingRate: 0.01
  contractEligible: false
```

This is a **conceptual model**, not a framework-specific config file.

### 14.1. Independent Dimensions

- `readOld/ReadNew`.
- `writeOld/WriteNew`.
- `backfill`.
- `shadowCompare`.
- `canaryPercent`.
- `contract`.
- `fallback`.
- `newIndexQueryRouting`.

### 14.2. Prevent Impossible State Combinations

For instance, `reader=new_only`, `writer=old_only`, `backfill=off` makes newly written data unreadable. Add state-machine validation permitting only valid transitions and combinations.

### 14.3. Every Flag Needs an Owner and Retirement Date

Leaving dual-write code around indefinitely adds cost, split-brain risk between fields, and future tech debt. Retiring flags is part of the contract phase.

---

## 15. Compatibility Windows Must Account for Delayed Messages

A CDC consumer might pause for 3 days; a queue retains messages for 7 days; mobile clients stay offline for 30 days. Contracting after 1 hour lets returning workers/clients:

- Fail to parse new event schemas.
- Write `customerName` after that field was retired.
- Overwrite newer state from stale snapshots.
- Drop new fields on updates.
- Trigger duplicate external side effects on retry.

### 15.1. Size the Window from Operational Data

Rule of thumb:

```text
Compatibility window >=
  rollout duration
  + max expected message/worker lag
  + supported rollback window
  + mobile/client compatibility policy
```

This is a **planning heuristic**, not a universal formula.

### 15.2. Public APIs May Need Explicit Versioning

If old mobile clients cannot be forced to upgrade, keep a `v1` adapter at the API boundary translating into the new internal canonical model—rather than freezing internal database schemas forever for one legacy endpoint.

---

## 16. Deploy Bridge Code Before Changing Write Patterns

A typical safe sequence:

```text
Release A:
  readers understand old/new
  writers preserve new fields
  no new-only data emitted yet

Release B:
  dual-write introduced
  old field still canonical

Backfill:
  populate new fields in bounded batches

Release C:
  switch read preference and authority

Release D:
  new-only writes and later contract
```

### 16.1. Why Are Bridge Releases Critical?

If `W2` emits new-only values before all `R1` readers are replaced, `R1` breaks. If a field is renamed in the DB before bridge readers deploy, both live APIs and workers fail.

### 16.2. Order Varies by Risk

Some changes require tolerant readers first, others require indexes first, and others require snapshot/CDC setup first. The universal rule is **never emit data outside what current active consumers understand**.

---

# Part II — Backfill and Data Transformation

## 17. What Is Backfill?

**Backfill** reads existing records in the old schema and populates the new value/representation.

Example:

```text
D1: {customerName:"A"}
       |
       v
Backfill
       |
       v
D2: {customerName:"A", renterDisplayName:"A"}
```

### 17.1. Practical Challenges

- Datasets can reach hundreds of millions of records.
- Writers continue mutating records during scans.
- Skewed distributions with massive tenants.
- Nulls, empty values, duplicates, and invalid field types.
- Retries or worker restarts reprocess records.
- New indexes may still be building.
- Heavy scan queries can spike user p99.
- Privacy deletes/TTLs expire records mid-migration.

### 17.2. Never Run a Cluster-Wide `updateMany` During Peak Hours

A massive bulk update triggers write amplification, replication/CDC storms, cache invalidations, and index maintenance spikes. Use bounded batches, rate limits, checkpoints, and pause controls.

---

## 18. Two Backfill Approaches: In-Place and Side-by-Side

**In-place:**

```text
Collection bookings:
  add renterDisplayName to existing documents
```

Pros: single data store, no cross-table joins. Risks: write amplification, contention, and harder rollback after overwrites.

**Side-by-side:**

```text
bookings_v1 -> bookings_v2
```

Pros: build new schemas, indexes, and shard keys independently and test in parallel. Risks: dual storage, CDC catch-up, cutover/routing complexity, and multiple consistency states.

### 18.1. Choose by Change Type

- Adding an optional field: often works in-place.
- Changing partition keys or collection semantics: often requires a new collection/table.
- Breaking search mapping changes: typically blue/green indexes.
- Splitting aggregates: often needs a new read model fed by outbox/CDC.

---

## 19. Backfills Must Be Idempotent

A sound migration supports safe re-runs:

```text
process booking-42
worker crash
process booking-42 again
```

The final state remains valid.

### 19.1. Example Guard When the New Field Does Not Exist Yet

```javascript
db.bookings.updateOne(
  {
    _id: "booking-1001",
    tenantId: "rental-a",
    revision: 17,
    renterDisplayName: { $exists: false }
  },
  {
    $set: { renterDisplayName: "Nguyen Van A" },
    $inc: { revision: 1 }
  }
);
```

This assumes the worker read the document at `revision=17` and all competing writers **also increment `revision` per protocol**. If a writer bypasses `revision`, this pseudo-CAS **cannot prevent stale overwrites**.

### 19.2. Check Update Outcomes

If `matchedCount=0`, do not force a blind update. The record may have been modified by a user, deleted, or processed by another worker. Reread or requeue per policy.

### 19.3. Backfills Must Never Trigger Business Side Effects

Migrating a display-name field must not send booking confirmation emails or call payment APIs. If an event pipeline triggers on every document update, classify migration-origin writes and shield downstream consumers.

---

## 20. Race Between Backfill and Live Writes

Scenario:

```text
T1 Backfill reads customerName="A", revision=17.
T2 User changes customerName="B", revision=18.
T3 Backfill writes renterDisplayName="A".
T4 New reader prefers renterDisplayName -> returns stale "A".
```

### 20.1. Why Is This Dangerous?

A naive copy job writes a stale value onto a freshly updated record. Across many tenants and concurrent writers, races are rare enough to pass quick tests yet frequent enough to corrupt production data.

### 20.2. Prevention

- Conditional updates keyed by version/revision/source snapshot.
- When both fields live in one document, use atomic conditional single-doc updates.
- CDC correction after snapshot.
- Clear authority rules while `W1` still runs.
- Reconciliation checking equality and recency.

### 20.3. Never Trust Client Read-Then-Write Without CAS

Two separate requests create a race window. Calling `find()` followed by `updateOne({_id})` does not prevent another writer from modifying the document in between.

---

## 21. Snapshot + CDC When Creating a New Collection/Table

When moving from `bookings_v1` to `bookings_v2`, scanning the source during T0–T1 misses updates made mid-scan.

A workflow:

```mermaid
sequenceDiagram
    participant Source
    participant ChangeLog
    participant Backfill
    participant Target
    Source->>ChangeLog: Begin capturing durable changes
    Source->>Backfill: Consistent snapshot / bounded scan
    Backfill->>Target: Upsert snapshot records
    Source->>ChangeLog: New writes continue
    ChangeLog->>Target: Replay and catch up updates
    Target-->>Backfill: Verified watermark and coverage
    Backfill->>Backfill: Allow planned cutover
```

### 21.1. Capture Must Not Leave a Transition Gap

Subscribing to changes **after** scanning loses updates occurring during the scan window. Use engine-provided snapshot+log protocols or verified source-revision/CDC handoffs.

### 21.2. Stale Snapshots Can Arrive After Newer Events

The target must tolerate out-of-order arrival: a CDC upsert at revision 40 must not be overwritten by a snapshot record at revision 39.

### 21.3. Watermark Means More Than "Empty Queue"

Zero queue lag does not prove in-flight mutations are visible or searchable on the sink. Track applied and visible watermarks per contract.

---

## 22. Version Guards for Derived Data

Suppose:

```text
snapshot -> booking-42 rev=100
CDC      -> booking-42 rev=102
replay   -> booking-42 rev=101
```

The sink must let `rev=102` win and reject the subsequent `rev=101`.

### 22.1. Ordering Must Be Established at the Authority

If `revision` is incremented independently by multiple services or derived from `System.currentTimeMillis()`, values can collide or regress. Use commit positions or authoritative monotonic revisions.

### 22.2. Check Atomically at the Sink

A worker reading the target revision first and then writing races with other workers. Enforce the guard via conditional writes/CAS or serialized per-key processing.

### 22.3. Delete Markers Also Carry Versions

If source deletes `booking-42` at rev=103, a snapshot row at rev=100 must not resurrect it afterward. Retain tombstones/high-watermarks longer than the replay retention window.

---

## 23. Stable Pagination and Checkpoints

Large backfills must support pausing and restarting:

```json
{
  "jobId": "booking-name-migration-v2",
  "segment": "tenant-a/partition-003",
  "cursor": "booking-01000031",
  "snapshotRevision": "source-checkpoint-abc",
  "processed": 1200000,
  "status": "RUNNING"
}
```

Values are illustrative.

### 23.1. Keyset/Range Scans Over Deep Offsets

When records are inserted and deleted continuously, `skip(1000000)` or `OFFSET` wastes I/O and drifts. Prefer key/range pagination and engine-supported snapshot cursors.

### 23.2. Checkpoint After Durable Apply

```text
Read batch
  -> transform
  -> durable target write (idempotent)
  -> confirm
  -> advance checkpoint
```

Checkpointing before the target write risks permanently skipping a batch on crash.

### 23.3. Checkpoints Alone Do Not Prove Completion

Records created after the cursor passed may have been missed. Require CDC catch-up, coverage verification, reconciliation, and explicit completion criteria.

---

## 24. Partitioning Jobs by Shard/Tenant to Avoid Hotspots

One worker reading 1 million documents from a huge tenant can saturate a single shard.

Split work by:

```text
tenant-a / date 2026-01
tenant-a / date 2026-02
tenant-b / date 2026-01
...
```

### 24.1. Multi-Dimensional Limits

- Cluster-wide `maxConcurrentJobs`.
- Per-source-shard read budgets.
- Per-target-shard write budgets.
- Bytes/s and items/s caps.
- CPU/IOPS headroom.
- Per-tenant fairness.
- Retry budgets under throttling.
- Memory/page-size caps.
- Maintenance windows.

### 24.2. When SLOs Breach Thresholds

Pause optional backfills with resumable state and monitor workloads. For migrations facing strict retention deadlines, escalate rather than pausing indefinitely.

---

## 25. Dual-Write Across Two NoSQL Systems

Suppose an app writes to MongoDB and a DynamoDB read table:

```text
Booking API
  |
  +--> MongoDB canonical
  |
  +--> DynamoDB materialized view
```

With two independent calls:

```text
MongoDB success
DynamoDB timeout / failed
```

Code cannot conclude both succeeded.

### 25.1. Transactional Outbox as an Option

```text
MongoDB transaction / durable change:
  booking updated + outbox event
                 |
                 v
CDC/relay
                 |
                 v
DynamoDB conditional idempotent upsert
```

Condition: the outbox entry and authoritative mutation commit inside a shared transactional scope; the relay supports retries and idempotency.

### 25.2. Do Not Promise Cross-Boundary Exactly-Once

An event may be delivered multiple times. Design at-least-once delivery with idempotent sinks, version guards, and reconciliation—knowing exactly which provider APIs support conditions.

### 25.3. Separate Failure Modes

- Source write did not commit.
- Source committed, response timed out.
- Event not yet published.
- Event published, sink timed out.
- Sink applied, ACK failed.
- Read model applied, not yet visible due to refresh/replication.

Each mode needs distinct recovery and observability.

---

## 26. Reconciliation: Compare Data Instead of Trusting "Job Done"

A dashboard should track:

```text
documentsMissingNewField
documentsWithMismatch
documentsOnOldShape
oldWriterRequestsPerMinute
newWriterRequestsPerMinute
backfillLag
CDCReplayLag
targetAppliedWatermark
targetVisibleWatermark
```

### 26.1. Coverage Differs from Correctness

`99.99%` of documents containing the new field does not prove accuracy; 1 million records could still hold **stale values**. Verify equality/transform invariants and revisions via samples or partition batches.

### 26.2. Avoid Continuous Full-Database Scans

Running `countDocuments({renterDisplayName:{$exists:false}})` or whole-collection aggregations repeatedly is expensive. Use targeted indexes, sampled scans, snapshot metrics, and batched reconciliation.

### 26.3. Zero Missing Must Hold Over Time

A single `missing=0` check means little if `W1` keeps inserting old-only documents afterward. Require **zero across multiple windows with old writers drained** before contracting.

---

# Part III — Compatibility in Java and APIs

## 27. Java 17: Readers Handling Both Old and New Data

The Java snippet below uses `Map<String,Object>` to illustrate core logic without driver coupling, representing a driver-decoded document.

```java
import java.util.Map;
import java.util.Objects;

public final class BookingNameCompatibility {

    public enum Authority {
        OLD_FIELD,
        NEW_FIELD
    }

    public record BookingView(
        String id,
        String renterName
    ) {}

    public static BookingView read(
            Map<String, Object> doc,
            Authority authority) {
        Objects.requireNonNull(doc);
        Objects.requireNonNull(authority);

        String oldValue = validName(doc.get("customerName"));
        String newValue = validName(doc.get("renterDisplayName"));

        String selected = switch (authority) {
            case OLD_FIELD ->
                oldValue != null ? oldValue : newValue;
            case NEW_FIELD ->
                newValue != null ? newValue : oldValue;
        };

        if (selected == null) {
            throw new IllegalArgumentException(
                "Booking has no valid renter name"
            );
        }

        return new BookingView(
            String.valueOf(doc.get("_id")),
            selected
        );
    }

    private static String validName(Object value) {
        if (!(value instanceof String text)) {
            return null;
        }
        String trimmed = text.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
```

### 27.1. Goals

- Never crash simply because a transitional field is missing.
- Never turn `String.valueOf(null)` into the business string `"null"`.
- Field precedence follows explicit authority.
- Unit-testable across D1/D2/D3 and invalid inputs.

### 27.2. What This Example Leaves Unsolved

- Does not compare `customerName != renterDisplayName` to emit mismatch metrics.
- Omits tenant/authorization checks.
- Does not resolve which value is right if both diverge.
- Does not prove absence of concurrent modifications.
- Does not invent default names changing business meaning when null.

---

## 28. Java 17: Constructing Transitional Writes

Example constructing fields for a **field-level update**:

```java
import java.util.Map;

public final class BookingNameWriter {
    public static Map<String, Object> dualWriteFields(
            String renterName) {
        if (renterName == null || renterName.isBlank()) {
            throw new IllegalArgumentException(
                "Name must be nonblank"
            );
        }

        String normalized = renterName.trim();

        return Map.of(
            "customerName", normalized,
            "renterDisplayName", normalized
        );
    }
}
```

These fields can be passed into a driver's atomic document update.

### 28.1. Never Pass This Map Into a Blind `replaceWholeDocument()`

This is only the subset of fields to update. Other fields like `tenantId`, `status`, and `revision` must be preserved by the update protocol—never wiped by full replacement.

### 28.2. Field Synchronization May Require Conditions

If a writer updates based on an older revision, use optimistic concurrency/CAS so it does not overwrite a newer mutation from another writer.

---

## 29. Java: Tolerant Reader Does Not Mean Permissive Writer

Recommendation:

- **Reader:** accepts legacy fields/values within the compatibility window with explicit fallback.
- **Writer:** accepts only fields permitted by the API contract and writes representations per the managed phase.

### 29.1. Mass Assignment Risk

Never deserialize raw HTTP JSON straight into MongoDB. A client might inject `tenantId`, `isAdmin`, `priceOverride`, or future fields; blindly accepting unknown fields opens logic and authorization vulnerabilities.

### 29.2. Domain DTOs vs. Storage DTOs

Separate layers:

```text
HTTP BookingRequest DTO
      |
      v
Validated domain command
      |
      v
Domain Booking model
      |
      v
Storage compatibility adapter
      |
      v
MongoDB document
```

The adapter encapsulates dual-write/fallback without leaking `customerName` and `renterDisplayName` across all business logic.

---

## 30. Changing Data Types: Monetary Example

Old schema:

```json
{"totalPrice": "199.99"}
```

New schema:

```json
{
  "totalMinorUnits": 19999,
  "currency": "USD"
}
```

This is not a mere rename.

### 30.1. Mandatory Questions

- Which currency was `totalPrice` always denominated in?
- Could strings like `"199.99"` use locale-specific separators?
- What rounding rules apply to fractional amounts?
- Do currencies have differing minor-unit scales?
- Did legacy data store discounts/taxes at historical rates?
- Which writer holds authority for totals?
- What are audit/ledger/legal retention rules?

### 30.2. Use Exact Decimal Arithmetic, Never Blind Floating Point

Use `BigDecimal` and explicit currency scales per contract, then validate round-trips. Never multiply `double × 100` and cast arbitrarily for financial data.

### 30.3. Add a New Field Rather Than Mutating Type In-Place

If v1 still parses `totalPrice` as a `String`, changing the same field to a number breaks v1. Maintain both representations cleanly until zero old readers remain.

---

## 31. Enums and Business States

For instance, v1 understands:

```text
PENDING, CONFIRMED, CANCELLED
```

v2 adds:

```text
PAYMENT_REVIEW_REQUIRED
```

An `Enum.valueOf()` in v1 throws an exception on the new value.

### 31.1. Prepare Before Producers Emit the New Enum

- Reader v1.5 has safe mapping/fallback for unknown values.
- Producers emit the new enum only once all required consumers understand it.
- Fallback behavior for unknowns must fail safe—never defaulting to `CONFIRMED`.
- Metrics catch unknown enums and contract violations.

### 31.2. Never Map `UNKNOWN` to a Booking-Confirming State

Safe fallbacks may flag "requires review" or read-only mode; never let unrecognized values bypass payment or authorization state machines.

---

## 32. Optional, Absent, and Null Are Not Identical

In a document store, these states differ:

```json
{}
```

```json
{"renterDisplayName": null}
```

```json
{"renterDisplayName": ""}
```

```json
{"renterDisplayName": "A"}
```

### 32.1. Define Contracts for Each Form

- **Absent:** unbackfilled legacy document or genuinely inapplicable field?
- **Null:** intentionally empty or unknown to writer?
- **Empty string:** invalid or permitted?
- **Nonempty:** valid under normalization rules?

### 32.2. Required Field Enforcement Comes Last

Enabling a validator requiring the new field too early rejects `W1` traffic and causes outages. Relax validators to accept both shapes first, then tighten only after old writers drain.

---

## 33. Event Schemas and Asynchronous Consumers

NoSQL migrations frequently affect event payloads:

```json
{
  "eventType": "BookingUpdated",
  "schemaVersion": 2,
  "bookingId": "booking-1001",
  "renterDisplayName": "A"
}
```

A v1 consumer expecting `customerName` may fail parsing or drop critical data.

### 33.1. Decouple Storage Schemas from Event Schemas

Never dump raw MongoDB documents directly onto event buses assuming all services deploy in lockstep. Use versioned event contracts with compatibility policies.

### 33.2. Expand Event Producers

During transition, producers may emit both fields or dual event versions where schema registries/contracts support it. Never emit two independent business events if consumers might execute side effects twice.

### 33.3. Outbox and Replay

Old events may be replayed months later. New consumers should understand historical event schemas or run versioned upcasters with explicit tests and retention policies.

---

## 34. Event Upcasting and Semantic Drift

An **upcaster** converts legacy event payloads into the new domain model at read time:

```text
BookingUpdated v1
    {customerName}
          |
       upcaster
          |
          v
BookingUpdated v2 canonical view
    {renterDisplayName}
```

### 34.1. When to Use?

- Historical events cannot be rewritten.
- New consumers expect a unified domain model.
- Schema changes remain semantically compatible.

### 34.2. Never Upcast by Inventing Data

If old events omit currency, never default everything to `"USD"` in a multi-currency domain. Enrich from an authoritative store or mark unknown/invalid.

### 34.3. Event Schema Version Is Not Record Revision

`schemaVersion=2` describes payload format. `aggregateRevision=81` tracks entity state ordering. Never conflate them.

---

## 35. Mobile Clients, Offline Writes, and API Compatibility

A mobile app might submit a command after 30 days offline:

```json
{
  "bookingId": "booking-1001",
  "customerName": "A",
  "clientSchemaVersion": 1
}
```

### 35.1. You Need Not Keep Legacy DB Fields Forever

Server APIs can continue accepting v1 requests and translating them into the new canonical model—distinct from keeping every collection and index on the old schema.

### 35.2. Offline Conflict Policies

If an offline mobile client submits a stale booking update, the server must validate revisions, authorization, and business state—never letting stale clients overwrite newer bookings simply because the payload parsed.

### 35.3. API Deprecation

Set sunset dates, monitor usage per version/consumer, notify users, and enforce rejection policies by sensitivity. Un-upgradable clients need a managed boundary adapter.

---

# Part IV — Engine-Specific Practices

## 36. MongoDB: Adding Fields Without Rewriting Every Document Immediately

Document databases allow documents in the same collection to have varying shapes unless validators, indexes, or apps forbid it.

### 36.1. Expand Phase

- Update readers to handle both `customerName` and `renterDisplayName`.
- Update writers to write both fields during the bridge stage.
- Add validators/indexes only after verifying compatibility.
- Never run bulk `$rename` while `W1` still reads/writes the old field.

### 36.2. Migrate Phase

- Run batch scans and guarded updates.
- Monitor versions, retries, and replica pressure.
- Never run competing ad-hoc scripts without clear ownership.
- Reconcile mismatches and backfill coverage.
- Wait for old writers and CDC lag to drop to safe levels.

### 36.3. Contract Phase

- Stop/block old write paths.
- Confirm no readers rely on the old field.
- Remove the old field in batches if required.
- Drop old indexes after query plans switch.
- Tighten schema validation once all writers conform.

---

## 37. MongoDB: Conditional Backfill

Illustrative `mongosh` example for one document, not a recommendation to run bulk updates directly on production:

```javascript
const doc = db.bookings.findOne(
  { _id: "booking-1001", tenantId: "rental-a" },
  { customerName: 1, renterDisplayName: 1, revision: 1 }
);

if (
  doc &&
  typeof doc.customerName === "string" &&
  doc.renterDisplayName === undefined &&
  typeof doc.revision === "number"
) {
  const result = db.bookings.updateOne(
    {
      _id: doc._id,
      tenantId: "rental-a",
      revision: doc.revision,
      renterDisplayName: { $exists: false }
    },
    {
      $set: {
        renterDisplayName: doc.customerName
      },
      $inc: { revision: 1 }
    }
  );

  printjson({
    matched: result.matchedCount,
    modified: result.modifiedCount
  });
}
```

### 37.1. Critical Precondition

**Every writer** must honor `revision`/CAS. If any writer updates `customerName` without incrementing `revision`, migration can copy stale data even when the filter matches.

### 37.2. Backfill Updates Emit CDC Events

Adding a new field appears in change streams and triggers downstream consumers. Consumers must recognize migration-origin events if side effects are prohibited, without skipping genuine data updates.

### 37.3. Bulk Batching

In production, shard by `_id` range or tenant partition, use bounded `bulkWrite`s, cursors, exponential backoff retries, durable checkpoints, and rate budgets. Never load whole collections into memory.

---

## 38. MongoDB: Schema Validators and Deployment Order

MongoDB supports collection validation, though validation levels and actions depend on version and configuration.

A JSON Schema validator can allow **at least one of the two shapes** during the bridge phase before tightening to require `renterDisplayName`.

### 38.1. What to Avoid

```text
Step 1: validator requires renterDisplayName
Step 2: deploy bridge writer next hour
```

`W1` continues writing documents missing the new field in the meantime and suffers validation rejections.

### 38.2. Proper Phase Order

- Expand validator to accept old or new shapes.
- Backfill.
- Stop old writes.
- Verify all required records contain the new field.
- Contract validator to new-only.

### 38.3. Validators Do Not Enforce Full Business Rules

Matching field types does not verify tenant authorization, currency scales, or booking interval invariants. Domain validation remains mandatory.

---

## 39. MongoDB: Swapping Indexes Without Breaking Old Queries

Suppose v1 filter:

```javascript
db.bookings.find({
  tenantId: "rental-a",
  customerName: "Nguyen Van A"
});
```

v2 filter:

```javascript
db.bookings.find({
  tenantId: "rental-a",
  renterDisplayName: "Nguyen Van A"
});
```

A safe plan:

1. Observe v1 query patterns and existing index usage.
2. Create the v2 index with matching prefix (e.g., `{tenantId:1, renterDisplayName:1}`).
3. Wait for index build completion; inspect explain plans and `executionStats`.
4. Canary traffic onto the v2 query.
5. Verify backfill completeness and identical valid result sets.
6. Switch all readers to v2.
7. Wait out old queries and the rollback horizon.
8. Drop the v1 index once zero dependencies are confirmed.

### 39.1. New Indexes Are Not Free

Building and maintaining indexes consumes disk, CPU, and write throughput—especially while migration updates millions of documents.

### 39.2. Unique Indexes

Building a new unique index can fail if existing data has duplicates or differing `null/missing` semantics. Verify uniqueness rules, partial indexes, and deduplication before enforcing.

---

## 40. MongoDB: Changing Shard Keys Is More Than a Rename

If `tenantId` is the shard key and you want `(tenantId, customerId)`, renaming a document field does not move chunks across shards.

### 40.1. Risks

- Client query routing changes.
- Hot partitions and scatter-gather fan-out.
- Shard-key uniqueness constraints.
- Migration streaming and disk overhead.
- Zones and data-residency rules.
- Transactions and cutover during live writes.
- Rollback topology and time windows.

### 40.2. Thought Process

Use version-appropriate native resharding features or build a new collection with a CDC/cutover plan. Never write ad-hoc scripts to move raw chunks and delete sources manually.

### 40.3. Wait for Routing Stability Before Contracting

Verify new query shapes target the right shards, replicas are healthy, and per-shard load is balanced before removing old routes or indexes.

---

## 41. Cassandra: Adding Columns Does Not Backfill Old Rows

In Cassandra CQL, a regular column can be added via `ALTER TABLE` within version/schema rules.

Example assuming keyspace/table already exist:

```sql
ALTER TABLE rental.bookings_by_customer
ADD renter_display_name text;
```

### 41.1. Legacy Data

Existing rows do not receive meaningful values for the new column automatically. Readers must tolerate missing/null values; if the field is business-required, run a backfill via proper access paths.

### 41.2. Watch Schema Agreement

Cluster nodes must reach schema agreement. Never let applications query or write the new column before schema changes propagate across all reachable nodes.

### 41.3. Never Assume Cassandra Renames Arbitrary Columns

Primary key, partition key, and clustering layouts carry strict constraints; many evolutions require a **new table + dual-read/write + backfill** instead of in-place renames.

### 41.4. Avoid `ALLOW FILTERING` as a Shortcut

If new queries do not match partition/clustering keys, adding `ALLOW FILTERING` fails to fix data modeling or performance. Create query-driven read tables when needed.

---

## 42. Cassandra: Migrating from Old Table to New Table

Example:

```text
bookings_by_customer_v1
PK=(tenant_id, customer_id)
CK=booking_time, booking_id

bookings_by_customer_v2
PK=(tenant_id, yyyy_mm, customer_id)
CK=booking_time, booking_id
```

When the key layout changes:

1. Create the new table and confirm schema agreement.
2. Build writers/CDC syncing from authoritative writes.
3. Backfill history using budgeted reads.
4. Guard against duplicates and out-of-order events at target.
5. Shadow-read and compare over a representative window.
6. Cut over via canary/tenant cohorts.
7. Maintain rollback capability if required.
8. Contract table v1 once zero consumers remain.

### 42.1. Read Fan-Out Consequences

Monthly bucketing curbs wide partitions, yet querying 12 months hits multiple partitions. Measure latency and consistency, not just storage skew.

### 42.2. Deletes/Tombstones

If CDC drops deletes or backfill replays resurrect deleted rows, v2 leaks deleted records. Enforce consistent event/version/deletion protocols.

### 42.3. LWT/CAS Are Not Free

When per-key conditional writes are needed, Cassandra provides mechanisms with distinct costs and limits. Never run LWT on every backfill update without measuring throughput and semantics.

---

## 43. DynamoDB: Adding Attributes and Supporting Multiple Shapes

DynamoDB items in the same table can hold differing attribute sets. Additive changes for non-key attributes may not require changing "table schema."

### 43.1. Yet Not Every Attribute Is Free-Form

Table/index partition and sort keys, key types, `KeyConditionExpression`, GSIs/LSIs, and item size limits still impose strict constraints.

### 43.2. Readers Must Handle Missing Attributes

`GetItem` can return legacy items missing the new attribute. Java SDK code/apps must never unbox null into primitives and corrupt logic.

### 43.3. Conditional UpdateItem

Backfills can use `ConditionExpression` and optimistic locking on `revision` to avoid stale overwrites without repeatedly scanning the entire table after every attempt.

---

## 44. DynamoDB: Build GSIs Before Switching Queries

Suppose v2 needs to query by `tenantId` and `renterDisplayName`, which the base table does not support.

A GSI rollout plan:

```text
Create GSI with appropriate partition/sort key design
      |
      v
Wait until index becomes ACTIVE
      |
      v
Check coverage and eventual consistency behavior
      |
      v
Canary v2 query traffic
      |
      v
Monitor throttling/capacity/hot keys
      |
      v
Retire old read model when safe
```

### 44.1. GSIs Do Not Support Strongly Consistent Reads

DynamoDB GSI reads are eventually consistent. Never rely on potentially stale GSI results for invariants requiring authoritative write checks.

### 44.2. GSI Backfill Is a Background Workload

Creating an index backfills from the base table and impacts capacity, storage, and write throttling per service limits. Monitor index status and metrics.

### 44.3. "Index ACTIVE" Is Not Enough to Flip Contracts

Verify app queries, item keys/attributes, stale-read tolerance, and source-to-index lag. A read model with conditional/version semantics behaves differently from direct index queries.

### 44.4. Do Not Assume TTL/Streams Migrate Automatically

TTLs, Streams, backups/PITR, alarms, and IAM policies have independent lifecycles; include them explicitly in table-swap/restore/cutover plans.

---

## 45. Redis: Versioned Cache Keys

Cache schema v1:

```text
booking:1001 -> JSON {"customerName":"A"}
```

Cache schema v2:

```text
booking:v2:1001 -> JSON {"renterDisplayName":"A"}
```

### 45.1. Why Versioned Keys Help

Old clients keep reading the old format while new clients read the new format without forcing every cached entry to migrate simultaneously.

### 45.2. Tradeoffs

- Extra memory usage.
- Cold cache misses as v2 warms up.
- Dual invalidation on updates.
- Risk of drift between v1 and v2 entries.
- Coordinated TTL and eviction policies.
- At contraction, delete v1 keys or let them expire safely.

### 45.3. Never Use Cache as Migration Authority

When Redis is only a cache, keep the database canonical and rebuild/invalidate by source revision. A cache hit does not prove the source finished backfilling.

---

## 46. Redis Hash Fields and Atomic Updates

If using Redis Hashes:

```redis
HSET booking:1001 customerName A renterDisplayName A
```

A single `HSET` updates both fields in the same hash key atomically per Redis command semantics.

### 46.1. Risk

Old writers calling only `HSET ... customerName B` leave the new field stale. If new readers prefer `renterDisplayName`, they read wrong data.

### 46.2. Solutions

- Keep the old field authoritative during the bridge stage.
- Have proxies/adapters update both fields.
- Use Lua scripts/transactions or versioned compare-and-set where needed.
- Pair TTL/key-version invalidation with source-of-truth reconciliation.

### 46.3. Never Run `KEYS *` to Migrate Production Caches

If scanning keys is needed, use `SCAN` iteration with rate limits and memory/network caps. For rebuildable caches, switching to a new key namespace and letting the old namespace expire is usually simpler.

---

## 47. OpenSearch/Elasticsearch: Blue/Green Index Mapping Changes

Incompatible mapping changes often cannot be applied in place to an existing index—for example, making `renterDisplayName` analyzed text with a keyword subfield, or changing analyzers.

```text
bookings_search_v1
        |
        | snapshot/backfill + CDC
        v
bookings_search_v2
        |
        | verify/reindex/catch up
        v
alias bookings_search -> v2
```

### 47.1. Steps

1. Create index v2 with updated mappings, settings, and ACLs.
2. Start change stream/outbox capture before or aligned with the snapshot.
3. Reindex documents from the canonical database.
4. Apply deltas with version guards.
5. Run shadow queries and compare result sets/relevance.
6. Wait for the target searchable watermark.
7. Atomically switch the alias via cluster-supported APIs.
8. Keep v1 during the rollback window.
9. Delete the old index once no traffic or consumers depend on it.

### 47.2. Alias Cutover Does Not Guarantee Accurate Data

An alias switches routing metadata atomically, yet if the target missed last-minute updates or deletes, users still see wrong results.

### 47.3. Search Relevance Is Also Compatibility

New analyzers or mappings can alter top-K rankings even when document counts match. Measure recall, precision, and relevance on representative queries—not just `COUNT`.

---

## 48. Graph, Document, Wide-Column, and Managed NoSQL

The same expand/contract mindset applies, though mechanics differ:

- **Graph DB:** adding labels/relationships/properties or flipping edge directions requires traversal compatibility and uniqueness constraints.
- **Wide-column:** schema agreement holds; changing clustering/partition keys usually demands a new table.
- **Document:** tolerance for mixed shapes, validators/indexes, and update-vs.-replace behavior.
- **Key-value:** key namespaces/versions, value serialization, TTLs, and hot keys.
- **Search/vector:** index generations, schema/mappings, embedding-model versions, and alias cutovers.
- **Managed NoSQL:** provider-specific permissions, quotas, index builds, and backup/restore APIs.

### 48.1. Do Not Force Everything Into One Generic Script

A shared migration library can manage checkpoints, rate limits, and observability, yet **correctness sequencing and write conditions** must match each storage engine.

---

# Part V — Rollback, Contraction, and Risk Governance

## 49. Code Rollback Differs from Data Rollback

Example:

```text
v1 knows only customerName
v2 writes customerName + renterDisplayName
v3 writes renterDisplayName only
```

Deploying v3 and then rolling back to v1 leaves v1 unable to read documents created by v3.

### 49.1. Code Rollback Is Safe Only While Data Remains Compatible

Document rollback preconditions explicitly:

- Can old readers still parse new data?
- Do old writers preserve new fields?
- Do old indexes/columns/tables still exist?
- Have new-only writes started yet?
- Do CDC/derived stores understand the old event format?
- Does rolling back lose valid data or external side effects?

### 49.2. Rolling Forward Can Be Safer

Once new-only writes and contraction have happened, reverting to a very old binary may be unsafe. Roll forward with a patch or deploy a bridge version instead of raw v1.

### 49.3. Backups Are Not Harmless Rollbacks

Restoring data to an older point drops valid subsequent writes and cannot undo external payments or emails. Never treat PITR as a routine code rollback tool.

---

## 50. Gate Criteria Before Permitting Contraction

Contract only when **evidence** shows:

1. All required server/service versions read and write the new schema.
2. Zero old writers remain permitted to create old-only records.
3. Old queues, CDC streams, and batch jobs have drained or use upcasters.
4. Backfill coverage and mismatch checks pass approved thresholds.
5. New indexes and read paths hold up under real load.
6. Rollback windows and app compatibility policies have elapsed.
7. Legacy API/mobile adapters are in place if old clients remain.
8. No reporting, export, or DR scripts rely on the old field.
9. Retention, privacy, and backup/restore impacts are addressed.
10. A rollback/forward-fix plan exists if contraction breaks anything.

### 50.1. Avoid Dropping Old Fields and Old Indexes Together When Debugging Is Hard

Separate steps to isolate impact, canary cleanly, and simplify root-cause analysis.

### 50.2. Contraction Can Take Weeks

Storing an extra field for a defined transition window costs far less than an outage or data loss from premature deletion.

---

## 51. Never Delete Old Data Simply Because the New Version Is Running

Within the rollback window, old representations may remain necessary. Keeping them forever, however, risks:

- Two copies diverging.
- Unnecessary retention of sensitive data.
- Higher index and storage costs.
- Harder-to-maintain fallback code.
- Overly loose schema validation.

### 51.1. Retention Contracts

Define explicit milestones:

```text
old write disabled
old read disabled
old field eligible for deletion
old index eligible for drop
old backup retention expires
old API adapter sunset
```

Milestones can have distinct dates.

### 51.2. Privacy Compliance

If an old field contains PII, retaining duplicate fields longer than necessary expands sensitive exposure. Coordinate migration with processing purposes, erasure rights, audits, and retention policies.

---

## 52. Deleted Data and Backfill Resurrection

Scenario:

```text
T0 snapshot contains booking X
T1 user deletes booking X
T2 CDC applies deletion at target
T3 old snapshot worker upserts X again
```

Without a tombstone or revision at the sink, target **resurrects the deleted record**.

### 52.1. Solutions

- Versioned deletes.
- Tombstone ledger or per-key high-watermarks.
- Snapshot/CDC ordering guards.
- Retention exceeding the replay window.
- Reconciliation with the canonical source.
- Privacy/ACL enforcement at read paths.

### 52.2. Old Record Copies Persist in Backups

Deleting from the live collection does not purge every backup snapshot. Establish clear policies for historical restores, especially regarding PII erasure requests.

---

## 53. Extra Caution When Changing Authorization or Tenant Fields

Suppose v1 stores:

```json
{"tenantId":"rental-a","ownerId":"u42"}
```

v2 adds:

```json
{"tenantId":"rental-a","permissions":{"read":["u42"]}}
```

If a new writer omits `ownerId` while v1 apps still run, v1 readers may misauthorize access or reject valid users. Permissive fallbacks risk data leaks.

### 53.1. Default Deny

When authorization migration lacks clear data, never allow reads/writes based on uncertain inferred permissions.

### 53.2. Never Grant Permissions Automatically During Backfill

Compute permission fields only from trusted authorities. If old role semantics are unclear, never invent a default `public=true` ACL.

### 53.3. Multi-Tenant Testing

Canaries and reconciliation must verify zero cross-tenant records, including reads from secondary indexes, CDC projections, and search results.

---

# Part VI — Observability, Verification, and Operations

## 54. Migration Dashboards

A dashboard may track:

| Metric | Purpose |
| --- | --- |
| `appsByVersion` | Distribution of active v1/v2/v3 instances |
| `oldWriterOpsPerMinute` | Is anyone still writing the old shape? |
| `oldReaderOpsPerMinute` | Who still depends on the old field? |
| `dualWriteFailures` | Partial writes or semantic mismatches |
| `missingNewFieldCount` | Backfill coverage |
| `fieldMismatchCount` | Equality/transform correctness |
| `backfillProcessed/Remaining` | Progress, not correctness |
| `backfillCheckpointAge` | Is a worker stalled? |
| `cdcLag` | Are changes reaching the sink? |
| `targetVisibleWatermark` | Are read models/search up to date? |
| `schemaValidationErrors` | Are old writers blocked by premature enforcement? |
| `queryDocsExamined` | Index/query regressions |
| `read/writeP95P99` | SLOs during migration |
| `retry/timeout/throttle` | Overload or contention races |
| `tenantMismatchTopK` | Skew or hot-tenant anomalies? |
| `cutoverRollbackEligibility` | Can the phase advance or roll back? |

### 54.1. Metrics Need Provenance and Scope

`missingNewFieldCount` may be a sample-based estimate; never report `0` without a valid measurement method. For huge datasets, combine offline reconciliation with rolling samples.

### 54.2. Never Put Raw IDs in Time-Series Labels

Use query shapes, tenant tiers, and partition buckets; store detailed records in access-controlled logs. Avoid cardinality explosions and PII exposure.

---

## 55. Canary Criteria

Roll out gradually:

```text
0% new reads
1% new reads
5% new reads
25% new reads
50% new reads
100% new reads
```

At each stage:

1. Compare old vs. new results on the same entities.
2. Verify correctness and freshness.
3. Monitor p95/p99, error rates, and CPU/IOPS.
4. Inspect index usage and scatter-gather.
5. Track field mismatch and read-fallback rates.
6. Monitor CDC lag and backfill progress.
7. Inspect tenant and range outliers.
8. Configure automatic halt guards when metrics breach thresholds.

### 55.1. Shadow Reads Must Cause Zero Side Effects

Execute new queries in the background to compare results without triggering writes, payments, or emails. Rate-limit shadow traffic to avoid doubling database load uncontrollably.

### 55.2. Compare Results by Contract Semantics

If the new query returns different ordering because default sorting changed, distinguish logic bugs from intentional contract updates. Compare stable IDs, predicates, and ordering per contract.

---

## 56. Query Performance During Dual-Schema Transitions

A tolerant query often looks like:

```javascript
db.bookings.find({
  tenantId: "rental-a",
  $or: [
    { customerName: "Nguyen Van A" },
    { renterDisplayName: "Nguyen Van A" }
  ]
});
```

This is a **diagnostic example**, not necessarily a recommended production serving pattern.

### 56.1. Why Can It Be Expensive?

Two fields/indexes, `OR` execution plans, more examined documents, sort/limit semantics, and deduplication all raise cost compared to querying one canonical field.

### 56.2. Transitional Queries Must Not Live Forever

Once backfill and reader cutover finish, returning to single-field queries eliminates complexity and excess index costs.

### 56.3. Measure Real Work

Compare `keysExamined`, `docsExamined`, shards/partitions touched, bytes read, and p99 before/after—not just returned document counts.

---

## 57. Runbook: Old Writer Still Active

Symptoms:

```text
missingNewFieldCount climbing again
backfill completed 2 hours ago
new-read fallback rate increasing
```

### 57.1. Isolate

1. Check whether new documents or existing documents are regressing.
2. Capture query shapes, trace IDs, and operation sources without exposing PII.
3. Audit v1 pods, jobs, retries, and stale deployments.
4. Check for whole-document replacements.
5. Check for CDC replays from older versions.
6. Compare record commit/revisions.
7. Verify feature flags rolled out uniformly across all regions.

### 57.2. Intervene

8. Halt transition to new-only reads if unsafe.
9. Stop old-only writers via bridge deployment, routing, or permission policies.
10. Re-run targeted backfill with CAS.
11. Reconcile mismatches and revisions.
12. Wait for old writer rate to hit zero across a sufficiently long window.
13. Resume canary before attempting contraction.

### 57.3. Never Overwrite Valid Data Just to Zero Out Dashboards

If regressed records contain valid recent updates, never overwrite them from an old snapshot merely to achieve 100% new-field coverage.

---

## 58. Runbook: Migration Spikes p99

1. Correlate with start times of backfill, index builds, or reindexing.
2. Inspect per-node max CPU, disk IOPS, queue depth, network, and cache hit ratios.
3. Check write amplification, compaction, and replica lag.
4. Distinguish dual-read query overhead from background scans.
5. Lower concurrency/rates on optional migrations.
6. Pause workers cleanly at checkpoints where possible.
7. Monitor CDC log retention if pausing for long.
8. Measure backlog catch-up and revised ETAs.
9. Provision extra capacity/rate headroom if deadlines demand it.
10. Re-run canary workloads and verify SLOs.
11. Never remove CAS or version guards for speed.

### 58.1. Foreground Safety and Correctness Matter Equally

A migration must not breach production SLOs, yet disabling safety guards to gain throughput is equally unacceptable.

---

## 59. Runbook: Rollback Needed After New-Only Writes

Once the app writes records containing only the new field, you cannot assume the v1 binary still works.

### 59.1. Options

- Redeploy a bridge version capable of reading both shapes.
- Use feature flags to toggle new-read logic back to compatible mode if data permits.
- Roll forward with a fix in v2/v3.
- Reconstruct the old field from the new field via a verified transform if business semantics remain equivalent.
- In extreme cases, perform a controlled restore/subset merge with explicitly weighed cost and data loss.

### 59.2. Avoid

- Blindly rolling back to v1.
- Deleting new fields to "fit the old schema."
- Replaying old event streams without version guards.
- Flipping a search alias back to an old index that stopped receiving updates.
- Rolling back data without reconciling payments, notifications, and booking confirmations.

---

# Part VII — Compatibility Testing and Transition Planning

## 60. Minimum Test Matrix

| Input / Phase | Old Reader | Bridge Reader | New Reader | Expected Behavior |
| --- | --- | --- | --- | --- |
| D1 old-only | Pass | Pass | Fails without fallback | Exists only before S1 |
| D2 both equal | Pass | Pass | Pass | Valid transitional state |
| D2 both mismatch | Reads old | Must log/handle | May read stale new | Must never hide errors |
| D3 new-only | Fail | Pass | Pass | Allowed only after old readers gone |
| Unknown enum | May fail | Safe fallback | Domain rule | Never misconfirm bookings |
| Null/missing field | Per v1 contract | Explicit validation | Per new contract | Never fabricate data |
| Old W1 update | Can wipe new field | Guard/old authority | Risky | W1 must drain before switch |
| Stale snapshot rev | N/A | Version guard | Version guard | Never regress state |
| Delete then replay upsert | N/A | Tombstone guard | Tombstone guard | Never resurrect |
| Mobile v1 API call | Parses legacy | Maps to domain | API adapter | Never lose valid updates |
| CDC event v1 | Legacy consumer | Upcaster | Schema-aware | Replays history cleanly |
| New GSI building | v1 query | Fallback | No cutover | Wait for ACTIVE + validation |

### 60.1. Tests Must Cover Mixed Deployments

Do not unit-test only v2 against v2. Run integration and load tests with `writer v1 + reader v2` and `writer v2 + reader v1` across every permitted phase.

### 60.2. Test Realistic Distributions Without Real PII

Use masked samples including missing fields, large/small tenants, nulls, duplicates, hot partitions, and delayed events.

---

## 61. Recommended Timeline for Controlled Migration

An **illustrative** schedule, not an SLA:

| Milestone | Change | Gate |
| --- | --- | --- |
| T0 | Inventory, design contract, rollback plan | Clear ownership and invariants |
| T1 | Deploy bridge readers/writers | 100% active server writers compatible |
| T2 | Expand indexes/validators/flags | Query plans and schema agreement stable |
| T3 | Enable dual-write, old canonical | No rising mismatches |
| T4 | Backfill by ranges/batches | Progress, retries, p99 within SLO |
| T5 | CDC catch-up and reconciliation | Lag/watermarks and equality pass |
| T6 | Canary new-read | Accuracy and performance pass |
| T7 | Switch new canonical | Old writer rate = 0; policy approved |
| T8 | Stop old writes, keep bridge reads | Rollback horizon active |
| T9 | Remove old API/internal dependencies | Zero old readers/events |
| T10 | Contract old field/index/table | Security/backup/rollback approved |
| T11 | Post-migration monitoring | Zero recurring drift/mismatches |

### 61.1. If Any Gate Fails, Stop—Never Skip

If `oldWriterRate > 0` or CDC lag is too high, do not contract even if the project calendar says so.

### 61.2. Never Hardcode a Single-Day Rollout

For systems with offline/mobile consumers or billions of records, contraction may have to wait for a later release.

---

## 62. Pre-Deployment Checklist

1. Is the field/type/query/key change described accurately?
2. Are semantic contracts and per-phase authorities documented?
3. Are all writers, readers, and versions inventoried?
4. Are API/event/mobile/worker compatibility windows defined?
5. Is there a valid migration state machine and flag set?
6. Is there a plan for indexes, schema agreement, and validators?
7. Are tests written for D1/D2/D3 and missing/null/invalid values?
8. Are CAS/versioning guards ready for concurrent writes and backfill?
9. Is the source of truth for the new representation defined?
10. Are scans, pagination, and checkpoints stable?
11. Is there a snapshot+CDC handoff or change-capture strategy?
12. Are bounded batches, retries, and resource budgets configured?
13. Are baseline SLOs, p99 targets, and query plans documented?
14. Are privacy, ACL, and tenant-isolation tests in place?
15. Is there a per-phase rollback/forward-fix plan?
16. Are owners, approvers, and canary thresholds assigned?

---

## 63. Mid-Migration Checklist

17. Monitor app version distributions.
18. Monitor old/new writer rates.
19. Track records still missing the new field.
20. Track mismatch and conflict counts.
21. Track CDC lag and applied/visible watermarks.
22. Monitor index build and mapping status.
23. Monitor per-shard CPU, IOPS, disk, and network.
24. Monitor backfill checkpoints and worker leases.
25. Ensure replays trigger zero external side effects.
26. Pause or throttle down when foreground SLOs degrade.
27. Never bypass authorization when reading dual fields.
28. Never regress revisions or resurrect deleted records.
29. Verify data quality via multi-window reconciliation.
30. Run canaries before switching to the new canonical authority.

---

## 64. Pre-Contraction Checklist

31. Zero active old-only writers remain.
32. Zero old-only readers remain in supported deployments.
33. Delayed events, batch jobs, and mobile paths are handled.
34. Coverage and mismatches meet approved thresholds.
35. New indexes and read models meet SLOs and query semantics.
36. CDC, replicas, and index visibility reached the watermark.
37. Legacy data needed for rollback is retained through the window.
38. Privacy retention and cleanup of duplicated fields are planned.
39. All jobs, DR procedures, and restore scripts match the new schema.
40. Impact of dropping old indexes/fields/tables is evaluated.
41. Rollback/forward-fix exists if contraction causes errors.
42. Contraction rolls out under monitoring with an accountable owner.
43. Post-contraction, clean up flags and legacy adapters per plan.
44. Document postmortem lessons for future migrations.

---

## 65. Common Misconceptions

### 65.1. "NoSQL is schema-less, so no migration is needed"

False. Applications, indexes, event schemas, and partitioning all enforce data contracts.

### 65.2. "Once new code deploys, we can delete the old field"

No. Legacy v1 pods, batch jobs, CDC consumers, mobile clients, backup scripts, and rollback paths may still depend on it.

### 65.3. "Enabling reader fallback makes every dual-write safe"

No. If two fields conflict and precedence picks the wrong canonical field, readers return stale values.

### 65.4. "Old writers preserve new fields they don't know about"

Not guaranteed; whole-document replacements wipe unknown fields.

### 65.5. "Renaming a field with one `updateMany` is enough"

Not when old writers/readers coexist or datasets are large under heavy load.

### 65.6. "Having two fields means having two sources of truth"

That is **what to avoid**: enforce a single per-phase authority and conflict resolution.

### 65.7. "Renaming a field does not affect indexes"

Queries on the new field will not use the old index. Build and verify the new index.

### 65.8. "Required fields can be enforced immediately"

Not while legacy data and legacy writers are still incompatible.

### 65.9. "100% backfill completion means data is right"

Not yet. You still need verification, CDC catch-up, version guards, and zero old writers.

### 65.10. "Just count documents containing the new field"

A populated new field can still be stale or wrongly transformed.

### 65.11. "`skip/offset` is the best way to backfill live data"

No. It risks read amplification and skipped/duplicated records; use a stable scan protocol.

### 65.12. "Take a snapshot and start CDC afterward without losing changes"

Changes between snapshot and subscription can be lost. Use a proper handoff.

### 65.13. "CDC events always arrive in cluster-wide global order"

Not by default. Per-key/partition/stream ordering differs from global order.

### 65.14. "Client-side `if revision is newer` prevents stale overwrites"

Not if check and write are non-atomic at the sink.

### 65.15. "Lease TTL locks prevent duplicate workers"

A paused old worker can resume after lease expiry; use fencing/idempotency per protocol.

### 65.16. "Dual-writing two databases is atomic"

No. Partial successes and unknown outcomes occur; use outbox/CDC or supported transactions.

### 65.17. "Adding a DynamoDB GSI gives strongly consistent reads"

DynamoDB GSIs use eventual consistency semantics.

### 65.18. "Cassandra `ALTER ADD` automatically backfills every row"

No. Existing rows do not receive meaningful values for the new column automatically.

### 65.19. "Redis key TTL expiry means all clients migrated schemas"

No; clients may still recreate keys using the old namespace.

### 65.20. "Search alias switched means the new index is complete"

Alias switching alone does not guarantee CDC catch-up, source coverage, or ACLs.

### 65.21. "If v1 parses v2 data, we can roll back forever"

Not if v1 writes erase new fields or new-only records exist.

### 65.22. "PITR is an easy code/schema rollback"

Restoring past data discards valid subsequent writes and cannot reverse external side effects.

### 65.23. "Map unknown enums to `CONFIRMED` to prevent crashes"

Dangerous: breaks business state machines and authorization.

### 65.24. "Once the new field exists, drop the old field in the same release"

Not while compatibility or rollback windows remain open.

### 65.25. "Every migration requires permanent dual-writes"

No. Dual-write is a temporary bridge state; a contraction phase is required.

### 65.26. "Use `float` when changing monetary field types"

Unsafe for financial data; use exact decimal and currency contracts.

### 65.27. "Passing one sample tenant means all tenants pass"

Not when tenants vary in skew, legacy shapes, custom workflows, or data volume.

### 65.28. "Zero old pods means zero old consumers"

Queues, scheduled jobs, mobile clients, DR regions, and external integrations may remain.

### 65.29. "Deleting old fields has no privacy impact"

Duplicated PII expands sensitive exposure and retention scope.

### 65.30. "Schema version can replace source revision"

`schemaVersion` describes format; `sourceRevision` tracks state order. Keep them distinct.

### 65.31. "No need to test old and new versions running concurrently"

That overlap is the highest-risk zone of expand/contract.

### 65.32. "If migration spikes p99, increase concurrency to finish faster"

That worsens CPU, disk, and replica lag; enforce resource budgets instead.

### 65.33. "Drop an old index because no queries hit it today"

A monthly job may still rely on it. Audit code and observe long enough.

### 65.34. "No need to track mismatches because readers have fallbacks"

Fallbacks hide bugs without fixing drifted data. Mismatch rates are a key correctness signal.

### 65.35. "Forward compatibility only means ignoring unknown fields"

It also covers write-preservation, semantics, enum handling, tenant/security isolation, and event contracts.

---

# Part VIII — Practice Exercises

## 66. Exercise 1: Identifying the Phase

`v1` reads `customerName`, `v2` reads both fields, and a job is backfilling `renterDisplayName`.

**Question:** Which phase is this?

**Hint:** Expand/migrate, not yet contract.

---

## 67. Exercise 2: Reader–Writer Matrix

Given `R1` (reads old only), `R2` (reads both), `W2` (writes both), and `D3` (new field only).

**Question:** Can `R1` read `D3`?

**Hint:** No; needs a bridge/adapter, or prevent `D3` from appearing yet.

---

## 68. Exercise 3: Old Writer Regresses Schema

Document `D2` contains both `customerName` and `renterDisplayName`, yet an old app calls `replaceOne()` with only the old field.

**Question:** What happens and how do you prevent it?

**Hint:** The new field is wiped; switch old writers to field-level updates or preserve unknown fields per contract.

---

## 69. Exercise 4: Field Mismatch

Document:

```json
{"customerName":"A","renterDisplayName":"B"}
```

Currently in phase `OLD_CANONICAL`.

**Question:** Which value should readers prefer and what metric should be emitted?

**Hint:** Prefer the old field per contract, log mismatch/repair rather than silently returning B.

---

## 70. Exercise 5: Required Field Enforced Too Early

You enable a MongoDB validator requiring `renterDisplayName` before upgrading all `v1` writers.

**Question:** What is the risk?

**Hint:** Old writes get rejected; expand the validator first and tighten later.

---

## 71. Exercise 6: CAS

Backfill reads revision 10, a user updates the record to 11, and backfill sends an update filtered on revision 10.

**Question:** What should `matchedCount` be, and what should the worker do?

**Hint:** Typically 0; the worker reloads/retries safely instead of writing stale data.

---

## 72. Exercise 7: Backfill Duplicates

A worker writes to the target and crashes before checkpointing. Upon restart, it reprocesses the record.

**Question:** What properties are required?

**Hint:** Idempotent operations and checkpointing after durable apply.

---

## 73. Exercise 8: CDC Race

Snapshot record rev 7 is written to target **after** CDC rev 8.

**Question:** What must the target do?

**Hint:** Enforce an atomic version guard blocking rev 7 from regressing state.

---

## 74. Exercise 9: Delete Resurrection

A record is deleted at rev 12, and a snapshot backfill at rev 10 arrives later.

**Question:** Why could it resurrect erroneously?

**Hint:** Missing tombstone or version high-watermark.

---

## 75. Exercise 10: Migration Data Quality

One million documents all have `renterDisplayName`, yet 10,000 records have differing values between the new and old fields.

**Question:** Can the migration be declared complete?

**Hint:** No; coverage does not equal correctness.

---

## 76. Exercise 11: Rolling Deployment

20 `v1` pods and 20 `v2` pods run concurrently. `v2` wants to write a new enum value unknown to `v1`.

**Question:** What preconditions are required before emitting it?

**Hint:** All active consumers/old readers must handle it or use routing/adapters to avoid parse crashes and semantic drift.

---

## 77. Exercise 12: Offline Mobile

Mobile `v1` stays offline 45 days and sends `customerName` after the server already contracted the old DB field.

**Question:** Must you keep the old DB field?

**Hint:** Keep a `v1` API adapter mapping into the new canonical field alongside revision and auth checks.

---

## 78. Exercise 13: Event Upcaster

Event v1 lacks currency; v2 requires `currency`.

**Question:** Can you default `"USD"` for all events?

**Hint:** Only if business sources and historical data prove it; otherwise enrich or handle as unknown.

---

## 79. Exercise 14: Schema Version vs. Source Revision

An event has `schemaVersion=3`, `aggregateRevision=10`.

**Question:** What do the two numbers represent?

**Hint:** Format contract version vs. entity state ordering.

---

## 80. Exercise 15: DynamoDB GSI

New app queries target a newly created GSI whose status is not yet `ACTIVE`.

**Question:** Can you route 100% new traffic to it?

**Hint:** No; wait for build completion and verify consistency, capacity, and query semantics.

---

## 81. Exercise 16: Cassandra Key Migration

A table uses partition key `(tenantId, customerId)` and needs `yyyyMM` added to the partition key.

**Question:** Can you simply run `ALTER ADD yyyyMM` and treat the key layout as changed?

**Hint:** No; create a new table and migrate data per primary-key design.

---

## 82. Exercise 17: Redis Versioned Keys

App v2 uses `booking:v2:{id}` while v1 still uses `booking:{id}`.

**Question:** What risks arise?

**Hint:** Dual invalidation, stale data, higher RAM usage, cold misses, TTLs, and old client lifecycles.

---

## 83. Exercise 18: Search Alias

Blue/green index v2 received 100% of the snapshot, yet CDC lags by 20 minutes.

**Question:** Should you switch the alias?

**Hint:** Not yet if freshness and correctness requirements are unmet.

---

## 84. Exercise 19: Changing Monetary Types

`"price":"19.99"` converts to `priceMinor=1999`.

**Question:** Why must you know currency and rounding semantics?

**Hint:** Scales differ by currency; floating-point math or locale formatting can corrupt amounts.

---

## 85. Exercise 20: Transitional `OR` Query

Query `customerName=A OR renterDisplayName=A` increases `docsExamined` 30×.

**Question:** What must be measured and optimized?

**Hint:** Indexes/query plans, backfill completeness, gradual switch to canonical field, p99, and write costs.

---

## 86. Exercise 21: Cutting Off Rollback

New-only writes have started, and binary `v1` understands only the old field.

**Question:** Can you roll back directly to `v1`?

**Hint:** Unsafe; requires a bridge, forward fix, or verified compatibility reconstruction.

---

## 87. Exercise 22: Legacy Worker Reappears

A monthly batch job still uses `customerName`, though the past 7 days of dashboards show zero old traffic.

**Question:** Can you contract now?

**Hint:** Insufficient evidence; inventory rare/scheduled jobs and maintain an adequate compatibility window.

---

## 88. Exercise 23: Permission Changes

A new `permissions` field is backfilled from old `ownerId`. One record lacks `ownerId`.

**Question:** Can you default `permissions.public=true`?

**Hint:** No; fail closed and investigate the source of authority.

---

## 89. Exercise 24: Tenant Protection

A backfill worker updates solely by `_id` without filtering `tenantId`.

**Question:** What is the risk?

**Hint:** If IDs are not globally unique or tenant scopes mismatch, cross-tenant overwrites can occur; enforce authorized tenant-scoped filters.

---

## 90. Exercise 25: Migration Spikes p99

Backfill scales from 10 to 100 workers; p99 jumps from 90 ms to 1,200 ms with high disk queues.

**Question:** How should you respond?

**Hint:** Enforce resource budgets, adaptive rates, and per-shard concurrency; never strip CAS for speed.

---

## 91. Exercise 26: Two-System Dual-Write

MongoDB write succeeds; DynamoDB update times out.

**Question:** Can both be considered successful?

**Hint:** Unknown outcome/partial success; use outbox/CDC/idempotency and reconciliation.

---

## 92. Exercise 27: TTL and Retention

In schema v2, the new TTL is shorter than in v1. Should you apply the shorter TTL to all legacy data immediately?

**Hint:** Evaluate legal retention, active readers, backups, and operational deletion semantics first.

---

## 93. Exercise 28: Cleaning Up Old Indexes

You want to drop the old index after deploying v3.

**Question:** What evidence is required?

**Hint:** Legacy query/consumer inventory, query plans, observation windows, rollback horizons, and canaries.

---

## 94. Exercise 29: Designing a Compatibility Matrix

Build a table covering three versions (`v1`, `bridge`, `v3`), three document shapes (`D1`, `D2`, `D3`), and three writer behaviors (`W1`, `W2`, `W3`).

**Requirements:** Document `read pass/fail`, `field preservation`, `canonical authority`, and `rollback allowed` per phase—not merely deserialization.

---

## 95. Exercise 30: End-to-End Scenario

A Java car-rental app stores bookings in MongoDB, a read model in DynamoDB, caches in Redis, search in OpenSearch, and publishes events via an outbox. It needs to rename `customerName` to `renterDisplayName`, convert string `totalPrice` to integer `totalMinorUnits`, and change OpenSearch mappings.

Propose:

1. Inventory of readers, writers, APIs, mobile clients, CDC, and analytics.
2. Canonical data contracts for names and money.
3. Rationale for expand/migrate/contract phases.
4. Compatibility matrix across old/new apps and documents.
5. Bridge readers, write preservation, and validator policies.
6. Sequence for building indexes prior to query switching.
7. Backfill batch segmentation, CAS, and checkpoints.
8. Snapshot+CDC handoff and version guards.
9. Outbox/idempotency for DynamoDB, caches, and search.
10. Delete/tombstone replay protection.
11. Load budgets for large tenants and hot shards.
12. Shadow-read comparisons and canary percentages.
13. GSI eventual consistency and capacity considerations.
14. Redis v1/v2 key invalidation and TTLs.
15. OpenSearch v2 reindex, visible watermarks, and alias cutover.
16. Mobile API compatibility and unknown enum policies.
17. Privacy and tenant authorization checks.
18. Observability: mismatches, old writers, SLOs, and lag.
19. Rollback/forward-fix options per phase.
20. Contraction gates and retirement schedule for legacy fields/indexes.

**Hint:** A sound migration proves that **any valid request executing during the version overlap never loses, regresses, or leaks data**.

---

## 96. Final Decision Table

| Scenario | Typical Approach | What to Verify |
| --- | --- | --- |
| Add optional document field | Expand reader, add writer | Missing/null behavior |
| Add required field | Optional first, backfill, enforce later | Old writers drained |
| Rename field | Bridge read + dual-write + backfill | Authority and field mismatches |
| Change monetary type | New typed field + exact conversion | Currency, rounding, ledger invariants |
| Change enum | Reader tolerance before producer emission | Unknown-state safety |
| Old writer uses replace | Patch updates or preservation bridge | Unknown fields preserved |
| Backfill with concurrent writes | CAS/version guard | No regressions |
| New collection/table | Snapshot + CDC | Log gaps, coverage, consistency |
| Out-of-order CDC | Atomic source-revision guard | Delete tombstones |
| New MongoDB index | Build + explain + canary | p99/write cost |
| New DynamoDB GSI | Build/ACTIVE + eventual-consistency checks | GSI hot keys, throttling |
| Cassandra new partition key | New table + migration | Query fan-out, tombstones |
| Redis cache schema | Versioned keys or adapter | TTLs, dual invalidation |
| New OpenSearch mapping | Blue/green reindex + alias | Source coverage, visible watermarks |
| Offline mobile clients | Versioned API adapter | Auth and optimistic concurrency |
| Contract old field | Gate on telemetry and dependencies | Rollback horizon |
| Rollback after new-only data | Bridge/forward fix | Old binary may fail parsing |
| Duplicated privacy field | Retention and deletion plan | No unauthorized historical access |
| Migration SLO regression | Throttle/pause/backpressure | Correctness guards stay intact |

**Conclusion:** **Expand/contract** is not merely adding a new field and deleting the old one. It is the discipline of **engineering a safe compatibility overlap across data, readers, writers, events, and application versions** when deployments and backfills cannot happen instantaneously. **Expand** with bridged readers/writers and new indexes/tables; **migrate** using bounded batches, checkpoints, CAS, CDC, and reconciliation; **switch authority** once all read and write paths satisfy the contract; and **contract** only after legacy consumers, rollback windows, and old data are accounted for. In NoSQL, differences across documents, partitions, indexes, caches, and search mean no single script fits all; what matters is **preserving business invariants, versions, and access control** throughout. A migration is complete only when you can prove **no writer regresses data to the old schema, no reader depends on old structures, the new state is accurate and complete, and users continue to be served within SLOs**.
