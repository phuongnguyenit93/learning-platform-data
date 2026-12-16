# Publishing Scores Alongside Coverage and Failure Evidence

## 1. High Quality Score Yet Most Data Was Never Checked

A **DATA_QUALITY** system dashboard displays:

> **Data quality score: 97% — Status: GOOD.**

Operators assume nearly every record is trustworthy. Yet upon inspection, only **400 out of 1,000** expected records were evaluated; 600 records never arrived or have no results. Among the 400 checked records, 388 PASSed and 12 FAILed:

\[
\mathrm{PassRateAmongEvaluated}=\frac{388}{400}=97\%.
\]

\[
\mathrm{EvaluationCoverage}=\frac{400}{1000}=40\%.
\]

The 97% calculation is **arithmetically correct**, yet the message "the full dataset has good quality" is **unsupported**. The status of the remaining 600 records is unknown. If all 600 FAIL, confirmed PASS over the expected population is `388/1000=38.8%`; if all 600 PASS, the final rate could reach `988/1000=98.8%`. This interval is not a statistical confidence interval, but **two logical bounds** when final outcomes are binary PASS/FAIL.

The lesson in the **Quality Scoring** chapter is: **scores must be published alongside coverage, denominators, detected failures, unevaluated portions, and auditable evidence**. A single score cannot replace the six quality dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Profiling measurements, SQL/Java rules, defective-record handling, and pipeline monitoring must preserve end-to-end traceability.

**Core goal:** Ensure learners know **what a score means, which data contributed to it, which data did not, which rules failed, and where the evidence lives**—rather than optimizing for a flattering number.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **rule scores**, **weighted quality scores**, **evaluation coverage**, **confirmed pass on expected**, and **unevaluated data rates**.
2. Lock grain and expected populations; handle `PASS`, `FAIL`, `NOT_EVALUATED`, `NOT_APPLICABLE`, and **missing results** unambiguously.
3. Design weights, scoring versions, **critical rules**, calculation methods, and conditions under which official scores must not be published.
4. Compute scores and logical bounds from a self-contained dataset, cross-verifying with **PostgreSQL** and **Java 17**.
5. Link `FAIL` results to **reason codes, evidence references, sources, snapshots, timestamps, owners, and remediation statuses** without exposing sensitive data.
6. Build dashboards and quality gates combining scores, coverage, critical defects, data freshness, lineage, and review backlogs.

## 2. Lock the Scoring Contract Before Computing

A scoring model must answer at least the questions below.

| Component | Question to Lock |
|---|---|
| **Scored object** | Dataset, partition, source, tenant, customer, record, or data product? |
| **Result grain** | One `(run,logical_record,rule)` or a batch-level metric? |
| **Expected population** | How many logical records/rule evaluations must exist per manifest? |
| **Applicability** | Which rules apply to which records? Are there valid `NOT_APPLICABLE` cases? |
| **Rule set** | Rule ID, dimension, version, severity, dependencies, and owner? |
| **Weights** | Who approved them, do they sum to 1, and what is their effective window? |
| **Success** | What evidence backs `PASS`? Is it reconciled against an authoritative source? |
| **Failure** | Do `FAIL`s carry reasons and evidence sufficient for investigation? |
| **Indeterminate** | How are connection failures, unfinalized snapshots, missing results, or missing records recorded? |
| **Coverage** | Where are denominators against expected populations and rule applicability? |
| **Timing** | Are `as_of`, `knowledge_cutoff`, SLA, and allowed lateness fixed? |
| **Publication purpose** | Descriptive indicator, provisional score, publication gate, or quality certification? |

Throughout our running example, **one logical order** in snapshot `run-2026-12-10-A` is the unit of data. Each order is expected to undergo **three rules**. A rule evaluation is identified by:

```text
(run_id, source_system, tenant_id, logical_order_id,
 rule_id, rule_version)
```

**Never** treat one message receipt row as one order when sources retry. **Never** use `COUNT(*)` over an orders–items JOIN without controlling fanout. If the same order has two final results for the same rule/version, scoring preflight must FAIL rather than taking `MAX(score)`.

### 2.1. Four Populations to Distinguish

| Population | Meaning | Example on Order-Level Rules |
|---|---|---|
| **Expected source records** | Orders confirmed by manifest/authoritative source to arrive. | `O01–O10`, total 10. |
| **Applicable evaluations** | `(order,rule)` pairs that rules must check. | `10 × 3 = 30` in example. |
| **Observed final results** | Finalized outcomes actually recorded, excluding attempts/retries. | 27 pairs recorded, 3 absent due to O10. |
| **Evaluated** | Applicable evaluations resolved to `PASS` or `FAIL`. | 9+8+7 = **24**. |

Applicable counts can differ from expected records times rule counts when rules apply only to specific transaction types. In that case, the **applicability manifest** source must be finalized and versioned; never filter out `FAIL` or `NOT_EVALUATED` to shrink denominators.

### 2.2. Statuses Must Not Be Conflated

| Status | Quality Verdict Reached? | In Applicable Denominator? | In Evaluated Count? |
|---|---|---|---|
| `PASS` | Yes, complies with published rule. | Yes | Yes |
| `FAIL` | Yes, violates published rule. | Yes | Yes |
| `NOT_EVALUATED` | No—missing dependency, pre-cutoff, pending review… | Yes | **No** |
| **Missing final result** | Unknown; source, worker, or pipeline may be missing. | Yes, if manifest expects it | **No** |
| `NOT_APPLICABLE` | Rule outside record scope per contract. | **No**, after verifying applicability | No |

`NOT_EVALUATED` **is not** a `FAIL` of the data rule itself. An unarrived order may simultaneously cause a **source presence rule to FAIL** past SLA, yet provides no evidence to claim `amount validity FAIL`. Keep those two rules distinct rather than mixing labels.

`NOT_APPLICABLE` applies only when the **business contract explicitly excludes it**—for instance, `SALE_AMOUNT_NONNEGATIVE` does not apply to `REFUND` transactions governed by a different rule. Parse errors, missing keys, missing snapshots, or query failures **must never** be tagged `NOT_APPLICABLE` to raise scores.

### 2.3. Score, Coverage, and Evidence Are Three Independent Axes

- **Score:** Pass/fail outcome **over the evaluated portion** under the defined formula.
- **Coverage:** Share of **required evaluations** that actually reached a verdict.
- **Evidence:** Proof backing conclusions—especially FAILs, overrides, and reviews—enabling correctness checks and remediation.

A system can have **high score, low coverage**; **low score, high coverage**; or **high score and high coverage yet lacking evidence**. Never attach a `CERTIFIED` badge solely for clearing a score threshold.

## 3. Practice Dataset: 10 Orders, 3 Rules, and 30 Expected Evaluations

The system has `O01–O10` in the **expected manifest**. Synthetic rules:

| Rule ID | Dimension | Question | Weight | Critical? |
|---|---|---|---:|---|
| `R_CUSTOMER_KEY` | Completeness | Does the order carry a mandatory customer key? | **40%** | No |
| `R_AMOUNT_VALID` | Validity | Is amount numeric and in `[0,5000]` for SALE? | **35%** | **Yes** |
| `R_LEDGER_MATCH` | Consistency | Does order amount match ledger at matching snapshot/currency within approved tolerance? | **25%** | **Yes** |
| **Total** | | | **100%** | |

**Scope limit:** This scoring model is **constructed for learning**, not an industry standard. The 40/35/25 weights and severities require approval from data owners, consumers, and risk teams in real deployments. Nor do they cover every dimension: uniqueness, timeliness, and accuracy may require dedicated rules **and** independent quality gates outside this weighted score.

### 3.1. Final Results Matrix

| Expected Order | `R_CUSTOMER_KEY` | `R_AMOUNT_VALID` | `R_LEDGER_MATCH` | Evidence / Event |
|---|---|---|---|---|
| `O01` | PASS | PASS | PASS | Supporting reconciliation passed. |
| `O02` | PASS | PASS | PASS | Supporting reconciliation passed. |
| `O03` | PASS | PASS | PASS | Supporting reconciliation passed. |
| `O04` | PASS | PASS | PASS | Supporting reconciliation passed. |
| `O05` | PASS | PASS | PASS | Supporting reconciliation passed. |
| `O06` | PASS | PASS | PASS | Supporting reconciliation passed. |
| `O07` | PASS | PASS | **FAIL** | Order amount ≠ ledger amount beyond tolerance. |
| `O08` | PASS | **FAIL** | NOT_EVALUATED | Negative SALE amount; ledger reconciliation unready. |
| `O09` | **FAIL** | NOT_EVALUATED | NOT_EVALUATED | Missing customer key; amount parse blocked; ledger below watermark. |
| `O10` | **No final result** | **No final result** | **No final result** | Order is in manifest yet had not arrived at cutoff. |

This example intentionally has **3 explicit FAILs**, **3 recorded NOT_EVALUATEDs**, and **3 completely missing final results**. Saying "6 evaluations were not evaluated" includes **both the 3 reasoned NOT_EVALUATEDs and the 3 completely absent results**; never treat absent records as `PASS`.

### 3.2. Summary Table by Rule

| Rule | Expected | PASS | FAIL | NOT_EVALUATED / Missing | Evaluated |
|---|---:|---:|---:|---:|---:|
| `R_CUSTOMER_KEY` | 10 | 8 | 1 | 1 | 9 |
| `R_AMOUNT_VALID` | 10 | 7 | 1 | 2 | 8 |
| `R_LEDGER_MATCH` | 10 | 6 | 1 | 3 | 7 |
| **Total checks** | **30** | **21** | **3** | **6** | **24** |

These are **rule evaluation counts**, not logical order counts. One order contributes to multiple rules; thus `21 PASS` **does not mean 21 passing orders** when only 10 orders were expected. To compute the rate of orders passing **all** rules, use a **record-level conjunction** metric with sufficient per-rule coverage—never `SUM(PASS)`.

### 3.3. Facts Ready to Publish Immediately

1. **10 expected orders** and **9 orders with at least one final result**; `O10` is absent.
2. **24/30** rule evaluations resolved to PASS/FAIL.
3. **3 independent FAILs** on O07, O08, and O09, each with specific rule and reason code.
4. **6 unresolved rule evaluations**, including 3 missing final results for O10.
5. Amount/ledger defects have critical severity; a high composite score cannot excuse or skip those FAILs.

## 4. Computing Scores Alongside Coverage and Logical Bounds

Notation for rule `r`:

- `N_r`: expected applicable evaluations;
- `P_r`: confirmed PASS count;
- `F_r`: confirmed FAIL count;
- `E_r=P_r+F_r`: evaluated count;
- `U_r=N_r-E_r`: not evaluated or missing final result;
- `w_r`: approved weight, `w_r>0` and `Σw_r=1`.

### 4.1. Rule Pass Rate on Evaluated Cases

\[
s_r=\frac{P_r}{E_r}\quad(E_r>0).
\]

| Rule | `s_r` | Result |
|---|---|---:|
| CUSTOMER_KEY | `8/9` | **88.89%** |
| AMOUNT_VALID | `7/8` | **87.50%** |
| LEDGER_MATCH | `6/7` | **85.71%** |

If a rule has `E_r=0`, `s_r` is **undefined**. Never force 0% or 100% to keep the math running, and never drop the rule from the weighted average while **silently renormalizing** weights over remaining rules. Emit `SCORE_NOT_EVALUATED` or apply an approved fallback policy disclosing the excluded rule and revised formula.

### 4.2. Weighted Quality Score Over Evaluated Portion

\[
S_{\mathrm{evaluated}}=
\sum_r w_r s_r.
\]

\[
S_{\mathrm{evaluated}}=
0.40\frac89
+0.35\frac78
+0.25\frac67
\approx\boxed{87.61\%}.
\]

This is the **rule-weighted average pass rate over evaluated checks**, not "87.61% of all data is correct." Each rule has a different denominator `E_r`. If unevaluated rows are non-random, this figure can deviate from quality once fully checked.

### 4.3. Per-Rule Coverage and Weighted Coverage

\[
c_r=\frac{E_r}{N_r}.
\]

| Rule | Coverage | Result |
|---|---|---:|
| CUSTOMER_KEY | `9/10` | **90%** |
| AMOUNT_VALID | `8/10` | **80%** |
| LEDGER_MATCH | `7/10` | **70%** |

\[
C_{\mathrm{weighted}}=\sum_rw_rc_r
=0.40(0.9)+0.35(0.8)+0.25(0.7)
=\boxed{81.50\%}.
\]

Coverage **is not** `PASS/N`, because FAILs were evaluated. `C=81.50%` here is *weighted rule-evaluation coverage*, not "81.5% of orders are complete." Also publish **24/30 = 80% unweighted evaluation coverage**; the two differ because of model weights.

### 4.4. Confirmed Pass and Logical Bounds if Remainder Resolves to PASS/FAIL

To prevent low-coverage scores from being over-interpreted, also report:

\[
L=\sum_r w_r\frac{P_r}{N_r}
=0.40\frac8{10}
+0.35\frac7{10}
+0.25\frac6{10}
=\boxed{71.50\%}.
\]

`L` is the **weighted confirmed-pass fraction over expected**, not a claim that unevaluated checks failed.

If **all currently unevaluated applicable checks eventually resolve to PASS or FAIL**, and **population, rules, weights, and confirmed outcomes stay unchanged**, the final expected score is bounded by:

\[
L\le S_{\mathrm{final}}\le
H=\sum_rw_r\frac{P_r+U_r}{N_r}.
\]

\[
H=0.40\frac9{10}
+0.35\frac9{10}
+0.25\frac9{10}
=\boxed{90.00\%}.
\]

Thus, under those assumptions:

\[
\boxed{S_{\mathrm{final}}\in[71.50\%,\,90.00\%]}.
\]

These are **algebraic logical bounds**, **not a 95% confidence interval** or probabilistic forecast. If later-discovered records alter the expected population, rule applicability, or prior verdicts, recompute the bounds in a **new run/version**.

### 4.5. Metrics That Must Never Be Conflated

| Metric | Calculation | Value in Example | Accurate Statement |
|---|---|---|---|
| Evaluated score | `Σ w(P/E)` | **87.61%** | Weighted rule pass rate over evaluated portion. |
| Weighted evaluation coverage | `Σ w(E/N)` | **81.50%** | Weighted extent of evaluation completion. |
| Unweighted evaluation coverage | `ΣE/ΣN` | **80.00%** | 24/30 evaluations reached a verdict. |
| Weighted confirmed-pass fraction | `Σ w(P/N)` | **71.50%** | Minimum confirmed PASS share over expected. |
| Upper logical bound | `Σw((P+U)/N)` | **90.00%** | Maximum if all unassessed checks later PASS. |
| Critical FAIL count | `Σ F_r` on critical rules | **2** | Two critical violations detected across two rules. |
| Order presence in result set | Orders with ≥1 final result / expected orders | **9/10 = 90%** | Does not imply each order was checked on all 3 rules. |

**Never compare a dataset with 92% score / 50% coverage against one with 90% score / 99% coverage and claim the first is "better" without knowing policies, rule sets, severities, expected populations, and missing-result impact.**

## 5. When Is a Score Considered Official?

Scores must track **evaluation status** and **publication status** separately:

| Status | Meaning |
|---|---|
| `CALCULABLE_PROVISIONAL` | Score computable on evaluated subset, yet ineligible for publication as full-set quality. |
| `SCORE_NOT_EVALUATED` | Required rule has zero evaluated samples, or model/expected scope is invalid. |
| `EVALUATED_COMPLETE` | All applicable evaluations resolved to PASS/FAIL per contract. |
| `HOLD_FOR_REVIEW` | Coverage gaps, critical defects, or insufficient evidence. |
| `BLOCK_PUBLISH` | High-risk quality gate forbids releasing data for consumption. |
| `PUBLISHED_WITH_LIMITATIONS` | Business permits provisional release with explicit coverage labels and constraints. |
| `CERTIFIED` | Only when **all** approved certification criteria pass—never threshold score alone. |

**Illustrative gate policy** (not mandatory for every organization):

- `score_observed >= 90%`.
- `weighted_coverage >= 95%`.
- `coverage >= 95%` for **each** critical rule.
- Zero unresolved critical `FAIL`s per policy.
- No overdue missing batches, unfinalized snapshots, or mismatched rule versions.
- Every critical `FAIL` and waiver backed by evidence, reason, owner, and audit log.

On our dataset:

- Score **87.61%**, below 90%.
- Weighted coverage **81.50%**, below 95%.
- Coverage of the two critical rules is **80%** and **70%**.
- **2 critical FAILs** with evidence requiring remediation.

Hence **ineligible for CERTIFIED**; **`BLOCK_PUBLISH` or `HOLD_FOR_REVIEW` depending on consumer impact** is appropriate. You may publish metrics **internally** as provisional alongside denominators, coverage, and reasons—never present 87.61% as proof that all orders passed.

### 5.1. Overriding Composite Scores When Critical Rules Fail

Another example: 99% of records pass formatting rules, yet one transfer carries the wrong beneficiary account. The weighted score may be high, yet **critical accuracy/referential integrity rules** must block the affected record or partition rather than letting a small weight hide the risk.

Scoring is a **signal aggregation mechanism**, not a replacement for mandatory controls, safety/accuracy rules, or release sign-off.

## 6. Publishing Failure Evidence: From Total FAILs to Actionable Records

A bare count `failed_count = 3` is only a statistical hint. To fix defects and prove trustworthiness, each `FAIL` needs **`reason_code`, `rule_version`, evaluation scope, and `evidence_ref`**. When data was not evaluated, also explain **why and who owns resolution**.

### 6.1. Reason Codes for the Sample Dataset

| Order | Rule | Outcome | Reason Code | Illustrative Evidence Ref | Action |
|---|---|---|---|---|---|
| O07 | `R_LEDGER_MATCH` | FAIL | `AMOUNT_LEDGER_MISMATCH` | `ev-ledger-o07` | Reconcile amount, currency, snapshot, and tolerance. |
| O08 | `R_AMOUNT_VALID` | FAIL | `NEGATIVE_SALE_AMOUNT` | `ev-amount-o08` | Verify SALE vs REFUND; fix upstream if wrong. |
| O09 | `R_CUSTOMER_KEY` | FAIL | `MISSING_CUSTOMER_KEY` | `ev-key-o09` | Trace producer/mapping; never synthesize fake IDs. |
| O08 | `R_LEDGER_MATCH` | NOT_EVALUATED | `LEDGER_WATERMARK_PENDING` | `audit-ledger-o08` | Wait for watermark/cutoff per SLA; monitor source. |
| O09 | `R_AMOUNT_VALID` | NOT_EVALUATED | `AMOUNT_PARSE_BLOCKED` | `audit-parse-o09` | Investigate encoding/schema; log input validity FAIL if separate rule applies. |
| O09 | `R_LEDGER_MATCH` | NOT_EVALUATED | `LEDGER_WATERMARK_PENDING` | `audit-ledger-o09` | Wait for ledger snapshot; do not conclude match/mismatch. |
| O10 | *All three rules* | **No result** | `MISSING_FINAL_RESULT` (inferred from manifest) | `manifest-o10` | Trace missing receipt, partition, or job; never auto-PASS. |

`ev-...` strings are **illustrative IDs**, not real file paths. Production evidence must live in an access-controlled store with checksums/references and retention policies.

**Distinction principle:** `FAIL` requires proof that **the rule condition was violated**. `NOT_EVALUATED` requires proof that **evaluation was blocked/deferred**, not proof that data is good or bad. A missing receipt may trigger `DQ-SOURCE-PRESENCE = FAIL` after SLA, while amount/ledger rules remain `NOT_EVALUATED`.

### 6.2. Result and Evidence Schema

```text
dq_rule_results_final(
  run_id,
  source_system,
  tenant_id,
  logical_order_id,
  rule_id,
  rule_version,
  outcome,               -- PASS / FAIL / NOT_EVALUATED
  reason_code,
  evidence_ref,
  evaluator_version,
  checked_at,
  input_snapshot_id,
  reference_snapshot_id,
  source_event_version,
  owner
)

dq_evidence_registry(
  evidence_ref,
  evidence_type,
  rule_id,
  record_scope_ref,
  secure_uri,
  checksum,
  captured_at,
  retention_class,
  access_policy_id
)
```

Fields must carry exact semantics:

- `logical_order_id` is a grain-matched **trace key**, not proof of customer identity.
- `outcome=FAIL` must carry `reason_code`; `evidence_ref` must point to real proof or a signed policy exception. Leaving it null without justification is an **audit failure**.
- `rule_version` specifies the exact check logic; `score_model_version` specifies weights and aggregation; **these two versions are distinct**.
- `checked_at` is when the evaluator ran; `source_event_time`, `ingested_at`, and `knowledge_cutoff` may differ.
- `input_snapshot_id` and `reference_snapshot_id` matter for consistency/referential checks: never compare a 10:00 order against a 09:00 ledger and declare a mismatch before the watermark catches up.
- `evidence_ref` does not replace checking authoritative sources; it enables timely lookup and verification.

### 6.3. Evidence Should Enable Reproduction Without Leaking Sensitive Data

For `AMOUNT_LEDGER_MISMATCH`, evidence might store:

```json
{
  "evidence_ref": "ev-ledger-o07",
  "rule_id": "R_LEDGER_MATCH",
  "rule_version": "2026-12-v1",
  "logical_order_id": "O07",
  "input_snapshot_id": "order-snapshot-A",
  "reference_snapshot_id": "ledger-snapshot-A",
  "observed_order_amount": "200.00",
  "observed_ledger_amount": "205.00",
  "currency": "VND",
  "absolute_difference": "5.00",
  "allowed_tolerance": "0.00",
  "reason_code": "AMOUNT_LEDGER_MISMATCH",
  "checked_at": "2026-12-10T03:00:00Z",
  "source_trace_ref": "trace-o07"
}
```

This is an **illustrative payload**; in production, avoid embedding raw amounts or sensitive IDs directly into public dashboards. Store raw data and evidence behind ACLs, masking/tokenization, and access audit logs; summary tables keep only reasons, counts, and access-controlled `evidence_ref`s.

Good evidence lets reviewers ask: **which source said what, at what time, under which rule/tolerance, against which snapshot, and why was FAIL concluded?** You do not need to retain PII indefinitely just to substantiate scores.

### 6.4. Top Errors and Root Causes Are Not Synonymous

| Recorded Error | Could It Be the Root Business Cause? | What to Verify |
|---|---|---|
| `MISSING_CUSTOMER_KEY` | Producer might have dropped field or mis-mapped it. | Schema, contract, source event, and ETL lineage. |
| `NEGATIVE_SALE_AMOUNT` | Wrong sign on SALE, or event should be REFUND. | `event_type`, invoice/correction, source docs. |
| `AMOUNT_LEDGER_MISMATCH` | Wrong amount, delayed ledger, or currency/tax mismatch. | Matching snapshots, rounding, tax, refunds, cutoffs. |
| `LEDGER_WATERMARK_PENDING` | Not yet a confirmed data defect. | Reference availability, allowed lateness, SLA. |
| `MISSING_FINAL_RESULT` | Job crashed, batch dropped, or wrong filter. | Expected manifest, worker logs, retries/timeouts. |

A `reason_code` helps **prioritize triage**, not prove root cause. Separate `rule_failure_reason` from `root_cause_classification`; the latter requires owner confirmation after investigation.

### 6.5. Waivers and Exceptions Must Not Erase Defects

If the business temporarily approves a `FAIL` under an active exception:

1. Preserve the original `FAIL` and its evidence.
2. Record `waiver_id, approved_by, reason, affected_scope, valid_from/valid_to`.
3. Report `raw_score` separately and, if permitted by policy, a `decision-adjusted_status`.
4. Never convert `FAIL` to `PASS` because of a waiver, and never alter result history.
5. Track waiver expiry and require fresh evaluation upon expiration.

**Never define score as `100% − open tickets`**: tickets may have been closed via risk acceptance rather than fixing the underlying data.

## 7. PostgreSQL: Self-Contained Scoring Query Including Missing Results

The standalone query below models the exact 10 expected orders and three rules. It generates the **30 expected `(order,rule)` pairs** via `CROSS JOIN` and **`LEFT JOIN`s** the 27 observed final results, keeping `O10` visible as three missing final results.

### 7.1. Single SQL Query Computing Rule-Level and Overall Metrics

```sql
WITH
expected_orders(order_id) AS (
    VALUES
        ('O01'::text), ('O02'), ('O03'), ('O04'), ('O05'),
        ('O06'), ('O07'), ('O08'), ('O09'), ('O10')
),
rule_catalog(rule_id, dimension, weight, is_critical) AS (
    VALUES
        ('R_CUSTOMER_KEY'::text, 'COMPLETENESS'::text,
         0.40::numeric, false),
        ('R_AMOUNT_VALID', 'VALIDITY', 0.35::numeric, true),
        ('R_LEDGER_MATCH', 'CONSISTENCY', 0.25::numeric, true)
),
input_status(
    order_id, customer_result, amount_result, ledger_result
) AS (
    VALUES
        ('O01'::text, 'PASS'::text, 'PASS'::text, 'PASS'::text),
        ('O02', 'PASS', 'PASS', 'PASS'),
        ('O03', 'PASS', 'PASS', 'PASS'),
        ('O04', 'PASS', 'PASS', 'PASS'),
        ('O05', 'PASS', 'PASS', 'PASS'),
        ('O06', 'PASS', 'PASS', 'PASS'),
        ('O07', 'PASS', 'PASS', 'FAIL'),
        ('O08', 'PASS', 'FAIL', 'NOT_EVALUATED'),
        ('O09', 'FAIL', 'NOT_EVALUATED', 'NOT_EVALUATED')
    -- O10 has no final result row.
),
observed_results AS (
    SELECT
        i.order_id, v.rule_id, v.outcome,
        CASE
            WHEN i.order_id = 'O07'
             AND v.rule_id = 'R_LEDGER_MATCH'
                THEN 'AMOUNT_LEDGER_MISMATCH'
            WHEN i.order_id = 'O08'
             AND v.rule_id = 'R_AMOUNT_VALID'
                THEN 'NEGATIVE_SALE_AMOUNT'
            WHEN i.order_id = 'O09'
             AND v.rule_id = 'R_CUSTOMER_KEY'
                THEN 'MISSING_CUSTOMER_KEY'
            WHEN v.outcome = 'NOT_EVALUATED'
             AND v.rule_id = 'R_AMOUNT_VALID'
                THEN 'AMOUNT_PARSE_BLOCKED'
            WHEN v.outcome = 'NOT_EVALUATED'
             AND v.rule_id = 'R_LEDGER_MATCH'
                THEN 'LEDGER_WATERMARK_PENDING'
            ELSE 'OK'
        END AS reason_code,
        CASE
            WHEN i.order_id = 'O07'
             AND v.rule_id = 'R_LEDGER_MATCH'
                THEN 'ev-ledger-o07'
            WHEN i.order_id = 'O08'
             AND v.rule_id = 'R_AMOUNT_VALID'
                THEN 'ev-amount-o08'
            WHEN i.order_id = 'O09'
             AND v.rule_id = 'R_CUSTOMER_KEY'
                THEN 'ev-key-o09'
            ELSE NULL
        END AS evidence_ref
    FROM input_status AS i
    CROSS JOIN LATERAL (
        VALUES
            ('R_CUSTOMER_KEY'::text, i.customer_result),
            ('R_AMOUNT_VALID', i.amount_result),
            ('R_LEDGER_MATCH', i.ledger_result)
    ) AS v(rule_id, outcome)
),
applicable AS (
    SELECT e.order_id, r.rule_id, r.dimension,
           r.weight, r.is_critical
    FROM expected_orders AS e
    CROSS JOIN rule_catalog AS r
),
evaluations AS (
    SELECT
        a.order_id, a.rule_id, a.dimension,
        a.weight, a.is_critical,
        o.outcome, o.reason_code, o.evidence_ref
    FROM applicable AS a
    LEFT JOIN observed_results AS o
      ON o.order_id = a.order_id
     AND o.rule_id = a.rule_id
),
by_rule AS (
    SELECT
        rule_id, dimension, weight, is_critical,
        COUNT(*) AS expected_n,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS pass_n,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS fail_n,
        COUNT(*) FILTER (
            WHERE outcome IN ('PASS', 'FAIL')
        ) AS evaluated_n,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_EVALUATED' OR outcome IS NULL
        ) AS not_evaluated_n,
        COUNT(*) FILTER (
            WHERE outcome IS NULL
        ) AS missing_result_n,
        COUNT(*) FILTER (
            WHERE outcome = 'FAIL'
              AND (reason_code IS NULL OR evidence_ref IS NULL)
        ) AS fail_without_evidence_n
    FROM evaluations
    GROUP BY rule_id, dimension, weight, is_critical
),
overall AS (
    SELECT
        SUM(expected_n) AS expected_evaluations,
        SUM(evaluated_n) AS evaluated_evaluations,
        SUM(pass_n) AS pass_evaluations,
        SUM(fail_n) AS fail_evaluations,
        SUM(not_evaluated_n) AS not_evaluated_evaluations,
        SUM(missing_result_n) AS missing_final_evaluations,
        SUM(weight) AS sum_of_weights,
        CASE
            WHEN BOOL_AND(evaluated_n > 0)
            THEN SUM(
                weight * pass_n::numeric / NULLIF(evaluated_n, 0)
            )
            ELSE NULL::numeric
        END AS evaluated_weighted_score,
        SUM(
            weight * evaluated_n::numeric / NULLIF(expected_n, 0)
        ) AS weighted_coverage,
        SUM(
            weight * pass_n::numeric / NULLIF(expected_n, 0)
        ) AS confirmed_pass_lower,
        SUM(
            weight * (pass_n + not_evaluated_n)::numeric /
                NULLIF(expected_n, 0)
        ) AS optimistic_upper,
        SUM(fail_n) FILTER (
            WHERE is_critical
        ) AS critical_fail_n,
        SUM(fail_without_evidence_n) AS fail_missing_evidence_n
    FROM by_rule
)
SELECT
    r.rule_id, r.dimension, r.weight, r.is_critical,
    r.expected_n, r.pass_n, r.fail_n,
    r.evaluated_n, r.not_evaluated_n,
    r.missing_result_n, r.fail_without_evidence_n,
    ROUND(
        100 * r.pass_n::numeric / NULLIF(r.evaluated_n, 0), 2
    ) AS rule_pass_pct,
    ROUND(
        100 * r.evaluated_n::numeric / NULLIF(r.expected_n, 0), 2
    ) AS rule_coverage_pct,
    ROUND(100 * o.evaluated_weighted_score, 2)
        AS provisional_score_pct,
    ROUND(100 * o.weighted_coverage, 2)
        AS weighted_coverage_pct,
    ROUND(100 * o.confirmed_pass_lower, 2)
        AS confirmed_lower_pct,
    ROUND(100 * o.optimistic_upper, 2)
        AS possible_upper_pct,
    o.expected_evaluations,
    o.evaluated_evaluations,
    o.missing_final_evaluations,
    o.critical_fail_n,
    o.fail_missing_evidence_n,
    CASE
        WHEN o.sum_of_weights <> 1
            THEN 'INVALID_SCORE_MODEL'
        WHEN o.critical_fail_n > 0
            THEN 'BLOCK_CRITICAL_FAILURE'
        WHEN o.fail_missing_evidence_n > 0
            THEN 'HOLD_MISSING_EVIDENCE'
        WHEN o.evaluated_weighted_score IS NULL
            THEN 'SCORE_NOT_EVALUATED'
        WHEN o.weighted_coverage < 0.95
            THEN 'HOLD_LOW_COVERAGE'
        WHEN EXISTS (
            SELECT 1 FROM by_rule AS cr
            WHERE cr.is_critical
              AND cr.evaluated_n::numeric /
                  NULLIF(cr.expected_n, 0) < 0.95
        ) THEN 'HOLD_CRITICAL_COVERAGE'
        WHEN o.evaluated_weighted_score < 0.90
            THEN 'HOLD_LOW_SCORE'
        ELSE 'ELIGIBLE_FOR_FURTHER_APPROVAL'
    END AS gate_decision
FROM by_rule AS r
CROSS JOIN overall AS o
ORDER BY r.rule_id;
```

### 7.2. Reading the Output Correctly

The query returns three rule-level rows. Overall fields **repeat across all three rows** due to `CROSS JOIN overall`; dashboards must never SUM those repeated overall metrics.

| Rule | PASS / FAIL / Unassessed | Rule Pass | Coverage |
|---|---|---:|---:|
| R_CUSTOMER_KEY | 8 / 1 / 1 | **88.89%** | **90%** |
| R_AMOUNT_VALID | 7 / 1 / 2 | **87.50%** | **80%** |
| R_LEDGER_MATCH | 6 / 1 / 3 | **85.71%** | **70%** |

Overall fields:

| Metric | Value |
|---|---:|
| `expected_evaluations` | 30 |
| `evaluated_evaluations` | 24 |
| `missing_final_evaluations` | 3 |
| `critical_fail_n` | 2 |
| `fail_missing_evidence_n` | 0 |
| `provisional_score_pct` | **87.61** |
| `weighted_coverage_pct` | **81.50** |
| `confirmed_lower_pct` | **71.50** |
| `possible_upper_pct` | **90.00** |
| `gate_decision` | **BLOCK_CRITICAL_FAILURE** |

### 7.3. SQL Assumptions That Must Be Stated Explicitly

1. `rule_catalog` weights sum to **1.00** with unique rule IDs; production requires **configuration preflight** beforehand rather than assuming an empty catalog passed.
2. `observed_results` has at most **one final outcome** per `(order,rule)`. If retries/attempts exist, filter down to a unique final table before joining.
3. `CROSS JOIN` between **expected** and **rules** works only because all three rules apply to all 10 orders. For conditional rules, use a keyed **applicability manifest**.
4. `LEFT JOIN` preserves `O10`. An `INNER JOIN` would shrink expected evaluations from 30 to 27 and inflate reported coverage.
5. `FAIL` checks reason/evidence; production must also verify **evidence references exist and are accessible**, not merely non-NULL.
6. `BLOCK_CRITICAL_FAILURE` takes precedence over low coverage; gates should still emit the **full list of reasons** (critical FAIL, low coverage, low score), not just the first matching string.
7. `71.50–90.00%` are bounds under binary PASS/FAIL and fixed expecteds, not a 95% confidence interval.

## 8. PostgreSQL: Scoring From Production Manifest Tables

When ingesting from multiple sources, avoid `AVG(CASE WHEN outcome='PASS' THEN 1 ELSE 0 END)` over the results table and calling it the expected pass rate. That query **is blind to evaluations missing result rows**.

Suppose three governed tables exist:

```text
dq_expected_applicability(
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version, applicability_version
)

dq_rule_results_final(
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version, outcome,
    reason_code, evidence_ref, checked_at
)

dq_score_model_rules(
    score_model_version, rule_id, rule_version,
    weight, critical, valid_from, valid_to
)
```

**Mandatory grain and uniqueness**:

- Expected applicability has one row per `(run_id, source_system, tenant_id, logical_order_id, rule_id, rule_version)`.
- Final results have at most one row on **that same key**.
- Score model version defines a unique set of `(rule_id,rule_version)` whose weights sum to 1.
- Each run selects one effective score model version and compatible rule versions; never join across all config history.
- When a rule does not apply to an order, the applicability manifest **omits that pair**; manifest generation must be independent of evaluator success/failure.

### 8.1. Preflight Source Presence, Duplicates, and Out-of-Scope Results

```sql
-- 1. Duplicate expected applicable keys: must return 0 rows.
SELECT
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version, COUNT(*) AS duplicate_keys
FROM dq_expected_applicability
WHERE run_id = :run_id
GROUP BY
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version
HAVING COUNT(*) > 1;

-- 2. Duplicate final result keys: must return 0 rows.
SELECT
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version, COUNT(*) AS duplicate_results
FROM dq_rule_results_final
WHERE run_id = :run_id
GROUP BY
    run_id, source_system, tenant_id, logical_order_id,
    rule_id, rule_version
HAVING COUNT(*) > 1;

-- 3. Final results outside applicability: never ignore silently.
SELECT
    f.source_system, f.tenant_id, f.logical_order_id,
    f.rule_id, f.rule_version, f.outcome
FROM dq_rule_results_final AS f
LEFT JOIN dq_expected_applicability AS e
  ON e.run_id = f.run_id
 AND e.source_system = f.source_system
 AND e.tenant_id = f.tenant_id
 AND e.logical_order_id = f.logical_order_id
 AND e.rule_id = f.rule_id
 AND e.rule_version = f.rule_version
WHERE f.run_id = :run_id
  AND e.logical_order_id IS NULL;
```

Also check **null/blank keys**, new sources, expected batch IDs, watermarks, and expected record counts from an **independent manifest**. If applicability is generated **solely from arrived records**, missing sources never enter the denominator—100% coverage becomes an illusion. Applicability must originate from expected manifests and rule contracts, not results alone.

### 8.2. Per-Rule Scores Retaining Missing Results

```sql
WITH model AS (
    SELECT
        rule_id, rule_version, weight, critical
    FROM dq_score_model_rules
    WHERE score_model_version = :score_model_version
      AND valid_from <= :as_of
      AND (valid_to IS NULL OR :as_of < valid_to)
),
eligible AS (
    SELECT e.*
    FROM dq_expected_applicability AS e
    JOIN model AS m
      ON e.rule_id = m.rule_id
     AND e.rule_version = m.rule_version
    WHERE e.run_id = :run_id
),
joined AS (
    SELECT
        e.rule_id, e.rule_version,
        f.outcome, f.reason_code, f.evidence_ref
    FROM eligible AS e
    LEFT JOIN dq_rule_results_final AS f
      ON f.run_id = e.run_id
     AND f.source_system = e.source_system
     AND f.tenant_id = e.tenant_id
     AND f.logical_order_id = e.logical_order_id
     AND f.rule_id = e.rule_id
     AND f.rule_version = e.rule_version
),
counts AS (
    SELECT
        m.rule_id, m.rule_version, m.weight, m.critical,
        COUNT(j.rule_id) AS expected_n,
        COUNT(*) FILTER (WHERE j.outcome = 'PASS') AS pass_n,
        COUNT(*) FILTER (WHERE j.outcome = 'FAIL') AS fail_n,
        COUNT(*) FILTER (
            WHERE j.rule_id IS NOT NULL
              AND (j.outcome = 'NOT_EVALUATED' OR j.outcome IS NULL)
        ) AS not_evaluated_n
    FROM model AS m
    LEFT JOIN joined AS j
      ON j.rule_id = m.rule_id
     AND j.rule_version = m.rule_version
    GROUP BY m.rule_id, m.rule_version, m.weight, m.critical
)
SELECT
    rule_id, rule_version, weight, critical,
    expected_n, pass_n, fail_n,
    not_evaluated_n,
    pass_n + fail_n AS evaluated_n,
    ROUND(
        100 * pass_n::numeric /
        NULLIF(pass_n + fail_n, 0), 2
    ) AS pass_among_evaluated_pct,
    ROUND(
        100 * (pass_n + fail_n)::numeric /
        NULLIF(expected_n, 0), 2
    ) AS evaluation_coverage_pct
FROM counts
ORDER BY rule_id;
```

**Scope note:** If a rule in the model has **zero applicable records**, `expected_n=0`; never default coverage to 100%. The score model must explicitly handle `NOT_APPLICABLE_ALL`/empty rules before emitting an overall score. Compute weighted scores from `counts` only when every `expected_n>0`, every `evaluated_n>0`, the model is valid, and input preflight PASSes.

### 8.3. Aggregating Scores From Validated Rule Counts

This is an **illustrative SQL aggregation formula** assuming `validated_rule_counts` has one row per rule:

```sql
SELECT
    ROUND(
        100 * SUM(weight * pass_n::numeric /
            NULLIF(pass_n + fail_n, 0)), 2
    ) AS weighted_evaluated_score_pct,
    ROUND(
        100 * SUM(weight * (pass_n + fail_n)::numeric /
            NULLIF(expected_n, 0)), 2
    ) AS weighted_evaluation_coverage_pct,
    ROUND(
        100 * SUM(weight * pass_n::numeric /
            NULLIF(expected_n, 0)), 2
    ) AS weighted_confirmed_lower_pct
FROM validated_rule_counts;
```

**Never run this standalone on an unvalidated model.** If any denominator is 0, `NULLIF` returns NULL and `SUM` silently drops the rule, accidentally altering effective weights. Run preflight verifying **weights sum to 1, weights > 0, unique rules, expected > 0, evaluated > 0** before scoring; otherwise emit `SCORE_NOT_EVALUATED` without publishing a misleading "total."

When rule outcomes change due to late source corrections, create a **new run/version** rather than mutating an already-published snapshot without an audit trail. `score_model_version` may stay constant while `source_snapshot_id`/`rule_results_version` updates—or model changes may render two periods non-comparable directly.

## 9. Java 17: Score Engine That Never Drops Missing Results

At the service tier, write a pure function accepting **expected logical IDs**, **weighted rule catalog**, and normalized **final results**. It performs no database or network calls; it rejects duplicate keys, unevidenced FAILs, and models whose weights fail to sum to 1.

The example below assumes **all rules apply to all orders**, matching Section 3's 10×3 dataset. With order-type-dependent applicability, production APIs should accept a set of `ExpectedEvaluation(recordId,ruleId)` instead of crossing all orders × rules.

### 9.1. State Model and Calculation

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class QualityScorePublisher {
    private static final MathContext MC = MathContext.DECIMAL128;
    private static final BigDecimal ONE = BigDecimal.ONE;
    private static final BigDecimal HUNDRED = new BigDecimal("100");
    private static final BigDecimal MIN_SCORE = new BigDecimal("0.90");
    private static final BigDecimal MIN_COVERAGE = new BigDecimal("0.95");

    public enum Outcome { PASS, FAIL, NOT_EVALUATED }

    public record Rule(
        String ruleId, BigDecimal weight, boolean critical
    ) {}

    public record FinalEvaluation(
        String recordId, String ruleId,
        Outcome outcome, String reasonCode, String evidenceRef
    ) {}

    private record EvalKey(String recordId, String ruleId) {}

    public record RuleMetrics(
        String ruleId, BigDecimal weight, boolean critical,
        long expected, long passed, long failed,
        long notEvaluatedExplicit, long missingFinal,
        long evaluated,
        BigDecimal passAmongEvaluated,
        BigDecimal coverage,
        BigDecimal confirmedPass,
        BigDecimal optimisticUpper
    ) {}

    public record ScoreReport(
        List<RuleMetrics> rules,
        long expectedEvaluations,
        long evaluatedEvaluations,
        long criticalFailures,
        BigDecimal observedWeightedScore,
        BigDecimal weightedCoverage,
        BigDecimal confirmedLower,
        BigDecimal optimisticUpper,
        String gateDecision
    ) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    private static BigDecimal ratio(long numerator, long denominator) {
        if (denominator <= 0) {
            throw new IllegalArgumentException("Invalid denominator");
        }
        return BigDecimal.valueOf(numerator)
            .divide(BigDecimal.valueOf(denominator), MC);
    }

    public static ScoreReport calculate(
        List<String> expectedRecordIds,
        List<Rule> rules,
        List<FinalEvaluation> finalResults
    ) {
        Objects.requireNonNull(expectedRecordIds);
        Objects.requireNonNull(rules);
        Objects.requireNonNull(finalResults);
        if (expectedRecordIds.isEmpty() || rules.isEmpty()) {
            throw new IllegalArgumentException(
                "Missing expected population or rule model");
        }

        Set<String> expected = new HashSet<>();
        for (String recordId : expectedRecordIds) {
            if (!present(recordId) || !expected.add(recordId)) {
                throw new IllegalArgumentException(
                    "Duplicate/blank expected record ID");
            }
        }

        Map<String, Rule> catalog = new HashMap<>();
        BigDecimal totalWeight = BigDecimal.ZERO;
        for (Rule r : rules) {
            Objects.requireNonNull(r);
            if (!present(r.ruleId()) || r.weight() == null
                    || r.weight().signum() <= 0
                    || catalog.putIfAbsent(r.ruleId(), r) != null) {
                throw new IllegalArgumentException(
                    "Invalid or duplicate score rule");
            }
            totalWeight = totalWeight.add(r.weight());
        }
        if (totalWeight.compareTo(ONE) != 0) {
            throw new IllegalArgumentException(
                "Score weights must sum to exactly 1");
        }

        Map<EvalKey, FinalEvaluation> finalByKey = new HashMap<>();
        for (FinalEvaluation result : finalResults) {
            Objects.requireNonNull(result);
            if (!expected.contains(result.recordId())
                    || !catalog.containsKey(result.ruleId())
                    || result.outcome() == null) {
                throw new IllegalArgumentException(
                    "Unexpected scope or invalid outcome");
            }
            if (result.outcome() == Outcome.FAIL
                    && (!present(result.reasonCode())
                        || !present(result.evidenceRef()))) {
                throw new IllegalArgumentException(
                    "FAIL without reason/evidence");
            }
            if (result.outcome() == Outcome.NOT_EVALUATED
                    && !present(result.reasonCode())) {
                throw new IllegalArgumentException(
                    "NOT_EVALUATED without reason");
            }
            EvalKey key = new EvalKey(
                result.recordId(), result.ruleId());
            if (finalByKey.putIfAbsent(key, result) != null) {
                throw new IllegalArgumentException(
                    "Duplicate final result: " + key);
            }
        }

        List<Rule> sortedRules = rules.stream()
            .sorted(Comparator.comparing(Rule::ruleId))
            .toList();
        List<RuleMetrics> output = new ArrayList<>();

        BigDecimal observedScore = BigDecimal.ZERO;
        BigDecimal weightedCoverage = BigDecimal.ZERO;
        BigDecimal lower = BigDecimal.ZERO;
        BigDecimal upper = BigDecimal.ZERO;
        boolean scoreCalculable = true;
        boolean criticalCoverageLow = false;
        long criticalFailures = 0;
        long evaluatedTotal = 0;

        for (Rule rule : sortedRules) {
            long passed = 0;
            long failed = 0;
            long explicitPending = 0;
            long missingFinal = 0;

            for (String recordId : expected) {
                FinalEvaluation result = finalByKey.get(
                    new EvalKey(recordId, rule.ruleId()));
                if (result == null) {
                    missingFinal++;
                } else {
                    switch (result.outcome()) {
                        case PASS -> passed++;
                        case FAIL -> failed++;
                        case NOT_EVALUATED -> explicitPending++;
                    }
                }
            }

            long evaluated = passed + failed;
            long expectedN = expected.size();
            long notEvaluatedN = explicitPending + missingFinal;
            if (evaluated + notEvaluatedN != expectedN) {
                throw new IllegalStateException(
                    "Unaccounted expected evaluations");
            }

            BigDecimal coverage = ratio(evaluated, expectedN);
            BigDecimal confirmed = ratio(passed, expectedN);
            BigDecimal possibleUpper = ratio(
                passed + notEvaluatedN, expectedN);
            BigDecimal passRate = evaluated > 0
                ? ratio(passed, evaluated) : null;

            if (passRate == null) {
                scoreCalculable = false;
            } else {
                observedScore = observedScore.add(
                    rule.weight().multiply(passRate, MC));
            }
            weightedCoverage = weightedCoverage.add(
                rule.weight().multiply(coverage, MC));
            lower = lower.add(
                rule.weight().multiply(confirmed, MC));
            upper = upper.add(
                rule.weight().multiply(possibleUpper, MC));
            evaluatedTotal += evaluated;

            if (rule.critical()) {
                criticalFailures += failed;
                if (coverage.compareTo(MIN_COVERAGE) < 0) {
                    criticalCoverageLow = true;
                }
            }
            output.add(new RuleMetrics(
                rule.ruleId(), rule.weight(), rule.critical(),
                expectedN, passed, failed,
                explicitPending, missingFinal, evaluated,
                passRate, coverage, confirmed, possibleUpper));
        }

        BigDecimal displayScore = scoreCalculable
            ? observedScore : null;
        String gate;
        if (criticalFailures > 0) {
            gate = "BLOCK_CRITICAL_FAILURE";
        } else if (!scoreCalculable) {
            gate = "SCORE_NOT_EVALUATED";
        } else if (weightedCoverage.compareTo(MIN_COVERAGE) < 0
                || criticalCoverageLow) {
            gate = "HOLD_LOW_COVERAGE";
        } else if (displayScore.compareTo(MIN_SCORE) < 0) {
            gate = "HOLD_LOW_SCORE";
        } else {
            gate = "ELIGIBLE_FOR_FURTHER_APPROVAL";
        }

        return new ScoreReport(
            List.copyOf(output),
            (long) expected.size() * rules.size(),
            evaluatedTotal,
            criticalFailures, displayScore,
            weightedCoverage, lower, upper, gate);
    }

    public static String percent(BigDecimal fraction) {
        if (fraction == null) return "N/A";
        return fraction.multiply(HUNDRED)
            .setScale(2, RoundingMode.HALF_UP)
            .toPlainString() + "%";
    }
}
```

### 9.2. Running the 10-Order, 3-Rule Example

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

class QualityScoreDemo {
    static final String CUSTOMER = "R_CUSTOMER_KEY";
    static final String AMOUNT = "R_AMOUNT_VALID";
    static final String LEDGER = "R_LEDGER_MATCH";

    static QualityScorePublisher.FinalEvaluation result(
        String orderId, String ruleId,
        QualityScorePublisher.Outcome outcome,
        String reason, String evidence
    ) {
        return new QualityScorePublisher.FinalEvaluation(
            orderId, ruleId, outcome, reason, evidence);
    }

    public static void main(String[] args) {
        var PASS = QualityScorePublisher.Outcome.PASS;
        var FAIL = QualityScorePublisher.Outcome.FAIL;
        var PENDING = QualityScorePublisher.Outcome.NOT_EVALUATED;

        var rules = List.of(
            new QualityScorePublisher.Rule(
                CUSTOMER, new BigDecimal("0.40"), false),
            new QualityScorePublisher.Rule(
                AMOUNT, new BigDecimal("0.35"), true),
            new QualityScorePublisher.Rule(
                LEDGER, new BigDecimal("0.25"), true)
        );
        List<String> expected = new ArrayList<>();
        List<QualityScorePublisher.FinalEvaluation> results =
            new ArrayList<>();

        for (int i = 1; i <= 10; i++) {
            expected.add(String.format(Locale.ROOT, "O%02d", i));
        }
        for (int i = 1; i <= 6; i++) {
            String id = expected.get(i - 1);
            for (var rule : rules) {
                results.add(result(
                    id, rule.ruleId(), PASS, "OK", null));
            }
        }

        results.add(result("O07", CUSTOMER, PASS, "OK", null));
        results.add(result("O07", AMOUNT, PASS, "OK", null));
        results.add(result("O07", LEDGER, FAIL,
            "AMOUNT_LEDGER_MISMATCH", "ev-ledger-o07"));

        results.add(result("O08", CUSTOMER, PASS, "OK", null));
        results.add(result("O08", AMOUNT, FAIL,
            "NEGATIVE_SALE_AMOUNT", "ev-amount-o08"));
        results.add(result("O08", LEDGER, PENDING,
            "LEDGER_WATERMARK_PENDING", "audit-ledger-o08"));

        results.add(result("O09", CUSTOMER, FAIL,
            "MISSING_CUSTOMER_KEY", "ev-key-o09"));
        results.add(result("O09", AMOUNT, PENDING,
            "AMOUNT_PARSE_BLOCKED", "audit-parse-o09"));
        results.add(result("O09", LEDGER, PENDING,
            "LEDGER_WATERMARK_PENDING", "audit-ledger-o09"));

        // O10 is in expected, yet has no final result.
        var report = QualityScorePublisher.calculate(
            expected, rules, results);

        System.out.println("expected=" + report.expectedEvaluations());
        // 30
        System.out.println("evaluated=" + report.evaluatedEvaluations());
        // 24
        System.out.println(
            QualityScorePublisher.percent(
                report.observedWeightedScore()));
        // 87.61%
        System.out.println(
            QualityScorePublisher.percent(report.weightedCoverage()));
        // 81.50%
        System.out.println(
            QualityScorePublisher.percent(report.confirmedLower()));
        // 71.50%
        System.out.println(
            QualityScorePublisher.percent(report.optimisticUpper()));
        // 90.00%
        System.out.println(report.gateDecision());
        // BLOCK_CRITICAL_FAILURE
        report.rules().forEach(System.out::println);
    }
}
```

### 9.3. How Java Protects Quality Scores

1. **Independent expected records:** O10 still counts three expected evaluations even without any `FinalEvaluation`.
2. **Unique final results:** Two final results for the same `(recordId,ruleId)` are rejected; never arbitrarily pick the latest when two final results conflict.
3. **FAIL mandates reason/evidence:** Missing evidence is an input error, never published silently.
4. **NOT_EVALUATED carries reason:** Separates blocked parsing from ledger watermark lag.
5. **Rule score can be NULL:** With zero PASS/FAIL cases, never re-weight; return `SCORE_NOT_EVALUATED` unless a higher-priority critical failure exists.
6. **Scores do not self-certify:** `ELIGIBLE_FOR_FURTHER_APPROVAL` still requires checking manifests, source snapshots, rule severities, reviewers, and publication rights.
7. **Rules are not just dimensions:** A dimension can hold multiple rules; the score catalog must allocate weights across rules and dimensions without inflating weights when rules are added.
8. **Numbers vs formatted strings:** `BigDecimal` handles weights and ratios; `87.61%` is presentation only—never compare rounded strings at gates.

### 9.4. Golden Tests for the Score Engine

| Test | Expected Result |
|---|---|
| Shuffle order of results/rules/orders. | Identical score, coverage, bounds, and gate. |
| Remove O09/CUSTOMER result while keeping expected. | CUSTOMER coverage drops; observed FAIL drops yet missing rises; missing is not PASS. |
| Add a FAIL result lacking evidence. | Reject `FAIL without reason/evidence`. |
| Add two final results for O07/LEDGER. | Reject duplicate final key. |
| Change rule weights to sum to 1.10. | Reject score model. |
| Rule has only NOT_EVALUATED across all 10 orders. | Rule pass rate N/A, overall score uncertifiable. |
| Change O08/AMOUNT from FAIL to PASS via audited fix. | Score/coverage update in a **new run/version**, never overwriting history. |
| Add O11 to expected without results. | Coverage drops; score does not rise just because new expected has no FAILs yet. |
| Critical FAIL exists while weighted score > 95%. | Gate cannot be `CERTIFIED` merely due to high score. |
| Put `NOT_APPLICABLE` in final results without manifest update. | Handle applicability upfront; exclude this label from rule verdict enum. |

### 9.5. Limitations of the Java Example

The function assumes all rules apply to **every order** and all IDs are finalized at the right grain. It **cannot know** if the manifest missed an order across both sources, if the ledger snapshot completed, or if evidence references remain reachable. Production requires external gates:

- Verify source/tenant, business event types, snapshots, watermarks, and applicability manifests before calling.
- Verify evidence registries and read permissions when auditing FAILs/waivers.
- Enforce final-result transactions/idempotency to avoid reading mid-update records.
- Persist `run_id, model_version, rule_versions, time cutoff` alongside results.
- Check dimension scores and model changes before comparing two periods.
- Never log sensitive customer/document IDs or raw payloads into public reports.

A mathematically flawless score engine fed inputs missing 40% of records **still cannot produce full certification**. That is why coverage and evidence belong in the publication contract.

## 10. Designing Score Publications: Readers Must See Limitations

A scorecard dashboard or API should have at least three layers: **run-level summary**, **rule/segment breakdown**, and **access-controlled failure evidence**.

### 10.1. Auditable Summary Table Example

| Field | Example Value | Meaning |
|---|---|---|
| Dataset / run | `sales_orders / run-2026-12-10-A` | Identifies the evaluated snapshot. |
| As-of / cutoff | `2026-12-10 10:00 UTC` | Point-in-time knowledge cutoff for this evaluation. |
| Score model | `model-sales-001 v1` | Locks rules, weights, and calculation logic. |
| Expected records | **10** | From manifest, not evaluator output alone. |
| Applicable evaluations | **30** | 10 orders × 3 rules. |
| Evaluated evaluations | **24** | `PASS+FAIL`. |
| Missing / not evaluated | **6** | 3 explicit pending + 3 missing finals. |
| Weighted evaluated score | **87.61%** | **Provisional**, evaluated portion only. |
| Weighted coverage | **81.50%** | Fails illustrative 95% gate. |
| Confirmed-pass lower bound | **71.50%** | Does not assume pending checks failed. |
| Logical optimistic upper | **90.00%** | If all pending later PASS, holding other conditions constant. |
| Critical FAILs | **2** | O07/ledger, O08/amount. |
| FAILs lacking evidence | **0** in example | Counts evidence refs needing registry checks. |
| Score status | `CALCULABLE_PROVISIONAL` | Computable, yet ineligible for certification. |
| Publish gate | `BLOCK_CRITICAL_FAILURE` | Two unresolved critical FAILs. |
| Owner / review | `Data Quality Owner / REVIEW_PENDING` | Clear accountability and SLA. |

**Never put a lone `87.61%` in the dashboard header with caveats buried on another page.** Right next to the score, display coverage, provisional/certified status, critical FAIL counts, model version, and evaluation timestamp.

### 10.2. API Response Example (Illustrative, No Sensitive Data)

```json
{
  "runId": "run-2026-12-10-A",
  "dataset": "sales_orders",
  "asOf": "2026-12-10T10:00:00Z",
  "scoreModelVersion": "model-sales-001-v1",
  "scoreStatus": "CALCULABLE_PROVISIONAL",
  "publishDecision": "BLOCK_CRITICAL_FAILURE",
  "metrics": {
    "expectedRecords": 10,
    "expectedRuleEvaluations": 30,
    "evaluatedRuleEvaluations": 24,
    "explicitNotEvaluated": 3,
    "missingFinalResults": 3,
    "weightedScoreAmongEvaluatedPct": "87.61",
    "weightedEvaluationCoveragePct": "81.50",
    "unweightedEvaluationCoveragePct": "80.00",
    "confirmedPassLowerPct": "71.50",
    "possibleFinalUpperPct": "90.00",
    "criticalFailureCount": 2
  },
  "rules": [
    {
      "id": "R_CUSTOMER_KEY",
      "weight": "0.40",
      "expected": 10,
      "passed": 8,
      "failed": 1,
      "notEvaluatedOrMissing": 1,
      "passAmongEvaluatedPct": "88.89",
      "coveragePct": "90.00"
    },
    {
      "id": "R_AMOUNT_VALID",
      "weight": "0.35",
      "expected": 10,
      "passed": 7,
      "failed": 1,
      "notEvaluatedOrMissing": 2,
      "passAmongEvaluatedPct": "87.50",
      "coveragePct": "80.00"
    },
    {
      "id": "R_LEDGER_MATCH",
      "weight": "0.25",
      "expected": 10,
      "passed": 6,
      "failed": 1,
      "notEvaluatedOrMissing": 3,
      "passAmongEvaluatedPct": "85.71",
      "coveragePct": "70.00"
    }
  ],
  "failureEvidenceSummary": {
    "R_CUSTOMER_KEY": ["ev-key-o09"],
    "R_AMOUNT_VALID": ["ev-amount-o08"],
    "R_LEDGER_MATCH": ["ev-ledger-o07"]
  },
  "gateReasons": [
    "CRITICAL_AMOUNT_FAILURE",
    "CRITICAL_LEDGER_FAILURE",
    "LOW_WEIGHTED_COVERAGE",
    "LOW_CRITICAL_RULE_COVERAGE",
    "LOW_EVALUATED_SCORE"
  ]
}
```

Numbers in this API payload are **sample values**. `gateReasons` should be the **complete list of reasons**; `publishDecision` may carry the highest-precedence verdict. Evidence refs must enforce ACLs upon drill-down—never embed raw customer names, bank codes, or sensitive fields in broadly visible responses.

### 10.3. Per-Dimension and Per-Source Scores Must Be Transparent

When multiple rules belong to one dimension:

\[
S_d=\sum_{r\in d}\alpha_{r|d}s_r,
\qquad
\sum_{r\in d}\alpha_{r|d}=1.
\]

Only then compute:

\[
S=\sum_dW_dS_d,
\qquad \sum_dW_d=1.
\]

`W_d` is the dimension weight, and `\alpha_{r|d}` is the **within-dimension** rule weight. When adding a new rule, bump `\alpha` versions and verify whether `W_d` changes. Never tack on a rule using legacy weights such that weights exceed 1 or break cross-period comparability.

Similarly across sources/segments:

- `score_by_source` uses **each source's** population, applicability, and coverage.
- `global_score` follows the published aggregation policy.
- `score_by_tenant` must never average source rates as if all sources carried equal row counts.

**Score shifts from source composition** can occur even when every source improves (Simpson's paradox). Always pair cross-run comparisons with **population mix**, segmented scores, and—for fair comparison—a **fixed-mix standardized comparison**.

### 10.4. "90% Quality Score" Is an Incomplete Sentence

To interpret any score, state:

1. **Which score:** Weighted rule pass, record-level all-rules-pass, or dimension score?
2. **Evaluated how far:** Coverage and count of unevaluated records/checks?
3. **Which population:** Dataset, tenant, batch, partition, source, and time window?
4. **Under which model:** Rule IDs/versions, weights, applicability, tolerances, and cutoff?
5. **What defects remain:** Critical FAILs, pending checks, waivers, and evidence?
6. **What is permitted:** Provisional visibility, cleared publication, or approved certification?

A score missing these six elements is merely a **presentation number**, not an actionable quality governance verdict.

## 11. Do Not Compare Scores When Rules, Populations, or Mixes Change

### 11.1. Adding Rules Changes Scores Even Without Data Changes

Suppose BASE uses 2 rules and CURRENT adds `R_LEDGER_MATCH` with new weights. CURRENT's lower score **may result purely from the new scoring model**, not worsening data.

To compare over time:

- Keep one common `score_model_version` across both periods; or
- Re-run both snapshots under **the same new model** (*backcast*), labeled as a restated comparison; or
- State **not directly comparable**, with a table explaining model-change impacts.

Never subtract scores computed under two different weight sets and call it "quality degradation."

### 11.2. Late Data Shifts Scores via Coverage

Suppose a rule has 4 PASS, 1 FAIL, and 5 missing. Evaluated pass rate is `4/5=80%` at 50% coverage. When the 5 missing records arrive:

- If all 5 PASS: final score `9/10=90%`.
- If all 5 FAIL: final score `4/10=40%`.

**Earlier observed scores do not reliably predict final scores.** You cannot conclude "quality improved" when late arrivals push the score up; earlier rows may have suffered **selection bias**. Evaluations need watermarks, source arrival patterns, and cutoff histories.

### 11.3. Each Rule Has Its Own Denominator and Priority

In a multi-source setup, rules may apply differently:

- All orders (`CUSTOMER_KEY`).
- Only `SALE` orders (`SALE_AMOUNT_VALID`).
- Only when ledger snapshots meet cutoff (`LEDGER_MATCH`).

When breaking reports down by channel vs refund, each slice has a distinct `N_r`. Compute `coverage_r=E_r/N_r` using **exact rule applicability**, never `COUNT(all orders)` when a slice is out of scope.

Weighted rule scores are comparable only when rule semantics and populations stay consistent. Often it is clearer to publish a **dashboard panel of metrics** than cram six dimensions into one score.

### 11.4. One Record Can Fail Multiple Rules

Rule-level scores measure check executions. Record-level metrics are defined separately:

\[
\mathrm{RecordAllRulesPassRate}
=\frac{
\#\text{records with all applicable rules PASS}
}{
\#\text{expected records with all rules evaluated}
}.
\]

In our sample dataset, O01–O06 PASS all three rules (**6 records**); O07, O08, and O09 have FAIL or NOT_EVALUATED; O10 is missing. Defining a **complete record** as having all three rules PASS/FAIL yields **7 complete records** (O01–O07), of which 6 pass completely:

\[
\mathrm{RecordAllRulesPassRateAmongComplete}
=6/7\approx85.71\%.
\]

Record-level complete evaluation coverage is `7/10 = 70%`. This KPI differs from **87.61% weighted rule score**, and differs from 6/10 when asking "among complete." When stakeholders ask "how many orders are completely clean," report the exact record-level metric rather than guessing from the weighted score.

### 11.5. Missingness Can Skew by Source

If all `NOT_EVALUATED` results cluster on one legacy source, evaluated rule scores over-represent easy-to-check sources. Add slices by:

| Slice | Counts to Inspect | Question |
|---|---|---|
| `source_system` | Expected, evaluated, PASS, FAIL, pending. | Which source lacks coverage? |
| `tenant_id` | Sample size and severity. | Are specific customers/tenants disproportionately hit? |
| `event_type` | Applicability, pending, rule version. | Are SALE rules wrongly hitting REFUNDs? |
| `event_date/partition` | Watermarks, data age. | Unchecked due to late sources? |
| `schema_version` | Parse failures, mapping shifts. | Did coverage drop after a release? |
| `error_reason` | FAIL count and affected record IDs. | Which root causes deserve top priority? |

**Never slice endlessly just to cherry-pick pretty segments.** Lock governance segments with minimum sample sizes, privacy thresholds, and population disclosures.

## 12. Quality Gates and Defective-Record Lifecycle

```mermaid
flowchart TD
    A["Expected manifest + rule applicability + snapshots"] --> B["Preflight keys, versions, duplicates, cutoff"]
    B --> C{"Population and model valid?"}
    C -->|No| D["SCORE_NOT_EVALUATED / BLOCK_CONFIG"]
    C -->|Yes| E["Reconcile final results vs expected evaluations"]
    E --> F["PASS / FAIL / NOT_EVALUATED / missing"]
    F --> G["Compute rule scores + coverage + lower/upper bounds"]
    F --> H["FAIL evidence registry + reason + owner"]
    G --> I["Gate: score, coverage, critical, freshness"]
    H --> I
    I --> J{"Publish decision?"}
    J -->|ALLOW| K["Publish with score, coverage, evidence summary"]
    J -->|HOLD/REVIEW| L["Triage / remediation / waiver audit"]
    J -->|BLOCK| M["Quarantine affected data + notify owner"]
    D --> N["Observability and run history"]
    K --> N
    L --> O["Controlled correction/retry"]
    M --> O
    O --> P["Re-evaluate new snapshot/version"]
    P --> N
```

### 12.1. Impact-Based Publication Rules

| Dataset / Consumer | Suitable Policy | Caveats |
|---|---|---|
| Internal exploratory dashboard | Allow provisional if labeled with coverage and limitations. | Never present provisional as certified. |
| Periodic business statistics | Require coverage and snapshot completeness floors. | Flag bias risks from source-specific missingness. |
| Financial posting pipelines | Critical amount/ledger FAILs block affected partitions or records. | Overall weights must never waive wrong money. |
| Customer data warehouse | Protect PII; access-controlled evidence/drill-downs. | Never expose missing or wrong raw customer IDs publicly. |
| ML training datasets | Monitor scores, coverage, drift, and source mix. | High DQ scores do not prevent model concept drift. |

### 12.2. Prioritized Triage Order

1. **Snapshot incomplete?** Verify manifests, watermarks, batch presence, CDC currency, and allowed lateness.
2. **Missing final results?** Check schedulers, timeouts, retries, worker crashes, duplicate attempts, and transaction boundaries.
3. **Critical FAILs?** Quarantine affected records/partitions per policy, preserve evidence, and assess consumer impact.
4. **Blocked rule dependencies?** Check reference snapshots, schemas, currencies, and timezones; an unevaluated rule often stems from an upstream break.
5. **Spike at one source?** Compare reason codes, producer releases, source mix, and data profiling.
6. **Active waivers?** Verify scope, authority, expiry, and publication rules.
7. **Remediated?** Re-run on exact scope, preserving before/after counts, scores, coverage, and error evidence.

### 12.3. Alerts That Must Stay Separate

| Alert | Illustrative Trigger Example | Explanation |
|---|---|---|
| `LOW_RULE_COVERAGE` | Critical rule coverage below 95%. | Insufficient checking; do not auto-label the data rule itself failed. |
| `CRITICAL_FAILURE_PRESENT` | ≥1 unresolved critical FAIL. | Evidenced breach of a critical rule. |
| `FAIL_EVIDENCE_MISSING` | FAIL logged without accessible evidence. | Breaks audit and triage. |
| `MISSING_FINAL_RESULTS` | Final results absent past cutoff/SLA. | Job crash or lost source. |
| `PASS_RATE_DROP` | Evaluated pass rate falls past versioned threshold. | Investigate data, model, or segment mix. |
| `SCORE_MODEL_CHANGED` | Weights or applicability changed between periods. | Do not subtract scores directly. |
| `SOURCE_MIX_SHIFT` | Source shares shifted sharply. | Simpson's paradox risk. |
| `OLD_REVIEW_BACKLOG` | Pending/waivers past SLA. | Needs owner escalation. |
| `ZERO_EXPECTED_POPULATION` | Manifest empty when batch is scheduled. | Prevent reporting 100% quality. |

Never paint an entire dashboard green "passing" when **critical FAILs**, stale snapshots, or missing evidence exist. Nor should `NOT_EVALUATED` and `FAIL` share one generic red badge: they demand different operational actions.

### 12.4. Reproducible Audit and Replay

Each publication record should preserve:

```text
run_id / dataset_id / source_system / tenant_id
as_of / knowledge_cutoff / evaluated_at / source_watermark
expected_manifest_id / expected_manifest_version
applicability_version / score_model_version
rule_ids / rule_versions / rule_weights / critical_flags
expected_n / evaluated_n / pass_n / fail_n / pending_n
missing_final_n / score / coverage / lower / upper
score_status / publish_gate / gate_reason_codes
input_snapshot_id / reference_snapshot_id / source_release
evidence_refs / root_cause / waiver_id / owner / reviewer
remediation_ticket / replay_parent_run / decision_timestamp
```

**Reproduce:** Pull identical raw snapshots, expected applicability, rule/score versions, tolerances, evidence states at cutoff, and aggregation policy to reproduce exact reported metrics.

**Re-evaluate:** When O10 arrives late, the ledger syncs, O08 gets corrected, or rules change with approval, create a **new run**. Compare deltas:

- How much did expected/evaluated counts shift?
- Did FAIL flip to PASS from **real data fixes** or **rule/waiver changes**?
- Did coverage rise from new data or narrowed applicability?
- Did scores increase under identical model and segment mix?
- Must downstream consumers backfill or retract earlier provisional reads?

Never overwrite an older run to pretend coverage gaps or critical FAILs never occurred. Logs and evidence must enforce ACLs, retention, and deletion/masking policies.

## 13. Design Errors That Create "Falsely Pretty" Quality Scores

| Mistake | Why Dangerous | Fix |
|---|---|---|
| `COUNT(PASS)/COUNT(results)` dropping missing records. | Real coverage may be tiny. | Expected manifest `LEFT JOIN` final results. |
| Treating `NOT_EVALUATED` as PASS. | Inflates scores without evidence. | Separate outcomes from coverage. |
| Treating `NOT_EVALUATED` as an amount FAIL. | Blames the wrong rule, obscuring root cause. | Separate source-presence FAILs; mark amount unevaluated. |
| Using `AVG(rule_pass_rate)` with unequal weights. | Violates score model. | Apply approved weights summing to 1. |
| Rule denominator = 0 skipped silently by `SUM`. | Drops rules and reweights silently. | `SCORE_NOT_EVALUATED` or explicit approved fallback. |
| Joining expected to attempt history instead of final. | Multiplies evaluations. | Uniqueness per run/record/rule/version. |
| Omitting FAIL evidence/lineage. | Impossible to investigate, audit, or reproduce. | Evidence ref, reason, snapshot, owner, trace. |
| Showing score without coverage. | Users mistake partial checks for full-set truth. | Score + coverage + unassessed + limitations side by side. |
| Letting 99% score waive a critical FAIL. | Small weight hides high-impact errors. | Critical gates independent of score. |
| Adding rules or shifting weights, then subtracting scores across periods. | Measures formula edits instead of data shifts. | Version score models; backcast under one model. |
| Changing source taxonomy without versioning. | Mix shifts skew totals without explanation. | Slice by source, monitor mix, standardize taxonomy. |
| Treating `reason_code` as verified root cause. | Misdiagnoses and fixes the wrong pipeline. | Evidenced/owned root-cause investigation. |
| Tweaking FAIL values until score passes. | Destroys accuracy and lineage. | Source-backed corrections, review, replay, audit. |
| Turning waived FAILs into PASS. | Erases violation history. | Keep raw outcomes; record adjusted release decision separately. |
| Reporting 100% when expected=0. | Certifies nothing. | `N/A` + source-presence/timeliness checks. |

### 13.1. A "Quality Score" Is Not the Probability a Record Is Correct

The 87.61% score is a **constructed index over three rules, weights, and population**. It is not an 87.61% probability that a random record is accurate across all attributes, nor proof that 87.61% of customers/orders are factually right.

A passing rule certifies only that rule's predicate:

- Customer key is present, yet **could point to the wrong customer**; requires referential/accuracy checks.
- Amount sits in `[0,5000]`, yet **could be off by a few units**; requires independent reconciliation.
- Ledger amount matches, yet **both systems may share an upstream bug**; requires provenance and independent references for high-risk data.

Models must track **dimension coverage**, not just rule-execution coverage. In this lesson, scoring did not yet cover uniqueness or timeliness quantitatively; they require separate rules/gates or a versioned model extension.

## 14. Practice Exercises: Scores, Coverage, and Evidence Together

Use the three-rule model `R_CUSTOMER_KEY (0.40)`, `R_AMOUNT_VALID (0.35)`, `R_LEDGER_MATCH (0.25)` and 10 expected orders `O01–O10`. All three rules apply to every order. Outcomes for `O01–O09` follow Section 3's matrix; `O10` has no final results.

### Exercise 1 — Compute Every Indicator

1. Compute `N,P,F,E,U` for all three rules.
2. Compute per-rule pass rates over evaluated populations, to two decimal places.
3. Compute each rule's coverage and weighted evaluation coverage.
4. Compute weighted `S_evaluated` across the three rules.
5. Compute confirmed-pass fraction and upper logical bound over expected.
6. Compute unweighted evaluation coverage `ΣE/ΣN`.
7. Count **orders with PASS/FAIL across all three rules** and the share of orders **passing all applicable rules** among complete orders.
8. Why can `87.61%`, `81.50%`, `80.00%`, and `71.50%` not share a single label "good rate"?

### Exercise 2 — Three Data Update Scenarios

Keep 10 expected orders, three rules, and weights fixed. Analyze independently:

1. **Scenario A:** O10 arrives and **PASSes all three rules**. Recompute `S_evaluated`, coverage, critical FAIL count, and gate.
2. **Scenario B:** O10 arrives and **FAILs all three rules**, each with reason/evidence. Recompute score and coverage.
3. **Scenario C:** O08/LEDGER transitions from `NOT_EVALUATED` to `PASS` once the ledger watermark completes; O09/O10 stay unchanged. Recompute weighted coverage and `R_LEDGER_MATCH` pass rate.
4. In any scenario, may we overwrite final results on the old run without an audit trail?
5. Why can Scenario A's score rise while **critical FAILs on O07 and O08 remain**?

### Exercise 3 — Diagnosing a Flawed Dashboard

Another dashboard states:

```text
Score: 96%
Quality: PASSED
Source: All
Time: Today
```

Yet backend data shows:

```text
Expected evaluations:        5,000
PASS:                        1,920
FAIL:                           80
NOT_EVALUATED / missing:     3,000
```

1. What formula produced 96%?
2. What is true coverage?
3. What is confirmed-pass over expected?
4. What are the logical bounds when pending checks eventually PASS/FAIL?
5. From those four dashboard lines, what fields are missing before `PASSED` could be accepted?
6. Rewrite a notice for non-technical readers without turning pending checks into failures or PASSes.

### Exercise 4 — SQL and Java 17

1. Run Section 7.1's self-contained query and verify all three rules, `expected_evaluations=30`, `evaluated_evaluations=24`.
2. Remove O09 from `input_status` while keeping O09 in `expected_orders`. Which checks move from explicit NOT_EVALUATED/FAIL to missing final? How do score and coverage move?
3. Drop `O10` from `expected_orders` **without modifying the source manifest**. Why is the resulting rise in score/coverage a **methodology error** rather than a data improvement?
4. Run Java `QualityScoreDemo` and compare scores, bounds, and coverage with SQL.
5. Raise `R_CUSTOMER_KEY` weight to 0.50 without adjusting the other two weights. How does Java react?
6. Insert two final results for `O07/R_LEDGER_MATCH`, one PASS and one FAIL. Why does the code reject instead of taking `MAX(outcome)`?
7. Test a rule with expected=10 where all final results are `NOT_EVALUATED`: is the model score valid to publish?
8. Test O08/AMOUNT FAIL with `evidenceRef=null`. What gets blocked?

### Exercise 5 — Evidence and Review Workflow

1. For `O07/R_LEDGER_MATCH`, list at least **six** evidence fields needed to reproduce the FAIL verdict.
2. For `O08/R_AMOUNT_VALID`, may we overwrite the negative amount to 0 to raise scores immediately? What correction evidence is needed?
3. For `O09/R_CUSTOMER_KEY`, why does generating a random non-null ID fail to prove correctness?
4. While `O08/R_LEDGER_MATCH` is pre-watermark, what outcome and reason code apply?
5. If a reviewer grants a waiver on O07, what extra fields must be recorded? May the rule outcome be overwritten to `PASS`?
6. Why do evidence references need ACLs, checksums, and retention? At what granularity should dashboards expose evidence?
7. Distinguish `reason_code=NEGATIVE_SALE_AMOUNT` from `root_cause=REFUND_EVENT_MAPPED_AS_SALE`. When are you authorized to record a root cause?

### Exercise 6 — Designing a Score Model and Quality Gate

A team proposes:

```text
Rule A: schema_format                weight 0.80
Rule B: valid_amount                weight 0.10
Rule C: ledger_matches              weight 0.10
CERTIFIED when weighted_score >= 95%
```

1. How can a critical ledger mismatch be masked when the other rules PASS?
2. What conditions must be added for **critical failures, coverage, evidence, snapshots, and source presence**?
3. If Rule C applies only to paid orders, where must expected applicability come from?
4. If the team shifts weights to 0.50/0.25/0.25, what metadata and cross-period comparison method are needed?
5. A new source has 2/2 records passing (100%), while an older source has 950/1,000 passing (95%). Can you conclude the new source is more reliable?
6. Propose a minimal summary table to audit changes between two runs.
7. When scores rise because a **low-priority rule was dropped from the catalog**, why must you not write "data quality improved"?

### Exercise 7 — Group Scores, Skewed Coverage, and Simpson's Paradox

Two sources report results for the same rule across two periods:

| Period | Source | PASS | Evaluated | Pass Rate |
|---|---|---:|---:|---:|
| BASE | DIRECT | 810 | 900 | 90% |
| BASE | LEGACY | 50 | 100 | 50% |
| CURRENT | DIRECT | 95 | 100 | 95% |
| CURRENT | LEGACY | 540 | 900 | 60% |

1. Compute pooled pass rates for BASE and CURRENT and the percentage-point change.
2. Why did the pooled rate drop even though both sources improved?
3. Holding BASE mix fixed `(DIRECT=0.90, LEGACY=0.10)`, what is CURRENT's standardized pass rate?
4. If CURRENT also has 200 expected LEGACY records **not yet evaluated**, is using `635/1000` as the rate over all current expected records valid? Which quantities must be reported?
5. When comparing **overall dataset quality scores** across periods, should you compare one number or include source mix and rule model versions?

### Exercise 8 — Designing a Publishable Report

You own `sales_orders`. Draft a brief notice and schema meeting all requirements:

- Includes `score_model_version, as_of, cutoff`, and owner.
- States **87.61%** is provisional.
- States weighted coverage **81.50%** and unweighted coverage **80%**.
- Discloses two critical FAILs and three missing final results for O10.
- Provides secure links to evidence, reason codes, and remediation plans.
- Lists conditions required before `CERTIFIED` can be considered.
- Never claims "87.61% of data is correct" or "18.50% of data is wrong."

## 15. Solutions and Walkthroughs

### 15.1. Exercise 1 — Classification and Calculations

| Rule | N | P | F | E | U | Pass Among E | Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| Customer key | 10 | 8 | 1 | 9 | 1 | 88.89% | 90% |
| Amount valid | 10 | 7 | 1 | 8 | 2 | 87.50% | 80% |
| Ledger match | 10 | 6 | 1 | 7 | 3 | 85.71% | 70% |

\[
S_{\mathrm{evaluated}}
=0.40(8/9)+0.35(7/8)+0.25(6/7)
\approx87.61\%.
\]

\[
C_{\mathrm{weighted}}=81.50\%,
\qquad
C_{\mathrm{unweighted}}=\frac{24}{30}=80\%.
\]

\[
L=0.40(8/10)+0.35(7/10)+0.25(6/10)
=71.50\%.
\]

\[
H=0.40(9/10)+0.35(9/10)+0.25(9/10)
=90.00\%.
\]

O01–O07 have **all three PASS/FAIL verdicts** (7/10 complete orders); O01–O06 **PASS all rules**, giving `6/7≈85.71%` among complete orders. O08/O09/O10 are incomplete and cannot count as fully passing records.

**The four main rates answer different questions with different denominators:** evaluated score measures weighted pass among evaluated checks; weighted coverage measures execution progress; unweighted coverage measures raw check completion; lower bound measures confirmed PASS over expected pending unknowns. Never lump them under one "good rate."

### 15.2. Exercise 2 — Three Update Scenarios

**Scenario A, O10 PASSes all three:**

- CUSTOMER: `9 PASS / 10 evaluated` ⇒ 90%.
- AMOUNT: `8 PASS / 9 evaluated` ⇒ 88.89%, O09 still pending.
- LEDGER: `7 PASS / 8 evaluated` ⇒ 87.50%, O08/O09 still pending.
- Weighted score `=0.40(9/10)+0.35(8/9)+0.25(7/8)≈88.99%`.
- Weighted coverage `=0.40(1)+0.35(0.9)+0.25(0.8)=91.50%`.
- Critical FAIL count remains **2**; gate **not CERTIFIED**.

**Scenario B, O10 FAILs all three:**

- CUSTOMER: `8 PASS / 10 evaluated` ⇒ 80%.
- AMOUNT: `7 PASS / 9 evaluated` ⇒ 77.78%.
- LEDGER: `6 PASS / 8 evaluated` ⇒ 75%.
- Weighted score `=0.40(8/10)+0.35(7/9)+0.25(6/8)≈77.97%`.
- Weighted coverage stays **91.50%** (both PASS and FAIL count as evaluated).
- Critical FAIL count rises to **4**; gate stays BLOCK.

**Scenario C, O08/LEDGER receives PASS:**

- LEDGER `P=7,F=1,E=8,U=2` ⇒ `pass=7/8=87.50%`, coverage 80%.
- Weighted coverage rises from `81.50%` to `84.00%` because LEDGER gained 10 percentage points at 0.25 weight.
- Other pending items stay unchanged; critical FAILs on O07/LEDGER and O08/AMOUNT persist.

Any update after publishing a run requires a **new result version / re-evaluation run or transaction-audited trail**; never overwrite and erase prior point-in-time outcomes.

### 15.3. Exercise 3 — Only 40% Coverage

`96%=1920/(1920+80)=1920/2000` is the pass rate **among evaluated checks**.

\[
\mathrm{Coverage}=2000/5000=40\%.
\]

\[
\mathrm{ConfirmedPassOnExpected}=1920/5000=38.4\%.
\]

\[
\mathrm{UpperLogicalBound}=(1920+3000)/5000=98.4\%.
\]

If all pending checks become PASS/FAIL with fixed expecteds and rules, the final range is **[38.4%, 98.4%]**. You cannot certify "96% good data quality"; missing are rule/score models, critical failures, snapshot, source, cutoff, evidence, review statuses, and the 3,000 unresolved evaluations.

An appropriate notice:

> "The current PASS rate among evaluated checks is 96% (1,920/2,000). The system has evaluated 40% of expected cases (2,000/5,000); 3,000 cases remain unresolved. This is a provisional result and does not certify dataset-wide quality. Remaining evaluations, critical defect checks, evidence, and snapshot finalization are required prior to release."

### 15.4. Exercise 4 — SQL, Java, and Preflight

- PostgreSQL query in Section 7.1 returns **3 rows** for the three rules, expected **30**, evaluated **24**, missing finals **3**, critical FAILs **2**; score **87.61%**, coverage **81.50%**.
- Removing O09 from `input_status` while keeping it in expected preserves missing pairs. O09's CUSTOMER `FAIL` turns into **missing** ⇒ customer evaluated drops from 9 to 8, evaluated pass jumps to 100%, **yet coverage drops to 80%**. This illustrates the hazard of "scores rising because bad outcomes vanished."
- Dropping O10 from expected without real source changes is an **unauthorized denominator manipulation** and cannot be reported as improved quality.
- Java and SQL share models, expecteds, and logic, yielding matching rounded scores, coverage, and bounds.
- Weights `0.50+0.35+0.25=1.10` ⇒ Java rejects the catalog.
- Two final results on the same key must raise duplicate/conflict errors. `MAX(outcome)` depends on string/enum sort order and has no DQ validity.
- A rule with `E=0` has no pass rate; never re-weight remaining rules to auto-emit an official score.
- FAIL lacking `evidenceRef` is rejected by this Java example's policy; production must resolve evidence in the registry or hold.

### 15.5. Exercise 5 — Evidence and Remediation

For O07/LEDGER, store at minimum: `rule_id/rule_version`, logical order ID, input and ledger snapshots, compared amounts/currencies, tolerance, reason code, event/cutoff timestamps, evidence ref/trace, owner, and checked time. For sensitive financial records, restrict evidence drill-down via ACLs.

For O08's negative amount, never overwrite to 0 just to pass; verify event type, source documents, refunds/corrections, and sign logic, and apply a provenance-backed fix. For O09, generating a random ID only makes the field **non-null**, without proving it belongs to the real customer or exists in the registry.

`O08/R_LEDGER_MATCH` prior to ledger watermark must be `NOT_EVALUATED/LEDGER_WATERMARK_PENDING`, not PASS. Waivers require approver, expiry, scope, reason, and evidence while keeping the original FAIL. Reason codes describe **the observed symptom**, whereas root causes like "refund mapped as SALE" require authoritative business/source verification.

### 15.6. Exercise 6 — Score Models and Gates

An `R_LEDGER_MATCH` carrying only 10% weight can be **diluted** by 80% format-rule weight; a high score can coexist with dangerous monetary discrepancies. Minimum gates need:

- **Critical rule FAILs** handled by impact, never bypassed by average scores;
- Critical rule coverage, weighted coverage, and manifest-backed source presence;
- Consistency with finalized/watermarked ledger snapshots;
- Complete evidence/reasons and properly scoped waivers/approvals;
- Uniform rule/weight versions and trusted baseline/source mixes.

Rule C applying only to paid orders needs an **independent applicability manifest from business events/contracts**, never derived from PASSing rows. Shifting weights from 0.80/0.10/0.10 to 0.50/0.25/0.25 changes **`score_model_version`**; historical comparisons require re-scoring both periods under one model or declaring non-comparability.

A source with 2/2 PASS is not necessarily more trustworthy than 950/1,000 PASS: sample size, variance, coverage, order complexity, and critical errors may differ. Audit summaries need expected/applicable/evaluated counts, pass/fail, scores, coverage, critical flags, evidence, snapshots, model/rule versions, cutoffs, and owners.

### 15.7. Exercise 7 — Mix Shift and Cohorts

BASE pooled `(810+50)/1000=86%`; CURRENT pooled `(95+540)/1000=63.5%`, a **22.5 percentage-point** drop. Even though DIRECT rose `90→95%` and LEGACY rose `50→60%`, volume shifted from 90% DIRECT / 10% LEGACY to 10% DIRECT / 90% LEGACY.

Holding BASE mix fixed:

\[
S_{\mathrm{CURRENT}\mid w_{\mathrm{BASE}}}
=0.90(0.95)+0.10(0.60)
=91.5\%.
\]

This is a **standardized hypothetical figure**, not CURRENT's actual pooled rate. If 200 more expected LEGACY records remain unevaluated (beyond the 1,000 evaluated), current expected = 1,200 and evaluated coverage = `1000/1200≈83.33%`. Pooled rate **among evaluated** remains `635/1000=63.5%`, whereas confirmed PASS over expected is only `635/1200≈52.92%`; never say "63.5% of all 1,200 expected passed." These numbers assume the 200 records are **additional** expected records disjoint from the 1,000.

Cross-period composite comparisons require **source mix, rule scores, rule/model versions, coverage, and critical failures**; totals can reverse purely from mix shifts without any source degrading.

### 15.8. Exercise 8 — Sample Compliant Publication

Sample notice:

> "For `sales_orders` as of 10:00 UTC on 2026-12-10, score model v1 yields **87.61% over evaluated checks**, with **81.50% weighted evaluation coverage** (24/30 evaluations, 80% unweighted coverage). There are **2 unresolved critical FAILs** and three missing final results for O10. Status is **provisional / BLOCK_CRITICAL_FAILURE**, ineligible for full-dataset quality certification. Authorized reviewers can inspect evidence at `ev-ledger-o07`, `ev-amount-o08`, and `ev-key-o09`. Evaluations must finish, critical defects must be resolved, evidence verified, and gates re-evaluated before release consideration."

An appropriate schema includes `run_id`, `snapshot_id`, `as_of`, `knowledge_cutoff`, `score_model_version`, `rule_versions`, `weights`, `expected_n`, `evaluated_n`, `pass_n`, `fail_n`, `pending_n`, `score`, `coverage`, `logical_bounds`, `critical_fail_n`, `gate_status`, `gate_reasons`, `evidence_refs`, `owner`, and `replay_parent_run`.

## 16. Checklist for Publishing Trustworthy Quality Scores

1. **Lock the target:** Dataset, partition, source, tenant, and logical record grain.
2. **Lock expected population:** From independent manifests/contracts, never results tables alone.
3. **Lock rule applicability:** Which rules apply to whom, which versions, and how `NOT_APPLICABLE` is verified.
4. **Version rules and models:** Rule inventories, weights, severities, dependencies, effective intervals.
5. **Enforce uniqueness:** One final result per `(run,record,rule,version)`; keep attempts/retries separate.
6. **Never conflate statuses:** `PASS`, `FAIL`, `NOT_EVALUATED`, missing results, and `NOT_APPLICABLE` carry distinct meanings.
7. **Compute rule scores with right denominators:** `P/(P+F)` and N/A when zero evaluated.
8. **Compute coverage separately:** `(P+F)/N` per rule, both weighted and unweighted.
9. **Disclose limitations:** Provisional status, unevaluated counts, cutoffs, missing segments, and population scope.
10. **Provide bounds where helpful:** State assumptions behind confirmed-pass lower and optimistic upper bounds; never call them confidence intervals.
11. **Preserve FAIL evidence:** Rule ID/version, reason, evidence ref, source/reference snapshots, tolerances, and owner.
12. **Never let waivers erase original defects:** Keep raw outcomes distinct from approved release exceptions.
13. **Evaluate critical rules independently:** Never let high scores hide financial or identity risks.
14. **Refuse publication on broken models:** Invalid weight sums, empty rules, empty populations, or excessive missingness must emit appropriate non-passing states.
15. **Monitor by segment:** Source, tenant, event type, taxonomy; watch for selection bias and Simpson's paradox.
16. **Track timeliness and pipelines:** Watermarks, expected batches, missing final results, review SLAs, and source presence.
17. **Transparent quality gates:** Separate scores, coverage, evidence completeness, critical severities, publish decisions, and gate reasons.
18. **Protect sensitive data:** Store evidence behind ACLs, checksums/lineage, retention, and access audits.
19. **Compare properly across periods:** Match score models, rule semantics, and populations/taxonomies, or run versioned backcasts.
20. **Reproduce and re-evaluate:** Preserve before/after data and decisions on backfills/corrections; never silently overwrite history.

**Key takeaway:** **A data quality score is trustworthy only when we know how many cases it was computed over, how many remain unchecked, and what evidence supports each failure.** Publishing `87.61%` without mentioning `81.50%` coverage, two critical FAILs, and missing O10 misleads readers. With transparent scoring contracts, expected manifests, denominator-safe SQL/Java, traceable evidence, and independent quality gates, **DATA_QUALITY** turns scoring into an accountable data governance and improvement process rather than cosmetic dashboards.
