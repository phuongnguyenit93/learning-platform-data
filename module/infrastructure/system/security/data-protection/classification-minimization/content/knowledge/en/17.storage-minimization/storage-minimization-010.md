# Existing Data Review: Auditing Stored Data for Minimization

A booking system may have stopped collecting ID numbers last year, yet old records still sit in databases, CSV exports, application logs, snapshots, and staging environments. The product team confirms the current feature no longer uses that field, yet that **proves neither that retention obligations have ended nor that immediate deletion is permitted**. Conversely, keeping data "just in case" is not proof that it remains necessary.

**Existing data review** is the systematic examination of data **already collected, generated, or copied and currently stored**, checking purpose, necessity, classification, authorized readers, durations, copies, and obligations; from there, making justified decisions to **keep as-is, reduce granularity, split/aggregate, restrict use, transition storage, or delete**. This is an active pillar of **storage minimization**.

This lesson belongs to the **Storage Minimization** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. The module teaches classification and data minimization policy design—from inventorying, sensitivity labeling, purpose definition, and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle.

After this lesson, learners can:

- Explain the differences among **data inventory**, **existing data review**, **retention**, **deletion**, **cold archival**, and **evidence preservation**.
- Document existing data profiles with owners, purposes, classifications, origins, age, usage state, and copies.
- Detect excess, duplicate, overdue, purposeless, or ownerless data, or data residing in logs, caches, backups, tests, and vendors.
- Make decisions grounded in **remaining valid purpose + retention obligations + deletion conditions + implementation feasibility**, rather than creation date or last access time alone.
- Build workflows splitting duties across data owners, security owners, privacy/legal, engineering, and copy managers.
- Design disposition plans with approvals, dry runs, batching, metadata audits, deletion verification, and restore safeguards.
- Measure minimization effectiveness and build tests preventing deleted data from reappearing.

> **Scope:** This lesson presents governance and technical methods. No universal retention period, deletion condition, or legal notification duty applies to all data types. Concrete decisions must rest on purposes, contracts, rules, and authority applicable to the organization. Policies and day counts herein are illustrative only.

## 1. What Does "Existing Data" Include?

**Existing data** here refers to all data present across one or more systems at review time. It covers actively used data as well as historical records, temporary copies, derived data, and unused remnants.

Never equate "existing data" solely with old rows in a primary table.

| Existing Asset Group | Examples | Review Questions |
|---|---|---|
| **Primary business data** | Account profiles, orders, tickets, appointments | Which purposes remain? Which fields are still needed? |
| **Historical data** | Closed records, past states | Are there retention obligations, analytics purposes, or evidence needs? |
| **Exports** | CSVs, Excel, JSONs, downloaded files, email attachments | Who received them, where stored, must originals stay? |
| **Caches and temp files** | Redis keys, temp objects, local spools | Are TTLs set? Lingering too long? Holding sensitive payloads? |
| **Logs, traces, audits, telemetry** | Request logs, events, traces, security records | Capturing excess data? Retention aligned with purpose? |
| **Backups, snapshots, replicas** | DB backups, object versions, disk snapshots | Protected? Expiration cycle? Can restores resurrect deleted data? |
| **Search/indexes/analytics** | Search indexes, warehouses, BI extracts | Unneeded granular copies? Lineage tracked? |
| **AI/ML artifacts** | OCR text, transcripts, chunks, embeddings, prompt caches | Holding sensitive source data and synced for deletion? |
| **Non-production** | Staging DBs, test fixtures, notebooks | Real production copied for testing? |
| **External recipients** | SaaS, support vendors, processors | Who governs copies, lifetimes, and deletion requests? |
| **"Forgotten" stores** | Old buckets, shared folders, notebooks, local dumps | Who owns them; public/bad ACLs or missing policies? |

One asset can appear multiple times as **versions, materializations, exports, or snapshots**. Reviews must trace source–derivative relationships rather than just counting databases.

### 1.1. "Nobody Uses It" Is Not Enough to Delete

Rarely accessed records may still be required due to:

- Recordkeeping duties or specific legal/contractual requirements.
- Active dispute, refund, or warranty windows.
- Approved analytics needing historical data at an **appropriate granularity**.
- Justified disaster recovery or audit purposes.

Conversely, frequently accessed records might simply reflect legacy dashboards or cron jobs scanning whole tables—**not proving every column remains necessary**.

**Usage status is one signal**, never the sole decision factor.

## 2. How Does Storage Minimization Differ From Retention and Deletion?

Related yet distinct concepts:

- **Collection minimization:** bounding data accepted at the source before records form.
- **Storage minimization:** limiting how much data **continues existing** and at what granularity, based on active needs.
- **Retention policy:** rules defining keep durations/conditions and end-of-life per purpose, obligation, and exception.
- **Deletion/disposal:** handling data at end of life or upon valid request, including related copies.
- **Existing data review:** examining current stores, matching against policy, deciding, and orchestrating actions.

For example, analytics no longer needs per-user action logs after generating metrics. The review may decide to **keep aggregated metrics** and **delete granular events** once conditions and obligations are vetted. Moving raw records to cheaper storage cuts cost; it **does not prove minimization**.

### 2.1. Distinct Decision Actions

| Action | When to Consider | Risks to Check |
|---|---|---|
| **KEEP** — retain as-is | Clear purpose and obligation; current content necessary | Permissions, classification, retention milestone, future review |
| **RESTRICT** — limit access/use | Pending verification, narrow viewers, dispute, or risk | Never turn restriction into indefinite retention |
| **REDUCE** — shrink scope | Only certain fields/granularity needed | Were originals and copies also handled? |
| **AGGREGATE** — summarize | Only statistics needed | Small groups or joinability can leak info |
| **PSEUDONYMIZE** | Need linkage without direct identifiers | Still re-identifiable; protect mapping tables |
| **ARCHIVE** — move to archive | Needed infrequently with clear policy | Not deletion; permissions and retention still apply |
| **DELETE** — remove | Purpose ended/eligible and no hold applies | Lineage, replicas, backups, recipients, restores |
| **ESCALATE** — route for review | Missing owner, missing basis, conflicting obligations | Apply interim protection and resolution deadline |

**Key rule:** never apply one blanket action to a whole asset when fields or rows carry different obligations. Scope decisions granularly whenever feasible.

## 3. When Should Existing Data Reviews Run?

Do not review only after incidents or disk-full alerts. Useful triggers include:

1. Scheduled policy retention review cycles.
2. Ending a feature, campaign, project, contract, or defined purpose.
3. Dropping a sensitive field from new collection schemas while historical data persists.
4. Offboarding a vendor, shutting down a service, retiring a cron job, or migrating systems.
5. Discovering production data in staging/test or unmanaged exports.
6. Changing classification, owner, source, recipients, or purpose policy.
7. Receiving valid deletion requests, access changes, or retention exceptions.
8. Data leaks, audits uncovering copy paths, or DLP alerts.
9. Launching new data lakes, BI tools, search indexes, OCR, or AI pipelines.
10. Anomalous growth: object counts, retention age, storage size, or sensitive fields exceeding norms.
11. Migrating data centers or changing backup, recovery, and cold-storage architectures.
12. Merging systems, creating duplicate data and unclear sources of truth.

Combine **periodic reviews** with change-triggered reviews. Avoid infrequent schedules for high-sensitivity or rapidly changing flows, while avoiding manual daily reviews of every asset when tooling and policies work well.

## 4. Separation of Duties: Reviews Are Cross-Functional Decisions

Storage reviews require input from business, engineering, security, and compliance functions.

| Role | Core Responsibility | What They Must Not Decide Alone |
|---|---|---|
| **Data owner / business owner** | Confirms active purposes, needed fields, users, and business disposition | Must not unilaterally waive active retention duties |
| **Data steward / catalog owner** | Updates inventory, classification, purpose mapping, lineage, review state | Must not downgrade labels or delete unapproved data |
| **Security owner** | Assesses exposure risk, permissions, copies, masking, deletion controls | Does not replace business decisions or legal conclusions |
| **Privacy/legal/compliance** | Identifies retention/deletion obligations, subject rights, legal holds, conditions | Does not replace technical copy verification |
| **Engineering / storage owner** | Measures scope, designs migration/purge, retries, rollbacks, verification | Must not bulk-delete solely due to low access |
| **Vendor manager / contract owner** | Confirms external copies, request rights, handling status, evidence | Must not assume vendors auto-delete all data |
| **Authorized risk owner** | Approves exceptions or risk acceptance within authority | Cannot waive mandatory binding obligations |

### 4.1. RACI Example

In RACI, `R` is Responsible, `A` Accountable, `C` Consulted, and `I` Informed. Exact assignments follow organizational structure.

| Task | Data Owner | Security | Privacy/Legal | Engineering |
|---|---|---|---|---|
| Confirm active purposes | A/R | C | C | C |
| Inventory storage and copies | A/C | C | I | R |
| Confirm retention obligations/exceptions | C | C | A/R | I |
| Decide action on cleared assets | A/R | C | C | C |
| Design and execute purge/migration | C | C | C | A/R |
| Verify security/no remaining improper access | C | A/R | I | R |
| Close review record with evidence | A | C | C | R |

Avoid **authority conflicts**: technical operators do not automatically hold authority to delete evidence preserved under valid obligations.

## 5. Building an Existing Data Inventory

You cannot minimize what you cannot locate. Reviews start by **registering assets and data flows**.

An asset profile should include:

| Attribute | Meaning | Example |
|---|---|---|
| `asset_id` / `asset_version` | Stable identifier for the dataset | `booking/appointments-v2` |
| `owner` / `custodian` | Business/technical accountable parties | Booking owner / DBA |
| `purpose_ids` | Relevant approved purposes | Confirm appointment |
| `data_categories` / `classification` | Categories and sensitivity level | PERSONAL_CONTACT, CONFIDENTIAL |
| `sources` / `lineage` | Origin, copies, or derivatives | Booking API, BI export |
| `storage_locations` | Primary store, replicas, snapshots, partners | PostgreSQL, S3, vendor |
| `record_count` / `volume` | Scope, size, metric confidence | Sourced estimate |
| `retention_policy_ref` | Governing retention policy and milestone | Booking retention policy |
| `time_anchor` | Lifecycle clock start event | `closed_at`, `event_at` |
| `last_use_evidence` | Valid usage signals | Query audits, job dependencies |
| `holds` / `exceptions` | Preservation conditions or deletion pauses | Scoped legal hold ref with review date |
| `review_state` | Inspection and decision status | PENDING, APPROVED |
| `candidate_action` | Proposed disposition | REDUCE, DELETE |
| `verification_refs` | Completion evidence | Batch/job ID, report ref |

**Inventories must not store raw sensitive data.** Categories, locations, scopes, and reference IDs suffice for most review steps. When inspecting actual values is needed, use permissioned environments rather than copying records into tickets or spreadsheets.

### 5.1. Existing Data at Field, Record, and Asset Levels

A table may remain necessary for transactions while carrying unneeded legacy columns. Evaluate at all levels:

- **Asset-level:** is the whole table still needed?
- **Field-level:** check out-of-purpose columns, especially sensitive data.
- **Record-level:** segment cohorts by lifecycle state: open, closed, disputed, expired.
- **Derived-level:** check copies, reports, caches, search indexes, OCR text, vector indexes.
- **Recipient-level:** check data sent externally or downloaded by users.

Neither drop a whole table because a few columns expired, nor cite "table still needed" to keep every column forever.

## 6. Data Map for Review: Finding Copies and Derived Data

~~~mermaid
flowchart LR
    A["Data source / collection"] --> B["Primary database"]
    B --> C["API / service"]
    B --> D["ETL / data warehouse"]
    C --> E["Logs / traces / caches"]
    C --> F["Exports / downloads"]
    B -. "Replica / backup" .-> G["Snapshots / cold storage"]
    D --> H["BI / analytics"]
    C --> I["Search / OCR / AI index"]
    F --> J["Vendor / recipient"]
    E -. "Backup / DLQ" .-> K["Operational copies"]
    B --> L["Non-production copy"]
~~~

To make data maps actionable for deletion, document per flow:

1. Source asset and **version**.
2. Output type: exact copy, projection, join, aggregation, OCR, transcript, or embedding.
3. Receiving system, steward, and protection boundary.
4. Copy purpose and access permissions.
5. Dedicated lifetime or source-inherited retention.
6. Update/reclassification/deletion mechanism when source changes.
7. Deletion verifiability; backup or partner-contract limits.

**Incomplete lineage** is a finding to resolve, not proof no copies exist. Until a flow is proven inactive, verify dependencies before deleting the source.

### 6.1. Commonly Missed Sources

- One-off CSVs exported during incident response.
- Files on developer laptops or notebooks; apply environment-appropriate discovery processes.
- Attachments inside tickets, emails, or internal chat.
- Object storage version histories and incomplete multipart uploads.
- Queues, dead-letter queues, retry buffers, local spools.
- BI dashboard snapshots and extracts inside SaaS tools.
- Backups replicated to secondary recovery sites.
- Test datasets cloned from production lacking lineage.
- Transcripts, OCR caches, embeddings, and prompt/result caches derived from source docs.

**Deleting a row in the database does not ensure all these locations are handled.**

## 7. Assessing Necessity: Purpose, Usage, and Retention

A review must answer **why data is kept** before deciding **until when to keep it**.

### 7.1. Valid Remaining Purpose

For each asset or subset, check:

- What was the original purpose; is it specific enough?
- Has that purpose ended, or does an active workflow continue?
- Which people or systems genuinely need the data today?
- Can the purpose be achieved with fewer fields, lower granularity, or aggregated outputs?
- Is any secondary reuse **evaluated and approved**, or merely "saving for later"?
- Do downstream copies have independent purposes or are they temporary conveniences?

An ended purpose strongly signals evaluating deletion, yet obligations and exceptions must still be checked before execution.

### 7.2. Actual Usage Evidence

Inspect:

- Controlled metadata-level access histories.
- References in APIs, scheduled jobs, ETL, reports, or indexes.
- Source/config dependency checks via authorized workflows.
- Most recent updates/reads and actual user counts.
- Business closure milestones: ticket closed, order fulfilled, account deactivated.
- Retention expiration dates and active exceptions.

**Never rely on `last_access_at` alone to delete**: audit logs may be incomplete, some features run quarterly, records may be held without frequent reads, or broken jobs may read needlessly.

### 7.3. Choosing the Right Retention Anchor

| Data Type | Relevant Time Anchor | Why Not Rely Solely on `created_at` |
|---|---|---|
| Support tickets | Ticket closure or request completion | Tickets stay open long and reopen |
| Appointments | Completion/cancellation and related obligations ending | Created well before the event |
| App logs | Event time or policy-defined ingest time | Not log-asset creation time |
| Tokens or sessions | Expiration/revocation and related logging rules | Distinct lifecycle from user accounts |
| Contract data | Termination event or obligation milestone | Not contract drafting start date |
| Temp exports | Request/sharing completion | Often deletable much sooner than source |
| Backups | Backup cycles and recovery policies | Unsuited for per-record tracking |
| Derived assets | Derived-purpose milestone or source link | May require earlier deletion when source changes/deletes |

A **30-day** retention example in tests never proves a production asset keeps for 30 days. Concrete numbers must derive from applicable purposes and obligations; never copy educational examples into org policy.

## 8. Decision Matrix for Existing Data Cohorts

A practical review classifies assets or records by **purpose status** and **retention obligations**.

| Current Purpose | Obligation / Hold | Preliminary Decision | Additional Conditions |
|---|---|---|---|
| Needed verbatim | Yes or no | KEEP, but check trimming excess fields | Protect labels, permissions, periodic review |
| Needed as aggregates only | Granular detail not required | AGGREGATE/REDUCE, then assess deleting raw source | Check small groups, accuracy, outputs |
| No remaining purpose | No retention conditions | DELETE per approved plan | Verify copies, downstream, and restores |
| Business purpose ended | Valid retention requirement | RESTRICT/ARCHIVE with narrow scope | Block reuse for other purposes |
| Unclear purpose or owner | Unverified | PENDING_REVIEW, restrict access | Assign owner and review deadline |
| Potential breach/incident | May need evidence preservation | ISOLATE/ESCALATE | Never auto-delete evidence; legal/security review |
| Prod-derived test copy | No real need | REPLACE_WITH_SYNTHETIC then DELETE | Check CI artifacts, snapshots, secondary envs |
| Duplicate export | Primary needed, export unneeded | DELETE export | Trace recipients and copies |
| Cold-storage move | Obligation or purpose remains | ARCHIVE with TTL and permissions | Not data minimization by itself |

A decision table does not replace **real-world verification**. Never let jobs auto-delete solely because record age exceeds a threshold without checking lifecycle state, exceptions, and policy version.

## 9. End-to-End Review Workflow

~~~mermaid
flowchart TD
    A["Select scope and review trigger"] --> B["Inventory assets, fields, records, and copies"]
    B --> C["Verify owner, classification, purpose, lineage"]
    C --> D["Cross-check usage, retention, exceptions, obligations"]
    D --> E{"Enough info to decide?"}
    E -- "No" --> F["PENDING_REVIEW + restrict access + assign handler"]
    F --> C
    E -- "Yes" --> G["Propose KEEP / REDUCE / ARCHIVE / DELETE"]
    G --> H["Data owner + security + privacy/legal review per policy"]
    H --> I{"Approved?"}
    I -- "No" --> J["Adjust scope / maintain protection / escalate"]
    I -- "Yes" --> K["Dry run, impact check, and proper rollback plan"]
    K --> L["Execute in checkpointed batches"]
    L --> M["Verify DB, index, logs, exports, vendors, backup lifecycle"]
    M --> N["Update inventory, decisions, and evidence"]
    N --> O["Monitor recurrence and next review trigger"]
~~~

### Step 1. Lock Scope and Avoid Ownership Conflicts

Specify **which assets, environments, and cutoff dates**. Example: "Temporary exports from completed bookings prior to policy cutoff, across analytics buckets and linked vendors." Never start with "delete all old company data."

### Step 2. Gather Metadata Instead of Copying Payloads

Measure record counts, time distributions, classifications, states, locations, permissions, lineage, and retention. Avoid creating a giant file of full profiles just to review what to delete.

### Step 3. Data Owner Evaluates Purpose and Lower-Data Options

A report might need only `month` and `completed_count`. If keeping raw customer lists, the owner must justify why aggregates or fewer details cannot work.

### Step 4. Privacy/Legal Confirms Obligations and Exceptions

Check contractual, regulatory, subject-rights, and preservation holds. Exceptions need **scope, basis, approver, timestamp, and review cadence**—never an infinite `never_delete=true` flag.

### Step 5. Security Evaluates Classification and Storage

Copies holding CONFIDENTIAL/SECRET data must enforce matching permissions, encryption, and sharing limits during review. Awaiting deletion does not excuse allowing broad staff downloads.

### Step 6. Engineering Plans and Tests

Assess dependencies, volume, transactions, batching, resumability, DLQs, indexes, caches, replicas, vendors, restores, and SLA impact. Dry-run using **metadata/counts and controlled samples**; never run production deletes straight from preliminary reports.

### Step 7. Approve and Execute With Tracking

Record approved state and scope. Batches need checkpoints, rate limits, metadata-only outcome logs, and explicit error handling. Never "skip uncertain records and mark complete."

### Step 8. Verify and Close Review

Post-execution, re-measure scope; check places where data could reappear; confirm exceptions, undeletable copies, and expiration tracking. **Close only when handled vs. remaining parts are clearly known.**

## 10. Using SQL to Safely Survey Existing Data

Hypothetical table in PostgreSQL:

~~~sql
CREATE TABLE booking_temp_exports (
    export_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    export_status TEXT NOT NULL,
    storage_object_ref TEXT NOT NULL,
    purpose_id TEXT NOT NULL
);
~~~

Assume this holds **metadata of temporary exports**, not customer content. Before planning file deletion, engineering can survey distribution:

~~~sql
-- Metadata stats only; DO NOT return file contents.
SELECT
    date_trunc('month', created_at) AS created_month,
    export_status,
    COUNT(*) AS export_count
FROM booking_temp_exports
GROUP BY 1, 2
ORDER BY created_month, export_status;
~~~

Survey which purposes generate the most exports:

~~~sql
SELECT
    purpose_id,
    COUNT(*) AS export_count,
    MIN(created_at) AS earliest_export,
    MAX(created_at) AS latest_export
FROM booking_temp_exports
GROUP BY purpose_id
ORDER BY export_count DESC;
~~~

**Both queries only scope the dataset; they do not identify deletable records.** Even metadata like object references or purpose IDs can be sensitive if individual-linkable, so query access and output storage still require control.

### 10.1. Do Not Turn an Arbitrary Age Cutoff Into a DELETE

Dangerous practice:

~~~sql
-- DO NOT RUN: anti-pattern example.
DELETE FROM booking_temp_exports
WHERE created_at < now() - interval '30 days';
~~~

Problems: `created_at` may not be the retention anchor; the table may hold active exports or holds; object-storage files remain undeleted; audits stay unrecorded. The SQL deletes metadata only without clearing files or copies.

### 10.2. Separate Candidate Selection From Execution

Safer design:

1. Load **active policy** per purpose and asset class.
2. Check `completed_at` or policy-defined lifecycle milestone.
3. Exclude open records, active dependencies, holds, or valid legal holds.
4. Persist a **versioned candidate set** and counts without payloads.
5. Data owners and stakeholders review reports and approve scope.
6. Run checkpointed, idempotent batch jobs.
7. Verify actual file/object deletions, indexes, caches, vendors, and recovery state.
8. Save evidence: `planned_count`, `completed_count`, errors, exceptions, verification runs.

In distributed systems, no single transaction spans databases, object stores, search indexes, and vendors. Use **multi-step workflows with retries and reconciliation** instead of assuming one SQL commit means data vanished everywhere.

## 11. Sample Per-Asset Review and Decision Record

The YAML below holds **hypothetical metadata**, zero real data. Policy names, intervals, and decisions must reflect approved review outcomes in real deployments.

~~~yaml
review_id: STORAGE-REVIEW-EXAMPLE-010
review_type: scheduled_storage_minimization
state: PENDING_APPROVAL
scope:
  asset_id: booking/temporary-customer-exports
  environment: production
  as_of: "2026-11-30"
  source_system: booking-exports-service

ownership:
  data_owner: booking-data-owner
  technical_owner: data-platform
  security_reviewer: security-data-protection
  legal_reviewer: privacy-legal-team

classification:
  level: CONFIDENTIAL
  categories:
    - PERSONAL_CONTACT
    - TRANSACTION_CONTEXT
  policy_version: CLASSIFICATION_V3

processing_context:
  original_purpose: fulfill_customer_export_request
  current_purpose_status: requires_validation
  approved_recipients:
    - customer-export-delivery-service

inventory:
  primary_storage: controlled-object-storage
  metadata_database: booking-export-metadata
  known_derivatives:
    - delivery-cache
    - short-lived-download-links
  backups:
    - export-storage-backup-policy
  external_copies: review_required

retention:
  policy_ref: CUSTOMER_EXPORT_LIFECYCLE_V2
  anchor: export_completed_at
  hold_check_required: true
  obligations_review_state: pending

proposed_action:
  type: DELETE_WHEN_ELIGIBLE
  candidate_count: not_yet_verified
  dry_run_required: true
  execution_requires_approval: true

controls:
  access_restricted_during_review: true
  no_payload_in_review_logs: true
  downstream_deletion_required: true
  restore_suppression_required: true

approvals:
  data_owner: pending
  security: pending
  privacy_legal: pending

evidence:
  inventory_ref: restricted-review-inventory-010
  candidate_manifest_ref: pending
  execution_job_ref: null
  verification_ref: null

next_review_trigger:
  - approvals_completed
  - inventory_or_lineage_updated
  - retention_policy_changed
~~~

Before obligations are verified, `DELETE_WHEN_ELIGIBLE` is solely a **proposal**, never authorizing automatic purges. `pending` must be treated as insufficient evidence.

### 11.1. Decision Records Should Be Separate From Data to Delete

Review records may need retention as **governance evidence** even after payloads are purged. Never include raw data copies inside them. Keep asset IDs, policy IDs, criteria, counts, approvers, and job outcomes under separate retention rather than creating another customer store.

## 12. Pseudocode: Planning Post-Review Deletion

~~~text
reviewExistingData(assetId, reviewDate):
    asset = inventory.getVerified(assetId)
    if asset is missing or asset.owner is missing:
        return pendingReview("UNKNOWN_ASSET_OR_OWNER")

    purpose = purposeRegistry.getCurrent(asset.purposeIds)
    retention = retentionRegistry.getEffective(asset.retentionPolicyRef)

    if purpose is uncertain or retention is missing:
        return pendingReview("PURPOSE_OR_RETENTION_NOT_VERIFIED")

    copies = lineage.getKnownCopiesAndDerivatives(asset.id)
    if copies.areIncomplete:
        return pendingReview("INCOMPLETE_LINEAGE")

    candidates = selectCandidatesWithoutPayload(
        asset = asset,
        timeAnchor = retention.approvedAnchor,
        eligibility = retention.conditions,
        reviewDate = reviewDate
    )

    candidates = excludeKnownActiveDependencies(candidates)
    candidates = excludeRecordsWithVerifiedHolds(candidates)

    proposal = buildProposal(
        assetId = asset.id,
        policyVersion = retention.version,
        eligibleReferences = candidates,
        affectedCopies = copies,
        plannedAction = "DELETE_OR_REDUCE"
    )

    if not governance.approvalsComplete(proposal):
        return pendingReview("AWAITING_APPROVAL", proposal.id)

    if not dryRunAndSafetyChecksPass(proposal):
        return blocked("EXECUTION_NOT_SAFE")

    execution = deletionCoordinator.runIdempotentBatches(proposal)
    verification = verifyAcrossManagedCopies(execution, copies)

    if not verification.complete:
        return partialWithOpenIssues(proposal, execution, verification)

    persistMetadataOnlyEvidence(proposal, execution, verification)
    return completed(proposal.id)
~~~

This **pseudocode illustrates decision sequencing**, not production-ready code. Real implementations must handle:

- Data mutations between candidate generation and deletion.
- Policy version shifts or legal holds issued mid-run.
- New records written to assets undergoing cleanup.
- Downstream outages or ambiguous responses.
- Differences between logical and physical deletion.
- Bounded retries, idempotency, and backup integrity.
- Accountability for copies held by users/partners outside managed systems.

**Never check holds solely at planning time.** Re-verify conditions **before each batch or equivalent safety boundary** to avoid deleting after a new hold issues.

## 13. Options to Reduce Existing Data Without Full Deletion

Reviews do not always end in DELETE. Many cases keep business utility while cutting detail.

### 13.1. Removing Unneeded Columns/Fields

An appointments table still serves customers, yet `identity_document_number` no longer has a purpose in routine bookings.

Approach:

1. Block **new collection** of that field in UI, APIs, SDKs, and webhooks.
2. Verify whether historical values carry specific retention duties.
3. Audit real usage and dependent consumers.
4. Transform or erase the field on eligible records.
5. Update schemas and remove code reading/writing the field.
6. Audit exports, warehouses, indexes, logs, and copies.
7. Update data catalogs and add tests preventing field reappearance.

### 13.2. Keeping Aggregates Instead of Granular Details

For example, a dashboard needs only **monthly appointment counts**. Instead of keeping CSVs with individual emails and timestamps, compute `month` and `completed_count`.

Still check **tiny groups, multi-dimensional slicing, or joinability** enabling inference. Aggregating does not guarantee anonymity; bucket grouping or viewer restrictions may be needed.

### 13.3. Pseudonymization and Masking

Where cross-session linkage is required without direct identifiers, consider pseudonymization or controlled references. Mapping tables, re-identification risks, purposes, and access still require governance.

**UI masking does not reduce stored data** while originals remain in databases. True storage minimization acts on stored sources or reduces storage locations per approved decisions.

### 13.4. Coarsening Geographic/Temporal Precision

If reports need regions, drop exact coordinates after deriving approved region codes. If weekly trends suffice, drop exact event timestamps once diagnostic windows close.

Balance aggregation utility, ongoing business need, and precision. Never apply irreversible transforms to data obligated to remain granular.

## 14. Backups, Snapshots, and Data Reappearance

Backups and snapshots are typically the hardest piece of storage minimization because recovery designs rarely support immediate per-record deletion.

Distinguish:

- **Primary deletion:** record removed from live serving stores.
- **Replica propagation:** did synchronous/async copies receive the change?
- **Backup expiration:** do old snapshots expire on approved rotation schedules?
- **Restore behavior:** when restoring an old backup, will deleted data return to service?
- **Cryptographic erasure:** if destroying keys, do any decryptable key copies remain?

Use a minimal **deletion ledger/tombstone** holding IDs and versions to replay deletion decisions upon restore. The ledger itself is governed data needing protection and retention; store no more personal data than necessary.

~~~mermaid
flowchart TD
    A["Approved deletion decision"] --> B["Purge primary store"]
    B --> C["Sync replicas / caches / indexes"]
    B --> D["Record minimal deletion reference"]
    D --> E["Backups remain within protection window"]
    E --> F{"Restore old backup?"}
    F -- "Yes" --> G["Replay deletion decisions + current permissions"]
    G --> H["Verify before opening access"]
    F -- "No" --> I["Backups expire per lifecycle"]
    H --> J["Reconcile and record evidence"]
    I --> J
~~~

**Never claim "completely erased from all copies"** while restorable backups remain unhandled per policy. Equally, do not assume every backup must be destroyed immediately; resolve requirements by context and applicable rules.

### 14.1. Object Versioning and Delete Markers

In versioned object stores, "delete object" often writes a **delete marker** leaving prior versions intact. Reviews must verify storage semantics, lifecycle rules, version-read permissions, and expiration mechanics.

**Lower billed storage or disappearance from UI listings does not prove all versions were erased.**

## 15. Logs, Caches, Exports, and Test Data

### 15.1. Over-Retained Logs and Telemetry

A field dropped from a database can linger in old logs, especially if request bodies, headers, SQL params, or exception messages were logged raw.

Reviews must assess:

- Whether event schemas carry unneeded data.
- Whether log stores, trace backends, collectors, buffers, and DLQs keep copies.
- Signal-specific retention rather than one blanket TTL across audits and app logs.
- Who can query, export, and share logs.
- Whether logging config changes **stopped writing** new data or merely masked dashboards.

If real credentials appear in logs, treat it as a **potential security incident**, check validity, and revoke/rotate per procedure. Deleting logs does not invalidate leaked tokens.

### 15.2. Caches and Temporary Copies

A cache with a TTL does not guarantee zero other copies exist. Check disk persistence, snapshots, message retries, temp files, and TTL-less keys. Do not just add a TTL to new writes while ignoring un-expiring legacy keys.

### 15.3. Non-Production and Test Data

Production dumps in staging/test still contain personal data or secrets despite being non-prod. Moving data to test **never lowers classification**.

During review:

1. Verify whether any mandatory need for production data exists.
2. Prefer **synthetic data** or verified minimized sets.
3. Audit permissions, accounts, logging, and CI artifacts in test environments.
4. Locate unused snapshots, DB branches, dump files, and test fixtures.
5. Ensure production data does not get re-copied automatically later.
6. Track copy deletion/expiration per policy.

### 15.4. Exports and External Recipients

When sending datasets to BI or support vendors, **source retention does not auto-apply at recipients** without contracts and enforcement. Review contract scope, responsibilities, exports, data reuse, deletion request flows, and recipient evidence.

Never say "vendor deleted it" merely because you revoked a share link on your own system.

## 16. AI, Search Indexes, and Derived Data

Even after minimizing a document store, old content can persist in:

- OCR text from PDFs/images.
- Audio or video transcripts.
- Search indexes and keyword caches.
- Chunks, embeddings, and vector databases.
- Training/evaluation datasets, notebooks, and model input logs.
- Prompt caches, response caches, saved outputs/summaries.

Notably, vectors are **not inherently anonymous** or incapable of leaking source info. Assess purpose, retrieval scope, permissions, inference risk, and linked metadata.

When reviewing existing data in AI pipelines:

1. Map lineage `source_id → derived_asset_id` with versions and transform types.
2. Check whether sources remain authorized for indexing/inference.
3. Audit **labels, permissions, and retention** at each derived form.
4. On source changes/deletions, propagate events to all scoped indexes, caches, and copies.
5. Verify post-deletion queries no longer return stale data; handle physical/backup copies separately.
6. For data used to train models, never claim a source delete cleanly purges influence from model parameters; assess architecture and practical limits.

**RAG retrieval must enforce permissions before injecting chunks into context**, yet good permissions do not replace deleting expired derived assets.

## 17. End-to-End Scenario: Booking Platform

**Hypothetical context:** A platform has `appointments`, `support_tickets`, logs, a warehouse, file exports, backups, and staging. Previously, forms collected birth dates and ID numbers. Routine bookings dropped those two fields, yet historical data remains.

A review uncovers:

| Location | Finding | Decision to Consider |
|---|---|---|
| `appointments` production | Two legacy columns hold data | Check which fields are deletable per record/purpose |
| `monthly_appointment_report` | Report still stores emails | Needs only month, status, counts; build minimal version |
| API logs | Some error logs hold raw requests | Stop new logging and handle old logs per policy |
| Staging DB | Production dump from past test | Replace with synthetic; assess deleting old copy |
| Support CSVs | Downloaded files lack clear owners | Identify recipients, purpose, retention, restrict access |
| Backups | Snapshots predate column removal | Review lifecycle/restore suppression |
| Search index | Holds extracted ticket text | Sync permissions, retention, deletion by lineage |
| BI vendor | Holds extract from prior period | Check contract, purpose, request copy handling |

### 17.1. Decisions Not to Rush

**Do not:** drop the two columns in production and declare the issue solved.

Why:

- Data may persist in backups and CSVs.
- Certain records may carry separate retention obligations needing verification.
- Legacy jobs or old mobile clients may keep sending those two fields.
- Vendors or indexes may still hold copies.
- Schema migrations do not purge data from existing files/snapshots.

**Better approach:** stop new ingestion, review retention conditions, build candidate sets, process approved scopes, and verify copies.

### 17.2. Example Rollout Plan

| Phase | Actions | Exit Criteria |
|---|---|---|
| **Contain** | Block old fields in APIs/SDKs and tighten permissions | Zero new data entering ingest/logs |
| **Inventory** | Measure prod, exports, BI, logs, backups, staging | Data map has owners and gaps identified |
| **Assess** | Data owners check purpose, legal checks duties, security assesses risk | KEEP/REDUCE/DELETE decisions per cohort |
| **Plan** | Dry runs, dependency checks, batching, retries, restore plan | Approvals and failure playbooks ready |
| **Execute** | Process primary and downstream; send vendor requests | Outcomes recorded per job/target |
| **Verify** | Verification queries, schema scans, API tests, backup reconciliation | Scope handled accurately; remainders transparent |
| **Prevent** | Add policies and tests for new fields/SDKs/vendors | No recurrence of excess data |

### 17.3. Note on Evidence and Risk

If a review discovers an overly broad export bucket, **address the live access risk and assess the event immediately** rather than waiting for month-end purges. Still, misconfigured permissions do not prove unauthorized access occurred; investigate and document unknowns honestly.

## 18. Testing Existing Data Review and Disposition Plans

A storage minimization plan can look great on paper yet fail across system boundaries. Test in controlled environments with synthetic data.

| Test | Scenario | Expected Result |
|---|---|---|
| **Missing owner** | Asset lacks a verified steward | PENDING_REVIEW; no auto-deletion |
| **Wrong purpose** | Copy used for unapproved purpose | Block continued use and escalate review |
| **Unclear retention** | No approved policy or anchor | Never guess day counts and auto-delete |
| **New legal hold** | Hold takes effect after dry run | Skip held records; recheck prior to execution |
| **Incomplete records** | Open orders/tickets | Do not delete merely due to record age |
| **Unupdated dependency** | Periodic job still reads old field | Review flags it instead of silently breaking features |
| **Legacy client schema** | Mobile app keeps sending dropped field | API rejects/omits logging the value |
| **Mutating candidate set** | New data or version changes before batch | Re-verify criteria instead of trusting stale lists |
| **Dry run** | Run candidate report | Zero data mutations; metadata and counts only |
| **Execution permissions** | Account lacks purge privileges | Denied and audited |
| **Mid-batch failure** | Job halts partway through records | Idempotent retry; reports PARTIAL status |
| **Database + object** | Metadata delete succeeds, object fails | Not marked COMPLETE; retries/reconciles |
| **Search index** | Source deleted without updating index | Detects and handles still-searchable content |
| **Cache** | Cache entry not yet expired | Invalidation/handling per approved scope |
| **Object versioning** | Current object gone, prior versions remain | Reports unhandled items; never claims full erasure |
| **Backup restore** | Restores old snapshot with deleted data | Replays deletions and permissions before serving |
| **Raw logs** | Dropped field persists in error logs | Stops new writes; handles legacy logs per policy |
| **Vendor** | Recipient fails to confirm processing | Stays OPEN/ESCALATE; never marked done |
| **Staging** | Pipeline recreates production dump | Tests detect and block policy-violating copies |
| **AI index** | Document deleted while chunks remain retrievable | Excluded from retrieval; index/cache cleanup tracked |
| **Tiny aggregate** | Report group has one individual | Inference risk evaluated prior to downgrading |
| **Evidence** | Reviewer inspects job report | Metadata, counts, exceptions only; zero payload leaks |
| **Auditing** | Policy changes mid-review | Versioned and approved; jobs do not silently adopt new rules |
| **Resurrected data** | Replication/restore spawns old copy | Monitoring catches and remediates reappearance |

### 18.1. Useful Operational Metrics

- Share of existing assets with **owner, classification, purpose, retention, and lineage**.
- Count of assets lacking clear purpose, owner, or time anchor.
- Age distribution by purpose group and lifecycle state.
- Count/percentage of eligible records or bytes handled **per approved policy**.
- Count of KEEP decisions with concrete rationales and review dates—not "just in case."
- Count of exports, caches, and test copies lacking retention rules.
- Failed/overdue purge batches, remediation times, and verification backlogs.
- Confirmed downstream deletion rate across search, caches, and vendors.
- Expired backups violating lifecycles and post-restore resurrection incidents.
- Rate of legacy fields blocked from new ingest in APIs/SDKs.
- Sensitive findings detected in logs, staging, and unmanaged stores.
- Share of reviews with complete decisions, approvers, and evidence.

**Never use "TB deleted" as the sole metric.** Deleting essential data or violating obligations causes major harm, whereas blocking a sensitive field at ingest can yield far greater protection.

## 19. Common Mistakes

1. **Treating reviews as age-based cleanup.** Ignores purposes, obligations, and business state.
2. **Using last access as the sole criterion.** Rarely read data may still be validly required.
3. **Scanning only primary databases.** Forgets exports, logs, caches, backups, vendors, indexes, and tests.
4. **Not separating originals from derivatives.** Unclear where source deletions must propagate.
5. **Moving to cold storage and claiming minimized.** Data persists and still needs policy.
6. **Assuming encryption justifies excess data.** Encryption lowers exposure; it creates no purpose.
7. **Deleting without obligation reviews.** Risks destroying records under preservation duties.
8. **Keeping everything indefinitely "for potential disputes."** Lacks scope, authority, and exception review deadlines.
9. **Ignoring versioned backups.** Delete markers rarely purge prior versions.
10. **Ungoverned restores.** Deleted data returns after recovery.
11. **Assuming current schemas describe all legacy data.** Dumps and snapshots hold dropped columns.
12. **Deleting metadata before planning object cleanup.** Loses references needed to purge files.
13. **Missing retries/checkpoints.** Partial jobs falsely report completion.
14. **Ignoring vendors.** Revoking share links leaves recipient copies untouched.
15. **Putting raw payloads in review records.** Spawns yet another sensitive store.
16. **Equating pseudonymization with anonymity.** Remains linkable and re-identifiable.
17. **Forgetting analytics differs from original purposes.** Reusing history without evaluation.
18. **Skipping AI/RAG indexes and caches.** Content stays retrievable after source deletion.
19. **Purging without stopping new ingestion.** Deleted data keeps getting rewritten.
20. **Ownerless derived data.** Nobody has authority to decide keep vs. delete.
21. **Closing reviews prematurely.** Leaves unhandled copies or missing evidence.
22. **No regression tests after SDK/schema updates.** Removed fields silently return.

## 20. Practice Exercise: Reviewing an Existing Data Estate

**Context:** A booking platform uses Spring Boot, PostgreSQL, object storage, Redis, a message broker, a data warehouse, observability tools, backups, and staging. In prior years, the app collected birth dates, ID numbers, and free-text notes. After form minimization, most new flows no longer accept those fields.

Engineering surveys the estate and records a **hypothetical situation**:

- The `appointments` table still holds birth dates and ID numbers in legacy rows.
- A monthly BI report still retains individual emails though dashboards use only counts.
- Redis and retry queues hold entries lacking clear TTLs.
- Export buckets contain CSVs previously sent to partners.
- Staging DB was created from a production dump.
- Old-version error traces contain request bodies.
- Immutable backups hold pre-schema-change snapshots.
- Search and vector indexes hold extracted ticket content.
- Certain records may carry retention duties, yet responsible teams have not concluded.

### Tasks

1. Build a **data inventory** per asset: owner, purpose, classification, storage, origin, copies, and time anchor.
2. Map flows from API/DB through logs, caches, queues, warehouse, exports, vendors, staging, indexes, and backups.
3. Distinguish assets with active operational purposes, aggregate-only assets, unneeded copies, and assets lacking sufficient decision basis.
4. Design a **review checklist** covering purpose, usage, retention, obligations, legal holds, and access controls.
5. Select preliminary KEEP/RESTRICT/REDUCE/AGGREGATE/ARCHIVE/DELETE/ESCALATE actions per group with rationales and conditions.
6. Write a YAML review record for an export containing `review_id`, `asset_id`, `owner`, `retention_policy_ref`, `candidate_action`, `approvals`, `evidence_refs`, and `verification`.
7. Design a metadata- and count-only **dry run**; explain why an age-based query is insufficient for DELETE.
8. Plan checkpointed batch deletion/migration with restricted execution privileges, idempotent retries, and fitting rollbacks.
9. Describe controls preventing deleted data from returning when restoring old snapshots.
10. Explain how to verify copies at vendors, object version histories, logs, staging, search, and vector indexes.
11. Design at least ten tests covering new holds, active dependencies, partial purges, legacy client schemas, backup restores, unconfirmed vendors, and AI retrieval.
12. Propose KPIs measuring owner/retention coverage, overdue backlogs, lineage coverage, purge failures, and data reappearance.

**Suggested solution approach:** First stop collecting unneeded fields in UI/APIs/SDKs and stop logging raw payloads. Never bulk-delete before verifying obligations, owners, or retention triggers. BI reporting can shift to aggregates after checking small-group inference risks. Staging should switch to synthetic data. For exports, identify recipients, file objects, versions, and deletion milestones. Backups need lifecycle protection and post-restore deletion reapplication. For AI indexes, purge scoped chunks, vectors, and caches rather than just source documents.

**Remember:** *Existing data review* is the process of reconciling **actually stored data** against **valid remaining purposes, necessity, retention duties, classification, permissions, and deadlines** to reach evidence-backed decisions. Storage minimization does not mean deleting all old records or pushing them to archives; it can mean dropping fields, aggregating, restricting, or scoped deletion. Only when copies, verification, restores, and recurrence are governed does a storage minimization decision hold operational value.
