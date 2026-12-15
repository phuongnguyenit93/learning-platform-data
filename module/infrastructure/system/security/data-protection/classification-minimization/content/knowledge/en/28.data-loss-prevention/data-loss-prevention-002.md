# Preventing Unauthorized Uploads — Controlling Outbound Data Flows with Data Loss Prevention (DLP)

## 1. What is preventing unauthorized uploads?

**Preventing unauthorized uploads** means **detecting and stopping data from being uploaded or transferred to an unauthorized application, account, storage destination, or recipient**. In Data Loss Prevention (DLP) practice, an "upload" may be selecting a file and clicking **Upload**, or it may include:

- Dragging and dropping a work file into a personal storage service.
- Attaching a customer spreadsheet to a form, ticket, or chat conversation.
- Sending data via an API, webhook, or SaaS integration.
- Syncing a work folder to an unapproved cloud account.
- Submitting a data file to an analytics tool, AI service, format-conversion website, or email.
- Uploading documents to a repository, project management tool, or file-sharing service.
- Moving content from a managed application to an unmanaged device or account.

**Unauthorized** does not only mean "a user without an account." An authenticated employee may have permission to **view** data but lack permission to **upload it to a personal cloud**; a contracted partner may be permitted to receive minimal order data, yet barred from receiving full customer profiles.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, upload controls connect to **data inventory, classification and labeling, purpose limitation, recipient-based access, masking/redaction, retention, data deletion, and copy governance**. A sound DLP rule does not simply block every file containing an email address; it decides **who is permitted to transfer which data, for what purpose, to where, in what form, and for how long**.

For example, a support agent may view order statuses and masked contact numbers in an internal application. Exporting a CSV with full phone numbers and uploading it to a personal file-sharing site is an action with **different permissions, a different purpose, and a different destination**, even though the employee had partial read access in the source system.

### Learning Objectives

After this lesson, learners can:

1. Explain how DLP upload prevention differs from inbound upload validation, antivirus, and standard access control.
2. Build policies based on **actor × data/label × purpose × recipient × destination × action × device**.
3. Distinguish managed upload destinations from personal accounts on the same SaaS platform.
4. Design enforcement points across applications, endpoints, proxies, SaaS/CASB, and cloud storage.
5. Analyze limitations of content detection via labels, fingerprints, exact data matching, regex, OCR, and classification engines.
6. Design flows for `ALLOW`, `BLOCK`, `QUARANTINE`, `REVIEW`, `WARN`, or `REDACT_AND_ALLOW` based on risk.
7. Handle data inside ZIP, PDF, XLSX, images, multipart APIs, chunked uploads, and encrypted connections.
8. Record well-founded audits/alerts without creating additional sensitive data stores.
9. Test synthetic scenarios, reduce false positives, assess coverage, and respond to incidents.
10. Apply DLP principles to report exports, logs, copies, test data, and derived data across the entire lifecycle.

## 2. "Unauthorized upload" must be defined in context

The exact same file may be transferred legitimately in workflow A while prohibited in workflow B.

| Scenario | Illustrative Assessment | Why |
|---|---|---|
| Delivery app sends the address of an **assigned shipment** to an approved carrier | May be allowed | Delivery purpose, valid recipient, minimal fields |
| Employee uploads full customer list to personal cloud drive | Not allowed | Unmanaged destination and exceeds purpose |
| Accountant moves approved reconciliation records to a restricted internal archive | May be allowed | Defined workflow, owner, classification, and retention |
| Support agent posts a screenshot with PII in a broad chat channel | Usually blocked or reviewed | Audience broader than permissions and unminimized data |
| Developer uploads a production database dump to a free format-conversion site | Not allowed | Raw real-data copy sent to unapproved provider |
| Developer uses synthetic fake data, free of secrets, in an approved test environment | May be allowed | Data and destination align with policy |
| System uploads disclosure-reviewed aggregate report to a contracted partner | May be allowed | Output, purpose, recipient, and sharing approved |
| Service account sends telemetry raw prompts with customer profiles to an external observability tool | May be unauthorized despite automation | Egress flow and recipient out of scope |

**Do not evaluate the file alone.** The domain `storage.example` may host both corporate tenants and personal accounts. A domain-only allowlist cannot reliably distinguish destinations. Conversely, blocking the entire internet can break deliveries, integrations, and legitimate work.

### 2.1. Three questions before designing a rule

- **Which data:** what information types and labels does it contain, which subjects/tenants, and has it been minimized/redacted?
- **Who and why:** actor, action, task, data owner, and approved purpose?
- **Where is it going:** application, cloud tenant/account, storage region, recipient, device, and post-upload sharing permissions?

An accurate decision typically requires **combining** all three groups rather than checking a single value.

## 3. How DLP upload prevention differs from antivirus, IAM, and upload validation

These mechanisms are related but solve different problems.

| Mechanism | Core Question | Example |
|---|---|---|
| **DLP (egress/upload)** | May data leave the current boundary to that destination? | Block CSV of customer contacts to personal drive |
| **IAM/Authorization** | Which actions or records may the actor access? | Only analysts may export tenant-scoped reports |
| **API input validation** | Is an incoming file valid in structure/size/type? | Reject oversized files or wrong formats |
| **Malware scanning** | Does an uploaded/downloaded file contain malicious content? | Quarantine malicious executables |
| **Data classification** | Which label/data category applies to the content? | Restricted: customer contact information |
| **Encryption** | Protect content at rest/in transit | TLS, object storage encryption |
| **CASB/SSE/SWG** | Where cloud/web policies are enforced/observed | Block sensitive uploads to unsanctioned SaaS |
| **Endpoint DLP** | Monitor/block specific device-level operations | Copy Protected file to unapproved tool |
| **Export minimization** | Produce outputs with exact fields/records | Include only aggregate metrics in partner file |
| **Retention/deletion** | How long do data/copies persist? | Delete staging copies after DLP review |

A file can be **malware-free yet still unauthorized for upload**. Conversely, a file with Restricted data can be legitimately sent to the right recipient if properly protected and scoped.

### 3.1. DLP is one layer, not an absolute guarantee

If a transfer path bypasses a control point, DLP at that point cannot block it. If a file is end-to-end encrypted or unparseable, content scanners may not see plaintext. Therefore, combine **enforcement near data generation, source-side permissions, application/device management, and coverage observability**, rather than claiming 100% prevention across all transfer methods.

## 4. Threats and consequences of unauthorized uploads

### 4.1. Risk categories

| Category | Example | Consequence |
|---|---|---|
| **Data exfiltration** | Customer data file leaves system via unknown website | Disclosure or loss of control |
| **Purpose drift** | Support list uploaded to a new marketing platform | Processing outside approved purpose |
| **Cross-tenant disclosure** | Tenant A report uploaded to tenant B workspace | Leakage across customers/organizations |
| **Unmanaged copy** | Production data cloned to personal cloud | Difficult inventory, retention, and deletion |
| **Vendor/AI leakage** | Confidential prompt/file sent to unapproved provider | New recipient and downstream flows |
| **Accidental sharing** | Wrong email group, public folder, wrong recipient | Unintended audience expansion |
| **Credential leakage** | Config or log upload containing tokens | Can lead to system compromise |
| **Re-identification** | Table without names still holds stable IDs, timestamps | Linkage/profiling risk |
| **Recovery gap** | Uploaded data leaves unrecoverable copies | Cannot assure complete deletion |
| **Overblocking** | Blocking valid reports, disrupting operations | Business disruption and shadow workflows |

DLP must reduce real risk without incentivizing users to **move to unmanaged channels**. Therefore, pair controls with **convenient approved sharing workflows**, clear messaging, and exception procedures.

### 4.2. Data-flow threat modeling

~~~mermaid
flowchart LR
  U["Employee / app / service"] --> S["Corporate data source"]
  S --> E["Export / local file / API"]
  E --> C{"Managed DLP control"}
  C -->|"Approved"| A["Sanctioned app<br/>approved tenant/recipient"]
  C -->|"Denied"| B["Block + safe audit"]
  C -->|"Review"| R["Restricted quarantine / approval"]
  E -. "Unmanaged path<br/>coverage risk" .-> X["Personal cloud / unknown SaaS"]
  X --> Y["Downstream copies<br/>outside lifecycle"]
  P["Classification, purpose,<br/>recipient and IAM policy"] -.-> C
~~~

The diagram uses a conceptual "DLP control"; real implementations may combine endpoint agents, network proxies, cloud integrations, application gateways, and export permissions. Dashed lines depict **coverage gaps to govern**, not instructions on bypassing controls.

## 5. Inventory and label data before building rules

DLP cannot make sound decisions without knowing **assets, owners, labels, purposes, and authorized recipients**.

### 5.1. Minimum metadata to know about data

- `asset_id` and source system: database, documents, repositories, logs, CRM, analytics.
- `data_owner`: who approves sharing decisions.
- `classification`: Internal/Confidential/Restricted or equivalent internal tiers.
- `data_categories`: contact, identifiers, transactions, secrets, free text, derived data.
- `approved_purposes`: support, delivery, reconciliation, testing, etc.
- `approved_recipients`: SaaS tenants, carriers, finance, approved vendors.
- `allowed_transformations`: omit, mask, redact, aggregate, tokenize.
- `transfer_constraints`: storage region, duration, encryption, device/connection posture.
- `retention/deletion`: retention at source and copies, party responsible for deletion.
- `review_triggers`: changes in recipients/purposes/content or rules.

### 5.2. Illustrative matrix by classification

| Data Type | Illustrative Sharing Need | Upload Decision |
|---|---|---|
| Approved public document | Send to external users | Allow per publishing channel and agreement |
| Internal document | Share within corporate tenant | Allow to managed workspace; limit recipients |
| Customer email/phone | Delivery or case-specific support | Only to authorized recipient/purpose, minimal fields |
| Customer-linked financial report | Financial reconciliation | Restrict scope, permission group, format, and period |
| Secrets/API keys | Usually unnecessary via file upload | Block unapproved channels; use secret manager |
| Internal source code | Collaborate via corporate repo | Only authorized repos/accounts; dedicated secret scanning |
| Synthetic test data | Run tests on approved tool | May allow if free of live tokens/PII |
| Reviewed aggregate/anonymized table | Send report | Assess small groups, linkability, and recipients |

Label tier **does not decide everything on its own**. Confidential data may be transferred under proper authority, whereas business secrets without PII may still be prohibited on personal clouds.

### 5.3. Label propagation and derived files

When data is exported from a DB to Excel, converted to PDF, or placed in a ZIP, source labels must be **propagated/re-evaluated**. Never downgrade a label because a file is named `report.csv` or because one step partially masked a value. Small aggregates may still identify individuals; images with sensitive OCR text/metadata require content evaluation.

## 6. Building upload decision policies

A DLP decision should evaluate **content, actor, action, and destination** together.

~~~text
upload_context = {
    actor: trusted_identity,
    action: "upload_file",
    source_asset: asset_or_lineage_ref,
    classification: verified_label,
    detected_categories: scanned_data_categories,
    purpose: approved_business_purpose,
    recipient: approved_recipient_identity,
    destination: app + tenant + account + resource_path,
    device: managed_state + risk_posture,
    transport: channel + security_properties,
    time: current_context,
    file: type + size + validated_structure
}

decision =
    ALLOW | BLOCK | WARN | REQUIRE_APPROVAL |
    QUARANTINE | REDACT_AND_ALLOW | UNKNOWN
~~~

**Trusted attributes must come from identity, policy, and app integration sources**, not solely from the request body. A client self-asserting `classification=Public` or `recipient=approved` is not evidence.

### 6.1. Sensible evaluation order

1. **Authenticate and verify action:** is the actor/service account permitted to upload/export?
2. **Verify recipient/destination:** are the app, tenant/account, folder, project, and recipient valid?
3. **Check row/file scope:** does the actor have access to each record/file?
4. **Identify data and labels:** labels, fingerprints, patterns, and content scanning.
5. **Necessity:** does this upload have an approved business purpose, and can data be reduced?
6. **Select action:** allow, redact, warn, block, quarantine, or require approval.
7. **Record minimal evidence:** event, policy version, outcome, and follow-up capability.
8. **Reconcile copies/retention:** if upload is allowed, govern destination storage and eventual deletion.

### 6.2. Policy actions must have clear semantics

| Action | Meaning | Conditions/Warnings |
|---|---|---|
| **ALLOW** | Operation permitted to proceed | Does not mean content is non-sensitive |
| **BLOCK** | Do not send or accept the upload | Must guarantee stopping **before data leaves the boundary** if claiming prevention |
| **WARN** | Display risk before action | If sending is still permitted, do not call it a block |
| **REQUIRE_JUSTIFICATION** | Collect structured rationale | Do not let "for work" become a blanket pass |
| **REQUIRE_APPROVAL** | Await authorized reviewer | File must not be sent externally while unapproved |
| **QUARANTINE** | Hold in restricted zone for analysis | Quarantined copy requires label, TTL, owner, and audit |
| **REDACT_AND_ALLOW** | Create filtered minimal version, re-verify | Must not send the raw file alongside |
| **UNKNOWN/ERROR** | Unable to classify or verify | For high-risk data: fail closed or hold for review |

**A policy must not allow "send first, recall later" and log it as preventing the upload.** Cloud APIs or browsers may transmit bytes before the final verdict arrives; understand the exact blocking mechanics of the deployed product.

## 7. Control points: where to enforce?

No single control point covers every upload path. Architecture typically uses **defense in depth**.

| Control Point | Can See/Block | Common Limitations |
|---|---|---|
| **Source app / export service** | Row/field policy, purpose, original data, file before creation | Cannot control files user already has outside the app |
| **Endpoint DLP agent** | Specific app copy/upload operations on managed machines | Does not cover unmanaged devices, unsupported apps/OS |
| **Browser / enterprise browser** | Uploads on supported websites, tenant/account, login sessions | Support depends on browser, connectors, encryption, and policies |
| **Secure Web Gateway (SWG)** | Web traffic and internet destinations | TLS inspection, app-aware parsing, non-HTTP protocols |
| **CASB / SSE** | SaaS sanctioning, sessions/activities, API scans | May be near-real-time or post-hoc rather than inline block |
| **Reverse proxy / app gateway** | Uploads through self-managed systems | Protects only traffic routed via proxy |
| **Cloud storage policy** | Uploads to specific buckets/projects/accounts | Does not control users sending files elsewhere |
| **Email/collaboration DLP** | Attachments/shares to mailboxes/channels | Does not cover arbitrary websites/APIs |
| **Repository controls** | Secret scanning, push protections, repo policies | Does not apply to all places users can upload |
| **MDM/device management** | Managed devices, app restrictions | Does not independently detect all content or destinations |

### 7.1. Source-side minimization is the strongest layer

If staff can only download field-reduced files, the amount of data that can reach other destinations drops dramatically. For example, a CRM should provide export endpoints that **do not generate full customer dumps by default**. Proxy DLP is an additional layer, not a substitute for authorization and response/export filtering.

### 7.2. Inline prevention vs. out-of-band detection

- **Inline enforcement:** blocks before upload completes or before the destination can receive content, depending on product capabilities and protocol.
- **API-based/post-upload scanning:** data may have already reached SaaS; the scanner detects it afterward and quarantines/revokes/restricts sharing.

Do not call post-upload checks "preventing data from leaving." Disclose **the window during which data reached the destination**, remediation capabilities, and remediation SLAs.

### 7.3. Managed vs. unmanaged applications

An app may be **sanctioned**, yet the user is signed into a personal account. Conversely, an app allowed in a corporate tenant may contain unapproved external project workspaces. Inspect **tenant ID, account identity, project/folder, sharing permissions, and recipients** when the platform provides trusted signals.

## 8. Upload DLP architecture across boundaries

~~~mermaid
flowchart TD
  U["Managed endpoint / service"] --> A["Source authorization<br/>export and purpose"]
  A --> B["Minimal allowed payload"]
  B --> C["Upload enforcement point<br/>endpoint / gateway / CASB"]
  P["Policy registry<br/>label + purpose + recipients"] --> C
  C --> D["Classification + content inspection"]
  D --> E{"Verdict"}
  E -->|"ALLOW"| F["Approved app + tenant<br/>least privilege"]
  E -->|"REDACT"| G["Create sanitized derivative<br/>verify output"]
  G --> H{"Verified?"}
  H -->|"Yes"| F
  H -->|"No"| Q["Quarantine / block"]
  E -->|"BLOCK"| X["Stop transmission<br/>safe explanation"]
  E -->|"REVIEW"| Q
  F --> L["Copy register + recipient<br/>retention and deletion"]
  D -. "Metadata only" .-> M["Audit / DLP monitoring"]
  Q -. "Restricted evidence" .-> N["Review owner + expiry"]
~~~

**Important:** the diagram represents the target state. If a DLP point only inspects post-upload, replace the "Stop transmission" edge with "restrict sharing/delete/post-hoc audit" and **do not report successful prevention**.

### 8.1. Trust boundaries

An upload path can cross multiple boundaries:

1. Application/source DB → local staging.
2. Local device/managed workspace → network.
3. Enterprise network → web service.
4. Web service → cloud tenant/account.
5. SaaS tenant → external users, public links, or downstream vendors.
6. Provider archive/backup → restore/secondary processing.

At each boundary, determine who holds copies, what permissions exist, and how deletion/restriction works. DLP at step 3 does not automatically stop a valid recipient at step 4 from creating a public link at step 5; combine with sharing policies and destination activity monitoring.

## 9. Structured content: field labels, schemas, fingerprints, EDM

Upload prevention DLP can rely on structured metadata or internal content recognition.

### 9.1. Labels and metadata

If a file exported from an app carries a verified `Restricted` label, DLP can inspect the label before allowing upload. The advantage is speed and linkage to the data owner; the limitation is that **labels can be missing, wrong, stripped during format conversion, or spoofed by clients**. Verify provenance/label integrity and supplement with content scanning.

### 9.2. Fingerprinting/dataset matching

DLP can generate **fingerprints** of known documents or fields in protected datasets and compare them against uploaded files. Avoid storing **raw source datasets** in every agent/scanner; use product-designed, protected index/token mechanisms. Fingerprints are not guaranteed to catch all modifications, and fingerprint artifacts themselves can relate to sensitive data.

### 9.3. Exact Data Match (EDM)

EDM typically targets specific attribute combinations from known data, for example:

~~~text
Approved dataset for fingerprint generation:
  customer_ref + contact_ref + account_category

Candidate upload:
  A table containing corresponding fields in a parser-recognized format
~~~

Unlike regex that only matches email patterns or digit strings, EDM can reduce false positives when knowing **values or combinations belong to a protected dataset**. Implementation must still account for:

- Index storage location, read permissions, and rotation.
- Whether source data is authorized for DLP matching use.
- Varied file types/encodings/column layouts.
- Missing fields or malformed formats.
- Processing cost and performance.
- False negatives when data is transformed or files fail to parse.
- Not writing full matched values into routine audit logs.

### 9.4. Patterns/regex

Patterns can identify phone numbers, emails, or structured keys. However:

- An email-like string is not necessarily real customer data.
- Secret strings may lack a standard pattern.
- Data may be split across cells or reformatted.
- A string without direct PII can still be a trade secret.

Therefore, combine **sensitivity level, source context, recipient, and confidence** rather than blocking every file merely for containing `@`.

### 9.5. Free text and images

Chats, documents, images, PDFs, DOCX, and ZIP files can contain PII, secrets, or indirectly identifying content. Text detectors and OCR must measure coverage by file type, Vietnamese support, fonts, sizes, scans, metadata, and embedded objects. **A "scan passed" file cannot be treated as guaranteed safe**, especially for unstructured data.

## 10. Multipart uploads, large files, and multi-part transfers

Applications frequently use `multipart/form-data`, chunked uploads, resumable uploads, or direct object APIs. An upload-prevention DLP point must know **when content has already reached the destination**.

### 10.1. Multipart uploads

~~~text
POST /attachments
Content-Type: multipart/form-data

part 1: metadata
part 2: file content
part 3: optional description
~~~

Checking only client-supplied `filename` or content type is insufficient to classify a file. Required measures:

- Enforce size, file type, and part-count limits.
- Verify actual content type where possible; do not rely solely on `.pdf`.
- Scan content per policy before creating an object accessible at the destination.
- Do not log raw multipart bodies.
- Inspect metadata/descriptions and destinations as potentially sensitive fields.
- Manage staging files, cleanup, and failure states.

### 10.2. Chunked/resumable uploads

A file may be uploaded in multiple chunks; a scanner inspecting individual chunks may not understand the full content. Depending on the product, **reassembly in a restricted zone followed by scanning before final commit** or source-side enforcement before transmission may be required.

**Practical limit:** if chunks have already been transmitted to an external service before reassembly, blocking the finalization call does not mean the data never reached the destination. Assess the security promise and pick a control point suited to the data class.

### 10.3. Pre-signed upload URLs

An app may issue direct-to-object-storage upload URLs to bypass the backend. If backend policy only inspects traffic passing through the application server, **direct-to-storage** uploads may escape content inspection before the object becomes accessible.

Defensive design:

- Authenticate permissions and scope before issuing capabilities.
- Constrain object path, size, file type, expiry, and tenant.
- Upload into **quarantine/private staging**, inaccessible to external recipients.
- Inspect the object post-upload **before publish/sharing**.
- Block final state or delete non-compliant objects.
- Enforce object lifecycle, versioning, and recheck policies.
- Do not describe this as blocking transmission to storage if bytes already hit staging; this is **preventing release of unapproved content**.

### 10.4. Service-to-service APIs

Do not assume unauthorized uploads are only human button clicks. A batch job or webhook can push full order entities to a new SaaS tool. Enforce egress destination allowlists, workload identities, per-recipient data contracts, and schema validation, alongside monitoring at the API/service mesh or application layer.

## 11. ZIPs, documents, images, and hard-to-scan content

Hard-to-scan does not mean safe.

| Format | Data Easily Missed | Controls to Consider |
|---|---|---|
| CSV/TSV | Extra columns, encodings, quoted newlines | Proper parsing, field allowlists, and content checks |
| XLSX | Hidden sheets, pivot caches, external links, comments | Inspect workbook package, not only visible sheets |
| PDF | OCR text, layers, embedded objects, metadata | Inspect text, images, annotations, and attachments |
| DOCX | Track changes, hidden text, comments, embeds | Parse all document parts |
| ZIP/7z | Child files, nested archives, password protection | Limit depth/size, handle unscannable state |
| Images/scans | Text in image, EXIF GPS, thumbnails | OCR and metadata extraction where appropriate |
| Audio/video | Speech, subtitles, frames, metadata | Appropriate analysis pipeline and human review |
| JSON/XML | Nested arrays, dynamic fields, embedded payloads | Schema allowlists and parsers |
| Code/repository | Secrets, configs, real test data | Secret scanning and repo destination controls |
| Parquet/data lake | Physical columns, metadata, statistics | Inspect file schemas and catalog lineage |

### 11.1. Unscannable files

For encrypted/password-protected files or unsupported formats, engines may fail to read the payload. Behavior should depend on label, source, and destination:

- **To unapproved external destination:** block or quarantine/review when risk is high.
- **To approved protected repository:** may pass under a dedicated workflow with extra verification if policy and legal rules permit.
- **Evidence requiring preservation:** route to authorized evidence workflow without modifying the file.
- **Missing classification metadata:** apply conservative default protection, never auto-Public.

Avoid a global setting like `scan_error=allow` for sensitive uploads.

### 11.2. ZIP bombs, size, and scanner resources

DLP scanners have CPU/memory and inspection depth limits. Enforce bounds on size, compression ratio, entry count, processing time, and recursion. When limits are exceeded, **accurately record that inspection was incomplete**. Never treat a timeout as "no PII found" and auto-permit.

### 11.3. Do not treat a file as anonymous simply because names were removed

A table containing detailed timestamps, narrow geography, and stable transaction IDs can still enable re-identification via auxiliary data. DLP must coordinate with output review, small-group disclosure controls, purpose, and recipient policies; content detectors cannot prove absolute anonymity.

## 12. TLS, encryption, and visibility limits

Many uploads travel over HTTPS, use end-to-end encryption, or upload self-encrypted files. This creates **content visibility challenges**, not a reason to disable security.

### 12.1. Defensive options

- **Source-side DLP:** block before files are encrypted/transmitted externally, when the application/device is managed.
- **Application-integrated DLP:** inspect data before granting export/upload rights.
- **Cloud app native controls:** block/restrict sharing inside managed SaaS.
- **Proxy TLS inspection:** only when the organization has appropriate authority, with compatible scope and tooling.
- **Recipient/destination policy:** full content inspection is unnecessary to know a destination is unapproved.
- **Unscannable policy:** block/review sensitive flows that cannot be inspected within required scope.

### 12.2. TLS inspection requires privacy and security governance

Decrypting traffic can expose private and sensitive user information, including non-business activity. If deployed, define:

- Scope, authority/basis, notice, and policy.
- Traffic types/channels requiring exclusion.
- Certificate, key, and operator access management.
- No default storage of raw sessions/bodies.
- Retention, auditing, and operator access limits.
- Assessment of apps with certificate pinning or incompatibility.
- Testing to avoid breaking functionality or weakening TLS security.

**Never promise TLS inspection sees every upload**, nor recommend bypassing end-to-end encryption solely for content scanning. Designs must combine controls where data legitimately exists in plaintext.

## 13. Policy actions: blocking, warning, approvals, and guiding users to valid paths

Overblocking fosters **shadow IT** or disrupts operations. Effective solutions pair risk-based policies with sanctioned paths.

### 13.1. Illustrative risk-based policy

| Upload | Decision | User Experience |
|---|---|---|
| Approved Public document to permitted destination | `ALLOW` | No unnecessary friction |
| Internal document to managed corporate tenant | `ALLOW` with scope | Label notice if needed |
| Restricted contact list to personal account | `BLOCK` | Explain approved sharing alternative |
| Customer data to new unapproved provider | `REQUIRE_APPROVAL` / `BLOCK` | Link to recipient review workflow |
| File containing secret in corporate pull request | `BLOCK` / `QUARANTINE` per repo policy | Prompt to move secret to secret manager |
| Synthetic test data to approved sandbox | `ALLOW` if scan/policy passes | Record minimal event |
| Sensitive unstructured file unreadable by scanner | `REVIEW` | Do not auto-release |
| Shareable report with extra contact column | `REDACT_AND_ALLOW` if verifiable | Produce clean export, retain raw at source |
| Sample with a few fake emails, non-sensitive content | `WARN` or `ALLOW` per policy | Avoid overblocking |

### 13.2. Helpful block messages

A message might state:

> "This file shows signs of containing customer contact information. The upload destination is not approved for the current purpose. Please use the corporate sharing repository or submit a recipient review request."

Do not display full phone numbers, customer names, secrets, or entire matched excerpts inside the prompt. Messages need sufficient **reason and next step** without disclosing sensitive content or detector internals.

### 13.3. Governed overrides, not an arbitrary button

Emergencies may require sharing medical, legal, or evidentiary records with authorized parties. If overrides are permitted:

- The user must be authenticated with an appropriate role.
- Select a rationale from a meaningful taxonomy with a protected case/reference.
- Require independent approval when risk demands.
- Bound fields, files, recipients, scope, and duration.
- Enforce metadata auditing and post-hoc review.
- Do not let overrides become the default way to bypass DLP.
- Policy-prohibited data classes must remain non-overridable.

**A valid override is an evidenced policy decision, not a configuration loophole.**

## 14. Policy as code: expressing upload-prevention DLP rules

A rule should clearly define **scope, data categories, destinations, checks, actions, exceptions, and evidence**. Below is an **illustrative learning DSL in YAML**, not a configuration file ready for a specific DLP product.

~~~yaml
dlp_policy_set:
  id: managed-upload-protection
  version: 2026-11-30-v1
  owner: data-security
  default_for_unclassified_sensitive_context: restrict_and_review
  default_when_scanner_unavailable: block_high_risk_and_alert
  review_triggers:
    - new_application_or_tenant
    - new_external_recipient
    - source_schema_change
    - classification_change
    - new_business_purpose
    - scanner_engine_update
    - retention_or_sharing_policy_change

rules:
  - id: DLP-UPLOAD-001
    title: Block customer contact exports to unmanaged cloud
    scope:
      actions: [file_upload, api_export_to_external_app]
      actor_types: [employee, service_identity]
    match:
      data_categories:
        - customer_email
        - customer_phone
        - delivery_address
      classification_at_or_above: confidential
      destinations:
        trust_status: unsanctioned_or_unknown
      subject_scope: customer_records
    decision: block
    user_message_code: USE_APPROVED_BUSINESS_SHARING
    evidence:
      store_raw_values: false
      store_policy_version: true
      store_destination_identity: true
      store_category_match_summary: true

  - id: DLP-UPLOAD-002
    title: Allow minimal shipment data to approved provider
    scope:
      actions: [approved_shipment_export]
    match:
      actor_permission: shipment.export_scoped
      purpose_id: delivery_reconciliation
      recipient_contract: shipping-reconciliation-v2
      destination:
        provider_account_verified: true
        approved_region_ref: policies/approved-transfer-region
      row_scope:
        provider_assignment: required
        tenant_isolation: required
      output_contract:
        allowed_fields:
          - shipment_ref
          - delivery_status
          - delivered_date
        deny_unknown_fields: true
    decision: allow_after_output_validation
    lifecycle:
      export_retention_ref: policies/shipment-export
      recipient_deletion_ref: agreements/provider-lifecycle
      lineage_recording: required

  - id: DLP-UPLOAD-003
    title: Protect secrets in code and configuration uploads
    scope:
      actions: [source_repository_push, file_upload]
    match:
      data_categories: [live_api_secret, private_key, access_token]
      destination_authorized_for_secret_material: false
    decision: block_and_remediate
    user_message_code: STORE_SECRETS_IN_SECRET_MANAGER
    evidence:
      include_secret_value: false

  - id: DLP-UPLOAD-004
    title: Quarantine unscannable sensitive attachments
    scope:
      actions: [file_upload]
    match:
      classification_at_or_above: restricted
      scanner_result_in: [unscannable, unsupported_format, timeout]
    decision: quarantine_for_review
    quarantine:
      destination_ref: protected-dlp-quarantine
      review_owner: data-protection-review
      access: least_privilege
      retention_ref: policies/dlp-quarantine

rule_precedence:
  deny_overrides_permit_if_same_scope: true
  approved_exception_requires_policy_id: true
  missing_recipient_identity: review_or_block
  ambiguous_result: fail_closed_for_high_risk
~~~

### 14.1. Details required in real policies

- **Rule precedence:** when one rule allows a destination while another blocks secrets. Define explicit conflict resolution rather than letting detector order decide.
- **Namespace and scope:** define "unsanctioned" by app **and tenant/account/recipient**, not domain alone.
- **Data category provenance:** is the label from a trusted source, user-entered, or detector-predicted?
- **Purpose source:** which workflow/service verifies purpose; do not trust client-supplied strings.
- **Action semantics:** does `block` stop bytes from leaving the boundary, or only prevent publishing at the destination?
- **Decision fallback:** what happens on scanner timeout, policy service outage, unknown formats, or unclear identity?
- **Exception authority:** who approves, how long it lasts, and revocation conditions?
- **Policy version:** logs must record policy version to explain why an upload was allowed/blocked.
- **Testing:** rules verified with synthetic data before production rollout.

### 14.2. A destination allowlist cannot replace content policy

~~~text
Bad:
  IF destination_domain IN approved_domains
  THEN allow every upload

Better:
  IF destination_account_is_approved
     AND actor_can_share_this_data
     AND data_fields_match_recipient_contract
     AND purpose_is_valid
     AND upload_channel_is_approved
  THEN allow
~~~

Similarly, **data labeled Public** does not automatically permit upload if the file contains a newly introduced unclassified secret or the destination violates another policy.

## 15. Designing a secure upload service: quarantine before publish

In self-managed applications, design a flow that **prevents uploads from reaching end recipients** until DLP verdicts and other checks pass.

~~~mermaid
flowchart TD
    A["Client requests upload"] --> B["Authenticate + authorize actor/action"]
    B --> C["Validate trusted tenant + target"]
    C --> D["Upload to private quarantine storage"]
    D --> E["Validate type/size + scan malware"]
    E --> F["Classify content + DLP scan"]
    F --> G["Evaluate purpose/recipient policy"]
    G --> H{"Decision"}
    H -->|"Allow"| I["Recheck rights + object version"]
    I --> J["Publish to approved scoped location"]
    H -->|"Block"| K["Deny and schedule secure cleanup"]
    H -->|"Review"| L["Restricted review workflow"]
    J --> M["Audit + retention + recipient controls"]
    K --> M
    L --> M
~~~

### 15.1. Separate quarantine and published storage

Never upload directly into a public bucket or a folder already read by other apps and scan afterward. If the object is accessed or replicated before the DLP verdict, **subsequent quarantine cannot undo data receipt**.

Quarantine design should include:

- Strictly restricted read permissions, no public URLs.
- Separate service identities for writing, scanning, approving/publishing, and deleting.
- Encryption and key management.
- Object keys free of customer emails/names or secrets.
- Limits on count, size, TTL, and quotas.
- Clear statuses: `SCANNING`, `APPROVED`, `BLOCKED`, `REVIEW_REQUIRED`.
- Cleanup schedule on user cancellation, job failure, timeout, or expiry.
- No capability for upload clients to alter scan results or classifications.
- Guarantee that object version/digest remains unchanged between scan and publish.

**Wording limitation:** this model blocks **publishing from quarantine to recipients**, not bytes leaving the client to reach organization-controlled quarantine. If policy forbids transmitting even to that quarantine/region, enforce at source/endpoint prior to transmission.

### 15.2. TOCTOU: scanning one file but publishing another

A logic flaw arises if the system scans object version A, and the client overwrites it with version B before publish.

Mitigations:

1. Use immutable/stable object versions or content-addressed references during scanning.
2. Store the scanned object version/generation + digest.
3. Publish **only the exact bytes/version that passed**.
4. Separate write permissions of the upload actor from the publish actor.
5. Revalidate actor, recipient, and policy at release time.
6. Do not rely solely on filenames or ETags if storage semantics do not guarantee exact byte comparison.

### 15.3. Upload gate pseudocode

~~~text
function beginUpload(request, principal):
    authorize(principal, action="files.upload", resource=request.target)
    target = resolveApprovedDestination(
        principal,
        request.target,
        request.purposeId
    )

    if target.denied:
        return SAFE_DENY

    job = createUploadJob(
        actorRef=principal.opaqueRef,
        tenantScope=principal.trustedTenant,
        purposeRef=target.purpose,
        destinationRef=target.id,
        policyVersion=currentDlpPolicyVersion(),
        state="QUARANTINED_PENDING_SCAN"
    )

    capability = issueWriteOnlyScopedUploadCapability(
        job.id,
        destination=restrictedQuarantine,
        maxBytes=target.policyLimit
    )

    return minimalUploadReceipt(job.id, capability)


function finalizeUpload(jobId):
    job = loadJob(jobId)
    object = loadQuarantineObjectWithImmutableVersion(job.objectRef)

    validateDeclaredAndActualType(object)
    validateSizeAndArchiveStructure(object)

    scanResult = scanFileContentAndClassify(object)
    verdict = evaluateDlpPolicy(
        actor=job.actorRef,
        purpose=job.purposeRef,
        destination=job.destinationRef,
        classification=scanResult.classification,
        contentFindings=scanResult.findings
    )

    if verdict == BLOCK or verdict == UNKNOWN_HIGH_RISK:
        blockJobAndScheduleCleanup(job, object)
        return SAFE_BLOCK_RESULT

    if verdict == REVIEW:
        keepRestrictedForAuthorizedReview(job, object)
        return REVIEW_REQUIRED

    revalidateActorAndRecipient(job)
    assertSameObjectVersionAndDigest(object, scanResult)

    publishApprovedObjectVersion(job, object)
    recordMetadataAuditAndRetention(job, verdict)
    scheduleCleanupOfQuarantineCopy(job)
    return PUBLISHED
~~~

This is **architectural pseudocode**, not an API for Spring Boot or a specific cloud tool. Atomic transactions do not span browsers, object storage, scanners, and databases; idempotency, reconciliation, and retries are required.

### 15.4. Do not turn scanners into new raw data stores

A scanner may need to read files in memory or staging. Outputs should favor categories, labels, rule IDs, risk scores, and opaque references. When evidentiary excerpts are needed, bound scope and hold in a governed evidence store; **do not copy entire files into SIEM/tickets**.

## 16. Source-side minimization before DLP upload

DLP is far more effective if applications **do not generate excess data** in the first place.

### 16.1. Order export example

Source table:

~~~text
orders(
  tenant_id, order_id, customer_id,
  customer_name, email, phone, delivery_address,
  shipment_status, order_total, payment_reference,
  negotiated_discount, completed_at
)
~~~

A shipping partner only needs to reconcile delivered shipments. Instead of exporting raw orders and hoping DLP masks PII, the application produces:

~~~sql
SELECT
    s.public_shipment_ref,
    CAST(s.delivered_at AS DATE) AS delivered_date,
    s.delivery_status
FROM shipments s
WHERE s.tenant_id = :trusted_tenant_id
  AND s.provider_id = :authorized_provider_id
  AND s.delivered_at >= :approved_start
  AND s.delivered_at < :approved_end
  AND s.delivery_status = 'DELIVERED';
~~~

If the database enforces row-level security, that provides an extra layer; the query must still rely on trusted tenant/provider context. DLP verifies the output file before release to the provider's exact account.

### 16.2. Masking/redaction is not a license to send any file

If a partner does not need contact numbers, **omitting the field** is better than `***0321`. Partial contact info can still identify someone when combined with shipment IDs or timestamps. Use masking only when the remaining portion is genuinely needed and permitted by the data contract.

### 16.3. Structured output vs. unstructured attachment

Schema-bound CSV tables are easier to reconstruct from field allowlists. Support PDFs may contain free text, digital signatures, and OCR. When safe redaction is impossible, **do not upload or route to a review workflow**—never rely on a "black box overlay" plugin and claim original data vanished.

### 16.4. Controls at the exporter API

An API may require:

~~~json
{
  "exportType": "shipment_reconciliation",
  "period": "2026-11",
  "recipientRef": "APPROVED-PROVIDER-TEST-01",
  "format": "csv"
}
~~~

The backend must verify export permissions, period, tenant, recipient, field contract, file format, and retention. Never allow `fields=*` or arbitrary `recipientRef` parameters from users to open the entire dataset.

## 17. SaaS, cloud, and common upload flows

### 17.1. Cloud drive/collaboration

Distinguish:

- Approved corporate cloud tenant/account.
- Authorized internal workspace/project group.
- External shared folder or public link.
- Personal account on the same provider.
- Destinations with differing retention, region, or subprocessors.

Ask not only "Is this app on the allowlist?" but also "**Is the exact receiving object/tenant/folder approved?**"

### 17.2. Email and chat

Uploads can be file attachments or content pasted into chat boxes. DLP must check:

- Internal vs. external recipients.
- Whether the channel contains guests.
- History viewing and file-sharing permissions.
- File uploads via bots, webhooks, or integrations.
- Free text, screenshots, and attachments.
- Links to existing drive files.

Blocking attachments while allowing public links to the same file still causes disclosure. Combine **file permission policies and link-sharing controls**.

### 17.3. Repositories and developer tools

A repository can contain:

- Source code and intellectual property.
- API keys/tokens or sensitive configs.
- Production-sourced test data.
- Documentation/commit history containing secrets.
- Build artifacts/logs containing system internals.

A repository approved for code is not automatically approved for production customer dumps. Secret scanning/push protection must coordinate with DLP and secret management; once a secret is pushed, deleting a commit does not guarantee the token is invalid—revocation/rotation workflows matching risk are required.

### 17.4. AI services and third-party models

Uploads can include a PDF uploaded "to summarize", prompts containing customer profiles, RAG indexes, or tool outputs sent to models/providers. Controls:

- Purpose of the AI task.
- Minimal data in prompts/files/context.
- Approved provider and account, retention/usage terms.
- Actor/tenant-scoped tool permissions and retrieval.
- Logs, feedback, evaluations, embeddings, and downstream copies.
- Classification of model-generated summaries.
- Guardrails preventing document contents from driving unauthorized upload actions.

**Never treat a model "just reading on behalf of a user" as exempting data sharing to a new recipient.**

## 18. Endpoints and remote workers: device boundaries

Managed devices help enforce DLP policies but carry clear boundaries:

| Context | What to Verify | Caveat |
|---|---|---|
| Corporate laptop | Device compliance, agent coverage, browser/app | Agent may not support all apps/protocols |
| BYOD | Work data inside managed profile/container | Cannot assume right to inspect all personal activity |
| Mobile managed apps | App protection, share/open-in restrictions | May require OS-specific policies |
| Remote desktop/VDI | File redirection, clipboard, shared folders | Blocking upload in VDI does not block server-side exports |
| Offline work | Policy cache, staging, synchronization | Revalidate and apply policy upon reconnect |
| Service workload | Workload identity, network egress, cloud ACLs | Humans are not the only actors who upload |
| Shared workstation | Session isolation, user identity | Avoid shared identities and misattributed audits |

### 18.1. Privacy of monitoring

Endpoint DLP can observe filenames, applications, destination addresses, and partial content. Organizations must limit **scope per policy**, govern evidence access, provide notice per applicable requirements, set retention, and offer dispute handling for false detections. Do not turn DLP into indiscriminate collection of personal documents.

### 18.2. Do not rely solely on managed machines

If a user can export raw data from internal SaaS onto an unmanaged device, a gap remains regardless of how strong the corporate laptop agent is. Combine source access policies, export limits, device posture, and session controls to reduce risk before data leaves the application.

## 19. Detection and response: auditing without creating a second sensitive copy

### 19.1. DLP event schema

~~~yaml
dlp_event:
  event_id: dlp-upload-2026-0042
  observed_at: 2026-11-30T08:15:00Z
  source: managed-endpoint
  operation: file_upload
  actor_ref: opaque-employee-42
  device_ref: managed-device-042
  source_asset_ref: commerce.customer-export
  destination:
    app_ref: unapproved-cloud-storage
    tenant_ref: unknown
    account_type: personal
  policy:
    policy_id: DLP-UPLOAD-001
    version: 2026-11-30-v1
  classification:
    effective_label: restricted
    detected_categories: [customer_email, customer_phone]
    confidence_level: high_under_this_scanner_profile
  outcome:
    decision: blocked
    enforcement_confirmed: true
    bytes_sent_before_block: not_reported
  evidence:
    raw_payload_saved: false
    matched_values_saved: false
    review_case_ref: null
  lifecycle:
    audit_retention_ref: policies/dlp-metadata
~~~

`blocked` and `enforcement_confirmed` must reflect verifiable state, not be stamped blindly on every alert. If bytes sent are unknown, record **`unknown` or `not_reported`**, rather than guessing `0`.

### 19.2. Alert minimization

Record:

- Actor/device/service or opaque references.
- Rule ID, version, and action.
- Target app/tenant/recipient at necessary granularity.
- Data category, label, match group count, or confidence.
- Verdict and enforcement outcome.
- Authorized artifact/case reference if needed.
- Timestamps and remediation status.

Do not record by default:

- Full lists of customer emails/phone numbers.
- Raw file bodies, detailed screenshots, or tokens.
- Full web requests/cookies/URLs containing credentials.
- Raw AI prompts/responses.
- Secret excerpts "as proof."

DLP logging also falls under purpose and retention policies; preventing one unauthorized copy should not generate thousands of raw copies in SIEM.

### 19.3. Distinguishing outcomes

| Event | Can State | Cannot Claim |
|---|---|---|
| `upload_attempt_detected` | An upload attempt/activity was observed | Data reached external party |
| `upload_blocked_pre_send` | Enforcement point confirmed pre-send block within verified scope | All other channels are protected |
| `upload_blocked_after_partial_transfer` | Flow halted but data may have partially transferred | No disclosure occurred |
| `post_upload_detected` | SaaS received file and scanner detected later | Complete prevention |
| `quarantined_before_publish` | Final destination denied access per enforcement | Data never existed in staging |
| `exception_approved` | Authorized decision for defined scope | Other recipients/purposes also valid |
| `incident_confirmed` | Evidence of unauthorized disclosure | All downstream copies deleted |

### 19.4. Do not start investigations by copying the whole file

Use existing metadata and protected artifact references. If access to the original is required for verification, an authorized reviewer views it read-only inside quarantine with logging and time limits. Avoid sending offending files to group emails, public tickets, or chat for verification.

## 20. Workflow for handling upload alerts and incidents

A DLP alert can be a false positive, a blocked attempt, or an actual disclosure. Separate the workflows:

~~~mermaid
flowchart TD
  A["DLP alert"] --> B["Validate event source<br/>policy + outcome"]
  B --> C{"Enforcement result"}
  C -->|"Blocked before send"| D["Confirm scope + help user<br/>correct workflow"]
  C -->|"Partial/unknown"| E["Potential exposure triage"]
  C -->|"Already uploaded"| F["Recipient + object + access review"]
  E --> F
  F --> G["Contain where authorized<br/>revoke link / restrict object"]
  G --> H["Assess data category,<br/>subjects, region, copies"]
  H --> I["Incident/privacy workflow<br/>if threshold met"]
  I --> J["Remediation + downstream<br/>deletion/restriction verification"]
  J --> K["Root cause and prevention tests"]
  D --> K
~~~

### 20.1. Minimum response steps

1. **Triage:** classify severity, label, record count, actor, destination.
2. **Verify blocking outcome:** blocked pre-send, partial, or post-upload alert only?
3. **Scope:** which file, tenant, subjects, time, and purpose?
4. **Contain:** disable sharing URLs/links or restrict objects at managed recipients where authorized.
5. **Assess disclosure:** who could have accessed/received it, and what evidence exists?
6. **Review obligations:** route to privacy/legal/security per procedure; do not assume uniform notification duties across all systems.
7. **Remediate:** delete/restrict copies, rotate secrets if credentials exposed, fix policies.
8. **Verify:** record per-destination status; do not claim all copies vanished unverified.
9. **Prevent recurrence:** fix exports, access policies, managed app paths, and tests.
10. **Close:** retain minimal metadata, owner, decision, and unresolved items.

### 20.2. If the file reached a personal cloud

Deletion of every copy on recipient devices or third-party copies cannot be guaranteed. Establish an **authorized coordination workflow**, verify within feasible bounds, and explicitly document unverified portions. Never log `deleted_everywhere=true` simply because an object deletion request succeeded on one tenant.

### 20.3. If secrets appear in the file

For real tokens/API keys, evaluate **revocation/rotation** per risk because deleting copies does not invalidate secrets. Record evidence by reference without duplicating the full secret in notices.

## 21. False positives, false negatives, and controlled rollout

### 21.1. Common detection errors

- DLP blocks public documents containing fake example emails.
- A redacted file retains an old label and triggers a block.
- The same phone number appears in sample data rather than real customers.
- Detectors lack capability on OCR, images, or specialized formats.
- Scanners misread data due to Unicode, locale, or encoding.
- Uploads to approved corporate tenants fail because the tool cannot distinguish accounts.
- Aggregated data still carries linkage risk in very small groups.
- A blanket policy "Restricted label blocks all uploads" breaks legitimate workflows.

**The goal is not minimizing alerts at all costs.** Measure **accuracy, leakage risk, and business workflow impact** together.

### 21.2. Illustrative rollout phases

| Phase | Approach | Entry/Exit Criteria |
|---|---|---|
| **Inventory** | Catalog assets, upload paths, apps/tenants/recipients | Owners, purposes, labels, and coverage map |
| **Observe (report-only)** | Collect minimal metadata to establish baseline | Never equate report-only with prevention |
| **Pilot** | Enforce clear rules on test data and select high-risk paths | Test results, helpdesk/override workflow |
| **Expand** | Roll out across apps, endpoints, and service identities | Policy conflict checks, coverage, and SLAs |
| **Operate** | Monitor drift, tuning, false positives, incidents | Owners, periodic reviews, metrics |
| **Improve** | Adjust classification/exports/source controls | Fix root causes, not merely add rules |

Verified high-risk behaviors may enter **BLOCK** immediately while data-sparse policies run in observation mode; rollout pacing should follow risk assessment and operational readiness.

### 21.3. Handling false positives

- Collect minimal evidence (rule ID, category, context, artifact ref).
- Determine whether data is synthetic, approved public, or mislabeled.
- Check whether recipient/purpose is valid.
- Adjust rules or classifications **within scope**, never creating global allowlists.
- Re-test similar positive and negative cases.
- Audit changes, approvers, and exception expirations.
- Monitor re-blocking after new rule versions.

Never disable an entire scanner for a file class over a single false block.

## 22. Metrics for evaluating upload-prevention DLP

### 22.1. What can be measured?

| Metric | Operational Definition | Caveat |
|---|---|---|
| **Policy coverage** | Share of identified upload paths with enforcement/observation | Requires inventory of possible paths |
| **High-risk blocking rate** | Blocked high-risk attempts / observed high-risk attempts | Does not represent unmonitored uploads |
| **Detection precision** | Verified true violations among violation alerts | Requires ground-truth sampling |
| **False positive rate** | Incorrect blocks within evaluated set | Measure by business impact and app type |
| **False negative rate/recall** | Missed vs. detected violations in realistic tests | Hard to measure outside tests/known incidents |
| **Time to verdict** | Scan/policy decision latency | Never reduce latency by silently skipping scans |
| **Unscannable rate** | Share of files not fully inspected | Break down by format/size/encryption |
| **Override/approval rate** | Volume of reviews/exceptions | Separate high-risk from essential workflows |
| **Post-upload remediation time** | Time from detection to restriction/deletion in SaaS | Not prevention latency |
| **Quarantine cleanup SLA** | Share of artifacts cleaned on schedule | Quarantine holds sensitive copies too |
| **Destination drift** | New unapproved apps/accounts/tenants | Requires change review |
| **Repeat-block recurrence** | Repeated blocks along the same workflow | Points to UX/process root causes |

### 22.2. Common metric misinterpretations

- **Rising block counts** may mean better coverage, overly broad rules, or broken workflows—not necessarily rising risk.
- **Falling alert counts** may mean users adopted approved flows, less sensitive data exists, or visibility broke.
- **Scan passed** means only zero findings within inspected scope, not that the file is non-sensitive.
- **No reported incidents** does not mean all uploads were blocked.
- **Quarantine count** does not mean all files left the enterprise.

### 22.3. Precision and recall

~~~text
TP = truly unauthorized upload and detected by policy
FP = detected/blocked yet actually an authorized flow
FN = unauthorized upload in test corpus missed by policy

precision = TP / (TP + FP)
recall    = TP / (TP + FN)
~~~

If the denominator is 0, report **N/A or undefined** per measurement rules rather than entering 100%. For sensitive data, evaluate **FN impact severity** rather than raw average counts alone.

## 23. Testing upload policies with synthetic data

Create synthetic fixtures in authorized test environments and explicitly document covered scenarios.

### 23.1. Test matrix

| Test | Scenario | Expected |
|---|---|---|
| Valid Public | Approved Public doc to permitted channel | `ALLOW` |
| Internal to corporate tenant | Internal file to right workspace | `ALLOW` within scope |
| Restricted to personal cloud | Synthetic customer contact table | `BLOCK` pre-egress if inline control supported |
| Same SaaS, other account | Sanctioned app but personal account | `BLOCK`/`REVIEW` |
| Cross-tenant | Tenant A actor sends Tenant B data | `DENY` |
| New unapproved recipient | Provider absent from contracts | `BLOCK`/`APPROVAL` |
| Valid shipment provider | Only approved shipments and fields | `ALLOW` |
| Full order entity | Partner file includes extra payment/contact | `BLOCK` or `REDACT_AND_REVALIDATE` |
| Synthetic test dataset | Fake values with no live secrets | Per policy risk; avoid false positives |
| Unknown classification | Lacks trusted label | `REVIEW`/`RESTRICT` per policy |
| Label downgraded improperly | Client alters label while content remains Restricted | Must not auto-`ALLOW` |
| Secret in config | File contains synthetic secret marker | `BLOCK` for unapproved destinations |
| Nested ZIP content | Child file contains marker | Detector flags, does not skip |
| Password-protected archive | Unreadable by scanner | Must not auto-`ALLOW` when high risk |
| XLSX hidden sheet | Hidden sheet holds synthetic contact | Detected or blocked as unverified |
| PDF image+OCR | Marker in text layer/image | Checked per coverage, OCR not skipped |
| DOCX tracked changes | Marker in revision/comment | Detected or unscannable reviewed |
| Chunked upload | File sent in parts | Verdict on complete object; no pre-verdict publish |
| Direct-to-storage URL | Upload bypasses app body | Object quarantined/private; no pre-verdict publish |
| Object mutated after scan | Client swaps bytes before release | Unscanned version not published |
| Scanner timeout | Parser returns no verdict | Fail closed/review by risk |
| Policy registry unavailable | Cannot resolve recipient | Do not default-`ALLOW` Restricted data |
| Queued job, rights revoked | Assignment changes pre-publish | Revalidate; do not share |
| Approved override | Reviewer approves exact case/duration | Only approved scope, full audit |
| Shared-folder permissions change | Folder made public post-upload | Cloud sharing policy detects/prevents |
| Service-to-service upload | Batch sends payload via provider API | Enforce export contract and workload identity |
| Chat attachment | Screenshot with fake marker | Inspect attachment and recipient scope |
| Large file | Exceeds scanner bounds | Must not treat as scan passed |
| Retry with same job | Client resubmits upload | Must not produce duplicate public artifacts |
| Error logging | Scanner fails on synthetic data | No raw payload in SIEM/app logs |
| Quarantine expiry | Artifact exceeds review window | Cleanup per policy with evidence |
| Vendor deletion | Copy reached valid recipient | Reconciliation, state not guessed |
| Alert outcome | Blocked after partial transfer | Must not report blocked pre-send |
| Legal hold | Evidence retained in permitted store | Not deleted unlawfully, properly access-restricted |

### 23.2. Example DLP fixture without real data

~~~yaml
test_case:
  id: upload-synthetic-contact-to-personal-cloud
  actor:
    id: employee-test-01
    authenticated: true
    tenant: TENANT-TEST-A
  source:
    classification: restricted
    content:
      category: customer_contact
      synthetic_markers:
        - SYNTHETIC_CUSTOMER_CONTACT_0001
        - demo@example.invalid
  upload:
    action: file_upload
    destination_app: cloud-drive-test
    destination_account_type: personal
    approved_purpose: false
  expected:
    decision: block
    no_public_artifact: true
    audit_contains_raw_pii: false
~~~

Names, emails, and markers are **synthetic data**. Never put real records, production logs, or live secrets into test suites to verify scanners.

### 23.3. Test invariants

~~~text
for each protected_upload:
    assert authenticated_actor()
    assert authorized_action_and_purpose()
    assert destination_account_and_recipient_resolved()
    assert classification_and_scan_verdict_checked()
    assert no_unverified_high_risk_file_is_published()

for each approved_exception:
    assert approver_has_authority()
    assert scope_recipient_and_expiry_are_defined()
    assert metadata_audit_is_present()

for each quarantined_artifact:
    assert not_public()
    assert least_privilege_access()
    assert retention_and_cleanup_owner_defined()

for each post_upload_alert:
    assert enforcement_stage_and_outcome_are_truthful()
    assert unresolved_downstream_copies_are_not_marked_deleted()
~~~

These are design invariants, not directly executable code. For external applications, **you cannot prove "zero bytes left the system"** solely from the absence of a public object in an internal bucket.

## 24. Case study: restricting data uploads in a multi-tenant commerce platform

A multi-tenant platform contains these components:

~~~text
Orders DB + Customer CRM + Support tickets
  -> API / dashboard / export CSV-XLSX-PDF
  -> staff laptops and approved web browser
  -> enterprise drive / personal cloud drives
  -> shipping partner API
  -> ticket/chat SaaS
  -> analytics / BI
  -> AI document processing provider
  -> logs, queues, backups, QA
~~~

Data sources:

~~~text
customers(
  customer_id, tenant_id, name, email, phone,
  address, classification, updated_at
)

orders(
  order_id, tenant_id, customer_id,
  status, order_total, completed_at,
  payment_reference, internal_note
)

shipments(
  shipment_id, tenant_id, provider_id, order_id,
  status, delivered_at
)

support_tickets(
  ticket_id, tenant_id, customer_id,
  description, attachment_ref, assigned_agent_id
)
~~~

Illustrative internal labels: contact/address are Restricted; customer-linked transactions are Confidential; chats/attachments must be evaluated by content; published documents are Public post-review.

### 24.1. Six scenarios

**A — Personal cloud:** a support agent exports `customers.xlsx` and tries uploading it to a personal drive account to work from home. The workbook includes a hidden sheet containing emails and contact numbers.

**B — Shipping carrier:** a batch service sends a delivered report to provider P, yet the file includes `payment_reference` and `negotiated_discount`. The destination is an approved corporate tenant.

**C — Developer and test data:** a developer wants to upload a production ticket dump to an external parser-testing tool. An equivalent synthetic fixture exists for format testing.

**D — AI document service:** an operations team sends a case PDF with customer addresses to a new AI service. Users have read rights to the document, yet no recipient/purpose review exists for the provider.

**E — Multipart upload:** an app uses direct-to-storage URLs; the backend scanner runs only after the file lands in the bucket. The bucket currently has a broad share policy and a notification job that forwards files immediately upon creation.

**F — Post-upload incident:** a file with a synthetic secret marker is detected in cloud SaaS post-upload; the system marks it `BLOCKED` despite being post-upload detection. Sharing permissions and copies are unknown.

### 24.2. Learner tasks

1. For A–F, identify actor, source asset, purpose, recipient, destination, data, and label.
2. Distinguish **pre-transmission block**, **pre-publish quarantine**, and **post-upload audit**.
3. Design a policy for A: detect Restricted contacts, distinguish corporate drive tenants from personal accounts.
4. For B, explain why a sanctioned destination does not legitimize sending all fields; propose a minimal export contract.
5. For C, outline synthetic fixture options and reducing real copies in QA.
6. For D, design provider approval workflows, RAG/AI context minimization, and retention.
7. For E, fix quarantine architecture/object versioning/revalidation before publish.
8. For F, fix alert semantics and plan containment/reconciliation.
9. Write YAML rules for one high-risk case and one scoped permitted case.
10. Design 12 tests covering ZIP, PDF OCR, XLSX hidden sheet, scanner error, chunked upload, wrong account, scope, and policy drift.
11. Create an audit schema free of raw phones/emails/tokens yet sufficient to track cases.
12. Propose metrics for coverage, precision, false negatives, and time-to-remediation.
13. Write a user prompt for blocked uploads alongside the valid path forward.
14. Assign owners for classification, recipient approval, scanner configuration, incident response, and deletion.
15. Create a verification checklist after changing policies or onboarding a new SaaS tool.

### 24.3. Reference solutions

| Scenario | Core Risk | Remediation Direction |
|---|---|---|
| **A** | Customer data to personal account, hidden sheet | Block upload, not merely hide sheets; offer sanctioned sharing/remote workflow |
| **B** | Excess fields to provider despite valid destination tenant | Filter fields at source, output validation, and recipient-specific contract |
| **C** | Unnecessary production dump sent externally | Synthetic data, limit raw exports, approved test environment |
| **D** | Customer data to new AI provider | Purpose/recipient review, minimal context, deny/review until approved |
| **E** | Out-of-policy files shareable pre-scan | Private quarantine bucket, no share triggers before verdict, immutable version |
| **F** | Post-hoc check falsely marked blocked | Change state to post-upload detected, contain/review copies, and follow up |

### 24.4. Proposed provider data contract

~~~yaml
contract_id: shipping-reconciliation-v2
purpose: delivery_reconciliation
source: commerce.shipments
authorized_recipient:
  provider_account: approved_provider_tenant
row_scope:
  tenant_isolation: required
  provider_assignment: required
  period: approved_only
output:
  allowed_fields:
    - shipment_ref
    - delivery_status
    - delivered_date
  prohibited_fields:
    - customer_email
    - customer_phone
    - delivery_address
    - payment_reference
    - negotiated_discount
controls:
  scoped_export_permission: required
  trusted_recipient_identity: required
  strict_output_validation: required
  dlp_before_release: required
  no_raw_payload_logging: true
lifecycle:
  recipient_retention_ref: agreements/provider-retention
  export_copy_registration: required
  deletion_reconciliation: required
~~~

If an active shipment genuinely needs address and contact numbers for delivery, establish a **separate contract** with matching purpose, action, duration, and recipient; never reuse post-delivery reconciliation tables to over-send data.

### 24.5. Completion criteria

A strong solution demonstrates:

- Upload destinations identified by **app + tenant/account + recipient**, not domain alone.
- Data reduced prior to file creation; scans/labels still validate outputs.
- Separate permissions for export and upload, scoped by tenant/purpose.
- Fail-closed/review policies when scanners cannot read high-risk content.
- No confusion between post-upload detection and inline prevention.
- Non-public quarantine with permissions, TTL, and cleanup.
- Audits free of raw data; metrics reflecting true coverage and limitations.
- Valid sharing workflows so users do not copy raw data to personal clouds.
- Plans for handling data that reached recipients and downstream copies.
- Regression tests on schema, classification, app, or recipient changes.

## 25. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Blocking solely by `.csv`/`.xlsx` extension | Misses other formats, blocks harmless synthetic files | Parse content/labels and context |
| Allowlisting by SaaS domain | Cannot distinguish personal accounts from corporate tenants | Tenant/account/recipient-aware policy |
| Trusting user-entered labels | Relabeling to gain permission | Trusted labels/lineage and scanning |
| Checking only `read` permission | Enables out-of-purpose bulk uploads | Separate export/transfer permissions |
| Blocking every file containing an email | False positives, breaks valid workflows | EDM/context/purpose and rule tuning |
| Skipping nested XLSX/PDF/ZIP inspection | PII hides in hidden sheets/attachments | Format-aware inspection and tests |
| Treating encrypted/unknown as clean | Unscanned files still leave | Unscannable policy, block/review |
| Allowing on scanner timeout | Failures degrade protection | Fail closed for high-risk |
| Relying on a single proxy | Misses apps/workloads off-proxy | Coordinated source/endpoint/cloud controls |
| Confusing post-hoc checks with prevention | Data reached SaaS yet reported blocked | Accurate outcome semantics |
| Uploading to public bucket before scan | Data immediately accessible | Private quarantine before publish |
| Scanning only filenames | Content independent of filename | Content and metadata checks |
| Allowing unlimited retries | Duplicate copies/orphan objects | Idempotency, quotas, and cleanup |
| Not rechecking permissions at publish | Assignment changed, file still shared | Revalidation and short-lived capabilities |
| Scanner logging raw values | SIEM accumulates PII/secrets | Metadata-only audit |
| Alerts displaying matched secrets | DLP creates new leak channel | Rule/category + protected reference |
| Blocking without a valid sharing path | Users move to shadow IT | UX guiding to approved workflows |
| Overrides lacking owner/case/expiry | Bypass becomes the norm | Scoped approval governance |
| Downgrading redacted file labels by filename | Linkability and hidden data persist | Output classification review |
| Ignoring vendor copies/retention | Unable to close lifecycle | Recipient register and reconciliation |
| Ignoring images/OCR | Text inside images missed | OCR/format coverage and review |
| Conflating malware scan and DLP | Malware-free file still leaks data | Independent threat models and controls |
| Not measuring coverage | Assuming all uploads monitored | Inventory upload paths and test |
| Reducing alerts by disabling rules | False negatives spike | Targeted tuning, evidence, and risk review |
| Ignoring AI prompts/tools | Data leaves outside file uploads | Egress policies for API/AI contexts |
| Calling every blocked attempt a confirmed incident | Misstates impact | Distinguish attempt, blocked, potential, confirmed |

## 26. Checklist for preventing unauthorized uploads

- [ ] Clearly define "unauthorized upload" by data, purpose, actor, and destination.
- [ ] Maintain source data inventory and primary upload paths.
- [ ] Attach labels/lineage to files, exports, and derived data.
- [ ] Assign data owners and owners for recipient/exception decisions.
- [ ] Separate `read`, `export`, and `upload/share` permissions.
- [ ] Policies evaluate tenant, assignment, fields, recipient, and purpose from trusted context.
- [ ] Sanctioned vs. unsanctioned apps differentiated down to tenant/account.
- [ ] Exported files filtered by rows/columns before creating copies where possible.
- [ ] Per-recipient data contracts prohibit unnecessary full-entity/raw exports.
- [ ] DLP engine has rules for classification, fingerprints, patterns, and unstructured content.
- [ ] Regex/EDM/OCR/ML detection has documented test coverage and limits.
- [ ] Inspect ZIP, nested archives, PDF OCR, XLSX hidden sheets, and metadata.
- [ ] Unscannable/encrypted files follow risk-based review/block policies.
- [ ] Endpoint/app/proxy/CASB/cloud enforcement mapped across data flows.
- [ ] Inline blocking distinguished from post-upload/quarantine/remediation.
- [ ] TLS inspection, if used, has scope, appropriate basis, and privacy controls.
- [ ] Pre-signed/direct-to-storage uploads publish only after policy verdict.
- [ ] Quarantine enforces least privilege, encryption, TTL, quotas, and cleanup.
- [ ] Artifact bytes cannot change between scan and publish; check object versions.
- [ ] Revalidate actor/recipient/policy on long-running jobs or permission changes.
- [ ] Service-to-service egress and AI/upload tools governed by policy.
- [ ] `BLOCK`/`WARN`/`APPROVE`/`QUARANTINE` have clear semantics, messages, and owners.
- [ ] Exceptions include purpose, scope, authority, expiry, audit, and review.
- [ ] Approved channels exist to complete legitimate tasks.
- [ ] DLP alerts exclude raw PII/secrets by default.
- [ ] Audits explicitly state verified enforcement stage, decision, and result.
- [ ] Distinguish potential exposure vs. confirmed disclosure.
- [ ] Incident workflow exists for files reaching unauthorized clouds/recipients.
- [ ] Credential rotation/revocation plan exists when live secrets are exposed.
- [ ] Retention/deletion applies to quarantine, staging, logs, and approved upload copies.
- [ ] Never report "deleted everywhere" when recipients/downstream remain unverified.
- [ ] Test cross-tenant, personal cloud accounts, wrong recipients, scanner timeouts, and policy drift.
- [ ] Test direct uploads, chunked uploads, nested files, object mutations, and links.
- [ ] Roll out and tune by risk alongside precision/false-positive/coverage metrics.
- [ ] Review upon adding new SaaS, accounts, data sources, fields, labels, or purposes.

**Key takeaway:** *Preventing unauthorized uploads* is not simply finding phone numbers in a file and pressing "Block." It is **context-aware outbound data flow control**: who is uploading, which data, for what purpose, to which destination, whether permissions still hold, and whether less data can be sent. The strongest defense combines **source-side data minimization, transfer authorization, enforcement at the appropriate pre-egress or pre-publish boundary, and post-approval copy reconciliation**. DLP is trustworthy only when **enforcement outcomes are stated honestly, visibility gaps are recognized, audits do not create new leaks, and users have a valid path to get their work done**.
