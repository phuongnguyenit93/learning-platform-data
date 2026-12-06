# Rollback Plans and Limits When Data Has Already Mutated

## 1. The Problem: Does Rolling Back the Application Roll Back the Data?

In Java systems using MongoDB, Redis, Cassandra, or Neo4j, a release often changes application code, data contracts, storage structures, and write flows simultaneously. When a new release malfunctions, redeploying the previous JAR/container is relatively fast; returning data to a state the older version understands can be far harder.

For example, a customer management service previously stored emails in MongoDB as:

```json
{
  "_id": "C102",
  "email": "an@example.com"
}
```

The new version migrates to:

```json
{
  "_id": "C102",
  "contacts": {
    "primaryEmail": "an@example.com",
    "secondaryEmails": ["an.work@example.com"]
  }
}
```

If the `email` field was deleted and users were allowed to add `secondaryEmails`, the old Java release cannot read the email and has no model to store secondary emails. Restoring the old JAR **does not automatically restore deleted fields**. Even if `email` is reconstructed from `contacts.primaryEmail`, secondary email information cannot be faithfully represented in the old model.

Therefore, a rollback plan must address each layer independently:

| Change Layer | How Can It Be Rolled Back? | Key Limitations |
| --- | --- | --- |
| Java application code | Redeploy verified artifact, shift traffic back to compatible build | Old code may fail to read/write new data |
| Feature flags, configs, APIs | Disable new features, revert read/write routing, block creating new states | Flags do not fix already mutated records |
| Schemas, indexes, constraints | Retain expanded structures or run controlled compensating migrations | Dropping columns/properties/indexes can break or take long to rebuild |
| Business data | Reverse transformation, build compatible projections, or compensate | Lossy transformations may be irreversible |
| Entire datastore | Restore backup/snapshot, use point-in-time recovery (PITR) if supported | Can lose all valid writes after the restore point |

**Application rollback** and **data rollback** are independent yet mutually constraining decisions. The primary objective is keeping the system operating accurately, preserving new data, and upholding business commitments—not necessarily restoring every byte to the past.

## 2. Classifying Transformations Before Promising Rollback

Consider a transformation `f: D1 → D2`. An inverse `g: D2 → D1` recovers the exact initial state only if `g(f(x)) = x` for every valid input `x` in scope. In practice, new records created directly in `D2` may lie outside `f`'s image and have no valid representation in `D1`.

| Change Type | NoSQL Example | Reversibility |
| --- | --- | --- |
| Lossless transformation | Rename `email` to `contacts.primaryEmail`, keeping both synced during transition | Old format can be reconstructed if no incompatible states arrived |
| Conditional transformation | Parse string numbers to integers; valid for `"12"`, invalid for `"N/A"` | Reversible only for verified subsets; must preserve raw values or exception lists |
| Lossy normalization | Deduplicate users, round numbers, lowercase names, split `fullName` on spaces | Original values cannot be reliably reconstructed without keeping originals |
| Value-domain expansion | Add status `SUSPENDED` when old code only knows `ACTIVE/INACTIVE` | Old code cannot safely handle the new status without compatibility rules |
| Deletion, expiration, aggregation | Delete documents, Redis TTL expiry, Cassandra row TTL expiry, roll up events and purge details | Requires backups or reliable event logs; some losses are unrecoverable |
| Relationship restructuring | Merge Neo4j nodes/relationships or change entity identity | Risks losing original provenance, ordering, and links |

A change may be *syntactically reversible* yet *business-irreversible*. For instance, rewriting `SUSPENDED → INACTIVE` is trivial in syntax, but erases the distinction between temporary suspension and account deactivation.

Before releasing, answer three questions: (1) which data can revert cleanly; (2) which data can only project a compatible view so the old app keeps running; (3) which data forces a **roll forward**—fixing the bug and releasing a new build capable of reading current data.

## 3. Compatibility Contracts Between Application and Data

Saying "the two schemas are compatible" is not enough. Verify both **read** and **write** capabilities across every writer: REST services, batch jobs, event consumers, migration tools, and administrative scripts.

| Application | Data | Conditions for Safe Operation |
| --- | --- | --- |
| V1 | D1 | Baseline steady state |
| Transitional V2 | D1 | V2 reads old fields and handles absent new fields |
| Transitional V2 | D1 + D2 | V2 reads mixed shapes, writes synced fields, backfill is re-runnable |
| V1 | D1 + D2 | Safe only if V1 still reads D1 and all writers keep D1 fresh |
| V1 | Pure D2 | Generally unsafe if D1 was deleted or V1-unknown states exist |

Here `D1` and `D2` denote record shapes/contracts; a single MongoDB collection can contain both simultaneously. In Cassandra, adding a column can be storage-compatible while old clients still fail if they assume fixed formats or value sets. In Neo4j, new properties or relationships can break legacy query results even when the database accepts the query.

Address two easily overlooked scenarios:

- **Concurrent writes:** during a rolling deployment with V1 and V2 active, a V1 writer updating only `email` while V2 updates only `contacts.primaryEmail` creates two conflicting truths. Deploy a compatible V1 that maintains both fields, enforce a single canonical writer, or pause conflicting writes during transition.
- **New states:** even when `email` remains present, the old version can misbehave upon encountering secondary emails, new enum values, new graph paths, or new data types. Gate features that generate those states until the rollback window ends.

Unknown enum values, mismatched data types, missing fields, and relationship assumptions require bidirectional compatibility tests. Never use "the query executed without throwing" as sufficient proof.

## 4. Preparing the Plan Before Release

An actionable plan must clearly specify:

1. **Version baselines:** V1/V2 Java artifacts, configs, feature flags, driver versions, migration scripts, index/schema/constraint definitions, and event contract versions.
2. **Data sources:** affected collections, key prefixes, Cassandra keyspaces/tables, and Neo4j labels/relationships; distinguish authoritative data from derived data. Redis used solely as a cache can be rebuilt; Redis holding session state or queues cannot be flushed carelessly.
3. **Recovery objectives:** RTO is acceptable downtime or degraded duration; RPO is acceptable data loss measured in time. When RPO is 0, restoring an old snapshot while discarding newer writes violates the objective.
4. **Decision gates and owners:** who triggers rollback, thresholds for errors/latency/data mismatch, who halts writers, who validates data, and who approves reopening traffic.
5. **Recovery assurances:** scoped snapshots/backups, known recovery points, and tested restores in an isolated environment; event logs or secondary sources if post-backup writes must be merged.
6. **Time bounds:** define when the "rollback window" closes—before deleting old fields or enabling features that produce unrepresentable states.

Illustrative triggers include write error rates exceeding SLOs for 10 minutes, divergence between the two email representations, or steadily rising unprocessable events. Real thresholds come from service baselines and risk profiles, not arbitrary example figures.

Technical milestones to record in the release log: backfill start/completion times, new-structure read enablement, new-state feature enablement, cessation of old-field synchronization, and old-data deletion. These determine whether a rollback path still exists.

## 5. Designing Migrations to Preserve a Rollback Window

### 5.1. Expand → Migrate → Switch → Contract

```mermaid
flowchart TD
    A["V1 and D1 data"] --> B["Expand: add new fields, retain old fields"]
    B --> C["V1/V2 compatible; synchronized writes"]
    C --> D["Idempotent backfill; reconcile data"]
    D --> E["Prefer reading D2; monitor"]
    E --> F{"Still need to revert to V1?"}
    F -->|"Bug found, data still compatible"| G["Disable new feature; revert to compatible build"]
    G --> C
    F -->|"No; rollback window closed"| H["Contract: stop writing D1, controlled D1 cleanup"]
    H --> I["V1 rollback no longer guaranteed"]
```

In **expand**, add required structures and deploy code reading both D1 and D2. In **migrate**, backfill in small batches while watching latency; it must remain safe when re-run or interrupted mid-way. In **switch**, read D2 with D1 fallback while all writers still keep D1 consistent. Execute **contract** only when certain the old build is no longer needed.

Avoid bundling schema additions, multi-million-record backfills, read-path cutover, and old-field deletion in a single deployment. Separating phases isolates faults, preserves rollback decisions, and protects new data.

### 5.2. Java Example with MongoDB

Suppose the Java service has standardized synchronized writes across **all writers**, documents contain `contacts` as an object, and `_id` is a string. On email changes, update both paths inside **one MongoDB document** with a single atomic command:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;

public final class CustomerEmailWriter {
    private final MongoCollection<Document> customers;

    public CustomerEmailWriter(MongoCollection<Document> customers) {
        this.customers = customers;
    }

    public void changeEmail(String customerId, String newEmail) {
        UpdateResult result = customers.updateOne(
            eq("_id", customerId),
            combine(
                set("email", newEmail),
                set("contacts.primaryEmail", newEmail)
            )
        );
        if (result.getMatchedCount() != 1) {
            throw new IllegalStateException("Customer not found: " + customerId);
        }
    }
}
```

MongoDB guarantees atomicity within **one document**; this does not mean updating MongoDB alongside Redis, Cassandra, or Neo4j in one request is atomic. Across multiple stores, use event-driven sync, idempotency, retries, reconciliation, and appropriate compensation paths. Avoid "dual-writing" across two databases without defining failure handling when one succeeds and the other fails.

The Java snippet illustrates only the transitional write rule. Before production use, check schema, input validation, authorization, lost-update protection under concurrency, and how older writers are upgraded to maintain both fields consistently.

Backfill should protect newer data conditionally. For each document read, copy the old email to the new field only if the source value has not changed and the target field does not yet exist:

```javascript
db.customers.updateOne(
  {
    _id: "C102",
    email: "an@example.com",
    "contacts.primaryEmail": { $exists: false }
  },
  { $set: { "contacts.primaryEmail": "an@example.com" } }
)
```

This illustrates a single record. In real jobs, read in checkpointed batches, rate-limit, support safe retries, track `matched/modified/skipped/failed` counts, and confirm every writer honors the contract throughout backfill.

To detect divergence where both fields coexist:

```javascript
db.customers.aggregate([
  { $match: { email: { $exists: true },
              "contacts.primaryEmail": { $exists: true } } },
  { $match: {
      $expr: { $ne: ["$email", "$contacts.primaryEmail"] }
  }},
  { $count: "mismatchedCustomers" }
])
```

Besides mismatched records, also count records **missing either field**, records with wrong types, and records with multiple logical versions; inspecting only records containing both fields misses corrupted records. For sensitive data, log counts and technical IDs rather than raw email addresses.

## 6. Executable Incident Rollback Runbook

A viable rollback procedure is an ordered operational document with checkpoints and owners—not merely clicking "Redeploy previous version."

| Step | Action | Required Evidence Before Proceeding |
| --- | --- | --- |
| 1. Declare incident | Identify failure scope, release boundary, error rate, start time of new data | Logs/traces/metrics and incident commander decision |
| 2. Block incompatible changes | Disable flags producing V1-unreadable D2 states; halt relevant migrations/consumers | Zero new incompatible events generated |
| 3. Stabilize writes | Drain in-flight requests; temporarily close write endpoints or pause queues if needed | No ambiguous in-flight writes; checkpoints recorded |
| 4. Verify rollback feasibility | Run D1/D2 compatibility checks, count V1-unrepresentable records, check dual-write status | Zero records that would crash or lose info on target build |
| 5. Switch application version | Deploy **verified compatible** prior artifact, switch read flags back to D1; keep new data intact | Readiness/health checks, sample transactions, consumer health |
| 6. Reconcile | Compare counts, logical checksums, pending events, business invariants | Zero data loss, no newer data overwritten, metrics back within bounds |
| 7. Reopen traffic | Ramp traffic incrementally; maintain on-call monitoring | Stable SLOs; read/write latency and sync lag recovered |
| 8. Post-incident record | Record timelines, data changes, rollback vs. roll-forward decisions | Reproducible timeline, root-cause investigation, remediation plan |

When reverting to V1, **do not blindly reverse all data**. If D1 stayed properly synced, the compatible V1 build can run against the mixed store. Run a "reverse migration" only after proving correctness, setting checkpoints, and defining how concurrent updates are handled.

If rollback requires restoring a snapshot, decide precisely how **valid post-snapshot writes** will be handled. Restoring a whole database to time T can lose orders, payments, or customer updates made after T. Restore into an isolated environment first to inspect data and merge/replay plans before touching production.

## 7. Limits When Data Has Mutated: Choosing Rollback vs. Roll Forward

Once compatibility boundaries are crossed, the safer option is often preserving D2 data and releasing a fixed V2. Redeploying old code cannot undo lost information.

| Observed Situation | Recommended Action | What Not to Do by Default |
| --- | --- | --- |
| D2 fields added; D1 intact and synced | Turn off D2 reads, revert to compatible V1 | Delete D2 just to "look like old data" |
| Field renamed; no V2-only states created | Run reconciled reverse migration or read retained D1 | Run blind overwrite script without protecting newer changes |
| V2 created enums/states invalid for V1 | Disable feature creating new states; deploy patched V1 or fix V2 | Blindly coerce all new states into one old value |
| Records/relationships merged and sources deleted | Restore only from reliable raw data/compensation logs with conflict checks | Assume merged records can be cleanly split back |
| Fields deleted, keys expired, or backups too stale | Selectively recover from valid copies if available, reconcile later writes | Overwrite production directly from an old snapshot |
| Cross-store migration; one side committed | Locate events/checkpoints; run idempotent replay or pre-designed compensation | Treat two databases as sharing an automatic transaction |

Distinguish three strategies:

- **Application rollback:** return code, config, or traffic routing to a known compatible build without necessarily altering data.
- **Reverse migration or compensation:** modify data to restore a proven invariant. Compensation is not always a literal inverse; refunding a payment differs from erasing payment history.
- **Roll forward:** fix code, events, or migrations so the newer system continues processing existing data. This is typically chosen when V1 cannot fully represent new states.

Base the decision on empirical data: counts of records outside V1's domain, exact recovery feasibility, volume of post-snapshot writes, queue lag, deployment time, and business impact. "Rollback is always faster" is a dangerous assumption.

## 8. Engine-Specific Constraints in MongoDB, Redis, Cassandra, and Neo4j

| Technology | Pre-Rollback Checks | Specific Risks |
| --- | --- | --- |
| **MongoDB** | Mixed document shapes, validators, new indexes, transactions, backup/oplog/PITR support | Old writers strip new fields or misread shapes; collection restores overwrite newer writes |
| **Redis** | Key prefixes, serialization formats, TTLs, eviction policies, RDB/AOF snapshots, whether data is rebuildable cache | Expired/evicted keys cannot be "undone"; flushing cache causes stampedes; sessions/queues are not pure cache |
| **Cassandra** | Query patterns, partition/clustering keys, TTLs, tombstones, schema migrations and drivers, per-backup consistency | TTL-expired and compacted data may be gone; old queries fail on new keys; restores must account for replicas and consistency points |
| **Neo4j** | Labels/properties/relationship types, constraints/indexes, node identities, graph-dependent Cypher queries, backup/tx logs | Merging/deleting nodes or relationships can lose edges and provenance; old constraints may block new writes |

**MongoDB:** when adding indexes or validators, consider whether old code writes documents missing new fields. Dropping an index restores syntax quickly, whereas rebuilding a huge index takes time and resources. When using backup/PITR, confirm exact version capabilities, retention, and restore ordering.

**Redis:** if data is purely derived cache, switch versioned cache namespaces and warm caches gradually with rate limits to avoid overloading the source database. If Redis holds sessions, distributed locks, pending queues, or primary state, running "`FLUSHDB` to roll back" causes data loss and business corruption.

**Cassandra:** query design ties tightly to partition and clustering keys. Changing keys or denormalizing tables usually requires dual-read/dual-write and per-partition backfill; never expect an `ALTER` command to revert written data. TTLs, tombstones, and compaction make recovering deleted rows particularly sensitive to backup and restore workflows.

**Neo4j:** when collapsing `(:Customer)-[:HAS_ADDRESS]->(:Address)` into nested properties on `Customer`, check for shared addresses and other relationships before deleting `Address` nodes. If original nodes were deleted, rebuilding the graph requires previously preserved identities and relationship structures.

In multi-store architectures, mark **consistency boundaries**: MongoDB holds authoritative orders, Redis caches order summaries, Neo4j holds recommendation links, and Cassandra holds event history. Restoring different stores to different points in time produces logical contradictions; know which store is authoritative, which events can replay, and which derived stores can rebuild.

## 9. Real-World Scenario: When a V1 Revert Is Rejected

Suppose a Java system stores customers in MongoDB and caches profiles in Redis:

1. **09:00:** V1 is running; `email` exists, Redis caches V1-compatible entries.
2. **09:15:** Deploy transitional release: reads both `email` and `contacts.primaryEmail`, dual-writes both, backfills in batches; Redis uses a new cache namespace to prevent format clashes.
3. **09:45:** Reconciliation shows D1 and D2 align. Toggle flag preferring reads from `contacts.primaryEmail`.
4. **10:00:** Enable multi-secondary-email feature. Some users add `secondaryEmails`—a state V1 cannot represent.
5. **10:12:** V2 hits an email-sending bug. Automatically reverting to original V1 risks ignoring secondary emails and misbehaving on notifications.

At 10:12, the runbook must immediately disable the faulty feature, stop generating new incompatible records, and count customers with secondary emails. If a patched V1 exists that intentionally reads or safely ignores new fields without breaking invariants, that compatible build may be deployed after verification. Otherwise, **roll forward** with a fixed V2 for email delivery, preserving secondary email data and safely isolating caches by namespace.

If V2 had already deleted `email` and stopped writing the old field, the rollback boundary is even tighter: D1 must be reconstructed from D2 via a controlled mapping before V1 can read it. Where no mapping exists or backups were not taken, report clearly that exact recovery is impossible rather than calling an old snapshot restore a "lossless rollback."

## 10. Drills, Verification, and Completion Criteria

A rollback plan is trustworthy only after testing against synthetic data and fault scenarios:

- **Compatibility tests:** V1 and V2 reading/writing old records, new records, missing fields, wrong types, new enum states, and records mid-backfill; verify batch jobs and consumers too.
- **Idempotency tests:** run backfill twice and interrupt mid-run then resume; business results remain unchanged without overwriting newer updates.
- **Concurrency tests:** run both versions writing the same customer concurrently, checking field versions and D1/D2 invariants; if safety cannot be proven, enforce a single writer or freeze writes during cutover.
- **Partial-failure tests:** simulate MongoDB succeeding while Redis/Cassandra/Neo4j fails, plus duplicate or out-of-order events; verify replay, deduplication, and compensation.
- **Isolated restore drill:** measure actual RTO, verify recovery points meet RPO, check snapshot consistency, and test reconciling post-snapshot transactions; never equate "backup file exists" with "restore verified."
- **Performance tests:** monitor p95/p99 latency, read/write errors, replication lag, event backlogs, migration throughput, and Redis cache-warming impact.

Before closing the rollback window, the deployment team should verify a sign-off table:

| Decision Question | Pass Condition |
| --- | --- |
| Can faulty D2 features be disabled immediately? | Flags tested and honored by all relevant writers |
| Can target V1 read current data? | Compatibility suite on representative data and production reconciliation pass |
| Does V1-unrepresentable V2 data remain? | None, or lossless compatibility handling is in place |
| Are D1 and D2 synchronized? | Missing/mismatched count is 0 or exceptions are dispositioned |
| Are snapshots and recovery logs usable? | Isolated restore tested; recovery point and post-snapshot merge defined |
| Can the system continue writing safely post-rollback? | Producers, consumers, caches, and background jobs verified |
| Who confirms success and closes the incident? | Designated owner, observability criteria, and decision record |

### Applied Exercise

A Java service migrates orders from MongoDB documents containing line-item arrays into multiple Cassandra tables for query optimization, while Redis caches order totals. At 60% completion, operations discovers a total-amount rounding bug, while Cassandra has already accepted new order-status updates not yet synced back to MongoDB.

Build a plan covering: (1) identifying the source of truth for orders, totals, and statuses; (2) halting incompatible writers; (3) collecting checkpoints/events and reconciling partially migrated data; (4) evaluating whether to roll back the app while keeping Cassandra or roll forward; (5) handling the Redis cache and criteria proving no new orders are lost.

**Evaluation criteria:** the plan must state data-loss boundaries, prevent overwriting post-migration updates, verify idempotency, and prove RPO/RTO. Answering solely "restore backup and deploy old JAR" is insufficient because it ignores updates that arrived during the migration window.

## 11. Principles to Uphold

Reliable rollback is **engineered before migration begins** through bounded bidirectional compatibility, retaining old representations long enough, and re-runnable, observable backfills. Once original data is deleted, V1-incompatible states are created, or recoverable copies expire, rollback capability may be permanently lost. At that point, rolling forward over existing data usually preserves information better.

Across MongoDB, Redis, Cassandra, and Neo4j, backup tools, schema evolution, and drivers are supporting mechanics; a rollback decision is valid only when you prove **current data still satisfies the target build's contract** and the transition does not violate business invariants.
