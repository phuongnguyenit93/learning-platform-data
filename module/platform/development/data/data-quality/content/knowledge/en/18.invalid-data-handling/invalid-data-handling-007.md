# Fixing Data at the Source and Syncing Downstream Consumers

> **Chapter:** Invalid Data Handling  
> **Module:** DATA_QUALITY  
> **Goal:** Identify the authoritative place to fix data; distinguish source errors, normalization errors, and replica errors; design correction requests with evidence, versioning, approval, and history; emit changes safely via CDC/transactional outbox; ensure consumers apply updates **idempotently**, in order, and reconcilably; practice PostgreSQL, Java 17, data profiling, invalid record handling, and monitoring completeness, validity, accuracy, consistency, uniqueness, and timeliness.

## 1. Scenario: An Order Is Fixed, Yet the Dashboard Is Still Wrong

A sales system has an order `O-2048` belonging to tenant `T1`, source `SALES`. The original source record has:

```text
order_id: O-2048
source_version: 7
amount_minor: 12500000
currency_code: VND
status: CONFIRMED
```

In this example, `amount_minor` is the contract field name storing **whole VND units**, rather than inferring the unit from the field name alone. Trusted sales supporting documents confirm the true value is **1,250,000 VND**, while the source is storing **12,500,000 VND**. This is a verified error that can cause widespread impact:

| System | Which version has been used? | Impact if not fixed through the proper path |
| --- | --- | --- |
| `sales.orders` (authoritative source) | v7 | Root data is wrong and may continue propagating errors. |
| `curated.orders` | v7 | Analytical warehouse stores the old value. |
| Revenue dashboard | Snapshot from v7 | Reports overstated total revenue. |
| Search index / API cache | v7 | Users continue seeing the old number. |
| Commission mart | v7 | May calculate commissions on the wrong value. |
| Accounting system | May already be period-closed | Must not arbitrarily edit/delete posted entries. |

An engineer runs:

```sql
-- Example of a wrong symptom-patching approach: DO NOT use as standard procedure.
UPDATE curated.orders
SET amount_minor = 1250000
WHERE order_id = 'O-2048';
```

Even if this patch temporarily makes the dashboard look better, the bug still remains at the source. The next CDC/rebuild run can bring **12,500,000 VND** back; another tenant might also have `order_id=O-2048`, so a statement missing a namespace risks updating the wrong record.

**Correct goal:** confirm the error and the authoritative place to fix it; record a v7→v8 correction decision with evidence; preserve history; emit the v8 change; allow consumers to apply it only if the key/version match; recompute affected aggregates; and finally reconcile the source against every system that must be synchronized.

### 1.1. "Source Fixed" Does Not Yet Mean "Incident Resolved"

A correction is only complete when all necessary conditions are met:

1. **The authoritative source** reflects the true data or has a valid adjusting entry/event.
2. **Audit records** explain before/after values, evidence, owner, timestamp, policy, and version.
3. **The change is emitted** through a replayable sync path without being lost between the two systems.
4. **Critical consumers have applied the right fix** and updated derived data, caches, and aggregates.
5. **Data and pipeline metrics** are rechecked across the proper scope, not just by looking at one updated row.
6. **Business side effects** that cannot be automatically reversed (e.g., payments, issued documents) are handled separately by their owners.

## 2. Before Fixing: Classify Where the Defect Originated

Not every discrepancy visible on a dashboard requires changing the raw/source record. Fixing in the wrong place can destroy evidence or introduce new errors.

| Incident type | Symptom | Primary fix location | Where recomputation is needed |
| --- | --- | --- | --- |
| **Source recorded wrong facts** | Value in sales system does not match verified documents. | Authoritative source system; if immutable, emit adjustment. | Curated, marts, cache, reports. |
| **Wrong normalization/ETL** | Raw is right, but conversion logic got unit/currency/timezone wrong. | Versioned transform rule/contract/logic. | Outputs produced by the buggy transform. |
| **Wrong JOIN fanout/dedup** | Event count is right, but aggregates multiply rows. | Build/projection pipeline. | Corresponding aggregate tables and consumers. |
| **Target table missing events** | Source is right, outbox emitted, but consumer lagged/lost checkpoint. | Delivery mechanism, inbox, replay/rebuild. | Consumers that fell behind in version. |
| **Reference not ready** | Cannot yet know if record is right/wrong because reference data is not finalized. | Wait for/restore reference, re-evaluate. | DQ results remain U; do not auto-edit records. |
| **Valid business change** | New price took effect on schedule; dashboard used an old baseline. | Metadata/policy and baseline if approved. | Only metrics/alerts using the wrong definition. |
| **Identity assignment error** | Order is right, but linked to the wrong customer/entity. | Identity/link governance system with lineage. | Customer metrics, permissions, marts, cache. |
| **Booked transaction** | Financial document is wrong, but ledger is immutable. | Approved adjusting entry/credit note workflow per regulations. | Period reports and materialized views. |

### 2.1. Data Quality Is More Than "Valid Format"

An order whose `amount_minor` is a valid integer can still be **inaccurate**; an order with a non-null `customer_id` can still be linked to the wrong entity; a source with fresh data can still be missing an entire older partition. A DATA_QUALITY system must distinguish:

- **Completeness:** are expected records, groups, and fields all present?
- **Validity:** do values fall within allowed domains and rules?
- **Accuracy:** does data match reality/authoritative proof?
- **Consistency:** do different representations carry the same meaning and version?
- **Uniqueness:** are there multiple duplicate logical records due to retry/CDC?
- **Timeliness:** did the fix arrive on time and reach all required consumers?

Fixing `O-2048` can improve accuracy at the source while causing **consistency between the source and dashboard to drop temporarily** while waiting for sync. You must track **remediation status stage by stage**, rather than forcing every metric into a single label.

### 2.2. Rules for Determining "Wrong at the Source"

Before touching the source record, verify:

1. **Grain:** is each `order_id` an order, a shipment, or an event? In an event log, multiple events for one order can be valid.
2. **Namespace key:** `tenant_id + source_system + source_record_id`, plus version/business key per contract.
3. **Source owner:** who has authority to confirm this field? Sales, ERP, registry, IoT sensor, or operations?
4. **Proof:** supporting documents, confirmed requests, authoritative references, and effective time.
5. **Semantics:** is `amount_minor` gross or net, and in which currency and unit?
6. **Is the business state finalized:** is updating current state allowed, or is a compensating event mandatory?
7. **Error scope:** one record, a transform version range, or an entire batch?
8. **Affected consumers:** which outputs can be rebuilt, and which have already caused external side effects beyond data?

If evidence is missing, record **`INSUFFICIENT_DATA`** for rules needing proof; never edit just because "the price looks weird."

## 3. Source of Truth: Who Is Allowed to Modify Which Field?

### 3.1. A Field Can Have Many Copies, Not Many Free Writers

Diagram:

```mermaid
flowchart TD
    A["Sales/ERP owner: authoritative order data"] --> B["Versioned source record + correction audit"]
    B --> C["Transaction outbox / CDC"]
    C --> D["Event delivery / schema contract"]
    D --> E["Curated orders projection"]
    D --> F["Search/API cache projection"]
    D --> G["Finance / commission integration"]
    E --> H["Reports and aggregates"]
    E --> I["Data quality reconciliation"]
    F --> I
    G --> I
    H --> I
    I --> J["Incident owner / verified correction status"]
```

**Only the field owner has authority to modify** the authoritative value or emit the appropriate compensating event. Consumers receive events and rebuild projections; they should never echo back an arbitrary edit that alters the source.

Example:

| Field | Assumed authoritative source | What should consumers do? |
| --- | --- | --- |
| `order_amount` | ERP/Sales per business state | Receive source version, reconcile, reflect accurately. |
| `customer_legal_id` | Registry/MDM per scope | Do not auto-fix based on similar-looking names. |
| `shipping_status` | Logistics system per finalized events | Update according to the exact event/version. |
| `normalized_amount_vnd` | Versioned transform + FX policy | Fix transform if conversion is wrong; keep original raw intact. |
| `spend_total_by_day` | Data mart computed from valid orders | Recompute/adjust aggregate when facts change. |

**Field-level ownership matters more than table-name ownership.** A golden record may take the name from registry, the address from delivery, and the account status from ERP. Editing a field at the wrong owner risks getting overwritten when the true source syncs.

### 3.2. Keys and Identity Must Be Stable

If a Sales system and a Finance system both have `order_id='A100'`, they are not automatically the same order. Use the full key:

```text
(tenant_id, source_system, source_record_id)
```

If a source reuses IDs by year/unit, add namespace fields per contract. **Do not use customer name, address, email, or ingest timestamp as a substitute identity key** when they can change.

When the business key itself truly must change, follow a versioned **old key → new key** policy with a `REKEY`/`IDENTITY_CORRECTION` event type, updating FKs/aliases/dedup; never silently create a new order and leave the old order around as a duplicate.

### 3.3. Separate Raw, Current Source State, and Corrected Projection

These three layers do not have to live in the same database:

1. **Raw evidence:** original payloads or raw records retained per policy, with version/hash, preserving lineage.
2. **Source current state:** the current authoritative representation. Some systems permit direct updates with audit; others use event-sourced state.
3. **Materialized projections:** tables serving apps/reports/search, carrying `source_version`/checkpoints to track which version they reflect.

Never treat changing a projection row as proof that raw/source has been fixed. Nor should you alter immutable historical payloads just to make today's report match.

## 4. Fix by UPDATE or by Compensating Event?

### 4.1. Versioned, Audited UPDATE

For **editable current-state tables**, you can perform:

```text
T1/SALES/O-2048 v7 amount = 12,500,000
        |
        | approved correction DEC-0042
        v
T1/SALES/O-2048 v8 amount = 1,250,000
```

You must keep a separate correction record: before/after values, evidence source, approver, reason, old/new versions, and timestamps. Consumers use `v8` to replace the current projection of `v7`. **Never delete `DEC-0042` from history.**

### 4.2. Append-Only / Compensating Entries

For financial ledgers or systems permitting only **immutable events**:

```text
Original booked amount: +12,500,000
Approved reversal:      -12,500,000
Corrected entry:         +1,250,000
Current net effect:       +1,250,000
```

This is an **arithmetic illustration**, not an instruction to generate accounting entries unilaterally. Every domain has its own reversal rules, supporting documents, effective dates, period locks, and approval authorities. A source record may be **impossible or forbidden to UPDATE** even though the data mart needs to display the corrected value.

### 4.3. Backdated Corrections and System Time

Distinguish at least:

- `event_at`: when the actual business event occurred.
- `source_updated_at`: when the source recorded the change.
- `correction_decided_at`: when the correction decision was approved.
- `effective_at`: when the correction takes business effect.
- `published_at`: when the projection/report published the fix.

For example, today you discover that an amount from **days ago** was wrong. Current dashboards can update to the new version; period-closed reports require a **restatement** or an adjustment entry per policy. A single `updated_at` column cannot answer both "what did the system believe on that day?" and "what do we now confirm was true on that day?" When needed, use **bitemporal history** (valid/recorded time) or a replayable ledger + snapshots.

### 4.4. Do Not Auto-Fix Errors Using "Guessed Values"

An algorithm seeing a 12.5 million order as an outlier and dividing by 10 might fix this example right, yet destroy a valid large B2B order. Detectors/heuristics should only generate **candidates**; source correction decisions require strong evidence or an approved, scope-tested, rollback-capable auto-fix policy.

## 5. DQ Outcomes and Correction Actions Are Two Independent Axes

### 5.1. Do Not Conflate Statuses

| Axis | Example values | Meaning |
| --- | --- | --- |
| **Quality outcome** | `PASS`, `FAIL`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE` | Conclusion of **one rule** on data/snapshot. |
| **Correction decision** | `NO_CHANGE`, `APPROVED_CORRECTION`, `PENDING_REVIEW`, `REJECTED_REQUEST` | Should it be fixed and who approved it? |
| **Source mutation** | `NOT_STARTED`, `APPLIED`, `CONFLICT`, `FAILED` | Has the authoritative change committed? |
| **Distribution** | `PENDING`, `PUBLISHED`, `RETRYING`, `DEAD_LETTER` | Has the new version message been emitted? |
| **Consumer application** | `APPLIED`, `DUPLICATE`, `GAP`, `FAILED` | Which exact version has the consumer applied? |
| **Reconciliation** | `MATCH`, `LAGGING`, `MISMATCH`, `UNDETERMINED` | Do source and output match at the checkpoint? |

A job's `execution_status=FAILED` does not automatically prove the data is wrong. `correction_status=APPLIED` at the source does not automatically prove every consumer is synced. `consumer_status=LAGGING` may be permissible contractual latency rather than a timeliness `FAIL` until the SLA is breached.

### 5.2. P/F/U/N/A Matrix Before and After Correction

| Rule | `PASS` | `FAIL` | `INSUFFICIENT_DATA` | `NOT_APPLICABLE` |
| --- | --- | --- | --- | --- |
| `ORDER_AMOUNT_MATCHES_DOCUMENT` | Reconciled accurately against valid documents. | Reconciliation confirms amount is wrong. | Documents insufficient or unapproved. | Event type has no monetary amount per contract. |
| `SOURCE_CURRENT_KEY_UNIQUE` | Each source key has exactly one current row. | Evidenced duplicate current rows. | Unknown grain/key or incomplete source. | Table is not current-state per contract. |
| `CONSUMER_SOURCE_VERSION_SYNC` | Same source version and payload per finalized snapshot. | Past SLA, target still wrong/missing per full snapshot. | Insufficient CDC watermark/inbox or snapshot. | Consumer outside approved distribution scope. |
| `SOURCE_EVENT_DELIVERY_SLA` | Event arrived on time. | Evidence of overdue delivery. | Deadline not reached / expected source unknown. | No publish schedule for this event type. |

**A source fix moves an accuracy rule from FAIL to PASS** only after the reconciliation rule **re-evaluates** against the new document/version. Never mark PASS simply because a ticket status says "resolved."

### 5.3. When Is No Change Needed?

If proof confirms the 12.5 million order is real, the conclusion should be accuracy `PASS` or `VERIFIED_LEGITIMATE_OUTLIER`—**do not** edit it just to make a histogram look smooth. If documents conflict, route to review/quarantine per risk policy and keep `INSUFFICIENT_DATA` rather than issuing an unsubstantiated UPDATE.

## 6. Auditable Correction Request Record

A correction request should include at minimum:

```yaml
correction_request_id: "CR-20261210-0042"
tenant_id: "T1"
source_system: "SALES"
source_record_id: "O-2048"
entity_grain: "ORDER_CURRENT_STATE"
field_path: "amount_minor"
expected_source_version: 7
old_value: 12500000
proposed_value: 1250000
currency_code: "VND"
reason_code: "VERIFIED_AMOUNT_ENTRY_ERROR"
quality_rule_id: "ORDER_AMOUNT_MATCHES_DOCUMENT"
evidence_refs:
  - "approved-order-document-2048-v2"
actor_ref: "sales-data-steward"
approver_ref: "finance-data-owner"
requested_at: "2026-12-10T09:10:00+07:00"
approved_at: "2026-12-10T09:30:00+07:00"
effective_at: "2026-12-09T14:05:00+07:00"
idempotency_key: "T1-SALES-O-2048-CR-0042"
affected_consumers:
  - "curated-orders"
  - "sales-dashboard"
  - "commission-mart"
approval_state: "APPROVED"
```

This is an **example format**. For sensitive data, `evidence_refs` should point to an access-controlled store; never copy raw documents or personal data into public logs.

### 6.1. Pre-Approval Checks

1. Source key has full namespace, and the record and version v7 actually exist.
2. The proposed field falls within the edit authority of the right domain owner.
3. `old_value` matches the value at the version the reviewer saw.
4. `new_value` has evidence and satisfies domain/unit/currency and other hard rules.
5. No conflicting correction is in flight on the same key.
6. Impact plan lists consumers, time range/period, derived facts, caches, and access rights.
7. Decision carries `approval`, `policy_version`, and execution authority.
8. Safe rollback/compensation path and reconciliation method exist.

### 6.2. Preventing Overwrites Under Concurrent Edits

Suppose reviewer A approves v7→v8 changing amount; reviewer B also prepared v7→v8 changing status. If B runs an UPDATE without checking `source_version`, B can overwrite A's data or emit events based on stale state.

Use **optimistic concurrency**:

```text
expected_version = 7
current_version at commit = 8
=> STALE_CORRECTION_PLAN
=> re-review v8 and create a new decision if still needed
```

Never auto-increment the version and apply the old plan without inspecting current data.

## 7. PostgreSQL: Source Table, Correction Ledger, and Transactional Outbox

The following tables are a **standalone educational design** in PostgreSQL. They assume order current-state allows amount edits after approval and changes emit a **full-state after-image** to consumers. Do not run directly on production without authorization/contracts, migrations, retention, and a rollback plan.

### 7.1. Per-Record Versioned Current State

```sql
CREATE SCHEMA IF NOT EXISTS dq_fix;

CREATE TABLE dq_fix.source_orders (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL
        CHECK (source_version >= 1),
    amount_minor bigint NOT NULL,
    currency_code text NOT NULL,
    order_state text NOT NULL,
    updated_at timestamptz NOT NULL,
    last_correction_id uuid,
    PRIMARY KEY (tenant_id, source_system, source_record_id)
);
```

In production, this table is only a **current source model**: your source system may have its own schema. You still need immutable raw snapshots/source events in the appropriate store; a current table does not replace audit history.

**The `source_version` column increments whenever any consumer-visible change commits.** It is not the system clock, nor should it be derived from `updated_at` (timestamps can collide or have timezone issues).

### 7.2. Correction Ledger with Evidence and Idempotency Key

```sql
CREATE TABLE dq_fix.correction_ledger (
    correction_id uuid PRIMARY KEY,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    idempotency_key text NOT NULL,
    before_version bigint NOT NULL,
    after_version bigint NOT NULL,
    before_amount_minor bigint NOT NULL,
    after_amount_minor bigint NOT NULL,
    currency_code text NOT NULL,
    reason_code text NOT NULL,
    evidence_ref text NOT NULL,
    actor_ref text NOT NULL,
    approver_ref text NOT NULL,
    decided_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL,
    effective_at timestamptz NOT NULL,
    UNIQUE (tenant_id, idempotency_key),
    UNIQUE (
        tenant_id, source_system, source_record_id, after_version
    ),
    FOREIGN KEY (tenant_id, source_system, source_record_id)
        REFERENCES dq_fix.source_orders(
            tenant_id, source_system, source_record_id
        ),
    CHECK (after_version = before_version + 1),
    CHECK (before_amount_minor <> after_amount_minor)
);
```

`correction_ledger` holds **immutable correction decisions**, not an "error log" to delete once done. This example stores only amount; in practice you also need `field_path`, schema-versioned JSON before/after data or detail tables, approved policy, risk tier, and impact scope. Avoid storing sensitive proof directly when an access-controlled reference suffices.

Additions needed for production:

- **Append-only** write permissions, triggers/roles prohibiting unauthorized UPDATE/DELETE, policy-compliant backup/retention; the DDL above does **not** make the ledger immutable on its own.
- Verify idempotency payload: the same `idempotency_key` must mean the **exact same request**, not just "any prior request" from that tenant.
- Prove `approver_ref` actually holds authority; do not trust a string simply because it is non-empty.
- If a fix adds evidence without changing values, use a **separate verification/annotation event** rather than faking an amount change.
- Backdated effective values require bitemporal/restatement mechanisms; the current table here only describes post-commit state.

### 7.3. Outbox in the Same Database as the Source

```sql
CREATE TABLE dq_fix.outbox (
    event_id uuid PRIMARY KEY,
    correction_id uuid NOT NULL UNIQUE
        REFERENCES dq_fix.correction_ledger(correction_id),
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL,
    event_type text NOT NULL
        CHECK (event_type IN ('ORDER_CORRECTED')),
    payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    dispatched_at timestamptz,
    dispatch_attempts integer NOT NULL DEFAULT 0,
    UNIQUE (
        tenant_id, source_system, source_record_id, source_version
    )
);
```

**Purpose of the outbox:** if the source UPDATE and event INSERT succeed in the same transaction, **both exist**. A relay can publish the event from the outbox after commit; if the relay crashes, the event stays there for retry. Never call a message broker inside a transaction and assume "sent successfully" if the database might roll back afterward.

An outbox **does not guarantee consumers see an event only once**: a relay can publish and crash before writing `dispatched_at`, causing redelivery. Consumers need an inbox/dedup and safe duplicate handling.

### 7.4. Version-Checked Source Correction Transaction

This example uses **bind parameters** `:tenant_id`, `:source_record_id`, `:expected_version`, etc. passed by the application via a prepared statement. This is a **transaction skeleton requiring row-count checks in the application/stored procedure**, not a script to run verbatim with placeholders.

```sql
BEGIN;

-- (1) Lock the exact source record inside the same transaction.
SELECT
    source_version, amount_minor, currency_code, order_state
FROM dq_fix.source_orders
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND source_record_id = :source_record_id
FOR UPDATE;

-- Application verifies:
-- * Exactly one row exists.
-- * If idempotency_key already exists in correction_ledger:
--   verify identical payload and return ALREADY_APPLIED without further edits.
-- * source_version = :expected_version.
-- * amount_minor = :expected_old_amount.
-- * Currency/type/scope/evidence/approval/rights are valid.
-- If any condition fails: ROLLBACK.

-- (2) Compare-and-swap, still guarding version defensively.
UPDATE dq_fix.source_orders
SET amount_minor = :corrected_amount,
    source_version = source_version + 1,
    updated_at = :recorded_at,
    last_correction_id = :correction_id
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND source_record_id = :source_record_id
  AND source_version = :expected_version
  AND amount_minor = :expected_old_amount
RETURNING source_version, amount_minor, currency_code;

-- Application MUST confirm UPDATE affected exactly 1 row, then verify
-- source_version = expected_version + 1.
-- Otherwise: ROLLBACK, do not write ledger/outbox.

-- (3) Write immutable decision history after commit.
INSERT INTO dq_fix.correction_ledger (
    correction_id, tenant_id, source_system, source_record_id,
    idempotency_key, before_version, after_version,
    before_amount_minor, after_amount_minor, currency_code,
    reason_code, evidence_ref, actor_ref, approver_ref,
    decided_at, recorded_at, effective_at
) VALUES (
    :correction_id, :tenant_id, :source_system, :source_record_id,
    :idempotency_key, :expected_version, :expected_version + 1,
    :expected_old_amount, :corrected_amount, :currency_code,
    :reason_code, :evidence_ref, :actor_ref, :approver_ref,
    :decided_at, :recorded_at, :effective_at
);

-- (4) Emit full-state after-image with the new source_version.
INSERT INTO dq_fix.outbox (
    event_id, correction_id, tenant_id, source_system,
    source_record_id, source_version, event_type, payload
) VALUES (
    :event_id, :correction_id, :tenant_id, :source_system,
    :source_record_id, :expected_version + 1,
    'ORDER_CORRECTED',
    jsonb_build_object(
        'event_schema_version', 1,
        'tenant_id', :tenant_id,
        'source_system', :source_system,
        'source_record_id', :source_record_id,
        'source_version', :expected_version + 1,
        'amount_minor', :corrected_amount,
        'currency_code', :currency_code,
        'order_state', :order_state,
        'correction_id', :correction_id,
        'effective_at', :effective_at
    )
);

COMMIT;
```

**Read carefully:** `COMMIT` may only execute after the assertions in steps (1)–(2). The statements in the code block rely on **application-checked preconditions** and contain no automatic abort before COMMIT; copying the whole block without those checks is **unsafe**. A production implementation should wrap preconditions in a stored procedure or transaction coordinator that enforces row counts, permissions, validation, and exception handling.

### 7.5. Idempotency When a Request Is Retried

A request may be resent due to an HTTP timeout even after the transaction committed. Safe workflow:

1. Lock the source row and look up the ledger by `(tenant_id,idempotency_key)`.
2. If found, compare **source key, field, old/new value, expected version, evidence/payload digest**; if identical and committed → return `ALREADY_APPLIED` with `after_version`. If different → `IDEMPOTENCY_CONFLICT`, do not apply again.
3. If not found, verify source version and approval, then execute the transaction.
4. Unique constraints also protect under races; on a unique violation, roll back and read the committed ledger to classify.

Never treat `source_version=8` alone as proof that request `CR-0042` was applied: v8 might have come from a different request.

### 7.6. Why Not UPDATE the Source and Send HTTP Outside One Transaction?

```text
UPDATE source -> COMMIT -> process dies -> HTTP not sent
```

Source is right, yet consumers never hear of the change. Conversely:

```text
HTTP sent -> consumer applied -> source transaction ROLLBACK
```

Consumers hold a change the source never committed. **Transactional outbox** resolves the single-database boundary: updating authoritative state + outbox is atomic; relay and consumers handle **at-least-once** delivery with idempotency and reconciliation.

## 8. Choosing a Distribution Mechanism: CDC, Outbox, and Batch Rebuild

| Mechanism | Suitable when | What must be guarded |
| --- | --- | --- |
| **CDC from database log** | You want to sync inserts/updates/deletes from the source. | Retain logs, schema evolution, snapshot consistency, source offsets. |
| **Transactional outbox** | You want domain events with controlled payload/semantics. | Same-transaction writes, relay retry, per-key ordering, event schema version. |
| **Scheduled snapshot/diff** | Consumers do not need real-time sync and can load periodic snapshots. | Snapshot version, watermark, manifest, and dedup/change detection. |
| **Full rebuild** | Materialized view drifted heavily or lost the event stream. | Consistent checkpoint, idempotent cutover, and pre-serve reconciliation. |
| **Compensating event** | Business event already caused effects that cannot be simply UPDATEd. | Approval authority, traceability, accounting/legal compliance, downstream adjustments. |

### 8.1. CDC Delivers Changes, Not Automated Truth Verification

CDC can deliver duplicates or late events; an `UPDATE` event is not necessarily a **valid correction**—it may just be a normal status update. Consumers must not assume "every update is an error fix." When business auditing is needed, attach `correction_id`/decision evidence from the source ledger.

### 8.2. What Should an Outbox Event Carry?

```json
{
  "event_id": "c0ffee00-0000-4000-8000-000000000042",
  "event_schema_version": 1,
  "event_type": "ORDER_CORRECTED",
  "tenant_id": "T1",
  "source_system": "SALES",
  "source_record_id": "O-2048",
  "source_version": 8,
  "correction_id": "c0ffee00-0000-4000-8000-000000000043",
  "after": {
    "amount_minor": 1250000,
    "currency_code": "VND",
    "order_state": "CONFIRMED"
  },
  "source_recorded_at": "2026-12-10T09:31:00+07:00",
  "effective_at": "2026-12-09T14:05:00+07:00"
}
```

These UUIDs are **syntax illustrations**, not linked to any real system. The payload above is the **full after-image of the fields consumers need to build their projection**. If a consumer needs additional fields, the event contract must include them or require fetching an authoritative snapshot by version.

**Do not infer that an event containing only `amount_minor` represents full state.** If the payload is a delta, all steps must be applied in strict order with version-gap checks; one missing delta corrupts subsequent totals.

### 8.3. Version and Event ID Solve Two Different Questions

- `event_id`: has this event delivery already been processed at a consumer? Used for inbox dedup.
- `source_version`: what version is the logical source record's state currently at? Used to compare order and prevent old events from overwriting new ones.
- `correction_id`: which business decision produced the fix? Used for audit/lineage.
- `event_schema_version`: does the consumer know how to parse the payload?
- `source_updated_at` and `effective_at`: recorded/business timestamps; they do not replace sequence/version.

**Versions must be compared within the same key namespace.** Never compare v8 of `T1/SALES/O-2048` against v8 of `T2/SALES/O-2048` or v8 of another table as if they belonged to the same sequence.

### 8.4. Ordering: Under What Conditions Can Full State Skip Intermediate Versions?

If each event carries the **full authoritative after-image** and a consumer only maintains a **current-state projection**, v10 arriving before v8/v9 may allow jumping directly to v10 **when policy permits** and the payload is complete. Older events arriving later must be ignored and never overwrite.

However, if a consumer must **compute per-event effects** (summing money, sending notifications, audit ledgers, behavioral analytics), skipping v8/v9 is forbidden. Whenever `source_version > last_applied_version+1`, transition to `GAP/RECONCILE` or rebuild from a consistent snapshot/ledger.

In the Java and SQL examples below, we choose **strict sequential mode** to easily detect lost events; this is an example policy, not mandatory for every projection.

## 9. PostgreSQL: Consumer Inbox, Projection, and Version Checking

### 9.1. Consumer Current-State Table

A consumer in another database maintains these tables:

```sql
CREATE SCHEMA IF NOT EXISTS dq_consumer;

CREATE TABLE dq_consumer.orders_projection (
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL CHECK (source_version >= 1),
    amount_minor bigint NOT NULL,
    currency_code text NOT NULL,
    order_state text NOT NULL,
    payload_hash text NOT NULL,
    applied_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, source_system, source_record_id)
);

CREATE TABLE dq_consumer.inbox (
    consumer_name text NOT NULL,
    event_id uuid NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    source_version bigint NOT NULL,
    payload_hash text NOT NULL,
    processed_at timestamptz NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

`payload_hash` must be computed over a **versioned canonical representation**, not raw JSON strings dependent on key order or whitespace. Choose one canonicalization method and store `hash_algorithm/hash_schema_version` in real contracts so hash comparisons remain meaningful.

### 9.2. Two Successful Processing Outcomes

**True duplicate:** the consumer has already applied that exact `event_id`; verify matching inbox payload/hash and return `ALREADY_PROCESSED` without running side effects a second time.

**Valid new event:** key matches tenant/source, schema is supported, and `source_version` is the expected next version; upsert the projection **and** insert into the inbox within the **same consumer transaction**.

If the same `event_id` arrives with a different payload hash → **ID_COLLISION_OR_PAYLOAD_CONFLICT**, do not silently "dedup." If the same `source_version` arrives with different content → **VERSION_CONFLICT**, do not arbitrarily pick whichever arrived later.

### 9.3. Conditional Strict Sequential Upsert

Suppose the consumer has projection v7 and receives event v8. Inside a transaction on the **consumer DB**, after verifying the inbox does not have the event, state/schema/tenant are valid, and the event is allowed:

```sql
BEGIN;

-- If inbox already has event_id: verify payload hash and return
-- ALREADY_PROCESSED. Otherwise: inspect current projection
-- and version before applying.

SELECT source_version, payload_hash
FROM dq_consumer.orders_projection
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND source_record_id = :source_record_id
FOR UPDATE;

-- Application/stored procedure verifies:
-- * current version = :incoming_version - 1.
-- * If current = incoming and hashes match: equivalent duplicate.
-- * If current > incoming: stale event, DO NOT overwrite backward.
-- * If current < incoming - 1: GAP -> do not ack event.
-- * If current row is missing: require bootstrap/snapshot
--   or handle initial insert per separate policy.

UPDATE dq_consumer.orders_projection
SET source_version = :incoming_version,
    amount_minor = :amount_minor,
    currency_code = :currency_code,
    order_state = :order_state,
    payload_hash = :payload_hash,
    applied_at = :applied_at
WHERE tenant_id = :tenant_id
  AND source_system = :source_system
  AND source_record_id = :source_record_id
  AND source_version = :incoming_version - 1
RETURNING source_version;

-- Must verify exactly 1 row updated before writing inbox.
-- Otherwise: ROLLBACK and reclassify state.

INSERT INTO dq_consumer.inbox (
    consumer_name, event_id, tenant_id,
    source_system, source_record_id, source_version,
    payload_hash, processed_at
) VALUES (
    :consumer_name, :event_id, :tenant_id,
    :source_system, :source_record_id, :incoming_version,
    :payload_hash, :applied_at
);

COMMIT;
```

**This is a transaction skeleton with application-side assertions**, not a script safe to run while ignoring the comments. In production, use a handler/stored procedure that rolls back if preconditions fail. When `UPDATE` and inbox commit together, relay retries will see the event as already processed. If the broker acks after DB commit, redelivery may occur without changing data twice.

### 9.4. Consumer Receives Event v9 Before v8

```text
Current projection: version 7
Incoming event:     version 9
Expected strict:    version 8

Outcome: GAP_RECONCILE
Action: retry/replay v8, or rebuild from a checkpointed snapshot
Do not: silently write version 9 if consumer needs every delta
```

Some full-state projections may skip v8 under a `latest-state-wins` policy, but **do not use the same logic** for systems requiring every entry/signal. Define the contract and verify the corresponding preconditions.

### 9.5. Conditions for Republishing Aggregates

A consumer may update `orders_projection` to v8 while `daily_revenue` still relies on v7. Then the order projection is right while the dashboard stays wrong. You must handle **derived data**:

- Recompute the appropriate `event_at`/business effective-date partition.
- Or create an adjustment `delta = corrected_amount - old_amount` **once**, keyed by event ID/idempotency key; never add it again on retry.
- Record `aggregate_version`, source checkpoint, and reconciliation counts/totals.
- Publish reports only when inputs and policy gates pass; if a period was already published, record a correction/restatement.

For summation, the v7→v8 delta in our example is:

```text
1,250,000 - 12,500,000 = -11,250,000 VND
```

That is an **analytical delta for recomputing metrics**, not automatic proof that a `-11,250,000` accounting entry has been approved.

## 10. PostgreSQL: Reconciling Source and Projection After Correction

### 10.1. Compare Same Keys and Snapshots, Not Just Row Counts

Suppose `dq_fix.source_orders` and `dq_consumer.orders_projection` are accessible in the same analytics environment or materialized at snapshots with clear metadata. If they live in separate DBs, export **two checkpointed snapshots** into a controlled zone before joining; the SQL below illustrates the comparison logic.

```sql
WITH source_state AS (
    SELECT
        tenant_id, source_system, source_record_id,
        source_version, amount_minor,
        currency_code, order_state
    FROM dq_fix.source_orders
    WHERE tenant_id = :tenant_id
),
target_state AS (
    SELECT
        tenant_id, source_system, source_record_id,
        source_version, amount_minor,
        currency_code, order_state
    FROM dq_consumer.orders_projection
    WHERE tenant_id = :tenant_id
),
comparison AS (
    SELECT
        COALESCE(s.tenant_id, t.tenant_id) AS tenant_id,
        COALESCE(s.source_system, t.source_system)
            AS source_system,
        COALESCE(s.source_record_id, t.source_record_id)
            AS source_record_id,
        s.source_version AS expected_version,
        t.source_version AS observed_version,
        CASE
            WHEN s.source_record_id IS NULL THEN 'TARGET_ONLY'
            WHEN t.source_record_id IS NULL THEN 'SOURCE_ONLY'
            WHEN t.source_version < s.source_version
                THEN 'TARGET_BEHIND'
            WHEN t.source_version > s.source_version
                THEN 'TARGET_AHEAD_INVESTIGATE'
            WHEN t.amount_minor IS DISTINCT FROM s.amount_minor
              OR t.currency_code IS DISTINCT FROM s.currency_code
              OR t.order_state IS DISTINCT FROM s.order_state
                THEN 'PAYLOAD_MISMATCH_SAME_VERSION'
            ELSE 'MATCH'
        END AS reconcile_state
    FROM source_state AS s
    FULL OUTER JOIN target_state AS t
      ON t.tenant_id = s.tenant_id
     AND t.source_system = s.source_system
     AND t.source_record_id = s.source_record_id
)
SELECT
    tenant_id, source_system, source_record_id,
    expected_version, observed_version, reconcile_state
FROM comparison
ORDER BY reconcile_state, source_system, source_record_id;
```

**Do not conclude `SOURCE_ONLY` or `TARGET_BEHIND` is an SLA breach** before the outbox event has reached its deadline or while the target snapshot holds an older checkpoint. Always check `source_snapshot_version`, `target_applied_checkpoint`, and `expected_by`; synchronization is evaluated at a consistent-as-of cut.

### 10.2. Summarize Mismatch Counts by State

```sql
WITH per_key AS (
    -- Uses CTE 'comparison' from section 10.1 query
    SELECT reconcile_state
    FROM comparison
)
SELECT
    reconcile_state,
    COUNT(*) AS logical_record_keys
FROM per_key
GROUP BY reconcile_state
ORDER BY reconcile_state;
```

This is the **trailing segment of the same WITH chain**, not a standalone query: the `comparison` CTE must be defined in the same SQL statement as in section 10.1. Never run `COUNT(*)` on the outbox table and call it the number of logical records; one record can have multiple correction events.

### 10.3. Comparing Version Alone Is Not Enough

If both tables show `source_version=8`, yet one stores `amount_minor=1250000` and the other still stores `12500000`, that is **PAYLOAD_MISMATCH_SAME_VERSION**—indicating a suspected consumer/parsing bug, contract issue, or out-of-band data modification.

A consumer receiving full after-images can compare fields defined in the event contract; consumer-internal fields like `consumer_cache_timestamp` do not need to match the source. To compare transformed values, apply a **deterministic rule** such as:

```text
target_amount_vnd = normalize(
    source.amount,
    source.currency,
    approved_rate_set_version
)
```

Never compare raw USD directly against normalized VND and trigger a false semantic `FAIL`.

### 10.4. Count Reconciliation Also Needs an Expected Manifest

If both source and target are **completely missing an entire source**, they can reconcile to 100% `MATCH` with each other and still lack data. You need an independent manifest/expected source ledger:

```text
expected_sources_by_day
expected_event_ids / source snapshot checkpoints
expected_partitions
expected_record_counts by grain
source_watermark / target_applied_checkpoint
```

**Consistency between two replicas does not prove completeness against the real world.** Nor does a successfully synced correction guarantee accuracy if the original supporting proof was wrong.

## 11. Java 17: Pre-Apply State Check for Correction Events

The Java 17 snippet below is a **pure planner**—no database calls, no broker sends, and no side effects. It assumes each event carries a **full-state after-image**, while the consumer selects **strict sequential versioning** to ensure no version gaps occur. The executor must lock/compare-and-swap state and write the inbox atomically as in section 9.

```java
import java.util.Objects;
import java.util.UUID;

public final class CorrectionEventPlanner {
    public enum Decision {
        APPLY_NEXT_VERSION,
        ALREADY_PROCESSED,
        ALREADY_EQUIVALENT_STATE,
        IGNORE_STALE,
        GAP_REQUIRES_REPLAY,
        SAME_VERSION_CONFLICT,
        INBOX_EVENT_CONFLICT,
        BOOTSTRAP_REQUIRED,
        INVALID_EVENT
    }

    public record SourceKey(
        String tenantId,
        String sourceSystem,
        String sourceRecordId
    ) {}

    public record CorrectionEvent(
        UUID eventId,
        SourceKey key,
        long sourceVersion,
        int eventSchemaVersion,
        String eventType,
        long amountMinor,
        String currencyCode,
        String orderState,
        String payloadHash
    ) {}

    public record CurrentProjection(
        SourceKey key,
        long lastAppliedVersion,
        String lastPayloadHash
    ) {}

    public record InboxReceipt(
        UUID eventId,
        SourceKey key,
        long sourceVersion,
        String payloadHash
    ) {}

    public record Plan(
        Decision decision,
        String reasonCode,
        long expectedCurrentVersion
    ) {
        public boolean shouldApply() {
            return decision == Decision.APPLY_NEXT_VERSION;
        }
    }

    public static Plan plan(
        CorrectionEvent event,
        CurrentProjection projection,
        InboxReceipt knownInboxReceipt
    ) {
        if (!validEvent(event)) {
            return outcome(
                Decision.INVALID_EVENT, "INVALID_EVENT_CONTRACT", -1
            );
        }

        // Event ID is the delivery/processing identity, independent of
        // source version. Same ID with different payload must raise an error.
        if (knownInboxReceipt != null) {
            if (Objects.equals(
                    event.eventId(),
                    knownInboxReceipt.eventId())
                    && Objects.equals(
                        event.key(), knownInboxReceipt.key())
                    && event.sourceVersion()
                        == knownInboxReceipt.sourceVersion()
                    && Objects.equals(
                        event.payloadHash(),
                        knownInboxReceipt.payloadHash())) {
                return outcome(
                    Decision.ALREADY_PROCESSED,
                    "IDENTICAL_EVENT_ALREADY_ACKED",
                    projection == null
                        ? -1 : projection.lastAppliedVersion()
                );
            }
            return outcome(
                Decision.INBOX_EVENT_CONFLICT,
                "SAME_EVENT_ID_HAS_DIFFERENT_CONTENT",
                projection == null
                    ? -1 : projection.lastAppliedVersion()
            );
        }

        if (projection == null) {
            return outcome(
                Decision.BOOTSTRAP_REQUIRED,
                "NO_CURRENT_PROJECTION_FOR_CORRECTION",
                -1
            );
        }

        if (!Objects.equals(event.key(), projection.key())
                || projection.lastAppliedVersion() <= 0
                || blank(projection.lastPayloadHash())) {
            return outcome(
                Decision.INVALID_EVENT,
                "PROJECTION_CONTEXT_INVALID",
                projection.lastAppliedVersion()
            );
        }

        long incoming = event.sourceVersion();
        long current = projection.lastAppliedVersion();

        if (incoming < current) {
            return outcome(
                Decision.IGNORE_STALE,
                "OLDER_SOURCE_VERSION",
                current
            );
        }

        if (incoming == current) {
            if (Objects.equals(
                    event.payloadHash(),
                    projection.lastPayloadHash())) {
                return outcome(
                    Decision.ALREADY_EQUIVALENT_STATE,
                    "SAME_VERSION_AND_CANONICAL_HASH",
                    current
                );
            }
            return outcome(
                Decision.SAME_VERSION_CONFLICT,
                "SAME_VERSION_DIFFERENT_PAYLOAD",
                current
            );
        }

        // If current == Long.MAX_VALUE, version cannot advance further.
        // Version policy must handle this boundary.
        if (current == Long.MAX_VALUE) {
            return outcome(
                Decision.INVALID_EVENT,
                "SOURCE_VERSION_EXHAUSTED",
                current
            );
        }

        if (incoming == current + 1) {
            return outcome(
                Decision.APPLY_NEXT_VERSION,
                "SEQUENTIAL_FULL_STATE_EVENT",
                current
            );
        }
        return outcome(
            Decision.GAP_REQUIRES_REPLAY,
            "MISSING_INTERMEDIATE_SOURCE_VERSION",
            current
        );
    }

    private static boolean validEvent(CorrectionEvent e) {
        return e != null
            && e.eventId() != null
            && e.key() != null
            && !blank(e.key().tenantId())
            && !blank(e.key().sourceSystem())
            && !blank(e.key().sourceRecordId())
            && e.sourceVersion() > 0
            && e.eventSchemaVersion() == 1
            && "ORDER_CORRECTED".equals(e.eventType())
            && !blank(e.currencyCode())
            && !blank(e.orderState())
            && !blank(e.payloadHash());
    }

    private static Plan outcome(
        Decision decision, String reason, long version
    ) {
        return new Plan(decision, reason, version);
    }

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }
}
```

### 11.1. Preconditions the Caller Must Guarantee

- `knownInboxReceipt` must come from looking up **the exact `eventId` of the event under evaluation**, not an arbitrary receipt. If a record with a different ID is passed, the code classifies a conflict; production should query by the inbox primary key.
- `payloadHash` must be computed from a canonical full-state payload under the same schema version, not just a hash of name or amount.
- `SourceKey` must carry authorized tenant/source values per contract; the code checks non-blank strings only and **does not authenticate access permissions**.
- Event schema version may evolve beyond 1 in the future; production should use a backward-compatible schema registry/decoder rather than changing payload shapes ad hoc.
- A negative amount can be a valid refund; the planner does not reject negatives on its own. Validity rules conditioned on `event_type`/contract must run upstream.
- `shouldApply()=true` **is not yet a committed change**; the executor must update projection and inbox in the **same transaction**, rechecking version under lock to avoid races.
- `ALREADY_EQUIVALENT_STATE` (same version/hash but new event ID) requires checking replay/duplicate policy: do not trigger side effects twice; you may record a verified audit receipt if the contract allows.
- For full-state current projections, you could pick a "skip gap and take latest version" policy. This planner **deliberately avoids that** because it assumes consumers must detect every missing version.

### 11.2. Required Test Matrix

| Current | Event | Inbox | Expected outcome |
| --- | --- | --- | --- |
| v7/hashA | v8/hashB, new event | None | `APPLY_NEXT_VERSION`. |
| v8/hashB | v8/hashB | Same ID/version/hash | `ALREADY_PROCESSED`. |
| v8/hashB | v8/hashB, different event ID | None | `ALREADY_EQUIVALENT_STATE`, no recomputed side effects. |
| v8/hashB | v8/hashX | None | `SAME_VERSION_CONFLICT`. |
| v8/hashB | v7/hashA | None | `IGNORE_STALE`. |
| v7/hashA | v9/hashC | None | `GAP_REQUIRES_REPLAY`. |
| No projection yet | Correction v8 | None | `BOOTSTRAP_REQUIRED`. |
| v7/hashA | Seen event ID but different payload | ID conflict present | `INBOX_EVENT_CONFLICT`. |
| v7/hashA | Wrong schema version or empty tenant | None | `INVALID_EVENT`. |

**Keep the exact same `(tenant,source,id)` key** in tests. If two tenants share `O-2048` and code joins on `order_id` alone, you risk cross-tenant data leakage or corruption.

### 11.3. Never Let Retries Double-Count Total Revenue

If a consumer receives event v8 twice, updating the **current projection** from v7→v8 happens only once. If downstream applies `delta=-11,250,000` instead of recomputing from a snapshot, the consumer must record an idempotency key in the same transaction as the adjustment rather than merely noting that the source version arrived.

## 12. Snapshots, Backfill, and Recovery When Event Streams Are Lost

### 12.1. When Is a Rebuild Necessary?

- Consumer lost too many events beyond broker retention.
- An old transform version corrupted multiple partitions.
- Projection/lookup structure is corrupted or `last_source_version` can no longer be trusted.
- A schema change prevents older events from being decoded by the current decoder.
- An identity/rekey incident requires rebuilding many links and aggregates.
- Adjustment history needs replay during restatement of finalized reports.

**A rebuild is not `DELETE all then unversioned INSERT`.** Doing so leaves consumers seeing empty tables, creates data gaps mid-rebuild, and loses concurrent events.

### 12.2. Snapshot + CDC Checkpoint

A safe strategy:

1. **Pin a source snapshot** at a consistent position `S` (LSN/offset or CDC-compatible snapshot ID).
2. Load the snapshot into a **staging projection** with `snapshot_version`/manifest instead of overwriting live immediately.
3. Reconcile grain, row counts, business keys, payload hashes/rules, and snapshot completeness.
4. Replay changes **after S** into staging in order with idempotency.
5. Wait for staging to catch up to the publish checkpoint.
6. Cut routes/aliases over to the new projection **atomically using your system's mechanism**, keeping rollback/dual-read where appropriate.
7. Verify target consumers' applied checkpoints, reports, and derived tables.

### 12.3. Races Between Snapshot and CDC

If you take a snapshot at t1 yet start CDC at t2>t1, you can **lose changes between t1 and t2**. If you start CDC before t1 without dedup, you can apply changes twice. You need a **consistent start position** defined by the CDC/database engine and verified via offsets/watermarks—never guess using machine timestamps.

### 12.4. Late, Duplicate, and Out-of-Order Events

| Situation | Possible consequence | Response rule |
| --- | --- | --- |
| Event v7 arrives after v8 | Overwrites newer fix with old amount. | Version guard, ignore stale, log. |
| v9 arrives before v8 | Misses applying a delta/event. | Gap detection, replay/rebuild, or clear full-state policy. |
| Same event ID sent twice | Adds delta or notifies twice. | Inbox idempotency + transactional side effects. |
| Malformed schema payload | Misreads unit/field. | Schema registry, reject/route DLQ, versioned backfill. |
| Producer lacks outbox/CDC | Source fixed, target unaware. | Source audit/manifest reconciliation and redesign propagation. |
| Consumer keeps failing | Checkpoint stalls, backlog grows. | Retry backoff, owner, re-drivable dead-letter, SLA alerts. |

**A DLQ does not mean "resolved."** Every event in dead-letter storage needs an owner, reason, origin, retry capability, and impacted checkpoint/record count. Never ack or drop audit records just to empty a queue.

### 12.5. Idempotent Replay Is Not Business Compensation

Replaying already-applied events may be safe for projections; replaying actions that **send emails, charge money, issue invoices, or call external APIs** requires separate idempotency and/or business compensation workflows. Never send duplicate customer notifications just because an orders table was rebuilt.

## 13. Hard Edge Cases in Source Remediation

### 13.1. Multiple Sources All Claim to Be Right

Sales records amount A, Finance records B, and document C has not been reconciled; there is no clear field owner. This is **conflicting evidence**, not an excuse to pick whichever source arrived last.

Approach:

1. Define a trust hierarchy by **field + tenant + effective time**.
2. Reconcile versioned sources and supporting documents.
3. Separate sources carrying **raw values**, sources stating **business truth**, and systems computing derived metrics.
4. Until evidence suffices, mark `INSUFFICIENT_DATA` and route to review rather than overwriting automatically.
5. Once verified, record the correction/compensation at the **authoritative owner**, then update mappings/consumers and proof.

### 13.2. Immutable Sources and Legal Obligations

For payments, invoices, accounting, or official records, finalized data may need to remain historically intact. **Never arbitrarily UPDATE/DELETE** just to make reports match. You need approved adjusting/reversal events, proper accounting periods/effective dates, and business accountability under applicable regulations.

If a report was already published, you may need a **restatement** or variance report instead of silently refreshing a table with no explanation.

### 13.3. Fixing Wrong Identity Keys

For example, a source previously recorded `customer_id=C-10`, but evidence confirms `C-20`. Updating one column at the source can affect:

- Foreign keys, customer orders, account history.
- Access permissions and isolation: users of C-10 may have seen C-20's data.
- Spend aggregates, features, search indices, and joins.
- Caches and old aliases.

This is a high-risk incident requiring an identity owner, before/after lineage, cross-tenant checks, consumer inventory, versioned corrections, and permission review. **Never reassign historical facts to someone else** if they were actually two distinct events/customers.

### 13.4. Deletion/Masking and Privacy

A personal data erasure request is not like fixing an amount. It may require **delete/tombstone propagation**, retention limits, and scoped scrubbing across replicas, backups, search caches, and logs per policy/regulation. Never copy PII from the source into uncontrolled audit logs; when correction proof must remain, consider encryption, tokenization, evidence references, and bounded retention.

Consumers must never "resurrect" deleted data by replaying old snapshots. Tombstones need version/ordering policies and downstream erasure verification. Yet do not destroy ledgers subject to legal retention without explicit policy approval.

### 13.5. Late-Arriving Data That Is Not Wrong

A delivery event occurring yesterday that arrives today is a **late arrival**, not a "wrong source." If `event_at` is right and ingest lagged over the network, handle timeliness/backfill rather than rewriting `event_at=NOW()` to hide latency. Daily business-date aggregates may need yesterday's partition recomputed and reports flagged as restated.

### 13.6. Source Fixed Right, Transform Still Wrong

Suppose v8 amount is right at Sales, yet the curated transform still multiplies by 10. Repeating a v9 correction at the source **will not fix the root cause**; fix the transform, bump `transformation_version`, backfill the right scope, and reconcile. A system can have **both a source correction and a transform fix**, but both must be tracked independently.

### 13.7. Conditional Quarantine and Replay

While the source awaits correction, confirmed `FAIL` records can be quarantined in curated layers per risk policy while keeping raw intact for investigation. After the fix:

- Reconcile source version/evidence.
- Revalidate records against the necessary quality rules.
- Replay events/records with idempotent keys and new versions.
- Check aggregate/consumer checkpoints.
- Close the quarantine case with a **new resolution decision**, preserving the old trail.

**Quarantine does not mean fixed**; release occurs only when specific destination conditions pass checks.

## 14. Measuring Sync Latency and Confirming Completion

### 14.1. Do Not Measure Only How Many Messages the Relay Sent

A 100% broker publish rate does not prove consumers applied the right content. A correction traverses a chain:

```text
source_transaction_committed
    -> outbox_ready
    -> event_dispatched
    -> consumer_inbox_received
    -> projection_applied
    -> derived_aggregate_rebuilt
    -> downstream_reconciled
    -> incident_resolved
```

Each stage needs `event_id/source_version`, status, timestamp, and checkpoint to diagnose lag. If an event was dispatched with no consumer checkpoint yet, never call it "successfully synced" solely from `dispatched_at`.

### 14.2. Latency vs. Freshness

| Metric | Formula/unit | Note |
| --- | --- | --- |
| `source_to_dispatch_latency` | `dispatched_at - source_recorded_at` (seconds). | Clocks/source timestamps must be reliable. |
| `dispatch_to_apply_latency` | `consumer_applied_at - dispatched_at`. | Separate queue lag from retry/backoff. |
| `source_to_reconciled_latency` | `reconciled_at - source_recorded_at`. | Reflects end-to-end better than publish latency. |
| `pending_corrections` | Count of decisions not yet meeting close criteria. | One decision may span multiple consumers. |
| `consumer_version_lag` | `source_version - applied_source_version` per key. | Compare versions only within namespace; version lag is not seconds. |
| `reconciliation_match_share` | Logical MATCH keys / keys requiring reconciliation. | Denominator must come from scope/manifest, not only intersecting keys. |
| `correction_completion_coverage` | Reconciled required consumers / correction's required consumers. | N/A consumers require evidence. |
| `retry_duplicate_share` | Duplicate event deliveries / total deliveries. | Not the same as duplicate business records. |
| `replay_failure_rate` | Failed replays / eligible replay attempts. | Track by consumer/key/version to avoid double-counting the same failure. |
| `time_to_confirm_truth` | Time from detection to accuracy proof. | Track separately from source mutation duration. |

### 14.3. Never Pick the Denominator From Reporting Consumers Alone

Suppose a fix must reach **5 consumers**: 3 have confirmed, 1 is lagging, and 1 never sent a callback:

```text
required_consumers = 5
verified_applied_and_reconciled = 3
correction_completion_coverage = 3/5 = 60%
```

Never report 3/3 = 100% just because the remaining two consumers omitted rows from a status table. The required consumer set must come from an independent **impact/dependency manifest**. If a consumer is exempt per contract, record `NOT_APPLICABLE` with proof rather than dropping it silently due to silence.

### 14.4. Deadlines Differ by Destination

A search cache may have a 2-minute SLA, a dashboard a 30-minute batch cadence, and a financial report pre-publish sign-off. Evaluate timeliness/consistency against **each consumer's own deadline and policy** rather than demanding an impossible simultaneous commit everywhere.

Before SLA expiry, a lagging event may sit in `PENDING_WITHIN_SLA` while end-to-end consistency stays U. Once past SLA with proof of expected delivery, timeliness may `FAIL` without falsely marking the fixed order's accuracy as `FAIL`.

## 15. End-to-End Remediation Runbook

```mermaid
flowchart TD
    A["DQ signal / business discrepancy"] --> B["Identify source key + data contract"]
    B --> C["Read authoritative evidence + current version"]
    C --> D{"Error confirmed and correction authorized?"}
    D -->|No / uncertain| E["INSUFFICIENT_DATA + reviewer + recheck"]
    D -->|Yes| F{"Where is defect?"}
    F -->|Source value| G["Approval + CAS source correction transaction"]
    F -->|Transform/projection| H["Fix versioned transform + backfill"]
    F -->|Immutable business event| I["Approved compensating event"]
    G --> J["Audit + outbox / CDC"]
    H --> J
    I --> J
    J --> K["Per-consumer inbox + version guards"]
    K --> L["Rebuild derived outputs and caches"]
    L --> M["Reconcile source/target + manifest + SLA"]
    M --> N{"All required consumers done?"}
    N -->|No| O["Retry / gap recovery / owner escalation"]
    O --> K
    N -->|Yes| P["Re-evaluate DQ + close incident with evidence"]
```

### 15.1. Triage

1. Capture `dataset/tenant/source/id/grain`; never investigate by ambiguous display names.
2. Identify which DQ rule FAILED and the evidence; separate anomaly, U, N/A, and execution errors.
3. Inspect source vs. raw vs. transform vs. projection. Assess blast radius: records, batches, tenants, periods.
4. Gate/mitigate bad publication to sensitive destinations per policy without deleting source data.
5. Identify owner, approver, SLA, source reference, and consumers.

### 15.2. Execute Correction

1. Create a versioned correction request with expected source version and old/new values.
2. Verify permissions, evidence, and hard rules; approve according to risk tier.
3. Commit source transaction: CAS UPDATE or compensating event, atomic ledger + outbox.
4. Emit CDC/outbox; consumers deduplicate and apply by version/schema.
5. Rebuild materialized tables/aggregates for the proper periods.

### 15.3. Verify and Close

1. Reconcile source current state with consumer projections at aligned checkpoints.
2. Reconcile expected sources/partitions so missing sources are not overlooked.
3. Rerun validity/accuracy/consistency/uniqueness and SLA checks on the impacted scope.
4. Verify critical reports/consumers reflect the corrected version; log remaining mismatches.
5. Address non-auto-reversible business actions separately with owners and approvals.
6. Document root cause, timeline, affected record counts, outcome/decision versions, and preventive measures.

**Closure criteria cannot be "event sent."** You must have sufficient evidence that source, required consumers, and impacted reports satisfy predefined remediation exit gates.

## 16. Safety Policies, Edit Permissions, and Recurrence Prevention

### 16.1. Permissions by Field, Scope, and Environment

Permission to "fix data" should never equal blanket UPDATE access on a table. A valid request may require:

- `tenant_id` and `source_system` within the user/app's authorized scope.
- `field_path` on an allowlist of editable fields; prohibit ad-hoc edits to customer/legal identities or audit columns.
- Two-person approval when affecting large monetary amounts, legal identities, or access controls.
- Checks on `expected_source_version` and `expected_old_value` so newer changes are not overwritten.
- Reliable evidence aligned with effective time; not unverifiable screenshots alone.
- Clear `reason_code`, `owner`, `correlation_id`, and audit entry.
- Separation of duties among **proposer**, **approver**, **executor**, and **verifier** for high risk.

Systems should deny requests missing authorization or data by default rather than "fixing now and attaching proof later."

### 16.2. Protecting Sensitive Data in Audits and Events

Audits must enable traceability without turning logs into unrestricted dumps of PII, addresses, payment cards, or IDs. Consider:

1. Storing only `source_key`, `version`, `field_path`, `reason_code`, and `evidence_ref` in general audits where sufficient, keeping before/after details in an access-controlled vault.
2. Encrypting sensitive data, applying role-based access, and logging evidence reads.
3. Using tokens/surrogates in emitted events; never leaking PII through DLQs or error messages.
4. Enforcing retention and delete/tombstone policies per legal obligations.
5. Verifying downstream impact traceability without copying full raw contents everywhere.

### 16.3. Do Not Patch "All Consumers" with One Shared Script

A single SQL script spanning multiple systems typically:

- Lacks cross-database transactions.
- Can silently miss one system while reporting overall success.
- Ignores which version each consumer currently holds.
- Bypasses each destination's business rules.
- Lacks inbox/dedup and can duplicate side effects.

Good design favors **versioned events and consumer contracts**, or controlled rebuild/reconciliation pipelines. Every consumer needs explicit criteria to confirm processing.

### 16.4. Preventing Sync Loops

If A sends a fix to B, B echoes an update back to A, and A emits a new event, the pipeline loops forever. Enforce:

- `source_of_truth` or `owner_system` in the data contract.
- `correlation_id / causation_id` to trace event chains.
- Consumers emit **only domain events they own**, never echoing arbitrary projection updates.
- Guards rejecting updates whose version/hash introduces no real change.
- Clear field-level override authority across sources.

If two sources legitimately update the same attribute, define an approved **conflict-resolution policy**—source priority, effective-time semantics, manual review, or CRDTs where genuinely appropriate—rather than arbitrary receipt-time `last-write-wins`.

### 16.5. Canary Rollouts and Post-Deployment Checks

When fixing a transform bug impacting 2 million orders:

1. Build the scope/partition list, determining expected order counts and defective values.
2. Run a staging dry-run/backfill, comparing before/after and reconciling against an oracle/proof.
3. Canary one group/partition with owner verification, never relying on a single lucky record.
4. Monitor mismatches, duplicates, source/target version lag, and aggregate totals.
5. Reprocess the rest with checkpoints, idempotency, and pause/resume controls.
6. Open general publishing or official restatements only after verification gates pass.

**"Rolling back code" does not automatically revert already-transformed data.** You need a versioned data/projection recovery plan and must distinguish technical recovery from business corrections.

## 17. Operational Auditing with SQL and DQ Metrics

### 17.1. Undispatched Outbox: Tracking Pending Work

```sql
SELECT
    tenant_id,
    source_system,
    COUNT(*) AS pending_events,
    MIN(created_at) AS oldest_pending_created_at,
    MAX(dispatch_attempts) AS max_dispatch_attempts
FROM dq_fix.outbox
WHERE dispatched_at IS NULL
GROUP BY tenant_id, source_system
ORDER BY oldest_pending_created_at NULLS LAST;
```

An undispatched event may still sit inside its retry window; flag a timeliness breach only against the **specific destination's deadline/SLA**. High `dispatch_attempts` does not mean the event reached the consumer.

### 17.2. Checking Keys Whose Source Version Did Not Advance Properly

In the example schema, each source record correction must advance the version by 1:

```sql
SELECT
    correction_id,
    tenant_id,
    source_system,
    source_record_id,
    before_version,
    after_version
FROM dq_fix.correction_ledger
WHERE after_version <> before_version + 1;
```

The DDL includes a `CHECK` constraint so compliant new data cannot violate this rule. Still, if historical data was loaded before constraints were enforced, profiling remains useful. **Do not rely on this query alone to prove no correction event is missing**: compare source version history, outbox, and event manifests.

### 17.3. Checking That Every Ledger Entry Has a Matching Outbox Row

```sql
SELECT
    c.correction_id,
    c.tenant_id,
    c.source_system,
    c.source_record_id,
    c.after_version
FROM dq_fix.correction_ledger AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM dq_fix.outbox AS o
    WHERE o.correction_id = c.correction_id
      AND o.tenant_id = c.tenant_id
      AND o.source_system = c.source_system
      AND o.source_record_id = c.source_record_id
      AND o.source_version = c.after_version
);
```

If production requires **one outbox event per correction**, returned rows are contract violation candidates. For an outbox emitting **multiple events per correction** per consumer, adjust the rule accordingly rather than misapplying a 1:1 assumption to multi-destination systems.

### 17.4. Checking Duplicate Receipts Caused by Retries

```sql
-- Primary key (consumer_name, event_id) in inbox already prevents
-- duplicate persisting rows under that key.
SELECT
    consumer_name,
    event_id,
    COUNT(*) AS inbox_rows
FROM dq_consumer.inbox
GROUP BY consumer_name, event_id
HAVING COUNT(*) > 1;
```

This query does not catch an `event_id` **reused with a different payload prior to inbox insertion**; log conflict/failed attempts separately. Nor does it catch duplicate **business events** sent under two different event IDs; rely on domain idempotency keys/source versions and full-state hash checks.

### 17.5. Source-Consumer Reconciliation Must Not Run on Skewed Snapshots

If source is captured at 10:05 while consumer is exported at 10:00, target can legitimately sit at v7 while source is already v8. Therefore record:

```text
source_snapshot_id
source_high_watermark / outbox_event_checkpoint
consumer_applied_checkpoint
source_as_of
consumer_as_of
reconciliation_evaluated_at
consumer_expected_by
```

Assign `PASS`/`FAIL` only when sync conditions are evaluable per contract. Before that, use `INSUFFICIENT_DATA` and schedule a recheck. **Never inflate metrics by dropping non-reporting consumers.**

### 17.6. KPIs for a Source Correction Campaign

Suppose an incident has **200 records** needing correction: 180 source records have been fixed with evidence, 20 await review; among the 180 fixed records, 150 have all required consumers reconciled.

```text
confirmed_source_correction_coverage
  = 180 / 200 = 90%

full_downstream_reconciliation_share_of_corrected
  = 150 / 180 ≈ 83.33%

end_to_end_completion_share_of_all_required_records
  = 150 / 200 = 75%
```

**Condition:** the denominator of 200 is the record set identified for correction via evidence/impact manifest; the 150 count includes only records where **all required consumers** are reconciled. These are three distinct denominators. Do not report 180/180 to claim full resolution, nor count the 20 pending-review records as accuracy FAILs before verification.

### 17.7. False Corrections vs. Missed Defects

Measure more than successful fixes. An overly aggressive auto-correction pipeline can **overwrite valid data**. To evaluate:

| | Verified truth: source data is wrong | Verified truth: source data is right |
| --- | ---: | ---: |
| Policy proposes correction | TP | FP – **false correction**, very dangerous. |
| Policy proposes no correction | FN – missed defect | TN |

```text
precision_of_correction_proposals = TP/(TP+FP)
recall_of_confirmed_source_errors = TP/(TP+FN)
false_correction_rate_among_reviewed = FP/(TP+FP)
```

Ground truth must come from independent documents/reviewers—**never use the correction decision itself as the truth label**. Sample unflagged records too so you can estimate FN; report coverage, selection bias risk, and business impact cost by cohort. A rising correction rate could reflect more source errors or better detection; never assume quality improved just from "count fixed."

## 18. Practice Exercises with Answers

### Exercise 1 — Where to Fix?

Three scenarios:

1. Raw order says 12,500,000 VND; verified document confirms 1,250,000 VND.
2. Raw order says the right 1,250,000 VND; curated multiplies by 10.
3. Source and curated both hold v8 right; dashboard cache still displays v7.

**Answer:** (1) fix at the **authoritative source** or emit a compensating event per contract, then sync; (2) fix transform/normalization and backfill outputs, **do not alter source amount**; (3) fix the update path/cache/consumer rebuild without bumping source versions unnecessarily.

### Exercise 2 — Catching the Bug in a Tenant-Less SQL Statement

An engineer wants to run:

```sql
-- DO NOT use:
UPDATE dq_fix.source_orders
SET amount_minor = 1250000
WHERE source_record_id = 'O-2048';
```

**Answer:** it can edit the same ID across multiple tenants/sources and skips source version checks. Require key `(tenant_id,source_system,source_record_id)`, `expected_version`, expected old value, evidence, approval, and ledger + outbox transaction. Confirm UPDATE affects exactly 1 row, rolling back otherwise.

### Exercise 3 — Two Concurrent Reviewers

A approves fixing v7→v8. Before B applies a v7 plan, A already committed v8. Can B still execute the old v7→v8 plan?

**Answer:** No. B must hit `STALE_CORRECTION_PLAN` and inspect v8; if further fixes remain necessary, create a new proposal/approval. Never overwrite A using last-write-wins.

### Exercise 4 — Same Request Resent

An API call times out after the v7→v8 transaction already committed. The client retries with the same `idempotency_key`.

**Answer:** check the correction ledger by key, verify matching request payload/evidence/version, and return `ALREADY_APPLIED` with v8 rather than advancing the source to v9. If the same key arrives with different content, return `IDEMPOTENCY_CONFLICT`.

### Exercise 5 — Dual-Write Failure

An application runs `UPDATE source` and `COMMIT`, then crashes before sending HTTP to the consumer.

**Answer:** source is right, consumer receives nothing. Use outbox/CDC: commit source mutation **and** event record inside the same database transaction; the relay may deliver more than once, so consumers handle idempotency. Never claim "end-to-end exactly once" just because the broker offers a dedup toggle.

### Exercise 6 — Event v9 Arrives Before v8

A consumer currently at v7 receives event v9, then v8. If the consumer relies on **delta events** or a strict sequential contract:

**Answer:** v9 triggers `GAP_REQUIRES_REPLAY`; fetch v8 or rebuild from a checkpointed snapshot before advancing. Never apply v9 then v8, because v8 would revert state backward. For full-state current projections, skipping gaps may be permitted **if policy** proves intermediate versions are unneeded and passes verification.

### Exercise 7 — Duplicate Events and Revenue Totals

Correction event v8 carrying `delta=-11,250,000` is delivered twice by the broker. Current projection is already v8.

**Answer:** do not apply the delta twice. The inbox must block duplicate event IDs and side effects must be idempotent; aggregates can be **recomputed from current-state snapshots** or updated via adjustments keyed by correction/event ID in the same transaction.

### Exercise 8 — Same Version, Different Amount

Both source and consumer show `source_version=8`; source amount is 1,250,000 while target amount is 12,500,000.

**Answer:** `PAYLOAD_MISMATCH_SAME_VERSION`, not `MATCH`. Check hashing/schema/normalization/consumer writer and fix the projection; do not increment source version merely to "re-push" when the source is already right.

### Exercise 9 — Consumer Missing Callback

A correction requires 5 consumers: only 3 are reconciled, 1 is retrying, and 1 sent no checkpoint.

```text
completion_coverage = 3/5 = 60%
```

**Answer:** cannot close the incident end-to-end yet. The two unconfirmed consumers remain in the denominator. Check each destination's deadline; before deadline, status may stay `INSUFFICIENT_DATA/PENDING` rather than an automatic `FAIL`. Once past SLA with proof, the relevant timeliness rule may FAIL.

### Exercise 10 — Immutable Business Ledger

A period-closed invoice/ledger recorded the wrong amount, yet system rules prohibit updating history.

**Answer:** follow the approved correction/credit note/reversal workflow per business and legal rules, linking original document, effective date, and audit. The data mart requires versioned restatement/aggregate adjustments rather than deleting old entries ad hoc.

### Exercise 11 — Snapshot and CDC

A rebuild job takes a snapshot at `offset=1000`, yet the consumer only begins reading events from `offset=1100`.

**Answer:** changes in `1001..1099` risk being lost. Use a consistent snapshot + CDC start position, replaying after the pinned offset with dedup/version guards. Reconcile staging before atomically cutting over to the new projection.

### Exercise 12 — Source Accuracy vs. Completeness

Source and target both have 950 order IDs and every key matches, yet an independent source manifest expects 1,000 IDs.

**Answer:** source-target consistency over those 950 keys may PASS, but completeness against the manifest **FAILS** if the period closed and the expected list is trusted; never declare 100% completeness merely because two copies match.

### Exercise 13 — Evaluating Quality States Properly

| Situation | Outcome / meaning |
| --- | --- |
| Documents confirm source amount is wrong | `FAIL` accuracy rule on source record. |
| Documents not arrived yet, amount looks unusual | `INSUFFICIENT_DATA`; may ALERT/QUARANTINE per policy. |
| Order amount rule applied to heartbeat event | `NOT_APPLICABLE` with scope evidence. |
| Job checking customer reference timed out | `execution_status=FAILED/TIMEOUT`; do not blindly mark quality FAIL. |
| Source fixed to v8 while consumer still at v7 before SLA | `PENDING_WITHIN_SLA`; wait/recheck, do not yet conclude timeliness breach. |
| Consumer still at v7 after SLA, v8 outbox committed and delivery expected | Timeliness/consistency rule may `FAIL` per policy. |
| Correction committed, yet accuracy rule not rerun | Do not auto-assign `PASS`; re-evaluate on v8. |

### Exercise 14 — Java Planner

Use `CorrectionEventPlanner` to build test cases:

1. v7 receiving v8 with valid key/schema → `APPLY_NEXT_VERSION`.
2. v8 receiving the same event ID/hash again → `ALREADY_PROCESSED`.
3. v8 receiving a new event at the same version with a different hash → `SAME_VERSION_CONFLICT`.
4. v8 receiving v7 event → `IGNORE_STALE`.
5. v7 receiving v9 → `GAP_REQUIRES_REPLAY`.
6. No projection exists yet when correction v8 arrives → `BOOTSTRAP_REQUIRED`.
7. Same event ID with different content → `INBOX_EVENT_CONFLICT`.
8. Event tenant differs from projection tenant → `INVALID_EVENT`.

**Remember:** the planner returns a plan, not a committed outcome. The executor must recheck versions and write projection/inbox transactionally.

### Exercise 15 — Outlining an Incident Plan

Sales source has 200 orders with a scale error; 180 have supporting documents and were fixed, 20 are under review. 150/180 fixes have been reconciled by all required consumers.

**Answer:**

```text
source_correction_coverage = 180/200 = 90%
reconciled_share_of_corrected = 150/180 ≈ 83.33%
full_completion_share_of_all = 150/200 = 75%
```

The runbook must track the 20 U/under-review records, the 30 incomplete downstream fixes, consumer versions/checkpoints, SLAs, owners, and a recheck schedule. **Never close the incident merely because 180 source rows are right.**

## 19. Pre-Closure Remediation Checklist

**Verify Truth and Scope**

- [ ] Authoritative `source-of-truth`/field owner and valid proof source established.
- [ ] Full `tenant + source + record` key, grain, and source version identified.
- [ ] Source error, transform error, projection error, missing reference, and business exception separated.
- [ ] Scope/impact manifest built: records, partitions, consumers, published periods.
- [ ] Anomaly score never used in place of evidence to alter data.

**Execute Safely**

- [ ] Correction request, expected version/old value, actor, approver, and reason exist.
- [ ] Source transaction enforces concurrency, writing audit + outbox/CDC per contract.
- [ ] Idempotency key prevents duplicate mutations; different-payload collisions are blocked.
- [ ] Raw records and evidence history retained per retention/ACL policy.
- [ ] For immutable ledgers, use business compensation instead of unauthorized history edits/deletes.
- [ ] Policies cover backdated corrections, rekeys, and tombstones/erasure where applicable.

**Sync and Reconcile**

- [ ] Event schema/version, per-key ordering, and source namespace are explicit.
- [ ] Consumers enforce inbox/dedup and version guards; side effects are idempotent.
- [ ] Stale, duplicate, gap, DLQ, and replay paths are defined.
- [ ] Derived aggregates, search/cache, and reports recomputed for exact scope.
- [ ] Consistent snapshot/CDC start position verified if rebuilding.
- [ ] All required consumers reconciled at aligned checkpoints.
- [ ] Manifest and arrival coverage checked; absent sources never vanish from denominators.
- [ ] DQ rules rerun; source accuracy PASS does not imply consumer consistency PASS.
- [ ] Owners/SLAs assigned for pending corrections, retries, unknown evidence, and failures.
- [ ] Corrections/restatements handled for already-published outputs or external business actions.

## 20. Takeaways

- **Fix at the authoritative source, not by patching replicas arbitrarily.** If raw is right yet ETL is wrong, fix the transform and rebuild; if the source is truly wrong, apply an evidenced source correction or compensating event. Never alter data just to smooth an anomaly chart.
- **Source mutation, audit, and outbox must stay aligned.** Verify expected version/old value; store before/after, owner, approval, idempotency key, and decision version; commit source change and notification atomically when feasible.
- **Syncing is an at-least-once problem solved with dedup, versions, and checkpoints.** Consumers need inboxes, idempotency, schema validation, per-key ordering or proper gap recovery; a fix is incomplete while derived aggregates/caches/reports remain wrong.
- **Reconcile aligned snapshots against expected manifests.** A consumer lagging within SLA differs from a verified post-SLA mismatch; two replicas sharing the same error do not prove accuracy, and two replicas sharing the same absence do not prove completeness.
- **Separate data quality from operational status.** Use `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` per evidenced rule separately from `APPLIED/RETRYING/GAP/RECONCILED`; report coverage alongside remaining unhandled records.
- In **DATA_QUALITY**, combine data profiling, SQL rules, Java 17, CDC/outbox, discrepancy investigation, and pipeline monitoring to improve **completeness, validity, accuracy, consistency, uniqueness, and timeliness** in an auditable, recoverable, end-to-end verifiable way.
