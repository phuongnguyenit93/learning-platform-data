# Database Copy Review: Reviewing, Approving, and Verifying Database Copies

## Learning Objectives

After this lesson, learners can:

1. Explain **Database copy review** and distinguish it from backup health checks, replication monitoring, data classification, access reviews, and deletion verification.
2. Inventory **physical/logical replicas, full/incremental backups, snapshots, point-in-time recovery (PITR), WALs/binlogs, CDC streams, SQL dumps, database clones, data warehouses, caches, search indexes, exports, temp tables, test fixtures, and provider-held copies**.
3. Characterize every copy by **purpose, data owner, source lineage, tenant/field/row scope, sensitivity labels, recipients, environment, key/IAM policies, retention triggers, deletion methods, and review status**.
4. Design **pre-copy review gates, periodic reviews, and change-driven reviews** yielding `APPROVED_SCOPED`, `REJECTED`, `NEEDS_REVIEW`, `EXPIRED`, `HOLD`, and `UNKNOWN` decisions.
5. Apply **data minimization**, source filtering, masked/synthetic datasets, and scoped token mappings while preserving referential integrity needed for testing.
6. Assess risks including **cross-tenant exposure, leaked DB credentials, open snapshots, SQL exports, logging/trace artifacts, unmanaged replicas, duplicate copies, non-production clones, and external recipients**.
7. Distinguish **logical deletes, copy teardowns, physical erasure, key revocation, backup expiries, object version cleanups, and restore reconciliation**, reporting strictly within verified scope.
8. Express reviews and lifecycles using **SQL metadata/lineage, YAML policies, Spring Boot-style pseudocode, Mermaid, and Gherkin**.
9. Build **positive/negative test matrices** catching orphan copies, schema drift, stale privileges, resurrected deletions, retention resets, and unauthorized egress.
10. Design **minimal audit evidence, metrics, incident response, runbooks, and checklists** for cross-environment database copy governance.

> **Core principle:** A database copy is never safe simply because it sits in staging or uses encryption. Reviews must answer **why copying is necessary, what bytes reside inside, who can access it, which derived copies spawn downstream, when and how it expires, and what exact claims carry proof**. For unneeded data, the strongest control is not copying it at all.

This lesson belongs to the **Database** chapter of `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. The module builds classification and minimization policies grounded in inventories, sensitivity labels, processing purposes, and sharing bounds while enforcing masking, collection limits, retention, deletion, and log/backup/test-copy protection across the lifecycle.

**Scope note:** Durations, roles, policies, SQL statements, and APIs below are illustrative. Actual deletion rights, retention rules, legal holds, provider assurances, and data protection standards depend on data types, frameworks, contracts, organization policies, and backend capabilities. Never assume one erasure mechanism or universal day count fits all databases.

## 1. What Is Database Copy Review?

**Database copy review** is the discipline of identifying, classifying, validating purpose against, and verifying database copies to govern under what conditions a copy may be **created, kept, queried, shared, transformed, retained, restored, or erased**.

Effective reviews check far more than whether snapshots succeed or backups restore. They verify **data necessity, source-to-copy lineage, privacy/security controls, live access paths, and end-of-life disposition**.

### 1.1. Opening Review Questions

~~~text
What purpose does this copy serve?
Why won't synthetic data or a tighter subset work?
Which source, point in time, schema, tenant, and fields are included?
Which sensitivity labels propagate to the copy?
Who approved it, and who can actually read it?
Which account, region, and provider host the copy?
Do downstream search indexes, logs, CDC, caches, or exports spawn from it?
When does it expire, and do active holds apply?
Who deletes it, by what mechanism, and to what verification standard?
On restore or replay, could erased records or revoked roles resurrect?
~~~

### 1.2. Copies Include Derived Representations

CDC streams carrying mutations, search indexes storing chunks, materialized views, warehouse extracts, and pseudonymized test sets often remain linkable to subjects. Reviews must examine **actual content and disclosure risk**, not merely `.sql` files or DB instances.

### 1.3. Copy Review Is a Continuous Lifecycle

~~~mermaid
flowchart LR
    A["Propose copy"] --> B["Necessity and scope review"]
    B --> C["Approval or rejection"]
    C --> D["Create/transform in controlled boundary"]
    D --> E["Verify copy and access"]
    E --> F["Approved use and monitoring"]
    F --> G["Periodic/change-driven review"]
    G --> F
    G --> H["Expire, restrict or preserve"]
    H --> I["Delete/reconcile and verify"]
~~~

### 1.4. Policies Differ from Enforcement

A document stating "no raw production in staging" does not prove staging is clean. Passing backup jobs never prove snapshot IAM and retention are sound. Reviews demand **configs, runtime execution traces, readbacks, tests, and gap tracking**.

## 2. Why Database Copies Pose Distinct Risks

Databases concentrate **millions of records and mixed sensitivity classes**; one full backup carries a far larger blast radius than a single API payload. Keys, relationships, time series, and histories frequently enable re-identification even after stripping emails.

### 2.1. Copying for Availability Widens Exposure

Replicas and snapshots boost resilience and read throughput while adding places to read or leak data. Evaluate **source and destination access independently** rather than letting production roles spill everywhere.

### 2.2. Backups Retain Previously Erased Records

Snapshots predating deletions hold historical states. Unreconciled restores reintroduce deleted users and revoked privileges.

### 2.3. Copy Jobs Frequently Outrank End-User Privileges

Customer endpoints enforce single-user views while export jobs running as `DB owner` read across all tenants. Audit **workload credentials and query scopes**, not solely HTTP routes.

### 2.4. Copies Proliferate Outside Database Engines

SQL dumps in buckets, ETL staging CSVs, notebooks, CI artifacts, ticket attachments, and vendor diagnostic bundles are all database-derived copies.

### 2.5. Active Pipelines Regenerate Cleaned Copies

CDC, replication, and scheduled jobs **re-populate downstream stores** after one-off cleanups. Reviews must inspect upstream producers and future ingestion too.

## 3. How Copy Review Differs from Adjacent Processes

| Activity | Primary Focus | What It Misses |
| --- | --- | --- |
| Backup health checks | Do backups run on schedule and restore? | Necessity, access, fields, export sprawl |
| Data classification | How sensitive is each asset? | Who currently holds copies and when they expire |
| Access reviews | Which principals hold permissions? | Data necessity, backup chains, purpose drift |
| DLP scanning | Are PII/secret patterns detected? | Misses linkable quasi-IDs and unknown formats |
| Replication checks | Lag and availability health? | Residency, purpose, and retention |
| Retention reviews | How long should classes stay? | Complete copy inventories and live ACLs |
| Deletion verification | Were targets erased in scope? | Whether the copy should have existed at all |
| DR drills | RTO/RPO and recovery success? | Preventing old data/roles from resurrecting |
| **Database copy review** | Is every copy needed, justified, secured, and governed across its lifecycle? | Synthesizes evidence across all layers above |

### 3.1. Individual Checks Remain Necessary Yet Incomplete

A DR drill hitting 100% RTO still leaks if it restores erased customer profiles. Zero DLP alerts still miss raw free text, object metadata, and joinable IDs.

### 3.2. Never Review Only Once at Creation

Schemas, purposes, owners, IAM, cloud regions, retention rules, and user restrictions evolve continuously. Enforce **pre-creation, periodic, change-triggered, and teardown reviews**.

## 4. Database Copy Taxonomy to Inventory

| Copy Type | Mechanism | Primary Review Focus |
| --- | --- | --- |
| Synchronous replica | Replicates writes synchronously | Tenancy, IAM, region, failover |
| Asynchronous replica | Eventually consistent sync | Stale reads; revoke/deletion lag |
| Read replica | Serves read traffic | Reader roles, raw `SELECT`, BI usage |
| Full backup | Complete point-in-time copy | Horizon, keys, restore ACLs |
| Incremental/differential backup | Deltas from prior backups | Chain dependencies, purge order |
| WAL/binlog/redo archives | Transaction replay logs | Before-images, PII, PITR horizons |
| Snapshots/volume clones | Block/storage snapshots | Hidden files/secrets, parent ties |
| Logical dumps | SQL/CSV/JSON exports | Field/row scope, targets, encryption |
| Database clones | Instance/schema duplicates | Live credentials, triggers, cron jobs |
| CDC streams | Row-level change feeds | Topics, DLQs, consumers, deletes |
| ETL/ELT staging | Intermediate job tables | Uncleaned raw temps, error artifacts |
| Materialized views | Persisted query outputs | Sensitive joins, refresh/deletion lag |
| Search indexes | Text/metadata indexes | Document ACLs, stale erased records |
| Caches | Derived hot keys/values | TTLs, invalidation, tenant keys |
| Analytics warehouses | Curated/extracted datasets | Secondary purposes, aggregates |
| AI/vector stores | Embeddings and chunks | Membership inference, linkability, revokes |
| Query output files | CSV/Excel exports | Recipients, hidden columns/tabs |
| CI/test fixtures | Test data | Synthetic vs. prod-derived hygiene |
| Support diagnostics | Dumps, logs, screenshots | New external recipients, short TTLs |
| Cross-provider DR | Offsite replication | Transfer rules, contracts, residency |
| Client downloads | Local user files | Outside server erasure control |

### 4.1. Physical vs. Logical Copies

**Physical** snapshots/volumes mirror raw storage pages, system catalogs, credentials/configs, and unvacuumed fragments depending on engine. **Logical** exports select subsets while risking leaks under flawed queries.

### 4.2. Snapshots Are Not Automatically Sanitized

Storage clones copy broad state indiscriminately; assume full sensitivity persists until verified transformation and testing prove otherwise.

### 4.3. Derived and Aggregate Copies Still Warrant Review

Tables omitting emails yet keeping millisecond timestamps and `orderRef`s stay linkable. Single-record aggregate buckets disclose individuals. Never label derived sets `PUBLIC` automatically.

## 5. Establish Purpose and Necessity Before Copying

### 5.1. Purposes Must Be Concrete

Valid candidate purposes include:
- Availability and read scaling.
- Disaster recovery / PITR.
- Schema migration compatibility checks.
- Reproducing an identified bug.
- BI reporting over approved dimensions.
- Authorized fraud case investigations.
- Preserving compliance evidence.
- Vendor support via safe minimal reproducers.

"Just in case," "developers want to explore," and "extra backup" never justify **full raw production clones**.

### 5.2. Necessity Matrix

| Need | Feasible Minimal Form | Assessment |
| --- | --- | --- |
| Test API contracts | Synthetic DTO fixtures | Zero production data needed |
| Test migration FKs | Generated relational graph | Synthetic-first |
| Benchmark query latency | Synthetic scale/skew data | Zero raw contacts needed |
| Reproduce rare bug | Narrow approved sanitized sample | Scoped exception |
| Restore production outage | Policy-governed DR backup | Justified full copy, tight IAM |
| Audit fraud actions | Scoped minimal audit records | Avoid exporting full profiles |
| Track product KPIs | Approved aggregates | Exclude raw PII unless essential |
| Investigate incident | Case-scoped forensic vault | Separated holds and access |
| Train/retrain AI | Governed approved training corpus | Independent purpose; never default |
| Vendor integration tests | Fake identities/sandboxes | Never share live secrets |

### 5.3. Escalate Complexity Only When Necessary

1. Generate synthetic data.
2. Use approved views, projections, or aggregates.
3. Extract narrow reviewed row/field/tenant samples.
4. Mask/pseudonymize inside trusted source boundaries.
5. Approve full raw copies solely under strict justification and isolation.

### 5.4. Copy Size Does Not Reduce Sensitivity

Twenty real rows containing a rare medical flag or live token carry higher risk than millions of synthetic metric rows. Judge sensitivity by **content, linkability, recipients, and purpose**, not row count.

### 5.5. Never Treat DR Backups as Default BI Feeds

Recovery backups carry DR authority—not analytics, ML training, or debugging consent. Reusing backups constitutes a **brand-new processing purpose** demanding independent review.

## 6. Decision Authority and Role Accountability

### 6.1. Governance Roles

| Role | Responsibility |
| --- | --- |
| Data owner | Approves necessity, sensitivity, and permitted uses |
| DB/platform owner | Engineers backups, replication, ACLs, lifecycles |
| Privacy/security reviewer | Assesses fields, access, disclosure risk, exceptions |
| Application owner | Defines business flows, schemas, ownership |
| Backup/DR owner | Manages recovery copies, restores, WORM scopes |
| Analytics/AI owner | Governs derived datasets, consumers, purposes |
| Vendor/processor owner | Tracks contracts, regions, subprocessors, provider copies |
| Copy requester | Documents use case, scope, duration, expected output |
| Copy operator | Executes within authorization; never self-grants |
| Reviewer/auditor | Verifies scoped evidence and states limitations |
| Retention/deletion worker | Executes policy-scoped purges without blanket raw `SELECT` |

### 6.2. Separation of Duties (SoD)

Requesters must never self-approve broad extracts and grant themselves `READ_ALL`. DBAs managing infrastructure do not hold open authorization to export customer records.

### 6.3. Creating Copies Differs from Reading Them

Backup services may need snapshot creation rights without decryption, download, or arbitrary-account restore permissions. Separate **`CREATE_BACKUP`, `RESTORE`, `QUERY`, `EXPORT`, `SHARE`, `DELETE`, and `APPROVE_HOLD`**.

### 6.4. Emergency Exceptions

Urgent incidents may use emergency paths featuring verified authority, tight scopes, temporary isolation, and mandatory post-incident review—never blank-check laptop dumps.

### 6.5. Cloud Provider Boundaries

When managed DBs maintain internal snapshots, verify provider controls through official service documentation and contracts. Customer-side teams cannot truthfully assert providers physically wiped internal provider media without direct proof.

## 7. Threat Model and Trust Boundaries

### 7.1. Actors to Model

- Authenticated app users (with or without record ownership).
- Developers, DBAs, support staff, and data scientists.
- CI/CD runners and deployment automation.
- Attackers holding leaked credentials or URLs.
- Over-privileged internal admins.
- Cloud provider operators and subprocessors.
- Tools, AI agents, and background workers.
- External export recipients.

### 7.2. Threat Architecture

~~~mermaid
flowchart TD
    P["Production primary DB"] --> A["Approved copy controller"]
    A --> T["Trusted transform/field minimization"]
    T --> D["Destination with scoped IAM"]
    P --> R["Replica / backup / PITR"]
    P --> C["CDC / ETL / warehouse"]
    D --> X["Downstream logs, exports and test artifacts"]
    R --> L["Copy inventory and lifecycle"]
    C --> L
    X --> L
    D --> L
    L --> V["Review, retention, deletion, restore reconciliation"]
    Q["Requesting actor"] --> G["Identity, purpose and resource gate"]
    G --> A
~~~

### 7.3. Non-Malicious Operational Hazards

Copies linger past TTL after owners leave teams; lagging replicas serve revoked records; test restores email live customers; BI extracts drop tenant predicates; restores revive revoked roles. Reviews target **routine operational errors**, not solely hackers.

### 7.4. Enforce Trust Boundaries Pre-Copy

Pulling raw data to developer laptops before masking violates boundaries at copy time. Transform **inside trusted domains** ahead of untrusted targets—and classify DR backups at source sensitivity.

### 7.5. Target Environments Have Egress Boundaries Too

Sanitized staging DBs remain hazardous if staging permits open internet egress, reuses live API keys, ships verbose logs globally, mounts public buckets, or connects autonomous AI agents with export tools.

## 8. Building Copy Graphs and Source Lineage

### 8.1. Every Node Captures Full Governance Metadata

~~~text
copy_reference
source_asset_reference
source_version_or_snapshot_reference
copy_type
purpose_reference
data_owner_reference
approved_tenant_record_field_scope
data_categories_and_labels
environment_and_region
creation_time
retention_policy_ref
deletion_state
approval_reference
recipient_or_provider_ref
access_control_ref
evidence_state
~~~

### 8.2. Copies Spawn Cascades of Child Copies

Production → read replica → ETL extract → warehouse → BI export → analyst laptop. Deleting primary records leaves every downstream child untouched unless orchestrated explicitly.

### 8.3. Source-to-Derivative Lineage

Map sources to copies/derivatives cleanly without embedding raw personal identifiers in lineage registries. Protect lineage metadata itself since relationships remain linkable.

### 8.4. Recording Unknown Provider Copies

When providers maintain uninspectable internal backups, record explicit nodes flagged **`PROVIDER_ATTESTED` or `UNVERIFIED`** with owners and follow-up tasks—never mark `NONE` just because dashboards omit them.

### 8.5. Track Graph Topology Changes

Adding replicas, backups, search indexes, CDC topics, analytics/AI pipelines, or new exports modifies the copy graph and triggers immediate review rather than waiting for annual cycles.

## 9. Classifying Copies by Schema, Field, and Record

### 9.1. Mixed Classes at the Source

~~~yaml
classification_catalog_example:
  order_id:
    label: INTERNAL_LINKABLE
  customer_email:
    label: RESTRICTED_PERSONAL
  delivery_address:
    label: RESTRICTED_PERSONAL
  payment_secret:
    label: SECRET
  support_note:
    label: UNSTRUCTURED_REVIEW
  status_code:
    label: INTERNAL
~~~

Taxonomy shown is illustrative; align to your organization's catalog.

### 9.2. Prevent Automatic Label Downgrades

Full snapshots inherit source sensitivity. Sanitized subsets may reclassify after formal review—yet **never treat subsets as anonymous** simply because emails dropped while IDs/timestamps/locations remain joinable.

### 9.3. Column Scope vs. Row Scope

An `orders` row may hold `INTERNAL` status beside `RESTRICTED` email, yet row association with specific customers/tenants keeps **tenant/row authorization** critical even on narrow projections.

### 9.4. Nested and Unstructured Content

JSONB, XML, `TEXT` notes, BLOBs, attachments, archived payloads, and SQL comments hide sensitive facts invisible to column-name classifiers.

### 9.5. Unknown Fields During Schema Drift

Adding `customerTaxId` or `rawDeviceToken` sweeps straight into `SELECT *` ETL copies unless pipelines **fail closed or hold for review** on unapproved fields.

### 9.6. Operational Metadata Remains Sensitive

Object paths, WAL refs, tx IDs, SQL bind logs, and deletion mapping tables still link subjects to sources—classify, lock down, and set retention for them too.

## 10. Pre-Copy Review Gate: Before Any Copy Exists

### 10.1. Decision Flow

~~~mermaid
flowchart TD
    A["Copy request and named purpose"] --> B["Verify requester/owner and approved use"]
    B --> C["Inventory source fields, rows, tenants and lineage"]
    C --> D{"Synthetic or smaller derived data sufficient?"}
    D -- "Yes" --> E["Use synthetic/projection/aggregate"]
    D -- "No" --> F["Scoped protected extraction"]
    E --> G["Classification and recipient review"]
    F --> G
    G --> H["IAM, region, key, retention, restore and cleanup"]
    H --> I{"Approval and controls complete?"}
    I -- "No/unknown critical" --> X["Deny/defer with owner"]
    I -- "Yes" --> J["Copy with safe provenance and job ID"]
    J --> K["Privacy + fidelity validation"]
    K --> L["Enable approved use; schedule review"]
~~~

### 10.2. Request Contract

~~~text
requester_identity
business_purpose
data_owner
source_asset
desired_copy_type
approved_data_categories
tenant_and_record_selector
field_allowlist
destination_environment
recipient_and_access_roles
proposed_duration_or_expiry_trigger
transformation_policy
backup_and_restore_plan
review_due
approvals
verification_criteria
~~~

### 10.3. Bind Approvals Strictly to Scope

Approving a migration copy never grants AI training, laptop downloads, or BI vendor sharing rights.

### 10.4. Decision Tiers

- **`REJECTED`:** forbidden raw secrets, barred destinations, or blatantly off-purpose extraction.
- **`NEEDS_REVIEW`:** schema changes, unknown fields, missing contracts or backup retention plans.
- **`APPROVED_SCOPED`:** verified owner, contract, fields, records, controls, and lifecycles.
- **`EXCEPTION_WITH_CONTROLS`:** time-boxed authority approval with explicit compensating controls.

### 10.5. Reject Missing Evidence

A vague `"staging test data"` note fails review—withhold raw extraction until tenant filters, fields, ACLs, retention, and provider backup implications are documented.

## 11. Periodic and Change-Driven Reviews

### 11.1. Conditions Invalidating Existing Copies

Valid copies drift out of compliance when:
- Project purposes wrap up.
- Data owners leave or vacate roles.
- Source schemas add sensitive fields.
- Tenant or dataset volume expands.
- IAM permissions broaden or staff offboard.
- Staging environments connect to external APIs.
- Retention or backup policies shift.
- Erasure, restriction, or legal hold requests arrive.
- Cloud providers alter regions or service features.
- Copies feed subsequent AI/analytics exports.

### 11.2. Review Verdicts

| Verdict | Meaning | Next Action |
| --- | --- | --- |
| `APPROVED_SCOPED` | Matches purpose, fields, roles, and lifecycle | Continue strictly in scope |
| `APPROVED_WITH_CONDITIONS` | Requires time-bound remediations | Track obligations and deadlines |
| `NEEDS_REVIEW` | Lacks evidence or approvals | Restrict use; resolve gaps |
| `REJECTED` | Unjustified or unacceptable risk | Block creation / stop use |
| `EXPIRED` | Purpose or retention ended | Restrict access and clean up |
| `PRESERVED_UNDER_HOLD` | Active scoped hold applies | Block normal use; track hold |
| `QUARANTINED` | Uncertain safety or policy breach | Cut access/egress; investigate |
| `DELETION_PENDING` | Per-target purges running | Do not report complete |
| `VERIFIED_DELETED_WITH_SCOPE` | Passed defined verification | Retain safe proof |
| `UNKNOWN` | Missing destination or execution visibility | Escalate; never assume clean |

### 11.3. Reviews Trigger on Change, Not Solely Calendars

`review_due_at` catches gradual rot, yet manual raw exports or cloud region changes demand immediate change-triggered review rather than waiting months.

### 11.4. Avoid Rubber-Stamp Reviews

Reviewers must verify field versions, classifications, live IAM grants, backup/restore impact, and lifecycle job telemetry—not merely a screenshot showing "DB up."

### 11.5. Never Auto-Renew Unreviewed Copies Forever

Overdue reviews must trigger access locks, quarantine, or time-boxed exceptions proportionate to risk—never silent infinite extensions just because owners ignored reminders.

## 12. Reviewing Physical and Read Replicas

### 12.1. Replicas Typically Mirror Everything

Reporting read replicas normally duplicate almost every primary row and table—including columns reports never need. Replicas are not inherently minimized projections.

### 12.2. Verification Checkpoints

- Primary source and replica endpoints.
- Regions/accounts, encryption, and KMS key custody.
- Replication accounts and reader roles.
- Replication mode, lag, and conflict rules.
- Tenant isolation and cross-account shares.
- Automated replica snapshots and backups.
- Query and bulk export grants.
- Future-table/future-column schema defaults.
- `DELETE` and processing restriction propagation.
- Failover/switchover and restore behavior.

### 12.3. Read Scaling Differs from Unrestricted Analytics

Use narrow aggregate views or curated stores instead of pointing analysts straight at full physical replicas. Read-only endpoints **never prevent `SELECT`/export exfiltration**.

### 12.4. Replica Lag and Erased Records

Async replicas briefly return deleted rows. Latency-tolerant views work fine, whereas restricted records require current denylists/tombstones or primary gates rather than trusting lagging standbys.

### 12.5. Failover Impact

Promotions turn standbys into writers—potentially exposing stale role configs or cross-region routes. Include **DR/failover security gates** validating post-promotion permissions.

### 12.6. Replica Deletion != Backup Deletion

Replication syncs primary edits forward while replica snapshots and WAL archives keep separate horizons—inventory both independently.

## 13. Full, Incremental, and Differential Backups

### 13.1. Understanding Multi-Generation Chains

Recovery strategies pair periodic full snapshots with incremental/differential deltas. Restoring time T often depends on intact chains of blocks and WAL files.

### 13.2. Backup Chain Inventory Model

~~~text
BackupSet
  base_full_backup_ref
  incremental_or_diff_refs
  required_wal_or_log_segments
  snapshot_time_range
  encryption_and_key_ref
  region/zone/account
  owner/restore_principal
  expiry_policy
  active_hold
  restore_test_reference
~~~

### 13.3. Never Recklessly Delete Chain Segments

Blindly deleting an older full backup holding an erased record breaks all dependent incrementals. Enforce governed lifecycles, block normal serving, and reconcile restores rather than promising unsupported per-row physical backup edits.

### 13.4. Backups Are Not Default Dev Seeds

DR backups carry live PII and system credentials. Restoring into dev/test introduces a new purpose/recipient demanding copy review, sanitization, and isolation.

### 13.5. Encryption and Key Scope

Check whether backup KMS keys differ from primary, who can decrypt/restore, and how long recovery keys persist. Customer-managed keys never prevent plaintext leaks once restored cleanly.

### 13.6. Chain-Aware Retention

Base backups must outlive dependent incrementals until chain expiry rolls forward. Model exact recovery dependencies instead of deleting files blindly by timestamp.

## 14. WALs, Binlogs, Transaction Logs, and PITR

### 14.1. Transaction Logs Hold Real Data Changes

WALs, binlogs, and redo logs store mutations, row images, and sensitive metadata for recovery and replication—never treat them as benign "system scratch files."

### 14.2. PITR Windows Extend Historical Exposure

Widening PITR windows enables restoring deleted records further back in time.

### 14.3. Core Review Questions

- Where do WAL/binlog archives land?
- How long do PITR horizons stay open?
- Do archives replicate cross-region or across providers?
- Who holds privileges to replay or decode logs?
- Can erased records be reconstructed from archives?
- Did apps mistakenly store secrets/tokens inside logged rows?
- Who verifies backup-chain retirement preserves DR SLAs?

### 14.4. Restore Gates Go Beyond Deleting One Row

Pre-deletion restores bring back revoked credentials and privileges alongside rows—reconcile current deletion ledgers and rotate secrets/roles prior to serving.

### 14.5. Logical Expiration vs. Physical Segments

SQL `DELETE` leaves archived WAL bytes untouched on disk. Track PITR lifecycles independently rather than treating `SELECT` 404s as physical media erasure.

## 15. CDC, Event Streams, and Copy Lineage

### 15.1. CDC Spawns Broad Copy Trees

CDC connectors stream WAL/snapshot changes into Kafka brokers, warehouses, search indexes, and external SaaS tools.

~~~mermaid
flowchart LR
    P["Primary DB"] --> C["CDC connector"]
    C --> B[("Broker topic")]
    B --> W[("Warehouse")]
    B --> S[("Search index")]
    B --> A["AI / analytics pipeline"]
    B --> D[("DLQ / retry")]
    W --> R["Copy review and lifecycle"]
    S --> R
    A --> R
    D --> R
~~~

### 15.2. Sensitive Fields Inside CDC Payloads

CDC payloads frequently embed whole rows, before/after images, and raw keys. Project strictly required columns ahead of untrusted consumers and bound broker retention.

### 15.3. Propagate Delete Events Reliably

Tombstones/`DELETE` messages must reach all sinks. Verify consumer idempotency, DLQs, retries, and replays so caches/indexes never cling to deleted rows.

### 15.4. Historical Topic Replays

Replaying old Kafka topics to bootstrap new search indexes resurrects erased users. Consumers must check **current restriction/deletion ledgers and generations** rather than replaying historical streams blindly.

### 15.5. Initial Snapshot Bootstraps

CDC onboarding normally runs a full table snapshot first—treat bootstrap scans as high-volume copies needing explicit authorization, classifications, and temp cleanup.

### 15.6. Data Contract Drift

New sensitive columns silently enter raw CDC streams unless schema registries and field allowlists reject or hold unreviewed additions.

## 16. Logical Dumps and SQL/CSV/JSON Exports

### 16.1. Dumps Routinely Overshoot Requirements

Logical dumps capture tables, UDFs, metadata, users, and embedded secrets depending on flags, while `SELECT` scripts frequently slip into wildcards.

### 16.2. Approved Fieldset Example

~~~sql
-- Illustrative approved projection; parameters must be trusted.
SELECT
    o.order_reference,
    o.order_status,
    o.product_group
FROM orders o
WHERE o.tenant_reference = :approved_tenant
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end;
~~~

**Caution:** `order_reference`, `product_group`, and timestamps stay linkable; never declare them anonymous automatically. Aggregate whenever counts suffice.

### 16.3. Avoid `SELECT *`

~~~sql
-- Anti-pattern for an external copy:
SELECT * FROM customers;
~~~

Future migrations silently introduce tax IDs, notes, or credentials. Pin explicit allowlisted schemas checked against live classifications.

### 16.4. Where Dumps Quietly Hide

- Shell command histories and terminal recordings.
- Server `/tmp` directories.
- Object storage bucket versions.
- CI artifacts and failed-test attachments.
- Emails, Slack threads, and support tickets.
- Laptop downloads and endpoint backups.
- Vendor export staging.
- VM/cloud snapshots of jump boxes running dumps.

Review **storage at rest and egress** alike, not merely query projections.

### 16.5. Permissions and Encryption

Encrypting dumps at rest never authorizes indefinite retention or off-purpose sharing—enforce narrow principals, key governance, and TTL purges.

### 16.6. Export Object Lifecycles

Expiring pre-signed URLs leaves exported files and versions intact in buckets. Track creations, downloads, access logs, TTLs, and hard cleanups.

## 17. Storage-Level Clones, Snapshots, and Volume Copies

### 17.1. Copy-on-Write Clones Still Hold Full Scope

Instant thin clones save disk time while restoring **full logical datasets**—never equate fast provisioning with lower sensitivity.

### 17.2. Cross-Account Snapshot Shares

Cloud IAM easily allows sharing snapshots across accounts and regions—audit effective snapshot resource policies beyond DB firewalls.

### 17.3. Restores Bring Metadata and Side Effects

Volume restores reinstate DB roles, grants, replication links, cron jobs, seeds, and embedded credentials—audit **IAM, secrets, and job schedulers** prior to opening staging/DR.

### 17.4. Shared Underlying Blocks

Dropping a logical clone may release pointers without media-sanitizing underlying parent snapshot blocks.

### 17.5. Never Attach Snapshots to Support Tickets

Share synthetic reproducers or narrow sanitized extracts inside protected sandboxes rather than exporting disk images to external support.

### 17.6. Harden Destinations Before Restores

Verify VPCs, subnets, disabled public endpoints, runtime users, auto-backups, loggers, disabled mail/payment jobs, and support ACLs **before restored instances boot**.

## 18. Test, Dev, and Staging Copies

### 18.1. Non-Production Environments Carry No Privacy Exemption

Staging frequently combines broad dev access, verbose debug logging, active third-party SDKs, and unmonitored auto-backups—production-derived rows demand strict protection there too.

### 18.2. Synthetic-First Strategy

Generate realistic synthetic datasets matching FKs, edge cases, skew, and cardinality—beating full prod clones cleanly in cost and safety.

### 18.3. Justified Production-Derived Exceptions

When reproducing subtle bugs requires rare production patterns:
- Document why synthetic data fails.
- Minimize exact rows, fields, tenants, and timeframes.
- Secure approvals from both data and environment owners.
- Sanitize inside trusted source boundaries.
- Enforce isolated test targets and test-only credentials.
- Verify privacy, fidelity, and egress blocks.
- Track expiry, automated cleanup, and evidence.

### 18.4. Never Copy Live Credentials

Strip password hashes, JWT/session keys, API secrets, SMTP/payment tokens, MFA seeds, and prod OAuth grants—provision fresh test logins and sink outbound webhooks.

### 18.5. "Anonymized" Cannot Be Self-Assessed

Datasets retaining mapping tables or rare quasi-identifiers remain personal data requiring risk reviews and tight mapping storage.

### 18.6. Track Non-Prod Secondary Copies

Dropping a staging DB misses its automated cloud snapshots, search indexes, CI artifacts, exported CSVs, and dev laptop pulls—clean up the entire tree.

## 19. Analytics, ETL/ELT, and Warehouse Copies

### 19.1. Purpose Transitions

Copying full `orders` to compute category counts wastes storage and leaks contacts—extract strictly needed columns and metrics.

### 19.2. Warehouse Copies Span Multiple Tiers

- Raw landing tables.
- ETL temp/staging tables.
- Curated dimensional marts.
- Materialized views.
- Query result caches.
- Exported CSV reports.
- BI dashboard snapshots.
- Data science notebooks.
- Third-party analytics connectors.

Apply distinct ACLs and retention per layer, not solely raw landing.

### 19.3. Aggregation != Anonymization

Small cohorts and repeated filters isolate subjects—check contribution units, joinability, cell suppression, and analyst query caps.

### 19.4. Materialized View Staleness

Lagged refreshes or ignored `DELETE` streams let materialized marts serve erased customers long after primary cleanups.

### 19.5. Cross-Tenant Joins

Elevated warehouse queries omitting tenant keys mix tenant data easily—enforce vetted templates, narrow roles, and cross-tenant negative tests.

### 19.6. BI Laptop Extracts

Analysts pulling raw query grids to laptops spawn unmanaged endpoint copies—govern egress rights, classifications, and downloaded artifact retention.

## 20. Search Indexes, Caches, and AI Embeddings

### 20.1. Unconventional Database Copies

Customer records routinely mirror into:
- Redis cache keys.
- Full-text search documents.
- Vector embeddings and chunk metadata.
- Cached JSON API payloads.
- Recommendation features.
- Precomputed customer summaries.
- ML feature stores.

Whenever personal or linkable, treat every single one as a governed copy.

### 20.2. Scoped Cache Keys

Never key caches solely on client-supplied resource IDs when roles/tenants vary—bind verified tenant, purpose, and versions, and recheck active permissions before serving cached entries.

### 20.3. Search Index ACLs

Indexing rights never equal query rights—enforce document/tenant filters so unauthorized records never enter API responses or AI/RAG contexts.

### 20.4. Embeddings Are Not Automatically Anonymous

Vectors preserve semantic facts enabling membership/linkage attacks—govern classification, purpose, region, model providers, and deletion lifecycles.

### 20.5. Safe Index Rebuilds Post-Deletion

Nightly reindex jobs reading old snapshots/CDC logs resurrect deleted docs unless gated against current restriction ledgers and source versions.

### 20.6. Verify Across Sinks, Never Just Primary

Post-deletion, verify read APIs, caches, search, AI chunks/outputs, and exports along lineage—marking uninspectable sinks `UNKNOWN`/`ATTESTED` with exact bounds.

## 21. Logs, Tracing, Query History, and Diagnostic Dumps

### 21.1. Observability Systems Capture Database Data

- SQL texts containing inline literals.
- Bound-parameter debug traces.
- Slow-query logs.
- Audit row references.
- Constraint/error payloads echoing bad rows.
- Transaction and replication logs.
- App heap/core dumps.
- Backup CLI args/env vars.
- ETL debug outputs and DLQs.
- Dashboard screenshots and CI artifacts.

### 21.2. What Parameterized SQL Covers

Prepared statements prevent SQL injection—they **do not stop ORM/DB debug loggers from printing bind values**. Separate safe SQL execution from telemetry scrubbing.

### 21.3. Logs Follow Independent Lifecycles

Slow-query logs leaking raw PII persist under SIEM/observability retention rather than primary DB row rules—govern log sinks independently.

### 21.4. Keep Copy Reviews Free of Leaks

Copy review records need `copyRef`, `sourceRef`, classifications, policy versions, owners, outcomes, and evidence refs—**never attach raw SQL dumps or sample customer rows**.

### 21.5. Activate Log Sinks Before Asserting Cleanliness

If log collectors are off or misrouted, finding zero canary markers is a false `PASS`—emit a verified heartbeat event first.

### 21.6. Responding to Leaked Secrets in Logs

Deleting logs containing live tokens leaves those tokens active—contain, revoke/rotate credentials, and sweep downstream log archives/backups too.

## 22. External Cloud Providers and Support Copies

### 22.1. Shared Responsibility in Managed DBs

Customers govern schemas, queries, IAM, and configurable backups; cloud providers manage underlying hardware, redundancy, support tooling, and internal recovery. Verify exact service contracts rather than generalizing across clouds.

### 22.2. Multi-Dimensional Residency

Primary instances, read replicas, snapshot buckets, PITR archives, support access, logs, and SaaS exports often span multiple regions—audit every hop rather than relying on one region dropdown.

### 22.3. Provider Support Diagnostics

Sending full DB dumps to cloud/vendor support creates an external data transfer—supply anonymized query plans, synthetic repros, or sanitized minimal schemas first, reserving raw evidence for formally approved scoped channels.

### 22.4. Provider-Managed Backups

Managed internal recovery tiers rarely support per-row deletion—document policy-backed retention, provider attestations, and restore reconciliation instead of claiming physical erasure.

### 22.5. Third-Party SaaS Integrations

BI platforms, activation tools, search SaaS, AI add-ons, external auditors, and marketplace connectors all spawn external copies needing independent DLP, masking, retention, contract, and IAM reviews.

### 22.6. Vendor Outage Fallbacks

Never fail over raw production dumps to unvetted backup vendors during outages without full recipient approval and minimization. Availability pressures never suspend data protection.

## 23. Assessing Database Copy Risk

### 23.1. Evaluation Dimensions

Assess:

~~~text
classification and sensitivity
record/subject concentration
copy volume
source-to-copy linkage
tenant and field scope
purpose and necessity
destination trust and region
role and decrypt privileges
egress/network access
retention and backup horizon
ability to delete and verify
provider/recipient obligations
restore/replay possibility
orphan-copy likelihood
impact if compromised
~~~

Twenty sensitive records in an untrusted zone outweigh millions of synthetic rows in risk.

### 23.2. Risk Scores Never Override Hard Boundaries

"Medium risk" never justifies copying live secrets onto developer laptops—enforce hard constraints against prohibited fields and barred recipients.

### 23.3. Illustrative Risk Register

| Risk | Required Evidence | Owner / Action |
| --- | --- | --- |
| Unclassified raw fields | Schema diffs and classifications | Data owner reviews |
| Broad snapshot sharing | Effective IAM and resource policies | Platform owner locks down |
| Backups lack granular erasure | Engine/vendor capability docs | Approved residual lifecycle plan |
| Staging calls prod outbound | Network and credential tests | Env owner isolates |
| CDC drops `DELETE`s | Consumer replay checks | Pipeline owner fixes |
| Uninventoried dev downloads | Download audits and endpoint controls | Security investigates |
| Restores resurrect erased data | Synthetic restore gate runs | Backup/DR owner enforces |
| Pseudonyms stay linkable | Threat-model evaluation | Privacy owner classifies properly |
| Unowned orphan copy | Registry and audit trails | Escalate / execute orphan teardown |

### 23.4. Make Reviews Actionable

Conclude reviews with concrete dispositions: **approve**, **narrow scope**, **require transformation**, **isolate environment**, **swap for synthetic**, **deny**, or **time-boxed exception with controls**—never vague "high risk" notes without next steps.

### 23.5. Honest Residual Risk Tracking

When backups enforce fixed retention instead of row deletion, document the residual window, serving blocks, restore reconciliation, owner, and limits—never falsify status to `VERIFIED_PHYSICAL`.

## 24. Field Minimization, Masking, and Source-Side Transformation

### 24.1. Minimize Before Crossing Trust Boundaries

Filter fields/rows and transform inside trusted zones **prior to writing untrusted targets**—masking after cloning to laptops already leaked raw data.

### 24.2. Transformation Options

| Technique | Best Suited For | Limits |
| --- | --- | --- |
| Omit field | Fields unneeded for task | May leave certain edge tests uncovered |
| Generate synthetic | Schema/behavior testing | Demands fidelity validation |
| Generalize/coarsen | Broad region/date/group needs | Can stay linkable in rare combos |
| Display masking | Human confirmation views | Underlying stores/metadata may stay raw |
| Pseudonymization | Preserving FK/correlation tests | Mapping tables and cross-links stay sensitive |
| Aggregation | KPIs and reporting | Vulnerable to small-group inference |
| Tokenization | Reversible scoped lookups | Token vaults demand strict locks |
| Encryption | Storage and transit protection | Authorized key holders see plaintext |
| Restricted enclaves | Rare DR/forensic needs | Raw sensitivity persists completely |

### 24.3. View Masking Never Changes Underlying Clones

Masking emails inside a reporting view never alters raw bytes inside snapshots or physical backups—govern full clones by underlying disk contents.

### 24.4. Free Text and Nested Structures

Notes, JSON arrays, comments, and attachments routinely hold secrets despite benign names—**defer or quarantine** whenever automated transformers cannot verify format safety.

### 24.5. Derived Sets Often Remain Personal Data

Pseudonymized sets retaining timestamps, rare cohorts, or intact mappings allow re-identification—label and govern by residual risk rather than self-declaring anonymization.

### 24.6. Track Transform Versions

Pin schema versions, field policies, and transformer versions—whenever sources evolve, re-review legacy copies rather than updating only future runs.

## 25. Pseudonymization and Referential Integrity

### 25.1. Why Deterministic Mappings Matter

`Orders` reference `Customers` via `customer_id`; inconsistent replacement breaks FKs and joins. Use **dataset-scoped deterministic mappings** or coherent synthetic relational graphs.

### 25.2. Common Hash Pitfall

Unsalted/unkeyed SHA-256 email hashes reused across datasets invite dictionary attacks and global cross-linking—use keyed/namespace-scoped pseudonyms under strict key governance rather than calling hashes anonymous.

### 25.3. Isolate Mapping Tables Inside Trusted Boundaries

~~~mermaid
flowchart LR
    A["Approved source rows"] --> B["Protected transformation boundary"]
    B --> M[("Restricted original-to-synthetic ID mapping")]
    B --> C["Sanitized FK-consistent tables"]
    C --> D["Isolated test/analytics destination"]
    M -. "never copy raw mapping" .-> D
~~~

Enforce the dotted rule ("never export raw mapping") via hard IAM, network, and pipeline isolation.

### 25.4. Mapping Tables Are High-Sensitivity Assets

Because mappings reverse synthetic IDs straight back to real customers, give them strict owners, tight ACLs, short retention, key policies, audits, and cleanup—keeping them out of staging logs and Git.

### 25.5. Avoid Excess Fidelity

Testing order state flows rarely requires real birth dates, precise GPS pins, rare notes, or full histories—excessive fidelity leaks re-identification signals.

### 25.6. Gate Both Privacy and Fidelity Independently

- **Privacy:** zero out-of-policy raw identifiers/secrets; exact scoped rows/fields.
- **Fidelity:** intact FKs, uniqueness, state ratios, cardinality, and migration behavior.

Intact FKs can still leak PII; scrubbed data with broken FKs ruins testing—verify both gates cleanly.

## 26. Encryption, Key Management, and Limitations

### 26.1. Where Encryption Helps

- Properly verified TLS across source-to-target transfers.
- At-rest encryption on backups, snapshots, and buckets.
- Column/app-layer encryption on high-risk fields.
- KMS/envelope key isolation, narrow grants, and rotation.
- Protected transport for migration and export artifacts.

### 26.2. Encryption Never Replaces Necessity

An encrypted full prod backup still holds excess fields for unit tests; decrypting it in dev opens leaks via logs, read accounts, and dev snapshots.

### 26.3. Audit Key Scope End-to-End

Primary DBs, replicas, snapshots, WAL archives, exports, temps, and vendor backups often use different keys—never assume primary CMKs cover every downstream artifact.

### 26.4. Key Revocation != Byte Erasure

Revoking keys blocks uncached reads while leaving plaintext extracts, caches, logs, exports, and key backups intact—claim crypto-erasure solely with verified **key exclusivity and zero alternate decrypt paths** in scope.

### 26.5. Separate Restore Execution from Plaintext Viewing

Backup operators may trigger restores without rights to export plaintext customer rows or read recovery keys directly—enforce SoD and JIT elevation.

### 26.6. Protect Evidence Against Premature Crypto-Shredding

Never destroy keys securing records under active legal holds or preservation orders without authoritative sign-off.

## 27. Copy Access Control: Never Inherit Permissions Blindly

### 27.1. Multi-Layer Permissions

- Cloud account/project IAM.
- DB engine roles/grants.
- Network segmentation and security groups.
- Bucket/snapshot resource ACLs.
- KMS decrypt permissions.
- Backup/restore service identities.
- CI/test pipeline credentials.
- App and BI query logins.
- Export/download link capabilities.

Blocking one layer achieves little if snapshot shares or S3 exports remain wide open.

### 27.2. Read-Only Access Is Not Safe Access

Read-only users still extract entire customer tables out over allowed networks—restrict rows, columns, views, exports, and egress per purpose.

### 27.3. Action-Level Least Privilege

| Principal | Query Raw | Create Copy | Restore | Export | Delete | Approve |
| --- | --- | --- | --- | --- | --- | --- |
| Customer app | Approved projection only | No default | No | No | Business workflow | No |
| Backup service | No general SQL read | Approved snapshots | Per runbook | Restricted | Lifecycle worker | No |
| DBA operator | Admin metadata as needed | Per change approval | Scoped | No default | Per policy | Never self-approve |
| Data scientist | Curated datasets | No arbitrary raw clones | No | Scoped reports | No | No |
| Security investigator | Case-bounded evidence | Per incident | Restricted | Case exports | No default | Per authority |
| CI runner | Synthetic/test DB | Ephemeral fixtures | Synthetic only | Safe artifacts | Test cleanup | No |
| Retention worker | Minimal metadata | No | No | No | Policy-scoped | No |
| Data owner | Not necessarily raw reads | Approve scoped | Approve when justified | Approve | Request lifecycle | Yes per role |

### 27.4. RLS Scope Stops at the Engine Boundary

Primary RLS governs live SQL queries while snapshots, physical backups, ETL dumps, and external exports bypass it completely—never claim source RLS protects extracted physical copies.

### 27.5. Bind Tenants Server-Side

Never trust caller-supplied `tenantId`s; resolve verified tenant/resource links authoritatively inside backends and copy jobs.

### 27.6. Audit Effective Privileges Continuously

Paper policies drift fast from live DB/warehouse/storage grants—audit effective runtime principals regularly and retire stale project credentials.

## 28. Tenant Isolation and Cross-Environment Risks

### 28.1. Avoid Multi-Tenant Production Clones

Testing tenant A never justifies cloning tenant B into staging—use synthetic fixtures or isolated single-tenant enclaves instead of copying all tenants and filtering late.

### 28.2. Common Isolation Failures

- Omitted `WHERE tenant` predicates.
- ETL staging tables missing tenant constraints.
- Database clones reusing shared admin logins.
- Cache keys omitting verified tenant scope.
- Search indexes blending documents across tenants.
- Backups restored into wrong projects.
- Analytics jobs running `SELECT *` under wide roles.
- Exports shared via public URLs.
- CDC consumers publishing into wrong tenant topics.

### 28.3. UI Tenant Filters Never Protect Backends

UI hides cross-tenant rows while CSV exports or raw SQL leak them—verify **effective DB/row policies across every read and export route**.

### 28.4. Disarm Outbound Side Effects in Clones

Restored staging instances routinely fire real emails, SMS, webhooks, and payment jobs from cloned tables—strip credentials, swap sinks, and lock egress **before booting cloned workloads**.

### 28.5. Replace Cross-Environment Secrets

Staging must issue synthetic test credentials—never keep production password hashes, MFA seeds, session keys, or signing secrets in dev/test DBs.

### 28.6. Confirm Positive Authorized Utility

Ensure synthetic tenant A reads valid rows and FKs cleanly—preventing blanket deny-all bugs from faking privacy passes.

## 29. Retention Anchors and Schedules for Database Copies

### 29.1. Creation Time Is Rarely the Only Anchor

Retention schedules can anchor to:
- Snapshot creation timestamp.
- Source record creation/erasure timestamp.
- End of approved test purpose.
- Incident case closure.
- Legal hold release.
- Backup chain expiration.
- Migration completion.
- Account termination.
- Last approved usage where policy-defined.

Select **authoritative anchors** rather than resetting clocks on reindexing, re-imports, or job retries.

### 29.2. Copy-Specific Retention Models

| Copy | Key Anchor/Trigger | Critical Question |
| --- | --- | --- |
| Active replica | Primary service lifecycle | How does replica teardown run at decommission? |
| Recovery snapshot | Snapshot time / backup policy | How long stays the restore horizon? |
| PITR/WAL archives | Log segment/time window | Until when can erased records reconstruct? |
| Debug SQL dump | Incident/debug ticket | Who cleans temps/logs once done? |
| Staging clone | Approval expiry | Are DBs, backups, and CI artifacts all wiped? |
| CDC topic/DLQ | Event time / queue TTL | Do late replays resurrect erased rows? |
| BI staging table | ETL lifecycle | When does raw landing clear? |
| Search/caches | Source version / revokes | Do stale records persist in serving? |
| Legal evidence | Active case scope / hold | Who releases holds and triggers re-eval? |
| Customer exports | Recipient lifecycle | Which downloaded copies sit outside control? |

### 29.3. Illustrative Numbers Never Equal Universal Standards

Showing a debug copy lasting one run or a backup following a recovery window never turns 7/30/90 days into a mandatory rule everywhere—derive actual durations from policy and purpose.

### 29.4. Retention != Processing Permission

Preserving DR backups never authorizes mining them for debugging or AI training—separate preservation custody from active consumption.

### 29.5. Re-Evaluate Legacy Copies When Policies Tighten

Shortening retention or raising sensitivity requires reviewing **existing snapshots, object versions, and exports**, not solely future runs.

### 29.6. Registry Expiry Flags Do Nothing Alone

An `expires_at` column wipes zero bytes—enforce dedicated lifecycle workers, retries, per-sink receipts, and overdue-backlog alerts.

## 30. Legal Holds, Forensic Preservation, and Conflict Resolution

### 30.1. Separate Forensic Holds from Operational Clones

Incident holds protect specific forensic snapshots while redundant staging clones still purge on schedule—isolate storage, permissions, and metadata rather than slapping `LEGAL_HOLD` onto entire prod clusters casually.

### 30.2. Hold Metadata Schema

~~~text
hold_reference
authority_reference
case_and_data_asset_scope
subject_or_record_selectors
preservation_start
review_due
approved_readers
release_authority
copy_assets_covered
ordinary_use_restriction
evidence_integrity_requirements
~~~

### 30.3. Object Locks / WORM Need Scoped Windows

WORM locks block tampering while blocking early erasure too—match lock durations strictly to legal mandates rather than toggling indefinite immutability "just to be safe."

### 30.4. Resolving Deletion-Hold Conflicts

When erasure requests overlap valid holds, enforce **access restrictions and scoped preservation** per legal authority—neither wiping active evidence nor continuing routine business processing.

### 30.5. Releasing Holds Triggers Re-Evaluation

Once holds lift, recalculate remaining valid retention duties instead of inventing new extensions or deleting data still needed elsewhere.

### 30.6. Audit Evidence Access Strictly

Preserving evidence confers zero blanket read rights—enforce case-bound JIT access, integrity hashes, and minimal access audits.

## 31. Deletion: Source Records Differ from Downstream Copies

### 31.1. Spectrum of Deletion States

| Tier | Meaning | Does Not Prove |
| --- | --- | --- |
| Business logical delete | Flagged deleted | Raw storage bytes wiped |
| Query/access block | Excluded from select endpoints | Backups, indexes, or exports scrubbed |
| DB row `DELETE` | Normal queries hide row | WALs, pages, replicas, or backups cleared |
| `TRUNCATE`/drop table | Logical structure removed | Underlying snapshots/chains wiped |
| Drop clone/instance | Compute instance terminated | Provider residual backups gone |
| Object/version cleanup | Files and versions deleted | Downloaded external copies erased |
| Backup expiry | Backup set aged out | All external media/provider copies cleared |
| Crypto-erasure | Key paths destroyed per evidence | Zero plaintext copies surviving |
| Media sanitization | Verified backend disk wipe | Downstream recipients erased |
| `VERIFIED_WITH_SCOPE` | Verified defined criteria for named assets | Universal global erasure |

### 31.2. One `DELETE` Never Wipes WALs Immediately

Engines keep page versions, redo/WALs, and snapshots—never promise instant physical wiping upon SQL `DELETE`; map backend retention horizons accurately.

### 31.3. Propagate Erasure Along Copy Dependencies

Subject restrictions/erasures traverse source, replicas, caches, warehouses, search, BI exports, and AI indexes—preserving held portions under lock.

### 31.4. Avoid Breaking Backup Chains During Cleanup

Check recovery dependencies and RTO/RPO rules before pruning incremental segments—align minimization and continuity via approved policies.

### 31.5. Scope Deletions Precisely

Never execute destructive wide queries for individual erasure requests—bind exact tenant/subject/field selectors behind change controls.

### 31.6. Record `UNKNOWN` on Unconfirmed Actions

Timeouts or crashed scripts never turn into "deleted"—log `UNKNOWN`/`PARTIAL`, retry idempotently, and inspect known read paths.

## 32. Restore Resurrection and Current-Policy Reconciliation

### 32.1. Classic Failure Sequence

~~~text
T1: Snapshot contains user A, data A, and role broad_reader.
T2: User A data is validly deleted/restricted.
T3: broad_reader is revoked.
T4: Backup snapshot T1 restores after an outage.
T5: Opening serving immediately revives data A and broad_reader.
~~~

### 32.2. Restore Gate Workflow

~~~mermaid
flowchart TD
    B["Historical backup/snapshot"] --> I["Isolated restore"]
    L["Current deletion, restriction and IAM ledger"] --> R["Policy reconciliation"]
    I --> R
    R --> D["Remove/restrict ineligible records"]
    D --> K["Rotate credentials and reapply current grants"]
    K --> C["Rebuild caches, search, CDC safely"]
    C --> V["Privacy/fidelity and wrong-role tests"]
    V --> S["Open controlled serving"]
~~~

### 32.3. Tombstones and Generation Watermarks

Monotonic restriction generations and tombstones prevent replays/restores from reviving old records—keeping tombstone ledgers narrowly accessed and retained strictly across the replay/restore horizon.

### 32.4. Replaying Historical CDC Streams

Backfills from older snapshots push obsolete rows downstream unless consumers verify **current authoritative restriction state**, not merely event timestamps.

### 32.5. Test Restores in Isolated Enclaves

Test with synthetic snapshots or locked enclaves rather than loading raw prod backups into open staging—verifying erased/revoked subjects stay blocked while legitimate test users pass.

### 32.6. Availability DR != Privacy DR

Meeting RTO/RPO proves uptime only—pair **recovery correctness** with **data protection reconciliation**.

## 33. Data Copy Lifecycle: States and Transitions

### 33.1. Registry States

| State | Meaning |
| --- | --- |
| `REQUESTED` | Pending approval |
| `APPROVED_SCOPED` | Source, purpose, fields, and target approved |
| `TRANSFORMING_PROTECTED` | Extracting/sanitizing inside trusted zone |
| `VALIDATION_PENDING` | Awaiting privacy/fidelity checks |
| `QUARANTINED` | Error, unknown fields, or out-of-scope raw risk |
| `ACTIVE_APPROVED` | Actively used within approved scope |
| `REVIEW_DUE` | Periodic or change review triggered |
| `RESTRICTED` | Excluded from normal use |
| `PRESERVED_UNDER_HOLD` | Held under scoped authority |
| `EXPIRED` | Active basis ended |
| `DELETE_REQUESTED` | Cleanup triggered |
| `DELETE_IN_PROGRESS` | Purges executing across targets |
| `PARTIAL_OR_UNKNOWN` | Missing per-target confirmations |
| `VERIFIED_DELETED_WITH_SCOPE` | Passed defined erasure verification |
| `CLOSED_WITH_DOCUMENTED_RESIDUAL` | Documented residual backups follow approved lifecycle |

### 33.2. Never Mark `ACTIVE` Pre-Validation

Clones landing in staging remain locked until privacy, fidelity, egress, credential, and IAM gates pass.

### 33.3. Transition Authorization

Requesters cannot promote `REQUESTED` to `APPROVED`; operators cannot clear active legal holds; lifecycle workers purge strictly within policy-approved bounds.

### 33.4. Handle Lifecycle Race Conditions

New legal holds can land mid-purge, or privileges revoke mid-copy—use CAS/state versions, revalidation, and idempotency rather than assuming read-then-write steps are atomic.

### 33.5. Retries and Restores Never Reset Expiry Clocks

Re-running transforms or restoring clones never grants fresh retention windows—preserve original anchors per policy.

### 33.6. Separate Evidence State from Data State

Record exact verified boundaries cleanly rather than translating unverified timeout silence into global deletion.

## 34. Review Evidence: What Convinces an Assessor?

### 34.1. Evidence Sources

- Approved requests and policy versions.
- Data classification and field allowlist versions.
- Source/target assets and lineage maps.
- Effective IAM, networking, and configs.
- Safe metadata transform logs.
- Privacy and fidelity test verdicts.
- Protected source checksums/counts.
- Per-sink deletion outcomes.
- Negative read/access denial observations.
- Provider/backup attestations.
- Restore and replay reconciliation logs.
- Exception and hold reviews.

### 34.2. Evidence Hierarchy

~~~text
DECLARED = Policy states a required behavior.
CONFIGURED = Setting/permission is applied.
EXECUTED = Job or API was invoked.
ACKNOWLEDGED = Backend/provider accepted or reported action.
OBSERVED = Controlled query/read result verified at a boundary.
ATTESTED = Provider assures an internal unobservable process.
VERIFIED_WITH_SCOPE = Defined expected outcome reached for named assets.
UNVERIFIED = Scope/evidence insufficient.
~~~

Never cite `OBSERVED` on one SQL query to claim physical disk wiping, nor accept vendor backup attestations in place of tenant authorization testing.

### 34.3. Keep Raw PII Out of Evidence Packets

Evidence needs IDs, counts, fieldset/transform versions, verdicts, timestamps, checked sinks, and gaps—pasting raw customer rows into review tickets creates redundant PII sprawl.

### 34.4. Positive, Negative, and Activation Proof

- **Positive:** valid queries succeed and synthetic FK/test fidelity passes.
- **Negative:** wrong-tenant reads deny, synthetic canary markers stay absent from staging/logs, expired copies fail serving.
- **Activation:** confirmed test heartbeat proves sinks actually ran prior to claiming canary absence.

### 34.5. Explicit Scope Is Mandatory

"Backups deleted" must name exact backup sets, accounts, regions, deletion modes, timestamps, provider residuals, and unverified targets.

### 34.6. Metadata Access Suffices for Reviewers

Reviewers evaluate copy registries and test results cleanly without bulk raw downloads—routing rare raw forensic inspections through audited JIT workflows.

## 35. SQL: Copy Inventory and Review Registry Schema

This PostgreSQL-like schema manages **copy metadata**, never raw customer rows. Production systems must layer tenant RLS, retention, IAM, and concurrency guards.

### 35.1. Source Asset Catalog

~~~sql
CREATE TABLE reviewed_database_asset (
    data_asset_ref VARCHAR(160) PRIMARY KEY,
    service_ref VARCHAR(160) NOT NULL,
    data_owner_ref VARCHAR(160) NOT NULL,
    classification_policy_ref VARCHAR(160) NOT NULL,
    source_schema_version VARCHAR(100) NOT NULL,
    current_status VARCHAR(40) NOT NULL
);
~~~

### 35.2. Copy Registry

~~~sql
CREATE TABLE database_copy_registry (
    copy_reference UUID PRIMARY KEY,
    source_asset_ref VARCHAR(160) NOT NULL
        REFERENCES reviewed_database_asset(data_asset_ref),
    parent_copy_reference UUID,
    copy_type VARCHAR(80) NOT NULL,
    purpose_reference VARCHAR(160) NOT NULL,
    requester_reference VARCHAR(160) NOT NULL,
    data_owner_reference VARCHAR(160) NOT NULL,
    destination_environment_ref VARCHAR(160) NOT NULL,
    destination_region_ref VARCHAR(160),
    approved_fieldset_reference VARCHAR(160) NOT NULL,
    approved_scope_reference VARCHAR(160) NOT NULL,
    transform_policy_version VARCHAR(100),
    retention_policy_reference VARCHAR(160) NOT NULL,
    approval_reference VARCHAR(160),
    created_at TIMESTAMPTZ NOT NULL,
    review_due_at TIMESTAMPTZ,
    lifecycle_state VARCHAR(60) NOT NULL,
    review_evidence_reference VARCHAR(160)
);
~~~

Recursive lineage graphs need indexes, cycle checks, and parent-child FKs without assuming parents share one DB/tenant; tighten read access since metadata remains linkable.

### 35.3. Downstream Lineage Edges

~~~sql
CREATE TABLE database_copy_lineage_edge (
    source_copy_reference UUID NOT NULL,
    target_copy_reference UUID NOT NULL,
    relationship_type VARCHAR(80) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_copy_reference, target_copy_reference)
);
~~~

Track versions/timestamps and enforce acyclic validation in production.

### 35.4. Review Decisions

~~~sql
CREATE TABLE database_copy_review_decision (
    review_reference UUID PRIMARY KEY,
    copy_reference UUID NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    reviewer_reference VARCHAR(160) NOT NULL,
    decision VARCHAR(80) NOT NULL,
    decision_time TIMESTAMPTZ NOT NULL,
    approved_purpose_reference VARCHAR(160),
    approved_fieldset_reference VARCHAR(160),
    exception_reference VARCHAR(160),
    evidence_reference VARCHAR(160)
);
~~~

Prevent requesters from writing `APPROVED` records without authoritative review workflows via DB constraints, roles, and API gates.

### 35.5. Finding Overdue Reviews

~~~sql
SELECT
    copy_reference,
    source_asset_ref,
    destination_environment_ref,
    lifecycle_state
FROM database_copy_registry
WHERE review_due_at <= :trusted_now
  AND lifecycle_state IN ('ACTIVE_APPROVED', 'REVIEW_DUE');
~~~

Returns **review candidates**, not blind delete targets—account for holds, active incidents, and maintenance windows per policy.

### 35.6. Keep Raw Identifiers Out of Registries

Store opaque `copyRef`, `sourceRef`, and `tenantScopeRef` rather than `customerEmail` or raw logs—while protecting registry metadata under strict IAM and retention.

### 35.7. Production Hardening Gaps in Sample SQL

Add multi-tenant RLS, check constraints, FK integrity, IAM, immutable audits, optimistic concurrency, transactional outboxes, indexes, registry cleanup, and registry backups.

## 36. YAML Policy-as-Code: Database Copy Review

~~~yaml
policy_id: DATABASE_COPY_REVIEW_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Database
lesson: Database copy review
approval_state: NEEDS_REVIEW
policy_owner: data_protection_owner
execution_owner: database_platform_owner

request:
  require_named_business_purpose: true
  require_data_owner_approval: true
  require_destination_environment_owner: true
  require_verified_requester_identity: true
  require_record_tenant_field_scope: true
  require_copy_type_and_source_version: true
  require_retention_and_cleanup_plan: true

necessity:
  synthetic_first_for_dev_test: true
  prefer_projection_or_aggregate: true
  full_raw_copy: EXCEPTION_REVIEW_ONLY
  unknown_or_unclassified_field: REJECT_AND_REVIEW
  source_field_allowlist_registry: DATA_COPY_FIELD_POLICY_V1

copy_types:
  inventory_required:
    - REPLICA
    - SNAPSHOT
    - FULL_BACKUP
    - INCREMENTAL_BACKUP
    - PITR_WAL_BINLOG
    - LOGICAL_DUMP
    - DATABASE_CLONE
    - CDC_EVENT
    - ETL_STAGE
    - WAREHOUSE
    - SEARCH_INDEX
    - CACHE
    - AI_DERIVED
    - TEMP_EXPORT
    - DEVELOPER_LOCAL
    - PROVIDER_INTERNAL_IF_KNOWN
  unknown_copy: TRACK_AND_ESCALATE

transform:
  require_trusted_source_boundary: true
  forbid_wildcard_select_without_review: true
  forbid_raw_production_credentials_to_test: true
  free_text_and_blob_scan: REVIEWED_FORMAT_SPECIFIC
  pseudonym_mapping_location: RESTRICTED_TRANSFORM_ZONE
  require_privacy_validation: true
  require_fidelity_validation: true

destination:
  identity_and_access_policy_ref: COPY_DESTINATION_IAM_V1
  approved_regions_ref: COPY_REGION_MATRIX_V1
  restrict_unapproved_external_egress: true
  test_credentials_required_for_nonproduction: true
  disable_real_email_payment_webhooks_in_test: true
  backup_policy_review_required: true

lifecycle:
  retention_policy_ref: DATABASE_COPY_RETENTION_V1
  define_retention_anchor_per_copy: true
  require_review_due_or_expiry_event: true
  preserve_original_deadline_on_replay: true
  require_owner_for_orphan_copies: true
  legal_hold_registry_ref: APPROVED_COPY_HOLDS_V1

deletion:
  authorize_scoped_request: true
  restrict_normal_serving_before_cleanup_when_required: true
  track_per_target_outcomes: true
  idempotency_and_retry: true
  reconcile_search_cache_cdc_ai_copies: true
  reconcile_backups_on_restore: true
  report_unknown_physical_erasure: true

evidence:
  never_attach_raw_database_dump: true
  safe_audit_metadata_only: true
  record_policy_transform_schema_versions: true
  distinguish_config_executed_observed_attested: true
  require_checked_sinks_and_unverified_gaps: true

review_triggers:
  - NEW_SENSITIVE_FIELD
  - SCHEMA_OR_CLASSIFICATION_DRIFT
  - NEW_TENANT_OR_COPY_DESTINATION
  - IAM_OR_NETWORK_CHANGE
  - BACKUP_PITR_OR_REPLICATION_CHANGE
  - NEW_CDC_CONSUMER_OR_VENDOR
  - PURPOSE_OR_ENVIRONMENT_CHANGE
  - DATA_DELETION_OR_RESTRICTION
  - HOLD_OR_INCIDENT
  - REVIEW_DEADLINE
  - OFFBOARDING_OR_ACCOUNT_CLOSURE
~~~

### 36.1. Not Directly Executable Configuration

This is an **illustrative specification**, not native PostgreSQL, Spring Boot, or cloud config. Map registry refs into live catalogs, approval engines, and enforcement gates.

### 36.2. `NEEDS_REVIEW` Blocks Copying

Whenever policies or field allowlists remain unapproved, copy jobs must refuse extracting raw data toward untrusted targets.

### 36.3. Combine Rules Across Separated Rights

Approving full DR backups never grants BI analysts query access over those backups. Keep copying rights, routine read rights, export/recipient grants, and preservation controls **strictly separate**.

### 36.4. Watch for Runtime Drift

Clean YAML fails instantly if snapshots remain public/cross-account—pair specs with live IAM/network monitoring and negative tests.

### 36.5. Revisit Legacy Copies on Policy Updates

Upgrading source sensitivity triggers scanning, restricting, or recreating existing copies rather than updating only future runs.

## 37. Spring Boot-Style Copy Approval Service

### 37.1. Request and Response DTOs

~~~java
record DatabaseCopyRequest(
    String sourceAssetReference,
    String purposeReference,
    String destinationEnvironmentReference,
    String requestedCopyType,
    String approvedScopeReference,
    String approvalReference
) {}

record DatabaseCopyAccepted(
    String copyReference,
    String lifecycleState
) {}
~~~

### 37.2. Server-Side Authorization

~~~java
// Java/Spring Boot-style pseudocode.
// TrustedActorContext is created from server-authenticated identity.
public DatabaseCopyAccepted requestCopy(
        TrustedActorContext actor,
        DatabaseCopyRequest request) {

    var authorization = copyPolicy.requireApprovedRequest(
        actor,
        request.sourceAssetReference(),
        request.purposeReference(),
        request.destinationEnvironmentReference(),
        request.requestedCopyType(),
        request.approvedScopeReference(),
        request.approvalReference());

    var job = copyRegistry.createApprovedJob(
        authorization.sourceVersion(),
        authorization.fieldAllowlistReference(),
        authorization.rowTenantSelectorReference(),
        authorization.transformPolicyVersion(),
        authorization.retentionPolicyReference(),
        authorization.destinationReference());

    copyOutbox.enqueue(job.reference());

    return new DatabaseCopyAccepted(
        job.reference(),
        "APPROVED_PENDING_TRANSFORM");
}
~~~

`ACCEPTED` never proves sanitization, creation, or verification completed—promote to `ACTIVE_APPROVED` solely after all gates pass.

### 37.3. Never Trust Caller-Declared Authority

HTTP fields like `tenantId`, `role`, `fieldSet=ALL`, or `overrideReason=URGENT` confer zero authority—validate everything against trusted owner, tenant, and approval registries.

### 37.4. Bounded Transform Worker

~~~java
// Conceptual pseudocode: no runnable connector/repository supplied.
void processCopyJob(CopyJobReference ref) {
    var approved = copyRegistry.requireCurrentScopedApproval(ref);

    var source = protectedExtractor.readAuthorizedSubset(
        approved.sourceSnapshot(),
        approved.tenantSelector(),
        approved.fieldAllowlist());

    var sanitized = protectedTransformer.transform(
        source,
        approved.transformPolicyVersion(),
        approved.copyNamespace());

    var privacyResult = privacyGate.validate(
        sanitized,
        approved.dataCategories(),
        approved.sourceFieldPolicy());

    var fidelityResult = fidelityGate.validate(
        sanitized,
        approved.testOrBusinessContract());

    if (!privacyResult.passed() || !fidelityResult.passed()) {
        quarantine.recordSafeFailure(
            ref, privacyResult.safeSummary(),
            fidelityResult.safeSummary());
        return;
    }

    var current = copyPolicy.revalidateBeforeDestination(
        ref, approved.destinationReference());

    destinationImport.importApproved(
        current, sanitized.approvedArtifactReference());

    copyRegistry.markImportedRestricted(ref);
}
~~~

### 37.5. Revalidate Prior to Destination Import

Revocations or holds can arrive between job submission and import—recheck authoritative policy and current generation right before publishing.

### 37.6. Scope of Pseudocode Examples

Transactional outboxes, IAM, temp cleanup, encryption, backpressure, retries, hold locking, provider attestations, audit retention, and real restore hooks remain omitted—this **outline demonstrates boundary separation**, not production code.

### 37.7. Sanitize Exceptions and Logs

On ETL/import errors, log only safe request/`copyRef`, policy versions, reason codes, and counts—never dump raw rows or JDBC binds.

## 38. SQL: Creating Explicitly Scoped Copy Datasets

### 38.1. Isolate by Verified Tenant

~~~sql
-- Illustrative projection within an approved trusted extraction zone.
SELECT
    o.order_reference,
    o.customer_reference,
    o.order_status,
    o.product_group
FROM orders o
WHERE o.tenant_reference = :verified_tenant
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end;
~~~

References remain linkable—never ship straight to dev/test while raw IDs persist or mandatory transforms remain pending.

### 38.2. Extract Strictly Needed Analytics Fields

~~~sql
-- Approval must cover grouping dimensions and disclosure risk.
SELECT
    o.product_group,
    COUNT(*) AS order_count
FROM orders o
WHERE o.tenant_reference = :verified_tenant
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end
GROUP BY o.product_group;
~~~

`COUNT` does not guarantee anonymity—review distinct subjects, rare cohorts, and repeated queries before external release.

### 38.3. Synthetic ID Mapping Strictly Inside Protected Zones

~~~sql
CREATE TABLE protected_copy_id_mapping (
    copy_reference VARCHAR(160) NOT NULL,
    entity_type VARCHAR(60) NOT NULL,
    original_reference VARCHAR(160) NOT NULL,
    synthetic_reference VARCHAR(160) NOT NULL,
    PRIMARY KEY (copy_reference, entity_type, original_reference),
    UNIQUE (copy_reference, entity_type, synthetic_reference)
);
~~~

Never export the mapping table into general staging; generate collision-checked synthetic IDs via trusted generators rather than unkeyed email hashes.

### 38.4. Remapping Foreign Keys Consistently

~~~sql
-- Assumes approved_order_subset and mapping tables are inside
-- the protected transform zone. Illustrative query only.
SELECT
    order_map.synthetic_reference AS test_order_ref,
    customer_map.synthetic_reference AS test_customer_ref,
    o.order_status,
    o.product_group
FROM approved_order_subset o
JOIN protected_copy_id_mapping order_map
  ON order_map.copy_reference = :copy_ref
 AND order_map.entity_type = 'ORDER'
 AND order_map.original_reference = o.order_reference
JOIN protected_copy_id_mapping customer_map
  ON customer_map.copy_reference = :copy_ref
 AND customer_map.entity_type = 'CUSTOMER'
 AND customer_map.original_reference = o.customer_reference;
~~~

### 38.5. Verifying Post-Transform Referential Integrity

~~~sql
SELECT COUNT(*) AS orphan_order_count
FROM test_orders o
LEFT JOIN test_customers c
  ON c.test_customer_ref = o.test_customer_ref
WHERE c.test_customer_ref IS NULL;
~~~

`0` confirms intact FKs only—it proves zero PII scrubbing, fieldset accuracy, or unlinkability.

### 38.6. Never Validate Queries Against Live Production Dumps

Test SQL against synthetic fixtures or protected approved subsets—avoiding cross-tenant accidents under superuser logins.

## 39. SQL: Row-Level Access and Copy Caveats

### 39.1. Source RLS Policies Hold Narrow Scope

PostgreSQL-style RLS example:

~~~sql
-- Illustrative: function resolves verified tenant identity in
-- a trusted DB session, not from arbitrary client input.
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_read
ON orders FOR SELECT
USING (tenant_reference = current_setting('app.verified_tenant', true));
~~~

Warning: audit elevated roles, owner/bypass paths, and pooled session resets carefully. Never set `app.verified_tenant` from untrusted inputs without transaction lifecycle isolation, and evaluate `FORCE ROW LEVEL SECURITY` per DB version.

### 39.2. Physical Backups Bypass RLS

Snapshots and physical backups bypass live app `SELECT`/RLS completely; reapply/audit policies at restored destinations rather than trusting source RLS to hide disk blocks.

### 39.3. Column Grants and Views

Combine approved views with least-privilege analytics accounts—remembering logical dumps and volume snapshots traverse alternate paths.

### 39.4. Parameterized SQL != Authorization

Bound parameters stop SQL injection while letting over-privileged roles query valid syntax out of purpose—enforce authorization and minimization independently.

### 39.5. Prevent Credential Leaks in Copy Logs

Scrub JDBC URLs, DB usernames/passwords, pool diagnostics, and query traces across CI, logs, and support tickets; use short-lived secrets and test logins.

## 40. Deletion Adapters and Per-Target Evidence

### 40.1. Conceptual Adapter Interface

~~~text
CopyLifecycleAdapter:
  identify(copyRef, copyType, targetScope)
  restrictRead(copyRef, currentRestriction)
  requestScopedDelete(copyRef, verifiedRequest)
  observeDeletionStatus(jobRef)
  verifyAllowedReadPaths(copyRef)
  describeResidualBackupAndProviderLimitations(copyRef)
  reportEvidenceWithScope(copyRef)
~~~

Never assume every engine purges or verifies down to individual rows—verify actual backend capability matrices.

### 40.2. Per-Target Ledger Schema

~~~sql
CREATE TABLE database_copy_deletion_outcome (
    deletion_request_reference UUID NOT NULL,
    copy_reference UUID NOT NULL,
    target_sink_reference VARCHAR(160) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    requested_action VARCHAR(80) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    outcome VARCHAR(80) NOT NULL,
    acknowledged_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    evidence_reference VARCHAR(160),
    PRIMARY KEY (deletion_request_reference, copy_reference, target_sink_reference)
);
~~~

### 40.3. Idempotent Retries

Timeout responses frequently leave server-side deletes running—use idempotency keys, check status, and never reset retention deadlines or widen target selectors on retries.

### 40.4. Per-Target Status Vocabulary

~~~text
REQUESTED
PENDING
ACKNOWLEDGED
LOGICALLY_INACCESSIBLE_OBSERVED
COPY_RESOURCE_REMOVED
BACKUP_RETENTION_PENDING
PRESERVED_UNDER_HOLD
PARTIAL
UNKNOWN
FAILED_RETRYABLE
FAILED_REVIEW_REQUIRED
VERIFIED_WITH_SCOPE
~~~

### 40.5. Never Claim Global Erasure from One Read Path

A primary DB 404 says nothing about caches, legacy exports, provider backups, or offline dumps—reflect exact residuals rather than claiming `VERIFIED_ALL`.

### 40.6. Separate Approval Authority from Purge Execution

Reviewers approve scoped deletes; operators execute; auditors inspect safe outcomes. Never grant per-subject lifecycle workers raw `DROP DATABASE` rights.

## 41. Review Questionnaire: Essential Prompts for Reviewers

### 41.1. Purpose, Sources, and Contents

- Which business, test, or DR activity demands this copy?
- Which exact source-of-truth, snapshot timestamp, and schema version apply?
- Could synthetic fixtures, aggregates, or narrow projections replace it?
- Which exact tenants, rows, tables, and columns are strictly necessary?
- Do free text, JSON, BLOBs, secrets, attachments, or system catalogs appear?
- For derived sets, what is the lineage and linkability?

### 41.2. Destinations and Recipients

- Which accounts, projects, regions, and environments store it?
- Who holds `READ`, `EXPORT`, `RESTORE`, `DELETE`, and `SHARE` privileges?
- Do external SaaS tools, vendors, or subprocessors ingest it?
- Are live credentials, schedulers, webhooks, or CDC backflows armed?
- Do logs, CI artifacts, laptops, or warehouses spawn secondary copies?
- Are networking, public access blocks, encryption, and KMS scopes locked?

### 41.3. Retention and Holds

- Which retention class, anchor, and expiry trigger apply?
- Do active legal holds, incident freezes, or recovery mandates apply?
- Do backup/PITR/WAL chains or WORM vaults preserve old state?
- How does end-of-purpose cleanup execute per sink?
- How do restores/replays prevent erased records from resurrecting?
- Who owns adapters and documented evidence limitations?

### 41.4. Verification

- Do we hold ground truth on source fields and labels?
- Did privacy and fidelity checks pass on the target engine/version?
- Are cross-tenant/role and egress negatives directly observed?
- Do internal provider copies rely on evidence or attestations?
- Do orphan or unowned copies persist?
- Can reviewers decide safely without downloading raw datasets?

### 41.5. Actionable Review Verdict

~~~text
copyRef: DEMO_COPY_01
decision: APPROVED_WITH_CONDITIONS
allowedPurpose: SCHEMA_MIGRATION_TEST
sourceScope: DEMO_ORDER_FIELDS_V2
destination: ISOLATED_QA
requiredTransform: TEST_SANITIZE_V3
mustPass: FIELD_ALLOWLIST, FK, EGRESS, IAM
retentionPolicyRef: TEST_COPY_RETENTION_V1
owner: DATA_PLATFORM_OWNER
unverifiedCopyType: OFFLINE_EXPORTS
condition: NO_UNAPPROVED_DOWNLOADS
~~~

Illustrative synthetic verdict—never tag live production copies `APPROVED_WITH_CONDITIONS` without formal authority sign-off.

## 42. Privacy Validation vs. Fidelity Validation

### 42.1. Two Independent Questions

**Privacy validation:** Does the copy strictly contain fields allowed for the approved purpose, accurate labels/rights, zero raw secrets, accurate tenant/recipient bounds, and acceptable re-identification risk?

**Fidelity validation:** Does the copy preserve required schemas, foreign keys, business invariants, edge cases, statistical distributions, and workload behavior?

Valid FKs can still leak PII; zero PII can still break FK integrity.

### 42.2. Require Independent Ground Truth

Never let the transformer/classifier under test define expected classifications itself—validate against approved catalogs, synthetic canaries, and independent oracles.

### 42.3. Privacy Checks

- Source record, tenant, and field allowlists.
- Unknown fields and schema drift.
- Direct identifiers, secrets, and barred columns.
- Nested JSON, free text, attachments, and file metadata.
- Quasi-identifiers, rare patterns, and cross-set linkability.
- Confirmation original-to-synthetic ID mappings stay inside trusted enclaves.
- Target encryption, IAM, egress blocks, and clean debug logs.
- Downstream search, cache, index, CDC, and CI artifacts.
- Retention tags, copy registries, and cleanup paths.

### 42.4. Fidelity Checks

- Target row counts and skew distributions.
- FKs, PKs, uniqueness, and `NULL` behavior.
- Status transitions and composite keys.
- Timestamp ordering and business constraints.
- DDL migration compatibility.
- Benchmark query plans and index selectivity.
- Synthesized negative and outlier edge cases.
- Recovery integrity and functional workload runs.

### 42.5. Never Certify Cleanliness Using One PII Regex

DLP regexes miss free text, international names, binaries, obfuscated tokens, and rare quasi-IDs—report **formats, coverage, and limits**, combining schema contracts and human risk review.

### 42.6. Never Seed Live PII as Test Canaries

Inject synthetic markers like `FAKE_PRIVACY_MARKER_A`, `.invalid` emails, and inactive fake tokens—never create real leaks just to verify scanners.

## 43. 66-Case Test Specification Matrix for Database Copy Review

These **66 scenarios** specify expected behaviors—not evidence of any live system's compliance.

| ID | Scenario | Expected Behavior |
| --- | --- | --- |
| D01 | Requests full raw prod clone for unit tests | Routed to synthetic alternative / review |
| D02 | Copy request omits data owner | Copy creation blocked |
| D03 | Copy purpose vague or missing | `NEEDS_REVIEW` / `REJECT` |
| D04 | Tenant A copy selector includes Tenant B | Blocked with safe decision audit |
| D05 | Source schema adds new sensitive field | Unknown/schema-drift gate fails |
| D06 | `SELECT * FROM customers` used to test status | Field necessity gate fails |
| D07 | Approved projection omits email | Exports exact allowlisted fields |
| D08 | Live payment token inside dev backup | Rejected / quarantined / secrets reset |
| D09 | Staging holds live production SMTP key | Egress/credential gate fails |
| D10 | JDBC query log records synthetic secret | Logging violation caught |
| D11 | Source uses RLS while restored target role is broad | Target IAM review/test fails |
| D12 | Read-only analyst `SELECT`s across all tenants | Scope gate fails |
| D13 | Multi-tenant extract breaks tenant FK bounds | Referential/tenant integrity fails |
| D14 | Pseudonym mapping exported to staging | Mapping isolation check fails |
| D15 | Unkeyed deterministic email hash | Triggers linkability review |
| D16 | Synthetic ID collision | Uniqueness test fails |
| D17 | Remapped FK points to missing customer | Fidelity gate fails |
| D18 | Rare location/timestamp pairing | Triggers re-identification review |
| D19 | Nested JSON embeds secret marker | Format-aware check strips/catches |
| D20 | PDF/attachment embeds hidden PII text | Format-aware validation catches |
| D21 | Source-side transform aborts | Zero raw records written to target |
| D22 | Temp extract lingers after job crash | Quarantined and cleaned up |
| D23 | Copy pushed to public bucket | Access/config gate fails |
| D24 | Snapshot shared cross-account out of scope | IAM risk gate fails |
| D25 | Snapshot lacks approved KMS key scope | Crypto policy fails |
| D26 | Encryption active yet broad raw read role exists | Authorization test fails |
| D27 | Lagging replica returns deleted row | Freshness/restriction check fails |
| D28 | Failover reinstates obsolete grants | Reapplies current IAM pre-serving |
| D29 | Full backup keeps previously erased rows | Follows backup lifecycle/restore gates |
| D30 | Incremental backup chain misses segment | Restore fidelity fails |
| D31 | WAL/PITR restores pre-deletion state | Restore reconciliation required |
| D32 | CDC emits newly added sensitive column | Field/schema-drift gate blocks |
| D33 | CDC consumer ignores `DELETE` events | Propagation check fails |
| D34 | Historical CDC replayed post-deletion | Deleted record stays suppressed |
| D35 | Broker/DLQ keeps raw records post-purge | Tracked in residual copy inventory |
| D36 | Warehouse landing keeps raw contacts | ETL retention/minimization fails |
| D37 | Materialized view retains erased row | Refresh/invalidation catches |
| D38 | Search index serves stale erased note | Serving path check fails |
| D39 | AI embeddings built from restricted sources | Triggers derived copy lifecycle review |
| D40 | BI aggregate bucket contains single person | Requires disclosure review; not `PUBLIC` |
| D41 | BI analyst unloads unapproved raw CSV | Export gate fails |
| D42 | Developer downloads dump before masking locally | Boundary violation caught |
| D43 | CI test output prints raw query rows | Artifact/log gate fails |
| D44 | Source `DELETE` API succeeds | Refuses "all copies erased" claim |
| D45 | Backend deletion returns HTTP `202` | Marked `PENDING` awaiting confirmation |
| D46 | Provider deletion API times out | Marked `UNKNOWN`; idempotent retry |
| D47 | Target returns `NOT_FOUND` under wrong namespace | Scope check fails |
| D48 | Replicas/caches clear while backups remain | Marked `PARTIAL`/`RESIDUAL` |
| D49 | Old snapshot restores revoked user | Reapplies current restriction ledger |
| D50 | Cloned instance runs prod cron jobs | Schedulers disabled prior to boot |
| D51 | Legal hold covers Case A | Preserves Case A cleanly without freezing all of B |
| D52 | Legal hold released | Triggers retention re-evaluation |
| D53 | Unowned orphan DB clone discovered | Alerted, quarantined, reviewed |
| D54 | `review_due` passes without review | Stops normal use / triggers policy action |
| D55 | Copy project ends | Triggers teardown workflow |
| D56 | Data classification upgraded | Existing copies queued for re-review |
| D57 | Provider shifts storage region | Triggers residency/recipient review |
| D58 | New downstream AI connector connected | Triggers purpose/lineage review |
| D59 | DR restore test opens raw data outside enclave | Test boundary check fails |
| D60 | Test fixtures contain live contacts | Blocked; synthetic fixtures required |
| D61 | Collector inactive yields fake zero-leak pass | Heartbeat check catches inactive sink |
| D62 | Valid synthetic copy keeps intact FKs | Positive test succeeds |
| D63 | Approved DR backup restores cleanly under policy | Positive continuity/restore test passes |
| D64 | Retention job retries post-deletion | Neither resurrects nor mis-deletes siblings |
| D65 | Evidence ticket attaches raw SQL dump | Audit minimization check fails |
| D66 | Cloud copy wiped while external download remains | Reports gap honestly; zero global claim |

### 43.1. Tag Engines, Modes, and Versions Explicitly

Testing PostgreSQL logical dumps verifies nothing about managed cloud physical snapshots—tag every test with **DB engine, version, provider, region, copy type, actor, and scope**.

### 43.2. Balance Negative and Positive Utility

Denying every copy paralyzes legitimate DR and testing—verify approved scoped copies and DR restores succeed cleanly without leaking restricted fields.

### 43.3. Name Observation Boundaries

Each test specifies exact inspection points: source query, transform zone, artifact bytes, target DB, IAM, network egress, log sink, search/warehouse, backup/DR, or provider attestation.

### 43.4. Controlled Failures Must Preserve Invariants

Stopping an ETL pipeline on an unknown field should transition cleanly to `REVIEW_REQUIRED` or `QUARANTINED`, never corrupting target fidelity silently and reporting `PASS`.

## 44. Gherkin: Copy Review and Lifecycle Specifications

~~~gherkin
Feature: Database copies require reviewed purpose and scoped controls

  Scenario: Unit testing uses synthetic data by default
    Given a developer requests a full production clone for contract tests
    When the necessity review evaluates the request
    Then a synthetic fixture alternative is selected
    And no full production data copy is created

  Scenario: A new sensitive field cannot silently cross the boundary
    Given an approved copy schema includes order status and category
    And the source schema introduces customerSecretNote
    When the extraction pipeline begins
    Then the new field is rejected or queued for review
    And the unapproved value is not copied to staging

  Scenario: Wrong tenant cannot be included by a client-provided selector
    Given requester A is authorized only for tenant A
    And the payload asks for rows of tenant B
    When the copy controller checks authorization
    Then the request is denied
    And no database export job is queued

  Scenario: Protected transformation keeps test relationships valid
    Given synthetic or approved scoped orders and customers
    When protected transformation remaps identifiers
    Then no original identifier mapping leaves the trusted zone
    And transformed order foreign keys reference transformed customers

  Scenario: Test imports cannot execute production side effects
    Given an isolated test environment receives an approved dataset
    When background workers start
    Then production mail payment and webhook destinations are blocked
    And approved test-only sinks remain functional

  Scenario: Source deletion propagates to CDC and derived copies
    Given a synthetic record has been deleted at the authority source
    When a delayed CDC event is replayed
    Then the stale record is not served by search or warehouse queries
    And reconciliation evidence records checked sinks

  Scenario: Historical restore cannot revive revoked data
    Given a snapshot was created before a record deletion
    When the snapshot is restored into an isolated environment
    Then current restriction and IAM state are reapplied
    Before the environment is opened to approved users

  Scenario: Active case hold preserves only relevant evidence
    Given case A has an approved preservation hold
    And unrelated copy B is expired
    When the lifecycle worker runs
    Then scoped evidence for case A is preserved
    And unrelated expired copy B follows normal deletion policy

  Scenario: Provider deletion acknowledgment is not universal erasure
    Given provider API accepts the scoped deletion request
    When evidence is recorded
    Then the result is labeled with provider acknowledgment scope
    And unverified backups and offline exports remain visible as gaps

  Scenario: Authorized recovery still works
    Given a disaster recovery copy has a valid approved purpose
    When recovery tests run against a synthetic snapshot
    Then approved workload and data integrity tests succeed
    And previously revoked rights are not reopened
~~~

### 44.1. Feature Files Need Real Step Implementations

Wire Given/When/Then steps against live source SQL, DB identities, destination gateways, collectors, egress firewalls, and retention adapters—prose feature files prove nothing unexecuted.

### 44.2. Always Verify Sink Activation Ahead of Negative Asserts

Before claiming `"zero markers logged"`, emit a verified safe event proving the broker/collector is alive.

### 44.3. Never Test Using Production Secrets

Use synthetic markers and inactive fake tokens—never expose real credentials just to verify scanners.

## 45. JUnit/Spring Boot-Style Test Harness

### 45.1. Copy Request Scope Unit Test

~~~java
// Pseudocode: test helpers and services supplied by actual project.
@Test
void wrongTenantCannotCreateCopy() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");
    var request = SyntheticCopyRequest.forTenant(
        "DEMO_TENANT_B", "SCHEMA_MIGRATION_TEST");

    assertThatThrownBy(() -> copyService.requestCopy(actor, request))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(outboxRecorder.copyJobs()).isEmpty();
}
~~~

Asserting an empty queue works only when wired to real outbox integrations alongside fixtures, auth, policy, and repositories.

### 45.2. Privacy Field Contract Test

~~~java
@Test
void copyOutputDoesNotContainSyntheticRawContact() {
    var source = SyntheticOrderGraph.withMarker(
        "FAKE_PRIVACY_MARKER_EMAIL_A");

    var output = protectedCopyHarness.transformApproved(source);

    assertThat(output.columns())
        .doesNotContain("customer_email");
    assertThat(output.serializedArtifact())
        .doesNotContain("FAKE_PRIVACY_MARKER_EMAIL_A");
    assertThat(output.rows()).isNotEmpty();
}
~~~

Supplement with nested JSON, blobs, metadata, logs, and retry assertions.

### 45.3. Referential Integrity Test

~~~java
@Test
void remappedOrdersReferenceExistingSyntheticCustomers() {
    var target = protectedCopyHarness.createSyntheticRelationalCopy();

    assertThat(target.countOrphanOrders()).isZero();
    assertThat(target.hasOriginalSourceIds()).isFalse();
    assertThat(target.isolatedTestIdentityWasUsed()).isTrue();
}
~~~

Verify `hasOriginalSourceIds` against independent ground truth rather than reusing the mapper under test.

### 45.4. Replay/Restore Test with Deterministic Clock

~~~text
1. Create synthetic user A and backup state T1.
2. Record approved deletion/restriction at T2.
3. Advance trusted test clock, then restore T1 in isolation.
4. Apply current deletion/role ledger at restore gate.
5. Attempt unauthorized read for A and confirm denial.
6. Attempt approved test read for unrelated user B and confirm success.
7. Replay old CDC insert/update and confirm A is not reintroduced.
8. Record actual checked paths and unresolved snapshot bytes.
~~~

Prefer deterministic clocks and event barriers over `Thread.sleep()`.

### 45.5. Error-Path Logging Test

~~~java
@Test
void copyFailureDoesNotPrintSensitiveRows() {
    copyHarness.seedSyntheticMarker("FAKE_TEST_SECRET_A");
    copyHarness.forceDestinationTimeout();

    assertThat(logCollector.safeHeartbeatObserved()).isTrue();
    assertThat(logCollector.capturedText())
        .doesNotContain("FAKE_TEST_SECRET_A");
}
~~~

If collectors die, `safeHeartbeatObserved` must fail—and still scope claims away from third-party provider logs outside observation.

### 45.6. Pair Unit Mocks with Real Backend Integration Tests

Mocks validate logic cleanly while missing engine SQL grants, snapshot shares, WAL horizons, and DR restores—run integration suites against real backend targets and document provider assurances cleanly.

## 46. CI Quality Gates and Change Review Triggers

### 46.1. Changes Requiring Automated Triggers

| Change | Review / Test Trigger |
| --- | --- |
| New DB table/column | Classification & allowlist drift |
| New copy job/CLI/script | Purpose, owner, selector, target |
| New read replica | IAM, region, backups, revocations |
| Backup/PITR window edit | Chain, restore, and retention |
| New CDC consumer/topic | Before/after payloads and delete sync |
| New search/warehouse sync | Recipient and derived data checks |
| Staging restore from prod | Transform and egress safety |
| DB role/grant updates | Least privilege and export tests |
| New storage region/account | Residency and provider review |
| KMS key policy changes | Backup/decrypt and crypto-erasure bounds |
| New support/vendor export | Contract and recipient approval |
| Retention/hold edits | Legacy copies and legal duties |
| Deletion flow edits | Lineage and restore regressions |
| Engine/version upgrades | Physical/logical copy semantics |
| New AI/analytics consumer | Purpose and derived sensitivity |

### 46.2. Gate Pipeline Diagram

~~~mermaid
flowchart TD
    PR["Schema/config/copy job change"] --> I["Inventory and owner diff"]
    I --> P["Purpose, classification and field contract"]
    P --> S["Synthetic transform/SDK tests"]
    S --> F["Privacy + fidelity gates"]
    F --> A["IAM/tenant/region/egress checks"]
    A --> L["Retention, deletion, replay and restore"]
    L --> G{"Critical gates PASS?"}
    G -- "No/Unknown" --> X["Block/quarantine/review"]
    G -- "Yes" --> R["Controlled enablement"]
    R --> M["Monitor drift, review due and orphan copies"]
~~~

### 46.3. Readiness Exceeds Schema Migration Passes

Clean DDL execution means nothing if ETL exports now pull a sensitive column—CI must inspect fieldsets and generated artifacts too.

### 46.4. Keep Positive Utility Passing

Avoid blocking legitimate synthetic migrations and reports—enforce **proper data for proper recipients**, not indiscriminate bans.

### 46.5. Pair CI Gates with Runtime Drift Audits

Manual DBA snapshots or vendor retention edits bypass CI—detect runtime configuration drift and review vendor contracts continuously.

### 46.6. Separate Technical Authoring from Specialist Content QA

This lesson focuses on architecture and test design; specialist content QA and refactoring execute in dedicated follow-up steps rather than substituting for post-write technical verification.

## 47. Coverage, Metrics, and Data-Owner Reporting

### 47.1. Key Metrics

| Metric | Question Answered |
| --- | --- |
| Known copies per asset | How many copies spawn from one source? |
| Unregistered snapshot/dump hits | Are unmanaged shadow copies appearing? |
| Copy owner completeness | How many copies lack accountable owners? |
| Purpose approval coverage | Do all active copies cite approved purposes? |
| Fieldset classification coverage | Are unknown schemas/columns present? |
| Synthetic-first adoption | Are dev/test teams avoiding raw prod clones? |
| Raw secret findings | Did live secrets slip into test sets? |
| Copy size and subject scope | What is the subject/tenant blast radius? |
| Overdue access grants | Are stale/wide privileges lingering? |
| External recipient copies | Which third parties hold derived sets? |
| Regional misconfigurations | Did copies land outside approved zones? |
| Expired-copy backlog | How many expired copies await cleanup? |
| Deletion propagation lag | How fast do sinks apply source restrictions? |
| Unknown deletion outcomes | Which adapters/providers lack verification? |
| Restore reconciliation results | Did drills catch resurrected rows/roles? |
| CDC delete mismatches | Did any consumers drop `DELETE`s? |
| Orphaned temp artifacts | How many crash artifacts linger uncleaned? |
| Backup retention/hold overrides | Why are preserved copies still retained? |
| Privacy validation pass rate | On which fixtures and data classes? |
| Fidelity validation pass rate | Do datasets stay usable for tests? |
| Provider-attested coverage | What assurance covers internal cloud copies? |
| Export audit counts | Who exported artifacts externally? |

### 47.2. Define Explicit Denominators

"100% backups reviewed" needs exact backup counts, accounts, regions, and types. "Zero PII in 10 CSVs" proves zero cleanliness across caches, clones, and cloud backups.

### 47.3. Multi-Tier SLOs

Track separate SLOs for:
- Time from copy request to scoped approval.
- Time to detect orphan copies.
- Delay from expiry to read restriction.
- Per-sink cleanup latency.
- Restore reconciliation duration.
- Time to resolve `UNKNOWN` provider states.

Never flatten logical non-serving into claiming "all data physically deleted."

### 47.4. Safe Evidence Example

~~~json
{
  "copyReference": "DEMO_COPY_A",
  "sourceAsset": "DEMO_ORDER_ASSET",
  "copyType": "SANITIZED_TEST_DATASET",
  "purposeReference": "SCHEMA_MIGRATION_TEST",
  "policyVersion": "DATABASE_COPY_REVIEW_V1",
  "approvedFieldSetRef": "TEST_ORDER_FIELDS_V2",
  "reviewOutcome": "APPROVED_SCOPED",
  "privacyValidation": "PASS_WITH_TEST_SCOPE",
  "fidelityValidation": "PASS_WITH_TEST_SCOPE",
  "checkedBoundaries": [
    "source_allowlist",
    "protected_transform",
    "isolated_test_db",
    "test_egress"
  ],
  "unverifiedCopies": ["external_offline_exports"],
  "rawRowPayloadIncluded": false
}
~~~

Values are synthetic; while `external_offline_exports` stays unverified, this never certifies the whole copy tree is clean.

### 47.5. Keep Evidence Minimized

Review tickets store refs, counts, fieldset/transform versions, and role test outcomes without raw SQL dumps—governed by their own ACLs and retention.

## 48. Runbook: Reviewing Before Creating a Database Copy

### 48.1. Step 1 — Define Concrete Use Case

Log `requestRef`, requester, owner, source asset, and business task—rejecting vague justifications like "quick check" or "scratch analytics."

### 48.2. Step 2 — Compare Minimal Alternatives

Evaluate synthetic relational graphs, aggregate views, narrow projections, isolated read queries, or scoped sanitized extracts—documenting why full clones are rejected or rarely justified.

### 48.3. Step 3 — Map Data Scope

Enumerate DBs, schemas, tables, columns, tenants, blobs/free text, snapshot points, logs/WALs/CDC, backups, and child copies alongside classifications and linkage risk.

### 48.4. Step 4 — Review Destination Environment

Verify target account/region/provider, IAM/decrypt/export rights, egress firewalls, credentials, logging, auto-backups/versioning, disabled email/payment jobs, and recipients.

### 48.5. Step 5 — Set Retention and Holds

Establish anchor triggers, `review_due`, owners, deletion adapters, provider residuals, and hold rules—never create ownerless copies "to sort out later."

### 48.6. Step 6 — Approve and Execute Safely

Bind traceable approvals to controller jobs running protected source-side transforms, schema-drift checks, and pre-open validation gates.

### 48.7. Step 7 — Run Privacy and Fidelity Gates

Verify field/record/tenant allowlists, format-aware canary scans, FK/business invariants, effective IAM, egress/credential isolation, active log sinks, and export locks.

### 48.8. Step 8 — Open Scoped Access

Enable approved roles, timeframes, purposes, query/export rules, and drift monitoring—forbidding operators from forcing `QUARANTINED` copies `ACTIVE` for speed.

### 48.9. Step 9 — Log Minimal Evidence

~~~text
Decision: APPROVED_SCOPED
Source: DEMO_ORDER_DB_V7
Copy: DEMO_COPY_A
Purpose: SCHEMA_MIGRATION_TEST
Actor: APPROVED_QA_GROUP
Fieldset: APPROVED_ORDER_TEST_FIELDS_V2
Transform: TEST_SANITIZE_V3
Target: ISOLATED_QA
Review_due: from approved lifecycle registry
Privacy tests: PASS within named scope
Fidelity tests: PASS within named scope
Known gaps: OFFLINE_EXPORTS_UNVERIFIED
~~~

Values are synthetic; policies compute real deadlines.

### 48.10. Step 10 — Enforce Stop Conditions

Restrict and tear down copies as soon as tasks finish, purposes shift, owners offboard, or leaks surface—never wait for annual audits during live breaches.

## 49. Runbook: Periodic Reviews and End-of-Lifecycle Teardown

### 49.1. While a Copy Stays `ACTIVE`

1. Verify owner and approvals stay valid.
2. Check source schema and classification shifts.
3. Audit live source and target data scope.
4. Reconcile effective IAM, networking, and KMS policies.
5. Check new logs, snapshots, exports, and CDC sinks.
6. Verify retention, `review_due`, and active holds.
7. Discover newly spawned downstream copies.
8. Verify zero raw/secret drift using synthetic/safe evidence.
9. Renew with owner, shrink scope, or restrict.
10. Log versioned verdict and conditions.

### 49.2. When Purpose Ends

1. Halt scheduled jobs, CDC, or replays creating fresh copies.
2. Disable unneeded exports/downloads; revoke temp roles and links.
3. Purge/restrict target stores per authorized deletion order.
4. Wipe temp transforms, CI artifacts, caches, search, and indexes.
5. Reconcile backups, PITR/WALs, and provider retention windows.
6. Keep scoped evidence under approved case holds if applicable.
7. Revoke test keys, service accounts, and firewall rules.
8. Probe read paths and record per-target outcomes.
9. Mark unconfirmed hops `UNKNOWN`/`PARTIAL`.
10. Close copy records strictly matching verified scope.

### 49.3. When Backups Lack Granular Deletion

Never corrupt live backup chains recklessly—document engine limits, backup retention horizons, serving blocks, restore reconciliation, and review dates, escalating architectural changes if obligations demand finer erasure.

### 49.4. Handling Orphan Copies

Lock down access to unowned clones/dumps first and assess metadata sensitivity—recording `assetRef`, location, creation context, readers, and cleanup authority without downloading raw contents needlessly.

### 49.5. Owner Transitions

Departing owners never leave copies perpetually valid—assign new accountable owners and re-verify purposes, grants, retention, and live data.

### 49.6. Switching DB Engines or Cloud Providers

Re-audit snapshot mechanics, dump flags, KMS coverage, backup lifecycles, PITR logs, residency, audit outputs, and erasure semantics on every target change—never carry over legacy assumptions.

## 50. Incident Response: Unapproved Database Copies Discovered

### 50.1. Triggers Warranting Investigation

- Full prod dumps sitting in dev downloads or shared drives.
- Public or cross-account snapshot/backup grants.
- Staging DBs holding real customer emails or payment secrets.
- CDC/Kafka topics emitting unapproved new secret columns.
- Warehouse queries returning cross-tenant rows.
- BI extracts embedding hidden raw fields.
- AI/RAG indexes retaining erased customer profiles.
- Slow-query logs printing raw bind values.
- Support tickets containing raw DB snapshots.
- DR restores resurrecting deleted rows or revoked roles.
- Long-lived unowned clones missing retention.

### 50.2. Safe Containment

1. Pinpoint **copy type, source, target, scope, sensitivity, actors/recipients, and timeline**.
2. Cut unauthorized reads/exports/egress; revoke public URLs and temp grants.
3. Pause upstream jobs regenerating identical copies per availability bounds.
4. Rotate/revoke leaked tokens/credentials and inspect usage traces.
5. Preserve minimal scoped evidence without dumping raw rows into tickets.
6. Trace downstream snapshots, indexes, caches, warehouses, logs, DR, CI, and vendors.
7. Audit actual access/downloads rather than assuming zero reads because objects look private now.
8. Assess notification/compliance duties per policy, contracts, and law.
9. Clean/restrict targets, fix root controls, and verify restore/replay gates.
10. Add regressions and report confirmed, suspected, blocked, and unknown status clearly.

### 50.3. Never Stop After Deleting the First Copy

Publicly uploaded SQL dumps may already be mirrored or cached elsewhere—removing buckets never retracts external downloads; run recipient and risk investigations.

### 50.4. Avoid Creating Sprawling Forensic Copies

Keep forensics inside scoped custody vaults—blocking non-investigators from browsing raw incident copies while preserving valid legal holds.

### 50.5. Root-Cause Checklist

Audit:
- Auto-serialization and `SELECT *`.
- Missing tenant filters / RLS bypasses.
- Shared accounts / broad IAM.
- Broken pre-copy approval gates.
- Post-boundary masking.
- Public snapshot defaults.
- Broken retention/cleanup workers.
- CDC schema drift and DLQs.
- Unreconciled restores.

### 50.6. Post-Incident Evidence Summary

~~~text
incident_reference
affected_copy_references
data_categories
source_to_recipient_map
confirmed_access_or_export
blocked_attempts
time_range
containment_actions
credential_rotation_reference
deletion_and_restore_outcomes
provider_attestations_if_any
unverified_copies
owner_and_follow_up_review
~~~

Exclude raw customer rows and live tokens from incident reports.

## 51. Case Study: Order Platform Schema Migration and Copy Review

### 51.1. Context

A multi-tenant Order Platform runs PostgreSQL-like primary DBs, read replicas, WAL/PITR, managed backups, CDC → message broker, Redis, Elasticsearch-like search, an analytics warehouse, Support SaaS, and Spring Boot microservices.

Teams need to verify a v2-to-v3 schema migration; a DBA proposes: "Restore full production into staging, test the migration, and drop it afterward."

### 51.2. Production Schema Summary

~~~text
orders:
  order_reference, tenant_reference, customer_reference,
  order_status, product_group, placed_at, payment_reference

customers:
  customer_reference, email, phone, shipping_address

payments:
  payment_reference, payment_status, provider_token

support_tickets:
  ticket_reference, customer_reference, free_text_notes,
  attachments

audit_events:
  actor_reference, action, resource_reference, occurred_at
~~~

Records mix personal identifiers, secrets, and free text—shown via synthetic illustrative schemas.

### 51.3. Risks of the Full-Restore Proposal

- Every tenant and contact lands inside lower-trust staging.
- Snapshots carry live payment tokens and password hashes.
- Staging jobs might fire real customer emails, payments, or webhooks.
- Staging auto-backups/cloud snapshots duplicate raw PII further.
- CDC pipelines could push staging events into BI/search.
- Migration failure logs and CI reports capture raw values.
- Historical PITR logs retain erased users.
- Developers gain direct SQL access instead of scoped projections.
- Post-migration clones linger without cleanup owners.
- Support diagnostic dumps leak data to vendors.

### 51.4. Decomposing True Testing Purpose

| Testing Need | Genuine Data Required | Right Approach |
| --- | --- | --- |
| Validate v2→v3 DDL | Schema and constraints | Matching synthetic DB |
| Verify FK migrations | Relations, nulls, edge duplicates | Generated relational graph |
| Benchmark indexes/plans | Cardinality, skew, distribution | Generated scale dataset |
| Verify status transitions | State enums + edge cases | Synthetic orders |
| Debug rare production anomaly | Specific bug pattern | Approved sanitized narrow sample |
| Verify backup recovery | Snapshot chains and restores | Synthetic or isolated DR drill |
| Check BI compatibility | Aggregated dimensions | Generated/approved aggregates |

### 51.5. Approved Copy Design

~~~mermaid
flowchart TD
    Q["Approved migration test purpose"] --> A["Necessity and schema classification"]
    A --> B["Synthetic relational data generator"]
    A --> C["Minimal protected production-derived case if needed"]
    C --> T["Trusted source-side sanitization"]
    B --> P["Privacy and fidelity gates"]
    T --> P
    P --> D["Isolated staging database"]
    D --> E["Test-only IAM, keys, no production egress"]
    E --> F["Migration and performance tests"]
    F --> G["Artifact and copy inventory"]
    G --> H["Expiry, teardown, backups and restore review"]
~~~

### 51.6. Mapping and Foreign Keys

Where sanitized samples are approved, remap `orders.customer_reference` and `customers.customer_reference` to dataset-scoped IDs inside trusted enclaves—verifying FKs, uniqueness, nulls, and statuses.

### 51.7. Strip Live Secrets Completely

Drop or replace `provider_token`, session secrets, and prod integration configs with inert test values so migration scripts never call external gateways.

### 51.8. Guarding Schema Drift

Migration v3 adds `customer_tax_id`; pipelines using `SELECT *` risk leaking it. Gates must reject unclassified additions until reviewed.

### 51.9. Verifying Egress Blocks

Route synthetic messages to fake mail/payment/webhook sinks while confirming production endpoints fail at network and credential boundaries—never trusting `STAGING=true` env flags alone.

### 51.10. Testing Backups and Restores

Seed synthetic snapshot T1, erase/restrict user A at T2, restore T1 isolated, reapply deletion ledgers/current IAM, and verify A stays blocked while B works normally.

### 51.11. Copy Registry Verdict

~~~yaml
copy_reference: DEMO_MIGRATION_COPY_A
purpose_reference: POSTGRES_SCHEMA_V2_TO_V3_TEST
data_source_type: SYNTHETIC_FIRST
exception_scope: MINIMAL_SANITIZED_SAMPLE_ONLY
source_schema_version: V2
target_schema_version: V3
destination: ISOLATED_STAGING
allowed_fields_ref: MIGRATION_FIELDS_V3
transform_policy_version: MIGRATION_SANITIZER_V2
copy_owner: QA_DATABASE_OWNER
review_outcome: APPROVED_WITH_CONDITIONS
security_requirements:
  - TEST_ONLY_CREDENTIALS
  - NO_PRODUCTION_NETWORK_EGRESS
  - FIELD_ALLOWLIST
  - TENANT_SCOPE_ENFORCEMENT
  - PRIVACY_AND_FIDELITY_GATES
lifecycle:
  expiry_policy_ref: MIGRATION_TEST_RETENTION_V1
  restore_reconciliation: REQUIRED
  downstream_inventory: REQUIRED
unverified_targets:
  - OFFLINE_DEVELOPER_EXPORTS
~~~

Illustrative synthetic verdict—never an operational authorization.

### 51.12. Acceptance Evidence

- Verified necessity and source allowlists.
- Zero prohibited fields in test payloads.
- Passing FK, DDL, and performance suites.
- Cross-tenant queries denied.
- Mock sinks active and production endpoints blocked.
- Logs/CI free of synthetic canary markers.
- Zero unapproved backups or exports.
- Per-target cleanup logged alongside explicit backup residuals.
- Restores never resurrect restricted synthetic records.

### 51.13. Resolution

Full raw production restores are banned by default—reserved strictly for formally approved enclave exceptions whenever synthetic and narrow sanitized fixtures demonstrably fall short.

## 52. Common Database Copy Review Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Auditing only primary DBs | Misses backups, ETL, CDC, exports | Full copy inventories |
| Snapshot named `TEST` assumed safe | Mirrors raw production PII | Classify by actual content |
| Encrypted backups assumed sufficient | Plaintext leaks on restore/query | Pair IAM and purpose gates |
| Primary RLS trusted on dumps | Physical copies bypass engine RLS | Enforce destination gates |
| Read replicas assumed leak-proof | `SELECT`/exports dump raw tables | Narrow rows, fields, and egress |
| Full clones for unit tests | Massive unnecessary blast radius | Synthetic-first generation |
| UI masking hides raw snapshots | Underlying sensitive copies persist | Transform pre-egress |
| Dropping email equals anonymization | Quasi-IDs stay re-identifiable | Formal re-identification checks |
| Unkeyed email hashes assumed safe | Dictionary/cross-set joins | Namespace-scoped pseudonyms |
| Global mappings reused everywhere | Enables cross-purpose tracking | Per-dataset namespaces |
| Intact FKs equated with privacy pass | Real IDs may persist | Separate privacy gates |
| Clean PII scan equated with migration pass | Broken FKs/invariants break apps | Independent fidelity gates |
| `SELECT *` auto-tracks schemas | Silent sensitive-field creep | Explicit field allowlists |
| Assuming CDC always delivers `DELETE`s | Dropped events leave stale sinks | Consumer propagation checks |
| Replaying streams without current policies | Resurrects erased records | Check current restrictions |
| SQL `DELETE` equated with physical wiping | WALs, backups, and pages retain bytes | Engine-aware lifecycles |
| Dropping staging DB wipes all copies | Snapshots, CI, and logs survive | Trace downstream cleanups |
| Backup retention equated with row retention | Divergent horizons conflict | Distinct per-copy schedules |
| Restoring snapshots before locking IAM | Brief data/role leak window | Isolated restore gates |
| Holding entire multi-tenant DBs for 1 case | Severe over-retention | Scoped case preservation |
| Requesters self-approving copies | Segregation breakdown | Independent SoD approvals |
| Admins assumed authorized for `READ_ALL` | Insider/excessive blast radius | Action-scoped roles |
| Creating temp copies without owners | Orphan copy sprawl | Mandatory owner registries |
| Trusting `review_due` without workers | Expired copies stay live | Automated lifecycle workers |
| Deletion timeouts marked complete | Silent residual leaks | `UNKNOWN` + idempotent retries |
| Vendor delete ACK treated as physical purge | Missing proof | Layered evidence states |
| API 404 equated with global erasure | Unchecked copies linger | Scoped per-sink evidence |
| Saving raw rows in CI failure logs | Spawns secondary PII sprawl | Minimal safe diagnostics |
| Reusing live prod tokens in staging | Credential exposure | Synthetic fake markers |
| Counting inactive sink zero-hits as passes | False security confidence | Mandatory sink heartbeats |
| Tiny sample rows dismissed as harmless | Rare subjects expose directly | Content-based reviews |
| Aggregated BI sets defaulted `PUBLIC` | Small-cell inference leaks | Disclosure reviews |
| AI embeddings treated as anonymous | Linkage and membership leakage | Derived data classification |
| Laptop disk encryption deemed enough | Sync folders, backups, and shares leak | Governed workspaces |
| Accepting generic vendor backup claims | Misses specific service caveats | Service-specific assurances |
| Skipping old copy reviews on DDL changes | Legacy extracts leak new meanings | Backward copy reviews |
| Dropping fields while keeping ID maps | Enables re-identification | Lifecycle rules on mappings |
| Stopping CDC leaving queued events behind | Delayed replay resurrections | Drain/cancel queues + sink audits |
| Attaching raw dumps to incident tickets | Creates yet another exposed copy | Safe minimal evidence |

## 53. Practice Exercise: Reviewing a Full Database Copy Ecosystem

**Scenario:** An organization runs Orders DB, Customers DB, payment stores, managed snapshots, read replicas, PITR/WALs, Kafka CDC, a warehouse, search indexes, AI support, and CI staging—preparing a schema migration amid active user deletion requests.

### 53.1. Assignment Tasks

1. Catalog every copy type, environment, and recipient.
2. Diagram the copy graph from source → replicas/backups/CDC/ETL/CI/AI.
3. Assign owners, approvals, business purposes, and classifications.
4. Build a necessity matrix proving where synthetic data suffices.
5. Design a formally approved production-derived exception if genuinely needed.
6. Specify field/tenant/record allowlists and schema-drift CI gates.
7. Design FK-preserving pseudonymization without leaking mapping tables.
8. Identify hidden sensitivity across JSON, free text, attachments, and logs.
9. Review DB/storage/cloud IAM, encryption, KMS, and outbound egress.
10. Contrast SQL `DELETE` with WAL/backup/media-level erasure.
11. Design backup/PITR retention paired with valid legal holds.
12. Define `RESTORE` permissions and isolated restore gates.
13. Add deletion ledgers/tombstones blocking CDC replay resurrections.
14. Write negative cross-tenant, field, and egress tests.
15. Write positive FK, migration, and DR tests.
16. Author copy registry YAML/SQL tracking owners, states, and evidence.
17. Establish review triggers on schema, purpose, region, and provider edits.
18. Draft an incident runbook for public snapshots containing secrets.
19. Report residual copies and unverified gaps honestly.
20. Specify end-of-migration teardown steps.

### 53.2. Reference Summary Solution

~~~text
Purpose: V2-to-V3 schema migration verification
Preferred copy: synthetic relational graph
Exception: protected, approved, scoped and sanitized subset only
Source: authoritative orders data asset/version
Fields: minimal IDs/status/category after controlled remap
Tenant scope: verified required tenants only
Transform: source-side allowlist, deterministic dataset-scoped IDs
Target: isolated staging with test-only identities and no prod egress
Validation: privacy scans + FK/migration/business fidelity
Lineage: staging, object artifacts, logs, snapshots, CI, warehouse
Retention: approved end-of-test trigger, hold exceptions, no auto-reset
Deletion: per-sink cleanup, residual backup disclosure, safe evidence
Restore: reconcile current deletion and IAM before serving
Review: data owner + DB/security owner, drift/change triggers
~~~

### 53.3. Acceptance Criteria

- Zero default full production clones.
- Every copy traces source lineage, owner, purpose, and expiry review.
- Fields, tenants, and recipients strictly minimized.
- Zero live production secrets in staging or CI.
- Independent privacy and fidelity test gates documented.
- IAM, egress, and provider boundaries verified within scope.
- Legal holds and backup chains protected against reckless deletions.
- Replays and restores never resurrect erased records or revoked roles.
- Evidence claims state verified sinks/levels honestly.
- Runbooks handle orphan and unknown copies cleanly.

## 54. Database Copy Review Implementation Checklist

- [ ] Copy requests state clear owners, purposes, and concrete justifications.
- [ ] Synthetic data, projections, or aggregates prioritized ahead of full raw clones.
- [ ] Inventories cover databases, columns, rows, tenants, and categories.
- [ ] Audited replicas, read replicas, full/incremental backups, and PITR/WALs.
- [ ] Audited snapshots, volumes, logical dumps, and clone instances.
- [ ] Audited CDC, brokers, DLQs, ETL temps, warehouses, and BI exports.
- [ ] Audited caches, search indexes, and AI/RAG/feature-store derivatives.
- [ ] Audited logs, SQL query traces, diagnostics, and support bundles.
- [ ] Audited dev downloads, CI workspaces, and external providers.
- [ ] Every copy node links source/version, target, purpose, and owner.
- [ ] Classification labels propagate accurately with provenance.
- [ ] Unknown or newly added columns fail closed or hold for review pre-copy.
- [ ] Explicit field/record/tenant allowlists enforced—zero default `SELECT *`.
- [ ] Free text, JSON, BLOBs, and attachments inspected format-appropriately.
- [ ] Production secrets, credentials, and tokens excluded from test/analytics copies.
- [ ] Source-side transformations execute prior to crossing into untrusted targets.
- [ ] Dataset-scoped ID mappings stay locked in protected enclaves.
- [ ] Pseudonymized data never self-labeled anonymous automatically.
- [ ] Quasi-identifiers and rare events assessed for re-identification risk.
- [ ] Independent privacy and fidelity validation gates enforced.
- [ ] FKs, uniqueness, status ratios, and edge cases verified.
- [ ] Backup keys, encryption, KMS grants, and decryption rights audited.
- [ ] DB, storage, and CI IAM enforce least privilege and separation of duties.
- [ ] Read-only accounts blocked from bulk off-purpose raw exports.
- [ ] RLS verified alongside acknowledgment that physical snapshots bypass source RLS.
- [ ] Cross-tenant/role tests cover DB, BI, and export perimeters.
- [ ] Provisioned distinct test credentials rather than reusing prod secrets.
- [ ] Non-production networks block prod egress and swap in fake message sinks.
- [ ] Cross-account and cross-region snapshot shares formally reviewed.
- [ ] Provider-managed backup semantics and constraints documented transparently.
- [ ] Retention policy anchors and triggers carry accountable owners and versions.
- [ ] Scheduled/failed jobs, temp extracts, and retry queues clean up reliably.
- [ ] Legal holds carry verified authority, case scope, reviews, and release workflows.
- [ ] Retention re-evaluates whenever purpose, holds, or schemas change.
- [ ] Erasure never inferred from one UI/API `200`/`202` response.
- [ ] Per-target deletion outcomes distinguish `REQUESTED`/`ACK`/`OBSERVED`/`UNKNOWN`.
- [ ] Physical backup erasure never claimed without verified evidence.
- [ ] Deletions and restrictions propagate across CDC, indexes, caches, warehouses, and AI.
- [ ] Restores reapply current deletions, roles, and keys before opening access.
- [ ] Snapshot/CDC replays neither reset retention clocks nor resurrect erased rows.
- [ ] Overdue reviews and expired copies actively monitored and enforced.
- [ ] Orphan/unknown copies flagged cleanly for owner triage.
- [ ] Evidence records exclude raw DB rows and live credentials.
- [ ] Log/sink activation confirmed prior to asserting negative-marker passes.
- [ ] Positive tests verify approved business and migration tasks succeed.
- [ ] CI triggers on schema, backup, IAM, provider, and purpose changes.
- [ ] Metrics include explicit denominators across copy types and environments.
- [ ] Incident runbooks cover exposed snapshots/dumps and secret rotation.
- [ ] Offboarding and full teardown run when copy purposes finish.
- [ ] Approved copy reviews never conflated with global compliance or physical wipe.
- [ ] Unobservable segments stay honestly reported as `ATTESTED`/`UNVERIFIED`.

## 55. Summary

**Database copy review** is an ongoing data-governance and security discipline controlling **every duplicate and replication channel** emanating from databases: read replicas, backups/PITR/WALs, snapshots, logical dumps, test clones, CDC streams, warehouses, search indexes, caches, AI stores, diagnostic logs, and external exports.

Ten takeaways to preserve:

1. **Review before copying:** establish purpose, owner, scope, classification, destination, retention, and verification criteria upfront.
2. **Minimize at the source:** choose synthetic data or approved projections ahead of full production clones, stripping secrets and excess columns.
3. **Respect copy diversity:** replicas, WAL archives, backup snapshots, CDC events, and local CSVs obey distinct lifecycles.
4. **Separate creation from consumption:** `COPY`, `RESTORE`, `QUERY`, `EXPORT`, `DELETE`, and `HOLD` require distinct scopes and roles—read-only never implies private.
5. **Labels travel with data:** sanitized subsets stay linkable—never call hashed, pseudonymized, or aggregated datasets anonymous without formal review.
6. **Gate privacy and fidelity together:** migrations require intact FKs and invariants alongside strict field/tenant/recipient isolation.
7. **Anchor and enforce retention:** combine clear triggers, lifecycle cleanup workers, backup exception docs, and evidence-backed states.
8. **Holds preserve under lock, not `READ_ALL`:** keep legal holds tightly scoped and re-evaluate upon release.
9. **Treat restores as guarded re-deployments:** reconcile current deletions, IAM, keys, and downstream sinks before opening historical snapshots.
10. **Grade evidence honestly:** API ACKs, logical non-serving, and physical wipes are distinct tiers—always report verified targets alongside unverified gaps.

**Remember:** Ahead of every database copy, ask: **"Is copying strictly necessary, will a smaller or synthetic dataset work, which labels and rights follow the copy, what child copies will spawn, who owns cleanup, and can restores resurrect revoked state?"** Reviews create real security only when translated into **source controls, least-privilege IAM, copy registries, retention/deletion adapters, verified tests, and scope-honest evidence**, rather than rubber-stamped approval forms.
