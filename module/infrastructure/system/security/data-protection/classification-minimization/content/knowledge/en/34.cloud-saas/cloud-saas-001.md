# Cloud data classification – Classifying Data on Cloud and SaaS by Content, Context, and Lifecycle

**Cloud data classification** is the process of determining which category data stored, processed, transmitted, or copied in **cloud and SaaS services** belongs to, its sensitivity level, its approved purpose and constraints, who is permitted to act on it, where it is allowed to be stored/shared, and how long it must be managed. Classification results must follow the data across **IaaS, PaaS, SaaS, copies, exports, logs, test environments, geographic regions, and third parties**, rather than stopping at attaching a single label to a bucket or database.

For example: an e-commerce application stores order statuses at the INTERNAL level, addresses and contact numbers at the CONFIDENTIAL level, and identity verification documents at the RESTRICTED level. If all of them go into the same object bucket, and the bucket is tagged INTERNAL because most files are product images, an administrator might inadvertently **grant access permissions lower than the most sensitive data actually contained in the bucket**. Nor can one claim that the bucket is PUBLIC merely because **encryption is enabled** or it resides in a controlled cloud account.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, chapter **Cloud and SaaS**, this lesson connects **data inventory, sensitivity labeling, defining purpose and sharing scope, masking, collection minimization, retention, data deletion, and protecting logs, copies, and test data throughout the entire lifecycle**. Cloud data classification must produce **enforceable and verifiable control decisions**, not merely an informational list.

> **Core principle:** classify based on **content, provenance, purpose, associated permissions, and actual risk**. Resource tags, filenames, storage locations, encryption levels, or environment names are only supporting signals; they are **not sufficient proof of the data inside**. When inspection coverage is insufficient, maintain conservative protection and handle UNKNOWN with a clear workflow rather than defaulting to PUBLIC.

## 1. Why is data classification in the cloud harder than in a single system?

The cloud enables very rapid creation and duplication of assets: object versions, database snapshots, persistent volumes, serverless logs, streaming topics, search indexes, and SaaS exports. Each service has a different **permission model, metadata, keys, region, retention, and deletion mechanism**.

| Characteristic | Consequence for classification |
| --- | --- |
| **Distributed data** | A single record appears in DBs, caches, object stores, backups, telemetry, vendors, and SaaS. |
| **Automated resource creation/deletion** | Inventory quickly becomes stale if audited only manually each quarter. |
| **Managed services** | Customers cannot always inspect storage blocks or the provider's internal backups. |
| **Multi-account/tenant** | A general label does not automatically guarantee tenant isolation and object ownership. |
| **Replication/versioning** | A current object does not reflect the full history of content and storage locations. |
| **Infrastructure as Code** | Creating buckets/DBs is convenient, but default tags may not match data loaded later. |
| **SaaS connectors and webhooks** | Data leaves the organization's boundary according to integration permissions. |
| **AI/analytics** | Content can be transformed into prompts, features, embeddings, exports, and summaries. |
| **Different control planes** | IAM, KMS, DLP, catalogs, and retention do not share the same semantics across all providers. |

**The primary challenge is maintaining accurate classification as data changes location or representation**. A sound classification policy must encompass **discovery paths, label decisions, effective permissions, drift monitoring, and end-of-lifecycle copy handling**.

## 2. Distinguishing IaaS, PaaS, SaaS, and control responsibilities

**Shared responsibility** does not mean every cloud service automatically classifies customer data accurately. What the provider handles versus what the customer handles can vary by product, contract, and chosen configuration.

| Model | Examples of assets to classify | Tasks the organization still typically must perform |
| --- | --- | --- |
| **IaaS** | VM disks, volumes, object storage, snapshots, network logs | Inventory data sources, filesystem/object classification, IAM, keys, access, copies, retention. |
| **PaaS/managed DB** | DB tables, collections, query results, PITR, backups | Field/table/row labels, account access, data export, recovery, policy, and source-to-backup lineage. |
| **Serverless/managed messaging** | Function payloads, queues, DLQs, event topics, traces | Event schema classification, payload limits, loggers, TTL, consumers, and routing. |
| **SaaS** | CRM contacts, support tickets, documents, collaboration files, analytics reports | Tenant/record-level data inventory, sharing settings, roles, connectors, exports, retention, and data handling requests. |
| **Multi-cloud** | Replicas and pipelines across multiple platforms | Label mapping, policy equivalence, location, key custody, and propagation proof. |

### Responsibility does not transfer just by subscribing to SaaS

For example, a CRM SaaS may support attaching a "Confidential" label, yet the organization must still determine **which contact fields are truly needed, which employees/partners have export rights, which integrations receive the data, when it must be deleted, and how the SaaS handles backups**. If the SaaS application lacks field-level classification capabilities, the organization must apply **compensating controls** such as restricting permissions, segregating data, minimizing data ingested, restricting exports, and obtaining attestations—never pretending technical capabilities exist that the product does not provide.

### Questions that must be verified per product

To what extent does the cloud provider support **resource tags, object labels, field security, DLP scans, per-version policies, customer-managed keys, immutable backups, or deletion APIs**? Do not infer from a feature name or generic description that a single rule applies uniformly across all IaaS/PaaS/SaaS offerings.

## 3. Concepts to distinguish

| Term | Meaning | Do not confuse with |
| --- | --- | --- |
| **Data category** | Type of data: contact, financial, identity, telemetry, secret, document... | A single sensitivity level. |
| **Classification level** | Protection level, e.g., PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Fixed access rights or retention for all data. |
| **Data label** | Structured metadata bound to a scope/decision/version | An unverified string tag or folder name. |
| **Resource tag** | Metadata of a bucket, DB, VM, or SaaS asset | The result of reading and classifying every byte inside. |
| **Content finding** | Pattern/detector match within a scan scope | Absolute proof that no sensitive data remains. |
| **Sensitivity floor** | Protection level no lower than the most sensitive component in scope | The average/majority field of the source. |
| **Purpose** | Approved operation/processing task for the data | Every action an admin role is capable of performing. |
| **Record class** | Group of records serving a specific obligation/lifecycle | Data classification level. |
| **Data lineage** | Link from source → transformation → copy/consumer | Merely a record owner in an asset catalog. |
| **Control mapping** | Label mapped to IAM/DLP/retention/egress restrictions | Automatic enforcement merely because a tag is present. |
| **Policy decision** | Context-based outcome of ALLOW, DENY, RESTRICT, or REVIEW | "Scanned" or "encrypted." |

### Illustrative taxonomy example

Suppose an organization uses **PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED** along a single sensitivity dimension. This is an **illustrative convention**, not a mandatory standard.

| Level | Illustrative content | Handling principle |
| --- | --- | --- |
| **PUBLIC** | Public materials approved for publication | Still verify integrity, publish permissions, and version. |
| **INTERNAL** | Internal procedures, non-public operational information | Restrict sharing outside the organization according to purpose. |
| **CONFIDENTIAL** | Customer contact records, contracts, delivery information | Role/record/purpose-based permissions, export limits, and retention. |
| **RESTRICTED** | Sensitive identity documents, certain secrets, or records with high protection requirements | Least privilege, case-based access, key/sink/region review, and copy governance. |

**No label by itself establishes legal basis, export rights, or retention days.** For multi-dimensional governance, one can add purpose, residency, tenant scope, restricted sharing, retention class, and hold decision.

## 4. Data level differs from cloud resource level

A single **resource** can contain multiple pieces of data belonging to different levels. One must distinguish the **label of each field/object/record** from the **protection floor** of the shared resource.

### Example of a bucket containing three object types

| Object | Content | Actual label in example |
| --- | --- | --- |
| product-catalog/image-01 | Publicly approved product image | PUBLIC |
| support/ticket-021.txt | Support content containing email/phone | CONFIDENTIAL |
| verification/doc-017.pdf | Image of identity document | RESTRICTED |

A bucket containing all three must be protected so that **broad read permissions are not granted in a way that exposes the RESTRICTED object**. A bucket tag of INTERNAL does not address the fact that content inside has a higher label. If the engine cannot enforce policy per object, it may be necessary to **separate buckets/containers** by sensitivity, purpose, or recipient boundary.

### Simple composition rule

With an illustrative linear classification scale:

\[
L_{\text{resource}} = \max_{x \in \text{accessible content}} L(x)
\]

This rule defines the **minimum protection level for an unsegmented resource**. If there are multiple incomparable obligation dimensions, one must **compose constraints across the scope** or segregate the data; do not merely take the max of a label string and assume residency, purpose, or legal hold are resolved.

### Limitations of tag inheritance

Resource tags can **be lost on copy/export, fail to auto-update when new files are uploaded, not apply to historical versions, or be used only for cost allocation** depending on the platform. Policy must verify **tag/label propagation and enforcement**, rather than assuming placing a tag on a folder automatically secures every child object.

## 5. Classifying by content, context, and processing path

A string of characters resembling a phone number does not always carry the same meaning; conversely, data can be linkable to an individual even without containing a clear name.

### Three complementary sources of evidence

1. **Content inspection:** detectors/regex/parsers/OCR/secret scans, metadata, schemas, and semantic review within permitted scope.
2. **Context:** source system, workflow, record class, purpose, owner, tenant, where the data originates, and recipient.
3. **Lineage/processing:** has the data been transformed, aggregated, tokenized, masked, joined, or copied from a sensitive source?

For example, **orderRef** may be an opaque ID, yet if logs/CRM allow reverse lookup to the buyer, it can still be **linkable personal data** in that context. An aggregate table can also expose individuals through small groups or cross-referencing multiple reports.

### Do not let scanners replace owners

Automated scanners help increase coverage, but they do not know all **business purposes, contractual obligations, recipient rights, and consequences of data combinations**. The data owner still needs to approve the taxonomy, resolve conflicts, and determine actions. A scanner must not automatically downgrade a dataset merely because it did not detect PII.

## 6. Data inventory in cloud and SaaS environments

An inventory must answer: **what data exists, where it is, who owns it, why it is still needed, who/what can read it, and what copies exist**.

| Asset | Key metadata |
| --- | --- |
| Object/bucket/container | ResourceRef, object/versionRef, classification, owner, purpose, storage region, replication, ACL, key. |
| Managed DB/data warehouse | Database/table/column/row scope, field labels, queries/exports, snapshots, retention. |
| VM/volume/snapshot | SourceRef, filesystem/workload scope, capturedAt, label floor, key, restore rights, dependencies. |
| SaaS workspace | Tenant/workspaceRef, object type, sharing settings, roles/groups, connectors, export paths. |
| Files/collaboration | Owner, document category, internal/external links, versions, comments, attachments. |
| Streaming/queue | Event schema/version, topic, producer/consumers, dead-letter copies, event TTL. |
| Logs/traces/AI inputs | Fields, sensitive labels, exporter/vendor, debug controls, retention, and data minimization. |
| Backups/archive | Source, backup chain, copies/regions, record class, hold, restore gate, disposal. |
| Test/dev data | Synthetic/masked/raw source, owner, access, lifecycle, and deletion verification. |

### Asset graph, not just a list of buckets

A record in customer-service may flow through an event bus into an analytics DB, get exported to a SaaS CRM, and then a dashboard generates a CSV that a user downloads. **Every vertex of the graph can hold data requiring classification**, and every edge represents an access/sharing decision with its own risks.

### How to detect "shadow data"

Check manual exports, unowned buckets, serverless temporary files, abandoned SaaS integrations, old environments, backup restores, object versions, notebooks, CI artifacts, and ticket attachments. Do not indiscriminately access all raw data during inventory: prioritize **metadata discovery and scoped scans**, within approved permissions and purposes.

## 7. Data lineage and cross-cloud/SaaS classification flow

~~~mermaid
flowchart TD
    U["Users / partners / internal sources"] --> IN["Approved application ingress"]
    IN --> SOR["SoR: DB and object store"]
    SOR --> EV["Event / ETL / CDC"]
    EV --> WH["Analytics warehouse / lake"]
    SOR --> BK["Snapshot / backup / DR copy"]
    SOR --> SAAS["CRM / support SaaS"]
    WH --> DASH["BI reports / exports"]
    SAAS --> EXT["External collaborator / connector"]
    SOR --> LOG["Logs / traces / AI tool calls"]
    BK --> QA["Isolated restore / test"]
    CAT["Trusted classification and inventory registry"] --> SOR
    CAT --> WH
    CAT --> SAAS
    CAT --> BK
    CAT --> LOG
    POLICY["Policy enforcement + copy lineage + retention"] --> EV
    POLICY --> DASH
    POLICY --> EXT
    POLICY --> QA
~~~

The diagram is a conceptual model; do not assume a single DLP product knows every copy path. **Labeling at the SoR** is only the first step. When data is joined, aggregated, exported, printed into logs, or placed into AI prompts, one must **register the new copy, evaluate scope/recipient, and enforce constraints**.

### Minimum lineage attributes

- **sourceDatasetRef, sourceRecordClassRef, sourceSchemaVersion**.
- **transformationRef, outputRef, transformationVersion, and processingPurposeRef**.
- **copyLocationRef, tenant/account/region, recipientRef, and accessPolicyRef**.
- **classificationAtSource, classificationAtCopy, decisionRef, and labelVocabularyVersion**.
- **retentionPolicyRef, disposalTrigger, holdRefs, and provenance/evidenceRef**.

To avoid creating a PII repository within metadata itself, use **opaque references** and separate access/retention policies for the catalog.

## 8. Data discovery: what is scanned and what are the limits?

**Discovery** can include listing metadata, reading schemas, scanning object bodies, sampling rows, scanning multi-format files, or evaluating SaaS records via API. Each method has different coverage and permissions.

| Discovery method | Strengths | Limitations |
| --- | --- | --- |
| **Control-plane inventory** | Lists resources, owners, regions, tags, IAM | Does not see the full content of each object/row. |
| **Schema/column scan** | Identifies fields, types, data contracts | Free text/blobs contain data unpredictable from column names. |
| **Content detectors** | Detects patterns/contacts/IDs/secrets | False negatives/positives, unsupported formats. |
| **Object metadata scan** | Reveals type, size, version, ACL, possible EXIF | Does not prove the body is safe. |
| **OCR/document inspection** | Finds content in PDFs/images within scope | May miss poor scans, encrypted files, or embedded objects. |
| **Row sampling** | Reduces cost, rapidly assesses risk | Does not prove the entire dataset is clean. |
| **SaaS API metadata** | Inventories workspaces, sharing, and object types | API pagination/permission/rate limits; may lack content. |
| **Data-flow/egress logs** | Detects copies and recipients | Logs do not always contain raw content or source linkage. |

### Scan states that must be distinguished

**NOT_SCANNED, RUNNING, COMPLETE_WITH_FINDINGS, COMPLETE_NO_FINDINGS_WITH_COVERAGE, PARTIAL_COVERAGE, UNSUPPORTED, DECRYPT_UNAVAILABLE, FAILED, and STALE**. If data cannot be read, **"no sensitive data found"** must never be interpreted as **"allowed to be public"**.

### Scanners are also recipients

A scanner may need to read/decrypt sensitive files and create temporary files. It must have **identity, purpose, least privilege, region restrictions, temp retention, metadata-only logs, and cleanup**. Do not arbitrarily send raw datasets to an unapproved AI scanner or SaaS vendor just to "assess classification."

## 9. Label trustworthiness: manual, inherited, and verified

Not all labels share the same provenance or level of trust.

| Label source | Example | How to use |
| --- | --- | --- |
| **Owner-declared** | Data owner assigns CONFIDENTIAL to a dataset | Requires reviewing authority, scope, and evidence. |
| **Schema-inherited** | Column contactPhone labeled per data catalog | Suitable when version/schema matches; does not rule out free text. |
| **Source-inherited** | Snapshot inherits the protection floor of the source DB | Conservative protection; must distinguish full/partial snapshots. |
| **Classifier-proposed** | DLP finds ID numbers in a PDF | Finding requires confidence/coverage and a reviewer workflow. |
| **Policy-enforced** | Effective labelRef used for access decisions | Requires version/approval and enforcement evidence. |
| **Derived/reclassified** | Masked copy is re-evaluated per recipient | Valid only when transformation/risk evidence is complete. |
| **Unknown/unverified** | Encrypted archive cannot be accessed | Maintain appropriate restricted handling; do not default to public. |

### Provenance to record

**labelRef, labelVocabularyRef, sourceType, sourceRevision, decisionRef, classifierVersion, observedAt, evidenceRef, approvalState, and currentHandlingState**. This information helps explain **why a resource was labeled at creation and why it must change when new content arrives**.

**Do not use labels sent by a client/API caller to relax permissions.** A tenant must not be able to self-declare `classification=PUBLIC` on an object containing someone else's records and cause the gateway to allow anonymous READ.

## 10. Classifying object storage: per object, version, and metadata

Object storage makes it easy to create a shared bucket for many file types, yet **a bucket's sensitivity does not accurately reflect every object**. Systems support object-level labels/tags/metadata to varying degrees; one must examine **effective policy and actual read permissions** rather than merely checking whether a tag exists.

### Components to inventory

| Component | Issues to consider |
| --- | --- |
| **Bucket/container** | Boundary, default deny, storage region, IAM, replication, object lock, policy. |
| **Object key/path** | Name may contain email, account number, or sensitive information. |
| **Current version** | Content and label at access time. |
| **Noncurrent versions** | Historical content may still contain PII removed in the current version. |
| **Delete marker** | Does not prove all versions or bytes have been deleted. |
| **Object metadata** | File name, EXIF, custom metadata, author, GPS, comments. |
| **Multipart/staging** | Incomplete upload parts or files awaiting scan. |
| **Derived objects** | OCR, thumbnails, previews, transcoded media, search indexes. |
| **Replication copies** | Labels, versions, keys, permissions, and retention at the destination may differ. |
| **Presigned/share links** | Access may be granted via bearer link, with separate expiry and revocation mechanisms. |

### Error example: file label changed while old version still exists

On day one, a user uploads verification documents to `object-17.pdf` labeled RESTRICTED. A week later, the current version is replaced with a PUBLIC guide file. **One cannot infer that all versions of `object-17.pdf` are PUBLIC**. If noncurrent versions remain decryptable/accessible, they must still be protected according to the old content, even if the catalog displays only the current version.

### Scope levels

**Object-level enforcement** is useful when the platform supports proper semantics; with many objects across different boundaries, **separating buckets by purpose/tenant/classification** can be simpler than an overly complex policy in a shared bucket. However, separating buckets does not automatically ensure uploads, exports, presigned URLs, and inherited permissions are controlled; effective access must be tested.

## 11. Managed databases, data warehouses, and lakehouses

Databases may contain **field/row labels**, whereas warehouses/lakehouses often produce many derived tables and Parquet/CSV files. Classification must extend from **schema/row scope to query results and exports**.

| Layer | Classification target | Risk |
| --- | --- | --- |
| **Source DB** | Database, table, column, row, JSON field | Low table label misses PII fields inside free text or JSON. |
| **Read replica** | Dataset and separate read permissions | Replica is granted broader permissions than the SoR. |
| **Materialized view** | Join/aggregate results | New view can link multiple sensitive sources. |
| **Data warehouse table** | Imported data, partitions, columns | ETL brings full raw data into analytics. |
| **Object lake files** | Parquet/CSV/Avro and versions | Cloud IAM grants read access to raw files, bypassing SQL policies. |
| **Notebook/query results** | Temporary tables, result caches, exports | An approved query creates copies outside retention. |
| **Warehouse snapshots/backups** | Historic database state | Deleted/relabeled data remains in old snapshots. |

### Derived data does not automatically decrease in sensitivity

A join between **order status, device fingerprint, and contactRef** can increase the ability to link behavior to an individual. An aggregate query with a very small group size can still disclose information. Output classification must evaluate **cardinality, purpose, recipient auxiliary data, and inference risk**, not merely whether name columns were dropped.

### SQL-layer access control may not protect underlying files

If a warehouse uses column masking in SQL yet users can download **underlying object files** via cloud IAM, they can bypass the masked view. **Every data plane** must be checked: query endpoints, object storage, snapshot restores, service accounts, exports, and temporary query results.

### Data stored in JSON/free text

Naming a column `payload` or `notes` does not mean it is harmless. Nested JSON, UDF outputs, and error tables can hold secrets/PII without an explicit schema. Use **schema contracts, scoped content sampling, strict allowlists, and detector coverage**.

## 12. Data classification in SaaS: record, workspace, and sharing

SaaS reduces customer access to underlying infrastructure but **does not reduce the need for classification**. For instance, CRM, support-ticketing, collaboration, project-management, and cloud document suites all hold user-generated data.

### Classification scopes

| SaaS scope | Example | Controls to consider |
| --- | --- | --- |
| **Tenant/workspace** | Organization using a SaaS instance | Baseline policy, data owner, residency, SSO/MFA. |
| **Group/team/project** | Workspace shared with a vendor | Membership, invite rights, external access, purpose. |
| **Record/object** | Customer contact, support ticket, deal | Field-level scope, attachment labels, export restrictions. |
| **Document/file** | Contracts, drawings, spreadsheets | Content labels, link sharing, version history, and previews. |
| **Comments/free text** | Users manually entering PII/secrets | Policy for unstructured data and over-entry warnings. |
| **Automation/integration** | SaaS webhooks, API tokens, sync tasks | Recipients and actual data fields transferred. |
| **Report/dashboard** | Query results or saved views | Aggregate metrics can still link to individuals. |
| **SaaS export/backup** | CSV, archive, vendor copy | Retention, deletion, access, and attestations. |

### Labels in SaaS do not automatically persist in exports

A document labeled RESTRICTED in SaaS can be downloaded as a PDF, emailed, or copied via API integration. Protective metadata at the source may **not follow the file into other tools**. **Egress controls, watermarking/redaction where appropriate, recipient rules, copy lineage, and usage guidance** are required; do not assume a label shown only in the SaaS UI always protects exported files.

### If SaaS does not support granular labeling

Options include **not uploading high-risk data into SaaS**, segregating workspaces, using references instead of raw data, integrating only a subset, restricting bulk exports, granting permissions by role/group, disabling external sharing, or using DLP/CASB tools if genuinely compatible. **Compensating controls must be verified**, not merely noted as "provider compliant."

## 13. SaaS connectors, OAuth scopes, APIs, and marketplace apps

A third-party application connected to SaaS can read/sync data more broadly than originally intended if scopes are overly permissive. Classification must influence **integration permissions**, not just user-facing document labels.

| Question | Verification example |
| --- | --- |
| **Which application?** | AppRef, publisher, contract, owner, and purpose. |
| **Which scopes?** | `READ_ALL_CONTACTS` versus `READ_ASSIGNED_TICKET_FIELDS`. |
| **What data actually flows?** | Rows/columns, attachments, comments, history, metadata. |
| **Who can consent/admin approve?** | Identity and authority of the admin/caller. |
| **Is there onward sharing?** | Subprocessors, analytics vendors, marketplace extensions. |
| **Where is it stored?** | Region, tenant, vendor-managed database, backups. |
| **How is it deleted/revoked?** | Revoking a token does not automatically delete previously synced copies. |
| **What if versions change?** | SaaS API or app requests additional permissions, or payload adds new fields. |

### Minimum scopes

If an integration only creates shipping slips, **shipmentRef, destination scope, and a contact relay** may suffice. There is no need to grant read access to the entire CRM, historical comments, identity document lists, or all attachments. When SaaS does not support granular scopes, use a **proxy or service broker that filters data**, or consider not integrating.

### Data sent before revocation

After revoking an OAuth token, the partner **may still retain copies**. Processes must connect to copy lineage, contractual deletion, retention, and attestations. Do not report "deleted at vendor" merely because token revocation succeeded.

## 14. Resource tags, labels, and cloud-native enforcement

Cloud platforms may offer **resource tags, IAM conditions, data labels, governance catalogs, classification findings, encryption policies, and DLP tools**. They have differing semantics; **not every tag works in every API action or resource type**.

### Two-layer model

1. **Data classification registry**: source of truth for content scope, label/record class, purpose, owner, and policy version.
2. **Control-plane resource attributes**: maps required decisions onto bucket/database/topic/SaaS workspace/backup policies, backed by effective access tests.

### Example mapping from data to controls

| Classification/obligation | Required enforcement action |
| --- | --- |
| RESTRICTED document | DENY anonymous READ, restrict external SHARE, owner review before EXPORT. |
| CONFIDENTIAL contact fields | Restricted column/record access, mask in approved views, audit bulk export. |
| INTERNAL operational reports | Appropriate workforce/service roles only; no public link by default. |
| Customer data with residency scope | Approved storage/copy regions only; check replicas and vendors. |
| Records under valid hold | Prevent disposition violating hold; do not open access for other purposes. |
| Test dataset | Prefer synthetic/verified masked data, TTL, and isolation. |

**A tag/classification is a condition in a policy**, not the policy itself. For instance, a resource tagged CONFIDENTIAL with a public ACL can still leak if the policy does not bind the tag to enforcement or an API path allows bypass.

### What to verify per vendor

- Does the policy support **resource tags**, **object tags**, **data classifications**, or **request context** per action?
- Do condition keys apply to **COPY, SHARE, RESTORE, EXPORT, LIST, DOWNLOAD, DELETE, DECRYPT**?
- Do copies **inherit metadata and effective policies**?
- When a tag is deleted/malformed, does **deny-by-default** actually trigger?
- Can an IAM role in another account bypass controls via a resource policy/KMS grant?

## 15. IAM, ABAC, RBAC, and data-context permissions

**RBAC** uses roles, while **ABAC** adds attributes such as label, tenant, purpose, region, actor clearance, or action. In the cloud, both approaches are often combined; **a dataset's label does not automatically make someone with an admin role an authorized recipient**.

### Decision tuple

~~~text
accessDecision = f(
  principalIdentity,
  principalRoleAndTrustedAttributes,
  requestedAction,
  resourceAndObjectIdentity,
  effectiveDataClassification,
  tenantAndSubjectScope,
  approvedPurpose,
  locationAndRecipient,
  currentHoldAndLifecycleState,
  policyVersion
)
~~~

| Action | Example conditions |
| --- | --- |
| **READ** | Actor is permitted to view the exact tenant/record/purpose, with field-level masking. |
| **WRITE/INGEST** | Approved data contract and source, rejecting extra fields. |
| **COPY/EXPORT** | Valid recipient/destination; label/retention enforceable at destination. |
| **SHARE** | Approved external recipient and controlled onward sharing. |
| **RESTORE** | Approved recovery purpose, isolated environment, and current decisions. |
| **DELETE** | Retention/hold/dependency eligibility and corresponding approval. |
| **DECRYPT** | Appropriate key grant scope, not exposing data via another path. |
| **CLASSIFY/RECLASSIFY** | Authorized owner/reviewer, evidence, and audit. |

### Do not trust self-declared tenant/purpose in requests

A client can send `tenantRef=A`, `purpose=SUPPORT`, or `label=PUBLIC` in a request. **Identity, object ownership, workflow purpose, and current classification** must be resolved from trusted sources. If an API checks only the label without verifying tenant/object ownership, a user in tenant A could read tenant B's data at the same sensitivity level.

### "Reader can export" is a separate decision

An employee permitted to view a RESTRICTED ticket in the UI to resolve a case is not automatically permitted to **bulk export all tickets** or transfer them to a new SaaS tool. Authorization should evaluate **action, volume, recipient, purpose, and data category**, not just "READ" permission.

## 16. Encryption, KMS, and labels are not the same concept

Encryption helps protect **data at rest/in transit** by design, whereas classification evaluates **content and handling conditions**. An encrypted file can still contain RESTRICTED data; anyone granted decrypt permission will see plaintext.

### Scenarios to consider

| Scenario | Correct assessment |
| --- | --- |
| Bucket encrypted with cloud default key | Does not prove the files inside are PUBLIC. |
| DB snapshot with customer-managed key | Must still restrict RESTORE, DECRYPT, COPY, and key grants. |
| Key replicated cross-region | Residency and permissions depend on actual keys/copies in the receiving region. |
| Shared KMS key protecting multiple datasets | Destroying the key can destroy valid/held data; do not use for per-record deletion. |
| Tokenization in SaaS integration | Token mapping/key vault still requires classification and access control. |
| Client-side encryption | SaaS may be unable to scan content; does not eliminate the need for inventory. |
| TLS to vendor | Protects transit; does not restrict vendor storage/re-reading of data. |

### When decrypt permission is unavailable for scanning

If a scanner lacks decryption permissions, the result must reflect **DECRYPT_UNAVAILABLE or PARTIAL_COVERAGE**, combined with classification from verified source/metadata. Do not grant broad permissions to a scanner just to "read everything" when policy/region forbids it; an approved local scan or owner attestation with clear bounds may be used.

## 17. Data residency and cross-border processing

Multi-dimensional classification can include **conditions on storage, processing, and sharing locations**, not just sensitivity levels. A RESTRICTED dataset may be valid in region A for recovery, yet not permitted to be copied to region B for analytics.

### Places commonly missed during location inventory

- Primary DB and **read replicas**.
- Object buckets, **noncurrent versions, backups, and archival tiers**.
- Managed SaaS tenants, **subprocessors, and vendor-managed backups**.
- CI/CD artifacts, debugging logs, crash dumps, and support tickets.
- Data warehouse compute regions, **temporary query results, and exports**.
- AI provider request storage, embeddings, evaluation traces, or tool outputs.
- Disaster-recovery snapshots, incident forensic copies, and offline media.

### Classification does not replace regulatory assessment

There is no universal rule **"RESTRICTED must stay in country X"** valid for all organizations and all data. One must determine **jurisdiction, data type, purpose, contractual obligations, cross-border transfer conditions, and region controls** with authorized owners. The policy engine checks **approved destinations** rather than inferring them from labels alone.

### Distinguishing storage location from access location

Data stored in region A can still be **read or processed from region B** via SaaS admins, external vendors, remote support, query engines, or APIs. Boundary assessment must consider **data planes, control planes, operators/recipients, and exports**, not solely the Region field on a dashboard.

## 18. Backups, snapshots, replicas, and version history

**Historical copies still carry the sensitive data present at the time of creation**, even if the source system has since deleted fields or changed labels. A database snapshot or object version may contain records subsequently corrected or deleted.

| Copy | Required classification decision |
| --- | --- |
| **Full snapshot/backup** | Protection floor of the entire recoverable data scope; source schema/label revision. |
| **Incremental backup** | Label of the artifact itself and label of the restore point combined with base/chain. |
| **Read replica/DR copy** | Effective data, permissions, region, keys, owner, and label propagation at destination. |
| **Object noncurrent versions** | Classify old versions by content, not by the current object. |
| **Cold archive** | Data class/record class, retrieval rights, lifecycle, hold, and evidence. |
| **Isolated restore/test clone** | New copy with owner/purpose/label/TTL; must not be treated as unmanaged temporary data. |
| **SaaS-managed backup** | Scope handled by provider, deletion capability, retention, and attestations. |

### Incremental label differs from restore point label

Full backup F0 contains RESTRICTED `identityDocument`; incremental I1 contains only INTERNAL order status changes. **The I1 artifact may not contain raw IDs**, yet the restore point combining F0 + I1 can still recover `identityDocument` unless a logical change removed it. Do not downgrade the **entire chain** because the latest incremental has less sensitive data.

### Restores must apply current policies

When an old backup is restored, one must reconcile **deletion/correction decisions, current labels, tenant authorization, secret revocations, and retention holds** before exposing data to users. A checksum-valid restore does not prove the dataset may be served lawfully.

### Classification does not grant deletion authority

A RESTRICTED label guides control selection, whereas **eligibility to delete a backup** must consider the retention schedule, record class, legal hold, backup dependencies, and recovery objectives. Do not arbitrarily destroy a full base or shared KMS key simply because one record became eligible for deletion.

## 19. Cloud logging, telemetry, and error reporting are data requiring classification

Objects or databases may be classified properly while **logs/traces** record raw payloads, URL parameters, headers, SQL bind values, exception messages, AI prompts, or file paths. A log store can become a **high-volume copy with broader permissions and longer retention than the SoR**.

### Log classification examples

| Log field | Example | Handling |
| --- | --- | --- |
| `routeTemplate`, `status`, `duration` | Operational metadata | Structured allowlist and appropriate retention. |
| opaque `correlationRef` | Can link requests | Limit scope and do not embed email/phone. |
| `accountRef`/`customerRef` | Pseudonymous/linkable ID | Only when needed; separate access/audit. |
| Full request body | May contain all data categories | Do not log by default. |
| `Authorization`/`Cookie` | Session credentials | Never log values. |
| SQL bound parameters | PII, tokens, free text | Do not enable raw parameter logging in sensitive production. |
| AI prompt/tool output | May contain personal and third-party data | Metadata/tokens/status, no raw text. |
| Error screenshot/core dump | May contain PII/secrets | Manage as separate sensitive artifacts. |

**Do not equate DEBUG/ERROR level with classification.** An ERROR line with raw contact details or a secret can be more sensitive than a DEBUG line recording only `retryAttempt`. Decisions must be based on **event schema and actual content**, not log level names alone.

### Egress to observability vendors

Agents, collectors, queues/DLQs, APMs, SIEMs, and external vendors can create multiple copies. Before sending, apply a **field allowlist at the source**, then add processor redaction/filtering as defense in depth. If a collector spools raw logs to disk before scrubbing, the data has already been collected in another place.

### Limiting log retention

Audit records may have distinct purposes and obligations; debug logs should not default to the longest retention period. When accidentally logged PII is discovered, inventory **log stores, indexes, dashboard exports, incident tickets, backups, and vendor copies**, rather than deleting only a single search result.

## 20. AI/ML on the cloud: prompts, datasets, embeddings, and outputs

Cloud AI services, hosted LLMs, vector databases, and ML training pipelines can pass data through **multiple input layers and derived copies**. Classification must examine **prompts, retrieved context, tool calls, evaluation/training sets, embeddings, model outputs, and logs**.

| AI asset | Risk | Classification/control direction |
| --- | --- | --- |
| **Training/evaluation dataset** | Personal data reused outside original purpose | Data category/consent-condition review, minimization, approved recipient. |
| **RAG source documents** | Access controls of source documents bypassed | Preserve label/ACL lineage down to document chunks. |
| **Embedding/vector index** | Can link or infer source content | Classify by risk, access, and lifecycle of the derived artifact. |
| **User prompt** | Users paste PII, secrets, third-party records | Input minimization and policy routing before the model. |
| **Tool input/output** | CRM/order/customer lookup returns too many fields | Tool-scoped action/record/field authorization. |
| **AI generated summary** | Model repeats sensitive info or generates inferences about individuals | Classify output by content/risk; control recipients. |
| **Prompt tracing/feedback** | Full text lands in logging/vendor analysis | Metadata-only events, separate retention and controls. |
| **Fine-tuned artifact/model** | May carry training data memorization risk | Model evaluation, purpose, testing, and model lifecycle. |

### Data minimization principle example

A chatbot answering "where is my order?" typically needs only an **authorized `orderRef`, `shipmentStatus`, ETA if any, and response language**. There is no need to send the full customer profile, verification documents, 200 old tickets, or payment history to the model provider.

### Do not call every embedding anonymous

Vectors do not display emails in plaintext, yet they can relate to sensitive content, similar queries, or be re-linked via metadata/auxiliary data. Therefore **embedding classification and retention** must assess source, purpose, search permissions, and inference potential—not merely numeric format.

## 21. Masking, tokenization, aggregation, and synthetic copies

**Data minimization** can reduce exposure before sharing with SaaS, analytics, or QA, yet not every transformation permits automatically downgrading classification.

| Transformation | Benefit | Limitations to verify |
| --- | --- | --- |
| **Projection/drop fields** | Does not output attributes not serving purpose | Raw files/staging/indexes/logs may still hold content. |
| **Static masking** | Replaces real names/addresses with test values | Free text/quasi-IDs may remain identifiable. |
| **Dynamic masking** | Hides on read via policy-aware queries | Underlying storage/snapshots still hold raw values. |
| **Tokenization** | Consumer does not need plaintext identifier | Mapping/key vault and token linkability remain sensitive. |
| **Hashing** | Reduces raw string visibility | Low-entropy emails/phones are guessable; deterministic hashes enable joins. |
| **Aggregation** | Reduces row-level detail | Small groups, differencing, or repeated queries enable inference. |
| **Redaction** | Selectively removes content from documents/outputs | Hidden text, metadata, attachments, OCR, and image pixels may remain. |
| **Synthetic data** | QA does not need production copies | Must check similarity to real individuals, memorization, and generation source. |

### When to reclassify derived copies?

Only after having a **transform manifest, output identity/version, test coverage, re-identification risk assessment, purpose/recipient review, and evidence**. For instance, a qualified synthetic QA dataset may receive its own label, while **the raw source snapshot remains RESTRICTED** and must not be automatically downgraded.

### Data minimization right before SaaS egress

When sending data from a DB to CRM, **select exact columns/rows and relay references** before calling the SaaS API. Do not put the full entity into a webhook hoping the provider will drop extra fields, because the data has already left the boundary.

## 22. Retention, legal hold, and deletion on Cloud/SaaS

**Classification level does not define retention duration.** Retention must be based on approved **purpose, record class, event trigger, contractual/legal obligations, recovery needs, and hold decisions**. Two datasets both labeled CONFIDENTIAL—temporary support records and transaction records—may have different retention periods.

### Copies to evaluate when eligible for disposition

1. **Source rows/objects** in managed DB/SaaS, including file attachments.
2. **Read replicas, materialized views, search indexes, and caches**.
3. **Object versions, snapshots, backups, PITR logs, and archives**.
4. **Warehouse/lake imports, notebooks, exported CSVs/Parquet**.
5. **SaaS connectors, vendors, subprocessors, and offline copies**.
6. **Observability traces, debug logs, error reports, and incident artifacts**.
7. **Test/dev/QA restore copies** and CI artifacts.
8. **AI prompts, derived embeddings, indexes, and model-related stores** as applicable/supported.

### Deleting at the SoR does not mean deleted everywhere

A DELETE in the primary database may not touch **noncurrent object versions, immutable backups, SaaS archives, or vendor copies**. Track per-location states: **NOT_ELIGIBLE, ELIGIBLE, SCHEDULED, EXECUTED, VERIFIED, PENDING_LOCK_EXPIRY, PROVIDER_ATTESTED, PARTIAL/EXCEPTION**. Never call every state "deleted."

### Restore-time reconciliation

Backups preserve history and can cause deleted data to reappear upon restore. Therefore, maintain a **trusted deletion/correction/label ledger** independent of old backups; restore into an isolated zone; and apply current decisions, ACLs, tenant isolation, and secret revocations before promotion.

### Cloud/SaaS vendor limitations

Customers may not be able to access a SaaS provider's internal backups. In such cases, rely on appropriate **product capabilities, contracts, retention/erasure commitments, and attestations**. Record the exact type of evidence: a scheduled confirmation does not automatically equal "physically erased every storage block."

## 23. Classification drift and event-driven reclassification

Cloud assets change rapidly: new files are uploaded, schemas gain columns, SaaS integrations enable broader scopes, and model pipelines generate derived tables. A label attached once at resource provisioning can easily **stop reflecting actual content**.

### Typical triggers

| Trigger | Example | Response |
| --- | --- | --- |
| **New content** | Uploading an ID document into a bucket that previously held only product images | Update object label and resource protection floor. |
| **Schema change** | Adding `phone`/`identityNumber` to an INTERNAL table | Schema/field classification review, scan & access tests. |
| **Content detection** | DLP finds a secret in ticket free text | Restrict read/export, owner review, and incident rotation if needed. |
| **New SaaS connector** | CRM app granted `READ_ALL_CONTACTS` | Recipient/purpose/scope review prior to sync. |
| **Cross-region replication** | DR copy missing current tags/IAM | Copy-level reconciliation and policy enforcement. |
| **Derived dataset** | Joining multiple tables creates re-identification capability | Re-evaluate output; do not inherit the lowest level. |
| **Masked export** | A scrubbed QA file | Verify transform output and separate classification decision. |
| **Deletion/correction** | Source deleted contact, yet backup remains | Protect historical copies and restore suppression. |
| **Provider feature change** | SaaS changes permission model or API fields | Revalidate controls; detect new egress. |
| **Policy/version upgrade** | Taxonomy changes the definition of RESTRICTED | Migration and remapping of effective handling. |

### Two labels that must be stored

**`classificationAtCapture`/`AtCreation`** for audit; **`currentEffectiveHandlingDecision`** for current permissions and handling. Do not erase historical trails just to make dashboards uniform, yet do not keep **old permissive access** once more sensitive data is detected.

### How to handle stale labels?

If the source manifest/version no longer matches, mark **`STALE_REVIEW_REQUIRED`** and restrict risk-increasing actions (public access, external copies, bulk exports, general QA restores) until re-evaluated. Do not treat an outdated label as permission to continue sharing.

## 24. Classification workflow in the application lifecycle

Effective classification must be applied **before data is collected or transferred**, rather than waiting for a scan months later to discover a SaaS holds inappropriate data.

~~~mermaid
flowchart TD
    A["Product / feature requirement"] --> B["Purpose, data field necessity, recipient review"]
    B --> C["Data contract & schema classification"]
    C --> D["IaC/SaaS connector destination policy"]
    D --> E["Deploy private resources with safe defaults"]
    E --> F["Content ingest + trusted label provenance"]
    F --> G["Discovery and coverage verification"]
    G --> H{"Classification and controls match?"}
    H -->|Yes| I["Allow scoped read/use/share under policy"]
    H -->|Unknown| J["Restrict + owner review"]
    H -->|No| K["Block exposure + remediate"]
    I --> L["Monitor content, schema, IAM, copies, lifecycle"]
    J --> L
    K --> L
    L --> M["Reclassification, retention, deletion evidence"]
~~~

### Controls that should be automated

- **PR/schema review:** do new fields have category, label, purpose, retention, and owner?
- **IaC validation:** are new buckets/databases private by default with policy-compliant region/key/roles?
- **SaaS connector approval:** are OAuth scopes, fields, recipients, and vendors approved?
- **Ingest contract:** reject/drop fields outside the allowlist, and do not log raw payloads?
- **DLP/scan:** does it cover actual data, and is UNKNOWN blocked from sharing?
- **Access test:** are anonymous/external/other-tenant readers denied?
- **Copy event:** do exports/snapshots/restores carry lineage and destination policies?
- **Lifecycle:** are TTL/retention/hold/backup dependencies registered?

### Do not turn the scanner into a single point of truth

If the scanner is unavailable, do not **default to PUBLIC** just to keep business running. Depending on risk, one may **write privately to an approved zone and review later**, but never release to out-of-scope recipients or silently bypass mandatory classification. Functional availability must be designed alongside fail-safe policies, not by disabling data protection controls.

## 25. Policy-as-data: a classification and control model for Cloud/SaaS

The YAML example below is a **logical pattern for building a policy registry**, not syntax directly applicable to a specific cloud provider or SaaS. Policy/role/condition names must be mapped to real product capabilities, backed by tests and review.

~~~yaml
cloudDataClassificationPolicy:
  policyId: CLOUD_DATA_CLASSIFICATION_BASELINE
  version: "3.0"
  approvalState: APPROVED
  governanceOwnerRole: data_protection_governance
  sourceDataOwnerRole: dataset_owner
  cloudSecurityReviewerRole: cloud_security
  approvedLabelVocabularyRef: DATA_LABELS@2.0
  approvedCategoryRegistryRef: DATA_CATEGORIES@2.0
  approvedPurposeRegistryRef: PROCESSING_PURPOSES

  trustedClassification:
    sourceInventoryRef: AUTHORITATIVE_DATA_INVENTORY
    sourceLabelRegistryRef: TRUSTED_FIELD_LABELS
    sourceOwnerRegistryRef: APPROVED_DATA_OWNERS
    trustClientSuppliedLabels: false
    requireContentScopeEvidence: true
    unknownDataAction: RESTRICT_AND_REVIEW
    unverifiedContentDefault: SOURCE_PROTECTION_FLOOR
    resourceFloorRule: HIGHEST_ACCESSIBLE_SENSITIVITY
    combineNonComparableConstraints: true
    preserveHistoricalLabelDecisions: true

  mandatoryMetadata:
    - assetRef
    - assetType
    - sourceSystemRef
    - sourceScopeManifestRef
    - ownerRef
    - purposeRef
    - recordClassRefs
    - labelVocabularyRef
    - currentHandlingDecisionRef
    - regionAndRecipientScopeRef
    - retentionPolicyRef
    - copyLineageRef

  cloudDestinations:
    requireApprovedAccountAndRegion: true
    requirePrivateByDefault: true
    prohibitAnonymousReadForNonPublicData: true
    requireScopedIdentityAndActionAuthorization: true
    requireKeyAndDecryptGrantReview: true
    verifyEffectiveIamNotOnlyResourceTags: true
    blockUnknownExternalCopy: true

  objectAndDatabaseControls:
    requireObjectVersionAwareness: true
    requireColumnAndRecordScopeWhenSupported: true
    blockRawUnderlyingFileBypass: true
    requireDerivedDatasetReclassification: true
    blockUnapprovedQueryResultExport: true
    requireScanCoverageForProposedDowngrade: true

  saasControls:
    requireWorkspaceOwner: true
    requireSharingAndConnectorInventory: true
    requireApprovedOauthScopes: true
    requireRecipientPurposeAndOnwardSharingReview: true
    preventUnapprovedBulkExports: true
    requireVendorRetentionAndDispositionPath: true
    noFieldLevelSecurityFallback: RESTRICT_OR_MINIMIZE_DATA

  transformations:
    requireTransformManifest: true
    requireSourceAndOutputVersionBinding: true
    requirePrivacyRiskAndLinkabilityReview: true
    requireIndependentOutputClassificationDecision: true
    prohibitDowngradeFromEncryptionOrHashingAlone: true
    requireApprovedMaskingForTestData: true

  copiesAndLifecycle:
    includeObjectVersionsAndReadReplicas: true
    includeBackupPitrAndSnapshots: true
    includeLogsCachesExportsAndTestCopies: true
    requireCopyLevelClassificationAndOwner: true
    requireRetentionTriggerAndValidHoldCheck: true
    requireRestoreTimeCurrentPolicyReconciliation: true
    requirePerCopyDispositionEvidence: true
    prohibitInfiniteRetentionByLabelAlone: true

  runtimeDecisions:
    actions: [READ, WRITE, COPY, SHARE, EXPORT, RESTORE, DELETE, DECRYPT]
    requireTrustedPrincipalAndTenantBinding: true
    requireApprovedPurposeForAction: true
    requireObjectAndActionLevelAuthorization: true
    failClosedForUnverifiedHighRiskEgress: true
    auditDecisionMetadataWithoutRawContent: true

  reviewTriggers:
    - new_sensitive_field_or_file
    - object_version_or_source_schema_change
    - new_saas_app_or_expanded_oauth_scope
    - new_vendor_region_or_account
    - new_dataset_join_or_ai_consumer
    - change_in_iam_kms_or_resource_policy
    - source_or_classifier_label_revision
    - masking_or_transformation_change
    - active_hold_retention_or_deletion_update
    - scan_coverage_loss_or_sensitive_data_finding
~~~

### Policy analysis

**`resourceFloorRule`** applies only when a suitable linear sensitivity scale exists; other dimensions such as tenant, residency, purpose, or holds must **maintain independent conditions**. **`noFieldLevelSecurityFallback`** means that when SaaS lacks per-field protection, one must **reduce ingested data or restrict permissions/segregate workspaces**, rather than assuming an engine automatically implements that wording.

### Do not take YAML as proof of completion

A registry holding an APPROVED policy while a bucket remains public or a connector still syncs the entire CRM means **the actual control is not met**. One must verify **effective IAM, KMS grants, actual exports, SaaS app scopes, object versions, and copy destinations** against authoritative sources.

## 26. JSON manifest: classified dataset with cloud/SaaS context

The manifest separates **`classificationAtCreation`** from **`currentHandlingDecision`**, while avoiding placing raw PII or secrets in the catalog.

~~~json
{
  "assetRef": "asset-opaque-102",
  "assetType": "MANAGED_DATABASE_DATASET",
  "sourceSystemRef": "commerce-customer-service",
  "sourceScopeManifestRef": "source-scope-opaque-71",
  "sourceSchemaVersion": "v18",
  "createdAt": "2026-11-30T08:00:00Z",
  "ownerRef": "commerce-data-owner",
  "tenantScopeRef": "MULTI_TENANT_INTERNAL_SERVICE",
  "approvedPurposeRefs": [
    "ORDER_FULFILLMENT",
    "CUSTOMER_SUPPORT"
  ],
  "classificationAtCreation": {
    "labelVocabularyRef": "DATA_LABELS@2.0",
    "observedSourceRevision": 84,
    "dataCategoryRefs": [
      "CONTACT",
      "DELIVERY_LOCATION",
      "ORDER_REFERENCE"
    ],
    "confidentialityFloor": "CONFIDENTIAL"
  },
  "currentHandlingDecision": {
    "decisionRef": "decision-opaque-29",
    "policyRef": "CLOUD_DATA_CLASSIFICATION_BASELINE@3.0",
    "state": "APPROVED_WITH_RESTRICTIONS",
    "effectiveConfidentiality": "CONFIDENTIAL",
    "externalExportAllowed": false,
    "generalQaRestoreAllowed": false
  },
  "discovery": {
    "scanRef": "content-scan-opaque-23",
    "scannerPolicyRef": "CLOUD_DISCOVERY@2",
    "coverageState": "PARTIAL_COVERAGE",
    "unresolvedScopeCount": 1,
    "findingsEvidenceRef": "finding-evidence-opaque-9"
  },
  "storage": {
    "primaryLocationRef": "private-managed-db-region-a",
    "approvedRegionsRef": "CUSTOMER_REGION_SCOPE_A",
    "encryptionKeyRef": "key-opaque-4",
    "iamPolicyRef": "COMMERCE_SCOPED_DATA_ACCESS"
  },
  "copies": {
    "lineageRef": "copy-lineage-opaque-102",
    "knownCopyCount": 4,
    "unresolvedCopyCount": 0
  },
  "lifecycle": {
    "recordClassRefs": [
      "CUSTOMER_CONTACT_DATA",
      "ORDER_SUPPORT_REFERENCE"
    ],
    "retentionPolicyRef": "COMMERCE_DATA_RETENTION",
    "holdRegistryRef": "APPROVED_HOLD_REGISTRY",
    "dispositionState": "ACTIVE"
  }
}
~~~

### Interpreting this accurately

**CONFIDENTIAL** is an illustrative protection level, not a lawful basis for all processing activities. **PARTIAL_COVERAGE** means content still exists that has not been inspected. **KnownCopyCount** reflects the registry at check time, not proof that no shadow copies exist. **ApprovedRegionsRef** does not automatically prevent remote operators outside the region from reading data.

### When the manifest must change

A schema adding `identityDocument`, a newly connected SaaS app, or a data owner raising a label may require a **new `currentHandlingDecision`** while preserving **`classificationAtCreation`** for audit. Do not retroactively alter history to conceal wrong decisions; attach a new decision/evidence and enforce the change.

## 27. SQL catalog: asset inventory and copy-level classification model

The PostgreSQL model below **illustrates metadata governance**; it does not directly read production data or replace resource IAM. Catalog permissions and data still require controls because opaque references may be linkable to individuals/organizations.

~~~sql
CREATE TABLE cloud_data_asset (
    asset_ref                  text PRIMARY KEY,
    asset_type                 text NOT NULL,
    source_system_ref          text NOT NULL,
    source_scope_manifest_ref  text NOT NULL,
    owner_ref                  text NOT NULL,
    purpose_ref                text NOT NULL,
    tenant_scope_ref           text NOT NULL,
    source_schema_version      text NOT NULL,
    label_vocabulary_ref       text NOT NULL,
    source_label_revision      bigint NOT NULL,
    sensitivity_floor          text NOT NULL,
    current_handling_state     text NOT NULL,
    handling_policy_ref        text NOT NULL,
    scan_coverage_state        text NOT NULL,
    retention_policy_ref       text NOT NULL,
    created_at                 timestamptz NOT NULL,
    last_verified_at           timestamptz
);

CREATE TABLE cloud_asset_data_scope (
    asset_ref                  text NOT NULL
        REFERENCES cloud_data_asset(asset_ref),
    dataset_ref                text NOT NULL,
    record_class_ref           text NOT NULL,
    source_label_ref           text NOT NULL,
    source_revision            bigint NOT NULL,
    PRIMARY KEY (asset_ref, dataset_ref, record_class_ref)
);

CREATE TABLE cloud_asset_copy (
    copy_ref                   text PRIMARY KEY,
    source_asset_ref           text NOT NULL
        REFERENCES cloud_data_asset(asset_ref),
    object_version_ref         text,
    destination_type           text NOT NULL,
    destination_ref            text NOT NULL,
    account_or_tenant_ref      text NOT NULL,
    region_ref                 text NOT NULL,
    recipient_ref              text NOT NULL,
    purpose_ref                text NOT NULL,
    effective_label_ref        text NOT NULL,
    effective_access_state     text NOT NULL,
    encryption_key_ref         text,
    retention_policy_ref       text NOT NULL,
    copy_state                 text NOT NULL,
    last_verified_at           timestamptz
);

CREATE TABLE classification_decision_audit (
    decision_ref               text PRIMARY KEY,
    asset_ref                  text NOT NULL
        REFERENCES cloud_data_asset(asset_ref),
    action_ref                 text NOT NULL,
    policy_ref                 text NOT NULL,
    source_revision_checked    bigint NOT NULL,
    decision_state             text NOT NULL,
    reason_code                text,
    evidence_ref               text,
    reviewer_ref               text,
    decided_at                 timestamptz NOT NULL
);
~~~

### Difference between asset and copy

**`cloud_data_asset`** describes the classified source/scope; **`cloud_asset_copy`** describes copies in other accounts, SaaS, archives, or regions with their own permissions and lifecycles. Do not treat **an `assetRef` with status VERIFIED** as meaning every copy is verified. A CSV export from warehouse to SaaS must have explicit `copyRef`/`recipient`/`destination`/`purpose`.

### Catalog is not enforcement

If the database catalog says PRIVATE yet the actual resource policy grants anonymous read, effective state must come from **cloud/SaaS provider APIs and identity checks**. The catalog needs **reconciliation** rather than updates solely from IaC plans.

## 28. SQL reporting for drift and potential misclassifications

These queries only help **identify candidates for review**; they do not automatically generate or replace policy decisions. Status names are illustrative per the schema in the previous section.

~~~sql
-- Asset has RESTRICTED data scope but a lower protection floor.
SELECT DISTINCT a.asset_ref, a.sensitivity_floor,
       s.dataset_ref, s.source_label_ref
FROM cloud_data_asset AS a
JOIN cloud_asset_data_scope AS s
  ON s.asset_ref = a.asset_ref
WHERE s.source_label_ref = 'RESTRICTED'
  AND a.sensitivity_floor <> 'RESTRICTED';

-- Asset scan lacks sufficient coverage or has not been verified recently.
SELECT asset_ref, asset_type, scan_coverage_state, last_verified_at
FROM cloud_data_asset
WHERE scan_coverage_state IN (
    'NOT_SCANNED',
    'PARTIAL_COVERAGE',
    'UNSUPPORTED',
    'DECRYPT_UNAVAILABLE',
    'FAILED',
    'STALE'
);

-- Copy has public effective access for non-public data.
SELECT a.asset_ref, a.sensitivity_floor,
       c.copy_ref, c.destination_ref, c.region_ref
FROM cloud_data_asset AS a
JOIN cloud_asset_copy AS c
  ON c.source_asset_ref = a.asset_ref
WHERE a.sensitivity_floor <> 'PUBLIC'
  AND c.effective_access_state = 'PUBLIC_OR_ANONYMOUS';

-- Asset has multiple copies with differing effective labels.
SELECT source_asset_ref,
       count(DISTINCT effective_label_ref) AS distinct_labels,
       count(*) AS known_copy_count
FROM cloud_asset_copy
GROUP BY source_asset_ref
HAVING count(DISTINCT effective_label_ref) > 1;

-- Copy whose usage context has ended without a disposition outcome.
SELECT copy_ref, destination_type, purpose_ref, copy_state
FROM cloud_asset_copy
WHERE copy_state IN ('UNKNOWN', 'PENDING_DISPOSITION', 'REVIEW_REQUIRED');
~~~

### Why not auto-fix labels via SQL?

Two copies from the same source with different labels may be **one raw copy and one reviewed masked copy**; one must inspect transform lineage before treating label divergence as an error. Conversely, identical labels do not prove equivalent IAM permissions. One must check **version, provenance, data content, classification decision, and effective access**.

### Detecting source revision drift

Comparing `source_label_revision` against current labels requires **reading the trusted data classification registry** via an approved connector or sync. Do not automatically assume a new source revision always raises or lowers classification; content/scope changes must be examined specifically.

## 29. Pseudocode: classification at cloud ingest

Safe labeling must be connected to **trusted identity, field/purpose contracts, the classification registry, and destination policy**, rather than waiting until an object/table is already public before scanning.

~~~text
function classifyAndIngest(request, authenticatedPrincipal):
    actor = trustedIdentity.authenticate(authenticatedPrincipal)
    source = trustedSourceRegistry.resolve(request.sourceSystemRef)
    action = trustedWorkflow.resolveAllowedIngestAction(
        actor, source, request.workflowRef
    )
    if action is null:
        return DENY("UNAUTHORIZED_COLLECTION")

    approvedPurpose = trustedPurposeRegistry.resolve(
        action, source, actor
    )
    contract = trustedDataContractRegistry.getApprovedSchema(
        source, action, request.schemaVersion
    )
    if contract is null or approvedPurpose is null:
        return DENY("UNVERIFIED_PURPOSE_OR_SCHEMA")

    if request.hasUnknownFieldPaths(contract):
        return REJECT_WITHOUT_LOGGING_RAW_VALUES("UNAPPROVED_FIELDS")

    scope = trustedProjection.keepOnlyApprovedFields(request, contract)
    sourceLabels = trustedClassificationRegistry.resolveLabels(
        source, contract.version, scope.fieldPaths
    )

    if sourceLabels.incomplete:
        handling = trustedPolicy.protectionFloorForUnknown(source)
        releaseState = "RESTRICTED_PENDING_REVIEW"
    else:
        handling = trustedPolicy.composeLabelsAndContextObligations(
            sourceLabels, approvedPurpose,
            tenant = trustedTenantBinding.resolve(actor, source)
        )
        releaseState = "CLASSIFICATION_PENDING_VERIFICATION"

    destination = trustedDestinationRegistry.resolveApprovedPrivateTarget(
        approvedPurpose, handling, request.destinationRef
    )
    if destination is null:
        return DENY("DESTINATION_NOT_APPROVED")

    stored = trustedIngestService.writePrivateWithMetadata(
        minimized = scope,
        exactVersionBinding = true,
        destination = destination,
        handling = handling
    )
    finding = trustedScopedInspection.inspectIfRequired(
        stored.exactVersionRef, handling
    )
    decision = trustedClassificationEngine.evaluate(
        stored, sourceLabels, finding, approvedPurpose,
        currentPolicy = trustedPolicyRegistry.active()
    )

    registered = trustedCatalog.registerAssetCopyAndRetention(
        stored, decision, owner = source.ownerRef
    )
    if not registered:
        restrictAndCompensateOrQuarantine(stored)
        return REVIEW("LINEAGE_REGISTRATION_FAILED")

    if not decision.allowsScopedAccess:
        keepPrivateAndScheduleOwnerReview(stored, releaseState)
        return REVIEW(decision.reasonCode)

    trustedAccessEnforcer.applyAndVerifyEffectiveControls(stored, decision)
    return ACCEPT_METADATA_ONLY(stored.opaqueAssetRef, decision.ref)
~~~

### Key principles

- **Clients do not decide label/tenant/purpose.** Self-declared values must be verified against source, identity, and registries.
- **Schema validation differs from classification:** a validly typed field may still be unnecessary or sensitive data.
- **Delayed scan completion:** store privately until share/export approval and content coverage exist.
- **Registration failure:** if an object exists yet the catalog failed to record it, do not expose it publicly or leave it orphaned.
- **Data contract drift:** a producer adding a nested field triggers classification review rather than flowing automatically into the data lake.
- **Do not log raw requests on rejection**, including in middleware/error handlers.

## 30. Pseudocode: policy decision on READ, SHARE, EXPORT, or COPY

~~~text
function authorizeCloudDataAction(principal, resourceRef, action, target):
    actor = trustedIdentity.authenticate(principal)
    resource = trustedAssetCatalog.getCurrentVersion(resourceRef)
    sourceContext = trustedLineage.resolveSourceScopes(resource)
    currentLabels = trustedClassificationRegistry.resolveEffective(
        sourceContext, resource.objectVersionRef
    )
    currentHoldAndRetention = trustedLifecycleRegistry.resolve(resource)

    if resource.isUnknownOrStale or currentLabels.incomplete:
        if action in ["SHARE", "EXPORT", "COPY", "PUBLIC_READ"]:
            return DENY_OR_REVIEW("UNVERIFIED_CLASSIFICATION")

    tenant = trustedTenantRegistry.resolveActorAndObjectScopes(actor, resource)
    purpose = trustedWorkflowRegistry.getApprovedPurpose(actor, action, resource)
    if not tenant.isAuthorized or purpose is null:
        return DENY("TENANT_OR_PURPOSE_NOT_AUTHORIZED")

    recipient = trustedRecipientRegistry.resolve(target)
    destinationPolicy = trustedDestinationPolicy.evaluate(
        recipient, action, currentLabels, currentHoldAndRetention
    )
    if not destinationPolicy.allowed:
        return DENY(destinationPolicy.reasonCode)

    decision = trustedPolicyEngine.evaluate(
        actor, action, resource, currentLabels, tenant, purpose,
        currentHoldAndRetention, destinationPolicy
    )
    if decision.isDenyOrReview:
        auditMetadataOnly(actor, action, resource.ref, decision)
        return decision

    if action in ["SHARE", "EXPORT", "COPY"]:
        if not trustedEnforcementVerifier.canPreserveControlsAtDestination(
            decision, recipient
        ):
            return DENY("DESTINATION_POLICY_NOT_ENFORCEABLE")

    result = trustedActionExecutor.executeScoped(decision)
    if result.createdCopy:
        trustedLineage.registerCopyWithOwnerPurposeRetention(result, decision)
    trustedAudit.recordMetadataOnly(decision.ref, result.outcome)
    return result.scopedOutcome
~~~

### Why must each action be checked?

A support agent may be permitted to **READ an assigned ticket**, yet not **EXPORT 10,000 records**, not **SHARE the entire CRM**, and not **RESTORE the entire database into QA**. Similarly, a backup administrator may be allowed to **CREATE snapshots** without immediately being granted **DECRYPT or COPY_TO_EXTERNAL_ACCOUNT**.

### Preventing TOCTOU

Between classification and execution, **record owners, labels, IAM policies, or recipient grants** can change. Bind **resource identity/version and policy revision**, and re-evaluate before sensitive actions; if the environment lacks cross-cloud atomic transactions, use verified **gating, idempotency, reconciliation, and compensation**.

## 31. Verifiable classification processing state machine

A boolean column `isClassified=true` is insufficient to express that a scanner has not finished reading an encrypted file, a label was newly discovered, or a copy in another region has not yet applied IAM.

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> SOURCE_LABEL_RESOLVING
    SOURCE_LABEL_RESOLVING --> RESTRICTED_UNKNOWN: Source or scope incomplete
    SOURCE_LABEL_RESOLVING --> INSPECTION_PENDING: Trusted source label found
    RESTRICTED_UNKNOWN --> INSPECTION_PENDING: Owner and scope verified
    INSPECTION_PENDING --> REVIEW_REQUIRED: Partial coverage or conflict
    INSPECTION_PENDING --> CLASSIFICATION_DECIDED: Evidence sufficient
    REVIEW_REQUIRED --> CLASSIFICATION_DECIDED: Authorized resolution
    CLASSIFICATION_DECIDED --> CONTROLS_VERIFYING
    CONTROLS_VERIFYING --> APPROVED_SCOPED_USE: Effective controls pass
    CONTROLS_VERIFYING --> RESTRICTED_UNKNOWN: Access or copy controls fail
    APPROVED_SCOPED_USE --> RECLASSIFICATION_REQUIRED: New source / schema / recipient
    RECLASSIFICATION_REQUIRED --> SOURCE_LABEL_RESOLVING
    APPROVED_SCOPED_USE --> LIFECYCLE_REVIEW: Retention trigger or hold event
    LIFECYCLE_REVIEW --> DISPOSITION_VERIFIED: Eligible copies processed
    LIFECYCLE_REVIEW --> APPROVED_SCOPED_USE: Valid retention or hold
    DISPOSITION_VERIFIED --> [*]
~~~

### State must be bound to scope

If the raw source reaches `CLASSIFICATION_DECIDED` while a SaaS copy in region B has not yet been verified, **do not mark all copies APPROVED**. A request may complete on the catalog side while remaining **`COPY_POLICY_PENDING`** at the recipient. Each **object version, managed dataset, snapshot, restored copy, and SaaS export** needs its own appropriate state/evidence.

### Protection level when UNKNOWN

UNKNOWN does not automatically mean all data is legally RESTRICTED, yet it must carry a **conservative protection floor based on source and risk**, narrow permissions, and owner review. If a business workflow must stay operational, **private storage with restricted access** may be allowed while awaiting scan, without opening external sharing or unverified uses.

## 32. Evidence, runtime verification, and automation limits

A list of "tagged resources" alone is insufficient; one must know **which permissions the label actually changes and whether the data falls within the scanned scope**.

| Evidence | Supports claiming | Does not prove on its own |
| --- | --- | --- |
| Asset catalog and data map | Asset has recorded owner/source/purpose | No shadow copies exist outside the catalog. |
| Schema registry and field labels | Fields have classification/version definitions | Free text, blobs, or object versions were all checked. |
| Scanner findings/coverage | Inspected per specific detectors and scope | Entire dataset contains zero PII/secrets. |
| Resource tags | Required metadata is attached | IAM actually blocks anonymous/cross-account reads. |
| IAM/KMS effective access tests | A principal/action is denied/allowed at a point in time | All principals/copies/regions share the same outcome. |
| SaaS connector inventory | Integrations, scopes, and owners are known | Vendor does not retain data from prior syncs. |
| Export/copy event audit | A transfer has a reference and timestamp | Payload was minimal or destination deleted data. |
| Restore test | Backup can restore and apply current policies | All historical bytes were physically destroyed. |
| Deletion/retention evidence | Specific artifact/copy processed per scope | All other SaaS/vendor/backup copies vanished. |

### Three result levels

**CONFIGURED:** policy/tag was created. **ENFORCED:** effective controls were tested for principal/action/target/version. **VERIFIED_WITH_SCOPE:** content coverage, copies, and evidence were reconciled against a defined boundary/destination. Do not use the word VERIFIED merely because a screen displays a tag.

### Real read/deny testing when feasible

For a CONFIDENTIAL object, attempting **anonymous read** must be denied. For tenant A, attempting to read record B must be denied. For a RESTRICTED export, attempting an unapproved SaaS destination must be denied. Tests must use **synthetic records, test accounts, and never grant out-of-policy permissions in production**.

## 33. Managing risk when lacking visibility into a SaaS provider

SaaS may not let customers query **underlying storage, immutable backup versions, or internal content replicas**. Therefore, a classification program must record **visibility boundaries** rather than making absolute claims.

### Three tiers of information

1. **Customer-verified:** tenant settings, entered data, API integrations, exports, user access, labels, and shared links via supported interfaces.
2. **Provider-declared/contractual:** retention, backups, erasure, regions, subprocessors, encryption, incident handling, and audit capabilities.
3. **Unobservable:** copies not listed by APIs, deletion effects on internal backups, timing of physical sanitization, or product limitations.

### Classifying with assurance levels

An asset can carry **`dataSensitivity=RESTRICTED`, `policyState=RESTRICTED_AND_MONITORED`, `evidenceStrength=PROVIDER_ATTESTED_FOR_BACKUP_SCOPE`**. This is far more honest than applying a blanket `COMPLIANT` label to everything.

### Vendor risk and data minimization

When SaaS lacks field/row scoping or fails to provide sufficient erasure/retention evidence for highly sensitive data, the sound option may be **not putting raw data into that service**, substituting references/relays, sanitized extracts, appropriately designed encryption, or choosing another system. Do not "solve" it by setting a PUBLIC tag to ease integration.

## 34. Roles and separation of duties in a classification program

| Role | Primary responsibilities | Not permitted unilaterally |
| --- | --- | --- |
| **Data owner** | Defines data/purpose; approves categories/labels and exceptions | Granting cloud root or unbounded shared KMS access. |
| **Privacy/governance reviewer** | Reviews legal/purpose/retention/transfer obligations and data subject impacts | Executing backup deletion without recovery checks. |
| **Cloud platform operator** | Provisions private resources; manages policies, inventories, and runtime controls | Reading RESTRICTED plaintext unless required for duty. |
| **SaaS admin** | Workspace access, connectors, sharing/retention settings | Self-approving data reuse for unrelated purposes. |
| **Security engineer** | IAM/KMS/DLP enforcement, incident review, and audit controls | Unilaterally downgrading labels for operational convenience. |
| **Data engineer** | ETL/warehouse lineage, minimal projections, derived classification | Bulk exporting all raw datasets without purpose. |
| **Backup/recovery owner** | Snapshot/restore dependencies, DR, lifecycle | Releasing restores to QA without approval. |
| **QA/developer** | Uses synthetic/approved masked data per project | Restoring raw production backups into personal workspaces. |
| **Auditor** | Audits policies/decisions/evidence | Accessing all personal data/secrets indiscriminately. |
| **Vendor/partner** | Delivers service within contract/recipient scope | Onward sharing or indefinite retention without approval. |

### Separation of duties

Those who **propose labels**, those who **approve downgrades**, those who **enforce policies**, and those who **verify permissions/copies** should have independent controls commensurate with risk. Do not turn an API called by a data producer into an unmonitored path to self-downgrade labels, enable public access, and erase audits.

### Scoped exceptions

An incident response team may need access to a RESTRICTED dataset for a specific case. Handle this via a **scoped exception bound by identity/action/resource/purpose/time/destination**, rather than changing the data's label to INTERNAL to bypass policy.

## 35. Metrics and monitoring cloud/SaaS classification quality

A sound classification program does not merely count tagged resources. It must measure **real data coverage, control effectiveness, owned copies, and policy drift over time**.

| Metric | Measurement objective | Signals requiring investigation |
| --- | --- | --- |
| **Asset inventory coverage** | Assets/tenants/buckets/DBs/SaaS objects with owner/source | Unowned workspaces or buckets outside the catalog. |
| **Content scope coverage** | Share of assets with known contained datasets/versions/fields | Snapshots/buckets labeled by name without knowing content. |
| **Classification decision coverage** | Assets with a current handling decision and policy version | Many assets have tags without approvals. |
| **UNKNOWN/UNSCANNED count** | Assets lacking sufficient evidence or unsupported by parsers | Encrypted files, scanner outages, stale registries. |
| **Sensitive resource under-classification** | Resource floor lower than included content labels | Missing or improperly downgraded labels. |
| **New sensitive schema fields** | New columns/JSON paths not yet reviewed | Producer emits new PII without a contract. |
| **Source-to-copy label drift** | Copies in DR/vendors/accounts with differing labels/handling | Replication fails to carry policies; wrong permissions. |
| **Effective access policy violations** | Non-public data readable/shared by unauthorized principals | IAM, ACLs, SaaS share links, KMS grants. |
| **Cross-tenant access findings** | Tenant A actor can see tenant B data | Missing object-level authorization. |
| **Unapproved external exports** | Data copies leaving cloud/SaaS outside recipient scope | Marketplace apps or bulk CSVs. |
| **SaaS connector scope overreach** | OAuth scopes exceeding task necessity | Integration holds `READ_ALL` when only one task is needed. |
| **Data residency violations** | Copies/recipients outside approved regions | ETL, DR, vendors, AI processors. |
| **Derived-data review coverage** | Masked/synthetic/aggregate outputs have evidence | Auto-downgrade without risk verification. |
| **Sensitive data in log/AI traces** | Out-of-scope content written to observability | Raw payload capture or prompt tracing. |
| **Retention policy coverage** | Sources/copies have purpose/record class/trigger/hold | Orphaned copies lacking disposition dates. |
| **Expired data still accessible** | Data eligible for disposition remains readable | Broken cleanup, unclear legal holds, vendor copies. |
| **Restore current-policy pass rate** | Restores apply current deletions/corrections/labels/ACLs | Data resurrection or old permissions returning. |
| **False-positive/false-negative review findings** | Detector quality and business impact | Scanner lacks coverage or blocks valid work. |
| **Classification incident time-to-contain** | Time to tighten access upon under-classification | Missing runtime policy controls. |
| **Provider evidence gaps** | Unverified SaaS permissions/deletions/backups | Contractual or API capability limits. |

### Do not treat "100% resources tagged" as a sufficient goal

An organization can tag every bucket yet still **allow anonymous READ on a CONFIDENTIAL object, let an unreviewed OAuth connector sync the entire CRM, or overlook raw payloads in logs**. True metrics must combine **tag/label accuracy, discovery scope, policy enforcement, copy lineage, and lifecycle**.

### Metrics must not become a new leak source

Do not attach **customer email/phone/identityNumber** as metric labels to track classification drift. Measure by **service, category, region, policy version, action, `resultCode`, and aggregate counts**, while identity-level investigations retain dedicated scope and permissions.

## 36. End-to-end Cloud data classification test matrix

| Scenario | Expected outcome |
| --- | --- |
| Bucket contains PUBLIC images and RESTRICTED documents | Protection floor and effective permissions protect the RESTRICTED object. |
| Bucket tagged INTERNAL receives newly uploaded PII | Label/content drift detected and policy reviewed. |
| Client self-declares `classification=PUBLIC` | Trusted registry prevents downgrading or opening public access. |
| Current object is PUBLIC while noncurrent version is RESTRICTED | Version-aware inventory and READ controls still protect the old version. |
| Delete marker on object | Not treated as verified physical deletion of all versions. |
| PDF has hidden text containing a synthetic ID | Scanner/coverage review detects it or safely keeps UNKNOWN. |
| Scanner cannot decrypt archive | Does not turn "no finding" into PUBLIC. |
| Dataset schema columns are INTERNAL yet `freeText` has PII | Detection + data owner review; do not ignore free text. |
| SQL view masks phone while storage file holds raw | Direct raw file access denied to unauthorized consumers. |
| Data lake ETL adds a new field outside contract | Schema drift gate blocks/routes to review. |
| Warehouse join increases linkability | Derived dataset receives separate assessment/label. |
| Aggregate report has overly small groups | Privacy/inference review does not treat it as automatically anonymous. |
| RESTRICTED SaaS document exported as PDF | Egress rules apply; export carries lineage/recipient/retention. |
| SaaS marketplace app requests `READ_ALL_CONTACTS` | Connector review blocks permissions exceeding purpose. |
| OAuth token revoked after vendor already synced | Copy/vendor disposition workflow still must run. |
| SaaS lacks field-level restrictions | Ingested data minimized or tested compensating controls applied. |
| Tenant A reads tenant B record with same label | DENY at object/tenant scope, not clearance alone. |
| Role has READ yet attempts `BULK_EXPORT` | DENY or scope-specific approval. |
| IAM role can COPY without DECRYPT | Copy does not automatically open plaintext read access. |
| KMS grant at destination is overly broad | Destination policy verification fails. |
| Resource tag exists yet bucket ACL is public | Effective access test FAILS and permissions are tightened. |
| DR copy in region B loses label metadata | Copy reconciliation detects it; does not auto-accept result. |
| Residency-scoped data copied to unapproved region | Deny/approval review; do not consider encryption alone. |
| Cloud control plane in region A, SaaS operator in region B | Remote access/processing scope evaluated independently of storage location. |
| Old snapshot holds `identityDocument` deleted at source | Historical classification remains accurate; restore reapplies deletion. |
| Full RESTRICTED backup + INTERNAL-only incremental | Restore-point handling does not downgrade based on incremental. |
| Backup deletion candidate has an active legal hold | Not disposed against hold; decision has owner and evidence. |
| QA needs a dataset for testing | Synthetic/verified masked subset replaces raw production copy where appropriate. |
| Masked extract retains quasi-identifiers | No auto-downgrade before linkability assessment. |
| Hashed emails sent to SaaS analytics | Privacy review identifies low-entropy/linkability risk. |
| App writes raw request bodies to cloud logs | Log classification and data minimization test detects it. |
| AI tool sends full customer profile beyond necessity | Field/recipient policy blocks and uses minimal tool data. |
| Embedding index still links to users | Derived asset inventoried/classified/lifecycle-managed. |
| Scan result applied to an old object version | Version mismatch blocks publication/approval. |
| Source label raised after snapshot creation | Current handling re-evaluated; capture history preserved. |
| Classification registry unavailable | High-risk SHARE/EXPORT fails safe; never opens public access. |
| Policy file changed yet runtime not updated | Effective access test and config drift report FAIL. |
| Export created in SaaS then attached to ticket | Copy lineage/recipient/purpose evaluated. |
| Manual CSV export on personal laptop | Egress/audit detects missing owner/retention. |
| Vendor backup lacks per-object deletion API | Reports provider-attested/scheduled scope; does not claim physical verified. |
| Production backup restored to QA network | Isolation, masking/tenant access, and current deletion decisions checked. |
| CI test generates logs containing a synthetic secret | Test artifacts and log sinks do not retain raw secrets. |
| Actor can view metadata catalog | Does not automatically gain raw data read or decrypt key rights. |
| Exception used to investigate a case | Scoped strictly to identity/action/resource/purpose/time; does not alter base label. |

### Three-tier test design

**Unit:** taxonomy, label composition, unknown handling, purpose/recipient/tenant predicates, version binding. **Integration:** storage/DB/SaaS APIs, DLP scans, IAM/KMS/ABAC, connectors, copy registries, retention. **End-to-end:** use **synthetic assets** to test read/export/restore denials, source-to-DR label propagation, actual query capabilities, SaaS share links, logs, and deletion reconciliation.

### Negative tests hold special value

Do not test only that "admin A can read the right asset." Test **anonymous, cross-tenant, unapproved vendor, unauthenticated API, metadata-only role, expired session, and recipient in prohibited regions**. A policy cannot be considered working merely because the happy path returns 200.

### Verification scope must be honest

When a provider disallows access to internal backups, do not fabricate physical erasure test results. Explicitly record **API-observed, provider-attested, contract-bound, or unknown**. If a scanner samples only 10% of rows, do not report 100% coverage.

## 37. Case study: classifying data across cloud and CRM SaaS

An e-commerce company is migrating its platform to the cloud. The product team wants to **sync order data, customer support, and analytics** to improve operational efficiency.

### Initial architecture

~~~text
order-service (managed relational database):
  orderRef, orderStatus, orderItems, customerRef, deliveryAddress
  most order status fields: INTERNAL
  contact/deliveryAddress: CONFIDENTIAL

identity-service (private object storage):
  verificationDocuments: RESTRICTED
  bucket versioning enabled
  historical object versions may remain

support-service:
  ticketRef, customerRef, freeTextMessage, attachmentRefs
  freeTextMessage initially classified INTERNAL
  users sometimes paste identity numbers or API credentials

analytics:
  CDC streams entire order and support records to a cloud data lake
  warehouse joins order, user, device metadata
  exports CSV to BI tool and analyst notebooks
  source column masking exists only in SQL views

CRM SaaS:
  marketing, sales and support teams share one workspace
  a marketplace integration has READ_ALL_CONTACTS scope
  external partner has one shared folder link
  SaaS record labels are not exported reliably in CSV

cloud storage:
  one general bucket: product images + support attachments
  bucket tag = INTERNAL
  anonymous object read was enabled for product catalog
  KMS encryption is enabled for all objects

disaster recovery and test:
  weekly full snapshots + incremental changes
  DR region B copy does not inherit all IAM/tag metadata
  QA team restores production snapshots for regression tests
  old CI artifacts and debug logs are kept in object archives

AI customer support:
  RAG index contains selected ticket messages
  assistant receives customer profile and retrieved ticket history
  raw prompts and tool outputs are recorded in an observability SaaS

changes:
  new identityDocument field is added to order export JSON
  one support ticket is confirmed to contain a secret
  customer deletion/correction request was approved for contact data
  a vendor is requesting cross-region analytics access

organization constraints:
  some transaction records have separately approved retention obligations
  a scoped hold applies to selected support artifacts
  product catalog files genuinely intended for public viewing
  all customer/tenant data must remain limited to approved use

team proposal:
  tag all buckets and SaaS workspaces INTERNAL
  rely on cloud encryption and provider compliance claims
  keep all backups because recovery might be needed
  use the entire production snapshot in QA
  delete only the customer row from the active database
~~~

### Practical requirements

1. **Data inventory:** list sources, data categories, record classes, owners, purposes, storage locations, and processing regions.
2. **Label matrix:** choose classifications for orders, contacts, identity documents, ticket free text, aggregate reports, logs, embeddings, and snapshots.
3. **Resource vs. data:** explain why an INTERNAL bucket + anonymous read + encryption is a flawed design when containing RESTRICTED data.
4. **Cloud/SaaS lineage:** map paths SoR → CDC → lake → BI export; SoR → CRM SaaS → marketplace app; SoR → DR/QA; support → AI/RAG/logs.
5. **Field minimization:** propose the fields actually needed for shipping, CRM support, BI, and AI.
6. **SaaS sharing:** define how to restrict OAuth scopes, external links, bulk exports, and backup responsibilities.
7. **Policy enforcement:** design IAM/ABAC by action, tenant, purpose, region, and label; inspect KMS grants.
8. **Scanner coverage:** handle free text with secrets, PDFs/images, noncurrent versions, and unsupported/encrypted files.
9. **Drift:** handle the new `identityDocument` column and source label upgrades after copying to DR.
10. **Derived datasets:** evaluate masking/aggregation, join re-identification risk, and export restrictions.
11. **Data lifecycle:** handle retention, holds, deletion/correction, logs, and snapshot history.
12. **Restore gate:** prevent restoring deleted records or stale permissions/secrets.
13. **Metrics/tests:** build scenarios proving policies actually block unauthorized shares/tenant access.
14. **Evidence:** distinguish self-verified cloud controls from SaaS provider-attested limitations.

## 38. Reference solution guide for the case study

### Step 1 – Build a classification matrix from actual data

| Dataset / asset | Illustrative classification | Special scope/conditions |
| --- | --- | --- |
| Public product catalog | PUBLIC after approval | Only objects approved for publishing; separate bucket/prefix if needed. |
| Order status and items | INTERNAL or higher per context | Do not assume all order values are anonymous. |
| Customer contact/delivery address | CONFIDENTIAL | Tenant/action/purpose scope and external export limits. |
| Identity verification documents | RESTRICTED | Private object versions, scoped decrypt, separate retention. |
| Support ticket free text | CONFIDENTIAL/RESTRICTED depending on content | UNKNOWN/review if scanner insufficient; secret incident handling. |
| Joined analytics raw table | At least per content/linkability | Do not rely on the low level of individual disjoint sources. |
| Aggregate dashboard | Evaluated by output/risk | Small groups or query differencing can disclose individuals. |
| Object snapshots/DR copies | Floor per recoverable data | Historical copies may hold deleted ID data. |
| QA full production restore | Per raw production content | Do not auto-downgrade because the environment is test. |
| RAG embedding/index | Classified by source/linkability | Do not treat embeddings as automatically anonymous. |
| AI prompts/debug logs | Per actual transmitted content | Do not capture raw profiles/tool outputs by default. |

### Step 2 – Restructure storage before opening access

Separate the public catalog from support/identity objects if per-object policy is hard to prove; keep **private by default**, allowing anonymous read only for truly PUBLIC and published objects. RESTRICTED `identityDocument` items must maintain **per-version inventory**, not relying on bucket-level INTERNAL tags. Encryption remains active, yet **must never be used as justification to open read access**.

### Step 3 – Narrow analytics and CRM

The CDC pipeline should ingest **only the tables/fields/rows needed for approved analytics purposes** or use reviewed aggregate/derived views. Raw underlying lake files must not allow bypassing column masking via storage IAM. The CRM connector should transfer **`contactRef`/approved support fields** as needed rather than `READ_ALL_CONTACTS`; verify data already synced prior to revocation and request scoped vendor disposition.

### Step 4 – Classify and contain secrets in support

Support-service free text/attachments require **content-based classification, metadata/OCR where appropriate, and coverage states**. When a potentially active credential is found, trigger incident response with the owner to evaluate revocation/rotation, restrict access to stored copies, and trace copies transmitted through logs/AI. Do not print secret values into classification report tickets.

### Step 5 – Manage source/DR/QA copies

Attach **`classificationAtCapture` and `currentHandlingDecision`** to full/incremental backups, along with chain dependencies and copy lineage. Reconcile IAM/labels/KMS in region B using effective tests; do not let QA restore raw production for routine testing—use **synthetic or verified masked subsets**. If forensic restore is required, enforce approval/case/time/region/scope and private isolation.

### Step 6 – AI/RAG and observability

The assistant may access only **tickets/documents authorized for the user and purpose**, via trusted retrieval/tool access. Prompts receive only fields needed for the question, not the full profile. Log traces record **`templateRef`, `toolAction`, `status`, token count, `reasonCode`, and opaque `correlationRef`** rather than raw prompts, tool results, or retrieved chunks. Provider regions/retention and derived vector copies must be reviewed.

### Step 7 – Handle deletion/correction alongside retention

Distinguish contact data eligible for disposition from transaction records or support artifacts under valid holds. Reconcile **SaaS, BI CSVs, lake, logs, AI indexes, object versions, snapshots, QA restores, and vendors**, tracking per-copy disposition state. When restoring historical snapshots, **reapply current deletions/corrections/labels/ACLs/secrets** from trusted sources before opening service.

### Step 8 – Tests and evidence

Use synthetic documents/IDs/canaries to test **anonymous READ, cross-tenant READ, unauthorized EXPORT, SaaS connector scopes, object version access, scanner UNKNOWN, IAM/KMS drift, DR label propagation, restored deleted records, and log/AI data minimization**. Evidence consists of **manifests, version-bound scan findings, policy decisions, effective access checks, copy reconciliations, and provider attestations where needed**, not merely screenshots of dashboard labels.

### Step 9 – Tracking outcomes

The program shows real progress when **raw copies decrease, field/row scopes are explicit, labels grow more accurate, unapproved recipient paths are blocked, and backup/test/AI/log lifecycles and restore safety are verified**. Never use tag count as the sole metric.

## 39. Common mistakes

| Anti-pattern | Why it is insufficient or dangerous | How to address |
| --- | --- | --- |
| Labeling by bucket/app name | Does not reflect mixed content | Data scope inventory and protection floor. |
| Treating cloud resource tags as true classification | Tags may not cover rows/objects/versions | Trusted data labels + effective policy mapping. |
| Cloud encryption means data can be treated as PUBLIC | Decryption/reads still expose plaintext | Classify by content; separate IAM/KMS. |
| Picking the majority file label | A single RESTRICTED file raises risk | Do not use mean/majority instead of protection floor. |
| Unknown content defaults to INTERNAL | UNKNOWN may contain PII/secrets | Restrict/private + owner review. |
| Scanner "no findings" means no PII | Coverage/parsers/sampling have limits | Coverage states + source context. |
| Scanning metadata while skipping bodies | Hidden/free text/OCR may hold IDs | Appropriate content inspection; record gaps. |
| Data in SaaS is not our responsibility | Customer still chooses purpose/access/connectors | Shared responsibility and vendor governance. |
| SaaS "Confidential" label auto-blocks CSV export | Exports can strip labels/ACLs | Egress controls, recipient/lineage review. |
| Granting OAuth `READ_ALL_CONTACTS` for one task | Connector sees beyond necessity | Scoped API/proxy or do not integrate. |
| Revoking token means vendor deleted data | Previously synced copies remain | Vendor disposition evidence. |
| Not classifying document comments/attachments | Unstructured content easily holds PII | Free-text/attachment policies and scans. |
| Making bucket public for everything because catalog is public | Support/ID objects leak | Segregate storage/prefixes and effective access. |
| Checking only current object version | Historical versions may keep IDs | Version-aware inventory and permissions. |
| SQL view masked so underlying files are safe | Raw data lake files readable directly | Storage IAM, not SQL alone. |
| Data warehouse joins always reduce sensitivity | Linkability/inference can increase | Derived classification review. |
| Aggregates are always anonymous | Small groups and repeated queries can disclose | Inference tests/k-anonymity-like risk assessment where appropriate. |
| Hashing emails is anonymization | Low-entropy and cross-joins | Evaluate linkability/do not collect field if unneeded. |
| QA uses full production snapshot because it is encrypted | QA restore allows reading raw data | Synthetic/verified masked + isolation. |
| New incremental label lowers entire backup label | Full base remains sensitive | Restore-point scope and dependency review. |
| Source deleted PII so existing backups are now safe | Historical copies retain old state | Current vs. capture classification, restore gate. |
| Ignoring logs/traces as mere telemetry | Logs may contain payloads/tokens/PII | Event allowlists, log classification/lifecycle. |
| Embeddings lack plaintext so they are PUBLIC | Can still link/infer data | Source/derived lineage and risk review. |
| SaaS vendor compliant means any data can be sent | Purpose/fields/recipient differ from compliance claims | Data minimization and contract-specific assessment. |
| Data residency examines only DB location | Remote reads, vendors, logs, backups reside elsewhere | Full processing/access/recipient map. |
| Data owner self-downgrades label for fast sharing | Lacks independent decision/evidence | Approvals/versions/audits and scoped exceptions. |
| Deployed IAM policy guarantees correct permissions | Actual ACLs/grants may bypass | Effective principal-action tests. |
| READ role has bulk export permission | Different action exposure level | Action-specific policies by volume/recipient. |
| One admin account views all tenants | Breaks tenant isolation | Trusted tenant/object authorization. |
| Shared KMS key destroyed to delete one record | May destroy data that must be retained | Key dependencies and scoped deletion. |
| Extending retention solely due to RESTRICTED label | Labels do not prove retention obligations | Purpose/record class/trigger/hold. |
| Deleting at SoR deletes everywhere | Replicas, backups, SaaS, indexes, logs remain | Per-copy disposition and verification. |
| Vendor saying "will delete" = physical deletion verified | Lacks per-copy evidence | Report provider-attested/scheduled accurately per scope. |
| Dataset has tags without owner/lineage | Unclear who acts when policies change | Owner, source, purpose, and copy graph. |
| Running only happy-path tests for authorized admins | Cross-tenant/public/export bypasses go undetected | Negative tests with synthetic identities. |
| Using raw production records to test DLP | Creates new exposure risks | Synthetic documents/canaries and scoped access. |

## 40. Self-assessment checklist and learning outcomes

- Do I understand **Cloud data classification** is a decision based on content and context, not merely cloud tags?
- Can I distinguish **data category, label, resource tag, content finding, record class, purpose, and control mapping**?
- Do I know the organization's data responsibilities across **IaaS, PaaS, SaaS, and multi-cloud**?
- Does the inventory cover **storage, DBs, warehouses, SaaS, files, queues, logs, AI, backups, tests, and vendors**?
- Have I identified **`sourceRef`, owner, tenant, purpose, region, recipient, label revision, and `retentionRef`**?
- Do I know why objects within **the same bucket** can have different sensitivities?
- If a resource cannot be segmented, have I applied a **protection floor** matching actual content?
- Do I avoid using majority/average labels as the protection level for mixed data?
- Have I distinguished **scanned content**, UNKNOWN content, and parser/decrypt failures?
- Do scanners record **scope, data categories, coverage, version, and evidence** instead of vague CLEAN flags?
- Have I addressed **PDFs/images/OCR/free text/nested JSON/secrets** and derived copies?
- Are resource metadata/tags **mapped to real IAM/KMS/DLP/retention controls**?
- Is there **effective access verification** for anonymous, external, cross-tenant, and bulk export paths?
- Have I separated permissions for **READ, WRITE, COPY, SHARE, EXPORT, RESTORE, DELETE, and DECRYPT**?
- Are caller-supplied tenant/purpose/label values **verified against trusted registries**?
- Does object storage classify **current/noncurrent versions, snapshots, and replicas**?
- Do managed DBs/lakes/warehouses control **columns, rows, joins, underlying raw files, and query exports**?
- Do SaaS workspaces/documents/tickets/attachments track **owners, labels, share links, external users, and history**?
- Do SaaS integrations hold **need-based OAuth scopes**, rather than arbitrarily reading the entire tenant?
- Upon revoking an integration, do I account for **data already synced to the vendor**?
- Do I avoid confusing **encryption/TLS** with lowering sensitivity levels?
- Are key grants and decrypt permissions scoped by data/recipient/region?
- Does data residency examine **storage, copies, compute, remote access, SaaS subprocessors, and AI vendors**?
- Have I evaluated derived outputs after **masking, hashing, tokenization, aggregation, and synthetic generation**?
- Do raw snapshots and masked outputs carry **separate manifests/labels/retention backed by evidence**?
- Do logs/traces/error reports apply **field-level minimization** without recording requests/prompts/secrets by default?
- Does AI/RAG/vector data carry classification based on source, purpose, and linkability?
- Do I distinguish **`classificationAtCreation`** from **`currentEffectiveHandlingDecision`**?
- When fields/schemas, regions/vendors, OAuth scopes, or detections change, do I have **reclassification triggers**?
- Do backups, object versions, DR, QA restores, and exports have **copy lineage and owners**?
- Is retention determined by **purpose/record class/trigger/hold**, rather than a single label?
- Do restores apply current **deletion/correction/label/ACL/secret states** before serving?
- Are SaaS provider limitations documented by **assurance/evidence scope**, without claiming physical deletion authority?
- Are YAML policies/JSON manifests/SQL catalogs treated strictly as **design**, with runtime enforcement verified?
- Do I have tests for **public access, tenant leakage, copy drift, scan UNKNOWN, export denial, restore safety, and vendor scope**?
- Do tests use **synthetic data** rather than real production records?
- Do metrics measure **coverage, drift, exposure, copies/retention, and policy effectiveness**, rather than total tag count alone?
- Can I explain **who decides labels, who enforces controls, who verifies, and who approves exceptions**?
- Can I prove a cloud/SaaS asset is **collected, stored, read, copied, exported, shared, restored, and deleted** strictly within approved scope?

**Expected learning outcome:** learners can design and operate **Cloud data classification** across IaaS, PaaS, SaaS, and multiple providers; build data inventories, taxonomies, and provenance-backed labels; accurately classify data scopes, object versions, database fields/rows, SaaS documents, and derived data; map classifications to IAM/ABAC, KMS, DLP, recipients, residency, masking, retention, and deletion; manage snapshots, exports, logs, AI, and test data via copy lineage; and build **policy YAML, JSON manifests, SQL catalogs, pseudocode, test matrices, metrics, and evidence** to prove data is handled **for the right purpose, right recipient, right region, right duration, and right protection level**.
