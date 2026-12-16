# Managing Rule Changes While Keeping Metrics Comparable

On day 9, the data quality dashboard reported **75% of events had valid monetary values**. On day 10, the rate dropped to **66.67%**. The operations team concluded that source quality was degrading and fired an alert to the producer. Yet in the meantime, the rule changed from **`amount > 0`** to **`amount >= 100`**; at the same time, one record that previously held 99 was authoritatively corrected to 120. Splicing two data points governed by **two different definitions** onto a single chart line makes the conclusion "source degraded by 8.33 percentage points" wrong.

The topic **"Managing Rule Changes While Keeping Metrics Comparable"** belongs to the **Operations and Improvement** chapter of the **DATA_QUALITY** module. The module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than format alone; learners practice profiling, rules/metrics, anomaly detection, handling bad records, pipeline monitoring, and quality controls using **SQL/Java**.

This lesson focuses on **preserving historical evidence, versioning semantics, running rule versions in parallel on the same dataset, building a metric bridge, decomposing rule-driven vs. data-driven changes, and operating controlled rollouts/rollbacks**. A continuous 12-event fixture enables verification by hand, PostgreSQL SQL, and Java 17.

> **Principle:** Whenever rule definitions, denominators, populations, or policies change, **do not splice two rates into a continuous time series without markers, versions, and a reconciliation method**. A new rule may improve risk control, yet the new figures are **not automatically directly comparable** with the old ones.

All numbers, thresholds, entities, timestamps, and policies in this lesson are **synthetic fixtures**, not real contracts or production data. Illustrative code can be copied into your own practice project; deep STEP 6 Content QA is outside the scope of authoring this lesson.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **implementation version** from **rule semantic version** and **metric contract version**.
2. Identify changes that break comparability: thresholds, population, denominator, units, normalization, applicability, schedules, references, severity, and handling of UNKNOWN/N/A.
3. Design a `MetricContract` capturing **metric ID, population grain, numerator/denominator, source/temporal scope, normalization, reference selection policy, rule semantics, and unit**.
4. Separate **measurement outcome** from **consumer release gate** and **operational alert**.
5. Evaluate **same-data / different-rules** and **different-data / same-rule** using the four-cell model.
6. Interpret **rule-first** and **data-first** decompositions; identify **interaction** and optional **Shapley-style symmetric attribution**.
7. Preserve immutable observations from older rules; never overwrite `v1 FAIL` to `v2 PASS`.
8. Measure **per-event reclassification**: newly FAIL, newly PASS, unchanged; detect hard blockers.
9. Handle data corrections, late arrivals, backfills, replays, reference changes, and missing source manifests without misattributing root causes.
10. Execute shadow/dual-run, canary, rollback, approvals, and phased releases.
11. Use PostgreSQL 15+ SQL to recompute the four cells, event-level transitions, and provenance-backed observations.
12. Use immutable Java 17 models to evaluate two rules over two snapshots and assert golden outputs.
13. Write test cases for boundaries, denominators, migrations, idempotency, and consumer readiness.
14. Solve quantitative exercises and author a change-management runbook.

## 2. Why Can a "Quality Rate" Change Meaning?

Consider two rules:

```text
Rule v1:
  rule_id        amount.minimum
  semantics      amountMinor > 0
  missing        FAIL
  currency       VND minor unit

Rule v2:
  rule_id        amount.minimum
  semantics      amountMinor >= 100
  missing        FAIL
  currency       VND minor unit
```

If 9 out of 12 records passed before the rule change, and 8 out of 12 passed after the rule change, subtracting `8/12 - 9/12` **describes the difference between two observations**, yet **does not prove data quality declined**. Part of the delta comes from a stricter standard.

A metric needs answers to **at least six** questions:

- **What entity** is counted: delivery attempts, canonical event IDs, business keys, or fact rows?
- **What scope**: tenant, source, partition, business window, as-of?
- **What denominator**: all received records, applicable records, or expected source population?
- **What PASS/FAIL/UNKNOWN/N/A rules** apply, and how is missing data handled?
- **Which versions** of rule, normalization, reference selection, and implementation ran?
- Is **measurement evidence** complete/final, and is the source manifest verified?

Equivalence cannot be judged simply because both numbers share the display label "Valid amount rate".

### 2.1. Fixing Code Does Not Always Keep the Same Metric

A bugfix that yields more accurate outcomes can shift metrics even when the business rule on paper did not change. Record an **implementation revision** and backtest. Depending on impact, you may retain the rule semantic version yet still **annotate/correct historical measurements** under a new revision. Never silently overwrite historical data under the same observation ID.

### 2.2. Identical Code Versions Are Not Automatically Comparable

A rule reading a reference table can produce different outcomes if the **reference snapshot**, effective-time policy, or referenced entities change. Even keeping code unchanged while altering `WHERE received_at...` or producer mapping shifts the population. A code hash is **one provenance component**, not the full definition of a metric.

## 3. Classify Changes Before Deciding Versioning

| Change category | Example | Potential impact | Management approach |
|---|---|---|---|
| **Rule semantics** | `> 0` → `>= 100` | PASS/FAIL shifts | New semantic rule version, bridge |
| **Applicability** | Email required only when FULFILLED | Numerator/denominator shifts | New rule and metric contract |
| **Denominator** | All received → eligible only | Rate shifts even on identical raw data | New metric contract version |
| **Population** | P0 only → P0+P1 | Cohort/grain shifts | Series boundary / backfill |
| **Missing/unknown policy** | NULL=N/A → FAIL | Outcomes/coverage shift | New semantics + audit |
| **Normalization** | ASCII trim → Unicode/case fold | Duplicate keys / membership shifts | Version normalization + bridge |
| **Unit/precision** | Cents → whole currency or ms → µs | Measurements shift by scale factor | Version unit/conversion + tests |
| **Reference policy** | Latest reference → event-time snapshot | Accuracy differs by point in time | Version reference selection |
| **Temporal logic** | End-inclusive → exclusive | Partitioning / lateness shifts | Version window/cutoff semantics |
| **Aggregation** | Rule failures → distinct failed events | Denominator/numerator nature changes | New metric version |
| **Severity/gate** | WARN → BLOCK | Consumer readiness changes, raw rule result stays | Version consumer policy separately |
| **Alert threshold** | Alert 1% → 2% | Alerts change, measurements stay identical | Version alert policy; do not fake metric change |
| **Pure bugfix** | Fix integer overflow | Historical measurements may be wrong | Implementation revision + correction/replay |
| **Semantics-preserving optimization** | Vectorize evaluator | Expected results invariant | Regression parity + build version |

**Do not bump semantic versions for every comment edit**, nor keep the same metric-series ID once numerator/denominator/applicability changes.

### 3.1. Three Metadata Groups to Separate

- **Rule registry:** logic, applicability, default severity, business intent, owner, effective date, semantic version, tests.
- **Metric contract registry:** population, grain, numerator, denominator, unknown/N/A, units, temporal scope, rule selection, version.
- **Operational policies:** alert thresholds, dashboard views, consumer readiness/waivers, release gates, and owners.

Changing an **alert threshold** does not alter historical measured rates. Changing **rule semantics** alters evaluation results even when raw events and all other pipeline code stay unchanged.

## 4. A Metric Contract Must Establish Comparability

Example measurement contract:

```yaml
metric_id: dq.amount.valid_rate
metric_contract_version: 1
grain: canonical_source_event
population: SALE_CONFIRMED in fixed business window
source_scope: tenant=T1, source=ORDER_API
event_window: "[2026-12-10T10:00Z,2026-12-10T10:12Z)"
numerator: count(event-level amount.minimum = PASS)
denominator: count(all canonical events in population)
missing_amount_policy: FAIL
outcome_unknown_policy: separate_and_block_final_rate
outcome_not_applicable_policy: not_used_in_this_rule
currency_unit: VND_MINOR
normalization_version: amount-minor-v1
reference_selection_policy: not_applicable
rule_semantics_id: amount-minor-positive-v1
source_manifest_policy: verified_closed
```

When `rule_semantics_id` changes from `positive-v1` to `min100-v2`, **the base `metric_id` may keep its name**, but **data series must be partitioned by rule-semantic series key** or assigned a new metric version. Never let dashboards run `GROUP BY date` while dropping `rule_version`.

### 4.1. Semantic Contract and Measurement Lineage

Separate two layers:

```text
semantic_contract_key:
  metric_id
  population definition and grain
  numerator/denominator and applicability
  missing/unknown policy
  unit/normalization
  rule semantics ID
  reference selection/time-zone policy

measurement_lineage:
  data snapshot ID
  source manifest ID/version
  evaluation as-of
  reference snapshot actually used
  evaluator build
  raw evidence digest
  rule registry commit
  run ID / result revision
```

**Do not require two days to share the same source snapshot ID to compare trends.** Different snapshots are the essence of a time series. However, **they must be measured under the same semantic contract** and population comparability policy. When a reference source legitimately evolves under an effective-date policy, the actual reference snapshot can vary over time while preserving the same semantic rule; still persist lineage for audit.

### 4.2. Comparability Verdict

| Verdict | When | Action |
|---|---|---|
| **COMPARABLE** | Same semantic contract, same grain/denominator policy, sufficient evidence | Compare directly within scope |
| **BRIDGE_REQUIRED** | Rule semantics changed, but both can run on compatible cohorts | Dual-run/backtest and bridge |
| **POPULATION_MISMATCH** | Cohort/denominator or source finality incompatible | Normalize/recompute first |
| **UNTRUSTED** | Missing manifest/reference/measurement | Do not publish trend conclusions |
| **INCOMPARABLE** | Cannot backtest, unit/meaning changed fundamentally | Separate series and annotate discontinuity |

A **BRIDGE_REQUIRED** verdict does not mean the new implementation is wrong; it means **do not compare the two numbers without a bridge**.

## 5. Fixture: 12 Canonical Events, Two Data Snapshots

We fix 12 source event IDs `E001` through `E012` within the same business window. All are `SALE_CONFIRMED`, currency **VND**, with amounts stored as **integers in declared minor VND units** (the fixture assumes 1 minor = 1 VND). There are no delivery retries or payload-identity conflicts in the canonical set.

The manifest is verified by the source owner:

```text
tenant / source       T1 / ORDER_API
business window      [2026-12-10T10:00Z, 10:12Z)
source cutoff        2026-12-10T10:15Z
manifest             M-W0-approved, closed+verified
P0 expected          6
P1 expected          6
total expected       12
source snapshots:
  A                  original at asOf 10:20Z
  B                  authorized correction at asOf 11:00Z
```

**Snapshots A and B are two revisions of the same population of 12 logical event IDs**, not two independent days. In B, only E003's amount is authoritatively corrected from 99 to 120. IDs, partitions, `eventAt`, currency, and manifest counts stay identical. This isolates the **data-correction effect**. When analyzing trends across two real days, cross-evaluations must be repeated across aligned cohorts while checking scope and seasonality.

### 5.1. Complete Dataset Table

| ID | Partition | Amount A | Amount B | v1 on A | v2 on A | v1 on B | v2 on B |
|---|---|---:|---:|---|---|---|---|
| E001 | P0 | 0 | 0 | FAIL | FAIL | FAIL | FAIL |
| E002 | P0 | 50 | 50 | PASS | FAIL | PASS | FAIL |
| E003 | P0 | **99** | **120** | PASS | FAIL | PASS | **PASS** |
| E004 | P0 | **100** | 100 | PASS | PASS | PASS | PASS |
| E005 | P0 | 101 | 101 | PASS | PASS | PASS | PASS |
| E006 | P0 | 500 | 500 | PASS | PASS | PASS | PASS |
| E007 | P1 | 999 | 999 | PASS | PASS | PASS | PASS |
| E008 | P1 | 1,000 | 1,000 | PASS | PASS | PASS | PASS |
| E009 | P1 | -5 | -5 | FAIL | FAIL | FAIL | FAIL |
| E010 | P1 | **NULL** | NULL | FAIL | FAIL | FAIL | FAIL |
| E011 | P1 | 200 | 200 | PASS | PASS | PASS | PASS |
| E012 | P1 | 10,000 | 10,000 | PASS | PASS | PASS | PASS |
| **Total** | | **12** | **12** | **9 PASS** | **7 PASS** | **9 PASS** | **8 PASS** |

Rule v1: `amountMinor > 0`. Rule v2: `amountMinor >= 100`. Both treat `amountMinor=NULL` as **FAIL / MISSING_AMOUNT**, not N/A, and values below threshold fail with reason `BELOW_MINIMUM_AMOUNT`. There are no UNKNOWNs in this trusted fixture.

### 5.2. Source and Population Audit

```text
Snapshot A:
  manifest expected 12
  canonical observed 12
  source completeness FINAL/PASS

Snapshot B:
  manifest expected 12
  canonical observed 12
  source completeness FINAL/PASS

Identities and source scope:
  12 same IDs, same partitions
  same tenant/source/business window
  same event kinds and event timestamps
  only authorized correction:
      E003 amount 99 → 120
```

If **B contained only 10/12 events**, a pass rate over the 10 observed events could rise simply because two failing events vanished. This lesson **forbids** computing a bridge when source populations fail reconciliation; report `SOURCE_INCOMPLETE / POPULATION_MISMATCH` instead.

## 6. Four Cells: Same Data / Two Rules, Same Rule / Two Datasets

This is the core structure of the lesson:

| | **Rule v1: amount > 0** | **Rule v2: amount ≥ 100** |
|---|---:|---:|
| **Snapshot A (E003=99)** | **9/12 = 75.0000%** | **7/12 = 58.3333%** |
| **Snapshot B (E003=120)** | **9/12 = 75.0000%** | **8/12 = 66.6667%** |

Row A is **same-data / different-rules**. Row B is the same. Columns v1 and v2 are **different-data / same-rule**. Looking only at the diagonal `v1(A) → v2(B)` conflates the sources of change.

### 6.1. Safe Conclusions

- On A, moving from v1 to v2 loses two PASSes: **E002 and E003**.
- On B, moving from v1 to v2 loses only one PASS: **E002**.
- Under v2, A→B fixes E003 to 120, flipping **FAIL→PASS**.
- Under v1, A→B sees E003 already PASSing, so the rate **stays unchanged**.
- **There is no evidence of producer degradation** from observing `v1(A)=75%` and `v2(B)=66.67%`.

### 6.2. A Better Reporting Statement

Instead of:

> "Valid amount rate dropped by 8.33 percentage points after rollout."

Report:

> "Stricter rule v2 reduced PASSes by **2/12** on snapshot A (rule effect); the E003 correction added **1/12 PASS** under rule v2 (data effect); the net difference between v1(A) and v2(B) is **-1/12**, or roughly **-8.33 percentage points**. The two metric series are separately versioned and do not share a baseline."

## 7. Rule-First Ordering Metric Bridge

Notation:

\[
M(r,d)=\frac{\operatorname{PASS}(r,d)}
                  {\operatorname{population}(d)} \times 100\%.
\]

In the fixture, all denominators equal 12 and the source is complete. Moving from v1/A to v2/B, decompose:

\[
\Delta_{\text{observed}}=M(v2,B)-M(v1,A).
\]

**Rule-first decomposition**: switch rule on A first, then switch data under v2.

\[
\Delta_{\text{rule at A}}
 = M(v2,A)-M(v1,A)
 = \frac{7-9}{12}\times 100
 = -16.6667\ \text{percentage points}.
\]

\[
\Delta_{\text{data under v2}}
 = M(v2,B)-M(v2,A)
 = \frac{8-7}{12}\times 100
 = +8.3333\ \text{percentage points}.
\]

\[
\Delta_{\text{observed}}
 = \frac{8-9}{12}\times 100
 = -8.3333\ \text{percentage points}.
\]

The exact fractional sum is `(-2+1)/12 = -1/12`; summing numbers rounded to four decimal places can differ by **0.0001 percentage points**. Do not mistake this display rounding difference for a decomposition bug.

### 7.1. Do Not Swap the Order and Expect Identical Components

**Data-first decomposition**: compare data A→B under v1 first, then switch rule on B:

\[
\Delta_{\text{data under v1}}
 = M(v1,B)-M(v1,A)
 = (9-9)/12=0.
\]

\[
\Delta_{\text{rule at B}}
 = M(v2,B)-M(v1,B)
 = (8-9)/12=-8.3333\ \text{pp}.
\]

Both orderings yield the **same net total**, yet attribute causes **differently**. Because E003 sits inside the new threshold zone, **the data effect depends on which rule evaluates it**. Never report a single "pure rule effect" without stating the attribution convention.

## 8. Symmetric Attribution for Cases With Interaction

When an order-neutral attribution rule is needed, average the two two-factor **Shapley-style** decompositions:

\[
\Delta_{\text{rule, symmetrical}}
 = \frac{
 [M(v2,A)-M(v1,A)]
 +
 [M(v2,B)-M(v1,B)]
 }{2}.
\]

\[
= (-16.6667-8.3333)/2
= -12.5\ \text{pp}.
\]

\[
\Delta_{\text{data, symmetrical}}
 = \frac{
 [M(v1,B)-M(v1,A)]
 +
 [M(v2,B)-M(v2,A)]
 }{2}.
\]

\[
= (0+8.3333)/2
= +4.1667\ \text{pp}.
\]

Sum `-12.5 + 4.1667 ≈ -8.3333pp`. This method **allocates interaction via a mathematical convention**, rather than proving real-world causality. With multiple rules, multiple population groups, and simultaneous changes, attribution becomes more complex; owners must approve the method and disclose residuals/rounding.

### 8.1. Two Caveats

1. Decomposition over a **fixed denominator of 12** is straightforward; if population changes, ratio deltas add denominator/mix components.
2. Snapshot B already includes a correction; do not label this change a "daily producer operational effect" without source investigation and correction evidence.

## 9. Per-Record State Transition Matrix

A state-transition table matters more than aggregate rates:

| Transition | A: v1→v2 | B: v1→v2 |
|---|---|---|
| PASS→PASS | 7 events | 8 events |
| PASS→FAIL | **E002, E003 (2)** | **E002 (1)** |
| FAIL→PASS | 0 | 0 |
| FAIL→FAIL | 3 events | 3 events |
| UNKNOWN/N/A | 0 | 0 |

On A, E001/E009/E010 FAIL under both versions; E004/E005/E006/E007/E008/E011/E012 PASS under both; E002/E003 are tightened. On B, E003 has been corrected and PASSes both v1 and v2.

This is the **reclassification matrix**; it answers which items enter quarantine, need reprocessing, and impact consumers. For uniqueness rules, a normalization change can flip **many event IDs** at once; count distinct events and affected business groups, not merely violation occurrences.

### 9.1. Special Reclassifications

- `PASS→FAIL`: products may become unusable; inventory impacted downstream facts.
- `FAIL→PASS`: do not auto-publish historical quarantined rows; handle via authorization/reprocessing.
- `UNKNOWN→PASS`: requires new evidence; do not treat a connector no longer timing out as "data improved".
- `N/A→PASS/FAIL`: changes **applicability/denominator**, requiring a new metric contract.
- `ERROR→FINAL`: changes **measurement availability**, not necessarily source quality.

## 10. Denominator, Coverage, and Confidence Must Accompany Rates

In the fixture, `amountMinor=NULL` is **FAIL across all 12 canonical events**; thus:

```text
v1(A):
  population = 12
  evaluated = 12
  applicable = 12
  PASS = 9
  FAIL = 3
  UNKNOWN = 0
  NOT_APPLICABLE = 0
  valid_amount_rate = 9/12 = 75%

v2(A):
  population = 12
  evaluated = 12
  applicable = 12
  PASS = 7
  FAIL = 5
  valid_amount_rate = 7/12 = 58.3333%
```

Never quietly flip `NULL` to N/A in v2 and divide by 11: `7/11 ≈ 63.64%` uses a **different denominator** and cannot connect to `9/12`.

### 10.1. General Formulas

\[
\mathrm{passRate}_{\mathrm{applicable}}
=\frac{\mathrm{PASS}}
       {\mathrm{PASS}+\mathrm{FAIL}},
\]

only when `UNKNOWN/ERROR` outcomes are **reported separately**, applicability is verified, and the contract defines PASS/FAIL as the full applicable outcomes. Another metric may use:

\[
\mathrm{passRate}_{\mathrm{population}}
=\frac{\mathrm{PASS}}
       {\mathrm{allCanonicalEvents}}.
\]

Both are valid for different purposes, yet not interchangeable. Also include:

\[
\mathrm{evaluationCoverage}
 = \frac{\mathrm{completedRequiredChecks}}
        {\mathrm{expectedRequiredChecks}}.
\]

A high PASS rate on 5/12 evaluated records does not prove source readiness. **Separate quality metrics from coverage metrics.**

### 10.2. Missing Measurement Does Not Equal 0 FAIL

If the evaluator failed to run on partition P1, `fail_count=0` means *unmeasured*, not proof of zero errors. Report `MISSING_MEASUREMENT / UNKNOWN` with affected scope instead of emitting `valid_amount_rate = 100%` from the remaining records.

## 11. Source Completeness and Metric Comparability

A rule-versioning bridge is meaningful only when **all four cells share a compatible population**. Before running:

- Verify source manifest expected counts/identities.
- Canonical source identity contains no raw retry duplicates or conflicting payloads for the same ID.
- Tenant, source, event kind, grain, partitions, and business window match.
- Snapshot A/B lineage is authoritative; data changes require revision/correction records.
- Amount currency unit is verified.
- Reference/normalization/time policies are pinned.
- Evaluation measurement is complete and backed by evidence.
- No unexpected partitions or silent exclusions remain.

If A has expected 12 / observed 12 while B has expected 12 / observed 10, **do not compare `PASS_B/10` with `PASS_A/12` as the same population**. You may report observed metrics separately, but bridging must wait for complete source data or cohort normalization with disclosed limitations.

## 12. At What Level Are Rules Versioned?

A practical structure:

```text
rule_id             amount.minimum
semantic_version    v1 / v2
business_intent     "min positive" / "min 100 VND"
predicate           >0 / >=100
applicability       SALE_CONFIRMED
missing_policy      FAIL
units               VND_MINOR
normalization       amount-minor-v1
severity_default    BLOCK for selected consumers
implementation_id   evaluator-build-...
effective_from      approved timestamp
owner_approval      CR-...
```

### 12.1. Semantic Version vs. Implementation Build

- **Semantic version** changes when expected outputs on the same input can change per policy.
- **Implementation build/digest** changes when code changes; require regression parity when claiming semantic equivalence.
- **Metric contract version** changes when computation or denominators change, even if a rule ID stays unchanged.
- **Consumer policy version** changes when hard/soft gates or waivers change, without mutating rule outcomes.
- **Reference snapshot/version** goes into measurement lineage; reference selection policy also needs versioning.

Do not assume `X.Y.Z` SemVer is always required; what matters is **stable immutable identifiers and compatibility rules**. The name `v2` in this lesson is illustrative, not a mandatory naming standard.

### 12.2. Threshold Changes Can Be Breaking Changes

When `amount > 0` becomes `amount >= 100`, the label "valid" stays the same while the meaning shifts. Dashboards wanting continuous trends should:
1. **Backfill** history using `rule v2` where data and evidence permit.
2. Or maintain two series `valid_amount_rate(rule=v1)` and `valid_amount_rate(rule=v2)`.
3. Insert a bridge at rollout time and annotate the rule-driven delta.

**Never rename the series and overwrite all historical v1 values with v2 without preserving the original/revision.**

## 13. Immutable History and Proper Replay

A historical observation must lock:

```text
run_id
source_snapshot_id
data_as_of / business_window
rule_id + semantic_version
metric_id + contract_version
normalization/reference selection versions
source manifest ID and verified state
evaluator implementation build
evidence digest/URI
result revision and recorded_at
```

To recompute v2 on snapshot A, create a **new observation** with `ruleVersion=v2` and `replayOf=A`. The `v1(A)` record stays intact to investigate why past dashboards showed 75%.

If a v1 engine bug is found, issue a **corrected measurement revision** linked via `supersedes` and reason `BUGFIX_REPLAY`. This is **different from deleting** v1 history and replacing it with an un-provenanced row.

### 13.1. Two Timelines

- **Business/effective time:** when the event is defined to have occurred.
- **Knowledge/recorded time:** when the organization learned the result or correction.

For instance, E003 was originally known as 99 at 10:20, then corrected to 120 at 11:00. Retain both observations/revisions to answer both "what information did the organization rely on at 10:20?" and "what is the current result after correction?". That is why audit systems often adopt bitemporal models.

## 14. Rule Changes Do Not Equal Data Changes

Record the source of change explicitly:

| Object | In fixture | Owner |
|---|---|---|
| Rule v1→v2 | Threshold `> 0` → `>= 100` | Data Owner / Steward |
| Snapshot A→B | E003 `99 → 120` with authority | Producer / Data Custodian |
| Manifest | Remains 6+6, verified | Source Owner |
| Metric contract | Keeps all-12 denominator, unit | Data Governance |
| Consumer gate | May still BLOCK due to hard failures | Finance Consumer Owner |
| Alert threshold | Version separately if changed | On-call / Service Owner |
| Code build | Separate from rule meaning | Engineering |

Never "conclude the source improved" merely because `v2(B) > v2(A)` if E003's correction lacks authoritative evidence. Conversely, never blame producers when metrics drop due to tighter rule thresholds.

## 15. Auditable Change-Request Process

A rule-change proposal must contain:

1. **CR ID, requester, business rationale, and risk mitigated.**
2. Current and proposed rule: **ID, semantic versions, SQL/Java predicates**, missing/applicability.
3. Affected populations/consumers, business windows, source schedules.
4. Expected counts of **PASS→FAIL, FAIL→PASS, UNKNOWN/N/A transitions** by tenant/source/partition.
5. Denominator, coverage, and expected manifest evidence.
6. Historical backtest under the same semantic contract, or explicit infeasibility note.
7. Four-cell dual-run and bridge on representative cohorts.
8. Risk-aware thresholds and consumer policy review.
9. Expected quarantine, reprocessing, reference dependencies, incident ownership.
10. Rollout plan: shadow, canary, dual-write observations, hard gate flip.
11. Rollback + correction/restatement strategy.
12. Tests, approvals, effective-from, and retention/audit.

**Do not approve just because "code review passed"**; data-contract owners must confirm fitness for use.

## 16. Backtest and Dual-Run

### 16.1. What Is Backtesting?

Running **v2** on **frozen historical source snapshots** to understand:

- How much baselines would shift under historical application of the new rule.
- Seasonality and sensitive partitions.
- Which data cohorts will enter quarantine.
- Downstream impacts on totals, SLAs, and consumer business logic.
- Reproducibility from raw evidence, old reference versions, and older schemas.

Never silently inject the "latest" reference into the past when contracts require effective-time lookup; if historical references are missing, report `NOT_REPLAYABLE` or `UNKNOWN` instead of fabricating numbers.

### 16.2. What Is Shadow / Dual-Run?

During rollout:

```text
same canonical source snapshot
       ├── evaluator v1 → existing production gate
       └── evaluator v2 → shadow observations
                         (no publish/gate change yet)
                  ↓
              compare outcomes,
              reasons, coverage, runtime,
              source/fact impact
```

Ensure both lanes:

- Read the **exact same source snapshot** and pinned versions.
- Produce zero duplicate side effects (no double publishing or double billing).
- Separate run IDs / result namespaces and rate-limit compute cost.
- Use deterministic Clock/as-of/reference snapshots.
- Retain all rule outcomes and evidence, not just overall PASS%.

### 16.3. Canary for Consumers

Policy v2 can be enabled for an approved tenant/partition, but dashboards must **tag rollout assignments**. One cohort on v1 and another on v2 have different case mixes; never draw conclusions from an unstratified global blended rate.

## 17. Rollout With Feature Flags and Observation States

A controllable state machine:

```text
DRAFT
  ↓ review + tests
APPROVED_FOR_SHADOW
  ↓ same-snapshot dual-run/backtest
SHADOW_VALIDATED
  ↓ business/data owner accepts impact
CANARY
  ↓ metrics and incident checks
ENFORCED_V2
  ↓ v1 observation retained, not overwritten
DEPRECATED_V1
```

Include a **PAUSED / ROLLED_BACK** branch tied to an incident record. State transitions are audited; rule v2 may exist in the registry prior to its **enforcement effective date**. When rolling enforcement back to v1, **do not delete** v2 observations already measured or mutate result versions; consumer policy/routing reverts without pretending v2 never ran.

### 17.1. Signals to Watch During Canary

- Expected vs. observed source coverage and freshness.
- Pairwise v1↔v2 reclassification counts.
- Quarantine delta and exception backlog.
- Latency, CPU/memory, and reference-dependency errors.
- Distribution of UNKNOWN/ERROR/NOT_APPLICABLE.
- Accepted-only fact count/amount parity and consumer readiness.
- Per-tenant/partition skew and historical baseline comparability.
- Hard block counts per consumer policy version.
- Collector/monitor health so **unmeasured** is never read as **zero errors**.

## 18. Do Not Change Severity and Call It Quality Improvement

Suppose rule v2 still returns `FAIL / BELOW_MINIMUM_AMOUNT` for E002, yet Finance policy flips from WARN to BLOCK. **Measured outcomes did not change**, only **disposition/readiness** did.

Model:

```text
RuleResult:
  identity + outcome + reason + evidence

ConsumerPolicy:
  version + eligible population
  severity mapping + thresholds
  approved waivers + expiry

Decision:
  ACCEPTED / QUARANTINED / PENDING
  READY / BLOCK / UNKNOWN per consumer
```

Consumer policy changes require separate versioning and audit. An approved waiver may authorize limited use, yet never turns a historical `FAIL` into `PASS`.

## 19. Java 17: Immutable Rule/Metric/Snapshot/Bridge Model

The Java example below is a **standalone runnable file** `RuleChangeBridgeDemo.java` for JDK 17 with zero external dependencies. It creates source snapshots A/B, rule versions v1/v2, evaluates the four cells, checks expected values, computes event-level reclassification, and calculates attribution.

Key design points:

- `RuleSpec` carries semantic ID, threshold, and comparison type.
- `MetricContract` locks population/denominator/unit/normalization.
- `Manifest` holds independent expected counts and verified flags.
- `SourceSnapshot` holds run/snapshot ID, as-of, events, and manifest.
- `Check` records outcome and reason per event/rule/snapshot.
- `Observation` stores numerator/denominator, measurement state, source coverage, and checks.
- `Bridge` stores the four cells, rule/data deltas, and symmetric attribution.
- `requireComparableInputs` (enforced via `verdict` / `bridge`) **rejects** bridging when trust is missing, cohorts/IDs differ, or contracts diverge.
- `main` asserts golden results using **exact integer counts** before formatting rounded percentages.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class RuleChangeBridgeDemo {

    public enum Outcome {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE, ERROR
    }
    public enum Measurement {
        FINAL, PROVISIONAL, UNTRUSTED, MISSING
    }
    public enum SourceCoverage {
        PASS, FAIL, UNKNOWN
    }
    public enum CompareVerdict {
        COMPARABLE, BRIDGE_REQUIRED,
        POPULATION_MISMATCH, UNTRUSTED
    }

    public record Event(
        String eventId, String tenant, String source,
        String partition, String eventKind,
        Instant eventAt, Long amountMinor,
        String currency
    ) {
        public Event {
            require(eventId);
            require(tenant);
            require(source);
            require(partition);
            require(eventKind);
            Objects.requireNonNull(eventAt);
            // amount and currency are raw quality inputs.
        }
    }

    public record Manifest(
        String manifestId,
        Map<String,Integer> expectedByPartition,
        boolean closed, boolean verified
    ) {
        public Manifest {
            require(manifestId);
            expectedByPartition =
                Map.copyOf(expectedByPartition);
            for (var entry : expectedByPartition.entrySet()) {
                require(entry.getKey());
                if (entry.getValue()<0)
                    throw new IllegalArgumentException(
                        "NEGATIVE_EXPECTED");
            }
        }
        public int expected() {
            return expectedByPartition.values().stream()
                .mapToInt(Integer::intValue).sum();
        }
    }

    public record SourceSnapshot(
        String snapshotId,
        String cohortId,
        Instant evaluationAsOf,
        Manifest manifest,
        List<Event> events
    ) {
        public SourceSnapshot {
            require(snapshotId);
            require(cohortId);
            Objects.requireNonNull(evaluationAsOf);
            Objects.requireNonNull(manifest);
            events = List.copyOf(events);
        }
    }

    public record RuleSpec(
        String ruleId,
        String ruleVersion,
        String semanticsId,
        long thresholdMinor,
        boolean inclusiveLowerBound
    ) {
        public RuleSpec {
            require(ruleId);
            require(ruleVersion);
            require(semanticsId);
        }
    }

    public record MetricContract(
        String metricId,
        String contractVersion,
        String populationPolicy,
        String grain,
        String denominatorPolicy,
        String unit,
        String missingPolicy,
        String normalizationVersion
    ) {
        public MetricContract {
            require(metricId);
            require(contractVersion);
            require(populationPolicy);
            require(grain);
            require(denominatorPolicy);
            require(unit);
            require(missingPolicy);
            require(normalizationVersion);
        }
    }

    public record Check(
        String eventId,
        String snapshotId,
        String ruleVersion,
        Outcome outcome,
        String reason
    ) {}

    public record Observation(
        SourceSnapshot snapshot,
        RuleSpec rule,
        MetricContract contract,
        int passed,
        int failed,
        int unknown,
        int notApplicable,
        int denominator,
        Measurement measurement,
        SourceCoverage sourceCoverage,
        List<Check> checks
    ) {
        public Observation {
            checks = List.copyOf(checks);
        }
        public int total() {
            return passed+failed+unknown+notApplicable;
        }
        public BigDecimal passRatePercent() {
            if (denominator==0
                || measurement!=Measurement.FINAL
                || sourceCoverage!=SourceCoverage.PASS
                || unknown!=0
                || notApplicable!=0) {
                throw new IllegalStateException(
                    "UNTRUSTED_OR_DIFFERENT_DENOMINATOR");
            }
            return BigDecimal.valueOf(passed)
                .multiply(BigDecimal.valueOf(100))
                .divide(
                    BigDecimal.valueOf(denominator),
                    4,RoundingMode.HALF_UP);
        }
    }

    public record Bridge(
        Observation oldA, Observation newA,
        Observation oldB, Observation newB
    ) {
        public int denominator() {
            return oldA.denominator();
        }
        public int observedChangeCount() {
            return newB.passed()-oldA.passed();
        }
        public int ruleFirstCount() {
            return newA.passed()-oldA.passed();
        }
        public int dataUnderNewCount() {
            return newB.passed()-newA.passed();
        }
        public int dataUnderOldCount() {
            return oldB.passed()-oldA.passed();
        }
        public int ruleAtBCount() {
            return newB.passed()-oldB.passed();
        }

        // Arg = twice the count delta, allowing half-event
        // Shapley effects to be converted without doubles.
        private BigDecimal percentagePointsTwice(
            long twiceCount
        ) {
            return BigDecimal.valueOf(twiceCount)
                .multiply(BigDecimal.valueOf(50))
                .divide(
                    BigDecimal.valueOf(denominator()),
                    4,RoundingMode.HALF_UP);
        }

        public BigDecimal observedDeltaPP() {
            return percentagePointsTwice(
                2L*observedChangeCount());
        }
        public BigDecimal ruleFirstPP() {
            return percentagePointsTwice(
                2L*ruleFirstCount());
        }
        public BigDecimal dataUnderNewPP() {
            return percentagePointsTwice(
                2L*dataUnderNewCount());
        }
        public BigDecimal dataUnderOldPP() {
            return percentagePointsTwice(
                2L*dataUnderOldCount());
        }
        public BigDecimal ruleAtBPP() {
            return percentagePointsTwice(
                2L*ruleAtBCount());
        }
        public BigDecimal symmetricRulePP() {
            return percentagePointsTwice(
                ruleFirstCount()+ruleAtBCount());
        }
        public BigDecimal symmetricDataPP() {
            return percentagePointsTwice(
                dataUnderNewCount()+dataUnderOldCount());
        }
    }

    static void require(String text) {
        if (text==null || text.isBlank())
            throw new IllegalArgumentException(
                "MISSING_ID");
    }

    static void verify(boolean condition,String label) {
        if(!condition)
            throw new AssertionError(label);
    }

    static Instant time(String time) {
        return Instant.parse(
            "2026-12-10T"+time+"Z");
    }

    public static RuleSpec v1() {
        return new RuleSpec(
            "amount.minimum","v1",
            "amount-VND-minor-gt-zero",0L,false);
    }

    public static RuleSpec v2() {
        return new RuleSpec(
            "amount.minimum","v2",
            "amount-VND-minor-ge-100",100L,true);
    }

    public static MetricContract contract() {
        return new MetricContract(
            "dq.amount.valid_rate","contract-v1",
            "T1/ORDER_API/SALE_CONFIRMED/W0",
            "canonical_source_event",
            "ALL_CANONICAL_EVENTS",
            "VND_MINOR","NULL_IS_FAIL",
            "amount-minor-normalization-v1");
    }

    static List<Event> events(boolean correctedE003) {
        Long[] amounts = {
            0L,50L,99L,100L,101L,500L,
            999L,1000L,-5L,null,200L,10000L
        };
        if (correctedE003) amounts[2]=120L;
        List<Event> result=new ArrayList<>();

        for(int i=0;i<amounts.length;i++) {
            String n=String.format(
                java.util.Locale.ROOT,"%03d",i+1);
            String minute=String.format(
                java.util.Locale.ROOT,"%02d",i);
            result.add(new Event(
                "E"+n,"T1","ORDER_API",
                i<6?"P0":"P1","SALE_CONFIRMED",
                time("10:"+minute+":00"),
                amounts[i],"VND"));
        }
        return List.copyOf(result);
    }

    public static SourceSnapshot snapshotA() {
        return new SourceSnapshot(
            "snapshot-A","SALE-W0",
            time("10:20:00"),
            new Manifest(
                "manifest-W0-approved",
                Map.of("P0",6,"P1",6),true,true),
            events(false));
    }

    public static SourceSnapshot snapshotB() {
        return new SourceSnapshot(
            "snapshot-B-corrected-E003","SALE-W0",
            time("11:00:00"),
            new Manifest(
                "manifest-W0-approved",
                Map.of("P0",6,"P1",6),true,true),
            events(true));
    }

    public static Outcome ruleOutcome(
        Event e,RuleSpec rule
    ) {
        if (!"VND".equals(e.currency()))
            return Outcome.UNKNOWN;
        if (e.amountMinor()==null)
            return Outcome.FAIL;
        boolean pass=rule.inclusiveLowerBound()
            ? e.amountMinor()>=rule.thresholdMinor()
            : e.amountMinor()>rule.thresholdMinor();
        return pass?Outcome.PASS:Outcome.FAIL;
    }

    public static Observation evaluate(
        SourceSnapshot snapshot,
        RuleSpec rule,
        MetricContract contract
    ) {
        Set<String> eventIds=new HashSet<>();
        Map<String,Integer> partCounts=new HashMap<>();
        List<Check> results=new ArrayList<>();
        int passed=0,failed=0,unknown=0,na=0;

        for(Event e:snapshot.events()) {
            if(!"T1".equals(e.tenant())
                ||!"ORDER_API".equals(e.source())
                ||!"SALE_CONFIRMED".equals(e.eventKind()))
                throw new IllegalArgumentException(
                    "SCOPE_MISMATCH");
            if(!eventIds.add(e.eventId()))
                throw new IllegalArgumentException(
                    "DUPLICATE_EVENT_ID");
            partCounts.merge(
                e.partition(),1,Integer::sum);

            Outcome outcome=ruleOutcome(e,rule);
            String reason=null;
            switch(outcome) {
                case PASS -> passed++;
                case FAIL -> {
                    failed++;
                    reason=e.amountMinor()==null
                        ? "MISSING_AMOUNT"
                        : "BELOW_MINIMUM_AMOUNT";
                }
                case UNKNOWN -> {
                    unknown++;
                    reason="UNVERIFIED_CURRENCY_UNIT";
                }
                case NOT_APPLICABLE -> na++;
                case ERROR -> {
                    unknown++;
                    reason="EVALUATOR_ERROR";
                }
            }
            results.add(new Check(
                e.eventId(),snapshot.snapshotId(),
                rule.ruleVersion(),outcome,reason));
        }

        Manifest manifest=snapshot.manifest();
        boolean verified=manifest.closed()
            &&manifest.verified();
        boolean complete=verified
            &&snapshot.events().size()==manifest.expected()
            &&partCounts.equals(
                manifest.expectedByPartition());

        return new Observation(
            snapshot,rule,contract,
            passed,failed,unknown,na,
            snapshot.events().size(),
            verified?Measurement.FINAL:Measurement.UNTRUSTED,
            !verified?SourceCoverage.UNKNOWN
                :complete?SourceCoverage.PASS
                    :SourceCoverage.FAIL,
            results);
    }

    static Map<String,String> eventIdentityMap(
        SourceSnapshot snapshot
    ) {
        return snapshot.events().stream().collect(
            Collectors.toMap(Event::eventId,e->
                e.tenant()+"|"+e.source()
                +"|"+e.partition()+"|"
                +e.eventKind()+"|"+e.eventAt()));
    }

    public static CompareVerdict verdict(
        Observation left,Observation right
    ) {
        if(left.measurement()!=Measurement.FINAL
            ||right.measurement()!=Measurement.FINAL
            ||left.sourceCoverage()!=SourceCoverage.PASS
            ||right.sourceCoverage()!=SourceCoverage.PASS
            ||left.unknown()!=0||right.unknown()!=0
            ||left.notApplicable()!=0
            ||right.notApplicable()!=0)
            return CompareVerdict.UNTRUSTED;

        if(!left.contract().equals(right.contract())
            ||!left.snapshot().cohortId().equals(
                right.snapshot().cohortId())
            ||!eventIdentityMap(left.snapshot()).equals(
                eventIdentityMap(right.snapshot()))
            ||left.denominator()!=right.denominator())
            return CompareVerdict.POPULATION_MISMATCH;

        if(!left.rule().ruleId().equals(
                right.rule().ruleId()))
            return CompareVerdict.POPULATION_MISMATCH;

        return left.rule().semanticsId().equals(
            right.rule().semanticsId())
            ? CompareVerdict.COMPARABLE
            : CompareVerdict.BRIDGE_REQUIRED;
    }

    public static Bridge bridge(
        Observation oldA,Observation newA,
        Observation oldB,Observation newB
    ) {
        if(verdict(oldA,oldB)!=CompareVerdict.COMPARABLE
            ||verdict(newA,newB)
                !=CompareVerdict.COMPARABLE
            ||verdict(oldA,newA)
                !=CompareVerdict.BRIDGE_REQUIRED
            ||verdict(oldB,newB)
                !=CompareVerdict.BRIDGE_REQUIRED)
            throw new IllegalArgumentException(
                "BRIDGE_PRECONDITIONS_FAILED");

        if(!oldA.snapshot().snapshotId().equals(
                newA.snapshot().snapshotId())
            ||!oldB.snapshot().snapshotId().equals(
                newB.snapshot().snapshotId()))
            throw new IllegalArgumentException(
                "CROSS_RUN_WRONG_SOURCE_SNAPSHOT");

        return new Bridge(oldA,newA,oldB,newB);
    }

    public static Set<String> newlyFailed(
        Observation oldVersion,
        Observation newVersion
    ) {
        if(verdict(oldVersion,newVersion)
            !=CompareVerdict.BRIDGE_REQUIRED
            ||!oldVersion.snapshot().snapshotId().equals(
                newVersion.snapshot().snapshotId()))
            throw new IllegalArgumentException(
                "NOT_SAME_SNAPSHOT_DUAL_RUN");
        Set<String> oldPassed=oldVersion.checks().stream()
            .filter(c->c.outcome()==Outcome.PASS)
            .map(Check::eventId)
            .collect(Collectors.toSet());
        Set<String> newPassed=newVersion.checks().stream()
            .filter(c->c.outcome()==Outcome.PASS)
            .map(Check::eventId)
            .collect(Collectors.toSet());
        oldPassed.removeAll(newPassed);
        return Set.copyOf(oldPassed);
    }

    public static void main(String[] args) {
        MetricContract contract=contract();
        SourceSnapshot a=snapshotA(),b=snapshotB();
        RuleSpec v1=v1(),v2=v2();

        Observation oldA=evaluate(a,v1,contract);
        Observation newA=evaluate(a,v2,contract);
        Observation oldB=evaluate(b,v1,contract);
        Observation newB=evaluate(b,v2,contract);

        verify(oldA.passed()==9&&oldA.failed()==3,
            "v1(A) must be 9/12");
        verify(newA.passed()==7&&newA.failed()==5,
            "v2(A) must be 7/12");
        verify(oldB.passed()==9&&oldB.failed()==3,
            "v1(B) must be 9/12");
        verify(newB.passed()==8&&newB.failed()==4,
            "v2(B) must be 8/12");

        verify(oldA.total()==12&&newA.total()==12
            &&oldB.total()==12&&newB.total()==12,
            "no missing rule results");
        verify(oldA.denominator()==12
            &&newB.denominator()==12,
            "constant 12-event population");

        verify(verdict(oldA,newB)
            ==CompareVerdict.BRIDGE_REQUIRED,
            "do not directly splice oldA/newB");

        verify(newlyFailed(oldA,newA).equals(
            Set.of("E002","E003")),
            "reclassified on A");
        verify(newlyFailed(oldB,newB).equals(
            Set.of("E002")),
            "reclassified on B");

        Bridge result=bridge(
            oldA,newA,oldB,newB);
        verify(result.observedChangeCount()==-1,
            "naive change -1/12");
        verify(result.ruleFirstCount()==-2
            &&result.dataUnderNewCount()==1,
            "rule first -2 and data +1");
        verify(result.dataUnderOldCount()==0
            &&result.ruleAtBCount()==-1,
            "data first 0 and rule -1");
        verify(result.symmetricRulePP().compareTo(
            new BigDecimal("-12.5000"))==0,
            "symmetric rule -12.5pp");

        System.out.println(
            "A v1="+oldA.passRatePercent()
            +"% | A v2="+newA.passRatePercent()+"%");
        System.out.println(
            "B v1="+oldB.passRatePercent()
            +"% | B v2="+newB.passRatePercent()+"%");
        System.out.println(
            "Naive delta "+result.observedDeltaPP()
            +"pp; rule-first "+result.ruleFirstPP()
            +"pp; data-under-v2 "
            +result.dataUnderNewPP()+"pp");
        System.out.println(
            "Symmetric rule "
            +result.symmetricRulePP()
            +"pp; symmetric data "
            +result.symmetricDataPP()+"pp");
        System.out.println(
            "New FAILs under v2 on A="
            +newlyFailed(oldA,newA));
        System.out.println(
            "PASS: 4 cells, bridge, versions, "
            +"manifest, identities, reclassification");
    }
}
```

### 19.1. What the Code Checks and What It Does Not

The demo guards:

- Each source snapshot has **12 unique canonical event IDs**.
- Manifest expected `P0/P1 = 6/6`, verified and closed.
- Identical business cohort and event identities across A/B.
- A `RuleSpec` cannot be mutated mid-run.
- Missing amount is FAIL; non-VND currency is UNKNOWN.
- `Observation` preserves both source coverage and measurement status.
- `verdict` rejects direct comparison when semantics differ or scope/measurement is untrusted.
- `Bridge` runs only when **all four cells** meet preconditions.
- Java uses **integer count diffs** for attribution; `BigDecimal` is only used to format percentage points.

It **does not** verify cryptographic manifest signatures, raw delivery conflicts, database transactions, effective-time references, owner permissions, thread concurrency, or partner-evidence monetary accuracy. Therefore, **passing demo assertions does not prove production data is READY**.

### 19.2. What Must Be Added for Production?

Add:

- `ruleSpecDigest` and signed registry/approvals.
- `sourceSnapshotDigest`, reference IDs, schema/normalization versions.
- `metricContractFingerprint` independent of actual snapshot ID.
- Separate `Outcome.ERROR` rather than collapsing into UNKNOWN when the evaluator fails.
- `evaluationCoverage` and `expectedRulePairs`.
- Dynamic `tenant/source population scopes` instead of hardcoding `T1`.
- Streaming counts/memory for large datasets.
- Durable immutable observation stores and idempotent result digests.
- Consumer-specific impact reports, evidence ACLs, and retention.

These items are controlled extensions; do not add them casually to a demo and claim a full governance process is deployed.

## 20. Independent Java Assertions and JUnit Parameterized Cases

In a test project with JUnit Jupiter 5, after placing the class above in `src/main/java`, `@ParameterizedTest` can verify the four cells. Use **literal expected values**, never expectations derived from production code.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Set;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class RuleChangeBridgeDemoTest {

    static Stream<Arguments> fourCells() {
        return Stream.of(
            Arguments.of("A","v1",9,3),
            Arguments.of("A","v2",7,5),
            Arguments.of("B","v1",9,3),
            Arguments.of("B","v2",8,4)
        );
    }

    @ParameterizedTest
    @MethodSource("fourCells")
    void exactGoldenCounts(
        String snapshot,String ruleVersion,
        int expectedPass,int expectedFail
    ) {
        var source=snapshot.equals("A")
            ? RuleChangeBridgeDemo.snapshotA()
            : RuleChangeBridgeDemo.snapshotB();
        var rule=ruleVersion.equals("v1")
            ? RuleChangeBridgeDemo.v1()
            : RuleChangeBridgeDemo.v2();

        var observation=RuleChangeBridgeDemo.evaluate(
            source,rule,RuleChangeBridgeDemo.contract());

        assertAll(
            ()->assertEquals(12,observation.denominator()),
            ()->assertEquals(expectedPass,
                observation.passed()),
            ()->assertEquals(expectedFail,
                observation.failed()),
            ()->assertEquals(
                RuleChangeBridgeDemo.SourceCoverage.PASS,
                observation.sourceCoverage())
        );
    }

    @Test
    void ruleChangeRequiresBridgeNotDirectSplicing() {
        var a=RuleChangeBridgeDemo.snapshotA();
        var b=RuleChangeBridgeDemo.snapshotB();
        var c=RuleChangeBridgeDemo.contract();
        var oldA=RuleChangeBridgeDemo.evaluate(
            a,RuleChangeBridgeDemo.v1(),c);
        var newB=RuleChangeBridgeDemo.evaluate(
            b,RuleChangeBridgeDemo.v2(),c);

        assertEquals(
            RuleChangeBridgeDemo.CompareVerdict.BRIDGE_REQUIRED,
            RuleChangeBridgeDemo.verdict(oldA,newB));
    }

    @Test
    void exactAffectedIdsOnSameSnapshot() {
        var a=RuleChangeBridgeDemo.snapshotA();
        var c=RuleChangeBridgeDemo.contract();
        var oldA=RuleChangeBridgeDemo.evaluate(
            a,RuleChangeBridgeDemo.v1(),c);
        var newA=RuleChangeBridgeDemo.evaluate(
            a,RuleChangeBridgeDemo.v2(),c);

        assertEquals(
            Set.of("E002","E003"),
            RuleChangeBridgeDemo.newlyFailed(oldA,newA));
    }

    @Test
    void authorizedCorrectionChangesOnlyNewRule() {
        var c=RuleChangeBridgeDemo.contract();
        var oldA=RuleChangeBridgeDemo.evaluate(
            RuleChangeBridgeDemo.snapshotA(),
            RuleChangeBridgeDemo.v1(),c);
        var oldB=RuleChangeBridgeDemo.evaluate(
            RuleChangeBridgeDemo.snapshotB(),
            RuleChangeBridgeDemo.v1(),c);
        var newA=RuleChangeBridgeDemo.evaluate(
            RuleChangeBridgeDemo.snapshotA(),
            RuleChangeBridgeDemo.v2(),c);
        var newB=RuleChangeBridgeDemo.evaluate(
            RuleChangeBridgeDemo.snapshotB(),
            RuleChangeBridgeDemo.v2(),c);

        assertEquals(0,oldB.passed()-oldA.passed());
        assertEquals(1,newB.passed()-newA.passed());
    }

    @Test
    void symmetricRuleEffectIsMinusTwelvePointFive() {
        var a=RuleChangeBridgeDemo.snapshotA();
        var b=RuleChangeBridgeDemo.snapshotB();
        var c=RuleChangeBridgeDemo.contract();

        var bridge=RuleChangeBridgeDemo.bridge(
            RuleChangeBridgeDemo.evaluate(
                a,RuleChangeBridgeDemo.v1(),c),
            RuleChangeBridgeDemo.evaluate(
                a,RuleChangeBridgeDemo.v2(),c),
            RuleChangeBridgeDemo.evaluate(
                b,RuleChangeBridgeDemo.v1(),c),
            RuleChangeBridgeDemo.evaluate(
                b,RuleChangeBridgeDemo.v2(),c));

        assertEquals(
            0,bridge.symmetricRulePP()
                .compareTo(new java.math.BigDecimal("-12.5000")));
        assertEquals(-1,bridge.observedChangeCount());
    }
}
```

These are **sample tests for learners to run**, not executed CI results. Essential negative tests to add: unverified manifest, missing/extra source partition, duplicate IDs, mismatched cohort, UNKNOWN currency, denominator shift, same rule version with semantic digest drift, and missing event-level evaluations.

## 21. PostgreSQL 15+: Recompute the Four Cells From 12 Events

A CTE query using `VALUES` to avoid creating tables in a production environment. Columns `amount_a` and `amount_b` represent **two source snapshots**, with one correction to E003; `rules` represents two semantic versions.

```sql
WITH base(
    event_id,part_id,amount_a,amount_b
) AS (
    VALUES
      ('E001','P0',  0::BIGINT,    0::BIGINT),
      ('E002','P0', 50::BIGINT,   50::BIGINT),
      ('E003','P0', 99::BIGINT,  120::BIGINT),
      ('E004','P0',100::BIGINT,  100::BIGINT),
      ('E005','P0',101::BIGINT,  101::BIGINT),
      ('E006','P0',500::BIGINT,  500::BIGINT),
      ('E007','P1',999::BIGINT,  999::BIGINT),
      ('E008','P1',1000::BIGINT,1000::BIGINT),
      ('E009','P1', -5::BIGINT,   -5::BIGINT),
      ('E010','P1',NULL::BIGINT,NULL::BIGINT),
      ('E011','P1',200::BIGINT,  200::BIGINT),
      ('E012','P1',10000::BIGINT,10000::BIGINT)
),
snapshots(snapshot_id) AS (
    VALUES ('A'),('B')
),
rules(rule_version,operator_code,threshold_minor) AS (
    VALUES
      ('v1','GT',  0::BIGINT),
      ('v2','GE',100::BIGINT)
),
expanded AS (
    SELECT
      s.snapshot_id,b.event_id,b.part_id,
      CASE WHEN s.snapshot_id='A'
        THEN b.amount_a ELSE b.amount_b
      END AS amount_minor
    FROM base b CROSS JOIN snapshots s
),
checks AS (
    SELECT
      e.snapshot_id,e.event_id,e.part_id,
      r.rule_version,
      CASE
        WHEN e.amount_minor IS NULL THEN 'FAIL'
        WHEN r.operator_code='GT'
          AND e.amount_minor>r.threshold_minor
            THEN 'PASS'
        WHEN r.operator_code='GE'
          AND e.amount_minor>=r.threshold_minor
            THEN 'PASS'
        ELSE 'FAIL'
      END AS outcome
    FROM expanded e CROSS JOIN rules r
)
SELECT
    snapshot_id,
    rule_version,
    COUNT(*) AS denominator,
    COUNT(*) FILTER(WHERE outcome='PASS') AS pass_count,
    COUNT(*) FILTER(WHERE outcome='FAIL') AS fail_count,
    ROUND(
      100.0 * COUNT(*) FILTER(WHERE outcome='PASS')
      / NULLIF(COUNT(*),0),
      4
    ) AS pass_rate_percent
FROM checks
GROUP BY snapshot_id,rule_version
ORDER BY snapshot_id,rule_version;
```

Expected results:

| Snapshot | Rule | Denominator | PASS | FAIL | Rate |
|---|---|---:|---:|---:|---:|
| A | v1 | 12 | 9 | 3 | 75.0000% |
| A | v2 | 12 | 7 | 5 | 58.3333% |
| B | v1 | 12 | 9 | 3 | 75.0000% |
| B | v2 | 12 | 8 | 4 | 66.6667% |

### 21.1. Why Is `COUNT(*)` Equal to 12?

`checks` has **12 canonical source events per snapshot × 1 result per rule version**, after data canonicalization and manifest verification. If raw attempts with retries were used, `COUNT(*)` could bloat. In production, verify source ID uniqueness, expected manifest, and expected result pair counts before aggregation.

### 21.2. Why Use `NULLIF(COUNT(*),0)`?

An empty population must yield an **undefined** rate, never automatically 100%. `NULLIF` prevents division by zero; policy determines empty-valid vs. unknown. Never infer from a `NULL` rate that zero source errors exist.

## 22. SQL: Retrieve the Exact List of Newly Failed Events

On the same snapshot A, query the `PASS(v1) → FAIL(v2)` transition:

```sql
WITH amount_a(event_id,amount_minor) AS (
    VALUES
      ('E001',0::BIGINT),
      ('E002',50::BIGINT),
      ('E003',99::BIGINT),
      ('E004',100::BIGINT),
      ('E005',101::BIGINT),
      ('E006',500::BIGINT),
      ('E007',999::BIGINT),
      ('E008',1000::BIGINT),
      ('E009',-5::BIGINT),
      ('E010',NULL::BIGINT),
      ('E011',200::BIGINT),
      ('E012',10000::BIGINT)
)
SELECT event_id,amount_minor
FROM amount_a
WHERE amount_minor>0
  AND NOT (amount_minor>=100)
ORDER BY event_id;
```

Expected: **E002 (50) and E003 (99)**. Replacing A with post-correction B leaves only **E002 (50)**.

For rules with UNKNOWN/N/A, do not write naive SQL boolean expressions and forget **three-valued logic**. Materialize typed outcomes per event/rule/version and pair-compare:

```sql
SELECT old.event_id,
       old.outcome AS old_outcome,
       new.outcome AS new_outcome
FROM dq_check_result old
JOIN dq_check_result new
  ON old.data_snapshot_id=new.data_snapshot_id
 AND old.event_id=new.event_id
 AND old.rule_id=new.rule_id
WHERE old.rule_version='v1'
  AND new.rule_version='v2'
  AND old.outcome IS DISTINCT FROM new.outcome;
```

This is an **illustrative schema pattern**, assuming `dq_check_result` exists with clear event/run keys; in production, include tenant/source, measurement revision, contract/cutoff, and verify uniqueness before joining. Do not run this snippet directly without creating the underlying schema.

## 23. SQL: Compute the Bridge and Interaction

From the four cells **reconciled against the raw fixture**, compute the decomposition:

```sql
WITH cells(snapshot_id,rule_version,pass_count,denom) AS (
  VALUES
    ('A','v1',9,12),
    ('A','v2',7,12),
    ('B','v1',9,12),
    ('B','v2',8,12)
),
wide AS (
  SELECT
    MAX(pass_count) FILTER (
      WHERE snapshot_id='A' AND rule_version='v1'
    ) AS v1_a,
    MAX(pass_count) FILTER (
      WHERE snapshot_id='A' AND rule_version='v2'
    ) AS v2_a,
    MAX(pass_count) FILTER (
      WHERE snapshot_id='B' AND rule_version='v1'
    ) AS v1_b,
    MAX(pass_count) FILTER (
      WHERE snapshot_id='B' AND rule_version='v2'
    ) AS v2_b,
    MIN(denom) AS common_denom,
    COUNT(DISTINCT denom) AS denom_versions,
    COUNT(*) AS cell_count
  FROM cells
)
SELECT
  CASE
    WHEN cell_count=4 AND denom_versions=1
      THEN ROUND(100.0*(v2_b-v1_a)/common_denom,4)
    ELSE NULL
  END AS observed_delta_pp,
  ROUND(100.0*(v2_a-v1_a)/common_denom,4)
    AS rule_first_pp,
  ROUND(100.0*(v2_b-v2_a)/common_denom,4)
    AS data_under_new_pp,
  ROUND(100.0*(v1_b-v1_a)/common_denom,4)
    AS data_under_old_pp,
  ROUND(100.0*(v2_b-v1_b)/common_denom,4)
    AS rule_at_b_pp,
  ROUND(
    50.0*((v2_a-v1_a)+(v2_b-v1_b))
      /common_denom,
    4
  ) AS symmetric_rule_pp,
  ROUND(
    50.0*((v1_b-v1_a)+(v2_b-v2_a))
      /common_denom,
    4
  ) AS symmetric_data_pp
FROM wide;
```

Expected:

```text
observed_delta_pp  -8.3333
rule_first_pp     -16.6667
data_under_new_pp  +8.3333
data_under_old_pp   0.0000
rule_at_b_pp       -8.3333
symmetric_rule_pp -12.5000
symmetric_data_pp  +4.1667
```

**Caution:** The `cells` CTE above uses the **four verified figures** from Section 21, not a production data source. In production, construct `cells` from evaluation result tables carrying source manifests and semantic contract fingerprints, verifying each cell is unique and FINAL. `MIN(denom)` is meaningful only when `COUNT(DISTINCT denom)=1` and all four cells exist; never use `MIN` to quietly mix different denominators.

## 24. Persist Versioned Observation History in PostgreSQL

Illustrative schema:

```sql
CREATE TABLE dq_metric_observation (
    run_id                 TEXT NOT NULL,
    data_snapshot_id       TEXT NOT NULL,
    source_manifest_id     TEXT NOT NULL,
    cohort_id              TEXT NOT NULL,
    business_window_start  TIMESTAMPTZ NOT NULL,
    business_window_end    TIMESTAMPTZ NOT NULL,
    evaluation_as_of       TIMESTAMPTZ NOT NULL,
    metric_id              TEXT NOT NULL,
    metric_contract_version TEXT NOT NULL,
    rule_id                TEXT NOT NULL,
    rule_version           TEXT NOT NULL,
    rule_semantics_id      TEXT NOT NULL,
    normalization_version  TEXT NOT NULL,
    population_grain       TEXT NOT NULL,
    denominator_policy     TEXT NOT NULL,
    currency_unit          TEXT NOT NULL,
    expected_source_count  BIGINT NOT NULL,
    observed_source_count  BIGINT NOT NULL,
    pass_count             BIGINT NOT NULL,
    fail_count             BIGINT NOT NULL,
    unknown_count          BIGINT NOT NULL,
    not_applicable_count   BIGINT NOT NULL,
    measurement_state      TEXT NOT NULL,
    source_coverage_state  TEXT NOT NULL,
    evidence_digest        TEXT NOT NULL,
    recorded_at            TIMESTAMPTZ NOT NULL
                           DEFAULT now(),

    CONSTRAINT pk_dq_metric_observation PRIMARY KEY (
        run_id,metric_id,rule_id,rule_version
    ),
    CONSTRAINT ck_window CHECK (
        business_window_start < business_window_end
    ),
    CONSTRAINT ck_counts CHECK (
        expected_source_count>=0
        AND observed_source_count>=0
        AND pass_count>=0
        AND fail_count>=0
        AND unknown_count>=0
        AND not_applicable_count>=0
        AND pass_count+fail_count+
            unknown_count+not_applicable_count
            =observed_source_count
    ),
    CONSTRAINT ck_measurement CHECK (
        measurement_state IN (
          'FINAL','PROVISIONAL','UNTRUSTED','MISSING'
        )
    ),
    CONSTRAINT ck_source_coverage CHECK (
        source_coverage_state IN (
          'PASS','FAIL','UNKNOWN'
        )
    )
);
```

In production, add explicit **tenant/source**, rule catalog FKs, reference policy, result revision, and partition-specific grain per real data. This DDL models a minimal event-level metric only, so `pass+fail+unknown+N/A=observed_source_count` **does not apply** to metrics with multiple checks per event or sample-based evaluations. When the metric grain is *rule occurrences*, use `expected_rule_pairs / evaluated_rule_pairs` and matching constraints.

### 24.1. Immutability Does Not Come From the Table Alone

A primary key stops duplicate logical observations, **not overwrites**. Enforce append-only write privileges, immutable evidence digests, audit/revision/`supersedes` relations, or suitable triggers/ledgers. Never carelessly run:

```sql
-- Risk: overwriting history with the latest row.
INSERT INTO dq_metric_observation (...)
VALUES (...)
ON CONFLICT (...) DO UPDATE
SET pass_count=EXCLUDED.pass_count;
```

Retrying the same key with the same digest is idempotent. Same key with a **different digest** must log a conflict/incident or create an authorized revision — never silently overwrite or `DO NOTHING` and lose evidence.

### 24.2. Prevent Data Leaks

`evidence_digest` should be a canonical evidence fingerprint only and must not expose raw customer/order/payment identifiers. `evidence_ref` requires ACLs, retention, and auditing. Dashboards show aggregates; viewing impacted IDs requires separate authorization.

## 25. Why Can Java and SQL Disagree?

| Possibility | Symptom | Test / mitigation |
|---|---|---|
| SQL 3VL `NULL` | Missing amounts not counted as FAIL | Explicit `IS NULL` |
| Java `BigDecimal` vs. SQL `INTEGER` | Rounding divergence | Standardize unit/scale |
| Java `strip` vs. SQL `BTRIM` | Unicode/whitespace divergence | Golden normalization vectors |
| Different event ID namespaces | Different duplicates/grouping | Source identity contract |
| Sample vs. full population | Denominators diverge | Source manifests + scope |
| Inclusive/exclusive boundaries | Window membership differs | Boundary tests |
| Latest reference vs. event-time | Accuracy drift | Pin effective-time policy |
| Clock / as-of divergence | Future/late results differ | `Clock.fixed` / as-of metadata |
| Missing result vs. zero violations | FALSE PASS | Measurement status |
| SQL join multiplying event rows | Inflated counts/ratios | Unique key/pair tests |
| Same code, different dependencies | Reference/env drift | Dependency versions/digest |

Execute the **golden fixture** in both Java and SQL against **independently authored expected outcomes**, never auto-using SQL output as Java's oracle in case both fail identically due to shared upstream ETL bugs.

## 26. Rollback and Data Correction Are Two Different Actions

### 26.1. Rollback Enforcement

If v2 causes an oversized quarantine backlog or hits an implementation bug, temporarily **switch consumer enforcement policy back to v1** with approval. This does not delete v2 results already generated, nor mark v2 FAIL records as PASS. Record the change request, approver, effective time, consumer impact, and recovery steps.

### 26.2. Correct Source Data

Snapshot B fixes E003 from `99 → 120`. That is a data correction, requiring:

- producer/authority evidence;
- keeping both source revisions A and B;
- keeping the event ID and business lineage;
- re-evaluating **both v1 and v2** whenever a bridge is needed;
- reconciling accepted/quarantined facts and publication revisions;
- adding a new source quality observation **without overwriting** A's value at 10:20;
- notifying consumers if already-published data needs restatement.

### 26.3. Backfill Historic Rule Outcomes

Backfilling v2 on A generates `v2(A)` for **apples-to-apples comparison in the same semantic series** as `v2(B)`. Backfilling does not mean v2 was enforced at time A. Store `evaluationMode=BACKTEST` alongside distinct `dataAsOf` and `computedAt`.

## 27. Consumer Readiness Must Be Evaluated Separately

A 75% or 66.67% pass rate does not decide Finance READY. Consumers may require:

```text
manifest expected == observed
source on-time coverage >= SLO threshold
critical amount failures == 0
reference accuracy fully evaluated
accepted facts exact key/value/time parity
approved processing/revision
no hard UNKNOWN/MISSING measurements
```

In the fixture, both rule versions have amount FAILs. If Finance policy demands **zero critical invalid amounts**, both A and B are **BLOCK**. Even if a dashboard sets a "pass rate ≥ 70%" band and `v1(A)=75%` sits inside it, **that band is not a publish license** while unresolved critical violations exist.

### 27.1. Changing Gate Policy Does Not Change Metrics

Suppose the organization temporarily allows amounts 50–99 under a restricted waiver for exploratory reporting. That is a **separate approval/consumer policy**, never editing `v2(E002)=FAIL`. Every exception has an expiry, owner, purpose, and audit trail, and never leaks automatically to full-source Finance feeds.

## 28. Monitoring Rollouts: Measure Both Rule and Measurement

Rollout dashboards should display side by side:

| KPI | Question answered | Grouping |
|---|---|---|
| `v1 valid amount rate` | What is the historical baseline? | Rule v1 + metric contract |
| `v2 valid amount rate` | How does the new policy view the same data? | Rule v2 + same contract |
| Reclassification rate | How many events changed outcomes? | Same snapshot ID |
| PASS→FAIL distinct events | How much new quarantine is created? | Tenant/source/partition |
| UNKNOWN/N/A/ERROR | Are applicability and evaluator healthy? | Rule/status |
| Evaluation coverage | Were all required pairs evaluated? | Expected vs. observed checks |
| Source completeness | Are source events missing? | Verified manifest vs. canonical |
| Shadow-vs-active discrepancy | Do implementation/policy deltas match expectation? | Run mode/version |
| Fact parity | Did accepted events flow accurately to facts? | Snapshot/publish revision |
| Consumer readiness | Is the data product fit for use? | Consumer policy version |
| Collector/monitor health | Zero errors or unmeasured? | Scheduled checks/heartbeats |
| Quarantine backlog/time-to-fix | Can operations absorb the load? | Owner/severity |

Never combine v1 and v2 on one line chart **without series labels**; visuals should show policy-transition bands, rule-version filters, and `BRIDGE_REQUIRED` indicators.

## 29. Alerts and Baselines When Changing Rules

A v1 baseline **does not automatically apply** to v2. For example:

```text
historical v1 pass rate: 75%
historical v2 backtest: 58.3333%
new v2 observed: 66.6667%
```

If an alert `valid rate below 70%` was tuned on v1, v2 will fire constantly even when data quality did not worsen. You must:

1. Use **v2 backtest** to set a new baseline under the same semantic definition.
2. Stratify by tenant/source/partition/weekday/volume.
3. Approve alert thresholds from consumer risk, not just noise reduction.
4. Bind rule version to alert dedup/cooldown/hysteresis.
5. Verify alerts remain sensitive to **actual data regressions** under v2.
6. Never replace hard business gates with statistical anomaly thresholds.

**Baseline monitoring differs from SLA contracts**: alert thresholds can follow historical variance, whereas hard quality acceptance belongs to business owners.

## 30. Handling Population Mix and Simpson's Paradox

Suppose on one day most events come from high-quality P0, and the next day most come from lower-quality P1. The overall rate can fall even though **every individual partition improved**. That is a **population mix** problem — different from rule semantics yet equally misleading.

When comparing changes:

- Keep **cohort/grain and partition mix** fixed when apples-to-apples comparison is needed.
- Report both per-group rates and counts.
- Optionally apply **fixed reference weights** to standardize mix, versioned and disclosed.
- Never assume expected source manifests match observed counts if a source group drops out.
- Distinguish **weighted aggregates** from the simple mean of per-partition rates.

For instance, `(PASS_P0 + PASS_P1) / (N_P0 + N_P1)` is an event-weighted rate; `(rate_P0 + rate_P1) / 2` weights partitions equally — **they are not the same metric**. Changing weighting policies requires a new metric contract version.

## 31. Late Data, Reprocessing, and Window Comparability

Late events can alter:

- observed source completeness after cutoff;
- event membership of historical windows;
- denominators;
- rule outcomes or correction revisions;
- previously published facts requiring restatement.

To compare two timestamps:

```text
business window       fixed
source manifest       verified
evaluation as-of      recorded
event-time watermark  recorded
late-arrival policy   versioned
data snapshot ID      pinned
rule version          pinned
reference snapshot    pinned
```

Never use data arriving at 11:00 to rewrite `onTimeAt10:15` from FAIL to PASS. Update eventual completeness in a new revision while preserving the historical on-time breach. If two metric runs differ in **as-of finality**, mark `NOT_COMPARABLE_YET` instead of attributing deltas.

## 32. Governance and Approval Accountability

| Role | Primary decision | Evidence |
|---|---|---|
| Source Owner | Expected manifest, source corrections | Signed manifests / source revisions |
| Data Steward | Rule meaning, dimension, normalization | Rule Spec and golden test cases |
| Data Owner | Business risk / acceptance | Change request, impact sign-off |
| Platform Engineer | Implementation, versions, replay safety | Build digest, CI parity |
| Data Custodian | Facts, lineage, reprocessing | Exact reconciliation |
| Consumer Owner | Readiness, hard gates, limited-use waivers | Policy version / approval |
| On-call / SRE | Monitoring, rollback, incident response | Alert / runbook timeline |
| Governance / Audit | Exceptions, retention, policy history | Immutable change registry |

One person may wear several hats in small teams, yet business vs. technical decisions must remain separated in the record. Engineering must never loosen SLA acceptance just to cut FAIL counts.

## 33. Operational Change Record Template

```yaml
change_id: DQ-AMOUNT-2026-004
rule_id: amount.minimum
from_semantics: amount-VND-minor-gt-zero
to_semantics: amount-VND-minor-ge-100
metric_id: dq.amount.valid_rate
metric_contract_version: contract-v1
population: T1/ORDER_API/SALE_CONFIRMED/W0
source_manifest: M-W0-approved
backtest_snapshots: [snapshot-A, snapshot-B-corrected-E003]
dual_run_status: VERIFIED_ON_FIXTURE
impact:
  v1_A_pass: 9
  v2_A_pass: 7
  v1_B_pass: 9
  v2_B_pass: 8
  newly_failed_on_A: [E002, E003]
  newly_failed_on_B: [E002]
  rule_first_effect_pp: -16.6667
  data_under_new_pp: 8.3333
  naive_observed_delta_pp: -8.3333
required_approvals:
  - data_owner
  - data_steward
  - finance_consumer_owner
release_strategy: shadow_then_canary_then_enforce
rollback: revert_enforcement_policy_not_delete_observations
note: "Fictional teaching fixture; not an actual approval."
```

Production records also need **approved_by, approved_at, effective_from, evidence refs, code digest, baseline population IDs, waivers, reviewer decisions, rollback conditions, and retention**. Never record `VERIFIED_ON_FIXTURE` as `VERIFIED_IN_PRODUCTION`.

## 34. 70-Scenario Test Suite

These IDs are **test designs** for unit/integration/operational contracts, not 70 automated tests already executed. In CI, each test needs an exact expected oracle and actionable failure output.

| ID | Scenario | Expected |
|---|---|---|
| C01 | v1 amount = 0 | FAIL |
| C02 | v1 amount = 1 | PASS |
| C03 | v2 amount = 99 | FAIL |
| C04 | v2 amount = 100 | PASS |
| C05 | v2 amount = 101 | PASS |
| C06 | NULL in both v1/v2 | FAIL missing |
| C07 | Negative amount | FAIL in both |
| C08 | Non-VND currency | UNKNOWN unit, not PASS |
| C09 | A v1 | 9 PASS / 3 FAIL |
| C10 | A v2 | 7 PASS / 5 FAIL |
| C11 | B v1 | 9 PASS / 3 FAIL |
| C12 | B v2 | 8 PASS / 4 FAIL |
| C13 | A→v2 newly failed IDs | E002, E003 |
| C14 | B→v2 newly failed IDs | E002 |
| C15 | v1 A→B data effect | 0 PASS count |
| C16 | v2 A→B data effect | +1 PASS count |
| C17 | Rule effect on A | -2 PASS count |
| C18 | Rule effect on B | -1 PASS count |
| C19 | Naive net change | -1/12 |
| C20 | Rule-first bridge | -2/12 +1/12 |
| C21 | Data-first bridge | 0/12 -1/12 |
| C22 | Symmetric rule effect | -12.5pp |
| C23 | Symmetric data effect | +4.1667pp |
| C24 | 4-cell bridge missing a cell | BLOCK/UNKNOWN |
| C25 | Metric contract differs | POPULATION_MISMATCH |
| C26 | Rule semantics differs | BRIDGE_REQUIRED |
| C27 | Same semantics, same contract | COMPARABLE |
| C28 | Rule implementation build changes | Regression parity |
| C29 | Same rule ID, unapproved semantic digest | Version collision |
| C30 | Manifest expected 6+6 | Expected 12 |
| C31 | Source observed 6+6 | Coverage 12/12 |
| C32 | P1 missing two events | Source coverage FAIL |
| C33 | Unexpected P2 partition | Scope/manifest FAIL |
| C34 | Manifest unverified | UNTRUSTED |
| C35 | Duplicate canonical event ID | Reject input |
| C36 | Same-ID retry identical payload | One logical event |
| C37 | Same-ID payload conflict | Incident/quarantine |
| C38 | Snapshot A/B changed event ID | Cohort mismatch |
| C39 | Snapshot A/B changed eventAt | Cohort mismatch / qualified revision |
| C40 | Snapshot A/B only E003 amount changed | Authorized correction |
| C41 | Metric denominator all-12 → applicable-11 | Contract version change |
| C42 | NULL policy FAIL→N/A | Bridge / mixed denominator |
| C43 | PASS/FAIL count silently excludes UNKNOWN | Measurement issue |
| C44 | Missing evaluator runs | MISSING, not zero errors |
| C45 | Result retry same digest | Idempotent |
| C46 | Same result key, different digest | Conflict |
| C47 | Source correction after publication | New revision / restatement |
| C48 | Late arrival after cutoff | Preserve cutoff breach |
| C49 | Backtest v2 on A | Mark BACKTEST |
| C50 | Shadow v2 | No double publish |
| C51 | Canary assignment mixed versions | Label per segment |
| C52 | Rollback enforcement | Retain v2 observations |
| C53 | Rule v2 critical FAIL | Consumer gate BLOCK |
| C54 | Change WARN→BLOCK | Consumer policy version |
| C55 | Limited-use waiver | Original FAIL unchanged |
| C56 | Alert baseline v1 reused for v2 | Reject / rebaseline |
| C57 | Partition mix shifts | Report stratified rates |
| C58 | Unicode normalization changed | Rule/contract version review |
| C59 | Currency minor vs. major changed | Unit mismatch |
| C60 | Reference selection latest vs. effective-time | Semantic change |
| C61 | Event window boundary changed | Temporal policy version |
| C62 | SQL NULL comparison | Intentional FAIL/N/A |
| C63 | SQL join multiplies source events | Coverage uniqueness alert |
| C64 | Java and SQL rounding differ | Compare exact counts/precision |
| C65 | 0/0 denominator | UNKNOWN, never auto-100% |
| C66 | Shapley values computed from rounded rates | Tolerance/residual check |
| C67 | Deleted historic v1 result | Audit violation |
| C68 | Corrected v1 bug measurement | New superseding revision |
| C69 | Source reference missing during replay | NOT_REPLAYABLE / UNKNOWN |
| C70 | Code tests green yet data source fails | No consumer READY |

## 35. Eighteen Exercises With Solutions

### 35.1. Exercise A — Comparing Two Dashboard Points

Previous day `v1(A)=75%`, next day `v2(B)=66.6667%`. Is the conclusion "data degraded" valid?

**Answer A:** Insufficient evidence. The two points use **different semantic rules**. Run v1/v2 on both A and B, verify population/manifest, and build a metric bridge.

### 35.2. Exercise B — Pass Rates on A

A has 12 events; v1 passes 9, v2 passes 7.

**Answer B:** `v1(A) = 9/12 = 75%`; `v2(A) = 7/12 ≈ 58.3333%`. Changing rules on A flips two events (**E002 and E003**) from PASS→FAIL.

### 35.3. Exercise C — Pass Rates on B

B corrects E003 `99 → 120`, leaving other events unchanged.

**Answer C:** `v1(B) = 9/12 = 75%`, `v2(B) = 8/12 ≈ 66.6667%`. E003 already PASSed v1 and moves to PASS under v2 after correction.

### 35.4. Exercise D — Rule-First Decomposition

Compute rule effect on A and data effect under v2.

**Answer D:** Rule effect `(7-9)/12 × 100 = -16.6667pp`; data effect `(8-7)/12 × 100 = +8.3333pp`. Net `(8-9)/12 × 100 = -8.3333pp`, which can differ by 0.0001pp when summing rounded figures.

### 35.5. Exercise E — Data-First Decomposition

Compute data effect under v1 and rule effect on B.

**Answer E:** Data effect `(9-9)/12 = 0pp`; rule effect on B `(8-9)/12 × 100 = -8.3333pp`. Net remains -8.3333pp, yet attribution differs from rule-first due to interaction.

### 35.6. Exercise F — Symmetric Attribution

Compute symmetric rule/data effects.

**Answer F:** Rule `(-16.6667 - 8.3333) / 2 = -12.5pp`; data `(0 + 8.3333) / 2 ≈ +4.1667pp`; total ≈ -8.3333pp. This is an **attribution convention**, not proof of causation.

### 35.7. Exercise G — v2 Boundary

Rule v2 `amount >= 100`. How are amounts 99, 100, 101, and NULL scored?

**Answer G:** 99 FAIL, 100 PASS, 101 PASS; NULL is FAIL/`MISSING_AMOUNT` per this lesson's missing policy. Do not treat NULL as N/A if the metric contract still uses all canonical events.

### 35.8. Exercise H — Changing the Denominator

A developer suggests excluding E010 NULL from the denominator, taking `7/11` instead of `7/12` for `v2(A)`.

**Answer H:** That is a **different metric contract** (applicable-only), not directly spliceable; `7/11 ≈ 63.6364%` and `7/12 ≈ 58.3333%` answer two different questions. Version the denominator and rebaseline/bridge.

### 35.9. Exercise I — Same Rule ID, Changed Semantics

A team updates the threshold in config while keeping `ruleVersion=v1`.

**Answer I:** Contract/audit violation. On identical inputs E002/E003 outcomes change, so a new semantic version and compatibility check are required; never let one ID/version represent two meanings.

### 35.10. Exercise J — New Source Receives 10/12

Snapshot B is missing two event IDs yet passes 8/10. Should we say B improved over `v2(A) = 7/12`?

**Answer J:** **No.** Source completeness FAILs, and denominators/cohorts differ. Report 10/12 coverage and missing identities; reconcile/normalize before bridging. `8/10 = 80%` proves no improvement.

### 35.11. Exercise K — Treating UNKNOWN as PASS

A reference lookup timeout leaves the rule UNKNOWN, yet the dashboard counts PASS and prints 100%.

**Answer K:** Wrong. UNKNOWN represents measurement/semantic uncertainty; report coverage and block hard gates when evidence is missing — never count UNKNOWN or ERROR as PASS.

### 35.12. Exercise L — Per-Event Reclassification

On A, which records newly fail when moving v1→v2?

**Answer L:** E002=50, E003=99. E001=0, E009=-5, and E010=NULL already failed under v1; do not double-count those three as "newly failed".

### 35.13. Exercise M — Severity Changes, Outcome Stays

Consumer flips rule v2 FAIL from WARN to BLOCK; must stored `CheckResults` be edited?

**Answer M:** No. The rule `FAIL` stays unchanged; version `ConsumerPolicy` / readiness gate, save approval, and never mutate measurements.

### 35.14. Exercise N — Rollback

After canary, a v2 implementation bug is discovered and enforcement reverts to v1.

**Answer N:** Switch policy routing / effective assignment while keeping all v2 observations already run along with the issue/reason; never delete audit logs or incidents; if corrections are needed, create linked revisions.

### 35.15. Exercise O — Unbacktestable New Rule

A new accuracy v2 rule needs a historical reference snapshot that does not exist.

**Answer O:** Do not fabricate bridge numbers. Report `NOT_REPLAYABLE / UNKNOWN`, separate the series, document the limitation, and gather provenance-backed proxies if policy permits; never pass off current references as historical truth.

### 35.16. Exercise P — SQL/Java Off by 1 PASS

SQL filters NULLs out of the denominator via `NULLIF` (or WHERE), whereas Java counts NULL as FAIL.

**Answer P:** Both sides follow different metric contracts. Compare per-event outcomes, population, missing policy, denominator, and precision; align to one spec and bump versions if meaning changes.

### 35.17. Exercise Q — Rebaselining Alerts

An alert "PASS below 70%" calibrated on v1 keeps firing after rollout because `v2(A) = 58.33%`.

**Answer Q:** Never relax hard gates just to stop alerts. Backtest v2 over historical source snapshots, version baselines/alerts, stratify cohorts, and approve risk tolerance. Keep rule outcomes intact.

### 35.18. Exercise R — Complete Change-Review Report

Is a change request stating only "v2 stricter; canary green" sufficient?

**Answer R:** No. It needs semantic/metric/policy versions, manifest/denominator/source coverage, paired shadow runs, exact impacted IDs, four-cell bridge, effect attribution, unknown/N/A and collector health, consumer impact, authorizations, rollback, evidence/retention, and regression tests. On the fixture, report **75%, 58.3333%, 75%, 66.6667%**, net **-8.3333pp**, and the separated causes.

## 36. Rule-Change Operational Runbook

1. **Create change request** stating business purpose and source/consumer scope.
2. **Classify change type**: semantics, implementation bugfix, denominator, population, units, normalization, reference, severity, or alert.
3. **Capture current contract**: rule/metric/policy versions, queries/grain/missing policy.
4. **Define new version**: rule predicate, applicability, tolerance, reason codes.
5. **Lock evaluation source**: verified manifest, snapshots, business window, as-of, event identity.
6. **Build golden oracle** including deliberate records around boundaries/NULL/UNKNOWN.
7. **Run old/new on the same snapshot**: per-event results, 1 result per required pair.
8. **Inspect reclassification matrix**: PASS→FAIL / FAIL→PASS / UNKNOWN / N/A.
9. **Run historical cohort backtests** without mutating historical observations.
10. **If data corrections exist**, also run same-rule across A/B and the four-cell bridge.
11. **Verify population/denominator compatibility**; mark UNTRUSTED if source is incomplete.
12. **Compute impact**: rule-first/data-first/symmetric as approved.
13. **Slice by groups**: tenant/source/partition/consumer/seasonality.
14. **Verify downstream**: quarantine, accepted→fact exact parity, reported amounts.
15. **Evaluate consumer gates** and waivers separately from measured outcomes.
16. **Collect reviews and approvals** from owner/steward/consumer/engineering.
17. **Run shadow dual-run** with identical source snapshot/as-of/reference selection.
18. **Canary** with explicit assignment, auditing, and kill-switch/rollback.
19. **Enforce new version** with effective timestamp and compatibility notice.
20. **Rebaseline alerts and dashboards** tagged with the new semantic version.
21. **Retain old/new series and bridge evidence**; never silently splice.
22. **Monitor the monitor**, errors, unknowns, pending, and missing source.
23. **Rollback/correct with revisions**; never mutate raw evidence or hard FAILs.
24. **Post-change review**: actual vs. expected impact, incident backlog, and audit.

### 36.1. Applicable Release Checklist

```text
[ ] Data owner approved semantic change
[ ] Metric owner approved denominator/population
[ ] Manifest and source snapshots verified
[ ] Same-snapshot dual-run completed
[ ] Exact event-level transitions reviewed
[ ] Unknown/error/N/A coverage reported
[ ] SQL/Java golden oracle checked
[ ] Four-cell bridge or explicit incomparable verdict
[ ] Consumer readiness/waiver policies reviewed
[ ] Shadow had no production side effects
[ ] Canary monitoring and rollback tested
[ ] Historical observations retained
[ ] Dashboard version labels and baseline updated
[ ] On-call, data steward, consumers informed
```

## 37. Common Pitfalls

| Mistake | Consequence | Right approach |
|---|---|---|
| Splicing v1 and v2 into one series | False data degradation | Semantic version labels / bridge |
| Keeping `ruleVersion` when thresholds change | Audit collision | New immutable semantics |
| Treating every code change as a semantic change | Pointless over-versioning | Separate implementation build |
| Assuming same code = same metric | Reference/population drift | Full contract + lineage |
| Updating historical `pass_count` in place | Unreproducible history | New result revision |
| Backfilling v2 and deleting v1 | Lost decision evidence | Retain dual observations |
| Using latest reference for all history | False accuracy shifts | Effective-time reference policy |
| Skipping manifest check | Missing events flatter rates | Expected vs. observed |
| Counting raw delivery attempts as source events | Retry double-counting | Canonical identity |
| Using `DISTINCT` to hide payload conflicts | Lost evidence | Preserve and quarantine |
| Switching NULL FAIL to N/A unversioned | Mixed denominators | Metric contract change |
| Counting UNKNOWN as PASS | False green | Separate outcome/coverage |
| Missing collector reported as FAIL=0 | Unmeasured misread as clean | `MISSING_MEASUREMENT` |
| Checking only aggregate pass rate | Missed affected business IDs | Reclassification matrix |
| Summing violation counts as row counts | Duplicate attribution | Distinct keys |
| Calling rule-first effect absolute causation | Wrong interaction attribution | State chosen method |
| Summing rounded pp and demanding exact match | False math incident | Exact counts / fractions |
| Ignoring data-first interaction | Arbitrary attribution | Compare both / symmetric |
| Bridging A/B across different cohorts | Unmatched populations | Cohort identity check |
| Changing minor→major currency unannotated | Scale/precision drift | Unit version / decimal policy |
| SQL `NULL` dropped from numerator/denominator | Java/SQL mismatch | Explicit NULL semantics |
| SQL join multiplying rule rows | Wrong PASS count | Unique result-key checks |
| Reusing v1 alert threshold for v2 | False incidents | Rebaseline |
| Lowering hard gate to quiet alerts | Consumer risk | Separate SLO/alert gates |
| Shadow v2 actually publishes | Double side effects | No-write shadow mode |
| Canary lacking per-cohort version tags | Unexplainable mixed metrics | Versioned assignment |
| Deleting v2 results on rollback | Audit loss | Retain observations |
| Waiver overwriting FAIL to PASS | False lineage | Approved limited-use exception |
| Green rule tests = Finance READY | Missed source/business gates | Consumer-specific readiness |
| Not saving changed event IDs | Unknown reprocessing scope | Impact manifest |
| Missing `effective_from` | Ambiguous version rollout | Registry transitions |
| Treating E003 correction as a rule change | Wrong RCA | Separate data revision |
| Skipping monitor-of-monitor | Silent unmeasured gaps | Expected evaluation schedule |
| Logging raw PII in change requests | Data leak | ACL/restricted evidence refs |

## 38. Key Takeaways

**Managing rule changes while keeping metrics comparable** requires far more than tagging `v1/v2` in code. Preserve the **semantic contract** covering population, grain, numerator/denominator, missing/applicability, units, normalization, and temporal/reference policies; persist **measurement lineage** capturing source snapshot, manifest, as-of, rule/metric versions, and evidence. When rules change meaning, keep separate series or build a **backtest/bridge** over compatible cohorts rather than quietly splicing metrics under different definitions.

With the 12-event fixture, rule v1 `amount > 0` yields **9/12 PASS = 75%** on both A and B; rule v2 `amount >= 100` yields **7/12 = 58.3333% on A** and **8/12 = 66.6667% on B**. E003's correction from `99 → 120` flips one record from FAIL→PASS under v2. The net change `v1(A) → v2(B)` of **-8.3333 percentage points** breaks down into a rule-first effect of **-16.6667pp** and a data effect under v2 of **+8.3333pp**; symmetric attribution gives **-12.5pp rule** and **+4.1667pp data**. This is a **conventional decomposition over a verified source**, not a universal causal proof across all data sources.

Operationally, enforce **shadow/dual-run, impacted-ID inventories, approvals, canarying, rollback, alert rebaselining, and immutable history**. A falling quality figure can reflect a stricter standard; a rising figure can reflect missing data or a shifted denominator. **Only controlled definitions, datasets, evidence, and versions make comparisons meaningful.**
