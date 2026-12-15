# Temporary migration copy

## 1. Opening scenario: migration finished, "temporary" copies still remain

A learning platform running Spring Boot and PostgreSQL plans to migrate learner data from a legacy database to a multi-tenant architecture. The engineering team creates a full snapshot of `learner_profile`, `assessment_result`, and `support_ticket`; uploads the snapshot to object storage; restores it into an intermediate database; runs backfills; enables Change Data Capture (CDC) for sync; and keeps the legacy database for rollback. During testing, the data team also exports reconciliation CSVs, CI stores failure logs, a developer downloads a dump locally, and analytics creates a materialized view to cross-check counts.

After shifting traffic to the new system, the migration dashboard reports **100% records copied** and the project is marked "DONE". Yet these artifacts persist:

- The staging database holds full emails, scores, and support notes.
- The SQL dump in bucket `migration-temp` has no expiration rule.
- Kafka CDC topics, retry/DLQ topics, and connector offsets still hold historical events.
- Read replicas, WAL archives, snapshots, and restored test environments remain reachable.
- Reconciliation CSVs sit in CI artifacts and shared drives.
- Debug logs hold partial raw requests/SQL parameters from mapping errors.
- Migration service accounts still hold read access to both source and target.
- A rollback drill could reintroduce records that were requested to be deleted.

A **temporary migration copy** is a data copy created or kept to support **migrating schemas, databases, storage, platforms, regions, tenancy, application systems, or product data**, with a specific purpose and defined lifecycle bound. "Temporary" describes **intended usage**—it never guarantees the copy has a TTL, was deleted, wasn't downloaded, or stayed out of backups.

Within the **Migration** chapter of `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, this lesson focuses on designing classification and data minimization policies during migration: source inventory, sensitivity labeling, limiting fields/subjects, purpose and sharing scope, masking/pseudonymization where fitting, retention, deletion, and protecting logs, copies, test data, and recovery.

**Core message:** Technically successful migration **does not mean** temporary copies were handled safely. Every copy must be governed from before creation until disposal is verified within a defined scope.

### Learning objectives

After this lesson, learners can:

1. Distinguish migration copies from backups, replicas, caches, extracts, staging datasets, and running legacy sources kept for rollback.
2. Design inventories/lineage and models for `copy_ref`, `purpose_ref`, owner, category/classification, version, recipient, TTL, legal hold, and evidence.
3. Choose minimal copy strategies by fields, rows, time windows, tenants/regions, and business necessity instead of `SELECT *`.
4. Identify risks across snapshots, CDC, dual-writes, shadow reads, cross-region replication, and validation exports.
5. Apply technical controls: IAM least privilege, KMS/encryption, network segregation, object ACLs, key rotation, safe logs, masked comparisons, integrity, and retry semantics.
6. Design retention, cleanup, backup/rollback/restore safeguards, and anti-resurrection controls for deleted data.
7. Monitor metrics/alerts for copy growth, overdue copies, drift, missing owners, and unverified dispositions.
8. Author SQL, YAML, Java/Spring Boot, JSON, and Mermaid examples to practice controlled migrations.
9. Build test plans, runbooks, exception approvals, case studies, and evidence before closing a migration.

## 2. What counts as a "temporary copy"?

### 2.1. Source snapshots/copies

A PostgreSQL snapshot or object export supporting target bootstrapping, checksums/reconciliation, or rollback. It may be full or a subset. A full production snapshot must match production classification/access protections even if restored into an environment named "test".

### 2.2. Staging databases

Intermediate databases used for schema normalization, ID mapping, deduplication, and repairing inconsistencies. They typically hold raw sources plus `old_id → new_id` crosswalks, making them potentially **more sensitive** than sources because mapping tables let attackers link pseudonymized datasets.

### 2.3. Intermediate files and manifests

CSVs, Parquet, JSONL, compressed archives, SQL dumps, batch partition files, schema maps, key-remapping tables, and reconciliation reports. Manifests may be safer than raw payloads yet still expose IDs, rare learner counts, or storage layouts.

### 2.4. CDC/replication streams

Kafka topics, connector buffers, transaction logs, outboxes, dead-letter queues, retry topics, and mirrored streams store historical records or deltas. Delete events/tombstones carry engine-specific semantics; emitting a delete never purges every historical event automatically.

### 2.5. Dual-write/shadow copies

During dual-write, identical updates write to source and target; shadow reads or side-by-side checks can spawn temporary outputs. If transitions drag out, "temporary copies" quietly turn into a second data product lacking clear ownership/expiry.

### 2.6. Restore/rollback copies

Legacy databases kept read-only, rollback window snapshots, write-ahead logs/PITR, and read replicas serve legitimate availability purposes. Never wipe them blindly just because DNS/traffic switched; enforce **rollback exit criteria** and inspect restore/deletion duties.

### 2.7. Operational/debug copies

CI artifacts, developer downloads, SQL query results, screenshots, failed-job payloads, trace captures, reconciliation CSVs, and incident evidence often sit outside initial architecture diagrams yet remain copies requiring governance.

### 2.8. Derived/external copies

Analytics materialized views, search indexes, vector embeddings, third-party migration tools, data-quality SaaS, and file shares may arise mid-migration. Derived data is not automatically anonymous; vendor copies do not automatically vanish when service accounts are revoked.

## 3. How migration copies differ from backups, replicas, and caches

| Concept | Typical purpose | Lifecycle | Key risks |
| --- | --- | --- | --- |
| **Migration working copy** | Conversion/mapping/validation | Milestone/approval bound | Orphaned files, excess fields, access |
| **Database replica** | Read scaling/availability/CDC | Follows runtime architecture | ACLs, replication lag, duplicated PII |
| **Backup/snapshot** | Recovery/PITR/legal preservation | Follows DR/retention plans | Historical sensitive data, restores |
| **Cache** | Latency/performance | TTL/invalidation | Stale/deleted records |
| **Export file** | Reporting, batch handoff | Purpose/recipient bound | Offline copies, public links |
| **Test clone** | Bug repro/integration testing | Run-scoped controlled TTL | Prod-derived data in lower-trust zones |
| **Audit evidence** | Proving actions/incidents | Approved audit/hold bound | Excess raw PII in logs |

One artifact may serve **multiple purposes**: a migration snapshot may double as a rollback backup; when purpose shifts, the owner must re-evaluate classification, permitted uses, and retention rather than "renaming files" to retain them forever.

**Separate three questions:** where does the copy exist, is it still active for an approved purpose, and what is the verified disposal/expiry scope? Job status alone answers none of them.

## 4. Threat model and sources of risk

### 4.1. Actors and trust boundaries

Threat models span developers, DBAs, migration runners, CI service accounts, cloud storage admins, incident responders, vendor operators, and report consumers. Never assume an "internal" environment has uniform trust or that every admin holds a business purpose to view raw student data.

### 4.2. Confidentiality

Sources hold emails, academic scores, support notes, password reset tokens, or identity documents. Risks stem from egress, broad IAM, logs, shared exports, unencrypted paths, vendor transfers, and non-expiring access links; staging mapping tables aid re-identification.

### 4.3. Integrity

Mis-mapped `learner_id` values, duplicate records, missing grades, misapplied deletions, or cross-tenant associations corrupt academic/assessment integrity even without external data exposure. Checksums and reconciliation must safeguard integrity without printing raw values into shared reports.

### 4.4. Availability

Purging rollback snapshots or dropping replication slots prematurely risks recovery loss; keeping full legacy sources active indefinitely widens attack surfaces and costs. Cutover balances recovery needs, legal duties, and copy minimization.

### 4.5. Linkability

Replacing emails with `learner_hash` while preserving exact timestamps or course/region codes rarely yields anonymity. Crosswalk and history tables are especially sensitive; coexisting source/target estates allow cross-system profile linkage.

### 4.6. Privilege and lateral movement

Migration service accounts often hold broad access across source/target; compromised credentials enable reading/writing both systems. Split read/export/transform/write/cleanup roles, timebound scopes, and independent audits.

### 4.7. Supply chain/third parties

Migration vendors, cloud ETL platforms, telemetry SDKs, or managed DB services may retain staging logs, support dumps, and backups. Inspect contracts and actual service settings—never assume all vendors retain data identically.

### 4.8. Assumptions and unknowns

When scanners cannot read encrypted exports, vendors withhold backup inventories, or developer laptops sit outside central management, log `UNKNOWN`/`PARTIAL_COVERAGE` and an owner. Never report "zero copies" merely from lack of visibility.

## 5. Classifying data when creating migration copies

### 5.1. Categories, labels, and purposes

A migration copy must preserve metadata on data categories (`PII_CONTACT`, `ACADEMIC_RECORD`, `SUPPORT_FREE_TEXT`, `AUTH_SECRET`), sensitivity tiers (`CONFIDENTIAL`/`RESTRICTED` for illustration), purposes, owners, and permitted recipients. **Filenames like `tmp` or environments named `staging` are not classifications.**

### 5.2. Conditional label inheritance

Full clones demand protection matching the source. Field projections or aggregates can shrink transferred data, yet new labels must reflect actual outputs and threat models—never auto-downgrade simply because code calls `mask()` or `hash()`.

### 5.3. Mixed-content exports

An archive mixing `PUBLIC` course descriptions with `CONFIDENTIAL` student results cannot be published wholesale as `PUBLIC`. Split files/fields by purpose or protect the artifact to the strictest constraints inside scope.

### 5.4. Unknown schemas

Schema migrations adding `guardian_phone` or `support_note` need classification/owner/retention before cutover; if sources remain uncataloged, enforce protective defaults and reviews instead of silently running full exports.

### 5.5. Derived state and crosswalks

`old_student_id ↔ new_student_id`, token vaults, deterministic hashes, and deduplication keys link across systems. Crosswalks require owners, confidentiality controls, purposes, isolated access, short lifecycles tied to migration/rollback, and disposal evidence.

### 5.6. Data-quality metadata

Counts, checksums, hashes, error summaries, and sample checks carry lower sensitivity than raw rows in many cases, yet stable row hashes or rare-cohort counts remain linkable. Audits/reports should stick to safe refs and aggregates rather than names, emails, or full error rows.

### 5.7. Copy versions

`snapshot-v1` carries different fields than `snapshot-v2`; metadata must track source `schemaVersion`, `transformVersion`, `cutoverEpoch`, `classificationPolicyRef`, and exact object/DB snapshot versions. Editing a label registry later does not alter old bytes on disk.

### 5.8. Partner involvement

If third parties require staging access, establish recipient contracts/purposes, approved fields, environment isolation, transfer/security controls, retention, and offboarding evidence. A `CONFIDENTIAL` tag informs decisions without automatically blocking or permitting external sharing.

## 6. Necessity analysis: is a full copy actually needed?

### 6.1. Minimal objective and outputs

Before dumping files, define the **migration objective**, which data belongs in the target, which historical records must move, why staging is needed, which validations require raw values, what rollback demands, and completion criteria. Copying "just in case" is not a verifiable purpose.

### 6.2. Schema-first migration

For many changes, deploying new schemas/DDL, feature flags, mapping code, and synthetic fixtures for testing suffices without pulling personal records into dev. Afterward, backfill eligible records strictly inside production trust zones.

### 6.3. Field projections

Instead of:

```sql
-- Anti-pattern: copies every column, including unneeded secrets/notes.
SELECT *
FROM learning.learner_profile;
```

Prefer projection matching a schema contract:

```sql
-- Example: strictly columns needed for learning completion state mapping.
SELECT learner_ref,
       tenant_ref,
       course_ref,
       completion_state,
       updated_at
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
  AND updated_at >= :approved_window_start
  AND updated_at < :approved_window_end;
```

Parameters must come from authenticated/approved workflows; picking fewer columns **does not prove** data is anonymous or the purpose approved.

### 6.4. Row minimization

Select active subjects/authorized tenants/time windows instead of copying archived/deleted/expired records. Never migrate expired-purpose records lacking preservation duties. Check legal holds and historical reporting rules before excluding rows.

### 6.5. Aggregate-only comparisons

When verifying total completions per course group, compare aggregated counts, distinct IDs, and safe policy-compliant checksums first; invoke restricted row-level diagnostics only upon mismatches with authority. Never generate a `full_diff.csv` of raw PII "for easier checking".

### 6.6. Sampling

Sampling suits functional/performance smoke tests with synthetic or tightly governed samples, yet fails completeness reconciliation. When migrations must preserve all eligible records, deterministic full-scope checks still run without leaking raw values to public logs.

### 6.7. Unneeded sensitive fields

Authentication secrets, raw support notes, full street addresses, payment details, or irrelevant attachments must never tag along simply for sharing a table. When the target needs a subset, lock an explicit schema/API contract and govern remaining source data under retention/decommission plans.

### 6.8. Alternatives to copying

Some architectures support restricted read-only queries, in-place migrations, server-side transforms, minimal streaming projections, or virtual views instead of full exports. Weigh latency, availability, blast radius, correctness, and cleanup burden—never force one pattern everywhere.

## 7. Data copy inventory and lineage

### 7.1. Every copy needs an identity

A migration spawns thousands of chunks/versions. Track canonical `migrationRef`, `copyRef`, `sourceRef`, `destinationRef`, `copyType`, `schemaVersion`, classification, purpose, owner, creation epoch, permitted recipients, expiry/review triggers, and verification states.

### 7.2. Illustrative inventory record

```yaml
temporary_migration_copy:
  migration_ref: MIG-SYNTH-2026-017
  copy_ref: COPY-SYNTH-BATCH-017
  source_ref: LEARNING-COMPLETION-DB-v3
  source_schema_ref: COURSE-COMPLETION-v3
  target_ref: LEARNING-NEW-TENANT-DB-v4
  copy_type: APPROVED_BACKFILL_STAGING
  data_categories: [ACADEMIC_RECORD, PII_ACCOUNT]
  classification: CONFIDENTIAL
  purpose_ref: TENANT-SHARD-MIGRATION
  owner_ref: migration-data-steward
  tenant_scope_ref: SYNTH-TENANT-A
  field_contract_ref: COMPLETION-MINIMAL-PROJECTION-v2
  recipient_ref: INTERNAL-RESTRICTED-MIGRATION
  environment_ref: MIGRATION-TRUST-ZONE
  created_at: "2026-11-30T02:00:00Z"
  expiry_rule_ref: VERIFIED-CUTOVER-PLUS-ROLLBACK-END
  policy_ref: MIGRATION-COPY-HANDLING-v3
  disposition_state: ACTIVE_APPROVED
  observation_state: OBSERVED
```

IDs are synthetic; `expiry_rule_ref` must resolve to explicit timestamps/rules in real systems rather than treating descriptive strings as automated TTL enforcement.

### 7.3. Distinguishing copies from observations

`copyRef` represents the asset, while `scanRunRef` or `observationRef` logs storage inspection runs; an object may be observed repeatedly. Never count each scanner sighting as a "new copy", yet when versioning spawns new object versions, identify each distinct version.

### 7.4. Source-to-target lineage

```mermaid
flowchart TD
    SRC[("Source PostgreSQL")]
    SNAP[("Encrypted bootstrap snapshot")]
    STAGE[("Restricted staging DB")]
    MAP["Field projection / ID mapping"]
    TARGET[("Target database")]
    CDC[("CDC/outbox topic")]
    DLQ[("Retry / DLQ")]
    VAL[("Safe reconciliation metrics")]
    BACKUP[("PITR / rollback snapshots")]
    LOG[("Logs / CI artifacts")]
    SRC --> SNAP --> STAGE --> MAP --> TARGET
    SRC --> CDC --> TARGET
    CDC --> DLQ
    SRC --> BACKUP
    STAGE --> VAL
    TARGET --> VAL
    MAP -. "Errors must be redacted" .-> LOG
```

This diagram is illustrative; model strictly the branches that genuinely exist in deployment without inventing copies outside purpose. Every branch needs an owner/retention/access model and a disposal path.

### 7.5. Field-level lineage

`legacy_user_id` maps into `learner_ref`, propagating to caches, webhooks, and analytics. Never omit the ID-mapping table from inventory just because the final target omits raw emails. Linkability rises wherever cross-references to source persist.

### 7.6. Historical versions

Schema edits adding `guardian_phone` or `support_note` at Epoch 2 shift classifications between v1 and v2 copies. Track inventory by snapshot/`schemaVersion`/`fieldContractRef`, not merely "current migration config".

### 7.7. Orphan detection

Objects/DB clones lacking owners, purposes, or expiry, or missing from expected manifests flag as `ORPHAN_CANDIDATE`. Review and restrict/quarantine them—**never auto-delete** if legal holds, incident evidence, or DR dependencies remain.

### 7.8. Coverage and visibility

Observing 17/20 surfaces cannot certify 100% of copies are clean. Copies on developer laptops, vendor backups, or managed physical replicas may only allow attestation. Record `OBSERVED`, `INFERRED`, `ATTESTED`, `STALE`, and `UNKNOWN` rather than filling unobserved gaps with 0.

## 8. Migration phases and corresponding copy types

### 8.1. Plan / preflight

Verify source schemas, classifications, purposes, data contracts, legal/retention constraints, and inventories. Set rollback windows, copy count/byte budgets, transfer controls, security gates, and phase owners/evidence.

### 8.2. Bootstrap

Create minimal-scoped initial snapshots/copies; enforce encryption at rest/in transit, key management, and locked-down destinations. Record snapshot IDs/checksums/manifests/retention while keeping signed URLs and DB passwords out of pipeline stdout.

### 8.3. Transform / backfill

Convert schemas/IDs inside restricted enclaves. When mappings fail, record safe error codes and `rowRef` values in protected diagnostic stores—never dump raw source rows into uncontrolled error logs/DLQs.

### 8.4. Continuous synchronization

CDC/outbox or dual-write keeps targets aligned with sources. Enforce ordering/versioning, idempotency, lag tracking, deleted/expired record exclusion, and replay guards. Message/buffer/replica growth during sync is expected yet still requires bounded retention.

### 8.5. Validation

Reconcile counts, domain invariants, referential integrity, subject/tenant mappings, permissions, retention, privacy, and performance. Investigate mismatches strictly within authorized scopes rather than dumping full differing records into CI artifacts.

### 8.6. Cutover

Shift read/write traffic using feature flags/routing under go/no-go criteria; check authz/tenant isolation, stale caches, CDC lag, rollback readiness, and legacy source lockouts. Technically clean cutovers do not yet authorize deleting fallbacks.

### 8.7. Stabilize / rollback window

Retain strictly approved recovery assets, lock down legacy sources, prevent unplanned business writes, and watch drift, consumer offsets, deletion consistency, and data quality. Windows require owners/expiry/exceptions rather than rolling over indefinitely at deadlines.

### 8.8. Decommission / verification

Once rollback authority closes and targets verify cleanly, stop copy-generating connectors, revoke credentials/access, dispose of staging/exports/crosswalks per policy, reconcile backups/vendors/holds, verify postconditions, and close evidence records. Never mark `DONE` simply because the legacy DB stopped serving traffic.

## 9. Bootstrap snapshots and initial backups

### 9.1. Full vs incremental

Full snapshots simplify initialization yet inflate footprints, processing windows, and blast radii. Incremental/filtered extraction shrinks volume yet demands strict consistency/ordering/restore plans. Choose by data scale, engine capabilities, SLAs, and privacy minimization rather than habit.

### 9.2. Consistent snapshots

Database exports need transactional consistency semantics (MVCC/transaction boundaries, schema versions, WAL/LSN markers where applicable). Capturing half before and half after a transaction corrupts target integrity; file checksums cannot detect broken business consistency.

### 9.3. Encryption and key handling

Design snapshot encryption at rest, TLS transport, KMS policies, and key lifecycles across source and target. Never hardcode encryption passphrases on CLI flags visible in process lists/CI logs; inspect exact tool flags/versions.

### 9.4. Object versioning

Re-uploading to `migration-raw.sql.gz` creates noncurrent object versions. Deleting the current version does not purge history; inventory must track `objectVersionRef`, retention, replication, and hold state.

### 9.5. Expiring credentials

Run migration jobs with short-lived, least-privilege credentials separating reads from writes and cleanup. Post-cutover, revoke/rotate unneeded keys; never leave wildcard backup keys sitting on developer workstations.

### 9.6. Recovery prerequisites

Incremental snapshots/WAL require intact chains to restore; never delete a parent snapshot arbitrarily just because it consumes gigabytes. Exit criteria must prove recoverability and preserve retention/hold duties before disposal.

### 9.7. Access verification

Test that unrelated service accounts or wrong tenants cannot list/download snapshots. A `CONFIDENTIAL` tag alone proves nothing; audit IAM/bucket policies, account boundaries, and signed-link exposure directly.

### 9.8. Evidence

Log `snapshotRef`, manifest checksum/size, source schema, `keyRef` (never secrets), `createdAt`, owner, retention/rollback purpose, storage tier category, and last verified access/expiry. Audits omit raw dumps.

## 10. Backfills: accurate data without excess

### 10.1. Batch design

Partition source records using stable cursors/IDs or key ranges pinned to transaction snapshot/CDC boundaries rather than offset pagination that drops/duplicates rows under live writes. Keep batch state idempotent and checkpointed.

### 10.2. Projection contracts

```yaml
backfill_projection_contract:
  migration_ref: MIG-SYNTH-2026-017
  source_ref: COURSE-COMPLETION-v3
  target_ref: COMPLETION-TARGET-v4
  approved_fields:
    - learner_ref
    - tenant_ref
    - course_ref
    - completion_state
    - updated_at
  prohibited_fields:
    - email
    - password_reset_token
    - raw_support_note
    - guardian_phone
  tenant_scope_ref: SYNTH-TENANT-A
  retention_eligibility_ref: SOURCE-DISPOSITION-POLICY-v3
  unknown_fields: FAIL_CLOSED
```

This is an illustrative contract. When business operations genuinely require another column, pursue formal change approval rather than injecting `SELECT *`.

### 10.3. Referential integrity

Copying `course_completion` must preserve matching `learner_ref` and `course_ref` bindings. In multi-tenant migrations, ensure Tenant A rows never attach to Tenant B learners; classification and tenant isolation sit at the heart of both correctness and security.

### 10.4. Deduplication

Use idempotent upserts keyed by stable business keys and source versions/order so retries never create duplicates. Not every duplicate constitutes a data breach, yet extra copies distort retention clocks or fire duplicate grades/notifications.

### 10.5. Row-level errors

Route invalid records via safe error codes and opaque `rowRef` pointers into restricted repair queues. Keep full raw rows, contacts, and credentials out of shared DLQs/CI artifacts.

### 10.6. Backfill completeness

Copied row totals measure only one aspect. Track eligible counts per tenant/window, missing/duplicate rows, integrity checks, source-to-target mappings, updates/deletes, and reason-coded exclusions. Excluding expired/held/deleted rows must follow policy rather than arbitrary drops.

### 10.7. Functional equivalence

Test target API responses, course progress/grade math, timezone conversions, and serialization shifts. Byte-identical rows with altered business semantics still fail migration.

### 10.8. Cleaning intermediate chunks

Temp batch files and failed partitions require owners/expiry, encryption, restricted handling, and manifests; cleanup jobs must sweep partial batches, retries, object versions, and local worker scratch disks wherever visible.

## 11. CDC, outboxes, and replication during migration

### 11.1. CDC is not merely a transport pipe

CDC reads WAL/binlogs or logical changes, placing before/after images, primary keys, transaction metadata, and tombstones into broker/connector state. For PII sources, those events become **historical copies** even if targets only read a field subset.

### 11.2. Scoping event data

Pick connectors/projections supporting field, key, header, and payload policies rather than streaming `learner_profile.*` onto shared topics when consumers need only completion statuses. When engines demand full row images at capture, isolate topics, lock down subscribers, set short TTLs, and project prior to downstream egress.

### 11.3. Snapshot boundaries/LSN

Bootstrap + streaming requires an exact handoff boundary between snapshot and CDC so concurrent updates neither vanish nor double-apply wrongly. Engines use snapshot markers, LSNs, or transaction sequences—verify engine semantics directly instead of guessing.

### 11.4. Ordering and deduplication

Delayed events, retries, or mirrors can deliver stale updates after newer ones. Enforce source versions/epochs, idempotency keys, and domain consistency guards. Stale/fresh `DELETE` events alter sensitive state—never monitor row counts alone.

### 11.5. DLQs and retry topics

Failed events preserve original raw payloads, headers, and stack traces. Assign classification/ACLs/retention matching source sensitivity, block unbounded DLQ retention, and emit strictly safe codes/refs in shared alerts.

### 11.6. Replication slots/WAL

CDC consumer lag pins WAL logs and swells disk/copy footprints. Track lag, slot health, WAL retention, and capacity—**never drop production replication slots** to reclaim disk without assessing consistency/recovery impacts.

### 11.7. Old topics after cutover

"Disabling" topics/connectors leaves retained messages, state stores, mirrors, object-tiered segments, and backups intact. Inventory every sink/copy and dispose according to retention/holds and safe broker procedures.

### 11.8. Replay safety

Rebuilding targets from historical CDC streams can resurrect deleted users or stale sensitive fields. Reconcile authoritative deletion/retention ledgers, schema versions, and current access rules before serving.

## 12. Dual-write, shadow reads, and dual-system coexistence

### 12.1. Dual-writes widen the risk surface

During transition windows, identical personal records live across source, target, retries, and caches. Designate the authoritative writer, conflict protocol, idempotency, rollback rules, and hard window limits—never allow temporary dual-writing to turn permanent without review.

### 12.2. Partial failures

Source commit succeeding while target write fails yields divergence; writing target before source commits risks orphans. Outbox/CDC or architectural transactions reduce risk, yet demand retry/compensation testing—never promise magical distributed exactly-once.

### 12.3. Shadow reads

Shadow verification reads target alongside source without altering business flows. Shadow diffs/responses easily slip into APM/CI debug logs; emit only safe aggregate mismatch metrics, never raw learner diffs.

### 12.4. Conflict ownership

When both systems accept writes, define source-of-truth per epoch/field/domain; avoid unconditional "last timestamp wins" when clocks skew or subject deletions require priority. Verify cross-tenant mappings continuously.

### 12.5. Rolling back to legacy schemas

Target formats or tokenization may not round-trip into legacy schemas, especially for deleted columns or hashes. Document functional limits, data-loss windows, and legal/privacy conditions, and validate rollbacks against synthetic records pre-cutover.

### 12.6. Read authorization drift

Legacy sources may hold wider ACLs than targets or vice versa; during dual-run, verify permissions align with intended roles/tenants/purposes. Internal shadow endpoints must never bypass authorization simply because they support migration.

### 12.7. Time-bound dual-runs

Assign owners/approvers to `dualRunStart`, `plannedCutover`, `rollbackDeadline`, exception expiry, and `finalDecommission`. Monitor approaching deadlines; extensions demand formal necessity/risk/copy reviews rather than silent config edits.

### 12.8. Stop-new-copies gate

Before wiping copies, prove producers/connectors/CI/export jobs have stopped spawning fresh copies, otherwise deleted files reappear tomorrow. Trigger synthetic retry/error paths post-cutoff and verify zero raw temp artifacts appear.

## 13. Schema shifts, mapping, and pseudonymization

### 13.1. Schema migrations rarely demand full personal clones

Adding columns/indexes, splitting tables, or normalizing schemas can often happen directly via migration scripts and restricted in-production backfills. Favor schema-first rollouts, compatibility windows, and staged rollouts.

### 13.2. Identity mapping

A `legacy_user_id → tenant_scoped_learner_ref` crosswalk preserves relational integrity. Since mappings invert/reconcile across random-looking tokens, classify crosswalks as linkable data with tight reader controls and short TTLs aligned to cutover/rollback.

### 13.3. Email hashing

`SHA-256(lowercase(email))` is not reliable anonymization merely for stripping `@`: attackers hash candidate lists to invert, and stable digests join across datasets. When pseudonyms are needed, use policy-compliant purpose-scoped keyed constructs, manage keys tightly, and never auto-label `PUBLIC`.

### 13.4. Masked staging

Assess masking across **actual records/fields**, rare attribute combinations, free-text notes, timestamps, attachments, and downstream logs. Never declare a staging clone safe merely because `email` and `full_name` were swapped out.

### 13.5. Referential constraints

Rewriting `learnerRef` without updating foreign keys can attach one person's grades to another. Run deterministic mappings inside authorized vaults; test FKs, tenant isolation, deduplication, and FK rewrites across synthetic edge cases.

### 13.6. Migrating retention metadata

Legacy sources hold `created_at`, `deleted_at`, `retention_due_at`, holds, and policy versions. Never overwrite `created_at` with migration execution time and extend retention inadvertently. Map source semantics faithfully to preserve lineage and retention triggers.

### 13.7. Classification propagation

Adding `guardianPhone` or folding `support_note` into JSON demands data dictionaries, field classification, and output controls prior to shipping. DB schema backward-compatibility never guarantees privacy compatibility.

### 13.8. Verification

Validate source/target schema maps with safe counts/invariants and isolated synthetic PII canaries; perform restricted row-level spot checks only when strictly necessary without logging matched values. Record versions, diffs, and owners.

## 14. Database-to-cloud and cross-region migration

### 14.1. Data residency and roles

Moving on-prem databases to managed cloud services or new regions can alter residency, vendor/subprocessor access, and transfer restrictions. Review contracts/law/regions pre-copy; encryption never resolves data localization or processing-role duties on its own.

### 14.2. Cloud IAM

Isolate identities for source reads, target writes, staging transforms, read-only validation, and cleanup. Cleanup roles should not carry cluster/bucket-wide admin rights; cross-account trusts require strict conditions and expiry.

### 14.3. Network boundaries

Private endpoints/VPC isolation, TLS peer validation, restricted egress, allowlisted endpoints, and secret managers set the architectural baseline depending on environment. Never stand up public buckets or unauthenticated HTTP servers "just for a one-off fast transfer".

### 14.4. KMS keys

Verify key ownership, regional presence, target service grants, rotation/revocation, and encrypted backup recoverability; never paste raw keys through clipboards/chat. Premature key revocation breaks disaster recovery; postponing requires owner/hold/risk tracking.

### 14.5. Cross-region copies

Replication policies, backups, and DR replicas easily place copies outside intended regions. Inventory physical/logical replicas and verify allowed geographies. When providers offer attestation only, report that exact evidence bound.

### 14.6. Object storage controls

Enforce public-access blocks, tight ACLs/IAM, lifecycle/TTLs/versioning, integrity checks, and audit logs; verify via unauthenticated/wrong-role synthetic access attempts. A `migration=true` tag never locks down access by itself.

### 14.7. Vendor tooling

Cloud migration/ETL tools cache tasks, logs, intermediate staging, snapshots, restored DBs, or diagnostic dumps. Audit configs, vendor retention, DPAs/subprocessors, support access, and offboarding pre-transfer.

### 14.8. Exit review

Post-cutover, audit legacy source accounts, cloud access keys, network tunnels, temp buckets, test DBs, DR copies, and vendor monitoring. "Tearing down the VPN tunnel" never proves temporary copies are gone.

## 15. Tenant migration, data isolation, and subject accuracy

### 15.1. Splitting tenants goes beyond schema separation

In multi-tenant DBs, `tenant_id` lives in rows, partition keys, or join tables; targets may split into isolated DBs/schemas. Define **tenant boundaries** across every table and foreign key rather than putting `WHERE` on one root table and assuming downstream joins stay pure.

### 15.2. Omitting tenant filters

Exporting `assessment_result` by `learnerRef` without tenant join keys risks mixing tenants whenever `learnerRef` formats collide. Queries/mappers require server-verified tenant scope and composite uniqueness where fitting.

### 15.3. Shared cross-tenant resources

Course catalogs, instructor records, shared media, and enrollment links may span tenants. Define policy explicitly: shared references vs per-tenant copies, ownership, rights, and dedup rules. Never replicate one instructor's private notes across unrelated tenants.

### 15.4. Data subject lifecycles

Deleted, suspended, legally held, and archived accounts follow distinct eligibility paths. Never omit historical grade/appeal records solely because a learner's active flag turned false if contractual/legal retention differs; apply domain-specific retention rules.

### 15.5. Synthetic tenant tests

Seed `SYNTH-TENANT-A` and `SYNTH-TENANT-B` with overlapping learner/course IDs, guardian ties, and deleted accounts. Verify zero Tenant B records enter Tenant A targets; inspect API authz, caches, and search indexes post-cutover.

### 15.6. Reports and aggregations

Post-tenant split, a global report may accidentally aggregate cross-tenant PII; aggregate outputs need authorized purposes/recipients and small-cell disclosure checks. Summing rows never grants automatic anonymity.

### 15.7. Tenant-specific rollbacks

Rolling back Tenant A must never revert or destroy Tenant B's target state. Validate routing, versions, ownership, and deletion epochs; enforce holds/retention strictly within affected subject scope.

### 15.8. Scoped evidence

Log outcomes per opaque `tenantRef`, source/target `assetRef`, eligible counts, policy-excluded counts, integrity defects, and remaining unknowns. Keep learner emails and raw rows out of shared checklists.

## 16. IAM, secrets, and encryption for migration copies

### 16.1. Stage-based least privilege

Reading sources, writing targets, scraping metrics, accessing crosswalk vaults, approving exports, and wiping temp copies are distinct privileges. Never hand out shared `superuser` access on both source and target just to hurry a migration.

### 16.2. Identity lifecycles

Scope service identities by `migrationRef`, expiry, rotation, network boundaries, and audits. Ratchet down permissions per phase: drop full-snapshot reads post-bootstrap, allow aggregate-only reads during validation, and revoke identities upon decommission.

### 16.3. Keep secrets out of artifacts

Connection strings, JWTs, KMS data keys, storage tokens, and temporary signed URLs must never appear in committed YAML, CLI histories, CI logs, or error stacks. Use secret managers/injected identities and log redaction backed by actual process-output checks.

### 16.4. Encryption at rest

Sources, targets, staging, snapshots, temp files, and sensitive CI artifacts require at-rest encryption per policy. Separate `keyRef` metadata from key material; align key policies with rotation, restores, and disposal. Encryption never replaces need-to-know access rules.

### 16.5. Encryption in transit

Enforce TLS/secure peer auth, network isolation, and endpoint verification. Never disable TLS certificate validation to debug a migration error; cross-region encrypted channels remain subject to residency/contract terms.

### 16.6. Migration tool privileges

Database dump utilities often demand schema/role/function listing or broad table reads; audit exact grants pre-run, avoiding `--all-databases` or wildcard IAM. Verify exact tool flags/versions for encryption/compression rather than guessing defaults.

### 16.7. Access verification

Test wrong-role and anonymous listing/downloads, cross-tenant reads, cross-tenant overwrites, unauthorized cleanups, and public artifact links via synthetic fixtures. A green migration job log proves nothing about least-privilege IAM.

### 16.8. Post-migration credential disposal

Revoke temporary roles, drop trust policies, rotate shared/exposed secrets per risk, scrub CI env vars, expire signed URLs, and verify post-cutoff access fails. Never wipe KMS keys while required DR backups remain unless an approved cryptographic erasure plan legitimately applies.

## 17. Migration logs, metrics, and debugging artifacts

### 17.1. Logging is a copy-creation vector

One mapping bug can print `learnerEmail`, full JSON rows, or SQL bind literals across bursts, replicating raw PII into container logs, log shippers, SIEM, APM, alert tickets, and vendor support. Default to safe structured logs and restrict debug modes.

### 17.2. Safe logging events

```json
{
  "eventType": "MIGRATION_BATCH_REJECTED",
  "migrationRef": "MIG-SYNTH-2026-017",
  "batchRef": "BATCH-SYNTH-041",
  "tenantScopeRef": "SYNTH-TENANT-A",
  "errorCode": "SOURCE_VERSION_CONFLICT",
  "classification": "CONFIDENTIAL",
  "rawRowLogged": false,
  "observedAt": "2026-11-30T03:10:00Z"
}
```

`rawRowLogged=false` states intent; verify actual emitted logs. Opaque refs/linkability and log access still demand policy controls.

### 17.3. Anti-pattern

```java
// Never use in production migration code:
log.error("Cannot migrate learner {}", learnerEmail, exception);
// Leaks email, SQL literals, and stacktraces carrying payloads.
```

In practice, an `exception.getMessage()` from a DB/HTTP client can carry raw inputs/tokens; safe error codes and permissioned diagnostics vaults provide better governance than unrestricted loggers.

### 17.4. Metrics

Measure processed, eligible, failed, and retried batch rows; lag, copy bytes, overdue artifacts, scan failures, and missing owners. Prometheus labels use strictly low-cardinality `stage,classification,error_class,environment`—never `learnerRef`/email/paths or signed URLs.

### 17.5. High cardinality and sensitivity

`migrationRef` and `batchRef` carry high cardinality and reveal topology. Store exact refs in protected event ledgers while metrics aggregate by pipeline/type; access drill-downs via authenticated audited dashboards.

### 17.6. Time-bound debug mode

When raw forensic traces are genuinely needed for an incident, enforce an approved case, encrypted restricted storage, minimization, short TTL, and cleanup. Never flip on full row-body logging across all production migrations just because one batch failed; never send forensic samples to public issue trackers.

### 17.7. Error responses and CI reports

JUnit assertion diffs, migration tests, failed query logs, and screenshots can contain PII. Use synthetic inputs, safe error codes, restricted job-artifact access, and retention; test actual emitted log payloads.

### 17.8. Observation uncertainty

Zero log DLP hits when scanners are off or sampling 1% does not prove zero leaks. Dashboards require scan coverage/freshness, unobserved external sinks, and test statuses—never silent `PASS`.

## 18. CI/CD, ETL jobs, and migration control plane

### 18.1. Job manifests

Every run requires `migrationRef`, `runRef`, source/target, data field contract, environment/tenant scope, identities, owner/approver, classification, expected copy types, rollback/cleanup plan, schedule, and decision status.

### 18.2. Job parameters

```yaml
migration_run_contract:
  migration_ref: MIG-SYNTH-2026-017
  run_ref: RUN-SYNTH-041
  source_asset_ref: COMPLETION-SOURCE-v3
  target_asset_ref: COMPLETION-TARGET-v4
  fields_contract_ref: COMPLETION-MINIMAL-v2
  tenant_scope_ref: SYNTH-TENANT-A
  classification: CONFIDENTIAL
  stage: BACKFILL
  dry_run_uses: FULLY_SYNTHETIC_FIXTURES
  approved_service_identity_ref: MIGRATION-BACKFILL-IDENTITY
  max_copy_scope_ref: TENANT-AND-TIME-WINDOW-v2
  cleanup_policy_ref: MIGRATION-COPY-LIFECYCLE-v3
  unauthorized_new_field_action: DENY_OR_REVIEW
  review_state: APPROVED_FOR_DEFINED_STAGE
```

YAML is not native syntax for GitHub Actions/Kubernetes/AWS/Spring; executors must enforce trusted parameters, IAM/policies, and auditing.

### 18.3. Pipeline stages

```mermaid
flowchart LR
    PLAN["Approve plan, fields and risk"]
    PRE["Preflight IAM/retention/copy inventory"]
    COPY["Create scoped copy"]
    LOAD["Transform and load"]
    RECON["Verify privacy + integrity"]
    CUT["Approved cutover"]
    STOP["Stop source of new copies"]
    DIS["Disposition per-copy and revoke credentials"]
    EVI["Evidence/unknowns, close migration"]
    PLAN --> PRE --> COPY --> LOAD --> RECON --> CUT --> STOP --> DIS --> EVI
```

Stages can loop, roll back, or pause; never treat linear diagrams as the sole runtime execution path. Policy gates must enforce state transitions and authority rather than merely passing status flags.

### 18.4. Pipeline artifacts

Build/test logs, SQL dumps, CSVs, Parquet files, profiler heap dumps, container layer volumes, and notebook checkpoints are potential data copies. Source data must never enter public CI artifacts; use fully synthetic fixtures for dry runs wherever feasible.

### 18.5. Failure handling

Mid-upload failures leave incomplete multipart objects, orphan staging tables, or half-written targets. Enforce idempotent retries/recovery and cleanup manifests—never auto-delete data still tied to backups/holds immediately upon failure.

### 18.6. Human approval

High-risk external transfers, new regions, production-derived test clones, scope expansions, and rollback cutovers demand delegated authority approvals. Operators must never overwrite `classification=PUBLIC` or `approved=true` in job YAML to bypass gates.

### 18.7. Concurrency

Parallel migration runs can stomp on targets, crosswalks, and cleanups. Enforce per-`migrationRef`/tenant locks/leases/idempotency, versioned checkpoints, and clear ownership so Job A never deletes copies needed by Job B.

### 18.8. Artifact provenance

Store commit/schema/tool versions, hashes/checksums, source snapshots/LSNs, policy/approver refs, run results, and safe evidence without serializing raw values into plans. Reproducibility serves audits without justifying keeping production dumps forever.

## 19. Data reconciliation: verifying accuracy without spawning new leaks

### 19.1. What does each metric prove?

Matching row counts do not prove accurate tenant mapping or values; matching file checksums do not prove source and target share business semantics; passing API smoke tests does not verify every edge-case record or retention state.

### 19.2. Layers of reconciliation

| Layer | Checks | Limitations |
| --- | --- | --- |
| Volume | Eligible row counts per tenant | Misses swaps with identical counts |
| Identity | Unique keys/tenant associations | Key mapping itself may be sensitive |
| Integrity | FKs, domain invariants, uniqueness | Misses broader business rules |
| Transformation | Field maps, formatting/timezones | May need synthetic edge cases |
| Authorization | Wrong-role/tenant denials | Goes beyond byte comparisons |
| Privacy | Forbidden fields/logs/access | Scanners carry false negatives |
| Retention | Deleted/expired/held categories | Requires policy/law/context |
| Temporal | CDC lag/ordering/cutover epochs | Eventual consistency |
| Lifecycle | Old copies/versions/TTLs | Vendor/backup visibility |

### 19.3. Aggregate comparisons

```sql
-- Execute separately on protected source/target DBs, returning aggregates.
SELECT tenant_ref,
       COUNT(*) AS total_completion_rows,
       COUNT(DISTINCT learner_ref) AS distinct_learners,
       COUNT(*) FILTER (WHERE completion_state = 'FINAL')
           AS finalized_rows
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
GROUP BY tenant_ref;
```

`COUNT(DISTINCT learner_ref)` differs from total attempts/records; define business grain explicitly. `TenantRef` itself can be linkable—display only to authorized roles.

### 19.4. Checksums

Raw row digests help catch mismatches, yet stable per-person hashes remain linkable and dictionary-vulnerable; run enclave comparisons or purpose-scoped keyed digests when architecturally appropriate, keeping full sensitive digests out of shared reports.

### 19.5. Field mappings

Converting a score from `8.5/10` to `85/100` requires rounding/precision/NULL/locale checks; verify UTC vs local date timestamps. Data accuracy matters just as much as data protection, especially for academic outcomes.

### 19.6. Authorized row-level diagnostics

Upon aggregate mismatches, debug per scoped batch/tenant inside authorized enclaves using safe references, redacted outputs, and short TTLs. Never produce an indefinite `diff_all_personal_data.csv` CI artifact.

### 19.7. Privacy correctness

Verify field allowlists, zero unexpected PII, source retention states, tenant isolation, absence of leaked secrets/raw log payloads, and cross-release linkability of derived aggregates where relevant. Passing data accuracy while failing privacy still blocks cutover/sharing.

### 19.8. Cutover acceptance

Release gates must separate `SOURCE_INTEGRITY_PASS`, `TARGET_INTEGRITY_PASS`, `AUTHORIZATION_PASS`, `PRIVACY_CONTROL_PASS`, `ROLLBACK_READY`, `RETENTION_PLAN_APPROVED`, and `COPY_INVENTORY_COVERAGE`; on critical unknowns, `HOLD`/`REVIEW` rather than compressing everything into one 100% score.

## 20. Cutover: go/no-go criteria and valid copies in the rollback window

### 20.1. Pre-cutover

Reconcile source/target within defined eligible scopes, monitor CDC lag, test tenant authz, verify feature flags/routing, schema versions, DR/backup readiness, privacy/retention contracts, and active migration credentials. Data owners/systems/security/legal (when needed) sign off on residual risks.

### 20.2. Commit point

Establish the source-of-truth at a cutover epoch: which system accepts writes, CDC stream direction, cache invalidation, and consumer offsets. Never let legacy and new systems process user deletion requests inconsistently.

### 20.3. Purpose of rollback windows

A read-only legacy source or rollback snapshot may remain during an **approved time-bound window** to handle failures—never treat it as permanent business operations. Tie expiry to events, owners, backup dependencies, and incident/legal holds.

### 20.4. Restricting the old system

Post-traffic cutover, tighten network/IAM access on legacy sources, turn off unneeded write paths/exports, and audit reads. Legacy sources kept briefly for rollback must not become shadow analytics datasources.

### 20.5. Post-cutover monitoring

Track data divergence, wrong-tenant attempts, unexpected source writes, stale cache reads, CDC lag, deleted-subject resurfacing, duplicate notifications, and migration-job copy creation past cutoff.

### 20.6. Rollback decisions

Rollback is not just re-pointing DNS. Account for target-only writes, schema incompatibilities, missed deletions, service credentials, data subject requests, and legacy copy classifications. Assign a clear decision owner and keep safe evidence.

### 20.7. Exiting the rollback window

Close only after stability/error budgets, domain accuracy, backup/restore drills, open incidents/holds, and authorized sign-offs complete. Extending the rollback period demands a scoped/expiring exception and fresh copy-exposure reviews.

### 20.8. Preparing decommission

Freeze new snapshot/export generation, catalog remaining versions/replicas, schedule per-target dispositions, revoke temporary identities after safe handoffs, and keep minimal evidence with policy-bound retention. Never declare `CLEANUP_COMPLETE` prior to readback/verification.

## 21. Retention and expiry of temporary migration copies

### 21.1. "Temporary" needs an endpoint

Each copy needs an **expiry trigger**, policy version, and owner: bootstrap snapshots after verified backfill, ID mappings after the rollback window, failed batch artifacts after case closure, and legacy sources after approved decommissioning—with distinct rules for holds/exceptions.

### 21.2. Retention duration cannot be inferred from classification

`CONFIDENTIAL`/`RESTRICTED` sets protection baselines, not 7/30/90-day lifespans. Retention depends on purpose, data category, cutover/rollback events, legal/contractual obligations, incident holds, recovery dependencies, and vendor behavior.

### 21.3. Timestamps

```text
createdAt                 When copy first materialized
lastUsedAt                Last verified use for approved migration purpose
cutoverAt                 Traffic/writes switch point
rollbackWindowEndsAt      Approved fallback decision deadline
dispositionDueAt          Policy-derived cleanup/hold review
dispositionRequestedAt    Cleanup command accepted/scheduled
verifiedAt                Tested scoped postcondition
```

Never reset `createdAt` on file renames, moves, or re-uploads. Never infer `lastUsedAt` from object access events lacking sufficient audit coverage.

### 21.4. Event-triggered expiry

A rule might state "after cutover is accepted, the rollback window ends, zero holds are active, and DR backups are verified". Resolve conditions into testable states and due timestamps—never pick arbitrary short TTLs that break recovery.

### 21.5. Legal/preservation holds

Holds define authority, scope, start/end/review dates, restricted usage, and access controls. Holds suspend conflicting disposal while forbidding unrestricted analytics/AI training. Upon hold release, re-evaluate policy rather than keeping copies forever out of neglect.

### 21.6. Multiple purposes

A snapshot serving both rollback and a legal hold must log both `obligationRefs` with independent constraints rather than deleting blindly when one purpose ends. Still, never keep using a snapshot for dev once only evidence preservation remains.

### 21.7. Archived copies

Moving to cold tiers alters cost/latency, not existence, classification, or privacy duties. Moving a temporary copy into long-term archival demands purpose/retention/restore guards and review since "temporary" shifted to long-term.

### 21.8. Overdue management

Track `EXPIRY_DUE`, `OVERDUE`, `HOLD_ACTIVE`, `DISPOSITION_REQUESTED`, `VERIFIED_IN_SCOPE`, and `UNKNOWN`. Unapproved overdue high-risk copies warrant immediate access tightening during review—avoid auto-deleting before verifying evidence/DR chains.

## 22. Cleanup plans: deleting temporary copies without deleting valid sources

### 22.1. Pre-cleanup checks

Verify authoritative source/target identity, cutover state, rollback needs, legal holds, data subject rights, retention schedules, open reconciliation defects, and sibling workloads referencing copies. Never accidentally wipe the new target DB or DR-critical backups.

### 22.2. Stop producers first

Halt snapshot/backfill jobs, CDC staging exports, scheduled reports, CI artifact generation, debug logging, and matching vendor syncs **before** disposal so deleted copies do not regenerate tomorrow. Avoid halting core production CDC streams when only migration connectors should stop.

### 22.3. Target inventory

Enumerate:

- Staging DBs/tables/volumes and local workdirs.
- Object keys **and versions**, incomplete uploads, replication targets.
- Broker topics/segments/state stores/DLQs with engine retention rules.
- Backups/PITR snapshots/archived logs.
- CI artifacts, test reports, notebooks, screenshots.
- Query results, BI extracts, caches, and search indexes.
- Secret stores/temp credentials, signed URLs, shared-drive downloads.
- Vendor processors/subprocessors/offline recipients.

Never run `rm -rf` on a prefix without inventorying dependencies—irreversible wipes can destroy DR or legal evidence.

### 22.4. Scoped disposition

Submit requests scoped by `migrationRef,copyRef,storageVersionRef,tenantScope,policyVersion,authorizedActor`. Executors must verify deletion authority, retention/hold state, current owner/target maps, and safe bounds—never accept arbitrary buckets/prefixes from user input.

### 22.5. Idempotency

Cleanup retries after timeouts must never delete out-of-scope assets or report false failures when work already completed. Track `dispositionRef`/operation state and read-after-write verification per storage semantics, separating valid 404s from permission errors.

### 22.6. Soft deletion

Soft deletes/tombstones/TTLs in live DBs often merely hide objects while history/replicas/backups linger. Report explicit statuses—`LOGICAL_DELETE_APPLIED`, `TARGET_NOT_RETRIEVABLE`, `BACKUP_EXPIRY_PENDING`—instead of one blanket `deleted=true` boolean.

### 22.7. Credentials and crosswalks

Post-data cleanup, sweep temp service identities, connection strings, ID mapping tables, token vault access, signed URLs, and legacy BI dashboards. Revoking credentials does not erase existing copies; wiping data does not stop remaining accounts from regenerating copies.

### 22.8. Approval to close

Owners/DBAs/security/privacy/DR reviewers confirm postconditions and tracked residuals per risk. Closure may state `CLOSED_WITH_DOCUMENTED_BACKUP_ASSURANCE` or `PARTIAL_VERIFICATION` rather than claiming unverified physical erasure inside opaque vendor backups.

## 23. Deletion/retention verification and anti-resurrection

### 23.1. Four evidence categories

| Evidence type | What it confirms | What it cannot self-confirm |
| --- | --- | --- |
| API acknowledgement | Request received/queued | Physical purge finished |
| Scoped readback | Unretrievable via tested role/path | All backups/offline copies gone |
| Provider lifecycle/attestation | Commitment/observation within provider scope | External recipients also wiped |
| Restore/replay test | Deletion enforced along tested path | Every restore mode and vendor backup is safe |

### 23.2. Per-target states

```text
ACTIVE_APPROVED
  → DISPOSITION_DUE
  → DISPOSITION_REQUESTED
  → EXECUTION_ACKNOWLEDGED
  → VERIFYING
  → VERIFIED_NON_RETRIEVABLE_IN_SCOPE

Alternative:
  HOLD_ACTIVE | BACKUP_EXPIRY_ASSURED | PARTIAL
  UNKNOWN | FAILED | BLOCKED_BY_DEPENDENCY
```

Never let HTTP 202 transition straight from `REQUESTED` to `VERIFIED`. Never infer a scanner's permission-denied means an object vanished.

### 23.3. Verifying object versions

Under object versioning, listing current keys fails sufficiency. Enforce version-aware inventories/lifecycle rules, replicated versions, and legal hold semantics. For immutable objects, verify expiry/holds/restricted access and vendor assurances rather than attempting to break legal immutability.

### 23.4. Verifying staging databases

Confirm authorized DB instances/tables/storage volumes no longer expose accessible data per expected postconditions; evaluate replicas/backups/snapshots separately. Dropping a staging DB leaves WAL/history in backups until expiry—state scopes/limitations accurately.

### 23.5. Verifying CDC streams

Tombstones, log compaction, and retention act with engine-specific lag; mirrors/tiered storage/state stores can linger. Topic cleanup must not break unrelated consumers or DR; verify message absence strictly within authorized epochs/scopes.

### 23.6. Restore anti-resurrection

A full pre-deletion backup retains records subsequently removed from the source. Restore into quarantine, apply authoritative deletion ledgers/holds/retention and current authz before serving. Verify synthetic deleted learners stay absent across APIs/search/analytics.

### 23.7. Offline copies

Downloaded CSVs or email attachments rarely allow remote revocation. Track recipients, transfer logs, and contractual follow-up; log `UNKNOWN_OFFLINE_COPY` or assurance state instead of zeroing counts. Escalate unapproved sensitive transfers via incident/legal workflows.

### 23.8. Closing evidence

Outcomes record `copyRef`, version/scope, target postcondition, evidence method/date/actor, verified/unknown/hold state, and remaining owner. Omit raw PII from evidence reports whenever opaque refs suffice.

## 24. SQL: inventory schema for temporary copies

### 24.1. Catalog separates from source databases

Inventory tracks copy metadata, **never needing full learner rows**. Separating `migration_run`, `migration_copy_asset`, and `migration_copy_observation` captures versions, owners, purposes, sizes, states, and evidence. Schema below is illustrative.

### 24.2. PostgreSQL DDL

```sql
CREATE TABLE migration_run (
    migration_ref          VARCHAR(160) PRIMARY KEY,
    source_ref             VARCHAR(160) NOT NULL,
    target_ref             VARCHAR(160) NOT NULL,
    owner_ref              VARCHAR(160) NOT NULL,
    policy_ref             VARCHAR(160) NOT NULL,
    run_state              VARCHAR(64) NOT NULL,
    approved_at            TIMESTAMPTZ,
    cutover_at             TIMESTAMPTZ,
    rollback_deadline_at   TIMESTAMPTZ,
    created_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE migration_copy_asset (
    copy_ref              VARCHAR(160) PRIMARY KEY,
    migration_ref         VARCHAR(160) NOT NULL
                          REFERENCES migration_run(migration_ref),
    source_asset_ref      VARCHAR(160) NOT NULL,
    destination_ref       VARCHAR(160) NOT NULL,
    copy_type             VARCHAR(64) NOT NULL,
    classification_label  VARCHAR(40) NOT NULL,
    purpose_ref           VARCHAR(160) NOT NULL,
    owner_ref             VARCHAR(160) NOT NULL,
    field_contract_ref    VARCHAR(160),
    retention_policy_ref  VARCHAR(160) NOT NULL,
    disposition_state     VARCHAR(64) NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    due_at                TIMESTAMPTZ,
    asset_version         BIGINT NOT NULL DEFAULT 1
);

CREATE TABLE migration_copy_observation (
    observation_ref       VARCHAR(160) PRIMARY KEY,
    copy_ref              VARCHAR(160) NOT NULL
                          REFERENCES migration_copy_asset(copy_ref),
    scan_ref              VARCHAR(160) NOT NULL,
    observed_at           TIMESTAMPTZ NOT NULL,
    object_version_ref    VARCHAR(160),
    logical_bytes         BIGINT,
    physical_bytes        BIGINT,
    observation_status    VARCHAR(64) NOT NULL,
    evidence_ref          VARCHAR(160)
);

CREATE INDEX idx_mig_copy_due
    ON migration_copy_asset(disposition_state, due_at);

CREATE INDEX idx_mig_copy_obs
    ON migration_copy_observation(copy_ref, observed_at DESC);
```

This migration metadata schema is illustrative; production demands constraints/enums, tenant scoping, legal hold and approval tables, size/non-null validations, unique scan/version keys, immutable audits, access grants, and retention for the catalog itself.

### 24.3. Finding orphan/overdue candidates

```sql
SELECT c.copy_ref, c.migration_ref, c.copy_type,
       c.classification_label, c.owner_ref,
       c.disposition_state, c.due_at
FROM migration_copy_asset c
WHERE c.disposition_state IN ('ACTIVE_APPROVED', 'REVIEW_DUE')
  AND c.due_at < NOW()
ORDER BY c.due_at, c.copy_ref;
```

Queries generate **candidate lists** only; join/check holds and recovery dependencies before permitting deletion. Null `due_at` rows evade this filter and need a separate rule.

### 24.4. Missing metadata

```sql
SELECT copy_ref, migration_ref, copy_type, destination_ref
FROM migration_copy_asset
WHERE owner_ref = ''
   OR purpose_ref = ''
   OR retention_policy_ref = ''
   OR classification_label IN ('UNKNOWN', 'UNCLASSIFIED');
```

`NOT NULL` DDL does not reject empty strings; enforce `CHECK` constraints/validated refs in production. This query cannot detect **undiscovered** copies—reconcile actual storage inventories.

### 24.5. Observation coverage

Link latest healthy `scanRun`/observation states to active copies; permission denials/scan outages must mark stale/unknown rather than promoting `disposition_state=VERIFIED`. Versioned objects need distinct key/version identities.

### 24.6. Security

Authorize only migration reviewers to view exact `destinationRefs`/tenants. Strip signed URLs/email-bearing file paths; use opaque IDs and protected mappings. Enforce auditing/retention on catalog history so it never turns into a fresh leak.

### 24.7. TTL source of truth

`due_at` derives from cutover/rollback/hold/contract rules and policy versions. Prevent job retries from resetting `dueAt` or UI edits from stripping retention semantics.

### 24.8. Disposition ledger

Maintain an event ledger (`disposition_requested`/`target_ack`/`verified`) recording `operationRef`, authority, `evidenceMethod`, scope, and outcome—never confuse updating one metadata column with verified storage deletion.

## 25. SQL: safe source queries and migration checks

### 25.1. Source structure

For learning tables, identify business keys, tenancy, status, source update/delete epochs, retention eligibility, and foreign keys. Never execute `SELECT *` or dump full course/learner records outside authorized source trust boundaries.

### 25.2. Sample migration projection

```sql
-- Example read-only eligibility query inside a trusted migration job.
SELECT c.tenant_ref,
       c.learner_ref,
       c.course_ref,
       c.completion_state,
       c.updated_at
FROM learning.course_completion c
WHERE c.tenant_ref = :approved_tenant_ref
  AND c.updated_at < :snapshot_cutoff
  AND c.disposition_state = 'ACTIVE';
```

`disposition_state='ACTIVE'` illustrates the sample model—do not copy verbatim if your schema lacks it. Eligibility still requires evaluating holds/retention/business semantics.

### 25.3. Scoped reconciliation counts

```sql
SELECT tenant_ref,
       COUNT(*) AS eligible_rows,
       COUNT(DISTINCT learner_ref) AS distinct_learners,
       COUNT(*) FILTER (WHERE completion_state = 'FINAL')
         AS final_states
FROM learning.course_completion
WHERE tenant_ref = :approved_tenant_ref
  AND updated_at < :snapshot_cutoff
  AND disposition_state = 'ACTIVE'
GROUP BY tenant_ref;
```

Run matching queries against the target schema (potentially with different table names). Identical row counts guarantee neither accurate field mapping nor absence of migrated deleted records.

### 25.4. Cross-tenant integrity

When target uses composite keys:

```sql
-- Illustrative orphan check in a tenant-scoped target schema.
SELECT COUNT(*) AS invalid_tenant_learner_links
FROM target.course_completion c
LEFT JOIN target.learner_profile l
  ON l.tenant_ref = c.tenant_ref
 AND l.learner_ref = c.learner_ref
WHERE l.learner_ref IS NULL;
```

Zero orphans checks just one invariant; combine with unique business keys, authorization tests, cross-tenant negative join checks, data quality, and intentionally deleted profile semantics.

### 25.5. Timestamp precision

Precision/timezone shifts corrupt ordering/retention triggers. Compare source/target via normalized time semantics rather than raw string matches, testing DST/timezone cases when business-relevant.

### 25.6. Checksums are not automatically safe

Stable row digests aid mismatch detection yet risk linkability and dictionary inversion if anyone holds candidate inputs. Run comparisons in DB/enclaves, outputting aggregated mismatches and protected evidence refs—keep per-learner digests out of CI.

### 25.7. Snapshot consistency

If sources mutate mid-copy, source counts at T1 and target counts at T2 can legitimately differ. Anchor on snapshot markers/cutover epochs and CDC lag rather than calling gaps "data loss" prematurely.

### 25.8. No destructive SQL as validation

Never run `TRUNCATE`/`DROP DATABASE` unapproved simply to verify byte reductions. Run destructive checks strictly in authorized synthetic/staging environments; real cleanup follows scoped disposition workflows with verified dependencies.

## 26. Java/Spring Boot: copy states and policy gates

### 26.1. Never let controllers unilaterally trigger cleanup

A REST endpoint taking `migrationRef` and `delete=true` from a client to run `DROP DATABASE` is an anti-pattern. Require verified identity, owner/authority, purpose/hold/rollback checks, exact `copyRef`/version, scoped executors, and postcondition verification. The domain sketch below does not delete data on its own.

### 26.2. Illustrative types

```java
package com.example.learning.migration;

public enum MigrationCopyState {
    ACTIVE_APPROVED,
    DISPOSITION_DUE,
    DISPOSITION_REQUESTED,
    EXECUTION_ACKNOWLEDGED,
    VERIFYING,
    VERIFIED_NON_RETRIEVABLE_IN_SCOPE,
    HOLD_ACTIVE,
    BLOCKED_BY_DEPENDENCY,
    PARTIAL,
    UNKNOWN,
    FAILED
}
```

Never derive ordering or authority from enum ordinals. Transitions branch rather than advancing strictly linearly.

### 26.3. Copy record

```java
package com.example.learning.migration;

import java.time.Instant;

public record GovernedMigrationCopy(
        String copyRef,
        String migrationRef,
        String sourceRef,
        String destinationRef,
        String fieldContractRef,
        String classification,
        String purposeRef,
        String retentionPolicyRef,
        String ownerRef,
        MigrationCopyState state,
        Instant createdAt,
        Instant dispositionDueAt
) {}
```

The record holds no raw learner data, yet `sourceRef`/`destinationRef` expose topology—restrict registry access. Validate missing/unknown fields.

### 26.4. Decision response

```java
package com.example.learning.migration;

public record DispositionDecision(
        boolean allowed,
        String safeReasonCode,
        String policyVersionRef
) {}
```

A plain boolean suffices only for illustration. Production decisions include `REVIEW_REQUIRED`, obligations, target/version bounds, holds, `approvalRef`, and retry/window terms.

### 26.5. Policy boundary

```java
package com.example.learning.migration;

public interface MigrationDispositionPolicy {
    DispositionDecision evaluate(
            VerifiedMigrationPrincipal principal,
            GovernedMigrationCopy copy,
            TrustedRetentionAndHoldContext context);
}
```

`VerifiedMigrationPrincipal` and `TrustedRetentionAndHoldContext` are app-specific domain types built server-side from authenticated identities and current policy/hold/DR registries—never client-supplied flags.

### 26.6. Service outline

```java
package com.example.learning.migration;

public final class MigrationCopyDispositionService {
    private final GovernedCopyRegistry registry;
    private final MigrationDispositionPolicy policy;
    private final ScopedDispositionScheduler scheduler;

    public MigrationCopyDispositionService(
            GovernedCopyRegistry registry,
            MigrationDispositionPolicy policy,
            ScopedDispositionScheduler scheduler) {
        this.registry = registry;
        this.policy = policy;
        this.scheduler = scheduler;
    }

    public DispositionReceipt requestDisposition(
            VerifiedMigrationPrincipal principal,
            String copyRef) {
        GovernedMigrationCopy copy =
                registry.requireCurrentCopy(copyRef);
        TrustedRetentionAndHoldContext context =
                registry.requireCurrentRetentionContext(copyRef);

        DispositionDecision decision =
                policy.evaluate(principal, copy, context);
        if (!decision.allowed()) {
            return DispositionReceipt.denied(
                    decision.safeReasonCode());
        }
        // Enqueue only a scoped, idempotent operation.
        // Completion/verification belongs to a separate workflow.
        return scheduler.enqueueVerifiedScope(copy, decision);
    }
}
```

**Architectural illustration only—not compile-ready production code**: interfaces/classes `GovernedCopyRegistry`, `ScopedDispositionScheduler`, and `DispositionReceipt` are omitted. Production demands atomic version checks, typed authz, idempotency, event audits, timeouts, holds, recovery, and an actual deletion executor.

### 26.7. TOCTOU and race conditions

Between policy evaluation and execution, holds or cutover state can shift. Schedulers/executors must revalidate current asset/policy/hold versions at execution time—never trust a stale `ALLOW`.

### 26.8. Completion semantics

`enqueueVerifiedScope` merely enqueues work—never mark `VERIFIED`. An independent verifier or evidence callback inspects actual storage state, object versions, and downstream copies, defaulting to `UNKNOWN` when visibility is lacking.

## 27. Observability: copy growth, overdue copies, and visibility

### 27.1. Measuring three layers

**Logical copies** (datasets/staging tables), **physical copies/versions** (snapshots, WAL, replicas, object versions), and **sensitive exposure surfaces** (roles, recipients, regions). A DR storage spike may be legitimate; a small public CSV creates urgent risk.

### 27.2. Custom metrics

```text
migration_copy_active_assets
migration_copy_observed_bytes
migration_copy_created_total
migration_copy_overdue_assets
migration_copy_disposition_requested_total
migration_copy_disposition_verified_total
migration_copy_inventory_scan_failures_total
migration_copy_unapproved_recipient_findings_total
migration_cdc_lag_seconds
migration_backfill_failed_batches_total
migration_restore_deleted_record_findings_total
```

These names are **illustrative custom metrics** requiring explicit instrumentation—not defaults from Spring Boot/Prometheus/Kafka. Pick counters/gauges matching semantics and omit per-learner labels.

### 27.3. Active vs created

`migration_copy_created_total` is a cumulative event counter resetting on restarts—not active copy count. `migration_copy_active_assets` is a gauge snapshot that can drop during scan failures, requiring scanner health/freshness metrics.

### 27.4. PromQL example: creation rate

```promql
sum by (copy_type) (
  rate(migration_copy_created_total[15m])
)
```

Outputs represent estimated events/second inside the window, not copy count. Keep instrumentation idempotent so retries do not double-count created events.

### 27.5. PromQL example: overdue copies

```promql
sum by (classification,copy_type) (
  migration_copy_overdue_assets
)
```

Collectors must already distinguish holds/approved recovery retention from genuinely overdue copies rather than flagging held artifacts for auto-deletion.

### 27.6. Scan failures

```promql
sum by (surface) (
  increase(migration_copy_inventory_scan_failures_total[1h])
)
```

On scanner 403s or vendor API outages, alert on lost visibility—never treat `observed_bytes=0` as proof of clean storage.

### 27.7. Growth baselines

Daily backups, 24h dual-runs, CDC replay batches, and retries follow expected shapes. Alert on deviations against declared plans, new recipients/regions, missing TTLs, unclassified fields, and copy generation post-cutover—not generic "bytes up 10%".

### 27.8. Cardinality and privacy

Metric labels stick to `stage,copy_type,classification,environment,risk_tier`—never `email,learner_ref,file_path,signed_url,raw_snapshot_id`. Keep `copyRef`/`tenantRef` in protected inventories and stamp reports with source/coverage dates.

## 28. Third parties, vendor migration tools, and exported copies

### 28.1. Data transfer authorization

A vendor assisting with schema mapping or checks never acquires implicit rights to full raw sources. Review contracts/purposes/processing roles, approved fields, access, regions, subprocessors, retention/return/deletion, and support logs pre-transfer.

### 28.2. Transfer ledger

```json
{
  "transferRef": "TRANSFER-SYNTH-017",
  "migrationRef": "MIG-SYNTH-2026-017",
  "sourceRef": "COURSE-COMPLETION-v3",
  "recipientRef": "APPROVED-MIGRATION-PROCESSOR",
  "fieldContractRef": "COMPLETION-MINIMAL-v2",
  "purposeRef": "TARGET-SCHEMA-VALIDATION",
  "classification": "CONFIDENTIAL",
  "policyVersionRef": "MIGRATION-COPY-HANDLING-v3",
  "transferState": "AUTHORIZED",
  "rawDataInLedger": false
}
```

Illustrative manifest; an `AUTHORIZED` status proves neither right endpoint config nor enforced projections—test outbound fields/authz and network destinations directly.

### 28.3. Vendor temporary storage

Managed ETL/migration platforms may create job staging, checkpoints, connector logs, cloud snapshots, restored DBs, or incident diagnostics. Never assert all vendors behave alike; review exact product versions, settings, DPAs, and region/backup policies.

### 28.4. Subprocessors

Processors may delegate to external cloud storage/support monitors; privacy/security reviews track downstream disclosures and contractual terms. Dashboards may hide physical storage—mark `ATTESTED`/`UNKNOWN` instead of entering zero.

### 28.5. Offboarding

Post-migration: halt transfers, revoke credentials, end support sessions, submit return/deletion requests, and track backup/archive retention, hold exceptions, and evidence. Revoking API keys never wipes internal vendor logs/copies.

### 28.6. Offline reports

Consultants downloading reconciliation CSVs or screenshots may retain local files; expiring shared links leaves downloads intact. Minimize exported fields upfront, enforce secure workspaces, apply sensible ACLs/watermarks, record recipient duties, and never promise impossible remote wipes.

### 28.7. Contract/config drift

Vendor region switches or turning on auto-diagnostics/raw payload capture mid-migration require fresh reviews. Prior-year DPAs do not cover changed product terms/subprocessors/configs.

### 28.8. Evidence classes

Track `OBSERVED_TARGET_DELETION`, `VENDOR_ATTESTED_RETENTION`, `CONTRACT_ASSURED`, and `UNKNOWN_OFFLINE_COPY` cleanly; claim verification strictly within observed scope—never assert "100% physical purge" over unobservable vendor backups.

## 29. Legal, privacy, and business obligations in migration

### 29.1. Migration never opens new purposes

Moving DBs from System A to B does not authorize training AI models, selling data, building marketing profiles, or vendor sharing outside original purpose. Secondary uses require separate assessments/approvals.

### 29.2. Data processing roles

Controller/processor/subprocessor distinctions and jurisdictional rules depend on concrete facts/contracts. Classifications and technical controls help enforce terms yet never make legal determinations—involve privacy/legal where required.

### 29.3. Retention/legal holds

Old source records may carry retention duties or mandate deletion upon expired purpose. Migrations must neither reset retention clocks nor override holds. Isolate preserved evidence copies from ordinary app operations.

### 29.4. Data subject rights

When access/correction/deletion/restriction requests arrive during rollback windows, authoritative handling must propagate across source, target, and active copies. Never let target deletes get overwritten by restoring an un-reconciled old snapshot.

### 29.5. Accuracy obligations

Gradebooks, appeals, certificates, and account states carry accuracy requirements; checksum storage proves neither semantic mapping accuracy nor proper permissions. Cross-tenant copy errors damage both security/privacy and integrity.

### 29.6. Sensitive minors/guardians

Learning platforms often hold learner and guardian data; obligations depend on law/context. Never use one learner's deletion flag to wipe or keep guardian, instructor, or third-party data embedded in support notes indiscriminately.

### 29.7. Cross-border transfers

New cloud regions or vendor tooling can move data across borders. Review transfer restrictions, DPAs, localization rules, and controls before moving bytes—TLS/at-rest encryption alone does not settle transfer lawfulness.

### 29.8. No universal statutory deadlines

This lesson sets no 30/90-day timeline as universal law for migration copies. Real retention/notice/deletion periods stem from internal policies, law, contracts, DR needs, and documented risk authority.

## 30. Migration copy incidents: distinguishing copy growth from exposure

### 30.1. Incident triggers

Publicly exposed restricted dumps, credentials in logs, unapproved vendors receiving full gradebooks, staging DBs open to broad subnets, cross-tenant copy errors, or post-cutover unauthorized exports all warrant security/privacy triage.

### 30.2. Evaluating evidence

A public object proves reachability, not confirmed downloads; access logs can have gaps. Synthetic canary hits differ from live PII exposure; 404 from an unauthorized role never proves erasure.

### 30.3. Incident workflow

```mermaid
flowchart TD
    ALERT["Unexpected copy, access or sensitive field alert"]
    CONTAIN["Stop new copies, restrict exposure"]
    QUAL["Validate data class, actual access and telemetry"]
    TRACE["Map source, copies, recipients, versions"]
    HOLD["Check preservation, DR and legal constraints"]
    FIX["Fix pipeline/ACL/fields; scoped disposition"]
    VERIFY["Verify postconditions and restore/replay"]
    CLOSE["Record evidence, unknowns, owners, regression tests"]
    ALERT --> CONTAIN --> QUAL --> TRACE --> HOLD --> FIX --> VERIFY --> CLOSE
```

During active leaks, contain exposure immediately before completing forensics; preserve minimum evidence per incident rules without wiping forensic logs or held data indiscriminately.

### 30.4. Immediate controls

Block public object access, revoke/shorten exposed URLs, disable raw DEBUG/TRACE, isolate staging, pause unapproved vendor egress, and rotate compromised keys per risk. Never tear down production DR before assessing dependencies.

### 30.5. Scoping

Trace from `migrationRef` across active copies, old versions, access paths, downloads, retained Kafka topics, regions, and vendors. Keep raw records out of public tickets meant to "prove users were impacted".

### 30.6. Data subject impact

Assess categories, linkability, affected subject counts/scopes where evidenced, potential accessors, confirmed accesses, and legal/contract notifications when triggered. Report uncertainties plainly instead of declaring confirmed breaches from isolated patterns.

### 30.7. Recovery

Fix the copy-generating pipeline, ACLs/authz, field projections, and retention; validate target correctness/access. On rollback, preserve deletions/holds and tenant isolation while watching retry copy proliferation.

### 30.8. Postmortem

Embed data contracts/CI gates, lifecycle tags with enforced TTLs, ephemeral identities, safe logging, full inventory coverage, deletion/restore tests, and explicit owners/expiry from day one. Closed incidents should leave behind synthetic canary regression checks.

## 31. Case study A: production clone for migration tests outlives its purpose

### 31.1. Context

Developers migrated progress schemas from a PostgreSQL monolith to a new service. For performance testing, they dumped the full production DB into staging, ran a script replacing `email` and `full_name` with fake strings, and worked against the migration. Staging held ~500,000 rows preserving `guardian_phone`, exact enrollment timestamps, rare support notes, and grade histories; one SQL dump sat in bucket `migration-temp`.

### 31.2. False assumptions

"Masking two columns makes it anonymous"; "test environments ignore prod policy"; "a bucket named `temp` auto-cleans"; "post-cutover snapshots lose sensitivity"; "when pipelines go green, CI artifacts hold only technical logs". All five fail without explicit verification.

### 31.3. Root causes

- Missing necessity/purpose approval for full-data cloning.
- Masking script ignored quasi-identifiers, free text, and attachments.
- Staging credentials opened broadly to developers.
- Snapshots held object versions with zero lifecycle policies.
- Failed migration tests wrote raw row diffs into CI artifacts.
- Raw dump lacked an owner, disposal plan, or rollback deadline.
- Source/target classification tags failed to propagate to the test clone.

### 31.4. Synthetic risk matrix

| Asset | Source label/risk | Exposure | Action |
| --- | --- | --- | --- |
| Production source | `CONFIDENTIAL`/`RESTRICTED` mix | Restricted prod | Maintain baseline policies |
| Full SQL dump | Identical sensitive contents | Migration bucket | Lock down + policy review |
| Masked staging DB | Still linkable | Developer access | Quarantine/review |
| CI assertion artifact | Raw failed rows | Broad CI viewers | Contain + safe cleanup |
| Old object versions | Historical originals | Storage versions | Inventory expiry/holds |
| Local developer copy | Unobserved | Potentially unmanaged | Incident/access triage |

Levels/roles are illustrative; real cases verify fields, permissions, contracts, and risk.

### 31.5. Remediation

1. Halt further full cloning and lock down staging/bucket permissions.
2. Identify exact sources, object keys/versions, CI/local copies, and recipients.
3. Switch to synthetic fixtures or minimal protected production subsets when legitimately necessary.
4. Where masking applies, validate uniqueness/linkage, free text, and downstream logs.
5. Assign owners, TTLs/holds, retention, and per-copy deletion verification.
6. Revoke temp credentials once rollback/DR needs conclude.
7. Verify restore/test jobs cannot regenerate raw dumps.
8. Log unknown offline copies and follow-up tasks.

### 31.6. Acceptance tests

```text
New routine integration tests: synthetic fixtures only
Full production clone job: disabled unless explicitly authorized
Staging access: scoped, time-bound and audited
SQL dump current/noncurrent versions: inventoried
CI failures: do not print raw student values
Rollback/DR dependencies: reviewed before disposal
Old copies: verified/held/unknown per target
```

### 31.7. Utility trade-off

Synthetic data can miss rare query skews; if benchmarking needs real cardinalities, build synthetic distributions from privacy-safe aggregate statistics or run authorized restricted load tests per policy instead of cloning raw notes/contacts.

### 31.8. Takeaways

**A "masked" staging clone often stays personal data and turns into an ungoverned long-term copy.** Justify every full copy upfront and enforce lifecycles on test artifacts and old object versions.

## 32. Case study B: CDC replay/rollback resurrects deleted records

### 32.1. Context

During migration to a multi-tenant DB, the source took a bootstrap snapshot at T0 and streamed CDC through T3. A learner submitted a deletion request with no remaining retention obligation at T1, and the live system deleted the record at the source; at T2, the target restored the T0 snapshot during a rollback drill, then replayed legacy Kafka events whose consumer lacked an authoritative deletion epoch.

### 32.2. Failure mode

The target resurrected the learner's record in search/analytics even though the source no longer held it. Having a tombstone on the Kafka topic does not prove consumers properly applied ordering, compaction, mirrors, state stores, and policy. The restore succeeded technically yet failed the privacy lifecycle.

### 32.3. Illustrative timeline

```mermaid
sequenceDiagram
    participant S as Source DB
    participant D as Deletion Ledger
    participant K as Historical CDC
    participant T as Target DB
    participant R as Migration Restore
    Note over S,T: T0 Bootstrap snapshot
    S->>T: Initial copy contains synthetic learner
    Note over S,T: T1 Approved deletion
    S->>D: Record deletion epoch and scope
    S->>K: Emit deletion change / tombstone
    Note over T,R: T2 Restore old snapshot
    R->>T: Rehydrate data from T0
    K->>T: Replay prior event (potentially stale)
    D->>T: Reconcile current deletion obligations
    Note over T: Do not serve until verification
```

Diagram illustrates the pattern without claiming every Kafka connector emits identical tombstone semantics; inspect actual source delete events, log compaction, and configs.

### 32.4. Root causes

- Deletion/hold ledger omitted from migration planning.
- Replay consumer checked only latest event timestamps from untrusted clocks.
- Restore traffic opened before reconciling current deletion states.
- Temporary target caches/search indexes lacked invalidation.
- Rollback drills checked only row counts and service health.
- Historical CDC topics/backup copy inventories lacked verification.

### 32.5. Remediation

1. Quarantine the restored target and block serving unauthorized records.
2. Fetch current authoritative deletion/hold/purpose policies within valid scope.
3. Reconcile subject/tenant deletion epochs and apply needed removals/restrictions.
4. Check search/cache/analytics indexes and downstream copies.
5. Verify event ordering/idempotency, tombstones, replays, and concurrent updates.
6. Audit backup expiry/holds and retention on historical CDC streams.
7. Update restore runbooks/gates prior to traffic cutover.
8. Record verified vs unknown backup/vendor scopes.

### 32.6. Negative/positive tests

Negative: a synthetic deleted learner restored from an old snapshot must stay absent from APIs/search after reconciliation. Positive: an academic record under valid legal hold and mandatory retention must remain preserved without unlawful deletion, while active learners/grades remain accurate and available.

### 32.7. Evidence

```yaml
case_b_postrestore_evidence:
  case_ref: MIG-CASE-B-SYNTH
  restored_snapshot_ref: SYNTH-T0-SNAPSHOT
  deletion_ledger_scope: SYNTH-TENANT-A
  restore_quarantine_applied: true
  replay_ordering_test: PASS_IN_TESTED_SCOPE
  deleted_subject_api_check: PASS_IN_TESTED_SCOPE
  search_cache_check: REVIEW_COMPLETE_IN_TEST
  external_backup_scope: UNKNOWN
  overall_state: PARTIAL_VERIFICATION
```

### 32.8. Takeaways

**Rollbacks and restores belong inside the data privacy lifecycle.** Backups kept legitimately for DR can still restore erased data; enforce current deletion ledgers and pre-serving verification.

## 33. Case study C: cloud migration creates out-of-region and unowned exports

### 33.1. Context

A team migrated a data warehouse to a managed analytics platform. The migration job ran a full export of grades/contact data as Parquet into a temporary bucket; the vendor connector auto-created staging objects in a secondary region and logged diagnostics into a support SaaS. The team believed only one Parquet copy existed, whereas current/noncurrent versions, retry files, download manifests, and vendor backups all persisted.

### 33.2. Synthetic findings

```text
Declared temporary object             1
Current staged Parquet objects         24
Noncurrent object versions             13
Incomplete multipart uploads            2
Unapproved secondary recipient          1
Vendor backup copies             UNOBSERVED
Bucket lifecycle expiry                 MISSING
Analytics purpose-approved fields       PARTIAL
```

Figures are synthetic. Do not add categories up into "41 physical copies" without standardizing units and overlaps; separate logical datasets, keys, versions, and transfers.

### 33.3. Root causes

- Full exports ignored approved field contracts.
- Cross-region/vendor defaults went unreviewed.
- Job retries created unique keys while abandoning incomplete uploads.
- A bucket tagged `migration-temp` carried no real lifecycle policy.
- Public links/permissions or overly broad ACLs lacked runtime verification.
- Vendor handoffs lacked retention/deletion confirmations.
- Missing orphan detection or post-cutover artifact owners.

### 33.4. Containment and triage

Halt unauthorized egress and new exports; tighten bucket/vendor access; identify actual regions/recipients, sensitive fields, confirmed accesses, and copy versions. Preserve minimal protected evidence; assess contractual/legal obligations without calling potential exposure a "confirmed breach".

### 33.5. New policy

```yaml
cloud_migration_copy_controls:
  policy_ref: MIG-CLOUD-COPY-v3
  fields_contract_ref: ANALYTICS-MINIMAL-PROJECTION-v2
  approved_regions_ref: APPROVED-DATA-REGIONS-v2
  approved_recipients_ref: DATA-TRANSFER-CONTRACT-v2
  unknown_destination_action: DENY
  require_object_version_inventory: true
  require_expiry_or_hold_review: true
  require_vendor_copy_assurance: true
  block_public_raw_exports: true
  evidence_storage_ref: RESTRICTED-MIGRATION-EVIDENCE
```

Policy contracts do not configure cloud IAM/lifecycles automatically; apply actual provider/vendor configs and verify with tests.

### 33.6. Remediation

Generate only minimal approved exports, enforce regional IAM and recipient bounds, use idempotent object naming/cleanup, enable version-aware lifecycles, audit vendor/subprocessor and temp-account access, configure rollback/expiry controls, verify postconditions, and record unknowns.

### 33.7. Test scenarios

Unapproved regions/recipients must be denied; objects tagged `CONFIDENTIAL` must reject anonymous downloads; same-run retries must not spawn uncontrolled orphan files; object versions expire per policy; vendor HTTP 202 never counts as purge; legitimate approved DR copies stay recoverable.

### 33.8. Takeaways

**A "temporary" cloud file can multiply into physical copies, regions, and recipients.** Data classification, purpose/recipient limits, copy lineage, effective IAM/lifecycles, and scoped evidence apply continuously before, during, and after migration.

## 34. Acceptance test matrix for Temporary migration copies

### 34.1. Inventory, ownership, classification, and purpose

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Approved copy created | Known source/destination/owner | Inventory record & `purposeRef` |
| Unknown owner | New staging DB | `REVIEW_REQUIRED`/restrict |
| Unknown classification | Export lacks label | Never default `PUBLIC` |
| Field category drift | New `guardianPhone` | Schema/purpose review |
| Source reclassified | Support note turns `RESTRICTED` | Downstream copy review |
| Derived mapping table | Old↔new IDs | Linkability/classification assessed |
| Unapproved purpose | Marketing reads migration copy | `DENY` |
| New recipient | Vendor outside approved contract | `DENY`/escalate |
| Unapproved region | Cross-border staging | Block/review |
| Old copy version | v1 remains in bucket | Historical inventory |
| Missing TTL | Temp file lacks due rule | Finding and owner action |
| Orphan copy | Manual CSV lacks manifest | Quarantine/review, not blind purge |
| Mixed archive | Public + private contents | Strictest sensitive handling |
| Unknown vendor backup | Lacks visibility | `UNKNOWN`/`ATTESTED`, never zero |
| Scanner outage | 403/pagination error | Coverage alert, never deletion |

### 34.2. Minimization/field and row eligibility

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Full entity export | Target needs status only | Block/projection required |
| Forbidden field | Reset token in backfill DTO | Test `FAIL` |
| Tenant scope | Tenant A job reads Tenant B row | `DENY`/isolated run |
| Time window | Out-of-window archived row | Excluded per approved policy |
| Deletion eligibility | Deleted subject inside source snapshot | Evaluate current ledger |
| Active hold | Preserved academic record | Never dropped blindly |
| No source changes | Schema-only dry run | Zero production copy required |
| Rare QI | Exact course/time in external analytics | Disclosure review |
| Hashed email | Stable digest exported | Treat as pseudonymous/linkable |
| Test data | Source is prod-derived | Never auto-labeled synthetic/anonymous |
| Unknown fields | Unrecognized JSON key | Fail/review |
| Free text | Guardian info in support note | Context/PII check |
| Mixed subjects | Learner and instructor records | Proper per-subject handling |
| Aggregate-only purpose | Job demands full gradebook | Challenge necessity |

### 34.3. Bootstrap/backfill/CDC/dual-write

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Snapshot consistency | Concurrent write during extract | Clean snapshot/CDC boundary |
| CDC duplicate | Retry delivers same delta | Idempotent target |
| CDC out-of-order | Older update arrives late | Version/order guard |
| CDC deletion | Post-snapshot tombstone | Accurate target state |
| CDC lag | Consumer stalled | Alert/WAL capacity check |
| New CDC source field | `guardianPhone` added | Privacy schema gate |
| Kafka key/header | Email/JWT embedded | Block/remediate |
| DLQ | Raw failed payload retained | Restricted scope/TTL |
| Dual-write partial fail | Source succeeds, target fails | Recovery/compensation |
| Shadow read | PII diff logged in APM | Safe aggregated metrics |
| Mapping collision | Identical IDs across tenants | Strict tenant isolation |
| Partial batch | Job crashes at 60% | Idempotent resume |
| Duplicate target record | Upsert retry | Unique/business keys preserved |
| Crosswalk | Mapping exposed | Deny analyst access |
| Old and new writes | Competing sources of truth | Cutover epoch/rules enforced |
| Row counts equal | Wrong learner score mapped | Additional integrity checks fail |

### 34.4. Database/cloud security

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Read credentials | Overbroad pipeline identity | Least-privilege finding |
| Cleanup identity | Attempts wiping live prod DB | `DENY` |
| TLS | Certificate verification off | Fails security gate |
| Secret in CI | Connection string printed | Block/rotate/review |
| At-rest encryption | Unencrypted sensitive snapshot | Block/remediate |
| KMS disabled prematurely | Backup cannot restore | DR readiness `FAIL` |
| Cross-region replication | Unapproved destination region | Review/deny |
| Public bucket | `Confidential` export anonymously downloadable | Containment |
| Signed URL | Signature logged to SIEM | Logging finding |
| Object versioning | Old raw version retained | Version-aware cleanup |
| Multipart orphan | Aborted upload lingers | Orphan detection |
| Shared dev clone | Unmanaged laptop copy | Endpoint/governance review |
| Policy/tag mismatch | Private tag, public ACL | Runtime security `FAIL` |
| Vendor processing | Contract vs actual usage mismatch | Block transfer |
| Reused credentials | Role active post-decommission | Revocation check |

### 34.5. Retention, deletion, and restores

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Migration complete | Rollback window still live | Keep approved copy |
| Rollback closed | No hold, due copy persists | Disposition workflow |
| Active hold | Legal preservation | Restricted retention, no unauthorized reuse |
| Hold released | No remaining need | Re-evaluate expiry |
| Migration retry | File recreated post-cleanup | Stop-producer control |
| Delete request 202 | Async accepted | Not `VERIFIED` |
| Wrong-role 404 | Verifier lacks permissions | `UNKNOWN` |
| Current object deleted | Noncurrent versions persist | Partial disposition |
| Backup snapshot | Historical immutable copy | Expiry/restore guard/evidence |
| Old DB restore | Deleted subject resurfaces | Quarantine/reconcile |
| Kafka replay | Stale event revives data | Anti-resurrection guard |
| Stale search/cache | API still serves erased row | Verification `FAIL` |
| Offboarding vendor | Only API key revoked | Old copies stay pending |
| Access past cutoff | Temp identity still works | Access cleanup `FAIL` |
| Wrong cleanup target | Attempts deleting live DB | Hard stop/approval |
| No rollback plan | Aggressive wipe requested | `HOLD_FOR_RECOVERY_REVIEW` |
| Audit evidence | Raw student rows saved | Minimize/restrict evidence |

### 34.6. Monitoring, incidents, and positive tests

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Counter semantics | `created_total` read as active count | Fix metric interpretation |
| Scan failure gauge | Active count drops to zero | `STALE`, not zero-copy proof |
| Metric labels | Learner email embedded | Test `FAIL` |
| Post-cutover growth | Fresh exports still spawning | Alert/root-cause check |
| Copy count vs bytes | Replicas/versions double-counted | Separate dimensions |
| Overdue copy | Missing owner | Escalate, restrict by risk |
| Unknown third-party store | Lacks inventory | `UNKNOWN` with owner |
| Public exposure | 10 KiB PII file | High risk despite tiny size |
| Normal DR backup | Expected generation growth | No blind destructive cleanup |
| Approved minimal backfill | All gates green | Allowed |
| Approved rollback | Inside window, exact source | Preserves functional recovery |
| Synthetic CI test | Fake PII only, edge cases covered | Allowed |
| Authorized research aggregate | Privacy/utility reviewed | Allowed in scope |
| Incident evidence | Safe copy refs only | Audit `PASS` |
| Vendor backup attestation | Lacks direct inspection | Assurance accurately labeled |
| Repeated cleanup calls | Identical `dispositionRef` | Idempotent outcome |

### 34.7. Synthetic acceptance fixture

```yaml
migration_acceptance_fixture:
  mode: SYNTHETIC_ONLY
  source_ref: COURSE-COMPLETION-SYNTH-v3
  target_ref: TENANT-SCOPED-COMPLETION-SYNTH-v4
  tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  subjects: [SYNTH-LEARNER-A1, SYNTH-LEARNER-B1]
  seeded_copy_types:
    - BOOTSTRAP_SNAPSHOT
    - STAGING_DATABASE
    - CDC_TOPIC
    - DLQ
    - RECONCILIATION_EXPORT
    - OBJECT_VERSION
    - ROLLBACK_SNAPSHOT
    - CI_ARTIFACT
  injected_faults:
    - MISSING_TTL
    - WRONG_TENANT_MAPPING
    - DUPLICATE_CDC_EVENT
    - UNAPPROVED_RECIPIENT
    - DEBUG_PII_LOGGING
    - SCANNER_PERMISSION_DENIED
    - DELETED_SUBJECT_REPLAYED
  expected_unknowns:
    - VENDOR_BACKUP_NOT_OBSERVABLE
```

Never inject production-derived identities/credentials into fixtures. Keep synthetic canary values out of test logs/artifacts if policy restricts them.

### 34.8. Verdicts

```text
PASS_IN_DEFINED_SCOPE   Tested postcondition observed for a named copy/tenant
FAIL                    Policy or integrity/privacy violation confirmed
REVIEW_REQUIRED         Authority, contract, hold or DR decision outstanding
UNKNOWN                 Insufficient scan/evidence/provider visibility
NOT_APPLICABLE          Out of scope with approved rationale
```

A passing suite of positive/negative tests never guarantees **every** legacy backup, vendor store, or offline copy is settled. Record coverage, last observation timestamps, evidence methods, and owners.

## 35. Anti-patterns: reasoning that lets "temporary" copies live forever

| Misconception | Why it is wrong | Remediation |
| --- | --- | --- |
| "Migration copy is temporary so needs no owner." | Nobody is accountable for disposal | Owner + ledger |
| "Migration ended so dumps are gone." | Files/versions/backups remain | Per-target verification |
| "Bucket named `tmp` enforces TTL." | Prefixes do not purge objects | Actual lifecycle test |
| "Full DB clone is faster so always better." | Clones unneeded PII | Projection/necessity |
| "All test data is synthetic." | Prod-derived clones | Provenance review |
| "Masking name/email equals anonymous." | QIs/free text persist | Privacy evaluation |
| "Hashing email erases identity." | Dictionary/stable linkage | Pseudonym controls |
| "Crosswalk holds no PII." | Links user identities across estates | Restricted controls |
| "CDC is mere transport, stores nothing." | Retained topics/segments/DLQs | Full inventory |
| "Kafka keys don't count." | Keys/headers hold identifiers | Whole-event contracts |
| "Retries create no new copies." | Tools spawn temp files/versions | Actual observations |
| "Stopping connector purges topics." | Retained logs/backups stay | Broker lifecycle |
| "CDC tombstone erases everywhere." | Compaction/replica/backup lag | Verify exact scope |
| "Dual-write gives native exactly-once." | Partial failures/retries | Idempotency/reconciliation |
| "Last timestamp wins all conflicts." | Clock skew/erasure precedence | Source version/epoch |
| "Matching row counts prove accuracy." | Swapped mappings still match totals | Semantic/integrity tests |
| "File checksum equals privacy check." | Never tests PII exposure | Separate gates |
| "Shadow reads lack side effects." | Logs/APM capture payloads | Safe comparisons |
| "Staging sits in internal network so safe." | Broad IAM/exports/vendors | Trust-boundary review |
| "Encrypted dumps can sit public." | Key/misconfig/metadata risks | IAM + strict ACLs |
| "Used KMS keys never need rotation/expiry." | Standing broad access | Key lifecycles |
| "Keep migration account just in case." | Permanent privileged backdoor | Time-bound revocation |
| "Login succeeding proves access policy." | Overbroad roles/tenants pass too | Negative authz checks |
| "Compressed copies hold less sensitive data." | Compression leaves sensitivity untouched | Same classification |
| "Deleting current object key deletes versions." | Noncurrent versions survive | Version-aware cleanup |
| "Shrinking storage bytes proves learner erased." | Compaction/tiering artifacts | Per-record/copy checks |
| "CI artifacts are just technical output." | Failed dumps/logs carry PII | Artifact governance |
| "Error loggers can print raw rows for debug." | Pushes PII into alerts/CI/APM | Safe refs/error codes |
| "Passing CLI tokens is convenient." | Leaks via shell history/`ps`/logs | Secret stores/identities |
| "`learnerRef` metric labels speed root-cause." | High cardinality/linkability | Protected detail stores |
| "Empty scan means zero copies." | Missing permissions/coverage | `STALE`/`UNKNOWN` |
| "Every post-cutover backup is redundant." | DR chains/legal holds remain | Recovery review |
| "Infinite rollback windows are safest." | Permanent exposure surface | Explicit time bounds |
| "Delete ASAP regardless of DR." | Availability/data-loss impact | Authorized disposition |
| "Read-only legacy source means decommissioned." | Data stays readable | Access/retention/verification |
| "Stopping source writes stops new copies." | Retries/CI/vendor syncs linger | Halt producers/scans |
| "Delete API 202 means physical purge." | Async acknowledgement | Scoped verifier |
| "404 means backups are gone too." | Wrong role/path or hidden versions | Evidence semantics |
| "Deleting source DB satisfies GDPR/compliance." | Derivatives/vendors/backups remain; law varies | Per-copy assessment |
| "Backup restore never impacts erasure." | Resurrects deleted subjects | Deletion-ledger checks |
| "Vendor DPA proves deletion finished." | Contract ≠ direct observation | Assurance/evidence |
| "Offboarding ends once key is revoked." | Vendor histories/logs persist | Disposition follow-up |
| "Cold tiers don't count as copies." | Bytes still reside there | Full lifecycle |
| "Aggregated reports are always anonymous." | Small-cell/differencing inference | Disclosure review |
| "New regions need only TLS." | Residency/transfer laws still apply | Contract/region checks |
| "Legal hold permits broad secondary reuse." | Preservation only | Restricted hold state |
| "Client-supplied `PUBLIC` tag is trustworthy." | Client-controlled | Trusted catalogs |
| "Owner downgrades labels to rush exports." | Conflict of interest | Approvals/SoD |
| "Approved plan needs no runtime checks." | Config drift | Integration/evidence |
| "Migration dashboard 100% = lifecycle closed." | Pending copies/disposal unknown | Exit checklist |

## 36. Frequently asked questions

**Q1. What is a temporary migration copy?** A dataset copy generated/retained to move schemas, systems, storage, or tenants—or support reconciliation, CDC, and rollback—with a defined purpose and expiry.

**Q2. Why doesn't "temporary" mean safe?** Copies often keep raw PII, broad ACLs, old versions, backups, logs, and vendor files; names do not enforce TTLs.

**Q3. How do migration copies differ from backups?** Migration copies serve transitions; backups serve recovery/preservation. A snapshot serving both must document dual dependencies and distinct retention.

**Q4. When is a full clone justified?** When a legitimate technical/business requirement has no viable minimal alternative, under risk/access controls and explicit approval/expiry—never by default.

**Q5. Must we copy emails/notes when migrating completion states?** No, if target needs only course/status; favor explicit projections and source-bound checks.

**Q6. Does masking email and name anonymize a clone?** No. Exact timestamps, rare courses, stable IDs, free text, or crosswalks still re-identify.

**Q7. Does `SHA-256(email)` anonymize a copy?** Not by default; stable digests stay dictionary-invertible and joinable. Apply purpose-scoped keyed pseudonyms, key governance, and field trimming.

**Q8. Are ID crosswalks sensitive?** Yes, because they bridge source and target identities. Restrict permissions, purposes, and retention/verification.

**Q9. Does classification inherit from source?** Raw/full clones match source controls. Derived/trimmed outputs assess actual contents/audience—never auto-downgrade.

**Q10. Do staging environments carry their own classification?** Yes, driven by contents and scope. `TEST`/`STAGING` labels environments, not privacy tiers.

**Q11. When should TTLs be set?** Before creating copies—anchored to purpose/cutover/rollback/hold/contract rules rather than thinking of cleanup after go-live.

**Q12. Is there one universal TTL for all migrations?** No; rollback windows, DR chains, legal/contract holds, and copy types vary. Policies/owners set exact windows.

**Q13. Can full snapshots delete immediately at cutover?** Rarely; rollback and DR dependencies remain. Meet exit criteria before wiping.

**Q14. Does CDC create data copies?** Yes. Topics, segments, mirrors, DLQs, state stores, and backups retain payloads, keys, and headers.

**Q15. Does a Kafka tombstone mean physical erasure?** Not automatically; depends on retention, compaction, mirrors, backups, and consumer stores.

**Q16. How should lagging replication slots be handled?** Triage connector lag and WAL capacity; never drop slots blindly without assessing consistency/recovery impacts.

**Q17. Does dual-write guarantee source equals target?** No. Partial failures, retries, ordering, and conflicts demand idempotency, alerts, and reconciliation.

**Q18. Can shadow reads leak data?** Yes, if raw diffs/requests enter logs, APM, or CI; stick to safe aggregates and restricted diagnostics.

**Q19. Do matching row counts prove migration accuracy?** No; mappings, tenancy, or grades can still break. Run domain, authz, and integrity tests.

**Q20. Can row checksums be published publicly?** Not by default; stable per-person digests remain linkable. Keep comparisons enclave-bound and report aggregates.

**Q21. What metadata does a migration copy need?** `copyRef`/`migrationRef`, source/destination, owner/purpose, classification, fields, tenant/recipient, version, expiry/holds, and state/evidence.

**Q22. Can one object key represent multiple copies?** Yes, via noncurrent versions, replicas, and backups; report exact units without double-counting.

**Q23. Does archiving to cold tiers reduce risk?** It lowers accessibility/cost depending on controls without removing data or retention obligations.

**Q24. Should CI test against full production dumps?** Not by default. Use synthetic data; if prod-derived data is strictly required, enforce isolated environments, approvals, minimal scope, and short TTLs.

**Q25. Are local developer dumps always in central inventory?** Not always; endpoint DLP, governance, and review workflows must detect/remediate off-platform copies.

**Q26. How should migration IAM accounts be structured?** Short-lived, split across source reads, target writes, validation, and cleanup with least privilege, auditing, and post-purpose revocation.

**Q27. Can KMS keys delete immediately after migration?** Not while required encrypted backups/DR chains depend on them, unless an approved cryptographic erasure plan legitimately applies and verifies.

**Q28. May we use a public bucket to transfer files if encrypted?** Not by default; access, recipient, TTL, and regulatory exposure remain. Use private restricted paths with verified IAM.

**Q29. Does an expired signed URL delete the file?** No. It only expires one access capability; objects and downloaded copies persist.

**Q30. Can logs leak PII even when only printing errors?** Yes—exceptions, SQL bind literals, raw HTTP payloads, stacks, and headers leak routinely.

**Q31. May `learnerRef` serve as a metric label?** No; high cardinality and linkability risks apply. Keep metrics low-cardinality with protected drill-downs.

**Q32. If a scan fails, does copy count equal zero?** No. Report `STALE`/`UNKNOWN` and alert on lost visibility.

**Q33. Does `created_total` equal active copies?** No; cumulative event counters differ from active-inventory gauges and reset on restarts.

**Q34. Is vendor deletion HTTP 202 `VERIFIED`?** No; it merely queues requests. Track actual jobs, readbacks, and matching assurances.

**Q35. Does HTTP 404 prove all bytes disappeared?** No; permissions, paths, tenancy, versions, replicas, and offline copies can hide bytes.

**Q36. How do we handle immutable backups?** Verify policy/holds, lock down access/reuse, align expiry/restore reconciliation, capture vendor assurances, and disclose limits rather than breaking recovery chains.

**Q37. Can old backup restores bring back deleted data?** Yes. Quarantine restores and reconcile current deletion/retention ledgers prior to serving.

**Q38. Does a legal hold freeze all migration copies forever?** Depends on scope; restrict preservation tightly to required evidence rather than blanketing unrelated datasets.

**Q39. Does migration reset retention clocks?** Never simply from relocation; map original triggers/source timestamps and current duties faithfully.

**Q40. How are deletion requests handled mid-cutover?** Follow the authoritative workflow/epoch and propagate across source, target, and active copies per law/policy—verifying zero resurrection.

**Q41. Does moving to a new region need legal review?** Potentially, depending on localization/cross-border rules and vendor contracts; TLS alone is insufficient.

**Q42. Does a vendor DPA guarantee zero backup copies?** Only per contractual assurance scope—never equivalent to per-object physical verification.

**Q43. Is vendor offboarding finished once API keys are revoked?** No; historical logs, exports, backups, and subprocessors may persist. Pursue return/deletion terms and evidence.

**Q44. Should orphan files be wiped immediately?** Contain and inspect provenance, holds, and DR links first—blind auto-deletion risks wiping critical evidence or recovery data.

**Q45. Does 100% cutover finish migration?** No. Cleanup, credential revocation, source decommissioning, backups/copies/vendor states, and post-restore validation remain.

**Q46. Must we test positive migration workflows too?** Yes. Valid backups/recovery, authorized instructor access, approved reports, and business logic must keep working alongside `DENY` gates.

**Q47. Can a project close while `UNKNOWN` copies remain?** Depends on risk, authority, and tracked residuals; never falsely declare `COMPLETE_PHYSICAL_PURGE`—assign owners and follow-up dates.

**Q48. Can a tiny token file matter more than terabytes of backups?** Yes, if publicly exposed or compromising active credentials; prioritize by classification and reachability, not just gigabytes.

**Q49. What constitutes minimal cleanup evidence?** Exact copy/version/scope, target postcondition, authority, method/date, outcome, hold/unknown limits, and owner.

**Q50. How do we start migration safely?** Complete inventories, purposes, necessity checks, field projection contracts, IAM/retention/rollback plans, telemetry, and release gates before creating the first copy.

## 37. Practical exercises

Practice strictly within a **simulated** learning platform using synthetic data—never read, delete, or transfer real production data without authorization. Thresholds/examples are design exercises, not vetted production configurations.

### 37.1. Discovery and planning

1. Distinguish migration copies from source replicas, backups, caches, exports, and test clones.
2. Diagram lineage from source PostgreSQL → snapshot → staging → target → CDC → rollback.
3. Author a copy inventory manifest with owners, classifications, purposes, TTLs, and recipients.
4. Define the business purpose for migrating `course_completion` to a multi-tenant service.
5. List needed vs unneeded gradebook columns for a status-only migration.
6. Design eligibility predicates across tenants, time windows, and record states.
7. Classify `email`, `score`, `reset_token`, and `support_note`.
8. Assess linkability risks of an `oldLearnerId ↔ newLearnerRef` crosswalk.
9. Enumerate commonly overlooked copy surfaces: CI, DLQs, caches, backups, vendor logs.
10. Model threats for a cross-region cloud migration.
11. Assign responsibilities across owners, stewards, DBAs, security, privacy, and vendor managers.
12. Write a RACI covering snapshot creation, cutover, rollback, and cleanup.
13. Draft a contract for an external migration vendor specifying approved fields and retention.
14. Establish protective defaults for newly appearing unclassified columns.
15. Define a "no new raw copies after cutoff" goal and monitoring method.

### 37.2. Backfill, CDC, and correctness

16. Write an SQL projection avoiding `SELECT *` for `course_completion`.
17. Write an SQL query counting eligible rows and distinct learners per tenant.
18. Define the snapshot/CDC boundary preventing lost in-flight transactions.
19. Explain why offset pagination drifts during concurrent writes.
20. Design idempotent upserts guarded by version/transaction order.
21. Write a duplicate Kafka event test verifying zero duplicate grades.
22. Write an out-of-order event test blocking stale overwrites.
23. Design a DLQ error payload omitting raw learner contacts.
24. Explain how lagging replication slots/WAL inflate storage copies.
25. Build a shadow-read comparison emitting strictly aggregated mismatches.
26. Design a dual-write partial-failure test (source succeeds, target fails).
27. Validate mappings from `legacy_user_id` to tenant-scoped IDs with zero cross-tenant leaks.
28. Test timestamp/score-scale normalization and `NULL` semantics.
29. Author a cutover gate separating integrity, privacy, authz, and rollback readiness.
30. Simulate a rollback involving target-only writes and deletions.

### 37.3. Security, CI, and storage

31. Construct an IAM matrix splitting source reader, target writer, validator, and cleanup roles.
32. Seed synthetic credentials and verify they stay absent from CI logs.
33. Design cloud object encryption/ACL policies for a `confidential` snapshot.
34. Test anonymous and wrong-role attempts to list/download staged files.
35. Distinguish current object keys from historical object versions.
36. Design cleanup for incomplete multipart uploads on job crashes.
37. Build a CI dry-run pipeline running purely synthetic fixtures.
38. Write a negative test injecting `guardianPhone` into a backfill DTO.
39. Simulate a DEBUG/ORM trace leaking a synthetic email and remediate the logger.
40. Design DLP scanner coverage that avoids equating 403s with zero findings.
41. Define low-cardinality telemetry labels across migration stage/classification.
42. Write PromQL `rate(created_total)` and explain its exact semantics.
43. Write PromQL alerts for overdue copies and scan failures.
44. Design a copy inventory schema with appropriate indexes.
45. Write a query listing orphan/missing-TTL candidates without auto-deleting.

### 37.4. Retention, deletion, legal, and incidents

46. Define a rollback window expiry rule and exception workflow.
47. Apply a scoped legal hold onto a synthetic academic record.
48. Build a disposition state machine separating `REQUESTED`/`ACK`/`VERIFIED`.
49. Write an anti-resurrection test following an old snapshot restore.
50. Simulate Kafka replay targeting a synthetically deleted learner.
51. Design version-aware object storage cleanup.
52. Explain why HTTP 202 and HTTP 404 never prove physical erasure.
53. Handle vendor backups offering solely annual attestations.
54. Author an offboarding checklist for migration identities and vendors.
55. Assess data localization implications when shifting regions.
56. Triage an incident exposing a gradebook CSV export publicly.
57. Draft an incident report distinguishing confirmed sightings from unknown copies.
58. Contrast legal preservation duties against AI training purposes.
59. Write a positive test confirming DR restores stay operational post-cleanup.
60. Author a migration exit memo detailing owners, copies, verified states, and residual risks.

### 37.5. Critical review scenarios

**Scenario A:** Input snapshot is encrypted, yet source access keys printed in CI logs. Define trust boundaries, containment, key rotation, impacted copies, and why encryption at rest alone fails.

**Scenario B:** Backfill counts hit 100% for Tenant A, yet several Tenant B `learner_ref` records cross-mapped. Propose integrity/authz checks avoiding raw PII dumps in reports, plus corrective migration steps.

**Scenario C:** A rollback snapshot passed expiry yet remains part of a DR PITR chain. Detail retention/dependency review, access restrictions, and reporting holds without sacrificing availability.

**Scenario D:** A cloud vendor reports temp data wiped via API while contract backup retention continues separately. Separate evidence scopes and contrast `VERIFIED_IN_SCOPE` against `BACKUP_EXPIRY_ASSURED`.

**Scenario E:** A learner deletion completes between T0 snapshot and T2 cutover, followed by Kafka replaying stale history. Design ledger/epoch fencing and anti-resurrection validation.

### 37.6. Evaluation criteria

Submissions pass when they include:

- Field/row minimization, exact tenant/subject eligibility, classification, and owners.
- End-to-end data flows covering temp copies and historical versions.
- Independent gates for integrity, privacy, authz, availability, and cleanup.
- Synthetic-first testing without routine prod dumps or PII/secrets in telemetry.
- Explicit TTL/rollback/hold/retention rules and per-target evidence states.
- Positive/negative coverage across CDC/retries, restores/deletions, cross-tenant isolation, and cloud ACLs.
- Honest `UNKNOWN`/`ATTESTED` disclosures instead of false physical-purge claims, preserving valid DR/recovery.

## 38. Mini-lab: verifiable migration with backfill, CDC, and cleanup

### 38.1. Objective

Design a sandbox migrating synthetic `course_completion` records from an old schema to a multi-tenant target, incorporating backfill, simulated CDC, rollback snapshots, staging objects, mock DLQs, metrics, and a disposition ledger. Demonstrate **record eligibility, tenant isolation, copy lifecycles, safe logging, and recoverability**—strictly forbidding real learner records, live secrets, or production vendor endpoints.

### 38.2. Synthetic inputs

```json
[
  {
    "tenantRef": "SYNTH-TENANT-A",
    "learnerRef": "SYNTH-LEARNER-A1",
    "courseRef": "SYNTH-COURSE-101",
    "completionState": "FINAL",
    "email": "learner.a1@example.test",
    "score": 89,
    "updatedAt": "2026-11-30T02:00:00Z",
    "dispositionState": "ACTIVE"
  },
  {
    "tenantRef": "SYNTH-TENANT-B",
    "learnerRef": "SYNTH-LEARNER-B1",
    "courseRef": "SYNTH-COURSE-101",
    "completionState": "IN_PROGRESS",
    "email": "learner.b1@example.test",
    "score": null,
    "updatedAt": "2026-11-30T02:01:00Z",
    "dispositionState": "ACTIVE"
  }
]
```

Seed additional synthetic rows for deleted subjects, held records, late deltas, and broken mappings. Use `.test` domains and synthetic IDs—never mirror unique real-world individual attributes.

### 38.3. Contract

```yaml
mini_lab_migration:
  migration_ref: MIG-LAB-SYNTH-017
  source_ref: COMPLETION-SOURCE-v3
  target_ref: COMPLETION-TARGET-v4
  source_mode: SYNTHETIC_ONLY
  approved_tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  approved_fields:
    - tenantRef
    - learnerRef
    - courseRef
    - completionState
    - updatedAt
  forbidden_fields:
    - email
    - score
    - rawSupportNote
    - resetToken
  expected_copy_types:
    - INITIAL_SNAPSHOT
    - TEMP_STAGING_TABLE
    - CDC_TEST_TOPIC
    - VALIDATION_ARTIFACT
    - ROLLBACK_SNAPSHOT
  privacy_control_ref: SYNTH-FIELD-ALLOWLIST-v2
  rollback_rule_ref: SYNTH-APPROVED-ROLLBACK-WINDOW
  disposition_rule_ref: SYNTH-PER-COPY-VERIFICATION
```

Sample YAML, not an executable config. Track approvals/expiry and evidence inside the lab simulator without hitting live cloud APIs.

### 38.4. Workflow

```mermaid
flowchart TD
    S[("Synthetic source")]
    CAT["Policy, owners, inventory"]
    SNAP["Simulated snapshot and version"]
    TRANS["Field projection and tenant mapping"]
    T[("Synthetic target")]
    CDC["Simulated CDC/retry"]
    VAL["Safe integrity/privacy checks"]
    CUT{"Cutover gate passed?"}
    HOLD["Hold/repair in restricted lab"]
    TEMP["Stop temp producers and revoke lab access"]
    DISP["Simulated scoped disposition"]
    VER["Verify postconditions and no resurrection"]
    EVI[("Safe evidence report")]
    S --> CAT --> SNAP --> TRANS --> T
    S --> CDC --> T
    T --> VAL --> CUT
    CUT -->|"No"| HOLD --> TRANS
    CUT -->|"Yes"| TEMP --> DISP --> VER --> EVI
```

Practice every step on test datasets—never execute live storage deletions just to prove lifecycle knowledge.

### 38.5. Step-by-step

1. Provision separate synthetic source/target schemas.
2. Register `migrationRef`, copy types, owners, and retention/rollback rules.
3. Generate an initial snapshot manifest capturing simulated size/version.
4. Execute field projection keeping strictly the 5 approved columns.
5. Intentionally inject `email` and verify the CI gate rejects it.
6. Create overlapping `learnerRef` suffixes across Tenant A/B to verify isolation.
7. Run an idempotent backfill emitting opaque checkpoint refs.
8. Inject delayed/out-of-order CDC updates and verify source-version guards.
9. Inject duplicate CDC events ensuring zero duplicate target rows.
10. Simulate DLQ failures verifying only safe `errorCode`/`batchRef` log lines emit.
11. Compare eligible source counts against target counts per tenant.
12. Verify domain invariants (`FINAL`/`IN_PROGRESS`) and FK links.
13. Seed a synthetic deleted subject with an authoritative deletion epoch.
14. Simulate a T0 rollback restore followed by stale event replay.
15. Confirm the deleted subject stays absent across target API/cache simulators.
16. Simulate cutover under accurate privileges and zero critical diffs.
17. Create temp object versions v1/v2 and inventory both.
18. Simulate a scan outage confirming dashboards switch to `STALE`/`UNKNOWN`.
19. While the rollback window stays open, verify delete requests hit `HOLD`.
20. After rollback expiry and zero holds, invoke scoped disposition.
21. Verify exact object versions/DB copies cleanly inside the sandbox.
22. Simulate a vendor HTTP 202 ACK ensuring status stops short of `VERIFIED`.
23. Revoke fake service accounts and verify staging reads fail.
24. Record safe metadata-only audits omitting raw `learnerEmail`.
25. Compile final outcomes listing verified, pending, unknown, and owners.

### 38.6. Example test report

```yaml
mini_lab_result:
  migration_ref: MIG-LAB-SYNTH-017
  source_data: SYNTHETIC_ONLY
  stage: DECOMMISSION_REVIEW
  checks:
    field_allowlist: PASS
    tenant_isolation: PASS
    idempotent_cdc: PASS
    source_target_invariants: PASS_IN_TESTED_SCOPE
    no_pii_in_shared_logs: PASS_IN_TESTED_SCOPE
    deleted_subject_after_restore: PASS_IN_TESTED_SCOPE
    inventory_scan_failure_reporting: PASS
    version_aware_disposition: PASS_IN_TESTED_SCOPE
    service_identity_revocation: PASS
    vendor_backup_evidence: UNKNOWN
  completed_copy_disposition_refs:
    - COPY-SYNTH-001
    - COPY-SYNTH-002
  pending_review_refs:
    - VENDOR-BACKUP-ASSURANCE-SYNTH
  overall_result: PARTIAL_WITH_DOCUMENTED_UNCERTAINTY
```

`PARTIAL_WITH_DOCUMENTED_UNCERTAINTY` is expected in-lab when mock vendor backups are unobserved. Never promote lab `PASS` to production assurance without live runtime/contract/DR evidence.

### 38.7. Fault injection

Inject scanner 403s, missing TTLs, leaked SQL bind canaries, duplicate events, cross-tenant mis-mappings, reordered CDC, unauthorized regions, expired exceptions, and restored deleted subjects. Every fault must trigger its **specific policy gate**, never generic "job failed".

### 38.8. Assessment

Strong solutions clarify **which copies are permitted, for how long, who may read them, which columns drop upfront, what gates cutover, and what proof closes cleanup**—honestly noting unknowns, preserving valid DR, and avoiding new sensitive copies in telemetry.

## 39. Implementation checklist for Temporary migration copies

### A. Before creating copies

- [ ] Migration specifies purpose, scope, decision owner, service owner, and approvals.
- [ ] Source/target versions, tenants, subject categories, and legal/contract bounds documented.
- [ ] Field-level data dictionary/classification exists, not merely table tags.
- [ ] Full-copy necessity challenged; minimal fields/rows/time ranges chosen.
- [ ] Explicit schema/field contracts deny unknown sensitive fields.
- [ ] Threat model covers source/staging/target/recipients/cross-border flows.
- [ ] Rollback/DR policies and window limits defined clearly.
- [ ] Retention/expiry triggers, hold handling, and cleanup owners assigned per copy.
- [ ] Inventory/lineage plan tracks snapshots, versions, logs, CDC, CI, AI/vendors.
- [ ] `UNKNOWN`/`UNOBSERVED` scopes flagged with coverage closure plans.

### B. Security controls

- [ ] IAM splits source reads, target writes, validation, and cleanup privileges.
- [ ] Service identities/temp keys carry scope/time bounds and auditing.
- [ ] Secrets/keys/signed URLs absent from code, CLI history, logs, and CI.
- [ ] Sources, targets, staging, and artifacts apply fitting encryption/transport security.
- [ ] KMS/key lifecycles avoid breaking active recovery paths prematurely.
- [ ] DB/staging network perimeters and vendor endpoints verified.
- [ ] Object bucket IAM/ACLs block public exposure of sensitive payloads.
- [ ] Download links, file shares, and cross-region replication reviewed.
- [ ] Role/tenant/purpose checks enforced at source/target/APIs, not frontend only.
- [ ] Wrong-role/anonymous/cross-tenant tests run using synthetic fixtures.

### C. Data movement and integrity

- [ ] Snapshot consistency boundaries and CDC replay order specified.
- [ ] Backfills use stable cursors/IDs and field projections.
- [ ] Retention/deletion eligibility evaluated per authoritative policies.
- [ ] Old IDs/new IDs/foreign keys map accurately per tenant.
- [ ] Idempotent retries and checkpoints handle transient failures safely.
- [ ] CDC keys/headers/payloads and DLQs omit unapproved fields/secrets.
- [ ] Dual-writes define authoritative sources, conflict rules, and compensation.
- [ ] Shadow reads emit no raw row diffs in logs.
- [ ] Reconciliation verifies counts, invariants, authz, privacy, and temporal accuracy.
- [ ] Mismatches store strictly safe refs/aggregates; protected diagnostics enforce TTLs.

### D. Logs, monitoring, and copies

- [ ] CI/tests default to synthetic fixtures rather than full prod clones.
- [ ] Loggers/ORMs/HTTP/APM avoid raw PII/secret serialization by default.
- [ ] Metric labels omit per-user IDs, emails, and file paths.
- [ ] Inventory distinguishes physical versions, logical datasets, and external recipients.
- [ ] Object storage/CI/tmp/volumes/DLQs/query caches discovered within scope.
- [ ] Scanner health/freshness tracked with `UNKNOWN` states on permission loss.
- [ ] Metrics separate created, active, overdue, and verified copies cleanly.
- [ ] Alerts catch unapproved destinations, missing TTLs, and post-cutover copy creation.
- [ ] Logical vs physical bytes stay distinct; compression is never mistaken for deletion.
- [ ] Vendor backup assurances and unobserved surfaces carry assigned owners.

### E. Cutover and rollback

- [ ] Go/no-go gates combine integrity, authz, privacy, DR readiness, and sign-offs.
- [ ] Cutover epochs, authoritative write paths, and CDC offsets locked.
- [ ] Legacy source permissions restricted to block out-of-purpose reuse.
- [ ] Rollback snapshots retained strictly inside approved windows/holds.
- [ ] Rollback drills test subject deletions/retention and tenant isolation.
- [ ] Stale caches/search/materialized views invalidated/rebuilt per policy.
- [ ] Cutover never prematurely marks all copies deleted.
- [ ] Window extensions require documented exceptions, expiry, and owners.
- [ ] Temp-copy producers halted prior to cleanup execution.
- [ ] Positive checks prove valid backups/restores, grades, and authz keep functioning.

### F. Cleanup, verification, and legal

- [ ] Disposition plan covers staging DBs, object versions, backups, CDC, CI, and vendor copies.
- [ ] Statuses separate `DISPOSITION_REQUESTED`, `ACKNOWLEDGED`, `VERIFIED`, `ASSURED`, and `UNKNOWN`.
- [ ] Cleanup executors bind exact `copyRef`/version/scope with authorization/idempotency.
- [ ] Legal holds/DR links checked prior to destructive steps.
- [ ] Never accept HTTP 202 or wrong-role 404 as physical purge proof.
- [ ] Verify actual target postconditions and document backup/version bounds.
- [ ] Restore/replay reconciliation blocks resurrecting deleted/expired records.
- [ ] Temp IAM keys, network trusts, signed URLs, and legacy access revoked.
- [ ] Vendor offboarding captures return/deletion evidence/contract obligations.
- [ ] Unverified offline/third-party copies preserve honest unknown/assurance states.

### G. Governance and handoff

- [ ] Owners/approvers and escalation exist for orphaned, overdue, or unclassified copies.
- [ ] CI/schema gates catch field/category/purpose shifts.
- [ ] Exceptions remain time-bound without granting unbounded privileges.
- [ ] Authoritative ledgers enforce data subject rights/retention across migration.
- [ ] Runbooks cover public dumps, cross-tenant bugs, vendor leaks, and key exposure.
- [ ] Evidence ledgers store no unnecessary raw PII.
- [ ] Test matrices balance positive/negative cases with scoped evidence.
- [ ] Dashboards surface scan coverage, last observation, owners, and open gaps.
- [ ] Close migrations only after authorized disposition/hold/unknown reviews.
- [ ] Final handoffs document **sources, copies, versions, purposes, rollback status, ownership, verification, and residual risks**.

## 40. Summary and practical rollout sequence

### 40.1. Phase 1 — Design before migration

Classify sources, verify purposes, map data categories, define field/row limits, tenant boundaries, source/target/recipient roles, and security baselines. Build copy inventories/ownership upfront rather than hunting stray files at cleanup time.

### 40.2. Phase 2 — Curb data replication

Favor in-place/schema-first transitions, approved field projections, source-side transformations, and synthetic tests. Authorize full snapshots, staging clones, or vendor exports strictly when justified with owners and time-bound controls.

### 40.3. Phase 3 — Execute controlled migration

Enforce scoped IAM, encryption, metadata, idempotency/consistency, CDC ordering, tenant authz, safe logs, and policy gates. Track versions/lags/bytes while prioritizing data categories, reachability, and retention over storage savings alone.

### 40.4. Phase 4 — Reconcile business accuracy and privacy

Verify eligible counts, FK/domain invariants, updates/deletes, cross-tenant blocks, unknown fields, secret hygiene, log/CI artifacts, and vendor egress. Passing checksums never replaces security/privacy reviews.

### 40.5. Phase 5 — Bounded cutover and rollback

Cut over strictly when go/no-go authorities and recovery checks pass; lock down legacy sources, keep rollback snapshots bounded by purpose/time/holds, and rehearse restores with anti-resurrection. Never equate cutover with completed cleanup.

### 40.6. Phase 6 — Halt producers and settle every temporary copy

Post-rollback window, halt temp copy generation, revoke migration identities, settle staging/exports/crosswalks/CI/DLQs/versions per policy, and gather per-target evidence. Keep honest statuses and owners for unobservable backups/vendors.

### 40.7. Claims you must never overstate

Never promise physical erasure of every byte merely because a listing emptied; never claim staging is "anonymous" solely for stripping names/emails; never infer vendor backups purged from an HTTP ACK; never interpret scanner outages as clean storage. Assurance depends on storage semantics, identities, coverage, obligations, and risk reviews.

### 40.8. Key takeaway

**A temporary migration copy is a data asset with its own lifecycle, never a self-erasing scratch file.** Creating copies requires **valid purpose, minimal data, explicit owner/label/recipient, enforced IAM and retention, full lineage/monitoring, sound rollback/DR boundaries, and scoped post-deletion proof**.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the end-to-end discipline is **inventory and classify sources → bound fields/rows/tenants/windows → register every snapshot/CDC/staging/export/backup copy → transfer across approved trust boundaries → test integrity/authz/privacy/utility → bounded cutover and rollback window → halt copy producers → execute target retention/holds/deletions → verify and report residual unknowns**.

Three core rules:

1. **Migration is never an excuse to copy unneeded data.** Full clones, raw error dumps, and stable hashes all widen exposure without legitimate purpose.
2. **Right bytes do not ensure right access or right lifecycle.** CDC, backfills, and cutovers must enforce tenancy, purposes, classifications, retention, and anti-resurrection.
3. **Cleanup requires evidence, not merely job exit codes.** Disposition requested, acknowledged, verified, backup assured, and unknown are distinct states—protect valid DR and legal holds rather than deleting blindly.

**Indicative references:** PostgreSQL backup/MVCC/logical replication/WAL documentation, Kafka/CDC/connector and DLQ semantics, Spring Boot/Spring Security/Micrometer, cloud object versioning/lifecycle/IAM/KMS and vendor migration docs, OWASP Data Protection/Logging/Authorization guidance, NIST Privacy Framework, and lifecycle classification/minimization/retention/deletion/incident practices. All SQL, Java, YAML, JSON, PromQL, Mermaid, sample thresholds, IDs, and case studies herein are **purely educational**—neither vetted production configs nor universal legal rules or compliance certifications. Before real deployment, verify specific tool versions, grants, contracts, data classes, business accuracy, recovery plans, and live evidence.
