# Retention by Record Type: Aligning Retention Periods with Record Types and Processing Purposes

**Retention by record type** is the practice of defining and enforcing **durations, conditions, and end-of-lifecycle actions** for each group of records sharing the same business meaning, rather than setting a single TTL for an entire table, system, or security label. Each record type must be bound to **its processing purpose, retention trigger, retention basis/conditions, authoritative source, derived copies, approval accountability, and expiry handling**.

This lesson belongs to the **Retention Policy Alignment** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module covers designing **data classification and minimization** policies from inventory, sensitivity labeling, and processing purposes/sharing scopes to **masking, collection restriction, retention, deletion, and protection of logs, copies, and test data** across the entire lifecycle. Aligning retention with record types turns "keep data only as long as necessary" into **rules with owners, timelines, validation conditions, enforcement mechanisms, and evidence**.

> **Core principle:** **Never retain data merely because it is easy to store, never delete data merely because its label is low-sensitivity, and never assign the same retention period to every record.** Policies must explain why a record is still needed, **which event starts the clock**, what parts must stay, what parts can be deleted earlier, and how copies are handled when the source expires.

**Learning outcomes:** Learners can design a record-type taxonomy, purpose-based retention matrices, per-record expiry calculation mechanisms, distinguish retention from classification and access, handle exceptions/holds, implement lifecycles across databases, events, logs, object storage, and backups; test correctness, monitor backlogs, and resolve deletion/restore scenarios without losing records under valid retention obligations.

**Scope note:** Any day or year counts appearing in this lesson are **illustrative assumptions only**, not conclusions about legal retention periods in Vietnam or any specific country/industry. Actual retention periods must be established by business owners in coordination with legal, security/privacy, and operations teams based on regulations, contracts, and approved needs.

## 1. Retention Is a Lifecycle Policy, Not a Deletion Cron

**Retention** answers **for which purpose data is kept, until when, under what permissions, and what happens afterward**. A record may pass through these stages:

1. Created or received.
2. Used to complete a task.
3. Transitioned to a low-access state, retained only for disputes/reconciliation or obligations.
4. One or more retention purposes expire.
5. Checked for independent retention bases or holds.
6. Deleted, anonymized per appropriate criteria, archived/restricted, or routed through an approved handling mechanism.
7. Derived data and copies reconciled so they do not re-serve after restores.

**Retention period** is the policy-defined duration; **retention trigger** is the event starting the clock; **expiry/eligibility date** is when a record becomes a candidate for processing; **disposition** is the permitted action after checks pass. Never assume `now >= expires_at` always means immediate `DELETE`.

For example, a `shipment_contact` may only be needed for delivery operations, whereas an `invoice_record` belongs to accounting records with separate retention; an export file containing both may be **over-copying contact data** if its purpose is solely reconciliation.

## 2. Why a Single TTL for the Entire Database Fails

Suppose an `orders` table contains:

- Order processing status and line items.
- Delivery address and phone number.
- Invoice and payment references.
- Support notes, possibly containing unstructured personal data.
- Dispute, refund, or complaint status.
- Technical metadata, events, and update history.

Choosing `delete_everything_after_30_days` risks deleting **required vouchers or financial entries**. Choosing `keep_everything_for_many_years` retains **delivery phone numbers, temporary files, and error logs** far beyond need.

The solution is to:

- Distinguish **record types** even within the same table or aggregate.
- Define **purposes and obligations** for each type.
- Separate **fields/attachments** with differing lifecycles when necessary.
- Link **business states** to retention start anchors.
- Identify where copies and derived data remain alive.
- Execute disposition only after technical and business conditions are verified.

### Classification Is Not Retention

| Attribute | Answers | Examples |
| --- | --- | --- |
| **Record type** | Which business record category does it belong to? | `INVOICE`, `SHIPPING_CONTACT`, `AUTH_EVENT`. |
| **Data category** | What kind of information does it contain? | `PERSONAL`, `FINANCIAL`, `CREDENTIAL`. |
| **Classification** | What protection level is required? | `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`. |
| **Purpose** | Why is the data processed/retained? | Fulfillment, accounting, fraud investigation. |
| **Retention trigger** | From which event is the period counted? | Shipment closed, invoice finalized, ticket resolved. |
| **Retention rule** | Kept how long and disposed how? | Reference to an approved policy. |
| **Hold/restriction** | Any condition suspending deletion or limiting use? | Active dispute, valid legal hold. |
| **Access rule** | Who may view/edit/export while retained? | Finance views vouchers only within scope. |

A `CONFIDENTIAL` record may require long-term storage under an obligation or very brief retention if it is a temporary debug file. Even published `PUBLIC` records have lifecycles, edit rights, and takedown requirements. **A higher label does not mean longer retention.**

## 3. Record Type Is a Business Concept, Not Just a Table Name

**Record type** describes the **role and lifecycle** of an information set. It need not match a database table name, Java class, file extension, or cloud bucket.

Examples:

| Record type | Assets it may span | Lifecycle distinction |
| --- | --- | --- |
| `ORDER_TRANSACTION` | Order aggregate, line items, status. | Tied to transaction completion and post-transaction purposes. |
| `SHIPPING_CONTACT` | Name, address, phone in orders/labels. | Often unnecessary after delivery ends, depending on obligations. |
| `INVOICE_RECORD` | Invoices, accounting records. | Distinct trigger and retention basis; must not follow order TTL. |
| `PAYMENT_RECONCILIATION` | Settlements, PSP references, reconciliation entries. | Anchored after finalization/settlement per approved rules. |
| `SUPPORT_TICKET` | Conversation logs, attachments, notes. | Anchored to resolution/closure; may involve disputes. |
| `AUTH_SECURITY_EVENT` | Login/failure events, security alerts. | Retention aligned with protection and investigation needs. |
| `DEBUG_TRACE` | Traces, spans, exceptions/stack traces. | Short technical need; should not retain PII by default. |
| `EXPORT_ARTIFACT` | Downloadable CSV/PDF/XLSX, share links. | Retention follows sharing purpose, distinct from source. |
| `SEARCH_INDEX_ENTRY` | Indexes, snippets, OCR text. | Derivatives generally must update/delete with source. |
| `TEST_FIXTURE` | Synthetic data or approved test sets. | Tied to test campaigns; no indefinite production clones. |
| `BACKUP_RECOVERY_POINT` | Snapshots, backups, transaction logs. | Tied to recovery objectives and windows; dedicated restore handling. |

**One table can contain multiple record types.** Conversely, one record type can span **multiple tables, object files, and events**. Data maps and lineage are essential so implementations miss nothing.

### Example: Separating Record Types Within an Order

```text
Order aggregate
  order_core            -> ORDER_TRANSACTION
  delivery_contact      -> SHIPPING_CONTACT
  invoice_snapshot      -> INVOICE_RECORD
  payment_reference     -> PAYMENT_RECONCILIATION
  free_text_notes       -> SUPPORT_TICKET or ORDER_NOTE by purpose
  uploaded_attachment   -> ATTACHMENT (bound to parent + subtype)
  request_debug_log     -> DEBUG_TRACE
```

Separating `order_core` and `invoice_snapshot` must reflect **actual function**; never rename a record to evade retention. "Separation" can mean physical splitting, field separation, or policy separation with field-deletion mechanisms—choose based on risk and technical capability.

## 4. What Is Retention Policy Alignment?

**Retention policy alignment** means retention rules at every processing point and copy remain **consistent with the purpose, record type, obligations, and source lifecycle**, with verification mechanisms whenever data changes.

A sound design answers:

1. **Source of truth:** Who owns record type, state, and trigger timestamp data?
2. **Policy registry:** What retention rule applies to each record type, which version, and who approved it?
3. **Binding:** Which policy does a specific record reference and how is its eligible date computed?
4. **Exceptions:** Are there lawful holds, investigations, disputes, or separate retention rules? To what scope?
5. **Action:** Delete, restrict, archive, redact fields, or pseudonymize under appropriate criteria?
6. **Downstream:** Which policies govern search, caches, queues, exports, partners, logs, and backups?
7. **Evidence:** Can decisions/actions be proven without copying sensitive data into logs?
8. **Change:** When new rules are approved or schemas change, is legacy data re-evaluated?

**Alignment does not mean enforcing the exact same duration on every copy.** For example, a source `INVOICE_RECORD` may require obligation-based retention, while a temporary CSV exported for a partner may need earlier deletion. Alignment means **no location retains data beyond its own independent basis**, and source deletions/restrictions propagate wherever required.

## 5. Building the Record Type – Purpose – Trigger – Disposition Matrix

Each row must have a **specific record type**, **purpose**, **verifiable trigger**, and **end action**.

| Record type | Primary purpose | Illustrative trigger | Action after retention basis ends |
| --- | --- | --- | --- |
| `ORDER_TRANSACTION` | Execute transactions, transaction record. | Order finalized/closed per business rules. | Evaluate retaining necessary record parts; delete redundant fields/copies. |
| `SHIPPING_CONTACT` | Contact and delivery. | Delivery completed + defined post-delivery window. | Delete/minimize contact where unused, absent other obligations. |
| `INVOICE_RECORD` | Accounting/vouchers. | Invoice finalized or other milestone per applicable rules. | Archive/dispose per legally verified schedule with evidence. |
| `PAYMENT_RECONCILIATION` | Reconciliation, payment disputes. | Settlement finalized or dispute closed. | Keep needed references/entries; drop out-of-purpose PII. |
| `SUPPORT_TICKET` | Resolve customer requests. | Ticket resolved/closed, handling reopens. | Evaluate deleting ticket/attachments and derivatives outside retained scope. |
| `AUTH_SECURITY_EVENT` | Security and investigation. | Event timestamp per approved schedule. | Delete/minimize expired log data; scoped investigation exceptions. |
| `DEBUG_TRACE` | Technical incident diagnostics. | Event captured or incident closed per policy. | Delete rapidly per purpose; do not log raw payloads by default. |
| `EXPORT_ARTIFACT` | Share dataset with recipient. | Artifact created or share purpose completed. | Revoke links, delete temp/private files, check recipients/backups. |
| `TEST_FIXTURE` | Testing in specific campaign. | Test campaign completed or approved TTL. | Clean up fixtures/artifacts; synthetic by default. |
| `BACKUP_RECOVERY_POINT` | Post-incident recovery. | Snapshot/recovery point creation and BIA window. | Provider-aware pruning while preserving recoverability. |

**Never guess specific year counts.** `INVOICE_RECORD` commonly faces accounting recordkeeping requirements, but exact durations and anchors must come from **applicable regulations, document types, and business conditions**.

### One Record Serving Multiple Purposes

`ORDER_TRANSACTION` may simultaneously serve fulfillment, customer disputes, and accounting. When one purpose ends, **restrict usage for the ended purpose** even while the record remains kept for another. Never turn "one retention purpose remains" into "keep using the record for every purpose."

## 6. Retention Trigger: The Start Event Determines the Real Deadline

A rule saying "keep N days" is meaningless without specifying **N days from when**.

| Trigger | Meaning | Risk if chosen poorly |
| --- | --- | --- |
| `CREATED_AT` | Time record was created/received. | May expire while the transaction is still open. |
| `LAST_UPDATED_AT` | Time of most recent update. | Minor metadata edits extend retention indefinitely. |
| `ORDER_CLOSED_AT` | Business order completion. | Must distinguish closed vs. cancelled/refunded. |
| `DELIVERED_AT` | Delivery completed. | Unsuitable for failed deliveries/returns. |
| `INVOICE_FINALIZED_AT` | Voucher completed/issued. | Draft invoices and issued invoices have different lifecycles. |
| `SETTLEMENT_FINALIZED_AT` | Payment settlement closed. | Late events or refunds alter scope. |
| `TICKET_RESOLVED_AT` | Support case concluded. | Reopened tickets may cause premature deletion if unhandled. |
| `INCIDENT_CLOSED_AT` | Investigation/incident closed. | Valid only when incident ID, authority, and scope are clear. |
| `EXPORT_CREATED_AT` | Derived file created. | Not identical to when the recipient finishes needing it. |
| `RECOVERY_POINT_AT` | Snapshot/backup created. | Does not represent when underlying source records occurred. |

### Distinguishing Event Time and Processing Time

An `order_closed` event may occur on day D0 but reach the lifecycle system on D1 due to queue delay. For policies anchored to **business time**, store the trusted event time and event ID rather than using `now()` at the consumer and accidentally extending retention.

Conversely, for record types defined as retained from **ingestion** by purpose, processing time may be the right anchor. What matters is **transparent definition and testing**, not picking one shared timestamp for everything.

### Do Not Reset Retention on Metadata Changes

If a rule counts from `created_at` or `closed_at`, changing a label, reassigning an owner, or adding an audit column must not restart the clock. Cases genuinely needing a new trigger require an **auditable event and rationale**.

## 7. Calculating Per-Record Eligibility Dates

A logical model:

\[
\text{eligible\_at} = \text{trigger\_at} + \text{retention\_duration}
\]

This is only the **date-calculation step**, before accounting for exceptions or active obligations. Each record can track:

```yaml
record_id: ord_demo_137
record_type: ORDER_TRANSACTION
record_version: 12
tenant_id: tenant_demo
lifecycle_state: CLOSED
retention_policy_id: order_transaction_policy
retention_policy_version: 6
retention_trigger: ORDER_CLOSED
trigger_event_ref: evt_close_demo_137
trigger_at: "2026-11-14T10:20:00Z"
eligible_at: "Calculated per approved policy"
hold_state: NONE
disposition_state: ACTIVE
```

The dummy data and descriptive `eligible_at` string are illustrative; real systems must store **concrete timestamps**, not prose. `retention_policy_version` should bind to an approved rule, and applying a new version requires a migration/re-evaluation workflow.

### Distinguish Timezones, Months, and Years

- Use **timezone-aware/UTC instants** for events while retaining business timezones when rules depend on local dates.
- A calendar "month" **does not always equal 30 days**; leap years and month-ends must be defined.
- `expires_at` or `eligible_at` must have clear semantics: **start of eligibility**, not guaranteed deletion date.
- When retention relies on **fiscal years, contract expiration, case termination**, or other events, do not replace them with fixed seconds if that violates the rule.
- Never allow clients to send `eligible_at` to shorten retention or downgrade policy.

## 8. Record Types Must Come from Trusted Sources

Record types can be identified from:

- **Business events/states**: invoice finalized, ticket resolved.
- **Schema/record discriminator**: `record_type` written by the owning service.
- **Asset registry**: file/object with classification and parent record ID.
- **Document workflow**: document reviewed and approved as voucher vs. draft.
- **Data classification/DLP**: advisory signals for review, not autonomous legal retention decisions.

**Never trust a client-supplied `record_type=TEMPORARY` field** if it can cause premature deletion. Likewise, an automated classifier predicting "not an invoice" is insufficient to exempt a record from retention obligations.

### Handling UNKNOWN

If a record cannot be classified:

1. Assign `RECORD_TYPE_UNKNOWN` and **owner review**.
2. Apply appropriate **protection/access restrictions**; never auto-publish.
3. Never auto-delete irreversibly using an approximate policy.
4. Never treat UNKNOWN as an excuse for **ownerless indefinite retention**: enforce resolution SLAs and backlog alerts.
5. Once identified, recalculate triggers and retention per authoritative rules and log evidence.

**Fail safely** means neither losing required records nor exposing unassessed data, while maintaining a plan to resolve UNKNOWN so quarantine never becomes a permanent archive.

## 9. Record Types, Fields, and Attachments Can Have Different Lifecycles

A record type is not necessarily the smallest unit of deletion. `ORDER_TRANSACTION` may require keeping voucher elements, while `delivery_phone`, shipping addresses, verification attachments, or free-text notes may **not need retention for the same period**.

| Component | Separate purpose | Design direction |
| --- | --- | --- |
| Order core | Transaction/status record. | Retain needed parts per order rules and obligations. |
| Shipping contact | Delivery contact. | Separate/cut access/reduce fields once purpose ends. |
| Invoice | Accounting voucher. | Separate record-type policy; never delete on contact TTL. |
| Payment reference | Reconciliation and refunds/chargebacks. | Keep only needed refs/metadata; never collect/keep out-of-purpose secrets. |
| Support note | Handle specific ticket. | Bind to ticket lifecycle; control PII/secrets in free text. |
| Ticket attachment | Evidence or customer-submitted file. | Separate metadata; detect expired files and previews/OCR. |
| Export CSV/PDF | Distribute data to authorized recipients. | Separate policy for artifacts/URLs, distinct from source. |

**Architectural options** include splitting tables by purpose, storing structured sections, isolating object storage prefixes, or field-level redaction. The goal is processing one portion **without corrupting records that must remain intact**.

### Preserve Integrity During Redaction

Do not alter issued vouchers in ways that break integrity when records must remain whole. For documents requiring preservation, designs may need to **retain the restricted original** and produce separate redacted derivatives for sharing, rather than unilaterally altering obligated sources.

## 10. Precedence Policy: Multiple Bases and Retention Conflicts

A record may carry multiple purposes/obligations. Handling them is neither simply **picking the shortest TTL** nor **unconditionally keeping the longest TTL**.

An **illustrative decision framework**:

1. **Identify genuinely applicable purposes/obligations** for the record and each component.
2. **Verify rule sources and authority**: legal, contractual, organizational policy, and active exceptions.
3. **Separate scope**: if one purpose needs only a few fields, do not extend all PII unnecessarily.
4. **Retain required parts** within proper duration/authority and restrict use for ended purposes.
5. **Delete/minimize parts with ended bases** per permissions and workflows; do not let "one obligation" extend every derived copy.
6. **Evaluate scoped holds** with review dates, blocking disposition only for bound portions.
7. **Record evidenced decisions** per record/version/field and update lineage/backups.

### Conflict Example

An order is delivered, yet an **active valid payment dispute** exists:

- Delivery details may no longer be needed for dashboards.
- An evidentiary set related to the dispute may require retention per authorized workflows.
- Debug files containing phone numbers in logs **are not automatically evidence** unless properly scoped and held.
- Once the dispute closes, **re-evaluate** periods and remaining obligations; do not retain forever on a `dispute=true` flag.

**Preserving needed data does not mean permitting broad access.** Transition to `RESTRICTED_USE` limited strictly to active valid purposes.

## 11. Legal Holds, Dispute Holds, and Restrictions Are Not a "Keep Forever" Button

A **hold** is a mechanism that **temporarily blocks disposition for data within a preservation scope**, usually tied to a case, obligation, or verification activity. It must include:

| Attribute | Meaning |
| --- | --- |
| `hold_id` | Auditable identifier. |
| `authority_ref` | Establishing basis/authority. |
| `case_ref` | Case/dispute or valid rationale. |
| `scope` | Affected records, fields, documents, tenants, and versions. |
| `applied_at` | Effective timestamp. |
| `review_due_at` | Mandatory review checkpoint; does not mean auto-release. |
| `released_at` | Timestamp of valid release decision. |
| `owners` | Accountable approvers and operators. |
| `access_restriction` | Permitted usage during retention. |

**Important:** A hold past its review date must **never auto-release** without verification/authorization, yet neither should it sit indefinitely unchecked. Systems must alert on overdue reviews.

Not every record linked to the same customer falls under a hold. A dispute on invoice A does not by default preserve the customer's entire browsing history or account.

### When a Hold Is Released

Releasing a hold returns the record to **retention evaluation**, not immediate deletion; other purposes or obligations may remain. Conversely, releasing a hold must not automatically reopen access to restricted data.

## 12. Designing a Retention Registry and Policy-as-Code

A centralized **policy registry** ensures services query consistent definitions for record types, durations, triggers, and dispositions with version control.

Illustrative **design YAML sample** (not directly executable by a specific retention engine):

```yaml
policy_id: commerce_record_retention
version: 7
status: APPROVED
owner: data_governance
reviewers:
  - legal_or_compliance
  - data_owner
  - security_privacy
default_for_unknown_record_type: HOLD_FOR_CLASSIFICATION_REVIEW
rules:
  - record_type: SHIPPING_CONTACT
    purpose: ORDER_FULFILLMENT
    trigger_event: DELIVERY_WORKFLOW_CLOSED
    duration_ref: approved_shipping_contact_schedule
    disposition: DELETE_OR_REDACT_FIELDS
    obligations:
      - respect_active_holds
      - reconcile_search_and_cache
      - verify_no_unapproved_copies
  - record_type: INVOICE_RECORD
    purpose: ACCOUNTING_RECORDKEEPING
    trigger_event: INVOICE_FINALIZED
    duration_ref: approved_accounting_schedule
    disposition: POLICY_REVIEW_THEN_ARCHIVE_OR_DELETE
    obligations:
      - preserve_integrity_while_required
      - restrict_non_accounting_use
      - respect_active_holds
  - record_type: DEBUG_TRACE
    purpose: TECHNICAL_DIAGNOSTICS
    trigger_event: LOG_CAPTURED
    duration_ref: approved_short_diagnostics_schedule
    disposition: DELETE
    obligations:
      - prevent_raw_pii_logging
      - delete_indexed_and_exported_copies
  - record_type: EXPORT_ARTIFACT
    purpose: APPROVED_DATA_SHARING
    trigger_event: ARTIFACT_CREATED
    duration_ref: approved_export_artifact_schedule
    disposition: REVOKE_LINK_AND_DELETE_ARTIFACT
    obligations:
      - verify_recipient_and_download_scope
      - reconcile_object_versions_and_cache
```

**Duration references** link to approved retention schedules rather than developer-guessed year counts. Labels like `DELETE_OR_REDACT_FIELDS` and `POLICY_REVIEW_THEN_ARCHIVE_OR_DELETE` must have **executable definitions**; when a safe action cannot be resolved, route to review rather than deleting automatically.

### What Attributes Does a Policy Registry Need?

- `record_type`, `subtype`, and schema/version.
- Purpose/processing activity and retention basis (referenced, not inferred).
- Trigger, calendar/time semantics, and duration reference.
- Jurisdiction/tenant applicability where genuine differences exist.
- Disposition/field scope, archival/restriction, and downstream obligations.
- Owner, approver, effective version, and change history.
- Rule combining and behavior for missing data.
- Re-evaluation mechanism when policies change, beyond just new records.
- Restore, deletion, and review-deadline evidence.

## 13. Binding Policies at Creation and State Transitions

There are two major failure points:

1. **Create/ingest:** a record is not bound to the right type/policy, causing indefinite life or erroneous deletion.
2. **Lifecycle transition:** triggers fail to emit/deliver, leaving `eligible_at` wrong or null.

### Example Record Metadata

```json
{
  "record_id": "ticket_demo_57",
  "record_type": "SUPPORT_TICKET",
  "tenant_id": "tenant_demo",
  "lifecycle_state": "RESOLVED",
  "record_version": 9,
  "retention_policy_ref": "support_ticket_policy",
  "retention_policy_version": 4,
  "trigger_event_ref": "evt_ticket_resolved_57",
  "trigger_at": "2026-11-30T06:30:00Z",
  "eligible_at": null,
  "hold_state": "NONE",
  "disposition_state": "WAITING_FOR_POLICY_EVALUATION"
}
```

`eligible_at=null` here means **not yet calculated/evaluated**, not expired or kept forever. Reconciler jobs, alerts, and accountable owners are required.

### Reopens or Version Changes

A `RESOLVED` ticket being reopened may invalidate the old trigger. Clear rules are needed: clear `eligible_at`, establish a new anchor upon re-closure, or retain history under a separate obligation depending on policy. Never use `last_updated_at` to extend retention on every comment.

### Data Consistency

Business state updates and event publication must be coordinated (e.g., outbox pattern) to avoid closing a ticket in the DB without emitting the trigger event. Retention consumers must be idempotent and ignore stale/outdated versions.

## 14. Architecture: Policy Control Plane and Lifecycle Enforcement

A large-scale retention system can separate:

- **PAP / policy registry:** authorized roles managing rules and versions.
- **PIP / trusted metadata:** data inventory, record type, purpose, labels, triggers, holds, owners, lineage.
- **Decision service:** determines `NOT_DUE`, `DUE_FOR_REVIEW`, `ELIGIBLE`, `BLOCKED_BY_HOLD`, `UNKNOWN`.
- **PEP / lifecycle executors:** field/record deletion, archival, link revocation, snapshot pruning, index/cache removal.
- **Evidence/audit:** logs minimal decisions and outcomes, tracking pending copies.

```mermaid
flowchart LR
    GOV["Data owner + Legal/Compliance + Security"] --> PAP["Retention policy registry / version"]
    EVENT["Business lifecycle event"] --> META[("Record metadata + trigger")]
    INV[("Data inventory + labels + lineage")] --> DEC["Retention decision service"]
    HOLD[("Authorized holds + restrictions")] --> DEC
    META --> DEC
    PAP --> DEC
    DEC -->|"ELIGIBLE + obligations"| EXEC["Disposition coordinator / PEP"]
    DEC -->|"HOLD / UNKNOWN / NOT_DUE"| REVIEW["Hold, defer, or classification review"]
    EXEC --> DB[("Source DB")]
    EXEC --> DER[("Search, cache, file/export, queue")]
    EXEC --> BK["Backup lifecycle / restore reconciliation"]
    EXEC --> AUD[("Minimal evidence + reconciliation")]
```

**The decision service must never just read a date column and delete.** Before irreversible actions, verify latest record state, rule version, holds, permissions, business dependencies, and copy statuses per policy.

### Four Safety Principles

1. **Fail closed for irreversible actions** when policy, hold, or type is missing.
2. **Never turn fail-closed into indefinite retention**: maintain review queues and alerts.
3. **Never use lifecycle services as a data-access backdoor**: grant only strictly necessary delete/read permissions.
4. **Reconcile outcomes**; never equate `DELETE_REQUESTED` with `DELETED_VERIFIED`.

## 15. Illustrative PostgreSQL Schema: Registry, Binding, Holds, and Audit

A minimal model separates **policy definitions**, **record-level bindings**, **holds**, and **evidence**.

```sql
-- Illustrative design only: foreign keys, effective schedules, RLS permissions,
-- encryption, partitioning, and decision rules must be tailored per product.
CREATE TABLE retention_policies (
    policy_id TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    record_type TEXT NOT NULL,
    trigger_event_type TEXT NOT NULL,
    duration_ref TEXT NOT NULL,
    disposition_action TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('DRAFT', 'APPROVED', 'RETIRED')),
    approved_by_ref TEXT,
    PRIMARY KEY (policy_id, policy_version)
);

CREATE TABLE record_retention_bindings (
    tenant_id TEXT NOT NULL,
    record_id TEXT NOT NULL,
    record_type TEXT NOT NULL,
    record_version BIGINT NOT NULL,
    policy_id TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    trigger_event_ref TEXT,
    trigger_at TIMESTAMPTZ,
    eligible_at TIMESTAMPTZ,
    state TEXT NOT NULL CHECK (
        state IN ('ACTIVE', 'PENDING_EVALUATION', 'DUE_FOR_REVIEW',
                  'DISPOSITION_PENDING', 'DISPOSITION_VERIFIED')
    ),
    PRIMARY KEY (tenant_id, record_id),
    FOREIGN KEY (policy_id, policy_version)
        REFERENCES retention_policies (policy_id, policy_version)
);

CREATE TABLE retention_holds (
    hold_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    record_id TEXT NOT NULL,
    authority_ref TEXT NOT NULL,
    hold_scope_ref TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL,
    review_due_at TIMESTAMPTZ,
    released_at TIMESTAMPTZ
);

CREATE INDEX retention_due_idx
    ON record_retention_bindings (state, eligible_at);

CREATE INDEX retention_hold_scope_idx
    ON retention_holds (tenant_id, record_id, released_at);
```

**Example limitations:**

- `record_id` is not inherently unique across subtypes/assets; real schemas need canonical identifiers.
- A hold may span fields, record groups, or documents, not just a single `record_id`.
- `eligible_at` is **computed from verified rules**, never free-form client input.
- Row-level security, tenant permissions, approval versions, state transitions, audit/outbox, and policy evaluation logic must be built alongside.
- Never store sensitive payloads in metadata or audits solely to prove retention.

## 16. Calculating Expiry at the Application Layer: Decide Before Writing

**Java/Spring Boot-style pseudocode** example (not a complete production service):

```java
RetentionBinding bindOnLifecycleEvent(
        TrustedBusinessEvent event, AuthorizedServiceIdentity caller) {

    verifyEventProducerAndTenant(event, caller);

    RecordMetadata record = metadataRepository.loadCurrent(
        event.tenantId(), event.recordId()
    );

    if (record == null || event.recordVersion() < record.version()) {
        throw new InvalidLifecycleEvent("Missing or stale record");
    }

    RetentionPolicy policy = policyRegistry.findApprovedPolicy(
        record.recordType(),
        record.purposeRefs(),
        record.tenantContext()
    );

    if (policy == null || !policy.acceptsTrigger(event.eventType())) {
        return retentionReviewQueue.add(
            record.recordId(), "POLICY_OR_TRIGGER_UNRESOLVED"
        );
    }

    Instant triggerAt = event.verifiedBusinessEventTime();
    Instant eligibleAt = retentionClock.compute(
        triggerAt,
        policy.calendarAwareDuration(),
        policy.businessTimezone()
    );

    return bindingRepository.applyIfVersionMatches(
        record.tenantId(),
        record.recordId(),
        record.version(),
        policy.id(),
        policy.version(),
        event.id(),
        triggerAt,
        eligibleAt
    );
}
```

**Never trust unauthenticated client `event_time` or `record_type`.** Events need provenance, schema, and sequence/version checks; do not arbitrarily use `now()` when rules demand a business anchor. Calendar month/year math requires explicit timezones and cannot always be replaced by `Duration.ofDays(n)`.

### How Do New Policies Take Effect on Legacy Records?

- `NEW_RECORDS_ONLY`: applies only to new records when justified and approved.
- `RECALCULATE_EXISTING`: backfills `eligible_at` on affected records with migration and review.
- `GRANDFATHERED`: retains the prior rule for a conditional group with rationale and review end date.

These are **governance strategies**, not values randomly picked in code. Rule changes must never silently cause mass premature deletion of legacy records without impact verification.

## 17. Selecting Disposition Candidates: Never Delete Directly by `expires_at`

A candidate discovery query might look like:

```sql
-- Candidate discovery only; DO NOT DELETE.
SELECT
    b.tenant_id,
    b.record_id,
    b.record_type,
    b.record_version,
    b.policy_id,
    b.policy_version,
    b.eligible_at
FROM record_retention_bindings b
WHERE b.state = 'ACTIVE'
  AND b.eligible_at IS NOT NULL
  AND b.eligible_at <= now()
  AND NOT EXISTS (
      SELECT 1
      FROM retention_holds h
      WHERE h.tenant_id = b.tenant_id
        AND h.record_id = b.record_id
        AND h.released_at IS NULL
  )
ORDER BY b.eligible_at
LIMIT :batch_limit;
```

**Never use this query as a final decision**: it has not evaluated group/field holds, external legal obligations, record status, source version drift, child records, object copies, or disposition feasibility. It only builds a **candidate queue** to **revalidate** right before processing.

### Safeguards Against Accidental Deletion

- No active hold/obligation on the exact target scope.
- Trigger and `eligible_at` computed from the right policy version.
- Record remains in a type and state eligible for disposition.
- No business operation currently transitioning state that needs preservation.
- Remaining purposes have already separated the data they need to keep.
- Downstream copies and their handling plans are identified.
- Rollback/containment or safeguards exist for hard-to-reverse actions.
- Each operation includes idempotency, retries, auditing, and actual outcome tracking.

**Never use `DELETE FROM orders WHERE created_at < now() - interval '30 days'`** as a blanket "retention policy" on a multi-purpose table.

## 18. State Machine: "Due" Does Not Mean "Deleted"

Separate **business state** (order delivered, ticket resolved, invoice finalized) from **retention state**. An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> SCHEDULED: valid trigger and policy resolved
    ACTIVE --> NEEDS_REVIEW: missing trigger or record type
    SCHEDULED --> DUE_FOR_REVIEW: eligible_at reached
    SCHEDULED --> BLOCKED_HOLD: active hold applies
    DUE_FOR_REVIEW --> BLOCKED_HOLD: hold/obligation detected
    BLOCKED_HOLD --> DUE_FOR_REVIEW: hold released then re-evaluate
    DUE_FOR_REVIEW --> DISPOSITION_PENDING: guards passed
    DUE_FOR_REVIEW --> SCHEDULED: policy/anchor changed
    DISPOSITION_PENDING --> EXECUTING: worker claims task
    EXECUTING --> PARTIAL: copies remaining/unverified
    EXECUTING --> VERIFIED: outcome verified
    PARTIAL --> EXECUTING: controlled retry
    PARTIAL --> DUE_FOR_REVIEW: new constraint arises
    NEEDS_REVIEW --> SCHEDULED: classified and approved
    VERIFIED --> [*]
```

This state machine **expands** upon the minimal `state` column in the earlier SQL; real implementations must define compatible states and transitions. Never allow clients to set `VERIFIED`, and never auto-delete just because `eligible_at` passed.

| State | What is known | What must not be concluded |
| --- | --- | --- |
| `SCHEDULED` | Policy, trigger, and due date exist. | Record is not guaranteed to be deleted at that date. |
| `DUE_FOR_REVIEW` | Time has come to evaluate. | All obligations and holds are not yet ruled out. |
| `BLOCKED_HOLD` | Preservation condition exists on defined scope. | Does not allow all other purposes to use the data. |
| `DISPOSITION_PENDING` | Decision awaiting execution. | Data has not yet disappeared. |
| `PARTIAL` | Some locations processed, others failed. | Must not report full deletion. |
| `VERIFIED` | Outcome within controlled scope verified. | Does not prove recipients who downloaded files kept no copies. |

## 19. Batch Disposition with Concurrency, Idempotency, and Retries

A cleanup job must remain safe when multiple workers run, lifecycle events arrive late, or records change between candidate selection and execution.

Example: selecting candidates and **routing to review**, without executing `DELETE`:

```sql
-- Run inside a transaction. Not a deletion command.
WITH picked AS (
    SELECT tenant_id, record_id
    FROM record_retention_bindings
    WHERE state = 'ACTIVE'
      AND eligible_at IS NOT NULL
      AND eligible_at <= now()
    ORDER BY eligible_at, tenant_id, record_id
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_limit
)
UPDATE record_retention_bindings b
SET state = 'DUE_FOR_REVIEW'
FROM picked p
WHERE b.tenant_id = p.tenant_id
  AND b.record_id = p.record_id
RETURNING
    b.tenant_id, b.record_id, b.record_type, b.record_version,
    b.policy_id, b.policy_version, b.eligible_at;
```

After picking a batch, **still revalidate**: record or group holds, remaining obligations, current record version, rule version, child record statuses, and target field scopes. `FOR UPDATE SKIP LOCKED` keeps workers from contending on the same row, yet **does not synchronize** external object stores, partners, and indexes outside the database.

### Idempotency and Sagas

A disposition operation should carry an `operation_ref` tied to record/version/action/policy; job retries must safely handle `already_deleted`. When coordinating DB and events, consider **transactional outbox**; across multiple systems lacking distributed transactions, apply **workflows/sagas and reconciliation** rather than pretending all steps commit atomically.

```text
operation_ref: disp_demo_204
tenant_ref: tenant_demo
record_ref: ticket_demo_57
expected_record_version: 9
policy_ref: support_ticket_policy_v4
action: DELETE_APPROVED_ATTACHMENT
source_status: PENDING
search_index_status: PENDING
object_storage_status: PENDING
backup_restore_reconciliation: REGISTERED
```

**Never store sensitive payloads slated for deletion inside operation records**; IDs themselves can link to individuals and require separate permissions/retention. If source deletion succeeds while index data remains, transition to `PARTIAL`, retry, and alert rather than reporting success.

## 20. Disposition: Delete, Field Removal, Archive, and Restriction Differ

| Outcome | Meaning | When to evaluate | Limitations |
| --- | --- | --- | --- |
| **Hard delete** | Removes source within permitted scope. | Retention basis ended, guards passed. | Hard to reverse; backups and external copies may persist. |
| **Field deletion/redaction** | Removes out-of-purpose fields/segments. | Order core stays while contact ends need. | Must not break integrity of records needing intact preservation. |
| **Restricted use** | Retains while blocking disallowed purposes/readers. | Vouchers/disputes still carry obligations. | Data remains present and must be protected. |
| **Archive** | Moves to lower-access store. | Records have long schedules and restricted access. | Archive is not deletion; still needs retention and key management. |
| **Pseudonymization** | Replaces IDs with references that may still have mapping. | Analytics needing authorized linkage. | Does not automatically become anonymous data. |
| **Evaluated anonymization** | Transforms so data is no longer identifiable per appropriate criteria/context. | When methodology and output are vetted. | Hashes, masked emails, or small groups may remain identifiable. |
| **Revoke + delete export** | Blocks new downloads and cleans server file. | Export artifact purpose ended. | Cannot recall files already downloaded by recipients. |
| **Backup pruning** | Removes expired recovery points with appropriate tools. | Per DR schedule and dependencies. | Must not break chains or RPO/RTO targets. |

**Outcomes require specific verification.** Flipping `archived=true` does not satisfy deletion when no retention basis remains. An `anonymize` script replacing emails with asterisks does not prove anonymization.

### Independent Lifecycles for Source and Derived Data

`INVOICE_RECORD` may be retained under an obligation, while an `EXPORT_ARTIFACT` generated from the invoice for a partner need only exist within the approved sharing window. They link via lineage, yet **do not automatically inherit the same expiry date**.

## 21. Personal Data Erasure Requests and Record Types

Upon receiving a verified erasure or restriction request, the retention engine **cannot just run one SQL statement deleting everything by customer ID**.

Reference workflow:

1. Verify the request, proper subject, and scope via appropriate procedures; do not over-collect data for verification.
2. Consult inventory and lineage to locate record types, fields, and copies.
3. Evaluate **which purposes end, which retention obligations remain**, and independent applicable conditions.
4. Delete/minimize parts with ended bases within permitted scope; for records that must stay, restrict purposes and access.
5. Handle derived copies in caches, indexes, exports, events, files, and partners within controlled scope.
6. Flag backups to **reapply deletions/restrictions** upon restore.
7. Record minimal decision evidence, exceptions, and practical limits rather than copying deleted content into audits.

**Never equate "user withdraws marketing consent" with "delete all accounting vouchers,"** yet never use a voucher retention obligation as an excuse to continue marketing with that data. Evaluation must proceed by record type and **specific purpose**, involving authorized roles.

## 22. Record Types for Unstructured Data and Attachments

A PDF/DOCX/XLSX or image file may contain:

- Primary document content.
- Personal/financial data within the body.
- Comments, Track Changes, hidden sheets, or speaker notes.
- Author, timestamp, location, and filename metadata.
- OCR text, thumbnails, previews, or search indexes.
- Embedded files, prior versions, or object backups.

**File extension is not a record type.** Two PDFs can be an invoice, a contract, a debug dump, a support photo, or an approved public document. Each has distinct triggers and rules.

Sample metadata for a hypothetical attachment:

```yaml
document_id: doc_demo_002
parent_record_ref: ticket_demo_57
record_type: SUPPORT_ATTACHMENT
document_subtype: REPRO_SCREENSHOT
classification: CONFIDENTIAL
categories: [PERSONAL, UNSTRUCTURED]
content_version: 3
retention_policy_ref: support_attachment_policy_v4
trigger_ref: ticket_resolved_event
derived_assets:
  - preview_ref
  - ocr_text_ref
  - search_index_ref
```

An attachment can **inherit triggers from its ticket** while having an approved override if it serves as evidence in a dispute; never allow clients to alter subtypes to dodge retention. At disposition, locate the original object, OCR/indexes, previews, and test copies. Covering text in a PDF with black shapes is not data deletion if the text layer remains extractable.

**Never alter vouchers requiring preservation** in ways that destroy integrity. Retain the restricted original and generate a separate redacted derivative for sharing.

## 23. Events, CDC, and Queues Have Their Own Retention Clocks

In event-driven architectures, distinguish:

- **Record retention** by business trigger.
- **Message retention** by broker publish/ingest time.
- **Retry/DLQ retention** by incident troubleshooting need.
- **Replay/archive retention** by recovery need.
- **Audit history retention** by audit record type.

**Queue TTL is not order TTL.** A late `order_closed` event does not automatically extend the source lifecycle; a message expiring from a queue does not mean deleting vouchers from the database.

| Where data flows | Issue | Requirement |
| --- | --- | --- |
| Producer/outbox | Emitting events carrying full raw entities. | Schema allowlist, version, purpose, and tenant. |
| Consumer | Using receipt time instead of event time. | Verified trigger semantics. |
| Retry/DLQ | Retaining raw PII indefinitely due to job failures. | Access controls, retention caps, payload reduction, cleanup. |
| Replay | Re-writing deleted records from old events. | Tombstones/change ledgers, idempotency, versioning. |
| CDC | Streaming every column to every consumer. | Field/purpose filtering and downstream policies. |
| Deletion notification | Emitting `DELETE` events without verifying targets. | Reconciliation, acknowledgments, and `PARTIAL` states when needed. |

Tombstones or `RECORD_RESTRICTED` events help consumers process copies, yet **do not by themselves prove copies disappeared**. Tombstone ledgers should store minimal references needed for processing, carry their own permissions/retention, and never re-store payloads slated for deletion.

## 24. Search, Caches, Warehouses, and Derived Data

```mermaid
flowchart TD
    ORDER["Order source"] --> CONTACT["Shipping contact"]
    ORDER --> INVOICE["Invoice record"]
    ORDER --> EVENT["Minimal event"]
    ORDER --> WAREHOUSE["Analytics fact"]
    ORDER --> EXPORT["Temporary export"]
    CONTACT --> CACHE["Delivery cache"]
    CONTACT --> PARTNER["Approved carrier"]
    EXPORT --> LINK["Share link"]
    EXPORT --> OBJECT["Object versions / backups"]
    ORDER --> SNAP["Recovery snapshot"]
    INVOICE --> ARCHIVE["Restricted accounting archive"]
```

**Different branches do not share one TTL.** Contact records may finish delivery purpose before invoices; exports must be cleaned up per sharing purpose, while snapshots follow dedicated recovery windows.

| Derivative | What to track | When source changes or expires |
| --- | --- | --- |
| **Search index** | Text/snippets, ACLs, OCR, source version. | Delete/reindex, verify cached snippets. |
| **Cache** | DTOs containing PII and stale permissions/labels. | Invalidate per record/purpose; prevent cross-tenant leaks. |
| **Warehouse** | Raw copies, joins, facts, aggregates. | Retention per use case and re-identification risk. |
| **Feature/vector store** | Identifiers, embeddings, and linked copies. | Dedicated lineage and policy; never default to anonymous. |
| **Preview** | Images/metadata that may expose sensitive content. | Delete exact object/version/CDN copy. |
| **Export** | CSV/PDF/JSON files, recipients, and grants. | Download expiry differs from artifact deletion. |

Alignment aims for **no forgotten copies**, with each derivative keeping only what its purpose/obligation requires. Even when the source is validly retained, downstream analytics may still need unneeded fields removed.

## 25. Logs and Audits Must Have Independent Record Types

Technical logs cannot inherit business voucher durations merely because both mention the same transaction.

| Record type | Purpose | Design approach |
| --- | --- | --- |
| `DEBUG_TRACE` | Short-term error diagnostics. | No raw request bodies; appropriate TTL. |
| `SECURITY_EVENT` | Security detection and investigation. | Dedicated rules and incident-scoped holds. |
| `BUSINESS_AUDIT` | Business change accountability. | Metadata required per record; avoid excess PII. |
| `RETENTION_AUDIT` | Prove disposition/holds. | Record/policy/operation refs and outcomes only. |
| `ACCESS_LOG` | Operations and access control. | Permissions, allowed fields, and separate retention caps. |

Logs can leak query parameters, bearer share URLs, tokens, addresses, or stack traces holding payloads. **Never add sensitive data to audits to prove deletion.**

```json
{
  "event": "retention_disposition_verified",
  "operation_ref": "disp_demo_204",
  "record_type": "SUPPORT_ATTACHMENT",
  "policy_ref": "support_attachment_policy_v4",
  "action": "DELETE_OBJECT",
  "outcome": "VERIFIED",
  "derived_copy_check": "COMPLETED"
}
```

IDs can still link to individuals; protect audit records and give them their own schedule.

## 26. Exports, Share Links, and Data Recipients

An `EXPORT_ARTIFACT` requires its own lifecycle even when sourced from `INVOICE_RECORD`.

**Three distinct periods:** **source** retention, **server-side export file** retention, and **share grant/link** validity. Expiring a link does not delete the exported CSV; deleting the server file does not erase copies partners already downloaded.

Key review points:

- Produce only row/field projections needed for the recipient/purpose.
- Export files must be private from creation; never write to a public bucket and fix ACLs later.
- Check PDF/Office hidden content, CSV formula injection, and metadata before release.
- Bind approvals to the appropriate artifact version/content digest; do not share files modified after review.
- Prefer authenticated gateways when identity binding and rapid revocation are needed; presigned/bearer URLs carry revocation limits and forwarding risks.
- Apply retention to temp files, chunks, object versions, caches, CDNs, logs, and backups.
- Track recipient handling status within contractual/practical feasibility; never promise recalling downloaded files.

**Even when source retention is justified, copies used for delivery or reconciliation do not automatically stay for the same period.** This follows directly from retention by record type and purpose.

## 27. Backups and Snapshots: Dedicated Policies and Restore Reconciliation

Snapshots/backups can hold **historical copies of records deleted or restricted in production**. Some platforms prohibit selective single-record deletion inside immutable snapshots; manually deleting an incremental file can break recovery chains.

Therefore, separate:

- **Operational source disposition:** processing records/fields in live serving systems.
- **Recovery-point retention:** retaining snapshots/base backups/transaction logs per RPO/RTO, BIA, and appropriate obligations.
- **Provider-aware pruning:** cleaning expired recovery points while preserving required recovery chains.
- **Restore reconciliation:** reapplying deletions, permissions, labels, and processing restrictions **that occurred after the snapshot** before serving data.
- **Independent DR copies:** recovery copies carry separate locations, encryption, restore/delete rights, and retention.

### Data Reappearance Scenario

```text
D0: Snapshot contains record cust_demo_3.
D1: Valid deletion request executed at source.
D2: Database fails; restored from snapshot D0.
Risk: cust_demo_3 may be served again if APIs open immediately.

Required:
  1. Restore into a controlled isolated zone
  2. Read minimal trusted change/deletion/restriction ledger
  3. Reapply post-snapshot states and verify results
  4. Sync search/cache/queue and permissions
  5. Reconcile business data, RPO/RTO, and security
  6. Open service traffic only once checks pass
```

Change ledgers used for restores **must not become a database of all deleted data**; store only necessary references/timestamps/actions and evidence with separate permissions and retention.

**Never shorten backup retention without proving recovery objectives remain met.** Snapshot pruning must follow dependency graphs, versions, retention locks, storage regions, and restore drills. While backups remain under approved bases, state retained scope honestly and explain how deleted data is prevented from re-serving; never claim physical erasure everywhere without verification.

## 28. Policy Changes, Migrations, and Backfills for Legacy Records

Retention schedules can change due to new policies/obligations, product changes, misclassified record types, or unneeded copies. Rule changes must account for **existing** data, not only newly created records.

### Change Rollout Process

1. **Impact analysis:** locate affected record types, sources/tenants, versions, and derived assets.
2. **Policy review:** verify purposes, obligations, triggers, calendar anchors, dispositions, and approvers.
3. **Metadata snapshot:** capture record/version/`eligible_at` and holds without copying sensitive payloads.
4. **Dry-run:** calculate records becoming due, missing rules, held, or conflicting with obligations.
5. **Diff:** compare new vs. old policy outcomes, especially records **deleted earlier**.
6. **Approval:** authorized reviewers confirm impact, with separation of duties where needed.
7. **Canary:** test a representative subset and measure actual data and downstream effects.
8. **Migration/backfill:** update bindings with version/concurrency guards; never silently overwrite old rules.
9. **Reconciliation:** find legacy records lacking triggers or with null `eligible_at` to avoid indefinite life from incomplete migrations.
10. **Monitoring:** watch early deletions, backlogs, hold reviews, copy errors, and restore quality.

### Pitfall to Avoid

An old `SUPPORT_TICKET` policy used `created_at`, whereas the new policy uses `resolved_at`. If applied only to tickets created after rollout, legacy tickets could still expire **before being resolved**.

Define effective periods, re-evaluate open tickets, and backfill properly; never set `trigger_at=now()` across all records just to make migration easy, as that arbitrarily distorts or extends deadlines.

## 29. Changing Record Types and Preventing Label Evasion

A document starts as `DRAFT_DOCUMENT` and becomes `SIGNED_CONTRACT` upon signing/issuance. Without switching policies, a draft-cleanup job could accidentally delete a contract under a retention obligation.

**Rules when changing types:**

- Only authorized workflows may reassign record types.
- Record `old_type`, `new_type`, business event, source version, approver, and reason code.
- Recalculate retention bindings under approved rules; verify actual triggers.
- Never allow clients to send `record_type=TEMPORARY` to shorten retention.
- Check older versions/derivatives, as they may need distinct types and policies.
- When classifiers or schemas conflict, **block irreversible deletions** and route to review with an SLA.
- Reclassifying sensitivity labels **does not automatically change record types**; those are two independent metadata axes.

A contract redacted for publication can become a separate **derived public artifact**. The source retains its original record type and classification per its obligations; never downgrade the whole source just because a derivative may be published.

## 30. KPIs and Observability for Retention by Record Type

| KPI | Question to answer | Safe usage |
| --- | --- | --- |
| **Policy coverage** | How many record types have valid owners, rules, triggers, and dispositions? | Detect types lacking policies/approvers. |
| **Unknown/misclassified type rate** | How many records are unknown or mistyped? | Review by impact; do not delete blindly. |
| **Bindings without `eligible_at`** | How many records have triggers yet lack calculated expiry? | Reconcile and enforce review SLAs. |
| **Trigger propagation lag** | How late do business events reach the lifecycle engine? | Locate broken queues/outboxes and missed transitions. |
| **Policy version drift** | How many bindings or workers use outdated rules? | Track backfills and canaries. |
| **Overdue disposition backlog** | How many eligible records remain unprocessed? | Separate holds, exceptions, technical errors, and pending reviews. |
| **Hold review overdue** | Are holds past review due dates without decisions? | Escalate; never auto-release holds. |
| **Verified disposition rate** | How many operations achieved verified outcomes across source/downstream? | Never equate `DELETE_REQUESTED` with success. |
| **Partial deletion / copy drift** | Do caches/indexes/exports linger after source processing? | Alert and retry via lineage. |
| **Unnecessary sensitive retention** | Which fields/assets persist beyond purpose? | Measure scope, not only row counts. |
| **Early deletion incident count** | Any deletions before obligations/valid triggers ended? | Critical safety indicator. |
| **Restore reappearance incidents** | Did deleted/restricted records re-serve from backups? | Inspect restore ledgers and drills. |
| **Unknown external copies** | Any files/clones/exports outside inventory? | Audit data maps and permissions. |

**Counting gigabytes deleted is insufficient.** You can optimize storage while destroying required vouchers, or purge the source while leaving PII in search indexes. KPIs must jointly track **minimization, retention of required records, integrity, recoverability, and downstream completion**.

Retention audits should log only **decision ID, record type, policy/version, operation ref, action, outcome, timestamps, and pending copies** at an adequate level, avoiding creating another store of raw personal data.

## 31. Negative Tests and Property-Based Tests

Retention test suites must prove both **no premature deletion** and **no excess retention**.

| Test case | Input/scenario | Expected outcome |
| --- | --- | --- |
| Invoice with obligation | Order cleanup job touches invoice. | Blocked from order TTL deletion; record preserved per rule. |
| Shipping contact purpose ended | Order delivered and approved window elapsed. | Contact fields deleted/minimized; required vouchers kept. |
| Ticket reopened | Ticket previously resolved, then reopened. | Re-evaluate trigger; do not delete under stale milestone if inapplicable. |
| Late-arriving event | `CLOSED` event arrives days after occurrence. | Use verified event time/trusted trigger; do not reset arbitrarily. |
| Duplicate event | Same close event emitted twice. | Idempotent; neither extends duration nor duplicates operations. |
| Spoofed record type | Client sends `TEMPORARY` for an invoice. | Distrust client; require authoritative classification source. |
| UNKNOWN type | No approved policy exists. | Do not delete; route to owned review with SLA. |
| Policy shortens retention | Rule change makes many records immediately due. | Dry-run, review, migration; no uncontrolled mass deletion. |
| Narrow hold scope | Hold on invoice A, not invoice B. | Preserve A in scope; do not retain B indefinitely for A's hold. |
| Hold past review date | No valid release command yet. | Escalate; do not auto-drop hold. |
| Multi-purpose record | Fulfillment ended, accounting remains. | Restrict old purpose; keep mandatory parts. |
| TOCTOU | Record/version changes between review and delete. | Abort or recalculate on version mismatch. |
| Concurrent workers | Two workers pick the same due record. | No duplicate or out-of-scope disposition. |
| Incremental backup | Pruning a point with remaining dependencies. | Recovery chain stays intact. |
| Queue replay | Old message attempts to recreate deleted record. | Tombstone/restriction enforced. |
| Search/OCR | Source deleted while snippet remains. | `PARTIAL` state, follow-up handling, and verification. |
| Export link | Link expired while object file persists. | Apply separate artifact retention; do not report file deleted. |
| Snapshot restore | Record deleted after snapshot timestamp. | Reapply deletions/restrictions before serving. |
| Audit logging | Disposition logs raw PII in event log. | Test fails; minimal metadata only. |
| Calendar edges | Month-end, leap year, timezone shift triggers. | `eligible_at` matches approved calendar definition. |
| Non-production clone | Staging retains expired PII. | Owner, scope, cleanup, and alerts enforced. |

### Invariants

```text
A. No irreversible deletion without trusted record type and approved rule.
B. eligible_at must derive from a verified trigger and policy version.
C. Hold blocks disposition only for its applicable scope.
D. Ending one purpose never grants access for another purpose.
E. Changes to record/version invalidate stale deletion decisions.
F. Source disposition triggers reconciliation of controllable copies.
G. Restored data cannot bypass post-snapshot deletion/restriction.
H. Retention audit never stores the sensitive payload being disposed.
I. Obligatory records remain available and intact for the required purpose.
J. Missing policies cannot silently become indefinite retention.
```

Use **synthetic fixtures** to test all states and time boundaries; never use real customer records for destructive deletion tests.

## 32. Common Anti-Patterns

**"One TTL for the entire `orders` table is enough."** The table mixes invoices, contacts, payments, disputes, and statuses with different lifecycles.

**"Restricted labels must stay longer."** Classification governs protection, not retention duration.

**"Public can be deleted immediately."** Published records may carry separate publishing obligations or records.

**"Count everything from `created_at`."** Tickets, invoices, settlements, and contracts have distinct business triggers.

**"Reset `expires_at` on every metadata update."** Minor edits can prolong retention indefinitely.

**"Picking the longest period is always safe."** This may over-retain PII/derived copies beyond true purposes.

**"Picking the shortest period maximizes minimization."** This can destroy required records and break integrity.

**"Set `legal_hold=true` on all customer records."** Holds require authority, scope, reviews, and purposes.

**"Auto-release holds past review date."** Overdue review does not confer release authority.

**"Keep `UNKNOWN` types forever."** Creates ownerless backlogs; must be reviewed under an SLA.

**"Database `DELETE` means everything is gone."** Indexes, previews, events, exports, object versions, and backups have separate lifecycles.

**"Masking a few characters equals anonymization/deletion."** Masking or pseudonymization can still link to individuals.

**"Archive means data is no longer retained."** Archives are still storage needing permissions and retention.

**"Job reported success means fully verified."** Outcomes must be verified across sources, downstream, and recipient limits.

**"Restoring from old snapshots needs no permission/deletion check."** Can re-serve data processed after the snapshot.

## 33. Case Study: Retention for a Multi-Purpose E-Commerce Platform

**Context:** A system includes `orders`, `payments`, `invoices`, `support_tickets`, `audit_logs`, `analytics`, `exports`, `snapshots`, and staging. The `orders` table holds contacts, shipping addresses, invoice references, statuses, and notes. A nightly job deletes entire `orders` rows by `created_at`; meanwhile, `support_tickets`, exports, and logs have no expiry. Some transactions are under dispute. Order-completion events can arrive late, and staging periodically clones production.

### Exercises

1. Design a taxonomy of at least **8 record types**, linking sources, purposes, owners, and classifications.
2. Write a retention matrix for `ORDER_TRANSACTION`, `SHIPPING_CONTACT`, `INVOICE_RECORD`, `PAYMENT_RECONCILIATION`, `SUPPORT_TICKET`, `DEBUG_TRACE`, `EXPORT_ARTIFACT`, and `BACKUP_RECOVERY_POINT`.
3. Define triggers per type; point out flaws of using a blanket `created_at`.
4. Identify fields/attachments that can be deleted/minimized earlier than the whole record.
5. Design a dispute hold with scope, authority, review, release, and permission limits.
6. Write the workflow from candidate selection to `VERIFIED`, including idempotency, version checks, and `PARTIAL` handling.
7. List caches, indexes, DLQs, exports, CDNs, backups, clones, and partners requiring reconciliation.
8. Describe **restore reconciliation** when a snapshot contains records deleted after the backup timestamp.
9. List eight negative tests and five KPIs measuring proper retention.
10. Explain why a data deletion request for one purpose does not automatically mean deleting all vouchers under retention obligations.

### Reference Solution Direction

| Record type | Illustrative trigger | Action/control |
| --- | --- | --- |
| `ORDER_TRANSACTION` | Order finalized/closed per business rules. | Retain needed record parts; handle derived copies. |
| `SHIPPING_CONTACT` | Delivery workflow closed. | Minimize/delete contacts once usage basis ends. |
| `INVOICE_RECORD` | Invoice finalized or verified mandatory milestone. | Preserve vouchers and restrict access. |
| `PAYMENT_RECONCILIATION` | Settlement/dispute finalized. | Retain needed references; scope holds during disputes. |
| `SUPPORT_TICKET` | Ticket resolved/closed, handling reopens. | Handle notes, attachments, OCR, and previews. |
| `DEBUG_TRACE` | Log captured or incident closed per purpose. | Minimize payloads; delete on separate schedule. |
| `EXPORT_ARTIFACT` | File created / share purpose complete. | Revoke grants; delete private files/caches/object versions per rule. |
| `BACKUP_RECOVERY_POINT` | Snapshot creation + recovery window. | Provider-aware pruning, restore reconciliation. |

**On deletion requests:** separate expired marketing/support purposes from transaction records under retention obligations. Permit only remaining valid purposes; never prolong all PII just because one invoice requires preservation.

**Negative tests:** invoice mistakenly selected by order cleanup; mis-scoped hold; reopened ticket; late trigger event; leap year; missing rule; event replay resurrecting record; expired export link with lingering file; backup restore re-exposing record; expired staging clone.

**KPIs:** coverage, null `eligible_at` backlog, early deletion incidents, overdue disposition, hold review backlog, verified copy cleanup, restore reappearance incidents, and unnecessary sensitive retention.

**Acceptance criteria:** Able to answer **which parts are kept, why, counted from when, who may use them, when they are processed, and how managed copies are verified**.

## 34. Retention by Record Type Checklist

- [ ] Record-type taxonomy reflects clear business meaning, not merely table names or file extensions.
- [ ] Inventory/data map covers sources, fields, attachments, logs, events, exports, backups, and clones.
- [ ] Record type, category, classification, purpose, retention rule, and access policy are clearly separated.
- [ ] Every type has an owner, schedule, trigger, disposition, and approver.
- [ ] Retention durations are never inferred from sensitivity levels or one table-wide TTL.
- [ ] Triggers use trusted event semantics, timezones, and timestamps; metadata edits never reset clocks.
- [ ] Calendar months/years, effective times, and as-of logic supported where required.
- [ ] Bindings store policy/version and `eligible_at`; null/UNKNOWN states carry resolution SLAs.
- [ ] Rules exist for type changes, reopens, late/duplicate events, and policy version changes.
- [ ] Multi-purpose records retain needed portions while halting ended purposes.
- [ ] Fields/attachments with distinct lifecycles have separate disposition scopes.
- [ ] Legal/dispute holds carry authority, scope, review, and release workflows; never hold everything indefinitely.
- [ ] Holds never auto-release solely because a review date passed.
- [ ] Hard delete, restriction, archive, field redaction, and anonymization are clearly distinguished.
- [ ] Lifecycles follow candidate → revalidate → execute → verify, never raw `DELETE` by `created_at`.
- [ ] Concurrency/version guards, idempotency, retries, and `PARTIAL` handling are enforced.
- [ ] Indexes, caches, OCR, previews, events, DLQs, warehouses, and feature stores are reconciled.
- [ ] Export artifacts and links carry separate lifetimes; link expiry does not mean file deletion.
- [ ] Logs, audits, and telemetry have dedicated record types/TTLs and store no raw payloads.
- [ ] Backups/DR preserve RPO/RTO, dependency-aware pruning, and restore drills.
- [ ] Restores reapply deletions, restrictions, and rights arising after the snapshot.
- [ ] Test/staging uses synthetic data; exceptional production clones have owners, scope, and expiry.
- [ ] Policy changes undergo dry-run, impact review, backfill, canary, and monitoring.
- [ ] Tests cover both premature deletion and over-retention, including time/hold/DR edge cases.
- [ ] Metrics measure policy coverage, unknown types, overdue dispositions, copy cleanup, and early deletions.
- [ ] Data subject requests are handled by record/purpose and applicable conditions.
- [ ] Reports accurately state deletion statuses and remaining data/copy locations.

## 35. Summary

**Retention by record type** turns "keep only as long as necessary" into **rules bound to record categories, purposes, start events, durations, permissions, and end-of-lifecycle actions**. A single transaction can produce **delivery contacts, accounting vouchers, payment references, support tickets, temporary exports, and technical logs** with distinct retention schedules.

An effective design requires **taxonomy, data inventory/data maps, a versioned policy registry, record-level bindings, scoped holds, lifecycle workflows with concurrency checks, and evidence**, plus mechanisms covering **search/indexes, queues, exports, test data, backups, and restores**. Data under retention obligations is preserved with proper controls; data with no remaining purpose is safely processed and verified.

**The ultimate goal is neither deleting fastest nor keeping longest**, but **retaining only the exact data needed for the right record types and bases, for the exact approved period, while proving safe processing at the source and all managed copies**.
