# Representing Unverifiable Accuracy Results

## Lesson Objectives

In the **DATA_QUALITY** module, **accuracy** answers the question: *does the data value reflect real-world truth or an authoritative source at the exact same business point in time?* A value with the right type, non-null, within valid domain bounds, and free of duplicate keys can still contradict a document or trustworthy source.

The tricky part of this lesson in the **Accuracy** chapter is: **when sufficient verification evidence is unavailable, you must never automatically conclude data is right or wrong**. A `NULL`, `UNKNOWN`, or `NOT_VERIFIED` result is not a `MATCH`; conversely, a temporarily missing reference ledger does not by itself prove the business amount is wrong.

After this lesson, learners can:

1. Distinguish **verified accurate**, **verified inaccurate**, **out of scope**, and **not yet verifiable** using explicit statuses.
2. Explain causes of unverifiability: missing reference record, sync deadline not yet reached, stale snapshot, multiple conflicting proofs, or untrusted source.
3. Define **verification coverage**, **accuracy on the reconciled subset**, and **inconclusive data rate** with exact numerators/denominators.
4. Use PostgreSQL SQL and Java 17+ to persist verification states and enforce quality gates.
5. Design re-verification, monitoring, quarantine, and conditional publication workflows without turning **unknown** into **valid**.
6. Distinguish accuracy from **completeness, validity, consistency, uniqueness, and timeliness** across the pipeline.

## 1. Why Does "Unverifiable" Not Mean "Inaccurate"?

Look at three orders all carrying positive amounts:

| Order | Value in Orders Table | Payment Ledger Evidence | Conclusion at Reconciliation Period |
| --- | ---: | --- | --- |
| O101 | 120,000 VND | Trustworthy document confirms 120,000 VND | **MATCH** – verified and matching. |
| O102 | 90,000 VND | Trustworthy document confirms 85,000 VND | **MISMATCH** – evidenced discrepancy. |
| O103 | 75,000 VND | No corresponding document found yet | **UNMATCHED** – insufficient evidence to verify value. |

For O103, do not call 75,000 VND **accurate** merely because `amount_vnd > 0`; nor automatically call it **wrong value** if the payment ledger has not finalized or join keys are unresolved. However, once the document deadline passes, not finding a match may be a **cross-system completeness or consistency error**, causing the quality gate to **BLOCK** while still not knowing what the true amount should be.

Three concepts to separate:

- **Validity:** 75,000 VND is positive and has the right precision per VND policy.
- **Accuracy:** is 75,000 VND true against the transaction/authoritative source? Evidence is required.
- **Verification status:** does the system have enough trustworthy evidence to reach an accuracy verdict yet?

**Verification state** is part of the measurement output, not a default value of the accuracy dimension. Inability to measure accuracy is an **observability gap** that must be surfaced separately.

## 2. Designing a State Model with Clear Semantics

### 2.1. Recommended Statuses

| Status | Identification Condition | Counted as Verified? | Counted as Accurate? |
| --- | --- | --- | --- |
| `MATCH` | Target value equals authoritative source value under valid comparison rules | **Yes** | **Yes, within verification scope** |
| `MISMATCH` | Same key, snapshot, unit, valid rules, yet value differs from authoritative source | **Yes** | **No** |
| `UNMATCHED` | No reference record found for matching key/scope | **No** | **Inconclusive** |
| `PENDING_EVIDENCE` | Evidence is preliminary, before finalization, or still syncing | **No** | **Inconclusive** |
| `STALE_REFERENCE` | Evidence exists yet belongs to an unsuitable period/snapshot | **No** | **Inconclusive** |
| `AMBIGUOUS_REFERENCE` | Multiple competing proofs where rules cannot select an authoritative one | **No** | **Inconclusive** |
| `UNTRUSTED_EVIDENCE` | Reference source/record is unapproved, revoked, or lacks provenance | **No** | **Inconclusive** |
| `INVALID_REFERENCE` | Reference evidence lacks required value or fails comparison preconditions | **No** | **Inconclusive** |
| `INVALID_CANDIDATE` | Input value or key fails minimum comparison preconditions | **No** | **Accuracy inconclusive**, yet already has validity/completeness defect |
| `NOT_APPLICABLE` | Record lies outside the published reconciliation scope | **No** | **Not applicable**, not "accurate" |

An organization may use fewer or more status codes. What matters is **never collapsing everything into a boolean `is_accurate`** where `NULL` turns uncontrollably into `TRUE`/`FALSE`. You can emit an aggregate `NOT_VERIFIED` status for dashboards while preserving **specific reason codes** for operations.

### 2.2. Separating Value Verdict from Process Verdict

An `UNMATCHED` record can simultaneously carry:

- `accuracy_verification = UNKNOWN` – unknown whether the amount is right or wrong;
- `reference_completeness = FAILED` – required ledger still missing past SLA;
- `gate_status = BLOCK` – not yet releasable to financial reports.

These three statements **do not contradict each other**. `BLOCK` is a decision on **whether data may be used**, whereas `MISMATCH` is a specific conclusion about a **proven value discrepancy**.

Likewise, `MATCH` only asserts that an evidenced comparison passed. If the ledger itself is wrong or an approved snapshot misses some transactions, `MATCH` **does not guarantee absolute truth**. Always record scope, authoritative source, cutoff, and source trust level.

### 2.3. Two-Axis Model

Instead of a single "true/false" flag, view the outcome along two axes:

| Axis | Possible States | Purpose |
| --- | --- | --- |
| **Evidence axis** | `VERIFIED`, `UNVERIFIED`, `NOT_APPLICABLE` | Indicates whether a valid basis for comparison exists. |
| **Value verdict axis** | `MATCH`, `MISMATCH`, `UNDETERMINED`, `NOT_APPLICABLE` | Indicates the comparison outcome. |

A record lacking a document is `(UNVERIFIED, UNDETERMINED)`; a record differing from a valid ledger amount is `(VERIFIED, MISMATCH)`. **Never allow `(UNVERIFIED, MATCH)`** in a data contract, as that is an unsubstantiated verdict.

## 3. Preconditions for a Valid Accuracy Verification

Before declaring two values "matching," confirm **comparable evidence**:

1. **Right entity and key:** `order_id`, `transaction_id`, or versioned key representing the exact same entity/transaction.
2. **Right grain:** one order may have multiple payments; aggregate payments or reconcile per payment event per contract, never JOINing arbitrarily and multiplying rows.
3. **Right business timestamp:** document and transaction share the same closing period, timezone, cutoff, and effective record.
4. **Right unit:** amounts share currency, gross/net, fee and refund policies; quantities share measurement unit.
5. **Right source:** an approved source with authority to confirm the truth being compared, backed by lineage and governance.
6. **Right evidence status:** preliminary, revoked, or unfinalized results do not count as final evidence.
7. **Complete data:** source/target complete per watermark and wait window; while syncing, conclusions are provisional.
8. **Right comparison method:** exact equality vs. defined tolerance per domain, precision, and rounding; never use arbitrary tolerance to hide discrepancies.

For example, `100.00 USD` and `10000 VND` cannot be compared directly. Foreign currency conversion requires an **approved FX rate for the exact period**, and the quote itself needs a source and validity interval. Without an FX rate, the status is **missing conversion evidence**, not match/mismatch.

### 3.1. Evidence Has Versions and Data Age

A source trustworthy yesterday is not automatically valid evidence today. Retain:

| Metadata | Example | Operational Value |
| --- | --- | --- |
| `reference_system` | `PAYMENT_LEDGER` | Approved reconciliation source. |
| `source_snapshot_id` | `snap-20261210-v1` | Authoritative source data version. |
| `verification_status` | `FINAL` or `PRELIMINARY` | Whether source is finalized. |
| `trusted` / `approval_id` | `true` / approval ID | Trust/provenance state. |
| `verified_at` | When document was verified | Audit trail and timeliness tracking. |
| `as_of` | When the gate consumed the result | Prevents using future evidence. |
| `rule_version` | `accuracy.amount@v1` | Enables reproducing identical comparison rules. |
| `comparison_key` | `order_id`, payment ID | Confirms same subject was compared. |

A **different snapshot ID** is not automatically stale if the contract allows historical references; the practice exercise below assumes **only the official snapshot registered for the batch** is accepted. Real systems must specify compatible snapshot selection rules rather than comparing string IDs naively.

## 4. Designing Metrics That Never Turn "Unknown" into "Valid"

Suppose a batch has:

- \(N\): rows within **accuracy verification scope**.
- \(V\): rows **with valid comparison evidence**, comprising `MATCH` and `MISMATCH`.
- \(C\): **`MATCH`** rows.
- \(W\): **`MISMATCH`** rows.
- \(U=N-V\): **unverifiable** rows.
- \(A\): **`NOT_APPLICABLE`** rows outside measurement scope.

When classification is exhaustive and mutually exclusive:

\[
N = C + W + U,\qquad V = C + W.
\]

Metrics to report **simultaneously**:

| Metric | Formula | How to Read |
| --- | --- | --- |
| `verification_coverage_pct` | \(100 \times V/N\) | What percentage of subjects **needing verification** reached a conclusion? |
| `verified_accuracy_pct` | \(100 \times C/V\) | Among **verified subjects**, what percentage matched? |
| `verified_mismatch_pct` | \(100 \times W/V\) | Among verified subjects, what percentage showed a clear discrepancy? |
| `unverified_pct` | \(100 \times U/N\) | What percentage of subjects lack an accuracy verdict? |
| `confirmed_match_over_eligible_pct` | \(100 \times C/N\) | What percentage of all in-scope subjects are **proven matching**? Never call this overall batch accuracy. |

**Zero denominator:** if `N=0`, coverage is undefined/not applicable and requires checking separately whether the batch was supposed to contain rows. If `V=0`, `verified_accuracy_pct` is also **undefined** — never replace with 100% ("zero mismatches seen") or 0% ("zero matches seen").

**Zero `MISMATCH` rows does not mean all rows `MATCH`.** If 1,000 records went unchecked, the proven error rate may be 0 while overall accuracy remains unknown.

### 4.1. Example of Low Coverage with High Accuracy on the Checked Subset

| Batch | Needing Verification \(N\) | Verified \(V\) | Matched \(C\) | Coverage | Accuracy on Verified Subset |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 100 | 10 | 10 | 10% | 100% |
| B | 100 | 100 | 98 | 100% | 98% |

Do not conclude Batch A is more accurate than Batch B: Batch A verified only **10%**. Both metrics must appear side-by-side on dashboards, with **absolute counts**.

When auditing via random sample instead of 100%, explicitly report **sample size, sampling method, statistical uncertainty**, and the uninspected share. A sample match rate **is not automatically the verified rate of the whole table**. If using statistical estimation, name it differently like `estimated_accuracy_pct`, never mixing it with `verified_accuracy_pct`.

## 5. PostgreSQL Example: Preserving Unverified Records

The queries below use **PostgreSQL**, executed sequentially in **one session** due to temporary tables. The example uses a Dec 10, 2026 order batch with registered reconciliation snapshot `snap-20261210-v1` as of `2026-12-10 12:00:00+00`.

To keep the exercise focused on state representation, we assume **one row per current order** in `candidate_orders`, with unique `order_id`. If real data uses CDC or multiple payments per order, redefine grain and aggregation before applying the query.

### 5.1. Candidate and Payment Evidence Tables

~~~sql
CREATE TEMP TABLE candidate_orders (
    order_id     text PRIMARY KEY,
    order_status text NOT NULL,
    amount_vnd   numeric(14, 2),
    event_at     timestamptz NOT NULL
);

INSERT INTO candidate_orders
    (order_id, order_status, amount_vnd, event_at)
VALUES
    ('O101', 'PAID', 120000, '2026-12-10 08:00+00'),
    ('O102', 'PAID',  90000, '2026-12-10 08:10+00'),
    ('O103', 'PAID',  75000, '2026-12-10 08:20+00'),
    ('O104', 'PAID',  50000, '2026-12-10 08:30+00'),
    ('O105', 'PAID',  66000, '2026-12-10 08:40+00'),
    ('O106', 'PAID',  40000, '2026-12-10 08:50+00'),
    ('O107', 'PAID',  10000, '2026-12-10 09:00+00'),
    ('O108', 'NEW',   30000, '2026-12-10 09:10+00'),
    ('O109', 'PAID',  48000, '2026-12-10 09:20+00'),
    ('O110', 'PAID',   NULL, '2026-12-10 09:30+00');

CREATE TEMP TABLE ledger_evidence (
    evidence_id         bigint PRIMARY KEY,
    order_id            text NOT NULL,
    verified_amount_vnd numeric(14, 2),
    snapshot_id         text NOT NULL,
    verification_status text NOT NULL,
    trusted             boolean NOT NULL,
    verified_at         timestamptz NOT NULL
);

INSERT INTO ledger_evidence
    (evidence_id, order_id, verified_amount_vnd, snapshot_id,
     verification_status, trusted, verified_at)
VALUES
    (1, 'O101', 120000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:00+00'),
    (2, 'O102',  85000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:02+00'),
    (3, 'O104',  50000, 'snap-20261209-v1', 'FINAL', true,
     '2026-12-09 11:00+00'),
    (4, 'O105',  66000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:05+00'),
    (5, 'O105',  67000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:06+00'),
    (6, 'O106',  40000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:08+00'),
    (7, 'O107',  10000, 'snap-20261210-v1', 'FINAL', false,
     '2026-12-10 10:10+00'),
    (8, 'O109',  48000, 'snap-20261210-v1', 'PRELIMINARY', true,
     '2026-12-10 10:12+00'),
    (9, 'O110', 110000, 'snap-20261210-v1', 'FINAL', true,
     '2026-12-10 10:15+00');
~~~

The data covers these cases:

- `O101` and `O106`: final, trustworthy evidence matching amounts.
- `O102`: final, trustworthy evidence yet **5,000 VND discrepancy**.
- `O103`: no reconciliation row.
- `O104`: reference from another snapshot, unaccepted under sample policy.
- `O105`: two competing documents for the same order without a selection rule.
- `O107`: reference shares the same amount yet `trusted = false`.
- `O108`: order status `NEW`, outside the paid-amount reconciliation scope.
- `O109`: `PRELIMINARY` document, not yet finalized.
- `O110`: candidate missing amount, impossible to compare accuracy even though ledger holds an amount.

### 5.2. Avoiding 1:N JOINs That Multiply Rows

If `candidate_orders` JOINs directly with `ledger_evidence`, `O105` yields **two rows** and can skew counts, especially with `WHERE amount_vnd = verified_amount_vnd`. Therefore, count **evidence rows** per key first before drawing a verdict.

~~~sql
CREATE TEMP VIEW evidence_by_order AS
SELECT
    order_id,
    COUNT(*) AS reference_rows,
    MIN(verified_amount_vnd) AS reference_amount,
    MIN(snapshot_id) AS reference_snapshot,
    MIN(verification_status) AS reference_status,
    BOOL_AND(trusted) AS source_trusted,
    MAX(verified_at) AS last_verified_at
FROM ledger_evidence
GROUP BY order_id;
~~~

In this view, `MIN(...)` only populates representative columns when **exactly one proof exists**; if `reference_rows > 1`, the rule must assign `AMBIGUOUS_REFERENCE` **before comparing amounts**, never guessing the true record from MIN/MAX.

If real data contains multiple valid partial payments for one order, policy must define how to select **payment ID**, final amount, or ledger sum first. The demo assumes one final document per `PAID` order.

### 5.3. Classifying States in Evidence-Protecting Order

~~~sql
CREATE TEMP VIEW accuracy_evaluation AS
SELECT
    o.order_id,
    o.order_status,
    o.amount_vnd,
    COALESCE(e.reference_rows, 0) AS reference_rows,
    e.reference_amount,
    e.reference_snapshot,
    e.reference_status,
    e.source_trusted,
    e.last_verified_at,
    CASE
        WHEN o.order_status IS NULL
          OR o.order_status NOT IN ('PAID', 'NEW', 'CANCELLED')
            THEN 'INVALID_CANDIDATE'
        WHEN o.order_status <> 'PAID'
            THEN 'NOT_APPLICABLE'
        WHEN o.amount_vnd IS NULL
            THEN 'INVALID_CANDIDATE'
        WHEN e.reference_rows IS NULL
            THEN 'UNMATCHED'
        WHEN e.reference_rows <> 1
            THEN 'AMBIGUOUS_REFERENCE'
        WHEN e.reference_snapshot
             IS DISTINCT FROM 'snap-20261210-v1'
            THEN 'STALE_REFERENCE'
        WHEN e.reference_status IS DISTINCT FROM 'FINAL'
            THEN 'PENDING_EVIDENCE'
        WHEN e.source_trusted IS DISTINCT FROM TRUE
            THEN 'UNTRUSTED_EVIDENCE'
        WHEN e.reference_amount IS NULL
            THEN 'INVALID_REFERENCE'
        WHEN e.last_verified_at >
             TIMESTAMPTZ '2026-12-10 12:00:00+00'
            THEN 'FUTURE_EVIDENCE'
        WHEN o.amount_vnd = e.reference_amount
            THEN 'MATCH'
        ELSE 'MISMATCH'
    END AS accuracy_status
FROM candidate_orders AS o
LEFT JOIN evidence_by_order AS e
  ON e.order_id = o.order_id;

SELECT
    order_id, amount_vnd, reference_amount,
    reference_rows, accuracy_status
FROM accuracy_evaluation
ORDER BY order_id;
~~~

**Why does `CASE` order matter?**

1. Out-of-scope records (`NEW`) must not enter the `PAID` accuracy denominator.
2. Never compare a missing (`NULL`) value with the ledger and default to "mismatch"; assign `INVALID_CANDIDATE`.
3. Missing, multiple, wrong snapshot, unfinalized, or untrusted: **forbidden to conclude MATCH/MISMATCH**.
4. Only after both values qualify for comparison should equality vs. difference be evaluated.

Expected output:

| Order | `accuracy_status` | Business Verdict |
| --- | --- | --- |
| O101 | `MATCH` | Verified and matching |
| O102 | `MISMATCH` | Verified and value mismatch |
| O103 | `UNMATCHED` | No evidence yet |
| O104 | `STALE_REFERENCE` | Evidence does not match required snapshot |
| O105 | `AMBIGUOUS_REFERENCE` | Multiple proofs not yet resolved |
| O106 | `MATCH` | Verified and matching |
| O107 | `UNTRUSTED_EVIDENCE` | Equal value yet untrusted source |
| O108 | `NOT_APPLICABLE` | Not a `PAID` order |
| O109 | `PENDING_EVIDENCE` | Evidence not yet final |
| O110 | `INVALID_CANDIDATE` | Missing value to compare |

Notably, `O107` shares the **exact same amount** across both tables yet **is not assigned `MATCH`** because the reference is unaccepted. `O110` lacks an amount—a candidate completeness/validity defect; its accuracy status stays **inconclusive**, never filled with 0 or auto-copied from the ledger.

In real systems, when one row exhibits multiple defects simultaneously (e.g., both stale and untrusted), store **all defect flags** and treat `accuracy_status` as the **primary reason** by priority order. Never let `CASE` order accidentally hide secondary clues during investigation.

### 5.4. Computing Accuracy and Verification Coverage from Base Counts

~~~sql
WITH summary AS (
    SELECT
        COUNT(*) FILTER (
            WHERE order_status = 'PAID'
        ) AS eligible_rows,
        COUNT(*) FILTER (
            WHERE accuracy_status = 'MATCH'
        ) AS confirmed_matches,
        COUNT(*) FILTER (
            WHERE accuracy_status = 'MISMATCH'
        ) AS confirmed_mismatches,
        COUNT(*) FILTER (
            WHERE accuracy_status = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM accuracy_evaluation
),
metrics AS (
    SELECT
        *,
        confirmed_matches + confirmed_mismatches AS comparable_rows,
        eligible_rows - confirmed_matches - confirmed_mismatches
            AS unverified_rows
    FROM summary
)
SELECT
    *,
    ROUND(
        100.0 * comparable_rows / NULLIF(eligible_rows, 0), 2
    ) AS verification_coverage_pct,
    ROUND(
        100.0 * confirmed_matches / NULLIF(comparable_rows, 0), 2
    ) AS verified_accuracy_pct,
    ROUND(
        100.0 * unverified_rows / NULLIF(eligible_rows, 0), 2
    ) AS unverified_pct,
    ROUND(
        100.0 * confirmed_matches / NULLIF(eligible_rows, 0), 2
    ) AS confirmed_match_over_eligible_pct
FROM metrics;
~~~

Sample output:

| Metric | Result |
| --- | ---: |
| Total rows | 10 |
| `PAID` orders needing verification – `eligible_rows` | **9** |
| `NOT_APPLICABLE` | **1** |
| `MATCH` | **2** |
| `MISMATCH` | **1** |
| `comparable_rows` | **3** |
| `unverified_rows` | **6** |
| `verification_coverage_pct` | **33.33%** |
| `verified_accuracy_pct` | **66.67%** |
| `unverified_pct` | **66.67%** |
| `confirmed_match_over_eligible_pct` | **22.22%** |

**Never report "batch accuracy = 66.67%"**: that is only the match rate **within the 3/9 reconciled orders**. Nor call `22.22%` "batch accuracy": it is merely the share **proven matching** across all orders needing verification.

A monitoring screen should display side-by-side: **33.33% coverage**, **2/3 matched**, **1/3 mismatched**, **6/9 unverified**, and the breakdown of unverified causes. Missing evidence can carry greater impact than a pretty accuracy rate.

### 5.5. Analyzing Causes of Missing Evidence

~~~sql
SELECT
    accuracy_status,
    COUNT(*) AS order_count
FROM accuracy_evaluation
GROUP BY accuracy_status
ORDER BY accuracy_status;

SELECT
    order_id,
    accuracy_status,
    reference_rows,
    reference_snapshot,
    reference_status,
    source_trusted
FROM accuracy_evaluation
WHERE accuracy_status NOT IN ('MATCH', 'MISMATCH', 'NOT_APPLICABLE')
ORDER BY order_id;
~~~

The second query returns the exact **six orders** needing additional data or resolution before concluding accuracy. Group by `source_system`, `partition`, `verification_status`, and `rule_version` to spot which source reduces coverage.

For BI views or APIs, return **structured status codes**, such as:

~~~json
{
  "order_id": "O103",
  "amount_vnd": 75000,
  "accuracy": {
    "evidence_status": "UNVERIFIED",
    "comparison_result": "UNDETERMINED",
    "reason_code": "UNMATCHED",
    "reference_system": "PAYMENT_LEDGER",
    "source_snapshot_id": "snap-20261210-v1",
    "verified_at": null
  }
}
~~~

`verified_at: null` here means **no verification timestamp yet**, not "verified and inaccurate." In API design, never return `is_accurate: true` simply because `mismatch_count = 0`.

## 6. Separating "Inconclusive" from Verified Discrepancies

### 6.1. A Quality Rule Has Three Fundamental Outcomes

For a verification check, a helpful mental model is:

\[
\operatorname{compare}(x,r)=
\begin{cases}
\text{UNKNOWN} & \text{missing valid evidence},\\
\text{MATCH} & \text{valid evidence and }x=r,\\
\text{MISMATCH} & \text{valid evidence and }x\neq r.
\end{cases}
\]

`UNKNOWN` can subdivide into reason codes such as `UNMATCHED`, `STALE_REFERENCE`, and `PENDING_EVIDENCE`. Never use logical negation `NOT MATCH` to collapse `UNKNOWN` and `MISMATCH` into one proven accuracy defect.

In SQL, `o.amount_vnd <> e.reference_amount` returns `UNKNOWN` when either side is `NULL`; `WHERE` filters that result out. Counting only `COUNT(*) FILTER (WHERE amount_vnd <> reference_amount)` causes non-comparable rows **to vanish from errors**, creating an illusion of "zero discrepancies." Always **label states explicitly before aggregating**.

### 6.2. When Evidence Appears After the Audit Cutoff

Suppose `O103` had no ledger at 12:00 yet received a final document at 12:30. The right workflow:

1. Preserve the old verdict `UNMATCHED` **as of `as_of = 12:00`**.
2. Log the late-evidence event referencing `evidence_id` and the new snapshot.
3. Recompute reconciliation at the new cutoff using matching document-selection rules and candidate data versions.
4. Emit a **new verification outcome** with an audit trail rather than stealthily mutating historical rows.
5. If figures were already published, assess whether backfill or a superseding release is required.

A 12:00 report must not silently shift just because the ledger arrived at 12:30. For reproducible pipelines, store `evaluation_run_id`, `as_of`, `input_snapshot`, `reference_snapshot`, and `policy_version`.

### 6.3. When the Reference Source Itself Is Untrustworthy

If ledger entries are disputed, duplicated per key, or revoked:

- Never pick a row randomly with `MIN`/`MAX` and declare a verdict.
- Never use a self-recorded value in the tested system as "verification proof" for itself, unless the contract defines an independent attestation mechanism.
- Flag `UNTRUSTED_EVIDENCE` or `AMBIGUOUS_REFERENCE`, tagging the reconciliation system owner.
- If a secondary source is needed, explicitly specify which system holds tie-breaking authority when two sources differ.
- Never round or force currency conversions to achieve a match without business rules and FX rate evidence.

**Accuracy is relative to an accepted standard**, not "two identical tables equal truth" in every situation. Two tables can copy the exact same bug.

## 7. Quality Gate: Publication Decisions When Accuracy Is Unverified

Distinguish **per-check status** from **batch publication decision**:

| Scenario | Accuracy Status | Gate Under Financial Example |
| --- | --- | --- |
| All `PAID` orders have final, valid, matching evidence | `MATCH` | PASS, if other quality dimensions also pass. |
| One order has final evidence with amount mismatch | `MISMATCH` | **BLOCK**; requires investigation and fix. |
| Ledger sync window still open and some orders lack documents | `UNMATCHED / PENDING_EVIDENCE` | **HOLD** until reconciliation deadline; never auto-PASS. |
| Past SLA yet mandatory documents still missing | `UNMATCHED` – accuracy inconclusive | **BLOCK** due to missing evidence/coverage; never relabel as `MISMATCH`. |
| Document from wrong snapshot, untrusted, or conflicting sources | `STALE / UNTRUSTED / AMBIGUOUS` | HOLD or BLOCK per deadline and policy. |
| No orders in `PAID` scope | `NOT_APPLICABLE` for `NEW` orders | Return N/A for metric; check separately whether zero orders were expected, never auto-100%. |

Never use a pretty "overall quality score" to bypass **insufficient accuracy verification coverage**. For financial data, policy may mandate **100% verification coverage** and **0 mismatches** before publication. For exploratory analytics, partial publication may be allowed if accompanied by **missing-evidence flags, scope, coverage, source, and resolution deadline**.

### 7.1. Precedence Logic

When both proven errors and missing evidence exist simultaneously, store **all findings**. An illustrative policy:

- Verified `MISMATCH` present → **BLOCK** immediately; never let unverified rows hide known defects.
- Zero mismatches yet `UNVERIFIED` rows remain before deadline → **HOLD**.
- Zero mismatches yet `UNVERIFIED` rows remain past deadline → **BLOCK** due to missing coverage/evidence.
- All rows evidenced and matching → accuracy gate **PASS** (other gates may still BLOCK).
- Empty eligible set → accuracy metric **NOT_APPLICABLE**; overall gate must verify whether an empty data window was expected.

A `HOLD` state must not hang forever: the system needs a deadline, owner, and escalation rule to turn unresolved gaps into incidents.

## 8. Java 17+: A Gate Evaluator That Preserves UNKNOWN States

The Java 17+ example below uses only the standard library and consumes classified statuses from SQL. The evaluator separates **value truth** (`MATCH/MISMATCH`), **verification coverage**, and **evidence deadlines**.

~~~java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;

public class AccuracyVerificationGate {
    enum AccuracyStatus {
        MATCH,
        MISMATCH,
        UNMATCHED,
        PENDING_EVIDENCE,
        STALE_REFERENCE,
        AMBIGUOUS_REFERENCE,
        UNTRUSTED_EVIDENCE,
        INVALID_REFERENCE,
        INVALID_CANDIDATE,
        NOT_APPLICABLE
    }

    enum Gate { PASS, HOLD, BLOCK }

    record Evaluation(
        Gate gate,
        long eligibleRows,
        long comparableRows,
        long confirmedMatches,
        long unverifiedRows,
        List<String> findings
    ) {}

    static Evaluation evaluate(
            List<AccuracyStatus> statuses,
            boolean requiredChecksComplete,
            boolean evidenceDeadlinePassed) {

        if (statuses == null) {
            return new Evaluation(
                Gate.HOLD, 0, 0, 0, 0,
                List.of("NO_EVALUATION_RESULTS"));
        }

        Map<AccuracyStatus, Long> counts =
            new EnumMap<>(AccuracyStatus.class);

        for (AccuracyStatus status : statuses) {
            if (status == null) {
                return new Evaluation(
                    Gate.HOLD, 0, 0, 0, 0,
                    List.of("INVALID_STATUS"));
            }
            counts.merge(status, 1L, Long::sum);
        }

        long notApplicable = counts.getOrDefault(
            AccuracyStatus.NOT_APPLICABLE, 0L);
        long eligible = statuses.size() - notApplicable;
        long matches = counts.getOrDefault(
            AccuracyStatus.MATCH, 0L);
        long mismatches = counts.getOrDefault(
            AccuracyStatus.MISMATCH, 0L);
        long comparable = matches + mismatches;
        long unverified = eligible - comparable;

        List<String> findings = new ArrayList<>();

        if (mismatches > 0) {
            findings.add("CONFIRMED_MISMATCH");
        }
        if (unverified > 0) {
            findings.add("ACCURACY_NOT_VERIFIED");
        }
        if (!requiredChecksComplete) {
            findings.add("REQUIRED_CHECKS_INCOMPLETE");
        }
        if (eligible == 0) {
            findings.add("NO_ELIGIBLE_ORDERS");
        }

        Gate gate;
        if (mismatches > 0) {
            gate = Gate.BLOCK; // verified errors are not masked by UNKNOWN
        } else if (!requiredChecksComplete || eligible == 0) {
            gate = Gate.HOLD;
        } else if (unverified > 0) {
            gate = evidenceDeadlinePassed ? Gate.BLOCK : Gate.HOLD;
        } else {
            gate = Gate.PASS;
        }

        return new Evaluation(gate, eligible, comparable,
            matches, unverified, List.copyOf(findings));
    }

    public static void main(String[] args) {
        List<AccuracyStatus> batch = List.of(
            AccuracyStatus.MATCH,             // O101
            AccuracyStatus.MISMATCH,          // O102
            AccuracyStatus.UNMATCHED,         // O103
            AccuracyStatus.STALE_REFERENCE,   // O104
            AccuracyStatus.AMBIGUOUS_REFERENCE, // O105
            AccuracyStatus.MATCH,             // O106
            AccuracyStatus.UNTRUSTED_EVIDENCE, // O107
            AccuracyStatus.NOT_APPLICABLE,     // O108
            AccuracyStatus.PENDING_EVIDENCE,   // O109
            AccuracyStatus.INVALID_CANDIDATE   // O110
        );

        System.out.println(evaluate(batch, true, false));
        // BLOCK: confirmed MISMATCH exists, plus 6 unverified rows

        List<AccuracyStatus> pending = List.of(
            AccuracyStatus.MATCH,
            AccuracyStatus.PENDING_EVIDENCE
        );
        System.out.println(evaluate(pending, true, false).gate());
        // HOLD before deadline

        System.out.println(evaluate(pending, true, true).gate());
        // BLOCK after deadline, without turning PENDING into MISMATCH
    }
}
~~~

**Demo limitations:** Java receives a **pre-classified status list** without querying the ledger itself. To avoid false PASSes, production must prove the status count matches the **`PAID` order count in the manifest/snapshot**, all required checks finished, `policy_version` and `as_of` align, and no rows dropped when passing to Java. Never set `requiredChecksComplete = true` blindly when checks are incomplete.

Java returns HOLD when no eligible orders exist in the example; a system whose manifest confirms zero orders occurred in that period may emit `NOT_APPLICABLE` instead of HOLD on the accuracy gate, while the overall data gate still evaluates source completeness.

## 9. Designing Schemas and APIs to Preserve Uncertainty

### 9.1. Never Store Only a Single Boolean Column

Instead of:

~~~sql
-- Do not use this single flag for the entire status:
-- is_accurate BOOLEAN
~~~

Persist a verification record with fields:

| Attribute | Example Value | Meaning |
| --- | --- | --- |
| `entity_type`, `entity_id` | `ORDER`, `O103` | Subject and key under verification. |
| `accuracy_status` | `UNMATCHED` | Detailed status, avoiding collapsing UNKNOWN into pass/fail. |
| `evidence_state` | `UNVERIFIED` | Whether sufficient valid evidence exists to conclude. |
| `comparison_result` | `UNDETERMINED` | Value conclusion at evaluation time. |
| `reason_code` | `REFERENCE_NOT_FOUND` | Explains the cause. |
| `rule_id` / `rule_version` | `orders.amount_accuracy@v1` | Reproducible check definition. |
| `reference_system` | `PAYMENT_LEDGER` | Authoritative comparison source. |
| `reference_snapshot_id` | `snap-20261210-v1` | Source snapshot context. |
| `as_of` | `2026-12-10T12:00:00Z` | Evaluation timestamp and SLA. |
| `checked_at`, `recheck_due_at` | Processing timestamps | Automated re-verification scheduling. |
| `evaluation_run_id`, `evidence_id` | Run / document ID | Traceability and audit. |

For financial or personal data, emit only **`dataset`, `rule`, `partition`, `status`, `source_system`** tags into metrics; never place account numbers, customer IDs, payloads, or sensitive values in time-series labels. Detailed evidence belongs in access-controlled storage.

### 9.2. Dashboard Presentation

A dashboard can present:

| Outcome | Count in Example | Interpretation |
| --- | ---: | --- |
| **Verified and matched** | 2 | Accepted final evidence exists. |
| **Verified and mismatched** | 1 | Discrepancy requiring remediation. |
| **Unverified** | 6 | Must not be called accurate or inaccurate. |
| **Not applicable** | 1 | `NEW` order outside reconciliation scope. |

Include a coverage rate chart and drill-downs by **unverified reason**, **evidence age**, **time from ingestion to verification**, **source**, **partition**, and **business segment**. An `UNKNOWN` lingering past SLA deserves higher priority than a newly arrived `UNKNOWN` within normal sync windows.

**Rate warning:** when combining multiple partitions/sources, sum **verified counts** and **eligible counts** first before dividing. Never average `verified_accuracy_pct` across groups with unequal sample sizes, and never include `NOT_APPLICABLE` in accuracy denominators.

### 9.3. Testing APIs and Downstream Consumers

Test at least these scenarios:

- When the API returns `UNMATCHED`, does downstream wrongly treat it as `MATCH` because `mismatch=false`?
- Can consumers distinguish `NOT_APPLICABLE` from `NOT_VERIFIED`?
- When the reference table is unfinalized, does anything replace `NULL` with 0 and corrupt reconciliation?
- When reference has multiple rows, does the query multiply records and artificially inflate coverage?
- When a new reference arrives, does the system emit a **new versioned evaluation result** instead of silently mutating historical status?
- When policy changes, does the dashboard clearly show before/after **`rule_version`** and annotate shifts?

## 10. Remediating Unverified Outcomes

Never dump all inconclusive rows into one generic queue. Route by root cause to intervene in the right place:

| Cause | Investigation Direction | Action Past SLA |
| --- | --- | --- |
| `UNMATCHED` | Wrong JOIN key, dropped ledger event, unsynced, partition/payment-key mismatch | Reconcile source manifest; replay or add authoritative link; BLOCK if mandatory. |
| `PENDING_EVIDENCE` | Unfinalized document, webhook processing, watermark not yet passed | Wait until SLA, alert on backlog; HOLD → BLOCK if overdue. |
| `STALE_REFERENCE` | Wrong snapshot, stale cache, reference table not updated | Load approved snapshot; re-verify. |
| `AMBIGUOUS_REFERENCE` | Multiple documents from retries, partial payments, or conflicts | Identify grain/transaction ID; reconcile/select final edition per policy. |
| `UNTRUSTED_EVIDENCE` | Unapproved source, failed signature/attestation, revoked document | Contact owner, switch to authoritative source, and retain audit. |
| `INVALID_REFERENCE` | Missing value or incompatible currency/unit | Fix upstream and contract; never backfill manually. |
| `INVALID_CANDIDATE` | Missing or out-of-domain candidate data | Quarantine/fix at source then re-check; never auto-treat as MISMATCH. |

Control workflow:

1. **Preserve original evidence:** ID, access-controlled payload, cutoff, rule, status, and attestation source.
2. **Isolate scope:** pinpoint the group/date/source lowering coverage; compare manifests and reference completeness.
3. **Classify root cause:** not yet due, technical defect, grain mismatch, missing link, or true bad data.
4. **Fix at source or restore pipeline:** sync or idempotently replay by appropriate key; never edit amounts solely to force a match.
5. **Re-verify:** re-run the same or approved policy version, store the new state, and compare before/after counts.
6. **Controlled publication:** if gate passes, publish snapshot; otherwise keep HOLD/BLOCK or an approved scoped, time-bound exception.
7. **Monitor recurrence:** track unverified share by age, recheck counts, root causes, and time to resolve.

**Never automatically promote status to MATCH simply because a ledger row appeared.** Still verify that the row matches keys, snapshot, unit, trust level, and finalization status.

## 11. Practice Exercises

Using tables `candidate_orders`, `ledger_evidence`, and view `accuracy_evaluation` from Section 5:

1. **Classification:** explain why O103 is `UNMATCHED`, O104 is `STALE_REFERENCE`, O105 is `AMBIGUOUS_REFERENCE`, and O107 is `UNTRUSTED_EVIDENCE` even though the rows carry positive amounts.
2. **Run SQL:** confirm `MATCH = 2`, `MISMATCH = 1`, `NOT_APPLICABLE = 1`, and `UNVERIFIED = 6`. Compute coverage, accuracy on the verified set, and unverified rate.
3. **Missing evidence:** delete O106's document from the reference table in a test session. How does O106's status change? Can O106 be called MISMATCH?
4. **Stale reference:** update O104 to the registered snapshot and re-run profiling. Which other conditions must still pass before assigning MATCH?
5. **Disputed evidence:** retain two differing-amount documents for O105. Prove why `INNER JOIN` + `WHERE amount = ledger_amount` can make O105 falsely "match" if only one record survives.
6. **Validity and accuracy:** O110 lacks an amount while the ledger has one. Which quality error does this row definitely have, and how should accuracy be represented?
7. **Past sync deadline:** O103 remains `UNMATCHED` after the deadline. Why can the gate BLOCK? Why shouldn't `accuracy_status` be changed to `MISMATCH`?
8. **Java gate:** determine the batch status. After fixing O102 to MATCH while 6 rows remain unverified, compare outcomes before and after the deadline.
9. **Conditional publication:** design metadata for an analytics report allowing publication of verified orders while financial reporting requires 100% coverage; contrast the two quality gates.
10. **Sample-based estimation:** only 50 of 10,000 rows were randomly audited, finding 49 matches. Design reporting separating **estimated accuracy** from **verified coverage**, without claiming 99% of all data is verified.

### Quick-Check Answers

There are **10 records**, comprising **9 `PAID` orders** in verification scope and **1 `NEW` order** not applicable. Among the 9 PAID orders: **2 matched**, **1 mismatched**, **6 unverifiable**. Hence `verification_coverage_pct = 3/9 = 33.33%`, `verified_accuracy_pct = 2/3 = 66.67%`, and `unverified_pct = 6/9 = 66.67%`. The batch still **BLOCKs** under financial policy because O102 has a proven discrepancy, even though other proofs are missing. Once all mismatches are fixed while missing evidence remains, the gate **HOLDs before deadline** and **BLOCKs after deadline**, without inferring unknown rows to be wrong values.

## Key Takeaways

**Unverifiable accuracy is an outcome to represent transparently, not a blank to fill with "accurate" or "inaccurate."** Keep **MATCH**, **MISMATCH**, **NOT_APPLICABLE**, and **UNVERIFIED** reasons separate; always report **coverage alongside accuracy on the verified set**, with source, snapshot, unit, document status, timestamps, and rule version. A trustworthy DATA_QUALITY system not only catches proven discrepancies, but also **knows when it lacks enough evidence to conclude**, gates publication, and re-verifies when new evidence arrives.
