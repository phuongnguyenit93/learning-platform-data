# Data Egress Points

## Learning Objectives

After this lesson, learners can:

- Define a **data egress point / data output point** on a data flow map and distinguish egress points from sources, destinations, transmission channels, collection points, and copies.
- Identify egress points across APIs, UIs, emails, webhooks, downloads, analytics data, logs, backups, test systems, third-party services, and AI applications.
- Build an inspectable **data map**: which data leaves which boundary, for what purpose, under which permissions, to whom, where, and how long it persists.
- Design control layers based on classification, purpose limitation, minimization, masking/redaction, export approval, and revocation capability.
- Test detection, blocking, monitoring, and remediation of egress points lacking owners, lacking labels, or arising outside approved flows.

This lesson belongs to the **Data map** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's goal is to build data classification and minimization policies across the entire lifecycle: from inventorying, labeling, and defining purposes to controlling sharing, protecting logs, copies, and test data, retention, and data deletion. Mapping **egress points** connects those requirements to where data is actually used or transferred out.

## 1. What Is a Data Egress Point?

A **data egress point** is a logical or physical location where a data flow **leaves the managed scope** to reach another user, system, data store, trust domain, or receiving organization. An egress point can sit at an API returning responses, a file download button, an event queue, an ETL task, a webhook sent to a partner, or a log collector.

Not every egress point represents sending data to the Internet, and not every export action is unauthorized. An internal service sending records containing customer info to a monitoring system with broader access rights also creates a **boundary needing control**. Conversely, sending data to a processor under contract and within purpose can be a valid flow yet still needs documenting, data minimization, and protection.

An egress point on the data map should answer all six questions:

1. **What** is exported: data categories, fields, unstructured content, sensitivity labels, and derived data?
2. **From where**: which source system, table, object, document, tenant, or workload?
3. **Through where**: API endpoint, UI, event, batch job, SDK, email, object URL, log channel...?
4. **To whom and where**: which recipient, application, vendor/processor/subprocessor, environment, or processing region?
5. **Why and under what authority**: approved purpose, action, role, record relationship, conditions, and approvals?
6. **What happens afterward**: is a copy stored, indexed, logged, forwarded, and how are retention and deletion handled?

### Distinguishing Concepts in a Data Map

| Concept | Answers Question | Example |
| --- | --- | --- |
| **Data source** | Which asset does the data originate from? | Orders database, attachment store |
| **Egress point** | Which point executes moving data across a boundary? | `GET /reports/export`, webhook `order.updated` |
| **Transmission channel** | By what mechanism does data travel? | HTTPS, event queue, email, SFTP, downloaded file |
| **Destination / recipient** | Who or which system receives? | User browser, shipping partner, BI warehouse |
| **Trust boundary** | Where do permissions, managing entity, or protection conditions change? | From application to vendor SaaS |
| **Copy / derived data** | After reaching destination, in what form does data persist? | CSV, cache, OCR output, log, backup, chunk |
| **Ingress point** | Where does a system receive data from? | Callback-receiving API, file upload; it is input to the receiving system |

A connection typically has an **egress point on the sending side** and an **ingress point on the receiving side**. Both sides must be recorded consistently, though they may belong to different governance teams, privilege labels, and systems.

## 2. Why Map Egress Points on the Data Map?

Inventory tells you **which data assets exist**. Data maps add **paths and changes in control scope**. Knowing only "there is a `customers` table" or "there is an email provider" does not tell an organization which customer fields are being sent to the provider and whether copies are written to logs.

Mapping egress points can reveal issues such as:

- An API providing more data than the UI needs, such as returning birth date and ID number even though the screen shows only status.
- An `export CSV` operation pulling data from all tenants, even though the caller is only permitted to view one subset of customers.
- An analytics platform automatically receiving personal data in URLs, event properties, or SDK metadata.
- An error task logging raw requests/responses, cookies, or tokens to a logging system operated by another party.
- An AI assistant receiving prompts containing sensitive documents and sending information to services or logs outside the approved scope.
- A backup job or test tool creating copies in a cloud account, data region, or retention policy different from the source system.
- A path issuing direct object access URLs bypassing data export controls at the API.

Egress points become especially critical for data labeled `CONFIDENTIAL` or `RESTRICTED`: permission to read data in the source system **does not automatically** grant permission to download originals, send externally, or copy into test environments.

## 3. Common Categories of Egress Points

| Egress Category | Concrete Examples | Nature of Risk | Data/Controls to Record |
| --- | --- | --- | --- |
| **User interfaces** | Detail screens, image viewers, PDF preview, print, copy | Screen exposure, browser cache, hidden content | Permitted subjects, masking, field-level permissions, session |
| **Synchronous APIs** | REST/GraphQL responses, attachment download endpoints | Extra returned fields, IDOR/BOLA, wrong tenant, missing action authz | Returned schema, fields, resource owner, authz, rate limit |
| **File exports** | CSV, Excel, PDF, ZIP, report download | Large data volume, persists outside system after download | Filter scope, export permissions, volume limits, auditing |
| **URL sharing** | Presigned URLs, public links, share links | Forwarded URLs, overly long expiration, lack of revocation | TTL, recipients, scope, permission status, data categories |
| **Webhooks and events** | `customer.updated`, `order.shipped` | Events with excess payloads, unverified destinations, retries saving copies | Event schema, consumers, signature/auth, dead-letter queues |
| **Batch/ETL/CDC** | Data warehouse sync, object storage, SFTP | High-volume transfer, changed data, hidden schedules | Job owner, datasets, filter conditions, region, copies |
| **Email, chat, notices** | Sending invoices, reports, attachments to partners | Wrong recipient, forwarding, copies kept in mailboxes | Recipients, templates, attachment policies, purpose |
| **SDKs and telemetry** | Analytics, monitoring, crash reporters | URLs/queries/bodies containing unexpected identifiers/secrets | Property allowlists, sanitization, log policies |
| **AI/OCR/ASR services** | Prompts, scanned images, transcripts, embedding APIs | Sensitive content reaching providers, derived results, logs | Purpose, minimal data, usage/retention conditions |
| **Backup, restore, DR** | Cross-region copies, snapshots, downloadable backup packages | Permissions or storage regions differing from source, retained longer than needed | Backup policy, restore rights, encryption, deletion |
| **Test/staging/support** | Data seeding, dumps, vendor support access | Production data in less-controlled environments | Synthetic data, pseudonymization, access permissions |
| **Human sharing** | Screenshots, copy/paste, manual file sending | Hard to revoke and track after leaving system | Acceptable use policy, export limits, training, and monitoring |

A system can have **multiple egress points for the same asset**. For instance, an identity document can pass through a download endpoint, OCR, support tools, preview caches, audit logs, and backup packages; controlling only one of those paths is insufficient.

## 4. Trust Boundaries: How to Determine If an Egress Point Needs Separate Control

Divide the data map into zones with different administrators, recipients, access permissions, and protection commitments:

- **User devices and sessions** versus server-side applications.
- **Transactional applications** versus analytics, monitoring, or backup storage systems.
- **Tenant A** versus **Tenant B**, even on the same physical system.
- **Production environment** versus staging/test, developer accounts, or personal machines.
- **Enterprise** versus processors, subprocessors, independent partners, and customers.
- **Approved storage/processing regions** versus other regions or governing entities.

A change in boundary may require a **separate policy decision**, even when transferring data over an encrypted internal connection. Encryption protects transit yet does not resolve whether the recipient **is permitted to receive that data** or how long it may store it.

### Illustrative Data Flow Diagram

```mermaid
flowchart LR
  U["Customer"] -->|Upload| API["Support Portal"]
  API --> STORE["Ticket and Attachment Store"]
  STORE -->|1. Response / preview| AG["Support Staff"]
  STORE -->|2. OCR request| OCR["External OCR Service"]
  OCR -->|Return text| STORE
  STORE -->|3. Event status| PARTNER["Relevant Partner"]
  STORE -->|4. Telemetry| LOG["Monitoring Platform"]
  STORE -->|5. Backup| BAK["Backup Storage"]
  STORE -->|6. Export| REP["Internal Reports"]
  STORE -->|7. Retrieval| RAG["Search Index / AI"]
  style STORE fill:#e7f0ff,stroke:#64748b
```

Paths 1–7 are **distinct egress points** to inventory, even though they read from one source. Each path has different recipients, purposes, minimal data, and retention durations. A path feeding OCR may be valid for document verification yet invalid for model training. A path sending events to a partner may need only processing status without attachment contents.

## 5. Process for Identifying and Mapping Egress Points

### Step 1 — Identify Systems, Source Data, and Scope

Start from a business flow, such as "receiving support requests", "shipping", "generating reports", or "incident recovery". List inventoried data assets: tables, collections, files, emails, object storage, tickets, chat systems, telemetry, backup stores, search indices, and derived data.

For each asset, record owner, protection custodian, tenant, data categories, and **classification label** per organizational policy. If unclassified, mark pending review; never assign a low label merely because tools did not detect sensitive content.

### Step 2 — Find Paths That Can Export Data

Walk through actual behavior rather than just network port lists:

1. **Users:** screens, export menus, APIs, share links, downloads, print, previews.
2. **Applications:** webhooks, events, queues, HTTP clients, emails, analytics SDKs, AI service calls, temp files, batches.
3. **Infrastructure:** object replication, backups, snapshots, monitoring, error reporting, CI/CD, and ops support systems.
4. **Third-party integrations:** partners, processors/subprocessors, support tools, automated or manual connections.

Reconcile architecture descriptions against running configs: API routes, subscription lists, job schedules, bucket ACLs, email templates, integration connectors, log configs, operational procedures, and vendor lists. There is no need to access real personal data to inventory; prefer metadata, contracts, schemas, and synthetic samples.

### Step 3 — Identify What Data Actually Leaves

For each path, record detailed **fields and content groups** rather than just table names. For example, an API returns:

```json
{
  "case_id": "CASE-123",
  "status": "VERIFIED",
  "customer_name": "Sample User",
  "identity_number": "[FAKE-ID-FOR-TEST]"
}
```

If the UI only needs `case_id` and `status`, exporting `customer_name` and `identity_number` is a sign of collection/sharing **beyond the response's purpose**, even though the info remains inside JSON unseen by the user.

For PDFs/images/emails, examine text layers, attachments, metadata, thumbnails, comments, and OCR data. For events, inspect payloads and headers; for logs, inspect URLs, query parameters, exception messages, and context/tracing attributes.

### Step 4 — Attach Purpose, Recipients, and Permissions

Identify the **approved purpose** of the export and valid recipients. A purpose may permit sending minimal data to a shipping partner while forbidding sending the same data to marketing. A role name like `admin` does not automatically legitimize every export operation.

Bind access decisions to subject, resource, action, context, and purpose. For automated flows, service/batch accounts must also have independent identities and permissions. For processors/subprocessors, specify actual recipients and processing instruction limits; do not treat every vendor as a processor if they decide their own purposes.

### Step 5 — Mark Boundaries and Post-Export Outcomes

Indicate changing boundaries: company → vendor, production → staging, server → client, tenant → tenant, source system → logs. Record transmission channel, intended processing locations, and **new assets at the destination**: downloaded CSVs, SaaS copies, logs, OCR outputs, indices, caches, backup files.

Each derived asset must be reviewed for labels, permissions, retention, and deletion. Summaries are not automatically less sensitive than originals; embeddings do not automatically become anonymous data; on-screen masking does not protect raw originals already sent intact via API.

### Step 6 — Reconcile Policies and Record Controls

Choose suitable handling: strip excess data, mask/redact at source, restrict roles and scopes, restrict recipients, require separate approval for file exports, block direct object access, filter events, configure logs, or completely block unauthorized flows.

Record status `DISCOVERED`, `REVIEW_REQUIRED`, `APPROVED`, `DISABLED`, or equivalent for assessing the **egress point**. This is a governance status, **not a data classification tier**. Avoid equating "diagrammed" with "controlled."

## 6. Egress Point Record Template in the Data Map

A record must be specific enough for others to locate the exact flow in code, configuration, or operational systems:

| Info Group | Proposed Fields | Example |
| --- | --- | --- |
| Identification | `egress_id`, `name`, `owner`, `environment` | `EG-CASE-EXPORT-01`, production |
| Source | `source_system`, `source_asset`, `source_owner`, `tenant_scope` | Ticket service, attachment store |
| Trigger | `trigger`, `frequency`, `request_action` | User downloads, per request |
| Channel and boundary | `channel`, `endpoint_or_job`, `trust_boundary` | HTTPS, `POST /cases/{id}/export`, server → client |
| Recipient | `destination`, `recipient_type`, `processor_id`, `region` | Staff browser; if vendor, record recipient |
| Data | `data_categories`, `fields`, `classification`, `derived_assets` | Status, customer name; `CONFIDENTIAL` |
| Processing basis | `purpose`, `allowed_actions`, `approval_ref` | Handle request, view masked copy |
| Protection | `authz_policy`, `transformations`, `transport_security`, `rate_or_volume_limit` | Scoped by ticket, redaction |
| Lifecycle | `destination_retention_ref`, `copies`, `deletion_path` | Export copy storage rules; backup limits |
| Verification | `review_status`, `last_verified`, `evidence_ref`, `risk_owner` | Approved with testcases/evidence |

The hypothetical YAML example below is only an **illustrative schema**; field names are not standard configs of any specific security product:

```yaml
egress_id: EG-SUPPORT-ID-001
name: support-identity-export
owner_team: support-platform
environment: production
source:
  system: ticket-service
  asset: identity-attachment
  tenant_scope: ticket-tenant
data:
  categories:
    - identity_document_image
    - extracted_identity_text
  classification: RESTRICTED
  subject_type: customer
channel:
  type: https_download
  endpoint: "POST /cases/{caseId}/identity/export"
  boundary: "service-to-authorized-user-device"
destination:
  type: authorized_user
  organization_scope: internal
purpose: identity_verification
authorized_action: export_original
requirements:
  authenticated: true
  matching_tenant: true
  assigned_case: true
  role: authorized_identity_reviewer
  mfa_verified: true
  approval_required: true
transformation:
  output_variant: original_only_when_approved
  default_view: masked
controls:
  direct_object_access: deny
  audit_metadata_only: true
  link_expires: "short_lived_per_policy"
  encrypt_in_transit: true
retention:
  export_policy_ref: support-export-retention
  source_policy_ref: support-identity-retention
review:
  status: REVIEW_REQUIRED
  evidence_ref: "security-review/EG-SUPPORT-ID-001"
```

The `REVIEW_REQUIRED` value is intentional: the sample record does not yet prove the system truly meets export conditions. Do not infer that `link_expires: short_lived_per_policy` is already enforced, nor infer a specific retention period from the policy name. During implementation, reconcile configurations, sanitized logs, permission tests, and owner confirmation.

## 7. Building an Egress Matrix by Data Label

Suppose an organization uses four example labels: `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED`. Specific assignment and permissions must follow approved policy.

| Action / Egress Path | `PUBLIC` | `INTERNAL` | `CONFIDENTIAL` | `RESTRICTED` |
| --- | --- | --- | --- | --- |
| Display in UI | Copy approved for release | Authenticated with job permissions | Assigned personnel, consider masking | Masked by default, strict control over originals |
| Send via internal API | Control schema and integrity | Exact service scope | Minimal fields, resource-based permissions | Verify purpose and dedicated service permissions |
| Export CSV/PDF/ZIP | Only released data | Restrict exporter scope | Separate export right, volume monitoring | Approved exceptions only, control recipients |
| Send to vendor/processor | Exact copy and purpose | Appropriate recipient due diligence | Assess contract, labels, processing region, retention | Explicitly verify scope, purpose, security, and higher conditions |
| Logs/monitoring | Avoid excess data | Do not auto-log full payloads | Strip unnecessary content/identifiers | Never log secrets or raw documents |
| External AI/OCR/ASR | Per approved purpose | Check service provision terms | Minimize data, assess usage and retention | Special policy-governed flow, only truly needed data |
| Backups/test | Per operational needs | Access control and retention | Protected backups; test uses synthetic data | Control restores, prefer synthetic for test |

**This is a reference table for asking questions, not a default policy applied to all systems.** One organization may completely forbid exporting `RESTRICTED` externally; another may permit it under special procedures. The label tier is only one input alongside role, tenant, work relationship, action, purpose, destination, and context.

When multiple sensitivity levels coexist in the same document/package, protect **the entire package** appropriately for the highest-sensitivity content the recipient will see. To share a lower-sensitivity version, create a copy with excess content genuinely removed, inspect hidden data layers, and assign an independent label/permission to the **exported copy**; do not downgrade the original copy.

## 8. Where to Place Controls Along the Egress Path?

A reliable design places checks **before bytes of data cross the boundary**, while having controls at destination when needed:

```mermaid
flowchart TD
  R["Export request / event / batch"] --> ID["Authenticate subject and recipient"]
  ID --> RES["Identify source, tenant, label, and purpose"]
  RES --> POL{"Does policy allow channel, action, destination, data?"}
  POL -- "No or missing info" --> DENY["Deny / require review"]
  POL -- "Yes" --> MIN["Minimize fields and content per purpose"]
  MIN --> MASK["Masking / redaction / tokenization if needed"]
  MASK --> VAL["Verify final payload, scope, and volume limit"]
  VAL --> E["Managed egress point"]
  E --> DEST["Authorized destination"]
  E --> AUD["Minimal audit, avoid sensitive payloads"]
  DEST --> RET["Retention / permissions / deletion of derived data"]
```

Note the distinctions:

- **Authentication** confirms the actor; **authorization** determines whether that actor may export this resource via this action. Successful login is not enough.
- **Data minimization** removes unneeded fields. **Masking** obscures values on display; **redaction** strips content from the export if needed. If the system sends all data to a recipient and only masks it on their UI, the egress boundary has already been crossed with intact source data.
- **Encryption in transit** reduces eavesdropping risk on the wire yet does not legitimize sending to the wrong person, wrong purpose, or retaining too long.
- **DLP/content inspection** can detect sensitive indicators yet still has false positives/false negatives. OCR errors, unparseable PDFs, or missing metadata must lead to additional inspection rather than automatically permitting low-tier export.
- **Rate limits/quotas** help curb bulk downloads yet do not replace authorization. One unauthorized request pulling one wrong record is still a problem.
- **Audit** records who, when, which asset, which action, policy version, decision, and channel; never record verbatim secrets or profiles in logs.

### Enforcement Points in Architecture

At APIs and downloads, place the **Policy Enforcement Point (PEP)** in the layer actually serving content, checking decisions against policies and attributes from trusted sources. On message buses, control producers, schemas, topics/consumers, while filtering payloads right before publishing. In batch jobs, control service account rights, destination lists, and dataset filters. In object storage, block direct access bypassing APIs; signed URLs must have appropriate scope and expiration, never treating URLs as permanent permissions.

Never trust client-claimed `classification`, `tenant_id`, `purpose`, or `approved=true`. Attributes governing authorization must be fetched or verified from authoritative sources: IAM, classification catalogs, approval workflows, custodian records, and live resources.

### Illustrative Pseudocode at the Egress Gateway

```python
# Illustrative pseudocode, not a production implementation.
def prepare_egress(request, identity, resource, policy):
    if not identity.authenticated:
        return deny("UNAUTHENTICATED")

    # Labels, owner, and tenant are loaded from trusted data sources.
    labels = catalog.get_classification(resource.id)
    if labels is None or labels.review_pending:
        return deny("CLASSIFICATION_REQUIRED")

    if not access_control.permit(
        subject=identity,
        resource=resource,
        action=request.action,
        purpose=request.workflow_purpose,
        destination=request.destination_id,
    ):
        return deny("EGRESS_NOT_AUTHORIZED")

    allowed_fields = policy.fields_for(
        resource=resource,
        action=request.action,
        destination=request.destination_id,
    )
    payload = select_fields(resource, allowed_fields)
    payload = apply_redaction_or_masking(payload, policy)

    if not validate_payload_and_scope(payload, request, policy):
        return deny("PAYLOAD_POLICY_VIOLATION")

    audit.record(
        actor_id=identity.id,
        resource_id=resource.id,
        action=request.action,
        destination_id=request.destination_id,
        policy_version=policy.version,
        result="ALLOW",
        # Do not write payload into audit.
    )
    return send_to_approved_destination(payload, request.destination_id)
```

The flow above only outlines control ordering. Real systems must handle relationship/account-based authorization, label changes between check and send (TOCTOU), retries, idempotency, large streamed data, separate export approvals, audit system error handling, and permission revocation.

## 9. End-to-End Example: Data Egress in Customer Support Workflows

A company lets customers submit tickets to modify contracts. A ticket has a request ID, processing status, and sometimes identity document images. Example labels: ticket status is `INTERNAL`, unpublished contracts are `CONFIDENTIAL`, identity document images are `RESTRICTED`. The system involves support staff, identity approvers, an OCR provider, and a partner receiving processing results.

### Proposed Egress Point Map

| Egress Point | Data Actually Needed | Destination | Controls and Retention |
| --- | --- | --- | --- |
| `EG-01`: ticket view UI | Ticket ID, status, info needed for task | Assigned staff | Tenant/case checks, mask ID fields, no raw export |
| `EG-02`: OCR request | Only document page/region needing OCR when purpose permits | Approved OCR service | Confirm processor, processing location, purpose, input/output retention/deletion |
| `EG-03`: verification result API | Request ID, needed result or status | Authorized partner | Do not send images, OCR text, or full ticket |
| `EG-04`: logs/traces | Pseudonymous request ID, error code, timestamp, decision result | Monitoring | Do not log images, ID numbers, tokens; retention per log policy |
| `EG-05`: original export | Original identity file | Authorized reviewer | Separate `export_original` right, MFA/approval if policy requires |
| `EG-06`: internal reports | Case counts by status, aggregated data | BI Warehouse | Prefer aggregated stats, limit re-identification capability |
| `EG-07`: backup | Assets needed for recovery | Controlled backup store | Encryption, restore rights, region, retention, and related deletion workflow |

In `EG-03`, the partner needs to know whether the request is verified. There is no business reason for them to receive the identity image, so the egress gateway must construct a response containing **only minimal data**. If the recipient needs additional info, re-evaluate purpose and permissions before expanding the payload.

An illustrative response:

```json
{
  "case_id": "CASE-123",
  "identity_verification_status": "VERIFIED"
}
```

Never accidentally include the full `customer` object and hope the partner "only uses two fields." Field selection must occur **before the egress point**.

### Failure Scenarios to Detect

- Staff can view only masked data yet another export endpoint allows fetching the original file: **missing action-level authorization**.
- OCR system is approved yet request logs contain base64 of the full image: **spawning a second egress point** to monitoring.
- A file download path returns a long-lived forwardable URL: **egress point capable of out-of-scope sharing**.
- Partner receives events containing the full `customer` object: **excess data in schema contract**.
- Staff leaves assignment yet previously issued download links remain active: **missing permission revocation or usage-time binding**.
- Ticket deleted yet OCR copies, caches, backups, and exported reports still persist: **missing derived-data/lifecycle map**.

## 10. Inventorying and Verifying Real Egress Points

Data maps easily grow stale as code and integrations evolve. Combine **design surveys** with **operational evidence**, avoiding inferring from only one side.

### Useful Evidence Sources

| Source | Can Detect | Limitations |
| --- | --- | --- |
| API catalogs, routes, OpenAPI/GraphQL schemas | Read, download, export endpoints, contractually returned data | Schemas do not guarantee actual responses do not add fields |
| Job, event bus, and topic configs | Batch tasks, CDC, consumers, webhooks, retries | Actual payloads require separate verification |
| Cloud/storage configs | Replication, bucket sharing, presigned access, snapshots | Does not show all business purposes |
| Egress gateways/proxies, network flows | Connections to external destinations and services | TLS may obscure content; IP/destination is insufficient to identify data |
| Data-minimized logs, audits | Who exported, when, action, resource, and policy version | Must avoid logging the very sensitive data being inventoried |
| Vendor/processor registers and contracts | Recipients, committed scope, subprocessors, regions | Contract registers may lag behind actual integrations |
| Business testing with dummy data | Schemas, leaked fields, labels, permissions, logs, retries | Reflects only test cases; must update with changes |

Do not collect bulk sensitive payloads just to "discover flows." Use schema checks, metadata, dummy samples, and data-restricted statistics; analyze real content only with valid purpose and authorization.

### Completeness of the Map

Use bidirectional reconciliation:

- **From asset outward:** for each sensitive dataset/file, trace out to APIs, jobs, consumers, users, and providers receiving data.
- **From channel back to source:** for each export route, event, webhook, backup, SDK, and AI request, trace back to asset, label, owner, purpose, and retention.

The two directions uncover different omissions. For example, inventory has docs yet misses SDK egress paths; or the system has a webhook yet no one knows which sensitivity group the source data belongs to.

## 11. Managing Copies, Retention, and Post-Export Deletion

Data leaving the source system can spawn further copies: emails in recipients' inboxes, CSVs on PCs, vendor objects, transcripts/OCR, indices, caches, summaries, logs, snapshots, and backups. The data map should describe **where data lives after export** and who manages end-of-lifecycle.

| Destination | Lifecycle Issue | Governance Action |
| --- | --- | --- |
| Browser or user device | Downloaded files may persist beyond direct revocation ability | Limit exports, recipients, scope, link lifespan, and approved storage channels |
| Vendor/processor | Originals, logs, caches, and subprocessors may retain onward | Document purpose, retention, deletion/return instructions, contractual evidence |
| Email/chat | Attachments are stored, forwarded, searched, and backed up | Minimize content and recipients; prefer permission-controlled links when suitable |
| Data warehouse | Continuous sync and independent historical retention | Labels, dataset permissions, retention, related data deletion mechanisms |
| Search/AI indices | Chunks, embeddings, summaries may contain sensitive info | Link sources/labels, filter retrieval permissions, delete/update per source |
| Logs and backups | Data may persist longer than primary systems | Avoid logging sensitive content, encrypt backups, restore rights, policy-based handling schedules |

**Retention must not be mechanically inferred from labels**: labels dictate protection intensity, while storage duration also depends on purpose, obligations, and applicable policies. Do not mark "fully deleted" if backups have delayed handling mechanisms or files downloaded outside the system cannot yet be revoked; explicitly record completion scope, exceptions, and approved constraints.

**Delete/restore/export rights** are also access permissions to govern. A backup account may need read access to create backups, yet that does not grant permission to send backup packages to arbitrary vendors.

## 12. Risk Monitoring and Responding to Uncontrolled Egress Points

Define evaluation criteria per **specific egress path**:

- **Coverage:** percentage of egress points with owner, purpose, source, label, recipient, action type, and retention.
- **Data alignment:** whether actual data volume/fields sent exceed approved schemas and scope.
- **Enforcement coverage:** percentage of egress points with permission checks, payload filtering, audits, and proper channel limits.
- **Currency:** time from when routes, SDKs, webhooks, processors, or policies change until the data map updates.
- **Anomalies:** bulk exports, cross-tenant sharing, unapproved destinations, direct download paths, or newly emerging data egress.
- **Lifecycle:** percentage of egress points with copy handling paths, retention, deletion/return duties, and corresponding evidence.

When an unapproved egress path or data leak is detected:

1. **Confirm** asset, data categories, egress point, timestamp, account, and recipient via protected metadata/audits.
2. **Halt further egress** by disabling integrations, revoking tokens/links, blocking exports, or applying deny policies per impact scope.
3. **Coordinate remediation** via organizational incident workflow: data owner, security/privacy, service owner, and vendor if applicable.
4. **Assess what left**: content and volume, destinations, related logs/backups/chunks, revocation/deletion feasibility, and applicable obligations.
5. **Fix root cause**: schemas, authorization, SDK configs, log sanitizers, default deny, or integration approval processes.
6. **Verify and update the data map** to capture the status of remaining egress points and prevent recurrence.

Procedures must use secure channels when transmitting evidence. Never paste raw sensitive content into broad-access chat or ticketing systems to explain an incident.

## 13. Egress Point Test Suite

Use test accounts and synthetic test data carrying different labels. Test both allowed flows and flows that must be blocked.

| Scenario | Expected Outcome |
| --- | --- |
| User A calls export API for resource belonging to tenant B | **DENY**; leak no files or sensitive metadata |
| Masked-view user calls direct URL of original file | **DENY** if lacking `export_original` permission |
| Event needing only status contains excess personal data in payload | Detected in review/schema/payload validation; publish minimal version only |
| Sensitive field added to API response after code change | Contract/security tests detect and require policy/map update |
| File missing label or unreadable OCR | **REVIEW_REQUIRED/DENY** per safe flow; never auto-publish publicly |
| Sending logs with tokens or request bodies containing profiles | Filters strip before reaching monitoring; verify with dummy data |
| Webhook pointing to unapproved destination | Rejected or routed to review, send no real data |
| Old download link after permission revocation | No longer accessible per revocation mechanism/duration policy |
| AI/RAG retrieves chunks outside user's permissions | Exclude chunks from prompt; show no out-of-scope answers/citations |
| Backup restored into test environment | Only per approved permissions and process; protect like source data |
| Statistical report needing only counts | Do not send detailed individual lists to BI without purpose |
| Processor changes subprocessor or processing region | Trigger review request and update flows before expanding per policy |

A system that simply denies all exports fails business needs. Control quality shows in **permitting the right person, right purpose, right data, and right channel**, while blocking out-of-scope variants.

## 14. Common Mistakes

1. **Drawing only network boundaries:** misses API responses, previews, emails, logs, browser downloads, and tenant switches within the same service cluster.
2. **Marking only Internet-bound paths:** internal production → analytics/test or source → monitoring can also broaden viewers.
3. **Writing "API export customers" without specifying fields and copies:** cannot check for excess data, labels, or destination retention.
4. **Believing TLS guarantees valid sharing:** secure transport can still send to the wrong person, wrong purpose, or send unneeded data.
5. **Masking after sending the original:** sensitive data still crossed the boundary and exists at the recipient.
6. **Testing UI while forgetting APIs, object URLs, webhooks, retries, and batches:** bypass paths exist for exporting data.
7. **Ignoring derived copies:** OCR, transcripts, thumbnails, embeddings, caches, reports, and logs can disclose source content.
8. **Not classifying or updating the map on schema changes:** old routes start exporting newly added sensitive fields without review.
9. **Ignoring downloaded or shared data:** copies outside the system have different deletion/revocation mechanisms that must be factored in when approving exports.
10. **Storing real payloads in audits to prove controls:** creates a new sensitive store, potentially becoming another egress point via monitoring.

## 15. Practice Exercise

A customer-profile management product has components: application-serving API, document store, BI, email service, monitoring, OCR service, and AI/RAG system. Support staff can view assigned tickets; identity reviewers have access to original files when meeting approval conditions. The system produces six flows:

- **A:** API returns the entire `customer_profile` to a screen needing only display name and ticket status.
- **B:** Nightly job pushes the entire customer table to the BI warehouse, including identifiers and contact info.
- **C:** OCR receives identity images for verification yet default logs store payloads.
- **D:** Staff allowed to see masked copies obtain presigned URLs of original images from another endpoint.
- **E:** Email service sends completion notices containing name, email, result, and an attached scan.
- **F:** RAG splits support documents into chunks without labels/tenants, then shares caches across everyone.

**Tasks:**

1. List the **egress points**, sources, destinations, purposes, and data that actually needs to pass through each point.
2. Point out trust boundaries, excess fields/copies, sensitivity labels, and permissions needing review.
3. Propose where to place pre-export checks, how to minimize payloads, protect logs/backups, and support revocation/deletion.
4. Design at least two negative tests (must deny) and two positive tests (permitted within exact scope).

### Suggested Answers

| Flow | Egress Point and Issue | Improvement |
| --- | --- | --- |
| A | API response from backend to client; over-returns `customer_profile` | Apply field allowlist, check tenant/case, return only name/status if purpose permits |
| B | Batch/ETL to BI; exports data beyond reporting purpose | Prefer aggregated data, strip identifiers, authorize job, and attach BI copy retention |
| C | OCR request to processor and logs from OCR to monitoring; **at least two egress points** | Verify recipient, send needed content, block raw logs, manage outputs/caches/backups and deletion period |
| D | URL/file-issuing endpoint; masked permission does not allow downloading original | Check `export_original`, block unauthorized direct object access, use short-lived URLs and revoke when needed |
| E | Notification email; scan file is excess data | Send status and minimal info, drop scan, verify recipients and email lifecycle |
| F | Chunks/embeddings to search store, retrieved content into prompts and caches | Tag source/label/tenant, filter permissions before retrieval, scope caches, handle deletion and permission changes per source |

**Negative tests:** person unassigned to ticket downloads file; user with only masked permission fetches original copy; cross-tenant chunk retrieval; webhook sent to unapproved destination. **Positive tests:** assigned staff views status and masked copy; partner receives event containing only request ID and outcome; authorized BI job exports only data-minimized statistics.

### Self-Check Question

Why does encrypting `GET /export` with HTTPS not solve enough risk? Because TLS protects in transit, whereas risks of exporting data to the wrong person, exceeding purpose, lacking authorization, logging, or retaining indefinitely at destination remain. Why must copies also be recorded? Because when permissions change or deletion requests arise, the initial source is no longer the only place holding data.

## Key Takeaway

A **data egress point** is where the data map links assets and classification labels to **concrete sharing decisions**: who receives, which portion, via which channel, for what purpose, and how data persists after crossing the control boundary. Inventorying egress points must cover APIs, UIs, file exports, events, emails, logs, backups, processors, AI, and derived data. At each point, the system must apply **action-based authorization, payload minimization, appropriate masking/redaction, destination control, and retention/deletion**, then verify using dummy data and operational evidence.
