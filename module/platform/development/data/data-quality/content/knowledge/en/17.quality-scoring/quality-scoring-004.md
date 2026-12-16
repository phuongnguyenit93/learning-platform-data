# Avoiding Double-Counting Defects Across Multiple Rules

An order record whose `amount_vnd` was entered in the wrong unit may simultaneously fail **"value does not exceed limit"** and **"total amount matches invoice."** If the system deducts points independently for each failed rule, the same business problem gets **penalized twice**. Conversely, if it collapses every alert on the same record into one defect, it can hide **independent** violations such as a bad customer reference, a duplicate order, and late ingestion occurring on the same row.

This is the problem of **avoiding double-counting defects across multiple rules** in **data quality scoring**. The goal is not to make defect counts look "smaller" at all costs, but to **count the exact unit being measured**, preserve evidence for every check, and avoid mis-scoring due to correlated rules.

This lesson belongs to the **Quality Scoring** chapter of the **DATA_QUALITY** module. Learners distinguish **failed check counts**, **confirmed issues**, **impacted records**, and **root-cause incidents**; build justified alert-grouping workflows; design weighted scores and coverage metrics; implement **PostgreSQL/Java 17** code; and practice on 12 records with 7 rules. The material connects evaluation of **completeness, validity, accuracy, consistency, uniqueness, and timeliness** in a realistic pipeline.

**Guiding principle:** Deduplicating counts **never means deleting findings**. Every rule outcome must still be persisted; only the **aggregation and scoring layer** determines which findings represent the same underlying issue.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Correctly distinguish the grains **rule evaluation**, **failed check**, **record-level issue**, **impacted record**, **business entity**, and **root-cause incident**.
2. Explain why **multiple FAILs on the same record** may represent **one issue or multiple distinct issues**, and cannot be inferred from rule names alone.
3. Configure `PASS`, `FAIL`, `NOT_EVALUATED`, and `UNKNOWN` statuses so dependent rules do not cascade one root defect into multiple FAILs.
4. Compute rule pass rates, impacted-record rates, issue counts, and **evaluation coverage** with explicit denominators.
5. Design deduplication keyed by **confirmed `issue_id`**, applying **one penalty per issue** without hiding independent issues.
6. Compute **naive** vs **issue-aware** scores, understanding the limits of `SUM`, `MAX`, `COUNT(DISTINCT)`, and per-dimension aggregation.
7. Write PostgreSQL queries to count FAILs, analyze co-failures, detect overlapping issues, and score rule evaluation rows.
8. Write equivalent Java 17 code preserving `record_id`, `rule_id`, `outcome`, `issue_id`, and versions.
9. Design governance for rule dependencies, idempotency, alert grouping, downstream impact, corrections, and scoring drift monitoring.
10. Solve exercises distinguishing **measurement overlap** from **independent defects**, with full explainability for any published score.

## 2. Five Counting Units Often Confused

A failing check does not always map 1:1 to a **distinct business problem**.

| Unit | Example | Answers |
|---|---|---|
| **Rule evaluation** | R03 checks limit on order O04 in one run | How many checks were executed/planned? |
| **Failed check / rule finding** | R03(O04)=FAIL | Which specific rules failed? |
| **Record-level issue** | `I04_UNIT`: O04 has the wrong unit conversion factor | How many **distinct** problems exist on a record? |
| **Impacted record** | O04 has at least one problem | How many records need handling? |
| **Root-cause incident** | One buggy unit-conversion job corrupted 1,000 orders | How many underlying operational incidents occurred? |

Checks R03 and R04 may produce **two failed checks** on O04 that both point to **one verified issue**. If one root-cause incident corrupts 1,000 records, the **incident** count may be 1, while **impacted records** remain 1,000. Never swap these denominators.

### 2.1. A Many-to-Many Relationship

~~~mermaid
flowchart LR
    R["Record + snapshot"] --> E["Multiple rule evaluations"]
    E --> F["Failed checks"]
    F --> I["Evidenced issues"]
    I --> C["Root-cause incident(s)"]
    I --> S["Record score / data to remediate"]
    F --> A["Audit, drill-down, per-rule KPIs"]
    C --> O["Owner, correction, backfill"]
~~~

One issue may be detected by multiple rules; one rule may detect many issues across records; one record may suffer from multiple independent issues. Neither **"one record = one defect"** nor **"one FAIL = one real defect"** holds in general.

### 2.2. Visualizing the Counts

Suppose `O04` has two findings:

| Record | Rule | Outcome | Confirmed Issue |
|---|---|---|---|
| O04 | Value does not exceed limit | FAIL | I04_UNIT |
| O04 | Amount matches invoice | FAIL | I04_UNIT |

Then:

- **Failed checks** = 2.
- **Distinct issues on O04** = 1.
- **Impacted records** = 1.
- **Root incidents**: Undetermined until root-cause investigation completes.

Counting **2 checks** when evaluating rule performance is right; counting **2 separate business errors** to penalize the record is wrong **when evidence confirms they are the same issue**.

Conversely, `O09` also fails the exact same two rules, yet investigation confirms **an independent limit breach** and **a separate invoice reconciliation error**. `O09` has **2 failed checks, 2 issues, and 1 impacted record**. Auto-grouping O09 like O04 solely because the rule pair matches would hide a real defect.

## 3. Overlap Has Many Causes Beyond Rule Names

| Overlap Type | Example | Reasonable Handling |
|---|---|---|
| **Duplicate rule definition** | Two rules both checking `amount > 0` on the same scope | Governance review; retire or merge redundant rule |
| **Subsumption relationship** | `email_required` and `contact_present` both FAIL on blank email | Inspect dependency, scope, and evidence before grouping |
| **Dependent rule** | NULL amount makes `amount_positive` unevaluable | Record `NOT_EVALUATED`; do **not** emit a secondary FAIL |
| **Same issue, multiple symptoms** | Wrong unit triggers limit error and invoice mismatch | Two findings, one confirmed `issue_id` |
| **Two independent issues on one record** | Bad customer reference **and** late ingestion | Keep both issues; penalize separately |
| **One incident affecting many records** | ETL batch drops a column across 10,000 rows | Still count 10,000 affected records at record scope |
| **Job retries creating duplicate findings** | Same snapshot/rule written twice due to retry | Idempotent upsert or event key |
| **One issue flagged across multiple dimensions** | Wrong unit creates validity and accuracy findings | Keep in both dimension reports; do not double-count in unique-issue count |
| **Shared attribute, different causes** | Amount both exceeds limit and carries wrong invoice ID | Do not merge when two real problems exist |

**Co-occurring FAILs alone never prove a shared cause.** Correlation, co-occurrence, or shared dimension is only a **signal for review**, never a license to delete alerts.

## 4. Rule Statuses: Prevent One Input Defect From Multiplying Into Many FAILs

A quality design should support at least four outcomes:

| Outcome | Exact Meaning | Counted as PASS? | Counted in FAIL Set? |
|---|---|---|---|
| **PASS** | Rule evaluated and passed | Yes | No |
| **FAIL** | Rule evaluated and violated | No | Yes |
| **NOT_EVALUATED** | Cannot/should not be scored because prerequisite failed | **No** | **No** |
| **UNKNOWN** | Evidence, source, or conclusion insufficiently reliable | **No** | **No** |

Example:

~~~mermaid
flowchart TD
    A["Order O02 amount"] --> B{"Is amount present?"}
    B -- "No" --> C["R01 REQUIRED_AMOUNT = FAIL"]
    C --> D["R02 POSITIVE = NOT_EVALUATED"]
    C --> E["R03 LIMIT = NOT_EVALUATED"]
    C --> F["R04 RECON = NOT_EVALUATED"]
    B -- "Yes" --> G{"amount > 0?"}
    G -- "No" --> H["R02 POSITIVE = FAIL"]
    H --> I["R03/R04 = NOT_EVALUATED"]
    G -- "Yes" --> J["Evaluate R03 and R04 per contract"]
~~~

When `amount` is NULL, writing:

~~~sql
-- Avoid when dependent rule lacks prerequisite:
-- CASE WHEN amount IS NULL OR amount <= 0 THEN 'FAIL'
--      ELSE 'PASS' END AS amount_positive
~~~

turns **one missing-amount defect** into **two FAILs** (REQUIRED and POSITIVE), cascading into LIMIT and RECON. Better practice is **separating the prerequisite**:

~~~sql
CASE
    WHEN amount_vnd IS NULL THEN 'NOT_EVALUATED'
    WHEN amount_vnd <= 0 THEN 'FAIL'
    ELSE 'PASS'
END AS amount_positive_outcome
~~~

R01 continues to measure completeness; R02 speaks strictly about the sign of **an existing value**. R03/R04 may depend on R02 passing; if reference invoices are missing or unreliable, they become `NOT_EVALUATED` or `UNKNOWN` per contract, never defaulting to PASS.

### 4.1. A Dependency DAG, Not Fully Independent Rules

Some rules have dependencies:

| Downstream Rule | Prerequisite | When Prerequisite FAILs |
|---|---|---|
| R02 AMOUNT_POSITIVE | R01 REQUIRED_AMOUNT PASS | NOT_EVALUATED |
| R03 AMOUNT_LIMIT | R01 and R02 PASS | NOT_EVALUATED |
| R04 INVOICE_MATCH | R01, R02, and eligible invoice data | NOT_EVALUATED/UNKNOWN with reason |
| R05 CUSTOMER_REFERENCE | Comparable Customer ID | Per dedicated contract |
| R06 UNIQUE_ORDER | Definable business key | If key missing, handled by key completeness rule |
| R07 LOAD_SLA | Both event time and ingestion time present | UNKNOWN if unmeasurable |

**Not every rule stops just because another failed.** For instance, a negative amount does not prevent checking duplicate order keys or ingestion latency. Dependencies must reflect **actual data prerequisites**, never "skip everything after one FAIL."

### 4.2. Never Use NOT_EVALUATED to Inflate Scores

Turning FAIL into NOT_EVALUATED is valid only when **the rule is meaningless or lacks required input**. If R03 can verify an independent limit breach yet skips scoring to lower penalties, that is **hiding errors**, not avoiding double-counting.

Therefore, report **evaluation coverage** and **skipped rule counts** separately with `reason_code` and dependency links. Incompletely evaluated records should never be labeled **fully passing quality**.

## 5. Designing Seven Rules for a Sample Order Dataset

Suppose `orders` has **12 records O01–O12**. Every record is required to run **seven checks** in the same scoring pass over a finalized snapshot.

| Rule ID | Meaning | Quality Dimension | Illustrative Penalty (0–100 Scale) |
|---|---|---|---:|
| **R01** | `amount` must be present | Completeness | **15** |
| **R02** | `amount > 0` when present | Validity | **15** |
| **R03** | `amount` within contractual limit | Validity | **30** |
| **R04** | `amount` matches reference document | Accuracy | **35** |
| **R05** | Customer has valid reference | Referential integrity | **20** |
| **R06** | Unique order business key | Uniqueness | **25** |
| **R07** | Ingested within SLA | Timeliness | **5** |

These penalties are **purely teaching assumptions**, not real-world enterprise standards. A critical financial transaction may assign very different impacts. The goal is to illustrate how **double-counting** happens and how explainable deduplication works.

**Two design notes:**

- `R01 → R02 → R03/R04` form a dependency chain. NULL amount should not mark downstream rules as FAIL. For non-positive amounts, R03/R04 stay `NOT_EVALUATED` under this sample policy.
- When both R03 and R04 FAIL, **do not auto-merge**. Only assign a shared `issue_id` when investigation confirms **the exact same underlying issue**.

## 6. The 12-Record Dataset: Explicit Evaluation Outcomes

Rather than pretending invoice/customer conclusions can be guessed from one amount column, the example supplies **the rule engine outputs and reviewed issue mappings**. This is a simulated teaching dataset, not output from a live production database.

### 6.1. Exception Statuses per Record

All `(record_id, rule_id)` pairs **not listed below are PASS**. `NOT_EVALUATED` rules are tracked separately and are not counted as errors. Each finding carries an `issue_id` assigned by reviewers/contracts based on evidence.

| Record | Failed Rules | NOT_EVALUATED Rules | Confirmed Issue | Explanation |
|---|---|---|---|---|
| **O01** | — | — | — | All 7 rules evaluated and PASS |
| **O02** | R01 | R02, R03, R04 | **I02_AMT_MISSING** | Missing amount; dependent rules skipped |
| **O03** | R02 | R03, R04 | **I03_AMT_NEG** | Non-positive amount |
| **O04** | **R03, R04** | — | **Both: I04_UNIT** | Verified shared unit-conversion defect |
| **O05** | R04 | — | **I05_RECON** | Invoice reconciliation mismatch |
| **O06** | **R05, R07** | — | **I06_REF**, **I06_LATE** | Bad customer reference **and** late ingestion: two issues |
| **O07** | R06 | — | **I07_DUP** | Duplicate business key |
| **O08** | **R05, R06, R07** | — | **I08_REF**, **I08_DUP**, **I08_LATE** | Three verified independent issues |
| **O09** | **R03, R04** | — | **I09_LIMIT**, **I09_RECON** | Same rule pair as O04, yet two independent defects |
| **O10** | — | — | — | All 7 rules evaluated and PASS |
| **O11** | R01 | R02, R03, R04 | **I11_AMT_MISSING** | Missing amount like O02, yet **a different record** |
| **O12** | R07 | — | **I12_LATE** | Late ingestion |

**Key lesson:** R03 and R04 **co-fail on both O04 and O09**. O04 has **one issue** because evidence confirms a shared unit-conversion bug. O09 has **two issues** because reconciliation and limit documents prove two distinct violations. **Identical rule names or patterns do not guarantee identical issues.**

### 6.2. Hand-Counting Evaluation Totals

There are 12 records × 7 rules = **84 planned rule evaluations**.

Per-record breakdown:

| Record | FAILs | NOT_EVALUATED | Distinct Issues | Impacted? |
|---|---:|---:|---:|---|
| O01 | 0 | 0 | 0 | No |
| O02 | 1 | 3 | 1 | Yes |
| O03 | 1 | 2 | 1 | Yes |
| O04 | 2 | 0 | **1** | Yes |
| O05 | 1 | 0 | 1 | Yes |
| O06 | 2 | 0 | **2** | Yes |
| O07 | 1 | 0 | 1 | Yes |
| O08 | 3 | 0 | **3** | Yes |
| O09 | 2 | 0 | **2** | Yes |
| O10 | 0 | 0 | 0 | No |
| O11 | 1 | 3 | 1 | Yes |
| O12 | 1 | 0 | 1 | Yes |
| **Total** | **15** | **8** | **14** | **10 records** |

Thus:

- **FAIL** = 15 checks.
- **NOT_EVALUATED** = 8 checks.
- **PASS** = 84 − 15 − 8 = **61 checks**.
- **Distinct record-level issues** = **14**.
- **Records with at least one FAIL** = **10/12**.
- **Records with zero FAILs and zero skips** = **2/12** (O01 and O10).
- **Records with at least one NOT_EVALUATED** = **3** (O02, O03, O11).

**Never call `15/12 = 125%` a "defect record rate."** 15 is **failed checks**, while 12 is **records**; one record can accumulate multiple failed checks. For impacted-record rate, use **10/12 = 83.33%**.

### 6.3. Reading 15, 14, and 10 Correctly

| Indicator | Count / Ratio | Interpretation |
|---|---:|---|
| Failed-check count | **15** | How many times rules were violated |
| Distinct record-level issue count | **14** | Confirmed distinct issues after evidence-based deduplication |
| Affected-record count | **10** | Records having at least one FAIL |
| Clean fully evaluated records | **2** | Records passing all 7 rules |
| Rule evaluation coverage | **76/84 = 90.48%** | Planned checks that actually resolved to PASS or FAIL |
| Rule-check pass rate among evaluated | **61/76 = 80.26%** | Share of PASS among evaluated checks |
| Affected-record rate | **10/12 = 83.33%** | Share of records with at least one FAIL |

**An 80.26% rule-check pass rate is not a record pass rate.** A record can pass 6/7 rules while failing one critical rule. You cannot swap 10/12 with 15/76, nor sum disparate percentages into a composite score without explicit weights and overlap policy.

### 6.4. Counting FAILs by Rule and Dimension

| Rule | FAIL Count | Records |
|---|---:|---|
| R01 | 2 | O02, O11 |
| R02 | 1 | O03 |
| R03 | 2 | O04, O09 |
| R04 | 3 | O04, O05, O09 |
| R05 | 2 | O06, O08 |
| R06 | 2 | O07, O08 |
| R07 | 3 | O06, O08, O12 |
| **Total** | **15** | Overlaps exist across records |

By dimension:

| Dimension | Related Rules | Distinct Failing Records in Dimension |
|---|---|---:|
| Completeness | R01 | **2** |
| Validity | R02, R03 | **3** |
| Accuracy | R04 | **3** |
| Referential integrity | R05 | **2** |
| Uniqueness | R06 | **2** |
| Timeliness | R07 | **3** |

Summing per-dimension failing records gives **2+3+3+2+2+3=15**, yet only **10 distinct records fail overall**. Because O04 fails in both Validity and Accuracy, and O06/O08 span multiple dimensions, **never sum per-dimension record counts to obtain the global unique failing record count**.

Per-dimension reporting remains essential: deduplicating **composite penalties** does not mean deleting the finding from the affected dimension's dashboard.

## 7. Defining "Same Issue": Use Evidence Instead of Guessing

A trustworthy `issue_id` represents **one describable, remediable problem** at a **defined grain**.

### 7.1. Grouping Criteria

Two findings may be linked only when all key conditions are verified:

1. Same **business object** and compatible snapshot/version.
2. Same **underlying discrepancy** or remediation action—not merely the same field.
3. Confirmed **causal or redundancy link**.
4. Does not mask an **independent** violation.
5. Backed by `evidence_ref`, `resolution_note`, `owner`, or approved governance rule.
6. Grouping remains deterministic across scoring re-runs.

Example **O04**:

- R03 reports amount exceeds limit.
- R04 reports amount mismatches invoice.
- Checking raw values, currency, and transformation logs confirms **the same conversion factor was applied twice**.
- Reviewer links both to **I04_UNIT**.

Example **O09**:

- R03 fails because the amount exceeds the approved contract limit.
- R04 fails because the amount was copied from an unrelated document.
- The two discrepancies have **different evidence and fixes**, so **I09_LIMIT** and **I09_RECON** remain separate.

### 7.2. What If Evidence Is Not Yet Available?

Do not merge two findings merely because they might overlap. Use two tiers:

- `suspected_group_id`: A **candidate group** queued for reviewer investigation.
- `confirmed_issue_id`: An **approved identifier** used for finalized scoring.

Before confirmation, set `issue_link_status=PENDING` and **do not assert a final unique-issue count**. If policy allows, publish a **provisional score/range**: lower score penalizing two separate issues, higher score if confirmed as one. **Never treat the upper bound as guaranteed.**

### 7.3. Never Use Root-Cause Incidents as Record Issues

Suppose ETL bug `INC-123` causes both O02 and O11 to miss amounts:

- There is **1 root incident** = INC-123.
- There are **2 record-level issues** = I02_AMT_MISSING and I11_AMT_MISSING.
- There are **2 impacted records**.

Collapsing them into one table-wide issue and deducting points once would erase affected rows from quality measurement. **Root causes belong in incident management; record issues track per-record quality; coverage tracks population.**

## 8. Scoring a Record With Multiple Failing Rules

There are several ways to aggregate, provided **the formula and scope are published**. For illustration, record scores lie in \([0,100]\), starting from 100, deducting a penalty per independent issue.

### 8.1. Naive Approach: Penalize Every FAIL

Let \(\mathcal{F}_r\) be the set of failed checks on record \(r\), and \(w_j\) be the penalty of rule \(j\).

\[
\mathrm{Score}_{naive}(r)
=\max\left(0,\ 100-\sum_{e\in\mathcal{F}_r}w_{\mathrm{rule}(e)}\right).
\]

For **O04**: R03 deducts 30 and R04 deducts 35:

\[
\mathrm{Score}_{naive}(O04)=100-(30+35)
=\boxed{35}.
\]

Yet we know **both findings belong to one issue `I04_UNIT`**. Deducting 65 points **double-counts one discrepancy**.

### 8.2. Issue-Aware Approach: Each Issue Takes Its Maximum Penalty

Let \(\mathcal{I}_r\) be the set of verified **distinct record issues**. Each issue \(i\) has failed checks \(\mathcal{F}_{r,i}\).

Illustrative scoring rule:

\[
\boxed{
\mathrm{Penalty}(r,i)
=\max_{e\in\mathcal{F}_{r,i}}
w_{\mathrm{rule}(e)}
}
\]

and:

\[
\boxed{
\mathrm{Score}_{issue}(r)
=\max\left(
0,\ 100-
\sum_{i\in\mathcal{I}_r}\mathrm{Penalty}(r,i)
\right)
}.
\]

For O04, where **I04_UNIT** is caught by R03 and R04:

\[
\mathrm{Penalty}(O04,I04\_UNIT)
=\max(30,35)=35.
\]

\[
\mathrm{Score}_{issue}(O04)=100-35=\boxed{65}.
\]

**Do not take MAX across all co-failing checks blindly.** O09 has two distinct confirmed issues, so it still incurs \(30+35=65\), scoring **35**.

### 8.3. Why Choose MAX Over SUM Within an Issue?

`MAX` here models **one consequence detected by multiple checks**, applying the strictest penalty rather than stacking two penalties for the same flaw.

However, this is a **design policy**, not a theorem:

- If R03 and R04 represent **two confirmed independent consequences**, keep two separate issues.
- If one issue creates distinct measurable impacts across dimensions, owners may adopt a **multi-dimensional or capped penalty model** instead of MAX.
- When tracking monetary exposure, avoid **double-counting affected money or customers**.
- Adding rules or changing weights can shift the MAX within an issue. Maintain **rule/weight versions** and regression tests.

### 8.4. Score Comparison Across All 12 Records

| Record | Failed Rules | Naive Penalty | Issue-Aware Penalty | Naive Score | Issue-Aware Score | Notes |
|---|---|---:|---:|---:|---:|---|
| O01 | — | 0 | 0 | **100** | **100** | Fully evaluated |
| O02 | R01 | 15 | 15 | **85** | **85** | 3 rules unevaluated |
| O03 | R02 | 15 | 15 | **85** | **85** | 2 rules unevaluated |
| O04 | R03, R04 | **65** | **35** | **35** | **65** | Same I04_UNIT |
| O05 | R04 | 35 | 35 | **65** | **65** | Single issue |
| O06 | R05, R07 | 25 | 25 | **75** | **75** | Two independent issues |
| O07 | R06 | 25 | 25 | **75** | **75** | Single issue |
| O08 | R05, R06, R07 | 50 | 50 | **50** | **50** | Three independent issues |
| O09 | R03, R04 | **65** | **65** | **35** | **35** | Two independent issues |
| O10 | — | 0 | 0 | **100** | **100** | Fully evaluated |
| O11 | R01 | 15 | 15 | **85** | **85** | 3 rules unevaluated |
| O12 | R07 | 5 | 5 | **95** | **95** | Single issue |
| **Total** | 15 findings | **315** | **285** | **885** | **915** | Sum across 12 records |

Averaging over **all 12 records**:

\[
\overline{S}_{naive}=\frac{885}{12}
=\boxed{73.75},
\quad
\overline{S}_{issue}=\frac{915}{12}
=\boxed{76.25}.
\]

**The 2.50-point difference comes purely from removing the 30-point double penalty on O04.** A higher score **does not mean the data got better**: only the evidenced overlap handling changed.

### 8.5. Important: Scores on Incompletely Evaluated Records Are Provisional

O02, O03, and O11 have `NOT_EVALUATED` rules. Their **85** score is a **partial score over known findings**, not certification that the records achieve 85% quality across every dimension.

Store `score_status=PROVISIONAL` for those records. Taking only the **9 fully evaluated records**, the issue-aware mean is:

\[
\overline{S}_{issue,\ full}
=\frac{660}{9}\approx\boxed{73.33},
\]

representing only **9/12 = 75% record evaluation coverage**. Filtering out hard-to-evaluate records can shift the average **purely due to denominator change**, not data improvement or degradation.

Always publish **sample size, provisional count, rule coverage, and aggregation policy** alongside scores. Strict systems may withhold final scores for `NOT_EVALUATED` records, releasing only **provisional scores + findings + review statuses**.

## 9. Comparing Deduplication Approaches and Their Risks

| Approach | Formula / Idea | Pros | Risks |
|---|---|---|---|
| **Penalize every FAIL** | \(\sum w_{rule}\) | Simple, loses no findings | Double-counts shared issues; biased by rule count |
| **One MAX penalty/record** | \(\max_{FAIL} w\) | Never penalizes a record twice | **Hides** independent issues on O06/O08/O09 |
| **One MAX penalty/issue** | \(\sum_{issue}\max w\) | Avoids double-counting; preserves independent issues | Requires reliable `issue_id` and governance |
| **Per-dimension penalty cap** | e.g., \(\min(cap_d,\sum w_d)\) | Protects against near-duplicate rules within a dimension | May mask multiple independent issues in one dimension |
| **Rule pass / coverage rate** | \(\#PASS/\#evaluated\) | Tracks check execution success | Sensitive to rule count; ignores defect severity |
| **Unique affected record score** | 100 × zero-FAIL records / total records | Very clear at population level | Loses distinction between one minor flaw and many severe flaws |
| **Exposed-value score** | Share of money/objects with evidenced impact | Aligned with business risk | Easy to double-count money; incompatible impact types cannot sum |

**No single deduplication method fits every goal.** If a dashboard asks *"share of defective records,"* `COUNT(DISTINCT record_id)` is right. For *"failed rule checks,"* 15 is right. For *"distinct issues,"* `issue_id` assignment must be evidence-backed. For *"materiality score,"* penalty models and unknown handling must be formally approved.

## 10. Denominators Must Match the Measurement Goal

### 10.1. Do Not Turn Failure Counts Into Record Rates

| Metric | Numerator | Denominator | Lesson Result |
|---|---:|---:|---:|
| **Rule pass rate** | 61 PASS | 61 PASS + 15 FAIL = 76 evaluated checks | **80.26%** |
| **Rule evaluation coverage** | 76 evaluated | 84 planned checks | **90.48%** |
| **Affected-record rate** | 10 records with FAIL | 12 applicable records | **83.33%** |
| **Fully evaluated record share** | 9 records without skips | 12 applicable records | **75.00%** |
| **Confirmed issue count** | 14 distinct `record_id + issue_id` | **No default denominator** | **14 issues** |
| **Known fail-check count** | 15 `record_id + rule_id` FAILs | **No default denominator** | **15 fails** |
| **Issue-aware mean score, all** | 915 total points | 12 records; includes provisional | **76.25 points** |

Depending on policy, `UNKNOWN` and `NOT_EVALUATED` may need dedicated denominators. Never fold them into PASS to boost rates, nor drop them silently without reporting coverage.

### 10.2. Per-Dimension Defect Counts Do Not Sum

If a record fails both validity and accuracy, it appears in **both dimension charts**. That is **correct** because each chart answers a dimension-specific question. However, global unique affected records must take the **UNION over `record_id`**.

For O04:

~~~text
Validity impacted records: + O04
Accuracy impacted records: + O04
Global impacted records: + O04 counted once
Issue-aware penalty: I04_UNIT counted once
Audit trail: keep both R03 FAIL and R04 FAIL
~~~

Never "deduplicate" by deleting O04 from Accuracy; doing so breaks completeness of accuracy reporting.

## 11. Detecting Overlap: Co-Occurrence Alone Cannot Merge

A governance tool can compute **co-failure**: how many records fail two rules simultaneously.

In our dataset:

- R03 and R04 co-fail on **O04 and O09**.
- **Only O04** shares the same `issue_id`.
- **O09** has two independent issues.
- R05 and R07 co-fail on **O06 and O08**, yet both records carry **two separate issues**.

We can compute the **Jaccard overlap** between two rules' failing record sets:

\[
J(R_a,R_b)
=\frac{|\mathrm{FailRecords}(R_a)\cap\mathrm{FailRecords}(R_b)|}
{|\mathrm{FailRecords}(R_a)\cup\mathrm{FailRecords}(R_b)|}.
\]

R03 FAILs on \(\{O04,O09\}\), R04 FAILs on \(\{O04,O05,O09\}\):

\[
J(R03,R04)=\frac{2}{3}\approx\boxed{66.67\%}.
\]

This is a **finding correlation indicator**, **not proof that two rules are equivalent** and **not the duplicate-issue rate**. High overlap can occur when two rules inspect the same attribute while a record still suffers two independent flaws.

### 11.1. What Should an Overlap Matrix Contain?

| Field | Meaning |
|---|---|
| `left_rule/right_rule` | Rule pair under inspection |
| `co_fail_records` | Records failing both rules |
| `same_confirmed_issue_records` | Records where both findings share a confirmed issue |
| `distinct_issue_records` | Records with two separate issues |
| `same_domain` | Do they share field, cohort, or definition? |
| `dependency_type` | Dependent or independent rules? |
| `evidence_ref` | Evidence confirming the relationship |
| `review_status` | PENDING/CONFIRMED/REJECTED |
| `rule_version` | Prevents comparing mismatched versions |

Review **rule pairs that consistently co-fail** to spot duplicate definitions or misconfigured dependencies. However, auto-merging across all records solely on high co-failure increases false negatives in scoring.

## 12. PostgreSQL: Preparing the Rule Results Dataset

Examples run in **a single PostgreSQL session** using **TEMP TABLEs** only, with no production impact. Upstream findings already carry `issue_id` per the simulated dataset contract.

In production, result keys may require `run_id`, `data_snapshot_id`, `rule_version`, `field_path`, `entity_namespace`, or `finding_instance_id`. This lesson assumes **at most one outcome per record × rule within a snapshot**.

~~~sql
CREATE TEMP TABLE dq_demo_records (
    record_id TEXT PRIMARY KEY
);

INSERT INTO dq_demo_records (record_id)
SELECT 'O' || lpad(n::TEXT, 2, '0')
FROM generate_series(1,12) AS g(n);
~~~

Using `lpad` explicitly generates IDs `O01` through `O12` without relying on number formatting syntax.

~~~sql
CREATE TEMP TABLE dq_demo_rules (
    rule_id TEXT PRIMARY KEY,
    dimension TEXT NOT NULL,
    penalty NUMERIC(6,2) NOT NULL
        CHECK (penalty >= 0 AND penalty <= 100)
);

INSERT INTO dq_demo_rules (rule_id,dimension,penalty)
VALUES
('R01','COMPLETENESS',15),
('R02','VALIDITY',15),
('R03','VALIDITY',30),
('R04','ACCURACY',35),
('R05','REFERENTIAL',20),
('R06','UNIQUENESS',25),
('R07','TIMELINESS',5);

CREATE TEMP TABLE dq_demo_overrides (
    record_id TEXT NOT NULL REFERENCES dq_demo_records(record_id),
    rule_id TEXT NOT NULL REFERENCES dq_demo_rules(rule_id),
    outcome TEXT NOT NULL
        CHECK (outcome IN ('FAIL','NOT_EVALUATED')),
    issue_id TEXT,
    reason_code TEXT NOT NULL,
    PRIMARY KEY (record_id,rule_id),
    CHECK (
        (outcome = 'FAIL' AND issue_id IS NOT NULL)
        OR
        (outcome = 'NOT_EVALUATED' AND issue_id IS NULL)
    )
);
~~~

**Exception rows** (15 FAILs and 8 NOT_EVALUATED):

~~~sql
INSERT INTO dq_demo_overrides
    (record_id,rule_id,outcome,issue_id,reason_code)
VALUES
-- O02: missing amount; dependent rules not evaluated.
('O02','R01','FAIL','I02_AMT_MISSING','AMOUNT_NULL'),
('O02','R02','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),
('O02','R03','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),
('O02','R04','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),

-- O03: non-positive amount; R03/R04 ineligible.
('O03','R02','FAIL','I03_AMT_NEG','AMOUNT_NON_POSITIVE'),
('O03','R03','NOT_EVALUATED',NULL,'UPSTREAM_DOMAIN_FAIL'),
('O03','R04','NOT_EVALUATED',NULL,'UPSTREAM_DOMAIN_FAIL'),

-- O04: two rules detect the SAME confirmed issue.
('O04','R03','FAIL','I04_UNIT','AMOUNT_EXCEEDS_LIMIT'),
('O04','R04','FAIL','I04_UNIT','INVOICE_MISMATCH'),

-- O05: one independent reconciliation issue.
('O05','R04','FAIL','I05_RECON','INVOICE_MISMATCH'),

-- O06: two independent issues.
('O06','R05','FAIL','I06_REF','CUSTOMER_REFERENCE'),
('O06','R07','FAIL','I06_LATE','LATE_INGESTION'),

('O07','R06','FAIL','I07_DUP','DUPLICATE_BUSINESS_KEY'),

-- O08: three independent issues.
('O08','R05','FAIL','I08_REF','CUSTOMER_REFERENCE'),
('O08','R06','FAIL','I08_DUP','DUPLICATE_BUSINESS_KEY'),
('O08','R07','FAIL','I08_LATE','LATE_INGESTION'),

-- O09: same rule pair as O04, but TWO issues.
('O09','R03','FAIL','I09_LIMIT','AMOUNT_EXCEEDS_LIMIT'),
('O09','R04','FAIL','I09_RECON','INVOICE_MISMATCH'),

-- O11: missing amount on a DIFFERENT record from O02.
('O11','R01','FAIL','I11_AMT_MISSING','AMOUNT_NULL'),
('O11','R02','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),
('O11','R03','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),
('O11','R04','NOT_EVALUATED',NULL,'UPSTREAM_REQUIRED_FAIL'),

('O12','R07','FAIL','I12_LATE','LATE_INGESTION');
~~~

**Why not store only FAILs?** Storing only failures makes it impossible to distinguish **PASS** from **unexecuted/errored**. Here a manifest guarantees **all 84 checks exist**, so we materialize the 84 pairs and **apply overrides**. Production requires an **execution manifest** and job statuses—never default absent pairs to PASS without proof the rule actually ran.

### 12.1. Materializing 84 Outcomes From the Finalized Scope

~~~sql
CREATE TEMP VIEW dq_demo_rule_evals AS
SELECT
    r.record_id,
    q.rule_id,
    q.dimension,
    q.penalty,
    COALESCE(o.outcome, 'PASS') AS outcome,
    CASE WHEN o.outcome = 'FAIL'
         THEN o.issue_id
         ELSE NULL
    END AS issue_id,
    o.reason_code
FROM dq_demo_records AS r
CROSS JOIN dq_demo_rules AS q
LEFT JOIN dq_demo_overrides AS o
  ON o.record_id = r.record_id
 AND o.rule_id = q.rule_id;

SELECT
    record_id, rule_id, outcome, issue_id
FROM dq_demo_rule_evals
WHERE record_id IN ('O04','O09')
ORDER BY record_id, rule_id;
~~~

Both O04 and O09 fail R03 and R04, yet O04's `issue_id`s **match**, whereas O09's **differ**. Count issues by **`(record_id,issue_id)`**, not `COUNT(DISTINCT rule_id)`.

If a real application lets one rule emit multiple findings on one row, extend the key to `record_id,rule_id,field_path,instance_id` or the appropriate grain; this example **does not assume** every rule maps to a single field.

## 13. PostgreSQL: Failed Checks, Issues, and Affected Records

A single query can publish **multiple denominators** without confusing them:

~~~sql
SELECT
    COUNT(*) AS planned_checks,
    COUNT(*) FILTER (
        WHERE outcome = 'PASS'
    ) AS passed_checks,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS failed_checks,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
    ) AS not_evaluated_checks,
    COUNT(DISTINCT record_id) AS record_count,
    COUNT(DISTINCT record_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS affected_records,
    COUNT(DISTINCT (record_id,issue_id)) FILTER (
        WHERE outcome = 'FAIL'
    ) AS distinct_record_issues,
    COUNT(DISTINCT record_id) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
    ) AS records_with_skips,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*),0), 2
    ) AS rule_evaluation_coverage_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'PASS'
        ) / NULLIF(COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ),0), 2
    ) AS rule_check_pass_rate_pct,
    ROUND(
        100.0 * COUNT(DISTINCT record_id) FILTER (
            WHERE outcome = 'FAIL'
        ) / NULLIF(COUNT(DISTINCT record_id),0), 2
    ) AS affected_record_rate_pct
FROM dq_demo_rule_evals;
~~~

Result:

| planned_checks | passed_checks | failed_checks | not_evaluated_checks | record_count | affected_records | distinct_record_issues | records_with_skips |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **84** | **61** | **15** | **8** | **12** | **10** | **14** | **3** |

Rates:

| rule_evaluation_coverage_pct | rule_check_pass_rate_pct | affected_record_rate_pct |
|---:|---:|---:|
| **90.48** | **80.26** | **83.33** |

**PostgreSQL note:** `COUNT(DISTINCT (record_id,issue_id))` counts distinct record–issue tuples. FAIL findings here require non-NULL `issue_id`. If real data has unconfirmed `issue_id`s, **never exclude them and treat them as non-defects**; report `pending_issue_link_count` or an interval per review policy.

### 13.1. FAIL Count per Rule

~~~sql
SELECT
    rule_id, dimension,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS fail_count,
    COUNT(*) FILTER (
        WHERE outcome = 'PASS'
    ) AS pass_count,
    COUNT(*) FILTER (
        WHERE outcome = 'NOT_EVALUATED'
    ) AS skipped_count
FROM dq_demo_rule_evals
GROUP BY rule_id,dimension
ORDER BY rule_id;
~~~

Result:

| Rule | FAIL | PASS | NOT_EVALUATED |
|---|---:|---:|---:|
| R01 | 2 | 10 | 0 |
| R02 | 1 | 9 | 2 |
| R03 | 2 | 7 | 3 |
| R04 | 3 | 6 | 3 |
| R05 | 2 | 10 | 0 |
| R06 | 2 | 10 | 0 |
| R07 | 3 | 9 | 0 |

**Sanity check:** FAIL column sums to 15, PASS to 61, NOT_EVALUATED to 8. Every rule is measured fairly over its evaluable checks; only the composite record score applies the issue-aware policy.

### 13.2. Reporting Impacted Records per Dimension

~~~sql
SELECT
    dimension,
    COUNT(DISTINCT record_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS affected_records_in_dimension
FROM dq_demo_rule_evals
GROUP BY dimension
ORDER BY dimension;
~~~

Results: Completeness 2, Validity 3, Accuracy 3, Referential 2, Uniqueness 2, and Timeliness 3. **Total is 15 record–dimension hits**, yet only **10 global records**. Never sum those numbers to compute an overall defect-record rate.

## 14. PostgreSQL: Detecting Co-Failures and Verifying Real Issues

Self-join across FAIL rows on the **same record**:

~~~sql
SELECT
    a.rule_id AS left_rule,
    b.rule_id AS right_rule,
    COUNT(*) AS co_fail_records,
    COUNT(*) FILTER (
        WHERE a.issue_id = b.issue_id
    ) AS same_confirmed_issue_records,
    COUNT(*) FILTER (
        WHERE a.issue_id <> b.issue_id
    ) AS different_issue_records
FROM dq_demo_rule_evals AS a
JOIN dq_demo_rule_evals AS b
  ON a.record_id = b.record_id
 AND a.rule_id < b.rule_id
WHERE a.outcome = 'FAIL'
  AND b.outcome = 'FAIL'
GROUP BY a.rule_id,b.rule_id
ORDER BY co_fail_records DESC, left_rule, right_rule;
~~~

Partial result:

| left_rule | right_rule | co_fail_records | same_confirmed_issue_records | different_issue_records |
|---|---|---:|---:|---:|
| **R03** | **R04** | **2** | **1** | **1** |
| R05 | R07 | 2 | 0 | 2 |
| R05 | R06 | 1 | 0 | 1 |
| R06 | R07 | 1 | 0 | 1 |

**Key takeaway:** R03–R04 co-fail on **2 records**, yet share the same issue on only **1 record**. Auto-merging every R03+R04 pair would mask **I09_LIMIT or I09_RECON**.

If `issue_id` were auto-generated from `rule_id` without evidence, this query would create only an **illusion of deduplication**. Confirming shared issues requires `review_status`, `evidence_ref`, `approved_by`, and `mapping_version`.

### 14.1. Preserving the Issue List for Investigation

~~~sql
SELECT
    record_id, issue_id,
    COUNT(*) AS failed_checks_covered,
    ARRAY_AGG(rule_id ORDER BY rule_id) AS rule_ids,
    MAX(penalty) AS issue_penalty
FROM dq_demo_rule_evals
WHERE outcome = 'FAIL'
GROUP BY record_id,issue_id
ORDER BY record_id,issue_id;
~~~

O04 returns **one issue `I04_UNIT`**, `rule_ids={R03,R04}`, and penalty **35**. O09 returns **two separate issues**, `I09_LIMIT` (30) and `I09_RECON` (35).

This grouping **never deletes** rule FAIL rows: reviewers can still trace by `rule_id`. It only aggregates to compute issue-level penalties.

## 15. PostgreSQL: Computing Naive and Issue-Aware Scores

Using the finalized rule data; each issue takes the **MAX penalty across its failed checks**, then **SUMs independent issues** within each record.

~~~sql
CREATE TEMP VIEW dq_demo_record_scores AS
WITH naive_penalties AS (
    SELECT
        record_id,
        SUM(penalty) AS naive_penalty
    FROM dq_demo_rule_evals
    WHERE outcome = 'FAIL'
    GROUP BY record_id
),
per_issue AS (
    SELECT
        record_id, issue_id,
        MAX(penalty) AS issue_penalty
    FROM dq_demo_rule_evals
    WHERE outcome = 'FAIL'
    GROUP BY record_id,issue_id
),
issue_penalties AS (
    SELECT
        record_id,
        SUM(issue_penalty) AS issue_aware_penalty
    FROM per_issue
    GROUP BY record_id
),
coverage AS (
    SELECT
        record_id,
        COUNT(*) FILTER (
            WHERE outcome = 'NOT_EVALUATED'
        ) AS skipped_rules
    FROM dq_demo_rule_evals
    GROUP BY record_id
)
SELECT
    r.record_id,
    COALESCE(n.naive_penalty,0) AS naive_penalty,
    COALESCE(i.issue_aware_penalty,0) AS issue_aware_penalty,
    GREATEST(
        0::NUMERIC, 100::NUMERIC -
        COALESCE(n.naive_penalty,0)
    ) AS naive_score,
    GREATEST(
        0::NUMERIC, 100::NUMERIC -
        COALESCE(i.issue_aware_penalty,0)
    ) AS issue_aware_score,
    c.skipped_rules,
    CASE WHEN c.skipped_rules > 0
         THEN 'PROVISIONAL'
         ELSE 'FULLY_EVALUATED'
    END AS score_status
FROM dq_demo_records AS r
LEFT JOIN naive_penalties AS n
  ON n.record_id = r.record_id
LEFT JOIN issue_penalties AS i
  ON i.record_id = r.record_id
LEFT JOIN coverage AS c
  ON c.record_id = r.record_id;

SELECT *
FROM dq_demo_record_scores
ORDER BY record_id;
~~~

Abbreviated result:

| Record | naive_score | issue_aware_score | skipped_rules | score_status |
|---|---:|---:|---:|---|
| O01 | 100 | 100 | 0 | FULLY_EVALUATED |
| O02 | 85 | 85 | 3 | PROVISIONAL |
| O03 | 85 | 85 | 2 | PROVISIONAL |
| O04 | **35** | **65** | 0 | FULLY_EVALUATED |
| O05 | 65 | 65 | 0 | FULLY_EVALUATED |
| O06 | 75 | 75 | 0 | FULLY_EVALUATED |
| O07 | 75 | 75 | 0 | FULLY_EVALUATED |
| O08 | 50 | 50 | 0 | FULLY_EVALUATED |
| O09 | 35 | 35 | 0 | FULLY_EVALUATED |
| O10 | 100 | 100 | 0 | FULLY_EVALUATED |
| O11 | 85 | 85 | 3 | PROVISIONAL |
| O12 | 95 | 95 | 0 | FULLY_EVALUATED |

### 15.1. Aggregation and Coverage

~~~sql
SELECT
    COUNT(*) AS records_total,
    COUNT(*) FILTER (
        WHERE score_status = 'FULLY_EVALUATED'
    ) AS fully_evaluated_records,
    COUNT(*) FILTER (
        WHERE score_status = 'PROVISIONAL'
    ) AS provisional_records,
    SUM(naive_penalty) AS naive_penalty_total,
    SUM(issue_aware_penalty) AS issue_penalty_total,
    ROUND(AVG(naive_score),2) AS naive_mean_all,
    ROUND(AVG(issue_aware_score),2) AS issue_mean_all,
    ROUND(AVG(issue_aware_score) FILTER (
        WHERE score_status = 'FULLY_EVALUATED'
    ),2) AS issue_mean_full_only,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE score_status = 'FULLY_EVALUATED'
        ) / NULLIF(COUNT(*),0), 2
    ) AS record_evaluation_coverage_pct
FROM dq_demo_record_scores;
~~~

Result:

| records_total | fully_evaluated_records | provisional_records | naive_penalty_total | issue_penalty_total | naive_mean_all | issue_mean_all | issue_mean_full_only | record_evaluation_coverage_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **12** | **9** | **3** | **315** | **285** | **73.75** | **76.25** | **73.33** | **75.00** |

The all-record mean **76.25 is illustrative only**, because three records still have unevaluated rules. Any system requiring final scores only on eligible records must define clear policy; never display `76.25 = certified quality of all 12 records`.

### 15.2. Why Does SQL Take MAX per Issue Instead of COUNT(DISTINCT rule_id)?

`COUNT(DISTINCT rule_id)` on O04 is **2**, because two rules differ. `COUNT(DISTINCT issue_id)` on O04 is **1**, because both share one verified issue. However, `COUNT(DISTINCT issue_id)` across a dataset where issue IDs are **not globally unique** risks colliding issues across records. Thus our grain is **`(record_id,issue_id)`**.

Nor can you replace `MAX(penalty)` with `SUM(DISTINCT penalty)`: if two independent issues happen to carry the same penalty, `SUM(DISTINCT)` would **silently drop one issue**. Always **deduplicate by issue identity first**, then apply the aggregation function.

## 16. Java 17: Reproducing 84 Evaluations and Issue-Aware Scores

This Java 17 program takes **12 records**, **7 rules**, and **23 overrides** (15 FAIL, 8 NOT_EVALUATED). Unlisted pairs default to PASS **only because the lesson's manifest guarantees all 84 checks ran**. Never make that assumption on production logs where job failures can drop rows.

The program uses:

- `Map<Key, Override>` for record–rule outcome lookup.
- `Map<IssueKey,Integer>` to compute the **maximum penalty per issue**.
- `Set<String>` to count **impacted records**.
- `Map<String,Integer>` to sum penalties per record.
- `skipCount` to flag `PROVISIONAL`.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.IntStream;

public final class DeduplicatedQualityScoring {
    enum Outcome { PASS, FAIL, NOT_EVALUATED, UNKNOWN }

    record Rule(String id, String dimension, int penalty) {}
    record Key(String recordId, String ruleId) {}
    record IssueKey(String recordId, String issueId) {}

    record RuleOverride(
        String recordId,
        String ruleId,
        Outcome outcome,
        String issueId
    ) {}

    static RuleOverride fail(
            String record, String rule, String issue) {
        return new RuleOverride(
            record, rule, Outcome.FAIL, issue);
    }

    static RuleOverride skip(String record, String rule) {
        return new RuleOverride(
            record, rule, Outcome.NOT_EVALUATED, null);
    }

    static int get(Map<String, Integer> map, String key) {
        return map.getOrDefault(key, 0);
    }

    public static void main(String[] args) {
        List<String> records = IntStream.rangeClosed(1, 12)
            .mapToObj(n -> String.format(
                Locale.ROOT, "O%02d", n))
            .toList();

        List<Rule> rules = List.of(
            new Rule("R01", "COMPLETENESS", 15),
            new Rule("R02", "VALIDITY", 15),
            new Rule("R03", "VALIDITY", 30),
            new Rule("R04", "ACCURACY", 35),
            new Rule("R05", "REFERENTIAL", 20),
            new Rule("R06", "UNIQUENESS", 25),
            new Rule("R07", "TIMELINESS", 5)
        );

        List<RuleOverride> overrides = List.of(
            fail("O02","R01","I02_AMT_MISSING"),
            skip("O02","R02"),
            skip("O02","R03"),
            skip("O02","R04"),

            fail("O03","R02","I03_AMT_NEG"),
            skip("O03","R03"),
            skip("O03","R04"),

            fail("O04","R03","I04_UNIT"),
            fail("O04","R04","I04_UNIT"),

            fail("O05","R04","I05_RECON"),

            fail("O06","R05","I06_REF"),
            fail("O06","R07","I06_LATE"),

            fail("O07","R06","I07_DUP"),

            fail("O08","R05","I08_REF"),
            fail("O08","R06","I08_DUP"),
            fail("O08","R07","I08_LATE"),

            fail("O09","R03","I09_LIMIT"),
            fail("O09","R04","I09_RECON"),

            fail("O11","R01","I11_AMT_MISSING"),
            skip("O11","R02"),
            skip("O11","R03"),
            skip("O11","R04"),

            fail("O12","R07","I12_LATE")
        );

        Map<Key, RuleOverride> overridesByKey = new HashMap<>();
        for (RuleOverride override : overrides) {
            Key key = new Key(
                override.recordId(), override.ruleId());
            if (overridesByKey.putIfAbsent(key, override)
                    != null) {
                throw new IllegalArgumentException(
                    "Duplicate rule outcome: " + key);
            }
            if (override.outcome() == Outcome.FAIL
                    && override.issueId() == null) {
                throw new IllegalArgumentException(
                    "Confirmed FAIL requires issue ID");
            }
        }

        int plannedChecks = 0, passChecks = 0;
        int failChecks = 0, skipChecks = 0;
        Set<String> impactedRecords = new HashSet<>();
        Map<String, Integer> naivePenalties =
            new HashMap<>();
        Map<String, Integer> skipsByRecord =
            new HashMap<>();
        Map<IssueKey, Integer> maxPenaltyByIssue =
            new LinkedHashMap<>();

        for (String record : records) {
            for (Rule rule : rules) {
                plannedChecks++;
                Key key = new Key(record, rule.id());
                RuleOverride override = overridesByKey.get(key);
                Outcome outcome = override == null
                    ? Outcome.PASS : override.outcome();

                switch (outcome) {
                    case PASS -> passChecks++;
                    case FAIL -> {
                        failChecks++;
                        impactedRecords.add(record);
                        naivePenalties.merge(
                            record, rule.penalty(), Integer::sum);
                        IssueKey issue = new IssueKey(
                            record, override.issueId());
                        maxPenaltyByIssue.merge(
                            issue, rule.penalty(), Math::max);
                    }
                    case NOT_EVALUATED -> {
                        skipChecks++;
                        skipsByRecord.merge(
                            record, 1, Integer::sum);
                    }
                    case UNKNOWN -> throw
                        new IllegalStateException(
                            "Resolve UNKNOWN separately");
                }
            }
        }

        // Sum penalties across distinct issues.
        Map<String, Integer> issuePenalties =
            new HashMap<>();
        for (var entry : maxPenaltyByIssue.entrySet()) {
            issuePenalties.merge(
                entry.getKey().recordId(),
                entry.getValue(),
                Integer::sum);
        }

        int totalNaiveScore = 0;
        int totalIssueScore = 0;
        int fullyEvaluatedCount = 0;
        int fullIssueScoreSum = 0;

        for (String record : records) {
            int naive = Math.max(
                0, 100 - get(naivePenalties, record));
            int issueAware = Math.max(
                0, 100 - get(issuePenalties, record));
            int skips = get(skipsByRecord, record);
            String status = skips == 0
                ? "FULLY_EVALUATED" : "PROVISIONAL";

            totalNaiveScore += naive;
            totalIssueScore += issueAware;
            if (skips == 0) {
                fullyEvaluatedCount++;
                fullIssueScoreSum += issueAware;
            }

            System.out.printf(Locale.ROOT,
                "%s naive=%d issue_aware=%d skips=%d status=%s%n",
                record, naive, issueAware, skips, status);
        }

        int planned = records.size() * rules.size();
        if (planned != plannedChecks ||
                plannedChecks !=
                    passChecks + failChecks + skipChecks) {
            throw new IllegalStateException(
                "Rule count reconciliation failed");
        }

        System.out.printf(Locale.ROOT,
            "checks=%d PASS=%d FAIL=%d SKIP=%d "
                + "issues=%d impacted_records=%d/%d%n",
            plannedChecks, passChecks, failChecks,
            skipChecks, maxPenaltyByIssue.size(),
            impactedRecords.size(), records.size());

        System.out.printf(Locale.ROOT,
            "evaluation_coverage=%.2f%% "
                + "check_pass_rate=%.2f%% "
                + "affected_record_rate=%.2f%%%n",
            100.0 * (passChecks+failChecks) / plannedChecks,
            100.0 * passChecks / (passChecks+failChecks),
            100.0 * impactedRecords.size() / records.size());

        System.out.printf(Locale.ROOT,
            "mean_naive=%.2f mean_issue=%.2f "
                + "mean_issue_full_only=%.2f "
                + "full_records=%d/%d%n",
            totalNaiveScore / (double) records.size(),
            totalIssueScore / (double) records.size(),
            fullIssueScoreSum / (double) fullyEvaluatedCount,
            fullyEvaluatedCount, records.size());
    }
}
~~~

Abbreviated output:

~~~text
O01 naive=100 issue_aware=100 skips=0 status=FULLY_EVALUATED
O02 naive=85 issue_aware=85 skips=3 status=PROVISIONAL
O03 naive=85 issue_aware=85 skips=2 status=PROVISIONAL
O04 naive=35 issue_aware=65 skips=0 status=FULLY_EVALUATED
O05 naive=65 issue_aware=65 skips=0 status=FULLY_EVALUATED
O06 naive=75 issue_aware=75 skips=0 status=FULLY_EVALUATED
O07 naive=75 issue_aware=75 skips=0 status=FULLY_EVALUATED
O08 naive=50 issue_aware=50 skips=0 status=FULLY_EVALUATED
O09 naive=35 issue_aware=35 skips=0 status=FULLY_EVALUATED
O10 naive=100 issue_aware=100 skips=0 status=FULLY_EVALUATED
O11 naive=85 issue_aware=85 skips=3 status=PROVISIONAL
O12 naive=95 issue_aware=95 skips=0 status=FULLY_EVALUATED
checks=84 PASS=61 FAIL=15 SKIP=8 issues=14 impacted_records=10/12
evaluation_coverage=90.48% check_pass_rate=80.26% affected_record_rate=83.33%
mean_naive=73.75 mean_issue=76.25 mean_issue_full_only=73.33 full_records=9/12
~~~

### 16.1. Why Use `Map<IssueKey,Integer>`?

Penalties are **aggregated via `Math.max` on the exact `(record_id,issue_id)` key**, so:

- O04 with R03/R04 sharing I04_UNIT gets one penalty **35**.
- O09 with I09_LIMIT and I09_RECON gets two penalties **30 + 35**.
- O06 with I06_REF and I06_LATE gets **20 + 5**.
- O08 with three issues gets **20 + 25 + 5**.

Using `Map<String,Integer>` keyed only by `record_id` and taking MAX would **hide independent issues**. Keying only by `issue_id` when IDs can repeat across sources/records would **wrongly merge separate records**.

### 16.2. Scaling to Large Datasets

The example uses in-memory `List` and `Map`; production needs:

- A normalized **rule evaluation table** keyed by `run_id, record_id, rule_id, rule_version`.
- A separate **issue linkage table** for many-to-many governance rather than temporary in-code variables.
- **Idempotency** on retries/replays: the same finding must never be added twice.
- Support for `UNKNOWN`, `SKIPPED`, and `FAILED_TO_EXECUTE` per manifest instead of defaulting missing events to PASS.
- Keyed batch SQL, incremental aggregation, or stream processing with a **retract/correct** strategy when issue links change.
- **Versioned weights and scopes**; changing a weight must never silently mutate finalized scores.
- **Golden test cases** covering shared issues, independent issues, NULLs, cross-dimension findings, retries, late arrivals, and retroactive fixes.

## 17. Schema Design for Finding–Issue Linkage Governance

Once a system outgrows an exercise, do not simply stuff `issue_id` onto result rows without review history.

A relational model can include:

~~~text
dq_rule_evaluation
  (evaluation_id, run_id, record_id, rule_id, rule_version,
   outcome, evaluated_at, reason_code, evidence_ref)

dq_issue
  (issue_id, issue_grain, record_id, issue_type,
   status, confirmed_at, confirmed_by,
   owner, root_cause_id, correction_ref)

dq_finding_issue_link
  (evaluation_id, issue_id, link_status,
   link_reason, evidence_ref, linked_at, link_version)

dq_score
  (record_id, data_snapshot_id, score_policy_version,
   rule_catalog_version, issue_link_snapshot_id,
   known_score, score_status, evaluated_at, result_version)
~~~

### 17.1. Why Use a Separate Link Table?

A finding may:

- Be linked to the wrong issue during initial triage.
- Be split into **two independent issues** after investigation.
- Be confirmed as a symptom of another existing issue.
- Be marked `FALSE_ALARM` due to a misconfigured rule.
- Need **change timestamps** without overwriting history.

When finding–issue mappings change, scores must be **recomputed from the new issue-link snapshot**, producing a new `result_version`. Never modify a published score without distinguishing whether it shifted due to **data changes**, **rule changes**, **weight changes**, or **grouping changes**.

### 17.2. Keys Must Match the Grain

In the example, `record_id` is unique within a dataset. In production, an `order_id` can repeat across tenants/sources or have multiple CDC versions.

A safer key is:

\[
(\text{data\_snapshot},\text{tenant},\text{source},
\text{business\_key},\text{record\_version}).
\]

`issue_id` must live in an **explicit namespace**, or use `(record_key,local_issue_id)` to avoid collisions. When scoring at the entity grain (e.g., customer) rather than raw records, state clearly when multiple source records for one entity are counted once.

**No single key fits every pipeline.** Choose based on goal: record score, entity score, partition score, table score, or system score.

## 18. Dimension Scoring Without Multiplying Impact

Many scoring models compute six separate dimension scores (completeness, validity, accuracy, consistency, uniqueness, timeliness) and then an **overall score**.

This works if governed by a clear contract:

1. **Per-dimension scores** explain which rules failed in that dimension.
2. **Overall score** never sums dimension counts as if they were independent.
3. **Cross-dimension issues** are linked to avoid penalizing the same impact multiple times.
4. **Truly independent issues** remain preserved.

For example, `I04_UNIT` triggers R03/Validity and R04/Accuracy. A dashboard can still show:

~~~text
O04 — Validity: R03 FAIL
O04 — Accuracy: R04 FAIL
O04 — Unique issue: I04_UNIT
O04 — Overall penalty (issue-aware): 35
~~~

If overall score is defined as a weighted average of dimensions, a cross-dimension issue **can affect two components**, which is a **different model** from this lesson's issue-aware MAX. Never claim it avoids double-counting unless weights, correlation constraints, and impacts have been evaluated and tested.

### 18.1. Dimension Weights Must Not Be Arbitrary

For example:

\[
S_{\mathrm{overall}}=\sum_{d=1}^{D}\alpha_d\,S_d,
\quad
\alpha_d\ge0,\quad\sum_d\alpha_d=1.
\]

This is a **weighted average**, not a guarantee against cross-dimension overlap. If one issue lowers two \(S_d\) simultaneously, the overall score drops through both terms. That **may be valid if they measure distinct impacts**, but if they are merely two symptoms of the same discrepancy, revisit the model.

An alternative is **issue-aware penalties** as in Section 8 paired with a **dimension coverage table**, giving a non-double-counted composite score without losing diagnostic detail.

## 19. Business Impact: Monetary Exposure Must Not Sum per Finding

A similar mistake happens when aggregating **affected monetary value**.

Suppose `I04_UNIT` distorts an amount by **2,000,000 VND** on O04:

- R03 flags limit breach, recording `estimated_impact_vnd=2,000,000`.
- R04 flags reconciliation mismatch, also recording `estimated_impact_vnd=2,000,000`.

Summing by finding causes the dashboard to report **4,000,000 VND** for **one confirmed discrepancy**. Aggregate impact by **distinct issue/business object or disjoint transaction set**, never by rule count.

Conversely, O08 has three issues: customer reference, duplicate key, and late ingestion. **Do not arbitrarily add three "impacts"** if the same monetary amount is exposed across all three. Before aggregating, determine:

- Grain of impact: invoice, cash flow, customer, report, or incident?
- `impact_type`: monetary variance, latency, compliance risk, or entity count?
- Was this monetary amount already counted under another issue?
- Is there **overlap among affected object sets**?
- Does the figure represent **realized loss**, **exposure**, **estimate**, or **severity**?
- Do evidence and certainty allow summation?

For high-stakes data, maintain multiple impact indicators **in their own units** rather than inventing an unverified "total dollar risk" score.

## 20. Consequences of Adding or Removing a Rule

A quality score should not jump unexpectedly just because the catalog gained a rule **similar to an existing one**.

Example:

- V1: O04 fails R03 (penalty 30) → score 70.
- V2 adds R04, which detects the **same I04_UNIT**, penalty 35.
- Naive sum: score plunges to **35** even though the underlying defect did not change.
- Issue-aware MAX: score drops from 70 to **65**, because policy adopts the **larger penalty of the new rule**.

Notice the issue-aware score **still changed**. That reminds us `MAX rule weight per issue` **is not strictly invariant to adding rules**; it only prevents **summing two penalties**. To keep scores invariant when adding an equivalent detector, govern **issue severity independently of rule counts**, e.g., a data-owner-approved penalty table keyed by `issue_type`.

### 20.1. Advanced Model: Penalty by Issue Type

One option:

\[
\mathrm{Penalty}(r,i)
= \mathrm{SeverityWeight}(\mathrm{issue\_type}(i)),
\]

instead of \(\max w_{rule}\). For example, `WRONG_CURRENCY_UNIT` carries a fixed penalty of 35 regardless of whether one or five rules catch it. Adding a redundant detector leaves the **score unchanged** when issue type, severity, and evidence are unchanged.

Trade-offs:

- Requires an **issue-type taxonomy** and severity criteria.
- May require weighting by **actual case impact**.
- Findings without a classified issue type cannot be assigned an exact penalty yet.
- Taxonomy or weight updates require versioning, migration, and backtesting.

**Pick one consistent model per KPI.** Never switch from max-per-rule to type-weight mid-series without marking a methodology break.

## 21. Monitoring the Quality of the Scoring System Itself

A dashboard should report **multiple KPI layers** instead of a lone 76.25.

| KPI | Definition | What to Watch For |
|---|---|---|
| **Planned check count** | Records × rules scheduled per manifest | Catalog changes shift denominator |
| **Rule evaluation coverage** | (PASS + FAIL) / planned checks | Skipped rules or unrun jobs |
| **Failed-check count** | Total FAILs by run, rule, scope | Findings may rise simply from adding detectors |
| **Distinct issue count** | Confirmed distinct `(record, issue)` | Depends on issue-linking quality |
| **Affected-record count/rate** | Distinct records with FAIL / applicable records | Never sum across dimensions |
| **Rule overlap rate** | Co-FAIL pairs, same-issue vs distinct-issue | Governance signal, never auto-merge |
| **Provisional-score share** | Records with skips/unknowns / total | High score yet incompletely measured |
| **Naive vs issue-aware delta** | Mean or total penalty difference from grouping | Sharp jumps can indicate redundant rules |
| **Unlinked finding rate** | FAILs lacking confirmed issue / total FAILs | Cannot score by issue without evidence |
| **Issue-link correction rate** | Issue links split/merged after review | Measures adjudication quality |
| **Score distribution drift** | P50/P90, distribution by segment/version | Did data or methodology change? |
| **Critical issue coverage** | Critical issues reviewed/evaluated / expected | Avoid missing dangerous cases |
| **Root incident duplication** | Multiple tickets for same root cause | Group incidents; do not delete record issues |
| **Downstream retest rate** | Remediations re-checked / remediations applied | Safeguards post-fix impact |

**Never rely on `average_score` alone to pass a pipeline.** A high score can hide a critical defect in a small slice. Enforce **hard gates** for critical rules per policy—for instance, blocking payment publication when business keys duplicate or beneficiary accounts cannot be resolved.

### 21.1. Scoring Anomalies Can Be Measurement Bugs

If the mean score jumps suddenly after adding a rule:

- Downstream rules might be hitting **NOT_EVALUATED** on many rows.
- Issue-linking might have erroneously merged independent errors.
- A quality dimension might have been excluded from scope without updating denominators.
- A source partition containing high-error records might have gone missing.
- Real corrections might have genuinely improved data quality.
- `score_policy_version`, `rule_version`, `weight_version`, or `baseline cohort` might have changed.

Cross-check **population, coverage, distinct issues, rule outcomes, and scoring versions** before declaring quality improved.

## 22. Operational Workflow From Rule FAIL to Published Score

~~~mermaid
flowchart TD
    A["Data snapshot + expected rule manifest"] --> B["Run rules per dependencies"]
    B --> C["PASS / FAIL / NOT_EVALUATED / UNKNOWN"]
    C --> D["Persist every evaluation with version and evidence"]
    D --> E["Identify overlapping findings / suspected issues"]
    E --> F{"Sufficient evidence to group?"}
    F -- "Yes" --> G["Approved issue links + issue_id"]
    F -- "No" --> H["PENDING_LINK / provisional score"]
    G --> I["Aggregate penalties per issue"]
    I --> J["Preserve independent issues on same record"]
    J --> K["Multi-grain scores, coverage, and KPIs"]
    H --> K
    K --> L["Impact/owner review and hard gates"]
    L --> M["Publish versioned result + audit"]
    M --> N["Correction/backfill + re-evaluation"]
~~~

A production deployment should include these checkpoints:

1. **Preflight data contract:** Correct grain, source, cohort, schema, and evaluation time.
2. **Execution manifest:** Exact mapping of required rules per record.
3. **Dependency handling:** `NOT_EVALUATED` and `UNKNOWN` carry reasons, never conflated with PASS.
4. **Finding preservation:** Every FAIL retains `rule_id`, evidence, and version; never deleted after grouping.
5. **Issue adjudication:** Shared issues require authority/criteria, supporting splits, merges, and audit.
6. **Score policy:** Approved formulas, penalties, caps, unknown handling, and hard-gate scope.
7. **Aggregates:** Report failed checks, issues, affected records, coverage, and scores separately.
8. **Impact review:** Never double-count monetary exposure or affected entities by finding.
9. **Versioned publish:** Persist full snapshot, issue-link version, and score version.
10. **Correction/retest:** Fix sources rather than massaging scores; re-verify downstream.
11. **Drift monitoring:** Track skip rates, overlaps, unlinked issues, and score distributions over time.
12. **Rollback/restatement:** Able to reconstruct historical scores when links or weights change.

## 23. Practice Exercise

A data warehouse scores **8 records** against **5 rules**. Rule penalties:

| Rule | Meaning | Penalty |
|---|---|---:|
| A | Required value present | 15 |
| B | Value within valid domain | 20 |
| C | Amount matches reference | 30 |
| D | No duplicate business key | 25 |
| E | Arrived within SLA | 10 |

Contract: A is a prerequisite for B/C; if A FAILs, B/C are **NOT_EVALUATED**. Issues have been verified by reviewers. Unlisted rules are **PASS**.

| Record | FAIL | NOT_EVALUATED | Confirmed Issue Mapping |
|---|---|---|---|
| **X1** | — | — | — |
| **X2** | A | B, C | I2_MISSING |
| **X3** | B, C | — | **Shared I3_UNIT** |
| **X4** | B, C | — | **Separate I4_DOMAIN and I4_RECON** |
| **X5** | D | — | I5_DUP |
| **X6** | D, E | — | **Separate I6_DUP and I6_LATE** |
| **X7** | — | — | — |
| **X8** | E | — | I8_LATE |

Use policies:

\[
S_{naive}(r)=\max(0,100-\sum_{\mathrm{FAIL}}w),
\qquad
S_{issue}(r)
=\max(0,100-\sum_i\max_{e\in i}w_e).
\]

**Questions**

1. How many **planned** rule evaluations exist for 8 records?
2. Count PASS, FAIL, and NOT_EVALUATED.
3. How many **affected records** are there, and what is the rate across all records?
4. How many confirmed **record-level issues** exist after proper deduplication?
5. Compute **rule evaluation coverage** and **check pass rate** with appropriate denominators.
6. Compute naive score and issue-aware score for **X3**.
7. Compute naive score and issue-aware score for **X4**. Why must they not match X3?
8. Compute the issue-aware score for **X6**. Why not just take `MAX(25,10)`?
9. Compute both mean scores across all 8 records and state interpretation caveats.
10. How many records were fully evaluated across all 5 rules? What is the mean issue-aware score of that subset?
11. If one ETL incident caused both X2 and X3 to fail, may **affected records** be reduced from 2 to 1?
12. If a new rule F (penalty 35) is added and also catches **the same I3_UNIT** on X3, how do X3's naive score and issue-aware MAX change?
13. Why is `SUM(DISTINCT penalty)` wrong when two independent issues share the same penalty?
14. Sketch SQL computing `COUNT(DISTINCT record_id)` and `COUNT(DISTINCT (record_id,issue_id))` from a FAIL table; explain how to avoid losing PASS records.
15. List at least **10 metadata fields** needed to reproduce scores if both the rule catalog and grouping change.

### 23.1. Suggested Answers

**Questions 1–5**

- Planned evaluations = \(8\times5=\boxed{40}\).
- FAIL: X2=1; X3=2; X4=2; X5=1; X6=2; X8=1 ⇒ **9 failed checks**.
- NOT_EVALUATED: X2 has B/C ⇒ **2**.
- PASS = \(40-9-2=\boxed{29}\).
- Affected records: X2, X3, X4, X5, X6, X8 = **6/8 = 75%**.
- Distinct record issues: X2=1, X3=1, X4=2, X5=1, X6=2, X8=1 ⇒ **8 issues**.
- Rule evaluation coverage = \((29+9)/40=38/40=\boxed{95\%}\).
- Check pass rate = \(29/(29+9)=29/38\approx\boxed{76.32\%}\).

**Question 6.** X3 has B=20 and C=30 sharing I3_UNIT: naive = \(100-20-30=\boxed{50}\); issue-aware = \(100-\max(20,30)=\boxed{70}\).

**Question 7.** X4 has B=20 and C=30 across **two issues**: naive = **50**, issue-aware also **50**. Never group by rule pair alone; follow per-record evidence.

**Question 8.** X6 has D=25 and E=10 as **two independent issues**: issue-aware = \(100-25-10=\boxed{65}\). Taking a record-wide max would hide the other defect.

**Question 9.** Score table:

| Record | Naive Score | Issue-Aware Score | Coverage |
|---|---:|---:|---|
| X1 | 100 | 100 | Full |
| X2 | 85 | 85 | **Provisional** (B/C unevaluated) |
| X3 | 50 | 70 | Full |
| X4 | 50 | 50 | Full |
| X5 | 75 | 75 | Full |
| X6 | 65 | 65 | Full |
| X7 | 100 | 100 | Full |
| X8 | 90 | 90 | Full |
| **Total** | **615** | **635** | 1 provisional |

Thus naive mean \(=615/8=\boxed{76.875}\); issue-aware mean \(=635/8=\boxed{79.375}\). You may display **76.88** and **79.38**, noting one of the eight records has unevaluated rules, so overall certification remains limited.

**Question 10.** **7/8 records were fully evaluated.** Full-group issue-aware sum \(=635-85=550\), mean \(550/7\approx\boxed{78.57}\).

**Question 11.** **No.** Two records are still impacted. The root incident count may be one, but impacted records = 2. To score by entity instead of record, define a dedicated entity/key grain rather than artificially shrinking record counts.

**Question 12.** Adding F=35 detecting I3_UNIT: naive X3 drops from 50 to \(100-20-30-35=\boxed{15}\). Issue-aware MAX drops from 70 to \(100-\max(20,30,35)=\boxed{65}\). This proves MAX-per-issue avoids double summation yet **is not strictly invariant when adding a higher-weight rule**; strict invariance requires fixed issue-type/severity penalties.

**Question 13.** If two independent issues both carry penalty 20, `SUM(DISTINCT penalty)=20` instead of 40, erasing one issue. Group by **`(record_id,issue_id)`** before summing penalties, never distinct on numeric values.

**Question 14.** Over a `rule_evals` table storing PASS/FAIL/SKIP:

~~~sql
SELECT
    COUNT(DISTINCT record_id) FILTER (
        WHERE outcome = 'FAIL'
    ) AS affected_records,
    COUNT(DISTINCT (record_id,issue_id)) FILTER (
        WHERE outcome = 'FAIL'
    ) AS distinct_record_issues,
    COUNT(*) FILTER (
        WHERE outcome = 'FAIL'
    ) AS failed_checks
FROM rule_evals;
~~~

This **sketches** the three metrics. Production must source **total records from a manifest/record scope**, not just a `FAIL` table, so X1/X7 do not vanish from the denominator. Persist `NOT_EVALUATED` and `UNKNOWN` separately.

**Question 15.** Examples: `run_id`, `data_snapshot_id`, `record_id`, `tenant_id`, `source_system`, `rule_id`, `rule_version`, `rule_catalog_version`, `outcome`, `reason_code`, `issue_id`, `issue_link_status`, `issue_link_version`, `evidence_ref`, `weight_policy_version`, `rule_penalty`, `score_formula_version`, `evaluation_manifest_id`, `evaluated_at`, `owner`, `result_version`, `supersedes_result_id`.

## 24. Implementation Checklist

- [ ] Fixed the **grain** to measure: rule evaluation, failed check, issue, record, entity, and root incident.
- [ ] Maintained a mandatory rule **manifest**, avoiding treating absent log rows as PASS.
- [ ] Separated **PASS, FAIL, NOT_EVALUATED, UNKNOWN** with reasons and coverage.
- [ ] Managed **rule dependencies** so upstream failures do not cascade into false FAILs.
- [ ] Preserved **every finding** even when sharing an issue, supporting rule-level drill-down.
- [ ] Used **evidence/authority** to confirm issue links instead of auto-merging on co-failure.
- [ ] Preserved **independent issues on the same record**.
- [ ] Selected **versioned and approved** score formulas, penalties, caps, and hard gates.
- [ ] Verified exact **15 failed checks, 14 issues, 10 impacted records** in the golden example.
- [ ] Published **rule and record coverage**, never masking provisional scores.
- [ ] Avoided summing per-dimension unique record counts into a global total.
- [ ] Avoided **double-counting impact** by finding or incident when measuring exposure.
- [ ] Enforced **idempotency, lineage, snapshot/as-of, and run/issue/score versions**.
- [ ] Monitored **overlap, unlinked findings, skip rates, and score drift**.
- [ ] Implemented **correction, backfill, rollback, and restatement** instead of overwriting score history.

## 25. Key Takeaways

- **One FAIL is not necessarily one separate business defect.** Multiple rules can detect the same underlying issue.
- **Multiple FAILs on one record do not necessarily mean one issue.** Independent defects must remain separate rather than auto-merging by rule pair.
- **NOT_EVALUATED/UNKNOWN are neither PASS nor FAIL.** Proper dependencies prevent error amplification and protect evaluation coverage.
- Separate **failed checks**, **distinct `(record,issue)`**, **affected records**, and **root incidents**; each has its own grain and denominator.
- In the 12-record × 7-rule example, there are **84 planned checks, 61 PASS, 15 FAIL, 8 NOT_EVALUATED, 14 issues, and 10 impacted records**.
- Naive scoring deducting every FAIL gives mean **73.75**; issue-aware scoring using **MAX penalty per issue** gives illustrative mean **76.25**, with three provisional records.
- **Never use `SUM(DISTINCT penalty)`**, `MAX penalty per record`, or `COUNT(DISTINCT rule_id)` in place of evidence-backed issue deduplication.
- Per-dimension dashboards still show all findings; **overall record counts** take the UNION so records are not counted multiple times.
- When data, rules, weights, or issue mappings change, maintain **snapshots, versions, provenance, and full reproducibility**.

In **DATA_QUALITY**, avoiding double-counting defects across multiple rules does not mean reporting fewer alerts—it means **preserving measurement granularity while aggregating at the right business unit**. A trustworthy scoring system explains **which rules failed** while showing **how many distinct issues and records are truly affected**, separates **known errors from unevaluable checks**, and governs scores alongside evidence. This ensures indicators of **completeness, validity, accuracy, consistency, uniqueness, and timeliness** reflect true data quality rather than the number of configured rules.
