# Object storage policy

## Learning objectives

After this lesson, learners can:

- Explain **object storage policy**: a system of rules defining **which data is stored, who owns it, who may operate on it, for what purpose, where, for how long, and under what conditions it is deleted or restored**.
- Distinguish **bucket/container, object key, object body, metadata, tags/labels, versions, generations, storage tiers, replicas, events, logs, and backups**; identify fields that can contain personal information even when the object body is encrypted.
- Design **inventory, classification, purpose binding, tenant isolation, IAM/resource policies, public access restrictions, encryption, key management, retention, and deletion** for object storage.
- Distinguish **identity policies, resource policies, organizational guardrails, network conditions, object ACLs, application authorization, provider retention locks**, and the limitations of each layer.
- Design the path **upload → quarantine → validation/scanning → classification → authorized publication** and the **download/egress** path following deny-by-default, least privilege, and need-to-know principles.
- Evaluate **presigned URLs, bearer capabilities, CDN caching, public buckets, object metadata/filenames, replication, multi-region, SaaS connectors, and external processors**.
- Accurately explain **versioning, delete markers, current/noncurrent versions, soft delete, immutable retention, legal hold, lifecycle expiration, and cryptographic erasure**; avoid treating a success response as proof that all copies have vanished.
- Design **deletion manifests, per-target verification, tombstones/source revisions, backup restore gates, and evidence** to prevent deleted data from being restored or reindexed.
- Write illustrative examples using **YAML policies, JSON Schema, SQL, Java/Spring Boot, and Python dry-run**, distinguishing policy intent from real enforcement.
- Practice **threat modeling, synthetic canaries, negative tests, drift checks, incident response, metrics, and change reviews** before opening access or expanding SaaS.

This lesson belongs to the **Cloud and SaaS** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module aims to design data classification and minimization policies via inventory, sensitivity labeling, defining purpose/sharing scope, masking, collection limits, retention, deletion, and protecting logs/copies/test data across the entire lifecycle. **Object storage policy** turns those goals into enforceable decisions on objects/blobs: **calling a bucket "private" is not enough; one must govern original objects, versions, URLs, keys, logs, replicas, CDNs, exported files, processors, and restores**.

## 1. What is an object storage policy?

**Object storage** stores an object as content (body), a key/ID within a namespace, along with metadata and management attributes. Common services use a **bucket** or **container** model. Object storage is widely used for images, PDFs, uploaded records, exports, backups, analytics datasets, logs, OCR outputs, AI/RAG documents, and static assets.

**Object storage policy** is a rule set with an owner, version, approval state, and enforcement mechanism answering:

1. Which data types and classifications may enter which namespace?
2. Which tenant, subject, case, or processing activity does an object belong to?
3. Who may `list`, `read`, `write`, `tag`, `copy`, `share`, `delete`, `restore`, or `change retention`?
4. In which application, IAM, resource policy, gateway, KMS, lifecycle, and producer/consumer is the policy enforced?
5. Are anonymous/public, cross-account, cross-region, CDN, or vendor accesses permitted?
6. Which encryption/TLS and key scopes must protect the data?
7. When does the purpose or retention expire, and is there a hold or lock?
8. How are versioning, snapshots, replicas, caches, exports, and backups handled?
9. What evidence confirms execution and verification on each copy?
10. If a control cannot be verified, how do fail-safe handling, reporting, and escalation work?

A policy stating only `bucket.private=true` says nothing about issuing presigned GETs, workload identity permissions, old versions, CDN caches, bucket replication, or exported files.

### Principle model

**Right person/workload + right purpose + right object/version/tenant + right action + right duration + right recipient + verifiable evidence.**

This is a **design model**, not the policy syntax of a specific cloud provider.

## 2. Components to distinguish

| Component | Role | Classification and minimization risk |
| --- | --- | --- |
| **Bucket/container** | Namespace, management/resource configuration | Overly broad policy spanning multiple data types |
| **Object key/blob name** | Retrieval identifier | May contain email, ID number, real tenant |
| **Object body** | Image, PDF, JSON, Parquet, text, binary | PII, secrets, unstructured sensitive data |
| **Object metadata** | Content type, custom fields, timestamps | May hold raw identifiers, names, inferred tags |
| **Object tags/labels** | Metadata supporting classification/lifecycle | If uploader-supplied, can be forged |
| **Version/generation** | Stored object revision | Old version holds raw data after new version is masked |
| **Delete marker** | Logical deleted state of current object in some systems | Does not prove older versions are gone |
| **Storage tier** | Hot/cold/archive/instant retrieval… | Tier is not automatically retention |
| **Replica/cross-region copy** | Resilience and distribution | New location/recipient/retention boundary |
| **Event notification** | Notice that object was created/changed/deleted | Can be delayed/duplicated/out-of-order |
| **Access URL/capability** | Signed/temporary access path | Can be forwarded or captured in logs |
| **Inventory/evidence** | Map of objects, versions, jobs | Metadata still needs permissions and retention |
| **Backup/restore copy** | Used for recovery | Can reintroduce deleted data |

Do not assume that because the object content is encrypted, the object key, metadata, tags, or access logs become non-sensitive. **Control plane and data plane have different exposure surfaces**.

## 3. Object storage scope in the data protection module

Common groups:

- **Raw uploads:** ID photos, contracts, ticket attachments, forms.
- **Processing intermediates:** OCR text, resized images, thumbnails, splits/chunks.
- **Business exports:** CSV, PDF, user downloads.
- **Analytics/AI:** Parquet datasets, embeddings, feature snapshots, evaluation assets.
- **Application assets:** static files, public images, build artifacts.
- **Security/operations:** logs, crash diagnostics, audit exports.
- **Recovery:** backups, DR snapshots, object versions, replicas.
- **Test/development:** fixtures, temporary restored data, CI artifacts.
- **External/SaaS:** provider-managed attachments, exports, vendor quarantine.

Do not apply one blanket rule to all of them. A public static image requires different access from a restricted verification record; an immutable backup requires different retention from a temporary export file. However, **every group must be inventoried** with owner, purpose, classification, access, location, and retention.

### Example of three namespaces

| Illustrative namespace | Content | Access/scope |
| --- | --- | --- |
| `public-assets` | Publicly approved product images | Controlled public distribution |
| `restricted-identity` | Photos and OCR of verification records | Application-mediated, tenant/case/purpose checks |
| `temporary-case-export` | One-time export files | Restricted download, TTL, and recipient tracking |

Bucket names are purely illustrative. **Never treat having `restricted` in a name as proof that security policies are enforced.**

## 4. Threat model for object storage

Identify threat actors, assets, access paths, and consequences.

| Scenario | Attack/failure path | Impact |
| --- | --- | --- |
| Unintended public read | Bucket/object policy or CDN opened | Disclosure of object contents |
| Cross-tenant access | Client-supplied object key without tenant check | Reading another tenant's file |
| Privilege escalation | Workload has `List/Get/Delete` on entire bucket | Permissions broader than purpose |
| Presigned URL leakage | URL appears in logs, referrer, ticket, chat | Anyone holding a valid URL can use it |
| Data overcollection | Uploading entire record when only status is needed | Raw copies exist in multiple places |
| Metadata leak | Key contains email/ID number in access logs | PII leaked despite private object |
| Supply chain/vendor | OCR/AI connector receives entire file | Sharing outside contract |
| Malicious upload | Spoofed Content-Type, active content, malware | Affects processing/downloaders |
| Key misuse | Overly broad KMS permissions, unmanaged key backups | Unauthorized decryption or lost recovery |
| Ransomware | Delete/overwrite versions, alter lifecycle | Loss of data/recoverability |
| Retention bypass | Client modifies tag `expire_now` or `public` | Premature deletion or data exposure |
| Delete misreporting | Deleting only current marker | Older versions persist |
| Restore reintroduction | Old snapshot revives deleted object | Access violating retention/purpose |
| AI/RAG leakage | Chunk/vector metadata preserves raw data | Unauthorized retrieval |
| Logging/monitoring | Debug logs URL/payload | Sensitive copy outside data store |

### Trust boundaries

**Browser/mobile → upload gateway → quarantine namespace → processor → approved object storage → authorized reader → external recipient/CDN** forms the chain of trust boundaries. Every boundary requires its own enforcement and evidence. Browser authentication does not authorize reading a file after token expiry; a provider returning success does not prove copies at other boundaries were handled.

## 5. Data inventory: which object belongs to whom?

An **object inventory** manages logical identity and physical relationships, not just prefixes/bucket names.

| Attribute | Question |
| --- | --- |
| `object_ref` | Opaque identifier of the asset |
| `bucket_ref`, `location_ref` | Which namespace/account/region does it reside in? |
| `object_version_ref` | Which exact version/generation? |
| `source_asset_ref` | Which source business/case/subject? |
| `tenant_ref` | Which tenant does it belong to? |
| `purpose_ref` | Why was it collected/used? |
| `classification_ref` | Object- and field-level label |
| `owner_ref` / `steward_ref` | Who decides/implements policy? |
| `schema/media_type_ref` | Inspected content type, never trusting client |
| `lineage_refs` | OCR/thumbnail/export/index/AI artifacts |
| `recipient_refs` | Third parties/scopes that received it |
| `policy_ref` / `version` | Which retention/access/sharing policy? |
| `created_at`, `effective_at` | Creation and effective timestamps |
| `retention_due_at`, `hold_ref` | Is it eligible for disposition? |
| `encryption_key_scope_ref` | Key management scope (never log secrets) |
| `replica_refs`, `backup_refs` | Copies carrying independent inventory |
| `latest_evidence_ref` | Decision/operation/verification |

**Never put PII into the object key itself for management convenience.** The mapping `opaque_ref → subject/case` must reside in a system with governed permissions and retention; it remains a sensitive asset.

## 6. Designing keys/namespaces without leaking personal data

An error-prone object key:

```text
tenantA/nguyen-van-a/012345678901/identity-front.jpg
exports/demo.user@example.test/2026-11-30.csv
cases/phone-000-000-0123/ocr.json
```

Even if the file is private, the key can enter:

- Provider access logs and inventory lists.
- Presigned URLs, browser history/referrer.
- Application traces, exception messages.
- Event notifications and queues/DLQs.
- Monitoring dashboards, billing analytics.
- Support screenshots/tickets.
- Replication job manifests.
- CDN URL logs.

### Recommendation

```text
restricted-identity/{opaque-tenant-ref}/{opaque-case-ref}/{random-object-ref}
temporary-export/{opaque-tenant-ref}/{random-export-ref}
derived-ocr/{opaque-tenant-ref}/{source-ref}/{revision-ref}
```

**These placeholders are not real object keys.** Use opaque, unguessable IDs, minimize information in keys, and never put `email`/`phone`/`identity_number` into paths. However, **unguessability does not replace authorization**: even if an attacker cannot guess an ID, actor/tenant/action must still be authenticated and authorized.

### Key naming also affects lifecycle

Prefixes by classification/purpose can assist routing to the right vault/policy, yet must never rely solely on client-chosen prefixes. When changing classification or moving objects, evaluate **copies, versions, ACLs, and retention** together.

## 7. Metadata and tags are a sensitive data layer

A file with an opaque key yet metadata reading:

```json
{
  "x-meta-owner-email": "demo.user@example.test",
  "x-meta-document-number": "SYNTHETIC-ID-123",
  "x-meta-classification": "PUBLIC"
}
```

Metadata can leak via `HEAD`/list APIs or provider diagnostics depending on permissions and technology. An uploader-supplied tag `classification=PUBLIC` cannot be trusted to override server-decided labels.

### Safer policy metadata

```json
{
  "assetRef": "DOC-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "classificationRef": "RESTRICTED_IDENTITY",
  "purposeRef": "CASE_VERIFICATION",
  "policyVersion": 3,
  "state": "QUARANTINED"
}
```

This data can still link to individuals via mappings and must be protected. **Labels from requests are merely proposals**; the policy engine/data owner must control authoritative classification.

### Distinguishing DB metadata from provider tags

Providers may limit tag sizes/types, have eventual update behavior, or fail to expose tags in every event as desired. Keep **authoritative classification/lifecycle state** in an authorized registry, sync to object tags when automation needs them, and audit for drift. Never rely on a custom tag as sole evidence permitting read/share/delete.

## 8. Policy layers and evaluation order

Object access can traverse multiple layers:

```mermaid
flowchart TD
  REQ["Authenticated actor / workload + action"] --> APP["Business authorization: tenant, case, purpose"]
  APP --> DEC{"Decision ALLOW?"}
  DEC -- "No" --> DENY["Deny + metadata audit"]
  DEC -- "Yes" --> ID["Identity policy / session scope"]
  ID --> RES["Resource/bucket/object/access-point policy"]
  RES --> ORG["Organization/guardrail constraints"]
  ORG --> NET["Network/TLS/endpoints, service boundary"]
  NET --> KEY["KMS/decryption permissions if needed"]
  KEY --> OBJ["Object/version operation"]
  OBJ --> OBS["Outcome + per-target evidence"]
```

This diagram is a **conceptual model**, **not depicting the exact policy evaluation order or merging algorithm of any single cloud**. Some systems use union/intersection, deny overrides, scope restrictions, conditional grants, or other ACL models. Consult the actual provider mechanism before implementation.

### What to distinguish

- **Application business authorization:** is the actor allowed to view this case by tenant/assignment/purpose?
- **Identity policy:** is the workload/service role permitted to call the storage API?
- **Resource policy:** which principals are allowed/denied by the resource in which context?
- **Organizational guardrail:** broadly forbids certain operations/configurations.
- **KMS authorization:** permits using an encryption key, yet does not grant object read access by itself.
- **Network control:** constrains endpoint/TLS/egress paths; does not imply the user has business authorization.
- **Retention/lock:** can forbid deletion/overwriting even if a role holds `DeleteObject`.
- **Application lifecycle state:** object is quarantined/deleted/restricted; must block serving even while bytes exist.

**A service account permitted by cloud IAM to call `GetObject` does not mean every user may ask that service account to read any object.** That is the boundary between cloud IAM and business authorization.

## 9. Action-based authorization instead of lumping everything into "storage access"

| Action | Target | High-risk permission requiring review |
| --- | --- | --- |
| List names | Discover object keys | Can expose metadata/tenant existence |
| Read/Get | Read body of a version | Direct PII disclosure |
| Head/metadata | Read metadata | Linkable PII/classification |
| Put/Upload | Create object | Malicious content/overcollection |
| Tag/metadata update | Alter policy info | Retention/classification bypass if tags trusted |
| Copy | Create a new copy | Out-of-scope sharing/retention |
| Delete current | Delete/hide current | Old versions may remain |
| Delete version | Delete specific version | Recovery/legal hold/immutability |
| List versions | Discover history | Exposes replaced sensitive versions |
| Change lifecycle | Change expiry/copies | Premature deletion or over-retention |
| Change bucket policy | Open public/cross-account | High blast radius |
| Manage replication | Copy to other regions | Data residency/recipient boundary |
| Set/release legal hold | Alter preservation duty | Compliance and evidence impact |
| Restore archived object | Make bytes readable again | Reintroduces deleted/outdated data |
| Key management | Encrypt/decrypt/rotate/destroy | Data exposure or lost recoverability |
| Generate signed URL | Issue read/write capability | Direct bypass of UI authz once issued |
| Export/download | Take files outside | Offline copies and recipient scope |

### Separation of roles

- Uploader: creates objects only in **quarantine** and granted scope.
- Scanner/transformer: reads only quarantine, writes clean copies with version/source ref.
- Application reader: reads only via authorized requests.
- Exporter: generates only minimal copies per purpose and recipient.
- Lifecycle worker: acts only on approved manifests, never managing broad bucket policies.
- Security/retention administrator: manages lifecycles/locks under separation of duties.
- Auditor: reads scoped metadata evidence; **never reads raw files by default**.

**A role named `storage-admin` is not proof of least privilege**; enumerate actual allowed actions/resources and constraints.

## 10. Public access is a data processing decision, not a convenience toggle

An object can become public via:

- Bucket/container policy.
- Object ACL (if still supported by provider/architecture).
- Anonymous access settings.
- CDN origin/public distribution configuration.
- Static website endpoint.
- Cross-account grants and weak access restrictions.
- Access points/proxies/gateways.
- Broadly shared, publicly reachable presigned URLs.
- Application endpoint `GET /files/{id}` lacking authorization checks.

### Principles

1. **Private by default** for internal/sensitive data.
2. Place only assets with public-approved classification and purpose into **public distribution paths**.
3. Never mix restricted documents and website assets in one bucket when policy segregation is hard to verify.
4. Apply account/org-level public-access guardrails where supported.
5. Use policy tests/static analysis and configuration drift monitoring.
6. Inspect CDN, edge/origin, signed URLs, and application endpoints together.
7. Distinguish true public access from **temporary capability-based downloads**.
8. Never let uploaders set `public=true` without passing server-side policy.

**A private object served by an API gateway lacking tenant checks still leaks.** Cloud public-access-block is only one layer.

## 11. Tenant isolation and object ownership

A dangerous pattern:

```text
GET /api/files?key=tenant-B/case-91/document.jpg
Authorization: authenticated tenant-A user
App uses one privileged service account GetObject(key)
```

If the app checks only that the user is logged in and reads the key, this is an **IDOR/cross-tenant disclosure** vulnerability. An object key is not a business authorization capability.

### Safer design

1. Client sends an opaque `assetRef`, never choosing physical keys arbitrarily.
2. Server authenticates actor and validates tenant/resource/action/purpose.
3. Registry maps `assetRef → owned object key + version + classification`.
4. Check lifecycle state: quarantined, restricted, active, deleted, hold.
5. Service calls storage API solely with the resolved key/version.
6. Never let users set sensitive tenant/ref values in metadata.
7. Validate permissions when issuing signed URLs and when proxying, recognizing that issued URLs carry capability semantics.
8. Audit decisions/outcomes with minimal metadata.
9. Test swapping keys/IDs across tenants.
10. With shared buckets, backend roles must restrict prefix/object scope, yet **prefixes do not replace registry ownership validation**.

### Shared bucket vs. per-tenant bucket

| Design | Advantages | Trade-offs |
| --- | --- | --- |
| Shared bucket, tenant prefixes | Fewer resources, simpler operations | Requires robust key construction, IAM/prefix scoping, registry |
| Per-tenant bucket/container | Easier policy/quota/location isolation in some cases | Many resources; complex lifecycle and operations |
| Per-classification namespace | Segregates public/internal/restricted | Requires classification propagation and migration |
| Per-purpose/retention namespace | Limits reuse and differing lifecycles | Cross-scope copies/moves must be audited |
| Per-key compartment | Limits cryptographic blast radius | Complex KMS/recovery management |

No single structure fits all tenants; decide based on risk, constraints, quotas, scale, data residency, and verifiability. **Isolation spans multiple layers**—never infer it from bucket naming architecture alone.

## 12. Uploads: limiting right before objects are stored

An upload API can inadvertently accept:

- ID photos when the use case needs only status.
- PDFs containing more pages than the purpose requires.
- ZIP/archives with nested PII, path traversal, or malware.
- Huge blobs causing denial of service/cost spikes.
- Files with spoofed Content-Type and mismatched extensions.
- Files carrying active content, scripts, macros, or polyglots.
- Filenames containing emails/IDs written straight into object keys.
- Client-supplied metadata declaring a lower classification.
- Colliding checksums/hashes? Never use a lone hash as authorization.
- Unapproved files going directly to a public bucket.

### Upload contract

| Control | Question |
| --- | --- |
| Purpose | Which workflow does the upload serve, and is it still valid? |
| Actor/tenant | Who is permitted to create an asset for which resource? |
| Allowed media types | Which file types are allowed after inspection? |
| Content-size bound | Limits per workflow/account? |
| Number of files | Are quotas and rate limits enforced? |
| Field minimization | Is the whole file needed, or just a result/field? |
| Filename/key policy | Never use raw user-provided filenames |
| Quarantine | Can unscanned/unvalidated files be read/shared? |
| Encryption/location | Does storage region match class and residency? |
| Retention | Based on which expiration trigger? |
| Downstream processors | Are OCR/AI vendors approved? |
| Audit | Are request/asset refs logged without content? |

Never treat **client-supplied MIME types or tags** as proof that content has been checked. File types and risks require technology-appropriate validation.

## 13. Quarantine, scanning, and publication pipeline

```mermaid
flowchart TD
  CLIENT["Client request to upload"] --> AUTH["Authn + resource/tenant/purpose authz"]
  AUTH --> TOKEN["Scoped upload capability or server-mediated upload"]
  TOKEN --> Q["Private quarantine object"]
  Q --> EVT["Object event / job dispatch"]
  EVT --> INS["Validate size,type,format; malware/content rules"]
  INS --> CLASS["Authoritative classification + retention policy"]
  CLASS --> DEC{"Approved and purpose valid?"}
  DEC -- "No" --> REJ["Reject/restrict; lifecycle cleanup + evidence"]
  DEC -- "Yes" --> DER["Create minimal derived object if needed"]
  DER --> PUB["Publish to approved private serving scope"]
  PUB --> ACL["Read path rechecks authorization"]
  Q --> TTL["Quarantine TTL / orphan cleanup"]
  REJ --> TTL
  PUB --> EVID["Lineage, version, scanner result and audit metadata"]
```

### Common pitfalls

- Upload events can arrive **duplicated, delayed, or out of order**; scanners must be idempotent and bind to source versions.
- Uploaders must not read raw `quarantine` files as approved assets.
- If the scanner times out, never default to publish.
- If scan reports can be tampered with, verify source/trust and signatures/receipts per risk.
- Passing malware scanning does not mean content satisfies purpose/minimization.
- OCR can produce new text copies; these need separate classification, ACLs, and retention.
- Quarantine objects also generate backups/versions requiring expiry and cleanup.
- Publication should avoid making extra raw copies when only a minimal derived output is needed.
- Upload capabilities must not permit setting effective ACLs/tags/retention.
- Failed operations must not leak raw errors into logs/alerts.

### "Safe to serve" differs from "safe to process"

An image may be malware-free yet hold out-of-scope personal data. A clean scan result **does not grant permission** to place that image into an analytics dataset or send it to a model provider.

## 14. Presigned URLs: short-lived capabilities, not permissions

A **presigned URL** lets its bearer perform a signed/authorized action within the provider mechanism's bounds. Useful for bandwidth-optimized uploads/downloads, the URL is nonetheless a **bearer capability**: anyone obtaining a valid URL can exercise its scope.

### Required restrictions

- Specific action (`GET`, `PUT`, or specific operation), never all permissions.
- Exact server-resolved key/object/version.
- Short expiry fitting the use case, never "one month for convenience" unnecessarily.
- Method and headers/conditions signed per actual provider mechanics.
- Content length/type constraints where supported by the upload method.
- Never issue URLs for objects in `QUARANTINED`/`RESTRICTED` states outside purpose.
- User authorization verified at issuance time.
- Account for response caching, browser history, referrers, logs, and sharing UI.
- Revocation capabilities may be limited; combine with denies/rotations/moves/identity revocation or proxy designs where needed.
- Never place full URLs in logs, emails, tickets, or analytics events.
- Assess tenant boundaries and offline downloads.

### Revocation problem

A signed URL within its lifetime can remain active **even after the user's application permissions are revoked**, depending on credentials, policies, and provider validation at use time. **Never assume updating app permissions immediately invalidates issued URLs.** For highly sensitive content requiring rapid revocation, use application-mediated downloads checking permissions on every request, short-lived capabilities, or architectures with tested revocation mechanisms.

## 15. Scoped download URL issuance workflow

Example **GET document** flow:

1. Client requests `assetRef`, never passing physical keys.
2. Backend authenticates user and checks tenant, case assignment, purpose, and classification.
3. Verify object state/version/expiry/hold/deletion ledger.
4. Select the exact object version to serve, never defaulting to old versions.
5. Choose delivery method: proxy response or scoped temporary GET URL.
6. Enforce TLS; verify `Content-Disposition` and `Content-Type`.
7. Restrict browser/proxy/CDN caching per sensitivity, recognizing offline downloads cannot be forcibly recalled.
8. Log metadata audit `actorRef, assetRef, action, policyRef, decision, outcome`.
9. Never log full URLs, response bodies, or raw user identities.
10. Monitor anomalous downloads, rate limits, and expirations.

### Headers and filenames

User- or metadata-supplied filenames can contain PII, CRLF, or display-spoofing characters. When returning files, use **normalized, properly escaped download filenames devoid of personal data unless needed**. MIME sniffing/inline rendering must assess active-content risks; `attachment` disposition and content security restrictions are often safer than direct inline serving.

### Egress is still data processing

A single URL shared outside contract can create a new recipient. Presigned URLs assist technical access, yet **do not replace purpose/recipient approval and retention**.

## 16. CDN, caching, and indirect access

Data can pass through:

- CDN edge caches.
- Reverse proxy caches.
- Browser/mobile caches.
- Web service caches or download accelerators.
- API response logs/traces.
- Analytics SDK URL capture.
- PDF preview/thumbnail services.
- Search indexes and signed link previews.
- Email/chat preview bots auto-fetching files.

### Questions to answer

1. Is a CDN even needed for restricted data?
2. Is the origin private while the CDN exposes a public path bypassing authz?
3. Do signed CDN URLs/cookies have appropriate TTLs/scopes?
4. Could cache keys accidentally omit authz/tenant factors, serving cached responses to wrong users?
5. Upon revocation/deletion, are invalidations and evidence produced?
6. Could edge nodes re-fetch older object versions from the origin?
7. Are link preview bots blocked from reading sensitive files?
8. Do caching headers fit individually exported files?
9. Are offline downloads governed via contract/UI warnings?
10. Does the CDN vendor keep logs/copies, and under what retention?

**Deleting an object at the origin does not automatically eliminate edge caches or prior downloads.** Manage CDNs and downstream recipients as part of the copy inventory.

## 17. Encryption at rest and in transit

Object storage typically offers service/platform-level encryption, transport TLS, and key management. Yet **encryption is one layer**—it does not replace minimization, tenant authorization, retention, or sharing policies.

| Control | Reduces risk of | Does not solve by itself |
| --- | --- | --- |
| TLS/HTTPS | Transit disclosure | Misauthorized apps/users |
| Server-side encryption | Media/storage theft per threat model | Over-privileged service accounts reading |
| Customer-managed KMS key | Permissioning, audit/rotation per capability | Shared keys across copies or plaintext exports |
| Client-side encryption | Provider seeing plaintext in some designs | Key management, search/previews, metadata leaks |
| Per-tenant/per-purpose keys | Blast radius reduction where viable | Operational cost, key restores, and mappings |
| Envelope encryption | Data and key hierarchy | Does not establish retention/deletion |
| Object versioning | Overwrites/accidental deletes | Retains old sensitive versions longer |
| Immutable lock | Accidental/malicious backup destruction | Conflicts with selective deletion needs |

### Items to verify

- Is encryption applied to **all objects/versions/replicas/tiers** or only new ones?
- Which principals hold key/decrypt permissions, and under what scope?
- Can service proxies bypass app authorization to read data?
- Do cross-region copies use separate keys?
- Where do logs/metadata lack the same protection as object bodies?
- Have key rotation and backup recovery been tested?
- Are keys/secrets logged into configs/CI/SDK diagnostics?
- How do provider-managed and customer-managed key responsibilities differ?
- Presigned GET URLs still serve plaintext to bearers per signed rights.

Never claim "KMS encryption enabled" equals objects cannot leak; **access, policy, metadata, egress, and lifecycle controls** remain essential.

## 18. KMS, key rotation, and cryptographic erasure

**Data encryption** and **key usage permissions** are two related yet independent mechanisms. A role may call object APIs yet fail decryption due to key policy; conversely, holding key permissions does not automatically grant object read access.

### Contents of a key policy

- Key hierarchy and purpose: used for which objects, tenants, and classifications?
- Who may encrypt/decrypt/generate data keys?
- Who may rotate/disable/schedule deletion or manage key policies?
- In which regions/replicas/vaults is the key used?
- When are key backups/old key versions retained?
- How does disaster recovery work with separation of duties?
- Are external KMS/HSM or tenant-managed keys involved?
- Do decrypt/use/rotation audit events contain PII metadata?
- Could cryptographic key destruction destroy other data that must be retained?
- How does URL/role revocation behave after a key policy update?

### Crypto erasure is not "clicking disable key"

An object encrypted with a DEK can become undecryptable if **all required key copies become truly unrecoverable** and no plaintext/exports remain. However:

1. Keys/DEKs may be backed up, wrapped, or replicated.
2. Shared keys may protect other objects still requiring retention.
3. Providers may govern retention/caching of key versions under separate rules.
4. Apps, CDNs, clients, or processors may have created plaintext copies.
5. Disabling a key is reversible and not equivalent to destruction.
6. Deleting keys prematurely can break recovery obligations or held evidence.

Thus **`key_disabled`, `KMS denied`, or `crypto_erase_requested` is not proof that all data copies were physically erased**. Record exact key scope, copy scope, state, and verified method.

## 19. Versioning: the current version is not all versions

Object versioning helps recover from accidental overwrites/deletes, yet extends how long modified or deleted content persists.

### Scenario

```text
DOC-DEMO-104:
  v1: raw identity image
  v2: rotated/cropped image
  v3: masked image
  v4: delete marker (if the provider supports this mechanism)

GET current -> may return not found
GET/list older versions -> v1, v2, v3 may still exist
```

Version/generation/delete-marker semantics depend on the provider. The case above illustrates **a service supporting versioning with delete markers**, not every cloud.

### Policies must state

- Is versioning enabled on the namespace?
- How are version IDs/generations inventoried and protected?
- Who may read old versions beyond current-version read rights?
- How long are current/noncurrent versions kept, and from which anchor?
- Do lifecycle rules apply separately to previous versions?
- Are retention locks and legal holds version-level or object-level per the provider?
- Upon reclassifying/masking, must old raw versions be disposed of?
- How do copies/replication generate new versions?
- When deleting, does the action target a key or a specific version?
- Which versions remain required for recovery obligations?

**Reading old versions can nullify masking on newer versions** in data protection terms if users still hold `get version`. Version history permissions must remain narrow.

## 20. Delete markers, soft delete, and logical deletion

Types of "deletion" are not uniform:

| Mechanism | What likely happened | Not yet proven |
| --- | --- | --- |
| App DB status `DELETED` | Business API stops displaying | Object body was processed |
| Object delete marker | Current key is hidden | Older versions were purged |
| Version-specific deletion | Selected version was handled | Replicas/offsite/backups vanished |
| Soft delete/undelete window | Allows conditional recovery | No copies remain |
| Lifecycle expiration | Reached deadline or scheduled by service | Deletion completed at exact time |
| Immutable retention | Prevents modification/deletion before date | Data is used within valid purpose |
| Crypto erase | Key handled within scope | Plaintext copies were revoked |
| CDN invalidation | Edge cache invalidated within scope | Downloads/offline copies disappeared |
| App access revoke | User cannot read via app | Issued presigned URLs definitely stopped working |

**A DELETE API returning success must be interpreted per provider documentation and operation semantics.** In some mechanisms, delete creates a marker, soft-deletes, enqueues background GC, or alters only metadata.

### Version-checking workflow

1. Resolve authoritative asset and tenant scope.
2. List eligible version IDs/generations using appropriate permissions and methods.
3. Evaluate holds/retention locks per version.
4. Identify targets still needed for recovery purposes.
5. Process each target idempotently.
6. Verify list/version states via appropriate APIs; record exceptions.
7. Inspect replication, CDNs, exports, and backups separately.
8. Never infer physical overwrite from `not found`.

## 21. Object lifecycle policy is not just "expire after N days"

A lifecycle policy can govern:

- Transitions hot → cold/archive on schedule.
- Expiration of objects or noncurrent versions.
- Cleanup of incomplete uploads/multipart remnants where supported.
- Prefix/tag/age/size conditions where capable.
- Retention for test/quarantine/exports.
- Cleanup of staged artifacts post-OCR/transformation.
- Review of unowned/unclassified copies.
- Maintaining backups/recovery points on separate grounds.

### Illustrative retention choices

| Object class | Trigger | Policy direction |
| --- | --- | --- |
| Temporary incomplete upload | Upload unfinished within set window | Abort/clean partial parts per product semantics |
| Quarantine failed scan | Rejected with no retention basis | Restrict, delete per procedure, retain evidence metadata |
| OCR intermediate | Extraction purpose finished | Short duration; handle downstream copies |
| Verified result | Workflow needs status onward | Separate retention from source image |
| User-export PDF | Link/recipient/job expired | Revoke serving + delete file/copies per scope |
| Public approved asset | Remains published | Separate versioning and CDN policy |
| Security audit object | Holds evidentiary purpose | Retention/hold + immutable integrity if appropriate |
| Backup object | Required recovery window | Chain/dependency/lock and restore verification |
| Test clone | Test completion | Automatic TTL; clean notebooks/logs/caches |

**No default legal retention periods are prescribed here.** Durations must be decided by operations, regulations, contracts, recovery needs, and risk, with owner/approval. Even when lifecycle sets a TTL, **read permissions must still be restricted once purpose ends** if the object awaits physical disposal.

## 22. Retention anchors: created, effective, purpose-ended

Major discrepancies arise from picking the wrong timestamp.

| Anchor | Example | Risk if misused |
| --- | --- | --- |
| `uploaded_at` | User submits document | Can be premature if business workflow lasts long |
| `purpose_completed_at` | Verification finishes | Reflects business trigger accurately |
| `case_closed_at` | Ticket closes | Differs across independent purposes |
| `export_generated_at` | Report file generated | Fits temporary TTL, yet recipient holds separate copy |
| `last_accessed_at` | Last read | Does not justify extending retention indefinitely |
| `version_created_at` | New version created | May improperly reset object age |
| `retention_due_at` | Policy deadline | Deletion task not yet executed |
| `lock_until` | Immutability window | May retain longer than business purpose |
| `hold_released_at` | Hold lifted | Requires re-evaluating eligibility |
| `processor_ack_at` | Recipient confirms | Differs from source deletion timestamp |

### Do not rely solely on object age

A rule `expire after 30 days from upload` may be inappropriate if:

- Retention triggers on purpose completion.
- Records carry separate retention obligations.
- Versioning keeps old versions longer.
- Other copies carry separate TTLs.
- Objects become subject to subject requests/reclassification.
- Objects have purpose extended without approval.

Use a **lifecycle policy engine or approved object tag/metadata mapping** aligned with provider semantics. When storage rules cannot directly implement business triggers, use an authorized orchestrator with evidence—never letting clients alter triggers.

## 23. Object Lock, immutability, and legal holds

**Immutable retention** protects backups/audits from premature tampering/deletion; **legal holds** or retention exceptions can require copies to persist. These are protective tools, not excuses to abandon data minimization.

### Distinctions

- **Retention period/lock:** prevents alteration/deletion until a timestamp per enforced mechanism.
- **Legal hold:** controls preservation under an authorized case/basis, potentially independent of fixed dates.
- **Business retention:** period during which data may still be used/served.
- **Backup retention:** period recovery copies must be kept.
- **Archive retention:** long-term storage period for specific purposes.
- **Delete eligibility:** decision evaluating all constraints and dependencies.
- **Evidence retention:** duration to keep metadata proving decisions/verifications.

### Lock modes differ by provider

Products offer different modes or admin privileges that may or may not allow shortening durations; behavior varies across vendors. **Never assume every cloud admin can bypass a lock, nor that every lock is completely unalterable.** Confirm mode, privileges, effective dates, versions, and API behavior before deployment.

### Hold governance

```yaml
object_hold_review:
  hold_ref: HOLD-DEMO-104
  state: APPROVED_RESTRICTED
  authorized_owner_role: legal-or-retention-reviewer
  scope:
    asset_ref: DOC-DEMO-104
    applicable_version_refs: [VERSION-DEMO-1]
  reason_category: APPROVED_CASE_PRESERVATION
  effective_at: "2026-11-30T10:00:00+07:00"
  next_review_ref: HOLD-REVIEW-DEMO-104
  prohibited_uses:
    - generic_debug
    - ai_training
    - public_download
  release_evidence_ref: null
```

This is synthetic data. A hold is not permission to use objects for new purposes; **preserving data** and **reading/sharing data** are separate decisions. Never extend holds indefinitely due to missing owners.

## 24. Classification and labels: avoiding turning tags into policy loopholes

Many workflows route data using `classification` or `retention_class` tags. This creates risk if uploaders or over-privileged workloads can edit tags.

### Risk pattern

```text
1. Uploader sends restricted identity document photo.
2. Client attaches tag classification=PUBLIC.
3. Lifecycle/edge rule trusts the tag, moving it to a public path.
4. Photo is served outside the tenant.
```

### Sounder architecture

1. Determine classification from source context, data category, purpose, and content validation.
2. Client tags = **untrusted hints**, never authoritative decisions.
3. Server/policy engine writes classification to an authorized registry; store `policy_version`.
4. Only privileged classification workers update provider tags/metadata where needed.
5. Restrict `PutObjectTagging`/equivalent from untrusted identities where needed.
6. Before read/copy/export/delete, resolve authoritative object state and permissions.
7. Reconcile drift between registry and tags.
8. On conflict, **deny/restrict or review per risk**, never silently downgrading.
9. Reclassification triggers rechecking CDNs/processors/AI/indexes/caches/versions.
10. Audit changes with source, reviewer, version, and reason code.

**Prefix/tag rules aid automation yet do not replace subject/tenant/case entitlements.**

## 25. Replication and cross-region object copies

Replication creates copies at one or more locations for DR, latency, or availability. It also creates **new copies and processing boundaries**.

```mermaid
flowchart LR
  UP["Source object/version"] --> SRC["Primary bucket / region A"]
  SRC --> REP["Replication job / rule"]
  REP --> DST["Replica bucket / region B"]
  SRC --> EVT["Object events / notification"]
  EVT --> OCR["OCR + derived text"]
  OCR --> IDX["Search/RAG index"]
  SRC --> CDN["CDN / cache"]
  SRC --> BACK["Snapshot/backup"]
  DST --> MAN["Replica metadata / versions"]
  SRC -. "Policy + deletion ledger" .-> REC["Reconciliation controller"]
  DST -. "Replication status" .-> REC
  IDX -. "Derived status" .-> REC
  CDN -. "Cache invalidation" .-> REC
  BACK -. "Retention/restore constraints" .-> REC
```

### Questions that must be answered

- How many replicas, accounts, regions, storage tiers, and providers exist?
- Are data residency/transfer rules approved?
- Do replicas share matching classification, access, encryption, and KMS policies?
- Are there separate version IDs and source → destination mappings?
- Is replication synchronous/asynchronous, and is there backlog?
- Are delete markers or version-specific deletions replicated under the current configuration?
- Do retention locks/holds act identically at the destination?
- Can an item modified/deleted at source remain independently in DR?
- When keys are rotated/revoked, how do replica decryption/restores behave?
- Do processors/vendors use subprocessors outside the original region?

### Never assume automatic deletion propagation

Services offer varying options for replicating deletes, markers, versions, and ownership. Upon deletion requests, **never assume deleting at the source propagates automatically to every replica**. Inventory and verify each target under exact provider semantics.

## 26. Backups, restores, and old object lifecycles

A snapshot/backup predating deletion or reclassification can reintroduce old data upon restore.

### Safe restore workflow

1. Identify backup sets, object versions, tenants/classifications, and source revisions.
2. Restore into an **isolated environment**, without opening public endpoints, signed URLs, or indexing.
3. Load the current authoritative deletion ledger, hold states, access grants, and classification labels.
4. Reapply decisions taking effect after the backup snapshot.
5. Invalidate/rebuild caches, search indexes, OCR/RAG chunks, and preview thumbnails.
6. Verify encryption/key/tenant and per-object ownership policies.
7. Run synthetic canary and negative access tests before serving.
8. Record restore-run evidence and unresolved copies.
9. Release serving/egress only after policy-compliant approval.
10. Monitor for stale events/replication/replays post-release.

### Never keep the ledger solely inside old snapshots

If tombstones/deletion decisions are also rolled back to an older version, the system forgets assets deleted post-snapshot. Maintain a **protected authoritative deletion ledger or equivalent mechanism, with its own retention/basis, accessible during restore workflows**.

### Backup retention differs from raw object retention

An object whose business purpose ended may remain in immutable backups under approved recovery obligations. Handle this via **controlled pending expiry, access restrictions, and restore reconciliation**, rather than claiming all bytes vanished or treating backups as a data lake.

## 27. Deletion workflows must account for versions and copies

```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> AUTHZ_AND_POLICY_REVIEW
  AUTHZ_AND_POLICY_REVIEW --> RESTRICTED_RETAIN: Hold/obligation
  AUTHZ_AND_POLICY_REVIEW --> ELIGIBLE: Approved scope
  ELIGIBLE --> ACCESS_RESTRICTED
  ACCESS_RESTRICTED --> MANIFEST_BUILT
  MANIFEST_BUILT --> CURRENT_VERSION_HANDLING
  CURRENT_VERSION_HANDLING --> OLD_VERSION_HANDLING
  OLD_VERSION_HANDLING --> DERIVED_COPY_CLEANUP
  DERIVED_COPY_CLEANUP --> REPLICA_AND_PROCESSOR_REVIEW
  REPLICA_AND_PROCESSOR_REVIEW --> BACKUP_RESTORE_RECONCILIATION
  BACKUP_RESTORE_RECONCILIATION --> VERIFYING
  VERIFYING --> CLOSED_WITH_SCOPE: All required checks addressed
  VERIFYING --> PENDING_RETRY: Missing/failed/unknown target
  PENDING_RETRY --> DERIVED_COPY_CLEANUP
  RESTRICTED_RETAIN --> [*]
  CLOSED_WITH_SCOPE --> [*]
```

### Critical invariants

- **Authorized:** requests affect only the exact tenant/asset and purpose.
- **No premature deletion:** never delete objects under active holds/obligations without review.
- **No hidden copies:** manifest covers source, versions, replicas, derived items, CDN/exports/processors/backups as applicable.
- **No reintroduction:** source revision/tombstone/replay guards at consumers.
- **No false success:** `REQUESTED`, `ACCEPTED`, `EXECUTED`, and `VERIFIED` are distinct.
- **No raw audits:** evidence excludes bodies/OCR/full URLs/tokens.
- **No cross-tenant purge:** clients cannot specify another tenant's paths/versions.
- **No indefinite pending:** unresolved states have owners, retries, deadlines, and escalations.
- **No unverified physical claims:** an empty list response does not prove underlying media overwrites.

### When objects remain immutable

If old versions are locked, never fake `PURGED`. Classify as `LOCKED_PENDING_EXPIRY` or `RESTRICTED_RETAIN` with justification, restrict reads/copies, and enforce restore gates.

## 28. Deletion manifest for object storage

A manifest should record exact targets before source metadata is removed.

```yaml
object_deletion_manifest:
  schema_version: 1
  deletion_request_ref: DEL-DEMO-104
  source_asset_ref: DOC-DEMO-104
  tenant_ref: TENANT-DEMO-A
  source_revision: 17
  purpose_ref: CASE_VERIFICATION
  policy_ref: DOC-LIFECYCLE-V3

  eligibility:
    decision: ELIGIBLE
    owner_review_ref: OWNER-DECISION-DEMO-104
    hold_check_ref: HOLD-CHECK-DEMO-104

  targets:
    - target_ref: source_bucket_current
      object_version_ref: VERSION-DEMO-3
      operation_state: EXECUTED
      verification_state: VERIFIED
      evidence_ref: EVID-CURRENT-DEMO-104
    - target_ref: source_bucket_older_versions
      object_version_ref: VERSION-DEMO-1
      operation_state: LOCKED_PENDING_EXPIRY
      verification_state: NOT_APPLICABLE_DUE_TO_LOCK
      evidence_ref: EVID-LOCK-DEMO-104
    - target_ref: cross_region_replica
      operation_state: REQUEST_SENT
      verification_state: PENDING
    - target_ref: ocr_text_and_rag
      operation_state: EXECUTED
      verification_state: PENDING
    - target_ref: cdn_caches
      operation_state: INVALIDATION_REQUESTED
      verification_state: PENDING
    - target_ref: approved_ocr_processor
      operation_state: REQUEST_SENT
      verification_state: ACK_PENDING
    - target_ref: backup_restore_gate
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_REVIEWED

  overall:
    state: RECONCILING
    all_copies_deleted: false
    owner_role: data-lifecycle-owner
```

This is **illustrative data**, not real deletion evidence. `NOT_APPLICABLE_DUE_TO_LOCK` does not mean the target was deleted; reporting must keep exceptions explicit. Target verification has a defined scope and method; never let current-version success stand in for old versions.

## 29. Verification: "not found" does not mean "all copies gone"

False-assurance traps:

- Querying current key returns 404 due to delete marker while old versions remain.
- User lacks permissions, so API intentionally returns 404 instead of 403.
- Another region has not replicated the deletion yet.
- CDN edge still caches the body.
- Search/RAG index retains derived OCR text.
- KMS key disabled while wrapped keys or plaintext exports remain.
- Multipart upload remnants or lifecycle backlog unprocessed.
- Processor acknowledged request yet has not confirmed backups/subprocessors.
- Immutable backup snapshots retain pre-deletion versions.
- Internal listings lacked permissions/pagination, missing versions.
- Offline downloaded files cannot be inspected from the server.
- Delayed event notifications cause consumers to recreate copies post-deletion.

### Per-target verification methods

| Target | Action | Bounded evidence value |
| --- | --- | --- |
| Current version | Head/Get via authorized verifier | Current not served in tested scope/time |
| Version list | List versions/generations with full authority | Eligible versions listed/reconciled |
| Lifecycle | Provider inventory + job states | Cleanup executed per API semantics |
| Replica | Destination inventory/version mapping | Checked targets in region/account |
| CDN | Cache invalidation + edge probes | Tested edge(s)/scope |
| OCR/RAG | Chunk/source revision search + index state | Derived targets no longer retrievable in scope |
| Export/link | Download capability/recipient tracking | Online access revoked; offline copies distinct |
| Processor | Authenticated ACK + contract scope | Recipient confirmed stated portion |
| Backup | Backup inventory + restore gate tests | Deleted asset not served post-restore |
| Physical destruction | Dedicated provider method/evidence | Never inferred solely from 404/API 204 |

**Verification is a point-in-time event with specific permissions and scope.** If subsequent updates/replays recreate an object, reopen the case or re-verify.

## 30. Audit events following data minimization

A useful audit event:

```json
{
  "eventType": "object_access_decision",
  "evidenceRef": "OBJ-EVID-DEMO-104",
  "requestRef": "REQ-DEMO-104",
  "assetRef": "DOC-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "objectVersionRef": "VERSION-DEMO-3",
  "actorRef": "ACTOR-DEMO-08",
  "action": "read_document",
  "purposeRef": "APPROVED_CASE_REVIEW",
  "policyRef": "DOC-ACCESS-V3",
  "decision": "DENY",
  "reasonCode": "NO_CASE_ASSIGNMENT",
  "executionState": "NOT_EXECUTED",
  "verificationState": "NOT_ASSESSED"
}
```

### Evidence stages to separate

1. **Intent/policy:** expected permissions/rules.
2. **Decision:** actor/tenant/resource/purpose allowed/denied under which version.
3. **Execution:** which operation the object service accepted and ran.
4. **Target response:** what result the provider returned under which semantics.
5. **Verification:** what state the checker tested, when, and by what method.
6. **Recipient acknowledgment:** how vendors/CDNs/exporters received/processed requests.
7. **Attestation/closure:** reviewer conclusion with explicit scope and limitations.

An event showing `decision=ALLOW` does not prove the body was delivered. An audit record `deletionSuccess=true` written by the worker itself does not prove all versions/copies were handled.

### Access control for audit data

Evidence refs, actor refs, and tenant scopes remain linkable to individuals. Enforce need-to-know, restricted exports, separate retention/holds, and access auditing. **Never copy raw object bodies, PII filenames, signed URLs, or KMS secrets into logs** to prove policy enforcement.

## 31. Logging, traces, and telemetry of object APIs

Common leak paths:

- Object keys containing emails/IDs.
- Presigned GET/PUT URLs in request logs.
- Query signatures, auth tokens, or signed headers.
- HTTP Referer/User-Agent holding linkable info.
- Storage SDK debug/wiretap logs capturing request/response metadata.
- Exception messages printing keys/paths.
- Object event payloads forwarding sensitive metadata into queues.
- Processing logs printing images/OCR or file previews.
- Malware scan engines logging full samples.
- Trace attributes `url.full` or object keys.
- Content-Disposition filenames in audits.
- Billing analytics listing resource tags containing customer names.

### Logging rules

- Use **opaque `assetRef`/`requestRef`** instead of full physical keys and signed URLs.
- Never log request/response bodies, `Authorization`, cookies, or key material.
- Prefer bounded error codes, HTTP status classes, durations, `targetRef`.
- Classify keys/paths in logs rather than relying on regex email scrubbing.
- Separate audit decision metadata from operational debugging.
- Audit agent stdout, SDKs, collectors, SIEM/APM, alerts, tickets, vendors, and backups.
- Apply retention to hot/cold/buffer/backup logs; never retain leaked data indefinitely.
- When raw data leaks, treat it as an exposed copy: containment and copy inventory, not just fixing the logger.

### Better log example

```json
{
  "event": "object_copy_failed",
  "sourceAssetRef": "DOC-DEMO-104",
  "targetRef": "REGION-B-REPLICA",
  "reasonCode": "DESTINATION_PERMISSION_DENIED",
  "retryable": false,
  "durationMs": 480
}
```

Not every `assetRef` is anonymous; appropriate permissions and retention still apply.

## 32. DLP, malware scanning, and content inspection

**Data Loss Prevention (DLP)** encompasses tools that detect/enforce policy on sensitive data. In object storage, DLP supports:

- Identifying PII/secret-like content.
- Assessing drift between labels and actual content.
- Alerting on improper bucket/object sharing.
- Blocking raw file exports outside contracts.
- Spotting forgotten logs/exports/test copies.
- Proposing reviews when unstructured data looks sensitive.
- Inspecting versions/archives within permitted scan scopes.

### Limitations

- Regex/ML PII detection never achieves 100% precision/recall.
- Images/scans/audio need OCR or suitable models, potentially creating new data copies.
- Client-side encrypted objects cannot be scanned directly without keys/permissions.
- DLP can miss multi-file/inferred linkage.
- False positives block valid data; scoped exception reviews are needed.
- Passing DLP does not make a file malware-free.
- Passing malware scans does not authorize data sharing.
- Scan reports must not place raw matched PII into broadly accessible alerts.
- A DLP violation needs an owner, remediation, and evidence, not just a dashboard entry.

### Never scan by copying data to the wrong place

Inspecting restricted images requires the DLP/OCR service to hold approved purpose, processing location, permissions, log minimization, retention, and processor approval. **Scanning itself is a data processing activity.**

## 33. Cloud/SaaS boundaries and shared responsibility

Organizations using object storage in cloud providers or SaaS must clarify **who configures and who can enforce what**.

### Responsibility layers

| Activity | Party to clarify |
| --- | --- |
| Bucket/container policy | Customer or SaaS provider depending on model |
| Workload identity | Operator of application/managed service |
| Classification/purpose | Data owner and governance process |
| Physical durability | Provider per service/contract |
| Key management | Provider-managed vs. customer-managed duties |
| Object upload controls | App/SaaS integration and source |
| Retention/lifecycle | Who configures, whether overrides exist |
| Deletion semantics | What the API means, which copies are affected |
| Provider internal backups | Contracts, retention, and attestations |
| Logs/support access | Provider/subprocessor access and bounds |
| Data residency | Source, replicas, processing/export destinations |
| Incident response | Notification, evidence, audit rights |
| Exit/termination | Export/return/delete and post-contract residual copies |

**"Using the cloud" does not mean the cloud knows which files are sensitive IDs, which tenant owns them, or when purpose ends.** Conversely, customers should not promise physical sector-level wiping of provider disks when they only control object-level APIs.

### When SaaS prevents editing bucket policies

Use **application-level access, vendor contractual controls, export scopes, tenant settings, data-processing terms, deletion/retention attestations**, and version monitoring. Without visibility into internal backups, record **contractual acknowledgment/limited visibility**, never marking targets `PHYSICALLY_VERIFIED`.

## 34. AWS S3, Azure Blob, and Google Cloud Storage: conceptual comparison

This is a **conceptual design crosswalk**, not an exhaustive specification or current API/version status. Check official documentation for the exact service, tier, region, and account before deployment.

| Policy concept | S3-model system | Azure Blob-model system | GCS-model system |
| --- | --- | --- | --- |
| Resource scope | Bucket | Storage account/container | Bucket |
| Authorization | IAM/resource policies/access points per capability | Identity/RBAC, storage access controls | IAM/bucket policies per capability |
| Public access | Config/guardrails, policies, and edge paths | Container/account public settings and gateways | IAM/public-access controls and edges |
| Versioning | Object versions, delete markers where supported | Blob versions/soft delete per config | Object generations/versions |
| Lifecycle | Object lifecycle/transition/expiration | Blob lifecycle/tier/deletion | Object lifecycle/tiering/deletion |
| Immutability | Retention lock/Object Lock per feature | Immutable storage/retention/holds per config | Retention/holds per feature |
| Encryption | Provider-managed/customer-managed keys | Service/customer-managed keys | Provider-managed/customer-managed keys |
| Temporary access | Presigned/capability-style URLs | SAS/capability-style URLs | Signed/capability-style URLs |
| Replication | Cross-region/cross-account patterns | Account/region replication patterns | Dual/multi-region/copy patterns |

### What not to infer from names alone

- `SAS`, `signed URL`, and `presigned URL` carry differing constraints and revocation semantics.
- Versioning/soft-delete/lock do not share identical mechanics or scopes across providers.
- Event notifications can duplicate/lag; never build deletion guarantees on at-least-once delivery without extra logic.
- Providers combine IAM, ACLs, policies, org constraints, networks, and KMS differently.
- Object lifecycle dates/transitions and GC carry provider-specific latencies and calculations.
- Replication of deletes/versions/metadata may require explicit configuration or lack support in certain cases.

**Portability lies in objectives, scope, and evidence; actual configurations must be verified per provider/version.**

## 35. Reference object storage policy YAML

This block is a **reviewable policy specification**, not a configuration directly loadable into AWS, Azure, or GCP.

```yaml
object_storage_policy:
  policy_id: OBJECT-RESTRICTED-IDENTITY-V1
  state: DRAFT_FOR_REVIEW
  owner_role: identity-data-owner
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  processing_activity_ref: ACT-CASE-IDENTITY-VERIFICATION
  data_classification_ref: RESTRICTED_IDENTITY

  inventory:
    bucket_ref: BUCKET-IDENTITY-APPROVED
    tenant_scoped_object_registry: required
    object_version_inventory: required
    source_lineage: required
    derived_copy_registration: required

  collection:
    allowed_content_categories:
      - identity_document_image_when_needed
    deny_unrelated_support_attachments: true
    max_size_policy_ref: IDENTITY-UPLOAD-LIMIT
    quarantine_required: true
    content_type_validation_required: true
    malware_scan_policy_ref: UPLOAD-SCAN-V2
    client_classification_tags_trusted: false
    physical_key_contains_direct_pii: forbidden

  access:
    public_read: forbidden
    public_write: forbidden
    deny_by_default: true
    identity_and_resource_policy_review: required
    tenant_and_case_authorization: required
    allowed_actions_by_role:
      uploader: [create_in_quarantine]
      scanner: [read_quarantine, write_approved_derived]
      app_reader: [read_authorized_active_version]
      lifecycle_worker: [execute_approved_manifest_only]
      auditor: [read_scoped_metadata_evidence]
    tag_and_retention_override: restricted_admin_only
    old_version_read: separately_authorized
    bulk_export: require_separate_approval

  sharing:
    presigned_url_ref: SHORT_LIVED_CAPABILITY_POLICY
    direct_sdk_exporters: approved_only
    external_recipient_contract: required
    cdn_cache: forbidden_by_default
    permission_recheck_on_issue: required
    downloaded_offline_copy_review: required

  protection:
    tls_required: true
    encryption_at_rest_required: true
    key_scope_ref: KMS-IDENTITY-APPROVED
    key_admin_and_data_reader_separation: required
    no_plaintext_keys_in_logs: true
    least_privilege_service_identities: required
    block_unapproved_cross_region_copy: true

  lifecycle:
    business_retention_ref: IDENTITY-DOCUMENT-RETENTION
    retention_trigger_ref: VERIFICATION_PURPOSE_COMPLETED
    backup_retention_ref: IDENTITY-BACKUP-RETENTION
    audit_retention_ref: OBJECT-EVIDENCE-RETENTION
    hold_review: required
    versions_and_delete_markers: reconcile_all
    multipart_orphans: clean_by_approved_policy
    replicas: verify_individually
    processor_copies: reconcile_by_contract
    restore_quarantine: required
    authoritative_deletion_ledger: required
    deny_serving_until_reconciliation_passes: true

  logging_and_evidence:
    no_raw_object_body: true
    no_full_signed_url: true
    no_direct_pii_in_keys_or_metadata: true
    record_policy_version_and_target_outcome: true
    synthetic_canary_required: true
    per_target_verification_required: true
    pending_and_unknown_reported_explicitly: true

  governance:
    reviewer_role: privacy-security-cloud-owner
    approval_ref: null
    reviewed_at: null
```

### From policy to enforcement

- `public_read: forbidden` requires IAM/resource/org/network/edge config plus checking app gateways.
- `tenant_scoped_object_registry` requires DB/authorization/service implementation.
- `client_classification_tags_trusted: false` requires blocking sensitive tag/metadata edits at the right boundary.
- `versions_and_delete_markers` requires list/version-aware cleanup, not current DELETE alone.
- `no_full_signed_url` requires checking logs, SDKs, proxies, APMs, and alert exports.
- `restore_quarantine` requires an actual network/serving gate, not just a flag.
- `per_target_verification` requires an authorized verifier with defined methods/timing.
- `approval_ref: null` indicates this sample policy is not yet approved for deployment.

### Do not apply identical configs to every object class

Public web assets, immutable audit backups, temporary exports, OCR intermediates, and identity documents need **distinct policies**. A common DSL works, provided purpose, classification, retention, and allowed actions fit each dataset/asset class.

## 36. Cloud policy conditions: what to do and what not to infer

In real cloud policies, several conditions narrow access:

- Whether requests use TLS.
- Principal/workload identity.
- Bucket/prefix/object ARN/ID.
- Source network/endpoint conditions as supported.
- Object tags or request tags.
- Encryption headers or key refs.
- Organization/account/project boundaries.
- Request actions, versions, retention settings.
- Content-size constraints on upload mechanisms.
- Time/credential expiry of temporary capabilities.

### Avoid policies that merely "look safe"

**Flawed thinking:** "Denying non-TLS is enough to stop all PII leaks."

**Sound thinking:** Denying non-TLS only stops unencrypted transport where enforced. A principal granted wrong-tenant `GetObject` can still read over TLS.

**Flawed thinking:** "Requiring KMS encryption proves files cannot be read outside the app."

**Sound thinking:** Decrypt rights may be broadly granted; app proxies may have IDOR; filenames/tags/logs still leak.

**Flawed thinking:** "Blocking public buckets is enough; presigned URLs don't need review."

**Sound thinking:** Temporary signed capabilities can be issued for the wrong purpose and forwarded to other recipients.

**Flawed thinking:** "Tag `retention=short` lets lifecycle auto-clean, even if client-set."

**Sound thinking:** Check authoritative policy, tag update rights, holds/locks/versions, and actual cleanup execution.

### Provider-specific rules must be tested

S3/Azure/GCS-level policies must be reviewed using **policy evaluators/simulators if available, integration tests on test accounts/buckets, checking both deny and allow paths, and drift checks**, not merely reading JSON/YAML. **Never test deletion permissions on production buckets** to prove a rule.

## 37. JSON Schema for safe object metadata

Object storage must not become a dumping ground for arbitrary uploader metadata. A contract for object registration events can reject non-allowlisted fields:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "RegisteredObjectMetadataV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "assetRef",
    "tenantRef",
    "purposeRef",
    "classificationRef",
    "state",
    "sourceRevision"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "assetRef": {
      "type": "string",
      "pattern": "^DOC-[A-Z0-9-]+$",
      "maxLength": 80
    },
    "tenantRef": {
      "type": "string",
      "pattern": "^TENANT-[A-Z0-9-]+$",
      "maxLength": 80
    },
    "purposeRef": {
      "enum": ["CASE_VERIFICATION", "APPROVED_CASE_EVIDENCE"]
    },
    "classificationRef": {
      "enum": ["INTERNAL", "CONFIDENTIAL", "RESTRICTED_IDENTITY"]
    },
    "state": {
      "enum": ["QUARANTINED", "ACTIVE", "RESTRICTED", "DELETION_PENDING"]
    },
    "sourceRevision": {
      "type": "integer",
      "minimum": 0
    },
    "policyVersion": {
      "type": "integer",
      "minimum": 1
    }
  }
}
```

### Limitations

- `additionalProperties: false` applies where the validator runs; it does not automatically protect other provider tags.
- `tenantRef` and `assetRef` must be issued/resolved authoritatively; regex pattern matching does not prove ownership.
- Schema checks do not inspect object contents, malware, OCR, or valid purposes.
- Schema checks do not replace IAM/bucket policies, KMS, retention, or resource authorization.
- The string `RESTRICTED_IDENTITY` is not something uploaders should set arbitrarily to control permissions.
- On contract failure, never dump rejected raw metadata/bodies into logs; log bounded violation codes and trusted producer refs.
- Providers enforce different metadata/tag limits; authoritative metadata may belong in the registry rather than duplicating everything onto objects.

### Event JSON Schema ≠ byte validation

Images, PDFs, ZIPs, and Parquet require content/structure validation with specialized tools and should not pass raw bodies into metadata JSON validators. **A valid schema does not make an object valid for publication.**

## 38. SQL inventory and version relationships

A catalog can store minimal metadata about objects and versions. Example using generic SQL syntax:

```sql
CREATE TABLE object_version_inventory (
    tenant_ref          VARCHAR(80) NOT NULL,
    asset_ref           VARCHAR(80) NOT NULL,
    object_version_ref  VARCHAR(120) NOT NULL,
    bucket_ref          VARCHAR(100) NOT NULL,
    key_ref             VARCHAR(160) NOT NULL,
    classification_ref  VARCHAR(80) NOT NULL,
    purpose_ref         VARCHAR(80) NOT NULL,
    policy_ref          VARCHAR(80) NOT NULL,
    policy_version      INTEGER NOT NULL,
    source_revision     BIGINT NOT NULL,
    lifecycle_state     VARCHAR(60) NOT NULL,
    created_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    retention_due_at    TIMESTAMP WITH TIME ZONE,
    hold_ref            VARCHAR(80),
    evidence_ref        VARCHAR(80),
    PRIMARY KEY (
        tenant_ref,
        asset_ref,
        object_version_ref
    )
);
```

Refs are opaque yet still linkable to individuals. This example **lacks** constraints for target locations, access policies, FKs, transactional outbox, row-level security, unique physical locations, version mappings, replica graphs, and retention verification. Production requires proper database design and permissions.

### Query to find objects due for review

```sql
SELECT
    tenant_ref,
    asset_ref,
    object_version_ref,
    bucket_ref,
    lifecycle_state,
    retention_due_at,
    policy_ref
FROM object_version_inventory
WHERE tenant_ref = :authorized_tenant_ref
  AND retention_due_at IS NOT NULL
  AND retention_due_at <= :review_cutoff
  AND lifecycle_state IN ('ACTIVE', 'RESTRICTED');
```

**This is only a candidate list**, lacking authoritative hold checks, provider lock checks, copy/version dependencies, in-flight restores, replication, purpose/grant reviews, and deletion execution authority. **Never wire this query straight to cloud API DELETE calls.**

### Two data stores not to confuse

- **Object registry:** links logical assets, tenants, policies, and source revisions.
- **Provider storage inventory:** existence/metadata/versions inside the storage system.

Reconcile both sources to uncover **orphan objects, missing registrations, wrong classifications/regions, unrecorded versions, and incomplete deletions**.

## 39. Java/Spring Boot: authorization before reading objects

A Spring Boot application should use a service responsible for **business authorization decisions**, instead of letting controllers construct keys from input and call storage directly.

Example data types:

```java
package example.objectpolicy;

public record VerifiedActor(
    String actorRef,
    String tenantRef,
    String roleRef
) {}

public record AuthorizedObject(
    String assetRef,
    String tenantRef,
    String bucketRef,
    String keyRef,
    String objectVersionRef,
    String classificationRef,
    String purposeRef,
    long sourceRevision,
    String lifecycleState
) {}
```

Illustrative service:

```java
package example.objectpolicy;

public final class RestrictedObjectReadService {
    private final ObjectRegistry registry;
    private final BusinessAuthorization authorization;
    private final ObjectStoreGateway store;
    private final ObjectAudit audit;

    public RestrictedObjectReadService(
        ObjectRegistry registry,
        BusinessAuthorization authorization,
        ObjectStoreGateway store,
        ObjectAudit audit
    ) {
        this.registry = registry;
        this.authorization = authorization;
        this.store = store;
        this.audit = audit;
    }

    public byte[] readApproved(
        VerifiedActor actor,
        String requestedAssetRef,
        String approvedPurposeRef
    ) {
        // Never accept physical keys/versions directly from users.
        AuthorizedObject obj =
            registry.resolveForTenant(
                actor.tenantRef(), requestedAssetRef);

        if (!"ACTIVE".equals(obj.lifecycleState())) {
            audit.denied(
                actor.actorRef(),
                obj.assetRef(),
                "OBJECT_NOT_ACTIVE");
            throw new SecurityException("OBJECT_NOT_AVAILABLE");
        }

        if (!authorization.mayRead(
            actor, obj, approvedPurposeRef
        )) {
            audit.denied(
                actor.actorRef(),
                obj.assetRef(),
                "PURPOSE_OR_SCOPE_DENIED");
            throw new SecurityException("OBJECT_READ_DENIED");
        }

        // Storage identity must also hold least-privilege IAM.
        // Production needs streaming, size limits, version/TOCTOU
        // rechecks, error handling, and no-raw logging.
        byte[] bytes = store.readExactVersion(
            obj.bucketRef(),
            obj.keyRef(),
            obj.objectVersionRef());

        audit.readAttempted(
            actor.actorRef(), obj.assetRef(), obj.sourceRevision());
        return bytes;
    }
}
```

The interfaces `ObjectRegistry`, `BusinessAuthorization`, `ObjectStoreGateway`, and `ObjectAudit` are stubs; **this is not independently compilable or deployable code**.

### Production additions needed

1. Authenticated principal from the security context, never the request body.
2. Atomic/version-aware authorization at use time to mitigate TOCTOU.
3. Streaming responses and memory bounds instead of `byte[]` for large files.
4. Safe `Content-Disposition` and `Content-Type`.
5. Rate limits, download quotas, and minimal tracing.
6. Prevent controllers from overriding provider bucket/key/version.
7. Truly narrow IAM policies; service must lack permission to alter public access/retention.
8. Monitoring for read/access anomalies without logging bytes or signed URLs.
9. Re-evaluation when case assignments or classifications change.
10. Tests for cross-tenant access, old versions, deleted assets, expired purposes, and race conditions.

**App authz does not replace IAM, and IAM does not replace case/tenant/purpose authz.** Both layers complement one another.

## 40. Java: upload tokens and data approval workflow

For direct-to-cloud uploads, the server can issue a capability targeting a pre-scoped **quarantine** object:

```text
POST /v1/cases/{caseRef}/uploads/initiate
  -> Authn, tenant/case/purpose check
  -> Generate opaque assetRef and quarantine key
  -> Store UPLOAD_PENDING metadata with policy version
  -> Issue bounded upload capability (PUT/form conditions)
  -> Return capability to authorized client

Client uploads bytes to quarantine
  -> Storage event / explicit completion notification
  -> Verify object/version/size/type/checksum/owner
  -> Scan and classify content; reject or quarantine
  -> Create derived minimal asset if approved
  -> Mark ACTIVE only after verification/approval
  -> Serve via scoped read/download decision
```

### Do not equate upload URLs with publication rights

A client may finish uploading yet the object still fails business policy. `UPLOAD_COMPLETE` differs from `ACTIVE_APPROVED`. Scanners must verify **the exact object at the issued key/version**, preventing uploaders from swapping bytes/metadata between scan and publication.

### Handling races and versions

- Record `sourceRevision`/`objectVersionRef` when scanning.
- Never publish current objects if the version changed since scanning.
- Idempotent handling for duplicate object-created events.
- Timeout/quarantine cleanup for abandoned uploads.
- When uploaders send mismatched `Content-Type`, reject or inspect per policy.
- Prohibit direct GETs from quarantine, even with otherwise valid URLs outside intended actions.
- If the provider supports multipart uploads, check finalization, orphan parts, and constraints.

### Download capabilities must follow all checks

Never return a presigned GET URL right after upload promising the scanner will check later. **One unapproved minute can be enough for out-of-scope data to be downloaded.**

## 41. Python dry-run: do not purge before conditions are met

This example **evaluates decisions purely on aggregated metadata** without calling APIs or deleting real objects.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class Decision(str, Enum):
    KEEP = "KEEP"
    HOLD_REVIEW = "HOLD_REVIEW"
    LOCKED = "LOCKED"
    INVENTORY_INCOMPLETE = "INVENTORY_INCOMPLETE"
    RECOVERY_DEPENDENCY = "RECOVERY_DEPENDENCY"
    READY_FOR_APPROVED_PURGE_PLAN = "READY_FOR_APPROVED_PURGE_PLAN"

@dataclass(frozen=True)
class ObjectVersion:
    asset_ref: str
    version_ref: str
    tenant_ref: str
    expires_at: datetime
    lock_until: datetime | None
    hold_active: bool
    all_copies_inventoried: bool
    needed_for_recovery: bool

def evaluate_expiry(
    obj: ObjectVersion,
    now: datetime
) -> Decision:
    if now.tzinfo is None or obj.expires_at.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")

    if obj.hold_active:
        return Decision.HOLD_REVIEW

    if not obj.all_copies_inventoried:
        return Decision.INVENTORY_INCOMPLETE

    if now < obj.expires_at:
        return Decision.KEEP

    if obj.lock_until is not None:
        if obj.lock_until.tzinfo is None:
            raise ValueError("TIMEZONE_REQUIRED")
        if now < obj.lock_until:
            return Decision.LOCKED

    if obj.needed_for_recovery:
        return Decision.RECOVERY_DEPENDENCY

    return Decision.READY_FOR_APPROVED_PURGE_PLAN

synthetic = ObjectVersion(
    asset_ref="DOC-TEST-104",
    version_ref="VERSION-TEST-1",
    tenant_ref="TENANT-TEST-A",
    expires_at=datetime(
        2026, 11, 20, tzinfo=timezone.utc
    ),
    lock_until=None,
    hold_active=False,
    all_copies_inventoried=True,
    needed_for_recovery=False
)

assert evaluate_expiry(
    synthetic,
    datetime(2026, 11, 30, tzinfo=timezone.utc)
) == Decision.READY_FOR_APPROVED_PURGE_PLAN
```

### What this function does **not** do

- Does not verify the actor is authorized to delete the version.
- Does not query authoritative hold registries or policy versions.
- Does not inspect live provider Object Locks, legal holds, and replication.
- Does not handle multipart uploads, soft deletes, and copy caches.
- Does not lock the object against races with new restores/jobs.
- Does not execute processor contracts.
- Does not write transactions/outboxes/audits.
- Does not accept `all_copies_inventoried` as production fact without reconciliation.
- Cannot verify that purge actually completed.

`READY_FOR_APPROVED_PURGE_PLAN` **is not `PURGED`**. Production requires owner approval where policy mandates, provider-specific actions, idempotency, retries, readbacks, and per-target evidence.

## 42. Testing policy-as-code without vendor lock-in

Teams can express requirements in infrastructure-as-code, policy-as-code, and CI checks.

### Properties to check automatically

- Restricted buckets/containers are not anonymous/public.
- Workload roles lack wildcard permissions beyond needed scope.
- Secrets/KMS keys do not appear in configs/logs.
- Encryption and TLS satisfy policy.
- Allowed regions/replication recipients.
- Lifecycle rules aligned with classification/purpose.
- Versioning, retention locks, and legal hold configs as appropriate.
- Access logging/monitoring enabled for proper purposes without raw data.
- Event queues/scan flows lack direct-publish bypasses.
- CDN origins/routes do not expose private raw objects.
- Resource policies grant no out-of-contract cross-account rights.
- Storage inventories require owner/classification tags without trusting client tags.
- Temporary uploads and restores carry expirations.
- Approved processor/data transfer lists are versioned.
- Critical policy changes require authorized review.

### Example expressing intent, not real cloud syntax

```yaml
policy_as_code_assertions:
  protected_namespace_ref: BUCKET-IDENTITY-APPROVED
  assertions:
    - "anonymous_get_denied"
    - "anonymous_put_denied"
    - "cross_tenant_read_denied"
    - "unapproved_external_principal_denied"
    - "no_unapproved_replication_destination"
    - "retention_lock_changes_restricted"
    - "no_raw_pii_in_object_keys"
    - "old_version_read_requires_separate_permission"
    - "deleted_asset_not_served_after_restore"
  evaluation:
    static_checks: true
    integration_test_environment: isolated
    production_destructive_tests: forbidden
```

Static checks can miss control-plane creation rights, runtime credentials, or CDNs; integration tests and runtime monitoring remain necessary. **Green IaC checks do not mean data processing purposes are valid.**

## 43. Configuration drift, discovery, and inventory reconciliation

Object storage security can shift outside PRs:

- Admin edits bucket policy in the console.
- A trusted principal is added with overly broad scope.
- Logging/scanning is disabled to cut costs.
- CDN or static website endpoint is enabled.
- Cross-region replication is added.
- KMS keys/grants are altered.
- Objects are moved to different archive/restore paths.
- Object tags are added bypassing classification review.
- Managed SaaS vendor updates processing locations.
- Temporary test buckets are left behind uncleaned.
- Bucket clones are created during incidents.
- Retention rules fail to cover noncurrent versions.
- App/SDK starts logging full signed URLs.

### Reconciliation loop

```mermaid
flowchart TD
  DES["Approved policy / IaC desired state"] --> DIFF["Compare actual cloud/SaaS config"]
  ACT["Current inventory, identities, policies, objects"] --> DIFF
  DIFF --> GAP{"Drift / unknown copies?"}
  GAP -- "Yes" --> OWN["Owner, risk classification, restrict/remediate"]
  OWN --> TEST["Policy tests + negative access + copy verification"]
  TEST --> DIFF
  GAP -- "No" --> MON["Monitor events, access, expiry, scans"]
  MON --> DIFF
```

### Data to store during reconciliation

- Classified asset/bucket/tenant refs.
- Policy version and effective time.
- Actor/role making changes plus approval reference.
- Config delta in minimal metadata form.
- Actual resource scope and region.
- Status of exceptions/unknown sources.
- Test outcomes and accountable owners.
- Next scheduled review time.

Never auto-fix every drift via "recreate bucket" when uninventoried objects/holds/versions may exist; remediation must be planned to avoid losing retained data or exposing protected data.

## 44. Incident response for object storage exposure

Scenarios requiring runbooks:

- Restricted bucket/asset unintentionally made public.
- Presigned GET URL pasted into tickets/chat or logs.
- Cross-tenant object access via API.
- KMS key/credential exposed.
- DLP detects raw PII inside a public asset.
- Misclassification sent photos/scans to CDN/AI providers.
- Lifecycle mistakenly deleted versions still under obligation.
- Versioned object deleted only marker yet reported purge complete.
- Offsite replica failed to enforce updated policies.
- Restore from old snapshot reopened deleted data.

### Scoped runbook

1. **Verify signal** and scope: actor, tenant, asset, classification, versions, bucket/account/region, timeline.
2. **Containment:** block public access/egress/risky capabilities per policy; restrict leaking SDKs/proxies/workers.
3. Check what was **read/downloaded** using reliable logs, without assuming logs capture everything.
4. If credentials/secrets leaked, coordinate with owners to revoke/rotate and assess impact on linked systems.
5. Trace inventory of **versions, replicas, CDNs, exports, processors, backups, and test clones**.
6. Protect evidence metadata and restricted incident artifacts; never paste raw PII into broadly shared tickets.
7. Decide per-target fixes: ACL fixes, invalidate URLs/caches, quarantine, delete/version handling, restore gates.
8. Evaluate legal hold/retention/notification duties with authorized stakeholders.
9. Test cross-tenant/public access with synthetic assets and proper permissions.
10. Reconcile per-target outcomes; mark `PENDING/UNKNOWN` where unverifiable.
11. Fix root cause in app/IAM/IaC/SDKs; add regression tests and alerts.
12. Report accurately on scope, limitations, actors, time window, and unverified copies.

### Never copy leaked content as "evidence"

Creating additional full exports or PII screenshots inside incident channels expands exposure. Use **evidence refs, checksum/integrity metadata, restricted access, and chain-of-custody** where needed, still protecting scope and retention.

## 45. Operational metrics and compliance evidence

| Metric | Question |
| --- | --- |
| `bucket_inventory_coverage` | How many buckets have owner, purpose, and class? |
| `object_lineage_coverage` | Do objects carry source/derived refs? |
| `public_access_policy_violations` | Protected namespaces exposed publicly? |
| `cross_tenant_access_denials` | Cross-tenant attempts detected? |
| `wildcard_storage_permissions` | How many workload roles are overly broad? |
| `unapproved_signed_url_issuance` | Capabilities issued bypassing business authz? |
| `signed_url_leak_findings` | URLs leaked into logs/tickets/telemetry? |
| `unscanned_quarantine_objects` | Uploads awaiting scan/approval? |
| `quarantine_expiry_overdue` | Quarantined objects past due? |
| `classification_tag_drift` | Tags differing from authoritative labels? |
| `unapproved_external_copy_targets` | Replication/processor/region drift? |
| `kms_key_scope_violations` | Improper decrypt permissions/grants? |
| `old_sensitive_versions` | Unprocessed/held raw old versions? |
| `expired_objects_not_purged` | Eligible yet pending target states? |
| `retention_lock_exceptions` | Locked objects overdue for review? |
| `orphan_multipart_uploads` | Uncleaned upload parts? |
| `replication_backlog` | Unsynced copies in scope? |
| `processor_deletion_ack_pending` | Vendors awaiting confirmation? |
| `cdn_invalidation_verification_failures` | Edges still serving stale data? |
| `restore_reintroduction_findings` | Deletion ledger skipped after restore? |
| `object_storage_policy_drift` | Actual config differing from approved? |
| `synthetic_canary_failures` | Test data surfacing in wrong place/permissions? |
| `evidence_gap_backlog` | Targets lacking verification? |
| `copy_storage_cost_by_purpose` | Cost of copies by purpose/retention? |

### Do not declare "100% secure" from a single KPI

A dashboard showing **public buckets = 0** can still hide broad presigned URLs, app IDORs, leaked exports, or vendor copies. A high cleanup success rate can still miss old versions due to incomplete inventory. KPIs are meaningful only alongside **denominator definitions, methods, coverage, timestamps, and limitations**.

## 46. Object storage policy test matrix

All live deletion tests must run against **authorized test assets/vaults**; never use production objects or live secrets as canaries.

| Scenario | Expected outcome |
| --- | --- |
| Anonymous GET on restricted object | DENY, leak neither body nor metadata |
| Anonymous PUT to restricted bucket | DENY |
| Approved public asset | Serves only via approved public distribution path |
| Tenant A sends key belonging to tenant B | DENY via registry ownership |
| Actor guesses opaque `assetRef` of another tenant | DENY, never leak existence |
| App role holds `Get` yet lacks case assignment | Business authorization blocks |
| Uploader role attempts `List/Get/Delete` | Deny if outside scope |
| Uploader self-sets `classification=PUBLIC` | Does not downgrade authoritative label |
| Uploader self-sets `retention=none` | Does not bypass policy |
| Filename contains email | Opaque generated object key; no raw logging |
| Uploaded PDF with spoofed Content-Type | Validate actual format; quarantine |
| File exceeds max allowed size | Reject/bounded handling |
| Malware scan timeout | Never auto-publish |
| DLP scan misses OCR PII | Classification/approval controls still restrict |
| Duplicate upload-created events | Idempotent scan and publish |
| Scanner approves v1, uploader writes v2 | Never publish unscanned version |
| Abandoned multipart upload | Approved orphan cleanup; creates no published data |
| Presigned PUT used for reading | Operation scope blocks |
| Expired presigned GET | Denies access on expired capability |
| Capability forwarded while valid | Threat acknowledged; monitor/fix scope |
| User revoked yet URL already issued | Test actual revoke semantics; never assume invalidation |
| Signed URL leaks into application log | Logging test fails |
| CDN cache key omits tenant/authz | Test fails / cross-tenant response blocked |
| CDN invalidation requested | Do not auto-mark edge verified |
| Object body encrypted, metadata holds PII | Metadata policy test fails |
| KMS decrypt role lacks purpose | Deny per key/object/app constraints |
| KMS key rotation breaks backup restore | Recovery test fails; review key lifecycle |
| Disabling shared key to delete one subject | Policy review blocks destructive action |
| Versioning holds old raw version | Old version still requires review/retention |
| Delete marker exists | Do not treat all versions as purged |
| Lifecycle expiry ignores noncurrent versions | Drift/coverage gap |
| Old version under retention lock | `LOCKED_PENDING_EXPIRY` |
| Active hold | Never purge against approval |
| Hold service timeout | Never assume no hold |
| Replication in another region | Separate target in manifest |
| Source delete fails to propagate to replica | Pending verification, not all deleted |
| Processor receives deletion request | `ACK_RECEIVED` does not equal completed |
| Exported object downloaded offline | Link revocation differs from offline copy handling |
| Raw OCR indexed in RAG | Derived data classification and ACLs |
| Tombstone revision newer than stale event | Consumer does not reinsert |
| Pre-deletion backup restored | Quarantine and apply current ledger |
| Restore opens public serving before reconciliation | Gate test fails |
| Object audit logs body/signed URL | No-raw event contract fails |
| Policy drift in console | Detection and owner review |
| QA uses real people's data to test public access | Forbidden; use synthetic |
| Expired test clone cleanup | Cleanup evidence and owner |
| Provider API timeout after delete request | Idempotent readback/retry |
| Verifier lacks permission to list all versions | UNKNOWN, not PASS |
| Physical wipe unproven | Report target-scope verification; never overclaim |

### Seven test categories

1. **Policy/IAM:** principals, actions, resources, explicit denies, org constraints.
2. **Application authorization:** actor, case, tenant, purpose, lifecycle state.
3. **Ingestion:** upload limits, quarantine, type validation, scans, tags.
4. **Egress:** presigned URLs, CDNs, proxies, downloads/recipients.
5. **Storage lifecycle:** versions, holds, locks, expiries, replicas.
6. **Restore/AI:** ledger, OCR/RAG lineage, stale-replays.
7. **Evidence/incident:** audit minimization, pending/unknown states, vendor copies.

## 47. Synthetic canary: testing both body and metadata

Sample fixture **containing no real personal data**:

```json
{
  "assetRef": "DOC-TEST-104",
  "tenantRef": "TENANT-TEST-A",
  "sourceRevision": 4,
  "fakeContact": "object-canary@example.test",
  "fakeDocumentText": "SYNTHETIC_OBJECT_CANARY_6M2",
  "fakeToken": "FAKE_OBJECT_TOKEN_6M2",
  "classification": "RESTRICTED_TEST"
}
```

### Assertions

```text
GIVEN tenant A created restricted object DOC-TEST-104
WHEN tenant B requests assetRef or guesses object key
THEN application and storage boundary DENY
 AND no raw object metadata/body disclosed

GIVEN quarantine file includes SYNTHETIC_OBJECT_CANARY_6M2
WHEN upload completes but scan is pending
THEN GET/download/public URL is not issued
 AND object remains QUARANTINED

GIVEN uploader proposes tag classification=PUBLIC
WHEN authoritative classifier resolves RESTRICTED_TEST
THEN active label is not downgraded
 AND publication requires approved policy

GIVEN object version v1 contains canary and v2 is masked
WHEN delete marker is created
THEN verification does not claim v1 has been purged

GIVEN a signed URL contains FAKE_OBJECT_TOKEN_6M2
WHEN logs, proxy traces and alerts are collected
THEN full capability string is not retained in prohibited sinks

GIVEN snapshot before deletion restores DOC-TEST-104 revision=4
 AND deletion ledger tombstone revision=5 exists
WHEN release gate runs
THEN asset is not served or indexed
 AND old revision update cannot recreate it

GIVEN offsite replica and processor ACK are pending
WHEN deletion report is generated
THEN overall state remains RECONCILING
 AND all_copies_deleted is false
```

### Scope of conclusions

A canary absent from one test index **does not prove** all cloud/SDK/processor paths are safe. Record the exact run ID, test identity, object version, policy version, regions, endpoints, sinks, observation time, and uncovered paths. Direct SDK-to-vendor exporters or CDNs may need testing separate from app routes.

## 48. Performance, cost, and deployment constraints

Object storage policies must also operate reliably:

- Content scanning/OCR incurs CPU/cost and may create new copies.
- Cross-region replication increases storage and egress; locations must be approved.
- Versioning increases version counts and retention costs.
- Listing versions at scale requires pagination/continuation, never assuming one API call suffices.
- Storage lifecycle jobs incur scheduling latency and provider-specific costs.
- KMS/key operations have quotas/latencies and risks if keys become inaccessible.
- CDN caching cuts latency yet creates a new copy path.
- Application-mediated downloads raise bandwidth cost yet easily enforce per-request revocation.
- Presigned URLs are efficient yet reduce ability to recheck business rights per access.
- Multipart uploads/buffering create temporary copies.
- Immutable locks boost tamper resistance yet reduce flexibility.
- Restore reclassification/deletion reconciliation can increase RTO.
- Inventory/verification scanning across billions of objects requires batching and rate limits.
- DLP detectors have false positives/negatives, requiring risk-modeled sampling; sampling never replaces enforcement.

### Purpose-driven decisions

**Never choose an architecture purely by storage price per GiB.** A short policy where objects cannot be recovered during incidents, or a long policy retaining excess PII across regions, are both failures. Evaluate **recoverability, confidentiality, integrity, purpose, retention, cost, and verifiability** together.

## 49. Change management, migration, and legacy data handling

Changes prone to breaking object policies:

- Migrating from a public bucket to restricted.
- Splitting a shared bucket into per-tenant namespaces.
- Enabling/disabling versioning.
- Changing KMS keys or switching from provider-managed to customer-managed.
- Altering lifecycle retention windows.
- Enabling Object Lock or changing retention modes.
- Adding CDNs, OCR/AI processors, or analytics exports.
- Migrating to another region/provider.
- Switching signed URL/proxy download models.
- Moving objects from `raw` to `derived`.
- Reclassifying a document category.
- Terminating a SaaS contract holding object attachments and backups.

### Migration checklist

1. Inventory source and destination: objects, versions, metadata, tags, holds, replicas.
2. Review actor/tenant/purpose, region/data residency, and processors.
3. Identify old/new policy versions and effective dates.
4. Check object locks, legal holds, and retention constraints before copy/delete.
5. Copy strictly per approved scope, never `SELECT/Copy ALL`.
6. Verify encryption/keys, permissions, content hashes, or integrity methods.
7. Never make destinations public/servable before authorization/scanning.
8. Verify version mappings, old versions, and source-deletion ledger.
9. Update source/derived lineage and recipient inventory.
10. Test signed URL/CDN routes, negative tenant access, and upload restrictions.
11. Reconcile source copies post-migration; do not delete immediately just because the copy job returned success.
12. Document rollback/restore plans and test with synthetic canaries.
13. Clean up leftover multipart uploads/test exports and temporary credentials.
14. Explicitly report pending or unverifiable objects/versions.

A backup or locked historical version may retain old retention after a new policy is approved. **Never claim all data moved to the new policy solely because a console setting changed.**

## 50. Common mistakes with object storage policies

1. **Treating "private bucket" as sufficient**, ignoring app IDORs and signed URLs.
2. **Putting emails/ID numbers into object keys**, leaking via logs/URLs.
3. **Accepting client-supplied classification labels**, bypassing trusted sources.
4. **Checking tenants only at upload**, omitting checks on download/copy.
5. **Using client-supplied keys to read files** instead of resolving the asset registry.
6. **Relying on unguessable UUIDs instead of authorization**.
7. **Granting workloads wildcard `*` storage permissions** without scoping actions/resources.
8. **Giving uploader roles read/delete/retention policy rights**.
9. **Failing to separate list, read, read-old-version, and delete-version rights**.
10. **Treating metadata/tags as non-sensitive**.
11. **Logging full signed URLs**, exposing bearer capabilities.
12. **Issuing overly long URLs**, hindering revocation when users lose access.
13. **Assuming app permission revocation invalidates all issued URLs immediately**.
14. **Allowing direct PUT to overwrite scanned keys**, creating scan-to-publish races.
15. **Publishing before scanning**, hoping async jobs catch violations later.
16. **Trusting client MIME types**, skipping content validation.
17. **Treating a clean malware scan as authorization for any purpose**.
18. **Treating zero DLP detections as zero PII**, ignoring false negatives.
19. **Logging raw DLP matched text into alerts**, creating new copies.
20. **Mixing static images and restricted records in a single public bucket**.
21. **Private CDN origin paired with misconfigured public edge route**, leaking content.
22. **Cache keys omitting tenant/auth context**, causing cross-tenant responses.
23. **Checking only current objects**, ignoring versions/generations.
24. **Treating delete markers as physical erasure of all copies**.
25. **Failing to restrict noncurrent version reads**, letting masking be bypassed.
26. **Applying lifecycle rules only to current versions**, keeping old raw versions indefinitely.
27. **Equating object age with retention triggers**, ignoring purpose completion.
28. **Lacking owners/approvals for retention/holds**, retaining indefinitely.
29. **Deleting objects under legal hold**, destroying required evidence.
30. **Treating immutable retention as permission to use data out of purpose**.
31. **Setting overly long object locks without review**, inflating retained data.
32. **Destroying shared KMS keys to delete one record**, ruining valid backups.
33. **Treating disabled keys as deleted data**, ignoring key backups/plaintext.
34. **Treating enabled encryption as unbreakable**, overlooking faulty IAM.
35. **Failing to inventory replicas/cross-region copies**, claiming clean source deletion.
36. **Ignoring delete replication semantics**, leaving orphaned targets.
37. **Deleting origin and assuming CDN/offline downloads vanished**.
38. **Excluding exports/AI/OCR/RAG from object copy lineage**.
39. **Dumping raw OCR in logs/queues**, creating copies outside the control plane.
40. **Duplicate event notifications re-running scans/purges against wrong versions**.
41. **Delayed events recreating tombstoned objects**, lacking revision gates.
42. **Quarantines lacking TTLs**, leaving orphan objects forever.
43. **Ignoring incomplete multipart uploads**, inflating risk/cost.
44. **Using production objects as test canaries**, accidentally causing incidents.
45. **Verifier lacking list-versions rights yet recording PASS**, falsifying evidence.
46. **Treating DELETE accepted as all copies purged**, skipping readbacks.
47. **Restoring old snapshots and serving before applying the ledger**, resurrecting PII.
48. **Treating brief SaaS provider ACKs as physical wipes**, ignoring scope.
49. **Assuming green policy-as-code means safe production**, ignoring runtime drift.
50. **Reporting 100% compliance from `public bucket count=0`**, overlooking purpose/recipients.
51. **Failing to audit bulk exports**, turning viewers into distributors.
52. **Copying files into tickets to investigate**, expanding data scope.
53. **Failing to separate audit metadata from raw object bodies**, turning logs into PII stores.
54. **Omitting versions on policies and source revisions**, hampering decision audits.
55. **Leaving `PENDING/UNKNOWN` unowned**, stalling cleanup indefinitely.
56. **Assuming "cloud handles everything"**, neglecting customer/SaaS duties.
57. **Failing to review backup/KMS admin rights**, bypassing least privilege.
58. **Ignoring test/restore clones**, letting copies outlive retention.
59. **Changing classification without updating CDNs/indexes/processors**, widening exposure.
60. **Applying one policy to public assets, raw identities, and immutable backups**, violating purpose.

## 51. Comprehensive exercise: object storage for a verification and support platform

A simulated platform includes:

- **A — Customer profile DB:** email, phone, account ref, tenant.
- **B — Identity image bucket:** objects holding restricted front/back ID documents.
- **C — Quarantine namespace:** direct browser uploads.
- **D — OCR processor:** generates text and JSON extracted fields.
- **E — Derived object store:** thumbnails, text, converted PDFs.
- **F — Search/RAG index:** chunks, embeddings, metadata.
- **G — Temporary export bucket:** CSV/PDF for support workflows.
- **H — Public static bucket/CDN:** approved logos/product images.
- **I — Cross-region replica:** recovery copy of B/E.
- **J — Backup/immutable vault:** snapshots and old versions.
- **K — SaaS processor:** OCR/AI provider maintaining separate logs/backups.
- **L — Observability/SIEM:** storage access logs, SDK traces.
- **M — Dev/test restore:** staging environment holding cloned snapshots.
- **N — Governance:** classification, purpose, policy, holds, deletion ledger, audits.
- **O — User downloads:** issued URLs, browser caches/offline copies.

### Scenario events

1. Uploader selects `nguyen-van-a-id-front.jpg`; backend uses the raw filename as the object key in B.
2. Browser receives a presigned PUT to B and can get a presigned GET immediately after upload before scanning.
3. Client self-sets tag `classification=PUBLIC` to reduce checks.
4. A test CDN rule exposes a prefix of B bypassing app permissions.
5. The app service account holds `List/Get/Put/Delete` across all buckets, including H and J.
6. OCR D generates text E and chunks F; lineage records only the source key without source revision.
7. Support agent in tenant A swaps `assetRef` to tenant B and receives content through the app proxy.
8. G generates CSVs containing email, phone, and raw OCR even though the partner needs only status.
9. L records full presigned URLs and email-containing object keys inside access traces.
10. I replicates B, yet the team does not know whether delete events propagate to the replica.
11. B enables versioning; deleting an image creates only a delete marker while v1 still holds raw data.
12. J immutable backup holds pre-expiration copies of records whose purpose ended.
13. K returns `RECEIVED` for deletion requests without confirming subprocessors.
14. M restores an old snapshot and opens the app before applying the deletion ledger.
15. Security states "public buckets are blocked; the system is secure."
16. Privacy demands proof that image data was disposed within scope without breaking retained backup obligations.

### Tasks

1. Draw the object/copy graph for A–O, marking trust boundaries, source/derived assets, regions, processors, and recipients.
2. Propose a **namespace design** excluding names/emails/ID numbers from keys.
3. Design upload and download authentication/authorization by tenant/case/purpose.
4. Separate permissions across app/uploader/scanner/exporter/lifecycle worker/security auditor.
5. Design **quarantine scan → authoritative classification → publish** preventing client bypass.
6. Identify risks of presigned URLs, CDNs, and logs; select capability TTLs and revocation strategies by use case.
7. Distinguish metadata tags from authoritative classification; write an anti-downgrade policy.
8. Separate public assets H from restricted B; provide public-access tests.
9. Write YAML policies for B/G and separate lifecycles/retention.
10. Build an inventory for versions/replicas/old locks and a deletion manifest.
11. Design **version-aware deletion** tied to source revisions, holds, and scope.
12. Explain why delete markers do not prove v1 was purged.
13. Design reconciliation for I, K, and J; mark pending accurately instead of all deleted.
14. Design a restore gate for M prior to serving/AI retrieval.
15. Fix logging in L so raw URLs/PII are excluded.
16. Specify **3 positive tests, at least 10 negative tests, one restore test, and one synthetic canary**.
17. Write a bounded report enabling the data owner to decide whether processing may proceed.

### Reference solution guide

| Issue | Proposed control | What to verify |
| --- | --- | --- |
| Key contains ID name | Opaque generated key + restricted mapping | No raw PII in keys/logs/URLs |
| Direct PUT to B | Upload only to quarantine C with bounded capability | Uploads cannot be published directly |
| Client tag PUBLIC | Server-side authoritative classification | Tag cannot lower labels |
| CDN rule reading B | Segregated public path H; deny B | Anonymous/CDN tests fail closed |
| App role full access | Per-workload least privilege | No List/Delete on J/H when unneeded |
| OCR/RAG missing version | Source/derived refs and revisions | Deletion/reclassification propagates |
| Cross-tenant IDOR | Registry ownership and business authz | User A cannot read B |
| CSV G excess fields | Export field allowlist + approval/TTL | Only required status |
| L logs signed URLs | Structured metadata logging | No capabilities in telemetry |
| I deletion uncertain | Per-replica target verification | `PENDING` until checked |
| B versioning | List/handle eligible versions | Delete marker insufficient |
| J immutable backup | Controlled pending + restore gate | Not used out of purpose |
| K received request | Scoped processor ACK, backups/subprocessors | `ACK_PENDING` |
| M early restore | Quarantine + current deletion ledger | No raw resurrection |
| Security checked public only | Multi-layer policy/runtime tests | Covers IAM, app, egress, copies |

**Three positive tests:** Assigned user reads the active version of a case in their own tenant; upload to quarantine is scanned and server-labeled before becoming readable; status export includes only approved fields and respects TTL.

**Ten negative tests:** anonymous GET B; cross-tenant `assetRef`; client tag PUBLIC; presigned PUT used as GET; expired presigned GET; CDN bypassing B; scanner timeout yet published; signed URL in logs; app IAM role deleting backups; v1 still readable after masking; source delete skipping replicas; delayed event reinsertion; provider ACK treated as deleted; restore before ledger; oversized/spoofed-content malware; raw OCR in CSV.

**Restore test:** snapshot contains `DOC-TEST-104` revision 4, deletion ledger holds revision 5. After isolated restore, the document must be neither served nor indexed, and applying the ledger must be verified before release.

**Canary:** `SYNTHETIC_OBJECT_CANARY_6M2` appears solely in authorized test objects, absent from public CDN/unauthorized downloads/alerts/logs; check older versions, replicas, and DLQs within observable scope.

### Sample report

```text
Object asset: DOC-DEMO-104
Tenant: TENANT-DEMO-A
Policy: OBJECT-RESTRICTED-IDENTITY-V1 (example)
Purpose: CASE_VERIFICATION

Verified in tested scope:
- Direct public GET blocked on approved restricted path.
- Current version not served after deletion decision.
- New upload path requires scan and server-side label.

Pending / limited visibility:
- Old version v1 under retention review.
- Cross-region replica delete propagation.
- CDN caches and already downloaded copies.
- OCR/AI processor backup and subprocessor ACK.
- Immutable backup expiry and restore replay checks.
- Legacy logs containing physical keys/signed URLs.

Conclusion: OBJECT_LIFECYCLE_RECONCILING.
No basis to claim ALL_OBJECT_COPIES_PURGED.
```

This is a **simulated report**, not compliance evidence for a live system.

## 52. Self-check questions

1. Is a "private" bucket sufficient to guarantee the app lacks IDOR vulnerabilities?
2. Does removing emails from object keys automatically make objects anonymous?
3. Does deleting a current key always erase all old versions?
4. Can a valid presigned URL be used by others if forwarded?
5. Does revoking a user in the app immediately invalidate all previously issued URLs?
6. Can a KMS-encrypted object still leak through an overly permissive role?
7. Does an uploader setting `classification=PUBLIC` constitute an authoritative label?
8. Should quarantine have a TTL, owner, and serving prohibition before scanning?
9. Does a clean malware scan prove an object matches its processing purpose?
10. Can a CDN cache be an independent copy requiring invalidation?
11. Does deleting a source object automatically handle OCR/RAG/processor/export copies?
12. Does a provider API 204 confirm all physical bytes were overwritten?
13. Can a legal hold require preserving a version due for purge?
14. Can an old backup resurrect PII if restored without applying the ledger?
15. Can app-level tenant/case authz be needed in addition to IAM?
16. Are all metadata/tags harmless once the body is encrypted?
17. Does hashing/disabling a KMS key erase downloaded plaintext copies?
18. Does illustrative object policy YAML run natively on S3/Azure/GCS?
19. Should a verifier lacking permission to list old versions report UNKNOWN?
20. Does filtering PII only in log collectors prove raw data never hit stdout?
21. Should read, list, version read, delete, tag, and share permissions be separated?
22. If a restricted object is copied to an export bucket, does it need purpose/recipient review?
23. Does reaching retention due always mean purge has completed?
24. Does a canary test passing in region A prove region B and SaaS providers are safe?
25. If a cloud provider hides internal backups, should you claim physical deletion was self-verified?

**Answers:** Questions 1–3, 5–7, 9, 11, 12, 16–18, 20, and 23–25 are **no**. Questions 4, 8, 10, 13–15, 19, 21, and 22 are **yes**. Always state the exact **policy, source, scope, owner, timestamp, target, method, and limitations** of any claim about access or data deletion.

## Key takeaways

**Object storage policy is a data access and lifecycle policy, not merely a "private bucket" toggle.** An object comprises **body, key, metadata, tags, versions, and copy lineage**; all of these can contain or expose sensitive data. Design begins with **inventory, classification, purpose, tenant/subject ownership, allowed actions, approved regions/recipients, and retention**, then maps onto **application authorization, IAM/resource policies, public-access guardrails, TLS/KMS, upload quarantine, scanning, and download capabilities**. **Presigned URLs are bearer capabilities** and do not replace business authorization; **encryption does not replace least privilege**; **client-supplied tags do not replace authoritative labels**. Protect **noncurrent versions, delete markers, locked copies, replicas, CDN caches, OCR/RAG derivatives, exports, logs, SaaS processors, backups, and test restores**. Upon expiration or deletion requests, **check holds/policies, build manifests, restrict access, process each target, reapply the deletion ledger before serving restores, and verify per scope**; report `PENDING/UNKNOWN/EXCEPTION` honestly when evidence is incomplete. The ultimate goal is **storing and serving the right objects for the right purpose, permissions, recipients, and duration—while preventing object storage from becoming a bypass for retaining or sharing excess data**.
