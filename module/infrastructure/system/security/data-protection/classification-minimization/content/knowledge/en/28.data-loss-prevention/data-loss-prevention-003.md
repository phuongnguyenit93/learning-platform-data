# Preventing Outbound Copying

## Learning Objectives

After this lesson, learners can:

- Explain **preventing outbound data copying** in **Data Loss Prevention (DLP)**, understanding it as controlling data moving outside managed boundaries rather than merely disabling the Copy key.
- Identify copy channels: **clipboard, download, export, print, USB, email, chat, cloud sync, share links, API/webhook, ETL/BI, logs, screenshots, AI/RAG, and test environments**.
- Distinguish **data at rest, in use, in motion**, permission transition points, and copy lifecycles.
- Make decisions based on **classification, tenant, subject, resource, relationship, purpose, action, recipient, destination, device posture, and field/row scope**.
- Combine **server-side authorization, least privilege, minimization, endpoint DLP, SaaS governance, egress filtering, approval/JIT, and auditing** instead of relying on a single technique.
- Explain the limitations of blocking `Ctrl+C`, disabling text selection, watermarks, screenshot policies, VDI, and DLP content inspection.
- Design YAML policies, JSON Schemas, pseudocode, and test matrices using synthetic data, verifying the exact channel and enforcement point.
- Manage false positives/false negatives, legitimate exceptions, incident response, recipient copies, retention, and backup restores.
- Communicate limitations honestly: **no conventional software mechanism can guarantee that someone who has viewed information cannot record it by other means**.

This lesson belongs to the **Data loss prevention** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope; applying masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle. **Preventing outbound copying** connects these principles to enforcement points: **permission to view data does not automatically grant permission to carry that data into another environment, application, or recipient**.

## 1. What is outbound copying?

A support agent authorized to view a ticket can perform:

1. Highlight text and select Copy.
2. Copy tables or formatted HTML content.
3. Download documents or export CSV, XLSX, or PDF.
4. Print pages or save via a virtual printer.
5. Take screenshots, record the screen, or photograph with another phone.
6. Copy files from a machine to a USB drive or cloud-synced folder.
7. Paste content into personal email, chat, browsers, or personal AI apps.
8. Create public links or invite guests to shared folders.
9. Use API/GraphQL automation to paginate through records.
10. Use webhooks, ETL jobs, connectors, or service accounts for bulk transfers.
11. Recover raw content from logs, traces, caches, backups, or test environments.
12. Forward data already received by a third party to a subprocessor.

**Copying is not synonymous with the clipboard alone.** The core risk is **information crossing an approved boundary and appearing where audiences, purposes, permissions, retention, or further sharing capabilities differ**.

### Illustrative Scenario

A support agent is assigned case `CASE-EXAMPLE-104` and only needs to know:

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "verificationStatus": "REVIEW_REQUIRED"
}
```

If the application lets the agent download full ID document photos, OCR text, and emails and then paste them into an unapproved AI tool, the problem lies not in the Copy shortcut, but in **permissions, provisioned data, recipients, and egress boundaries**.

A better approach is **returning only the status from an authorized API**, without providing photos or raw OCR text to the agent at all. When excess data is absent from the response, many copy channels no longer have that data to take.

## 2. Data at rest, in use, and in motion

| State | Examples | Control Points |
| --- | --- | --- |
| **At rest** | Databases, object storage, file servers, SaaS, backups | Classification, permissions, encryption, retention |
| **In use** | App display, desktop, memory, clipboard, VDI | Application permissions, endpoint controls, session policies |
| **In motion** | HTTP responses, email, file uploads, APIs, webhooks, SFTP | Egress policies, destination validation, DLP inspection, transport protection |

A document can move from a database (at rest) to a browser (in use), become a downloaded file (in motion), and then be stored in a personal cloud (at rest). **A single control layer at the database is insufficient across the entire lifecycle.**

### Encryption differs from copy prevention

TLS/mTLS protects against certain transit risks. Disk encryption helps protect against lost devices. Yet someone authorized to decrypt can still copy or forward the content. **Encryption does not replace controls over recipients, actions, purposes, and data scope.**

## 3. The "external" boundary must be defined

"External" does not mean only the public Internet. Within the same cloud tenant or company, multiple governance boundaries exist.

| Flow | Why Control Is Needed? |
| --- | --- |
| Internal app → OS clipboard | Other apps or clipboard history may read it |
| Production → developer laptop | Different permissions, environment, and retention |
| Tenant A → Tenant B | Cross-tenant data leakage risk |
| Web app → Downloads folder | OS or cloud sync receives a new copy |
| Ticket → personal email | Unapproved recipient and storage |
| Internal API → SaaS vendor | Processor, subprocessor, processing region, and retention |
| BI dashboard → public link | Audience expands and is hard to revoke |
| AI prompt → model provider | Provider has separate logging/training policies and copies |
| DB → log collector | Collector has different permissions and purpose than source |
| VDI → local clipboard | Crosses remote session boundary |
| File server → removable media | Copy leaves managed infrastructure |

A familiar internal IP or email domain **does not automatically prove the right recipient and purpose**. Check actual identity, project, contract, tenant, and storage location.

## 4. Data inventory for DLP

Before applying rules, know which assets are being copied.

| Attribute | Question |
| --- | --- |
| `asset_id` / `asset_type` | Document, record, log, report, or derived data? |
| `data_owner` | Who is accountable for content and policy? |
| `processing_activity_ref` | Why is it collected/processed? |
| `classification_ref` | How sensitive is it, and are there compartments? |
| `tenant_ref` | Which tenant/organization scope does it belong to? |
| `field_schema_version` | Which fields are permitted to leave? |
| `source_asset_ref` | Where is the authoritative source? |
| `derived_assets` | Which OCR, BI, chunks, exports, and caches are created? |
| `approved_recipient_refs` | Which destinations are approved per purpose? |
| `allowed_actions` | View, copy, download, bulk export, print, share? |
| `retention_policy_ref` | How long are primary and copies retained? |
| `lineage_ref` | When correcting/deleting/revoking, where are copies found? |

A `RESTRICTED` label helps identify data needing protection, but **does not by itself state who may send which fields to which recipient**.

### What DLP cannot always see

Detectors can find phone numbers or secret prefixes, yet sensitive documents may also contain:

- Free text describing rare events.
- Images, scanned files, OCR, or audio.
- PDF metadata, filenames, EXIF, hidden sheets.
- Linkable stable hashes/tokens.
- Inferences or sensitive statuses lacking regex patterns.
- Valuable business data that matches no PII pattern.

Never auto-allow sharing solely because **no pattern was detected**. DLP content detection must combine with classification and access policies.

## 5. View permissions and copy permissions are distinct actions

A sound policy separates:

- `read_masked` — view data-reduced fields.
- `read_restricted` — view raw values under an approved need.
- `copy_text` — copy permitted text portions.
- `download_file` — download a single asset.
- `print_document` — print or generate a printable copy.
- `bulk_export` — export multiple records.
- `share_link` — grant access to others.
- `send_email_attachment` — transfer files via email.
- `send_to_processor` — send to vendors/AI.
- `external_api_transfer` — egress via services.
- `publish` — publish broadly.
- `detokenize` — look up mapping to obtain raw values.

### Illustrative matrix

| Subject | Action | Reference Decision |
| --- | --- | --- |
| Agent assigned to ticket | View masked status | `ALLOW_MASKED` |
| Agent assigned to ticket | Copy raw ID document to personal email | `DENY` |
| Dedicated reviewer | View document within workflow | Scoped `ALLOW_RESTRICTED` |
| BI analyst | Export full customer profiles to compute COUNT | `DENY/REVIEW`, use aggregate |
| Notification service | Send status to approved processor | `ALLOW_MINIMIZED` |
| Guest outside project | Download restricted file | `DENY` |
| Test job | Copy production snapshot to laptop | `DENY/REVIEW`, prefer synthetic |
| Justified emergency | Export a defined set of evidence | `BREAK_GLASS` when conditions met |

**Holding `read_restricted` does not grant `bulk_export`.** A technical "admin" role likewise has no automatic right to use content for arbitrary purposes.

## 6. Multi-dimensional policy: subject, asset, purpose, recipient

```text
CopyDecision = Policy(
  subject, role, relationship, session,
  source_asset, classification, tenant,
  requested_action, approved_purpose,
  field_set, record_scope, volume,
  recipient_identity, destination, channel,
  device_posture, time, policy_version
)
```

Do not treat clearance as a scoring system where "high clearance compensates for wrong tenant." **Wrong recipient, wrong purpose, or wrong resource** must be handled per policy, even if the sender holds internal access.

### Mandatory questions

1. **Who** is acting, and is their identity verified?
2. **Which data** and which label/tenant does it belong to?
3. **Which action:** view, copy, print, download, export, send, publish?
4. **Which purpose** is authorized?
5. **Which recipient** as a specific entity, not just a domain?
6. **Are volume and fields** genuinely needed?
7. **Is device/session posture** commensurate with risk?
8. **How long** do permissions/copies persist?
9. **How are secondary copies** at recipients, logs, backups, and processors governed?

If critical metadata is missing, do not fall back to `ALLOW_ALL`. Return `DENY` or `REVIEW_REQUIRED` depending on policy and risk.

## 7. Multi-layered PEP/PDP architecture

```mermaid
flowchart TD
  USER["Actor / workload identity"] --> APP["Browser, desktop, API, export"]
  APP --> PDP{"PDP: actor, asset, purpose, action, recipient?"}
  IAM["IAM, assignment, device posture"] --> PDP
  META["Data inventory, label, tenant, source version"] --> PDP
  REG["Recipient registry + share contract"] --> PDP
  PDP -- "DENY / REVIEW" --> STOP["Do not provide payload / route to approval"]
  PDP -- "ALLOW and obligations" --> MIN["Field/row projection, mask, aggregate"]
  MIN --> PEP["PEP: API, file gateway, connector"]
  PEP --> EP["Endpoint, clipboard, print, USB controls"]
  PEP --> NET["Email/SaaS/network egress DLP"]
  EP --> OUT["Approved destination"]
  NET --> OUT
  PEP --> AUD["Audit metadata"]
  OUT --> LIFE["Retention, revoke, copy reconciliation"]
```

- **PDP:** evaluates policy and returns a decision.
- **PEP:** enforces at exact points along the data path.
- **PIP:** authoritative sources for roles, labels, assignments, recipients, purposes.
- **PAP:** where owners manage/version policies.
- **DLP:** supports detection, blocking/warning based on content and context.
- **Audit:** records provable outcomes without storing raw content unnecessarily.

No single enforcement point sees every path. UI policies do not automatically govern APIs. Endpoint agents do not automatically govern server-side webhooks. Network gateways cannot inspect all encrypted traffic.

## 8. Risk-based response decisions

| Decision | When Used | Notes |
| --- | --- | --- |
| `ALLOW_MINIMIZED` | Valid purpose, recipient, scope | Only approved fields/records |
| `ALLOW_MASKED` | Recipient needs partial representation | Masked is not necessarily anonymous |
| `WARN` | Risk of wrong destination but not strictly prohibited | Must not bypass hard-denies |
| `JUSTIFICATION_REQUIRED` | Legitimate need requiring rationale | Reason code, scope |
| `APPROVAL_REQUIRED` | New recipient, bulk, or highly sensitive doc | Owner, expiry, audit |
| `QUARANTINE/REVIEW` | Unclassified or suspicious | Do not hold raw data indefinitely |
| `BLOCK` | Wrong role, tenant, recipient, or purpose | Avoid generating payload if possible |
| `BREAK_GLASS` | Approved emergency procedure | JIT, bounded, and post-hoc reviewed |

An effective DLP program requires **sufficiently fast valid paths**. Blocking everything without supporting legitimate workflows pushes users into unmanaged shadow SaaS.

## 9. Blocking Ctrl+C in the browser is not a security boundary

A web app may intercept `copy`, `cut`, `paste`, context menu, or selection events. However:

- Raw content may already have reached the browser via network responses.
- Users can view data in developer tools, caches, HTML/DOM.
- Pages can be printed/saved, screenshotted, or screen-recorded.
- Extensions and assistive tools can access displayed content.
- JavaScript handlers may fail to run or be modified.
- APIs can be called directly instead of clicking UI buttons.
- External cameras can photograph rendered pixels.

**Blocking `Ctrl+C` is merely a UI adjustment**; it is not proof that data cannot leave the application.

### Higher-value measures

1. Server returns **only the exact fields** the user is permitted to see.
2. Mask/omit at the backend or source query.
3. Separate actions and PEPs for downloads/exports.
4. Bound record counts and bulk search rights.
5. Cache scoped by tenant/user/policy/version where appropriate.
6. On managed devices, enforce tested endpoint/enterprise browser policies.
7. Watermarks and audits support deterrence/tracing, not absolute prevention.

Avoid arbitrarily disabling text selection/copying everywhere, as it degrades **accessibility and legitimate work**.

## 10. Clipboard: data escaping application boundaries

The clipboard can hold plain text, HTML, images, file references, and rich formats.

| Path | Risk |
| --- | --- |
| Copy text | Pasting into personal email/chat |
| Copy rich text | Carries hidden links/table metadata |
| Copy image | Content becomes pixels hard to text-scan |
| File copy | Creates new copy locally/on removable media |
| Clipboard history | Data persists after the action |
| Cloud clipboard | Syncs across devices/accounts |
| Remote clipboard | Crosses VDI/local boundary |
| Background apps | May read clipboard depending on OS permissions |

### Control design

- On **managed endpoints**, consider app-to-app restrictions per policy and OS/agent capabilities.
- For **remote desktop/VDI**, evaluate clipboard redirection, file transfers, and drive mapping.
- For **unmanaged endpoints**, reduce displayed content and restrict raw downloads.
- Review **cloud clipboard sync** and receiving app permissions.
- Test across real OS, browser, app, and agent versions.
- Document limitations: no agent controls every clipboard format across all environments.

Never rely on a browser clipboard event to control file downloads, API responses, or screenshots.

## 11. Screenshots, screen recording, and external cameras

Once someone can see data, they can:

- Use the OS screenshot tool.
- Capture via meeting software or screen recorders.
- Photograph with a second camera/phone.
- Manually transcribe read information.

Some OS/app frameworks offer options to restrict screenshots or window capture on **specific channels**. Actual effectiveness depends on platform and version, and **cannot stop external cameras or all recording methods**.

### Practical defenses

- Do not display raw values if unnecessary.
- Show only record/field subsets needed for the task.
- Require step-up auth for sensitive reveals when policy dictates.
- Prevent bulk queries; apply scoped quotas/rates.
- Apply personalized watermarks when justified, recognizing them as **deterrence/investigation aids**, not absolute blockers.
- Use managed environments for high-risk tasks.
- Maintain reporting and investigation workflows for suspected unauthorized copying.

Watermarks carrying actor/session IDs are also personally linkable metadata requiring separate access controls and retention.

## 12. Endpoint DLP and device management

Channels to assess on managed devices:

- Copying files to USB/removable media.
- Uploading files to personal cloud drives or services.
- Printing to physical or virtual printers.
- Pasting into unapproved applications.
- Syncing files to another cloud account.
- Sharing via Bluetooth or platform-specific file transfers.
- Remote desktop clipboard, mapped drives, peripheral redirection.
- Access via native apps outside agent coverage.

### Endpoint matrix

| Context | Reference Decision |
| --- | --- |
| Unmanaged device and restricted data | Minimize view, block raw download, or require managed session |
| Unapproved USB | Block/review per policy |
| Copy to managed app for valid case | May allow |
| Paste to personal app/cloud | Block per control capability and context |
| Print restricted document | Separate action; approval or block |
| Offline agent | Defined and tested offline policy |
| Approved vendor with compliant device | Allow minimized per contract |
| File downloaded before revocation | Do not promise the file self-destructs |

**Not all OSes, licenses, or endpoint agents support identical capabilities.** Test in practice and never claim control broader than actual visibility/enforcement.

### BYOD

On personal laptops/phones, organizations typically cannot govern the entire clipboard, filesystem, sync clients, and apps. Options include data-reduced web views, device compliance requirements, VDI, or download restrictions. External cameras and previously captured copies remain limits.

## 13. USB, files, and cloud sync

A file downloaded from an app can be copied onto a USB drive or a folder automatically synced to a personal cloud.

### Layered defenses

1. **Application:** generate exports only if genuinely needed, with minimal query projections.
2. **Storage:** temp files have owner, scope, TTL, permissions, and audit.
3. **Endpoint:** removable media/cloud sync policies per platform capability.
4. **SaaS:** restrict accounts/destinations, guest/public sharing.
5. **Egress:** inspect recipients/destinations, not only file extensions.
6. **Lifecycle:** know which copies remain in logs, caches, backups, and processors.

Never rely solely on `.pdf` or `.csv` extensions: files can hold archives, embedded objects, or be renamed. Likewise, do not treat an **encrypted USB drive** as a license to transfer data: anyone holding the key can still read and reuse it.

### Auto-synced files

A Downloads folder may be a synced folder without the user ever clicking Upload. Check sync client account scope, storage region, and onward sharing paths. If destination control is lacking, prefer **disallowing raw downloads** where unnecessary.

## 14. Printing, virtual PDFs, and exports

Disabling Download while leaving Print open creates an alternate export path. Formats also carry metadata beyond what is visible:

| Format | Easily Missed Content |
| --- | --- |
| CSV | Extra columns, formula-bearing cells, filenames |
| XLSX | Hidden rows/sheets, comments, formulas, metadata |
| PDF | Text layer, annotations, embedded attachments, author |
| Image | EXIF, faces, QR codes, background elements |
| ZIP | Extra files, filenames, nested archives |
| HTML | Hidden DOM, data attributes, comments |
| Dashboard screenshot | Small groups or sensitive values in charts |

**Covering text with a black rectangle in a PDF does not guarantee the text layer is removed.** Validate the actual output artifact.

### Sample export pipeline

```text
Export request
 -> Authenticate + authorize actor/resource/action/tenant
 -> Verify purpose, recipient, scope, approval
 -> Query approved rows and fields
 -> Mask/redact/aggregate if required
 -> Create temporary artifact with TTL and access control
 -> Validate output contents and metadata
 -> Share via approved destination/download gateway
 -> Audit delivery, revoke and cleanup
```

Bulk exports carry different risks than reading a single record. Bound volume, time windows, rates, and separate permissions.

## 15. Email and collaboration apps

Risks:

- Autocomplete picking the wrong recipient.
- Mailing lists containing unintended external members.
- Forwarding rules sending mail to personal accounts.
- Shared mailboxes and email archives storing copies.
- Attachments downloaded or forwarded uncontrollably.
- Guest/public links opened to broad audiences.
- Chat apps with previews, AI integrations, search, and separate data retention.

### Sharing policies

- Verify **specific recipients** via identity/registry, not just email domains.
- Evaluate content, classification, purpose, owner, and contracts.
- Minimize files/fields before sending.
- Use authenticated, expiring share links where appropriate instead of raw attachments.
- Verify forwarding/guest permissions, onward transfers, and processor retention.
- Log audit metadata rather than copying attachments into alert logs.
- Maintain correction/deletion notices and reconciliation when sources change.

**Revoking a link or "recalling an email" does not delete already-downloaded or forwarded copies.** Separate online access revocation from recipient copy deletion.

## 16. APIs/webhooks/service-to-service are also copying

A service can export data via REST, GraphQL, gRPC, event buses, SFTP, or webhooks without any clipboard interaction.

### Risks

- Read endpoints returning entire entities.
- GraphQL nested resolvers lacking field-level authorization.
- Export jobs running under broad service accounts.
- Webhooks serializing full customer profiles for recipients needing only status.
- Retries/DLQs retaining raw payloads.
- Client-supplied recipient URLs with unchecked destinations.
- SDKs/HTTP clients logging requests or responses.
- Caches/indexes holding stale copies post-revocation.
- AI agents invoking tools with backend authority instead of caller authority.

### Minimal contract

For example, an approved vendor only needs the status of a specific case:

```json
{
  "eventId": "EVT-EXAMPLE-104",
  "eventType": "case.verification.completed",
  "caseRef": "CASE-EXAMPLE-104",
  "verificationStatus": "REVIEW_REQUIRED",
  "occurredAt": "2026-11-30T10:00:00+07:00"
}
```

`caseRef` can still link to an individual; a minimal-field payload **is not automatically anonymous**. Check purpose, recipient, tenant, and retention.

### JSON Schema blocking extra fields outside the contract

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["eventId", "eventType", "caseRef", "verificationStatus", "occurredAt"],
  "properties": {
    "eventId": {"type": "string"},
    "eventType": {"const": "case.verification.completed"},
    "caseRef": {"type": "string", "maxLength": 64},
    "verificationStatus": {
      "type": "string",
      "enum": ["VERIFIED", "REJECTED", "REVIEW_REQUIRED"]
    },
    "occurredAt": {"type": "string"}
  }
}
```

`additionalProperties: false` only works if the validator actually runs. It does not ensure the right recipient or authorized actor; combine with PEP/PDP.

### SSRF and destination registry

Never take a client-supplied `recipientUrl` to send sensitive content. Use an approved destination registry, validate redirects/DNS/network egress, and credentials. **An mTLS endpoint in the wrong organization is still the wrong recipient.**

## 17. DLP content detection has false positives and false negatives

| Technique | What It Detects? | Limitations |
| --- | --- | --- |
| Regex/pattern | Emails, patterned IDs, secret prefixes | False positives/negatives, unusual formats |
| Dictionary/keyword | Keywords and document names | Lacks context |
| Classification label | Owner-applied labels | Missing/wrong labels or tampered |
| Exact data match | Matches known sources | Needs protection for reference datasets/fingerprints |
| Document fingerprint | Similar copies of a document | Edits/compression may degrade matching |
| OCR/image analysis | Content in scanned images | Image quality, language, speed |
| ML classifier | Free text/data categories | Drift, false positives, explainability |
| Context rules | Actor, recipient, purpose | Depends on trusted metadata |
| Anomaly detection | Bulk exports, volume spikes, new destinations | Signal only, does not prove leakage |

### False positives

A **synthetic** file containing ID-like patterns gets blocked. The fix is not disabling DLP globally, but evaluating source, purpose, test environment, scoped exceptions, and risk.

### False negatives

An ID photo or compressed archive contains PII missed by detectors. Never default-allow merely because **no match was found**; source classification, action, and recipient must still be checked.

### Encrypted content

Network sensors cannot read ciphertext. Instead of decrypting everything unconditionally, enforce **before encryption, at authorized apps or endpoints**, paired with network destination policies. Unscannable files should follow risk-based policy rather than being assumed non-sensitive.

## 18. VDI, remote sessions, and restricted screens

VDI can keep most data inside managed infrastructure, reducing the need to move raw files locally. Evaluate:

- Clipboard redirection.
- File upload/download between remote and local.
- Drive mapping.
- Printer redirection.
- USB/peripheral mapping.
- Local screen capture/recording.
- Browser/download/email inside the remote desktop.
- Session recording/logging and admin privileges.
- Accessibility and completing legitimate tasks.

Even a VDI locking clipboard/printing **cannot stop someone using an external camera to photograph the screen**. Minimize displayed data and govern access accordingly.

## 19. AI/LLM and RAG: pasting into prompts is also egress

Users copying ticket contents into a personal chatbot is a data transfer. Internal applications calling model providers can also cross new trust boundaries.

### Places data persists

- Prompts and tool arguments.
- Model response/answer caches.
- RAG chunks, embeddings, and source references.
- Agent traces, telemetry, error logs.
- Provider-side retention, training/evaluation.
- File uploads and provider temporary assets.
- Downstream transfers to subprocessors.

### Pre-provider data minimization flow

```mermaid
flowchart TD
  SRC["Source: label, tenant, ACL, source version"] --> AUTH{"Is caller authorized for source/action?"}
  USER["Caller + purpose"] --> AUTH
  AUTH -- "No" --> STOP["Do not fetch/transfer"]
  AUTH -- "Yes" --> RET["Retrieve exact resource/chunk"]
  RET --> MIN["Field projection + redaction/aggregation"]
  MIN --> DEST{"Provider/tool approved for purpose?"}
  DEST -- "No" --> STOP
  DEST -- "Yes" --> CALL["Call provider via approved egress"]
  CALL --> OUTPUT["Check answer/citation/recipient"]
  OUTPUT --> AUD["Metadata audit, limit raw prompt logs"]
  SRC --> CHANGE["Source relabeled, revoked, deleted"]
  CHANGE --> RET
  CHANGE --> OUTPUT
```

**Never pass unauthorized chunks into a prompt and instruct the model "do not reveal this."** Data crossed the boundary the moment the model received the prompt.

### If a model is unnecessary, do not transfer

If only `verificationStatus` is needed, use an authorized status API. There is no need to send ID photos or OCR text to a model. When a model is required, send only approved fields/chunks and review provider, region, retention, and secondary input usage rights.

## 20. Production to test/staging is also a copy path

Data copied from production to developer laptops or test systems faces broad permissions, unreviewed logs, uncontrolled backups, or live external endpoints.

### Priority order

1. Use **synthetic fixtures** when only schemas, formats, error cases, and table relations are needed.
2. Generate fake data using test-environment tenants, users, emails, phones, and keys.
3. Use sandbox credentials and provider test endpoints.
4. Never copy raw production data locally just for convenience reproducing a bug.
5. When production-derived subsets are genuinely needed, require purpose, owner, approval, transformation, and privacy review.
6. Control source-to-test transfers rather than waiting until raw data lands in test to mask it.
7. Govern test retention, CI artifacts, issue attachments, logs, and snapshots.
8. Verify no stable pseudonyms, free text, or quasi-identifiers allow out-of-scope re-identification.

**Masked/pseudonymized data does not automatically become anonymous.** A stable hash shared between production and test can still link activities and create risk.

## 21. DLP audits must not store extra raw copies

DLP can detect a sensitive payload and raise an alert. If the system attaches the **entire blocked payload** to alerts, reports, or tickets, it creates a new raw data store.

### What metadata should be logged?

| Field | Role |
| --- | --- |
| `event_id` / `correlation_ref` | Tracing and deduplication |
| `asset_ref` / `classification_ref` | Asset and label |
| `actor_ref` / `workload_ref` | Who performed the action |
| `tenant_ref` | Source scope |
| `action` / `channel` | Copy, print, export, upload, etc. |
| `recipient_ref` / `destination_ref` | Intended/actual destination |
| `policy_id` / `policy_version` | Policy applied |
| `decision` / `reason_code` | Allow, block, review |
| `detector_signal_code` | Signal type, not raw value |
| `outcome` | Where blocked, whether sent |
| `exception_ref` | Valid approval if present |
| `copy_reconciliation_state` | Any unhandled secondary copies |
| `retention_policy_ref` | Audit lifecycle |

If incident response needs original evidence, maintain a **restricted evidence store** with permissions, owners, expiry, and integrity controls. Never place ID photos, tokens, passwords, or OCR text in general DLP dashboards.

### Even a "block" has limits

An app may block sending a file externally, yet a raw file may already exist in staging pre-block or in logs. Audits must record **at which point blocking succeeded**, without claiming all copies are absent unless verified.

## 22. YAML policy for preventing outbound copying

The template below expresses policy requirements; **it is not a direct configuration for a specific DLP product**.

```yaml
copy_egress_policy:
  policy_id: DLP-RESTRICTED-CASE-EXAMPLE-V1
  status: DRAFT_FOR_REVIEW
  owner_role: data-protection-owner
  processing_activity_ref: ACT-SUPPORT-CASE-HANDLING

  source:
    asset_type: restricted_case_data
    classification_ref: RESTRICTED-CASE
    tenant_scope: authorized_case_only
    source_version_required: true
    identity_image_to_support_export: forbidden

  subject:
    require_authentication: true
    require_case_relationship: true
    action_entitlement_required: true
    deny_if_unknown_scope: true

  device:
    bulk_export_requires_managed_device: true
    unmanaged_endpoint_raw_download: forbidden
    clipboard_inter_app_control:
      enabled_where_supported: true
      limitations_documented: true

  actions:
    read_status:
      decision: allow_minimized
      fields: [case_ref, case_status]
    copy_raw_document:
      decision: deny
    bulk_export:
      decision: approval_required
      require_purpose_and_volume_review: true
    external_webhook:
      decision: allow_only_with_recipient_contract
    public_link:
      decision: deny_for_restricted_assets

  recipient:
    registry_approval_required: true
    arbitrary_client_url: forbidden
    personal_cloud_destination: forbidden
    onward_transfer_review_required: true

  output:
    minimize_before_egress: true
    unknown_fields: deny_or_omit
    raw_payload_in_log: forbidden
    masking_not_assumed_anonymity: true

  exceptions:
    require_owner_approval: true
    require_justification: true
    time_limited: true
    scope_limited: true
    review_after_use: true

  lifecycle:
    source_retention_ref: CASE-DATA-RETENTION
    export_retention_ref: CASE-EXPORT-RETENTION
    processor_deletion_follow_up: required
    restore_reconciliation: required

  audit:
    metadata_only: true
    audit_retention_ref: DLP-AUDIT-RETENTION

  governance:
    policy_version: 1
    reviewer_role: privacy-and-security
    approval_ref: null
    integration_test_ref: null
```

### Reading the policy

- `DRAFT_FOR_REVIEW` with `approval_ref: null`: not yet approved for production.
- `deny_if_unknown_scope`: never fail-open permissions when owner/tenant/classification is missing.
- `clipboard_inter_app_control`: may require a suitable endpoint agent and is effective only on verified channels.
- `bulk_export` is a separate permission from `read_status`.
- `minimize_before_egress` should run at the source/API/exporter rather than waiting for network DLP to scan raw payloads.
- `processor_deletion_follow_up`: do not report everything deleted merely upon sending a notice to the recipient.
- YAML states intent; **real PEPs, tests, and operations** make it an actual control.

## 23. Pseudocode for API data transfer decisions

Python example illustrating logic to **verify source, sender, recipient, and field set prior to calling egress**.

```python
def transfer_case_status(
    caller, case_ref, recipient_ref,
    identity, repository, policy, recipients, egress, audit
):
    subject = identity.resolve_verified(caller)
    if subject is None:
        return {"status": "DENIED"}

    # Do not trust arbitrary URLs, purposes, or tenants sent by client.
    recipient = recipients.get_approved(recipient_ref)
    if recipient is None or not recipient.active:
        return {"status": "RECIPIENT_REVIEW_REQUIRED"}

    case = repository.load_authoritative_case_metadata(case_ref)
    if case is None:
        return {"status": "DENIED_OR_NOT_FOUND"}

    decision = policy.evaluate(
        actor_ref=subject.id,
        action="external_status_transfer",
        tenant_ref=case.tenant_ref,
        asset_ref=case.asset_ref,
        classification=case.classification_ref,
        relationship=case.assignment_ref,
        purpose_ref="approved_case_notification",
        recipient_ref=recipient.id,
        source_revision=case.revision,
    )
    if not decision.allowed:
        audit.record_metadata(
            action="external_status_transfer",
            asset_ref=case.asset_ref,
            decision="DENY",
            reason_code=decision.reason_code,
        )
        return {"status": "DENIED"}

    # Fetch only approved columns instead of loading full customer entity.
    payload = repository.fetch_approved_case_projection(
        asset_ref=case.asset_ref,
        tenant_ref=case.tenant_ref,
        expected_revision=case.revision,
        allowed_fields=decision.field_allowlist,
    )
    if payload is None:
        return {"status": "STALE_SOURCE_OR_NOT_FOUND"}

    if not policy.validate_destination_and_payload(
        decision, recipient, payload
    ):
        return {"status": "EGRESS_BLOCKED"}

    outcome = egress.send_with_approved_contract(
        recipient=recipient, payload=payload
    )
    audit.record_metadata(
        action="external_status_transfer",
        asset_ref=case.asset_ref,
        recipient_ref=recipient.id,
        decision="ALLOW",
        outcome=outcome.status,
    )
    return {"status": "TRANSFER_ATTEMPTED", "delivery": outcome.status}
```

**This is pseudocode**, omitting transactional outbox, idempotency, retries, races, timeouts, or recipient acknowledgments. A production version must:

- Verify permissions at **send time**, not only at job creation.
- Bind `source_revision`; avoid replaying modified/revoked data.
- Pull recipient endpoints from a registry, preventing out-of-scope redirects and SSRF.
- Keep retry/DLQ payloads minimal per policy.
- Enforce schema/contract validation at egress.
- Avoid using a full-access service account credential to bypass resource scoping.
- Record actual audit outcomes: `ATTEMPTED` is not `DELIVERED`.

## 24. Illustrative Java code: minimal export DTO

Instead of returning raw entities from the backend to agents or export workers, a Spring Boot application can create a **DTO containing only approved fields**.

```java
package example.dlp;

public record CaseStatusView(
    String caseRef,
    String verificationStatus
) {}
```

Illustrative service:

```java
package example.dlp;

public final class CaseStatusService {

    private final CaseRepository repository;
    private final SharePolicy sharePolicy;

    public CaseStatusService(
        CaseRepository repository,
        SharePolicy sharePolicy
    ) {
        this.repository = repository;
        this.sharePolicy = sharePolicy;
    }

    public CaseStatusView getStatus(
        VerifiedActor actor,
        String caseRef
    ) {
        CaseMetadata meta = repository.findMetadata(caseRef)
            .orElseThrow(() ->
                new AccessDeniedException("NOT_FOUND_OR_DENIED"));

        boolean allowed = sharePolicy.canReadStatus(
            actor,
            meta.tenantRef(),
            meta.caseRef(),
            meta.classificationRef(),
            "support_case_handling"
        );

        if (!allowed) {
            throw new AccessDeniedException("NOT_FOUND_OR_DENIED");
        }

        // Projection fetches only genuinely needed fields, scoped by tenant/case.
        return repository.findApprovedStatusProjection(
            meta.tenantRef(), meta.caseRef()
        ).orElseThrow(() ->
            new AccessDeniedException("NOT_FOUND_OR_DENIED"));
    }
}
```

The code uses hypothetical interfaces/classes to illustrate architecture; **it is not standalone compilable code**. Production requirements to add: authn, resource action authorization, TOCTOU/versioning, error handling, cross-tenant tests, cache policies, and rate limits.

### A small DTO alone is not enough

If the repository fetches the entire entity first and the serializer merely outputs two fields, raw data has already entered the process and may be logged/cached. **Source-side projection** limits data traversing layers, though permissions and record scope must still be verified.

### Preventing mass assignment

Never let clients supply `includeRaw=true`, `tenantId`, or `purpose=approved` to expand permissions. The backend must resolve decision attributes from authoritative sources and return only permitted fields.

## 25. Exceptions, approvals, and break-glass workflows

Some legitimate work requires moving documents externally, such as authorized audits, incident investigations, or data subject requests under applicable procedures. Never solve this with a shared bypass account.

| Exception Attribute | Role |
| --- | --- |
| `exception_id` | Identifies the decision |
| `requester_ref` | Who requested |
| `asset_scope` | Exact files/records/fields |
| `action` / `channel` | Print/download/export/email, etc. |
| `recipient_ref` | Who may receive |
| `purpose_ref` / `justification_code` | Why needed |
| `approved_by` | Authorized approver |
| `effective_at` / `expires_at` | Validity window |
| `volume_limit` | Prevents tenant-wide export |
| `device_conditions` | Managed endpoint, appropriate channel |
| `re_share_constraints` | Onward transfer limits |
| `audit_ref` | Evidence of the action |
| `post_use_review` | Post-hoc review |
| `copy_cleanup_ref` | Tracking sent copies |

### Principles

- **JIT grants** carry exact scope and expiry.
- Requesters must not self-approve when policy requires separation of duties.
- Emergency operations must not become permanent raw-sharing entitlements.
- Provide valid, sufficiently fast channels so users are not forced onto unmanaged channels.
- Never use a shared unaudited "DLP bypass account."
- Audits must distinguish approved, executed, delivered, revoked, and copies pending.

## 26. Reducing false positives without sacrificing protection

DLP may mistake a synthetic fixture for sensitive data, block an approved statistical table, or misinterpret images/documents.

### Tuning workflow

1. Identify signal, channel, asset classification, recipient, and purpose.
2. Evaluate test samples in a **controlled environment**; do not send raw files to shared tickets.
3. Check whether the user is performing legitimate work or anomalous activity.
4. Refine rules by specific source/role/action/destination and timeframe.
5. Use warnings/justifications where risk permits; never weaken hard-denies.
6. Require owner approval, expiry, and audit for exceptions.
7. Monitor false-negative risk and test other formats.
8. Watch for policy drift as content, schemas, or apps change.

### Measure legitimate task completion too

A system that blocks frequently is not automatically protecting well. If users must take phone photos or use personal email to complete essential tasks, the architecture needs a **formal workflow with minimal data and clear permissions**.

## 27. Audit: decisions and outcomes must match scope

```yaml
dlp_copy_control_audit:
  event_id: DLP-EVENT-EXAMPLE-014
  occurred_at: "2026-11-30T10:15:00+07:00"

  subject:
    actor_ref: SUPPORT-AGENT-EXAMPLE-02
    session_ref: TEST-SESSION-REFERENCE
    device_posture: managed

  source:
    asset_ref: CASE-EXAMPLE-104
    tenant_ref: TENANT-EXAMPLE-A
    source_version: 13
    classification_ref: RESTRICTED-CASE

  request:
    action: bulk_export
    channel: application_export
    recipient_ref: UNAPPROVED-RECIPIENT
    purpose_ref: not_approved
    field_set_ref: RAW-CASE-FULL-RECORD

  enforcement:
    policy_ref: DLP-RESTRICTED-CASE-EXAMPLE-V1
    policy_version: 1
    pep_ref: EXPORT-GATEWAY
    decision: BLOCK
    outcome: TRANSFER_BLOCKED_AT_GATEWAY
    reason_code: RECIPIENT_AND_SCOPE_NOT_APPROVED

  follow_up:
    downstream_copy_status: NOT_ASSESSED
    review_ref: null
    audit_retention_ref: DLP-AUDIT-RETENTION

  privacy:
    raw_payload_logged: false
    credential_logged: false
```

`TRANSFER_BLOCKED_AT_GATEWAY` does not prove a user never took a screenshot, copied other content, or downloaded a file earlier. It is solely **the outcome of one action at one PEP**.

### Distinguishing outcomes

| Outcome | Meaning |
| --- | --- |
| `REQUEST_REJECTED` | Server rejected before generating output |
| `COPY_ACTION_BLOCKED` | Agent blocked a copy action within observed scope |
| `UPLOAD_BLOCKED` | An upload was blocked before delivery |
| `FILE_CREATED_NOT_DELIVERED` | Temp file created, cleanup needed |
| `TRANSFER_SENT` | Data transmitted onto channel, receipt unconfirmed |
| `DELIVERED` | Delivery confirmed per protocol |
| `ONLINE_ACCESS_REVOKED` | Online access cut off within system scope |
| `RECIPIENT_DELETE_PENDING` | Recipient has not confirmed copy handling |
| `CLOSED_WITH_SCOPE` | Provable portion completed, limits documented |

Do not copy blocked raw data into audits merely for lookup convenience.

## 28. Retention, revocation, and post-transfer copies

A single export/copy can produce:

- Local files, USBs, and cloud syncs.
- Clipboard history or browser caches.
- Email drafts/attachments/mail archives.
- Export files in object storage, CDNs, and proxies.
- Message brokers/retries/DLQs.
- BI warehouses, search indexes, RAG chunks.
- Log collectors/APMs/traces.
- Test/staging snapshots, archives/backups.
- Processor/subprocessor copies.

### Four lifecycle questions

1. For which purpose/obligation is the original still required?
2. Do copies have separate approved purposes and retention?
3. Does revoking online access affect already-downloaded files and offline copies?
4. When the source is deleted/corrected, which derived copies and recipients must be notified or updated?

A `DELETE` at the source does not delete sent emails. An expired link does not delete files on a recipient's machine. A processor ACK to a deletion command does not prove every backup is purged.

### Backup restore

When restoring from old snapshots, re-apply **current ACLs, classifications, revocations, deletion/retention decisions, and export/recipient policies** before letting services serve traffic or run egress jobs. Otherwise, previously revoked grants can reappear.

## 29. Incident response when unauthorized copies exist

For example, an employee accidentally uploads a Restricted CSV to a personal cloud. Response should reduce spread and record honest evidence:

1. **Verify** file, label, source, timestamp, actor, channel, recipient, and scope.
2. **Halt continuation:** cancel jobs, revoke grants, restrict endpoints/credentials if needed and authorized.
3. **Preserve minimal evidence:** avoid putting raw CSVs into broad-access tickets or SIEM logs.
4. **Assess delivery:** was it sent, received, downloaded, opened, reshared, or backed up?
5. **Contact recipient** through authorized workflows to request restriction, deletion/return, and confirmation where appropriate.
6. **Check secondary copies:** email archives, CDNs, logs, syncs, test environments, processors, and backups.
7. **Check secrets:** if live tokens were exposed, evaluate revocation/rotation.
8. **Coordinate with security/privacy/legal** to determine notification obligations within applicable scope and rules.
9. **Fix root cause:** bulk export permissions, recipient validation, output schemas, endpoint controls, logging.
10. **Regression test** and report scoped results, noting unverified gaps.

Never access personal accounts without proper legal/organizational authority just to "retrieve the file." Handle incidents within applicable permissions and law.

## 30. End-to-end channel testing

Tests use **synthetic data and test accounts** to verify both permitted and blocked paths.

| Scenario | Expected Result |
| --- | --- |
| Agent assigned to case views status | Only permitted fields |
| Agent with read-only calls bulk export | `DENY` at API and worker |
| UI hides Copy yet direct API returns raw | Test fails; fix server |
| Browser screenshot of restricted view | Never claim absolute prevention |
| External camera photographs screen | Document physical limit, minimize displayed data |
| Managed endpoint copies to unapproved app | Agent blocks if supported and required by policy |
| Unmanaged device downloads raw file | Download policy blocks/reviews |
| VDI clipboard redirects to local | Session policy restricts per actual support |
| USB transfers raw restricted file | Endpoint DLP blocks/reviews |
| Print-to-PDF creates raw copy | Print/export action controlled |
| XLSX has hidden PII sheet | File inspection blocks release |
| PDF masked with rectangle yet retains text layer | Redaction validation fails |
| Email targets wrong recipient outside case | Recipient check blocks or reviews |
| Cloud sync pushes file to personal account | Endpoint/SaaS policy detects, blocks per capability |
| Synthetic file matches ID pattern | False-positive review, not allow-all |
| OCR scan contains PII missed by regex | Supplemented by classification/content risk checks |
| Webhook payload contains extra out-of-contract field | Schema validation blocks |
| API recipient URL points to unapproved host | Destination registry and egress block |
| GraphQL nested field accesses raw | Field-level authz blocks |
| AI agent sends raw OCR to unapproved provider | Not transferred |
| RAG retrieves cross-tenant chunk | Blocked before prompt |
| Logs store full DLP-blocked content | Logging contract test fails |
| Guest inherits parent folder permissions | Permission review/deny out of scope |
| Signed URL still downloads post-revocation | Test catches residual access |
| Source changes classification after approval | Policy/PEP rechecks at egress |
| Export job approved at creation, expired at send | Halt transfer and review |
| Processor has not confirmed deletion | `RECIPIENT_DELETE_PENDING` |
| Backup restore reactivates old grant | Reconciliation before serving |
| Authorized user sends contract-compliant status | `ALLOW_MINIMIZED`, not forced onto shadow channels |
| Missing asset/classification metadata | Fail-safe or review |

### Four testing layers

1. **Application:** actor, resource, tenant, purpose, field/action.
2. **Endpoint/browser/VDI:** clipboard, print, files, screenshots within technical limits.
3. **Network/SaaS/API:** destinations, payloads, email, cloud, providers, webhooks.
4. **Lifecycle:** caches, exports, grant revocations, recipient copies, backup restores.

**Testing only the Copy button in the UI does not prove data loss prevention works.**

## 31. Synthetic canaries and testing without real data

```json
{
  "caseRef": "CASE-TEST-104",
  "contact": "synthetic-user@example.test",
  "documentText": "SYNTHETIC_DOCUMENT_CANARY_8F2",
  "token": "FAKE_TOKEN_CANARY_8F2",
  "classification": "RESTRICTED_TEST"
}
```

Execution steps:

1. Stand up controlled test users/tenants and destinations.
2. Enable app, export, webhook, and endpoint/SaaS integration paths in the test environment.
3. Exercise allow, deny, retry, timeout, and schema drift scenarios.
4. Inspect payloads at test recipients, log sinks, DLP alerts, queues, and file artifacts.
5. Search for canaries in sinks **prohibited** from holding that content.
6. Verify "blocked" logs do not dump rejected payloads.
7. Test source revocation, label changes, and in-flight jobs.
8. Never put real credentials or production documents into fixtures.

### Illustrative assertions

```text
GIVEN actor has read_masked but not bulk_export
WHEN calling export API
THEN server/worker rejects
 AND creates no raw download file

GIVEN approved status webhook allows only caseRef/status
WHEN source schema adds identityDocument
THEN final payload omits identityDocument
 AND retries/logs carry no raw document

GIVEN source label is upgraded after export is queued
WHEN worker prepares to send
THEN policy is re-evaluated
 AND data is not sent under out-of-scope old approval

GIVEN backup contains revoked grants
WHEN system is restored
THEN current access/deletion policies are reconciled
 BEFORE application serves any download/export
```

Not seeing canaries on tested paths **does not guarantee all paths, platforms, or inputs are safe**. Continue threat modeling and coverage evaluation.

## 32. Effectiveness metrics

| Metric | Meaning |
| --- | --- |
| `dlp_policy_coverage` | Assets/channels with policies and owners |
| `egress_pep_coverage` | Outbound paths with real enforcement |
| `unauthorized_destination_attempts` | Wrong/unapproved destinations |
| `bulk_export_policy_denials` | Out-of-scope exports denied |
| `copy_action_blocks_by_channel` | Agent-blocked actions with evidence |
| `unknown_classification_assets` | Data lacking sufficient metadata |
| `false_positive_review_rate` | Alerts confirmed erroneous |
| `false_negative_findings` | Leaks missed by detector coverage |
| `unmanaged_endpoint_downloads` | Activity on non-compliant devices |
| `stale_policy_egress_events` | Permissions changed yet workers used stale cache |
| `revoked_link_access_attempts` | Access attempts post-revocation |
| `copy_reconciliation_pending` | Recipient copies awaiting confirmation |
| `raw_payload_in_dlp_audit` | Sensitive data copied into logs |
| `unapproved_ai_egress` | Unapproved models/providers receiving data |
| `export_staging_cleanup_lag` | Temp files persisting too long |
| `restore_reintroduced_grants` | Backups restoring old access |
| `legitimate_share_completion_rate` | Users completing tasks via approved paths |

A dashboard showing "100% clipboard block" **does not prove copying is impossible**. Inspect missing channels, raw data reduction, incident impact, and legitimate task completion rates.

## 33. Phased rollout roadmap

### Phase A: inventory and purpose

1. List data categories, labels, owners, purposes, tenants.
2. Map data flows across UI, API, export, email, USB, SaaS, AI, and logs.
3. Identify tasks where fields can be dropped or aggregated.
4. Identify approved recipients/processors and existing copies.
5. Prioritize high-risk use cases.

### Phase B: policy and enforcement

6. Separate view/copy/download/export/share/print permissions.
7. Place PEPs in APIs, download gateways, export workers, integration connectors.
8. Implement output contract allowlists and query projections.
9. Apply endpoint DLP/VDI/managed browser policies within supported scope.
10. Review email/cloud/AI recipients, network egress, and SaaS integrations.
11. Design approval/JIT, expirations, and audit metadata.

### Phase C: testing and operations

12. Test with synthetic canaries, false positives, direct paths, and bypasses.
13. Roll out in phases; use observe/audit-only where approved.
14. Review business feedback to avoid breaking valid flows.
15. Retire legacy raw exports and excess service account permissions.
16. Reconcile existing files/exports/logs/tests/backups/processor copies.
17. Review when labels, contracts, SDK versions, OS agents, or AI providers change.

**Never flip to blocking everything without understanding business workflows**; likewise, never leave raw data flowing out high-risk paths while "waiting for UX perfection." Rollout decisions require clear priorities and accountable owners.

## 34. Common mistakes

1. **Disabling Ctrl+C completes DLP**, ignoring APIs, screenshots, PDFs.
2. **Hiding the Export button** while direct endpoints remain open.
3. **Read permission grants share permission**, failing to separate actions.
4. **Checking only roles**, ignoring tenant and case relationships.
5. **Checking only classification**, ignoring purpose and recipient.
6. **Allowing whenever regex finds no match**, ignoring source labels.
7. **Shutting down DLP organization-wide over one false positive**.
8. **Blocking all copying**, breaking accessibility/valid tasks.
9. **Providing no valid sharing path**, encouraging shadow IT.
10. **Assuming encrypted USB is enough**, skipping authorization.
11. **Ignoring print-to-PDF**, letting data exit via another path.
12. **Treating watermarks as absolute camera protection**.
13. **Assuming VDI cannot be photographed**.
14. **Protecting the frontend while the backend serializes raw entities**.
15. **Running bulk exports via overly broad service accounts**.
16. **Webhooks sending whole entities** instead of status fields.
17. **Client-controlled recipient URLs** lacking registry/SSRF protection.
18. **Schemas leaking newly added fields to partners**, lacking contract tests.
19. **Retries/DLQs holding raw payloads** past policy retention.
20. **DLP audits attaching full blocked raw files**.
21. **Managing corporate endpoints while forgetting BYOD**.
22. **Forgetting cloud clipboard/folder sync**.
23. **Matching email domains yet sending to the wrong recipient**.
24. **Share links lacking recipient binding or expiration**.
25. **Treating online revocation as deleting offline copies**.
26. **Treating stable hashes as anonymous**.
27. **Masking after retrieval/model calls**, after data already reached the provider.
28. **Copying production data to test laptops** without assessment.
29. **Deleting sources while logs/BI/vendors/backups retain raw copies**.
30. **Restores reactivating old links/grants**.
31. **Failing to test offline agents** or specific OS versions.
32. **Skipping nested/hidden file content**.
33. **Lacking source/recipient lineage** for incident handling.
34. **Break-glass accounts lacking expiry or post-hoc review**.
35. **Confusing `SENT`, `DELIVERED`, `REVOKED`, `DELETED`**.
36. **Ignoring onward transfers** by subprocessors.
37. **Using TLS as a substitute for egress authorization**.
38. **Measuring only block counts**, ignoring coverage and task completion.
39. **Promising to stop all cameras and manual transcription**, exceeding technical reality.
40. **Failing to review policies when labels, schemas, or providers change**.

## 35. Capstone lab: protecting a support platform

A platform contains the following assets:

- **A:** customer profiles containing email, phone, account ID.
- **B:** support tickets containing tenant, status, agent, content.
- **C:** identity documents used solely for special verification.
- **D:** OCR text from C, potentially containing identifying data.
- **E:** verification status used in subsequent workflows.
- **F:** BI report counting weekly tickets.
- **G:** RAG index containing chunks from B/D.
- **H:** logs, APM, test snapshots, backups.
- **I:** CSV/PDF exports and shared folders.
- **J:** OCR, notification, and AI provider processors.

Scenarios:

1. Agent S may only read status of `CASE-X`, yet the UI hides Copy while the API still returns raw data.
2. S uses an unmanaged laptop and downloads CSVs into an auto-sync folder.
3. A user prints a ticket to PDF and emails it to a recipient outside the case.
4. A notification vendor needs only E, yet the webhook sends A/C/D as well.
5. BI needs only `COUNT`, yet ETL copies raw profiles to the warehouse.
6. RAG retrieves chunks from another tenant and puts them into prompts.
7. A former guest retains inherited permissions from a parent folder.
8. DLP blocks synthetic ID-like data; operations wants to turn off the detector.
9. An old signed URL stays accessible through a CDN after revocation.
10. Backups store raw logs predating source deletion.
11. An authorized reviewer genuinely needs a document in an emergency.
12. A user photographs the screen with another phone.

### Lab requirements

1. Create a copy/data-flow inventory for A–J with owners, classifications, purposes, recipients, channels, and retention.
2. Separate `read_masked`, `read_restricted`, `copy_text`, `download`, `bulk_export`, `print`, and `send_to_processor`.
3. Evaluate each scenario using `ALLOW_MINIMIZED`, `DENY`, `REVIEW`, or `APPROVAL_REQUIRED`.
4. Place PEPs across browser/API, export/storage, endpoint/VDI, email/SaaS, and providers.
5. State limitations of JavaScript Copy-blocking and screenshot protection.
6. Design minimal payloads for the notification vendor and BI, explaining why C/D are unnecessary.
7. Write a YAML policy covering actor, device, asset, action, recipient, purpose, exceptions, and audit.
8. Build a test matrix with three positive tests, six negative tests, two revoke/restore tests, and one canary test.
9. Design a false-positive review workflow without opening an `ALLOW_ALL` rule.
10. Write an incident response plan for a CSV uploaded to a personal cloud and reconcile copies.

### Reference solutions

| Scenario | Decision | Controls |
| --- | --- | --- |
| S views `CASE-X` status | `ALLOW_MINIMIZED` | Server-side DTO, tenant, assignment |
| API returns raw despite UI hiding Copy | **Design flaw** | Block at backend, not only JavaScript |
| BYOD laptop downloads restricted file | `DENY/REVIEW` | Device posture and raw download policy |
| Personal cloud sync | `DENY` when unapproved | Endpoint/SaaS egress |
| Print-to-PDF then email | `DENY/APPROVAL_REQUIRED` | Print/export/mail controls |
| Notification vendor | `ALLOW_MINIMIZED` | Status + `requestRef` via contract |
| BI COUNT | `ALLOW_AGGREGATE` | Query near source and disclosure review |
| Cross-tenant RAG | `DENY` | Filter before prompt |
| Parent folder guest | `REVIEW/REVOKE` | Folder inheritance and expiry |
| Synthetic false positive | `REVIEW` | Scoped tuning exception |
| CDN link active post-revoke | **Enforcement flaw** | Gateway/cache invalidation |
| Raw backups/logs | `REVIEW/PENDING` | Retention, access, and restore reconciliation |
| Emergency reviewer | `BREAK_GLASS` if policy permits | JIT, scope, owner approval, post-hoc review |
| External camera | **Never promise absolute block** | Minimize displayed data, usage policy |

**Three positive tests:** agent reads status without C/D; vendor receives status-only event; BI receives only approved aggregates.

**Six negative tests:** direct API returns raw; tenant Y accesses `CASE-X`; export worker lacks matching action; email targets wrong recipient; guest inherits excess access; RAG sends out-of-ACL chunk; APM dumps raw; unmanaged device downloads raw out of policy.

**Revoke test:** expired grants must deny unauthorized downloads despite CDNs. **Restore test:** old snapshots must not resurrect revoked grants/replay exports. **Canary test:** synthetic documents never appear in out-of-contract sinks and DLP alerts do not create new raw copies.

### Self-check questions

1. Does disabling Ctrl+C guarantee users cannot record data?
2. Does ticket read access automatically grant emailing it externally?
3. Does TLS prove a recipient is permitted to receive all fields?
4. Do endpoint agents absolutely prevent another camera from photographing the screen?
5. Does DLP finding no pattern prove data is non-sensitive?
6. Can masked IDs be shared publicly as anonymous?
7. Does revoking a link delete offline downloaded copies?
8. Does a delivered ACK prove the processor deleted backups?
9. Do synthetic canaries test leak paths without using real personal records?
10. Does a valid exception require scope, expiry, and auditing?

**Answers:** Questions 1–8 are **no**; questions 9 and 10 are **yes**. Permissions, content, destinations, channels, and copy lifecycles must be governed together.

## Key Takeaways

**Preventing outbound copying means controlling data crossing approved access and usage boundaries**, not simply disabling the clipboard. Begin with **data inventory, classification, purpose, tenant, subject, resource, action, and recipient**; strip unneeded fields before returning responses or creating files. Enforce across **APIs, exports, storage, endpoints, email/SaaS, networks, and AI/processor egress**; combine DLP content inspection, device posture, JIT approvals, auditing, and retention. **Absolute prevention of screenshots or external cameras is not a realistic software promise**; reducing visible content, restricting permissions, and responding properly to incidents matter far more. Once data copies are transferred, govern **downloads, caches, logs, processors, backups, revocations, corrections, and deletions** and report outcomes strictly within verified scope. The ultimate goal is **the right person using the right amount of data for the right purpose, on the right channel and duration — while preventing, detecting, and mitigating unauthorized copying**.
