# Designing Data Quality Gates

## Lesson objectives

In the **DATA_QUALITY** module, a pipeline finishing technically does not guarantee data is reliable enough for reports, applications, or analytics models. Data can be missing, invalid, inaccurate, inconsistent across sources, duplicated, or late. A **quality gate** is a decision checkpoint grounded in measured metrics and defined rules: data proceeds, proceeds with warnings, waits for sufficient evidence, or is blocked for remediation.

This lesson in the **Quality Rules** chapter guides building explainable, auditable, operable gates using SQL/Java. After this lesson, learners can:

1. Define the objective, scope, and placement of quality gates in pipelines.
2. Translate the six quality dimensions—**completeness, validity, accuracy, consistency, uniqueness, timeliness**—into explicit rules, metrics, and decision criteria.
3. Distinguish **mandatory blocking failures**, **warnings**, **anomalies requiring investigation**, and **insufficient-evidence states**.
4. Build test datasets, compute metrics in PostgreSQL, and evaluate policies in Java.
5. Design safe quarantine, replay, reconciliation, exception governance, and atomic publishing mechanisms.
6. Avoid mistakes like passing gates on empty tables, masking errors via averaged scores, or using wrong denominators.

## 1. What is a quality gate and what does it decide?

A **quality gate** combines **measured evidence** with a **data acceptance policy** at a processing boundary. Inputs include data profiling, rule check results, source reconciliations, and temporal context; output is a reasoned decision and next action.

For example, with an orders table:

- A row lacking an order ID or carrying a negative amount on a collection order: **must not enter trusted serving tables**.
- Raw table has expected row count per manifest yet two rows share `order_id`: **still risks double-counting revenue**.
- Order amount passes format rules yet disagrees with the payment ledger: **must reconcile before financial publishing**.
- Event arrives after 30 minutes: may **warn and recompute windows** per policy rather than silently deleting data.
- Source manifest is unfinalized or check job hasn't run: **insufficient evidence to PASS**.

### 1.1. States and actions

| State | Meaning | Illustrative action |
| --- | --- | --- |
| **PASS** | Sufficient evidence; all mandatory rules and SLAs satisfied. | Allow data to cross the defined boundary. |
| **WARN** | All blocking conditions pass, while accepted warnings exist within limits. | Proceed per policy while logging warnings, monitoring, and scheduling fixes. |
| **BLOCK** | Severe violation, overdue missing data, or breached mandatory threshold. | Do not publish blocked scope; retain evidence and trigger remediation. |
| **HOLD / PENDING** | Data or measurements incomplete, period unclosed, or lacking evidence. | Wait for manifest/checks/reconciliation; on timeout transition to alert or BLOCK per policy. |

**HOLD is not PASS**. A job stopping prior to reconciliation must not be labeled compliant simply because no failures were recorded yet. Internal pipelines may track finer states (e.g., `EVALUATING`, `TIMEOUT`, `ERROR`), yet **publishing authorization** must always rest on valid gate decisions.

### 1.2. Where should gates be placed?

~~~mermaid
flowchart TD
    S["Data source + contract + manifest"] --> I["Ingest: retain raw and metadata"]
    I --> G1{"Gate 1: schema / required fields"}
    G1 -->|pass| T["Transform / normalize"]
    G1 -->|fail| Q["Quarantine + evidence"]
    T --> G2{"Gate 2: keys / relationships / volumes"}
    G2 -->|pass| R["Reconcile authoritative source"]
    G2 -->|fail| Q
    R --> G3{"Gate 3: accuracy / SLA / completeness"}
    G3 -->|PASS or allowed WARN| P["Atomic publish to trusted layer"]
    G3 -->|BLOCK or HOLD| Q
    Q --> F["Investigate, fix, replay, re-check"]
    F --> G2
    G1 --> M["Metric store / monitoring"]
    G2 --> M
    G3 --> M
~~~

Multiple gates can divide responsibilities:

- **Ingest gate:** catches schema shifts, missing fields, malformed payloads, or decoding failures; retains raw for lineage.
- **Pre-curated gate:** validates keys, uniqueness, referential integrity, partitions, and per-source volumes.
- **Pre-publish gate:** reconciles authoritative values, evaluates SLAs, aggregates policies, and authorizes release.
- **Post-publish gate:** monitors freshness, late-emerging discrepancies, and signals recomputation when needed. This is post-release monitoring, never a replacement for pre-publish gates.

Each deployment must pick its **blocking unit**: row, business group, partition/day, table, batch, or whole pipeline. Blocking an entire batch because one row lacks an optional description can be overly harsh; allowing partial publishing into a revenue report requiring full transactions can corrupt totals. Intended use and the **data owner** govern this policy.

## 2. Designing the quality contract before writing code

A gate is auditable when its policy answers these questions:

| Attribute | Question | Orders example |
| --- | --- | --- |
| **Consumer and risk** | Who consumes the data and what breaks if it's wrong? | Daily closing revenue report requires strict reconciliation. |
| **Scope and grain** | Count receptions, current records, or unique transactions? | One raw row = one reception; `order_id` is order key. |
| **Timing** | Which date partition, timezone, and cutoff? | Event date UTC; finalize evaluation only after manifest closes. |
| **Rule set/version** | Which exact rules are active? | `AMOUNT_POSITIVE@v1`, `UNIQUE_ORDER@v1`. |
| **Metrics** | Numerator and denominator of each metric? | `hard_failed_rows / checked_rows`. |
| **Thresholds/severity** | How many errors trigger BLOCK or WARN? | Order ID and collection-amount errors must be zero. |
| **Mandatory evidence** | Which checks and snapshots are required? | Source manifest, ledger reconciliation, batch ID. |
| **Actions and owners** | Who investigates, and is partial publish allowed? | Data steward approves waivers; pipeline team handles replay. |
| **Deadlines/exceptions** | How long to wait for late data; who grants waivers? | HOLD until deadline; waivers are time- and scope-bounded. |

### 2.1. Mapping the six quality dimensions to quality gates

| Dimension | Illustrative metric/rule | Gate watchpoints |
| --- | --- | --- |
| **Completeness** | Rows missing mandatory fields; events/partitions missing vs. manifest | Check **both values and expected dataset**; zero `NULL`s does not prove full source delivery. |
| **Validity** | Positive amounts, domain statuses, valid event timestamps | Condition rules by transaction type; never apply “positive amount” blindly to refunds. |
| **Accuracy** | Amounts match verified ledger in matching period | Distinguish `MATCH`, `MISMATCH`, `UNMATCHED`; track reconciliation coverage. |
| **Consistency** | `customer_id` exists in catalog; states match across systems | Align snapshots and sync lag limits before declaring errors. |
| **Uniqueness** | Duplicate order key groups, excess duplicate rows | Choose keys matching grain. Under CDC, multiple versions of one `order_id` may be valid. |
| **Timeliness** | Events exceeding SLA, p95 lag, published table freshness | Separate event lag from target freshness; finalize only at watermark/deadline. |

**Never collapse all dimensions into one composite score for publish decisions.** If five dimensions hit 99–100% while ledger reconciliation is only 80%, financial data must still block per mandatory policy. Composite scores work for high-level dashboards, yet **hard gates** must retain independent veto power.

## 3. Classifying rules, severities, and thresholds

### 3.1. Hard rules, warnings, and observational checks

- **Hard rule (BLOCK):** directly violates mandatory consumer constraints. E.g., missing order key, invalid amount, unexplained duplicates, ledger mismatch, or overdue missing partition.
- **Warning rule (WARN):** tolerable risk under policy. E.g., events arriving over 30 minutes late when pipeline handles backfills, or minor bumps in optional `NULL`s.
- **Observe/Investigate:** a 40% volume drop, customer-mix shift, or sudden ticket-size spike does not yet prove a defect. Cross-check against operating calendars, seasonality, and sources before escalating severity.

Thresholds should state **absolute bounds**, **rates**, and **time windows** explicitly. Example:

| Rule | Illustrative threshold | Metric and denominator | Decision |
| --- | --- | --- | --- |
| `ORDER_ID_REQUIRED` | 0 errors | Rows missing ID / in-scope order rows | Any error → BLOCK row or batch per policy. |
| `AMOUNT_POSITIVE` | 0 errors on collections | Non-positive/missing amounts / in-scope rows | Any error → BLOCK. |
| `UNIQUE_ORDER` | 0 duplicate key groups outside valid CDC | Duplicate keys in finalized batch/set | Any error → BLOCK. |
| `SOURCE_COVERAGE` | Target events match source manifest | Target rows / source events at matching grain | Mismatch at finalization → BLOCK. |
| `LEDGER_MATCH` | 100% eligible paid rows match amounts | Matches / reconcilable rows; check unmatched separately | Money mismatch or overdue unmatched → BLOCK. |
| `LATE_ARRIVAL` | Warn when events lag > 30 minutes | Late rows / rows with both timestamps | Lateness → WARN here; may BLOCK if hard SLA. |
| `VOLUME_DRIFT` | Warn when > 30% off comparable baseline | Deviation from expected baseline | Investigate before declaring failure. |

Thresholds here are **learning examples**, not universal SLAs. On tiny batches, one row shifts percentages dramatically; combine **absolute counts**, historical baselines, and minimum sample sizes.

### 3.2. Decision aggregation function

Conceptually:

\[
\operatorname{Gate} =
\begin{cases}
\mathrm{HOLD} & \text{missing mandatory evidence or unclosed period},\\
\mathrm{BLOCK} & \text{hard rule errors exceed threshold},\\
\mathrm{WARN} & \text{hard rules pass yet allowed warnings exist},\\
\mathrm{PASS} & \text{complete evidence, zero violations}.
\end{cases}
\]

This evaluation order reflects a **conservative evidence-first convention**: missing check outcomes can place the gate in HOLD even when other checks failed, yet **known BLOCK causes must never be lost**. Operational systems store **all findings**, apply the safest publishing status, and can surface both `BLOCK_KNOWN` and `EVIDENCE_MISSING`. Never transition HOLD → PASS merely because a check erred or timed out.

`HOLD` must handle timeouts. If a manifest fails to arrive after watermark plus grace period, transition to `BLOCK: MANIFEST_TIMEOUT` and page the owner. Leaving pipelines stuck in HOLD forever causes silent stalls.

## 4. Designing PostgreSQL checks on a practice batch

These **PostgreSQL** examples run sequentially within **the same session** using temporary tables. Fixed dates and timestamps keep results reproducible. Scope is batch `b001` order events, not the entire system's order history.

### 4.1. Creating raw, manifest, and ledger data

Convention: each source event writes one raw row; within this batch, each `order_id` may appear once. Amounts are positive across all sample orders; `PAID` orders reconcile against the ledger. Systems with CDC, refunds, or split payments must update grain and rules before applying.

~~~sql
CREATE TEMP TABLE gate_raw_orders (
    row_id        bigint PRIMARY KEY,
    batch_id      text NOT NULL,
    order_id      text,
    customer_id   text,
    amount_vnd    numeric(14, 2),
    status        text,
    event_at      timestamptz,
    ingested_at   timestamptz
);

INSERT INTO gate_raw_orders
    (row_id, batch_id, order_id, customer_id, amount_vnd,
     status, event_at, ingested_at)
VALUES
    (1, 'b001', 'O101', 'C01', 120000, 'PAID',
     '2026-12-10 08:00+00', '2026-12-10 08:03+00'),
    (2, 'b001', 'O102', 'C02',  80000, 'PAID',
     '2026-12-10 08:02+00', '2026-12-10 08:04+00'),
    (3, 'b001', 'O103', 'C03',   NULL, 'PAID',
     '2026-12-10 08:05+00', '2026-12-10 08:06+00'),
    (4, 'b001', 'O104', 'C04',   -500, 'PAID',
     '2026-12-10 08:07+00', '2026-12-10 08:08+00'),
    (5, 'b001', 'O105', 'C05',  60000, 'PAID',
     '2026-12-10 08:10+00', '2026-12-10 08:12+00'),
    (6, 'b001', 'O105', 'C05',  60000, 'PAID',
     '2026-12-10 08:10+00', '2026-12-10 08:13+00'),
    (7, 'b001', 'O106', 'C06',  90000, 'PAID',
     '2026-12-10 08:20+00', '2026-12-10 08:22+00'),
    (8, 'b001', 'O107', 'C07',  45000, 'NEW',
     '2026-12-10 08:30+00', '2026-12-10 09:15+00');

CREATE TEMP TABLE source_manifest (
    batch_id        text PRIMARY KEY,
    expected_events bigint NOT NULL CHECK (expected_events >= 0),
    finalized_at    timestamptz
);

INSERT INTO source_manifest
VALUES ('b001', 8, '2026-12-10 10:00+00');

CREATE TEMP TABLE paid_ledger (
    order_id     text PRIMARY KEY,
    amount_vnd   numeric(14, 2) NOT NULL
);

INSERT INTO paid_ledger
VALUES
    ('O101', 120000),
    ('O102',  80000),
    ('O106',  95000);
~~~

The sample holds **8 raw rows**: one missing amount (3), one negative amount (4), two duplicate `O105` rows (5–6), one ledger amount mismatch (7), and one 45-minute late arrival (8). The finalized manifest declares **8 events**, so raw-vs-manifest count check hits **8/8 = 100%**, even though the batch contains blocking defects.

### 4.2. Flagging hard rules and warnings at row level

~~~sql
CREATE TEMP VIEW checked_orders AS
WITH keyed AS (
    SELECT
        r.*,
        NULLIF(UPPER(BTRIM(r.order_id)), '') AS order_key,
        COUNT(*) OVER (
            PARTITION BY
                r.batch_id, NULLIF(UPPER(BTRIM(r.order_id)), '')
        ) AS same_order_in_batch
    FROM gate_raw_orders r
)
SELECT
    k.*,
    (
        order_key IS NULL
        OR NULLIF(BTRIM(customer_id), '') IS NULL
        OR amount_vnd IS NULL
        OR amount_vnd <= 0
        OR (status IN ('NEW', 'PAID', 'CANCELLED')) IS NOT TRUE
        OR event_at IS NULL
        OR ingested_at IS NULL
        OR (order_key IS NOT NULL AND same_order_in_batch > 1)
    ) AS hard_failed,
    (
        event_at IS NOT NULL AND ingested_at IS NOT NULL
        AND ingested_at - event_at > INTERVAL '30 minutes'
    ) AS late_warning
FROM keyed k;

SELECT
    row_id, order_id, amount_vnd, hard_failed, late_warning
FROM checked_orders
ORDER BY row_id;
~~~

Output: rows **3, 4, 5, 6** have `hard_failed = true`; row **8** has `late_warning = true` with no hard failures. Remaining rows pass internal checks. In production, store detailed error codes so operators know *why* a row failed; summary booleans are solely for gate illustration.

Two ways to view duplicates: **2 rows in the duplicate key group** (`O105`), yet only **1 excess row** if policy expects one representative row per batch. Choosing which copy to keep must rely on event/version keys or source evidence, never random deletion.

### 4.3. Reconciling to detect accuracy failures

Rows passing hard rules with `status='PAID'` must match the ledger. `NEW` orders are ineligible for paid-amount reconciliation and receive `NOT_APPLICABLE` per policy.

~~~sql
CREATE TEMP VIEW reconciliation AS
SELECT
    c.row_id,
    c.batch_id,
    c.order_key,
    c.status,
    c.amount_vnd,
    p.amount_vnd AS ledger_amount_vnd,
    CASE
        WHEN c.status <> 'PAID' THEN 'NOT_APPLICABLE'
        WHEN p.order_id IS NULL THEN 'UNMATCHED'
        WHEN c.amount_vnd = p.amount_vnd THEN 'MATCH'
        ELSE 'MISMATCH'
    END AS result
FROM checked_orders c
LEFT JOIN paid_ledger p
  ON p.order_id = c.order_key
WHERE NOT c.hard_failed;

SELECT result, COUNT(*) AS rows
FROM reconciliation
GROUP BY result
ORDER BY result;
~~~

Output: **2 MATCH** (`O101`, `O102`), **1 MISMATCH** (`O106`: raw 90,000, ledger 95,000), **1 NOT_APPLICABLE** (`O107`), **0 UNMATCHED**. Ledger match rate across reconcilable rows is **2/3 ≈ 66.67%**, distinct from the overall ready-row share **3/8 = 37.5%**.

When computing accuracy, **never count `NOT_APPLICABLE` as MATCH** and never exclude `UNMATCHED` from coverage metrics. If the ledger stores multiple rows per order (partial payments, refunds), aggregate the ledger at matching transaction grain, currency, and cutoff before reconciling.

### 4.4. Aggregating metrics and computing the gate decision

Measure volumes across **the same batch**; production systems track `run_id` so batches missing manifests still get evaluated. CTE `target_batch` prevents a batch with a missing manifest from disappearing from results.

~~~sql
WITH target_batch AS (
    SELECT 'b001'::text AS batch_id
),
metrics AS (
    SELECT
        t.batch_id,
        m.expected_events,
        m.finalized_at,
        (SELECT COUNT(*)
         FROM gate_raw_orders r
         WHERE r.batch_id = t.batch_id) AS received_events,
        (SELECT COUNT(*)
         FROM checked_orders c
         WHERE c.batch_id = t.batch_id
           AND c.hard_failed) AS hard_failed_rows,
        (SELECT COUNT(*)
         FROM checked_orders c
         WHERE c.batch_id = t.batch_id
           AND c.late_warning) AS late_rows,
        (SELECT COUNT(*)
         FROM reconciliation r
         WHERE r.batch_id = t.batch_id
           AND r.result = 'MISMATCH') AS mismatch_rows,
        (SELECT COUNT(*)
         FROM reconciliation r
         WHERE r.batch_id = t.batch_id
           AND r.result = 'UNMATCHED') AS unmatched_rows,
        (SELECT COUNT(*)
         FROM reconciliation r
         WHERE r.batch_id = t.batch_id
           AND r.result IN ('MATCH', 'NOT_APPLICABLE'))
            AS ready_rows
    FROM target_batch t
    LEFT JOIN source_manifest m
      ON m.batch_id = t.batch_id
)
SELECT
    *,
    ROUND(
        100.0 * received_events / NULLIF(expected_events, 0), 2
    ) AS source_coverage_pct,
    ROUND(
        100.0 * ready_rows / NULLIF(received_events, 0), 2
    ) AS ready_pct,
    CASE
        WHEN finalized_at IS NULL THEN 'HOLD'
        WHEN expected_events <> received_events
          OR hard_failed_rows > 0
          OR mismatch_rows > 0
          OR unmatched_rows > 0 THEN 'BLOCK'
        WHEN late_rows > 0 THEN 'WARN'
        ELSE 'PASS'
    END AS gate_status
FROM metrics;
~~~

Expected output:

| Metric | Value | Interpretation |
| --- | ---: | --- |
| `expected_events` | 8 | Finalized manifest expects 8 events. |
| `received_events` | 8 | Expected event count received. |
| `source_coverage_pct` | 100% | **Does not prove** unique keys or accurate content. |
| `hard_failed_rows` | 4 | Rows 3, 4, 5, 6 failed hard rules. |
| `late_rows` | 1 | Row 8 arrived late; WARN under illustrative policy. |
| `mismatch_rows` | 1 | Row 7 mismatches ledger amount. |
| `unmatched_rows` | 0 | No missing ledger rows among hard-passed PAID rows. |
| `ready_rows` | 3 | Rows 1, 2, 8 qualify for publish prep under example checks. |
| `ready_pct` | 37.5% | Share of data eligible for publish review, **not yet published**. |
| **`gate_status`** | **BLOCK** | Hard rule failures and reconciliation mismatch remain. |

This example's policy requires **whole-batch integrity**: despite 3 ready rows, **no rows from this batch publish** to financial reports. If consumers permit partial publishing, explicitly flag the incomplete release, isolate bad rows, and reconcile downstream aggregates.

**Example limitations:** the query evaluates a single batch and assumes all checks ran cleanly. Production needs job/metric statuses, deadlines, `run_id`, and verification that all mandatory checks completed on matching versions before evaluating policy. If no manifest exists, `HOLD`; past deadline, transition to `BLOCK` per contract to avoid hanging indefinitely.

## 5. Building a policy engine in Java

SQL computes metrics and evidence; Java can standardize gate decisions across pipelines. Separate **metric collection** from **decision evaluation** so one rule set applies consistently across runs.

The **Java 17+** snippet below uses the standard library. Input metrics are assumed to come from **the same run/snapshot**. HOLD triggers when manifest is unfinalized, metrics are invalid, or mandatory checks haven't finished.

~~~java
import java.util.ArrayList;
import java.util.List;

public class DataQualityGate {
    enum State { PASS, WARN, BLOCK, HOLD }

    record Metrics(
        long expectedEvents,
        long receivedEvents,
        long hardFailedRows,
        long mismatchRows,
        long unmatchedRows,
        long lateRows,
        boolean manifestFinalized,
        boolean validationComplete,
        boolean reconciliationComplete
    ) {}

    record Evaluation(State state, List<String> findings) {
        boolean mayPublish() {
            return state == State.PASS || state == State.WARN;
        }
    }

    static Evaluation evaluate(Metrics m) {
        List<String> findings = new ArrayList<>();

        if (!m.manifestFinalized()
                || !m.validationComplete()
                || !m.reconciliationComplete()) {
            findings.add("EVIDENCE_INCOMPLETE");
            return new Evaluation(State.HOLD, List.copyOf(findings));
        }

        if (m.expectedEvents() < 0 || m.receivedEvents() < 0
                || m.hardFailedRows() < 0 || m.mismatchRows() < 0
                || m.unmatchedRows() < 0 || m.lateRows() < 0
                || m.hardFailedRows() > m.receivedEvents()
                || m.lateRows() > m.receivedEvents()) {
            findings.add("INVALID_METRICS");
            return new Evaluation(State.HOLD, List.copyOf(findings));
        }

        State state = State.PASS;

        if (m.expectedEvents() != m.receivedEvents()) {
            findings.add("SOURCE_COUNT_MISMATCH");
            state = State.BLOCK;
        }
        if (m.hardFailedRows() > 0) {
            findings.add("HARD_RULE_FAILURE");
            state = State.BLOCK;
        }
        if (m.mismatchRows() > 0) {
            findings.add("LEDGER_MISMATCH");
            state = State.BLOCK;
        }
        if (m.unmatchedRows() > 0) {
            findings.add("UNMATCHED_LEDGER");
            state = State.BLOCK;
        }
        if (m.lateRows() > 0) {
            findings.add("LATE_ARRIVAL");
            if (state == State.PASS) state = State.WARN;
        }
        return new Evaluation(state, List.copyOf(findings));
    }

    public static void main(String[] args) {
        Metrics batch = new Metrics(
            8, 8, 4, 1, 0, 1,
            true, true, true
        );
        Evaluation result = evaluate(batch);
        System.out.println(result.state());     // BLOCK
        System.out.println(result.findings());  // specific reasons
        System.out.println(result.mayPublish()); // false

        Metrics warningOnly = new Metrics(
            8, 8, 0, 0, 0, 1,
            true, true, true
        );
        System.out.println(evaluate(warningOnly).state()); // WARN
    }
}
~~~

This Java code is an **illustrative decision engine**, not a complete governance platform. If an essential check didn't run yet defaulted to `0 errors`, count-only checks yield false PASSes. Production needs a **check-result manifest**: `required_rule_ids`, versions, completion states, evaluated row counts, source snapshots, and watermarks. Proceed to PASS/WARN/BLOCK only once all mandatory checks are complete and valid.

When missing evidence blocks publishing, define timeout/exception policies explicitly: past deadline, `EVIDENCE_INCOMPLETE` must neither linger in HOLD forever nor flip to PASS. Implement timeout → BLOCK policies, ops alerts, and idempotent retries.

## 6. Wiring quality gates into safe publishing workflows

### 6.1. Separating evaluation and publishing

Compute on a **specific staging version/snapshot**, then publish under control. A typical flow:

1. **Prepare:** bind `run_id`, batch, partition, source snapshot, schema version, and rule-set version.
2. **Close inputs:** establish watermark/grace period; receive source manifest or confirm period close. Data arriving afterward follows late-event policy.
3. **Measure and save evidence:** profiling, rule failures, uniqueness, relationship checks, reconciliations, latency. Store raw numerators and denominators, not just rates.
4. **Evaluate gate:** run a pinned policy version to emit status and severity-tagged findings.
5. **Publish:** when authorized, perform **atomic publishing** if supported (e.g., transactions or pointer swap to prepared snapshot). Readers never see half-written tables.
6. **Post-publish monitoring:** record publish time, published snapshot, gate decision, and owner; keep watching late events and delayed errors.

**Idempotency:** re-running the same event after network faults must never emit duplicate records. Pick proper `event_id` or `(business_id, version)` keys; avoid inferring duplicates solely from `order_id` on CDC streams.

**Snapshot consistency:** never use metrics from table A in run 17 to certify table B in run 18. Evidence and published datasets must align to the exact same verified snapshot or version criteria.

### 6.2. Partial publishing and quarantine

Some products allow publishing valid rows while quarantining bad rows. This is a **business choice** requiring conditions:

| Criterion | When partial publish may be considered | When to block the entire batch/partition |
| --- | --- | --- |
| Intended use | Exploratory analytics with disclosed coverage or test data | Period-end financial reports requiring complete, accurate totals |
| Error scope | Isolated to separable rows without distorting remaining aggregates | Duplicate keys, broken reference tables, missing partitions, or aggregate-altering defects |
| Evidence | Exact good/bad row counts known, with manifests and replay lineage | Missing row set or root cause unconfirmed |
| Downstream | Consumer tolerates incomplete releases with watermarks and versions | Consumer assumes complete data and cannot handle retroactive restatements |

If partial publishing is enabled, publish **accompanying metadata**: `quality_status=PARTIAL`, `source_expected_count`, `accepted_count`, `quarantined_count`, missing time window, `run_id`, cutoff time, and expected backfill ETA if any. Quarantined rows must retain raw payloads or immutable pointers plus `rule_code`, never silently deleted to boost PASS rates.

### 6.3. Time-bounded exception governance

Exceptions (`waiver`) must never mean directly fudging metrics or flipping `BLOCK` to `PASS` at will. Require at minimum:

- `waiver_id`, `rule_id/version`, scope (dataset/partition/group), reason, risk level, and impacted consumers.
- Requester, authorized approver, `approved_at`, and `expires_at`.
- Temporary constraints (e.g., restricted from financial use), compensating checks, and remediation plan.
- Audit log recording which waivers a gate decision relied upon.

Dashboards should surface **BLOCK_WITH_APPROVED_EXCEPTION** or an equivalent status per policy so users know conditional risk acceptance occurred. Check waiver expiration before every application.

## 7. Choosing thresholds and preventing false alarms

Too loose a gate leaks bad data; too sensitive a gate constantly stalls pipelines. Balance by checking:

- **Baseline reliability:** compare matching weekdays, seasonality, hours, products, and partition boundaries. Holidays or promo campaigns create valid volume drift.
- **Sample size:** 50% of 2 rows differs vastly from 50% of 20,000 rows. Combine absolute error counts, rates, and consecutive window checks.
- **Data completeness:** never compare an open, still-ingesting day against closed days; verify watermarks and async feeds reached cutoff.
- **Operational quotas:** define retries, backoff, alert deduplication, and on-call escalation.
- **Consumer-driven severity:** a missing description may only WARN in overview dashboards yet BLOCK when used as a business join key.
- **Rule definition shifts:** new schema/rule versions can spike error counts while underlying data stayed unchanged; record policy history for fair comparisons.

Illustrative conditional policy:

| Situation | Reasonable conclusion |
| --- | --- |
| `amount_vnd <= 0` on collection order, even one row | **BLOCK** row or period depending on business requirements. |
| Manifest missing before deadline | **HOLD**, emit missing-evidence signal. |
| Manifest missing past deadline | **BLOCK** + alert source owner. |
| Orders jump 200% during a confirmed promo day | Do not auto-BLOCK; assess against promo-adjusted baseline. |
| p95 latency rises while all events stay within hard SLA | WARN or MONITOR per policy. |
| Ledger reconciliation still `UNMATCHED` before sync deadline | HOLD unfinalized subset; BLOCK past deadline if policy demands. |

## 8. Operating the gate as a production service

Data quality metrics and **quality-control health metrics** must be monitored separately.

| Group | Suggested metrics | Question |
| --- | --- | --- |
| **Data** | `hard_failed_rows`, `invalid_pct`, `duplicate_excess_rows` | Where is data failing and how badly? |
| **Coverage** | `received_events / expected_events`, `missing_partitions` | Were whole events/partitions dropped unseen by row rules? |
| **Reconciliation** | `match_pct`, `unmatched_rows`, `ledger_snapshot_age` | Are authoritative sources present and matching? |
| **Timeliness** | `late_event_pct`, `published_freshness_minutes`, `on_time_publish_pct` | Did data arrive and publish on schedule? |
| **Gate** | PASS/WARN/BLOCK/HOLD decision counts; `gate_evaluation_duration` | Is the gate stable, stuck, or over-blocking? |
| **Remediation** | Time to detect, time to resolve, replay counts, recurring defects | How fast do alerts recover into clean data? |

Every gate result should persist: `gate_id`, `policy_version`, `dataset`, `run_id`, `batch_id`, `partition`, `source_snapshot_id`, `evaluated_at`, `decision`, `findings`, metric numerators/denominators, `watermark`, owner, and evidence/quarantine references.

When displaying overall rates, **sum numerators and denominators across non-overlapping groups before dividing**. Never average percentages across differently sized groups. Also never sum violations across rules as defective records: one row failing both amount and status counts **once** in `affected_rows`.

Never use `order_id`, customer IDs, or sensitive payloads as time-series metric labels: that explodes cardinality and leaks PII. Keep granular IDs in access-controlled evidence stores.

### 8.1. What to do when a gate BLOCKs

Auditable remediation workflow:

1. **Isolate:** identify rule, batch/partition, policy version, affected cohorts, and consuming systems.
2. **Preserve evidence:** retain raw payloads, manifests, reconciliation outputs, metrics, and controlled failure samples; never edit raw inputs in place.
3. **Classify root cause:** source error, schema break, mapping bug, retry/CDC defect, missing reference, sync delay, or true monetary error.
4. **Fix at the right layer:** fix authoritative sources or transformation logic; never blindly apply `ABS(amount)` or pick an arbitrary duplicate row.
5. **Replay safely:** re-ingest by event/batch using idempotency keys, preserving lineage and applying exact rule/policy versions.
6. **Re-measure:** reconcile counts/keys/totals, rerun all hard rules, and check timeliness on repaired data.
7. **Publish and close:** atomically swap snapshot if gate authorizes; document before/after data, approvers, and recurrence prevention.

If bad data published before the gate existed, assess **downstream impact** (dashboards, reports, training sets, APIs) and schedule restatements/notifications per organizational process.

## 9. Practice exercises

Using the PostgreSQL and Java assets from Sections 4–5:

1. **Interpret metrics:** explain why `source_coverage_pct = 100%` yet `gate_status = BLOCK`. Identify the specific hard-failed rows and ledger-mismatch row.
2. **Change severity:** suppose > 30-minute lateness becomes a hard requirement for real-time reporting. Update SQL and Java policies so `late_rows > 0` triggers BLOCK. Explain the impact on row 8.
3. **Test HOLD:** set `finalized_at = NULL` in the manifest. What state must the gate return? Specify what must be added so HOLD transitions to BLOCK after deadline.
4. **Test WARN:** fix amount defects, drop valid retry duplicates, and re-reconcile ledger so zero hard failures/mismatches remain while keeping one late event. Under an alert-permitting policy, what gate state is returned?
5. **Missing manifest:** delete the manifest in the temp session and re-run the query. Why must we never assume `expected_events = received_events` when no manifest exists?
6. **Grain mismatch:** suppose the manifest reports 8 **unique orders**, whereas raw has 8 **event receptions**. Is the coverage calculation trustworthy? Which key or quantity must be used instead?
7. **Partial publish:** an analytics consumer accepts publishing the 3 ready rows, whereas financial reporting requires the full batch. Design the metadata and two gate policies accordingly.
8. **Test policy code:** design Java test inputs confirming PASS/WARN/BLOCK/HOLD precedence, including missing metrics and invalid counts. Ensure missing-evidence inputs never PASS.
9. **Monitoring:** define metrics and alerts for three incidents: pipeline missed manifest, incomplete volume where all received rows pass validity, and fresh raw data alongside a stale published table.

### Reference answers

On the initial sample: **8 received rows**, **4 hard-failed rows** (3, 4, 5, 6), **1 ledger amount mismatch** (7), **1 late-only row** (8). Two matching PAID rows and one NEW row outside ledger scope yield **3 ready rows**, yet **the batch gate stays BLOCK** under the whole-batch integrity contract. Once all hard rules and accuracy pass with an acceptable lateness warning, status becomes **WARN**. If mandatory manifests/reconciliations are incomplete, the system must **HOLD** until evidence finishes or the configured deadline expires.

## Key takeaways

A reliable quality gate answers: **which data**, **used for what**, **measured by which rules**, **as of when**, **whether evidence is complete**, and **what actions follow violations**. Separate **PASS, WARN, BLOCK, HOLD**, use metrics with clear denominators and scopes, reconcile against authoritative sources, bind decisions to data/policy versions, and maintain the recovery path **quarantine → fix → replay → reconcile → publish**. Good gates stop bad data from reaching consumers while making every decision explainable, actionable, and monitorable.
