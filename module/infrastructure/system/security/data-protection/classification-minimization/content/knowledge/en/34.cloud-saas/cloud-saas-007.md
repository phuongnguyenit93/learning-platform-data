# Cloud Sharing: Sharing Data Across Cloud and SaaS by Classification, Purpose, and Recipient

> **Chapter:** Cloud and SaaS  
> **Topic:** Cloud sharing  
> **Module context:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scope. Learners apply masking, collection minimization, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Distinguish sharing via **SaaS collaboration, cloud object storage, shared buckets/containers, cross-account IAM, signed URLs, external APIs, OAuth integrations, public links, CDNs, and data exchanges**.
2. Build **inventory and lineage** from source assets to recipients, links/grants, storage locations, copies, purposes, and retention.
3. Apply **classification, purpose limitation, field/record minimization, need-to-know, least privilege, tenant isolation, and recipient-specific disclosure** before sharing.
4. Clearly distinguish **view, download, edit, copy, reshare, restore, export, and admin rights**, and understand UI option limits.
5. Analyze risks from **anyone-with-link, public objects, bucket policies/ACLs, pre-signed URLs, OAuth scopes, service accounts, third-party apps, metadata leakage, and cross-region replication**.
6. Design **share request -> policy decision -> approval -> grant/issue -> monitor -> expire/revoke -> verify -> dispose** with evidence and accountable owners.
7. Recognize that **expired links or revoked grants cannot recall downloaded files, forwarded emails, screenshots, caches, or recipient copies**.
8. Build **policy-as-code, JSON share manifests, SQL evidence ledgers, and Java/Spring Boot service boundaries** grounded in trusted identity/tenant sources.
9. Test **anonymous access, wrong-tenant reads, share amplification, link reuse, expiring grants, provider outages, downloads, restores, and deletions**.
10. Distinguish between **permission granted, notification sent, recipient accessed, data copied, access revoked, and copy erasure verified**.

## 1. What Is Cloud Sharing?

**Cloud sharing** is permitting another principal, service, account, or organization to **reach, read, download, process, modify, or copy data** via cloud infrastructure or Software-as-a-Service (SaaS). It happens through a link, IAM grant, collaboration invite, API token, bucket replication, or application integration.

Example: an Order Service stores delivery-proof PDFs in object storage and shares them with Support, customers, or logistics partners. Those three recipients **must not receive the same raw object link/file by default**, because their purposes, permitted fields, and access windows differ.

**Sharing is not only sending files outbound:** granting a warehouse principal `SELECT`, adding an external group to a SaaS folder, or granting a service account read rights on a bucket opens an access path even before anyone downloads a file.

### 1.1. Three Questions Before Clicking Share

- **What is being shared?** Asset, field, record, document version, classification, copies/derivatives.
- **With whom, why, and for how long?** Recipient identity, tenant, purpose, actions, expiry, reshare rights.
- **What can be proven after granting access?** Grant, effective access, download activity, external copies, revocation, and evidence.

Without knowing the recipient or purpose, you cannot declare something "authorized" just because a link is set to "Restricted" in the UI.

### 1.2. Cloud Sharing Is a Data Processing Decision

Every sharing act must be checked against **source ownership, purpose, classification, minimum needed subset, contracts/authority, destination controls, and retention**. Systems must protect data across **creation, transit, receipt, storage, copying, and deletion**—not merely enable TLS.

## 2. Forms of Sharing and Their Risks

| Form | Granting Path | Primary Risks |
|---|---|---|
| SaaS file/folder sharing | User/group invite, domain or anyone link | Link forwarding, inherited folder ACLs, external domains |
| Cloud object sharing | IAM, bucket policy, object ACL, signed URL | Public exposure, wildcards, confused deputy |
| Shared storage/account | Project/account roles, mounts, service identity | Bulk read/export rights and lateral movement |
| Cross-account/cloud delegation | Role trust, federated identity, assume-role | Overly broad trust, shifting principals |
| API-based sharing | OAuth, service tokens, API gateway, webhooks | Excessive scopes, token leaks, over-fetching |
| Cloud data warehouse | Dataset/table/view grants or data shares | Direct SQL, column/row leaks, BI extracts |
| CDN/public download | Origin permissions, caches, edge tokens | Cache persistence, indexing/crawling, uncontrolled copies |
| Collaboration messages | SaaS chat/email attachments | Forwarding, offline sync, separate retention |
| Managed integration | SaaS connectors, marketplace apps, automation | Third-party access, silent data syncing |
| AI/OCR/search provider | Prompt/file/tool APIs, ingestion connectors | Provider copies, logs, embeddings, onward reuse |
| Cross-region replication | Native replication, backup mirrors | Location/purpose drift, stale deletions |
| External export package | CSV/XLSX/PDF/ZIP + transfer | Bulk datasets, persistence, subsequent forwarding |

**A Share click may create only a grant**, not a physical copy—yet **a single download can create multiple copies beyond the source's revocation control**. Inventory both entitlements and emitted data.

## 3. Threat Model: How Cloud Sharing Causes Data Loss

| Risk | Example | Core Mitigation |
|---|---|---|
| Anyone link spreads | Proof PDF link posted in public chat | Private default, recipient auth, link restrictions |
| Wrong-tenant share | Tenant A user picks Tenant B asset | Server-derived tenant/owner checks |
| Overbroad bucket policy | Wildcard principal reads entire prefix | Least privilege and effective policy analysis |
| Flawed role trust | External account assumes sensitive data role | Principal conditions and trust reviews |
| Signed URL leaked in logs | Query signature lands in analytics logs | Never log URLs/tokens; risk-bounded short TTL |
| Inherited folder ACL | Restricted file inside externally shared folder | Effective ACL/parent inheritance reviews |
| Over-scoped OAuth app | "Export calendar" requests all-files read | Granular scopes and app reviews |
| Lingering SaaS guests | Contractor leaves project but retains access | Time-bound grants and offboarding |
| Overbroad CSV export | BI exports all rows instead of aggregates | Recipient-specific projection |
| Out-of-policy cloud region | Data copied into unreviewed region | Location/processor policies |
| Loose KMS grants | External role holds KMS Decrypt on raw backups | KMS + IAM dual control |
| Link expiry mistaken for deletion | Recipient already saved PDF locally | Per-recipient copy lifecycles |
| Data lingers in previews | Thumbnails/OCR/autocomplete/search caches | Derived-copy inventory |
| Public metadata | Object path embeds tenant or document names | Safe naming and catalog access controls |
| Share permission rollback | Restoring snapshot reinstates old ACLs | Reapply current grant/revocation ledger |
| Insufficient auditing | Only `createdAt` logged, no download logs | Grant/access logs and scoped evidence |
| Overblocking | Deleting whole bucket instead of revoking one grant | Control separation and blast-radius bounds |

Not every cloud share is dangerous or banned. The goal is **right person, right data, right purpose, right duration, right environment, and verifiability**.

## 4. Inventory: Mapping Who Can See What Data

A share request should resolve at least these attributes:

| Attribute | Hypothetical Example | Purpose |
|---|---|---|
| `sourceAssetRef` | DOC-DEMO-041 | Source asset |
| `sourceOwnerRef` | DELIVERY-DATA-OWNER | Accountable owner |
| `tenantScopeRef` | TENANT-DEMO-1 | Organization/customer boundary |
| `fieldCategoryRefs` | personal.contact, delivery.evidence | Data categories |
| `sensitivityRef` | Confidential | Protection baseline |
| `sourceVersion` | DOC-V3 | Approved version |
| `purposeRef` | proof_of_delivery_dispute_review | Reason for use |
| `requestedRecipientRef` | PARTNER-REVIEWER-7 | Identified recipient |
| `recipientTrustDomain` | approved.partner.example.test | Identity/org boundary |
| `permittedActions` | view_only | Approved actions |
| `accessExpiry` | 2026-12-07T00:00:00Z | Illustrative expiry |
| `shareMechanism` | authenticated_document_proxy | Delivery mechanism |
| `destinationRegionRef` | APPROVED-REGION | Location |
| `keyScopeRef` | DOC-KEY-GROUP-2 | Decryption boundary |
| `grantRef` | GRANT-DEMO-072 | Created entitlement |
| `policyVersion` | CLOUD-SHARE-POLICY-V5 | Decision basis |
| `retentionRef` | PARTNER-EVIDENCE-LIFECYCLE | Recipient copy lifecycle |
| `evidenceRef` | EVID-DEMO-101 | Verification |

The example refs contain **no real PII**. Even metadata such as `assetRef`, `tenantRef`, and bucket paths requires access control if linkable to individuals.

### 4.1. A Document's Scope Can Exceed Its Filename

A single PDF can hold delivery pages, photos, notes, signatures, GPS coordinates, EXIF data, and contact details. If a recipient only needs to know **when delivery occurred**, sharing the entire PDF is not minimal.

### 4.2. Share Lineage

~~~mermaid
flowchart TD
    A[(Primary order data)] --> B[Document renderer]
    B --> C[(Private object storage)]
    C --> D[OCR / thumbnail / preview]
    C --> E[Authenticated share gateway]
    E --> F[Approved partner]
    E --> G[Internal support]
    F --> H[Partner download / onward copy]
    C --> I[Backup / cross-region replica]
    J[Classification + access catalog] --> E
    K[Grant / recipient ledger] --> E
    L[Audit + DLP verification] --> E
    L --> H
~~~

Gateway policies protect the serving path; **they do not automatically delete files already downloaded or copied externally**.

## 5. Classifying Before Sharing: Labels Are Inputs, Not Permissions

A taxonomy such as Public, Internal, Confidential, and Restricted (illustrative labels) sets baseline protections. However, **someone with Confidential clearance is not automatically authorized to read all Confidential data**.

Evaluate simultaneously:

1. **Data category:** contact info, identity, location, financial docs, free text, secrets.
2. **Sensitivity:** impact if leaked, corrupted, or misused.
3. **Purpose:** customer support, fulfillment, disputes, audits, analytics, AI testing.
4. **Recipient/action:** who can view, edit, download, export, or reshare.
5. **Tenant/record/field:** does it legitimately fall under the recipient's entitlement?
6. **Location/provider:** cloud accounts, regions, subprocessors, onward transfers.
7. **Lifecycle:** still within active purpose, retention, hold, or pending deletion?
8. **Controls:** authentication, encryption, DLP, watermarks, no-share flags, expiry.

### 5.1. Source Labels Do Not Automatically Travel with Copies

Exporting a PDF from a Restricted record into SaaS may strip or alter its label. Enforce **label propagation, post-transformation classification, and effective ACL reviews**. Never assume "safe source" implies every export is safe.

### 5.2. Downgrade Sensitivity Only After Evaluated Transformation

A blurred image can still carry OCR text layers; a CSV without phone numbers may preserve unique location+timestamp tuples. **Masking, tokenization, aggregation, or encryption** does not automatically make data Public. Declassification requires an owner, transformation version, re-identification risk review, and evidence.

### 5.3. Never Share Unclassified Data Openly

When an unclassified file might hold personal data, policy should choose **restrict/review or a safe minimal alternative** rather than defaulting to Public to keep workflows moving.

## 6. Purpose and Data Minimization: Share Less Upfront

The right question is not "how do we send the entire object safely?" but **"which exact fields does the recipient genuinely need to complete an approved task?"**

| Purpose | Potentially Sufficient Data | Exclude by Default |
|---|---|---|
| Status lookup | Opaque `orderRef`, status, ETA band | Phone, address, raw notes |
| Delivery confirmation | Status + minimal proof | Full customer profile |
| Dispute handling | Case-specific redacted proof | Entire bucket access |
| Revenue reporting | Region/time-window aggregates | Individual orders with `subjectRef` |
| Vendor API integration | Contract-required fields | Full object entities, internal tokens |
| QA/demo | Synthetic fixtures | Production snapshots |
| OCR extraction | Approved pages/fields only | Full multi-page documents |
| AI classification | Schemas/metadata or synthetic samples | Raw prompts containing PII |
| DR restore | Recovery backups | Unbounded raw export rights |

### 6.1. Recipient-Specific Projections

A single source asset can feed **multiple views**: customers see order status, couriers see assigned-stop fields, partners see bounded dispute evidence, and BI sees aggregates. Never create one universal URL and rely on the UI to hide fields.

### 6.2. Minimize Both Rows and Columns

Column projection fails if a query still returns **all tenants**. Enforce row filters and record ownership at the server/database or trusted authorization boundary. Never trust client-supplied `tenantId` as authoritative scope.

### 6.3. Free Text and Attachments

Notes fields frequently hide addresses, phones, IDs, or unexpected health info; PDFs hide metadata. Scanners and owner reviews help but remain imperfect—avoid sharing raw free text when the purpose does not require it.

## 7. Public Links, Anyone-with-Link, and Discoverability

Common sharing modes:

- **Named recipients:** only explicitly added and authenticated users, though they may still download and forward.
- **Organization-only:** anyone in a configured domain/organization, often broader than needed.
- **Anyone with link:** any holder of the URL per configured mode, sometimes unauthenticated.
- **Publicly indexed:** resources published/crawled or embedded on websites/CDNs.
- **Public API endpoints:** potentially returning data without strict identity/tenant checks.
- **Password-protected anonymous share:** adds a password, yet link + password forwarding risks remain.

**Anyone-with-link is not named-recipient authorization.** Hard-to-guess URLs only mitigate brute-force guessing; the link stays a bearer capability easily forwarded or logged.

### 7.1. When Is Public Sharing Appropriate?

A Public brochure approved for external publication can use a CDN and public link. Never apply that mechanism to employee directories, delivery proofs, or backups.

### 7.2. A Link Is Not an Identity

Holding a link does not prove the holder is the approved recipient. To bind access to recipients, enforce **auth + authorization at view time**, not merely at link creation time.

### 7.3. Limits of "Disable Download"

SaaS viewers can hide the download button, yet viewers can still **take screenshots, copy text, use accessibility tools, or capture secondary copies**. Disabling downloads is a helpful product control, **not an absolute guarantee against copying**.

## 8. Object Storage: Bucket/Container Policies, Object ACLs, and Endpoints

Object stores layer permissions depending on provider and config:

- Resource/bucket policies or container access settings.
- Identity-based permissions (IAM/service principals).
- Object-level ACLs where supported.
- Public access prevention/block toggles.
- Access points, service endpoints, and VPC/private network conditions.
- Encryption/KMS permissions.
- Versioning, object lock, lifecycle rules, and replication.
- Pre-signed access or delegation tokens.

**Never assume every cloud provider uses identical permission semantics.** Inspect effective permissions and documentation for the exact service and version in use.

### 8.1. Counterexample: Wildcards and Bulk Reads

~~~json
{
  "Effect": "Allow",
  "Principal": "*",
  "Action": ["storage:GetObject"],
  "Resource": ["bucket/private-evidence/*"]
}
~~~

This is **pseudo-IAM syntax for teaching**, not valid policy across every provider. Its risk is granting a public wildcard over an entire sensitive prefix. When configuring real products with similar syntax, verify exact semantics, resource/identity conditions, and public-access blocks first.

### 8.2. Least Privilege Principles

- Grant only to the approved **principal/workload identity**.
- Scope strictly to justified **actions** and **asset prefixes/objects**.
- Anchor **tenant and resource scopes** server-side—never trust client-picked prefixes.
- Constrain network/source conditions where meaningful.
- Never grant bucket-wide listing when reading a single object suffices.
- Review KMS decrypt rights and key grants separately.
- Revoke/expire access when the purpose ends.
- Measure effective access and run anonymous/wrong-tenant tests.
- Never fix a 403 error by turning on public read without investigating.

### 8.3. A Prefix Is Not an ACL

An object named `tenant-a/restricted/doc-1.pdf` is not protected merely by sitting under a `restricted` prefix. Inspect actual policies, access points, aliases, assumed roles, signed URLs, and replication rules.

## 9. Signed URLs and Temporary Access Tokens

Cloud services often offer **signed URLs or temporary delegation tokens** granting bounded actions for a set timeframe.

Conceptual example:

~~~text
GET /download/<opaque-object-ref>
  ?expires=<short-expiry>
  &signature=<opaque-signature>
~~~

This is not an executable URL; endpoint and query parameters are illustrative. Signed URLs act as **bearer capabilities**: anyone holding a valid URL within its window and conditions exercises the signed permission. Never mistake a signed URL for user identity.

### 9.1. Major Risks

- Signed URLs captured in **HTTP access logs, APM traces, browser history, analytics, referrers, or support tickets**.
- Recipients forwarding URLs prior to expiration.
- Overly long expiries or overly broad permissions.
- Letting clients choose `objectRef`, content type, or path.
- Signed `PUT` allowing unexpected file types or overwriting sensitive artifacts.
- Tokens remaining usable after a business grant is revoked depending on provider behavior.
- Signed URLs pointing to object versions whose classification or retention changed.
- CDN caches continuing to serve content after URL expiry.
- Cross-region endpoints or HTTP redirects leaking tokens to untrusted hosts.
- Signed vs. unsigned headers allowing misconfiguration bypasses.

### 9.2. Safer Design Practices

1. **Authenticate callers** and verify permissions/tenant/purpose before issuance.
2. Resolve `objectRef` via **trusted asset mappings**—never raw client keys.
3. Grant strictly needed verbs: `GET` for view/download, `PUT` only for approved uploads.
4. Keep lifetimes risk-bounded rather than inventing an arbitrary universal legal TTL.
5. Where immediate revocation, one-time use, or recipient binding is needed, prefer an **authenticated proxy or token broker** with state/denylists over raw direct signed URLs.
6. Exclude full signed URLs from logs, traces, error messages, metrics, and public emails.
7. Set `Cache-Control` and `Content-Disposition` matched to the threat model without relying solely on headers for revocation.
8. Log **`grantRef`/`linkRef`, expiry, issuer, purpose, object version, and evidence** in a signature-free ledger.
9. Test replays, expiry, clock skew, role revocation, and redirects.
10. Never issue signed URLs when source assets are **on hold, restricted, or pending deletion** outside policy.

### 9.3. Expiry Does Not Equal Deletion

At T0, the URL is issued. At T1, the recipient downloads the PDF. At T2, the URL expires. **The PDF saved at T1 still exists**. Governing recipient copies demands recipient obligations, contractual controls, and separate evidence—never promise remote file recall from every device.

## 10. Cross-Account IAM and Trust Relationships

Cross-account sharing relies on **role assumption, federated identities, service principals, project grants, or resource policies**. This poses a dual question: **who may assume the role** and **what actions the role permits**.

### 10.1. Questions Before Granting Access

- Who is the exact principal—could it be a dynamically changing group/role?
- Does the trust policy trust an overly broad account or organization?
- Are provider-supported conditions binding **caller/context/resource/tenant** enforced?
- Can the role read a single object or an entire bucket/dataset?
- Can the role list, decrypt, export, alter policies, or create onward shares?
- How are token/session lifetimes and credential rotation managed?
- Is the destination authorized to store, copy, and further process the data?
- Are **role assumptions, effective access, and exports** audited?
- Are revocation, offboarding, key disabling, and vendor exit mechanisms verified?

### 10.2. Confused Deputy

An intermediary service authorized across multiple tenants can be tricked by an attacker into reading another tenant's asset. Checking only whether the service account holds `GetObject`—without verifying **user -> tenant -> asset -> purpose**—turns the service into a **confused deputy**.

### 10.3. Granting a Role Is Not Granting Any Purpose

A partner's service principal authorized to read billing data for **invoice reconciliation** is not authorized to reuse that dataset for AI training or forward it to another vendor. IAM enforces technical access; purpose, contracts, and recipient governance remain required.

## 11. SaaS Collaboration: Files, Folders, Workspaces, and External Guests

SaaS permissions span multiple nested layers:

~~~text
Organization / tenant
  -> Workspace / site
    -> Shared folder / channel
      -> Nested folder
        -> File / page / document
          -> Version / preview / export / comment
~~~

Placing a Restricted file inside a broadly shared folder can cause **permission inheritance**; inviting a guest to a workspace may expose unintended files. Always test **effective sharing**, not just a padlock icon on one file.

### 11.1. Permissions Often Differ Across Levels

| Permission | Potential Capabilities |
|---|---|
| Viewer | View content, possibly copy/screenshot/preview |
| Commenter | Add comments, potentially leak text via mention alerts |
| Editor | Modify content, sometimes copy/reshare per settings |
| Owner/admin | Alter permissions, transfer ownership, export/manage |
| Link viewer | Access via link possession, possibly unauthenticated |
| Workspace guest | Access one or multiple provisioned resources |
| App/service principal | Read/write via APIs per scopes/grants |

Individual SaaS vendors handle **download disabling, resharing, copying, version history, and inheritance** differently; never assume uniform behavior across providers.

### 11.2. Guest Lifecycle

Assign a sponsor owner, purpose, scope, expiry, and review schedule. When a contractor departs, revoke **guest identity, group memberships, file-level shares, API tokens, offline syncs, and track external copies**. Removing a name from a project board alone is insufficient.

### 11.3. Comments and Link Previews

Comments or @mentions can dispatch email notifications carrying document snippets; chat link previews can cache titles and thumbnails. Treat them as **derived copies** when sharing sensitive documents.

## 12. OAuth Apps, SaaS Integrations, and Third-Party Connectors

Connecting third-party apps to SaaS relies on **scopes and user/admin consent**. Allowing an app to read files creates durable access without generating a traditional share link.

### 12.1. What Must Be Evaluated

- Is the **provider/app publisher** vetted, with known identity and endpoints?
- Exact scopes: selected-file read, all-files read, write, offline access, admin?
- Delegated user rights vs. application/service-wide rights?
- Where are refresh tokens and secrets stored?
- Can the app **list, search, export, sync, or onward-share**?
- Which data categories and tenants can the app access?
- Does the receiving app log, back up, or apply AI processing?
- Are revocation, credential rotation, audits, and consent reviews in place?
- Do app updates or new scope requests trigger re-evaluation?

### 12.2. Consent Does Not Override Data Ownership

A user clicking Accept cannot authorize company-wide sharing of Restricted documents outside approved purposes. **Admin consent** is a technical action that still requires **business owner/data governance review**.

### 12.3. Over-Scoped OAuth Grants

A scheduling app needing free/busy slots that requests all-mailbox or all-file read is **over-scoped**. Select minimal scopes, using **resource-specific consent or filtered delegated APIs** where supported instead of over-granting for convenience.

## 13. APIs, Webhooks, and Data-Sharing Contracts

API responses, webhook events, and export jobs are cloud sharing channels even without a Share button.

### 13.1. Minimal Contract

~~~json
{
  "contractRef": "PARTNER-DELIVERY-STATUS-V3",
  "recipientRef": "APPROVED-PARTNER-DEMO",
  "purposeRef": "delivery_status_notification",
  "allowedFields": [
    "opaqueShipmentRef",
    "shipmentStatus",
    "statusChangedAt"
  ],
  "forbiddenFields": [
    "recipientPhone",
    "deliveryAddress",
    "deliveryNote",
    "rawEvidenceUrl"
  ],
  "tenantScopeRef": "TENANT-DEMO-1",
  "retentionPolicyRef": "PARTNER-STATUS-LIFECYCLE",
  "schemaVersion": "3"
}
~~~

This is an **illustrative contract** requiring enforcement in server serializers, authorization checks, and delivery pipelines.

### 13.2. Never Emit Full Entities

A webhook needing only status that emits a full `OrderEntity` creates excess data across downstream consumers, retry queues, DLQs, logs, and vendors. Data minimization starts with **producer-side projection**.

### 13.3. Keep Authentication and Authorization Separate

A valid API key proves caller identity, not permission to access another tenant's assets. Verify **actor/workload, tenant ownership, recipient contract, resource scope, purpose, and fields**.

### 13.4. Webhook Retries and Outbound Delivery

Webhooks can be retried, redirected, timed out, or routed to DLQs. Apply retention and copy governance to **retry payloads, error logs, callback URLs, provider signatures, and dead-letter stores**. Keep secrets out of logs and revalidate destinations before resending.

## 14. Data Sharing via Cloud Warehouses and Analytics

Data warehouses share **databases, schemas, tables, views, snapshots, query outputs, and BI dashboards**, often bypassing application APIs.

### 14.1. Raw Table Grants vs. Scoped Views

| Mechanism | When to Use | Risks |
|---|---|---|
| Direct table `SELECT` | Tasks genuinely needing full tables | Overly broad columns/rows |
| Secure/authorized view | Recipient needs a subset | Underlying view policies/joins/dependencies |
| Row-level policy | Tenant/record filtering | Broken session/principal mapping |
| Column masking | Hiding sensitive fields by role | Direct table/export bypasses |
| Aggregate export | Summary reporting | Small-cell/differencing inference |
| Data share/exchange | Cross-account analytics | Onward consumption and recipient drift |
| BI dashboard link | Presenting metrics | Broad permissions on underlying datasets/exports |

### 14.2. Aggregated Data Still Requires Review

A bucket holding a single customer reveals their spend or activity. **Aggregates are not automatically anonymous**. Check group sizes, differencing risks, cross-tab linkability, and field labels by purpose.

### 14.3. Export Differs from Interactive Queries

Someone permitted to view a few UI rows may hold rights to **export the entire dataset** via a separate API. Audit query, export, download permissions, BI service accounts, and scheduled report recipients independently.

## 15. Region, Residency, Cross-Border, and Processor Boundaries

Sharing across cloud/SaaS can alter **storage, processing, backup, and remote-access locations**; an application's primary region rarely covers the entire data path.

Verify:

- Which region/project/account receives data objects?
- From where can support/processors/subprocessors access them?
- Are cross-region replicas, DR backups, or CDN edge caches active?
- Where do log/telemetry providers store metadata?
- Do regional settings govern **data at rest** only, or also processing and logs?
- Do external integrations onward-share or export data?
- What purposes and legal/processing bases are approved?
- Upon vendor exit, how are copies and backups handled?

### 15.1. Do Not Fabricate Universal Legal Rules

Cross-region transfer rules depend on **data categories, data subjects, contracts, laws, and applicable obligations**. Never claim all cross-region sharing is prohibited or that TLS alone makes it lawful.

### 15.2. An Approved Region Does Not Substitute for Recipient Approval

An app hosted in an approved region can still grant **overbroad cross-account roles** or share with an unapproved SaaS vendor. Region is **one policy dimension**, not the entire check.

## 16. Encryption, KMS, and Key Scope When Sharing

**Encryption in transit and at rest** matters, yet does not replace authorization or purpose controls:

| Control | Useful For | Does Not Guarantee |
|---|---|---|
| TLS/mTLS | Protecting transit channels | That the recipient is authorized |
| Storage encryption | Protecting stored bytes | That IAM/Decrypt holders cannot view raw data |
| Client-side encryption | Limiting raw exposure to storage hosts | That key holders/client copies cannot reshare |
| Envelope encryption | Managing DEK/KEK and key wrapping | That exported data cannot be duplicated |
| Per-scope KMS keys | Isolating tenant/asset blast radius | Purpose or field authorization |
| Key grant expiry | Time-bounding decryption | Erasure of plaintext downloaded pre-expiry |
| Tokenization | Curbing raw exposure on some paths | Low sensitivity—mappings/vaults/joins stay sensitive |
| Redaction | Serving filtered subsets | Clean source originals, search indexes, or backups |

### 16.1. Dual Authorization

A principal needs **both object read access and decryption permission** when KMS protects data. Audit both paths plus any proxy/service decrypting on callers' behalf. Never grant wildcard KMS Decrypt just to "fix" download errors.

### 16.2. Never Perform Ad-Hoc "Crypto Erasure" to Revoke a Share

If one key encrypts many documents or backups, destroying the key can destroy data still under retention. Before destructive key actions, review the **key graph, retention/holds, backups, approvers, and recovery impact**. Key destruction also cannot erase plaintext already downloaded.

### 16.3. Encryption Does Not Classify Data as Public

An encrypted file still contains personal data or secrets; classify by **underlying content, decryptability, and context**, not whether ciphertext looks random.

## 17. Decision Matrix: Choosing Sharing Methods by Classification and Purpose

Never select sharing mechanisms by convenience alone. A decision matrix guides owner reviews without replacing concrete policies and authorization.

| Content / Recipient | Potentially Better Approach | What to Avoid |
|---|---|---|
| Approved Public documents | CDN/public hosting with lifecycle | Mixing Confidential files under same prefix |
| Internal team reports | Named group, project-scoped view-only | Anyone links, overly broad groups |
| Confidential proof for one partner | Recipient-authenticated portal, time-bound grant | Anonymous links sitting in emails/traces |
| Restricted fields for case worker | Actor/tenant/field-scoped API + audit | Bulk downloads via shared service accounts |
| Partner needing only status | Minimal webhook/API projection | Full order PDFs or entities |
| BI needing metrics | Aggregated view with small-cell reviews | Sharing raw tables and credentials |
| Testing/vendor demos | Approved synthetic fixtures | Production snapshots |
| DR across approved accounts | Dedicated cross-account role, key/region/restore gates | Public backup buckets |
| Data under hold | Restricted evidence vault, purpose-based review | Public shares or blind deletion |
| Unclassified data | Quarantine/review, safe fallback | Defaulting to Public for speed |

### 17.1. Policy Decisions Beyond ALLOW/DENY

A policy engine can emit:

- **ALLOW_VIEW_MINIMAL:** return strictly a minimal projection.
- **ALLOW_TIME_BOUND:** issue a named grant with expiry and audit.
- **TRANSFORM_FIRST:** redact/mask/aggregate and inspect output first.
- **REQUIRE_OWNER_APPROVAL:** require sign-off from accountable owners.
- **RESTRICT_PENDING_CLASSIFICATION:** content or recipient unclear.
- **DENY:** lacks valid purpose, scope, or conditions.
- **REVOKE_EXISTING:** legacy entitlement exceeds scope or outlived purpose.
- **ESCALATE_LEGAL_OR_HOLD:** unresolved preservation or contractual question.

### 17.2. "Emergency" Does Not Bypass Authorization

Incident response may invoke an approved **break-glass process**, bounded by restricted roles, timeboxes, accountable owners, audits, and post-use reviews. Never turn break-glass into an unbounded public link.

## 18. Share Lifecycle: From Request to Expiry and Revocation

A share has its own lifecycle tracking **requester, approver, grant, recipient, evidence, and current state**.

~~~mermaid
flowchart TD
    A[Share requested] --> B[Verify actor, source, tenant, purpose]
    B --> C[Classify fields and check retention/hold]
    C --> D{Approved recipient and minimum scope?}
    D -->|No| E[Deny / review / transform]
    D -->|Yes| F[Issue scoped grant or data projection]
    F --> G[Verify effective permission]
    G --> H[Monitor access, downloads, changes]
    H --> I{Purpose active and grant valid?}
    I -->|Yes| H
    I -->|No| J[Revoke or expire access]
    J --> K[Verify access denied / copies tracked]
    K --> L[Close with evidence and residual risks]
~~~

### 18.1. Distinguishing Lifecycle Milestones

| State | Proven | Not Yet Proven |
|---|---|---|
| `REQUESTED` | Request submitted | Recipient authorized |
| `APPROVED` | Policy/owner approved exact scope | Grant provisioned |
| `GRANT_CREATED` | API/UI created grant or link | Effective across all access paths |
| `GRANT_VERIFIED` | Authorized test confirms exact access | Recipient read or copied data |
| `ACCESS_OBSERVED` | Reliable access event recorded | Viewer used data strictly within purpose |
| `RECIPIENT_COPY_KNOWN` | Download/export event observed | Absence of undetected copies |
| `REVOKE_REQUESTED` | Revocation command issued | Permissions actually dropped |
| `REVOKE_APPLIED` | Provider reports update applied | Downloads/offline copies erased |
| `REVOKE_VERIFIED` | Negative probes fail across scoped paths | All devices/external copies wiped |
| `DISPOSAL_RECONCILED` | Targets reconciled per policy | Uninventoried shadow copies discovered |

### 18.2. Creating a Grant Is Not Business Approval

An admin may technically succeed in creating a grant via API even when policy forbids that purpose. Never treat **`HTTP 200 grant created`** as evidence of data-owner approval.

### 18.3. Extensions Must Re-Evaluate Conditions

When a recipient asks for extra time, recheck **active purpose, updated classification, tenant scope, role status, holds, consent/contract context, and recipient trust**. Never auto-renew indefinitely just because initial approval passed.

## 19. Default-Deny and Sharing-by-Design

System defaults curb leaks before anyone ever clicks Share:

1. Create resources **private by default**, never public.
2. Disable external sharing **by default or restrict scope** per use case.
3. Require **named recipients or approved groups** for sensitive data.
4. Replace raw object links with an **authenticated download gateway** where session/recipient binding is needed.
5. Mandate recipient, purpose, and expiry on every share request.
6. Emit the **smallest viable data projection**.
7. Separate **edit/reshare/export** rights from basic viewing.
8. Issue grants with lifecycles and owners—not bare URL strings.
9. Re-evaluate shares automatically when labels, roles, tenants, or asset states change.
10. Scope app/service rights at resource level rather than tenant-wide for convenience.
11. Keep raw links/tokens out of debug and support logs.
12. Run automated verification and periodic access reviews.

### 19.1. Guarding Folder Inheritance

Moving a Confidential file into a folder already shared with customers should trigger **permission inheritance conflict checks** prior to saving or moving. Moving locations can silently act as a new share.

### 19.2. Copy and Rename Are Potential Sharing Events

Copying into a shared workspace, exporting CSVs, or transferring ownership exposes data without clicking the original Share button. DLP should monitor **create, copy, move, download, and sync** alongside grant changes.

### 19.3. Never Default Unlabeled Objects to Public

Missing classification should trigger **review/quarantine** or a safe restrictive baseline—never "unlabeled = public."

## 20. Recipients, Groups, Identities, and Entitlement Drift

A recipient may be:

- An authenticated internal user.
- An external guest account.
- A group whose membership changes over time.
- A service account or workload identity.
- An OAuth app holding delegated permissions.
- A trusted external organization/account.
- An anonymous link holder (unidentified).
- An integration provider or subprocessor.

### 20.1. Group Shares Drift Over Time

A group may have three reviewers today and dozens of employees tomorrow. Sharing to a group **automatically grants access** to future members. Audit **group ownership/membership, nested groups, dynamic rules, expiries, service principals**, and whether adding members requires reapproval.

### 20.2. JIT and Time-Bounded Access

For sensitive data, consider **just-in-time access** requiring fresh identity/task verification, automatic expiry, or explicit renewal. Still, JIT access can produce **downloaded copies**, requiring separate export governance.

### 20.3. Offboarding and Vendor Exit

When staff, contractors, or partners depart, revoke:

- Accounts and guest memberships.
- SaaS file/folder/workspace shares.
- OAuth app consents and refresh tokens where applicable.
- Cross-account role trusts and resource policies.
- Active signed URLs/tokens where revocable.
- API credentials, integration secrets, and KMS grants.
- Scheduled exports/webhooks and downstream jobs.
- Data copied to partner storage under contractual disposition.
- Existing offline syncs/downloads: document control limits and follow up with recipients.

Never declare someone "offboarded" merely because login was disabled.

## 21. Data Lineage of Copies Spawned During Sharing

Sharing spawns many **derived or physical copies**:

~~~text
Private PDF source
  -> SaaS shared file
      -> thumbnail / preview
      -> comments / mail notifications
      -> offline sync / download
  -> Document link
      -> URL preview / social crawler cache
      -> CDN edge cache
      -> browser cache / download manager
  -> Partner API
      -> provider request logs
      -> downstream DB / analytics
      -> retries / DLQ / backups
  -> Search/OCR
      -> indexed text / snippets / embeddings
  -> Observability
      -> access log / trace / error content
~~~

### 21.1. Revoking a Link Does Not Clear Derivatives

If a thumbnail sits in CDN caches, tightening the origin file ACL may not immediately purge cached edges. Understand **cache keys, private vs. public cache headers, invalidation capabilities, TTLs, and origin auth** per provider.

### 21.2. File Versions and Attachment History

Redacting a SaaS file can leave old unredacted **version history** intact; creating a new version via API might leave external guests able to read prior versions. Manage **per-version classification, permissions, retention, and purges**, not only `latest`.

### 21.3. Partner Storage Follows Independent Operations

After downloading a file, partners operate under their own **retention, backups, and subprocessor chains**. Source audits observe only **issuance, access, and delivery inside source boundaries**; never claim all external copies were erased without attestation/verification.

### 21.4. Deleting Copies Must Not Destroy Held Evidence

A held document must stay in an authorized vault, yet that never justifies keeping a **public SaaS share** open. Preserving evidence and revoking improper sharing are distinct decisions with separate scopes.

## 22. Audits, Logs, Telemetry, and Avoiding Extra Sensitive Copies

Audits must capture **who requested, who approved, who received access, which resource, which purpose, when, which actions, outcome, and verification method**—without dumping full payloads into SIEMs.

### 22.1. Recommended Audit Event Shape

~~~json
{
  "eventRef": "SHARE-EVENT-DEMO-041",
  "action": "GRANT_CREATED",
  "actorRef": "ACTOR-DEMO-3",
  "recipientRef": "PARTNER-REVIEWER-DEMO",
  "assetRef": "DOC-DEMO-041",
  "tenantRef": "TENANT-DEMO-1",
  "purposeRef": "delivery_dispute_review",
  "grantRef": "GRANT-DEMO-072",
  "policyVersion": "CLOUD-SHARE-V5",
  "time": "2026-11-30T08:00:00Z",
  "result": "SUCCESS",
  "evidenceRef": "EVID-DEMO-101"
}
~~~

This is a training structure, not a mandatory cloud provider schema. Because `recipientRef` and `assetRef` may still link back to individuals, protect audits with access controls, retention limits, integrity checks, and tenant isolation.

### 22.2. Never Log Bearer Capabilities

Full signed URLs, bearer tokens, OAuth codes, `Authorization` headers, session cookies, query signatures, cloud credentials, and encryption keys must stay out of logs and traces. Log **`grantRef`/`linkRef`, action, `targetRef`, status code, and sanitized failure reasons**.

### 22.3. Access Logs Have Blind Spots

A **download request** proves neither who read the file nor whether copies were deleted. An HTTP 200 API response shows delivery, while clients may still save offline, forward, or photograph screens. State conclusions strictly within **evidence capabilities**.

### 22.4. Trace Context Is Not Authorization

A `traceId` links `Share API -> storage gateway -> audit`, but does not prove caller authentication. Never derive permissions from **baggage `tenantId` or `traceparent`** headers—use trusted identity and asset-ownership checks.

## 23. DLP, CASB, SSPM, DSPM, and CSPM: Distinct Roles

Organizations often combine several security tooling layers:

| Category | Typical Scope | Limitations |
|---|---|---|
| **DLP** | Inspect/block sensitive content on share/egress | False positives/negatives, encrypted/unscannable files |
| **CASB** | Visibility and policy control over SaaS usage | API coverage and inline enforcement vary |
| **SSPM** | SaaS security posture: shares, grants, settings | Clean settings do not prove clean content |
| **DSPM** | Discover/classify data stores and exposure paths | May miss indirect copies and provider context |
| **CSPM** | Cloud infra config posture and public exposure | Insufficient for app-level auth or recipient purpose |
| **IAM governance** | Principal rights, groups, access reviews | Does not decide which specific fields to share |
| **Cloud DLP gateway** | Content inspection before share/export | Needs OCR/unstructured support and exception handling |
| **Audit/SIEM** | Analyzing share/download telemetry | Cannot observe local screenshots or external copies |

### 23.1. DLP Does Not Replace Data Minimization

If the Notification Service only needs order status, never broadcast full customer records hoping DLP catches leaks downstream. **Producer-side minimization** consistently outperforms downstream regex scanning.

### 23.2. Content Scanning Can Spawn New Copies

A DLP engine forwarding Restricted files to an external cloud scanner adds a new recipient. Apply **processor approval, region, retention, key scope, scanner output, and evidence controls**—never blindly expand data copies in the name of scanning.

### 23.3. Classification Drift and Inherited Permission Drift

When a file escalates from Internal to Restricted, re-evaluate active shares. When group memberships shift or folders move, effective access changes even if file labels stay fixed. Review **content classification and effective permissions** together.

## 24. Share Policy-as-Code for Cloud and SaaS

The pseudo-YAML below is **not directly executable** on any cloud provider; it expresses rules enforced across PDPs, gateways, IaC checks, SaaS APIs, and verifiers.

~~~yaml
policy_id: cloud_sharing_governance
version: 5
taxonomy_ref: approved_data_classification_v3

defaults:
  unclassified_data: restrict_and_review
  anonymous_share: deny_for_nonpublic
  missing_tenant_or_owner: deny
  unapproved_external_recipient: deny
  missing_purpose: deny
  missing_retention_or_hold_status: review
  raw_signed_url_in_logs: forbidden
  client_supplied_bucket_key: untrusted
  expired_grant: deny
  denied_share_evidence_contains_raw: forbidden

share_request_require:
  - verified_actor_and_workload
  - trusted_source_asset_ref
  - server_resolved_tenant_scope
  - current_classification_and_field_categories
  - approved_purpose_and_recipient
  - minimum_fields_and_actions
  - expiry_and_revocation_owner
  - retention_and_hold_evaluation
  - policy_version_and_evidence_ref

rules:
  - id: PUBLIC_RELEASE
    when:
      data_classification: Public
      owner_approved_publication: true
      content_and_metadata_reviewed: true
    actions:
      - publish_to_approved_public_endpoint
      - audit_public_release

  - id: SENSITIVE_PARTNER_SHARE
    when:
      data_classification_any: [Confidential, Restricted]
      recipient_type: external_named
    require:
      - trusted_recipient_identity
      - named_purpose_and_asset_scope
      - approved_protection_and_region
      - minimal_projection_or_redaction
      - short_lived_access_policy
      - no_unapproved_reshare
      - per_target_access_verification
    otherwise: deny_or_review

  - id: OAUTH_INTEGRATION
    when: { share_mechanism: oauth_connector }
    require:
      - app_publisher_review
      - approved_minimum_scopes
      - per_resource_authorization
      - token_storage_and_revoke_plan
      - recipient_copy_retention_review

  - id: CROSS_ACCOUNT_OR_REGION
    when:
      external_trust_boundary: true
    require:
      - trust_principal_review
      - key_grant_and_resource_policy_review
      - location_and_processor_approval
      - data_export_and_restore_plan

  - id: GRANT_EXPIRY_OR_REVOKE
    when:
      grant_not_currently_approved: true
    actions:
      - deny_serving
      - revoke_effective_grants
      - expire_urls_where_supported
      - invalidate_approved_caches
      - reconcile_downstream_copies
      - verify_access_denied

governance:
  require_per_target_evidence: true
  require_reapproval_after_scope_change: true
  verify_permissions_not_only_ui_labels: true
  allow_public_only_with_explicit_publication_decision: true
  audit_metadata_only: true
  preserve_hold_scopes_separately: true
~~~

### 24.1. Policies Require Enforcement Points

YAML alone neither blocks URLs nor revokes grants. Wire rules into **application auth, IAM, SaaS sharing APIs, storage policies, KMS, link brokers, export jobs, DLP, webhook producers, and restore workflows**, testing **effective behavior** beyond code reviews.

### 24.2. Never Substitute Classification for Tenant Isolation

Restricted data belonging to tenant B must never be shared with a tenant A actor even when both hold Restricted clearance. **Asset ownership and tenant constraints are mandatory**.

### 24.3. Exceptions Must Be Scoped and Time-Bounded

An owner granting a sharing exception must record **assets, recipient, actions, purpose, duration, compensating controls, and review date**—never "allow all external forever."

## 25. Java / Spring Boot: Service Boundary Checking Before Issuing Shares

The example illustrates the **request -> decision -> grant** boundary. It is not a full Spring Boot project; interfaces are domain abstractions requiring implementation, authentication, and testing. Never accept raw bucket paths, resource ARNs, or IAM policies from users.

~~~java
import java.time.Instant;
import java.util.List;

public record ShareRequest(
        String assetRef,
        String intendedRecipientRef,
        String purposeRef,
        List<String> requestedFieldRefs,
        Instant requestedExpiry) {}

public record ApprovedShareScope(
        String sourceAssetRef,
        String tenantRef,
        String recipientRef,
        String decisionRef,
        String policyVersion,
        List<String> allowedFieldRefs,
        Instant expiry) {}

public record IssuedShare(
        String grantRef,
        String state,
        Instant expiresAt) {}

public interface SharePolicy {
    ApprovedShareScope requireApprovedScope(
            AuthenticatedActor actor, ShareRequest input);
}

public interface SafeShareGateway {
    IssuedShare issueTimeBoundRecipientGrant(
            ApprovedShareScope approved);
}

public final class CloudSharingService {
    private final SharePolicy policy;
    private final SafeShareGateway gateway;

    public CloudSharingService(
            SharePolicy policy, SafeShareGateway gateway) {
        this.policy = policy;
        this.gateway = gateway;
    }

    public IssuedShare requestShare(
            AuthenticatedActor actor,
            ShareRequest input) {

        // Policy resolves tenant, owner, labels, and holds from trusted sources.
        ApprovedShareScope approved =
                policy.requireApprovedScope(actor, input);

        // Gateway issues grants strictly within approved scope;
        // never accepts raw object paths from clients.
        IssuedShare result =
                gateway.issueTimeBoundRecipientGrant(approved);

        // Do not emit signed URLs or signatures into audits here.
        // Grant created does not imply the recipient has accessed it.
        return result;
    }
}
~~~

### 25.1. Production Requirements

Add **idempotency keys, transactional outboxes, recipient auth, grant ownership, policy-version CAS, retries/backoff, provider-specific semantics, failure reconciliation, audits, and verifiers**. Bulk or Restricted operations often require **separation of duties**.

### 25.2. Direct Cloud Access Must Not Bypass the Service

Even if the application service enforces strict checks, staff may hold direct **console/IAM access** to buckets. Governance must cover data planes beyond the API: cloud admins, service accounts, backup operators, BI grants, direct signed URLs, and external groups.

### 25.3. Do Not Dump Raw Requests with `log.exception`

Request fields can contain tenant- or person-linkable refs. Log **`requestRef`, action, status, `decisionRef`, and sanitized failures**—never full tokens, URLs, raw asset bytes, or customer payloads.

## 26. SQL Ledger: Tracking Grants, Recipients, and Verification

Illustrative tables:

~~~text
data_assets(
  asset_ref, tenant_ref, owner_ref,
  category_refs, classification_ref,
  source_version, lifecycle_state
)

share_decisions(
  decision_ref, asset_ref, tenant_ref,
  purpose_ref, recipient_ref, approved_actions,
  approved_field_refs, policy_version,
  approved_by_ref, effective_at, expires_at
)

share_grants(
  grant_ref, decision_ref, provider_ref,
  provider_resource_ref, recipient_ref,
  grant_state, issued_at, revoked_at,
  last_verified_at, evidence_ref
)

share_access_events(
  event_ref, grant_ref, action_type,
  actor_ref, observed_at, result_code
)

share_copy_targets(
  copy_ref, grant_ref, target_kind,
  recipient_ref, retention_ref, state,
  evidence_ref
)

share_verification(
  evidence_ref, grant_ref, method_ref,
  effective_action, observed_state,
  policy_version, verified_at
)
~~~

### 26.1. Querying Grants Needing Review

~~~sql
-- Illustrative SQL; adapt timestamp/time zone semantics per DB.
SELECT
    g.grant_ref, g.recipient_ref, g.grant_state,
    d.expires_at, a.classification_ref
FROM share_grants g
JOIN share_decisions d
  ON d.decision_ref = g.decision_ref
JOIN data_assets a
  ON a.asset_ref = d.asset_ref
 AND a.tenant_ref = d.tenant_ref
WHERE g.grant_state IN ('ACTIVE', 'UNKNOWN')
  AND (
       d.expires_at < CURRENT_TIMESTAMP
       OR a.lifecycle_state = 'RESTRICTED_OR_DELETE_PENDING'
      );
~~~

**Do not auto-revoke from a single query** over unverified states; treat this as a reconciliation report. Revocation workflows must apply actor/resource/policy checks, holds, and grant versions to avoid breaking valid workflows.

### 26.2. Idempotent Revoke Transition

~~~sql
UPDATE share_grants
SET grant_state = 'REVOKE_REQUESTED'
WHERE grant_ref = :trusted_grant_ref
  AND grant_state = 'ACTIVE'
  AND EXISTS (
    SELECT 1
    FROM share_decisions d
    WHERE d.decision_ref = share_grants.decision_ref
      AND d.tenant_ref = :verified_tenant_ref
  );
~~~

This is **pseudo-SQL**; real implementations require auth, optimistic locking, actor audits, and provider reconciliation. Updating DB state does not prove the cloud provider revoked effective access yet.

## 27. Revocation Semantics: What Is Actually Revoked?

Revocation spans distinct layers:

| Layer | Verifiable Outcome | What Not to Infer |
|---|---|---|
| Application share record | Grant state updated | Cloud permissions dropped |
| SaaS ACL/group | Named recipient removed | External copies/forwarded messages deleted |
| Cloud IAM/policy | Principal denied `GetObject` in probes | Cached tokens/sessions ended everywhere |
| KMS grant | Cannot decrypt new objects | Prior plaintext copies vanished |
| Signed URL | Expired or token invalidated per provider | Cached responses/downloads disappeared |
| CDN/API cache | Entries invalidated/expired | Browser or external caches cleared |
| OAuth app access | Token/grant revoked | App's already-synced database deleted |
| Partner copy | Partner confirms handling | All onward subprocessors verified |
| Backup/restore | Restore gate blocks stale grants | Physical snapshots erased |
| Viewer UI | Link returns access denied | Viewer discarded saved screenshots/files |

### 27.1. Risk-Based Revocation Sequence

~~~text
Business grant no longer authorized
 -> enforce application read deny
 -> revoke SaaS/IAM/object/link permissions
 -> revoke OAuth/key permissions when applicable
 -> invalidate controlled caches
 -> verify effective deny on each serving path
 -> notify downstream recipients and reconcile copies
 -> track backup/retention/disposal separately
 -> close only scope with verified evidence
~~~

### 27.2. Do Not Use "Delete Source Object" as the First Reflex

If an object is needed for evidence or legitimate Customer A workflows, **remove Recipient B** instead of destroying the shared source object. Evaluate scope and preservation holds prior to destructive steps.

### 27.3. Stale Authorization After Restore

Pre-revocation SaaS exports, IAM policies, or DB snapshots can resurrect legacy grants upon recovery. Restore runbooks must reapply the **current authorization/revocation ledger** and verify permissions before serving traffic.

## 28. Monitoring and Detecting Abnormal Sharing

**Cloud sharing** often creeps open incrementally: a guest joins a group, a file moves folders, an OAuth app receives wide scopes, or scheduled exports start firing.

### 28.1. Signals Worth Monitoring

| Signal / Metric | Operational Question | Limitation |
|---|---|---|
| Publicly accessible sensitive assets | Are any Confidential objects anonymously reachable? | Scanners miss some indirect paths |
| Anyone links created | How many open links appeared? | A valid Public brochure link is not an incident |
| External recipients | New external domains/recipients/apps? | Domain allowlists do not prove valid purpose |
| Ownerless share grants | Which grants lack a sponsor or data owner? | Review first; do not auto-delete blindly |
| Expired grants still active | Which past-due grants remain unrevoked? | DB expiry does not guarantee effective deny |
| Cross-account trust drift | Did principals/trust policies change? | May stem from authorized maintenance |
| Expanded OAuth scopes | Which apps requested broader rights? | Consent history differs from source asset scope |
| Bulk downloads/exports | Unusual download rates or volumes? | Investigate before concluding malicious intent |
| Link creation -> download delay | When were documents accessed? | Anonymous links do not prove reader identity |
| Public bucket/ACL regression | Did IaC or posture widen exposure? | Verify service/provider context |
| Cross-region copy drift | Did data move to unapproved regions? | Single-location signal is not automatic legal proof |
| DLP violations | Raw PII/secrets in shares/exports? | False negatives and encrypted files |
| Missing classification | Which assets lack reliable labels? | Never default to Public |
| Unknown external copies | Are providers/recipients outside lineage? | Inventories always have blind spots |
| Revocation verification backlog | Revoked grants lacking deny probes? | Revoke API ACK alone is insufficient |
| Overdue share exceptions | Expired special exceptions? | Never auto-extend indefinitely |
| Key decrypt/export grants | Who holds raw decryption paths? | Encryption at rest does not replace IAM |
| Restore access regression | Did recovery revive legacy grants? | Requires live DR drills |
| Telemetry leakage | Signed URLs/tokens in logs/traces? | Zero regex hits do not prove cleanliness |

### 28.2. Alert by Risk, Not Volume Alone

A thousand views of a Public brochure may be normal, while one anonymous Restricted file demands immediate action. Risk scoring blends **classification, recipient, anonymous reachability, action scope, data volume, location, timing, existing controls**, and confidence.

### 28.3. Minimize Monitoring Telemetry Too

Security analytics can inadvertently mirror raw filenames, signed URLs, customer IDs, and document snippets. Log **`assetRef`, `principalRef`, policy rule, action, timestamp, status, and risk tier** instead of full URLs/payloads, with proper dashboard access and retention.

## 29. Incident Response for Improper Cloud Sharing

Common scenario: a Confidential document sits in an anyone-with-link folder whose URL leaked into emails or logs. Remediation requires far more than flipping visibility back to Private.

### 29.1. Suggested Procedure

1. **Identify detection source:** DLP alert, public-access scanner, audit, user report, or provider notice.
2. **Verify scope:** asset/object/version, tenant, classification, URL/grant, recipient, region, and timeframe.
3. **Contain:** restrict public/guest access, disable unsafe links, pause exports, or revoke tokens under proper authority.
4. **Preserve evidence safely:** retain grant/access logs, decisions, and policy versions—never paste raw sensitive files into tickets.
5. **Investigate actual access:** review download/log/API telemetry within observability limits, distinguishing "accessible" from "accessed."
6. **Trace copies:** CDN/previews/caches, email/chat, partners, OAuth apps, local syncs, and backups.
7. **Handle credentials:** if tokens/keys leaked, rotate/revoke and bound blast radius.
8. **Assess notification duties:** privacy/legal/security teams evaluate policies, contracts, and laws—never guess arbitrary deadlines out of context.
9. **Fix root causes:** sharing defaults, IAM, projections, DLP, review gates, tests, or misconfigurations.
10. **Verify containment:** probe anonymous, wrong-tenant, old-link, and effective permissions.
11. **Track residual risk:** downloaded copies, unknown recipients, external provider attestations.
12. **Close conditionally:** per-target evidence, accountable owners, and follow-up actions.

### 29.2. Never Promise Internet-Wide Erasure

If bots crawled a public URL or users downloaded files, revoking source grants **cannot guarantee erasure of every external copy**. Incident reports must log **known exposure, observed downloads, unknown copies, and containment state** instead of masking gaps behind "Done."

### 29.3. Evidence and Preservation Holds

Incidents often trigger preservation rules. Shut down unsafe sharing while **protecting forensic evidence and held records from blind deletion**. Isolate restricted evidence vaults from general collaboration workspaces.

### 29.4. Common Process Root Causes

- UI defaults to anyone-with-link.
- Unreviewed folder inheritance and group drift.
- Scripts minting long-lived signed URLs.
- API serializers returning whole entities.
- Over-scoped OAuth apps.
- Developers opening buckets to "fix 403."
- External guests lacking expiry/reviews.
- Backup restores reapplying stale policies.
- DLP skipping PDF/OCR or hidden layers.
- Alerts firing with no accountable owner.

## 30. CI/CD, IaC, and Test Environments for Cloud Sharing

Check sharing policies **before deployment** and on changes—not only after incidents.

### 30.1. Preventive Pipeline Controls

- Scan IaC for public grants, wildcards, and overly permissive trust policies.
- Require approvals for **new external principals, public endpoints, or cross-region copies**.
- Enforce private-by-default tests on buckets/containers.
- Validate KMS key policies and service-account scopes.
- Block hardcoded access keys and signed URLs in repositories.
- Prohibit copying production snapshots to staging/dev without approved exceptions.
- Use **synthetic fixtures**, sandbox object stores, and mock partner APIs.
- Apply TTL/cleanup rules to test buckets/objects and test credentials.
- Verify deployments creating/moving objects do not turn them public.
- Confirm failed IaC rollouts leave no open resource policies behind.
- Version resource/grant policies so rollbacks do not resurrect wide permissions.

### 30.2. Pseudo-IaC Review Spec

~~~yaml
resource_class: cloud_object_storage
asset_purpose: proof_of_delivery_evidence
default_access: private
public_access_policy: blocked_unless_approved_public_release
policy_constraints:
  - no_anonymous_read_for_nonpublic
  - no_wildcard_decrypt_grants
  - approved_region_only
  - encrypted_at_rest
  - grant_tenant_scope_required
  - audit_share_and_access_events
lifecycle:
  retention_ref: evidence_storage_lifecycle
  hold_check_before_delete: required
testing:
  deny_anonymous_get: required
  deny_other_tenant_get: required
  deny_overbroad_list: required
  verify_revoked_access: required
~~~

This is an educational spec, not directly runnable Terraform or CloudFormation. In real stacks, validate exact provider resource schemas and effective policy behavior.

### 30.3. Test in Isolated Environments

Integration tests can upload a **private synthetic object** and run anonymous `GET`, wrong-account `GET`, and approved-recipient `GET`. Never expose real production documents on public links "to see if they leak."

### 30.4. Rollbacks Carry Permission Risks

Rolling back an IaC release can re-open legacy bucket policies or trust rules. Rollback runbooks must reconcile against the **current revocation, classification, and share decision ledger** rather than assuming prior configs were safe.

## 31. Cloud Sharing in AI, OCR, Analytics, and Synthetic Data

Cloud sharing occurs indirectly whenever data feeds **AI prompts, OCR APIs, RAG pipelines, embedding services, BI connectors, or synthetic data generators**.

### 31.1. An AI Provider Is a Recipient, Not Just an API Call

An AI request flows through **prompt builders, logs, model gateways, remote providers, tool calls, trace contexts, response caches, and vector indexes**. Assess:

- Is raw data needed, or do schemas/metadata/synthetic samples work?
- Which specific fields are strictly required?
- Are provider, account, region, model, and service tier approved?
- How are inputs, outputs, and logs retained or reused per contract/config?
- Are deletion, auditing, and onward-copy controls supported?
- Do RAG chunks, embeddings, and citations pose linkability risks?
- Are tenant isolation and authorization enforced inside retrieval tools?
- Could model outputs regurgitate raw content or secrets?

### 31.2. Synthetic Does Not Default to Public

Generators trained on real data can memorize records; evaluate **duplicates/near-duplicates, membership inference, and output privacy** before approving external sharing. For QA, rule-based fixtures built without production sources are often safer.

### 31.3. Dashboards and AI Tools Can Spawn New Copies

A public-looking BI dashboard might allow full underlying dataset exports; an LLM tool might invoke export APIs via an overprivileged service principal. Bind **tool authorization to user/tenant/purpose** and field/row caps instead of relying on prompt instructions.

### 31.4. Keep Unverified Data Out of Public Demos

If data derives from production without complete privacy assessment, use **verified synthetic placeholders** or stay inside authorized environments. Never "upload it to a demo SaaS" just to test whether it contains sensitive information.

## 32. Verification: Proving Sharing and Revocation Per Target

A verification plan must distinguish:

1. **Authorization decision:** valid actor, tenant, source asset, purpose, and recipient?
2. **Classification/field projection:** strictly needed data, no banned raw fields?
3. **Grant creation:** exact resource/version, actions, expiry, keys/regions?
4. **Effective allow:** can the approved named recipient execute permitted actions?
5. **Effective deny:** are anonymous, wrong-tenant, revoked guest, and expired-link probes blocked?
6. **Parent/side paths:** any bypasses via folder inheritance, direct APIs, service accounts, cross-account roles, or backup restores?
7. **Content verification:** any unhandled sensitive data in PDFs, OCR, metadata, versions, or search previews?
8. **Exports and logging:** zero raw signed URLs/secrets in APMs, browser referrers, or tickets?
9. **Recipients and copies:** partner `ACK`/`APPLIED`/`VERIFIED`, offline copies, or unknowns recorded distinctly?
10. **Lifecycle:** expiry, revocation, owner changes, holds, and deletions verified?
11. **Caches/CDNs:** sensitive responses stopped outside policy?
12. **Evidence:** method, environment, policy version, `targetRef`, timestamp, verifier identity?
13. **Rechecks:** triggered after label, group membership, restore, provider, or incident changes?

### 32.1. Evidence Matrix

| Target | Test | Provable Status |
|---|---|---|
| SaaS file | Guest view/anonymous deny | `EFFECTIVE_ACL_VERIFIED` |
| Bucket object | IAM allow+deny scoped GET | `RESOURCE_ACCESS_VERIFIED` |
| KMS | Approved vs. unapproved decrypt principal | `KEY_ACCESS_VERIFIED` |
| Signed URL | Allowed actions, expiry/redirects | `TOKEN_SCOPE_VERIFIED` |
| Share broker | Wrong-tenant and stale-grant deny | `APPLICATION_PEP_VERIFIED` |
| Cloud warehouse | View/row/column and export rights | `DATA_PROJECTION_VERIFIED` |
| OAuth app | Scopes, tokens, revocation | `CONNECTOR_ACCESS_RECONCILED` |
| CDN | Invalidation and origin auth | `CACHE_SERVING_VERIFIED` |
| Partner storage | Agreement + evidence | `EXTERNAL_COPY_STATUS_KNOWN` |
| Backup restore | Current grants and deletions reapplied | `RESTORE_POLICY_GATE_VERIFIED` |
| Audit | Event integrity + metadata minimization | `EVIDENCE_PIPELINE_VERIFIED` |

### 32.2. Probe with Synthetic Identities and Authorized Canaries

Use **test tenants A/B, fake documents, and sandbox principals**. Never place private production files behind public test links. Run negative tests directly against **APIs/storage endpoints**, not just the UI.

### 32.3. "Access Denied" Is Not Physical Erasure

A revoked link returning 403 proves that serving path failed closed in tests—it never proves bytes vanished from backups. If a provider reports deleted while app caches keep serving the file, that is a **partial outcome**.

### 32.4. Post-Revocation Verification Tests Behavior, Not DB Flags

A grant row marked `REVOKED` while cloud IAM still grants another principal read access fails verification. Audit the **effective authorization graph** and asset scope, keeping unknown/unverifiable external targets out of `VERIFIED`.

## 33. End-to-End Cloud Sharing Test Suite

| Scenario | Expected Outcome |
|---|---|
| Approved Public brochure | Published publicly per owner decision and lifecycle |
| Public link requested for Restricted PDF | `DENY`, no URL generated |
| File missing classification | Restrict/review; never default Public |
| Tenant A user requests Tenant B file | `DENY`, ignore request `tenantRef` |
| Authorized user checks status | Returns minimal fields only |
| User holds clearance but not case access | `DENY` per purpose/record rules |
| Admin adds public bucket wildcard | IaC/policy guardrail catches it |
| Object prefix `private` carries public ACL | Effective probe catches it |
| Anonymous GET to Confidential object | `DENY` |
| Wide KMS grant despite narrow object IAM | Security review flags it |
| Expired signed URL | Denied per provider mechanism |
| Signed URL forwarded | Threat model highlights bearer risk; never claim recipient-auth |
| Signed URL in APM trace | Redaction/linting fails before external export |
| Browser referrer carries URL token | Egress/leak test flags it |
| CDN serves cached PDF post-revocation | Invalidate/deny; stay partial until verified |
| Folder moved into shared workspace | Re-evaluate inherited permissions |
| External guest sits inside nested group | Effective membership review catches it |
| OAuth app requests all-files for one file | Scope review denies/flags |
| App uses refresh token post-offboarding | Revocation/token test catches it |
| Cross-account role trusts wildcard | `DENY`/review |
| Cross-region copy outside allowlist | Policy blocks/reviews |
| Warehouse view exposes phone numbers | Field projection test fails |
| Export API bypasses UI row filter | `DENY` wrong tenant |
| BI aggregate isolates one subject | Small-cell inference review triggers |
| Partner webhook sends full entity | Contract test fails |
| Webhook retry/DLQ retains raw contacts | Minimization/retention test flags |
| Share approval lacks an owner | `REVIEW_REQUIRED` |
| New hold arrives pre-cleanup | Stops destructive disposition |
| Revocation job retries post-timeout | Idempotent state reconciliation |
| SaaS provider returns revoke ACK | Does not auto-mark `VERIFIED` |
| Guest downloaded prior to revocation | Copy tracked; no false recall claim |
| Legacy file version remains unredacted | Version/preview review fails |
| Exported PDF hides OCR metadata | DLP/content scan detects |
| Group membership shifts post-share | Access drift/reapproval triggers |
| Old IaC rollback restores broad role | Current ledger reapplied |
| Restored snapshot contains legacy ACL | Reconciled prior to serving |
| Object key embeds customer email | Metadata privacy test fails |
| QA staging holds prod customer backup | Disqualified as synthetic test data |
| External AI tool uses tenant-wide account | Tool authorization `DENY` |
| Share audit log records bearer secret | Logging test fails |
| Access blocked in UI only; direct GET open | Effective security test fails |
| CDN preview indexed by search engine | Exposure review and takedown triggered |
| Policy engine down on Restricted data | Fails closed/restricts safely |
| Bulk export exceeds quota | Approval, throttling, and field caps apply |
| Link extension after purpose ends | Re-evaluated/denied |
| Same recipient display name, wrong identity | Strong identity binding prevents mismatch |
| DLP yields zero hits on encrypted unknown file | Never auto-marked clear |
| Source deleted while partner copy remains | Marked `PARTIAL`/`EXTERNAL_PENDING` |
| Retired service account keeps KMS decrypt | Offboarding drift test fails |
| Publicly shared template contains real sample | Content/provenance review flags |
| Error handler logs full object on HTTP 403 | Sensitive logging test fails |

### 33.1. Given–When–Then

~~~text
Given:
  - Tenant A and Tenant B both have local orderRef=041
  - Actor A is authorized to view status strictly within Tenant A
When:
  - Actor A requests sharing Tenant B's PDF
Then:
  - Server-side ownership lookup rejects the request
  - No signed URL or guest ACL is created
  - Audit logs assetRef and safe reason, never raw PDF

Given:
  - Confidential document was shared with an external reviewer
  - Review purpose expires
When:
  - Grant expiry/revocation job executes
Then:
  - Application and provider permissions are revoked
  - Anonymous/reviewer probes confirm access denied
  - Prior downloads are tracked separately
  - Overall state stays unverified if downstream copies remain pending

Given:
  - Signed URL contains a query signature
  - HTTP clients and APM emit spans/logs
When:
  - Recipient downloads the document
Then:
  - Raw URL/signature is stripped from telemetry
  - grantRef and status code are kept for investigation
  - Redirects never forward tokens to untrusted hosts

Given:
  - Restricted DOC is placed into a SaaS folder
  - Folder is already shared with an external group
When:
  - User saves/moves the file into the folder
Then:
  - Effective ACL inheritance is evaluated
  - Policy blocks or requires approval/scope restriction
  - Never assume a correct file label guarantees safe folder permissions

Given:
  - Disaster recovery restores a pre-revocation snapshot
When:
  - Service prepares to reopen traffic
Then:
  - Current share decision/revocation ledger is reapplied
  - Cross-account/key grants and link brokers are revalidated
  - Negative access probes pass before serving traffic
~~~

## 34. Case Study: Sharing Delivery Proofs and Order Status

A logistics platform manages:

~~~text
orders(
  order_ref, tenant_ref, customer_ref,
  recipient_phone, delivery_address,
  status, delivery_note
)

delivery_evidence(
  document_ref, tenant_ref, order_ref,
  pdf_object_ref, classification, version
)

share_requests(
  request_ref, asset_ref, actor_ref,
  recipient_ref, purpose_ref, requested_action
)

share_decisions(
  decision_ref, tenant_ref, asset_ref,
  approved_scope, policy_version, expiry
)

share_grants(
  grant_ref, decision_ref, provider_target_ref,
  state, issued_at, revoked_at, verification_ref
)
~~~

### 34.1. Initial State

- **Order Service** holds raw phones, addresses, notes, and status.
- **Document Service** renders delivery-proof PDFs, some containing photos, signatures, or OCR text.
- **Support** looks up documents while resolving complaints.
- **Couriers** only need assigned-order details during active windows.
- **Logistics partners** only need status plus occasional dispute proof.
- **Cloud object bucket** is private by default, yet someone added a public policy on a test prefix.
- **SaaS workspace** has a "Partner shared" folder; Confidential files got copied into a folder holding a wide guest group.
- **Share API** issues long-lived signed URLs and logs full URLs inside error traces.
- **Warehouse** exposes a dashboard exporting raw rows.
- **OCR search index** and **CDN thumbnails** retain older file versions.
- **Cross-region backups** and provider logs carry distinct retention rules.
- **SaaS OAuth integration** holds read-all across all files rather than one folder.
- After a partner contract ends, their guest account is disabled while **role trust and app tokens stay active**.
- Some proof documents sit under **preservation holds** and cannot be blindly purged.

### 34.2. Asset Lineage

~~~mermaid
flowchart TD
    A[(Orders source)] --> B[Document renderer]
    B --> C[(Private PDF bucket)]
    C --> D[SaaS external folder]
    C --> E[Authenticated share gateway]
    C --> F[OCR / search]
    C --> G[CDN thumbnail]
    C --> H[Backup / DR]
    E --> I[Named partner reviewer]
    I --> J[Partner download / onward copies]
    A --> K[Status-only webhook]
    L[Data classification and share policy] --> E
    L --> D
    M[Grant and copy ledger] --> E
    M --> I
    M --> J
~~~

### 34.3. Per-Recipient Design Decisions

| Recipient | Data Actually Needed | Better Sharing Mechanism |
|---|---|---|
| Customer | Own order status | Authenticated API; no raw internal notes |
| Assigned courier | Delivery fields for assigned stops | Time-bound app view, no bucket list rights |
| Support case worker | Exact case evidence, role-scoped fields | Authenticated viewer + audit |
| Status-tracking partner | `OpaqueShipmentRef` + status/timestamp | Scoped webhook, no full entity |
| Dispute-review partner | Reviewed/redacted document version | Named grant/portal, expiry, recipient controls |
| BI analyst | Status/zone aggregates | Authorized view with small-cell checks |
| QA/vendor demo | Synthetic fixtures | Never use production PDFs |
| DR operator | Recovery backups | Isolated restore role, reapply grants/holds |

### 34.4. Implementation Runbook

1. Inventory object assets, version IDs, field labels, owners, tenants, holds, and downstream copies.
2. Verify actor/recipient purpose, authentication, and source asset ownership.
3. Serve **minimal projections** for status; generate PDFs only when purpose truly requires them.
4. Scan/review PDF **pages, OCR text, metadata, EXIF, and attachments** before external sharing.
5. Audit inherited SaaS folder ACLs, external guests, and OAuth scopes.
6. Close off-purpose public bucket prefixes; move authorized content into private scopes.
7. For sensitive documents, prefer authenticated portals; use signed URLs only where immediate recipient binding isn't needed and semantics fit.
8. Keep signed URL lifetimes short and exclude full URLs from APM, referrers, chats, and tickets.
9. Review service roles, cross-account trusts, IAM `GetObject`, KMS `Decrypt`, and exports.
10. Separate partner status webhooks from proof-file sharing; never emit full `OrderEntity`.
11. For BI, enforce views/aggregates with row/column rules and differencing reviews.
12. Record share decisions and `grantRef`s by tenant/asset/action/purpose/expiry.
13. Run positive/negative permission tests across gateway, direct object APIs, SaaS, and OAuth.
14. Review CDN/previews/OCR/indexes/versions, external downloads, and backup rules.
15. When purpose ends, revoke named grants, URL access, app tokens, and role trusts.
16. For held documents, keep them in restricted evidence vaults while revoking expired shared views.
17. Drill restores to prove stale grants and unredacted versions stay unserved.
18. Reconcile external partner copy status, leaving `UNKNOWN`/`PENDING` when attestations are missing.
19. Add IaC guardrails, restrictive sharing defaults, DLP/classification triggers, and monitoring.
20. Close reviews strictly per **verified target evidence** without claiming every copy vanished.

### 34.5. Illustrative Share Decision JSON

~~~json
{
  "shareRef": "SHARE-DEMO-072",
  "sourceAssetRef": "DOC-DEMO-041",
  "tenantRef": "TENANT-DEMO-1",
  "sourceVersion": "V3",
  "classification": "Confidential",
  "purposeRef": "proof_of_delivery_dispute_review",
  "recipientRef": "APPROVED-PARTNER-REVIEWER",
  "allowedActions": ["VIEW_MINIMAL_EVIDENCE"],
  "redactionProfileRef": "POD-EXTERNAL-V2",
  "expiresAt": "2026-12-07T00:00:00Z",
  "authorizationDecisionRef": "DECISION-DEMO-5",
  "grantState": "ACTIVE_VERIFIED",
  "copyReviewState": "EXTERNAL_ACK_PENDING",
  "evidenceRef": "EVIDENCE-DEMO-101"
}
~~~

Contains no raw phones, addresses, signatures, or full signed URLs. Placeholder values are illustrative only; this JSON is not an authorization token. `ACTIVE_VERIFIED` holds only after effective permission testing.

### 34.6. Evaluating Results

Sample outcome summary:

~~~text
STATUS_API:              VERIFIED (recipient-specific fields)
DOCUMENT_GATEWAY:        VERIFIED (named access and wrong-tenant deny)
BUCKET_PUBLIC_EXPOSURE:  REMEDIATED + NEGATIVE_TEST_PASSED
SAAS_FOLDER_ACL:         PARTIAL (external group membership review)
OAUTH_CONNECTOR:         REVOKE_PENDING
PARTNER_DOWNLOADED_PDF:  EXTERNAL_CONFIRMATION_PENDING
CDN_PREVIEW_CACHE:       IN_VALIDATION
BACKUP_SNAPSHOT:         RETAIN_UNDER_APPROVED_POLICY
RESTORE_GATE:            PENDING_DR_TEST
OVERALL:                 PARTIAL
~~~

**Never mark the whole workflow `VERIFIED`** while external groups, OAuth connectors, or CDNs remain unreconciled. Keeping source backups under valid retention is not an error, provided controls and restore reconciliation exist.

### 34.7. Practice Questions

1. Why does a signed URL fail to bind recipient identity like an authenticated portal?
2. Does an expired link delete files already downloaded?
3. If a UI hides the Download button, can data still be copied?
4. How can a trusted cross-account role create a confused deputy risk?
5. If a Restricted file sits inside an externally shared folder, does its label block access?
6. What separates a created grant from verified effective access?
7. Why must a status webhook never send a full order entity?
8. When can raw data inside an analytics dashboard leak through exports?
9. Why is naming an object prefix `private` insufficient protection?
10. Which regions or providers must be reviewed when CDNs and DR are active?
11. Beyond a contractor's guest account, what else must be revoked on offboarding?
12. Why does OAuth consent never substitute for business data-owner approval?
13. Where can a new recipient arise during DLP scanning?
14. If search engines crawled a public link, what must the incident report capture?
15. Under a preservation hold, should you revoke external shares or delete the source?
16. How can restores revive both old grants and deleted data?

## 35. Common Cloud Sharing Mistakes

**Mistake 1 — "An unguessable link equals authentication."** Bearer links get forwarded, logged, or opened by unapproved parties.

**Mistake 2 — "An expired signed URL means the file is gone."** Prior downloads, CDN edges, and backups persist independently.

**Mistake 3 — "The Restricted file label blocks access by itself."** You need effective IAM, SaaS ACLs, API PEPs, and testing.

**Mistake 4 — "Putting files in a private folder is enough."** Folders/prefixes are not security boundaries; inspect inheritance and resource policies.

**Mistake 5 — "It's encrypted, so it's safe to share."** KMS decryption rights, purpose, and recipients still need approval.

**Mistake 6 — "Admin consent lets the app read all data."** Business ownership and data minimization still apply.

**Mistake 7 — "This group has only a few people, so it's forever safe."** Group memberships expand over time.

**Mistake 8 — "Hiding the Download button prevents copying."** Screenshots, clipboard copy, and offline sync still work.

**Mistake 9 — "Disabling the guest account completes offboarding."** App tokens, role trusts, key grants, and external copies may linger.

**Mistake 10 — "The bucket is private, so a broad API service account is fine."** Confused-deputy flaws and direct exports still expose data.

**Mistake 11 — "No download event means nobody viewed it."** Telemetry misses previews, forwards, and external caches.

**Mistake 12 — "Zero DLP matches prove there is no PII."** Hidden metadata, OCR text, encrypted archives, and false negatives remain.

**Mistake 13 — "Sending the full PDF is easiest."** Recipients may only need order status or a redacted excerpt.

**Mistake 14 — "Share once and forget it."** Purposes, expiries, labels, groups, vendors, and asset states drift.

**Mistake 15 — "Checking UI permissions is enough."** Test direct APIs, KMS, versions, aliases, and external provider paths.

**Mistake 16 — "Restoring brings back valid permissions."** Snapshots carry stale grants and records needing reconciliation.

**Mistake 17 — "GDPR or other laws specify one universal day count."** Retention depends on context—never invent arbitrary day counts.

**Mistake 18 — "Only the source file is sensitive."** Previews, thumbnails, OCR indexes, logs, CSVs, and backups carry sensitive data too.

**Mistake 19 — "Anyone with clearance can view it."** Tenant isolation, record ownership, purpose, and action rights apply separately.

**Mistake 20 — "A provider ACK proves data deletion."** ACKs are milestones; verify outcomes within real capability limits.

## 36. Cloud Sharing Implementation Checklist

- **Inventory:** source assets, versions, owners, lineage, and target copies mapped.
- **Classification:** authoritative category/labels; never default missing labels to Public.
- **Purpose:** every share tied to an approved reason, recipient, and business workflow.
- **Minimal data:** field/row/document projections instead of default full entities.
- **Tenant boundary:** actor and asset tenants derived server-side; cross-tenant denied.
- **Named identity:** recipients authenticated; group memberships reviewed.
- **Public sharing:** restricted strictly to Public assets with explicit publication approval.
- **SaaS ACLs:** folder/workspace inheritance, guests, and edit/reshare/download rights reviewed.
- **Cloud storage:** bucket/ACL/IAM, object versions, access points, and private defaults verified.
- **Cross-account:** trusted principals, session conditions, and action/resource scopes constrained.
- **Signed URLs:** scoped purpose, actions, short expiry, referrer/log/cache hygiene, and revoke behavior.
- **OAuth apps:** consents, scopes, token lifecycles, app publishers, and offboarding covered.
- **APIs/webhooks:** recipient-specific DTOs, retry/DLQ retention, and zero raw secrets.
- **Analytics/BI:** authorized views, row/column rules, aggregates, and export limits enforced.
- **AI/OCR:** source minimization, provider/region approval, and model/output copy governance.
- **Location:** regions, subprocessors, backups, and CDNs assessed against applicable policy.
- **Encryption:** KMS key access, TLS, plaintext copies, and crypto-erasure limits handled.
- **Transformations:** masking/redaction/aggregation reviewed—never auto-labeled Public.
- **Lifecycle:** approved expiries, renewal reviews, revocation owners, and copy retention.
- **DLP:** inspects content, attachments, and OCR, routing uncertain/encrypted files to review.
- **CASB/SSPM/DSPM/CSPM:** used for posture/discovery alongside, not replacing, app PEPs.
- **Audits:** metadata-only, excluding full signed URLs and credentials.
- **Monitoring:** catches anonymous exposure, external grants, overdue reviews, and revocation drift.
- **Verification:** positive and negative probes across UI, APIs, and direct storage paths.
- **External copies:** `ACK`/`APPLIED`/`VERIFIED` tracked distinctly; onward sharing within scope.
- **Backups:** retention, holds, and restore reapplication of current grant/deletion ledgers.
- **Incidents:** containment, safe evidence, root remediation, and residual-risk tracking.
- **CI/IaC:** static policy scans and synthetic sandbox tests.
- **Offboarding:** guests, groups, OAuth grants, cross-account trusts, keys, and exports revoked.
- **Exceptions:** scoped with owner, duration, compensating controls, and review date.
- **Closure:** `UNKNOWN`/`PARTIAL` never promoted to `VERIFIED` prematurely.
- **Next review:** triggered on label, recipient, vendor, purpose, folder, region, key, or schema changes.

## 37. Summary

**Cloud sharing** encompasses granting access or transferring data via object storage, SaaS workspaces, cloud IAM, signed URLs, APIs, OAuth apps, analytics, and onward processors. Exposure extends far beyond a public link: **folder ACLs, service principals, role trusts, KMS grants, exports, previews, CDNs, backups, telemetry, and recipient copies** all expand access boundaries.

An effective practice chain runs: **inventory assets and classification -> verify actor/tenant/recipient/purpose -> select minimal fields/rows/document versions -> choose a scoped sharing channel with clear lifecycle -> enforce IAM/SaaS ACL/API/KMS/region controls -> test effective allow/deny -> record grants and access evidence -> monitor drift -> expire/revoke grants -> reconcile caches, recipient copies, retention, holds, and restores**.

The intended result ensures recipients **reach only what an approved task requires**, resources never become unintentionally public, temporary grants never harden into permanent rights, and revocation is **verified across every access path**. For copies outside direct control, candidly log **`PENDING`/`UNKNOWN` or residual risk** rather than treating a Revoke click as proof all copies vanished.
