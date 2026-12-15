# Data minimization during migration

## 1. What is data minimization during migration?

**Data minimization during migration** is ensuring that only the **data, fields, records, versions, time ranges, copies, and usage rights genuinely necessary for the approved migration purpose** move from the source system to the target environment; data no longer needed must be **excluded from the transfer flow, aggregated, substituted, appropriately anonymized, or handled under lifecycle governance** with proper authority.

The **Migration** chapter in the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module focuses on system transitions while upholding **inventorying, classification, sensitivity labeling, purpose definition and sharing boundaries, masking, retention, deletion, and protecting logs, copies, and test data** throughout the lifecycle. The topic is not just how to save storage when copying databases. It is a challenge of **purpose, rights, transfer, correctness, recoverability, and verification**.

For example: when migrating an old CRM to a cloud platform, an enterprise may only need **active customers, contract states, verified contacts, and scheduled preserved evidence**. Copying legacy tables containing identity document scans, outdated passwords, internal notes, temporary CSV exports, and multi-year payload logs increases the **attack surface, storage costs, number of processors with access, and data processing liabilities** without serving operational goals.

**Principle:** migration does not by default create a new processing purpose for all existing data. **Technical ability to copy differs from authority and necessity to copy.** This document uses example architectures and workflows to design controls; actual timelines and obligations must be determined by the Data Owner and Records/Legal/Privacy based on record class, contracts, and applicable law.

### Learning outcomes

After this lesson, learners can:

1. Separate **migration scope** from the entire source system and define a **minimum viable data set** for a specific objective.
2. Build a **source-to-target inventory**, lineage, and classification for intermediate copies, CDC, archives, logs, and backups.
3. Design a **field/row/record-class allowlist**, distinguishing data needed for serving, required for preservation, lacking authority, and of unknown provenance.
4. Preserve **referential integrity, business semantics, auditability, and lawfully retained data** without excessive data transfer.
5. Place **masking, tokenization, redaction, pseudonymization, transformation, aggregation, and omission** at the right trust boundaries.
6. Safely handle **change data capture, dual-write, cutover, rollback, data subject requests, legal holds, and restores**.
7. Prevent **staging/ETL/logs/CI, partners, cloud providers, and AI tools** from inadvertently retaining additional raw copies.
8. Build verifiable **policy-as-code, sample SQL, pseudocode, state machines, runbooks, tests, and KPIs**.
9. Evaluate migration success based on both **business correctness and data minimization/retention/copy disposition**.
10. Report honestly what is `VERIFIED_IN_SCOPE`, `PRESERVED_AUTHORIZED`, `PENDING`, and `UNKNOWN`.

## 2. Why does migration increase data risk?

Migrations typically span multiple dry runs, snapshots, and schema changes. If you default to copying everything, **a single sensitive dataset can spawn numerous copies**.

| Step | Where extra data can be created | Typical risk |
| --- | --- | --- |
| Source profiling | SQL extracts, analyst notebooks | Copying full rows just for counts/schema |
| Initial snapshot | Database dump/object export | Taking data whose purpose has expired |
| Transform | ETL staging/temp tables | Keeping both raw input and transformed output |
| Validation | CSV diffs, screenshots, logs | Leaking sample records/secrets |
| Load | Target tables, replicas, search | Rarely used fields still get served |
| Change sync | CDC log/queue/DLQ, retries | Before/after full record images |
| Cutover | Dual-read, cache, shadow index | Two systems may serve divergent data |
| Rollback | Old DB reactivated, reverse sync | Resurrecting deleted or restricted data |
| Backup/DR | Snapshots at source/target | Divergent retention schedules |
| Vendor/support | Cloud, consultants, tickets | New recipients, processors, and downloads |
| Performance tests | Datasets cloned to test | Raw production PII reaching weaker environments |

### 2.1. "Migrate only once" is rarely true

A plan may involve **dry runs, failed runs, corrected runs, partial retries, pre-cutover snapshots, and post-cutover rollback candidates**. Each run creates different outputs. You need a **run-scoped copy registry**, idempotency, clear ownership, and disposal verification.

### 2.2. Risk goes beyond exposed data

Excessive data also causes **the target system to retain past expiry, process outside purpose, restore old permissions, or return inaccurate results due to duplicate historical states**, creating cleanup costs once data is distributed.

### 2.3. Minimizing data is not arbitrary deletion

Do not drop an invoice/dispute evidence record still under a **valid retention obligation or legal hold** simply because the product team does not use it in the new app. It can reside in a **separate restricted archive** rather than being broadly served in the transactional target.

## 3. Migration boundaries and types

Define **what moves, for whom, for which purpose, for how long, and how far back it can be rolled back**.

| Migration type | Example | Key controls |
| --- | --- | --- |
| Rehost | VM/database cloud lift | Copies, regions, IAM, logs/backups |
| Replatform | Managed RDBMS service | Schema/type conversion and SQL dumps |
| Redesign | Monolith to microservices | Domain boundaries and field projections |
| SaaS adoption | CRM to SaaS vendor | Processor contract, minimum fields |
| Data lake migration | Warehouse/lakehouse | Raw/history partitions, anonymization |
| API/event version migration | Event v1 → v2 | Payload minimization, CDC/upcasters |
| Merger/consolidation | Two customer catalogs | Identity resolution/duplicates |
| Archive modernization | Historical records to cold tier | Purpose/retention/hold segmentation |
| AI/RAG corpus migration | New search knowledge index | Sensitive chunks, embeddings, lineage |
| Tenant/location move | Region or ownership change | Access, residency, cross-boundary transfer |

### 3.1. Business boundaries

A **delivery service** transition does not automatically authorize transferring health-related support notes or marketing profile history. The migration contract must specify **concrete data classes and user journeys**; never use "all customers" as an unresolvable requirement.

### 3.2. Temporal boundaries

A migration may require **last 24 months active** per business decision in an illustrative scenario, yet cannot assume that rule equals valid retention. Choose **trusted anchors such as case closure, contract state, invoice status, or event time** per policy rather than simple file creation or modification timestamps.

### 3.3. Technical boundaries

The source transaction DB, change log, object store, search index, and backup are not the same asset. A map of **source-of-truth vs derived/copy** is required to avoid migrating duplicate data as independent sources.

## 4. Defining minimal goals before touching data

The starting point must be **approved business outcomes**, not a database dump command.

### 4.1. Purpose statement example

A new course enrollment system needs to:
- Verify the learner and valid course access rights.
- Display enrollment status and required progress.
- Maintain active subscriptions/entitlements.
- Retrieve valid invoices upon request.
- Support active support cases with appropriate permissions.
- Preserve evidence under holds outside ordinary serving.

It **does not need by default** to copy every chat transcript, raw ID image, marketing clickstream, expired reset token, old debugging payload, or ETL scratch file.

### 4.2. Decision questions

For each data element:
1. **Which specific task** fails without this field/record?
2. **Who are the users**, and how far do approved permissions and purposes extend?
3. **Is the source trustworthy**, and is the record still accurate/valid?
4. **Does the target need raw data** or only a status/ref/aggregate?
5. Are there **obligations, holds, or data subject rights** altering handling?
6. Is a **live copy or a separate archive/evidence store** needed?
7. Must the copy **move to a new processor/region**?
8. How will we prove **out-of-scope information was not transferred**?

### 4.3. Design principle

**Deny by default for transfer**, with an allowlist per record class and field. An owner may approve **archival preservation** without approving **normal serving**. Never use an "allow all fields" toggle to fix mapping errors.

## 5. Data inventory and full migration lineage

If you do not know where data resides, you cannot prove minimization. Create an **asset/copy inventory**, owner list, and source versions before extraction.

### 5.1. Minimum registry fields

| Attribute | Purpose |
| --- | --- |
| Safe source asset ref | Source identifier without raw customer ID |
| Record class | Customer, invoice, support ticket, session, event |
| Category/effective label | Contact, ID document, secrets, health, confidential |
| Purpose/approved consumer | Why the target app needs the data |
| Source owner/steward | Who is accountable for quality and decisions |
| System/region/tenant | Processing location and boundaries |
| Trusted lifecycle state | ACTIVE, CLOSED, DELETED, HELD, UNKNOWN |
| Retention rule and anchor | Sufficient conditions to preserve/expire |
| Source/version/hash provenance | Avoid confusing records during sync |
| Target field mapping | Allowlist, transform, and destination |
| External recipient ref | Vendor, SaaS, contractor, cloud processor |
| Copy lineage | Snapshot/staging/DLQ/archive/search/backup |
| Disposition plan | When to delete/restrict temporary copies |
| Evidence ref | Scan, test, load, reconciliation, disposal |

### 5.2. Inventory goes beyond production tables

Include **history/audit tables, object versions, legacy exports, analytics dumps, message payloads, backup snapshots, attachments, and secrets**. A system that deleted the current row may still hold the value in old versions.

### 5.3. Source-to-copy lineage

Distinguish the **business source**, **migration staging copy**, **transformed target row**, **search/cache derivative**, **backup/DR**, and **processor copy**. This is prerequisite to handling **deletion/correction propagation** and scoping incidents accurately.

### 5.4. `UNKNOWN` does not mean "no data"

Unowned S3 prefixes, uninspectable encrypted archives, systems outside sensor scope, or APIs not returning schemas are all `UNKNOWN`. Use restricted workflows and owner reviews rather than copying full raw data to "test quickly".

## 6. Classification and scope of protected data

Data minimization starts from **verified categories + intended purpose**, not solely columns named `email`/`password`.

| Data class | Examples | Migration approach |
| --- | --- | --- |
| Contact/PII | Email, phone, address | Keep only when user journey requires; role-scoped |
| Official identity | ID scan, government number | Avoid transfer if unneeded; protected archive |
| Authentication secrets | Password hash, token, private key | Reissue/rotate/migrate identity via proper workflow |
| Financial records | Invoices/payment refs | Separate operational needs vs restricted evidence |
| HR/special context | Health note, salary, sensitive status | Purpose-specific exclusion/authorization |
| Free text | Tickets/chat/attachments | Context classification, selective redaction |
| Operational telemetry | Error payloads, request metadata | Avoid migrating raw debugging data |
| Derived identifiers | Hashed email, embeddings, feature vectors | May still be linkable |
| Aggregates | Counts/cohorts | Check small-group inference |
| Public/synthetic | Sample docs | Verify provenance and absence of real data |
| Unknown data | Opaque BLOB/ZIP | Review, no silent pass |

### 6.1. Sensitive fields can hide in unexpected places

Nested JSONB fields, protobuf unknown fields, message headers, filenames, PDF metadata, custom customer attributes, audit descriptions, and RAG chunk refs can hold PII even when the main table is mapped safely.

### 6.2. Labels must be approved

Do not trust a source field self-labeled `PUBLIC`, especially under schema drift or app-admin editability. Use a **verified catalog, classification precedence, owner review, and content-safe inspection** for new fields.

### 6.3. Transformation does not automatically remove sensitivity

Email hashes, tokenization, masked identity suffixes, or embeddings may still permit identity linkage/inference. Removing a sensitive class requires a **reidentification assessment** grounded in data context, not just invoking a hash function.

## 7. Purpose, legal basis, retention, and record-specific exceptions

Migration must separate the **purpose of moving data from the purpose of continued use**. Processing authority can differ across transactional service, archive, forensic evidence, BI, and external SaaS.

### 7.1. Three distinct decision outcomes

- **`MIGRATE_FOR_SERVING`:** transfer the minimum fields/rows needed for serving and authorized.
- **`PRESERVE_RESTRICTED`:** preserve evidence/raw data per obligation without exposing it in normal apps; enforce independent roles/holds/retention.
- **`EXCLUDE_OR_DISPOSE_WITH_AUTHORITY`:** no transfer needed; handle at source/copies per approved policy—never hard-delete without authority.

Additionally, **`REVIEW_UNKNOWN`** applies if owner, purpose, provenance, current classification, or hold status is insufficient.

### 7.2. Legal holds do not apply indiscriminately

An invoice dispute hold may only cover the **invoice, payment evidence, and case-related communications**. It does not default to transferring the entire CRM profile or all prior emails. A hold ledger requires **scope, authority, issue/release, review, and access restrictions**.

### 7.3. Data subject rights during migration

Correction, deletion, restriction, access, or consent/authorization changes can arrive **during snapshot/backfill/cutover**. Use the **current authoritative rights/hold/deletion ledger** across both source and target rather than copying stale snapshot flags.

### 7.4. Retention clocks do not reset on migration

Migrating a record today does not mean its retention period starts today. Preserve the **original trusted business anchor and policy version**, never using the target insert timestamp as an excuse to extend retention.

### 7.5. Do not state universal statutory retention periods

Examples like "retain 2 years" illustrate math or hypothetical business requirements; they are not universal law for all customers/invoices. Actual obligations must be approved by **Records/Legal/Privacy/Data Owner** for the specific jurisdiction, contract, record class, and purpose.

## 8. Threat model for data migration

A migration project has distinct actors, surfaces, and failure modes to model.

| Threat/failure | How it occurs | Guardrail |
| --- | --- | --- |
| Overcollection | Full-table dump instead of allowlist | Field/row policy, mapping review |
| Unauthorized raw access | Over-privileged consultant/migration runner | Scoped identities, JIT, auditing |
| Cross-tenant leakage | Key mapping omits tenant | Tenant-scoped queries and tests |
| Shadow copies | CSV/ZIP/SQL dumps outside catalog | Staging inventory/TTL |
| Transfer to wrong recipient | Wrong SaaS tenant/region | Approved endpoint/processor checks |
| Raw logs | ETL exception echoes records | Metadata-only safe events |
| Unapproved AI analysis | Pasting sample data into models | No raw tool context unless permitted |
| CDC resurrection | Old update arriving after delete | Version/tombstone/rights fencing |
| Wrong field mapping | ID becomes phone, missing classification | Contract/schema tests |
| Broken consistency | Missing parent FK, duplicate identity | Referential reconciliation |
| Retention reset | Target `created_at=now` | Preserve lifecycle anchor |
| Rollback overwrite | Source restores old permissions/rows | Current ledger revalidation |
| Mixed masking quality | Tokens remain joinable | Re-ID risk and vault controls |
| Premature deletion | Archive/hold gets purged | Review before destructive action |
| False success | Row counts match while raw duplicates persist | Data-specific negative proofs |

### 8.1. Risk scales with accessibility

A 1 MB file containing live tokens can be riskier than 100 GB of authorized analytics. Prioritize **category/label, sensitivity, recipient, reachability, retention, and unknown copies**, not just volume.

### 8.2. Correctness and security must succeed together

A migration that loses valid invoices is bad even if bytes are minimized. A migration retaining every legacy field "for functional safety" is equally bad. Independently test **business correctness and minimization constraints**.

## 9. Privacy-by-design migration architecture

Design multiple control points so that **the source outputs only minimum projected fields**, workers read/use strictly within scope, temporary data expires, and the target cannot resurrect historical data.

~~~mermaid
flowchart LR
    A[(Legacy source and versioned records)] --> INV[Verified inventory and labels]
    POLICY[Purpose, retention, holds and rights ledger] --> DEC[Migration selection decision]
    INV --> DEC
    DEC -->|Serving permitted| PROJ[Exact row/field projection]
    DEC -->|Restricted hold| ARCH[Restricted archival handling]
    DEC -->|No need/unknown| REVIEW[Exclude or human review]
    PROJ --> STAGE[Encrypted short-lived staging]
    STAGE --> TRANS[Validated transformation and tokenization]
    TRANS --> TARGET[(Target minimum data model)]
    TARGET --> VERIFY[Functional and negative-privacy reconciliation]
    VERIFY --> CUT[Approved cutover]
    STAGE --> CLEAN[Scoped staging disposal/readback]
    POLICY --> VERIFY
    POLICY --> CUT
    CUT --> BACKUP[DR restore controls and backup lifecycle]
    CUT --> EXT[Approved recipient/copy ledger]
~~~

### 9.1. Architectural separation

The **migration planner** knows policy/owner/scope; the **extractor** holds only projection read; the **transformer** handles trusted fields; the **loader** has narrow target write permissions; the **verifier** uses safe metadata/synthetic assertions; and the **disposition worker** cleans staging with exact target and hold checks. Do not use one superuser account for everything.

### 9.2. Fail-closed and review

When classification/authorization is missing, workers must not fall back to **`SELECT *`** or full JSON serialization. Route to **`REVIEW_UNKNOWN`**, hold that record's migration job as pending, or apply restricted alternatives.

### 9.3. Do not use telemetry as a raw evidence warehouse

Audit logs only need **safe job refs, source partitions, counts, policy versions, field classes, decisions, error codes, and hashes/checksums where appropriate**; raw samples belong strictly in an authorized restricted test environment with clear purpose/retention.

## 10. Source profiling without creating a new raw data lake

Projects often need **row counts, nullability, distributions, referential dependencies, data age, quality, and sensitive-field frequency**. Not every measurement requires exporting raw records.

### 10.1. Prefer metadata and aggregates

Use **schema catalogs, database statistics, counts by approved record class/lifecycle state, metadata classification, and bounded sampled validation**. When content inspection is necessary, execute it **in-place with least privilege** where feasible; never copy entire tables onto laptops.

### 10.2. Schema discovery for JSON/free text

Legacy systems contain **`misc_fields`, `custom_attributes`, `attachment_notes`, new JSON paths, and user-defined tags**, easily exposing categories different from column names. Scan using **approved scope, sampling strategies, format validators, and contextual classification**.

### 10.3. Profiling does not equal permission to migrate

An analyst permitted to view invoice age distributions does not gain permission to export the full invoice dataset. Separate permissions for **metadata review, content sampling, raw export, and target load**.

### 10.4. Sampling biases

Sampling only recent records can miss sensitive data in older archives; top-risk sampling can inflate prevalence. Report **sample frame, strata, coverage, and confidence**—never infer from zero detections that no sensitive data exists.

## 11. Field-level minimization: the allowlist contract

Every target field must specify **purpose, source field/version, transform, category, target owner, masking/access, and retention**. A 1:1 schema copy routinely drags along legacy fields the new app never uses.

### 11.1. Illustrative mapping table

| Legacy source | Target | Needed? | Action |
| --- | --- | --- | --- |
| `customer_id` | `customer_safe_ref` | Yes | Scoped token/safe mapping |
| `verified_email` | `contact_email` | When purpose exists | Validate, normalize, protect |
| `mobile_phone` | `shipment_contact` | For delivery tasks | Scoped raw flow, restrict recipients |
| `full_passport_scan` | — | Not for normal target | Exclude; archive only if authorized |
| `internal_agent_notes` | `active_case_summary` | Active cases only | Review, minimize/redact |
| `legacy_password_plaintext` | — | No | Never migrate plaintext; redesign credentials |
| `expired_reset_token` | — | No | Exclude/revoke |
| `raw_debug_payload` | — | No | Do not migrate |
| `invoice_ref` | `billing_ref` | Yes | Preserve immutable reference |
| `invoice_legal_evidence` | `restricted_archive_ref` | Per rule | Separate restricted preservation |
| `marketing_preferences` | `consent_state` | When lawful/current | Check current authority and purpose |
| `last_modified` | `source_version` | For concurrency | Do not reset retention anchor |
| `case_closed_at` | `retention_anchor` | Per record class | Preserve trusted original |
| `old_event_payload_json` | `minimal_status_event` | When needed | Project allowed fields only |

### 11.2. Nullable columns are not a reason to copy

A nullable target column does not authorize dumping unmapped legacy custom fields into it. Unmapped fields should be **excluded/pending review** rather than stuffed into a generic **`extra_json`** catch-all "to avoid losing data".

### 11.3. Nested and derived fields

A transformer may generate **full name, address string, identity hash, or feature value** from multiple fields. Category and recipient controls must evaluate both **input sensitivity + output inference/linkability**, never trusting the output column name alone.

### 11.4. Testing transformation accuracy

Normalizing Unicode emails, phone formats, or currencies/timezones requires **functional tests**. Minimization must not corrupt permissions/identity resolution; if data is insufficient to preserve operations, **review approved limited fields** instead of dropping checks.

## 12. Row-level selection and record states

Even with the right field allowlist, migrating **all rows** can remain excessive. Define predicates based on **record lifecycle, purpose, retention, holds, deletion ledger, and correctness**.

### 12.1. Distinct record sets

| Row class | Example | Illustrative decision |
| --- | --- | --- |
| Active account/contract | Service currently active | Migrate minimum serving fields |
| In-progress support case | Unfinished case | Migrate case essentials |
| Closed historical case | No longer used by normal app | Evaluate archive/retention |
| Invoice under valid hold | Dispute evidence | Restricted preservation, no normal serving |
| Verified deletion pending | Valid subject deletion request | Restrict and follow authoritative resolution |
| Soft-deleted row | Hidden from normal reads | Do not resurrect, evaluate retention |
| Expired session/token | Authentication ended | Exclude/revoke |
| Duplicate stale profile | Erroneous or duplicate record | Identity merge/reconciliation review |
| Unclassified record | Unknown owner/data category | Quarantine/review, not automatic export |

### 12.2. "Active" must reflect business state, not just a flag

A legacy row marked `ACTIVE` may lack any real purpose if the service already ended. Check **contract state, paid entitlement, effective dates, customer relationship, and business owner confirmation** rather than relying solely on an old boolean.

### 12.3. Tombstones and deleted IDs

Do not simply select **`WHERE deleted_at IS NULL`** if migration CDC will emit old updates; enforce a **deletion ledger, source versions, anti-resurrection rules**, and race-condition tests.

### 12.4. Row filters and tenant queries

In multi-tenant sources, every selection requires **trusted tenant scope + record-level authorization**; never trust an unverified tenant ID from source payloads or command-line options.

## 13. Referential integrity when trimming data

Reducing data must not break **foreign keys, business consistency, access scope, or verifiability**. Dropping customer parents arbitrarily while migrating orders can leave orphan records or break billing.

### 13.1. Three strategies to preserve relationships

1. **Minimum active parent:** migrate the minimal parent record required for active children.
2. **Opaque reference:** retain a stable non-identifying reference to link records when business rules permit without migrating the full profile.
3. **Restricted archive relationship:** store evidence and links in a separate archive, accessible only via authorized workflows.

The right option depends on **record class, purpose, authorization, retention, and domain constraints**. Never use one universal token capable of joining across every product without cross-purpose linkage checks.

### 13.2. Foreign keys and composite tenancy

In multi-tenant targets, foreign keys should preserve **tenant + canonical identity**, not merely source integer IDs that can collide across systems. Test **cross-tenant FK rejection, duplicate imports, sequence resets, and soft-delete states**.

### 13.3. Multi-source identity merge

Two CRMs sharing an email do not guarantee the same person; conversely, an email change does not prove two different subjects. Identity resolution requires an **approved matching purpose, confidence scores, human review for ambiguous cases, and provenance**, avoiding merged profiles that expose data outside valid relationships.

### 13.4. Reconciliation goes beyond row counts

Two systems both holding 1,000,000 rows can still contain 10,000 wrong tenant mappings or field leaks. Verify **stable business keys, referential invariants, aggregate outcomes, authorization, and data minimization negative assertions**, not solely `COUNT(*)`.

## 14. Historical data, archives, and legal preservation

A clean architecture separates the **minimum serving target** from the **restricted archival/evidence store**. Archives are not infinite dumping grounds.

### 14.1. Which historical data must be preserved?

Records like **invoices, regulated records, dispute evidence, signed contracts, and support case attachments** may carry retention obligations. However, each class has its own **trigger, duration, authority, recipients, access controls, and disposition**.

### 14.2. Do not move archives into the app just for query convenience

If the new product does not need raw historical documents for daily operations, design a **scoped archive lookup** via a separate service with case-level authorization instead of importing raw docs into primary API tables. Archives require **copy inventories, search restrictions, and approved retention**.

### 14.3. Holds and normal access differ

A legal hold requires preserving exact scoped data, **not granting marketing, BI, AI, or support staff broad reuse rights**. Hold metadata must include **issuing authority, review status, and release workflow**, not merely a `legal_hold` boolean.

### 14.4. Retention age must carry forward

The migration date does not reset expiry. Store the **original business anchor/record class/policy version** if needed downstream to calculate due dates, or query a reconcilable authoritative lifecycle ledger. Never pretend target `created_at=now` is the true age.

### 14.5. Records with unclear legal status

When an archive contains mixed data that cannot be classified immediately, place it into **restricted review** rather than bulk-migrating or deleting it on your own. Assign an owner and review deadline, and report `UNKNOWN` in KPIs.

## 15. Masking, tokenization, redaction, and anonymization during migration

Choose transformations based on **purpose and recipient**, not random features available in a migration tool.

| Technique | When appropriate | Limitations |
| --- | --- | --- |
| **OMIT** | Target does not need the field | Fails task if field is actually required |
| **REDACT** | Strip sensitive content from exports/logs | Must check hidden metadata/layers |
| **PARTIAL MASK** | Views needing partial recognition | May remain linkable |
| **TOKENIZE** | Maintain linkage within limited scope | Vault, resolver, and joinability risks |
| **PSEUDONYMIZE** | Reduce direct identity exposure | May still qualify as personal data |
| **AGGREGATE** | Only group-level metrics needed | Small-cell/multi-query inference |
| **TRANSFORM/GENERALIZE** | Region instead of street address, date buckets | Precision loss may affect business logic |
| **SYNTHETIC DATA** | Development/testing | Must validate zero real samples used |
| **ENCRYPT** | Protect data in transit/at rest | Authorized readers still obtain plaintext |
| **ANONYMIZE** | No subject-level linkage needed | Requires substantive reidentification assessment |

### 15.1. Minimize before masking

If the new service does not need birthdate, do not **transfer a masked birthdate** just because a masking function exists. **Dropping fields before extraction** is usually more effective and shrinks copy surfaces.

### 15.2. Mask at the right trust boundary

If raw production data is copied to a third-party cloud staging area before masking, data has already crossed a **processing boundary**. When policy forbids it, transform **in-place/at source or inside an approved restricted environment** prior to transfer.

### 15.3. Deterministic tokens can enable cross-purpose joins

An enterprise-wide deterministic token can link datasets that the business lacks authority to combine. Prefer **purpose/tenant-scoped keyed tokens**, strict resolver permissions, rotation, and auditing where appropriate; tokens still carry risk given side information.

### 15.4. Anonymization is not mere hashing

`Hash(email)` is vulnerable to dictionary matching over common emails; small statistical cohorts also risk reidentification. Only conclude data is anonymous after an **assessment**, never solely from the transform name.

### 15.5. Secrets should not be "migrated then masked"

For refresh tokens, API keys, or legacy plaintext passwords, apply **reissue/rotation/invalidation and credential-store redesign** per owner-approved plans. Data migration is not an occasion to copy live credentials into test or logging systems.

## 16. ETL/ELT pipelines and transform execution

ETL pipelines must **enforce exact schema projection, row selection, transformations, and destination constraints**. Querying `SELECT *` across an entire table and dropping columns in the target warehouse still pulls unnecessary data through extract/transport/staging.

### 16.1. Filter as close to the source as possible

Prioritize:
- **Source query projection:** select only approved columns and rows.
- **Source-side policy checks:** tenant, purpose, lifecycle state, rights/holds.
- **Destination schema contract:** reject unexpected attributes.
- **Transformation stage:** process only permitted fields; retain no raw sidecars.
- **Target loader:** write scoped/validated DTOs.
- **Post-load readback:** confirm both included and excluded fields/rows.

### 16.2. Pipeline event states

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> POLICY_REVIEWED
    POLICY_REVIEWED --> EXTRACT_ALLOWED: owner and scope verified
    POLICY_REVIEWED --> RESTRICTED_PRESERVATION: valid scoped hold
    POLICY_REVIEWED --> QUARANTINE_REVIEW: unknown rule or source
    EXTRACT_ALLOWED --> EXTRACTED_MINIMUM
    EXTRACTED_MINIMUM --> TRANSFORMED_APPROVED
    TRANSFORMED_APPROVED --> LOADED_STAGED
    LOADED_STAGED --> RECONCILED
    RECONCILED --> CUTOVER_READY
    CUTOVER_READY --> SERVING_AUTHORIZED
    CUTOVER_READY --> ROLLBACK_RESTRICTED: failed gates
    EXTRACTED_MINIMUM --> FAILED_REVIEW
    TRANSFORMED_APPROVED --> FAILED_REVIEW
    FAILED_REVIEW --> DISPOSE_TEMP_COPIES
    SERVING_AUTHORIZED --> DISPOSE_TEMP_COPIES
    DISPOSE_TEMP_COPIES --> VERIFIED_IN_SCOPE
~~~

### 16.3. Transforms need a schema evolution contract

If a source adds **`identity_document_image`** in JSON, the legacy contract must not automatically serialize the whole object. **Reject unknown fields** or isolate/review per requirement; schema registries/column allowlists must be tested across versions.

### 16.4. Error handling must not echo payloads

Exceptions can log **`bad_row`, `rejected_value`, raw SQL, serialized DTOs, or stack variables** into logs/DLQs. Log **safe job refs, partitions, record refs, error classes, and policy versions**; keep raw evidence only inside restricted case workflows when strictly needed.

### 16.5. Idempotency and partial retries

A partition may succeed while the loader times out and retries. Use **stable migration run IDs, source-version-bound keys, and business-level exactly-once outcomes via idempotency/reconciliation**, avoiding duplicate copies and corrupted retention.

### 16.6. Do not keep raw sidecars "for debugging"

An **`original.csv`** sitting beside **`clean.csv`** is easily forgotten. If a raw copy is strictly required for recovery, it needs an **approved purpose, restricted storage, expiry/hold, owner, and evidence**—never keep indefinitely.

## 17. Staging: where data often lingers beyond expectations

Staging encompasses **temp tables, database schemas, object buckets, stream topics, Spark shuffle/cache, local worker disks, network transfer caches, multipart uploads, batch exports, and notebook files**.

### 17.1. Designing bounded staging

Each run needs:
- **Unique run-scoped namespace** and owner.
- **Expected assets and permitted fields**, tenant/region.
- **Minimal access** scoped to worker identity—no broad analyst reads.
- **Encryption/key policy** and network restrictions.
- **Timebox + disposition action**, covering paused/failed jobs.
- **Version and copy inventory**, including snapshots/multipart temps.
- **Audit metadata** free of raw values.
- **Completion readback** after cleanup.

### 17.2. TTL configuration is not proof that bytes were deleted

Bucket lifecycle rules may apply only to current versions, leaving **noncurrent versions, replicas, object locks, and backups**. Staging cleanup must match **store semantics and scope evidence**; never equate `DELETE` success with global erasure.

### 17.3. Staging cleanup fails when a job is killed

If cleanup only runs inside a process `finally` block, worker crashes or kills leave files behind. Deploy an **independent janitor/reconciliation scheduler** that detects **orphan run namespaces** and conducts hold-aware owner reviews.

### 17.4. Do not use shared temp directories

A shared temp folder can leak data across tenants/runs or suffer accidental deletions. Separate **exact paths, logical ownership, safe UIDs, and ACLs**, avoiding wildcard cleanup where unrelated user data exists.

### 17.5. Staging backups and versioning

If staging resides in an auto-snapshotted environment, backup retention may outlast staging TTL. Inventoried copies must link **snapshot ID/source scope, DR purpose, retention, and deletion/restore controls**.

## 18. CDC, dual-write, and incremental synchronization

Post-snapshot change synchronization is prime territory for **resurrecting deleted data**, reintroducing stripped fields into new schemas, or resetting retention clocks.

### 18.1. Snapshots + change logs do not guarantee business order

A safe design establishes a **consistent snapshot watermark, log position/LSN, source version, event ordering, conflict resolution, and retries**. Never apply a stale update after a delete simply because a worker lagged.

### 18.2. Event projections must be minimal

CDC can emit **full before/after rows**. If downstream consumers only need `account_status` and a safe ID, producers/connectors must enforce a **field allowlist/minimal event contract** or an authorized restricted transform boundary. Do not rely on consumers dropping fields after transport already distributed raw data to multiple recipients.

### 18.3. Tombstones and rights

Delete events must win against retries and late upserts. Targets must check the **current rights/deletion ledger and monotonic versions**, not just "last arrival wins". Broker tombstones/compaction also do not automatically delete consumer/backup copies.

### 18.4. Dual-write is more complex than one-way copy

When both source and target accept writes, each side has **deletions, corrections, owner/access controls, classifications, and retention**. Establish a **single authority per entity/state** or a safe conflict protocol—never trust client-supplied `last_updated` as authority.

### 18.5. Mandatory concurrency tests

- Validated delete arriving **between snapshot and CDC replay**.
- Category changing from `INTERNAL` to `RESTRICTED`.
- Legal hold issued or released during cutover.
- Source record changing tenant/ownership.
- Stale update arriving after a newer delete.
- Duplicate events/retries and log gaps.
- Reused ID belonging to a different subject.
- Target temporarily unavailable while DLQ holds raw payloads.
- Rollback restoring an old snapshot with invalidated grants.

### 18.6. Replacing full images with field deltas

Where feasible and semantically valid, publish **minimal change events** instead of full records. However, if consumers must reconstruct state, provide **safely projected state, versions, and reconciliation** without assuming every change is representable without authorized context.

## 19. Migration logs, metrics, traces, and error artifacts

Observability must be sufficient to investigate migration correctness without creating a **secondary PII archive**.

### 19.1. Safe event schema

Example:

~~~json
{
  "event_code": "MIGRATION_PARTITION_VALIDATED",
  "safe_run_ref": "mig-run-opaque-101",
  "source_class": "active_enrollment",
  "source_version_ref": "snapshot-watermark-17",
  "policy_version": "data-min-migration-v3",
  "partition_ref": "partition-opaque-009",
  "selected_row_count": 1000,
  "loaded_row_count": 1000,
  "unexpected_field_count": 0,
  "unverified_copy_count": 0,
  "result": "PASSED_WITH_SCOPED_EVIDENCE",
  "raw_personal_data_included": false
}
~~~

This is **synthetic telemetry**. Counts and refs may still be linkable if joined, so enforce **RBAC, retention, and safe access**.

### 19.2. Do not log rejected records to the DLQ by default

A parser failing on special characters in a document might dump the **entire JSON** into the DLQ. Use **safe error classes, schema field paths, and safe row refs**, or a restricted quarantine with TTL/owner if keeping the original for remediation is unavoidable.

### 19.3. Metric labels are not places for customer IDs

Do not embed emails, phone numbers, full paths containing user names, or access tokens in **Prometheus-like labels, trace baggage, log URLs, or Grafana dashboards**. Choose **low-cardinality status/category/store/ref-safe labels**.

### 19.4. Auditing minimization

Track **fields excluded by rule, rows excluded by reason code, unknowns, and blocked PII transport attempts** without storing raw values. If checksum/cryptographic evidence is needed, use **keyed, scoped, purpose-limited proofs** to prevent dictionary lookup on low-entropy PII.

### 19.5. Risk alerts

A **newly discovered sensitive field in ETL output**, a run targeting an unapproved region, or a source-to-target access bypass may require immediate containment. Do not alert solely on row count mismatches.

## 20. Object storage, documents, images, and metadata

Migrating file/object stores does not just copy file bodies; filenames, tags, ACLs, object versions, OCR text, and metadata can also be sensitive.

### 20.1. Documents have multiple layers

- PDF text layers, scanned images, embedded attachments, and form fields.
- EXIF, document properties, authors, GPS/timestamps.
- Object metadata/tags containing emails/case titles.
- Filenames and directory structures containing raw identifiers.
- Noncurrent versions/replicas, archives, and multipart uploads.

A PDF with a black rectangle over an ID while retaining searchable underlying text is not **proper redaction**. Test **file bytes + extracted text in approved tests**, not just visual previews.

### 20.2. File-selection allowlist

When the new app only needs a customer avatar thumbnail, do not migrate the **entire verification dossier**. Separate **object category, link to source record, purpose, effective ACL, and last needed event**; lacking provenance goes to `REVIEW_UNKNOWN`.

### 20.3. Signed URLs and access

Signed URLs and presigned object links may appear in logs, CSVs, and tickets. Migration must restrict **expiration, recipient, and path/tenant scope**, avoiding copying pre-authorized URLs as display data.

### 20.4. Object versioning/lifecycle

Copying a current object does not remove old versions; a delete marker is not secure erasure. If source copies must be disposed of, perform **version-aware operations honoring legal holds/locks, replication, snapshots, and verification constraints**.

### 20.5. File transformation and integrity

If compressing, redacting, transcoding, or normalizing, maintain **content provenance and semantic tests**; do not automatically assume a changed content SHA is corruption during intentional transformation, nor treat a matching byte hash as proof of correct permissions.

## 21. Queues, event buses, and dead-letter copies

Migration messages can contain sensitive data across **headers, keys, payloads, retries, DLQs, and connector spools**.

### 21.1. Constrain payloads at the producer

An event such as `ShipmentStatusChanged` only needs **`shipment_safe_ref`, `status_code`, `occurred_at`** if consumers do not require contact data. Publishing the full `CustomerEntity` and trusting consumers to drop phone numbers still constitutes oversharing on the bus.

### 21.2. Retries do not reset due dates

A failed event requeued with a new `created_at` does not automatically extend the payload's lawful purpose/retention. Use the **original event/purpose anchor and `first_seen_at`**; broker TTL is technical and does not override record-class rules.

### 21.3. DLQs need owners and lifecycles

Poison messages can outlive the main topic. Enforce **restricted quarantine, owners, record categories, bounded retry/redrive, disposal policies, and telemetry-safe error codes**; do not let the DLQ become an ungoverned data warehouse.

### 21.4. Compaction/replay

Broker tombstones have engine-specific semantics; old segments, replicas, consumers, local state stores, and backups may remain. When replaying into the target, reapply **current deletion/authorization/retention rules** rather than treating archived events as current permissions.

## 22. Development, testing, and performance rehearsals

One common leak vector is copying production dumps into dev/test environments to test migrations before protective policies are enforced.

### 22.1. Synthetic-first

Generate **synthetic datasets** preserving relational constraints, edge cases, Unicode, skewed distributions, and volume needs; do not treat a filename like `sample.csv` as proof of fake data. Rare/complex cases can be modeled without copying real individuals.

### 22.2. When production-like data is required, enforce strict approval

Integration testing sometimes needs an **approved limited subset** using source-side static masking/tokenization and clear processing authority. Ensure **no raw copy leaves the restricted source before transformation**, with mapping vaults protected for linkability and retention.

### 22.3. CI and developer machines are data stores

Inventory **runner workdirs, build artifacts, Docker volumes, local databases, screenshots, test reports, logs, Git history/LFS, cloud sync, and ticket attachments**. Removing a container does not automatically remove named volumes or remote artifacts.

### 22.4. Performance benchmarks do not need raw PII

Minimization does not mean tests skip realistic load/variance. Use **synthetic volumes, distributions, and referential patterns**, and if sampling statistical shapes is necessary, evaluate privacy/small-group inference and purpose.

### 22.5. Test cleanup and negative proofs

After rehearsals, require **staging cleanup readbacks, no live credentials, no raw personal records outside approved environments, artifact expiry, and owner verification**. When a scan connector is unsupported, report `UNKNOWN`; never mark `PASS` due to a missing sensor.

## 23. Migrating to SaaS/cloud and external processors

Moving systems to a vendor or cloud introduces a **new processor/recipient/access location**, potentially affecting approved purposes, residency, onward transfers, and retention.

### 23.1. Record recipients precisely

Not just "cloud provider": specify **tenant/account, region, storage service, support access scope, backup and monitoring processors, and subprocessors** per contract. Do not assume choosing a region for the primary DB puts all support logs/DR in that same region.

### 23.2. Minimal transfer contracts

A CRM SaaS needing only **active customer contact and service status** may not need identity scans, payment instruments, incident details, or raw chat archives. Export schema allowlists and provider feature settings must be approved.

### 23.3. Returning/deleting vendor staging/copies

Post-cutover, a provider may retain **import files, rejected rows, support debugging exports, versioned uploads, or backups**. Track **`transferred`/`acknowledged`/`processed`/`disposition requested`/`provider attested`/`verified in scope`/`unknown residual`**; HTTP 200 is not proof that all copies were deleted.

### 23.4. Data transfer authorization

Obligations under privacy law, contracts, cross-border restrictions, and subject statuses must be confirmed by **Legal/Privacy/vendor owner** based on actual context. Do not impose a universal TTL or claim every cloud transfer is lawful simply because encryption is enabled.

### 23.5. Prevent backdoor channels

Consultants/engineers must not send raw customer CSVs via personal email, shared drives, or generative AI assistants to "help convert". Provide an **approved secure transformation environment**, synthetic reproductions, and restricted escalation paths.

## 24. AI, search, embeddings, and migration of derived data

Migrating knowledge bases, recommendation features, or AI tutors can multiply data across **chunks, embeddings, vector indexes, prompts, retrieval logs, evaluation datasets, and model provider caches**.

### 24.1. Select the corpus by current purpose

If a support knowledge base only needs FAQ articles, do not migrate full customer tickets holding identity information into the RAG vector index. Establish **approved document classes/source versions, public/internal/secret boundaries, retention, and per-chunk ACLs**.

### 24.2. Transform before embedding

If source chunks contain unnecessary PII, **redact/remove or aggregate** before calling the embedding provider; do not wait for the model to generate an answer before masking. Vectors themselves can link back to sources and require classification/lineage.

### 24.3. Provider features and retention

A model API may have distinct prompt/trace caching, file uploads, evaluation tools, function calls, and regional processing. Verify **specific provider/tenant/feature settings and contracts**; never equate "not used for training" with zero retention.

### 24.4. Reindexing and resurrection

A clean post-migration vector index can be rebuilt from an **old unfiltered snapshot** and resurrect deleted subjects. Filter against the **current rights, deletion, and classification ledger**, and run negative assertions during backfills/replays/restores.

### 24.5. Model training datasets

If migration involves model training/evaluation, handling of **training data, checkpoints, feature stores, and model memorization risk** requires specialized assessment. Deleting a source file does not prove the model forgot everything; avoid overclaiming.

## 25. Protecting transit, keys, and processing privileges during migration

Data minimization does not replace **confidentiality, integrity, and access control**, nor can encryption substitute for minimization. Moving less data while strongly protecting what must move are twin responsibilities.

### 25.1. Least-privileged service identities

Separate identities for **metadata profiling, source extraction, transformation, target loading, reconciliation, restricted archival, and staging cleanup**. One executor should not simultaneously hold rights to **read all tenants, modify sources, delete targets, inspect secrets, and list every backup**.

### 25.2. Credential lifecycle

Migrations often create **temporary database users, IAM roles, TLS client certs, secret mounts, signed URLs, and encryption key grants**. Require approval, rotation/expiry, narrow scope, and **post-migration revocation**. Never embed secrets in YAML, job logs, SQL scripts, or tickets.

### 25.3. Encryption and key boundaries

Apply transit/at-rest protection aligned with policy, while auditing **who can decrypt, key region/provider, access logs, source/key revocation, and snapshot, staging, and processor copies**. Key rotation does not automatically erase plaintext previously downloaded.

### 25.4. Integrity and provenance

Use **trusted source versions, bounded checksums, and signed manifests** where appropriate to verify transfer completeness, but avoid logging unkeyed hashes of low-entropy PII due to dictionary matching risks. Matching checksums verify neither authorization nor minimization.

### 25.5. Network and egress allowlists

Permit only **approved source→staging→target endpoints** and connector identities. Any fallback to personal clouds, Slack/email, unapproved AI, vendor support uploads, or alternate regions must be treated as a **new transfer requiring review**, never silently permitted due to urgency.

## 26. Retention, data subject rights, deletion, and holds during migration

Migration is a period where record state changes continuously. A record eligible at snapshot time may no longer be servable at cutover.

### 26.1. Distinguish four time concepts

1. **Business anchor:** case closure/contract termination/invoice finalization.
2. **Data correction/deletion/restriction event:** governs current rights.
3. **Migration observation/`loaded_at`:** serves operations, not a standalone retention anchor.
4. **Backup/snapshot creation and expiry:** DR preservation schedule, separate from source subject lifecycles.

Using `loaded_at` as the retention clock for legacy data can extend retention of an expired-purpose record by an entire new cycle without authority.

### 26.2. Deletion ledger as a mandatory input

When valid erasure/correction/restriction events arrive, migration planners/CDC/rollbacks must read the **current authoritative ledger** keyed by **safe source ref, tenant, record version, effective event time, legal hold/exception state, and approved action**.

### 26.3. Do not delete records under holds automatically

Under an authorized hold, records may be **preserved restricted** in a scoped archive rather than entering normal serving. Legal obligations or unprocessed external copies may exist; report **`PRESERVED_AUTHORIZED`** with review dates rather than marking `DONE-ERASED`.

### 26.4. Holds issued between scan and action

If migration cleanup/purge was pre-approved and a hold arrives afterward, **recheck immediately prior to destructive actions** using version fencing/transactional coordination. A plain `if` check does not guarantee atomicity in distributed systems.

### 26.5. Never promise global deletion

Deleting a target row does not prove **WAL/MVCC, source backups, staging object versions, CDC segments, or vendor downloads** have disappeared. Report verification per **specific store/version/readback**, tracking external/backup residuals separately.

### 26.6. Inaccurate data

A subject correction request or source entity merge mid-migration can create **duplicate stale target rows**. Reconciliation must apply the **current identity/ownership/classification/access state** rather than blindly copying v1 into target v2.

## 27. Cutover gates: when is switching to target allowed?

Cutover is the **decision to serve users from the new system**, not merely switching DNS. Both **business gates** and **security/minimization gates** must pass together.

### 27.1. Proposed gates

| Gate | Requirement |
| --- | --- |
| Source inventory | Sources/record classes have owners and approved scope |
| Classification | Sensitive/unknown fields handled per policy |
| Selection | Field/row allowlist tested, no unexpected columns |
| Purpose/rights | Current status/hold/deletion rights applied |
| Tenant and access | Target RLS/authz/role grants tested |
| Referential integrity | No unauthorized orphan/cross-tenant links |
| Data quality | Business invariants/reconciliation within approved tolerance |
| Copy inventory | Staging/CDC/DLQ/vendor/backup owners and lifecycles |
| Logs/observability | No raw PII/secret leakage in run errors |
| Secret handling | Credentials no longer needed are revoked |
| CDC watermark | Gap/order/replay conflicts resolved |
| Dry-run result | Synthetic/limited authorized test success |
| Rollback readiness | Rollback includes current rights and hold revalidation |
| Privacy-negative proofs | Excluded data/fields/tenants absent in target serving |
| Evidence | Versioned report with UNKNOWN/pending explicitly stated |
| Sign-off | Data Owner/Engineering/Security/Privacy per scope |

### 27.2. Never rely on a single "all green" flag

A 100% row reconciliation rate cannot override a **high-risk raw identity export** or an **unverified deletion event**. Some low-risk pending tasks may be accepted with documented approval, whereas **critical rights/authz/secret leakage** requires containment before serving.

### 27.3. Feature flags and shadow reads

When running **shadow reads** comparing source and target, never write raw fields to comparison logs or external analytics. Use **safe semantic checksums, business invariants, and metadata aggregates**, keeping full mismatch evidence restricted by purpose.

### 27.4. Canaries must be properly segmented

Select **authorized tenants/record classes**, ensuring testers cannot see other users' PII; canary outputs and telemetry obey the same data masking/minimization. Never paste random real customer screenshots into release notes.

## 28. Rollback, disaster recovery, and anti-resurrection

Rollbacks easily break current data rights: the old system may lack valid deletions/restrictions applied in the new one, or rolling back targets from old snapshots may restore stripped raw fields.

### 28.1. Rollback is not a binary reversal

Returning to the legacy database/source requires revalidating **current deletions, corrections, classifications, access grants, business updates, tenant ownership, and the retention/hold ledger**, never treating snapshot permissions as authority.

### 28.2. Rollback matrix

| Pre-rollback event | Risk when restoring snapshot | Safety condition |
| --- | --- | --- |
| Subject was validly deleted | Row reappears | Reapply deletion ledger before serving |
| User changed consent/purpose | Old preference becomes active | Current authority checks |
| New legal hold issued | Evidence gets purged | Recheck hold before cleanup |
| Hold released | Raw record remains accessible | Current restriction/disposition |
| Tenant changed ownership | Cross-tenant reads | Re-evaluate authorizations |
| New sensitive field discovered | Raw legacy column revived | Current classification/projection |
| Secret rotated/revoked | Old token accepted again | Revalidate credential authority |
| Invoice updated | Stale financial state | Business reconciliation |
| Source/target dual-write diverged | Conflict/corruption | Approved conflict protocol |

### 28.3. Keep rollback datasets minimal

Avoid keeping a full raw production copy in a generic staging bucket "just in case" if **restricted source backups/transaction logs, selective restores, or schema-reversible migrations** suffice. If a rollback snapshot is necessary, enforce **exact purpose, owner, access, expiry/hold, region, and tested retrieval controls**.

### 28.4. Restore rehearsals

Rehearse recovery **in an isolated environment** using synthetic/test data or authorized restricted production-like scope. Confirm:
- Still-valid data restores accurately.
- Deleted subjects and revoked grants are **not served**.
- Legal holds remain preserved per case.
- Current target/source classification/retention policies are applied.
- Logs/exports during restore create no unnecessary raw copies.

### 28.5. Ending the rollback window

When the approved rollback period expires, dispose of **old snapshots, temporary reverse sync state, stage/worker disks, and fallback credentials** per policy; never let "maybe needed later" turn into indefinite retention.

## 29. Verification: proving transferred data is the necessary minimum

A migration can be functionally accurate yet exceed scope. Verification requires **positive assertions (needed data present)** and **negative assertions (unnecessary data absent)**, plus copy lifecycle tracking.

### 29.1. Five dimensions

1. **Source selection correctness:** only approved row classes/records.
2. **Field projection correctness:** only approved columns/JSON paths.
3. **Transformation correctness:** values/labels/access semantics fit purpose.
4. **Consumer correctness:** apps/APIs/events/search/AI receive no unnecessary raw data.
5. **Residual-copy correctness:** staging/backup/vendor/DLQ dispositions tracked.

### 29.2. Testing negative rules

Examples:
- No **expired session tokens** in target.
- No **raw `identity_scan` bytes** in the transactional customer service.
- No **legacy free-text notes** in ordinary exports.
- No **deleted subjects** reappearing after CDC/replay.
- No Tenant A data in Tenant B responses/partitions.
- No **unknown JSON properties** passed through into APIs.
- No **raw request/row payloads** in ETL logs.
- No destinations **outside the approved region/recipient register**.
- No **unowned staging copies** past the disposal window.

### 29.3. Stratified reconciliation totals

A sound report displays **source eligible, selected, excluded by approved rule, held restricted, unknown quarantined, loaded, rejected, corrected, missing, duplicate, and tombstoned**. Ensure counts belong to the **same as-of snapshot and unit**; never sum file objects with database rows.

### 29.4. Hashes/checksums are insufficient

Use **versioned checksums** for allowed fields/records and data integrity, but do not hash raw phone numbers and publish the hashes. Low-entropy hashes can be guessed; matching checksums also do not prove **purpose/ACL/retention/recipient** correctness.

### 29.5. Evidence tiers

| Evidence state | What can be concluded |
| --- | --- |
| PLANNED | Rules/scope declared |
| EXTRACTED | Extracted per run log, not yet verified at target |
| LOADED_ACK | Loader reported accepted, serving not verified |
| RECONCILED_IN_SCOPE | Compared allowed schemas/rows/business invariants |
| NEGATIVE_ASSERTIONS_PASSED | Tested excluded data within scope |
| SERVING_VERIFIED | Target actual queries/authz/filters pass |
| TEMP_DISPOSED_VERIFIED | Staging copies checked for disposal in scope |
| EXTERNAL_ATTESTED | Vendor confirmed per contract/scope |
| PRESERVED_RESTRICTED | Valid hold/archive, not ordinary serving |
| PENDING_OR_UNKNOWN | Insufficient observation or evidence |

**Never use `LOADED_ACK` or exit code 0 to declare global successful minimization.**

## 30. Policy-as-code: the minimal migration contract

The YAML below is an **internal illustrative model**, not a default configuration for Spring Batch, Debezium, Airflow, Kafka, PostgreSQL, or cloud providers. It must be **translated into authorizations, selectors, schema contracts, state-based approvals, store adapters, and runtime checks**.

~~~yaml
policy_id: data-minimization-migration-v3
policy_version: 3
state: APPROVED_POLICY_EXAMPLE
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
topic: Data minimization during migration

migration_goal:
  id: legacy-crm-to-minimal-service
  owner_ref: customer-data-owner
  business_purpose: service-current-customers-and-active-cases
  destinations:
    - customer-service-target
    - restricted-records-archive
  region_and_processor_register: approved-recipient-register-v3
  unapproved_new_recipient: DENY
  current_actor_authority_required: true

sources_of_truth:
  inventory: verified-source-and-copy-inventory
  classification: category-label-and-source-provenance-catalog
  lifecycle: trusted-business-status-and-anchor-ledger
  retention: versioned-record-class-schedule
  holds: authorized-scoped-holds-register
  deletion: current-deletion-correction-restriction-ledger
  tenant_authorization: approved-service-identity-scopes

defaults:
  unknown_field: REJECT_AND_REVIEW
  missing_purpose: EXCLUDE
  missing_owner: QUARANTINE_METADATA_ONLY
  unsupported_object: REVIEW_NO_RAW_EXPORT
  unverified_legal_hold_candidate: PAUSE_DESTRUCTIVE_ACTION
  deletion_status_unresolved: RESTRICT_AND_RECHECK
  client_classification_override: DENY
  unauthorized_recipient: DENY
  bulk_select_star: DENY
  raw_dump_to_developer_or_external_ai: DENY
  error_logs_with_full_record: DENY
  preserve_original_retention_anchor: true
  target_insert_time_as_retention_anchor: false

serving_record_classes:
  - class_ref: active-customer
    source_ref: crm-customers
    owner_ref: customer-data-owner
    approval: APPROVED_FOR_SERVING
    eligible_when:
      - verified-current-active-business-state
      - no-current-authoritative-deletion-or-restriction
      - exact-tenant-authority
    allowed_fields:
      - source-safe-ref
      - verified-current-contact-if-needed
      - customer-service-status
      - current-access-flags
      - original-lifecycle-anchor-ref
    forbidden_fields:
      - legacy-password-or-refresh-token
      - unrestricted-identity-scan
      - old-free-text-debug-payload
      - expired-marketing-tracking
    transform:
      source-safe-ref: approved-tenant-scoped-token-mapping
      verified-current-contact-if-needed: destination-purpose-projection
    target: customer-service-target

  - class_ref: in-progress-support-case
    source_ref: support-cases
    owner_ref: support-records-owner
    approval: APPROVED_FOR_SERVING
    eligible_when:
      - case-currently-assigned-and-active
      - approved-support-purpose
      - no-unresolved-deletion-authority
    allowed_fields:
      - case-safe-ref
      - current-status
      - approved-minimal-summary
      - support-access-scope
      - original-closure-anchor-ref
    free_text_handling: RESTRICTED_CONTEXT_REVIEW
    raw_attachments: NOT_IN_NORMAL_SERVING

restricted_archives:
  - class_ref: invoice-dispute-evidence
    owner_ref: financial-records-owner
    required_authority:
      - verified-retention-obligation-or-scoped-hold
    target: restricted-financial-evidence-store
    normal_api_serving: DENY
    access: CASE_SCOPED_ONLY
    preserve_trusted_original_anchor: true
    hold_review_and_release_required: true

extract_controls:
  required:
    - source-field-allowlist-not-select-star
    - record-class-and-lifecycle-filter
    - trusted-tenant-scope
    - source-version-and-watermark
    - approved-recipient-and-purpose
    - pre-extract-classification-and-rights-check
  maximum_raw_snapshot_scope: EXACT_APPROVED_PARTITIONS
  unknown-json-path: REJECT_OR_QUARANTINE
  no_payload_logging: true

staging:
  namespace_per_run: true
  allowed_regions: approved-migration-regions
  access: least-privileged-run-scoped
  encrypted_in_transit_and_at_rest: true
  raw_dump_outside-approved-boundary: DENY
  snapshot_and-noncurrent-version-inventory: true
  disposal:
    due_rule_ref: approved-staging-lifecycle
    independently_scheduled_janitor: true
    legal_hold_recheck: true
    actual-readback-required: true
    external_unknowns_remain-open: true

cdc_and_dual_write:
  snapshot_watermark_required: true
  source-version-fencing: true
  rights-and-deletion-ledger-before-apply: true
  tombstone_propagation: true
  no-resurrection-on-late-upsert: true
  allowed-event-fields-only: true
  full-before-after-transport: RESTRICT_AND_REVIEW
  dlq_owner_and-lifecycle: required
  retry_does_not-reset-retention-anchor: true

validation:
  positive_checks:
    - business-entity-and-state-integrity
    - tenant-and-record-access-correctness
    - referential-and-aggregate-reconciliation
    - valid-archive-preservation
  negative_checks:
    - no-unapproved-source-fields-in-target
    - no-deleted-subjects-after-replay
    - no-expired-secrets-in-transfer
    - no-raw-identity-scan-in-serving-target
    - no-unapproved-recipient-copy
    - no-raw-values-in-logs-ci-or-ai-tool-calls
    - no-unowned-staging-copy-after-approved-disposal
  evidence_states:
    - PLANNED
    - EXTRACTED
    - LOADED_ACK
    - RECONCILED_IN_SCOPE
    - NEGATIVE_ASSERTIONS_PASSED
    - SERVING_VERIFIED
    - TEMP_DISPOSED_VERIFIED
    - RESTRICTED_PRESERVATION
    - PENDING_EXTERNAL
    - UNKNOWN_RESIDUAL

cutover:
  require_business-owner-approval: true
  require-security-privacy-records-review: true
  no-critical-rights-or-cross-tenant-gaps: true
  no-uncontrolled-secret-exposure: true
  rollback_rechecks-current-policy-and-deletion: true
  pre-serve-authorization-tests: true

metrics:
  source-selected-by-class-and-reason: true
  transferred-vs-excluded-fields: true
  sensitive-copy-count-by-store: true
  stale-or-unknown-asset-count: true
  rights-ledger-reconciliation-lag: true
  post-cutover-privacy-violations: true
  temporary-copy-cleanup-readback: true

change_review_triggers:
  - new-record-class-or-sensitive-field
  - schema-or-tenant-mapping-change
  - new-provider-recipient-region-or-saas-feature
  - retention-hold-or-rights-rule-change
  - cdc-replay-and-dual-write-conflict
  - backup-restore-or-rollback
  - production-test-data-access-request
  - unknown-copy-or-logging-incident
~~~

### 30.1. Policies require runtime adapters

A line like `unknown_field: REJECT_AND_REVIEW` does not guarantee an SQL executor avoids `SELECT *`. You need **parser/query restrictions, code reviews, output schema validation, test harnesses, and deployment gating**.

### 30.2. Purposes and targets are not freely interchangeable

A raw invoice validly retained in a restricted archive does not authorize a BI data lake to use the same content; each target/recipient has its own **approved purpose, actor access, and retention**.

### 30.3. When rules change

A migration plan must pin **policy version, source schema version, source watermark, and approved mapping**. Schema or permission drift requires **re-evaluation**, never silently adding fields.

## 31. Illustrative SQL: selecting minimal data and detecting scope drift

Examples use **PostgreSQL-like SQL** on an illustrative schema; they are not production scripts. Authority, holds, deletions, retention, and mappings must be checked by **trusted source-of-truth services** at job boundaries. Queries illustrate partial logic rather than full authorization.

### 31.1. Projecting only necessary fields

~~~sql
-- Trusted, bound parameters: tenant, watermark and approved state.
-- Do not use SELECT * or pass raw identity documents.
SELECT
    c.tenant_safe_ref,
    c.source_safe_ref,
    c.current_service_status,
    c.verified_contact_ref,
    c.original_lifecycle_anchor,
    c.source_version
FROM legacy_customer_minimal_view AS c
WHERE c.tenant_safe_ref = :trusted_tenant_ref
  AND c.current_service_status = 'ACTIVE'
  AND c.source_version <= :approved_snapshot_watermark
  AND NOT EXISTS (
      SELECT 1
      FROM authoritative_deletion_ledger AS d
      WHERE d.tenant_safe_ref = c.tenant_safe_ref
        AND d.source_safe_ref = c.source_safe_ref
        AND d.current_state IN ('DELETE_REQUIRED', 'RESTRICTED')
        AND d.source_version >= c.source_version
  )
ORDER BY c.source_safe_ref;
~~~

This query **does not resolve** legal holds, consent/purpose, contact validity, record assignment, or version races on its own; applications must fully decide beforehand and recheck at load time. **`verified_contact_ref`** may still be linkable and requires separate protection.

### 31.2. Negative test for disallowed fields

~~~sql
-- Target schema contract metadata, without scanning raw customer values.
SELECT
    t.table_name,
    t.column_name
FROM target_schema_columns AS t
LEFT JOIN approved_target_field_contract AS a
  ON a.table_name = t.table_name
 AND a.column_name = t.column_name
 AND a.policy_version = :approved_policy_version
WHERE t.destination_ref = :target_ref
  AND a.column_name IS NULL;
~~~

A nonempty result indicates **unexpected schema columns** needing review. Passing schema checks does not yet prove values/JSON fields are leak-free; test serialization/content/provenance next.

### 31.3. Reconciling row decisions per snapshot

~~~sql
SELECT
    decision_code,
    COUNT(DISTINCT source_safe_ref) AS source_records
FROM migration_selection_ledger
WHERE run_safe_ref = :run_ref
  AND source_snapshot_ref = :snapshot_ref
GROUP BY decision_code
ORDER BY decision_code;
~~~

Decision codes may be **`SERVING_SELECTED`, `ARCHIVE_PRESERVE`, `EXCLUDE_NOT_NEEDED`, `RIGHTS_RESTRICTED`, `HOLD_REVIEW`, `UNKNOWN_REVIEW`**. Count **distinct record identifiers per tenant/source/version** if business identities can be reused; do not sum duplicate attempts.

### 31.4. Querying copies lacking disposition evidence

~~~sql
SELECT
    copy_safe_ref,
    copy_class,
    store_ref,
    owner_safe_ref,
    disposition_due_at,
    last_observed_at,
    disposition_state
FROM migration_copy_registry
WHERE run_safe_ref = :run_ref
  AND disposition_due_at < :trusted_as_of_utc
  AND disposition_state NOT IN ('VERIFIED_IN_SCOPE')
ORDER BY disposition_due_at ASC
LIMIT :approved_review_batch;
~~~

This is a **candidate review**, not an automatic `DELETE` command: there may be an authorized hold, backup dependency, or failed sensor. Missing observation must report `UNKNOWN`.

### 31.5. Do not overlook deleted data

A query filtering currently active rows cannot guarantee old raw rows will not enter the target via **CDC, restores, search reindexing, or another batch import**. Negative assertions must execute at **actual serving and egress boundaries** post-cutover.

## 32. Pseudocode: controlled planner/extractor/loader

Python pseudocode illustrates design interfaces, not an existing library. It uses **safe metadata, record-scoped authorization, policy/rights snapshots, exact allowlists, idempotent loads, and negative verification**.

~~~python
def migrate_approved_partition(run_ref, partition_ref, services):
    plan = services.plans.current_approved(run_ref)
    if plan is None:
        return {"state": "DENIED", "reason": "plan_not_approved"}

    if not services.identity.executor_is_authorized(
        run_ref, partition_ref, plan.exact_source, plan.exact_target
    ):
        return {"state": "DENIED", "reason": "executor_scope"}

    source = services.source.current_partition(partition_ref)
    if not services.plans.matches_versions(
        plan, source.schema_version, source.watermark
    ):
        return {"state": "REVIEW", "reason": "schema_or_snapshot_drift"}

    # Resolver returns only approved source fields and tenant-scoped rows.
    cursor = services.source.open_minimal_projection(
        partition=partition_ref,
        fields=plan.approved_field_allowlist,
        approved_selection_rule=plan.selection_rule_ref,
        exact_tenant_ref=plan.tenant_ref,
        watermark=plan.snapshot_watermark,
    )

    results = {"loaded": 0, "excluded": 0, "preserved": 0,
               "unknown": 0, "failed": 0}

    for record in cursor:
        meta = services.catalog.current_trusted_metadata(record.safe_ref)
        decision = services.policy.choose_migration_action(
            metadata=meta, plan=plan,
            current_rights=services.rights.current_for(record.safe_ref),
            current_hold=services.holds.current_for(record.safe_ref),
        )

        if decision == "EXCLUDE_NOT_NEEDED":
            results["excluded"] += 1
            continue
        if decision == "PRESERVE_RESTRICTED":
            services.archives.queue_scoped_preservation(record.safe_ref, plan)
            results["preserved"] += 1
            continue
        if decision in ("UNKNOWN_REVIEW", "RESTRICT"):
            services.quarantine.record_safe_metadata_only(
                run_ref, record.safe_ref, decision
            )
            results["unknown"] += 1
            continue
        if decision != "MIGRATE_FOR_SERVING":
            results["failed"] += 1
            continue

        # Source projection is minimal; no raw sidecar or payload logging.
        projected = services.transforms.apply_approved_mapping(
            record, plan.mapping_version, plan.purpose_ref
        )

        if not services.contracts.only_approved_fields(
            projected, plan.target_schema_version
        ):
            services.quarantine.record_safe_metadata_only(
                run_ref, record.safe_ref, "unexpected_field"
            )
            results["failed"] += 1
            continue

        # Fencing before write to block changed rights or holds.
        if not services.rights.matches_current_authority(
            record.safe_ref, projected.source_version, plan
        ):
            services.quarantine.record_safe_metadata_only(
                run_ref, record.safe_ref, "rights_changed"
            )
            results["unknown"] += 1
            continue

        outcome = services.target.idempotent_upsert_scoped(
            safe_record_ref=projected.safe_ref,
            exact_tenant_ref=plan.tenant_ref,
            expected_source_version=projected.source_version,
            allowed_dto=projected.safe_dto,
            operation_ref=services.ids.stable_op(run_ref, record.safe_ref),
        )

        if outcome.accepted:
            results["loaded"] += 1
        else:
            results["failed"] += 1

    # Do not declare success from counts alone: verify actual target.
    verification = services.verifier.reconcile_positive_and_negative(
        run_ref, partition_ref, plan, results
    )
    services.audit.record_safe_summary(run_ref, partition_ref,
                                       plan.version, results,
                                       verification.safe_ref)
    return {
        "state": "RECONCILED_IN_SCOPE" if verification.passed
                 else "PENDING_REVIEW",
        "summary": results,
        "evidence_ref": verification.safe_ref
    }
~~~

### 32.1. Pseudocode does not prove atomicity

Steps from **rights recheck → target write** require appropriate transactional/fencing designs when subject requests or legal holds occur concurrently. An `if` before write does not eliminate races; production requires **version-checked upserts, barriers, or authoritative events**.

### 32.2. Idempotency must rest on business semantics

Job reruns must not duplicate customers or reset retention anchors. Stable operation refs assist deduplication, yet **unique constraints, source-version guards, and after-write reconciliation** are required.

### 32.3. Converting unknown to exclude silently risks losing data

`UNKNOWN` should route to **restricted review and pause**. If a plan requires completing a record class for cutover, an unknown backlog is a gate blocker—never drop silently as "unused".

### 32.4. Staging cleanup is a separate workflow

A job returning `RECONCILED_IN_SCOPE` does not mean staging/backup/processor copies have been disposed of. Use a **copy registry + store-specific disposition workers + readbacks**, reporting outcomes separately.

## 33. Monitoring and KPIs for minimized migration

Metrics must reflect **scope, minimization, correctness, copy control, uncertainty, and business utility**. A sharp drop in transferred bytes is insufficient if valid data is lost or a credential leaks.

| KPI | How to measure | Notes |
| --- | --- | --- |
| Approved field scope | Approved target fields / proposed source fields | Record class/purpose; do not reward fewer fields blindly |
| Excluded field count | Fields intentionally omitted by rule | Counts only, no raw values |
| Row decision coverage | Records with verified disposition decision / in-scope records | `UNKNOWN` stays in denominator |
| Serving selected share | Selected eligible serving records / eligible evaluated records | Depends on business definition |
| Restricted archive share | Valid preserved records / scoped evaluated | Do not count as normal serving |
| Unknown review share | Missing category/hold/purpose/owner / evaluated | Never count as success |
| Successful load & reconcile | Reconciled in-scope partitions / planned partitions | Loader ACK is insufficient |
| Unexpected target fields | Extra fields detected by contract tests | Attach severity/categories |
| Sensitive-to-unsafe-sink count | Verified leaked sensitive outputs / tested sinks | Make high-risk incidents visible |
| Source-to-copy lineage coverage | Known migration copies with owner/rule / discovered copies | Discovery completeness caveat |
| Staging disposal completion | Copies verified disposed / copies due | Separate held/unknown |
| CDC consistency lag | Source event → target correct state | Monitor deletion/correction first |
| Resurrection incidents | Previously deleted subjects serving after replay | Target 0, yet sensor coverage matters |
| Wrong-tenant access incidents | Verified cross-tenant output | Severe even for one record |
| Processor confirmation lag | Request → vendor attestation/readback | ACK is not verified |
| Original anchor preservation | Records with trusted original anchor / relevant migrated records | Target `created_at` cannot substitute |
| Secret migration prevention | Live secrets found in unapproved sinks | Incident response |
| Retention/hold review freshness | Valid reviewed exceptions / active holds | Holds are not permanent bypasses |
| Rollback readiness | Tests passing current-rights restore / executed scenarios | One drill is not universal |
| Authorized workflow correctness | Critical user journeys accurate post-migration | No deny-all shortcuts |
| Unknown copy exposure | Copies unobserved or unowned / discovered copies | Never hide from dashboard |

### 33.1. Numeric example with non-overlapping sets

Suppose **120,000 unique legacy customer records are evaluated** within the same source snapshot:
- **72,000** approved for the minimum serving target.
- **18,000** fall under a valid restricted archive/hold schedule.
- **24,000** are no longer needed for the target and are **excluded** per policy.
- **6,000** remain **`UNKNOWN`/review** due to missing owner/anchor/rights.

Total = 72,000 + 18,000 + 24,000 + 6,000 = **120,000**.

Only **114,000/120,000 = 95%** have a decision in the three clear categories (serving/archive/exclude); **6,000/120,000 = 5%** require review. Never report "100% migrated" since archive/excluded/unknown records are not loaded into the normal target.

### 33.2. Field-level minimization example

A source record class has **40 fields**; the target approves 12, the restricted archive requires 5 additional fields for separate obligations, and **23 fields are unneeded** in either path assuming disjoint sets. Report **12 serving, 5 archive-only, 23 excluded**. Do not combine 17 into target operational fields.

### 33.3. Preserving business operations

Dropping customer phone from a status-only event keeps order-status updates working properly. Dropping phone from an authorized carrier delivery task may break the workflow. **Minimization effectiveness** must be measured alongside **delivery/business correctness**, never using reduced bytes as the sole goal.

### 33.4. Acknowledge uncertainty

An external processor providing only a contract attestation without listing remote backups: report **`EXTERNAL_ATTESTED` and `UNKNOWN_RESIDUAL`**, not 100% global disposal.

## 34. Positive/negative test matrix for data minimization migration

The test suite should cover **classification, scope selection, transformation, extraction, target load, CDC, access, cutover, rollback, staging disposal, and copy propagation**. All test data must be **synthetic, free of valid credentials, and never move real personal data outside approved boundaries**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | No approved migration goal | No extraction |
| T02 | Source class lacks an owner | `UNKNOWN`/review |
| T03 | New field outside allowlist | Reject/quarantine, not passthrough |
| T04 | Developer uses `SELECT *` instead of projection | Policy/contract test FAIL |
| T05 | Extra JSON path contains ID scan | Nested classification review |
| T06 | Migrate active customer with minimum fields | Pass and verify serving |
| T07 | Migrate full profile just because source table has it | FAIL overcollection |
| T08 | Inactive record with active business contract | Approved lifecycle evaluation |
| T09 | Legacy `ACTIVE` flag yet contract purpose expired | Exclude/review |
| T10 | Missing trusted anchor | `UNKNOWN`, no arbitrary due date |
| T11 | Target `created_at=now` replaces source retention anchor | FAIL |
| T12 | Valid original anchor + rule version preserved | PASS |
| T13 | Expired session token inside mapping | Exclude/revoke |
| T14 | Production plaintext password queued for target | Block and redesign credentials |
| T15 | Active external API credential in CI dump | Incident/revocation assessment |
| T16 | Privileged user approves full history without purpose | Deny/seek exact scope |
| T17 | Valid invoice legal hold | Restricted preservation |
| T18 | Hold only on invoice yet retains whole profile | FAIL overbroad |
| T19 | Hold lacks approver/review/scope | `REVIEW`, no destructive action |
| T20 | New hold issued mid-cleanup | Recheck and fence deletion |
| T21 | Hold released after cutoff | Recompute applicable state |
| T22 | Subject erasure during snapshot window | Ledger blocks serving |
| T23 | Old CDC upsert after new delete | No resurrection |
| T24 | Duplicate CDC event/retry | Idempotent target |
| T25 | CDC out-of-order source versions | Version fencing |
| T26 | CDC log gap | Reconcile/pause cutover |
| T27 | Full before/after CDC event carries ID document | Payload policy review |
| T28 | Status-only event carries only required code/ref | Pass producer minimization |
| T29 | Retry resets event retention anchor | FAIL |
| T30 | DLQ holds raw `CustomerEntity` without owner/TTL | Coverage/retention incident |
| T31 | Kafka tombstone sent while vector copy remains | Pending downstream |
| T32 | Source deleted current row, archive table remains | Separate archive state |
| T33 | Source ID collides in another tenant | Tenant-scoped stable keys |
| T34 | Target FK orphan after row filtering | Fail reconciliation |
| T35 | Target joins orders to wrong customer | Referential/tenant FAIL |
| T36 | Legacy duplicate customer email | Human/approved merge review |
| T37 | Enterprise-wide shared token mapping | Linkability review |
| T38 | Token resolver vault readable by every developer | IAM FAIL |
| T39 | Hashed email labeled anonymous by default | Classification FAIL |
| T40 | Approved aggregate enables small-group inference | Reidentification review |
| T41 | Identity scan body excluded, filename holds ID number | Metadata leak FAIL |
| T42 | PDF black overlay preserves OCR text | Redaction FAIL |
| T43 | Proper PDF redaction strips hidden layers | Positive when verified |
| T44 | Current object deleted, noncurrent version remains | Separate copy inventory |
| T45 | Valid object lock hold | Preserve restricted |
| T46 | Object lifecycle configured yet job never ran | Runtime verification FAIL |
| T47 | Temporary multipart upload not aborted | Orphan-copy finding |
| T48 | Source dataset compressed to uninspectable ZIP | `UNKNOWN`, not "clean" |
| T49 | ETL logger records rejected raw row | Telemetry privacy FAIL |
| T50 | Safe error code + counts only | PASS |
| T51 | SQL bind variables enter traces | FAIL |
| T52 | Metric label contains raw email | FAIL |
| T53 | Signed object URL pasted into ticket | Review/revoke/scope incident |
| T54 | ETL runner fails, `finally` cleanup skipped | Independent janitor check |
| T55 | Wildcard cleanup deletes unrelated folders | Deny unsafe scope |
| T56 | Stage TTL config exists, versioned copies remain | No `VERIFIED` global status |
| T57 | Stage restricted IAM owner/key/access verified | Positive staging gate |
| T58 | Raw production DB copied to dev then masked | FAIL boundary |
| T59 | Synthetic fixtures preserve relationship patterns | Positive test readiness |
| T60 | CI artifacts contain real screenshots | Misplaced sensitive copy |
| T61 | Docker container removed yet named volume remains | Copy residual |
| T62 | Git working tree clean yet LFS/history holds PII | Residual scope |
| T63 | AI support tool receives full `CustomerEntity` | FAIL |
| T64 | AI tool projection contains only approved status | PASS |
| T65 | RAG vector/source chunk still holds deleted subject | Fail current rights |
| T66 | Reindex from old corpus resurrects data | Filter with deletion ledger |
| T67 | Model gateway falls back to unapproved provider | Block/review |
| T68 | "No training" equated with zero provider retention | Invalid assumption |
| T69 | CRM SaaS retains raw import file post-cutover | Vendor disposition follow-up |
| T70 | Vendor returns HTTP 202 on delete request | `ACK` only |
| T71 | New subprocessor absent from inventory | Recipient review |
| T72 | Cloud region changes mid-retry | Block if unapproved |
| T73 | Backup snapshot holds old raw profile | Govern DR/retention |
| T74 | DR restore brings back deleted subject | FAIL ledger replay |
| T75 | DR restore applies current ACL/deletion before serve | Positive restore |
| T76 | Rollback restores revoked token | FAIL |
| T77 | Rollback keeps valid invoice evidence while denying normal reads | Positive restricted preservation |
| T78 | Target loader reports success, actual rows wrong tenant | Fail post-load verification |
| T79 | Row counts match yet field names/values wrong | Contract/semantic FAIL |
| T80 | Reconciled business facts and excluded fields absent | Positive scoped proof |
| T81 | Source schema/version drift mid-run | Stop/replan |
| T82 | Data owner changes purpose between plan and action | Re-evaluate authorization |
| T83 | Source `deleted_at` flag conflicts with authoritative ledger | Trusted ledger wins |
| T84 | Customer corrects source during dual-write | Current-version conflict handling |
| T85 | Approved serving data omits minimum field breaking task | Business utility FAIL |
| T86 | Migration moves extra field just because UI has space | Must approve purpose |
| T87 | Scanner cannot read legacy BLOB | `UNKNOWN`, not clean |
| T88 | New unowned bucket omitted from coverage | Fail inventory completeness |
| T89 | Event audit stores raw key to prove mismatch | FAIL evidence minimization |
| T90 | Safe metadata evidence with current scope/version | Positive audit |
| T91 | 72k serving + 18k held + 24k exclude + 6k unknown | 120k total, 5% unknown |
| T92 | Preserved archive counted as normally migrated | KPI FAIL |
| T93 | Duplicate run counted as additional selected rows | Dedup |
| T94 | Purge worker tries deleting another tenant's staging | Reject scoped identity |
| T95 | Rights check occurs only at snapshot, not cutover | Stale authority FAIL |
| T96 | Policy/PEP records hold current version | Positive cutover evidence |
| T97 | 500 error leaks raw row into logs | Fail-safe logging |
| T98 | Partial stream emits raw before redaction | Block at upstream boundary |
| T99 | Approved raw carrier handoff for exact task | Allowed scoped processing |
| T100 | Client supplies `classification=PUBLIC` override | Ignore/deny |
| T101 | Access to archived raw evidence without case grant | `DENY` |
| T102 | Old backup copied to public analytics during restore | FAIL |
| T103 | Unknown vendor disposal state marked `VERIFIED` on ACK | Evidence FAIL |
| T104 | All selected data accurate, unknown copies remain | Report pending; do not claim global done |
| T105 | Monitoring sensor permission denied | `UNKNOWN` rather than 0 findings |
| T106 | Copy inventory misses noncurrent versions | Coverage FAIL |
| T107 | Plaintext secret in migration configuration | Prevent/rotate |
| T108 | Token vault encrypted yet resolver overly broad | Least-privilege FAIL |
| T109 | Two roles get same full data in target post-merge | Authorization matrix FAIL |
| T110 | Shadow read writes raw diff to monitoring | FAIL |
| T111 | Canaries use synthetic/minimal user journeys | Positive |
| T112 | 100% row count yet negative privacy tests fail | Cutover blocked |
| T113 | Client offline cache kept raw pre-cutover | Residual-copy limitation |
| T114 | Post-cutover data subject correction reaches both stores | Positive rights propagation |
| T115 | Archive retention clock reset by load date | FAIL |
| T116 | Expired access grant remains post-project | Revoke and audit |
| T117 | Valid backup dependency acknowledged and restricted | Authorized preservation |
| T118 | Exception lacks owner/end/review date | Governance FAIL |
| T119 | Temporary DB with masked data remains linkable | Sensitive lifecycle continues |
| T120 | New cloud analytics feature starts raw logging | Change-trigger policy review |

### 34.1. Organizing test cases by layer

- **Policy/data contract:** owner, purpose, category, field/row allowlist.
- **Security/permissions:** source/target auth, tenant, recipient, secrets.
- **Correctness:** keys, references, state transitions, version ordering.
- **Privacy and minimization:** unwanted fields/rows absent, transformations, masking.
- **Pipeline and failure modes:** retries, DLQ, staging, logs, unsupported data.
- **Lifecycle:** holds, retention anchors, erasure, archives, backups, restoration.
- **Evidence and governance:** current version, unknown coverage, vendor attestation.

### 34.2. Synthetic reference dataset

Create multi-tenant fixtures covering `ACTIVE`/`CLOSED` customers, held cases, deleted subjects, corrected records, old snapshots, invalid secret-shaped strings, Unicode names/addresses, PDFs with hidden text, nested JSON, unsupported OCR/ZIPs, object versions, and provider mock ACKs. Credentials must be **truly non-functional**, with zero production tokens.

### 34.3. Negative assertions are mandatory

Do not merely verify selected rows landed in the target. Test that **records/fields that should not exist are genuinely absent** at source output, ETL transport, staging, target, logs, exports, AI/BI, restored services, and observable external copies.

### 34.4. Do not claim full-estate verification from the test suite

120 passing tests do not mean **every tenant, vendor backup, hidden file version, or legacy unknown source** is clean. Report scope, supported formats, effective permissions, test methods, untested/unknown paths, and evidence age.

## 35. Governance: who decides which data gets moved

A minimization program cannot be decided solely by Data Engineering for convenience. Stakeholders hold distinct priorities: data owners need accurate business facts, Privacy needs valid purposes, Records owns retention/holds, Security enforces least privilege, and Ops requires rollback.

| Role | Responsibility |
| --- | --- |
| Data Owner | Approves purpose, minimum viable record classes, and fields |
| Data Steward | Inventory, provenance, classification, source-to-copy graph |
| Records/Legal/Privacy | Retention schedules, rights, lawful processing, holds, and recipient review |
| Business/Product Owner | Functional requirements, critical workflows, accepts business mappings |
| Migration Architect | Source/target schemas, pipeline boundaries, CDC/rollback strategy |
| Source System Owner | Data authority, existing access, source consistency, export boundaries |
| Target System Owner | Minimal serving schema, IAM, retention, query behavior |
| Data Engineering | ETL/CDC, projection, transformation, reconciliation |
| DB/Storage Administrator | Transactions, backups, object versions, locks, restores |
| IAM/Security | Scoped identities/credentials, logging, incident response |
| Cloud/Platform/SRE | Region/network restrictions, staging cleanup, runtime observability |
| AI/Analytics Owner | Derived datasets, RAG/embeddings, purpose-specific constraints |
| Vendor/Procurement | SaaS processor/subprocessor contracts and deletion evidence |
| QA/Assurance | Independent positive/negative tests, cutover gates |
| Cutover Commander | Decision timeline, rollback triggers, approvals, and audit |

### 35.1. Approve before extraction, not after raw data moved

If raw contacts are uploaded to an unapproved cloud account before asking the Data Owner "is this needed?", an uncontrolled transfer has already occurred. Bind approvals to **source class, field/row rules, recipient, account/region, and run/version** prior to execution.

### 35.2. Exceptions require owner, deadline, and scope

A raw copy may be necessary to debug a severe data bug. Exceptions require **reason, exact records/categories, location, actor, duration, protections, disposal, and readback**. Never let a one-off exception become unlimited production dump access.

### 35.3. Change triggers

- Source or target adds a sensitive field/column/JSON path.
- Service contract/purpose or data owner changes.
- Adding a vendor/processor/subprocessor/region/AI model.
- Retention, legal hold, or rights status changes.
- CDC dual-write/replay conflict, schema version drift.
- New test copy, import failure, unowned temp files.
- Backout/cutover window or backup policy change.
- Negative privacy assertion `FAIL`, incident discovered.
- Legacy source decommission plan changes.

### 35.4. Do not hide `UNKNOWN` status

A 5% rate of missing owners/rights in the migration population needs an **owner and review/containment plan**. Do not delete those rows simply to turn reports green; defer migrating that record class or use restricted validation under proper authority.

### 35.5. Evidence retention also requires a policy

Cutover reports may need long audit retention, yet should not store full customer rows. Design **metadata-only evidence, scoped safe refs, versioned rules, signed/controlled access, and retention/holds**.

## 36. Phased migration implementation plan

### 36.1. Phase 0 — Governance and scope initialization

1. Define business goals, user journeys, and service/recipient boundaries.
2. Assign Data Owner, Security, Privacy/Records, Engineering, Ops, and approval gates.
3. Build source/copy inventories and classification/category trust baselines.
4. Approve minimum viable **record classes, field maps, row selectors, and historical archives**.
5. Categorize **migration-for-serving, restricted preservation, exclude, and unknown review**.
6. Register processors/regions, keys, and credential scopes.
7. Establish source-of-truth rights/deletion/hold ledgers and retention anchors.
8. Document rollback/cutover restrictions prior to dry runs.

### 36.2. Phase 1 — Profiling and dry-run

1. Schema profiling and safe counts/aggregations at source.
2. Create synthetic fixtures covering functional/edge cases.
3. Build source-side projections and output schema/JSON-path allowlists.
4. Test authorization for exact tenants/record classes.
5. Transform/mask/tokenize inside approved boundaries.
6. Run restricted, scope-limited, idempotent dry runs.
7. Verify positive business invariants and negative privacy assertions.
8. Record staging run IDs, copy inventories/expiry, and clean up post-run.

### 36.3. Phase 2 — Initial snapshot and CDC

1. Freeze source schema, policy version, and selection/retention plan.
2. Establish a **consistent snapshot watermark** and approved partitions.
3. Extract minimal fields/rows, encrypting and restricting transit.
4. Load idempotently with source-version/tenant constraints.
5. Enable CDC projections restricted to exact fields and consumers.
6. Apply the current deletion/restriction ledger before applying updates.
7. Monitor lag/DLQ/gaps without raw payload logs.
8. Reconcile per partition/copy/rights and pause on policy drift.

### 36.4. Phase 3 — Canary, cutover, and rollback readiness

1. Run canaries on authorized segments without broadcasting raw samples.
2. Test normal API/export/AI/BI role policies.
3. Verify business record counts, relationships, balances, and decisions.
4. Verify excluded sensitive fields/expired records are not served.
5. Verify hold/archive restrictions, current rights, and anti-resurrection.
6. Review staging/backup/external copy evidence and gaps.
7. Test restricted restores/replays against current ledgers.
8. Obtain Data Owner/Engineering/Security/Privacy sign-off; execute cutover with rollback triggers.

### 36.5. Phase 4 — Post-cutover assurance and decommission

1. Re-verify live serving/egress per source/category/sink.
2. Maintain rights/hold/deletion propagation across both estates as required.
3. Dispose of run-specific staging, failed job artifacts, and expired credentials.
4. Revoke access for consultants/migration service accounts.
5. Disable unapproved legacy replication/export routes.
6. Retain approved restricted archives/backups per schedule; avoid mass deletion.
7. Submit processor disposal requests and track confirmations/unknowns.
8. Decommission legacy sources only after meeting approval/copy/hold gates.
9. Report closure with `VERIFIED`, `PRESERVED`, `PENDING`, `UNKNOWN`, owners, and deadlines.
10. Hand off continuous monitoring to service ownership rather than dropping it at project close.

### 36.6. Signals to halt rollout

Detecting **unapproved raw transfers, cross-tenant reads, deletion resurrection, critical orphan invoice relationships, threatened valid holds, live secrets in logs, unexplained copies to vendors/regions**, or unscoped irreversible cleanup. Halt the affected cohort/action, contain, and review rather than pushing forward and auditing later.

## 37. Case study: migrating CRM and support to cloud without excess data

### 37.1. Context

A retail platform migrates its **legacy CRM and support system** to a new cloud customer service. Sources include PostgreSQL, object storage for ID scans, Kafka event logs, logs/SIEM, a test database, a reporting warehouse, AI customer support, and carrier SaaS. Having existed for years, the source mixes:
- Current active customer/contract records.
- Closed support cases containing free text and screenshots.
- Invoice/payment references and disputes with preservation obligations.
- Identity scans previously used for KYC but unnecessary for normal user journeys.
- Old refresh tokens/password hashes from a legacy identity provider.
- Staging CSVs from earlier migration rehearsals.
- Kafka DLQ payloads holding full `CustomerEntity` objects.
- Analytics raw exports, model prompt traces, backups, and old object versions.

The product team wants to "copy the whole DB so nothing is lost", while platform plans a nightly full dump. The data owner recognizes this **moves sensitive data to new cloud accounts, test regions, and vendor logs** even though the new app needs only a subset.

### 37.2. Illustrative counts and decisions

| Record category | Record count | Decision |
| --- | ---: | --- |
| Current active service needs | 72,000 | Migrate minimum serving fields |
| Valid billing/dispute archival scope | 18,000 | Preserve restricted archive |
| No current target purpose | 24,000 | Exclude from target; source lifecycle per policy |
| Unknown owner/anchor/rights | 6,000 | Restricted review, do not auto-export |
| **Total** | **120,000** | Single as-of snapshot |

Groups are **disjoint** for illustration; in practice one entity may span multiple record classes, so the unit must be defined clearly. 114,000/120,000 = **95% decision coverage**, 5% pending review. Do not report "95% records migrated": the serving target holds **72,000** selected records, while the **18,000** archive follows a distinct path.

### 37.3. Remediated migration pipeline

~~~mermaid
flowchart TD
    SRC[(Legacy CRM and service records)] --> CAT[Inventory category purpose owner]
    CAT --> RIGHTS[Current rights hold and retention review]
    RIGHTS --> SELECT{Required for serving?}
    SELECT -->|Yes and authorized| PROJ[Minimal fields and active rows]
    SELECT -->|Scoped evidence| ARCH[(Restricted archive)]
    SELECT -->|No purpose| EXCL[Exclude and handle source lifecycle]
    SELECT -->|Unknown| REVIEW[Restricted human review]
    PROJ --> ETL[Encrypted run-scoped ETL staging]
    ETL --> TARGET[(Minimal target DTO and data store)]
    SRC --> CDC[Minimal event and deletion ledger]
    CDC --> TARGET
    TARGET --> VERIFY[Business and privacy negative tests]
    VERIFY --> CUT[Approval and cutover]
    CUT --> DISPOSE[Staging and credential disposition]
    CUT --> DR[DR restore with current rights recheck]
    DISPOSE --> REPORT[Verified pending held unknown]
    DR --> REPORT
~~~

### 37.4. Practical mapping

| Source field/copy | New choice | Reason |
| --- | --- | --- |
| Customer status | Target status | Critical service journey |
| Contact phone | Scoped contact service only | Delivery/support with approval |
| General notes free text | Active minimal case summary | Avoid raw historical PII |
| ID scan | Not in normal target; hold/archive review | Unneeded for core service |
| Old reset token | Exclude/revoke | Discontinue legacy auth |
| Payment reference | Scoped billing ref | No raw instrument needed |
| Full Kafka `CustomerEntity` | Minimal status event + safe ref | Consumer does not need contact |
| SIEM full HTTP body | Safe structured event | Prevent raw copy during migration |
| AI tool full profile | Authorized minimal query/projection | Do not send excess data to models |
| CI production dump | Synthetic fixtures | Avoid replicating PII to test |
| Vendor carrier CSV | Field allowlist/expiry/copy ledger | Limit recipients/retention |
| Source snapshot | Restricted backup with approved schedule | Separate DR/legal constraints |

### 37.5. A defect caught during dry-run

The nightly migration ran accurate field projections, yet an **exception handler logged entire rejected JSON payloads** to cloud APM whenever the parser hit Unicode errors. Sensitive raw contacts reached an **external observability processor** despite the target DTO omitting them. The team fixed this with **safe error codes/field paths and source-side structured logging**, rotated credentials if secrets were present, and reviewed provider copy handling per contract. A migration cannot pass based on target schemas alone.

### 37.6. A race in CDC

A customer was validly deleted post-snapshot but pre-cutover; a delayed Kafka update arrived after the delete. Under "last message wins", the profile would reappear. The team added a **current deletion ledger, source-version fencing, tombstone propagation, and post-replay negative tests**. Cutover passes only when deleted subjects are absent from normal APIs/search.

### 37.7. Rollback and legal holds

An invoice dispute under valid hold needed preservation yet should not enter the normal customer API. During snapshot restore rehearsals, archived invoices were routed into the **restricted evidence store** while runtime preserved current tenant/rights access. Held datasets were never copied to analytics for convenient debugging.

### 37.8. Sample closure report

"Within the 120,000 records of the verified snapshot, 72,000 were selected for serving, 18,000 preserved in a proper restricted archive, 24,000 excluded from the target, and 6,000 require review. Field/row mappings, CDC replay, and normal API negative tests passed on checked partitions; staging currently shows copies verified disposed and a group of provider backups pending confirmation. Source retention/holds and vendor residuals remain tracked; the project does not claim every byte was erased everywhere."

This report **separates business outcomes, privacy negative proofs, and unresolved copies**, avoiding unverified claims of "everything migrated safely".

## 38. Practical exercise and model answers

### 38.1. Exercise context

You are a Security and Data Platform engineer migrating a **learning platform** from a Java/Spring Boot monolith with PostgreSQL and file storage to cloud microservices. Sources include:

- **A — Student profiles:** email, phone, date of birth, identity evidence, marketing preferences.
- **B — Enrollments:** course, progress, completion/cancellation status.
- **C — Billing:** invoices, refunds, payment method references, dispute evidence.
- **D — Support:** tickets, chat attachments, screenshots, internal notes.
- **E — Identity:** password hashes, refresh tokens, login events, access grants.
- **F — Messaging:** Kafka full-record events, retries, DLQ, CDC snapshots.
- **G — Analytics:** raw activity lake, cohorts, progress features, and BI exports.
- **H — AI tutor:** RAG chunks, embeddings, prompt/tool traces, agent memory.
- **I — Development:** local test DBs, CI artifacts, synthetic fixtures, old raw dumps.
- **J — SaaS/DR:** CRM, observability vendor, external storage, cloud backups.

The new system aims to **display active courses/entitlements, handle open support cases, and retrieve invoices by permission**. A **legal hold** applies strictly to one authorized invoice dispute; one student has a valid deletion request yet an old snapshot still holds their profile. The project plans a full snapshot, CDC catch-up, canary, cutover, and rollback window.

### 38.2. Requirements

1. Identify exact **approved business purposes** and purposes that do not carry over automatically.
2. Build a **source-to-copy graph** A–J flagging raw, derived, unknown, backups, and processors.
3. Assign **owner, category, label, retention anchor, and purpose** per record class.
4. Classify data into **`MIGRATE_FOR_SERVING`, `PRESERVE_RESTRICTED`, `EXCLUDE`, or `REVIEW_UNKNOWN`**.
5. Design minimal viable schemas for `StudentProfile`, `Enrollment`, and `SupportCase`.
6. Explain why not to copy the entire `StudentEntity` and `StudentSupportNote` tables.
7. Write a **field allowlist** for a status-only Kafka event.
8. Design **row selection** based on active enrollment and trusted lifecycle states.
9. Preserve referential integrity without migrating entire legacy profiles.
10. Distinguish **static masking, pseudonymization, tokenization, and synthetic data** for testing.
11. Propose how to limit student token linkability across purposes.
12. Choose trust boundaries to **mask/redact before export** to vendors/tests.
13. Design **source extract → staging → transform → target** with no raw sidecars.
14. Create a registry for **staging object versions, temp tables, DLQs, and CI artifacts**.
15. Design safe migration logs/metrics free of real emails, phones, and tokens.
16. Use CDC source versions and a deletion ledger to block late-update resurrection.
17. Design a **hold-aware restricted archive** strictly for the invoice dispute.
18. Preserve the **original retention anchor** rather than using target `loaded_at`.
19. Establish cutover gates combining **positive business and negative privacy assertions**.
20. Design rollback rehearsals reapplying current rights/holds/deletions.
21. Calculate decision coverage rates using the 120,000-record dataset from section 33.
22. Distinguish **transferred, loaded ACK, reconciled, and verified serving**.
23. Propose evidence states for SaaS provider deletion/return workflows.
24. Select at least **25 negative tests and 10 positive tests** from the section 34 matrix.
25. Write a closure report distinguishing **verified in scope, restricted preservation, pending, and unknown**.

### 38.3. Model answers and guided analysis

**Items 1–5:** The new app only needs **sufficient identities/entitlements, enrollment progress per approved service purpose, active case summaries, and billing refs**. Sensitive identity documents do not belong in core serving; invoices/hold evidence reside in a separate restricted archive. Target schemas require **tenant-safe IDs, source versions, current authorizations, original lifecycle anchors**, and controlled contact projections.

**Items 6–9:** Do not copy `Customer`/`StudentEntity` because payloads hold **old preferences, raw attachments, sensitive categories, and unused fields**. Kafka events need only **`enrollment_safe_ref`, `state_code`, `occurred_at`, `source_version`** when consumers truly need only status. Parent-child integrity uses **safe refs and composite tenant constraints**; missing parent records trigger review rather than copying full profiles.

**Items 10–15:** Use synthetic-first in CI; if approved static masking is needed, execute it at the **restricted source/trust boundary before export**. Tokenization requires vault/lookup controls and purpose-scoped mappings. Logs record only **run/partition refs, counts, field categories, decisions, and policy versions**—never raw rejected JSON. Staging needs owners, permissions, expiry, independent cleanup, and noncurrent-version handling.

**Items 16–20:** After a valid student deletion, old CDC upserts must **be rejected** against the current deletion/source-version ledger. Legal hold invoices receive scoped preservation only—never AI/marketing reuse. Migration dates do not reset retention clocks. Cutover tests both **accurate serving values** and **excluded sensitive fields/subjects being absent or unserved**; rollback reapplies current rights before enabling APIs.

**Item 21:** With **120,000** records: serving 72,000 (**60%**), restricted archive 18,000 (**15%**), exclude 24,000 (**20%**), unknown 6,000 (**5%**). Rate with explicit decisions and policy paths = **114,000/120,000 = 95%**; do not report 95% as migrated rows. Percentages are illustrative outputs, not mandatory KPI or retention targets.

**Items 22–25:** `LOADED_ACK` means only accepted; **reconciliation, negative proofs, live authorization queries, and staging cleanup** are required. Provider receipts/attestations are not global physical erasure. Report outcomes by **system/copy/region/tenant scope, method, `checked_at`, and known residuals**, never inferring every source is clean.

### 38.4. Suggested grading rubric

| Criterion | Focus |
| --- | --- |
| Purpose and lawfulness | Concrete business tasks, approved authority |
| Inventory/lineage | Sources, copies, recipients, unknowns |
| Field/row minimization | Allowlists with categories, original anchors |
| Correctness | Referential/financial/identity invariants tested |
| Security | Tenants, raw secrets, cloud/third-party IAM |
| Lifecycle | Holds, rights, deletions, retention, rollbacks |
| Verification | Positive/negative proofs, evidence scope |
| Governance | Owners, reviews, exceptions, transparency |
| Practicality | Legitimate service workflows remain operational |

Learners do not need to minimize field/record counts at all costs; they must justify **which fields are needed, who holds access, why the scope suffices, and how unneeded data is controlled**.

## 39. Misconceptions and anti-patterns in migration

| Misconception | Why it fails | Proper approach |
| --- | --- | --- |
| "Migrate as-is first, optimize later." | Raw data already hit out-of-scope staging/recipients | Enforce allowlist and source projection pre-extract |
| "Encryption is enabled, so minimization isn't needed." | Key holders can still read raw data | Separate confidentiality from purpose limitation |
| "Target has huge quota, keep extra." | Storage cost is not legal/purpose justification | Keep only needed records/copies |
| "Table has 30 fields so migrate all 30." | Many legacy fields are obsolete/unused | Task-based field contracts |
| "Add `extra_json` to keep everything." | Bypasses category/schema controls | Reject/review unknown fields |
| "No PII in the UI is enough." | APIs/logs/exports/AI may still leak raw data | Test all egress paths |
| "`SELECT *` is faster and still safe." | Transport/staging already received excess fields | Use explicit query projections |
| "Filter rows only at target." | Source dumps/staging still hold raw rows | Filter as close to source as possible |
| "`deleted_at IS NULL` guarantees current rights." | CDC/replay/rights events diverge | Authoritative current ledger |
| "User gone from UI means deleted." | Archives/backups/derivatives remain | Per-copy lifecycle |
| "Soft-deleted records need no governance." | Retention/holds still apply | State-specific policy |
| "Migration date is the new retention anchor." | Wrongly resets lawful clock | Preserve business anchor |
| "Legal hold preserves all subject data." | Holds have case/record scope | Restricted scoped preservation |
| "Hold authorizes normal app usage." | Preservation differs from serving | Separate archive and IAM |
| "Unowned dataset can drop from inventory." | Hides blind spots | `UNKNOWN` with owner follow-up |
| "Unscannable encrypted archive is clean." | Lacks visibility | Restricted review |
| "Hashed email is anonymous." | Dictionary-matchable/linkable | Purpose-scoped protection |
| "Tokenization needs no vault management." | Resolver is a re-ID point | Least privilege and auditing |
| "Masking after copying to dev is fine." | Already created raw prod copy | Synthetic or source-side masking |
| "`sample.csv` means synthetic data." | Filenames prove nothing | Provenance verification |
| "Copying company data to personal drive to debug is fine." | Unauthorized transfer | Approved environments only |
| "ETL errors must log full rows." | Creates a second PII copy | Safe error metadata |
| "Metric labels can carry emails." | Turns time series into identity stores | Minimal low-cardinality labels |
| "Encrypted Kafka topic justifies any payload." | Encrypted transport does not limit recipients | Minimal event schema |
| "DLQ holds only errors, no retention needed." | Poison events still carry raw PII | Owner/TTL/review |
| "Retries reset retention dates." | Business purpose/clock unchanged | Original anchor |
| "Tombstone deletes across all consumers." | Replicas/state/backups keep copies | Reconcile all sinks |
| "Matching row counts prove migration." | Wrong fields, tenants, purposes possible | Semantic/negative tests |
| "Equal source IDs always mean the same person." | Multi-tenant/duplicate identities | Scoped matching |
| "Missing FK means copy full parent to fix." | Overcollection | Minimum parent/ref or review |
| "Use raw analytics dump for performance tests." | Dev/test privacy risk | Synthetic workloads |
| "LLM/model output shows no PII so input is safe." | Model/tool already received raw input | Minimize before provider egress |
| "Embeddings are automatically anonymous." | Linkability/source metadata remain | Classification + lineage |
| "No provider training means zero retention." | Provider logs/caches differ from training | Verify tenant/feature terms |
| "Current object deleted means all versions gone." | Versions/backups/replicas remain | Store-aware evidence |
| "Black rectangles in PDF are full redaction." | Hidden text layer remains | True redaction and byte checks |
| "Cutover just switches traffic routes." | Rights/holds/access/drift untested | Multi-dimensional gates |
| "Rollback safely restores old permissions." | Snapshot holds stale grants/records | Current ledger revalidation |
| "One-time rollback snapshot kept indefinitely." | Unjustified retention | Approved expiration/disposition |
| "100% fields scanned equals 100% assets." | Legacy/processor paths remain | Coverage denominator |
| "No leaks seen means no leaks exist." | Sensor blind spots | `UNKNOWN` visibility |
| "Vendor HTTP 200 proves full deletion." | ACK is not physical proof | Evidence tiering and follow-up |
| "Decommission ends legacy copy duties." | Backups/contractor disks remain | Copy disposition registry |
| "One service admin key for all jobs is easiest." | Massive blast radius and source exposure | Split least-privileged identities |
| "Low bytes transferred KPI suffices." | Valid data loss or secret leaks possible | Business correctness + risk |
| "`UNKNOWN` rows can be dropped from reports." | Games the denominator | Record review backlog |
| "Only 100% positive tests are needed." | Unnecessary data still copied | Negative privacy assertions |
| "Schema/policy versioning isn't needed." | Drift causes raw passthrough | Pinned contracts and review |
| "Delete success equals global erasure." | Historical/external copies remain | Scoped readbacks |
| "Hold release automatically allows normal reads." | Purpose/authorization still required | Re-evaluate policy |
| "All historical invoices belong in transactional DB." | Serving differs from evidence | Restricted archive |
| "More migrated data means safer continuity." | Greater attack surface and obligations | Minimum viable verified data |

### 39.1. Self-check questions

**Should you copy the full customer table and mask at the target?** Not by default. If raw copies traverse out-of-scope transport/staging/processors, target-side masking arrives too late. **Should you delete an invoice under legal hold to minimize data?** No: preserve within scope, restrict access, and review. **Can you roll back to an old snapshot after a subject was validly deleted?** Only if current rights/deletions/holds are revalidated before serving—never resurrect old records.

### 39.2. Balancing point

Data minimization is **retaining enough authorized data required for the task**, not merely chasing percentage byte reductions. Reason across **purpose, authorized actors, record classes, source versions, accuracy, retention, copy risk, and lifecycle evidence**.

## 40. Implementation checklist and summary

### 40.1. Pre-migration checklist

- [ ] Business goal, downstream tasks, and processing purposes approved by owner.
- [ ] Sources/targets/recipients/regions and processors/subprocessors accurately recorded.
- [ ] Inventory covers **tables, fields, rows, JSON/BLOBs, objects, logs, events, and backups**.
- [ ] Sensitive categories/labels have provenance; `UNKNOWN` never defaults to `PUBLIC`.
- [ ] Owners/stewards assigned per asset/record class and copy.
- [ ] Purpose-based field allowlists enforced—no `SELECT *`.
- [ ] Row selection honors business lifecycle, tenancy, and rights.
- [ ] Record classes carry trusted retention anchors rather than load dates.
- [ ] Legal holds and preservation exceptions have authority/scope/reviews.
- [ ] Data subject deletion/correction/restriction ledger provides a current view.
- [ ] Serving targets and restricted archives separated where appropriate.
- [ ] Derived/linkable data undergoes reidentification assessment.
- [ ] Raw credentials/tokens follow current security lifecycles.
- [ ] Token vaults/mappings enforce role-scoped resolvers, rotation, and auditing.
- [ ] Synthetic-first testing; production dumps stay out of dev/CI.
- [ ] Schema/target DTO mappings pin source/policy versions.
- [ ] Referential integrity and identity resolution use tenant-safe keys.
- [ ] Per-run staging specifies region, IAM, encryption, owner, expiry, and cleanup.
- [ ] Temporary backups/snapshots/noncurrent versions tracked in copy registry.
- [ ] Pipeline logging omits raw records, SQL binds, and secrets.
- [ ] CDC projections constrain payloads—no default full `CustomerEntity`.
- [ ] DLQs/retries/connector spools have owners, purposes, and lifecycles.
- [ ] Model/AI/tool workflows receive only approved minimal fields.
- [ ] Exports to SaaS/vendors enforce approved contracts/recipients/data classes.
- [ ] Network egress cannot fall back to personal clouds/unapproved endpoints.
- [ ] Migration identities enforce least privilege and expiry/revocation plans.

### 40.2. Pre-cutover verification checklist

- [ ] Snapshots/watermarks/source versions maintain provenance and consistency.
- [ ] Positive business journeys pass for exact audiences/tenants.
- [ ] Target schemas exclude fields outside approved allowlists.
- [ ] Excluded sensitive records/fields are absent from normal targets.
- [ ] Tenant and record-level authorization tested directly at APIs.
- [ ] Deletion/correction/hold events reapplied up to cutoff.
- [ ] Late CDC upserts cannot resurrect deleted subjects.
- [ ] Referential/key/accounting invariants pass within approved tolerances.
- [ ] Historical archives enforce restricted access and independent retention.
- [ ] Errors/logs/traces/metrics contain no raw migration data.
- [ ] CSV/PDF/BI/search/API/AI outputs tested at actual egress boundaries.
- [ ] Staging versions/DLQs/test copies have owners and disposal due dates.
- [ ] Vendor import copies record requested/attested/verified/unknown states.
- [ ] Rollback rehearsals enforce current rights, not stale snapshot grants.
- [ ] No critical raw credential exposure or cross-tenant leakage.
- [ ] `UNKNOWN`/backlog/unsupported sources documented explicitly with owners.
- [ ] Evidence is current for exact schema, policy, run, recipient, and target build.
- [ ] Data Owner/Engineering/Security/Privacy sign-offs match exact scope.

### 40.3. Post-cutover/decommission checklist

- [ ] Target serving and downstream outputs re-observed after traffic switch.
- [ ] Temporary source-to-target copies eliminated outside approved pipelines.
- [ ] Staging/temp artifacts disposed with store-specific readbacks.
- [ ] Secrets, temporary IAM grants, and migration runner accounts revoked.
- [ ] Source snapshots/backups/DR retain approved schedules/holds without unsafe auto-deletion.
- [ ] Reindexing, restores, and replays apply current rights/deletion/label policies.
- [ ] Legacy tables/export jobs decommissioned under owner approval.
- [ ] Vendor/consultant copies returned/deleted per contract and evidence.
- [ ] CI/dev/test artifacts retain zero unauthorized raw production data.
- [ ] Monitoring tracks KPIs for row decisions, minimization, copy coverage, and rights lag.
- [ ] Incidents/documentation store minimal metadata—no full raw samples.
- [ ] Restricted archives/holds maintain owners, access reviews, and disposition dates.
- [ ] Residual `UNKNOWN`/`PENDING` items remain in reports rather than faking 100%.
- [ ] Business support/finance/identity workflows continue operating validly.
- [ ] Closure report distinguishes verified-in-scope, authorized preservation, and omissions.

### 40.4. Summary

**Data minimization during migration** is a **principle for designing data transfer decisions**, not merely an ETL file-cleanup step. Every record/field/copy must be evaluated for **whether an approved user journey needs it, which owner is accountable, its classification category, active rights/holds/retention, and which recipient will process it**. Separate outcomes into **`MIGRATE_FOR_SERVING`, `PRESERVE_RESTRICTED`, `EXCLUDE_OR_DISPOSE_WITH_AUTHORITY`, and `REVIEW_UNKNOWN`**.

Architecturally, prioritize **source-side field/row projections, deny-unknown schema contracts, timeboxed staging, least-privileged identities, safe logs, minimal CDC events, idempotent source-version checks, and rights-aware rollbacks**. Beyond confirming needed records moved accurately, enforce **negative tests** proving unneeded data stays out of targets, transport, logs, AI, exports, and non-authorized test environments. For historical backups and external processors, evidence may be bounded—never assume deleting one row cleaned all copies.

A successful migration achieves **business correctness, valid processing purpose, sensitive data minimization, copy proliferation control, active rights and retention continuity, and verifiability/recoverability** simultaneously. Measure progress by **approved states, readbacks, and risk**, not merely rows loaded or gigabytes reduced.

**Remember:** **Do not "copy everything then mask/delete later" if excess data can be omitted right at the source.** **Approve exact purposes and field/row allowlists, preserve original retention anchors and legal holds, constrain staging/CDC/AI/vendor copies, verify both required data and strictly excluded data**, and declare completion only within the **scope verified by actual business reconciliation and privacy/security evidence**.
