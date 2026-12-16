# Tracking Edit History and Supporting Recovery After Wrong Edits

An operator discovers order **O103** holds `amount_vnd=1,250,000` while the original invoice confirms only **125,000 VND**. The operator fixes the mistake cleanly and reports reconcile. Minutes later, another edit accidentally changes **O104 from 90,000 to 900,000 VND**. If the system stores only **the latest value**, how do you know who made the change, why they made it, what value existed before, which edit was valid, and how to **restore O104** without erasing O103's valid correction?

In a **DATA_QUALITY** system, handling invalid records must both improve live data and **preserve history and explainability**. Core techniques include **immutable raw storage, append-only change logs, before/after recording with versions and proof, atomic transactional updates, idempotency, optimistic locking, and undoing via compensating changes**.

The lesson **"Tracking Edit History and Supporting Recovery After Wrong Edits"** belongs to the **Invalid Data Handling** chapter in the **DATA_QUALITY** module. Learners move from audit and provenance principles to post-commit rollback challenges, with hands-on examples in **PostgreSQL and Java 17**, before/after verification, permission design, and incident procedures. Throughout, data is assessed on **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, never stopping at surface format checks.

**Key principle:** a data edit **must never be deemed right merely because it was logged in an audit trail**. The log proves *what change happened*, while result quality must be proven by **business rules and authoritative sources**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **raw/source events**, **canonical current state**, **change events**, **audit trails**, **lineage**, **snapshots**, and **backups**.
2. Explain why data edits must capture **before/after values, reason, proof, requester, approver, timestamps, versions, and blast radius**.
3. Distinguish **uncommitted transaction ROLLBACK**, **post-commit compensating rollback**, **restatement**, **backfill**, and **system recovery via backup/PITR**.
4. Design **identity keys, pre-edit conditions, version checks, and idempotency keys** to prevent concurrent overwrites or double-processed requests.
5. Use a **PostgreSQL transaction** to atomically update current state and audit logs; on bad edits, emit a **ROLLBACK** event referencing the reverted change.
6. Reproduce the six-order example: raw total **2,080,000 VND**, post-valid-fix **955,000 VND**, post-bad-edit **1,765,000 VND**, and post-revert back to **955,000 VND**.
7. Write Java 17 code illustrating the state machine, optimistic locking, and idempotent replay, while understanding the gap between RAM simulation and DB durability.
8. Design **audit completeness checks, recovery tests, quality rechecks, impact checks, RPO/RTO, and drift monitoring** after corrections.
9. Recognize when **automatic revert is unsafe** due to newer valid updates, external side effects, or missing evidence.
10. Investigate a multi-version edit chain and propose a safe recovery action.

## 2. Fixing Data Is More Than Running UPDATE

A bare command:

~~~sql
UPDATE orders
SET amount_vnd = 125000
WHERE order_id = 'O103';
~~~

may make current state look closer to reality, yet on its own it fails to tell you:

- What value did O103 previously hold?
- **Who** requested it, **who** executed it, and **who** approved it?
- What evidence verified **125,000**?
- Which **snapshot, source, tenant, and version** was edited?
- Was another request concurrently modifying the same order?
- Could the edit be executed twice due to a **retry**?
- If edited by mistake, how do you **restore the prior state**?
- Which downstream tables, reports, or transactions already consumed the value?

Therefore, systems need a **controlled correction workflow**, not just raw UPDATEs.

### 2.1. Distinguishing Storage Layers

| Layer | Purpose | Mutation rules |
|---|---|---|
| **Raw/source** | Retain original received payload, IDs, and ingestion metadata | Prefer immutable/append-only; fixes arrive as new events or versions |
| **Staging/validated** | Parse, normalize, check schemas/domains/relationships | Rebuildable from raw plus rule versions |
| **Canonical/current** | Business-accepted current representation | Allows corrections with transactions, versions, and audit |
| **Change/audit ledger** | Record **what** changed, **why**, **who**, and **when** | Append-only; prohibit routine edits/deletions |
| **Issue/finding registry** | Hold suspected/confirmed errors, evidence, and workflow status | Track workflow history; never confuse findings with edit events |
| **Downstream artifacts** | BI, data marts, models, reports, exports | Require lineage for retesting, backfill, or restatement |
| **Backup/PITR archive** | Large-scale disaster recovery from data/system failure | Driven by backup/WAL strategy and periodic restore drills |

A **right current record** is not enough to prove **the repair workflow was sound**, and a **complete audit log** does not prove **the post-edit value is business-accurate**.

### 2.2. Change Logs Differ from Data Lineage and CDC

- **Audit/change log:** focuses on an individual edit, accountable actors, request, proof, before/after, and versions.
- **Data lineage:** traces how a value flowed from sources through jobs/transforms to target tables or reports.
- **CDC (Change Data Capture):** captures DB row/column mutations (possibly with before/after images depending on config), yet usually **lacks business reasons and approvals**.
- **Backup/PITR:** restores systems to a checkpoint or timestamp, yet cannot replace audit trails explaining *individual business corrections*.

Well-engineered systems combine these mechanisms as **complements**. Never assume "we have CDC so we don't need evidence" or "we have audits so we don't need backups."

## 3. Classifying Edits, Recovery, and Reverts

The word **rollback** gets loosely overloaded across very different operations:

| Operation | When used | Does it erase history? |
|---|---|---|
| **Transaction ROLLBACK** | Transaction has not committed or failed | Uncommitted changes do not take effect; failed transactions leave no committed business log |
| **Compensating rollback/revert** | Bad correction **already committed** and must be undone | **Appends** a new event; preserves the bad event for audit |
| **Forward correction** | Proof shows a newer value better reflects truth than current state | Appends a new event; does not necessarily revert to raw |
| **Backfill** | Multiple partitions/periods need rebuilding from approved source/version | Preserves runs/snapshots/versions; may generate many correction events |
| **Restatement** | Published reports must reissue corrected numbers | Preserves old report version linked to replacement |
| **Point-in-time recovery (PITR)** | Restore DB after widespread corruption/accidental deletion | Restores DB/cluster to target time; requires reconciling valid later changes |
| **Retry/idempotent replay** | Client resends a request after timeout | Must never emit duplicate corrections for the same request |
| **Quarantine/hold** | Insufficient proof for automated fix/restore | Holds suspicious state and blocks publish if needed |

**Transaction ROLLBACK** and **post-commit undo** are completely different. Once a transaction commits and downstream reads it, issuing `ROLLBACK;` in a new session rewinds nothing. You need a **new compensating correction** with reason `REVERT_BAD_CHANGE`, linked to the defective edit, followed by **impact re-evaluation**.

## 4. What Fields Should a Correction Record Carry?

Every change should follow a consistent **change contract**:

| Group | Metadata | Role |
|---|---|---|
| **Identity** | `change_id`, `request_id`, `incident_id`, `finding_id` | Links operation, idempotency, and investigation |
| **Target entity** | `tenant`, `source`, `record_id`, `business_key`, `field_path` | Avoids editing the wrong entity/version |
| **Before/after** | `old_value`, `new_value`, `unit`, `datatype` | Reconstructs the exact mutation |
| **Concurrency** | `expected_version`, `version_before`, `version_after` | Prevents lost updates and overwrites |
| **Source of truth** | `evidence_ref`, `source_snapshot_id`, `reference_version` | Verifies the post-edit value |
| **Intent** | `change_kind`, `reason_code`, `change_summary` | Separates repair, rollback, and migration |
| **Identity/auth** | `requested_by`, `executed_by`, `approved_by`, `authorization_ref` | Enforces permissions and accountability |
| **Timestamps** | `event_at`, `recorded_at`, `committed_at`, `evaluated_at` | Separates business time from processing time |
| **Recovery** | `reverts_change_id`, `supersedes_change_id`, `rollback_reason` | Points back to the undone change |
| **System** | `rule_version`, `schema_version`, `deployment_id`, `trace_id` | Supports migration and pipeline debugging |
| **Verification** | `validation_status`, `review_status`, `downstream_retest_id` | Tracks whether the defect is truly resolved |

**Before and after must share the exact same unit and semantics.** For instance, `125000` VND and `125` thousand VND denote the same sum; naive string comparison yields false diffs. When unit conversions happen, record both **raw representation** and **canonical representation** alongside normalization version.

### 4.1. Event Time Cannot Substitute for Recorded Time

An order from Dec 09 may be corrected on Dec 10 to reflect **the value effective on Dec 09**. Record separately:

- **Business/event time:** when the order actually took place.
- **Recorded/transaction time:** when the correction entered the system.
- **Valid-from/to:** business effective window under bitemporal models.
- **As-of snapshot:** what the system knew at a given audit point.

Never overwrite historical records using facts learned today to pretend the system **already knew** them in yesterday's report.

## 5. Safety Invariants to Preserve

A trustworthy correction workflow enforces these **invariants**:

1. **Preserve raw:** original source records/snapshots remain traceable.
2. **Exact identity:** changes target the exact tenant/source/business key/row version.
3. **Only authorized changes:** actor holds permission for that data class and action type.
4. **Evidence when required:** e.g., corrected amount matches invoices or authoritative sources.
5. **Atomic state + audit:** either both current state and change log commit, or both roll back.
6. **Optimistic/row lock guard:** mutate only while current still holds the **expected version and before value**.
7. **Idempotency:** replaying the same `request_id` never applies the edit twice.
8. **Append-only provenance:** bad events stay intact once compensating events are appended.
9. **Conditional rollback:** never auto-revert if a newer valid change occurred since.
10. **Post-edit validation:** recheck domains, references, totals, uniqueness, timestamps, and related rules.
11. **Downstream reconciliation:** know which reports are affected and whether backfill/restatement is required.
12. **Reproducibility:** reconstruct state and rule verdicts at any specific version or as-of cut.

Automated triggers alone cannot guarantee all of these; several belong to **business governance, authoritative systems, operations, and security**.

### 5.1. Why Must State Mutation and Audit Share One Commit Boundary?

Two dangerous anti-patterns:

- **Update first, log second:** crashing between steps changes data without full trace.
- **Log first, update second:** crashing between steps records a phantom edit in the audit log while current state stays stale.

Within a single PostgreSQL database, run them in **the same transaction**, asserting `UPDATE` modified **exactly one row** and audit `INSERT` succeeded. Any failure rolls back the entire transaction without leaving half-written state.

When current data and audits reside in **separate services/DBs**, one local transaction cannot guarantee cross-system atomicity. Use **transactional outbox, idempotent consumers, sagas/compensation,** or approved distributed patterns rather than chaining two sequential HTTP calls and pretending atomicity.

## 6. Hands-On Scenario: Six Orders and One Accidental Edit

All numbers below are **synthetic training data** in **VND**, unrelated to any real organization. Each `order_id` represents one evaluated order; an independent invoice table serves as the **verified reference source**.

| Order | Raw `amount_vnd` | Reference invoice | Raw matches proof? |
|---|---:|---:|---|
| O101 | 120,000 | 120,000 | Yes |
| O102 | 200,000 | 200,000 | Yes |
| **O103** | **1,250,000** | **125,000** | **No: wrong unit/scale factor** |
| O104 | 90,000 | 90,000 | Yes |
| O105 | 180,000 | 180,000 | Yes |
| O106 | 240,000 | 240,000 | Yes |
| **Total** | **2,080,000** | **955,000** | **1/6 orders mismatched** |

Before any correction:

\[
\mathrm{raw\_total}
=120000+200000+1250000+90000+180000+240000
=\boxed{2080000\text{ VND}}.
\]

\[
\mathrm{reference\_total}=\boxed{955000\text{ VND}}.
\]

Initial discrepancy:

\[
2080000-955000=\boxed{1125000\text{ VND}}.
\]

Now **three sequential events** occur:

| Event | Action | Version | Post-event state |
|---|---|---|---|
| **E1** | O103: **1,250,000 → 125,000** per invoice | O103 v1→v2 | Current total **955,000**, zero variance |
| **E2** | O104: **90,000 → 900,000**, accidental 10x typo | O104 v1→v2 | Current total **1,765,000**, one order wrong |
| **E3** | Revert E2: O104 **900,000 → 90,000** | O104 v2→v3 | Current total **955,000**, matches reference |

**Do not revert E1**: it was an evidenced, still-valid correction. E3 reverses only **one specific bad edit**. Raw O103 still records `1,250,000` from original ingestion, while canonical/current O103 reads `125,000`. That separation protects full traceability.

### 6.1. Counting Different Types of "Edits"

- **3 change events** committed: E1, E2, E3.
- **2 distinct records touched:** O103 and O104.
- **1 record touched twice:** O104.
- **1 revert event:** E3.
- **1 valid initial correction preserved:** E1.
- **0 orders mismatching invoices in final current state**, though raw preserves the initial ingestion error on O103.

Never conflate 3 change events into "3 source defects" or "3 bad records." **Change count**, **finding count**, **affected-record count**, and **incident count** live at different grains.

## 7. Data Models Supporting Both Remediation and Audit

Two common patterns exist:

| Pattern | Mechanism | Tradeoff |
|---|---|---|
| **Mutable current + append-only log** | Current holds latest state; each correction appends a before/after event | Fast current reads; needs strict atomicity and audit discipline |
| **Event-sourced state** | Every mutation is an event; current state folds/replays events | Built-in history, yet requires versioned schemas, snapshots, ordering, and safe replay |

This lesson picks **mutable current + append-only change log**, fitting PostgreSQL/Java and standard warehouse/data-quality pipelines directly.

~~~mermaid
flowchart LR
    A["Immutable raw/source"] --> B["Validation + findings"]
    B --> C["Evidence + approval + correction request"]
    C --> D{"Version/identity/permission OK?"}
    D -- "No" --> E["REJECT/REVIEW"]
    D -- "Yes" --> F["DB transaction"]
    F --> G["UPDATE current version N→N+1"]
    F --> H["INSERT append-only change event"]
    H --> I["Outbox + downstream retest"]
    G --> I
    I --> J["Score/metrics/reconciliation"]
    J --> K{"Was edit wrong?"}
    K -- "Yes" --> L["Compensating change + new version"]
    K -- "No" --> M["Resolved / publish with lineage"]
    L --> F
~~~

### 7.1. Never Turn the Audit Log into an Editable Scratchpad

Once a change commits:

- Append a new event whenever corrections are needed.
- If event metadata itself was flawed, consider a **metadata correction event** or restricted audit procedure instead of quietly updating historical rows.
- Govern access and retention; **application-level append-only behavior does not replace DB permissions, delete protections, backups, and integrity monitoring**.
- For tamper-resistance requirements, consider INSERT-only privileges, logical replication to an isolated audit vault, versioned signatures/hashes, or WORM storage. **Hashes alone prove nothing** if privileged actors can edit both data and hash together.
- Never allow regular analysts to delete bad events just to lower error counts on dashboards.

## 8. PostgreSQL: Creating Raw, Current, and Reference Invoice Tables

Run these SQL blocks within **one PostgreSQL session**. They use **TEMP TABLEs**, leaving production untouched. Everything forms a teaching blueprint rather than a verbatim production migration.

### 8.1. Raw/Source Snapshot

~~~sql
CREATE TEMP TABLE dq_demo_orders_raw (
    snapshot_id TEXT NOT NULL,
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    amount_vnd BIGINT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_demo_orders_raw
    (snapshot_id,order_id,customer_id,amount_vnd,ingested_at)
VALUES
('raw-20261209','O101','C101',120000,'2026-12-10 08:00+07'),
('raw-20261209','O102','C102',200000,'2026-12-10 08:00+07'),
('raw-20261209','O103','C103',1250000,'2026-12-10 08:00+07'),
('raw-20261209','O104','C104',90000,'2026-12-10 08:00+07'),
('raw-20261209','O105','C105',180000,'2026-12-10 08:00+07'),
('raw-20261209','O106','C106',240000,'2026-12-10 08:00+07');
~~~

**Immutable raw policy** is enforced by convention here: later queries **never UPDATE/DELETE** this table. Since it is a `TEMP TABLE`, the demo **does not enforce DB-level append-only locks**. Production requires ACLs/retention or immutable object storage/snapshots.

### 8.2. Versioned Canonical Current State

~~~sql
CREATE TEMP TABLE dq_demo_orders_current (
    order_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    amount_vnd BIGINT NOT NULL CHECK (amount_vnd > 0),
    row_version INTEGER NOT NULL
        CHECK (row_version >= 1),
    updated_at TIMESTAMPTZ NOT NULL
);

INSERT INTO dq_demo_orders_current
    (order_id,customer_id,amount_vnd,row_version,updated_at)
SELECT
    order_id,customer_id,amount_vnd,
    1,ingested_at
FROM dq_demo_orders_raw;
~~~

**`row_version` versions the current record**, not the batch job run ID. It increments **once per committed correction** on that record in this demo. If one transaction mutates multiple fields simultaneously, treat the field bundle as **one row version** and log matching complete before/after details.

### 8.3. Independent Reference Invoices

~~~sql
CREATE TEMP TABLE dq_demo_invoice_reference (
    order_id TEXT PRIMARY KEY,
    invoice_amount_vnd BIGINT NOT NULL
        CHECK (invoice_amount_vnd > 0),
    evidence_ref TEXT NOT NULL
);

INSERT INTO dq_demo_invoice_reference VALUES
('O101',120000,'invoice/O101'),
('O102',200000,'invoice/O102'),
('O103',125000,'invoice/O103'),
('O104',90000,'invoice/O104'),
('O105',180000,'invoice/O105'),
('O106',240000,'invoice/O106');
~~~

In production, invoices also carry **versions, effective dates, trust tiers, and amendment workflows**. The static demo table solely tests formulas and post-change reconciliation.

### 8.4. Change Log Storing Before/After and Revert Lineage

~~~sql
CREATE TEMP TABLE dq_demo_order_changes (
    change_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    order_id TEXT NOT NULL
        REFERENCES dq_demo_orders_current(order_id),
    change_kind TEXT NOT NULL
        CHECK (change_kind IN ('CORRECTION','ROLLBACK')),
    before_amount_vnd BIGINT NOT NULL,
    after_amount_vnd BIGINT NOT NULL,
    version_before INTEGER NOT NULL,
    version_after INTEGER NOT NULL,
    reverts_change_id BIGINT
        REFERENCES dq_demo_order_changes(change_id),
    reason_code TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    CHECK (before_amount_vnd > 0 AND after_amount_vnd > 0),
    CHECK (before_amount_vnd <> after_amount_vnd),
    CHECK (version_after = version_before + 1),
    CHECK (
        (change_kind = 'CORRECTION'
         AND reverts_change_id IS NULL)
        OR
        (change_kind = 'ROLLBACK'
         AND reverts_change_id IS NOT NULL)
    ),
    UNIQUE (order_id,version_after)
);
~~~

These constraints catch structural bugs: the same `request_id` cannot insert twice, one record cannot hold two events with identical `version_after`, and rollbacks must reference a prior change. However, **CHECK/FOREIGN KEY constraints cannot prove the reason, invoice, or approver are legitimate**.

Production schemas should add `tenant_id`, `source_system`, `business_date`, `field_path`, `change_request_hash`, evidence version, approval workflows, and permissions/retention policies. This demo simplifies to **a single `amount` field** per record.

## 9. PostgreSQL: Measuring Quality Before Editing

~~~sql
SELECT
    COUNT(*) AS order_count,
    SUM(c.amount_vnd) AS current_total_vnd,
    SUM(r.invoice_amount_vnd) AS invoice_total_vnd,
    COUNT(*) FILTER (
        WHERE c.amount_vnd <> r.invoice_amount_vnd
    ) AS mismatch_orders,
    SUM(ABS(c.amount_vnd-r.invoice_amount_vnd))
        AS absolute_difference_vnd
FROM dq_demo_orders_current AS c
JOIN dq_demo_invoice_reference AS r
  USING (order_id);
~~~

Pre-fix results:

| order_count | current_total_vnd | invoice_total_vnd | mismatch_orders | absolute_difference_vnd |
|---:|---:|---:|---:|---:|
| **6** | **2080000** | **955000** | **1** | **1125000** |

In real systems, **`INNER JOIN` hides records missing invoices**. When measuring **referential-integrity coverage**, start from all current records via `LEFT JOIN`, flagging `NO_REFERENCE` and duplicate keys rather than measuring only joinable rows. In our demo, all six orders have invoices.

**An anomaly alone does not prove an edit is right:** O103 shows a huge gap, yet only reconciliation with references, units, and documents authorizes a fix. If an invoice itself was wrong or a valid refund/adjustment exists, the workflow must clarify **authority and business effective time**.

## 10. PostgreSQL: Valid Transaction Correction on O103

Here `invoice/O103` confirms **125,000 VND**. O103 may move off version 1 only if **current amount is still 1,250,000**. Checking both **version and before value** catches concurrent edits or stale investigation findings.

Run the SQL below **after creating tables** in the same PostgreSQL session.

~~~sql
BEGIN;

DO $$
DECLARE
    v_change_id BIGINT;
BEGIN
    -- Guard: reference confirms after value.
    IF NOT EXISTS (
        SELECT 1
        FROM dq_demo_invoice_reference
        WHERE order_id = 'O103'
          AND invoice_amount_vnd = 125000
          AND evidence_ref = 'invoice/O103'
    ) THEN
        RAISE EXCEPTION
            'Reference evidence for O103 not confirmed';
    END IF;

    WITH updated AS (
        UPDATE dq_demo_orders_current AS c
        SET amount_vnd = 125000,
            row_version = c.row_version + 1,
            updated_at = clock_timestamp()
        WHERE c.order_id = 'O103'
          AND c.row_version = 1
          AND c.amount_vnd = 1250000
        RETURNING c.order_id, c.row_version
    )
    INSERT INTO dq_demo_order_changes (
        request_id,order_id,change_kind,
        before_amount_vnd,after_amount_vnd,
        version_before,version_after,reverts_change_id,
        reason_code,evidence_ref,actor_id,approved_by
    )
    SELECT
        'req-fix-O103-1',order_id,'CORRECTION',
        1250000,125000,
        row_version-1,row_version,NULL,
        'INVOICE_RECONCILED','invoice/O103',
        'analyst-01','steward-01'
    FROM updated
    RETURNING change_id INTO v_change_id;

    IF v_change_id IS NULL THEN
        RAISE EXCEPTION
            'O103 guard failed: wrong version/before value';
    END IF;
END
$$;

COMMIT;
~~~

**Why use `WITH updated AS (...) INSERT ... FROM updated`?**

- `UPDATE` mutates only a row matching **order_id, version, and before value**.
- Audit `INSERT` emits a row only for what **was genuinely UPDATED**.
- If zero rows matched, `v_change_id` stays null and `RAISE EXCEPTION` aborts the transaction.
- If audit `INSERT` fails a UNIQUE check or other rule, PostgreSQL **rolls back the UPDATE too**.
- After commit, `current(O103).amount_vnd=125000`, `row_version=2`, and **one change event** exists.

Important note: the demo runs under **a single authorized executor** rather than a full production approval workflow. Production must validate actor permissions, approvers, tickets, reference versions, and prohibit **self-approval** where policy requires.

**On mid-transaction SQL failure:** abort the failed transaction with `ROLLBACK;` on the client before retrying with refreshed state. Never remove `RAISE EXCEPTION` just to silence pipeline failures: an update affecting 0 rows is **an investigation signal**, not a successful correction.

### 10.1. Results After E1

~~~sql
SELECT order_id,amount_vnd,row_version
FROM dq_demo_orders_current
WHERE order_id = 'O103';

SELECT SUM(amount_vnd) AS current_total_vnd
FROM dq_demo_orders_current;
~~~

Output:

| order_id | amount_vnd | row_version |
|---|---:|---:|
| O103 | **125000** | **2** |

Current total is now **955,000 VND**, matching the reference invoice sum. Raw O103 still keeps `amount_vnd=1250000`, preserving proof of the original source defect.

## 11. PostgreSQL: A Wrong Correction Committed on O104

Suppose another manual request changes O104 **90,000 → 900,000 VND** even though the real invoice stays 90,000. This is an **editing mistake**, not an initial source error.

The block below intentionally models **weak business controls**: a ticket and approver are logged, yet **the new amount is never verified against the invoice**. This demonstrates that **complete audits do not guarantee right edits**—never copy this as permission to skip validation in production.

~~~sql
BEGIN;

DO $$
DECLARE
    v_change_id BIGINT;
BEGIN
    WITH updated AS (
        UPDATE dq_demo_orders_current AS c
        SET amount_vnd = 900000,
            row_version = c.row_version + 1,
            updated_at = clock_timestamp()
        WHERE c.order_id = 'O104'
          AND c.row_version = 1
          AND c.amount_vnd = 90000
        RETURNING c.order_id, c.row_version
    )
    INSERT INTO dq_demo_order_changes (
        request_id,order_id,change_kind,
        before_amount_vnd,after_amount_vnd,
        version_before,version_after,reverts_change_id,
        reason_code,evidence_ref,actor_id,approved_by
    )
    SELECT
        'req-mistake-O104-1',order_id,'CORRECTION',
        90000,900000,
        row_version-1,row_version,NULL,
        'MANUAL_OVERRIDE','ticket/T104',
        'analyst-02','steward-02'
    FROM updated
    RETURNING change_id INTO v_change_id;

    IF v_change_id IS NULL THEN
        RAISE EXCEPTION
            'O104 guard failed: wrong version/before value';
    END IF;
END
$$;

COMMIT;
~~~

After E2:

- O103 stays **125,000 VND, version 2**.
- O104 becomes **900,000 VND, version 2**.
- Current total jumps by **810,000** above post-E1 state:

\[
955000+(900000-90000)=\boxed{1765000\text{ VND}}.
\]

- Reference invoices still total **955,000 VND**.
- The new +810,000 VND discrepancy on O104 gets caught by accuracy/reconciliation rules.

We must **not** rewind the entire table back before E1, because that would **re-break O103**. We want to reverse **E2 on O104 alone**, after confirming nobody else modified O104 afterward.

## 12. Scoped Recovery: Revert the Event Instead of Blind Backward UPDATE

Once E2 commits, issuing `ROLLBACK;` in a new transaction **leaves E2 untouched**. We need a compensating change:

~~~text
Event E2:
  order=O104, before=90000, after=900000,
  version=1->2, change_kind=CORRECTION

Event E3 (compensating change):
  order=O104, before=900000, after=90000,
  version=2->3, change_kind=ROLLBACK,
  reverts_change_id=E2.change_id
~~~

**Preconditions for safe rollback:**

1. Pin the exact original `change_id` (E2) and `order_id`.
2. E2 is eligible for revert under policy and has not already been reverted.
3. **Current amount = E2's after value**.
4. **Current version = E2's `version_after`**, meaning zero newer valid edits occurred.
5. The restored value matches **current semantics and authoritative evidence**, not merely because it used to be the before value.
6. Downstream consumers may need separate compensation: already-emitted reports, caches, payments, or messages do not automatically unwind when the DB updates.

**If O104 already moved to version 3 via another valid correction**, condition 4 fails. **Never** run `UPDATE ... SET amount=90000` blindly, or you overwrite newer valid state. Open a review, determine the target truth, and issue an **approved forward correction** if needed.

## 13. PostgreSQL: Recording Compensating Event E3 Safely

The query below reads E2 from the **committed log**, verifies it has not yet been reverted, checks **90,000 VND** against the active reference invoice, and then advances current **v2→v3** alongside the new event inside one transaction.

~~~sql
BEGIN;

DO $$
DECLARE
    v_original RECORD;
    v_compensating_change_id BIGINT;
BEGIN
    SELECT *
    INTO v_original
    FROM dq_demo_order_changes
    WHERE request_id = 'req-mistake-O104-1'
      AND order_id = 'O104'
      AND change_kind = 'CORRECTION';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Original O104 change not found';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM dq_demo_order_changes
        WHERE reverts_change_id = v_original.change_id
          AND change_kind = 'ROLLBACK'
    ) THEN
        RAISE EXCEPTION
            'O104 change was already compensated';
    END IF;

    -- Prevent restoring a before value that is no longer
    -- valid under current authoritative proof.
    IF NOT EXISTS (
        SELECT 1
        FROM dq_demo_invoice_reference
        WHERE order_id = v_original.order_id
          AND invoice_amount_vnd =
              v_original.before_amount_vnd
    ) THEN
        RAISE EXCEPTION
            'Before value is not currently authoritative';
    END IF;

    WITH updated AS (
        UPDATE dq_demo_orders_current AS c
        SET amount_vnd = v_original.before_amount_vnd,
            row_version = c.row_version + 1,
            updated_at = clock_timestamp()
        WHERE c.order_id = v_original.order_id
          AND c.row_version = v_original.version_after
          AND c.amount_vnd =
              v_original.after_amount_vnd
        RETURNING c.order_id, c.row_version
    )
    INSERT INTO dq_demo_order_changes (
        request_id,order_id,change_kind,
        before_amount_vnd,after_amount_vnd,
        version_before,version_after,reverts_change_id,
        reason_code,evidence_ref,actor_id,approved_by
    )
    SELECT
        'req-rollback-O104-2',order_id,'ROLLBACK',
        v_original.after_amount_vnd,
        v_original.before_amount_vnd,
        row_version-1,row_version,
        v_original.change_id,
        'REVERT_BAD_EDIT','incident/INC-O104',
        'analyst-03','steward-03'
    FROM updated
    RETURNING change_id INTO v_compensating_change_id;

    IF v_compensating_change_id IS NULL THEN
        RAISE EXCEPTION
            'Cannot rollback: O104 state/version has changed';
    END IF;
END
$$;

COMMIT;
~~~

**Why check current state before reverting?** If someone already moved O104 to version 3 beforehand, `WHERE row_version = v_original.version_after` matches 0 rows, E3 is skipped, and the transaction aborts. That is **right behavior**: inspect the newer version before compensating.

**Why preserve E2?** Without E2, auditors could never explain why O104 temporarily carried 900,000 or poisoned downstream outputs during that window. **E3 does not erase E2**; it records explicitly that a later correction reversed E2.

**Demo limitation:** checking `NOT EXISTS` for prior rollbacks is helpful, yet production needs a **unique constraint/partial index or lock on the original change** to prevent two concurrent rollbacks:

~~~sql
-- Production schema suggestion; do not run on TEMP tables
-- if preserving the exact exercise fixture post-practice:
CREATE UNIQUE INDEX dq_demo_one_rollback_per_change
ON dq_demo_order_changes (reverts_change_id)
WHERE change_kind = 'ROLLBACK';
~~~

This index blocks two `ROLLBACK` events from **pointing at the same `change_id`**. If a rollback itself must be undone later, define a **forward correction** or explicit chain policy instead of ping-ponging infinitely.

### 13.1. Results After E3

~~~sql
SELECT order_id,amount_vnd,row_version
FROM dq_demo_orders_current
WHERE order_id IN ('O103','O104')
ORDER BY order_id;
~~~

| order_id | amount_vnd | row_version |
|---|---:|---:|
| **O103** | **125000** | **2** |
| **O104** | **90000** | **3** |

Current O103 preserves correction E1, while O104 is restored via E3.

## 14. PostgreSQL: Auditing and Verifying Post-Revert State

### 14.1. Event Chain Remains Intact

~~~sql
SELECT
    change_id,request_id,order_id,change_kind,
    version_before,version_after,
    before_amount_vnd,after_amount_vnd,
    reverts_change_id,reason_code
FROM dq_demo_order_changes
ORDER BY change_id;
~~~

Core output:

| change_id | order_id | kind | version | before | after | reverts_change_id |
|---:|---|---|---|---:|---:|---:|
| 1 | O103 | CORRECTION | 1 → 2 | 1,250,000 | 125,000 | NULL |
| 2 | O104 | CORRECTION | 1 → 2 | 90,000 | 900,000 | NULL |
| **3** | **O104** | **ROLLBACK** | **2 → 3** | **900,000** | **90,000** | **2** |

Sequential `change_id` values 1–3 reflect a **fresh demo session** with no other activity; real production IDs are not necessarily contiguous and must never substitute for contracted business timestamps or versions.

### 14.2. Reconciling Raw, Current, and Invoices

~~~sql
SELECT
    (SELECT COUNT(*)
     FROM dq_demo_orders_current) AS order_count,

    (SELECT SUM(amount_vnd)
     FROM dq_demo_orders_raw) AS raw_total_vnd,

    (SELECT SUM(amount_vnd)
     FROM dq_demo_orders_current) AS current_total_vnd,

    (SELECT SUM(invoice_amount_vnd)
     FROM dq_demo_invoice_reference)
         AS invoice_total_vnd,

    (SELECT COUNT(*)
     FROM dq_demo_orders_current AS c
     JOIN dq_demo_invoice_reference AS r
       USING (order_id)
     WHERE c.amount_vnd <> r.invoice_amount_vnd)
         AS current_mismatch_orders,

    (SELECT COUNT(*)
     FROM dq_demo_order_changes) AS change_events;
~~~

| order_count | raw_total_vnd | current_total_vnd | invoice_total_vnd | current_mismatch_orders | change_events |
|---:|---:|---:|---:|---:|---:|
| **6** | **2080000** | **955000** | **955000** | **0** | **3** |

**Never "edit" raw so `raw_total` equals `current_total`.** Raw differing from current is cleanly explained by **E1**, while E2/E3 net to zero on O104. If reporting both **raw quality** and **current quality**, publish two separate KPI series anchored to an explicit snapshot.

### 14.3. Checking Unbroken Before/After Chains

Every event on an order must carry `before_amount` equal to the preceding event's `after_amount` (apart from the initial version coming from raw). Verify via `LAG`:

~~~sql
WITH chain AS (
    SELECT
        order_id,change_id,version_before,version_after,
        before_amount_vnd,after_amount_vnd,
        LAG(version_after) OVER (
            PARTITION BY order_id
            ORDER BY version_after
        ) AS previous_version_after,
        LAG(after_amount_vnd) OVER (
            PARTITION BY order_id
            ORDER BY version_after
        ) AS previous_after
    FROM dq_demo_order_changes
)
SELECT
    order_id,change_id,
    CASE
        WHEN version_after <> version_before + 1
            THEN 'BROKEN_VERSION'
        WHEN previous_version_after IS NOT NULL
         AND version_before <> previous_version_after
            THEN 'VERSION_GAP'
        WHEN previous_after IS NOT NULL
         AND before_amount_vnd <> previous_after
            THEN 'BROKEN_AMOUNT_CHAIN'
        ELSE 'CHAIN_OK'
    END AS chain_check
FROM chain
ORDER BY order_id,version_after;
~~~

Demo output: **all three rows return `CHAIN_OK`**.

This validates **internal change-log consistency**, which alone cannot prove total integrity. If an out-of-band UPDATE altered current state **bypassing the log**, or someone deleted/forged a chain, this query could still pass. Production must reconcile **current version vs. last logged event**, first event vs. raw snapshot, DB privileges/triggers/CDC, and log integrity.

### 14.4. Cross-Checking Current State Against the Last Event

~~~sql
WITH last_event AS (
    SELECT DISTINCT ON (order_id)
        order_id,version_after,after_amount_vnd
    FROM dq_demo_order_changes
    ORDER BY order_id,version_after DESC
)
SELECT
    c.order_id,c.row_version,c.amount_vnd,
    l.version_after AS logged_last_version,
    l.after_amount_vnd AS logged_last_amount,
    CASE
        WHEN l.order_id IS NULL
         AND c.row_version = 1 THEN 'UNCHANGED_FROM_RAW'
        WHEN l.version_after = c.row_version
         AND l.after_amount_vnd = c.amount_vnd
            THEN 'CURRENT_MATCHES_LAST_EVENT'
        ELSE 'REVIEW_AUDIT_GAP'
    END AS audit_state_check
FROM dq_demo_orders_current AS c
LEFT JOIN last_event AS l
  USING (order_id)
ORDER BY c.order_id;
~~~

In the demo, O103 and O104 match their final events, while four untouched orders sit at version 1. In production, `UNCHANGED_FROM_RAW` is reliable only when **also verified against raw state** and bypass updates are blocked.

## 15. Reconstructing Past Versions Without Altering Current State

Audits do more than count events—they answer **"what was the value at version N?"**

Since raw corresponds to **version 1** here, each event adds a `version_after`. Reconstruct history:

~~~sql
WITH history AS (
    SELECT
        order_id,
        1::INTEGER AS row_version,
        amount_vnd,
        'RAW'::TEXT AS source_kind
    FROM dq_demo_orders_raw

    UNION ALL

    SELECT
        order_id,
        version_after AS row_version,
        after_amount_vnd AS amount_vnd,
        change_kind AS source_kind
    FROM dq_demo_order_changes
)
SELECT
    order_id,row_version,amount_vnd,source_kind
FROM history
WHERE order_id IN ('O103','O104')
ORDER BY order_id,row_version;
~~~

Output:

| order_id | row_version | amount_vnd | source_kind |
|---|---:|---:|---|
| O103 | 1 | 1250000 | RAW |
| O103 | 2 | 125000 | CORRECTION |
| O104 | 1 | 90000 | RAW |
| O104 | 2 | 900000 | CORRECTION |
| O104 | 3 | 90000 | ROLLBACK |

From this you can explain:

- **At O104 version 2**, the system held amount = 900,000.
- **At O104 version 3**, current amount is 90,000.
- **O103 v1** remains preserved even after O103 was cleanly fixed.

**Note:** a per-row version sequence does not replace **transaction time**. To reconstruct the whole table at *10:35 on Dec 10*, you need commit/recorded timestamps and snapshots/CDC across **all records**, accounting for concurrent transactions. Record-level logs without global timing cannot reconstruct **global database state**.

### 15.1. Event Logs and Snapshots Must Share Schema Versioning

Suppose next month `amount_vnd` changes type or splits into `net_amount` and `tax_amount`. Replaying old events onto a new schema cannot blindly stuff an old scalar into new columns. Maintain:

- Recorded **event schema version** and **mapping version**.
- Tested migration/replay adapters.
- Checkpointed snapshots; replay events following each checkpoint.
- Versioned hashes/manifests to compare replay outcomes.
- Preserved raw representations and units to prevent silent truncation on casts.
- Policies for **incompatible old events**: flag `REVIEW/NOT_REPLAYABLE` instead of truncating silently.

**Event sourcing is not immune to errors**: out-of-order replay, unmanaged schema changes, or duplicate events can produce divergent current state across runs.

## 16. Preventing Concurrent Lost Updates and Duplicate Requests

### 16.1. Optimistic Concurrency Control

Suppose two operators read O104 at version 2:

- Operator A wants to revert the error to 90,000.
- Operator B verified a new value, updated it per policy, and committed version 3 first.

If A issues an unguarded UPDATE, A **overwrites** B's newer valid fix. With a predicate guard:

~~~sql
UPDATE dq_demo_orders_current
SET amount_vnd = 90000,
    row_version = row_version + 1
WHERE order_id = 'O104'
  AND row_version = 2
  AND amount_vnd = 900000;
~~~

once the row reaches v3, **0 rows** match. The app must treat that as a **version conflict** and route to review—**never** report success.

**Checking version alone is not always enough.** Verify **full identity and expected old value**, especially across snapshot restores or multi-field edits. In multi-tenant systems, always include `tenant_id` or full composite keys in the update predicate.

### 16.2. Row Locks and Optimistic Locking Complement Each Other

- PostgreSQL `UPDATE` acquires a row write lock so concurrent updates serialize.
- `SELECT ... FOR UPDATE` locks rows when multiple preconditions must be checked before updating in one transaction.
- `WHERE row_version = expected` catches **stale client state** even when DB writes serialize.
- For multi-record/aggregate edits, consider **isolation levels, lock ordering, deadlocks, and write-skew**; one single row version cannot protect cross-table consistency.
- When retrying a transaction aborted by serialization/deadlock, **recompute conditions and proof on the fresh snapshot** instead of blindly reapplying the stale after value.

### 16.3. An Idempotency Key Is More Than a UNIQUE Constraint

In the audit table, `request_id` is `UNIQUE`, stopping **two events with the same `request_id`** from persisting. Yet to make an API genuinely **idempotent** under retries:

1. Client generates a **stable `request_id`** per remediation intent.
2. Server stores the **canonical request payload or versioned hash**.
3. On a duplicate `request_id`, compare payloads: **identical** → return the committed outcome without re-editing; **different payload** → return **CONFLICT**.
4. Persist result and state in the **same transaction** as the edit.
5. If still processing, return clear `IN_PROGRESS/RETRY_AFTER` semantics.
6. If the client times out post-commit, retries **query and return the committed change** rather than minting a new edit.

In the demo SQL, rerunning E1's exact transaction hits the version guard or `UNIQUE(request_id)` and **rejects**, acting as an **at-most-once DB guard** rather than full API idempotency. The Java section below demonstrates **returning the prior event when payload matches**.

### 16.4. One Request Mutating Multiple Fields

When editing `amount`, `currency`, and `tax` together:

- Model it as **one multi-field correction request**, validating the entire record holistically.
- Persist schema-versioned `before_image` and `after_image`, or per-field changes linked by `transaction_id`.
- Never allow `amount` to change while leaving old `currency`, producing a half-corrected record.
- Rollbacks must confirm **every related field** was untouched by valid edits since.
- Enforce elevated approval permissions for high-risk mutations.

Do not force the demo's single `amount_vnd` column onto every domain. It models one **atomic unit of change**, not a rule limiting corrections to one field.

## 17. SQL Transactions Do Not Undo External Side Effects

Suppose after E2, a consumer already pulled the event from a broker and built reports:

~~~text
Current DB: O104 = 900000 (E2 committed)
Message broker: "ORDER_UPDATED O104 amount=900000"
BI: Dec 10 snapshot holds inflated revenue
Payment API: may have triggered a payout/instruction from bad value
~~~

E3 resetting current DB back to 90,000 **does not automatically reverse** those external effects.

### 17.1. Transactional Outbox

A practical architecture:

1. Inside the **same DB transaction** as updating current state and inserting the change log, INSERT an **outbox event** referencing `change_id`.
2. A relay/consumer polls the outbox post-commit and publishes to the broker.
3. Downstream consumers rely on **event ID/idempotency keys** to absorb duplicates safely.
4. Once E3 commits, emit a **new compensating event** rather than trying to delete E2 from the broker.
5. Monitor **outbox lag, publish retries, dead letters, and downstream acks**.

Draft schema:

~~~sql
-- Architectural sketch; not required to run the three
-- TEMP transactions in the earlier exercise.
CREATE TEMP TABLE dq_demo_outbox (
    outbox_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    change_id BIGINT NOT NULL UNIQUE
        REFERENCES dq_demo_order_changes(change_id),
    topic_name TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    published_at TIMESTAMPTZ
);
~~~

For **atomicity**, the outbox INSERT must live inside the **change-creating transaction**, never after COMMIT. The table is shown for architecture; the earlier three SQL demo transactions did **not** write outbox rows.

### 17.2. When Downstream Has Irreversible Side Effects

- **BI reports:** backfill and issue versioned restatements.
- **Caches/search indices:** rebuild or upsert newer versions by event version.
- **ML feature stores:** fix feature snapshots and recompute model inputs with lineage.
- **Payment systems:** may require an approved **business refund/adjustment**; updating a data table will not un-send a bank transfer.
- **Customer emails/alerts:** you cannot erase recipients' memories; send an official correction notice and audit it.
- **External partners:** follow bilateral compensation protocols, acknowledgments, and SLAs.

Never mark a record "fully recovered" simply because the local DB matches while downstream consumers still serve stale values.

## 18. Backup, PITR, and Application Rollback: Not Interchangeable

| Mechanism | What it recovers | Limitation |
|---|---|---|
| **Application compensating change** | One targeted business edit with before/after and preconditions | Requires knowing the exact original change; does not auto-undo external effects |
| **CDC log** | Committed changes for replay/replication per config | Often lacks reasons/approvals; bounded retention |
| **Database backup** | Whole data snapshot at backup time | Too coarse to cleanly restore a single record |
| **WAL/PITR** | DB at any point covered by full backup+WAL | Overwrites/drops valid changes occurring after the restore target |
| **Versioned object storage** | Data lake objects/snapshots | Requires manifests and transform versions |
| **Business replay/rebuild** | Reconstruct outputs from raw + rule + reference snapshots | Depends on reproducibility and input completeness |

### 18.1. RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss window during disaster recovery.
- **RTO (Recovery Time Objective):** target elapsed time to restore service.

Both belong to **infrastructure disaster recovery**, unlike an operator reverting a single bad edit. Backups and PITR must undergo **regular restore drills**, checking data, permissions, schemas, encryption keys, indices, external links, and real elapsed recovery times.

### 18.2. Why Not PITR Production Back Before E2?

Because valid E1 happened before E2 and hundreds of other valid transactions likely committed after E2, restoring the entire DB before E2 **destroys valid work**. For localized errors like O104 with clear audit trails, a **compensating change** fits far better.

PITR fits **widespread corruption/accidental table drops** where neither current state nor audit logs remain trustworthy—and even then demands a plan to **reconcile/replay valid transactions** post-restore rather than hitting restore blindly without assessing blast radius.

## 19. Java 17: Simulating Current State, Audit, Version Guards, and Replay

The Java program below uses **nothing outside JDK 17** and reproduces all three events. It uses `record`, `Map`, and `synchronized apply` to demonstrate:

- **Raw** and **reference** stay immutable during the simulation.
- **Current** tracks `version` and mutates only when `expectedVersion` and `expectedBefore` match.
- Each change logs **command, before/after, before/after versions, and reverted event ID**.
- **Same `requestId` + same payload** → returns prior committed event; **same `requestId` + different payload** → throws conflict.
- Refuses rollback once current no longer matches the target change's version/after state.
- Prints totals and mismatches at each step to match the SQL exercises.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public final class AuditedCorrectionDemo {
    enum Kind { CORRECTION, ROLLBACK }

    record State(long amountVnd, int version) {}

    record Command(
        String requestId,
        String orderId,
        int expectedVersion,
        long expectedBefore,
        long proposedAfter,
        Kind kind,
        String revertsRequestId,
        String reasonCode,
        String evidenceRef,
        String actorId,
        String approvedBy
    ) {}

    record Change(
        long changeId,
        Command command,
        long beforeAmount,
        long afterAmount,
        int versionBefore,
        int versionAfter,
        Long revertsChangeId
    ) {}

    static final class Ledger {
        private final Map<String, Long> raw;
        private final Map<String, Long> invoice;
        private final Map<String, State> current =
            new LinkedHashMap<>();
        private final List<Change> events = new ArrayList<>();
        private final Map<String, Change> byRequest =
            new HashMap<>();

        Ledger(
            Map<String, Long> rawValues,
            Map<String, Long> invoiceValues
        ) {
            raw = Map.copyOf(rawValues);
            invoice = Map.copyOf(invoiceValues);
            for (var entry : rawValues.entrySet()) {
                current.put(entry.getKey(),
                    new State(entry.getValue(), 1));
            }
        }

        synchronized Change apply(Command cmd) {
            Change already = byRequest.get(cmd.requestId());

            // Idempotent replay: identical command does not duplicate.
            if (already != null) {
                if (!already.command().equals(cmd)) {
                    throw new IllegalStateException(
                        "Request ID reused with different payload");
                }
                return already;
            }

            State before = current.get(cmd.orderId());
            if (before == null) {
                throw new IllegalStateException(
                    "Unknown order: " + cmd.orderId());
            }
            if (before.version() != cmd.expectedVersion()
                    || before.amountVnd() != cmd.expectedBefore()) {
                throw new IllegalStateException(
                    "STALE_VERSION_OR_BEFORE_VALUE");
            }
            if (cmd.proposedAfter() <= 0
                    || cmd.proposedAfter() == before.amountVnd()) {
                throw new IllegalArgumentException(
                    "Invalid or no-op amount change");
            }
            if (cmd.evidenceRef() == null
                    || cmd.evidenceRef().isBlank()
                    || cmd.approvedBy() == null
                    || cmd.approvedBy().isBlank()) {
                throw new IllegalArgumentException(
                    "Missing evidence or approval reference");
            }

            Long revertsId = null;
            if (cmd.kind() == Kind.ROLLBACK) {
                Change original =
                    byRequest.get(cmd.revertsRequestId());
                if (original == null
                        || original.command().kind()
                            != Kind.CORRECTION
                        || !original.command().orderId()
                            .equals(cmd.orderId())
                        || original.afterAmount()
                            != cmd.expectedBefore()
                        || original.beforeAmount()
                            != cmd.proposedAfter()
                        || original.versionAfter()
                            != cmd.expectedVersion()) {
                    throw new IllegalStateException(
                        "Rollback target is not current");
                }

                for (Change e : events) {
                    if (e.revertsChangeId() != null
                        && e.revertsChangeId()
                            == original.changeId()) {
                        throw new IllegalStateException(
                            "Already compensated");
                    }
                }
                revertsId = original.changeId();

                // Demo: reconcile restored amount against invoice.
                if (invoice.getOrDefault(
                        cmd.orderId(), -1L)
                        != cmd.proposedAfter()) {
                    throw new IllegalStateException(
                        "Rollback amount not authoritative");
                }
            } else if (cmd.revertsRequestId() != null) {
                throw new IllegalArgumentException(
                    "Regular correction cannot carry revert ID");
            }

            // Accept reconciliation reason only when after amount
            // genuinely matches reference proof.
            if ("INVOICE_RECONCILED".equals(cmd.reasonCode())
                && invoice.getOrDefault(
                    cmd.orderId(), -1L)
                    != cmd.proposedAfter()) {
                throw new IllegalStateException(
                    "Invoice evidence mismatch");
            }

            Change event = new Change(
                events.size() + 1L,
                cmd,
                before.amountVnd(),
                cmd.proposedAfter(),
                before.version(),
                before.version() + 1,
                revertsId
            );

            current.put(cmd.orderId(),
                new State(cmd.proposedAfter(),
                    before.version() + 1));
            events.add(event);
            byRequest.put(cmd.requestId(), event);
            return event;
        }

        synchronized long rawTotal() {
            return raw.values().stream()
                .mapToLong(Long::longValue).sum();
        }

        synchronized long invoiceTotal() {
            return invoice.values().stream()
                .mapToLong(Long::longValue).sum();
        }

        synchronized long currentTotal() {
            return current.values().stream()
                .mapToLong(State::amountVnd).sum();
        }

        synchronized long mismatchCount() {
            return current.entrySet().stream()
                .filter(e ->
                    e.getValue().amountVnd()
                    != invoice.get(e.getKey()))
                .count();
        }

        synchronized State state(String orderId) {
            return current.get(orderId);
        }

        synchronized int eventCount() {
            return events.size();
        }

        synchronized long touchedOrders() {
            Set<String> ids = new HashSet<>();
            for (Change e : events) {
                ids.add(e.command().orderId());
            }
            return ids.size();
        }
    }

    static void printStatus(String label, Ledger ledger) {
        System.out.printf(Locale.ROOT,
            "%s total=%d mismatches=%d%n",
            label, ledger.currentTotal(),
            ledger.mismatchCount());
    }

    public static void main(String[] args) {
        Map<String, Long> raw = new LinkedHashMap<>();
        raw.put("O101", 120000L);
        raw.put("O102", 200000L);
        raw.put("O103", 1250000L);
        raw.put("O104", 90000L);
        raw.put("O105", 180000L);
        raw.put("O106", 240000L);

        Map<String, Long> invoices = Map.of(
            "O101", 120000L,
            "O102", 200000L,
            "O103", 125000L,
            "O104", 90000L,
            "O105", 180000L,
            "O106", 240000L
        );

        Ledger ledger = new Ledger(raw, invoices);
        System.out.printf(Locale.ROOT,
            "raw_total=%d invoice_total=%d%n",
            ledger.rawTotal(), ledger.invoiceTotal());
        printStatus("start", ledger);

        Command fix = new Command(
            "req-fix-O103-1","O103",1,1250000,125000,
            Kind.CORRECTION,null,"INVOICE_RECONCILED",
            "invoice/O103","analyst-01","steward-01"
        );
        ledger.apply(fix);
        printStatus("after_fix", ledger);

        // Demo a logged bad edit lacking business validation,
        // requiring a compensating change later.
        Command mistaken = new Command(
            "req-mistake-O104-1","O104",1,90000,900000,
            Kind.CORRECTION,null,"MANUAL_OVERRIDE",
            "ticket/T104","analyst-02","steward-02"
        );
        ledger.apply(mistaken);
        printStatus("after_mistake", ledger);

        Command undo = new Command(
            "req-rollback-O104-2","O104",2,900000,90000,
            Kind.ROLLBACK,"req-mistake-O104-1",
            "REVERT_BAD_EDIT","incident/INC-O104",
            "analyst-03","steward-03"
        );
        Change rollbackEvent = ledger.apply(undo);
        printStatus("after_rollback", ledger);

        State o103 = ledger.state("O103");
        State o104 = ledger.state("O104");
        System.out.printf(Locale.ROOT,
            "O103 amount=%d version=%d%n",
            o103.amountVnd(), o103.version());
        System.out.printf(Locale.ROOT,
            "O104 amount=%d version=%d%n",
            o104.amountVnd(), o104.version());
        System.out.printf(Locale.ROOT,
            "events=%d touched_orders=%d%n",
            ledger.eventCount(), ledger.touchedOrders());

        // Identical payload retry: does not create a 4th event.
        Change retried = ledger.apply(undo);
        System.out.println("replay_same_event="
            + (rollbackEvent.changeId() == retried.changeId()));

        // A new request using stale before/version must fail
        // instead of overwriting current v3.
        boolean staleRejected = false;
        try {
            ledger.apply(new Command(
                "req-stale-O104-3","O104",2,900000,80000,
                Kind.CORRECTION,null,"MANUAL_OVERRIDE",
                "ticket/stale","analyst-04","steward-04"
            ));
        } catch (IllegalStateException ex) {
            staleRejected = true;
        }
        System.out.println("stale_rejected=" + staleRejected);
    }
}
~~~

Expected output:

~~~text
raw_total=2080000 invoice_total=955000
start total=2080000 mismatches=1
after_fix total=955000 mismatches=0
after_mistake total=1765000 mismatches=1
after_rollback total=955000 mismatches=0
O103 amount=125000 version=2
O104 amount=90000 version=3
events=3 touched_orders=2
replay_same_event=true
stale_rejected=true
~~~

### 19.1. Crucial Durability Note for the Java Example

This Java demo models **business logic**, **not production audit persistence**:

- `synchronized` coordinates threads **only inside a single JVM instance**.
- In-memory `Map` and `List` **vanish on crash**, providing zero durability.
- Updating current then appending an event in RAM lacks **crash-atomicity**.
- Never cite an in-memory simulation as proof of transactionality, recovery, or audit security.
- Real implementations must use **JDBC transactions** or transactional storage with `commit/rollback` plus SQL constraints and permissions.
- Production also requires signed identities, authorization policies, tenant scope, schema versions, source reference versions, and outbox delivery.

Run this in-memory Java 17 demo with `javac AuditedCorrectionDemo.java` and `java AuditedCorrectionDemo` in any JDK 17 environment without external JDBC jars.

### 19.2. JDBC Transaction Sketch for Real PostgreSQL

Minimum sequence for a Java app using JDBC:

~~~java
// conn is a properly configured java.sql.Connection
// holding appropriate permissions.
conn.setAutoCommit(false);
try {
    // 1. Verify actor/approval and reference proof.
    // 2. SELECT row/version FOR UPDATE if needed.
    // 3. UPDATE ... WHERE id=? AND version=? AND old_value=?.
    // 4. Assert updateCount == 1.
    // 5. INSERT change event + unique request_id.
    // 6. INSERT outbox if external consumers exist.
    // 7. Validate constraints and commit.
    conn.commit();
} catch (Exception ex) {
    conn.rollback();
    throw ex;
} finally {
    conn.setAutoCommit(true);
}
~~~

This is an **illustrative control-flow skeleton**, not runnable standalone JDBC code: you still need a datasource, PreparedStatements, bind parameters, SQL exception handling, and the PostgreSQL driver. In production, manage transactions via explicit frameworks or unit-of-work boundaries and **never swallow exceptions** when `updateCount == 0`.

## 20. Auditing Is Part of Data Quality, Not Mere Logging

Key KPIs to monitor:

| KPI | Formula or unit | Meaning |
|---|---|---|
| **Committed corrections** | Count of committed correction events | Edit volume |
| **Compensating rollback count** | Count of committed rollback events | Indicator of wrong edits or revert volume |
| **Distinct touched records** | Distinct record keys with changes | Avoid conflating with event count |
| **Audit completeness** | Committed changes with valid logs / expected committed changes | Needs independent reconciliation |
| **Audit chain integrity** | Share of unbroken version/before-after chains | Does not prove post-edit business accuracy |
| **Idempotent retry success** | Duplicate requests recognized/answered properly / duplicate requests | Prevents duplicate mutations |
| **Version conflict rate** | Requests blocked by changed state / total requests | Detects stale clients |
| **Approval/evidence coverage** | Events with valid proof/auth / events requiring them | Prevents arbitrary edits |
| **Post-correction validity rate** | Edited records passing domain/checks / checkable edited records | Did fixes introduce new defects? |
| **Reference mismatch rate** | Records diverging from authoritative proof / reconcilable records | Verified accuracy |
| **Rollback latency** | Elapsed time from spotting bad edit to completing compensation | Remediation timeliness |
| **Downstream retest coverage** | Revalidated impacted systems/tables / expected impacted targets | Avoids fixing DB while leaving BI broken |
| **Uncompensated external side effects** | Unhandled side effects / side effects requiring handling | Remaining operational risk |
| **Restore test success/RTO/RPO** | Drill pass rate, elapsed time, and recovery point | Reliability of DR plans |

There is no single universal "post-fix quality score." A record with **complete audit metadata** can still carry the wrong number; conversely, a right value **without lineage** fails audit and recovery standards.

### 20.1. Concrete KPIs in Our Worked Example

| Metric | Initial raw | Current after E1 | Current after E2 | Current after E3 |
|---|---:|---:|---:|---:|
| **Total VND** | 2,080,000 | 955,000 | 1,765,000 | **955,000** |
| **Invoice-mismatched orders** | **1/6** | **0/6** | **1/6** | **0/6** |
| **Cumulative committed events** | 0 | 1 | 2 | **3** |
| **O103 version** | 1 | **2** | 2 | 2 |
| **O104 version** | 1 | 1 | **2** | **3** |
| **Cumulative distinct touched records** | 0 | 1 | 2 | **2** |

Record-level mismatch rate drops from **1/6 ≈ 16.67%** in raw to **0/6 = 0%** in final current state across reconciled orders. Never extrapolate "system-wide accuracy is 100%" from a six-row toy dataset or unchecked attributes.

### 20.2. Issue and Correction State Machine

An auditable workflow may define:

~~~text
DETECTED
  -> TRIAGED
  -> EVIDENCE_REQUESTED
  -> APPROVED_FOR_CORRECTION
  -> APPLYING
  -> COMMITTED
  -> REVALIDATED
  -> CLOSED

If bad edit discovered post-COMMITTED:
  -> BAD_CHANGE_CONFIRMED
  -> COMPENSATION_APPROVED
  -> COMPENSATED
  -> DOWNSTREAM_RECONCILED
  -> CLOSED_WITH_RESTATED_RESULT

Other states:
  PENDING_EVIDENCE
  REJECTED_REQUEST
  VERSION_CONFLICT
  QUARANTINED
  RECOVERY_BLOCKED
~~~

**Never equate `COMMITTED` with `RESOLVED`.** Committing proves only that the DB write finished; resolution requires **data reconciliation and downstream verification**.

## 21. Access Control, Security, and Audit Logs

Audit trails often hold sensitive information: editors, customer IDs, monetary figures, supporting documents, and timestamps. Protecting them is part of system design.

### 21.1. Data Minimization and Access Control

- Apply **RBAC/ABAC** to edit permissions by source, data class, and environment.
- Separate **requester**, **approver**, and **executor** roles based on materiality.
- Require **two-person approval** and conflict-of-interest checks for financial/identity fields.
- Store **evidence references** instead of embedding whole invoices, secrets, or IDs inside plaintext logs.
- Mask/restrict sensitive before/after reads; store hashes or encrypted payloads per policy while keeping authorized recovery feasible.
- Configure retention, backups, and erasure rules aligned with legal/privacy mandates.
- Never trust client-supplied `actor_id` without server-side verification; bind authenticated identity.
- Separate **audit INSERT** rights from **audit UPDATE/DELETE** rights and alert on privileged activity.

### 21.2. Do Hash Chains Prevent Log Tampering?

A **hash chain** across events can help detect tampered history when paired with a **trusted anchor**:

\[
h_i=H(h_{i-1}\parallel \mathrm{canonicalEvent}_i).
\]

Yet a hash chain helps only if:

1. Canonicalization is stable across schema/versions.
2. Hashes anchor in a location or mechanism **that cannot be rewritten alongside the log**.
3. Signing/HMAC keys are protected with rotation and revocation governance.
4. Periodic verification runs, alerting on chain breaks, with verification material retained.

**Simply adding a SHA-256 column beside the payload proves no immutability** if an actor with privileges can modify both payload and hash together. Nor should raw secrets or unprotected PII enter logs just for completeness.

## 22. Production Procedure for Handling a Bad Correction

~~~mermaid
flowchart TD
    A["Detect wrong current state / rollback request"] --> B["Verify finding and scope"]
    B --> C["Read raw, change log, reference, downstream lineage"]
    C --> D{"Original change and truth clear?"}
    D -- "Not yet" --> U["HOLD / PENDING_EVIDENCE"]
    D -- "Clear" --> E["Verify permissions and approval"]
    E --> F["Check current expected version/old value"]
    F --> G{"State still safe to undo?"}
    G -- "No" --> H["VERSION_CONFLICT / forward correction review"]
    G -- "Yes" --> I["DB transaction: update + compensating event + outbox"]
    I --> J["Re-run validity/accuracy/consistency/uniqueness rules"]
    J --> K{"Recheck PASS?"}
    K -- "No" --> L["QUARANTINE + continue investigation"]
    K -- "Yes" --> M["Downstream replay/backfill/restatement"]
    M --> N["Compare metrics, close incident, audit review"]
    U --> N
    H --> N
    L --> N
~~~

Recommended sequence:

1. **Contain:** identify affected records, sources/tenants/partitions, and how far changes propagated.
2. **Freeze evidence:** snapshot raw state, logs, tickets, approvals, references, and impacted outputs.
3. **Verify authority:** confirm truth at business effective time and check for overlapping edits.
4. **Select action:** transaction rollback if uncommitted; compensating change if committed; forward correction if newer versions exist; PITR only for widespread damage with a recovery plan.
5. **Enforce idempotency/concurrency:** expected before/version, request ID, conflict handling.
6. **Execute atomically:** update current + change log + outbox together if in one DB.
7. **Rerun quality rules:** completeness, validity, accuracy, consistency, uniqueness, timeliness, and referential integrity.
8. **Reconcile aggregates:** sums, counts, joins, invoices/references, and correction deltas.
9. **Recover downstream:** backfill, correction events, restatements, owner notifications.
10. **Close the loop:** postmortem root cause, new guards/tests so similar editing errors do not recur.

### 22.1. Hard Gates Before Publishing

Certain issues **must stop before corrupting reports**:

- Corrected amount diverges from authoritative documents beyond approved tolerances.
- Beneficiary/customer ID fails reference check.
- Correction breaks business-key **uniqueness**.
- Correction produces dangling foreign keys.
- Missing critical events/partitions or timestamp edits inverting business event sequences.
- Missing required approvals for material data classes.

When a hard gate FAILS, choose **uncommitted transaction rollback**, **quarantine**, or **blocked publish** instead of committing now and fixing later.

## 23. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Running UPDATE without before/version guards | Lost updates, overwriting newer edits | Expected version + before value |
| Updating current then writing audit in a separate transaction | State changes without audit trace | Atomic transaction |
| Deleting audit events after a bad edit | Erases evidence and history | Append-only compensation |
| Running `ROLLBACK` after `COMMIT` | Undoes nothing | Compensating transaction |
| Restoring an entire table to fix one order | Wipes valid corrections on other orders | Revert exact change/record |
| Undoing E2 after O104 gained a valid v3 | Overwrites newer truth | Version guard; forward correction |
| Treating a ticket/approval as accuracy proof | Authorized users still make typos | Reconcile against authoritative sources |
| Missing request ID | Retries create duplicate corrections | Stable idempotency key + payload check |
| Accepting same request ID with altered payload | Inconsistent history | Return CONFLICT, never auto-reuse |
| Auditing current DB while ignoring downstream | BI/broker retains bad numbers | Outbox + lineage + replay |
| Treating backups as audit logs | Unknown who edited or why | Store before/after/evidence |
| Treating CDC as full business approval | Lacks reasons and owners | Separate business audit |
| Checking total money only without per-record diffs | Offsetting errors stay hidden | Record-level reconciliation |
| Collapsing every edit into one incident count | Obscures affected records and findings | Count at exact grain |
| Omitting source/tenant/version | Merges wrong entities | Composite identity + snapshot |
| Unversioned event schemas | Replay breaks newer layouts | Tested migration adapters |
| Logging plaintext PII and documents widely | Sensitive data exposure | ACLs, encryption, references, retention |
| Editing raw to match current | Erases source error proof | Immutable raw, versioned canonical |
| Ignoring late arrivals | Fixes break once real data arrives | As-of + CDC + provenance |
| Never rehearsing restores | Backups fail when needed | DR drills and RTO/RPO checks |
| Marking CLOSED at COMMIT | Downstream stays broken | Revalidation + reconciliation |

## 24. Hands-On Exercises

A data team manages three orders in a current table. Initial raw snapshot and reference values:

| Order | Raw amount (VND) | Initial reference |
|---|---:|---:|
| **O201** | **500,000** | **50,000** |
| **O202** | **750,000** | **750,000** |
| **O203** | **100,000** | **100,000** |

Each order starts at **version 1**. Three sequential events occur:

- **E1:** O201 is validly fixed with evidence from **500,000 to 50,000**, v1→v2.
- **E2:** O202 is mistakenly edited from **750,000 to 700,000**, v1→v2.
- **E3:** following an approved reference update, O202 is **validly fixed from 700,000 to 760,000**, v2→v3. Reference for O202 **is now 760,000**. E3 is a **forward correction**, not a `ROLLBACK` to v1.

### Questions

1. Calculate initial raw total and initial count of records mismatching reference.
2. Calculate current total after E1, E2, and E3.
3. What values/versions appear in the final current table for O201, O202, and O203?
4. How many **change events** and how many **distinct touched orders** exist?
5. If a worker tries to undo E2 by resetting O202 back to **750,000** after E3, why must it be rejected?
6. Once O202 is at v3, how many rows does `WHERE version=2 AND amount=700000` affect?
7. Should E3 `DELETE` event E2 from the audit log? Why or why not?
8. If current UPDATE commits yet audit INSERT fails, what outcome should a sound transaction produce?
9. Explain the difference among pre-commit `ROLLBACK;`, post-commit compensating changes, and PITR.
10. If a retry of E3 reuses the **same request ID with a different amount**, how should the API respond?
11. If E3 fixed current state yet a BI report previously consumed 700,000, what must the recovery process do?
12. Write skeleton SQL combining **expected version + old value guard**, audit insert, and transaction.
13. List at least 12 metadata attributes on a change event enabling explainability six months later.
14. Name at least five automated tests for correction/rollback mechanics.
15. If no invoice or authoritative proof remains to confirm a financial record's after value, may you automatically revert to the raw before value?
16. Calculate raw and final mismatch rates over the three orders against their contemporaneous references; why can you not extrapolate this to organization-wide quality?
17. When one correction touches 50 records in a batch, how do **change request count**, **change event count**, **affected-record count**, and **root-cause incident count** differ?
18. Sketch an idempotent replay design when a request times out right after DB commit.

### 24.1. Suggested Answers

**Question 1.** Raw total:

\[
500000+750000+100000=\boxed{1350000\text{ VND}}.
\]

Initial reference total \(\,50000+750000+100000=\boxed{900000\text{ VND}}\). Only **O201** diverges, giving **1/3 ≈ 33.33%** mismatched sample records.

**Question 2.**

- After E1: \(\,1350000-(500000-50000)=\boxed{900000}\).
- After E2: \(\,900000-(750000-700000)=\boxed{850000}\).
- After E3: \(\,850000+(760000-700000)=\boxed{910000}\) VND.

**Question 3.**

| Order | Final current | Version |
|---|---:|---:|
| O201 | **50,000** | **2** |
| O202 | **760,000** | **3** |
| O203 | **100,000** | **1** |

**Question 4.** **3 change events**; **2 distinct touched orders** (O201 and O202). O202 has two events; O203 was untouched.

**Question 5–6.** E2 ended at version 2, yet E3 already moved to version 3 **backed by the newly verified reference value**. Blindly reverting to v1=750,000 overwrites valid correction E3 and creates a new discrepancy. The guard `version=2 AND amount=700000` matches **0 rows**, returning VERSION_CONFLICT for investigation without incrementing versions blindly.

**Question 7.** **No.** Retain E2 to explain why current temporarily read 700,000 and why reports consumed it. E3 records a new event linking lineage to the issue and updated reference.

**Question 8.** Both **UPDATE and INSERT must roll back**. Committing current state after audit INSERT fails breaks atomicity. Inside one PostgreSQL transaction, throwing an exception aborts cleanly; the application issues ROLLBACK.

**Question 9.** Pre-commit `ROLLBACK` cancels uncommitted mutations; compensating changes append a **new post-commit event** restoring current state with history; PITR restores the entire DB to a backup/WAL point, spanning wide scope and risking loss of valid post-checkpoint changes if misused.

**Question 10.** **CONFLICT**, because `request_id` was reused with a **different payload**. Same request ID + identical payload → return the prior committed result without creating a new event. Compare canonical payloads or versioned hashes rather than checking request IDs alone.

**Question 11.** Identify reports using O202 v2, trace downstream lineage, generate replacement reports or restatements per policy, refresh caches/marts, record `supersedes_report_id`, notify owners, and reconcile post-backfill totals/versions.

**Question 12.** Architectural sketch:

~~~sql
BEGIN;

-- Application/DO block must verify update affected exactly 1 row.
WITH changed AS (
    UPDATE orders_current
    SET amount_vnd = 760000,
        row_version = row_version + 1
    WHERE order_id = 'O202'
      AND row_version = 2
      AND amount_vnd = 700000
    RETURNING order_id,row_version
)
INSERT INTO changes (
    request_id,order_id,before_amount,after_amount,
    version_before,version_after,reason,evidence_ref
)
SELECT
    'req-O202-E3',order_id,700000,760000,
    row_version-1,row_version,
    'REFERENCE_UPDATED','invoice/O202-v2'
FROM changed;

-- Do not COMMIT unless exactly 1 change log row persisted,
-- actor/approval passed, and downstream outbox aligns.
COMMIT;
~~~

This is an **architectural sketch**, not standalone runnable SQL (assumes `orders_current` and `changes` tables exist). Production requires assertions for `UPDATE count == 1` and `INSERT audit count == 1`, permissions, unique request IDs, and full metadata. Full transactional SQL with `RAISE EXCEPTION` appears in sections 10–13.

**Question 13.** Example: `change_id`, `request_id`, `tenant_id`, `source_system`, `record_id`, `field_path`, `before_value`, `after_value`, `unit`, `row_version_before`, `row_version_after`, `reason_code`, `evidence_ref`, `reference_version`, `actor_id`, `approved_by`, `recorded_at`, `business_effective_at`, `rule_version`, `schema_version`, `reverts_change_id`, `incident_id`, `result_version`, `downstream_retest_id`.

**Question 14.** Minimum tests: `updateCount == 0` aborts/rolls back; audit UNIQUE failure rolls back current update; duplicate request does not emit extra event; stale version blocks overwrite; reverting an already-reverted change fails; after value disagreeing with proof fails; chain continuity and current-last-event consistency hold; multi-field edits stay atomic; outbox relays handle duplicates; replay across older schema versions works; PITR restore rehearsals succeed.

**Question 15.** **Do not automate.** The before value is not guaranteed true—it might itself have been defective. Mark `PENDING_EVIDENCE`, restrict downstream consumption, and locate authoritative proof or an owner sign-off matching risk tolerance.

**Question 16.** Against initial references, raw mismatched O201: **1/3 = 33.33%**. After E3 and the valid O202 reference update to 760,000, current O201/O202/O203 all match active references: **0/3 = 0%**. Those three sample rows reflect only verified attributes and cannot represent accuracy across other sources, fields, or unverified data.

**Question 17.** A batch fix may count as **1 change request**, **multiple change events** if logged per row, **50 affected records**, and **1 root-cause incident** if caused by one source bug. Always declare denominators and grains rather than equating 50 events with 50 incidents.

**Question 18.** Client keeps `request_id` constant; server looks up prior request, confirms **matching payload**, and returns stored `change_id/status` from DB without mutating state again. If unseen, persist state+audit+outbox in **one transaction** guarded by UNIQUE request ID and expected version. On timeout, retries read the committed record or wait on in-flight status; same key with different payload returns CONFLICT.

## 25. Implementation Checklist

- [ ] Clearly separate **raw/source, canonical/current, audit ledger, and findings**.
- [ ] Keep **raw immutable/versioned**; never edit raw merely to pass checks.
- [ ] Capture **actor, approver, reason, evidence, before/after, timestamps, and scope**.
- [ ] Enforce **record/business key, tenant/source, and `row_version`**.
- [ ] Guarantee **UPDATE current + INSERT audit** share one transaction, verifying single-row updates.
- [ ] Enforce **idempotency key + payload comparison + UNIQUE guard** for retries.
- [ ] Enforce **expected version + old value guard** for concurrency.
- [ ] Separate **uncommitted transaction rollback** from **post-commit compensating changes**.
- [ ] Require rollbacks to link **original change and current evidence** without overwriting newer versions.
- [ ] Define policies for **multi-field rollbacks, multi-record edits, and external side effects**.
- [ ] Run audit chain checks, current-last-event reconciliation, and controls against **bypass updates**.
- [ ] Persist **schema/rule/reference versions and snapshot/as-of** metadata for replay.
- [ ] Implement **outbox/retry/consumer idempotency** when external systems consume updates.
- [ ] Enforce **approvals, access controls, PII minimization, and retention**.
- [ ] Rehearse **restore/PITR**, measuring RPO/RTO and emergency recovery procedures.
- [ ] Re-evaluate **validity/accuracy/consistency/uniqueness/completeness/timeliness** and referential links.
- [ ] Track **event counts, distinct touched records, rollback latency, audit coverage, and downstream readiness**.
- [ ] Support **backfill, restatement, and rollback/recovery reports** with owners and evidence.

## 26. Takeaways

- **Fixing current state alone is not enough:** you must explain **old value, new value, editor, rationale, and supporting proof**.
- **Immutable raw/source**, versioned current state, and before/after audits are three distinct layers; never collapse them into history-destroying UPDATEs.
- **Audit logs do not prove business accuracy**; you still need invoice/source reconciliation and rerun quality rules.
- **Current mutations and audit writes must be atomic.** If audit insert fails, current update must never commit.
- **Post-commit, rollback is a compensating event**, never deleting bad events or calling `ROLLBACK;` in a fresh transaction.
- **Version + expected old value** stops overwrites of newer valid edits; identical `request_id` + payload executes only once.
- **Count at exact grain:** change events differ from touched records, findings, and root incidents.
- The walkthrough recorded **3 events across 2 orders**: raw total **2,080,000**, post-E1 **955,000**, post-mistake-E2 **1,765,000**, and post-E3 back to **955,000 VND**, keeping O103 fixed and untouched by E3.
- **Backup/PITR, CDC, change logs, and data lineage** solve distinct problems and work together when recovering data and consumers.
- The remediation loop only closes once **current state, audits, references, and downstream outputs** pass checks and affected reports are reissued with versions.

In **DATA_QUALITY**, tracking edit history and supporting recovery after wrong edits turns risky manual patching into a **verifiable, explainable, recoverable workflow**. When every correction preserves before/after state, permissions, evidence, versions, and revalidation outcomes; every bad edit is cleanly offset by a guarded compensating event; and downstream ripples are managed, systems fix defects without sacrificing **completeness, validity, accuracy, consistency, uniqueness, or timeliness**.
