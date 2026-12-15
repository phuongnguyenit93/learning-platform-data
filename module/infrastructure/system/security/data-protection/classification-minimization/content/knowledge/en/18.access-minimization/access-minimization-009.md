# Download Restriction

## 1. What Is Download Restriction in Access Minimization?

**Download restriction (download minimization)** is the design of policies and technical controls to **allow downloading only the right data, by the right person or service, for the right purpose, within the right scope, and for the right duration**. The goal is not merely saving bandwidth; it is reducing the chance of sensitive data becoming **copies outside the source system's direct control**. Depending on the case, the right decision may be: disallow downloads; permit controlled viewing only; provide reduced-data copies; permit downloading one specific object briefly; or permit bulk exports through a separate approval workflow.

For example, an assigned customer support agent may need to **view an evidence photo inside a ticket** to resolve a complaint. That **does not create a need** to download all photos across every ticket in the tenant, export customer histories to CSV, or forward files to personal email. Nor should "hiding the Download button" in the UI be treated as adequate security: if the API or object storage path still serves the file, data can still be downloaded.

The lesson **"Download Restriction"** belongs to the **Access Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module aims to design data classification and minimization policies from inventory and sensitivity labeling to defining usage purposes and sharing scopes; practicing masking, collection restrictions, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle. Download restriction is a **least-privilege / need-to-know** measure as well as a tool to curb the spread of classified data.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **view, preview, print, download, export, sync, and share** permissions along with each measure's limitations.
2. Build download matrices across **label, category, purpose, principal, tenant, record scope, and recipient**.
3. Design secure download mechanisms via **application proxies** or **short-lived signed URLs**, understanding each approach's strengths and limits.
4. Control bulk exports, field/row filtering, quotas, rate limits, device requirements, and generated copies.
5. Link download permissions with classification, masking/redaction, lifecycle, logs/audits, and deletion/revocation workflows.
6. Test scenarios for IDOR, forwarded links, permission revocation, cache flaws, Range requests, version updates, test data, and restores.
7. Measure enforcement and operational evidence without **writing extra sensitive content into logs**.

## 2. "Viewable" and "Downloadable" Are Not the Same

Within a system, documents can reach users through multiple delivery modes. **Granting view access** must be separated from **granting rights to save copies or redistribute**, even though technically a browser fetches bytes to render them.

| Action | Business meaning | Risks to evaluate |
| --- | --- | --- |
| **View** | Read an authorized record or content inside the application | Content may be copied manually or via developer tools |
| **Preview** | View a shortened version, thumbnail, or rendered image/video | Previews are still data; can be downloaded/captured or cached |
| **Download file** | Receive a data/file copy to store outside the application | Hard to revoke once bytes reach a receiving device or environment |
| **Print** | Produce paper/PDF copies or alternate output paths | Can bypass digital controls and leave physical copies |
| **Copy/share** | Copy content, generate links, or forward to others | Expands recipients and processing purposes |
| **Export** | Extract many rows, fields, files, or datasets | Large-scale exposure risk even if individual records are viewable |
| **Sync/offline cache** | Retain copies for offline use | Persists on devices; immediate revocation is hard to enforce |
| **API retrieval** | Another service receives content as a response | Acts as automated downloading creating downstream copies |

**There is no "view-only with zero possibility of capturing bytes"** mechanism for plaintext data rendered to a not-fully-trusted user. Removing download buttons, disabling right-click, adding watermarks, or blocking shortcuts adds friction or traceability, **yet never guarantees preventing screenshots, screen photos, or extracting delivered client payloads**.

Therefore, primary protection lies in **authorizing the right recipients, minimizing displayed content, and bounding operations, channels, and durations**, while governing generated copies. For ultra-sensitive data, managed workspaces, remote viewing sessions, and device controls can help, yet residual risk must still be acknowledged.

### 2.1. Download Minimization Differs from Bandwidth Throttling

A user might download a 20 KB file containing a private key, whereas a 200 MB file might contain public documentation. A 10 MB/request cap **is not** sufficient control to protect secrets. Quotas, file-count caps, or size limits are supporting tools; minimization centers on **data type, action, sensitivity, record scope, and purpose**.

## 3. Why Does Downloading Increase Risk?

While data remains inside managed storage, the organization can enforce IAM, access checks, retention, and deletion. Once downloaded, files can sit in Downloads folders, caches, sync clients, viewers, emails, browsers, personal devices, or partner environments.

| Consequence | Scenario |
| --- | --- |
| **Copies lose direct revocability** | App access is revoked, yet the employee already downloaded the CSV |
| **Recipient expansion** | Download links can be forwarded before expiry |
| **Incident amplification** | An account permitted single-record reads runs thousands of requests to harvest a dataset |
| **Metadata leakage** | Filenames, paths, EXIF, tracked changes, or PDF text layers contain PII |
| **Out-of-purpose reuse** | Files move from support workflows into marketing or unapproved AI tools |
| **Revocation/deletion lag** | CDNs, signed URLs, temporary exports, and device caches persist |
| **Integrity impact** | Outdated downloads get edited and circulated as official documents |
| **Retention burden** | New storage locations lack owners, TTLs, or deletion mechanisms |

Risk assessment must cover **Confidentiality, Integrity, and Availability**, not solely exposure risk. For instance, blocking all document downloads could disrupt legitimate audits or offline operations. Good policy **provides controlled paths for valid needs** instead of blanket blocks that push users to bypass the system.

## 4. From Data Labels to Download Decisions

Classification labels are key inputs yet **insufficient to decide alone**. A `CONFIDENTIAL` document may be downloaded by staff performing an approved task; an `INTERNAL` file may be barred from personal devices; published `PUBLIC` data may allow broad downloads while **publishing new versions or editing sources** remains restricted.

Illustrative scale:

| Sample label | Baseline download rule | Additional conditions |
| --- | --- | --- |
| **PUBLIC** | Exact approved release version may be downloaded | Maintain trusted source, versioning, and publishing rights |
| **INTERNAL** | Internal principals with matching need and rights only | Disallow external forwarding or bulk export by default |
| **CONFIDENTIAL** | Download per approved task, asset, purpose, and scope | Bound file/record counts, device/channel conditions, audit when suitable |
| **RESTRICTED** | Prefer view or reduced-data copies; original downloads only via restricted flows | Authoritative review/approval, TTL, device control, and justification |
| **UNKNOWN/REVIEW_REQUIRED** | Never permit broad default downloads or sharing | Keep temporary high protection and require classification workflow |

This is an **organizational policy sample**, not a mandatory legal tiering. Category tags such as **personal_data, health_context, payment_data, secret** may impose dedicated controls. Specifically, never allow downloading or moving **active credentials** over normal channels merely because an asset was mislabeled low.

### 4.1. Separating Download Types

| Permission | Example |
| --- | --- |
| `view_case` | View assigned ticket |
| `preview_attachment` | View preview belonging to ticket and appropriate for viewer |
| `download_attachment` | Download original file of exact ticket |
| `download_redacted_copy` | Download copy stripped of sensitive fields for specific purpose |
| `export_case_list` | Export ticket list filtered to approved columns |
| `bulk_export_raw` | Bulk export raw contents; requires separate decision |
| `share_download_link` | Generate link for specific recipient and duration |

A `view_case` privilege **does not inherently include** `download_attachment` or `bulk_export_raw`. Permissions must also bind to **objects or record sets**: permission to download files in ticket A does not grant downloading similar files in ticket B.

## 5. Which Dimensions Must the Decision Matrix Cover?

Download policy design should answer simultaneously:

| Dimension | Attributes to evaluate | Question |
| --- | --- | --- |
| **Principal** | User/service identity, role, employment state, assurance level | Who is requesting? Are they truly authenticated? |
| **Resource** | Asset ID, version, classification, category, owner, tenant | Which file, and what effective label does it carry? |
| **Purpose** | Task, active case/order, business conditions | Why is a file needed rather than viewing or referencing? |
| **Action** | Preview, original download, redacted download, bulk export, print | Which exact operation is needed? |
| **Record/field scope** | Assigned ticket, permitted rows, approved columns | Is out-of-scope data being collected? |
| **Recipient/destination** | Recipient, device, app, domain, tenant | Where will data go and where will it be kept? |
| **Channel** | Authenticated proxy, signed URL, API, email, transfer job | Does the channel enforce authorization and revocation properly? |
| **Time** | Assignment expiry, approval validity, URL/temp file TTL | Is authorization still valid at exact download time? |
| **Volume** | File count, size, row count, frequency, session total | Is inappropriate bulk exporting occurring? |
| **Obligations** | DLP, watermark, encryption, audit, retention, no-forward | Are mandatory conditions actually enforced? |

Client-submitted labels, purpose IDs, tenant IDs, or recipient IDs **are merely requests**, not evidence. Systems must verify against trusted sources such as IAM, data catalogs, policy registries, business assignment systems, and record ACLs.

### 5.1. ABAC/RBAC and Object-Level Authorization

**RBAC** checks roles, e.g., `support-agent`; **ABAC** combines labels, purposes, access locations, managed devices, and task states. Neither replaces **object-level authorization**. Support staff must be checked against the exact **ticket, tenant, attachment, and assignment relationship**, not merely their role.

Handling a ticket and viewing documents does not put **every organizational attachment** within scope. Even if files reside at paths with predictable IDs, server-side authorization checks remain mandatory; unpredictable IDs reduce guessing yet do not replace authorization.

### 5.2. Processing Conditions and Individual Rights

Restricting downloads is a protective control, **not a substitute for evaluating lawful purposes and processing conditions** under applicable rules. Likewise, valid individual data-export requests or mandatory documentary requests need **properly authorized, secure, and timely fulfillment workflows**; never use internal "no-download" rules to arbitrarily deny legitimate rights.

## 6. End-to-End Download Control Architecture

~~~mermaid
flowchart TD
    U[User or service requests download] --> AUTH[Authenticate identity and context]
    AUTH --> PEP[Download API / PEP]
    CAT[Catalog: approved label, owner, version] --> PDP[Policy decision point]
    IAM[IAM and assignment, tenant system] --> PDP
    RULE[Purpose, recipient, approval, retention policy] --> PDP
    PEP --> PDP
    PDP -->|DENY or REVIEW| HOLD[Return safe status, minimal audit]
    PDP -->|Conditional ALLOW| SCOPE[Filter asset, field, record, select variant]
    SCOPE --> GUARD[Check obligations, DLP, version, malware]
    GUARD --> DELIVERY{Delivery method}
    DELIVERY -->|Proxy| PROXY[Stream with auth checks]
    DELIVERY -->|Signed URL| SIGN[Short-lived URL, specific rights and scope]
    PROXY --> CLIENT[Approved recipient]
    SIGN --> CLIENT
    PEP --> AUDIT[Metadata-only audit without payload]
    SCOPE --> TEMP[Temp export file with TTL and owner]
    TEMP --> LIFE[Cleanup, retention, deletion]
    CLIENT --> EXTERNAL[Recipient copy: obligations and residual risk]
~~~

The diagram depicts a target architecture; signed URLs and proxies need not both appear in every system. **PEP** (policy enforcement point) executes controls; **PDP** (policy decision point) evaluates conditions. In smaller systems, both can live in one application yet still require full verification.

### Step 1 – Authoritatively Identify the File and Source

Look up trusted metadata including **asset ID, object ID, version, data owner, label, category, tenant, deletion/quarantine state, and case/order relationship**. Never pass client-supplied paths directly to open arbitrary files in object storage. Verify the **object is the requested resource and currently within processing scope**.

### Step 2 – Check Authorization at Release Time

Verify user/service, MFA or step-up if policy requires, role, tenant, assignment, purpose, action, and recipient/channel conditions. If labels are unclear, policies unreachable, or approvals expired, **never default to allowing downloads**. Respond with `DENY` or `REVIEW_REQUIRED` using error codes free of sensitive data.

### Step 3 – Choose the Lowest-Information Variant

Before releasing an original file, ask whether a **preview, excerpt, field projection, aggregate report, or redacted document** satisfies the need. When originals are required for inspection or audits, policy must specify purpose, recipient bounds, and commensurate safeguards.

### Step 4 – Deliver via Approved Channels

Files can stream through the application to verify authorization at download time, or use short-lived signed links to offload app traffic. Both approaches **differ in revocability**, session handling, and logging. Never use long-lived public URLs for data needing per-person access control.

### Step 5 – Audit, TTLs, and Temp Cleanup

Log requester, asset/version, action, policy, decision, delivery outcome, and byte sizes appropriately. An "URL issued" event **does not prove the recipient successfully downloaded it**; distinguish link issuance, transfer start, completion/cancellation/timeout where observable and required.

## 7. Levels of Download Restriction

| Mode | Suitable cases | Practical limitations |
| --- | --- | --- |
| **No download, controlled view** | Users only need to read a small portion briefly | Cannot completely block capture/copying |
| **Data-reduced preview** | Need to verify shape or outcome, not original | Must verify preview contains no excess hidden data |
| **Redacted export** | Internal/partner sharing needing sensitive info removed | Inspect text layers, metadata, comments, images, embedded files |
| **Per-record download** | Staff handling files for assigned cases | Must stop thousands of repeats harvesting a dataset |
| **Time/condition-bound download** | Files needed for work sessions or brief tasks | Granted access can persist until TTL ends |
| **Proxied download** | Need session and permission checks on every request/chunk | Adds infrastructure cost; cannot recall sent bytes |
| **Approved bulk export** | Audits, reporting, or valid data rights | Requires column/row caps, TTLs, temp file governance |
| **Managed device/offline package** | Legitimate offline work needs | Depends on device management, expiry, encryption, permission sync |

**Do not treat disabling a Download button as sufficient DLP for rendered plaintext.** UX controls are supporting layers; server-side enforcement and content minimization are core.

## 8. Presigned URLs: Convenient Yet Bounded

A **presigned URL** carries signed proof authorizing a specific object operation for a set window. Useful for offloading large downloads from object storage without routing bytes through app servers, yet download-capable URLs typically behave like **bearer capabilities**: anyone holding the URL can use it within the window and conditions checked by storage.

### 8.1. Safe URL Issuance Pattern

1. User authenticates and sends an **asset ID** to the app, never an arbitrary storage key to sign.
2. Backend checks **tenant, object ownership, download permission, purpose, label, state, and version** from trusted sources.
3. Backend signs **only the specific object/version and HTTP method**, for a business-appropriate short duration; avoid unnecessary write or list permissions.
4. System enforces bucket/object policies and bounds scope; ensures objects are never publicly accessible otherwise.
5. Return URL over protected channels; **never log full signed URLs** in logs, analytics, referers, or tickets.
6. Audit link issuance with reference codes, policies, and timestamps, excluding query-string secrets.
7. If instant revocation or per-request **recipient binding** is needed, consider a download proxy or identity/token binding genuinely supported by infrastructure.

**Short TTLs do not mean instant revocation.** Recipients can forward links while valid; requests may also start before user permissions are revoked. Some systems allow object invalidation, key changes, policy locks, or credential revocation, yet side effects, caching, and propagation lag must be tested. Never claim every presigned URL supports instant "revocation."

### 8.2. When Proxied Channels Are Needed

If `RESTRICTED` requires confirming the user remains assigned on every download, the application can **stream files through a service** checking permissions upfront; for huge files or chunked downloads, consider re-checking permissions at session start, resume, or per Range request depending on design. Proxies also cannot recall bytes already delivered to clients, yet block **new accesses** immediately after permissions change.

### 8.3. Do Not Turn URLs into Identities

A URL like `/files/customer-123/passport.pdf` exposes sensitive metadata in logs and invites guessing. Use opaque object keys and server-side permission checks. **Obfuscation is not authorization**: even random UUIDs still require policies verifying the requester.

## 9. Bulk Export Is a Separate Permission

Severe risks arise not just from one file, but from **repeating thousands of individually valid object requests** to assemble a dataset. Therefore, permission to download one record **must not automatically grant bulk export**, and budgets must track aggregate behavior rather than single HTTP requests.

### 9.1. Restriction Layers

| Measure | Applies to | Notes |
| --- | --- | --- |
| **Separate export entitlement** | Roles and scope allowed to bulk-export | Never derive from ordinary `view` rights |
| **Field allowlist** | Only columns serving reports or data requests | Avoid `SELECT *`, including newly added fields |
| **Record filter** | Permitted tenants, cases, periods, groups only | Filter at source before creating files |
| **Row/byte/file count budget** | Cap rows and sizes per use case | Does not replace label/category checks |
| **Rate/velocity limit** | Downloads per user, service, tenant, or time | Stops splitting exports into many small requests |
| **Step-up/MFA or approval** | High-impact exports, bulk RESTRICTED | Match authority and real legal requirements |
| **TTL-bound async jobs** | Large exports needing computation | Temp files hold owners, labels, permissions, cleanup |
| **Recipient-bound delivery** | Deliver files to approved recipients | Prevent public/forwarded links at infrastructure level |
| **Audits and alerts** | Detect anomalous exporting | Log minimal metadata only, never whole CSVs |

Quotas are **behavior detection/bounding tools**, not authorization substitutes. If an actor lacks read permission for a record, even 1 request must be denied. If an actor may view 100 records, a low quota alone does not prove bulk export purpose is valid.

### 9.2. Preventing "Splitting to Bypass Caps"

Users can download 100 files of 10 records each instead of one 1,000-record file. Policies should watch **time windows, total distinct records, data types, recipients, devices, and access patterns**. Avoid arbitrary hard thresholds that block legitimate work; base thresholds on behavior, impact, workflows, and real monitoring capability.

### 9.3. Export Files Must Have Their Own Lifecycle

CSVs/ZIPs generated from databases can linger in object storage after jobs finish, get emailed, or sit in CDN caches. Attach **asset ID, label, owner, purpose, data version, recipient, creation time, TTL, and deletion workflows** to export files; clean up across success, failure, timeout, and cancellation paths.

## 10. Downloads at Field and Record Granularity

An API serving single files can still leak **data beyond need** if files are generated from full entities. Before serializing or exporting, filter **field scope** and **record scope** on the server.

### 10.1. Example: Support Staff Exporting Reports

An assigned agent wants a ticket-resolution performance report. Needed output may include only **ticket reference, category, open/close dates, status, and handling duration**. Never automatically export message bodies, ID photos, phone numbers, or secrets pasted into tickets.

| Field | Needed for performance report? | Decision |
| --- | --- | --- |
| Ticket reference | Yes | Keep appropriate reference code |
| Category/status | Yes | Keep if it does not over-expose private info |
| Open/close timestamps | Yes | Keep precision needed for metrics |
| Customer name, phone | No | Exclude from export |
| Original messages | No | Exclude from CSV |
| Image attachments | No | Exclude from ZIP |
| Accidentally pasted credentials | Never for this report | Block and handle via secret-incident workflow |

**Filter on the backend**, not just by hiding UI columns. Inspect nested objects, attachments, hidden sheets, metadata, and newly added schema fields.

### 10.2. When Originals Are Required

Legitimate cases require downloading complete documents—for instance, responsible staff needing dispute evidence or competent authorities requesting records under valid procedures. Require **specific purpose, authority, exact asset/version, channel, and retention**, never arbitrarily substituting stripped copies that fail legal obligations.

## 11. Unstructured Documents and Files: Do Not Just Rename Files

PDFs, DOCX, XLSX, images, video, audio, and archives can hold **embedded metadata, comments, revisions, text layers, EXIF, GPS, speaker info, attachments, and hidden content**. When producing lower-sensitivity downloads, inspect the actual content of the **released copy**.

| File type | What to check before allowing reduced-data download |
| --- | --- |
| **PDF** | Text layer, Author/XMP metadata, annotations, attachments, hidden pages, redaction regions |
| **DOCX/PPTX** | Comments, tracked changes, authors, embedded parts, old revision content |
| **XLSX** | Hidden worksheets, named ranges, formulas, external links, custom properties |
| **Images** | EXIF/GPS, embedded thumbnails, author metadata, resolution |
| **Audio/video** | Secondary tracks, subtitles, transcripts, time/location metadata |
| **ZIP/archives** | Inner files, paths, decompressed size, unsupported or secret-bearing files |

**UI masking is not file redaction.** Drawing a black box over an ID number in a PDF can leave the underlying text layer readable. Stripping metadata from **released copies** does not imply deleting evidentiary metadata on **originals**; both copies need distinct labels, permissions, retention, and justifications.

### 11.1. Treat Uploaded Files as Untrusted Input

Uploads and partner files can contain malicious content; preview/transcoding systems must cap CPU, time, size, compression depth, and privileges. Never execute macros/scripts or fetch external resources just to render previews. While files remain unscanned or quarantined, policy can **block regular downloads** until cleared.

### 11.2. Signed / Evidentiary Files

Redaction or format conversion can break digital signatures and evidentiary integrity. When releasing reduced copies, store and verify **originals** under proper rights and produce **derived copies** with separate decisions; never alter originals directly and claim evidentiary integrity remains intact.

## 12. Encryption, DLP, Watermarking, and Receiving Devices

Download minimization works best with coordinated control layers:

| Layer | Benefit | What not to expect |
| --- | --- | --- |
| **Encryption in transit/at rest** | Protects transport and storage | Does not stop authorized recipients from saving decrypted copies |
| **DLP** | Detects/blocks content, file types, or channels violating policy | Never 100% accurate; monitor false positives/negatives |
| **Watermarking** | Increases traceability, warning, and deterrence where suited | Does not stop screenshots, cropping, or conversion |
| **Device posture/MDM** | Restricts documents to managed devices, helps control local copies | Does not cover all copying or camera photos |
| **Step-up authentication** | Raises identity assurance before sensitive actions | Does not automatically verify purpose or record permissions |
| **Download proxy** | Enforces auth/authz on download requests | Cannot retrieve bytes already delivered to clients |
| **Short-lived URLs** | Bounds access duration | Does not guarantee only the original recipient uses the URL |
| **Rate limits/quotas** | Curbs large-scale harvesting | Does not replace per-resource permission checks |
| **Audits/alerts** | Detects, investigates, and proves activity | Does not replace limiting data before transmission |

### 12.1. BYOD and Offline Work

When staff use personal devices or work offline, risk depends on device management, encryption, remote wipe capability, work duration, copy rights, and sync. Options include **controlled remote sessions, reduced-data files, expiring data packages, or managed devices**. Never claim ability to wipe all local copies once devices leave organizational control.

### 12.2. Partners and Recipients

A partner may need files for business tasks without spreading them across all internal systems. Policies should specify **data groups, fields, recipients, channels, storage regions, subprocessors, download rights, retention, and deletion/return terms** per reviewed conditions. Internal audits do not prove partners deleted copies; require confirmation or evidence matching inspection capabilities and agreements.

## 13. Download API: Control Pseudocode

Designs should use **asset IDs rather than client-asserted storage paths**, check server-side permissions, and emit minimal derived variants. The example uses Python-like pseudocode:

~~~python
def evaluate_download(actor, asset_id, action, purpose, services):
    actor_ctx = services.identity.require_authenticated_actor(actor)
    asset = services.catalog.get_current_asset(asset_id)

    if asset is None or asset.deleted or asset.quarantined:
        return "DENY", None, "resource_unavailable"
    if not asset.classification_is_verified():
        return "REVIEW_REQUIRED", None, "classification_pending"
    if not services.policy.is_active_for(asset, purpose):
        return "DENY", None, "purpose_or_policy_denied"
    if not services.permissions.actor_can_access_asset(
        actor_ctx, asset, purpose, action
    ):
        return "DENY", None, "asset_permission_denied"
    if not services.permissions.tenant_and_record_scope_valid(
        actor_ctx, asset
    ):
        return "DENY", None, "scope_denied"
    if not services.policy.download_channel_allowed(
        actor_ctx, asset, action
    ):
        return "DENY", None, "channel_or_device_denied"
    if not services.quota.reserve_for_download(actor_ctx, asset, action):
        return "DENY", None, "download_budget_exceeded"

    variant = services.policy.select_minimal_variant(asset, action, purpose)
    if variant is None:
        return "REVIEW_REQUIRED", None, "no_approved_variant"
    return "ALLOW", variant, "approved"

def download_asset(actor, asset_id, action, purpose, services):
    decision, variant, reason = evaluate_download(
        actor, asset_id, action, purpose, services
    )
    services.audit.record_metadata_only(
        actor, asset_id, action, decision, reason
    )
    if decision != "ALLOW":
        raise PermissionError("Download not permitted")

    # Never accept arbitrary storage_key from client.
    # Revalidate version, permissions, and state right before delivery.
    services.policy.revalidate_before_delivery(actor, variant, purpose)
    response = services.delivery.stream_approved_variant(variant)
    return services.delivery.apply_safe_response_policy(response, variant)
~~~

This snippet **is not a production library**: real implementations must address race conditions between check and stream, quota release on failed requests, status codes, HTTP Ranges, idempotency, timeouts, result auditing, storage authorization, encryption, caching, content types, and session management. If issuing signed links, the signing function must separately bound **TTLs, method/object/version scope, logging, and forwarding restrictions**.

### 13.1. Do Not Trust Client-Supplied Filenames, Labels, or Tenants

Clients send `asset_id`, `purpose`, and proposed actions. The server must retrieve labels, owners, storage keys, real tenants, and record relationships from **trusted sources**. An API accepting `/download?path=...` and opening files solely by path exposes directory traversal or IDOR leaks.

### 13.2. Fail Safely When Policies Are Unavailable

If PDP or catalog services fail, sensitive flows must never default to `ALLOW`. Valid cached policies may be used under approved conditions or routed to `REVIEW_REQUIRED`/queues, accounting for **permission freshness, revocation states, and pending actions**. An expired approval never becomes valid simply because a check service is down.

## 14. Policy-as-Code for Download Restriction

The YAML below is a **synthetic configuration** illustrating how labels and action privileges connect to business scope; it is not a standard for any specific product.

~~~yaml
policy_id: support-attachment-download-v3
status: APPROVED_POLICY
data_asset: support.ticket_attachment
data_owner: support-data-owner
classification:
  default_label: CONFIDENTIAL
  category_tags:
    - personal_data_possible
    - unstructured_content
  source_label_ref: trusted-support-catalog
purposes:
  - resolve_assigned_support_ticket
actions:
  preview:
    allowed_roles:
      - assigned-support-agent
    variant: approved_preview
    record_scope: assigned_tickets_only
  download_redacted:
    allowed_roles:
      - authorized-support-reviewer
    variant: validated_redacted_copy
    record_scope: approved_tickets_only
  download_original:
    allowed_roles:
      - explicitly_authorized-evidence-reviewer
    requires:
      - active_case_assignment
      - current_asset_version
      - valid_approval_when_required
      - managed_delivery_channel
      - metadata_only_audit
    record_scope: approved_case_only
  bulk_export_original:
    default_decision: DENY
    exception_policy_ref: approved-case-export-exception
delivery:
  allowed_channels:
    - authenticated-download-proxy
  public_link: false
  default_cache_policy: private_no_store
  signed_url_if_exception:
    permitted: true
    requires_separate_review: true
    ttl_seconds: 120
    method_scope: GET
  export_file_ttl_ref: controlled-export-lifecycle
guards:
  - enforce_tenant_and_record_authorization
  - enforce_field_and_file_variant_scope
  - deny_deleted_or_quarantined_assets
  - prevent_unapproved_forwarding
  - reject_untrusted_storage_paths
  - limit_request_velocity_and_volume
  - check_label_and_approval_version
  - redact_sensitive_download_logs
retention_rule_ref: approved-support-content-retention
deletion_workflow_ref: support-attachment-deletion
review_triggers:
  - changed_classification
  - new_download_action
  - new_recipient_or_device_group
  - bulk_export_requirement
  - changed_file_contents_or_metadata
  - changed_retention_or_backup_policy
~~~

`approved-...` references are strictly learning examples and **do not prove real approval**. `ttl_seconds: 120` is an **illustrative figure**, not a universally optimal duration; choosing TTLs balances file size, network stability, link-leak exposure, and retry needs. `prevent_unapproved_forwarding` only works if infrastructure enforces identity or channel binding; never assume bearer signed URLs prevent forwarding on their own.

## 15. HTTP, CDNs, and Points Where Control Easily Slips

Even with sound app-layer policies, file-delivery infrastructure can leak data via caches, redirects, logs, or browser content handling.

| Point | Risk | Verification measure |
| --- | --- | --- |
| **Response cache** | Private files stored in shared caches | Choose appropriate cache policy, e.g., `Cache-Control: private, no-store` when needed |
| **CDN/proxy cache** | CDN serves bytes after permissions are revoked | Configure keys/auth/TTLs, purge caches, and test real paths |
| **Content-Disposition** | Malicious files or unsafe filenames | Sanitize filenames; pick appropriate attachment/inline mode |
| **Content-Type/sniffing** | HTML/script files rendered as trusted content | Validate MIME types, set explicit response types and anti-sniffing headers |
| **Redirect** | Redirects to long-lived tokenized URLs or unapproved domains | Check targets, expirations, and avoid logging signed query strings |
| **Range/partial requests** | Exceeding quotas or resuming after permission changes | Authorize every request/chunk per policy; track downloaded bytes |
| **HEAD/metadata endpoints** | Leaks filename, size, owner, or existence | Enforce matching metadata permissions; avoid over-sharing info |
| **Error responses** | Leak storage keys, internal paths, or others' info | Neutral error messages; log reference codes |
| **Download history** | URLs/filenames exposed in browsers or endpoint agents | Keep PII out of filenames/links; bound logs and telemetry |

**`no-store` is not a mechanism to wipe device copies.** It instructs HTTP-compliant caches, yet recipients can still save files after downloading. For high-control systems, test on actual browsers/CDNs/devices rather than relying solely on response headers.

### 15.1. Large Files and Resumable Downloads

For multi-GB downloads, overly short TTLs stop legitimate users from finishing; overly long TTLs heighten link exposure. Options include **proxied download sessions, segmented short-lived URLs, or session-bound tokens**, re-checking permissions on each resume where appropriate. Define **whether mid-stream permission expiry halts transfers immediately**, weighing UX impact and file integrity needs.

## 16. Auditing Downloads for Traceability Without Copying Data

Good logs support investigating who accessed what data under which policy, without creating copies of raw payloads or presigned URLs.

| Audit info | Value |
| --- | --- |
| Request/download event reference | Correlates authorization, file transfer, and incident response |
| Subject/service reference | Who requested per verified identity |
| Asset ID + version | Which exact version was downloaded, without logging contents |
| Action/variant | Preview, redacted copy, or original |
| Purpose and policy version | Reason and applied rules |
| Recipient/channel/device posture when needed | Identifies where data was released |
| Decision + reason code | `ALLOW`, `DENY`, `REVIEW_REQUIRED`, or conditions |
| Issued/started/completed/failed | Separates link issuance from actual byte transfer |
| Bytes sent / count buckets as needed | Tracks scale without logging payloads |
| Timestamp and TTL | Traces permissions and download paths |

**Never write full query strings of signed URLs, tokens, cookies, phone numbers, sensitive filenames, or entire documents** into observability systems. Reference codes and categories can still link to individuals, so audits require **separate permissions, purposes, and retention**.

### 16.1. Interpreting Download Outcomes Accurately

- **Signed URL issued:** Access capability granted within scope/window.
- **HTTP request received:** Download requested; does not prove data reached the recipient.
- **Response delivered:** Server observed transfer completion; still may not prove the user saved or read it.
- **File opened/used:** Usually impossible to verify reliably from server logs alone.

When investigating or tracking exports, never treat link-issuance events as proof of successful download, nor treat missing download logs as proof no copies exist across unmonitored channels.

## 17. Retention and Data Deletion After Download

Restricting downloads only reduces distribution risk; it **does not replace retention or deletion at recipients**. Each copy can follow a distinct lifecycle:

| Location | Questions | Controls |
| --- | --- | --- |
| **Original file** | Why kept, who may download, when purpose ends? | Data owner, labels, permissions, retention, deletion |
| **Preview/redacted copy** | Contains private info; created from which version? | Derived labels, TTL, permissions, lineage-based deletion |
| **Export job/output** | Do temp files linger after success/failure/cancel? | Cleanup, link expiry, owner, lifetime |
| **Cache/CDN** | Are private copies served post-revocation? | Cache policies, invalidation, real-path testing |
| **Device downloads** | Does org still control devices, sync, and local files? | Managed devices, guidance, deletion obligations where feasible |
| **Email/partners** | May recipients store or share onward? | Agreements, scope, duration, disposition confirmation |
| **Logs/DLP/quarantine** | Are copies or excerpts holding PII? | Minimal metadata, tight permissions, lifecycle |
| **Backups/DR** | Do backups hold originals or old exports? | Expiration schedules and post-restore deletion/revocation workflows |
| **Staging/test** | Were production copies placed in lower-security envs? | Synthetic data by default, exceptions with owner and TTL |

### 17.1. Revoking Access Differs from Deleting Delivered Files

If someone downloaded an original file onto a personal device, **revoking access on the server cannot guarantee deleting that file**. When enabling downloads for sensitive groups, evaluate **recipient manageability, usage terms, retention bounds, and residual risk** before releasing files. Depending on environment, deploy endpoint management or partner clauses, yet never promise absolute revocation.

### 17.2. Deleting at Source and Derived Copies

Upon a valid deletion request or expired retention:

1. Identify asset/version, purpose, and any valid retention exceptions.
2. Stop issuing unauthorized new links/downloads; revoke active privileges or objects where technically supported.
3. Process source stores, previews, redacted copies, temporary exports, caches, search/indexes, queues, and recipients per data maps.
4. Verify server-side download-job files are cleaned up, including failed, timed-out, and canceled jobs.
5. Manage in-window backups and re-apply deletions on restore.
6. Document places where deletion cannot be verified, disposition obligations, risks, and evidence; **never claim universal deletion** without basis.

Never delete records under valid retention obligations solely to hit KPIs. **Retention and erasure must follow purpose, rules, and authoritative decisions.**

## 18. Security Scenarios That Must Be Tested

### 18.1. Common Attack/Failure Modes

| Scenario | What can happen | Control |
| --- | --- | --- |
| **IDOR/BOLA** | User swaps `asset_id` to download another tenant's file | Server-side object authorization |
| **Broken function-level authorization** | View-only user calls export endpoint directly | Separate action permissions for download/export |
| **Mass scraping** | Many small requests collect entire record sets | Scope, rate/volume budgets, monitoring, anomaly detection |
| **Presigned URL forwarding** | Link shared with outsiders | TTLs, recipient-bound designs, or proxies when needed |
| **TOCTOU** | Permissions revoked between check and download | Revalidate at delivery, TTLs, version/assignment checks |
| **Stale cache** | CDN keeps serving file after label increases | Cache policies, purges, CDN path testing |
| **Filename/metadata leak** | URLs/logs/HEAD expose people, projects, or cases | Opaque IDs, metadata authz, minimal logs |
| **Nested file/excessive export** | Hidden fields, sheets, image EXIF remain in output | Inspect actual file redaction |
| **Range request abuse** | Splitting requests or resuming past quotas | Session/object permissions and quotas, re-validation |
| **CSV/formula injection** | Exported values starting with formulas executed by spreadsheets | Context-appropriate encoding/escaping of exported data |
| **Sensitive error logging** | Download failures log signed URLs/bodies/tokens | Sanitization, testing error paths and APM |
| **Export job reuse** | Others guess lingering temporary file links | Unpredictable object IDs, owner checks, TTLs, private access |
| **Backup restore** | Deleted files or old labels reappear | Re-apply deletions, ACLs, labels post-restore |

### 18.2. Test Admin and API Paths Too

Do not test only the UI "Download" button. Test **REST/GraphQL APIs, preview endpoints, export jobs, object storage, signed URLs, email file links, batch jobs, admin tools, mobile apps, and SaaS integrations**. One forgotten path can defeat the entire policy.

## 19. End-to-End Negative Test Suite

| Test | Expected outcome |
| --- | --- |
| User A tries downloading attachment of unauthorized ticket B | `DENY`; no file, sensitive metadata, or storage key leaked |
| Same-tenant user lacking assignment | `DENY` when record scope fails |
| View-only user lacking download permission | Endpoint returns `DENY` despite UI tampering |
| User self-sends `label=PUBLIC` or `role=admin` | Server uses trusted labels/identities |
| Export adds `phone` column outside allowlist | Column omitted, errored, or routed for review per policy |
| User splits multiple exports to exceed cap | Budget/monitoring detects or blocks per approved limits |
| User swaps filename/object key in request | Cannot access files outside authorized asset |
| `RESTRICTED` document lacking approval | Neither link nor original issued; routed to review |
| Signed URL forwarded to another person | Reflects bearer risk accurately; if identity binding required, design blocks it |
| Access revoked before URL issuance | No new URL issued |
| Access revoked while old URL remains valid | Test real revocation lag/capability; never assume instant |
| Re-access via Range after permission expires | Policy/TTL enforced per architecture |
| Private file requested through CDN without auth | Not cached or served publicly |
| Response headers carry wrong cache policy | Test catches bug and fixes pre-deployment |
| Link to redacted PDF still has text layer with PII | Blocked from release; inspect derived copy |
| Exported XLSX contains hidden worksheet | Blocked as reduced-data copy until remediated |
| CSV file contains formula-like values | File generated with appropriate protective encoding |
| Export job times out or cancels | Temp files cleaned up; no eternal links left |
| Download error logs contain signed URLs | Test fails; logs fixed to strip excess info |
| Test/staging attempts downloading production snapshot | Controlled/approved only; synthetic data by default |
| Restore backup predating deletion command | Old permissions/downloads stay closed until new deletions/labels apply |
| Authorized user requests valid data export | Properly authorized and timely fulfillment flow without baseless blocks |

### 19.1. Operational Testing

Beyond `DENY` tests, measure **export generation time, stream latency, error rates, large-file throughput, timeouts, retries, Ranges, CDN efficacy, step-up friction, and support for legitimate offline work**. Risk controls that break workflows without alternatives require evaluation rather than blind deployment.

## 20. Metrics for Evaluating Download Minimization

| Metric | Method | Interpretation limits |
| --- | --- | --- |
| **Download entitlement coverage** | Download points with explicit policy / total discovered download points | Shadow endpoints may sit outside the denominator |
| **Object-level authorization pass** | Denied wrong-tenant/record tests / total negative tests | Must test versions, previews, Ranges, and direct links |
| **Raw vs. redacted download ratio** | Share of original vs. reduced-data downloads | Do not optimize blindly; valid original needs exist |
| **Bulk export scope** | Fields/rows/recipients in exports vs. approved purpose | Small files can still hold secrets |
| **Download velocity** | Requests/assets/bytes per actor and period | Account for seasonality and legitimate workflows |
| **Expired link access** | Expired/revoked links still usable | Distinguishes bearer tokens from proxied channels |
| **Export file TTL compliance** | Temp files cleaned on time / total created | Must check failures/cancellations and backups |
| **Policy propagation latency** | Time from label/revocation change until download paths enforce | Latency creates exposure windows |
| **Sensitive audit spill** | Log events carrying out-of-scope payloads/tokens/PII | Needs controlled scanning and incident handling |
| **Deletion evidence coverage** | Verified dispositioned source/derived copies / total due | Never falsely count valid backups as "deleted" |
| **Authorized task completion** | Valid tasks completed under download limits | Blocking everyone yields "100% deny" yet business failure |

A KPI like "downloads dropped 80%" does not prove minimization succeeded: users may have shifted to text copying, screenshots, or uncontrolled channels. Metrics must weigh **actual data shared, task fulfillment, residual risk, and alternative egress paths**.

## 21. Who Holds Authority to Design and Approve?

| Role | Responsibility |
| --- | --- |
| **Data owner** | Defines data, labels, and download/export scope within authority |
| **Data steward** | Maintains inventory, lineage, classification, variant types, and evidence |
| **Business/Product owner** | Justifies which tasks require viewing vs. downloading originals and operational impact |
| **Security** | Evaluates IDOR, DLP, links, devices, bulk exports, and incidents |
| **Privacy/Legal/Compliance** | Verifies obligations, data-provision rights, and applicable processing terms |
| **Engineering/API team** | Implements object/field/record scope, download endpoints, audits, and quotas |
| **Storage/Platform team** | IAM, buckets/CDNs, signed links, caches, lifecycles, restore permissions |
| **SRE/Operations** | Monitors latency, large files, timeouts, recovery plans, and alerts |
| **Authorized reviewer** | Approves original downloads or bulk exports when workflows require |
| **Partner/recipient** | Uses, retains, deletes, and onward-shares strictly per approved scope |

### 21.1. When to Re-Review?

- Asset is relabeled, gains sensitive tags, or receives new attachments/versions.
- New download/export endpoints, mobile offline sync, or external share links appear.
- New consumers/partners, devices, storage regions, or AI providers are added.
- User roles change, assignments end, or usage purposes shift.
- Switching between proxies and signed URLs, changing TTLs, CDN policies, or revocation mechanisms.
- Increasing bulk export caps, adding fields/nested objects, or onward sharing rights.
- Changing retention, backup/restore, redaction tools, or logging systems.
- Cross-tenant accesses, URL leaks, anomalous downloads, or out-of-map copies are detected.

Valid exceptions require **purpose, scope, authoritative approver, safeguards, duration, and post-review**. Never treat silence as approval, nor use internal exceptions to bypass mandatory obligations.

## 22. Scenario Exercise: Support Portal and Enterprise Document Store

**Context:** A company runs a Support portal. Each ticket holds contact info, chat history, screenshots, and occasionally personal ID documents. The system uses object storage for attachments and issues signed URLs valid for 24 hours whenever a user clicks Preview. Agents only need to view assigned tickets, yet `/api/files/{fileId}/download` checks only `role=support-agent` without verifying tenant or ticket permissions. Users can export CSVs of all tickets in a month, defaulting to include raw messages and phone numbers. Export download links never expire and are written into logs; CDN caches files by URL; staging uses production snapshots. The data owner labeled tickets `CONFIDENTIAL`, yet no separate download policy exists.

### 22.1. Practice Questions

1. List all **actual download paths**, not just the UI Download button.
2. Distinguish `preview_attachment`, `download_original`, and `bulk_export`; who has legitimate need for each?
3. Identify object/tenant authorization flaws and propose server-side controls.
4. Why are 24-hour signed URLs and CDN caching dangerous? When is a proxy better?
5. Design a **minimal CSV** for support performance reporting.
6. Describe how to protect logs, temporary exports, receiving devices, backups, and staging.
7. If a ticket is elevated to `RESTRICTED` or receives a valid deletion request, where must updates happen?
8. Propose at least eight negative tests and four KPIs balancing security with usability.

### 22.2. Guided Solution

**Download paths:** original file endpoint, preview/thumbnail, signed URL, CDN, CSV export, attachment lookup API, file-generation jobs, email links, backup/restore, and admin access. Verify mobile apps and direct non-browser clients too.

**Permissions:** Assigned support usually needs to view ticket content; downloading original attachments requires stronger justification, authorized roles/workflows, and proper channels. Bulk export must never inherit from single-ticket viewing roles. Reporting teams may only need category, status, handling duration, and scoped ticket IDs.

**Authorization:** Endpoints must look up assets in catalogs and verify user/role, **tenant, ticket assignment, label, version, action, and purpose** before emitting bytes or URLs. Random file IDs do not replace permission checks. If a file belongs to another tenant or unassigned ticket, deny sensitive metadata too.

**Links/CDN:** A 24-hour bearer signed URL can be forwarded and remains valid after app permissions are revoked; CDNs can serve stale copies if mis-keyed. Pick task-appropriate TTLs, private cache policies, and real revocation mechanisms; use a proxy when per-access identity verification is needed. Test real CDN paths.

**CSV:** Define a field allowlist containing `ticket_ref`, appropriate category, open/close timestamps, and status; strip message bodies, contacts, attachments, and extra attributes. Scope rows on the server, cap row counts, and store exports with TTLs.

**Lifecycle:** Log events and reference codes only, never signed URLs; temporary previews/exports need owners and cleanup schedules; receiving devices must align with labels; backups need expiration/restore controls; staging uses synthetic data.

**Relabeling/deletion:** Sync ACLs across sources, endpoints, previews, search/indexes, CDNs, caches, export jobs, active links, partners, and derived copies. For immutable backups, process on schedule and re-apply deletions on restore; record evidence without claiming complete erasure on unmanaged devices.

**Testing and KPIs:** Test cross-tenant IDOR, unassigned access, view role calling bulk export, spoofed labels, forwarded links, revoked permissions, stale CDN, Range post-expiry, excess CSV columns, logged signed URLs, canceled export jobs, restores, and staging. Track object-level denials, raw/redacted ratios, post-revocation usable links, expired temp files, propagation latency, and authorized task completion rates.

## 23. Download Restriction Implementation Checklist

- [ ] Inventoried all **view/download/preview/export/print/sync/API** paths and owners.
- [ ] Separated permissions for **view, original download, redacted download, share link, and bulk export**.
- [ ] Download decisions rely on approved labels, categories, purposes, principals, tenants, records, and field scope.
- [ ] Never trust client-supplied labels/roles/tenants/storage paths; verify permissions on the server.
- [ ] Missing labels, policies, approvals, or identities never default to `ALLOW`.
- [ ] Defined when **preview-only**, originals, or reduced-data copies apply.
- [ ] Checked exact asset/version and deleted/quarantined state before delivering bytes.
- [ ] Signed URLs scope object/method/duration appropriately; forwarding and revocation limits are understood.
- [ ] Proxy or identity-bound downloads available when per-download authorization is required.
- [ ] Enforced field/record allowlists; never export full entities or excess data.
- [ ] Bulk exports have separate permissions, budgets, file/row limits, and reuse checks.
- [ ] Temporary download/export files have TTLs, distinct permissions, and cleanup across success/failure/cancellation.
- [ ] Headers, caches, CDNs, Ranges, redirects, filenames, and metadata create no leakage paths.
- [ ] Redacted files checked for text layers, metadata, revisions, embedded files, and inference risk.
- [ ] DLP, watermarking, device management, and step-up are applied properly without overpromising absolute guarantees.
- [ ] Logs/audits record decisions, IDs, policies, and minimal outcomes without raw payloads or signed URLs.
- [ ] Data maps cover previews, CDNs, export files, downloads, emails, partners, backups, logs, and tests.
- [ ] Retention and deletion governed at sources and derived copies; limits on recalling delivered copies understood.
- [ ] Backups/restores do not resurrect deleted permissions or data outside valid scope.
- [ ] Staging/testing use synthetic data; production exceptions have reviews, permissions, and expirations.
- [ ] Ran negative tests for IDOR, bulk scraping, URL forwarding, stale caches, and policy revocation.
- [ ] Measured effective privileges, delivered volumes, link/temp lifetimes, and legitimate task completion.
- [ ] Changes to labels, recipients, channels, versions, retention, and exports trigger reviews.

**Key takeaway:** Download restriction is not merely **hiding a button or capping max file size**. It is the decision of **whether a copy genuinely needs to be delivered**, and if so, choosing the right version, data subset, and recipient with appropriate permissions, purpose, duration, channel, and post-hoc accountability. Effective protection combines **object-level authorization, field/record minimization, properly designed download proxies or signed URLs, bulk export controls, cache/log/backup governance, retention, and deletion**. Once data reaches a recipient, recall capability is limited—so **minimizing copies before release always matters more than trying to claw back downloaded data**.
