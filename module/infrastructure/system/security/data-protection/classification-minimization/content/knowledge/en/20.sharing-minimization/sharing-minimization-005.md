# Data transfer minimization

## Learning objectives

After this lesson, learners can:

- Explain **data transfer minimization**, distinguishing payload reduction from **transport encryption, UI masking, read authorization, collection minimization, and storage deletion**.
- Identify **data transfer flows**, trust boundaries, senders, recipients, processing purposes, sharing bases/conditions, data types, and generated copies.
- Design **transfer contracts** ensuring transmission of only **the right records, right fields, right granularity, right timing, right frequency, right recipient, and right duration**.
- Apply **field allowlists, query projections, row filtering, aggregation, masking/redaction, tokenization, and reference-based sharing** to reduce data before it leaves control boundaries.
- Enforce controls across APIs, webhooks, message brokers, batch exports, file transfers, ETL/CDC, analytics, OCR, AI/RAG, and processors/subprocessors.
- Distinguish **reducing identifiability** from claiming data is anonymized; assess linkability, inference, small groups, and re-identification in the recipient's context.
- Connect transfer minimization with **classification labels, need-to-know, purpose limitation, egress authorization, retention, deletion, and permission revocation**.
- Build **tests, monitoring, audit metadata, plans to reduce previously shared data**, and remediation workflows when a destination receives excess data.

This lesson belongs to the **Sharing Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module covers inventory, sensitivity labeling, defining sharing purpose and scope, limiting collection/processing/storage, masking, retention, deletion, and protecting logs, copies, and test data. **Data transfer minimization** focuses on a critical moment: **before data moves from a controlling party to another service, system, user, or organization**.

## 1. What is data transfer minimization?

**Data transfer minimization** is designing and enforcing the transfer of only the amount of data **necessary and proportionate** for a recipient to fulfill an authorized purpose, over an approved channel, within appropriate scope and duration.

The term **transfer** in this lesson covers many forms:

- Backends returning JSON to web/mobile clients or support accounts.
- Microservices sending requests to other services.
- Producers emitting events/webhooks to subscribers or partners.
- Jobs pushing CSVs, PDFs, images, or backups to new storage/processing zones.
- ETL/CDC syncing databases to warehouses or vendors.
- APIs sending documents/text to OCR, ASR, or AI/model providers.
- RAG tools passing chunks to models and returning answers to callers.
- Logs, tracing, crash reporters, or analytics SDKs sending events to collectors.
- Authorized users exporting reports via email, SFTP, or signed URLs.

At every transfer, the question is not only **"is this channel secure?"** but also **"does the recipient genuinely need all the information being sent?"**.

### Simple example

A system supports verifying a ticket. The downstream partner only needs to know whether the ticket passed verification.

**Over-broad payload:**

```json
{
  "caseId": "CASE-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "customerEmail": "example@example.test",
  "identityDocumentImage": "RAW-DOCUMENT-PLACEHOLDER",
  "identityOcrText": "RAW-OCR-PLACEHOLDER",
  "customerFullProfile": {
    "address": "EXAMPLE-ONLY",
    "phone": "FAKE-ONLY"
  },
  "supportConversation": "EXAMPLE-NONREAL-DATA"
}
```

**Payload reduced for the hypothetical purpose:**

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED"
}
```

The second response carries far less data and avoids sending document images, OCR text, and contact details. However, **`requestRef` can still link to an individual** within the recipient's system; it is not inherently an anonymous code. Sharing rights, recipient usage, and retention limits must be evaluated separately.

### Does not mean "send the fewest bytes"

A long ID string may reveal far less than a few kilobytes of document imagery, as byte count does not represent total risk. A small summary can still expose information about a person if a group contains exactly one member. The goal is reducing **information beyond necessity**, not minimizing file size at all costs.

## 2. Six dimensions to reduce during transfer

It is not only **column reduction**. A transfer contract can bound multiple independent dimensions:

| Dimension | Question | Reduction method |
|---|---|---|
| **Fields/attributes (what)** | Are images, ID numbers, emails, addresses, raw payloads needed? | Field projection, allowlist, masked/derived status |
| **Records/scope (which records)** | Are all people, all tenants, all time periods needed? | Resource/tenant filter, partitions, case scope |
| **Granularity** | Is per-person data needed, or aggregated figures? | Aggregates, time buckets, reduced precision |
| **Frequency** | Must full tables be sent every minute? | Change events, incremental deltas, appropriate cadence |
| **Recipient/destination (to whom/where)** | Share with all consumers, vendor staff, or other regions? | Destination allowlist, recipient-specific contract |
| **Duration (how long)** | How long does the recipient need data/export access? | Expiring links, time-bound grants, retention & deletion agreements |

Additional dimensions include **purpose, actions, processing conditions, and data accuracy**. A service permitted to receive `status` for notifications cannot automatically forward it to marketing, profiling, or AI training.

### Comparison matrix

| Activity | Overly broad | More minimal sharing |
|---|---|---|
| Order status webhook | Entire `Customer` and `Order` | `order_ref`, `status`, `occurred_at` |
| Ticket viewing API | All tenant records + all columns | Assigned ticket only, needed view |
| Revenue BI | Unneeded raw transactions and profiles | Aggregated figures checked for inference |
| Verification OCR | Full customer profile and support history | Exact pages/images needed for extraction per workflow |
| App error debugging | Full request/response with tokens | Correlation ID, error code, technical state |
| Directory sync | Full snapshot every minute | Delta of needed fields per event and purpose |
| RAG chatbot | Full index across all tenants | Authorized chunks only, exact passages for query |
| Vendor integration test | Real production database | Synthetic fixtures matching contract structure |

If an activity has not proven data need, the right decision may be **do not transfer**, not merely transferring an encrypted copy.

## 3. Distinguishing transfer minimization from other controls

| Control | Focus | Why it cannot replace transfer minimization |
|---|---|---|
| **Collection minimization** | Avoid collecting unneeded data initially | Data already held can still be overshared |
| **Processing minimization** | Process only needed fields/records in jobs | Downstream export steps may still add raw fields |
| **Access minimization** | Only users with need-to-know gain access | Someone allowed to view a screen is not automatically allowed to export raw data |
| **Storage minimization** | Do not keep copies beyond scope/duration | Data may have been sent outward before source deletion |
| **Data classification/labeling** | Identifies protection needs, risk, and scope | A `RESTRICTED` label does not generate an API field allowlist |
| **TLS/mTLS, encryption** | Protects against certain transit/storage risks | Decrypting recipients still receive every field sent |
| **Masking** | Obscures part of a value | If masked only in frontend post-response, raw data crossed the boundary |
| **Redaction** | Removes info from exported outputs | Must verify text layers/metadata; never assume outputs are clean |
| **Retention/deletion** | Limits storage time, deletes when purpose ends | Subsequent deletion does not undo an earlier excess share |

**Transport security** and **content minimization** must coexist. Sending full document images over HTTPS does not mean the partner needs or is allowed to receive those images.

## 4. Trust boundaries and data transfer inventory

Before minimizing data, know **where data travels from and to**. Even an internal API call can cross an important boundary if the target service has a different owner, permissions, retention, logs, or processors.

### Model of a single transfer

```text
Transfer =
  (source_asset, sending_service, approved_activity,
   receiving_party, destination_system, allowed_fields,
   authorized_rows, transformation, action,
   transfer_trigger_or_schedule, storage_and_retention_policy,
   security_controls, audit_and_revocation)
```

An inventory entry should answer:

1. **Source:** asset, owner, data category, label, lineage, and schema version?
2. **Sender:** workload identity, accountability, runtime location, source read rights?
3. **Recipient:** who operates it, internal unit or processor/subprocessor, who can read afterward?
4. **Purpose:** which processing activity is approved, what outcome is needed?
5. **Sharing conditions:** permissions, tenant, compartment, contracts, and applicable restrictions?
6. **Payload:** fields, record types, granularity, files, attachments, metadata?
7. **Channel and frequency:** synchronous API, webhook, batch, SFTP, events, message queues?
8. **Transformations:** projection, redaction, aggregation, tokenization, from which source?
9. **Destination:** production/test environment, processing region, recipient logs, backups, and caches?
10. **Lifecycle:** how long the recipient needs it, correction/deletion/return procedures, copy accountability?
11. **Evidence:** contract version, owner approval, tests, policy decisions, audits, and reconciliation results?

### Inventory more than just the "primary" route

A payload may traverse **API gateways, tracing, message brokers, retries, DLQs, observability SaaS, ETL staging, caches, or SDK libraries** before reaching its business destination. If raw data is logged at the source, sending only masked data to the destination does not eliminate that **secondary egress point**.

## 5. Designing purpose-bound transfer contracts

A **Transfer contract** describes exactly which data is sent to a recipient for a specific task. It can combine business descriptions, API/event schemas, policy constraints, and retention; it should never be just "we have an API token, so send it."

### Essential sections to consider

- **Contract ID/version/owner:** who owns updates and approvals?
- **Activity/purpose:** why send; are any other activities forbidden?
- **Data sources/classification:** from which systems and data categories?
- **Recipient/destination:** service, organization, environment, processing region, subprocessors?
- **Resource scope:** which records/tenants/workflows are permitted?
- **Fields/transformations:** exact fields, granularity, masking/reduction methods, and forbidden fields.
- **Action/frequency:** one-time, change event, periodic, or on-demand? Rate/volume limits?
- **Protection:** sender/receiver auth, TLS, secrets management, audits, and decryption rights.
- **Lifecycle:** TTL, retention, deletion/return, backups, and revocation capabilities.
- **Approval/evidence:** policy version, tests, approved changes, validity state.

### Illustrative YAML sample

```yaml
transfer_contract:
  id: CASE-STATUS-TO-PARTNER-V1
  status: REVIEW_REQUIRED
  owner_role: case-data-owner
  processing_activity_id: ACT-VERIFY-CASE-RESULT
  purpose: deliver_verification_status

  source:
    asset_id: CASE-VERIFICATION-RESULTS
    classification_ref: CASE-CLASSIFICATION-V2
    lineage_required: true

  recipient:
    destination_id: APPROVED-PARTNER-API-EXAMPLE
    environment: production
    purpose_allowlist:
      - process_verified_case_status
    destination_review_ref: PENDING-RECIPIENT-REVIEW

  transfer:
    mode: webhook
    trigger: verification_status_changed
    record_scope: approved_case_only
    fields:
      - request_ref
      - verification_status
      - occurred_at
    forbidden_fields:
      - identity_document_image
      - identity_ocr_text
      - customer_full_profile
      - authentication_token
    exclude_unknown_fields: true
    frequency: event_driven
    full_snapshot_allowed: false
    raw_payload_logging: false

  security:
    sender_identity_required: true
    recipient_authentication_required: true
    transport_protection_required: true
    egress_policy_ref: CASE-PARTNER-EGRESS-V1

  lifecycle:
    recipient_retention_policy_ref: PARTNER-STATUS-RETENTION
    deletion_or_return_agreement_ref: PARTNER-DATA-LIFECYCLE
    retry_payload_retention_ref: WEBHOOK-RETRY-RETENTION
    backup_scope_review_required: true

  governance:
    approver_role: authorized-data-owner
    evidence_ref: null
    schema_test_ref: null
    egress_test_ref: null
```

This is a **synthetic governance template**, not live config for a specific API gateway or DLP product. Status `REVIEW_REQUIRED` and null `*_ref` fields indicate **it is not yet approved**; do not infer that sharing is permitted or policies are enforced.

## 6. Egress architecture: reduce before crossing the boundary

**Egress** is the act of data leaving one control domain for another recipient. For real transfer minimization, selection/transformation must occur **before egress**, not in the recipient's dashboard.

```mermaid
flowchart TD
  A["Task with approved purpose"] --> B["Authenticate sender/subject; identify resource and recipient"]
  B --> C{"PDP: purpose, tenant, action, label, destination?"}
  C -- "DENY / REVIEW" --> STOP["Do not create/store/send excess payload"]
  C -- "ALLOW per contract" --> D["Query row filter + field projection at source"]
  D --> E["Mask/redact/aggregate if needed"]
  E --> F["Validate output schema + block out-of-allowlist fields"]
  F --> G{"DLP/egress check right destination?"}
  G -- "No" --> STOP
  G -- "Yes" --> H["PEP sends via approved channel"]
  H --> R["Recipient controls permissions, retention, and copies"]
  H --> LOG["Metadata audit without raw payload"]
  R --> LIFE["Return/delete/reconcile when purpose ends"]
```

### Three control points

1. **Before data retrieval:** check purpose, entitlements, and pick narrow queries/read paths. Best to **avoid loading raw data** whenever avoidable.
2. **Before serialization/transmission:** map to **recipient-specific DTO/event schemas**, drop disallowed fields, test content and size.
3. **At the egress point:** gateway/PEP verifies destination, action, policy/version, classification, volume, and extra constraints; blocks if metadata is missing.

The receiving side still requires **its own authorization and retention**; sending fewer fields does not make every downstream usage valid. Pattern-based DLP aids detection but **cannot replace transfer contracts and source authorization**.

## 7. Query projection and record filtering to shrink payloads

A common mistake is loading an entire entity in the backend and letting the JSON serializer emit only a few fields. This can expose raw info in memory, logs, or caches; if serializers or DTOs change, excess fields can start leaking again.

### SQL at the source

```sql
-- Illustrative: tenant/request parameters verified by server.
SELECT
    request_ref,
    verification_status,
    occurred_at
FROM verification_results
WHERE tenant_id = :authorized_tenant_id
  AND request_ref = :authorized_request_ref
  AND status_ready_to_share = TRUE;
```

If user-to-record relationships or partner permissions must be verified, enforce them via trusted policies/sources of truth. Three columns in `SELECT` do not prove a query is properly scoped if `WHERE` lacks bounds.

### SELECT * anti-pattern

```sql
-- Unsuitable for a webhook needing only status:
SELECT *
FROM verification_results
WHERE status_ready_to_share = TRUE;
```

This query can load all tenants, source documents, OCR text, and future columns. A source schema change can turn an "already working" endpoint into an unintended data-sharing leak.

### Projection pushdown: helpful, not an absolute guarantee

A DB/engine may support projection pushdown to avoid transmitting unneeded columns to the application. Yet query optimizers and storage formats may still read pages/indexes or columns used in `JOIN`/`WHERE`. **Real gains must be verified in query plans**, and **field-level authorization** must still be enforced independently.

### Sensitive data can leak even without SELECT

An API returning only a count while letting callers filter by document ID can reveal who has a record. Similarly, `ORDER BY` on a secret score or `GROUP BY` on rare attributes can allow inference. Control **which fields may be filtered/grouped/ordered**, not just returned fields.

## 8. API responses: output contracts rather than generic entities

An API should never return an entire entity assuming "the client will discard unused parts." **Send only the approved view** for the action and recipient.

### Java/Spring Boot example: recipient-specific DTO

```java
package com.example.transfer;

import java.time.Instant;

// Minimal DTO for a specific recipient.
public record PartnerVerificationStatus(
    String requestRef,
    String verificationStatus,
    Instant occurredAt
) {}

// Source record may hold many more fields;
// do not serialize source entity to response/webhook.
public interface VerificationStatusReader {
    PartnerVerificationStatus findApprovedStatus(
        String authorizedRequestRef,
        String authorizedTenantRef
    );
}
```

A data-transfer service can follow this check order:

```java
// Service-layer pseudocode, not a standalone runnable app.
public void sendStatus(TransferRequest request) {
    var context = identityService.resolveServerContext(request);
    var contract = transferPolicy.loadApprovedContract(
        "CASE-STATUS-TO-PARTNER-V1"
    );

    transferPolicy.requireAllowed(
        context,
        request.caseRef(),
        contract.recipientId(),
        "share_verification_status"
    );

    PartnerVerificationStatus payload =
        statusReader.findApprovedStatus(
            context.authorizedRequestRef(),
            context.authorizedTenantRef()
        );

    // Serializer accepts only this DTO; no open Map/entity.
    schemaValidator.requireExactTransferContract(payload, contract);
    destinationClient.sendAuthenticated(contract, payload);

    audit.recordMetadataOnly(context, contract.id(), "TRANSFER_ATTEMPT");
}
```

**Limitations:** This example omits outbox, retries, failure audits, races between permission checks and sends, timeouts, idempotency, secrets, or handling cases where a recipient receives data before acknowledgment is lost. In production, contracts and authorization must be enforced by trusted components; do not trust client-asserted `recipientId` or `purpose` as approved.

### Do not log full payloads "for auditing"

A reasonable audit event can record `contract_ref`, `asset_ref`, `recipient_ref`, `field_set_version`, `subject_ref`, `decision`, `outcome`, and `correlation_id`. Do not copy document numbers, images, access tokens, or full responses into logs just to see what was sent.

## 9. Webhooks and message brokers: an event need not carry the whole object

Webhooks typically describe a **state change**, not necessarily the entire record.

### Overly broad event

```json
{
  "eventType": "order.status.changed",
  "order": {
    "orderRef": "ORDER-EXAMPLE-101",
    "status": "SHIPPED",
    "customer": {
      "email": "example@example.test",
      "address": "EXAMPLE-ADDRESS",
      "identityDocument": "NOT-A-REAL-DOCUMENT"
    },
    "paymentMetadata": "EXAMPLE-ONLY"
  }
}
```

### Minimal contract event

```json
{
  "eventId": "EVT-EXAMPLE-101",
  "eventType": "order.status.changed",
  "orderRef": "ORDER-EXAMPLE-101",
  "status": "SHIPPED",
  "occurredAt": "2026-11-30T10:00:00+07:00"
}
```

**Note:** `orderRef` and `eventId` can still link back to profiles or reveal user activity. They still require authorization, retention, and protection, especially when multiple parties hold mappings.

### Illustrative contract JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "eventId": { "type": "string" },
    "eventType": { "const": "order.status.changed" },
    "orderRef": { "type": "string" },
    "status": {
      "type": "string",
      "enum": ["PLACED", "SHIPPED", "DELIVERED", "CANCELED"]
    },
    "occurredAt": { "type": "string" }
  },
  "required": [
    "eventId",
    "eventType",
    "orderRef",
    "status",
    "occurredAt"
  ],
  "additionalProperties": false
}
```

This schema is a contract example and does not verify recipient permissions or truth of state. Test suites must enforce contracts at **producer and egress gateway**. `additionalProperties: false` rejects unlisted properties **only when the validator is actually enabled**; it does not automatically strip data in logs, queues, or other responses.

### Retries, DLQ, outbox, and copies

A webhook may be delivered multiple times due to retries, yet **retrying does not justify adding full objects**. Ensure:

- Keep minimal schemas **across retry/outbox/DLQ**.
- Use `eventId` and recipient-side idempotency.
- Set retention/TTL on retry-queued payloads per policy.
- Do not log raw payloads on HTTP errors, signature failures, or retries.
- Control destinations to prevent misrouting to staging endpoints or client-controlled hosts.
- Manage signing credentials/transport security separately from transferred content.
- Review any new consumer wanting to subscribe: require dedicated purpose and contract rather than opening broad-data topics.

**At-least-once delivery** does not guarantee once-only arrival. Deduplication handles duplicates; it does not resolve viewing rights or copy retention at destinations.

## 10. Reference-based transfer: sending references instead of raw blobs

One way to cut transfer volume is sending **reference IDs and status**, then allowing recipients to access source content **on-demand via authorized APIs** only if the task truly requires it.

For example, instead of embedding document images in every `verification.requested` event:

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "documentRef": "DOC-OPAQUE-EXAMPLE-03",
  "processingAction": "VERIFY_APPROVED_FIELDS"
}
```

Only if approved does the recipient call the document service with appropriate tokens/scopes.

**However:** sending a `documentRef` **does not automatically lower risk** if it is a public path, an overly long-lived signed URL, or a guessable key to the original file. Ensure:

1. Opaque IDs containing no cleartext PII.
2. Resource authorization by tenant, action, purpose, assignment, and recipient.
3. Scoped/time-bounded grants/signed URLs; prevent unauthorized direct object access.
4. Rate/volume controls and audits of actual downloads.
5. Revocation/restriction mechanisms when labels, purposes, or relationships change.
6. Retention/deletion in storage and caches independent of URL expiration.

### When NOT to use reference-based transfer

If the recipient only needs `verificationStatus`, do not send `documentRef` at all; a reference to a scan can open an unnecessary access capability outside the task. Use references only when content access is genuinely needed and approved.

## 11. File exports, CSVs, PDFs, and SFTP

File sharing can be harder to revoke than API responses because recipients can download, store, forward, or import files into their own systems.

### Pre-export checklist

- Which **exact records** does the recipient need, or only a task-scoped subset?
- Which **columns** does the file need? Are default columns automatically added?
- Can statistics/aggregates replace individual rows?
- Do rows belong to the **exact tenant, timeframe, and project**?
- Do filenames, sheet/tab names, custom properties, or metadata contain PII?
- Does the file have hidden sheets, comments, cell formulas, text layers, attachments, or embedded objects?
- Are download links, access permissions, expiration, and download counts appropriate?
- Is the recipient permitted to retain and reprocess data per purpose?
- Is data sent to the right destination, avoiding test environments or external emails by mistake?
- Are mechanisms in place for deletion/return, old exports, and vendor copies?

### PDF redaction must be genuine redaction

Drawing black rectangles over ID numbers **is insufficient** if text layers remain selectable/copyable, metadata retains info, or embedded objects exist. Shared copies must be **verified against the actual output/version**, not merely the source's label.

### Other CSV and spreadsheet risks

CSVs can contain hidden columns added by export jobs or characters interpreted by spreadsheets as formulas when opened. Alongside securing receiving apps, control schemas, values, and output handling. Do not include raw emails, document numbers, or tokens merely because a file is an "internal report."

### Do not let temp files become long-term stores

Exports can leave temp copies in buckets, disk spools, email attachments, signed URLs, logs, backups, or shared folders. Require **owners, TTLs, link expiries, retention, and verifiable cleanup**. Deleting exported objects at the source does not delete copies already downloaded by recipients.

## 12. ETL, CDC, and BI: reducing snapshots, frequency, and row counts

An ETL job might copy the entire customers table nightly even though BI only uses daily revenue. This is **transfer amplification**: raw data is replicated far more broadly than needed.

### Three design patterns

| Design | Data transferred | Considerations |
|---|---|---|
| **Full snapshot** | All rows, all columns of table | Excess data, bandwidth, storage, risk, and retention grow |
| **Incremental delta** | Only new/changed records | Must handle deletes/tombstones, retries, ordering, and permissions |
| **Aggregate at source** | Only aggregated metrics/counts | Must assess small groups and inference risk |

A daily order-status report can be computed at the source or an authorized processing zone:

```sql
-- Illustrative only in SQL environments supporting DATE_TRUNC.
SELECT
    DATE_TRUNC('day', created_at) AS business_day,
    status,
    COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND created_at >= :window_start
  AND created_at < :window_end
GROUP BY DATE_TRUNC('day', created_at), status;
```

The output requires no raw email, address, document image, or other columns. Yet **aggregation does not prove data is anonymous**: if filters or table joins produce a single-person group, outputs can expose individuals. Constrain queries, recipients, and check risks.

### CDC is not minimal by default

Change Data Capture (CDC) can emit **before/after images of entire rows** or old values even if consumers only need `status`. Inspect connector configs, schema registries, change events, initial snapshots, tombstones, and dead-letter payloads. "Sending only changed records" does not mean "sending only needed fields."

### Transfer frequency and windows

- Do not send snapshots every minute when only end-of-day statistics are needed.
- Do not send full history when recipients only need an eligible time window.
- Avoid polling that returns the full unchanged list; consider events/deltas where appropriate.
- Define permissions for historical data when clients are allowed to resync.
- For missed events, do not default to dumping the full table; design scoped, reviewed backfills.

Performance optimization and minimization often align, yet **business correctness** must be verified when migrating from full snapshots to deltas/aggregations.

## 13. Derived data, tokenization, hashing, and re-identification risk

Transformations can reduce transferred data, yet should not be mistaken for automatically removing all constraints.

### Masking and redaction

- **Masking:** obscures on display or in shared copies; ensure recipients cannot obtain raw fields via other paths.
- **Redaction:** removes content from outputs; for documents, verify layers, metadata, and attachments.
- **Truncation/generalization:** lowers precision of dates, regions, locations, or values; still linkable to other sources.

### Tokenization/pseudonymization

Tokens can replace identifiers with reference codes while mappings stay in protected systems. However:

- Tokens stable across many events can enable **behavioral tracking** and record linking.
- Mapping vaults and token access still require governance.
- If recipients know patterns or have auxiliary sources, re-identification is possible.
- Pseudonymization **is not equivalent to anonymization**.

### Hashing is not erasing identity

Deterministic `HASH(email)` can support joins yet **does not anonymize**: emails have guessable spaces vulnerable to dictionary/repeated hashing for linkage. If the purpose is solely reporting counts, **avoid sending hashed emails**.

### Aggregation and small groups

A dashboard showing total revenue by group may be preferable to raw transactions, yet check:

- Member counts per group and rarity.
- Sequential filters or differencing two reports.
- External data recipients could join against.
- Repeated queries inferring single individuals.
- View/publish/reuse limits per recipient and purpose.

### Measure selection table

| Recipient need | Consider first | Do not automatically assume |
|---|---|---|
| Know if verified | `verification_status` | No need to send raw image/ID |
| Send notification | Needed contact channel, status | No need for full profile |
| Recognize same entity across permitted steps | Opaque reference/token with protected mapping | Tokens are not inherently anonymous |
| Count outcomes | Inference-assessed aggregates | `COUNT` is not inherently anonymous |
| Inspect real evidence | Minimal file/fields via access gateway | Viewing evidence permits exporting all files |
| Train/test software | Scenario-fit synthetic data | Fake IDs from production can still link |

## 14. Need-to-know and recipient-based sharing control

Permission to **read data at the source** is not permission to **transfer data everywhere**. An agent viewing tickets to help customers may not be permitted to download the entire user list; a DBA operating backups is not automatically authorized to send backups to an analytics vendor.

Sharing decisions must evaluate:

```text
TransferAllowed(subject, source_asset, action, recipient, purpose) iff:
  subject/authentication/role is valid
  AND source_asset/row/tenant/compartment is within permission scope
  AND action='share/export/transfer' is separately permitted
  AND recipient/destination is approved for this purpose
  AND field_set, granularity, and record_scope match the transfer contract
  AND labels and all relevant processing conditions are satisfied
  AND channel, frequency, duration, and other conditions are appropriate
```

If classification, owner, recipient review, or required approvals are missing, the right behavior may be **DENY/REVIEW**; never use "the system is already running" as an automatic allow excuse.

### Tenant and compartment boundaries

Two assets sharing the `CONFIDENTIAL` label yet belonging to different tenants/projects **must not be arbitrarily merged into one payload**. Raising the output label to `RESTRICTED` does not validate cross-tenant JOINs/transfers. Assess purpose, contract terms, and output rights; only verified aggregated statistics may be allowable.

### Service accounts and batch jobs

Job grants must restrict **source, tables/fields, actions, tenants, destinations, and timing**. Running non-interactively without a human user does not relax need-to-know. If a batch job sends only event counts, do not grant it broad export permissions on raw records.

## 15. Third-party processors, cloud, and cross-region sharing

When sending to an external recipient, additional factors typically require review:

- Recipient role and **actual processing purpose**.
- Data categories, affected individuals, labels, sensitivity levels.
- Transfer scope under contract or processing agreement.
- **Processing/storage regions**, potential forwarding to subprocessors.
- Whether support staff or recipient subsystems have access.
- Whether inputs/outputs are written to logs, caches, training/evaluation, or other products.
- Retention, deletion/return, backups, and verification evidence.
- Transit protection, identities, key management, incident investigation, and access controls.
- How contracts update when providers change features, subprocessors, or storage locations.

**Do not assert a single mechanism satisfies all laws.** Cross-border rules, personal data, sector-specific data, and notification obligations depend on laws active in the exact scope. This lesson gives technical processes to narrow transfers; when legal requirements apply, confirm with organizational authorities.

### "Vendor has strong security" is not proof of data necessity

A recipient with encryption, certifications, or contracts still **does not necessarily need every field**. Justify exact transferred content and possibilities to reduce data right at the source.

## 16. OCR, ASR, AI providers, and RAG: reduce before model calls

AI systems easily overshare because apps routinely dump whole domain objects into prompts or documents for models.

### Extraction example

Task: verify an ID document image under an approved workflow. If only a few fields are needed for matching, consider:

1. Can an already-trusted existing verification source be used instead of sending the image?
2. Can **only needed pages/crops/fields** be selected before OCR/model calls?
3. Does the processor need internal customer IDs, full tickets, or conversation history?
4. Can an opaque job ID replace email or phone numbers?
5. Must raw OCR output be broadcast to every service, or only produce `verification_status`?
6. Are inputs allowed for training/evaluation, or may prompts/responses be stored?
7. Can deletion of temp inputs/outputs at the processor be verified?

**Do not crop away parts of a document in ways that break verification accuracy.** Data reduction must preserve quality and approved purpose; if processing the original is mandatory, enforce commensurate permissions, recipient limits, retention, and safeguards.

### RAG: retrieve first, minimize before prompt

```mermaid
flowchart TD
  DOC["Source with label, tenant, ACL, and purpose"] --> INDEX["Chunk/embedding + source lineage"]
  USER["Authenticated user + workflow"] --> AUTH["Resolve need-to-know, tenant, purpose"]
  AUTH --> FILTER["Retrieve only from authorized resources"]
  INDEX --> FILTER
  FILTER --> VERIFY{"ACL/source and output-field policy?"}
  VERIFY -- "Invalid/missing" --> STOP["Do not inject into prompt"]
  VERIFY -- "Valid" --> MIN["Select minimal needed chunks/fields; redact if needed"]
  MIN --> PROVIDER["Approved model/provider"]
  PROVIDER --> OUTPUT["Check answer, citations, recipients"]
  OUTPUT --> CACHE["Scoped cache with TTL and lineage"]
  DOC --> DELETE["Relabel/revoke/delete source"]
  DELETE --> INDEX
  DELETE --> CACHE
```

Key takeaways:

- **Do not pass unauthorized chunks into prompts and tell the model "do not reveal."**
- Chunks, snippets, titles, citations, and embeddings can be sensitive data; never auto-label `PUBLIC`.
- Model tool calls must verify permissions like independent APIs; never trust model-generated IDs/purposes.
- Caches must partition by subject/tenant, source ACL/version, and appropriate action; never key solely on question text.
- Training/evaluation is a distinct purpose, not automatically valid because a user could view the data.
- Prompt/output logging and provider retention can create new copies outside source systems.
- When sources are deleted or permissions revoked, handle indexes/chunks/summaries/caches via lineage.
- If only database status is needed, **a model may not be needed at all**—often the best minimization option in some workflows.

## 17. Logs, tracing, and observability: an easily forgotten egress point

An API sending a minimal payload to a partner yet logging **the full request body** to monitoring still creates an excess transfer to another recipient.

Common leak paths:

- HTTP middleware logging request/response bodies, headers, query strings.
- Debug tracing recording `Authorization`, cookies, or tokens.
- Error reporters attaching files, OCR text, user objects, or prompts.
- APM capturing SQL bind values containing emails/document numbers.
- Session replay/analytics SDKs capturing DOM text.
- DLQs and retry logs holding full failed payloads.
- Cleanup workers printing raw paths with customer names.
- Security scanners saving raw secrets into finding tickets.

### Minimal telemetry

```json
{
  "event": "partner_transfer_attempt",
  "contractRef": "CASE-STATUS-TO-PARTNER-V1",
  "destinationRef": "APPROVED-PARTNER-API-EXAMPLE",
  "correlationId": "CORR-EXAMPLE-104",
  "decision": "ALLOW",
  "outcome": "DELIVERED",
  "fieldSetVersion": 1
}
```

This record supports analyzing decisions without copying source document content. Still, IDs/correlations can link human activity, requiring separate **classification, permissions, retention, and recipient boundaries** on audits.

Do not log raw secrets; for potential credential exposure incidents, maintain processes to handle, revoke/rotate where appropriate, and trace resulting copies.

## 18. Encryption, mTLS, and transfer authentication

Even after shrinking payloads, remaining data requires suitable protection.

| Mechanism | Role | What it does NOT guarantee |
|---|---|---|
| **TLS** | Protects channels from certain eavesdropping/tampering threats | That recipient does not read excess data; does not decide purpose |
| **mTLS** | Authenticates two endpoints via certificates when configured properly | That recipient is approved to receive all fields |
| **API auth/authorization** | Verifies callers and actions | That output contracts are minimal if broad entities are returned |
| **Request signing** | Verifies message source/integrity per design | That payloads lack excess or destinations do not over-retain |
| **Encryption at rest** | Protects stored copies at destinations under trust models | That copies do not exist or vendor staff cannot decrypt |
| **Short-lived credentials** | Reduces token/grant lifetimes | That data received prior to expiry is deleted |
| **Field redaction** | Removes info from exported artifacts | That all originals/logs were deleted without separate processes |
| **DLP at egress** | Blocks certain out-of-policy content/destinations | Complete detection of all data or inferring valid purposes |

Combine **field/scope reduction** with **secure channels, recipient verification, and storage controls**. Never trade one layer for another.

## 19. Sharing duration and revocability

A data transfer does not end when HTTP returns 200. What can remain:

- Recipient copies, including replicas and backups.
- Export files in buckets, browser downloads, or email attachments.
- Caches/CDNs, retries, DLQs, or prior object versions.
- Derivatives from OCR, ETL, BI, vector indexes, and AI summaries.
- Support tickets, logs, and audits that copied content.
- Permissions granted to processors or recipient support staff.

### Build lifecycle into contracts from the start

- **How long must data exist at the recipient?** Answer per purpose and applicable obligations.
- **Completion trigger:** event, transaction, ticket closure, contract end, or defined TTL.
- **Source edits/deletes:** how does the sender notify the recipient?
- **Copy handling:** who is responsible, confirmation channels, which subprocessors must coordinate?
- **Online revocation:** which grants, signed URLs, API keys, or cached views can be revoked?
- **Downloaded copies:** technical and accountability limits; never promise instant deletion everywhere.
- **Evidence:** record outcome, timing, scope, pending copies, exceptions, and legal holds if any.

### Source deletion does not delete transfer history

Deleted source data may remain in earlier exports/warehouses. Use **lineage** to locate destinations and determine valid actions. Conversely, a system required to retain compliance evidence may no longer need support staff to access it; retention and access minimization are separate decisions.

## 20. Auditing transfers: sufficient for accountability without duplicating payloads

Transfer audits should help answer:

- Who/which workload initiated the transfer?
- Which source asset, classification version, contract, and activity?
- Who is the actual destination, and which recipient review version?
- Which actions and field sets were approved?
- Scope by tenant, records, time window, and volume?
- Which `ALLOW/DENY/REVIEW` decision came from which policy version?
- Did sending succeed, retry, fail, or get denied at egress?
- Is receipt, storage, deletion, or pending downstream status confirmed?

### Sample audit event

```yaml
event_id: TRANSFER-EVENT-EXAMPLE-001
event_type: DATA_TRANSFER_ATTEMPT
occurred_at: "2026-11-30T10:15:00+07:00"

actor:
  workload_ref: VERIFIED-CASE-WEBHOOK-PUBLISHER
  initiator_ref: APPROVED-CASE-WORKFLOW

source:
  asset_ref: CASE-VERIFICATION-RESULTS
  classification_ref: CLASSIFICATION-V2
  source_version: 12
  tenant_ref: TENANT-EXAMPLE-A

contract:
  transfer_contract_ref: CASE-STATUS-TO-PARTNER-V1
  purpose_ref: ACT-VERIFY-CASE-RESULT
  field_set_version: 1
  permitted_fields:
    - request_ref
    - verification_status
    - occurred_at

destination:
  recipient_ref: APPROVED-PARTNER-API-EXAMPLE
  destination_policy_ref: CASE-PARTNER-EGRESS-V1

decision:
  policy_version: DATA-TRANSFER-POLICY-V3
  authorization_result: ALLOW
  delivery_result: DELIVERED
  correlation_ref: CORR-EXAMPLE-104

privacy:
  raw_payload_in_audit: false
  audit_retention_policy_ref: TRANSFER-AUDIT-RETENTION

lifecycle:
  recipient_retention_ref: PARTNER-STATUS-RETENTION
  copy_reconciliation_state: NOT_YET_VERIFIED
```

**`DELIVERED` does not mean the recipient deleted copies or all subprocessors synced.** The event reports verifiable status within scope. Sending an event matching a contract can still be wrong if the user, tenant, purpose, or recipient was unauthorized at runtime.

### Avoid misusing data hashes

A digest/hash of a full payload can aid integrity checks in some workflows, yet **can also leak duplicates or allow guessing low-entropy values**. If fingerprints are needed, design them per purpose, permissions, and threat model; do not log `SHA256(email)` by default and call it anonymous.

## 21. Monitoring transfer minimization and drift

Changes often re-inflate payloads: adding entity columns, default serializers, new event versions, new webhook consumers, APM debugging, or "temporary" BI jobs opening raw data.

### Metrics to track

| Metric | Answers |
|---|---|
| `approved_transfer_contract_coverage` | How many flows have approved contracts/purposes/owners/recipients? |
| `field_allowlist_enforcement_rate` | Do APIs/webhooks/exports block out-of-contract fields? |
| `unexpected_field_count` | Do new fields appear in outputs outside contracts? |
| `excess_record_count` | Are wrong-tenant/out-of-window/unrelated records included in batches? |
| `raw_sensitive_egress_attempts` | How many attempts to send raw documents/secrets were blocked? |
| `snapshot_to_delta_migration` | Which flows reduced unnecessary full snapshots? |
| `recipient_count_by_asset` | To how many destinations does one source asset travel? |
| `transfer_payload_size_trend` | Does unusual payload growth indicate new fields? |
| `unapproved_destination_attempts` | Are unapproved endpoints/vendors/environments called? |
| `dlq_payload_age` | How long do retries/DLQs retain sensitive payloads? |
| `downstream_delete_ack_pending` | Which recipients have not confirmed copy handling? |
| `export_access_anomalies` | Are there oversized bulk exports, odd downloads, or off-hours activity? |
| `classification_or_schema_drift` | Did sources raise labels/add fields without contract review? |
| `audit_payload_leak_count` | Does raw data appear in audits/logs? |

Do not set "reduce payload size by 80%" in place of content assessment. One tiny credential field carries higher risk than dozens of aggregated numeric fields.

### Monitoring must avoid over-collecting data

Use **field IDs, counts, versions, outcomes, and controlled recipient IDs** instead of full-payload logs. If samples are needed for debugging, use approved environments/scopes and synthetic or reduced-sensitivity data with explicit retention.

## 22. Process for implementing data transfer minimization

A project currently sending broad data typically needs controlled migration to avoid breaking partners abruptly.

1. **Inventory transfer flows:** APIs, events, batches, files, BI, OCR, AI, observability, backups, and tests.
2. **Identify sources/owners/labels:** classify by data type and impact; confirm purposes/recipients.
3. **Analyze necessity:** inspect each field/record, granularity, frequency, and duration.
4. **Ask recipients about actual usage:** which fields are used, at which step, any legacy dependencies? Reject blanket claims of "need everything."
5. **Design versioned contracts:** schema allowlists, row scope, actions, recipients, transformations, retention, deletion.
6. **Move projections to sources:** purpose-bound queries/DTOs/ETL instead of transferring raw and filtering at destinations.
7. **Enforce egress:** authorization, destination allowlists, field schema validation, with DLP as support.
8. **Test end-to-end:** schema diffs, direct APIs, nested JSON, event retries, logs, exports, processors, and inference.
9. **Roll out by version:** update consumers/partners, set deprecation windows and sunset criteria for broad schemas.
10. **Shut down legacy raw transfers:** block legacy paths, narrow service-account permissions, and audit results.
11. **Handle previously shared data:** assess retention/deletion or restriction across storage, BI, logs, vendors, and backups.
12. **Monitor drift:** schema, vendor, purpose, or source classification changes trigger re-reviews.

### Step-by-step roadmap

```mermaid
flowchart LR
  A["Inventory transfer flows"] --> B["Purpose + recipient + label + owner"]
  B --> C["Field/row/granularity/frequency contract"]
  C --> D["Projection / transform at source"]
  D --> E["Authz + schema + egress tests"]
  E --> F["Deploy versions and migrate consumers"]
  F --> G["Shut down legacy raw flows"]
  G --> H["Reconcile legacy data, caches, logs, vendors"]
  H --> I["Metrics, audits, and change-triggered reviews"]
```

### Backward compatibility is no excuse to keep raw data forever

If an older consumer requests an unsuitable field, verify whether it is a **valid dependency** or legacy design debt needing remediation. During migration, a dedicated restricted interface with a firm sunset date may be maintained without giving all new clients full schemas. If no basis exists to transfer the field, stop sharing through proper governance procedures.

## 23. Data transfer minimization test matrix

Tests use **synthetic data**—never send real document images, live credentials, or production customer data to vendors.

| Scenario | Expectation |
|---|---|
| Partner receives `verification_status` for valid case | Receives only approved fields and exact resource |
| Webhook producer adds `identityOcrText` after schema change | Contract test fails; field blocked before egress |
| Backend queries `SELECT *` yet response emits two fields | Data-access test catches overfetch, not just JSON check |
| Tenant A client requests Tenant B case | `DENY`; no records or sensitive metadata out of scope |
| User with `read_masked` invokes bulk export | `DENY` due to different action |
| Client sends `allowed_fields=all` or `purpose=approved` | Does not elevate permissions; server resolves policy/contract |
| Sender misroutes to staging URL controlled by request | Destination allowlist blocks |
| Event contains field outside JSON Schema | Producer/gateway rejects per contract |
| Event retry loses ack and sends twice | Idempotency/dedup handles duplicates without widening info |
| DLQ stores unprojected raw request | Test detects leak; use minimized payloads and TTL |
| Processor needing only status gets public `documentRef` | Blocked because reference opens out-of-purpose access |
| Signed URL expires while CDN still caches raw | Post-revoke/expiry access test; proper invalidation applied |
| CSV export hides column holding document numbers | Validation catches and blocks release |
| PDF redaction only draws visual box while text layer remains | Test fails; copy blocked from sharing |
| BI query returns only `COUNT` yet filters by sensitive ID | Query policy blocks or triggers inference review |
| Batch sends full history instead of approved window | Blocks out-of-contract scope/volume/frequency |
| CDC after-image includes full profile | Connector/consumer config tests catch extra fields |
| RAG sends another tenant's chunk into model | Blocked before prompt; no snippet/title/citation leaked |
| AI provider approved for OCR uses inputs for training | Assessed/configured under approved terms, never default |
| Error log contains full HTTP body/token | Sanitizer/tests catch it; raw values unlogged |
| Source label upgrades to `RESTRICTED` with old contract | Triggers review/egress restriction until aligned |
| Source file deleted while warehouse keeps shared raw copy | Lineage/retention workflow handles, tracks pending status |
| Processor has not confirmed deleting temp copies | Never reports `ALL_COPIES_DELETED`; preserves reconciliation state |
| Backup restore re-emits legacy-schema events | Reapply policies/schemas; block raw transfers before opening flow |
| New recipient list subscribes to event | Requires purpose, entitlements, and suitable contract |
| Test fixture uses reviewed synthetic identifier | Detectors avoid false blocks across system without broad allowlists |

### Four-layer verification

1. **Source queries:** row scope, field projection, no unnecessary raw columns loaded.
2. **Serialization:** actual output matches schema, including nested objects, nulls, extension fields, and error payloads.
3. **Egress:** recipient, action, classification, volume, frequency, and contract version are valid.
4. **Recipient/lifecycle:** logs/caches/retention and verifiable deletion/return within observable bounds.

Unit tests confirming a DTO has three fields **are insufficient** if brokers, logs, or exporters use separate serializers.

## 24. Common design errors

1. **Sending full entities and trusting recipients to drop extras.** Payloads already crossed the boundary.
2. **Assuming HTTPS/mTLS solves minimization.** Encryption does not shrink what the recipient sees.
3. **Omitting tenant/record limits.** Few columns yet containing everyone's records.
4. **Enforcing allowlists only in the frontend.** Direct APIs or jobs still emit raw data.
5. **Feeding `SELECT *` into ETL and filtering in BI.** Staging/backups already captured everything.
6. **Using "object-updated" events carrying all fields.** New subscribers receive out-of-purpose data.
7. **Ignoring CDC before-images/snapshots.** Deltas can still carry unnecessary historical values.
8. **Treating tokens or hashes as anonymous.** Mappings and linkability remain.
9. **Assuming aggregates are harmless.** Small groups and repeated queries enable inference.
10. **Masking only in vendor dashboards.** The vendor backend already ingested raw data.
11. **Sending public document references.** IDs/links can expose access to raw originals.
12. **Neglecting metadata/sidecars.** Hidden sheets, PDF text layers, filenames, and attachments remain sensitive.
13. **Lacking separate permissions for exports.** Ticket viewers download entire datasets.
14. **Trusting client-supplied purposes.** Workflow/source-of-truth evaluation must occur server-side.
15. **Not checking recipient destinations.** Misrouting to wrong hosts, environments, regions, or subprocessors.
16. **Omitting SDKs/APM/monitoring from inventory.** Side channels receive more data than primary partners.
17. **Retaining full payloads in DLQs indefinitely.** Retries turn into sensitive data stores.
18. **Ignoring service account privileges.** Jobs can emit millions of records unreviewed.
19. **Assuming low-column outputs are public.** One remaining column can still be an identifier.
20. **Not tracking contract versions.** New fields leak automatically as serializers/schemas change.
21. **Neglecting legacy transfers.** Recipients and backups still hold pre-migration raw exports.
22. **Claiming access revocation equals deleting downloaded files.** Copies outside immediate control persist.
23. **Permitting training/evaluation because models saw prompts.** Secondary use requires separate assessment.
24. **Skipping cross-tenant and inference tests.** Checking payload shape alone misses data scope.
25. **Using file size reduction as the sole KPI.** Does not prove risk reduction or purpose alignment.
26. **Failing open on uncertainty.** Missing recipient approval or labels defaults to allowing transfer.
27. **Keeping fields "just in case" in contracts.** Lacks task justification and ownership.
28. **Deleting source raw data right after transfer without checking obligations.** Minimization must not destroy data still needed for valid reconciliation.

## 25. Comprehensive practical exercise: transferring data to partners and AI

A commerce platform operates account, order, support, and verification systems. Assets:

- **A — `customer_profile`:** email, phone number, address, account info.
- **B — `orders`:** order ID, status, fees, associated customer, processing history.
- **C — `identity_document`:** ID document images collected for special verification steps.
- **D — `identity_ocr_text`:** data derived from C; may contain ID numbers.
- **E — `verification_status`:** minimal outcome from verification activity.
- **F — `support_tickets`:** status, messages, attachments, assignee.
- **G — `analytics_report`:** weekly ticket and order counts.
- **H — `rag_chunks`:** search data from F and parts of D, with chunks lacking ACL/tenant bindings.

Transfer points:

1. Shipping partner webhook receives all of A+B on every order status change.
2. Verification partner needs only status E, yet the API sends C+D+E.
3. BI job copies full A+B+F nightly to compute report G.
4. AI provider is called with all of F and D to answer "is my ticket finished?"
5. Debug logs record raw webhook payloads; DLQ stores retry copies for weeks.
6. CSV exports for operations contain hidden column `identity_document_ref`.
7. OCR vendor holds input/output copies, backups, and subprocessors; retention terms unverified.
8. API lets clients pass arbitrary `fields` and checks only login status.

### Tasks

1. Build a **data transfer inventory** for all eight points: source, recipient, activity, labels, purpose, fields, scope, channel, timing, and copies.
2. Propose **separate contracts** for the shipping partner, verification partner, BI, and chatbot; avoid one shared full-customer schema.
3. Write an SQL query fetching only fields needed for order status webhooks, with verified tenant/resource scoping; explain supplementary policy checks.
4. Propose event schemas and handling for CDC deltas/retries/DLQs without retaining excess payloads.
5. Analyze cases where **aggregates, masked fields, or opaque references** apply, and when references should not be sent.
6. Explain why **TLS, hashing, or tokenization** alone do not prove valid sharing or anonymous data.
7. Design PEP/PDP and destination allowlists; explain system behavior when recipient metadata or source labels are missing.
8. Provide at least three positive tests, six negative tests, and two tests covering retention/deletion/restore.
9. Author a YAML transfer contract specifying owner, purpose, recipient, fields, scope, frequency, retention, and review evidence.
10. Create a migration plan that avoids breaking valid consumers and addresses raw copies already sent to vendors/BI/logs.

### Suggested answers

| Flow | Suggested minimal data | Key conditions |
|---|---|---|
| **Delivery** | `order_ref`, status, delivery details strictly needed per stage | Exclude ID docs, support history, other tenants' orders |
| **Verification** | `request_ref`, `verification_status` if partner needs only outcome | Omit C+D; reassess if provider genuinely needs OCR input |
| **BI** | Aggregated counts/values by approved period and groups | Block small-group inference; avoid copying full A/F |
| **Status chatbot** | Status outcome for authorized case | Fetch directly via API; avoid sending all of F/D to models |
| **Logs/DLQ** | Error metadata, minimized event schemas | Do not log raw payloads; controlled TTL/retries |
| **CSV** | Approved columns only, no hidden source PII | Inspect real output files, links, and recipients |
| **OCR vendor** | Only inputs/fields truly needed for verification activity | Purpose, subprocessors, regions, retention, delete/return |
| **Field-select API** | Server-side views/allowlists | Clients cannot add raw identity fields |

**Positive tests:** delivery webhook includes exact needed fields and exact order/tenant; verification partner gets only in-scope E; BI receives approved aggregates.

**Negative tests:** webhook emits `identityOcrText`; API accepts `fields=all`; other-tenant client fetches order; CSV contains hidden column; AI prompt includes out-of-purpose OCR text; DLQ/logs store raw secrets; unapproved new partner receives events; dashboard query infers single-person group.

**Lifecycle tests:** when C/D are deleted per policy, check copies sent to OCR, BI, logs, indexes, and backups; upon restoring old snapshots, reapply current policies and prevent re-emitting broad webhooks.

### Self-check questions

- Can a transfer be called "minimal" merely because the payload is TLS-encrypted?
- Does sending few columns across all tenants achieve minimization?
- Are stable tokens or hashes always anonymous data?
- Is sending `documentRef` automatically safe if URLs are public or grants long-lived?
- Does a `DELIVERED` event prove the processor deleted all copies?
- Can RAG inject unauthorized chunks into prompts and ask the model not to disclose them?
- Does stopping sending a field today delete data sent to warehouses/partners yesterday?

All seven answers are **no**. Verify content and context at every egress path, recipient permissions, purposes, and the lifecycle of every copy.

## Key takeaway

**Data transfer minimization means transferring only the data genuinely necessary for an authorized purpose and recipient, at the right scope, granularity, frequency, and duration.** Achieving it requires **transfer flow inventories, recipient/purpose contracts, row filtering, field projection, sender-side data-reduction transforms, authorization and egress checks, and testing actual schemas**. Transport encryption is essential in many contexts yet **never substitutes for sending less information**. Systems must also govern retries/DLQs, exports, logs, backups, BI, processors, and AI/RAG while tracking retention, rectification/deletion, and generated copies. The ultimate goal is not merely shrinking payload bytes, but **minimizing excess information any party can know, hold, link, or reuse**.
