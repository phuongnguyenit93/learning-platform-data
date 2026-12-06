# Contracts for Retention, Deletion, and Export of Personal Data

In integrated systems, personal data rarely lives in a single database. Customer profiles can appear across identity services, orders, payments, search engines, reporting, logs, backups, and partner applications. Consequently, requests like **“delete my data”** or **“export my data”** cannot be satisfied reliably with a single SQL statement or an endpoint returning `200 OK`.

An API might declare:

~~~http
DELETE /v1/customers/cus_104 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 204 No Content
~~~

Yet that **does not automatically prove** `cus_104`'s personal data was erased across every connected system. The application may merely flag the primary record as `deleted`, while prior export files still exist, events sit in queues, search replicas remain stale, and backups hold data on their own schedules.

Conversely, certain data may need **controlled retention** for accounting records, fraud investigations, dispute resolution, or another valid retention basis. In that case, an API must never claim “everything was wiped” if exceptions were actually applied.

The lesson **“Contracts for Retention, Deletion, and Export of Personal Data”**, in the **Authorization, Data Isolation, and Privacy** chapter of `INTEGRATION_API_FUNDAMENTALS`, frames these capabilities as **part of the inter-system communication contract**: defining data, scope, permissions, statuses, errors, deadlines, evidence, and behavior when dependent systems are temporarily unavailable.

This lesson uses a multi-organization commerce platform as its running example. Retention durations and policies in examples are **illustrative design choices**, not universal legal requirements. Real rights, exceptions, and timelines depend on applicable law, data categories, organizational roles, partner agreements, and approved policies.

After this lesson, you will be able to:

1. Identify **which data is stored, for what purpose, for how long, and in which systems**.
2. Distinguish account closure, soft delete, hard delete, pseudonymization, and anonymization.
3. Design **asynchronous** export/deletion contracts without reporting completion prematurely.
4. Govern data across caches, logs, events, backups, export files, and third-party services.
5. Design access permissions, export formats, download-channel security, idempotency, and auditing.
6. Write contract tests for completion states, retention exceptions, tenant isolation, and integration failures.

## 1. Scope of a Privacy Contract

A **personal data API contract** does more than describe JSON schemas. It must answer at least seven questions:

| Question | Example |
| --- | --- |
| **Which data?** | Email, phone, address, order history, device identifiers |
| **Whose / related to whom?** | `cus_104`, shipping recipients, payers, employees |
| **Who may request it?** | The subject, a verified representative, an authorized administrator |
| **Kept for what purpose?** | Order fulfillment, warranty, reporting, fraud prevention |
| **For how long?** | Per published retention rule and start trigger |
| **How far do deletions/exports reach?** | Core services, indexes, caches, data warehouses, backups, partners |
| **How are outcomes known?** | Job statuses, exceptions, evidence, errors, completion milestones |

A strong contract **never promises beyond what the system controls**. For instance, “deletion request sent to partner” differs from “partner confirmed deletion”; “export file ready” differs from “requester downloaded the file.”

### Data Subject Rights Are Not Uniform

It may be necessary to distinguish:

- **Access / copy of data:** learning what data is being processed.
- **Export / portability:** receiving a machine-readable dataset within applicable scope.
- **Erasure / deletion:** ending processing or removing data per scope and exceptions.
- **Restriction of processing:** retaining certain records while halting specific uses.
- **Rectification:** updating inaccurate information.
- **Account closure:** disabling service access; does not automatically erase all personal data.

Each right can carry **different conditions and exceptions**. Do not hide all obligations behind one vague “Delete All” button.

## 2. Start from a Data Flow Map

Suppose customer `cus_104` places orders via Sales Portal. Data flows through:

~~~mermaid
flowchart LR
    C["Customer cus_104"] --> I["Identity / Customer"]
    I --> O["Orders"]
    O --> P["Payments"]
    O --> F["Fulfillment / Shipping"]
    O --> E["Event bus"]
    E --> S["Search index"]
    E --> W["Analytics warehouse"]
    I --> L["Logs / tracing"]
    O --> B["Backups"]
    F --> V["Shipping partner"]
~~~

To fulfill privacy requests, you need an accurate **data inventory**, not merely a list of service names.

| Storage / Processor | Related Data | Purpose | Ownership to Define |
| --- | --- | --- | --- |
| Identity Service | Email, name, user ID | Account & authentication | Primary profile owner |
| Orders Service | Orders, delivery address, buyer | Transaction fulfillment | Order data owner |
| Payment Service | Transaction refs, reconciliation data | Payment & accounting records | Retention scope & exceptions |
| Shipping Service | Recipient name, address, phone | Delivery | Post-delivery retention window |
| Search Index | Copied names and searchable attributes | Querying | Delete/update from source |
| Analytics | Event data and reports | Analytics | Anonymization/minimization/dedicated policy |
| Logs | Request IDs, principals, sometimes unwanted PII | Ops observability | Redaction, TTL, access limits |
| Backups | Data snapshots | Recovery | Retention cycle, anti-resurrection on restore |
| Partners | Transferred data | External service execution | Contractual notice & confirmation duties |

**This map must stay aligned with actual flows.** If a new event starts feeding a data warehouse without updating the inventory, the deletion workflow skips that store while still reporting “success.”

### Distinguish Source Owner, Processor, and Technical Consumer

A service **owning the source record** usually decides business updates/deletions; event consumers may only hold replicas. Yet legal data responsibilities cannot be inferred purely from microservice topology. Map **organizational and contractual duties** accordingly.

When deciding who notifies external partners to delete data, do not pick a service just because it holds a `customer` table. Define workflow ownership, required responders, and acceptance criteria explicitly.

## 3. Personal Data Lives Beyond Name and Email Fields

Some data is obviously personal: full name, phone number, email, street address. Other values also relate to individuals when linked or cross-referenced:

- User IDs, customer IDs, device identifiers, or session IDs.
- IP addresses, access histories, and location data in specific contexts.
- Order histories, transactions, support tickets, and usage behavior.
- Order codes if traceable back to the buyer.
- Hashes, pseudonymous tokens, or pseudonymized IDs still linkable to a person.
- Free-text fields holding PII outside fixed schema columns.

### Pseudonymization Does Not Automatically Become Anonymization

**Pseudonymization** swaps a direct identifier for another code, e.g.:

~~~json
{
  "customerRef": "psn_84f2",
  "totalAmountMinor": 350000
}
~~~

If a mapping table or auxiliary data can trace it back to `cus_104`, the data remains relatable to an individual and needs protection.

**Anonymization** aims to prevent identifying individuals under applicable criteria and context. Simply dropping `email` or hashing names **is insufficient** to claim anonymity if quasi-identifier combinations still re-identify people.

### Keep Full Bodies Out of Logs

Wrong:

~~~text
INFO POST /orders body={"name":"...", "phone":"...", "address":"..."}
~~~

Better to record minimal observability data:

~~~json
{
  "requestId": "req_82a",
  "operation": "orders.create",
  "result": "created",
  "tenantId": "org_a",
  "orderId": "ord_517"
}
~~~

Even IDs can be sensitive in certain contexts; logs and audits need dedicated access controls and retention.

## 4. Retention Policy Is a Contract of Time and Purpose

**Retention** governs how long data is kept and what happens afterward. A rule must specify:

| Component | Question to Answer |
| --- | --- |
| Data category | Which tables, fields, or record types does it cover? |
| Purpose | Which processing/storage purpose justifies it? |
| Start trigger | Does the clock start at creation, contract end, delivery, or account closure? |
| Period | What duration is set under valid policy? |
| Exceptions | Can disputes, legal holds, or other obligations pause deletion? |
| Action at expiry | Delete, anonymize, move to restricted archive, or another step? |
| Storage tiers | How are primaries, replicas, caches, backups, and partners handled? |
| Evidence | Is there proof the rule ran and what it did? |

A **hypothetical example for learning how to model** (not legal timelines):

| Data Category | Illustrative Trigger | Illustrative Action |
| --- | --- | --- |
| Abandoned cart | After last activity | Delete when policy window expires |
| Login session | When session expires | Revoke/remove per security policy |
| Temporary delivery address | When delivery & related handling finish | Delete/minimize if no retention basis remains |
| Account profile | When service ends and applicable window closes | Delete or restrict retained subset |
| Transaction records | When applicable record-keeping duties end | Process on schedule subject to exceptions |
| Export file | After short published download window | Delete file and invalidate link |
| Access logs | Per dedicated ops/security schedule | Expire and purge per config |

Never apply one uniform retention period to **all** data merely because it belongs to one customer. Purposes, categories, and obligations differ.

## 5. Defining Retention Start and End Timestamps

A rule saying “keep for 12 months” is ambiguous unless it answers **12 months from when**.

Possible anchors:

~~~text
createdAt            — account/record creation
lastActivityAt       — last activity
orderCompletedAt     — transaction completion
contractTerminatedAt — contract termination
consentWithdrawnAt   — recorded consent withdrawal
holdReleasedAt       — retention exception lifted
~~~

Two orders created on day 1 yet completed in different months will expire under **`orderCompletedAt`** on different dates.

### Consistent Time Calculation

- Store event timestamps with explicit timezone (usually UTC) where suitable.
- Define **calendar-month** arithmetic vs. fixed day counts.
- Specify the business timezone if deadlines mean “end of local day.”
- Never reset retention clocks merely because someone read the record unless policy permits.
- Handle late-arriving events, backfills, and historical corrections.
- Never rely on browser clocks to decide expiration.

An internal contract might state:

~~~yaml
dataCategory: customer-shipping-contact
retentionPolicyVersion: "v3"
startEvent: fulfillment-completed
duration: "P6M"
actionAtExpiry: delete-or-apply-approved-exception
timeBasis: UTC
~~~

This YAML illustrates rule modeling; `P6M` expresses a six-month duration format, **not a recommended legal timeframe**. Specify exact calendar-month execution rules in real systems.

## 6. Record Lifecycle Model

Records do not live solely in `active` or `deleted` states. A conceptual state model:

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Restricted: Restrict processing per policy
    Restricted --> Active: Valid condition change
    Active --> Eligible: Eligible to end retention
    Restricted --> Eligible: Retention basis expired
    Eligible --> Deleting: Begin deletion
    Deleting --> Deleted: Processing scope confirmed
    Active --> RetainedException: Approved retention exception
    Eligible --> RetainedException: Legal hold / other basis
    RetainedException --> Eligible: Exception lifted
    Deleted --> [*]
~~~

This diagram is not mandatory for every app; it highlights that **processing restrictions**, **exception handling**, and **multi-step deletion** may all be required.

### Do Not Conflate Data State and Job State

A deletion request can finish while part of the data stays under a published exception. Track clearly:

- Has the request been resolved?
- Which scope was deleted?
- Which scope remains under a valid basis?
- Are any copies awaiting technical cleanup?
- Does the outcome meet the contract's definition of “completed”?

Never hide all of this complexity behind a single boolean `deleted: true`.

## 7. Account Closure, Soft Delete, and Hard Delete

### Account Closure or Disabling

Setting `status = disabled` blocks login and service use. Data may remain intact under separate retention rules. This **is not automatically personal data erasure**.

### Soft Delete

Typical implementation:

~~~sql
UPDATE customers
SET deleted_at = :now,
    status = 'deleted'
WHERE id = :customer_id;
~~~

The row stays in the database. Soft deletes aid controlled recovery and referential integrity, yet **do not satisfy physical deletion** when the contract promises hard removal at that point.

If using soft deletes:

- Normal read queries must exclude soft-deleted rows.
- Keep search indexes from returning soft-deleted customers.
- Enforce explicit retention/TTL or follow-up cleanup steps.
- Stop using sensitive fields beyond any remaining valid basis.
- Control restore permissions and conditions tightly.

### Hard Delete

A statement like:

~~~sql
DELETE FROM customers WHERE id = :customer_id;
~~~

removes the row in the primary database, yet does not automatically purge events, files, caches, backups, or data in other services. Hard delete is **a scoped technical step**, not system-wide completion proof.

### Crypto-Erasure / Crypto-Shredding

In some architectures, data is encrypted with dedicated keys so destroying the key renders ciphertext unreadable under the security model. This holds only if:

- No plaintext copies or secondary decryption keys remain.
- Key replicas, key backups, key escrow, and caches are accounted for.
- Algorithms and key governance meet security standards.
- Key destruction has verifiable evidence and access controls.

Never claim “all data erased” merely for calling delete on a key in a KMS without verifying every condition above.

## 8. Deletion, Anonymization, and Restricted Processing Are Distinct Outcomes

| Outcome | Data Still Exists? | Usable for Prior Purpose? | Risk |
| --- | --- | --- | --- |
| Disable account | May remain intact | Per policy | Mistaken for deletion |
| Soft delete | Remains in source store | Must restrict access/processing | Replicas keep operating |
| Hard delete at source | Source row/record gone | Not at deleted source | Replicas/backups/partners remain |
| Pseudonymization | Indirectly linkable data remains | Depends on purpose and permissions | Re-identifiable |
| Valid anonymization | No longer linkable to individuals under applied criteria | Usable as anonymous data per policy | False anonymity claims |
| Restricted retention | Exists, locked against normal use | Approved exception purposes only | Scope creep in usage |

Contracts must use wording **faithful to the action actually taken**:

- “Account disabled” is one outcome.
- “Removed contact details from shipping systems” is another.
- “Completed deletion request, except records retained under notified exceptions” is a conditional outcome.

Each statement carries a distinct meaning for users, partners, and operations.

## 9. Legal Holds and Retention Exceptions Require Authority

A deletion request does not always cause immediate total removal. **Record-keeping duties**, disputes, formal investigations, or specific exceptions may apply.

Illustrative record:

~~~json
{
  "subjectId": "cus_104",
  "category": "payment-records",
  "retentionDecision": "restricted-retention",
  "reasonCode": "APPROVED_RETENTION_OBLIGATION",
  "policyVersion": "v4",
  "reviewRequired": true
}
~~~

`reasonCode` must reflect an **approved policy and genuine authority**, never an ad-hoc excuse whenever deletion is inconvenient to build.

Procedures should specify:

1. Who is authorized to place or lift a hold?
2. Which exact data, purposes, and scopes does the hold cover?
3. Are review dates, end dates, or release conditions defined?
4. Is retained data restricted from normal usage?
5. Who may access it, and how are accesses logged?
6. When the hold lifts, how do retention/deletion resume?
7. What is communicated to the requester without disclosing restricted facts?

**Never use “legal hold” as a catch-all label to retain data indefinitely.** Equally, never delete records under a valid preservation duty solely because an API received a DELETE request.

## 10. Deletion in Distributed Systems: Sagas May Span Many Steps

A request for `cus_104` may span:

~~~mermaid
flowchart TD
    A["Privacy Service<br/>verifies and accepts request"] --> O["Orders Service"]
    A --> I["Identity Service"]
    A --> P["Payments Service"]
    A --> S["Search Index"]
    A --> W["Analytics"]
    A --> V["Contracted Partners"]
    O --> R["Report outcome"]
    I --> R
    P --> R
    S --> R
    W --> R
    V --> R
    R --> C["Aggregate completion / exceptions / failures"]
~~~

Workflows can use **orchestration** (Privacy Service coordinates) or **choreography** (events and reactive services). Either way, you need:

- A stable request ID.
- An inventory of obligated systems.
- Status/acknowledgments from each system.
- Timeouts, retries, backoff, and dead-letter handling.
- Reconciliation for missing or failed steps.
- Retention-exception handling.
- Evidence and clear completion criteria.

### Never Equate “Event Published” with “Deleted”

~~~text
Privacy Service publishes PersonalDataDeletionRequested
→ message broker acknowledged publish
→ Search subscriber hasn't received it yet
→ Analytics subscriber is failing
~~~

Broker publish confirmation **does not prove all consumers executed**. If the contract claims system-wide confirmation, track which services ran, on which data, with what outcome.

### A Service Cannot Speak for a Partner Without Confirmation

If data went to a shipping carrier, define contractual notification/confirmation duties and feasibility. Never assume deleting locally erases external copies.

If a partner has not confirmed in time, set internal state to `waiting_for_external_party` or `action_required` rather than faking `completed`.

## 11. Preventing Data Resurrection from Events and Replicas

Consider this sequence:

~~~text
T0: Search stores customer cus_104
T1: Privacy workflow deletes cus_104 from Search
T2: Old event CustomerUpdated(cus_104) is replayed
T3: Search recreates customer cus_104
~~~

The system “deleted” the data, yet **resurrection** brought it back from a stale event.

Good defenses include:

- Durable tombstones or deleted markers per subject.
- Monotonic entity/event versions.
- “Deletion wins” precedence over older events.
- Privacy-aware event retention and replay policies.
- Idempotent handlers so duplicate deletion requests apply safely.
- Index rebuilds that skip previously erased subjects.
- Testing replays and backfills after deletion.

Illustrative event payload:

~~~json
{
  "eventId": "evt_501",
  "eventType": "PersonalDataDeletionApplied",
  "subjectRef": "cus_104",
  "policyVersion": "v4",
  "entityVersion": 82,
  "occurredAt": "2026-11-27T10:00:00Z"
}
~~~

Because this event can still carry **personal identifiers**, minimize its fields and retention. Never put the entire customer profile inside a deletion event “so consumers know what to delete.”

### Outbox and Source Consistency

Updating a database to deleted and publishing an event in separate steps risks crashing in between, leaving downstream unaware. A **transactional outbox** or equivalent couples source changes with message emission more reliably. Downstream consumers still require idempotency and acknowledgments because redeliveries still happen.

## 12. Backups and Restores: Erased Online Does Not Mean Erased Everywhere

Backups are tricky because they exist specifically to preserve recoverable snapshots over a window.

An honest contract distinguishes:

1. **Online deletion:** data is no longer active in live business primaries/replicas.
2. **Backup retention:** backup snapshots persist until their allowed cycle expires.
3. **Access restriction:** backups are barred from normal business use and secured separately.
4. **Restore procedure:** if an older snapshot is restored, a re-deletion/tombstone step reapplies before reopening the app.
5. **Final expiry:** backups expire per retention schedule and applicable exceptions.

### Dangerous Scenario

~~~text
Day 1: Customer requests deletion → primary DB deletes record
Day 2: Yesterday's backup is restored due to an outage
Day 3: Customer data reappears in the live app
~~~

To prevent this:

- Maintain a minimal log/mechanism of applied deletion requests.
- On restore, reapply deletion/restriction decisions before serving traffic.
- Reconcile consistency between restored state and downstream systems.
- Run restore drills testing deleted-data suppression.
- Define backup retention windows and expiration cleanup.

**Never promise “every byte vanishes instantly” if backups follow a valid separate schedule.** Be transparent about justified exceptions and protections during backup lifetime.

## 13. Caches, Indexes, Logs, Analytics, and Exports Need Rules Too

Supporting-system checklist:

| Area | Risk | Required Action |
| --- | --- | --- |
| Application cache | Stale profile still served post-deletion | Invalidation/TTL and access checks |
| CDN / shared cache | Data served to another caller | Scoped cache policies/keys; `no-store` where fitting |
| Search index | Search hits retain personal info | Delete/update index and guard against replays |
| Data warehouse | Replicated data diverges from source | Delete/anonymize/restrict per scope and applicable rules |
| Monitoring logs | Request bodies contain PII | Redaction, access limits, retention, deletion plan |
| Error tracking | Stack traces include emails/tokens | Data minimization, capture configuration |
| Webhooks / events | Data already delivered to subscribers | Contract retention and downstream notices |
| Export files | Copies holding broad sensitive info | TTL, download protection, delete files on expiry |
| Backups | Historical data inside snapshots | Retention cycle and restore re-deletion |
| Client devices | Downloaded copies left the server | Cannot unilaterally guarantee deletion on recipient side |

The final row matters deeply: once a user or partner downloads a file, the server **cannot unilaterally guarantee** external copies are deleted. Contracts must state control boundaries, recipient duties, and practical limits clearly.

## 14. Intake of Privacy Requests: Verify Identity Before Exporting or Deleting

Exporting a full profile can be far more sensitive than a single read. Temporary account compromise or cross-tenant users must never be allowed to export someone else's personal data file.

Verify:

- Is the requester the **subject**, an authorized representative, or a permitted organization?
- Are credentials strong and fresh enough for a sensitive operation?
- If extra assurance is needed, is **step-up authentication** or an identity-verification workflow enforced?
- Must permissions/relationships across multiple subjects in a family or business account be checked?
- Is there an **account enumeration** risk when looking up subject IDs?
- Which fields belong to the subject vs. third parties inside the same record?
- Could requests be spammed to trigger load or DoS?

### Never Trust `subjectId` in the Body

Trust-boundary bug:

~~~http
POST /v1/privacy-requests HTTP/1.1
Authorization: Bearer <token-usr_17>
Content-Type: application/json

{"subjectId":"cus_999","type":"export"}
~~~

If the server trusts `subjectId` without verifying the relationship, a user can export someone else's data.

A clearer self-service design:

~~~text
POST /v1/me/privacy-requests
~~~

`me` resolves server-side from the authenticated principal and trusted mappings. For representatives/admins, provide a **separate operation** with dedicated permissions, justification, and delegation proof rather than freely accepting `subjectId`.

### Prevent Privacy Endpoints from Acting as Leak Channels

Never let a status endpoint reveal:

~~~text
"Cannot export because email victim@example.com does not belong to you"
~~~

when the caller has no right to know that email exists. Likewise, announcing that a deletion request was sent can probe whether someone else holds an account unless protected.

## 15. API Resource Model for Deletion and Export Requests

One clean model treats a **privacy request** as a stateful resource:

~~~text
POST /v1/me/privacy-requests
GET  /v1/me/privacy-requests/{requestId}
GET  /v1/me/privacy-requests/{requestId}/result
~~~

This works well because multi-system workflows rarely finish inside one HTTP request.

Core attributes:

~~~json
{
  "id": "prq_801",
  "type": "export",
  "status": "queued",
  "requestedAt": "2026-11-27T10:00:00Z",
  "scope": {
    "categories": ["profile", "orders"]
  },
  "links": {
    "self": "/v1/me/privacy-requests/prq_801"
  }
}
~~~

This schema is **illustrative**, not a mandatory standard. `type` here means request kind (export/deletion), not Problem Details `type`; keep resource context unambiguous.

### `201 Created` or `202 Accepted`?

Both can fit depending on design intent:

- **`201 Created`** when emphasizing that the **privacy request resource** itself was created, alongside `Location`.
- **`202 Accepted`** when emphasizing that **the request was accepted for deferred processing** whose business outcome is not yet complete.

If using `202`, return a state like `queued`—never claim deletion or export already finished. Even with `201`, the created resource may still be `queued`. **Contracts must separate creating the request resource from completing the privacy job.**

## 16. HTTP Example: Submitting a Data Export Request

Self-service client sends:

~~~http
POST /v1/me/privacy-requests HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: privacy-export-req-20261127-1

{
  "type": "export",
  "scope": {
    "categories": ["profile", "orders"]
  },
  "format": "json"
}
~~~

The server authenticates the user, checks permissions, and creates the request:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/me/privacy-requests/prq_801
Content-Type: application/json
Cache-Control: no-store

{
  "id": "prq_801",
  "type": "export",
  "status": "queued",
  "requestedAt": "2026-11-27T10:00:00Z",
  "links": {
    "self": "/v1/me/privacy-requests/prq_801"
  }
}
~~~

Points to make explicit:

- `202` means **accepted for processing**, not that the file is ready.
- `Location` points to the tracking resource under **this API's convention**; not every `202` response requires it.
- The server derives the subject from the verified principal, never trusting arbitrary subject IDs.
- If `Idempotency-Key` is supported, contract its scope, TTL, payload matching, and replay behavior.
- `Cache-Control: no-store` curbs caching sensitive responses; all layers must still protect logs.

Never inline export files directly in the creation response merely to save one round trip if generation can be slow, resource-heavy, or need extra verification.

## 17. Request Status Is Its Own Contract

A state machine might include:

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> VerificationRequired: Extra identity check needed
    VerificationRequired --> Queued: Verification passed
    Submitted --> Queued: Eligible
    Queued --> Processing
    Processing --> WaitingExternal: Awaiting service/partner
    WaitingExternal --> Processing: Confirmation received
    Processing --> Completed: Completion criteria met
    Processing --> PartiallyCompleted: Published exceptions/limits apply
    Submitted --> Denied: Ineligible
    VerificationRequired --> Denied: Verification failed
    Processing --> Failed: Error requiring intervention
    Completed --> Expired: Export artifact expired
~~~

Depending on domain needs, add `cancelled`, `retrying`, or `action_required`. Keep internal-only steps off the public API while **defining every public state clients must handle**.

| Illustrative Status | Meaning to Client |
| --- | --- |
| `submitted` | System recorded the request |
| `verification_required` | Guided verification step needed |
| `queued` | Awaiting processing |
| `processing` | Currently executing |
| `waiting_external` | Missing confirmation from an external party |
| `completed` | Finished **per the contract's scope/exception definition** |
| `partially_completed` | Only part of the scope succeeded; remaining parts reported |
| `denied` | Ineligible upon evaluation |
| `failed` | Error unresolved automatically |
| `expired` | Export artifact/result no longer available after published window |

**Status GETs return `200 OK`** when reading the request resource succeeds—even when `status = failed` or `status = denied`. The HTTP status describes the **read**, while the body describes the **workflow outcome**.

## 18. Reading Status and Returning Results

~~~http
GET /v1/me/privacy-requests/prq_801 HTTP/1.1
Authorization: Bearer <redacted-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "prq_801",
  "type": "export",
  "status": "completed",
  "completedAt": "2026-11-27T10:05:00Z",
  "result": {
    "format": "json",
    "schemaVersion": "1.0",
    "availableUntil": "2026-11-30T10:05:00Z",
    "downloadPath": "/v1/me/privacy-requests/prq_801/result"
  }
}
~~~

Timestamps above are **hypothetical illustration times**, not legal SLAs.

Invariants:

- Only authorized callers may view the request/status.
- `completedAt` is absent until workflow criteria truly finish.
- For exports, `downloadPath` appears only when an authorized downloadable artifact exists.
- `availableUntil` uses explicit UTC time and is enforced server-side.
- Fields belonging to other subjects never leak via status.

### Denied Outcome

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "prq_801",
  "type": "export",
  "status": "denied",
  "decisionCode": "IDENTITY_VERIFICATION_NOT_COMPLETED"
}
~~~

This response can still be `200` because the client **successfully read** an existing request resource. If the server knows right at `POST` time that a caller lacks permission to create a request, return the appropriate HTTP error immediately rather than creating a job just to mark it `denied` without reason.

## 19. Deletion Contracts: Defining “Completed” Precisely

A deletion workflow may span many systems. Avoid returning a simplistic final status without defining **deletion scope**.

Structured outcome example:

~~~json
{
  "id": "prq_802",
  "type": "deletion",
  "status": "partially_completed",
  "scope": {
    "categories": ["profile", "shipping-contact", "orders"]
  },
  "summary": {
    "deletedCategories": ["profile", "shipping-contact"],
    "restrictedCategories": ["transaction-records"],
    "pendingCategories": ["external-shipping-copy"]
  },
  "completedAt": null,
  "nextAction": "WAITING_FOR_EXTERNAL_CONFIRMATION"
}
~~~

Category names are **API conventions**, not a mandatory catalog. Never include record IDs, partner identities, or undisclosed sensitive reasons merely to add detail.

### Status Choices Must Be Honest

- `completed`: all obligations in scope **are defined as resolved** (including properly handled exceptions if the contract allows).
- `partially_completed`: parts remain pending or scope was bounded; never implies total erasure.
- `waiting_external`: awaiting outside confirmation.
- `failed`: workflow cannot continue automatically; operational action needed.
- `denied`: ineligible under policy/authority.

If retained categories are permitted under exceptions, another contract might name the terminal state `completed_with_exceptions`. What matters is **exact definitions of states, retained subsets, and communication**, not forcing every API to copy these exact strings.

### A `DELETE` Response Is Not Proof of Global Deletion

~~~http
HTTP/1.1 204 No Content
~~~

merely says an HTTP request succeeded with no response body. It **does not express distributed deletion progress**, lists no exceptions, and certifies nothing about copies elsewhere.

If an API deletes a single resource synchronously within guaranteed scope, `204` fits. For long workflows, a privacy-request/job resource gives far more truthful semantics.

## 20. Idempotency Rules and Safe Repeated Deletion

Request creation or deletion processing can hit timeouts or connection resets after the server persists the request.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Privacy Service
    participant D as Database
    C->>G: POST privacy request + Idempotency-Key
    G->>P: Forward request
    P->>D: Create prq_802 successfully
    D-->>P: COMMIT
    Note over G: Timeout waiting
    G-->>C: 504 Gateway Timeout
    C->>G: Retry same key and payload
    G-->>C: Return same result/request per contract
~~~

**`504` does not prove the request was not created**, so retrying with a fresh key can spawn two concurrent workflows.

An idempotency contract must define:

- Key scope (by user, tenant, operation, or resource).
- What same key + same payload returns.
- How same key + different payload is rejected.
- Key TTL and stored outcome state.
- Whether duplicate deletion requests for the same subject coalesce.
- Whether replaying deletion events causes unintended side effects.

Deletion logic usually needs idempotency in both **business steps and consumers**: an already-deleted record must not be recreated or fail the workflow simply because the same event arrived twice.

## 21. Exporting Personal Data: Defining Scope and Completeness

“Export my data” is too vague without specifying exactly what is included.

An export contract must define:

| Section | Question |
| --- | --- |
| Subject | Which verified person does the data belong to? |
| Categories | Profile, orders, transactions, event history, user-provided content? |
| Time range | All permitted history or a bounded window? |
| Source systems | Which sources feed the export? |
| Inclusion | Include in-progress, soft-deleted, or disputed records? |
| Exclusion | Other people's data, trade secrets, out-of-scope records? |
| Format | JSON, CSV, ZIP, or another format? |
| Encoding | UTF-8, timestamp formatting, currency/amounts, Unicode handling |
| Completeness | Snapshot as of when? Can late-arriving data be missing? |
| Delivery | Retrieval method, authentication, link expiration, integrity checks |

### Access Rights Differ from Data Portability Exports

Some policies or laws distinguish **a copy of data under processing** from **data eligible for portability**. Never assume an “export” must dump internal scores, inferences, third-party info, or exception-retained records.

Document which dataset the API supplies, why that scope fits, and how verification or lawful exclusions work.

### Multiple People in One Order

An order may contain:

~~~json
{
  "orderId": "ord_517",
  "buyerId": "cus_104",
  "recipientName": "A different recipient",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 2}
  ]
}
~~~

A customer requesting an export does not automatically gain the right to receive **all personal data of another recipient**, even on the same order. Contracts must handle redaction, field separation, and third-party rights.

## 22. Export Schemas Must Have Clear Versions and Data Types

A JSON export file might use:

~~~json
{
  "manifest": {
    "schemaVersion": "1.0",
    "generatedAt": "2026-11-27T10:05:00Z",
    "dataAsOf": "2026-11-27T10:00:00Z",
    "categories": ["profile", "orders"],
    "encoding": "UTF-8"
  },
  "profile": {
    "customerId": "cus_104",
    "displayName": "Nguyen An"
  },
  "orders": [
    {
      "id": "ord_517",
      "createdAt": "2026-11-25T08:00:00Z",
      "currency": "VND",
      "totalAmountMinor": 350000
    }
  ]
}
~~~

Notes:

- `schemaVersion` tells clients the file structure; do not tie it implicitly to API version.
- `generatedAt` is file-build time; `dataAsOf` is the logical cut-off if consistency guarantees exist.
- Timestamps require explicit timezones.
- Monetary values include explicit units and currencies, not locale-formatted strings.
- Included data categories are listed in the manifest.
- Distinguish “empty array” from “category excluded” when a category has no rows.

**Never claim a snapshot at `dataAsOf` if services were read at different times with no consistency mechanism.** Document skew or per-source time windows if needed.

### Multi-File Exports

A manifest can list:

~~~json
{
  "files": [
    {"name":"profile.json","category":"profile"},
    {"name":"orders.json","category":"orders"}
  ],
  "schemaVersion": "1.0"
}
~~~

When serving ZIP archives, generate archive paths safely to block path traversal and enforce permissions across **all contents**. Never embed access tokens or secrets inside manifest files.

## 23. CSV and JSON: Machine-Readable Does Not Mean Safe

**CSV** works nicely with spreadsheets, yet requires defining:

- Encoding (usually UTF-8).
- Headers and column order.
- Quoting/escaping of commas, quotes, and newlines.
- Representation of nulls, decimals, and timestamps.
- How repeated/nested fields split into tables.
- Spreadsheet opening behavior and formula risks.

### CSV Formula Injection

User-supplied strings starting with `=`, `+`, `-`, or `@` may be interpreted as formulas by spreadsheet apps. Example **illustrative risky input**:

~~~csv
customerId,displayName
cus_104,=1+1
~~~

Even though that example merely adds numbers, it shows input **no longer treated as plain text** by the opening tool. For CSV exports meant to be opened by humans in spreadsheets, apply formula-injection defenses suited to target tools—without silently corrupting raw values in canonical machine-interchange exports.

One approach offers **data-preserving JSON** alongside spreadsheet-safe CSV with documented escaping. Never claim a single naive escape covers every spreadsheet variant.

### JSON Strengths for Structure

JSON separates booleans, numbers, arrays, objects, and nulls, yet still needs clear schemas and units. Large integers or decimals can lose precision in JavaScript runtimes without conventions; represent money appropriately (e.g., minor units or decimal strings).

## 24. Export Delivery Channels Must Protect Files After Creation

Export files hold far more PII than a single API response. Design **download security** deliberately.

Options:

1. API requiring authentication on every file download.
2. Signed download URLs with very tight TTLs, only when aligned with risk.
3. Access via an intermediary service checking permissions and streaming bytes.
4. Extra authentication or confirmation steps before generating/downloading sensitive data.

Example:

~~~http
GET /v1/me/privacy-requests/prq_801/result HTTP/1.1
Authorization: Bearer <redacted-access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Disposition: attachment; filename="personal-data-export.json"
Cache-Control: no-store

[JSON export bytes]
~~~

In practice the body must be valid JSON; the bracketed line is an **illustrative placeholder for file bytes**, not literal JSON content.

### Signed URLs Do Not Grant Exemption from Access Controls

A signed URL normally acts as a **capability**: whoever holds it can download within the validity window. Depending on deployment, it can leak via logs, chat, browser history, or referrers.

Considerations:

- Short lifetimes and narrow permissions.
- Never log raw secret-carrying URLs.
- Require HTTPS.
- One-time or download-count limits where fitting.
- Revocation and source-file deletion policies.
- Exact object, subject/tenant binding—never another request's URL.
- When redirecting, avoid leaking `Authorization` headers to untrusted hosts.

**Returning a link does not mean the requester downloaded or viewed the file.** Audit creation and download separately if the domain requires it.

## 25. Dedicated Lifecycle for Export Files

An export file is itself a copy of personal data and requires its **own retention policy**, usually much shorter than source data based on risk and usage.

Flow:

~~~mermaid
flowchart LR
    A["Export requested"] --> B["Build file"]
    B --> C["Available for download"]
    C --> D["Expired"]
    D --> E["Delete artifact + invalidate link"]
~~~

Files must not sit around forever merely because the user never downloaded them. Once expired:

~~~http
GET /v1/me/privacy-requests/prq_801/result HTTP/1.1
Authorization: Bearer <redacted-access-token>
~~~

The server may return `410 Gone` **if the contract treats the result resource as previously existing, now permanently unavailable, and safe to disclose**, or another status matching concealment/security policy. `410` is not mandatory for all expired files.

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/export-expired",
  "title": "Data export result has expired",
  "status": 410,
  "code": "EXPORT_EXPIRED"
}
~~~

If the caller lacks permission on the request, the server **must not return `410` with IDs/details confirming someone else's file once existed**. Check permissions before disclosing lifecycle states.

### Do Not Rely Only on Expiring the URL

When a URL expires, the underlying file may still sit in object storage or backups. Implement **actual artifact deletion**, verify storage lifecycle rules, and block stale links from reaching data.

## 26. HTTP Errors for Retention, Deletion, and Export Contracts

| Scenario | Status to Consider | Notes |
| --- | --- | --- |
| Missing or invalid token | `401 Unauthorized` | Needs appropriate `WWW-Authenticate` challenge |
| Caller lacks permission to create/read request | `403 Forbidden` | Disclose nothing about other subjects |
| Requested resource missing or concealed | `404 Not Found` | Protects against enumeration |
| Valid request accepted for deferred work | `202 Accepted` | Does not prove deletion/export completed |
| Request resource creation completed | `201 Created` | Distinguish job resource from final business outcome |
| Reading job status succeeds | `200 OK` | Body may report `status=failed` |
| Request state conflict | `409 Conflict` | E.g., cannot create conflicting workflow |
| `If-Match` precondition failed | `412 Precondition Failed` | Used when HTTP precondition fails |
| Invalid scope/category | `400` or `422` | Consistent validation policy |
| Export expired and disclosure allowed | `410 Gone` | Depends on semantics and authorization |
| Request rate limit exceeded | `429 Too Many Requests` | Include `Retry-After` if applicable |
| Dependent service unavailable | `503 Service Unavailable` | Bounded retry/backoff |
| Gateway timed out waiting for service | `504 Gateway Timeout` | Do not conclude request was not persisted |
| No HTTP response received | **No HTTP status** | Client-side transport/timeout failure |

### Structured Error

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/privacy-request-forbidden",
  "title": "Not authorized for this request",
  "status": 403,
  "code": "PRIVACY_REQUEST_FORBIDDEN"
}
~~~

`code` is an API extension, not a mandatory member of Problem Details. Never include `subjectEmail` or someone else's tenant ID in errors explaining why the caller was denied.

### Downstream Failures Do Not Mean Every GET Must Return 500

If a deletion job hits a snag on one step, reading its status can still return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "prq_802",
  "type": "deletion",
  "status": "action_required",
  "reasonCode": "EXTERNAL_CONFIRMATION_PENDING"
}
~~~

`200` reflects a successful **GET**, while the body describes the stalled workflow. Reserve `5xx` for when the current HTTP request itself encounters a server error.

## 27. Preventing Leaks via Pagination, Filtering, and Export Metadata

Endpoint listing privacy requests:

~~~http
GET /v1/me/privacy-requests?limit=20&sort=-requestedAt HTTP/1.1
Authorization: Bearer <access-token>
~~~

The server must:

1. Extract the authenticated principal.
2. Determine the permitted subject/tenant scope.
3. **Filter by permission before** sorting, counting, and paginating.
4. Bind cursors to the permission scope.
5. Return only permitted metadata.

Never compute `totalCount` across the whole organization while returning only the user's requests. Count metadata leaks how many deletion/export requests others filed.

Similarly, forbid `?subjectId=cus_999` to probe privacy request status when the caller is not authorized to act for `cus_999`.

### Sorting and Filtering on Sensitive Fields

Do not expose sorting/filtering by email, personal identifiers, or investigation status merely because database columns exist. **Filtering and sorting also leak information** through ordering or empty vs. non-empty results.

## 28. Deletion Workflows Must Handle Concurrent Updates and Data Restoration

A classic problem:

~~~text
T0: Subject cus_104 submits deletion request
T1: Orders begins clearing delivery contact links
T2: An old webhook updates cus_104's address
T3: CRM sync writes back the deleted phone number
~~~

This is not just event ordering; it is **whether new writes are accepted after a deletion decision**.

Mitigations:

- Mark the subject as restricted / undergoing deletion in the identity-owning service.
- Block writes lacking a valid basis, or require explicit re-authorization flows.
- Use entity versions/states in conditional updates.
- Define whether edits, permission changes, or re-registration may create new data.
- Monitor and clean up records resurrected by legacy syncs.
- Reconcile continuously until all linked systems converge on the committed outcome.

Never assume “just run deletion again” works if legacy pipelines keep recreating copies indefinitely.

### Races with Exports

If a user requests an export and then requests deletion, the export dataset may reflect state **before** or **after** deletion starts. Contracts must specify data cutoffs, whether download rights survive deletion, and temporary file retention.

An export built prior to deletion that lingers afterward is **a personal data copy needing governance**—never treat it as out of scope merely because it came from an earlier valid request.

## 29. Auditing: Prove Workflow Execution Without Hoarding PII

Systems must prove requests were received, verified, and processed. Still, audit logs must not become **a permanent archive of all data the user asked to delete**.

Illustrative minimal audit record:

~~~json
{
  "eventId": "evt_9001",
  "requestId": "prq_802",
  "eventType": "privacy.deletion.completed",
  "occurredAt": "2026-11-27T10:05:00Z",
  "actorKind": "verified-data-subject",
  "tenantRef": "org_a",
  "policyVersion": "v4",
  "resultCode": "COMPLETED_WITH_APPROVED_EXCEPTIONS",
  "systemsAcknowledged": 6
}
~~~

Audit data must be protected and have its own retention. References like `tenantRef` or `requestId` can still link to individuals, so never treat them as “non-PII” by default.

### Distinguish Key Timestamps

- `requestedAt`: request recorded.
- `verifiedAt`: requester verification completed, if required.
- `startedAt`: workflow began processing.
- `sourceDeletedAt`: source data deleted.
- `downstreamConfirmedAt`: consumers/partners confirmed.
- `completedAt`: outcome met contract definition.
- `exportDownloadedAt`: authorized party downloaded file, if tracked.
- `artifactExpiredAt`: export file expired.

Never collapse all of those into one `deletedAt` timestamp and claim it proves global completion.

### Bounded Evidence

A service returning “deletion succeeded” provides a receipt/acknowledgment, yet cannot independently prove every external copy or client device purged the data. Contracts and operational reports should express certainty accurately.

## 30. OpenAPI Must Publish Lifecycles, Not Just Schemas

Illustrative OpenAPI 3.0.3 excerpt:

~~~yaml
openapi: 3.0.3
info:
  title: Privacy Requests Integration API
  version: 1.0.0

paths:
  /v1/me/privacy-requests:
    post:
      summary: Submit a data export or deletion request
      description: >
        Subject is derived from the authenticated principal;
        the API may require additional verification.
        A 202 response only confirms acceptance for processing.
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [type]
              properties:
                type:
                  type: string
                  enum: [export, deletion]
                format:
                  type: string
                  enum: [json, csv]
                  description: Used when type=export
      responses:
        '202':
          description: Accepted for asynchronous processing
          headers:
            Location:
              description: URI for tracking request status
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/PrivacyRequest'
        '400':
          description: Invalid request
        '401':
          description: Missing or invalid authentication
        '403':
          description: Forbidden
        '429':
          description: Rate limit exceeded

  /v1/me/privacy-requests/{requestId}:
    get:
      summary: View privacy request status
      security:
        - bearerAuth: []
      parameters:
        - name: requestId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Status retrieved successfully
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/PrivacyRequest'
        '404':
          description: Not found or concealed

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    PrivacyRequest:
      type: object
      required: [id, type, status]
      properties:
        id:
          type: string
        type:
          type: string
          enum: [export, deletion]
        status:
          type: string
          enum: [queued, processing, completed, denied, failed]
        requestedAt:
          type: string
          format: date-time
~~~

This is a **learning excerpt**, not a full production contract: it omits additional public statuses, Problem Details error schemas, verification rules, scope, permissions, download endpoints, file security, retention SLAs, and idempotency. Real docs/contracts must cover those.

### Additional Documentation Needed Outside OpenAPI

- Data categories covered and applicable rights/exceptions.
- Who may create and read requests, and whether delegation/representation is supported.
- Identity verification procedures and anti-abuse limits.
- Processing timelines and notification rules per policy.
- Definitions of `completed` and `partially_completed`.
- Covered data sources/third parties and commitment levels.
- Export formats, schema versions, and completeness bounds.
- File expiration and download rules.
- Handling of backups, restores, logs, and events.
- Behavior for retries, timeouts, duplicate requests, and permission changes.

## 31. Performance and Reliability of Privacy Workflows

Scanning every system synchronously inside one HTTP request stalls clients and causes timeouts. For large datasets, use **asynchronous jobs**, capacity limits, and observable states.

### Operational Principles

- Offload heavy work to a reliable queue or workflow engine.
- Separate **acceptance** from **completion**.
- Rate-limit exports to prevent DoS.
- Implement retries/backoff that are idempotent and never leak data in errors.
- Set per-step timeouts and post-timeout handling.
- Track backlogs, queue waits, downstream failures, and deadlines.
- Never auto-mark completion when acknowledgments are missing.
- Define how deletion requests interact with in-flight export jobs.
- Allow audited operator intervention when workflows hit exceptions.
- Stream large files safely rather than buffering everything in one process's memory.

### Timeouts Do Not Prove Work Did Not Happen

If a client gets `504 Gateway Timeout` after POSTing a deletion request, Privacy Service may still have persisted the request. Clients should poll status or retry with the **same idempotency key and payload** per contract, rather than firing unrelated new requests.

### Reliability Ties to Completion Coverage

A workflow that “succeeds 99% of the time” yet routinely skips the data warehouse fails privacy obligations. Measure **coverage against the data inventory**, not just HTTP 2xx rates. Every system must either process/acknowledge or record a justified exception.

## 32. Case Study: Customer Requests Export Then Deletion

**Scenario:** `cus_104` placed multiple orders with `org_a`. The platform includes Customer, Orders, Payments, Shipping, Search, Analytics, and backups. The customer requests a data export and subsequently requests deletion within permitted scope.

### Phase 1 — Verification and Data Export

1. Customer signs in and completes step-up verification per policy.
2. Client sends `POST /v1/me/privacy-requests` with `type=export`.
3. Server returns `202 Accepted` with request `prq_801`.
4. Privacy Service gathers authorized data across services within scope.
5. Job redacts third-party data, records the cutoff timestamp, and sets `schemaVersion`.
6. File is protected by access controls and given a download expiration.
7. Client polls status and downloads the file via the authorized mechanism.
8. Expired file is purged per export retention policy.

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Privacy API
    participant S as Source services
    participant F as Secure export store
    U->>P: POST export request
    P-->>U: 202 + prq_801
    P->>S: Gather data within permission/scope
    S-->>P: Authorized data
    P->>F: Build artifact with TTL
    F-->>P: File ready
    U->>P: GET prq_801
    P-->>U: 200 + status=completed
    U->>P: GET prq_801/result + auth
    P-->>U: Authorized export file
~~~

### Phase 2 — Deletion Intake and Processing

1. Customer submits deletion request after export finishes.
2. Privacy Service re-verifies permissions and resolves scope/exceptions.
3. Locks or restricts write paths prone to recreating PII per policy.
4. Dispatches processing requests to Customer, Orders, Search, Analytics, and relevant partners.
5. Payments identifies records required under valid bases and moves them to restricted retention if applicable.
6. Search confirms index cleanup and applies replay/tombstone guards.
7. Privacy Service aggregates acknowledgments; unfinished steps keep status incomplete.
8. Backups follow schedule and restore re-deletion mechanisms.
9. Client receives outcome with status and disclosable exceptions.

### Phase 3 — Reconciliation

Verifiable operational check:

~~~text
Customer source:        in-scope data processed
Orders contact fields:  removed/minimized per policy
Search index:           no active matching records remain
Analytics:              processed or retained under valid exception
Shipping partner:       notified/confirmed per contract
Export artifacts:       TTL enforced
Backup restore drill:   deleted PII does not re-enter active data
Audit:                  minimal evidence preserved and protected
~~~

Never equate “processed across systems we control” with “zero copies exist anywhere on earth,” especially for already-downloaded files or data legitimately processed by third parties.

## 33. Common Misconceptions

| Misconception | Why It Is Wrong | Better Design |
| --- | --- | --- |
| “DELETE returning 204 means erased everywhere” | 204 only reflects HTTP handling within local scope | Document scope, jobs, and acknowledgments |
| “Disabling an account deletes data” | Records may stay intact | Separate account lifecycle from erasure |
| “Soft delete satisfies every request” | Records still exist | Apply retention/expiry and downstream cleanup |
| “Hashing IDs makes them anonymous” | Still linkable/re-identifiable | Distinguish pseudonymization from anonymization |
| “Keep all PII for the same period” | Purposes and obligations differ | Retention by category and purpose |
| “Keep forever under legal hold to be safe” | Holds require basis, authority, and scope | Approval, review, and release workflows |
| “Publishing deletion event means done” | Consumers may not have processed it | Acknowledgments, retries, reconciliation |
| “Deleting source auto-clears indexes” | Replicas, search, caches have own lifecycles | Actively process copies |
| “Backups are unrelated to deletion” | Restores can resurrect erased data | Backup policy + re-delete on restore |
| “CSV is harmless plain text” | Spreadsheets may execute formulas | Format-safe export policies |
| “Signed URLs stay safe forever” | URLs are leakable capabilities | Short TTL, protection, no secret logging |
| “Exports need no cleanup after download” | Creates long-lived PII stores | TTL and artifact deletion |
| “Valid token can export any subjectId” | Exposes others' data | Resolve `me` from principal; authorized delegation |
| “GET failed job must return 500” | GET reading job status succeeded | `200` + workflow status |
| “504 means deletion request wasn't created” | Backend may have committed | Idempotency and status reconciliation |
| “Completed means absolute zero retention” | Valid exceptions may exist | Define completion and retained subsets |
| “Once deleted, old events are harmless” | Replays can resurrect data | Tombstones/versions and rebuild tests |
| “Server can recall downloaded files” | Copies outside server leave control | Publish boundaries and recipient duties |
| “Retention changes don't impact APIs” | Available/exportable data shifts | Assess breaking changes and notify |

## 34. Test Matrix for Retention, Deletion, and Export Contracts

A test suite can cover:

| Scenario | Expected Outcome |
| --- | --- |
| User self-service export | Properly verified; receives only permitted data |
| Client omits token | `401` with proper challenge |
| User reads someone else's privacy request | `403`/`404`, zero metadata leaked |
| Admin acts on behalf without permission | Denied per policy |
| Incomplete identity verification | Required step-up state or proper error |
| POST export accepted | `202`, tracking resource, never claims file ready |
| GET failed job status | `200` with workflow `failed` if GET succeeded |
| Export missing a source | Never reports `completed` if required scope data is missing |
| Export includes third-party data | Redacted/excluded per policy |
| Unicode JSON export | UTF-8, schema/version, timestamps, numeric semantics accurate |
| CSV starting with formula character | Handled per export type and target tool |
| Expired export artifact | Download blocked; artifact purged per TTL |
| Signed URL tampered to another object | Access blocked |
| Duplicate deletion POST with same key | No duplicate workflows outside contract |
| Reused idempotency key with different payload | Rejected per policy |
| Downstream timeout | Pending/error status, never faked completion |
| Old event backfilled post-deletion | Erased data never recreated |
| Old backup restored | Re-deletion/restriction applied before serving |
| Active legal hold | Not improperly deleted; restricted and logged as exception |
| Legal hold lifted | Workflow resumes per retention rule |
| Source deleted, search stale | Caught by reconciliation |
| User permissions revoked mid-export | Enforced per policy at defined checkpoints |
| Two tenants with similar IDs | No cross-tenant reads, deletes, or exports |
| Caches holding old export/status | Never served across principals; TTL accurate |
| Logs for requests with emails/tokens | Properly redacted and governed by retention |
| Download after result expiration | Right HTTP status, no subject leaked |
| Gateway returns HTML error | Client falls back gracefully rather than blindly parsing JSON |

### Testing Goes Beyond HTTP Status

A `202 Accepted` test on deletion only proves the endpoint accepted the request; **it does not prove the workflow completed**. Test final states, impacted systems, remaining data, exceptions, and behavior after restores/replays.

Avoid real personal data in non-production environments; use synthetic fixtures and restrict access to sensitive test suites.

## 35. Checklist Before Publishing Privacy APIs

- [ ] PII categories and **data inventory** mapped across services, caches, logs, search, backups, and partners.
- [ ] Each category has a retention rule covering purpose, start trigger, duration, exceptions, and expiry action.
- [ ] Contract timelines distinguished from applicable legal/policy mandates.
- [ ] Account disable, soft delete, hard delete, restricted retention, and anonymization clearly separated.
- [ ] Legal holds governed by authority, scope, reviews, and release rules.
- [ ] Async request model defines statuses and explicit completion criteria.
- [ ] `201`/`202`/`200`/`204` used with accurate semantics; never claim erased on intake.
- [ ] Users/representatives adequately verified before reading or exporting sensitive data.
- [ ] Clients cannot supply arbitrary subjects/tenants to export or delete.
- [ ] Lists, cursors, counts, and errors never leak others' requests.
- [ ] Export scope documented, including exclusions and third-party data rules.
- [ ] Exports specify format/`schemaVersion`, encoding, timestamps, units, and consistency anchors.
- [ ] CSV/spreadsheets assessed for formula injection; JSON preserves numeric precision.
- [ ] Downloads protected by auth or scoped capabilities, TTL, artifact cleanup, and zero secret logging.
- [ ] Deletion workflows support retries/idempotency, acknowledgments, and downstream reconciliation.
- [ ] Safeguards block data resurrection from event replays, restores, backfills, and concurrent writes.
- [ ] Backups define retention schedules and post-restore re-delete/restrict procedures.
- [ ] Logs/audits retain minimal evidence without keeping erasable PII absent valid basis.
- [ ] Access/role policies and field-level privacy enforced across every service and export file.
- [ ] Contract tests cover timeouts, caches, legal holds, partial completion, and tenant isolation.
- [ ] API documents practical limits on copies already transferred to external recipients.
- [ ] Changes to retention, deletion scope, and export schemas evaluated for compatibility before rollout.

## 36. Scenario Practice

**Scenario A — account closure.** A user clicks “Delete account.” The backend sets `status=disabled` and returns `204`, leaving profile, address, and search index intact. Can it claim “all data deleted”?

**Hint:** No. Disabling is an account state; distinguish it from data processing actions and committed scopes.

**Scenario B — backups.** The primary database deleted the data, yet last week's backup might be restored next month. What is missing?

**Hint:** Backup retention schedules and a restore-time procedure reapplying deletions/restrictions before serving users again.

**Scenario C — legal hold.** A transaction record must be kept under a valid obligation, though a verified deletion request arrived. Should it be marked `completed`?

**Hint:** Only if the contract defines “completed with handled exceptions” and communicates exceptions properly; never claim retained records were erased.

**Scenario D — cross-user export.** `usr_17`'s token sends `subjectId=cus_999` to export a profile. The backend checks only token expiration. What is wrong?

**Hint:** Authentication does not replace object authorization. Verify delegation authority or derive subject strictly from the authenticated principal.

**Scenario E — `202` and completion.** A deletion POST returns `202 Accepted`. The UI immediately displays “Your data has been deleted.” Is that accurate?

**Hint:** No. `202` means accepted for processing; wait for the verified terminal status.

**Scenario F — event replay.** Search deletes a customer, then a consumer receives an old update event and recreates the record. How do you stop this?

**Hint:** Tombstones/versions, event precedence rules, deletion-aware rebuilds, and replay testing.

**Scenario G — export files.** The system expires download links after 48 hours yet keeps files in storage forever. Does that satisfy export artifact retention?

**Hint:** No. Expiring URLs differs from deleting artifacts; implement real file-cleanup lifecycles.

**Scenario H — third-party data.** A customer's order includes another recipient's phone number. May the customer's export include that phone number?

**Hint:** Depends on applicable rights and processing bases; never assume third-party data is freely exportable just because it sits on the same order.

**Scenario I — gateway error.** A client POSTs a deletion request, gets `504`, and fires 10 more POSTs with fresh keys. What happens?

**Hint:** Multiple workflows may start because the backend may have committed despite the gateway timeout. Use a stable idempotency key and status lookups/reconciliation.

**Scenario J — formats.** A CSV file contains `=1+1` from a user-entered name. What can happen when opened in a spreadsheet?

**Hint:** Spreadsheet tools can evaluate it as a formula. Sanitize CSV exports per target use to prevent formula injection.

**Scenario K — out-of-scope total count.** `GET /privacy-requests` returns only the user's single request, yet `totalCount` counts requests across the entire tenant. Is this a problem?

**Hint:** It can leak others' activity. Counts and pagination must enforce the same permission scope.

**Scenario L — “anonymized” claim.** Analytics replaces `customerId` with a hash traceable back to customers via another table. Is the data fully anonymous?

**Hint:** Not from that step alone; it remains pseudonymization and stays subject to personal data policies.

## Summary

**Contracts for retention, deletion, and export of personal data cover the full data lifecycle**, not three isolated endpoints. Retention specifies data categories, purposes, start triggers, and exceptions; deletion distinguishes account status, source erasure, replicas, backups, and justified retained records; exports specify subject, scope, formats, completeness, and secure delivery.

For integration APIs, **verify the requester accurately, authorize by subject/tenant, separate acceptance from completion, never over-promise, guard export files with TTLs and proper access controls, stop data resurrection from events/restores, and retain minimal auditable evidence**. A contract transparent about boundaries and exceptions is far more trustworthy than a “deleted everything” response that connected systems cannot back up.
