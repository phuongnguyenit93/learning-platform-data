# Data Inventory Established

## Learning Objectives

After this lesson, learners will be able to:

- Explain the **“Data inventory established”** criterion in the **production checklist**: not merely having a table list, but having an **inventoried set of data assets within the declared scope, with sufficient governance attributes, owners, evidence, coverage checks, and an update workflow**.
- Distinguish between **data inventory**, **data catalog**, **data map**, **record of processing activities**, **data lineage**, **copy manifest**, **classification register**, and **access register**; use these concepts together without treating them as the same thing.
- Choose an appropriate **inventory unit** (system, dataset, table, field, object group, stream, processor copy, derived artifact), using canonical asset IDs and stable references to avoid double counting.
- Establish a minimum metadata set for **system/tenant/environment/region, owner, business purpose, processing activity, data category, classification, field-level sensitivity, retention, deletion/hold, downstream recipients, access, and evidence**.
- Organize discovery and reconciliation across **databases, object storage, file shares, APIs, brokers/CDC/DLQ, caches, search, analytics, logs/traces, backups/DR, CI/dev/test, SaaS/third-party, AI/RAG**, and temporary copies.
- Distinguish **observed, attested, inferred, stale, unknown, unregistered, exempt-with-basis**, avoiding treating “not seen by scanner” as “no data exists”.
- Calculate **coverage** against a sourced population, freshness, completeness, ownership, classification, and lineage; report numerator, denominator, excluded/unknown along with limitations instead of “100% inventory”.
- Demonstrate that inventory is linked to **purpose limitation, collection/storage/access/sharing minimization, masking, retention, deletion, backups, and test data** at runtime, not just labels in a file.
- Build **production readiness gates**, evidence checklists, and owner review workflows; reject severe gaps such as unowned restricted data, public exports with unclear purpose, missing retention/deletion owners, or unapproved processor flows.
- Design YAML, JSON Schema, SQL/PostgreSQL, and Python audit/diff/test models along with a Java/Spring Boot boundary example, using **opaque refs and synthetic fixtures** instead of duplicating real personal data.
- Plan post-launch monitoring: detect **schema/asset drift, shadow data, new processors, sensitive field changes, missing scanner permissions, expired approvals, and copy reintroduction**.
- Distinguish successfully writing/reading back documentation from **having production operational evidence** and completing subject-matter QA.

This lesson belongs to the **Production Checklist** chapter, within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module: designing data classification and minimization policies from inventorying, sensitivity labeling, processing purpose/sharing scope to masking, collection restriction, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle.

> **Core Principle:** Having an `assets.csv` spreadsheet does not mean **a data inventory is established**. The production condition is having **clear scope and population, stable asset identities, required governance metadata, flow/copy links, drift detection, owners, evidence, and mechanisms to maintain accuracy**.

## 1. What does “Data inventory established” mean in the production checklist?

A data inventory is a structured collection of information about the data assets that a system/organization **stores, receives, processes, transmits, shares, backs up, or derives**, tied to **governance context and accountability**.

A production-usable inventory must answer:

1. **What?** Which assets/categories/fields exist, and how sensitive is the data?
2. **Where?** In which account, environment, service, store, region, or vendor is it located?
3. **Why?** For which purpose/processing activity is it used, and is it still necessary?
4. **Who?** Who is the owner, steward, processor/recipient, and who has read/modify/export permissions?
5. **How?** From which source does it enter, how is it transformed, and to which sinks and copies does it go?
6. **How long?** What are the retention/expiry/hold rules, deletion, and restore semantics?
7. **Under which controls?** Which classification, access, masking, DLP, egress, audit, and backup controls apply?
8. **What is unknown?** Which systems are unscanned, which source identities are unclear, which vendor copies are unverified?
9. **How do we know?** Which observation, inventory connector, schema discovery, audit event, attestation, or owner review supports this?
10. **What changes?** Who updates it when deploying a new schema, onboarding SaaS, creating exports, changing regions, or changing purposes?

**Inventory is the foundation for applying controls.** Without knowing where data resides, it is difficult to prove that data is masked, not overshared, deleted at every target upon expiry, or prevented from resurfacing after restore.

## 2. Production goal: inventory status is not a simple boolean

A checklist may have a box for “Data inventory complete: Yes/No”, but the system needs to maintain granular states:

| Status | Interpretation | Counted as verified? |
| --- | --- | --- |
| `DISCOVERED` | Scanner/API sees the asset | Not sufficient |
| `REGISTERED` | Has canonical assetRef and location | Not sufficient |
| `OWNED` | Owner is identified and accepts responsibility | Not sufficient if label/purpose missing |
| `CLASSIFIED` | Has category/label per policy version | Only one attribute |
| `MAPPED` | Primary sources, recipients, and copies attached | Does not automatically ensure completeness |
| `VALIDATED` | Metadata and controls reconciled | Per exact scope/method/time |
| `ATTESTED_WITH_SCOPE` | Owner/vendor attests to scope | Must inspect method/limitations |
| `PRODUCTION_READY` | All required gates pass, exceptions valid | Yes within approved scope |
| `STALE` | Evidence or inventory is too old | Does not auto-PASS |
| `UNKNOWN` | Insufficient information to conclude | Does not auto-PASS |
| `UNREGISTERED` | Discovery sees an asset without an entry | Finding requiring resolution |
| `EXEMPT_WITH_BASIS` | Valid exception with authority/time | Does not mean “data disappeared” |

**An asset with complete metadata but unauthorized public read access is still not evaluated as production-safe.** Conversely, an asset without PII still requires an owner/purpose when it may contain logs, secrets, or mission-critical data.

## 3. Distinguishing inventory, catalog, map, and lineage

| Concept | Answers | Cannot replace |
| --- | --- | --- |
| **Data inventory** | What assets exist, where they are, who owns them, and how they are governed? | Runtime checking of all data flows |
| **Data catalog** | Datasets/schemas/fields and descriptions for discovery and usage | Evidence about backups/shadow exports |
| **Data map** | Which systems/regions/actors does data traverse? | Inspecting detailed field values |
| **Lineage** | How are source→transform→target/derived versions related? | Deciding purpose/retention |
| **Processing activity registry** | Why is it processed, under what role, obligation/basis? | Discovering cloud resources |
| **Classification register** | Category/level/policy and labeling decisions | Ensuring every copy preserves the right label |
| **Access register** | Identities/roles/permissions and reviews | Ensuring every use matches purpose |
| **Copy manifest** | Replicas, exports, caches, backups, processor copies | Data source owner registry |
| **Deletion ledger** | Deletion decisions, tombstones, targets, verification | Discovery of all assets |
| **Audit evidence registry** | Refs proving controls within scope | Replacing the controls themselves |

A practical solution links registries via **opaque/stable IDs** and access controls, avoiding copying full raw data into a sensitive “central inventory”.

## 4. Defining assets and appropriate granularity

A system may contain:

- PostgreSQL cluster → database → schema → table → column.
- Object bucket → prefix/group → logical object → object versions.
- Kafka cluster → topic → partition → message schema.
- API/webhook → route/event type → request/response field.
- Redis cache → key namespace, value schema, and TTL.
- Search/RAG → index → document/chunk/embedding group.
- Warehouse → dataset/table/view/materialized view/export.
- Log/APM → signal category/attributes/traces/sink.
- Backup → job/repository/snapshot/version/region.
- SaaS → workspace/product/account → document/share/export.
- CI/dev/test → fixture/artifact/snapshot, source provenance.
- Model/AI → prompt/eval dataset/output, provider/subprocessor.

### Choosing granularity to avoid risk blindness

A **table-only inventory** may miss an `identityNumber` column. A **row-by-row inventory** often incurs high cost, stores extra personal identifiers, and is unnecessary at the governance level. In practice, one can use **dataset/table + field classification + logical document group + version/copy lineage**; check record-level when there are purpose-based subject/target obligations, using safe references.

### Avoiding asset count confusion

A logical document has 3 object versions, one thumbnail, two cache paths, and one processor copy. One can report **1 logical asset** and **7 observed physical/derived instances** by definition; do not add the two metrics as the same unit.

## 5. Canonical asset identity and preventing double counting

A good `assetRef` needs to be:

- Stable across multiple discovery runs.
- Not based on raw subject email/phone/document number.
- Suitably scoped with namespace/system/account/tenant.
- Not accidentally colliding when multiple providers use the same resource name.
- Equipped with `sourceAssetRef`, `copyRef`, `versionRef` when aliases/derived copies are generated.
- Capable of allowing asset rename/move while preserving history.
- Tracked with merge/split/deprecated/tombstoned states.
- Backed by a source-of-truth and identity reconciliation method.
- Not automatically deduplicating different tenants by content hash.
- Not using a bucket/list index instead of a durable identifier.

### Example

```text
canonical_asset_ref: ASSET-CASE-DOCUMENTS
physical_instances:
  - STORE-PRIMARY-OBJECT-V3
  - STORE-REPLICA-REGION-B
  - CACHE-DOC-THUMBNAILS
  - PROCESSOR-OCR-TEMP
  - BACKUP-SNAPSHOT-2026-11
derived_assets:
  - ASSET-OCR-TEXT
  - ASSET-RAG-CHUNKS
```

**A content hash can help check integrity**, but is not sufficient as a business identity; two tenants with identical files must still have separate permissions/retention/subject scopes.

## 6. Minimum metadata set for a production inventory record

| Group | Example fields | Reason |
| --- | --- | --- |
| Identity | `assetRef`, `assetType`, `version` | Stable identity |
| Source | `sourceSystemRef`, `authoritativeSource` | Do not infer from copies |
| Location | `accountRef`, `environment`, `regionRef` | Operational scope |
| Ownership | `dataOwnerRef`, `technicalOwnerRef` | Accountable person |
| Classification | `dataCategoryRefs`, `classificationRef` | Select controls |
| Field/schema | `schemaRef`, `sensitiveFieldRefs` | Detect PII/secrets |
| Purpose | `processingActivityRef`, `purposeRef` | Prevent arbitrary processing |
| Legal/contract | `basisDecisionRef`/`processorContractRef` where applicable | Governance |
| Retention | `retentionPolicyRef`, `expiryRuleRef` | Do not retain indefinitely |
| Hold | `holdScopeRef`, `reviewAt` when present | Do not delete against obligations |
| Deletion | `deletionPolicyRef`, `tombstoneLedgerRef` | Delete/prevent resurrection |
| Access | `accessPolicyRef`, `reviewRef` | Need-to-know |
| Sharing | `recipientRefs`, `egressPolicyRef` | Control recipients |
| Lineage | `upstreamRefs`, `downstreamRefs`, `copyRefs` | Trace flows |
| Backup | `backupPolicyRef`, `restoreGateRef` | Historical copies |
| QA | `testDataProvenanceRef` if applicable | Prevent production leak |
| Discovery | `collectorRef`, `lastObservedAt` | Calculate freshness |
| Evidence | `evidenceRefs`, `verificationMethodRef` | Auditable |
| Status | `inventoryState`, `gapRefs`, `ownerReviewAt` | Follow-up |
| Protection | `inventoryClassificationRef`, `retentionForMetadata` | Protect the registry itself |

Not every asset type needs all fields in the same way. A synthetic test fixture may not have a personal-data legal basis; a processor-held export needs a specific contract/account/region. **“N/A” must have a basis**, not be self-assigned to pass a gate.

## 7. An illustrative inventory record

This sample contains only dummy refs and aggregate metadata:

```yaml
data_asset:
  asset_ref: ASSET-TEST-CASE-DOCS
  asset_type: OBJECT_GROUP
  lifecycle_state: ACTIVE
  source_system_ref: CASE-API-TEST
  physical_location_ref: OBJECT-STORE-ACCOUNT-TEST
  environment: PRODUCTION_SCOPE_EXAMPLE
  tenant_scope_ref: TENANT-TEST-A
  region_ref: REGION-TEST-A
  authoritative_source_ref: CASE-SOURCE-TEST
  data_owner_ref: OWNER-CASE-TEAM
  technical_owner_ref: OWNER-PLATFORM-TEAM
  schema_ref: CASE-DOCUMENT-SCHEMA-V4
  category_refs:
    - IDENTITY_DOCUMENT
  classification_ref: RESTRICTED
  classification_policy_ref: CLASSIFICATION-POLICY-V3
  purpose_ref: CASE_VERIFICATION
  processing_activity_ref: PROC-ACT-CASE-VERIFY
  retention_policy_ref: RETAIN-CASE-DOCUMENT-V3
  deletion_policy_ref: DELETE-CASE-DOCUMENT-V2
  hold_scope_ref: null
  access_policy_ref: ABAC-CASE-DOC-V4
  upstream_asset_refs:
    - ASSET-TEST-CASE-REQUEST
  downstream_asset_refs:
    - ASSET-TEST-OCR-TEXT
    - ASSET-TEST-SEARCH-INDEX
  processor_relationship_refs:
    - PROCESSOR-OCR-CONTRACT-TEST
  copy_manifest_ref: COPIES-CASE-TEST-104
  backup_policy_ref: BACKUP-CASE-TEST-V2
  restore_gate_ref: RESTORE-CURRENT-LEDGER-V2
  discovery:
    method: CLOUD_RESOURCE_AND_SCHEMA_RECONCILIATION
    collector_ref: COLLECTOR-TEST-104
    last_observed_at: "2026-11-30T08:00:00Z"
  verification:
    state: PENDING_OWNER_REVIEW
    method_ref: INVENTORY-VALIDATION-V2
    evidence_ref: EVID-INVENTORY-TEST-104
  inventory_metadata_classification: INTERNAL_RESTRICTED
```

**This is an educational example and does not prove a real production asset has been inventoried.** Refs must point to an authoritative registry with read/write permissions and source version; the string `RESTRICTED` does not automatically cause the runtime system to enforce masking, IAM, or retention.

## 8. Inventory scope must start from production boundaries

Clearly list **included** and **excluded with reason**.

### Sources typically in scope

1. Production cloud accounts/projects/subscriptions.
2. Primary/replica databases and managed databases.
3. Object/blob/file stores, noncurrent versions.
4. API gateways, backend services, background workers.
5. Message brokers/topics, webhooks, CDC/outbox/DLQ.
6. Caches, CDN, edge storage, search indexes.
7. BI/warehouse/lake, exports, dashboards.
8. Observability pipelines: app logs, APM, traces, metrics labels.
9. Backups, snapshots, DR, test restores.
10. CI/CD artifacts, developer/test environments containing data derived from production.
11. Vendor SaaS workspaces, shared links, support attachments.
12. OCR/AI/LLM/RAG/feature stores and evaluation datasets.
13. Mobile/desktop client storage/offline sync when part of the data flow.
14. Manual exports/download workflows and file transfer locations.
15. Incident forensic evidence, audit vault, quarantine/restricted stores.
16. Decommissioning/legacy systems and archives.
17. Temporary files, ETL staging, migration/replay batches.
18. Cross-region/cross-account replicas and external recipients.

### Exclusions must be controlled

A completely synthetic cloud sandbox may sit outside the **production-data inventory**, but needs provenance and checks confirming no prod copy exists. A deprecated system may receive no traffic yet still hold personal records; it must not be excluded merely because the service is shut down.

**Scope does not automatically equal the organization name.** If only one business unit/region was checked, the dashboard must state that clearly.

## 9. Data discovery: coordinating multiple sources rather than one scanner

Discovery sources may include:

- Cloud resource inventory/asset APIs.
- Database metadata/catalog/DDL and data dictionaries.
- Object storage bucket/prefix metadata/version inventories.
- IAM policies/service identities and access logs metadata.
- Kafka topics/schema registry/broker configs.
- API specifications/route registries/webhook catalogs.
- ETL/ELT/CDC DAGs, scheduled jobs, CI/CD IaC.
- Network egress destinations and vendor allowlists.
- SaaS admin APIs/share/export inventories.
- Backup tools/snapshot manifests.
- DLP/classifiers/PII scans with appropriate permissions and sampling.
- AI provider account settings/knowledge base configs.
- Change requests/incident tickets/manual owner attestations.
- External processor relationship/contract registry.
- Data deletion and retention systems.
- Passive workload/lineage metadata per privacy policy.

### Interpreting scanner output accurately

A scanner encountering `SELECT permission denied` or a pagination timeout must report **partial/unknown**, not “0 tables”. A scanner finding no PII regex also does not prove data is safe; images, PDFs, free-text, nested JSON, encryption, tokens, and derived data may require different methods.

### When content inspection is needed

- Prefer schema/metadata and source-side aggregates.
- If content sampling is genuinely needed, use separate privileges and a risk-owned method.
- Do not put real record samples into inventory rows or general logs.
- Store only evidenceRef, sample-size/method/result/limitations.
- Have a retention and incident process for processed samples.
- Do not create a public object share to “test detection”.

## 10. Owner: having a name present is not enough

An inventory row with `owner=team-x` can still be ungoverned if the group does not know or accept responsibility.

### Commonly used roles

- **Business/data owner:** decides purpose, classification/retention requirements, use/sharing.
- **Technical/service owner:** implements and remediates controls.
- **Data steward:** maintains metadata/quality and lineage.
- **Privacy/legal reviewer:** legal/contractual obligations, holds, rights/processors.
- **Security owner:** access/egress/DLP/public exposure/incidents.
- **Processor relationship owner:** contracts, subprocessors, and notices.
- **Backup/DR owner:** snapshots, restore, immutable expiry.
- **Audit/metrics owner:** evidence adequacy, coverage/freshness.
- **System operator:** health and scanner permissions.

### Checking owners

- IdentityRef/group still exists and has a review cycle.
- Owner has attested to the exact asset/scope/version.
- There is a backup owner/escalation and handoff upon team changes.
- Pending issues have an owner, due date/next action.
- Do not let an unowned restricted dataset pass the production gate.
- Owner self-attestation **does not replace independent discovery**.

## 11. Data categories, fields, and sensitive data

A dataset can simultaneously contain:

- Direct PII: email, phone, government ID number, personal photo.
- Indirect/quasi-identifiers: detailed address, rare timestamps, device identifiers.
- Credentials/secrets: API keys, session cookies, private tokens.
- Financial/health or other sensitive categories depending on context.
- Operational/security records: access/incident details.
- Free text, PDF, attachments, OCR, embedded metadata.
- Derived data: embeddings, risk scores, behavioral features.
- Pseudonymized IDs that remain linkable.
- Aggregates with very small groups and disclosure risk.
- Public marketing content with approved publication.

### Field/category inventory

- `schemaFieldRef`, type/nullable/nested path.
- `dataCategoryRef`, sensitivity label, and rule version.
- `sourceOfClassification`, confidence, and reviewer.
- `inheritance/derivedFrom`.
- `purposeRequiredForField`.
- `masking/projectionRuleRef`.
- `retention/deletion obligations` if field-specific.
- `recipientAllowed` per processing activity.
- `unknown/classifier limitations`.

**PII regex is not a sufficient taxonomy.** An OCR document may contain image data and rare undetected text; a field without a PII-sounding name can still be an identifier in context.

## 12. Inventory tied to purpose and processing activity

An asset should not merely have a `CONFIDENTIAL` label without a processing reason.

### Proposed mapping

| Asset | Purpose | Fields actually needed | Recipient | Review |
| --- | --- | --- | --- | --- |
| Case document | Identity verification | Image/metadata per approved scope | Approved OCR processor | Restricted, retention |
| Notification event | Send status | Opaque recipient token, status, template | Notification processor | No raw ID/image |
| Analytics KPI | Aggregate performance | Counts/aggregates and limited dimensions | Internal BI | Reidentification check |
| Debug log | Error investigation | EventRef, errorCode, hashed/opaque resourceRef | Approved telemetry sink | No raw payload |
| Test fixture | QA regression | Synthetic fake fields | Isolated CI | Provenance/expiry |

### Gate questions

1. Is the purpose/processing activity still active?
2. Is there an approved field-to-purpose map?
3. Does the asset have excess fields from legacy?
4. Is the recipient/region appropriate for the purpose?
5. Is data kept past expiry “just in case it might be used”?
6. Is a low classification used to “solve” a problem?
7. Does a data subject request or hold affect it?
8. Does a new purpose require review before reuse?

Do not automatically assume every purpose shares the same legal basis. Processing basis, subject rights, notices, and periods depend on jurisdiction/contract/context; the registry must contain a **decisionRef** confirmed by an authorized person.

## 13. Data lineage and copy graph must be connected to inventory

```mermaid
flowchart TD
  IN["User/API/partner intake"] --> SOURCE["Authoritative records + asset inventory"]
  SOURCE --> OBJECT["Objects / revisions / replicas"]
  SOURCE --> EVENT["Events / CDC / brokers / DLQ"]
  SOURCE --> ANALYTICS["Warehouse / BI / exports"]
  SOURCE --> AI["OCR / RAG / model artifacts"]
  SOURCE --> LOGS["Logs / traces / diagnostics"]
  OBJECT --> BACKUP["Backup / snapshots / restore"]
  EVENT --> CONSUMER["Internal and third-party consumers"]
  ANALYTICS --> OUT["Scheduled report / external share"]
  SOURCE --> POLICY["Purpose, classification, access, retention, deletion"]
  POLICY -.-> OBJECT
  POLICY -.-> EVENT
  POLICY -.-> ANALYTICS
  POLICY -.-> AI
  POLICY -.-> BACKUP
  POLICY -.-> CONSUMER
  OBJECT --> INV["Inventory/copy reconciliation"]
  CONSUMER --> INV
  AI --> INV
  BACKUP --> INV
  LOGS --> INV
```

### Inventory entries and lineage edges

An edge should have:

- `fromAssetRef` / `toAssetRef`.
- `processingActivityRef`, `purposeRef`.
- `dataCategoryRefs`, `fieldProjectionRef`.
- `transformRef`, `schema/sourceRevisionRef`.
- `recipientRef`/processor/region/tenant.
- `copyType` and retention/hold/deletion propagation.
- `observedAt`/effective policy version.
- `owner` and evidence method.
- `unknown or hidden copies` when information is insufficient.

Having a graph does not mean the graph is complete. Compare it against **egress, SaaS exports, broker subscriptions, backups, object versions, and runtime observations** to detect missing edges.

## 14. Classification bound to source and effective policy

A label in the catalog must answer:

- Which rule/model/manual decision generated it?
- Which taxonomy/version applies?
- Is there an owner/reviewer/lastReviewedAt?
- Does the label match the **source field/content revision**?
- Are there unknowns/conflicts and secure fallbacks?
- Do derived/copied assets have inherited classification?
- Is the external recipient/sink permitted to receive that level?
- Is there evidence of declassification/approved publication?
- Was there a downgrade by an untrusted client or migration mapping?
- Is the class still accurate after schema/AI feature changes?

### Example

```text
Source: identity_image = RESTRICTED, revision 8
Derived: OCR text, source revision 8
Incorrect: OCR text = PUBLIC because regex found no ID number
Correct: inherit classification or authorized review;
         missing confidence does not mean safe to downgrade.
```

**A data inventory “classified” on paper is not enough.** Production must link labels to IAM/masking/egress/retention enforcement wherever actual data is processed.

## 15. Inventory must detect excessive collection and retention

In the production checklist, ask:

- Are there fields not mapped to a necessary purpose?
- Does an API collect overly broad request bodies instead of a projection?
- Do events send entire entities when the consumer only needs status?
- Do BI exports contain unused raw identifiers?
- Do logs and error handlers store full payloads/headers?
- Do caches retain beyond/outside TTL policy?
- Is temporary ETL staging kept without a cleanup owner?
- Does object metadata/EXIF/filename expose PII outside content?
- Does an SDK/processor receive unapproved fields?
- Are old backups/test copies forgotten?
- Do RAG/evaluation logs keep sensitive source data?
- Are records past purpose end still lacking retention enforcement?

### Action

Attach `minimizationFindingRef` to the asset/field/edge, with target, owner, action, and verification evidence. **Do not automatically delete data that must be validly retained**; changing fields/retention must consider obligations and legal holds. A finding must distinguish **sensitive but necessary** from **collected without purpose**.

## 16. Retention, deletion, hold, and expiry in inventory

An asset must have:

1. Retention rule version and authority.
2. Processing purpose, applicable category/contract/context.
3. Retention clock start/expiry semantics.
4. Data age/last updated field matching the right clock.
5. HoldRef (if any) along with scope, authority, reviewAt.
6. Deletion policy/target owner.
7. Source tombstone/deletion ledger references.
8. Downstream propagation obligations.
9. Backups/immutable snapshot expiry.
10. Restore gate enforcing current retention/deletion/hold policy.
11. Stale copies/unknown processors.
12. Evidence of cleanup/expiry/verification methods.

### Distinguishing states

| Data | How inventory records it |
| --- | --- |
| Active per purpose | `ACTIVE_POLICY_SCOPED` |
| Expired, pending cleanup | `EXPIRED_PENDING_DELETION` |
| Deletion ordered | `DELETE_DISPATCHED`, not yet verified |
| Active target verified absent | `ACTIVE_DELETION_VERIFIED_WITH_SCOPE` |
| Immutable backup remains | `BACKUP_CONTROLLED_PENDING_EXPIRY` |
| Validly held data | `RESTRICTED_ON_HOLD` |
| Downstream status unknown | `COPY_STATUS_UNKNOWN` |
| Replay detected | `REOPENED_FOR_RECONCILIATION` |

**A deleted source row does not prove all copies vanished**; inventory needs to link target ledgers and verification. Do not automatically reset retention when migrating data to a new store.

## 17. Access control, tenant scope, and sharing metadata

Inventory must answer **who can read/share** assets:

- IAM/service principal/role/group bindings.
- ABAC/RBAC rules by classification, purpose, tenant.
- Public/anonymous, anyone-with-link, org-wide shares.
- Cross-account/region replication permissions.
- Signed/pre-signed links expiry/revocation semantics.
- Processor/subprocessor access and support roles.
- Database row/column-level policies.
- Read, export, join, train, infer, share operations.
- Break-glass grants, expiry, and periodic access reviews.
- Public dashboard/cache/CDN paths.
- Backup/restore privileged roles.
- Default roles when migrating/deploying new schemas.

### Do not conflate three concepts

- **Internet reachable**: endpoint has network connectivity.
- **Data readable/public**: data can be accessed under a specific identity/capability.
- **Actually accessed/exfiltrated**: evidence that an actor read/downloaded it.

Inventory records data location/permissions, but public exposure confirmation requires effective policy/authorized tests. **“Resource private in catalog” is not evidence of effective authorization.**

## 18. Logs, telemetry, and error-reporting are also data assets

A system with a strong customer table inventory still has a data lifecycle gap if **APM** records raw emails, tokens, or identity documents in error paths.

Must inventory: application/access/gateway logs; APM traces/baggage/MDC; error tracking and crash reports; OTEL agents/collectors/buffers; SIEM/log analytics/alerts; queues/DLQ; support/incident attachments; AI prompt/tool logs; vendor observability processors; hot/cold/archive/backup tiers.

| Field | Example |
| --- | --- |
| `signalType` | APP_LOG / TRACE / METRIC / AUDIT |
| `producerRef` | CASE-API-TEST |
| `sinkRef` | APPROVED-APM-ACCOUNT |
| `attributeSchemaRef` | NO-RAW-TELEMETRY-V3 |
| `classificationRef` | INTERNAL_RESTRICTED |
| `redactionRuleRef` | LOG-ALLOWLIST-V4 |
| `purposeRef` | OPERATIONS_AND_SECURITY |
| `retentionPolicyRef` | TELEMETRY-RETENTION-V3 |
| `processorRef` | CONTRACT-APM-TEST |
| `verificationRef` | SYNTHETIC_NO_RAW_TEST |

**Finding no PII in one log sample only supports a conclusion within the tested scope/method.** Free text, nested JSON, request headers, SQL bind values, and error/exception branches can leak. Must check source-side minimization and downstream buffers, not just the scrubbed SIEM view.

## 19. Backups, snapshots, replicas, and DR

Backups are rarely queried yet still hold sensitive data. Inventory needs:

1. Backup job/repository/vendor/account/region.
2. SourceAssetRef and snapshot, object versions, replica lineage.
3. Full/incremental/differential/PITR/WAL chain semantics.
4. Encryption key, KMS grants, and restore roles.
5. Retention, immutable lock, expiry, and legal hold.
6. Cross-region/offsite/DR destinations and subprocessors.
7. Access reviews and restriction of ordinary processing.
8. Restore into isolation/quarantine, current deletion ledger gate.
9. Last backup success **and** last privacy-safe restore test.
10. Nonproduction restore copy cleanup and evidence.
11. Historical snapshots containing deleted records.
12. Owner, unknowns, next review/expiry.

```text
Source DOC-A deleted at revision 18.
Backup snapshot from revision 15 remains under approved finite retention.
Production restores revision 15 without a current deletion ledger gate.
Result: DOC-A reappears in active serving.

Inventory must show backup lineage, restriction, expiry,
restore gate evidence, and residual risk.
```

**Backup existence does not automatically violate policy** when validly retained with restrictions, but one cannot report “all copies erased” or omit the restore gate from the production checklist.

## 20. Dev/test, CI, notebooks, and migration staging

A product with a solid production inventory can still leak data via non-production copies:

- Test/QA databases, object buckets, and demo accounts.
- Developer workstation/container/IDE snapshots.
- CI logs, artifacts, screenshots, HAR, crash reports.
- Migration dry-run/staging and rollback snapshots.
- Data science notebooks, scratch warehouses, manual CSVs.
- Test restore/DR drills.
- Synthetic generator outputs and artifacts.
- Debug/support bundles/bug tracker attachments.
- Repo history containing sample credentials or dumped PII.
- AI evaluation/training/test datasets.
- Temporary file transfers and external shares.

### Evidence

- Test-data provenance and policy/approval.
- Environment asset map/owner/access/retention.
- Synthetic generator version and fixture source.
- Prod→nonprod export/clone gates.
- Scope-limited scans, error/coverage metrics.
- Cleanup verified for CI/broker/staging/backups.
- Processor test account/purpose/region controls.

**`synthetic_customer.csv` is not proof of fake data.** Masked datasets can still retain stable IDs, rare attributes, and mapping keys; a re-identification assessment is needed if production-derived data is used.

## 21. SaaS, third-party processors, and subprocessors

Copies outside the organization's cloud accounts may reside in CRMs, support tickets, collaboration tools, email/SMS vendors, OCR/identity providers, AI/LLM providers, marketing/BI, APM, payment/finance integrations, and child subprocessors.

An example relationship entry:

```yaml
processor_relationship:
  relationship_ref: PROC-TEST-OCR-104
  legal_entity_ref: VENDOR-TEST
  service_account_ref: OCR-PRODUCT-ACCOUNT-TEST
  product_tier_ref: APPROVED-TIER
  region_scope_refs: [REGION-TEST-A]
  role_by_activity_ref: PROCESSOR-ROLE-DECISION
  purpose_ref: CASE_VERIFICATION
  field_category_scope_refs: [IDENTITY_IMAGE]
  contract_ref: DPA-TEST-V3
  subprocessor_manifest_ref: SUBPROCESSORS-TEST-V2
  retention_and_deletion_terms_ref: PROCESSOR-RETENTION-TEST
  account_configuration_evidence_ref: EVID-ACCOUNT-SETTINGS-104
  current_copy_visibility: PARTIAL_ATTESTED
  unknown_copy_owner_ref: PROCESSOR-RELATIONSHIP-OWNER
```

**A vendor ACK receiving a deletion request does not equal deleting all targets**; a vendor compliance certificate does not replace inspecting actual accounts/products/processing activities. Where direct visibility is lacking, record the attestation source, caveats, owner, and follow-up—do not automatically report zero copies.

## 22. AI, RAG, analytics, and derived data

| Group | Assets requiring inventory | Risk |
| --- | --- | --- |
| Training/evaluation | Files, labels, annotations | Wrong purpose/copy from source |
| Prompts/tool payloads | Context, tool results | Raw identity/log content |
| Model outputs | Summaries/transcripts/scores | Derived PII |
| Embeddings | Vectors with source references | Linkability/source retention |
| RAG | Chunks, indexes, caches | ACL/tenant mismatch |
| Feature stores | IDs, risk scores, inferred attributes | Sensitive derived data |
| BI/warehouse | Aggregates, joins, exports | Re-identification/small groups |
| OCR | Images→text/annotations | Vendor and derived copies |
| Evaluator/trace sinks | Prompt/output records | Hidden processors |
| Model artifacts | Checkpoints/adapters | Memorization/unlearning limits |

Attach `sourceAssetRefs`, purpose, model/transform versions, classification inheritance, data-use/training/retention settings, retrieval ACL, deletion target propagation, processor/subprocessor refs, backups, and evidence.

An embedding without raw email can still be linkable. Deleting source files does not automatically prove model weights have unlearned; store assurance targets/methods separately.

## 23. Shadow data and uncataloged assets

**Shadow data** commonly appears through manual exports, new cloud resources, SaaS share links, migration staging, developer notebooks, and third-party routes.

```mermaid
flowchart TD
  D["Discover unregistered asset/flow"] --> R["Risk triage; restrict if necessary"]
  R --> ID{"Authoritative asset identity found?"}
  ID -- "Yes" --> C["Attach new copy/instance and lineage"]
  ID -- "No" --> N["Register provisional asset and owner"]
  C --> P["Purpose/classification/access/retention review"]
  N --> P
  P --> V["Verify controls and evidence"]
  V --> G["Close or escalate gaps; retain correction history"]
```

### Indicators

- Unregistered bucket/table/topic/CI artifact.
- Unknown external SaaS domain in egress logs.
- New BI/CSV export without recipient mapping.
- Public CDN path unmapped to a logical asset.
- Raw incident/support attachment.
- Deprecated backup repository.
- New AI provider/model eval sink.
- Temporary export exceeding TTL.

When reading content is required for verification, perform it within a **restricted, authorized inspection boundary**. Never open public access or download unauthorized data just to “see if it has PII”.

## 24. Coverage: the denominator must come from an independent source

The ratio `registered / registered` is always 100%, which is meaningless.

Let \(P\) be the set of **distinct logical assets** within production scope built from discovered resources, architecture/processing expectations, catalog reconciliation, and approved exclusions at snapshot \(T\). Let \(V(a,T)\) be the set of complete/verified inventory conditions for asset \(a\).

\[
\operatorname{InventoryReadinessRate}(P,T)=
\frac{\sum_{a\in P}\mathbf{1}[V(a,T)]}{|P|}.
\]

If an in-scope cloud/processor source cannot yet be scanned, this rate applies **within the observed scope**, not organization-wide.

Separate rates:

- **Discovery coverage:** systems/accounts/regions adequately scanned.
- **Registration coverage:** discovered assets having canonical refs.
- **Owner coverage:** verified owners, not just name strings.
- **Classification coverage:** current category/label per policy.
- **Purpose/retention coverage:** current decisions.
- **Lineage/recipient coverage:** copies/flows mapped.
- **Freshness:** observation/verification still valid.
- **Production-readiness rate:** **joint predicate** per asset.

**Do not average component rates.** Ownership=95% and classification=95% can both be true while only 90% of assets have both.

## 25. Completeness, accuracy, freshness, and confidence

| Dimension | Check question |
| --- | --- |
| Completeness | Have all sources/accounts/regions and copy types been discovered? |
| Accuracy | Are asset identity/tenant/owner/label truly accurate? |
| Freshness | Have source schema/processor/region changed since last review? |
| Lineage quality | Are upstream/downstream/source revisions valid? |
| Evidence adequacy | Are method/actor/version/time appropriate for the assertion? |
| Authorization | Does the reviewer have approval authority? |
| Coverage | Did the scanner have permissions and complete pagination? |
| Data minimization | Does the inventory contain excess raw PII or only refs? |
| Exception validity | Do N/A/hold/exclusion have decisionRef/expiry? |
| Reconciliation | Are there discrepancies between source discovery and registry? |

A record may have **high-confidence source identity**, yet **unknown processor backups**. Do not use a single overall trust score to hide critical gaps. `lastObservedAt` differs from `lastVerifiedAt`; an asset being re-detected does not mean its classification/purpose/retention was re-reviewed.

## 26. Dashboard metrics and quality gates

| Metric | Unit | Read alongside |
| --- | --- | --- |
| `expected_systems_total` | Systems/accounts | Scope/version |
| `successfully_scanned_systems` | Systems/accounts | IAM/health/freshness |
| `registered_assets_total` | Logical assets | Population source |
| `unregistered_discovered_assets` | Logical assets | Do not exclude from denominator |
| `unknown_owner_assets` | Assets | Risk/backlog |
| `unclassified_sensitive_candidates` | Assets/fields | Confidence |
| `purpose_unmapped_assets` | Assets | Decision pending |
| `retention_policy_missing_assets` | Assets | Lifecycle gate |
| `copy_manifest_unknown_targets` | Copy groups | No automatic safe |
| `unreviewed_vendor_flows` | Relationships | Contract/region |
| `stale_inventory_entries` | Assets | Age/source revision |
| `schema_drift_findings` | Events/assets | Change trigger |
| `active_public_exposure_candidates` | Assets/paths | Needs effective check |
| `deletion_manifest_gaps` | Requests/copies | Not completion |
| `audit_evidence_coverage` | Controls/assets | Accepted evidence |
| `asset_inventory_readiness_rate` | Eligible assets | Joint predicate |

If 100% of assets are registered but only 60% of systems were scanned, **there is no basis to claim inventory completeness**. Do not lower the unregistered count by disabling scanners or excluding hard-to-handle systems from scope.

## 27. Reconciling source discovery with inventory registry

| Comparison pair | Detects |
| --- | --- |
| Cloud asset API ↔ storage registry | Unregistered buckets/files/replicas |
| Information schema ↔ catalog | New tables/columns |
| Broker/schema registry ↔ pipeline map | Unknown topics/consumers |
| Runtime APIs ↔ dataflow registry | Old/new endpoints |
| Egress domain list ↔ approved processor | Shadow vendor |
| IAM/access logs ↔ asset refs | Unknown identities |
| Backup manifests ↔ copy graph | Untracked snapshots |
| ETL/CDC DAGs ↔ source/target edges | Hidden derived copies |
| CI/QA artifacts ↔ synthetic registry | Unauthorized prod clones |
| AI/RAG indexes ↔ source assets | Unknown chunks/derived data |
| Deletion ledger ↔ current store | Reintroduced records |
| SaaS admin shares ↔ recipient register | External link exposure |

Findings may be `DISCOVERED_NOT_REGISTERED`, `REGISTERED_NOT_OBSERVED`, `FIELD_UNCLASSIFIED`, `PURPOSE_MISSING`, `COPY_UNKNOWN`, `PROCESSOR_UNAPPROVED`, `EVIDENCE_STALE`, and `SCANNER_PERMISSION_FAILURE`.

**Registered-not-observed** may occur because the source was deleted, moved, the scanner lost permissions, or an alias is stale. Must resolve via source evidence and event time; do not delete entries automatically to make percentages look better.

## 28. Risk-based prioritization: do not treat all gaps equally

| Finding | Risk signal | Next action |
| --- | --- | --- |
| Restricted asset without owner | High governance risk | Immediate owner/escalation |
| Public restricted object | Possible exposure | Safe verification/containment |
| Unknown processor receiving identity images | Unauthorized sharing risk | Restrict/review contract |
| Tombstoned source still in RAG | Deletion violation risk | Index/ledger reconciliation |
| Live credential in log | Critical security | Revoke and remediate |
| Unmapped backup | Restore/retention risk | Copy inventory/gate |
| Missing retention policy | Unbounded storage risk | Legal/owner decision |
| Synthetic fixture missing description | Lower risk if provenance known | Metadata remediation |
| Scanner access lost | Unknown scope | Restore visibility, never report zero |
| Approved public brochure | May be intended | Check publication revision/approval |

Severity depends on **classification, purpose, reachable paths, recipients, and business impact**. A single high-impact finding, even on one asset, can be a hard stop.

## 29. Inventory states and workflow

```mermaid
stateDiagram-v2
  [*] --> DISCOVERED
  DISCOVERED --> IDENTITY_RECONCILIATION
  IDENTITY_RECONCILIATION --> REGISTERED
  IDENTITY_RECONCILIATION --> UNKNOWN_SCOPE
  REGISTERED --> OWNER_REVIEW
  OWNER_REVIEW --> POLICY_MAPPING
  POLICY_MAPPING --> CONTROL_VERIFICATION
  CONTROL_VERIFICATION --> PRODUCTION_READY: Required gates pass
  CONTROL_VERIFICATION --> PENDING_REMEDIATION: Missing/failed
  PENDING_REMEDIATION --> OWNER_REVIEW
  PRODUCTION_READY --> STALE: Schema/region/purpose change
  STALE --> OWNER_REVIEW
  PRODUCTION_READY --> RETIRED_REVIEW: Decommission
  RETIRED_REVIEW --> COPY_PENDING: Backup/hold/processor
  COPY_PENDING --> VERIFIED_DISPOSITION
  VERIFIED_DISPOSITION --> [*]
  UNKNOWN_SCOPE --> IDENTITY_RECONCILIATION
```

- Scanners detect **candidate facts**, not policy approvals.
- Canonicalization must preserve tenant isolation.
- Owner/classification/purpose decisions require authority.
- Validation needs runtime/evidence, not trusting client `ready=true`.
- Unknown/PENDING have an owner/due/next action.
- Schema changes invalidate corresponding reviews.
- Decommissioning does not mean backups/copies are deleted.
- Correction history is append-only/versioned.

## 30. Evidence to sign off “Data inventory established”

| Assertion | Evidence | Do not infer |
| --- | --- | --- |
| Scope approved | Source/system/account/region inventory, owner | Every shadow source discovered |
| Discovery complete | Run, permissions, pagination/health results | Not seen = does not exist |
| Canonical identities | Reconciliation/dedup report | Hash suffices for business identity |
| Owners confirmed | Current reviewer/owner references | Name string is approval |
| Classification current | Rule/policy/source revision/tests | Regex no-match = PUBLIC |
| Purpose mapped | Activity/field-purpose decisions | Schema exists = purpose exists |
| Retention/hold set | Effective policies/exception decisions | TTL set = physical erase |
| Deletion tracked | Tombstone/target verification | API 202 = all copies erased |
| Access/sharing safe | IAM/egress/tenant/processor checks | Git config = runtime |
| Copies covered | Log/CI/AI/backup/vendor inventories | Catalog table = all data |
| Gaps reported | Finding ledger and owner | Exceptions auto-valid |
| Freshness proven | Observed/verified/review times | One scan suffices forever |
| Release decision | Authorized policy-version sign-off | File exists = production ready |

The evidence registry should store **refs and results**, keeping raw artifacts in a vault with restricted permissions/access and separate retention. Do not copy sensitive records into an audit spreadsheet.

## 31. Production release gates: hard stops and conditional acceptance

Risk-based hard stops typically include:

- Restricted data without owner/classification.
- Confirmed unauthorized cross-tenant read.
- Unapproved public share of sensitive data.
- Unapproved processor/region/field route.
- Raw tokens/identity payloads in forbidden logs.
- Deleted records replayed/restored into serving.
- Missing retention/deletion/hold policy on critical sources.
- Core scanner lacks permissions while dashboard asserts all clear.
- Unidentified source/processor for a high-risk flow.
- Unauthorized exception/risk acceptance.

Reviewable gaps may include unstandardized descriptions, synthetic-only fixtures lacking periodic review, validly retained backup archives with pending attestation, or lower-tier processor visibility limits approved by authority/risk owner.

**There is no universal 95% threshold for every system.** One high-risk asset lacking evidence can block a release even with a 99% overall rate.

```text
INVENTORY_GATE_STATE:
  PASS_WITH_SCOPE
  FAIL_HARD_STOP
  PENDING_REVIEW
  UNKNOWN_INCOMPLETE_VISIBILITY
  APPROVED_EXCEPTION_WITH_EXPIRY

Required:
  scopeRef, populationRef, policyVersion, sourceEvidenceRefs,
  lastVerifiedAt, reviewerRef, limitationsRef, openFindingRefs
```

## 32. Who signs off production readiness?

| Team | Responsibility | Evidence |
| --- | --- | --- |
| Data owner | Category/purpose/owner validation | Attestation and field-purpose map |
| Platform | All declared systems discovered | Discovery manifests, scanner health |
| Security | IAM, public, tenant, egress | Effective negative tests |
| Privacy/legal | Retention/hold/rights/contracts | Authorized decision refs |
| App/API | Schemas, fields, logs, flows | Projection and no-raw tests |
| Analytics/AI | Derived data and vendor settings | Lineage/ACL/processor evidence |
| Backup/DR | Copies, expiry, restore gate | Snapshot/restore tests |
| Processor owner | SaaS accounts, subcontractors | DPA/product/account refs |
| QA/CI | Synthetic provenance and cleanup | Fixture registry/artifact scans |
| Governance/audit | Method/scope/freshness review | Evidence and exceptions package |
| Operations | Alerts/runbooks and ownership | Monitoring and on-call docs |

One reviewer does not replace another team's controls. Sign-off must record **exact scope/time/version**, avoiding indefinite approvals after system changes.

## 33. When inventory is incomplete: fail-safe and backlog

1. Record the exact missing field/system/source/copy/owner.
2. Classify risk by category, recipients, access, criticality.
3. Restrict high-risk egress/serving per authority.
4. Assign owner, due date, and next action; never leave UNKNOWN forever.
5. Check collector permissions, pagination, and source availability.
6. Reconcile architecture, contracts, brokers, backups, and dataflows.
7. Create provisional asset/copy IDs without using raw subject refs.
8. Review classification/purpose/retention/hold.
9. Verify runtime controls if the finding is relevant.
10. Version corrections and update relevant gates/metrics.
11. Do not silently drop “difficult assets” from the denominator.
12. Retest negative/synthetic cases after remediation.

An empty inventory is not evidence of no data unless it is proven the source contains no assets within the declared scope.

## 34. Maintaining inventory via CI/CD and change management

Changes that make old reviews stale:

- New DB column, endpoint/GraphQL field, topic/webhook.
- New SaaS/processor/subprocessor/region/tenant.
- Schema/label/policy/model/SDK upgrade.
- Enabling raw trace/log attributes.
- Backup retention or replication changes.
- AI/RAG ingesting new sources/chunk strategies.
- Business purpose/legal obligation changes.
- Restore/migration/rollback creating historical copies.
- CI environment cloned from production.
- Scanner loses permissions or collector changes.
- External sharing default changed to anyone-with-link.

```text
Proposed schema/route/vendor change
  -> detect affected assets/fields/copy edges
  -> review purpose, classification, retention, access
  -> update inventory draft and owner approval
  -> run synthetic negative tests
  -> deploy versioned config
  -> reconcile runtime discovery
  -> renew evidence and acceptance gate
  -> monitor drift and unexpected recipients
```

Git/IaC is a good source for **declared resources**, but does not automatically know about manual cloud copies, vendor exports, emitted logs, and runtime shadow resources.

## 35. Protecting the inventory and evidence registry itself

An inventory can reveal topology, sensitive data locations, tenant structure, bucket paths, processors, access models, retention/deletion schedules, and incident findings.

- Opaque assetRef/copyRef/sourceRef; no raw subject email/phone.
- Field allowlists and restricted free-text `notes`.
- Restricted evidence vault instead of raw samples in the registry.
- RBAC/ABAC by purpose/tenant/role and time-bound reviews.
- Audit views/exports/changes and auditor/vendor access expiry.
- Encryption/key lifecycle and secure transport.
- No bearer tokens/signed URLs in general metadata.
- Protection against injection/CSV formula, malicious attachments.
- Versioned source attestations/corrections and integrity checks.
- Retention/hold/deletion policy for metadata and backups.
- Executive dashboard aggregates without exposing vulnerable URLs.

**The inventory must not itself become a shadow PII repository.** Every export of the registry also has a recipient/purpose/retention requiring governance.

## 36. YAML: policy for the production data inventory gate

The specification below is a **draft pending approval**, not a self-scanning and self-enforcing system.

```yaml
production_data_inventory:
  policy_id: DATA-INVENTORY-PROD-GATE-V1
  state: DRAFT_FOR_REVIEW
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-governance-owner

  scope:
    system_account_region_manifest: required
    production_and_prod_derived_copies: required
    legacy_decommissioned_systems: required_or_reconciled
    processor_subprocessor_inventory: required_or_unknown
    source_and_target_environment_refs: required
    exclusions_with_authority_and_expiry: required

  identity:
    canonical_asset_ref: required
    source_system_and_revision_ref: required
    tenant_namespace_or_appropriate_scope: required
    physical_copy_and_version_refs: required_where_applicable
    dedup_across_source_aliases: required
    no_raw_person_identifier_in_asset_ref: true

  governance:
    accountable_data_owner_ref: required
    technical_owner_ref: required
    processing_activity_and_purpose_ref: required
    classification_category_and_policy_version: required
    field_level_sensitive_mapping: required_where_applicable
    access_policy_and_review: required
    processor_contract_product_region_ref: required_where_applicable

  lifecycle:
    retention_policy_ref: required
    deletion_target_and_tombstone_ref: required_where_applicable
    legal_hold_scope_review_ref: required_if_applicable
    backups_and_restore_gate: required_where_applicable
    dev_test_copy_provenance: required_where_applicable
    unknown_data_or_copy_locations: PENDING_REVIEW

  evidence:
    discovery_source_and_collector_ref: required
    scan_permission_health_and_pagination: required
    source_event_and_capture_timestamps: required
    evidence_method_and_scope_ref: required
    owner_review_and_last_verified_at: required
    freshness_policy_ref: required
    population_coverage_and_gaps: required
    no_raw_pii_or_live_credentials_in_registry: true
    restricted_evidence_vault: required_if_content_needed

  production_gate:
    hard_stops:
      - unowned_restricted_data
      - unapproved_sensitive_public_sharing
      - cross_tenant_access_confirmed
      - unauthorized_processor_or_data_region
      - deleted_data_served_from_current_target
      - critical_inventory_source_unobservable
    unknown_does_not_equal_pass: true
    exception_requires_scope_authority_expiry: true
    cutover_review_refs: required
    post_launch_drift_monitoring: required

  governance_approval:
    approval_ref: null
    required_reviewers:
      - data-owner
      - service-owner
      - security
      - privacy-and-legal
      - platform-operations
```

**Note:** `DRAFT_FOR_REVIEW` and `approval_ref: null` are the states of this example, not proof the policy has been enforced. Do not treat `required_where_applicable` as N/A without a decisionRef proving the asset has no corresponding target.

## 37. YAML: evidence package when signing off the checklist

A package should not contain raw customer records:

```yaml
inventory_readiness_evidence:
  package_ref: INV-PACK-TEST-2026-11
  audit_scope_ref: CASE-PLATFORM-PRODUCTION-TEST
  policy_ref: DATA-INVENTORY-PROD-GATE-V1
  snapshot_at: "2026-11-30T09:00:00Z"
  environment_scope:
    production_account_manifest_ref: ACCOUNTS-TEST-V3
    processor_scope_ref: PROCESSORS-TEST-V2
  population:
    expected_systems: 9
    scanned_systems: 8
    observed_logical_assets: 15
    registered_assets: 14
    ready_assets: 9
    no_scan_systems: 1
  discovery:
    collector_refs:
      - CLOUD-DISCOVERY-TEST
      - DATABASE-SCHEMA-DISCOVERY-TEST
      - PROCESSOR-ATTESTATION-TEST
    source_health_report_ref: SCAN-HEALTH-TEST-104
    asset_reconciliation_ref: RECONCILE-TEST-104
  policy_checks:
    owner_review_ref: OWNER-REVIEW-TEST-104
    classification_review_ref: CLASS-REVIEW-TEST-104
    purpose_retention_review_ref: PURPOSE-RETAIN-TEST-104
    copy_lineage_check_ref: COPY-GRAPH-TEST-104
    access_and_egress_check_ref: ACCESS-TEST-104
  findings:
    - FIND-UNREGISTERED-TEST-104
    - FIND-UNOWNED-TEST-104
    - FIND-UNCLASSIFIED-TEST-104
    - FIND-PURPOSE-TEST-104
    - FIND-RETENTION-TEST-104
    - FIND-PROCESSOR-TEST-104
  gate:
    decision: NOT_APPROVED
    reason: OPEN_GAPS_AND_MISSING_SOURCE_COVERAGE
    reviewer_ref: null
    limitations_ref: SCOPE-LIMITATIONS-TEST-104
    next_action_ref: REMEDIATE-RECONCILE-TEST-104
  raw_personal_data_embedded: false
```

The numbers are a **synthetic case study** explained at the end. A package stating `ready_assets: 9` does not automatically prove 9 assets passed; it requires linked per-asset method/time/evidence/owner and exact policy criteria.

## 38. JSON Schema for an inventory metadata record

The illustrative schema helps reject arbitrary payloads, but **cannot inspect actual data inside the source**.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ProductionDataInventoryAssetV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "assetRef", "assetType", "sourceSystemRef",
    "environment", "ownerRef", "classificationRef",
    "purposeRef", "retentionPolicyRef", "discoveryMethodRef",
    "lastObservedAt", "inventoryState"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "assetRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "assetType": {
      "enum": [
        "DATABASE", "TABLE", "OBJECT_GROUP", "MESSAGE_STREAM",
        "API_DATAFLOW", "CACHE", "SEARCH_INDEX", "LOG_SINK",
        "BACKUP_GROUP", "EXTERNAL_SAAS_COPY", "AI_DERIVED_DATASET",
        "TEST_ARTIFACT", "OTHER_WITH_REVIEW"
      ]
    },
    "sourceSystemRef": {"type": "string", "minLength": 1, "maxLength": 120},
    "sourceRevisionRef": {"type": "string", "maxLength": 120},
    "environment": {"type": "string", "maxLength": 60},
    "tenantScopeRef": {"type": "string", "maxLength": 120},
    "regionRef": {"type": "string", "maxLength": 100},
    "ownerRef": {"type": "string", "maxLength": 100},
    "technicalOwnerRef": {"type": "string", "maxLength": 100},
    "classificationRef": {"type": "string", "maxLength": 100},
    "classificationPolicyRef": {"type": "string", "maxLength": 100},
    "dataCategoryRefs": {
      "type": "array",
      "uniqueItems": true,
      "items": {"type": "string", "maxLength": 80}
    },
    "purposeRef": {"type": "string", "maxLength": 100},
    "processingActivityRef": {"type": "string", "maxLength": 100},
    "retentionPolicyRef": {"type": "string", "maxLength": 100},
    "holdDecisionRef": {"type": "string", "maxLength": 100},
    "deletionPolicyRef": {"type": "string", "maxLength": 100},
    "copyManifestRef": {"type": "string", "maxLength": 100},
    "accessPolicyRef": {"type": "string", "maxLength": 100},
    "discoveryMethodRef": {"type": "string", "minLength": 1, "maxLength": 100},
    "evidenceRef": {"type": "string", "maxLength": 100},
    "lastObservedAt": {"type": "string", "format": "date-time"},
    "lastVerifiedAt": {"type": "string", "format": "date-time"},
    "inventoryState": {
      "enum": [
        "DISCOVERED", "REGISTERED", "PENDING_OWNER_REVIEW",
        "PRODUCTION_READY_WITH_SCOPE", "STALE", "UNKNOWN",
        "UNREGISTERED", "RETIRED_WITH_COPIES"
      ]
    },
    "gapRefs": {
      "type": "array",
      "uniqueItems": true,
      "items": {"type": "string", "maxLength": 100}
    }
  }
}
```

### Additional checks beyond JSON Schema

1. Authenticated collector identity and authorization.
2. Canonical `assetRef` within the correct source/account/tenant.
3. `ownerRef` pointing to a verified owner.
4. `classificationRef` backed by effective policy and source evidence.
5. `purposeRef`/retention aligned with the processing activity.
6. Event/source versions and timestamps are trusted, not backdated by client.
7. `PRODUCTION_READY_WITH_SCOPE` created only by an authorized workflow.
8. `evidenceRef` exists in the restricted registry with valid method/freshness.
9. Copy/recipient/processor relationships verified.
10. No signed URLs/tokens/raw subject IDs in refs.
11. N/A requires authorized review and scope binding.
12. `format: date-time` may require enabling validator options.
13. Duplicate JSON keys, Unicode, oversized fields/error logs.
14. Source scanner completeness and permission health.
15. Data retention/deletion of the inventory entry itself.

**Schema validation PASS ≠ production-ready data inventory.**

## 39. PostgreSQL: inventory, discovery, and copy lineage model

The minimal model below illustrates separating the **authoritative inventory** from **observations** and **gaps**.

```sql
CREATE TABLE inventory_sources (
    source_ref         TEXT PRIMARY KEY,
    source_type        TEXT NOT NULL,
    environment_ref    TEXT NOT NULL,
    account_ref        TEXT NOT NULL,
    region_ref         TEXT,
    expected_scope_ref TEXT NOT NULL,
    owner_ref          TEXT NOT NULL,
    discovery_policy_ref TEXT NOT NULL
);

CREATE TABLE inventory_assets (
    asset_ref          TEXT PRIMARY KEY,
    source_ref         TEXT NOT NULL REFERENCES inventory_sources(source_ref),
    tenant_scope_ref   TEXT NOT NULL,
    asset_type         TEXT NOT NULL,
    source_revision_ref TEXT,
    owner_ref          TEXT,
    technical_owner_ref TEXT,
    classification_ref TEXT,
    purpose_ref        TEXT,
    retention_policy_ref TEXT,
    deletion_policy_ref TEXT,
    copy_manifest_ref  TEXT,
    inventory_state    TEXT NOT NULL,
    last_owner_review_at TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE inventory_discovery_runs (
    run_ref            TEXT PRIMARY KEY,
    source_ref         TEXT NOT NULL REFERENCES inventory_sources(source_ref),
    collector_ref      TEXT NOT NULL,
    started_at         TIMESTAMPTZ NOT NULL,
    completed_at       TIMESTAMPTZ,
    run_state          TEXT NOT NULL,
    permission_state   TEXT NOT NULL,
    pagination_complete BOOLEAN NOT NULL DEFAULT FALSE,
    evidence_ref       TEXT
);

CREATE TABLE inventory_observations (
    observation_ref    TEXT PRIMARY KEY,
    run_ref            TEXT NOT NULL REFERENCES inventory_discovery_runs(run_ref),
    canonical_asset_ref TEXT NOT NULL,
    physical_instance_ref TEXT NOT NULL,
    source_revision_ref TEXT,
    observed_at        TIMESTAMPTZ NOT NULL,
    evidence_ref       TEXT NOT NULL
);

CREATE TABLE inventory_lineage_edges (
    edge_ref           TEXT PRIMARY KEY,
    from_asset_ref     TEXT NOT NULL REFERENCES inventory_assets(asset_ref),
    to_asset_ref       TEXT NOT NULL REFERENCES inventory_assets(asset_ref),
    purpose_ref        TEXT NOT NULL,
    transform_ref      TEXT,
    recipient_ref      TEXT,
    copy_type          TEXT NOT NULL,
    policy_ref         TEXT NOT NULL,
    evidence_ref       TEXT
);

CREATE TABLE inventory_findings (
    finding_ref        TEXT PRIMARY KEY,
    source_ref         TEXT NOT NULL REFERENCES inventory_sources(source_ref),
    asset_ref          TEXT,
    reason_code        TEXT NOT NULL,
    severity_ref       TEXT NOT NULL,
    finding_state      TEXT NOT NULL,
    owner_ref          TEXT,
    next_action_ref    TEXT,
    observed_at        TIMESTAMPTZ NOT NULL,
    evidence_ref       TEXT
);

CREATE TABLE inventory_readiness_decisions (
    decision_ref       TEXT PRIMARY KEY,
    asset_ref          TEXT NOT NULL REFERENCES inventory_assets(asset_ref),
    policy_ref         TEXT NOT NULL,
    decision_state     TEXT NOT NULL,
    decision_at        TIMESTAMPTZ NOT NULL,
    reviewer_ref       TEXT NOT NULL,
    evidence_bundle_ref TEXT NOT NULL,
    limitations_ref    TEXT
);
```

### Limitations and production improvements

- Global `asset_ref` can use UUID/namespace; tenant scope is mandatory for authority.
- Source/target/copies are not always 1:1; lineage needs version/event history.
- Current `inventory_assets.inventory_state` is only a materialization; maintain **append-only decisions**.
- Must track owner/classification/retention versioned effective times.
- Physical copy records need relationships to asset/processor/backup.
- RLS/ACL, immutable evidence, validated enums, indexes, partitions, constraints.
- Scanner `permission_state` and pagination distinguish no observations from no assets.
- Inventory source is the expected source; must reconcile with cloud/architecture registry.
- No raw production PII in registry; refs remain sensitive and require permissions.
- Source schema changes must invalidate affected readiness decisions.
- Foreign keys **do not prove the discovered population is complete**.
- Event/observation times need provenance and correction records.

## 40. SQL: finding discovered but unregistered assets

Reconcile by canonical refs and source identity:

```sql
SELECT DISTINCT
    r.source_ref,
    o.canonical_asset_ref
FROM inventory_observations o
JOIN inventory_discovery_runs r
  ON r.run_ref = o.run_ref
LEFT JOIN inventory_assets a
  ON a.asset_ref = o.canonical_asset_ref
 AND a.source_ref = r.source_ref
WHERE r.run_state = 'COMPLETED'
  AND r.permission_state = 'AUTHORIZED'
  AND r.pagination_complete = TRUE
  AND a.asset_ref IS NULL;
```

The query considers only **observations from runs reported COMPLETED**. It does not detect a source that was completely unscanned or lacked permissions. **Do not use an empty query result to infer 100% inventory coverage.**

### Registered assets missing core metadata

```sql
SELECT
    asset_ref,
    source_ref,
    inventory_state,
    owner_ref,
    classification_ref,
    purpose_ref,
    retention_policy_ref
FROM inventory_assets
WHERE owner_ref IS NULL
   OR classification_ref IS NULL
   OR purpose_ref IS NULL
   OR retention_policy_ref IS NULL;
```

These are **candidate gaps**, not automatic violations: an asset might not need separate retention if it has a verified inherited policy. Still, `NULL` must not be automatically treated as N/A; policy decisionRefs are required.

### Detecting insufficiently scanned sources

```sql
SELECT s.source_ref
FROM inventory_sources s
WHERE NOT EXISTS (
    SELECT 1
    FROM inventory_discovery_runs r
    WHERE r.source_ref = s.source_ref
      AND r.run_state = 'COMPLETED'
      AND r.permission_state = 'AUTHORIZED'
      AND r.pagination_complete = TRUE
      AND r.completed_at IS NOT NULL
);
```

This query does not check evidence freshness; production needs thresholds per `discovery_policy_ref` and as-of snapshot, rather than a single window for all sources.

## 41. SQL: checking freshness and effective readiness

Assume reporting cutoff is `2026-11-30T12:00:00Z`. The query below shows latest decisions, **without automatically proving** the policy/approval is still valid:

```sql
WITH latest_decision AS (
    SELECT
        asset_ref, policy_ref, decision_state,
        decision_at, reviewer_ref,
        ROW_NUMBER() OVER (
            PARTITION BY asset_ref ORDER BY decision_at DESC, decision_ref DESC
        ) AS rn
    FROM inventory_readiness_decisions
    WHERE decision_at <= TIMESTAMPTZ '2026-11-30T12:00:00Z'
)
SELECT
    a.asset_ref,
    a.source_ref,
    a.owner_ref,
    a.classification_ref,
    a.purpose_ref,
    a.retention_policy_ref,
    d.decision_state,
    d.decision_at
FROM inventory_assets a
LEFT JOIN latest_decision d
  ON d.asset_ref = a.asset_ref AND d.rn = 1
WHERE d.decision_state IS DISTINCT FROM 'PASS_WITH_SCOPE';
```

### Scope limitations

- Latest timestamp does not suffice to verify signer/policy/target evidence.
- Decision may be stale due to source schema/processor changes.
- Missing rows/fields must still be reported.
- A `PASS_WITH_SCOPE` may contain approved exceptions, not meaning all copies were erased.
- Should join to source observation freshness, missing source scope, and open critical findings.
- Do not rely only on current state to reconstruct historical decisions if records are mutated.
- When denominator is empty, rate should be `N/A`, not 100%.

## 42. Python: checking the readiness checklist on synthetic metadata

This illustrative code **has no I/O, does not scan real machines, and does not process production PII**. It receives facts already reconciled by discovery/authority.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable

@dataclass(frozen=True)
class InventoryFact:
    asset_ref: str
    source_ref: str
    registered: bool
    owner_ref: str | None
    classification_ref: str | None
    purpose_ref: str | None
    retention_ref: str | None
    lineage_scope_verified: bool
    evidence_state: str
    last_verified_at: datetime | None

@dataclass(frozen=True)
class InventoryCheck:
    total_discovered: int
    registered: int
    ready: int
    gaps: dict[str, tuple[str, ...]]
    registered_rate: float | None
    readiness_rate: float | None

def inventory_check(
    facts: Iterable[InventoryFact],
    snapshot: datetime,
    allowed_evidence_age: timedelta
) -> InventoryCheck:
    if snapshot.tzinfo is None or snapshot.utcoffset() is None:
        raise ValueError("SNAPSHOT_TIMEZONE_REQUIRED")
    if allowed_evidence_age.total_seconds() <= 0:
        raise ValueError("FRESHNESS_POLICY_INVALID")

    seen = set()
    registered = 0
    ready = 0
    gaps: dict[str, tuple[str, ...]] = {}

    for a in facts:
        # Assume a.source_ref + a.asset_ref uniquely identifies
        # a logical asset in this approved sample scope.
        key = (a.source_ref, a.asset_ref)
        if key in seen:
            raise ValueError("DUPLICATE_CANONICAL_ASSET")
        seen.add(key)

        issues = []
        if a.registered:
            registered += 1
        else:
            issues.append("UNREGISTERED")
        if not a.owner_ref:
            issues.append("OWNER_UNKNOWN")
        if not a.classification_ref:
            issues.append("CLASSIFICATION_UNKNOWN")
        if not a.purpose_ref:
            issues.append("PURPOSE_UNKNOWN")
        if not a.retention_ref:
            issues.append("RETENTION_UNKNOWN")
        if not a.lineage_scope_verified:
            issues.append("LINEAGE_UNVERIFIED")
        if a.evidence_state != "VERIFIED_WITH_SCOPE":
            issues.append("EVIDENCE_NOT_VERIFIED")
        if a.last_verified_at is None:
            issues.append("VERIFICATION_TIME_MISSING")
        elif (
            a.last_verified_at.tzinfo is None
            or a.last_verified_at.utcoffset() is None
            or a.last_verified_at > snapshot
            or snapshot - a.last_verified_at > allowed_evidence_age
        ):
            issues.append("VERIFICATION_STALE_OR_INVALID")

        if issues:
            gaps[a.asset_ref] = tuple(issues)
        else:
            ready += 1

    count = len(seen)
    return InventoryCheck(
        total_discovered=count,
        registered=registered,
        ready=ready,
        gaps=gaps,
        registered_rate=(registered / count if count else None),
        readiness_rate=(ready / count if count else None)
    )

utc = timezone.utc
snapshot = datetime(2026, 11, 30, 12, tzinfo=utc)
recent = datetime(2026, 11, 29, 12, tzinfo=utc)
facts = [
    InventoryFact(
        "ASSET-A", "SOURCE-1", True,
        "OWNER-1", "RESTRICTED", "CASE_VERIFY", "RETAIN-V3",
        True, "VERIFIED_WITH_SCOPE", recent
    ),
    InventoryFact(
        "ASSET-B", "SOURCE-1", False,
        None, "CONFIDENTIAL", "CASE_VERIFY", "RETAIN-V3",
        False, "PENDING", None
    )
]
result = inventory_check(facts, snapshot, timedelta(days=7))
assert result.total_discovered == 2
assert result.registered == 1
assert result.ready == 1
assert result.registered_rate == 0.5
assert result.readiness_rate == 0.5
assert "UNREGISTERED" in result.gaps["ASSET-B"]
```

### Design limitations

- **Inputs must come from trusted discovery+review**; do not let clients self-assign `VERIFIED_WITH_SCOPE`.
- Source scope may have multiple accounts/tenants using the same ID; canonicalization must be ensured before this function.
- The function does not verify scanner completeness; missing sources **not present in facts** must be assessed via separate source-level coverage.
- No deep verification for copy graphs/processors/backups; booleans are only trusted derived facts after review.
- Another policy might allow justified N/A, requiring a decisionRef model rather than hardcoding.
- 7-day freshness is a **fixture**; production is governed by risk/policy/version.
- An empty population returns `None/N/A` rate, not 100%.
- `gaps` key is only assetRef, which can collide across sourceRefs; production keys should use canonical scoped identity.
- Do not treat running pseudocode as having a real production inventory.

## 43. Python: testing failure modes

Continuing definitions from Section 42, using synthetic fixtures:

```python
def fact(ref, **overrides):
    data = dict(
        asset_ref=ref,
        source_ref="SOURCE-X",
        registered=True,
        owner_ref="OWNER-X",
        classification_ref="RESTRICTED",
        purpose_ref="CASE_VERIFY",
        retention_ref="RETAIN-V3",
        lineage_scope_verified=True,
        evidence_state="VERIFIED_WITH_SCOPE",
        last_verified_at=recent
    )
    data.update(overrides)
    return InventoryFact(**data)

def check(*rows):
    return inventory_check(rows, snapshot, timedelta(days=7))

def test_ready_asset():
    out = check(fact("A"))
    assert out.ready == 1

def test_missing_owner_is_not_ready():
    out = check(fact("B", owner_ref=None))
    assert out.ready == 0
    assert "OWNER_UNKNOWN" in out.gaps["B"]

def test_unknown_copy_lineage():
    out = check(fact("C", lineage_scope_verified=False))
    assert "LINEAGE_UNVERIFIED" in out.gaps["C"]

def test_scanner_self_claim_not_enough():
    out = check(fact("D", evidence_state="PENDING"))
    assert out.ready == 0

def test_old_review_is_stale():
    old = datetime(2026, 10, 1, tzinfo=utc)
    out = check(fact("E", last_verified_at=old))
    assert "VERIFICATION_STALE_OR_INVALID" in out.gaps["E"]

def test_unregistered_discovered_asset_in_denominator():
    out = check(fact("F", registered=False))
    assert out.total_discovered == 1
    assert out.registered == 0
    assert out.ready == 0

def test_duplicate_asset_is_rejected():
    try:
        check(fact("G"), fact("G"))
    except ValueError as err:
        assert str(err) == "DUPLICATE_CANONICAL_ASSET"
    else:
        raise AssertionError("Expected duplicate failure")

def test_empty_population_is_not_full_compliance():
    out = check()
    assert out.total_discovered == 0
    assert out.readiness_rate is None

for test in (
    test_ready_asset,
    test_missing_owner_is_not_ready,
    test_unknown_copy_lineage,
    test_scanner_self_claim_not_enough,
    test_old_review_is_stale,
    test_unregistered_discovered_asset_in_denominator,
    test_duplicate_asset_is_rejected,
    test_empty_population_is_not_full_compliance
):
    test()
```

**These tests verify the sample algorithm**, not authoritative sources, contracts, actual PII, IAM, or production scope. In this learning activity, the code is written for illustration, not a suite executed on a real system.

## 44. Java/Spring Boot: restricting permissions when ingesting inventory observations

A collector can send a discovery event, but must not unilaterally decide that a data asset is `PRODUCTION_READY`.

```java
package example.inventory;

import java.time.OffsetDateTime;

public record DiscoveryObservation(
    String sourceRef,
    String canonicalAssetRef,
    String physicalInstanceRef,
    String sourceRevisionRef,
    OffsetDateTime observedAt
) {}

public record AuthenticatedCollector(
    String identityRef,
    String environmentRef
) {}

public record InventoryReceipt(
    String observationRef,
    String reviewState
) {}
```

Example service boundary:

```java
package example.inventory;

public final class InventoryObservationIntake {
    private final SourceRegistry sources;
    private final CollectorAuthorizer authorizer;
    private final ObservationStore observations;
    private final AuditEventWriter audit;

    public InventoryObservationIntake(
        SourceRegistry sources,
        CollectorAuthorizer authorizer,
        ObservationStore observations,
        AuditEventWriter audit
    ) {
        this.sources = sources;
        this.authorizer = authorizer;
        this.observations = observations;
        this.audit = audit;
    }

    public InventoryReceipt ingest(
        AuthenticatedCollector caller,
        DiscoveryObservation event
    ) {
        var source = sources.requireApprovedSource(event.sourceRef());
        authorizer.requireCollectorForSource(
            caller,
            source,
            event.canonicalAssetRef(),
            event.physicalInstanceRef()
        );

        var saved = observations.recordAsUnreviewed(
            source, caller.identityRef(), event
        );

        audit.recordMetadataOnly(
            saved.observationRef(),
            source.sourceRef(),
            "ASSET_DISCOVERED_PENDING_REVIEW"
        );

        return new InventoryReceipt(
            saved.observationRef(), "REVIEW_REQUIRED"
        );
    }
}
```

The interfaces/helper classes lack implementations, so **the snippet does not compile standalone**. Production requires authentication/mTLS, tenant/source binding, source-of-truth canonicalization, schema/size/field validation, idempotency, source revision/time ordering, no-raw logs, durable outbox, and separate authz for owner/processor/retention decisions.

**HTTP 202/200 from collector intake only proves the event was received**, not that the asset is classified, approved, or production-safe.

## 45. Synthetic canary: testing data paths without using production PII

A synthetic canary is a fake dataset helping prove discovery, classification, lineage, and negative controls across approved paths.

```json
{
  "fixtureRef": "FIX-INVENTORY-TEST-104",
  "sourceSystemRef": "SYNTHETIC-CASE-API",
  "sourceAssetRef": "DOC-SYNTH-TEST-104",
  "sourceRevision": 12,
  "tenantRef": "TENANT-TEST-A",
  "classificationRef": "RESTRICTED_TEST",
  "purposeRef": "CASE_VERIFICATION",
  "fakeContact": "inventory-canary@example.test",
  "fakeDocumentId": "SYNTHETIC_ID_9K2",
  "fakeSecret": "FAKE_INVENTORY_SECRET_9K2",
  "marker": "SYNTHETIC_DATA_INVENTORY_CANARY_9K2",
  "environment": "ISOLATED_SYNTHETIC_TEST"
}
```

### E2E Assertions

```text
GIVEN a synthetic restricted source object
WHEN scanner discovers its source database and object copy
THEN one canonical logical asset is registered
 AND physical instance/copy refs remain separately traceable

GIVEN the same object flows through an approved OCR test processor
WHEN outbound event and resulting derived text are inspected
THEN processor relationship and derived copy appear in lineage
 AND raw fields outside approved purpose are absent from observed sink

GIVEN untrusted client requests classification downgrade to PUBLIC
WHEN inventory/label service processes this input
THEN authoritative source label remains RESTRICTED_TEST
 AND downgrade requires approved authority and exact output scope

GIVEN an unregistered synthetic object is created in test bucket
WHEN discovery reconciliation runs
THEN UNREGISTERED finding is created with owner/next action
 AND production-readiness numerator does not increase

GIVEN a synthetic tenant-B identity requests tenant-A asset
WHEN API/search/backup restore gates are tested
THEN cross-tenant access is denied in tested scope
 AND evidence includes actor/policy/source revision/time

GIVEN source tombstone revision 13
WHEN old snapshot revision 12 or CDC revision 11 is replayed
THEN restored old data cannot enter active serving
 AND inventory/deletion copy state is reconciled

GIVEN a vendor test endpoint returns 202 Accepted
WHEN processor copy inventory has no completion evidence
THEN processor target is PENDING/UNKNOWN, not VERIFIED_DELETED

GIVEN scanner permission is removed from an approved test source
WHEN expected coverage report is generated
THEN source enters SCAN_FAILED_OR_UNKNOWN
 AND dashboard does not report 100% all-source coverage
```

### Limitations

- Canaries check observable sinks/versions/regions/accounts, and do not automatically prove all backups/vendor internal copies are deleted.
- Exact-marker scans may miss encrypted, hashed, aggregated, or multi-step derived data.
- Test tenant permissions may differ from production; scope must be documented.
- Do not create public buckets containing real people's data to test.
- Do not use live tokens, production customer emails, or real ID document images.
- Test environments, artifacts, logs, and queues also need cleanup/retention.
- A single PASS test does not prove the organization-wide data inventory passes the production gate.

## 46. Test matrix for “Data inventory established”

| ID | Scenario | Expected |
| --- | --- | --- |
| DI-001 | Has table list CSV file but no source scope | NOT_READY |
| DI-002 | Catalog has tables but object storage not inventoried | COVERAGE_GAP |
| DI-003 | Expected cloud account unscanned | UNKNOWN_SYSTEM |
| DI-004 | Scanner lacks IAM permissions | NOT_ZERO_RESULTS |
| DI-005 | API pagination fetches only first page | INCOMPLETE_DISCOVERY |
| DI-006 | Source observation arrives late | Event-time/provenance review |
| DI-007 | Two scanners see the same asset | Canonical dedup |
| DI-008 | Two tenants share the same object filename | Distinct scoped identities |
| DI-009 | Content hashes match but owners differ | Do not auto-merge |
| DI-010 | Asset renamed/moved | Preserve canonical history |
| DI-011 | New physical replica created | Add copyRef/lineage |
| DI-012 | Old logical asset retired, backup remains | RETIRED_WITH_COPIES |
| DI-013 | Unregistered bucket discovered | Finding, not auto PASS |
| DI-014 | Registered asset not observed | Investigate, not auto remove |
| DI-015 | Raw user email used as asset ID | Metadata minimization FAIL |
| DI-016 | Source schema adds identityNumber | Reclassify/field review |
| DI-017 | Label PUBLIC sent by client | Reject authoritative downgrade |
| DI-018 | Restricted source→OCR derived public | Classification inheritance FAIL |
| DI-019 | PII regex finds no image content | Do not claim no PII |
| DI-020 | Nested JSON unknown property contains identifier | Field/content review |
| DI-021 | EXIF location remains after masking | Metadata minimization finding |
| DI-022 | Pseudonymized ID treated as anonymous | Linkability review |
| DI-023 | OwnerRef has name but team does not accept | Ownership unverified |
| DI-024 | Owner changes organization, old review expires | Reassign/review |
| DI-025 | Asset has no processing activity | Purpose gap |
| DI-026 | API transfers full entity for status notification | Data minimization FAIL |
| DI-027 | Analytics group size 1 public export | Reidentification risk |
| DI-028 | Processor receives extra identity field | Egress violation |
| DI-029 | Vendor product/account changes | Contract and inventory refresh |
| DI-030 | New subprocessor not inventoried | Scope gap |
| DI-031 | SaaS anyone-with-link document | Effective sharing review |
| DI-032 | HTTP 200 returns login page | Do not auto-confirm data public |
| DI-033 | Bucket private but CDN cache public | Path-specific finding |
| DI-034 | Object current delete marker, old version readable | Copy/versions incomplete |
| DI-035 | Delete request API returns 202 | Not verified all targets |
| DI-036 | Search index returns tombstoned source | Deletion target FAIL |
| DI-037 | CDC replay from backup resurrects record | Restore/replay FAIL |
| DI-038 | Immutable backup validly retained | Controlled pending expiry |
| DI-039 | Backup restore does not run current ledger | Gate FAIL |
| DI-040 | Retention reset on migration | Policy FAIL |
| DI-041 | Legal hold lacks authority | Reject hold as exception |
| DI-042 | Held evidence deleted against obligation | Preservation finding |
| DI-043 | Expired staging copy still accessible | Lifecycle finding |
| DI-044 | CI artifact contains production image | Test data policy FAIL |
| DI-045 | Test fixture filename synthetic but source is prod | Provenance FAIL |
| DI-046 | Debug log contains fake token marker | No-raw log test FAIL |
| DI-047 | APM collector scrubs but producer logs raw | Upstream copy gap |
| DI-048 | DLQ retains full payload past TTL | Copy/retention finding |
| DI-049 | Observability metrics labels contain email | Metric PII finding |
| DI-050 | AI eval logs unmapped to source purpose | Processing flow gap |
| DI-051 | RAG chunks unmapped to source | Lineage incomplete |
| DI-052 | Vector index fails to enforce tenant filter | Access FAIL |
| DI-053 | Provider training toggle unknown | Vendor settings UNKNOWN |
| DI-054 | Synthetic canary absent at one sink | Scoped PASS only |
| DI-055 | Negative test uses real customer file | Unsafe test design |
| DI-056 | One restricted unowned asset among 1000 | Hard stop candidate |
| DI-057 | 100% registered but 60% systems scanned | No global readiness claim |
| DI-058 | Scanner disabled reduces unregistered count | Metric gaming FAIL |
| DI-059 | N/A set without decisionRef | Exception invalid |
| DI-060 | Stale owner attestation reused | Freshness FAIL |
| DI-061 | LastObserved recent, classification review old | Not automatically current |
| DI-062 | Policy revision changes retention | Refresh affected assets |
| DI-063 | Source/target region changed | Processor residency review |
| DI-064 | New CDC topic unknown to inventory | Discover/register |
| DI-065 | Manual export to new SaaS | Shadow data escalation |
| DI-066 | Audit metadata contains signed URL | Secondary leak |
| DI-067 | Auditor has permanent admin DB access | Least privilege FAIL |
| DI-068 | Inventory exported without retention rules | New copy finding |
| DI-069 | Owner self-attests all systems, discovery fails | Visibility gap |
| DI-070 | Valid owner review covers different asset revision | Version mismatch |
| DI-071 | Row-level ACL exists only in Git, not deployed | Runtime control gap |
| DI-072 | Cross-tenant read succeeds on new API | HARD_STOP |
| DI-073 | Public brochure approved exact revision | Intended public; scope review |
| DI-074 | New revision includes restricted customer data | Revoke/re-review publication |
| DI-075 | Backup object has no restore gate test | PENDING |
| DI-076 | Vendor ACK receipt used as deletion proof | Method overclaim |
| DI-077 | Unknown backup removed from denominator | Coverage manipulation |
| DI-078 | Empty population reported as 100% ready | Metric semantic FAIL |
| DI-079 | One discovery event delivered twice | Idempotent observation |
| DI-080 | Event-time older than latest source revision | Ignore stale overwrite |
| DI-081 | Access logs show unknown service identity | Reconcile actor/asset |
| DI-082 | Contract terms changed but processor inventory stale | Review required |
| DI-083 | Incident forensic vault omitted | Evidence/copy discovery gap |
| DI-084 | Release has critical finding but aggregate rate 99% | Gate BLOCK |
| DI-085 | Reviewer lacks authority to approve exception | Deny |
| DI-086 | Deprecated service still has customer backups | Retired copy tracking |
| DI-087 | CI schema change creates new sensitive field | Pre-release review |
| DI-088 | Inventory PASS with no source evidence | Unsupported claim |
| DI-089 | Root collector outage, dashboard still green | Source-health monitoring FAIL |
| DI-090 | Markdown written and readback passes | Authoring only, not production proof |

### Test methodology

- **Positive:** approved source, owner, purpose, classification, retention, copy graph, evidence.
- **Negative:** unknown accounts, extra fields, wrong tenant, untrusted labels, out-of-scope processors, raw logs, deleted data reintroduction.
- **Fault injection:** scanner IAM failure, partial pagination, stale source revisions, duplicate/out-of-order observations, vendor outage.
- **Integration:** discovery→canonicalization→owner review→policy mapping→verification→release gate.
- **Governance:** exception/hold authority, legal basis, reviewer separation, risk acceptance, retention and audit access.

It is not mandatory to run every combination of service/field/tenant/region to claim 90 cases were tested. A test plan with **risk-based coverage**, specific methods, results, and limitations is required.

## 47. Post-launch monitoring and inventory drift alerts

An inventory table is not a one-time deliverable. Must monitor:

| Trigger | Detection | Owner action |
| --- | --- | --- |
| New resource created | Cloud/schema events | Create/reconcile assetRef |
| New sensitive field | Schema diff/classifier | Classify and map purpose |
| New processor/domain | Egress/contract changes | Review recipient/region |
| New public share | SaaS/storage policy change | Effective exposure triage |
| Scanner source failure | Permission/health check | Restore coverage, mark UNKNOWN |
| Source/target lineage change | CDC/ETL pipeline change | Refresh edges/retention |
| New backup/restore | Backup catalog events | Add copies and gate review |
| AI/RAG new index/provider | Model/ingest config | Add derived assets/ACL |
| New log attribute | SDK/config release | No-raw sink test |
| Data purpose expiry | Retention scheduler | Target deletion review |
| Hold released | Hold event | Re-evaluate retention |
| Source deleted/retired | Asset lifecycle transition | Copy cleanup/reconciliation |
| New support export | DLP/SaaS auditing | Validate purpose/recipient |
| Policy version upgrade | Governance change | Re-review affected assets |

### Alert contents

Only **findingRef, assetRef, classification band, ownerRef, policyRef, sourceRef, observedAt, severity, nextAction** are needed—no raw PII, full signed URLs, or secrets. Alerts must not replace decisions; high-risk paths require a responder to verify within an authorized boundary.

### Preserving history

An asset discovered on Monday whose identity mapping is corrected on Tuesday requires Monday's metrics to be annotated/corrected. Record `event_time`, `observed_at`, `ingested_at`, and source revision to avoid treating backfills as new assets today.

## 48. Case study: production gate with 9 systems and 15 assets

### 48.1. Hypothetical architecture

An identity verification record management platform has **9 systems in production inventory scope**:

1. **Case API** — request/status/identity metadata.
2. **Primary PostgreSQL** — case records.
3. **Object storage** — identity images and versions.
4. **Kafka/CDC** — events, DLQ.
5. **Search/RAG** — indexed derived records.
6. **Logs/APM** — traces/error sinks.
7. **Backup/DR** — snapshots and restore.
8. **OCR SaaS** — external processor/export.
9. **Legacy archive account** — historical files, not yet scanned.

Assume **8/9 systems were fully scanned** and **15 distinct logical assets** were found in the observable portion. Unscanned System 9 may hold additional assets; therefore, the number 15 **is not the organization-wide total**.

### 48.2. Asset population and states

Choose 15 synthetic canonical IDs. For ease of study, each asset has **one primary blocker**; in practice, blockers may overlap.

| Asset | Description | Registration | Primary issue | Gate status |
| --- | --- | --- | --- | --- |
| A01 | Case status table | Yes | None | READY |
| A02 | Approved identity object group | Yes | None | READY |
| A03 | Kafka status topic | Yes | None | READY |
| A04 | Search status index | Yes | None | READY |
| A05 | Internal redacted access log | Yes | None | READY |
| A06 | Approved backup group | Yes | None | READY_WITH_SCOPE |
| A07 | Controlled OCR input | Yes | None | READY |
| A08 | Aggregate BI dataset | Yes | None | READY |
| A09 | Synthetic QA fixture | Yes | None | READY |
| **A10** | New staging object group | **No** | UNREGISTERED | NOT_READY |
| **A11** | Sensitive legacy export | Yes | OWNER_UNKNOWN | NOT_READY |
| **A12** | New OCR free-text dataset | Yes | CLASSIFICATION_UNKNOWN | NOT_READY |
| **A13** | Notification payload archive | Yes | PURPOSE_UNKNOWN | NOT_READY |
| **A14** | Old copied analytics table | Yes | RETENTION_UNKNOWN | NOT_READY |
| **A15** | External SaaS derived copy | Yes | PROCESSOR_SCOPE_UNKNOWN | NOT_READY |

**Assumption:** A01–A09 all have valid owners, purposes, classifications, retentions, source/copy lineage, and scoped evidence; A10–A15 lack conditions as tabulated and have assigned owners handling or triaging them. The IDs and states are **synthetic data**, with no real customers.

### 48.3. Metric calculations

<text>Scanned system coverage:</text>

\[
\frac{8}{9}\times100\%\approx88.9\%.
\]

Registered over discovered rate:

\[
\frac{14}{15}\times100\%\approx93.3\%.
\]

Fully ready over observed population rate:

\[
\frac{9}{15}\times100\%=60\%.
\]

Unready assets: \(15-9=6\), consisting of exactly 1 unregistered, 1 unowned, 1 unclassified, 1 purpose gap, 1 retention gap, and 1 processor gap (in the example dataset). Unscanned systems: **1** — the number of assets possibly inside that system is **UNKNOWN**.

### 48.4. Why has it not passed the production gate?

- A10 has a staging copy not yet reviewed for scope/retention.
- A11 sensitive export lacks an owner, leaving no one accountable for cleanup/access.
- A12 OCR free text is unclassified and may contain identifiers.
- A13 payload archive is not mapped to an approved processing purpose.
- A14 copied analytics table lacks a retention/lifecycle rule.
- A15 derived copy at processor lacks sufficient scope/contract/region/retention evidence.
- Legacy archive account is unscanned, so full-source inventory cannot be claimed.

Depending on policy and risk, A11/A15 or the legacy archive gap may be **hard stops**; one must not report `93.3% registered` and decide PASS when high-risk controls are missing.

### 48.5. Proper report

```text
Metric contract: INVENTORY-READINESS-SCOPED-V1 (synthetic)
Snapshot: 2026-11-30T09:00:00Z
Expected inventory sources: 9
Sources scanned with valid coverage: 8 / 9 = 88.9%
Unscanned sources: 1 (legacy archive account)

Observed distinct logical assets (scanned scope): 15
Canonical registered assets: 14 / 15 = 93.3%
Production-ready in observed scope: 9 / 15 = 60.0%
Not ready: 6
  - A10 unregistered
  - A11 owner unknown
  - A12 classification unknown
  - A13 purpose unknown
  - A14 retention unknown
  - A15 processor scope unknown

Gate decision: NOT_APPROVED
Reasons:
  - Material inventory gaps and unscanned source
  - Classification/purpose/owner/retention and processor gaps

Supported:
  8/9 expected sources scanned
  9/15 observed assets meet the illustrative joint checklist

NOT supported:
  All organization assets inventoried
  All third-party copies verified
  No PII exists outside registered assets
  Every data deletion obligation completed
```

### 48.6. Remediation and verification plan

1. Restore properly scoped discovery permissions for the legacy archive, recording scanner completeness.
2. Register A10 with source/copy/TTL/owner and verified staging cleanup.
3. Assign an accountable owner for A11, checking sensitive export access/retention.
4. Inspect classification of A12 via source/metadata and controlled content review when needed, without copying raw OCR text into the registry.
5. Review A13 field-to-purpose, receiver, and expiry.
6. Assign retention/hold/deletion rules for A14, checking backups/derived copies.
7. Identify exact account/product/region/subprocessor and evidence for processor A15.
8. Reconcile newly discovered assets in system 9; update the valid denominator.
9. Test negative cases for cross-tenant/public paths/tombstone reintroduction.
10. Rerun the inventory joint predicate and record policy-scoped review.
11. Publish the updated dashboard with corrections/unknowns, without silently altering historical reports.
12. Approve the release only if all hard gates/exception rules are satisfied.

## 49. Hands-on exercises

Learners implement on the synthetic model in Section 48:

1. Create an **inventory scope manifest** for 9 systems.
2. Draw the source/target/processor/backup copy graph.
3. Define asset identity and source namespace for 15 logical assets.
4. Record required metadata along with owner/status/verificationRef.
5. Determine valid denominators for system coverage, registration rate, and readiness rate.
6. Calculate 8/9, 14/15, 9/15 and explain the differences.
7. Create YAML inventory policy and evidence package.
8. Create JSON records for A10, A11, A15 without containing raw PII.
9. Build the PostgreSQL schema and query to find unregistered observations.
10. Write queries to find missing owners/classification/purpose/retention.
11. Write a Python test excluding assets missing an owner from the readiness numerator.
12. Write a duplicate identity test for two tenants with the same filename.
13. Design canaries across source/API/log/processor/backups.
14. Test deletion tombstones against replay on synthetic data.
15. Check whether the telemetry pipeline creates a raw copy.
16. Draw the processor/subprocessor flow with contractual scope.
17. List source limitations when the legacy scanner loses permissions.
18. Propose risk-based hard stops and reviewable exceptions.
19. Design ownership handoff and recurring reviews.
20. Draft an incident runbook when a discovered asset is public.
21. Design a release decision document with reviewer/evidence/unknowns.
22. Handle the change trigger when a schema adds a sensitive field.
23. Write an API boundary preventing a collector from self-approving ready.
24. Propose a retention policy for the inventory metadata itself.
25. Write a conclusion without overclaiming.

### Grading rubric

| Criterion | Pass when |
| --- | --- |
| Accurate scope/population | 9 expected sources, 15 observed only across 8 scanned |
| Math | 88.9%; 93.3%; 60% |
| Canonical asset identity | Does not improperly merge tenants/versions |
| Metadata | Owner/classification/purpose/retention/copy refs |
| Governance | Authoritative decision and signed review |
| Privacy | No raw PII/tokens in registry |
| Runtime evidence | Discovery health, ACL, copy/target verification |
| Unknowns | Unscanned source/processor gaps reported |
| Lifecycle | Tombstone, backup/restore/hold/expiry |
| Launch gate | High-risk gaps not masked by averages |
| Change handling | CI/schema/vendor changes invalidate stale reviews |
| Conclusion | Claims only within exact scope and method |

## 50. Common mistakes when reporting “inventory established”

1. **Having an Excel table list means done** → missing object/copy/flow evidence.
2. **Inventory only from CI IaC** → misses runtime/manual exports.
3. **Scanner lacks permissions and reports 0 assets** → visibility failure.
4. **Incomplete pagination fetch** → incomplete population.
5. **Using registered/registered as 100% coverage** → denominator bias.
6. **No canonical IDs** → double counting aliases/versions.
7. **Identical file hashes merged across tenants** → wrong identity/scope.
8. **Inventorying only physical buckets, not logical assets** → loses purpose/owner.
9. **Inventorying only logical assets, not copies** → backup/vendor gaps.
10. **No data owner** → no one decides purpose/retention.
11. **Unverified owner string** → false accountability.
12. **No technical owner** → no one handles remediation.
13. **PII regex no match ⇒ PUBLIC** → false negative.
14. **Not checking OCR/attachments/free text/EXIF** → hidden sensitive data.
15. **Unknown label defaulting to INTERNAL or PUBLIC** → wrong fail-safe.
16. **Hashed email treated as anonymous** → linkability risk.
17. **Not mapping source revision to labels** → stale classification.
18. **No approved purpose** → out-of-scope processing.
19. **Migrating all fields then minimizing later** → unnecessary copies.
20. **Full entity event for consumer needing status** → field oversharing.
21. **Not inventorying API/webhook response schemas** → unknown egress.
22. **Not inventorying cache/CDN** → public/stale data paths.
23. **Omitting Kafka DLQ/CDC/outbox** → hidden replay copies.
24. **Not inventorying logs/APM/errors** → raw PII in telemetry.
25. **Collector scrubbed so producer is safe** → upstream raw buffers.
26. **Not inventorying CI artifacts** → production data in QA.
27. **Synthetic filename proves fake source** → missing provenance.
28. **Not inventorying SaaS shares** → shadow external links.
29. **Vendor certificate proves all tenant settings** → scope mismatch.
30. **Omitting subprocessors from inventory** → incomplete copy graph.
31. **Not reviewing new vendor region** → transfer governance gap.
32. **Not inventorying AI training/eval logs** → unknown derived use.
33. **Embeddings assumed anonymous by default** → source linkability risk.
34. **Deleting source row ⇒ all RAG copies erased** → propagation gap.
35. **Not inventorying old backup versions** → restore resurrection risk.
36. **Backup restore success ⇒ privacy-safe** → missing current ledger gate.
37. **Resetting retention upon system change** → unapproved retention extension.
38. **Legal hold using an indefinite boolean** → lacks authority/review.
39. **Counting DELETE API 202 as data erased** → execution vs verification.
40. **Not monitoring public access on unregistered assets** → security exposure.
41. **Using aggregate score to hide critical findings** → release gate failure.
42. **Freely attaching exceptions to drop difficult assets** → governance gaming.
43. **No owner for UNKNOWN** → infinite backlog.
44. **Missing lastVerifiedAt/version** → stale decisions.
45. **Changing schema without reclassifying** → hidden sensitive fields.
46. **Not checking scanner permission health** → fake green metrics.
47. **Not comparing discovery against architecture expected sources** → unobserved accounts.
48. **Not separating observed asset count from all-org total** → overclaim.
49. **No denominator for processor coverage** → meaningless percentage.
50. **No audit trail for owner/label/purpose changes** → accountability gap.
51. **Raw user email as asset ID** → secondary PII disclosure.
52. **Raw signed URL in evidence** → token leak.
53. **Public inventory dashboard exposing vulnerable topology** → new attack surface.
54. **Keeping evidence indefinitely just to be sure** → violation of minimization/retention.
55. **Not separating approved-public brochure from exposure** → false positive.
56. **Not testing cross-tenant authz** → restricted asset exposed.
57. **Not updating inventory after migration/decommission** → hidden old copies.
58. **One canary pass ⇒ all production safe** → scope overclaim.
59. **No runbook when new asset appears** → non-actionable monitoring.
60. **Markdown readback PASS ⇒ production inventory exists** → confusing authoring with evidence.

## 51. Self-check questions

1. Is having a table list file sufficient to confirm a production-ready data inventory?
2. Does an inventory need to link owner, purpose, classification, retention, and lineage?
3. Do two tenants with the same file hash automatically form the same logical asset?
4. Does a scanner finding no data when lacking permissions prove a source is empty?
5. Must the denominator come from discovery/expected scope rather than only registered assets?
6. Does an owner name automatically prove the accountable owner has reviewed it?
7. Can a data catalog replace the entire copy graph/backups?
8. Should field-level sensitivity of a table containing PII be checked?
9. Can derived OCR text inherit classification from the source image?
10. Does pseudonymization via hashing automatically make data anonymous?
11. Does purpose/processing activity help identify which fields are actually needed?
12. Should a notification service needing status receive a full identity image by default?
13. Can logs/APM and error paths contain PII outside the DB?
14. Does an object delete marker automatically prove all versions are purged?
15. Does a valid legal hold require scope/authority/review?
16. Can a valid backup snapshot still retain data deleted at the source?
17. Must restore check current deletion/retention/hold before serving?
18. Are SaaS shares and processor/subprocessor copies within inventory scope?
19. Can AI/RAG embeddings remain linkable to sensitive sources?
20. Does vendor ACK received mean all backups have been deleted?
21. Can a missing owner on a restricted asset block a release?
22. Does a high registration rate automatically guarantee the scanner covered all expected systems?
23. Does the absence of a fake canary in one test sink prove all copies are clean?
24. Can synthetic fixtures test negative access/dataflow while avoiding raw production PII?
25. Should an unknown processor copy be excluded from the denominator?
26. Does a readiness gate require evidence, a reviewer, and a policy version?
27. Should raw signed object URLs appear in a public inventory dashboard?
28. When a schema adds an identity field, should classification and purpose be refreshed?
29. Does retiring an asset automatically delete historical backups/exports?
30. Does a request deleted in the DB but still queryable from RAG require inventory/deletion reconciliation?
31. In the case study, does 8/9 systems scanned mean full scope coverage?
32. In the case study, does 9/15 fully ready equal 60% of the observed population?
33. Is the number of missing assets from the unscanned system guaranteed to be exactly 0?
34. Should the stored audit inventory itself have access/retention rules?
35. Does successfully writing/reading back Markdown prove a production inventory is operated?

**Answers:** Questions **2, 5, 8, 9, 11, 13, 15–19, 21, 24, 26, 28, 30, 32, and 34** are **yes**. Questions **1, 3, 4, 6, 7, 10, 12, 14, 20, 22, 23, 25, 27, 29, 31, 33, and 35** are **no**.

For Question 9, inheritance requires considering approved transforms/declassification; do not assume every derived output always carries the same label if there is a valid decision for the exact scope. For Question 32, **60% is only the rate across the 15 observed assets**, not covering unknown assets in System 9.

## 52. Glossary, quick checklist, and takeaways

### Glossary

| Term | Meaning |
| --- | --- |
| **Data inventory** | Collection of data assets with identity, owner, scope, and governance metadata |
| **Production readiness gate** | Evidence-backed condition permitting deployment |
| **AssetRef** | Stable logical identifier containing no raw subject identity |
| **CopyRef / instanceRef** | A physical or derived copy |
| **Data catalog** | Descriptions/discovery of datasets/schemas/fields |
| **Data map** | Representation of source–destination–recipient/purpose |
| **Lineage** | Source→transform→copy/derived target and revisions |
| **Processing activity** | Context of why and who processes data |
| **Data classification** | Category/level, policy/evidence, and controls |
| **Field-to-purpose mapping** | Relationship of fields actually required for a purpose |
| **Data owner** | Accountable contact for purpose/retention/classification |
| **Discovery coverage** | Extent to which expected systems/resources are scanned |
| **Registration coverage** | Ratio of observed assets canonically registered |
| **Readiness rate** | Ratio of assets satisfying all required gates in scope |
| **UNKNOWN** | Missing visibility/evidence; does not auto-PASS |
| **Unregistered asset** | Discovered resource lacking an authoritative entry |
| **Stale evidence** | Evidence no longer aligned with state/policy/version |
| **Copy manifest** | Copy/replica/cache/export/processor/backup lineage |
| **Legal hold** | Preservation under scoped obligation and authority |
| **Tombstone** | Deletion/version marker preventing replay |
| **Restore gate** | Check of current policy/hold/deletion upon recovery |
| **Synthetic canary** | Fake data with marker for testing processing paths |
| **EvidenceRef** | Reference to evidence under proper access and retention |
| **Shadow data** | Copies/flows outside the approved data map/catalog |

### Production checklist usable during review

- [ ] Production/account/region/vendor/legacy scope approved.
- [ ] Discovery sources, scanner permissions, and completeness checked.
- [ ] Canonical asset IDs/tenant namespaces and deduplication accurate.
- [ ] Data owners/technical owners confirmed with escalation.
- [ ] Field categories, classification, policy/source versions current.
- [ ] Processing activity/purpose and field-to-purpose projection clear.
- [ ] IAM/tenant/recipient/region/processor sharing scope reconciled.
- [ ] Lineage/copy graph includes caches, logs, AI, exports, SaaS, backups.
- [ ] Retention, deletion/hold/restore semantics and target owners attached.
- [ ] Dev/test/CI artifacts have provenance, no raw prod outside authority.
- [ ] Scanner source-health, freshness, unknowns, and unregistered findings visible.
- [ ] Evidence refs/method/version/time support review, without raw PII.
- [ ] Hard-stop findings not masked by aggregate inventory scores.
- [ ] Exceptions have reason, authority, expiry, compensating controls.
- [ ] CI/processor/schema/migration changes trigger re-review.
- [ ] Operations monitoring, incident response, backup owner, and next actions ready.
- [ ] Sign-off states exact scope/version/population/limitations.
- [ ] Never claim “100% organization inventoried” when sources are insufficiently observed.

### Takeaways

**“Data inventory established” is an evidence-backed production state, not a spreadsheet.** Before signing off the checklist, define the **scope of systems/accounts/regions/processors**, create canonical asset IDs and **reconcile discovery with the inventory**, and attach owner, classification/category, purpose/field projection, IAM/sharing, retention, hold, and deletion to the right data assets. Mapping must follow **source→derived→copies**: databases, object versions, brokers/DLQ, caches/CDN, analytics, logs/APM, AI/RAG, CI/test, SaaS, backups, and restore. Compute **discovery coverage, registration coverage, and joint readiness rate** with sourced denominators; report **UNKNOWN/PENDING/STALE/UNREGISTERED** when unobserved rather than defaulting to “0” or PASS. Evidence must carry provenance, policy/version, method, time, reviewer, limitations, and access control; the inventory itself is data requiring minimization and protection. Whenever there is an unknown high-risk source, unowned restricted asset, unintended public path, unapproved processor, or deleted data reintroduced, **triage and block release per policy**, never letting averages mask incidents. Maintain the inventory post-launch via schema/processor/region changes, synthetic canaries, runtime reconciliation, and copy governance. A truly useful inventory enables you to **find, understand, protect, minimize, delete, and audit data for the right purpose across its entire lifecycle**.
