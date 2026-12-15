# External sharing control

## Learning objectives

After this lesson, learners can:

- Explain **external sharing control** in the **Access control** chapter and distinguish it from internal viewing rights, transfer minimization, DLP, transport encryption, and retention.
- Identify **sharing boundaries**: external recipients, guest accounts, partners, processors/subprocessors, SaaS, APIs/webhooks, email, file exports, object links, and model providers.
- Design decisions on **who may share which data, with whom, for what purpose, via which action, and until when**, based on classification labels, tenants, purposes, need-to-know, business relationships, and risk levels.
- Combine **RBAC, ABAC, ReBAC, PEP/PDP, approvals, just-in-time access, destination allowlists, and export controls** without treating login or read access as permission to share.
- Design **share contracts** covering fields, records, recipients, channels, frequency, granularity, onward-use rights, retention, and deletion/return terms.
- Control **signed URLs, email attachments, CSV/PDF, SFTP, webhooks, event brokers, ETL/BI, cloud sharing, OCR/AI/RAG**, and secondary data stores.
- Record comprehensive audit logs of sharing decisions and outcomes **without duplicating sensitive raw data**; distinguish delivered, accessed, revoked, and downstream deletion.
- Test scenarios including wrong tenant, wrong recipient, over-privilege, expired URLs, schema drift, unapproved processors, stale cached data, backup restores, and re-sharing.
- Establish approval, revocation, incident response, and review workflows so external sharing aligns with minimization and privacy by design.

This lesson belongs to the **Access control** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module scope covers designing data classification and minimization policies from inventory, sensitivity labels, purposes, and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle. External sharing control connects **access permissions** with **data-use boundaries**: even a subject authorized to process data at the source does not automatically hold permission to transfer that data to another recipient, platform, or purpose.

## 1. What is external sharing control?

**External sharing control** is the set of policies, workflows, and technical safeguards that decide **whether data is permitted to cross a sharing boundary, in what form, with what content set, and under what scope of rights**, while recording execution and governing the lifecycle of transferred copies.

A support agent assigned to a ticket may be allowed to **view status, request ID, and masked contact details** to reply to a customer. That does not mean they are permitted to:

- Download the entire record as a CSV.
- Send identity document photos via personal email.
- Create an “anyone with the link” share URL.
- Transfer data to an unapproved SaaS tool.
- Push raw tickets into a chatbot or AI provider.
- Send tenant A’s data to a partner belonging to tenant B.
- Allow a partner to use data for marketing/training outside approved activities.
- Extend retention or allow recipients to re-share indefinitely.

**The core question is not “can the sender read the data?” but “does this specific share match approved permissions, purpose, recipient, content, and conditions?”**

### Example

A delivery partner needs shipping information for an assigned order:

| Field | Needed by workflow? | Control |
| --- | --- | --- |
| Order ID and delivery batch | Yes | Only orders within the partner’s assigned scope |
| Delivery status | Yes | Approved event schema |
| Pickup/drop-off location | May be needed | Only fields sufficient to execute delivery, at the right stage |
| Recipient contact number | May be needed | Restrict recipient, duration, and channel |
| Identity document photo | Not by default | Omit from delivery payload |
| Raw OCR text | No | Outside purpose |
| Full support history | No | Exceeds need-to-know |
| Access tokens or secrets | No | Strictly avoid including in records |

Fields marked “may be needed” are determined only after **task and obligation analysis**. This table is a design example and does not itself authorize transferring delivery details to any specific partner.

## 2. “External” is a trust boundary, not just outside the company

A recipient can constitute a new sharing boundary even when connected over VPN, sharing a cloud tenant, belonging to the same corporate group, or appearing in the internal directory.

Cases requiring evaluation:

- **External users:** customers, consultants, contractors, guest accounts.
- **Partner organizations:** carriers, payment processors, verification providers, auditors, researchers.
- **Processors and subprocessors:** systems processing under agreement, including secondary providers.
- **SaaS/cloud services:** support, file storage, collaboration, telemetry, BI, or AI tools.
- **Another tenant or project:** systems sharing infrastructure yet separating data rights.
- **Another environment:** production → staging, test, dev, local laptops.
- **Public channels:** websites, public links, “all users” shared folders, open repositories.
- **Unmanaged systems:** personal email, unmanaged devices, buckets outside owner control.

Never rely solely on an organization’s email domain suffix to decide someone is “trusted internal.” Actual authority depends on **identity, business relationship, tenant, destination system, onward-sharing rights, and protection responsibilities**.

### Different tiers of sharing

| Type | Example | Distinction |
| --- | --- | --- |
| Internal access | Assigned agent views ticket | Usually controlled within the application |
| Guest sharing | Inviting specialist to read one document | Guests are distinct principals; constrain document/action/TTL |
| Internal service-to-service | Support → notification service | Destination service has its own purpose/identity/logs/cache |
| Cross-tenant sharing | Tenant A → tenant B | Never valid automatically even on shared infrastructure |
| Sharing with processor | Sending file for OCR | Involves inputs/outputs, vendor staff, regions, and retention |
| Sharing with independent third party | Sending approved report | Recipient has separate reuse/sub-recipient rules |
| Public release | Public URL or open report | Limited revocation ability; stricter threat model |

## 3. Distinguishing authorization from other controls

| Control | Question | What it cannot replace |
| --- | --- | --- |
| **Authentication** | Who is the principal? | Does not prove they should share data |
| **Least privilege** | What minimal rights does the principal hold? | Read permission is not export/share permission |
| **Need-to-know** | Is this content needed for the task? | External recipients still require separate review |
| **Classification** | What label/protection does content have? | Labels do not specify recipients or purposes |
| **Purpose limitation** | Which processing purposes are permitted? | Valid purpose does not authorize every recipient |
| **Transfer minimization** | How many fields/records must be sent? | Minimal payloads can still go to the wrong recipient |
| **DLP** | Are sensitive patterns leaving outside policy? | Detectors do not understand all purposes and relationships |
| **TLS/mTLS** | Are channel and endpoints protected/authenticated? | Recipients still see excess content after decryption |
| **Encryption at rest** | Do stored copies have suitable protection? | Does not determine reuse rights or retention limits |
| **Retention/deletion** | How long is data kept and deleted? | Does not stop unauthorized sharing before deletion |
| **Audit** | What was decided/executed? | Does not protect without real enforcement |

For example, a `RESTRICTED` file transmitted over mTLS to an unapproved vendor can still violate policy. A report with only three columns that contains users from another tenant is still out-of-scope sharing. A link expiring in one hour yet open to anyone with the URL still requires evaluating **risk level and authentication requirements**.

## 4. Start with data flows and a sharing inventory

You cannot adequately control sharing paths that remain undocumented. Systems must inventory both **primary** and **secondary paths**.

### Common surfaces

| Surface | Data traversing | Control points |
| --- | --- | --- |
| REST/GraphQL APIs | JSON responses, nested objects, files | Resource/field/action authz, projection |
| Webhooks | Event payloads to partners | Recipient/endpoint, schema, retries/DLQ |
| Message brokers | Topics, queues, consumer groups | Consumer authorization, partitions/tenants, retention |
| CSV/XLSX/PDF exports | Downloaded reports | Columns, rows, hidden data, export rights, TTL |
| Email | Body, attachments, URLs | Correct recipients, forwarding, previews, logs |
| SFTP/batch transfers | Multi-record files | Scope, destination, keys, TTL, ACK |
| Object storage | Buckets, objects, signed URLs | Object/version, expiry, ACLs, redirects/CDNs |
| Shared drives | Invited folders/documents | Guest rights, inheritance, external links |
| ETL/CDC | Raw rows and before/after images | Field/row filters, audience, staging |
| BI/dashboards | Datasets, shares/public links | Small-group queries, roles, downloads/exports |
| OCR/AI | Documents, prompts, tool responses | Provider approval, payload minimization, logs/training |
| RAG | Chunks, embeddings, citations | Source ACLs, tenants, purposes, pre-prompt scope |
| Logs/APM | Requests/responses, errors, telemetry | Never send raw tokens/PII to collectors |
| Test/staging | Snapshots from production | Synthetic preferred; never copy arbitrarily |
| Backups/archives | Multi-label data copies | Restore rights, retention, never use as sharing stores |

### Each sharing entry should capture

- `source_asset_id`, schema, and `classification_ref`.
- `data_owner`, processing activity, and approved purpose.
- `sharing_action`: `view`, `download`, `export`, `share_link`, `webhook`, `send_to_processor`, `publish`.
- Sender and executing **workload identity**.
- `recipient_id`, recipient type, processing environment/region, destination system.
- Permitted fields, records, granularity, frequency, and duration.
- Transport protection, contracts, approvers, authority sources.
- Who can receive data onward, where it is stored, and for how long.
- Revocation/grant expiry, copy handling, backups, and deletion requests.
- Execution audit/evidence, not merely configuration.

**Never infer that an internal IP destination removes the need for sharing controls**: what matters is who governs the data, access permissions, and usage purposes on the receiving end.

## 5. Sharing permission decision model

A sharing decision usually requires satisfying multiple dimensions simultaneously:

```text
ShareDecision = Policy(
  subject, subject_authn, role, relationship,
  source_asset, tenant, compartment, classification,
  requested_action, approved_purpose,
  recipient_identity, destination, region,
  field_set, record_scope, volume, frequency,
  grant_duration, source_version, policy_version
)
```

Never use a “point-scoring” model where high sender clearance compensates for a **wrong recipient** or **wrong tenant**.

### Permission models

- **RBAC:** a `support_agent` role may view `read_masked` without inheriting `export_original`.
- **ABAC:** checks labels, tenants, purposes, environments, MFA, device posture, destinations, and time.
- **ReBAC:** sender has a relationship to the ticket; partner is assigned to the order; reviewer relates to the case.
- **Recipient authorization:** the recipient is approved for the exact activity and dataset, not merely holding any API key.
- **Data contracts:** only approved fields/output versions are emitted.
- **Action separation:** `read`, `share_link`, `download`, `bulk_export`, `publish`, and `grant_external_access` are distinct permissions.

For example, employee S may hold `read_case_status` for ticket X. Sending that status to a vendor additionally requires `share_case_status`, vendor V being assigned and approved, matching scope, field set, contract, and destination conditions. **Never deduce “authorized to view” means “authorized to send to anyone.”**

### Denial scenarios

| Condition | Reference decision |
| --- | --- |
| Tenant A tries to send tenant B’s ticket | `DENY` |
| Holds support role but unassigned to ticket | `DENY` |
| Permitted masked reads but tries exporting raw images | `DENY` |
| Vendor unreviewed for the new purpose | `DENY/REVIEW` |
| Destination on allowlist but path/object out of scope | `DENY` |
| Classification or recipient undetermined | `REVIEW_REQUIRED`; never auto-allow |
| Payload schema adds an unapproved new field | Block/omit out-of-contract field |
| Valid sharing path and matching scope | `ALLOW` per approved action/TTL |
| Emergency incident with dedicated workflow | Break-glass with scope, audit, and post-review |

“Deny” needs a path to **request proper authorization**; good controls neither paralyze legitimate business nor open unbounded exceptions just for convenience.

## 6. Role of PEP, PDP, PIP, and data egress points

- **PEP – Policy Enforcement Point:** intercepts or constrains at APIs, download gateways, export workers, event producers, storage, cloud egress, and tool connectors.
- **PDP – Policy Decision Point:** evaluates subject/resource/action/purpose/recipient/context, returning allow/deny/review and conditions.
- **PIP – Policy Information Point:** supplies roles, assignments, classifications, tenants, approved recipients, contracts, holds, and grant status from trusted sources.
- **PAP – Policy Administration Point:** manages, approves, and versions policies.

These can be implemented via IAM/policy engines, backend code, or multiple layers; component names are not tied to one framework. What is mandatory is **enforcing permissions at the actual boundary on every data transfer path**.

### Architecture diagram

```mermaid
flowchart TD
  USER["User / workload identity"] --> ENTRY["API / export / sharing request"]
  ENTRY --> PDP{"PDP: subject-resource-action-purpose-recipient?"}
  IAM["IAM / role / JIT grant / case assignment"] --> PDP
  META["Data inventory, label, tenant, source version"] --> PDP
  REG["Recipient/processor registry + transfer contract"] --> PDP
  PDP -- "DENY/REVIEW" --> STOP["Do not build or emit payload"]
  PDP -- "ALLOW with obligations" --> DATA["Row filter + field projection"]
  DATA --> TRANS["Mask/redact/aggregate per contract"]
  TRANS --> CHECK["Validate schema, metadata, destination"]
  CHECK --> EGRESS["PEP: API/file/link/webhook egress"]
  EGRESS --> REC["Recipient: use controls, retention, deletion"]
  EGRESS --> AUD["Audit metadata; no raw payload"]
  REC --> LIFE["ACK / revoke / return / delete / review"]
```

### Do not trust client-asserted claims

Never accept `tenantId`, `purpose=approved`, `recipientAllowed=true`, or `classification=PUBLIC` from clients as evidence. The server must verify against registries and policies; clients can only request a subset **within already-permitted boundaries**.

### Preventing bypasses

- Do not merely hide share buttons in the frontend.
- Do not check only the controller while object URLs or export workers pull raw files without a PEP.
- Do not let infrastructure admins view/send contents simply because they operate the database.
- Do not use one broad service credential for every external integration.
- Do not skip GraphQL paths, nested resolvers, batch jobs, webhook retries, or error paths.
- Do not cache permission decisions permanently when case assignments, labels, purposes, or contracts can change.

## 7. A controlled approval workflow

Not every share requires manual human approval. Sharing order statuses with an approved partner under an existing contract can run automatically; sending sensitive documents to a new recipient requires risk-based review.

### Sample approval flow

1. **Request:** who wants to share what, with which recipient, for what purpose, and for how long?
2. **Resolve authority:** authenticate requester, asset scope, tenant, classification, and permissions.
3. **Minimize:** select needed fields/records/actions, format, and frequency.
4. **Recipient assessment:** verify recipient, channel, purpose, retention ability, subprocessors, and sharing conditions.
5. **Risk review:** sensitivity, public link vs. named recipient, bulk volume, region, re-sharing potential.
6. **Approval:** authorized owner/reviewer; separate proposer and approver per risk.
7. **Grant/contract:** scope resource/action/purpose/recipient/expiry; avoid broad long-lived grants.
8. **Execute:** PEP re-checks at execution time, generates minimal output, and sends to the verified destination.
9. **Audit:** record `ALLOWED`, `SENT`, `FAILED`, `RETRIED`, `DOWNLOADED`, `REVOKED` accurately per evidence.
10. **Reconcile:** track revoked grants, exports, vendor copies, retention, and task changes.

### Sample states

| State | Meaning |
| --- | --- |
| `REQUESTED` | Share requested, not yet approved |
| `NEEDS_INFORMATION` | Missing source/recipient/purpose/asset scope |
| `UNDER_REVIEW` | Undergoing policy and risk evaluation |
| `APPROVED` | Scope approved, no transfer executed yet |
| `REJECTED` | Sharing denied as requested |
| `GRANT_ACTIVE` | Temporary grant with valid scope/TTL |
| `PREPARING_OUTPUT` | Querying, masking, building file or event |
| `READY_FOR_EGRESS` | Output passed schema/recipient checks |
| `SENT` | Dispatched on channel; does not prove recipient deleted or opened file |
| `DELIVERED` | Protocol delivery acknowledgment received; does not prove use/retention |
| `ACCESSED` | Verified access via controlled path, within observable scope |
| `REVOKED` | System-controlled permission/link revoked |
| `DOWNSTREAM_PENDING` | Copies or deletion/return decisions not yet reconciled |
| `CLOSED_WITH_SCOPE` | Closed within evidenced scope and documented exceptions |

**`APPROVED` ≠ `SENT` ≠ `ACCESSED` ≠ `REVOKED` ≠ `ALL_COPIES_DELETED`.** Each state carries distinct evidence and limits.

### When independent approval is needed

For instance, sending original identity document scans externally, multi-tenant bulk exports, sharing with a new recipient, or changing purpose may require **data owner, privacy/security review, or four-eyes approval**, depending on policy. Never build rubber-stamp approvals (an “approve” button granting unlimited system-wide access).

## 8. Share contract: specifying exact content and rights

A contract turns “allowed to share” into something **implementable, testable, and auditable**.

Recommended sections:

- **Source asset/data category/classification/owner:** know exactly which data is moving.
- **Processing activity/purpose:** why the recipient needs it.
- **Recipient identity:** approved system/partner name, contact/owner, environment, processing region.
- **Allowed actions:** `read_masked`, `download_once`, `webhook_receive`, `aggregate_only`; separate export/raw.
- **Field and record scope:** allowlist, schema version, tenant, time window, resource IDs.
- **Transformations:** redaction, masking, aggregation, opaque references where applicable.
- **Frequency/volume:** event-driven or batch, maximum data volume per activity.
- **Protection:** authn/mTLS/TLS, request signing, key management, link TTL, and forwarding controls.
- **Use restrictions:** recipient’s allowed purposes, no re-sharing/training out of scope, subcontractor controls.
- **Lifecycle:** retention, deletion/return, backup/log/subprocessor copies, notifications, and evidence.
- **Change management:** re-review whenever schemas, labels, recipients, purposes, or policies change.
- **Audit/approval:** approver, contract version, and live testing.

### Reference YAML

```yaml
external_sharing_policy:
  policy_id: EXT-CASE-STATUS-EXAMPLE-V1
  status: DRAFT_FOR_REVIEW
  owner_role: support-data-owner
  activity_id: ACT-APPROVED-CASE-NOTIFICATION
  purpose_ref: deliver_verification_status

  source:
    asset_type: verification_result
    classification_ref: CASE-CLASSIFICATION-V2
    tenant_scope: current_authorized_case
    source_version_required: true

  sender:
    workload_ref: approved-verification-notifier
    human_export_allowed: false

  recipient:
    recipient_registry_ref: PARTNER-EXAMPLE-VERIFIED
    environment: production
    purpose_allowlist:
      - process_case_verification_result
    subprocessor_review_ref: PENDING_REVIEW

  action:
    type: webhook_send
    require_destination_approval: true
    require_share_entitlement: true
    require_active_case_relationship: true

  output:
    fields:
      - request_ref
      - verification_status
      - occurred_at
    forbidden_fields:
      - identity_document_image
      - identity_ocr_text
      - customer_full_profile
      - raw_payment_secret
    exclude_unknown_fields: true
    max_scope: one_authorized_case_per_event
    default_link_sharing: disabled

  transport:
    authenticated_destination: required
    protected_channel: required
    redirect_to_unapproved_destination: forbidden
    raw_payload_logging: forbidden

  lifecycle:
    retry_payload_policy_ref: WEBHOOK-RETRY-RETENTION
    partner_retention_policy_ref: PARTNER-CASE-STATUS-RETENTION
    correction_and_deletion_notice_ref: PARTNER-CASE-LIFECYCLE
    copy_reconciliation_required: true

  review:
    data_owner_approval_ref: null
    recipient_assessment_ref: null
    contract_test_ref: null
    egress_test_ref: null
```

This is **simulated metadata**, not a policy automatically enforced by an IAM/gateway system. `DRAFT_FOR_REVIEW` and `*_ref: null` indicate it is **not cleared for production deployment**. A YAML file does not become a real control without PEPs and tests.

## 9. Minimizing before sharing

**External sharing control** must work hand in hand with **data transfer minimization**: even for a valid recipient, send only the data sufficient for the task.

### Four questions before every output

1. Must **any raw data** be shared, or is a status/answer enough?
2. **How many records**, tenants, time windows, or projects are needed?
3. Which **fields and granularity** are needed? Can they be masked, aggregated, or redacted?
4. How long does the recipient need **access**, via which channel, and how may they store/re-share it?

### Example

An order handler needs to know `verification_status = VERIFIED`. The system must not send the entire document file simply because the verification service can read it.

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "occurredAt": "2026-11-30T09:30:00+07:00"
}
```

A reference ID can still link to an individual at the recipient. **Returning fewer fields does not automatically anonymize data**, nor allow recipients to use it outside the approved purpose.

### Ways to reduce data

- **Projection:** `SELECT` explicit fields; use per-recipient DTOs.
- **Row filtering:** tenant, resource, assignment, time window; avoid unneeded bulk transfers.
- **Masking/redaction:** strip excess information pre-egress; PDFs must verify text layers, metadata, and embedded objects.
- **Aggregation:** counts/ratios when individual-level data is unneeded; evaluate small groups/differencing.
- **Opaque references:** send references instead of blobs when contents can be fetched on-demand with proper authorization.
- **Avoid transfer:** if an authorized service can return a status directly, avoid sending documents to another AI/SaaS.

A small DTO built from a full entity may still cause the app to load raw fields, creating risk in logs/caches. Tests should verify both **data-access projections** and **final payloads**.

## 10. Pseudocode: checking action, recipient, purpose, and resource

The example below illustrates a service deciding whether to share a verification result with an approved partner.

```python
def share_case_status(
    caller, case_ref, requested_recipient_ref,
    identity, registry, policy, repo, egress, audit
):
    actor = identity.resolve_verified(caller)
    if actor is None or not actor.active:
        return {"decision": "DENY"}

    # Never trust arbitrary recipient URL, tenant, or purpose sent by client.
    recipient = registry.get_approved_recipient(requested_recipient_ref)
    if recipient is None or not recipient.active:
        return {"decision": "REVIEW_REQUIRED"}

    case = repo.get_authoritative_case_metadata(case_ref)
    if case is None:
        return {"decision": "DENY_OR_NOT_FOUND"}

    decision = policy.evaluate({
        "actor_ref": actor.id,
        "action": "share_case_status",
        "tenant_ref": case.tenant_ref,
        "asset_ref": case.id,
        "classification_ref": case.classification_ref,
        "relationship_ref": case.assignment_ref,
        "purpose_ref": "ACT-APPROVED-CASE-NOTIFICATION",
        "recipient_ref": recipient.id,
        "contract_version": recipient.contract_version
    })

    if not decision.allowed:
        audit.record_metadata_only(
            actor, case.id, recipient.id, decision.reason_code
        )
        return {"decision": "DENY_OR_REVIEW"}

    # Projection and scope are enforced at the source.
    payload = repo.fetch_approved_case_status(
        case_id=case.id,
        tenant_id=case.tenant_ref,
        allowed_fields=decision.field_allowlist,
        expected_source_revision=case.revision
    )

    if payload is None or not policy.validate_egress_payload(
        decision, payload, recipient
    ):
        return {"decision": "BLOCKED_SCHEMA_OR_REVISION"}

    # Egress client uses a fixed approved endpoint, not a request URL.
    outcome = egress.send_approved_contract(recipient, payload)
    audit.record_transfer_outcome_metadata(
        actor.id, case.id, recipient.id, outcome
    )
    return {"decision": "ATTEMPTED", "delivery": outcome.status}
```

**This is pseudocode**; it does not cover transactions, network retries, idempotency, timeouts, or lost ACKs. Real systems must handle races between approval/source revisions and dispatch, outboxes, authz refreshes when needed, limiting data in retries/DLQs, and never reporting `DELIVERED` merely upon calling send.

### Easy-to-miss flaws

- **BOLA/IDOR:** knowing `case_id` does not prove permission on the record.
- **Cross-tenant:** never trust a `tenantId` query param from the sender.
- **Mass assignment:** never accept `shareOriginal=true` or `allowedFields=all` to widen permissions.
- **TOCTOU:** assignment, label, or approval changes after job creation.
- **Open redirect/SSRF:** disallow arbitrary recipient URLs and redirects to unapproved hosts.
- **Scope drift:** contract allows one case while a worker fetches the entire tenant.
- **Policy unavailable:** never fall back to wide allow if the policy service fails.

## 11. Sharing via links and signed URLs

**Share links** are convenient for UX yet hard to control when URLs get forwarded.

### Link types

| Link type | Characteristics | Risk |
| --- | --- | --- |
| **Named recipient** | Only invited identities | Must verify session/role and relationship |
| **Organization-only** | Users in a specific domain/tenant | Insufficient for compartment/project-restricted docs |
| **Anyone with link** | Anyone holding URL accesses without extra auth | Difficult to prevent forwarding/copying |
| **Signed URL** | Access signed for object/operation/expiry | URL acts as a bearer credential while valid |
| **One-time link** | Use count limited by server state | Link previews/bots may consume it; design carefully |
| **Time-limited grant** | Rights expire or revoke | Previously downloaded files do not vanish |

### Conditions a share link should have

- **Specific resource**: asset ID, object version; never grant broad prefixes/buckets.
- **Specific action**: view or download; never implicitly grant list/upload/delete.
- **Specific recipient** for sensitive data: prefer named identities over public bearer URLs.
- **Expiration**: aligned with purpose/risk; never default to “never expires.”
- **MFA or step-up** when policy requires.
- **Anti-enumeration**: non-guessable IDs, which do not replace authz.
- **Audit**: creator, permitted recipient, resource, timestamps, issuance, and actual accesses.
- **Revocation**: mechanism to cut access pre-expiry if source/relationship/label changes.
- **Download restrictions** as technically supported, never promising prevention of screenshots or offline copies.
- **Link previews/referrers**: avoid leaking URL tokens into analytics, logs, browsers, or social platforms.

### Signed URLs do not prove need-to-know

A signed URL can grant access to the **exact object** yet let whoever holds the URL download without identity checks, depending on implementation. Where recipient-specific verification is required, use a **download gateway checking session and policy on every download**, rather than a long-lived bearer URL alone.

### Revoking links and downloads

Revoking grants, deleting URLs, or rotating keys reduces future access, yet **does not delete downloaded or forwarded files**. With CDNs/caches, object versioning, and proxies, verify when access truly ends under your architecture. Never record `ALL_COPIES_DELETED` after simply invalidating one URL.

## 12. Sharing via email and collaboration apps

Email carries distinct risks:

- Autocomplete picks the wrong recipient or a group with unexpected members.
- Forwarding, mailing lists, and shared mailboxes expand the audience.
- Attachments get downloaded and re-sent uncontrollably.
- Subjects, filenames, or link previews may contain PII.
- Email gateways, archives, or anti-spam services retain copies.
- Copies already read by recipients cannot reliably be retracted despite “recall” features.

### Risk-reduction options

1. Specify exact named recipients; avoid allowing broad domains automatically.
2. Prefer **authenticated, expiring access links** where suitable instead of raw attachments.
3. Block exports with out-of-contract fields; check filenames/metadata too.
4. If sending files is unavoidable, use channels and encryption commensurate with risk, managing secrets/keys independently.
5. Apply purpose limits, expirations, and onward-sharing terms per applicable conditions.
6. Record audit metadata without copying message contents into monitoring systems.
7. When correction/deletion notices are needed, track recipient handling within practical capabilities.

**Sending decryption codes in the same email/file** defeats separating keys from content. Encryption protects only under a specific threat model; it does not compensate for sending to the wrong person.

### File-sharing platforms

Inspect permission inheritance from parent folders, public links, guest invitations, inherited team/group roles, third-party apps authorized to read folders, and active API tokens. A file placed in a “private” folder can still leak via inherited rights or old links.

## 13. CSV, spreadsheets, PDFs, and bulk exports

**Exporting** transfers data from a controlled environment into easily copied files. Separate `view` from `export` and `bulk_export`.

### Commonly overlooked data layers

- **CSV/Spreadsheets:** hidden sheets/columns, cell comments, formulas, named ranges, metadata, data in secondary tabs.
- **PDFs:** text layers underneath black boxes, embedded attachments, annotations, document properties.
- **Images:** EXIF, faces, QR codes, locations, or backgrounds.
- **ZIP/archives:** nested files, paths containing PII, directory structures.
- **Filenames/object keys:** may contain emails, ID numbers, or customer names.
- **Report metadata:** filters, timestamps, user IDs, export job IDs that help link individuals.
- **Pagination:** list APIs returning few fields while a download endpoint returns full raw objects.

### Controlling the export workflow

```text
Request export
  -> authenticate + resource/tenant/action/recipient policy
  -> purpose and field allowlist
  -> query exact rows/fields, volume/window
  -> build file in secure temporary zone
  -> inspect content + metadata + format
  -> register artifact/version/TTL
  -> issue link or transfer to exact recipient
  -> audit metadata and cleanup/reconciliation
```

A PDF with “black boxes” over readable text layers **is not valid redaction**. Inspect the actual output. For CSVs opened in spreadsheet tools, values can be interpreted as formulas; schema/escaping must suit the target channel, not just privacy goals.

### Bulk exports

An account permitted to read 100 assigned tickets is not permitted to download the **entire tenant**. Queries/workers must cap resources/tenants, actions, volume, rates, and time windows; special needs require separate approvals and JIT where appropriate.

## 14. APIs, webhooks, and service-to-service sharing

A service calling external APIs can transmit data at large scale without per-call human intervention. Thus **service identities and contracts** matter just as much as user permissions.

### Minimal events only

```json
{
  "eventId": "EVT-EXAMPLE-104",
  "eventType": "case.verification.completed",
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "occurredAt": "2026-11-30T10:00:00+07:00"
}
```

Never embed `identity_document_image` or `identity_ocr_text` into an event simply because the source holds them.

### JSON Schema for output validation

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["eventId", "eventType", "requestRef", "verificationStatus", "occurredAt"],
  "properties": {
    "eventId": {"type": "string"},
    "eventType": {"const": "case.verification.completed"},
    "requestRef": {"type": "string"},
    "verificationStatus": {
      "type": "string",
      "enum": ["VERIFIED", "REJECTED", "REVIEW_REQUIRED"]
    },
    "occurredAt": {"type": "string"}
  }
}
```

`additionalProperties: false` blocks out-of-allowlist fields only **when the validator is actually executed**. Schemas do not prove recipients are approved or records belong to the right tenant.

### Safe dispatch design

- **Recipient registry:** endpoints registered and approved separately; never build URLs from untrusted parameters.
- **Authentication:** authenticate both workload and recipient; manage credentials/secrets and rotation.
- **Transport protection:** TLS/mTLS/signatures per threat model; never equate TLS with sharing authority.
- **Payload validation:** schemas and field sets; disallow raw nested objects.
- **Idempotency:** `eventId` and deduplication to avoid multiplying copies/effects on retries.
- **Event ordering:** source versions so consumers never overwrite newer revisions with stale ones.
- **Retries/DLQ:** store minimized payloads, TTLs, permissions, and backlog alerts.
- **Logging:** request failures must never dump full bodies/tokens.
- **Destination changes:** control DNS/redirects/endpoint migrations; never follow redirects to unapproved hosts.
- **Feedback:** delivery ACKs differ from recipients actually updating/deleting copies.

### SSRF and external destinations

If a system allows users to supply webhook URLs, control **egress destinations** to prevent abuse targeting metadata services, localhost, internal network addresses, or unapproved endpoints. Never rely on simple domain string matching assuming DNS/redirects never change. Use registries, endpoint verification, and network egress controls.

## 15. Recipient-specific contracts and processors/subprocessors

A partner valid for **purpose A** may not process data for **purpose B**. Commercial contracts or security certifications do not prove every field is needed.

### Pre-grant checks

- **Recipient role** in the processing activity and corresponding responsibilities.
- **Approved purpose** and prohibited uses.
- **Needed data:** fields, record types, sensitivity characteristics, volume.
- **Authorized personnel and systems** on the receiving side, including vendor support.
- **Subprocessors**, processing regions, storage, and onward transfers.
- **Retention**, backups, logs, incident response, and deletion/return workflows.
- **Audit/reconciliation rights** for corrections, data subject requests, or incidents.
- **Changes** to provider features, subprocessors, regions, or default training settings.
- **Approval evidence** tied to the exact contract version.

### OCR vendor example

A processor approved to run OCR on one needed image in a verification workflow does not automatically receive the **entire profile**, support history, or documents from other tickets. Nor may it retain documents for training, support sampling, or sharing with unreviewed subprocessors.

If the OCR text exists solely to produce `verification_status`, evaluate **deleting/returning inputs and temporary outputs** once the purpose ends; the status itself can be retained under its own valid policy.

### Cross-border and legal requirements

Transfers of personal or regulated data may depend on statutory/contractual rules across jurisdictions, data subjects, data types, and purposes. There is no single claim like “using mTLS satisfies all laws.” This lesson focuses on technical controls; specific obligations must be verified with authorized functions and active policies.

## 16. Guest identities and cross-tenant access

Guest accounts may share the same application or identity provider yet hold **different permissions from internal users**.

### Guest principles

- Clear recipient **identities**, avoiding shared accounts that obscure accountability.
- Grant **only specific resources/cases/projects** needed.
- Guests may read masked copies without defaulting to exports/raw downloads.
- Permissions carry **expiration and reviews** aligned with tasks/contracts.
- Check nested groups, folder inheritance, and role scope.
- Never automatically grant guests access to all documents sharing a label.
- Revoke when the task, contract, or relationship concludes.
- Account for downloaded/cached copies and files copied externally by guests.

### Cross-tenant is not just ID filtering

A sender in tenant A might invite a recipient from tenant B. Sharing an application does not mean data can move freely between them. Check **data ownership, resource relationships, purpose, recipient identity, scope/fields, and sharing policies**. Unpredictable URL IDs do not replace row/resource authorization.

When multiple tenants share a vector index or data lake, block retrieving another tenant’s **chunks, search snippets, facets, or aggregates** before sharing or inserting into prompts.

## 17. DLP, CASB, SaaS, and egress controls

**Data Loss Prevention (DLP)** helps detect/block sensitive patterns in email, endpoints, cloud storage, or network egress. However, DLP does not understand business purposes and cannot catch every data representation.

### Supporting layers

| Layer | What it can protect | Limitations |
| --- | --- | --- |
| **Application policy** | Action, resource, purpose, recipient | Must cover all export/call paths |
| **Data classification metadata** | Asset, field, tenant/compartment labels | Metadata can be missing/wrong; requires governance |
| **DLP content inspection** | PII/secret patterns, labeled documents | False positives/negatives, encrypted formats, novel data |
| **CASB/SaaS governance** | Cloud apps, guest sharing, policy drift | Requires accurate configuration and integration |
| **Network egress controls** | Which external systems/services can be called | Does not know whether payload contents are permitted |
| **Endpoint controls** | USB, downloads, clipboards, or uploads by platform | Cannot guarantee blocking screenshots/offline copies |
| **Storage access gateways** | Downloads by resource, user, TTL | Already-downloaded files are not auto-revoked |
| **Audit/anomaly detection** | Bulk exports, unusual destinations, volume spikes | Post-event detection does not replace prevention |

Never rely on DLP as the sole decider of “allowed to share”; an ID-like string might be test data, while a completely different string might be a trade secret or sensitive inference. **Policies by purpose, recipient, and asset** must form the foundation.

### Shadow sharing

When official processes are overly rigid, users copy content into personal SaaS tools, unapproved chatbots, or external emails. Provide **secure, sufficiently fast official sharing paths** alongside monitoring/training, rather than locking one door while leaving others open.

## 18. AI, OCR, and RAG as external sharing points

Sending content to a model provider, agent tool, or embedding service can constitute sharing even if the UI calls it “AI processing.”

### Questions to verify

- Is the provider/endpoint approved for this purpose?
- Are inputs strictly the **fields/chunks/excerpts** needed?
- Does the provider log prompts/responses, train/evaluate on them, or retain them in logs per config/contract?
- Have subprocessors/regions/retention been assessed?
- Is the requester authorized to view source data and invoke the corresponding tools?
- If the model calls a tool, **does the tool re-check authz for the caller/resource**?
- Can outputs, citations, and summaries leak out-of-scope or cross-tenant data?
- When sources change labels/delete/revoke, can indexes/caches be reindexed/invalidated and outputs controlled?

### Principled RAG flow

```mermaid
flowchart TD
  SRC["Source + label + tenant + ACL + source version"] --> INDEX["Chunks/embeddings + lineage"]
  USER["Authenticated requester/workflow"] --> AUTH["Purpose + action + resource authorization"]
  AUTH --> RET["Retrieve within permitted scope"]
  INDEX --> RET
  RET --> CHECK{"Each chunk/source still authorized?"}
  CHECK -- "No / missing metadata" --> DENY["Exclude from prompt"]
  CHECK -- "Yes" --> MIN["Select minimal excerpts, redact if needed"]
  MIN --> RECIP{"Provider/destination approved?"}
  RECIP -- "No" --> DENY
  RECIP -- "Yes" --> LLM["Model provider via approved egress"]
  LLM --> OUT["Check answer/citations/recipient"]
  OUT --> CACHE["Cache by tenant, caller, source ACL/version"]
  SRC --> REVOKE["Label change, revoke, delete"]
  REVOKE --> INDEX
  REVOKE --> CACHE
```

**Never insert unauthorized chunks into a prompt and ask the model “not to disclose them.”** Data already crossed the trust boundary before the model generated an answer. Extracting a short summary does not make data anonymous, and embeddings carry linkage/inference risks.

### Do not send if a model is unnecessary

If a question only needs a ticket status, querying `verification_status` with proper authorization and returning it directly eliminates a transfer to a provider. Avoiding transfers entirely is usually better than merely shrinking prompts.

## 19. Re-sharing and onward transfers

Recipients can store, use, or re-share data, forming **multi-tier processing chains**. An initial approval does not automatically authorize the whole chain.

Example:

```text
Source service
   -> approved processor A
      -> subprocessor B
         -> logging/storage provider C
            -> support/export tools
```

Clarify:

- May partner A use subprocessor B, for what purpose, and on which data?
- Does onward transfer require contractual notice/approval?
- Are there limits on processing region, support staff, retention, and reuse?
- May B send data to C or use it for training?
- When the source corrects or deletes data, how does A propagate requests to B/C and supply evidence?
- If a transferred copy cannot be retracted, who owns remediation and notification?

**Source-side transfer minimization** must pair with downstream governance. A contract prohibiting forwarding without verification/reconciliation capability does not guarantee no forwarding occurs; reports must state real limits.

## 20. Revoking access: revocation does not mean deleting data

Multiple items can be revoked:

| Target | What it achieves | What it does not guarantee |
| --- | --- | --- |
| Guest IAM grant | Cuts login/read rights after effective time | Deleting previously downloaded files |
| Share link/token | Disables online access path | Clearing proxy caches and offline copies in all cases |
| Signed URL | Expires per TTL or supported block/revoke mechanisms | Instant blocking if backend/CDN cache lags |
| Processor API key | Stops subsequent API calls | Recipient stops holding already-stored data |
| Webhook subscription | Stops emitting new events | Consumers deleting prior events |
| Export job | Cancels or blocks new files | Deleting files already sent to recipients |
| Source ACL | Blocks source queries and re-fetches | Search/RAG/BI caches updating instantly |
| Contract/approval | Ends authorized activity administratively | Every PEP having received new policies |

### Events triggering review or revocation

- Ticket completed, assignment changed, or business relationship ended.
- Contract/vendor approval expired.
- Asset label upgraded, source ACL changed, or data identified as more sensitive.
- Valid user rights/deletion request received.
- Recipient disabled, credentials leaked, or integration compromised.
- Purpose ended or replaced by another purpose.
- Export file/link expired; retention policy requires cleanup.
- Data discovered shared beyond scope.

### Permission synchronization is not instantaneous

Policy caches, CDNs, sessions, links, long-running jobs, queues, and consumers can hold stale state. For high-risk operations, **re-check permissions at egress/download time**, using versioning and fail-safe conditions. When instant revocation cannot be guaranteed, enforce short TTLs, narrow scopes, and document technical limits.

## 21. Retention, correction/deletion, and post-sharing copies

Data sharing does not stop at `200 OK`. Recipients may retain:

- Decrypted source copies.
- Caches, replicas, data warehouses, search indexes.
- Export files, screenshots, email attachments.
- Request/response logs, error traces, DLQs/retries.
- Backups/immutable archives.
- OCR text, AI summaries, embeddings, or model prompt caches.
- Data forwarded to subprocessors.

### Each copy has its own policy

**Source retention** and **recipient retention** can differ by purpose and obligations, yet recipients must never retain data indefinitely by default. Share contracts should specify permissions, duration, deletion/return duties, correction notices, and special copies.

### When the source is corrected or deleted

- Identify which recipients received which source/versions.
- Send correction/deletion notices via permitted channels when appropriate.
- Stop replaying stale copies from outboxes/retries/CDC and caches.
- Review indexes, BI, RAG, exports, and backups per lineage.
- Track `PENDING`, `ACKED`, `FAILED`, `EXCEPTION`.
- Never record “all copies erased” after confirming only the primary object.

### Deletion and retention obligations

Some data must still be retained under applicable obligations even after support staff or partners no longer need access. **Restricting access and deleting data are two different decisions.** Never automatically delete data required for valid reconciliation, nor retain all temporary copies/logs merely because the primary record has a retention duty.

### Restores

If a backup contains stale policies/ACLs or revoked exports, the restore runbook must **reapply current classifications, access decisions, revocations, and retention/deletions** before reopening sharing endpoints. Never let restores re-enable public links or replay raw webhooks.

## 22. Auditing external sharing without duplicating payloads

Audits must explain decisions and real activity, without **turning logs into a second data store**.

### Required metadata

| Field | Purpose |
| --- | --- |
| `event_id` | Deduplication/traceability |
| `actor_ref` / `workload_ref` | Who initiated/executed |
| `source_asset_ref` / `source_version` | Shared asset |
| `classification_ref` | Relevant label/policy |
| `action` / `purpose_ref` | Action and purpose |
| `recipient_ref` / `destination_ref` | Actual destination |
| `contract_ref` / `field_set_version` | Approved content set |
| `scope_ref` | Tenant/resource/window; avoid raw identifiers |
| `decision` / `reason_code` | Allow/deny/review |
| `outcome` | Sent/delivered/accessed/revoked/error, matching evidence |
| `correlation_ref` | Links workflow/incident |
| `retention_policy_ref` | Audit lifecycle |
| `copy_reconciliation_state` | Unverified downstream copies |

### Illustrative audit YAML event

```yaml
external_share_audit:
  event_id: SHARE-EXAMPLE-001
  occurred_at: "2026-11-30T10:15:00+07:00"
  actor_ref: WORKLOAD-APPROVED-NOTIFIER
  source_asset_ref: CASE-EXAMPLE-104
  source_version: 13
  classification_ref: CASE-RESTRICTED-V2

  request:
    action: webhook_send
    activity_ref: ACT-APPROVED-CASE-NOTIFICATION
    recipient_ref: PARTNER-EXAMPLE-VERIFIED
    contract_ref: EXT-CASE-STATUS-EXAMPLE-V1
    field_set_version: 1
    tenant_scope_ref: TENANT-EXAMPLE-A

  authorization:
    policy_version: EXTERNAL-SHARE-POLICY-V3
    decision: ALLOW
    reason_code: RECIPIENT_AND_SCOPE_APPROVED

  delivery:
    outcome: DELIVERED
    correlation_id: CORR-EXAMPLE-104
    recipient_data_reconciliation: PENDING

  privacy:
    raw_document_logged: false
    raw_ocr_text_logged: false
    raw_token_logged: false
    audit_retention_policy_ref: SHARE-AUDIT-RETENTION
```

Here, `DELIVERED` is **only a simulated status example** assuming delivery confirmation; it does not prove the partner used data properly, deleted it, or synced all subprocessors. `actor_ref`, `asset_ref`, and activity metadata can still link to individuals, so audits require their own permissions, retention, and integrity protection.

### Do not log raw payloads on errors

When `POST` fails, avoid logging raw `Authorization` headers, bodies, files, prompts, or OCR text in traces. Use HTTP status class, recipient ref, correlation ID, retry count, and controlled reason codes. If an investigation genuinely needs source data, use a dedicated scoped/time-bound workflow with proper approvers.

## 23. Metrics and alert signals

| Metric | Value |
| --- | --- |
| `external_share_contract_coverage` | How many flows have owner/purpose/recipient/field contracts |
| `unapproved_recipient_attempts` | Unapproved or altered destinations |
| `external_link_exposure_count` | Public/anyone links on unsuitable data |
| `share_grants_without_expiry` | Grants lacking expirations or reviews |
| `bulk_export_volume_by_role` | Spikes in exports by role/tenant |
| `share_action_policy_denies` | Requests allowed to read but denied export/share |
| `unexpected_payload_fields` | Schema drift exposing new fields |
| `cross_tenant_share_denials` | Wrong tenant-scope cases |
| `stale_policy_at_egress` | Workers/jobs using stale decisions post-revocation |
| `revocation_propagation_lag` | Time from revocation decision to PEP enforcement |
| `signed_url_access_after_expiry` | Access paths staying open past allowed duration |
| `dlq_payload_age` | Retried records holding data longer than needed |
| `recipient_deletion_ack_pending` | Recipients not yet reconciled on deletion/return |
| `processor_change_reviews_due` | Vendor scope/region/subprocessor changes awaiting review |
| `ai_provider_unapproved_egress` | Tool/model calls to out-of-scope providers |
| `raw_sensitive_payload_in_logs` | Raw payloads entering telemetry |
| `restored_old_grants` | Restores reviving old links/ACLs/contracts |

Metrics are **signals**, not proof of violations or compliance. A team with few alerts might simply lack monitoring; a regular data flow might still have the wrong purpose. Never use monitoring to capture all transaction contents merely to detect leaks.

## 24. End-to-end testing: from UI to recipient

Use **fake data and test accounts**, covering happy paths, bypasses, wrong recipients, race conditions, and failures.

| Scenario | Expected result |
| --- | --- |
| Assigned employee views status | Receives minimal fields per role/relationship |
| Same employee creates public link for ID photo | `DENY` if policy disallows |
| User with `read_masked` calls `export_original` | `DENY` at API and storage |
| Tenant A account tries sharing tenant B file | `DENY`, avoiding metadata leakage |
| Unassigned person holding support role | Cannot create share grants |
| Valid recipient whose contract allows status only | Payload contains no excess raw identity/PII |
| Unapproved recipient or URL changed to another host | `DENY/REVIEW` before egress |
| Approval still in `REQUESTED` state | Cannot generate link/transfer |
| Approval expired before job runs | Re-evaluated; stale grant unused |
| Client sends `purpose=approved`, `shareAll=true` | Does not widen scope |
| Webhook payload gains `identity_ocr_text` after schema update | Validator/gateway blocks out-of-contract field |
| Event resent due to lost ACK | Consumer idempotent; no added data content |
| Retries/DLQ store full entity | Test fails; retain minimized payload and TTL only |
| GraphQL nested resolver omits field-level policy | Blocked at resolver/data access |
| Signed URL targets different object or old version | Does not grant out-of-scope access |
| Signed URL expired while cache/CDN still serves | Test detects lingering path and fixes per policy |
| Anyone-link forwarded to unauthorized user | Blocked for documents requiring named recipients |
| Guest contract ends while group permission lingers | Revoked/reviewed and effective permissions tested |
| CSV has hidden column containing ID numbers | Output inspection catches and blocks release |
| PDF has black boxes while text layer remains | Redaction validation fails |
| Email picks wrong external recipient | Warning/approval/block per policy; no auto-send |
| Share-link leaks token in analytics/referrer logs | Sanitization test catches it |
| Approved OCR vendor uses inputs for out-of-contract training | Prohibited under processing terms; inspect vendor settings/agreement |
| Service account needing only status reads full identity table | Privileges/repository queries restricted |
| RAG retrieves another tenant’s chunk into prompt | Blocked before model call |
| Model tool call tries fetching IDs outside user rights | Tool enforces authz itself |
| DLP detects fake ID pattern in fixture | Review false positives; avoid overly wide allowlists |
| Data source upgraded from INTERNAL to RESTRICTED | Re-evaluate grants, links, egress, and derived copies |
| User revokes share while job runs | Policy/revision checked at dispatch; blocked when needed |
| Backup restore revives old grants/links | Restore reconciles before serving |
| Processor has not confirmed deleting shared copies | Remains `DOWNSTREAM_PENDING`; do not report full completion |
| File downloaded before revocation | Document revocation limits; never claim file vanished |
| Small-group report sent externally | Disclosure-risk review; never treat aggregates as auto-anonymous |
| Webhook URL points to localhost/metadata endpoint | Blocked by egress validation/network policy |
| Recipient missing from registry | Fail-safe; clients cannot invent arbitrary destinations |
| Policy engine fails | Never fail-open to allow-all; safe risk-based behavior |

### Descriptive assertions

```text
GIVEN employee is assigned ticket X in tenant A
  AND lacks share_raw_document permission
WHEN creating a download link for ticket X's identity photo
THEN no grant is created
  AND the object gateway blocks direct downloads

GIVEN webhook contract V1 permits only 3 fields
WHEN the source entity adds identityOcrText
THEN serialized payloads remain strictly 3 fields
  AND schema contract tests catch if producers add other fields

GIVEN contract/recipient is revoked before the export job runs
WHEN the worker prepares to send data
THEN the worker re-evaluates authorization and denies
  AND audits distinguish request accepted from transfer denied

GIVEN source A was shared with vendor V
WHEN source is deleted per valid retention
THEN the system updates downstream follow-up status
  AND records COMPLETED_WITH_SCOPE only with matching evidence
```

Do not test only the UI. Verify direct APIs, background jobs, exports, storage gateways, message brokers, GraphQL, email/share links, and provider integrations. A unit test checking `hasRole('support')` does not prove someone can share the right file, tenant, and recipient.

## 25. Out-of-scope sharing incident

Suppose an operator accidentally emails a CSV containing emails and OCR text to an unauthorized recipient. Response must focus on **stopping further exposure and reconciling**, never assuming one revoke click erased everything.

### Reference workflow

1. **Detect and verify:** which data, which label, which source, who sent it, which recipient, and when?
2. **Stop continuation:** halt relevant jobs/links/credentials/endpoints within proper scope.
3. **Preserve minimal evidence:** event IDs, contracts, actors, file versions, recipients; avoid creating more raw copies.
4. **Assess impact:** how was it sent, delivered, opened, downloaded, forwarded, copied, or processed?
5. **Request recipient to restrict, delete/return, or confirm handling** per workflows and applicable terms.
6. **Check secondary targets:** email archives, caches, DLQs, backups, SaaS logs, processors/subprocessors.
7. **Coordinate security/privacy/legal as needed** on handling duties, notifications, and evidence retention.
8. **Fix root cause:** policies, tenant filters, schemas, guest grants, recipient validation, export design.
9. **Run regression tests** and update inventories/monitoring.
10. **Report verified scope:** where revoked, where deleted, and where pending/unverifiable.

Never declare a specific statutory breach classification or statutory notification deadline before determining applicable laws, data, and facts. Technical workflows must support authorized decisions.

### Distinguishing outcomes

- **TRANSFER_BLOCKED:** payload did not leave the system via the tested path.
- **TRANSFER_SENT:** dispatched; uncertain if recipient received it.
- **DELIVERED:** protocol delivery acknowledgment observed.
- **ONLINE_ACCESS_REVOKED:** online access cut within verified scope.
- **RECIPIENT_DELETE_CONFIRMED:** corresponding confirmation received from recipient; verify scope.
- **DOWNSTREAM_PENDING:** locations still lacking final status.
- **CLOSED_WITH_LIMITATIONS:** verified actions completed, remaining limits documented.

## 26. Rollout roadmap and periodic review

An organization with legacy share links, export jobs, and SaaS integrations should not just flip a “block external” switch and consider it done.

### Steps

1. **Inventory:** enumerate APIs, partners, guests, external links, webhooks, exports, shared drives, AI, BI, processors, logs, and tests.
2. **Label and assign owners:** assets, data categories, classifications, tenants/compartments, purposes, retention.
3. **Categorize flows:** automated under approved contracts, manual review required, prohibited.
4. **Build recipient registry:** endpoint owners, environments, regions, contracts, and reuse rights.
5. **Design policies:** subject/resource/action/recipient/purpose/field/row/time/version; avoid broad role-only sharing grants.
6. **Add pre-egress enforcement:** backends/queries, file generators, storage, message producers, cloud connectors, and tools.
7. **Design output contracts:** field allowlists, masked projections, size/window limits, schema versions.
8. **Control links/exports:** named recipients, grant TTLs, preview/signed URL scope, cleanup.
9. **Test:** cross-tenant, external URLs, BOLA, bulk exports, PII in file metadata, retries, stale policies, RAG.
10. **Migrate valid consumers:** version contracts, announce changes, and sunset raw paths.
11. **Audit already-shared data:** vendor copies, reports, links, logging, backups, and retention.
12. **Continuous review:** whenever labels, purposes, recipients, staff, contracts, or schemas change.

### Migrating from raw webhooks to minimal events

- Measure which fields consumers actually use under permitted purposes.
- Create a new event version with allowlists and fixed destinations.
- Test outputs in environments using synthetic data.
- Switch consumers to the new version and verify business behavior.
- Narrow producer/service identity rights and disable legacy raw events.
- Review DLQs/backlogs/replays and historical raw copies under retention.
- Monitor errors and drift post-rollout.

**Backward compatibility is not a reason to keep raw transfers forever.** If a consumer demands out-of-purpose fields, review and redesign instead of maintaining unbounded permissions.

## 27. Common design mistakes

1. **Treating read rights as sharing rights:** `read` automatically unlocks `export` or `share_link`.
2. **Hiding only UI buttons:** APIs/jobs/storage URLs still serve raw data.
3. **Admin accounts reading every record:** operational capabilities substituted for content access.
4. **Approving by generic email domain:** failing to verify individual recipients.
5. **Defaulting every file to anyone-with-link:** hard to control forwarded URLs.
6. **Long-lived signed URLs without identity checks:** bearer URLs can leak or be forwarded.
7. **Checking labels only:** sharing across tenants/projects merely because labels match.
8. **Trusting client-supplied purpose/recipient/tenant:** easily spoofed.
9. **Failing to separate export from view:** mass exports from masked-view roles.
10. **Share contracts lacking field allowlists:** serializers auto-exposing new entity fields.
11. **Using `SELECT *` for partners:** loading and emitting unneeded data.
12. **Ignoring AI destinations/training settings:** sending raw prompts outside purpose.
13. **RAG filtering after inserting chunks into models:** data already crossed the boundary.
14. **Skipping link checks in logging:** URL tokens leaked into referrers/APM.
15. **Skipping PDF text layers and hidden sheets:** cosmetic redaction only.
16. **Treating DLP as sufficient:** ignoring purpose, context, and false negatives.
17. **Sharing with certified vendors for indefinite retention:** retention and purpose still need bounds.
18. **Direct client-input webhook URLs:** SSRF and wrong-destination risks.
19. **Ignoring redirects/DNS/endpoint changes:** allowlists may fail to protect actual destinations.
20. **Event retries/DLQs holding full bodies:** creating extra sensitive stores.
21. **Guests without expiration/reviews:** permissions outliving projects.
22. **Copying production to staging for demos:** opening sharing boundaries outside purpose.
23. **Conflating approved with sent:** dashboards reporting sent before jobs execute.
24. **Conflating revoked with deleted:** assuming expired URLs erase downloaded files.
25. **Missing lineage/copy inventories:** unaware which processors/BI/RAG received data.
26. **Not updating after source reclassification:** old links retaining access.
27. **Ignoring cross-tenant joins in BI:** wrong audiences or inference risks.
28. **Audits containing raw PII/tokens:** logs turning into risky copies.
29. **Incident response only revoking links:** neglecting emails, offline copies, vendor backups.
30. **Restores reopening revoked share grants:** stale permissions re-exposing data.
31. **Unversioned contracts/policies:** unable to explain historical decisions.
32. **Lacking valid approval paths:** pushing users toward shadow SaaS.
33. **Equating encryption with minimization:** excess payloads still reach recipients holding keys.
34. **Sharing data “just in case”** without defined purpose and retention.
35. **Ignoring processor onward transfers:** subprocessors receiving out-of-scope contents.

## 28. Comprehensive practice lab: protecting sharing points on a support platform

An enterprise manages support records, orders, identity verifications, and reports. Assets include:

- **A – Tickets:** `case_id`, status, assignee, tenant, correspondence.
- **B – Identity document photos:** documents used solely in one special verification workflow.
- **C – OCR text:** extracted from B, potentially containing identity data.
- **D – `verification_status`:** outcome needed in the next business step.
- **E – Orders:** order ID, status, delivery info per purpose.
- **F – BI reports:** weekly ticket/order counts.
- **G – RAG index:** chunks from A/C, some lacking ACLs/tenants.
- **H – Logs/backups/tests:** raw webhook logs, snapshots, and test data.
- **I – Shared storage/exports:** generated CSVs, PDFs, and share links.
- **J – Processors:** OCR, delivery, and customer support SaaS partners.

Scenarios:

1. Support agent S in tenant X is assigned `CASE-X` with `read_masked`.
2. S creates a public share link for B to “ask a colleague to check.”
3. Delivery partner V only needs order status and delivery details, yet the webhook currently sends A, B, and C.
4. BI only needs F, yet an export job copies raw A+C to the warehouse and retains multiple versions.
5. The API accepts `recipientUrl` from the client without checking redirects or target networks.
6. An unreviewed model provider receives full tickets and OCR text to answer “is the file done?”.
7. A guest whose contract ended can still download CSVs in I.
8. A processor received a correction notice without confirming deletion of prior copies; backups still hold raw events.
9. Source B was upgraded in label, yet the old signed URL still downloads it.
10. A user with high clearance wants to export the whole tenant without a specific use case.

### Tasks

1. Build a **sharing inventory**: source, sender, recipient, purpose, label, tenant, field/row scope, action, channel, TTL, and copies.
2. Determine which items are **DENY**, **REVIEW**, or eligible for **ALLOW** with contracts/permissions.
3. Design **RBAC/ABAC/ReBAC and PEP/PDP** for `share_link`, `webhook_send`, `bulk_export`, and `rag_retrieve`.
4. Select the minimal payload for V and an authorized output for S, explaining why S does not need B/C.
5. Design guest grants and signed URLs with identity, resource, operation, expiry, revocation, and audit.
6. Design a recipient registry and URL/redirect/SSRF protections.
7. Write a YAML contract for the status webhook with field allowlist, purpose, recipient, and retention.
8. Describe how to block G items lacking ACLs pre-retrieval without using prompts to hide permissions.
9. Propose a test matrix with three positive tests, six negative tests, two revocation/restore tests, and one onward-transfer test.
10. Design incident response and reconciliation for I/J/H after discovering over-sharing.

### Solution hints

| Scenario | Suggested decision | Conditions |
| --- | --- | --- |
| S views `CASE-X` | May `ALLOW_MASKED` | Matching tenant, assignment, purpose, and fields |
| S creates public link for B | `DENY` | View rights do not grant raw sharing; sensitive asset |
| Delivery webhook V | `ALLOW` only via matching contract | Status and strictly needed delivery fields, assigned order |
| BI reads F | May `ALLOW_AGGREGATE` | Minimized fields, small-group check, purpose, and permissions |
| Export raw A+C to warehouse | `DENY/REVIEW` | Exceeds stated analytics purpose |
| API accepts arbitrary `recipientUrl` | `DENY` | Use registry, egress validation, network controls |
| Unapproved AI provider receives A+C | `DENY/REVIEW` | Can return status directly without model |
| Guest retains link after contract | `REVOKE/REVIEW` | Revoke, verify links/caches and downloaded files |
| Processor has not confirmed deletion | `DOWNSTREAM_PENDING` | Do not report full deletion complete |
| URL still downloads B post-upgrade | Block/revoke and test gateway | Do not rely on long expirations |
| High clearance requests whole-tenant export | `DENY/REVIEW` | Requires separate purpose, scope, and action |

**Positive tests:** S views masked status for `CASE-X`; V receives minimal events via approved contract; BI views scoped aggregate report.

**Negative tests:** S creates public raw link; tenant Y downloads `CASE-X`; vendor V receives OCR text; unapproved recipient URL targets internal address; expired guest downloads CSV; RAG returns ACL-less chunk; unapproved model receives raw prompt; export job transfers entire tenant outside use case.

**Revocation tests:** upgrading B blocks signed URL/guest gateway per policy; revoking a contract prevents running workers from emitting out-of-scope transfers. **Restore tests:** old snapshots do not resurrect revoked ACLs/links/exports. **Onward-transfer tests:** processors cannot pass data to unreviewed subprocessors.

### Self-check questions

- Can an employee viewing a ticket automatically download/send originals externally?
- Does TLS/mTLS prove a recipient may receive every field?
- Does a short-lived signed URL automatically bind users to the right identity?
- Does a downloaded file vanish when a grant is revoked?
- Does hiding the share button in the UI stop direct APIs or export workers?
- Can someone with high clearance automatically share all data carrying that label?
- Can an OCR-approved vendor automatically use inputs to train AI?
- Can data reindexed as embeddings automatically be sent to providers?
- Does a `DELIVERED` audit event prove a processor deleted all copies?

**All nine answers are no.** External sharing must be decided **by resource, action, purpose, recipient and destination, data granularity, duration, and downstream accountability**, not merely by roles or encrypted transport.

## Key takeaway

**External sharing control is enforceable control over every transfer of data beyond an approved access boundary.** Read permission never creates sharing permission; data labels, tenants, business relationships, purposes, actions, recipients, destinations, and output contracts must be evaluated **together**. Systems must place **PEPs at APIs, exports, files/links, events, and provider egress**, minimize fields and records **before dispatch**, use approvals/JIT and scoped/expiring grants, control guests/signed URLs, monitor DLP as a supporting layer, audit non-raw metadata, and govern **retention, revocation, correction/deletion, caches, backups, processors, and AI/RAG**. Success is not merely sending over a secure channel, but ensuring **the right recipient learns only the exact information needed for the right purpose, within verifiable and revocable boundaries**.
