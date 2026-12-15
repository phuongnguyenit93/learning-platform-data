# Audit data access

## Learning objectives

After this lesson, learners can:

- Explain **audit data access**: recording in a controlled way actions of reading, querying, exporting, updating, deleting, sharing, decrypting, or resolving mappings so you know **who or which system did what to which data, for what purpose, when, and with what outcome**.
- Distinguish **access control**, **authorization decisions**, **application logs**, **database audits**, **security monitoring**, **data lineage**, and **audit trails**; never treat an HTTP access log as complete proof that data was read or deleted.
- Define **audit scope by classification level and risk**: data objects, field groups, record counts, environments, privileges, actors, sensitive actions, and denied access attempts.
- Design **audit event schemas** capturing identity, actor/delegation, purpose, asset, action, decision, execution outcome, timestamp, trace reference, and policy version while **omitting raw payloads, credentials, or unneeded personal data** from the audit store.
- Select event emission points across **APIs/services, databases, export jobs, BI, object storage, log queries, token vaults, and third parties** to close blind spots, limit duplication, and preserve performance.
- Protect **completeness, integrity, availability, access rights, and lifecycles** of audit trails; understand limits of asynchronous logging, in-transaction auditing, queues, retries, out-of-order events, and storage systems.
- Use audits to verify **least privilege, field/row scope, purpose limitation, and minimization**, detecting bulk access, cross-tenant queries, anomalous exports, break-glass uses, and re-identification.
- Build **Java/Spring Boot, SQL, YAML/JSON, Mermaid, test matrix, case study, and hands-on exercise examples** aligned with classification, collection/sharing limits, retention, deletion, logs, backups, and testing.

## 1. What is audit data access?

**Audit data access** is the process of generating, preserving, reconciling, and using **structured evidence of operations accessing or processing data** to answer:

- **Who:** which human, workload, service account, job, or partner acted?
- **What:** read, search, edit, export, download, decrypt, share, or delete?
- **Which data:** which asset, data group, and record/field scope were involved?
- **Why:** which business purpose or authorized task applied?
- **When and where:** timestamp and which system/environment boundary?
- **Authorized?** which policy evaluated permissions, with what decision?
- **What happened?** did the operation actually succeed, fail, return no match, or get denied?
- **Evidence quality:** can events be verified, traced, and protected from tampering/deletion?

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, auditing serves not only security, but also uncovers **data access broader than needed**: a BI team viewing phone numbers when needing only statistics, a partner reading unassigned orders, or an operator exporting raw data while debugging.

> **Principle:** **Audit data usage, never duplicate data in order to audit.** The audit trail itself must be classified, access-restricted, protected against over-collection, and governed by retention/deletion policies.

### 1.1. A minimal example

A Shipping Worker is tasked with fetching delivery details for an **assigned shipment**. Instead of logging:

```text
INFO user=... retrieved shipment with name, phone, address, note, full DTO
```

emit a controlled audit event:

```json
{
  "event_type": "data_access",
  "event_version": 2,
  "actor_ref": "svc-shipping-worker",
  "actor_type": "SERVICE",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "asset_ref": "orders.shipping_details",
  "action": "READ_FIELDS",
  "field_categories": ["recipient_contact", "delivery_address"],
  "object_scope_ref": "SHIP-TEST-007",
  "authorization_decision": "PERMIT",
  "execution_outcome": "SUCCESS",
  "record_count": 1,
  "occurred_at": "2026-11-30T08:00:00Z",
  "policy_version": "shipping-access-v3",
  "request_ref": "REQ-TEST-101"
}
```

All values are **simulated** and do not point to a real system. The event contains no names, phones, addresses, access tokens, cookies, or full SQL parameters. However, **shipment IDs or request references can still link to an individual**, so audit logs also require appropriate permissions and retention.

### 1.2. Auditing does not mean always storing one row per record

For an export of thousands of records, logging every record can create a massive **secondary identifier store**. Events can record the **export job, query, dataset, field contract, authorized scope, and record count**, while retaining the ability to resolve affected lists in a restricted store **only when genuinely needed**.

For especially sensitive actions like **reversing a pseudonym back to an identity** or reading a personal record for support, object-level detail may be needed. **Audit granularity must follow purpose, risk, obligations, and investigative needs**, never defaulting to a single mode.

## 2. How audit data access relates to access control

**Access control** decides and enforces “is access permitted?”. **Auditing** records evidence of “which decision was made and what operation occurred?”. Both are needed and **neither replaces the other**.

| Activity | Function | Example |
|---|---|---|
| **Authentication** | Identify human/workload | Verify Carrier A identity |
| **Authorization** | Decide permissions by role/object/field/purpose | Carrier A may view assigned orders |
| **Policy enforcement** | Block or constrain operations | API returns only approved projection |
| **Access audit** | Record decision and outcome | Carrier A read one shipment, outcome=success |
| **Detection/monitoring** | Spot anomalous behavior | Same carrier read volume spikes |
| **Access review** | Review permissions and actual data usage | Is export permission still needed? |
| **Incident response** | Investigate and remediate impact | Scope which data was read or exported |

### 2.1. Authorized does not mean succeeded

A request may receive `PERMIT` while the database fails and **returns no data**. Conversely, a permitted query returning **0 rows** differs from one returning 1,000 rows. Separate:

- `authorization_decision`: `PERMIT`, `DENY`, `INDETERMINATE` per policy.
- `execution_outcome`: `SUCCESS`, `FAILURE`, `NO_MATCH`, `PARTIAL`, `NOT_EXECUTED` in business terms.
- `records_returned` or verified scope when accurately measurable.

Never log `data_access_success=true` right after checking permissions before knowing the actual execution outcome.

### 2.2. Denied attempts also carry value

Attempts to access another tenant, export without rights, or resolve pseudonyms out of purpose are signals worth investigating, even though data was **not disclosed**. Still, `DENY` events must neither reveal others’ names/IDs to callers nor copy raw requests into logs.

A system may audit both **attempts** and **outcomes**, linked by event ID/correlation to avoid miscounting one operation as two accesses.

### 2.3. Auditing cannot fix broken authorization

If an endpoint allows reading every record and writes extensive audit logs, data is still exposed. **Server-side enforcement, object-level authorization, field projections, export limits, and purpose controls** must block improper actions beforehand; auditing is the layer for proof, detection, and accountability.

## 3. Distinguishing access logs, security logs, database audits, and audit trails

| Log/function type | Typically records | Limitations |
|---|---|---|
| **HTTP access log** | URL path, status, method, duration | Unclear what data backend read; URLs can leak sensitive data |
| **Application operational log** | Errors, timings, event codes, request refs | May miss actor/purpose/object; not automatically sufficient evidence |
| **Authorization decision log** | Request context, policy, permit/deny | Permit does not prove query ran and data reached caller |
| **Database audit** | Connections, query/object access, DDL/DML per DBMS | Hard to know real business purpose/partner if only seeing service account |
| **Object storage access log** | Get/Put/Delete object, caller, key/bucket | Misses end users when all traffic routes through a shared backend |
| **Export/job audit** | Who downloaded/exported, contract, row count, destination | May miss copies made post-download |
| **Token vault/decryption audit** | Who invoked mapping lookups/decryption | Reflects one layer; misses cached copies |
| **Access audit trail** | Business-meaningful events correlated across layers | Requires coverage, integrity, retention, and investigative design |
| **SIEM/alerts** | Behavior correlation and alerting | Does not replace source logs or intact evidence |

### 3.1. Requests do not always equal data access

For example, `GET /shipments/SHIP-TEST-007` may be blocked before the DB, served from cache, or query the DB and return 404. An HTTP 200 line **does not prove** the recipient read personal data if the response returned only summary status; conversely, an API erroring mid-stream may still have exposed some records.

Place audits at **business boundaries that actually know field and object scopes**, while pairing DB/storage audits for non-application access paths.

### 3.2. Database audits lack full business context

A database may see only `svc-orders` executing queries. If 100 staff and 5 partners route through that service, knowing who issued a command requires **correlating with verified backend context**.

Never embed user tokens/secrets into SQL comments for tracing. Use **safe request/job references, controlled session contexts, audit services, and correlation IDs** supported by the platform and protected against spoofing.

### 3.3. Audit logs differ from data lineage

**Data lineage** shows which sources transformed into which downstream assets; **access audit** shows who performed or attempted operations on an asset in which context.

An export may need both:

- Lineage: `orders.shipping_details → carrier-export-v2`.
- Audit: `actor=export-service, recipient=Carrier-A, approved-field-contract=v2, rows=42, outcome=success`.

Never confuse a data-flow diagram with proof of actual access or deletion.

## 4. Audit purposes and scope must be defined upfront

An organization may audit to:

1. **Verify permission enforcement:** catch wrong-object/tenant/field reads or overly broad grants.
2. **Account for personal/sensitive data operations:** who accessed authorized data and why.
3. **Detect anomalies:** bulk exports, mapping lookups, off-hours access, abused service accounts.
4. **Investigate incidents:** determine actors, assets, timelines, and potentially affected scope.
5. **Review minimal data needs:** assess whether roles and workflows actually require accessed field groups.
6. **Govern vendors and sharing:** detect recipient flows outside policy.
7. **Protect integrity:** log edits, permission changes, policy edits, and lifecycle actions.
8. **Verify retention/deletion:** distinguish requests, executions, and per-target outcomes.

**The audit purpose** is itself a data-processing purpose requiring governance. Never collect boundless staff or customer activity histories merely because “it might be useful later.”

### 4.1. Deciding coverage levels

| Operation type | What to consider auditing | Granularity to evaluate |
|---|---|---|
| Reading identifiable delivery records | Actor, authorized order, field groups, purpose, outcome | Per case/object when risk warrants |
| Accessing aggregated BI metrics | Workload, dataset, query type, outcome | Per job/query; no need per row |
| Bulk exporting personal data | Actor, recipient, contract, row/field scope, count, outcome | Detailed and tightly controlled |
| Detokenization/re-identification | Caller, workflow, purpose, object scope, decision | High-assurance audit |
| Reading mapping vaults/key uses | Workload, operation, safe key/mapping reference | Separate audit access, anomaly alerts |
| Writing/updating/deleting source data | Object scope, actor, version, action/result | Can link to change audits |
| Modifying access/retention policies | Who changed, version, scope, approvals | Integrity protection and reviews |
| Querying sensitive-data logs | Querying user/job, index/asset, scope, exports | Prevent “audit system as bypass” |
| Backup downloads/restores | Actor, asset/snapshot ref, environment, outcome | Especially restores into broader rights |
| Partner API reads | Recipient identity, scope, batches/records, policy | Distinguish tenants/recipients |
| Denied/failed attempts | Decision, reason code, sufficient source context | Omit passwords or raw inputs |

### 4.2. Risk-based principles; do not log everything identically

Recording every row read in a high-throughput system creates huge data volume, cost, exposure surface, and monitoring risk. Conversely, **random sampling** across all sensitive lookups can miss required evidence.

Decide explicitly **which event categories require 100% coverage**, which can be aggregated/minimized or sampled acceptably, and what **audit pipeline assurances** apply. Never invent fixed retention numbers or universal sampling ratios.

## 5. Inventory: knowing at which layers data is accessed

Build a data inventory covering **plaintext paths** and **reference-only paths**, including:

- UI/mobile/web clients; API gateways and backends.
- Service-to-service calls, batch/cron jobs, admin endpoints.
- SQL/NoSQL databases, views, procedures, and direct consoles.
- Caches, search indexes, object storage, media/file downloads.
- Event buses, queues, DLQs, replay tools.
- Data warehouses, BI, notebooks, query consoles, CSV exports.
- Tokenization/mapping vaults, KMS/decryption services.
- Logs, tracing, APM, SIEM, security analytics.
- Backups, snapshots, archives, DR restores.
- Vendors, support tools, data processors, onward sharing.
- Staging/test environments and exceptions using production data.

### 5.1. Data categories and classification

An asset may contain:

| Data category | Examples | Audit considerations |
|---|---|---|
| Direct personal identifiers | Name, phone, email, address | Who viewed plaintext and for what purpose |
| Indirect identifiers | Order ref, customer ID, IP, session ID | Can it link to individuals via other sources? |
| Transaction/financial | Transaction ID, amount, status | Who read/exported and any unauthorized edits |
| Behavioral/inferred | Clickstreams, scores, histories | Profiling/cross-purpose joins |
| Credentials/secrets | API tokens, cookies, private keys | Never place raw values in audit payloads |
| Confidential business data | Internal pricing, policies, models | Exports and recipient permissions |
| Free text | Delivery notes, tickets, forms | Can hold unpredictable sensitive data |
| Audit metadata | Actor ID, asset, timestamp, purpose | Can itself be linkable/sensitive data |

**Classification labels** like `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` are illustrative organizational taxonomies; labels do not themselves answer whether data may be processed for a specific purpose.

### 5.2. Do not look only at the source DB

An engineer barred from querying `orders` might still pull full requests from a log collector or read snapshots. Threat models must inspect **all copies, derived stores, and admin/debug access**, never assuming good API controls cover all data.

## 6. Data flows and trust boundaries of access auditing

```mermaid
flowchart LR
    U[User / Caller] --> G[API Gateway]
    G --> A[Application + Authorization]
    A --> D[(Business Database)]
    A --> C[(Cache / Search)]
    A --> E[Export / Partner Adapter]
    A --> V[Token Vault / Decrypt Service]
    A --> Q[Audit Event Producer]
    D --> B[DB Audit Adapter]
    E --> Q
    V --> Q
    B --> Q
    Q --> K[(Durable Audit Queue)]
    K --> P[Validation / Privacy Filter]
    P --> S[(Protected Audit Store)]
    S --> M[Security Detection / SIEM]
    S --> R[Authorized Audit Reviewer]
    D --> X[(Backup / Archive)]
    E --> T[Approved Recipient]
```

This diagram is an **illustrative architecture**, not proof that every system needs a central queue or service. What matters is binding **business-level intent** to actual operations and knowing **which audit events could drop when a component fails**.

### 6.1. Trust boundaries to examine

| Boundary | Risk | Verification question |
|---|---|---|
| Client → API | Caller spoofs purpose/tenant/actor | Are identity and purpose fetched from trusted sources? |
| Application → database | Direct queries/service bypasses | Do DB audits and IAM cover this path? |
| Service → audit queue | Events dropped, altered, duplicated | Are delivery/idempotency, schemas, and permissions enforced? |
| Audit queue → collector | Collector tampers or holds raw payloads | Filtering, integrity, validation, data minimization? |
| Audit store → SIEM | Overly broad query rights, vendor egress | Field projection, retention, export controls? |
| App → partner | Out-of-purpose access, re-exports | Recipient-specific access and audits? |
| Prod → test/DR | Copying live data or PII-bearing audit logs | Synthetic fixtures, separate credentials, restore reviews? |
| Security admin → audit store | Admin deleting/editing own evidence | Separation of duties and tamper-evidence? |

### 6.2. Correlation is not identity guessing

A `request_ref` links API events to DB/storage events, yet does not itself prove the end user. Identity chains must anchor in verified **authenticated principals**, service accounts, effective actors, and delegations—never trusting client-supplied `X-User-Id`.

## 7. Identifying actors, subjects, recipients, and delegations

Many actions are not triggered directly by one user click:

- A worker reading data to fulfill an order.
- A batch job exporting data to a partner.
- A Support Agent using a controlled “view as user” feature.
- An admin accessing under break-glass mode.
- A warehouse query running via a shared service account.
- A service decrypting a field before sending a response.

### 7.1. Distinguishing identities

| Concept | Meaning | Example |
|---|---|---|
| `authenticated_actor` | Identity verified at boundary | `svc-shipping` or support agent |
| `effective_actor` | Principal whose rights/decision apply | Support agent handling case |
| `initiating_actor` | Person/event starting the chain | User clicking “export,” authorized scheduler |
| `service_identity` | Workload calling target system | `svc-report-exporter` |
| `recipient_ref` | Destination/receiving party | Carrier A or approved bucket |
| `subject_scope_ref` | Individual/entity whose data is accessed | Shipment ID or reviewed customer pseudonym |
| `purpose_ref` | Authorized business goal | `P-DELIVERY`, `P-SUPPORT-CASE` |
| `delegation_ref` | Verified proxy/delegation authority | Case-based support delegation |

### 7.2. On-behalf-of chains

If the API Gateway authenticates a person, the backend calls a service, and the service queries the database, **both the service account and originating actor** may require auditing—without putting bearer tokens or secret-bearing delegation strings into events.

Chains should be minted by trusted infrastructure and transmitted over approved mechanisms with bound context and anti-spoofing.

### 7.3. Never log permissions based on self-asserted claims

Headers like `purpose=P-SUPPORT` or bodies like `audited=true` do not make access valid. Audits may record **requested purpose** yet must distinguish it from **approved/effective purpose** resolved by the policy server. Log only info needed for analysis, never raw headers.

### 7.4. Shared accounts break accountability

Multiple people sharing `admin` or one API key across an entire vendor makes audits unable to tell who acted. Prefer **individual identities, per-recipient workload identities, scoped rights, approvals on sensitive actions, and traceable ownership**.

Never use the existence of an audit table as an excuse to tolerate uncontrolled shared credentials.

## 8. Designing a right-sized audit event schema

A structured event must be **investigatively sufficient without holding source payloads**.

### 8.1. Recommended fields

| Group | Attributes | Minimization notes |
|---|---|---|
| Identity | `event_id`, `event_version` | Independent IDs; never encode personal data into IDs |
| Time | `occurred_at`, `recorded_at` | Distinguish operation time from collector ingest time |
| Actor | `actor_ref`, `actor_type`, `workload_ref` | Avoid raw emails, credentials; restrict mapping rights |
| Delegation | `initiating_actor_ref`, `delegation_ref` | Only when delegation workflows apply |
| Purpose | `effective_purpose_ref`, `case_ref` | Trusted sources only; never trust self-asserted claims |
| Asset | `asset_ref`, `data_category`, `classification_ref` | Labels verified against policy |
| Scope | `object_scope_ref`, `field_categories`, `record_count` | Never copy field values or raw result sets |
| Action | `action`, `recipient_ref` | Distinguish read/search/export/resolve/delete |
| Authorization | `policy_ref`, `policy_version`, `decision`, `reason_code` | Store no secrets in policy contexts |
| Result | `execution_outcome`, `error_code` | Permit differs from success; avoid raw exceptions |
| Correlation | `request_ref`, `trace_ref`, `job_ref` | Avoid raw URLs/queries holding PII |
| Origin | `service_ref`, `environment`, `source_system` | Do not log IP by default unless needed |
| Integrity | `schema_version`, `writer_identity`, `ingest_status` | Supports provenance checks |

This is a **candidate field set**; not every event must carry all fields. A denied request may lack a record count; a batch export carries a job ref and field contract instead of per-person object refs.

### 8.2. Illustrative JSON audit event

```json
{
  "event_id": "AUD-TEST-1008",
  "event_version": 2,
  "event_type": "DATA_ACCESS",
  "occurred_at": "2026-11-30T08:30:00Z",
  "recorded_at": "2026-11-30T08:30:01Z",
  "actor": {
    "ref": "support-agent-TEST-7",
    "type": "HUMAN",
    "workload_ref": "support-api"
  },
  "context": {
    "purpose_ref": "P-SUPPORT-CASE",
    "case_ref": "CASE-TEST-072",
    "environment": "test",
    "request_ref": "REQ-TEST-501"
  },
  "data": {
    "asset_ref": "orders.shipping_details",
    "data_categories": ["contact", "address"],
    "classification_ref": "CONFIDENTIAL",
    "object_scope_ref": "SHIP-TEST-007",
    "field_contract_ref": "support-shipping-v2"
  },
  "operation": {
    "action": "READ_FIELDS",
    "authorization_decision": "PERMIT",
    "execution_outcome": "SUCCESS",
    "record_count": 1
  },
  "policy_ref": "support-case-access-v3",
  "audit_schema_version": 2
}
```

IDs and actors are **simulated**. Never include phone numbers, addresses, names, ticket contents, identifying IPs when unnecessary, raw queries/bodies, cookies, or tokens.

### 8.3. Indirect data can still be sensitive

`object_scope_ref` and `case_ref` can join back to databases or reveal an individual’s involvement in a process. Audit stores must be **classified and access-restricted**, never claimed “anonymized” merely for using IDs.

Scoped pseudonyms or one-time tokens can help, provided **mapping vaults, validity windows, and investigative resolution** are assessed. Never treat unsalted/unkeyed hashes of emails/phones as proof of anonymization.

## 9. Data minimization when auditing itself collects data

Auditing easily turns into a **second record store** if it captures before/after values, raw SQL parameters, serialized objects, or response bodies.

### 9.1. Field selection workflow

1. Identify the **investigative questions** that must be answered.
2. List **minimal metadata** to verify permissions, scope, and outcomes.
3. Evaluate whether **field names/categories** can replace field values.
4. Choose granularity: **per object, per request, per job, or aggregate**.
5. Limit identifiers, exact timestamps, and linkability where unnecessary.
6. Define retention, readers, purposes, and copies for the audit log itself.
7. Test **error paths, retries, framework logging, and exports** to verify zero raw payloads.
8. Re-review whenever schemas or investigative purposes change.

### 9.2. What to log and what not to log

| Scenario | Suitable audit data to consider | Should not be logged by default |
|---|---|---|
| Reading phone number for delivery | Asset, purpose, order scope, field category, outcome | Real phone number and address |
| Looking up support info | Case ref, actor/delegation, object ref, field contract | Full ticket text or other users’ data |
| BI exports | Query/export job, dataset, field set, row count, recipient | CSV file and all row values |
| Changing preferences | Actor/workflow, field ID, source/version, decision | Excess raw history or unprotected consent evidence |
| Decrypting data fields | Caller, purpose, key/mapping ref, scope, outcome | Plaintext and key material |
| Denied access | Actor, resource category, policy, reason code | Passwords, tokens, unneeded raw params |
| Data deletion | Job, scope, policy version, target outcomes | Full deleted record |
| Debugging errors | Correlation ref, error code, service, attempt | Stack traces holding request bodies/secrets |

### 9.3. Do not confuse “metadata-only auditing” with inability to investigate

In some scenarios, organizations may need **detailed references to processed data versions** or evidence inside a restricted vault with explicit time limits and purposes. That does not justify dumping full raw payloads into every audit event.

Separate **operational audit metadata** from **case-specific evidence vaults**, each with its own owner, permissions, integrity controls, and retention.

### 9.4. Never put personal data into metric labels

Avoid `data_access_total{email="...", customer_id="..."}` because metrics systems are broadly accessible, explode in cardinality, and resist selective deletion. Use reviewed dimensions such as `asset_type`, `action`, `decision`, `service`, or `reason_code`.

## 10. Auditing by field, row, object, and batch

### 10.1. Object-level auditing

When a Support Agent opens an order, recording by **order/case** instead of each field value may suffice. For sensitive data, record `field_categories` or `field_contract_ref` to know which class of info was returned.

**Object-level authorization** must execute before reading; audits must never expose others’ objects in responses upon denial.

### 10.2. Row-level auditing

When a query can return hundreds of individuals, logging `query executed` alone misses scale. Record **actual rows returned** or exact batch scope where feasible, alongside field contracts and approved filters.

Never build unbounded `all_customer_ids` arrays inside audit logs unless justified with dedicated protected storage and lifecycles.

### 10.3. Field-level auditing

Certain field groups warrant special attention: **contact details, credentials, financial identifiers, sensitive classifications, or raw behavior**. To evaluate separate rights, logging **field categories/projection versions** is often preferable to logging values.

A contract change adding `recipient_phone` to an endpoint-audited API must trigger review; otherwise audits will miss **widened field scope**.

### 10.4. Batch/export auditing

An export should record:

- Actor and approver if applicable.
- Verified purpose and recipient.
- Asset/field contract version.
- Row scope filters and **measured** record counts.
- Timestamps and protected file/object references.
- Execution state, including `PARTIAL` when streams cut off mid-way.
- Download rights, TTL, and download events.
- Lifecycle, destination, and copy-audit details where applicable.

If an export aborts after writing part of a file, never log “0 data transferred” merely because the job marked `FAILED`.

## 11. Where to emit audit events in the architecture

### 11.1. API gateways

Good for authentication, transport, request metadata, and boundary denials. However, gateways usually **do not know which fields the DB returned** or deep service-level business authorization results.

Never let gateways log full query strings, `Authorization` headers, cookies, or raw bodies merely for auditing.

### 11.2. Application/service boundaries

Best for capturing business purposes, actors, objects, field projections, and authorization decisions. Place audits **where permissions are verified and outcomes are known**, not merely via controller annotations.

Inspect paths bypassing controllers: scheduled jobs, message consumers, admin CLIs, and batch exports.

### 11.3. Databases

DB audits help capture direct SQL, privileged consoles, and app-bypass operations. Yet they can be high-volume and **miss effective business actors** when callers share pools/service identities.

Configure coverage based on the actual DBMS, sensitive data/queries, DBA rights, and never log parameter values. **Never assume a SQL `SELECT` on a view means every row was exported externally.**

### 11.4. Object storage and file downloads

Audit `GET/PUT/DELETE` on objects, download links, signed URL issuances/uses, and cross-account accesses. Files can contain personal data even with random filenames. Never put emails/phones into object keys.

If signed URLs permit downloads without user identities at object storage, correlate with **URL-issuance events** and expirations; limits remain on proving who ultimately used a forwarded link.

### 11.5. Analytics/BI

Audit dataset queries, jobs/notebooks, identities, purposes, field scopes, exports/downloads, and raw-zone accesses. Never treat a dashboard displaying aggregates as proof clients/connectors cannot download raw data.

### 11.6. Tokenization, encryption, and re-identification

Audit calls to `resolve_pseudonym`, `decrypt_sensitive_field`, bulk mapping reads, and key usage where appropriate. Separate key-administration roles from bulk record-reading roles; key usage logs must not hold plaintext/keys.

### 11.7. Backups, DR, and testing

Audit snapshot creation/reads/exports/restores, backup key accesses, restore environments, privileged operators, and reprocessing. When restoring old data, **reconcile retention/deletion/permission states** before normal use resumes.

## 12. Ensuring audits reflect actual operations

### 12.1. Pre-action and post-action events

Distinguish:

```text
ACCESS_ATTEMPTED → AUTHORIZED / DENIED
                     ↓
                DATA_OPERATION
                     ↓
            SUCCESS / NO_MATCH / PARTIAL / FAILURE
```

Not every system needs three separate events. One outcome event or correlated events can work, provided you explicitly define **what each event proves**.

### 12.2. Read auditing differs from write auditing

**Writes** can use a transactional outbox in the same transaction as business mutations to avoid dropped events. **Reads** usually do not mutate the DB, so you cannot simply “write audit in the same transaction” with identical atomicity over bytes already returned to callers.

For sensitive reads, design commensurate assurances, such as:

- Checking audit-path readiness before executing.
- Sending events to a durable channel per policy before/after operations with correlation.
- Recording accurate result events, retries, and deduplication.
- Avoiding streaming data out before verifying mandatory audit preconditions if required by design.
- Monitoring **audit gaps** and defining operational handling when queues/collectors fail.

Never claim “exactly-once auditing” merely from using a message broker; delivery, consumers, storage, and reconciliation determine actual guarantees.

### 12.3. Audit writer failures: never fail-open arbitrarily

When auditing is mandatory for actions like bulk exports, decryption, or break-glass, an unavailable audit pipeline may justify **denying or deferring the action** per policy. For lower-risk or essential operations, use durable queues, approved fallbacks, and alerts.

Balance **availability and risk**—avoiding blanket fail-closed that halts every service, while never silently dropping audits for sensitive operations and claiming they were audited.

### 12.4. Idempotency and duplicate events

Requests retry, or producers re-send after timeouts. Use `event_id` and idempotent ingestion; do not double-count duplicates for a single real operation, yet never **collapse two distinct reads** merely because a client reuses a self-supplied request ID.

### 12.5. Event ordering and clock skew

Distinguish `occurred_at` on the emitter from `ingested_at` at the collector. Where ordering matters, use scoped versions/sequences and managed clocks. Never state with certainty “actor X acted before Y” solely from timestamps across unsynchronized hosts.

## 13. Controlled audit pipeline architecture

```mermaid
flowchart TD
    A[Trusted Application / DB / Object Source] --> B[Audit Event Validation]
    B --> C{Matches schema and allowlist?}
    C -->|No| X[Reject / Quarantine metadata + alert]
    C -->|Yes| D[Authenticated audit producer]
    D --> E[(Durable Queue / Outbox)]
    E --> F[Deduplication + provenance check]
    F --> G[Integrity-controlled audit storage]
    G --> H[Detection and correlation]
    G --> I[Authorized review / investigation]
    G --> J[Retention and lifecycle job]
    J --> K[Verification / hold handling]
```

### 13.1. Audit producers must be authenticated

If any system can submit `actor=admin, decision=DENY`, attackers can **poison evidence or flood false positives**. Producer identities, topic/write ACLs, schema validation, authentication, and provenance are mandatory.

Never trust a `trusted=true` payload field as proof the producer is authorized.

### 13.2. Schema registries and event evolution

Audit schema V2 adding `recipient_ref` may leave V1 consumers unable to store it. Require schema compatibility tests, versions, meaningful defaults, and alerts on missing required fields.

Never silently coerce `decision=null` to `PERMIT` or `unknown` to `PUBLIC`.

### 13.3. Invalid data in audit events

If a producer accidentally leaks a raw phone/address into `object_scope_ref` or `error_code`, privacy filters should detect/strip it and alert the owning team. Yet **collector-side filtering does not absolve source minimization**: upstream buffers/queues already held the raw value.

Never dump rejected events into a broadly accessible “quarantine log” creating another leak.

### 13.4. Retention for retries/DLQs

Audit queues, retry stores, and DLQs also have lifecycles, owners, and permissions. An event carrying sensitive metadata can linger in a DLQ longer than the main audit store. Enforce policies, backlog alerts, and error handling without breaking integrity.

## 14. Protecting integrity against unauthorized editing/deletion

An audit trail is valuable only when investigators have grounds to trust it **has not been arbitrarily altered** and know any data gaps.

### 14.1. Controls to combine

- **Append-only design** for events governed by retention policies.
- **Role separation** among event emitters, business data admins, audit readers, and retention editors.
- **Access controls** restricting editing/deleting, exporting, and querying audits.
- **Tamper-evident mechanisms** such as hash chaining, signatures, or digest checks where appropriate.
- **Trusted ingestion metadata**, source identities, sequences, and consistency checks.
- **Storage protections** like immutable/WORM settings if platform and policies fit.
- **Backups/recovery, replication, and monitoring** to prevent data loss or downtime.
- **Regular verification** tracking missing events, ingestion gaps, and schema drift.

Never claim hash chains or WORM are absolute proof: if a compromised producer **never emits the event in the first place**, intact storage still lacks that history.

### 14.2. Append-only does not mean forever retention

An append-only audit store still requires **retention, archival/deletion policies, and justified exceptions**. Tamper-evidence and retention compliance must coexist.

### 14.3. Protecting audits from the audited operators

A DBA who edits the customer DB might also want to erase DB audits. If one account holds full control over both stores, evidence lacks independence. Consider **separation of duties, forwarding logs across security boundaries, reviewed privileges, and alerts on audit config changes**.

### 14.4. Integrity and confidentiality matter equally

Audit logs can reveal that an employee opened a sensitive case or an individual appears in a dataset. Restrict reads, mask by role, audit **accesses to the audit log itself**, and apply purpose-driven retention.

## 15. Retention and classification of audit data

### 15.1. The audit trail is a separate asset

Audit logs usually have their own **purpose, owner, classification, access policy, retention trigger, and copies** distinct from the accessed business data.

For instance, an access event logs reading a shipping address. It does not automatically retain **the exact same day count** as the source address; nor should it be kept forever. Assess investigative/control needs and applicable obligations.

### 15.2. Illustrative metadata policy

```yaml
audit_policy_id: DATA-ACCESS-AUDIT
policy_version: 2
status: example_only

scope:
  event_types:
    - data_read
    - data_export
    - sensitive_field_decryption
    - pseudonym_resolution
    - privileged_direct_query
    - retention_deletion_action
  covered_assets:
    - orders.shipping_details
    - analytics.raw_events
    - identity.mapping_vault

classification:
  reference: company-data-classification-policy
  audit_data_is_sensitive: true

collection:
  event_schema: data-access-audit-v2
  policy_ref_required: true
  fields_are_allowlisted: true
  raw_payload_collection: prohibited_by_default
  secrets_collection: prohibited

access:
  writer: authenticated_workloads_only
  reviewer: authorized_security_or_governance_roles
  export_permission: separate_approval
  admin_write_delete: restricted_and_monitored

lifecycle:
  retention_trigger: trusted_event_occurred_at
  retention_schedule_ref: approved-audit-retention
  hold_workflow_ref: authorized-case-scoped-hold
  archive_policy_ref: approved-audit-archive
  deletion_verification: required_by_scope

verification:
  source_coverage_review: required
  integrity_checks: enabled_in_approved_design
  schema_and_privacy_tests: required
  last_verification_state: pending
```

Values are **hypothetical references**, not automatically enforced configs and not claims of satisfying any specific legal standard.

### 15.3. Retention anchors and exceptions

Anchors may start at event time, case closure, or another approved trigger. If an audit trail is held for an investigation, apply holds **scoped by case/asset** with owners and release rules.

Never use an unprivileged app flag `LEGAL_HOLD=true` to halt deletion permanently.

### 15.4. Deleting source data does not automatically erase audit trails

A valid correction/deletion/restriction request can span multiple assets; assess **what minimal audit evidence must remain under obligations/exceptions**, and whether it can be minimized, restricted, deleted, or pseudonymized. Never wipe audit trails recklessly “to leave no trace,” nor retain raw PII inside audits indefinitely.

### 15.5. Backups and restores

Audit store snapshots require integrity, encryption, and dedicated controls. On restore, reapply **retention/deletion/hold states** and handle expired data; never let old snapshots “resurrect” expired audit events or policy-violating permissions.

## 16. Authorizing access to audit logs and monitoring log views

### 16.1. Illustrative roles

| Role | Permissions to consider | Not permitted by default |
|---|---|---|
| **Business Owner** | View aggregated access reports by asset/purpose | Read every event with subject IDs |
| **Security Analyst** | Investigate scoped events within cases | Bulk export all audit records |
| **Data Governance/Privacy Reviewer** | Inspect policies, minimization, and risk | View plaintext data unnecessarily |
| **SRE** | View pipeline health, backlogs, error codes | View company-wide sensitive event contents |
| **Audit Producer Service** | Write events matching schemas/topics | Edit/delete emitted events |
| **Audit Storage Admin** | Manage infrastructure per permissions | Read/decrypt all records or disable audits by default |
| **Incident Responder** | Query within authorized incident scope/time | Reuse data for other purposes post-investigation |
| **External Auditor** | Receive approved evidence sets | Direct access to the entire SIEM |

### 16.2. Auditing access to the audit

A security analyst searching an individual’s entire history in the audit store is also **accessing potentially sensitive data**. Audit queries/exports/decryptions on audit data appropriately, preventing infinite recursion (avoid self-amplifying events for every read of the audit itself).

Audit **reviewer requests, scopes, purposes, approvals, and outcomes** via a separate meta-audit channel or outside the query engine.

### 16.3. Break-glass access

Emergency access may be needed during incidents without becoming an unconditional bypass. Include:

- Clear operator identity.
- Incident/case ID and justification.
- Minimal permissions/dataset/duration.
- Pre-approval or post-review per policy and urgency.
- Independent audit and appropriate alerts.
- Revocation afterward.

Never attach full records or credentials to break-glass tickets as proof.

## 17. Java/Spring Boot: auditing at business boundaries

The Java snippets below are **architectural illustrations**, not complete production code. Connect them with Spring Security, policy registries, durable audit writers, IAM, transactions, and exact data standards.

### 17.1. DTO disallowing raw payloads

```java
public enum DataAccessAction {
    READ_FIELDS, SEARCH, EXPORT, UPDATE, DELETE,
    RESOLVE_PSEUDONYM, DECRYPT_FIELD
}

public enum AccessDecision {
    PERMIT, DENY, INDETERMINATE
}

public enum ExecutionOutcome {
    SUCCESS, NO_MATCH, FAILURE, PARTIAL, NOT_EXECUTED
}

public record DataAccessAuditEvent(
    String eventId,
    String actorRef,
    String serviceRef,
    String purposeRef,
    String assetRef,
    String objectScopeRef,
    String fieldContractRef,
    DataAccessAction action,
    AccessDecision decision,
    ExecutionOutcome outcome,
    long returnedRecordCount,
    String policyVersion,
    String requestRef,
    java.time.Instant occurredAt
) {}
```

**Never add** `rawRequest`, `responseBody`, `password`, `authHeader`, `recipientPhone`, or `deliveryAddress` to the record merely for debugging.

### 17.2. Service boundary: authorize before reading

```java
// All business components below are hypothetical APIs.
public CarrierShipmentDto getAssignedShipment(
        AuthenticatedWorkload caller,
        String shipmentRef) {

    AccessDecision decision = AccessDecision.DENY;
    ExecutionOutcome outcome = ExecutionOutcome.NOT_EXECUTED;
    long rowCount = 0L;

    try {
        authorization.requireAssignedShipment(
            caller, shipmentRef, "P-SHIPMENT-FULFILLMENT"
        );
        decision = AccessDecision.PERMIT;

        CarrierShipmentDto dto =
            repository.readShippingProjection(shipmentRef);

        if (dto == null) {
            outcome = ExecutionOutcome.NO_MATCH;
            return null;
        }

        rowCount = 1L;
        outcome = ExecutionOutcome.SUCCESS;
        return dto;

    } catch (AccessDeniedException ex) {
        // Never log ex.getMessage() if it may contain sensitive data.
        decision = AccessDecision.DENY;
        outcome = ExecutionOutcome.NOT_EXECUTED;
        throw ex;

    } catch (RuntimeException ex) {
        outcome = ExecutionOutcome.FAILURE;
        throw ex;

    } finally {
        // Illustrative: production requires durable transport and explicit error handling.
        auditRecorder.recordMetadata(
            caller, shipmentRef, "orders.shipping_details",
            "P-SHIPMENT-FULFILLMENT",
            "carrier-shipping-v2",
            decision, outcome, rowCount
        );
    }
}
```

This example clarifies **decision differs from outcome**, with limitations:

- An `auditRecorder` failure inside `finally` can alter exceptions/responses; design failure behavior explicitly.
- With async events, `recordMetadata` returning does not prove durable storage yet.
- Response streaming, lazy-loading, caching, and network errors can yield outcomes different from right after the repository call.
- Permissions can change mid-request; address concurrency/TOCTOU.
- Direct DB access, batch jobs, and admin workflows bypassing this method need separate audits.
- Never assume every denied request provides a trustworthy `shipmentRef` safe to log.

### 17.3. Auditing batch exports

```java
public ExportResult exportApprovedDataset(
        AuthenticatedWorkload caller,
        ExportRequest request) {

    ExportPolicy approved = policyRegistry.requireApprovedExport(
        caller,
        request.datasetRef(),
        request.recipientRef()
    );

    // Projection and row scope must execute server-side.
    ExportResult result = exporter.execute(
        approved.fieldAllowlist(),
        approved.rowScope(),
        approved.maxRows()
    );

    auditRecorder.recordExportResult(
        caller,
        approved.purposeRef(),
        approved.recipientRef(),
        approved.datasetRef(),
        approved.contractVersion(),
        result.actualRecordCount(),
        result.outcome()
    );

    return result;
}
```

This is not full error-handling code. If an export fails after streaming part of the data, audits must record **`PARTIAL` and actual transferred scope** where determinable. Sensitive exports require checking audit readiness, durable recording, and never releasing raw files before authorization/field restrictions.

### 17.4. Do not rely solely on AOP/controller annotations

Spring AOP or interceptors can automate some auditing, yet:

- One controller calls multiple services; one service reads caches/DB repeatedly.
- Methods may return unserialized or subsequently filtered DTOs.
- Batch jobs, message consumers, and SQL consoles bypass interceptors.
- Reflection-based logging of arguments/return values easily captures PII.
- Annotation-level security checks may omit **object-level permissions**.

AOP works as **boundary instrumentation**, not a replacement for business-level authorization and event schemas.

### 17.5. Do not use the audit layer as a policy engine

Audits should consume **trusted authorization outcomes**. If the audit layer reads client `role=ADMIN` or `purpose=DELIVERY` to determine labels, it can record false evidence.

Separating the **policy decision point**, **policy enforcement point**, and **audit evidence** preserves clear accountability.

## 18. Illustrative SQL for the audit store

### 18.1. Minimal metadata schema

```sql
-- Illustrative schema; adjust types/indexes/partitions
-- per database and organizational policies.
CREATE TABLE data_access_audit (
    event_id         VARCHAR(128) PRIMARY KEY,
    event_type       VARCHAR(64) NOT NULL,
    event_version    INTEGER NOT NULL,
    occurred_at      TIMESTAMP NOT NULL,
    ingested_at      TIMESTAMP NOT NULL,
    actor_ref        VARCHAR(128) NOT NULL,
    service_ref      VARCHAR(128),
    purpose_ref      VARCHAR(128),
    asset_ref        VARCHAR(128) NOT NULL,
    action_code      VARCHAR(64) NOT NULL,
    decision_code    VARCHAR(32) NOT NULL,
    outcome_code     VARCHAR(32) NOT NULL,
    policy_version   VARCHAR(128),
    request_ref      VARCHAR(128),
    record_count     BIGINT
);
```

`actor_ref`/`request_ref` remain linkable to people and require access restrictions/retention. Avoid placing all `object_scope_ref` or field-level details in summary tables unless needed; use separate controlled stores for case-level evidence.

### 18.2. Aggregating by asset/action

```sql
SELECT
    asset_ref,
    action_code,
    decision_code,
    COUNT(*) AS audit_event_count
FROM data_access_audit
WHERE occurred_at >= :from_utc
  AND occurred_at < :to_utc
GROUP BY asset_ref, action_code, decision_code;
```

Such reports avoid raw PII; still evaluate permissions, small groups, and filter-based inference risks.

### 18.3. Detecting anomalous exports

```sql
SELECT
    service_ref,
    asset_ref,
    COUNT(*) AS export_jobs,
    SUM(CASE
        WHEN record_count > :approved_review_threshold THEN 1
        ELSE 0
    END) AS large_exports
FROM data_access_audit
WHERE action_code = 'EXPORT'
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY service_ref, asset_ref;
```

`:approved_review_threshold` is a **per-asset approved threshold**, not a universal constant. Also account for `PARTIAL` outcomes, duplicate events, `requested_count` vs. `actual_count`, and exports over alternate paths.

### 18.4. Detecting audit gaps

If applications emit authorized operations yet the audit store records fewer events, data may be dropping. Reconcile **counts by action/period/producer** between verified sources and audit sinks, monitoring sequence gaps and DLQs.

Do not expect exact 1:1 counts blindly: retries, caches, approved sampling, and stage semantics can differ. Defining **expected coverage** is part of the design.

### 18.5. Direct database auditing

For direct SQL access, configure query logging or native database auditing per DBMS. **Never record full bind parameters** containing emails, phones, secrets, or payloads just to “capture full evidence”; audit principals, objects, operation classes, outcomes, and scopes as supported by platform and risk.

## 19. Connecting audits to classification and minimization

### 19.1. Classification guides audit rigor, never grants permissions

`RESTRICTED` data typically demands closer tracking of actors, exports, decryptions, and bulk reads, yet the label itself does not mandate storing full object IDs on every read or dictate exact retention days.

Map **data category + action + purpose + recipient + threat model** to **coverage, event fields, integrity controls, audit access, and retention**.

### 19.2. Verifying field minimization via audits

If Shipping Service needs only `shipment_ref`, `recipient_contact`, and `delivery_address`, audit events can log `field_contract_ref=carrier-shipping-v2`. When a new DTO adds `customer_marketing_score`, contract-change reviews must flag the **widened field scope**.

Audits should not capture every response for comparison. Use **schema versions, allowlist tests, metadata registries, and integration tests with fake fixtures** to verify.

### 19.3. Verifying row minimization

Auditing `returnedRecordCount` or `query_scope_ref` flags a service normally returning one order suddenly returning thousands. Yet row counts alone miss risk: one row containing 200 profile fields can be riskier than 10 status-only rows.

Combine record counts with **data categories, field contracts, and object/tenant scope**, never scoring risk on volume alone.

### 19.4. Purpose limitation

The same actor may read emails to send transactional alerts, yet must not reuse them for marketing outside proper processing conditions. Audits should record **trusted effective purpose and workflow/case**, rather than inferring valid purpose from `HTTP 200`.

### 19.5. Permitted but unneeded

Staff holding roles broader than their duties create over-access risk. Audits support **use-of-access reviews**, identifying actors repeatedly accessing data outside expected needs so roles/policies can be narrowed. Still, interpret human behavior contextually rather than jumping to conclusions from a single anomaly.

## 20. Detecting anomalies through audits

### 20.1. Signals worth watching

- Spikes in identifiable record reads against justified baselines.
- An account reading across multiple tenants or out-of-duty subjects.
- Repeated `DENY` events on sensitive assets.
- Direct database access bypassing approved services.
- Large exports or transfers to new recipients.
- Bursts of decryption or `resolve_pseudonym` across many subjects.
- Break-glass access lacking matching cases/approvals.
- Queries against log indexes, snapshots, or mapping vaults outside normal duties.
- Same identity appearing across incompatible workloads/sources.
- Audit pipelines disabled, losing coverage, or reconfigured just before exports.

### 20.2. Baselines must be contextual

An SRE handling an incident queries more request references than normal; a reconciliation job reads many transactions on schedule. Conversely, one unauthorized read of an ultra-sensitive record can be severe despite low volume.

Build baselines by **role, purpose, asset, time window, and workflow**, validating true/false positives. Never declare “nighttime access = malicious” or treat anomaly scores as proof of misconduct.

### 20.3. Alerting workflow

```mermaid
flowchart TD
    A[Audit events + baseline] --> B[Detection rule]
    B --> C{Signal noteworthy?}
    C -->|No| D[Retain per retention]
    C -->|Yes| E[Alert with minimal metadata]
    E --> F[Reviewer verifies context/policy]
    F --> G{Suspected misuse or incident?}
    G -->|Insufficient| H[Tune rule / record finding]
    G -->|Yes| I[Authorized incident workflow]
    I --> J[Scope assets, actors, recipients, copies]
    J --> K[Remediate permissions / data flow / lifecycle]
    K --> L[Verify + review residual risk]
```

Never auto-lock accounts on an uncontextualized alert if doing so disrupts critical services; evaluate automation decisions separately.

### 20.4. Respecting personal data during investigations

An investigating analyst does not immediately need full names/addresses. Start with metadata, policy context, counts, and scoped references; expand data access only with valid purpose, permissions, and approved workflows.

## 21. Auditing access with vendors, exports, and onward sharing

### 21.1. Sender-side accountability

Senders can evidence:

- Authenticated recipients/consumers.
- Approved purposes, assets, and contracts.
- Which fields/rows were decided and actually sent within scope.
- Transfer channels/paths, timestamps, outcomes, and sizes/counts.
- Download rights, object refs, and TTLs where applicable.
- Lifecycle details and contacts for correction/deletion notices.

### 21.2. Limits of sender-side auditing

Once a recipient receives plaintext, the sender cannot automatically observe **every internal access, copy, export, or onward transfer** at the recipient. Transfer success does not prove the recipient used data only for its purpose or deleted all copies.

Require **contracts/terms, governance, recipient assessments, suitable audit/acknowledgment commitments, and offboarding workflows**. Exact responsibilities depend on roles and applicable regulations.

### 21.3. Offboarding audit contents

- Recipient/service identity and permission revocation date.
- Status of API keys, topic subscriptions, bucket shares, export links.
- Related transfer refs and copies per inventory.
- Legacy data handling requests and acknowledgments/exceptions.
- Verifier, policy version, and open findings.

Never record “vendor data fully deleted” merely from disabling credentials. Nor invent a universal statutory deadline.

## 22. Access audits and retention, correction, and deletion

Audits prove **who executed which step** in data lifecycles, while avoiding creating “permanent copies” of values meant to be deleted.

### 22.1. Separating deletion requests, actions, and verified states

```text
REQUESTED → AUTHORIZED → ENQUEUED
                        ↓
              TARGET_PROCESSING
                        ↓
              PARTIAL / FAILED / VERIFIED
```

A SQL `DELETE` on the source may succeed while caches, search indexes, data lakes, vendors, and backups retain copies. Deletion workflow audits should log **asset/target refs, policy versions, outcomes, retries, exceptions, and verification states**, never the raw data being deleted.

### 22.2. Legal/regulatory holds

When an authorized preservation exception applies, audits should log **hold reference, scope, approver, validity, reviews, and release**. Never trust an arbitrary client-sent `hold=true` flag.

A hold may require preserving evidence narrowly without permitting broad reuse for other purposes.

### 22.3. Data corrections and audit versions

When a record is validly corrected, audits may need **which field, actor, purpose, source version, and correction reference** for accountability—without necessarily storing plaintext old/new values in routine audit stores.

If old values are needed as evidence in specific workflows, isolate them in a restricted vault with separate retention and reviews. Never default to logging `oldValue`/`newValue` on every column in every entity.

### 22.4. Deleting audit logs per policy

Once purpose/retention ends, audit stores require cleanup and verification like any other asset, accounting for exceptions and obligations. Never let debug archives or exported audit CSVs persist indefinitely after the main store applies TTLs.

## 23. Auditing in testing, staging, and restores

### 23.1. Synthetic test events

Use **simulated** actor, customer, order, shipment, and case refs—avoid real production data in tests or screenshots. To test leak detection, inject **fake markers** that surface only if serializers log raw fields outside approved schemas.

### 23.2. Separate test/staging permissions from production

Never reuse production mapping/key vaults or service accounts for integration tests unless under a justified exception workflow. Test audit pipelines need to verify schemas and controls without copying the full production audit stream.

### 23.3. Restoring audit stores and sources

When restoring an old snapshot:

- Verify snapshot permissions and integrity.
- Reconcile events/retention states that changed after the snapshot timestamp.
- Avoid losing current evidence or “resurrecting” expired metadata.
- Confirm the restored copy matches environment purpose/holds and region.
- Audit the **restore itself**: actor, scope, source snapshot, and outcome.

### 23.4. Do not fake history to test

Never inject synthetic audit events into the production audit store as if they were real accesses; if production alert testing is needed, tag test sources/markers via an approved workflow to avoid corrupting reports.

## 24. Access reviews: turning audits into privilege reductions

Audits create value when they drive decisions such as:

- Which roles can drop personal-field read permissions?
- Which jobs should use aggregates instead of raw exports?
- Which workloads never used `decrypt` during the review window?
- Which vendors still hold data rights after contracts ended?
- Which support workflows perform too many case-unlinked record lookups?
- Are any endpoints returning data to unauthorized actors?
- Are assets queried via SQL consoles instead of reviewed APIs?
- Is anyone accessing audit logs or backups outside purpose?

### 24.1. Reference review workflow

1. Select **assets, data categories, classifications, purposes, and review period**.
2. Reconcile grant policies against identity inventories/active roles.
3. Summarize **meaningful** audit events by actor/action/object/recipient.
4. Check special contexts: schedulers, incidents, break-glass, service dependencies.
5. Identify evidenced **over-privilege or over-use**, avoiding conclusions from isolated anomalies.
6. Propose narrowing fields, rows, export rights, durations, or switching to aggregates.
7. Assign owners, approve, deploy, and **re-test negative access**.
8. Update role/access registries, review dates, and residual risks.
9. Assess whether data classifications, purposes, retention, or sharing contracts need updates.

### 24.2. Do not use incomplete audit coverage to prove “nobody read it”

A dataset showing **0 audit events** might mean zero reads, or direct DB bypasses, broken collectors, disabled policies, or uninstrumented consumers. Verify **coverage and pipeline health** before concluding.

### 24.3. Focus on reducing access rather than only adding alerts

If reports show 90% of calls need only order status while the API returns full profiles, the right fix is **smaller projections/DTOs, server-side aggregates, and tighter rights**—not merely adding an alert for “reading many fields.”

## 25. Case study: delivery data access auditing

### 25.1. Context

A hypothetical e-commerce platform includes:

- **Customer/Order DB:** names, emails, phones, addresses, order history.
- **Shipping Service:** reads orders assigned to Carriers A/B.
- **Support Tool:** helps customers resolve delivery issues.
- **BI Warehouse:** weekly delivery success rates.
- **Export Service:** builds shipping manifests and reports.
- **Log Collector/APM:** stores operational metadata.
- **Mapping Vault:** supplies pseudonyms for analytics.
- **Backup/Staging:** recovery and testing.

### 25.2. Initial risks

1. Shipping Service uses one SQL account able to read **all orders**.
2. Support Agents handle single cases yet hold bulk export rights.
3. BI receives full `CustomerEntity` and aggregates in the frontend.
4. App logs raw shipping requests to the collector.
5. Exports place CSVs in object storage with long-lived links.
6. DB admins can query directly while DB native auditing is off.
7. Audit events use `request.userEmail` as `actor` and log raw responses in `details`.
8. When backups restore to staging, audit rights and real data go unreviewed.

### 25.3. Separating controls by boundary

| Boundary | Access enforcement | Required audit | Privacy control |
|---|---|---|---|
| Support → Order API | Identity, case, object + field rights | Actor/case/object/contract/decision/outcome | Never log raw phone/address |
| Shipping → Order DB | Assignment, tenant, purpose, projection | Workload/recipient, query scope, count | Only needed delivery info |
| BI → Analytics | Dataset/purpose, aggregates, export role | Dataset/query/export, outcome | No client-side raw aggregation |
| Export → Object storage | Recipient, row/field scope, link TTL | Job, file ref, count, downloads | No PII in filenames |
| DB admin → Source | Privileged access, separation of duties | DB principal, object/operation | Restrict direct rights and exfiltration |
| User → Mapping vault | Purpose-bound detokenization | Actor/workflow/resolve ref/decision | Separate mapping; never leak secrets |
| Logging → Collector | Field allowlist and topics | Pipeline coverage, meta-audits | No raw requests/responses |
| Backup → Staging | Restore authorization and isolation | Snapshot, actor, env, outcome | Synthetic tests, retention reconciliation |

### 25.4. Audit event designs for three scenarios

**Scenario A – valid read of one shipment:**

```json
{
  "event_type": "DATA_ACCESS",
  "actor_ref": "svc-carrier-a",
  "asset_ref": "orders.shipping_details",
  "purpose_ref": "P-SHIPMENT-FULFILLMENT",
  "object_scope_ref": "SHIP-TEST-007",
  "field_contract_ref": "shipping-projection-v2",
  "action": "READ_FIELDS",
  "decision": "PERMIT",
  "outcome": "SUCCESS",
  "record_count": 1
}
```

**Scenario B – denied due to wrong partner:**

```json
{
  "event_type": "DATA_ACCESS",
  "actor_ref": "svc-carrier-b",
  "asset_ref": "orders.shipping_details",
  "action": "READ_FIELDS",
  "decision": "DENY",
  "reason_code": "OBJECT_NOT_IN_ASSIGNED_SCOPE",
  "outcome": "NOT_EXECUTED",
  "request_ref": "REQ-TEST-902"
}
```

**Scenario C – controlled export:**

```json
{
  "event_type": "DATA_EXPORT",
  "actor_ref": "svc-report-export",
  "initiating_actor_ref": "ops-analyst-test",
  "recipient_ref": "approved-logistics-report",
  "purpose_ref": "P-DELIVERY-METRICS",
  "asset_ref": "analytics.delivery_metrics",
  "field_contract_ref": "aggregate-weekly-v3",
  "action": "EXPORT",
  "decision": "PERMIT",
  "outcome": "SUCCESS",
  "record_count": 12,
  "export_ref": "EXPORT-TEST-008"
}
```

These JSON examples **omit some metadata** for brevity; real implementations need schemas/versions/timestamps/correlations/source integrity per policy. `record_count=12` is simulated and does not mean 12 individuals were exported.

### 25.5. Acting on an audit finding

During a review, multiple exports of `orders.raw_customer_data` come from the BI role even though dashboards need only summary metrics. Do not respond simply by “adding export alerts.” Steps:

1. Verify audit coverage, actors/workloads, and legitimate jobs.
2. Check BI purpose and genuinely needed fields/rows.
3. Identify exports holding personal data and which destinations received them.
4. Revoke unneeded raw export rights and provide server-side aggregates.
5. Update DTO/SQL/warehouse contracts to stop creating new raw copies.
6. Assess existing CSVs/warehouse/logs for retention and authorized deletion.
7. Run negative tests for permissions, exports, collectors, and backup/restores.
8. Record owners, decisions, evidence, and residual risks.

### 25.6. Verifiable completion indicators

- Authorization enforces tenant, object, purpose, and field checks server-side.
- Audits separate `PERMIT`/`DENY` from `SUCCESS`/`PARTIAL`/`FAILURE`.
- Direct DB, storage, export, token vault, and break-glass paths have commensurate coverage.
- Zero raw phones/addresses/credentials in application audits or collectors.
- BI receives only purpose-bound aggregates; export roles narrowed.
- Audit stores are access-restricted, tamper-evident where needed, and separately retained.
- Vendors, CSVs, caches, DLQs, backups, and staging have lifecycles/owners/verification.
- Tests use synthetic data and report remaining gaps.

## 26. Practice lab: designing access auditing for a multi-source system

**Scenario:** A Spring Boot app lets support staff look up a record, Shipping Worker read addresses per shipment, BI export reports, a service decrypt identifiers, and SREs occasionally query the DB directly during incidents. Services currently log full DTOs; the warehouse receives raw customer data; object storage retains exports; the audit queue uses retries/DLQs. The organization wants to know **who viewed which data**, without building an unnecessary secondary store of personal data.

### 26.1. Tasks

1. Write **purpose statements** for support reads, delivery, BI metrics, decryption, and incident access. Explain why sharing `purpose=OPERATIONS` across all is wrong.
2. Build an inventory of assets, data groups, reference labels, owners, storage locations, and recipients, including backups, logs, and staging.
3. Draw a DFD marking trust boundaries: browser→API, service→DB, app→audit queue, audit store→SIEM, sender→vendor, production→staging.
4. Define access actions: `READ_FIELDS`, `SEARCH`, `EXPORT`, `UPDATE`, `RESOLVE_PSEUDONYM`, `DECRYPT_FIELD`, `DELETE`.
5. Select event granularity per **object/request/job/query**, explaining the choice for each flow.
6. Design an **audit schema allowlist** separating actor/workload/effective actor, asset, purpose, policy, decision, outcome, scope, and timestamps.
7. Specify **fields strictly excluded from default logging**: passwords, tokens, cookies, phones, addresses, request bodies, full query parameters, secrets, plaintext decrypted values.
8. Explain how to verify callers/tenants/purposes/cases without trusting client-sent `actor=admin`.
9. Identify paths that can bypass application audits: direct SQL, BI raw queries, object storage, backup restores, vendor exports, mapping vaults, admin tools.
10. Design handling for **audit queue unavailable** on bulk exports/pseudonym resolution vs. normal reads; document availability trade-offs.
11. Propose controls against duplicates, gap detection, schema drift, and tampering.
12. Define read/export rights on audit logs, how audit-store accesses are themselves audited, and separate retention.
13. Write at least **15 test cases** covering wrong rights, missing events, fail-open, bulk reads, raw PII leaks, direct SQL, audit integrity, and restores.
14. Propose detection rules for unusual exports, cross-tenant attempts, admin access, break-glass, and decryptions.
15. Present a report covering **coverage gaps**, residual risks, owners, verification, and implemented privilege reductions.

### 26.2. Solution guidance

**Support:** audit by case/object and field contract; omit phone numbers and record contents from events. Authorization checks case assignment, role, and object.

**Shipping:** audit by assigned shipment, recipient, and purpose; never share one global service key across carriers.

**BI:** audit by dataset/query/export job, record count, and field categories; replace raw data with server-side aggregates where sufficient.

**Mapping vault:** audit resolve/decrypt calls with actor, purpose, policy, and scope; protect mappings and never log plaintext/keys.

**DB/SRE:** enforce privileged access controls, DB-native auditing or platform equivalents, and correlate with incidents/break-glass. HTTP request logs alone cannot suffice.

### 26.3. Reference test matrix

| Test | Condition | Expected |
|---|---|---|
| **Positive assigned read** | Carrier reads authorized order | `PERMIT` + `SUCCESS` with exact projection |
| **Wrong tenant** | Carrier/Support reads other tenant’s order | `DENY`; no record leaked |
| **Field expansion** | `birth_date` added to Entity | Excluded from DTO/audit payloads automatically |
| **Denied read** | Caller lacks scope | Denial audited; raw inputs omitted |
| **Policy inconclusive** | Registry fails | Never turns `INDETERMINATE` into `PERMIT` |
| **Read `NO_MATCH`** | Valid request, no matching record | Does not falsely log `SUCCESS`/1 row |
| **Partial export** | Stream fails mid-way | `Outcome=PARTIAL`; never log 0 transferred if bytes sent |
| **Bulk export** | User holds dashboard view only | Cannot download raw data |
| **Direct DB read** | DBA queries DB per incident | Corresponding coverage and privilege review |
| **Decrypt** | Resolves pseudonym for valid case | Metadata audited; no plaintext |
| **Unauthorized decrypt** | Caller lacks purpose | Denied with detection signal |
| **Audit writer failure** | Durable queue unavailable | Follows risk policy; no silent drop |
| **Duplicate event** | Retry with same event ID | Idempotent; never double-counted |
| **Out-of-order** | Ingest timestamp differs from event time | Accurate correlation/ordering semantics |
| **Schema drift** | Producer adds raw request field | Caught by validation/privacy checks |
| **Framework logging** | Exception contains fake marker | Marker absent from collector/APM |
| **SIEM access** | Reviewer without case queries everyone | Blocked from out-of-scope queries |
| **Audit tampering** | Unauthorized admin deletes/edits | Prevented or detected by controls |
| **Backup restore** | Restores old snapshot | Lifecycles/policies and permissions re-evaluated |
| **Vendor copy** | Exported to recipient | Transfer audit + owner-tracked lifecycle/ACK |
| **Retention** | Audit event passes purpose | Handled per schedule/holds; never kept forever |

### 26.4. Sample technical completion report

```text
Scope: data access flows in the reviewed release
Assets: Order DB, Shipping API, BI, Export, Vault, Audit Store
Verified:
  - Support/Shipping object-level authorization
  - Audit event schema v2 (metadata only)
  - Export job auditing and negative access tests
Pending:
  - DB console/privileged path coverage
  - Vendor downstream retention acknowledgments
  - Audit backup restore exercise
Risk:
  - Audit gap if direct SQL bypasses instrumentation
  - PII leak if gateway/APM auto-captures raw requests
Owner:
  - App Security, Data Governance, Platform, Vendor Owner
No claim:
  - Not claiming full compliance or deletion of all external copies
```

This is a **sample report**, not stating that checks occurred on any specific production system.

## 27. Common mistakes

| Mistake | Why insufficient or risky | Fix |
|---|---|---|
| “HTTP access logs are complete data access audits.” | Misses object/field/actual outcomes | Audit at business boundaries, DB/storage/exports |
| “Having audits means bad access was blocked.” | Recording is not enforcement | Authorize prior to execution |
| “`PERMIT` = data was read.” | DB may error, return 0 rows, or stream partially | Separate decisions from execution outcomes |
| “Every HTTP 200 contained personal data.” | Could be metadata/aggregate responses | Bind field contracts and actual scopes |
| “Logging full requests/responses is strongest proof.” | Creates a second PII/secret store | Metadata allowlists and restricted evidence vaults when needed |
| “Auditing all row IDs is always better.” | Inflates volume and linkage/privacy risk | Choose granularity by purpose and impact |
| “Using user email as primary audit ID.” | Exposes PII and changes over time | Opaque actor refs with restricted mapping |
| “Tokens in requests identify the person.” | Leaks secrets without proving business intent | Trusted identity chains; never log tokens |
| “Client-sent purpose means it is valid.” | Spoofing purpose to bypass controls | Backend policies and effective purposes |
| “Service accounts tell who acted.” | Many callers share workloads | Initiating/effective actors and delegations |
| “Spring AOP intercepts every access.” | DB consoles, batches, caches, lazy-loads bypass | Map coverage by data flow |
| “DB audits reveal business purpose.” | DB sees only SQL principals/objects | Correlate application context |
| “Sending an event to a queue means it is saved.” | Producer/consumer/DLQ can fail | Durable ACKs and coverage checks |
| “Exactly-once is guaranteed because brokers retry.” | Duplicates/drops happen across hops | Event IDs, idempotency, reconciliation |
| “Enabling WORM guarantees complete audits.” | Compromised producers can skip emitting | Gap monitoring and independent controls |
| “Sample all events to cut costs.” | Can drop mandatory access records | Risk-based coverage per event class |
| “Audit stores are security stores needing no retention.” | Over-retention and linkage risk | Dedicated lifecycles for audit metadata |
| “Audit logs are always public/internal metadata.” | Subject/actor refs link to people | Appropriate classification and IAM |
| “Every Security Analyst can read everything.” | Enables surveillance and over-access | Case/asset-scoped reviews; audit the audit |
| “An alert proves a violation occurred.” | False positives, missing context | Human/authorized triage and investigation |
| “Zero events means zero accesses.” | Instrumentation gaps, bypasses, broken collectors | Coverage health and independent source checks |
| “Revoking API keys deletes partner data.” | Exports/caches/backups may remain | Offboarding and downstream lifecycles |
| “Deleting source means deleting audits immediately.” | Minimum evidence duties may remain | Separate policies and vetted exceptions |
| “Audits must store oldValue/newValue on all fields.” | Stores excess PII with wide access | Field metadata, source versions, restricted evidence vaults |
| “Production dumps to staging are fine for testing.” | Live data and audit refs remain identifiable | Synthetic fixtures and exception reviews |
| “Dashboard viewers can export raw data.” | View access differs from egress rights | Separate export permissions and audits |
| “Successful audits prove data minimization.” | Valid roles may still access excess data | Review fields/rows/purposes; shrink DTOs and rights |

## 28. Audit data access implementation checklist

- [ ] Audit purposes defined and access classes requiring coverage categorized.
- [ ] Assets, data categories, classifications, owners, and all access/copy paths inventoried.
- [ ] DFDs mark APIs, DBs, caches, BI, exports, vaults, logs, vendors, backups, and staging.
- [ ] Authentication, authorization, enforcement, access audits, and detection separated.
- [ ] `authorization_decision` separated from `execution_outcome`, including `NO_MATCH` and `PARTIAL`.
- [ ] Versioned event schemas include actor/workload, purpose, asset/action, field/row scope, policy, and timestamps.
- [ ] Actor identities/delegations sourced reliably, never from client-asserted headers.
- [ ] Denials, bulk exports, break-glass, decryptions, and re-identification audited per risk.
- [ ] Per-object/per-job/per-query granularity evaluated to avoid unneeded raw record-ID stores.
- [ ] Passwords, tokens, cookies, API keys, raw DTOs, SQL parameters, and plaintext omitted from audits.
- [ ] Audit metadata carries its own classification, access restrictions, and retention; never assumed anonymous.
- [ ] Schema/field allowlists, privacy validation, and reviews run whenever DTOs/events change.
- [ ] Query results/counts and export outcomes measured accurately or limitations documented.
- [ ] Privileged DB access and direct SQL cannot silently bypass coverage.
- [ ] Object storage, signed URLs, exports, and file downloads audited appropriately.
- [ ] BI raw queries, dashboard drill-downs, and exports have separate rights and reviewed scopes.
- [ ] Token vaults/mappings and decryptions audited without exposing keys/plaintext.
- [ ] Audit producers authenticated; queues/DLQs have IAM, idempotency, retries, and monitoring.
- [ ] Policies defined for audit pipeline failures on high-risk actions.
- [ ] Integrity/tamper-evident controls and event-gap detection implemented where appropriate.
- [ ] Separation of duties enforced between data admins and audit admins.
- [ ] Reviewers view evidence strictly per case/asset; audit-store accesses have meta-audits.
- [ ] Contextual baselines/alerts detect anomalies without jumping to conclusions from single events.
- [ ] Sharing/vendors track purposes, recipients, contracts, and scoped lifecycles/acknowledgments.
- [ ] Data correction/deletion job audits log target outcomes without storing processed raw data.
- [ ] Audit log retention/holds/deletions follow policies and vetted exceptions.
- [ ] Backups/restores audit accesses and avoid resurrecting expired data/audits outside policy.
- [ ] Staging/test defaults to synthetic records rather than raw production logs/credentials.
- [ ] Positive/negative/error/partial/retry/duplicate/schema-drift tests span multiple boundaries.
- [ ] Access reviews turn findings into **narrowed fields, rows, exports, roles, or data sharing**.
- [ ] Owners, policy versions, verification states, coverage gaps, review triggers, and residual risks maintained.
- [ ] Never claim statutory compliance, complete auditing, or full copy deletion without verification.

**Key takeaway:** **Audit data access is an evidence system tracking how data is accessed and used**, not a print statement dumping every payload. Strong designs connect **trusted identities, field/row/object-scoped purposes and rights, authorization decisions, real outcomes, integrity, and retention**. At the same time, **minimize the audit trail itself**, monitor bypassed paths, protect audits against unauthorized tampering/deletion, and convert findings into **privilege reductions, reduced sharing, and lifecycle copy governance**.
