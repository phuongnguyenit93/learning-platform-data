# Tracking Failure Costs, Inspection Costs, and Remediation Effectiveness

> **Chapter:** Operations and Improvement  
> **Module:** DATA_QUALITY  
> **Goal:** Quantify the cost of data quality, covering **prevention**, **appraisal/inspection**, **defects handled before impacting users**, and **defects causing external impact**, and evaluate whether remediation work has **genuinely reduced defects, lowered costs, preserved measurement integrity, propagated to downstream consumers, and sustained durability**. This lesson combines business scenarios, PostgreSQL, Java 17, decision models, operational monitoring, and hands-on exercises with solutions.

## 1. Why Measure Cost and Effectiveness Instead of Only Counting FAILs?

A DATA_QUALITY dashboard may report 1,000 rule violations in a month. That number alone fails to answer:

- How many **distinct business records** are actually wrong? One record can fail three rules.
- How many defects **reached customers** versus being caught in staging?
- Does a financial balance error carry the same loss as a street-name capitalization bug?
- How many expected data partitions **were never delivered** or rule checks **never ran**, leaving the dashboard blind to them?
- How much money goes into prevention, profiling, running SQL/Java checks, storing evidence, fixing data at the source, replaying, and re-verifying consumers?
- After fixing the source while downstream sales reports still show stale data: may the incident be closed?
- Did dashboard FAILs drop because data improved, or because rules were disabled, denominators shifted, source feeds dropped data, workers timed out, or traffic mix changed?
- Should you keep increasing full-scan inspection frequency, shift toward high-risk checks, or invest in fixing recurring root causes at the source?

**Cost is not the sole measure of quality.** Some risks cannot and should not be priced crudely in money: human safety, privacy, fairness, compliance, customer rights, and long-term reputation. Cost helps **prioritize** and justify decisions, never replacing mandatory controls.

### 1.1. Four Distinct Governance Questions

1. **What is wrong with the data?** Measure completeness, validity, accuracy, consistency, uniqueness, and timeliness via rules, independent truth/references, and expected manifests.
2. **Is measurement evidence complete?** Track actual trusted results against expected rule instances, rule/run versions, U/N/A/MISSING/STALE states, and sample reliability.
3. **What costs do the issues incur?** Record costs by source, impact type, timing, cost bearer, accounting evidence, and non-overlapping attribution.
4. **Did remediation deliver durable value?** Verify source fixes, downstream pipeline/consumer adoption, post-fix verification, recurrence, incurred spend, and the share attributable to the intervention.

A report claiming "40% fewer FAILs means 40% cost savings" is **unsubstantiated**: defects vary in severity, rules/denominators and detection methods can shift, and costs depend on handling workflows and downstream impact.

### 1.2. Distinguishing Defect, Measurement, Incident, Remediation, and Impact

```text
raw delivery
  -> canonical logical business record
    -> expected rule check
      -> trusted P/F/U/N/A or execution gap
        -> confirmed defect / impact classification
          -> incident / root-cause group
            -> repair action(s) / approval
              -> source correction
                -> re-evaluation
                  -> downstream consumer applied proof
                    -> durable closure / recurrence monitoring
                      -> cost event(s) and outcome evidence
```

One incident may span thousands of records and many rule failures; one repair may address several incidents; one expense invoice may touch multiple sources. Therefore, **never key every cost item off individual rule FAIL instances**, or the same customer-support invoice could be summed repeatedly.

### 1.3. Benefits of an Evidence-Backed Cost Ledger

- Identify which defect classes drive **actual costs**, not just raw frequency.
- Separate spending on **inspection** from genuinely **reducing defects and impact**.
- Control the economics of retries/replays/quarantine: avoid patching the same source repeatedly.
- Evaluate trade-offs between full inspection, conditional checks, sampling, and root-cause fixes.
- Justify prioritizing remediation investment by risk exposure, recurrence count, and downstream blast radius.
- Prove **closure** when source, measurement, and consumers align on the same generation — not just moving a ticket to `DONE`.
- Avoid claiming "realized savings" from a simple before–after difference without a counterfactual comparison.

## 2. Data Quality Cost Framework: COQ and COPQ

A practical framework is **Cost of Quality (COQ)**. Terminology and scope vary across organizations; comparability requires **defining and holding a consistent accounting policy version**.

### 2.1. Four Primary Categories

| Category | Symbol | Scope | DATA_QUALITY examples |
| --- | --- | --- | --- |
| **Prevention** | P | Reduce how often sources/processes introduce defects. | Data contracts, producer CI checks, data-entry training, source validation, design reviews. |
| **Appraisal / Inspection** | A | Detect, verify, and monitor quality. | SQL profiling, Java DQ executors, reference cross-checks, labeled audits, dashboards/alerts, measurement storage. |
| **Internal Failure** | IF | Handle fallout before bad data reaches consumers outside the defined control boundary. | Triage, quarantine, source fixes, replays/backfills, revalidation, reprocessing pre-release data marts. |
| **External Failure** | EF | Fallout from defects reaching users/customers/partners or downstream business processes designated as external. | Customer support, compensation/refunds, SLA credits, published reconciliation errors, post-use restatement and notification effort. |

"Internal" vs. "external" depends on the **system boundary**. A DQ team may classify an internal consumer as "external" to the data product once published data drove faulty decisions. State the boundary explicitly in policy; never silently shift IF to EF between reporting periods.

### 2.2. Two Common Formulas

\[
\mathrm{COQ}_{\mathrm{recurring}}
= P+A+IF+EF.
\]

\[
\mathrm{COPQ}_{\mathrm{failure}}
= IF+EF.
\]

In this lesson, **COPQ** means **cost of incurred failures** (`IF + EF`); some organizations adopt broader definitions including inefficiency or opportunity costs. When working with Finance, specify the exact definition and cost policy version. Never assume identical terminology justifies merging disparate accounting lines.

### 2.3. Direct, Allocated, and Hard-to-Quantify Costs

| Measurement state | Example | Reporting rule |
| --- | --- | --- |
| **Realized / verified** | Paid compensation invoice, approved timesheet hours, workload-metered cloud bill. | Record with invoice/timesheet/job evidence, currency, and accounting period. |
| **Allocated / estimated** | 20% of support capacity allocated to DQ incidents. | Document allocation model, driver, confidence, and approver; keep separate from direct costs. |
| **Expected future exposure** | Probability an error triggers next-period refunds. | Scenario/range or `p × loss` per assumptions; **do not add into realized costs**. |
| **Intangible / unpriced** | Trust erosion, unquantified regulatory exposure, hard-to-price customer harm. | Report risk/severity separately; never assign `0 VND`. |

**Realized costs** and **future risk exposure** must never be summed as two actual cash transactions. For instance, adding a paid 100M VND refund and a 100M expected-loss estimate for the same event risks **double-counting** if the model already calibrated on that refund.

### 2.4. Classification by Where the Defect Is Controlled

```mermaid
flowchart LR
    A["Prevent/contract/source QA"] --> B["Appraise: profiling/rules/monitoring"]
    B --> C{"Issue found?"}
    C -->|No or insufficient evidence| D["Continue monitoring / HOLD if needed"]
    C -->|Yes, before release| E["Internal failure: repair/replay/revalidate"]
    C -->|Yes, after use| F["External failure: support/compensation/correction"]
    E --> G["Verify source + DQ + consumers"]
    F --> G
    G --> H["Measure recurrence + costs + coverage"]
    H --> A
```

An activity is not automatically a "remediation cost" just because a ticket exists. Building a new rule is **prevention** if it stops sources from emitting bad data, or **appraisal** if it only sharpens detection; re-running a batch to recover good output after a defect can be **IF or EF** depending on the boundary. Policy needs consistent rules for mixed activities.

### 2.5. Never Reward "Inspect Less, See Fewer Defects"

Turning off an expensive rule can cut A spend. If defects then go undetected, observed FAILs and IF may drop on the dashboard while EF losses or unobserved risks climb. Never optimize for **minimum COQ on an incomplete ledger**; enforce:

1. Minimum mandatory rule/source/consumer coverage and measurement trust.
2. Adherence to risk limits, SLAs, and business constraints.
3. Cost–benefit optimization conditional on satisfying those gates.

### 2.6. Do Not Book "Repair Cost" in Both IF and a Prevention Project

Hours booked to IF for triage must not be added again into implementation project costs. If a root-cause producer project spans both fixing historic bad records and building preventive guards, **split tasks or allocate once** using invoice/activity evidence. Credit notes, reversals, and adjustments must reference the original cost event rather than quietly erasing history.

## 3. Data Model and Keys to Prevent Cost Double-Counting

### 3.1. Five Independent Grains

| Grain | Suggested key | Valid measurement |
| --- | --- | --- |
| Source expected key | `tenant/source/manifest/partition/event_id` | Expected vs. arrived, missing source. |
| Logical business record | `tenant/source/business_key/source_revision` | Distinct bad records, affected amounts. |
| Rule evaluation | `run/source_snapshot/logical_record/rule_id/rule_version/reference_snapshot` | P/F/U/N/A and MISSING/STALE. |
| Issue / incident | `incident_id/root_cause_id/impact_scope` | Root cause, affected systems, remediation state, recurrence. |
| Cost event | `cost_event_id/accounting_period/owner/cost_center` | Realized or evidence-backed allocated spend. |

One source event can have many FAILs; one root cause can link to many incidents and cost events; never infer invoice counts from `COUNT(rule_fail)`. Every cost event must carry a **unique identifier and proof**, linked to issues via an allocation table when needed.

### 3.2. Contract for Each Cost Event

```yaml
cost_event:
  cost_event_id: "COST-0001"
  accounting_period: "2026-08"
  source: "ORDERS_A"
  category: "INTERNAL_FAILURE"
  cost_driver: "triage_engineer_hours"
  units: 120
  unit: "hour"
  unit_price_vnd: 100000
  amount_vnd: 12000000
  evidence_kind: "APPROVED_TIMESHEET"
  evidence_ref: "restricted-timesheet-batch-A"
  price_book_version: "labor-rate-v1"
  owner: "dq-operations"
  attribution_basis: "direct time, approved"
  recognition_basis: "realized_or_approved_allocated"
  dedup_key: "source-invoice-or-activity-unique-id"
```

This is an **illustrative schema**, not a real voucher. Production spend may span currencies and tax regimes; this lesson keeps all amounts in **VND**, uses one price book, and avoids mixing VAT or discounts across accounting bases. Currency conversion requires exchange rates, valid time, FX source/version, and rounding policies.

### 3.3. Multiple Incidents Sharing One Expense

Suppose a 10M VND invoice covers backfilling 20 partitions spanning two incidents A and B. Never record 10M in both A and B and sum to 20M. Allocate instead:

```text
cost_id=INV-10M:
  incident A allocation 0.60 -> 6,000,000 VND
  incident B allocation 0.40 -> 4,000,000 VND

SUM(allocation_share for same cost_id) = 1.00
SUM(allocated_amounts) = 10,000,000 VND
```

Without sound allocation criteria, record `UNALLOCATED` or low confidence instead of dumping the full expense onto one source under scrutiny. An incident with multiple root causes never multiplies the same expense by the count of causes.

### 3.4. Cost Events Differ From Business Impacts

A pricing bug affects 2,000 records, yet only 200 customers receive refunds. `affected_records=2000` does not imply `compensation_events=2000` or `cost = 2000 × refund`. Tie cost events to refund vouchers or an approved expected-loss model.

Likewise, if a refund is booked in EF and support tickets are booked from customer-care tables, do not re-book both into IF just because the remediation team handled the same incident.

### 3.5. Improvement Scope Must Stay Comparable

For before/after comparisons, lock:

- Data product, tenant/source/partition, and upstream/downstream boundaries.
- Expected business population, period length, and business-day calendar.
- Rule versions, thresholds, FAIL definitions, and source/reference readiness.
- Labor rates, cloud unit pricing, accounting basis, seasonality, and FX rates.
- Severity policy, defect confirmation criteria, attribution, and closure rules.
- Minimum measurement coverage, plus unknown/stale/missing evidence handling.

If the pre-period measured 100,000 source-confirmed records and the post-period measured only 30,000 pre-filtered records, cost per record cannot be compared directly without normalizing scope and risk.

## 4. Sample Dataset: Two Accounting Periods With Equal Exposure

We use a **synthetic fixture**, not verified enterprise financials. Both periods `BASE (08/2026, 31 days)` and `AFTER (09/2026, 30 days)` contain **100,000 expected logical orders** from a verified-by-assumption producer manifest. Holding exposure equal enables comparing cost per expected order, **though day count, weekday mix, and seasonality still need controls** in causal studies. Source arrivals, checks, and costs are simulated data reproducible via SQL in this lesson.

### 4.1. Source and Measurement Status

| Metric | BASE | AFTER | Meaning |
| --- | ---: | ---: | --- |
| Expected logical orders | 100,000 | 100,000 | Equal expected-key exposure for comparison. |
| Arrived canonical orders | 98,000 | 99,500 | One authoritative version per logical key. |
| Missing source orders | 2,000 | 500 | Do not turn missing keys into record-level PASS/FAIL. |
| Source arrival coverage | 98.0% | 99.5% | Arrived / expected. |
| Mandatory rules per arrived order | 4 | 4 | Rule versions/semantics assumed compatible. |
| Expected evaluable rule instances | 392,000 | 398,000 | Arrived × 4; missing source is a separate gate. |
| Trusted matching rule results | 388,080 | 397,204 | Evidence matching exact rule/source versions. |
| MISSING/STALE not counted trusted | 3,920 | 796 | Unresolved at cutoff. |
| Evaluator coverage | 99.0% | 99.8% | Trusted / expected evaluable. |
| Audited logical orders (same protocol) | 10,000 | 10,000 | Stratified audit; not the full population. |
| Confirmed defective in audit sample | 120 | 55 | Exactly one bad logical order per sampled key. |
| Observed sample defect rate | 1.20% | 0.55% | Sample description; does not establish causal effect. |

**Key assumption:** The 10,000-order sample in each period is drawn under a documented identical sampling design (strata, inclusion probabilities, seed) and defect-confirmation standard. Changing sampling/labeling policies between periods can make a `1.20% → 0.55%` shift reflect selection bias. Under unequal-probability stratified sampling, population estimators require appropriate weights; in this fixture, those figures are **unweighted sample rates**, not population defect prevalence.

### 4.2. Recurring Operating Costs (Million VND)

| Cost category | BASE | AFTER | Delta (AFTER − BASE) |
| --- | ---: | ---: | ---: |
| Prevention (P) | 8 | 13 | +5 |
| Appraisal (A) | 12 | 18 | +6 |
| Internal failure (IF) | 30 | 20 | −10 |
| External failure (EF) | 65 | 25 | −40 |
| **Recurring COQ** | **115** | **76** | **−39** |
| **COPQ = IF + EF** | **95** | **45** | **−50** |
| **P + A** | **20** | **31** | **+11** |

Arithmetic:

\[
\Delta \mathrm{COQ}
= (13+18+20+25)-(8+12+30+65)
=-39\ \text{million VND}.
\]

Or stated directly: **failure costs dropped 50 million**, while **prevention and appraisal rose 11 million**, producing an **observed recurring operating cost decrease of 39 million** across two synthetic periods with equal expected orders.

### 4.3. Unit Cost and Normalization

`COQ` across 100,000 expected records:

```text
BASE  = 115,000,000 / 100,000 = 1,150 VND / expected order
AFTER =  76,000,000 / 100,000 =   760 VND / expected order
delta =  -390 VND / expected order
```

Under an arrived-only scope, the denominator shifts:

```text
BASE:  115,000,000 / 98,000  ≈ 1,173.47 VND / arrived
AFTER:  76,000,000 / 99,500 ≈   763.82 VND / arrived
```

When setting priorities, keep **one stable, evidence-backed denominator** across periods. Cost per expected order prevents metrics from "looking better" simply because sources stopped sending records; still report source coverage, severity mix, product scope, and cost-accounting policy alongside it.

### 4.4. One-Time Implementation Outlay of 30 Million VND

Assume the project building source guards + revalidation automation incurred **30 million VND confirmed as a one-time implementation outlay**, **not yet included in recurring P/A/IF/EF above**. It lives in a separate investment ledger and must not be added once to AFTER and again to P.

A **single-period arithmetic comparison** yields:

```text
observed recurring COQ difference:   39,000,000 VND lower
one-time project outlay:             30,000,000 VND
arithmetic first-period net:          9,000,000 VND
simple one-period net/outlay:                 30%
```

**Never call 30% a proven causal ROI.** The 39M difference may reflect seasonality, severity mix, volume shifts, pricing, inflation, outages, or measurement changes. A single period also cannot prove savings will recur evenly over 12 months or guarantee payback unconditionally.

### 4.5. Measurement Gaps Can Invert Conclusions

BASE evaluator coverage is only 99% and AFTER is 99.8%; neither reached **100% mandatory check coverage**. If BASE's 3,920 missing checks concentrated in high-severity records, confirmed defects and true EF could be understated. Conversely, if a post-rollout rule becomes more sensitive, observed FAILs may rise even while true source quality improves. Cost and audit reports therefore need:

- Confidence intervals / bounds on sampled defects and missing evidence.
- Expected vs. actual checks by rule, tenant, partition, and severity.
- Proven incident/cost counts vs. allocated/estimated costs vs. unpriced risks.
- Contract/rule/reference/price-book versions.
- Cutoffs, invoice booking lag, and incurred-vs-paid periods.

### 4.6. All Sample Figures Are Synthetic, Not Substitutes for Real Cost Ledgers

Never estimate cost savings by multiplying `COUNT(FAIL)` by a single **cost per defect** when defects carry wildly different consequences. Concrete cost ledgers tie each `cost_event_id` to category, labor/compute units, unit rates, and evidence. Items such as "lost opportunity revenue" belong only in scenario modeling under vetted assumptions, never mixed into realized costs here.

## 5. Attach Costs to the Defect & Repair Lifecycle, Not Just Tickets

### 5.1. An Auditable Defect Control Lifecycle

```mermaid
flowchart TD
    A["Expected source / rule inventory"] --> B["Trusted evaluation evidence"]
    B --> C["Defect confirmed or U pending evidence"]
    C --> D["Root cause / impact / severity assessment"]
    D --> E["Case owner + remediation plan"]
    E --> F["Source fix or approved rule fix"]
    F --> G["Re-evaluate same business scope"]
    G --> H["Consumer apply and reconcile generations"]
    H --> I["Observe recurrence for fixed horizon"]
    I --> J["Durably closed or reopened"]
    D --> K["Cost events: IF / EF"]
    F --> K
    H --> K
    J --> L["Effectiveness and cost analysis"]
    K --> L
```

When data is insufficient, `U` is not a confirmed FAIL; investigation/hold costs may accrue without counting every `U` as a confirmed defect. Each step carries event time, source version, owner, and evidence. Moving a ticket to `CLOSED` is **insufficient** if the source remains broken, rules have not re-run, or consumers still serve stale generations.

### 5.2. Categorizing Spend by Actual Work

| Activity | Primary category per policy | Guard against double-counting |
| --- | --- | --- |
| Adding producer validation to block new defects | P | If part of a one-time project, do not add again to recurring P. |
| Scheduled profiling / SQL checks / rule executor | A | Book from cloud bills or approved CPU/job allocation. |
| Manual audit to estimate false negatives | A | Document sampling design and hours. |
| Triage of issues caught pre-release | IF | Link case ID and timesheet; do not double-book into A. |
| Fixing source, reloading partitions, re-checking pipeline | IF or EF per boundary | Record version, attempt count, and where data was consumed. |
| Customer refunds caused by bad published data | EF | Payment/credit evidence plus original reference. |
| Customer support triggered by published defects | EF | Separate support hours from refunds; avoid counting invoices twice. |
| 30-day post-fix monitoring | A or IF per cost policy | Hold consistent definition before/after. |
| Hypothetical unmaterialized loss estimates | Risk scenario, outside realized COQ | Never sum as paid spend. |

A single cloud bill may cover scans for A and replays for IF. Without job tags, split via an evidence-backed allocation summing strictly to 100%; never post the entire bill to both buckets.

### 5.3. When Multiple Dimensions Fail Together

Suppose an order fails `CUSTOMER_REQUIRED=FAIL`, `PAID_AMOUNT_POSITIVE=FAIL`, and `ARRIVAL_LATE=FAIL` from one root cause — a malformed upstream payload. It has:

```text
logical bad business record: 1
rule FAIL instances: 3
root cause case: perhaps 1
replay job invoice: 1
customer refund: zero or one, based on actual evidence
```

Do not multiply the replay invoice by 3. When reporting costs by quality dimension, allocate fractional weights across completeness/validity/timeliness such that **allocations sum to the original cost**, retaining a `MULTI_DIMENSION / UNALLOCATED` bucket when no sound split exists.

### 5.4. Severity and Conditional Impact

Define severity explicitly by financial exposure, count of affected consumers, error propagation, regulatory/business-critical fields, reversibility, deadlines, and proof. Example:

| Illustrative severity | Consequence | Response |
| --- | --- | --- |
| S1 — critical | Materially wrong financial/clinical/entitlement decisions, wide data propagation. | Hold impacted publications, assign incident commander, preserve evidence, rapid containment. |
| S2 — major | Key reports wrong, major customer/partner impact. | Prioritize source correction and consumer reconciliation, owner review. |
| S3 — moderate | Errors in specific segments, fixable before business deadline. | Triage, bounded remediation, monitoring. |
| S4 — minor | Formatting issue with verified zero semantic impact. | Batch cleanup; may accept with alert if policy permits. |

This is an **internal illustration**, not a cross-industry standard. Never let low estimated cost override mandatory risk controls; severity/risk gates can force HOLD even when projected financial cost appears small.

### 5.5. False Positive and False Negative Costs Matter Too

- **False positive (FP):** rule flags valid data as bad. Causes false quarantine, manual review, customer delays, trust erosion, and compute/replay waste.
- **False negative (FN):** rule PASSes or misses truly bad data. Causes EF losses, downstream corruption, late remediation, and compliance exposure.
- **U / MISSING:** lacks evidence; cannot be scored into TP/FP/FN without ground truth.

On an **appropriately labeled and sampled dataset**, track:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Zero FAILs does not imply `precision = 100%` when predicted positives are zero; zero logged defects does not imply `recall = 100%` without independent audits looking for FNs.

### 5.6. Expected Misclassification Cost by Cohort

In an analysis with approved unit rates:

\[
\mathrm{ExpectedMisclassificationCost}
= FP \times C_{\mathrm{FP}}
  + FN \times C_{\mathrm{FN}}.
\]

This is an **expectation model**, not a realized accounting ledger. `C_FP` and `C_FN` depend on source, severity, customer tier, and detection timing; across mixed populations, sum by segment/severity. Never apply an org-wide average incident cost to a specific rule without checking skew and high-severity tail events.

### 5.7. Separate "Better Detection" From "More Defects Created"

After deploying a rule, `COUNT(FAIL)` may jump because coverage rose from 80% → 99%. That does not prove the source degraded. Compare on:

1. Independent/labeled truth audits with consistent sampling/strata.
2. Source completeness against expected manifests.
3. Rule execution coverage against expected check inventories.
4. Defect prevalence normalized by mix/denominator.
5. Realized impact costs from an independent cost ledger.

During pilots, "shadow rules" can run without blocking business flows to measure FP/FN before flipping a HARD gate, while still acting safely if severe safety/compliance defects surface.

## 6. Measuring Measurement Trust and Avoiding "Savings From Non-Detection"

### 6.1. Four Outcome States and Three Collection States

| State | Layer | Meaning in cost reporting |
| --- | --- | --- |
| PASS | DQ outcome | Rule applied, evidence present, passed; does not prove every dimension passed. |
| FAIL | DQ outcome | Rule applied and violation confirmed; does not automatically imply a cost event yet. |
| INSUFFICIENT_DATA | DQ outcome | Check ran without enough evidence. Report hold/recheck costs separately. |
| NOT_APPLICABLE | DQ outcome | Proven rule does not apply to record; do not count as PASS. |
| MISSING_RESULT | Collection | Expected check has no trusted receipt. Do not invent PASS/FAIL. |
| STALE_RESULT | Collection | Receipt belongs to outdated source/rule/reference version. Do not score. |
| EXECUTION_FAILURE | Execution | Worker/dependency timeout or crash, not a business data FAIL. |

A worker crash can drive FAIL counts to 0 simply by producing zero receipts. Any cost report computing `cost per confirmed FAIL` against zero confirmed defects becomes undefined, and fewer "repaired IFs" does not mean cleaner data. Independent run inventories must alert even when evaluators emit no heartbeat.

### 6.2. Two Foundational Denominators

\[
\mathrm{SourceArrivalCoverage}
=\frac{\#\mathrm{canonical\ arrived}}
       {\#\mathrm{verified\ expected\ source\ keys}}.
\]

\[
\mathrm{EvaluatorCoverage}
=\frac{\#\mathrm{trusted\ matching\ rule\ decisions}}
       {\#\mathrm{expected\ evaluable\ rule\ instances}}.
\]

BASE: `98,000 / 100,000 = 98%` and `388,080 / 392,000 = 99%`. AFTER: `99,500 / 100,000 = 99.5%` and `397,204 / 398,000 = 99.8%`. **Do not multiply or divide these two percentages arbitrarily to fabricate an "overall quality score".** They operate at different grains and carry distinct operational meanings; report them side by side with expected source/rule inventories.

### 6.3. When the Denominator Is Zero

If verified expected source is 0 because the manifest confirms a legitimate non-operating holiday, do not compute `0/0 → 100%`. Report `NOT_ESTIMABLE` or `NOT_APPLICABLE` for that **source window** with calendar proof; an expected window missing a manifest is `INSUFFICIENT_DATA / MISSING_EXPECTATION`, not N/A.

If a rule has `P = F = 0` on applicable trusted data, pass share is unestimable. Record `P, F, U, N/A, MISSING` with denominator and version instead of forcing 100%.

### 6.4. Verify Both Source Metadata and Cost Ledger Readiness

A month with 0 EF cost events can occur because:

- There were genuinely zero claims/refunds;
- Support invoices booked after period close (reporting lag);
- The cost ingestion pipeline stalled;
- Case IDs failed to map to sources;
- Finance changed cost-center codes;
- Post-incident verification had not reached 30/60 days.

Require **expected cost-source manifests** (billing exports, approved timesheet batches, CRM incidents), source last-updated/closed-through cutoffs, and reconciliation. **Zero cost rows never proves zero cost** if cost ingestion is incomplete.

### 6.5. Apply DQ Checks to the Cost Data Itself

Cost ledgers need checks across all dimensions:

- **Completeness:** `cost_id`, incurred period, category, cost center, quantity/unit rate, evidence ref.
- **Validity:** currency code, amount sign, category code, nonnegative units/prices except separately modeled credit adjustments.
- **Accuracy:** reconciliation to invoices/timesheets/cloud bills, exact as-of prices and FX rates.
- **Consistency:** cost allocations sum to each cost event; finance vs. operations rates agree.
- **Uniqueness:** no invoice line or job ID imported twice; repeated exports never duplicate expenses.
- **Timeliness:** `incurred_at`, `booked_at`, export freshness, and closed-through manifests meet reporting deadlines.

To prove "remediation costs fell", DATA_QUALITY first needs a **quality contract on the cost data itself**.

### 6.6. Understand Sampling Uncertainty

For a sufficiently large simple random sample (ignoring finite-population corrections, stratification, and clustering for brevity), `120 / 10,000 = 1.20%` carries sampling error; an approximate 95% confidence interval can use Wilson or standard methods. Never claim deterministic causal impact from a `0.65` percentage-point sample difference. Under stratified sampling, estimators and variances must reflect survey weights; if truth labels themselves are noisy, tight sampling math still fails validity.

### 6.7. Sensitivity Analysis for Unobserved Defects

BASE had 3,920 untrusted expected checks. If high-cost defects cluster in that gap, looking strictly at cost per confirmed FAIL understates risk. Present scenarios:

```text
observed realized cost: verified cost ledger
lower bound impact: verified incidents only
plausible additional impact:
  based on audited missing-check strata and approved assumptions
upper scenario:
  sensitivity to severity / detection lag / false negatives
unpriced risk:
  reported separately, never treated as zero
```

Never add scenario estimates into the realized ledger and call them "actual costs". Report assumption bands alongside owner and confidence.

## 7. Measuring Remediation Cost and Durable Closure Rates

### 7.1. A Verifiable 40-Issue Funnel

Consider a **separate cohort** of 40 confirmed data-quality issues detected in 09/2026. By the observation cutoff, all applied cases have completed **30 days of post-consumer-application monitoring**:

| Milestone | Cases achieved | Share of 40 | Required proof |
| --- | ---: | ---: | --- |
| Confirmed issue intake | 40 | 100% | Incident key, source proof, impact owner. |
| Fix deployed | 32 | 80% | Source/code revision and change approval. |
| Source fix verified | 28 | 70% | Re-evaluation under exact source/rule/reference versions. |
| Required consumers applied | 26 | 65% | Consumer applied-generation receipts/reconciliation. |
| Recurrence within 30-day horizon | 3/26 | 11.54% of applied | Same root cause/contract post-apply. |
| **Durably resolved** | **23** | **57.5%** | Applied + zero recurrence across full 30-day window. |

Those 3 recurrences sit **within the 26 applied cases**, not added on top of 40. Do not label the 32 deployed fixes "resolved" when four are unverified at source, six have not reached consumers, and three recurred during observation.

### 7.2. Separate Rates to Curb Premature Optimism

\[
\mathrm{DeploymentRate}=\frac{32}{40}=80\%.
\]

\[
\mathrm{ConsumerApplyRate}=\frac{26}{40}=65\%.
\]

\[
\mathrm{DurableResolutionRate}
=\frac{23}{40}=57.5\%.
\]

\[
\mathrm{RecurrenceRate}_{30d}
=\frac{3}{26}\approx 11.54\%.
\]

Recurrence uses a denominator of 26 applied cases with full 30-day observation, not `3/40`, when specifically evaluating whether deployed fixes **relapsed**. Across periods, enforce the **same observation horizon and censoring rules**; never compare 1-day post-deploy metrics against a 30-day baseline.

### 7.3. Closure Requires Three Layers of Evidence

1. **Source:** defect fixed upstream at the authoritative source, versioned, audited, free of same-revision conflicts.
2. **Measurement:** mandatory rules/expected checks re-evaluated with valid outcomes/evidence; no ignored missing/stale/unresolved hard FAILs.
3. **Consumer:** downstream warehouses, APIs, reports, and required business processes have applied the right generation; retractions/compensations reconciled.

Only then evaluate **durability** across the observation window and root-cause recurrence. A ticket marked `CLOSED` while consumers still query stale amounts is **not** durably resolved.

### 7.4. Cost per Attempt, per Verified Fix, and per Durable Resolution

Given evidence-backed attribution of **12 million VND** of AFTER repair/replay cost specifically to this 40-issue cohort (this 12M is **already inside IF = 20M**, not added to COQ again):

```text
repair/replay allocation             12,000,000 VND
per deployed fix (32)                   375,000 VND
per source-verified fix (28)            428,571 VND
per consumer-applied fix (26)           461,538 VND
per durable resolution (23)             521,739 VND
```

Use these unit figures **only when the entire 12M is accurately attributed to this cohort**. They are four denominator perspectives over the **same cost pool**, **not** four additive expenses. If triage/audit/EF sit outside the 12M, label them "partial repair cost per resolution" rather than all-in.

### 7.5. Time-to-Detect and Time-to-Recover

Track distributions, not just averages:

- Time to detect = trusted detection time − earliest authoritative error occurrence.
- Time to acknowledge = owner first ACK − alert/detection time.
- Time to contain = downstream blocked/quarantined time − detection time.
- Time to source verify = source-verified time − confirmed issue time.
- Time to consumer apply = final required consumer applied time − verified source time.
- Time to durable closure = end of observation window − confirmed issue time (given zero recurrence).

Every timestamp requires timezone/source/system-time provenance. Open issues are **right-censored**; never drop them to compute an optimistic "mean time to repair" over quick cases alone. Use survival/censoring-aware methods for distributions, reporting p50/p95 across matched cohorts and horizons.

### 7.6. Repair Is Not Treating Symptoms by Deleting Records

Deleting FAIL rows raises pass rates while destroying **completeness** and corrupting consumers. Effective remediation restores business truth at the source or applies an approved exception, replays only the affected scope, re-checks dimensions, preserves lineage, and monitors recurrence. Never close an incident just because `COUNT(FAIL) = 0` after a partition vanished from the pipeline.

### 7.7. Root Cause Is the Right Unit for Prevention Measurement

If 20 issues stem from one currency-conversion bug, patching 20 rows cleans today's snapshot while tomorrow's feed breaks again. Fixing the producer contract and testing conversion cuts **recurrence** across feeds. Track:

```text
issues per root_cause_id over time
affected expected business population
reopen/recurrence within defined horizon
source/consumer verification
remediation and prevention costs
false positive/negative rates after rule version change
```

Never equate "20 tickets closed" with "20 root causes eliminated".

## 8. Separating Observed Deltas From Causal Impact

### 8.1. Before–After Deltas Are Descriptive Only

\[
\mathrm{ObservedRecurringDifference}
=115-76=39\ \text{million VND}.
\]

We can state **AFTER is 39 million VND lower than BASE** at equal expected events in this fixture under identical cost policy. **We cannot say "the project saved exactly 39 million VND"** without a counterfactual showing what would have happened without the intervention.

Potential confounders:

- Shifts in source/tenant/product mix and severity distribution.
- Promotions, holidays, seasonal peaks, outages, high-value order volume.
- Price book changes, labor rates, cloud pricing, FX rates, support unit costs.
- Rule version/threshold changes, sampling changes, FP/FN rates, measurement coverage.
- Late-booked or period-shifted EF settlements.
- Concurrent projects, staffing changes, external source corrections outside project scope.
- Deploying where last month was worst → regression to the mean.

### 8.2. Control Designs Strengthen Evaluation

Where safe and permissible, **randomized rollout** assigns equivalent sources/tenants/partitions to treatment vs. control without lowering minimum protective gates. Guard against spillover/leakage and ensure sufficient pre/post windows.

Without randomization, use matched comparison cohorts, interrupted time series, difference-in-differences (DiD), or synthetic controls — all requiring assumption checks. Never collapse impact into a single coefficient when groups differ in scale, risk mix, prices, and measurement shifts.

### 8.3. Illustrative DiD in Million VND per 10,000 Expected Events

Suppose:

| Group | Before | After | Change |
| --- | ---: | ---: | ---: |
| Treatment (improvement enabled) | 12.0 | 7.8 | −4.2 |
| Control (baseline maintained) | 11.5 | 10.9 | −0.6 |

\[
\mathrm{DiD}
= (7.8-12.0)-(10.9-11.5)
=-3.6
\]

in **million VND / 10,000 expected events**. Thus treatment cost fell **3.6 million / 10,000 expected events more than control** in this illustration. This remains an **assumption-dependent estimate**, not confirmed truth: test parallel trends, pre-period stability, stable composition, spillovers, pricing, and audit parity.

### 8.4. "Flat Control" Is Not a Guarantee

Even when control declines less than treatment, the intervention is not automatically the cause. Check:

- Did treatment and control follow similar trends **before** rollout?
- Did the project target the highest-defect cohort (selection bias)?
- Did customers/events migrate across groups, or did shared references cause contamination?
- Were defect confirmation standards, invoicing, and coverage identical?
- Did rare high-severity incidents dominate variance?
- Are there enough periods/sources to estimate uncertainty and clustering?

Never claim statistical significance from two monthly aggregate totals. Report effect sizes, uncertainty intervals, and limitations where data supports them.

### 8.5. Remediation Effectiveness Has More Layers Than Cost Reduction

Evaluate impact across:

1. **Source quality:** defective prevalence from independent audits, completeness, freshness.
2. **Measurement quality:** expected-vs-trusted rule coverage, U/STALE/MISSING, FP/FN.
3. **Process effectiveness:** first-pass repair yield, durable closure, recurrence, time to recovery.
4. **Business impact:** refunds, support load, SLAs, affected consumers, financial discrepancies.
5. **Cost economics:** realized P/A/IF/EF, cost per expected event, cost per durable resolution.
6. **Risk:** regulatory/security/critical harms that cannot be reduced to "savings".

Raising A to lower EF may look financially sound yet still violate compliance if source-truth accuracy goes unverified. Conversely, raising short-term COQ may be mandatory to eliminate unpriced legal risk.

### 8.6. Net Benefit Requires Complete Cost Scope

\[
\mathrm{NetBenefit}_{T}
=\mathrm{AttributableAvoidedCost}_{T}
  -\mathrm{IncrementalInterventionCost}_{T}.
\]

`AttributableAvoidedCost` does **not default to 39 million**; adjust for baseline trends, pricing, mix, horizon, and uncertainty. If the 30M one-time outlay sits outside operating budgets, do not subtract it again if it was already amortized into recurring prevention/appraisal.

NPV and discounted payback demand uncertainty-aware forecasts, cash timing, discount rates, and periodized cash flows. Never use one month's difference against a 30M outlay to promise rapid payback.

### 8.7. Guardrails Against Misguided Cost Optimization

Any proposal to lower inspection costs is evaluated **only after** clearing preconditions:

- Mandatory coverage and expected run schedules do not silently shrink.
- FN rates/risk stay within approved limits; negative-cohort audits continue.
- Source/consumer completeness does not degrade.
- Applicable/N/A/U/FAIL semantics remain intact.
- Sensitive data stays protected; compliance policies remain unbroken.
- Rollback, owner, evidence, and monitoring exist.

**DQ cost optimization is optimization constrained by quality and risk**, never picking the cheapest bill regardless of whether defects remain visible.

## 9. Metric Catalog Design, Evidence, and Report Versioning

### 9.1. Every Metric Needs an Executable Definition

| Metric ID | Grain, numerator / denominator | Pitfall to avoid |
| --- | --- | --- |
| `COQ_RECURRING_VND` | Sum distinct verified/approved cost events P+A+IF+EF per accounting period. | Re-summing the same invoice across joined incidents. |
| `COPQ_FAILURE_VND` | Sum IF+EF under the same boundary. | Mixing expected future losses into realized spend. |
| `COST_PER_EXPECTED_EVENT_VND` | COQ / verified expected logical source events. | Using raw deliveries as expected denominator. |
| `SOURCE_ARRIVAL_COVERAGE` | Arrived authoritative logical keys / verified expected source keys. | Assuming arrived = expected without a manifest. |
| `DQ_EVALUATOR_COVERAGE` | Trusted matching rule results / expected evaluable rule instances. | Treating worker timeouts as PASS or data FAIL. |
| `AUDIT_CONFIRMED_DEFECT_RATE` | Confirmed defective audited logical events / audited keys, with sampling design. | Treating unweighted stratified samples as population prevalence. |
| `DURABLE_REPAIR_RATE_30D` | Applied fixes with 30-day zero recurrence / confirmed issue intake (per cohort spec). | Calling deployed "durable" or dropping censored cases. |
| `REPAIR_COST_PER_DURABLE_CASE` | Approved attributable repair cost pool / durable outcomes. | Adding the repair pool onto total COQ again. |
| `TIME_TO_CONSUMER_APPLY` | Latest required consumer apply time − confirmed issue time. | Stopping the clock at source deploy, ignoring consumers. |
| `CHANGE_IN_RECURRING_COST` | Standardized BASE−AFTER under matched scope and price policy. | Labeling observed delta as causal savings. |

Each metric record carries `metric_id/version`, `period/cohort/cutoff`, `source/rule/reference/policy versions`, `numerator/denominator`, `unit/currency`, `source evidence refs`, `status`, and `owner`. Never publish an isolated percentage that forces readers to guess exclusions.

### 9.2. Data Lineage From Raw Cost Event to Dashboard

```mermaid
flowchart TD
    A["Finance invoice / timesheet / cloud bill"] --> D["Canonical cost events"]
    B["Producer expected manifests"] --> E["Source coverage"]
    C["DQ expected checks + trusted results"] --> F["Measurement coverage"]
    G["Incident and repair case ledger"] --> H["Repair funnel + recurrence"]
    D --> I["Periodized COQ by cost category"]
    E --> J["Comparable cost + DQ scorecard"]
    F --> J
    H --> J
    I --> J
    K["Price book + accounting policy + audit samples"] --> J
    J --> L["Versioned approved dashboard"]
    J --> M["Experiment / causal evaluation"]
```

Dashboards should allow authorized drill-down from costs to `cost_event_id`s and from quality verdicts to expected source/check populations. Never let ad-hoc joins multiply expenses when a cost event maps to many rule failures.

### 9.3. Authorization and Privacy

Finance ledgers hold invoices, labor rates, and customer refunds carrying sensitive data. Keep customer IDs, raw payloads, incident PII, and high-cardinality invoice IDs out of metric labels. Store aggregates by category/source/period, keep per-event drill-down evidence in ACL/retention-controlled stores, separate operational vs. finance approvals, and audit every amount/attribution edit.

### 9.4. Timing Policies: Incurred, Booked, Paid, Detected, and Closed

An error occurring in August, detected in September, refunded in October:

```text
error_occurred_at = 2026-08-23
detected_at       = 2026-09-01
cost_incurred_at  = 2026-09-05
booked_at         = 2026-10-02
paid_at           = 2026-10-15
```

Under an **incurred-period** cost table, it belongs to September; under **cash basis**, October. Never switch accounting bases between BASE and AFTER. Handle late finance closes via systematic accruals, backfills, or revisions while preserving as-of reports and policy documentation. Dates above are **examples**, not real logs.

### 9.5. Metric Snapshots and Corrections

```yaml
metric_snapshot:
  metric: "COQ_RECURRING_VND"
  definition_version: "coq-v1"
  accounting_basis: "incurred_period"
  source_population: "T1/ORDERS_A/expected_manifest"
  period: "2026-09"
  cutoff: "2026-10-15T00:00:00+07:00"
  price_book_version: "v1"
  outcome: "PROVISIONAL_UNTIL_COST_SOURCES_VERIFIED"
  numerator_vnd: null
  denominator_expected_events: 100000
  evidence_ref: "restricted-source-cost-manifest"
  lineage_generation: 1
```

If an invoice is revised post-cutoff, create **metric generation 2** and audit old/new deltas rather than silently mutating generation 1. Unverified ledgers must carry `PROVISIONAL`, not `PASS` merely because a `SELECT` returned rows.

### 9.6. Alert on Measurement Health, Not Just Cost Spikes

Alert on:

1. Expected Finance cost exports missing past SLA.
2. Arrived source keys abnormally low vs. 100,000 expected keys, or missing partitions.
3. Mandatory DQ checks lacking matching trusted receipts.
4. Rising U/N/A/MISSING/STALE rates, especially on hard accuracy/uniqueness controls.
5. High-severity EF cost spikes without waiting for averages to move.
6. High repair IF alongside low durable closure → repeated retries and missing consumer proof.
7. Downstream generation lag exceeding SLA after source fixes deploy.
8. Post-release FP spikes or unusual quarantine surges.
9. Cost allocation shares failing to sum to 100%, duplicate invoice/cost IDs, or missing evidence.
10. Dashboards stale past expected run/snapshot deadlines.

### 9.7. Concise Governance Scorecard Without Obscuring Meaning

```text
period: 2026-09 (synthetic)
expected source: 100,000
arrived source: 99,500            source coverage: 99.5%
expected evaluable checks: 398,000
trusted matching checks: 397,204  evaluator coverage: 99.8%
audit sample: 10,000
confirmed audit defects: 55      sample rate: 0.55%

P / A / IF / EF: 13 / 18 / 20 / 25 million VND
COQ recurring: 76 million VND
COPQ: 45 million VND
COQ / expected event: 760 VND
observed baseline difference: 39 million VND lower
one-time implementation outlay: 30 million VND (not recurring)

repair cohort: 40 confirmed, 32 deployed, 28 verified,
               26 applied, 3 recurrences, 23 durable
causal savings: NOT_ESTABLISHED
consumer financial effect: NOT_ESTABLISHED_WITHOUT_APPLY_PROOF
```

**All numbers are synthetic.** Even 99.8% coverage leaves 796 untrusted expected checks; if policy mandates 100% coverage, the period cannot be declared "fully measured" or certified across all six dimensions.

## 10. PostgreSQL: Expected Source, Audit Evidence, and Cost Ledger

The commands below create an **empty practice schema** `dq_ops` in PostgreSQL. Do not run on live production tables. Use `numeric` for money, enforce primary/unique keys, and maintain explicit cost-event grain. `evidence_ref` strings are synthetic labels, **not** audited invoices.

### 10.1. Study Windows and Check Results Table

```sql
CREATE SCHEMA IF NOT EXISTS dq_ops;

CREATE TABLE dq_ops.study_windows (
    period_code text PRIMARY KEY
        CHECK (period_code IN ('BASE','AFTER')),
    started_at timestamptz NOT NULL,
    ended_at timestamptz NOT NULL,
    expected_source_keys bigint NOT NULL
        CHECK (expected_source_keys>=0),
    arrived_canonical_keys bigint NOT NULL
        CHECK (arrived_canonical_keys>=0),
    expected_evaluable_checks bigint NOT NULL
        CHECK (expected_evaluable_checks>=0),
    trusted_matching_checks bigint NOT NULL
        CHECK (trusted_matching_checks>=0),
    audited_logical_keys bigint NOT NULL
        CHECK (audited_logical_keys>=0),
    confirmed_defective_in_audit bigint NOT NULL
        CHECK (confirmed_defective_in_audit>=0),
    source_manifest_ref text NOT NULL,
    audit_design_ref text NOT NULL,
    rule_set_version text NOT NULL,
    price_book_version text NOT NULL,
    CHECK (ended_at>started_at),
    CHECK (arrived_canonical_keys<=expected_source_keys),
    CHECK (
        trusted_matching_checks<=expected_evaluable_checks
    ),
    CHECK (
        confirmed_defective_in_audit<=audited_logical_keys
    )
);

INSERT INTO dq_ops.study_windows (
    period_code,started_at,ended_at,
    expected_source_keys,arrived_canonical_keys,
    expected_evaluable_checks,trusted_matching_checks,
    audited_logical_keys,confirmed_defective_in_audit,
    source_manifest_ref,audit_design_ref,
    rule_set_version,price_book_version
)
VALUES
(
    'BASE',
    '2026-08-01 00:00+07','2026-09-01 00:00+07',
    100000,98000,392000,388080,
    10000,120,
    'synthetic-manifest-aug',
    'synthetic-stratified-audit-v1',
    'compatible-rules-v1','labor-cloud-price-v1'
),
(
    'AFTER',
    '2026-09-01 00:00+07','2026-10-01 00:00+07',
    100000,99500,398000,397204,
    10000,55,
    'synthetic-manifest-sep',
    'synthetic-stratified-audit-v1',
    'compatible-rules-v1','labor-cloud-price-v1'
);
```

SQL check constraints enforce partial numeric consistency only — they **do not** prove manifests or audits are genuinely verified. Production requires independent expected source manifests, DQ receipts, and signed audit-selection records; `study_windows` stores post-reconciliation aggregates. If the rule catalog changes, update definitions/versions and sampling comparability rather than hardcoding four checks per row.

### 10.2. Cost Event Ledger: One Row per Evidence-Backed Expense

```sql
CREATE TABLE dq_ops.cost_events (
    cost_event_id text PRIMARY KEY,
    period_code text NOT NULL
        REFERENCES dq_ops.study_windows(period_code),
    category text NOT NULL CHECK (
        category IN (
            'PREVENTION','APPRAISAL',
            'INTERNAL_FAILURE','EXTERNAL_FAILURE'
        )
    ),
    cost_driver text NOT NULL,
    units numeric(18,0) NOT NULL CHECK (units>=0),
    unit_name text NOT NULL,
    unit_price_vnd numeric(20,0) NOT NULL
        CHECK (unit_price_vnd>=0),
    amount_vnd numeric(28,0)
        GENERATED ALWAYS AS (
            units*unit_price_vnd
        ) STORED,
    incurred_on date NOT NULL,
    evidence_kind text NOT NULL,
    evidence_ref text NOT NULL,
    price_book_version text NOT NULL,
    allocation_note text NOT NULL,
    UNIQUE (period_code,evidence_kind,evidence_ref)
);

CREATE INDEX dq_cost_period_category_idx
ON dq_ops.cost_events(period_code,category);
```

This ledger uses **gross-positive costs** for simplicity; credits/refund reversals belong in an adjustment ledger linked to original cost events with proper document types/signs rather than inserting arbitrary negative rows that break provenance. `unit_price_vnd` represents an approved fully loaded or marginal rate per policy; never assume labor opportunity cost automatically equals cash outlay.

### 10.3. Load 16 Cost Events With Transparent Unit Pricing

```sql
INSERT INTO dq_ops.cost_events (
    cost_event_id,period_code,category,
    cost_driver,units,unit_name,unit_price_vnd,
    incurred_on,evidence_kind,evidence_ref,
    price_book_version,allocation_note
)
VALUES
-- BASE: prevention 4m + 4m = 8m
('B-P1','BASE','PREVENTION',
 'training_and_source_guides',40,'hour',100000,
 '2026-08-10','TIMESHEET','synthetic-B-P1',
 'v1','direct synthetic activity'),
('B-P2','BASE','PREVENTION',
 'producer_guard_maintenance',40,'hour',100000,
 '2026-08-12','TIMESHEET','synthetic-B-P2',
 'v1','direct synthetic activity'),
-- BASE: appraisal 7m + 5m = 12m
('B-A1','BASE','APPRAISAL',
 'quality_compute_checks',200000,'check',35,
 '2026-08-18','CLOUD_BILL','synthetic-B-A1',
 'v1','billed metered checks, not expected rule count'),
('B-A2','BASE','APPRAISAL',
 'manual_independent_audit',50,'hour',100000,
 '2026-08-20','TIMESHEET','synthetic-B-A2',
 'v1','direct sampled audit effort'),
-- BASE: internal failure 12m + 18m = 30m
('B-I1','BASE','INTERNAL_FAILURE',
 'defect_triage',120,'hour',100000,
 '2026-08-21','TIMESHEET','synthetic-B-I1',
 'v1','incident-driven triage'),
('B-I2','BASE','INTERNAL_FAILURE',
 'source_repair_and_replay',180,'hour',100000,
 '2026-08-25','TIMESHEET','synthetic-B-I2',
 'v1','repair and revalidation'),
-- BASE: external failure 40m + 25m = 65m
('B-E1','BASE','EXTERNAL_FAILURE',
 'customer_compensation',400,'case',100000,
 '2026-08-27','PAYMENT','synthetic-B-E1',
 'v1','verified synthetic refunds'),
('B-E2','BASE','EXTERNAL_FAILURE',
 'customer_support_rework',250,'hour',100000,
 '2026-08-29','TIMESHEET','synthetic-B-E2',
 'v1','customer-facing support'),

-- AFTER: prevention 6m + 7m = 13m
('A-P1','AFTER','PREVENTION',
 'producer_guard_maintenance',60,'hour',100000,
 '2026-09-10','TIMESHEET','synthetic-A-P1',
 'v1','recurring post-rollout maintenance'),
('A-P2','AFTER','PREVENTION',
 'quality_training',70,'hour',100000,
 '2026-09-12','TIMESHEET','synthetic-A-P2',
 'v1','recurring training, not one-time outlay'),
-- AFTER: appraisal 10m + 8m = 18m
('A-A1','AFTER','APPRAISAL',
 'quality_compute_checks',250000,'check',40,
 '2026-09-18','CLOUD_BILL','synthetic-A-A1',
 'v1','billed metered checks, not expected rule count'),
('A-A2','AFTER','APPRAISAL',
 'manual_independent_audit',80,'hour',100000,
 '2026-09-20','TIMESHEET','synthetic-A-A2',
 'v1','sampling and evidence review'),
-- AFTER: internal failure 8m + 12m = 20m
('A-I1','AFTER','INTERNAL_FAILURE',
 'defect_triage',80,'hour',100000,
 '2026-09-21','TIMESHEET','synthetic-A-I1',
 'v1','incident-driven triage'),
('A-I2','AFTER','INTERNAL_FAILURE',
 'source_repair_and_replay',120,'hour',100000,
 '2026-09-25','TIMESHEET','synthetic-A-I2',
 'v1','assumed attributable to repair cohort'),
-- AFTER: external failure 15m + 10m = 25m
('A-E1','AFTER','EXTERNAL_FAILURE',
 'customer_compensation',150,'case',100000,
 '2026-09-27','PAYMENT','synthetic-A-E1',
 'v1','verified synthetic refunds'),
('A-E2','AFTER','EXTERNAL_FAILURE',
 'customer_support_rework',100,'hour',100000,
 '2026-09-29','TIMESHEET','synthetic-A-E2',
 'v1','customer-facing support');
```

Note: `quality_compute_checks` in the cost ledger tracks **200,000 / 250,000 billable check-units**, distinct from `expected_evaluable_checks = 392,000 / 398,000` in the evaluation ledger. One billable unit may represent a batch query or CPU task while a rule instance is one logical evaluation; each needs its own metric contract. Never use cost-driver unit counts as the DQ coverage denominator.

### 10.4. One-Time Project Outlay: Avoid Double-Counting With Recurring P/A

```sql
CREATE TABLE dq_ops.project_outlays (
    outlay_id text PRIMARY KEY,
    project_id text NOT NULL,
    incurred_on date NOT NULL,
    amount_vnd numeric(24,0) NOT NULL
        CHECK (amount_vnd>=0),
    cost_scope text NOT NULL
        CHECK (cost_scope='ONE_TIME_OUTSIDE_RECURRING'),
    evidence_ref text NOT NULL UNIQUE
);

INSERT INTO dq_ops.project_outlays (
    outlay_id,project_id,incurred_on,
    amount_vnd,cost_scope,evidence_ref
)
VALUES (
    'INV-GUARD-1','DQ-GUARD-ROLL-OUT',
    '2026-09-01',30000000,
    'ONE_TIME_OUTSIDE_RECURRING',
    'synthetic-project-outlay'
);
```

If Finance decides to capitalize/amortize the 30M outlay, **never** keep listing it outside recurring budgets while simultaneously booking amortization into P/A every period without adjusting comparisons. Document approved accounting rules, `accounting_basis/version`, and reconcile with Finance.

### 10.5. Verify Uniqueness and Evidence Completeness in Cost Ledger

```sql
-- DDL keys prevent exact duplicate cost_event_id/evidence_ref.
-- Independent source reconciliation is still required.
SELECT
    period_code,
    COUNT(*) AS cost_events,
    COUNT(*) FILTER (
        WHERE evidence_ref IS NULL
           OR BTRIM(evidence_ref)=''
    ) AS missing_evidence_refs,
    SUM(amount_vnd) AS recognized_total_vnd
FROM dq_ops.cost_events
GROUP BY period_code
ORDER BY period_code;
```

Expected: **8 cost events** per period, zero blank evidence locators, totals 115M and 76M. Synthetic `evidence_ref` strings are not real Finance proof; claiming verified realized costs requires provenance/approvals, expected expense export reconciliation, and sign-off rather than mere `NOT NULL` columns.

## 11. PostgreSQL: Compute Costs, Changes, and Coverage Guardrails

### 11.1. Cost Report by Category

```sql
WITH by_category AS (
    SELECT
        period_code,category,
        SUM(amount_vnd) AS amount_vnd
    FROM dq_ops.cost_events
    GROUP BY period_code,category
)
SELECT
    category,
    SUM(amount_vnd) FILTER (
        WHERE period_code='BASE'
    ) AS base_vnd,
    SUM(amount_vnd) FILTER (
        WHERE period_code='AFTER'
    ) AS after_vnd,
    SUM(amount_vnd) FILTER (
        WHERE period_code='AFTER'
    ) - SUM(amount_vnd) FILTER (
        WHERE period_code='BASE'
    ) AS after_minus_base_vnd
FROM by_category
GROUP BY category
ORDER BY category;
```

In this fixture, every category has cost events in both periods so all deltas are non-null numbers. In real data, a period/category **may lack rows because cost feeds have not closed**; never default NULL to 0 without verifying cost-source completeness via expected inventories and collection states before calling `COALESCE(..., 0)`.

**Oracle in million VND:**

```text
APPRAISAL:        BASE 12  AFTER 18  DELTA +6
EXTERNAL_FAILURE: BASE 65  AFTER 25  DELTA -40
INTERNAL_FAILURE: BASE 30  AFTER 20  DELTA -10
PREVENTION:       BASE  8  AFTER 13  DELTA +5
```

### 11.2. COQ, COPQ, and Prevention/Appraisal

```sql
SELECT
    period_code,
    SUM(amount_vnd) AS coq_recurring_vnd,
    SUM(amount_vnd) FILTER (
        WHERE category IN (
            'INTERNAL_FAILURE','EXTERNAL_FAILURE'
        )
    ) AS copq_failure_vnd,
    SUM(amount_vnd) FILTER (
        WHERE category IN (
            'PREVENTION','APPRAISAL'
        )
    ) AS prevention_appraisal_vnd,
    COUNT(DISTINCT cost_event_id) AS cost_events
FROM dq_ops.cost_events
GROUP BY period_code
ORDER BY period_code;
```

Results:

| Period | COQ (VND) | COPQ (VND) | P+A (VND) | Events |
| --- | ---: | ---: | ---: | ---: |
| BASE | 115,000,000 | 95,000,000 | 20,000,000 | 8 |
| AFTER | 76,000,000 | 45,000,000 | 31,000,000 | 8 |

To slice subtotals by source/incident, **never join `cost_events` directly to `rule_fail_instances`** and `SUM(cost.amount)`: 1:n fanout inflates costs. Aggregate cost per `cost_event_id` first, or allocate `cost_id → incident_id` with shares summing strictly to 1 before slicing by dimension.

### 11.3. Observed Cost Difference Without Attributing Cause

```sql
WITH totals AS (
    SELECT
        period_code,
        SUM(amount_vnd) AS total_vnd
    FROM dq_ops.cost_events
    GROUP BY period_code
)
SELECT
    b.total_vnd AS baseline_recurring_vnd,
    a.total_vnd AS after_recurring_vnd,
    b.total_vnd-a.total_vnd
        AS observed_recurring_difference_vnd,
    (b.total_vnd-a.total_vnd)
      -(SELECT SUM(amount_vnd)
        FROM dq_ops.project_outlays
        WHERE project_id='DQ-GUARD-ROLL-OUT')
        AS one_period_arithmetic_net_vnd
FROM totals AS b
CROSS JOIN totals AS a
WHERE b.period_code='BASE'
  AND a.period_code='AFTER';
```

Expected: **115m, 76m, 39m, 9m VND**. `one_period_arithmetic_net_vnd` holds only for a **single-period calculation where the 30m project cost is outside P/A/IF/EF**. Adjust the query if project outlays are missing or amortized into recurring ledgers; never treat 9m as proven causal net benefit.

### 11.4. Source Coverage, Execution Coverage, and Audit Sample

```sql
SELECT
    period_code,
    expected_source_keys,
    arrived_canonical_keys,
    expected_source_keys-arrived_canonical_keys
        AS missing_source_keys,
    ROUND(
        100.0*arrived_canonical_keys
        /NULLIF(expected_source_keys,0),
        2
    ) AS source_coverage_pct,
    expected_evaluable_checks,
    trusted_matching_checks,
    expected_evaluable_checks-trusted_matching_checks
        AS missing_or_untrusted_checks,
    ROUND(
        100.0*trusted_matching_checks
        /NULLIF(expected_evaluable_checks,0),
        2
    ) AS evaluation_coverage_pct,
    audited_logical_keys,
    confirmed_defective_in_audit,
    ROUND(
        100.0*confirmed_defective_in_audit
        /NULLIF(audited_logical_keys,0),
        3
    ) AS unweighted_sample_defect_pct
FROM dq_ops.study_windows
ORDER BY period_code;
```

Expected:

```text
BASE:
  source missing 2000; source 98.00%
  missing/untrusted checks 3920; evaluator 99.00%
  sample 120/10000; unweighted defect 1.200%
AFTER:
  source missing 500; source 99.50%
  missing/untrusted checks 796; evaluator 99.80%
  sample 55/10000; unweighted defect 0.550%
```

When expected = 0, `NULLIF` returns NULL rather than a fake 100%. Aggregate `MISSING/UNTRUSTED` is only a count delta; separating `MISSING_RESULT / STALE_RESULT / ERROR` requires a **per-expected-check ledger** and version checks. Summary SQL on `study_windows` cannot prove absence of duplicate receipts or signed manifests.

### 11.5. Cost per Expected Logical Event

```sql
WITH period_cost AS (
    SELECT
        period_code,
        SUM(amount_vnd) AS total_vnd
    FROM dq_ops.cost_events
    GROUP BY period_code
)
SELECT
    w.period_code,
    c.total_vnd,
    w.expected_source_keys,
    ROUND(
        c.total_vnd
        /NULLIF(w.expected_source_keys,0),
        2
    ) AS vnd_per_expected_order
FROM period_cost AS c
JOIN dq_ops.study_windows AS w
  ON w.period_code=c.period_code
ORDER BY w.period_code;
```

BASE = 1,150.00 VND/expected order and AFTER = 760.00 VND/expected order. Keeping `expected_source_keys` as the denominator stops upstream source outages from distorting cost per arrived event and failing to reflect cost over required exposure.

### 11.6. Unit Rate Analysis and Price–Volume–Mix

Cost changes can stem from **unit rates**, such as compute checks:

```text
BASE: 200,000 billed units x 35 VND = 7m VND
AFTER: 250,000 billed units x 40 VND = 10m VND

observed increase: 3m VND
price effect at BASE units:
  (40-35) x 200,000 = 1m VND
volume effect at AFTER unit price:
  (250,000-200,000) x 40 = 2m VND
total 3m VND
```

This is a **decomposition convention** (pricing at BASE quantity, volume at AFTER price), not causal proof; another convention allocates the interaction differently. Comparing cost per trusted check also requires mapping cloud billable units to actual trusted rule instances, which do not automatically match 1:1.

### 11.7. Allocation Table When One Expense Serves Multiple Incidents

```sql
CREATE TABLE dq_ops.cost_allocations (
    cost_event_id text NOT NULL
        REFERENCES dq_ops.cost_events,
    incident_id text NOT NULL,
    allocation_share numeric(8,6) NOT NULL
        CHECK (allocation_share>=0
            AND allocation_share<=1),
    allocation_basis text NOT NULL,
    evidence_ref text NOT NULL,
    PRIMARY KEY (cost_event_id,incident_id)
);

-- Illustration: A-I2 is allocated to two synthetic
-- root-cause groups, without creating a new cost event.
INSERT INTO dq_ops.cost_allocations (
    cost_event_id,incident_id,
    allocation_share,allocation_basis,evidence_ref
)
VALUES
('A-I2','RC-SOURCE',0.750000,'approved-time-split',
 'synthetic-allocation-A-I2-S'),
('A-I2','RC-CONSUMER',0.250000,'approved-time-split',
 'synthetic-allocation-A-I2-C');

SELECT
    cost_event_id,
    SUM(allocation_share) AS total_allocation,
    CASE WHEN SUM(allocation_share)=1
         THEN 'ALLOCATED'
         ELSE 'INCOMPLETE_OR_OVERALLOCATED'
    END AS allocation_state
FROM dq_ops.cost_allocations
GROUP BY cost_event_id;
```

Expected: `A-I2` total = `1.000000`. Querying cost by incident:

```sql
SELECT
    a.incident_id,
    SUM(c.amount_vnd*a.allocation_share)
        AS allocated_vnd
FROM dq_ops.cost_allocations AS a
JOIN dq_ops.cost_events AS c
  ON c.cost_event_id=a.cost_event_id
GROUP BY a.incident_id
ORDER BY a.incident_id;
```

From `A-I2 = 12m`: `RC-SOURCE = 9m` and `RC-CONSUMER = 3m`. This **allocates** the same 12m already inside AFTER IF; never add 9m + 3m onto 76m again. Unassigned invoices stay in total COQ while breakdown views show `UNALLOCATED`.

### 11.8. Two SQL Traps That Inflate Costs

**Trap 1 — 1:n JOIN before `SUM(cost)`:**

```sql
-- INCORRECT idea:
-- SELECT SUM(c.amount_vnd)
-- FROM cost_events c
-- JOIN incident_rule_failures f
-- ON f.incident_id = c.incident_id;
--
-- Each invoice may fan out to many FAIL rows.
```

**Trap 2 — Counting SQL PASS queries instead of the execution ledger:** `SELECT CASE WHEN ... THEN 'PASS'` computes simulated outcomes, not proof that workers ran, commits succeeded, or rule/reference versions matched. Never treat an oracle SQL query as actual measurement coverage.

### 11.9. Independent Checks Needed When Syncing With Finance

For production dashboards, add:

- Expected finance export partitions/periods from billing/ERP reconciled against arrivals.
- Exact cost event IDs, invoice signatures/statuses, reversals/credit allocations.
- Approved timesheets, labor rate versions, tax/currency/FX normalization.
- Evidence-level total reconciliation against cost center / GL accounts prior to incident allocation.
- Close-through / as-of cutoffs, restatements, and delayed invoices.
- PII/ACL controls and separation of duties between defect reporters and cost approvers.

The SQL fixture models structure only and **does not self-verify** those upstream sources.

## 12. PostgreSQL: Remediation Funnel, Consumer Proof, and Recurrence Check

### 12.1. Issues Table With Meaningful Timestamps

```sql
CREATE TABLE dq_ops.repair_cases (
    case_id text PRIMARY KEY,
    cohort_period text NOT NULL
        REFERENCES dq_ops.study_windows(period_code),
    root_cause_group text NOT NULL,
    detected_at timestamptz NOT NULL,
    deployed_at timestamptz,
    source_verified_at timestamptz,
    consumer_applied_at timestamptz,
    recurrence_at timestamptz,
    owner_id text NOT NULL,
    evidence_ref text NOT NULL,
    CHECK (
        deployed_at IS NULL
        OR deployed_at>=detected_at
    ),
    CHECK (
        source_verified_at IS NULL
        OR (deployed_at IS NOT NULL
            AND source_verified_at>=deployed_at)
    ),
    CHECK (
        consumer_applied_at IS NULL
        OR (source_verified_at IS NOT NULL
            AND consumer_applied_at>=source_verified_at)
    ),
    CHECK (
        recurrence_at IS NULL
        OR (consumer_applied_at IS NOT NULL
            AND recurrence_at>consumer_applied_at)
    )
);
```

In production, an issue can require multiple consumer receipts, so `consumer_applied_at` must be the **latest timestamp across every required consumer** once set equality/generation checks pass — never a manually typed timestamp. The demo table aggregates into one column for focus; production should keep `repair_case_consumers(case_id,consumer_id,required_generation,applied_generation,evidence_ref)` and verify completeness against the expected consumer inventory.

### 12.2. Fixture: 40 Cases, 32 Deployed, 28 Verified, 26 Applied, 3 Recurred

```sql
INSERT INTO dq_ops.repair_cases (
    case_id,cohort_period,root_cause_group,
    detected_at,deployed_at,source_verified_at,
    consumer_applied_at,recurrence_at,
    owner_id,evidence_ref
)
SELECT
    'CASE-'||LPAD(n::text,2,'0'),
    'AFTER',
    CASE WHEN n%2=0
         THEN 'RC-SOURCE'
         ELSE 'RC-CONSUMER'
    END,
    '2026-09-02 09:00+07'::timestamptz,
    CASE WHEN n<=32
         THEN '2026-09-05 09:00+07'::timestamptz
    END,
    CASE WHEN n<=28
         THEN '2026-09-08 09:00+07'::timestamptz
    END,
    CASE WHEN n<=26
         THEN '2026-09-12 09:00+07'::timestamptz
    END,
    CASE WHEN n<=3
         THEN '2026-09-25 09:00+07'::timestamptz
    END,
    'synthetic-dq-steward',
    'synthetic-case-evidence-'
        ||LPAD(n::text,2,'0')
FROM generate_series(1,40) AS cases(n);
```

Identical dates across cases come from **synthetic `generate_series` fixtures**, not proof that 40 tickets moved in lockstep. Join root-cause cases to cost allocations via **approved mappings**, not by guessing causal spend from matching group names.

### 12.3. Check Cohort Maturity Before Marking Durable

Choose `observation_cutoff = 2026-10-31 09:00+07`, exceeding 30 days from `consumer_applied_at = 2026-09-12 09:00+07` for all 26 applied cases:

```sql
WITH p AS (
    SELECT
        '2026-10-31 09:00+07'::timestamptz
            AS observation_cutoff
),
scored AS (
    SELECT
        c.*,
        p.observation_cutoff,
        (
            c.consumer_applied_at IS NOT NULL
            AND c.consumer_applied_at
                + INTERVAL '30 days'
                <=p.observation_cutoff
        ) AS matured_30d,
        (
            c.recurrence_at IS NOT NULL
            AND c.consumer_applied_at IS NOT NULL
            AND c.recurrence_at
                <=c.consumer_applied_at
                    +INTERVAL '30 days'
        ) AS recurred_within_30d
    FROM dq_ops.repair_cases AS c
    CROSS JOIN p
    WHERE c.cohort_period='AFTER'
)
SELECT
    COUNT(*) AS confirmed_intake,
    COUNT(*) FILTER (
        WHERE deployed_at IS NOT NULL
    ) AS deployed,
    COUNT(*) FILTER (
        WHERE source_verified_at IS NOT NULL
    ) AS source_verified,
    COUNT(*) FILTER (
        WHERE consumer_applied_at IS NOT NULL
    ) AS consumer_applied,
    COUNT(*) FILTER (
        WHERE matured_30d
    ) AS applied_with_complete_30d_observation,
    COUNT(*) FILTER (
        WHERE matured_30d AND recurred_within_30d
    ) AS recurred_30d,
    COUNT(*) FILTER (
        WHERE matured_30d AND NOT recurred_within_30d
    ) AS durably_resolved_30d
FROM scored;
```

Expected:

```text
confirmed_intake                         40
deployed                                 32
source_verified                          28
consumer_applied                         26
applied_with_complete_30d_observation   26
recurred_30d                              3
durably_resolved_30d                    23
```

In live data, cases short of 30 days are **right-censored**, neither durable nor failed. `recurrence_at` is trustworthy only with monitoring across the full expected source/consumer scope; if monitoring stops, a NULL `recurrence_at` proves nothing. Require **recurrence observation coverage** before confirming durability.

### 12.4. Cohort Rates and Denominators

```sql
WITH s AS (
    SELECT
        COUNT(*)::numeric AS total,
        COUNT(*) FILTER (
            WHERE deployed_at IS NOT NULL
        )::numeric AS deployed,
        COUNT(*) FILTER (
            WHERE source_verified_at IS NOT NULL
        )::numeric AS source_verified,
        COUNT(*) FILTER (
            WHERE consumer_applied_at IS NOT NULL
        )::numeric AS applied,
        COUNT(*) FILTER (
            WHERE consumer_applied_at IS NOT NULL
              AND consumer_applied_at
                +'30 days'::interval
                <='2026-10-31 09:00+07'::timestamptz
              AND (
                recurrence_at IS NULL
                OR recurrence_at
                   >consumer_applied_at
                     +'30 days'::interval
              )
        )::numeric AS durable
    FROM dq_ops.repair_cases
    WHERE cohort_period='AFTER'
)
SELECT
    ROUND(100*deployed/NULLIF(total,0),2)
        AS deployment_pct,
    ROUND(100*source_verified/NULLIF(total,0),2)
        AS source_verified_pct,
    ROUND(100*applied/NULLIF(total,0),2)
        AS consumer_applied_pct,
    ROUND(100*durable/NULLIF(total,0),2)
        AS durable_resolution_pct
FROM s;
```

Results: `80.00% / 70.00% / 65.00% / 57.50%`. Never report `durable = 23/26` when the metric definition is **durable resolution over the 40 intake cases**; `23/26 ≈ 88.46%` can be reported under a distinct metric name as **conditional durability among applied-matured cases**. `recurrence = 3/26 ≈ 11.54%` is likewise a conditional rate.

### 12.5. Repair Cost per Durable Resolution: Same Cost Pool, Never Counted Twice

Assume **cost event A-I2 = 12m** represents direct repair/replay spend for this entire 40-case cohort — a **fixture assumption** requiring explicit mapping proof in production.

```sql
WITH repair_pool AS (
    SELECT
        SUM(amount_vnd) AS repair_vnd
    FROM dq_ops.cost_events
    WHERE period_code='AFTER'
      AND category='INTERNAL_FAILURE'
      AND cost_driver='source_repair_and_replay'
),
durable AS (
    SELECT
        COUNT(*) AS cases
    FROM dq_ops.repair_cases
    WHERE cohort_period='AFTER'
      AND consumer_applied_at IS NOT NULL
      AND consumer_applied_at
            + INTERVAL '30 days'
            <= '2026-10-31 09:00+07'::timestamptz
      AND (
        recurrence_at IS NULL
        OR recurrence_at
          >consumer_applied_at+INTERVAL '30 days'
      )
)
SELECT
    repair_pool.repair_vnd,
    durable.cases AS durable_cases,
    ROUND(
        repair_pool.repair_vnd
        /NULLIF(durable.cases,0),
        0
    ) AS repair_vnd_per_durable_case
FROM repair_pool CROSS JOIN durable;
```

Expected: `12,000,000 VND / 23 = 521,739 VND` rounded to nearest VND. This is strictly the **repair/replay component cost**, not all-in incident cost. It already sits inside AFTER IF 20M, not an extra charge beyond AFTER COQ 76M.

### 12.6. Multi-Consumer Cases: Stricter Closure Rules

Suppose `CASE-08` is fixed at source, consumer A applied generation 2, and consumer B remains on generation 1. When business requires both A and B:

```text
source_verified = true
required_consumers = {A,B}
applied_generations = {A:2,B:1}
expected_generation = 2

consumer_applied = false
durable_resolved = false
```

Never take `MAX(applied_generation)` to mark the case complete; require **every required consumer** to reach the right generation and pass source-vs-consumer key/amount reconciliation. Any exception/waiver must record scope, approver, expiry, and residual risk.

### 12.7. Cost of Rework Loops

A case fixed three times can look like:

```text
attempt 1: deploy then failed verification
attempt 2: source verified, downstream stale
attempt 3: source+all consumers applied, no recurrence
```

Costs across all three attempts belong to the same incident/case; success counts **do not inflate to 3 cases repaired**. Track `repair_attempt_count`, `reopen_count`, `cost_per_attempt`, and `cost_per_durable_case` together to expose waste from treating symptoms rather than root causes.

## 13. Self-Contained Java 17: Verify Cost Calculations and Repair Funnel

This is a **standalone Java 17 program** using only the standard library, encoding the exact 16 synthetic cost events, 2 study windows, and 40 synthetic repair cases above. It does not connect to Finance/SQL, fabricate signed evidence, or **replace a real measurement ledger**. Its purpose is to give learners a deterministic mathematical oracle validating denominators, exact money arithmetic, and duplicate cost IDs before building services.

### 13.1. Program Contract

```text
inputs:
  verified-by-assumption study periods
  unique 16 synthetic cost events
  fixed currency VND and price policy
  30m one-time outlay outside recurring COQ
  40 repair cases with known observation cutoff

outputs asserted:
  BASE P8 A12 IF30 EF65 COQ115 COPQ95 (million VND)
  AFTER P13 A18 IF20 EF25 COQ76 COPQ45
  observed difference 39m, simple one-period net 9m
  BASE source 98%, evaluator 99%, audit 1.20%
  AFTER source 99.5%, evaluator 99.8%, audit 0.55%
  repair 40 / deployed32 / verified28 / applied26
  recurrence3 / durable23 / repair cost-per-durable 521739 VND
```

### 13.2. Java 17 — Data Model and Cost Validation

Save the **single Java block below** into a file named `QualityCostEffectivenessDemo.java`. Use `BigDecimal` for currency amounts; never use `double`, mix currencies, or round intermediate cost events.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class QualityCostEffectivenessDemo {

    enum CostCategory {
        PREVENTION,
        APPRAISAL,
        INTERNAL_FAILURE,
        EXTERNAL_FAILURE
    }

    record Period(
        String code,
        long expectedSource,
        long canonicalArrived,
        long expectedChecks,
        long trustedChecks,
        long auditedCount,
        long confirmedAuditedDefects
    ) {
        Period {
            Objects.requireNonNull(code);
            if (expectedSource < 0
                || canonicalArrived < 0
                || canonicalArrived > expectedSource
                || expectedChecks < 0
                || trustedChecks < 0
                || trustedChecks > expectedChecks
                || auditedCount < 0
                || confirmedAuditedDefects < 0
                || confirmedAuditedDefects > auditedCount) {
                throw new IllegalArgumentException(
                    "INVALID_PERIOD_COUNTS"
                );
            }
        }
    }

    record CostEvent(
        String id,
        String period,
        CostCategory category,
        String driver,
        long units,
        long unitPriceVnd,
        String evidenceRef
    ) {
        CostEvent {
            Objects.requireNonNull(id);
            Objects.requireNonNull(period);
            Objects.requireNonNull(category);
            Objects.requireNonNull(driver);
            Objects.requireNonNull(evidenceRef);
            if (units < 0 || unitPriceVnd < 0) {
                throw new IllegalArgumentException(
                    "NEGATIVE_COST_COMPONENT"
                );
            }
        }
        BigDecimal amountVnd() {
            return BigDecimal.valueOf(units)
                .multiply(
                    BigDecimal.valueOf(unitPriceVnd)
                );
        }
    }

    record CostTotals(
        BigDecimal prevention,
        BigDecimal appraisal,
        BigDecimal internalFailure,
        BigDecimal externalFailure
    ) {
        BigDecimal recurring() {
            return prevention.add(appraisal)
                .add(internalFailure)
                .add(externalFailure);
        }
        BigDecimal failure() {
            return internalFailure.add(externalFailure);
        }
        BigDecimal preventionAndAppraisal() {
            return prevention.add(appraisal);
        }
    }

    record RepairCase(
        int id,
        LocalDate detectedOn,
        LocalDate deployedOn,
        LocalDate sourceVerifiedOn,
        LocalDate consumerAppliedOn,
        LocalDate recurredOn
    ) {
        RepairCase {
            Objects.requireNonNull(detectedOn);
            if (deployedOn!=null
                && deployedOn.isBefore(detectedOn)) {
                throw new IllegalArgumentException(
                    "DEPLOYMENT_BEFORE_DETECTION"
                );
            }
            if (sourceVerifiedOn!=null
                && (deployedOn==null
                    || sourceVerifiedOn.isBefore(
                        deployedOn))) {
                throw new IllegalArgumentException(
                    "INVALID_SOURCE_VERIFICATION"
                );
            }
            if (consumerAppliedOn!=null
                && (sourceVerifiedOn==null
                    || consumerAppliedOn.isBefore(
                        sourceVerifiedOn))) {
                throw new IllegalArgumentException(
                    "INVALID_CONSUMER_APPLY"
                );
            }
            if (recurredOn!=null
                && (consumerAppliedOn==null
                    || !recurredOn.isAfter(
                        consumerAppliedOn))) {
                throw new IllegalArgumentException(
                    "INVALID_RECURRENCE"
                );
            }
        }

        boolean mature30d(LocalDate observationCutoff) {
            return consumerAppliedOn!=null
                && !consumerAppliedOn.plusDays(30)
                    .isAfter(observationCutoff);
        }
        boolean recurrenceWithin30d() {
            return recurredOn!=null
                && consumerAppliedOn!=null
                && !recurredOn.isAfter(
                    consumerAppliedOn.plusDays(30)
                );
        }
        boolean durablyResolved30d(
            LocalDate observationCutoff
        ) {
            return mature30d(observationCutoff)
                && !recurrenceWithin30d();
        }
    }

    static CostEvent cost(
        String id,String period,
        CostCategory category,String driver,
        long units,long unitPriceVnd
    ) {
        return new CostEvent(
            id,period,category,driver,
            units,unitPriceVnd,"synthetic-"+id
        );
    }

    static List<CostEvent> fixtureCosts() {
        return List.of(
            cost("B-P1","BASE",
                CostCategory.PREVENTION,
                "training_and_source_guides",
                40,100_000),
            cost("B-P2","BASE",
                CostCategory.PREVENTION,
                "producer_guard_maintenance",
                40,100_000),
            cost("B-A1","BASE",
                CostCategory.APPRAISAL,
                "quality_compute_checks",
                200_000,35),
            cost("B-A2","BASE",
                CostCategory.APPRAISAL,
                "manual_independent_audit",
                50,100_000),
            cost("B-I1","BASE",
                CostCategory.INTERNAL_FAILURE,
                "defect_triage",
                120,100_000),
            cost("B-I2","BASE",
                CostCategory.INTERNAL_FAILURE,
                "source_repair_and_replay",
                180,100_000),
            cost("B-E1","BASE",
                CostCategory.EXTERNAL_FAILURE,
                "customer_compensation",
                400,100_000),
            cost("B-E2","BASE",
                CostCategory.EXTERNAL_FAILURE,
                "customer_support_rework",
                250,100_000),

            cost("A-P1","AFTER",
                CostCategory.PREVENTION,
                "producer_guard_maintenance",
                60,100_000),
            cost("A-P2","AFTER",
                CostCategory.PREVENTION,
                "quality_training",
                70,100_000),
            cost("A-A1","AFTER",
                CostCategory.APPRAISAL,
                "quality_compute_checks",
                250_000,40),
            cost("A-A2","AFTER",
                CostCategory.APPRAISAL,
                "manual_independent_audit",
                80,100_000),
            cost("A-I1","AFTER",
                CostCategory.INTERNAL_FAILURE,
                "defect_triage",
                80,100_000),
            cost("A-I2","AFTER",
                CostCategory.INTERNAL_FAILURE,
                "source_repair_and_replay",
                120,100_000),
            cost("A-E1","AFTER",
                CostCategory.EXTERNAL_FAILURE,
                "customer_compensation",
                150,100_000),
            cost("A-E2","AFTER",
                CostCategory.EXTERNAL_FAILURE,
                "customer_support_rework",
                100,100_000)
        );
    }

    static void require(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static void verifyUniqueCostEvidence(
        List<CostEvent> costs
    ) {
        Set<String> costIds=new HashSet<>();
        Set<String> evidenceKeys=new HashSet<>();
        for (CostEvent e : costs) {
            require(costIds.add(e.id()),
                "Duplicate cost event ID");
            String evidenceKey=e.period()+"|"
                +e.evidenceRef();
            require(evidenceKeys.add(evidenceKey),
                "Duplicate cost evidence reference");
            require(e.amountVnd().signum()>=0,
                "Unexpected negative gross cost");
            require(
                "BASE".equals(e.period())
                  || "AFTER".equals(e.period()),
                "Unexpected accounting period"
            );
        }
    }

    static CostTotals totalFor(
        List<CostEvent> all,String period
    ) {
        Map<CostCategory,BigDecimal> sums=
            new EnumMap<>(CostCategory.class);
        for (CostCategory category :
                CostCategory.values()) {
            sums.put(category,BigDecimal.ZERO);
        }
        for (CostEvent event : all) {
            if (period.equals(event.period())) {
                sums.merge(
                    event.category(),
                    event.amountVnd(),
                    BigDecimal::add
                );
            }
        }
        return new CostTotals(
            sums.get(CostCategory.PREVENTION),
            sums.get(CostCategory.APPRAISAL),
            sums.get(CostCategory.INTERNAL_FAILURE),
            sums.get(CostCategory.EXTERNAL_FAILURE)
        );
    }

    static BigDecimal pct(
        long numerator,long denominator
    ) {
        if (denominator==0) {
            throw new IllegalArgumentException(
                "PERCENTAGE_NOT_ESTIMABLE"
            );
        }
        return BigDecimal.valueOf(numerator)
            .multiply(BigDecimal.valueOf(100))
            .divide(
                BigDecimal.valueOf(denominator),
                2,RoundingMode.HALF_UP
            );
    }

    static List<RepairCase> repairCohort() {
        LocalDate detected=LocalDate.of(2026,9,2);
        LocalDate deployed=LocalDate.of(2026,9,5);
        LocalDate verified=LocalDate.of(2026,9,8);
        LocalDate applied=LocalDate.of(2026,9,12);
        LocalDate recurrence=LocalDate.of(2026,9,25);

        List<RepairCase> cases=new ArrayList<>();
        for (int n=1; n<=40; n++) {
            cases.add(new RepairCase(
                n,detected,
                n<=32 ? deployed : null,
                n<=28 ? verified : null,
                n<=26 ? applied : null,
                n<=3 ? recurrence : null
            ));
        }
        return List.copyOf(cases);
    }

    record Funnel(
        int intake,
        int deployed,
        int sourceVerified,
        int consumerApplied,
        int matured30d,
        int recurred30d,
        int durable30d
    ) {}

    static Funnel summarizeRepairCases(
        List<RepairCase> cases,
        LocalDate observationCutoff
    ) {
        int deployed=0;
        int verified=0;
        int applied=0;
        int matured=0;
        int recurrence=0;
        int durable=0;
        for (RepairCase c : cases) {
            if (c.deployedOn()!=null) deployed++;
            if (c.sourceVerifiedOn()!=null) verified++;
            if (c.consumerAppliedOn()!=null) applied++;
            if (c.mature30d(observationCutoff)) {
                matured++;
                if (c.recurrenceWithin30d()) {
                    recurrence++;
                } else {
                    durable++;
                }
            }
        }
        return new Funnel(
            cases.size(),deployed,verified,applied,
            matured,recurrence,durable
        );
    }

    static void requireMoney(
        BigDecimal actual,long expected,
        String metric
    ) {
        require(
            actual.compareTo(
                BigDecimal.valueOf(expected)
            )==0,
            "Amount mismatch: "+metric
        );
    }

    public static void main(String[] args) {
        Period base=new Period(
            "BASE",
            100_000,98_000,
            392_000,388_080,
            10_000,120
        );
        Period after=new Period(
            "AFTER",
            100_000,99_500,
            398_000,397_204,
            10_000,55
        );

        List<CostEvent> costs=fixtureCosts();
        require(costs.size()==16,
            "Expected 16 synthetic cost events");
        verifyUniqueCostEvidence(costs);

        CostTotals baseCost=totalFor(costs,"BASE");
        CostTotals afterCost=totalFor(costs,"AFTER");

        requireMoney(
            baseCost.prevention(),8_000_000,
            "BASE prevention"
        );
        requireMoney(
            baseCost.appraisal(),12_000_000,
            "BASE appraisal"
        );
        requireMoney(
            baseCost.internalFailure(),30_000_000,
            "BASE internal failure"
        );
        requireMoney(
            baseCost.externalFailure(),65_000_000,
            "BASE external failure"
        );
        requireMoney(
            baseCost.recurring(),115_000_000,
            "BASE COQ"
        );
        requireMoney(
            baseCost.failure(),95_000_000,
            "BASE COPQ"
        );

        requireMoney(
            afterCost.prevention(),13_000_000,
            "AFTER prevention"
        );
        requireMoney(
            afterCost.appraisal(),18_000_000,
            "AFTER appraisal"
        );
        requireMoney(
            afterCost.internalFailure(),20_000_000,
            "AFTER internal failure"
        );
        requireMoney(
            afterCost.externalFailure(),25_000_000,
            "AFTER external failure"
        );
        requireMoney(
            afterCost.recurring(),76_000_000,
            "AFTER COQ"
        );
        requireMoney(
            afterCost.failure(),45_000_000,
            "AFTER COPQ"
        );

        BigDecimal observedDifference=
            baseCost.recurring().subtract(
                afterCost.recurring()
            );
        BigDecimal increasePreventionAppraisal=
            afterCost.preventionAndAppraisal()
                .subtract(
                    baseCost.preventionAndAppraisal()
                );
        BigDecimal reductionFailure=
            baseCost.failure().subtract(
                afterCost.failure()
            );
        BigDecimal oneTimeOutlay=
            BigDecimal.valueOf(30_000_000);
        BigDecimal simpleOnePeriodNet=
            observedDifference.subtract(oneTimeOutlay);

        requireMoney(
            observedDifference,39_000_000,
            "Observed recurring cost decrease"
        );
        requireMoney(
            increasePreventionAppraisal,11_000_000,
            "Increase in prevention and appraisal"
        );
        requireMoney(
            reductionFailure,50_000_000,
            "Decrease in failure costs"
        );
        requireMoney(
            simpleOnePeriodNet,9_000_000,
            "Arithmetic net, NOT causal savings"
        );

        require(
            base.expectedChecks()
              ==base.canonicalArrived()*4,
            "BASE expected check contract"
        );
        require(
            after.expectedChecks()
              ==after.canonicalArrived()*4,
            "AFTER expected check contract"
        );
        require(
            base.expectedSource()
              -base.canonicalArrived()==2_000,
            "BASE missing source"
        );
        require(
            after.expectedSource()
              -after.canonicalArrived()==500,
            "AFTER missing source"
        );
        require(
            base.expectedChecks()
              -base.trustedChecks()==3_920,
            "BASE missing rule results"
        );
        require(
            after.expectedChecks()
              -after.trustedChecks()==796,
            "AFTER missing rule results"
        );

        require(
            pct(
                base.canonicalArrived(),
                base.expectedSource()
            ).compareTo(
                new BigDecimal("98.00")
            )==0,
            "BASE source coverage"
        );
        require(
            pct(
                after.canonicalArrived(),
                after.expectedSource()
            ).compareTo(
                new BigDecimal("99.50")
            )==0,
            "AFTER source coverage"
        );
        require(
            pct(
                base.trustedChecks(),
                base.expectedChecks()
            ).compareTo(
                new BigDecimal("99.00")
            )==0,
            "BASE evaluator coverage"
        );
        require(
            pct(
                after.trustedChecks(),
                after.expectedChecks()
            ).compareTo(
                new BigDecimal("99.80")
            )==0,
            "AFTER evaluator coverage"
        );
        require(
            pct(
                base.confirmedAuditedDefects(),
                base.auditedCount()
            ).compareTo(
                new BigDecimal("1.20")
            )==0,
            "BASE audited sample rate"
        );
        require(
            pct(
                after.confirmedAuditedDefects(),
                after.auditedCount()
            ).compareTo(
                new BigDecimal("0.55")
            )==0,
            "AFTER audited sample rate"
        );

        BigDecimal basePerExpected=
            baseCost.recurring().divide(
                BigDecimal.valueOf(
                    base.expectedSource()
                ),
                0,RoundingMode.UNNECESSARY
            );
        BigDecimal afterPerExpected=
            afterCost.recurring().divide(
                BigDecimal.valueOf(
                    after.expectedSource()
                ),
                0,RoundingMode.UNNECESSARY
            );
        requireMoney(
            basePerExpected,1150,
            "BASE cost per expected event"
        );
        requireMoney(
            afterPerExpected,760,
            "AFTER cost per expected event"
        );

        List<RepairCase> cases=repairCohort();
        Funnel repairs=summarizeRepairCases(
            cases,LocalDate.of(2026,10,31)
        );
        require(repairs.intake()==40,"cohort intake");
        require(repairs.deployed()==32,"deployed");
        require(repairs.sourceVerified()==28,
            "source verified");
        require(repairs.consumerApplied()==26,
            "consumer applied");
        require(repairs.matured30d()==26,
            "all 26 applied have full observation");
        require(repairs.recurred30d()==3,
            "three recurrences");
        require(repairs.durable30d()==23,
            "twenty-three durable fixes");

        // Fixture assumption: all 12m A-I2 repair/replay
        // cost is already inside AFTER internal failure,
        // and attributable to this 40-case cohort.
        BigDecimal attributedRepairVnd=
            BigDecimal.ZERO;
        for (CostEvent event : costs) {
            if ("A-I2".equals(event.id())) {
                attributedRepairVnd=event.amountVnd();
            }
        }
        requireMoney(
            attributedRepairVnd,12_000_000,
            "repair pool is not an extra COQ charge"
        );
        BigDecimal perDurable=
            attributedRepairVnd.divide(
                BigDecimal.valueOf(
                    repairs.durable30d()
                ),
                0,RoundingMode.HALF_UP
            );
        requireMoney(
            perDurable,521_739,
            "repair cost per durable case"
        );

        System.out.println(
            "BASE COQ=115m COPQ=95m P+A=20m VND"
        );
        System.out.println(
            "AFTER COQ=76m COPQ=45m P+A=31m VND"
        );
        System.out.println(
            "observed recurring difference=39m VND; "
            +"one-period arithmetic net=9m VND"
        );
        System.out.println(
            "source coverage 98.00% -> 99.50%; "
            +"evaluator coverage 99.00% -> 99.80%"
        );
        System.out.println(
            "audited sample defects 1.20% -> 0.55%"
        );
        System.out.println(
            "repair: 40 intake / 32 deployed / "
            +"28 verified / 26 applied / "
            +"3 recurred / 23 durable"
        );
        System.out.println(
            "repair/replay per durable=521739 VND"
        );
        System.out.println(
            "causal benefit=NOT_ESTABLISHED"
        );
    }
}
```

### 13.3. Expected Output When Run in Lab

```text
BASE COQ=115m COPQ=95m P+A=20m VND
AFTER COQ=76m COPQ=45m P+A=31m VND
observed recurring difference=39m VND; one-period arithmetic net=9m VND
source coverage 98.00% -> 99.50%; evaluator coverage 99.00% -> 99.80%
audited sample defects 1.20% -> 0.55%
repair: 40 intake / 32 deployed / 28 verified / 26 applied / 3 recurred / 23 durable
repair/replay per durable=521739 VND
causal benefit=NOT_ESTABLISHED
```

This is the **expected output from assertions**, not an execution log from authoring this lesson. In a JDK 17 lab, save Section `13.2` into `QualityCostEffectivenessDemo.java` and run:

```text
javac QualityCostEffectivenessDemo.java
java QualityCostEffectivenessDemo
```

Never treat fixture output as real accounting data. The program contains no JDBC, external references, Finance approvals, or signed source/cost manifests; it demonstrates only **deterministic calculations** and validation guards.

### 13.4. Controls Present vs. Missing in the Java Demo

| Modeled here | Still required in production |
| --- | --- |
| `BigDecimal` and single VND currency. | Price book / FX / rounding / accounting policy versioning across currencies. |
| In-memory unique cost IDs / evidence refs. | SQL unique constraints, invoice reconciliation, approved provenance. |
| Complete P/A/IF/EF across 16 cost events. | Expected Finance exports and late invoice restatements. |
| Source/evaluator coverage from aggregate inputs. | Per-event manifests, expected check receipts, typed P/F/U/N/A/M/STALE. |
| 10k audit sample and observed rates. | Stratified weights, confidence intervals, truth-label / FP / FN review. |
| Repair funnel with 30-day maturity. | Required-consumer applied checks, independent recurrence observation coverage. |
| One-time outlay outside recurring COQ. | Finance CAPEX/OPEX/allocation sign-off and tax/cash basis. |
| Arithmetic cost difference. | Counterfactual experiments/DiD, confounders, uncertainty, business impact. |
| Assertions catching math bugs on fixtures. | Durable monitoring, idempotency/CDC corrections, privacy, SLAs, audit trails. |

### 13.5. Why Not Use Java Parallel Streams Directly for Cost Sums

`parallelStream().mapToDouble(...)` over cost events risks two bugs: floating-point inaccuracy and **duplicate invoice counting** when joined across multiple incidents. Get correctness first:

1. Normalize unique cost-event IDs and approved attributions.
2. Keep currency/unit/rate and snapshot/period consistent.
3. Sum with `BigDecimal` or numeric decimal.
4. Reconcile expected Finance exports and DQ sources.
5. Only then parallelize across partitions whose reducers preserve business totals.

Counts like durable cases also require **cohort maturity proof** prior to split/merge; faster workers do not manufacture 30 days of observation evidence.

## 14. Designing Dashboards and Alerts: Cost, Quality, and Measurement Health

### 14.1. Three Views for Three Audiences

| Audience | What they inspect first | Required drill-down |
| --- | --- | --- |
| **Data owner / steward** | Defect breakdown by dimension/source/severity, bad logical records, root causes, source/consumer closure. | Rule/evidence/source revisions, owners, recurrence, impact scope. |
| **DQ platform / SRE** | Expected vs. trusted checks, stale/missing, run freshness, retry queues, worker/broker/source lag. | Run IDs, attempts, error codes, source/partitions, reference readiness. |
| **Finance / business owner** | COQ P/A/IF/EF, cost per expected event, realized/allocated/estimated, one-time outlays, durable repair efficiency. | Cost events, accounting basis, approvals, attributions, counterfactual caveats. |

Finance views need authorized drill-down to **cost evidence** without dumping raw invoices or customer PII onto public dashboards. Operations views can show FAIL counts yet must still display "measurement completeness" to stop false greens when workers drop results.

### 14.2. Recommended Period Scorecard

| Group | Metric | BASE | AFTER | Interpretation |
| --- | --- | ---: | ---: | --- |
| Source health | Expected logical records | 100,000 | 100,000 | Source from manifest. |
| Source health | Arrival coverage | 98.0% | 99.5% | Still missing 2,000 / 500. |
| Measurement health | Trusted check coverage | 99.0% | 99.8% | Neither period hit 100%. |
| Audited quality | Unweighted audited defects | 1.20% | 0.55% | Do not extrapolate directly to population causal rate. |
| Cost | P+A (million VND) | 20 | 31 | Control spend up 11. |
| Cost | IF+EF (million VND) | 95 | 45 | Failure spend down 50. |
| Cost | Recurring COQ (million VND) | 115 | 76 | Observed difference 39. |
| Cost | VND / expected event | 1,150 | 760 | Stable denominator definition. |
| Repair | Durable 30d issues | — | 23/40 | Independent cohort; do not mix with audited orders. |
| Causality | Attributable savings | Unverified | Unverified | Needs credible evaluation design. |

This table is a **fixture**. Production versions need metadata: report as-of, currency, cost policy, sample design, expense feed completeness, rule/source versions, and approvers. Never emit a standalone net-benefit figure that hides risks, evidence gaps, or denominators.

### 14.3. Alert at Source-Expectation Level, Not Just Cost Thresholds

A solid observability design declares **independent expectations**:

```yaml
monitoring_contract:
  source:
    check: "expected partition/key manifest versus arrivals"
    alert_when: "missing expected keys past authoritative cutoff"
  dqevaluator:
    check: "expected rule instances versus trusted matching receipts"
    alert_when: "missing/stale/failed mandatory checks past SLA"
  cost_ingestion:
    check: "expected finance export batches versus imported evidence"
    alert_when: "billing/timesheet/customer-support feeds missing"
  repair:
    check: "source verification and required consumer apply generation"
    alert_when: "repair stage age > approved SLA"
  recurrence:
    check: "confirmed root-cause cohort, 30d maturity, observation coverage"
    alert_when: "reopen rate above approved severity-adjusted limit"
  cost:
    check: "verified P/A/IF/EF by normalized source exposure"
    alert_when: "severity-sensitive unexpected spike or budget breach"
```

Never treat `count(FAIL) = 0` as "healthy" when the expected run never showed up. Similarly, `count(compensation) = 0` may simply mean the billing feed stalled. Monitor *measurement systems* and *cost systems* before drawing conclusions about *data*.

### 14.4. Thresholds and Risk Budgets Need Explicit Owners

Illustrative control logic:

```text
if mandatory rule coverage below approved SLA:
    mark metric snapshot INCOMPLETE
    HOLD protected publication if required
    notify DQ platform owner

if verified source missing keys:
    open source owner investigation
    hold/release only per approved product policy

if confirmed high-severity external impact:
    notify incident commander and business owner
    contain impacts; cost tracking is secondary to safety

if cost variance exceeds threshold:
    reconcile finance and source evidence
    stratify by severity/volume/price/mix
    do NOT infer causal deterioration solely from variance
```

Targets like 99.9% arrival or 100% mandatory rule coverage must come from data-product risk contracts — **never** picked arbitrarily just to paint dashboards green or red.

### 14.5. Monitoring the Remediation Pipeline

Track current issue counts per stage and age:

```text
DETECTED / TRIAGED
SOURCE_FIX_PENDING
DEPLOYED_NOT_VERIFIED
SOURCE_VERIFIED_CONSUMER_PENDING
CONSUMER_APPLIED_OBSERVING_30D
DURABLE_CLOSED
REOPENED / RECURRENCE
WAIVED_WITH_SCOPE_AND_EXPIRY
```

In the 40-case cohort: 8 cases not yet deployed, 4 deployed yet unverified at source, 2 source-verified yet missing all-consumer apply, 26 applied (3 recurrences, 23 durable). **Never sum cumulative funnel stage counts**; define mutually exclusive current-stage queues separately if needed.

### 14.6. "Waiting Age" Matters More Than Open Backlog Count

A 2-day case and a 120-day case carry vastly different risks. Track:

- Age since detection / ACK / source verification.
- Due dates / consumer apply lag, p50/p95, and SLA breaches.
- Blocking reason: waiting reference, producer fix, policy approval, billing adjustment, downstream deploy.
- Censoring: open cases must stay in latency samples.
- Recurrence rate per root cause: root-cause events per expected source unit post-fix.

Standardize timestamps/timezones; never substitute `DONE` status in a ticketing tool for consumer receipts.

### 14.7. Block Changes That Cut Cost While Raising Unpriced Risk

Dropping independent accuracy audits to save 5M VND/month blinds the system to financial misstatement. `APPRAISAL` drops by 5M while "unpriced financial risk" climbs and measurement coverage falls. Any such cut requires risk-owner and compliance sign-off, never unilateral acceptance just because COQ looks lower.

## 15. Select Improvements Using Marginal Cost and Risk, Not Average Cost

### 15.1. Three Distinct Levers

1. **Prevention:** fix producer/root causes so defects never arise; strengthen CI/data contracts and source checks.
2. **Inspection (Appraisal):** expand profiling, rule coverage, reference reconciliation, and audits to catch errors early and curb FNs.
3. **Remediation:** shorten confirmation-to-source/consumer-apply lag, eliminating rework loops and recurrence.

A single cost-per-defect or ROI number cannot rank all three because their mechanisms differ. A sharp new rule can temporarily increase IF by catching previously missed bugs while cutting long-term EF — that is not a failure.

### 15.2. Conditional Marginal Cost / Avoided Loss

Suppose adding a reference check raises **A by 2 million VND/period**. From an independent labeled test:

```text
expected avoided internal/external loss: 4.0m VND
incremental appraisal cost:             2.0m VND
extra false-positive rework:            0.6m VND
other implementation overhead:          0.3m VND
illustrative expected net:              1.1m VND
```

Conclude "expected net +1.1m" **only under those assumptions** and after satisfying risk/coverage guardrails. Never call 4m "realized avoided cost" merely because a rule passed tests — verify detection → containment → zero downstream fallout. Where severe risk mandates inspection, decisions may still proceed even if expected monetary net looks negative.

### 15.3. Appraisal Share of COQ Is an Indicator, Not a Fixed Target

In the fixture:

```text
BASE P+A / COQ = 20 / 115 ≈ 17.39%
AFTER P+A / COQ = 31 / 76 ≈ 40.79%
```

A rising P+A share is **not automatically bad**: it can rise simply because IF/EF failures plummeted faster. Conversely, it does not prove every P+A dollar was well spent. Inspect expected vs. realized losses, independent quality trends, marginal coverage, FP/FN rates, severity, and repair durability.

### 15.4. Prioritize Root Causes by Expected Exposure and Durable Fixability

Example backlog:

| Root cause | Incidents / month | Severity | Observed cost | Durable repair feasibility |
| --- | ---: | --- | --- | --- |
| A: wrong currency mapping | Few | Critical | High / uncertain | High via source contract fix. |
| B: optional field formatting | Very many | Low | Low | Medium, batch-fixable. |
| C: late reference CDC | Medium | High | High due to consumer HOLDs | High via version/readiness gates. |

Never prioritize solely by incident count: A carries severe tail risk despite low frequency, C stalls downstream via HOLDs and SLA penalties, while B is noisy with minimal impact. Weighted scoring models require approved weights, owners, and hard constraints — never `cost = 0` for unpriced critical harm.

### 15.5. Fix at Source or Patch Record by Record?

When 1,000 records fail due to one producer bug:

- Patching records lowers today's FAIL count fast, yet tomorrow's bug emits more bad records.
- Fixing the producer root cause costs more during rollout month yet cuts recurrence and downstream rework.
- Previously affected rows still need backfills/replays even after producer code ships.
- Measure durable resolution, expected source coverage, source/reference rules, and consumer adoption.
- Never measure "effectiveness" by counting manual edits performed.

### 15.6. Cost per Durable Fix Depends on Severity Mix

`12m / 23 ≈ 521,739 VND` in the cohort averages over a **synthetic single-scope pool**, not a universal defect price. One S1 critical case can consume ten times the forensic and compensation spend of an S4 formatting issue. Slice cost per durable fix by severity, root cause, consumer blast radius, and confidence; small samples swing widely.

### 15.7. Do Not "Optimize" by Shifting the Denominator

A team can artificially improve cost per confirmed defect by:

- Skipping audits on noisy sources;
- Turning FAIL into N/A;
- Marking expected checks optional;
- Dropping failed worker receipts;
- Counting only successfully patched records.

All of these **destroy evidence** without improving quality. Before comparing economics, freeze expected source population, rule set, sampling/attribution design, and minimum trusted coverage.

### 15.8. Operational Decisions Must Record Why They Are Allowed

```yaml
decision:
  candidate: "producer_currency_validation_v2"
  source_scope: "T1/ORDERS_A"
  expected_cost_change:
    prevention_increment_vnd: 2000000
    avoided_loss_estimate_vnd: 4000000
    false_positive_rework_estimate_vnd: 600000
    other_overhead_vnd: 300000
    expected_net_vnd: 1100000
  evidence:
    source_manifest: "approved-required"
    labeled_audit: "approved-required"
    rule_version: "versioned"
    accounting_policy: "versioned"
  guardrails:
    mandatory_rule_coverage: "must meet product SLA"
    consumer_applied_proof: "required"
    high_severity_risk: "must not exceed approved budget"
  approval: "PENDING"
  causal_attribution_status: "NOT_ESTABLISHED"
```

Never treat `approval: "PENDING"` as permission to ship to production. Here it illustrates decision structure; production still requires owner reviews, change windows, rollback plans, privacy/compliance checks, and incident escalation paths.

### 15.9. Prioritize Pilots by What They Teach

A strong pilot measures both upside and downside:

- Sample PASS cases too to uncover false negatives, not only FAILs.
- Cover diverse sources, periods, severities, amounts/currencies, and customer tiers.
- Keep shadow mode free of duplicate business effects while escalating real high-severity discoveries safely.
- Include control/counterfactual cohorts or pre-period baselines/segmentation.
- Set stop/rollback triggers when latency, coverage, FPs, or incident spend cross limits.

A pilot's value lies in **reducing decision uncertainty and operational risk**, not merely finding one downward-sloping COQ chart.

## 16. Governance: Who Owns Amounts, Defect Counts, and "Fixed" Evidence?

### 16.1. No Single Owner Holds Every Kind of Truth

| Role | Verification responsibility | Must NOT claim unilaterally |
| --- | --- | --- |
| Producer / source owner | Authoritative business keys, payload versions, missing source windows, defect root cause, source fix. | That refunds were paid or consumers updated without proof. |
| DQ rule owner | Rule ID/version, applicability, P/F/U/N/A, source/reference truth, FP/FN reviews. | Silently swapping rule versions to flatter FAIL rates. |
| DQ platform / SRE | Expected check inventory, runtime receipts, retry/STALE/MISSING, monitoring, evidence lineage. | That worker `SUCCEEDED` means data `PASS`ed. |
| Incident / repair owner | Root cause, impact, repair plan, source revalidation, closure proposals. | That ticket `DONE` means durable resolution before consumer apply. |
| Consumer / data product owner | Required output generations, reconciliation, compensating records, effect idempotency. | That source fixes propagated automatically. |
| Finance / cost controller | Invoices, labor/cloud rates, cost categories, accounting periods, allocations, anti-double-count guards. | That a DQ defect automatically creates unvouchered EF spend. |
| Business / risk owner | Severity, thresholds, materiality, waivers/approvals, action priorities, residual risks. | Skipping mandatory checks solely to optimize cost without risk review. |
| Auditor / independent verifier | Sample protocols, evidence lineage, source/consumer sign-offs, control deviations. | Proven causal savings without counterfactual design. |

A report tagged `approved=true` must specify **who approved what**: Finance approves money, DQ owners approve rule semantics, business owners approve risk thresholds — none substitutes for another's sign-off.

### 16.2. Minimum Evidence for a COQ Entry

```text
cost_event_id
source_system / cost_center / period
cost_category + definition_version
unique invoice/job/time-sheet line locator
units / unit_price / currency / FX version
recognition_basis (incurred / booked / paid)
amount and credit/reversal links
owner / approval / data freshness
optional incident allocation with sum shares 1
quality_status and provenance timestamp
```

Any savings report must reference a **closed cost ledger or clearly flagged provisional state**. Where invoices arrive late, establish reconciliation SLAs and versioned restatements — never ignore late entries just because last quarter's deck already shipped.

### 16.3. Minimum Evidence for a Durable Repair

```text
issue_id + confirmed root cause
affected logical keys and expected source scope
source version before/after and approver
rule catalog and reference snapshots used for validation
trusted re-evaluation receipts and coverage
consumer expected list and applied generations
initial defect/impact cost evidence
recheck horizon, observation completeness, recurrence status
source + consumer + business owner signoff
final closure timestamp and metric generation
```

If source is fixed while consumer B lags on an older generation, the issue remains `CONSUMER_PENDING`; if recurrence monitoring is incomplete, it stays `OBSERVING_30D` rather than closing durably.

### 16.4. Version the Definition of "Failure Cost" Too

Halfway through a year, an organization may widen EF to include internal consumers acting on bad data products. Total EF rises even though operations did not worsen. Track `cost_policy_version` and present **restated comparable series** for trend analysis. Apply the same discipline to:

- Customer refund vs. support classification;
- IF / EF boundary;
- Fully loaded vs. marginal labor rates;
- Amortization/capitalization of one-time investments;
- Currency/FX/booking basis;
- Severity tiers and incident/root-cause grouping.

A category-definition changelog matters just as much as a DQ rule changelog.

### 16.5. Decouple Execution Engines From Metric Definitions

SQL/Java evaluators can run distributed workloads, while metric formulas belong in a **versioned catalog**. If every team writes custom `SUM(cost)` joins or invents its own "closed case" rule, dashboards diverge over the same tables. Use data contracts, metric registries, and golden test fixtures, while letting Finance verify accounting rules.

### 16.6. Privacy, Retention, and Right to Explanation

Cost/incident logs link to customer IDs, refunds, employee timesheets, and sensitive financial/medical fields. Enforce:

- Low-cardinality metric labels without customer or invoice IDs.
- Per-event drill-down stored in ACL-protected stores with access audits.
- Retention/erasure compliant with policy and legal holds.
- Cryptographic hashes/signatures never serving as excuses to leak raw personal data onto public dashboards.
- Data minimization: retain only fields needed for cost attribution, closure proof, and investigation.

### 16.7. Multi-Source Reconciliation Needs One System of Record per Entity

Producers hold business-record authority; Finance holds invoice authority; consumers hold apply authority. Never merge everything into a manually edited "master CSV" that strips versions and timestamps. Maintain separate authoritative stores joined via **provenance keys** with cardinality checks. When missing feeds cause cost gaps, flag the gap and owner instead of plugging totals from another table.

### 16.8. Change Governance and Rollback

When rolling out improvements:

1. Lock the pre-period baseline, source/rule/cost definitions, and known caveats.
2. Approve scope, minimum coverage, high-severity guardrails, and rollout plan.
3. Run shadow/canary without duplicating business side effects, keeping comparison cohorts where appropriate.
4. Version every changed source/rule/price definition with effective dates.
5. Post-rollout, verify cost ingestion, expected DQ receipts, FP/FN, consumer adoption, and incident impact.
6. Roll back immediately on correctness/coverage/risk-gate breaches — never wait for month-end COQ tables.
7. Restate metrics on verified corrections while keeping old snapshots for audit.

## 17. Operational Runbook: From Detection to Proven Improvement

### 17.1. Phase A — Establish a Comparable Baseline

1. Choose data product/source/tenant, accounting boundary, window, and expected business events.
2. Verify producer manifest completeness; flag missing partitions/channels.
3. Pin rule catalog/reference snapshots, sample-truth protocol, and source/consumer specs.
4. Lock P/A/IF/EF rules, unit rates, currency, accounting period, and Finance feed sources.
5. Export the cost-event ledger with IDs/approvals, blocking duplicate invoices/timesheets.
6. Record coverage of both **cost collection** and **DQ check execution**.
7. Save baseline versions, SLOs, severity/risk budgets, sample strata/weights, and uncertainty.

**Deliverable:** provenance-linked BASE table plus explicit unmeasured gaps. Never report baseline quality = 100% from arrived-only scans.

### 17.2. Phase B — Detect and Classify an Incident

1. Separate confirmed rule FAILs, U, N/A, and missing executions — never blur them.
2. Identify distinct affected logical records and expected source keys.
3. Determine root cause, impacted consumers, accuracy/reference truth, and timeline.
4. Score severity by business impact, not merely FAIL counts.
5. Open `incident/case_id` with owner, SLA, containment action, and audit refs.
6. Book cost events only as incurred — never multiply by affected row counts.
7. Where source/reference/measurement proof is incomplete, hold `INSUFFICIENT_DATA` or `MISSING_RESULT` with recheck triggers.

**Deliverable:** owned, severity-classified incident backed by source evidence — not a dashboard dumping 300 FAIL rows with zero accountability.

### 17.3. Phase C — Contain, Remediate, and Post-Check

1. Quarantine/block strictly within affected scope per hard gates, avoiding needless whole-batch halts.
2. Source owner approves authoritative corrections or versioned rule exceptions.
3. Fix the source rather than patching consumer views while upstream still emits defects.
4. Replay/backfill affected partitions with idempotent business keys and source revisions.
5. Re-run mandatory DQ checks across the exact same business scope, verifying expected-vs.-trusted receipts.
6. Reconcile all required consumers on applied generations, emitting refunds/compensations as needed.
7. Start the recurrence observation clock; hold `OBSERVING` until the horizon closes.
8. Mark durable only when zero recurrence **and** full observation coverage hold.

**Deliverable:** repair case holding source/measurement/consumer proof without premature closure.

### 17.4. Phase D — Account Accurately for Incurred Costs

1. Classify P/A/IF/EF under the versioned cost policy and incurred/booked/cash basis.
2. Collect source invoices, timesheets, compute bills, and refund/credit vouchers.
3. Validate unit quantities, approved rates, currency/FX, and deduplication.
4. For shared expenses spanning multiple incidents, allocate shares summing to 1 or flag `UNALLOCATED`.
5. Keep one-time project outlays isolated if excluded from recurring spend; prevent double-counting.
6. Separate realized, allocated, expected-scenario, and unpriced-risk figures.
7. Reconcile totals to Finance GL/export manifests; mark `PROVISIONAL` when incomplete.

**Deliverable:** auditable cost ledger and cost per expected event alongside source and cost-feed coverage.

### 17.5. Phase E — Pre/Post Analysis and Attribution

1. Normalize exposure (expected records, product scope, severity/source mix).
2. Confirm compatibility of rule versions, sampling methods, prices, and period cutoffs.
3. Compare P/A/IF/EF, IF+EF, P+A, cost per expected event, and audited sample defect rates.
4. Report evaluator/source coverage to rule out "fewer errors seen because less was checked".
5. Stratify by severity, source, root cause, and customer/consumer tier.
6. Where valid, apply control cohorts / DiD with pre-trend and spillover checks.
7. Disclose realized vs. estimated portions, confidence/assumptions, and unpriced risks.
8. Never call observed cost deltas causal savings without evidence.

**Deliverable:** effectiveness report with qualified conclusions and explicit limitations.

### 17.6. Phase F — Prioritize Next Improvements

1. Identify unresolved recurring root causes and high-severity incidents.
2. Estimate marginal costs/risks across prevention, appraisal, and remediation.
3. Review repair durability, consumer lag, and FP/FN costs.
4. Lock minimum coverage and risk guardrails before cost cutting.
5. Execute shadow/canary per policy without duplicating business effects.
6. Record decision ID, sponsor, version, benefit uncertainty, and rollback criteria.
7. Track post-rollout expected manifests, DQ measurement health, and costs.

**Deliverable:** closed-loop continuous improvement instead of "fix ticket and forget".

### 17.7. Phase G — When the Cost Pipeline Drops Feeds

Suppose AFTER's billing export did not arrive:

1. Independent expected export manifest flags `FINANCE_EXPORT_MISSING`.
2. Cost report flips to `INCOMPLETE / PROVISIONAL`; never default A/EF to 0.
3. Scope missing expense feeds and escalate to Finance ingestion owner.
4. Replay ingestion idempotently keyed on invoice line ID and recognition period.
5. Recompute cost generation and reconcile to Finance signed totals.
6. If reports already shipped, publish a restatement and notify report consumers.
7. Keep the old metric generation intact; log reason, timestamp, and approval.

**Deliverable:** audited recovery of missing cost evidence without inventing phantom savings.

### 17.8. Phase H — When Rule Platform Outages Drop FAILs to Zero

1. Scheduler detects expected DQ runs/windows lacking matching trusted decisions.
2. Raise `MISSING_RESULT` / health incident; never treat data as PASS.
3. Inspect source readiness, executor attempts, timeouts, and invalid rule versions.
4. Retry/fence tasks and reconcile the expected-check set without duplicating business side effects.
5. Hold data-product publication gates per business risk.
6. Post-recovery, recompute metrics and capture incident-response spend if incurred.
7. Assess FPs/FNs and missed external impact across the unmeasured window.

**Deliverable:** restored DQ measurement trust rather than flattering FAIL counts.

### 17.9. Phase I — When a Deployed Fix Recurses

1. Reopen the case on the exact root-cause lineage, keeping pre/post source revisions.
2. Inspect actual producer guards/contracts, downstream backfills, and consumer states.
3. Record a 30d recurrence if within observation policy.
4. Exclude the case from prior period durable closure totals.
5. Diagnose why it recurred: incomplete source key coverage, rule FNs, or CDC/reference drift.
6. Book additional rework spend under new cost event IDs; never multiply original invoices.
7. Strengthen preventive controls and add source/consumer regression tests.

**Deliverable:** refined root cause or v2 fix with proof — avoiding endless reopen/close cycles.

### 17.10. Sample Post-Incident Economics Record

```yaml
incident_economics:
  issue_id: "SYNTH-INC-042"
  root_cause: "producer-field-contract-drift"
  severity: "major-synthetic"
  business_scope: "T1/ORDERS_A"
  source_revision_before: "S1"
  source_revision_after: "S2"
  rule_set_version: "compatible-rules-v1"
  affected_logical_keys: "verified-set-ref"
  execution_coverage: "expected-vs-trusted-required"
  source_fix_verified: true
  required_consumers_applied: true
  observation_horizon_days: 30
  recurrence_observation_complete: true
  recurrence_within_horizon: false
  durable_closed: true
  cost:
    category_policy: "coq-v1"
    realized_vnd: "value-derived-from-verified-cost-events"
    allocated_vnd: "separate-estimate"
    risk_unpriced: "reported-separately"
    double_count_reconciliation: "approved-required"
  efficiency:
    cost_per_durable_case:
      definition: "attributable_cost_pool / durable_cases"
    causal_savings: "NOT_ESTABLISHED"
  closure_approval: "owner-evidence-required"
```

Booleans like `true` illustrate **record schema fields requiring proof**, not certification that a real incident is closed. Never feed YAML containing placeholder strings like `"approved-required"` into a dashboard and present it as verified evidence.

## 18. Anti-Patterns and Counterexamples: Pretty Dashboards With Broken DQ Economics

### 18.1. Wrong-Grain Counting Distorts Costs

| Mistake | Why it fails | Fix |
| --- | --- | --- |
| Calling `COUNT(rule FAIL)` "affected customers". | One customer/event triggers multiple rules. | Distinct business keys plus severity/impact proof. |
| Using `COUNT(raw delivery)` as expected volume. | Broker replays/corrections inflate arrivals. | Verified expected source manifests and canonical keys. |
| One invoice linked to 3 incidents → summed 3 times. | 1:n JOIN bloats costs. | Unique cost events and allocation shares summing to 1. |
| Two root causes each claiming 100% rework spend. | Allocations sum >100% (double-counting). | Allocation ledger; `UNALLOCATED` when unknown. |
| Counting a reopened & re-closed case as a newly repaired case. | Inflated throughput/success. | Stable issue/root-cause ID plus reopen history. |
| Turning multiple rule FAILs on one event into separate repair costs. | Phantom inflated costs. | Key costs by activity/invoice, never by rule-fail rows. |
| Grouping by customer ID without source/tenant. | Collides records across systems and skews spend. | Composite source/business identity. |
| Treating source correction revision `n+1` as a brand-new record. | Inflates volume, amounts, and defect denominators. | Current authoritative revision plus audit/retractions. |

### 18.2. Ignored Measurement Evidence and Source Gaps

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `COUNT(FAIL)=0` ⇒ clean data. | Workers may have stalled or source dropped feeds. | Expected-vs.-trusted coverage and manifests. |
| Zero cost invoices ⇒ EF cost = 0. | Finance export may simply be late. | Expected cost feeds and close-through reconciliation. |
| Scoring `MISSING_RESULT` as PASS. | Artificially high pass rates during evaluator timeouts. | Separate missing state; hold/retry. |
| Counting U and N/A as PASS. | Missing evidence and exemptions inflate ratios. | `P/(P+F)` on applicable trusted records; report U/N/A separately. |
| Profiling only arrived rows. | Missing partitions vanish invisibly. | Independent expected source keys/windows. |
| Unsealed reference ⇒ customer absent marked FAIL. | False orphans and wasted rework spend. | Reference readiness = U; pinned as-of. |
| Disabling expensive rules and celebrating "fewer errors". | Detection drops while FNs surge. | Stable mandatory rule scope and negative audits. |
| Replacing 10k stratified sample with 10k "easy rows". | Selection bias drags defect rate down. | Consistent sampling protocol/weights and truth labels. |
| Comparing PASS% from 4 rules before vs. 2 rules after. | Denominator and applicability shifted. | Versioned catalog and comparable per-rule metrics. |
| Stale metric never refreshes yet badge stays "Green". | Silent monitoring failure. | Independent expected-run freshness/age checks. |

### 18.3. Inconsistent Accounting and Currency Handling

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Booking 30m one-time project in both P/A and project outlay. | Double-counted cost, distorted ROI. | Clear capital vs. recurring cost boundaries. |
| Booking triage hours in both A and IF. | Double-counted labor. | Activity-level attribution and Finance sign-off. |
| Adding 10m paid refund + 10m expected-loss estimate into 20m realized. | Mixes realized cash with forecasts. | Separate scenarios; guard against overlapping recognition. |
| Summing money with `double`. | Order-dependent rounding drift, no currency semantics. | `numeric`/`BigDecimal` with approved units/rates. |
| Summing USD invoices straight into VND. | Missing FX conversion/valid time. | Currency-aware ledger with FX snapshot/version. |
| Booking expenses into wrong accounting period. | Artificial baseline/after cost shifts. | Consistent incurred/booked/paid basis. |
| `COALESCE(missing period cost, 0)` before feed verification. | Phantom drop in spend. | Hold `UNKNOWN/PROVISIONAL` until feed closes. |
| Attributing wage inflation deltas to defect trends. | Price drift mislabeled as quality degradation. | Price–volume–mix decomposition and price books. |
| Calling allocated internal labor "extra cash paid out". | Confuses opportunity/economic vs. cash accounting. | Explicit cost-basis/recognition tags. |
| Treating cost per observed FAIL as full DQ economics. | Ignores severity, FNs, and missing source feeds. | Expected exposure, independent truth, loss classes. |

### 18.4. Overly Optimistic Case Closure Rates

| Mistake | Problem | Fix |
| --- | --- | --- |
| Calling 32 deployed / 40 "80% durably resolved". | Unverified at source/consumer, ignores recurrences. | Report 32 deployed, 28 verified, 26 applied, 23 durable. |
| Ticket `CLOSED` = consumer updated. | Consumer mart/API may sit on stale generation. | Require consumer applied-generation receipts. |
| Zero errors one day post-deploy ⇒ 30d durable. | Incomplete observation horizon. | Cohort maturity and right-censoring checks. |
| Computing MTTR strictly from the 23 closed cases. | Survivorship bias hides the 17 hard cases. | Censoring-aware MTTR/traces and backlog age distributions. |
| `recurrence=0` when monitoring service is down. | Missing telemetry is not negative proof. | Recurrence observation coverage and heartbeats. |
| Counting one case fixed 3 times as 3 repairs. | Inflated numerator, skewed cost/repair. | Stable case IDs, separate attempt tracking. |
| Patching consumer tables while source still emits bugs. | Root cause stays active; relapses follow. | Producer fix + replay + consumer revalidation. |
| Deleting bad rows to lift PASS rate. | Destroys completeness. | Expected source sets + business-truth recovery. |
| Overwriting historical FAILs after backfilling. | Erases SLA and incident history. | Append-only metric generations and audits. |

### 18.5. Premature Causal Claims

| Mistake | Why it fails | Fix |
| --- | --- | --- |
| BASE 115 / AFTER 76 proves the tool **saved 39m**. | Confounders could drive the drop. | Label "observed difference"; test counterfactual/trends. |
| Sample defects 1.20%→0.55% means project prevented 650 defects / 100k. | 10k sample per period lacks population causal counts. | Weighted prevalence + uncertainty, paired/control designs. |
| Comparing raw monthly totals across 31-day and 30-day months. | Day mix, seasonality, and exposure differ. | Cost per expected key, stratified by day/source/severity. |
| Flat control group proves parallel trends hold. | Parallel trends require pre-period checks. | Multi-period pre-trend checks, spillover guards, matching. |
| Calling a small table DiD difference statistically significant. | Lacks variance/cluster uncertainty. | Proper statistical modeling and robust inference on sufficient data. |
| Pricing unquantified legal exposure at `0 VND`. | Hides critical risks. | Report risk/severity separately. |
| 30m outlay + 39m observed delta ⇒ <1-month payback promise. | Sustainability and causality unverified. | Scenarios/horizons and discounted cash-flow analysis. |
| Saving costs by dropping independent audits. | FNs surge and risk turns opaque. | Enforce risk/coverage guardrails prior to economics. |

### 18.6. Counterexample A — Same Invoice, Multiple Root Causes

A 12m cost event tags two root causes. Joining 12m across 2 rows and summing outputs **24m**, even though the invoice was 12m. The fixture allocates shares `0.75 / 0.25` yielding `9m + 3m = 12m`. Crucially, **never add this allocated 12m onto COQ again**: allocation views slice spend without creating new money.

### 18.7. Counterexample B — Coverage Improves Yet FAILs Climb

Rule version stays fixed; BASE reliably checked only 50% of high-risk records while AFTER checks 99%. Confirmed FAILs can jump because coverage widened, even as independent audits show true defect prevalence fell. Never score remediation effectiveness by raw FAIL counts alone; examine expected coverage, audited truth, FP/FN, and scoped costs.

### 18.8. Counterexample C — Source Fixed, Consumer Still Wrong

Cases fix source revision 2, consumer A applies rev 2, and consumer B lingers on rev 1. Reporting "verified source fixes = 28" is accurate for source, yet "28 durably resolved" is false because consumers lag. The funnel must reflect 26 consumer-applied and 23 recurrence-free after 30 days.

### 18.9. Counterexample D — EF Drops Simply Because Invoices Stopped Arriving

After rollout, dashboard customer refunds drop from 65m to 0m because that month's billing export stalled. Without reconciling expected cost feeds, teams celebrate "saving 65m". Proper reporting sets EF status to `COST_SOURCE_MISSING / PROVISIONAL`, blocking savings/ROI claims until Finance data closes.

### 18.10. Counterexample E — `U` Is Not Missing Execution

Reference CDC is unsealed; the checker runs and emits `INSUFFICIENT_DATA` with a clear reason — a **trusted `U` decision**. When the checker times out before returning, that is `EXECUTION_FAILURE / MISSING_RESULT`. Lumping both into "data FAIL" creates phantom rework costs and wrongful quarantine.

### 18.11. Counterexample F — Rare High-Severity Bug With Huge Impact

A quarter sees 100 S4 defects totaling 1m alongside one S1 defect costing 50m plus unpriced customer harm. Prioritizing strictly by `COUNT(FAIL)` chases 100 trivial formatting bugs while ignoring S1. Rank by risk severity, expected exposure, remediation leverage, business deadlines, and feasibility — never a uniform cost per defect.

### 18.12. Counterexample G — Remediation Cost over Immature Cohorts

Cohort A has 20 issues with 10 durably closed; cohort B has 20 issues with only 2 durably closed because cases are fresh. Comparing `cost / 10` vs. `cost / 2` makes B look wildly expensive simply because **18 cases remain right-censored** without full horizon maturity. Always align cohort age, exposure/maturity, stage counts, and conditional durability before comparing teams.

## 19. Practical Exercises With Solutions

### Exercise 1 — Compute BASE COQ and COPQ

A period has prevention 8m, appraisal 12m, internal failure 30m, and external failure 65m VND.

**Solution:** `COQ = 8 + 12 + 30 + 65 = 115 million VND`; `COPQ = 30 + 65 = 95 million VND`; `P + A = 8 + 12 = 20 million VND`. Never use the term "COPQ" without stating whether organizational policy defines it strictly as `IF + EF`.

### Exercise 2 — Compute AFTER COQ and Delta

AFTER has P = 13m, A = 18m, IF = 20m, EF = 25m.

**Solution:** `COQ_AFTER = 76m`, `COPQ_AFTER = 45m`, and `P + A = 31m`. Difference `AFTER − BASE = 76 − 115 = −39m`. Failure costs fell `95 − 45 = 50m`, prevention/appraisal rose `31 − 20 = 11m`, yielding an observed net recurring difference of `50 − 11 = 39m`. Do not declare 39m causal savings without counterfactuals.

### Exercise 3 — Cost per Expected Transaction

Both periods contain 100,000 verified expected logical orders.

**Solution:** BASE `115,000,000 / 100,000 = 1,150 VND / expected order`. AFTER `76,000,000 / 100,000 = 760 VND / expected order`, down 390 VND/order. Using arrived-only denominators gives BASE `≈ 1,173.47` and AFTER `≈ 763.82`; always state both denominators and source completeness.

### Exercise 4 — Compute Source Arrival Completeness

BASE expected 100,000, canonical arrived 98,000; AFTER expected 100,000, canonical arrived 99,500.

**Solution:** BASE missing 2,000, coverage `98%`; AFTER missing 500, coverage `99.5%`. Improvement of **1.5 percentage points**, yet cannot claim "100% data completeness" while 500 expected records are still missing.

### Exercise 5 — Compute Measurement Execution Coverage

BASE expected rules 392,000, trusted 388,080; AFTER expected 398,000, trusted 397,204.

**Solution:** BASE missing/untrusted `3,920`, coverage `99.0%`; AFTER missing/untrusted `796`, coverage `99.8%`. Missing checks must never be forced into PASS, FAIL, U, or verified N/A. If mandatory gates demand 100% coverage, neither period is measurement-complete.

### Exercise 6 — Distinguish Audit Samples From Total Source

BASE samples 10,000 orders finding 120 confirmed defects; AFTER samples 10,000 finding 55.

**Solution:** Observed unweighted sample defect rates are `1.20%` and `0.55%`, dropping **0.65 percentage points** — a relative drop of `(1.20 − 0.55) / 1.20 ≈ 54.17%` of the **unweighted sample rate**. Never multiply `0.65% × 100,000` and claim "the project prevented/removed exactly 650 defects"; that ignores sampling weights, uncertainty, and counterfactuals.

### Exercise 7 — Prevent Triple-Counting One Expense

A 12m backfill invoice relates to 3 incident IDs. A JOIN query produces 3 rows and computes `SUM(invoice.amount)`.

**Solution:** The buggy query outputs 36m while realized spend stays **12m**. Under approved attribution shares `0.5 / 0.3 / 0.2`, allocated views show `6m / 3.6m / 2.4m`, summing to 12m. Keep the cost event once in COQ; never add allocated views back into ledger totals.

### Exercise 8 — Allocate One Cost Event Across Two Root Causes

`A-I2` equals 12m, shared 75% to `RC-SOURCE` and 25% to `RC-CONSUMER`.

**Solution:** Allocated amounts are **9m** and **3m VND**, summing to 12m. If both rows had `0.75` and `0.75`, the sum of `1.5` would signal an allocation conflict and block root-cause cost reporting.

### Exercise 9 — Separate One-Time Outlays From Recurring Spend

Observed recurring COQ dropped 39m for one period; a 30m project outlay sits outside operating budgets.

**Solution:** One-period arithmetic net `39 − 30 = 9m`. Simple `net / outlay = 9 / 30 = 30%` is **not proven ROI**: 39m is an unadjusted observed difference lacking causal attribution, and real payback requires cash-basis forecasts across horizons. Subtracting 30m again if it already sat inside recurring P would double-count.

### Exercise 10 — Decompose Price vs. Volume Effects

BASE ran 200,000 billable compute units at 35 VND/unit; AFTER ran 250,000 units at 40 VND/unit.

**Solution:** BASE cost 7m; AFTER 10m; increase 3m. By convention: price effect `(40 − 35) × 200,000 = 1m`, volume effect `(250,000 − 200,000) × 40 = 2m`, sum = 3m. Never conclude the 3m rise means DQ code got "slower" when unit rates, volumes, and billing models shifted together.

### Exercise 11 — Repair Funnel Stages

40 confirmed issues; 32 deployed, 28 source-verified, 26 consumer-applied; 3 of the 26 recurred within 30 days, all 26 having completed the horizon.

**Solution:** Durable = `26 − 3 = 23`. Deployment rate `32/40 = 80%`, source verification `28/40 = 70%`, consumer applied `26/40 = 65%`, durable resolution `23/40 = 57.5%`. Never label 32 code deployments "durably fixed".

### Exercise 12 — Recurrence Rate and Conditional Durability

Three of 26 applied cases recurred within 30 days; all 26 completed full 30-day observation.

**Solution:** Recurrence rate among matured applied cases `3/26 ≈ 11.54%`; conditional durability `23/26 ≈ 88.46%`. This **differs** from the cohort's `23/40 = 57.5%` intake durable resolution rate — match metric names and denominators carefully.

### Exercise 13 — Repair Cost per Durable Outcome

Assume the 12m repair/replay cost pool in AFTER has an approved 1:1 mapping to the 40-issue cohort with no hidden extras.

**Solution:** Per deployed `12m / 32 = 375,000 VND`, per source verified `12m / 28 ≈ 428,571 VND`, per applied `12m / 26 ≈ 461,538 VND`, per durable `12m / 23 ≈ 521,739 VND`. These are **four lenses on the same 12m**, not four separate bills, and that 12m is already inside AFTER IF 20m.

### Exercise 14 — Right-Censoring in Remediation

Ten cases reached consumer apply one week ago with zero recurrences so far; business defines durability as "zero recurrence for 30 days".

**Solution:** All 10 cases remain **unmatured (< 30d)** and cannot be labeled durably resolved. Flag `OBSERVING_30D` along with cohort cutoff / time-at-risk and observation coverage. Comparing latency against older cohorts requires censoring-aware analysis instead of dropping unfinished cases.

### Exercise 15 — Missing Finance Export

AFTER EF cost displays zero because that period's customer refund export was not imported, while source DQ runs normally.

**Solution:** EF cost status is `INCOMPLETE / PROVISIONAL`, not verified zero. Check expected Finance export manifests, owner, cutoff, replay ingestion keyed on unique invoice line IDs, reconcile totals, and publish a new metric generation. Never boast "saved all 65m" from an empty table.

### Exercise 16 — Economic Impact of a Missing DQ Check Result

A source event expects rule `CUSTOMER_EXISTS`, but the reference API times out. The executor logs a retryable error with no `RuleDecision`.

**Solution:** The expected check sits at **MISSING_RESULT / EXECUTION_FAILURE** at cutoff — neither a confirmed orphan FAIL nor a PASS. Policy triggers HOLD/RETRY per retry budget; by contrast, an unsealed reference where the checker finishes and emits `U` is **trusted `INSUFFICIENT_DATA`**. Investigation/hold costs accrue only when actually incurred, never estimated by multiplying timeouts × average refund.

### Exercise 17 — Expected FP/FN Costs Under Assumptions

A rule generates 50 FPs at 30,000 VND estimated rework each, and 10 FNs at 400,000 VND estimated impact each.

**Solution:** Expected misclassification cost = `50 × 30,000 + 10 × 400,000 = 1.5m + 4m = 5.5m VND`. This is an **expected cost model** built on assumed unit rates and labeled confusion counts — **never** book it straight into realized costs without vouchers. If FP/FN counts come from a sample, apply survey weights and uncertainty bounds.

### Exercise 18 — Difference-in-Differences

Treatment spend per 10,000 expected events: pre `12.0m`, post `7.8m`. Control: pre `11.5m`, post `10.9m`.

**Solution:** Treatment change `−4.2m`, control change `−0.6m`, DiD = `−4.2 − (−0.6) = −3.6m VND / 10,000 expected events`. Valid as a preliminary relative cost effect **only if** parallel trends, stable composition, absence of spillovers, and consistent cost/measurement definitions hold; robust inference requires sufficient data and uncertainty bounds.

### Exercise 19 — Is Cutting Inspection Always Savings?

A proposal cuts appraisal 5m/month by dropping independent accuracy audits. Dashboard COQ dips, yet FNs become unmeasurable and the risk owner has not approved.

**Solution:** Not a safe improvement. Losing accuracy/measurement coverage violates quality guardrails; maintain or redesign risk-stratified/sampled audits with evidence, compliance parity, and owner sign-off. Compare marginal economics only after baseline measurement trust and risk gates are preserved.

### Exercise 20 — End-to-End DATA_QUALITY Economics Design

A platform runs SQL/Java rules, reference CDC, duplicate Kafka deliveries, multiple Finance/CRM feeds, thousands of incidents, and consumer data marts. Design an auditable cost and remediation-effectiveness tracking pipeline.

**Ordered solution:**

1. Lock business/system boundaries, the six quality dimensions, severity tiers, and expected source populations.
2. Canonicalize raw deliveries into logical business keys with versioned source/reference/rule snapshots.
3. Maintain an independent expected rule-instance inventory reconciling P/F/U/N/A/MISSING/STALE.
4. Separate incident, root-cause, correction, consumer-effect, and unique cost-event grains.
5. Ingest invoices, timesheets, cloud bills, and refunds from signed/approved feeds against cost-source manifests.
6. Define COQ P/A/IF/EF, realized/allocated/expected/unpriced buckets, and accounting/currency/FX versions.
7. Allocate shared spend via allocation ledgers summing to 1; forbid 1:n `SUM(cost)` joins with rule FAILs.
8. Compute cost per expected event, standardized by price/mix/severity/source cohorts while exposing evidence gaps.
9. Estimate true defect prevalence and FP/FN via independent labeled audits with survey weights/uncertainty.
10. Track deployment, source verification, consumer adoption, 30-day maturity/non-recurrence, and reopen history.
11. Measure repair cost per **durable** outcome from its approved cost pool without double-charging.
12. Pair observed deltas with counterfactual pilots, matched controls, or DiD where assumptions hold.
13. Enforce quality/risk/coverage guardrails ahead of CPU/cost cuts; roll back whenever data trust slips.
14. Govern with versioned metric snapshots, Finance/business/engineering sign-offs, audit logs, and privacy controls.
15. Turn recurring root-cause/cost findings into preventive controls and re-measure on the exact same scope.

**Practical takeaway:** Counting fewer FAILs or closing more `DONE` tickets creates zero value by itself. An effective DQ program proves **higher source completeness, trustworthy measurements, fewer real defects/impacts, clean cost categorization, consumer-applied fixes, and durable non-recurrence**, while distinguishing **observed differences** from **causally attributable benefits**.

## 20. Verification Checklists, Practice Plan, and Final Principles

### 20.1. Scope and Cost Definitions

- [ ] Data product/source name, tenant, reporting boundary, and owner recorded.
- [ ] `BASE`/`AFTER` periods, cutoffs, day counts, business days, and exposure defined.
- [ ] Verified expected logical business population used instead of raw broker deliveries.
- [ ] Source versions, canonical identities, and revision policies documented.
- [ ] Costs classified P/A/IF/EF under one consistent cost policy version and boundary.
- [ ] COPQ explicitly defined as `IF + EF` (or approved alternative policy).
- [ ] Realized, allocated, expected-future, and unpriced-risk figures separated.
- [ ] Cash paid, incurred, and booked bases never mixed across periods.
- [ ] Currency, FX source/valid-time, tax, and rounding rules versioned.
- [ ] Labor priced at approved rates, distinguishing marginal vs. fully loaded costs.
- [ ] One-time investments isolated or amortized via policy without double-counting.
- [ ] Operating cost swings adjusted for source/volume/price/mix shifts.
- [ ] Average cost per FAIL never used as a universal defect price tag.
- [ ] Severity, legal, and privacy risks never zeroed out just because they are unpriced.

### 20.2. Cost Sources and Allocations

- [ ] Every cost event has unique ID, period, cost center/owner, and activity driver.
- [ ] Units, unit price, currency, and exact decimal amount verified.
- [ ] Invoice/timesheet/cloud/refund evidence locator and approvals attached.
- [ ] Finance export inventories verified with checksums, close-through dates, and freshness.
- [ ] Missing cost feeds never treated as `cost = 0` or verified savings.
- [ ] Credits/reversals link to original entries rather than erasing history.
- [ ] Duplicate cost events across repeated exports prevented from double-booking.
- [ ] Shared invoices across incidents allocate shares summing to 1 or stay `UNALLOCATED`.
- [ ] Repair costs never booked across both IF and A or duplicated inside project outlays.
- [ ] SQL queries never 1:n JOIN cost events with rule FAILs before summing.
- [ ] Aggregates reconciled to Finance GL / approved reports prior to publishing.
- [ ] Cost ledgers themselves pass completeness, validity, accuracy, consistency, uniqueness, timeliness checks.
- [ ] Each cost metric generation records owner, definition version, as-of, and exception state.
- [ ] Evidence drill-downs enforced with ACLs, retention, and privacy guards.

### 20.3. Source Integrity and DATA_QUALITY Measurement Trust

- [ ] Producer manifests record expected keys/partitions/windows and source-authority proof.
- [ ] Source arrival coverage computes canonical arrived over verified expected keys.
- [ ] Missing source keys reported even when zero raw rows or worker tasks ran.
- [ ] Canonical source keys never inflated by retries or revision corrections.
- [ ] Rule catalog holds ID/version/dimension, applicability/thresholds, and evaluation grain.
- [ ] Expected rule instances built independently from successful worker outputs.
- [ ] Trusted results match exact source/rule/reference snapshots and run generations.
- [ ] `MISSING_RESULT`, `STALE_RESULT`, and `EXECUTION_FAILURE` never coerced into P/F/U/N/A.
- [ ] `U` reflects ran check lacking evidence; `N/A` has explicit applicability proof.
- [ ] Rule pass share computes `P/(P+F)` over applicable trusted outcomes.
- [ ] Zero denominators marked `NOT_ESTIMABLE`, never auto-100%.
- [ ] Accuracy uses independent truth; passing validity never proves real-world accuracy.
- [ ] Uniqueness enforces business identity rather than raw duplicate counts.
- [ ] Consistency and referential checks pin versions/as-of and verify exact cardinality.
- [ ] Timeliness uses first arrival vs. deadline, never last retry or worker completion time.
- [ ] Independent sample audits measure FP/FN with strata, weights, and label confidence.
- [ ] Rule/price/manifest changes trigger comparability plans or versioned restatements.
- [ ] Dashboards showing `FAIL = 0` while expected runs are missing fire health alerts.

### 20.4. Remediation Lifecycle and Durable Verification

- [ ] Case ID and root-cause ID decoupled from logical record keys and rule FAIL IDs.
- [ ] Issue intake captures verified defect proof, owner, severity, and blast radius.
- [ ] Source fix/correction version, change approval, and deploy timestamp logged.
- [ ] Source re-evaluation executes against authoritative rules and reference snapshots.
- [ ] Expected-vs.-trusted check parity met before marking source measurement complete.
- [ ] Expected required consumer inventory tracked with applied-generation/checkpoint proof.
- [ ] Replayed or compensating events prevented from duplicating financial side effects.
- [ ] Deployed, source-verified, consumer-applied, and durable kept as four distinct stages.
- [ ] 30-day post-fix check counted only once observation horizon and coverage finish.
- [ ] Root-cause recurrence explicitly defined, not just matching ticket titles.
- [ ] Immature cases marked censored/observing, never prematurely durable.
- [ ] Reopened cases retain original lineage, separate attempts, and historical outcomes.
- [ ] Repair spend tracked by unique cost-event pool, never multiplied by attempts/stages.
- [ ] Cost per durable fix states cohort, denominator, attributed pool, and all-in vs. partial scope.
- [ ] Repair efficiency compared across matched severity and source/consumer complexity.
- [ ] Original data FAILs and timeliness breaches never wiped after source backfills.
- [ ] Issues close only with source + measurement + consumer + recurrence proof (or formal waiver).
- [ ] Closure owner, sign-off, deadline, and residual risk recorded.

### 20.5. Effectiveness Evaluation and Economic Analysis

- [ ] Recurring COQ (`P+A+IF+EF`), COPQ (`IF+EF`), and `P+A` reported separately.
- [ ] Absolute deltas and cost per verified expected event reported on stable scope.
- [ ] Observed differences separated from causally attributable and scenario-expected benefits.
- [ ] Unverified cost sources force `PROVISIONAL` status.
- [ ] Single-month observed savings never presented as guaranteed long-term annuities.
- [ ] Price–volume–mix, seasonality, weekday mix, tenant, and severity shifts controlled.
- [ ] Sample defect rates never scaled to population counts without survey weights/uncertainty.
- [ ] Control/DiD studies verify pre-trends, matching, zero spillovers, and stable measurement.
- [ ] Rare high-severity and unpriced harms preserved in risk decisions.
- [ ] False-positive rework costs tracked alongside false-negative external losses.
- [ ] Quality guardrails verified prior to adopting inspection cost savings.
- [ ] Lower unit costs rejected if achieved by shrinking source/evaluator coverage.
- [ ] Marginal prevention/appraisal/remediation estimates backed by evidence and confidence.
- [ ] One-time project outlays never double-subtracted when computing simple net figures.
- [ ] Canary/shadow/rollback plans and change approvals obtained before rollout.
- [ ] Impact claims re-verified after full consumer adoption and observation horizons.

### 20.6. PostgreSQL/Java, Monitoring, and Operations

- [ ] PostgreSQL tables enforce unique cost IDs and exact numeric types.
- [ ] Monetary values use `numeric`/`BigDecimal` in SQL/Java — never `double`.
- [ ] SQL P/A/IF/EF queries verified against `115m / 76m` and `39m` delta oracles.
- [ ] Expected/arrived/rule coverage queries guard zero denominators with `NULLIF`.
- [ ] SQL allocation shares `A-I2` `0.75 / 0.25` sum strictly to 1 without multiplying spend.
- [ ] Queries joining costs to incidents verified free of 1:n `SUM` fanout.
- [ ] Java fixture validates 16 unique cost events and guards against duplicate IDs/evidence refs.
- [ ] Java asserts source coverage BASE 98% / AFTER 99.5%.
- [ ] Java asserts rule coverage BASE 99% / AFTER 99.8% and missing `3,920 / 796`.
- [ ] Java asserts audit sample rates `1.20% / 0.55%` without claiming causal proof.
- [ ] Java asserts funnel `40 / 32 / 28 / 26 / 3 / 23` and cost per durable `≈ 521,739 VND`.
- [ ] Metric freshness and expected Finance/DQ exports monitored independently.
- [ ] Severity-aware alerts distinguish data issues, executor outages, and cost-feed outages.
- [ ] P95 recovery and open backlogs avoid survivorship bias from completed-only averages.
- [ ] Metric snapshots and versioned restatements keep provenance, dates, and reasons.
- [ ] PII and sensitive Finance details kept out of high-cardinality metric labels.
- [ ] Root-cause incident owners and DQ/Finance/business sign-offs reconciled.
- [ ] Post-incident lessons and regression tests folded back into the test suite.

### 20.7. Seven Principles to Remember

1. **Failure cost does not equal FAIL count.** FAIL is a rule verdict at one grain; cost is an evidence-backed voucher per activity/invoice. One record can fail multiple rules and one invoice can serve multiple incidents, yet money must never be multiplied.
2. **Measure completely before claiming "fewer defects".** Expected source manifests, expected rule instances, and expected Finance feeds must remain independent from actual arrivals/outputs. Crashed workers or stalled billing feeds never become PASS or zero cost.
3. **Separate the four COQ categories and prevent double-counting.** Prevention, appraisal, internal failure, and external failure require fixed boundaries and accounting versions; one-time outlays, credits, and allocations demand consistent rules.
4. **Fixing the source is not fixing the impact.** Durable repair demands a verified source fix, full mandatory DQ re-checks, applied generations across all required consumers, and zero recurrence over the observation horizon.
5. **Measure remediation unit cost against real outcomes.** `12m / 23 durable ≈ 521,739 VND` tells a very different story from `12m / 32 deployed = 375,000 VND`. Never drop hard or immature cases to polish unit costs.
6. **Separate observed differences from causal effects.** `115m → 76m` is simply 39m lower recurring COQ in the fixture; calling it intervention savings requires controlling price, mix, seasonality, and measurement changes with credible counterfactuals.
7. In **DATA_QUALITY**, the ultimate goal is not minimum spend, but **completeness, validity, accuracy, consistency, uniqueness, and timeliness** backed by auditable truth sources, measurements, and remediation feedback. **Optimize costs only after keeping quality controls, risks, and downstream impacts at acceptable levels.**
