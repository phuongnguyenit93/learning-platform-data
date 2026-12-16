# Reprocessing Data After Fixing Rules or Reference Data

An order record was sent to **quarantine** because `amount_vnd=0` was flagged invalid by the old rule. After the business confirmed that **free sample orders** are allowed to have value 0, the rule was updated. Another record was quarantined because delivery code `PICK_UP` did not exist in the reference table; after the data owner approved the mapping `PICK_UP → PICKUP`, that record can also become valid.

Should we rerun the entire pipeline and overwrite current results? **Not by default.** Without controlling rule versions, reference table versions, affected record scope, and idempotency, a rerun can **duplicate orders, rewrite historical results untraceably, corrupt records that were already right, or erase proof of the original error**.

The lesson **"Reprocessing Data After Fixing Rules or Reference Data"** belongs to the **Invalid Data Handling** chapter of the **DATA_QUALITY** module. The module evaluates quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than mere format checks; learners practice profiling, rules/metrics, anomaly detection, error record management, pipeline monitoring, and quality controls with **SQL/Java**. The focus here is turning remediation into a **scoped, versioned, reconciled, and auditable replay workflow**.

> **Principle:** **Fixing a rule does not automatically make old data valid; fixing reference data does not automatically authorize rewriting history.** Reprocess only records eligible under the approved change; preserve raw inputs and prior evaluation outcomes, and verify new outcomes before publication.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **retry**, **reprocess/revalidate**, **replay**, **backfill**, and **restatement**, selecting the right operation for each incident.
2. Identify records affected by **validation rule changes**, **reference mappings**, **source data fixes**, or **pipeline logic fixes**.
3. Design **immutable raw storage, reasoned quarantine, rule/reference versions, attempt history, and current decisions**.
4. Apply **event-time effective dating**, avoiding mistakenly applying a new reference table to historical data outside its effective window.
5. Build a **replay plan** with owner, approval, exact key list, dry-run, blast-radius limits, batching, and rollback.
6. Practice PostgreSQL SQL to create state and audit tables, scope queries, ambiguous-mapping detection, re-evaluation, and safe upserts.
7. Practice Java 17+ to demonstrate versioned validation and result updates with monotonic **generation** to prevent stale retries from overwriting newer decisions.
8. Reconcile **raw → accepted/quarantine → published**, verifying business keys and monetary totals to catch lost or duplicated data.
9. Design **quality gates, alerts, runbooks, and regression tests** after a rule or reference change.
10. Solve quantitative exercises and edge cases where records must remain quarantined even after a rule change.

## 2. Five Operations Commonly Lumped Together as "Rerunning"

| Operation | Typical condition | Essence | Risk if done wrong |
|---|---|---|---|
| **Retry** | DB/API connection timeout; logic and input unchanged | Re-execute the **same work** with an idempotency key | Duplicate transactions/rows if writes are non-idempotent |
| **Revalidate / reprocess** | New rule or reference version approved | Re-evaluate the **same raw input** under the selected version | Overwrites old audit trail, changes conclusions out of scope |
| **Replay** | Need to rerun events or steps from an immutable source/log | Recompute results from stored events | Reverses CDC order, duplicates side effects |
| **Backfill** | Fill missing data or recompute historical periods | Load/recompute a controlled time range | Mixes new batches with history, skewing reports |
| **Restatement** | Published outputs require adjustment after verification | Publish a **revised version** and reconcile consumers | Overwrites old reports, breaks accountability |

In operations, **reprocess** is sometimes called **replay** when it reuses raw events. However, contracts and logs must explicitly specify **inputs, versions, and side effects**; never rely on a job's name to prove safety.

### 2.1. Separate Reprocessing from Source Remediation

If `source_customer_id` is empty, relaxing the validation rule to allow blanks **is not necessarily right**. The record may need the **source to supply the missing ID**, sit in quarantine meantime, and then replay from the new raw version with full lineage. Conversely, if `amount>0` was **wrong for free samples**, fixing the rule makes sense **without editing raw**.

Common cases:

- **Buggy rule:** fix rule logic/version and revalidate affected records.
- **Missing/wrong reference:** update catalog, verify effective dates, and reprocess records using that code.
- **Wrong raw:** accept authoritative fixes (correction events, CDC, or new versions) instead of silently UPDATing raw records.
- **Buggy transform:** replay/rebuild outputs, which may impact **previously ACCEPTED rows**, not only quarantine.
- **Business policy change:** determine whether it is **retroactive** or forward-only; never blindly apply new rules to the past.

## 3. Running Example: Two Distinct Errors Remediated Differently

Suppose source `WEB` sends **5 order events** for tenant `T1` on day D; each event has a unique `event_id` corresponding to one order in this example. All amounts are **integer VND**, never floating-point numbers.

| Event | Order | `amount_vnd` | `promo_type` | `delivery_method_raw` | Initial issue |
|---|---|---:|---|---|---|
| E101 | O101 | 120,000 | `NONE` | `STANDARD` | No error |
| E102 | O102 | 0 | `FREE_SAMPLE` | `STANDARD` | Rule v1 rejects zero amount |
| E103 | O103 | 250,000 | `NONE` | `PICK_UP` | Mapping v1 does not recognize code |
| E104 | O104 | −5,000 | `NONE` | `STANDARD` | Negative value invalid per contract |
| E105 | O105 | 50,000 | `NONE` | `EXPRESS` | No error |

**During initial processing:**

- `rule-v1` requires `amount_vnd > 0`.
- `map-v1` covers `STANDARD` and `EXPRESS`, not `PICK_UP`.
- Outcome: **2 ACCEPTED** (`E101,E105`), **3 QUARANTINED** (`E102,E103,E104`).

After business-owner approval:

- `rule-v2` permits `amount_vnd=0` **only when** `promo_type=FREE_SAMPLE` is verified valid.
- `map-v2` maps `PICK_UP → PICKUP` with an effective range covering E103's `event_at`.
- `E104` **remains invalid**: negative amounts are not exempted.

**Expected outcome after properly scoped replay:**

| Metric | Before | After | Note |
|---|---:|---:|---|
| Total raw events | 5 | 5 | Raw stays intact, nothing deleted |
| Accepted | 2 | 4 | E102, E103 move to accepted |
| Quarantine | 3 | 1 | E104 stays quarantined |
| Total `accepted + quarantine` | 5 | 5 | Event count conserved |
| Total accepted amount | 170,000 VND | 420,000 VND | 120,000 + 0 + 250,000 + 50,000 |
| New events created by replay | 0 | 0 | No fake source events created |
| Times E104 is falsely "cleaned" | 0 | 0 | Never loosen rules to hide errors |

**Do not compare `sum(raw.amount_vnd) = 415,000` with `sum(accepted.amount_vnd) = 420,000` and blame transform bugs:** raw contains `E104 = −5,000`, which is legitimately quarantined. Reconcile the **exact same accepted key set** across layers and track quarantine amounts separately rather than comparing out-of-context sums.

## 4. Old Decisions Must Be Preserved for Explainability

For the same event `E102`:

```text
Raw E102: amount=0, promo_type=FREE_SAMPLE  (unchanged)

Attempt run-001:
  rule_version=rule-v1
  reference_version=map-v1
  decision=QUARANTINED
  reason=NON_POSITIVE_AMOUNT

Attempt run-002:
  rule_version=rule-v2
  reference_version=map-v2
  decision=ACCEPTED
  reason=OK
  supersedes previous decision (in current state)
```

Two different attempts **are not two raw records**. The old decision remains accurate under the **old evaluation contract**, while current state reflects the **newly approved effective decision**. Deleting run-001 logs would destroy your ability to explain why E102 was previously absent from reports or which version a consumer observed.

### 4.1. Do Not Label Every Past Status as "Wrong"

A transaction may have been rightly rejected under **the legal or policy rules active at that time**. Next week's rule allowing the case **does not mean** retroactive application is permitted. Distinguish:

- **Technical bug fix:** the rule contradicted existing policy → designated history may be replayed.
- **Business policy change:** validity conditions change from an effective date → usually forward-only.
- **Reference table fix:** a valid existing value lacked mapping, or a new code became valid only from launch day.
- **Source error fix:** new record carries correction proof while preserving old raw versions for audit.

**Retroactive approval** should record `effective_from`, `approved_by`, `approval_ref`, and business justification—not a global "apply latest to all" flag.

## 5. Defining Scope: Right Root Cause, Exact Keys, Right Period

A replay plan must contain at minimum:

```text
plan_id
tenant_id, source_system, affected_dataset
reason_code / change_ticket
old_rule_version, new_rule_version
old_reference_version, new_reference_version
source_snapshot_id / raw input hash
business_window_start/end, as_of
explicit event keys or reproducible snapshot query
planned_generation / run_id (unique)
expected_target_count
approved_by, approved_at, execution_deadline
dry_run_report_ref, blast_radius
publication_mode, recovery_plan, consumer_impact
```

**Never run `WHERE status='QUARANTINED'` blindly to replay everything.** Quarantine mixes unrelated errors: missing keys, negative amounts, missing references, schema failures, insufficient proof. Pushing everything through a new rule creates noise, overwrites unrelated states, and widens blast radius.

### 5.1. Building a Reproducible Affected Set

In our example, the replay scope is:

```text
(T1,WEB,E102) <- rule NON_POSITIVE_AMOUNT fixed conditionally
(T1,WEB,E103) <- reference UNKNOWN_DELIVERY_METHOD added
```

`E104` stays outside the plan and is not "fixed" by the new rule. Conversely, when a defect impacts **previously accepted records**—for example, a wrong mapping across 1 million orders—the scope must cover both affected accepted and quarantined records; never assume only quarantined data needs reprocessing.

**Event keys** need a namespace such as `(tenant_id,source_system,event_id)`. If using `order_id` in CDC, one order may validly produce multiple events/versions; replaying by `order_id` alone ceases to target a single event. Always respect **source grain**.

### 5.2. Preflight Gates Before Execution

1. **Ownership:** no concurrent job is mutating the same key set or current snapshot.
2. **Approval:** rule/reference versions, effective dates, and retroactive scope are approved.
3. **Raw availability:** every planned key exists under the right source snapshot with expected raw payload/hash.
4. **Reference quality:** each raw code and effective timestamp yields **0 or 1 valid mapping**, with zero overlapping ranges; 0 indicates missing reference, while >1 indicates **ambiguity**.
5. **Key consistency:** no duplicate raw retries remain split into multiple events; source event sequence (if present) is preserved.
6. **Dry run:** compare old/new status, reasons, and canonical values; enforce thresholds on changed rows and monetary impact.
7. **Impact:** identify affected consumers, reports, fact partitions, and access rules.
8. **Rollback:** preserve prior current/versions, recovery steps, and restatement plan.
9. **Observability:** track run ID, owner, progress, errors, and idempotent retry capability.

If any gate **cannot be measured**, preflight outcome is `UNKNOWN/BLOCK_REPLAY`—never treat unmeasured as "no errors."

## 6. Reference Data Must Be Joined by Effective Time

Suppose `PICK_UP` is added:

| `mapping_version` | `source` | `raw_code` | `canonical` | `valid_from` | `valid_to` |
|---|---|---|---|---|---|
| map-v1 | WEB | STANDARD | STANDARD | 2026-01-01 | ∞ |
| map-v1 | WEB | EXPRESS | EXPRESS | 2026-01-01 | ∞ |
| map-v2 | WEB | STANDARD | STANDARD | 2026-01-01 | ∞ |
| map-v2 | WEB | EXPRESS | EXPRESS | 2026-01-01 | ∞ |
| map-v2 | WEB | PICK_UP | PICKUP | 2026-12-01 | ∞ |

Since E103 has `event_at=2026-12-09`, mapping v2 **is effective**. Yet a `PICK_UP` event from November must not be auto-mapped using a row effective **from Dec 1** without retroactive approval.

### 6.1. Event Time Differs from Processing Time

- `event_at`: business timestamp of the event, used to select effective references.
- `ingested_at`: system receipt timestamp, used to track latency.
- `evaluated_at`: timestamp when the rule ran.
- `approved_at`: timestamp when an authorized person approved the change.
- `as_of`: frozen data/reference cutoff pinned for the run.

**Never substitute `NOW()` for `event_at` in SCD joins** when business semantics call for checking validity **at event time**. If a rule explicitly requires "account status at settlement time" instead of event time, state it in the contract rather than applying one rule blindly everywhere.

### 6.2. Multiple Matching Reference Rows Is a Bug, Not a Convenience

If the same `raw_code` and mapping version contain **two overlapping effective ranges**, a regular JOIN can **duplicate raw events**, multiplying fact rows. Never mask this with `LIMIT 1` or `MAX(valid_from)`. Fail with `AMBIGUOUS_REFERENCE` or route to `REVIEW`, fix the SCD/constraints, and only then rerun.

**Syntactically valid references are not automatically semantically right.** Catalog owners must verify `PICK_UP` genuinely means `PICKUP`, not merely accept look-alike strings.

## 7. Processing Model: Raw, Attempt History, and Current Decision

Maintain three layers:

```text
RAW EVENTS (immutable)
    │
    ├── attempt run-001 -> old rule/ref -> QUARANTINED/ACCEPTED
    │
    ├── attempt run-002 -> new rule/ref -> QUARANTINED/ACCEPTED
    │
    ▼
CURRENT DECISION (1 row / raw event per namespace)
    │
    ├── ACCEPTED view / curated output -> publication
    └── QUARANTINE view / queue -> owner, repair, future replay
```

### 7.1. Raw Is Evidence, Not an Ad-Hoc Editable Output

Preserve original `payload`, source identity, event time, and fingerprint/hash. When the source fixes an error, create a **versioned revision** or source correction event without destroying the original record. Hashes detect altered raw inputs, provided canonicalization rules and covered fields are themselves versioned.

### 7.2. Attempt History Is Append-Only

Each `(run_id,source event key)` has exactly **one outcome**. Retrying the same run returns the same result without **appending a second attempt**; running a new policy spawns a new run with different rule/reference versions.

### 7.3. Current Decision Must Never Be Overwritten by Stale Retries

A current record holds **one active state**; use a monotonically increasing `generation` per publication so that:

```text
run-001 -> generation=1 -> QUARANTINED
run-002 -> generation=2 -> ACCEPTED
retry run-001 -> generation=1 -> MUST NOT revert ACCEPTED back to QUARANTINED
```

Generation is a **stale-overwrite guard**, not a replacement for approval or scope checks. In distributed systems, coordinate generation, transactions, and database concurrency controls; **never trust job completion order** as decision order.

## 8. PostgreSQL: Immutable Source Storage and Versioned Reference Tables

Examples target **PostgreSQL 15+**; the DDL illustrates required contracts. Production deployments must add append-only permissions, locking/partitioning, checksums, effective-date exclusion constraints, retention, and role-based access control.

### 8.1. Raw Events at Source Grain

```sql
CREATE TABLE dq_raw_order_event (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    amount_vnd NUMERIC(20,0),
    promo_type TEXT,
    delivery_method_raw TEXT,
    raw_payload_hash TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id),
    CHECK (BTRIM(tenant_id) <> ''),
    CHECK (BTRIM(source_system) <> ''),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(order_id) <> '')
);

-- Mappings use half-open effective intervals [valid_from, valid_to).
CREATE TABLE dq_delivery_method_reference (
    mapping_version TEXT NOT NULL,
    source_system TEXT NOT NULL,
    raw_method TEXT NOT NULL,
    canonical_method TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    approval_ref TEXT NOT NULL,
    PRIMARY KEY (
        mapping_version, source_system, raw_method, valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

**Note:** the reference PK alone **does not prevent two overlapping effective ranges** for the same source code. Production needs a proper **exclusion constraint**, trigger, or preflight overlap check. The evaluation query in section 10 **counts matching mappings** rather than picking one arbitrarily.

This raw table holds **one event per order** in the demo. If a real system emits `ORDER_CREATED/UPDATED/CANCELLED` events, one `order_id` can appear multiple valid times, and curated order state must replay in **strict version/event-time order** rather than treating an accepted event view as current order state.

### 8.2. Replay Plan and Versioned Key List

```sql
CREATE TABLE dq_replay_plan (
    plan_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL UNIQUE,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    mapping_version TEXT NOT NULL,
    generation BIGINT NOT NULL CHECK (generation > 0),
    approved BOOLEAN NOT NULL,
    approval_ref TEXT,
    source_snapshot_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (NOT approved OR approval_ref IS NOT NULL)
);

CREATE TABLE dq_replay_scope (
    plan_id TEXT NOT NULL REFERENCES dq_replay_plan(plan_id),
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    affected_reason TEXT NOT NULL,
    PRIMARY KEY (plan_id, tenant_id, source_system, event_id),
    FOREIGN KEY (tenant_id, source_system, event_id)
      REFERENCES dq_raw_order_event(
          tenant_id, source_system, event_id
      )
);
```

A plan must pin `source_snapshot_id` and input hashes to freeze data; the demo table stores only the snapshot ID, while production must store/verify plan and per-event hashes. For multi-source cases, create separate plans or expand the scope model with authorization checks; never omit `tenant/source` checks since IDs can collide across systems.

### 8.3. Attempt History and Current State

```sql
CREATE TABLE dq_validation_attempt (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    generation BIGINT NOT NULL,
    rule_version TEXT NOT NULL,
    mapping_version TEXT NOT NULL,
    raw_payload_hash TEXT NOT NULL,
    decision_status TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    canonical_method TEXT,
    amount_vnd NUMERIC(20,0),
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, tenant_id, source_system, event_id),
    CHECK (decision_status IN ('ACCEPTED', 'QUARANTINED'))
);

CREATE TABLE dq_order_decision_current (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    generation BIGINT NOT NULL,
    last_run_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    mapping_version TEXT NOT NULL,
    raw_payload_hash TEXT NOT NULL,
    decision_status TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    canonical_method TEXT,
    amount_vnd NUMERIC(20,0),
    PRIMARY KEY (tenant_id, source_system, event_id),
    CHECK (decision_status IN ('ACCEPTED', 'QUARANTINED'))
);
```

`dq_validation_attempt` is an **append-only per-run log**; `dq_order_decision_current` is the **current projection**, rebuildable from approved decision history. In production, prohibit updating/deleting attempts, enforce access controls, and record `supersedes/actor/approval`. **Never delete old attempts when current flips to ACCEPTED.**

### 8.4. Accepted and Quarantine Are Two Views of Current State

```sql
CREATE VIEW dq_order_accepted_event AS
SELECT *
FROM dq_order_decision_current
WHERE decision_status = 'ACCEPTED';

CREATE VIEW dq_order_quarantine_event AS
SELECT *
FROM dq_order_decision_current
WHERE decision_status = 'QUARANTINED';
```

This guarantees **one event cannot sit in both current accepted and current quarantine at once**. However, `dq_order_accepted_event` is only the **set of accepted events**; a **fact table at a different grain** needs its own pipeline, proper business-version transforms, and key reconciliation so events never duplicate orders.

## 9. SQL: Preflight Scope Verification Before Replay

Suppose `plan-v2-D` is approved covering only E102/E103. We must confirm exact **2 raw keys**, policy versions, and snapshot before evaluation:

```sql
SELECT
    p.plan_id,
    p.run_id,
    p.generation,
    p.rule_version,
    p.mapping_version,
    p.source_snapshot_id,
    p.approved,
    p.approval_ref,
    COUNT(s.event_id) AS planned_events,
    COUNT(r.event_id) AS raw_events_found,
    COUNT(s.event_id) FILTER (
        WHERE r.event_id IS NULL
    ) AS missing_raw_events,
    COUNT(s.event_id) FILTER (
        WHERE s.tenant_id <> p.tenant_id
           OR s.source_system <> p.source_system
    ) AS out_of_scope_events
FROM dq_replay_plan AS p
LEFT JOIN dq_replay_scope AS s
  ON s.plan_id = p.plan_id
LEFT JOIN dq_raw_order_event AS r
  ON r.tenant_id = s.tenant_id
 AND r.source_system = s.source_system
 AND r.event_id = s.event_id
WHERE p.plan_id = 'plan-v2-D'
GROUP BY
    p.plan_id, p.run_id, p.generation,
    p.rule_version, p.mapping_version,
    p.source_snapshot_id, p.approved, p.approval_ref;
```

**Example PASS:** `approved=TRUE`, `planned_events=2`, `raw_events_found=2`, `missing_raw_events=0`, `out_of_scope_events=0`; versions are approved and raw hashes/snapshot verified. **Do not run** if the plan is missing, scope is empty, source keys mismatch, or approval is absent.

**Blast-radius limits:** if a mapping change is expected to hit 2,000 keys yet dry-run returns 2 million, stop and inspect filters/JOINs rather than "testing directly against production fact tables."

### 9.1. Detecting Ambiguous Reference Mappings Before Evaluation

```sql
SELECT
    r.tenant_id,
    r.source_system,
    r.event_id,
    r.delivery_method_raw,
    COUNT(m.raw_method) AS effective_mapping_hits
FROM dq_replay_plan AS p
JOIN dq_replay_scope AS s
  ON s.plan_id = p.plan_id
JOIN dq_raw_order_event AS r
  ON r.tenant_id = s.tenant_id
 AND r.source_system = s.source_system
 AND r.event_id = s.event_id
LEFT JOIN dq_delivery_method_reference AS m
  ON m.mapping_version = p.mapping_version
 AND m.source_system = r.source_system
 AND m.raw_method = r.delivery_method_raw
 AND m.valid_from <= r.event_at
 AND (m.valid_to IS NULL OR r.event_at < m.valid_to)
WHERE p.plan_id = 'plan-v2-D'
GROUP BY
    r.tenant_id, r.source_system,
    r.event_id, r.delivery_method_raw
ORDER BY r.event_id;
```

- `hits=1`: exactly one mapping at event time; safe to proceed.
- `hits=0`: no valid mapping yet → record stays `QUARANTINED/UNKNOWN_METHOD`; never assign a guess.
- `hits>1`: **AMBIGUOUS_REFERENCE**; block decision or quarantine with reason rather than picking a row arbitrarily.

If the mapping condition were **JOINed** directly while SELECTing raw columns, `hits>1` would **multiply output rows**. Counting hits first and surfacing errors explicitly is mandatory.

## 10. SQL: Controlled Re-Evaluation by Rule/Reference Version

This query uses `rule-v1`/`rule-v2` to demonstrate versioned change. **Do not hardcode dozens of rules inside a static CASE in production**; use a versioned, tested rule registry with effective dates.

```sql
WITH scoped AS (
    SELECT
        p.plan_id, p.run_id, p.generation,
        p.rule_version, p.mapping_version,
        r.tenant_id, r.source_system, r.event_id,
        r.order_id, r.event_at,
        r.amount_vnd, r.promo_type,
        r.delivery_method_raw, r.raw_payload_hash
    FROM dq_replay_plan AS p
    JOIN dq_replay_scope AS s
      ON s.plan_id = p.plan_id
    JOIN dq_raw_order_event AS r
      ON r.tenant_id = s.tenant_id
     AND r.source_system = s.source_system
     AND r.event_id = s.event_id
    WHERE p.plan_id = 'plan-v2-D'
      AND p.approved IS TRUE
),
with_ref AS (
    SELECT
        x.*,
        ref.mapping_hits,
        ref.canonical_method
    FROM scoped AS x
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS mapping_hits,
            MIN(m.canonical_method) AS canonical_method
        FROM dq_delivery_method_reference AS m
        WHERE m.mapping_version = x.mapping_version
          AND m.source_system = x.source_system
          AND m.raw_method = x.delivery_method_raw
          AND m.valid_from <= x.event_at
          AND (
              m.valid_to IS NULL OR x.event_at < m.valid_to
          )
    ) AS ref ON TRUE
),
evaluated AS (
    SELECT
        *,
        CASE
            WHEN rule_version NOT IN ('rule-v1', 'rule-v2')
                THEN 'UNKNOWN_RULE_VERSION'
            WHEN amount_vnd IS NULL
                THEN 'MISSING_AMOUNT'
            WHEN amount_vnd < 0
                THEN 'NEGATIVE_AMOUNT'
            WHEN amount_vnd = 0
             AND NOT (
                rule_version = 'rule-v2'
                AND promo_type = 'FREE_SAMPLE'
             )
                THEN 'NON_POSITIVE_AMOUNT'
            WHEN delivery_method_raw IS NULL
              OR BTRIM(delivery_method_raw) = ''
                THEN 'MISSING_DELIVERY_METHOD'
            WHEN mapping_hits = 0
                THEN 'UNKNOWN_DELIVERY_METHOD'
            WHEN mapping_hits > 1
                THEN 'AMBIGUOUS_REFERENCE'
            ELSE 'OK'
        END AS reason_code
    FROM with_ref
)
SELECT
    tenant_id, source_system, event_id, order_id,
    rule_version, mapping_version, generation,
    CASE WHEN reason_code = 'OK'
         THEN 'ACCEPTED'
         ELSE 'QUARANTINED'
    END AS decision_status,
    reason_code,
    CASE WHEN reason_code = 'OK'
         THEN canonical_method
         ELSE NULL
    END AS accepted_delivery_method,
    amount_vnd
FROM evaluated
ORDER BY event_id;
```

**Expected output for a plan containing E102 and E103:**

| Event | New rule | New reference | Decision | Reason |
|---|---|---|---|---|
| E102 | Zero + `FREE_SAMPLE` accepted | `STANDARD` valid | ACCEPTED | `OK` |
| E103 | Positive amount | `PICK_UP` has exactly one mapping | ACCEPTED | `OK` |

**E104 does not appear** because it is out of scope; current E104 stays `QUARANTINED`. If E104 were included in a control dry-run, it would still return `NEGATIVE_AMOUNT`.

### 10.1. Why Use `MIN(canonical_method)` Without Hiding Ambiguous Mappings?

Inside the LATERAL subquery, `MIN` merely extracts **the single value when `mapping_hits=1`**. Whenever `mapping_hits>1`, the row is flagged `AMBIGUOUS_REFERENCE` and **never accepted**. Omitting the `mapping_hits>1` check would turn `MIN` into an arbitrary pick under ambiguity—which is a bug.

### 10.2. Hard Errors and Config Errors Must Stay Separate

`UNKNOWN_RULE_VERSION` is a **run configuration error** and must not be published as a valid quarantine batch. Production should **block the whole run in preflight** rather than quarantining thousands of rows against a nonexistent rule version. The CASE includes it for defensive visibility; the **execution gate commits only after the rule registry validates the version**.

Likewise, `raw_payload_hash` must match the plan's pinned fingerprint. If raw changed via a source correction while the plan still points to an older snapshot, **halt** and create a new plan rather than reusing the old `run_id`.

## 11. Dry-Run: Comparing New Decisions Against Current State Before Writing

A dry-run should surface:

| Old → New | Meaning | Action |
|---|---|---|
| `QUARANTINED→ACCEPTED` | Old error resolved | Recoverable once evidence/gates pass |
| `QUARANTINED→QUARANTINED` | Still invalid or changed reason | Keep quarantined, route to appropriate ticket |
| `ACCEPTED→ACCEPTED` | Canonical value may have changed | Measure downstream impact even though status held |
| `ACCEPTED→QUARANTINED` | New rule/reference exposed prior invalid data | **High risk**: owner verification, recall/restatement needed |
| `Missing current→Any` | Unprocessed raw or lost current state | Inspect ingestion/lineage before writing |
| `Any→UNKNOWN CONFIG` | Untrusted rule/reference/snapshot | **BLOCK** replay, do not mark complete |

Materialize the section 10 query into `new_decisions` or a **temporary dry-run staging table** and compare against current by source key:

```sql
-- new_decisions is the CTE or staging table built from
-- the query in section 10, preserving tenant/source/event_id.
SELECT
    COALESCE(c.decision_status, 'MISSING_CURRENT')
        AS previous_status,
    n.decision_status AS proposed_status,
    COUNT(*) AS affected_events,
    COALESCE(SUM(
        CASE WHEN n.decision_status = 'ACCEPTED'
             THEN n.amount_vnd ELSE 0 END
    ), 0) AS proposed_accepted_amount_vnd
FROM dq_replay_proposed_decision AS n
LEFT JOIN dq_order_decision_current AS c
  ON c.tenant_id = n.tenant_id
 AND c.source_system = n.source_system
 AND c.event_id = n.event_id
WHERE n.run_id = 'run-002'
GROUP BY
    COALESCE(c.decision_status, 'MISSING_CURRENT'),
    n.decision_status
ORDER BY previous_status, proposed_status;
```

`dq_replay_proposed_decision` is a **staging table produced by the dry-run**, not created in section 8's DDL; its name illustrates the comparison rather than referring to a pre-existing table. Production dry-runs should include **source snapshot ID, rule/reference versions, old vs. new canonical values, amount impact, distinct business keys, and scope fingerprint**.

**Never count status transitions alone.** A buggy mapping could update `canonical_method` across 10,000 **currently ACCEPTED** events while leaving their status unchanged; counting status flips alone misses all downstream impact.

## 12. Transactional Writes, Immutable History, and Generation Guards

### 12.1. Write Principles

- Use **one fixed run ID** per approved replay; job retries must not mint new runs merely on timeout.
- Enforce **one decision per event per run**.
- Persist **attempt history** before or in the same transaction as updating current state.
- Allow only a **higher generation** to supersede current; old-generation retries must not overwrite.
- Publish facts from accepted projections via **upsert/partition-swap/outbox** instead of blind `INSERT SELECT` into fact tables.
- Hold a concurrency window or scope-level lock; re-verify **inputs still match the pinned snapshot** right before commit.
- If post-commit verification fails, execute **compensating versions/rollbacks** without deleting audit logs.

### 12.2. Building Staging Decisions Inside the Same Transaction

The snippet below shows the transaction structure. `dq_replay_eval` is a **session temporary table** matching `dq_validation_attempt`, populated from the section 10 evaluation query over the **locked and approved plan**.

```sql
BEGIN;

-- Illustration: serialize one scope. Production needs proper
-- scope leases/locks, global generation governance, and guards
-- blocking non-compliant writers.
SELECT pg_advisory_xact_lock(
    hashtextextended('dq-replay:T1:WEB:2026-12-09', 0)
);

-- Prior steps completed preflight/dry-run, pinned inputs, and
-- verified plan, scope, raw hashes, and rule/reference versions.
-- Inside this transaction, recheck mutable race conditions.
-- For brevity, staging is populated from section 10's SELECT
-- extended with run_id/generation/raw_payload_hash, evaluated_at:
--
-- CREATE TEMP TABLE dq_replay_eval ON COMMIT DROP AS
-- <verified and frozen SELECT from section 10>;
--
-- The INSERTs below run ONLY AFTER staging holds the exact
-- expected key count and every gate PASSES.

INSERT INTO dq_validation_attempt (
    run_id, tenant_id, source_system, event_id,
    order_id, generation, rule_version,
    mapping_version, raw_payload_hash,
    decision_status, reason_code,
    canonical_method, amount_vnd, evaluated_at
)
SELECT
    run_id, tenant_id, source_system, event_id,
    order_id, generation, rule_version,
    mapping_version, raw_payload_hash,
    decision_status, reason_code,
    canonical_method, amount_vnd, evaluated_at
FROM dq_replay_eval
ON CONFLICT (
    run_id, tenant_id, source_system, event_id
) DO NOTHING;

INSERT INTO dq_order_decision_current (
    tenant_id, source_system, event_id,
    order_id, generation, last_run_id,
    rule_version, mapping_version, raw_payload_hash,
    decision_status, reason_code,
    canonical_method, amount_vnd
)
SELECT
    tenant_id, source_system, event_id,
    order_id, generation, run_id,
    rule_version, mapping_version, raw_payload_hash,
    decision_status, reason_code,
    canonical_method, amount_vnd
FROM dq_replay_eval
ON CONFLICT (tenant_id, source_system, event_id)
DO UPDATE SET
    order_id = EXCLUDED.order_id,
    generation = EXCLUDED.generation,
    last_run_id = EXCLUDED.last_run_id,
    rule_version = EXCLUDED.rule_version,
    mapping_version = EXCLUDED.mapping_version,
    raw_payload_hash = EXCLUDED.raw_payload_hash,
    decision_status = EXCLUDED.decision_status,
    reason_code = EXCLUDED.reason_code,
    canonical_method = EXCLUDED.canonical_method,
    amount_vnd = EXCLUDED.amount_vnd
WHERE dq_order_decision_current.generation
      < EXCLUDED.generation;

-- Run reconciliation checks inside the same transaction
-- or validate staging before COMMIT.
-- On failure: ROLLBACK instead of COMMIT.

COMMIT;
```

**Important:** section 12.2 is an **integration pattern**, not a standalone runnable script. You must materialize `dq_replay_eval` with the exact schema from section 10's `SELECT` (adding required metadata), run preflight checks **inside the same transaction**, and enforce plan/run/generation/locking. Never execute the INSERT statements unless staging exists and passes verification.

### 12.3. Check Same-Run Conflicts Instead of Blind `DO NOTHING`

`ON CONFLICT DO NOTHING` prevents duplicate attempt rows when **the exact same run retries**. Yet if a job quietly swaps rules, raw hashes, or outputs while **reusing the same `run_id`**, `DO NOTHING` would hide the divergence. Production policy requires:

1. Plan/run metadata becomes **immutable upon approval**.
2. Compare staging **fingerprint** against existing attempts on retry.
3. If different, **BLOCK: REPLAY_RUN_CONFLICT**; never mask drift with `DO NOTHING`.
4. Whenever policy/scope legitimately changes, issue a **new `run_id`** and new `generation`.

Never manually assign `generation=999999` to bypass controls; generations must be issued by a coordinator tied to approvals and pinned snapshots.

### 12.4. Post-COMMIT: Accepted Does Not Automatically Mean Published Fact

`dq_order_accepted_event` is only a **current-decision projection**. If consumers read a physical `order_fact` table, you must:

- Upsert by exact fact-grain key with **source event lineage**.
- Guarantee once or **effectively-once** writes under retries (unique keys + transactions/outbox).
- Never double-add monetary totals for the same event on reprocessing.
- If an event flips `ACCEPTED→QUARANTINED`, execute a **fact retraction/compensating update**, not merely skip it on the next load.
- If mapping changes while status stays accepted, update dimension/reference links at the right version and restate impacted consumers.
- Track `publication_version` and confirm consumer acknowledgment.

Output **exactly-once** semantics typically require **idempotency keys, unique constraints, atomic commits, outbox, or checkpoints**—not blind trust in broker delivery guarantees.

## 13. Reconciling Outcomes and Controlling Post-Replay Impact

After the example replay finishes:

```sql
-- Assuming raw holds the 5 demo events and
-- current decision already has all 5 events (prior gen1).
SELECT
    COUNT(*) AS current_events,
    COUNT(*) FILTER (
        WHERE decision_status = 'ACCEPTED'
    ) AS accepted_events,
    COUNT(*) FILTER (
        WHERE decision_status = 'QUARANTINED'
    ) AS quarantined_events,
    COALESCE(
        SUM(amount_vnd) FILTER (
            WHERE decision_status = 'ACCEPTED'
        ), 0
    ) AS accepted_amount_vnd
FROM dq_order_decision_current
WHERE tenant_id = 'T1'
  AND source_system = 'WEB';
```

Target numbers: `current_events=5`, `accepted_events=4`, `quarantined_events=1`, `accepted_amount_vnd=420000`. **Do not apply these demo sample numbers to production; always compare against the exact window/source snapshot and expected manifest.**

### 13.1. Four Reconciliations to Keep Distinct

1. **Input coverage:** have expected raw events arrived? Measure `expected_source_keys - raw_keys`.
2. **Decision coverage:** each in-scope raw event has **exactly one current decision**; `raw → accepted ∪ quarantine` has no missing or extra keys.
3. **Publication reconciliation:** every publishable accepted event has its matching fact row; zero quarantined events appear in facts, and zero source events are duplicated.
4. **Value reconciliation:** amounts/currencies/IDs/semantic fields match across **the exact same set of keys** between accepted and fact so offsetting errors cannot cancel out in totals.

### 13.2. SQL to Verify Current Coverage Against Raw

```sql
WITH raw_keys AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_raw_order_event
    WHERE tenant_id = 'T1' AND source_system = 'WEB'
),
current_keys AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_order_decision_current
    WHERE tenant_id = 'T1' AND source_system = 'WEB'
)
SELECT
    (SELECT COUNT(*) FROM raw_keys)
        AS raw_events,
    (SELECT COUNT(*) FROM current_keys)
        AS current_events,
    (
        SELECT COUNT(*)
        FROM raw_keys AS r
        LEFT JOIN current_keys AS c
          ON c.tenant_id = r.tenant_id
         AND c.source_system = r.source_system
         AND c.event_id = r.event_id
        WHERE c.event_id IS NULL
    ) AS raw_without_decision,
    (
        SELECT COUNT(*)
        FROM current_keys AS c
        LEFT JOIN raw_keys AS r
          ON r.tenant_id = c.tenant_id
         AND r.source_system = c.source_system
         AND r.event_id = c.event_id
        WHERE r.event_id IS NULL
    ) AS decision_without_raw;
```

In the demo: `raw_events=current_events=5`, `raw_without_decision=0`, `decision_without_raw=0`. **Matching counts are insufficient**: missing and extra keys can cancel out. Checking **key-set difference in both directions** catches that mismatch.

### 13.3. Quarantine Recovery Metric

Initially **3 events were quarantined**; after reprocessing, **2 moved to accepted** and **1 stayed quarantined**:

\[
\text{quarantine recovery rate}
=\frac{\text{previously quarantined → accepted}}
       {\text{eligible previously quarantined}}
=\frac{2}{3}\approx 66.67\%
\]

Here, denominator **3** is all quarantined events in the example; yet the actual replay plan **only targeted E102/E103**, giving a **targeted quarantined** recovery rate of `2/2=100%`. **These two metrics have different denominators**: never report `100%` without stating "within selected scope."

Acceptance rate across all 5 events climbed **2/5=40% → 4/5=80%**. That reflects acceptance under the **new policy**, not automatic proof that "source data became 40 percentage points more accurate." Because the rule changed, any trend comparison must annotate rule/reference versions.

## 14. Java 17+: Pure Evaluation and Generation-Based Idempotent Replay

The Java program below cleanly separates:

- **Immutable raw events** keyed by tenant/source/event.
- **Event-time reference mappings**.
- **Rule v1/v2** and reasons.
- **Decision history** keyed by run ID.
- **Current decision** updated only for strictly higher generations; retrying the same run changes nothing.

This is a **single-threaded in-memory simulation**. Production deployments must move persistence into **database transactions and unique constraints**, never relying on `HashMap` for concurrency across workers.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class RevalidateAfterRuleOrReferenceFix {
    record EventKey(String tenant, String source, String eventId) {}

    record RawEvent(
        EventKey key, String orderId, Instant eventAt,
        BigDecimal amountVnd, String promoType,
        String rawMethod, String rawHash
    ) {}

    record MethodMapping(
        String version, String source, String rawMethod,
        String canonicalMethod, Instant validFrom, Instant validTo
    ) {
        boolean applies(String selectedVersion, RawEvent event) {
            return version.equals(selectedVersion)
                && source.equals(event.key().source())
                && rawMethod.equals(event.rawMethod())
                && !event.eventAt().isBefore(validFrom)
                && (validTo == null
                    || event.eventAt().isBefore(validTo));
        }
    }

    record Decision(
        EventKey key, String orderId, long generation,
        String ruleVersion, String mapVersion, String rawHash,
        String status, String reason, String canonicalMethod,
        BigDecimal amountVnd
    ) {}

    record AttemptKey(String runId, EventKey key) {}

    static Decision evaluate(
            RawEvent event,
            String ruleVersion,
            String mapVersion,
            long generation,
            List<MethodMapping> reference) {

        if (!ruleVersion.equals("rule-v1")
                && !ruleVersion.equals("rule-v2")) {
            throw new IllegalArgumentException(
                "Unapproved/unknown rule version"
            );
        }
        if (generation <= 0)
            throw new IllegalArgumentException("Invalid generation");
        if (event.key() == null || event.eventAt() == null
                || event.rawHash() == null || reference == null)
            throw new IllegalArgumentException("Missing raw evidence");

        List<MethodMapping> matches = new ArrayList<>();
        for (MethodMapping m : reference) {
            if (m.applies(mapVersion, event)) matches.add(m);
        }

        String reason;
        if (event.amountVnd() == null) {
            reason = "MISSING_AMOUNT";
        } else if (event.amountVnd().signum() < 0) {
            reason = "NEGATIVE_AMOUNT";
        } else if (event.amountVnd().signum() == 0
                   && !(ruleVersion.equals("rule-v2")
                        && "FREE_SAMPLE".equals(event.promoType()))) {
            reason = "NON_POSITIVE_AMOUNT";
        } else if (event.rawMethod() == null
                   || event.rawMethod().isBlank()) {
            reason = "MISSING_DELIVERY_METHOD";
        } else if (matches.isEmpty()) {
            reason = "UNKNOWN_DELIVERY_METHOD";
        } else if (matches.size() > 1) {
            reason = "AMBIGUOUS_REFERENCE";
        } else {
            reason = "OK";
        }

        boolean accepted = "OK".equals(reason);
        String canonical = accepted
            ? matches.get(0).canonicalMethod()
            : null;

        return new Decision(
            event.key(), event.orderId(), generation,
            ruleVersion, mapVersion, event.rawHash(),
            accepted ? "ACCEPTED" : "QUARANTINED",
            reason, canonical, event.amountVnd()
        );
    }

    static final class DecisionStore {
        final Map<AttemptKey, Decision> attempts = new HashMap<>();
        final Map<EventKey, Decision> current = new HashMap<>();

        // Single-threaded demo; database owns concurrency,
        // scope locks, constraints, and atomic commits.
        boolean apply(String runId, Decision candidate) {
            AttemptKey attemptKey =
                new AttemptKey(runId, candidate.key());

            Decision existingAttempt = attempts.putIfAbsent(
                attemptKey, candidate
            );
            if (existingAttempt != null
                    && !existingAttempt.equals(candidate)) {
                throw new IllegalStateException(
                    "Same run/key produced a different result"
                );
            }

            Decision old = current.get(candidate.key());
            if (old == null
                    || candidate.generation() > old.generation()) {
                current.put(candidate.key(), candidate);
                return true;
            }

            if (candidate.generation() == old.generation()
                    && !old.equals(candidate)) {
                throw new IllegalStateException(
                    "Conflicting decision generation"
                );
            }
            // Older generation or identical retry: no-op.
            return false;
        }

        long count(String status) {
            return current.values().stream()
                .filter(x -> status.equals(x.status())).count();
        }

        BigDecimal acceptedAmount() {
            return current.values().stream()
                .filter(x -> "ACCEPTED".equals(x.status()))
                .map(Decision::amountVnd)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    static RawEvent event(
            String id, String order, String amount,
            String promo, String method) {
        return new RawEvent(
            new EventKey("T1", "WEB", id),
            order, Instant.parse("2026-12-09T10:00:00Z"),
            new BigDecimal(amount),
            promo, method, "hash-" + id
        );
    }

    public static void main(String[] args) {
        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant pickUpFrom =
            Instant.parse("2026-12-01T00:00:00Z");

        List<MethodMapping> refs = List.of(
            new MethodMapping(
                "map-v1", "WEB", "STANDARD",
                "STANDARD", from, null
            ),
            new MethodMapping(
                "map-v1", "WEB", "EXPRESS",
                "EXPRESS", from, null
            ),
            new MethodMapping(
                "map-v2", "WEB", "STANDARD",
                "STANDARD", from, null
            ),
            new MethodMapping(
                "map-v2", "WEB", "EXPRESS",
                "EXPRESS", from, null
            ),
            new MethodMapping(
                "map-v2", "WEB", "PICK_UP",
                "PICKUP", pickUpFrom, null
            )
        );

        List<RawEvent> raw = List.of(
            event("E101","O101","120000","NONE","STANDARD"),
            event("E102","O102","0","FREE_SAMPLE","STANDARD"),
            event("E103","O103","250000","NONE","PICK_UP"),
            event("E104","O104","-5000","NONE","STANDARD"),
            event("E105","O105","50000","NONE","EXPRESS")
        );

        DecisionStore store = new DecisionStore();
        for (RawEvent r : raw) {
            store.apply(
                "run-001",
                evaluate(r, "rule-v1", "map-v1", 1, refs)
            );
        }
        System.out.println(
            store.count("ACCEPTED") + "/"
            + store.count("QUARANTINED")
        ); // 2/3

        // Approved plan covers only E102, E103.
        for (RawEvent r : raw) {
            if (r.key().eventId().equals("E102")
                    || r.key().eventId().equals("E103")) {
                Decision changed = evaluate(
                    r, "rule-v2", "map-v2", 2, refs
                );
                store.apply("run-002", changed);
                // Identical retry of run-002: no new effect.
                store.apply("run-002", changed);
            }
        }

        System.out.println(
            store.count("ACCEPTED") + "/"
            + store.count("QUARANTINED")
        ); // 4/1

        System.out.println(store.acceptedAmount());
        // 420000

        System.out.println(
            store.current.get(
                new EventKey("T1","WEB","E104")
            ).reason()
        ); // NEGATIVE_AMOUNT
    }
}
```

### 14.1. Limitations and Additional Requirements in Production

1. `event("E102",...)` uses `rawHash="hash-E102"` **for illustration only**, not real SHA-256. Production must store reliable fingerprints, version canonicalization, and validate raw identity.
2. The `FREE_SAMPLE` rule must be backed by an **authoritative promotion catalog/contract**; the code trusts verified inputs and does not validate promos itself.
3. `MethodMapping.applies` compares `event_at` against effective bounds. Mapping v2 does not become valid for November events when `valid_from` is December 1.
4. Single-threaded `DecisionStore` does not replace DB concurrency, transactions, outbox, or distributed locks.
5. `run_id` and `generation` must come from a coordinator; never synthesize generations from current wall-clock time.
6. `current` in the demo tracks per-**raw event** decisions, not **current order state** when an order spans multiple CDC events.
7. `acceptedAmount` sums demo accepted event amounts and does not represent accounting revenue or settlement ledgers when refunds/cancellations/adjustments exist.
8. Physical publishing logic is omitted; fact writes must enforce idempotency and reconcile raw/current/fact.

## 15. Post-Replay Quality Gates: When Is It Truly Complete?

A replay plan may be marked `COMPLETED` only after passing these gate groups.

### 15.1. Data and Scope Gates

| Check | Criteria |
|---|---|
| `replay_scope_exact` | Every planned key processed; zero out-of-scope events touched |
| `source_snapshot_match` | Raw hashes/versions match approved snapshot |
| `rule_reference_approved` | Rule and reference have owners/approvals and period-aligned validity |
| `mapping_unambiguous` | Each valid event matches exactly one reference at event time |
| `decision_history_complete` | One attempt per key/run, zero edits to old logs |
| `current_generation_monotonic` | Stale retries never overwrite newer decisions |
| `raw_to_current_key_reconciliation` | No missing or extra source keys post-run |
| `accepted_quarantine_partition` | Each event belongs to exactly one current state |
| `accepted_to_fact_reconciliation` | All publishable accepted events reach fact at exact grain with no duplicates |
| `value_reconciliation` | Amounts/currencies/units and business fields match per key |
| `consumer_impact_approved` | Affected reports/permissions reviewed with assigned owners |
| `rollback_ready` | Versioned rollback/compensation verified ready if needed |

If expected source events have not arrived for the period, `raw_to_current` can still pass while **source manifest→raw** fails. Never substitute an internal check for full source arrival proof.

### 15.2. PASS, WARN, BLOCK, and UNKNOWN

| Situation | Recommended outcome |
|---|---|
| E102/E103 become accepted, E104 stays quarantined, all reconciliations pass | `PASS_REPLAY` |
| E103 accepted yet canonical changed, dashboard needs restatement | `WARN/REVIEW_PUBLICATION` until consumers are ready |
| Rule version unapproved | `BLOCK_REPLAY` |
| Reference matches 2 mappings for one event | `BLOCK/AMBIGUOUS_REFERENCE` |
| Scope exceeds plan or raw hash changed | `BLOCK_SCOPE_CONFLICT` |
| Source lacks manifest proving all raw events arrived | `UNKNOWN_COVERAGE` |
| Old retry tries to overwrite with lower generation | `NO_OP_OLD_RETRY`; record metric, not a failure when intentional |
| Accepted event duplicated during publish | `BLOCK_PUBLICATION`, fix idempotency and reconcile |

Never turn `UNKNOWN` into `PASS` just to hit a deadline. When consumers are allowed preliminary data, enforce an explicit **readiness policy**, disclosure, owner, expiry, and minimum completeness criteria—never blindly mark an unknown result `COMPLETED`.

## 16. Impact Radius and Historical Restatement

### 16.1. When Is a Restatement Needed?

If consumers read `run-001` outputs before E102/E103 were recovered, replay increases accepted order count from **2 to 4**; analytics and revenue metrics may shift. Required steps:

1. Identify `publication_version` and consuming systems referencing it.
2. Identify affected periods, tenants, order IDs, fact tables, and reports.
3. Compare totals/details **across the exact same business keys** before and after.
4. Decide whether to **restate/backfill** or apply the new version forward from an effective date per business policy.
5. Record `supersedes_publication_id`, reason, and approval.
6. Notify consumers when published figures change while keeping prior snapshots for audit.
7. Track downstream acknowledgment confirming adoption of the right version.

### 16.2. Do Not Abuse Replay to Override Unauthorized Business Decisions

A record quarantined because a country code was absent from a whitelist does not retroactively turn valid simply because the whitelist expanded today, unless the business owner certifies **the new rule was effective during that period**. Monetary or identity decisions can carry legal obligations.

Published data **must not be silently overwritten**. If a transaction must be retracted, you may need a **compensating entry** rather than deleting history, depending on domain contracts and audit rules.

### 16.3. When a Rule Change Moves Accepted Records to Quarantine

Do not merely append a quarantine row: the event **still sits inside fact tables** until materialized outputs are retracted. You must:

- Freeze affected publications.
- Verify the rule is not causing false rejections from wrong effective dating.
- Retract/adjust facts by key/version and check referential integrity.
- Recompute downstream aggregates, alerts, and ML features if applicable.
- Notify consumers and preserve audits.
- Block release while current decisions and published tables disagree.

**Never assume "accepted current dropped" automatically cleans every consumer.**

## 17. Monitoring, Metrics, and Replay Operations

A dashboard should separate **run progress**, **data quality outcome**, and **consumer outcome**:

| Metric | Definition | Interpretation |
|---|---|---|
| `planned_events` | Keys listed in the replay plan | Scope denominator |
| `evaluated_events` | Keys evaluated on pinned inputs | Replay progress |
| `scope_missing_raw` | Planned keys missing from raw | Blocks preflight |
| `scope_extra_changed` | Out-of-plan keys modified | Scope violation |
| `rule_reference_version_mismatch` | Run used wrong approved versions | Block |
| `quarantine_to_accepted` | Prior quarantine moving to accepted | In-scope recovery rate |
| `accepted_to_quarantine` | Prior accepted moving to quarantine | Requires downstream impact review |
| `same_status_value_changed` | Status held, yet canonical/amount changed | Prevents missing restatement |
| `remaining_quarantine` | Events still quarantined by reason | Unresolved defect backlog |
| `duplicate_attempts_prevented` | Same-run retries adding no extra attempts | Idempotency effectiveness |
| `old_generation_noops` | Stale retries blocked from updating current | Prevents state regression |
| `raw_current_key_diff` | Key mismatch between raw and current | Input integrity |
| `accepted_fact_key_diff` | Key mismatch between accepted and fact | Output integrity |
| `accepted_fact_amount_diff` | Value discrepancy for same key/currency | Prevents financial bugs |
| `replay_latency_p95` | Time from approval to published state | SLA responsiveness |
| `consumer_restatement_pending` | Consumers not yet confirming new version | Catches undelivered updates |
| `replay_rollback_count` | Rollbacks/retractions required | Process risk signal |

**Never treat "reprocessed event count" as a success KPI.** Replaying 10 million rows is pointless when only 1,000 needed fixing and the rest were touched unnecessarily. What matters is **accurate remediation without new defects or downstream drift**.

### 17.1. Separate States So Failures Cannot Hide

```text
PLANNED
  -> APPROVED
  -> PREFLIGHT_PASS
  -> DRY_RUN_REVIEWED
  -> EVALUATED
  -> STATE_COMMITTED
  -> PUBLISHED
  -> CONSUMER_RECONCILED
  -> COMPLETED

On error: BLOCKED / FAILED / COMPENSATING / ROLLED_BACK
```

A job reaching technical success at `STATE_COMMITTED` does not mean **consumers received the right data**. Track through publication/outbox/acknowledgment per contract.

## 18. Runbook for Fixing Rules or Reference Data

1. **Triage incident:** log incident/ticket, dataset, record/source, quarantine reason, and impacted consumers.
2. **Verify root cause:** buggy rule, missing reference, bad raw, or buggy transform? Separate bug fix from policy change.
3. **Approve change:** new rule/ref versions, effective dates, retroactive scope, data/consumer owners.
4. **Build test cases:** valid cases, invalid cases, boundary cases (0, negative, NULL, unknown codes, overlapping mappings, pre-effective timestamps).
5. **Pin raw/snapshot:** source manifest, business keys, hashes, event timestamps, target scope.
6. **Dry run:** score old vs. new versions, review transitions, reasons, monetary impact, mappings, and blast radius.
7. **Approve replay plan:** exact keys/batches, generation, run ID, schedule, locking, and rollback.
8. **Run controlled batches:** commit attempt+current atomically, enforcing idempotency and strict scope bounds.
9. **Reconcile:** raw→decision, accepted/quarantine, accepted→fact, keys/amounts/currencies, snapshot coverage.
10. **Publish/restate:** per consumer readiness, recording versions and sending impact notices.
11. **Monitor recovery:** retry failures, quarantine backlog, drift, stale consumers, SLAs.
12. **Close incident:** attach passing regression evidence, owner sign-off, and prevention follow-ups.

### 18.1. When Must You Halt Immediately?

- Rule/reference version lacks approval or has incompatible effective dates.
- Scope keys are incomplete or raw hashes shifted.
- Mapping returns multiple matches with no resolution rule.
- Changed event count exceeds expectations, amounts mismatch, or accepted→quarantine spikes unexpectedly.
- Another worker is modifying current state in the same scope without locks/version checks.
- A sensitive consumer ingests un-reconciled data early.
- Rollback is impossible or consumer publication usage cannot be identified.

**Halting cleanly beats "pushing through" to hit an SLA**, because a broken replay can corrupt data across many sources and periods.

## 19. Practice Exercises with Answers

### 19.1. Exercise A — Identifying Fix Type and Replay Scope

Events E101–E105 from section 3 start at `2 ACCEPTED,3 QUARANTINED`. After approval, `rule-v2` allows zero amounts when `FREE_SAMPLE` is valid; `map-v2` adds `PICK_UP` effective prior to E103.

**Questions:**

1. Which events need replay? Explain why.
2. Which event stays quarantined? Why?
3. How many accepted/quarantined remain after replay?
4. How does total accepted amount change?
5. May old attempts or corrected source raw rows be deleted?

**Answers A:**

1. **E102** (rule v1 rejected 0 despite valid `FREE_SAMPLE`) and **E103** (reference v1 lacked mapping).
2. **E104** remains `NEGATIVE_AMOUNT`; rule v2 does not permit negative amounts.
3. **4 accepted, 1 quarantined**; raw remains 5.
4. From `120000+50000=170000` to `120000+0+250000+50000=420000` VND, increasing by **250,000 VND** from recovering E103; E102 has zero value yet increases accepted order count.
5. **No.** Keep raw, attempt run-001, and attempt run-002; current simply points to the latest versioned/lineaged decision.

### 19.2. Exercise B — Effective-Dated References

Mapping `map-v2` for `PICK_UP→PICKUP` has `valid_from=2026-12-01T00:00:00Z`. Two events:

```text
E200.event_at = 2026-11-25T09:00:00Z
E201.event_at = 2026-12-09T09:00:00Z

Both have raw_method=PICK_UP and valid amounts.
```

**Questions:**

1. Which event gets mapped under v2?
2. If the SELECT JOIN uses `NOW()` instead of `event_at`, what goes wrong?
3. If the business owner approves retroactive mapping from Nov 1, what must be done?
4. If two SCD rows match E201, may you pick either row arbitrarily?

**Answers B:**

1. **E201** matches; E200 precedes effective start so it remains unmapped under the current contract.
2. Both would appear valid as of run time, **rewriting historical semantics at the wrong timestamp**.
3. Approve a new mapping/effective-date version, audit the retroactive rationale, dry-run in-scope events, and replay under a new run/version.
4. **No.** Return `AMBIGUOUS_REFERENCE`, repair the SCD/rules, and prevent JOIN fanout in facts.

### 19.3. Exercise C — Idempotency and Generation

Current state for E103 sits at `generation=2, status=ACCEPTED`. A late retry of `run-001` arrives with `generation=1, status=QUARANTINED`.

**Questions:**

1. May current state be overwritten by the stale retry?
2. If the upsert omits the generation predicate, what breaks?
3. If the same `run-002` reruns yet yields different output due to a silent reference edit, what should happen?
4. Why is unique run+key insufficient to guarantee exactly-once fact effects?

**Answers C:**

1. **No.** Old generation must be a `NO_OP_OLD_RETRY`; current keeps gen2's decision.
2. Stale retries can revert ACCEPTED back to QUARANTINED, dropping facts or breaking policy consistency.
3. **BLOCK REPLAY_RUN_CONFLICT**, compare input hashes and rule/reference versions, and create a new run if the change is genuinely approved.
4. Attempt history may stay deduplicated while the publisher still runs `INSERT` twice into facts if unique keys/idempotency/atomic commits are missing. Verify **output effects** independently.

### 19.4. Exercise D — Pre- and Post-Replay Reconciliation

Suppose replay scope is E102/E103 across 5 total raw events. Post-replay DB outputs:

```text
raw_count          = 5
current_count      = 5
accepted_count     = 4
quarantine_count   = 1
published_fact     = 5
accepted_amount    = 420000
fact_amount        = 670000
```

**Questions:**

1. Does raw→current count equality prove correctness?
2. May the replay be marked `COMPLETED`?
3. What error is suspected given the `250,000` gap?
4. What additional reconciliations are needed?

**Answers D:**

1. **No.** Equal counts can hide swapped/missing/extra keys; compare key sets in both directions.
2. **No.** Fact count 5 mismatches accepted 4 and fact amount diverges—**BLOCK_PUBLICATION**.
3. E103 (250,000) may have been published **twice** on retry or an old fact was not replaced cleanly; verify by key rather than assuming cause from totals alone.
4. Check `accepted EXCEPT fact` and reverse, unique business keys, per-order/event/currency amounts, versions, outbox/checkpoints, and confirm zero quarantined records leaked into published facts.

### 19.5. Exercise E — Choosing the Recovery Rate Denominator

A source has 100 raw events; 30 were quarantined before the fix. The replay plan targets only 10 of the 30; after replay, 8 move to accepted and 2 remain quarantined.

**Question:** Calculate both metrics and explain why neither substitutes for the other.

**Answers E:**

```text
Recovery within targeted quarantine
= 8 / 10 = 80%

Recovery across total initial quarantine
= 8 / 30 ≈ 26.67%

Remaining quarantine
= 30 - 8 = 22  (assuming no other changes)
```

**80%** measures effectiveness within the chosen scope; **26.67%** reflects how much of the existing backlog cleared. Reporting 80% alone without mentioning **20 out-of-scope events** misleads operations into thinking the backlog is nearly gone.

### 19.6. Exercise F — New Rule Valid Today, Not Retroactive

A policy effective Dec 15 allows `amount_vnd=0` for the `FREE_SAMPLE` campaign. An event on Dec 5 was rejected under the valid rule in force at that time.

**Question:** Should you auto-replay and accept the Dec 5 event under the new rule? If retroactivity is desired, what must be verified?

**Answers F:** **Not by default.** Since the new rule starts Dec 15, it does not automatically alter Dec 5 conclusions. If the business owner approves retroactive application, verify **effective interval**, event promo proof, approval authority, rule version, affected scope, dry-run diffs, impact on published transactions, and restatement mechanics. Without approval, keep the historical status per active policy.

### 19.7. Exercise G — Designing a Production Runbook

Deployment `map-v4` fixes a code across 50,000 already-ACCEPTED events from last month. Status remains ACCEPTED, yet `canonical_delivery_method` changes for 8,000 events; dashboards already consume delivery method.

**Question:** Outline at least eight steps ensuring an accurate, auditable fix.

**Answers G:**

1. Confirm the old mapping was semantically wrong rather than a forward-only business change.
2. Obtain data/consumer owner approval for `map-v4` and retroactive scope.
3. Freeze input/snapshot and the list of 50,000 event keys; store fingerprint.
4. Dry-run comparing **canonical fields**, not status alone; identify the **8,000 relabeled keys**.
5. Check SCD overlaps and ensure unambiguous 1:1 matching at event time.
6. Verify sources/amounts/tenants/access and assess impact on dashboards and breakdowns.
7. Execute under locks/generation, append-only attempt audit, and idempotent upserts.
8. Reconcile accepted→published keys and canonical values; verify unexpected count/monetary deltas are zero.
9. Restate dashboards or release a versioned dataset, notifying consumers without silent history overwrites.
10. Track consumer confirmation, regression tests, rollback plan, and incident closure.

### 19.8. Exercise H — Missing Source Snapshot Keys in Plan

A plan lists 1,000 event keys, yet raw storage only contains 997. A worker proposes "skipping the 3 missing raw keys and reporting success since 99.7% ran."

**Question:** Is this acceptable? What must be measured and what run status fits?

**Answers H:** **No**, when the plan contract requires processing **all 1,000 keys**. Preflight catches `scope_missing_raw=3`, returns **BLOCK/UNKNOWN_INPUT_COVERAGE**, and investigates source manifests, retention, namespace keys, partitions, or snapshots/time travel. Never turn `997/1000` into PASS unless policy explicitly allows it; any exception needs documented scope, approval, and follow-up handling.

## 20. Common Design Pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Editing rule logic in code while keeping the same version | Decisions become irreproducible | Rule registry, build hashes, immutable versions |
| Editing mappings in place and applying latest to all events | Alters history outside effective dates | Mapping versions + event-time SCD |
| Replaying all quarantined records without filtering by reason | Touches unrelated defects, widens blast radius | Impact analysis, exact scope keys |
| Replaying only quarantine while ignoring accepted rows using buggy mappings | Leaves corrupted accepted data unfixed | Scope by root cause, not status alone |
| Assuming `JOIN reference` is always 1:1 | Overlapping mappings multiply fact rows | Count hits, enforce effective-range constraints |
| Deleting prior attempts once accepted | Loses proof of why records were quarantined | Append-only audit + current projection |
| Running unkeyed `INSERT SELECT` into fact tables | Replays duplicate orders and money | Unique source keys + upsert/outbox |
| Letting old retries overwrite newer current decisions | Reverts states, loses newer updates | Monotonic generation/CAS |
| Reusing same run ID when inputs/versions change | Conflicting logs, irreproducible runs | Immutable run fingerprints, block conflicts |
| Checking only equal counts for completeness | Missing and extra keys cancel out | Bidirectional key-set reconciliation |
| Comparing monetary totals between raw and accepted across mismatched sets | False alarms when raw holds quarantined items | Reconcile exact accepted keys/currency/semantic unit |
| Marking state commit as completed | Consumers still read stale/wrong data | Publication/restatement/consumer ACKs |
| Treating higher acceptance rate as proof the fix is right | Over-relaxed rules corrupt business logic | Golden tests, owner approval, hard gates |
| Skipping preflight to beat an SLA | Mass mis-quarantine or bad facts | BLOCK/UNKNOWN until evidence is verified |
| Overwriting historical reports after backfill | Breaks auditability and accountability | Publication versions, supersede links, restatements |

## 21. Takeaways

**Reprocessing data after fixing rules or reference data** is never "just rerun the job until errors disappear." The right workflow is **verify root cause → approve rule/reference and effective scope → pin raw/snapshot and key set → dry-run old vs. new decisions → replay with generation/idempotency → persist immutable attempts and current decisions → reconcile raw/accepted/quarantine/fact → publish/restate with versions and evidence**. Recovering a record from quarantine is truly safe only when the new rule is **business-valid**, mappings are **valid at event time**, outputs **avoid duplication**, and consumers receive the **right result version**. Retain **raw inputs, rule/ref versions, old/new decisions, reasons, owners, approvals, replay runs, and reconciliation evidence** so every change remains explainable and recoverable.
