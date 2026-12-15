# Migration evidence

## Learning objectives

After this lesson, learners can:

- Explain **migration evidence** as a reconcilable, reproducible, and auditable record of **decisions, scopes, transformations, transfers, reconciliations, control enforcement, cutover, rollback, and cleanup** in a specific migration run.
- Identify the **migration unit**, source/target scopes, classifications, data categories, purposes, legal/contractual bases, tenant boundaries, and owners prior to moving data.
- Distinguish **source snapshots**, migration manifests, transform runs, target ingest receipts, reconciliation results, authorization checks, security verifications, and **completion approvals**; never treat job status `SUCCESS` as complete proof of closure.
- Build a **control–assertion–evidence matrix** across discovery, design, dry-run, extraction, transformation, load, verification, cutover, stabilization, decommission, and rollback.
- Record versions/lineage and traceability across **source assets, source revisions, target assets, transform versions, run/batch/event IDs, schema versions, policy versions, and cutover timestamps**.
- Apply **counts, keyed reconciliation, checksums/hashes, schema/constraint tests, business-semantic validation, referential integrity, classification inheritance, and negative access tests** with accurate boundaries instead of comparing total row counts alone.
- Design **data-minimization migrations**: transferring only approved fields/rows/copies, applying masking or pseudonymization per purpose, checking free-text/OCR/metadata/hidden fields, and avoiding creating secondary data lakes from staging/logs.
- Handle **CDC, dual-writes, retries, DLQs, idempotency, source revisions, tombstones, late events, and deletion/retention/legal holds** without resurrecting deleted data.
- Verify **IAM/ABAC/RBAC, tenant isolation, approved recipients, networks/regions, encryption/key lifecycles, logging, storage, backups, and test copies** across both source and target.
- Establish **cutover/rollback evidence gates** with owners, quantitative criteria, exceptions, sign-offs, residual risks, and restore/backfill validity.
- Manage evidence provenance, integrity, timestamps, confidentiality, retention, and audit packages without exposing raw PII/secrets in metric tables or reports.
- Build **YAML migration policies, JSON Schema evidence manifests, PostgreSQL queries, Python reconciliation/tests, and a Java/Spring Boot boundary example**, alongside a test matrix, synthetic canaries, and a quantitative case study.
- Express **PASS/FAIL/PARTIAL/PENDING/UNKNOWN** bounded by scope, method, and coverage; never claim all historical copies were deleted merely because the target app runs.

This lesson belongs to the **Migration** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. The module designs data classification and minimization policies from inventory, sensitivity labels, purposes, and sharing scopes through masking, collection limitation, retention, deletion, logs, copies, and test data across the entire lifecycle. **Migration evidence** must connect that entire chain whenever data changes storage, shape, processors, permissions, and lifespan.

> **Principle:** "All data transferred" does not equal "the right data transferred within proper scope, without exposure, preserving retention/deletion, and leaving zero stale copies." Migration requires **evidence matched to each specific assertion type**, never collapsing everything into one "done" checkbox.

## 1. What is migration evidence?

**Migration evidence** is information generated/collected under controlled processes to prove a data move followed an **approved migration plan**, preserved or intentionally modified data properties, complied with security/lifecycle policies, and met **acceptance criteria** within a defined scope.

It spans at least four layers:

1. **Intent/authorization:** Why move, who approved, which data/recipients/transforms are permitted?
2. **Execution/lineage:** Which assets, versions, and batches were extracted/transformed/loaded, and into which targets?
3. **Target verification:** Are content/labels/relations/permissions/retention/deletion accurate at target?
4. **Lifecycle/governance closure:** Are cutover, cleanup, rollback safety, copy reconciliation, exceptions, and handoff approved?

A migration typically solves multiple problems concurrently: **data correctness, privacy, security, operational recovery, compliance evidence, and business continuity**. A byte count touches only a tiny fraction of that.

## 2. An example migration that looks successful

```text
Legacy customer DB -> New multi-tenant PostgreSQL
                       + object store + search index

Dashboard:
  rows extracted = 100000
  rows loaded    = 100000
  jobs SUCCESS   = 3/3

Yet:
  target tenantRef mis-mapped 25 records
  free-text notes migrated unnecessary information
  deleted source record replayed via CDC
  old object versions stayed public in staging bucket
  processing purpose/retention failed to propagate
  target logs recorded raw contactEmail on error paths
  source backups and vendor exports lack cleanup owners

Conclusion:
  row_count PASS
  migration acceptance = NOT_MET
```

**Matching counts does not prove accurate records, right owners, right tenants, right labels, or permitted processing.**

## 3. Types of migration to distinguish

| Scenario | Specific risks | Additional evidence |
| --- | --- | --- |
| Same-engine DB upgrade | Schema/extension, query/security semantics | DDL diffs, query/test parity |
| Cross-engine DB migration | Data types, collations, timezones, NULLs, encoding | Type conversion matrix, value tests |
| Monolith -> microservices | Split ownership, duplication, events | Domain/source-to-service lineage |
| Data warehouse move | Joins, aggregates, partitions, exports | Measure reconciliation, purpose/projections |
| On-prem -> cloud | Regions, IAM, transfer paths, object permissions | Network/encryption/account boundaries |
| Cloud provider/region change | Cross-border transfers, key lifecycles | Region/processor approvals, key evidence |
| SaaS tenant/account move | External recipients, logs/backups | Contracts/settings/shares/attestations |
| File/object repository move | Metadata, versions, public links, EXIF | Object manifests, ACL/version tests |
| AI/RAG/vector store migration | Source linkage, embeddings, retrieval ACLs | Chunk lineage, tenant negative tests |
| Backup/DR restoration migration | Stale policies/deletions/hold states | Restore gates and quarantine checks |
| Schema normalization/dedup | Record merges/splits, subject linkage | Mapping rules, collision reviews |
| Historical decommission | Old sources, exports, copies, retention | Cleanup/retention/hold and evidence |

Never apply the same "100% rows copied" bar to splits, aggregations, data minimization, or de-identification because **the expected target population may legitimately differ from source**.

## 4. Migration units and what does "completed" mean?

A migration can count by:

- **Logical asset**: dossier/document/dataset.
- **Record/entity**: row/business object.
- **Field**: column/attribute in a source-to-target map.
- **Object version**: versioned file/media.
- **Partition/batch**: day, tenant, shard, topic.
- **Event/offset**: CDC/stream transition.
- **Subject**: individual person, possibly spanning many records.
- **Tenant**: customer/organization isolation boundary.
- **Target copy**: DB, cache, index, AI, vendor, backup.
- **Migration job/run**: technical attempt.
- **Control assertion**: an evidence requirement that must PASS.

### States

```text
PLANNED
  -> APPROVED
  -> SOURCE_BASELINED
  -> EXTRACTED
  -> TRANSFORMED
  -> LOADED
  -> RECONCILING
  -> VERIFIED_WITH_SCOPE
  -> CUTOVER_APPROVED
  -> STABILIZING
  -> SOURCE_DECOMMISSION_REVIEW
  -> CLOSED_WITH_RESIDUAL_RISK

Failure/exception branches:
  FAILED | PARTIAL | BLOCKED | UNKNOWN | ROLLBACK_PENDING
```

**A LOADED batch does not complete controls for legal holds, access, processors, or old backups.** Completion requires **control-level gates**, not merely process states.

## 5. Scope contract: exactly what moves and what stays out?

A minimal migration contract records:

1. `migrationRef`, business purpose, and project owner.
2. `sourceSystemRef/targetSystemRef` with environment/account/region.
3. `sourceAssetRefs`, tenants, partition/time boundaries.
4. `classificationCategories` and authoritative policy versions.
5. `purposeRefs`/processing activities per data item.
6. `fieldInclusion/exclusion`, transform/masking/aggregation rules.
7. `retentionPolicyRef`, age/expiry/hold, and deleted tombstone rules.
8. `recipientProcessorRefs`/SaaS/AI providers.
9. `sourceSnapshotRef`, LSN/offset, or version/cutoff watermark.
10. `targetSchemaRef` and data mapping/lineage.
11. `acceptedEvidenceMethods` per control.
12. `expectedOutputCardinality` and use-case-approved tolerances.
13. `securityInvariants`: IAM/tenant/region/egress/no raw logs.
14. `preflight/dryRun/cutover/rollbackAcceptance`.
15. `oldCopies/temporaryDataCleanup` and evidence retention.
16. `owners/approvers`, time windows, change freezes.
17. `exceptions/knownGaps` and handling UNKNOWNs.
18. `auditPackageRef`/versions/review history.

Never dump full source tables into a "scope JSON" just to describe a migration. **Manifests use opaque identifiers and minimal metadata**, with raw samples restricted inside review boundaries only when truly necessary.

## 6. A migration can intentionally exclude substantial data

Source data may hold fields or records unneeded for the target purpose:

```text
Legacy record:
  customerId
  verificationStatus
  contactEmail
  identityImage
  oldSessionCookie
  deprecatedDeviceFingerprint
  internalAgentNote
  deletedAt
  retentionClass

Target purpose:
  Send approved status notification

Allowed output:
  notificationRecipientTokenRef
  verificationStatus
  templateRef
  purposeRef
  sourceRevisionRef

Must not copy:
  identityImage
  oldSessionCookie
  deprecatedDeviceFingerprint
  internalAgentNote
```

Thus, fewer target fields than source **can be a minimization PASS**, never an automatic migration data-loss error. However, losing or corrupting **required fields** remains FAIL.

### Three reconciliations to keep separate

- **Expected included data:** reconcile completeness/value correctness.
- **Expected excluded data:** verify **absence across targets/secondary sinks**.
- **Legitimately retained separately:** holds/audits/backups per policy, kept separate from target serving data.

## 7. Control–assertion–evidence matrix per phase

| Phase | Assertion | Required evidence |
| --- | --- | --- |
| Discovery | Source and copy inventories cover scope | Catalogs, cloud/SaaS discovery, reconciled gaps |
| Eligibility | Every asset carries purpose and retention basis | Policy/activity/hold refs and owner approvals |
| Design | Mapping does not expand fields unnecessarily | Approved field matrix, transform specs |
| Preflight | Source baseline and metadata versions are trustworthy | Snapshot/LSN/row/object manifests |
| Dry-run | Synthetic cases and negative tests PASS | Fixture runs/versions/results |
| Extract | Only the approved subset is read | Query/filter versions, execution audits |
| Transfer | Right receiver/region/encryption boundaries | Route/config/key/transport evidence |
| Transform | Values, labels, subjects, and categories accurate | Deterministic versioned transforms + tests |
| Load | Target enforces namespace/schema/quotas | Ingest manifests, idempotency evidence |
| Reconcile | Counts/keys/content/relations meet spec | Full/sampled checks, approved tolerances |
| Access | Zero new privileges outside policy | Effective IAM/tenant/purpose negative tests |
| Sharing | Vendors receive exact approved scope | Contracts, processor accounts, outbound tests |
| Privacy | PII/secrets do not leak into staging/logs | Synthetic no-raw sink tests |
| Retention | Expiries/holds migrate accurately | Policy/TTL/hold mapping checks |
| Deletion | Tombstones beat stale data | CDC/replay/restore tests, source revisions |
| Cutover | Gating criteria and sign-offs met | Cutover decisions with evidence bundles |
| Stabilization | Late events/reconciliations monitored | Runtime monitoring, backlog exceptions |
| Cleanup | Temporary/old copies handled | Per-target deletion/hold/backup inventory |
| Decommission | Legacy access and workloads blocked properly | Read-only states, revocations, archive/retention |
| Rollback | Never re-exposes or resurrects data | Restore quarantines, current ledger checks |

This table is a *framework*: every control needs **population, period, method, required thresholds, evidenceRef, reviewer, and limitations**; never treat one screenshot as PASS for everything.

## 8. Evidence sources and reliability

| Source | What it proves | What it does not prove alone |
| --- | --- | --- |
| Approved migration plan | Intent/scope/owner | Correct runtime execution |
| Source snapshot manifest | Source set at cutoff | All shadow copies |
| CDC log/offset | Event stream read up to position | Safe application by consumer |
| ETL job report | Job executed recorded logic | Accurate schema/value semantics |
| Target row count | Matching cardinality | Right keys/tenants/labels |
| Checksums | Matching bytes/canonical values | Business meaning/authorization |
| Data contract tests | Types/schemas/constraints | Absence of excess data outside tested paths |
| Negative authz tests | Tested paths/actors blocked | All edges/recipients blocked |
| Vendor ACK | Recipient received request | All copies erased |
| Deletion target verification | One target satisfied method | Out-of-scope backups/copies |
| Backup restore-gate test | Synthetic restore path guarded | All snapshots purged |
| Reviewer sign-off | Authority approving evidence | Evidence lacks gaps |
| Audit evidence package | Provenanced artifacts with limitations | Organization-wide compliance certification |

**No single source suffices for all assertions.** Cross-check independently and preserve explicit uncertainty states.

## 9. Lineage: proving the path data traveled

Adequate lineage must capture:

- `sourceAssetRef` and source environment/account/tenant.
- `sourceRevisionRef`, snapshot/partition/cutoff.
- `migrationRunRef`/batch/event IDs and idempotency.
- `transformRef`/version, field mapping, and projection.
- `targetAssetRef`/target region/tenant/storage type.
- `derivedAssetRefs`: caches, indexes, AI, analytics, logs, backups.
- `processorRelationshipRef`/contracts and purposes.
- `classificationBefore/After` and approvers for any downgrade.
- `retentionBefore/After`, holdRef, deletions/tombstones.
- `evidenceRefs` across extract/load/verify/copy cleanup.
- `verificationScopeRef` and state.

```mermaid
flowchart LR
  S["Source asset + snapshot/revision"] --> E["Approved extract/projection"]
  E --> T["Versioned transform/masking"]
  T --> L["Target ingest/tenant namespace"]
  L --> V["Reconciliation + access verification"]
  L --> I["Search/analytics/AI derived"]
  L --> B["Backup/logs/temporary copies"]
  S --> D["Deletion/hold/retention ledger"]
  D -.-> E
  D -.-> L
  D -.-> I
  V --> A["Evidence bundle + cutover gate"]
  I --> A
  B --> A
```

**Lineage metadata** must be protected as a data asset: stable subject identifiers, object keys, and processing refs can be sensitive if linkable to real people.

## 10. Source snapshots and cutoff evidence

When data mutates continuously, you must define *"source as of when?"*.

### Common methods

- Consistent DB snapshot / transaction snapshot.
- LSN/WAL/binlog position/CDC offset.
- Object storage generation/version IDs.
- Event-time partition boundaries with watermarks.
- API export pagination + cursors/ETags/versions.
- Owner-governed business freeze/change windows.
- Backup snapshot timestamps and integrity refs.
- Authoritative source-of-truth revision per asset.

### Risks

Measuring source counts at 09:00 and target counts at 10:00 while new records arrive produces mismatches despite a working migration. Conversely, matching totals can mask one dropped record plus one duplicate.

### Evidence to record

```yaml
source_baseline:
  migration_ref: MIG-TEST-104
  source_system_ref: LEGACY-DB-TEST
  snapshot_ref: SNAPSHOT-TEST-104
  isolation_method_ref: CONSISTENT_SNAPSHOT
  extracted_at: "2026-11-30T08:00:00Z"
  source_lsn_ref: LSN-TEST-104
  schema_version_ref: CUSTOMER-SCHEMA-V7
  classification_policy_ref: DATA-CLASS-V3
  eligible_population_ref: ELIGIBLE-DATASET-TEST-104
  excluded_by_policy_ref: EXCLUSION-RULES-V3
  owner_approval_ref: APPROVAL-TEST-104
```

Values here are **synthetic illustrations**. A source baseline enables meaningful reconciliation without proving target correctness by itself.

## 11. Migration manifests must declare the exact allowed scope

A strong manifest separates:

1. **Approved included assets/fields/records**.
2. **Excluded/expired/deleted data** with rationales.
3. **Restricted-on-hold data**, transferred strictly into authorized boundaries if required by policy.
4. **Derived copies** expected to materialize at target.
5. **Temporary staging and retry copies** requiring TTLs/cleanup.
6. **Vendor/processor copies** and contracts.
7. **Unknown/missing inventory items** needing owners.
8. **Data classifications** and exact source revisions.
9. **Acceptance/verification methods** per group.
10. **Scope change workflows** when adding data.

### Example

```text
Run MIG-TEST-104
  INCLUDE:
    CASE_STATUS fields at source revision <= approved cutoff
    approved recipient token refs (no raw contact)
  EXCLUDE:
    legacy session cookies
    expired verification images
    obsolete free-text notes
    records with effective delete tombstone
  HOLD:
    records under authorized legal hold (separate restricted target)
  UNKNOWN:
    one SaaS export outside inventory, owner to reconcile
```

**Never "migrate everything now, minimize later"** if that creates extra PII copies lacking a lawful basis. Move only what is needed—or prove why staged full copies are unavoidable with explicit authority, timelines, and strict controls.

## 12. Data classification evidence before and after migration

A migration can break classification by:

- Renaming columns without migrating sensitivity tags.
- Flattening nested JSON and losing field-level labels.
- Mapping `RESTRICTED` down to `INTERNAL` because target lacks that tier.
- Copying OCR text into analytics tables without label inheritance.
- Mixing two tenants inside a shared schema.
- Splitting files from metadata, severing source lineage.
- Using `PUBLIC` as the default when labels are missing.
- Calling hashes/tokens "anonymous" without review.
- Changing purposes or recipients without reclassifying.
- Generating audit logs containing raw restricted fields.

### Assertions

- Rule/taxonomy compatibility and versioned mappings.
- Authoritative source labels recorded alongside revisions.
- Target labels never downgraded without proper authority.
- Unknowns/conflicts handled as **restrict/review**, never defaulting to public.
- Derived artifacts undergo classification inheritance/review.
- Label updates propagate to caches/events/AI/vendor flows.
- Public outputs hold exact transformation/version approvals.
- Negative tests reject client-supplied false labels.
- Mapping exceptions and owners recorded.

### Counterexample

```text
Source:
  identityScan = RESTRICTED
Target:
  imageObject = CONFIDENTIAL
  ocrText = PUBLIC because detector found no ID regex

Expected:
  Missing/weak detector cannot override authoritative source policy.
  MIGRATION_CLASSIFICATION_GATE_FAIL / REVIEW_REQUIRED
```

## 13. Field-to-purpose mapping and minimization evidence

Build a matrix:

| Source field | Target field | Purpose | Operation | Evidence |
| --- | --- | --- | --- | --- |
| `caseId` | `caseRef` | Case processing | Opaque reference | Approved transform |
| `verificationStatus` | `statusCode` | Status notify | Copy/enum map | Enum parity test |
| `contactEmail` | `recipientTokenRef` | Notify | Tokenize inside secure boundary | No-raw sink test |
| `identityImage` | — | Unneeded for notify | Exclude | Target/sink absence test |
| `sessionCookie` | — | Purpose ended | Exclude/delete | Source/target version check |
| `oldAgentNote` | — | Not approved | Exclude/review | Free-text scan + manifest |
| `retentionClass` | policy metadata | Lifecycle | Map policy ref | Target TTL/hold test |
| `sourceRevision` | `sourceRevisionRef` | Ordering | Preserve | CDC/replay test |

**Every target field needs a justification**, not merely target schema support. Any new field added by target teams post-freeze requires change approval and tests; never silently widen export populations.

## 14. Quantity reconciliation evidence: useful but insufficient

A migration can assert:

\[
N_{\text{source eligible}} = N_{\text{target expected}}
\]

only when mapping is **1:1** with stable cutoffs/filters. When legitimate dedup, splits, aggregates, or exclusions apply, compute expected cardinality from the transform.

### Example

- Source contains 120,000 records.
- 5,000 expired/out-of-purpose records are excluded.
- 2,000 deleted records are excluded per authoritative tombstones.
- 3,000 duplicate records collapse into 1,500 logical entities.

Assuming these three sets are **mutually disjoint**, expected target count is:

\[
120000 - 5000 - 2000 - (3000-1500) = 111500.
\]

**Do not conclude target is wrong because it has 8,500 fewer rows than source** when those reductions follow approved policy/transforms with evidence. Conversely, if merging 3,000 duplicates falsely collapses different people/tenants, matching 111,500 still FAILS.

### Supplementary evidence

- Per-partition/per-tenant counts.
- Included/excluded/merged/split counts with rationales.
- Constraint/foreign-key violations.
- Duplicate/fan-out analysis.
- Source-to-target mapping completeness.
- Exception/error/retry queues.
- Independent sampling and risk-based content checks.
- Classification/retention/access tests.

## 15. Keyed reconciliation and integrity checks

### Beyond `COUNT(*)`

Compare business keys and versions:

- Missing source keys approved for inclusion.
- Unexpected target keys absent from eligible source.
- Duplicate target keys.
- Cross-tenant collisions/joins.
- Source version mismatches.
- Value mutations outside transform rules.
- Referential integrity between parents and children.
- Wrong categories/classifications/retention.
- Records slated for deletion still present at target.
- Rows outside approved purpose.

### Canonical checksums

Hashes can assist **canonical serialization** comparisons when:

1. Same encoding/collation/normalization and null semantics apply.
2. Field order, type formatting, and timestamp precision/timezone are fixed.
3. Record identity/context (tenant/source revision) is included.
4. Raw PII is never hashed into public dashboards.
5. Canonical source/target payloads stay within protected boundaries.
6. Approved hash algorithms and trusted digest provenance are used.
7. Hashes of transformed target data compare against **expected transformed source**, not raw source.

**Matching hashes never prove business semantics or that extra copies do not exist elsewhere.** Where transforms intentionally alter data, comparing raw hashes tests the wrong thing.

## 16. Referential integrity and business-semantic correctness

Reconciliation must verify:

- Foreign keys and case<->customer/document links.
- Tenant ownership and row-level permissions.
- Nullable vs missing fields.
- Enum mappings and defaults.
- Decimal precision and monetary/currency fields.
- Dates/timezones/DST and timestamp rounding.
- Unicode normalization, collation, and casefolding.
- JSON key duplication, array ordering, and nested data.
- Binary/blob/object links, MIME types, filenames/EXIF.
- Pseudonymization token mappings and key lifecycles.
- Multi-valued contacts and consent/purpose flags.
- Data dedup/merge/split semantics.
- Aggregates, group sizes, and re-identification risks.
- Soft deletes vs hard deletes.
- Historical versions/active views.
- Out-of-order CDC events.
- Generated IDs, sequence gaps, and uniqueness.

### Example

```text
Source amount: 10.005 (precise decimal, approved context)
Target amount: 10.00 after floating conversion

Row count: PASS
Business parity: FAIL unless rounding rule explicitly approved.
```

For identity/case status data, "close enough" rarely suffices; thresholds need business/risk owner signoff. For analytics aggregates, tolerances can be valid when explicitly defined.

## 17. Migration security evidence: source, transit, and target

### Boundaries to verify

1. **Source query permissions:** reads only approved assets/fields/tenants.
2. **Extract host identity:** scoped, time-limited service accounts.
3. **Transport:** TLS/channel auth, target identity, network routes.
4. **Transfer location/region:** compliant data residency and contracts.
5. **Staging storage:** encrypted/access-limited/TTL with zero public links.
6. **Transform runtime:** no raw logs; temporary files controlled.
7. **Target IAM:** tenant/purpose/RBAC/ABAC/row-level security.
8. **Target encryption/key lifecycle:** KMS grants/rotation/migration.
9. **Processor/egress:** approved OCR/AI/SaaS recipients only.
10. **Backup/DR:** copies/restore roles and snapshot retention.
11. **CI/dev/test:** synthetic only or separately approved compliant data.
12. **Monitoring:** metadata-only audits and exposure checks.
13. **Emergency admin:** break-glass approvals, expiries, and reviews.
14. **Post-migration revocation:** source/test transfer credentials disabled.

### Negative tests

- Tenant B cannot read migrated tenant A assets.
- Untrusted clients cannot alter classification/purpose to gain access.
- Raw identityImage never appears in notification events.
- Restricted objects are not anonymously reachable at target/CDN.
- Old source export links stop working post-approved decommission.
- Source owner holds block unauthorized purges.
- Restores cannot serve deleted/reclassified records prior to reconciliation.

**Security evidence must distinguish config present, effective permissions, and observed behavior.** A policy committed to Git does not prove runtime enforcement in the cloud target.

## 18. Transfer, staging, and temporary copies

A migration commonly spawns extra copies outside source/target:

```text
source
  -> DB export file
  -> encrypted object staging
  -> transfer agent local cache
  -> transform worker scratch space
  -> dead-letter/bad-record queue
  -> target bulk load temp table
  -> validation snapshot
  -> debug logs/APM/metrics
  -> backup of target
```

### Required evidence

- Staging/copy inventories with owners, classifications, and purposes.
- Approved expiry/deletion schedules or holds.
- Encryption/access grants and public exposure checks.
- Logs and error handling free of raw PII.
- Failed-batch artifacts/poison records under quarantine policies.
- Transfer checksums/delivery receipts.
- Copy deletion requests + target-specific verification.
- Processor/vendor temporary data contracts/attestations.
- Cost/size/TTL guardrails do not replace privacy controls.
- Reruns/retries do not spawn uncontrolled duplicate copies.

**"Temporary" never guarantees safe or self-deleting.** TTL configs need runtime enforcement/health monitoring and expiration evidence; avoid leaving staging dumps in CI artifacts or support tickets.

## 19. CDC, dual-write, and delta reconciliation

In online migrations, an initial snapshot is rarely enough while source keeps taking writes.

### Milestones to anchor

- `snapshotAt` and consistent source position `LSN0`.
- Batch `cdcStartPosition`/`cdcEndPosition`.
- Source schema/transform/policy versions inside every event.
- `targetAppliedPosition` per partition and consumer.
- Event time, ingestion time, and processing time.
- Per-entity source revisions/sequences.
- Catch-up/liveness lag and cutover watermarks.
- Duplicate/retry/DLQ/drop metrics.
- Tombstones/legal hold/classification change events.
- Final freeze/dual-write boundary.

```mermaid
flowchart TD
  S["Consistent source snapshot @ LSN0"] --> BULK["Bulk extract and load"]
  S --> CDC["CDC from LSN0 forward"]
  BULK --> TARGET["Target state, version-aware"]
  CDC --> NORMAL["Normalize, validate, deduplicate"]
  NORMAL --> TARGET
  TARGET --> PARITY["Key/value/tenant/label/retention reconciliation"]
  PARITY --> CAUGHT{"Lag and unknowns within approved gate?"}
  CAUGHT -- "No" --> RETRY["Investigate retry, DLQ, missing events"]
  RETRY --> CDC
  CAUGHT -- "Yes" --> CUT["Cutover decision and evidence"]
```

### Never confuse read offsets with applied data

Consumer `readOffset=9000` does not prove all events `<=9000` **committed** to target or derived sinks. Failed batches, retries, out-of-order messages, DLQs, and target rollbacks can occur. Evidence must record **applied and verified watermarks** per partition/table, not only latest fetched offsets.

### Dual-write

Dual-writes create divergence when one sink commits while the other fails. Require outbox/transaction semantics or reconcilers, idempotency keys, and **observed parity evidence**; never claim cross-database atomicity when the architecture lacks it.

## 20. Idempotency, duplicate, and out-of-order evidence

Source events may arrive multiple times. Migration requires:

- Stable eventRef/batchRef.
- Source aggregate revisions.
- Target idempotency keys scoped properly by tenant.
- Deduplication across retry/time windows.
- Exactly-once *effects* only when design supports it, never assumed from broker delivery semantics.
- Dead-letter retention/owners and reprocessing plans.
- Conflict resolution that never downgrades classification or resurrects deletions.
- Target transaction commit evidence.
- Negative tests for duplicate delivery/replay.
- Event version/ordering gap detection.

### Example

```text
Source DOC-TEST-104:
  revision 9: CONTACT_UPDATED
  revision 10: CLASSIFIED_RESTRICTED
  revision 11: DELETED_TOMBSTONE

Delivery order:
  11, 9, 10, 11(retry)

Expected:
  target stays deleted/restricted as required by current policy
  no stale data recreated from revisions 9 or 10
  duplicate rev11 is idempotent
  evidence records stale replay attempts and target verification
```

**COUNT DISTINCT eventRef** can still fail if two events for the same operation carry distinct IDs; enforce business idempotency and canonical source revisions.

## 21. Migration and the deletion ledger: preventing data resurrection

Migrations often read historical snapshots, risking reintroducing deleted records.

### Fundamental invariant

Whenever a record holds an effective deletion decision at target serving time, that data **must never appear on active serving paths** simply because an older snapshot contained it.

```mermaid
flowchart TD
  B["Source snapshot with historic records"] --> STAGE["Quarantine/staging ingest"]
  D["Current deletion/hold/retention ledger"] --> GATE["Eligibility + version reconciliation"]
  STAGE --> GATE
  GATE --> DEC{"Allowed to serve/process?"}
  DEC -- "No: deleted/expired/unapproved" --> X["Suppress, delete or restricted-hold handling"]
  DEC -- "Yes" --> PUB["Target activation with current controls"]
  PUB --> CHECK["Negative tests + tombstone replay checks"]
  CHECK --> EVID["Scoped migration evidence"]
  X --> EVID
```

### Evidence

- Source record ID + latest authoritative source revision.
- Delete tombstones/versions/subject scope.
- Retention/purpose expiries and hold exceptions.
- Per-target reconciliation run results.
- Target not-found/read-denial or authorized alternate proof.
- Caches/search/AI indexes/processors/backups statuses.
- Replay guard and restore gate test outcomes.
- PENDING/UNKNOWN with owner wherever copies cannot be observed.
- Post-cutover monitoring catching regressions.

### Legal hold handling

Records under legal hold should not necessarily return to general business serving. Route them to restricted preservation storage/limited processing per hold basis and current access policies rather than mixing into active serving datasets when disallowed.

## 22. Retention-policy migration: never copy the wrong TTL

Source records may carry **collectedAt**, **purposeEndAt**, **retentionClass**, **holdRef**, and **expiryAt**. During target migration, avoid:

- Setting `createdAt=now()` and restarting retention clocks.
- Defaulting all records to the longest retention tier.
- Dropping source/country/processing-activity policies.
- Treating `UNKNOWN` as never-expire.
- Losing timezone/precision and triggering premature or late deletion.
- Letting stale source fields override current hold decisions.
- Shortening retention in breach of preservation duties.
- Changing storage classes without adjusting access/expiry.
- Using cache TTLs as proof of physical backup erasure.
- Losing track of object versions and derived data.

### Example

```text
Source:
  collectedAt = 2025-04-01
  retentionEndsAt = 2026-12-01
  sourceRevision = 8
Migration:
  loadAt = 2026-11-30

Incorrect:
  target.retentionEndsAt = 2027-11-30  // 1-year-after-load
Correct:
  preserve approved effective expiry,
  re-evaluate current policy/hold,
  verify target scheduling and restrictions.
```

**Never assume one universal retention duration**; record `retentionPolicyRef` and approved exception semantics per data class and purpose.

## 23. Legal holds and regulatory/contractual obligations in migration

Migrations can affect records requiring preservation:

- Accounting/financial records under specific mandates.
- Investigation/forensic artifacts.
- Records under dispute/litigation holds.
- Contract/processor termination obligations.
- Regulatory preservation constraints.
- Pending privacy/subject-rights requests.
- Historical versions retained per policy.
- Incident evidence in restricted vaults.

### Mandatory outcome separation

| Condition | Target disposition | Evidence |
| --- | --- | --- |
| Approved migrate for active purpose | Scoped active target | Approval, mapping, runtime tests |
| Expired without hold | Exclude/delete | Policy ref, tombstone, target absence |
| Valid legal hold | Restricted preservation target | Hold authority/scope/access |
| Hold expired/released | Re-evaluate deletion/migration | Revisioned decision |
| Incomplete legal decision | Quarantine/UNKNOWN | Owner; no silent serving |
| Processor copy subject to contract | Scoped request/restriction | ACK/attestation/visibility |

**"Not migrated" does not mean "source deleted"**; separate source retention/disposal proof is still required. Conversely, under a valid hold, teams must never erase preserved records just to reach zero copies.

## 24. Access migration: policies and effective permissions

Changing IAM/role mappings can unintentionally widen access:

- Legacy `viewer` role carries different semantics from target `reader`.
- Target IAM defaults differ.
- Row-level security remains disabled.
- Tenant discriminators failed to migrate accurately.
- Service accounts hold wildcard permissions.
- Audit/service principals lack purpose constraints.
- Signed share URLs get reused.
- Public CDN website hosting enables by default.
- Debug endpoints/DB snapshots turn public.
- Processor support/admin access shifts.
- Backup restore accounts inherit privileged defaults.
- Data export endpoints omit classification checks prior to serving.

### Evidence gates

1. Legacy->target role mappings reviewed.
2. Effective IAM/RBAC/ABAC policies inspected per target account/region.
3. Synthetic allow/deny tests run per actor/tenant/purpose.
4. Cross-tenant IDOR/BOLA negative tests passed.
5. Sensitive field masking/projection tests passed.
6. Break-glass policies and audits in place.
7. Legacy/source credentials expired/revoked.
8. Public exposure surfaces scanned within approved scope.
9. Logs contain no raw tokens/auth headers.
10. Change/deployment evidence tied to exact revisions.

**An encrypted target does not replace authorization.** Encryption at rest lowers certain risks without stopping application admins/users from downloading unauthorized data via APIs.

## 25. Encryption and key migration evidence

Key transitions require verifying:

- KMS/HSM/key alias identities and ownership.
- Approved encryption algorithms and protocol versions.
- Source/target key grants and principals.
- Key material exportability/protection assumptions.
- Key wrapping/rewrapping operations.
- Cryptographic integrity/MAC of ciphertexts.
- Envelope encryption metadata/versions.
- Rotation schedules and revoked legacy access.
- Backup/replica key dependencies.
- Crypto-erasure feasibility and independent plaintext copies.
- Regional/processor access boundaries.
- Recovery drills and disaster scenarios.

### Do not overclaim

- **Encrypted transfer** does not guarantee authorized recipients and purposes.
- **Key rotated** does not prove old plaintexts/logs were erased.
- **Key destroyed** does not automatically prove physical erasure across all independent plaintext copies.
- **Ciphertext checksum passing** does not verify schema/tenant/label accuracy.
- **Signed manifest** does not prove signer authority if key trust goes unverified.

An overly broad KMS grant can cause exposure even when target bucket storage policies look private.

## 26. Object migration: versions, metadata, CDN, and attachments

For ID scans/PDFs/log archives:

| Property | Verification |
| --- | --- |
| Logical object identity | Source objectRef <-> targetRef stays stable |
| Version/generation | Migrate exact versions carrying valid purpose/holds |
| Content integrity | Canonical bytes/digests verified across trust boundaries |
| Metadata | EXIF/PDF/filenames/signed tags inspected |
| Classification | Source labels inherited/reviewed accurately |
| Access | ACLs/tenant/source grants and signed URL semantics |
| Region | Approved locations/processors/replication |
| Retention | Object lifecycle noncurrent versions/expiries |
| CDN/cache | Zero unintended public cached previews |
| Thumbnails/OCR | Derived outputs and source lineage |
| Deletion | Tombstones and old versions/backup rules |
| Cleanup | Staging copies, export links, processor files |
| Evidence | Manifests + per-target tests and unknowns |

### Common mistake

Migrating current object v5 while leaving v2 in an old public bucket; source decommission reports complete while v2 remains publicly reachable. **Target migration success and source decommission completeness must be separate claims.**

## 27. API/message contract migration evidence

Changing producer/consumer schemas can leak data:

- Legacy full-entity event -> target status-only event.
- Old API responses leaking extra identity fields.
- Unknown JSON properties preserved automatically.
- Headers/URLs leaking tokens in telemetry.
- Events carrying stale classification/tenant context.
- DLQs retaining raw payloads past retention.
- Kafka/CDC replays resurrecting tombstoned data.
- Dual-publishing replicating data across two vendors.
- Consumers failing open when purpose/labels are absent.
- Old API versions used post-cutover.
- Webhook recipients switching accounts/regions.

### Validation

- Contract tests for approved projections.
- Negative tests for extra/untrusted fields.
- Source revision/classification/tenant bindings.
- Event schema version compatibility.
- Producer/consumer inventories and subscriptions.
- Outbox/CDC/dedup applied watermarks.
- Dead-letter retention and replay guards.
- Egress policies + approved processor lists.
- Sink-side synthetic evidence where permitted.
- Deprecation/retirement proof for old endpoints.
- Zero raw PII in errors, traces, and metric labels.

### Question

**If an API returns the exact right payload yet access logs capture the full Authorization header, does migration PASS security/minimization?** No; remediation and no-raw log-path evidence are required.

## 28. Analytics/AI/RAG migration evidence

For analytics and AI:

- Data source/model lineage and approved usage/training settings.
- Query/view projections, row filters, tenant partitioning.
- Aggregation/small-group re-identification controls.
- RAG document/chunk/embedding sourceRefs.
- Vector index permissions and retrieval filters.
- Prompt/tool/eval/test artifacts and provider logs.
- Dataset release approvals and field/category labels.
- Deletion propagation to derived outputs.
- Provider/subprocessor storage accounts/tiers/regions.
- Model versions and retrieval behavior drift.
- Public demo endpoints/BI dashboard exports.
- Staging/benchmark synthetic fixture provenance.

### Claims to keep separate

1. **Feature data parity**: approved features carry accurate values/semantics.
2. **Purpose and minimization**: no extra raw identifiers carried along.
3. **Access parity**: no unauthorized or cross-tenant retrieval.
4. **Deletion compliance**: tombstoned sources stop serving from indexes.
5. **Processor obligations**: approved routing and retention.
6. **Model unlearning**: never infer unlearning from deleting source files/indexes once a model trained on them; require distinct technical methods and vendor scopes.

A vector embedding can remain linkable to sensitive sources. Never default it to `PUBLIC` merely because raw national ID numbers are absent from the embedding.

## 29. Migration with dev/test data and quality environments

**Dry-runs do not implicitly authorize copying production datasets to QA.**

### Safe options

- Synthetic fixtures mirroring schema/business invariants.
- Synthetic tenants A/B, fake ID documents, and fake tokens.
- Generated edge cases covering Unicode/NULLs/duplicates/decimals.
- Metamorphic/property tests over synthetic datasets.
- Aggregate hash/count verification inside restricted production boundaries when required.
- Controlled restricted sampling under approval, never dumping raw rows into CI logs.
- Isolated backup/restore tests and cleanup.
- Policy-approved de-identification with residual-risk reviews when purpose truly demands it.
- Developer access/use audits, TTLs, and nonprod inventories.

### Evidence

- Synthetic generator versions and source provenance.
- No prod->dev unauthorized transfer gates.
- Pre/post test environment scans.
- CI artifact/log retention and no-raw policies.
- Temporary fake object/broker DLQ purges.
- Test processor account/region allowlists.
- Test review reports and visibility limitations.

A file named `masked-prod-2026.csv` is **not automatically anonymous**; stable IDs, rare attributes, or mapping tables may allow re-identification.

## 30. Third-party, cross-region, and migration agreements

Migrations can alter:

- Cloud providers, legal entities, subprocessor chains.
- Data residency/regions.
- Data usage/training/retention settings.
- Support access roles.
- Logging and diagnostic exports.
- Encryption KMS ownership.
- Deletion SLAs/contracts.
- Availability of export/return/delete features.
- Backup/DR locations and immutable periods.
- Data transfer mechanisms.
- Incident/notification contacts.

### Evidence requirements

1. Approved processing activities and legal/contractual bases.
2. Effective DPAs/service terms and exact accounts/products/tiers.
3. Data field/category projection allowlists.
4. Cross-region transfer assessments where applicable.
5. Processor/subprocessor inventories.
6. Secure transfer/read/egress control evidence.
7. Target access/retention/deletion settings.
8. Vendor import and data acceptance receipts.
9. Vendor active-data completion/legacy deletion attestations.
10. Known backups/support copies/limitations.
11. Contract termination and access revocation evidence.
12. Owner risk decisions for unknown copies.

**A vendor's "migration successful" email does not prove old sources, backups, or logs were handled.** Tie attestations to exact timestamps/products/scopes and preserve unknown states.

## 31. Cutover gates: when may traffic switch?

Cutover requires more than "row count PASS" or "app health 200".

| Gate | Acceptance criterion (example) | Evidence |
| --- | --- | --- |
| Scope | Approved manifest/version and exceptions | ApprovalRef |
| Source baseline | Consistent snapshot/watermark | SnapshotRef |
| Data completeness | Keyed reconciliation meets approved criteria | ReconcileRef |
| Data correctness | Schemas, values, relations, nulls/precision | TestRunRef |
| Classification | Labels/categories inherited/reviewed | Policy/LabelTestRef |
| Minimization | Forbidden fields absent from target/sinks | NegativeTestRef |
| Tenant access | Cross-tenant denied within test scope | AuthzTestRef |
| Sharing | Approved recipients and regions only | EgressTestRef |
| Retention/hold | Current policies and exceptions mapped | LifecycleTestRef |
| Deletion | Tombstones/replay/restore gates tested | DeleteGateRef |
| Monitoring | No-raw telemetry, alerts, error budgets | ObservabilityRef |
| Recovery | Rollback plan and recovery methods tested | RollbackTestRef |
| Residual risk | PENDING/UNKNOWN have owners and approvals | ExceptionRef |
| Cutover sign-off | Required approvers with effective timestamps | DecisionRef |

### No single universal threshold

- For identity/finance, one cross-tenant mismatch can be a **hard stop** regardless of tiny error rates.
- For aggregate analytics, tiny variances may be acceptable when rules/impacts are approved.
- For security invariants (public exposure, raw secrets, tombstone resurrection), **never let overall PASS rates mask critical failures**.
- Legal holds and processor gaps may hold traffic/copies pending evidence.
- Business availability tradeoffs require review rather than unilaterally dropping privacy gates.

## 32. Rollback evidence: reverting must not strip new policies

Rollback can restore functionality while also:

- Re-exposing identity fields masked at target.
- Restoring snapshots holding deleted records.
- Routing traffic through legacy IAM.
- Sending events to offboarded processors.
- Reverting retention/hold rules to legacy defaults.
- Reconnecting public CDNs to old objects.
- Re-enabling debug raw-data logs.
- Triggering duplicate writes or double notifications.
- Losing event offsets/transaction consistency.
- Spawning extra temporary backups/exports.

### Rollback acceptance

```text
Before rollback:
  freeze writes / capture authoritative watermark
  preserve delete/hold/classification decision ledger
  establish source-target-delta reconciliation
  inspect expected lost-write window and compensation
  confirm security/processor routing policy on rollback target

During rollback:
  isolate old snapshot from serving
  apply current tombstones and current access/retention
  test synthetic tenant/isolation/egress
  only then enable traffic

After rollback:
  reconcile copies and dual-write drift
  retire temporary credentials and staging copies
  record incident/exception/approval/evidence
```

**"Rollback plan exists" does not prove rollback is safe**; run controlled drills/tests generating timestamped scoped artifacts.

## 33. Source decommission and legacy copies

Completing migration requires deciding the legacy source's fate:

- Is the source DB still accepting writes?
- Are old API versions/credentials/cached exports reachable?
- Were legacy service owners/access grants revoked?
- Do processors still receive source events?
- Are object versions and replicas still public?
- Until when must historical backups validly remain?
- Do logs/telemetry contain forgotten raw fields?
- Were source retention/holds reviewed?
- Were old dev/test clones/extracted dumps cleaned up?
- Do archives/DR paths serve reads outside approved purposes?
- Does the evidence vault enforce separate access and retention?
- Do contract terminations require return/delete notices?
- Do UNKNOWN copies outside inventory have owners?

### Per-target status

```text
SOURCE_ACTIVE_WRITES: STOPPED_VERIFIED
SOURCE_READS: RESTRICTED
OLD_CDN_PATH: VERIFIED_DENIED
STAGING_BUCKET: DELETION_VERIFIED
PROCESSOR_CACHE: ATTESTED_WITH_SCOPE
IMMUTABLE_BACKUP: CONTROLLED_PENDING_EXPIRY
UNREGISTERED_EXPORT: UNKNOWN_OWNER_ASSIGNED
OVERALL: CLOSED_WITH_LIMITATIONS or PENDING per approved policy
```

Never claim **all copies erased** while immutable backups remain or unexplored exports lack evidence. Keep **migration cutover complete** separate from **source/data lifecycle decommission complete**.

## 34. Migration evidence chain and chain-of-custody

An evidence record should contain:

- Unique `evidenceRef`, `migrationRef`, assertion/control.
- Source system/target system/tenant/region.
- Actor/collector/verifier identities.
- Source baseline ref, data categories, and classifications.
- Transformation/query/job versions.
- Source event time and observation/capture/ingestion/review times.
- Snapshot/LSN/offset and target applied watermarks.
- Artifact location as an **opaque ref**, never raw signed URLs.
- Integrity digests/signatures against trusted baselines when applicable.
- Sample population/selection/denominator.
- Result enum, exceptions, and limitations.
- Retention/holds, processor recipients, access grants.
- Prior evidenceRef/correction history and reviewer.

### A chain

```text
Approved data scope / policy decision
  -> trusted source snapshot (revision+position)
  -> authenticated extract + field projection
  -> transform run/version
  -> target apply/commit receipt
  -> independently computed reconciliation tests
  -> security/lifecycle negative tests
  -> reviewer acceptance with exceptions
  -> cutover and aftercare evidence package
```

**Payload hashes do not prove source truthfulness or sufficient mappings.** Even a signed manifest does not guarantee enough target tests ran. Chain-of-custody must unite provenance, authorization, versions, and methods.

## 35. Evidence privacy: avoid building a new PII store while proving migration

Certain evidence practices backfire:

- Exporting full source+target dumps into review spreadsheets.
- Pasting real emails/phones/IDs into test failure tickets.
- Logging full SQL bind values and request headers.
- Embedding raw customer records inside CI snapshot artifacts.
- Uploading samples to unapproved external AI tools.
- Sharing signed cloud URLs via chat for auditors.
- Saving permanent mapping tables of pseudonymized IDs.
- Retaining unredacted PDF screenshots without retention rules.
- Pasting backup key material into runbooks.
- Displaying exposed object paths on public dashboards.

### Metadata-safe alternative

```json
{
  "evidenceRef": "EVID-MIG-TEST-104",
  "migrationRef": "MIG-TEST-104",
  "assertionRef": "ASSERT-TENANT-PARITY",
  "sourceSnapshotRef": "SOURCE-SNAP-TEST-104",
  "targetRevisionRef": "TARGET-REV-TEST-104",
  "testMethodRef": "SYNTHETIC_CROSS_TENANT_NEGATIVE",
  "result": "VERIFIED_WITH_SCOPE",
  "evidenceVaultRef": "VAULT-TEST-104",
  "collectorRef": "COLLECTOR-TEST-104",
  "verifierRef": "REVIEWER-TEST-104",
  "observedAt": "2026-11-30T09:35:00Z",
  "scopeLimitationsRef": "TEST-TENANTS-ONLY"
}
```

This is **synthetic data**. In production, evidence vault access requires purpose/role/expiry/audit, and evidence itself is classified and retained/deleted per policy.

## 36. YAML: migration evidence policy and acceptance gates

The template below is a **specification requiring review**, not an executable workflow unless wired into live systems:

```yaml
migration_evidence:
  policy_id: MIGRATION-EVIDENCE-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-migration-control-owner

  identification:
    migration_ref: MIG-TEST-104
    source_system_ref: LEGACY-CASE-DB
    target_system_ref: NEW-CASE-PLATFORM
    source_environment: APPROVED-SOURCE
    target_environment: APPROVED-TARGET
    source_snapshot_ref: SOURCE-SNAPSHOT-TEST-104
    source_watermark_ref: SOURCE-LSN-TEST-104
    target_schema_ref: CASE-SCHEMA-V4
    transformation_ref: CASE-MAPPING-V3
    classification_policy_ref: DATA-CLASSIFICATION-V3
    purpose_policy_ref: CASE-VERIFICATION-V3

  scope:
    approved_population_ref: ELIGIBLE-POPULATION-TEST-104
    included_and_excluded_field_matrix: required
    tenant_and_region_boundaries: required
    processors_and_subprocessors: required_or_unknown
    subject_deletion_and_hold_ledger: required
    copy_and_staging_inventory: required
    unknown_source_or_target_assets: NOT_AUTO_IGNORED

  execution:
    source_position_and_isolation: required
    extract_query_and_field_projection_version: required
    transform_version_and_job_identity: required
    target_transaction_receipt: required
    idempotency_and_duplicate_handling: required
    cdc_applied_watermark_by_partition: required
    late_and_out_of_order_events: required
    no_raw_pii_in_general_logs: true

  assertions:
    intended_schema_and_semantics: required
    keyed_completeness_and_unexpected_records: required
    count_and_expected_transform_cardinality: required
    tenant_ownership_and_referential_integrity: required
    classification_no_unauthorized_downgrade: required
    purpose_field_minimization_and_absence: required
    runtime_access_and_external_egress: required
    retention_hold_deletion_preservation: required
    source_tombstone_prevents_resurrection: required
    backup_restore_current_ledger_gate: required

  evidence:
    control_assertion_result_ref: required
    collector_and_verifier_ref: required
    source_and_target_revision_refs: required
    timestamps_and_method: required
    population_denominator_and_coverage: required
    digest_or_integrity_ref_if_policy_requires: true
    evidence_limitations_and_unknowns: required
    raw_customer_data_in_general_registry: prohibited
    restricted_evidence_vault: required

  cutover:
    gate_policy_ref: MIGRATION-CUTOVER-GATE-V1
    security_and_privacy_hard_stops: required
    exception_risk_owner_approval: required
    rollback_quarantine_and_reconciliation: required
    post_cutover_replay_and_regression_monitoring: required

  decommission:
    old_source_access_restriction: required
    staging_copy_purge_verification: required
    source_backup_and_hold_mapping: required
    vendor_processor_attestation: scoped
    unresolved_copy_targets: PENDING_OR_UNKNOWN
    no_all_copies_erased_claim_without_proof: true

  governance:
    approval_ref: null
    required_reviewers:
      - source-data-owner
      - target-service-owner
      - data-security
      - privacy-and-legal
      - migration-operations
```

### Clarifying ambiguous branches

`required_or_unknown` means **missing visibility records UNKNOWN**, never ignored. `approval_ref: null` marks the example as unapproved. Gates like `classification_no_unauthorized_downgrade` must translate into enforceable rules and negative tests aligned with live taxonomies, not YAML alone.

## 37. YAML manifest for a migration batch

```yaml
migration_batch:
  schema_version: 1
  migration_ref: MIG-TEST-104
  run_ref: RUN-TEST-104
  batch_ref: BATCH-TEST-104
  source_system_ref: SOURCE-TEST
  target_system_ref: TARGET-TEST
  source_tenant_scope_ref: TENANT-TEST-A
  target_tenant_scope_ref: TENANT-TEST-A
  source_snapshot_ref: SNAPSHOT-TEST-104
  source_revision_range_ref: SOURCE-REV-RANGE-TEST
  extract_policy_ref: MINIMIZED-EXTRACT-V3
  transform_ref: TRANSFORM-TEST-V3
  target_schema_ref: SCHEMA-TEST-V4
  classification_policy_ref: CLASSIFY-TEST-V3
  retention_policy_ref: RETENTION-TEST-V3
  deletion_ledger_watermark_ref: DELETION-WATERMARK-TEST

  counts:
    source_total: 120000
    expired_excluded: 5000
    deleted_excluded: 2000
    duplicates_collapsed_from: 3000
    duplicates_collapsed_to: 1500
    expected_target: 111500
    observed_target: null

  verification:
    keyed_reconciliation: PENDING
    semantic_parity: PENDING
    classification_inheritance: PENDING
    minimization_no_forbidden_fields: PENDING
    cross_tenant_negative_test: PENDING
    tombstone_replay_test: PENDING
    cdc_watermark_applied: UNKNOWN
    staging_cleanup: PENDING
    backup_restore_gate: PENDING

  governance:
    reviewer_ref: null
    cutover_decision: NOT_APPROVED
    exceptions_ref: MIG-EXCEPTIONS-TEST
    evidence_package_ref: EVID-PACK-TEST-104
```

Illustrative counts rely on the **three exclusions being disjoint**. `observed_target: null` has no result yet and must never PASS. Save intermediate counts and merge rules to explain why expected target differs from source.

## 38. JSON Schema: a migration verification event

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "MigrationVerificationEventV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "eventRef",
    "migrationRef",
    "batchRef",
    "sourceSnapshotRef",
    "targetRevisionRef",
    "assertionRef",
    "verificationState",
    "methodRef",
    "observedAt"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "migrationRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "batchRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "sourceSnapshotRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "targetRevisionRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "sourceWatermarkRef": {"type": "string", "maxLength": 100},
    "targetWatermarkRef": {"type": "string", "maxLength": 100},
    "assertionRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "controlRef": {"type": "string", "maxLength": 100},
    "sourceSystemRef": {"type": "string", "maxLength": 100},
    "targetSystemRef": {"type": "string", "maxLength": 100},
    "scopeRef": {"type": "string", "maxLength": 120},
    "sourceSchemaVersionRef": {"type": "string", "maxLength": 100},
    "targetSchemaVersionRef": {"type": "string", "maxLength": 100},
    "transformVersionRef": {"type": "string", "maxLength": 100},
    "classificationPolicyRef": {"type": "string", "maxLength": 100},
    "verificationState": {
      "enum": [
        "UNREVIEWED", "PASS_WITH_SCOPE",
        "FAIL", "PENDING", "UNKNOWN", "NOT_APPLICABLE_WITH_BASIS"
      ]
    },
    "methodRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "observedAt": {"type": "string", "format": "date-time"},
    "capturedAt": {"type": "string", "format": "date-time"},
    "reviewedAt": {"type": "string", "format": "date-time"},
    "collectorRef": {"type": "string", "maxLength": 100},
    "verifierRef": {"type": "string", "maxLength": 100},
    "evidenceRef": {"type": "string", "maxLength": 120},
    "limitationsRef": {"type": "string", "maxLength": 120},
    "integrityDigestRef": {"type": "string", "maxLength": 120},
    "retentionPolicyRef": {"type": "string", "maxLength": 100}
  }
}
```

**Passing the schema checks only structural conformance against selected rules.** Production must also enforce:

- Authenticated collector/verifier permissions to submit events/declare PASS.
- Matching approved run versions for source/target/tenants/snapshots/transforms/policies.
- Accepted verification methods for the assertion backed by real evidence.
- Source snapshots/watermarks remain valid and unsuperseded.
- Sufficiently independent, time-valid reviewer/approver credentials.
- Authority/exception basis behind `NOT_APPLICABLE`, never self-assigned by scanners.
- ArtifactRefs resolve via restricted vaults without raw token URLs.
- Duplicate-key JSON/parser/Unicode/timestamp validation.
- Anti-replay/out-of-order overwrite prevention and eventRef idempotency.
- Complete population/source inventory.
- Retention/holds on evidence itself.
- Unknown targets never dropped automatically from cutover decisions.

## 39. PostgreSQL: migration registry and evidence model

This schema is a **learning example**. Production needs access controls, partitioning, immutable event logs, data retention, code/review, and validation.

```sql
CREATE TABLE migration_runs (
    migration_ref             TEXT NOT NULL,
    run_ref                   TEXT PRIMARY KEY,
    source_system_ref         TEXT NOT NULL,
    target_system_ref         TEXT NOT NULL,
    source_snapshot_ref       TEXT NOT NULL,
    source_watermark_ref      TEXT NOT NULL,
    transform_version_ref     TEXT NOT NULL,
    policy_version_ref        TEXT NOT NULL,
    run_state                 TEXT NOT NULL,
    started_at                TIMESTAMPTZ NOT NULL,
    completed_at              TIMESTAMPTZ
);

CREATE TABLE migration_asset_scope (
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    source_asset_ref          TEXT NOT NULL,
    tenant_scope_ref          TEXT NOT NULL,
    source_revision_ref       TEXT NOT NULL,
    inclusion_decision        TEXT NOT NULL,
    exclusion_reason_ref      TEXT,
    expected_target_asset_ref TEXT,
    classification_ref        TEXT NOT NULL,
    purpose_ref               TEXT NOT NULL,
    retention_policy_ref      TEXT NOT NULL,
    PRIMARY KEY (run_ref, source_asset_ref, tenant_scope_ref)
);

CREATE TABLE migration_target_facts (
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    target_asset_ref          TEXT NOT NULL,
    tenant_scope_ref          TEXT NOT NULL,
    source_asset_ref          TEXT,
    source_revision_ref       TEXT,
    target_revision_ref       TEXT NOT NULL,
    target_state              TEXT NOT NULL,
    observed_at               TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_ref, target_asset_ref, tenant_scope_ref)
);

CREATE TABLE migration_verification_events (
    event_ref                 TEXT PRIMARY KEY,
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    assertion_ref             TEXT NOT NULL,
    method_ref                TEXT NOT NULL,
    result_state              TEXT NOT NULL,
    source_watermark_ref      TEXT,
    target_watermark_ref      TEXT,
    evidence_ref              TEXT NOT NULL,
    reviewer_ref              TEXT,
    observed_at               TIMESTAMPTZ NOT NULL,
    recorded_at               TIMESTAMPTZ NOT NULL,
    limitations_ref           TEXT
);

CREATE TABLE migration_cutover_decisions (
    decision_ref              TEXT PRIMARY KEY,
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    decision_state            TEXT NOT NULL,
    gate_policy_ref           TEXT NOT NULL,
    approved_by_ref           TEXT NOT NULL,
    evidence_bundle_ref       TEXT NOT NULL,
    effective_at              TIMESTAMPTZ NOT NULL,
    recorded_at               TIMESTAMPTZ NOT NULL
);

CREATE TABLE migration_copy_cleanup (
    cleanup_ref               TEXT PRIMARY KEY,
    run_ref                   TEXT NOT NULL REFERENCES migration_runs(run_ref),
    target_copy_ref           TEXT NOT NULL,
    copy_type                 TEXT NOT NULL,
    owner_ref                 TEXT NOT NULL,
    cleanup_state             TEXT NOT NULL,
    evidence_ref              TEXT,
    retention_hold_ref        TEXT,
    verified_at               TIMESTAMPTZ
);
```

### Constraints still needed

- Asset scope should key on stable source identities + right tenants; if sourceAssetRef is not globally unique, namespace it.
- Effective source-to-target mappings can be **1:n/n:1**; sample tables alone cannot handle merges/splits, requiring mapping bridges and event history.
- Target observation snapshots must bind to batch/cutoffs rather than reconstructing historical runs from live current state arbitrarily.
- Clients must not self-declare reviewer/evidence PASS events lacking authority.
- Source data evidence requires read-only/non-raw semantics.
- Use immutable corrections instead of overwriting `run_state` where audit history is needed.
- Relational constraints do not catch shadow copies/processor exports.
- Reference IDs can still be sensitive and need RLS/access audits.
- `migration_copy_cleanup` needs per-target verification methods and separate ACK/physical expiry states in production.

## 40. SQL: detecting missing, unexpected, and cross-tenant targets

Assuming an approved 1:1 mapping batch, `migration_asset_scope` stores eligible rows with `inclusion_decision='INCLUDE'` and expected target keys. Queries operate on refs only, outputting zero raw production values.

### Source assets missing at target

```sql
SELECT
    s.run_ref,
    s.source_asset_ref,
    s.tenant_scope_ref,
    s.expected_target_asset_ref
FROM migration_asset_scope s
LEFT JOIN migration_target_facts t
  ON t.run_ref = s.run_ref
 AND t.target_asset_ref = s.expected_target_asset_ref
 AND t.tenant_scope_ref = s.tenant_scope_ref
WHERE s.run_ref = 'RUN-TEST-104'
  AND s.inclusion_decision = 'INCLUDE'
  AND t.target_asset_ref IS NULL;
```

### Target records outside approved scope

```sql
SELECT
    t.run_ref,
    t.target_asset_ref,
    t.tenant_scope_ref
FROM migration_target_facts t
LEFT JOIN migration_asset_scope s
  ON s.run_ref = t.run_ref
 AND s.expected_target_asset_ref = t.target_asset_ref
 AND s.tenant_scope_ref = t.tenant_scope_ref
 AND s.inclusion_decision = 'INCLUDE'
WHERE t.run_ref = 'RUN-TEST-104'
  AND s.source_asset_ref IS NULL;
```

### Detect cross-tenant mappings (illustrative)

```sql
SELECT
    s.source_asset_ref,
    s.tenant_scope_ref AS expected_tenant_ref,
    t.tenant_scope_ref AS actual_tenant_ref
FROM migration_asset_scope s
JOIN migration_target_facts t
  ON t.run_ref = s.run_ref
 AND t.target_asset_ref = s.expected_target_asset_ref
WHERE s.run_ref = 'RUN-TEST-104'
  AND s.inclusion_decision = 'INCLUDE'
  AND s.tenant_scope_ref <> t.tenant_scope_ref;
```

**Limitations:** If target IDs intentionally split/merge or re-map differently, an approved mapping bridge is needed. When a target row gets assigned the wrong tenant under a colliding ID, cross-tenant queries remain helpful; missing/unexpected queries alone never guarantee all sourceRevisions, values, labels, and retention align. Joins must respect run/snapshot/version and assume complete source inventory. Never conclude "0 missing = migration completely accurate".

## 41. Python: semantic reconciliation on synthetic source–target

The example below checks **source eligible -> target expected**, covering identity/tenants, classifications, projections, tombstones, unexpected keys, and value semantics. This is simulated code and does not run against or read production datasets.

```python
from dataclasses import dataclass

LEVEL_RANK = {
    "PUBLIC": 0,
    "INTERNAL": 1,
    "CONFIDENTIAL": 2,
    "RESTRICTED": 3
}

@dataclass(frozen=True)
class SourceRow:
    tenant: str
    asset: str
    status: str
    classification: str
    revision: int
    eligible: bool
    deleted: bool

@dataclass(frozen=True)
class TargetRow:
    tenant: str
    asset: str
    status: str
    classification: str
    source_revision: int
    fields: tuple[str, ...]

@dataclass(frozen=True)
class ReconcileResult:
    expected_count: int
    target_count: int
    missing: tuple[tuple[str, str], ...]
    unexpected: tuple[tuple[str, str], ...]
    wrong_values: tuple[tuple[str, str], ...]
    weakened_labels: tuple[tuple[str, str], ...]
    forbidden_fields: tuple[tuple[str, str], ...]
    duplicated: tuple[tuple[str, str], ...]
    stale_revisions: tuple[tuple[str, str], ...]

ALLOWED_FIELDS = {
    "tenant", "asset", "status",
    "classification", "source_revision"
}

def reconcile(
    sources: list[SourceRow],
    targets: list[TargetRow]
) -> ReconcileResult:
    eligible = {
        (s.tenant, s.asset): s
        for s in sources if s.eligible and not s.deleted
    }
    # In a production implementation, detect duplicate source keys
    # before building a dictionary; this fixture assumes unique source.
    actual: dict[tuple[str, str], TargetRow] = {}
    duplicate_keys: set[tuple[str, str]] = set()
    for t in targets:
        key = (t.tenant, t.asset)
        if key in actual:
            duplicate_keys.add(key)
        else:
            actual[key] = t

    expected_keys = set(eligible)
    actual_keys = set(actual)
    missing = expected_keys - actual_keys
    unexpected = actual_keys - expected_keys

    wrong_values = set()
    weakened = set()
    forbidden = set()
    stale = set()
    for key in expected_keys & actual_keys:
        src, dst = eligible[key], actual[key]
        if src.status != dst.status:
            wrong_values.add(key)
        if LEVEL_RANK[dst.classification] < LEVEL_RANK[src.classification]:
            weakened.add(key)
        if set(dst.fields) - ALLOWED_FIELDS:
            forbidden.add(key)
        if dst.source_revision != src.revision:
            stale.add(key)

    return ReconcileResult(
        expected_count=len(eligible),
        target_count=len(targets),
        missing=tuple(sorted(missing)),
        unexpected=tuple(sorted(unexpected)),
        wrong_values=tuple(sorted(wrong_values)),
        weakened_labels=tuple(sorted(weakened)),
        forbidden_fields=tuple(sorted(forbidden)),
        duplicated=tuple(sorted(duplicate_keys)),
        stale_revisions=tuple(sorted(stale))
    )

SAMPLE_SOURCES = [
    SourceRow("T-A", "DOC-1", "VERIFIED", "RESTRICTED", 4, True, False),
    SourceRow("T-A", "DOC-2", "PENDING", "CONFIDENTIAL", 7, True, False),
    SourceRow("T-A", "DOC-3", "DELETED", "RESTRICTED", 8, True, True)
]

SAMPLE_TARGETS = [
    TargetRow(
        "T-A", "DOC-1", "VERIFIED", "RESTRICTED", 4,
        ("tenant", "asset", "status", "classification", "source_revision")
    ),
    TargetRow(
        "T-A", "DOC-2", "PENDING", "CONFIDENTIAL", 7,
        ("tenant", "asset", "status", "classification", "source_revision")
    )
]
r = reconcile(SAMPLE_SOURCES, SAMPLE_TARGETS)
assert r.expected_count == 2
assert r.target_count == 2
assert not any((
    r.missing, r.unexpected, r.wrong_values,
    r.weakened_labels, r.forbidden_fields,
    r.duplicated, r.stale_revisions
))
```

### Critical limitations

- Never build a `dict comprehension` over sources holding duplicate keys without checking first; this fixture assumes unique sources.
- Level ranks are an **illustrative taxonomy**; sensitivities carry categories/tenant/purpose constraints unexpressible by a single rank integer.
- Approved exact-output declassification may be lawful yet requires its own workflow.
- Checking fields solely via self-declared `TargetRow.fields` is insufficient; rely on **trusted schema/runtime sink evidence**.
- Out-of-inventory data absent from inputs goes undetected; inventory reconciliation is still required.
- Status parity alone never proves full business semantics across all attributes.
- This sample function ignores processors, caches, backups, access, encryption, and holds.
- Never run against production PII; rely on synthetic fixtures and restricted metadata-only checks.

## 42. Unit tests: matching counts still FAIL

Continuing from definitions in Section 41:

```python
def src(asset, status="PENDING", level="RESTRICTED",
        rev=1, deleted=False, tenant="T-A"):
    return SourceRow(tenant, asset, status, level, rev, True, deleted)

def dst(asset, status="PENDING", level="RESTRICTED",
        rev=1, fields=None, tenant="T-A"):
    names = fields or (
        "tenant", "asset", "status", "classification", "source_revision"
    )
    return TargetRow(tenant, asset, status, level, rev, tuple(names))

def test_parity_with_wrong_values():
    result = reconcile(
        [src("DOC-X", status="VERIFIED")],
        [dst("DOC-X", status="PENDING")]
    )
    assert result.expected_count == result.target_count == 1
    assert result.wrong_values == (("T-A", "DOC-X"),)

def test_restricted_label_must_not_drop():
    result = reconcile(
        [src("DOC-Y", level="RESTRICTED")],
        [dst("DOC-Y", level="INTERNAL")]
    )
    assert result.weakened_labels == (("T-A", "DOC-Y"),)

def test_no_forbidden_legacy_fields():
    bad = (
        "tenant", "asset", "status",
        "classification", "source_revision", "legacyIdentityImage"
    )
    result = reconcile([src("DOC-Z")], [dst("DOC-Z", fields=bad)])
    assert result.forbidden_fields == (("T-A", "DOC-Z"),)

def test_deleted_data_must_not_be_reintroduced():
    result = reconcile(
        [src("DOC-DELETED", deleted=True)],
        [dst("DOC-DELETED")]
    )
    assert result.unexpected == (("T-A", "DOC-DELETED"),)

def test_cross_tenant_key_is_not_equivalent():
    result = reconcile(
        [src("DOC-T", tenant="T-A")],
        [dst("DOC-T", tenant="T-B")]
    )
    assert result.missing == (("T-A", "DOC-T"),)
    assert result.unexpected == (("T-B", "DOC-T"),)

def test_outdated_revision_is_rejected():
    result = reconcile([src("DOC-R", rev=12)], [dst("DOC-R", rev=11)])
    assert result.stale_revisions == (("T-A", "DOC-R"),)

def test_duplicates_are_not_silent():
    result = reconcile(
        [src("DOC-D")],
        [dst("DOC-D"), dst("DOC-D")]
    )
    assert result.duplicated == (("T-A", "DOC-D"),)

for fn in (
    test_parity_with_wrong_values,
    test_restricted_label_must_not_drop,
    test_no_forbidden_legacy_fields,
    test_deleted_data_must_not_be_reintroduced,
    test_cross_tenant_key_is_not_equivalent,
    test_outdated_revision_is_rejected,
    test_duplicates_are_not_silent
):
    fn()
```

**These tests are author-written illustrative examples, not a suite executed while writing this lesson.** They demonstrate the invariant: even when counts match, wrong values/labels/fields/tenants/revisions must FAIL; and inflated target counts caused by duplicates must never slip past silently.

## 43. Java/Spring Boot: evidence intake never self-approves PASS

A migration worker may post a "reconciled" result. The callback service must never let clients promote state to `CUTOVER_APPROVED`.

```java
package example.migration;

import java.time.OffsetDateTime;

public record MigrationEvidenceSubmission(
    String migrationRef,
    String batchRef,
    String assertionRef,
    String sourceSnapshotRef,
    String targetRevisionRef,
    String methodRef,
    String evidenceRef,
    OffsetDateTime observedAt
) {}

public record AuthenticatedCollector(
    String serviceIdentityRef,
    String environmentRef
) {}

public record EvidenceReceipt(
    String evidenceRef,
    String state
) {}
```

Illustrative service boundary:

```java
package example.migration;

public final class MigrationEvidenceIntake {
    private final MigrationRegistry registry;
    private final CollectorAuthorizer authorizer;
    private final EvidenceLedger ledger;
    private final AuditWriter audit;

    public MigrationEvidenceIntake(
        MigrationRegistry registry,
        CollectorAuthorizer authorizer,
        EvidenceLedger ledger,
        AuditWriter audit
    ) {
        this.registry = registry;
        this.authorizer = authorizer;
        this.ledger = ledger;
        this.audit = audit;
    }

    public EvidenceReceipt receive(
        AuthenticatedCollector caller,
        MigrationEvidenceSubmission submission
    ) {
        var run = registry.requireApprovedRun(
            submission.migrationRef(), submission.batchRef()
        );
        authorizer.requireAllowedAssertionAndSource(
            caller,
            run,
            submission.assertionRef(),
            submission.sourceSnapshotRef(),
            submission.targetRevisionRef(),
            submission.methodRef()
        );

        // Client supplies evidence; a separate trusted reviewer
        // determines whether the assertion passes.
        var item = ledger.recordAsPendingReview(
            run, submission, caller.serviceIdentityRef()
        );

        audit.writeMetadataOnly(
            item.evidenceRef(),
            item.assertionRef(),
            "MIGRATION_EVIDENCE_RECEIVED"
        );

        return new EvidenceReceipt(
            item.evidenceRef(), "REVIEW_REQUIRED"
        );
    }
}
```

The external interfaces referenced alongside the three records and service **do not compile standalone**. Production needs mTLS/signed identities, idempotency, approved run versions/tenants/regions, trusted event source timestamps, vault reference validation, zero raw PII, authorization separation, reviewer decisions, durable transactions/outbox, timeout/fail-safe rules, audit/history, and anomaly alerts.

### If a callback reports "100% success"

That is solely a **claim from the worker**, not a cutover decision. Reviewers/gate services must verify target evidence, methods, source/target versions, coverage, hard stops, and approved exceptions prior to acceptance.

## 44. Post-cutover monitoring: acceptance does not stop at traffic switch

A migration may PASS at cutover yet suffer regressions from:

- CDC lag and retries failing to stop.
- Legacy producers emitting events into old/new targets.
- Caches/search rebuilding from stale sources.
- Access grants/secret sharing drifting post-cutover.
- Retention TTL jobs running on new clocks.
- Backup restores or failovers loading old snapshots.
- Processor webhooks routing back to old accounts.
- Model/AI indexes retaining deleted source data.
- Unpurged staging buckets.
- Incident remediation reopening old paths.
- Newly onboarded tenants uncovered by policy.
- Schema evolution stripping classification tags.

### Operational metrics to track

| Metric | Question | Pitfall |
| --- | --- | --- |
| `migrated_assets_verified` | How many assets passed checks? | Not equal to total clean copies |
| `eligible_source_coverage` | Are inventories/filters complete? | Missing data is not zero |
| `keyed_reconciliation_mismatch` | Any missing/extra/mismatched keys? | Missed by counts alone |
| `value_semantic_mismatch` | Are business values/precision right? | Tolerances require approval |
| `cross_tenant_mismatch` | Are any tenant mappings wrong? | Single error can hard-stop |
| `classification_downgrade_findings` | Broken label inheritance? | Unknown never defaults public |
| `forbidden_field_exposures` | Excess data in APIs/logs/processors? | Limited sink coverage |
| `cdc_applied_lag` | Up to where has target applied? | Read offset differs from commit |
| `out_of_order_rejected` | Were stale events blocked? | High counts signal attacks/bugs |
| `deleted_asset_reintroduction` | Were tombstones violated? | Critical finding |
| `retention_hold_mismatches` | Wrong TTL/hold? | Never auto-restart retention |
| `processor_copy_unknown` | What do third parties retain? | ACK is insufficient |
| `staging_cleanup_pending` | Do temp copies have owners? | Configured TTL ≠ verified |
| `source_decommission_backlog` | Old paths/grants lingering? | Cutover ≠ decommission |
| `evidence_freshness_gap` | Do checks match current revisions? | Old passes turn stale |
| `cutover_gate_exceptions` | Do hard stops/waivers remain? | Exclusions inflate metrics |
| `rollback_readiness` | Are quarantine/ledger gates tested? | Having a plan is insufficient |
| `backup_restore_regressions` | Do old snapshots revive data? | DR paths stay under-tested |

**Never optimize solely for target row counts or throughput.** A fast migration with tiny data loss still breaches privacy if all new records open up to all authenticated users.

### Alerts

- Source/target count drift exceeding **approved criteria**.
- New restricted asset showing a lowered effective target label.
- Synthetic cross-tenant canary read succeeding unauthorized.
- Tombstoned record served again.
- CDC lag breaching cutover gates or DLQs rising.
- Unknown data category/object version transferred unreviewed.
- New processor destination outside allowlists.
- Staging temporary copy past TTL or flagged public-exposure candidate.
- Source backup/restore paths lacking the current deletion ledger.
- Evidence collector losing permissions, stalling PASS coverage updates.

Alerts carry **owner, severity/risk tier, evidenceRef, action, and current confidence**, omitting raw customer IDs/credentials.

## 45. Synthetic canaries for migration evidence

Instead of copying production data for testing, craft fake assets intentionally carrying protected properties:

```json
{
  "fixtureRef": "FIX-MIGRATION-TEST-104",
  "sourceSystemRef": "SYNTHETIC-LEGACY-TEST",
  "targetSystemRef": "SYNTHETIC-NEW-TEST",
  "tenantRef": "TENANT-TEST-A",
  "assetRef": "DOC-SYNTHETIC-104",
  "sourceRevision": 12,
  "classificationRef": "RESTRICTED_TEST",
  "purposeRef": "CASE_VERIFICATION",
  "fakeEmail": "migration-canary@example.test",
  "fakeDocumentId": "SYNTHETIC_ID_6K2",
  "fakeToken": "FAKE_MIGRATION_SECRET_6K2",
  "marker": "SYNTHETIC_MIGRATION_CANARY_6K2",
  "sourceEnvironment": "ISOLATED_TEST"
}
```

### E2E assertions

```text
GIVEN a source asset with authoritative RESTRICTED_TEST label
WHEN transform/load migrates the asset
THEN target label remains at least as restrictive
 AND source revision and policy version remain traceable

GIVEN a status-only approved target purpose
WHEN projection produces output
THEN identity image, raw fake token, and old session fields are absent
 AND permitted status/opaque refs are preserved

GIVEN an unauthorized synthetic tenant-B actor
WHEN reading migrated tenant-A asset by API/cache/search
THEN all tested read paths deny access
 AND negative-test evidence is retained with scope

GIVEN a source delete tombstone revision 13
WHEN snapshot revision 12 or CDC revision 11 is replayed
THEN data cannot be reactivated
 AND old-event rejection is recorded

GIVEN the migration worker reports success
WHEN one object version remains public in test staging
THEN security/copy-cleanup gate fails
 AND cutover decision is not auto-approved

GIVEN processor test API returns HTTP 202 accepted
WHEN no deletion or transfer-completion verification exists
THEN processor evidence remains PENDING/UNKNOWN

GIVEN rollback restores an earlier synthetic snapshot
WHEN serving gate evaluates current deletion and hold ledgers
THEN stale deleted record stays suppressed
 AND allowed held data remains restricted

GIVEN collector IAM rights disappear
WHEN audit package is generated
THEN coverage decreases and UNKNOWN is reported
 AND no global 100% migration claim is produced
```

### Canary limitations

- Canaries check strictly the **executed paths/methods/versions/regions/tenants**.
- Exact marker searches do not spot every encoded/hashed/derived copy.
- Test accounts do not guarantee identical production policies along every edge.
- Never use live secrets, real customer emails, or real ID photos.
- Never create public cloud buckets holding production assets just to demonstrate a bug.
- Vendor/processor tests need authorized accounts/purposes/contracts.
- Test evidence carries its own retention/cleanup and access policies.
- Snapshot/quarantine restores must never auto-open serving APIs.

## 46. Migration evidence test matrix

| ID | Condition | Expected assertion |
| --- | --- | --- |
| ME-001 | Manifest lacks approved source scope | BLOCK/REVIEW |
| ME-002 | Data owner approval mismatches purpose | NOT_APPROVED |
| ME-003 | Source snapshot lacks consistent watermark | Evidence insufficient |
| ME-004 | Target count equals source yet row keys differ | FAIL |
| ME-005 | Target count matches yet tenants swapped | FAIL/HARD_STOP |
| ME-006 | Approved field projection removes unneeded fields | PASS if target parity holds |
| ME-007 | Legacy secret copied into target logs | FAIL |
| ME-008 | Target defaults to PUBLIC when source is unknown | FAIL/RESTRICT |
| ME-009 | RESTRICTED source becomes INTERNAL unapproved | FAIL |
| ME-010 | Hash/token of PII treated as anonymous | Review linkability |
| ME-011 | Transformation version differs from approved version | Gate FAIL |
| ME-012 | Source schema changed post-freeze | Rebaseline/review |
| ME-013 | Source revision changed while target is stale | FAIL |
| ME-014 | Source count 120k, approved target 111.5k | May PASS under transform |
| ME-015 | Exclusion counts overlap without disclosure | Reconcile FAIL |
| ME-016 | Dedup wrongly merges two tenants sharing a hash | FAIL |
| ME-017 | Decimal rounding exceeds tolerance | FAIL |
| ME-018 | UTC offset/conversion corrupts deadlines | FAIL |
| ME-019 | NULL and missing equated against schema | FAIL |
| ME-020 | Nested JSON PII field unmapped | Review/minimization FAIL |
| ME-021 | Free text still contains restricted ID | Detection/label review |
| ME-022 | Object EXIF contains sensitive location | Metadata review |
| ME-023 | Old noncurrent object version stays public | FAIL/cleanup |
| ME-024 | CDN path still serves old preview | FAIL current path |
| ME-025 | Source snapshots retained validly for hold | Restricted target; no auto-purge |
| ME-026 | Retention ends reset to migration date | FAIL |
| ME-027 | HoldRef lost post-transfer | FAIL |
| ME-028 | Deleted record in snapshot loaded active | FAIL |
| ME-029 | Tombstone rev13 beats stale event rev11 | PASS test scope |
| ME-030 | Source CDC offset advanced while target apply failed | NOT_CAUGHT_UP |
| ME-031 | Duplicate event non-idempotent | FAIL |
| ME-032 | Kafka DLQ raw payload lacks retention | FAIL |
| ME-033 | Dual write commits one side only | Reconcile and repair |
| ME-034 | Event ordering lets stale classification override new | FAIL |
| ME-035 | Unknown processor added unapproved | Gate BLOCK |
| ME-036 | Vendor HTTP 202 on file ingest | Not import verification |
| ME-037 | Processor ACKs "deleted" while backups remain unknown | Scoped only |
| ME-038 | New region outside approved data residency | FAIL/REVIEW |
| ME-039 | Target encrypted yet all users can read | Access FAIL |
| ME-040 | Cross-tenant API read succeeds | HARD_STOP |
| ME-041 | Client header `classification=PUBLIC` trusted | FAIL |
| ME-042 | Target IAM defaults too broad | FAIL |
| ME-043 | Legacy service account survives post-decommission | Cleanup PENDING |
| ME-044 | Old file URL stays public post-cutover | FAIL |
| ME-045 | Target key rewrap passes with wrong KMS grant | Security FAIL |
| ME-046 | Staging object TTL configured, cleanup unverified | PENDING |
| ME-047 | Debug log writes raw customer identity | FAIL |
| ME-048 | CI sample includes production records | No-prod-copy policy FAIL |
| ME-049 | Masked dataset still linkable via stable userRef | Privacy review |
| ME-050 | RAG retrieval drops tenant filter | FAIL |
| ME-051 | Source deleted while vector chunks survive | Deletion FAIL |
| ME-052 | Model file delete reported as model unlearning | Unsupported claim |
| ME-053 | Analytics aggregate has group size 1 | Re-identification review |
| ME-054 | Expected 1:n split queried as 1:1 | Wrong reconciliation method |
| ME-055 | Foreign-key relationship broken | FAIL |
| ME-056 | Import job succeeds while target DB tx rolled back | FAIL |
| ME-057 | Scanner lacks IAM permission | UNKNOWN/coverage gap |
| ME-058 | Test sample draws only from successful batches | Denominator bias |
| ME-059 | Digest matches yet source log missed events | Completeness FAIL |
| ME-060 | Evidence source version differs from period | Stale/invalid |
| ME-061 | Vendor attestation mismatches product/account | Scope mismatch |
| ME-062 | Reviewer lacks cutover authority | Deny |
| ME-063 | Cutover rule has failed hard stop yet aggregate 99% | BLOCK |
| ME-064 | Cutover approved despite zero rollback test | Policy exception required |
| ME-065 | Rollback revives deleted record | Gate FAIL |
| ME-066 | Rollback reopens public object version | Security FAIL |
| ME-067 | Source decommissioned while backups kept per policy | Separate scoped outcome |
| ME-068 | Old transfer credentials unrevoked | Cleanup PENDING |
| ME-069 | Hash baseline editable by the same untrusted worker | Integrity assurance limited |
| ME-070 | Evidence packet leaks raw signed URL | Reject/redact |
| ME-071 | Job completion report lacks target ledger | No all-copy claim |
| ME-072 | New copy discovered post-closure | Reopen/reconcile |
| ME-073 | SLO met while processor copies remain unknown | Incomplete assurance |
| ME-074 | Duplicate failure alerts spawn 2 incidents | Deduplicate to canonical incident |
| ME-075 | Synthetic canary missing from one log only | Scoped PASS, not global proof |
| ME-076 | Audit reviewer handed green cases only | Package completeness FAIL |
| ME-077 | Invalid hold used to exclude records | Authority review/FAIL |
| ME-078 | Data source absent from catalog | Discovery gap |
| ME-079 | Approved PUBLIC brochure migrated within exact scope | Allowed public |
| ME-080 | Publication version changes to include identity field | Re-review/block |
| ME-081 | Data deleted then historical snapshot restored | Current ledger guard required |
| ME-082 | Evidence timestamps out of order via clock skew | Source revision/time review |
| ME-083 | Target mutated post-verification | Refresh/recheck evidence |
| ME-084 | Vendor deletes active records, skips logs/backups | Scoped disposition, pending copies |
| ME-085 | Same record has two approved destinations | Track lineage to both; dedup properly |
| ME-086 | Target version unreadable due missing permissions | UNKNOWN not PASS |
| ME-087 | Reclassification policy escalates sensitivity post-load | Reconcile labels/access |
| ME-088 | Data source expires during prolonged migration | Re-evaluate eligibility |
| ME-089 | Source dashboard reads 0 errors while reports vanish | Invalid coverage |
| ME-090 | Evidence readback passes without security checks | Technical write ≠ academic QA |

### Test design

- **Positive:** accurate schemas/field projections, source revisions, idempotent CDC, authorized paths, current tombstones.
- **Negative:** wrong tenants, spoofed labels, unexpected fields, missing holds, stale payloads, public staging, unauthorized vendors.
- **Fault injection:** revoked collector IAM, duplicate queues, partial commits, exhausted retries, KMS constraints.
- **End-to-end:** extract->transform->load->verify->cutover->stabilize->cleanup.
- **Governance:** approved populations/exceptions, reviewer authorities, evidence methods, accurate limitations.

Never assume 90 tests cover every combination. Assess against **risk, data categories, populations, versions, flow paths, and coverage**, explicitly documenting untested combinations.

## 47. Incident response when migration leaks or resurrects data

### Warning signs

- Public bucket/CDN exposing staging extracts.
- Raw restricted fields sent to an unapproved processor.
- Cross-tenant access after schema migration.
- Deleted subjects replayed by CDC post-cutover.
- Target logs capturing secrets from legacy payloads.
- Wrong classification downgrades across derived OCR/RAG.
- Backup restores serving old snapshots without ledger gates.
- Reset retention causing data to outlive limits.
- Forged, missing, or inconsistent audit evidence.
- Processors/subprocessors moving data into unapproved regions.

### Runbook

1. **Contain** unsafe serving/egress/copy propagation under approved authority.
2. Preserve minimal forensic evidence with integrity and access controls.
3. Link incidentRef to migrationRun, source/target versions, and timelines.
4. Identify classifications, categories, subject/tenant scopes, and purposes.
5. Map the data-copy graph: staging, backups, CDC, logs, CI, AI, vendors.
6. Assess actual access/transfers vs potential config exposure without guessing where logs are absent.
7. Review retention/legal holds and statutory/contractual duties with privacy/legal.
8. Fix transforms/IAM/mappings/CDC event gating.
9. Reprocess idempotently and verify zero resurrection/downgrades.
10. Verify target-specific negative tests, old versions, and vendor ACKs/attestations.
11. Decide cutover pause/rollback/fix-forward per approved gates.
12. Track PENDING/UNKNOWN owners instead of calling all copies erased.
13. Update metrics/incident snapshots with correction provenance.
14. Add synthetic regression tests; review root causes and policy design.
15. Hand off an audit package detailing supported claims and limitations.

**Never spin up broader production copies just to investigate**, especially if doing so multiplies sensitive assets.

## 48. Case study: migration data minimization and deletion safety

### Simulated architecture

A case-verification platform migrates from a legacy monolith to a case-management service, object storage, search/RAG, and notifications.

- **A — Source legacy DB:** dossiers, profiles, notes, raw documents.
- **B — Source object storage:** identity images, old versions.
- **C — Approved extract/staging:** read-only snapshots, restricted TTL.
- **D — Transformation worker:** schema mapping, purpose projections, masking.
- **E — Target PostgreSQL:** tenant-isolated case records.
- **F — Target object store:** versioned approved files.
- **G — Kafka/CDC/DLQ:** delta updates/tombstones.
- **H — Search/analytics/RAG:** derived datasets.
- **I — Notification processor:** status-only outbound events.
- **J — OCR processor/subprocessor:** approved identity processing.
- **K — Logs/APM/CI:** restricted metadata only.
- **L — Backup/DR:** snapshots and restore gates.
- **M — Evidence/control registry:** manifests, validation, audits.
- **N — Privacy/security/data owners:** cutover, exceptions, incidents.

All IDs and data blocks in this scenario are **simulated synthetic data**.

### 48.1. Policy and expected population

Source A holds **120,000 records** at a consistent snapshot. Subsets:

- **5,000** records expired/no longer needed -> excluded.
- **2,000** records deleted by authoritative tombstones -> excluded.
- **3,000** duplicate records of identical entities post tenant/purpose validation, merged into **1,500** target entities.
- All three sets are mutually disjoint.
- Remaining records must migrate under the approved field projection.

Expected:

\[
120000 - 5000 - 2000 - (3000 - 1500) = 111500.
\]

### 48.2. Observed load

The worker reports:

```text
source_rows_seen:               120000
expired_excluded:                 5000
tombstone_excluded:               2000
duplicate_rows_collapsed_from:    3000
duplicate_entities_after_merge:   1500
expected_target_entities:      111500
target_entities_loaded:        111500
job_status:                   SUCCESS
```

**Count parity = PASS**, yet cutover remains blocked.

### 48.3. Negative reconciliation findings

Verification within the approved scope uncovered:

- 4 records with wrong tenantRef (cross-tenant mapping bug).
- 2 target records labeled `INTERNAL` despite `RESTRICTED` at source.
- 3 old CDC revisions post-tombstone lacked guards; one synthetic test record reappeared.
- 1 out-of-purpose legacy identity field retained in target exporter.
- 1 APM error path logging raw synthetic tokens.
- 1 public staging object version remaining anonymously readable.
- 1 legacy processor subscription still receiving full payloads.
- Source immutable backups remain under valid retention, yet the restore gate stays unverified.
- 2 missing subprocessor copy attestations.
- Remaining negative tests ran only across selected tenants/paths/versions.

### 48.4. Assertion-level report

| Gate | Result | Outstanding condition |
| --- | --- | --- |
| Approved source snapshot | PASS | Accurate consistent snapshot and cutoff |
| Expected count | PASS | 111,500 expected/observed |
| Keyed/tenant reconciliation | FAIL | 4 wrong tenant mappings |
| Classification inheritance | FAIL | 2 unauthorized downgrades |
| Deletion/replay safety | FAIL | Stale CDC resurrects synthetic data |
| Field-to-purpose minimization | FAIL | Legacy identity field in exporter |
| Log minimization | FAIL | Raw synthetic marker in APM |
| Staging public exposure | FAIL | One publicly readable version |
| Processor egress | FAIL | Legacy subscription receiving full payload |
| Backup restore gate | PENDING | Isolated test incomplete |
| Vendor/subprocessor copies | UNKNOWN | Two attestations missing |
| Evidence retention/access | PENDING | Needs staging/vault expiry review |
| Cutover sign-off | NOT_APPROVED | Hard stops unresolved |

### 48.5. Remediation plan

1. Fix tenant mappings and verify **the full affected keyed population**, not just the 4 findings.
2. Reconcile authoritative labels/current policies; block client downgrades.
3. Enforce tombstone/source-revision guards prior to consumer/restore serving.
4. Strip the unapproved identity field from the exporter and verify at sinks.
5. Disable raw APM capture, inspect impacted log copies, and retest.
6. Block the public staging path plus audit old versions/CDNs.
7. Remove the legacy processor subscription and verify routing/purposes/recipients.
8. Test the isolated backup restore gate against current holds/deletions/reclassifications.
9. Request scoped subprocessor evidence; report UNKNOWN until resolved.
10. Update manifests, re-run full impacted suites, and secure owner approvals.
11. Verify temporary copy cleanup and post-cutover monitoring.
12. Only then weigh the cutover decision, reporting residual risk objectively.

### 48.6. Accurate conclusion

> **Migration data counts match approved cardinality, yet cutover acceptance fails security/privacy and deletion/lineage gates.** Findings across cross-tenant mapping, classification, tombstones, minimization, and public staging must be remediated and re-verified with evidence prior to switching traffic. Backup/processor gaps remain PENDING/UNKNOWN. No basis exists to announce "migration complete and all old copies erased".

### 48.7. Learner exercises

1. Compute the expected target count and explain the disjointness assumption.
2. Author field-to-purpose mappings for the notification projection.
3. Identify **critical hard stops** independent of row parity.
4. Write SQL locating missing/unexpected/cross-tenant target keys.
5. Design synthetic fake identity fixtures (zero production dumps).
6. Write Python tests catching label weakening and stale source revisions.
7. Define allowable exclusions and evidence for the 5,000 expired records.
8. Prove the 2,000 deleted records are neither migrated nor restored.
9. Diagram CDC watermarks and event ordering around tombstones.
10. Build an object-version/backup/CDN target evidence manifest.
11. Document retention/classification discrepancies unmasked by count parity.
12. Design end-to-end log-no-raw tests from source to APM/processor sinks.
13. Design vendor account/region/subprocessor verification.
14. Produce a PASS/FAIL/PENDING/UNKNOWN gate report.
15. Propose risk owners and remediation due dates per finding.
16. Define rollback guards preventing resurrecting deleted records.
17. Prepare an audit package using privacy-safe evidence refs.
18. Design post-cutover drift/reopen monitoring.
19. Justify full affected-population rechecks vs sampling when tenants mis-map.
20. Formulate conclusions without confusing technical write/readback with academic QA.

## 49. Implementation and acceptance checklist

### Before migration

- [ ] Business purposes/data owners and signed migration scope established.
- [ ] Source inventories/processing activities/tenant boundaries complete within scope.
- [ ] Source snapshots/CDC cutoffs accurate; source revisions/versions clear.
- [ ] Source-to-target schemas/field mappings and exclusion reasons approved.
- [ ] Classification/taxonomy compatibility and downgrade reviews completed.
- [ ] Retention/hold/deletion ledgers and tombstone protocols defined.
- [ ] Secure transfers, staging, regions, KMS, and processor allowlists set.
- [ ] Synthetic fixture catalogs, negative tests, and QA permissions enforced.
- [ ] Cutover/rollback gates, owners, hard stops, and communication plans ready.
- [ ] Evidence registry/vault access and retention approved.

### During migration

- [ ] Extract reads scoped strictly to approved fields/assets.
- [ ] Events, source revisions, watermarks, transforms, and target commits recorded.
- [ ] Keyed/semantic/tenant reconciliation running beyond counts alone.
- [ ] No-raw logs/error handling and temp-copy controls active.
- [ ] Dedup/idempotency and out-of-order/late-event handling enforced.
- [ ] Classification/purpose/deletion and hold invariants maintained.
- [ ] Processor/region/tenant access and negative tests executed.
- [ ] Failed/unknown data prevented from self-serving.
- [ ] Exceptions carry owners/evidence without dropping from denominators.

### After migration

- [ ] Current/source deletion/retention/hold ledgers enforced at serving.
- [ ] Cutover sign-offs bound to exact test/baseline/target versions.
- [ ] Post-cutover CDC/dual-write/backfill reconciliations active.
- [ ] Read permissions/tenants/caches/search/AI/processors verified accurate.
- [ ] Staging/DLQ/CI/temp-export purges verified per target.
- [ ] Legacy source access/credentials/decommission decisions resolved.
- [ ] Backups/restore gates/immutable expiries/holds recorded.
- [ ] Processor and subprocessor evidence scopes reconciled.
- [ ] Evidence artifact retention/copy access restricted.
- [ ] Findings and residual PENDING/UNKNOWN items tracked to closure.

## 50. Common migration evidence mistakes

1. **100% rows loaded = migration complete**, ignoring semantics/security.
2. **No snapshot/LSN cutoffs**, comparing two different points in time.
3. **Incomplete source inventory**, calling missed assets nonexistent.
4. **Using COUNT(*) only**, missing faulty keys.
5. **Equal row counts mean business accuracy**, masking compensating missing/extra rows.
6. **Omitting tenantRef in joins/dedups**, triggering cross-tenant collisions.
7. **Checking raw checksums on transformed targets**, testing the wrong thing.
8. **Hash match = compliance**, overlooking scope/permissions.
9. **Skipping Decimal/Unicode/timezone/NULL checks**, hiding semantic drift.
10. **Skipping relation checks**, breaking foreign keys.
11. **Migrating full entities then minimizing later**, spawning unnecessary copies.
12. **Treating masked fields as anonymous**, ignoring stable linkability.
13. **Skipping nested/metadata/free-text tests**, leaking PII.
14. **Assuming target supporting a field authorizes copying it**, ignoring purpose.
15. **Detaching classifications from source revisions**, leaving stale labels.
16. **Defaulting UNKNOWN to PUBLIC**, causing unauthorized disclosure.
17. **Assuming transforms auto-downgrade sensitivity legitimately**, lacking authority.
18. **Verifying source permissions only**, neglecting target IAM.
19. **Assuming TLS equals full security**, neglecting identities/regions/recipients.
20. **Assuming encrypted target lets all users read safely**, flawed assumption.
21. **Failing to track processor/vendor copies**, leaving blind scopes.
22. **Treating vendor ACK as verified target completion**, overclaiming.
23. **Ignoring subprocessor logs/backups**, missing shadow copies.
24. **Ignoring public CDNs/object versions**, leaving legacy paths exposed.
25. **Assuming configured staging TTL means files purged**, lacking verification.
26. **Logs holding raw requests/errors during migration**, creating secondary leaks.
27. **Using production docs as test fixtures**, breaking test minimization.
28. **Overlooking CI artifacts/DLQs**, letting copies linger long-term.
29. **Reading CDC offsets instead of applied watermarks**, faking catch-up.
30. **Out-of-order events overriding tombstones**, resurrecting deleted data.
31. **Not deduplicating retries**, producing duplicate target writes.
32. **Assuming dual-writes are atomic**, breaking under partial failures.
33. **Assuming object delete markers purge all versions**, false.
34. **Resetting retention based on loadAt**, extending retention unlawfully.
35. **Tracking holds via authority-free booleans**, lacking governance.
36. **Deleting held records to achieve 0 copies**, breaking preservation.
37. **Skipping restore gate testing**, letting old snapshots serve stale data.
38. **Not treating AI/RAG chunks as lineage copies**, leaking deleted records.
39. **Claiming vector index delete equals model unlearning**, unsupported.
40. **Skipping checks on provider training/config/region settings**, inviting risk.
41. **Passing cutover while hard stops fail**, hiding danger inside aggregate scores.
42. **Focusing rollbacks solely on availability**, reopening legacy rights.
43. **Failing to pin source/target/policy versions at sign-off**, breaking audits.
44. **Lacking correction histories**, overwriting stale evidence silently.
45. **Skipping reviewer authorization checks**, allowing forged PASS statuses.
46. **Storing raw URLs/tokens in evidence registries**, leaking credentials.
47. **Confusing execution with target verification**, mistaking receipts for completion.
48. **Hiding UNKNOWNs**, generating fake green dashboards.
49. **Sampling only successful batches**, introducing selection bias.
50. **Collector losing permissions and emitting 0 errors**, creating false assurance.
51. **Old source credentials staying active post-cutover**, leaving open attack paths.
52. **Old source backups persisting while claiming all erased**, overstating scope.
53. **One synthetic canary passing => all production paths safe**, overclaiming.
54. **Not testing post-migration reclassification**, keeping stale labels.
55. **Mixing requests/assets/copies/jobs into one rate**, mismatching units.
56. **Leaving remediation/decommission unowned**, stalling backlogs.
57. **Equating cutover complete with decommission complete**, conflating scopes.
58. **Omitting post-cutover monitoring**, missing regressions.
59. **Tampering with metrics by dropping failing records**, concealing findings.
60. **Calling Markdown readback QA or a deployed live system**, confusing processes.

## 51. Self-check questions

1. Does migration evidence need to prove accurate data and permissions, not merely job status?
2. Does `COUNT(source)=COUNT(target)` automatically guarantee right keys and tenants?
3. Can a valid minimization migration legitimately reduce fields or rows?
4. Do you need an aligned snapshot/cutoff when comparing source and target?
5. Do matching hashes automatically prove business semantics and privacy?
6. Should a RESTRICTED source label default to INTERNAL if detectors spot no PII?
7. Does moving data into staging automatically allow keeping it past retention?
8. Does source-to-target lineage need versions/transforms/sourceRefs?
9. Is a CDC read offset sufficient proof that events applied successfully?
10. Should duplicate events be handled idempotently?
11. Should a newer source tombstone override a stale event?
12. Should valid legal holds be handled within a restricted scope?
13. Should loadAt restart retention clocks by default?
14. Do target row-level security/tenant authorization controls require negative tests?
15. Does TLS transport replace access policies and purpose limits?
16. Does an object's current delete marker purge all historical versions?
17. Does a vendor `202 Accepted` automatically prove migration/data deletion completed?
18. Do processor attestations need product/account/region/scope limitations?
19. Can RAG indexes retain derived copies and source classifications?
20. Does deleting AI model input files prove model unlearning?
21. Can serving a record deleted in a source snapshot at target count as FAIL?
22. Must backup restores check the current deletion/hold/classification ledger?
23. Can a public staging bucket holding raw data hard-stop cutover?
24. Should raw production data be copied into QA merely for dry runs?
25. Should evidence registries store opaque refs rather than raw signed URLs?
26. Does an audit evidence PASS in a test scope prove all historical prod copies are safe?
27. Do cutover gates need to bind approvals/evidence/source-target revisions?
28. Can rollbacks resurrect data or reopen legacy permissions?
29. Must source decommission and cutover completion occur simultaneously?
30. Should missing processor/subprocessor evidence automatically turn into PASS?
31. Can a target value mismatch occur even when row counts match?
32. Can reporting a single 99% overall score conceal a critical tenant failure?
33. Do sampling populations and source coverages require transparency?
34. Can CI synthetic canaries replace real customer records in many negative tests?
35. Does technical Markdown readback constitute specialized Content QA on its own?

**Answers:** Items **1, 3, 4, 8, 10–12, 14, 18, 19, 21–23, 25, 27, 28, 31–34** are **yes**. Items **2, 5–7, 9, 13, 15–17, 20, 24, 26, 29, 30, 35** are **no**.

For question 29, cutover can finish while controlled source/backup decommission remains PENDING. For question 23, public staging containing restricted data poses a critical risk requiring containment; exact gate levels depend on approved policy. For question 33, transparency covers not only sample size but also **which systems were covered and what was missed**.

## 52. Glossary and takeaways

| Term | Meaning |
| --- | --- |
| **Migration evidence** | Verifiable proof of decisions, processing, and outcomes of moving data |
| **Migration manifest** | Approved scope/versions/targets/permissions |
| **Source baseline** | Consistent snapshot/watermark anchored at source |
| **Source revision** | Authoritative asset version |
| **Lineage** | Relationships spanning source->transform->target->derived copies |
| **Projection** | Selecting strictly approved fields needed for purpose |
| **Reconciliation** | Comparing expected vs observed keys/values/semantics |
| **Cardinality** | Expected unit counts, legitimately altered by splits/merges |
| **CDC** | Change Data Capture for updates occurring during migration |
| **Applied watermark** | Event position truly applied/committed and verified |
| **Dual-write** | Writing concurrently to source/target; requires partial-failure checks |
| **Idempotency** | Retries cause zero unwanted extra mutations |
| **Tombstone** | Revisioned deletion decision/marker preventing resurrection |
| **Legal hold** | Authorized/scoped preservation obligation with restricted access |
| **Cutover gate** | Conditions enforced prior to switching traffic |
| **Rollback gate** | Safety conditions enforced when reverting to an earlier target |
| **Decommission evidence** | Proof of locking/revoking/disposing old sources and copies |
| **Target verification** | Confirming exact state of a target/path |
| **Synthetic canary** | Fake data testing transforms and security controls |
| **Evidence vault** | Access- and retention-governed artifact store |
| **Evidence package** | Complete set of assertions, refs, methods, findings, and limitations |
| **UNKNOWN/PENDING** | Missing verification or still processing; never equals PASS |

### Final checklist

- [ ] Chosen accurate migration unit, purpose, scope, and approved target fields.
- [ ] Source snapshots/cutoffs, CDC positions, and source revisions explicit.
- [ ] Transforms/lineage and expected cardinalities explained.
- [ ] Keyed values, semantics, classifications, and tenant identities compared.
- [ ] Negative tests cover forbidden fields, access, external processors, and logs.
- [ ] Retention, deletion, holds, and replay/restore gates enforced.
- [ ] Zero production data copied into QA without proper authority.
- [ ] Staging/CI/DLQs/CDNs/old versions hold inventories and cleanup evidence.
- [ ] Provider/subprocessor/region/backup assumptions properly scoped.
- [ ] Cutover/rollback enforce hard stops, reviewers, and evidence bundles.
- [ ] Source decommission tracked separately from target cutover with owners.
- [ ] Audit evidence retains strictly needed metadata with transparent unknown coverage.

### Remember

**Migration evidence does not merely answer "how much copied?"—it answers "did we move the right authorized data under which versions and purposes, reconcile it thoroughly, and govern all copies and exposures?".** Start from **approved source/target populations, classifications, field-to-purpose mappings, and retention/hold/deletion ledgers**, capture consistent snapshots/watermarks, and track **sourceRevision -> transform -> targetRevision -> derived copies**. Verify **counts matching expected transformations** alongside reconciling **keys, tenants, values, schemas, classifications, forbidden fields, permissions, and business meanings**. For online migrations, verify **CDC applied watermarks, dual-write drift, retries, DLQs, idempotency, and tombstone anti-resurrection**. Protect transfers, staging, logs, CI, vendors, AI, and backups via minimization, access controls, encryption, no-raw telemetry, expiries, and copy inventories—never using production PII as test fixtures. **Cutover PASSES only when hard gates succeed with evidence and owners**, rollbacks pass through current deletion/hold/access policies, and source decommission stays an independent obligation. Every piece of evidence needs provenance, method, period/version, confidence, reviewer, integrity where applicable, and **PENDING/UNKNOWN** for uninspected paths. A report boasting pretty count parity while breaking tenant isolation, downgrading labels, or resurrecting deleted data **is never a data-protection migration success**.
