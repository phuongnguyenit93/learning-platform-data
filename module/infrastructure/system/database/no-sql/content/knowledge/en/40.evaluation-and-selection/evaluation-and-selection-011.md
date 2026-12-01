# Assessing Vendor Lock-in Risk and Migration Options

A business operates an ordering platform on a managed NoSQL service. Thanks to automatic replication, storage scaling, and cloud integration, a small team serves millions of requests without administering individual nodes. After a few years, costs rise, certain required regions remain unsupported, and the company considers switching providers. The team immediately discovers that while raw data can be exported, the application relies heavily on partition-key queries, global secondary indexes, conditional writes, TTL, event streams, IAM, and service-specific error semantics. **Moving data** is only part of the work; **migrating operational contracts and business behavior** determines the real risk.

The opposite mistake happens too. A team avoids every provider-specific capability hoping to "swap databases with a single config line," and builds an overly broad abstraction layer that forfeits transactions, query planner features, and native backups. The application grows complex, performance suffers, and switching databases later still forces a data model rewrite. **Reducing dependency does not mean rejecting every specialized feature**; it means choosing dependencies deliberately, understanding the value they buy, and verifying an exit path.

This lesson belongs to the **Evaluation and Selection** chapter of the **Database No SQL** module. It teaches how to identify **vendor lock-in**, score technical, operational, security, legal, and commercial risks, design an *exit strategy*, compare offline/online migrations, preserve consistency, schemas, indexes, TTL, CDC, and access controls, estimate costs, run exit drills, and make evidence-based decisions.

> **Principle:** Portability is not proven by saying "we can export JSON/CSV." It must be proven by **restoring data and recreating critical read/write paths on a target**, with the right correctness, security, operability, and RPO/RTO.

All scores, cost tables, and durations in this lesson are **hypothetical examples**. Capabilities, policies, features, and pricing of NoSQL systems change by version, vendor, region, and service tier; real projects must verify current contracts and documentation.

## 1. What is vendor lock-in?

**Vendor lock-in** is the degree to which replacing a provider or platform becomes difficult, slow, expensive, or risky because applications, data, people, and processes depend on traits specific to that system.

Dependencies extend far beyond the database engine itself:
- Query syntax and indexing capabilities.
- Data models, partition keys, and transaction boundaries.
- Consistency, replication, failover, and error semantics.
- SDKs/drivers, retry behavior, and change streams.
- Backups/PITR, restore formats, and encryption keys.
- IAM, networking, auditing, monitoring, and automation.
- Data export fees, network egress, and licensing.
- Team skills, support channels, and commercial terms.

Lock-in is a **spectrum**, not a binary yes/no label. A system that exports data easily can still be painful to leave if queries rely deeply on vendor-specific features.

## 2. Distinguish lock-in from picking the right tool

Suppose the source engine handles conditional writes exceptionally well. Using them for order idempotency can deliver strong correctness and save engineering effort.

Never jump straight to "using specialized features = bad design." Ask the right questions:
1. What business value does this feature deliver?
2. Which exact parts of the application depend directly on it?
3. Can the **business invariant** be stated as an explicit contract?
4. Can a target system satisfy it via a different mechanism?
5. What is the cost/risk of switching?
6. Is there a test proving substitutability?

**Deliberate, measured dependencies with a tested exit plan** usually beat "zero lock-in" that exists only on an architecture diagram.

## 3. Main dependency categories

| Category | Examples | Exit Impact |
|---|---|---|
| Data model | Single-table design, document nesting, partition clustering | Redesign schemas and access paths |
| API/query | Query language, filters, aggregations, pagination tokens | Rewrite code and re-verify semantics |
| Consistency | Read-after-write, CAS, transaction scope, multi-region conflicts | Risk breaking invariants |
| Operations | Managed failover, autoscaling, repair, compaction | Must build equivalent capability |
| Incremental data | Streams/CDC/outbox, checkpoints, event ordering | Online migration gets harder |
| Backup/DR | Proprietary snapshots, PITR, cross-region restore | Cannot restore directly on target |
| Security | IAM, KMS, auditing, row/tenant authorization | Missing or overly broad permissions |
| Tooling/ecosystem | SDKs, connectors, dashboards, deployment pipelines | Replace code and operational workflows |
| Commercial | Pricing units, egress, support, enterprise licenses | Migration and ongoing run costs |
| People | Operational expertise, runbooks, on-call familiarity | Lower efficiency, higher incident risk |

A solid assessment examines **every category**, not just raw data export speed.

## 4. Three broad strategies

1. **Managed acceptance:** Leverage the source's strengths while maintaining owners, a risk register, exportable data, and a fallback plan.
2. **Selective decoupling:** Isolate replaceable semantics behind domain ports, event contracts, and IaC while retaining high-leverage specialized capabilities.
3. **Migrate or build multi-platform support:** Execute migration to another engine, or support multiple backends when real needs and operational budgets justify it.

The third strategy is **not automatically superior**. Multi-cloud or dual-database setups multiply complexity, double storage costs, and invite divergence; having two providers does not create portability on its own.

## 5. Inventory dependencies along business workflows

Instead of checking "does the database support CRUD?", trace a critical flow such as placing an order:

~~~text
Client sends CreateOrder.
API authenticates tenant.
Checks idempotency key.
Checks inventory.
Conditionally writes order.
Emits OrderCreated via outbox/stream.
Reads back order by ID.
Lists tenant orders over 30 days.
Cancels order and updates status.
Saves backups, audits, and checks RPO/RTO.
~~~

Each step may tie into specific queries/indexes, transactions, IAM policies, retries, or streams. Missing even one step can yield a migration that copies data cleanly yet **breaks in real business flows**.

## 6. Separate business requirements from source APIs

Example requirement: "One checkout creates at most one order."

A source system might implement this via:
- Unique business key + conditional insert.
- Transaction writing an operation ledger.
- Atomic update within a document/partition.
- Another conditional mechanism paired with idempotent retries.

The source API is merely **one way to enforce the invariant**. The contract should specify:
- Idempotency scope (tenant, operation, key).
- Payload fingerprint.
- Behavior on retry after a lost response.
- Promised durability.
- Outcome when two concurrent requests race.
- Operation-identity retention window.

If a target achieves the exact same invariant via a different API and passes tests, you have genuine **semantic portability**.

## 7. A dependency register model

Example record:

~~~yaml
dependency:
  id: "order-idempotent-create"
  businessOwner: "checkout-team"
  providerFeature: "conditional-write-and-unique-key"
  criticality: "high"
  affectedPaths:
    - "POST /orders"
    - "checkout-worker"
  expectedSemantics:
    - "at-most-one logical order per checkout"
    - "retry with same key returns same logical result"
  alternative:
    design: "unique index plus operation ledger"
    evidence: "pending-target-integration-test"
  migrationCostClass: "medium"
  failureImpact: "duplicate-order-or-charge"
  mitigation: "idempotency-contract-tests"
~~~

This is an illustrative manifest. Each dependency needs an **owner, criticality, call sites, expected semantics, alternative design, and evidence**, rather than just "uses API X."

## 8. Measure dependency depth by usage depth

Two systems using the very same database face very different risks:

**System A**
- Stores sessions by key only.
- Can be reconstructed from upstream sources.
- Uses no cross-key transactions.
- Uses TTL purely for cache cleanup.

**System B**
- Uses conditional updates for payments.
- Relies on multiple indexes for critical APIs.
- Depends on stream ordering.
- Runs multi-record transactions.
- Performs multi-region writes.

System B is far harder to migrate because it must preserve **behavior**, not just records. Saying "90% of queries use standard APIs" misrepresents risk if the remaining 10% protect money or access control.

## 9. Non-functional criteria cannot be skipped

Before choosing a target, quantify:
- Read/write QPS and peak bursts.
- Payload sizes, data growth, and hotspot skew.
- Operation-level p95/p99 latency targets.
- Required availability and failure domains.
- Durability/consistency and transaction invariants.
- RPO/RTO and backup retention.
- Data residency, encryption, and compliance.
- Peak recovery/rebuild durations.
- Region count and tenant isolation.
- On-call headcount and required automation.

A target that "does CRUD" yet fails p99 or durability targets **is not an equivalent alternative**.

## 10. Dependency graphs expose cross-cutting lock-in points

~~~mermaid
flowchart TD
    APP["Java services"] --> SDK["Provider SDK / query API"]
    APP --> IAM["IAM / service identities"]
    SDK --> DB["NoSQL authoritative data"]
    DB --> INDEX["Index / partition model"]
    DB --> CDC["Streams / CDC"]
    DB --> BK["Backup / PITR"]
    CDC --> SEARCH["Search / analytics / cache"]
    IAM --> KEY["KMS / encryption"]
    KEY --> BK
    DEPLOY["IaC, CI/CD, monitoring"] --> DB
    DEPLOY --> IAM
    DB --> EXIT["Migration / recovery plan"]
    CDC --> EXIT
    BK --> EXIT
    KEY --> EXIT
~~~

When evaluating "can we leave this provider?", ask **which paths into `EXIT` keep working if the provider or source account becomes unreachable**.

## 11. Risk scoring: likelihood and impact

A simple formula:

\[
R_i=P_i\times I_i
\]

Where:
- \(P_i\): likelihood score, e.g. 1–5.
- \(I_i\): business impact score, e.g. 1–5.

If adding **detectability or recoverability**, track them separately instead of multiplying arbitrary scales and calling the product real probability.

Example:

| Risk | P (1–5) | I (1–5) | Score | Missing Evidence |
|---|---:|---:|---:|---|
| Read cost spikes after workload shift | 3 | 3 | 9 | Query-mix cost simulation |
| Cannot restore backup in DR region | 2 | 5 | 10 | Restore drill with KMS role |
| Target lacks checkout atomicity | 3 | 5 | 15 | Concurrency/fault tests |
| CDC connector retention expires mid-migration | 4 | 4 | 16 | Throughput/retention test |
| Vendor deprecates a relied-upon feature | 2 | 4 | 8 | Contract, lifecycle, fallback |

**Scores prioritize investigation—they are not measured loss probabilities.** A rare failure causing data loss may outrank a higher-scoring minor nuisance.

## 12. Evidence confidence is a required column

Two rows might both score 12, yet:
- Row A was verified via a real restore drill.
- Row B came from a sales slide deck.

Record:
- Evidence type: test, documentation, contract, estimate.
- Evidence date and software version.
- Confidence: high/medium/low.
- Verification owner.
- Re-evaluation date.
- Conditions invalidating the conclusion.

Never use precise-looking scorecards to mask the fact that **nobody tested the target engine/version**.

## 13. Select targets by real access paths

Example queries:
1. Get order by `(tenantId, orderId)`.
2. List orders by tenant and `createdAt DESC`.
3. Filter pending orders by status and time range.
4. Lookup by unique `externalCheckoutId`.
5. Conditional update guarded by `revision`.
6. Export tenant data by period.

For each query, document:
- Partition/index path on source.
- Planned path/query plan on target.
- Selectivity, hotspots, and cardinality.
- Read consistency requirement.
- QPS, p99, egress, and cost.
- Pagination/sorting semantics.
- Index build and maintenance overhead.

**NoSQL data models are shaped by queries.** Dumping documents verbatim without redesigning indexes and partitions is not a finished migration.

## 14. Query portability is often the costliest piece

Differences often hide in:
- Key/partition lookups vs. arbitrary filters.
- Aggregation pipelines, joins, and graph traversals.
- Compound indexes, GSI/LSI, and secondary index limits.
- Sort order and collation.
- Offset, cursor, or opaque token pagination.
- Null/missing field semantics.
- Full-text/search/geospatial features.
- Transaction and read semantics.

Never treat matching `getById` syntax as proof of 1:1 query portability. A target API may **return the exact same result while forcing a full scan**, blowing up latency and cost.

## 15. Data models often need structural transformation

Access-pattern-optimized source record:

~~~json
{
  "pk": "TENANT#t7",
  "sk": "ORDER#o101",
  "entityType": "ORDER",
  "status": "PAID",
  "createdAt": "2026-11-14T10:00:00Z"
}
~~~

Target document model:

~~~json
{
  "_id": "t7:o101",
  "tenantId": "t7",
  "orderId": "o101",
  "status": "PAID",
  "createdAt": "2026-11-14T10:00:00Z",
  "schemaVersion": 2,
  "revision": 12
}
~~~

Migration is more than renaming `pk` to `_id`. Redesign:
- Uniqueness and tenant scope.
- Indexes by tenant/time.
- Lookups by `externalCheckoutId`.
- TTL/retention.
- Versioning/conditional updates.
- Transaction grouping.
- Event/outbox schemas.

**Data portability is semantic transformation**, not merely reformatting JSON.

## 16. Do not mistake "schema-less" for an undefined contract

Document stores offer flexibility, yet business contracts still dictate:
- Field names and types.
- Required/optional/nullable fields.
- Schema versioning.
- Money and timestamp precision.
- Array/nested layouts.
- Indexes and uniqueness.
- Validators and authorization.
- TTL and deletion semantics.

When changing engines, verify **where schema validation lives**: database, application, or both. Where the source enforced constraints and the target relies on convention, add explicit boundary guards backed by integration tests.

## 17. Numeric, timestamp, and null types are frequent failure points

One engine uses BSON Int64/Decimal128 while another uses generic Number attributes; Java serializers can silently coerce types.

Test explicitly:
- Money stored in integer minor units or defined decimal types.
- Integer overflow and decimal precision.
- Timezones and timestamp precision.
- Missing vs. `null` vs. empty values.
- Unknown enum values.
- Unicode normalization and collation.
- Binary payload/attachment encoding.
- TTL expiration timestamps.
- Negative zero or floating-point `NaN` if inputs can produce them.

A migration with identical row counts that misrounds money **still fails correctness**.

## 18. Consistency contracts must be written as scenarios

Never write only "source strong, target eventual." Specify:

~~~text
After POST /orders returns success:
  GET /orders/{id} in the same session must observe the order.

After conditional update advances revision 7 -> 8:
  no subsequent writer may commit based on revision 7.

After confirmed account DELETE:
  no read path may resurrect stale data in violation of policy.
~~~

Source and target may achieve these via different APIs, read/write concerns, or architectures. **Test real operation histories**, especially failovers, retries, and replica reads.

## 19. Transactions and atomicity differ across NoSQL systems

Some engines support multi-document/item transactions under specific limits; others restrict atomicity to a single key/partition and require sagas/outboxes for multi-step work.

Evaluate:
- Actual atomic boundary.
- Isolation levels and permitted anomalies.
- Conflict detection and retries.
- Transaction size and duration limits.
- Cross-region transaction semantics.
- Behavior when a commit response is lost.
- Cost and latency under load.

If the source allows cluster-wide checkout transactions while the target is atomic per partition, you may need to **regroup data or redesign workflows**, not just swap drivers.

## 20. Conditional writes are contracts, not syntax

Examples:

~~~text
CREATE order only if operationId does not exist.
UPDATE order only if revision == expectedRevision.
DELETE only if owner/tenant matches trusted identity.
```

When migrating from source to target:
- Check where atomic conditions are evaluated.
- Is uniqueness enforced concurrently?
- Can callers distinguish conflicts from timeouts?
- Are retries with the same `operationId` idempotent?
- Is the committed result persisted for duplicate checks?
- Could client reconnects trigger duplicate side effects?

Run this test suite **before copying data**, since bugs here affect money, inventory, and access control.

## 21. Evaluate migration across both state and events

Data at rest is only **state**. On a live write-heavy system, correct migration also requires **change history**.

Common sources include:
- Database-native CDC/change streams.
- Transactional outboxes in the application/source.
- Supported transaction-log/managed replication tools.
- Domain event logs with complete coverage.
- Snapshots + reconciliation if no complete stream exists.

Never treat application logs, Redis keyspace notifications, or short-retention streams as **default proof of every write**. Verify engine semantics for deletes/TTL, ordering, replay, and checkpoints.

## 22. Snapshots and CDC must join cleanly at a watermark

~~~mermaid
flowchart LR
    CLIENT["Application writes"] --> S["Source authoritative"]
    S --> SNAP["Consistent snapshot at L0"]
    S --> CDC["Capture changes after L0"]
    SNAP --> APPLY["Transform + backfill"]
    CDC --> IDEMP["Idempotent incremental apply"]
    APPLY --> T["Target"]
    IDEMP --> T
    T --> VERIFY["Compare at common watermark"]
    S --> GATE["Final write barrier Lc"]
    GATE --> VERIFY
    VERIFY --> CUT{"GO cutover?"}
    CUT -->|"Yes"| ROUTE["Fence old writer / route to target"]
    CUT -->|"No"| FIX["Repair or NO-GO"]
~~~

`L0` and `Lc` are **source-contract watermarks**, not necessarily wall-clock timestamps or counters. An opaque resume token cannot automatically serve as a cross-shard comparable version.

## 23. The bug of starting CDC too late

~~~text
10:00 Snapshot starts.
10:03 Order A transitions to PAID.
11:00 Backfill finishes.
11:01 CDC is finally enabled.
```

The 10:03 transition can be lost if the snapshot read A beforehand.

Correct approaches:
- Engine-supported consistent snapshot pinned to a log position.
- Start capture early enough, then backfill with version-aware apply.
- Or a brief write gate paired with provable reconciliation.

**Two close wall-clock times do not create a lossless handoff.**

## 24. Snapshot vs. CDC race condition

~~~text
T0: Backfill reads order v5.
T1: Source updates order -> v6.
T2: CDC applies v6 to target.
T3: Backfill UPSERTs v5, overwriting v6.
```

Blind overwrites send the target backward in time.

An apply contract:

~~~text
If incoming.sourceVersion > target.sourceVersion:
    conditional upsert incoming.
Else:
    ignore as stale/duplicate.
```

This guard must execute **atomically per key/aggregate**. Unprotected read-then-write races on the target. If the source lacks reliable per-key versions, favor serialized protocols or proper checkpoint/locking barriers.

## 25. Delete resurrection is a critical bug

~~~text
Backfill reads existing document.
Source DELETEs it.
CDC applies DELETE on target.
Backfill UPSERTs stale document after DELETE.
```

A **tombstone carrying source delete version** or stream-then-snapshot ordering rejects stale upserts.

Distinguish:
- Hard deletes.
- Soft deletes.
- TTL expirations.
- Privacy purges.
- Background compaction.
- Legitimate re-creation under a new generation.

Do not expire tombstones too early while backfill or old clients can still replay stale writes. For privacy deletions, migration must never resurrect legitimately erased records.

## 26. Never reset TTL when copying records

Example:
~~~text
Cache/session record expires at 12:00.
Copied to target at 11:30.
Target sets a 2-hour TTL from copy time.
```

Now the record survives until 13:30 instead of 12:00—a serious bug if TTL enforces session security or legal retention.

Propagate **absolute `expiresAt` or computed remaining TTL from an authoritative clock** per target semantics; account for clock skew and already-expired records. Never assume every engine emits TTL events like user `DELETE`s.

## 27. At-least-once delivery and idempotent apply

A CDC relay can:
1. Read an event.
2. Write the target successfully.
3. Crash before saving its checkpoint.
4. Restart and re-apply the same event.

Setting `status` guarded by version is safer than incrementing `balance`, yet downstream side effects still matter.

Require:
- Stable event IDs.
- Deduplication/inbox or versioned upserts.
- Checkpointing only after durable target commit.
- Bounded retries with dead-letter queues and reconciliation.
- Per-key ordering where required.
- Never promise exactly-once semantics across two independent stores without real coordination.

## 28. Data volume and backlog expose timeline risk

Let:
- \(D\): bytes requiring backfill.
- \(b\): effective copy throughput in bytes/s.
- \(\lambda\): incoming event rate in events/s.
- \(\mu\): target apply rate in events/s.

Rough estimate:

\[
T_{\text{backfill}}\approx D/b
\]

If \(\lambda>\mu\), backlog grows roughly at \((\lambda-\mu)t\), before accounting for payload sizes and bursts.

Hypothetical example:
- Data: 12 TB.
- Effective throughput: 100 MB/s.
- 24 hours has just over 86,000 seconds.

Even ideal copy duration exceeds a full day before adding indexes, throttling, retries, parity checks, and cutover. If source CDC retention is shorter than that window, redesign the plan—**do not simply hope it runs faster**.

## 29. Migration RPO/RTO goes beyond raw copy completion

**RPO**: acceptable data loss window per recovery/cutover contract.

**RTO**: time to restore business service to agreed SLA levels.

Live migrations must also track:
- Write-gate duration.
- Time to CDC catch-up.
- Time to index rebuild.
- Time to safe route cutover.
- Time to SLO stabilization.
- Time to rollback/rollforward.
- Acceptable read staleness.
- Maximum projection lag.

"100% bytes copied" says nothing about **RPO/RTO or correctness of live writes**.

## 30. Real cost model for leaving a vendor

Rough framework:

\[
C_{\text{exit}} =
C_{\text{export}} +
C_{\text{network}} +
C_{\text{target-build}} +
C_{\text{dual-run}} +
C_{\text{engineering}} +
C_{\text{verification}} +
C_{\text{risk}} +
C_{\text{retirement}}
\]

Where:
- Export/egress varies by storage tier, region, and service.
- Target ingestion triggers read/write IOPS, index builds, and storage.
- Dual-run pays for both source and target simultaneously.
- Engineering covers query/schema/SDK rewrites.
- Verification covers correctness and load testing.
- Risk budgets separately for contingencies and expected incident impact.
- Retirement covers deleting staging data, revoking keys/permissions, and compliance retention.

Never treat this formula as a price quote. Fetch actual rates, quotas, fees, and terms from official pricing and contracts at decision time.

## 31. Egress and data gravity

Data gravity describes the cost and inertia pulling surrounding systems toward large datasets:
- Search, analytics, fraud detection.
- CDC consumers.
- Object-storage backups.
- Streaming/message brokers.
- BI/ETL pipelines.
- Regional services needing low latency.

Moving a primary database can leave half your queries traversing clouds or regions, raising:
- Network latency.
- Egress bills.
- Cross-region transfer.
- Operational blast radius.
- Data residency risk.

**Counting primary table bytes is far too narrow**: audit derived stores, retention copies, backups, and ongoing sync streams.

## 32. TCO, not just per-request pricing

**Total Cost of Ownership (TCO)** should span:
- Compute/storage/IOPS/read-write units.
- Provisioned capacity or autoscaling.
- Backups/PITR, snapshots, replicas.
- Streaming and egress.
- Logging/monitoring/alerting.
- Support/licenses.
- Operations staffing/incident response.
- Incidents, downtime, migration/DR drills.
- Scaling overhead and switching risks.

A self-managed engine may have low software licensing fees while requiring DBA on-call, patching, repairs, and DR drills. A managed service charges higher unit usage while absorbing part of that burden. Compare at **equivalent SLA/SLO and data protection guarantees**.

## 33. Illustrative cost scenario table

| Hypothetical Scenario | Source Monthly | Target Monthly | One-Time Migration | Risks Requiring Verification |
|---|---:|---:|---:|---|
| Keep & optimize source | 100 units | — | 8 units | Future scaling/pricing shifts |
| Full migration | 100 pre-cutover | 75 post-cutover | 320 units | Semantics and payback horizon |
| Long-term hybrid | 70 | 55 | 180 units | Sync complexity, running two engines |

Figures use **hypothetical units**, not USD or any vendor price sheet. Under full migration, post-cutover monthly savings are \(100-75=25\) units/month; simple payback is \(320/25=12.8\) months, **excluding dual-run, downtime risk, contingencies, and load shifts**.

Never pick a target solely because simple math promises fast payback before proving business invariants hold.

## 34. Opportunity cost of avoiding all lock-in

A team builds its own:
- Failover scheduler.
- Replication layer.
- Backup and PITR pipeline.
- Encryption key rotation.
- Autoscaling controller.
- Auditing layer.
- Global routing.

just to avoid managed cloud services.

This can create **lock-in to custom in-house tooling** with a far heavier maintenance bill. Evaluate:
- Team ability to build and maintain it.
- On-call load and onboarding/training.
- Regular recovery drills.
- Total engineering spend.
- Security posture and long-term support.

The aim is **optimizing long-term optionality**, not maximizing custom DIY infrastructure.

## 35. Commercial and legal dependencies

Review in documentation and contracts:
- Data ownership and export rights.
- Export formats, tooling, and vendor support levels.
- Data residency and geographic storage bounds.
- SLAs, service credits, exclusions, and escalation paths.
- Termination notice, renewals, and price-change terms.
- Feature/service deprecation notices and lifecycles.
- Licensing terms for self-managed deployments or forks.
- Deletion obligations, proof of erasure, and evidence retention.
- Industry/regional audit and compliance attestations.
- Portability of backups and encryption keys across trust boundaries.

Never assume an **open-source license** eliminates support, operational, managed-service, or data constraints. Specific legal obligations require qualified legal review.

## 36. Exit plans must be built before a crisis

Waiting to figure out exports until:
- Prices jump unexpectedly.
- License terms change.
- A region suffers major disruption.
- Contracts expire.
- A relied-upon feature gets deprecated.

leaves too little time to validate safely. A sound exit strategy includes:
1. Inventory of data and critical workloads.
2. Contractual/provider constraints.
3. Exportable data paths and integrity checks.
4. Schema/index/query/invariant mappings.
5. Candidate targets and their limitations.
6. Estimated duration, budget, and staffing.
7. Migration and rollback playbooks.
8. Quantitative triggers specifying when to start.
9. Owners, approvals, drills, and review cadence.

**An exit plan is a living operational document**, not a bullet saying "run a migration tool if needed."

## 37. Contingency when the source vendor is unreachable

A strategy assuming live source APIs fails if the source region goes dark or the account is locked.

Plan for:
- Independent backup copies and catalogs.
- Decryption via an independent recovery principal.
- Saved schema, index, and IaC revisions.
- Accessible compatible drivers and restore tools.
- Snapshot/archived log continuity.
- Cross-account/cross-region access permissions.
- Isolated environment spin-up runbook.
- Clear offline-backup recovery limits: RPO may degrade to backup intervals.

**Live migration and disaster recovery are separate plans.** If the source is gone, no CDC stream can carry updates to cutover.

## 38. Data exports need manifests

Illustrative manifest:

~~~yaml
export:
  id: "orders-exit-2026-11"
  sourceEngine: "documented-source"
  sourceVersion: "recorded-version"
  sourceScope:
    collections: ["orders", "order-operations"]
  consistencyPoint: "source-supported-snapshot-ref"
  dataFormat: "canonical-json-lines-v2"
  files:
    - name: "orders-part-001"
      bytes: 148000000
      checksum: "sha256-opaque-digest"
  schemaRevision: "git-revision"
  indexRevision: "indexes-v9"
  transformRevision: "transform-commit"
  encryption:
    mode: "approved-transport-and-at-rest"
    keyReference: "kms-key-id"
  access:
    exportPrincipal: "approved-migration-role"
  checkpointReference: "source-stream-position-if-supported"
~~~

Keep raw secrets and customer PII out of manifests. A `consistencyPoint` must map to a genuine source consistency mechanism—never slap down an arbitrary timestamp and call it a consistent snapshot.

## 39. Proprietary backups vs. logical portability

Engine-native snapshots restore fast onto a **matching engine and compatible version**, yet cannot be read by a different database. Logical exports (JSONL, Avro, Parquet, or schema-tagged formats) travel more easily, though they:
- Risk losing types/precision if encoded carelessly.
- Omit indexes, validators, and DB roles.
- May lack cluster-wide atomic consistency points.
- Require careful binary/large-object handling.
- Incur scan and transformation overhead.
- May miss concurrent CDC mutations.

Strong plans sometimes maintain **both native backups for DR and logical exports for vendor exit**.

## 40. Encryption keys and restore permissions are real constraints

Copying encrypted backups to a new provider while still relying on the old KMS key leaves blockers:
- Does that key ID still exist?
- Can the recovery principal decrypt with it?
- Can data be re-encrypted/rewrapped into the new boundary?
- Do KMS policies and network paths permit access?
- Does key rotation preserve decryption of older backups?
- Can you restore if the source region/account is down?

**Possessing encrypted bytes does not prove you can recover usable data.** Never work around key boundaries by embedding raw private keys or tokens in migration scripts or docs.

## 41. Migrate permissions, not just data

Reconcile:
- User and service identities.
- Database roles, ACLs, and resource policies.
- Tenant authorization boundaries.
- Backup/restore and KMS permissions.
- TLS/mTLS trust stores.
- Network policies.
- Audit log retention and access.
- Privileged admin/break-glass access.
- Data classification and retention rules.

A target where every service gets admin rights "to make it work" is a **failed security migration**, even with 100% row parity. Test both allowed operations and denied cross-tenant accesses.

## 42. Managing schemas and indexes during migration

Before bulk loading:
- Create or schedule indexes per tested build strategy.
- Verify uniqueness, collation, and partial-index semantics.
- Configure validators and schema contracts.
- Handle legacy document versions.
- Enforce tenant uniqueness.
- Pace index builds/backfills so they do not overwhelm the target.
- Define which states block cutover.

A unique index build can fail if source data contains duplicates allowed under a different source scope; resolve those via **business cleanup workflows**, never silently drop the constraint.

## 43. Offline migration: when does it fit?

Offline playbook:

~~~text
Preflight + backup.
Stop/quiesce all writers.
Take consistent snapshot.
Export/transform/import.
Rebuild indexes/permissions.
Validate.
Switch reads/writes.
Resume traffic.
```

Fits when:
- Data volume is modest.
- A maintenance window is acceptable.
- RPO/RTO and downtime align with the window.
- No hidden batch writers bypass quiescing.
- The target builds quickly.
- Operational risk of online CDC exceeds planned downtime risk.

Pros: simpler cutover protocol. Cons: downtime grows with data size, index rebuilds, and validation. Never dismiss offline migration as "unprofessional" when it satisfies business constraints with far higher verifiability.

## 44. Online migration: snapshot plus CDC

~~~text
S authoritative and continues accepting writes.
Start capture at reliable watermark L0.
Run controlled snapshot backfill.
Apply incremental changes (idempotently).
Reconcile at common watermark.
Write gate / drain in-flight work.
Apply up to barrier Lc.
Verify and switch authority to T.
```

Fits when long downtime is unacceptable, at higher operational cost:
- Running two clusters concurrently.
- Operating backfill/CDC pipelines.
- Managing source log retention windows.
- Preventing duplicates, out-of-order writes, and delete resurrection.
- Running parity checks and incident runbooks.
- Fencing source writes at cutover.

**Online does not automatically mean lower risk**; it converts downtime into synchronization complexity.

## 45. Dual-write is a conditional option

An application writes to both source S and target T:

| S | T | Problem |
|---|---|---|
| Success | Success | Possibly aligned for this single op |
| Success | Fail | Target misses event |
| Fail | Success | Target holds uncommitted effect |
| Timeout | Success | Source outcome UNKNOWN |
| Success | Timeout | Target outcome UNKNOWN |

Two independent commits are never atomic via `Promise.all` or Java futures. While S stays authoritative, a safer pattern writes **business state + transactional outbox in S** inside one supported atomic boundary, then relays idempotently with retries to T.

Use true dual-write only with:
- A complete failure matrix and reconciliation protocol.
- Clear per-key authority rules.
- Explicit deduplication/versioning policies.
- Tested cross-store correctness.
- Documented rollback/rollforward plans.

## 46. Anti-corruption layers selectively decouple internals

Example domain port:

~~~java
interface OrderStore {
    OrderView get(String tenantId, String orderId);

    CreateResult createIfAbsent(
        VerifiedTenant tenant,
        String operationId,
        OrderDraft draft
    );

    UpdateResult updateIfRevision(
        VerifiedTenant tenant,
        String orderId,
        long expectedRevision,
        OrderPatch patch
    );

    Page<OrderView> listByCreatedAt(
        VerifiedTenant tenant,
        Instant from,
        Instant to,
        PageCursor cursor
    );
}
~~~

This is an **illustrative contract**, not a complete Java API. Still missing and needed:
- Consistency and durability per method.
- `UNKNOWN` outcome/error handling.
- Pagination cursor scope and expiration.
- Transaction isolation rules.
- Idempotency retention windows.
- Maximum page size.
- Error reporting when a backend cannot uphold a semantic guarantee.

Never build a `GenericRepository<T>` with `save/findAll` and pretend all NoSQL stores behave identically. **Domain-specific ports beat leaky abstractions that hide critical correctness rules.**

## 47. Separate domain errors from provider exceptions

A domain service should distinguish:
- `AlreadyExists` / `IdempotencyConflict`.
- `RevisionMismatch`.
- `NotAuthorized`.
- `ValidationRejected`.
- `RateLimited`.
- `TransientUnavailable`.
- `OutcomeUnknown`.

Adapters translate provider exceptions into that contract. Rules:
- Never treat every timeout as a rollback.
- Never treat every conditional conflict as a safe replay.
- Never retry validation failures indefinitely.
- Never drop event/retry keys across backend swaps.

Preserve **UNKNOWN** whenever commit outcome is uncertain—changing vendors never eliminates distributed-systems ambiguity.

## 48. Validate migration choices via proof of concept

A meaningful PoC runs **real business operations**, not tutorial CRUD:
1. Target data models and indexes matching the query inventory.
2. Java services calling target adapters.
3. Idempotent creates and conditional updates.
4. Read-after-write/consistency validation.
5. Mixed-version schemas and legacy documents.
6. Bulk import/backfill and CDC replay.
7. `DELETE`/TTL, retries, timeouts, and failover.
8. Tenant authorization and KMS/access checks.
9. Backup and restore into an isolated environment.
10. Performance and cost under production-like load.

Importing 10,000 rows and timing `GET by ID` proves almost nothing about real substitutability.

## 49. Capability matrix: NoSQL system examples

| System | Migration Factors to Evaluate | Do Not Assume Automatically |
|---|---|---|
| **MongoDB** | Documents/BSON, indexes/validators, aggregation, write/read concern, transactions, Change Streams | Every deployment supports identical backup/audit/CDC |
| **DynamoDB** | Partition/sort key design, secondary indexes, conditional writes/transactions, Streams, IAM/PITR | Live `Scan` is a table-wide consistent snapshot; IAM moves with exports |
| **Cassandra** | Partition/clustering model, keyspace RF, consistency levels, LWT, tombstones/TTL, CDC tooling | Ad-hoc joins/queries or a single globally ordered changelog |
| **Redis** | Key types, TTL, Lua/transactions, Cluster slots, persistence, memory/eviction | Keyspace notifications are durable CDC; cache usage equals authoritative storage |
| **CouchDB** | Document revisions, conflicts, replication, design docs, `_changes`, delete/purge | Revision IDs and `_changes` sequences serve as global business versions |

Capabilities depend heavily on **version, configuration, edition, managed tier, and workload**. Use the table to generate verification questions, never as a substitute for vendor testing.

## 50. Example: migrating a DynamoDB-style model to MongoDB

Source structure:
~~~text
PK = TENANT#t7
SK = ORDER#o101
GSI1: status and timestamp.
Conditional Put/Update.
Streams for projections.
```

Proposed target indexes:
~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true, name: "tenant_order_unique" }
);

db.orders.createIndex(
  { tenantId: 1, createdAt: -1 },
  { name: "tenant_created_at" }
);

db.orders.createIndex(
  { tenantId: 1, lifecycle: 1, createdAt: -1 },
  { name: "tenant_status_created_at" }
);
~~~

This is an **illustrative sketch** before checking cardinality, selectivity, sharded unique-index constraints, or real load. Decisions required:
- How do PK/SK map to document IDs?
- How does GSI pagination translate?
- How do conditional writes translate into version-checked filters?
- Do Change Streams or outboxes replace DynamoDB Streams?
- Are TTL and transaction semantics preserved?
- How does source IAM map into DB roles and application authz?

A raw JSON import answers none of these questions.

## 51. Example: migrating documents to Cassandra

Source collection supports:
~~~text
Find orders by any combination of tenant, status, amount, time.
```

Moving to wide-column requires pinning **exact query paths first**. You may need separate tables:
~~~text
orders_by_tenant_and_day
orders_by_tenant_and_status
orders_by_id
```

These tables denormalize data and require consistent update workflows. Trade-offs:
- One business write becomes multiple physical writes.
- Repair/reconciliation grows more complex.
- Cross-partition atomicity limits differ.
- TTL/tombstones must be modeled carefully.
- Indexes and query planning differ.
- Read paths and cost models change.

**Never dump a collection into a single Cassandra table expecting arbitrary ad-hoc filtering.**

## 52. Example: migrating Redis as cache vs. authoritative store

When Redis is a cache-aside layer:
- State can be rebuilt from an authoritative store.
- Protect key namespaces, TTLs, serialization, and cache invalidation.
- Bounded cold cutover or pre-warming may work.
- Measure cache-miss storm impact.

When Redis holds sole sessions/counters/queues:
- Keys cannot simply be dropped.
- Require RPO/RTO, persistence, and replication guarantees.
- `INCR`, queue ordering, scripts, and transaction semantics must be faithfully replaced.
- Failover or duplicate replies can corrupt counts.
- Test idempotency and delivery semantics thoroughly.

**The same database technology carries wildly different exit risk depending on whether it is authoritative or derived.**

## 53. Open-source engines do not guarantee zero lock-in

Self-managed systems still bind you to:
- Storage formats and version upgrade paths.
- Repair and compaction tooling.
- Driver protocols and extensions.
- Third-party plugins.
- Specialized operational knowledge.
- Monitoring and backup stacks.
- Security patching cadence.
- Commercial licenses on certain extensions.

Assess **maintainability, upgrades, team hiring/replacement, and restore reliability**, not just source-code availability. Vendor lock-in can easily become **operational lock-in**.

## 54. Multi-cloud is no magic risk-eraser

Running active-active across two different cloud services introduces:
- Conflicting conflict-resolution rules.
- Cross-region latency.
- Distributed coordination overhead.
- Duplicate writes/events.
- Divergent schemas and indexes.
- Ongoing cross-cloud egress bills.
- Availability/consistency degradation if one cloud drops.
- Doubled security/IAM and incident surfaces.

A leaner strategy may be **one authoritative source + independent backups/restore drills + tested exit adapters**, if it already meets business RPO/RTO and resilience targets.

## 55. Layered exit readiness without rushing migration

Organize investment across layers:
1. **Data portability:** canonical exports, schemas, and key references.
2. **Application portability:** domain contracts, adapters, contract tests.
3. **Operational portability:** IaC, observability, backup/restore runbooks.
4. **Security portability:** roles, tenant authz, KMS/TLS policy mappings.
5. **Migration readiness:** PoCs, CDC designs, cost/quorum gates.
6. **Commercial readiness:** contract terms, notice periods, budgets/capacity.

Prioritize layers from the risk register—you do not always need live cross-provider replication running 24/7.

## 56. Weighted selection workflow

Illustrative scoring of **fit/capability**, scale 1–5 (5 = best):

| Criterion | Weight | Option A | Option B |
|---|---:|---:|---:|
| Meets business invariants | 30% | 5 | 4 |
| Exit/portability readiness | 20% | 2 | 4 |
| Operations/SLO | 15% | 5 | 3 |
| Projected TCO | 15% | 3 | 4 |
| Security/compliance | 10% | 5 | 4 |
| Team skills and ecosystem | 10% | 4 | 3 |
| **Weighted total** | **100%** | **4.00** | **3.75** |

Calculation for A:
\[
0.30(5)+0.20(2)+0.15(5)+0.15(3)+0.10(5)+0.10(4)=4.00
\]

Calculation for B:
\[
0.30(4)+0.20(4)+0.15(3)+0.15(4)+0.10(4)+0.10(3)=3.75
\]

Here A wins overall despite lower portability. Yet **weighted totals never override mandatory gates**: if Option B breaks payment invariants, B is disqualified for that workload regardless of other scores.

## 57. Sensitivity analysis before locking the decision

Giving portability a 20% weight is a business judgment, not a constant of nature. Test:
- What if egress prices double?
- What if data grows 3×?
- What if the support team shrinks by half?
- What if latency SLOs tighten?
- What if a second Region becomes mandatory?
- What if new data-residency regulations apply?
- What if a vendor deprecates a relied-upon feature?

If a winner holds only under narrow assumptions, document **sensitivity and re-evaluation triggers** rather than treating the decision as permanent.

## 58. Migration decision gate

~~~mermaid
flowchart TD
    A["Assess lock-in and triggers"] --> B["Inventory semantics / cost / contracts"]
    B --> C{"Does a target meet hard requirements?"}
    C -->|"No"| ALT["Optimize source / decouple / investigate further"]
    C -->|"Yes"| POC["Proof of concept + compatibility tests"]
    POC --> D{"Correctness/security/performance pass?"}
    D -->|"No"| ALT
    D -->|"Yes"| PLAN["Backup + migration + rollback plan"]
    PLAN --> E{"Rehearsal and RPO/RTO pass?"}
    E -->|"No"| ALT
    E -->|"Yes"| GO["Controlled rollout / cutover"]
    GO --> POST["Monitor + reconcile + retire source"]
~~~

An evidence-backed NO-GO is a **successful evaluation outcome**, not project-management failure—it stops teams from migrating on unproven assumptions.

## 59. Canary and shadow reads

Before cutover:
- Serve responses strictly from the source.
- Shadow-read the target for safe read subsets.
- Compare business values against the source at aligned versions/watermarks where possible.
- Track mismatches, p99, query plans, and security behavior.
- Never allow shadow traffic to mutate state.
- Keep raw PII out of diff logs.

If the source is read at \(t_1\) and the target at \(t_2\) under active CDC, mismatches can stem from **normal replication lag**, not corruption. Classify diffs by source version and time window.

Canary **writes** carry far greater risk since they split write authority per tenant/key; use them only with strict routing/fencing and verified rollback.

## 60. Cutover: transferring write authority, not just DNS

Procedure:
1. Stop/fence old writers at a common control point.
2. Drain in-flight requests and verify commit outcomes.
3. Record the final source barrier watermark.
4. Apply all CDC events up to that barrier.
5. Reconcile counts, checksums, and business invariants.
6. Rotate routing and credentials under a managed epoch.
7. Enable canary writes on the target.
8. Ramp traffic while monitoring errors, lag, and p99.
9. Lock the old source read-only per policy.
10. Audit cutover sign-off and exact timestamp.

Flipping DNS alone will not stop batch jobs or pooled connections from writing to the old source. **Post-cutover source writes must be blocked and alerted**, or the two databases diverge.

## 61. Pre-cutover vs. post-cutover rollback

**Before cutover**, while the target has accepted no authoritative business writes, you can usually halt migration and keep the source authoritative.

**After cutover**, the target holds new live writes. Returning to the old source requires:
- Reverse CDC/outbox coverage.
- Reversible transformations or controlled reconciliation.
- Duplicate/conflict handling.
- `DELETE`/TTL/tombstone handling.
- Reconciliation of external side effects.
- A fresh backup of the target.
- A fresh write fence before flipping authority back.

If transformations dropped information or no reverse feed exists, **rollback is not "revert the connection string."** You may have to roll forward on the target or reconcile through a dedicated recovery process.

## 62. Do not confuse "leaving a vendor" with "deleting source data immediately"

After cutover:
- Confirm target backups/PITR and restore tests pass.
- Verify event consumers, search, and indexes caught up.
- Revoke migration credentials.
- Retain audit evidence per policy.
- Monitor for stray write attempts to the old source.
- Enforce retention, legal holds, and privacy erasure requests.
- Clean up staging, temporary exports, and PII-containing logs.
- Decommission resources and contracts on schedule.
- Confirm deletion across snapshots and replicas per policy.

Deleting the source too soon destroys forensic investigation capability and un-reconciled events. Keeping it forever piles up cost, attack surface, and privacy liability. Follow an **owner-led retirement schedule**.

## 63. Portability requires periodic exit drills

An exit drill need not migrate full production. You can:
1. Pick a synthetic dataset or approved subset.
2. Export in the defined format and schema.
3. Verify checksums and manifests.
4. Provision an isolated target via IaC.
5. Recreate indexes, validators, and roles.
6. Restore using the recovery identity.
7. Run critical queries and conditional writes.
8. Test CDC/replay over a sample window.
9. Measure time-to-service and cost.
10. Log blockers and update the risk register.

Re-run exit drills after major schema, query, KMS, or provider feature changes. **An unrehearsed exit plan is only a hypothesis.**

## 64. Metrics tracking vendor dependency and exit readiness

| Metric | Question |
|---|---|
| `provider_specific_api_paths` | How many flows depend directly on vendor-specific APIs? |
| `critical_dependencies_without_alternative` | Which risks lack a backup design? |
| `unverified_consistency_contracts` | Which invariants remain untested on targets? |
| `last_verified_export_age` | How long since the last export test? |
| `last_verified_restore_age` | How long since the last restore drill? |
| `export_completion_time` | At current size, how long does export take? |
| `cdc_retention_headroom` | Does source log retention outlast backfill/outages? |
| `target_reconciliation_mismatch_count` | Does target data diverge? |
| `rollback_readiness` | Is there a verified return path? |
| `target_p99_and_error_rate` | Does the target meet SLOs? |
| `schema_config_permission_drift` | Have metadata or permissions drifted? |
| `projected_egress_and_dual_run_cost` | Does migration exceed budget? |
| `exit_drill_blockers_open` | Are any drill blockers still unresolved? |
| `source_writes_after_cutover` | Are writers bypassing fencing? |

Never attach raw user or tenant IDs as arbitrary metric labels. Keep contract and cost evidence properly access-controlled and current.

## 65. Runbook: vendor raises prices or changes terms

1. Verify the notice, effective date, and contract clauses.
2. Establish a workload/cost baseline rather than reacting only to total invoice size.
3. Check source optimization options: indexes, caching, access patterns, reserved capacity.
4. Update the risk register and exit cost model.
5. Verify portability via a critical-workload PoC.
6. Estimate export/egress fees and dual-run duration.
7. Review security/compliance with legal and procurement.
8. Compare scenarios under sensitivity analysis.
9. Decide whether to stay, optimize, negotiate, or migrate.
10. Record re-evaluation triggers and owners.

Do not rush into production migration merely because a new price sheet looks unfavorable; **migration cost can exceed savings**, or targets may fail business contracts.

## 66. Runbook: migration CDC lag cannot catch up

1. Measure source emit rate \(\lambda\) vs. target apply rate \(\mu\).
2. Inspect lag per stream shard/partition.
3. Check target disk, network, index builds, and backpressure.
4. Throttle backfill to yield headroom to incremental applies.
5. Check log retention headroom and cursor validity.
6. Never skip events or fast-forward the cursor to latest.
7. Increase apply parallelism while preserving per-key ordering.
8. Quarantine poison events with an explicit owner.
9. If logs risk expiring, declare NO-GO and re-snapshot or redesign.
10. Reconcile fully before resuming decisions.

**Catching up on event count does not automatically prove `DELETE`/TTL and transaction semantics held.**

## 67. Runbook: invariant violation discovered post-cutover

1. Halt traffic ramp and consider write gating per incident policy.
2. Preserve evidence: source/target state, audit logs, CDC history, operation IDs.
3. Scope impact by tenant, key, and workflow.
4. Compare at aligned recovery watermarks rather than arbitrary timestamps.
5. Classify root causes: transform bug, missed event, duplicate, stale version, TTL, authorization.
6. Assess rollback feasibility accounting for new target writes.
7. Prioritize protecting acknowledged writes and external side effects.
8. Execute audited, idempotent repair/replay.
9. Re-run business invariant tests.
10. Resume traffic only after safety gates verify clean state.

Never "fix" divergence by blindly overwriting target records from a stale post-cutover source.

## 68. Misconceptions to avoid

| Misconception | Why It Is Dangerous | Right Approach |
|---|---|---|
| JSON export equals portability | Misses semantics, indexes, permissions | End-to-end restore/test |
| Choosing open source avoids lock-in | Operational/protocol lock-in remains | Evaluate operations too |
| Generic CRUD abstraction suffices | Hides consistency and transactions | Domain-specific ports |
| Managed services are always pricier | Ignores on-call and DR overhead | Compare TCO at equal SLO |
| Never use any vendor feature | Loses value, inflates DIY code | Accept deliberately with bounds |
| Two key-value NoSQLs act alike | Query/index/TTL behavior differs | Capability matrix |
| Equal row counts mean valid data | Prices, statuses, deletes may diverge | Business reconciliation |
| Backup snapshots restore anywhere | Formats are engine-native | Logical exports + schemas |
| Having backup files means DR-ready | Keys or roles may be missing | Restore drills |
| New KMS alias decrypts old backups | Key identities/histories differ | Key dependency inventory |
| IAM permissions migrate with dumps | Identity systems are separate | Permission matrix |
| Copying TTL preserves exact expiry | May reset the expiration clock | Absolute `expiresAt` |
| Starting CDC after snapshot is fine | Leaves mutation gaps | Coordinated watermarks |
| Blind snapshot upserts are safe | Can overwrite newer versions | Version guards |
| Target deletes stay deleted | Backfill can resurrect deletes | Tombstones/barriers |
| Every stream event arrives once | Retries/replays happen | Idempotent apply |
| Zero lag means safe cutover | Shards or gaps may be missing | Coverage + parity checks |
| Dual-write is atomic | Two separate commits | Failure protocols/outboxes |
| Changing DNS stops source writes | Pooled clients/batch jobs keep writing | Explicit write fencing |
| Rollback just flips URL back to S | S lacks new target writes | Reverse sync/reconciliation |
| Fast GETs on target confirm readiness | Skips peaks, failover, security | Full-workload PoC |
| Multi-cloud eliminates all risk | Adds conflicts, egress, ops cost | Align to real goals |
| One scorecard decides everything | Masks hard constraints | Enforce mandatory gates first |
| Current pricing holds for 5 years | Load and contracts evolve | Scenario/sensitivity analysis |
| Contracts are non-technical | Exit rights and support matter | Legal/procurement review |
| Same seed equals same load test | Environments/schedules differ | Versioned fixtures/configs |
| No need to test exit before leaving | Plans rot silently | Periodic drills |
| Delete source right after switch | Loses rollback/forensic evidence | Controlled retirement |
| Keep source forever to stay safe | Inflates cost and PII exposure | Lifecycle/retention policy |

## 69. Hands-on exercises

### Exercise 1 — Identifying lock-in

One application uses a managed database for session caching; another uses it for a checkout payment ledger. Classify dependencies across schema, consistency, operations, IAM, and data exit; explain why their risk profiles differ.

### Exercise 2 — Dependency register

Write a YAML entry for "create order if idempotency key does not exist" including owner, invariant, provider feature, alternative design, evidence, and risk level.

### Exercise 3 — Portability vs. business correctness

An export/import tool transfers all 100 million records. List at least eight reasons the target system can still return wrong answers or miss SLOs.

### Exercise 4 — Hard requirements

A platform requires zero double-charges, approved-region residency, and p99 below threshold. Separate mandatory pass/fail gates from scoreable trade-off criteria.

### Exercise 5 — Query matrix

List queries by tenant/time/status and external order key; map access paths on source and target, estimating full-scan and hot-partition risks.

### Exercise 6 — Data model mapping

Translate `PK=TENANT#t7, SK=ORDER#o101` into a document model. Design indexes, uniqueness constraints, mapping tests, and tenant isolation checks.

### Exercise 7 — Schema versions and numeric types

Monetary fields use `BigDecimal`/`Decimal128`/`Double`/`Int64` across sources. Define a canonical contract and test precision, overflow, currency, and null/missing cases.

### Exercise 8 — Conditional writes

Migrate a Put-if-absent API to MongoDB `insert`/unique indexes. Test concurrent identical keys, timeout replays, and identical keys carrying conflicting payloads.

### Exercise 9 — Transaction boundaries

The source runs multi-item transactions; the target guarantees atomicity per partition only. Redesign data grouping or workflows to preserve inventory/order invariants.

### Exercise 10 — Replica/consistency risks

Compare read-after-write and CAS behavior across two backends across a history of write, failover, and read. What must be measured empirically rather than trusted from docs?

### Exercise 11 — Stream management

The source drives search updates via change streams. When switching targets, how must event schemas, ordering, replay, TTL/deletes, and checkpoints be verified?

### Exercise 12 — Snapshot/CDC watermarks

Snapshot starts at 10:00, an update fires at 10:05, and CDC starts at 11:00. Explain the gap and design a consistent watermark capture protocol.

### Exercise 13 — Delete resurrection

Backfill reads v4, CDC deletes v5, and backfill v4 arrives afterward. Design versioned tombstones and tests proving zero resurrection.

### Exercise 14 — TTL preservation

A session expires at 12:00 yet gets copied at 11:30. Specify expected target expiration and caveats around clock skew and key TTLs.

### Exercise 15 — Migration throughput

12 TB copies at 100 MB/s ideally. Estimate raw copy time and list real-world bottlenecks shifting that number.

### Exercise 16 — CDC backlog

Source emits 8,000 events/s while target applies 6,000/s. Compute backlog after one hour and propose strategies keeping \(\mu>\lambda\) without breaking ordering.

### Exercise 17 — Offline vs. online

Compare an 80 GB dataset and an 80 TB dataset with a 20-minute allowed downtime window. What conditions dictate the approach beyond raw gigabytes?

### Exercise 18 — Dual-write failure matrix

Sketch success/fail/timeout combinations across S and T. While S stays authoritative, how do you keep T updated without acknowledging business effects S never committed?

### Exercise 19 — Anti-corruption layer

Design a Java `OrderStore` interface with `get`, `createIfAbsent`, `updateIfRevision`, and `listByCreatedAt`, specifying consistency, error, and pagination contracts for each method.

### Exercise 20 — Open source and operational lock-in

A team plans to self-host Cassandra to cut cloud dependency without repair/backup experience. Factor DR, on-call, and upgrades into a risk register.

### Exercise 21 — TCO analysis

Source costs 100 units/month; target costs 75; migration costs 320. Compute simple payback and explain why it is insufficient for a decision.

### Exercise 22 — Egress and data gravity

A database holds 20 TB raw data alongside search and BI replicas in the source cloud. Inventory all network paths and dependencies requiring relocation accounting.

### Exercise 23 — Contract review

Draft a contract checklist covering export rights, SLAs, support, retention/deletion, pricing, termination, licensing, and data residency.

### Exercise 24 — KMS and backups

Backups copy into a new region, yet source decryption keys are unreachable there. Design a recoverability test without exporting raw key material.

### Exercise 25 — IAM migration

Post-import, every service runs as admin. Build a least-privilege matrix plus positive/negative tests proving tenant isolation.

### Exercise 26 — Weighted scoring

Using the six-criterion scorecard above, recalculate totals if portability weight rises from 20% to 35% with explicit weight rebalancing. Enforce hard gates upfront.

### Exercise 27 — Sensitivity analysis

Build three scenarios: doubled egress fees, 3× data growth, and a mandatory new region. When does optimizing the source beat migrating?

### Exercise 28 — Technical PoC

Draft a target test plan covering idempotency, partial updates, read-your-writes, retries, failover, duplicate CDC events, TTL, security, p99, and backup/restore.

### Exercise 29 — Shadow reads

Compare source and target responses during CDC lag. How do you filter benign replication-lag diffs and strip PII from diff logs?

### Exercise 30 — Cutover runbook

Write a runbook spanning source write fencing, draining, final watermark, CDC catch-up, parity checks, routing epochs, canary ramp, and post-cutover monitoring.

### Exercise 31 — Post-cutover rollback

Target already processed 50,000 live orders after cutover while the old source went read-only. Why can you not simply repoint to S? Design reverse sync or forward recovery/compensation.

### Exercise 32 — Exit drill

Design a rehearsal on synthetic data covering schemas/indexes, export/checksums, KMS/IAM, isolated restore, query/conditional-write checks, cost tracking, and RTO evidence.

### Exercise 33 — Multi-system assessment

An application uses MongoDB for orders, Cassandra for activity logs, Redis for caching, and DynamoDB for preferences. Tailor exit strategies for authoritative vs. derived stores, detailing risks and owners per dataset.

### Exercise 34 — Critiquing a flawed plan

A team claims:

~~~text
Pick any DB that exports JSON.
No need to migrate indexes or validators.
A generic CRUD repository lets us swap DBs via config.
Treat timeouts as business failures and mint a new ID on retry.
Turn on CDC after snapshot finishes.
Have the target blindly overwrite data in arrival order.
Resetting TTL at import time is acceptable.
Cut over traffic via DNS alone.
If anything breaks, point back to source even after target writes.
Ignore IAM/KMS since that is infrastructure's problem.
Cheaper request pricing guarantees lower TCO.
Switching to open source eliminates all lock-in.
No need to test restore/exit until an incident strikes.
```

Pinpoint every flaw and rewrite the plan with verifiable invariants, semantic portability, online synchronization, security, cost modeling, cutover, and rollback.

### Exercise 35 — Decision memo for architecture review

Write a concise memo covering:
1. Current state and drivers pushing an exit evaluation.
2. Critical business, data, and consistency requirements.
3. Risk register with likelihood, impact, and confidence.
4. Options: optimize source, selective decoupling, offline/online migration, hybrid.
5. Capability matrix and PoC findings.
6. TCO, egress, engineering, and dual-run estimates.
7. Hard NO-GO gates and unproven limits.
8. Migration, recovery, security, and rollback plans.
9. Exit drills, ownership, triggers, and milestones.
10. Conditional decision with explicit re-evaluation criteria.

---

**Conclusion:** Assessing NoSQL vendor lock-in is not merely asking whether data can leave the platform—it means evaluating whether **schemas/query paths, consistency/transaction invariants, CDC, backup/restore, IAM/KMS, topology, operations, and commercial terms** can all be replaced within acceptable risk. Not every dependency is harmful: specialized provider capabilities often deliver huge value so long as teams understand exit costs, maintain a risk register, and enforce clear business contracts. When planning a migration, **evaluate access paths and aligned state/event watermarks, preserve idempotency/`DELETE`/TTL semantics, run realistic-load PoCs, model full TCO and egress, rehearse restore/cutover drills, and design post-cutover rollback or forward recovery**. **Verified exit readiness—never empty promises of "easy database swapping"—gives organizations genuine leverage over vendor choice.**