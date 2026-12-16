# Comparing Failed and Passed Records in the Same Context

A data team notices an increase in order amount reconciliation errors after an application deployment. Comparing **all failed records** against **all passed records** while ignoring source, channel, schema, transaction type, and time can easily lead to conclusions like "promotional orders usually fail" or "the new build broke everything". Yet promotional orders in the POS channel and on the old version might still be accurate. The actual defect might occur solely at the **intersection of the WEB channel, the new build, and discounted orders**.

The lesson **"Comparing Failed and Passed Records in the Same Context"** belongs to the **Root Cause Analysis** chapter of the **DATA_QUALITY** module. Learners explore how to construct **matched controls** from passed data, standardize comparison conditions, locate meaningful differences, formulate and falsify hypotheses, and verify causes using evidence from raw inputs, rule versions, deployment events, independent calculations, and replays. The lesson includes **PostgreSQL** and **Java 17** illustrations, exercises, and solutions.

The goal of DATA_QUALITY is evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than format validation alone. Therefore, an investigation cannot stop at "why is `status=FAIL`?": you must verify **that the error is real, the rule executed properly, source data is sufficient, comparisons share the same context, and remediation neither destroys evidence nor masks other defects**.

> **Key takeaway:** Failed records must be compared against records that **passed the exact same check, were eligible for evaluation, match closely on potential confounders, and differ on the exposure under study**. Observed differences generate **causal hypotheses**; reproducible evidence, controls, and controlled changes substantiate causal conclusions.

## 1. Learning Outcomes

After this lesson, learners can:

1. Separate **finding, failed record, failed rule, affected entity, and root-cause incident**; never substitute counts at different grains for one another.
2. Specify **population, snapshot, evaluation as-of, entity grain, rule ID/policy, eligibility, outcome, and manifest** before sampling.
3. Distinguish truly **PASS** records from **UNKNOWN, NOT_EVALUATED, NOT_APPLICABLE, and missing evaluation**; never use those statuses as passed controls.
4. Select matching criteria across **source, tenant, business process, schema, rule version, channel, currency, business date, source-of-truth, and time window**.
5. Distinguish **covariates to hold constant**, **exposure under test**, **mediators**, and **post-error variables**; avoid over-matching that erases the cause's signal.
6. Apply **exact matching, stratification, negative/positive controls, and constrained nearest-neighbor matching**, and recognize when no suitable control exists.
7. Compute failure rates with valid numerators/denominators, group risk differences, and **difference-in-differences (DiD)** descriptively without inferring causality from a single rate.
8. Inspect **error signatures** (amount delta, missing fields, source event sequences) rather than relying solely on a boolean `FAIL` column.
9. Construct a 24-order dataset: **WEB/POS × b46/b47 × six transaction types**, yielding **7 FAIL and 17 PASS**.
10. Write PostgreSQL queries to build the dataset, compute an independent oracle, reconcile by cohort, and form matched pairs.
11. Write Java 17 using exact integer VND arithmetic to verify deltas, matched changes, and invariants.
12. Formulate competing hypotheses, search for **counterexamples**, and perform **replay/controlled reproduction**.
13. Distinguish **correlation, conditional association, causal evidence, and actual impact**.
14. Produce an RCA report stating confidence level, evidence links, affected scope, owner, and corrective actions.
15. Prevent recurrence through rule regressions, canaries, control fixtures, release gates, and post-fix monitoring.
16. Complete exercises computing KPIs, checking SQL, and critiquing investigation conclusions.

## 2. "Failed" and "Passed" Records Must Be Defined on the Same Check

A record may:

- **PASS completeness** because `customerId` is present.
- **PASS validity** because quantity is a positive integer.
- **FAIL consistency** because declared total differs from line-item sum.
- **UNKNOWN accuracy** if the reference invoice source is disconnected.
- **NOT_EVALUATED** on the total rule if a line has `qty=null`.
- **Lack a result** if the pipeline dropped the record or the rule was disabled.

Calling the entire record "bad data" may make sense at an **overall quality gate**, yet comparing against a "good" record to investigate **TOTAL_MATCH** requires comparing **outcomes of the exact TOTAL_MATCH rule** on the same eligible population. Never compare all records quarantined for miscellaneous reasons against an arbitrary PASS set and label any difference the cause of a specific rule failure.

| Object | Grain / Key | What Is Counted? | Note |
|---|---|---|---|
| Raw arrival | `(source,partition,offset)` or receipt ID | Received payloads | Retry ≠ logical business event |
| Business record | `(tenant,orderId,version)` | Logical orders | Correction does not auto-create a new order |
| Rule evaluation | `(run,entity,rule,policy)` | One rule outcome | Do not inflate denominator with duplicates |
| Finding | `(entity,rule,path,evidence)` | One violation symptom | One record can have multiple findings |
| Affected record | Unique entity key in scope | Records with ≥1 defect | Not equal to finding count |
| Incident/root cause | Group of findings sharing one cause | Incidents | One cause creates many failed records |

**Definition of the FAIL group for a check**: rule ran on an eligible record, under the same policy version, producing outcome `FAIL` with reliable evidence. **PASS group**: identical conditions, recorded outcome `PASS`. Maintain a **separate bucket** for `UNKNOWN`, `NOT_EVALUATED`, missing results, unparsed raw data, and records prior to source close.

### 2.1. Verify Result Reliability Before RCA

Before trusting that a group of FAIL records is caused by the source:

1. Did the rule change its expression, threshold, null policy, or applicability?
2. Was the same input snapshot evaluated? Could stale cached results exist?
3. Did the rule evaluate the **entire population**, or only records that survived parsing?
4. Do required evaluations match the rule manifest?
5. Does a negative golden canary still get caught properly by the rule?
6. Are there SQL/Java discrepancies when evaluating identical raw records?
7. Is the reference snapshot at the right as-of time and still available?

If the validator itself is broken, **the first RCA is an RCA of the measurement system**; never blame the producer based on unverified findings.

## 3. What Does "Same Context" Mean?

Context is determined by the investigation question and the data-generation mechanism. No single matching key fits every problem.

| Context Axis | Why Control for It? | Risk If Ignored |
|---|---|---|
| `tenant/source_system` | Sources, SLAs, field semantics differ | Confusing producer-specific traits |
| Business process/status | Created, paid, refund, adjustment have different rules | Blaming valid logic for a different workflow |
| `business_date`/time window | Seasonality, rollouts, deadlines differ | Mistaking temporal drift for a bug |
| `schema_version` | Structure/types/units may change | Comparing semantically incompatible data |
| `rule_id/policy_version` | Thresholds and applicability differ | Old FAIL incomparable to new PASS |
| `channel/device` | WEB/POS/APP follow distinct code paths | Masking path-specific defects |
| Currency/unit/precision | VND vs. USD, single units vs. thousands | False anomaly deltas |
| Product/SKU/quantity | Drives expected amount | Choosing non-equivalent "controls" |
| Promotion/discount | Discount handling path may differ | Missing conditional interactions |
| `event_at/ingested_at` | Late arrivals, timezones, source close | Using incomplete periods |
| Partition/shard/deployment cohort | Only one shard might be broken | Blaming the entire system |
| Reference snapshot | Point-in-time master data | Mixing reference versions |
| Record lineage/correction | Entity versions | Double-counting and comparing wrong revisions |

**Matching is not throwing every column into a `JOIN`.** Too few columns cause **confounding**; too many leave zero controls or hold constant the very exposure under study. Distinguish three variable classes:

- **Background covariates (pre-exposure)** to hold similar: tenant, transaction type, source, currency, product profile, matching window.
- **Suspected factor (*exposure*)** to compare: `build=b47` vs. `build=b46`, within the same channel and promo type.
- **Post-treatment / derived variables** that usually **must NOT be matched on**: `declared_total` might be the buggy build's faulty output. Matching on it can erase the bug's signal.

## 4. RCA Workflow Based on Matched Records

~~~mermaid
flowchart TD
  A["Quality alert / specific rule finding"] --> B["Verify input + rule version + evaluation health"]
  B --> C{"Does finding have evidence?"}
  C -- "No" --> D["Investigate checker / missing evaluation"]
  C -- "Yes" --> E["Lock scope: entity, grain, as-of, rule, source"]
  E --> F["Form FAIL cohort and PASS candidates"]
  F --> G["Match on background covariates, vary exposure"]
  G --> H{"Suitable controls exist?"}
  H -- "No" --> I["Log insufficient controls; expand scope carefully"]
  H -- "Yes" --> J["Compare metrics, deltas, distributions, timing, error signatures"]
  J --> K["Form hypotheses + counterexamples + confounders"]
  K --> L["Reproduce/replay + code/config/lineage evidence"]
  L --> M{"Does evidence support mechanism?"}
  M -- "Not yet" --> N["Keep status HYPOTHESIS, continue investigation"]
  M -- "Yes" --> O["Fix + regression cases + scope impact"]
  O --> P["Revalidate + monitor recurrence + audit closure"]
~~~

### 4.1. Problem Scoping Sheet Before Writing SQL

~~~text
investigation_id: RCA-TOTAL-20261209
symptom: declared total differs from independent expected total
affected_rule: TOTAL_MATCH
rule_policy_version: TOTAL-V2
entity_grain: one canonical order version
source: SALES_API
tenant: T1
business_date: 2026-12-09
schema_version: 2
status: PAID
currency: VND
candidate_exposure: build b47 versus b46
candidate_interaction: WEB channel and positive discount
input_snapshot: snapshot-20261209-final
cutoff: source closed / all partitions reconciled
oracle: qty * unit_price - discount
excluded_from_pass_fail_comparison:
  UNKNOWN, NOT_EVALUATED, missing evaluation, other-schema data
~~~

This sheet prevents the investigation team from accidentally shifting the population definition mid-analysis when computing different rates. Preserve record IDs and snapshots so others can reproduce the work.

## 5. Running Example: 24 Orders, Six Business Templates, Two Builds

Suppose a commerce system has two channels **WEB** and **POS**, and two builds **b46** (pre-rollout) and **b47** (post-rollout). Every record in the demo dataset shares:

- `tenant_id=T1`, `source_system=SALES_API`, `business_date=2026-12-09`.
- `schema_version=2`, `status=PAID`, `currency=VND`.
- `rule_id=TOTAL_MATCH`, `rule_policy_version=TOTAL-V2`.
- Same approved business calculation: **quantity × unit price – discount**.
- All preconditions met for rule execution; **no NULL or UNKNOWN** inside these 24 records.
- `build` is the application version producing `declared_total_vnd`, not the rule engine version.

To enable **exact-match controls**, each channel/build group contains the same six transaction templates `c1`–`c6`. This is **synthetic data designed to teach methodology**, not evidence from a real system.

### 5.1. Six Base Transaction Templates

| Template | SKU | Qty | Unit Price (VND) | Discount (VND) | Has Promo? | Expected Total (VND) |
|---|---|---:|---:|---:|---|---:|
| `c1` | A | 2 | 50,000 | 0 | No | **100,000** |
| `c2` | B | 1 | 120,000 | 10,000 | Yes | **110,000** |
| `c3` | C | 3 | 40,000 | 5,000 | Yes | **115,000** |
| `c4` | D | 1 | 200,000 | 20,000 | Yes | **180,000** |
| `c5` | E | 2 | 75,000 | 15,000 | Yes | **135,000** |
| `c6` | F | 1 | 90,000 | 0 | No | **90,000** |

Formula at the single-order grain:

\[
\operatorname{ExpectedTotal}_i
=q_i\,p_i-d_i,
\quad q_i>0,\ p_i\ge0,\ 0\le d_i\le q_i p_i.
\]

\[
\Delta_i=
\operatorname{DeclaredTotal}_i-
\operatorname{ExpectedTotal}_i.
\]

\[
\operatorname{TOTAL\_MATCH}_i=
\begin{cases}
\mathrm{PASS} & \text{if }\Delta_i=0,\\
\mathrm{FAIL} & \text{if }\Delta_i\ne0
\text{ and eligible for evaluation.}
\end{cases}
\]

**Important convention:** \(\Delta>0\) means **declared total is higher than expected total**. \(\Delta<0\) means lower. If qty/price/discount has invalid type, NULL, or different currency, **never assume \(\Delta=0\) or compute blindly**; record the precondition rule FAIL and `TOTAL_MATCH=NOT_EVALUATED`.

### 5.2. Intentional Fault Injection

In the illustrative dataset, `declared_total_vnd` is constructed as follows:

1. **WEB + b47 + promo:** declares total **before discount**, ignoring `discount_vnd`. All of c2–c5 FAIL with delta equal to the discount amount.
2. **WEB + b46 + c1:** off by **+1,000 VND** due to an independent unanalyzed discrepancy.
3. **POS + b46 + c6** and **POS + b47 + c6:** off by **+1,000 VND** due to another defect group, constant across builds.
4. All remaining records declare the exact expected total.

These `+1,000` errors are injected intentionally to remind learners that **not all FAIL records share the same root cause**. They belong to a separate investigation/finding family and must not be lumped into the WEB b47 promo defect.

### 5.3. Result Matrix for 24 Records

Each group has six templates c1–c6 in order. **F** is FAIL, **P** is PASS.

| Channel/build | c1 | c2 | c3 | c4 | c5 | c6 | FAIL | PASS |
|---|---|---|---|---|---|---|---:|---:|
| **WEB / b46** | **F** (+1,000) | P | P | P | P | P | **1** | 5 |
| **WEB / b47** | P | **F** (+10,000) | **F** (+5,000) | **F** (+20,000) | **F** (+15,000) | P | **4** | 2 |
| **POS / b46** | P | P | P | P | P | **F** (+1,000) | **1** | 5 |
| **POS / b47** | P | P | P | P | P | **F** (+1,000) | **1** | 5 |
| **Total** | | | | | | | **7** | **17** |

Result:

\[
\mathrm{OverallFailureRate}=\frac7{24}
\approx\boxed{29.17\%}.
\]

There are **16 promo orders** (four per group), of which **4 FAIL** — all in WEB/b47. There are **8 non-promo orders**, of which **3 FAIL**, due to the `+1,000` defects. **Comparing overall failure rates of all promos vs. non-promos cannot substitute for context-matched comparison.**

### 5.4. Failure Rate by Channel/Build

| Channel | Build | Orders | FAIL | PASS | FAIL Rate |
|---|---|---:|---:|---:|---:|
| WEB | b46 | 6 | 1 | 5 | **16.67%** |
| WEB | b47 | 6 | 4 | 2 | **66.67%** |
| POS | b46 | 6 | 1 | 5 | **16.67%** |
| POS | b47 | 6 | 1 | 5 | **16.67%** |
| **Total** | | **24** | **7** | **17** | **29.17%** |

The rate rises from **16.67% to 66.67%** on WEB after the build change, a **+50 percentage point** jump. On POS, the change is **0 percentage points**. Yet within WEB b47, only the promo group concentrates the failures — requiring further stratification rather than concluding "everything in b47 is broken".

## 6. Creating Context-Matched Controls via Exact Matching

To investigate the `b47` and promotion hypothesis:

- **Outcome:** `TOTAL_MATCH=FAIL/PASS` under the same rule policy.
- **Exposure:** build b47 vs. b46.
- **Suspected interaction:** build b47 × channel WEB × discount>0.
- **Held constant:** tenant, source, business date/window, schema, status, currency, channel, SKU, qty, unit price, discount, and rule version.
- **Not held constant:** declared total or \(\Delta\); those are the **outcomes being compared**.
- **Do not infer from ineligible data:** a `NOT_EVALUATED` record is not a PASS control.

### 6.1. Four Matched Promo Pairs on WEB

| Template | WEB/b46 expected | WEB/b46 declared | WEB/b47 expected | WEB/b47 declared | Post-rollout Delta Change |
|---|---:|---:|---:|---:|---:|
| c2 | 110,000 | **110,000** | 110,000 | **120,000** | **+10,000** |
| c3 | 115,000 | **115,000** | 115,000 | **120,000** | **+5,000** |
| c4 | 180,000 | **180,000** | 180,000 | **200,000** | **+20,000** |
| c5 | 135,000 | **135,000** | 135,000 | **150,000** | **+15,000** |
| **Total** | **540,000** | **540,000** | **540,000** | **590,000** | **+50,000** |

Across **four promo pairs with identical business inputs**, **4/4 flip PASS → FAIL**, and:

\[
\Delta_{\mathrm{WEB,b47},i}
-\Delta_{\mathrm{WEB,b46},i}
=\mathrm{discount}_i.
\]

This is a very specific **error signature**: the error amount equals the discount amount. It suggests the hypothesis **the total-calculation path omitted subtracting discount**, verifiable via code diff/replay.

### 6.2. Negative Controls to Refute Overly Broad Conclusions

- **POS/b47, c2–c5:** all have promos yet **4/4 PASS**. Hence the hypothesis "b47 breaks **all** promo orders" is **too broad**.
- **WEB/b46, c2–c5:** all have promos and **4/4 PASS**. Hence "any promo causes errors" is **false**.
- **WEB/b47, c1 and c6:** no promo, **2/2 PASS**. Hence "all WEB orders on b47 FAIL" is also **false**.
- **WEB/b46 c1 and POS c6:** `+1,000` defects exist in other contexts without the discount error signature; do not force them into the same root cause.

A **negative control** is a case not expected to experience the hypothesized defect mechanism; if it exhibits the same signature, the hypothesis must be revised.

## 7. Rate Differences and Difference-in-Differences Are Only Signals

### 7.1. Computing Conditional Rates

Let:

\[
p(c,b,g)=
\frac{\#\mathrm{FAIL}(channel=c,build=b,promo=g)}
{\#\mathrm{Eligible}(channel=c,build=b,promo=g)}.
\]

In the promo group:

| Channel | Build b46 | Build b47 | Change |
|---|---:|---:|---:|
| **WEB promo** | 0/4 = **0%** | 4/4 = **100%** | **+100 pp** |
| **POS promo** | 0/4 = **0%** | 0/4 = **0%** | **0 pp** |

Descriptive **difference-in-differences** effect on the promo group:

\[
\mathrm{DiD}_{promo}=
(100\%-0\%)-(0\%-0\%)
=\boxed{100\ \text{percentage points}}.
\]

**Without stratifying by promo**, DiD across all six templates per group is:

\[
\mathrm{DiD}_{all}=
(66.67\%-16.67\%)
-(16.67\%-16.67\%)
=\boxed{50\ \text{percentage points}}.
\]

These are two different numbers yet **not contradictory**: one measures the subset affected by the promo mechanism, while the other is diluted by non-promo orders and unrelated defects.

### 7.2. Why DiD Cannot Yet Be Called Causal Proof

Causal DiD requires assumptions such as **parallel trends absent treatment, no simultaneous confounding interventions affecting groups differently, stable measurement, and appropriate comparison groups**. The demo uses synthetic repeated templates rather than natural time series or randomized designs, so **100 percentage points describes the difference inside the fixture**, not a statistically generalizable causal estimate for production.

**Accurate conclusion at this step:** there is a **strong context-specific association**, a delta-equals-discount signature, and absence of that signature in negative controls; the WEB/b47 promo path hypothesis must now be verified via **code diff, replay, traces, and a controlled fix test**.

### 7.3. Zero Denominators and Small Sample Sizes

If a cohort has zero PASS records or zero records overall, never compute a rate by replacing the denominator with 1 or reporting 0/0=0%. In a cohort with 4/4 FAIL, the observed rate is 100%, yet **n=4 is tiny**. Do not claim all real-world WEB/b47/promo orders fail from four canary/demo records alone. Aggregate additional production partitions with sufficient source, time, and rule coverage.

## 8. Methods for Selecting Passed Records as Controls

### 8.1. Exact Matching

**Exact matching** selects a PASS record equivalent to a FAIL record across key background fields. Example:

~~~text
FAIL record:
  WEB-b47-c3
  tenant=T1, business_date=2026-12-09
  schema=2, status=PAID, currency=VND
  channel=WEB, sku=C, qty=3
  unit_price=40000, discount=5000
  expected=115000, declared=120000

PASS control:
  WEB-b46-c3
  tenant=T1, business_date=2026-12-09
  schema=2, status=PAID, currency=VND
  channel=WEB, sku=C, qty=3
  unit_price=40000, discount=5000
  expected=115000, declared=115000
~~~

The difference **intentionally left free** is build and monetary outcome. Comparing these two records shows that on identical inputs, b47's calculation path diverges from b46. **Do not match on `declared_total`**, as that is the potentially faulty output value.

Warning: in real data, **the same `orderId` across two builds** might be a correction, replay, or double-delivery. If they are two versions of the same entity, use a version-comparison contract; if they are two similar but distinct orders, preserve **distinct business IDs** so they are not treated as logical duplicates.

### 8.2. Stratification Before Sampling

Stratifying by channel × build × promo yields eight cells:

| Channel | Build | Promo | Records | FAIL |
|---|---|---|---:|---:|
| WEB | b46 | No | 2 | 1 |
| WEB | b46 | Yes | 4 | 0 |
| WEB | b47 | No | 2 | 0 |
| WEB | b47 | Yes | 4 | 4 |
| POS | b46 | No | 2 | 1 |
| POS | b46 | Yes | 4 | 0 |
| POS | b47 | No | 2 | 1 |
| POS | b47 | Yes | 4 | 0 |

If you merely ask "does promo increase errors?" and pool across source/channel/build, promo FAIL rate is 4/16=25% vs. non-promo 3/8=37.5%. **Pooled results point in the wrong direction**: promos appear "less error-prone", whereas **only WEB/b47/promo** exhibits a sharp, specific failure signature.

### 8.3. Approximate Matching and Covariate Balance

When exact controls do not exist, you may use **coarsened exact matching** (quantity, price, date bands), nearest-neighbor on standardized covariates, or propensity-score methods if analytically justified. Document:

- Matching variables, units, and standardization.
- Caliper / maximum distance; never pick a wildly different control just because it is the closest remaining record.
- Matching with/without replacement; how many cases share one control.
- Coverage: matched FAILs / total eligible FAILs.
- Covariate balance before/after matching, e.g., standardized mean difference.
- Unmatched cases and reasons; never silently drop hard-to-match cases.
- Weights, cluster correlation, and representativeness of the matched sample.

**A matched sample does not automatically represent the whole production population.** If you only matched small WEB orders, you cannot extrapolate impact rates to large orders, other regions, or unobserved builds.

### 8.4. When Zero PASS Controls Exist Within the Same Cohort

In WEB/b47/promo there are **0 PASS / 4 records**, so **no internal PASS control exists within that cell**. Valid options:

1. Find **WEB/b46/promo** with matching input templates to vary build.
2. Find **POS/b47/promo** to hold build constant and vary channel.
3. Find **WEB/b47/non-promo** to hold build and channel constant and vary promo.
4. Replay identical raw inputs across both builds, if safe replay is supported.
5. Slightly widen the time window while preserving source-close, version, and equivalent conditions, then check temporal drift.

Never lower matching standards just to force full control counts. Explicitly record which control **holds which factors constant and varies which factor**, without turning a weak comparison into definitive causal proof.

## 9. Sampling Traps and Causal Inference Pitfalls

### 9.1. Confounding: Picking the Wrong Set Mixes Mechanisms

Suppose b47 was deployed mostly to WEB during peak hours, while b46 served POS during off-peak hours. Comparing all b47 against all b46 lets **channel and traffic profile** confound the result. Hold them constant or stratify before comparing builds.

### 9.2. Selection Bias: Analyzing Only Records That Have Outcomes

If a parser crashes on complex orders, those records never get a `TOTAL_MATCH` outcome. The rule's PASS/FAIL set then contains only easy-to-parse orders, making the rule look healthier than reality. Separately report:

\[
\mathrm{Coverage}=
\frac{\mathrm{EvaluatedEligibleRecords}}
{\mathrm{ExpectedEligibleRecords}},
\]

and count `PARSE_FAILED/UNKNOWN/NOT_EVALUATED/MISSING` in a separate population bucket. **Never impute unseen records as PASS.**

### 9.3. Collider Bias: Filtering by a Gate Dependent on Multiple Factors

If the investigation dataset is filtered by `published=true`, while publication depends on both **rule outcome** and **time or source**, inspecting only published rows can induce spurious correlations among factors. In RCA, define populations **upstream of outcome-dependent gates**, using raw/evaluation ledgers and explicit rule applicability.

### 9.4. Post-Treatment Bias and Data Leakage

**Never match on `declared_total`, `error_code`, or `quarantine_reason`** if those values are affected by the build under investigation. They are **outputs/evidence**, useful for signature analysis **after** selecting baseline groups, not covariates to lock initially.

**Never use fields "backfilled after a fix" to describe pre-error context.** If b47 adds a normalized discount post-evaluation, matching on the normalized value can distort conclusions.

### 9.5. Simpson's Paradox and Composition Shifts

A pooled FAIL rate can rise solely because a harder source's volume share grew, even if every source individually improved. When comparing two periods:

- Display count, FAIL, PASS, and UNKNOWN **by source/channel/schema/cohort**.
- Compare **fixed cohort sets** or use explicitly stated weighted standardization.
- Never report a single pooled rate in place of all stratifications.
- Verify identical **rule version, eligibility, and reference snapshot**; if those changed, classify as a measurement effect.

### 9.6. Duplicates and Pseudo-Replication

An event retried 10 times is not 10 independent observations. If failures are multiplied by retries, error rates can spike even though **logical order** counts remain unchanged. Distinguish:

~~~text
raw_arrival_key = (source, partition, offset)
logical_order_key = (tenant, order_id, business_version)
evaluation_key = (run_id, logical_order_key, rule_id, policy)
finding_key = (logical_order_key, rule_id, evidence_path)
~~~

Never use `COUNT(*)` on a table joined across multiple line items or findings as the order denominator. If one order has three findings, it remains **one affected order** at order grain.

## 10. Distinguishing Evidence, Hypotheses, and Verified Root Cause

A rigorous investigation has three tiers of evidence:

| Tier | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| **Observation** | WEB/b47 error rate is high; b47 promo `delta=discount` | Build b47 is definitely the cause |
| **Hypothesis** | WEB/b47 total calculation path may skip subtracting discount | All alternatives have been ruled out |
| **Corroborated/Verified Mechanism** | Code/trace proves discount omission; identical-input replay reproduces; fix restores; controls remain unbroken | All other defects stem from the same bug |

### 10.1. Competing Hypotheses List

| Hypothesis | Testable Prediction | Counterexample / Control |
|---|---|---|
| **H1: Promos inherently invalid** | Every channel/build with promo frequently FAILS | WEB/b46 and POS promos all PASS |
| **H2: All b47 orders fail** | WEB/POS, promo/non-promo on b47 FAIL | POS/b47 promo and WEB/b47 non-promo PASS |
| **H3: Only WEB/b47/promo skips discount** | `delta=discount` exclusively in those cases | Signature appears 4/4; needs code/replay |
| **H4: SKU price differs across channels** | Errors vary by SKU/price reference | Exact-match SKU/qty/price across builds, delta tracks discount |
| **H5: New data rule changed formula** | Both b46 and b47 scored differently on same raw | Policy fixed at `TOTAL-V2`; check hash |
| **H6: Currency/scale changed** | Delta scales by 1,000 or currency | VND/units identical; delta equals discount |
| **H7: Manifest/selection bug** | Dropping a subset skews rates | Reconcile expected 24 logical records, 24 evaluations |
| **H8: Event ordering/correction** | Errors cluster in late/unfinalized records | Dataset snapshot fixed; production needs replay |
| **H9: All +1,000 errors also stem from H3** | Delta also equals discount | Discount=0, delta=+1,000; separate family |

### 10.2. Steps Moving Closer to Causal Proof

Using a raw order with promo:

1. **Pin** payload hash, schema, currency, product reference, discount policy, rule policy, timezone, and snapshot.
2. Run through **build b46** in isolation, recording declared/computed amounts and execution trace.
3. Run **the exact same input** through build b47, changing only the build/feature flag under test.
4. Compare outputs and discount branches; locate the code/config diff.
5. Create **fix b47'** implementing discount subtraction; replay promo, non-promo, and negative controls.
6. Demonstrate the fix drives `delta=0` on target cases without breaking controls.
7. Test additional production cases with multiple lines, tax, multiple promos, refunds, and contract currencies.
8. Publish conclusions and boundaries: which build/feature path, from when, and which orders are truly affected.

**Even identical-input replays require care:** differences in environment, reference snapshots, feature flags, or downstream services can prevent two runs from differing solely by build. Record all factors for independent review.

### 10.3. Confidence Tiers and Inference Reporting Format

An RCA report can stratify certainty:

- **OBSERVED:** difference observed, backed by query and record IDs.
- **SUPPORTED_HYPOTHESIS:** multiple controls align, logical signature matches, competing hypotheses tested.
- **REPRODUCED:** identical input/snapshot reproduces the exact bug on the suspected version.
- **VERIFIED_ROOT_CAUSE:** code/config/trace proves the mechanism; fix and regression suite eliminate the error under control.
- **UNRESOLVED:** insufficient evidence or equally plausible competing hypotheses remain.

Never self-assign `VERIFIED_ROOT_CAUSE` from a group-by query alone. In the demo, "b47 WEB drops discount" was **intentionally injected by the fixture generator**, so learners know the data-generation ground truth; **in production, investigators do not have privileged prior knowledge** and must prove it via logs/traces/replays.

## 11. PostgreSQL: Building the 24-Order Dataset at Exact Grain

The SQL examples below use **TEMP TABLEs/VIEWs in a single PostgreSQL session**, without touching production. Use `dq_rca_*` names to avoid colliding with real tables. Build the fixture at the grain of **one logical version of one order**, with no row-multiplying JOINs.

### 11.1. Six Business Templates

~~~sql
CREATE TEMP TABLE dq_rca_templates (
    case_id TEXT PRIMARY KEY,
    sku TEXT NOT NULL,
    qty INTEGER NOT NULL CHECK (qty>0),
    unit_price_vnd BIGINT NOT NULL
        CHECK (unit_price_vnd>=0),
    discount_vnd BIGINT NOT NULL
        CHECK (discount_vnd>=0)
);

INSERT INTO dq_rca_templates
    (case_id,sku,qty,unit_price_vnd,discount_vnd)
VALUES
('c1','A',2, 50000,     0),
('c2','B',1,120000, 10000),
('c3','C',3, 40000,  5000),
('c4','D',1,200000, 20000),
('c5','E',2, 75000, 15000),
('c6','F',1, 90000,     0);
~~~

Verify all discounts are less than or equal to subtotal:

~~~sql
SELECT case_id
FROM dq_rca_templates
WHERE discount_vnd > qty::NUMERIC * unit_price_vnd;
~~~

Expected **0 rows**. This check protects the fixture; production requires discount/tax rules per business contract rather than a single global formula.

### 11.2. Four Base Cohorts

~~~sql
CREATE TEMP TABLE dq_rca_cohorts (
    channel TEXT NOT NULL CHECK (
        channel IN ('WEB','POS')
    ),
    build_id TEXT NOT NULL CHECK (
        build_id IN ('b46','b47')
    ),
    PRIMARY KEY (channel,build_id)
);

INSERT INTO dq_rca_cohorts(channel,build_id)
VALUES
('WEB','b46'),
('WEB','b47'),
('POS','b46'),
('POS','b47');
~~~

### 11.3. Generating 24 Records with Intentionally Injected Defects

~~~sql
CREATE TEMP TABLE dq_rca_orders AS
WITH expanded AS (
    SELECT
        c.channel,
        c.build_id,
        t.case_id,
        t.sku,
        t.qty,
        t.unit_price_vnd,
        t.discount_vnd,
        (
          t.qty::NUMERIC * t.unit_price_vnd
          - t.discount_vnd
        ) AS fixture_expected_vnd
    FROM dq_rca_cohorts AS c
    CROSS JOIN dq_rca_templates AS t
)
SELECT
    channel||'-'||build_id||'-'||case_id
        AS record_id,
    'T1'::TEXT AS tenant_id,
    'SALES_API'::TEXT AS source_system,
    DATE '2026-12-09' AS business_date,
    2::INTEGER AS schema_version,
    'PAID'::TEXT AS business_status,
    'VND'::TEXT AS currency_code,
    'TOTAL-V2'::TEXT AS rule_policy_version,
    channel,build_id,case_id,sku,
    qty,unit_price_vnd,discount_vnd,
    CASE
      WHEN discount_vnd>0 THEN 'PROMO'::TEXT
      ELSE NULL::TEXT
    END AS promo_code,
    CASE
      WHEN channel='WEB'
       AND build_id='b47'
       AND discount_vnd>0
        THEN qty::NUMERIC * unit_price_vnd
      WHEN channel='WEB'
       AND build_id='b46'
       AND case_id='c1'
        THEN fixture_expected_vnd + 1000
      WHEN channel='POS'
       AND case_id='c6'
        THEN fixture_expected_vnd + 1000
      ELSE fixture_expected_vnd
    END AS declared_total_vnd
FROM expanded;

ALTER TABLE dq_rca_orders
    ADD PRIMARY KEY (record_id);
~~~

**Important note on independent oracles:** `fixture_expected_vnd` inside the CTE is solely for generating test data; **never use a producer-supplied expected column as oracle in production**. Checkers/investigators must recompute expected values from raw inputs and an independently confirmed formula. `record_id` is a synthetic row ID, and `case_id` is a **matched-input group code** in the demo, not a business key available in every system.

Check record counts before creating findings:

~~~sql
SELECT
    COUNT(*) AS raw_records,
    COUNT(DISTINCT record_id) AS distinct_records,
    COUNT(DISTINCT channel||'/'||build_id)
      AS cohort_count
FROM dq_rca_orders;
~~~

Expected **24 raw, 24 distinct, 4 cohorts**. In production, expected counts must reconcile against an independent source manifest/broker offsets; `COUNT(*)` on a filtered table does not prove all source records arrived.

## 12. PostgreSQL: Evaluating Rules Without Turning NULL into PASS

### 12.1. Explicit Formula Oracle and Eligibility

~~~sql
CREATE TEMP VIEW dq_rca_evaluations AS
WITH base AS (
    SELECT
        o.*,
        (
          qty::NUMERIC * unit_price_vnd
          - discount_vnd
        ) AS expected_total_vnd,
        COALESCE(
          qty>0
          AND unit_price_vnd>=0
          AND discount_vnd>=0
          AND discount_vnd<=qty::NUMERIC*unit_price_vnd
          AND declared_total_vnd IS NOT NULL
          AND currency_code='VND'
          AND business_status='PAID',
          FALSE
        ) AS rule_eligible
    FROM dq_rca_orders AS o
)
SELECT
    base.*,
    CASE
      WHEN rule_eligible
        THEN declared_total_vnd-expected_total_vnd
      ELSE NULL
    END AS delta_vnd,
    CASE
      WHEN NOT rule_eligible THEN 'NOT_EVALUATED'
      WHEN declared_total_vnd=expected_total_vnd
        THEN 'PASS'
      ELSE 'FAIL'
    END AS rule_outcome
FROM base;
~~~

When `rule_eligible=false`, a record must never slip into PASS if `declared_total_vnd` or `qty` is NULL. In the 24-record fixture, **all records are eligible**.

~~~sql
SELECT
    COUNT(*) AS total_records,
    COUNT(*) FILTER (WHERE rule_eligible)
      AS evaluated_records,
    COUNT(*) FILTER (WHERE rule_outcome='PASS')
      AS passed_records,
    COUNT(*) FILTER (WHERE rule_outcome='FAIL')
      AS failed_records,
    COUNT(*) FILTER (
      WHERE rule_outcome='NOT_EVALUATED'
    ) AS skipped_records
FROM dq_rca_evaluations;
~~~

Expected:

~~~text
total_records=24
evaluated_records=24
passed_records=17
failed_records=7
skipped_records=0
~~~

### 12.2. Do Not Inspect Only the Failure Boolean: Inspect the Delta Amount

~~~sql
SELECT record_id,channel,build_id,case_id,
       sku,qty,unit_price_vnd,discount_vnd,
       declared_total_vnd,expected_total_vnd,
       delta_vnd,rule_outcome
FROM dq_rca_evaluations
WHERE rule_outcome='FAIL'
ORDER BY channel DESC,build_id,case_id;
~~~

Seven failures returned:

| Record ID | Expected | Declared | Delta |
|---|---:|---:|---:|
| WEB-b46-c1 | 100,000 | 101,000 | **+1,000** |
| WEB-b47-c2 | 110,000 | 120,000 | **+10,000** |
| WEB-b47-c3 | 115,000 | 120,000 | **+5,000** |
| WEB-b47-c4 | 180,000 | 200,000 | **+20,000** |
| WEB-b47-c5 | 135,000 | 150,000 | **+15,000** |
| POS-b46-c6 | 90,000 | 91,000 | **+1,000** |
| POS-b47-c6 | 90,000 | 91,000 | **+1,000** |

Sum of discrepancies in the synthetic dataset:

\[
10{,}000+5{,}000+20{,}000+15{,}000
+1{,}000+1{,}000+1{,}000
=\boxed{53{,}000\ \mathrm{VND}}.
\]

This sum is **solely an illustrative value across 24 records**; never interpret it as financial loss, revenue, or a production impact estimate. In production, verify downstream usage, source authority, tax/discount/refund logic, and corrected record counts before calculating impact.

## 13. PostgreSQL: Stratify Instead of Comparing Dissimilar Lists

### 13.1. FAIL Rate by Channel and Build

~~~sql
SELECT
    channel,build_id,
    COUNT(*) AS evaluated_count,
    COUNT(*) FILTER (
      WHERE rule_outcome='FAIL'
    ) AS failed_count,
    COUNT(*) FILTER (
      WHERE rule_outcome='PASS'
    ) AS passed_count,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE rule_outcome='FAIL'
      ) / NULLIF(
        COUNT(*) FILTER (
          WHERE rule_outcome IN ('PASS','FAIL')
        ),0
      ),2
    ) AS fail_rate_pct
FROM dq_rca_evaluations
GROUP BY channel,build_id
ORDER BY channel DESC,build_id;
~~~

Result:

~~~text
WEB b46  evaluated=6 fail=1 pass=5  fail_pct=16.67
WEB b47  evaluated=6 fail=4 pass=2  fail_pct=66.67
POS b46  evaluated=6 fail=1 pass=5  fail_pct=16.67
POS b47  evaluated=6 fail=1 pass=5  fail_pct=16.67
~~~

In the dataset, `evaluated_count` equals the raw cohort count because there are zero `UNKNOWN` or `NOT_EVALUATED` records. Production should also display **expected input / eligible / evaluated / unknown / missing** without assuming complete coverage.

### 13.2. Adding Promo Factor into Stratification

~~~sql
SELECT
    channel,build_id,
    (discount_vnd>0) AS has_promo,
    COUNT(*) AS n,
    COUNT(*) FILTER (
      WHERE rule_outcome='FAIL'
    ) AS fail_n,
    COUNT(*) FILTER (
      WHERE rule_outcome='PASS'
    ) AS pass_n,
    ROUND(
      100.0 * COUNT(*) FILTER (
        WHERE rule_outcome='FAIL'
      ) / NULLIF(
        COUNT(*) FILTER (
          WHERE rule_outcome IN ('PASS','FAIL')
        ),0
      ),2
    ) AS fail_pct
FROM dq_rca_evaluations
GROUP BY channel,build_id,(discount_vnd>0)
ORDER BY channel DESC,build_id,has_promo DESC;
~~~

Within `has_promo=true`, results are:

~~~text
WEB b46 n=4 fail=0 pass=4  fail_pct=0.00
WEB b47 n=4 fail=4 pass=0  fail_pct=100.00
POS b46 n=4 fail=0 pass=4  fail_pct=0.00
POS b47 n=4 fail=0 pass=4  fail_pct=0.00
~~~

Never label a cohort from a percentage alone. Every row on an RCA dashboard must display **numerator, denominator, policy, timestamp, and stratification criteria**. At `n=4`, 100% is a signal to investigate thoroughly, not a guaranteed forecast for future events.

### 13.3. Sampling Failed and Control PASS Records Without Line-Level JOIN Duplication

~~~sql
SELECT
    record_id,channel,build_id,case_id,
    (discount_vnd>0) AS has_promo,
    expected_total_vnd,declared_total_vnd,delta_vnd,
    rule_outcome
FROM dq_rca_evaluations
WHERE tenant_id='T1'
  AND business_date=DATE '2026-12-09'
  AND schema_version=2
  AND business_status='PAID'
  AND currency_code='VND'
  AND rule_policy_version='TOTAL-V2'
  AND rule_outcome IN ('PASS','FAIL')
ORDER BY channel DESC,build_id,case_id;
~~~

If data spans multiple line items, compute **per-order eligible/expected/declared** before sampling. Do not `INNER JOIN` from failed records to a findings table and use `COUNT(*)` as record count, because a record with multiple findings gets multiplied.

## 14. PostgreSQL: Pairing Old/New on Background Covariates

### 14.1. Matched Pairs View on Identical Business Inputs

In the fixture, `case_id` indicates two records share the **same transaction template**. The query still checks all covariates to illustrate safe matching:

~~~sql
CREATE TEMP VIEW dq_rca_matched_pairs AS
SELECT
    old.channel,
    old.case_id,
    old.record_id AS old_record_id,
    newer.record_id AS new_record_id,
    old.tenant_id,
    old.sku,
    old.qty,
    old.unit_price_vnd,
    old.discount_vnd,
    old.expected_total_vnd,
    old.declared_total_vnd AS old_declared_vnd,
    newer.declared_total_vnd AS new_declared_vnd,
    old.delta_vnd AS old_delta_vnd,
    newer.delta_vnd AS new_delta_vnd,
    old.rule_outcome AS old_outcome,
    newer.rule_outcome AS new_outcome,
    newer.delta_vnd-old.delta_vnd
      AS change_in_delta_vnd
FROM dq_rca_evaluations AS old
JOIN dq_rca_evaluations AS newer
  ON newer.channel=old.channel
 AND newer.case_id=old.case_id
 AND newer.tenant_id=old.tenant_id
 AND newer.source_system=old.source_system
 AND newer.business_date=old.business_date
 AND newer.schema_version=old.schema_version
 AND newer.business_status=old.business_status
 AND newer.currency_code=old.currency_code
 AND newer.rule_policy_version=old.rule_policy_version
 AND newer.sku=old.sku
 AND newer.qty=old.qty
 AND newer.unit_price_vnd=old.unit_price_vnd
 AND newer.discount_vnd=old.discount_vnd
WHERE old.build_id='b46'
  AND newer.build_id='b47'
  AND old.rule_eligible
  AND newer.rule_eligible;
~~~

There are **12 matched pairs**: six WEB, six POS. In reality, matching across this many business attributes can yield 0 or multiple controls per record. Verify **pair key uniqueness and control counts** rather than assuming every JOIN produces a 1:1 pair.

### 14.2. Selecting Only the Four WEB Promo Pairs

~~~sql
SELECT
    case_id,old_record_id,new_record_id,
    discount_vnd,expected_total_vnd,
    old_declared_vnd,new_declared_vnd,
    old_delta_vnd,new_delta_vnd,
    old_outcome,new_outcome,
    change_in_delta_vnd
FROM dq_rca_matched_pairs
WHERE channel='WEB'
  AND discount_vnd>0
ORDER BY case_id;
~~~

Expected:

| Case | Old outcome | New outcome | Old delta | New delta | Change |
|---|---|---|---:|---:|---:|
| c2 | PASS | FAIL | 0 | +10,000 | +10,000 |
| c3 | PASS | FAIL | 0 | +5,000 | +5,000 |
| c4 | PASS | FAIL | 0 | +20,000 | +20,000 |
| c5 | PASS | FAIL | 0 | +15,000 | +15,000 |

### 14.3. Outcome Transitions and Total Discrepancy

~~~sql
SELECT
    channel,
    (discount_vnd>0) AS has_promo,
    COUNT(*) AS matched_n,
    COUNT(*) FILTER (
      WHERE old_outcome='PASS'
        AND new_outcome='FAIL'
    ) AS pass_to_fail_n,
    COUNT(*) FILTER (
      WHERE old_outcome='FAIL'
        AND new_outcome='PASS'
    ) AS fail_to_pass_n,
    COUNT(*) FILTER (
      WHERE old_outcome='FAIL'
        AND new_outcome='FAIL'
    ) AS fail_to_fail_n,
    SUM(change_in_delta_vnd) AS sum_delta_change_vnd
FROM dq_rca_matched_pairs
GROUP BY channel,(discount_vnd>0)
ORDER BY channel DESC,has_promo DESC;
~~~

For **WEB/promo**, `matched_n=4`, `pass_to_fail_n=4`, `fail_to_pass_n=0`, total delta change **+50,000**. For **POS/promo**, `matched_n=4`, all old/new PASS, change **0**. In WEB/non-promo, one `FAIL→PASS` (c1) comes from the unrelated defect family; never use that to dismiss the promo evidence.

### 14.4. Proving No Pairs Were Multiplied by the JOIN

~~~sql
SELECT channel,case_id,COUNT(*) AS pair_rows
FROM dq_rca_matched_pairs
GROUP BY channel,case_id
HAVING COUNT(*)<>1;
~~~

Expected **0 rows**. If a template had three records in b46 and one in b47, the `JOIN` would emit three pairs. In that case, choose explicit 1:1 matching logic, define cluster/weighting rules, or retain tagged multiple controls—never blindly compute `SUM(change_in_delta)` as if pairs were independent.

### 14.5. Limitations of "Matching on Case ID" in Production

`case_id` is a **demo-constructed template label**. In production, distinct orders might not share identical SKU/qty/discount for exact matching. In that case:

- Choose **matching variables known before the total is computed**.
- Enforce **cohort constraints** before computing distances.
- Preserve `failed_record_id → matched_pass_record_ids` mappings and scores.
- Audit unmatched failures; never drop them from the RCA denominator.
- Inspect score/covariate balance and run sensitivity checks.
- Do not treat two versions of the same order ID as independent observations.

Running one raw event through two builds in a sandbox is a **paired replay test**, not a natural control representative of the entire source. State the comparison type explicitly.

## 15. PostgreSQL: Automatically Grouping Errors by Signature

A finding is far more actionable when it captures the **relationship between the erroneous value and a business quantity**. In the example, "declared total exceeds expected by exactly the discount" is a specific signature.

~~~sql
CREATE TEMP VIEW dq_rca_signatures AS
SELECT
    e.*,
    CASE
      WHEN rule_outcome='PASS'
        THEN 'NO_MISMATCH'
      WHEN rule_outcome<>'FAIL'
        THEN 'NOT_CLASSIFIABLE'
      WHEN discount_vnd>0
       AND delta_vnd=discount_vnd
        THEN 'DELTA_EQUALS_DISCOUNT'
      ELSE 'OTHER_DELTA'
    END AS error_signature
FROM dq_rca_evaluations AS e;
~~~

~~~sql
SELECT
    channel,build_id,error_signature,
    COUNT(*) AS n,
    SUM(delta_vnd) AS sum_delta_vnd
FROM dq_rca_signatures
WHERE rule_outcome='FAIL'
GROUP BY channel,build_id,error_signature
ORDER BY channel DESC,build_id,error_signature;
~~~

Expected:

| Channel | Build | Signature | Count | Sum delta |
|---|---|---|---:|---:|
| WEB | b46 | OTHER_DELTA | 1 | +1,000 |
| WEB | b47 | DELTA_EQUALS_DISCOUNT | 4 | +50,000 |
| POS | b46 | OTHER_DELTA | 1 | +1,000 |
| POS | b47 | OTHER_DELTA | 1 | +1,000 |

Separating the **4 discount-signature records** from the **3 `+1,000` errors** splits the incident into distinct investigation branches with plausible mechanisms. This is **heuristic grouping**, not causal confirmation; a different bug could coincidentally yield a delta matching the discount, especially in small samples.

### 15.1. Self-Check Counterexamples

~~~sql
SELECT record_id,channel,build_id,
       discount_vnd,delta_vnd
FROM dq_rca_signatures
WHERE error_signature='DELTA_EQUALS_DISCOUNT'
  AND NOT (
    channel='WEB'
    AND build_id='b47'
    AND discount_vnd>0
  );
~~~

In the sample, this query returns **0 rows**. Yet if production reveals records outside WEB/b47 matching the signature, **reopen the hypothesis**, analyze missing conditions, and never silently filter out counterexamples.

### 15.2. Caution When Using Relative Discrepancy Ratios

Computing `delta/expected_total` gives a relative error ratio, yet if `expected_total=0` you must report **N/A or apply a dedicated rule**; never divide by zero. When amounts exceed `BIGINT`, use `NUMERIC` or a decimal type with verified precision/range. Never use binary floating point for **exact-to-VND** equality checks when the contract demands exactness.

## 16. PostgreSQL: Illustrative DiD, Manifest, and Non-Loss Checks

### 16.1. Computing Promo DiD While Explicitly Stating Its Descriptive Nature

~~~sql
WITH promo_rates AS (
    SELECT
        channel,build_id,
        AVG(
          CASE WHEN rule_outcome='FAIL'
            THEN 1.0 ELSE 0.0
          END
        ) AS fail_rate
    FROM dq_rca_evaluations
    WHERE discount_vnd>0
      AND rule_outcome IN ('PASS','FAIL')
    GROUP BY channel,build_id
),
changes AS (
    SELECT
        channel,
        MAX(fail_rate) FILTER (
          WHERE build_id='b47'
        ) -
        MAX(fail_rate) FILTER (
          WHERE build_id='b46'
        ) AS build_change
    FROM promo_rates
    GROUP BY channel
)
SELECT ROUND(
    100.0 * (
      MAX(build_change) FILTER (WHERE channel='WEB')
      -
      MAX(build_change) FILTER (WHERE channel='POS')
    ),2
) AS did_promo_percentage_points
FROM changes;
~~~

The result is **100.00 percentage points** in the **synthetic fixture**. Always display group counts alongside this metric and avoid interpreting it as a statistical estimate or proven causal effect.

### 16.2. Independent Manifest and Under-Covered Cohorts

In production, expected order counts must come from a source manifest/ledger. The table below **simulates an independent manifest** to illustrate reconciliation; it must never be generated by the output checker itself.

~~~sql
CREATE TEMP TABLE dq_rca_manifest (
    channel TEXT NOT NULL,
    build_id TEXT NOT NULL,
    expected_orders INTEGER NOT NULL
        CHECK (expected_orders>=0),
    manifest_version TEXT NOT NULL,
    PRIMARY KEY (channel,build_id)
);

INSERT INTO dq_rca_manifest
    (channel,build_id,expected_orders,manifest_version)
VALUES
('WEB','b46',6,'manifest-v1'),
('WEB','b47',6,'manifest-v1'),
('POS','b46',6,'manifest-v1'),
('POS','b47',6,'manifest-v1');
~~~

Reconcile both **record counts** and **rule coverage**:

~~~sql
WITH received AS (
    SELECT channel,build_id,
           COUNT(*) AS received_orders,
           COUNT(DISTINCT record_id)
             AS unique_orders
    FROM dq_rca_orders
    GROUP BY channel,build_id
),
evaluated AS (
    SELECT channel,build_id,
           COUNT(*) AS evaluation_rows,
           COUNT(DISTINCT record_id)
             AS distinct_evaluated_orders,
           COUNT(*) FILTER (
             WHERE rule_outcome IN ('PASS','FAIL')
           ) AS terminal_rule_results
    FROM dq_rca_evaluations
    GROUP BY channel,build_id
)
SELECT
    m.channel,m.build_id,m.expected_orders,
    COALESCE(r.received_orders,0) AS received_orders,
    COALESCE(r.unique_orders,0) AS unique_orders,
    COALESCE(e.evaluation_rows,0) AS evaluation_rows,
    COALESCE(e.distinct_evaluated_orders,0)
      AS distinct_evaluated_orders,
    COALESCE(e.terminal_rule_results,0)
      AS terminal_rule_results
FROM dq_rca_manifest AS m
LEFT JOIN received AS r
  ON r.channel=m.channel
 AND r.build_id=m.build_id
LEFT JOIN evaluated AS e
  ON e.channel=m.channel
 AND e.build_id=m.build_id
ORDER BY m.channel DESC,m.build_id;
~~~

All four cohorts expect **6/6/6/6/6** across the count columns. Yet counts alone **do not prove set equality** if missing records offset duplicates. Production should check **source keys, record versions, broker offsets, payload hashes, and expected logical rule keys**, while tracking unknown/`NOT_EVALUATED`.

### 16.3. SQL Guards Against Accidental Denominator Drift

~~~sql
-- Each record must have exactly one TOTAL_MATCH evaluation
-- per policy/snapshot within the fixture scope.
SELECT record_id,COUNT(*) AS n
FROM dq_rca_evaluations
GROUP BY record_id
HAVING COUNT(*)<>1;
~~~

Expected **0 rows**.

~~~sql
-- No record in raw scope may vanish from the evaluation view.
SELECT o.record_id
FROM dq_rca_orders AS o
LEFT JOIN dq_rca_evaluations AS e
  ON e.record_id=o.record_id
WHERE e.record_id IS NULL;
~~~

Expected **0 rows**.

~~~sql
-- Every outcome must belong to the taxonomy and share the same policy.
SELECT record_id,rule_policy_version,rule_outcome
FROM dq_rca_evaluations
WHERE rule_policy_version<>'TOTAL-V2'
   OR rule_outcome NOT IN (
     'PASS','FAIL','NOT_EVALUATED'
   )
   OR rule_outcome IS NULL;
~~~

Expected **0 rows**.

### 16.4. Self-Check of Monetary Sums in the Synthetic Scope

~~~sql
SELECT
    COUNT(*) AS n,
    SUM(expected_total_vnd) AS expected_sum_vnd,
    SUM(declared_total_vnd) AS declared_sum_vnd,
    SUM(delta_vnd) AS delta_sum_vnd,
    COUNT(*) FILTER (WHERE delta_vnd<>0)
      AS mismatched_records
FROM dq_rca_evaluations;
~~~

Illustrative output:

~~~text
n=24
expected_sum_vnd=2920000
declared_sum_vnd=2973000
delta_sum_vnd=53000
mismatched_records=7
~~~

This is a **fixture test invariant**, not revenue accounting or a loss estimate. Real data involving taxes, stacked discounts, and refunds/cancellations requires explicit formula and currency definitions before summing.

## 17. Testing Conclusion Robustness Across Expanded Contexts

A credible hypothesis must survive **reasonable scope-expansion checks**:

| Verification Change | What to Verify | Risk If Skipped |
|---|---|---|
| Hold source/tenant/currency, vary date | Does signature persist across rollout window? | Temporal confounding |
| Hold WEB/b47/promo, vary SKU | Does bug affect entire promo path or just one product group? | SKU-specific bug |
| Hold WEB/b47, vary lines/order | Do single-line vs. multi-line orders differ? | Aggregation path bug |
| Hold WEB/promo, vary build | b46 vs. b47 vs. patched b47' | Failing to isolate faulty version |
| Hold b47/promo, vary channel | WEB vs. POS vs. APP | Failing to isolate channel path |
| Hold input, vary policy version | Producer defect or rule change? | Checker false positives |
| Hold rule, vary reference snapshot | Did price authority change? | Accuracy vs. consistency |
| Cohort by processing time vs. event time | Were late events misbucketed? | Time-window error |
| Include parse/UNKNOWN records | Did coverage drop in "hard" segments? | Selection bias |
| Deduplicate retries/corrections properly | Does FAIL trend remain? | Duplicate inflation |

### 17.1. Investigating an Event That May Have Multiple Causes

A single record can simultaneously have `TOTAL_MISMATCH`, `INVALID_CURRENCY`, and `MISSING_REFERENCE`. In RCA:

- Retain the **original finding** of each eligible rule.
- Do not turn a mismatch into "SKU price proven wrong" without checking the source-of-truth.
- One build change may emit multiple failure signatures; group by mechanism.
- One parent defect can leave many child rules `NOT_EVALUATED`; do not multiply them into multiple data defects.
- Prioritize severity by **impact** and **risk of faulty downstream decisions**, not count alone.

### 17.2. "No Difference Found" Must Also Be Reported

If matched controls exhibit FAIL rates similar to the affected group, the exposure hypothesis may be wrong or matching may lack sensitivity. Never declare "no cause exists" just because a comparison found no difference. Report **power/sample size, unmatched rate, error signature, time lag, rule coverage, and alternative hypotheses**. Small groups may simply lack power to rule out moderate effects.

## 18. Java 17: Independent Data Verification, Matching, and Error Signatures

The Java 17 example below uses **only JDK 17** with no external dependencies. Its input matches the SQL synthetic fixtures at **one-order grain**. All monetary values use **exact `long` VND** with `Math.multiplyExact` and `Math.subtractExact` to catch overflow instead of `double`.

In production, switch to `BigDecimal` or database decimals with defined precision/scale when currency has fractional units or multiple currencies exist. The program intentionally synthesizes faulty records; **it is not a validator authorized for real payment processing**.

### 18.1. `MatchedRootCauseDemo.java` Program

~~~java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

public final class MatchedRootCauseDemo {

    record Template(
        String caseId,
        String sku,
        int quantity,
        long unitPriceVnd,
        long discountVnd
    ) {}

    record Context(
        String channel,
        String buildId
    ) {}

    record Order(
        String recordId,
        String tenant,
        String source,
        LocalDate businessDate,
        int schemaVersion,
        String businessStatus,
        String currency,
        String rulePolicy,
        String channel,
        String buildId,
        String caseId,
        String sku,
        int quantity,
        long unitPriceVnd,
        long discountVnd,
        long declaredTotalVnd
    ) {
        long expectedTotalVnd() {
            long subtotal = Math.multiplyExact(
                (long) quantity,unitPriceVnd);
            return Math.subtractExact(
                subtotal,discountVnd);
        }

        long deltaVnd() {
            return Math.subtractExact(
                declaredTotalVnd,expectedTotalVnd());
        }

        boolean eligible() {
            if (quantity<=0 || unitPriceVnd<0
                || discountVnd<0
                || !"VND".equals(currency)
                || !"PAID".equals(businessStatus)) {
                return false;
            }

            long subtotal = Math.multiplyExact(
                (long)quantity,unitPriceVnd);
            return discountVnd<=subtotal;
        }

        boolean failed() {
            if (!eligible()) {
                throw new IllegalStateException(
                    "NOT_EVALUATED: "+recordId);
            }
            return deltaVnd()!=0;
        }

        boolean promo() {
            return discountVnd>0;
        }
    }

    record MatchKey(
        String tenant,
        String source,
        LocalDate businessDate,
        int schemaVersion,
        String businessStatus,
        String currency,
        String rulePolicy,
        String channel,
        String caseId,
        String sku,
        int quantity,
        long unitPriceVnd,
        long discountVnd
    ) {}

    static List<Template> templates() {
        return List.of(
            new Template("c1","A",2,50000,0),
            new Template("c2","B",1,120000,10000),
            new Template("c3","C",3,40000,5000),
            new Template("c4","D",1,200000,20000),
            new Template("c5","E",2,75000,15000),
            new Template("c6","F",1,90000,0)
        );
    }

    static List<Context> contexts() {
        return List.of(
            new Context("WEB","b46"),
            new Context("WEB","b47"),
            new Context("POS","b46"),
            new Context("POS","b47")
        );
    }

    static List<Order> fixtures() {
        List<Order> out = new ArrayList<>();

        for (Context c : contexts()) {
            for (Template t : templates()) {
                long subtotal = Math.multiplyExact(
                    (long)t.quantity(),t.unitPriceVnd());
                long expected = Math.subtractExact(
                    subtotal,t.discountVnd());

                long declared = expected;

                if ("WEB".equals(c.channel())
                    && "b47".equals(c.buildId())
                    && t.discountVnd()>0) {
                    // Mutant: drop discount on WEB/b47 branch.
                    declared = subtotal;

                } else if ("WEB".equals(c.channel())
                    && "b46".equals(c.buildId())
                    && "c1".equals(t.caseId())) {
                    declared = Math.addExact(expected,1000);

                } else if ("POS".equals(c.channel())
                    && "c6".equals(t.caseId())) {
                    declared = Math.addExact(expected,1000);
                }

                String id = c.channel()+"-"
                    +c.buildId()+"-"+t.caseId();

                out.add(new Order(
                    id,
                    "T1",
                    "SALES_API",
                    LocalDate.of(2026,12,9),
                    2,
                    "PAID",
                    "VND",
                    "TOTAL-V2",
                    c.channel(),
                    c.buildId(),
                    t.caseId(),
                    t.sku(),
                    t.quantity(),
                    t.unitPriceVnd(),
                    t.discountVnd(),
                    declared
                ));
            }
        }

        return List.copyOf(out);
    }

    static MatchKey key(Order o) {
        return new MatchKey(
            o.tenant(),
            o.source(),
            o.businessDate(),
            o.schemaVersion(),
            o.businessStatus(),
            o.currency(),
            o.rulePolicy(),
            o.channel(),
            o.caseId(),
            o.sku(),
            o.quantity(),
            o.unitPriceVnd(),
            o.discountVnd()
        );
    }

    static void assertEqual(
        long actual,long expected,String label
    ) {
        if (actual!=expected) {
            throw new AssertionError(
                label+": expected "+expected
                +", actual "+actual);
        }
    }

    static double promoFailRate(
        List<Order> input,
        String channel,
        String buildId
    ) {
        long n=0;
        long failed=0;

        for (Order o : input) {
            if (o.channel().equals(channel)
                && o.buildId().equals(buildId)
                && o.promo()) {
                n++;
                if (o.failed()) failed++;
            }
        }

        if (n==0) {
            throw new IllegalStateException(
                "No comparable promo records");
        }

        return (double)failed/n;
    }

    public static void main(String[] args) {
        List<Order> rows = fixtures();
        int nFail=0;
        long expectedSum=0;
        long declaredSum=0;

        for (Order o : rows) {
            if (!o.eligible()) {
                throw new AssertionError(
                    "Fixture should be eligible: "+o.recordId());
            }

            if (o.failed()) nFail++;

            expectedSum = Math.addExact(
                expectedSum,o.expectedTotalVnd());
            declaredSum = Math.addExact(
                declaredSum,o.declaredTotalVnd());
        }

        assertEqual(rows.size(),24,"raw count");
        assertEqual(nFail,7,"fail count");
        assertEqual(expectedSum,2920000,"expected total");
        assertEqual(declaredSum,2973000,"declared total");

        System.out.printf(Locale.ROOT,
            "raw=%d fail=%d pass=%d "+
            "expected_sum_vnd=%d declared_sum_vnd=%d%n",
            rows.size(),nFail,rows.size()-nFail,
            expectedSum,declaredSum);

        for (Context c : contexts()) {
            int count=0;
            int fail=0;

            for (Order o : rows) {
                if (o.channel().equals(c.channel())
                    && o.buildId().equals(c.buildId())) {
                    count++;
                    if (o.failed()) fail++;
                }
            }

            assertEqual(count,6,"cohort size");

            System.out.printf(Locale.ROOT,
                "%s %s n=%d fail=%d pass=%d "+
                "fail_pct=%.2f%n",
                c.channel(),c.buildId(),
                count,fail,count-fail,
                100.0*fail/count);
        }

        Map<MatchKey,Order> before = new HashMap<>();
        Map<MatchKey,Order> after = new HashMap<>();

        for (Order o : rows) {
            Map<MatchKey,Order> target =
                "b46".equals(o.buildId()) ? before : after;

            Order replaced = target.put(key(o),o);
            if (replaced!=null) {
                throw new AssertionError(
                    "Duplicate matched key: "+o.recordId());
            }
        }

        assertEqual(before.size(),12,"before keys");
        assertEqual(after.size(),12,"after keys");

        int matched=0;
        int webPromoPairs=0;
        int webPromoPassToFail=0;
        long webPromoDelta=0;
        int posPromoPairs=0;
        int posPromoPassToFail=0;
        long posPromoDelta=0;

        for (Map.Entry<MatchKey,Order> entry
             : before.entrySet()) {
            MatchKey k=entry.getKey();
            Order old=entry.getValue();
            Order newer=after.get(k);

            if (newer==null) {
                throw new AssertionError(
                    "Missing new control for "+old.recordId());
            }
            matched++;

            long change=Math.subtractExact(
                newer.deltaVnd(),old.deltaVnd());

            if (k.discountVnd()>0 && k.channel().equals("WEB")) {
                webPromoPairs++;
                webPromoDelta=Math.addExact(
                    webPromoDelta,change);

                if (!old.failed() && newer.failed()) {
                    webPromoPassToFail++;
                }

                assertEqual(
                    change,k.discountVnd(),
                    "WEB promo delta signature");

            } else if (k.discountVnd()>0
                && k.channel().equals("POS")) {
                posPromoPairs++;
                posPromoDelta=Math.addExact(
                    posPromoDelta,change);

                if (!old.failed() && newer.failed()) {
                    posPromoPassToFail++;
                }
            }
        }

        assertEqual(matched,12,"matched pairs");
        assertEqual(webPromoPairs,4,"WEB promo pairs");
        assertEqual(webPromoPassToFail,4,"WEB promo flips");
        assertEqual(webPromoDelta,50000,"WEB promo extra");
        assertEqual(posPromoPairs,4,"POS promo pairs");
        assertEqual(posPromoPassToFail,0,"POS promo flips");
        assertEqual(posPromoDelta,0,"POS promo extra");

        int otherFailures=0;
        long otherDelta=0;

        for (Order o : rows) {
            boolean promoSignature=o.failed()
                && o.discountVnd()>0
                && o.deltaVnd()==o.discountVnd();

            if (o.failed() && !promoSignature) {
                otherFailures++;
                otherDelta=Math.addExact(
                    otherDelta,o.deltaVnd());
            }
        }

        assertEqual(otherFailures,3,"other failures");
        assertEqual(otherDelta,3000,"other delta");

        double did=100.0*(
            (promoFailRate(rows,"WEB","b47")
             -promoFailRate(rows,"WEB","b46"))
            -
            (promoFailRate(rows,"POS","b47")
             -promoFailRate(rows,"POS","b46"))
        );

        System.out.printf(Locale.ROOT,
            "matched=%d "+
            "web_promo_pairs=%d web_pass_to_fail=%d "+
            "web_delta_change_vnd=%d "+
            "pos_promo_pairs=%d pos_pass_to_fail=%d "+
            "pos_delta_change_vnd=%d%n",
            matched,
            webPromoPairs,webPromoPassToFail,webPromoDelta,
            posPromoPairs,posPromoPassToFail,posPromoDelta);

        System.out.printf(Locale.ROOT,
            "other_fail_count=%d other_delta_vnd=%d "+
            "promo_did_pp=%.2f%n",
            otherFailures,otherDelta,did);

        if (Math.abs(did-100.0)>0.000001) {
            throw new AssertionError(
                "Unexpected synthetic promo DiD");
        }
    }
}
~~~

### 18.2. Expected Output

~~~text
raw=24 fail=7 pass=17 expected_sum_vnd=2920000 declared_sum_vnd=2973000
WEB b46 n=6 fail=1 pass=5 fail_pct=16.67
WEB b47 n=6 fail=4 pass=2 fail_pct=66.67
POS b46 n=6 fail=1 pass=5 fail_pct=16.67
POS b47 n=6 fail=1 pass=5 fail_pct=16.67
matched=12 web_promo_pairs=4 web_pass_to_fail=4 web_delta_change_vnd=50000 pos_promo_pairs=4 pos_pass_to_fail=0 pos_delta_change_vnd=0
other_fail_count=3 other_delta_vnd=3000 promo_did_pp=100.00
~~~

The program contains assertions protecting counts, currency arithmetic, and matched key uniqueness. A CI run could use them as **regression checks**; in STEP 4 of this module, this is **example code for learning**, not yet executed or verified by a test runner.

### 18.3. Limitations and Extending Java for Real Data

- Code builds synthetic records knowing the bug-injection rules ahead of time; **real investigations must not use a generator as oracle**.
- Real inputs require parsers with schema/version validation and immutable raw inputs; never drop unparseable records from the manifest.
- For large monetary amounts or currencies with fractional units, use `BigDecimal` with defined precision/scale policies or DB decimals.
- Use `Math.*Exact` to catch overflow; an overflow exception must be a **validation/error condition**, never turned into PASS.
- When a matched key has multiple controls, `Map.put` in the demo flags duplicates; production needs explicit 1:1/weighted/clustered matching, never silent overwrites.
- Never use `double` for money; Java floating-point percentages are solely for **displaying KPIs**.
- If data arrives late or gets corrected, keys must include appropriate logical versions/input snapshots/run policies; never compare current against historical without as-of.
- Reference truths/price lists from authoritative sources must be pinned in time to distinguish **consistency** from **accuracy**.
- 24 synthetic records are insufficient to assert true error frequency or production monetary impact.

## 19. Separating Source Defects, Reference Defects, and Checker Defects

In root cause analysis, "record failed" is a **measured observation**, not synonymous with "the producer generated a wrong value". At least four layers can generate a finding:

| Layer | Defect Mechanism | Distinguishing Signal |
|---|---|---|
| **Producer/transform** | Omitted discount, wrong currency, wrong field mapping | Raw/event trace already carries wrong value |
| **Reference authority** | Expired price master, changed effective-date logic | Source values self-consistent yet differ from ledger/master |
| **Quality checker** | Faulty formula/NULL semantics, schema/rule version drift | Replay via independent oracle disagrees with checker |
| **Orchestration/observability** | Missing partition, duplication, stale result | Manifest/evaluation keys mismatch |

### 19.1. Consistency Is Not Accuracy

Suppose the source sends:

~~~text
qty=2
unit_price_vnd=100000
discount_vnd=20000
declared_total_vnd=180000
~~~

Under the internal formula, the record **PASSES TOTAL_MATCH** since `2×100000−20000=180000`. Yet if the invoice confirms the true unit price is `90000`, the actual amount must be checked per policy. **Never conclude accuracy solely from internal sums.** To verify accuracy:

1. Identify the authoritative source: valid invoice/contract/ledger/price-list.
2. Select `reference_snapshot_id` by **business event time/as-of**, never defaulting to "latest price list".
3. Compare qty, unit price, discount, tax, currency, and rounding.
4. Distinguish faulty source fields from **stale references**.
5. Record provenance, conflict resolution, reviewer, and verification limits.

### 19.2. A Record Pair Must Share Measurement Reliability

If a FAIL record was scored under policy `TOTAL-V2` while its PASS control used `TOTAL-V1` with a different formula (e.g., pre-discount), they **do not share the same outcome definition**. Two valid options:

- **Re-evaluate both** under the new policy applicable to the same schema and eligible records, preserving historical records.
- Or **keep the two policy cohorts separate**, concluding only after proving semantic equivalence.

Never convert PASS labels to FAIL via a query ignoring policy version. A policy change can spike error rates even when source data is unchanged.

### 19.3. A Single Source Defect Can Cause Multiple Rules to FAIL

For instance, a `discount_vnd` sent as a string causes:

- `VALIDITY_DISCOUNT_TYPE=FAIL`.
- `TOTAL_MATCH=NOT_EVALUATED` because exact arithmetic cannot run.
- `ACCURACY_PRICE=UNKNOWN` if master is experiencing an outage.
- Overall order quality gate may FAIL due to the type rule.

These **are not three independent root causes**. During RCA, locate the **evidence-backed finding closest to the source** and represent propagation/dependencies—never delete other rules' evidence, yet do not count them as three faulty records.

## 20. Temporal Comparison: Rollout, Source Close, and Data Shifts

Failed records can appear after a deploy for many reasons: build bugs, new sources, shifting workloads, schema changes, rule changes, or incomplete periods. To distinguish them, use timelines tying together both **event time** and **processing time**:

~~~mermaid
flowchart LR
  A["T0: b46 stable + baseline"] --> B["T1: canary rollout b47"]
  B --> C["T2: first anomalies + metrics"]
  C --> D["T3: source close / watermark"]
  D --> E["T4: matched RCA + replay"]
  E --> F["T5: patch + regression"]
  F --> G["T6: revalidate + monitor recurrence"]
~~~

### 20.1. Never Use Ingest Time as Business Time

An order with `event_at=2026-12-08 23:58+07` and `ingested_at=2026-12-09 00:05+07` may belong to **business date 2026-12-08**, not 2026-12-09. Using ingest date to compare before/after rollout without checking event-time/watermark can misassign old-build orders into the new cohort.

Store simultaneously:

~~~text
business_event_at
ingested_at
evaluated_at
published_at
business_date_timezone
source_close_time
window_cutoff
late_arrival_policy
source_build_id_from_producer
rule_engine_build_id
~~~

### 20.2. Detecting Rollout Effects and Lag

A temporal comparison runbook should:

- Analyze **before/after on identically structured cohorts** with sufficient volume.
- Link `first_seen` failures to **deploy/change/feature-flag activation** per instance/shard.
- Verify rollback genuinely moved all traffic back to the prior build.
- Check whether late arrivals and delayed evaluation blurred defect onset.
- Never alter date/baseline definitions after seeing results just to sharpen contrast.
- Include negative controls (channels not hitting the suspected code path).
- Include positive controls / golden replays with known values.

If deployment coincides with a promo-heavy marketing campaign, simple "before/after" comparisons mix **build effects** and **traffic composition effects**. Compare within the exact same promo context, like c2–c5 in the demo.

## 21. From Signature to Impact Scope and Prioritization

### 21.1. Affected Population Differs from Finding Count

You can have thousands of findings yet only 100 affected orders, or one parent defect leaving a thousand child records unevaluable. When reporting impact, separate:

~~~text
total_expected_input_records
total_observed_input_records
total_eligible_for_rule
total_evaluated_for_rule
total_failed_records
total_distinct_affected_business_entities
total_findings
total_reprocessed_or_corrected_entities
total_published_affected_entities
unknown_or_unverified_entities
~~~

Entities with multiple raw versions or evaluations require a **canonical current version** policy and **historical as-of views**. Do not add both a superseded bad version and the corrected version of the same business order into the current denominator.

### 21.2. Distinguishing Counts, Potential Impact, and Confirmed Loss

In the **synthetic fixture**:

- **4 records** share signature `DELTA_EQUALS_DISCOUNT`.
- Sum of `delta` across those four records is **+50,000 VND**.
- **3 records** belong to another signature, totaling `+3,000 VND`.
- **7/24 records FAIL**, yet only **4/24** belong to the main promo hypothesis.

These are **illustrative values**, not real money wrongly collected. In production, `declared_total_vnd` might not have reached invoices, might not be settled, or might have been fixed before customer impact. Measure separately:

| Metric | Question |
|---|---|
| Affected logical orders | How many entities were impacted? |
| Affected published orders | How many reached consumers/downstream? |
| Observed amount discrepancy | What is the total delta across verified raw records? |
| Confirmed financial impact | How much actual monetary error do ledgers/invoices confirm? |
| Unknown exposure | How many records remain unverified or missing source? |
| Correction coverage | How many affected records were fixed and revalidated? |
| Downstream restatement coverage | Which consumers/reports received the correction? |
| Time to detection / time to repair | How long did the defect persist before detection, fix, and closure? |

Never estimate financial loss by multiplying the synthetic 4/4 failure rate across total production volume. Extrapolation requires valid **sampling designs, population weights, business eligibility, version coverage, and confidence bounds**.

### 21.3. Prioritizing by Business Risk

A tiny mismatch on a high-value record can be far graver than many formatting glitches. Conversely, a structural error blocking an entire pipeline even without a verified dollar amount can require top priority. Consider:

- Data category: financial, identity, health, regulatory reporting, or telemetry.
- Rule severity and likelihood of driving faulty downstream decisions.
- Number of distinct affected logical entities and verification coverage.
- Frequency, first seen, detection lag, growth trend.
- Safe fixability, consequences of hold/quarantine, and SLAs.
- Authority to change producer/consumer vs. third-party coordination.
- How much **UNKNOWN/UNOBSERVED** remains and whether it concentrates in critical sources.

## 22. Controlled Investigation and Remediation Runbook

| Step | Action | Artifact to Preserve |
|---|---|---|
| **1. Confirm alert** | Check rule ID, policy, run, source, cohort, and canary | Incident ID, scope, snapshot |
| **2. Lock data** | Pin raw/manifest/config/reference hashes | Reproducible evidence |
| **3. Verify error is real** | Independent SQL/Java calculation, rule coverage | Verified symptom/finding |
| **4. Build controls** | Context-matched PASS controls, unmatched log | Matched pair IDs and covariates |
| **5. Stratify** | Channel/build/promo/date/schema | Numerators, denominators, drift |
| **6. Find signature** | Delta vs. discount, paths, field differences | Candidate fault pattern |
| **7. Form & falsify hypotheses** | Predictions and counterexamples | Hypothesis log, confidence |
| **8. Reproduce** | Same inputs through old/new/patch | Trace, output diff, code/config diff |
| **9. Bound impact** | Source/tenant/windows/consumers | Affected entity/impact ledger |
| **10. Contain/fix/recover** | Hold, rollback, fix, idempotent reprocess | Change IDs, approvals |
| **11. Run regressions** | Positive/negative/boundary/control cases | Test evidence, passed gates |
| **12. Revalidate & republish** | New evaluation version, downstream reconciliation | Publication version, ACK |
| **13. Post-fix monitor** | Same cohort, canaries, recurrence alerts | Post-fix SLI/SLO |
| **14. Close RCA** | Root cause, contributing factors, prevention owner | Postmortem and action status |

### 22.1. Do Not Alter Data Just to Turn Charts Green

If a record has `declared_total_vnd=120000` while independent expected is `110000`, an irresponsible shortcut is running `UPDATE declared_total=110000` and deleting the finding. That destroys evidence and can conflict with invoices/ledgers. Safe procedure:

1. Preserve immutable raw data, findings, rule version, and input snapshot.
2. Verify source authority and modification rights.
3. Produce a new correction/version or producer fix with lineage.
4. Re-evaluate on the corrected snapshot while retaining prior results.
5. Verify downstream consumers adopt the fix idempotently.
6. Restate published reports if disclosed semantics changed.
7. Close findings through an accountable workflow with audit trails.

### 22.2. When to Stop RCA and Mark "Insufficient Evidence"?

If no comparable controls exist, source manifests are missing, checker health is UNKNOWN, code versions cannot be retrieved, or reference sources conflict, record **UNRESOLVED/INSUFFICIENT_EVIDENCE** with appropriate risk-mitigation actions. Never force a root cause just to close a ticket. A good RCA can conclude with information limits and propose **capturing logs/traces/canaries/correction provenance** for next time.

## 23. Preventing Recurrence: Turning Findings into Regression Controls

Once a bug is confirmed, build test cases capable of **killing the mutant** that caused it:

| Regression Case | Input and Version | Expected |
|---|---|---|
| R01: WEB promo | Qty 1 × 120,000, discount 10,000, WEB/b47' | **110,000**, TOTAL_MATCH PASS |
| R02: Another WEB promo | Qty 3 × 40,000, discount 5,000, WEB/b47' | **115,000**, PASS |
| R03: Large promo | Qty 1 × 200,000, discount 20,000, WEB/b47' | **180,000**, PASS |
| R04: Non-promo WEB | Qty 2 × 50,000, discount 0, WEB/b47' | **100,000**, PASS |
| R05: POS promo | Qty 2 × 75,000, discount 15,000, POS/b47' | **135,000**, PASS |
| R06: Discount exceeds subtotal | Qty 1 × 50,000, discount 60,000 | **INVALID_DISCOUNT**, total NOT_EVALUATED |
| R07: Missing discount | `discount=null` | **MISSING/INVALID_DISCOUNT**, do not default 0 |
| R08: Invalid price type | `unitPrice="50000"` | **TYPE_FAIL**, no blind cast |
| R09: Extreme number | Integer arithmetic overflow | **OVERFLOW/REJECT**, no wrap-around |
| R10: Unknown reference | Catalog unavailable | **UNKNOWN**, do not auto-PASS |
| R11: Multiple lines | Sum of lines minus discount per contract | **Exact independent total** |
| R12: Historical replay | b46 input and old rule policy | **Does not break backward interpretation** |

### 23.1. Canary and Post-Fix Rollout

- Run golden fixtures of the target signature and **negative controls**.
- Compare b46/b47/b47' on identical raw inputs without side effects.
- Reconcile the source manifest, not just parseable records.
- Canary b47' on a small cohort containing both promo and non-promo; watch that the signature does not recur.
- Track `fail_count`, `eligible_count`, `missing_rule_results`, `delta_distribution`, and `latency`.
- When error counts drop, verify the **checker still catches an intentionally bad canary**; fail rate hitting 0 does not prove the fix works.
- Retire old code/adapters only after replay/rollback horizons expire and downstream consumers are ready.
- Backfill/revalidate by **run version** and verify downstream publication/restatement.

### 23.2. Prevention Actions Need Owners and Closure Criteria

An action item needs at least:

~~~text
action_id
root_cause_id
affected_rule/source/channel/build
change_or_fix_id
owner
due_date
test_case_ids
ci_gate
canary_scope
acceptance_criteria
revalidation_snapshot_id
downstream_reconciliation_status
evidence_link
closure_approval
~~~

Never close an RCA just because code merged. Verify **data repaired, faulty publications corrected, tests guarding the bug, and metrics showing zero recurrence** within the approved scope.

## 24. Investigation Report Template and Common Methodological Errors

A credible RCA report must **separate observations from hypotheses and verified conclusions**. Example structure:

~~~text
RCA ID: RCA-TOTAL-WEB-20261209
Title: Mismatch total for WEB b47 promo orders
Symptom:
  TOTAL_MATCH FAIL with delta=discount
Scope:
  tenant=T1; source=SALES_API; date=2026-12-09
  schema=2; status=PAID; currency=VND
  rule=TOTAL_MATCH; policy=TOTAL-V2
Population:
  24 synthetic records; 24 eligible/evaluated
  7 FAIL; 17 PASS; no UNKNOWN in fixture
Matched controls:
  WEB b46 promo: 0/4 FAIL
  WEB b47 promo: 4/4 FAIL
  POS b47 promo: 0/4 FAIL
Error signature:
  Four WEB/b47 promo delta values = discount
  Sum of four deltas = +50000 VND (synthetic)
Competing hypotheses:
  H1 all promo fail: contradicted by WEB/b46 and POS
  H2 all b47 fail: contradicted by nonpromo/POS
  H3 WEB/b47 promo discount omission: supported
Evidence required for verified root cause:
  source payload hashes, producer trace, code/config diff,
  independent oracle, replay, patch verification
Other findings:
  Three +1000-VND mismatches, separate hypothesis family
Confidence:
  OBSERVED / SUPPORTED_HYPOTHESIS until replay/code evidence
Limitations:
  Synthetic, very small n; not production impact
Next steps:
  Independent replay, affected source manifest, regression,
  correction lineage, owner and deadline
~~~

**Never call four synthetic records four overcharged customers.** These data are a practice exercise. Any production impact/report requires provenance, actual costs/impacts, and publication evidence.

### 24.1. Table of Pitfalls to Avoid

| Mistake | Why It Causes Wrong Conclusions | Prevention |
|---|---|---|
| Comparing all FAIL vs. all PASS | Mixes rules, sources, schemas, cohorts | Pin rule/scope and match context |
| Using overall PASS as PASS for a specific rule | An overall FAIL record might PASS the rule under study | Rule-specific outcomes |
| Picking PASS from another source unchecked | Different source/process has different logic | Exact/stratified controls |
| Dropping `UNKNOWN/NOT_EVALUATED` from all reports | Inflates apparent sample coverage | Report eligibility and unknown separately |
| Taking row counts after JOINing findings/lines | Multiplies entity counts | Aggregate to right grain before JOIN |
| Matching on declared total | Conditions on faulty outcome | Match pre-exposure covariates |
| Inspecting only errors fitting hypothesis | Confirmation bias | Seek counterexamples and audit all failures |
| Mixing four delta=discount with three delta=+1000 | Distinct signatures | Separate cause families |
| Before/after without channel stratification | Channel effect confounds | Fixed cohort/negative controls |
| Calling 100pp DiD a proven causal effect | Unverified assumptions, small n | Replay/code/trace corroboration |
| Assuming 4/4 means all production traffic FAILS | Lacks external validity | Expand samples and confidence bounds |
| Using source-calculated expected as oracle | May share the exact bug with declared | Independent business formula |
| Rescoring old controls with new rule version unlogged | Changes outcome definition | Versioned re-evaluation |
| Losing malformed raw via early cast | Selection bias | Raw receipt/manifest controls |
| Computing money with double | Floating-point rounding | NUMERIC/BigDecimal/exact long |
| Conflating business ID and raw receipt | Retries inflate error counts | Idempotent logical entity versions |
| Using current reference for historical event | Temporal reference mismatch | Effective-time snapshots |
| Picking rare arbitrary controls to fill pairs | Context mismatch / imbalance | Match quality/coverage report |
| Editing raw solely from correlation | Can mask producer/reference bugs | Reproduce, approve corrections |
| Deleting findings post-fix without versioning | Loses impact traceability | Append-only evaluations/corrections |
| Reporting error drop without negative canary | Checker might simply be disabled | Canaries and rule coverage |
| Mixing fixture samples into real quality KPIs | Pollutes production rates | Isolate synthetic namespaces |
| Lacking owner/action/acceptance | RCA yields no improvement | Runbook and closure criteria |

### 24.2. Standardizing Statistical Comparisons

When input distributions differ, alongside raw counts you can use:

- **Median/P25/P75 of `delta_vnd`** within the same rule/cohort; never mix currencies.
- **Promo prevalence** and discount value distributions across FAIL/PASS.
- **Standardized mean difference (SMD)** of background covariates before/after matching when variables/distributions suit; smaller SMD usually indicates better balance, though it does not guarantee zero unmeasured confounding.
- **Risk difference** between exposed/unexposed cohorts with sample size and confidence intervals on sufficiently large real datasets.
- **Odds ratio/risk ratio** where sample size and assumptions permit. When a group has 0 FAIL or 0 PASS, relative ratios may be undefined; **never divide by zero and report infinity as a "certain estimate"**.
- **Temporal break detection** post-deploy, checking workloads/campaigns/source-close.
- **Sensitivity analysis** across matching variables, time windows, versions, and unmatched records.
- **Counterexample search:** does the same signature appear in groups the hypothesized mechanism should not touch?

A scripted test dataset does not represent natural source distributions; statistical methods here serve mainly to **interpret results and guard against denominator errors**, not as a generalizable probabilistic causal study.

## 25. Practice Exercise: 16 Records in a Second System

A source has two channels **MOBILE** and **API**, and two builds **b1** (before) and **b2** (after). Each combination has **four transaction templates**. All records share tenant/source, business date, status, schema, currency VND, rule `TOTAL_MATCH`, and rule policy; all qty/price/discount fields have valid types and were evaluated.

### 25.1. Four Independent Templates

| Template | SKU | Qty | Unit Price VND | Discount VND | Has Promo? | Expected Total VND |
|---|---|---:|---:|---:|---|---:|
| t1 | X | 1 | 100,000 | 0 | No | **100,000** |
| t2 | Y | 2 | 80,000 | 10,000 | Yes | **150,000** |
| t3 | Z | 1 | 200,000 | 25,000 | Yes | **175,000** |
| t4 | W | 1 | 50,000 | 0 | No | **50,000** |

Each template appears once per channel/build combination (`4×4=16` total records). The producer generates declared amounts:

- **MOBILE/b2/t2** declares 160,000 (should be 150,000).
- **MOBILE/b2/t3** declares 200,000 (should be 175,000).
- **MOBILE/b1/t1** declares 100,500 (should be 100,000).
- **API/b1/t4** and **API/b2/t4** both declare 50,500 (should be 50,000).
- All other cases declare exact expected totals.

Worksheet table to compute:

| Channel/build | t1 | t2 | t3 | t4 |
|---|---|---|---|---|
| MOBILE/b1 | ? | ? | ? | ? |
| MOBILE/b2 | ? | ? | ? | ? |
| API/b1 | ? | ? | ? | ? |
| API/b2 | ? | ? | ? | ? |

### 25.2. Questions

1. Compute expected totals of t1–t4 using `qty×unitPrice−discount`.
2. Determine PASS/FAIL and `delta_vnd` for all 16 records.
3. Compute total FAIL/PASS and overall failure rate.
4. Compute FAIL/PASS and failure rate per channel/build.
5. Compute promo/non-promo counts and FAIL counts per group across the population.
6. Why can pooled promo vs. non-promo failure rates mislead intuition?
7. How many matched pairs b1→b2 exist when matching by channel and template?
8. In MOBILE/promo, which pairs flip PASS→FAIL?
9. In API/promo, do any pairs flip PASS→FAIL?
10. Compute total `delta_vnd` of the two promo defects on MOBILE/b2.
11. Compute total `delta_vnd` of the non-discount-signature defect group.
12. Compute the b2−b1 failure rate change on MOBILE in percentage points.
13. Compute the b2−b1 failure rate change on API.
14. Compute DiD across all four templates per cohort; is it a definitive causal estimate?
15. Compute DiD solely on promo templates.
16. State three wrong/imprecise hypotheses and counterexamples from the data.
17. Write a logical expression identifying the signature "delta equals discount".
18. Why should `declared_total` not be used as a matching key?
19. Why must MOBILE/b1/t1 not be treated as promo-defect evidence?
20. Write SQL counting FAILs per channel/build while still reporting the denominator.
21. Sketch SQL comparing b1 and b2 on identical template and channel.
22. If 3 additional records are `TOTAL_MATCH=NOT_EVALUATED` due to missing qty, how should FAIL rates be presented?
23. If the source expects 16 records yet the checker only reads 14, should you report a 100% pass rate out of 14?
24. If b2 simply has more promos than b1 on the same day, how must the analysis adjust?
25. If one order was retried 5 times by the broker and all 5 FAILED, are 5 business orders affected?
26. If the rule version changed formulas at the exact moment b2 deployed, what must be checked before blaming the producer?
27. List at least 12 audit metadata fields for a reproducible RCA.
28. Propose a controlled replay experiment to verify the discount-omission path.
29. List three regression tests for the fixed build.
30. Describe how to tag conclusions as `OBSERVED`, `HYPOTHESIS`, or `VERIFIED`.
31. If downstream published a faulty invoice, what correction steps are required?
32. If API/b2/t4 continues FAILing +500 before/after, can it be attributed to the MOBILE/b2 promo bug?

## 26. Detailed Answers and Solutions

### 26.1. Calculation Table for the 16 Records

**Q1.** Formula:

- t1: `1×100000−0=100000`.
- t2: `2×80000−10000=150000`.
- t3: `1×200000−25000=175000`.
- t4: `1×50000−0=50000`.

**Q2.** Per-record evaluation:

| Channel/build | t1 | t2 | t3 | t4 |
|---|---|---|---|---|
| **MOBILE/b1** | **FAIL +500** | PASS 0 | PASS 0 | PASS 0 |
| **MOBILE/b2** | PASS 0 | **FAIL +10,000** | **FAIL +25,000** | PASS 0 |
| **API/b1** | PASS 0 | PASS 0 | PASS 0 | **FAIL +500** |
| **API/b2** | PASS 0 | PASS 0 | PASS 0 | **FAIL +500** |

These are outcomes for **one specific rule** on fully eligible records. Neither external accuracy nor referential correctness is evaluated from this table alone.

**Q3.** FAIL is `1+2+1+1=5`; PASS is `16−5=11`; overall failure rate:

\[
\frac5{16}=\boxed{31.25\%}.
\]

**Q4.** Per cohort:

| Channel/build | N | FAIL | PASS | Fail rate |
|---|---:|---:|---:|---:|
| MOBILE/b1 | 4 | 1 | 3 | **25%** |
| MOBILE/b2 | 4 | 2 | 2 | **50%** |
| API/b1 | 4 | 1 | 3 | **25%** |
| API/b2 | 4 | 1 | 3 | **25%** |

**Q5.** There are **8 promo records** (t2, t3 across four cohorts): **2 FAIL** (MOBILE/b2), **6 PASS**. There are **8 non-promo records** (t1, t4 across four cohorts): **3 FAIL** (MOBILE/b1/t1, API/b1/t4, API/b2/t4), **5 PASS**.

**Q6.** Pooled promo FAIL rate `2/8=25%` is lower than non-promo `3/8=37.5%`, yet **MOBILE/b2/promo has 2/2=100% FAIL**. The pooled rate hides the **build × channel × promo interaction** and cannot refute a path-specific defect.

### 26.2. Matching, Signatures, and Rate Differences

**Q7.** There are `2 channels × 4 templates=\boxed{8}` matched pairs b1→b2 when each template appears once per build within the same channel.

**Q8.** MOBILE/promo consists of **t2, t3**. Both flip **PASS in b1 → FAIL in b2** with deltas +10,000 and +25,000 respectively.

**Q9.** API/promo has **0 pairs** flipping PASS→FAIL: both t2 and t3 PASS in b1 and b2.

**Q10.** Total signature delta of the two MOBILE/b2 promo defects:

\[
10000+25000=\boxed{35000\ \mathrm{VND}}.
\]

**Q11.** Three defects outside the promo signature: MOBILE/b1/t1 +500, API/b1/t4 +500, and API/b2/t4 +500. Total **1,500 VND**. Total delta across all 16 synthetic records is **36,500 VND**; do not interpret as actual financial loss.

**Q12.** MOBILE: `50%−25%=\boxed{+25\ \text{percentage points}}`.

**Q13.** API: `25%−25%=\boxed{0\ \text{percentage points}}`.

**Q14.** DiD across all four templates:

\[
(50\%-25\%)-(25\%-25\%)
=\boxed{25\ \text{percentage points}}.
\]

This is solely a **descriptive contrast in a synthetic fixture**. Causal interpretation on observational data requires design assumptions such as parallel trends, absence of simultaneous shocks, measurement stability, and suitable controls.

**Q15.** Promo-only: MOBILE goes from `0/2=0%` to `2/2=100%`, API stays `0/2` to `0/2`; promo DiD:

\[
(100\%-0\%)-(0\%-0\%)
=\boxed{100\ \text{percentage points}}.
\]

**Q16.** Three imprecise hypotheses:

1. "**All b2 orders fail**" — counterexamples: API/b2/t1,t2,t3 and MOBILE/b2/t1,t4 PASS.
2. "**All promo orders fail**" — counterexamples: API promos and MOBILE/b1 promos all PASS.
3. "**All FAILs are due to discount**" — counterexamples: three non-promo +500 mismatches have discount=0.

A better hypothesis is "**the MOBILE/b2 total-calculation path for promo orders skips discount subtraction**", though code/trace/replay are still required to verify it.

**Q17.** A heuristic signature:

~~~sql
CASE
  WHEN rule_outcome='FAIL'
   AND discount_vnd>0
   AND declared_total_vnd-expected_total_vnd
       =discount_vnd
  THEN 'DELTA_EQUALS_DISCOUNT'
  WHEN rule_outcome='FAIL'
  THEN 'OTHER_DELTA'
  ELSE 'NO_MISMATCH'
END
~~~

Do not embed channel/build conditions into the **mathematical definition of the signature** if you want to catch counterexamples in other cohorts. Group by channel/build after assigning the signature.

**Q18.** `declared_total_vnd` may be an **outcome variable corrupted by the build**. Matching on it can pick controls with different business inputs or eliminate the very b1/b2 pairs showing a delta, introducing **post-treatment/selection bias**.

**Q19.** MOBILE/b1/t1 has **discount=0** and delta **+500**, not equal to discount. It belongs to a different defect branch with no evidence linking it to promos.

### 26.3. SQL Sketches and Easily Lost Denominators

**Q20.** SQL at the proper order/evaluation grain:

~~~sql
SELECT
  channel,build_id,
  COUNT(*) FILTER (
    WHERE outcome IN ('PASS','FAIL')
  ) AS evaluated_n,
  COUNT(*) FILTER (WHERE outcome='FAIL') AS fail_n,
  COUNT(*) FILTER (WHERE outcome='PASS') AS pass_n,
  ROUND(
    100.0 * COUNT(*) FILTER (
      WHERE outcome='FAIL'
    ) / NULLIF(
      COUNT(*) FILTER (
        WHERE outcome IN ('PASS','FAIL')
      ),0
    ),2
  ) AS fail_pct
FROM evaluations
GROUP BY channel,build_id;
~~~

`evaluations` is a hypothetical exercise table; the runnable equivalent on the main demo uses `dq_rca_evaluations` and column `rule_outcome`. Production must filter by run/snapshot/rule policy and ensure one logical outcome per entity-rule key.

**Q21.** A condensed matched comparison:

~~~sql
SELECT
  a.channel,a.template_id,
  a.outcome AS before_outcome,
  b.outcome AS after_outcome,
  b.delta_vnd-a.delta_vnd AS delta_change
FROM evaluations AS a
JOIN evaluations AS b
  ON b.channel=a.channel
 AND b.template_id=a.template_id
 AND b.tenant_id=a.tenant_id
 AND b.schema_version=a.schema_version
 AND b.currency=a.currency
 AND b.rule_policy_version=a.rule_policy_version
WHERE a.build_id='b1'
  AND b.build_id='b2';
~~~

This is a **sketch**: when production lacks `template_id`, match on **pre-outcome covariates** (SKU, qty, unit price, discount, date/status/source) or replay identical inputs. The main demo provides the full `dq_rca_matched_pairs` view in Section 14.

**Q22.** With 3 additional unevaluable records ⇒ **19 raw**, only **16 have PASS/FAIL outcomes**, **3 NOT_EVALUATED**. The conditional FAIL rate among evaluated records remains `5/16=31.25%`, while **rule evaluation coverage=16/19≈84.21%** if all 19 belong to the required population. Never call 5/19 the "error rate" since three records were never checked; `5/19≈26.32%` can only be labeled "known FAIL share of raw population" with full caveats.

**Q23.** If the manifest expects 16 yet the checker receives 14, **input coverage=14/16=87.5%**. Even if all 14 PASS, end-to-end cannot be called 100% quality across 16 expected records. Locate the two missing records; conditional quality over the 14 checked can be 100% if all rules PASS, strictly stating the denominator of 14.

**Q24.** Compare **within the same promo stratum**, sharing source, status, currency, schema, reference, and time window; add weighted standardization or fixed-cohort sampling for overall trend assessment. Never conclude b2 degraded purely from a pooled rate when promo share shifted.

**Q25.** No. One logical order retried five times can yield five raw arrivals/evaluation emissions while remaining **one business entity**; key by source/tenant/order version and enforce idempotency. Still monitor delivery/duplicate counts separately.

**Q26.** Verify `rule_policy_version`, actual loaded config hash, schema/currency semantics, golden canaries, and replay identical raw inputs under the same policy. The bug could reside in the **quality checker**, not the producer.

### 26.4. Evidence, Actions, and Conclusions

**Q27.** Minimum fields: `incident_id, source_system, tenant_id, business_date, raw_record_id, logical_entity_key, input_snapshot_id, input_payload_hash, event_at, ingested_at, schema_version, producer_build_id, rule_engine_build_id, rule_id, rule_policy_version, reference_snapshot_id, evaluation_run_id, outcome, delta_vnd, matched_control_ids, matching_method, hypothesis_status, fix_id, reviewer, evaluated_at`.

**Q28.** Pick one raw promo (e.g., qty 2 × price 80,000 − discount 10,000). Pin input/snapshot/reference/config; run b1 → expected 150,000, b2 → observed 160,000 if buggy, fixed b2' → 150,000. Verify identical source inputs, currency, flags, time, and side-effect isolation; include API/b2 promo as a negative control.

**Q29.** Three essential regression tests: (1) MOBILE promo qty 2 price 80000 discount 10000 ⇒ 150000; (2) MOBILE non-promo qty 1 price 100000 discount 0 ⇒ 100000; (3) API promo qty 1 price 200000 discount 25000 ⇒ 175000. Supplement with invalid/NULL discount, multi-line, overflow, and unknown reference in the production suite.

**Q30.** Stratified rates/signatures alone ⇒ **OBSERVED**; matched/control pairs and counterexamples supporting the mechanism ⇒ **SUPPORTED_HYPOTHESIS**; matching replay, code/config trace, and a fix eliminating the bug without breaking controls ⇒ **VERIFIED_ROOT_CAUSE**. If criteria remain unmet, keep **UNRESOLVED** and document missing evidence.

**Q31.** Preserve raw/snapshot/ledger, verify reference invoice and edit authority, create a new correction/version, revalidate, idempotently republish, notify affected consumers, restate invoices/reports with approval, verify downstream ACKs, and close the finding with an audit trail.

**Q32.** No. API/b1/t4 and API/b2/t4 both FAIL by **+500** before/after with discount=0; that is a **different signature**. Without shared code/trace evidence, never attribute it to the MOBILE/b2/promo bug.

### 26.5. Extended Exercise: Testing Investigation Boundaries

Try altering one input in the exercise: `t2` has `discount_vnd=NULL` in MOBILE/b2. Then the expected total cannot be deterministically computed, so **VALIDITY/COMPLETENESS_DISCOUNT=FAIL** and **TOTAL_MATCH=NOT_EVALUATED**, rather than assuming discount=0 and generating `TOTAL_MATCH=FAIL`. The denominator of the promo-match comparison must change; never keep `2/2` or 100pp DiD without disclosing the **eligibility change**.

Similarly, if `API/b2/t3` is missing from the manifest and has no result, never assume it PASSED simply because API promo previously had a 0% FAIL rate. Reconcile **expected key coverage** before computing group rates.

## 27. Checklist for Investigating FAIL/PASS Comparisons in DATA_QUALITY

### 27.1. Before Selecting Control Samples

- [ ] Confirm **rule ID, rule policy version, source, tenant, entity grain, and business outcome**.
- [ ] Obtain an independent **raw input manifest or source offset** to know expected population.
- [ ] Separate **raw arrivals, logical entity versions, evaluations, findings, and incidents**.
- [ ] Define **window/as-of, event-time timezone, source close/watermark, and late-arrival policy**.
- [ ] Check **checker health, rule execution coverage, golden canary, and loaded policy/config hash**.
- [ ] Confirm schema version, unit/currency, domain, and reference snapshot share semantics.
- [ ] Use only **PASS/FAIL with actual evaluations** for rule comparisons; track UNKNOWN/NOT_EVALUATED/missing separately.
- [ ] Never drop malformed/invalid-input records from source coverage reports.
- [ ] Choose a **canonical business version** for current population analysis while retaining correction history.
- [ ] List **hypotheses** and expected mechanisms before inspecting all results.

### 27.2. During Matching and Analysis

- [ ] Define the **exposure** under study and **pre-exposure covariates** to match on.
- [ ] Do not match on **outcome-derived fields**, declared values, finding counts, or quarantine reasons.
- [ ] Stratify by source/tenant/channel/build/schema/currency/business status as appropriate.
- [ ] Use exact matching where possible, or approximate algorithms with calipers and balance audits.
- [ ] Record **failed record ID, matched controls, matching method, and match score**.
- [ ] Report **unmatched FAIL/PASS** counts; never drop hard-to-match cases silently.
- [ ] Ensure pairs are not multiplied by JOINing multiple line items, findings, or retries.
- [ ] Report **numerator, denominator, sample size, and coverage** per group.
- [ ] Use **NUMERIC/BigDecimal/exact long** for money formulas, never double.
- [ ] Verify **NULLs, input validity, and preconditions** before computing deltas.
- [ ] Store **absolute delta and normalized delta** with unit and zero-denominator policies.
- [ ] Look for **error signatures**, not merely boolean FAIL/PASS.
- [ ] Check **negative controls/positive controls** and counterexamples in cohorts expected to be unaffected.
- [ ] Never let a pooled rate mask shifts in source/cohort distributions.
- [ ] Never call DiD/correlation causal proof without checking assumptions and reproductions.
- [ ] Assess **small-n, support overlap, sample weights, missing data, and selection bias**.
- [ ] Separate root-cause families; never force every finding into one common root-cause ticket.

### 27.3. Concluding and Remediating

- [ ] Have an **independent oracle** grounded in the business contract, never the producer's own result as truth.
- [ ] Preserve **raw/config/code/reference snapshots** sufficient to reproduce findings.
- [ ] Obtain controlled replays, shadow runs, or traces proving the suspected mechanism.
- [ ] Verify the **fix** on matched target cases and negative controls.
- [ ] Tag conclusions as **OBSERVED/HYPOTHESIS/REPRODUCED/VERIFIED/UNRESOLVED**.
- [ ] Measure **affected logical entities** separately from findings and raw arrivals.
- [ ] Measure **unknown impact and downstream published exposure** separately from amount discrepancies.
- [ ] Never call a synthetic discrepancy actual financial loss or revenue reporting impact.
- [ ] Never overwrite raw/historical evaluations; create new corrections and evaluation versions.
- [ ] Implement idempotent reprocessing, downstream reconciliation/restatement, and acknowledgments.
- [ ] Assign owner, severity, due date, CI regression tests, and post-fix canary gates.
- [ ] Monitor **recurrence within the exact channel/build/promo context** and check full evaluation coverage.
- [ ] Complete a postmortem detailing direct causes, contributing factors, and control gaps.
- [ ] Update runbooks/checklists upon new failure modes without silently mutating old schema/rule policies unversioned.

## 28. Summary: Finding Causes Through Fair Controls, Not Pretty Ratios

- A **FAIL** record must be compared against a **PASS record of the same rule, same policy, and fully eligible population**.
- **Same context** does not mean matching every column; hold background traits fixed and **let the suspected factor vary**.
- With hierarchical data, each rule has its own **entity grain**; multi-level JOINs can multiply records or drop childless parents.
- Never trust a **PASS rate** before checking **input/evaluation coverage** and checker health.
- **Exact matching** compares equivalent input sets; unmatched cases must be reported explicitly.
- **Stratifying by channel × build × promo** exposes bugs that source-wide aggregates obscure.
- The demo dataset has **24 records: 7 FAIL, 17 PASS**. **WEB/b47/promo has 4/4 FAIL**, whereas WEB/b46/promo and POS/b47/promo are both **0/4 FAIL**.
- Four matched promo pairs on WEB **flip PASS → FAIL**, each off by its discount; synthetic total overstatement **+50,000 VND**.
- Three other **+1,000 VND** errors lack the discount signature and require a separate RCA family.
- **100pp promo DiD** is descriptive within the fixture and **does not by itself prove causal effect** in production.
- **Correlation is a starting point, not a final conclusion**; verify counterexamples, code/config diffs, replays, and golden controls.
- PostgreSQL builds cohorts, reconciles denominators, pairs records, and detects signatures. Java 17 independently verifies VND arithmetic and matching.
- **Consistency does not equal accuracy**: a declared total matching line items does not prove unit prices or discounts match an authoritative source.
- Fixes must preserve raw data, versioning, audits, re-evaluations, and downstream restatement; **never delete evidence just to make dashboards PASS**.
- A sound RCA states **confidence levels, sample limits, unverified causes, owners, actions, and post-fix verification evidence**.

**The single most important guiding question of this lesson:** *"Holding source, transaction type, currency, time window, and inputs equivalent while changing one suspected factor, does the failure still appear—and what independent evidence proves that mechanism?"* Framed this way, **Root Cause Analysis** in **DATA_QUALITY** not only locates cohorts with high FAIL rates, but also knows **why a conclusion is trustworthy, when to admit insufficient evidence, and how to prevent recurrence**.
