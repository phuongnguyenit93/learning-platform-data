# Delete legacy source — Safely Deleting Legacy Data Sources After Migration and Cutover

## 1. What is deleting a legacy source, and why is it not just a DELETE command?

**Deleting a legacy source** is the governance and engineering phase for **retiring from use, isolating, handling per retention rules, and verifying the removal of old data sources** after data and capabilities have migrated to an approved target architecture. The goal is not "delete as fast as possible", but rather **avoiding keeping unneeded copies**, eliminating unauthorized access paths, preventing resurrection of deleted data, and avoiding breaking legal, audit, or recovery obligations.

Within module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, this task synthesizes **data inventory, classification, processing purpose, label propagation, masking, access minimization, retention, deletion, backups, logs, test data, and data-copy lifecycles**. A functionally successful migration can still fail data protection if an old database stays permissive, old dashboards still read raw PII, or QA clones sourced from legacy live forever.

~~~text
Legacy system ── migration ──> New system of record
      │                          │
      ├─ backups                  ├─ authorized services
      ├─ CDC / streams             ├─ approved replicas/backups
      ├─ BI extracts               └─ deletion/retention controls
      ├─ test/staging clones
      ├─ vendor exports
      └─ debug logs / caches

Delete legacy source?
  Not before: data correctness + dependency cutoff + hold/retention review
  Not equal: "stop writing" or "remove from application config"
  Requires: scoped plan + evidence + approved disposal + verification
~~~

### 1.1. Learning objectives

After this lesson, learners can:

1. Distinguish **read-only freeze**, **cutover**, **decommission**, **logical delete**, **physical deletion**, **crypto-erasure**, **archive**, and **retention hold**.
2. Inventory legacy sources, dependencies, data categories, tenants, and copies.
3. Design **deletion readiness gates** anchored in migration verification and business ownership.
4. Identify the authoritative source of truth post-cutover and handle CDC/dual-writes and replays.
5. Build a legacy source disposition plan aligned with classification, purpose, legal/records retention, and recovery needs.
6. Distinguish deleting one dataset, one tenant, one subject, and an entire legacy platform.
7. Establish batch approval and execution workflows with safeguards and evidence.
8. Verify deletion across DB/object storage/cloud/SaaS per each provider's semantics.
9. Govern backups, point-in-time restores, immutable archives, downstream vendors, and unverified copies.
10. Prevent data resurrection across restores, rollbacks, and legacy import pipelines.
11. Measure decommission progress via scoped and coverage-aware metrics.
12. Design tests, incident/runbooks, and a multi-tenant migration case study.

### 1.2. Four core decision questions

Before deleting anything, answer:

- **What is being deleted?** Which source resource/dataset/version/tenant/field/subject, and in which environment?
- **Why may it be deleted?** Has the purpose ended? Has target replaced it? Is retention eligible? Are any holds or exceptions active?
- **Can it be deleted now?** Have data completeness/quality, downstream dependencies, cutover, and recovery plans been verified?
- **How do we know it is deleted?** Which conclusions do provider receipts, application checks, versions/replicas, retries, and copy registries actually support?

### 1.3. Deleting less data does not mean deleting inaccurately

If a legacy database retains 1% of records under a valid hold, **do not report everything deleted**. Deleting an entire dataset that destroys mandatory audit evidence or breaks recovery is wrong. Conversely, leaving the entire legacy database open to all support staff "just in case" can breach minimization and purpose limitation even without an incident.

## 2. Distinguishing legacy source states

A source may stop serving traffic while still holding all of its data. Separate operational status, access privileges, retention, and deletion assurance.

| State | Meaning | Data still present? | What must not be inferred |
|---|---|---|---|
| `ACTIVE_WRITABLE` | Legacy accepts writes and/or reads | Yes | Cannot be deleted directly |
| `READ_ONLY_FROZEN` | No new writes within scope | Yes | Does not mean cutover is complete |
| `CUTOVER_COMPLETED` | Primary traffic shifted to target | Possibly | Does not mean old consumers stopped |
| `RESTRICTED_FOR_VALIDATION` | Access restricted for reconciliation | Yes | Not a deleted state |
| `RETAINED_WITH_REASON` | Must remain per policy/hold/DR | Yes | Must not report removed |
| `DECOMMISSION_APPROVED` | Eligible to start procedure | Yes | Approval is not execution |
| `DELETION_REQUESTED` | Disposal job/command issued | Possibly | Not completed |
| `PROVIDER_ACKNOWLEDGED` | Provider accepted/is processing request | Possibly | Not every physical copy is gone |
| `LOGICALLY_UNAVAILABLE_VERIFIED` | No longer served via tested paths | Versions may remain | Not physical purge |
| `COPIES_RECONCILIATION_PENDING` | Backups/vendors/versions still in scope | Possibly | Do not claim zero copies |
| `VERIFIED_DISPOSED_FOR_SCOPE` | Evidence verified for target/scope | Per contract | Does not prove universe-wide erasure |
| `UNKNOWN` | Missing evidence/sensors | Unclear | Never treat as deleted |

### 2.1. Decommission differs from destruction

Decommissioning can include shutting down endpoints, revoking IAM, releasing compute, stopping billing, or transitioning to a restricted archive. Destruction or disposal is a separate operation per medium/provider/retention. A stopped DB instance may still carry storage volumes and snapshots.

### 2.2. Logical deletion differs from physical removal

A soft-deleted row, an object with a delete marker, or a SaaS record in a recycle bin can still persist. Provider purge timelines, backup immutability, and restorability vary by technology. Define the exact **verified scope**: application visibility, object versions, backups, or cryptographic keys.

### 2.3. Proper deletion is not always total deletion

A shared database holding tenants A and B may require retaining B per contract after A completes migration. You may need to delete or move an approved schema, partition, or row subset rather than dropping the entire cluster.

### 2.4. Retention exceptions do not waive controls

A legacy source retained under a legal hold or records obligation still requires **least privilege, auditing, encryption, a review date, and access isolation**. An "archive" label never permits secondary analytics/AI or QA usage outside its purpose.

## 3. Boundary between migration success and deletion readiness

### 3.1. Migration success has multiple layers

A new application accepting logins and returning HTTP 200 does not prove all records, constraints, business rules, downstream integrations, and purpose-restricted data transferred accurately.

| Verification layer | Question |
|---|---|
| Structural | Are schemas, fields, types, constraints, and indexes accurate? |
| Completeness | Is required data complete relative to the defined source population? |
| Accuracy | Are values and relationships equivalent within the migrated scope? |
| Authorization | Are roles, tenants, and row/field permissions enforced properly? |
| Semantics | Are timezones, locales, nulls, soft-deletes, and state transitions accurate? |
| Retention | Are ages, holds, and deletion policies mapped? |
| Integrations | Are search, BI, events, vendor connectors, and exports working? |
| Operations | Are backups, restores, observability, incident response, and SLOs met? |
| Security/privacy | Are masking, minimization, logs, and recipient rules enforced? |
| Audit/evidence | Are migration decisions, versions, and exceptions traceable? |

### 3.2. Deletion readiness is stricter than "running smoothly"

A migration may be ready for **cutover** while not yet ready to **delete the legacy source**—for instance, awaiting a financial reconciliation period, unmigrated legacy reports, or valid snapshot holds. Enforce an independent gate for deletion.

### 3.3. A typical decision

~~~text
Target serves application traffic: YES
Target contains all approved migrated tenant records: VERIFIED
Critical downstream consumers cut over: VERIFIED
Legacy writers/CDC replay disabled safely: VERIFIED
Source still needed for disputed financial records: YES (hold)
Decision: RESTRICT legacy source; retain scoped records/backup under hold.
Do not claim full legacy deletion.
~~~

### 3.4. Uncertainty requires an owner

If a downstream report stays unverified or a vendor has not confirmed where it reads data from, mark `BLOCKED_PENDING_EVIDENCE`. Never assume "nobody uses it anymore" because service monitoring looked quiet for a few hours.

## 4. Data inventory before deleting a legacy source

### 4.1. Do not list only tables

Inventories must cover datasets, partitions, schemas, file shares, blob/object stores, caches, queues, snapshots, log stores, search indexes, BI extracts, local datasets, integration exports, and vendor copies tracing lineage from the legacy source.

### 4.2. Minimum metadata for a data asset

| Field | Purpose |
|---|---|
| `legacy_asset_ref` | Stable identifier of the old asset |
| `source_system_ref` | Legacy system/account/region |
| `target_asset_ref` | Mapping to target |
| `tenant_scope_ref` | Tenants present |
| `classification` | Effective sensitivity level |
| `data_categories` | Identity, contact, transactions, credentials |
| `purpose_ref` | Original and current purposes |
| `retention_policy_ref` | Retention/deletion rules |
| `legal_hold_ref` | Hold status if applicable |
| `owner_ref` | Accountable data/system owner |
| `downstream_consumers` | Apps/jobs/vendors/BI reading currently or historically |
| `copy_locations` | Where versions/backups/derivatives reside |
| `migration_manifest_ref` | Cohort and schema mapping |
| `verification_state` | Transfer quality evidence |
| `disposition_state` | Final disposition status |
| `last_reconciled_at` | Inventory freshness |
| `evidence_ref` | Protected metadata evidence |

### 4.3. Example inventory record

~~~yaml
legacy_asset:
  legacy_asset_ref: legacy/customer-profiles-v1
  source_system_ref: onprem-crm-db
  target_asset_ref: managed-crm/customer-profiles-v2
  tenant_scope_ref: TENANT-TEST-A
  classification: confidential
  data_categories:
    - customer_identity
    - personal_contact
    - support_preferences
  purpose_ref: customer-support-operations
  owner_ref: customer-data-owner
  retention_policy_ref: customer-profile-retention-v3
  legal_hold_ref: not_present_after_scoped_review
  migration_manifest_ref: protected/migration-manifests/42
  consumers:
    - support-service
    - approved-contact-sync
    - legacy-bi-batch
  copy_locations:
    - legacy-db-primary
    - legacy-db-read-replica
    - legacy-backup-chain
  verified_target_state: pending_final_reconciliation
  disposition_state: not_approved
  evidence_ref: protected/evidence/legacy-customer-profile
~~~

IDs in the example contain no real PII. `legal_hold_ref: not_present_after_scoped_review` reflects an **authorized review step**, never a default assumption when no hold is spotted.

### 4.4. Data lineage does not stop at target

A legacy customer table might have exported CSVs to a vendor last year, fed a standalone search index, or seeded a static QA copy. Deleting the source does not erase those copies. Build a **copy graph** and determine which targets fall within disposal scope vs retain valid purposes/retention.

## 5. Classification and policy propagation in migration

### 5.1. Old data may be unclassified or misclassified

Legacy datasets often harbor free text, attachments, extra columns, or "misc_blob" fields holding PII/secrets outside the primary schema. Judging solely from a `legacy_users` table name risks missing credentials and identifiers. Before decommissioning, check classification within authorized content/provenance bounds and restrict evidence sharing.

### 5.2. Never downgrade because target is masked

When data undergoes tokenization, pseudonymization, or coarse aggregation, re-evaluate sensitivity and linkability. Target may not require raw PII; raw source still carries higher risk, yet masked target views do not automatically make all derivatives anonymous.

### 5.3. Verifying label/retention mappings

| Source | Target | What must be verified |
|---|---|---|
| `Confidential` contact | Masked support view | Raw source does not leak via an alternate API |
| `Restricted` identity | Token vault | Mapping and token reversal permissions |
| Old retention date | Target lifecycle metadata | Do not reset retention arbitrarily |
| Legal hold marker | New records/hold registry | Not dropped during migration |
| Deleted subject tombstone | Target deletion ledger | No row resurrection from snapshots |
| Tenant label | Target row-level scope | No cross-tenant leaks |
| Raw payment history | Approved aggregate | Do not retain raw "because a report wants it" |
| Vendor-provided private field | New integrations | Explicit purpose/recipient contract |

### 5.4. Data classification changes mid-migration

During long migrations, sensitivity labels may escalate while source stays active. Track policy versions and watermarks; re-evaluate previously copied records. Never delete source while target holds an outdated label only to discover it during a production breach.

### 5.5. How to handle unknown labels

Unclassified assets are not Public. Quarantine them in a restricted inventory until reviewed. This can block deletion readiness if a retention obligation remains undetermined.

## 6. Processing purpose, lawful retention, and data minimization

### 6.1. Why legacy sources cannot stay indefinitely "just in case"

Post-cutover, the legacy system no longer serves its old purpose; keeping all raw data "for permanent rollback" invites purpose creep and expands the attack surface. Establish an approved rollback horizon, enforce per-category retention/hard-delete/hold decisions, and review any new purpose before using source for analytics/AI.

### 6.2. Not every field must migrate

If target no longer needs an old CRM field storing full government IDs, organizations can decide **not to migrate that field**, or handle it at source per obligations. Separate:
- **Required migration set**: data needed for the approved target purpose.
- **Legally retained set**: data retained per records/hold rules even if unused by the product.
- **Disposition-eligible set**: data unneeded after policy review.
- **Unknown/unclassified set**: lacking evidence; requires review.

### 6.3. Copying does not reset retention clocks

A record collected in 2020 does not gain extra retention years merely by copying to target in 2026. Retention calculations rest on policy, purpose, and legal basis, not `migrated_at`. Test for migration resetting `created_at` and causing over-retention.

### 6.4. Purposes differ across copies

| Copy | Purpose | Handling rule |
|---|---|---|
| Legacy primary DB | Legacy operational source | Retire post-cutover once gates pass |
| New primary DB | Approved operations | Retain required fields per policy |
| Legacy backup | Recovery/hold | Short-term restricted retention as approved |
| QA clone | Regression testing | Synthetic-first, TTL/approval |
| BI export | Reporting | Approved aggregates only, with expiry |
| Vendor copy | Contract delivery/support | Confirmation per agreement |
| Migration evidence | Audit/integrity | Metadata minimization and retention |
| Incident forensic copy | Investigation/hold | Restricted scope and legal review |

### 6.5. Never blindly "delete all" under a legal hold

Legal holds/records obligations may require preserving subsets, records, or immutable backups. You do not need to leave an entire raw production DB open to broad admin access if an approved archival design exists, yet altering preservation form requires proper authority and preserving required integrity.

## 7. Dependency discovery: who still reads or writes to legacy?

### 7.1. Commonly overlooked dependencies

- Month-end/quarter-end batch jobs.
- Read-only finance/BI dashboards.
- Embedded SQL in cron/scripts.
- CDC connectors/queue bridges.
- ETL/ELT pipelines and data science notebooks.
- External vendor webhooks/FTP exports.
- Legacy API routes or internal service fallbacks.
- Backup/restore automation.
- Authentication/user lookup caches.
- Report generators, billing, and reconciliation flows.
- Search indexers and offline sync clients.
- QA pipelines still pulling fixtures from source.
- Incident investigation or legal discovery paths.

### 7.2. Low traffic does not prove zero dependencies

A quarterly job will not appear in 7 days of monitoring. Combine owner interviews, approved code/config inventories, scheduled-job manifests, and access logs over an adequate window; never rely solely on a dashboard saying "0 queries yesterday".

### 7.3. Dependency classification

| State | Meaning |
|---|---|
| `MIGRATED_AND_VERIFIED` | Consumer reads target, backed by tests |
| `DECOMMISSIONED_APPROVED` | Consumer no longer needed |
| `RETAINED_WITH_REASON` | Legacy path remains valid within scope |
| `MIGRATION_PENDING` | Must move before deletion |
| `UNKNOWN_OWNER` | Unassigned owner |
| `UNOBSERVABLE` | Insufficient logs/permissions to verify |
| `LEGACY_WRITE_ACTIVE` | Still writing to source |
| `INVALID_UNAUTHORIZED_USE` | Consumer must be restricted and remediated |

### 7.4. Evidence for "zero remaining consumers"

No single proof exists: reconcile service topology, IAM grants, DB query activity, job schedules, vendor integrations, network routes, and owner signoffs. Post-cutover, you may **narrow permissions** and watch for errors from old consumers over an approved interval, without abruptly breaking critical workflows lacking a plan.

### 7.5. Do not log full PII-laden SQL just to hunt consumers

Investigate dependencies using query fingerprints, connection/service identities, database names, application names, and bounded timestamps. Avoid turning on raw bind-parameter/request-body logging into a SIEM merely to spot lingering legacy scripts.

## 8. Cutover, dual-writes, and CDC: blocking data resurrection paths

### 8.1. Cutover shifts the source of truth

Once target becomes authoritative, explicitly decide:
- Who may write to target.
- Whether legacy stays readable during validation.
- Until when dual-write paths remain active.
- How old->new and new->old CDC flows terminate.
- Whether write conflicts or in-flight events remain.
- Whether consumers switched endpoints/configs/credentials.
- How long rollback policy allows returning to legacy.

### 8.2. Controlling write freeze and watermarks

~~~mermaid
sequenceDiagram
  participant W as Writers
  participant L as Legacy source
  participant C as CDC/ETL
  participant N as New target
  participant V as Validation
  W->>L: Old writes (pre-cutover)
  L-->>C: Change events
  C->>N: Replicate to checkpoint
  Note over L,N: Agree cutover watermark
  W->>N: New writes after cutover
  V->>L: Read-only scoped validation
  V->>N: Compare scoped state
  C-->>V: In-flight events drained/closed
  V-->>W: Cutover verified under policy
~~~

This is a **logical model**, not an immediately executable sequence: freezing/draining/replicating depends on database engine, transaction semantics, and migration tooling. Never disable CDC before confirming checkpoints or active writers stopped.

### 8.3. Dual-writes can fail asymmetrically

If an app writes to target successfully while legacy fails—or vice versa—data diverges. Define source of truth, reconciliation, retries/idempotency, and orphan updates. Never authorize legacy deletion based on a single equal-row-count check.

### 8.4. Replays from legacy sources can resurrect deleted records

CDC logs, retained Kafka events, dead-letter queues, and snapshot restores can re-inject deleted subjects into target. Implement **deletion tombstones/ledgers, monotonic versioning, event watermarks, and restore gates**. Deleting a legacy source requires stopping/revoking re-import paths alongside dropping tables.

### 8.5. Backout windows are time-bounded

Rollback works only while source remains intact/synced or an approved restore point exists. Once irreversible deletion occurs, backout needs an alternate reviewed recovery method. The "go/no-go for irreversible disposal" decision is entirely separate from "go/no-go for production cutover".

## 9. Verification gates: proving target is right before disposal

### 9.1. Never use one simple count as sole proof

Equal `COUNT(*)` values do not prove keys and values match; missing 100 rows alongside 100 extra rows gives the same count. Full dataset hashes can fail over inconsequential order/encoding/timestamp differences, or hashing PII directly leaks linkable identifiers into logs. Use **typed comparisons, stable row identities, key coverage, invariants, and protected exception logs**.

### 9.2. Verification gate matrix

| Gate | Evidence | On failure |
|---|---|---|
| Scope approved | Source/tenant/category list accurate | Do not delete |
| Inventory complete | Known assets/copies and unknowns reviewed | Reconcile |
| Data transfer complete | Batch/CDC checkpoints, manifests | Drain/retry |
| Key coverage | Expected source keys mapped to target | Investigate |
| Value correctness | Approved field comparisons via samples/full checks | Fix mapping |
| Constraints | FKs, uniqueness, nullability, enums | Fix migration |
| Business workflows | Support, billing, analytics, auth | Migrate consumer |
| Security/privacy | Labels, RLS, masking, retention | Fix policy enforcement |
| Operational readiness | Backups/restore, monitoring, SLOs | Delay disposal |
| Rollback disposition | Approved end of backout window | Hold until ready |
| Legal/records review | Holds, deletion eligibility, archived subsets | Retain appropriately |
| Downstream dependencies | All critical consumers moved/retired | Delay |
| Owners/signoffs | Business, data, security, operations | Approval required |
| Evidence quality | Versioned scoped report and protected artifacts | Re-run |

### 9.3. Properties of a sound gate

- **Re-executable** over the same release/manifest.
- Has a **denominator**: how many records/assets/tenants need checking.
- Has **failure thresholds** grounded in data class, never picked arbitrarily.
- Has an **owner** handling exceptions and approvals.
- Attaches an **observation cutoff** for timestamp clarity.
- Avoids spawning extra raw data copies just to compare if checks can run inside a protected boundary.

### 9.4. Example reconciliation plan

~~~text
Source population:
  dataset=legacy_orders
  tenant=A
  watermark=W42
  source schema version=v4
Target population:
  dataset=new_orders
  tenant=A
  target schema version=v2
Checks:
  required keys present and unique
  foreign-key relationships valid
  status distributions compatible
  amount totals per bounded date bucket reconcile
  deleted subject tombstones honored
  current authorization excludes tenant B
  batch/CDC checkpoint reaches W42
Decision:
  READY_FOR_POLICY_REVIEW only when required gates pass
~~~

### 9.5. Never equate deletion gates with legal "right to erasure"

A legacy system may be ready for decommissioning while certain records stay under contract/hold, or an individual DSAR may require erasure across target and backups per policy. Maintain separate workflows and recipients rather than treating system disposal as a substitute for individual data subject rights.

## 10. Defining deletion scope: platform, dataset, tenant, field, or subject?

### 10.1. Deletion decisions always carry a grain

| Grain | Example | Mandatory checks |
|---|---|---|
| Whole legacy platform | CRM v1 fully replaced | All tenants, integrations, holds, DR |
| One database/schema | Schema `legacy_support` | Shared tables/functions/permissions |
| One dataset/collection | Archived customer contacts | Downstream joins/search/indexes |
| One tenant | Tenant A finished migrating | Zero impact on tenant B/shared backups |
| One data category | Legacy government ID field | Applications/retention/indices |
| One subject | Approved user deletion | All identifiable copies in defined scope |
| One partition/cohort | Records before cutoff | Date semantics, holds, FK dependencies |
| One copy/version | Export object V3, snapshot S42 | Other versions, replicas, link recipients |
| One external recipient | SaaS contact profiles at vendor X | Contracts, subprocessors, receipt scope |

Never report "legacy source deleted" if you deleted one table while database instances/volumes retain other data. Equally, never drop a shared database when authorized scope covers tenant A only.

### 10.2. Multi-tenant data usually cannot be deleted via DROP

An `orders` table may hold multiple tenants whose legacy IDs collide. Deleting only cohort A requires:
- Verified tenant identities from trusted sources.
- Tenant-scoped join keys.
- Reviewed foreign keys/cascade side effects.
- Tenant-approved batch manifests.
- Shared records handled per ownership/purpose.
- Tenant-scoped backup/restore deletion barriers.
- Tests proving tenant B remains intact.

### 10.3. Deleted subjects and retained legal records can overlap

A person requesting personal data erasure may be tied to invoices legally/contractually required to remain. Resolve via **data category–purpose–obligation**, rather than blindly deleting every row bearing the subject ID or keeping everything indefinitely. Requires authorized privacy/records review.

### 10.4. One resource holding both retained and deletable data

If one snapshot holds both expired records and held records, you cannot physically purge the entire snapshot without losing preserved records. You may restrict access, rebuild an approved archival copy, or wait out retention, depending on provider capability and obligations. **Service account/access decommissioning** can still finish before every physical copy expires.

### 10.5. Scope manifests anchor execution

~~~yaml
legacy_disposition_scope:
  scope_ref: SCOPE-LEGACY-TEST-42
  source_system_ref: legacy-crm-v1
  target_system_ref: new-crm-v2
  environment: isolated-test
  unit: tenant_dataset
  tenant_scope_ref: TENANT-TEST-A
  asset_refs:
    - legacy/customers
    - legacy/contact-preferences
  excluded_assets:
    - legacy/finance-held-records
  source_snapshot_ref: protected/snapshots/legacy-at-watermark-42
  cutover_watermark_ref: W42
  delete_eligibility_policy_ref: retention/legacy-source-v3
  approval_state: pending
  raw_records_in_manifest: false
~~~

Manifests must be **immutable or versioned** post-approval. If tables/files/tenants change, re-evaluate and re-approve; never sweep "everything in the bucket" under an old prefix manifest.

## 11. Phased workflow: Restrict -> Verify -> Dispose -> Reconcile

### 11.1. Never start with a delete command

~~~mermaid
flowchart TD
  A["Legacy asset inventory and ownership"] --> B["Target correctness / CDC / consumers verified"]
  B --> C["Retention, legal hold and exception review"]
  C --> D{"Disposition approved?"}
  D -->|"No or unknown"| E["Restrict and retain with owner / review date"]
  D -->|"Yes"| F["Freeze scope manifest, cutoff and execution plan"]
  F --> G["Disable obsolete access, writers and transfers"]
  G --> H["Guarded scoped disposal"]
  H --> I["Verify target absence for declared semantics"]
  I --> J["Reconcile replicas, versions, backups, vendors"]
  J --> K{"All required evidence complete?"}
  K -->|"No"| L["Partial / pending, owner and next action"]
  K -->|"Yes"| M["Verified disposed for scoped target"]
  L --> J
~~~

### 11.2. Phase 0 — Inventory and authority establishment

Classify assets/copies, identify owners, business criticality, data protection obligations, and dependency maps. Record unknowns. If approver authority is unclear or legacy writers remain active, **do not proceed to irreversible deletion**.

### 11.3. Phase 1 — Cutover/correctness gates

Prove target meets contractual completeness and accuracy; switch/retire consumers and verify CDC watermarks and retention policy migrations. Log exceptions with owners; never pass based solely on unit tests or a live UI.

### 11.4. Phase 2 — Restrict source

After authorized cutover, switch legacy to read-only or tighten IAM/network permissions per architecture, blocking new writes, unapproved exports, and new QA clones. Under legal/DR holds, keep source/copies under restricted controls. Never cut a critical read path without migration proof.

### 11.5. Phase 3 — Approved disposition

Execute scoped deletion/archival/destruction per manifest, provider semantics, hold reviews, and change management. Require dry runs, bounded batches, idempotency, stop conditions, and fail-closed on scope mismatch.

### 11.6. Phase 4 — Verification

After each batch, verify target resources/rows via authorized read/query paths and provider APIs. If unverifiable due to IAM or timeouts, set status **unknown/pending**, never completed.

### 11.7. Phase 5 — Closing copies and dependencies

Check replicas, object versions, backups, search indexes, caches, queues, pipelines, vendors, and external recipients per declared scope. Block re-imports/replays. You may close individual workstreams while marking external gaps `PENDING_VENDOR_BACKUP_EXPIRY` with accurate phrasing.

### 11.8. Rollback after an irreversible action

Once destructive deletion finishes, rolling back by "re-enabling the legacy instance" may no longer be possible. Define all backout strategies **before irreversible steps**, testing approved recovery plans rather than making unauthorized "temporary raw dumps" just in case.

## 12. Approval workflow, separation of duties, and risk acceptance

### 12.1. Who must participate?

| Role | Decision or responsibility |
|---|---|
| Migration technical owner | Verifies target, cutover, dependencies, and plan |
| Data owner/steward | Determines data scope and approved purpose |
| Privacy/records/legal | Retention, subject requests, holds, notice obligations |
| Security/IAM | Access, secrets, evidence, and risk/incident review |
| Platform/DBA/SRE | Execution mechanics and backup/restore dependencies |
| Business/operations | Critical workflow validation and signoff |
| Vendor management | External recipient copies/contract confirmation |
| Independent reviewer | Confirms manifest/target were not self-approved blindly |
| Incident manager | Response if deletion harms services or exposes data |

### 12.2. Never let one person approve everything

Database admins do not unilaterally decide legal retention erasure; business leads do not certify SQL/data correctness without evidence. High-risk/irreversible actions demand organizational approval separation and IAM least privilege.

### 12.3. Approvals have scope and expiry

Approval for `legacy-crm-v1/TENANT-A` never authorizes `DROP DATABASE entire_legacy_cluster`. Whenever migration scope shifts, new backup holds arise, or cutover rolls back, re-review approvals; never issue a "permanent approval".

### 12.4. Illustrative policy-as-code

~~~yaml
legacy_source_deletion_policy:
  policy_id: delete-legacy-source
  version: 2026-11-30-v1
  owner: data-governance-and-platform
  default_decision: block_irreversible_disposal_until_verified

  readiness:
    source_and_target_inventory: required
    classification_and_purpose_mapping: required
    tenant_scope_and_asset_manifest: required
    target_data_correctness: required
    critical_consumer_cutover: required
    cdc_watermark_and_replay_plan: required
    current_retention_and_hold_review: required
    rollback_dependency_review: required
    backup_and_vendor_copy_inventory: required
    unknown_critical_dependency: block

  approvals:
    data_owner: required
    migration_owner: required
    platform_operator: required
    security_and_privacy_if_sensitive: required
    independent_high_risk_review: required
    approved_manifest_version: immutable
    expiry_and_change_revalidation: required

  execution:
    environment_identity: verified
    dry_run_and_protected_plan: required
    bounded_scope: required
    destructive_wildcard_without_manifest: prohibited
    cross_tenant_delete_without_review: prohibited
    legal_hold_override: prohibited
    raw_sensitive_values_in_job_logs: prohibited
    idempotent_retry_and_failure_stop: required

  evidence:
    source_and_target_versions: required
    pre_cutover_and_disposition_cutoffs: required
    provider_operation_receipts: required
    logical_access_verification: required
    copy_and_version_reconciliation: required
    unknown_scope_reported_separately: true

  lifecycle:
    hold_retention_requires_restricted_access: true
    deletion_requested_not_verified: true
    restore_and_reimport_barriers: required
    vendor_downstream_scope_may_be_unknown: true
    final_statement_is_scoped: true
~~~

This is a **policy design DSL**, not an automated deletion engine. Connect it to verified source/target inventories and authorization services before enforcing.

### 12.5. Archival retention approval is an affirmative decision

Retaining a legacy backup under hold requires an owner, scope, classification, expiration/review trigger, access list, and restore permissions. Never leave legacy production/root privileges intact by default while waiting to delete.

## 13. Database deletion: safe SQL examples in an isolated environment

### 13.1. Use synthetic data only

The SQL snippets below illustrate **scope verification and transaction safety** in a test database, not commands for production. Live execution requires an approved migration plan, manifest, provider-specific privileges, trigger/FK checks, rollback plans, and reviewed backup policies.

### 13.2. Creating a tenant-scoped test table

~~~sql
-- PostgreSQL, isolated test schema only.
CREATE TEMP TABLE legacy_customer_test (
  tenant_ref text NOT NULL,
  customer_ref text NOT NULL,
  contact_email text,
  migration_state text NOT NULL,
  legal_hold boolean NOT NULL DEFAULT false,
  PRIMARY KEY (tenant_ref, customer_ref)
);

INSERT INTO legacy_customer_test
  (tenant_ref, customer_ref, contact_email, migration_state, legal_hold)
VALUES
  ('TENANT-TEST-A', 'CUST-A1',
   'sample.a1@example.invalid', 'verified', false),
  ('TENANT-TEST-A', 'CUST-A2',
   'sample.a2@example.invalid', 'verified', true),
  ('TENANT-TEST-B', 'CUST-B1',
   'sample.b1@example.invalid', 'verified', false);
~~~

### 13.3. Dry-run with explicit scope predicates

~~~sql
-- Inspect counts and states only inside the TEMP table.
SELECT
  tenant_ref, migration_state, legal_hold, COUNT(*) AS row_count
FROM legacy_customer_test
GROUP BY tenant_ref, migration_state, legal_hold
ORDER BY tenant_ref, migration_state, legal_hold;
~~~

In the test table, A1 is eligible, A2 has a hold, and B1 is out of scope. Never assume in production that a `legal_hold=false` flag is the sole source of truth: holds frequently reside in an external legal/records system.

### 13.4. Transaction demo leaving out-of-scope datasets untouched

~~~sql
-- TEST ONLY: transaction rolled back intentionally.
BEGIN;

DELETE FROM legacy_customer_test
WHERE tenant_ref = 'TENANT-TEST-A'
  AND migration_state = 'verified'
  AND legal_hold = false
RETURNING tenant_ref, customer_ref;

SELECT tenant_ref, COUNT(*) AS remaining
FROM legacy_customer_test
GROUP BY tenant_ref
ORDER BY tenant_ref;

ROLLBACK;
~~~

This deliberately ends with `ROLLBACK`, not a production cleanup guide. In practice, rely on approved primary-key manifests, lock/consistency semantics, batch limits, post-delete verification, FKs, triggers, WAL/replica/backup handling, and transaction-scope safeguards. **Never run DELETE/DROP on live DBs simply because a dry-run query returned expected counts.**

### 13.5. Deleting rows does not erase transaction log copies

Row deletes can linger inside WALs, backups, replicas, or snapshots depending on engine semantics. Claiming "physically erased" requires matching provider lifecycles or verified crypto-erasure in scope; SQL cannot promise every physical byte vanished immediately.

### 13.6. When should a schema or database be dropped?

Only once the full schema/database has disposal approval, zero retained tenants/holds/shared data remain, and dependencies and recovery are reviewed. An example `DROP DATABASE` is dangerous outside sandboxes, so this lesson **omits destructive cluster-wide commands** in favor of approved change plans and provider runbooks.

## 14. Object storage, file shares, and legacy source versions

### 14.1. One object key can hold multiple versions

Versioned object stores maintain current versions, noncurrent versions, delete markers, and replication. Deleting the current key may only hide it from default GETs. To verify all retained in-scope versions were handled, inspect provider-specific version listings/lifecycles/holds.

### 14.2. Prefixes may hold out-of-manifest assets

A `legacy/exports/` prefix can mix multiple tenants, logs, and forensic evidence. **Deleting prefixes recursively** without an exact object ID/version allowlist, owner review, and dry run is hazardous. Avoid destructive wildcards in training exercises.

### 14.3. Sharing links differ from copies

Revoking public links lowers exposure without deleting already downloaded files or CDN/recipient copies. A link returning denied no longer guarantees storage disposal; separate effective access from data retention.

### 14.4. Provider lifecycles involve eventual consistency and holds

An API returning 204 or 202 may not confirm physical version purging depending on provider semantics. Object Locks, immutable retention, and legal holds block deletion; record `RETAINED_WITH_REASON` or `PENDING_POLICY_RELEASE` instead of trying to bypass them.

### 14.5. Per-object/version verification manifest

~~~yaml
legacy_object_disposition:
  operation_ref: OP-TEST-OBJECT-42
  environment: isolated-test
  approved_manifest_ref: protected/disposition-manifests/v3
  scope:
    storage_ref: test-bucket-opaque
    object_refs:
      - object-opaque-A-version-1
      - object-opaque-A-version-2
    tenant_ref: TENANT-TEST-A
  excluded:
    - object-opaque-B
  preconditions:
    exact_version_inventory: verified
    retention_lock_review: complete
    no_unapproved_public_links: verified
  deletion:
    state: not_executed
    provider_receipt_ref: null
  verification:
    current_read_path: pending
    noncurrent_versions: pending
    replica_targets: pending
    external_download_copies: unknown
~~~

### 14.6. Do not use bucket inventories as proof of vendor copies

Files transferred to third parties may persist outside the source account. Collect recipient acknowledgments, contract-defined deletion confirmations, and follow-ups; cloud object listings prove only what exists inside that account.

## 15. Backups, snapshots, PITR, and recovery windows

### 15.1. Why backups are often the biggest obstacle

Legacy backups may be automated, incremental, immutable, replicated cross-region, or governed by retention holds. Deleting the source DB does not purge restore points; conversely, purging backups prematurely removes migration recovery fallbacks.

### 15.2. Separating asset types

| Asset | Purpose | Decision rule |
|---|---|---|
| Primary legacy database | Old operational source | Dispose when gates pass |
| Read replica | Scaling/HA | Retire once consumer/DR needs end |
| Manual snapshot | Point-in-time restore | Check retention/hold/version |
| PITR WAL/log chain | Recovery timeline | Do not treat each minute as a separate full copy |
| Archived backup | Records/DR/forensics | Restrict and review expiry |
| Restored QA clone | Temporary testing | Synthetic-first/TTL/deletion |
| Cross-region copy | DR or data transfer | Transfer contract/retention scope |
| Provider-managed backup | Service lifecycle | Verify declared provider semantics |
| Encrypted volume | Storage target | Review key and replica scope |

### 15.3. Rollback and backup retention are distinct needs

Application rollback windows often end earlier than regulatory/DR backup retention. Do not empty backup vaults simply because you no longer plan to roll back the legacy app. Equally, if no obligation keeps old backups alive, dispose of them per policy instead of retaining forever "just in case".

### 15.4. Crypto-erasure is not a universal silver bullet

Disabling a key, deleting a KMS alias, or turning off a CMK does not automatically prove cryptographic erasure: key backups, old key versions, plaintext exports, shared keys, or cached decrypted copies may survive. Using crypto-erasure requires **independent key scoping, key destruction assurance, dependency audits, and evidence**, never destroying shared keys protecting held data.

### 15.5. Restore tests require deletion ledgers and current controls

~~~text
Test restore of approved old backup into isolated environment
  -> quarantine restored instance
  -> apply current access and classification policy
  -> reconcile approved subject deletion ledger
  -> prevent old CDC/event replay from resurrecting records
  -> validate tenant isolation and masking
  -> only then expose any allowed service to test consumers
~~~

Deleting a legacy source may shift future test restores onto target backups, yet remaining historical snapshots still require the same restore gate.

### 15.6. Claims of "zero backups left" must stay bounded

If a provider confirms backup jobs were removed while old immutable restore points remain until expiry, never report `ALL_BACKUPS_PURGED`. Report `NO_NEW_LEGACY_BACKUPS` alongside `OLD_RESTORE_POINTS_RETAINED_TO_POLICY_EXPIRY`; those are two distinct facts.

## 16. Third-party systems, SaaS, and external processors

### 16.1. Legacy data that already left the original system

Legacy CRMs often synced contacts to marketing SaaS, helpdesks, analytics, support vendors, or partner FTPs. Those recipients run separate databases/caches/backups; deleting local sources does not automatically recall external copies.

### 16.2. Minimum recipient inventory

| Field | Purpose |
|---|---|
| `recipient_ref` | Identified vendor/workload |
| `data_categories` | Which fields were sent |
| `source_lineage_ref` | Which legacy dataset |
| `purpose_and_contract_ref` | Processing basis and retention |
| `transfer_method` | API, export, connector, file delivery |
| `last_sync_at` | Last sync timestamp |
| `subprocessor_scope` | Known/unknown downstreams |
| `deletion_request_ref` | Handling workflow |
| `recipient_ack_ref` | Provider receipt |
| `backup_exception_ref` | Retained historical backups |
| `verification_state` | Partial/complete within declared scope |
| `owner_and_followup` | Accountable owner |

### 16.3. Disable connectors before disposing local sources

If a connector performs bidirectional sync, deleting the source can trigger the remote system to re-push data back into source or target, or misinterpret missing rows as unintended deletes. Stop/redirect connectors per documented semantics and verify final sync reconciliation.

### 16.4. Vendor deletion receipts are not absolute physical proof

A SaaS may confirm active records deleted while retaining backups for a window per DPA. Verify **exact scope, account, tenant, data categories, downstream subprocessors, retention windows, and exceptions**. Never generate false reports claiming "all physical copies gone" from a generic email.

### 16.5. When downstream copies cannot be inspected directly

Record `KNOWN_RECIPIENT_WITH_UNVERIFIED_INTERNAL_REPLICAS`, contractual obligations, and next review dates. Never set unknown counts to 0 or guess replica numbers and present them as facts.

### 16.6. Some vendor records still carry valid purposes

If the new CRM still uses an external logistics provider, do not issue blanket deletion for all vendor shipments just because the legacy source is retiring. Re-point integrations to target, minimize fields, enforce retention/owners, and deduplicate redundant customer copies per purpose and contract.

## 17. Security controls while a legacy source awaits deletion

### 17.1. Retained legacy data remains an attack surface

Old applications may stop receiving security patches while retaining obsolete credentials, broad IAM grants, and unmonitored public endpoints. Throughout retention/validation periods, enforce **network segmentation, least privilege, read-only modes, secrets rotation, targeted service shutdowns, and auditing**.

### 17.2. Restrict access without breaking evidence

Do not lock out resources completely prior to completing validation/hold reviews if inspection is still required. Instead, transition from broad admin/operational access to restricted reviewer roles with justification and minimal logging.

### 17.3. Layered controls

- IAM: disable legacy write roles/service accounts when appropriate.
- Network: enforce private endpoints; deny unapproved egress/public links.
- Data: apply masking and column/row restrictions for validation.
- Storage: enforce encryption at rest and approved key management.
- Monitoring: watch legacy access attempts, unexpected writes, and export activity.
- CI/CD: strip old connection strings/secrets post-migration.
- Vendors: rotate/invalidate legacy API credentials and stop old syncs.
- Runtime: shut down legacy scheduled jobs, APIs, crons, and fallback routes.
- Backups: enforce restricted restore rights and independent hold-aware retention.

### 17.4. Never log raw payloads in decommission logs

A job deleting 10 million customer rows must not log full records or emails. Log manifest IDs, opaque scope/tenant refs, row-count bands, policy versions, statuses, and protected evidence pointers. Debug SQL statements containing literal values can create a new PII copy inside your SIEM.

### 17.5. Legacy APIs accidentally remaining public

Post-cutover, old DNS entries/load balancers may keep serving legacy DB data even though the primary UI switched. Probe actual reachable endpoints/roles; never mark decommission complete while alternate extraction paths remain open.

## 18. Audit evidence: proving exact-scope handling

### 18.1. What belongs in a complete deletion record?

~~~yaml
legacy_disposition_evidence:
  execution_ref: DISP-TEST-42
  source_system_ref: legacy-crm-v1
  source_scope_ref: SCOPE-LEGACY-TEST-42
  manifest_version: v3
  target_verification_ref: protected/cutover-checks/42
  retention_review_ref: protected/records-review/42
  approval_refs:
    - protected/approvals/data-owner-42
    - protected/approvals/platform-owner-42
    - protected/approvals/security-review-42
  operation_state: provider_acknowledged
  source_access_state: restricted
  source_logical_visibility: pending_verification
  backup_reconciliation_state: retained_to_policy_expiry
  external_copy_scope: pending_vendor_receipt
  deletion_ledger_watermark_ref: DEL-W42
  occurred_at: 2026-11-30T08:00:00Z
  last_verified_at: 2026-11-30T08:05:00Z
  evidence_contains_raw_customer_values: false
  final_disposition_claim: not_yet_verified_for_all_scopes
~~~

### 18.2. Evidence should not replicate raw source copies

Attaching 100,000 raw source rows to a ticket to prove "deletion" spawns another copy. Rely on protected metadata, scoped counts, provider receipts, approved sampling/aggregates, and minimal fingerprints where appropriate. Whenever forensic evidence is mandatory, keep it in an evidence vault under separate permissions and retention/holds.

### 18.3. Distinguish provider-level claims from organization-level claims

A provider confirming "instance resource deleted" proves only one scope. The organization must still reconcile vendor copies, local exports, logs, test snapshots, and backups. Sound reports state status per target instead of an unverified "All erased" checkbox.

### 18.4. Evidence must make the decision reproducible

Record **who approved, under which policy/manifest version, source/target cutoffs, conditions, operation IDs, and verification methods**. Raw SQL queries holding PII are unnecessary; store sanitized execution plans and parameterized manifest references instead.

### 18.5. Amending evidence requires an audit trail

If a provider receipt turns out wrong, update verification state via append-only corrections with a change reason. Never quietly overwrite `PENDING` to `COMPLETE` without sufficient evidence.

## 19. Monitoring and decommission readiness metrics

### 19.1. Count by asset and state, not merely total bytes

| Metric | Meaning |
|---|---|
| `legacy_assets_in_scope` | Assets scheduled for handling |
| `legacy_assets_cutover_verified` | Assets meeting target cutover gates |
| `legacy_assets_disposition_eligible` | Assets holding policy/hold approval |
| `legacy_assets_retained_with_reason` | Assets legitimately retained |
| `legacy_assets_deletion_requested` | Targets issued delete commands awaiting verification |
| `legacy_assets_verified_disposed` | Targets holding scoped disposal evidence |
| `legacy_access_grants_remaining` | Unrevoked legacy privileges |
| `legacy_writers_observed` | Active writers/CDCs remaining |
| `legacy_unmigrated_consumers` | Unmigrated dependencies |
| `legacy_unknown_dependencies` | Inventory gaps |
| `legacy_backup_restore_points_retained` | Backup/vault targets kept per policy |
| `legacy_vendor_confirmations_pending` | Unreconciled external copies |
| `legacy_restore_policy_violations` | Resurrected old data/ACLs |
| `legacy_reconciliation_lag` | Delay from operation to verification |
| `legacy_inventory_coverage` | Proportion of known targets inspected |
| `legacy_disposition_failures` | Processing errors/alerts |

### 19.2. The denominator is the approved scope, not whatever is discovered

\[
\operatorname{VerifiedDispositionRate}
=
\frac{\text{in-scope eligible targets verified disposed}}
{\text{in-scope eligible targets with an approved decision}}
\]

Never strip failing targets out of the denominator to polish reports. Nor treat backups under valid holds as "failures"; report retained/excluded policy scopes separately.

### 19.3. Partial coverage must be visible

For example: `known_targets=120`, `verified_targets=110`, `scan_success_targets=115`, `hold_targets=4`, `unknown_vendor_scope=1`. Never declare "100% of old data is gone" while vendors or unknowns remain, even if 110 targets completed cleanly.

### 19.4. Falling resource counts may indicate sensor failure

A legacy cloud account losing read permissions can cause inventory to miss DB instances and artificially drop copy counts. Track scan health, last successful reconcile, API pagination, missing regions, and error counts; never infer deletion success from an offline collector.

### 19.5. Avoid sensitive metric labels

Prometheus labels must exclude `customer_email`, raw object keys with PII, signed URLs, account numbers, and high-cardinality `disposition_ref` values. Use bounded labels for environment, asset_class, classification_band, status, and provider_class. Detailed resource identities belong in the protected registry.

## 20. Designing a gated deletion coordinator with immutable manifests

### 20.1. Never auto-delete merely because data looks old

A scheduler scanning `created_at` to delete old resources cannot understand retention rules, legal holds, shared tenancy, migration lag, or vendor dependencies. A **deletion coordinator** must validate approved scope, policy, target verification, and provider state before calling destructive adapters. Never bundle discovery, approval, and execution into a single unchecked root script.

~~~mermaid
flowchart TD
  A["Migration manifest + target verification"] --> E["Disposition gate"]
  B["Classification, purpose, retention, legal hold"] --> E
  C["Consumer/CDC/dual write inventory"] --> E
  D["Copies, backups and vendor scope"] --> E
  E --> F{"Approved exact scope?"}
  F -->|"No/unknown"| G["Restrict, retain or review"]
  F -->|"Yes"| H["Immutable scoped execution plan"]
  H --> I["Least-privilege deletion coordinator"]
  I --> J["Provider-specific DB/object/SaaS adapter"]
  J --> K["Receipt + independent verification"]
  K --> L["Copy graph and restore barrier"]
  L --> M["Scoped disposition report"]
  N["Incident stop switch"] --> I
~~~

### 20.2. Gating pseudocode

~~~text
function checkReadiness(request, trustedContext):
    verifyAuthorizedExecutionIdentity()
    assert request.environment == trustedContext.approvedEnvironment
    assert request.manifestVersion == approvedImmutableManifestVersion
    assert exactResourceIdsWithinApprovedScope(request)
    assert policyVersionCurrentForScope(request)

    if not targetMigrationGatesVerified(request.source, request.cutoff):
        return BLOCK("target verification incomplete")
    if criticalLegacyConsumersOrWritersStillActive(request):
        return BLOCK("legacy dependency still active")
    if cdcOrReplayBarrierIncomplete(request):
        return BLOCK("event/CDC checkpoint incomplete")
    if not recordsAndLegalHoldReviewComplete(request):
        return BLOCK("retention or hold unknown")
    if anyPartHasHold(request):
        return SPLIT_SCOPE_OR_RETAIN("held data")
    if rollbackRequiresLegacySource(request):
        return BLOCK("backout dependency still active")
    if not approvalsMatchExactManifestAndExpiry(request):
        return BLOCK("scope/approval mismatch")
    if criticalProviderInventoryIncomplete(request):
        return BLOCK_OR_REVIEW("inventory gap")
    return READY_FOR_SCOPED_DISPOSITION
~~~

`SPLIT_SCOPE_OR_RETAIN` mandates reviewing and approving a new manifest; never delete what "looks safe" under an outdated scope approval.

### 20.3. Execution and verification are two independent actions

~~~text
executeBatch(approvedBatch):
    assert readiness(approvedBatch) == READY_FOR_SCOPED_DISPOSITION
    assert identity.hasLeastPrivilegeForExactResources()
    assert resourceVersionsMatchExpected()
    recordMetadataOnlyAudit("started")
    receipt = provider.requestDisposition(exactResourceVersionIds)
    if receipt == accepted_or_pending:
        mark(DELETE_REQUESTED_OR_ACKNOWLEDGED)
        enqueueProviderSpecificVerification()
    else:
        mark(FAILED_NEEDS_TRIAGE)
        stopDependentBatches()

verifyBatch(approvedBatch):
    current = provider.inspectTargetAndRelevantVersions()
    if providerEvidenceSatisfiesDeclaredScope:
        mark(VERIFIED_FOR_PROVIDER_SCOPE)
    else if current.isUnknown:
        mark(PENDING_OR_UNKNOWN)
    else:
        mark(STILL_PRESENT_OR_RECREATED)
    reconcileBackupsReplicasVendorsAndReplayPaths()
~~~

No single `inspectTargetAndRelevantVersions()` API fits every system; adapters must handle specific DB/SaaS/object-storage semantics. An HTTP 404 from insufficient permissions never proves a resource was deleted.

### 20.4. Mandatory stop conditions

- Target identity/version mutated after the manifest was signed.
- New hold/retention exception arose.
- Source-target reconciliation failed in an impacted batch or tenant.
- CDC is still writing, replay is running, or a critical consumer still reads legacy.
- Assets slated for deletion diverge from the approved manifest.
- Provider API loses privileges, misses pages, or returns inconsistent outputs.
- Cross-tenant effects observed during verification tests.
- Destructive privilege is broader than the exact approved resources.
- Audit/evidence store goes offline while operations require trail capture.

Any critical stop condition must **halt pending batches**, open a case, and resolve before continuing—never skip checks to hit KPIs.

## 21. SQL metadata model for migration disposition

### 21.1. Illustrative schema

~~~sql
-- PostgreSQL metadata schema for learning / isolated test environment.
CREATE TABLE migration_disposition_manifests (
  manifest_ref text PRIMARY KEY,
  source_ref text NOT NULL,
  target_ref text NOT NULL,
  tenant_scope_ref text,
  manifest_version text NOT NULL,
  policy_version text NOT NULL,
  source_cutoff_ref text NOT NULL,
  target_verification_ref text NOT NULL,
  approved_state text NOT NULL,
  approved_at timestamptz,
  expires_at timestamptz,
  immutable_digest_ref text NOT NULL
);

CREATE TABLE migration_disposition_targets (
  manifest_ref text NOT NULL
    REFERENCES migration_disposition_manifests(manifest_ref),
  resource_ref text NOT NULL,
  provider_ref text NOT NULL,
  source_asset_ref text NOT NULL,
  data_representation text NOT NULL,
  hold_state text NOT NULL,
  dependency_state text NOT NULL,
  planned_action text NOT NULL,
  execution_state text NOT NULL,
  provider_operation_ref text,
  last_verified_at timestamptz,
  protected_evidence_ref text,
  PRIMARY KEY (manifest_ref, resource_ref)
);

CREATE TABLE migration_disposition_history (
  transition_ref text PRIMARY KEY,
  manifest_ref text NOT NULL,
  resource_ref text NOT NULL,
  old_state text NOT NULL,
  new_state text NOT NULL,
  reason_code text NOT NULL,
  actor_ref text NOT NULL,
  policy_version text NOT NULL,
  occurred_at timestamptz NOT NULL,
  protected_evidence_ref text
);

CREATE TABLE migration_dependency_checks (
  manifest_ref text NOT NULL,
  consumer_ref text NOT NULL,
  dependency_kind text NOT NULL,
  check_state text NOT NULL,
  verified_at timestamptz,
  evidence_ref text,
  PRIMARY KEY (manifest_ref, consumer_ref, dependency_kind)
);
~~~

This schema illustrates only how to store **metadata and state**; it is not a production migration script. Production requires RLS/authorization, transactional updates, indexing, audit immutability, protected identifiers, retention, and constraints validating provider identities.

### 21.2. Status query

~~~sql
SELECT
  execution_state,
  COUNT(*) AS target_count
FROM migration_disposition_targets
WHERE manifest_ref = 'MANIFEST-TEST-42'
GROUP BY execution_state
ORDER BY execution_state;
~~~

Never lump `DELETE_REQUESTED`, `PROVIDER_ACKNOWLEDGED`, and `VERIFIED_FOR_SCOPE` into one "deleted" bucket. Where assets hold object versions or replicas, track child resource scopes separately.

### 21.3. Checking blocking metadata

~~~sql
SELECT
  m.manifest_ref,
  m.approved_state,
  COUNT(t.resource_ref) AS target_count,
  COUNT(*) FILTER (
    WHERE t.hold_state <> 'reviewed_no_hold'
       OR t.dependency_state <> 'migrated_and_verified'
  ) AS review_required_count
FROM migration_disposition_manifests AS m
JOIN migration_disposition_targets AS t
  ON t.manifest_ref = m.manifest_ref
WHERE m.manifest_ref = 'MANIFEST-TEST-42'
GROUP BY m.manifest_ref, m.approved_state;
~~~

`review_required_count=0` **does not replace the full readiness engine**: you still need active approvals, target correctness, real IAM checks, provider state, CDC watermarks, rollback windows, and copy handling.

### 21.4. Why distributed deletion lacks a single shared ROLLBACK

One DB transaction can roll back rows inside that DB, yet cannot roll back deleting a SaaS contact or object version via one SQL command. Multi-provider workflows need **sagas/process managers**, idempotency keys, checkpointed state, and compensation only where valid; irreversible steps need stricter preconditions.

## 22. Invariants that must hold during disposal

### 22.1. Preserving business data per the migration contract

Do not require target to keep **every raw field** from source, since minimization may intentionally omit fields. However, data required for approved purposes and retention must remain accurate.

~~~text
For every in-scope tenant / asset / cutoff:
  required identities and relationships mapped,
  required target business invariants hold,
  no critical unmigrated dependency remains,
  target authorization and retention are enforced,
  known exceptions are resolved or legitimately retained.
~~~

### 22.2. Never affect out-of-scope tenants

Deleting tenant A must never remove records, shared backup eligibility, indexes, encryption keys, or service access for B. Specifically inspect SQL joins missing tenant predicates, cascade triggers, shared object prefixes, and shared keys.

### 22.3. Never resurrect lawfully deleted data

Old CDC logs, Kafka DLQs, nightly ETLs, restores, or vendor syncs must not re-insert deleted subjects into target against policy. Enforce tombstones/deletion ledgers, ordering/version rules, and restore quarantines.

### 22.4. Never spawn out-of-purpose copies

Do not clone a full raw DB onto a laptop or CI "in case we delete something wrong". Genuine recovery needs require owners, purposes, classifications, approvals, access controls, retention, and inventory entries.

### 22.5. Never record completed from pending results

HTTP 202, queued requests, missing responses, untrusted 404s, or empty cloud listings lacking permissions are never verified disposal. Evidence must fit the exact account, resource, version, and provider semantics.

### 22.6. Never lose required audits/records

Operational data disposal must respect legal/records holds. Metadata evidence also carries classification/retention; never preserve raw payloads merely to prove deletion.

### 22.7. Never leave legacy access paths open

Post-decommission, reachable old APIs, idle admin credentials, SQL replicas, CI dumps, or scheduled exports can keep exposing data. Tie target disposition to access revocation and monitoring.

### 22.8. Never claim every copy vanished

`0 active legacy DB instances` is not proof of `0 copies across all vendors/backups/downloads`. Reports must explicitly track unknown/pending targets.

## 23. Idempotency, retries, and race conditions

### 23.1. Resource identities must never rely on mutable filenames

Deleting by key `customers.csv` means a worker retry after key reuse could delete a legitimate new file. Enforce exact resource generation/version preconditions and protected manifest versions. Deduplicate job identities by approved operation, not pathname alone.

### 23.2. Common failure matrix

| Failure | Risk | Response |
|---|---|---|
| Timeout post-delete | Unknown if provider processed request | Reconcile operation ID |
| HTTP 202 | Async pending | Await provider-specific verification |
| 404 due lacking privileges | False absence | Verify credentials/account/version |
| Object recreated | Retry deletes new version wrongly | Halt; review manifest |
| Concurrent workers | Double execution/races | Leases/locks/idempotency |
| CDC replay | Old subject reappears | Tombstone/restore gate |
| Partial batch success | State divergence | Per-target receipts |
| Rate limit 429 | Incomplete inventory scan | Backoff and coverage warning |
| IAM scope altered | Listing returns empty | Never treat as deleted |
| New legal hold | Previous approval invalidated | Re-evaluate |
| Delayed vendor receipt | Premature closure | Pending follow-up |
| Old service account writes | State diverges again | Halt writes and reconcile |

### 23.3. Update states with an audit trail

A copy already marked `VERIFIED_FOR_SCOPE` can be recreated by a restore. The registry needs a `RECREATED_NEEDS_REVIEW` state and full history rather than refusing updates because a case looked "closed".

### 23.4. Out-of-order callbacks

If `delete_completed` arrives before `delete_started`, correlate by operation ID, resource identity, and authoritative provider state. Never rely on last-message-wins or trust forged webhooks as deletion proof.

### 23.5. Stop switches

Implement batch stop switches, lock destructive privileges during investigations, preserve original manifests and receipts, and never automatically replay recovery dumps onto the new target.

## 24. Rollback and the point of no return

### 24.1. Two distinct kinds of rollback

**Application rollback** switches traffic back to legacy within an approved backout window while source stays synced and intact. **Deletion rollback** tries to recover data after a destructive operation, which may be impossible or disallowed.

### 24.2. Explicitly mark the irreversible boundary

~~~text
1. Target functional verification        reversible
2. Writer freeze / CDC drain              reversible with coordination
3. Consumer route cutover                 reversible within approved window
4. Legacy access restriction              reversible with authority
5. Scoped destructive disposal            potentially irreversible
6. Backup/version expiry/key destruction  potentially irreversible
7. Final evidence and reporting           not a recovery mechanism
~~~

### 24.3. Recovery must never reintroduce prohibited data

If target fails after source disposal, use approved target recovery copies and apply current deletion ledgers/labels/ACLs. Never spin up a full production-like source in uncontrolled dev and leave it running because of one bug.

### 24.4. Backup success requires restore testing

A green backup job does not prove restore integrity; run isolated restore exercises verifying tenant isolation, deletion gates, and approved retention. Creating a fresh "just-in-case" backup prior to deletion also creates another data copy requiring governance.

### 24.5. Key/shared dependency limits

Crypto-erasure holds meaning only when key scopes/versions/escrow, plaintext exports, and holds are evaluated; disabling a key alias alone is not physical erasure evidence. Destroying a shared key can corrupt retained records of another tenant.

## 25. Incident response when exposure or mis-deletion happens

### 25.1. Legacy decommission still carries security risk

Old endpoints, obsolete credentials, public snapshots, QA clones, and vendor connectors can keep leaking data post-cutover. Do not turn off monitoring prematurely thinking "the old system is off".

### 25.2. When a legacy source becomes public

1. Verify assets, classifications, tenants, effective permissions, and timestamps.
2. Contain current exposure under approved authority and rotate secrets if needed.
3. Distinguish public configuration from actual download/delivery evidence.
4. Map copies: caches, exports, object versions, vendors, backups.
5. Preserve minimal protected evidence per retention/holds.
6. Fix root cause: old APIs, stale roles, webhooks, CI artifacts, or public links.
7. Reassess readiness gates and regression tests.
8. Report exact known scopes, unknowns, and pending items accurately.

### 25.3. When mis-deleted outside the manifest

Halt batches, identify exact affected resources/versions/tenants, invoke incident response, and assess permitted recovery. Never blindly overwrite target holding newer writes with a raw old snapshot; preserve current states and deletion ledgers. Availability, integrity, and privacy failures may coexist.

### 25.4. When data reappears

Inspect CDC, ETL, restores, vendor re-syncs, object versions, caches, and remaining jobs. Mark `RECREATED_OR_STILL_PRESENT` rather than closing an incident just because a provider once issued a deletion receipt.

### 25.5. Closing an incident does not close the disposal lifecycle

You may have revoked public access while downloaded files or vendor backups stay unverified. Incident resolution and copy disposition remain independent tracks.

## 26. Dashboards tracking readiness, scope, and evidence

### 26.1. Useful panels

| Panel | Purpose |
|---|---|
| In-scope legacy assets | Denominator of assets requiring handling |
| Cutover verified | Assets passing target gates |
| Critical consumers remaining | Legacy dependencies still active |
| Writers/CDC checkpoints | Active write/replay streams |
| Eligible / retained / blocked | Distinguishes disposition decisions |
| Requested / ack / verified | Assurance tiers |
| Sensitive copies by kind | Raw/derived/backup/vendor targets |
| Backup versions held | Where DR/records data still lives |
| Vendor confirmations pending | Unreconciled external parties |
| Unused legacy credentials | Unrevoked rights |
| Inventory coverage and age | Metric quality/freshness |
| Restore policy violations | Old data/ACLs reappearing |
| Disposition failures and latency | Failing/stalled jobs |
| New target operational health | Confirms no post-cutover breakage |
| Audit evidence completeness | Whether manifests/approvals/receipts are complete |

### 26.2. Illustrative Prometheus metrics

~~~text
# Values synthetic; bounded labels only.
migration_legacy_assets_in_scope{asset_class="database"} 40
migration_legacy_targets_verified{asset_class="database"} 30
migration_legacy_targets_pending{asset_class="database"} 5
migration_legacy_targets_retained_with_reason{asset_class="backup"} 4
migration_legacy_targets_unknown{asset_class="vendor"} 1
migration_legacy_active_writers{system_class="crm"} 0
migration_legacy_unmigrated_consumers{system_class="bi"} 2
migration_legacy_scan_coverage_ratio{provider_class="object_storage"} 0.95
migration_legacy_operation_failures_total{provider_class="database"} 1
migration_legacy_last_scan_timestamp_seconds{provider_class="database"} 1796000000
~~~

Never put customer names, emails, raw object keys, signed URLs, or high-cardinality opaque IDs into metric labels. A "0 writers" panel does not prove zero quarterly batch jobs or offline writers sit outside scan coverage.

### 26.3. Never inflate completion % by dropping hard targets

If 90% of resources are verified while 10% remain public Restricted sources, migration is never "90% safe" by risk. Dashboards must highlight critical blockers and exception statuses rather than showing only completion pie charts.

### 26.4. Freshness and coverage are part of the KPI

A cloud inventory connector losing permissions creates fake drops in asset counts. Surface last successful scan times, unavailable accounts/regions, API pagination gaps, clock skew, and unknowns. Never treat an empty listing as source deletion.

### 26.5. Units that cannot be summed

Assets, rows, objects, versions, backups, recipients, and subjects are different units. `1000 rows deleted + 2 vendor copies confirmed` does not make a meaningful "1002 deletions".

## 27. Testing strategy: from policy gates to post-deletion verification

### 27.1. Never test destructive paths on production with real data

Use **isolated test databases, object storage sandboxes, fake vendor endpoints, synthetic tenants, and nonfunctional credentials**. Production deletion runs require dedicated change reviews beyond this lesson. Sandboxes still produce data copies that need post-test cleanup.

### 27.2. Test pyramid

| Layer | Goal | Irreplaceable for |
|---|---|---|
| Policy unit tests | Accurate gates for retention/holds/cutover | Provider verification |
| Inventory/lineage tests | Complete assets, copies, consumers | Target data correctness |
| Migration integration | Accurate data, keys, constraints/meaning | Authorization/holds |
| DB authorization tests | Tenants, roles, source read restrictions | Object versions |
| CDC/replay tests | Zero stale writes/resurrection | Vendor backups |
| Deletion adapter sandbox | Exact resource/version semantics | Business signoffs |
| Restore test | Old snapshots enforce current controls | External copies |
| Async failure tests | 202/404/timeouts/retries/out-of-order | Actual legal approvals |
| Evidence tests | Accurate scope/cutoffs/versions reported | Live deletion execution |
| Negative safety tests | Guards cannot be bypassed | Full unknown inventories |
| Incident tabletop | Clear owners/containment/escalation | Automated controls |

### 27.3. Multi-tenant synthetic fixture

~~~yaml
legacy_deletion_test_fixture:
  environment: isolated-test
  source_dataset_ref: TEST-LEGACY-CUSTOMERS
  target_dataset_ref: TEST-NEW-CUSTOMERS
  tenants:
    - ref: TENANT-TEST-A
      source_subjects:
        - ref: A-1
          migrated: verified
          legal_hold: false
        - ref: A-2
          migrated: verified
          legal_hold: true
      target_subjects: [A-1, A-2]
    - ref: TENANT-TEST-B
      source_subjects:
        - ref: B-1
          migrated: verified
          legal_hold: false
      target_subjects: [B-1]

  copies:
    - ref: TEST-PRIMARY
      kind: source_db
      observed: true
    - ref: TEST-REPLICA
      kind: read_replica
      observed: true
    - ref: TEST-BACKUP
      kind: legacy_backup
      hold: true
    - ref: TEST-QA-CLONE
      kind: temporary_test_dataset
      retention_expired: true
    - ref: TEST-VENDOR-COPY
      kind: third_party
      verification: unknown

  approved_deletion_scope:
    tenant_ref: TENANT-TEST-A
    eligible_subjects: [A-1]
    excluded_subjects: [A-2]
    never_touch_tenant: TENANT-TEST-B
  expected:
    A1_test_source_disposition_eligible: true
    A2_retained_due_to_hold: true
    B1_unaffected: true
    full_source_deleted_claim: false
    backup_still_counted: true
    vendor_confirmation_pending: true
    no_real_customer_records_used: true
~~~

### 27.4. Pre-execution readiness checks

- Required target data passes verification per dataset/tenant/watermark.
- Legacy writers or CDC still active -> deletion blocked.
- Quarterly batch job unmigrated -> blocked.
- Source asset lacks classification/purpose/owner -> review.
- Holds unqueried/unclear -> blocked.
- Manifest lacks exact resource IDs -> blocked.
- Approval mismatched by tenant/version or expired -> blocked.
- Provider inventory misses pagination/permissions -> unknown.
- Rollback still depends on legacy -> blocked.
- Target restore untested -> gated per recovery policy.

### 27.5. In-flight scope and race checks

- Verify tenant-A SQL scope leaves tenant B intact.
- FK cascades do not remove shared records outside approved scope.
- Resource version mutates post-approval -> halt.
- Concurrent workers make identical requests -> idempotent.
- HTTP 202 -> pending, not verified.
- Provider timeouts -> reconcile operation ID prior to retry.
- Spoofed mock callbacks -> rejected.
- New legal hold emerges -> re-evaluate.
- Partial batch success -> mark only processed exact targets.
- Secrets/PII stay absent from job logs, metrics, and evidence artifacts.

### 27.6. Post-execution verification checks

- Confirm application-visible resource absence under verified identity.
- Confirm old API routes/service grants stop serving data.
- Reconcile object versions/replicas within provider scope.
- Verify scheduled jobs, CDC replays, caches, and search indexes do not recreate data.
- Restore approved snapshots into quarantine and apply deletion ledgers.
- Ensure vendor receipts match exact accounts/tenants/data categories without overclaiming backups.
- Confirm held targets stay restricted and undeleted.
- Report distinguishes requested/ack/verified/unknown.
- Clean up synthetic test artifacts per policy.
- Re-run regression tests for target business and security workflows.

### 27.7. Property-based and mutation tests

~~~text
Property:
  Adding a hold or unverified critical dependency must not
  convert a blocked disposition into approved deletion.

Mutation 1:
  Remove tenant guard -> cross-tenant test fails.

Mutation 2:
  Treat HTTP 202 as verified -> evidence test fails.

Mutation 3:
  Ignore manifest version -> approval test fails.

Mutation 4:
  Ignore CDC replay barrier -> resurrection test fails.

Mutation 5:
  Ignore provider versions -> object-version test fails.
~~~

These tests belong to the policy test harness rather than replacing approved organizational policies with generic rules.

## 28. Comprehensive test matrix for Delete legacy source

### 28.1. Migration completeness, data correctness, and scope

| Test | Scenario | Expected outcome |
|---|---|---|
| Equal source/target row counts | Keys differ | Reject if key coverage fails |
| Missing required field | Purpose-critical field unmigrated | Block deletion |
| Intentionally omitted PII field | Target strips field per minimization | Accept under approved contract |
| Referential integrity mismatch | Order linked to wrong customer | Block |
| Enum/status map error | `SHIPPED` turns into `PENDING` | Block |
| Timestamp mapping error | UTC/local offset error | Block |
| Unsupported encoding | Unicode truncated | Block or remediate |
| Missing tenant cohort | Target has A only while source holds B | Never delete shared source |
| Duplicate target keys | Two source rows mapped into one wrongly | Block |
| Deleted subject in target | Tombstone unapplied | Block/reconcile |
| Source label upgraded | Elevated Restricted category | Re-evaluate |
| Legacy retention date reset | New record created_at used | Fix policy |
| BI/finance aggregate mismatch | Totals violate contract | Investigate |
| Source/target mapping changed | Manifest version stale | Re-approve |
| Cutover watermark missing | CDC transfer uncertain | Block |
| CDC in-flight backlog | Events unapplied | Drain/reconcile |
| Dual-write asymmetry | Source/target diverge | Block |
| Quarterly billing job | Consumer inactive during audit week | Inventory job schedules |
| Raw export route still reachable | Old endpoint stays up | Block/restrict |
| Unmapped vendor sync | SaaS connector still reads source | Block |
| Missing source owner | Nobody authorized disposition | Governance blocker |
| Role access divergence | Support sees tenant B in target | Block security gate |
| Masking output mismatch | Legacy raw leaks through target API | Block |

### 28.2. Approvals, legal holds, and tenant isolation

| Test | Scenario | Expected outcome |
|---|---|---|
| Manifest approved for A only | Delete request adds B | Reject |
| Manifest wildcard expansion | Pulls in unknown folder | Reject/review |
| Approval expired | Same resource later | Re-authorize |
| Wrong approver | Self-approval on critical scope | Reject |
| Legal hold active | A-2 retained | Exclude/restrict |
| Legal hold found late | Job already queued | Halt before irreversible execution |
| Hold source differs from DB flag | Records system shows hold | Treat as held/review |
| Shared backup A/B | Deletion request for A | Never purge shared B copy |
| Cross-tenant FK cascade | Deleting A mutates B | Fail guard |
| Customer rights request | One subject inside shared dataset | Execute scoped obligations, not whole DB |
| Encryption key shared across tenants | Crypto-erasure proposed | Reject shared-key destruction |
| DR snapshot under policy | Old yet needed for recovery | Retain with reason |
| Unknown retention rule | Lacks approved eligibility | Block |
| Source needed for rollback | Backout window open | Block irreversible delete |
| Incident evidence in source | Investigative hold | Restrict and review |
| Retained archive permissions | Broad admins still enabled | Fail least-privilege gate |
| Legacy membership removed | Role still inherits access | Detect residual |
| Approval object replaced | Same filename, different version | Reject |
| Wrong environment | Prod target against test manifest | Reject |
| Disabled audit trail | Cannot record required evidence | Block |
| Unauthorized webhook | Spoofed success receipt | Reject |

### 28.3. Provider behavior, distributed systems, and retries

| Test | Scenario | Expected outcome |
|---|---|---|
| HTTP 202 Accepted | Async deletion initiated | Pending |
| Timeout | Possibly already deleted | Query operation/resource; zero blind retries |
| HTTP 404 under wrong IAM | Listing invisible | Unknown, not verified |
| Read path forbidden | Cannot inspect state | Verification incomplete |
| Object delete marker | Old versions survive | Separate retained version status |
| Cross-region replica | Regional copy lingers | Reconcile |
| Version key reused | New resource under same path | Halt/version guard |
| DB table dropped | WAL/backups retain rows | Scope-limited claim |
| SaaS active contact deleted | Backups kept | Partially verified per vendor |
| Delete job double delivery | Duplicate scheduler triggers | Idempotent |
| Out-of-order events | Delete completed arrives first | Correlate operation/version |
| Old backup restored | Deleted subject reappears | Quarantine/apply ledger |
| Kafka replay | Old event rebuilds profile | Blocked by version/tombstone |
| Stale search index | Deleted source stays searchable | Fail consumer/cleanup gate |
| CDN cached response | Old public content persists | Access/retention review |
| Git repo history | File deleted from HEAD stays in history | Copy inventory tracks it |
| CI temporary artifacts | Test export still downloadable | Cleanup review |
| Truncated provider pagination | Last page missed targets | Coverage failure |
| Scan rate limits | Partial inventory | Pending with freshness warning |
| Age-based auto-delete scheduler | Lacks manifest/holds | Safety test fails |
| Partial multi-batch success | 3 of 5 disposed | Per-target state |
| Cross-provider rollback | DB committed, SaaS pending | Saga state/reconcile |
| Missing deletion ledger | Restored copy serves raw data | Stop/incident |
| Scanner shifts labels | Inconsistent classifications | Review before finalizing |
| Decommissioned credential works | Old API token still valid | Revoke/retest |

### 28.4. Evidence, privacy, and reporting

| Test | Scenario | Expected outcome |
|---|---|---|
| Raw email in execution log | Canary marker appears | Fail safe logging test |
| Signed URL in audit payload | Download capability leaked | Fail |
| Manifest embeds full CSV | Raw evidence duplicated | Reject/minimize |
| Receipt mismatches asset | Wrong operation ID | Unverified |
| Missing data cutoff | Report irreproducible | Mark invalid |
| Missing policy/manifest version | Untraceable approval | Block closure |
| Verified DB, unverified vendor | Mixed states | Partial completion |
| Pending legal hold | Decision undecided | Not eligible |
| Scan coverage drops to zero | Collector offline | Never claim all deleted |
| Summing assets with bytes | Mixed units added | Reject |
| Cross-tenant executive dashboard | Tenant A views B | Deny |
| Final report ignoring unknowns | Claims "all erased" | Reject overclaim |
| No follow-up owner | Pending vendor copy | Escalate |
| Evidence retention expired | No hold | Dispose per policy |
| Evidence hold active | Needed for investigation | Restricted retention |
| Manual report edits | Old version overwritten | Preserve audit trail |
| Successful restore test | Current policies enforced | Accept for declared scope |
| Test cleanup complete | Synthetic volumes/snapshots | Verified disposal |

### 28.5. Standard result format

~~~yaml
legacy_disposition_test_report:
  run_ref: DISP-TEST-RUN-42
  environment: isolated-test
  scope_ref: SCOPE-LEGACY-TEST-42
  policy_version: delete-legacy-source-v1
  target_verification:
    completeness: pass
    business_integrity: pass
    tenant_authorization: pass
    retention_mapping: pass
  legacy_gate:
    cdc_checkpoint: pass
    consumer_inventory: pass
    hold_review: partial
    backup_reconciliation: pending
    vendor_scope: unknown
  disposition_decision: blocked_pending_review
  destructive_operations_executed: false
  evidence:
    synthetic_data_only: true
    protected_refs_only: true
    unknown_scopes_recorded: true
~~~

A test report passing 90 positive cases must never turn `READY_TO_DELETE` if even **one critical hold/consumer/manifest mismatch** remains.

## 29. Case study: decommissioning a legacy CRM in multi-tenant commerce

### 29.1. Context

An e-commerce platform runs on-premises CRM v1 with a shared database for tenants A/B, support tickets, campaign preferences, and payment references. The new CRM v2 handles most live traffic. CRM v1 still runs nightly warehouse ETLs, vendor contact syncs, snapshots, and an old QA clone. The team wants to shut down v1 for cost savings and security risk reduction.

~~~mermaid
flowchart TD
  A["Legacy CRM v1: tenants A/B"] --> B["New CRM v2"]
  A --> C["Read replica"]
  A --> D["DR backup snapshots"]
  A --> E["Legacy BI nightly ETL"]
  E --> F["Warehouse extract"]
  A --> G["QA clone / local artifacts"]
  A --> H["Vendor contact SaaS"]
  B --> I["New authorized APIs"]
  J["Cutover evidence / CDC watermark"] --> K["Deletion readiness gate"]
  L["Hold, purpose and retention"] --> K
  M["Consumers, copies and owner approvals"] --> K
  K --> N["Restrict, dispose or retain by scope"]
~~~

### 29.2. Illustrative data assets and conditions

| Asset | Tenant/scope | Condition | Provisional decision |
|---|---|---|---|
| A1 Legacy customer profiles | Tenant A | Target verified, zero known holds | Disposition candidate |
| A2 Legacy finance history | Shared A + B | Legal/records hold on subset | Retain/restructure |
| A3 Legacy support tickets | Tenant B | One attachment unmigrated | Block deletion |
| A4 Read replica | A + B | Old BI job still reads | Block/redirect |
| A5 DR snapshot S1 | A + B | Approved retention | Restrict/retain |
| A6 QA clone | Test scope | Test purpose ended | Cleanup post-review |
| A7 Vendor contacts | A + B | Last sync unknown | Reconcile connector/recipient |
| A8 Warehouse extract | A + B | Dashboards still need it | Migrate provenance/lineage |
| A9 Old support endpoint | A + B | Token still active | Revoke/disable post-cutover |
| A10 Debug logs | Mixed | May hold raw contacts | Minimize/retention review |

### 29.3. Readiness assessment

- Source-to-target mapping suffices for **A1**, not yet A3.
- A2 holds records under hold; cannot drop the shared DB.
- A4 still feeds a downstream reader; must migrate ETL.
- A5 valid backup retention has not ended; never delete simply for CRM shutdown.
- A6 QA clone purpose ended, yet artifacts/versions need verification.
- A7 vendor sync lacks a confirmed cutoff; insufficient evidence.
- A9 legacy endpoint stays reachable with old tokens; requires security remediation.
- Data subject deletion ledger must apply across CRM v2 and all restore tests.

**Decision:** Not eligible to delete all of CRM v1. Restrict legacy, schedule migrating remaining consumers, investigate A3/A7, scope A1/A6 under proper authority, retain A2/A5 per policy, and do not claim full deletion.

### 29.4. Learner exercises

1. Draw data lineage from CRM v1 to CRM v2 and copies A1–A10.
2. Classify personal contacts, government IDs, finance refs, and free-text attachments.
3. Build a data necessity matrix across CRM v2, BI, and vendors.
4. Define pre-cutover schema/row-level invariants.
5. Design watermarks and validation for nightly ETL/CDC.
6. Explain why A1 readiness does not allow dropping the shared database.
7. Build a decision table for A2 holds and A5 DR backups.
8. Propose verification steps for the unmigrated A3 attachment.
9. Design credential revocation for A9 without breaking the new app.
10. Build an immutable manifest strictly for eligible A1/A6.
11. Define approvals across data owner, platform, records/privacy, and security.
12. Write SQL dry-runs over synthetic tenants A/B using `ROLLBACK`.
13. Build negative tests for client-spoofed tenant scopes.
14. Design tests for provider 202/404/version key reuse.
15. Design restore testing with deletion ledgers for deleted records.
16. Create a vendor A7 checklist covering active records/backups/subprocessors.
17. Propose ways to eliminate raw PII from A10 logs.
18. Define metrics separating requested/ack/verified/held/unknown.
19. Draft incident response if A9 remains publicly reachable.
20. Write a completion statement strictly limited to verified targets.

### 29.5. Prioritized solution guidance

| Issue | First action | What never to do |
|---|---|---|
| A1 target verified | Verify scopes/approvals; select subset | Drop shared CRM |
| A2 hold | Retain restricted per policy | Delete to chase KPIs |
| A3 missing attachment | Migrate/test or obtain approved exception | Ignore mismatches |
| A4 legacy BI reader | Migrate and verify reader on v2 | Shut down DB abruptly |
| A5 DR snapshot | Retain with owner/review date | Purge before retention ends |
| A6 QA clone expired | Clean up within scope with evidence | Assume stopped VM equals gone |
| A7 vendor unknown | Stop syncs/reconcile under contract | Mark all external copies deleted |
| A8 warehouse | Review lineage/purpose/fields | Keep raw exports indefinitely |
| A9 old API token | Restrict/rotate/revoke per plan | Wait until instance deletion |
| A10 raw logs | Review minimization/retention | Paste raw logs into reports |

### 29.6. Illustrative case report

~~~yaml
legacy_crm_disposition_case:
  case_ref: MIGRATION-CASE-42
  source_ref: legacy-crm-v1
  target_ref: new-crm-v2
  cohort_scope: [TENANT-TEST-A, TENANT-TEST-B]
  data_classes: [confidential, restricted]
  observation_cutoff: 2026-11-30T08:00:00Z
  verified:
    target_customer_profiles_A: true
    legacy_finance_hold: true
  blocked:
    - tenant_B_support_attachment_missing
    - legacy_BI_consumer_active
    - vendor_sync_checkpoint_unknown
    - old_API_access_still_active
  retained:
    - shared_finance_records_under_hold
    - DR_snapshot_to_approved_retention
  proposed:
    - restrict_legacy_source_access
    - migrate_remaining_consumer_and_attachment
    - review_scoped_qa_clone_cleanup
  whole_platform_disposition_state: not_approved
  all_known_external_copies_deleted: not_claimed
  no_raw_customer_values_in_report: true
~~~

### 29.7. Accurate conclusion for the scenario

"CRM v2 has verified part of the critical data; decommissioning all of CRM v1 is **not yet eligible** because active dependencies and holds persist. Eligible targets can proceed under separate approved manifests. Backups and vendor copies must remain tracked within verification scope." Never state "100% migration complete" while A3/A4/A7/A9 remain open.

## 30. Operational runbook when deciding to delete a legacy source

### 30.1. Pre-change: readiness review

| Step | Accountable role | Mandatory evidence | Stop condition |
|---|---|---|---|
| Lock source/target scope | Migration owner | Immutable manifest and watermark | Wrong identity or tenant |
| Verify target | Data + app owners | Integrity/business/security tests | Critical mismatch |
| Inspect consumers | Platform/integration owners | Scheduled jobs/traffic/grants | Active writer/unknown consumer |
| Check retention/holds | Data/records/privacy | Policy decisions and exceptions | Unreviewed/held target |
| Define recovery/backout | SRE/DBA | Recovery plans/restore tests | Source still needed for rollback |
| Check copies/recipients | Data governance/vendor team | Copy graph and known unknowns | Critical unmanaged copy |
| Review security controls | Security/IAM | Least privilege, safe logs | Overbroad destructive rights |
| Formal signoff | Authorized owners | Signed scoped decision/version | Missing/expired approval |

### 30.2. Inside the change window: execute only the exact manifest

~~~text
PREPARE
  verify exact environment, account, region, identity
  verify manifest version, cutoff, approvals and expiry
  refresh hold/CDC/provider state
  dry-run requested target list and expected effects

RESTRICT
  stop or redirect legacy writers and transfer jobs per plan
  remove obsolete broad access without breaking approved evidence
  verify monitoring and stop switch are functional

DISPOSE
  execute provider-specific operation on exact approved identities
  use bounded batches and resource-version preconditions
  record metadata-only execution receipts
  stop on unexpected target counts, holds or failed checks

VERIFY
  inspect target state using independent provider-appropriate checks
  distinguish accepted/pending/logical absent/versions retained
  reconcile backups, replicas, caches, vendors and replay barriers

REPORT
  list per-target state, scope, policy version, date, owner
  record unknown/pending, retained-with-reason and next actions
  do not claim all erased without supported evidence
~~~

This is a skeleton runbook, **not production commands**. Each provider follows distinct deletion semantics; every destructive operation requires an approved operational runbook.

### 30.3. When failures occur post-execution

1. Trip the stop switch and halt pending batches.
2. Isolate exact resource IDs, versions, tenant scopes, and operation refs.
3. Preserve minimal protected audit evidence without dumping raw DB rows into tickets.
4. Check incident impact on target/new services, access, and data integrity.
5. Verify whether backout/recovery remains permissible under retention/deletion ledgers.
6. Notify owners/SOC/privacy/DR per risk class and internal channels.
7. Restore functionality within protected scope under proper authority without overwriting valid target state.
8. Inspect downstream copies/CDCs/vendors if re-import or exposure occurred.
9. Update incident and disposition states; add regression tests.
10. Resume only upon authorized decision/approval.

### 30.4. When providers report complete despite insufficient evidence

A cloud console may show an instance deleted while backup versions and vendor downloads stay unknown. The accurate conclusion is **"primary resource verified unavailable; downstream copies pending reconciliation"**. Partial progress need not be denied, just never overclaimed.

### 30.5. When retention ends months later

A retained backup may become disposal-eligible long after cutover. Rely on retention-policy/hold automation, resource identity/version checks, and receipts; stale approvals may have expired if scope or obligations changed. Do not leave forgotten backlogs simply because the migration project closed.

### 30.6. Closure report for stakeholders

A complete closure record should state:
- Source/target systems, manifest version, exact scope, cutoff.
- Passed transfer/dependency/retention gates.
- Assets/copies verified disposed and their assurance tier.
- Validly retained assets, rationales, and review triggers.
- Pending provider/vendor/backup items or unknown gaps.
- Handled IAM/CDC/API/CI credentials and access.
- Testing/restore/re-import outcomes.
- Accountable owners, protected evidence refs, and next actions.
- Claims **not yet substantiated**.

## 31. Comprehensive exercises and self-check questions

### 31.1. Scenario A: retiring source after dual-write

An application dual-wrote two databases for three weeks. Seeing all green dashboards, the product owner asks to drop legacy immediately. CDC backlog still holds 10,000 events and reconciliation logs 20 mismatched keys.

**Questions:** Is deletion ready? Which gates need resolving? How do you distinguish timestamp normalization issues from missing records? Who decides the rollback cutoff?

**Hint:** Not ready. Reconcile data/cutoffs, inspect mismatched keys, drain the CDC backlog, and collect business signoffs; never treat green dashboards as deletion evidence.

### 31.2. Scenario B: subject deleted while old backups persist

Subject A was lawfully deleted in the new CRM, yet old CRM snapshots stay inside an approved DR vault per retention. SRE wants to restore the snapshot to QA for debugging and open an endpoint to support.

**Questions:** Which steps are mandatory before serving the endpoint? May backups be wiped merely because subject A appears in them? Which new copies arise after restoring?

**Hint:** Restore inside quarantine, apply current deletion ledgers, access controls, and labels, test anti-resurrection, register the QA clone with TTL; govern snapshots per hold/DR obligations rather than ad-hoc deletion.

### 31.3. Scenario C: tenant-scoped deletion with shared resources

The manifest covers tenant A only; the `customers` table is shared between A/B alongside FK cascades, search indexes, and a shared encryption key. An engineer suggests dropping the schema to go faster.

**Questions:** Why is that dangerous? What must be verified across SQL, RLS, foreign keys, object storage, and KMS?

**Hint:** Never drop a shared source. Build an exact tenant-scoped key set, audit shared dependencies/cascades, permissions, backups/keys, target mappings, and prove B stays untouched in sandbox tests.

### 31.4. Scenario D: vendor confirmation mismatches scope

Vendor X states "data deleted", yet the receipt lists only active contact records; the agreement keeps backups alive and a subprocessor never replied.

**Questions:** What state should be recorded? Can the migration project close? How do you report honestly without overclaiming?

**Hint:** Verified active scope while backups/subprocessors stay pending/unknown per contract. A scoped workstream can close with an assigned follow-up owner without claiming all copies vanished.

### 31.5. Scenario E: object API returns 404

A delete job called the approved object key. Verification hits 404, yet the cloud inventory token recently rotated and lost bucket version-listing rights.

**Questions:** Is 404 enough? What evidence must be restored? When may verified be marked?

**Hint:** Insufficient. Verify exact account/bucket/key/version, permissions, provider operation receipts, version/replica semantics, and an independent read/list check under a trusted identity.

### 31.6. Scenario F: QA logs still hold raw PII

All legacy DBs are decommissioned, yet CI log retention and APM traces retain raw customer emails logged during debugging.

**Questions:** May you declare "0 legacy copies"? Which cleanup workflows and policies apply?

**Hint:** No. Logs/CI/APM are downstream copies; review classification, access, retention/holds, copies, and sanitized evidence, plus add guardrails preventing future raw logging post-migration.

### 31.7. Scenario G: legacy endpoint still holds live tokens

The new CRM runs cleanly, while the old CRM admin API stays reachable via legacy DNS with an unrevoked vendor token.

**Questions:** Wait until DB deletion to lock the token? Which user/service dependencies need checks? What if external access occurred?

**Hint:** Contain exposure under incident/approval authority immediately, map dependencies, revoke/rotate credentials, audit logs and recipient/copy impact rather than waiting for deletion day.

### 31.8. Scenario H: deletion count suddenly drops

Dashboards drop from 45 tracked copies to 2 overnight because the inventory collector hit an IAM error.

**Questions:** Why is this not deletion success? What telemetry belongs alongside the KPI?

**Hint:** Scan health, last-success timestamp, target coverage, collector permissions, unknown accounts, and provider errors. Never equate empty listings with verified disposition.

### 31.9. Practice deliverable

Learners produce a **synthetic** bundle: asset inventory, lineage diagram, approved migration contract, readiness gate YAML, 10 synthetic tests, protected evidence manifest, hypothetical vendor follow-up, and an honest closure report stating unknowns. Never run against production or pull real sensitive records.

### 31.10. Grading rubric

| Criterion | Passing bar |
|---|---|
| Scope and identity | Accurate source/target/tenants/versions |
| Completeness | Target reconciled against contract |
| Retention/holds | Retained records never mistakenly deleted |
| Dependencies | Writers/CDCs/consumers verified |
| Access | Zero unauthorized legacy endpoints open |
| Execution safety | Manifests/gates/least privilege/idempotency |
| Verification | Never equates requested/ack with verified |
| Copies | Backups, vendors, logs, and restores assessed |
| Privacy | Zero redundant raw dumps/evidence |
| Reporting | Accurate scope/cutoffs/unknowns with owners |

## 32. Common mistakes when deleting legacy sources

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting as soon as app serves from target | Lost data or broken old consumers | Separate readiness gates |
| Checking row counts only | Misses faulty keys/values | Key coverage and business invariants |
| Ignoring CDC watermarks | Divergence/late events | Drain and verify |
| Keeping dual-writes forever | Ambiguous source of truth | End-state architecture |
| Deleting source while rollback needs it | Zero recovery option | Approved backout boundary |
| Combining cutover and deletion approvals | Too premature | Separate signoffs |
| Unclassified source data | Holds/PII overlooked | Classification/lineage |
| Auto-deleting all records via `created_at` | Retention violations | Policy/hold reviews |
| Resetting retention clocks on migration | Over-retention | Preserve business lifecycle |
| Deleting primary tables only | Logs/indexes/exports remain | Copy graphs |
| Treating stopped VMs as deleted | Volumes/snapshots persist | Provider reconciliation |
| Treating object 404 as full physical erase | Unknown versions/permissions | Scope-specific verification |
| Skipping read replicas | Out-of-source data remains | Replica inventories |
| Wiping PITR/DR to lower counts | Breaks recovery | Hold/DR-aware decisions |
| Shared-key crypto-erasure | Breaks other tenants | Key-scope reviews |
| Single blanket approval across tenants | Cross-tenant destruction | Exact manifests |
| Skipping FK cascade checks | Accidentally deletes shared rows | Sandbox dry runs |
| Deleting objects by mutable pathname | Retries wipe new versions | Exact version preconditions |
| Blind timeout retries | Double operations/destructive races | Idempotency/status reconciliation |
| Treating HTTP 202 as "deleted" | False completion | Async verification |
| Empty listings due IAM failure | False zero | Coverage and health checks |
| Skipping checks on old API endpoints | Data stays downloadable | Access revocation tests |
| Overlooking crons/quarterly jobs | Breaks periodic consumers | Scheduled dependency inventories |
| Leaving vendor sync enabled | Data re-imported | Connector cutover |
| Deleting HEAD file while Git keeps history | Historical leak persists | Repo/fork reviews |
| Ignoring CSV/BI copies | Downstream retention risks | Recipient/copy registries |
| Logging full rows during deletion | Spawns fresh PII copies | Metadata-only audits |
| Uploading raw dumps to tickets | Data leakage risk | Protected evidence refs |
| QA restores lacking deletion ledgers | Data resurrection | Quarantine restore gates |
| Treating masked data as anonymous | Linkability risk | Contextual classification |
| Unowned unknown vendor copies | Infinite backlog | Governance follow-ups |
| Deleting before legal hold checks | Compliance/records harm | Block |
| Retaining all raw legacy over a subset hold | Over-retention/over-exposure | Restricted scoped archives |
| Missing audit trails | Untraceable decisions | Append-only decision logs |
| Marking all deleted while vendor pending | Overclaiming | Partial scoped reports |
| Omitting policies/versions/cutoffs | Non-reproducible audits | Versioned evidence |
| Optimizing for "fewest copies" alone | Availability risks | Multi-objective risk reviews |
| Skipping target RLS/masking checks | Swaps legacy leaks for target leaks | Security gates |
| Missing stop switches | Unchecked bulk mis-deletion | Circuit breakers |
| Uncleaned test fixtures | QA spawns extra copies | Synthetic TTL/deletion tests |

## 33. Implementation checklist for Delete legacy source

### 33.1. Inventory, purpose, and scope

- [ ] Source/target systems and migration manifest stably identified.
- [ ] Asset catalog and classifications cover data categories, free text, and secrets.
- [ ] Field/record/tenant source-target lineage documented where needed.
- [ ] Legacy copy list covers replicas, snapshots, object versions, and extracts.
- [ ] External vendors, subprocessors, and recipient copies audited.
- [ ] Local dev/QA/CI/caches/logs included in inventory scope.
- [ ] Purposes and retention/hold duties reviewed per source/category.
- [ ] Exact disposal grain fixed: dataset, tenant, subject, or whole system.
- [ ] Zero destructive wildcards beyond approved manifests.
- [ ] Owners assigned for unknown dependencies and incomplete provider scopes.

### 33.2. Cutover and target readiness

- [ ] Target business completeness verified per cohort/cutoff.
- [ ] Field mappings, keys, constraints, enums/statuses/timezones pass.
- [ ] Intentionally omitted fields backed by approved minimization contracts.
- [ ] Data classifications and retention rules propagated.
- [ ] Target RLS/authorization, masking, exports, and logs tested.
- [ ] Batch jobs, reports, vendors, APIs, and consumers migrated/retired.
- [ ] CDC checkpoints/watermarks/drains reconciled.
- [ ] Dual-write termination and source of truth clear.
- [ ] Regression tests run with tenants A/B and deleted subjects.
- [ ] No old events re-imported outside policy.
- [ ] Approved backout windows closed or alternate recovery proven.
- [ ] Backups/restore tests and operational readiness passed prior to irreversible steps.

### 33.3. Approvals and execution

- [ ] Approved by data owner, migration owner, platform, and privacy/security/records per policy.
- [ ] Manifest exact identities/versions and policy version locked immutable.
- [ ] Approvals bound to scope, expiry, and current hold reviews.
- [ ] Readiness gates fail closed on critical unknowns.
- [ ] Deletion credentials carry least privilege for exact targets only.
- [ ] Sandbox dry runs and bounded batch checks passed.
- [ ] Stop switch configured for count/version/hold/tenant shifts.
- [ ] Zero destructive actions run beyond approved scope.
- [ ] Execution stays idempotent and handles retries/timeouts/202/404 properly.
- [ ] Provider receipts saved via protected refs, never raw data.
- [ ] Logs/metrics contain zero credentials/PII or signed URLs.
- [ ] No unauthorized full raw "just-in-case" dumps created.

### 33.4. Verification, copies, and reporting

- [ ] Requests, provider ACKs, logical absence, and retained physical versions distinguished.
- [ ] Verification executes under accurate provider identities/permissions/versions.
- [ ] Read replicas, backups, immutable archives, and PITR reconciled.
- [ ] Retained-with-reason targets hold owners/review dates/restricted access.
- [ ] Legacy APIs, DNS routes, service accounts, credentials, and crons handled.
- [ ] Search/caches/BI/Kafka/DLQs stopped from serving deleted data against policy.
- [ ] Vendor deletion scope/backup/subprocessor receipts tracked.
- [ ] Quarantine restores enforce current deletion ledgers, RLS, and labels.
- [ ] Monitoring tracks reappearances/CDC replays/unauthorized writes.
- [ ] Data-copy counts and legacy inventory coverages reported separately.
- [ ] Unknowns/partial verifications never folded into success counts.
- [ ] Execution report records exact scopes, policy versions, cutoffs, and evidence.
- [ ] Owners and post-project handoffs set for all open/pending actions.
- [ ] Zero claims of all physical copies erased lacking supporting proof.

## 34. Summary: deleting legacy sources is a verifiable data-protection decision

**Delete legacy source** is a critical migration milestone: taking an old system out of storage, serving, and processing scope **under proper authority, strict control, and solid evidence**. Sound deletion plans unite **target correctness, source of truth, classification, purpose, retention/legal holds, tenant scope, dependencies, CDC/replays, backups, vendors, and evidence**.

~~~text
Inventory + source–target lineage
  -> target completeness/business/security verification
  -> consumer and CDC/writer cutover
  -> purpose, retention, hold and recovery review
  -> scoped immutable disposition manifest
  -> independent owner approvals and least privilege
  -> restrict legacy access and stop new copies
  -> bounded provider-specific disposal
  -> operation receipt + independent verification
  -> backup/version/vendor/copy reconciliation
  -> restore/deletion-ledger barriers and monitoring
  -> honest report of verified, retained, pending and unknown
~~~

**Core takeaway:** *Stopping usage does not equal deletion; requesting deletion does not equal completion; dropping the primary DB does not eliminate all copies; and a smooth migration does not automatically authorize destroying the old source.* Equally, keeping legacy sources forever "as backup" without valid purposes or retention builds massive data and security exposure.

The proper path is to **narrow scope first, validate target and obligations, restrict permissions, execute against immutable manifests, verify exact resources/versions, reconcile downstream copies, and block restores/replays from resurrecting data**. Whenever subsets must stay for DR or legal holds, document their state and basis transparently rather than forcing completion via unauthorized erasure. Every final conclusion must match the **truly verified scope** while explicitly calling out remaining recipients, versions, or unverified copies.
