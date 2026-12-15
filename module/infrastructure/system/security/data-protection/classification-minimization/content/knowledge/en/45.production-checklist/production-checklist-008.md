# Data Copies Minimized – Production Checklist to Verify Data Is Replicated Only When Necessary

**"Data Copies Minimized"** is a production acceptance criterion in **data classification and minimization governance**: the system must know **where every important data copy resides, what purpose it was created to serve, whether it is still needed, who has access, how long it is retained, how it is deleted or restricted, and to what degree verification evidence extends**. It does not mean keeping strictly **one physical copy** at all times; systems may still require **replicas for high availability, backups/DR for recovery, copies under valid retention obligations, and certain derived datasets for approved purposes**. The core mandate is preventing **unapproved, out-of-policy, or uninventoried copies**.

For example, an e-commerce application built on Spring Boot and PostgreSQL stores `orderRef`, order status, `contactEmail`, and shipping address. Production has a **primary DB, read replica, encrypted backups, CDC topic, Redis cache, search index, analytics warehouse, log aggregator, QA snapshot, and support SaaS**. If every surface mirrors the entire customer table, copies holding CONTACT/CONFIDENTIAL data multiply rapidly. Some copies may be justified, whereas **raw request logs, uncontrolled QA clones, and indefinitely retained raw warehouse exports** typically need narrowing or remediation. Marking the checklist **PASS** requires evidence per location rather than checking only the primary database.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, chapter **Production Checklist**, the **Data Copies Minimized** lesson helps learners design pre-go-live checks and ongoing operational audits. Its coverage spans **data inventory, sensitivity labels, purpose limitation, field minimization, masking, retention, deletion, access control, logging, backups, test data, and third-party sharing** across the full lifecycle.

> **Principle:** **Few copies do not automatically prove safety; many copies do not automatically prove a violation.** Attestation must rest on **actual necessity, control effectiveness, permitted scope, point in time, and concrete evidence**. An approved and properly governed backup may be compliant; a single CSV dump containing full customer identities on a shared drive may violate policy.

## 1. What Does "Data Copies Minimized" Mean in Production?

A data copy is any **retained or reusable representation** of original content, whether direct or transformed. It includes **byte-level replicas, snapshots, field subsets, event before-images, caches, searchable documents, embeddings, prompt traces, logs, file exports, and third-party records**.

### Four Core Conditions for a Governed Copy

1. **Justified:** Has an explicit purpose, data/consumer owner, and concrete need; never kept merely "just in case someday."
2. **Scoped:** Contains strictly the **fields/records/populations/precision** required for the purpose, with accurate labels and valid tenant/purpose/recipient bounds.
3. **Governed:** Protected by IAM/encryption/region/retention/hold/deletion and processing constraints like any real data asset.
4. **Verifiable:** Carries lineage, state, effective-access test results, copy disposition evidence, and an explicit list of unverified limitations.

### Acceptance Outcomes Should Not Be Boolean

| State | Meaning |
| --- | --- |
| **PASS_VERIFIED_IN_SCOPE** | Copy inventory, necessity, controls, lifecycle, and tests within defined scope all pass. |
| **PASS_WITH_APPROVED_RESTRICTED_RETENTION** | Copies retained strictly for record-class retention, valid holds, or DR, properly restricted and reviewed. |
| **PARTIAL_VERIFICATION** | Some paths have proof while vendor/backup/unknown paths have gaps; cannot confirm fully. |
| **FAIL_EXCESS_COPY** | Copy lacks purpose/approval or persists/remains active past its disposal trigger. |
| **FAIL_UNAUTHORIZED_EXPOSURE** | Copy is readable/exported outside tenant/purpose/role/recipient bounds or holds forbidden fields. |
| **BLOCKED_UNKNOWN_INVENTORY** | Missing copy owner, storage path, effective permissions, or critical source discovery coverage. |
| **NOT_APPLICABLE_WITH_REASON** | Control verified inapplicable for assets proven absent from scope. |

**Mark the checklist "minimized" only after evidence classification and owner approval; never flip UNKNOWN to PASS for deployment convenience.**

## 2. Why a Production Checklist Cannot Merely Count Copies

**Raw copy counts** fail to measure exposure when copies vary in size, sensitivity, access rights, and recoverability.

| Scenario | Copy Count | Assessment |
| --- | ---: | --- |
| Primary DB + policy-aligned replica + governed DR backup | 3 | Potentially valid if purpose/rights/restore/retention are approved. |
| One raw customer profile CSV on a public bucket | 1 | Unacceptable despite being a single copy. |
| 30 replicas of privacy-reviewed aggregates | 30 | Assess necessity/cost/availability and inference risks rather than judging by count alone. |
| Primary + full QA clone + dashboard exports + raw APM traces | 4 groups | Out-of-purpose copies create concentrated exposure risk. |
| Encrypted backup where many users hold decrypt-all rights | 1 backup | Encryption never replaces least privilege or minimization. |
| Valid held archive blocked from application serving | 1 archive | May be valid even after active business workflows end. |

### Multi-Dimensional Metrics

Track **unique copy counts**, **approved necessary copies**, **unnecessary/outstanding copies**, **copies with excess fields**, **copies lacking verified owners**, **copies readable post-expiry**, **sensitive-data exposure breadth**, and **copy-days/byte-days** under formal definitions.

### Minimization Must Not Blindly Compromise Availability

Never delete replicas, WAL segments, PITR chains, or DR snapshots required to meet **approved RPO/RTO, data consistency, legal record retention, or recovery objectives** merely to shrink a "copy count" KPI.

## 3. Copy Ecosystem Taxonomy Within an Application

| Copy Group | Examples | Verification Focus |
| --- | --- | --- |
| **Serving primary** | PostgreSQL system of record | Field necessity, approved purpose, record class. |
| **Read replicas / HA** | Synchronous/asynchronous standbys | Scope/grants, failover, region, retention. |
| **Backups / DR** | Full/differential/incremental, WAL/PITR | Dependency chains, holds, restore suppression, keys/expiry. |
| **Migration / ETL staging** | Temp CSV/Parquet, Spark spills | TTL, owner, raw sensitive data, cleanup. |
| **Messaging / CDC** | Kafka topics, before-images, retries, DLQs | Old-value copies, replay, consumer egress. |
| **Caches** | Redis, CDN, browser/mobile offline caches | Tenant/actor scope, invalidation, stale refill. |
| **Search / AI derivatives** | Full-text indexes, OCR, vectors, summaries | Source lineage, inference/linkability, delete propagation. |
| **Analytics** | Raw/curated warehouse layers, BI exports | Approved aggregation, field precision, downloaded copies. |
| **Operational telemetry** | Logs, traces, SIEM, APM, error trackers | Raw payload leaks, vendor copies, data lifecycle. |
| **QA / test** | DB clones, fixtures, CI artifacts, screenshots | Synthetic/masked provenance, access, disposal. |
| **Third-party SaaS** | CRM, ticketing, payment/support providers | Recipients, contracts, subprocessors, backups/deletion. |
| **Human exports** | CSVs, email attachments, local laptops | Discovery, recipient controls, onward sharing bounds. |
| **Incident / audit** | Restricted evidence bundles | Valid purpose/hold, restricted access, review triggers. |

### Each Group Branches Further

A read replica can have its own backups, a SaaS app can rely on subprocessors, and an APM tool can maintain archives. Build a **copy graph** rather than a single-tier **data location** table.

## 4. Production Diagram: Source, Copies, and Lifecycle

~~~mermaid
flowchart TD
  S["Primary system of record"] --> R["HA / read replicas"]
  S --> B["Backup / PITR / DR"]
  S --> M["CDC / event / retry / DLQ"]
  S --> C["Cache / CDN / mobile"]
  S --> I["Search / OCR / vector index"]
  S --> E["ETL / staging / warehouse"]
  S --> L["Logs / traces / APM / SIEM"]
  S --> T["QA / CI / test fixtures"]
  S --> V["SaaS / vendor / subprocessors"]
  E --> X["BI / exports / notebooks"]
  V --> Y["Provider backups and AI features"]
  G["Classification + purpose + retention + holds"] --> D["Copy decisions and lifecycle ledger"]
  P["Deletion and correction decisions"] --> D
  D --> S
  D --> R
  D --> B
  D --> M
  D --> C
  D --> I
  D --> E
  D --> L
  D --> T
  D --> V
  X --> A["Continuous discovery / evidence / unknowns"]
  Y --> A
  D --> A
~~~

### How to Read This Diagram

Arrows to sinks represent **data-flow or copy dependencies**, not a guarantee every downstream system receives full payloads. The **lifecycle ledger** is a governance and reconciliation registry, not a DELETE command capable of wiping every provider backup automatically.

### Blind Spots Must Be Explicit

**Browser downloads, vendor internal backups, mobile offline stores, and manual screenshots** may fall outside current discovery telemetry. When coverage is absent, mark **UNKNOWN** and plan remediation instead of asserting "every copy everywhere is minimized."

## 5. Preflight Step: Locking Scope, Authoritative Sources, and As-Of Time

Before checking boxes, establish **what is being assessed**, **as of when**, **by whom**, and **under which policy versions**.

| Preflight Field | Illustrative Example | Why |
| --- | --- | --- |
| **serviceRef** | `commerce-customer-platform` | Avoid conflating distinct systems. |
| **environmentRef** | production + connected QA paths | Never drop test/CI copies. |
| **tenant/cohort scope** | Scoped workspaces | Prevent one tenant review from standing in for all. |
| **sourceOfTruthRef** | `customer-primary-v2` | Know which store is authoritative. |
| **dataInventoryVersion** | `asset-catalog@17` | Freeze catalog snapshot definitions. |
| **classificationPolicyVersion** | `data-labels@8` | Evaluate sensitivity as of T. |
| **purpose/recipient policy** | `processing-purpose@5` | Assess necessity and data sharing. |
| **retention/holds/deletion ledger** | `lifecycle@11` | Avoid wrongful deletion or unlawful retention. |
| **reviewAsOf** | UTC instant | States change over time. |
| **risk owner + evidence reviewer** | Approved roles | Establish accountability. |

### Cannot Mark PASS Without Locked Scope

Saying "production DB is minimized" without inspecting the **vendor error tracker** and **prod-derived QA snapshots** certifies only a **narrow slice**, not the full product data lifecycle.

## 6. Building an Inventory With Lineage and Stable Copy Identities

Every copy needs a **stable `copyRef`** within its active horizon. When the same logical asset spawns new object versions, recipients, or storage regions, track explicit **versions/edges** so lineage is never lost.

~~~text
CopyRegistryEntry:
  copyRef / copyVersionRef
  logicalDatasetRef / sourceAssetRef / sourceGenerationRef
  parentCopyRefs / lineageEdgeRefs
  serviceRef / tenantScopeRef / environmentRef
  storageSystemRef / providerRef / regionRef
  dataCategoryRefs / effectiveLabelRef / classificationVersion
  fieldsetRef / dataPopulationRef / transformVersion
  purposeRef / recipientRef / consumerRefs
  createdAt / lastObservedAt / expiryOrReviewTrigger
  ownerRef / approvedDecisionRef / accessPolicyRef
  retentionPolicyRef / recordClassRefs / holdRefs
  deletionAndCorrectionDecisionRefs
  discoveryMethodRef / evidenceRefs / coverageState
  necessityDecision / dispositionState / limitations
~~~

### Identify Logically, Not by Ephemeral Filenames

An object path like `exports/latest.csv` gets overwritten; tracking historical copies requires **object versions/generations, `runRef`s, or immutable asset IDs**. Never use customer emails or secret tokens as `copyRef`; even opaque identifiers can remain linkable and require access policies.

### Discovery Sources

Combine **schemas/catalogs, infrastructure inventories, cloud object versioning, broker topic lists, backup chain registries, IAM policies, app configs, runtime egress telemetry, vendor registers, and controlled owner attestations**. No single source discovers all copies alone.

## 7. Data Discovery: Finding Copies Outside Official Inventories

Unapproved copies frequently emerge from **debugging, migrations, incident triage, error handling, and manual exports**.

| Surface | Where to Inspect | Signs of Uncontrolled Copies |
| --- | --- | --- |
| **Object storage** | Prefixes, versions, inventories, replicas | Raw CSVs lacking owner/expiry. |
| **Databases** | Shadow schemas, history, temp/staging tables, clones | Full production table copies. |
| **Streaming** | Topics, partitions, DLQs, CDC connectors | Before-images and stale payloads without valid consumers. |
| **Cloud/compute** | Volumes, VM snapshots, spill files | Forgotten migration/test disks. |
| **Observability** | Stdout, APM traces, raw body captures, SIEM | Full customer profiles in logs. |
| **Dev tooling** | Notebooks, shared drives, CI reports, screenshots | Production-derived personal data. |
| **Third parties** | SaaS workspaces, add-ons, subprocessors | Unreviewed new AI recipients. |
| **Human workflows** | Local exports, email attachments, support tickets | Missing recipient/delivery tracking. |

### Discovery Confidence

Record **`DISCOVERED_CONFIRMED`, `PARTIALLY_OBSERVED`, `PROVIDER_REPORTED`, or `UNKNOWN`**. Never treat "no rows found in query" as physical proof no copy exists.

### Do Not Expand Collection Just to Prove Minimal Collection

Discovery scans should prioritize **asset metadata, labels, synthetic canaries, and scoped queries**; scanning raw personal data itself requires valid purpose/authority and must never generate unnecessary new logs or exports.

## 8. Classification: Copies Must Preserve Protection Matching Their Content

A CSV export, backup, or Kafka event may **lose label metadata** while still containing `CONTACT`, `IDENTITY`, `PAYMENT`, `FREE_TEXT`, or `AUTH_SECRET`. Directory names like `dev` or prefixes like `tmp` never lower data sensitivity.

| Transformation / Artifact | What Must Be Proven |
| --- | --- |
| **Raw copy** | Label/protection floor matches source data. |
| **Partial field projection** | Only needed fields copied; check remaining linkable identifiers. |
| **Masked/pseudonymized** | Vault/key/side-channel access and re-identification risk. |
| **Aggregated** | Small-group inference, repeated-query risks, output recipients. |
| **OCR/index/embedding** | Recoverability of source content/subjects and source ACL alignment. |
| **Encrypted snapshot** | Decryption grants, plaintext side-copies, key scope. |
| **Mixed-category backup** | Protected at the highest sensitivity recoverable from contents. |

### Label Propagation Does Not Replace Lifecycle

Classification answers "how strongly must it be protected?"; retention answers "how long must it be kept and why?". A `RESTRICTED` record does not inherently outlive an `INTERNAL` record; retention relies on **record class, purpose, and valid obligations**.

### Unknown Labels

When schemas add unreviewed nested fields, apply a **restricted fallback** per governance policy and identify an owner rather than labeling the copy "safe to export."

## 9. Purpose/Necessity Review: Why Does This Copy Still Exist?

Every copy needs an **active consumer or valid obligation**. Document **`purposeRef`, allowed actions, required granularity, alternative designs, and review triggers**.

| Copy Request | Challenging Question | More Minimal Alternative |
| --- | --- | --- |
| Full customer table for analytics | Do KPIs need `contactEmail`/`identityDocument`? | Day/region aggregates or restricted projections. |
| Full DB clone for QA | Can tests run on synthetic fixtures? | Synthetic fixtures or approved masked subsets. |
| Contact export for support vendor | Can tickets relay contacts per case? | Purpose-bound contact relay tokens. |
| Raw request logs | Is raw body needed instead of `reasonCode`? | Structured metadata without body logging. |
| Full-field search index | Which fields and roles actually search? | Narrow indexed fields + query-time ACLs. |
| Full profile Redis cache | Which fields does the endpoint actually return? | Partial DTO cache + short TTL/invalidation. |
| Extra DR backup region | Required by approved RPO/RTO/residency? | Approved DR topology and controlled backup set. |

### "Might Be Useful Later" Is Not a Purpose

Never keep raw copies merely because storage is cheap or debugging feels convenient. Any new use requires reviewing **purpose, consent/legal basis where applicable, recipients, and minimization** prior to spawning new copies.

## 10. Threat Model: Risks When Copy Count Grows

Each additional copy multiplies risk across **permission surfaces, readers, locations, lifetimes, exports, restores, and vendors**.

| Threat | Example | Control |
| --- | --- | --- |
| **Unauthorized access** | Shared QA snapshot holding raw PII | Restricted access, synthetic data. |
| **Purpose creep** | Analytics export reused for marketing | Purpose/recipient gating, ban raw exports. |
| **Credential compromise** | Vendor API token pulls full archive | Scoping, rotation, egress controls. |
| **Cross-tenant disclosure** | Cached response served under wrong key | Tenant/actor authorization, negative tests. |
| **Stale data resurrection** | Old backup restored after deletion | Current decision reconciliation, serving gate. |
| **Uncontrolled replication** | New SaaS AI subprocessor activated | Feature/recipient inventory, consent/contract checks. |
| **Over-deletion** | Purging backup containing held invoices | Record-class/hold verification pre-purge. |
| **Silent logging copy** | Full DTO serialized to APM | Source-side allowlists, synthetic canary tests. |
| **Data localization drift** | Cross-region read replica spun up | Approved residency and remote access checks. |
| **Excess retention** | Permanent migration exports lingering | Trigger-based disposal and evidence. |

### Minimizing Copies Reduces Attack Surface Without Being a Complete Security Guarantee

Removing unnecessary copies eliminates access paths, yet remaining legitimate copies still demand **least privilege, encryption, purpose gating, retention, breach detection, and auditability**.

## 11. Per-Copy Decision Model: Necessity, Disposition, and Evidence

Every `copyRef` must resolve at least three decision axes: **necessity**, **lifecycle**, and **access**.

| Decision Axis | Sample Values | Criteria |
| --- | --- | --- |
| **Necessity** | `REQUIRED_FOR_SERVING`, `REQUIRED_FOR_HA`, `REQUIRED_FOR_DR`, `REQUIRED_FOR_VALID_HOLD`, `OPTIONAL_WITH_JUSTIFICATION`, `UNNECESSARY`, `UNKNOWN` | Named business/technical/records owner and genuine need. |
| **Lifecycle** | `RETAIN_CONTROLLED`, `PURGE_ELIGIBLE`, `RESTRICT_AND_REVIEW`, `EXPIRE_AT_TRIGGER`, `PROPAGATE_CORRECTION`, `RECONCILE_ON_RESTORE` | Based on retention, holds, and current rights. |
| **Access** | `SERVING_AUTHORIZED`, `RESTRICTED_RECOVERY`, `AUDIT_ONLY`, `QUARANTINED`, `REVOKED` | Actor, tenant, action, purpose, environment, and recipient. |
| **Evidence** | `VERIFIED_IN_SCOPE`, `CONFIGURED_NOT_TESTED`, `PROVIDER_ATTESTED`, `PARTIAL`, `UNKNOWN` | Source of proof and limitations. |

### Decisions Are Not Mutually Exclusive

A backup can simultaneously be **`REQUIRED_FOR_DR`**, **`RETAIN_CONTROLLED`**, and **`RESTRICTED_RECOVERY`**, yet forbidden from **public export**. An unneeded log copy might be **`PURGE_ELIGIBLE`**, yet shift to **`RESTRICT_AND_REVIEW`** upon a new legal hold before execution.

### Never Auto-Delete When Information Is Missing

**`UNKNOWN`** must never default to `PURGE` (risk of **over-deletion**), nor default to indefinite `RETAIN` with broad access (risk of **under-deletion**). The safe intermediate posture is **quarantine/restrict + owner review**.

## 12. Distinguishing Necessary Technical Copies From Redundant Ones

High availability, data durability, forensics, and recovery genuinely require specific copies. Production checklists must **distinguish purposeful redundancy from undisciplined duplication**.

| Copy | Acceptable When | Should Not Persist When |
| --- | --- | --- |
| **Synchronous HA replica** | RPO/RTO, latency, governed failover | Legacy replica with zero remaining consumer/DR role. |
| **Read replica** | Real read scaling, narrow permission scope | Created once for debugging and forgotten. |
| **Routine backup** | Policy approved, restore-tested, explicit retention/keys | Uninventoried manual ad-hoc archives. |
| **Warm DR system** | Business continuity mandate and region controls | Unreviewed, overprivileged readers. |
| **Security evidence copy** | Valid case/hold, restricted and timebound | Raw incident dumps pasted across chats/tickets. |
| **Migration rollback copy** | Approved window, rollback plan, explicit expiry | Migration ended while snapshots stay indefinitely. |
| **Analytics derived copy** | Approved need and minimal fieldset | Full raw table mirror "for future analysis." |

### Evaluation Questions for Any Technical Copy

**What failure does it mitigate? Which exact data and recovery point are required? Who may restore/read? Does another copy already provide this resilience? Does it expand region/vendor exposure? When can it retire?** Never destroy a backup merely for holding duplicate bytes when it proves **failure-domain separation**.

## 13. Primary Databases, Replicas, and Sources of Truth

Copy-minimization audits begin at the **authoritative store** and write permissions.

### Database Production Checklist

- Confirm the **source of record** per domain/record class and effective timestamp.
- Enumerate **primary, standby, read replicas, materialized views, audit/history, test clones, and temp schemas**.
- Verify schemas/fields are **needed for approved flows**, not merely table counts.
- Verify **row-level/tenant authorization** on replicas; never grant analytics broad read-all simply because data sits on a standby.
- Verify **replication filters** where region or purpose restrictions apply.
- Audit **replica access**, read-only roles, break-glass privileges, and admin sessions.
- Verify **failover/recovery** synchronizes deletions and corrections.
- Verify retired **legacy replicas** have not lingered as uncontrolled shadow databases.

### A Replica Is Not an Analytics Export

Availability/scaling replicas generally mirror primary data to serve failover roles. For BI consumers, provide **purpose-bound read models or narrow projections** rather than granting direct reads against full raw customer replicas.

### Do Not Downgrade Classification Because Access Is Read-Only

Read-only replicas still permit bulk PII exports. Disabling writes proves nothing about whether read boundaries are narrow enough.

## 14. Backup/DR: Minimizing Without Breaking Recoverability

Backups must be evaluated against **approved recovery objectives, retention classes, encryption/key dependencies, restore authority, geographic bounds, and copy lineage**.

### Four Question Groups

1. **Need:** Which RPO/RTO and fault domains require this backup, and can any other asset substitute?
2. **Scope:** Which data categories, tenants, system logs, and history are inside full/partial backups?
3. **Controls:** Are storage, KMS, backup accounts, immutable retention/holds, and decrypt/restore/read grants restricted?
4. **Lifecycle:** Expiry triggers, chain dependencies, valid holds, cloud/vendor copies, restore reconciliation, and disposition proof?

### Never Break Backup Chain Links Arbitrarily

Incremental/PITR backups depend on **full base snapshots, differential blocks, WAL segments, and key versions**. Manually deleting a piece to shrink counts can render the entire backup **unrestorable**. Check **recoverability invariants** and manage retention/chain topologies exclusively via **provider/DB-supported mechanisms**.

### Restore Suppression Is a Separate Requirement

Lawfully retaining a backup until expiry does not permit **serving obsolete records freely**. Restores must reconcile **current deletion, correction, classification, hold, and access policies**, especially when records were processed after the snapshot.

## 15. Snapshots, WAL/PITR, and Temporary Recovery Copies

Systems routinely store **volume snapshots, VM images, transaction logs, and DR clones**—easily missed if inventories inspect only "backup jobs."

| Artifact | Verification Focus |
| --- | --- |
| **Volume/VM snapshot** | Mounted clones, secrets/swap/logs, KMS, region, and retention. |
| **Database base snapshot** | Classified by highest-sensitivity dataset recoverable from it. |
| **WAL/PITR** | Historical before/after values, chain dependencies, point-in-time recovery. |
| **Temporary restore clone** | Isolated network, expiry, subject decision reconciliation, post-test cleanup. |
| **Immutable/WORM copy** | Approved retention/hold; never promise immediate deletion violating storage immutability. |
| **Cross-account backup** | Account/role/KMS decrypt grants and recipient boundaries. |
| **Recovery metadata/catalog** | Opaque refs, owner, manifests, verification records. |

### Minimize Recovery Copies Too

If a DR drill requires only synthetic data or one service subset, never spawn **ten full production clones** inside shared QA. When full recovery testing requires genuine data, use **isolated restricted environments**, authorized reviewers, and verified post-drill disposal.

### "Backup Encrypted" Is Insufficient

A shared KMS key spanning multiple backups and record classes widens **blast radius**. Assess key hierarchies, grants, and provider copy paths; never execute granular subject erasure by destroying a shared key needed by held records or DR chains.

## 16. Retention, Deletion, and Valid Holds per Copy

**Retention** never derives from security labels alone—it flows from **record class, purpose, start trigger, applicable obligations, contracts, and hold decisions**. A copy must never earn a fresh retention clock merely because it was migrated or exported.

| Case | Treatment |
| --- | --- |
| **Source record eligible for deletion** | Apply approved lifecycle decision and propagate to eligible copies. |
| **Vendor raw copy lacks purpose** | Offboarding/disposition request + scoped verification/attestation. |
| **Valid legal hold** | Retain exact required records and scope; restrict usage and review. |
| **Backup within approved retention** | Maintain governed retention plus restore reconciliation. |
| **Mixed-record-class archive** | Segregate or hold restricted with justification; avoid blanket deletion. |
| **Expired temporary staging** | Scoped purge with version/hold checks and evidence. |
| **Log copy holding PII** | Review purpose/record class and stop unneeded future logging. |
| **Unknown provider backup** | Mark `UNKNOWN`/`ASSESS_PROVIDER`; never falsely report all erased. |

### "Deleting Enough" Differs From "Deleting Too Much"

Minimization prevents **under-deletion** (unneeded copies lingering past policy) while guarding against **over-deletion** (wiping held invoices/evidence, breaking restore chains, or deleting another tenant's rows).

### Policy Durations Are Data Inputs, Never Guesses

Never invent a blanket rule like "delete every copy after 30 days." **Day counts, retention triggers, hold releases, and backup cycles** come from approved governance/legal/business rules. Any day counts in examples exist strictly for educational math.

## 17. Deletion/Correction Propagation and No-Resurrection

Production copy minimization also demands **never re-serving lawfully deleted or corrected values** from older copies.

~~~text
T0: Source record A/contactEmail = synthetic-old@example.invalid.
T1: Read replica, backup and Kafka snapshot contain old value.
T2: Current approved deletion/correction decision D(v7).
T3: Primary and serving read models apply D(v7).
T4: Old Kafka UPDATE, cache fill or backup restore arrives.
T5: Gate compares record generation, D(v7), source version and
    purpose/hold/current policy.
Expected: old contact not served again outside valid scope;
          replay rejected, quarantined or reconciled.
~~~

### Use Decision Versions and Generations

Identifiers can be **reused for new record generations**. Prevent an older deletion from deleting a newer record generation, and prevent stale events from overwriting current decisions. Require **idempotency, version ordering, authoritative source truth, actor authorization, and tenant scoping**.

### No-Resurrection Differs From "Zero Bytes Anywhere"

An approved backup may retain bytes until scheduled expiry, provided restore paths **isolate and apply current restrictions prior to serving**. Report accurately: **restore suppression verified in tested scope**, not physical backup erasure.

## 18. Staging, ETL, Data Warehouses, and Reporting Copies

ETL creates **landing/raw zones, intermediate tables, checkpoints, snapshots, transforms, and BI exports**. All of them can contain PII even when final dashboards show only summaries.

### Analytics Pipeline Checklist

| Stage | Question | Expected Outcome |
| --- | --- | --- |
| **Extract** | Copying full entities or only needed fields? | Source-side projections / approved extracts. |
| **Landing** | Do raw landings have owners, TTLs/retention, ACLs? | Restricted, timebound, discoverable. |
| **Transform** | Do spills/checkpoints/failed rows retain raw fields? | Cataloged and purged per policy. |
| **Curated** | Repurposed for a different processing goal? | Consumer-level fieldsets and privacy review. |
| **BI** | Do saved views/downloads expose raw identifiers? | Aggregated/redacted outputs and export controls. |
| **Archive** | Is retaining raw history justified? | Record-class review and disposition. |

### Never Assume Aggregates Are Anonymous

Small cohorts, repeated queries, or joins against public datasets can allow **re-identification/inference**. Assess actual outputs and recipients before downgrading labels or extending retention.

### Copies Outside the Warehouse

Downloading a query CSV to a laptop or cloud notebook creates a **new copy** outside warehouse lifecycle controls. Enforce **approved export inventories, recipient bounds, and cleanup workflows**.

## 19. CDC, Event Streaming, Queues, and Dead-Letter Copies

Kafka/CDC multiplies copies via **raw payloads, before-images, tombstones, retries, DLQs, and consumer materializations**.

### Event Path Checklist

- Event contracts carry only **fields/precision** needed by approved consumers.
- Producers never emit unrelated **passwords/tokens/ID documents**.
- Consumer groups specify **purpose, region, topic ACLs, and retention policies**.
- CDC before-images are never broadcast indiscriminately to every subscriber.
- Retries/DLQs apply **record-class/hold/retention** policies without logging full payloads on every failure.
- Replays enforce **deletion/correction decision versions and source generations**.
- Tombstones do not erase historical broker segments or backups instantaneously.
- Consumer materialized views and search caches are inventoried as owned copies.
- Schema changes classify and minimize **new fields** prior to publishing.
- Legacy producers/consumers post-migration are **fenced/revoked** to prevent shadow feeds.

### Mandatory Test Case

Publish **synthetic event v2**, apply deletion/correction **v7**, and replay v2. Verify **serving APIs, search indexes, caches, and exports** never surface the old sensitive value; test duplicate and delayed events as well.

## 20. Object Storage: Versions, Replication, Derived Assets, and Capabilities

A single object key can hide **multiple versions, soft-delete markers, replicas, previews, OCR text, thumbnails, multipart parts, and downloaded copies**.

| Surface | Verification Focus |
| --- | --- |
| **Current object** | Exact content/label, purpose, owner, tenant, ACL. |
| **Previous versions** | Retention/holds and lifecycle rules handle older versions cleanly. |
| **Cross-region replication** | Residency, backup, access, and deletion behavior. |
| **Multipart incomplete uploads** | Zero orphan raw parts exceeding approved lifecycle. |
| **Signed URLs** | Capability expiration/revocation, access/sharing audits. |
| **Derived/OCR/previews** | Classification, consumer purpose, source deletion propagation. |
| **External downloads** | Recipient duties and boundaries of physical erasure proof. |

### Enforce at the Right Storage Layer

Adding a **delete marker** or transitioning objects to cold tiers does not minimize contents. Inspect **read/restore exposure, KMS key grants, copy lineage, and expiration**, reporting strictly per **provider semantics**.

## 21. Caches, CDNs, Browser/Mobile Offline Storage, and Stale-Fill

Caches become copies whenever they preserve data beyond the original processing transaction. **Redis, in-memory caches, CDNs, browsers, and mobile offline stores** all hold personal data even under short TTLs.

| Cache Type | Checklist Question | Test |
| --- | --- | --- |
| **Redis profile cache** | Stores full `CustomerEntity` instead of needed DTO fields? | Inspect synthetic keys/values and TTLs. |
| **In-memory cache** | Long-lived objects or missing tenant/actor keys? | Update/correction invalidation tests. |
| **CDN/API cache** | Publicly caching PII-bearing responses? | `Cache-Control`, `Vary`, auth/tenant negative tests. |
| **Browser storage** | Do `IndexedDB`/`localStorage` retain data beyond need? | Logout, account switch, expiry, post-deletion checks. |
| **Mobile offline** | What data is downloaded and for which offline purpose? | Encrypted storage, remote policy sync, documented limits. |
| **Vendor edge cache** | What onward copies/regions/expiries exist? | Contractual scope and provider evidence. |

### Replace Full Profile Caches With Purpose-Specific Projections

An order-status page typically needs **`orderRef`, status, and ETA bucket**—not `identityDocumentRef` or full street address. Cache strictly what the consumer requires and enforce ACLs on every read, not only at write time.

### Stale-Fill Post-Deletion Test

1. Seed synthetic contact v1 into Redis.
2. Apply correction/deletion decision D(v5) and invalidate cache keys.
3. Have a legacy background job attempt to refill v1.
4. Confirm APIs/caches never return v1; old producers are fenced or stale events rejected/reconciled.
5. Verify tenant B stays intact and held records are never wiped.

### Physical Client Copy Limits

Servers cannot guarantee physical erasure of browser screenshots or local downloads. Report **client capability/TTL/enforcement and unobservable boundaries** rather than claiming global destruction.

## 22. Search, OCR, Embeddings, Vector Stores, and Generated Summaries

Search and AI systems produce **derived copies** that can reveal or reconstruct source records. Vector chunks and summaries are not automatically anonymous.

### Specific Checklist

- Every index/collection tracks **`sourceDocumentRefs`, tenant/purpose, effective labels, and owner**.
- Index strictly **fields required for search use cases**, never raw full entities.
- Queries **enforce current source ACLs**, never trusting stale cached rights.
- On source deletion/correction, **indexes, OCR text, thumbnails, chunks, embeddings, and summary caches** undergo review/disposition.
- If vector search introduces a new **provider/region/subprocessor**, update inventories and contracts.
- Never dump prompts, retrieved passages, and tool payloads into APM as duplicate copies.
- Where providers lack granular deletion, maintain **restricted usage/rebuild plans** and documented evidence limits.
- Evaluate **small-cohort/inference/re-identification risks** before downgrading outputs.

### One Source Spawns Multiple Derivatives

~~~text
support_ticket[free_text]
  -> OCR / extracted_text
  -> search_document
  -> chunk_1, chunk_2, ...
  -> vector_embedding
  -> generated_summary
  -> AI evaluation trace

All descendants require lineage, lifecycle review and ACL alignment.
~~~

### Do Not Over-Minimize Required Lineage Metadata

An opaque `documentRef` + source generation may be needed to **drive deletion propagation**. Removing lineage prematurely creates orphaned derived copies that can no longer be traced.

## 23. Logs, Telemetry, SIEM, Traces, and Error Tracking

Telemetry is the easiest copy surface to multiply unnoticed. **Full-payload logging** clones sensitive records across stdout, collectors, APM, SIEM, cold archives, support exports, and screenshots.

| Anti-Pattern | Copy Multiplication Impact | Replacement |
| --- | --- | --- |
| Serialize DTO in `log.info` | Full PII duplicated per request | Reviewed `eventName`/`outcome`/`reasonCode`/`requestRef`. |
| Dump HTTP request/response | Tokens, bodies, third-party data | Method/route template/status/duration bucket. |
| Hibernate bind `TRACE` | Raw SQL parameters | `QueryRef`, row bucket, latency. |
| Kafka failure logs raw event | Retries multiply copies | `eventId`/`schemaRef`/`reasonCode`. |
| AI prompt+context trace | RAG passages and tool secrets | Template/version, token count bucket, safe outcome. |
| Full exception messages | Rejected PII and raw URLs | Normalized error codes and restricted forensics workflow. |

### Production Gate

**Never mark PASS** if data is merely masked in dashboards while backends/collectors retain raw payloads. Require **source-side allowlists/no-body capture**, real config checks, synthetic canary tests across observable sinks, and **retention/hold/vendor controls** for residual logs.

### Security Audit Is a Distinct Record Class

Audits require **`actorRef`, action, `policyDecisionRef`, outcome, and `eventAt`**, not raw payloads. Active incident holds may preserve scoped audit evidence; never wipe security logs wholesale or keep raw user bodies forever.

## 24. QA/Test/CI: Production-Derived Data Must Be Governed as Copies

A production database clone on a developer laptop or shared CI runner sits **outside production IAM, backup policies, and deletion workflows**.

| Test Copy Kind | Evaluation Criteria |
| --- | --- |
| **Verified synthetic fixture** | Tests logic via fake identities and inert credentials. |
| **Masked/tokenized subset** | Provenance, transform fidelity, linkability, residual sensitivity. |
| **Raw production clone** | Necessity/approval/owner/restricted environment/expiry; eliminate first. |
| **Notebooks and screenshots** | Inspect content, metadata, artifacts, permissions, disposal. |
| **Testcontainers volumes** | Do temp DBs or image layers retain production-derived data? |
| **Recorded HTTP HAR** | Cookies/tokens/bodies and vendor traces; scrub via verified method. |
| **CI reports/logs** | Expected/actual assertion diffs can leak raw PII even when passing. |

### Proper Test Workflow

Use **two synthetic tenants**, representative classification tiers, distinct record classes, and **deletion/hold cases**. Test copies still need TTLs/cleanup and network isolation; fake data paired with real credentials still triggers side effects.

### Never Use Full Production Clones to "Test Masking"

Prefer **approved synthetic ground truth** or scoped, transformed, reviewed datasets when synthetic data falls short. Document **data scope and test purpose**, never assuming masking yields true anonymity.

## 25. SaaS, Vendors, and Subprocessors: Counts Must Include Onward Copies

SaaS integrations ingest **CSV syncs, webhooks, API payloads, feature telemetry, and AI prompts**, retaining backups outside direct engineering visibility.

### Mandatory Questions

1. Which **fields/categories/tenants/purposes** does the vendor receive, at what frequency and volume?
2. Which modules run: core product, analytics, AI add-ons, support exports, remote support?
3. Where do the vendor and subprocessors operate, including **cross-region processing/backups/remote access**?
4. Can they **delete, correct, export, restrict, and suppress restored data** per record class?
5. Which retention, backup, valid hold, and contractual rules apply?
6. Which **evidence tier** exists: observed API state, provider-reported completion, attestation, or independent audit?
7. What **retained copies and authorized evidence** remain post-offboarding?
8. Are event-driven reviews triggered whenever **vendors add features or subprocessors**?

### Provider-Reported Differs From Verified Physical Erasure

Never infer from a `"delete request accepted"` response or email confirmation that all media, backups, and subprocessors are physically wiped. Document **scope, assurance grade, and limitations**, enforcing **restrictions/contract reviews** while pending.

### Minimal Vendor Copies Require Source-Side Scoping

A vendor needing only a **ticket-scoped contact relay token** should never receive a full `CustomerEntity`. Enforce **field allowlists and purpose-bound access at the source** rather than shipping everything and hoping the vendor trims unused fields.

## 26. IAM, Encryption, and Keys Do Not Replace Minimization

An encrypted, access-controlled copy can still be an **excess copy** lacking valid purpose. Conversely, every lawfully retained copy still requires **decryption, read, export, and restore protections**.

| Control | Production Checklist |
| --- | --- |
| **IAM/service principals** | Least privilege, tenant/action/data class bounds, JIT where appropriate. |
| **Read replicas** | Never grant universal read-all just because access is read-only. |
| **Object access** | Bucket/version/private link/presigned URL rules and export alerts. |
| **KMS/decryption** | Per-copy/role/region key grants, secret versioning, key custody. |
| **Recovery rights** | Separate backup admins from app readers; audited restore approvals. |
| **SaaS OAuth** | Purpose-scoped API grants, module limits, refresh token revocation. |
| **CI/QA** | Zero live production credentials, routes, or uncapped egress. |
| **Metadata registries** | Protect `copyRef`/`subjectRef`/capability pointers from unauthorized linkage. |

### Crypto-Erasure Boundaries

Never destroy a shared KMS key to "erase" one subject if that key protects **valid held records, backup recovery chains, or unrelated lawful copies**. Crypto-erasure claims require verified **key scope, destruction state, absence of plaintext alternatives, and provider guarantees**.

### Propagate Permissions Downstream

Copies rarely inherit source **row-level security** automatically. Test actor/tenant/purpose rules directly at the **actual sink**; never declare PASS solely because the primary DB enforces RLS.

## 27. Deleting Copies Must Not Destroy Auditability

When disposing of raw data copies, retain **minimal metadata** proving what decision was executed within authorized scope.

### Sample Evidence Metadata

~~~text
dispositionRef
copyRef / copyVersionRef / sourceLineageRef
dataCategoryRefs / recordClassRefs (not raw values)
decisionRef / approvalRef / holdReviewRef
operationType / affectedScopeRef / expectedCountBucket
observedState / assuranceMethod / verifiedAt
providerReceiptRef / evidenceRef / reviewerRef
limitations / followUpDueAt
~~~

### Audit Metadata Also Requires Governance

Opaque IDs remain linkable; apply separate retention and reader controls. Never store raw customer profiles inside audit records to prove deletion, and never paste secret screenshots onto project dashboards.

### "Missing Proof" Is Not "Not Done"

A copy may already be disposed yet lack collected evidence—report **`UNVERIFIED`/`RECONCILIATION_REQUIRED`**. Conversely, a deletion API returning HTTP 202 indicates **queued async processing**, not confirmed physical absence.

## 28. Overlap and Deduplication Analysis: Avoiding Copy Counting Errors

Providers frequently maintain multiple physical replicas for **one logical dataset**, and a single logical copy can span many object versions. Metrics must declare exact counting grain.

| Grain | Example | Purpose |
| --- | --- | --- |
| **Logical `copyRef`** | QA full clone | Governance necessity/owner. |
| **Physical `artifact/versionRef`** | S3 object version, volume snapshot | Disposition completeness. |
| **Data `flowRef`** | CRM → support SaaS | Recipient and purpose authorization. |
| **`ConsumerRef`** | BI notebook / service account | Access scope. |
| **Data category / record class** | `CONTACT`, `INVOICE` | Retention/hold/label constraints. |
| **Disposal `taskRef`** | Delete 100 chosen object versions | Operational progress, not unique copy count. |

### Many-to-Many Non-Additivity

One backup can store both **`CONTACT`** and **`INVOICE`** data. A category breakdown reports 1 CONTACT + 1 INVOICE while **grand total logical `copyRef` = 1**. Never sum overlapping category buckets into a grand total.

### One Logical Copy Can Hold Millions of Objects

Counting one logical `copyRef` without tracking **physical versions, volume, population, and scope** hides real exposure. Present **logical counts + artifact/volume exposure + verified dispositions**, declaring the exact grain of each metric.

## 29. Snapshot Counts, New Copies, and Exposure Over Time

**Stock** and **flow** metrics answer different operational questions:

| Metric | Definition |
| --- | --- |
| **Active logical copies at T** | `DISTINCT copyRef` holding usable/retained data at T per inventory. |
| **New copies in period P** | `DISTINCT` newly created in P, separating retries/versions. |
| **Copies disposed in P** | `DISTINCT copyRefs` verified disposed within scope during P. |
| **Unnecessary active copies at T** | `DISTINCT` active copies lacking necessity/approval or past policy. |
| **Copy-days** | Total active durations across copies in period (per 24h day). |
| **Sensitive byte-days** | Sensitive copy size × active duration; requires compression/version semantics. |
| **Unknown copy count** | Known gaps: artifacts lacking owner/lineage/retention. |
| **Restore suppression tested rate** | Approved recovery paths tested against current decisions. |

### Concrete Example

A copy created yesterday and deleted today will **not appear in an end-of-period snapshot**, yet still counts toward **new copies** and **copy-days** for that period. Never evaluate exposure using end-of-period snapshots alone.

### Never Accept Every Copy Using Byte-Days Alone

Byte-days depend on compression, deduplication, and vendor storage accounting, distorting comparisons between videos and DB dumps. Evaluate **necessity, data sensitivity, audience, access, and lifecycle** alongside volume.

## 30. Migrations, Rollouts, and Feature Releases Spawn New Copies

Any release adding **SaaS, AI, analytics, or CDC** typically creates new copy paths. "Data copies minimized" must operate as a **go-live gate and continuous audit**, not a one-time signed PDF.

### Release / Change Triggers

- New field/category, nested JSON key, or document upload type.
- New event schema/consumer group, CDC before-image, or DLQ store.
- New Redis cache, search index, vector store, or AI evaluation trace.
- New log/APM SDK, client wiretap, or diagnostic capture.
- New vendor/subprocessor, region, or SaaS feature toggle.
- Schema migrations, temporary staging, or QA refreshes.
- Updates to record-class retention, holds, deletion, or restore rules.
- New backup tooling, cross-account replication, or key topology.
- New export tools, dashboard shares, notebooks, or offline mobile stores.

### Before / After Diff

Compare **data-flow graphs, copy counts, fieldsets, purposes, recipients, regions, retention, permissions, and current decision propagation** pre- and post-change. If a new copy path lacks an owner or policy, **`BLOCK`/`RESTRICT_AND_REVIEW`** per risk gate rather than letting features open egress first and update catalogs later.

## 31. Production Acceptance Gates: Conditions for "Data Copies Minimized"

An actionable checklist tracks **`gateRef`, scope, verifier, status, evidence, and failure handling**. Below is a **sample acceptance matrix**; organizations must map role names and risk thresholds to internal policy.

| Gate | PASS Criterion | On FAIL / UNKNOWN |
| --- | --- | --- |
| **G01 – Copy discovery** | Source-to-sink graph, artifacts/versions/owners complete per defined coverage | Restrict unknown sensitive flows, assign discovery backlog. |
| **G02 – Classification** | Effective labels/record classes match content across all in-scope copies | Restricted fallback and owner review. |
| **G03 – Purpose necessity** | Every copy holds approved purpose/recovery/hold justification and minimal fieldset | Halt new unneeded capture; remediate. |
| **G04 – Recipient / region** | Vendors, subprocessors, locations, and transfer rules reviewed | Block unapproved egress/change. |
| **G05 – Lifecycle / retention** | Triggers, valid holds, expiry/review, and per-copy dispositions mapped | Ban blanket purge; quarantine pending rulings. |
| **G06 – Least privilege** | Read/export/restore/decrypt grants match actor/tenant/purpose | Tighten grants and run negative tests. |
| **G07 – Telemetry / test** | No unneeded raw payloads; QA/CI synthetic or approved transforms | Fix source logging, restrict/purge test clones. |
| **G08 – Copy reconciliation** | Active logical/physical copies match observed infrastructure as of T | Investigate missing, duplicate, or orphan artifacts. |
| **G09 – Deletion / correction** | Current decisions propagate to serving/derived copies; no-resurrection passes | Fence stale writers/replays, reconcile pre-serving. |
| **G10 – Backup / restore** | Recovery needs approved; chains valid; isolated restores honor current policy | Never blindly delete or expose backups. |
| **G11 – Vendor evidence** | Provider proof states exact scope, freshness, and limits | Partial/attested/unknown with assigned owner. |
| **G12 – Closure** | Sign-off recorded with exceptions, limitations, and active monitoring | Do not report complete. |

### Never Turn N/A Into a Hidden Exception

G07 is N/A only for systems proven via inventory to carry **zero telemetry/test copies**, never because APM API credentials haven't been connected yet. Every N/A requires explicit **`reasonRef` and `evidenceRef`**.

### Risk-Based Gating

Gaps such as **unknown external raw CONTACT egress or failed cross-tenant authorization** may act as hard **release blockers** per policy, whereas a vendor backup under approved retention with provider attestation might receive **`PASS_WITH_LIMITATIONS`** under proper authority. Never invent a universal cutoff for every organization.

## 32. Ownership and Separation of Duties

"Data copies minimized" requires **multi-party verification**, because one service developer cannot independently certify vendor internal backups, legal hold validity, or KMS decryption boundaries.

| Role | Specific Responsibility |
| --- | --- |
| **Product / data owner** | Purpose necessity, field/record populations, approved consumers. |
| **Security / privacy** | Classification, threat models, actor/recipient/cross-tenant controls, exceptions. |
| **Records / legal governance** | Retention, valid holds, deletion/correction applicability, audit obligations. |
| **Platform / DB / backup owner** | Replicas, PITR, DR requirements, encryption/restore evidence. |
| **Data engineering** | CDC, ETL staging, warehouses/read models, copied fields and sinks. |
| **SRE / observability** | Logs/APM/traces, egress/recipients, masking, lifecycle, metric coverage. |
| **App / QA owner** | Test data provenance, CI artifacts, negative tests, synthetic fixtures. |
| **Vendor / procurement owner** | SaaS features, subprocessors, regions, retention/deletion claims. |
| **Release approver / risk owner** | Gate sign-off, timebound exceptions, residual risks, follow-ups. |

### Never Self-Approve High-Risk Results

The team executing purges should not be the **sole party** certifying safe scope and valid holds. Apply **approval authority and independent verification** matched to risk; never assume DB admins automatically grasp all record-class obligations.

### Reporting Structure

Every gate records **`ownerRef`, `reviewerRef`, `evidenceRefs`, `policyVersion`, `asOf`, `state`, `limitations`, `remediationRef`, and `dueAt`**. Reviewer tiers are determined by governance rather than a fixed universal headcount.

## 33. KPIs and Formulas: Justified Copy Ratio and Outstanding Copies

Define sets at time \(T\): \(C_T\) is **active logical copies discovered within scope**; \(J_T\subseteq C_T\) is copies with **approved and verified necessity, owner, purpose, and lifecycle**; \(U_T\subseteq C_T\) is copies lacking justification or out of policy. **`UNKNOWN`/`UNVERIFIED`** states must be reported separately.

\[
\mathrm{VerifiedJustifiedCopyCoverage}(T)=\frac{|J_T|}{|C_T|}
\]

When \(|C_T|=0\), report **N/A**, never 100%. Denominators must not claim "enterprise-wide" when mobile, vendor, or CI copies remain uninventoried.

\[
\mathrm{UnnecessaryCopyCount}(T)=|\{c\in C_T:\mathrm{UnneededOrOutOfPolicy}(c,T)\}|
\]

For period \(P=[P_0,P_1)\), **copy-days** is:

\[
\mathrm{CopyDays}(P)=\sum_{c\in C}
\frac{\mathrm{Duration}(\mathrm{ActiveIntervals}(c)\cap P)}{24\ \mathrm{hours}}
\]

### Quantitative Example

12 copies are discovered: **7 verified justified**, **2 justified with stale evidence**, **1 out-of-purpose**, **1 expired staging**, and **1 unknown vendor**. Defining \(J\) strictly as **verified with current controls** yields **verified justified coverage = 7/12 ≈ 58.3%**. Never report 9/12 verified merely because two have old approval paperwork; track **9 nominally justified** as a distinct metric instead.

### Risk Breadth and Denominators

One raw export containing millions of `CONTACT` records outweighs multiple synthetic test copies. Report **counts by sensitivity/tier/recipient, affected volume/population buckets, copy-days, unknown copies, and access violations** alongside raw counts. Any weighting model requires an **approved risk-model version** and documented limits; never pretend score 10 is literally twice the risk of score 5.

## 34. YAML Checklist Contract: Applying Across Services, Policies, and Copy Types

This **policy-as-data** example shows how to codify pre-go-live expectations; it does **not auto-execute** inside Spring Boot, Kubernetes, PostgreSQL, clouds, or SaaS apps.

~~~yaml
productionCopyMinimizationChecklist:
  contractRef: PRODUCTION_COPIES_MINIMIZED
  version: "5.0"
  serviceRef: commerce-customer-platform
  environmentRef: production
  approvalState: APPROVED
  moduleRef: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owners:
    data: product_data_owner
    security: security_privacy_reviewer
    platformBackup: platform_recovery_owner
    recordsRetention: records_governance
    integrationVendor: vendor_data_owner

  registries:
    dataInventory: ASSET_COPY_CATALOG
    lineage: SOURCE_TO_SINK_COPY_GRAPH
    fieldLabels: CLASSIFICATION_REGISTRY
    purposes: APPROVED_PROCESSING_PURPOSES
    recipients: VENDOR_AND_SUBPROCESSOR_REGISTRY
    retentionAndHolds: RECORD_LIFECYCLE_DECISION_REGISTRY
    subjectDecisions: CURRENT_DELETION_CORRECTION_LEDGER
    backupRecovery: RPO_RTO_AND_BACKUP_CHAIN_CATALOG
    access: IAM_AND_KMS_GRANT_INVENTORY
    evidence: CONTROL_ASSURANCE_REGISTRY

  enumeration:
    canonicalLogicalKey: copyRef
    physicalKey: artifactVersionRef
    requireParentLineageAndSourceGeneration: true
    requireAsOfTimestampAndInventoryVersion: true
    requireUnknownAndUndiscoveredCoverageAccounting: true
    discoverySources:
      - database_primary_read_replicas_history
      - object_versions_and_cloud_replication
      - backup_wal_pitr_and_dr
      - cdc_topics_dlq_and_retry
      - cache_cdn_mobile_storage
      - search_ocr_vector_and_ai_derivatives
      - analytics_staging_exports_and_notebooks
      - logs_traces_apm_siem_error_tracking
      - qa_ci_screenshots_and_test_snapshots
      - saas_vendors_subprocessors

  perCopyDecision:
    requirePurposeOrRecoveryOrValidHold: true
    requireDataOwnerAndRecipient: true
    requireMinimalFieldsetPopulationPrecision: true
    requireClassificationAndRecordClassMapping: true
    requireRetentionTriggerAndHoldReview: true
    requireAccessRegionAndKmsScope: true
    requireDisposalOrReassessmentTrigger: true
    noUnapprovedSecondaryUse: true
    unknownAction: RESTRICT_AND_REVIEW

  mandatoryGates:
    G01_COPY_DISCOVERY: REQUIRED
    G02_CLASSIFICATION: REQUIRED
    G03_PURPOSE_NECESSITY: REQUIRED
    G04_RECIPIENT_REGION: REQUIRED
    G05_RETENTION_HOLD: REQUIRED
    G06_LEAST_PRIVILEGE: REQUIRED
    G07_LOG_QA_CONTROLS: REQUIRED
    G08_COPY_RECONCILIATION: REQUIRED
    G09_DELETION_CORRECTION: REQUIRED
    G10_BACKUP_RESTORE: REQUIRED
    G11_VENDOR_EVIDENCE: REQUIRED_IF_APPLICABLE
    G12_REVIEW_SIGNOFF: REQUIRED

  backupAndRecovery:
    requireApprovedRecoveryObjectives: true
    prohibitBlindDeletionOfDependentBackupSegments: true
    requireRestrictedRestoreEnvironment: true
    requireCurrentSubjectDecisionReconciliationBeforeServing: true
    requireRestoreSuppressionSyntheticTests: true

  observabilityAndTests:
    forbidRawRequestResponseAndSecretLoggingByDefault: true
    requireSyntheticCanariesAcrossDiscoverableLogSinks: true
    requireTestDataProvenanceAndCleanup: true
    requirePositiveAndNegativeTenantTests: true
    requireNoResurrectionForStaleCdcAndCacheFills: true
    requireProviderAssuranceLimitations: true

  metrics:
    unit: DISTINCT_LOGICAL_COPY_REFERENCES
    includePhysicalArtifactVersionExposure: true
    zeroDenominator: NOT_APPLICABLE
    prohibitUnknownAsPass: true
    prohibitSummingManyToManyCategoryBreakdowns: true
    showCurrentEvidenceCoverageAndWatermark: true

  signoff:
    requireExplicitGateStatus: true
    requireEvidenceRefAndReviewer: true
    requireScopeOfAssuranceAndLimitations: true
    requireApprovedOwnerForRiskExceptions: true
    doNotReportAllCopiesErasedWithoutEvidence: true

  reReviewTriggers:
    - schema_or_classification_change
    - new_or_changed_vendor_subprocessor_ai_feature
    - additional_cache_cdc_index_or_log_sink
    - backup_restore_policy_or_region_change
    - retention_hold_or_deletion_rule_change
    - new_export_qa_clone_or_migration_job
    - stale_writer_or_resurrection_detected
    - new_unowned_copy_discovered
~~~

### What YAML Alone Does Not Do

**REQUIRED** flags express **expectations**, not automatic runtime enforcement. Real enforcement requires **registries/evidence, asset discovery, CI gates, release approvals, operational controls, and per-copy verification**. Version the YAML and track `effectiveDate`/`as-of` on policy updates rather than rewriting history.

## 35. JSON Manifest: An Auditable Confirmation Artifact

A manifest must record **scope and snapshot timestamp**, never a lone `productionDataMinimized=true` boolean. The synthetic sample below tracks **5 known logical copies** and does not represent real data.

~~~json
{
  "assessmentRef": "copy-minimization-test-004",
  "serviceRef": "commerce-customer-platform",
  "scopeRef": "production-and-connected-processing",
  "asOf": "2026-11-30T09:00:00Z",
  "policyContractRef": "PRODUCTION_COPIES_MINIMIZED@5.0",
  "assetInventoryVersion": "ASSET_COPY_CATALOG@17",
  "subjectDecisionVersion": 19,
  "copyCountGrain": "DISTINCT_LOGICAL_COPY_REF",
  "knownLogicalCopies": 5,
  "unknownOrUnobservedPaths": 1,
  "copyStates": {
    "verifiedNecessary": 2,
    "retainedRestrictedWithApprovedHold": 1,
    "verifiedDisposed": 1,
    "providerAttestedWithLimitations": 1
  },
  "copies": [
    {
      "copyRef": "customer-primary",
      "copyType": "AUTHORITATIVE_SERVING",
      "purposeRef": "CUSTOMER_ACCOUNT_OPERATIONS",
      "necessityState": "VERIFIED_NECESSARY",
      "classificationRef": "CONTACT_CONFIDENTIAL",
      "ownerRef": "data-owner-opaque",
      "evidenceRef": "serving-contract-test-opaque"
    },
    {
      "copyRef": "recovery-backup-01",
      "copyType": "APPROVED_DR",
      "necessityState": "VERIFIED_NECESSARY",
      "dispositionState": "RETAIN_CONTROLLED",
      "evidenceRef": "isolated-restore-test-opaque"
    },
    {
      "copyRef": "invoice-hold-archive",
      "copyType": "RESTRICTED_ARCHIVE",
      "necessityState": "VALID_HOLD",
      "dispositionState": "RETAIN_RESTRICTED",
      "evidenceRef": "hold-review-opaque"
    },
    {
      "copyRef": "migration-staging-export",
      "copyType": "TEMPORARY_RAW_EXPORT",
      "necessityState": "UNNEEDED",
      "dispositionState": "VERIFIED_DISPOSED_IN_SCOPE",
      "evidenceRef": "object-version-check-opaque"
    },
    {
      "copyRef": "support-vendor-copy",
      "copyType": "SAAS_EXTERNAL_PROCESSOR",
      "necessityState": "REVIEWED_WITH_LIMITATIONS",
      "dispositionState": "PROVIDER_ATTESTED",
      "evidenceRef": "provider-receipt-opaque",
      "limitations": [
        "NO_DIRECT_VISIBILITY_INTO_PROVIDER_COLD_BACKUPS"
      ]
    }
  ],
  "gates": {
    "G01_COPY_DISCOVERY": "PARTIAL_VERIFICATION",
    "G02_CLASSIFICATION": "PASS_VERIFIED_IN_SCOPE",
    "G03_PURPOSE_NECESSITY": "PARTIAL_VERIFICATION",
    "G10_BACKUP_RESTORE": "PASS_VERIFIED_IN_SCOPE",
    "G11_VENDOR_EVIDENCE": "PROVIDER_ATTESTED_WITH_LIMITATIONS"
  },
  "overall": "PARTIAL_VERIFICATION",
  "reasonCode": "ONE_UNKNOWN_EXTERNAL_COPY_PATH",
  "followUpOwnerRef": "vendor-integration-owner",
  "nextReviewTriggerRef": "vendor-copy-scope-reconciliation"
}
~~~

### Reading the Manifest

A **`VERIFIED_DISPOSED`** copy keeps its historical audit entry; thus `knownLogicalCopies=5` reflects **evaluated identities**, not "5 active copies as of T." Never fold disposed copies into active counts. Keep **retained under hold** and **provider attested** explicitly separated from `DELETED`.

### Report Footer

Include **metric grain, as-of instant, data watermark, inventory coverage, excluded scopes, verification methods, provider limitations, and reviewer**. If an unknown log sink is discovered later, **reopen/restate** the scope or cut a new version rather than letting an obsolete PASS stand as current truth.

## 36. PostgreSQL: Cataloging Logical Copies, Physical Artifacts, Decisions, and Evidence

The illustrative schema below holds **governance metadata only**—no customer payloads—and **never deletes production data automatically**. Production implementations must add authority/approval versioning, foreign keys to registries, tenant/row security, immutable event histories, and proper concurrency controls.

~~~sql
CREATE SCHEMA IF NOT EXISTS copy_minimization;

CREATE TABLE copy_minimization.assessment (
    assessment_ref           text PRIMARY KEY,
    service_ref              text NOT NULL,
    scope_ref                text NOT NULL,
    checklist_version_ref    text NOT NULL,
    inventory_version_ref    text NOT NULL,
    data_owner_ref           text NOT NULL,
    reviewer_ref             text NOT NULL,
    assessed_at              timestamptz NOT NULL,
    coverage_state           text NOT NULL,
    outcome_state            text NOT NULL
);

CREATE TABLE copy_minimization.logical_copy (
    copy_ref                 text PRIMARY KEY,
    service_ref              text NOT NULL,
    source_asset_ref         text NOT NULL,
    source_generation_ref    text NOT NULL,
    copy_type_ref            text NOT NULL,
    storage_ref              text NOT NULL,
    provider_ref             text NOT NULL,
    environment_ref          text NOT NULL,
    region_ref               text NOT NULL,
    owner_ref                text NOT NULL,
    purpose_ref              text,
    effective_label_ref      text NOT NULL,
    retention_policy_ref     text,
    access_policy_ref        text,
    first_observed_at        timestamptz NOT NULL,
    last_reconciled_at       timestamptz,
    disposed_at              timestamptz,
    current_copy_state       text NOT NULL
);

CREATE TABLE copy_minimization.physical_artifact (
    artifact_version_ref     text PRIMARY KEY,
    copy_ref                 text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    provider_object_ref      text NOT NULL,
    storage_version_ref      text NOT NULL,
    observed_at              timestamptz NOT NULL,
    artifact_state           text NOT NULL,
    disposition_evidence_ref text
);

CREATE TABLE copy_minimization.copy_lineage (
    parent_copy_ref          text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    child_copy_ref           text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    data_flow_ref            text NOT NULL,
    purpose_ref              text NOT NULL,
    recipient_ref            text NOT NULL,
    PRIMARY KEY (parent_copy_ref, child_copy_ref, data_flow_ref)
);

CREATE TABLE copy_minimization.copy_category (
    copy_ref                 text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    data_category_ref        text NOT NULL,
    record_class_ref         text NOT NULL,
    PRIMARY KEY (copy_ref, data_category_ref, record_class_ref)
);

CREATE TABLE copy_minimization.copy_decision (
    decision_ref             text PRIMARY KEY,
    copy_ref                 text NOT NULL
        REFERENCES copy_minimization.logical_copy(copy_ref),
    decision_version         bigint NOT NULL,
    necessity_state          text NOT NULL,
    disposition_action_ref   text NOT NULL,
    retention_trigger_ref    text,
    hold_decision_ref        text,
    approval_ref             text NOT NULL,
    approved_by_ref          text NOT NULL,
    effective_at             timestamptz NOT NULL,
    review_due_at            timestamptz,
    UNIQUE (copy_ref, decision_version)
);

CREATE TABLE copy_minimization.copy_verification (
    verification_ref         text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES copy_minimization.copy_decision(decision_ref),
    verification_type_ref    text NOT NULL,
    method_ref               text NOT NULL,
    evidence_ref             text NOT NULL,
    assurance_state          text NOT NULL,
    verified_scope_ref       text NOT NULL,
    verified_at              timestamptz NOT NULL
);

CREATE TABLE copy_minimization.gate_result (
    assessment_ref           text NOT NULL
        REFERENCES copy_minimization.assessment(assessment_ref),
    gate_ref                 text NOT NULL,
    gate_state               text NOT NULL,
    reviewer_ref             text NOT NULL,
    evidence_ref             text,
    reason_code              text,
    verified_at              timestamptz,
    PRIMARY KEY (assessment_ref, gate_ref)
);
~~~

### Scope With Mixed Records

A single backup can hold **multiple record classes and holds**; `copy_category` models the many-to-many join, yet production also needs `scopeRef` for field/record-level rulings. Never let one hold row blanket every copy, and never assume each logical copy follows a single uniform policy.

### Never Treat Current State as Historical Truth

To reconstruct last month's report after a copy was disposed today, maintain **append-only events or effective-dated transitions**. `current_copy_state` is merely a current projection. This illustrative schema lacks full temporal history; production systems must add it.

## 37. SQL: Inventory Gaps, Unneeded Copies, and Missing Proofs

These queries are **read-only against governance metadata**. They must never be used alone to claim all physical copies were deleted.

~~~sql
-- Snapshot of logical copies currently present per current projection.
SELECT COUNT(DISTINCT copy_ref) AS active_known_logical_copies
FROM copy_minimization.logical_copy
WHERE current_copy_state IN (
    'ACTIVE', 'RETAIN_RESTRICTED', 'QUARANTINED',
    'PENDING_DISPOSITION', 'UNKNOWN'
);

-- Copies lacking defined owner, label, purpose, or lifecycle.
SELECT
    copy_ref, copy_type_ref, storage_ref,
    owner_ref, purpose_ref, retention_policy_ref
FROM copy_minimization.logical_copy
WHERE owner_ref = 'UNKNOWN'
   OR effective_label_ref = 'UNKNOWN'
   OR purpose_ref IS NULL
   OR retention_policy_ref IS NULL;

-- Latest decision by version per copy (current projection only).
WITH latest_decision AS (
    SELECT DISTINCT ON (copy_ref)
        copy_ref, decision_ref, necessity_state,
        disposition_action_ref, hold_decision_ref,
        approval_ref, review_due_at
    FROM copy_minimization.copy_decision
    ORDER BY copy_ref, decision_version DESC
)
SELECT
    c.copy_ref, c.copy_type_ref, c.current_copy_state,
    d.necessity_state, d.disposition_action_ref, d.review_due_at
FROM copy_minimization.logical_copy AS c
LEFT JOIN latest_decision AS d ON d.copy_ref = c.copy_ref
WHERE d.decision_ref IS NULL
   OR d.necessity_state IN ('UNNECESSARY', 'UNKNOWN')
   OR (d.review_due_at < :as_of
       AND c.current_copy_state <> 'VERIFIED_DISPOSED');

-- Physical artifacts lacking sufficient disposition proof.
SELECT
    a.copy_ref, a.artifact_version_ref,
    a.storage_version_ref, a.artifact_state
FROM copy_minimization.physical_artifact AS a
WHERE a.artifact_state IN (
    'UNKNOWN', 'PENDING_DISPOSITION', 'PROVIDER_ACCEPTED'
)
   OR (
     a.artifact_state = 'VERIFIED_DISPOSED'
     AND a.disposition_evidence_ref IS NULL
   );

-- Decisions lacking scoped verification.
SELECT
    d.decision_ref, d.copy_ref, d.necessity_state,
    d.disposition_action_ref
FROM copy_minimization.copy_decision AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM copy_minimization.copy_verification AS v
    WHERE v.decision_ref = d.decision_ref
      AND v.assurance_state = 'VERIFIED_IN_SCOPE'
);
~~~

### Important Limitation: Stale Decisions

`latest_decision` picks the **highest version number** without checking **effective timestamps, authority, or hold changes**, serving strictly as a **candidate inventory query**. Production needs **signed authoritative effective decisions as of `asOf`**, event timelines, and active hold policies; never trigger purges solely from this query.

### Grouped Counts Must Not Be Summed Blindly

~~~sql
-- A multi-category logical copy appears in multiple groups.
SELECT
    data_category_ref,
    COUNT(DISTINCT copy_ref) AS copies_in_category
FROM copy_minimization.copy_category
GROUP BY data_category_ref
ORDER BY copies_in_category DESC;

-- Grand total of logical copyRefs requires a separate query.
SELECT COUNT(DISTINCT copy_ref) AS known_logical_copies
FROM copy_minimization.logical_copy;
~~~

### Independent Discovery Sources Remain Mandatory

Copies absent from `logical_copy` are invisible to these SQL queries. Reconcile **actual provider/infrastructure inventories** against governance registries and publish **unknown source counts/coverage** on dashboards. `COUNT=0` findings never equal PASS.

## 38. Pseudocode: Per-Copy Minimization Decisions With Fail-Safe Guards

The illustrative logic below never runs `DELETE` directly. It emits a **reviewed plan**, which still requires explicit approvals, current decision checks, action-specific verification, and incident/error handling.

~~~text
function assessProductionCopies(serviceRef, actor, asOf):
    assert trustedAuthorization.canReviewCopies(actor, serviceRef)
    scope = approvedAssessmentScope(serviceRef, asOf)
    inventory = discoverAndReconcileCopies(scope)

    if inventory.hasUnobservedCriticalSink or
       inventory.hasUnknownSensitiveCopy:
        openCoverageFindings(inventory)
        doNotMarkChecklistPass()

    for copy in inventory.knownCopies:
        lineage = trustedLineageRegistry.get(copy.copyRef)
        labels = trustedClassification.currentFor(copy, asOf)
        lifecycle = trustedLifecycle.currentFor(copy, asOf)
        approvedUses = trustedPurposeRegistry.forCopy(copy, asOf)
        access = trustedAccessVerifier.forCopy(copy, asOf)
        currentSubjectDecisions = trustedSubjectLedger.forScope(copy, asOf)

        if anyMandatoryFieldUnknown(copy, lineage, labels, lifecycle):
            restrictCopyAndOpenOwnerReview(copy)
            continue

        if lifecycle.hasValidHoldForEntireReviewedScope:
            recordDecision(copy, "RETAIN_RESTRICTED_HOLD",
                           lifecycle.holdDecisionRef)
            requireRestrictedAccessVerification(copy)
            continue

        if lifecycle.hasPartialHold:
            segregateRecordClassesAndReplan(copy)
            continue

        if copy.requiredForApprovedRecovery and
           recoveryObjectivesNeedThisExactCopy(copy):
            recordDecision(copy, "RETAIN_CONTROLLED_RECOVERY")
            requireIsolatedRestoreAndCurrentDecisionReconciliation(copy)
            continue

        if approvedUses.isEmpty or
           copy.containsUnapprovedFieldsOrRecipients(approvedUses):
            recordDecision(copy, "PURGE_OR_MINIMIZE_PENDING_APPROVAL")
            restrictUnapprovedReadAndEgress(copy)
            continue

        if not access.correctlyScoped or
           not currentSubjectDecisions.propagationVerified:
            recordDecision(copy, "REMEDIATE_BEFORE_PASS")
            continue

        recordDecision(copy, "JUSTIFIED_AND_VERIFIED_IN_SCOPE")

    return checklistReportWithEvidenceAndUnknowns(inventory)
~~~

### Never Substitute If-Order for Record-Class Policy

If one object holds both a **held invoice** and an **unneeded contact**, never mark the whole object `"RETAIN forever"` because of one hold. Enforce **scoped segregation, approved archives, and reassessment**; the flat `if` chain above teaches logic rather than resolving mixed-row conflicts.

### Gate Quality Before Computing Percentages

Compute verified justified coverage strictly against a defined **known active copy population**; surface **unknowns** explicitly and never treat N/A or UNKNOWN as zero. Any destructive execution must **recheck current holds/decisions immediately pre-execution** to prevent retention races.

## 39. Java 17: Pure Decision Model for Per-Copy Checklists

The goal is **separating governance decisions from actual deletion execution**. The Java model below never touches databases, object stores, KMS, or SaaS APIs; booleans must originate from **trusted evidence services**, never client inputs.

~~~java
package com.example.dataprotection.copycheck;

import java.util.Objects;

enum CopyDecisionType {
    REVIEW_UNKNOWN,
    SEGREGATE_MIXED_HOLD,
    RETAIN_RESTRICTED_HOLD,
    RETAIN_RECOVERY_CONTROLLED,
    DISPOSE_ELIGIBLE_PENDING_APPROVAL,
    MINIMIZE_FIELDSET,
    REMEDIATE_ACCESS_OR_LIFECYCLE,
    VERIFIED_NECESSARY_IN_SCOPE
}

record CopyAssessmentInput(
    String copyRef,
    boolean inventoryCompleteForCopy,
    boolean classificationVerified,
    boolean lifecycleVerified,
    boolean hasPartialHold,
    boolean hasValidWholeScopeHold,
    boolean requiredForApprovedRecovery,
    boolean neededForApprovedPurpose,
    boolean fieldsMinimized,
    boolean accessVerified,
    boolean deletionAndCorrectionPropagationVerified
) {
    CopyAssessmentInput {
        Objects.requireNonNull(copyRef);
        if (copyRef.isBlank()) {
            throw new IllegalArgumentException("copyRef required");
        }
    }
}

record CopyAssessmentResult(
    String copyRef, CopyDecisionType decision
) {}

final class ProductionCopyMinimizer {
    private ProductionCopyMinimizer() {}

    static CopyAssessmentResult assess(CopyAssessmentInput input) {
        Objects.requireNonNull(input);
        CopyDecisionType outcome;

        if (!input.inventoryCompleteForCopy()
            || !input.classificationVerified()
            || !input.lifecycleVerified()) {
            outcome = CopyDecisionType.REVIEW_UNKNOWN;
        } else if (input.hasPartialHold()) {
            outcome = CopyDecisionType.SEGREGATE_MIXED_HOLD;
        } else if (input.hasValidWholeScopeHold()) {
            outcome = CopyDecisionType.RETAIN_RESTRICTED_HOLD;
        } else if (input.requiredForApprovedRecovery()) {
            outcome = CopyDecisionType.RETAIN_RECOVERY_CONTROLLED;
        } else if (!input.neededForApprovedPurpose()) {
            outcome = CopyDecisionType.DISPOSE_ELIGIBLE_PENDING_APPROVAL;
        } else if (!input.fieldsMinimized()) {
            outcome = CopyDecisionType.MINIMIZE_FIELDSET;
        } else if (!input.accessVerified()
                   || !input.deletionAndCorrectionPropagationVerified()) {
            outcome = CopyDecisionType.REMEDIATE_ACCESS_OR_LIFECYCLE;
        } else {
            outcome = CopyDecisionType.VERIFIED_NECESSARY_IN_SCOPE;
        }

        return new CopyAssessmentResult(input.copyRef(), outcome);
    }
}
~~~

### Never Confuse Decision With Approval

`DISPOSE_ELIGIBLE_PENDING_APPROVAL` **does not execute deletion**. `RETAIN_RECOVERY_CONTROLLED` is a **necessity classification**, not a PASS if IAM/restore rules are broken. `RETAIN_RESTRICTED_HOLD` also demands separate verification of **scope, hold authority, and restricted access** prior to sign-off.

### What the Model Omits

It does not model **field-level holds, nested copies, real S3 versions, vendor backups, copy lineage races, active policy versions, or physical destruction proofs**. Production systems require **scoped record-class rulings, trusted IAM, transactions/audits, explicit authorizations, and provider-specific verification**.

## 40. JUnit 5: Tests Preventing Wrongful Deletion and Unneeded Copy Retention

These tests exercise the Section 39 model, confirming **precedence for holds, approved DR, unknowns, and minimization**. They are educational examples **not executed in the workspace**; passing unit tests never proves production copies were disposed.

~~~java
package com.example.dataprotection.copycheck;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductionCopyMinimizerTest {
    private CopyAssessmentInput fixture(
        boolean known,
        boolean partialHold,
        boolean validHold,
        boolean recovery,
        boolean needed,
        boolean minimized,
        boolean access,
        boolean propagation
    ) {
        return new CopyAssessmentInput(
            "synthetic-copy-opaque-1",
            known, known, known,
            partialHold, validHold,
            recovery, needed, minimized, access, propagation
        );
    }

    @Test
    void unknownClassificationNeverAutomaticallyPurges() {
        var result = ProductionCopyMinimizer.assess(
            fixture(false, false, false, false, false, false, false, false)
        );
        assertEquals(CopyDecisionType.REVIEW_UNKNOWN, result.decision());
    }

    @Test
    void partialHoldRequiresSegregationNotBlanketDeletionOrRetention() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, true, false, false, false, false, true, true)
        );
        assertEquals(
            CopyDecisionType.SEGREGATE_MIXED_HOLD, result.decision()
        );
    }

    @Test
    void validWholeScopeHoldPreventsPurge() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, true, false, false, false, true, true)
        );
        assertEquals(
            CopyDecisionType.RETAIN_RESTRICTED_HOLD, result.decision()
        );
    }

    @Test
    void approvedRecoveryCopyIsPreservedForRestrictedRecovery() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, true, false, false, true, true)
        );
        assertEquals(
            CopyDecisionType.RETAIN_RECOVERY_CONTROLLED, result.decision()
        );
    }

    @Test
    void unneededCopyIsOnlyCandidateForApprovedDisposition() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, false, false, true, true, true)
        );
        assertEquals(
            CopyDecisionType.DISPOSE_ELIGIBLE_PENDING_APPROVAL,
            result.decision()
        );
    }

    @Test
    void necessaryCopyWithExcessFieldsNeedsMinimization() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, false, true, false, true, true)
        );
        assertEquals(CopyDecisionType.MINIMIZE_FIELDSET, result.decision());
    }

    @Test
    void missingCurrentDeletionPropagationBlocksPass() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, false, true, true, true, false)
        );
        assertEquals(
            CopyDecisionType.REMEDIATE_ACCESS_OR_LIFECYCLE,
            result.decision()
        );
    }

    @Test
    void necessaryMinimizedAndVerifiedCopyPassesLocalDecision() {
        var result = ProductionCopyMinimizer.assess(
            fixture(true, false, false, false, true, true, true, true)
        );
        assertEquals(
            CopyDecisionType.VERIFIED_NECESSARY_IN_SCOPE,
            result.decision()
        );
    }
}
~~~

### Failure Modes Requiring Tests Beyond Pure Functions

Test that **tenant B remains intact during tenant A cleanup**, copies spawned between inventory and purge are handled, stale hold rulings are rejected, shared backup keys are protected, invalid vendor states fail closed, stale Kafka events are blocked, and restores pre-dating deletion are reconciled. Write **integration/system tests using fake tenants and synthetic markers**—never run destructive commands from documentation directly in production.

### Never Equate One Passing Copy With System-Wide PASS

Copy inputs may omit **unknown log sinks or SaaS add-ons**. Aggregators must check **inventory completeness and gate coverage** prior to issuing an overall PASS.

## 41. CI/CD Gates and Re-Evaluation When New Copies Emerge

~~~mermaid
flowchart TD
  A["New release or scheduled production review"] --> B["Enumerate data flows and copies"]
  B --> C["Compare trusted inventory and observed sinks"]
  C --> D{"Unknown sensitive path or missing owner?"}
  D -->|Yes| Q["Restrict or block; assign discovery owner"]
  D -->|No| E["Classification and purpose / necessity review"]
  E --> F["Retention, hold, backup and access checks"]
  F --> G{"Excess copy or unauthorized data flow?"}
  G -->|Yes| H["Plan scoped minimization or disposition"]
  H --> I["Owner approval and safe operation"]
  I --> J["Per-copy verification and evidence"]
  G -->|No| J
  J --> K["Negative tenant, no-resurrection and isolated restore tests"]
  K --> L{"All mandatory gates and coverage met?"}
  L -->|No| Q
  L -->|Yes| M["Sign off in verified scope and note limits"]
  M --> N["Monitor new copies, versions, vendors and drift"]
  N -->|New source or policy change| B
  Q --> O["Remediate / approve restricted exception / retest"]
  O --> C
~~~

### CI and Production Play Distinct Roles

CI verifies **schemas, allowed fields, banned body logging, migration manifests, known sinks, and synthetic tests**. Yet copies emerging purely in production—such as **SaaS backups, cloud object versions, and offline client caches**—require **runtime discovery/assurance**; green CI cannot certify the full estate.

### Trigger Event-Driven Re-Reviews

Whenever **a new backup is configured, an AI add-on activates, topics/consumers are added, retention/holds change, or an unknown raw export surfaces**, transition the assessment back to **`REVIEW_REQUIRED`** per policy. Never keep a static permanent `PASS` after the graph mutates.

## 42. E2E Test Matrix for "Data Copies Minimized"

| Scenario | Expected Outcome |
| --- | --- |
| Primary DB and approved HA replica | Both kept under recovery/availability purposes and controls. |
| Replica has zero remaining consumers/failover roles | Necessity review rather than retaining indefinitely. |
| Backup uses full + WAL/PITR chain | Never delete intermediate links breaking recoverability. |
| Backup expired under approved lifecycle, zero holds | Scoped provider disposition and evidence. |
| Backup predating subject deletion restored | Current deletion ledger applied before serving. |
| Backup holds held invoice and purgeable contact | No blanket delete; scope, segregate, restrict. |
| Shared KMS key spans held and purgeable records | No single-subject crypto-shredding. |
| Backup stored in unapproved region | Residency/access review; fails gate. |
| New snapshot appears after checklist PASS | Reopen assessment/inventory. |
| S3 current object deleted, old versions linger | Physical artifact checklist incomplete. |
| Incomplete multipart upload holds raw PII | Orphan parts inventoried/disposed per policy. |
| Signed URL stays downloadable post-revocation | Capability invalidation/expiry check. |
| Data transfer generates failed-rows CSV | Register staging copy and lifecycle. |
| ETL copy needs only `orderRef`/status | Raw customer profile flagged as excess fields. |
| Warehouse raw table exists lacking purpose | Restrict/purge eligibility review. |
| Aggregate contains a one-subject cell | Privacy inference review; never auto-anonymous. |
| BI user downloads full customer CSV | New recipient/downloaded copy governed. |
| Notebook retains production snapshot | Discover owner, provenance, access, disposition. |
| CDC emits full before-image | Narrow contract + retention/replay controls. |
| DLQ stores raw ticket free text | Restricted copy with retention/hold, zero raw logging. |
| Kafka v2 replayed after deletion decision v7 | No-resurrection; stale event rejected/quarantined. |
| Legacy producer restarts post-cutover | Fence stale writer/identity/egress. |
| Redis caches full `CustomerEntity` | Replace with minimal purpose-scoped DTO. |
| Redis invalidation followed by stale refill | Reconciliation blocks old content. |
| CDN caches private response publicly | Cross-tenant/access negative FAIL. |
| Browser/mobile offline cache lingers post-logout | Review local policy/sync/capabilities and limits. |
| Search index stores unneeded `identityDocumentRef` | Field minimization and reindex. |
| Deleted ticket persists in OCR preview | Derived-copy deletion propagation FAIL. |
| Vector chunks stem from restricted doc | Source ACL/tenant scope/retrieval checks. |
| AI summary reconstructs redacted ID | Content/linkability and provider review. |
| APM captures full HTTP request body | Source logging failure despite masked UI. |
| Hibernate bind `TRACE` logs `contactEmail` | Diagnostics copy; disable/scrub as approved. |
| CI JUnit report prints production PII | Test-data/CI artifact gate FAIL. |
| QA clone holds production read-all role | Restrict/dispose or obtain reviewed exception. |
| Synthetic fixture calls live production webhook | Network/side-effect control FAIL. |
| Vendor received fields exceeding ticket need | Unapproved sharing; minimize/contain. |
| SaaS AI add-on creates new recipient | Fresh data-flow check pre-enablement. |
| Provider DELETE returns Accepted only | Pending/attested state, never verified erased. |
| Vendor cold backups closed to direct inspection | Record limits; never claim all copies wiped. |
| Unknown vendor processing region | `BLOCKED_UNKNOWN`/`REVIEW_REQUIRED` per risk. |
| Raw CSV lacks known data owner | Assign owner, quarantine, ban blind purge. |
| Valid legal hold scoped to single invoice | Retain strictly scoped evidence or governed archive. |
| Mixed backup holds `CONTACT` and `INVOICE` | Per-class classification/retention; ban broad purge. |
| Retention timer reset during migration | Reconcile triggers and versions. |
| Copy labeled `INTERNAL` despite source `IDENTITY` | Label propagation FAIL. |
| Masked copy retains re-identification vault | Linkability/IAM/retention stay in scope. |
| One logical backup holds ten object versions | Track logical and physical metrics separately. |
| One copy spans two data categories | Non-additive category totals; `DISTINCT` grand total. |
| Copy disposed yesterday stays in audit history | Historical identity preserved; excluded from active-at-T count. |
| Copy has approved purpose yet stale proof | Nominally justified; verified coverage fails PASS. |
| New sensitive field enters API payload | Triggers schema classification/fieldset review. |
| Migration spawns temporary snapshot | Copy-created event + owner/expiry required. |
| Dev claims zero copies from empty SQL check | Independent discovery coverage still mandatory. |
| Critical external sink uninventoried | Never sign overall PASS. |
| Tenant A cleanup deletes tenant B rows | Over-deletion; incident/recovery review. |
| Subject identifier reused for new record | Stale deletion must never wipe new record. |
| Incident evidence under valid hold | Restricted retention; ban arbitrary deletion. |
| Access token lingers post-vendor-offboarding | Revoke/negative auth test, gate source copies. |
| Stored file fully encrypted yet lacks purpose | Remains excess copy; disposition review. |
| Zero eligible copies and zero flows observed | Rate N/A, never automatic 100%. |
| Copy discovered after report sign-off | Versioned reassessment and revised coverage. |
| CI YAML shows PASS while SDK logs raw body | Runtime/E2E check FAIL. |
| Restored backup lacks current policy registry | Quarantine restored system pre-serving. |
| QA restore retains live OAuth credentials | Revoke/isolate; outbound network test fails. |

### Four Verification Tiers

**Contract/unit tests** check field/purpose rulings; **integration tests** verify DB/storage/broker/IAM; **E2E tests** verify actor/tenant/export/restore no-resurrection; **governance/vendor assurance** verifies ownership/retention/holds/evidence. One unit test returning `VERIFIED_NECESSARY` does not prove every sink was inspected.

### Keep Test Data Safe

Use **synthetic tenants A/B, inert secrets, reserved fake domains, and record-class fixtures** rather than raw production data to validate raw-copy reductions. Test both **negative over-deletion** and **under-deletion**.

## 43. Operational Runbook for Pre-Go-Live Copy Acceptance

### Phase A – Preparation and Discovery

1. **Lock scope/time:** service, tenants, environment, purposes, as-of, policy/catalog versions.
2. **Gather inventory:** primary, replicas, backups/WAL, CDC, caches, staging, warehouses, search/AI, QA, logs/vendors, exports.
3. **Build lineage graph:** parent sources, transforms, recipients, physical versions, access paths.
4. **Classify:** effective data categories/record classes by actual content and linkability.
5. **Confirm owner/necessity:** per-copy business/purpose/DR/valid hold justification; ban generic "future use" claims.

### Phase B – Decision-Making

6. **Minimize fields/populations:** narrow DTO/event contracts, cache entries, extract granularity, indexed fields, and vendor payloads.
7. **Check lifecycle:** retention triggers, active legal/operational holds, deletion/correction rulings, and reviewed exceptions.
8. **Check backups:** RPO/RTO, recovery chains, IAM/KMS, isolated restores, and current policy reconciliation.
9. **Check access:** actor/tenant/recipient/region grants per copy, never just primary DB.
10. **Plan scoped disposal:** unneeded copies need owners, approvals, exact versions, rollback checks, and expected evidence.

### Phase C – Execution and Proof

11. **Halt unneeded capture** (full-body logs, stale CDC producers, excess vendor syncs).
12. **Restrict risky active copies**, disable broad reads/exports, revoke unneeded credentials.
13. **Execute approved actions** on exact eligible copies while keeping valid holds and recovery assets governed.
14. **Verify copies** via effective-read probes, object version listings, DLQ/index inspections, and vendor receipts/assurance.
15. **Run synthetic E2E tests** covering cross-tenant access, correction/deletion no-resurrection, backup restores, and logging canaries.

### Phase D – Closure and Continuous Operations

16. **Compute metrics** with declared grain, denominators, and unknowns.
17. **Review G01–G12**, marking `PASS`/`PARTIAL`/`FAIL`/`N/A` with reasons and source/evidence freshness.
18. **Assign outstanding owners** and timebound remediations; never hide high-risk copies behind small aggregate counts.
19. **Sign off within exact scope** with appropriate risk/data/records/platform approvers.
20. **Monitor drift:** new SaaS AI features, copy versions, backup job edits, schema changes, restored access grants, stale CDC replays.

### When a Copy Cannot Be Observed Directly

Mark **`PROVIDER_ATTESTED`/`PARTIAL`/`UNKNOWN`** detailing **what was tested, what remained untested, and who owns the next step**. Never fold unverified items into **`VERIFIED_DISPOSED`**.

## 44. Responding When Excess or Exposed Copies Are Discovered

An **unnecessary copy** is not always a notifiable breach, yet an **out-of-scope raw `IDENTITY` export at a vendor, API keys logged to APM, or a cross-tenant cache leak** may demand incident/security/privacy triage.

### Response Workflow

1. **Classify finding:** excess fields, unapproved purpose, expired retention, active leak, valid hold conflict, or unknown provider.
2. **Contain active exposure:** stop collection/export, lock down IAM/links/network without blindly deleting held evidence.
3. **Determine scope:** sources/derivatives/recipients/regions/tenants/fieldsets/versions and active classifications.
4. **Credential handling:** rotate/revoke exposed secrets and audit sessions/keys/usage.
5. **Retention and legal review:** verify eligible purges, required archives, incident evidence, recipient duties, and applicable obligations.
6. **Per-copy remediation:** stop source logging, narrow target fields, purge eligible artifacts, or restrict retained copies.
7. **Verify:** negative read/authorization tests, object versions, provider state/attestation, no-resurrection, and current rulings.
8. **Report limitations:** unknown vendor backups, downloaded external files, and provider-owned evidence gaps.
9. **Fix root cause:** full DTO serialization, auto-syncing whole profiles, overly broad IAM, or missing TTLs.
10. **Reassess checklist:** update inventory version, gates, evidence, and next review while preserving historical findings truthfully.

### Never Equate Cleanup With "Incident Closed"

A `DELETE` HTTP response does not prove physical erasure of every byte; providers may retain lawful backups. Incident classification, notification, and reporting timelines depend on **facts, governance, and applicable requirements** rather than invented universal day counts.

### Keep Incident Evidence Minimal

Store **`findingRef`, `copyRef`, `dataCategory`, decision, scope, verification, `recipientRef`, timestamp, and limitations** rather than pasting raw PII into tickets. Restricted forensic evidence requires strict access, audit, and retention controls.

## 45. Practice Case Study: Production Go-Live Audit With Excessive Customer Data Copies

An enterprise deploys **`commerce-customer-platform`** on Spring Boot, PostgreSQL, Redis, Kafka/CDC, Elasticsearch-compatible search, a data warehouse, managed observability, and a support SaaS. Platform teams claim **"data copies minimized"** because the primary database holds no unneeded columns. Data protection teams inspect the complete **copy graph**, all read/restore paths, and approved retention postures.

### Hypothetical Scope and Data Sources

~~~text
Domain:
  customer:
    tenantRef, customerRef, contactEmail, contactPhone,
    shippingAddress, identityDocumentRef, preferences
  order:
    tenantRef, orderRef, orderStatus, deliveryRegion
  invoice:
    tenantRef, invoiceRef, financialEvidence

Approved needs:
  customer SoR: purpose-scoped account data
  order status API: orderRef, orderStatus, ETA bucket
  support SaaS: approved ticket-scoped contact relay
  warehouse: day/region aggregates, no raw contact
  high availability: primary and read replica
  disaster recovery: approved backup and WAL chain
  hold: restricted invoice case evidence

Constraints:
  record class / retention / legal hold are separate decisions
  subject A contact deletion decision D(v7) is current
  tenant B must not be affected by tenant A cleanup
  vendor internal backup cannot be directly inspected
~~~

### Inventory as of Time T

A total of **14 canonical logical copy identities** are registered. Of those, **13 are active or retained**, **1 is verified disposed**, and **1 uninventoried AI path without a `copyRef`** was discovered externally.

| Ref | Copy Type / Content | State at T | Necessity and Evidence Quality |
| --- | --- | --- | --- |
| **A** | Customer primary DB | `ACTIVE` | **Verified necessary**: serves valid purpose/fields and permissions. |
| **B** | HA/read replica | `ACTIVE` | **Verified necessary**: approved HA + access. |
| **C** | Encrypted DR base backup | `RETAINED` | **Verified necessary**: approved recovery chain + isolated restore test. |
| **D** | WAL/PITR chain | `RETAINED` | **Verified necessary**: coupled to C, restricted restore. |
| **E** | Restricted invoice hold archive | `RETAINED` | **Verified necessary**: scoped valid hold + restricted IAM. |
| **F** | Redis cache full `CustomerEntity` | `ACTIVE` | **Excess fields**: status UI needs only limited DTO. |
| **G** | Search index full profile | `ACTIVE` | **Excess fields**: lookups do not need `identityDocumentRef`. |
| **H** | CDC topic full before-image | `ACTIVE` | **Excess fields**: consumers need only order/status refs. |
| **I** | APM raw HTTP request logs | `ACTIVE` | **Unnecessary raw payload copy**; lacks approved debug purpose. |
| **J** | Migration CSV staging export | `ACTIVE` | **Expired temporary raw copy**; zero hold/rollback need. |
| **K** | QA full production-derived clone | `ACTIVE` | **Unapproved test copy**; tests can use synthetic data. |
| **L** | Support SaaS copy | `ACTIVE` | **Nominally justified**; vendor attestation only, backup/AI scope unverified. |
| **M** | Warehouse day/region aggregate | `ACTIVE` | **Verified necessary**, privacy review and access pass. |
| **N** | Older migration snapshot | `VERIFIED_DISPOSED` | Historical verified entry; inactive at T. |

### Additional Discovered Path

**O: managed AI support-summary feature** may send **ticket content** to a new subprocessor without a `copyRef`, region, retention, or assurance. **O sits outside the 14 registered identities**, representing a **critical discovery gap** needing an owner and potentially an unapproved data flow if enabled.

### Team Debates

1. SRE wants to delete **both C and D** to minimize copy count, breaking DR mandates.
2. Engineering wants to keep **F, G, H** as raw schemas because "they work fine."
3. QA claims **copy K** lives in testing and therefore doesn't count.
4. Security sees **raw logs I** masked on the APM dashboard and wants to mark PASS.
5. Data owner wants to stretch **valid invoice hold E** to retain the entire legacy customer dataset.
6. Vendor L sends an email claiming "data protected" without proving AI add-on or backup controls.
7. App team wants to include disposed **N** inside active counts since it remains in the registry.
8. One developer proposes surgically deleting tenant A contacts inside **physical backups C/D** immediately, ignoring chain dependencies.
9. Release manager pushes for PASS because zero SQL rows exist for **O**.
10. Subject deletion **D(v7)** remains untested against stale CDC replays and isolated restores.

### Learner Tasks

1. Define **count grain**, inventory scope, and which states enter active-at-T.
2. Compute **known active/retained count**, registered disposed count, and unknown path count.
3. Compute **verified justified copy coverage** across the known active population.
4. Distinguish **nominally justified (provider-attested-only)** from **verified necessary**.
5. Count **unnecessary/excess copies** and classify **purge-eligible** vs **minimize fieldset**.
6. Explain why **C/D must not be purged blindly**, and why E stays tightly scoped to its hold.
7. Propose a **Redis/cache DTO, search index allowlist, and CDC event contract** to drop sensitive fields.
8. Design remediation for **I (raw APM), J (CSV), and K (QA clone)** covering both future capture and historic copies.
9. Design a **vendor/AI review** for L/O and specify assurance limitations.
10. Verify **actor/tenant/recipient/export/KMS** rights per copy, not just the primary DB.
11. Assemble a **JSON assessment manifest and G01–G12 gate states**.
12. Write SQL/metric queries surfacing **physical versions, ownerless copies, and stale/missing rulings**.
13. Design **no-resurrection tests** for D(v7) across CDC replays, cache refills, and isolated backup restores.
14. Specify **anti-over-deletion tests** preserving tenant B and held invoices.
15. List **which physical deletions cannot be claimed verified** when providers withhold direct proof.
16. Present a **sequenced remediation roadmap** with owners, evidence requirements, and re-acceptance criteria.

## 46. Step-by-Step Solution and Reconciled Numbers

### Step 1 – Establish the Right Denominator

**Registered logical identities = 14** (A–N), where **N = `VERIFIED_DISPOSED`**, leaving **known active/retained = 13** (A–M). **O = an unknown external AI path** lacking a `copyRef`—never treat it as zero risk; it sits outside the observed denominator while rendering **coverage incomplete**.

### Step 2 – Categorize Each Group

| Group | CopyRefs | Count |
| --- | --- | ---: |
| **Verified justified/necessary** | A, B, C, D, E, M | **6** |
| **Nominally justified, insufficient evidence** | L | **1** |
| **Unnecessary or excess fields** | F, G, H, I, J, K | **6** |
| **Registered yet verified disposed** | N | **1** (excluded from active) |
| **Unknown external data-flow path** | O | **1 discovered gap** (excluded from active known) |

**Active sum check:** 6 + 1 + 6 = **13**. **Registry sum check:** 13 active/retained + 1 disposed = **14**. Unknown O **does not turn active count into 14** until discovered, verified, assigned a canonical identity, and classified.

### Step 3 – Calculate Metrics and Limits

\[
\mathrm{VerifiedJustifiedCopyCoverage}
=\frac{6}{13}\approx 0.4615=46.15\%
\]

**Nominally justified = 7/13 ≈ 53.85%** if counting L under **"justified with insufficient proof"**—report this as a **distinct metric** rather than relabeling it verified. **Known unnecessary/excess = 6/13 ≈ 46.15%**. These ratios cover only the **13 known active/retained copies**, not every physical copy across all vendors.

### Step 4 – Plan for Retained Copies

- **A**: serve account operations with approved fields/purposes; verify auth and subject lifecycle.
- **B**: preserve HA/read scale per objectives; revoke out-of-purpose read-all grants; check regions/failover.
- **C/D**: keep approved DR backup/WAL chain, verify retention/KMS/decrypt grants, test isolated restores applying **current D(v7)** before serving; never delete WAL segments blindly.
- **E**: retain strictly the **invoice record class** under valid hold with restricted access; never expand the hold across the whole `CONTACT` dataset.
- **M**: preserve aggregates under approved analytics purpose, re-identification/aggregation controls, and lineage.

### Step 5 – Plan for Excess-Field Yet Needed Functions

- **F Redis**: replace full `CustomerEntity` with **`orderRef`/status/ETA** DTO matching the UI, adding TTL/tenant scoping and stale-fill tests.
- **G search**: index strictly **allowlisted fields**; rebuild/reindex, inspect old aliases/segments/previews, and test delete/correction propagation.
- **H CDC**: replace raw before-images with **minimal consumer event contracts**, isolate DLQ history, and govern historical messages per retention/holds. Test stale producers/v2 replays after D(v7).

Copies F, G, and H **can remain logical copies post-remediation** holding minimal data—never force deleting them just to shrink counts.

### Step 6 – Plan for Unneeded Copies

- **I APM**: stop raw body capture at the producer; map indexes, collectors, backups, and providers; verify holds, dispose eligible logs, and test synthetic canaries.
- **J CSV**: inspect object versions, regions, recipients, and hold/rollback requirements; execute approved scoped purge with proof.
- **K QA**: stop production refreshes; switch to synthetic fixtures or reviewed masked subsets; restrict and schedule clone disposal; audit CI screenshots and volumes.

### Step 7 – L and O Cannot Close on a Vendor Email Alone

**L** holds business justification yet lacks proof covering **AI add-ons, onward backups, and regions**—mark **`PROVIDER_ATTESTED_WITH_LIMITATIONS` / `REVIEW_REQUIRED`**. **O** lacks a canonical ref—**discover exact vendor features, recipients, purposes, fields, and regions**, halting unapproved raw sharing per policy before signing PASS.

### Step 8 – Test Plan

Seed **synthetic tenants A/B** with contact v1; apply deletion D(v7); inject **stale Kafka event v2, Redis stale fills, search refreshes, and recovery snapshot restores** inside isolated environments. Confirm **stale contact never surfaces via API/BI/SaaS paths**, while tenant B and held invoices remain untouched. Never copy real production records to build tests.

### Step 9 – Checklist Verdict at T

**Overall = `FAIL_EXCESS_COPY` + `BLOCKED_UNKNOWN_INVENTORY` / `PARTIAL_VERIFICATION`**, depending on how multi-reason gates are presented. Overall PASS is blocked because **F/G/H carry excess fields, I/J/K are unneeded, L lacks full verification, and O is unknown**, even though A/B/C/D/E/M pass. Assign each gap a `findingRef`, owner, remediation target, evidence rule, and recheck criteria.

### Step 10 – Hypothetical Post-Remediation Target

If **I, J, K** achieve verified disposal, **F, G, H** achieve verified minimization while staying functionally needed, **O is verified and governed per policy**, and **L supplies adequate evidence**, active known population becomes **10** (A–H, L, M); **10/10 justified verified within scope** becomes reportable **only if every gate, inventory, and negative test genuinely passes**. This is a **hypothetical scenario**, not a conclusion about state at T.

### Step 11 – Never Confuse "Fewer" With Unconditionally "Better"

Keeping **C/D** raises copy count while safeguarding recoverability; trimming **fields/recipients/TTLs/access** on F/G/H sharply reduces risk without altering counts. Report **unnecessary copies, sensitive-field breadth, high-risk external recipients, retention/hold coverage, restore suppression, and provider limitations** together.

## 47. Anti-Patterns When Certifying "Data Copies Minimized"

| Anti-Pattern | Why the Checklist Fails | Better Alternative |
| --- | --- | --- |
| Count only primary DB tables | Misses logs, caches, QA, backups, vendors | Source-to-sink copy graph. |
| Assume fewer copies is always better | Breaks DR, availability, legal holds | Necessity by failure domain and policy. |
| Assume many copies are always needed | Legalizes leftover debug/migration copies | Per-copy purpose and review. |
| Count 1 object key as 1 physical copy | Old versions, replicas, multiparts persist | Logical + physical grain tracking. |
| Count every backup segment as a logical DB copy | Inflates counts and obscures chain semantics | Backup chain semantics and artifact exposure. |
| Sum category `COUNT`s for grand total | One copy spans multiple categories | `DISTINCT` canonical `copyRef`. |
| Count disposed N inside active metrics | Historical identities are no longer active | Effective-time active snapshots. |
| Ignore created vs active flows | Short-lived copies vanish before snapshot | Stock + flow + copy-days. |
| Treat unknown paths as non-existent | Blind inventory coverage | Track `UNKNOWN` with discovery owner. |
| Empty SQL query = PASS | Misses SaaS, caches, laptops | Independent discovery + active probes. |
| Classify by folder name `tmp`/`dev` | Contents still hold personal data | Label by actual content. |
| Mask one column and call entire copy anonymous | Linkability, vaults, free text remain | Transform risk assessment and labeling. |
| Encrypt full dataset and call it minimized | Purpose and excess fields unaddressed | Minimize collection, not just encryption. |
| Assume read-only replicas are harmless | Bulk exports still leak PII | Actor/tenant/recipient access reviews. |
| Verify admin rights only on source DB | Copies maintain independent ACLs | Sink-specific negative auth tests. |
| Apply one retention period to every copy | Record classes, purposes, holds vary | Class/scope-driven lifecycle rulings. |
| Reset retention clocks on migration | Indefinitely extends storage ungrounded | Preserve original triggers/provenance. |
| Feed valid recovery copies into analytics | Recovery rights never grant secondary use | Restrict backup access and purposes. |
| Delete WALs to shrink copy count | Destroys recovery chain | Approved backup maintenance design. |
| Crypto-shred shared KMS key for one user | Destroys held evidence and peer backups | Validate key-to-asset dependencies. |
| Delete old backup bytes despite holds | Over-deletion and DR failure | Retention-aware restricted backups. |
| Keep full customer DB forever due to one hold | Scope creep and excess storage | Record-class/subject segregation. |
| Serve stale records immediately post-restore | Resurrects deleted/corrected values | Isolated restore + current ledger reconciliation. |
| Invalidate cache once and assume clean | Stale writers refill obsolete data | Version-aware write/serving gates. |
| Switch search alias and ignore old index | Legacy segments/previews linger | Derived-copy lifecycle verification. |
| Treat embeddings as inherently anonymous | Semantic/linkability risks persist | Source ACLs and risk assessments. |
| Assume CDC tombstones wipe history | DLQs, segments, backups survive | Broker lifecycle/retention/replay tests. |
| Publish full entities to all event consumers | Recipients get unneeded fields | Consumer-specific projections. |
| Redact logs in UI while keeping raw at backend | Raw bytes already ingested by collectors | Source-side no-body logging. |
| Ignore QA production clones | Nonprod environments are real copies | Synthetic provenance and cleanup. |
| Treat CI screenshots as non-data | Often leak PII and tokens | Inventory artifacts and enforce TTLs. |
| Give vendor full profile because DPA exists | DPA never replaces field necessity | Minimal field contracts and recipient checks. |
| Treat provider delete email as physical erasure | Internal backups/subprocessors unseen | Track evidence grades and limits. |
| Revoke OAuth and assume vendor lost data | Already-ingested records persist | Formal offboarding/disposition workflows. |
| Treat AI summaries as fresh non-copy assets | Can leak raw personal facts | Track derivative lineage/retention/recipients. |
| Take extra backups just to test deletion | Spawns more raw production copies | Use isolated synthetic recovery fixtures. |
| Dispose copy without keeping audit evidence | Audits fail later | Store minimal metadata/`evidenceRef`. |
| Copy raw PII into deletion proof logs | Creates yet another raw copy | Scoped metadata proofs lacking raw content. |
| Mark uninspectable sinks N/A | Hides blind spots | Use N/A strictly for proven inapplicability. |
| 100% tasks closed = 100% clean copies | Task completion ≠ asset discovery | Explicit denominators, unknowns, per-copy proof. |
| Treat last year's sign-off as current | SDKs, policies, features drifted | Time- and version-bounded assurance. |
| Assume link expiry deletes downloaded files | Client copies sit outside server control | Scope-limited claims and recipient policies. |
| Approve copy without checking fieldset | Overbroad approvals protect excess fields | Field necessity and transform tests. |
| Use raw emails as `copyRef`s or metric labels | Registries/metrics spawn PII copies | Opaque refs and protected mappings. |
| Publish tiny vendor/tenant metric slices | Enables inference/disclosure | Restricted dashboards and aggregation bounds. |
| Sign once and never recheck | Releases/features spawn new copies | Event-driven reassessments and drift alerts. |
| Create self-exceptions to bypass hard gates | Breaks governance authority | Timebound authorized reviews without backfill. |
| Purge unknown-owner copies blindly | May wipe valid legal holds | Quarantine, assign owner, then decide. |
| Keep unknown-owner copies indefinitely | Accumulates raw PII forever | Restrict, discover, enforce review triggers. |
| Declare `VERIFIED` upon HTTP 202 | Async deletion incomplete | Track provider state and scoped proofs. |
| Improve count KPIs by redefining metrics | Masks reality via denominator drift | Version metric contracts and restate history. |
| Skip tenant B tests after tenant A purge | Misses cross-tenant over-deletion | Negative and positive tenant fixtures. |
| Trust clean canary scans during collector outages | Blind spots mask leaks | Track data quality and coverage health. |

### Rule Upon Detecting an Anti-Pattern

Never drop a vague "delete copy" ticket into the backlog. Record **`copyRef`, data category, purpose/recipient, risk, retention/hold impact, proposed action, actor authorization, evidence rules, and owner**. Critical copies carrying **excess fields** typically require **rebuilding minimal projections** rather than wholesale deletion.

## 48. Final Checklist: Can Production Sign Off "Data Copies Minimized"?

### A. Scope, Inventory, and Lineage

- Have I locked **`assessmentRef`, `serviceRef`, tenant/environment, as-of, and data/policy versions**?
- Do I know the authoritative **source of record** for every domain/record class?
- Have I built the **copy graph** across primaries, replicas, backups, CDC, caches, search, warehouses, logs, QA, and vendors?
- Do I assign **stable logical `copyRef`s** alongside physical artifact version IDs?
- Does every path specify an owner and **discovery method/evidence**?
- Have I hunted **hidden copies**: failed-row CSVs, object versions, notebooks, mobile offline stores, CI screenshots, error trackers?
- Do I distinguish **known/observed, provider-reported, partial, and unknown**?
- Do I refuse to treat empty query results as physical deletion proof?
- Do I refuse to sum overlapping many-to-many subgroup counts into grand totals?
- Do I use **as-of timestamps** separating historically disposed entries from active snapshots?

### B. Classification and Minimal Purpose

- Does every copy carry an **effective classification matching actual content** rather than folder names?
- Have I inspected **nested JSON, free text, images, OCR, and embeddings** for sensitive content?
- Have I verified **purpose, necessity, fieldset, population, precision, and recipients** per copy?
- Have I stripped **unneeded fields at source projections** prior to copying?
- Have I verified **consumer-specific DTOs, events, caches, indexes, and warehouse views**?
- Do I avoid treating encryption/masking/aggregation as automatic anonymization?
- Have I verified transform **provenance and mapping/key linkability**?
- Have I rejected datasets kept under vague **"might be useful later"** claims?
- Have I verified **new fields/schema updates** never leak out-of-scope PII into copies?

### C. Infrastructure, Backups, DR, and Migrations

- Have I confirmed required **HA/read replicas** align with availability/recovery objectives?
- Have I checked **base/incremental/WAL/PITR chain dependencies**?
- Have I verified **isolated restore tests** enforcing current policies?
- Have I prevented **shared key/backup destruction** from harming valid held records?
- Have I verified backup expiry/reviews, storage regions, KMS/restore IAM, and lineage?
- Have I cleaned up **migration staging, temporary snapshots, failed rows, and legacy connectors** per approved rulings?
- Have I tested that **old CDC producers/replays** cannot resurrect deleted data?
- Do I distinguish **restricted recovery copies** from normal serving/analytics copies?
- Have I defined lifecycles for **object versions, replicas, multipart parts, and signed URLs**?

### D. Caches, Logs, Analytics, Testing, and Third Parties

- Do Redis/caches store strictly **purpose-bound fieldsets** with valid TTLs and tenant auth?
- Do browser/CDN/mobile layers define cache controls, invalidations, and limitations?
- Do search/OCR/vector/AI copies preserve **lineage, ACLs, and deletion propagation**?
- Do logs/APM/SIEM avoid capturing **full payloads, SQL bind values, and secrets** by default?
- Do QA/CI datasets hold **synthetic or reviewed masking provenance**, expiries, and cleanups?
- Are warehouse raw/staging layers free of **unnecessary personal fields**?
- Do BI exports/notebooks enforce **recipient, retention, and access controls**?
- Do support SaaS/vendors/subprocessors match **approved fields, regions, features, deletion, and retention**?
- Do I distinguish **vendor attestations** from directly verified physical erasure?
- Have I reviewed **new AI features** alongside prompts, tool outputs, and context retention?

### E. Retention, Holds, Rights, and Destructive Safety

- Are **record-class retention triggers** preserved without resetting on copy creation?
- Are valid holds applied **within exact scope** rather than freezing whole databases forever?
- Do subject deletion/correction rulings propagate to relevant **serving and derived copies**?
- Have I tested **stale caches, CDC replays, and backup restores** against decision versions?
- Have I run **negative tests** protecting peer tenants and held record classes from over-deletion?
- Does every purge/disable/revoke action enforce **proper authority, exact targets, and version checks**?
- Do I verify **actual target states** instead of stopping at queued/accepted API calls?
- Does evidence metadata carry separate **classification, IAM, and retention**?
- Do I keep **`RETAIN_RESTRICTED`, `VERIFIED_DISPOSED`, `ATTESTED`, and `UNKNOWN`** separate?
- Does everyone refrain from claiming `"all bytes gone"` beyond observed evidence?

### F. Go-Live and Continuous Operations

- Do G01–G12 record **`PASS`/`PARTIAL`/`FAIL`/`N/A` with reasons**, owners, and `evidenceRef`s?
- Do I distinguish **logical counts vs physical artifact counts** and track accurate denominators?
- Do I report **verified justified coverage, unnecessary counts, outstanding copies, and unknown paths**?
- Do dashboards surface high-risk external recipients, evidence freshness, and assurance grades?
- Are sign-offs explicitly bound to **scope, timestamp, and version** rather than permanent statuses?
- Are alerts configured for **new copies, expired retention, unknown recipients, stale publishers, and restore drift**?
- When critical controls fail, do teams **restrict/contain/review** rather than checking `PASS`?
- Are remediation owners, targets, acceptance proofs, and re-test plans assigned?
- Do verifiers rely strictly on **synthetic canaries/test data** without spawning raw PII copies during audits?
- Can I explain clearly **why an approved backup stays while a raw CSV export must be handled**?

### Four Required Sign-Off Artifacts

1. **Copy inventory and source-to-sink graph:** stable `copyRef`s, artifact versions, labels, purposes, owners, recipients, regions, and discovery gaps.
2. **Per-copy decision ledger:** necessity, backup, hold, retention, correction, and deletion rulings, approval versions, actions, and risk limitations.
3. **Verified test/evidence packet:** SQL metadata queries, synthetic E2E and negative tenant tests, IAM/restore/replay probes, and scoped vendor proofs.
4. **Signed production report and monitoring:** 12 gate outcomes, as-of instant, denominators, known/unknown copy counts, remediation owners, and review triggers.

Missing **(1)** leaves copy counts unknown; missing **(2)** blurs which copies must remain; missing **(3)** mistakes paper approvals for runtime enforcement; missing **(4)** renders conclusions obsolete the moment the product changes.

### Expected Learning Outcomes

Learners can **construct an auditable production checklist for data copy minimization** without confusing "fewer copies" with "policy compliant"; design **source/copy/derivative graphs, per-copy necessity and lifecycle rulings, classification and purpose-limited fieldsets, retention/valid holds, backup/DR durability, and deletion/no-resurrection tests**; and apply **YAML policies, JSON manifests, SQL governance queries, Java/JUnit models, Mermaid diagrams, E2E matrices, metrics, runbooks, and case studies** to report **`PASS`/`FAIL`/`UNKNOWN` alongside honest evidence bounds**.

**Conclusion:** **"Data copies minimized"** holds validity only when **copies serving approved purposes, recovery needs, or lawful obligations remain scoped and governed**, unnecessary copies are **halted, narrowed, or disposed per policy**, and verification spans **source stores, derivatives, logs, backups, QA, vendors, and access paths**. A credible production report states clearly **what was tested, what stays unknown, what is kept and why, what was removed with what proof, who owns follow-ups, and when re-verification triggers**.
