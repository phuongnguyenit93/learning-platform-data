# Detecting, Reconciling, and Repairing Rule-Violating Data in NoSQL

## 1. Why Can Successfully Written Data Still Be Wrong?

A NoSQL database can acknowledge a write as succeeded while **business rules** are still violated. For example, an order document contains all required fields yet its total does not match its line items; two concurrent requests drive inventory negative; a payment event is processed twice; a search index still serves a document whose access rights were revoked.

Consider this illustrative document:

```json
{
  "_id": "ORD-1001",
  "customerId": "CUS-007",
  "status": "PAID",
  "items": [
    { "sku": "P10", "quantity": 2, "unitPriceVnd": 150000 },
    { "sku": "P20", "quantity": 1, "unitPriceVnd": 220000 }
  ],
  "totalVnd": 490000,
  "version": 4
}
```

Without discounts, taxes, or fees, the two lines sum to **520,000 VND**, differing from `totalVnd = 490000`. The document may be type-valid while violating a **business invariant**. Yet if `totalVnd` already reflects a valid 30,000 VND discount, a naive comparison triggers a false alarm. Therefore, before hunting for bugs, define **valid data semantics** precisely.

This lesson focuses on three tightly coupled activities:

1. **Detect:** identify records, relationships, or derived views showing signs of rule violations.
2. **Reconcile:** verify against the authoritative source, at the right version, timestamp, and policy.
3. **Repair:** restore valid state without overwriting newer mutations, double-applying edits, or introducing new violations.

General workflow:

```text
Define invariants and authoritative data sources
                       |
                       v
         Online check / CDC / Batch scan
                       |
                       v
             Finding + evidence
                       |
                       v
            Verify and classify
                 /           \
                v             v
       Safe auto-repair   Quarantine / manual review
                \             /
                 v           v
              Verify outcome
                       |
                       v
            Audit + fix root cause
```

Examples use MongoDB, caches, and read models to illustrate concepts. The principles apply across key–value, document, wide-column, graph, and specialized NoSQL stores, though transaction, index, snapshot, and consistency capabilities vary by engine.

## 2. What Is an Invariant and Over What Scope Must It Hold?

An **invariant** is a condition that system state must satisfy at a defined boundary or point in time:

\[
I(S)=\text{true}
\]

Where \(S\) is the relevant state and \(I\) is the rule. For example:

- Each order line has a positive purchase quantity.
- Each SKU is unique **within a tenant**.
- Order total equals sum of line items plus fees and taxes minus discounts per applicable policy.
- An order only transitions through valid workflow steps.
- Never sell beyond allocated inventory.
- One payment transaction code must never produce financial effects twice.
- A projection counts as synchronized only after catching up to the source version.

### Control Scope

| Scope | Example | Typical mechanism |
|---|---|---|
| Single field | `quantity > 0` | Input validation, schema validation |
| Single document/aggregate | Order total, order state transitions | Service computation, atomic conditional updates |
| Multiple documents | Unique SKU, customer reference | Unique indexes, lifecycle checks, transactions if needed |
| Multiple collections/services | Order matches stock allocation | Appropriately scoped transactions or orchestration workflows |
| Event stream | One event is never counted twice | Idempotency keys, deduplication, event ordering |
| Read model/cache | Projection keeps up with source | Versioning, CDC/outbox, reconciliation |
| Security | Never return revoked data | Authorization on authoritative read paths |

**Key point:** NoSQL stores typically optimize for data groups read and written together. When an invariant fits inside one document or key, atomic operations at that scope can suffice. When an invariant spans multiple documents, shards, or services, design a broader consistency protocol; never assume individually succeeding operations automatically compose into global correctness.

### Strong Invariants vs. Eventual Consistency

Suppose the product source updated to `version=8` at 10:00:00 while the search index sits at `version=7` at 10:00:02. If the service allows up to 10 seconds of index lag, this is merely **converging state**, not yet an error.

Yet if it is still at v7 at 10:30, the system must detect and repair it. Conversely, for checkout prices, balances, or freshly revoked permissions, many domains **cannot** tolerate 10 seconds of divergence at decision time. Those paths must consult authoritative sources/mechanisms rather than potentially lagging projections.

Before deploying a detector, answer clearly:

- Which data unit does the rule apply to?
- Who owns the authoritative value, and which copies are merely derived?
- Must the rule hold at commit time or only after a convergence window?
- What differences are valid due to historical policies?
- Is there enough evidence for automated repair, or is approval required?

## 3. Common Categories of Data Violations

| Category | Symptom | Common root cause | Risk |
|---|---|---|---|
| Wrong type/structure | Missing `customerId`, price stored as string | Legacy imports, missing validation | Processing and filtering failures |
| Broken cross-field relation | `totalVnd` mismatches line prices | Drifted pricing logic, partial updates | Wrong transactions and reports |
| Duplicate logical identity | Two documents share `tenantId + sku` | Races, missing unique constraint | Ambiguous lookups |
| Orphaned reference | `order.customerId` has no matching customer | Uncoordinated deletes | Broken relationships |
| Invalid state transition | `PAID` reverts to `PENDING` | Stale event overwrites | Corrupted workflows |
| Duplicate event processing | One transaction adds revenue twice | Retries, at-least-once delivery | Inflated metrics |
| Lagging/broken projection | Source v8, index v7 for too long | Stalled consumer, dropped events | Serving stale data |
| Unpropagated deletion | Search serves deleted/revoked doc | Stale cache/index copies | Security exposure |
| Cross-data invariant | Negative stock after competing orders | Non-atomic check-then-write | Overselling |

A single finding can have multiple explanations. **Detectors should report suspected violations with evidence; never guess the root cause and overwrite data blindly.**

## 4. Example: Source Store and Read-Serving Copy

Suppose an e-commerce system has:

- `orders` in MongoDB: authoritative source for status, line items, and totals.
- `customers` in MongoDB: current customer profiles.
- `order_search`: read model for fast search, storing `sourceVersion`.
- An event stream propagating order updates to read models and reports.

Source document:

```javascript
{
  _id: "ORD-1001",
  customerId: "CUS-007",
  status: "PAID",
  items: [
    { sku: "P10", quantity: 2, unitPriceVnd: 150000 },
    { sku: "P20", quantity: 1, unitPriceVnd: 220000 }
  ],
  totalVnd: 490000,
  version: 4,
  updatedAt: ISODate("2026-11-14T08:00:00Z")
}
```

Read model:

```javascript
{
  _id: "ORD-1001",
  customerId: "CUS-007",
  status: "PENDING",
  totalVnd: 490000,
  sourceVersion: 3,
  projectedAt: ISODate("2026-11-14T07:58:00Z")
}
```

There are two **independent** suspicions: the source total may be wrong, and the projection status is stale. Reconciling each requires a different rule. If the projection is wrong while the source is right, rebuild the projection. If the source itself contradicts rules, never blindly use the projection to “fix” the source.

## 5. Prevention at Write Time

### 5.1. Input Validation and Business Validation

An order-creation command should validate in the service:

```text
createOrder(command):
    require customerId is valid and authorized
    require items is nonempty
    for each line in items:
        require line.quantity > 0
        require line.unitPriceVnd >= 0
        require line.sku is valid for this order

    price = authoritativePricingPolicy(...)
    calculatedTotal = price.calculate(items, discounts, taxes, fees)
    require calculatedTotal fits supported numeric range

    write validated order
```

When monetary precision matters, standardize on integer minor units or precision-controlled decimals. Never trust client-supplied `totalVnd` directly into the source.

### 5.2. Schema Validation in MongoDB

```javascript
db.createCollection("orders_demo", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["customerId", "status", "items", "totalVnd", "version"],
      properties: {
        customerId: { bsonType: "string" },
        status: { enum: ["PENDING", "PAID", "CANCELLED"] },
        items: { bsonType: "array", minItems: 1 },
        totalVnd: { bsonType: ["int", "long"] },
        version: { bsonType: ["int", "long"] }
      }
    }
  },
  validationAction: "error"
});
```

Validators guard basic fields and types; they **do not prove** total calculation accuracy, ownership, state lifecycles, or customer references. Pair them with business rules.

### 5.3. Unique Indexes for Logical Identities

```javascript
db.products.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true }
);
```

This prevents `(tenantId, sku)` duplicates when scope and data rules match. Clean up legacy duplicates before creating the index; account for missing/null fields, data types, and collations where they affect uniqueness.

### 5.4. Conditional Updates

```javascript
db.orders.updateOne(
  { _id: "ORD-1002", status: "PENDING", version: 3 },
  {
    $set: { status: "PAID", paidAt: new Date() },
    $inc: { version: 1 }
  }
);
```

In MongoDB, the filter and update on **one document** execute atomically. If `matchedCount = 0`, the order may have transitioned, changed version, or vanished; never treat it as unconditionally succeeded.

These preventive guards curb new invalid data, yet **cannot fix** legacy records, drifted projections, dropped events, or cross-service discrepancies.

## 6. Three Detection Paths: Online, Event-Driven, and Periodic Scans

### Online Checks

Before or during writes, enforce invariants checkable at commit time—for example, a conditional stock deduction “deduct only if `availableQuantity >= requested`” rather than reading stock and checking in app code before an unconditional write.

### Change-Driven Checks

After each committed mutation, a CDC or outbox consumer inspects affected fields. This shortens detection latency and limits the number of records scanned.

### Periodic Batch Scans / Reconciliation

Scheduled jobs scan by tenant, time window, or ID range to uncover pre-existing errors, lost events, or edge cases missed by online checks.

```text
API + online guard --> NoSQL source
                           |        |
                           v        v
                         CDC      Batch scan
                           \       /
                            v     v
                       Rule detectors
                            |
                            v
                    Finding repository
                            |
                            v
                      Triage/Repair
```

These three paths complement rather than replace each other. A consumer can drop events due to misconfiguration; a batch job can lag by hours; online checks may miss discrepancies caused by external systems.

## 7. Queries to Detect Suspect Data in MongoDB

The commands below are **read-only**, suited for illustrating detectors. In production, evaluate load, indexes, and batching before scanning large collections.

### 7.1. Missing Required Fields

```javascript
db.orders.find({
  $or: [
    { customerId: { $exists: false } },
    { status: { $exists: false } },
    { items: { $exists: false } },
    { totalVnd: { $exists: false } }
  ]
});
```

`$exists: false` finds absent fields; fields holding `null` are a separate case needing explicit rules. Never treat field existence as proof of valid values.

### 7.2. Line Items with Invalid Quantity or Price

```javascript
db.orders.find({
  items: {
    $elemMatch: {
      $or: [
        { quantity: { $lte: 0 } },
        { unitPriceVnd: { $lt: 0 } }
      ]
    }
  }
});
```

This assumes new sales orders forbid zero quantities or negative prices. Separate detectors are needed for wrong types, missing fields, or refunds modeled differently. Do not force this rule onto every financial record type.

### 7.3. Order Total Mismatches Sum of Line Items

Assuming `items` is a valid array, `quantity`/`unitPriceVnd` are numeric, and the total has **no fees, discounts, or taxes**:

```javascript
db.orders.aggregate([
  {
    $match: {
      items: { $type: "array" },
      totalVnd: { $type: "number" }
    }
  },
  {
    $set: {
      calculatedTotalVnd: {
        $sum: {
          $map: {
            input: "$items",
            as: "line",
            in: {
              $multiply: [
                "$$line.quantity",
                "$$line.unitPriceVnd"
              ]
            }
          }
        }
      }
    }
  },
  {
    $match: {
      $expr: { $ne: ["$totalVnd", "$calculatedTotalVnd"] }
    }
  },
  {
    $project: {
      _id: 1,
      version: 1,
      totalVnd: 1,
      calculatedTotalVnd: 1
    }
  }
]);
```

On the sample data, calculation yields 520,000 VND while the stored field is 490,000 VND. This pipeline only emits a **suspect report**. Mistyped items or missing fields can error out arithmetic, so run schema checks first. For real orders, apply the pricing formula and policy version active at purchase time; never overwrite amounts based on a simplified pipeline alone.

### 7.4. Detecting Duplicate Business Keys

```javascript
db.products.aggregate([
  {
    $match: {
      tenantId: { $exists: true },
      sku: { $exists: true }
    }
  },
  {
    $group: {
      _id: { tenantId: "$tenantId", sku: "$sku" },
      count: { $sum: 1 },
      ids: { $push: "$_id" }
    }
  },
  { $match: { count: { $gt: 1 } } }
]);
```

This identifies duplicate groups in legacy data before adding a unique index. On huge datasets, `$push`ing every ID in a group consumes heavy memory; scan per tenant or report counts first before investigating groups. **Never delete a duplicate record at random**, since references from elsewhere may point to it.

### 7.5. Finding Orphaned References

```javascript
db.orders.aggregate([
  {
    $lookup: {
      from: "customers",
      localField: "customerId",
      foreignField: "_id",
      as: "matchedCustomers"
    }
  },
  { $match: { matchedCustomers: { $size: 0 } } },
  { $project: { _id: 1, customerId: 1, status: 1, version: 1 } }
]);
```

If no customer matches the ID, this is an **orphan-reference candidate**. Yet the customer profile might have been deleted under data-privacy retention while orders retain historical IDs. Verify semantics before repairing. Collection-wide `$lookup` in production can be expensive; scope scans, index appropriately, or use batch reconciliation.

### 7.6. Detecting Illegal State Transitions Requires History

A document currently in `PENDING` does not reveal whether it was once paid. You need a trustworthy event log or state-transition journal:

```text
10:00  CREATED            -> PENDING
10:05  PAYMENT_CONFIRMED  -> PAID
10:06  UPDATE_STATUS      -> PENDING  // requires investigation
```

This is a **temporal invariant**. History cannot be inferred from final state without evidence. When logs are missing, report verification limits rather than fabricating synthetic events to “complete” history.

## 8. Reconciling the Authoritative Source and Read Models

If `orders` is the source and `order_search` is the projection, search data must mirror source fields per policy while possibly lagging within an allowed window.

Illustrative reconciliation query:

```javascript
db.orders.aggregate([
  {
    $lookup: {
      from: "order_search",
      localField: "_id",
      foreignField: "_id",
      as: "searchMatches"
    }
  },
  {
    $set: {
      searchDoc: { $arrayElemAt: ["$searchMatches", 0] }
    }
  },
  {
    $project: {
      _id: 1,
      sourceVersion: "$version",
      searchVersion: "$searchDoc.sourceVersion",
      sourceStatus: "$status",
      searchStatus: "$searchDoc.status",
      updatedAt: 1
    }
  }
]);
```

States worth distinguishing:

| Observation | What might it mean? |
|---|---|
| Missing projection | Not yet indexed, failed event, or intentionally hidden record |
| Search version lower than source | Still converging or stalled consumer |
| Equal versions yet differing fields | Buggy mapper, incomplete event payload, non-atomic write |
| Search version higher than source | Source read from lagging replica, mismatched restore point, inconsistent ID/version |

**Never assume a projection is “more accurate” merely because its version looks higher in a one-off comparison.** The detector reads two stores at different instants rather than an atomic cross-store snapshot.

### Content Reconciliation via Checksums

Comparing versions alone misses a projection that wrote the right version with wrong fields. Normalize critical fields and compute a checksum:

```text
canonical = normalize(
    orderId, customerId, status, totalVnd, version
)
digest = hash(canonical)
```

Apply identical normalization rules: field order, numeric types and currency units, timestamps/timezones, null vs. absent distinction, meaningful array ordering, and transform version. When projections intentionally drop or reshape fields, compute checksums over **shared semantics**, not raw differing schemas.

### Reconciling Aggregate Metrics

A daily revenue dashboard must match the exact selection criteria:

- Timezone and time window boundaries.
- Which order statuses count.
- Refund and cancellation policies.
- Taxes, fees, discounts, and currency handling.
- Watermarks for late-arriving events.

A dashboard computed through 10:00 and a source scanned through 10:05 differing does not prove an error. Compare using matching **cutoffs** or lag-adjustment rules.

## 9. Avoiding False Alarms While the System Is Updating

Suppose a detector reads the source at 10:00:00 at version 7. A writer commits version 8 at 10:00:01. The projector applies v8 at 10:00:02. The detector reads the projection at 10:00:03 and sees v8. The two reads show different versions simply because they are **observations at different times**, not proof of source corruption.

Mitigations:

1. Use versions, event sequences, checkpoints, or watermarks to anchor comparison points.
2. Classify suspected “lagging projections” as `IN_FLIGHT` before thresholds expire.
3. After a grace period, re-read both source and projection to confirm.
4. Use consistent snapshots/cutoffs if supported by the datastore and requirements.
5. Never trigger immediate repairs solely from one instantaneous mismatch between two reads.

Illustrative rule:

```text
if source.version > projection.version:
    if source.updatedAt is within allowedLag:
        classification = IN_FLIGHT
    else:
        classification = LAG_VIOLATION
```

Machine clocks can skew; in complex distributed systems, combine time checks with watermarks and source event tracking. Conversely, if the risk is exposing data after permission revocation, **never** allow unauthorized reads while waiting for a projection to catch up.

## 10. Scanning Large Datasets with Batches and Checkpoints

Reconciliation jobs must never load an entire collection into RAM or paginate deeply with `skip`. One strategy scans by tenant and ID range:

```text
checkpoint = loadCheckpoint(jobId, tenantId)
batchSize = 500

loop:
    docs = readSource(
        tenantId = tenantId,
        idGreaterThan = checkpoint.lastId,
        orderByIdAscending = true,
        limit = batchSize
    )

    if docs is empty:
        stop

    for doc in docs:
        evaluateRules(doc)
        upsertFindingIfNeeded(doc)

    persistCheckpoint(docs.last.id)
```

Equivalent MongoDB query for an ID range:

```javascript
db.orders
  .find({ _id: { $gt: lastId } })
  .sort({ _id: 1 })
  .limit(500);
```

When multi-tenant, filter by `tenantId` with a matching index. Understand ID types, sort collation, and checkpoint recovery. One critical gap: already-scanned documents can mutate afterward before the pass finishes. Combine **periodic scans with CDC or overlapping scan windows**, rather than assuming an ID-checkpoint scan catches every mutation.

On a cluster, throttle scan load, shard work, and retry with backoff to avoid impacting transactional traffic. You can prioritize recently modified ranges and past offenders, while keeping an independent sweep for cold data.

## 11. Recording Findings and Classifying Severity

Detectors should emit structured **findings** with evidence rather than just log lines:

```json
{
  "findingId": "order-total:ORD-1001:v4",
  "ruleId": "ORDER_TOTAL_MATCHES_ITEMS",
  "entityType": "Order",
  "entityId": "ORD-1001",
  "observedVersion": 4,
  "severity": "HIGH",
  "detectedAt": "2026-11-14T08:10:00Z",
  "evidence": {
    "storedTotalVnd": 490000,
    "calculatedTotalVnd": 520000
  },
  "state": "OPEN"
}
```

`findingId` should be deterministic so job retries do not generate thousands of duplicate findings. Include rule/version, entity ID, observed version, severity, timestamp, minimal evidence, investigation status, owner, and repair outcome.

A lifecycle workflow:

```text
OPEN -> INVESTIGATING -> REPAIRING -> VERIFYING -> RESOLVED
          |
          +--> FALSE_POSITIVE
          |
          +--> QUARANTINED -> MANUAL_REVIEW
```

| Severity | Scenario | Priority direction |
|---|---|---|
| Critical | Permission bypass, duplicate payment with financial impact | Block exposure immediately at source/read path, alert |
| High | Paid order with anomalous total | Quarantine and reconcile supporting records |
| Medium | Projection stuck un-updated | Replay/reindex with version guards |
| Low | Cached old name within allowed window | Monitor or invalidate per SLA |

Never rank severity solely by record count: a single access-control breach can outweigh thousands of caches lagging by a few seconds.

## 12. Choosing Repairs Based on the Authoritative Source

### Case A — Projection Wrong, Source Right

If `order_search` is at version 3 while `orders` is at version 4:

1. Re-read the source document.
2. Transform into the projection schema.
3. Conditionally upsert the projection only if incoming version is newer.
4. Re-verify version and critical fields.
5. Close the finding after verification.

This case is often safe for **automated replay or rebuild** when data is complete and the mapper is trusted.

### Case B — Source Document Self-Contradictory

When `totalVnd` mismatches `items`, either an item was mis-edited, a discount applied, or historical rules differed. If financially finalized, **never auto-overwrite `totalVnd`** without verification. Reconcile payment events, invoices, and pricing policy at purchase time; in many accounting systems, the right repair is issuing an adjustment/compensating ledger entry rather than mutating historical records.

### Case C — Orphaned Reference

Before creating a dummy customer or deleting an order, check whether the customer was deleted under retention rules or missed during sync. Options include retaining historical IDs, anonymized snapshots, restoring from authoritative backups, or manual review. **Inventing a fake customer just to satisfy a join corrupts ownership.**

### Case D — Duplicate Business Keys

Determine why the duplicate happened: bad input, wrongly scoped uniqueness, or a race. Before merging or deleting records, inspect all references and history. After cleanup, add the missing constraint so duplicates cannot recur.

### Case E — Divergent Counters and Aggregations

With a complete event log and stable event IDs, recompute totals from logs, deduplicate by event ID, and swap projections at a clean checkpoint. If logs are incomplete or duplicate transactions cannot be distinguished, never claim the recomputed total is exact.

## 13. Conditional Repairs: Never Overwrite Newer Changes

A job detects an issue at version 4. Before repairing, a valid request updates the document to version 5. An unconditional repair from stale state **causes a lost update**.

Example updating a simple field **after confirming permission**, only if the order remains at the expected version:

```javascript
const result = db.orders.updateOne(
  {
    _id: "ORD-1002",
    version: 4,
    status: "PENDING"
  },
  {
    $set: {
      customerNote: "Delivery address verified"
    },
    $inc: { version: 1 }
  }
);

printjson(result);
```

If `matchedCount = 0`, never drop the version condition to force the write. Reload the latest record and re-evaluate invariants. **Compare-and-set** must execute inside the atomic operation or transaction itself, not just as a pre-read check.

The snippet above does not alter a paid order's total. Financial adjustments must follow approved workflows and accounting rules.

### Repairing Multiple Documents

One `updateOne` in MongoDB does not create a cross-document transaction. When an order and inventory must update together, use a transaction on a supported topology or an appropriate compensating workflow—handling commit failures, retries, and idempotency. Writing to MongoDB and then to Redis/search **does not** form an ACID transaction across all three stores.

## 14. Preventing Stale Events from Overwriting Newer Read Models

Suppose a projection sits at version 9 while a backfill job from an older snapshot sends version 8. Unconditional overwrites roll the read model backward.

For **full-state projections**, desired behavior:

```text
apply(event):
    current = projection.get(event.entityId)

    if current exists and current.sourceVersion >= event.version:
        return NO_OP

    projection.conditionalUpsert(
        entityId = event.entityId,
        data = transform(event.fullState),
        sourceVersion = event.version,
        onlyIfStoredVersionIsLower = true
    )
```

This is **pseudocode**, not universal syntax across NoSQL engines. In particular, reading version then writing in two separate requests **is unsafe under concurrent workers**; the check and write must be atomic or serialized per entity by a single writer.

If events carry only **deltas** (e.g., “increment by 1”), skipping late or missing versions corrupts totals. Enforce ordering, gap detection, full deduplicated replay, or rebuild from source logs. Never apply identical rules to full-state and delta streams.

### Tombstones on Deletion

If version 10 deleted a product and a v9 update arrives late, a naive projector recreates the deleted product. **Tombstones** retaining the ID and deletion version reject older events. Define tombstone TTL, ID reuse policies, and deletion propagation across caches/stores.

## 15. Idempotent Repairs, Auditing, and Quarantine

A repair job can crash after writing the fix before marking the finding done. Thus, re-running the same repair must never produce extra mutations.

Workflow:

```text
1. Claim finding via lease / worker ID
2. Re-read source and confirm current version
3. Re-verify invariant and repair authorization
4. Execute conditional write + idempotency key
5. Re-read to verify outcome
6. Persist repair audit and close finding
7. On failure: retry with backoff or escalate
```

**Leases do not replace fencing/version guards.** An old worker can resume after lease expiration once a new worker took over. Safe repairs block stale workers from mutating newer states.

Sample audit record:

```json
{
  "repairId": "repair:ORD-1001:TOTAL:v4",
  "findingId": "order-total:ORD-1001:v4",
  "entityId": "ORD-1001",
  "observedVersion": 4,
  "action": "ESCALATED_FOR_FINANCIAL_REVIEW",
  "actor": "reconciliation-worker",
  "outcome": "REQUIRES_MANUAL_APPROVAL"
}
```

Never dump raw PII or secrets into broadly readable metrics/logs. Audits should store IDs, changed fields, versions, events, actors, and minimal access-controlled evidence.

### When to Quarantine Data

**Quarantine** fits when automated repair carries high risk:

- Orders with anomalous totals: pause automated refunds/invoicing pending investigation.
- Duplicate payment transactions: block further financial side effects.
- Conflicting ACL records: block untrusted content read paths.
- Duplicate SKU records with many incoming references: prevent naive deletion from creating orphans.

Quarantine requires a reason, owner, SLA deadline, and release path. Never silently hide records from every UI in ways that cause external systems to retry infinitely.

### Dry Runs and Kill Switches

Before enabling auto-repair in production:

- Run a **dry-run** to preview how many records would change.
- Scope by tenant, rule type, version, or explicit ID allowlist.
- Add circuit breakers halting repairs if findings spike unexpectedly.
- Throttle writes to avoid overloading clusters.
- Prepare rollback/compensation and audits for irreversible actions.
- Auto-repair authoritative sources only when rules are thoroughly proven.

Rebuilding a projection from a healthy source carries vastly lower risk than mutating financial data or ownership at the source.

## 16. Fixing Root Causes So Errors Do Not Recur

| Root cause | Prevention |
|---|---|
| API accepts invalid values | API and database validation |
| Two workers overwrite the same aggregate | Conditional updates, optimistic concurrency, or transactions |
| Non-atomic multi-unit updates | Adjust aggregate boundaries, transactions, or workflows |
| Missing unique index | Clean data, then add constraint |
| Consumer processes duplicates | Event IDs, deduplication, idempotent writes |
| Out-of-order events | Version guards, per-entity ordering, gap handling |
| Dual-write to source and search | Outbox or CDC with retries and monitoring |
| Cache reloads stale state after invalidation | Versioned caches, CAS/fallback as needed |
| Projection schema change drops records | Backfill + CDC + checkpoints + reconciliation |
| Detector uses outdated business formula | Versioned rules and historical policy metadata |

After every serious incident, add a **regression test**: concurrent writes driving stock negative, reordered v8/v9 events, consumer crashes and retries, deleted-record resurrection, or pricing checks across policy versions.

## 17. Monitoring Data Quality and Repairs

Measure **error counts, age, frequency, and repair outcomes**:

| Metric | Meaning |
|---|---|
| `invariant_violations_total` by rule | Violation detections |
| `open_findings_count` by severity | Unresolved findings |
| `oldest_finding_age_seconds` | Age of oldest open finding |
| `reconciliation_scan_lag_seconds` | Job lag behind schedule |
| `source_projection_version_gap` | Version drift |
| `auto_repair_success_rate` | Rate of verified auto-repairs |
| `repair_conflict_total` | Repairs rejected due to changed version |
| `quarantined_records_count` | Records awaiting manual action |
| `false_positive_rate` | Share of non-issue findings |
| `reopened_findings_total` | Violations recurring after closure |

Never put individual `orderId` or `customerId` values in metric labels due to high cardinality and data-leak risk; keep details in the finding/audit store.

Illustrative projection SLO: **99% of changes appear within 10 seconds, and any drift exceeding 60 seconds triggers an alert**. This is not a universal NoSQL standard; real targets depend on data and risk. For access control or financial transactions, enforce stricter blocking and verification directly on decision paths.

## 18. End-to-End Reconciliation Process for an Ordering System

System has `orders` as source, `order_search` as projection, and a per-order versioned event stream. Workflow:

**Step 1 — Define rules.** Valid line items; total matches versioned pricing policy; valid state transitions; projection tracks source within thresholds.

**Step 2 — Prevent.** API validation, atomic writes within aggregates where possible; unique ID constraints and versioning.

**Step 3 — Detect.** Online write guards, event-driven consumer checks, periodic tenant/ID batch scans for missed errors.

**Step 4 — Record findings.** Include rule ID, entity ID, version, evidence, severity, and timestamp; deduplicate across rescans.

**Step 5 — Verify.** Re-read source, check historical policies, grace periods, and event logs. Do not mistake transient lag for real corruption.

**Step 6 — Decide repair.** Lagged projections reindex from source. Paid orders with wrong totals route to supporting-record review and adjustment entries; never overwrite blindly.

**Step 7 — Write safely.** CAS/transactions, idempotency, version guards; if source version changed since detection, restart verification.

**Step 8 — Verify outcome.** Re-read source and projection under matching consistency contracts; close findings only when verified and log audit records.

**Step 9 — Prevent recurrence.** Fix code, validation, mappers, or event pipelines; add concurrency tests and monitoring.

## 19. Applied Exercises

### Exercise 1 — Classify Invariants

Given five rules: unique SKU per tenant; positive item quantity; accurate order total; search index synced within 15 seconds; never return revoked documents. Classify by scope and identify which may be eventually consistent vs. which require strong protection on read/write paths.

### Exercise 2 — Find Mismatched Totals

| Order | Line items | totalVnd |
|---|---|---:|
| O1 | 2 × 100,000, 1 × 50,000 | 250,000 |
| O2 | 1 × 100,000, 3 × 50,000 | 200,000 |
| O3 | 1 × 70,000 | 70,000 |

Assuming no fees or discounts, which order is wrong? If O2 is already paid, should `totalVnd` be auto-overwritten immediately? Which evidence must be checked?

### Exercise 3 — Valid Lag or Violation?

Source advances to v12 at 10:00:00; projection is at v11 at 10:00:05 with a 10-second allowed lag. At 10:03:00 it is still v11. Design finding states from `IN_FLIGHT` to `LAG_VIOLATION` and re-verification rules.

### Exercise 4 — Conflicted Repair

A job detects an error at version 4; by repair time, the document reached v5. Write an `updateOne` filter with `version: 4` and explain how to handle `matchedCount = 0`.

### Exercise 5 — Out-of-Order Events

Projection is at v9; a worker receives full-state event v8 while another worker is about to apply v10. Describe atomic conditional upsert mechanics. If events were “increment counter” deltas instead, how would handling differ?

### Exercise 6 — Inflated Counters from Retries

Dashboard reports 1,002 payments while source logs contain 1,000 unique transactions. Propose reconciliation using event IDs, watermarks, and refund policies; how do you replay without double-counting?

### Exercise 7 — Deletion and Revocation

An internal document's view access is revoked for the `support` group, yet the search index updates slowly. Explain authoritative blocking, synchronized tombstones/ACLs, and how to test every content-reading path.

## 20. Conclusion

In NoSQL, **detecting, reconciling, and repairing rule-violating data** requires understanding both the data model and timing, versions, and authoritative sources. No scan query or auto-repair job can substitute for clearly defining **where invariants apply and what constitutes valid state**.

A reliable system prevents errors via validation and atomic writes, detects via multiple independent paths, verifies to filter out transient lag, repairs conditionally and idempotently, verifies outcomes with evidence, and monitors and eliminates root causes.

**Spotting a difference does not mean knowing which copy is wrong; knowing which copy is wrong does not mean automated repair is safe; and repairing once does not stop the system from recreating the bug.** Only a complete loop from rules to audits and recurrence prevention keeps NoSQL data trustworthy at scale.
