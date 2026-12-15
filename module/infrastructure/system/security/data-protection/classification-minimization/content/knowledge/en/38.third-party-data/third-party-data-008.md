# Deletion confirmation — Scoped and evidence-backed third-party deletion verification

## 1. What is deletion confirmation?

**Deletion confirmation** is the process of **receiving, validating, reconciling, and storing evidence showing to what extent a third party handled a data deletion or restriction request** across defined datasets, copies, recipients, and timestamps. The focus goes beyond merely "sending a deletion email" — it establishes **who holds authority to confirm, which exact action they confirm, what remains lawfully retained, which subprocessors acted, and what conclusions the organization may truthfully claim from that evidence**.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this topic extends the chain: **inventory -> classification -> purpose and recipient scoping -> sharing minimization -> retention -> deletion -> verification and auditing**. Third parties may include SaaS vendors, cloud providers, payment processors, marketing tools, support platforms, analytics services, AI providers, email/SMS relays, or subprocessors. Data sent to them can spawn **copies across production tables, exports, search indexes, caches, backups, logs, sandboxes, and downstream systems**.

Illustrative e-commerce example:

~~~text
Customer data at primary application
  -> Support SaaS (ticket / attachment)
  -> Marketing automation provider (contact / segment)
  -> Delivery partner (address / shipment)
  -> Analytics vendor (event / profile)
  -> SaaS/cloud subprocessors (backup / search / logs)
~~~

When a purpose ends or a valid deletion request arrives, **deleting records from the origin database does not erase already-shared copies**. Systems must dispatch authorized scoped instructions to every recipient, verify replies, track exceptions, and avoid over-promising outcomes to data subjects.

### 1.1. Questions learners should answer

- Which third parties actually received data, and which exact fields?
- In what role, for which purpose, and under which agreement do they process it?
- Does the deletion request target a record, subject, tenant, dataset, account, or entire contract?
- What does `"Deleted"` mean in the provider's API, UI, or email?
- How do we account for backups, recycle bins, exports, caches, logs, and subprocessors?
- What evidence suffices to support a strictly scoped conclusion?
- How do we handle `202 Accepted`, timeouts, rejections, or receipt-only confirmations?
- Who tracks SLAs, retention/legal holds, and unverifiable outcomes?
- How do we retain minimal proof without building another PII warehouse?
- How do we stop integrations from re-syncing deleted data afterward?

### 1.2. Learning objectives

After this lesson, learners will be able to:

1. Distinguish acknowledgements, logical deletions, provider-declared completions, and scoped verifications.
2. Build data/recipient inventories linking third-party copies, contracts, and subprocessors.
3. Construct deletion requests with verified identity, authority, data scope, and safe reason codes.
4. Define evidence tiers and reporting phrasing that never overclaims beyond verified proof.
5. Design asynchronous request lifecycles covering webhooks, polling, retries, and idempotency.
6. Assess retention schedules, legal holds, backup expiry, and data recovery risks.
7. Design receipts/certificates alongside authenticity and integrity controls for confirmations.
8. Build runbooks handling missing, inconsistent, rejected, or mis-scoped vendor responses.
9. Integrate deletion confirmation into privacy/audit workflows and deletion ledgers.
10. Test the end-to-end flow across SaaS, cloud infra, messaging, exports, and multi-tenant cases.

## 2. Request acknowledgement differs from deletion confirmation

Systems often misuse `"complete"` across incompatible meanings. Without strict definitions, dashboards report false conclusions.

| Tier | Example evidence | Reasonable conclusion | Still unproven |
| --- | --- | --- | --- |
| `REQUEST_PREPARED` | Internal case with targets | Request drafted | Vendor received it |
| `REQUEST_SENT` | Outbound delivery attempt | System dispatched it | Recipient processed it |
| `DELIVERY_ACKNOWLEDGED` | HTTP response, email receipt | Recipient accepted per contract | Deletion started |
| `PROCESSING` | Vendor job status | Job in progress | All copies erased |
| `ACTIVE_RECORD_NOT_VISIBLE` | API/UI no longer returns record | Absent along this inspection path | Recycle bins/backups purged |
| `PROVIDER_DELETE_CONFIRMED` | Vendor confirmation stating scope/semantics | Vendor attests completion under terms | Every physical byte overwritten |
| `COPY_RETENTION_GOVERNED` | Backup/hold policy + restore guard | Retained copy remains governed | Copy was deleted |
| `SUBPROCESSOR_CONFIRMATION_PENDING` | Vendor lacks downstream receipt | Chain remains open | All recipients erased |
| `VERIFIED_FOR_DECLARED_SCOPE` | Reconciled targets + evidence | In-scope targets resolved per policy | Zero unknown uninventoried copies |
| `NOT_VERIFIABLE` | Lacks rights/docs/tooling to verify | Evidence gap exists | Successful erasure |

### 2.1. HTTP `200`/`204` and `202` do not prove physical erasure

An API may return `204 No Content` because a row moved to soft-delete or became hidden to the current tenant; `202 Accepted` merely signals queueing. **Interpret semantics strictly from the provider's API contract** and corroborate against live state — never guess from HTTP status codes alone.

### 2.2. Active record deletion differs from backup purging

Vendors often wipe active SaaS contacts immediately while retaining backups across approved recovery cycles. Confirmations must clarify **active datasets, recycle bins, derived data, vendor-managed backups, and subprocessors**, plus unobservable paths. Never declare `"permanently erased everywhere"` when exceptions or unknowns persist.

### 2.3. Vendor confirmations provide evidence strictly within scope

An email or certificate proves the provider's formal commitment and operational report — **never forensic proof across every storage block**. Document exact verification level and source instead of claiming `"zero bytes remain"` because a PDF arrived.

## 3. Stakeholders and accountability boundaries

### 3.1. Controllers, processors, and recipients are not interchangeable labels

Across legal regimes and contracts, duties depend on concrete roles and purposes. A **controller/data owner** decides key purposes and means; a **processor/service provider** acts within assigned instructions; an independent recipient may operate under distinct lawful grounds and retention rules. Never assume every vendor is a processor or every data class shares one erasure basis.

### 3.2. Execution responsibility matrix

| Role | Responsibility |
| --- | --- |
| Data owner / business owner | Assess data necessity, purposes, and recipient scope |
| Privacy/records reviewer | Validate erasure bases, retention, holds, exceptions, and subject messaging |
| Vendor management / procurement | Manage contracts, DPAs, subprocessors, escalations |
| Integration owner | Map remote IDs, API semantics, and block re-creation syncs |
| Security/platform team | Enforce identity, signed callbacks, credentials, and auditing |
| Deletion orchestrator | Drive cases/manifests, requests, retries, and reconciliation |
| Vendor/recipient | Execute per obligations, return statuses/evidence, coordinate downstream |
| Subprocessor | Act within assigned scope under contractual chain |
| Auditor | Verify traceability and truthfulness of conclusions |

### 3.3. Shared responsibility never justifies closing cases prematurely

`"We asked the vendor; the rest is on them"` fails whenever the case aims to verify deletion. Integration owners must still track acknowledgements, scope, deadlines, exceptions, subprocessors, and open pending targets.

### 3.4. Controller-to-controller transfers require separate handling

Independent recipients hold separate obligations and valid processing purposes; sender delete requests do not automatically wipe every dataset across all recipient purposes. Clarify contracts, authority, sender-supplied vs recipient-generated records, and privacy/legal decisions before asserting absolute erasure rights.

## 4. Data maps and recipient inventories before deletion requests

### 4.1. At least two connected graphs

1. **Data graph:** source asset -> fields/subjects -> exports/transforms -> remote record IDs.
2. **Recipient graph:** internal service -> vendor -> subprocessor -> regional replicas/backups/analytics sinks.

Listing vendor company names in contracts without tracing data flows cannot tell you what to delete.

~~~mermaid
flowchart TD
  A["Source data catalog"] --> B["Approved integration contract"]
  B --> C["SaaS contact/ticket"]
  B --> D["Payment / delivery processor"]
  B --> E["Analytics / AI provider"]
  C --> F["Vendor search/cache"]
  C --> G["Vendor subprocessor"]
  D --> H["Transaction evidence / retained records"]
  E --> I["Derived events / datasets"]
  C --> J["Vendor backups"]
  E --> K["Vendor logs/archives"]
  G --> L["Subprocessor backup"]
~~~

### 4.2. Recipient inventory record

| Field | Illustrative example | Why it is needed |
| --- | --- | --- |
| `recipient_ref` | `support-saas-opaque` | Pinpoints exact partner |
| `role_ref` | Processor under specific DPA | Selects contractual workflow |
| `integration_owner` | `customer-support-team` | Accountable owner |
| `data_categories` | Contacts, tickets, attachments | Scopes deletion targets |
| `approved_purposes` | Ticket resolution | Determines eligibility |
| `remote_namespace` | Verified workspace/tenant ID | Prevents wiping wrong tenants |
| `remote_record_ref` | Opaque contact/ticket ref | Targets exact object |
| `recipient_regions` | Per contract details | Identifies backup/copy regions |
| `subprocessors_ref` | Approved chain/version | Discovers downstream copies |
| `retention_terms_ref` | DPA/retention schedule | Tracks exceptions and expiries |
| `deletion_api_contract_ref` | API version/semantics | Drives execution/verification |
| `confirmation_method` | Poll/status/email/signed receipt | Captures evidence |
| `last_data_flow_event` | Timestamp/sync ref | Blocks data resurrection |
| `external_exports_ref` | Data/recipient copy registry | Tracks downloaded files |

### 4.3. Do not inventory only active vendors

Offboarded vendors may retain copies under retention schedules or backups. Legacy CSV, SFTP, email, shared-drive, marketplace, or support exports remain active data recipients. Include **historical integrations** and `"unknown recipients requiring review"`.

### 4.4. Data rarely stays confined to primary workspaces

A contact synced to Support SaaS may flow onward to BI tools, marketing lists, ticket attachments, and audit logs. Deleting the primary contact never proves derivative copies vanished. Map both **logical resources and derived copies**.

## 5. Scoping deletions: what, where, and why?

Deletion triggers span subject rights, end-of-purpose, retention expiry, vendor offboarding, security incidents, and data corrections — each carrying distinct scopes and exemptions.

### 5.1. Scope axes

- **Subject:** individual, account, profile, verified aliases.
- **Tenant:** corporate customer workspace or project.
- **Record:** contact, ticket, order, attachment, campaign item.
- **Data category/field:** email, phone, address, interaction text, event metadata.
- **Purpose:** support, analytics, delivery, fraud, billing, research.
- **Recipient:** specific vendor, subprocessor, or partner.
- **Time/version:** records synced during a specific window or schema version.
- **Action:** delete, purge, restrict access, anonymize, stop processing, or hold/review.
- **Retention exception:** statutory duties, security audits, backups, legal holds.

### 5.2. Scoping requests tightly

`"Remove marketing contact"` must never expand into `"wipe entire vendor account"` if that SaaS stores valid support tickets or multi-tenant data. Conversely, dropping a contact from an active campaign falls short if the purpose ended and legacy segment exports linger.

### 5.3. Identity mapping and aliases

Never dispatch naive `"delete everything matching this email"` commands where emails get recycled, tied to multiple accounts, or mistyped. Maintain verified mappings across **trusted internal subjects, vendor tenants/workspaces, remote IDs, and ownership**. Use opaque refs or privacy-safe lookups to protect PII, transmitting raw identifiers only when genuinely essential and approved.

### 5.4. Multi-subject records

Support tickets may mention two individuals; invoices link customers and employees; shared docs hold co-owners. Blanket deletion wipes others' valid records, while full retention violates scope limits. Assess **selective redaction, partial deletion, restricted retention**, and business authority.

## 6. When to delete vs when to restrict?

### 6.1. Decision matrix

| Scenario | Preliminary decision | What to verify |
| --- | --- | --- |
| Purpose ended, retention expired, zero holds | Delete eligible copies | Scope, downstream, evidence |
| Active legal hold | Retain strictly restricted scope | Hold owner, review/expiry |
| Vendor backups within DR window | Controlled retention + restore gate | Backup terms, access, expiry |
| Processor supports soft-delete only | Review purge workflow/terms | UI hidden != purge |
| Data still serves another valid purpose | Partial / restrict / retain | Legal basis / need-to-know |
| Remote record mapping unclear | Pause + verify identity | Never guess by email |
| Contract lacks deletion mechanisms | Escalate / mitigate | Alternatives and accountability |
| Subprocessor delays confirmation | Mark downstream pending | Owner, deadline, follow-up |
| Vendor account closed yet exports exist | Copy-specific cleanup | Recipients and backup policies |
| Unauthorized sharing uncovered | Contain + incident response | Preserve held forensic evidence |

### 6.2. Never keep forever just because "it's in backups"

Backups may block instant row removal, yet still require **expiry limits, tightened access, restore gates, and policy-backed disposition**. Never turn `"backups are hard to purge"` into unreviewed indefinite retention.

### 6.3. Never destroy held evidence without authority

Records bound by statutory preservation or active case holds must not be wiped prematurely just to hit ticket closure metrics. Flag held slices `RETAINED_WITH_REASON` and bar unrelated reuse, narrowing holds strictly to covered records rather than freezing whole vendors.

## 7. Contracts, DPAs, and deletion confirmation terms

### 7.1. Technical details required before integration

A generic clause saying `"data shall be deleted when requested"` is operationally useless. Verify beforehand:

| Clause / operation | Key questions |
| --- | --- |
| Scope and identifiers | Deleted by account, subject, record, field, or tenant? |
| API/UI semantics | Soft-delete, disable, archive, purge, or async job? |
| Active data timelines | Exact SLA windows per contract terms? |
| Backup retention | Backup retention periods, expiry, restore guards? |
| Logs/security records | Which fields stay retained and why? |
| Subprocessors | Who receives data and who must confirm? |
| Data return/exports | How are generated/handed-off exports handled? |
| Termination/offboarding | Exact disposition rules at contract end? |
| Confirmation contents | Scope, method, timestamp, status, signer, exceptions? |
| Verification rights | API readbacks, docs, audit/assurance reports? |
| Disputes/escalation | Who owns missed SLAs or mis-scoped wipes? |
| Security incidents | How do breaches/leaked tokens differ from routine wipes? |
| Regions/transfers | Cross-region backup or routing conditions? |
| Change notifications | Notice guarantees when retention, subprocessors, or APIs change? |

### 7.2. Never invent statutory deadlines

Day counts inside examples act solely as **design placeholders**, never universal SLAs or legal rules. Real deadlines derive from **applicable laws, DPAs/contracts, vendor terms, and organizational policies** verified by competent owners.

### 7.3. Independent recipients require distinct workflows

Processor DPAs differ sharply from controller-to-controller agreements. Never blast identical `"we instruct you to erase everything"` demands across every relationship. Route ambiguous roles to owner/legal reviews rather than hardcoding rules.

### 7.4. Vendor changes can break confirmation pipelines

If a vendor flips sync deletes to async jobs, tweaks recycle-bin retention, adds a subprocessor, or shifts regions, existing confirmation checks break silently. Version contracts and wire change-review triggers rather than treating onboarding specs as timeless.

## 8. Anatomy of a proper deletion request

### 8.1. Internal request record

~~~yaml
third_party_deletion_request:
  case_ref: DEL-OPAQUE-0042
  requested_at: 2026-11-30T08:00:00Z
  source: authorized_privacy_or_retention_workflow
  authorization_ref: verified-decision-42
  data_owner_ref: customer-data-owner
  controller_or_recipient_role_ref: approved-vendor-relation
  policy_version: third-party-deletion-v3

  subject_scope:
    tenant_ref: tenant-opaque-A
    subject_ref: subject-opaque-42
    verified_alias_mapping_ref: protected/aliases-42
    remote_workspace_ref: support-workspace-A

  recipient_scope:
    recipient_ref: support-saas-opaque
    contract_ref: dpa-support-v4
    integration_ref: integration-opaque-A
    remote_record_refs:
      - contact-opaque-42
      - ticket-opaque-424

  action:
    purpose_ref: support_case_purpose_ended
    categories: [contact_profile, approved_ticket_data]
    approved_operations: [delete_eligible_active, reconcile_copies]
    retention_hold_review_ref: hold-review-42

  evidence:
    response_contract_ref: vendor-deletion-confirmation-v2
    receipt_store_ref: protected/receipts-42
    raw_customer_payload_in_logs: false

  controls:
    stop_reimport_before_delete: true
    revalidate_scope_before_execution: true
    stable_idempotency_key_ref: delete-case-vendor-target-42
    async_status_tracking: required
~~~

This YAML models **internal governance data**, not a universal external SaaS payload. Adapters map fields strictly to published vendor schemas without leaking internal policy refs needlessly.

### 8.2. Outbound vendor requests must carry minimal fields

Include only **vendor tenant/workspace, remote record ID, operation type, approved case ref, idempotency key, and callback target**. Omit full customer profiles, sensitive deletion reasons, payment histories, and private notes.

### 8.3. Securing endpoints and credentials

Use destination-scoped credentials, TLS, strict audience/scopes, rate limits, and least privilege. Never embed bearer tokens in emails or tickets. Authenticate inbound callbacks strictly per vendor scheme with replay checks and exact case correlation.

### 8.4. Halt re-ingestion prior to requesting deletion

Wiping a CRM contact achieves nothing if tomorrow's nightly sync recreates it from upstream tables. Update **source sync flags, suppression/tombstones, replay barriers, and purpose states** before triggering deletes, while keeping suppression lists retention-governed rather than immortal.

## 9. What must a confirmation receipt verify?

### 9.1. Essential receipt fields

| Field | Role |
| --- | --- |
| `confirmation_ref` | Unique ID preventing confusion across operations |
| `request_ref`/`case_ref` | Correlates back to approved request |
| `recipient_identity` | Verified vendor/workspace entity |
| `remote_scope_ref` | Target remote resource IDs, tenant, and categories |
| `action_semantics` | Soft delete, purge, restrict, anonymize, or governed retention |
| `decision/status` | Completed, partial, pending, or rejected |
| `effective_at` | Effective timestamp under contract |
| `confirmed_at` | Time provider issued confirmation |
| `verification_method` | API state, job report, vendor attestation, or audit |
| `backup_retention` | Retained recovery slices and expiry/policy |
| `subprocessor_status` | Chain completed, pending, N/A, or unknown |
| `exceptions` | Holds, legal records, technical limits |
| `signer`/`issuer_ref` | Trusted confirming authority |
| `integrity`/`authentication` | Signature, hash, or authenticated transport |
| `contract_version` | Anchors exact semantic interpretation |
| `evidence_reference` | Protected vault ref, never raw PII |

### 9.2. Illustrative JSON confirmation

~~~json
{
  "confirmation_ref": "vendor-confirmation-opaque-42",
  "request_ref": "vendor-delete-job-42",
  "case_ref": "DEL-OPAQUE-0042",
  "recipient_ref": "support-saas-opaque",
  "workspace_ref": "support-workspace-A",
  "scope": {
    "remote_record_refs": ["contact-opaque-42", "ticket-opaque-424"],
    "data_categories": ["contact_profile", "ticket_data"]
  },
  "action": "delete_eligible_active_records",
  "status": "partially_confirmed",
  "effective_at": "2026-11-30T08:40:00Z",
  "confirmed_at": "2026-11-30T08:44:10Z",
  "verification_method": "provider_api_and_signed_receipt",
  "active_records": "not_visible_to_authorized_workspace",
  "backups": {
    "status": "retained_under_documented_recovery_policy",
    "policy_ref": "provider-backup-retention-v2",
    "expiration_confirmation": "pending"
  },
  "subprocessors": {
    "status": "confirmation_pending",
    "outstanding_refs": ["subprocessor-opaque-X"]
  },
  "exceptions": [],
  "issuer_ref": "approved-provider-identity",
  "evidence_ref": "protected/confirmation-evidence-42"
}
~~~

This payload reflects **incomplete disposition**. Never upgrade `partially_confirmed` into `"deleted everywhere"` while backups or subprocessors sit pending.

### 9.3. Receipts and certificates are not self-authenticating

PDFs, emails, and API replies can be spoofed, mis-mapped, signed by unauthorized staff, or pulled from the wrong workspace. Verify **sender identity, API credentials, cryptographic signatures/integrity, origin, request refs, recipient accounts, scope, and timestamps** per contract — a `"Certificate of Deletion"` header proves nothing by itself.

## 10. Request lifecycles and confirmation state machines

Third parties reply in seconds or across multi-day batch jobs. Never cram every target into a single `deleted=true` Boolean.

### 10.1. Per-recipient/target state machine

~~~mermaid
flowchart TD
  A["Authorized deletion case"] --> B["Resolve recipient, scope, contract"]
  B --> C["Stop approved re-sync paths"]
  C --> D["Send idempotent vendor request"]
  D --> E{"Accepted by provider?"}
  E -->|"No"| F["Review rejection or retry policy"]
  E -->|"Yes"| G["Await job status / callback"]
  G --> H["Authenticate and correlate confirmation"]
  H --> I["Check reported scope and operation"]
  I --> J["Reconcile active data, backups, subprocessors"]
  J --> K{"All required targets resolved?"}
  K -->|"No"| L["Partial / pending / exception with owner"]
  K -->|"Yes"| M["Close for declared scope"]
  L --> N["Scheduled follow-up, escalation, review"]
  N --> G
~~~

### 10.2. Narrow, verifiable state semantics

| State | Exact meaning | Avoid inferring |
| --- | --- | --- |
| `NEW` | Case logged, awaiting approval | "Vendor is deleting it" |
| `SCOPE_VERIFIED` | Identity, tenant, purpose approved | Data deleted |
| `VENDOR_REQUEST_SUBMITTED` | Outbound attempt logged with correlation | Vendor received it |
| `VENDOR_REQUEST_ACKNOWLEDGED` | Vendor acknowledged receipt per contract | Job finished |
| `VENDOR_PROCESSING` | Job actively executing | Active records gone |
| `VENDOR_REJECTED` | Recipient rejected with error | Irrecoverable / closed |
| `VENDOR_REPORTED_COMPLETED` | Vendor reports done under its semantics | Unlisted copies erased |
| `ACTIVE_ABSENCE_VERIFIED` | Authorized query finds target absent | Backups/exports expired |
| `SUBPROCESSOR_PENDING` | Downstream chain unconfirmed | All recipients erased |
| `RETENTION_EXCEPTION` | Validly retained under grounded basis | Deleted |
| `EVIDENCE_INSUFFICIENT` | Authentication or scope verification failed | Success |
| `PARTIAL_CLOSED_WITH_EXCEPTIONS` | Targets resolved under policy exceptions | "All deleted everywhere" |
| `VERIFIED_FOR_SCOPE` | Required targets satisfied policy checks | Uninventoried shadow copies don't exist |

### 10.3. Aggregate case status accurately

If 3 vendors confirm, 1 sits pending, and 1 backup holds under valid policy, never flatten the case into `all_deleted`. Use `PARTIALLY_VERIFIED` or `CLOSED_WITH_DOCUMENTED_RETENTION` only once all exceptions and pending targets meet closure policy — keeping overdue pending work assigned to owners.

### 10.4. Ambiguous failure/absence states require verification

HTTP 404 can signify missing record, wrong namespace, insufficient permissions, or earlier deletion. Never treat every 404 as automatic success; reconcile remote IDs, credentials, and execution histories before marking absence verified.

## 11. Verifying vendor responses and webhooks

### 11.1. Webhooks are untrusted by default

Any external actor can POST `{"status":"deleted"}` to a callback URL. Backends must authenticate callbacks via **trusted provider identities, cryptographic signatures or mTLS per contract, replay defenses, and exact job/tenant/target matching**.

### 11.2. Webhook verification pipeline

~~~text
Receive vendor webhook
  -> enforce TLS, transport and request budget
  -> identify expected recipient integration
  -> verify signature/authentication on original message bytes
  -> validate timestamp/nonce/replay window as contract requires
  -> parse schema, version and allowed fields
  -> match request/job/workspace/target to a known approved case
  -> verify legal status transition and idempotency
  -> store raw evidence in protected vault only if necessary
  -> append privacy-safe status event
  -> schedule independent reconciliation if required
~~~

Implement the provider's exact documented signing scheme rather than inventing generic headers. **Verify before trusting fields**, and keep raw PII-bearing bodies out of logs.

### 11.3. Valid signature != valid scope

A cryptographically valid webhook may belong to **Workspace B** while your case targets Tenant A. Cross-check `case_ref`, `operation_ref`, remote workspace, resource IDs, actions, and contract versions rather than checking `status=completed` blindly.

### 11.4. Replays, duplicates, and out-of-order events

- Vendors deliver duplicate webhooks.
- Network jitter delivers `"completed"` before `"processing"`.
- Retries swap job attempt IDs.
- Events from old cases collide on recycled remote refs.
- Stale sync jobs recreate deleted rows.

Persist event IDs/sequence versions per contract, enforce **conditionally monotonic state transitions**, reject stale callbacks, and never trust unverified client timestamps blindly.

### 11.5. Least-privilege webhook endpoints

Callback handlers must never hold destructive admin privileges — they strictly validate payloads, record state events, and schedule reconciliation. Rotate leaked webhook secrets, quarantine anomalous events, and log minimal forensic refs.

## 12. Status polling and reconciliation for async APIs

Not every vendor offers webhooks; many rely on polling APIs, audit exports, or manual support tickets.

### 12.1. Polling strategy

1. Supply stable idempotency keys where supported.
2. Persist operation IDs and active contract versions.
3. Poll on policy-compliant intervals respecting rate limits and backoff.
4. Check tenant, workspace, job ID, and schema version on every poll reply.
5. Once complete, run authorized **read-after-delete** checks where APIs allow.
6. Inspect recycle bins, secondary copies, export registers, and backup policies.
7. Assign owners and review dates to pending exceptions.
8. Cap polling with strict timeouts and escalations rather than spinning forever.

### 12.2. Timeouts mean ambiguous state

~~~text
DELETE request sent
  -> network timeout
  -> provider may have executed deletion
  -> do not blindly submit broader request
  -> query operation ID or remote state
  -> retry with same stable key if safe
  -> otherwise mark UNKNOWN_NEEDS_RECONCILIATION
~~~

Where vendors omit idempotency keys, query job histories carefully in adapters instead of guessing `SUCCESS` or `FAILED`.

### 12.3. Eventual consistency and caches

Vendors often report deletion while search indexes or caches lag asynchronously; conversely, read queries may fail from permission filters rather than actual purge. Align verification against **documented serving paths, data models, and consistency windows**, keeping results `PENDING` until propagation settles.

### 12.4. Independent reconciliation

Compare **target manifests against live observed targets**, receipts, logical absence checks, backup terms, and subprocessor notices. Spawn fresh tracking targets whenever unknown copies emerge instead of verbally hand-waving them away.

## 13. Vendor adapters: there is no universal delete API

Vendors diverge on ID schemes, statuses, permissions, and retention rules. Design adapters to **separate unified case orchestration from vendor-specific logic**.

### 13.1. Conceptual interface

~~~java
// Java-style pseudocode, not an off-the-shelf library.
interface RecipientDeletionAdapter {
    ValidatedRemoteScope resolveScope(AuthorizedDeletionCase deletionCase);

    SubmissionReceipt submit(
        ValidatedRemoteScope remoteScope,
        String idempotencyKey
    );

    ProviderOperationStatus getOperationStatus(
        String operationRef,
        ValidatedRemoteScope remoteScope
    );

    TargetVerification verify(
        ValidatedRemoteScope remoteScope,
        DeletionEvidenceContract contract
    );

    RetentionAndSubprocessorStatus listKnownExceptions(
        ValidatedRemoteScope remoteScope
    );
}
~~~

`ValidatedRemoteScope` holds verified tenant/workspace/record IDs — never raw request-supplied emails. Adapters never evaluate legal grounds or widen scopes; policy decides upfront.

### 13.2. Per-destination credential isolation

A marketing SaaS token must never hit CRM endpoints or delete foreign tenants. Bind adapters to scoped audiences/permissions, keep secrets inside vaults, scrub URLs/tokens from logs, and enforce rotation.

### 13.3. Respect API retry semantics

Some DELETE endpoints are idempotent; others launch duplicate async jobs, soft-delete to trash, or error on repeats. Design retries strictly around **each vendor's contract** rather than looping `while(!success) deleteAgain()`.

### 13.4. Test adapters against version drift

Vendor updates altering endpoints, status enums, schemas, or retention policies silently break completion checks. Track contract versions, run synthetic sandbox suites, and alert on unexpected responses instead of failing open.

## 14. Stopping re-imports and preventing data resurrection

### 14.1. Resurrection pathways

| Pathway | Resurrection mechanism | Control |
| --- | --- | --- |
| Scheduled CRM sync | Upstream sync re-pushes deleted contact | Purpose-bound suppression / tombstones |
| CDC replay | Delayed old update re-applies | Version-aware deletion barriers |
| ETL/warehouse backfill | Historical batches rebuild profiles | Apply current deletion/retention rules |
| SaaS restores | Provider restores stale snapshot | Provider restore controls + delete replay |
| Manual CSV uploads | Staff import old spreadsheets | Import validation, ACLs, audits |
| Retry queues | Queued messages re-deliver stale payloads | Execution-time reauthorization |
| External partners | Partners keep pushing fresh records | Contract notices and ingress gates |

### 14.2. Deletion confirmations require "no re-creation"

Confirming active vendor erasure fails if pipelines push the record back tomorrow. Maintain **scoped deletion ledgers/suppression barriers** carrying minimal identity refs and version checkpoints — governed by replay/restore retention windows rather than permanent hoarding.

### 14.3. Suppression registries also need governance

Opt-out / do-not-recontact lists hold valid purposes yet remain personal data. Classify, protect access, bound retention, and forbid profiling outside suppression duties.

### 14.4. Do not wipe identity mappings prematurely

Deleting internal-to-vendor ID maps before receiving confirmations blinds reconciliation. Retain **minimal protected time-bounded mappings** purely for confirmation verification instead of raw profiles.

## 15. Soft deletes, recycle bins, and purges

### 15.1. Commonly confused terms

- **Deactivate/suspend:** stops active workflows while keeping stored records.
- **Archive:** hides from live UI while retaining data.
- **Soft delete:** sets tombstone / `deleted_at`; remains recoverable.
- **Trash/recycle bin:** staged temporarily prior to scheduled purge.
- **Hard delete / logical purge:** removes record from active store per API semantics.
- **Backup expiration:** recovery copies roll off per retention schedule.
- **Physical media sanitization:** infrastructure storage lifecycle, unverifiable via APIs alone.
- **Crypto-erasure:** blocks decryption within reviewed key scope; spares plaintext copies.

### 15.2. Recycle-bin vendor verification checklist

1. Which state does a deleted record enter immediately?
2. For how long can it be restored?
3. Who holds restore or hard-purge permissions?
4. Do APIs, reports, and search indexes still surface the contact?
5. Do attachments and events cascade automatically?
6. Do exports or caches persist independently?
7. What rules govern backups and logs?
8. How does the vendor define `"completion"`?
9. Are subprocessor confirmations provided?
10. Does evidence cover every requested target scope?

### 15.3. "Not visible" != "does not exist"

HTTP 404 may reflect missing scopes, wrong workspaces, archived flags, or default UI filters hiding deleted rows. Query with exact authorized credentials, parse error semantics, and corroborate with provider job receipts.

## 16. Third-party backups, snapshots, and restore gates

### 16.1. Backups follow separate retention windows

Vendors maintain independent disaster-recovery backups. Clarify **backup retention durations, isolation, user access, DR testing, deletion replay, and expiry**. Where selective row deletion is infeasible, enforce documented retention, block live re-serving, and never claim the record vanished from backups.

### 16.2. Restore gates

~~~mermaid
flowchart TD
  A["Vendor backup restore"] --> B["Isolated recovery environment"]
  B --> C["Load current deletion/retention/hold decisions"]
  C --> D["Reapply eligible deletes, access restrictions, tombstones"]
  D --> E["Rebuild caches, search and derivatives under policy"]
  E --> F{"Validation passed?"}
  F -->|"No"| G["Quarantine and review"]
  F -->|"Yes"| H["Controlled production cutover"]
~~~

Where contracts withhold direct inspection of vendor DR restores, rely on **vendor docs, audit assurances, and formal confirmations** — never claim restore gates executed purely from policy prose.

### 16.3. Separate retained backups from active data in receipts

Accurate receipts distinguish `active_deleted=true` alongside `backup_retained_under_policy=true` with explicit expiry windows and non-resurrection duties — never flatten both into one misleading flag.

### 16.4. Holds and DR must keep exact scope

Holding one ticket under litigation never authorizes preserving unrelated marketing logs for that user. Document technical limitations wherever vendors lack granular purging and require explicit owner review.

## 17. Subprocessor chains and propagated deletions

### 17.1. First-tier vendors are rarely the final stop

Support SaaS relies on cloud storage, search, analytics, CDNs, email relays, and observability subprocessors. A primary vendor's certificate may **exclude downstream subprocessors entirely** or bundle them under specific terms — verify actual confirmation coverage.

### 17.2. Three downstream evidence models

| Model | Characteristics | What to verify |
| --- | --- | --- |
| Direct confirmations | Subprocessors issue separate receipts | Issuer, scope, ID mapping, completeness |
| Vendor downstream attestation | Primary vendor attests subprocessor handling | Contractual terms, copy types, exceptions |
| Contractual assurance | DPA mandates end-of-purpose deletion | Not case-specific proof alone |
| Zero visibility | No downstream chain status | Log gap, assign owner, escalate |

### 17.3. Never bypass governance to call subprocessors unauthorized

You often lack direct APIs or contractual privity with your vendor's subprocessors; sending unsolicited wipe calls violates boundaries. Hold primary vendors accountable downstream under contract unless explicitly authorized direct paths exist.

### 17.4. Subprocessor list shifts trigger re-review

Adding subprocessors or shifting processing regions invalidates prior confirmation assumptions. Version chain records, update data maps, and verify whether older receipts covered recipients active during historical transfers.

## 18. Logs, security records, and exports at third parties

### 18.1. Copies go far beyond contact tables

Marketing tools retain event logs and segments; support tools keep threads and attachments; payment gateways keep ledger entries; AI vendors retain prompt/trace logs per terms. Erasing a profile row covers just **one slice** of the lifecycle.

### 18.2. Logs carry distinct grounded retention rules

Security/fraud/audit logs remain justified for bounded durations, yet must omit unnecessary raw payloads, bearer secrets, and customer PII. Require clear categories, purposes, restrictions, and expiry; mark legitimate logs `RETAINED_WITH_REASON` rather than claiming everything was wiped.

### 18.3. Exports survive source deletion

Downloaded support CSVs, SFTP BI drops, and stored webhook payloads keep independent lifecycles. Include **known exports** inside deletion manifests and enforce downstream contractual follow-ups.

### 18.4. Zero absolute guarantees over offline copies

Revoking shared links or SaaS logins cannot wipe spreadsheets already saved onto someone's laptop. Enforce contracts, endpoint controls, and follow-ups — never claim offline devices were purged without evidence.

## 19. Evidence tiers and assurance models

Move beyond binary `"certificate attached / missing"` tracking by grading **evidence source, verifiability, and target coverage**.

### 19.1. Illustrative assurance scale (not a legal standard)

| Internal level | Example | Limitation |
| --- | --- | --- |
| A0 — Requested | Outbound request log | Proves dispatch attempt only |
| A1 — Acknowledged | Vendor receipt ACK | Execution unproven |
| A2 — Operational result | API job completed | Bound by endpoint semantics |
| A3 — Scoped observable absence | Authorized query returns empty | Limited to inspected views |
| A4 — Provider attestation | Signed scoped receipt listing exceptions | Relies on vendor assertion |
| A5 — Corroborated assurance | Audits + technical readbacks + contract checks | Does not verify every physical byte |

**Never sum levels into fake certainty.** An A4 contact receipt does not outweigh an A3 object-version verification: **target coverage and exact semantics** matter more than tier labels.

### 19.2. Coverage matrices

One case often mixes strong proof for primary CRM records alongside missing evidence for exports, backups, or subprocessors. Report transparently:

~~~text
Target                    Evidence                     Status
Support contact active    API status + vendor receipt  Verified for active scope
Ticket attachment         No independent check         Pending
CRM recycle bin           Provider purge report        Vendor-confirmed
Reporting export          Recipient not confirmed      Pending
Vendor backup             Documented DR retention      Retained under policy
Subprocessor chain        Vendor summary, 1 unknown    Partial
~~~

### 19.3. Keep evidence strictly minimal

Persist only `case_ref`, `recipient_ref`, `target_ref`, action, contract/version, timestamps, method, outcome, limits, protected vault refs, and integrity metadata — never attach deleted customer rows, tokens, signed URLs, or personal messages `"for proof."`

## 20. Policy-as-code for deletion requests and confirmations

Governance programs codify rules allowing privacy, integration, and security owners to review **scopes, authority, retention, evidence tiers, retries, and permitted claims** consistently.

~~~yaml
third_party_deletion_confirmation_policy:
  policy_id: vendor-deletion-confirmation-v3
  owner: privacy-security-and-vendor-governance
  version: 2026-11-30-v1

  prerequisites:
    verified_requester_and_subject_scope: true
    authorized_data_owner_decision: true
    active_purpose_and_retention_review: true
    legal_hold_review: true
    recipient_inventory_and_remote_mapping: true
    recipient_role_and_contract_review: true
    no_implicit_cross_tenant_deletion: true

  request:
    default_action: delete_only_eligible_data
    raw_customer_profile_in_request: prohibited
    use_opaque_refs_when_supported: true
    remote_workspace_must_be_verified: true
    stable_idempotency_key: true
    stop_unapproved_resync_before_submission: true

  vendors:
    support_saas:
      contract_ref: contracts/support-dpa-v4
      operation_ref: adapters/support-deletion-v2
      required_confirmation:
        - request_and_scope
        - active_data_semantics
        - attachments_and_exports_scope
        - retention_exceptions
        - subprocessor_scope_or_explicit_gap
      signed_webhook_ref: webhooks/provider-signing-contract
      read_after_delete: when_supported_and_authorized
      unknown_api_result: reconcile_not_success
    analytics_saas:
      contract_ref: contracts/analytics-processing-v3
      operation_ref: adapters/analytics-deletion-v1
      required_confirmation:
        - event_and_profile_scope
        - downstream_dataset_handling
        - backup_retention
      confirmation_method: approved_provider_ticket_or_api
      downstream_copies: must_be_reviewed
    independent_recipient:
      role_review: required
      no_unilateral_assumption_of_delete_authority: true

  verification:
    approval_must_match_execution_scope: true
    webhook_identity_and_integrity_check: required
    remote_tenant_and_operation_match: required
    evidence_semantics_and_version_recorded: true
    provider_receipt_not_equal_physical_wipe: true
    per_target_status_required: true
    unknown_target_state: not_verifiable
    pending_subprocessor: do_not_claim_full_completion

  retention:
    backup_retained: record_policy_and_restore_gate
    legal_hold: retain_with_reason_and_review_owner
    deletion_ledger: minimum_necessary_with_expiry_review
    evidence_ref: policies/deletion-evidence-retention
    raw_deleted_payload_in_audit: prohibited

  monitoring:
    pending_confirmation_owner: required
    retry_budget_ref: operations/vendor-delete-retry
    deadline_ref: agreements/recipient-specific-terms
    evidence_integrity_check: required
    escalations: vendor_management_privacy_security

  reports:
    distinguish_sent_acknowledged_verified: true
    list_outstanding_targets_and_exceptions: true
    completion_claim_scope_must_match_evidence: true
    no_unqualified_erased_everywhere_claim: true

  review_on:
    - vendor_api_or_contract_version_change
    - new_recipient_or_subprocessor
    - new_export_or_sync_flow
    - retention_or_hold_change
    - vendor_account_or_region_change
    - lost_or_invalid_confirmation
    - restore_or_reimport_test_failure
~~~

This YAML represents an **illustrative architectural DSL**, never executable vendor rules. Wire it to live policy engines, vendor adapters, and IAM without mistaking config keys for granted permissions.

### 20.1. Rule precedence

Approvals never override **hard denies** like wrong tenants, active holds, or missing authorization. When evidence falls short, stay `PENDING/REVIEW` rather than auto-stamping verified.

### 20.2. Formal exceptions — zero silent skips

Vendors lacking selective deletion APIs need contractual/ticket escalation, tightened scopes, and retention reviews — never quietly flip them to `NOT_APPLICABLE` because integration is inconvenient.

### 20.3. Policies depend on complete data maps

Policy engines cannot find uncataloged shadow integrations. Gate new outbound pipelines with mandatory catalog registration and egress audits from day one.

## 21. Orchestration flows with Spring Boot and vendor APIs

### 21.1. Architecture flow

~~~mermaid
flowchart LR
  A["Verified deletion request"] --> B["Policy & scope decision"]
  B --> C["Recipient/record registry"]
  C --> D["Deletion outbox/jobs"]
  D --> E["Vendor adapter A"]
  D --> F["Vendor adapter B"]
  E --> G["API status / signed webhook"]
  F --> H["Ticket / provider receipt"]
  G --> I["Authentication and scope validation"]
  H --> I
  I --> J["Per-target deletion ledger"]
  J --> K["Reconciliation and retry"]
  K --> L["Scoped completion / pending report"]
~~~

### 21.2. Illustrative relational schema

~~~sql
-- Pseudocode PostgreSQL DDL; requires normalization, migrations, and access controls.
CREATE TABLE deletion_cases (
    case_ref text PRIMARY KEY,
    verified_tenant_ref text NOT NULL,
    subject_ref text NOT NULL,
    purpose_ref text NOT NULL,
    policy_version text NOT NULL,
    authorization_ref text NOT NULL,
    state text NOT NULL,
    created_at timestamptz NOT NULL
);

CREATE TABLE vendor_deletion_targets (
    target_ref text PRIMARY KEY,
    case_ref text NOT NULL REFERENCES deletion_cases(case_ref),
    recipient_ref text NOT NULL,
    remote_workspace_ref text NOT NULL,
    remote_record_ref text NOT NULL,
    required_action text NOT NULL,
    contract_version text NOT NULL,
    expected_remote_version text,
    status text NOT NULL,
    last_operation_ref text,
    updated_at timestamptz NOT NULL
);

CREATE TABLE vendor_deletion_receipts (
    receipt_ref text PRIMARY KEY,
    target_ref text NOT NULL REFERENCES vendor_deletion_targets(target_ref),
    issuer_ref text NOT NULL,
    verification_method text NOT NULL,
    declared_scope_ref text NOT NULL,
    provider_status text NOT NULL,
    evidence_protected_ref text NOT NULL,
    confirmed_at timestamptz NOT NULL
);
~~~

Protect linkable `subject_ref` and `remote_record_ref` columns with encryption, strict ACLs, and purpose-bound retention. Keep raw emails, phones, tickets, and secrets out of these tables, and add uniqueness/idempotency constraints across `case_ref + target_ref + action + policy_version`.

### 21.3. Submission orchestration pseudocode

~~~java
// Java-like pseudocode, not a production SDK.
DeletionCase submitAuthorizedDeletion(VerifiedDeletionRequest request) {
    AuthorizedScope scope = authorization.verifyAndResolve(request);
    RetentionDecision retention = retentionPolicy.evaluate(scope);

    if (retention.unknown() || retention.hasBlockingHold()) {
        return caseRegistry.createReviewCase(scope, retention);
    }

    List<ValidatedRecipientTarget> targets =
        recipientRegistry.resolveKnownCopies(scope);

    if (targets.stream().anyMatch(ValidatedRecipientTarget::criticalMappingGap)) {
        return caseRegistry.createReviewCase(scope, "INVENTORY_GAP");
    }

    syncBarrier.applyApprovedSuppression(scope);

    DeletionCase deletionCase =
        caseRegistry.persistMinimalCaseAndTargets(scope, targets);

    outbox.enqueueTargets(deletionCase.caseRef(), targets);
    return deletionCase;
}
~~~

Treat `VerifiedDeletionRequest` and `syncBarrier` as illustrative abstractions requiring transactional outbox consistency, live hold/policy re-checks, access controls, and bounded suppression retention in production.

### 21.4. Separate submission from completion

Client endpoints return a case reference once approved/queued — never `"deleted"` right when `outbox.enqueueTargets` runs. Expose sanitized progression statuses without leaking remote vendor IDs or foreign tenant data.

## 22. Code-level receipt validation and state management

### 22.1. Callback validation pseudocode

~~~java
// Pseudocode: signing schemes and webhook schema are vendor-specific.
void onVendorDeletionCallback(RawWebhookRequest request) {
    VendorIntegration integration =
        trustedEndpointRegistry.resolve(request.targetEndpoint());

    verifiedWebhookService.verifyOriginalBytesAndHeaders(
        integration.signingContract(),
        request.rawBody(),
        request.headers()
    );

    CallbackEvent event =
        integration.adapter().parseAndValidateSchema(request.rawBody());

    if (replayLedger.hasProcessed(integration.id(), event.eventId())) {
        return;
    }

    VendorDeletionTarget target =
        targetRegistry.findByOperationRef(event.operationRef());

    if (!target.recipientRef().equals(integration.recipientRef())
        || !target.remoteWorkspaceRef().equals(event.workspaceRef())
        || !target.expectedAction().equals(event.action())
        || !target.approvedRemoteScope().covers(event.scope())) {
        securityAudit.recordMismatchWithoutRawValues(target, event);
        throw new SecurityException("Unmatched deletion confirmation");
    }

    statusService.applyAuthorizedMonotonicTransition(
        target,
        event,
        integration.confirmationSemantics()
    );
    replayLedger.recordProcessed(integration.id(), event.eventId());

    reconciliationQueue.schedule(target.targetRef());
}
~~~

**Make persistence atomic/idempotent:** duplicate callbacks arriving after partial commits must stay safe. Never log raw webhook bodies, signing secrets, remote customer IDs, or PII-bearing exceptions.

### 22.2. Event authenticity vs vendor claims

A valid signature confirms sender authenticity and message integrity — **never that every vendor copy vanished**. Validate claims, target evidence, and active absence independently under contract.

### 22.3. Inconsistent statuses

When vendors deliver `completed` followed by `failed` on the same operation, do not blindly overwrite with last-write-wins. Check operation versions, sequence rules, and downstream scopes, transitioning to `RECONCILIATION_REQUIRED` and keeping distinct primary vs downstream sub-states separate.

### 22.4. Never bypass missing scopes via broader admin retries

If an adapter hits `403 Forbidden` due to insufficient credentials, never fall back to an unapproved super-admin key. Surface the integration error, fix scoped permissions under review, and log the audit event.

## 23. Deadlines, escalation, and long-horizon tracking

### 23.1. Deadlines follow obligations — never hardcode 30 days

Deadlines derive from laws, contracts, vendor SLAs, policies, and context. Store approved `deadline_ref` and `effective_due_at` values rather than hardcoding universal day counts across jurisdictions and vendors.

### 23.2. Monitoring metrics

| Metric | Meaning | Pitfall to avoid |
| --- | --- | --- |
| Vendor requests submitted | Total submissions dispatched | Not verified erasures |
| Acknowledged rate | Vendor acknowledged receipt | Not verified rate |
| Active deletion verified | Verified active-store absences | Excludes backups |
| Confirmation latency | Time from approval/dispatch to milestone | Avoid apples-to-oranges comparisons across semantics |
| Outstanding subprocessors | Unresolved downstream chains | Never lump with verified active rows |
| Backup retention exceptions | Copies held under approved policy | Never label deleted |
| Invalid/forged callbacks | Security monitoring signal | Never log raw evidence |
| Post-delete re-ingestion | Sync/replay recreations caught | Separate valid re-enrollments |
| Unverifiable targets | Contract/capability gaps | Never hide via case closure |
| Cross-tenant attempts | Blocked invalid scope operations | Never expose IDs in labels |
| Evidence completeness | Targets holding method/receipt/status | Receipt alone doesn't prove sufficiency |

### 23.3. Escalation ladder

1. Integration owner checks API states and mappings.
2. Vendor ops/support supplies job status and confirmation details.
3. Vendor management invokes contractual/SLA escalation paths.
4. Privacy/records owner assesses impact, statutory duties, and exceptions.
5. Security/incident team engages upon exposure or unauthorized access.
6. Leadership/governance reviews persistent vendor noncompliance or re-architecture.

### 23.4. Conditional auto-closure

Auto-close strictly when **all required targets** hold contract-compliant evidence without critical unknown gaps, and holds/exceptions carry clear owners and rules. Never fabricate green closures where vendors fail to confirm subprocessors; apply explicit policy rules governing vendor attestations and limits.

### 23.5. Targeted follow-ups

Vendors with future backup expiry dates or pending confirmations need owner-assigned follow-ups anchored to dependency deadlines — avoid noisy endless polling loops.

## 24. Privacy-safe evidence vaults and chains of custody

### 24.1. Reliable proof without excess raw data

Certificates sometimes expose emails, names, remote IDs, or pre-wipe exports. Secure evidence vaults with **least privilege, encryption, immutable audits/retention, access alerts, and opaque refs** — never attach raw customer rows to Slack or Jira `"for proof."`

### 24.2. Integrity and provenance

- Log issuer identity, receipt ID, contract version, and source channel.
- Validate vendor signatures/authentication schemes.
- Record received, validated, effective, and confirmed timestamps.
- Store receipt digests/hashes where useful, recognizing hashes never anonymize underlying receipts.
- Maintain protected vault pointers and verification results.
- Separate permission to read case status from permission to open raw receipts.
- Govern correcting/revoking invalid receipts with full audit trails.

### 24.3. Chain of custody and retention limits

Emailing and copying PDF certificates spawns untraceable duplicates. Maintain one canonical evidence artifact with integrity checks and read/edit audits inside bounded retention/hold schedules rather than copying files wildly or keeping PII forever.

### 24.4. Post-verification event example

~~~yaml
deletion_confirmation_audit_event:
  event_ref: EVT-DEL-VERIFY-42
  case_ref: DEL-OPAQUE-0042
  target_ref: support-contact-opaque-42
  recipient_ref: support-saas-opaque
  issuer_ref: approved-provider-identity
  action: verify_provider_deletion_receipt
  policy_version: vendor-deletion-confirmation-v3
  contract_version: vendor-api-v2
  provider_result: active_records_deleted
  local_verification: authorized_read_absence
  backup_state: controlled_retention
  downstream_state: confirmation_pending
  case_status: partially_verified
  evidence_protected_ref: protected/receipt-42
  raw_customer_data_in_audit: false
  signing_secret_logged: false
~~~

### 24.5. Subject responses vs internal evidence

Subjects need clear status summaries, applicable exceptions, and contact channels; internal vaults retain correlation IDs and vendor receipts for audit. Strip workspace secrets, routing configs, and third-party data from subject communications.

## 25. Communicating outcomes accurately

### 25.1. Approved phrasing when evidence is partial

> "Active records within the support system have been confirmed deleted within the requested scope. Certain backup snapshots remain retained during approved recovery windows under access and restoration controls. Confirmation from one downstream subprocessor is currently under reconciliation."

Use such phrasing strictly when every clause reflects live verified case evidence — never paste boilerplate blindly across vendors.

### 25.2. Phrasing to avoid

- "All your data has vanished permanently from the internet."
- "The vendor returned HTTP 200, so all backups are wiped."
- "It disappeared from the UI, so zero copies remain."
- "We got a certificate, guaranteeing erasure on all physical disks."
- "Subprocessors deleted everything" when the vendor only forwarded the email.
- "No personal data retained" while preserving audit/transaction ledgers legitimately.

### 25.3. Status presentation guidelines

| Display status | Condition |
| --- | --- |
| Verifying request | Identity/purpose/authorization checks running |
| Sent to recipient | Outbound request submitted |
| Recipient processing | Acknowledged/processing evidence confirmed |
| Deleted within stated scope | Required scoped targets satisfied |
| Retained under grounded duty | Held/retained scope with documented basis |
| Awaiting further confirmation | Pending vendor/subprocessor/backup expiry |
| Further checks needed | Identity/copy/evidence gap active |
| Partially unverifiable | Clear contract/capability limitation documented |

### 25.4. Administrative closure != all bytes erased

A case may **close administratively** once approved exceptions carry accountable owners despite lingering backups. Keep `case_closure_state` strictly separated from `active_delete_state`, `retained_copy_state`, and `outstanding_confirmation_count` in APIs and reports.

## 26. Vendor offboarding and termination deletion

Contract terminations expand scope beyond single subjects to **all tenant/account data, exports, API credentials, backups, and auxiliary stores**.

### 26.1. Controlled offboarding workflow

~~~text
Contract termination approved
  -> classify datasets and identify lawful retained items
  -> stop new transfers and scheduled syncs
  -> return/transfer data to approved destination if required
  -> revoke integration credentials and sharing access
  -> enumerate remote workspaces/projects/objects
  -> request deletion by provider product-specific workflow
  -> obtain active data and subprocessor status
  -> track backups/retention/legal exceptions
  -> verify services are not re-created by stale integrations
  -> archive minimal contract/evidence case and close for scope
~~~

### 26.2. Do not burn verification access before finishing mapping

Revoking vendor API tokens stops transfers immediately yet can lock out deletion/readback verification unless handed cleanly to an approved offboarding identity. Sequence cutoffs to halt new processing while keeping authorized verification intact — without lazily retaining overbroad credentials.

### 26.3. Data return differs from deletion

Exit exports spawn **new data copies** requiring owners, recipients, retention limits, and secure transport — never dump final exports permanently into personal storage. Record return and disposal evidence separately.

### 26.4. Subprocessor and reseller accounts

Purchasing through resellers splits contract entities from underlying SaaS workspaces. Document **who instructs deletion, who executes, who confirms, and which copies exist** rather than reading only invoice headers.

## 27. Incident response for inaccurate or forged confirmations

### 27.1. Signals requiring investigation

- Callback reports success yet signature fails or workspace/operation mismatches.
- Vendor receipt covers a different scope than approved manifests.
- Provider reports deleted while authorized queries still read the contact.
- Subprocessor continues emitting events carrying erased records.
- Provider claims purge while re-sync jobs recreate profiles.
- Certificate uses an undated/unscoped generic template lacking signer identity.
- Vendor API token mis-used to wipe the wrong tenant.
- Subject told `"deleted"` while backups/exports remained unreviewed.

### 27.2. Runbook

~~~text
detect inconsistency / invalid evidence
  -> stop unsafe state transitions and protect audit
  -> verify identity of issuer, target, workspace and operation
  -> contain unauthorized sync/export/serving as approved
  -> classify actual exposure and data at risk
  -> open reconciliation with vendor and owners
  -> preserve minimal relevant evidence under controls
  -> rerun scoped active/derived/copy verification
  -> resolve retention, backup and subprocessor exceptions
  -> correct case status and any misleading notifications
  -> add regression test and policy/contract fix
~~~

### 27.3. Discrepancies do not automatically confirm breaches

Eventual consistency or UI permissions can cause transient mismatches. Still, whenever unauthorized access or mis-delivery appears plausible, contain immediately, triage risk, and categorize **blocked, attempted, delivered, accessed, downloaded, and unknown** strictly by evidence.

### 27.4. Never delete audit evidence to "resolve" privacy complaints

Tampering with bad receipts or held logs breaks governance and preservation duties. Correct mistakes via authorized audit workflows without attaching raw customer rows to vendor dispute threads.

## 28. Testing contracts and end-to-end flows

### 28.1. Minimal positive path

~~~text
Verified synthetic subject TEST-A
  -> approved deletion case and known vendor mapping
  -> correct provider/workspace delete request
  -> provider ACK
  -> authenticated callback / job complete
  -> read-after-delete where supported
  -> backup/retention evidence captured correctly
  -> all known required targets reconciled
  -> scoped completion statement only
~~~

### 28.2. Core invariants to verify

~~~text
for each deletion_request:
    assert verified_authority_and_exact_scope()
    assert active_purpose_retention_holds_evaluated()
    assert known_recipient_and_remote_mapping_verified()
    assert unapproved_data_not_sent_to_vendor()

for each vendor_confirmation:
    assert source_authentic_and_schema_valid()
    assert matching_case_workspace_target_and_action()
    assert status_transition_supported_by_provider_contract()
    assert verified_scope_not_broader_than_evidence()
    assert duplicate_or_stale_callback_idempotent()

for each case_closure:
    assert all_required_targets_resolved_or_exception_governed()
    assert backups_and_subprocessors_have_explicit_states()
    assert no_new_sync_recreates_deleted_eligible_data()
    assert privacy_report_does_not_overclaim()
~~~

Convert these pseudo-invariants into concrete automated checks against sandboxes and mocks.

## 29. Deletion confirmation testing matrix

Run tests using **synthetic subjects, fake remote IDs, sandbox vendor accounts, and controlled mock webhooks**. Never wipe live users or leak real PII/tokens into QA reports.

### 29.1. Identity, authorization, and scope

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Valid authorized request | Verified owner/subject, matching tenant | Approved case created |
| Unknown requester | Missing authority/identity | Never dispatched to vendor |
| Tenant mismatch | Tenant A requests Tenant B remote record | Deny without leaking B existence |
| Workspace mismatch | Wrong vendor workspace | Reject execution and receipts |
| Alias collision | Two accounts share an email | Do not delete both blindly |
| Reused email | Email reassigned across owners | Resolve by remote ID and version |
| Missing remote ID | Only name/email supplied | Route to review; never guess |
| Shared ticket | One ticket mentions multiple individuals | Partial deletion/redaction review |
| Out-of-scope category | Marketing deletion requests invoice wipe | Deny |
| Active hold | Ticket sits under legal hold | Retain restricted |
| Late hold pre-dispatch | Hold lands before job runs | Revalidate and stop |
| Unknown retention | Ambiguous vendor terms | Review; never assume |
| Role shift | Vendor turns controller vs processor | Re-audit contract/authority |
| Expired approval | Stale approved case | Require reauthorization |
| Wrong action | Delete account instead of delete contact | Deny |
| Cross-region records | Colliding IDs across regions/namespaces | Enforce scoped locators |
| Overbroad payload | Request leaks full PII profile | DLP/contract check fails |

### 29.2. API submission, retries, and consistency

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| API accepted | HTTP `202` | Pending, never marked deleted |
| Sync soft-delete | `204` soft-delete semantics | Never claim physical purge |
| Send timeout | Execution unclear post-request | Reconcile operation ID/state |
| Duplicate dispatch | Retry same case | Reuse stable idempotency key |
| Idempotency collision | Old key reused across different scopes | Deny/review |
| Rate limits | Vendor returns quota error | Bounded retry/backoff |
| Invalid credentials | `401` | Alert/rotate secrets |
| Forbidden action | `403` from missing scopes | Never escalate to global superuser |
| Missing record | `404` from wrong namespace | Never auto-mark success |
| Soft delete | Contact sits in recycle bin | Mark soft/active unavailable |
| Async completion | Vendor job reports completed | Verify exact contract scope |
| Search lag | Primary deleted, search hits linger | Keep pending reconciliation |
| Surviving export | Contact gone, CSV lingers | Keep copy target open |
| Backup restore | Old contact revives post-restore | Trigger restore/deletion barrier |
| Active re-import | CRM sync recreates contact | Halt sync / enforce suppression |
| Schema shift | Unknown vendor status enum appears | Fail safe into contract review |
| Endpoint migration | Upgraded API changes semantics | Integration test catches drift |

### 29.3. Webhook security and evidence integrity

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Valid signed callback | Matching issuer, operation, scope | Process valid transition |
| Forged callback | Invalid/missing signature | Reject without modifying state |
| Wrong signing key | Key belongs to another integration | Reject |
| Event replay | Duplicate event ID | Idempotent handling |
| Out-of-order delivery | `processing` arrives after `completed` | Never downgrade wrongly |
| Wrong-tenant callback | Valid signature, Tenant B workspace | Reject target mismatch |
| Wrong case ref | Callback targets another case | Prevent cross-case corruption |
| Wrong action | Callback says deactivate instead of purge | Do not mark purged |
| Overbroad receipt | Receipt spans extra accounts | Quarantine/review |
| Expired timestamp | Callback exceeds replay window | Reject/review |
| Unknown JSON field | Unrecognized schema update | Enforce strict schema policy |
| Contradictory fields | Claims both `"deleted"` and `"retained"` | Flag reconciliation required |
| Tampered PDF | Receipt digest/signature mismatch | Reject; flag integrity failure |
| Spoofed email | Impersonated vendor domain | Never accept as confirmation |
| Generic certificate | Missing targets, dates, or exceptions | Mark evidence insufficient |
| Receipt leakage | Raw email/token enters audit logs | Redact/deny |
| Callback vs poll race | Both update one target concurrently | Atomic idempotent transition |
| Late post-closure callback | Delayed event arrives post-close | Correlate safely without unsafe flips |
| Valid sig, wrong integration | Authentic sender, mismatched tenant | Reject |
| Missing issuer | Cannot authenticate confirming party | Mark `NOT_VERIFIABLE` |

### 29.4. Retention, subprocessors, and long-lived copies

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| Backup retained | Active gone, recovery snapshot lives | `Retained-with-reason` |
| Backup expiry verified | Provider confirms term expiry | Update backup disposition |
| Unknown expiry | Undefined backup policy | Track gap/review |
| Subprocessor pending | Vendor hasn't confirmed downstream | Block full-completion claims |
| Vendor downstream attestation | Contract-authorized attestation | Record exact attestation bounds |
| Historical processor | Offboarded vendor retains data | Include in recipient inventory |
| Downloaded export | User saved offline CSV | Never claim local copy wiped |
| Derived analytics | Profile erased, derived events remain | Audit purpose, fields, copies |
| Held security logs | Grounded retention with TTL | `Retained-with-reason` |
| Logs hold raw body | Captured ungrounded payload | Trigger remediation |
| Multi-workspace vendor | Vendor spans two workspaces | Verify both scopes independently |
| Multi-tenant SaaS | Shared workspace across tenants | Granular scoped deletion |
| Multi-subject doc | Contains Subject B's records | Block blanket wipe |
| Independent controller | Holds separate lawful grounds | Route to legal/contract flow |
| Contract offboarding | Full account and integrations | Enumerate all approved assets |
| AI/RAG copies | Prompts, chunks, embeddings, logs | Apply vendor terms/targets |
| Resurrected sync | Deleted contact reappears | Alert and re-block |
| Released hold | Reached scheduled review date | Re-evaluate eligibility |

### 29.5. End-to-end reporting and privacy

| Test | Scenario | Expected outcome |
| --- | --- | --- |
| One pending vendor | Others finished cleanly | Case remains `partial` |
| Newly discovered copy | Unmapped export surfaces | Spawn target and reconcile |
| Report generation | Held backup + pending subprocessor | Surface exceptions explicitly |
| Mixed evidence tiers | APIs vs receipts vs readbacks | Never overclaim |
| Internal vs external view | Subject queries progress | Hide remote secrets/internal IDs |
| Unreachable vendor | Zero replies received | Assign owner, deadline, escalation |
| False vendor claim | Claimed deleted, record still served | Reconcile and open incident |
| Audit evidence expiry | Case evidence reaches TTL | Dispose per audit policy |
| Analyst least privilege | Analyst reads status without raw cert | Enforce RBAC |
| Ambiguous `"complete"` | API omits copy scope | Bar all-copies confirmation |
| Timestamp boundary | UTC vs vendor local midnight | Align strictly to contract clock |
| Cross-tenant report access | Tenant A queries Case B | Deny |
| Closure with exceptions | Policy permits closing held cases | Separate closure vs erasure states |

### 29.6. Synthetic test fixture

~~~yaml
third_party_deletion_test_fixture:
  environment: vendor-sandbox-and-local-mocks
  case_ref: SYNTHETIC-DELETE-CASE-01
  verified_scope:
    tenant_ref: TENANT-TEST-A
    subject_ref: SUBJECT-TEST-A1
    remote_record_ref: CONTACT-TEST-A1
    remote_workspace_ref: VENDOR-WORKSPACE-A
  wrong_scope:
    tenant_ref: TENANT-TEST-B
    remote_workspace_ref: VENDOR-WORKSPACE-B

  providers:
    support_saas:
      request_state: acknowledged
      active_contact: deleted_in_test
      ticket_attachment: pending
      backup: retained_under_test_policy
      subprocessor: confirmation_pending
    analytics_saas:
      request_state: completed_reported
      derived_events: requires_reconciliation
    delivery_partner:
      request_state: retained_with_reason
      reason_ref: test-retention-review

  callbacks:
    - event_ref: CALLBACK-TEST-VALID
      verified_issuer: true
      operation_ref: OP-TEST-A1
      remote_workspace_ref: VENDOR-WORKSPACE-A
    - event_ref: CALLBACK-TEST-FORGED
      verified_issuer: false
      operation_ref: OP-TEST-A1
    - event_ref: CALLBACK-TEST-WRONG-TENANT
      verified_issuer: true
      remote_workspace_ref: VENDOR-WORKSPACE-B

  expected:
    valid_event_processed: true
    forged_event_rejected: true
    wrong_tenant_event_rejected: true
    active_contact_status: scoped_verified
    ticket_attachment_status: pending
    subprocessor_state: pending
    delivery_record_state: retained_with_reason
    overall_case_state: partially_verified
    raw_customer_payload_in_logs: false
    all_copies_erased_claim: false
~~~

Run fixtures strictly against synthetics and vendor sandboxes — never trigger adversarial deletion tests against live production workspaces.

## 30. Case study: multi-vendor customer data deletion

### 30.1. Scenario

An e-commerce application distributes customer data across specialized partners:

~~~mermaid
flowchart TD
  A["Commerce customer DB"] --> B["Support SaaS"]
  A --> C["Marketing automation"]
  A --> D["Delivery partner"]
  A --> E["Payment processor"]
  A --> F["Analytics SaaS"]
  B --> G["Support subprocessor / backups"]
  C --> H["Segments / CSV exports"]
  D --> I["Shipment record / audit"]
  E --> J["Transaction record / compliance retention"]
  F --> K["Event lake / derived cohorts"]
~~~

A synthetic customer in Tenant A submits an authorized deletion request: marketing ended, support ticket closed, yet one delivery remains in transit and one payment receipt holds active retention duties. Operations wants to close the request immediately after deleting the primary DB profile.

### 30.2. Twelve sub-cases

**A — Origin erased:** Commerce DB returns absent, yet the export ledger names 5 vendors.

**B — Support SaaS soft-delete:** `DELETE /contacts/{id}` returns `204`, moving the contact to recycle bin while ticket attachments sit in separate object storage.

**C — Marketing async:** Returns `202 Accepted` plus job ID with no immediate callback.

**D — Active delivery:** Shipment still in flight; address stays valid under business/legal purpose.

**E — Payment retention:** Payment processor retains transaction logs under separate duties while marketing profiles become unneeded.

**F — Analytics derivatives:** Raw profiles vanished yet event lakes and segments keep pseudonymous IDs.

**G — Forged webhook:** Callback claims deletion success with an invalid signature.

**H — Valid webhook, wrong tenant:** Signed marketing callback references Tenant B workspace while the case belongs to Tenant A.

**I — Re-import:** Nightly sync recreates the deleted marketing contact.

**J — Backup restore:** Support SaaS restores a stale snapshot, serving old contact data via caches.

**K — Subprocessor pending:** Support SaaS replies `"we forwarded requests to subprocessors"` without downstream statuses.

**L — Offboarded copy:** A former marketing agency holds last year's SFTP CSV export outside live SaaS systems.

### 30.3. Learner tasks

1. Build the recipient graph mapping internal subjects to remote workspaces/record IDs, including the former agency.
2. Separate legal roles/contracts across support, marketing, delivery, payment, and analytics.
3. For A, explain why source erasure fails.
4. For B, specify evidence needed across recycle bins, attachments, and backups.
5. For C, design polling/retry flows preserving `ACKNOWLEDGED` instead of `DELETED`.
6. For D and E, define scoped partial holds tagged `RETAINED_WITH_REASON`.
7. For F, evaluate derived fields and linkability risks.
8. For G and H, implement signature validation, case matching, and rejections.
9. For I, design purpose-bound suppression and replay barriers.
10. For J, specify restore gates and vendor attestation checks.
11. For K, define subprocessor states and escalations.
12. For L, plan agency outreach and document offline copy limits.
13. Author a YAML manifest targeting exact actions per vendor without sending full customer rows.
14. Build a state model distinguishing submitted, acknowledged, verified absence, backup retained, and pending.
15. Write idempotent callback-handling pseudocode.
16. Design a privacy-safe audit receipt storing issuer, scope, action, version, evidence ref, and exceptions.
17. List 25 positive/negative test cases (wrong tenant, spoofed webhook, stale callback, 404, 202, re-import).
18. Draft a concise subject reply **avoiding global erasure claims** while obligations/pending items remain.

### 30.4. Reference resolution guide

| Case | Appropriate state | Action |
| --- | --- | --- |
| A | Source erased, external targets open | Keep global case open |
| B | Soft-deleted + attachments pending | Request purge scope/confirmation per terms |
| C | Acknowledged/processing | Poll and follow up |
| D | Retained under valid purpose | Restrict access; review once delivery closes |
| E | `Retained-with-reason` | Separate transaction logs from profiles |
| F | Derived copies pending | Reconcile analytics datasets and labels |
| G | Invalid confirmation | Reject callback; log security metadata |
| H | Authenticated yet wrong scope | Reject; audit integration mapping |
| I | Recreated post-delete | Halt sync; enforce versioned suppression |
| J | Restore/reappearance gap | Verify vendor restore gates and targets |
| K | Subprocessor pending | Pursue contractual follow-up |
| L | Historical external export pending | Contact agency; track evidence |

### 30.5. Responsible outcome report

~~~yaml
illustrative_deletion_report:
  case_ref: DEL-COMMERCE-TEST-42
  scope: verified_tenant_A_subject
  active_source: verified_deleted
  recipients:
    support_saas:
      contact: soft_deleted
      attachment: pending
      backup: controlled_retention
      subprocessor: confirmation_pending
    marketing_saas:
      request: acknowledged
      active_record: pending
    delivery:
      data: retained_with_reason
    payment:
      transaction_record: retained_with_reason
    analytics_saas:
      raw_profile: provider_reported_deleted
      derived_events: reconciliation_pending
    former_agency:
      csv_export: confirmation_pending
  reimport_barrier: enabled_for_approved_scope
  overall_case: partially_verified
  outstanding_owner_ref: vendor-governance-team
  evidence_ref: protected/evidence/commerce-test-42
~~~

Pending states are not "reporting bugs" — they stop the organization from making claims unsupported by evidence.

## 31. Common mistakes

| Mistake | Consequence | Correct practice |
| --- | --- | --- |
| Source delete wipes all vendors | External copies linger | Maintain recipient inventories and per-target cases |
| Sending request email = confirmed | Execution stays unknown | Track ACKs, statuses, evidence |
| API `202` = success | Async job still incomplete | Poll and reconcile |
| API `204` = physical erasure | Soft deletes/backups persist | Check contract-specific semantics |
| `404` = deleted | Wrong workspace or permissions | Validate identity, path, and history |
| Certificates omit scope | Unclear which records purged | Require structured receipts |
| Polished PDF equals strong proof | Issuer may be spoofed or mistaken | Verify authentication, integrity, contract |
| Valid signed receipt = all copies wiped | Downstream scopes missing | Use coverage matrices |
| Single Boolean `deleted=true` | Masks partial dispositions | Separate per-target and exception states |
| Ignoring subprocessors | Data stays downstream | Obtain subprocessor attestations |
| Deleting all rows ignoring holds | Destroys required records | Enforce legal/purpose reviews |
| Keeping all backups forever | Over-retention | Enforce documented expiry/restore gates |
| Reporting backups gone from active absence | False reporting | Capture backup-specific evidence |
| Deleting by client-supplied email | Wipes wrong account/tenant | Use trusted ID mappings |
| Giving adapters global admin tokens | High blast radius | Enforce least privilege |
| Skipping webhook signature verification | Forged completions | Authenticate and bind scopes |
| Signed callback on wrong tenant | Corrupts unrelated cases | Match workspace, case, and targets |
| Out-of-order events overwrite states | Regresses job states | Enforce monotonic state guards |
| Retrying with fresh request IDs | Duplicate operations | Use stable idempotency keys |
| Timeouts treated as pass/fail blindly | Corrupts state truth | Reconcile explicitly |
| Deletion complete while sync runs | Recreates erased profiles | Block re-imports with version barriers |
| Purging ID mappings prematurely | Cannot verify remote targets | Retain minimal protected mappings |
| Omitting CSV/SFTP exports from inventory | Offline files forgotten | Track historical recipient registers |
| Treating hashed emails as anonymous | Linkable via dictionaries | Use opaque scopes + privacy controls |
| Storing raw payloads as proof | Spawns new PII stores | Retain minimal safe refs |
| Logging signed webhook bodies/tokens | Leaks secrets | Sanitize audits |
| Leaving pending cases unowned | Forgotten tickets | Assign deadlines and escalations |
| Hardcoding universal vendor SLAs | Mismatches contracts/laws | Bind per-recipient terms |
| Treating independent controllers as processors | Violates legal boundaries | Review roles/contracts |
| Closing cases for green dashboards | False confirmations | Report truthful scoped completions |
| Ignoring vendor API changes | Semantic drift goes unseen | Run contract tests |
| Offboarding via key revocation alone | Vendor data lingers | Execute return, deletion, checks, holds |
| Restoring backups bypassing deletion ledgers | Data resurrection | Enforce restore gates |

## 32. Deletion confirmation implementation checklist

### 32.1. Data maps, purposes, and authority

- [ ] Inventoried recipients including retired vendors and exports.
- [ ] Documented purposes, categories, tenants, recipients, and approvals.
- [ ] Built trusted `subject -> workspace -> remote_record_ref` mappings.
- [ ] Evaluated processor, independent recipient, and subprocessor roles per contract.
- [ ] Scoped record, field, subject, tenant, version, and action precisely.
- [ ] Checked retention/legal holds prior to irreversible commands.
- [ ] Blocked deletions crossing unauthorized tenants or subjects.
- [ ] Kept full customer profiles out of requests needing only remote IDs.
- [ ] Assigned clear owners/approvers per vendor target.
- [ ] Halted or gated unapproved syncs before requesting deletion.

### 32.2. APIs, jobs, and callbacks

- [ ] Enforced destination-scoped credentials and TLS.
- [ ] Documented exact vendor API semantics rather than guessing status codes.
- [ ] Enforced operation IDs and stable idempotency keys where supported.
- [ ] Barred treating `sent`/`acknowledged` as deletion completed.
- [ ] Wired timeout reconciliation instead of blind retries.
- [ ] Validated schemas and versions on polling and webhook replies.
- [ ] Enforced authenticated issuers, signatures, and replay checks on webhooks.
- [ ] Matched callbacks strictly against tenant, workspace, operation, and action.
- [ ] Guarded against duplicate/out-of-order callback regressions.
- [ ] Configured rate limits, retry budgets, and escalation owners.
- [ ] Maintained regression suites tracking vendor API/contract updates.

### 32.3. Copies, exceptions, and retention

- [ ] Reconciled active records, recycle bins, attachments, and search indexes.
- [ ] Audited derived analytics/AI datasets and exports.
- [ ] Tracked known CSV, SFTP, inbox, and partner downloads.
- [ ] Recorded backup terms/statuses and vendor restore gates.
- [ ] Scoped legal holds/security logs narrowly instead of freezing everything.
- [ ] Scheduled expiry/retention reviews for held backups.
- [ ] Obtained subprocessor evidence/attestations or logged pending gaps.
- [ ] Never equated link revocation with wiping offline downloads.
- [ ] Enforced suppression, re-import, and replay barriers.
- [ ] Kept deletion ledgers and mappings tightly scoped and retention-bound.
- [ ] Managed offboarding data return and disposal separately.

### 32.4. Evidence, privacy, and operations

- [ ] Receipts capture issuer, request/target scope, action, semantics, timestamps, and version.
- [ ] Verified receipt authenticity and integrity.
- [ ] Mapped evidence coverage across every required target.
- [ ] Separated operational API responses, observable absence, and vendor attestations.
- [ ] Barred unproven `"physical wipe"` claims.
- [ ] Kept audits metadata-only without raw tokens or customer payloads.
- [ ] Secured evidence vaults with dedicated read permissions.
- [ ] Tracked per-target states: verified, pending, retained, insufficient, exception.
- [ ] Barred `"all deleted"` closure while critical targets stay unknown.
- [ ] Assigned owners and deadlines to open confirmations.
- [ ] Stripped remote IDs and third-party data from subject replies.
- [ ] Monitored pending counts, latency, errors, and re-ingestion spikes.
- [ ] Maintained runbooks for forged callbacks, scope mismatches, and false confirmations.
- [ ] Tested E2E flows covering wrong tenants, 202, 404, timeouts, backups, subprocessors, restores, and re-imports.
- [ ] Triggered reviews whenever vendors change roles, DPAs, subprocessors, regions, or retention rules.
- [ ] Restricted every closure claim strictly to **approved and verified scope**.

## 33. Summary: confirmation is a conditional conclusion, not a blanket "deleted" slip

Third-party deletion confirmation spans an end-to-end chain from **accurate recipient inventories**, **authorized scoping**, and **minimal requests** through **tracking and verification** to **transparently separating what succeeded, what stays validly retained, and what lacks sufficient evidence**.

~~~text
Classified source and recipient map
  -> authorized purpose, retention and hold review
  -> trusted subject/remote ID mapping
  -> explicit vendor-specific deletion request
  -> stop re-sync and preserve minimal reconciliation refs
  -> authenticated API/callback/polling
  -> verify scope, active status and copy/backup exceptions
  -> obtain subprocessor evidence or record gaps
  -> secure minimal receipt/audit and follow-up ownership
  -> truthful completion for declared scope
~~~

**Remember:** *Deletion confirmation never ends at an email, HTTP 200, or PDF certificate.* Credible confirmation answers **who confirmed, what was deleted, by which mechanism, when, across which systems and recipients, what remains retained under which duty, which evidence backs each state, and who owns remaining gaps**. The best outcome is not an artificially green dashboard, but a system that **shrinks unneeded third-party footprints, guards lawfully retained data, blocks re-synchronization, and reports truthfully within verified bounds**.
