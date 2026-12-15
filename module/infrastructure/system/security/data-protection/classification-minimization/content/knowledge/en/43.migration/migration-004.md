# Source classification

Within the **Migration** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Source classification** is the process of **identifying, describing, assessing, and assigning appropriate governance attributes to each data source before transformation or migration**—spanning databases, object storage, file shares, logs, message topics, SaaS exports, data warehouses, and AI datasets. The goal is not merely choosing which source gets imported: systems must know **whose data it is, which sensitivity category it belongs to, what purpose it serves, who is authorized to read/share it, which retention/hold/deletion obligations exist, and where new copies will land**.

Module context: *designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope; applying masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle*. Therefore, during migration, source classification must occur **before data extraction**, persist across staging, transformation, and cutover, continue protecting **logs, snapshots, DLQs, temporary files, backups, exports, test data, and third-party data**, and carry real evidence that the target does not downgrade protection levels.

Synthetic example: an organization migrates a delivery-management application from an older PostgreSQL database to an architecture with services, Kafka, a warehouse, a search index, and cloud object storage. The source holds orders, delivery status, `recipientPhone`, `supportNote`, `paymentCredentialRef`, and CSV exports. If the migration team marks the whole source database as "Internal" simply because it resides inside a VPC, and lets an ETL job export every table into a broadly readable bucket, labels from **Restricted/Confidential** fields are lost and data may be shared outside its intended purpose. Proper source classification inspects **field- and record-level attributes**, paths/copies, effective permissions, and `Unknown` areas, then applies appropriate protective mappings to each target asset.

> **Principle:** Migration does not legitimize collecting or sharing additional data. **Read sources with proper authorization, extract strictly what is needed, never downgrade labels due to missing metadata, preserve purpose/recipient/retention/holds, lock down permissions at the target, and verify with data-plane evidence.** "Bytes copied", "table migrated", "ETL job `SUCCESS`", or "target schema matches source" do not by themselves prove data was classified and protected accurately.

All label levels, cadences, policy IDs, sample fields, thresholds, code, and strategies in this lesson are **educational examples**, not universal policies, legal definitions, or binding compliance conclusions. Implementation teams must verify applicable laws/contracts, source owners, data/security/privacy/records owners, and provider-specific technical behavior. This lesson's `SPECIAL_NOTE` field was left **empty**, so no additional hidden constraints need inference.

## 1. Learning outcomes

After this lesson, learners can:

1. Explain **Source classification** in migration and distinguish it from application/code classification, inventorying, data profiling, and data quality.
2. Build a **source register** capturing owner, environment, region, data forms, provenance, label hierarchy, purpose, access, retention, copies, and extraction constraints.
3. Distinguish **source type/technical role, data sensitivity, C/I/A impact, trust/provenance, business criticality, legal/contract obligations, and migration eligibility**.
4. Select classification granularity across **source, dataset, table, column/field, document, record, event, and field–copy/recipient edge**.
5. Manage **Unknown, inherited, proposed, verified, stale, conflicted, overridden, and downgraded** labels in a controlled manner.
6. Design **policy-aware source→staging→target mappings** covering allowed fields, transformations, encryption, ABAC/masking, retention, lineage, and expected dispositions.
7. Block unnecessary movement based on **purpose, minimization, lawful/contract basis, and data subject rights**, avoiding default `SELECT *` or whole-backup copies.
8. Evaluate source trust and extraction quality: CDC events, schema drift, data quality, duplicate records, timestamp versions, and authorization.
9. Choose migration mechanisms—batch, CDC, dual-write, backfill, shadow read, cutover, and rollback—with commensurate safeguards.
10. Handle logs/traces/debugging, object versions, caches, DLQs, SaaS partners, dev/test fixtures, AI/RAG indexes, and backups when migration generates copies.
11. Construct data contracts, YAML rules, JSON manifests, SQL schemas/queries, Java/Spring Boot skeletons, and Mermaid workflows.
12. Test **classification preservation, source-to-target lineage, purpose/actor rights, retention/holds, copy cleanup, error handling, and restore safety**.
13. Track **coverage, unresolved/Unknown/conflicts, label fidelity, sensitive excess, migration verification, stale source snapshots, and residual copies**.
14. Establish decision/exception registers, escalation paths, runbooks, and acceptance criteria for safe migrations.

## 2. What is Source classification, and what is it not?

The word "source" can be interpreted in multiple ways; here it means an **input data source or authoritative/replicated source in a migration plan**, not source-code classification. A source classification record must state **where the data resides, its nature/label, which attributes the source can be trusted for, who is accountable, and which conditions permit moving/transforming/using it**.

| Concept | Question | Does not self-prove |
|---|---|---|
| Source inventory | Which sources exist? | Data owner or accurate labels |
| Technical source category | DB, stream, file, SaaS, backup, API? | Content sensitivity |
| Data classification | Public/Internal/Confidential/Restricted or other class? | That data fields/copies were minimized |
| Trust/provenance | Where did the label and data originate, who attested? | That data stays accurate over time |
| Data profiling | Field types, counts, nulls, anomalies? | Permission to copy |
| Purpose classification | Authorized for which purpose/action? | That any recipient holds rights |
| Lifecycle/record class | Which retention, hold, or disposal applies? | That backups/replicas complied |
| Migration readiness | Can it be extracted/transformed/loaded safely? | That the target is verified |
| Target classification | Which attributes/controls does target carry? | That old source/copies were deleted |
| Evidence/verification | How was the outcome observed? | That out-of-scope paths are safe |

### 2.1. Storage location does not determine the label

A source database in a private subnet can still hold Restricted payment credentials. A file currently public does not mean its content is approved Public. Classification depends on **data, use case, impact, and obligations**, not just storage paths.

### 2.2. Migration success does not mean migrated safely

If 100% of rows are copied while labels drop, bucket IAM is overly broad, and expired source records land in the target, technical byte counts succeeded while governance failed.

### 2.3. Source-code classification is a different task

Repository license/secret scanning may matter when migrating configs, yet our direct focus is **classifying data sources inside the migration pipeline**. Never treat a README or Gradle project type as data approved to enter the target.

## 3. Classification dimensions that must stay separate

A single source can simultaneously be a **batch DB**, **Confidential**, **business-critical**, **untrusted as consent authority**, and **subject to a legal hold**. Never collapse these dimensions into one `HIGH`/`LOW` enum.

| Dimension | Example values | Effect |
|---|---|---|
| Source technology | RDBMS/object/event/SaaS/log | Adapters, snapshot/CDC, format |
| Authoritative role | System-of-record, cache, derived, backup | Data trust/repair priority |
| Sensitivity | Public, Internal, Confidential, Restricted, Unknown | Minimum access and egress controls |
| C/I/A impact | Confidentiality/Integrity/Availability tiers | Risk/cutover/DR design |
| Purpose | Delivery status, payment reconciliation | Field, row, and recipient allowlist |
| Subject/tenant scope | Tenant partition, legal entity, region | Isolation and residency |
| Data quality | Validated, partial, inconsistent, stale | Quarantine and migration gating |
| Provenance trust | Owner-attested, rule-derived, vendor-claimed | Review and verification effort |
| Lifecycle | Active, expired, held, tombstoned, archived | Eligibility, retention, disposition |
| Movement rights | Allowed, review-required, prohibited, unknown | Extract/block/quarantine |
| Access mode | Restricted read, masked, export-approved | Job principal and output rights |
| External recipients | Approved processor/consumer identities | Sharing governance |
| Copy count/lineage | Primary, replica, search, vendor, backup | Cleanup and restores |

### 3.1. Do not collapse C/I/A down to Confidentiality

Migrating payment balances or consent status incorrectly harms Integrity even if outputs are non-public. Destroying backups to "minimize" can harm Availability. Source reviews require all risk dimensions and appropriate recovery tests.

### 3.2. `Unknown` does not mean `Low`

If a scanner cannot read an encrypted archive or dynamic JSONB, record `Unknown` + owner/next action and apply conservative controls; never auto-label `Public` just to push migration past a gate.

### 3.3. An authoritative system is not automatically a trusted label source

A CRM may be the system of record for phone numbers yet lack authority to decide labels on regulated documents; classification registries/owners and provenance may live elsewhere.

## 4. Common source types in migration

| Source type | Data it may contain | Classification traps |
|---|---|---|
| SQL relational | Columns, JSONB, audits, LOBs | `SELECT *`; schema aliases; history tables |
| NoSQL/document DB | Nested arrays, dynamic keys | Unknown fields, polymorphic versions |
| Object storage | CSV, Parquet, PDF, images | Object tags, metadata, versions, ACLs |
| File share/drive | Email, docs, spreadsheets | Multiple shares, inherited labels, links |
| SaaS export/API | CRM, support, marketing data | Contracts, vendor/local permissions |
| Kafka/event bus | Payloads, keys, headers, DLQs | Schema history, replays, consumers |
| CDC/outbox | Before/after images, tombstones | Full row snapshots, event retention |
| Logs/APM/SIEM | Request bodies, tokens, trace attrs | Raw secrets captured by debugging |
| Cache/search index | Materialized fields, TTL | Stale raw contacts, query paths |
| Data warehouse/lake | Wide tables, derived attributes | Missing lineage and re-identification |
| Backup/DR snapshots | Old versions, keys, deleted data | Holds, restore resurrection |
| CI/test/local copies | Fixtures, dumps, screenshots | Unapproved production PII |
| Analytics/AI/RAG | Chunks, embeddings, prompts | Source ACLs/purposes lost |
| External archives | Partner CSVs, email attachments | Unmanaged copies, unknown retention |

### 4.1. Do not inventory only the primary production DB

Migrations often use a "dump database then upload" utility, creating local dumps, transport objects, staging buckets, query temp tables, and logs. Those copies can be just as sensitive as the origin.

### 4.2. Files/attachments require content-aware classification

A PDF tagged `Internal` in metadata may reveal identifiers upon text/image scanning; the tag could be stale/conflicted. OCR/NER still miss items and cannot inspect encrypted layers, so never treat no-match as verified `Public`.

### 4.3. Events and CDC carry data along side paths

Message headers, keys, error payloads, DLQs, replay snapshots, or old schema versions may carry full PII even after the v2 main body was trimmed.

## 5. Target objects and granularity

Source classification can start at the asset level, yet must go deeper when datasets are mixed.

| Granularity | Example | Benefit |
|---|---|---|
| Environment/account | Cloud account/cluster | Default controls |
| Data source | Old CRM database | Ownership and region |
| Dataset/table | `customer_orders` | Purpose, record family |
| Column/field | `recipientPhone` | Field minimization, masking |
| Nested schema path | `$.customer.contact.phone` | JSON/Avro/GraphQL |
| Row/record | Legal-hold record | Retention/eligibility |
| Document/file | Support attachment | Sensitivity of unstructured content |
| Event type/version | `DeliveryStatusChanged` v1/v2 | Schema drift and consumers |
| Object/version | Export CSV v12 | Physical disposition |
| Field–recipient edge | `rawPhone` → partner | Sharing scope |
| Field–copy edge | `supportNote` → RAG chunk | Propagation/copy risk |

### 5.1. Source-level labels are a floor, not always sufficient

A table holds name/address/credential fields; labeling the whole table `Restricted` protects better than a low default, yet still does not tell you which fields can be omitted before migration. Field-level necessity/projections are required.

### 5.2. Mixed-class datasets

A dataset mixes `Public` product descriptions and `Restricted` seller secrets. If the target serves only the public catalog, **selectively** migrate `Public` fields instead of copying the entire `Restricted` table.

### 5.3. Record-specific restrictions

Some records carry legal holds or deletion tombstones; schema-level labels alone cannot decide movement. Record families, identity mappings, hold lookups, and per-batch disposition/eligibility checks are needed.

### 5.4. Stable identities

Canonical `fieldRef`/`recordFamilyRef` must map across aliases/renames and versions; never use raw emails/phones, customer IDs, or secret values as measurement keys, metric labels, or ticket titles.

## 6. Minimum source classification record

A source register should store **attributes guiding policy**, without necessarily storing raw data values.

| Field | Content | Rationale |
|---|---|---|
| `sourceRef` / `sourceVersion` | Opaque ID, schema/version | Reproducibility |
| `sourceType` / `environment` | SQL, files, SaaS; prod/nonprod | Extraction restrictions |
| `authoritativeRole` | primary/replica/derived/backup | Truth priority |
| `businessOwnerRef` / `stewardRef` | Accountability | Approval/escalation |
| `technicalOwnerRef` | Adapter/infra on-call | Implementation |
| `tenantRegionScope` | Tenant/region reference | Boundary/residency |
| `sensitivityLabelRef` | Trusted label or `Unknown` | Baseline protection |
| `provenance` / `evidenceRef` | How label was confirmed | Confidence/freshness |
| `recordFamilyRef` | Data family for retention | Purpose and lifecycle |
| `purposeRefs` | Allowed processing purposes | Need-to-know filter |
| `approvedActorActionRefs` | Read/Export/Transform | Migration account grants |
| `recipientAllowlistRef` | Target/consumer scopes | Egress governance |
| `retentionRuleRef` / `holdRef` | Deletion constraints | Transfer/copy lifecycle |
| `fieldsAndLineageRef` | Canonical columns/schema | Projection/mapping |
| `copyInventoryRef` | Storage/replica/external | Residual risk |
| `lastScanAt` / `scanMode` | Coverage and freshness | Unknown distinction |
| `qualityState` / `conflictState` | Inconsistent mappings | Quarantine/review |
| `migrationEligibility` | `APPROVED`/`REVIEW`/`BLOCKED` | Gate |
| `exceptionRef` / `expiry` | Authorized special case | Not automatic compliance |

### 6.1. Ownerless data

A source without an owner cannot be auto-approved as `Public`. Set `OWNER_UNKNOWN` and route to the accountable governance group; for active risk, containment under incident policy may be required.

### 6.2. Metadata itself carries sensitivity

Bucket names, source paths, vendor lists, and `evidenceRef` values can reveal data architecture. The registry needs access controls, export authorization, auditing, and retention; never paste raw matches into tickets.

### 6.3. Mandatory label provenance

An auto-label from regex or ML is only a proposal when policy requires owner approval; metadata copied multiple times ceases to be authoritative when the source changes.

## 7. Classification state model for sources

States must distinguish **discovered** from **verified** and **eligible for migration**.

~~~mermaid
flowchart TD
    A["DISCOVERED_SOURCE"] --> B["INVENTORIED"]
    B --> C["CLASSIFICATION_PROPOSED"]
    C --> D{"Owner/evidence sufficient?"}
    D -->|No| E["UNKNOWN_OR_PARTIAL"]
    E --> F["Restricted intake and review"]
    F --> C
    D -->|Yes| G["CLASSIFICATION_VERIFIED"]
    G --> H["PURPOSE_AND_LIFECYCLE_REVIEW"]
    H --> I{"Migration scope permitted?"}
    I -->|No| J["BLOCKED_OR_HELD"]
    I -->|Conditional| K["APPROVED_WITH_CONSTRAINTS"]
    I -->|Yes| L["APPROVED_FOR_SPECIFIC_TARGET"]
    K --> M["Migration plan and gates"]
    L --> M
    M --> N["SOURCE_TO_TARGET_VERIFIED"]
    N --> O["POST_CUTOVER_MONITORING"]
    O --> P{"Schema/policy/recipient changed?"}
    P -->|Yes| C
    P -->|No| O
~~~

### 7.1. Verified classification ≠ authorized export

An owner confirming a source is `Restricted` states only the data class. Migration export still requires approval of purpose, actor actions, recipient, location/region, retention, and security controls.

### 7.2. `Unknown` never creates an auto-allow

If a scanner cannot read a source, policy may require halting migration, isolated quarantine staging, or manual review under authority; never force one universal automated decision onto all cases.

### 7.3. Verify targets independently

`SOURCE_TO_TARGET_VERIFIED` may be recorded only after actual readback of target labels/ACLs/purpose/retention and lineage. A verified source label does not guarantee metadata migrated accurately.

## 8. General workflow for pre-migration source classification

A sound workflow:

1. Lock source scope from the **authoritative inventory**, adding discovered shadow data/copies.
2. Identify **source/technical types**, authoritative roles, and access capabilities.
3. Retrieve **schema/field/record/document/event inventories**, including aliases, dynamic paths, and versions/headers.
4. Identify **owners, purposes, recipients, data subjects/tenants/regions, and retention**.
5. Scan/analyze **sensitivity, confidence, and unknowns** using metadata, rules, and authorized sampling/controlled content reviews.
6. Resolve **label conflicts, inheritance, policy updates, stale evidence**, and risk reviews.
7. Lock **migration eligibility**, allowed fields/rows, transformations, target controls, and hold/deletion rules.
8. Approve **migration manifests, mappings, data contracts, and processor/recipient rights**.
9. Test with **synthetic data**, checking validation/completeness/negative authorization.
10. Stage/extract inside controlled enclaves with least privilege and encrypted transport/storage where appropriate.
11. Verify labels, allowed fields, effective access, records, lineage, and per-copy dispositions.
12. Cut over through gated criteria, monitor drift/rollbacks, and settle staging/temp/source copies per approved schedules.

### 8.1. Classification is an operational input, not decoration

Policies must **enforce** decisions: e.g., a `Restricted` source targeting a `Public` bucket fails the gate, not merely emitting an email warning.

### 8.2. Do not use a migration task to grant unbounded new privileges

Extraction service accounts need `READ`/`EXPORT` scoped strictly to the exact dataset/fields/records and window, with credential rotation/auditing—never an indefinite admin token.

## 9. Practical source inventory and data discovery

### 9.1. Combining control plane and data plane

Control plane: catalogs, schemas, object tags, role grants, retention schedules, vendor configs. Data plane: actual queries, fields, effective ACL checks, authorized content classifiers, sampled event shapes, and transform outputs. Both can disagree.

### 9.2. Schema- and content-based classification

Regex/keywords/NER/checksums/structured data discovery help propose classes. Yet a field named `secret` may be an example, free text lacking keywords can still carry PII, and encrypted objects cannot be scanned. **No match ≠ `Public`**, and confidence scores never replace owner approval.

### 9.3. Scan boundaries and sampling

Scanning a 1% row sample does not prove the remaining 99% lack PII; high risk or heterogeneous schemas demand an approved verification strategy. Log `scanMode`, supported modalities, pagination, `lastHealthyAt`, and false-negative caveats.

### 9.4. Source connector 403/429/timeout

Do not treat an empty result caused by permission denied as an empty source. Open a `SOURCE_UNOBSERVABLE` finding, keep it in the denominator, assign platform/data owners, and review access/security.

### 9.5. Data discovery itself can create sensitive copies

A classifier sending raw rows to an external API creates a new egress path; the classification pipeline itself requires purpose/recipient/retention, field projections, least privilege, and no raw logging.

## 10. Classifying sources by purpose and necessity

Migration is not an excuse to "copy everything because it might be useful later". Each target dataset/consumer needs an approved `purposeRef`, necessary fields list, record scope, granularity, and retention.

| Flow | Example necessary data | Avoid moving | Rationale |
|---|---|---|---|
| Order status read model | `orderRef`/status/ETA | Full address, raw payment ref | Customer viewing |
| Courier task | `taskRef` + contact in active task | Global customer `riskScore` | Limited task purpose |
| BI delivery trends | Date, zone, aggregate status counts | `recipientPhone`/email | Aggregate analytics |
| Payment reconciliation | Scoped transaction refs | Full `supportNote` | Financial accuracy |
| Security operations | Route template, decision, time, `actorRef` | Raw `Authorization` headers | Diagnostic/audit |
| Search index | Approved searchable fields | Private comments by default | Least exposure |
| RAG support | Authorized status summary | Unrestricted support tickets | Current ACL/purpose |
| Synthetic nonprod | Invented order/status data | Production customer dumps | Test isolation |

### 10.1. Source classification and target use cases must meet

A `Restricted` source does not prohibit all migrations; it can move within proper scope to an authorized target with matching controls. Conversely, an `Internal` source does not grant every target read access: without a purpose, fields remain excessive.

### 10.2. Data quality and deletion duties affect eligibility

A row subject to a deletion request or accuracy correction must not be backfilled from an old snapshot and revived in the new system. Apply tombstone/correction registries and review holds/contract scope.

### 10.3. Required-field completeness

Omitting raw `recipientPhone` from a customer status view is right, yet omitting `deliveryStatus` breaks the feature and fails migration acceptance. Run positive business behavior checks alongside negative privacy tests.

## 11. Trusted labels and provenance during migration

A label is useful only when consumers know **who, using which rule, when, and on which data version** confirmed it. "There was a `Confidential` tag in the CSV header" does not prove accurate classification.

### 11.1. Classification sources carry different trust levels

| Classification source | Strengths | Limitations | Handling |
|---|---|---|---|
| Data owner attestation | Official context and purpose | Can go stale if source changes | Version/freshness checks |
| Approved catalog policy | Consistency | Coverage depends on inventory | Verify source binding |
| Deterministic detector | Reproducible for known patterns | False negatives/positives | Controlled review, calibrate |
| ML/NER classifier | Detects unstructured patterns | Non-deterministic, confidence | Proposal/reviewer gating |
| Inherited parent label | Fast propagation | Labels can drop on copies | Trust-chain validation |
| Vendor-provided claim | Explains source behavior | Not always auditable | Contract/provenance limits |
| Manual operator override | Handles exception cases | Risks over-broad/downgrade | Reason, approver, expiry |
| Historical migration manifest | Carries lineage | Policies and schemas shift | Revalidate against current |

### 11.2. Label states are more than strings

Support `VERIFIED`, `PROPOSED`, `INHERITED_VALID`, `STALE`, `CONFLICTED`, `UNKNOWN`, `OVERRIDE_PENDING`, and `EXCEPTION_APPROVED`. Never assume an existing label is `VERIFIED`; check state/provenance/policy version.

### 11.3. Separate confidence from impact

A classifier reporting 0.62 confidence for credential patterns on a public object should not be treated as `Low` simply because probability is modest. Restricted staging/incident triage may be warranted before owner review per approved risk policy.

### 11.4. Snapshot freshness

A source validly labeled last month whose schema just added a free-text field needs a fresh review. Record `sourceSchemaVersion`, `dataFingerprint`/`provenanceRef`, `verifiedAt`, `reviewedActorRef`, and `policyVersion`.

### 11.5. Do not put raw matched values into manifests

Label evidence only needs `ruleID`, category, `fieldRef`, confidence band, scan scope, and a controlled `evidenceRef`. When reviewers need raw samples, route through an approved evidence vault under current access decisions.

## 12. Label inheritance and propagation across pipelines

Classification can inherit from dataset/table/folder down to field/object/conversion, yet explicit rules must govern both **sensitivity escalation** and **transformations that reduce linkability**.

### 12.1. Preserve by default

If a `Restricted` source field is copied raw to the target, the target must not automatically drop to `Internal`. Field aliases, format conversions, compression, encryption, partitioning, or backups do not make contents less sensitive.

### 12.2. Union/merge of multiple sources

When a target table combines a `Confidential` customer source and a `Restricted` payment event, the target dataset/control boundary must satisfy **the obligations of contributing data**; never override with a lower static target label.

### 12.3. Split/extract can reduce footprint

If only `orderRef`/`status`/`ETA` go to the status read model, the target contains no raw payment credentials. The output profile may then carry an appropriate label reflecting its actual fields and re-identification context, without **lowering** the source's own label.

### 12.4. Derived data is not automatically `Public`

Hashed emails, pseudonymous `customerRef` values, risk scores, embeddings, small-cohort aggregates, or contact summaries may remain sensitive/linkable. Declassify only when the transformation is approved and backed by proportional threat/inference review.

### 12.5. Label propagation is not always automatic in vendor systems

CSV exports strip object tags, Parquet metadata differs from schema registries, broker consumers drop header labels, and ETL disconnects catalog links. Migrations must verify target metadata + enforcement directly rather than trusting lineage assumptions.

### 12.6. Field vs dataset labels

A target dataset holds both `Public` and `Restricted` fields; a dataset-wide `Restricted` floor prevents oversharing, while field-level profiles still enable minimizing authorized reads. Targets lacking field-level labels require compensating controls/segregation per approval.

## 13. Conflict resolution: source and target disagree on labels

Conflicts arise when two sources disagree on classification, field provenance, owner, purpose, or retention. Never resolve by "picking the easiest label".

| Conflict | Example | Resolution |
|---|---|---|
| Lower label downstream | Source `Restricted`, target `Internal` | Block/quarantine, authoritative review |
| Multiple source classes | `Public` catalog + `Confidential` CRM | Reconcile per-field/per-flow |
| Owner mismatch | CRM owner vs data lake steward | Identify accountable decision owner |
| Purpose mismatch | Delivery ops → marketing | Block unless approved basis exists |
| Retention mismatch | Source 30 days vs target indefinite | Approved schedule mapping, TTL |
| Hold conflict | Source held, target purge job running | Hold-aware disposition guard |
| Stale classification | Unreviewed new `supportNote` v5 | Reclassify before raw transfer |
| Unverifiable vendor claim | Provider claims "encrypted" | Record limitation; no silent trust |
| Masking mismatch | Source masked API, target raw DB | Verify representation/access |
| Residency mismatch | Data restricted to region A, target B | Legal/contract review before transfer |

### 13.1. Conservative interim controls

While owner resolution is pending, the safe path is **restricting access and keeping sensitive data out of out-of-scope targets**. Avoid blocking unrelated critical services unnecessarily; authorities weigh Availability alongside risk.

### 13.2. Taking the highest label is not the whole solution

If the source has a hold and the target has an expiry, merely taking max sensitivity fails retention obligations. Attributes often combine via **constraint conjunction** and exception-specific logic rather than a simple `Public < Internal < Confidential < Restricted` ordering.

### 13.3. Human approval and history

Label downgrades or conflict resolutions require `approverRef`, `reasonCode`, `evidenceRef`, affected field/record/copy scope, `occurredAt`, and policy version. Avoid rewriting history to make metrics green.

### 13.4. Do not fabricate classification probabilities

An internal "trust score" helps prioritize reviews yet is neither legal certainty nor probability of a breach. Final determinations depend on owners/approved policies.

## 14. Unstructured sources and untrustworthy metadata

Migration sources often contain scanned PDFs, images, emails, chat messages, spreadsheets, zipped attachments, binary dumps, or free-text notes. Static schemas alone cannot classify their contents.

### 14.1. Layered inspection

1. Content type from trusted detection, not just file extensions.
2. Container metadata: document author, tags, revision history, embedded links.
3. Extracted text/OCR/NER with coverage and confidence tracking.
4. Attachments/embedded objects: spreadsheets with hidden sheets, PDF annotations, images with EXIF.
5. Access/sharing state: public links, recipients, tenant roles.
6. Record-specific retention/holds and lawful processing purposes.

### 14.2. Do not rely on file extensions

A `.csv` may hold free-text PII; a `.png` may be a credential screenshot; an encrypted `.zip` may be unreadable. Record content-scanner support status and `Unknown` if decryption rights/inspection capabilities are absent.

### 14.3. OCR/NER are tools, not universal certification

A classifier reading 80% of documents does not prove the remaining 20% are `Public`. Unscannable objects belong in a review backlog with owners, high-risk fallback controls, and explicit coverage metrics.

### 14.4. Hidden metadata survives redacted rendering

A PDF appearing visually masked over phone numbers may keep raw text layers/comments/metadata. When migrating/redacting, test extracted and exposed bytes at the target—never inspect screenshots alone.

### 14.5. Source retention vs derivative retention

An email with a support attachment may be under legal hold while its extracted plain text/search index needs a different lifecycle. The copy ledger must trace source documents/versions → derivatives and approved dispositions.

## 15. Classifying migration readiness (migration eligibility)

A verified `Confidential` source may legitimately migrate to the right target with proper controls. An `Internal` source lacking an approved migration purpose may be blocked. Thus, eligibility tracks extra dimensions.

| Eligibility | Meaning | Action |
|---|---|---|
| `APPROVED_FOR_TARGET_SCOPE` | Allowed fields/records/recipients clear | Migrate with gates |
| `APPROVED_WITH_TRANSFORMATION` | Must mask/aggregate/filter | Transform and verify |
| `REVIEW_REQUIRED` | Missing owner/purpose/label/evidence | Quarantine/limit access |
| `BLOCKED_BY_POLICY` | Prohibited purpose/region/recipient | Do not extract into target |
| `HELD_WITH_CONSTRAINTS` | Hold/retention requires preservation | Approved scope and access |
| `DELETION_PENDING` | Record subject to disposition | Apply tombstones, hold review |
| `UNKNOWN_SOURCE_SCOPE` | Connector cannot enumerate | Prevent false full completion |
| `EXCEPTION_APPROVED_EXPIRING` | Timebound scoped deviation | Track residual risk and review |

### 15.1. Gates do not self-enforce from YAML tags

Setting `migrationEligibility=APPROVED` in a catalog does nothing if the ETL job still executes `SELECT *` into an unrestricted bucket. Enforcement demands service/IAM/data contracts and tests.

### 15.2. Data subject requests and holds take precedence per obligation

If a row has `DELETION_PENDING`, never blindly copy it from historical snapshots. If a valid hold applies, never delete against the decision; handle held records per access/restore restrictions and next review dates.

### 15.3. Missing purpose triggers review

Never accept "the business wants all data" as a purpose statement. Specify concrete tasks, data attributes, actors/recipients, necessity, lifetime, and approvals.

## 16. Source-to-target mapping and classification contracts

A mapping must carry both data fields and **control metadata**, or establish equivalent target controls. Mapping column names/types alone is insufficient.

| Source aspect | Required mapping | Target verification |
|---|---|---|
| Canonical `fieldRef` | Source column → target path | Rename/alias lineage |
| Data class | `Confidential`/`Restricted`/`Unknown` | Label and enforcement |
| `PurposeRef` | Allowed tasks/flows | Field/record policy |
| Tenant/subject scope | `TenantRef`, region, partition | No cross-tenant joins |
| Actor/action | `READ`, `EXPORT`, `MASK`/`REVEAL` | Effective authorization |
| Transformation | Drop, mask, tokenize, aggregate | Actual representation |
| `RetentionRuleRef` | TTL/record schedule | Effective lifecycle controls |
| Hold/tombstone | Preserve/delete constraints | No unauthorized resurrection |
| Provenance/evidence | Source schema and policy versions | Audit chain |
| Copy inventory | Staging/export/backup/target | Post-cutover disposal |
| Data quality invariants | Keys, referential integrity | Positive functional tests |
| Target storage/region | Approved recipient and residency | Effective provider configuration |

### 16.1. Target labels are not blind string copies

If the target uses a different taxonomy, mapping requires semantic equivalence and owner approval—never case-insensitive string mapping like `RESTRICTED → internal` merely because the target lacks a matching tier.

### 16.2. Preserve `fieldRef` across transformations

An encrypted/tokenized derived field may still link back to a source individual. Lineage mapping supports deletion/correction, auditing, and ABAC. Do not strip `sourceRef` when generating surrogate keys without a controlled mapping.

### 16.3. Do not dump extra fields into "temporary" staging

Staging raw full databases only to drop 70% of fields later still creates an unnecessary sensitive copy. Apply source projections/minimal extraction whenever feasible and authorized; if raw staging is unavoidable, enforce explicit risk approval, TTL, IAM, encryption, and cleanup.

### 16.4. Target owners must accept obligations

The target app/system owner is accountable for enforcing labels/purpose/retention, not just "receiving files". Data owners define semantics; platform security verifies effective controls.

## 17. Minimization at each migration step

A migration crosses multiple data boundaries:

~~~mermaid
flowchart LR
    S["Classified source"] -->|authorized projection| E["Extraction service"]
    E -->|scoped transport| T["Restricted staging"]
    T -->|approved transform| V["Validation/quarantine"]
    V -->|minimal load| D["Target data store"]
    D --> P["Authorized serving profiles"]
    E -. "audit metadata" .-> A["Metadata-only evidence"]
    T -. "TTL / copy ledger" .-> C["Lifecycle controller"]
    V -. "reject opaque refs" .-> Q["Error queue with safe payload"]
    D -. "label/ACL readback" .-> R["Verifier"]
    P -. "negative auth tests" .-> R
~~~

### 17.1. Collection/read minimization

`SELECT` only necessary columns and rows, filter tenant/purpose early, and resolve deletion/hold eligibility. For API sources, use endpoint field masks/projections instead of bulk dumps whenever supported and authorized.

### 17.2. Transport minimization

Never embed raw identifiers in filenames, signed URLs, message keys, or cloud audit parameters. Encryption in transit and at rest protects confidentiality but **does not make unnecessary collection permissible**.

### 17.3. Staging minimization

Setting an illustrative 24h TTL on a staging bucket does not guarantee physical erasure of versions/backups; enforce per-copy lifecycle outcomes, object versioning/replication semantics, and cleanup-failure monitoring.

### 17.4. Transforms and outputs

When the target only consumes aggregates, aggregate at the earliest appropriate boundary. For masking/tokenization, distinguish changing representation from removing fields; lookup tables/key scopes require approval.

### 17.5. Error-handling minimization

A rejected row whose raw `supportNote` fails parsing must not push the full payload to a shared DLQ/log/support ticket. Use an opaque `recordRef`, bounded reason codes, and a controlled reprocess vault when necessary.

## 18. Retention, holds, deletions, and corrections when moving sources

A migration risks **extending lifecycles indefinitely** by copying to a target with fresh default TTLs, or **resurrecting** previously deleted data.

### 18.1. Retention anchors need semantic continuity

If a source record's `createdAt` is 2 years old and policy calculates retention from `eventAt`, the target must not reset age using `importedAt` and retain it for another full cycle; preserve approved retention anchors and mappings within real obligations.

### 18.2. Legal holds need scoped enforcement

A subset of records under hold does not permit keeping the entire database indefinitely; nor may holds be dropped upon moving to target. Map `HoldRef`/authority, access restrictions, review times, and release triggers.

### 18.3. Tombstones/replays

CDC or importing old snapshots can reinsert deleted records. Migrations must enforce current tombstone/deletion logs or equivalent source-of-truth snapshot/sequence guards, verifying zero resurrection prior to cutover.

### 18.4. Data corrections

If a name/address was recently corrected, an old warehouse export can overwrite the accurate source value; rely on source authority, version ordering, correction manifests, and record-level consistency verification.

### 18.5. Backups and immutability

An immutable backup may legitimately hold data under recovery/hold policy; never destroy shared encryption keys just to report cleanup complete. Restrict access, enforce restore gates, execute planned dispositions when authorized, and report `HELD`/`RETAINED_APPROVED` instead of `VERIFIED_DISPOSED`.

### 18.6. Data due for deletion before migration

If records have expired without holds/other obligations, policy may require disposition rather than transfer—never retain them by default under a target name "just in case".

## 19. Source, target, and migration account access controls

### 19.1. Action-based least privilege

Source reader principals need strictly approved `READ`/`EXPORT`; target writers may write only to exact approved collections/fields/tenant scopes; validation reviewers do not receive bulk raw export rights unnecessarily.

### 19.2. Separate human and service identities

Migration runners use ephemeral credentials/timebound access, verified identities, and action audits; avoid shared root DB accounts or embedding credentials in pipeline YAML/logs.

### 19.3. ABAC/PDP at the target

Source labels, record tenants, actor purposes, and actions may require PDP/PEP enforcement. Never trust client-supplied headers claiming `classification: PUBLIC`; resolve trusted metadata server-side.

### 19.4. Field-level reveal differs from read

`READ_MASKED` does not grant `REVEAL_RAW`, `COPY_RAW`, `EXPORT`, or `DELETE`. A support agent may view a masked phone number in the app without downloading full CSVs; test both authorized and denied combinations.

### 19.5. Signed URLs and resource ACLs

Marking a target bucket private is insufficient if old public object versions, long-lived signed URLs, CDN caches, or external shared links remain reachable. Copy reviews need effective access readbacks.

### 19.6. SoD and break-glass

High-risk migrations may require independent approval; break-glass accounts must be scoped, timebound/audited, and reviewed post-use. Never bypass labels across the entire migration window by default.

## 20. Sharing and external recipients in source migration

Migrations often send data to cloud services, SaaS importers, managed ETL tools, external consultants, or partners. Each recipient introduces a new data flow or widens an existing one.

### 20.1. Recipient review

Verify approved recipients, purposes, regions, subprocessors, contractual terms, field allowlists, retention, deletion APIs, access models, and onward transfers per authority.

### 20.2. Data class does not automatically permit export

An `Internal` source may be approved solely for order operations; exporting it to vendor analytics serves a different purpose and still requires approval. `Confidential` data may move through an authorized processor under commensurate controls.

### 20.3. Vendor reporting `Accepted` is not `Verified`

A provider returning HTTP 202 `Accepted` for a deletion request may not have erased data yet. Record `Pending`/`Recipient-reported` until evidence within available scope arrives; unknown copies require a sponsor and next actions.

### 20.4. Migration tool telemetry

An ETL SaaS may store query text, job samples, failed rows, debug traces, or connector secrets. Classify tool outputs/log recipients, not only the data-plane target.

### 20.5. Unmanaged exports

An engineer downloading a full export to a laptop or emailing a vendor "to move faster" spawns an out-of-inventory copy. Permit only approved channels/roles; if an incident occurs, create a copy ledger entry and remediate rather than ignoring it because the import eventually succeeded.

## 21. Batch migration, CDC, dual-write, and classification drift

No single transfer mechanism suits every source. Each introduces chokepoints where labels, timestamps, access scopes, and copies can drop.

| Migration mode | How it works | Source classification risks |
|---|---|---|
| One-time batch | Snapshot then import | Stale snapshots, old deletion replay |
| Incremental batches | Partition/window deltas | Gaps, duplicate windows, policy drift |
| CDC | Stream inserts/updates/deletes | Before-images with PII, tombstone lag |
| Dual-write | Both old and new written | Divergent labels/retention/consent |
| Shadow read | Read target alongside old | Raw debug payloads, extra exposure |
| Bulk export to SaaS | External file import | Unknown recipient copies/retention |
| Reindex/search rebuild | Recompute derived index | ACLs/labels/tombstones dropped |
| Lakehouse migration | Copy Parquet partitions | Hidden columns/object metadata |
| Backup/restore | Restore physical snapshot | Old rights/deleted records revived |

### 21.1. Batch snapshots

Snapshots require consistent read boundaries and source watermarks; pin or reconcile label/hold/purpose registries. If copying spans hours, source policies may change mid-batch: store `policyVersion` per chunk and revalidate before publishing.

### 21.2. CDC before/after images

Change events may record both old and new raw values; brokers, DLQs, schema registries, and third-party connectors each carry distinct retention. Even if the target needs only 3 fields, raw before-images should not reach out-of-purpose consumers.

### 21.3. Dual-write divergence

If an app writes to both source and target, one side may fail an auth/label/TTL update while the other succeeds. Enforce mismatch metrics, version conflict resolvers, safe retries, and no silent fallback to a more permissive target.

### 21.4. Idempotency and duplicate events

Repeated CDC events must not create extra copies/records or divergent labels. Use stable migration `eventRef`/`recordRef` with transaction/outbox/replay windows, avoiding personal identifiers as Kafka keys if prohibited by policy.

### 21.5. Do not use "last write wins" for all attributes

A stale event arriving late can downgrade classification, remove a hold, or overwrite a corrected address. Control metadata usually demands policy-authoritative precedence/version checks, distinct from business values.

## 22. Mapping classifications across schema changes

Source column names/types do not necessarily match targets; migration manifests must capture **canonical field concepts and transformation semantics**.

| Source field | Target field | Transformation | Classification caution |
|---|---|---|---|
| `recipient_phone` | `courierContactRef` | Approved tokenization | Lookup remains linkable |
| `delivery_status` | `status` | Enum mapping | Preserve correctness |
| `created_at` | `eventOccurredAt` | Time normalization | Retention anchor unchanged |
| `support_note` | not imported | Drop from status read model | Source/copies still exist |
| `payment_ref` | not imported | Exclude | Prevent accidental debug output |
| `customer_email` | `notificationDestination` | Scoped projection | Purpose/action-specific |
| `city` | `geographicRegion` | Normalize | Small-group inference possible |
| `entire_customer_json` | `NOT_ALLOWED` | No arbitrary JSON map | Unknown nested fields |
| `old_classification` | `target_label_ref` | Trusted semantic mapping | No downgrade by string |
| `legal_hold_ref` | `target_hold_constraint` | Preserve scoped hold | No automatic expiry reset |

### 22.1. Column rename vs removal

If source `phone` is renamed `mobileNumber`, the **semantic field still exists**; dashboards must not report "one PII field removed". Canonical lineage ensures accurate source-to-target reconciliation.

### 22.2. Nested/dynamic fields

JSONB/Avro unions/GraphQL dynamic projections can introduce uncataloged fields; never use open-ended dynamic maps to pass raw fields beyond the allowlist. Unknown dynamic paths must be reviewed/denied/quarantined per policy.

### 22.3. Type conversions can cause integrity issues

Converting decimal currency to `double` loses precision; wrong local/UTC timestamp conversions corrupt retention anchors; encoding bugs can garble masked values. Classification protects confidentiality, whereas migration validation also requires Integrity and Availability.

### 22.4. Blank/null is not genuinely deleting a field

If the target keeps a `rawPhone` key populated with `null`, schema-level field presence persists and the source may still be read/logged. Distinguish `OMIT`, `NULL`, `MASK`, `TOKENIZE`, `DROP`, `DELETE_SOURCE`, and `DISPOSE_COPY`.

## 23. Migration staging: where risk escalates rapidly

Staging often lingers "temporarily" with broad permissions, hard-to-delete snapshots, or unowned raw debugging dumps.

### 23.1. Designing compliant staging

- Dedicated network/storage boundaries, never public by default.
- Dedicated least-privilege service identities and encrypted transport/storage matching sensitivity.
- Dataset/field labels and immutable provenance refs linked to source.
- Approved TTL/retention/hold policies, with backups/versioning reviewed.
- Bounded object names/metadata free of customer IDs or secrets.
- Job logs containing only counts/codes/opaque `batchRef`, never raw rows.
- Error quarantine with dedicated ACLs/retention—never email failed CSVs.
- Source/target permissions reviewed prior to job execution.
- Staging copy ledger tracking objects/versions/replicas/temp tables.
- Cleanup with actual readback and failure escalation.

### 23.2. TTL does not mean all copies were erased

A bucket lifecycle rule may write only a delete marker when versioning is active. Account for provider-specific semantics, noncurrent versions, replication, and recovery copies before reporting disposed.

### 23.3. Sampling real data for tests

Never use production snapshots on laptops/staging by default. Use synthetic data first; if real data is strictly required, obtain business/security approval, field minimization, access bounds, region controls, expiry, copy tracking, and cleanup.

### 23.4. Quarantine on classification mismatch

If a `Restricted` row appears in a batch declared `Internal`, halt/suspend publishing for the affected scope, restrict quarantine, and re-evaluate mappings. Never "repair" mismatches by lowering source labels.

## 24. Cutover and rollback from a data-protection perspective

Cutover switches data-serving paths, so checks go beyond traffic/success rates: verify **effective rights, metadata, retention, read paths, copies, and safe rollback capability**.

### 24.1. Pre-cutover gates

- Inventory and data/field class coverage meet approved acceptance criteria.
- Migration mappings/purposes/recipient scopes approved by owners.
- Target policy enforcement, IAM/ABAC/masking, and export controls tested.
- No high-risk unresolved `Unknown` creating out-of-scope exposure.
- Source-to-target validation verified per row/field/tenant/record family.
- Legal holds, retention, tombstones, and correction versions synchronized.
- Backups/restores, source re-enablement, and rollback safety plans ready.
- Monitoring tracks source/target watermarks, label drift, and DLP alerts.
- Staging/copy ledger, cleanup owners, and approved deadlines established.

### 24.2. Canary rollout

Shift only a scoped tenant/dataset cohort and test controlled representations alongside negative auth/field checks. Never use real personal data in public canaries; if a production canary is required, secure owner/risk approvals and minimal probes.

### 24.3. Rollback is not automatically authorized

Reverting to the source can resurrect public v1 endpoints or older labels/retention/consent states. Rollback gates must reapply current policies/tombstones, audit events, and restrict legacy egress paths.

### 24.4. Dual-read must not generate raw comparison logs

Shadow comparisons can dump both old and new payloads into APM debug logs. Substitute safe keyed field-level counts/hashes and a controlled diff vault when truly required; hashes may remain linkable and also require protection.

### 24.5. Decommissioning the source

Never delete sources without verification/records hold/recovery approvals; yet do not retain sources indefinitely "just in case" without owners/retention. During decommission, audit admin accounts, credentials, backups, replicas, object versions, and third-party exports.

## 25. Source-to-target verification matrix

Meaningful migration proof requires both **data completeness** and **policy fidelity** within scope.

| Assertion | Suggested evidence | False pass to avoid |
|---|---|---|
| Allowed rows migrated | Counts per tenant/partition with `snapshotRef` | Equal counts yet different records |
| Required fields preserved | Schema/functional tests | Equal counts yet wrong nulls |
| Unnecessary fields absent | Contract and data-plane scans | Hidden in UI yet raw in JSON |
| Sensitivity labels mapped | Target label readback | Metadata CSV unapplied |
| Trust/provenance intact | Lineage refs/checksums | Alias rename counted as removed |
| Purpose enforced | PDP/ABAC negative tests | Comment inside policy file |
| Tenant boundary intact | Cross-tenant access/row tests | Single test user only |
| Mask/export actions accurate | `READ_MASKED`/`EXPORT_RAW` tests | UI masking alone |
| Retention anchor preserved | Compare approved record lifecycle metadata | TTL reset at import |
| Holds respected | Hold-aware write/disposition tests | Hold copied as free-text note |
| Tombstones applied | Restore/replay negative tests | Source query merely missing row |
| Existing copies tracked | Copy inventory and versioning | Cleaning one object only |
| Vendor obligations retained | Contracts/receipts/dispositions | HTTP 202 Accepted |
| Logging minimized | Synthetic canaries across sinks | App logger clean alone |
| Monitoring healthy | Connector watermarks/coverage | Zero findings during outage |
| Recoverability verified | Isolated positive restore tests | Destroying backup key to minimize |

### 25.1. Bytes and row counts are insufficient

Loading a million records with broken tenant ACLs or dropped classifications is a high-impact failure. Row counts must break down by category/tenant/record family with source snapshot anchors and integrity checks.

### 25.2. Count = 0 does not prove absence of data

If the source connector hits 403 or the target scanner lacks permissions, "0 sensitive fields" is `UNKNOWN_NOT_OBSERVED`, not verified absence.

### 25.3. Verification requires actual target state

A policy file specifying `target_label: Restricted` while target object/column tags or ABAC enforcement remain unapplied stays pending/unverified—never trust the plan alone.

### 25.4. One negative auth test has limited scope

A `GET` from User A returning 403 on Record B only proves that specific actor/action/path; bulk exports, partner service identities, or old signed links may behave differently. Coverage matrices must list tested profiles explicitly.

## 26. JSON manifest describing source classification and migration

Manifests must document **source, versions, owners, label/evidence sources, purpose, target/recipient, field mappings, lifecycle, and verification plans**, without embedding raw PII or credentials in JSON.

~~~json
{
  "manifestRef": "MIG-DEMO-2026-004",
  "sourceRef": "orders-legacy-production",
  "sourceSchemaVersion": "orders-v5",
  "sourceType": "POSTGRESQL_RELATIONAL",
  "authoritativeRole": "SYSTEM_OF_RECORD",
  "environment": "production",
  "tenantScopeRef": "scoped-business-tenant-set",
  "sourceOwnerRoleRef": "orders-data-owner",
  "classificationState": "VERIFIED_WITH_KNOWN_GAPS",
  "sourceSensitivityRef": "CONFIDENTIAL_WITH_RESTRICTED_FIELDS",
  "classificationPolicyVersion": "DATA-LABELS-V5",
  "purposeRef": "CUSTOMER_VIEW_DELIVERY_STATUS",
  "migrationEligibility": "APPROVED_WITH_TRANSFORMATION",
  "recipientRef": "order-status-read-model",
  "targetRef": "order-status-v2",
  "sourceSnapshotRef": "snapshot-opaque-2026-11-30",
  "sourceWatermarkRef": "wal-position-opaque",
  "fieldMappings": [
    {
      "canonicalFieldRef": "ORDER_REF",
      "sourcePath": "orders.order_ref",
      "targetPath": "status.orderRef",
      "action": "COPY",
      "required": true
    },
    {
      "canonicalFieldRef": "DELIVERY_STATUS",
      "sourcePath": "orders.delivery_status",
      "targetPath": "status.deliveryStatus",
      "action": "COPY",
      "required": true
    },
    {
      "canonicalFieldRef": "RECIPIENT_PHONE",
      "sourcePath": "orders.recipient_phone",
      "targetPath": null,
      "action": "EXCLUDE",
      "required": false
    },
    {
      "canonicalFieldRef": "PAYMENT_CREDENTIAL_REF",
      "sourcePath": "orders.payment_credential_ref",
      "targetPath": null,
      "action": "EXCLUDE",
      "required": false
    }
  ],
  "retentionRuleRef": "ORDER_STATUS_APPROVED_RETENTION",
  "holdRuleRef": "CHECK_RECORD_LEVEL_HOLDS",
  "deletionTombstoneSourceRef": "approved-deletion-ledger",
  "stagingPolicyRef": "RESTRICTED_TEMP_COPY",
  "copyInventoryRef": "migration-copy-ledger-demo",
  "sourceScanCoverage": "SCHEMA_PLUS_APPROVED_RUNTIME_SAMPLE",
  "unresolvedPaths": ["orders.dynamic_metadata"],
  "reviewerRoleRef": "data-security-review",
  "reviewDecisionRef": "decision-controlled-004",
  "verificationPlanRef": "verify-order-status-v2",
  "lastReviewedAt": "2026-11-30T08:00:00Z",
  "containsRawValues": false
}
~~~

### 26.1. `VERIFIED_WITH_KNOWN_GAPS` is not full-source approval

If `unresolvedPaths` remain, default full-source migration is unauthorized. `APPROVED_WITH_TRANSFORMATION` means only the exact extraction allowlist is approved while unknown paths are excluded/quarantined per policy.

### 26.2. Manifests do not self-grant authority

A caller editing `targetRef`/`fieldMappings` or `classificationState` in a request does not alter approved policy. The backend resolves actors, versions, policy owners, and target mappings from trusted registries and checks integrity.

### 26.3. CDC watermarks are not UTC timestamps

WAL positions, Kafka offsets, and vendor cursors carry distinct semantics. Record source-specific checkpoints, consistency guarantees, schema/policy versions, and reconciliation strategies.

### 26.4. Metadata needs permissions

Source paths/field names can expose system architecture or identities. Catalogs/manifests need bounded access, export reviews, auditing, and retention; `evidenceRef` must not be a long-lived bearer link.

## 27. YAML policy-as-code for the classification gate

The illustrative policy below requires evaluators/adapters and approvals before taking effect; storing a YAML file alone does not guarantee runtime migrations obey policy.

~~~yaml
policy_id: SOURCE_CLASSIFICATION_MIGRATION_EXAMPLE
version: 3
approval_state: illustrative_not_approved
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
lesson: Source classification

governance:
  source_inventory_ref: APPROVED_SOURCE_AND_COPY_CATALOG
  classification_registry_ref: TRUSTED_LABEL_AND_PROVENANCE
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  recipient_registry_ref: APPROVED_TARGETS_AND_PROCESSORS
  retention_registry_ref: APPROVED_RETENTION_HOLD_DISPOSITION
  deletion_registry_ref: CURRENT_TOMBSTONES_AND_CORRECTIONS
  owner_attestation_for_high_risk: required
  independent_security_review_for_downgrade: required

source_discovery:
  include_primary_replica_backup_export_test_ai: true
  scan_nested_dynamic_unstructured_data: when_capable
  unsupported_content: UNKNOWN_AND_OWNER_REVIEW
  unreachable_connector: BLOCK_FULL_SOURCE_CERTIFICATION
  source_field_identity_mode: CANONICAL_WITH_LINEAGE
  never_default_unknown_to_public: true
  store_raw_sensitive_match_in_manifest: prohibited

eligibility:
  required_facts:
    - verified_source_identity_and_owner
    - target_recipient_and_purpose_approved
    - canonical_field_mapping_and_label_provenance
    - necessary_field_and_record_projection
    - retention_hold_tombstone_decisions
    - target_effective_access_and_region_controls
    - staging_copy_inventory_and_cleanup_plan
    - source_and_target_evidence_plan
  unknown_or_conflicted_label: REVIEW_OR_QUARANTINE
  source_restricted_target_public: BLOCK_UNLESS_APPROVED_TRANSFORMATION
  unapproved_new_purpose: BLOCK
  expired_record_without_hold: EVALUATE_DISPOSITION_NOT_COPY
  legal_hold_active: ENFORCE_SCOPED_PRESERVATION
  vendor_only_reports_accepted_deletion: PENDING_NOT_VERIFIED

controls:
  migration_identity: SCOPED_TIMEBOUND_SERVICE_ACCOUNT
  source_extraction: FIELD_AND_ROW_ALLOWLIST
  target_schema: STRICT_CONTRACT
  arbitrary_dynamic_keys: DISALLOW_WITHOUT_REVIEW
  raw_data_in_file_names_logs_metrics: prohibited
  source_to_target_label_mapping: SEMANTIC_WITH_OWNER_APPROVAL
  target_access: ENFORCE_RECORD_FIELD_ACTION_ABAC
  target_export: SEPARATE_AUTHORIZATION
  temporary_staging: RESTRICTED_WITH_APPROVED_LIFECYCLE
  rollback: REAPPLY_CURRENT_POLICY_TOMBSTONES
  source_decommission: AFTER_VERIFIED_AND_APPROVED

verification:
  metadata_label_readback: required
  data_plane_field_and_tenant_tests: required
  positive_business_correctness: required
  held_or_expired_records_check: required
  log_event_gateway_sink_canaries: when_applicable
  copy_ledger_reconciliation: required
  external_receipts: TRACK_LIMITATIONS
  independent_verifier_high_risk: required
  no_universal_erase_claim_without_scope: true

metrics:
  - classification_coverage_by_source
  - unknown_and_conflicted_fields
  - migration_eligibility_by_risk
  - target_label_fidelity
  - current_excess_fields_at_target
  - required_field_completeness
  - unapproved_recipient_flows
  - outstanding_staging_copies
  - deletion_tombstone_replay_failures
  - connector_health_and_snapshot_age

invalidation_triggers:
  - schema_version_changed
  - source_or_target_label_changed
  - new_recipient_or_region
  - purpose_or_access_policy_changed
  - retention_hold_deletion_state_changed
  - restore_or_replay
  - connector_lost_visibility
  - vendor_subprocessor_changed
  - ai_pipeline_or_test_data_copy_added
~~~

### 27.1. Policy source of truth

YAML holds illustrative rules, while rights/legal schedules require approved authoritative registries. Never assume a `Restricted` tier means the same thing across every vendor or jurisdiction.

### 27.2. Semantic mapping instead of string mapping

An unrestricted direct label-name map can drop `Restricted → Internal` simply due to naming differences; policy engines need explicit reviewed equivalence, source labels, and destination controls.

### 27.3. Raw values have no place in policies

Never embed production secrets, customer IDs, PII sample payloads, keys, or signed export URLs inside YAML files committed to repos/CI. Use synthetic tests and controlled evidence refs.

## 28. PostgreSQL: source registry, field classes, and mapping

Illustrative PostgreSQL DDL. Production requires tenant-aware FKs/RLS/ABAC, typed state constraints, auditing, proper indexes, and versioned transactions; tables alone do not replace a governance service.

~~~sql
CREATE TABLE migration_sources (
    source_ref             TEXT PRIMARY KEY,
    tenant_scope_ref       TEXT NOT NULL,
    source_type            TEXT NOT NULL,
    authoritative_role     TEXT NOT NULL,
    environment_ref        TEXT NOT NULL,
    owner_role_ref         TEXT,
    purpose_policy_ref     TEXT,
    current_schema_ref     TEXT NOT NULL,
    classification_state   TEXT NOT NULL,
    migration_eligibility  TEXT NOT NULL,
    label_policy_ref       TEXT NOT NULL,
    retention_policy_ref   TEXT,
    copy_inventory_ref     TEXT,
    source_scan_mode       TEXT NOT NULL,
    last_scan_at           TIMESTAMPTZ,
    last_owner_review_at   TIMESTAMPTZ,
    updated_at             TIMESTAMPTZ NOT NULL
);

CREATE TABLE migration_field_classifications (
    source_ref             TEXT NOT NULL,
    canonical_field_ref    TEXT NOT NULL,
    schema_version_ref     TEXT NOT NULL,
    sensitivity_label_ref  TEXT NOT NULL,
    label_state            TEXT NOT NULL,
    label_provenance_ref   TEXT,
    purpose_profile_ref    TEXT,
    owner_review_ref       TEXT,
    conflict_reason_code   TEXT,
    observed_at            TIMESTAMPTZ,
    verified_at            TIMESTAMPTZ,
    PRIMARY KEY (
      source_ref, canonical_field_ref, schema_version_ref
    ),
    FOREIGN KEY (source_ref)
      REFERENCES migration_sources(source_ref)
);

CREATE TABLE migration_target_mappings (
    mapping_ref            TEXT PRIMARY KEY,
    source_ref             TEXT NOT NULL,
    source_schema_ref      TEXT NOT NULL,
    target_ref             TEXT NOT NULL,
    target_schema_ref      TEXT NOT NULL,
    approved_recipient_ref TEXT NOT NULL,
    approved_purpose_ref   TEXT NOT NULL,
    mapping_policy_ref     TEXT NOT NULL,
    approval_decision_ref  TEXT,
    required_verified_at   TIMESTAMPTZ,
    last_verified_at       TIMESTAMPTZ,
    state                  TEXT NOT NULL,
    FOREIGN KEY (source_ref)
      REFERENCES migration_sources(source_ref)
);

CREATE TABLE migration_mapping_fields (
    mapping_ref            TEXT NOT NULL,
    canonical_field_ref    TEXT NOT NULL,
    source_path_ref        TEXT NOT NULL,
    target_path_ref        TEXT,
    transformation_code    TEXT NOT NULL,
    required_for_purpose   BOOLEAN NOT NULL,
    target_label_ref       TEXT,
    verification_state     TEXT NOT NULL,
    evidence_ref           TEXT,
    PRIMARY KEY (mapping_ref, canonical_field_ref),
    FOREIGN KEY (mapping_ref)
      REFERENCES migration_target_mappings(mapping_ref)
);
~~~

### 28.1. Tenant scope and primary keys

Foreign keys referencing only `source_ref`/`mapping_ref` do not stop a child from Tenant B attaching to a parent from Tenant A during an app bug. Production needs composite tenant keys/constraints, verified actor context, and RLS—never trust a tenant supplied in HTTP requests.

### 28.2. Classification state from a trusted evaluator

`Label_state=VERIFIED` must come from trusted owner/policy/provenance/actual source evidence rather than letting clients set `true`. The database stores outcomes and needs a separate audit trail.

### 28.3. Schema version is part of field identity

A field with the same name after a type/semantic change requires re-review; do not overwrite old label history and lose traceability into why a prior migration permitted it.

### 28.4. Metadata reviews also have a lifecycle

Catalogs, scan results, and migration manifests carry retention/hold/export/permission constraints; never keep all field names and recipient paths indefinitely.

## 29. PostgreSQL: ledger for copies and verification

Temporary copies, targets, logs, DLQs, backups, and external processors require independent states. "Source migrated" does not mean every copy shares the same disposition.

~~~sql
CREATE TABLE migration_copy_ledger (
    migration_ref         TEXT NOT NULL,
    copy_ref              TEXT NOT NULL,
    source_ref            TEXT NOT NULL,
    tenant_scope_ref      TEXT NOT NULL,
    copy_type             TEXT NOT NULL,
    copy_version_ref      TEXT,
    recipient_ref         TEXT NOT NULL,
    sensitivity_label_ref TEXT NOT NULL,
    purpose_ref           TEXT NOT NULL,
    retention_rule_ref    TEXT NOT NULL,
    hold_ref              TEXT,
    copy_state            TEXT NOT NULL,
    disposition_state     TEXT NOT NULL,
    actual_evidence_ref   TEXT,
    last_verified_at      TIMESTAMPTZ,
    PRIMARY KEY (migration_ref, copy_ref),
    FOREIGN KEY (source_ref)
      REFERENCES migration_sources(source_ref)
);

CREATE TABLE migration_verification_events (
    event_ref             TEXT PRIMARY KEY,
    migration_ref         TEXT NOT NULL,
    source_ref            TEXT NOT NULL,
    tenant_scope_ref      TEXT NOT NULL,
    target_ref            TEXT,
    verification_type     TEXT NOT NULL,
    decision_code         TEXT NOT NULL,
    verifier_role_ref     TEXT NOT NULL,
    policy_version_ref    TEXT NOT NULL,
    evidence_ref          TEXT,
    occurred_at           TIMESTAMPTZ NOT NULL
);
~~~

### 29.1. Per-copy states must be exact

`PENDING`/`FAILED`/`UNKNOWN` cannot be treated as disposed; `HELD` needs scoped hold approval/restore protection; `VERIFIED_DISPOSED` requires actual in-scope evidence. Provider HTTP 202 `Accepted` proves only that the request was received.

### 29.2. An empty ledger can be a blind spot

Zero rows in the copy ledger does not prove zero copies exist. Check expected sources, object versions, vendor limits, file syncs/caches, and source connector health.

### 29.3. Opaque `copyRef` is not harmless by default

Object paths containing customer IDs do not belong in metric labels or inbox subjects; map them to providers inside an authorized vault/copy inventory.

## 30. SQL: surfacing `Unknown`/conflicts before approval

Aggregate query scoped to the current source schema, illustrative only after the service authenticates tenant/source scope.

~~~sql
SELECT
    s.source_ref,
    s.classification_state,
    s.migration_eligibility,
    COUNT(f.canonical_field_ref) AS known_fields,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.label_state IN ('UNKNOWN','STALE','CONFLICTED')
         OR f.sensitivity_label_ref = 'UNKNOWN'
    ) AS unresolved_fields,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.label_state = 'VERIFIED'
        AND f.sensitivity_label_ref = 'RESTRICTED'
    ) AS restricted_fields,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.label_provenance_ref IS NULL
    ) AS missing_label_provenance
FROM migration_sources s
LEFT JOIN migration_field_classifications f
  ON f.source_ref = s.source_ref
 AND f.schema_version_ref = s.current_schema_ref
WHERE s.source_ref = :authorized_source_ref
  AND s.tenant_scope_ref = :authorized_tenant_scope_ref
GROUP BY
    s.source_ref,
    s.classification_state,
    s.migration_eligibility;
~~~

### 30.1. Do not resolve conflicts alphabetically

`MAX(label_name)` ignores sensitivity taxonomy, purpose, retention, and semantic equivalence. Resolve via trusted policies and owner reviews; label conflicts are first-class findings.

### 30.2. Source schema and scan health

If `f` lacks rows due to dynamic paths or a `schemaVersion` mismatch, counts appear falsely low. Report expected vs observed fields, last source scan/watermark, and `Unknown`, rather than equating 0 unresolved to 100% trusted.

### 30.3. Do not auto-approve from counts

A source showing 0 `Restricted` due to a stripped scanner permission does not prove `Public`. Migration eligibility requires owner/purpose/recipient/hold/lineage and runtime verification.

## 31. SQL: finding unverified mappings at target

A target mapping may be `APPROVED` on paper yet have unverified fields. The query below takes only an authorized migration `mappingRef` and reports per-transformation status.

~~~sql
SELECT
    m.mapping_ref,
    m.source_ref,
    m.target_ref,
    m.state,
    COUNT(f.canonical_field_ref) AS mapped_field_facts,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.required_for_purpose = TRUE
        AND f.target_path_ref IS NULL
    ) AS missing_required_target_paths,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.transformation_code = 'COPY_RAW'
        AND f.target_label_ref IS NULL
    ) AS raw_field_without_target_label,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.verification_state <> 'VERIFIED'
    ) AS unverified_fields,
    COUNT(f.canonical_field_ref) FILTER (
      WHERE f.transformation_code = 'EXCLUDE'
    ) AS excluded_source_fields
FROM migration_target_mappings m
JOIN migration_mapping_fields f
  ON f.mapping_ref = m.mapping_ref
WHERE m.mapping_ref = :authorized_mapping_ref
GROUP BY m.mapping_ref, m.source_ref, m.target_ref, m.state;
~~~

### 31.1. Excluded fields do not mean source/copies were deleted

`EXCLUDE` only omits a field from target mapping. The legacy source, snapshot staging, backups, and downstream exports may persist; maintain separate copy ledgers and retention/deletion obligations.

### 31.2. Null required target path is a defect

If a business-critical field lacks a target path in the mapping, do not inflate "minimized fields" counts as an achievement. Review functional correctness and data integrity.

### 31.3. Do not treat an SQL field label string as authoritative

A non-null `target_label_ref` does not guarantee labels are enforced at the provider/data plane; inspect actual target labels/ACLs, compiled/runtime contracts, and access checks.

### 31.4. Choice of left/right joins depends on population

An `INNER JOIN` here shows only mappings with field facts. A mapping with 0 facts must be checked separately as an inventory/schema coverage gap—never approved because of an empty query result.

## 32. SQL: example extraction scoped by field/purpose and tenant

Example PostgreSQL source with an orders read model. This is an **illustrative query shape**, carrying no real data or production-privileged executor in this lesson.

### 32.1. Anti-pattern: overbroad dump

~~~sql
-- Unsuitable for a status read model:
SELECT *
FROM legacy_orders;
~~~

This risks reading `recipientPhone`, `paymentCredentialRef`, `supportNote`, and tenants outside approved migration scope, creating raw staging copies.

### 32.2. Projection and row filtering

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.estimated_delivery_at
FROM legacy_orders AS o
WHERE o.tenant_scope_ref = :verified_tenant_scope_ref
  AND o.lifecycle_state = 'ACTIVE'
  AND o.migration_eligible = TRUE
  AND o.order_ref >= :approved_lower_bound
  AND o.order_ref < :approved_upper_bound;
~~~

### 32.3. `LIMIT` or ranges do not replace authorization

An approved row range supplied by a caller must still be validated against authenticated tenant/scope. Partition using stable opaque `recordRef`/watermarks, with safeguards against crossing into another tenant and zero raw identifiers in logs.

### 32.4. Lifecycle predicates cannot be a single boolean

`migration_eligible=TRUE` is an illustrative materialized decision. In production it must resolve from current data owner/purpose/retention/holds/deletions/corrections and revalidate near cutover. Never rely on a stale boolean to bypass a hold.

### 32.5. Retention/hold logic may not map directly into `WHERE`

If legally held records must be preserved in an authorized archive while excluded from customer serving, separate the active-serving target from the held archive target. Never delete or drop holds just because the status read model omits those rows.

### 32.6. Hashes/checksums for reconciliation

Use checksums over normalized/synthetic or scoped fields and per-tenant counts to verify integrity, noting that hashed personal identifiers remain linkable; keep raw/hashed identifiers out of low-privilege logs/metric series.

## 33. Java: policy evaluator checking sources before extraction

The Java 17+ example below is **illustrative logic**; mandatory booleans are constructed from trusted inventories, owner approvals, current policy registries, and verification services. Never allow a client to self-assert `verified=true`.

~~~java
import java.util.Objects;

enum MigrationDecisionType {
    ALLOW_SCOPED_EXTRACTION,
    HOLD_FOR_REVIEW,
    BLOCK
}

record SourceClassificationFacts(
    String sourceRef,
    String schemaVersionRef,
    boolean sourceOwnerVerified,
    boolean extractedFieldScopeClassified,
    boolean labelProvenanceCurrent,
    boolean classificationConflictsResolved,
    boolean purposeAndRecipientApproved,
    boolean fieldsAndRowsMinimized,
    boolean retentionAndHoldChecked,
    boolean deletionAndCorrectionGateReady,
    boolean sourceConnectorCoverageSufficient,
    boolean accessGrantScopedAndValid
) {}

record TargetControlFacts(
    String targetRef,
    boolean targetIdentityApproved,
    boolean targetLabelMappingVerified,
    boolean targetFieldAndTenantPolicyConfigured,
    boolean targetRegionAndRecipientApproved,
    boolean stagingLifecycleApproved,
    boolean copyLedgerInitialized
) {}

record MigrationGateDecision(
    MigrationDecisionType type,
    String reasonCode
) {
    boolean canExtract() {
        return type == MigrationDecisionType.ALLOW_SCOPED_EXTRACTION;
    }
}

public final class SourceClassificationGate {
    public MigrationGateDecision evaluateBeforeExtraction(
        SourceClassificationFacts source,
        TargetControlFacts target
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(target, "target");

        if (!source.sourceOwnerVerified()) {
            return review("OWNER_UNKNOWN");
        }
        if (!source.sourceConnectorCoverageSufficient()) {
            return review("SOURCE_OBSERVABILITY_PARTIAL");
        }
        if (!source.extractedFieldScopeClassified()) {
            return review("EXTRACTED_FIELDS_UNKNOWN");
        }
        if (!source.labelProvenanceCurrent()
            || !source.classificationConflictsResolved()) {
            return review("LABEL_CONFLICT_OR_STALE_PROVENANCE");
        }
        if (!source.purposeAndRecipientApproved()) {
            return block("PURPOSE_OR_RECIPIENT_NOT_APPROVED");
        }
        if (!source.fieldsAndRowsMinimized()) {
            return block("EXCESSIVE_EXTRACT_SCOPE");
        }
        if (!source.retentionAndHoldChecked()
            || !source.deletionAndCorrectionGateReady()) {
            return block("LIFECYCLE_GATE_NOT_VERIFIED");
        }
        if (!source.accessGrantScopedAndValid()) {
            return block("EXTRACTION_ACCESS_NOT_APPROVED");
        }
        if (!target.targetIdentityApproved()
            || !target.targetRegionAndRecipientApproved()) {
            return block("TARGET_NOT_AUTHORIZED");
        }
        if (!target.targetLabelMappingVerified()
            || !target.targetFieldAndTenantPolicyConfigured()) {
            return block("TARGET_CONTROL_NOT_READY");
        }
        if (!target.stagingLifecycleApproved()
            || !target.copyLedgerInitialized()) {
            return block("STAGING_OR_COPY_CONTROLS_MISSING");
        }
        return new MigrationGateDecision(
            MigrationDecisionType.ALLOW_SCOPED_EXTRACTION,
            "APPROVED_FOR_SPECIFIC_TARGET_AND_SCOPE"
        );
    }

    private static MigrationGateDecision review(String reason) {
        return new MigrationGateDecision(
            MigrationDecisionType.HOLD_FOR_REVIEW, reason
        );
    }

    private static MigrationGateDecision block(String reason) {
        return new MigrationGateDecision(
            MigrationDecisionType.BLOCK, reason
        );
    }
}
~~~

### 33.1. Scope of source facts matters more than booleans

`extractedFieldScopeClassified` may be `true` if dynamic fields are **definitely excluded from extraction** and remaining extracted fields are verified. It does not mean unknown fields across the whole source become `Public` or safe to copy.

### 33.2. This is not a production policy engine

The sample omits verified identities, DB transactions, key/row authorization, source-specific legal rules, snapshot consistency, generated SQL policy binding, or provider readbacks. Never pass raw booleans from an untrusted HTTP request into an evaluator.

### 33.3. A pre-extraction open gate is not final approval

Post-copy requires actual target readbacks, sample/data fidelity, ACLs, retention/holds, tombstones, copy ledgers, and an independent verifier based on risk. `canExtract` authorizes only the scoped extraction step.

### 33.4. `Unknown` may require incident review

A source scan blocked by connector 403 may conceal an active public `Restricted` exposure; `HOLD_FOR_REVIEW` must never delay incident containment according to severity.

### 33.5. SoD and approval

The ETL author should not self-attest `sourceOwnerVerified`/`recipientApproved` for High risk if policy requires an independent approver. Decision metadata records `actorRef`, `policyVersion`/`evidenceRef`, and expiry when applicable.

## 34. Spring Boot: service executing controls and audits

An illustrative service skeleton loading facts from trusted adapters and deciding before creating an extraction job. **No real SQL, IAM, or provisioning runs in this example code.**

~~~java
import org.springframework.stereotype.Service;

interface ApprovedMigrationFactProvider {
    SourceClassificationFacts loadSourceFacts(String migrationRef);
    TargetControlFacts loadTargetFacts(String migrationRef);
}

interface AuthorizedMigrationCaller {
    void requirePreparePermission(String migrationRef);
    String currentActorRef();
}

interface ControlledMigrationPlanner {
    String createScopedPlan(String migrationRef);
}

interface MigrationAuditWriter {
    void appendGateDecision(
        String migrationRef,
        String actorRef,
        String reasonCode
    );
}

record MigrationPrepareResult(
    boolean approved,
    String reasonCode,
    String preparedPlanRef
) {}

@Service
public final class SourceMigrationPreparationService {
    private final ApprovedMigrationFactProvider facts;
    private final AuthorizedMigrationCaller caller;
    private final ControlledMigrationPlanner planner;
    private final MigrationAuditWriter audit;
    private final SourceClassificationGate gate;

    public SourceMigrationPreparationService(
        ApprovedMigrationFactProvider facts,
        AuthorizedMigrationCaller caller,
        ControlledMigrationPlanner planner,
        MigrationAuditWriter audit,
        SourceClassificationGate gate
    ) {
        this.facts = facts;
        this.caller = caller;
        this.planner = planner;
        this.audit = audit;
        this.gate = gate;
    }

    public MigrationPrepareResult prepare(String migrationRef) {
        caller.requirePreparePermission(migrationRef);
        SourceClassificationFacts source =
            facts.loadSourceFacts(migrationRef);
        TargetControlFacts target =
            facts.loadTargetFacts(migrationRef);

        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(source, target);

        audit.appendGateDecision(
            migrationRef,
            caller.currentActorRef(),
            decision.reasonCode()
        );

        if (!decision.canExtract()) {
            return new MigrationPrepareResult(
                false, decision.reasonCode(), null
            );
        }

        String planRef =
            planner.createScopedPlan(migrationRef);
        return new MigrationPrepareResult(
            true, decision.reasonCode(), planRef
        );
    }
}
~~~

### 34.1. Correctness under concurrency

Policy/holds/owners/access may change between reading facts and calling `planner.createScopedPlan`. Production requires policy version pinning, locks/optimistic versions, revalidation near extract/cutover, and abort/retry semantics.

### 34.2. Audits and transaction boundaries

An audit append failure must not be swallowed; source facts/decisions/plan creation require transactions/outboxes and idempotent refs so no plan exists without an audit or triggers double-planned extraction.

### 34.3. Query builders must not blindly trust `planRef`

The extraction runner loads the approved plan server-side and verifies plan signature/version/expiry, actor, and target; never allow callers to swap SQL or target buckets via raw request parameters.

### 34.4. Credentials and logs

Caller/`currentActorRef` must not be raw access tokens. Avoid logging request bodies, SQL binds, or export filenames holding customer identities; use controlled reason codes and opaque IDs.

### 34.5. Testing source/target cross-tenant boundaries

If a user in Tenant A tries to prepare a `migrationRef` for Tenant B, `requirePreparePermission` must deny before loading raw facts—never treat request `tenantRef` as authority.

## 35. Pseudocode for incremental migration with guardrails

This algorithmic workflow teaches correct ordering; it is not a runnable script. In particular, migrating actively modified records while syncing holds/deletions demands consistent checkpoints.

~~~text
prepare(sourceRef, targetRef, purposeRef):
    assert authenticated migration actor and approved scope
    load trusted classification, owner and retention policy
    resolve field/row allowlist by purpose and actor/action
    require target recipient/region authorization
    require target ACL, labels, lifecycle and copy ledger
    capture approved source snapshot/watermark
    create idempotent migration plan and safe audit reference

for each eligible partition:
    revalidate relevant policy version and source watermark
    read only allowed fields and rows
    apply record-level hold, deletion and correction checks
    if unknown/conflict detected:
        quarantine scoped reference, not raw payload in logs
        record review finding, do not publish affected rows
        continue or abort according to approved failure policy
    normalize approved values with versioned mapping
    write to protected staging with per-copy ledger entry
    verify staging label/ACL/retention
    write to target using idempotent record/version semantics
    verify field-level target representation and tenant rights
    record counts, versions, bounded error code and evidenceRef
    advance checkpoint only after verified durable state

before cutover:
    reconcile remaining CDC events and tombstones
    require validation of required fields, labels, ACLs
    compare source and target per scoped snapshot
    check outstanding unknown/held/pending copies
    require approved cutover decision with rollback plan

after cutover:
    monitor schema/label/permission and recipient drift
    remove or restrict temporary copies per approved schedule
    verify actual disposition and archive/restore gates
    decommission source only with recovery/records approval
~~~

### 35.1. At-least-once extraction

When retrying after partial failure, idempotent keys/versions and checkpoints are mandatory. Never equate a write `ACK` with policy verification; target commits and validation outcomes must be durable.

### 35.2. Quarantine must not become an unbounded raw data store

Retaining a bad record for investigation may be necessary, yet it requires trusted access, purpose, retention/holds, risk-appropriate encrypted storage, and cleanup—never push full raw events into a public error queue.

### 35.3. Delete/correction races

A deletion request can arrive after the snapshot yet before target publication. Apply current tombstones before serving, replay post-watermark corrections, and verify transaction ordering. Never copy and expose a deleted record to clients.

### 35.4. Pause/resume and scope versions

When source labels/purposes change, a resumed job must revalidate policy/target mappings rather than blindly continuing from the old checkpoint; audit decision fields, versions, and work scope.

## 36. Evidence contracts before and after migration

Evidence is more than a "100% imported" screenshot. It must prove source/timestamp and in-scope conditions.

| Phase | Evidence | Verification outcome |
|---|---|---|
| Discovery | Source inventory, connector health | Known/unknown sources |
| Classification | Owner decisions, label provenance, `fieldRef` | Verified/proposed/conflicted |
| Purpose | Necessary fields and authorized recipients | Approved/review/blocked |
| Mapping | Source→target transforms, schemaVersions | Target contract ready |
| Staging | IAM/label/retention/copy ledger readbacks | Protected/restricted/unknown |
| Extraction | Scoped queries/plans and `snapshotRef` | Bound to approved records |
| CDC | Watermarks, replays, delete events | Consistent/lagged/unknown |
| Target | Actual labels, ACLs, field subsets, functional tests | Verified within scope |
| Hold/retention | Effective metadata/policies and restore gates | Held/approved/pending |
| Partner | Recipient approval and copy statuses | Verified/pending/unknown |
| Cleanup | Per-copy disposition evidence | Disposed/restricted/held/failed |
| Monitoring | Last success/coverage/drift alerts | Healthy/partial/unreachable |

### 36.1. Evidence authority

Owner attestations and verifications must come from trusted identities/workflows; never let ETL code auto-write `COMPLETE` immediately upon upload success. High/`Restricted` scopes may require independent reviewers.

### 36.2. Evidence freshness

Evidence tied to source schema v4 does not suffice for migration v5 introducing new dynamic fields. `PolicyVersion`, `deploymentVersion`, `sourceWatermark`, and `observedAt` must align with expected scope.

### 36.3. No raw payloads in audit logs

Recorded evidence should comprise counts, bounded codes, opaque refs, safely handled hashes, and non-sensitive schema diffs. Genuinely required content samples belong inside permissioned vaults, never Jira/Slack.

### 36.4. Limitations when third parties lack readbacks

Partners may send only statements or `Accepted` API responses; mark `RECIPIENT_REPORTED`/`PENDING` with explicit limitations rather than asserting universal erasure.

## 37. Metric contracts measuring source classification quality

A migration program must measure **coverage and accuracy**, not merely MB/s or records copied.

| Metric | Population/definition | Does not self-prove |
|---|---|---|
| Inventoried source coverage | Registered known / expected in-scope sources | Every source fully scanned |
| Source classification coverage | Verified scoped source/field IDs / eligible IDs | Target enforcement accurate |
| Unknown/partial fields | Unresolved `fieldRefs` per source/version | Risk level necessarily low |
| Conflicted/stale labels | Field labels conflicted/stale | Conflicts resolved |
| Owner coverage | Sources with accepted owner / eligible | Owner authorized for every field |
| Migration eligibility | Approved/review/blocked by target/purpose | Runtime job adheres |
| Field minimization count | Baseline fields verified omitted at target | Source/copies deleted |
| Required field completeness | Required current fields / required approved | Business correctness in all cases |
| Label fidelity | Verified target mappings matching approved semantics / eligible | Target ACL grants accurate |
| Sensitive excess fields | Target fields outside recipient purpose allowlist | Historical copies unexposed |
| Tenant access negative tests | Correct denials in tested paths / applicable tests | Every path covered |
| CDC sync lag | Source→target watermark lag under defined semantics | No stale classification |
| Tombstone apply failures | Delete/correction events not reflected by target | Overall restore safety |
| Copy cleanup completion | Known due copies with valid disposition / eligible | Zero unknown copies |
| Missing hold mapping | Held records lacking target constraints | All holds identified |
| Source scan health | Expected connector capabilities healthy | Content detector perfect |
| Staging age | Temporary copies overdue per their policy | Immutable archives deleted |
| Approved recipient coverage | Flows with approved processor/purpose / eligible | Vendor deleted past exports |
| Post-cutover regression | Field/ACL/retention drift since verification | No future incidents |

### 37.1. Never drop `Unknown` from the denominator

If `planned sources = 10` while the scanner sees 8, reporting `8/8 = 100%` classification coverage distorts the population. Report 8 sources verified, 2 unknown, 80% coverage across planned scope; report classification field coverage across observed scope separately.

### 37.2. Label fidelity ratio

Given set \(M\) of target mappings to verify and subset \(V\subseteq M\) of actual target labels/semantics verified:

\[
F_{\mathrm{label}}=\frac{|V|}{|M|},\quad |M|>0.
\]

If \(|M|=0\), report N/A. Label fidelity goes beyond identical string names: semantic equivalence, effective enforcement, and applicable purpose constraints must be verified.

### 37.3. Field minimization has its own unit

If source has 15 fields, target has 4, and 11 exclusions are approved, the count is 11 **at that exact target boundary/schema version** once actual absence is verified. It does not prove source fields were physically erased or that warehouses/backups match.

### 37.4. Risk-weighted reporting

One excess `Restricted` field can outweigh 100 omitted `Public` fields. Report unknown/high-risk/active-leak counts and reviewed source limits rather than turning a weighted score into loss probability.

## 38. Prometheus/PromQL: tracking coverage and drift

Exporters should emit **gauges aggregated by bounded dimensions** such as `environment`, `source_type`, `classification_state`, `risk_tier`, and `verification_state`. Never use customer IDs, PII-bearing field paths, `migrationRef`, `ticketRef`, or raw URLs as labels.

~~~text
migration_expected_sources{environment="production",source_type="database"} 10
migration_verified_sources{environment="production",source_type="database"} 8
migration_unobservable_sources{environment="production",source_type="database"} 2
migration_eligible_target_fields{environment="production",boundary_type="status_read_model"} 4
migration_verified_target_field_mappings{environment="production",boundary_type="status_read_model"} 4
migration_target_excess_sensitive_fields{environment="production",risk_tier="restricted"} 0
migration_copy_pending{environment="production",copy_type="staging"} 2
migration_copy_unknown{environment="production",copy_type="external_vendor"} 1
migration_source_snapshot_timestamp_seconds{environment="production",source_type="database"} 1796040000
~~~

### 38.1. Source coverage ratio

~~~promql
sum by (environment, source_type) (
  migration_verified_sources
)
/
sum by (environment, source_type) (
  migration_expected_sources
)
~~~

Compare ratios only across the same snapshot/population, displaying N/A if the denominator is 0. Record source inventory/connector versions and planned known limits.

### 38.2. Verified field mapping ratio

~~~promql
sum by (environment, boundary_type) (
  migration_verified_target_field_mappings
)
/
sum by (environment, boundary_type) (
  migration_eligible_target_fields
)
~~~

A mapping eligible in the registry yet unverified at runtime stays in the denominator and out of the numerator.

### 38.3. Stale source snapshots

~~~promql
time()
-
migration_source_snapshot_timestamp_seconds{
  environment="production",
  source_type="database"
}
~~~

Thresholds depend on approved freshness objectives and source change rates; there is no universal statutory cutoff for every migration.

### 38.4. Do not apply `rate()` to gauges like counters

Verified source/field mapping counts can drop when scope changes, connectors fail, or classifications invalidate. To measure "migrations completed per hour", use dedicated idempotent event counters rather than `rate(gauge)`.

### 38.5. Zero is not safe when the exporter is dead

If the source telemetry stream stops, zero high-risk findings can be a false green. Dashboards need `sourceHealth`, last scrape timestamps, expected populations, and an explicit `UNKNOWN` section.

## 39. Alerts and escalation during migration

| Alert | Trigger per approved policy | Response |
|---|---|---|
| `RESTRICTED_TO_PUBLIC_TARGET` | Raw `Restricted` field hits low-control destination | Block, security escalation |
| `UNAPPROVED_TARGET_RECIPIENT` | Target region/vendor unapproved | Stop egress, owner review |
| `SOURCE_LABEL_CONFLICT` | Source/target metadata disagreement | Quarantine exact scope |
| `UNKNOWN_EXTRACTED_FIELD` | Dynamic field outside allowlist | Fail contract, classify |
| `MISSING_OWNER` | Source lacks accountable owner | Governance escalation |
| `CONNECTOR_UNREACHABLE` | 403, 429, partial scan | Coverage unknown, repair |
| `POLICY_VERSION_CHANGED` | Approved purpose/retention modified | Revalidate migration plan |
| `CDC_DELETE_LAG` | Tombstones lag behind serving | Block publish/reconcile |
| `SOURCE_TO_TARGET_ACL_DRIFT` | Effective policy mismatch | Restrict target, incident if active |
| `RAW_LOG_CAPTURE` | Sensitive canary in migration logs | Stop capture and review copies |
| `STAGING_COPY_OVERDUE` | Temporary copy past approved lifecycle | Investigate holds, dispose |
| `PROVIDER_COPY_UNKNOWN` | External export acknowledgment only | Sponsor follow-up |
| `RESTORE_RESURRECTION` | Deleted record re-served post-restore | Block serving, incident response |
| `MISSING_LABEL_EVIDENCE` | `VERIFIED` lacks provenance | Re-review, prevent cutover |
| `REQUIRED_FIELD_MISSING` | Business correctness failure | Halt cutover/recovery |
| `DUPLICATE_CDC_APPLY` | Version inconsistency, replays | Replay safely and verify |
| `UNEXPECTED_SCHEMA_CHANGE` | New field appears mid-job | Rebase/deny unknown paths |

### 39.1. Incidents do not wait for batch completion

A staging bucket holding `Restricted` data exposed publicly enters incident containment per policy immediately—never wait for an ETL report or weekly governance meeting.

### 39.2. Metadata-only alerts

Use `sourceRef`/`boundaryType`/category/severity/`ownerRole` and controlled `evidenceRef`; never dump raw phones, secrets, full URLs containing subject IDs, or full failed record payloads into chat/email.

### 39.3. Do not fix alerts by turning off scanners

A noisy detector with false positives needs QA/calibration, and suppressions require scope, reasons, and expiry. Never turn off DLP across the board just to make a migration report green.

### 39.4. Source health is first-class

A source connector silently stopping mid-migration is more dangerous than a dashboard showing 0 new findings. Alert on silence, partial pagination, unmatched schema versions, and field lineage gaps.

## 40. JUnit: gate logic permitting only verified scope

Illustrative JUnit Jupiter tests using Java records and the gate in Section 33. All IDs are synthetic. No SQL execution, production calls, or destructive cleanup occurs.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class SourceClassificationGateTest {
    private final SourceClassificationGate gate =
        new SourceClassificationGate();

    private SourceClassificationFacts source(
        boolean coverage,
        boolean extractedClassified,
        boolean purposeApproved
    ) {
        return new SourceClassificationFacts(
            "source-synthetic",
            "schema-synthetic-v3",
            true,                  // owner
            extractedClassified,   // scope fields classified
            true,                  // provenance
            true,                  // conflicts resolved
            purposeApproved,       // purpose/recipient
            true,                  // minimized
            true,                  // retention/hold
            true,                  // tombstones/corrections
            coverage,              // connector coverage
            true                   // scoped grant
        );
    }

    private TargetControlFacts target() {
        return new TargetControlFacts(
            "target-synthetic",
            true, // approved
            true, // target labels
            true, // field/tenant enforcement configured
            true, // recipient/region
            true, // staging lifecycle
            true  // copy ledger
        );
    }

    @Test
    void unknownExtractedFieldsNeedReview() {
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(true, false, true),
                target()
            );
        assertEquals(
            MigrationDecisionType.HOLD_FOR_REVIEW,
            decision.type()
        );
        assertEquals(
            "EXTRACTED_FIELDS_UNKNOWN",
            decision.reasonCode()
        );
    }

    @Test
    void connectorOutageDoesNotMakeSourcePublic() {
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(false, true, true),
                target()
            );
        assertFalse(decision.canExtract());
        assertEquals(
            "SOURCE_OBSERVABILITY_PARTIAL",
            decision.reasonCode()
        );
    }

    @Test
    void unapprovedPurposeIsBlocked() {
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(true, true, false),
                target()
            );
        assertEquals(
            MigrationDecisionType.BLOCK,
            decision.type()
        );
    }

    @Test
    void onlyVerifiedScopeMayStartExtraction() {
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(true, true, true),
                target()
            );
        assertTrue(decision.canExtract());
        assertEquals(
            "APPROVED_FOR_SPECIFIC_TARGET_AND_SCOPE",
            decision.reasonCode()
        );
    }

    @Test
    void missingTargetControlsBlockExtraction() {
        TargetControlFacts unsafeTarget =
            new TargetControlFacts(
                "target-synthetic", true, false,
                true, true, true, true
            );
        MigrationGateDecision decision =
            gate.evaluateBeforeExtraction(
                source(true, true, true),
                unsafeTarget
            );
        assertFalse(decision.canExtract());
        assertEquals(
            "TARGET_CONTROL_NOT_READY",
            decision.reasonCode()
        );
    }
}
~~~

### 40.1. Unit tests do not prove real data safety

Only 10 booleans are hand-set; the test verifies the decision tree. Production demands trusted adapters, scenario tests with actual runtime schema/control readbacks, version pinning, label ownership, ACLs, retention, and independent review.

### 40.2. Spring wiring

`SourceClassificationGate` is a plain Java class. If injected into the Spring service in Section 34, the app must declare an appropriate `@Bean` or `@Component`; snippets do not form a self-running Spring Boot application.

### 40.3. Negative tests matter more than "all true"

A `Public` source moving to a `Confidential` target may be approved with proper purpose/controls, whereas `Restricted` data landing on a `Public` target must fail. Expand tests for target labeling, dynamic paths, unapproved recipients, stale owners, hold races, and failed audit writers.

### 40.4. Do not copy production data into unit tests

Tests use synthetic `recordRefs` and fake data; never place raw customer records into CI artifacts to prove classification.

## 41. Integration testing: data, security, and lifecycle

### 41.1. Contract/schema tests

- Source schema diff detects new fields and invalidates classification.
- Renamed fields map canonically without fake removal counts.
- Strict target contracts reject unknown JSON keys/dynamic fields.
- Required fields retain presence and transformed type/value fidelity.
- Source/target label semantic equivalence carries approved metadata.
- Untrusted/Unknown content is quarantined/routed for owner review.
- Event keys/headers/DLQ payloads follow dedicated rules.

### 41.2. Authorization tests

- Cross-tenant source extraction is denied.
- Role `VIEW_MASKED` cannot execute `EXPORT_RAW`.
- Import principal writes strictly to the target dataset, never arbitrary buckets.
- Signed link revocation/expiry and object versions are scoped.
- New provider/OAuth scopes trigger recipient approval.
- Effective target permissions work even when source IAM differs.
- Break-glass access enforces auditing/expiry and owner review.

### 41.3. Lifecycle tests

- Expired records cannot silently resurrect at target.
- Held records cannot be purged against active holds.
- Source retention anchors survive despite fresh target `importedAt`.
- Kafka CDC delete tombstones apply before serving.
- Isolated backup restores reapply deletions/corrections.
- Temporary staging/object versions enforce approved cleanup.
- Vendor `Accepted` statuses are never marked verified disposal.
- CI/test fixtures are synthetic; zero raw logs/screenshots.

### 41.4. Resilience and failures

- Connector 403/timeout/partial scans yield `Unknown`, never `Public`.
- Multi-node migration retries stay idempotent without duplicate fields/copies.
- Wrong label mappings abort affected publishing.
- Staging write success followed by target write failure recovers without raw leaks.
- Audit outbox failures prevent false confirmed states.
- Mid-flight policy changes trigger revalidation.
- Dual-write drift is detected prior to cutover.
- Rollbacks never restore stale public permissions.
- Insufficient evidence blocks verified cutover.

## 42. Test matrix for Source classification migration

| Test case | Expected outcome |
|---|---|
| Source schema registered with empty owner | `OWNER_UNKNOWN`, review |
| Source holds mixed Public/Restricted fields | Field-level review and target projection |
| Source sits inside private subnet | Not auto-labeled Internal/Public |
| Unknown source file format | `UNKNOWN_UNSCANNABLE`, conservative controls |
| Scanner 403 | No verified classification |
| Incomplete scanner pagination | `PARTIAL`, not complete |
| Unregistered dynamic JSON key | Fail/allowlist/quarantine |
| Source field renamed | Canonical lineage preserved |
| New ML-proposed label | Not auto-verified when owner required |
| Regex no-match on encrypted PDF | Not auto-labeled Public |
| Source Verified yet scanned before schema change | `STALE`, triggers re-review |
| `Restricted → Internal` without approver | Block/approval gap |
| Target taxonomy differs from source | Semantic mapping required |
| Raw `Restricted` field sent to public target | Reject/incident assessment |
| `Internal` source, unapproved vendor target purpose | Reject even with low sensitivity |
| Unapproved new SaaS subprocessor | Recipient review |
| Target copy holds label yet lacks ACL | Effective authorization test fails |
| Source role `READ_MASKED`, extraction wants `EXPORT_RAW` | Denied |
| Tenant A app user extracts Tenant B | Denied |
| Signed URL reused past expiry | Access control fails |
| Client-supplied `classification=PUBLIC` | Ignored/rejected |
| SQL `SELECT *` during minimal status migration | Excessive extraction gate fires |
| Status DTO omits phone while SQL still reads phone | Separate DB-read finding |
| Masked phone transferred via target as raw | Transformation policy fails |
| Phone renamed `mobileNumber` | Not counted as semantic removal |
| `CONCAT(name, phone)` | Still holds sensitive concepts |
| Hashed email labeled anonymous | Reidentification review |
| Tokenized contact with open lookup table | Access/linkability finding |
| Empty/null field counted as removed | Metric semantics fail |
| Required `deliveryStatus` accidentally omitted | Functional completeness fails |
| Money converted decimal → double | Integrity validation fails |
| Timestamp converted with wrong timezone | Retention/business test fails |
| Public staging bucket | Containment/incident path |
| Staging TTL configured while old versions persist | Copy disposition unresolved |
| Staging job logs raw rejected record | Logging/remediation finding |
| Kafka message key holds phone | Sensitive envelope classification |
| CDC before-image carries raw credential | Producer/recipient review |
| CDC delete event arrives post-snapshot | Tombstone gate blocks resurrection |
| One side of dual-write fails | Drift detected; safe recovery |
| CDC event replayed twice | Idempotent outcome |
| Out-of-order updates overwrite correction | Version/authority guard fails |
| Stale classification event overwrites new label | Policy precedence blocks |
| Source held record moves then target TTL purges | Hold enforcement fails |
| Expired records imported with fresh TTL | Retention anchor failure |
| Backup restore reintroduces deleted record | Restore gate blocks |
| Backup destroyed while hold active | Availability/compliance failure |
| Partner HTTP 202 `Accepted` | Pending, not verified disposed |
| Vendor reply missing | Unknown, internal sponsor action |
| External export file on laptop | Copy ledger/incident assessment |
| AI RAG index loses source ACLs | Target retrieval access test fails |
| Training dataset purpose change | Owner/recipient review |
| CI staging fixture uses production PII | Test-data protection fails |
| Object tags preserved yet policy unenforced | Readback/access test fails |
| Same target field count yet altered semantics | Lineage/quality failure |
| Source count matches target yet rows mismatched | Identity/integrity mismatch |
| Zero classifier alerts due to connector outage | Source health alert, not safe |
| Rollback serves old raw endpoint | Cutover/rollback policy fails |
| Source decommission while unapproved backups remain | Lifecycle blocked/review |
| Metric labels contain `customerRef` | Metadata/privacy violation |
| Manifest ref leaks raw customer email | Minimize identifiers |
| Approval evidence uses long-lived signed bearer URL | Evidence access violation |
| Verifier equals executor at high risk when SoD required | Gate rejects |
| All migration copies unknown | No universal deletion claim |
| Target policy changes post-verification | Reverify/invalidate proof |
| New third-party consumer added | Purpose/recipient review |
| Zero source rows yet hidden archival object exists | Source inventory gap |
| Held record ineligible for serving | Hold-specific target scope |
| Negative auth test passes yet legitimate query fails | Positive functionality regression |
| Sensitive field hidden only in UI | Backend output unminimized |
| Incident inside migration window | Containment separate from batch |
| One excess `Restricted` field after 95% reduction | Risk priority independent of ratio |
| Whole source field-map hits 0 rows on schema mismatch | Unknown/gap, not 100% valid |
| Two migration runners race on checkpoint | Idempotent locking and audit |
| Error queue rejected payload leaks secrets | Safe reason/`opaqueRef` only |
| Temporary copy cleanup job returns 202 | Verify actual provider state/versions |

### 42.1. Execute tests inside approved environments

Use fake phones, fake credentials, synthetic tenants, and isolated stores. Never push real customer data/production tokens into CI or partner sandboxes merely to generate failure samples.

### 42.2. Negative and positive tests complement each other

Do not verify only that unauthorized users get 403; verify legitimate courier/payment/order-status flows continue working accurately. If a migration's "deny all" breaks business availability, the design fails acceptance.

### 42.3. Case coverage must be versioned

Passing tests for v2 does not certify an active v1 endpoint or guarantee new error responses are safe. Record source/target schema versions, actor/action/tenant profiles, environments, and current `policyRef`.

## 43. Case study: legacy Orders DB to new status read model

### 43.1. Synthetic source data

PostgreSQL source `legacy_orders` contains **14 canonical field identities**:

| Field | Used in customer status read model? | Example classification | Action |
|---|---|---|---|
| `order_ref` | Yes | Internal/Linkable | `COPY` |
| `delivery_status` | Yes | Internal | `COPY` |
| `estimated_delivery_at` | Yes | Internal | `COPY` |
| `last_updated_at` | Yes | Internal | `COPY` |
| `recipient_name` | No | Confidential | `EXCLUDE` |
| `recipient_phone` | No | Confidential | `EXCLUDE` |
| `shipping_address` | No | Confidential | `EXCLUDE` |
| `customer_email` | No | Confidential | `EXCLUDE` |
| `payment_credential_ref` | No | Restricted | `EXCLUDE` |
| `support_note` | No | Unknown/unstructured | `EXCLUDE` |
| `internal_risk_score` | No | Derived/Restricted | `EXCLUDE` |
| `notification_preferences` | No | Confidential | `EXCLUDE` |
| `raw_partner_metadata` | No | Unknown/dynamic | `EXCLUDE` |
| `internal_agent_notes` | No | Confidential/free text | `EXCLUDE` |

The data owner approves `purpose=VIEW_DELIVERY_STATUS`, and the target consumer may read status records strictly for authorized tenants/customers. The source still powers courier/payment workflows, so fields are not globally deleted at the source.

### 43.2. Source classification review

Initially the catalog labeled the whole DB `Internal`, yet content/schema review surfaced `Restricted` `payment_credential_ref` and dynamic `raw_partner_metadata` lacking classification. Decision:

1. Preserve a `Restricted` floor on extractions capable of touching raw payment fields.
2. Exclude all 10 unneeded fields via the approved DB query, **including the `Unknown` dynamic field**.
3. Move only the 4 allowlisted source fields, verifying field identities/tenancy/purpose.
4. Preserve the source's own retention/holds/access rather than turning the whole DB `Public`.
5. Target adds one derived `deliveryWindow` field covered by approved transformation/business-accuracy tests.
6. Staging/copy ledgers retain only the 4 projected fields + derived data per target policy.

### 43.3. Figures and math

- Baseline source schema fields: **14**.
- Old fields retained in target: **4**.
- Old fields **verified excluded from target boundary**: **10**.
- Approved new derived field `deliveryWindow`: **1**.
- Total current target schema fields: **5**.
- Net decrease in field count: **14 − 5 = 9**.
- Verified baseline field reduction: **10/14 ≈ 71.43%** once actual target field absence is confirmed.
- Necessary current field completeness: **5/5** per the approved target contract.
- `Unknown` labels at source: **2 candidate fields**, though they **never enter allowed extraction**, verified with runtime enforcement and evidence; overall source classification coverage cannot be stated as 100%.

The difference between **10 fields removed** and **9 net fields decreased** comes from one newly approved derived field. This shows why minimized counts cannot simply subtract current total from baseline total.

### 43.4. Valid target output format

~~~json
{
  "orderRef": "ORDER_FAKE_123456",
  "deliveryStatus": "IN_TRANSIT",
  "estimatedDeliveryAt": "2026-11-30T12:00:00Z",
  "lastUpdatedAt": "2026-11-30T10:00:00Z",
  "deliveryWindow": "AFTERNOON"
}
~~~

### 43.5. Issues not resolved automatically

| Boundary/copy | Outcome | State |
|---|---|---|
| Target status API | 5 approved fields, runtime tests pass | `VERIFIED_IN_SCOPE` |
| Source `legacy_orders` | 14 fields retained for legitimate purposes | `RETAINED_APPROVED_BY_SOURCE_POLICY` |
| Historical Kafka v1 events | Raw phone in old payloads | `PENDING_RETENTION_REVIEW` |
| API gateway/APM | Old query values possibly stored | `PARTIAL_UNKNOWN` |
| Redis cache | v1 responses still within TTL | `PENDING_INVALIDATION` |
| BI warehouse | Raw recipient table still accessible | `SEPARATE_PURPOSE_REVIEW` |
| Partner CSV | Vendor downloaded file | `EXTERNAL_COPY_UNKNOWN` |
| Backup snapshots | Immutable per approved schedule | `HELD_OR_RETAINED_APPROVED` |
| RAG support index | Support notes may be indexed | `LINEAGE_ACL_REVIEW` |
| CI fixtures | Synthetic outputs only | `VERIFIED_IN_TEST_SCOPE` |

### 43.6. Cutover decision

The team opens the target status endpoint only after source extraction, target labels, role/tenant tests, required-field correctness, tombstone/replay gates, and data-plane readbacks meet approved acceptance criteria. Meanwhile, old copies/partners/backups keep dedicated owners and obligations; never claim all raw data is erased.

### 43.7. Accurate result reporting

"Within the customer status read model scope, 10/14 source fields were verified excluded and 5/5 required target fields function properly. Historical sources/copies including Kafka v1, Redis, partner CSVs, RAG, and immutable backups **remain separately tracked**; two source `Unknown` fields were blocked from extraction yet await source-level classification." This bounds the claim accurately rather than saying "all source PII eliminated".

## 44. Runbook: detecting wrong source classification mid-migration

1. **Preserve safe evidence:** `migrationRef`, `sourceRef`, `fieldRef`/`schemaRef`, detector category, source watermark, risk tier, and affected target/`copyRefs`. Never paste raw PII/secrets into tickets.
2. **Pause or isolate the exact scope:** pause affected batches/streams/partitions, restrict staging and target serving; activate incident response for active public `Restricted` leaks.
3. **Establish authority/owners:** trusted data owner, app/platform/security reviewers, records/legal if holds/retention apply.
4. **Check classifier/connector health:** scan coverage, 403/429s, sampling, encrypted/unstructured limits, schema/version mismatches.
5. **Reconstruct field lineage:** source field semantics, aliases/transforms, nested keys, target recipients, retained copies, policy versions.
6. **Verify purpose/necessity:** whether the field belongs in the target, tenant record scopes, and applicable obligations.
7. **Assess affected records/copies:** staging versions, old events/DLQs, warehouses, logs/APM, SaaS recipients, and backups/restores.
8. **Select proper remediation:** fix labels, tighten projections, strengthen ABAC/masking, revoke links, quarantine rows, and follow up per authority.
9. **Do not delete against retention/holds:** verify current `holdRef`, recovery plans, and affected copy dispositions before destructive actions.
10. **Fix root cause:** source classification policies/owner attestations, schema mappings, adapters, CI contracts, recipient controls, and monitoring.
11. **Revalidate tests and data plane:** positive business flows, negative unauthorized field/tenant accesses, actual target label/retention readbacks, source/tombstone consistency.
12. **Reopen the migration gate:** execute against current policies/manifests/versions and approved scope rather than blindly resuming the old plan.
13. **Execute cleanup/restriction on old copies:** record `Verified`/`Pending`/`Held`/`Failed`/`Unknown` per-copy outcomes.
14. **Report clear boundaries:** active exposure contained vs root cause fixed vs historical data affected—never claim universal erasure while unknown partner copies persist.
15. **Add recurrence checks:** alert on new schemas, label downgrades, rollbacks, recipient shifts, delayed CDC, and restores.

### 44.1. Priority differs from batch efficiency

A high-risk leaked source credential does not wait for 1 million rows to finish just to finish a batch. Data safety and incident protocols take precedence per severity rules.

### 44.2. Do not "wipe logs to clean them"

When forensics evidence is needed, indiscriminate log deletion ruins audits while leaving real copies untouched. Use containment, evidence vaults, and retention/hold governance; sensitive log data still requires minimization.

### 44.3. A quick patch is not Verified

Fixing ETL config or merging a PR is only progress. Rerun synthetic tests, read back target ACLs/labels, and verify zero raw leaked fields/copies before re-enabling serving.

## 45. Common anti-patterns

| Anti-pattern | Consequence | Prevention |
|---|---|---|
| Private VPC = `Internal` label | Wrong sensitivity | Data/content/owner classification |
| Single database-wide label | Drops field-level sensitivity | Field-level sources and lineage |
| Regex no-match = `Public` | False negatives | `Unknown`, review, detector QA |
| Low ML confidence = `Low` risk | Under-triages high-impact exposure | Risk floors and manual review |
| Unknown owner yet auto-approved | Governance bypass | Ownership escalation |
| Copy all source to staging then trim | Extra sensitive copy | Early projection and bounded staging |
| SQL `SELECT *` | Reads unneeded PII | Field/row allowlist |
| Move data for future usefulness | Purpose drift | Approved necessity and recipients |
| Migrate raw data to test by default | CI/laptop exposure | Synthetic-first |
| Mapper converts `Restricted → Internal` | Data downgrade | Semantic policy mapping |
| Rename phone counted as removed | False minimization | Canonical identity |
| Hashed email = anonymous | Linkability persists | Reidentification review |
| UI masking yet raw JSON | Client exposed | Server-side representation |
| Source tag present = target protected | Runtime ACL absent | Actual readbacks |
| Checking row counts only | Wrong rights, labels, data | Policy fidelity + integrity |
| Event body minimal, key holds phone | Sensitive leak | Full envelope coverage |
| Old CDC event resurrects deleted row | Rights violation | Tombstone/replay gate |
| Retention resets at `importedAt` | Over-retention | Preserve approved anchor |
| Legal hold dropped at target | Premature purge | Hold-aware controls |
| Backup key wiped to pass cleanup | Availability/hold harm | Scoped retention/recovery |
| Provider 202 = disposed | False completion | Pending until evidence |
| Revoked signed URL = downloaded copy erased | External copies persist | Recipient ledger |
| Migration log captures rejected raw row | Secondary breach | Opaque refs/bounded codes |
| Staging TTL means all versions gone | Invisible noncurrent versions | Provider-aware readbacks |
| Unknown connector omitted from denominator | False 100% coverage | Explicit `Unknown` scope |
| Merging fields into free text lowers score | Sensitive content stays | Semantic lineage |
| Source/target consent conflict ignored | Unauthorized processing | Purpose/consent governance |
| Target keeps permanent admin service account | Excess privilege | Scoped/timebound identities |
| Rollback restores old public endpoint | Regression | Policy-aware rollback |
| Source decommissioned before DR verified | Unrecoverable loss | Independent cutover gates |
| Compliance report cites job `SUCCESS` only | Missing real evidence | Data-plane verification |
| Raw field IDs as Prometheus labels | Metadata leak/cardinality | Aggregate bounded labels |
| Conflicts resolved by max string | Broken taxonomy meaning | Trusted owner decisions |
| Self-approved High-risk migration | Weak SoD | Independent approval |
| Debug export emailed to vendor | Unmanaged third-party copy | Approved channels and cleanup |

## 46. Scenario exercises

### A. Internal database holds raw credentials

**Question:** Can it be copied to a Public data lake because both share the internal network?

**Hint:** No. Storage location does not determine sensitivity; field classification, recipients/purpose/controls, and access approval must be explicit.

### B. Scanner hits no-match on encrypted ZIP

**Question:** Can it be labeled `Public` to speed up migration?

**Hint:** No. Coverage is `Unknown`, requiring owner review and restricted/quarantine handling per risk.

### C. Source has 14 fields, target has 5 with one newly approved field

**Question:** How many baseline fields are verified removed if 10 baseline fields were excluded with evidence?

**Hint:** 10 removed, net decrease 9, baseline reduction = 10/14 ≈ 71.43%, current necessary completeness = 5/5.

### D. A `Restricted` field gets renamed

**Question:** Does that count as removing one field?

**Hint:** No, while semantics/raw exposure remain. Maintain canonical lineage and source-to-target mappings.

### E. Source had a row deleted yet an old snapshot still holds it

**Question:** How do we prevent resurrection?

**Hint:** Apply current tombstones/deletion/correction registries during cutover/restore/replay and verify prior to serving.

### F. Partner reports deletion request accepted

**Question:** What is the copy disposition?

**Hint:** Pending/recipient-reported, not yet verified disposed; document evidence limitations and sponsor actions.

### G. Target sets 365-day TTL from `importedAt`

**Question:** Is this valid when source retention measured from `eventAt` is already 2 years old?

**Hint:** Not automatically. Preserve approved retention anchors and policies, review holds, and prevent unintended extension.

### H. SDK silently adds debug body logs

**Question:** Target schema is still minimal, why did a finding fire?

**Hint:** Logging/APM is a separate recipient/copy. Fix capture at the source and handle old logs per lifecycle.

### I. Target label is right, access policy allows every tenant

**Question:** Is the migration verified?

**Hint:** No. Effective access must enforce actor/tenant/field/action; run negative cross-tenant tests.

### J. Canary passes while v1 endpoint stays live

**Question:** Can we claim all API outputs are minimized?

**Hint:** No. Declare tested scope/versions and review old routes/caches/CDNs plus consumer migration.

### K. Data subject correction arrives mid-batch

**Question:** Is last-write-wins by target ingestion time sufficient?

**Hint:** Not by default; use source authority/version ordering/correction events and cutover revalidation.

### L. Developer wants to copy the whole DB locally for fidelity

**Question:** What are the alternatives?

**Hint:** Synthetic datasets, or a tightly bounded approved subset if genuinely necessary under privacy/owner approval, access, retention, and copy tracking.

### M. Source `Unknown` field excluded from status read model

**Question:** Can we report the whole source as classified?

**Hint:** No. The scoped status target extraction may pass if exclusion is verified, while source coverage remains `Unknown`.

### N. Backup is under legal hold

**Question:** Should we delete the backup since migration finished?

**Hint:** No. Maintain held/retained status, approved restore gates, and release-trigger disposition.

### O. Policy version changes post-verification

**Question:** Is old evidence still sufficient?

**Hint:** Potentially stale; diff affected fields/sources, re-evaluate, and execute fresh readbacks.

### P. Risk-tier metrics show 0 `Restricted` due to 403 connector errors

**Question:** Can we report safe?

**Hint:** No. Surface `Unknown`/source-health alerts—no false greens.

## 47. Rollout roadmap for source classification in migration

### 47.1. Phase 0 — Untrusted sources

The team holds only lists of DBs and CSVs lacking owners/labels/purposes. Start with authoritative inventories, data contracts, recipient/retention registers, ownership assignments, and permission-safe discovery. Never move raw data hoping to classify later.

### 47.2. Phase 1 — Classification and minimization plan

Establish source- and field-level facts, label provenance, approved purpose/recipient profiles, schema mappings, and exclusions. Explicitly isolate `Unknown`; validate strict target contracts using synthetic fixtures.

### 47.3. Phase 2 — Controlled extraction and staging

Deploy least-privilege/timebound service accounts, query projections, appropriate encrypted transport, bounded staging, safe logs/error handling, copy inventories, and idempotent batch state.

### 47.4. Phase 3 — Policy fidelity validation

Execute target label/ACL/retention/hold readbacks, event version/CDC tombstone checks, required-field completeness checks, negative cross-tenant tests, and approved cutover checklists. Keep source correctness distinct from target safety.

### 47.5. Phase 4 — Continuous post-cutover governance

Monitor schema drift, new recipients, source scan health, delayed CDC, copy cleanup, restores, vendor attestations, and hold expirations. Reopen findings upon control regression.

### 47.6. Prioritizing by exposure

Start with high-impact source/recipient pairs, public exports, raw logs, `Restricted` records, external processors, and active deletion duties; expand to stable low-risk assets without removing `Unknown` from the portfolio.

## 48. Preflight and cutover checklist for migration

### 48.1. Inventory and classification

- [ ] Sources/copies/recipients inventoried with stable identities.
- [ ] Technical source categories and authoritative roles not confused with sensitivity.
- [ ] Source owner/steward/security/records roles defined.
- [ ] Field/record/document/event classes hold provenance and `policyVersion`.
- [ ] Source scan coverage/health/last watermark recorded.
- [ ] `Unknown`/unscannable/dynamic paths never auto-labeled `Public`.
- [ ] Conflicting labels, stale classifications, and downgrades undergo review/approval.
- [ ] C/I/A, legal/contract duties, and residency assessed independently.

### 48.2. Purpose, mapping, and scope

- [ ] Business purposes, actors/actions, and recipients/regions approved.
- [ ] Extraction selects strictly necessary fields/rows/tenant scope.
- [ ] Canonical field identities preserved across aliases/transformations.
- [ ] Strict target schemas reject arbitrary fields.
- [ ] Derived/hashed/tokenized outputs reviewed for linkability.
- [ ] Label semantics preserved without blind string downgrades.
- [ ] Required fields and functional business acceptance checked.
- [ ] Effective target ABAC/masking/export permissions tested positively and negatively.

### 48.3. Lifecycle and copies

- [ ] Retention anchors not arbitrarily reset to `importedAt`.
- [ ] Legal holds scoped and enforced at target.
- [ ] Deletion/correction tombstones applied prior to serving.
- [ ] CDC/DLQ/replay/backfill versions accounted for in plan.
- [ ] Staging/temporary objects/error quarantine tracked in copy ledger.
- [ ] Source/target backup/restore gates align with recovery and retention.
- [ ] Vendor copies/processor duties have an assigned sponsor.
- [ ] Dispositions distinguish `Verified`/`Pending`/`Failed`/`Held`/`Unknown` accurately.
- [ ] Cleanup never breaks held backups or legitimate DR.
- [ ] Source decommission awaits records/recovery/security approval.

### 48.4. Security, correctness, and operations

- [ ] Migration principals scoped and timebound.
- [ ] Source-to-target labels and ACLs verified via actual readbacks.
- [ ] Signed URLs, storage versions, and external links reviewed.
- [ ] Logs/APM/CI carry no raw secrets/personal data.
- [ ] Monitoring covers connector health and schema drift alerts.
- [ ] Checkpoints/idempotency/retries/error handling tested.
- [ ] Cross-tenant/role negative tests pass alongside allowed business flows.
- [ ] Rollback never restores old policies/deleted records.
- [ ] Cutover decision records owner, verifier, `evidenceRef`, and limitations.
- [ ] Source/target policies versioned; audit history immutable per process.

## 49. Post-migration checklist and conclusion

### 49.1. After the target begins serving

- [ ] Confirm actual target data classification and enforcement under production roles.
- [ ] Reconcile approved fields/record counts, source-to-target lineage, and versions.
- [ ] Monitor sensitive extra fields and raw event/log/AI exposures.
- [ ] Review temporary staging/copy cleanup against retention/holds.
- [ ] Check source credential revocation/decommission plans.
- [ ] Track vendor copies/old DLQs/caches/backups and their dispositions.
- [ ] Verify restorations/replays cannot re-serve deleted/inaccurate data.
- [ ] Handle `Unknown`/partial/failed connectors as accountable findings.
- [ ] Record exact verified scope and remaining limitations.
- [ ] Audit migration/verification records for proper access, export, and retention.
- [ ] Revalidate classifications after new schema/recipient/purpose/policy updates.
- [ ] Keep technical migration success distinct from security/privacy sign-off and content QA.

### 49.2. Self-check questions

1. How does source classification differ from target classification?
2. Why does a private network source not automatically receive an `Internal` label?
3. If data classes of encrypted attachments are unknown, may they be auto-labeled `Public`?
4. What separates `Restricted` content from an approved migration recipient?
5. If a source runs `SELECT *` while the target DTO keeps only 3 fields, was source exposure minimized?
6. Why must CDC before-images, Kafka keys/headers, and DLQs be reviewed?
7. When is renaming a schema field not field minimization?
8. Why does preserving retention anchors and deletion tombstones across migration matter?
9. Why do matching row counts and job `SUCCESS` fail to prove policy fidelity?
10. When a partner accepts a deletion request, have all copies necessarily been deleted?
11. How do legal holds impact cutover, rollback, cleanup, and backups?
12. When may "verified" be claimed, and which limitations must be listed?

### 49.3. Conclusion

**Source classification** in migration connects **source semantics and obligations** to **labels, permissions, purposes, retention, and lifecycles at the target**. Success is more than copying expected bytes/rows: it demands accountable owners, field-level provenance, trusted label mappings, explicit `Unknown`/conflict handling, minimal row/field extraction, least-privileged migration identities, protected staging, verified target controls, hold/tombstone continuity, and copy-level evidence.

**Key takeaway:** **A data-successful migration is not synonymous with a data-protection-safe migration.** Every source must be classified across **technical type, sensitivity, C/I/A, trust/provenance, purpose/recipient, record lifecycle, residency, and migration eligibility**—never downgrading labels based on storage location or legacy tags. Data may flow only through **approved projections and target controls**, backed by **field/record/tenant tests, label/ACL readbacks, retention/hold/correction/tombstone gates, copy inventories, and source health**. Never claim a raw field was "deleted everywhere" merely because one target excluded it; **`Pending`, `Held`, `Unknown`, and vendor `Accepted` states must be reported accurately**. A sound result delivers **sufficient data for lawful tasks, zero excess to unneeded recipients, preserved provenance and legal obligations, clearly bounded verification, and zero data resurrection post-cutover/restore**.
