# Designing Mandatory Conditions That Override Average Scores

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why a **high composite quality score** is insufficient to authorize using or publishing data if a **mandatory condition** (mandatory gate, hard gate) fails.
2. Distinguish **dimension quality scores**, **weighted composite scores**, **minimum score floors**, **mandatory rules**, **check coverage**, and **release decisions**.
3. Design decision logic cleanly separating **BLOCKED**, **INDETERMINATE/NOT_READY**, **BELOW_SCORE_FLOOR**, and **ELIGIBLE_TO_PUBLISH**; handle evidenced `NOT_APPLICABLE` properly instead of assuming unreturned checks passed.
4. Build a contract for each gate: **measurement unit and scope, denominator, comparator, threshold, severity, effective time, applicability, reference source, evidence, owner, and exception policy**.
5. Apply gates at **field, record, period, dataset, and data product** levels; understand the difference between zero-defect proof on a full census and sample-based error estimation.
6. Practice **PostgreSQL** to compute weighted averages, catch missing/broken score configs, validate expected gate manifests, and compute release decisions with clear precedence.
7. Practice **Java 17+** to build an immutable evaluator over versioned, evidenced assessments where scores can never mask a failing gate.
8. Build monitoring metrics, quarantine workflows, exception handling, re-release procedures, and tests preventing **"pretty scores on dangerous data."**

**Context:** This lesson belongs to the **Quality Scoring** chapter of the **DATA_QUALITY** module. The module evaluates **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than format checks alone. Learners practice data profiling, rule and metric design, anomaly detection, bad-record handling, pipeline monitoring, and quality control in **SQL/Java**. This lesson focuses on **the precedence of mandatory conditions over average scores**, never treating a lone numeric score as a license to use data.

**Core principle:** **Weighted scores summarize overall quality under a scoring model; mandatory gates enforce the minimum non-negotiable requirements for a specific usage purpose.** One critical violation cannot be "compensated" by millions of passing fields.

## 1. Opening Scenario: 98.47/100 Yet Still Blocked

A financial system is preparing to publish snapshot `payments-2026-12-09-v2`. The six quality dimensions score as follows (**illustrative** data):

| Quality Dimension | Score `S_d` (0–100) | Weight `w_d` | Score Contribution |
| --- | ---: | ---: | ---: |
| Completeness | 99.0 | 0.20 | 19.80 |
| Validity | 100.0 | 0.20 | 20.00 |
| Accuracy | 97.0 | 0.20 | 19.40 |
| Consistency | 98.0 | 0.15 | 14.70 |
| Uniqueness | 99.8 | 0.15 | 14.97 |
| Timeliness | 96.0 | 0.10 | 9.60 |
| **Total** |  | **1.00** | **98.47** |

\[
S_{\mathrm{weighted}}=
\sum_{d=1}^{6} w_d S_d
=98.47/100.
\]

Under the payment snapshot distribution policy, two gates apply:

| Mandatory Gate | Threshold | Observed on Snapshot | Verdict |
| --- | --- | --- | --- |
| `PAYMENT_ID_NO_DUPLICATES` | Duplicate transaction keys at defined grain **equal to 0** | **1 unresolved duplicate group** | **FAIL** |
| `LEDGER_BALANCE_RECONCILED` | Currency-normalized variance **equal to 0**, when both sources finalized | Reconciled, variance 0 | PASS |

**The composite score is 98.47, yet the decision must be `BLOCKED_MANDATORY_GATE`.** A single duplicated payment transaction can break reconciliation or double-charge customers; a `99.8` overall uniqueness score **does not waive** a `0`-duplicate requirement on a critical key.

If the ledger reconciliation gate cannot run because the period ledger has not closed yet, the proper verdict is **`INDETERMINATE`/`NOT_READY`**, **not** PASS with `0` variance. When one gate has already FAILed while another is PENDING, the system must **preserve both FAIL and PENDING reasons** while prioritizing **no publication**.

### 1.1. Why Do High Composite Scores Mask Critical Defects?

Because averaging is **compensatory**:

```text
10,000 records, 20 attributes/record
199,999 valid cells, 1 wrong cell
Cell-level overall score = 199,999 / 200,000 = 99.9995%
```

If that single wrong cell is the **beneficiary account number**, having 199,999 other valid cells **does not make the transaction safe**. Composite scores erase information about **where defects sit and what they break**.

**Conversely**, a lower score is not automatically a blanket ban if all gates PASS: an **exploratory** data product whose contract accepts a lower floor with disclosed limitations may be cleared for conditional use. Usage purpose and policy set thresholds; no universal `95` or `99` fits every system.

### 1.2. Four Distinct Questions

| Question | Mechanism That Answers It |
| --- | --- |
| **How good** is the data across scored dimensions? | Dimension scores `S_d`, weights, distributions, and evidence |
| Were any **non-negotiable requirements** violated? | Hard gates with explicit thresholds and scopes |
| Have we **checked enough** to reach a conclusion? | Evidence completeness, expected gate coverage, `PENDING/ERROR` |
| Is the data **cleared for release for this purpose**? | Release policy combining gates + score floor + approvals/conditions |

A solid dashboard never uses one `score=98.47%` tile to answer all four questions.

## 2. Separating Composite Scores, Thresholds, and Mandatory Conditions

| Concept | Unit | Compensatory? | Example |
| --- | --- | --- | --- |
| `dimension_score` | 0–100 per dimension | May aggregate rules within dimension | Completeness 99% |
| `weighted_composite_score` | 0–100 over dimensions and weights | **Yes**; which is why gates are needed | 98.47/100 |
| `score_floor` | Minimum policy score | Not a specific data gate, yet acts as a release condition | Must be ≥95/100 |
| `mandatory_rule` | PASS/FAIL/INDETERMINATE + evidence | **No**; FAIL cannot be offset by score | `duplicate_group_count = 0` |
| `evaluation_coverage` | Share of expected checks resolved | Missing checks cannot be assumed PASS | 9/10 gates measured |
| `release_decision` | Data product control state | **Ordered logical combination** | BLOCKED / NOT_READY / ELIGIBLE |

A single dimension like uniqueness may contain both:

- **Soft indicator:** Duplicate rate across the dataset to track trends and prioritize fixes.
- **Hard constraint:** "Zero confirmed `transaction_id`s with two active postings at business grain in the accounting snapshot."

Both mechanisms have **different scopes, meanings, denominators, and consequences**, even though both relate to "uniqueness."

### 2.1. Scoring Is a Summary; Hard Gates Are Constraints

\[
S=\sum_d w_dS_d,\qquad w_d\ge0,\quad \sum_d w_d=1.
\]

Gate `g`:

\[
g(\text{snapshot},\text{policy},\text{as-of})
\in \{\mathrm{PASS},\mathrm{FAIL},
\mathrm{INDETERMINATE},\mathrm{NOT\_APPLICABLE}\}.
\]

A minimal release policy:

\[
\mathrm{Eligible} \iff
(\text{snapshot/rules/evidence finalized})
\land(\forall g\in G_{\mathrm{applicable}},\,g=\mathrm{PASS})
\land(S\ge S_{\min})
\land(\text{required approvals met}).
\]

**Important:** `G_{\mathrm{applicable}}` must come from an **effective expected-gate catalog**. Never build it from "gates that returned result rows," or a timed-out or unconfigured gate will **vanish from the denominator**.

### 2.2. Score Must Never Serve as Evidence for a Gate

Wrong:

```text
if composite_score >= 95:
    publish()
else:
    investigate()
```

Sound logic:

```text
assure source manifest and expected gates are final
evaluate mandatory rules with evidence
if any mandatory rule FAIL:
    block and explain
else if any required evaluation missing/unknown:
    not_ready and explain
else if composite score invalid or missing:
    not_ready and explain
else if score below approved floor:
    below_score_floor
else if approval/process checks missing:
    not_ready
else:
    eligible_for_publication (not yet published)
```

`ELIGIBLE_FOR_PUBLICATION` only means **technically eligible** under the checks; actual publication may require separate transactions, sign-offs, and entitlements.

## 3. Before Writing Gates: Identify the Data Product and Risk Unit

Mandatory gates must tie to **usage purpose**, not generic column names. Examples:

| Data Product | Grain | Priority Risk | Example Gate |
| --- | --- | --- | --- |
| Payment ledger | One active financial posting | Wrong charges, ledger imbalance | `NO_DUPLICATE_POSTINGS`, ledger reconciliation |
| Marketing directory | One permitted contact | Wrong recipients, privacy breach | `CONSENT_PRESENT`, zero opted-out contacts |
| Experiment report | One measurement event | Biased comparisons | `GROUP_ASSIGNMENT_VALID`, complete experiment frame |
| Real-time ops data | Windowed events | Stale data driving bad actions | `FRESHNESS_WITHIN_SLA`, zero missing windows |
| Account summary table | One account as of cutoff | Wrong balances, broken joins | `REFERENTIAL_INTEGRITY`, `BALANCE_RECONCILED` |
| ML training features | One feature row at event/as-of | Leakage and drift | `NO_FUTURE_FEATURES`, reproducible snapshot |

**Data usable for high-level analytics may still be unsafe for settlement.** Track `data_product_id`, `purpose`, `consumer/risk_tier`, and `policy_version`. No "global quality score" fits every usage decision.

### 3.1. Distinguishing Application Levels

| Level | Checked Unit | Illustration |
| --- | --- | --- |
| Field | One field of one record version | `account_id IS NOT NULL` |
| Record | One business record | `quantity × price - discount = amount` |
| Key group | One business key in namespace | At most one active row per transaction ID |
| Batch/partition | One batch and period | Input vs output count reconciliation |
| Dataset snapshot | Fixed dataset at cutoff | All required periods arrived, all gates PASS |
| Data product/release | Published version | All dependency snapshots pass, approvals complete |

If **10 failing records** are detected and isolated cleanly, you may **publish the remaining valid subset** if contracts allow, preserving per-region lineage and **never dropping bad records from the global denominator**. For monetary total reconciliations, a single defective record can block **the entire batch**.

### 3.2. Grain and Namespace Are Minimal Prerequisites

"Duplicate count = 0" is meaningless unless you specify:

- Is `transaction_id` unique **per merchant**, **per tenant**, **per source system**, or company-wide?
- Do `retries` create new transactions?
- Does `status=REVERSED` count toward active transactions?
- Are two updates for the same `transaction_id` over time **valid history** or duplicates?
- Was the check run over the full snapshot or only 10,000 successfully loaded rows?

Wrong grain causes floods of false FAILs or lets real duplicates slip through. Hard rules **must be defined far more precisely** than a metric label.

## 4. Common Categories of Mandatory Conditions

Not every `DATA_QUALITY` metric should become a hard gate. Choose gates based on **harm upon failure** and rule verifiability.

| Category | Illustrative Gate | Observation & Scope | Risk of Relying Only on Averages |
| --- | --- | --- | --- |
| Critical completeness | `CRITICAL_ACCOUNT_ID_NON_NULL` | `null_count=0` on mandatory payment rows | A payment without a destination account |
| Validity | `APPROVED_CURRENCY_CODES` | Currency codes outside valid catalog =0 | Unrecognized monetary unit |
| Accuracy | `SOURCE_AMOUNT_RECONCILED` | Variance vs authoritative source within tolerance | Wrong amounts even if 99% of fields match |
| Consistency | `DEBIT_CREDIT_BALANCED` | Every batch has balance delta =0 in minor units | Ledger out of balance |
| Uniqueness | `POSTING_KEY_UNIQUE` | Active duplicate posting key groups =0 | Double-counting transactions |
| Timeliness | `NO_MISSING_CRITICAL_PERIOD` | Expected periods finalized before deadline | Reporting over incomplete periods |
| Referential | `ALL_ACTIVE_FK_RESOLVED` | Orphan FKs in reconciled scope =0 | Joins silently drop transactions |
| Source/evidence | `REQUIRED_SOURCE_FINALIZED` | Manifest and authoritative period sources closed | Evaluating an incomplete dataset |
| Security/semantics | `CONSENT_ENFORCED` | Zero prohibited records in output | Data leak or unauthorized processing |
| Process | `APPROVED_POLICY_VERSION` | Active, unrevoked policy and owner | Auto-PASSing using outdated rules |

**Special note on authoritative sources:** If the ledger source is unready, never replace `NULL` with `0` and claim zero variance. The outcome is **`REFERENCE_NOT_READY`**, an indeterminate state.

### 4.1. Absolute Gates vs Rate-Based Gates

Absolute examples:

```text
G1: active_duplicate_posting_groups = 0
G2: ledger_balance_delta_minor = 0
G3: mandatory_fraud_hold_rows_published = 0
```

Rate-based examples:

```text
G4: verified_customer_contact_coverage >= 99.9%
G5: critical_partition_arrived_within_sla >= 100%
```

Rate-based gates are still **hard gates** when policy forbids publishing below the threshold. Always specify:

- **Denominator:** All eligible objects or only evaluated ones?
- **Certainty:** Full-census count or sample estimate?
- **Exact comparison:** `>=99.9` vs `>99.9`; is any rounding allowed before comparison?
- **Unit:** Percentage, `[0,1]` fraction, count, or currency minor units?
- **Empty set handling:** Valid `expected=0`, unarrived source, or unknown denominator?

Never mix `0.999` and `99.9` without explicit unit definitions.

### 4.2. "Zero Defects" in a Sample Does Not Equal "Zero Defects" Population-Wide

Checking a random sample of 100 records and finding zero duplicates **does not prove** `duplicate_count_total=0`. An absolute gate requiring **zero duplicates across the snapshot** must be backed by **full-coverage** checks, grain-aligned constraints/registries, or equivalent verification mechanisms.

Samples are great for **risk monitoring and diagnostics**; using a statistical threshold as a hard gate requires explicit contracts for **estimation, uncertainty intervals, confidence levels, missing-sample handling, and risk acceptance**. Never silently downgrade "0 defects" to "0 defects seen in sample."

## 5. State System: FAIL, Unknown, and Not Applicable

One of the deadliest bugs is supporting only a boolean:

```text
pass = true / false
```

In practice, distinguish at least:

| Check Outcome | Condition | Decision Impact |
| --- | --- | --- |
| `PASS` | Ran under right rule/scope, full evidence, meets threshold | Satisfies that gate |
| `FAIL` | Ran and evidence proves threshold violation | **Blocks publication** for mandatory gates |
| `NOT_EVALUATED` | Not yet run / no result yet | **Indeterminate** |
| `EVALUATION_ERROR` | SQL/Java job failed; no trustworthy outcome | **Indeterminate** |
| `REFERENCE_NOT_READY` | Manifest or reference source missing | **Indeterminate** |
| `INCOMPLETE_EVIDENCE` | Result exists, yet coverage/source refs insufficient | **Indeterminate** |
| `NOT_APPLICABLE` | Proven outside scope with reason/version | Excluded from applicable set; audited |
| `CONFLICTING_RESULTS` | Valid attempts/revisions disagree | **Indeterminate**, blocks release |

**`NOT_APPLICABLE` does not mean "no failing rows seen" or "failed to run."** It is a justified **applicability scope** decision—for example, a cash-on-delivery check does not apply to a data product contractually verified to contain only bank transfers.

### 5.1. Precedence Order for Release Decisions

A clear policy follows this precedence:

1. **At least one mandatory gate `FAIL`:** `BLOCKED_MANDATORY`; still publish all unevaluated gates so operators see every issue.
2. **No FAIL, yet any mandatory gate is unevaluated, errored, lacks evidence, or lacks valid scope:** `INDETERMINATE`.
3. **Gates PASS, yet run/snapshot/manifest/policy is unfinalized or score config broken:** `INDETERMINATE`.
4. **All applicable gates PASS and config valid, yet score is below floor:** `BELOW_SCORE_FLOOR` per policy, distinct from a gate failure.
5. **All criteria met and required approvals complete:** `ELIGIBLE_TO_PUBLISH`.
6. **Actual publishing** transitions to `PUBLISHED` via a separate controlled step, never automatically inside the scoring function.

**Prioritizing FAIL before UNKNOWN** ensures known blockers stop release while preserving `INDETERMINATE` flags. Conversely, `PENDING` **must never be treated as PASS** just because `score` is high.

### 5.2. Illustrative Decision Table

| Mandatory Gates in Scope | Score | Snapshot / Policy | Verdict |
| --- | --- | --- | --- |
| All PASS | 98.47 ≥ 95 | Finalized | `ELIGIBLE_TO_PUBLISH` |
| One FAIL, others PASS | 98.47 | Finalized | `BLOCKED_MANDATORY` |
| One FAIL and one `EVALUATION_ERROR` | 98.47 | Finalized | `BLOCKED_MANDATORY` **and** record pending/error |
| No FAIL, one `NOT_EVALUATED` | 99.90 | Finalized | `INDETERMINATE` |
| No FAIL, one evidenced `NOT_APPLICABLE`, remaining applicable PASS | 98.47 | Finalized | May be `ELIGIBLE_TO_PUBLISH` |
| No FAIL, one `NOT_APPLICABLE` without scope proof | 98.47 | Finalized | `INDETERMINATE` |
| All PASS | 93.00 below floor 95 | Finalized | `BELOW_SCORE_FLOOR` |
| All PASS | Uncomputable | Finalized | `INDETERMINATE` |
| All PASS | 99.00 | Snapshot `RUNNING` | `INDETERMINATE` |

**Never use `COALESCE(failed_count,0)` to turn missing results into zero errors.** Always distinguish **a measured 0 over full scope** from **no measurement**.

## 6. Designing Mandatory Gate Contracts

An operational gate contract must specify:

| Attribute | Question Answered | Example |
| --- | --- | --- |
| `gate_id` / `rule_id` | Which condition? | `DQ.PAYMENT.NO_DUPLICATE_POSTINGS` |
| `rule_version` | Which check logic version? | `2.1.0` |
| `policy_version` | Which release policy applies? | `FINANCE_RELEASE_V4` |
| `scope` / `entity_grain` | Where and at what grain? | `ledger_snapshot`, active posting key |
| `applies_when` | When must the gate run? | Finance postings with `state=ACTIVE` |
| `metric_definition` | What value is measured? | Count of posting key **groups** with >1 active row |
| `denominator` | What population (if rate-based)? | All active postings in manifest |
| `comparison` / `threshold` | Operator and limit? | `EQ 0`, unit group count |
| `evaluation_mode` | Full census, constraint, or sample? | Full snapshot, not sample |
| `evidence_requirement` | What proof is required? | Snapshot IDs, duplicate key refs, SQL version |
| `dependencies` | Which sources must be finalized? | Ledger, accounting cutoff, currency mapping |
| `valid_from` / `as_of` | When are rule and data effective? | `[start,end)` and cutoff |
| `severity` / `risk_owner` | Who owns a FAIL? | P0, finance data owner |
| `exception_policy` | Are any waivers allowed? | No waivers, or time-bounded approved waiver |
| `remediation` | How does the system respond? | Block, quarantine, replay with new snapshot |

**Illustrative** configuration (not a mandatory schema for a specific library):

```yaml
policy_id: FINANCE_PAYMENT_RELEASE
policy_version: "4.0.0"
data_product: payment_ledger
snapshot_state_required: FINALIZED
manifest_state_required: FINALIZED
score:
  scale: PERCENT_0_TO_100
  minimum_weighted_score: "95.00"
  required_dimensions:
    completeness: "0.20"
    validity: "0.20"
    accuracy: "0.20"
    consistency: "0.15"
    uniqueness: "0.15"
    timeliness: "0.10"
mandatory_gates:
  - gate_id: DQ.PAYMENT.NO_DUPLICATE_POSTINGS
    rule_version: "2.1.0"
    scope: ACTIVE_POSTINGS_PER_LEDGER_SNAPSHOT
    evaluation_mode: FULL_CENSUS
    metric: duplicate_group_count
    comparator: EQ
    threshold: "0"
    unit: GROUP_COUNT
    on_missing_evidence: INDETERMINATE
    waiver_allowed: false
  - gate_id: DQ.PAYMENT.LEDGER_BALANCE_RECONCILED
    rule_version: "1.4.0"
    scope: FINALIZED_LEDGER_BY_CURRENCY
    evaluation_mode: FULL_CENSUS
    metric: absolute_balance_delta_minor
    comparator: EQ
    threshold: "0"
    unit: MINOR_CURRENCY_UNITS
    on_reference_not_ready: INDETERMINATE
    waiver_allowed: false
```

**Never invent fallbacks:** If the ledger has not closed, policy forbids "running anyway on incomplete sources and PASSing." If a source/currency pair lacks control mappings, return `REFERENCE_NOT_READY` and escalate rather than silently using defaults.

### 6.1. Comparators Must Be Exact at Boundaries

| Comparator | Meaning | Example |
| --- | --- | --- |
| `EQ` | Exactly equal (or within defined tolerance) | `duplicate_group_count = 0` |
| `LE` | Less than or equal to | `late_recovered_count ≤ 5` if permitted by policy |
| `LT` | Strictly less than | `orphan_rate < 0.001` |
| `GE` | Greater than or equal to | `critical_completeness ≥ 0.999` |
| `GT` | Strictly greater than | Rarely used for quality floors |
| `IN` | Within approved catalog | State/country mapping |
| `ALL` | Every element in set passes | Zero missing mandatory periods |

**Never round metrics before comparing against thresholds**, unless policy explicitly defines rounding rules. For example, `99.8996%` **does not** meet `99.9%` even if the UI displays `99.90%`.

### 6.2. Tolerance Semantics

Reconciliation gate:

```text
ABS(sum_ledger_minor - sum_payments_minor) <= tolerance_minor
```

When tolerance is 0, agree on **currency, minor unit, rounding, and period**. Across multiple currencies, **never add VND and EUR into one total** and compare against 0. If every currency must balance, check **ALL currency partitions** or evaluate `violating_currency_count EQ 0`.

Likewise, a rate threshold like `0.001` is a **fraction** (0.1%), not 0.001%. Store `unit='FRACTION'` and convert explicitly at the presentation layer.

## 7. Configuring and Governing the Expected Gate Catalog

A critical design bug:

```text
required_gates = SELECT * FROM gate_results WHERE run_id = ...
```

If the `NO_DUPLICATE_POSTINGS` gate job times out, `gate_results` has no row for it; aggregating remaining rows can report **"100% of gates PASSed"** even though the single most important gate never ran.

**Maintain an independent expected manifest**:

```text
Approved policy
    -> resolve applicability for data product and snapshot
    -> expected_gates manifest (with gate_id, version, scope)
    -> execute each required gate
    -> join expected -> actual (LEFT JOIN)
    -> any missing outcome = INDETERMINATE
```

### 7.1. Applicability Must Be Decided With Evidence

For example, `CASH_SETTLEMENT_PROOF_PRESENT`:

- **APPLIES:** Snapshot contains eligible cash transactions.
- **NOT_APPLICABLE:** Data product contract proves bank-transfer-only transactions; requires evidence and scope/version.
- **UNKNOWN_APPLICABILITY:** Cannot determine payment method because the field is missing or the source is unfinalized.

**`UNKNOWN_APPLICABILITY` must never become `NOT_APPLICABLE`.** When verification lacks source data, never silently drop the gate from expected checks.

### 7.2. Dependent Gates

A reconciliation gate may only run accurately once prerequisites pass:

```mermaid
flowchart TD
    A["Valid source manifest + policy"] --> B{"Snapshot FINALIZED?"}
    B -->|"No"| P["INDETERMINATE / NOT_READY"]
    B -->|"Yes"| C["Check grain + record identities"]
    C --> D["Check required reference availability"]
    D --> E["Duplicate / orphan / balance / timeliness gates"]
    E --> F["Expected gate manifest LEFT JOIN results"]
    F --> G{"Any gate FAIL?"}
    G -->|"Yes"| H["BLOCKED_MANDATORY + evidence"]
    G -->|"No"| I{"Any gate pending/unknown?"}
    I -->|"Yes"| P
    I -->|"No"| J["Validate dimensions and weighted score"]
    J --> K{"Score meets floor?"}
    K -->|"No"| L["BELOW_SCORE_FLOOR"]
    K -->|"Yes"| M["Approval / purpose-specific checks"]
    M --> N["ELIGIBLE_TO_PUBLISH, not yet PUBLISHED"]
```

This diagram shows **logical precedence for release eligibility**; engines may execute independent rules in parallel and evaluate once, yet must never mark a gate `PASS` when its dependencies failed or are missing. If one gate clearly FAILed while others are pending, overall outcome is **BLOCKED** while logging every `PENDING` check for follow-up.

### 7.3. Policy Change Mechanics

- New gates or thresholds require a new `policy_version`, owner, tests, and effective time.
- Never alter historical policy versions used for past releases.
- `as_of` pins which **snapshot/source reference/policy versions** apply; `evaluated_at` only records when the engine ran.
- When fixing evaluator bugs, produce a new evaluation/run with `supersedes`, keeping old error history and reasons.
- Revoking a gate does not automatically validate past blocked snapshots; business decisions govern restatements.

## 8. Scoring Models Must Never Hide the Denominator

A weighted composite score is meaningful only when **dimension definitions and sources are clear**. With `D` dimensions:

\[
S_{\mathrm{weighted}}=\sum_{d=1}^{D}w_dS_d,
\qquad \sum_d w_d=1,\ w_d\ge0,\ 0\le S_d\le100.
\]

**Never renormalize over whichever dimensions happen to have results** when policy requires all six. Example:

```text
Expected dimensions: 6
Observed dimensions: 5
Missing: accuracy (weight=0.20)
```

Summing five dimensions and dividing by 0.80 produces a flattering score while **accuracy vanished**. Under a six-dimension policy, the correct outcome is **`INDETERMINATE_SCORE`**, not a publishable weighted score.

### 8.1. Even a Single Dimension Needs Its Denominator

For example, table completeness:

\[
\mathrm{Completeness}
=\frac{\text{eligible mandatory field checks satisfied}}
{\text{eligible mandatory field checks expected}}\times100.
\]

If measuring `account_id`, this simplifies to `non_null_eligible_rows / expected_eligible_rows`. Across multiple fields, define **mandatory-field rules and field weights** rather than treating every non-null cell equally.

A score of `S_d=99` computed over only **50% of successfully ingested records** does not prove dataset-wide quality. Enforce separate gates for **manifest/source coverage** and measurement coverage.

### 8.2. Do Not Mix Estimates and Full Censuses Carelessly

| Metric | Method | Meaning |
| --- | --- | --- |
| `duplicate_group_count=1` | FULL_CENSUS at grain and snapshot | At least one verified duplicate group exists |
| `accuracy_sample_fail_rate=1%` | SRS 200 cases | Estimate over the sampled frame and rule |
| `timely_period_pct=98%` | Expected vs completed periods | Share of scheduled periods met |
| `consistency_score=98` | Aggregate of checks | Requires explicit grain/denominator and rules |

If a hard gate requires `accuracy_true_fail_rate < 0.1%` while accuracy is sample-measured, simply comparing `sample_rate=0.05%` to PASS is insufficient. A design might require the **upper confidence bound** from the proper sampling design to sit below threshold, returning `INDETERMINATE` if sample size is too small. Confidence levels and sampling designs must be owner-approved, never ad hoc.

### 8.3. Record-Level vs Dataset-Level Gate Relationships

Suppose 100,000 records exist:

```text
99,999 records pass all mandatory checks.
1 record misses beneficiary_account_id.
```

If policy says **the full snapshot must have zero payments missing beneficiary accounts**, dataset gate `invalid_critical_record_count=0` FAILs. If the product allows publishing **only valid records**, quarantine the bad record and emit a **new output snapshot** accompanied by:

- `expected_records=100000`;
- `published_records=99999`;
- `quarantined_records=1`;
- `exclusion_policy_id` and reason;
- monetary reconciliation, period completeness, and downstream impact;
- manifest/lineage of quarantined records.

**Never re-run the same gate on the 99,999 records and hide the dropped record** if full-set completeness is another mandatory requirement. Partial/valid-subset publication requires its own **partition and coverage policy**.

## 9. Exception Mechanisms and Approval Accountability

"Mandatory gates" must not turn into a `skip_rule=true` toggle whenever dashboards turn red. Distinguish at least two categories:

| Type | Principle | Example |
| --- | --- | --- |
| **Non-waivable** | Cannot be bypassed within the defined data/purpose scope | Never publish two active postings with the same key in a finalized ledger |
| **Conditionally waivable** | Permitted only when policy allows, with approver, expiry, scope, and compensating controls | Internal dashboard 15 minutes late during planned source maintenance |

A valid waiver must record **`waiver_id`, `gate_id`, scope/source/partition, reason, owner, approver, `valid_from/to`, limits, downstream restrictions, and evidence**. A waiver never rewrites historical `FAIL` to `PASS`; the system may assign a distinct state such as **`RELEASED_WITH_APPROVED_EXCEPTION`** if permitted and controlled by policy.

**Never issue waivers on sensitive or legally mandated data merely to meet KPIs.** For non-waivable gates, operations cannot unilaterally "downgrade severity" in a run. Changing policy requires formal governance and versioning.

### 9.1. Exceptions Differ From NOT_APPLICABLE

- **NOT_APPLICABLE:** The gate *is outside scope* with evidence proving it.
- **WAIVED:** The gate *is within scope* and may have FAILed, yet holds an approved, time-bounded, purpose-limited exception.
- **PASS:** The gate applies, was checked, and passed.

Never lump all three into `status='OK'`—that erases risk history and breaks audits.

## 10. Evidence for Each Gate and the Final Decision

An individual check result should reveal **which gate, when, on what data, under which rule, with what coverage, and why it PASSed/FAILed**:

```json
{
  "run_id": "dq-payment-release-20261210-v1",
  "data_product_id": "payment_ledger",
  "dataset_snapshot_id": "payments-20261209-v2",
  "policy_version": "FINANCE_RELEASE_V4",
  "gate_id": "DQ.PAYMENT.NO_DUPLICATE_POSTINGS",
  "rule_version": "2.1.0",
  "scope": "ACTIVE_POSTINGS",
  "grain": "tenant_id + ledger_id + posting_id",
  "evaluation_mode": "FULL_CENSUS",
  "metric_name": "duplicate_group_count",
  "metric_unit": "GROUP_COUNT",
  "comparator": "EQ",
  "threshold": "0",
  "observed_value": "1",
  "expected_scanned_records": 100000,
  "actual_scanned_records": 100000,
  "outcome": "FAIL",
  "reason_code": "DUPLICATE_ACTIVE_POSTING_KEY",
  "evidence_ref": "restricted:payment-duplicate-groups-run-v1",
  "source_manifest_id": "payments-manifest-20261209-final",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:02:00Z",
  "evaluator_build": "approved-sql-build-v3"
}
```

**Timestamp note:** `as_of` fixes eligible source/policy versions; `evaluated_at` is merely when the engine ran. If late events arrive after cutoff, never use them to silently alter the earlier cutoff's results—create a new run/revision.

### 10.1. Decision-Level Evidence

```json
{
  "run_id": "dq-payment-release-20261210-v1",
  "policy_version": "FINANCE_RELEASE_V4",
  "dataset_snapshot_id": "payments-20261209-v2",
  "weighted_score": "98.47",
  "score_floor": "95.00",
  "expected_mandatory_gates": 2,
  "evaluated_applicable_gates": 2,
  "passed_gates": 1,
  "failed_gates": 1,
  "indeterminate_gates": 0,
  "not_applicable_gates": 0,
  "decision": "BLOCKED_MANDATORY",
  "blocking_rule_ids": [
    "DQ.PAYMENT.NO_DUPLICATE_POSTINGS"
  ],
  "evidence_refs": [
    "restricted:payment-duplicate-groups-run-v1",
    "restricted:reconciliation-proof-run-v1"
  ],
  "reason_code": "MANDATORY_GATE_FAILURE",
  "publication_allowed": false,
  "owner": "finance-data-steward"
}
```

**Do not treat `failed_gates=1` alone as sufficient evidence.** Preserve **gate ID, threshold, observed value, scope, reference source, and links to bad records** with proper access control, retention, and edit history. A vague "data quality below target" alert lacks actionable facts.

### 10.2. When the Outcome Is INDETERMINATE

For instance, `LEDGER_BALANCE_RECONCILED` cannot compute because the ledger is not finalized:

```json
{
  "gate_id": "DQ.PAYMENT.LEDGER_BALANCE_RECONCILED",
  "outcome": "REFERENCE_NOT_READY",
  "observed_value": null,
  "reference_snapshot_id": null,
  "reason_code": "LEDGER_SOURCE_NOT_FINALIZED",
  "publication_allowed": false
}
```

**`observed_value=null` must never default to `0`.** Once the ledger is ready, record a new evaluation bound to the proper reference snapshot. For rules relying on effective-dated catalogs, persist `valid_from/to` and `recorded_from/to` or snapshots/manifests sufficient to reconstruct state at cutoff.

### 10.3. Rules for Aggregating Reasons and Evidence

A single run can simultaneously produce:

```text
FAIL gate A (1 duplicate group)
PASS gate B (ledger balanced)
REFERENCE_NOT_READY gate C (tax reference)
WARN score freshness 88/100
```

The overall decision is **`BLOCKED_MANDATORY`**, while returning **all three gate reasons plus the score warning**. Never "stop checking the rest" and let unrun gates look like PASS. A system may **fail-fast on publication** while continuing to mark `NOT_EVALUATED` and scheduling remaining checks.

## 11. PostgreSQL: Schema for Policies, Scores, and Expected Gates

SQL snippets use **PostgreSQL** and illustrate a **run-immutable** design. Run only in test environments; production requires access control, transaction/outbox patterns, partitioning, policy-version validation, and retention policies. The design intentionally **separates the expected gate catalog from actual gate measurements**.

```sql
CREATE TABLE dq_release_runs (
    run_id                TEXT PRIMARY KEY,
    data_product_id       TEXT NOT NULL,
    dataset_snapshot_id   TEXT NOT NULL,
    policy_version        TEXT NOT NULL,
    run_state             TEXT NOT NULL,
    source_manifest_state TEXT NOT NULL,
    gate_manifest_state   TEXT NOT NULL,
    policy_state          TEXT NOT NULL,
    score_floor_pct       NUMERIC(6,3) NOT NULL
        CHECK (score_floor_pct BETWEEN 0 AND 100),
    as_of                 TIMESTAMPTZ NOT NULL,
    evaluated_at          TIMESTAMPTZ
);

CREATE TABLE dq_policy_dimension_weights (
    policy_version   TEXT NOT NULL,
    dimension_code   TEXT NOT NULL,
    weight           NUMERIC(10,8) NOT NULL
        CHECK (weight >= 0 AND weight <= 1),
    PRIMARY KEY (policy_version, dimension_code)
);

CREATE TABLE dq_run_dimension_scores (
    run_id           TEXT NOT NULL REFERENCES dq_release_runs(run_id),
    dimension_code   TEXT NOT NULL,
    score_pct        NUMERIC(8,4) NOT NULL
        CHECK (score_pct BETWEEN 0 AND 100),
    evaluated_units  BIGINT NOT NULL CHECK (evaluated_units >= 0),
    expected_units   BIGINT NOT NULL CHECK (expected_units >= 0),
    evidence_ref     TEXT NOT NULL,
    score_rule_version TEXT NOT NULL,
    PRIMARY KEY (run_id, dimension_code)
);

CREATE TABLE dq_run_expected_gates (
    run_id           TEXT NOT NULL REFERENCES dq_release_runs(run_id),
    gate_id          TEXT NOT NULL,
    gate_rule_version TEXT NOT NULL,
    applicability_state TEXT NOT NULL,
    applicability_evidence_ref TEXT,
    required         BOOLEAN NOT NULL DEFAULT TRUE,
    metric_name      TEXT NOT NULL,
    metric_unit      TEXT NOT NULL,
    comparator       TEXT NOT NULL
        CHECK (comparator IN ('EQ', 'LE', 'LT', 'GE', 'GT')),
    threshold_value  NUMERIC(24,8) NOT NULL,
    expected_scanned_n BIGINT NOT NULL
        CHECK (expected_scanned_n >= 0),
    PRIMARY KEY (run_id, gate_id)
);

CREATE TABLE dq_run_gate_measurements (
    run_id           TEXT NOT NULL,
    gate_id          TEXT NOT NULL,
    gate_rule_version TEXT NOT NULL,
    evaluation_state TEXT NOT NULL,
    observed_value   NUMERIC(24,8),
    metric_unit      TEXT,
    scanned_n        BIGINT CHECK (scanned_n >= 0),
    evidence_ref     TEXT,
    evaluated_at     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, gate_id),
    FOREIGN KEY (run_id, gate_id)
        REFERENCES dq_run_expected_gates(run_id, gate_id)
);
```

**Model explanation:**

- `dq_release_runs` locks **data product, snapshot, policy version, and cutoff**. `run_state='FINALIZED'` only means computations finalized—**not** that data was released.
- `dq_policy_dimension_weights` holds **approved** configs, never derived from existing scores. Weights must sum to `1` across at least one dimension; this schema does not enforce the cross-row sum directly.
- `dq_run_dimension_scores` stores each 0–100 score, evaluated units, and `expected_units`. Queries reject scores lacking coverage/evidence.
- `dq_run_expected_gates` is the **manifest applying policy onto the snapshot scope**. Even `NOT_APPLICABLE` gates appear here with `applicability_evidence_ref`.
- `dq_run_gate_measurements` records actual measurements when present; **no row** means missing evaluation, not PASS. `metric_unit`, rule version, and `scanned_n` are verified against the manifest.
- `required=false` supports advisory/warning checks. **Never flip a mandatory gate to optional within the same run** to bypass a FAIL.

**Implementation limits:** Stronger protection requires a signed/approved base policy table, foreign keys enforcing valid `policy_version`, hash/snapshot verification of `gate_manifest`, and scope/reference constraints. If someone can alter the manifest prior to scoring, even correct SQL can be bypassed by deleting a gate. **Access governance and versioned policies are security requirements**, not just scoring syntax.

### 11.1. Illustrative Data: Score 98.47 and One Failing Gate

```sql
INSERT INTO dq_release_runs (
    run_id, data_product_id, dataset_snapshot_id,
    policy_version, run_state,
    source_manifest_state, gate_manifest_state, policy_state,
    score_floor_pct, as_of, evaluated_at
) VALUES (
    'payment-release-run-v1',
    'payment_ledger',
    'payments-20261209-v2',
    'FINANCE_RELEASE_V4',
    'FINALIZED', 'FINALIZED', 'FINALIZED', 'APPROVED',
    95.00,
    TIMESTAMPTZ '2026-12-10 12:00:00+07',
    TIMESTAMPTZ '2026-12-10 12:02:00+07'
);

INSERT INTO dq_policy_dimension_weights (
    policy_version, dimension_code, weight
) VALUES
('FINANCE_RELEASE_V4','completeness',0.20),
('FINANCE_RELEASE_V4','validity',0.20),
('FINANCE_RELEASE_V4','accuracy',0.20),
('FINANCE_RELEASE_V4','consistency',0.15),
('FINANCE_RELEASE_V4','uniqueness',0.15),
('FINANCE_RELEASE_V4','timeliness',0.10);

INSERT INTO dq_run_dimension_scores (
    run_id, dimension_code, score_pct,
    evaluated_units, expected_units, evidence_ref,
    score_rule_version
) VALUES
('payment-release-run-v1','completeness',99.0,100000,100000,
 'restricted:completeness-v1','c-v3'),
('payment-release-run-v1','validity',100.0,100000,100000,
 'restricted:validity-v1','v-v2'),
('payment-release-run-v1','accuracy',97.0,100000,100000,
 'restricted:accuracy-v1','a-v1'),
('payment-release-run-v1','consistency',98.0,100000,100000,
 'restricted:consistency-v1','co-v2'),
('payment-release-run-v1','uniqueness',99.8,100000,100000,
 'restricted:uniqueness-v1','u-v4'),
('payment-release-run-v1','timeliness',96.0,100000,100000,
 'restricted:timeliness-v1','t-v3');

INSERT INTO dq_run_expected_gates (
    run_id, gate_id, gate_rule_version, applicability_state,
    applicability_evidence_ref, required, metric_name, metric_unit,
    comparator, threshold_value, expected_scanned_n
) VALUES
('payment-release-run-v1','NO_DUPLICATE_POSTINGS','2.1.0',
 'APPLIES','restricted:scope-active-postings',true,
 'duplicate_group_count','GROUP_COUNT','EQ',0,100000),
('payment-release-run-v1','LEDGER_BALANCED','1.4.0',
 'APPLIES','restricted:scope-ledger',true,
 'absolute_balance_delta_minor','MINOR_UNITS','EQ',0,100000);

INSERT INTO dq_run_gate_measurements (
    run_id, gate_id, gate_rule_version, evaluation_state,
    observed_value, metric_unit, scanned_n,
    evidence_ref, evaluated_at
) VALUES
('payment-release-run-v1','NO_DUPLICATE_POSTINGS','2.1.0',
 'MEASURED',1,'GROUP_COUNT',100000,
 'restricted:duplicate-groups-v1',
 TIMESTAMPTZ '2026-12-10 12:01:00+07'),
('payment-release-run-v1','LEDGER_BALANCED','1.4.0',
 'MEASURED',0,'MINOR_UNITS',100000,
 'restricted:ledger-reconciliation-v1',
 TIMESTAMPTZ '2026-12-10 12:01:30+07');
```

This example **does not** provide the raw SQL proving 99.0 or counting 1 duplicate group—they are supplied as **measured inputs with evidence refs**. Production evaluators must persist **both results and traceable proof** with raw reconciliation workflows. `evaluated_units=100000` across every dimension here does not mean all dimensions share the same physical unit in general; this example uses record-level counts intentionally, whereas real systems require per-dimension metric contracts.

## 12. PostgreSQL: Computing Score and Validating Weight Config

The query starts from **policy-expected dimensions** and `LEFT JOIN`s results so missing dimensions cannot silently drop out.

```sql
WITH target_run AS (
    SELECT *
    FROM dq_release_runs
    WHERE run_id = 'payment-release-run-v1'
),
dimension_checks AS (
    SELECT
        r.run_id,
        p.dimension_code,
        p.weight,
        s.score_pct,
        s.expected_units,
        s.evaluated_units,
        s.evidence_ref,
        CASE
            WHEN s.dimension_code IS NULL THEN 'MISSING_SCORE'
            WHEN s.expected_units <= 0 THEN 'INVALID_DENOMINATOR'
            WHEN s.evaluated_units <> s.expected_units
                THEN 'INCOMPLETE_SCORE_COVERAGE'
            WHEN NULLIF(BTRIM(s.evidence_ref), '') IS NULL
                THEN 'MISSING_SCORE_EVIDENCE'
            ELSE 'READY'
        END AS check_outcome
    FROM target_run AS r
    JOIN dq_policy_dimension_weights AS p
      ON p.policy_version = r.policy_version
    LEFT JOIN dq_run_dimension_scores AS s
      ON s.run_id = r.run_id
     AND s.dimension_code = p.dimension_code
),
summary AS (
    SELECT
        run_id,
        COUNT(*) AS expected_dimension_n,
        COUNT(*) FILTER (
            WHERE check_outcome = 'READY'
        ) AS ready_dimension_n,
        COALESCE(SUM(weight),0) AS total_weight,
        SUM(weight * score_pct) AS raw_weighted_score
    FROM dimension_checks
    GROUP BY run_id
)
SELECT
    expected_dimension_n,
    ready_dimension_n,
    total_weight,
    CASE
        WHEN expected_dimension_n > 0
         AND ready_dimension_n = expected_dimension_n
         AND ABS(total_weight - 1) < 0.00000001
            THEN ROUND(raw_weighted_score, 2)
        ELSE NULL
    END AS publishable_composite_score,
    CASE
        WHEN expected_dimension_n = 0 THEN 'NO_SCORE_POLICY'
        WHEN ABS(total_weight - 1) >= 0.00000001
            THEN 'INVALID_WEIGHT_SUM'
        WHEN ready_dimension_n <> expected_dimension_n
            THEN 'INDETERMINATE_SCORE'
        ELSE 'SCORE_READY'
    END AS score_state
FROM summary;
```

**Expected on sample data:** All six dimensions READY, weight sum `1.00`, `publishable_composite_score=98.47`, and `score_state='SCORE_READY'`.

**Math and SQL notes:**

- `SUM(weight*score_pct)` returns `NULL` if no scores join; the `CASE` blocks publication in that case.
- When `expected_units=0`, the query selects `INVALID_DENOMINATOR` under this example's contract. For legitimately empty datasets, define an explicit source/period status (`NOT_APPLICABLE` or score-specific policy)—**never** turn `0/0` into 100.
- Calculations use `NUMERIC`; rounding occurs only in the display `SELECT`. Threshold comparisons should use **unrounded raw numeric** values unless policy states otherwise.
- If extra dimension scores appear in results without policy weights, this query **excludes them**. Check extra dimensions separately—they may signal a run with mismatched policy/version.
- `score_rule_version` is not yet matched against expected mappings because the demo schema omits that table; production needs a **policy-dimensional rule manifest** to reject scores from wrong evaluator versions.

### 12.1. Detecting Extra Scores Not Permitted by Policy

```sql
SELECT
    s.run_id,
    s.dimension_code,
    s.score_rule_version
FROM dq_run_dimension_scores AS s
JOIN dq_release_runs AS r
  ON r.run_id = s.run_id
LEFT JOIN dq_policy_dimension_weights AS w
  ON w.policy_version = r.policy_version
 AND w.dimension_code = s.dimension_code
WHERE s.run_id = 'payment-release-run-v1'
  AND w.dimension_code IS NULL;
```

This validates **result manifest integrity**, not whether a new dimension should sneak into the score. Adding a dimension requires a **new policy version** with approved weight sums.

## 13. PostgreSQL: Checking Mandatory Gates From Expected Manifest

Most critical rule: **never count PASS only over existing measurement rows**. Start from `dq_run_expected_gates` and `LEFT JOIN` `dq_run_gate_measurements`.

```sql
WITH gate_diagnostics AS (
    SELECT
        g.run_id, g.gate_id,
        g.gate_rule_version, g.required,
        g.applicability_state,
        g.applicability_evidence_ref,
        g.metric_name, g.metric_unit,
        g.comparator, g.threshold_value,
        g.expected_scanned_n,
        m.gate_rule_version AS measured_rule_version,
        m.evaluation_state,
        m.observed_value,
        m.scanned_n,
        m.metric_unit AS measured_unit,
        m.evidence_ref AS measurement_evidence_ref,
        CASE
            WHEN g.applicability_state = 'NOT_APPLICABLE'
             AND NULLIF(BTRIM(g.applicability_evidence_ref),'')
                 IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN g.applicability_state <> 'APPLIES'
                THEN 'INDETERMINATE'
            WHEN NULLIF(BTRIM(g.applicability_evidence_ref),'')
                 IS NULL
                THEN 'INDETERMINATE'
            WHEN m.gate_id IS NULL
                THEN 'INDETERMINATE'
            WHEN m.evaluation_state <> 'MEASURED'
              OR m.evaluation_state IS NULL
                THEN 'INDETERMINATE'
            WHEN m.gate_rule_version <> g.gate_rule_version
              OR m.metric_unit IS DISTINCT FROM g.metric_unit
                THEN 'INDETERMINATE'
            WHEN m.observed_value IS NULL
              OR m.scanned_n IS NULL
              OR g.expected_scanned_n <= 0
              OR m.scanned_n <> g.expected_scanned_n
              OR NULLIF(BTRIM(m.evidence_ref),'') IS NULL
                THEN 'INDETERMINATE'
            WHEN
                (g.comparator='EQ'
                    AND m.observed_value = g.threshold_value)
             OR (g.comparator='LE'
                    AND m.observed_value <= g.threshold_value)
             OR (g.comparator='LT'
                    AND m.observed_value < g.threshold_value)
             OR (g.comparator='GE'
                    AND m.observed_value >= g.threshold_value)
             OR (g.comparator='GT'
                    AND m.observed_value > g.threshold_value)
                THEN 'PASS'
            ELSE 'FAIL'
        END AS derived_outcome
    FROM dq_run_expected_gates AS g
    LEFT JOIN dq_run_gate_measurements AS m
      ON m.run_id = g.run_id
     AND m.gate_id = g.gate_id
    WHERE g.run_id = 'payment-release-run-v1'
)
SELECT
    gate_id,
    gate_rule_version,
    applicability_state,
    evaluation_state,
    comparator,
    threshold_value,
    observed_value,
    expected_scanned_n,
    scanned_n,
    measured_unit,
    derived_outcome,
    measurement_evidence_ref
FROM gate_diagnostics
WHERE required
ORDER BY gate_id;
```

**Expected result:**

| Gate | Observed | Threshold | `derived_outcome` |
| --- | ---: | --- | --- |
| `NO_DUPLICATE_POSTINGS` | 1 duplicate group | `EQ 0` | `FAIL` |
| `LEDGER_BALANCED` | 0 minor units | `EQ 0` | `PASS` |

**Distinguishing raw state from derived outcome:**

- `m.evaluation_state='MEASURED'` only means the evaluator produced a number; the query **independently compares** it against the configured threshold.
- If `m.gate_id` is absent, `derived_outcome='INDETERMINATE'`, even if `COUNT(*) FILTER (WHERE m.evaluation_state='MEASURED')` over remaining gates is 100%.
- If `scanned_n<expected_scanned_n`, never report `observed_value=0` as PASS; it only means **no errors seen in the partial scan**.
- `NOT_APPLICABLE` is accepted only when manifest scope is backed by evidence; never use it to bypass a failing gate. Production should treat **a measurement arriving for an N/A gate** as a config anomaly rather than silently ignoring it.
- `g.required=false` is not a mandatory release blocker, yet should still be tracked for advisory warnings and audits.

### 13.1. Limits of the Sample Query

`EQ/LE/LT/GE/GT` here apply to a **properly computed scalar metric in a uniform unit**. A gate like `"every currency must reconcile"` requires checking every currency or reporting `violating_currency_count` with `EQ 0`. Never sum amounts across different currencies and compare against 0.

If `expected_scanned_n=0` and policy confirms a valid empty period, define an explicit rule stating whether the gate is **verified N/A**, **PASS on empty source**, or awaiting data. This query marks `INDETERMINATE` for any `APPLIES` gate with denominator 0 to prevent unverified PASSes; organizations can refine that with explicit contracts.

### 13.2. Summarized Gate Counts

```sql
-- Reuse the gate_diagnostics CTE from Section 13,
-- replacing the final SELECT with this summary.
SELECT
    COUNT(*) FILTER (WHERE required) AS expected_required_n,
    COUNT(*) FILTER (
        WHERE required AND derived_outcome = 'PASS'
    ) AS pass_n,
    COUNT(*) FILTER (
        WHERE required AND derived_outcome = 'FAIL'
    ) AS fail_n,
    COUNT(*) FILTER (
        WHERE required AND derived_outcome = 'INDETERMINATE'
    ) AS indeterminate_n,
    COUNT(*) FILTER (
        WHERE required AND derived_outcome = 'NOT_APPLICABLE'
    ) AS not_applicable_n
FROM gate_diagnostics;
```

**This replaces the `SELECT` of the same CTE**—it does not run standalone. On the sample data: `expected_required_n=2`, `pass_n=1`, `fail_n=1`.

If all mandatory gates were accidentally deleted from the manifest, `expected_required_n=0`; **never** use `fail_n=0` to declare PASS. The final decision query checks `expected_required_n>0` and manifest finalization. If a policy legitimately permits 0 applicable gates, require an explicit approval rule rather than inferring from an empty list.

## 14. PostgreSQL: Final Decision Prioritizing Gates Over Score

The following is a **self-contained SQL block** runnable after creating and seeding Section 11's tables. It compares **unrounded scores against the score floor** and puts **gate FAILs ahead of score** in the `CASE`.

```sql
WITH target_run AS (
    SELECT *
    FROM dq_release_runs
    WHERE run_id = 'payment-release-run-v1'
),
score_check AS (
    SELECT
        r.run_id,
        COUNT(p.dimension_code) AS expected_dimensions,
        COUNT(s.dimension_code) AS present_dimensions,
        COUNT(*) FILTER (
            WHERE p.dimension_code IS NOT NULL
              AND (
                  s.dimension_code IS NULL
                  OR s.expected_units <= 0
                  OR s.evaluated_units <> s.expected_units
                  OR NULLIF(BTRIM(s.evidence_ref), '') IS NULL
              )
        ) AS unready_dimensions,
        COALESCE(SUM(p.weight), 0) AS weight_sum,
        SUM(p.weight * s.score_pct) AS raw_score
    FROM target_run AS r
    LEFT JOIN dq_policy_dimension_weights AS p
      ON p.policy_version = r.policy_version
    LEFT JOIN dq_run_dimension_scores AS s
      ON s.run_id = r.run_id
     AND s.dimension_code = p.dimension_code
    GROUP BY r.run_id
),
gate_details AS (
    SELECT
        g.run_id,
        g.gate_id,
        CASE
            WHEN g.applicability_state = 'NOT_APPLICABLE'
              AND NULLIF(BTRIM(g.applicability_evidence_ref),'')
                  IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN g.applicability_state <> 'APPLIES'
                THEN 'INDETERMINATE'
            WHEN NULLIF(BTRIM(g.applicability_evidence_ref),'')
                  IS NULL
              OR m.gate_id IS NULL
              OR m.evaluation_state IS DISTINCT FROM 'MEASURED'
              OR m.gate_rule_version <> g.gate_rule_version
              OR m.metric_unit IS DISTINCT FROM g.metric_unit
              OR m.observed_value IS NULL
              OR m.scanned_n IS NULL
              OR g.expected_scanned_n <= 0
              OR m.scanned_n <> g.expected_scanned_n
              OR NULLIF(BTRIM(m.evidence_ref),'') IS NULL
                THEN 'INDETERMINATE'
            WHEN
                (g.comparator = 'EQ'
                    AND m.observed_value = g.threshold_value)
             OR (g.comparator = 'LE'
                    AND m.observed_value <= g.threshold_value)
             OR (g.comparator = 'LT'
                    AND m.observed_value < g.threshold_value)
             OR (g.comparator = 'GE'
                    AND m.observed_value >= g.threshold_value)
             OR (g.comparator = 'GT'
                    AND m.observed_value > g.threshold_value)
                THEN 'PASS'
            ELSE 'FAIL'
        END AS gate_outcome
    FROM dq_run_expected_gates AS g
    JOIN target_run AS r
      ON r.run_id = g.run_id
    LEFT JOIN dq_run_gate_measurements AS m
      ON m.run_id = g.run_id
     AND m.gate_id = g.gate_id
    WHERE g.required
),
gate_summary AS (
    SELECT
        COUNT(*) AS expected_required_gates,
        COUNT(*) FILTER (
            WHERE gate_outcome = 'PASS'
        ) AS passed_gates,
        COUNT(*) FILTER (
            WHERE gate_outcome = 'FAIL'
        ) AS failed_gates,
        COUNT(*) FILTER (
            WHERE gate_outcome = 'INDETERMINATE'
        ) AS indeterminate_gates,
        COUNT(*) FILTER (
            WHERE gate_outcome = 'NOT_APPLICABLE'
        ) AS not_applicable_gates
    FROM gate_details
)
SELECT
    r.run_id,
    r.data_product_id,
    r.dataset_snapshot_id,
    r.policy_version,
    s.expected_dimensions,
    s.present_dimensions,
    s.unready_dimensions,
    s.weight_sum,
    ROUND(s.raw_score, 2) AS weighted_score_display,
    r.score_floor_pct,
    g.expected_required_gates,
    g.passed_gates,
    g.failed_gates,
    g.indeterminate_gates,
    g.not_applicable_gates,
    CASE
        WHEN g.failed_gates > 0
            THEN 'BLOCKED_MANDATORY'
        WHEN r.run_state <> 'FINALIZED'
          OR r.source_manifest_state <> 'FINALIZED'
          OR r.gate_manifest_state <> 'FINALIZED'
          OR r.policy_state <> 'APPROVED'
          OR g.expected_required_gates = 0
          OR g.indeterminate_gates > 0
          OR s.expected_dimensions = 0
          OR s.present_dimensions <> s.expected_dimensions
          OR s.unready_dimensions > 0
          OR ABS(s.weight_sum - 1) >= 0.00000001
          OR s.raw_score IS NULL
            THEN 'INDETERMINATE'
        WHEN s.raw_score < r.score_floor_pct
            THEN 'BELOW_SCORE_FLOOR'
        ELSE 'ELIGIBLE_TO_PUBLISH'
    END AS release_decision
FROM target_run AS r
JOIN score_check AS s ON s.run_id = r.run_id
CROSS JOIN gate_summary AS g;
```

**Expected on sample data:** `weighted_score_display=98.47`, `failed_gates=1`, `indeterminate_gates=0`, `release_decision='BLOCKED_MANDATORY'`. The 98.47 score must never override the duplicate gate.

### 14.1. Key Failure Scenarios to Test

| Change on a **New** Test Run | Expected Output | Why? |
| --- | --- | --- |
| `NO_DUPLICATE_POSTINGS` measures 1 instead of 0 | `BLOCKED_MANDATORY` | `EQ 0` fails |
| `NO_DUPLICATE_POSTINGS` measurement missing | `INDETERMINATE` | Expected gate still exists; measurement incomplete |
| `scanned_n=99000` vs expected 100000 | `INDETERMINATE` | Insufficient coverage to confirm 0 defects |
| Measurement rule `2.0.0`, expected `2.1.0` | `INDETERMINATE` | Evaluator version mismatch |
| Measurement `metric_unit=NULL` | `INDETERMINATE` | Cannot verify matching units |
| `NOT_APPLICABLE` lacking scope evidence | `INDETERMINATE` | Gate cannot be dropped without justification |
| All gates PASS, missing accuracy dimension | `INDETERMINATE` | Cannot score across incomplete dimensions |
| All gates PASS, score 94.99, floor 95 | `BELOW_SCORE_FLOOR` | Score floor is a separate constraint |
| All gates PASS, score 98.47, manifest RUNNING | `INDETERMINATE` | Source not yet finalized |
| One FAIL and one missing measurement | `BLOCKED_MANDATORY`, also reports pending | FAIL suffices to block; pending check remains visible |

**Safe testing:** The edits in the left column are **scenario tests**; create **new test runs/snapshots/measurements** rather than running `UPDATE` directly on finalized run `v1`. For automated tests, use rolled-back transactions in a test database or isolated fixtures with distinct `run_id`s.

### 14.2. Analyzing Differences Between Gate-Level and Release-Level

This query still relies on several **intentional assumptions**:

1. `dq_run_expected_gates` was generated **accurately and completely** from an approved policy; checking `gate_manifest_state='FINALIZED'` alone does not prove nobody tampered with the manifest table.
2. `scanned_n=expected_scanned_n` proves **count parity in metadata**, not that all record identities match; pair with source locators/hashes/checksums or source-layer manifest checks.
3. `dimension_scores` were computed by the right evaluator version and grain; production must verify against dimension rule manifests and reference versions, not just `score_pct`.
4. Policy assumes **all mandatory gates share one data product/release scope**. When a snapshot spans multiple tenants/merchants with distinct policies, evaluate **per partition** and roll up per contract instead of applying a wrong global threshold.
5. The query is an **eligibility evaluator**, not a publisher. Any manual approvals or valid waivers are checked in a separate release step.
6. `g.failed_gates>0` takes precedence even if the run is unfinalized. This **fail-closed** choice blocks bad releases while record-level evidence finishes. Never confuse it with assuming **all remaining gates** have finalized.

## 15. PostgreSQL: Measuring a Gate Directly on a Dataset

To see how `0` or `1` is produced, consider a small **synthetic** ledger set. From `active posting` rows, count **duplicate key groups** separately from **rows inside duplicate groups**:

```sql
WITH source_records (
    tenant_id, ledger_id, posting_id, posting_state
) AS (
    VALUES
        ('T1','L1','P-001','ACTIVE'),
        ('T1','L1','P-002','ACTIVE'),
        ('T1','L1','P-002','ACTIVE'),
        ('T1','L1','P-003','REVERSED'),
        ('T2','L1','P-002','ACTIVE')
),
eligible AS (
    SELECT tenant_id, ledger_id, posting_id
    FROM source_records
    WHERE posting_state = 'ACTIVE'
),
duplicate_groups AS (
    SELECT
        tenant_id, ledger_id, posting_id,
        COUNT(*) AS rows_in_group
    FROM eligible
    GROUP BY tenant_id, ledger_id, posting_id
    HAVING COUNT(*) > 1
)
SELECT
    (SELECT COUNT(*) FROM eligible)
        AS scanned_active_postings,
    COUNT(*) AS duplicate_group_count,
    COALESCE(SUM(rows_in_group),0)
        AS rows_in_duplicate_groups,
    COALESCE(SUM(rows_in_group - 1),0)
        AS surplus_rows_from_groups
FROM duplicate_groups;
```

**Result:**

- `scanned_active_postings=4` (3 in T1 and 1 in T2).
- `duplicate_group_count=1`: group `(T1,L1,P-002)`.
- `rows_in_duplicate_groups=2`.
- `surplus_rows_from_groups=1`.

**Meaning:** **Duplicate group count** differs from **rows in duplicate groups** and **surplus rows**. Gates must specify the exact metric name. Posting ID `P-002` in tenant T2 **does not** collide with T1 when namespace includes tenant. `REVERSED` rows sit outside `ACTIVE`, so they are not active posting duplicates under this contract.

**Audit constraint:** This snippet omits `source_snapshot_id` and manifest/record versions. In production, `eligible` must come from a **finalized snapshot** with verified sources and row counts, not a mutable live table changing mid-scan.

### 15.1. Field-Level Completeness Gate Example

```sql
WITH source_records (
    payment_id, beneficiary_account_id, state
) AS (
    VALUES
        ('P1','ACCT-001','FINALIZED'),
        ('P2',NULL,'FINALIZED'),
        ('P3','ACCT-003','REVERSED'),
        ('P4','ACCT-004','FINALIZED')
),
eligible AS (
    SELECT *
    FROM source_records
    WHERE state='FINALIZED'
)
SELECT
    COUNT(*) AS expected_finalized_payments,
    COUNT(*) FILTER (
        WHERE beneficiary_account_id IS NULL
           OR BTRIM(beneficiary_account_id) = ''
    ) AS critical_account_missing_n,
    CASE
        WHEN COUNT(*) = 0 THEN 'NO_ELIGIBLE_RECORDS_REVIEW'
        WHEN COUNT(*) FILTER (
            WHERE beneficiary_account_id IS NULL
               OR BTRIM(beneficiary_account_id) = ''
        ) > 0 THEN 'FAIL'
        ELSE 'PASS'
    END AS account_gate_outcome
FROM eligible;
```

**Expected:** 3 finalized payments, 1 missing account, outcome FAIL. Note that `BTRIM` only strips ASCII spaces under this contract; invisible Unicode characters or canonicalization require versioned validity/canonicalization rules beforehand. Raw `NULL`s can also come from parser bugs—retain source evidence.

### 15.2. Referential Gates and Unready Reference Sources

Suppose checking a `foreign key` against master data:

```sql
-- Illustrative referential SQL pseudocode; replace with real tables.
-- If reference snapshot is not finalized, NEVER run and PASS
-- against an empty list or mid-update reference table.
SELECT p.payment_id
FROM payments_finalized AS p
LEFT JOIN accounts_master_at_asof AS a
  ON a.account_id = p.beneficiary_account_id
 AND a.reference_snapshot_id = 'accounts-20261210-final'
WHERE p.source_snapshot_id = 'payments-20261209-v2'
  AND p.state = 'FINALIZED'
  AND a.account_id IS NULL;
```

**This is an illustrative template, not runnable against Section 11's schema** because `payments_finalized` and `accounts_master_at_asof` are not created there. Before trusting results, verify the **reference snapshot exists, is complete, finalized, and effective**. Otherwise, output `REFERENCE_NOT_READY` rather than flagging everything as orphaned or valid.

### 15.3. Handling Empty Periods

A period with **`expected_rows=0`** under an approved calendar can be valid (e.g., bank holiday). However, `observed_rows=0` when no expected manifest exists **is not** the same scenario.

| Period | Expected Manifest | Observed | Action |
| --- | --- | --- | --- |
| Closed period, source confirms 0 rows | `FINALIZED, expected=0` | 0 | `NOT_APPLICABLE` or `PASS_EMPTY` **per policy** |
| Active period, expected=2,000 | `FINALIZED` | 0 | `MISSING_DATA/FAIL` on completeness/timeliness |
| Manifest missing | `NOT_READY` | 0 | `INDETERMINATE` |
| Broken manifest, unreliable expected | `ERROR` | 2,000 | `INDETERMINATE` and investigate source |

Never take `COUNT(*)=0` as PASS for a `no_errors` rule without knowing **whether the full input population was scanned**.

## 16. Java 17+: Gate Decision Engine Overriding Weighted Scores

This Java example keeps **policy**, **dimension results**, **gate expectations**, and **gate measurements** separate, returning `ELIGIBLE_TO_PUBLISH` only when every mandatory condition is verified.

**Intentional design:**

- Dimension scores lie in `[0,100]`; weights use `BigDecimal` summing to 1; each dimension's evaluator version must match policy.
- Gates carry `Applicability` and expected scanned count. `NOT_APPLICABLE` requires explicit evidence; `UNKNOWN` blocks eligibility.
- `MEASURED` **does not** mean PASS—always compare `observedValue` and `threshold` using the comparator.
- If a gate FAILs while dimension scores are computable, return **both the score and BLOCKED** so operators see the full picture.
- Missing gate results, missing scores, unfinalized references, or version/unit mismatches return `INDETERMINATE` (when no FAIL exists).
- The function **never calls a publish API** or edits source records; it strictly evaluates **eligibility** for a run given inputs.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class MandatoryGatePriorityExample {
    enum Applicability {
        APPLIES, NOT_APPLICABLE, UNKNOWN
    }

    enum MeasurementState {
        MEASURED,
        NOT_EVALUATED,
        EVALUATION_ERROR,
        REFERENCE_NOT_READY,
        INCOMPLETE_EVIDENCE
    }

    enum Compare {
        EQ, LE, LT, GE, GT
    }

    enum GateDecision {
        PASS, FAIL, INDETERMINATE, NOT_APPLICABLE
    }

    record ReleaseContext(
        String runId,
        String snapshotId,
        String policyVersion,
        boolean runFinalized,
        boolean sourceManifestFinalized,
        boolean gateManifestFinalized,
        boolean policyApproved,
        BigDecimal scoreFloorPct
    ) {}

    record DimensionSpec(
        String dimensionCode,
        BigDecimal weight,
        String scoreRuleVersion
    ) {}

    record DimensionResult(
        String dimensionCode,
        BigDecimal scorePct,
        long expectedUnits,
        long evaluatedUnits,
        String scoreRuleVersion,
        String evidenceRef
    ) {}

    record GateSpec(
        String gateId,
        String ruleVersion,
        Applicability applicability,
        String applicabilityEvidenceRef,
        boolean required,
        Compare comparator,
        BigDecimal threshold,
        String metricUnit,
        long expectedScannedN
    ) {}

    record GateResult(
        String gateId,
        String ruleVersion,
        MeasurementState state,
        BigDecimal observedValue,
        String metricUnit,
        long scannedN,
        String evidenceRef
    ) {}

    record ReleaseDecision(
        String outcome,
        BigDecimal compositeScore,
        List<String> failedGateIds,
        List<String> indeterminateReasons,
        List<String> notApplicableGateIds,
        Map<String, GateDecision> gateOutcomes
    ) {}

    static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    static boolean compare(
        BigDecimal observed,
        BigDecimal threshold,
        Compare comparator
    ) {
        int relation = observed.compareTo(threshold);
        return switch (comparator) {
            case EQ -> relation == 0;
            case LE -> relation <= 0;
            case LT -> relation < 0;
            case GE -> relation >= 0;
            case GT -> relation > 0;
        };
    }

    static GateDecision checkGate(
        GateSpec spec, GateResult measurement
    ) {
        Objects.requireNonNull(spec);
        if (spec.applicability() == Applicability.NOT_APPLICABLE) {
            // N/A must be justified; a measurement arriving for
            // an N/A gate should be treated as a config conflict.
            return hasText(spec.applicabilityEvidenceRef())
                && measurement == null
                ? GateDecision.NOT_APPLICABLE
                : GateDecision.INDETERMINATE;
        }
        if (spec.applicability() != Applicability.APPLIES
                || !hasText(spec.applicabilityEvidenceRef())
                || spec.expectedScannedN() <= 0
                || spec.threshold() == null
                || spec.comparator() == null
                || !hasText(spec.metricUnit())) {
            return GateDecision.INDETERMINATE;
        }
        if (measurement == null
                || measurement.state() != MeasurementState.MEASURED
                || !Objects.equals(
                    measurement.gateId(), spec.gateId()
                )
                || !Objects.equals(
                    measurement.ruleVersion(), spec.ruleVersion()
                )
                || !Objects.equals(
                    measurement.metricUnit(), spec.metricUnit()
                )
                || measurement.observedValue() == null
                || measurement.scannedN() != spec.expectedScannedN()
                || !hasText(measurement.evidenceRef())) {
            return GateDecision.INDETERMINATE;
        }
        return compare(
            measurement.observedValue(),
            spec.threshold(),
            spec.comparator()
        ) ? GateDecision.PASS : GateDecision.FAIL;
    }

    static BigDecimal validatedCompositeScore(
        List<DimensionSpec> policyDimensions,
        Map<String, DimensionResult> results
    ) {
        if (policyDimensions == null
                || policyDimensions.isEmpty()
                || results == null) {
            return null;
        }
        Set<String> expectedNames = new HashSet<>();
        BigDecimal weightSum = BigDecimal.ZERO;
        BigDecimal weightedScore = BigDecimal.ZERO;

        for (DimensionSpec spec : policyDimensions) {
            if (spec == null
                    || !hasText(spec.dimensionCode())
                    || spec.weight() == null
                    || spec.weight().signum() < 0
                    || spec.weight().compareTo(
                        BigDecimal.ONE
                    ) > 0
                    || !hasText(spec.scoreRuleVersion())
                    || !expectedNames.add(spec.dimensionCode())) {
                return null; // Duplicate/invalid policy.
            }
            DimensionResult result =
                results.get(spec.dimensionCode());
            if (result == null
                    || !Objects.equals(
                        result.dimensionCode(), spec.dimensionCode()
                    )
                    || !Objects.equals(
                        result.scoreRuleVersion(),
                        spec.scoreRuleVersion()
                    )
                    || result.scorePct() == null
                    || result.scorePct().signum() < 0
                    || result.scorePct().compareTo(
                        new BigDecimal("100")
                    ) > 0
                    || result.expectedUnits() <= 0
                    || result.evaluatedUnits()
                        != result.expectedUnits()
                    || !hasText(result.evidenceRef())) {
                return null;
            }
            weightSum = weightSum.add(spec.weight());
            weightedScore = weightedScore.add(
                spec.weight().multiply(result.scorePct())
            );
        }
        // Disallow extra or missing configured dimensions.
        if (weightSum.compareTo(BigDecimal.ONE) != 0
                || !results.keySet().equals(expectedNames)) {
            return null;
        }
        return weightedScore; // Unrounded prior to floor comparison.
    }

    static ReleaseDecision evaluate(
        ReleaseContext ctx,
        List<DimensionSpec> dimensions,
        Map<String, DimensionResult> dimensionResults,
        List<GateSpec> expectedGates,
        Map<String, GateResult> measuredGates
    ) {
        Objects.requireNonNull(ctx);
        Objects.requireNonNull(expectedGates);
        Objects.requireNonNull(measuredGates);

        List<String> failed = new ArrayList<>();
        List<String> unknown = new ArrayList<>();
        List<String> notApplicable = new ArrayList<>();
        Map<String, GateDecision> gateStates = new HashMap<>();
        Set<String> seenGateIds = new HashSet<>();
        int requiredCount = 0;

        for (GateSpec gate : expectedGates) {
            if (gate == null || !hasText(gate.gateId())
                    || !seenGateIds.add(gate.gateId())) {
                unknown.add("INVALID_GATE_MANIFEST");
                continue;
            }
            if (!gate.required()) {
                // Optional warnings are managed separately.
                continue;
            }
            requiredCount++;
            GateDecision result = checkGate(
                gate, measuredGates.get(gate.gateId())
            );
            gateStates.put(gate.gateId(), result);
            switch (result) {
                case FAIL -> failed.add(gate.gateId());
                case INDETERMINATE -> unknown.add(
                    "UNREADY_GATE:" + gate.gateId()
                );
                case NOT_APPLICABLE ->
                    notApplicable.add(gate.gateId());
                case PASS -> { /* Evidenced PASS */ }
            }
        }
        if (requiredCount == 0) {
            unknown.add("NO_REQUIRED_GATES_IN_MANIFEST");
        }
        for (String measuredId : measuredGates.keySet()) {
            if (!seenGateIds.contains(measuredId)) {
                unknown.add("UNEXPECTED_GATE_RESULT:" + measuredId);
            }
        }

        if (!ctx.runFinalized()) {
            unknown.add("RUN_NOT_FINALIZED");
        }
        if (!ctx.sourceManifestFinalized()) {
            unknown.add("SOURCE_MANIFEST_NOT_FINALIZED");
        }
        if (!ctx.gateManifestFinalized()) {
            unknown.add("GATE_MANIFEST_NOT_FINALIZED");
        }
        if (!ctx.policyApproved()) {
            unknown.add("POLICY_NOT_APPROVED");
        }
        if (!hasText(ctx.runId())
                || !hasText(ctx.snapshotId())
                || !hasText(ctx.policyVersion())) {
            unknown.add("INVALID_RUN_CONTEXT");
        }

        BigDecimal score = validatedCompositeScore(
            dimensions, dimensionResults
        );
        if (score == null) {
            unknown.add("DIMENSION_SCORE_NOT_READY");
        }
        if (ctx.scoreFloorPct() == null
                || ctx.scoreFloorPct().signum() < 0
                || ctx.scoreFloorPct().compareTo(
                    new BigDecimal("100")
                ) > 0) {
            unknown.add("INVALID_SCORE_FLOOR");
        }

        // Never let score or pending states hide a FAIL.
        String overall;
        if (!failed.isEmpty()) {
            overall = "BLOCKED_MANDATORY";
        } else if (!unknown.isEmpty()) {
            overall = "INDETERMINATE";
        } else if (score.compareTo(ctx.scoreFloorPct()) < 0) {
            overall = "BELOW_SCORE_FLOOR";
        } else {
            overall = "ELIGIBLE_TO_PUBLISH";
        }

        return new ReleaseDecision(
            overall,
            score,
            List.copyOf(failed),
            List.copyOf(unknown),
            List.copyOf(notApplicable),
            Map.copyOf(gateStates)
        );
    }

    public static void main(String[] args) {
        ReleaseContext context = new ReleaseContext(
            "payment-release-run-v1",
            "payments-20261209-v2",
            "FINANCE_RELEASE_V4",
            true, true, true, true,
            new BigDecimal("95.00")
        );

        List<DimensionSpec> dimensions = List.of(
            new DimensionSpec(
                "completeness", new BigDecimal("0.20"), "c-v3"
            ),
            new DimensionSpec(
                "validity", new BigDecimal("0.20"), "v-v2"
            ),
            new DimensionSpec(
                "accuracy", new BigDecimal("0.20"), "a-v1"
            ),
            new DimensionSpec(
                "consistency", new BigDecimal("0.15"), "co-v2"
            ),
            new DimensionSpec(
                "uniqueness", new BigDecimal("0.15"), "u-v4"
            ),
            new DimensionSpec(
                "timeliness", new BigDecimal("0.10"), "t-v3"
            )
        );

        Map<String, DimensionResult> scores = Map.of(
            "completeness", new DimensionResult(
                "completeness", new BigDecimal("99.0"),
                100000,100000,"c-v3","restricted:c"
            ),
            "validity", new DimensionResult(
                "validity", new BigDecimal("100.0"),
                100000,100000,"v-v2","restricted:v"
            ),
            "accuracy", new DimensionResult(
                "accuracy", new BigDecimal("97.0"),
                100000,100000,"a-v1","restricted:a"
            ),
            "consistency", new DimensionResult(
                "consistency", new BigDecimal("98.0"),
                100000,100000,"co-v2","restricted:co"
            ),
            "uniqueness", new DimensionResult(
                "uniqueness", new BigDecimal("99.8"),
                100000,100000,"u-v4","restricted:u"
            ),
            "timeliness", new DimensionResult(
                "timeliness", new BigDecimal("96.0"),
                100000,100000,"t-v3","restricted:t"
            )
        );

        List<GateSpec> gates = List.of(
            new GateSpec(
                "NO_DUPLICATE_POSTINGS", "2.1.0",
                Applicability.APPLIES,
                "restricted:active-postings-scope",
                true, Compare.EQ,
                BigDecimal.ZERO, "GROUP_COUNT", 100000
            ),
            new GateSpec(
                "LEDGER_BALANCED", "1.4.0",
                Applicability.APPLIES,
                "restricted:ledger-scope",
                true, Compare.EQ,
                BigDecimal.ZERO, "MINOR_UNITS", 100000
            )
        );

        Map<String, GateResult> measurements = Map.of(
            "NO_DUPLICATE_POSTINGS", new GateResult(
                "NO_DUPLICATE_POSTINGS", "2.1.0",
                MeasurementState.MEASURED, BigDecimal.ONE,
                "GROUP_COUNT", 100000, "restricted:duplicates"
            ),
            "LEDGER_BALANCED", new GateResult(
                "LEDGER_BALANCED", "1.4.0",
                MeasurementState.MEASURED, BigDecimal.ZERO,
                "MINOR_UNITS", 100000, "restricted:ledger"
            )
        );

        ReleaseDecision result = evaluate(
            context, dimensions, scores, gates, measurements
        );
        System.out.println(
            "Score = " + result.compositeScore()
                .setScale(2, RoundingMode.HALF_UP)
        ); // Score = 98.47
        System.out.println(
            "Outcome = " + result.outcome()
        ); // Outcome = BLOCKED_MANDATORY
        System.out.println(
            "Failed gates = " + result.failedGateIds()
        ); // [NO_DUPLICATE_POSTINGS]

        // Output is eligibility only; NEVER calls publish APIs.
    }
}
```

### 16.1. Key Invariants in Java

1. **Gate missing measurement:** `measuredGates.get(gateId)=null` ⇒ `INDETERMINATE`. Never omit it by deriving expectations from `measuredGates.keySet()`.
2. **Incomplete gate scan:** `scannedN != expectedScannedN` ⇒ `INDETERMINATE`, even when `observedValue=0`.
3. **Missing score:** `validatedCompositeScore` returns `null`, never renormalizing remaining dimensions.
4. **Gate failure takes precedence:** Non-empty `failed` ⇒ `BLOCKED_MANDATORY`, regardless of a 98.47 score or another unready dependency.
5. **No premature score rounding:** `BigDecimal.compareTo` compares raw values; `setScale` is strictly for display.
6. **Evidenced N/A:** Excluded from applicable gates only when `Applicability.NOT_APPLICABLE` carries proof; measurements arriving on an N/A gate signal instability for review.
7. **Empty gate manifest:** `requiredCount==0` ⇒ `INDETERMINATE`. Production should compare **manifest hashes/policy signatures** against approved versions rather than just counting rows.
8. **Unexpected measurements:** Measured gates absent from the catalog trigger `UNEXPECTED_GATE_RESULT`, preventing out-of-policy evaluators from polluting runs.

### 16.2. A Small Yet Critical Limitation

This Java sample **cannot itself verify** that 100,000 records were actually scanned, that evidence IDs resolve, or that source manifests are accurate. Those belong to **infrastructure and lineage verification**. A program can execute flawless logic on **spoofed or incomplete inputs**; that does not guarantee the overall data product is trustworthy.

In production, add:

- `source_snapshot_id`, `as_of`, `valid_from/to`, and versioned references on context/gate results.
- Signed/permission-controlled policy catalogs; never let evaluators overwrite `required`.
- Conflict detection across multiple attempts, transaction/outbox guarantees, and append-only audits.
- `NOT_APPLICABLE` derived from signed/evidenced, effective-dated reference scopes rather than caller-supplied enums.
- Waivers handled via a dedicated **policy exception evaluator** with separate authorization, never rewriting `GateDecision.FAIL` to PASS in code.

## 17. Multi-Level Controls: Record Gates, Partition Gates, and Product Gates

In large pipelines, a single `SELECT gate_count FROM snapshot` can be too coarse. Split controls across tiers:

```mermaid
flowchart TD
    A["Raw/source manifests"] --> B["Record-level rules"]
    B --> C["Record FAIL => quarantine/blocked member"]
    B --> D["Record PASS => eligible subset"]
    C --> E["Partition-level coverage and reconciliation"]
    D --> E
    E --> F{"Partition gates PASS?"}
    F -->|"No"| G["Partition BLOCKED / NOT_READY"]
    F -->|"Yes"| H["Dataset-level expected periods / uniqueness"]
    H --> I{"Dataset gates PASS?"}
    I -->|"No"| J["Dataset BLOCKED / NOT_READY"]
    I -->|"Yes"| K["Dimension scores + policy floor"]
    K --> L{"Data product dependencies + approval?"}
    L -->|"No"| M["Release NOT_READY"]
    L -->|"Yes"| N["ELIGIBLE_TO_PUBLISH"]
```

**Boundary warning:** When quarantining failed records, **coverage, completeness, reconciliation, and timeliness** must still evaluate against the **full expected set**, not just the PASSing subset. If defective monetary records are excluded from reconciliation, a batch can falsely look "balanced" because problematic rows vanished.

### 17.1. Designing Cross-Tier Gates

| Tier | Gate | If FAIL | If Measurement Missing |
| --- | --- | --- | --- |
| Raw ingest | `EXPECTED_SOURCE_MANIFEST_COMPLETE` | Block releasing incomplete set | `NOT_READY` |
| Record | `CRITICAL_FIELDS_VALID` | Quarantine record (if policy permits) | Pending record; never publish as PASS |
| Partition | `SOURCE_OUTPUT_COUNT_RECONCILED` | Block partition | Pending partition |
| Partition | `CURRENCY_BALANCE_DELTA_EQ_ZERO` | Block partition/currency | Reference not ready |
| Dataset | `ALL_REQUIRED_PARTITIONS_FINALIZED` | Block dataset | Missing expected periods |
| Dataset | `ACTIVE_POSTING_KEY_UNIQUE` | Block dataset | Full scan incomplete |
| Data product | `ALL_DEPENDENCY_DATASETS_APPROVED` | Block release | Waiting on upstream snapshot |

If one partition FAILs, **do not summarize dataset status as `passing_partitions / total_partitions`** when policy requires **all** partitions to pass. `ALL` gates carry **conjunction** semantics, not averages.

### 17.2. Valid Scope of a "Partial Release"

Some data products permit:

```text
Release scope:
    country=VN, source=A, partitions=2026-12-09 only
Excluded:
    source=B pending reconciliation
```

To be valid, it must:

1. Issue a **separate snapshot/release ID** for the published subset.
2. Publish an **explicit scope**, never naming it as if it covered the full period.
3. Reconcile period counts, sources, and excluded records.
4. Ensure downstream consumers cannot accidentally consume a partial snapshot for decisions requiring full coverage.
5. Record policies and exception approvals if any, without changing original `FAIL`s to `PASS`.

For book-closing ledgers requiring every source, partial releases may be **strictly prohibited**. Partitionability does not imply permission to release incomplete data.

## 18. Metrics for Tracking Gates, Scores, and Release Decisions

A dashboard displaying only **average score 98.47** hides the gravest defects. Include at least three sections: **dimension scores**, **mandatory gate statuses**, and **release eligibility**.

| Indicator | Definition | Why Is It Needed? |
| --- | --- | --- |
| `weighted_score_raw` | Unrounded composite score under versioned weights | Trend interpretation and accurate floor checks |
| `dimension_score_d` | Per-dimension score with denominator and rule version | Prevents overall score from hiding broken dimensions |
| `expected_dimension_n` | Number of dimensions required by policy | Spots missing config |
| `ready_dimension_n` | Dimensions measured with full coverage and evidence | Prevents scoring with missing dimensions |
| `expected_required_gate_n` | Mandatory gates resolved into manifest | **Denominator independent of run results** |
| `applicable_gate_n` | Applicable gates excluding evidenced N/A | Denominator for applicable gate rates |
| `passed_gate_n` | Applicable gates that PASSed | Not proof of safety while other gates remain unrun |
| `failed_gate_n` | Mandatory gates that FAILed | **Any FAIL** can block |
| `indeterminate_gate_n` | Required gates lacking conclusion | Enforces fail-closed protection |
| `not_applicable_gate_n` | Gates with evidenced N/A | Avoids over-reporting PASS |
| `mandatory_coverage` | `(pass+fail)/applicable` when denominator >0 | Shows how many applicable gates resolved |
| `record_rule_coverage` | Checked / expected record versions per rule | Prevents "0 defects" on partial scans |
| `data_product_release_state` | BLOCKED/INDETERMINATE/ELIGIBLE/PUBLISHED | Prevents misreading scores as release authorization |
| `blocked_release_count` | Release attempts blocked by gates | Tracks control effectiveness and incidents |
| `gate_failure_by_source` | Failures by source/tenant/rule/version | Isolates defects to the right producer |
| `time_to_resolve_gate` | Time from detection to approved resolution | Tracks backlog and SLA |
| `approved_exception_count` | Authorized scoped waivers | Monitors risk of "rubber-stamp waivers" |
| `unexpected_gate_results` | Results outside policy manifest | Detects misconfigured evaluators |
| `policy_version_distribution` | Release shares by policy version | Highlights measurement changes across versions |

### 18.1. Measuring Coverage Without Fooling Yourself

Suppose **10 applicable gates**:

```text
PASS:              8
FAIL:              1
INDETERMINATE:     1
NOT_APPLICABLE:    2 other gates, with evidence
Expected gates:   12
Applicable gates: 10
```

\[
\mathrm{MandatoryCoverage}
=\frac{8+1}{10}=90\%.
\]

**The release decision is BLOCKED**, not "9/10 gates passed" and certainly not "90% quality." One gate failed and one still lacks evidence. Dashboards should display **all of: 12 expected, 10 applicable, 8 pass, 1 fail, 1 indeterminate, 2 N/A** so denominators are never conflated.

### 18.2. Scores and Gate Blocks Can Move in Opposite Directions

A policy update adding a new gate can:

- Keep `weighted_score` unchanged.
- Increase `expected_required_gate_n` from 10 to 11.
- Uncover 2 pre-existing violations.
- Increase `BLOCKED` releases even though source data did not change.

That represents **improved risk detection**, not sudden data degradation. Conversely, changing weights to raise scores from 95 to 98 does not reduce business defects. Compare history by **policy version and metric definition**, or run **shadow evaluations** of both policies on the same snapshot to separate source changes from measurement changes.

### 18.3. When to Alert?

| Signal | Action |
| --- | --- |
| `failed_gate_n > 0` on non-waivable rule | Block publication, open incident with matching severity |
| Mandatory gate missing/ERROR past deadline | `NOT_READY`, alert infrastructure or source team |
| `expected_gate_n=0` outside approved policy | Block and investigate lost manifest/config |
| High score alongside a gate FAIL | Tag **`HIGH_SCORE_BLOCKED`** to prevent misinterpretation |
| Sudden spike in new N/As | Audit scope changes and N/A evidence |
| Rising waiver rate | Governance review for gate-bypassing behavior |
| Score drops while all gates PASS | Monitor improvements, score floors, and impact |
| Repeated gate FAILs on same source/producer | Group incidents, prioritize producer investigation |

**Avoid alert storms:** Group similar defects by `(gate_id,policy_version,source,partition,as_of,reason_code)` while keeping links to **every failing record version** inside an access-controlled evidence store.

## 19. Handling High Scores When a Gate Fails

### 19.1. Decision and Remediation Flow

```mermaid
flowchart TD
    A["Finalized source snapshot and policy"] --> B["Compute dimensions + mandatory gates"]
    B --> C["Join expected gate manifest with actual outcomes"]
    C --> D{"Mandatory FAIL?"}
    D -->|"Yes"| E["BLOCKED_MANDATORY"]
    D -->|"No"| F{"Mandatory unknown/error?"}
    F -->|"Yes"| G["INDETERMINATE / NOT_READY"]
    F -->|"No"| H{"Score valid and >= floor?"}
    H -->|"Invalid"| G
    H -->|"Below floor"| I["BELOW_SCORE_FLOOR"]
    H -->|"Met"| J["Approval + release eligibility"]
    E --> K["Quarantine/incident + source evidence"]
    G --> L["Retry missing dependency / fix evaluator"]
    K --> M["Owner verifies root cause + impact"]
    L --> M
    I --> M
    M --> N["Repair source/policy via approved process"]
    N --> O["New snapshot/run; re-evaluate ALL required gates"]
    O --> C
    J --> P["Publish separately with audit + manifest"]
```

**Never "fix" a gate by forcing `observed_value` to 0.** Fixes must happen in **source data or approved logic**, producing a new version/run, preserving before/after history, and reconciling downstream.

### 19.2. Scenario: Duplicate Posting in the Ledger

Run `R1`:

```text
Dataset snapshot: payments-20261209-v2
Weighted score:   98.47
Duplicate groups: 1 (FAIL; threshold 0)
Ledger balance:   0 (PASS)
Release:          BLOCKED_MANDATORY
```

Recommended remediation steps:

1. **Isolate and halt publication** of snapshot R1. Attach reason codes and evidence refs for the exact key group.
2. **Trace raw data and lineage** for both postings: retried event or two distinct transactions sharing a broken key? Compare source event IDs, recorded times, business grain, and states.
3. **Never delete a row simply because it "looks duplicate."** If both rows represent valid versions or reversals, the rule itself must be refined and approved.
4. If an ingestion replay created an extra posting: fix idempotency/canonicalization logic and produce **snapshot R2** with properly deduplicated records.
5. Re-run **all mandatory gates**, not just uniqueness; removing duplicates can shift balance sums and timeliness.
6. Compare scores and scopes between R1 and R2; verify expected/actual manifests, record counts, duplicate groups, and ledger balance.
7. Once R2 qualifies, record `supersedes_snapshot_id`, owner, and correction evidence, and notify downstream consumers if R1 was exposed.

**If you cannot prove the duplicate is an error** and need further document reconciliation, remain in review/blocked status per policy rather than trusting the composite score.

### 19.3. Scenario: Unfinalized Reference Source

```text
Score:             99.20
Critical currency: PASS
Ledger reference:  REFERENCE_NOT_READY
Missing periods:   PASS
Release:           INDETERMINATE
```

Once the reference ledger finalizes:

- Record exact `reference_snapshot_id`, cutoff/valid time, owner, and version.
- Create a new valid evaluation/run; never overwrite historical `REFERENCE_NOT_READY` to `PASS`.
- If reconciliation shows a discrepancy, transition to `BLOCKED_MANDATORY` and remediate the source.
- Only when evidence and thresholds pass can evaluation proceed to the score floor and approvals.

### 19.4. Scenario: Low Score Yet All Gates PASS

```text
Mandatory gates: all PASS
Weighted score:   93.00
Score floor:      95.00
Release:          BELOW_SCORE_FLOOR
```

Critical data products may block release. Internal exploratory policies may **permit scoped release** with approval and warnings, provided it is an explicit policy version rather than dropping floors on demand when someone wants a fast report.

## 20. Testing to Prevent "High Score Yet Wrong Release"

A quality test suite should verify **precedence logic, manifest completeness, and boundary accuracy**:

| Test | Input | Expected Verdict |
| --- | --- | --- |
| T01 | Score 98.47, one gate FAIL | `BLOCKED_MANDATORY` |
| T02 | Score 100, gate FAIL | `BLOCKED_MANDATORY` |
| T03 | Score 100, 1 gate missing measurement | `INDETERMINATE` |
| T04 | Score 99, 1 gate `REFERENCE_NOT_READY` | `INDETERMINATE` |
| T05 | Score 98.47, 1 gate FAIL and 1 gate pending | `BLOCKED_MANDATORY`, preserve pending evidence |
| T06 | Zero expected mandatory gates | `INDETERMINATE`; never auto-PASS |
| T07 | Gate `NOT_APPLICABLE` with evidence, others PASS | May be `ELIGIBLE_TO_PUBLISH` if other conditions met |
| T08 | Gate `NOT_APPLICABLE` lacking evidence | `INDETERMINATE` |
| T09 | Measurement `observed=0`, coverage 90/100 | `INDETERMINATE` |
| T10 | Measurement rule version mismatches policy | `INDETERMINATE` |
| T11 | Comparator `GE 0.999`, observed `0.998996` | FAIL even if UI displays 99.90% |
| T12 | Comparator `GE 0.999`, observed exact `0.999` | PASS |
| T13 | All gates PASS, missing accuracy score | `INDETERMINATE` |
| T14 | All gates PASS, weight sum `0.8` | `INDETERMINATE` |
| T15 | All gates PASS, score 94.999, floor 95 | `BELOW_SCORE_FLOOR` |
| T16 | All gates PASS, exact score 95, floor 95 | `ELIGIBLE_TO_PUBLISH` |
| T17 | All gates PASS, snapshot `RUNNING` | `INDETERMINATE` |
| T18 | All gates PASS, source manifest unfinalized | `INDETERMINATE` |
| T19 | Gate checked 0 errors on 100-row sample, policy requires full scan of 10,000 | `INDETERMINATE` |
| T20 | Gate policy `EQ 0` while metric is `NULL` | `INDETERMINATE`, not `PASS` |
| T21 | Gate has measured unit VND, policy expects EUR | `INDETERMINATE`, never mix currencies |
| T22 | Gate shows conflicting outcomes across two attempts | `CONFLICTING_RESULTS` and block release |
| T23 | Run includes measurement from unknown gate | Alert `UNEXPECTED_GATE_RESULT` |
| T24 | Waiver attempted on non-waivable gate | Reject waiver; gate FAIL still blocks |
| T25 | All gates PASS, required approval incomplete | Technical eligibility only; not yet `PUBLISHED` |
| T26 | Timeliness gate on validly evidenced empty period | `N/A` or `PASS_EMPTY` per policy |
| T27 | Record quarantined and dropped from source denominator | Block/warn on coverage; never report false PASS |
| T28 | New rule version alters threshold while source unchanged | New policy version, shadow comparison |
| T29 | Duplicate key ignores tenant | Test catches wrong grain; reject result |
| T30 | Source reference pending while sample score looks high | `INDETERMINATE`, never compensate with score |

### 20.1. Invariants to Express as Assertions

```text
assert FAIL_mandatory_count > 0
       => release_decision == BLOCKED_MANDATORY

assert expected_gate_missing_result
       and FAIL_mandatory_count == 0
       => release_decision == INDETERMINATE

assert missing_required_dimension
       and FAIL_mandatory_count == 0
       => release_decision == INDETERMINATE

assert release_decision == ELIGIBLE_TO_PUBLISH
       => all applicable mandatory gates PASS
          and all required evidence ready
          and weighted score valid
          and score >= floor
          and snapshot/policy/manifest finalized

assert policy.gate_non_waivable && gate == FAIL
       => no exception can turn result into PASS
```

For N/A checks, also test **applicability evidence**. For dimension scores, also test **weights, score rule versions, expected/evaluated scopes, and source inputs**. Unit tests asserting only `98.47` do not prove safe release gating.

### 20.2. Testing SQL–Java Parity

When both engines evaluate quality:

- Use **identical fixtures** including `run_id`, policy version, expected gate manifest, measurements, and dimension scores.
- Compare thresholds using **`NUMERIC`/`BigDecimal`**, never converting through `double` near boundaries.
- Reconcile individual gate verdicts before comparing the final release decision.
- Verify handling of `NULL`, missing rows, N/A, `EVALUATION_ERROR`, rule versions, and unit mismatches.
- Ensure joins do not duplicate measurements; enforce UNIQUE keys on `run_id+gate_id`.
- If the two engines disagree, raise **`EVALUATOR_CONFLICT`**—never pick whichever engine reports fewer FAILs.
- Record build fingerprints and source snapshots; test replay on finalized data versions.

**Why parity tests matter:** Two implementations can agree on `weighted_score=98.47` while differing on whether a missing gate measurement gets caught. Reconciling **decisions and detailed reasons** is just as vital as matching the final number.

## 21. Practice Exercises

### 21.1. Shared Scenario

Data product `payment_ledger` has versioned snapshots over time. Policy `FINANCE_RELEASE_V4` requires:

- Six dimensions with weights `(0.20, 0.20, 0.20, 0.15, 0.15, 0.10)` for completeness, validity, accuracy, consistency, uniqueness, timeliness.
- `score_floor=95/100`.
- Gate G1: `duplicate_group_count EQ 0` over all active postings at grain `(tenant_id,ledger_id,posting_id)`.
- Gate G2: `absolute_balance_delta_minor EQ 0` per finalized currency partition, against a FINALIZED ledger reference.
- Gate G3: `critical_beneficiary_account_missing_n EQ 0` across all eligible transactions.
- Gate G4: `required_periods_finalized=100%` per approved period calendar.
- All four gates are **mandatory and non-waivable** under this policy.
- Source and expected gate manifests must be finalized; every gate requires full, version-matched evidence.

Suppose snapshot R1 has dimension scores:

| Dimension | Score |
| --- | ---: |
| Completeness | 99.0 |
| Validity | 100.0 |
| Accuracy | 97.0 |
| Consistency | 98.0 |
| Uniqueness | 99.8 |
| Timeliness | 96.0 |

Gate evaluations for R1:

| Gate | Status | Observation |
| --- | --- | --- |
| G1 | MEASURED | 1 duplicate group |
| G2 | MEASURED | 0 minor units, all currencies covered |
| G3 | MEASURED | 0 missing critical accounts |
| G4 | REFERENCE_NOT_READY | Source period calendar not finalized |

### 21.2. Questions

1. Compute R1's weighted score. With only a `score≥95` rule, what would the system decide, and why is that unsafe?
2. Determine the states of G1, G2, G3, and G4. What is R1's release verdict under precedence rules? Must unevaluated gates remain in the evidence record?
3. An engineer argues `score=98.47≥95` justifies "ignoring one duplicate group." Rebut this using grain and downstream risks.
4. Suppose G1 is fixed in **run R2**, yet G4 remains `REFERENCE_NOT_READY` and score stays 98.47. What is the right release outcome?
5. Suppose G1–G4 all PASS, yet R2's score is 93/100. Is this a gate failure or a score floor failure? Can you lower the score floor from 95 to 90 within the same run?
6. If G4 is proven `NOT_APPLICABLE` because the product **has no scheduled periods** per contract, what evidence is required? If it simply has not run yet, can it be N/A?
7. If policy requires 4 mandatory gates yet `gate_results` has only 3 PASS rows, why is `COUNT(*) FILTER(WHERE outcome='PASS')=3` insufficient to conclude all gates passed?
8. Across 10,000 transactions, `beneficiary_account_id` has 9,991 valid values and 9 missing. What is that field's completeness? Does gate G3 (`missing_n EQ 0`) pass?
9. If a coverage rule requires at least 99.9% and the true rate is 99.8996%, the UI rounds to 99.90%. Should it PASS? Why or why not?
10. An SRS sample of 100 records finds zero duplicates out of 100,000 snapshot records. Since G1 requires `FULL_CENSUS`, can 0 sample errors pass G1?
11. If accuracy's dimension score is completely missing while others are very high, should we renormalize weights over the remaining 0.80 or return `INDETERMINATE_SCORE`?
12. If `expected_sources=2` and one source is missing while all loaded rows from the other source pass, how must the overall gate behave?
13. Gate G2 covers VND and EUR. If VND is off by +1,000,000 minor units and EUR is off by -1,000,000 minor units, the arithmetic sum is 0. Can it PASS by summing the two?
14. Distinguish `FAIL`, `EVALUATION_ERROR`, and `NOT_APPLICABLE`. Why must they not collapse into one boolean?
15. Distinguish `NOT_APPLICABLE` from an approved time-bounded waiver. Can a non-waivable gate become PASS via a waiver?
16. Quarantining one bad record leaves 99,999/100,000 records. If full coverage is required, can we run G1 on the 99,999 records and say the entire snapshot passed?
17. Design a `gate evidence JSON` for G1 including rule/version, scope/grain, observed/threshold, expected vs actual scanned, source manifest, cutoff, and reason.
18. Write a SQL query identifying **duplicate posting groups** via `GROUP BY tenant_id,ledger_id,posting_id HAVING COUNT(*)>1`; distinguish group count from rows inside groups.
19. Write a query checking for **mandatory gates lacking measurements** via `LEFT JOIN` from `dq_run_expected_gates`.
20. Write the logical condition for `ELIGIBLE_TO_PUBLISH` and show where the score floor is checked.
21. A release has 12 expected gates: 2 evidenced N/A, 8 PASS, 1 FAIL, and 1 pending. Compute applicable count, coverage, and release status.
22. If a new gate is added in `policy_version=V5`, do historical snapshots finalized under V4 automatically change verdicts? How do you compare V4 and V5 on the same source?
23. If an evaluator returns `observed_value=0` without `evidence_ref` and `scanned_n`, what is the proper outcome and why?
24. If overall score rises while waivers climb rapidly, what extra metrics must dashboards track beyond score?
25. If a rate gate has threshold `LE 0.001` (fraction) and 10 errors occur in 10,000 eligible records, does it pass? What about 11 errors?
26. One country segment has `record_accuracy=94%` while global accuracy is 99%. If that country is a critical regulatory zone, at what scope should gates/alerts be placed?
27. Design the remediation workflow when G1 FAILs: owner, source data, idempotency logic, data revision, re-evaluation, and downstream notification.
28. When running SQL and Java on the same rules, what must be compared beyond `weighted_score` to prove parity?
29. If one gate FAILs and another lacks results due to timeout, do you prioritize BLOCKED or INDETERMINATE? Should timeout information be dropped?
30. If all gates PASS and score meets floor, yet the approver has not signed off, may it be marked `PUBLISHED`? What is the right status?

### 21.3. Guided Answers

**Questions 1–5:**

- R1 score:

\[
0.20(99.0)+0.20(100.0)+0.20(97.0)
+0.15(98.0)+0.15(99.8)+0.10(96.0)
=98.47.
\]

- Score floor alone (`98.47 ≥ 95`) would pass it, yet **G1 has one duplicate group** and G4 is unevaluated. G1 is **FAIL**; G2 and G3 **PASS**; G4 is **REFERENCE_NOT_READY/INDETERMINATE**.
- Because G1 FAILed, R1 is **`BLOCKED_MANDATORY`** while still persisting G4 as pending. A critical duplicate posting cannot be offset by averages.
- Fixing G1 in R2 while G4 remains pending yields **`INDETERMINATE`** if all other mandatory gates PASS.
- If all gates PASS yet score is 93 < 95, outcome is **`BELOW_SCORE_FLOOR`**. Never edit policy mid-run to pass; changing the floor requires a new approved policy version.

**Questions 6–10:**

- N/A requires **contract applicability, source manifest, scope, decision provenance, timestamps/versions, and evidence** proving out-of-scope status. Unrun rules are **NOT_EVALUATED**, not N/A.
- `gate_results` does not define the expected catalog. The missing fourth gate appears via `expected LEFT JOIN actual` and enters pending.
- Field completeness `9991/10000×100%=99.91%`. **G3 FAILs** because `missing_n=9>0`, despite high completeness.
- `99.8996%` **does not meet** `99.9%`. Never compare rounded display figures to grant PASS.
- Zero duplicates in a 100-row SRS sample does not prove zero duplicates across 100,000 rows; G1 `FULL_CENSUS` requires full checking or policy-approved equivalent proof. Never substitute sample outcomes for census gate semantics.

**Questions 11–16:**

- Missing accuracy: `INDETERMINATE_SCORE`; never renormalize 0.80 if policy requires all six dimensions.
- Missing source must yield **`FRAME/SOURCE_INCOMPLETE`**, never declaring all overall gates PASS based on one arrived source.
- Never add **VND and EUR** variances to cancel out. G2 must check **per currency** with consistent units and authoritative sources.
- `FAIL` has violation evidence; `EVALUATION_ERROR` lacks trustworthy verdict; `NOT_APPLICABLE` has out-of-scope proof. Merging them breaks decision logic and audits.
- A waiver is an approved exception **while the gate still applies**, neither N/A nor PASS. Non-waivable gates have **no valid waiver** within policy.
- After quarantine, full coverage may still fail; report expected/quarantined/published counts, release scope, and reconciliation rules. Never hide defective records from denominators.

**Questions 17–23:**

- Minimum evidence: `run_id, dataset_snapshot_id, policy_version, gate_id, gate_rule_version, scope/grain, metric_name/unit, comparator, threshold, observed_value, expected_scanned_n, scanned_n, evidence_ref, source_manifest_id, as_of, evaluated_at, reason_code`.
- `COUNT(*)` over `GROUP BY tenant,ledger,posting HAVING COUNT(*)>1` gives **duplicate groups**; `SUM(rows_in_group)` gives rows in groups, and `SUM(rows_in_group-1)` gives surplus rows.
- `LEFT JOIN` from expected manifest exposes missing actual rows; missing rows are never PASS.
- `ELIGIBLE_TO_PUBLISH` requires finalized source/policy/manifest, all applicable gates PASS (or evidenced N/A), zero unknowns, complete valid dimension scores, score ≥ floor, and required approvals.
- With 12 expected including 2 N/A: `applicable=10`; `resolved applicable=8+1=9`; coverage `9/10=90%`. Outcome **BLOCKED** due to 1 FAIL, with 1 pending retained.
- Policy V5 requires a new version; published V4 results stay in V4 history. Run shadow V4/V5 on **the same snapshot and cutoff** to compare policy impact rather than claiming data suddenly changed.
- `observed_value=0` lacking evidence/coverage ⇒ **`INDETERMINATE`**, unable to prove full scan.

**Questions 24–30:**

- Track `waiver_count`, `nonwaivable_fail_n`, `gate_failure_rate`, `manifest/measurement coverage`, `reason_codes`, and resolution time.
- `10/10000=0.001` **equals** `LE 0.001`, so it PASSes if coverage and policy hold; `11/10000=0.0011` exceeds it and FAILs.
- Critical zones need **country/tenant/merchant-scoped** gates so a 99% global rate never hides a 94% regional failure.
- Fixing G1 requires tracing raw/source events and grain, fixing source/ingestion duplication, versioning a new snapshot, re-running **all** gates, and reconciling downstream.
- SQL–Java parity requires matching snapshots, policy/rule versions, metric units, threshold comparators, applicability, scanned/expected counts, dimension scores, weights, references, evidence, and final verdicts.
- One FAIL + one timeout ⇒ **`BLOCKED_MANDATORY`** for release; keep the timeout recorded as **indeterminate** on that gate so ops does not lose visibility.
- Passing gates and floor without required approvals ⇒ **not `PUBLISHED`**; use `ELIGIBLE_TECHNICALLY/WAITING_APPROVAL` depending on state model.

## 22. Implementation Checklist

- [ ] Defined **data product, purpose, risk tier, snapshot, grain, tenant/source, and cutoff** prior to scoring.
- [ ] Specified **six DQ dimensions**, score sources, denominators, scopes, and rule versions.
- [ ] Verified `weight≥0`, `sum(weights)=1`, and sufficient coverage/evidence across all required dimensions.
- [ ] Prevented renormalizing away missing dimensions unless policy permits; prevented rounding scores before floor checks.
- [ ] Established hard gates driven by business risk rather than turning every metric into an arbitrary gate.
- [ ] Defined `gate_id`, condition, metric name, comparator, threshold, unit, scope, grain, severity, and owner.
- [ ] Versioned and effective-dated every gate; recorded source/reference snapshots and `as_of`.
- [ ] Separated **expected gates manifest** from **actual measurements**; never inferred expectations from executed rows.
- [ ] Used `LEFT JOIN` so missing measurements become `INDETERMINATE`, never `COALESCE(NULL,0)` to PASS.
- [ ] Verified **scanned_n, expected_n, source manifests, record IDs, and evidence refs**, not counts alone.
- [ ] Separated `PASS/FAIL/NOT_EVALUATED/EVALUATION_ERROR/REFERENCE_NOT_READY/NOT_APPLICABLE`.
- [ ] Accepted N/A only with scope evidence and policy authorization.
- [ ] Enforced **one failing hard gate blocks release** regardless of high weighted score; never offset with points.
- [ ] When zero FAILs yet any required gate is unready, resolved to **INDETERMINATE**.
- [ ] Evaluated **score floor only after** all applicable gates passed; separated `BELOW_SCORE_FLOOR` from gate FAILs.
- [ ] Kept **`ELIGIBLE_TO_PUBLISH` distinct from `PUBLISHED`**; separate approval and publication steps.
- [ ] For rate gates, recorded denominators, sampling designs, and uncertainty; never treated "0 sample defects" as "0 population defects."
- [ ] Checked multi-currency, multi-segment, or multi-partition data per scope before aggregating; never summed across incompatible units.
- [ ] Never dropped defective records from expected denominators to beautify rates/gates; quarantine tracked with lineage and coverage.
- [ ] Governed **non-waivable** gates and scoped, expiring, evidenced waivers; waivers never rewrite FAIL to PASS.
- [ ] Logged **blocking gate IDs, thresholds, observed values, scan coverage, and reference/source IDs** on every decision.
- [ ] Monitored gate FAILs, UNKNOWNs, N/As, manifest drift, dimension scores, producer failures, and waiver trends.
- [ ] Tested boundary cases: `EQ/LE/LT/GE/GT`, `NULL`, expected=0, missing policy, missing dimension, extra measurement, version mismatch, and timeouts.
- [ ] Tested SQL–Java parity and replay from identical snapshots/manifests, builds, and policy versions.
- [ ] Remediated via new snapshots/runs keeping history and `supersedes`; never overwrote raw data or past FAIL events.
- [ ] Distinguished technical DQ verdicts from final business/legal release authorization by approvers.

## Key Takeaways

**Weighted averages describe overall quality under a model; mandatory conditions protect non-compensable requirements.** A snapshot scoring `98.47/100` can still cause harm if it contains a duplicate posting, a wrong account reference, or a missing critical period. Therefore, in **DATA_QUALITY**, design **versioned policies, independent expected gate manifests, full evidence, strict precedence (FAIL → INDETERMINATE → score floor → eligibility)**, and monitor both gates and scores with exact denominators. SQL and Java ensure consistent execution; **data owners, authoritative sources, clear scopes, traceability, and remediation workflows** are what make scoring trustworthy for safe data release and usage decisions.
