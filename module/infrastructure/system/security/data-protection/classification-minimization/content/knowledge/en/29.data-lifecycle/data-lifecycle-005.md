# Store data

## 1. What is Store data in the data lifecycle?

**Store data** is the stage of **writing, organizing, protecting, and maintaining data in one or more storage locations** to serve defined usage purposes. This activity is not merely calling an INSERT statement, writing an object to a bucket, or saving a backup copy. It involves **deciding whether to keep the data, which fields to keep, in which trust domain, under what permissions, with what integrity, retention period, and deletion conditions**.

For example, a delivery system receives a customer's name, phone number, address, and delivery instructions. Not every service needs all of this information. **ShipmentService** needs certain attributes during delivery; **BillingService** needs appropriate payment evidence; **Analytics** may only need aggregated statuses; **Support** should only see fields belonging to the ticket being handled. If every service stores a complete CustomerEntity object, the system spawns multiple copies, widens read access, increases backup costs, and lengthens the time to fulfill deletion requests.

The **"Store data"** lesson belongs to the **Data lifecycle** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. This module focuses on designing data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scope. Learners apply **masking, collection limits, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle**. In this lesson, storage is a **continuous governance decision**, not a one-time technical action.

**Overarching principle:** do not store data unnecessary for a permitted purpose; for data that must be stored, choose an architecture that **reduces copies, reduces who can read it, ensures accuracy, provides needed availability, and supports end-of-lifecycle disposition**.

### Learning outcomes

After this lesson, learners will be able to:

1. Interpret the **Store data** stage relative to Collect, Process, Share, Archive, and Delete across the entire data lifecycle.
2. Design storage decisions by **purpose, data category, verified classification label, tenant, owner, provenance, and duration**.
3. Choose storage models for **databases, object storage, files, queues, caches, search, vectors, logs, and backups** based on need instead of defaulting to copying all data.
4. Build a **logical/physical data map** and identify derived copies, versions, replicas, and temporary data.
5. Apply **authorization, tenant isolation, encryption, key management, and integrity/accuracy** to stored data.
6. Create **retention/deletion policies** and handle legal holds, corrections, restores, and cryptographic erasure within limits.
7. Write **storage policy-as-code, illustrative SQL, and pseudocode** for controlled write/read/delete flows.
8. Evaluate **backups, disaster recovery, logs, AI/RAG, test/staging, and external processors**.
9. Build a test matrix, KPIs, and evidence on minimization level, deletability, and access permissions.
10. Spot mistakes such as "once encrypted it can be kept forever", "soft delete is complete deletion", "TTL means every copy disappears", and "backup restore is always safe".

## 2. Placing Store data properly in the data lifecycle

A record may pass through **collect → validate → process → store → use/share → archive long-term when needed → correct/delete → verify**. In practice, the lifecycle is not always linear: each update can create a new version, each emitted event can create another consumer copy, and each backup can create an independent recovery point.

~~~mermaid
flowchart LR
    PURPOSE[Purpose and data inventory] --> COLLECT[Collect minimum data]
    COLLECT --> VALIDATE[Validate, classify, authorize]
    VALIDATE --> STORE[(Store in approved domain)]
    STORE --> USE[Use/process with scope]
    USE --> SHARE[Share minimum to recipient]
    STORE --> COPY[Cache, index, derived copies]
    STORE --> BACKUP[Backup/replica]
    SHARE --> RECIPIENT[Processor/recipient copy]
    STORE --> REVIEW[Retention and quality review]
    COPY --> REVIEW
    BACKUP --> REVIEW
    RECIPIENT --> REVIEW
    REVIEW --> CORRECT[Correct/update lineage]
    REVIEW --> ARCHIVE[Archive only if justified]
    REVIEW --> DELETE[Delete/dispose on lawful trigger]
    CORRECT --> STORE
    ARCHIVE --> DELETE
    DELETE --> VERIFY[Verify scope, exceptions and residual copies]
~~~

### 2.1. Inputs of Store data

Before writing an asset to storage, you typically need to know **the source and creation event, owner/steward, purpose, processing rights, label and data category, destinations, data contract, retention trigger, content reliability, and storage controls**. Without these, "store first and classify later" easily creates hard-to-delete shadow databases.

### 2.2. Outputs of Store data

A successful store operation does not just create a row/object; it must create or link **asset identifier, owner, classification, retention policy reference, access scope, storage location, object/version reference, and appropriate evidence information**. Systems can store metadata in an independent catalog rather than repeating everything in every row, provided **authoritative sources and reference relationships** are verifiable.

### 2.3. Store does not mean lawful processing

Data that is encrypted, placed in an approved region, and tightly permissioned can still **be retained past its purpose or over-collected**. Encryption does not itself create purpose, authorization, or retention.

## 3. Distinguishing logical record, physical copy, and derived data

A **logical record** is a business unit, such as an order, ticket, or evidence photo. A **physical copy** is an actual data copy residing in a database, replica, object version, cache, export, or backup. **Derived data** is information created from source data, such as previews, OCR transcripts, BI aggregates, embeddings, or AI summaries.

| Object | Example | Separate governance focus |
| --- | --- | --- |
| **Logical asset** | shipment-204 | Owner, purpose, label, lifetime, business permissions |
| **Primary row** | shipment table in primary DB | Schema, field allowlist, row/tenant access |
| **Read replica** | DB copy in another region | Encryption, location, reader grants, backups |
| **CDC stream** | Shipment changes after update | Payload minimization, retention, consumer scope |
| **Cache entry** | shipment:204 kept for minutes | TTL, tenant isolation, plaintext copy if present |
| **Search document** | Index for Support | Field projection, indexing metadata, and search rights |
| **File attachment** | Delivery proof photo | Object versions, EXIF, previews, access, deletion |
| **OCR text** | Text extracted from image | Separate label, storage location, delete with source |
| **Export CSV** | Report for reconciliation | Recipient, file copy, TTL, and retention rules |
| **Backup snapshot** | DB at a point in time | Key dependencies, restore, retention, and ledger |
| **AI vector chunk** | Embeddings and metadata | Linkability, scope, model/service access |
| **Audit event** | State change occurred | No raw PII/secrets, separate retention |

### 3.1. One asset can have multiple locations and versions

A phone number field may reside in **primary DB, cache, search index, file exports, event bodies, logs, and backups**. Deleting from the primary DB does not prove those other copies were deleted. The data map needs **source → copy → derivative → recipient → retention/deletion action**.

### 3.2. Do not duplicate data just for query convenience

Before denormalizing or copying a profile, ask:
- Can we **join/reference the authorized source** instead of storing everything?
- Can we build a **minimal projection** per task?
- Will copies be updated/deleted when the source is corrected, relabeled, or reaches purpose end?
- Are sync costs, expanded access, and backup overhead proportional to the required latency?

Sometimes an **immutable minimal snapshot** is needed for audit/reconciliation; yet you must specify exact fields to keep and obligations, rather than using "audit" as an excuse to store everything forever.

## 4. Deciding "need to store?" before deciding "where to store?"

Data may **need temporary processing** without needing **long-term storage**. For example, a delivery eligibility service may need an address during route calculation, whereas a statistics service does not need to store the original address.

### 4.1. Purpose–field–necessity matrix

| Field or asset | Illustrative purpose | Store in this service? | Scope/condition |
| --- | --- | --- | --- |
| shipment_id | Track shipment | Yes | Identifying key, avoid embedding PII |
| status | Delivery updates | Yes | Status version and timestamp |
| delivery_contact | Active delivery | Conditional | Only contact service needs it, time-bounded |
| recipient_address | Delivery dispatch | Conditional | Store only when truly needed, narrow access |
| identity_document_raw | Exception verification | Only in approved flow | Dedicated store, case access, retention limit |
| payment_card_secret | Not ShipmentService's job | No | Use appropriate token/payment service |
| marketing_preference | Delivery analytics | No | Do not add to Shipment payload |
| error_stack_with_customer | Technical diagnostics | Do not store raw | Safe refs/reason codes in logs |
| shipment_summary | BI/analytics | Possible | Appropriate aggregates, no raw contacts |
| short-lived signed URL | Temporary distribution | Do not keep long in logs | Token scope/expiry, avoid telemetry |

**Rule:** store a field only with **clear purpose, real necessity, owner, and lifecycle policy**; if only a computed result is needed, consider storing the **minimal result** instead of raw ingredients.

### 4.2. Distinguishing "must store", "may store", and "must not store"

- **MUST_STORE**: a record with an approved legal obligation or business need, required to be kept within a defined scope.
- **MAY_STORE_IF_REQUIRED**: kept only in specific scenarios/tasks, with triggers and conditions.
- **DO_NOT_STORE**: service lacks purpose, data is excessive, or prohibited in that pipeline.
- **PROCESS_EPHEMERALLY**: process in memory/temporary secure execution without creating unneeded persistent copies.
- **REVIEW_REQUIRED**: insufficient info on purpose/label/recipient; do not store routinely.

One field may be MUST_STORE in service A yet DO_NOT_STORE in service B. **There is no universal "store or not" property valid across all systems.**

## 5. Classification: labels drive protection levels, not duration

The **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN** scale below is illustrative only. Also attach **data category, tenant, purpose, recipient, environment, source provenance, and regulatory/contract obligations when applicable**.

| Label/category | Storage design considerations | What must not be inferred |
| --- | --- | --- |
| PUBLIC/published | Integrity, versions, published source | Unapproved originals are also public |
| INTERNAL/operations | Internal IAM, managed encryption, retention by purpose | Everyone in org has access |
| CONFIDENTIAL/personal_contact | Need-to-know, tenant/record scope, limited copies | Every encrypted service may store contacts |
| CONFIDENTIAL/financial_record | Accuracy, provenance, audit, compartments | Must keep as long as contacts |
| RESTRICTED/identity_document | Narrow key/domain, separate scan/preview, export control | Encrypted means safe to index openly |
| RESTRICTED/authentication_secret | Secret manager, scoped workloads, no logs/traces | A shared DB table fits secrets |
| derived_sensitive | Evaluate content and inferability | Aggregates/embeddings are always anonymous |
| UNKNOWN/REVIEW_REQUIRED | Temporary protection, inspect label and purpose | Unlabeled means low sensitivity |

### 5.1. Verified effective label

Clients, file names, or AI classifiers may self-declare a label. Runtime policies must rely on an **authoritative/versioned effective label**, with conflict resolution rules. If a file named "internal.txt" contains an ID scan, do not trust the extension or filename to place it into an INTERNAL store.

### 5.2. Labels are not retention clocks

A RESTRICTED asset stored temporarily for verification may need early deletion; a CONFIDENTIAL record kept under an obligation may persist longer. **Retention duration comes from record class, purpose, retention trigger, legal holds, and real obligations**, not merely the label.

### 5.3. Label upgrades/downgrades affect copies

When an attachment changes from CONFIDENTIAL → RESTRICTED, do not just flip one label column; **review buckets, access grants, cached previews, search indexes, CDNs, object versions, and key domains**. When downgrading for publication, create a **separate redacted/approved copy** rather than altering permissions on the original.

## 6. Data inventory and storage registry

Before storing, the system needs a trusted **registry or data catalog** to know which domain an asset belongs to and which rules apply. The registry should also track copies services may spawn automatically.

| Catalog field | Question |
| --- | --- |
| asset_class/record_class | Which business data type? |
| asset_safe_ref | Safe identifier; do not encode email in primary key |
| owner/steward | Who decides purpose and classification? |
| verified_label/category_tags | Which protection level and sensitivity categories? |
| purpose_ref | What reason justifies storing and using? |
| tenant/compartment | Which data domain, who has rights? |
| source/provenance | Where did data come from and which version? |
| storage_domain | Which DB/bucket/topic/index, environment/region? |
| encryption_key_domain | Which key, which principals decrypt? |
| authorization_policy | Policy ID/version and relation checks |
| retention_policy_ref | Anchor, deadline, review, and disposition |
| legal_hold_ref | Any specific active holds? |
| lineage/derived_refs | Copies, indexes, exports, OCR, AI outputs |
| backup/replica refs | Systems holding secondary copies |
| lifecycle_state | ACTIVE, RESTRICTED, ARCHIVED, DELETION_PENDING, DISPOSED… |
| evidence | Last scan, policy version, verification outcome |

### 6.1. The catalog is also data needing protection

Key aliases, object paths, filenames, or asset IDs can reveal sensitive info. Catalogs should use **opaque refs**, access control, retention, and minimal logs; do not put raw customer profiles or secrets in metadata for search convenience.

### 6.2. Catalogs do not automatically reflect all physical copies

When backends create caches, databases create snapshots, observability agents log payloads, or BI exports to SaaS, the **registry must be reconciled against actual infrastructure**. A missing catalog row does not mean a copy does not exist.

## 7. Choosing storage types from business and data protection requirements

| Storage | Suitable when | Risks if used without control |
| --- | --- | --- |
| **Relational DB** | Relations, transactions, constraints, structured queries | Full-row access, query dumps/logs, backups/replicas |
| **Document/NoSQL** | Flexible schemas, aggregate documents | Easy to over-serialize fields, nested PII, differing TTL semantics |
| **Object storage** | Files, images, PDFs, large binaries | Public links, object versions, metadata, previews |
| **Key-value cache** | Reproducible repeated data, short TTL | Plaintext cache, tenant collisions, persistent snapshots |
| **Search index** | Text search, filtering, relevance | Index retains raw PII, ACLs out of sync with source |
| **Vector store** | RAG/semantic chunk retrieval | Chunks/metadata may be sensitive, tenancy and deletion |
| **Message broker/event log** | Async state propagation, scoped replay | Overbroad payloads, DLQs, long retention, consumer copies |
| **Data warehouse/lake** | Purposeful analysis and aggregation | Multi-tenant copies, small groups, exports, query result caches |
| **Log/APM/tracing store** | Technical monitoring, bounded investigation | Raw headers, prompts, tokens, app errors |
| **Secret manager** | Governed credentials, keys/short-lived secrets | Exposed by copying secrets into other tables/logs |
| **Backup/archive** | Recovery and valid retention obligations | Key dependencies, restore risks, overdue data |
| **Client/offline** | Offline use or special latency needs | Hard to revoke, unmanaged devices, local caches |

**Do not choose storage merely because it is cheap or easy.** Decisions should weigh **consistency, transactionality, indexing, volume, availability, recoverability, data boundaries, IAM, key custody, residency, deletion cost, and policy provability**.

### 7.1. Storage design differs from data model

A record may sit in an encrypted database yet have an entity with too many fields. Distinguish **choosing storage technology** from **designing data contracts**. Turning on TDE does not make a full-payload CustomerEntity minimal.

## 8. Store data architecture with pre-write decision points

A controlled write path includes **authorization, input validation, classification, projection, storage policy lookup, transactional write, and lineage/evidence**. Depending on business needs, steps may execute across services; what matters is **no bypass paths**.

~~~mermaid
flowchart TD
    API[Approved inbound API/event] --> ID[Authenticate actor/service]
    ID --> AUTH[Authorize action tenant asset purpose]
    CLASS[Trusted label category owner registry] --> DECIDE[Storage Policy Decision]
    PURPOSE[Purpose and retention registry] --> DECIDE
    AUTH --> VALIDATE[Validate format provenance and integrity]
    VALIDATE --> PROJECT[Select minimum fields and versions]
    PROJECT --> DECIDE
    DECIDE -->|DENY| STOP[No persistent raw copy]
    DECIDE -->|REVIEW| Q[Restricted quarantine with TTL]
    DECIDE -->|ALLOW| TX[Transactional versioned write]
    KEY[Key domain and encryption controls] --> TX
    TX --> DB[(Approved primary store)]
    TX --> OUTBOX[Minimal event/outbox]
    DB --> CACHE[(Bounded cache or index only if needed)]
    DB --> BACKUP[(Approved backup/replica)]
    OUTBOX --> CONSUMER[Approved consumer projection]
    DB --> META[Catalog lineage and retention metadata]
    CACHE --> META
    BACKUP --> META
    CONSUMER --> META
    META --> RECONCILE[Periodic reconcile and deletion/restore checks]
~~~

### 8.1. Policy Enforcement Points are not only at the gateway

A gateway can block invalid requests, yet **batch jobs, ETL, admin scripts, CDC consumers, and background workers** can write directly to storage. Write paths must traverse **the same policy or equivalent verified PEP**; storage IAM should grant only minimal roles per workload.

### 8.2. Fail-safe controls

If the catalog fails to return a verified label or retention policy is missing, do not auto-assign INTERNAL and write normally. Depending on risk, **DENY, REVIEW, or hold temporarily in access-restricted/TTL quarantine** per approved policy; never store indefinitely in an unclassified state.

### 8.3. Avoid logging before validation

A request might be DENIED while middleware already logged raw JSON, meaning the data was still **stored** in observability. Design requires **log allowlists from ingress**, not only in database write code.

## 9. Designing schemas and data contracts for minimal storage

A data contract should specify **fields, data types, nullability, max lengths, validation, sensitivity, purpose, consumers, retention disposition, and update semantics**. Do not rely on a convenient entity class and serialize everything.

| Field | Storage decision | Validation/integrity | Privacy note |
| --- | --- | --- | --- |
| tenant_ref | Required reference | Trusted auth context | Do not trust self-declared tenant |
| shipment_ref | Required | Stable opaque ID, unique scope | Do not encode phone numbers |
| delivery_status | Required | Enum/version, transition rules | Do not store arbitrary text containing PII |
| recipient_contact_ref | Conditional | Reference to service/contact domain | Avoid copying raw contacts into other services |
| dropoff_window | Conditional | Timezone/precision fitting use case | Avoid overly sensitive location inference |
| raw_address | Conditional in delivery domain | Format validation, field-level rights | Separate post-delivery retention |
| identity_document_ref | Restricted flow only | Object version and verification state | Do not put full PDF in row |
| processing_purpose_ref | Required governance metadata | Approved registry | Bounds data use |
| retention_anchor | Required when stored | Authoritative business event/date | Do not blindly use created_at for every policy |
| label_version | Required governance reference | Verified effective label | Do not trust client |
| updated_version | Required concurrency | Optimistic locking when appropriate | Prevents overwriting accurate data |
| user_supplied_notes | Optional and controlled | Length, content risk, encoding | May contain accidental PII |

### 9.1. Avoid uncontrolled "misc" JSON columns

A free-form JSON metadata column is convenient yet lets **IDs, secrets, and base64 attachments** slip in unreviewed. Require schema/allowlist/versioning or an unstructured zone with **governed classification and retention**.

### 9.2. Keep references instead of raw duplicates when appropriate

For instance, ShipmentService stores **recipient_contact_ref** instead of the full phone number. When needed, it calls the authoritative service using identity/tenant/task scope and valid timeframe. Trade-offs are **availability, latency, consistency, and rate limiting**. If an immutable snapshot is needed for valid evidence, retain only essential fields under a separate policy rather than copying full profiles.

## 10. Segmenting storage by tenant, category, and purpose

A physical database can host multiple tenants, yet **logical segmentation** and read permissions must be enforced. For more sensitive data, separate **schemas/databases/buckets/compartments/key domains** may be needed depending on risk and operations.

| Measure | Strengths | What to verify |
| --- | --- | --- |
| Tenant ID in row | Easy multi-customer management | Do all queries and admin tools filter tenant properly? |
| Row-level security | Supplements DB policy where supported | Session identity/config and bypass roles |
| Separate schema/database | Reduces blast radius and linkage rights | Migrations, key management, and operations |
| Separate bucket/prefix | Easy object IAM grouping | Prefix alone may not be a security boundary |
| Compartment/key domain | Limits decrypt rights by use case | Are KMS grants and workload identities truly separate? |
| Separate account/project/region | Stronger architectural isolation | Cost, IAM propagation, DR, and data residency |
| Per-object DEK + scoped KEK | Limits certain compromise scopes | Recovery, metadata, object-level rights |
| Application-level field encryption | Protects against intermediate layers | Queries/indexes, decrypt locations, nonces/integrity |

### 10.1. Key boundaries must align with authorization

Having 100 per-tenant key aliases while one service account holds **decrypt across all 100** provides limited tenant isolation. Evaluate **actor → service → KMS grant → key domain → asset** alongside API authorization and plaintext handling.

### 10.2. Do not use key selection to replace policy

A user able to decrypt a key is not automatically authorized to read every record under it. **KMS knows workloads and keys**, not usually which ticket an agent is assigned; the backend must check **subject, action, resource, tenant, and purpose** before releasing data.

## 11. Encryption at rest, DEK/KEK, and integrity

**Encryption at rest** reduces risk if a volume, object, or snapshot is accessed without keys. However, it does not stop an authorized application from reading raw data via SQL/APIs or writing plaintext to logs.

### 11.1. Distinct layers

| Layer | Main protection | Does not automatically protect |
| --- | --- | --- |
| Volume/disk encryption | Bytes on media under proper conditions | Queries by valid app/DB operators |
| Transparent database encryption | Data files and engine-supported components | CSV exports, API outputs, external logs |
| Storage service-side encryption | Objects in storage within configured scope | Clients with GET rights still receive plaintext |
| Application-level encryption | Fields/blobs before intermediate storage | Where app decrypts; raw indexes and caches |
| Envelope encryption | DEK for data, KEK protects DEK, domain/version | User-record authorization if service holds decrypt grant |
| TLS/mTLS | In-transit protection between properly authenticated endpoints | Data after arrival and decryption at recipient |
| Cryptographic authentication | Detects ciphertext tampering with proper AEAD | Business accuracy of source data |

### 11.2. Authenticated encryption and key lifecycle

For data needing confidentiality/integrity at the application layer, use **approved cryptographic profiles/libraries**, never custom algorithms; when using AEAD, properly manage **nonce uniqueness, tag verification, and AAD/context**. DEKs may be wrapped by KEKs in KMS/HSM; policies need owners, key scopes, rotation, compromise response, and recovery.

**Key rotation, DEK rewrapping, and re-encryption differ.** Creating a new key version does not mean old ciphertexts changed keys or old backups no longer depend on old keys. Never destroy keys before verifying recovery needs of data still required to be kept.

### 11.3. Encryption does not license indefinite retention

A record past its purpose must not be kept longer merely because AES is enabled. **Retention, holds, and erasure** still apply; key destruction can assist disposition only under provable conditions regarding **independent keys and all copies**.

## 12. Authorization and least privilege on stored data

Storage access typically spans multiple layers: **application authorization, database grants, storage IAM, key management, backup/DR roles, and export recipient rights**. Each serves a distinct role.

### 12.1. Distinguishing actions

| Action | Who needs it? | Control |
| --- | --- | --- |
| Create record | Service writing for right purpose | Field allowlist, tenant scope, validation |
| Read summary | Support with task | Projection and row/record authorization |
| Read restricted field | Reviewer with case/step-up when needed | Field-level policy, audit |
| Update/correct | Authorized owner/unit | Provenance, version, validation |
| Bulk query/export | Dedicated Data/Finance use case | Approval, volume limits, recipient/retention |
| Backup | Automation/DR identity | Storage/key scope, no general raw export |
| Restore | DR principal per incident case | Reapply current ACLs/labels/deletions |
| Delete/expire | Authoritative lifecycle controller | Hold check, lineage, verification |
| Change schema/policy | Reviewed admin/owner | Separation of duties, tests |
| Declassify | Specialized approved role | Actual content, output version, lineage |

### 12.2. Do not use a shared admin role for every operation

DBAs, key admins, and SREs can manage infrastructure without viewing raw identity documents. Apply **separation of duties** commensurate with risk; break-glass accounts, if needed, require **scope, justification, approval/monitoring, time bounds, and post-review**.

### 12.3. Policies must bind record and purpose

A service with SELECT on a schema must still return **only records the user is currently permitted to see**. If an app omits tenant predicates or allows direct queries via AI tools, storage encryption cannot prevent object-level authorization failures.

## 13. Ensuring accuracy, consistency, and provenance when storing

Minimal storage does not mean neglecting **accuracy, integrity, and editability**. Wrong data can cause harm when used for decisions or shared.

### 13.1. Design principles

- Validate **data types, lengths, domain constraints, and referential integrity** at appropriate layers.
- Record **source, effective time, observed time, and version** when business requires.
- Use **optimistic concurrency or locking** on updates to prevent lost updates.
- Define a **source of truth** when multiple systems hold matching content.
- Derived data carries **source references and transform versions**, kept separate from raw records.
- Correcting a source record triggers mechanisms to **propagate corrections to indexes, caches, and downstream**.
- Audits record **who changed, change type, reason, and version**, without necessarily keeping full before/after PII.
- When wrong labels/categories are detected, block/assess improper use and handle copies.

### 13.2. Immutable audits and correction/deletion rights

Do not solve "needing evidence" by keeping **entire immutable raw payloads** if that exceeds purpose. Keep **minimal business events, safe refs, hash/integrity evidence, or bounded versioned snapshots**. Where correction/deletion obligations apply, analyze how to fulfill them while retaining minimal valid evidence rather than deciding solely from append-only behavior.

### 13.3. Time semantics

**created_at** is not always the retention anchor. A record may calculate duration from **contract termination, ticket closure, delivery completion, obligation end, or records management decisions**. Storage schemas must support **authoritative events/anchors** rather than an arbitrary expire_at column.

## 14. Transactional writes, outbox, and event-borne data

In microservice architectures, writing the primary DB and emitting events can happen asynchronously. If events contain full data, both the broker and every consumer become new storage sites.

### 14.1. Write and emit minimal events

For example, **ShipmentDelivered** only needs:
- Safely scoped shipment_ref;
- DELIVERED status and version;
- Event ID for idempotency;
- Business timestamp;
- Attributes strictly required by contract.

Do not broadcast **name, address, phone number, all items, and full customer profile** by default. Consumers needing dedicated data must be **authorized by task/purpose** at the source or receive approved projections.

### 14.2. Transactional outbox and temporary copies

Outbox coordinates **write state and emitted events**, yet is itself a **persistent copy**; it needs retention/cleanup and no surplus sensitive data. DLQs, retry logs, and CDC snapshots are also storage. Never push secrets into messages just because the broker encrypts disks.

### 14.3. Idempotency does not mean keeping forever

Idempotency keys may need storage to avoid duplicate processing; keys should be **opaque, have justified TTLs, and contain no PII**. Do not let idempotency tables become indefinite stores of raw request bodies.

## 15. File and object storage: uploads, versions, previews, metadata

Files such as ID photos or PDFs should flow through **authenticated intake, restricted staging, file/content inspection, and exact-version release**, rather than public access right upon upload.

~~~mermaid
flowchart TD
    UPLOAD[Client sends upload intent] --> SCOPE[Actor task tenant purpose authorization]
    SCOPE --> STAGE[(Encrypted restricted staging)]
    STAGE --> SCAN[File safety + content/classification inspection]
    SCAN --> DECISION{Approved content and purpose?}
    DECISION -->|No| DISPOSE[Reject / review / safe cleanup]
    DECISION -->|Yes| VERSION[Pin immutable approved object version]
    VERSION --> VAULT[(Approved object store/key domain)]
    VAULT --> PREVIEW[Minimum preview/OCR if justified]
    VAULT --> POLICY[Record ownership retention and access]
    PREVIEW --> POLICY
    POLICY --> CLEANUP[Lifecycle and deletion propagation]
~~~

### 15.1. Metadata can also be sensitive

Filenames, object paths, EXIF/GPS, hidden PDF layers, DOCX comments, hidden XLSX sheets, and video transcripts can carry PII outside visible content. **Server-side encryption of object bodies** does not replace metadata restrictions and hidden-content scanning.

### 15.2. Default bucket encryption does not mean every version complies

Default encryption settings may apply per platform semantics to **new objects**, without proving older versions/snapshots are encrypted under the same key domain. Check **actual object/version evidence**, bucket permissions, KMS key grants, and replica regions.

### 15.3. Presigned URLs and direct uploads

Presigned upload/download URLs are temporary rights tied to operation/object/time, yet **URL expiration does not delete the object**. For direct-to-object uploads, grant URLs only to **quarantine**, scan exact bytes/versions, and then promote; prevent TOCTOU overwrites post-scan. Audits must not log full signed URLs/tokens.

### 15.4. Derived file data

OCR/thumbnails/previews can hold sensitivity equal to or higher than originals because they are searchable. Maintain **classification, permissions, key/region, retention, lineage, and deletion** for each copy, never treating "temp files" as exempt from governance.

## 16. Caches, search, RAG, and performance-driven derivatives

Data may be copied to lower latency, support search, or power AI. This is a **new storage decision**, not a governance-exempt side effect.

| Storage | Valid need | Controls required |
| --- | --- | --- |
| In-memory cache | Speed up scoped repeat requests | Bounded TTL, tenant scope, avoid raw copies if unneeded |
| Redis/persistent cache | Reduce DB reads | At-rest/in-transit, cache keys, snapshots, revocation |
| CDN/browser cache | Distribute approved static content | Never cache RESTRICTED for public or shared users |
| Search index | Keyword search | Index only needed fields; ACLs and classification |
| Vector store | Semantic search/RAG | Chunk text/metadata, encryption, pre-retrieval ACLs |
| BI query cache | Store analytical outputs | Group size, recipients, retention, and exports |
| Feature store | Serve ML inference | Source lineage, purpose, expiration, reuse |
| AI conversation memory | Keep context for valid tasks | Consent/purpose, recipients, providers, deletion |

### 16.1. Plaintext cache is real data

When a service decrypts an object and caches the full customer profile, the cache may have **broader access than the DB**. TTL and cache keys must consider **tenant, principal scope, purpose, and asset/version** if shared; prevent one user from receiving another's cached response.

### 16.2. Source deletion does not auto-delete vector indexes

Deleting the source row can leave behind **chunks, embeddings, prompts, outputs, feedback, or vector metadata**. Implement deletion propagation and re-query tests. Embeddings are not anonymous by default; they can link back to customers or infer attributes.

### 16.3. Keep derived forms only when permitted

A summary stripped of PII fields can work well for BI, yet evaluate **small-group inference, join attacks, metadata leakage, and separate retention**. "Derived" does not allow automatic label downgrades.

## 17. Logs, tracing, audits, and error storage

Logs are a **data store**. An application can store minimally in its database while creating surplus copies in **request logs, exception traces, APM spans, query logs, session replays, and debug bundles**.

| Observability purpose | Keep | Do not keep by default |
| --- | --- | --- |
| API request tracing | Route pattern, safe correlation ID, latency, status | Request/response bodies full of PII |
| Business audit | Actor-safe-ref, action, asset-safe-ref, reason, version | Full before/after entity |
| Error diagnosis | Error class, code, scrubbed stack, service version | Passwords, tokens, raw documents |
| Database performance | Query plans/appropriate aggregates | Query values containing PII/secrets |
| AI observability | Token counts, latency, safe tool/error refs | Raw prompts, model outputs, secret contexts |
| Data lifecycle execution | Asset ref, policy ID, action, result | Raw rows/files inside deletion logs |
| KMS audit | Operation, key safe ref, principal, outcome | Plaintext DEK, raw PII encryption context |
| Support incidents | Case reference and evidence in isolated store if needed | Sensitive attachments in group chat |

### 17.1. Log minimization at source

Restrict raw logging **before** middleware serializes requests. Masking only after logs are captured can leave plaintext in queues/agents. Use **attribute allowlists**, sensitive header suppression, exception sanitization, and synthetic negative tests.

### 17.2. Log retention differs from source retention

Operational logs have their own purpose, duration, and permissions. Do not auto-sync everything to source records unnecessarily, yet never use "security audit" to keep raw PII past expiry.

### 17.3. Audit evidence must be trustworthy without over-detail

An event can prove **record X was edited by role Y under policy Z** without recording old/new phone numbers. When payload evidence is mandated, use a **secure evidence store** with separate owner, scope, and disposition.

## 18. Dev, staging, test, and analytics: do not use production data by default

A common mistake is pulling production database dumps to developer laptops or staging for debugging, creating **new storage lacking equivalent IAM, encryption, retention, or DLP**.

### 18.1. Test data preference order

1. **Synthetic fixtures** simulating schemas/edge cases without real data.
2. **Generated pseudonymous test data** with anti-linkage controls if realistic use cases are required.
3. **Approved de-identified or redacted datasets** verified with re-identification limits.
4. **Production data exception** only when genuinely necessary, with purpose, authority, equivalent environment, access limits, retention, masking, and deletion plan.

"Hashed email" does not make data anonymous; emails have low entropy and can be guessed. An "anonymized" dataset needs contextual re-identification assessment.

### 18.2. CI artifacts and debug copies

Test logs, crash dumps, screenshots, report screenshots, coverage artifacts, notebooks, and container layers can hold PII. Never embed raw production credentials in test YAML, environment snapshots, or object fixtures. Tests need **unusable synthetic values**, never production keys/access.

### 18.3. Analytics minimization

Warehouses may only need **aggregates, derived statuses, safe groupings, or bounded events**. Do not nightly copy the entire primary DB when purpose does not require it. If analytical copies are needed, apply **purpose registration, row/column access, export policies, query result caches, lineage, and deletion/correction reconciliation**.

## 19. Backup and disaster recovery: recoverable without resurrecting wrong permissions

**Backups are copies for recovery purposes**, not an indefinite storage dump. Backup policies must simultaneously satisfy **incident recoverability** and **limits on content, permissions, and lifetime**.

| Component | Decision needed |
| --- | --- |
| Backup scope | Which asset classes truly require recovery? |
| Frequency/RPO | Max acceptable data loss per business need, not arbitrary |
| Restore time/RTO | Approved recovery objective |
| Storage/region | Storage location, residency, and providers/processors |
| Encryption | Backup keys/domains, managed identities, and key versions |
| Access | Who may create, read, restore, delete backups? |
| Retention | How long are backups kept per business/records needs? |
| Immutability | Balance anti-ransomware, legal holds, and disposition |
| Recovery drills | Restore tests verifying integrity/authorization |
| Deletion ledger | How newer deletes/edits/labels reapply after restore |
| Derived copies | Are caches/indexes/AI outputs backed up separately? |
| Evidence | Last restore verification, exceptions, and dependencies |

### 19.1. RPO and RTO are not retention

**RPO** is the recovery point objective; **RTO** is the recovery time objective. **Retention** is how long data/backups remain needed. A system needing short RPO may back up frequently without keeping every snapshot forever.

### 19.2. Restores must respect current state

Yesterday's snapshot may contain **records deleted under valid requests, stale classifications, or revoked ACLs**. Before opening access after restore, run **replay/reconciliation of deletion ledgers, access policies, current labels/consent or purpose restrictions, data corrections, and holds** within appropriate scope. Otherwise, backups inadvertently resurrect revoked or mis-shared data.

### 19.3. Key dependencies

If backup ciphertext needs old KEKs/versions to decrypt, destroying keys before recovery needs end can **lose valid data**. Conversely, keeping old keys indefinitely widens decryptability. Inventory and review **ciphertext → wrapped DEK → KEK/version → backup chain** prior to key retirement.

### 19.4. Immutable backups and deletion requests

Some immutable or offsite copies have restrictions on immediate per-record deletion. Organizations need **architecture, expiration schedules, restricted access, and restore safeguards** compatible with actual obligations; do not say "completely deleted" while scheduled backup copies persist. Distinguish **stopping use, restricting access, scheduled deletion, and verified disposition**.

## 20. Retention: tying duration to record class, purpose, and events

Every record/copy needs a **retention rule**, not merely a TTL column inferred from a label. Rules typically include:

1. **Record class**: e.g., ticket, shipment contact, evidence file, audit metadata.
2. **Purpose**: reason still retained and permitted use cases.
3. **Anchor/event**: start point, e.g., ticket closed or delivery completed.
4. **Duration or review condition**: per approved policy; never invent legal day counts.
5. **Legal/regulatory/contract basis** if applicable and verified.
6. **Hold override**: scope and authority suspending disposition.
7. **Action at expiry**: delete, aggregate, verified de-identify, archive, or review.
8. **Copies/derivatives**: applies to source, caches, search, exports, backups/partners per feasibility and obligations.
9. **Owner and verification**: who confirms conditions and verifies results.

### 20.1. TTL differs from business end of purpose

A 10-minute cache TTL reduces persistence yet does not resolve source records. An object retention policy running after a milestone can still leave **noncurrent versions, backups, and replicated copies**. TTL is an **enforcement mechanism**, not proof all copies vanished.

### 20.2. Do not store "just in case needed later"

"Might be needed in the future" is not a concrete enough purpose to replicate raw PII. To open a new use case, assess **purpose, processing basis, data minimization, categories, recipients, and retention** before reuse.

### 20.3. Versioned retention

When policies change, decide which rule applies to existing stored records, whether migration is needed, and whether notice/approval is required. Record **policy_id/version/effective_at and decision evidence** instead of changing a global config and assuming historical data is handled.

## 21. Legal holds, incident evidence, and scoped preservation

A **legal hold** or valid preservation duty can pause deletion for a specific dataset, yet does not turn every copy/metadata into permanent data.

| Hold element | Question |
| --- | --- |
| Holder/authority | Who decides and who reviews? |
| Scope | Which asset IDs, tenants, fields, versions, time windows? |
| Reason | Which case/obligation, which safe reference? |
| Start/end/review | When does it start, when is it reviewed or released? |
| Storage compartment | Is a separate secure evidence store needed? |
| Access | Who may read, is separation of duties needed? |
| Integrity | How to prove data was not tampered with? |
| Copies | Which copies must be preserved and which are unneeded? |
| Key lifetime | Must keys be preserved to decrypt valid evidence? |
| Release | When hold ends, how is delayed disposition executed? |

### 21.1. Holds do not grant new usage rights

A file preserved for investigation is not automatically usable in analytics or AI. **Purpose limitation, access controls, location, and confidentiality** still apply during preservation.

### 21.2. Avoid holding the entire dataset for one record

If a system can only freeze whole backups/databases, document the **architecture and risk/compensating controls**, evaluating isolating evidence, reducing copies, or building per-asset holds in the future. Do not declare retention infinite for all records due to one case.

### 21.3. Log hold state and verify

**Hold applied, reviewed, released** events need safe audit metadata, owners, and effective times. A scanner must not delete an asset under a valid hold merely because TTL expired; nor ignore copies outside hold scope.

## 22. Data accuracy, correction, and propagation across storage

A stored record can be wrong, stale, or updated from multiple sources. The data protection lifecycle handles not only security but also **accuracy and editability**.

### 22.1. Source of truth and versioning

Choose one authoritative store per attribute; use **effective versions, updated_at/valid_from** per use case, and concurrency checks. Cache/index consumers must know when data is stale. Never let a data lake auto-overwrite primary records with AI-inferred info lacking validation and authority.

### 22.2. Corrections in asynchronous systems

When a phone number is corrected at the source:
- Primary record gets a **new version** and reason/authority.
- Services not needing raw contacts can keep **references** instead of updating copies.
- Caches/indexes invalidate or update from versioned events.
- Sent exports assess **recipient correction obligations** within practical scope.
- Old backups rely on **restore reconciliation**, rather than mutating immutable snapshots immediately.
- Audits need not log full old/new values without a mandatory purpose.

### 22.3. Do not equate cryptographic integrity with accuracy

An AEAD tag or checksum confirms bytes were not altered outside expected conditions; it **does not prove an address, birth date, or payment status is true**. Data validation, provenance, and independent correction procedures remain essential.

## 23. Delete, dispose, and lineage-based deletion

When a purpose ends, retention deadlines arrive, and no holds/exceptions apply, handle **source and scoped derivatives/copies** per policy. Never mistake one DELETE statement on the primary DB for the entire lifecycle.

### 23.1. Distinct meanings per state

| State | Meaning |
| --- | --- |
| **ACTIVE** | Valid purpose and processing rights |
| **RESTRICTED/QUARANTINED** | Usage restricted pending review/policy |
| **RETENTION_DUE** | Reached disposition evaluation point |
| **HOLD_ACTIVE** | Excluded from disposition within hold scope |
| **DELETION_REQUESTED** | Deletion request or trigger received |
| **DELETION_PENDING** | Processing source/downstream |
| **SOURCE_DISPOSED** | Source handled; other copies may persist |
| **DOWNSTREAM_PENDING** | Cache/index/recipient/backup unverified |
| **DISPOSED_VERIFIED** | Verification completed within defined scope |
| **RESIDUAL_COPY_DECLARED** | Residual copies remain per recorded obligation/limit |

**Do not report DISPOSED_VERIFIED immediately on sending a delete event**, receiving HTTP 202, or logging "scheduled". State must rest on readbacks/evidence from scoped systems.

### 23.2. Conditional deletion diagram

~~~mermaid
flowchart TD
    TRIGGER[Retention deadline or valid erasure trigger] --> HOLD{Active scoped hold/obligation?}
    HOLD -->|Yes| REVIEW[Preserve only scoped data, schedule review]
    HOLD -->|No| AUTH[Authorize disposition action]
    AUTH --> FREEZE[Stop new reads/exports and writes as required]
    FREEZE --> PRIMARY[Dispose source data or verified transform]
    PRIMARY --> EVENT[Publish minimal idempotent deletion event]
    EVENT --> CACHE[Cache/index/vector/derived copies]
    EVENT --> EXPORT[Exports/partners/processors]
    EVENT --> BACKUP[Backup/DR lifecycle and restore safeguards]
    CACHE --> RECON[Reconcile evidence and exceptions]
    EXPORT --> RECON
    BACKUP --> RECON
    RECON --> DONE{All required actions verified?}
    DONE -->|Yes| COMPLETE[DISPOSED_VERIFIED with scope]
    DONE -->|No| PENDING[DOWNSTREAM_PENDING/RESIDUAL_COPY_DECLARED]
    PENDING --> RECON
~~~

### 23.3. Deletion events must also be minimized

A **RecordDeletionRequested** event may only need **safe asset reference, scope, version, event ID, and policy reason code**. Never embed all the data being deleted inside the message "so consumers know what to delete". Consumers must **authorize and look up lineage** per permissions.

### 23.4. Replay and resurrected data

A Kafka replay, CDC rebuild, restored snapshot, or batch rerun from an old file can **recreate deleted records**. Maintain deletion tombstones/ledgers or equivalent guards with appropriate retention and semantics, plus **post-delete backfill** tests. A tombstone in one stream does not prove every physical copy vanished.

## 24. Cryptographic erasure: useful with conditions

**Crypto-erasure/crypto-shredding** renders ciphertext undecryptable by destroying access to **essential key material** under verified conditions. It does not automatically replace physical deletion, retention obligations, or handling already-copied plaintext.

### 24.1. Conditions to evaluate

- Does the key/DEK have **narrow enough granularity** for the data targeted for disposition?
- Are there **wrapped DEK copies, key backups, imported key material, or old versions**?
- Are there raw/plaintext copies in **caches, logs, recipient devices, AI, partners, screenshots, or exports**?
- How does the provider define key destruction: disable, scheduled deletion, or actual destroy?
- Does other data still require recovery from that key?
- Are any records under valid hold?
- Are there audits/approvals, recovery plans, and scope-processed evidence?

### 24.2. Counterexample

One shared DEK protects 100,000 records. Destroying the DEK to delete one record destroys all records that must be retained, while the target record's CSV still sits at a partner. This is **not valid deletion**. Per-record crypto-erasure requires designing key scope and tracking all copies from the start, not flipping a cryptoShredded=true flag.

### 24.3. Honest progress reporting

You may report "Source and index deleted; backup snapshot X remains on protected schedule with deletion ledger applied on restore; vendor Y awaiting deletion confirmation." Never claim **every byte vanished** without evidence.

## 25. Data residency, processors, and external storage

"Store data" must identify **where data is actually stored and processed**, not just the primary DB region. CDNs, backups, analytics, AI providers, email services, and vendors can all create copies in other regions.

### 25.1. Data placement policy

For each asset/copy, record:
- **Regions and data center classes** in scope.
- **Cloud accounts/projects/tenants** and accountable owners.
- **Processors/subprocessors** or entities holding copies.
- **Approved purposes and categories** permitted at that destination.
- **Transport/security controls**, key custody, and permissions.
- **Transfer/retention/deletion/correction mechanisms** per applicable contracts/laws.
- **Logs, backups, DR, and metadata locations** if distinct from primary.
- **Evidence sources/freshness and exceptions**.

### 25.2. Do not infer legal obligations from label names

A RESTRICTED copy is not automatically bound to a specific country unless a verified obligation applies. Conversely, an INTERNAL copy may carry location constraints via contracts or specific rules. Privacy/Legal/Compliance establish contextual conditions; data owners and Security co-enforce.

### 25.3. Shared responsibility

A provider may encrypt storage per platform configuration, yet **the customer still decides which fields to send, IAM, retention, recipients, keys/grants, and data exports**. A provider's general attestation does not prove all organizational assets/tenants/configurations meet policy.

## 26. Storage policy-as-code by label, purpose, and lifecycle

The example below is **illustrative YAML for an internal registry**, not direct syntax for any KMS/database/cloud. Approved/reviewed names represent **hypothetical references**, requiring real decisions before deployment.

~~~yaml
policy_id: classification-lifecycle-store-policy-v3
version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data lifecycle
topic: Store data

governance:
  data_owner_registry: trusted-data-owner-catalog
  classification_registry: verified-effective-labels
  category_registry: approved-data-category-map
  purpose_registry: approved-processing-purposes
  retention_registry: reviewed-record-class-retention
  tenant_registry: trusted-tenant-identity
  legal_hold_registry: authorized-hold-register

defaults:
  no_verified_label: QUARANTINE_AND_REVIEW
  no_approved_purpose: DENY_PERSISTENCE
  no_storage_domain: DENY_PERSISTENCE
  client_claimed_label: IGNORE
  client_claimed_tenant: VERIFY_AGAINST_IDENTITY
  unknown_retention: REVIEW_BEFORE_LONG_TERM_STORE
  policy_service_unavailable: NO_UNAPPROVED_RAW_COPY

record_classes:
  - id: shipment.status
    categories:
      - business_reference
    labels:
      - INTERNAL
      - CONFIDENTIAL
    purpose: delivery_tracking
    storage_domain: approved-shipment-database
    allowed_fields:
      - tenant_ref
      - shipment_ref
      - status
      - status_version
      - event_time
    deny_fields:
      - raw_identity_document
      - payment_secret
      - marketing_profile
    access_policy_ref: shipment-record-action-policy
    retention_rule_ref: shipment-status-record-rule
    derived_copy_rules:
      event: MINIMAL_STATUS_EVENT
      cache: BOUNDED_APPROVED
      search: SAFE_FIELDS_ONLY

  - id: shipment.delivery_contact
    categories:
      - personal_contact
      - delivery_address
    labels:
      - CONFIDENTIAL
      - RESTRICTED
    purpose: active_delivery
    storage_domain: protected-delivery-contact
    allowed_fields_ref: delivery-contact-minimum-fields
    access_policy_ref: assigned-delivery-workload-access
    key_domain_ref: approved-delivery-contact-key-domain
    retention_rule_ref: active-delivery-contact-rule
    prohibit:
      - general_analytics_raw_copy
      - raw_log_payload
      - unapproved_ai_input
      - shared_public_cache

  - id: support.identity_evidence
    categories:
      - identity_document
    labels:
      - RESTRICTED
    purpose: approved_evidence_review
    storage_domain: restricted-evidence-objects
    key_domain_ref: approved-restricted-evidence-key-domain
    access_policy_ref: case_scoped_reviewer_authorization
    retention_rule_ref: evidence-class-retention
    derived_copy_rules:
      ocr: RESTRICTED_WITH_EXPIRY
      preview: SCOPED_CONTROLLED_VIEW
      vector_index: DENY_UNLESS_SEPARATELY_APPROVED
    require:
      - exact_object_version
      - authenticated_upload_intent
      - pre_release_content_review
      - no_public_signed_link

  - id: service.authentication_secret
    categories:
      - authentication_secret
    labels:
      - RESTRICTED
    purpose: workload_authentication
    storage_domain: approved-secret-manager
    prohibit:
      - normal_business_database
      - event_payload
      - browser_response_by_default
      - raw_debug_log

copies:
  registered_copy_required: true
  source_lineage_required: true
  owner_and_purpose_required: true
  backup:
    rule_ref: approved-backup-dr-policy
    require_key_version_dependency_inventory: true
    restore_requires_current_policy_reconciliation: true
  cache:
    require_bounded_ttl: true
    disallow_cross_tenant_raw_reuse: true
  log:
    attribute_allowlist_ref: metadata-only-observability
  ai:
    require_separate_approved_purpose_and_recipient: true
    apply_source_deletion_lineage: true

encryption:
  profile_ref: organization-approved-cryptographic-profile
  require_at_rest_for_nonpublic: true
  require_protected_transit: true
  source_label_to_key_mapping_ref: reviewed-key-domain-policy
  prohibit_dek_plaintext_in_logs: true

lifecycle:
  data_anchor_source: approved_business_event
  retention_set_per_record_class: true
  legal_hold_scoped_override: true
  expiration_outcomes:
    - DISPOSE
    - APPROVED_AGGREGATE
    - ARCHIVE_IF_JUSTIFIED
    - REVIEW_REQUIRED
  deletion:
    require_idempotent_event: true
    downstream_reconciliation: true
    no_claim_of_all_copies_deleted_without_evidence: true

evidence:
  allowed:
    - safe_asset_ref
    - record_class
    - effective_label_version
    - purpose_ref
    - retention_policy_version
    - storage_domain_safe_ref
    - lifecycle_state
    - operation_and_outcome
  prohibited:
    - raw_personal_identifier
    - plaintext_credential
    - plaintext_dek
    - full_sensitive_document
    - unredacted_ai_prompt

review_triggers:
  - new_field_or_data_category
  - new_recipient_or_storage_region
  - classification_or_purpose_change
  - added_cache_index_ai_or_export_path
  - changed_backup_key_or_retention_policy
  - legal_hold_or_erasure_request
  - security_incident_or_restore_event
~~~

### 26.1. Do not confuse policy with enforcement

YAML is **policy intent**. Databases, object stores, application PEPs, KMS, retention schedulers, storage IAM, and deletion workers must **enforce/verify**. Having require_at_rest=true does not prove old objects/versions are encrypted or KMS grants are narrow. Adapters and runtime tests are needed.

### 26.2. Preventing conflicting rules

If a general rule for CONFIDENTIAL permits BI copies while category identity_document forbids BI, the policy must define **precedence/deny overrides and authority**. Never pick the most convenient rule to push data into storage. An exception exists only with approved **scope, approver, purpose, expiry, and evidence**.

## 27. SQL example: minimal storage schema and retention metadata

The following SQL is **illustrative**, PostgreSQL-like; not a migration for direct production use. Review constraints, partitioning, RLS, IAM, transactions, and retention semantics for the real application.

~~~sql
-- Record keeps only attributes per delivery tracking purpose.
CREATE TABLE shipment_status (
    tenant_ref        TEXT NOT NULL,
    shipment_ref      TEXT NOT NULL,
    status            TEXT NOT NULL,
    status_version    BIGINT NOT NULL CHECK (status_version > 0),
    event_time        TIMESTAMPTZ NOT NULL,
    effective_label   TEXT NOT NULL,
    label_version     TEXT NOT NULL,
    purpose_ref       TEXT NOT NULL,
    retention_ref     TEXT NOT NULL,
    retention_anchor  TIMESTAMPTZ,
    row_version       BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_ref, shipment_ref)
);

-- Contact data has separate purpose and rights, not bundled in full profile.
CREATE TABLE delivery_contact_ref (
    tenant_ref        TEXT NOT NULL,
    shipment_ref      TEXT NOT NULL,
    contact_safe_ref  TEXT NOT NULL,
    purpose_ref       TEXT NOT NULL,
    access_policy_ref TEXT NOT NULL,
    retention_ref     TEXT NOT NULL,
    effective_label   TEXT NOT NULL,
    label_version     TEXT NOT NULL,
    PRIMARY KEY (tenant_ref, shipment_ref)
);

-- Ledger keeps only safe refs and states, without embedding raw payloads.
CREATE TABLE lifecycle_action (
    action_ref        TEXT PRIMARY KEY,
    tenant_ref        TEXT NOT NULL,
    asset_safe_ref    TEXT NOT NULL,
    record_class      TEXT NOT NULL,
    action_type       TEXT NOT NULL,
    policy_version    TEXT NOT NULL,
    requested_at      TIMESTAMPTZ NOT NULL,
    outcome           TEXT NOT NULL,
    downstream_state  TEXT NOT NULL
);

-- Application queries must always enforce tenant, record, and purpose authorization.
-- RLS (if used) must be configured/verified separately per session.
SELECT shipment_ref, status, status_version
FROM shipment_status
WHERE tenant_ref = :authorized_tenant_ref
  AND shipment_ref = :authorized_shipment_ref;
~~~

### 27.1. Why is raw_contact absent from shipment_status?

The status tracking service **does not need to store raw contacts**; contacting can run through a contact service with record/task authorization. Designs may need a minimal snapshot in certain cases, yet must specify separate purpose and retention.

### 27.2. SQL injection and tenant spoofing

Placeholders in examples represent **bind variables**, never raw string concatenation. tenant_ref must come from **trusted identity/relationship**, never query parameters. Sample queries do not self-prove authorization; PEPs and positive/negative tests are needed.

### 27.3. Retention cannot rely on one column alone

Columns retention_ref/anchor support metadata, yet operations must **resolve rules, check holds, schedule disposition, propagate to copies, and verify outcomes**. Deleting rows without handling indexes/exports/backups leaves the job incomplete.

## 28. Pseudocode: storing and processing data per policy

The Python-like snippet below illustrates **pre-persistence policy checks**, without calling real cloud SDKs. APIs are abstract and insufficient for production without transactions, concurrency, authentication, secret handling, and error controls.

~~~python
def decide_storage(actor, incoming, task_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.workflow.current_authorized_task(identity, task_ref)
    if task is None:
        return {"decision": "DENY", "reason": "task_scope"}

    record_class = services.schema.resolve_approved_record_class(
        task, incoming.declared_type
    )
    if record_class is None:
        return {"decision": "REVIEW", "reason": "record_class_unknown"}

    purpose = services.purposes.approved_for_task(
        task, record_class, action="store"
    )
    if purpose is None:
        return {"decision": "DENY", "reason": "purpose_missing"}

    label = services.classification.verified_effective_label(
        record_class=record_class,
        source_ref=incoming.trusted_source_ref,
        content_category_signals=incoming.safe_signals,
    )
    if label is None:
        return {"decision": "QUARANTINE", "reason": "label_unverified"}

    asset = services.catalog.resolve_asset_and_tenant(
        identity, task, record_class, incoming
    )
    if not services.authorization.can_store(
        identity, asset, purpose, label
    ):
        return {"decision": "DENY", "reason": "not_authorized"}

    policy = services.storage_policy.active_for(
        record_class, label, asset.category_tags, purpose, asset.tenant
    )
    if policy is None:
        return {"decision": "REVIEW", "reason": "storage_policy_missing"}

    # Field allowlist creates minimal data from verified source.
    projected = services.schema.project_and_validate(
        incoming, allowed_fields=policy.allowed_fields,
        prohibited_fields=policy.prohibited_fields,
    )
    if projected.invalid or projected.contains_disallowed_fields:
        return {"decision": "DENY", "reason": "schema_or_field_policy"}

    anchor = services.retention.authoritative_anchor(
        asset=asset, record_class=record_class, policy=policy
    )
    if policy.requires_anchor and anchor is None:
        return {"decision": "REVIEW", "reason": "retention_anchor"}

    return {
        "decision": "ALLOW",
        "asset": asset,
        "payload": projected.minimal_payload,
        "label": label,
        "purpose": purpose,
        "retention_policy": policy.retention_rule_ref,
        "retention_anchor": anchor,
        "storage_domain": policy.approved_storage_domain,
        "key_domain": policy.approved_key_domain,
        "policy_version": policy.version,
    }


def store_record(actor, incoming, task_ref, services):
    grant = decide_storage(actor, incoming, task_ref, services)
    if grant["decision"] != "ALLOW":
        services.audit.metadata_only("store_denied", grant)
        return {"status": grant["decision"], "reason": grant["reason"]}

    # Transactional write, concurrency control, and outbox per real platform.
    with services.database.transaction() as tx:
        services.storage.persist_minimal_versioned(
            tx=tx,
            domain=grant["storage_domain"],
            key_domain=grant["key_domain"],
            asset=grant["asset"],
            payload=grant["payload"],
            label_version=grant["label"].version,
            purpose_ref=grant["purpose"].safe_ref,
            retention_rule=grant["retention_policy"],
            anchor=grant["retention_anchor"],
            policy_version=grant["policy_version"],
        )
        services.events.outbox_minimal_ref(
            tx=tx,
            asset_ref=grant["asset"].safe_ref,
            event_type="StorageCommitted",
        )

    services.catalog.register_storage_lineage_metadata_only(grant)
    services.audit.metadata_only("store_committed", grant)
    return {"status": "STORED", "asset_ref": grant["asset"].safe_ref}
~~~

### 28.1. What is missing from the pseudocode?

- Does not fully model the **atomic relationship** between catalog and DB across two services.
- Does not cover full **schema evolution, retries/idempotency, optimistic locking, lost updates, and deletion races**.
- Does not show physical payload encryption, nonce/tag, KMS encryption context, and plaintext buffers.
- Audits/metadata need safe refs; never serialize the entire grant because payload may still sit inside it.
- Event publishers must avoid turning outbox into a **raw payload** store.
- For large/streaming files, use quarantine/upload finalization instead of holding one payload in memory.
- If the policy store fails, fail safely; **never fall back to writing raw data to local disk or logs**.
- Handle the case where write succeeds but **catalog registration** fails: reconcile and block access lacking metadata.

### 28.2. Pseudocode for authorized reading

~~~python
def read_stored_projection(actor, asset_ref, task_ref, fields, services):
    identity = services.identity.require_authenticated(actor)
    asset = services.catalog.resolve_current(asset_ref)
    task = services.workflow.current_authorized_task(identity, task_ref)
    label = services.classification.current_effective_label(asset)

    if not services.authorization.can_read(
        identity, task, asset, label
    ):
        raise PermissionError("Access denied")

    allowed = services.authorization.allowed_fields_for_purpose(
        identity, task, asset, label
    )
    selected = set(fields).intersection(allowed)
    if not selected:
        raise PermissionError("No allowed fields")

    data = services.storage.read_exact_version_projection(
        asset, selected, tenant_scope=identity.tenant_ref
    )
    if not services.authorization.revalidate_before_delivery(
        identity, task, asset, label
    ):
        raise PermissionError("Authorization changed")

    services.audit.metadata_only("read_projection", asset.safe_ref)
    return data
~~~

Applications should not expose one **readFullProfile()** for every screen simply because data was stored validly. **Storing rights and reading/sharing rights are independent actions.**

## 29. Threat model: common Store data failures

| Risk | Scenario | Control |
| --- | --- | --- |
| **Overcollection** | Service accepts full CustomerEntity when only status needed | Field/purpose allowlists |
| **Shadow storage** | Developer dumps production onto laptop | Inventory, synthetic tests, endpoint controls |
| **Mixed tenancy** | Cache/index returns another tenant's row | Tenant scoping, RLS/PEP, and negative tests |
| **Excessive grants** | BI principal decrypts all restricted documents | Key domains, workload isolation, IAM reviews |
| **Unencrypted copy** | Primary DB encrypted yet CSV exports plaintext | Copy/flow coverage and secure exports |
| **Log leakage** | Debugging stores full requests, tokens, and files | Source-side log minimization |
| **Incorrect retention** | Same TTL for all labels and record classes | Purpose/anchor-based rules |
| **Soft-delete illusion** | deleted_at set yet API/export still reads | State enforcement, physical disposition plan |
| **Restore resurrection** | Old snapshot revives deleted records | Deletion ledger & current policy reconciliation |
| **Unknown copy** | OCR/vector/index lacks owner | Lineage registration, discovery |
| **Stale data** | Search index retains outdated address | Versioned correction propagation |
| **Dangling references** | Object deleted yet rows/meta point to old copy | Referential cleanup and audits |
| **Crypto-shred error** | Shared DEK destroyed while valid records remain | Key dependencies, scope & hold reviews |
| **Wrong region** | DR replica in unapproved location | Placement policies and discovery |
| **Unauthorized repurposing** | Customer contacts used for unapproved training | Purpose review, separate derived data controls |
| **SaaS secondary storage** | AI provider keeps prompts/responses unexpectedly | Recipient contract/config/retention reviews |
| **Backfill after delete** | ETL replay re-persists PII | Deletion guards and idempotency |
| **Retention scheduler outage** | Expired objects pile up unnoticed | Monitoring, backlog, and reruns |
| **Audit becoming data lake** | Audits store raw before/after | Metadata-only evidence |
| **Data corruption** | Updates lose versions or wrong source | Constraints, versioning, provenance |
| **Backup not recoverable** | Key destroyed or restore identity lacks rights | DR drills and key lifecycle |
| **Public object path** | RESTRICTED file gets uncontrolled URL | Object IAM, no-public defaults, proxy |
| **Staging forever** | Quarantine lacks TTL/owner | Session/cleanup policies |
| **Unsanctioned analytics copy** | Warehouse pulls entire source daily | Approved dataset projections, lineage |

### 29.1. Risks to prioritize

Do not apply uniform severity across a checklist. A **public raw RESTRICTED evidence bucket**, a backup missing its key rendering required data unrecoverable, or a cross-tenant flaw usually takes high priority per threat model; a low-sensitivity INTERNAL field may have a different remediation plan. Accountable owners decide risk acceptance per policy and applicable obligations.

## 30. End-to-end test suite for minimal storage and lifecycle

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Out-of-purpose field | Send marketing_profile to ShipmentService | DENY or drop per contract; no raw saved |
| Client spoofs tenant | Request writes to another tenant | Blocked by trusted identity/relationship |
| Client spoofs label PUBLIC | Source has verified RESTRICTED | Effective label and protection policy applied |
| Unverified label | Asset has unknown category | REVIEW/QUARANTINE, not stored routinely |
| Missing retention policy | New record class | Does not store indefinitely by default |
| Record class violates schema | Nested secret outside allowlist | Validation blocks persistence |
| Raw PII in logs on DENY | Request blocked before DB | Negative scan finds no raw body |
| DB write succeeds but outbox fails | Transaction commit/rollback | Consistency maintained within design |
| Duplicate event | Consumer receives same event twice | Idempotent, no redundant copies |
| Tenant A reads tenant B cache | Cache key collision | DENY/isolation |
| Redis snapshot retains raw past TTL | Persistent cache enabled | Lifecycle policy recognizes copy |
| Search index holds old contact | Source correction | Update/purge by version |
| RAG chunk outside ACL | Agent retrieves across tenants | Filtered before model |
| OCR contains PII in metadata | Original file RESTRICTED | Derived label, access, and retention accurate |
| Old object versions | Bucket just enabled encryption | Check actual versions, no auto-PASS |
| Expired signed URL | Object still exists | Cleanup policy evaluated separately |
| Wildcard access grant | BI service decrypts evidence | Key/IAM review FAIL |
| Key rotation | Old object still on old key | Dependency inventory reflects accurately |
| Key destruction under hold | Retention unexpired or hold active | Blocked/REVIEW |
| Wrong retention anchor | Using created_at instead of ticket closed | Policy test FAIL |
| TTL job disabled | Expired records unprocessed | Backlog alert |
| Soft delete yet GET returns row | deleted_at set | Query/PEP must block |
| Deletion event misses consumer | Search index undeleted | PENDING, retry/reconcile |
| Rebuild index from old snapshot | Source already disposed | Deletion ledger prevents resurrection |
| Backup restore before erasure | Snapshot contains deleted record | Apply current state before serving |
| Backup missing KEK | Restore drill | Fails; incident/change required |
| Finance exports wrong purpose | Role has DB SELECT | Application policy denies |
| Test staging uses prod dump | Unapproved copy | BLOCK, synthetic default |
| AI prompt saves raw profile | Provider/prompt observability | DLP/purpose/retention test FAIL |
| Legal hold out of scope | Holding one file freezes entire tenant | Scope review FAIL |
| Unknown location | SaaS replica lacks evidence | UNKNOWN/REVIEW, not claimed compliant |
| Data subject correction | Contact changes in source | Downstream propagation/reconciliation |
| Fake delete proof | Worker reports success yet copy readable | Not marked DISPOSED_VERIFIED |
| Encryption succeeds with wrong tenant key | Wrapped DEK context mismatch | Fail-safe, no plaintext returned |
| Scanner config inaccessible | Discovery permission denied | UNKNOWN, not treated as absent resources |

### 30.1. Positive tests ensure valid operations work

Systems must store and read **records matching purpose, fields, and tenant**, support valid concurrent updates, recover data still required to be kept, ensure eventual outbox delivery, and handle valid holds. Never design a **DENY-everything** rule to make security tests look green while breaking business operations.

### 30.2. Use synthetic fixtures

Tests should use **synthetic records and unusable fake accounts**. Integration tests needing special data require separate scope/approval and cleanup; never copy raw production data into assertion logs, CI artifacts, or snapshot tests.

## 31. Metrics: counting more bytes is not success

| Metric | How to measure | Caution |
| --- | --- | --- |
| **Purpose coverage** | Assets with approved purpose / required assets | Declared purpose does not prove proper use |
| **Field minimization coverage** | Record classes with enforced allowlists / required classes | UI hiding does not replace server projection |
| **Verified classification coverage** | Assets/copies with verified labels & categories | Unknown must not auto-count as safe |
| **Copy amplification** | Physical copies/derived stores per logical asset class | Distinguish valid copies from surplus |
| **Sensitive bytes footprint** | Raw bytes in high labels/categories per scope | Fewer bytes is not always low risk |
| **Storage encryption coverage** | Verified at-rest instances/versions in scope | Encryption does not replace authorization |
| **Least-privilege conformance** | Reviewed grants/roles passing policy | Narrow grants can still have record auth bugs |
| **Data location coverage** | Copies with defined storage/processors | Shadow copies may remain undiscovered |
| **Retention policy coverage** | Record classes with clear anchor/action/owner | Duration alone is insufficient |
| **Retention overdue backlog** | Assets past due un-disposed, by age/risk | Valid holds must be reported separately |
| **Deletion verification** | Assets with downstream verified / requested assets | Do not treat sent events as verified |
| **Derived data orphan rate** | Caches/indexes/exports lacking source lineage | Discovery may miss some |
| **Restore correctness** | DR drills restoring right keys, labels, ACLs, deletions | Backup pass does not mean permission pass |
| **Key version backlog** | Copies still relying on old keys off-plan | Do not destroy keys causing data loss |
| **Stale correction rate** | Copies missing corrected version past deadline | Eventual consistency needs SLOs |
| **Access anomalies** | Out-of-scope or abnormal reads/exports detected | Do not treat every spike as an attack |
| **Incident evidence privacy** | Logs/audits free of raw PII per policy | Undetected does not prove clean |
| **Authorized task completion** | Valid flows finishing within latency/availability targets | Zero stored data can break service |

### 31.1. Copy amplification example

One logical shipment has **1 primary row, 1 read replica, 1 cache entry, 1 search document, 1 event retention copy, 1 backup**. That is **6 physical presences by an illustrative count**, excluding images, exports, or logs. This does not mean deleting all replicas/backups, yet each copy must have **justification, owner, access, retention/deletion, and evidence**.

### 31.2. Retention backlog example

Suppose 1,000 assets reached disposition: 800 DISPOSED_VERIFIED, 100 under valid holds, 70 awaiting downstream, and 30 unprocessed. Do not report "90% deleted" by counting holds as disposed. Report clearly: **800 verified, 100 scoped holds, 70 pending, 30 overdue**; backlog severity and age can matter more than aggregate percentages.

### 31.3. Report metrics alongside scope and time

A dashboard claiming "100% encrypted" is meaningful only if scope covers **actual objects/versions, databases/replicas, backups, caches, indexes, logs, and partner copies within observability**, backed by current evidence. Never stretch claims to uninventoried systems.

## 32. Governance, change management, and ownership

| Role | Responsibility |
| --- | --- |
| **Business/Product owner** | Defines real business purpose, field value/necessity |
| **Data owner** | Decides data classes, recipients, storage/sharing rights |
| **Data steward** | Inventory, quality, provenance, lineage, classification |
| **Privacy/Legal/Records** | Retention/hold/erasure obligations and subject rights |
| **Security architect** | Threat models, labels, storage/key/access policies |
| **IAM/KMS owner** | Workload grants, key domains, rotation/recovery |
| **Application team** | Data contracts, authorization, and field projections |
| **DBA/Storage team** | Physical storage, indexing, backups, encryption |
| **Data engineering/BI** | Data lake/warehouse, approved datasets, exports |
| **AI/RAG team** | Chunks/indexes/prompts/memory and derived copies |
| **SRE/DR** | Restores, availability, monitoring, retention jobs |
| **Partner/Processor owner** | Contracts, locations, recipient scopes, deletion |
| **Incident response** | Preservation, investigation, and evidence handling |
| **Control assessor/auditor** | Verifies scope, evidence, deviations, and remediation |

### 32.1. Review triggers

Re-evaluate policies when **adding fields, data categories, storage tiers, caches/indexes, CDC consumers, event topics, vendors, AI providers, regions, key domains, retention rules, legal holds, backup architectures, or deletion workflows**. Inspect both schema/data contracts and actual runtime configuration.

### 32.2. Time-bounded exceptions

A legacy system may lack per-record deletion in snapshots or await migration. Exceptions need approved **asset scope, reason, severity, approver, owner, compensating controls, expiry/review date, and remediation plan**. They do not turn mis-stored data into compliant data, nor allow waiving mandatory obligations.

### 32.3. Policy state differs from rollout state

Distinguish **POLICY_APPROVED**, **SCHEMA_DEPLOYED**, **STORAGE_CONTROLS_APPLIED**, **DATA_MIGRATED**, **COPY_RECONCILED**, and **LIFECYCLE_VERIFIED**. Do not flip one storePolicyEnabled=true flag to claim all current and historical data is properly handled.

## 33. Case study: storing the full customer profile in every service

**Context:** an e-commerce platform has CustomerService, ShipmentService, Support, Billing, Fraud, Analytics, Search/RAG, broker, object storage, APM, and backups. Developers created a CustomerDTO containing name, email, phone number, address, ID photo, transaction history, and verification status, and **stored or published the entire DTO** into nearly every service for reuse convenience.

All primary databases have TDE enabled. Yet:
- **ShipmentService** keeps raw contacts after delivery completes even when only status is needed.
- **Analytics** copies full CustomerDTO into the warehouse, shared with test datasets.
- **Support** has OCR/text search of ID photos lacking equivalent source permissions.
- **Broker/DLQ** retains full payloads in retry and error streams.
- **APM** logs request/response bodies of profile-handling endpoints.
- **Cache** uses untenant-scoped keys and occasionally returns wrong records.
- **Export CSVs** sent to vendors contain more fields than contracted.
- **Backups** retain old key versions, never tested with restore drills.
- **Deletion API** only soft-deletes in CustomerService; indexes and AI summaries still retrieve the customer.
- **Staging** uses production dumps without clear owners or deletion dates.

### 33.1. Diagnostic table

| Group | Deviation from Store data | Solution |
| --- | --- | --- |
| Data contracts | Full CustomerDTO reused for all purposes | Specialized DTOs/projections; field allowlists |
| Shipment | Contact no longer needed post-delivery | References/limited retention, dispose on trigger |
| Analytics | Raw PII outside purpose | Aggregated datasets, aggregation thresholds, source minimization |
| Support OCR | Derived copies have weaker ACLs/keys | Classified derivatives, case-scoped access |
| Broker/DLQ | Overbroad message payloads | Minimal event refs, topic/consumer controls, bounded DLQ |
| Logs/APM | Raw payloads captured automatically | Metadata-only allowlists, scrub and handle residuals |
| Cache | Cross-tenant data leak | Tenant/subject scoping, TTL, no shared raw caches |
| Partner exports | Oversharing and external copies | Contract-scoped exports, recipient/retention tracking |
| Backup/DR | Unknown key/restore semantics | Key dependency inventory and restore drills |
| Soft-delete | No downstream deletion | Ledgers, idempotent purges, and reconciliation |
| Test/staging | Shadow raw production copies | Synthetic fixtures, exception controls |
| Encryption | TDE treated as sufficient protection | Record authz, field restrictions, key grant reviews |

### 33.2. Step-by-step redesign

1. **Group assets:** Customer profiles, delivery contacts, evidence documents, billing evidence, business statuses, derived analytics.
2. **Define owners, purposes, and record classes** per group; record retention rules/anchors.
3. **Build field-purpose matrix**; strip unneeded fields from services.
4. **Select storage domains** by consistency, access, and risk needs; separate evidence/secrets from routine pipelines.
5. **Fix API/event contracts** to pass references/statuses instead of full entities.
6. **Enforce classification-aware authorization** by user/tenant/record/task, not just DB roles.
7. **Reconcile keys/IAM** across databases, objects, warehouses, indexes, and backups.
8. **Clean up raw logs**, using reason codes and synthetic tests.
9. **Register derived copies** across OCR, previews, vectors, caches, exports, and providers.
10. **Build retention schedulers and deletion ledgers**, test purging indexes/caches, and manage partners.
11. **Define backup/restore policies**, never destroying old keys prior to dependency checks.
12. **Migrate/correct** legacy data with versioned, idempotent, verified plans.
13. **Measure KPIs**, reporting UNKNOWNs/exceptions and critical gaps rather than simple GB totals.
14. **Roll out by risk tier**, ensuring valid operations stay intact.

### 33.3. A sound solution does not mean storing nothing

ShipmentService still needs **shipment_ref, status, event_time, and certain delivery details during fulfillment**. Billing still needs records for valid reconciliation; backups still need recoverability. The goal is **sufficient and accurate**, not recklessly deleting everything before tasks complete.

### 33.4. What reports may conclude

You may assert "reduced stored fields in ShipmentService, addressed log and index copies within verified scope; backup/partner copies remain on schedule or awaiting confirmation." Never assert "deleted all customer data" if valid copies, exceptions, or unverified locations remain.

## 34. Practice exercise with guided answers

### 34.1. Problem statement

An enterprise holds these assets:
- **A:** customer contact profiles, CONFIDENTIAL/personal_contact.
- **B:** ID photos for dispute verification, RESTRICTED/identity_document.
- **C:** delivery statuses, INTERNAL/CONFIDENTIAL per actual content.
- **D:** application logs containing request bodies with PII.
- **E:** small-group revenue aggregates needing re-identification evaluation.
- **F:** a service access token, RESTRICTED/authentication_secret.

Current architecture has PostgreSQL as source, Redis cache, object storage, Kafka topics + DLQ, data warehouse, vector index for Support AI, nightly backups, and staging using production copies. No unified data catalog exists. One API only updates deleted_at, yet the AI index still returns "deleted" records; the DR team plans to destroy old keys because keys were rotated.

**Requirements:**
1. Write a **field-purpose-necessity matrix** for A–F, flagging fields not to store.
2. Choose appropriate storage/domains, tenant boundaries, and key management per record class.
3. Draw a data map from primary to caches, indexes, brokers, warehouses, backups, and providers.
4. Design metadata for **owner, label/category, purpose, retention trigger, lineage**.
5. Distinguish **MUST_STORE, MAY_STORE, PROCESS_EPHEMERALLY, DO_NOT_STORE**.
6. Explain why **TDE does not solve API authorization** or logs containing raw PII.
7. Describe an **idempotent deletion workflow** reaching search/vector/cache with evidence.
8. Design policies for records under **legal hold** vs unheld records.
9. Explain why **key rotation does not suffice to safely destroy old keys**.
10. Write at least 15 negative tests covering tenants, labels, retention, restores, logs, and indexes.
11. Set metrics for **copy amplification, retention backlog, deletion verification, restore correctness**.
12. Plan transitioning staging to **synthetic fixtures** and handling legacy production dumps.

### 34.2. Guided answers

**Questions 1–2:** Store customer/delivery contacts in purpose-appropriate domains without copying across all services; B uses restricted evidence storage with file versions/scans and rights; C needs only status/events/versions; D must avoid raw bodies; E needs group-size/linkability and actual category analysis before deciding; F belongs in a secret manager, never routine logs/events/DBs.

**Questions 3–4:** Inventory spans beyond the primary DB to Kafka/DLQ, Redis snapshots, OCR, vector chunks, BI exports, backups, and providers. Metadata requires purpose, label version, owner, record class, retention anchor, and data lineage. UNKNOWN state must be reviewed, never defaulted to PUBLIC.

**Questions 5–6:** Store when needed for business or obligations, process ephemerally if only outcomes are needed, reject storing surplus data. TDE protects bytes on media under specific conditions, failing to prevent cross-tenant API GETs or PII in APM.

**Questions 7–8:** Deletion trigger → check holds → block new use → source disposition → minimal event → cache/index/vector/recipient purges → backup safeguards → reconciliation and evidence. Holds apply strictly to **authorized scope**, never freezing whole datasets unnecessarily.

**Question 9:** Old key versions may still be needed for backup ciphertexts; before destruction, evaluate version dependencies, restore drills, and holds. Crypto-erasure does not delete plaintext already delivered to recipients.

**Question 10:** Test spoofed labels/tenants, raw nested JSON, DB encryption vs exports, stale caches, post-delete index leaks, Kafka replay resurrection, logged bodies, shared KMS decrypt, restoring old ACLs, wrong retention anchors, hold bypasses, orphan copies, scanner UNKNOWNs, premature key destruction before migration, production dumps in staging, stale corrections, and vendor acknowledgments.

**Questions 11–12:** KPIs need explicit denominators/scopes/timeframes, surfacing UNKNOWNs, exceptions, and risk severity. Prioritize synthetic tests; legacy production dumps need owners, containment, expiry/disposal, and policy-scoped evidence.

## 35. Common misconceptions in Store data

| Misconception | Why incorrect | Proper approach |
| --- | --- | --- |
| "Storage is cheap so keep everything." | Increases copies/risk/retention | Purpose and field necessity |
| "Every service should hold full CustomerEntity." | Data contract exceeds need | Purpose-specific DTOs/references |
| "Encrypted means can store forever." | Retention is independent of encryption | Record class/anchor/hold/disposition |
| "RESTRICTED label means keep longer." | Labels govern protection, not duration | Separate retention policies |
| "Primary database is all the data." | Logs, caches, indexes, exports, backups exist | Physical copy graph/lineage |
| "Temporary cache does not count as storage." | Has TTL, snapshots, plaintext copies | Inventory and lifecycle |
| "Vectors are unreadable so anonymous." | Embeddings/metadata can link | Classification and ACLs |
| "Soft delete means data is gone." | Rows and copies still persist | Access blocking + disposition |
| "DELETE ran means deleted everywhere." | Async consumers, backups, recipients remain | Reconciliation/evidence |
| "Link TTL means object deleted." | URL expiry differs from object lifecycle | Storage deletion policies |
| "TDE prevents every API leak." | Authorized apps can return raw data | Record/field authorization |
| "KMS grant replaces user entitlement." | KMS does not know task/tenant records | Backend PEP |
| "Keys rotated so old keys can be destroyed." | Old snapshots/objects may depend on them | Key dependencies and restore drills |
| "Encrypted backups always restore cleanly." | Keys/roles/versions and integrity can fail | Authorized DR tests |
| "Immutable audits may record full payloads forever." | Overcollection and rights conflicts | Minimal evidence, scoped snapshots |
| "A legal hold keeps everything forever." | Holds have scope/time/authority | Scoped preservation and reviews |
| "Test data needs no policy." | Prod dumps easily cause leaks | Synthetic default, approved exceptions |
| "Data catalog means no shadow data." | Discovery may be incomplete | Runtime reconciliation |
| "AI outputs auto-get lower labels than source." | Can repeat PII/inferences | Content-based derived classification |
| "Hashing email is anonymization." | Guessable and linkable | Assess entropy/linkability |
| "Event streams only transit, never store." | Replays/DLQs/consumers hold persistent copies | Minimal messages + retention |
| "Changing label finishes protection." | Key grants/caches/indexes remain stale | Propagation and re-evaluation |
| "Fewer bytes stored always means safer." | One leaked secret byte can be critical | Risk- and purpose-aware metrics |
| "Having YAML policy means enforced." | Runtime config/legacy data still differ | Tests, actual states, evidence |

## 36. Store data implementation checklist

- [ ] Every record class has an **owner, steward, purpose, and business necessity**.
- [ ] Data inventory includes **verified labels/categories**, tenants, and safe asset references.
- [ ] Distinguishes **must store, conditional store, ephemeral process, do-not-store**.
- [ ] Every field has clear schema/validation, purpose, and consumer scope.
- [ ] Does not deserialize/serialize full entities when APIs/events only need projections.
- [ ] Keeps raw identity documents/payment secrets out of out-of-purpose services.
- [ ] Uses references over raw duplicates when appropriate, assessing latency/availability.
- [ ] Maps data from source to **replicas/caches/indexes/queues/DLQs/AI/logs/exports/backups/partners**.
- [ ] Chooses storage engines by consistency/query and confidentiality/retention needs.
- [ ] Storage IAM, DB roles, tenant/row/field authorization, and key grants tested.
- [ ] UNKNOWN data does not auto-enter lower-protection stores.
- [ ] At-rest/in-transit encryption per policy, backed by actual resource/version evidence.
- [ ] KMS/DEK/KEK/key versions have owners, scopes, rotation, and recovery.
- [ ] Plaintext DEKs, credentials, or raw customer bodies never logged.
- [ ] Data has integrity, provenance, source-of-truth, and update/version semantics.
- [ ] Application PEPs verify subject/action/resource/purpose before read/write/export.
- [ ] Transactional writes/outbox hold no surplus payloads and enforce idempotency.
- [ ] Object uploads enter restricted staging; scan/release exact object versions.
- [ ] Filenames/EXIF/PDF layers treated as potentially sensitive metadata.
- [ ] Caches have TTL, tenant-scoped keys, invalidation, and snapshot handling.
- [ ] Search/vector indexes have ACLs, source lineage, and deletion/correction propagation.
- [ ] OCR/previews/thumbnails/AI summaries carry separate classification and retention.
- [ ] Logs/traces/APM use allowlists, negative tests, and separate retention.
- [ ] Dev/staging use synthetic fixtures; raw production copies require approved exceptions/cleanup.
- [ ] Warehouses/BI store only approved datasets with explicit purposes and permissions.
- [ ] Backups have appropriate RPO/RTO, encryption, key dependencies, and restore drills.
- [ ] Restores do not auto-reintroduce deleted data or stale ACLs/labels.
- [ ] Retention rules bind **record class, purpose, trigger/anchor, owner, action, and version**.
- [ ] Retention periods are never inferred solely from PUBLIC/CONFIDENTIAL/RESTRICTED.
- [ ] Legal holds have authority, asset/version/time scope, reviews, and release workflows.
- [ ] Deletion workflows are idempotent with source/derived/copy/recipient reconciliation.
- [ ] Distinguishes source deleted, downstream pending, and verified disposition.
- [ ] Guards prevent replays/backfills from resurrecting deleted records.
- [ ] Crypto-erasure considered only after verifying key/ciphertext/plaintext dependencies.
- [ ] Data residency/regions and processors/recipients accurately declared for actual copies.
- [ ] Policy YAML backed by adapters/enforcement and runtime evidence, not just docs.
- [ ] Tests cover spoofed tenants/labels, missing retention, overbroad fields, wrong keys/grants.
- [ ] Tests cover stale caches/indexes, wrong purposes, log PII, AI overreach, and prod dumps.
- [ ] Tests cover key rotation, restoring old backups, legal holds, and expired retention.
- [ ] Metrics measure minimization, copy amplification, backlogs, corrections, and deletion verification.
- [ ] UNKNOWNs/exceptions reported honestly, never counted as completed.
- [ ] Positive tests prove valid tasks still work and restorable data recovers.
- [ ] Change reviews trigger when adding fields, storage, providers, AI, backups, or retention rules.
- [ ] Owners and evidence exist for the full lifecycle, including external recipient copies.

## 37. Summary: Store the right data, in the right place, for the right duration

In the data lifecycle, **Store data is not merely creating persisted state**. It shapes architecture and accountability across years or multiple uses: selecting **necessary field sets, storage boundaries, tenant/record access, encryption/key custody, integrity, copy lineage, retention, holds, and disposition**, with the ability to prove what is stored is necessary and what is no longer needed was properly handled.

A sound system does not force all copies to zero if backups/replication are genuinely needed for availability; it **keeps them justified, restricts who accesses them, protects each copy, and knows how to end their lifecycle**. Especially for personal/sensitive data, always ask: "**If a record is corrected, relabeled, revoked, or deleted, which other copies must update and what evidence do we have?**"

**Takeaway:** **Store only minimal data serving permitted purposes; never use encryption to justify over-storage.** Treat **databases, objects, caches, logs, messages, AI indexes, file exports, staging, backups, and partner copies** all as storage requiring inventory, permissions, retention, and deletion. Store data is fully governed only when **sources, copies, and key/restore dependencies** can be traced, verified, and processed per policy throughout the entire lifecycle.
