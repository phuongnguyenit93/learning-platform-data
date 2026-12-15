# Link and export review: reviewing and bounding data sharing to exact purpose

**Link and export review** is the process of **inspecting, approving when required, enforcing, and monitoring the creation of share links or data exports** so that only **the right recipient, right dataset, right field/record scope, right purpose, and right timeframe** can be used. Sending a file via a link "valid for only 24 hours" **does not make it safe**: URLs can be forwarded, contents may hold excess data, recipients can download independent copies, and logs or preview tools can store the URL.

This lesson belongs to the **Sharing Minimization** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. Within the module, learners design data classification and minimization from **inventory, sensitivity labels, usage purpose, and sharing scope** through **masking, collection limits, retention, deletion, and protecting logs, copies, and test data**. Link/export review is therefore **the final checkpoint before data leaves the trust boundary**, yet must start from field-level design and access controls rather than merely a Share or Export button.

> **Core principle:** **Do not export if unnecessary; export only what is needed if a valid purpose exists; issue links only to exact recipients with appropriate permissions and lifetimes; then manage files, copies, and revocation.** Labels `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` are used below as an illustrative taxonomy; actual legal, contractual, and policy requirements must be evaluated separately rather than inferred from labels.

**Learning outcomes:** After this lesson, learners can distinguish link access from exports and actual sharing, establish review checklists by subject/recipient/content, design approval flows and download gateways, apply row/field minimization, protect signed URLs, handle revocation/expiration, inspect CSV/PDF/Excel files, and test for leaks across caches, logs, queues, backups, or partners.

## 1. Defining three actions: view, share link, and export

These three actions are related yet non-equivalent.

| Action | What the recipient obtains | Example | Distinct risk |
|---|---|---|---|
| **View/read** | Views data inside the app under current permissions. | Support views status of an assigned order. | UI/API may expose unneeded fields. |
| **Share link** | An access method to an asset or derivative, typically granted to a recipient or URL holder. | Link to view an approved report. | URL forwarding, token leaks via logs/referrers, stale permissions. |
| **Export/download** | A data copy the recipient can store and use independently. | Downloading reconciliation CSV, redacted contract PDF. | File lives outside gateway; replicable after link expires. |

A link may be **view-only**, yet browsers still download content to render and users can take screenshots; `view_only` cannot prevent all copying. Conversely, an export may be downloaded directly via API **without creating a persistent share link**.

**Distinguish two asset types:**

- **Source asset:** original records, tables, contracts, profiles, or files in the system.
- **Derived/shared artifact:** exports, projections, report snapshots, redacted PDFs, or summary files generated for sharing.

Every approval must state **which exact object** is exported/shared. Approving a derivative never lowers labels or widens permissions on the source asset.

## 2. Why are links and exports high-risk points?

A `GET /orders/{id}` request may sit behind authentication, RBAC/ABAC, and audits. Yet when a team member generates `orders-export.csv` and sends a link to a partner, data can:

1. Shift from **per-record read rights** to reading **an entire dataset**.
2. Cross from **within a tenant** to a recipient in another organization.
3. Move from a **backend enforcing masking** to a static file **lacking per-field policies**.
4. Persist in **object stores, CDNs, email, chat, personal devices**, and other copies.
5. Outlive **changes in roles, purposes, consent, labels, or content**.
6. Carry **hidden content/metadata** in PDF/Office files despite safe-looking previews.

**Permission to view a record does not grant permission to download, bulk export, or share that record with others.** Permissions must separate **subject, object, action, purpose, destination, and lifecycle**.

## 3. Four sharing-reduction paths: no export, minimal set, derivative, link management

Before reviewing link protections, ask whether a link/export is genuinely needed.

| Need | Option to consider first | When is a file/link needed? |
|---|---|---|
| View delivery status | API returning status to authorized party. | When recipient needs a formatted, authorized confirmation copy. |
| View total revenue | Controlled dashboard/aggregate. | When storing aggregated reports per purpose is required. |
| Reconcile with payment provider | API or minimal set `invoice_ref`, amount, status. | When contracts/workflows require files and recipient is approved. |
| Share sample contract | Generate copy stripped of client data and sensitive metadata. | After output review and publication approval. |
| Troubleshoot bugs | Metadata logs/ticket refs, synthetic reproductions. | Only when evidence is truly required, via protected channels and subsets. |
| Hand off data to carrier | Projection containing only delivery-needed fields. | Within an approved business flow, never a full order dump. |

**Order of priority:**

1. **Do not export** if the task can be completed via controlled access at the source.
2. **Minimize rows and fields** to exact purpose; never export full tables.
3. **Create a verified derived artifact** rather than exposing source assets externally.
4. **Bound recipients/actions/time** via reviewed links or gateways.
5. **Track copies, revocation, and retention** post-sharing.

Never generate a full export first and "pick visible columns" using CSS or Excel Hide Column. Downloaded files can still contain every field.

## 4. Data inventory and data map for a sharing action

For trustworthy reviews, know **what data travels from where to where and how it transforms**.

| Attribute | Illustrative example | Why needed? |
|---|---|---|
| `source_asset_ref` | `orders_primary` | Identifies source/owner. |
| `source_content_version` | `record_version=52` | Prevents applying old approvals to new content. |
| `source_classification` | `CONFIDENTIAL` | Applies matching review/protection tier. |
| `data_categories` | `PERSONAL`, `FINANCIAL` | Triggers data-type-specific rules. |
| `purpose` | `PAYMENT_RECONCILIATION` | Defines what genuinely needs sending. |
| `requested_action` | `EXPORT_SUMMARY` | Separates view, share, raw export, one-time download. |
| `field/row_scope` | Field list and record selection rules. | Blocks exports exceeding need. |
| `derived_artifact_ref` | `export_18_v2` | Tracks exact generated file. |
| `recipient/destination` | Approved partner/account/channel | Prevents sending links to wrong places. |
| `approval_ref` | `share_review_103` | Proves authority and conditions. |
| `link_scope` | `VIEW`, `DOWNLOAD`, one specific file | Defines actual permissions. |
| `expires_at` | Approved timestamp | Bounds link open window. |
| `artifact_retention` | Policy for deleting exported files | Avoids retaining files beyond need. |
| `lineage/deletion_state` | Source, derivative, copies | Reconciles deletion and revocation. |

Labels and metadata **are not places to store payload copies**. Record references, check results, and minimal evidence; never copy account numbers, addresses, or link tokens into audit tables.

## 5. Authorization model: classification is an input, not a conclusion

A sharing decision must evaluate multiple dimensions.

| Condition group | Questions reviewers/policy engines must answer |
|---|---|
| **Subject** | Who is requesting? Do they hold specific export/share permissions? |
| **Object** | Which exact asset, tenant, label/category, and version? |
| **Action** | View summary, create link, download CSV, publish, or share with vendor? |
| **Purpose** | Has the specific purpose been assessed and is it still valid? |
| **Recipient** | Who receives it, how authenticated, able to forward or re-download? |
| **Destination** | Public website, partner portal, email, storage, which geographic region? |
| **Minimization** | Does field/row set satisfy purpose without excess? |
| **Legal/contractual conditions** | Have processing/sharing rights and recipient duties been reviewed? |
| **Lifecycle** | Is content restricted, deleted, under review, or expired? |
| **Controls** | Transit/storage encryption, expiry, audit, revocation, watermark (if used), cleanup? |

Never implement:

```text
if asset.classification <= caller.clearance:
    allowExportAllColumns()
```

Because label comparison **ignores purpose, tenant, action, recipient, and sharing conditions**. Staff cleared to view contracts are not automatically allowed to post them online or send full copies to vendors.

## 6. Classifying link types by protection mechanism

| Link type | How it works | Appropriate controls |
|---|---|---|
| **Public URL** | Anyone with URL can usually view; content may be indexed/reshared. | Use only for **approved publications**; verify output/metadata and edit rights. |
| **Authenticated share page** | Recipient logs in; server checks permissions on every access. | Prefer for sensitive docs needing identity-bound revocation/limits. |
| **Capability/bearer link** | Anyone holding a valid token exercises its represented permissions. | Unguessable token, narrow scope, short TTL, anti-log/leak; acknowledge forwarding risk. |
| **Presigned object URL** | Storage-signed, time-limited object access. | Scope to object, action, TTL; never treat expiry as file deletion or copy recall. |
| **One-time download link** | Intended to allow a single download. | Needs clear semantics for preview bots, redirects, range/resume, races; not just a counter. |
| **Shared-folder link** | One URL pointing to multiple docs changing over time. | Scope-creep risk; enforce per-file/version policy and review on folder changes. |
| **Embedded link in email/ticket** | URL traverses another messaging system. | Anyone viewing email/ticket or link scanners may see the URL. |

**A bearer link is a credential** within its permission scope. Never paste it into logs, analytics, screenshots, or support tickets. Default to **authenticated links with per-download identity/authorization checks** for sensitive data; bearer links are conditional options.

### "Having a URL" does not always mean "permitted to view"

With authenticated share pages, forwarding a URL to someone else **grants no access** if the new person lacks authorization. With capability links, the URL itself carries authority; forwarding grants access while valid. These trust models differ; review policies must specify which link type is chosen.

## 7. Pre-issuance link review checklist

Review links in order:

1. **Asset:** does the link point to the exact verified asset/derived artifact? Version-pinned?
2. **Sharing level:** is a link truly needed, or does an authenticated API/view suffice?
3. **Recipients:** one account, group, partner, or "anyone with link"? Is the last option permitted?
4. **Permissions:** `VIEW`, `DOWNLOAD`, `SHARE_FORWARD`, `EDIT`, and `PUBLIC_PUBLISH` differ.
5. **Content:** does the export hold out-of-scope fields/rows/attachments/metadata?
6. **Purpose:** matches exact task and duration; not reused for new purposes.
7. **TTL:** does link lifetime match the task? Are review triggers set?
8. **Revoke:** who can revoke, and does it take effect at gateway/CDN/tokens?
9. **Destination:** are host, storage key, region, tenant, and object permissions right?
10. **Audit:** are creator, approver when needed, artifact ID, and outcome logged without raw tokens?
11. **Cleanup:** when links expire, how are exports, previews, caches, and server copies handled?
12. **Notice:** do recipients understand usage/sharing boundaries and misdelivery reporting channels?

**"The link expires in 24 hours" answers only question 7**, not the other 11. For highly restricted data, short expiry never compensates for sending to an unauthorized recipient.

## 8. URL leakage risks: where tokens can escape

Especially with signed URLs or bearer links, tokens can appear in:

- Browsers: history, clipboard, extensions, profile sync.
- **URL query strings** logged by reverse proxies, access logs, APM, or analytics.
- **Referer** headers when pages link out to external sites, depending on browser/referrer policies.
- Email, chat, ticketing, link previews, malware scanners, and anti-phishing tools.
- Screenshots, screen recordings, and work logs.
- Notifications, tracing, error messages, or debug lines.
- CDN/storage logs if configured to log full URLs.
- Documents or spreadsheets accidentally retaining download links.

Measures to consider:

- Prefer **authenticated portals**; keep bearer tokens out of long-lived public URLs.
- Use **HTTPS**; avoid sending links over channels mismatched to sensitivity.
- Configure web/referrer policies appropriately, such as restricting referrer leakage and avoiding third-party embeds on sensitive pages.
- **Redact token-bearing query parameters** at CDNs, gateways, logs, and APM; raw tokens are unnecessary for audits.
- Generate link tokens using **cryptographic random generators** with sufficient entropy—never concatenate `user_id + timestamp`.
- Bind tokens to **asset/version/action/recipient/expiry** via server-side records or verifiable signatures, never trusting arbitrary request fields.
- Maintain **rotate/revoke** mechanisms and response steps for suspected link leaks.
- Prevent link enumeration, apply rate limits, and detect bulk downloads; **never substitute unguessable URLs for authorization** when policy requires identity.

Do not assume putting tokens in **fragments** or cookies solves all risks: web apps still process tokens, risking theft via malicious scripts/XSS or other storage paths. Choose mechanisms by threat model.

## 9. TTL, revocation, and deletion: three distinct concepts

| Concept | Meaning | Does NOT guarantee |
|---|---|---|
| **Link expiry** | New access via link fails past timestamp. | Downloaded files or server objects were deleted. |
| **Revocation** | Owner/policy cancels link access before expiry. | Recalling copies already exported to devices/recipients. |
| **Artifact deletion** | Deletes export/derived object from managed store. | Other copies, backups, or downloaded files vanished. |
| **Authorization revocation** | Recipient loses read/download rights; may disable sessions/tokens. | Earlier downloaded files became unreadable. |
| **Retention expiry** | File retention period ends per purpose/obligation. | Cleanup jobs finished across all copies. |

A **presigned URL** verified directly by object storage may **not support instant single-URL revocation** in all configs; exact behavior depends on platform, keys, object versions, credentials, and caches. When **fast per-link revocation** is required, serve downloads through **gateways checking server-side state on each request** or equivalent models rather than long-TTL signed URLs alone.

**Never claim "data was recalled" merely by clicking Revoke Link.** Reports must clarify **where new downloads were blocked**, which already-sent/downloaded exports remain outside direct control, and recipient notification/remediation workflows where needed.

## 10. One-time links are not simply "download count = 1"

A link advertised as "one-time download" can be consumed by:

- Email/chat link previews or automated URL scanners before the recipient clicks.
- Browsers sending `HEAD` before `GET`.
- Download managers sending `Range` requests to resume large files.
- Retries after mid-transfer network drops.
- Two concurrent client requests.

If a system **counts every HTTP request as one download**, legitimate recipients get locked out before receiving the file. If it marks used only post-completion, concurrent requests slip through simultaneously.

**Designs must define explicit semantics**, such as:

1. Link opens an **authentication and confirmation page** before creating a download session.
2. Server verifies recipient, asset, version, policy, and expiry at start time.
3. Exchanges invitation token for a controlled **download session** inside an atomic transaction/state transition.
4. Enforces clear rules for retries/resumes/ranges within **that same session**, short-lived and narrowly scoped.
5. Never logs raw tokens; prevents reuse outside the issued session.
6. Reports `download_started`/`completed`/`partial` within observable limits, without assuming recipients fully ingested contents.

Even one-time links **cannot prevent recipients from saving and forwarding downloaded files**. For high-protection content, a controlled authenticated viewer may fit better—though still unable to stop all screen captures/copying.

## 11. Export review begins with the minimal dataset

Before creating CSV/PDF/XLSX/JSON, reviewers must establish:

| Reduction dimension | Question | Example |
|---|---|---|
| **Rows** | How many records, which tenant/unit, and which time window? | Only records from the reconciliation period. |
| **Fields** | Which columns does the recipient genuinely need? | `invoice_ref`, `amount_minor`, `currency`, `status`. |
| **Granularity** | Can daily/group aggregates replace individuals? | Daily total orders and revenue. |
| **Format** | Need full source workbook/PDF or derived copy? | Fixed-schema CSV generated from projection. |
| **Transform** | Omit PII, mask, generalize, redact, or pseudonymize? | Omit phone numbers and addresses. |
| **Recipients** | Which exact partner? Are download rights and retention approved? | Verified accounting partner. |
| **Time** | One-time export or scheduled periodic run? | Monthly report, no arbitrary full dumps. |
| **Version** | Which query/schema/source snapshot was reviewed? | Policy v8, export job 27. |
| **Destination** | Download portal, managed transfer, or API? | Authenticated partner portal rather than public bucket. |

The right order is **querying only needed fields/records**, not `SELECT *` followed by trying to scrub sensitive fields at export. Partial masking **is not a default substitute** if recipients do not need the field at all.

### Projection example

Source `orders` may hold `customer_name`, `delivery_phone`, `address`, `payment_ref`, `amount_minor`, `status`. Reconciliation reports need only:

```sql
-- :verified_tenant and time range come from server-verified context.
-- EXPORT_RECONCILIATION permission must be checked before querying.
SELECT
    invoice_ref,
    amount_minor,
    currency,
    payment_status
FROM invoice_records
WHERE tenant_id = :verified_tenant
  AND occurred_at >= :from_time
  AND occurred_at < :to_time
  AND export_eligible = TRUE
ORDER BY occurred_at, invoice_ref;
```

This is an **illustrative query**; `tenant_id` alone does not grant export permission. Check **user/recipient/purpose**, row-count limits, schemas, and business rules. Parameterize values; never interpolate arbitrary user-supplied column names into SQL.

## 12. Multi-layer export controls

A secure export architecture places **PEPs** at both request intake and file delivery.

```mermaid
flowchart LR
    U["Requester / Recipient"] --> API["Export Request API PEP"]
    API --> PDP["PDP: policy + purpose + scope"]
    META[("Trusted labels + consent/restriction metadata")] --> PDP
    REG[("Approval + recipient registry")] --> PDP
    PDP --> API
    API -->|"PERMIT / REVIEW"| JOB["Async export worker"]
    JOB --> Q["Scoped query + field projection"]
    Q --> SRC[("Source records")]
    Q --> VAL["Validate content, schema, metadata"]
    VAL --> ART[("Private export artifact + TTL")]
    ART --> GW["Authenticated download gateway PEP"]
    GW --> U
    JOB --> AUD[("Minimal audit + lineage")]
    GW --> AUD
    ART --> CLEAN["Expiry, revoke, delete, reconcile"]
```

**Two decision moments:**

- **Export request time:** may the caller launch a job with verified fields/rows/recipients and purpose?
- **Download/share time:** does the recipient still hold rights to that exact artifact/version, is the link valid, and does policy still allow it?

If a job runs for hours, approvals/permissions or data can change between these moments. Never "approve once and let any output download" without checking **source/content versions or snapshot scope**.

### Asynchronous job steps

1. Accept requests **containing no raw datasets**.
2. Verify identity/tenant, action, purpose, field/row scope, quotas, and approvals if any.
3. Run workers under **minimal service identities**, not admin accounts able to `SELECT` every tenant.
4. Query via allowlists with appropriate dataset consistency mechanisms.
5. Validate output schema and content, including metadata and formula-injection risks.
6. Write outputs to **private storage** with approved permissions, encryption, and retention.
7. Issue share/download links only after artifacts pass checks.
8. Re-verify permissions at download time; withhold files if revoked/expired/stale.
9. Clean up temp files, retry artifacts, and expired objects; record lineage and verification status.

**Never let workers write directly to a public bucket intending to flip ACLs to private afterward.** Create private from inception.

## 13. Pseudocode for checking shares and exports

The sample below is a **logical model**, not complete production code:

```text
function requestExport(actor, input):
    verifiedActor = identityService.requireAuthenticated(actor)
    source = catalog.loadTrustedAsset(input.assetRef)
    recipient = recipientRegistry.resolveVerified(input.recipientRef)

    policyRequest = {
        subject: verifiedActor,
        action: EXPORT_DATA,
        source: source.idAndVersion,
        tenant: source.tenantId,
        purpose: verifyBusinessPurpose(input.purposeRef),
        requestedRows: validateRowFilter(input.rowScope),
        requestedFields: validateFieldAllowlist(input.fieldScope),
        destination: recipient.idAndApprovedChannel
    }

    decision = pdp.evaluate(policyRequest)
    if decision.effect == DENY or decision.effect == INDETERMINATE:
        return DENIED
    if decision.effect == REQUIRE_REVIEW:
        return REVIEW_REQUEST_CREATED

    assert decision.mandatoryObligationsAreSupported
    job = persistExportJob(
        actorRef=verifiedActor.ref,
        sourceVersion=source.contentVersion,
        policyVersion=decision.policyVersion,
        scope=decision.approvedScope,
        recipientRef=recipient.ref,
        expiry=decision.artifactExpiry
    )
    enqueue(job.id)
    return JOB_ACCEPTED
```

At download time:

```text
function downloadExport(request, actor):
    share = loadShareWithAtomicStateCheck(request.shareId)
    artifact = loadPrivateArtifact(share.artifactRef)

    require share.status == ACTIVE
    require now < share.expiresAt
    require share.artifactVersion == artifact.version
    require recipientIsAuthorized(actor, share.recipientPolicy)
    require artifact.status == AVAILABLE
    require currentLifecycleAndRestrictionsPermit(artifact, share.action)
    require approvedDestinationAndPurposeStillValid(share)
    require policyAndLabelVersionAreCompatible(share, artifact)
    auditMinimal(share.id, actor.ref, DOWNLOAD_ATTEMPT)

    return streamThroughControlledGateway(artifact)
```

In production, address **race conditions** between revocation and starting/streaming downloads. Rules may block **new requests** immediately, terminate active streams if architecture supports it, and document revocation limits for already-transmitted bytes. Never claim instant absolute recall once bytes have left the server.

## 14. Java/Spring Boot architectural example for a download gateway

This design separates **policy metadata** from storage objects. This is **Java-style pseudocode**, not a fully configured Spring Security API:

```java
DownloadResource authorizeDownload(
        AuthenticatedPrincipal caller, String shareId) {

    ShareGrant grant = shareService.loadVerifiedGrant(shareId);

    if (!grant.isActive() || grant.isExpired()) {
        throw new AccessDeniedException("Share unavailable");
    }

    ExportArtifact artifact = exportRepository.loadMetadata(grant.artifactRef());

    PolicyDecision decision = policyDecisionPoint.evaluate(
        PolicyRequest.forDownload(
            caller.verifiedIdentity(),
            caller.verifiedTenant(),
            grant.recipientPolicy(),
            artifact.classification(),
            artifact.contentVersion(),
            grant.approvedPurpose(),
            grant.allowedAction()
        )
    );

    if (!decision.permitsDownload() ||
        !decision.mandatoryObligationsSupported()) {
        throw new AccessDeniedException("Download denied");
    }

    // Only storage key from trusted metadata, never arbitrary request path.
    // Private storage access must use a scoped service identity.
    return privateStorage.openArtifact(artifact.storageKey());
}
```

Never take `object_key`, `bucket`, or `tenant_id` directly from query parameters to open objects. `shareId` is solely a lookup key; bearer-style link protection requires verifying sufficient-entropy tokens and policy bindings.

Certain obligations must execute **before opening streams**, such as recipient authentication, record/field scope, artifact watermarking if used, and content-type policies. Required **content masking** should happen when building verified artifacts; never assume raw CSVs can be masked mid-stream easily.

## 15. Schemas for share grants and export artifacts

To separate sharing permissions from file contents, maintain two entities:

```yaml
export_artifact:
  artifact_id: export_reconcile_027
  source_asset_ref: invoice_records
  source_version_ref: source_snapshot_58
  classification: CONFIDENTIAL
  categories: [FINANCIAL, TRANSACTIONAL]
  tenant_ref: tenant_shop
  purpose: PAYMENT_RECONCILIATION
  row_scope_ref: approved_period_filter_01
  field_allowlist:
    - invoice_ref
    - amount_minor
    - currency
    - payment_status
  format: CSV
  storage_state: PRIVATE
  version: 2
  validation_state: PASSED
  retention_policy_ref: export_short_lived_v2

share_grant:
  grant_id: share_27
  artifact_ref: export_reconcile_027
  artifact_version: 2
  action: DOWNLOAD
  recipient_ref: approved_accounting_partner
  link_type: AUTHENTICATED_GATEWAY
  purpose: PAYMENT_RECONCILIATION
  approval_ref: approval_108
  policy_version: 8
  status: ACTIVE
  expires_at: "Per approved expiration"
  revoke_on_permission_change: true
```

This is an **illustrative metadata model**, not ready-to-use policy config. Production `expires_at` must be an exact timestamp compared under a unified clock; prose descriptions cannot drive production checks. **Never put raw tokens/share URLs** in audit YAML or broadly readable configs.

### Illustrative SQL for share-grant states

```sql
CREATE TABLE share_grants (
    grant_id UUID PRIMARY KEY,
    artifact_id UUID NOT NULL,
    artifact_version BIGINT NOT NULL,
    tenant_id UUID NOT NULL,
    recipient_id UUID,
    action TEXT NOT NULL CHECK (action IN ('VIEW', 'DOWNLOAD')),
    status TEXT NOT NULL CHECK (
        status IN ('PENDING_REVIEW', 'ACTIVE', 'REVOKED', 'EXPIRED')
    ),
    purpose_code TEXT NOT NULL,
    approval_ref TEXT,
    created_by UUID NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at TIMESTAMPTZ
);

CREATE INDEX share_grants_lookup_idx
    ON share_grants (tenant_id, artifact_id, status, expires_at);
```

This schema **omits some production constraints**: recipient permissions, token hashes (if bearer), artifact statuses, approval version records, audit/outbox tables, and uniqueness constraints must be designed as well. Never infer `recipient_id IS NULL` means public is allowed; semantics must be explicit via grant/policy type.

## 16. Tokens, signatures, and binding to object versions

If capability links are unavoidable, enforce at least:

- Tokens generated by a **cryptographic random generator**, unguessable and underivable from IDs or timestamps.
- Tokens verified safely; e.g., server stores **a hash/HMAC of high-entropy tokens**, never cleartext in DBs/logs.
- Grants map to **one artifact/version**, one action, and recipient scope (if any).
- Expiration verified on the backend, never relying on client clocks.
- Revocation state checked at serving time if dynamic revocation is needed.
- Rate limiting/throttling and anomalous-download detection.
- Storage objects free of unintended public ACLs; keys/paths never taken from arbitrary input.
- HTTPS, minimal audits, leaked-link handling/rotation.
- Exports carry checksums or content digests to detect post-approval modification.

**Design example:** public `shareId` handles routing only; a separate secret string acts as the **bearer credential**. The server hashes the token to locate the grant and checks `artifact_id`, `artifact_version`, `status`, `expires_at`, and recipient rights. If the grant targets **a specific individual**, require login and verify exact identity rather than token alone.

**Never roll custom cryptography/signatures** when verified platform primitives exist. For object-storage presigned URLs, examine actual platform limits on revocation, caching, response headers, and expirations; never claim "it is signed so it cannot be forwarded."

## 17. Ensuring the exact reviewed file is served: version, digest, and TOCTOU

A dangerous risk is **time-of-check to time-of-use (TOCTOU)**:

1. Data owner reviews `report_v3.pdf` and approves sharing.
2. Before the link is used, an export job overwrites the same object key with `report_v4.pdf` containing added PII.
3. The old link points to the unchanged key yet serves the **unreviewed** new version.

Safe design practices:

- Export artifacts are **immutable or versioned** per decision.
- Approvals bind **artifact ID + content version + digest** when suitable.
- Never use an overwritable filename as the sole identity proof.
- When source/schemas change, jobs re-check scope and policy prior to building/delivering new exports.
- If an artifact changes or validation becomes outdated, transition to `STALE/REVIEW_REQUIRED` rather than auto-authorizing the new version.
- Download gateways verify the **actual object version** matches the approved grant.
- Re-exports produce new artifacts with new IDs/versions and matching reviews.

**Checksums are not sharing authority.** They detect changed bytes; permitting transmission to recipients still requires policy and approval.

## 18. Reviewing export contents: CSV, XLSX, PDF, DOCX, images, and archives

Exported files can contain **data invisible on preview screens**.

| Format | Common hazards | Required checks |
|---|---|---|
| **CSV** | Out-of-allowlist fields, escaping bugs, formula-like cell prefixes. | Schema, row/field scope, encoding, delimiters/quotes, **CSV formula injection** when opened in spreadsheets. |
| **XLSX** | Hidden/very hidden sheets, pivot caches, external links, comments, named ranges, metadata. | Write fresh workbook with exact sheets/fields; inspect hidden objects and connections. |
| **PDF** | Text layer beneath redaction boxes, annotations, form fields, attachments, metadata, OCR. | True redaction and test final output to confirm disallowed text cannot be extracted. |
| **DOCX** | Track Changes, comments, hidden text, embedded objects, custom properties. | Build dedicated sharing copy; strip out-of-scope revisions/metadata. |
| **PPTX** | Speaker notes, hidden slides, embedded chart data, alt text. | Check slides/notes/media/metadata. |
| **Images** | PII in pixels, EXIF, coordinates, QR codes. | Review image, strip unneeded metadata, inspect visible content. |
| **ZIP/archives** | Unexpected files, folder trees, sensitive filenames, manifests. | File allowlist, inspect members/metadata, size and extraction limits. |
| **JSON** | Nested fields, null/hidden properties, full serialized objects. | DTO schema allowlist, deep inspection, and contract tests. |

### CSV formula injection differs from masking

User-controlled values starting with `=`, `+`, `-`, `@` (or control characters per spreadsheet apps) can be **interpreted as formulas** when CSVs open in some tools. **Quoting fields per CSV syntax does not guarantee blocking formula execution in receiving apps.** Exporters must handle values per target format and app behavior, using appropriate libraries and **testing on real spreadsheet clients**. Never claim one prefix trick protects every reader.

Reducing fields/rows **does not replace format safety checks**; conversely, safe CSV escaping still violates minimization if unneeded phone numbers remain.

### PDF redaction must truly remove data

Drawing black rectangles over customer names **leaves underlying text** inside the file. For released versions, inspect text layers, OCR, metadata, embedded files, annotations/revisions, and final outputs. **Keep source labels intact**; classify derived copies post-verification.

## 19. Reviewing recipients and external sharing conditions

A decision to "send to partner" must specify which partner, which purpose, and **what the partner may do with the file**.

Key questions:

1. Is the recipient an individual identity, group, or organization? How is it authenticated?
2. Does it fall under evaluated sharing/processing agreements and conditions?
3. Are specific geographic regions or systems required?
4. Does the partner truly need a **raw file**, **projection**, **aggregated stats**, or a field-scoped API?
5. Are update/deletion/revocation mechanisms feasible contractually and technically?
6. May data be reshared to subcontractors or other systems?
7. Are receiving-channel protections, partner internal permissions, and retention agreed upon?
8. Is there a channel to report misdirected sends, leaked links, or wrong data?

**A Confidential label does not prohibit all valid sharing**, yet source viewing rights never grant export rights to arbitrary vendors. A **policy/access exception** can let a recipient get a minimal dataset **without downgrading the source label to Public**.

## 20. Risk-based reviews and approvals instead of rubber-stamping

Not every export requires the same approval steps. **Pre-designed outputs**—like personal-data-free reports for approved recipients—can be auto-approved. Yet lowering protections or exporting bulk raw records demands commensurate controls.

| Case | Suggested controls | Notes |
|---|---|---|
| Approved aggregated report | Rules checking schema, counts, and recipient. | Check small groups/re-identification if applicable. |
| Customer downloading own doc | Record-scoped authn/authz, download policy. | Never derive permissions from guessable IDs. |
| Contract reconciliation export | Field/row allowlist, recipient registry, audit, TTL. | Never send full Orders/Customers. |
| Sharing Internal doc externally | Review scope, owner, purpose, and channel. | Internal never means auto-shareable externally. |
| Docs with PII/secrets | Minimization, redaction, output labeling, risk review. | Never downgrade labels solely on negative scans. |
| Public release | Review **exact artifact**, publication rights, hidden content. | Publication can be hard to recall completely. |
| Bulk export of thousands of rows | Quotas, risk review, dry-runs, recipient/destination checks. | Be cautious with bulk selections. |

### Separation of duties

- **Requester** states need and field/row scope.
- **Data owner** confirms data, purpose, and necessity.
- **Security/Privacy/Compliance reviewer** engages per risk and applicable obligations.
- **Authorized approver** decides for the exact action/recipient/version.
- **Export service** executes only valid decisions.
- **Auditor/operator** checks outcomes, expired shares, revocations, and copies.

For changes **expanding sensitive data sharing**, requesters should not self-approve where policy requires separation of duties. **Storage admins** able to read files technically do not automatically hold authority to publish them.

## 21. Complete link and export review workflow

```mermaid
flowchart TD
    A["Request: need view/share/export"] --> B["Verify requester, purpose, recipient"]
    B --> C["Check asset, label, version, scope, and lifecycle"]
    C --> D{"Is a non-export/lower-data option available?"}
    D -- "Yes" --> E["Appropriate view/aggregate/projection"]
    D -- "No" --> F["Risk-tiering and sharing conditions check"]
    E --> F
    F --> G{"Policy decision"}
    G -- "DENY" --> H["Deny + reason code"]
    G -- "REQUIRE_REVIEW" --> I["Owner/approver reviews evidence, scope, expiry"]
    I --> J{"Approved within exact scope?"}
    J -- "No" --> H
    J -- "Yes" --> K["Build private versioned derived artifact"]
    G -- "PERMIT_WITH_OBLIGATIONS" --> K
    K --> L["Validate fields/rows, metadata, format, content"]
    L --> M{"Export checks pass?"}
    M -- "No" --> H
    M -- "Yes" --> N["Create recipient-scoped grant/link"]
    N --> O["Gateway checks permissions on every download"]
    O --> P["Minimal audit, monitor, revoke/expire"]
    P --> Q["Delete artifacts/temp copies, reconcile lineage"]
```

Remember: **APPROVED does not mean AVAILABLE**. An export may be approved yet fail generation, fail validation, or lack secure object storage. Open links only after artifacts pass validation and recipients remain authorized.

## 22. State machines: do not merge export jobs, artifacts, and share grants

Manage three separate state lifecycles:

| Object | Illustrative states | Purpose |
|---|---|---|
| **Export request/job** | `REQUESTED`, `IN_REVIEW`, `APPROVED`, `GENERATING`, `FAILED`, `COMPLETED`. | Review and file-generation workflow. |
| **Export artifact** | `VALIDATING`, `AVAILABLE_PRIVATE`, `QUARANTINED`, `DELETE_PENDING`, `DELETED_VERIFIED`. | Is the physical/logical file usable and still present? |
| **Share grant** | `PENDING`, `ACTIVE`, `EXPIRED`, `REVOKED`, `STALE`. | Recipient permissions for the **exact artifact/version**. |

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: review + validation passed
    PENDING --> REJECTED: not allowed
    ACTIVE --> REVOKED: owner/policy revoke
    ACTIVE --> EXPIRED: expires_at reached
    ACTIVE --> STALE: artifact/recipient/policy changed
    STALE --> PENDING: new review
    REJECTED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
```

This illustrates a **share grant** state machine; transitions must be verified server-side, never accepting `status=ACTIVE` from client payloads. Even when a grant is `EXPIRED`, the export file **may still exist** for another permitted purpose or await cleanup; reconcile retention separately.

## 23. Async exports, volume limits, and consistency

Multi-million-row exports need more checks than download button permissions:

- **Row caps and scope:** users cannot turn `limit=100` into `limit=all` without authorization.
- **Field allowlists:** use approved enums/schemas; never interpolate SQL directly from client `fields`.
- **Pagination/chunking:** prevent skipping or duplicating records when data mutates mid-batch; consider snapshot isolation/stable cursors.
- **Time windows:** `from/to` bounds and timezones must be explicit.
- **Tenant boundaries:** enforce tenant/ownership filters in every query and worker, not just UI.
- **Resource quotas:** cap runtime, row counts, file sizes, and concurrent jobs against abuse.
- **Staleness:** if sources or policies change mid-generation, follow clear rules to continue, abort, or re-review.
- **Integrity:** verify row counts, schemas, checksums, and encoding errors.
- **Retries/idempotency:** job retries must not spawn uncontrolled duplicate files.
- **Temporary storage:** intermediate files and chunks require classification, permissions, and cleanup.

**Reconcile artifacts against approved scope**, beyond checking workers returned `SUCCESS`. A 2 GB file can succeed cleanly yet carry out-of-purpose fields.

### Source dataset changes during export

Two valid policies may exist depending on purpose:

1. **Point-in-time snapshot export:** record snapshot/transaction version and verify consistency.
2. **Latest-data-at-download export:** regenerate or re-evaluate so stale links do not serve altered content unreviewed.

Neither is universally right. Served copies must have **version and policy scope** explicit to both reviewers and recipients.

## 24. Link previews, bots, and unintended download behavior

When a link travels over email/chat, anti-phishing scanners or link previewers may fetch the URL automatically. Consequences:

- One-time links may get "consumed" before the recipient opens them.
- Logs may record bot hits, falsely suggesting the recipient downloaded.
- Preview data may be retained by third parties.
- Direct-download links may deliver the file straight to bots upon message delivery.
- Metadata like filenames, titles, and thumbnails may leak info even without opening content.

**Design measures:**

- For sensitive data, links should open an **authenticated landing page** rather than handing bearer credentials for instant download on preview.
- Require **explicit confirmation actions** before issuing download sessions; never treat arbitrary `HEAD/GET` requests as user intent.
- Keep customer names, ID numbers, or secrets out of titles/paths/previews.
- Separate **invitation links** from short-lived **download capabilities** issued post-verification.
- Distinguish `link_visited`, `download_authorized`, `download_started`, and `download_completed` in audits within realistic observability limits.

One cannot control every recipient preview tool; aim to **never expose payloads to unauthenticated/unauthorized fetches**.

## 25. Storage, caches, and CDNs: where expired links can leave data behind

A file can pass through:

```mermaid
flowchart LR
    SRC[("Labeled source")] --> EXP["Export worker"]
    EXP --> OBJ[("Private object storage")]
    OBJ --> GW["Share/download gateway"]
    GW --> REC["Recipient"]
    GW --> CDN[("CDN / reverse proxy cache")]
    OBJ --> BK[("Backups / object versions")]
    REC --> COPY[("Recipient-side copy")]
    GW --> AUD[("Minimal audit")]
    OBJ --> DEL["Retention / deletion workflow"]
    DEL --> BK
```

Identify **which branches actually exist in your system**; this diagram only illustrates potential copy points.

### Controls by storage location

| Storage point | Controls |
|---|---|
| Object storage | Private by default, least-privilege IAM, encryption, keys, ACL/bucket policies, object versioning. |
| Download gateway | Authn/Authz, link status, token validation, content version, rate limits, audits. |
| CDN/reverse proxy | Never cache sensitive content out of scope; set cache headers, keys, invalidation properly. |
| Browser/client | Never claim downloaded files are recallable; provide appropriate handling guidance and retention terms. |
| Temporary files | Clean staging/chunk files and retry jobs; keep out of public temp directories. |
| Object versions | Handle prior versions, delete markers, retention locks per product mechanics. |
| Backups | Retention periods, restore permissions, post-restore reconciliation. |
| Vendor/recipient | Onward use, deletion, resharing, incident notification terms per agreement. |

For sensitive content, consider `Cache-Control: no-store` and matching cache policies, yet **HTTP headers cannot delete downloaded copies or guarantee every intermediary obeys**. If caches/CDNs hold files, revocation must cover invalidation/purging and checking serving nodes.

## 26. Misdirected downloads and revocation: realistic response workflows

When discovering a link went to the wrong recipient or an export included wrong fields:

1. **Stop emission:** revoke grants, close share endpoints, halt new jobs/exports.
2. **Restrict access:** update object/gateway/CDN permissions; terminate active download sessions where feasible.
3. **Scope impact:** artifact version, rows/fields, classification, recipients, and accessibility window.
4. **Check download history:** within log/receipt limits; never assert the recipient lacks the file without evidence.
5. **Engage proper channels:** security/privacy/data owners and recipients per applicable duties/responsibilities.
6. **Clean controllable copies:** server artifacts, temp files, caches, previews, link tokens, and managed copies.
7. **Address uncontrollable copies:** document limits, request recipient disposition where justified via proper channels.
8. **Fix root cause:** field allowlists, recipient lookups, policies, UI, approvals, signed URLs, TTLs, and negative tests.
9. **Track remediation:** reconcile deletion/revocation states and report outcomes honestly.

**Never paste sensitive links or raw exports into investigation tickets** for convenience. Use artifact IDs, decision IDs, metadata, and authorized evidence vaults.

## 27. Data deletion, retention, and handling leftover exports

A link may expire in minutes while **the exported file persists** for weeks or enters backups. Govern retention separately for:

- **Source data:** per source purpose, obligations, and lifecycle.
- **Derived/export artifacts:** per sharing need and approved duration.
- **Share grant/token metadata:** only long enough to verify, block, and account.
- **Audit logs:** minimal metadata per audit/investigation purpose.
- **Previews/caches/indexes:** sync deletion/revocation with sources and artifacts.
- **Object versions/backups:** retain per actual mechanisms and duties; govern restores.
- **Recipient-side copies:** governed by receipt terms; never deletable solely via source APIs.

### When a user requests data deletion

1. Check scope and valid source retention obligations.
2. Locate linked **export artifacts and grants** via lineage.
3. Revoke new access appropriately; process server artifacts/copies within scope.
4. Update caches/indexes, scheduled exports, events, previews, and relevant destinations.
5. Reconcile backups/restores: never re-serve deleted/restricted info from old snapshots.
6. Record statuses (**completed, pending, retained with justification**) without storing payloads in audits.

**Deleting an export file does not delete source records**, and deleting sources does not automatically delete earlier exports. Data maps must trace both directions.

## 28. Logging and auditing share/export operations

**Log:**

- Event types: `SHARE_REQUESTED`, `SHARE_APPROVED`, `EXPORT_CREATED`, `DOWNLOAD_DENIED`, `GRANT_REVOKED`, `CLEANUP_VERIFIED`.
- Minimal necessary actor/recipient references.
- Source/derived asset reference, version, classification, or risk tier if suitable.
- Policy version, decision ID, purpose code, and reason code.
- Timestamp, status, and approved row/field counts (without values).
- Outcomes and technical errors free of raw content.

```json
{
  "event": "export_download_denied",
  "grant_ref": "share_27",
  "artifact_ref": "export_reconcile_027",
  "actor_ref": "partner_user_ref_8",
  "reason_code": "EXPIRED_GRANT",
  "policy_version": 8,
  "outcome": "DENIED",
  "occurred_at": "2026-11-30T09:30:00Z"
}
```

**Do not log:** full signed URLs, bearer tokens, raw query parameters holding secrets, CSV contents, attachments, phone numbers, or payment details. Filenames/paths can also hold PII; prefer opaque asset IDs.

Audit logs can still link back to users; enforce dedicated **classification, permissions, retention, and deletion workflows**. Never increase data collection merely to prove sharing compliance.

## 29. KPI-driven operations: beyond counting created links

| KPI | What to measure | Effect |
|---|---|---|
| **Export volume by category/purpose** | Export counts and sizes by data type and purpose. | Detects excess copies/anomalous bulk exports. |
| **Field/row minimization compliance** | Share of artifacts matching approved schemas and scope. | Verifies actual minimization. |
| **Public-link exposure** | Anyone-with-link grants on non-public data. | Surfaces risks for review and cleanup. |
| **Recipient validation failures** | Unverified/mismatched recipient attempts. | Catches misdirected sharing. |
| **Expired links still usable** | Expired links still downloading from any serving node. | Critical control indicator. |
| **Revocation propagation lag** | Time from revocation until gateways/CDNs reflect new state. | Assesses revocation limits. |
| **Export validation failures** | Files with extra columns, hidden metadata, bad formats. | Stops defective artifact release. |
| **Stale approval attempts** | Using old approvals for newer source/artifact versions. | Detects TOCTOU and version-control gaps. |
| **Export cleanup verified rate** | Share of expired files verified deleted per policy. | Prevents status-only updates leaving files intact. |
| **Shared-copy lineage coverage** | Exported files carrying source, owner, purpose, recipient, TTL. | Finds ungoverned copies. |
| **Download error/partial rate** | Link-design failures and interrupted downloads. | Avoids unnecessary business disruption. |
| **External sharing incidents** | Wrong recipients, wrong contents, leaked links, over-scoped exports. | Drives investigation and policy improvement. |

Set **thresholds and SLAs by risk and real need**, rather than imposing one 24-hour rule everywhere. Fast link-creation throughput **is not a quality metric** if the system overshares data.

## 30. Security and functional testing for links/exports

Tests must observe **HTTP responses, actual payloads, object permissions, caches, logs, recipients, and lifecycles**, not merely a UI displaying "link expired."

| Test case | Condition | Expectation |
|---|---|---|
| **Cross-tenant share** | Tenant A creates link to Tenant B artifact. | Denied server-side; leaks no files/metadata. |
| **Forward authenticated link** | Link for recipient X sent to Y. | Y denied if policy requires X. |
| **Forward bearer link** | Token forwarded. | System acknowledges model limits; never claims identity binding if absent. |
| **Guessable token** | Try sequential IDs, short tokens. | Tokens generated cryptographically and uninferable from IDs. |
| **Expired link** | Past expiry, probe gateway/CDN. | No new downloads served from controlled endpoints. |
| **Revoked grant** | Revoke prior to TTL. | Gateway blocks new requests; caches/URLs follow revocation strategy. |
| **Wrong artifact version** | File replaced post-review. | `STALE`; new version withheld. |
| **Share source instead of derivative** | Approval covers redacted PDF; URL targets source. | Denied; version/content identity mismatch. |
| **Omitted field test** | Finance export holds synthetic `delivery_phone`. | Schema validation fails; no link issued. |
| **Hidden content** | XLSX with hidden sheet or PDF text layer. | Review/validation catches out-of-scope content. |
| **CSV formula injection** | Inputs start like formulas. | Export handled/tested for target app without unintended execution. |
| **Unauthorized bulk export** | Single-record viewer requests full table. | Denied/routed for review per policy; no file created. |
| **Row scope escalation** | Client tampers with `tenant_id` or `limit`. | Server uses approved scope, ignores client. |
| **Job retry** | Worker fails and retries. | Idempotent; no uncontrolled extra public artifacts. |
| **Share link in logs** | Gateway receives tokenized URL. | Token absent from logs/APM/analytics. |
| **Link preview crawler** | Bot hits `HEAD`/`GET` before recipient. | No raw content before auth; one-time semantics preserved. |
| **CDN cache after revoke** | URL previously cached. | No longer served out-of-policy, or limits documented if uncontrollable. |
| **PDP unavailable** | Policy service times out. | Never falls back to downloading sensitive data. |
| **Invalid recipient** | Partner/role revoked. | Cannot create/download new grants. |
| **Object path injection** | Client sends foreign key or path. | Storage keys read exclusively from trusted metadata. |
| **Backup restore** | Snapshot holds deleted exports. | Restore reapplies deletions/permissions; no out-of-policy links. |
| **Cleanup failure** | Job marks deleted while object remains. | Status stays unverified; reconciliation alert raised. |

### Key invariants

```text
A. A share grant cannot expand the approved row/field/recipient scope.
B. An approved version cannot be silently replaced by different content.
C. An expired or revoked grant cannot authorize a new download.
D. A requester authorized to VIEW cannot automatically EXPORT_RAW.
E. Sensitive export files are private before and after link creation.
F. Required redaction/masking obligations cannot be skipped by a failing worker.
G. Audit, logs and preview do not expose bearer link secrets.
H. Deletion and policy revocation propagate to controllable derived copies.
```

Use synthetic markers to test leaks; keep real customer PII out of test suites, logs, and bug reports.

## 31. Case study: sharing reconciliation records and publishing sample templates

**Context:** A sales platform operates:

- **Orders DB:** orders, recipients, addresses, phones, payment codes, statuses.
- **Invoices DB:** invoice references, totals, reconciliation statuses.
- **Contracts:** PDF agreements holding personal info and internal comments.
- **Analytics:** aggregated reports from orders/invoices.
- **Export service:** builds CSVs and PDFs stored in object storage.
- **Sharing service:** defaults to anyone-with-link for 30 days, lacking field-level approvals.
- **Support tickets:** frequently attach download URLs and screenshots.

A business unit wants to **send the entire Orders CSV** to an accounting partner "for easier reconciliation" and also **publish a sample contract on the website**. Engineering proposes exporting raw files, generating 30-day presigned URLs, emailing them, and deleting links when contracts end.

### Tasks

1. Separate **reconciliation** needs from **publishing sample contracts**; identify sources and derived artifacts.
2. Propose minimal **fields/rows** for the accounting partner; justify excluding phones and addresses.
3. Describe building a **public contract template** without downgrading source file labels.
4. Choose between **authenticated links/capability/presigned URLs**, explaining trade-offs in recipient binding, forwarding, and revocation.
5. Design metadata for **approval, purpose, version, recipient, action, expiry, retention, and lineage**.
6. List locations storing URLs/files: email, chat, CDN, object storage, caches, logs, downloads, backups.
7. Explain why **deleting links** does not equal **deleting exports/copies**.
8. Write at least **six negative tests** covering cross-tenant, stale versions, forwarded links, CSV/PDF metadata, revoked links, and token logging.
9. Define four KPIs and a response workflow for misdirected links.
10. Extension scenario: a customer submits a valid data deletion request post-export—which copies must the system reconcile?

### Suggested solutions

| Item | Appropriate design | Explanation |
|---|---|---|
| **Reconciliation export** | `invoice_ref`, `amount_minor`, `currency`, `payment_status`, approved period/tenant. | Excludes full Orders, delivery PII, and out-of-period records. |
| **Recipient** | Authenticated partner account on portal or managed transfer channel. | Avoids forwardable bearer links where identity is feasible. |
| **Share grant** | Bound to artifact ID/version, `DOWNLOAD`, recipient, purpose, TTL, revoke state. | Sharing rights independent of source read rights. |
| **Object** | Private, encrypted, separate file TTL, no public ACLs. | Link expiry does not delete files. |
| **Contract source** | Preserve label matching original contents. | Originals contain private data requiring retention/governance. |
| **Public contract template** | Create derived copy, true redaction, verify text/metadata/attachments and publish rights. | Only reviewed copies may be published. |
| **Audit** | Refs, decisions, outcomes, versions; no raw tokens/files. | Accountability without duplicating sensitive data. |
| **Deletion** | Govern export files, caches, object versions, logs, recipients, restores. | Ensures scoped handling and documents real limits. |

**On signed URLs:** Suitable for specific artifacts with sensible TTLs, yet when immediate per-recipient revocation is required, prefer gateways verifying grants; never rely on flipping UI status to `REVOKED` while storage still honors signed URLs.

**Sample negative tests:** Tenant B cannot download Tenant A files; another recipient cannot download authenticated grants; artifact version changes mark `STALE`; PDF black-box text layers fail validation; XLSX hidden sheets are rejected; formula-like CSV cells are handled; tokens never appear in APM; revocation blocks gateways; cleanup failures alert.

**Case takeaway:** Good policies do more than make **URLs unguessable/expiring**—they **minimize data placed inside files**, verify exact recipients, and govern copies at every point.

## 32. Common anti-patterns

**"I can view it, so I can export the whole table."** False; separate action permissions, scope, and purpose are required.

**"Only people with the link can download, so it's private."** If bearer credentials, anyone acquiring the URL can access while valid; forwarding/log risks remain.

**"Expired link means the file is deleted."** Stopping new downloads differs from deleting objects, caches, backups, and recipient-saved files.

**"Setting `REVOKED` in DB revokes presigned URLs instantly."** If storage validates signatures directly without DB lookups, URLs may stay valid per platform mechanics.

**"The file only shows a few columns in Excel."** Hidden sheets, pivot caches, metadata, and hidden columns can still hold raw data.

**"Blacked-out PDF removed the data."** Text layers and embedded files remain extractable; true redaction is required.

**"A time-limited link suffices for Restricted data."** High sensitivity may require recipient authentication, narrow scope, approvals, and stronger content controls.

**"We approved file v1, so v2 can reuse the same link."** New content is unreviewed; bind versions and re-review.

**"Order IDs aren't PII because there's no name."** IDs link to individuals through auxiliary data; evaluate context.

**"Just mask after generating the export."** Raw artifacts/temp files already entered storage or logs; project minimally at queries and inspect before release.

**"Dropping in Cache-Control suffices."** Caches, CDNs, previews, browsers, and recipients store copies differently; design copy handling and real limits.

**"Deleting links from the database fulfills retention."** Export files and derivatives need dedicated lifecycles.

**"One-time links are always a single GET."** Preview bots, `HEAD`, retries, and partial transfers break naive designs without download sessions.

**"Watermarks prevent files from being reshared."** Watermarks aid traceability/deterrence without blocking copying.

**"For audits, log the full URL and contents."** Audits storing tokens/payloads create new leak vectors; log minimal metadata.

## 33. Link and export review implementation checklist

- [ ] **Purpose** defined and **no-export** alternatives evaluated prior to creating files/links.
- [ ] **View, share link, download/export, public publish, and vendor transfer** clearly distinguished.
- [ ] Sources and derived artifacts identified with classification/category, tenant, owner, content version, and lineage.
- [ ] Permissions verified for **both requester and recipient**, not just source read rights.
- [ ] Sharing decisions evaluate subject, object, action, purpose, recipient, destination, lifecycle, and obligations.
- [ ] Exports minimized across **rows, fields, timeframes, and granularity**, prioritizing aggregates/projections.
- [ ] Files never built via `SELECT *`/full entity serialization with UI-hidden columns.
- [ ] PDF/Office/CSV/JSON/images/archives reviewed for **hidden content and metadata** on final outputs.
- [ ] CSVs tested against **formula injection** in target spreadsheet applications.
- [ ] Public releases restricted to **approved artifacts** without downgrading source labels.
- [ ] Policies select **authenticated shares** vs. capability/signed URLs based on forwarding risk and revocation needs.
- [ ] Links have narrow scope, suitable TTLs, and unguessable tokens; bearer tokens/presigned URLs never logged.
- [ ] When fast per-link revocation is needed, serving points check **live state** rather than storage signatures alone.
- [ ] Grants/approvals bound to **artifact ID/version/digest where appropriate**, actions, and recipients.
- [ ] Export artifacts stored **private from inception**, passing schema/content validation before issuing links.
- [ ] Export APIs and download gateways act as PEPs; PDP outages, missing labels, or unsupported obligations fail safely.
- [ ] Tenant isolation, object ownership, row-level permissions, and bulk export quotas enforced.
- [ ] Async jobs enforce version/scope, resource quotas, retries/idempotency, and temp/error data handling.
- [ ] Preview bots, `HEAD`, range/resume, and retries addressed in one-time link designs.
- [ ] Caches/CDNs/storage/object versions have permissions, invalidation, and revocation/cleanup plans.
- [ ] Link expiry, revocation, artifact deletion, and recipient-side copies reported **separately**.
- [ ] Retention and deletion cover sources, artifacts, caches, logs, backups, and shared copies within realistic bounds.
- [ ] Restores from old snapshots never republish deleted/restricted files or data.
- [ ] Audits record decisions, actions, refs, and outcomes without storing raw URLs/tokens/files.
- [ ] Negative tests cover forwarded/wrong-tenant links, revoked/expired grants, stale artifacts, PII/hidden export data, and token logs.
- [ ] KPIs track minimization, recipient permissions, post-revocation link usability, and cleanup completion.
- [ ] Incident response exists for **wrong-recipient sends**, access containment, impact assessment, and external copy handling.
- [ ] Review triggers exist when schemas, labels, contents, recipients, purposes, policies, contracts, or retention change.

## 34. Summary

**Link and export review** is a full-lifecycle control of **sharing minimization**. Creating a URL or file changes the scope of what can be read and copied; systems must therefore determine **whether sharing is needed, what content is genuinely required, who receives it, which rights apply, and for how long**.

Responsible systems **minimize data before exporting**, build purpose-fit derived copies, verify permissions of both requesters and recipients, inspect **hidden content and versions**, protect tokens/links, re-verify permissions at download points, and govern **expiration, revocation, retention, deletion, caches, backups, and recipient copies**.

**Security is not measured by password-protected links or short TTLs**, but by proving that **only necessary data reaches exact intended recipients via approved channels, stale links/approvals cannot bypass boundaries, and every controllable copy has an explicit lifecycle**.
