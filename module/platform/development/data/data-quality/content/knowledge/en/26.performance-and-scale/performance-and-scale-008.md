# Using Approximations and Disclosing Error Bounds

## 1. Why do large-scale data quality checks need estimation, without losing control?

In a **DATA_QUALITY** system, rules evaluate **completeness, validity, accuracy, consistency, uniqueness, and timeliness**. Once data reaches hundreds of millions or billions of records, running every `COUNT(DISTINCT)`, quantile, distribution comparison, profiling pass, and cross-source reconciliation at exact precision can consume heavy CPU, RAM, network, and I/O and stretch pipeline validation times.

Several **trend-monitoring** or **preliminary anomaly-detection** problems can accept approximations:

- Estimating distinct customers or devices using **HyperLogLog** or another appropriate sketch.
- Estimating invalid record rates via **designed sampling**.
- Tracking latency quantiles using a **quantile sketch** instead of sorting all observations.
- Using a **Bloom filter** to skip lookups guaranteed absent under the target snapshot, while still verifying candidate matches.
- Rounding or quantizing metrics to reduce storage/transfer cost when the absolute error has a clear bound.

Yet a number like “about 3% error rate” **never entitles** a consumer to assume the dataset meets compliance. When policy mandates zero bad records in a critical transaction stream, sampling or cardinality estimation cannot by itself certify that guarantee.

### 1.1. Three questions that must stay separate

| Question | Example | What must be proven |
| --- | --- | --- |
| **How accurate is it?** | Estimating missing-customer rate. | How is error defined, and what justifies the bounds, coverage, and confidence level? |
| **How much faster/lighter is it?** | Using sketches and samples instead of full scans. | Which benchmark shows bytes, time, memory, and throughput reductions? |
| **Is a decision permitted?** | Opening a release gate when estimated invalid rate is below threshold. | Does policy permit approximation? Is the bound tight enough for a safe decision? |

An algorithm returning fast results with **bounds unsuited to the business objective** can still help alerting dashboards, yet remain unsuitable for gating critical data releases. Even a narrow confidence interval cannot rescue a result when **the source manifest is missing**, the sample is biased, or the rule is `NOT_EVALUATED`.

### 1.2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **exact truth**, **point estimate**, **observed error**, **absolute/relative error**, and **error bounds**.
2. Classify **deterministic guarantees**, **statistical confidence intervals**, **probabilistic algorithmic guarantees**, **empirical RSE**, and **unknown/unbounded** cases.
3. Know when sampling, HyperLogLog, quantile sketches, Bloom filters, or rounding are appropriate for data profiling and monitoring.
4. Explicitly disclose **population, denominator, sample design, seed/manifest, confidence level, epsilon/delta, sketch parameters, version, completeness, and bias caveats**.
5. Work through a dataset of **24 logical events, 28 physical receipts, 4 exact retries, and 4 strata**, comparing the true missing rate **6/24 = 25%** against the sample estimate **4/12 ≈ 33.33%**.
6. Compute **deterministic bounds** for per-record monetary rounding and **distribution-free bounds** for unassessed records.
7. Build PostgreSQL and Java 17 implementations for the full-scan oracle, sample estimator, rounding error, exact global distinct count, and source coverage.
8. Design quality gates that **never turn “uncertain” into PASS**, including when a confidence interval straddles the threshold.
9. Establish benchmarking workflows, drift/bias tracking, sketch version verification, and performance optimization controls at scale.

### 1.3. Keep the two result streams separate

```mermaid
flowchart LR
    A["Expected manifest + fixed snapshot"]
    A --> B["Exact / full validation if required"]
    A --> C["Approximate profiling / sampled checks"]
    B --> D["Exact rule results + evidence"]
    C --> E["Estimate + assumptions + error disclosure"]
    D --> F{"Risk-based publication gate"}
    E --> F
    F --> G["PASS / FAIL / HOLD / NOT_EVALUATED"]
    C --> H["Monitoring, trends, candidate investigations"]
```

**An estimate is a data product carrying metadata and accountability**, not a bare `double` on a dashboard. Every source of error must be disclosed, with an explicit path back to **exact validation** whenever required.

## 2. Error vocabulary: absolute, relative, percentage points, and intervals

### 2.1. Exact truth, estimate, and deviation

Let $\theta$ be the exact measurement for a **defined population and point in time**, and $\hat\theta$ be its estimate.

\[
e=\hat\theta-\theta,\qquad
\operatorname{AbsoluteError}=|\hat\theta-\theta|.
\]

If $\theta\ne 0$:

\[
\operatorname{RelativeError}
=\frac{|\hat\theta-\theta|}{|\theta|}.
\]

If $\theta=0$, the relative error ratio is **undefined**—never divide by 0 or report 0%.

In the example where the true missing rate is **25%** and the estimate is **33.33%**:

- **Signed deviation:** $+8.33$ **percentage points (pp)**.
- **Absolute error on the rate:** $0.08333\ldots$, i.e., $8.33$ pp.
- **Relative error vs the true rate:** $(33.33-25)/25\approx 33.33\%$.

**Do not write “8.33% error” when you mean 8.33 percentage points.** A data rule such as `10% invalid` compares against the **rate** itself, not the relative error of an estimator.

### 2.2. Deterministic bound

If rounding each monetary amount to the nearest multiple of **10 units**, assuming valid representable values, the per-record absolute error is at most **5 units**:

\[
|\tilde x_i-x_i|\le 5.
\]

Across $N$ records:

\[
\left|\sum_{i=1}^{N}\tilde x_i-\sum_{i=1}^{N}x_i\right|
\le\sum_{i=1}^{N}|\tilde x_i-x_i|
\le 5N.
\]

This is a **deterministic** bound derived from the quantization rule and record count, not a 95% interval; never label it “95% confidence”. This bound is **invalidated** by overflow, infinities/NaNs, a different rounding rule, or dropped input records.

### 2.3. Statistical confidence interval (CI)

A **95%** confidence interval is constructed under a **sampling procedure and statistical model with assumptions** such that, under repeated sampling, the interval covers the true parameter at a target frequency of roughly 95% when method conditions hold. It does **not** mean “given the observed sample, the probability that the true parameter lies in this interval is exactly 95%” under frequentist interpretation.

Statistical intervals become invalid or meaningless when:

- The sample is nonprobability (convenience, first-N, or valid-rows-only).
- Stratification and weights are ignored.
- The expected source is incomplete, the source snapshot drifted, or events were improperly deduplicated.
- Thresholds or rules are chosen after peeking at the results without adjustment.
- Sample sizes are small, observations are clustered/correlated, or distributional assumptions fail.

**A CI is not a worst-case guarantee for an individual sample.**

### 2.4. Probabilistic algorithmic guarantee

A sketch may state:

\[
\Pr\left(|\hat\theta-\theta|\le\varepsilon\right)\ge 1-\delta
\]

**only when the algorithm specification and actual implementation rigorously establish this relation** under stated hashing/randomness conditions and chosen parameters. The system must explicitly specify whether $\varepsilon$ represents **absolute rate, relative cardinality, or rank error**, alongside version, scope, and assumptions.

Never infer:

- “RSE 3.25%” ⇒ “every result is off by at most 3.25%”.
- “95% confidence” ⇒ “deterministic guarantee”.
- “1% Bloom false positive rate” ⇒ “1% of records are definitely corrupt”.

### 2.5. Empirical error and calibration

When an **exact oracle** exists for benchmark data, observed error can be measured directly. This is valuable for evaluating an estimator:

```text
actual_exact_rate = 25.00%
estimated_rate    = 33.33%
observed_error    = +8.33 percentage points
```

However, a single observed error on one fixture is **not** an upper bound on future data or SLAs. Test across diverse populations, cardinalities, null/duplicate skew, time windows, tenants, and version drift, and track the distribution of observed error over time.

### 2.6. Checklist of easily misunderstood terms

| Phrase | Proper meaning | What not to assume |
| --- | --- | --- |
| “±5 units per record” | Deterministic rounding bound when rules/values are valid. | 95% statistical interval. |
| “Estimated 33.33%” | An estimator over the defined scope and sample. | True rate is definitely 33.33%. |
| “95% Wilson CI” | Interval with repeated-sampling interpretation under model assumptions. | True rate is random with 95% probability after observing. |
| “HLL RSE 3.25%” | Approximate relative standard error under design/hash/regime. | Absolute worst-case bound of 3.25%. |
| “KLL rank error $\varepsilon$” | Error in sorted rank position under algorithm conditions. | Value error in money/duration $\le\varepsilon$ units. |
| “No Bloom false negatives” | Property of a properly built, intact filter on a matching snapshot. | Guarantee that external missing events never existed in reality. |

## 3. Problem classification: where are approximations acceptable, and where are exact checks mandatory?

### 3.1. Guidelines by DATA_QUALITY dimension

| Quality dimension | Useful approximation | When exact checks or strong guardrails are required |
| --- | --- | --- |
| **Completeness** | Sampled missing-field rate; estimating NULL trends by tenant. | Expected source IDs/partitions and critical required fields prior to publication. |
| **Validity** | Sampling error distributions; sketching drift across numeric domains. | Records actively consumed by transactions/outputs governed by mandatory rules. |
| **Accuracy** | Sampled manual adjudication; approximate distributions. | Ledger/authoritative amount reconciliation or legal/audit obligations. |
| **Consistency** | Bounded rounding for summary dashboards; quantile anomalies. | Cross-system reconciliation needing proof of zero mismatches. |
| **Uniqueness** | HLL distinct estimation; KMV drift monitoring. | Identifying duplicate business keys for deduplication or quarantine. |
| **Timeliness** | Quantile sketch p95/p99 latency for SLA trend tracking. | Auditing individual late events in critical flows or hard deadline breaches. |

These are **design guidelines**, not substitutes for industry or system policy. A `WARN` rule for alerting may tolerate metadata-backed approximations, whereas a release-blocking `CRITICAL` rule requires exact evaluation or an authorized risk-bound proof mechanism.

### 3.2. Three common usage tiers

1. **Exploratory profiling:** approximations are acceptable to spotlight suspect regions; dashboards explicitly display the estimator and uncertainty.
2. **Operational monitoring:** approximations can trigger alerts or escalate to a full scan; define false-alarm/miss rates, SLAs, and fallbacks.
3. **Publication / compliance gates:** enforce policy strictly; if an approximation cannot prove the decision safely, return **`INCONCLUSIVE`/`HOLD`**, trigger exact verification or owner review, and **never default to PASS**.

### 3.3. Recommended structure of a metric result

```json
{
  "metric_id": "dq.customer_missing_rate",
  "quality_dimension": "COMPLETENESS",
  "measurement_kind": "ESTIMATE",
  "value": 0.3333333333333333,
  "unit": "fraction",
  "population": {
    "expected_n": 24,
    "observed_canonical_n": 24,
    "assessed_n": 12,
    "source_manifest": "SYN-24-FINAL",
    "source_snapshot": "SYN-SNAPSHOT-1"
  },
  "estimator": {
    "name": "SYSTEMATIC_FIXED_SAMPLE_DEMO",
    "selection_manifest": "SYN-ODD-POSITIONS",
    "sampling_probability_documented": false
  },
  "uncertainty": {
    "type": "DETERMINISTIC_PARTIAL_IDENTIFICATION",
    "lower": 0.16666666666666666,
    "upper": 0.6666666666666666,
    "confidence_level": null
  },
  "rule_version": "DQ-MISSING-CUSTOMER-v1",
  "decision": "INCONCLUSIVE_EXACT_REQUIRED",
  "is_final_critical_gate": false
}
```

This example is **illustrative lesson JSON**, not a generated runtime file. Only 12 records were inspected in the sample, so `assessed_n=12` while `observed_canonical_n=24`; never replace both with 24. The interval `[4/24, 16/24]` is a **deterministic** bound across the 12 unknown records (computed in detail in Section 5), **not a CI**.

Setting `sampling_probability_documented=false` explicitly signals that the fixture selected fixed positions and does not establish a probability sample. To publish a CI in production, supply an approved sampling plan, inclusion probabilities, and an appropriate variance estimator.

## 4. Golden dataset: 24 logical events, 28 receipts, and four strata

To enable independent cross-checking, we use a **purely synthetic dataset**:

- Source `SYN_ORDER_API`, one source snapshot `SYN-SNAPSHOT-1`, and expected manifest `SYN-24-FINAL` confirming all **24 logical event IDs**.
- Two tenants **A** and **B**, across two business days **2026-12-08** and **2026-12-09**.
- Each tenant/day stratum contains **6 logical events**, totaling **4 strata × 6 = 24**.
- There are **24 original receipts** and **4 verified redeliveries** with identical event ID/version/payload, totaling **28 physical receipts**.
- Amount is `10×i + 1` for event ordinal $i=1,\ldots,24$; simulated currency units, not real financial figures.
- Device keys repeat intentionally to demonstrate exact vs approximate distinct counts; missing customer ID is a **separate** rule—never use device key in place of customer ID.

### 4.1. Record generation rules

| Attribute | Rule |
| --- | --- |
| `event_id` | `E01,E02,...,E24`, event version `v1`. |
| `tenant_id` | `A` for E01–E12; `B` for E13–E24. |
| `business_day` | `2026-12-08` for E01–E06 and E13–E18; `2026-12-09` for E07–E12 and E19–E24. |
| `position_in_stratum` | `1–6` within each six-event group. |
| `amount` | `10×i + 1`: `11, 21, ..., 241`. |
| `device_id` | `D01..D18` for `i=1..18`; E19..E24 repeat `D01..D06`. |
| `customer_id` | `NULL` at `E01,E09,E12,E19,E23,E24`; others are `C-<2-digit ordinal>`, e.g., E02 → `C-02`. |
| `transport retry` | One extra receipt for `E03,E09,E19,E24` with identical bytes/payload. |

### 4.2. Four-stratum table

| Stratum | Events | Missing customer IDs | Population N | Missing exact |
| --- | --- | --- | ---: | ---: |
| A / 08-12 | E01–E06 | E01 | 6 | **1** |
| A / 09-12 | E07–E12 | E09, E12 | 6 | **2** |
| B / 08-12 | E13–E18 | None | 6 | **0** |
| B / 09-12 | E19–E24 | E19, E23, E24 | 6 | **3** |
| **Total** | **E01–E24** | **6 events** | **24** | **6** |

Exact truth:

\[
\mathrm{MissingCustomerRate}
=\frac{1+2+0+3}{24}
=\frac{6}{24}
=\boxed{25\%}.
\]

Other control totals:

```text
original_physical_receipts = 24
verified_redeliveries      = 4  (E03,E09,E19,E24)
all_physical_receipts      = 28
canonical_logical_events   = 24
identity_conflicts         = 0
full_source_presence       = 24/24=100% (confirmed in synthetic manifest)

exact_distinct_device_ids  = 18
distinct_device_ids_A     = 12
distinct_device_ids_B     = 12
exact_distinct_tenant_device_pairs = 24

exact_amount_total        = 3024
```

Do not sum `distinct_device_ids_A + distinct_device_ids_B = 12 + 12 = 24` and report 24 global distinct devices. Six devices `D01..D06` appear in both tenants; **global distinct device IDs = 18**. If the metric calls for distinct `(tenant,device)` pairs, then 24 is right **for that different grain**.

### 4.3. Fixed sample manifest

Select **positions 1, 3, 5** in each stratum, yielding:

```text
A/day08: E01,E03,E05    missing=1
A/day09: E07,E09,E11    missing=1
B/day08: E13,E15,E17    missing=0
B/day09: E19,E21,E23    missing=2

TOTAL sample: n=12 of N=24, missing=4
```

This is a **fixed positional subset for unit testing and illustrating error**—**never call it a simple random sample (SRS)** or derive a 95% CI from it. Passing `seed=42` in code does not convert deterministic positional picking into a valid randomized design either. If a process truly picks a random start per stratum, record the randomization procedure, inclusion probabilities, and matching variance estimator; never apply SRS formulas blindly to systematic selection.

Scaling up by the inverse sampling fraction `24/12 = 2`:

\[
\hat M=2\times 4=8,\qquad
\hat p=\frac{8}{24}=\frac{4}{12}
=\boxed{33.33\ldots\%}.
\]

Compared with the exact oracle:

\[
\hat M-M=8-6=+2,\qquad
\hat p-p=\frac{2}{24}
=\boxed{+8.33\ldots\text{ percentage points}}.
\]

**The +8.33 pp error is observable only because the full fixture truth is known.** It is not an uncertainty bound transferable to a production sample whose truth is unknown.

### 4.4. Amounts in the sample vs full population

With $x_i=10i+1$, $i=1,\ldots,24$:

\[
\sum_{i=1}^{24}x_i
=10\cdot\frac{24\cdot 25}{2}+24
=\boxed{3024}.
\]

Sample indices `1,3,5,7,9,11,13,15,17,19,21,23` have index sum $\sum i = 144$, so:

\[
\mathrm{SampleAmount}
=10\cdot 144+12=1452.
\]

Expanding by factor 2:

\[
\widehat{\mathrm{TotalAmount}}
=2\cdot 1452
=2904;
\qquad
\mathrm{ObservedError}
=2904-3024
=\boxed{-120\text{ units}}.
\]

This is an **estimate from a fixed positional sample**, vulnerable to systematic bias because amounts grow steadily with ordinal index. Never claim 95% coverage without a proven probability design.

### 4.5. Monetary total after quantization

Rounding **each amount** to the nearest multiple of 10:

```text
E01 amount=11  → rounded=10
E02 amount=21  → rounded=20
...
E24 amount=241 → rounded=240

exact sum of 24 amounts       = 3024
sum of per-record rounded    = 3000
actual signed rounding error = -24
per-record maximum error     = 5
sum worst-case absolute bound= 24 * 5 = 120
```

Take care **never to mix**:

- **Sample-based total estimate** `2904`, observed error `−120` (no worst-case guarantee from fixed sampling).
- **Per-record rounding approximation** `3000`, observed error `−24`, **deterministic bound ±120**.
- **Rounding after exact SUM** `3024 → 3020`, observed error `−4`, deterministic bound ±5 for **one final sum rounding**, though it still requires computing the exact SUM first.

That the sample estimate error `−120` happens to equal the per-record rounding bound magnitude `120` in this example is **pure coincidence**; the two numbers have **completely different origins and guarantees** and must never be equated.

## 5. Disclosing deterministic bounds for unassessed data and rounding

### 5.1. Without randomness assumptions: what do we know?

Suppose a **manifest confirms all 24 logical events**, **12 sampled events** were checked accurately finding **4 missing customer IDs**, and the remaining **12 events are unassessed**. Since each event has a binary missing/nonmissing outcome, without any distributional assumption:

\[
\underbrace{4}_{\text{observed errors}}
\le M_{\mathrm{population}}
\le\underbrace{4+12}_{\text{all unassessed fail}}
=16.
\]

Therefore:

\[
\frac{4}{24}
\le p_{\mathrm{population}}
\le\frac{16}{24},
\qquad
\boxed{16.67\%\le p\le 66.67\%}.
\]

This is a **deterministic bound conditional on**: a valid source manifest, 24 distinct identities, reliable evaluation on the 12 assessed records, and binary outcomes on the remaining 12; it requires no distributional assumptions or random sampling. The interval is wide, yet **it makes no false promises**.

The fixture's true value is 25%, inside this interval. The point estimate 33.33% also lies inside it. **Never use a point estimate to artificially narrow a deterministic bound.**

### 5.2. “Partial identification” bounds vs 95% intervals

| Component | In the fixture | Proper interpretation |
| --- | --- | --- |
| Sample observed | 4/12 missing | Twelve records were inspected. |
| Expansion estimate | 8/24 ≈ 33.33% | Factor-of-2 expansion; unguaranteed by itself. |
| Deterministic lower bound | 4/24 ≈ 16.67% | At least four defective records have been observed. |
| Deterministic upper bound | 16/24 ≈ 66.67% | At most all 12 remaining records are also defective. |
| Exact oracle (fixture only) | 6/24 = 25% | Full evaluation; unknown in sample-only production. |

These bounds become directly actionable when **the decision threshold sits cleanly outside**:

- For rule “invalid rate must be **≤10%**”, the **lower bound 16.67% > 10%** alone suffices for **PROVEN_FAIL**. No full scan is needed to know the threshold is breached.
- For rule “invalid rate must be **≤30%**”, the interval `[16.67%, 66.67%]` **straddles 30%**. Neither PASS nor FAIL is proven; return **`HOLD`/`INCONCLUSIVE` and evaluate more records**. Point estimate 33.33% is **not** enough for an exact verdict.
- For rule “zero missing records allowed”, observing 4 defects **already proves FAIL** under that rule.

**Never** rebrand these cases as “rate FAILS at 100% confidence”. The exact claim is **an observed lower bound exceeding the policy threshold**, conditional on verified source identity and trustworthy sample inspection. How many additional defects exist in the unread portion remains unknown.

### 5.3. When expected record counts are unknown, bounds lose validity

Suppose `expected_n=24` came from counting **currently observed rows**, whereas the real source emitted 30 events and 6 vanished completely. Then the true denominator is 30, not 24; `[4/24, 16/24]` does not govern the expected population.

Keep distinct:

```text
source_expected_n           = 24 (from independent final manifest)
observed_canonical_n       = 24
sample_assessed_n          = 12
not_assessed_n             = 12
missing_field_in_sample_n  = 4
source_presence_coverage   = 24/24=100%
rule_evaluation_coverage   = 12/24=50%
```

**100% source presence does not imply 100% rule evaluation.** When the source manifest is unfinalized or an authoritative reference is missing, mark the metric `SOURCE_COVERAGE_UNKNOWN` / `NOT_EVALUATED_REFERENCE`; any bound using 24 applies strictly to the **confirmed observed subset**, never extrapolated to unknown records.

### 5.4. Quantization: bounds and observed error

When rounding each amount to the nearest multiple of 10 via *round to nearest*, per record:

\[
|\tilde x_i-x_i|\le 5.
\]

In the golden dataset:

\[
\tilde T=\sum_{i=1}^{24}\tilde x_i=3000,\qquad
T=\sum_{i=1}^{24}x_i=3024.
\]

We have:

\[
|\tilde T-T|=24\le 5\cdot 24=120.
\]

Given only $\tilde T=3000$ and count 24 without knowing exact $T$, the **deterministic guarantee interval** is:

\[
\boxed{2880\le T\le 3120}.
\]

Never call `[2880, 3120]` a “95% CI”. It relies on **exact adherence to the rounding rule, zero dropped/duplicated records, and exact $N=24$**.

### 5.5. Bound on rounding after sum vs sum of rounded values

| Approach | Computation order | Result | Bound on total error |
| --- | --- | ---: | --- |
| A | Round each `x_i` then SUM. | **3000** | `≤24×5=120`. |
| B | SUM exact 24 records then round once. | **3020** | `≤5`. |
| C | Use 12 sampled records and double. | **2904** | No ±120 guarantee despite matching magnitude. |

Approach B keeps tighter error **yet still requires computing the exact SUM first**, so it does not save as much compute as A. If B replaces the exact sum with another approximate SUM before final rounding, `±5` covers only the **final rounding step**—the error bound of the **approximate SUM stage** must be added appropriately, never assumed exact.

### 5.6. Composing multiple error bounds

If stage $A$ introduces a deterministic error bound $\varepsilon_1$ and stage $B$ introduces $\varepsilon_2$:

\[
|\hat T-T|\le\varepsilon_1+\varepsilon_2
\]

follows from the triangle inequality **when both bounds apply to the same quantity/scale and hold legitimately**. However, never add two 95% intervals together and still claim 95% coverage without accounting for joint coverage. Across multiple probabilistic bounds, the union bound states:

\[
\Pr(\text{at least one bound fails})
\le\sum_i\delta_i.
\]

To keep joint non-failure probability at least 95%, allocate $\sum_i\delta_i\le 0.05$ across steps (assuming each step's guarantee holds); the union bound requires **no** independence assumption, though every constituent bound and its validity conditions must still hold.

### 5.7. Directional rounding risk and bias

Every golden amount ends in digit 1, so rounding to nearest 10 always rounds down by 1; total error is **−24** rather than canceling randomly. Dashboards summing pre-rounded records accumulate same-sign bias. Mitigate this by:

- Never assuming rounding errors are independent, symmetric, or zero-mean.
- Recording `rounding_mode`, `scale`, and `applied_before_or_after_aggregation`.
- Testing `x.5` boundaries, negatives, overflow, and currency scales.
- Computing the bound using actual covered records—never substitute `N=24` if 12 records were skipped.
- Using **exact decimals** and snapshot audits for critical ledger reconciliation instead of per-record rounding.

## 6. Sampling error: probability designs, Wilson intervals, and traps

### 6.1. When is interpreting a CI legitimate?

To evaluate a **fixed population** using frequentist inference from a sample, require:

1. **Complete sampling frame:** canonical IDs belonging to the population must be identified.
2. **Explicit selection design:** simple random sampling without replacement (SRSWOR), stratified random, cluster sampling, PPS, or another documented design.
3. **Known/properly estimated inclusion probabilities $\pi_i>0$**, with explicit weights and nonresponse handling.
4. **Consistent, accurate outcome measurement** under pinned rule, input, and reference versions.
5. **Variance/interval estimator matching the sampling design**, including finite-population correction when meaningful.
6. **Pre-specified confidence level and multiple-testing policy** prior to choosing thresholds.

Merely saying “take 10% of rows”, “take the first 1,000 rows”, “pick every second record”, or “use the same seed” is **insufficient**. Nonprobability sampling suffers systematic bias across time, tenants, sources, regions, and defect clusters.

### 6.2. Wilson score interval example for a proportion

To illustrate proper CI interpretation, consider **a separate scenario independent of the golden 24 events**: **100 independent Bernoulli observations (or model-compatible trials)** with 5 failures (`FAIL`). Using a two-sided 95% Wilson interval with $z\approx 1.96$:

\[
\hat p=\frac{x}{n}=\frac{5}{100}=0.05.
\]

\[
\begin{aligned}
D&=1+\frac{z^2}{n},\\
C&=\frac{\hat p+\frac{z^2}{2n}}{D},\\
H&=\frac{z}{D}
\sqrt{\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}},\\
\mathrm{WilsonCI}&=[C-H,\ C+H].
\end{aligned}
\]

With $n=100,x=5,z=1.96$:

\[
\boxed{\mathrm{WilsonCI}_{95\%}\approx[2.15\%,\ 11.18\%]}.
\]

**This interval applies to a proportion under 100 model-compliant observations**—it does not apply directly to the fixed-position 12/24 fixture, does not incorporate source coverage, and ignores systematic measurement bias. When sampling without replacement from a finite population at high sampling fraction, apply a design-appropriate method with **finite-population correction** rather than defaulting to binomial Wilson.

### 6.3. Zero errors in the sample ≠ zero errors in the population

Even with an SRS sample of $n=100$ and $x=0$ `FAIL`s, point estimate is 0 yet uncertainty remains. Under independent Bernoulli trials, a one-sided 95% upper confidence bound inverting $(1-p)^{100}=0.05$ yields:

\[
p_{\mathrm{upper}}
=1-0.05^{1/100}
\approx 2.95\%.
\]

This is **not** a deterministic bound; cluster correlation, selection bias, drift, or missing manifests invalidate it. It illustrates why **0 observed FAILs** cannot alone certify **0 population FAILs**.

### 6.4. Stratified estimators and weights

With $H$ strata, total population $N=\sum_h N_h$, stratum sample sizes $n_h$, and stratum sample invalid rates $\hat p_h$, the stratified proportion estimator is:

\[
\hat p_{\mathrm{strat}}
=\sum_{h=1}^{H}\frac{N_h}{N}\hat p_h.
\]

When each stratum has population 6 and sample 3 as in the golden dataset:

```text
A/day08: sampled_missing=1/3
A/day09: sampled_missing=1/3
B/day08: sampled_missing=0/3
B/day09: sampled_missing=2/3
```

\[
\hat p_{\mathrm{strat}}
=\frac{1}{4}\left(\frac{1}{3}+\frac{1}{3}+0+\frac{2}{3}\right)
=\frac{1}{3}.
\]

Because all strata share size 6 and sample size 3, the estimator matches $4/12$. If stratum population sizes differ, **never** take an unweighted average of the four sample rates without weighting by $N_h/N$.

**Reminder:** the lesson's sample table fixes positions deterministically and **lacks evidence of random selection**. The formula above describes weighted expansion; it **does not grant a valid CI**. Under **within-stratum SRSWOR**, a standard variance estimator takes the form:

\[
\widehat{\operatorname{Var}}(\hat p_{\mathrm{strat}})
=\sum_h\left(\frac{N_h}{N}\right)^2
\left(1-\frac{n_h}{N_h}\right)
\frac{s_h^2}{n_h},
\]

where $s_h^2$ is the sample variance of defect indicators in stratum $h$; this formula requires **properly executed random selection**, accurate outcome measurement, and adequate sample size per stratum to estimate variance. Never use it to attach a 95% CI to the fixed-position manifest.

### 6.5. Clustered sampling and skew

Selecting 100 records that all come from **one source partition** induces strong outcome correlation; treating them as 100 independent Bernoulli trials severely understates variance. Similarly:

- Reading only the newest partitions while ignoring historical data.
- Sampling only successfully parsed rows, dropping all parse failures.
- Sampling one large tenant and extrapolating to smaller tenants.
- Sampling after filtering `customer_id IS NOT NULL` to estimate missing rate.
- Treating event retries as independent observations.
- Sampling by ingest time when the rule evaluates event time.

Explicitly define **strata, cluster IDs, sampling frame, nonresponse, weights, and correction logic**. Across multiple source/tenant/day dimensions, use stratified monitoring while checking effective sample sizes and uncovered gaps.

### 6.6. Multiple testing and temporal “peeking”

Testing 100 rules daily with separate two-sided 95% CIs lets the probability that **at least one** interval misses exceed 5% across the check suite. A naive union bound:

\[
\Pr(\text{any false coverage across 100 intervals})
\le 100\cdot 0.05
\]

gives a vacuous upper bound of 5 (capped at probability $\le 1$). To enforce **family-wise noncoverage $\le 5\%$** simply, allocate $\delta=0.05/100=0.0005$ per interval via Bonferroni (provided each interval meets coverage assumptions), widening intervals. More efficient methods can be used depending on dependence and goals.

Repeatedly checking a sample every minute and stopping as soon as numbers look good **breaks fixed-sample coverage guarantees** without sequential-valid inference or alpha spending. Continuous monitoring with proven error control requires **anytime-valid confidence sequences** or a dedicated sequential design—never treat naive rolling 95% CIs as valid 95% coverage at arbitrary stopping times.

### 6.7. Wilson intervals do not protect against measurement bias

Even a genuine random sample remains biased if:

- SQL and Java apply different rule logic to the same record.
- The reference snapshot is incomplete and failed lookups are labeled `FAIL`.
- An entire source partition went missing.
- A consent/PII segment is inaccessible and silently dropped from the frame.
- Duplicate deliveries are counted as independent draws.

In those cases, increasing $n$ and shrinking the CI merely makes a **wrong conclusion appear more confident**. Frame quality, data lineage, sampling design, and measurement semantics matter every bit as much as sample size.

## 7. Sketches: which are estimators, and which are zero-false-negative filters?

### 7.1. HyperLogLog (HLL) for `COUNT(DISTINCT)`

HLL hashes each key into registers and merges sketches to estimate cardinality. In standard HLL within its valid operating regime under idealized hashing, the **relative standard error** is typically:

\[
\operatorname{RSE}\approx\frac{1.04}{\sqrt m},
\]

where $m$ is the number of registers. For example, with $m=1024$:

\[
\operatorname{RSE}\approx\frac{1.04}{32}
=\boxed{3.25\%}.
\]

**RSE is not a worst-case bound and does not mean every estimate is within $\pm 3.25\%$.** Multiplying RSE by 1.96 gives a **heuristic normal-approximation interval** in certain regimes, but must never be labeled a 95% guarantee without verifying bias, variance, cardinality regime, hash properties, and implementation behavior.

In the golden dataset:

```text
COUNT(DISTINCT device_id) globally = 18 (exact)
COUNT(DISTINCT device_id) tenant A = 12
COUNT(DISTINCT device_id) tenant B = 12
12 + 12 = 24 is NOT global distinct
```

At tiny cardinality 18, an HLL implementation uses sparse representations or linear-counting corrections; the asymptotic RSE formula **does not describe** small-cardinality behavior accurately. This lesson uses the exact count 18 as its oracle; **never fabricate a specific HLL estimate** without running a concrete extension, configuration, and version.

### 7.2. Sketch merging and CDC resilience

Many HLL implementations support **merging** when sharing identical:

- Hash function + canonicalization version.
- Register precision/representation and implementation compatibility.
- Scope/identity semantics and inclusion policy.

When the same device appears in two partitions, merging HLL sketches accounts for duplicates far better than adding local distinct counts. However, standard HLL **lacks a simple single-key subtraction** to undo an insertion; CDC updates and retractions require rebuilding from corrected state or choosing a deletion-capable structure per contract. Never assume `HLL_after_delete = HLL_before − 1`.

### 7.3. KLL, t-digest, and confusing rank with value error

Quantile sketches estimate percentiles of latency, size, or amounts. For example:

```text
exact p99 latency         = 840 ms (if full scan ran)
sketch estimate p99       = 810 ms (separate hypothetical example)
observed value error      = -30 ms (known only with an exact oracle)
```

A **rank-error** guarantee $\varepsilon n$ bounds how far the returned element's **sorted rank** lies from the target quantile in the observed set—it **does not promise value error $\le\varepsilon$ ms**. If a distribution has a sharp jump near p99, a tiny rank error can produce a large value error. Some KLL implementations provide probabilistic rank guarantees under specific parameters, whereas some t-digest implementations use empirical compression and tail heuristics. Always inspect the **contract of your specific library and version** rather than applying generic $\varepsilon,\delta$ claims across sketches.

When an SLA states “zero events delayed past 1 second”, a p99 estimate below 1 second **does not** prove no events > 1 second exist in the top 1% tail. Use exact max/breach counts or an appropriate control.

### 7.4. Bloom filters are membership filters with false positives

Bloom filters help skip expensive reference joins or lookups. When a Bloom filter is **built properly, fresh, lossless, and free of unsafe deletions** over set $S$:

- `not present` ⇒ the key is **definitely absent from $S$** (zero false negatives under a valid build).
- `maybe present` ⇒ query the authoritative source because **false positives** can occur.

Approximate false-positive rate with $m$ bits, $n$ keys, and $k$ hash functions:

\[
p_{\mathrm{FP}}\approx\left(1-e^{-kn/m}\right)^k.
\]

For instance, $m=128,n=20,k=4$ gives roughly $p_{\mathrm{FP}}\approx 4.66\%$ under ideal assumptions. That is the probability that **a query for a non-member returns “maybe”**, not a rate of corrupt records and never an absolute bound if the filter is stale or inconsistent.

For reference completeness rules, if a customer-snapshot Bloom filter is incomplete, `not present` can fail due to **keys omitted when building the filter** rather than mathematical false negatives. Pin snapshot/version, filter build manifest, reference coverage, and fallback paths.

### 7.5. Count-Min Sketch and frequency anomalies

Count-Min Sketch estimates key frequencies across a stream. Under standard nonnegative inserts and suitable hashing, estimates **never underestimate true frequency** because hash collisions only **inflate** counts. A typical guarantee takes the form:

\[
\hat f_x\le f_x+\varepsilon\|f\|_1
\quad\text{with probability at least } 1-\delta,
\]

under properly sized width, depth, and hash families. This **neither proves** $\hat f_x = f_x$ **nor applies unchanged** to negative updates, floating counts, or non-compliant hash implementations.

For `DATA_QUALITY`, sketches surface hot keys and duplicate spikes to **prioritize investigation**, but should never replace an exact key → event-ID table when proving a specific order was duplicated.

### 7.6. Summary table: selecting methods and disclosing the right error type

| Technique | Goal | Error/uncertainty to disclose | What must never be claimed |
| --- | --- | --- | --- |
| Per-record rounding | Reduce precision/storage | Deterministic absolute bound = unit × count, rounding mode. | It is a statistical CI or preserves exact SUM. |
| Probability sample | Estimate rates or totals | Design, weights, SE/CI, n, N, nonresponse/bias. | 0 sample errors ⇒ 0 population errors. |
| Fixed positional subset | Fast deterministic profiling | Observed estimate and partial-identification bounds if N known. | Has a 95% CI without a probability design. |
| HLL | Approx global distinct | Register precision, hash/version, RSE/bias/regime. | RSE is a worst-case guarantee. |
| Quantile sketch | Approx p95/p99 | Rank/value error definition, algorithm/version, confidence if any. | Rank $\varepsilon$ ⇒ value within $\varepsilon$ ms of truth. |
| Bloom filter | Cut lookups, negative membership | FP model, snapshot completeness/version. | “Maybe present” is a confirmed match. |
| Count-Min | Approx frequencies/hot keys | $\varepsilon/\delta$ conditions, positive update & hash assumptions. | Exact counts of business duplicates. |

Whenever an algorithm or library version changes, persist `sketch_version`, `hash_seed`, `precision`, and `compression`, and calibrate across realistic distributions and tenants. Never merge incompatible sketches or certify PASS from an estimate alone.

## 8. PostgreSQL: full-scan oracle, sample estimator, and deterministic bounds

### 8.1. Self-contained query creating no persistent tables

The SQL below uses only PostgreSQL `generate_series` and `VALUES` CTEs. It builds the 24 logical events, 4 redelivery receipts, identity checks, an independently declared 12-ID sample manifest, and comparable exact/approximate metrics. **Do not** run directly against production tables.

```sql
WITH
source_rows AS (
    SELECT generate_series(1,24)::integer AS i
),
events AS (
    SELECT
        i,
        'E'||LPAD(i::text,2,'0') AS event_id,
        'v1'::text AS event_version,
        CASE WHEN i<=12 THEN 'A'::text
             ELSE 'B'::text END AS tenant_id,
        CASE WHEN (i-1)%12<6
             THEN DATE '2026-12-08'
             ELSE DATE '2026-12-09' END AS business_day,
        ((i-1)%6)+1 AS position_in_stratum,
        CASE WHEN i IN (1,9,12,19,23,24)
             THEN NULL::text
             ELSE 'C-'||LPAD(i::text,2,'0')
        END AS customer_id,
        'D'||LPAD((((i-1)%18)+1)::text,2,'0')
            AS device_id,
        (10*i+1)::numeric AS amount
    FROM source_rows
),
receipts AS (
    SELECT
        'original-'||event_id AS receipt_id,
        e.*
    FROM events AS e

    UNION ALL

    SELECT
        'redelivery-'||event_id AS receipt_id,
        e.*
    FROM events AS e
    WHERE i IN (3,9,19,24)
),
identity_profile AS (
    SELECT
      event_id,
      COUNT(*) AS physical_n,
      COUNT(DISTINCT ROW(
        event_version,tenant_id,business_day,
        customer_id,device_id,amount
      )) AS payload_variant_n
    FROM receipts
    GROUP BY event_id
),
canonical AS (
    SELECT DISTINCT ON (r.event_id) r.*
    FROM receipts AS r
    JOIN identity_profile AS p USING(event_id)
    WHERE p.payload_variant_n=1
    ORDER BY r.event_id,r.receipt_id
),
sample_manifest(event_id) AS (
    VALUES
      ('E01'::text),('E03'),('E05'),
      ('E07'),('E09'),('E11'),
      ('E13'),('E15'),('E17'),
      ('E19'),('E21'),('E23')
),
sampled AS (
    SELECT c.*
    FROM canonical AS c
    JOIN sample_manifest AS s USING(event_id)
),
expected_source(event_id) AS (
    SELECT 'E'||LPAD(i::text,2,'0')
    FROM generate_series(1,24) AS gs(i)
),
presence AS (
    SELECT
      COUNT(*)::bigint AS expected_n,
      COUNT(c.event_id)::bigint AS observed_n,
      COUNT(*) FILTER (
        WHERE c.event_id IS NULL
      )::bigint AS source_missing_n
    FROM expected_source AS x
    LEFT JOIN canonical AS c USING(event_id)
),
exact AS (
    SELECT
      COUNT(*)::bigint AS exact_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS exact_missing,
      COUNT(DISTINCT device_id)::bigint
        AS exact_distinct_devices,
      COUNT(DISTINCT (tenant_id,device_id))::bigint
        AS exact_distinct_tenant_device_pairs,
      COALESCE(SUM(amount),0::numeric)
        AS exact_amount_sum,
      COALESCE(
        SUM(ROUND(amount/10::numeric)*10),
        0::numeric
      ) AS rounded_per_record_sum
    FROM canonical
),
sample_stats AS (
    SELECT
      COUNT(*)::bigint AS sample_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS sample_missing,
      COALESCE(SUM(amount),0::numeric)
        AS sample_amount_sum,
      STRING_AGG(event_id,',' ORDER BY event_id)
        AS sample_ids
    FROM sampled
),
raw_stats AS (
    SELECT
      COUNT(*)::bigint AS raw_receipts_n,
      COUNT(*) FILTER (
        WHERE customer_id IS NULL
      )::bigint AS raw_missing_receipts,
      COALESCE(SUM(amount),0::numeric)
        AS raw_amount_sum
    FROM receipts
),
delivery_stats AS (
    SELECT
      COALESCE(
        SUM(physical_n-1)
          FILTER (WHERE payload_variant_n=1),
        0::numeric
      ) AS verified_retry_surplus,
      COUNT(*) FILTER (
        WHERE payload_variant_n>1
      )::bigint AS identity_conflicts
    FROM identity_profile
)
SELECT
    r.raw_receipts_n,
    p.expected_n,p.observed_n,p.source_missing_n,
    d.verified_retry_surplus,d.identity_conflicts,
    e.exact_n,e.exact_missing,
    e.exact_distinct_devices,
    e.exact_distinct_tenant_device_pairs,
    e.exact_amount_sum,e.rounded_per_record_sum,
    e.rounded_per_record_sum-e.exact_amount_sum
        AS observed_rounding_delta,
    5*e.exact_n AS deterministic_rounding_bound,
    r.raw_missing_receipts,r.raw_amount_sum,
    s.sample_n,s.sample_missing,s.sample_amount_sum,
    s.sample_ids,
    2*s.sample_missing AS estimated_missing_count,
    2*s.sample_amount_sum AS estimated_amount_total,
    2*s.sample_amount_sum-e.exact_amount_sum
        AS sample_total_observed_delta,
    CASE WHEN e.exact_n=0 THEN NULL::numeric
         ELSE e.exact_missing::numeric/e.exact_n
    END AS exact_missing_rate,
    CASE WHEN s.sample_n=0 THEN NULL::numeric
         ELSE s.sample_missing::numeric/s.sample_n
    END AS sample_missing_rate,
    CASE WHEN e.exact_n=0 OR s.sample_n=0
         THEN NULL::numeric
         ELSE
           s.sample_missing::numeric/s.sample_n
           -e.exact_missing::numeric/e.exact_n
    END AS observed_rate_error,
    s.sample_missing AS guaranteed_min_missing,
    s.sample_missing+(e.exact_n-s.sample_n)
        AS guaranteed_max_missing
FROM exact AS e
CROSS JOIN sample_stats AS s
CROSS JOIN raw_stats AS r
CROSS JOIN delivery_stats AS d
CROSS JOIN presence AS p;
```

### 8.2. Expected SQL result

Key fields of the **single returned row**:

```text
raw_receipts_n                       = 28
expected_n                          = 24
observed_n                          = 24
source_missing_n                    = 0
verified_retry_surplus              = 4
identity_conflicts                  = 0

exact_n                             = 24
exact_missing                       = 6
exact_missing_rate                  = 0.25
exact_distinct_devices              = 18
exact_distinct_tenant_device_pairs  = 24
exact_amount_sum                    = 3024

rounded_per_record_sum              = 3000
observed_rounding_delta             = -24
deterministic_rounding_bound        = 120

raw_missing_receipts                = 9
raw_amount_sum                      = 3578

sample_n                            = 12
sample_missing                      = 4
sample_amount_sum                   = 1452
estimated_missing_count             = 8
estimated_amount_total              = 2904
sample_total_observed_delta         = -120
sample_missing_rate                 = 0.333333333333...
observed_rate_error                 = +0.083333333333...
guaranteed_min_missing              = 4
guaranteed_max_missing              = 16
```

**Why is raw missing = 9?** Six original events lack `customer_id`, plus redeliveries of three missing events (E09, E19, E24) ⇒ nine physical receipts have NULL. The fourth redelivery (E03) is not missing. **Why is raw SUM = 3578?** Exact source total 3024 plus retry amounts $31+91+191+241 = 554$ equals 3578. Raw receipt rate `9/28 ≈ 32.14%` is **not** the logical-event missing rate `6/24 = 25%`.

In `expected_source`, IDs are generated with `generate_series` **to keep the example self-contained**. Production must pull the source manifest from an **authoritative independent source**, never synthesize “expected events” from observed rows and claim 100% completeness.

### 8.3. SQL checking each stratum and sample selection

The standalone snippet below generates the same 24 events, marks sample positions, and returns one row per stratum without referencing earlier CTEs:

```sql
WITH events AS (
    SELECT
      i,
      CASE WHEN i<=12 THEN 'A' ELSE 'B' END
        AS tenant_id,
      CASE WHEN (i-1)%12<6
           THEN DATE '2026-12-08'
           ELSE DATE '2026-12-09'
      END AS business_day,
      ((i-1)%6)+1 AS position_in_stratum,
      (i IN (1,9,12,19,23,24)) AS is_missing,
      (((i-1)%6)+1 IN (1,3,5)) AS in_sample
    FROM generate_series(1,24) AS gs(i)
)
SELECT
  tenant_id,business_day,
  COUNT(*) AS population_n,
  COUNT(*) FILTER (WHERE is_missing) AS exact_missing,
  COUNT(*) FILTER (WHERE in_sample) AS sample_n,
  COUNT(*) FILTER (WHERE in_sample AND is_missing)
    AS sample_missing,
  STRING_AGG(
    'E'||LPAD(i::text,2,'0'),','
    ORDER BY i
  ) FILTER (WHERE in_sample) AS sample_ids
FROM events
GROUP BY tenant_id,business_day
ORDER BY tenant_id,business_day;
```

| Tenant/day | Population | Exact missing | Sample | Sample missing |
| --- | ---: | ---: | ---: | ---: |
| A/08 | 6 | 1 | 3 | 1 |
| A/09 | 6 | 2 | 3 | 1 |
| B/08 | 6 | 0 | 3 | 0 |
| B/09 | 6 | 3 | 3 | 2 |

### 8.4. SQL for publishing explicitly labeled rates and bounds

Never output a bare column named `accuracy=0.95`. With `sample_missing=4, sample_n=12, expected_n=24`, emit:

```sql
WITH input AS (
    SELECT
      24::numeric AS expected_n,
      12::numeric AS assessed_n,
      4::numeric AS observed_missing_n
)
SELECT
  'FIXED_POSITION_SAMPLE_DEMO'::text AS method,
  'DETERMINISTIC_PARTIAL_IDENTIFICATION'::text
    AS uncertainty_kind,
  observed_missing_n/NULLIF(assessed_n,0)
    AS descriptive_sample_rate,
  observed_missing_n/NULLIF(expected_n,0)
    AS lower_missing_rate,
  (observed_missing_n+expected_n-assessed_n)
    /NULLIF(expected_n,0)
    AS upper_missing_rate,
  'NONE'::text AS confidence_level,
  CASE
    WHEN observed_missing_n/NULLIF(expected_n,0)>0.10
      THEN 'PROVEN_FAIL_THRESHOLD_10_PERCENT'
    WHEN (observed_missing_n+expected_n-assessed_n)
         /NULLIF(expected_n,0)<=0.10
      THEN 'PROVEN_PASS_THRESHOLD_10_PERCENT'
    ELSE 'INCONCLUSIVE_EXACT_REQUIRED'
  END AS gate_for_max_10pct
FROM input;
```

On the fixture, the **max 10% gate** returns `PROVEN_FAIL_THRESHOLD_10_PERCENT` because the 16.67% lower bound already exceeds 10%. **Never** call this decision “approximate 95% FAIL”, since it rests on observed defective records and a deterministic bound, not a CI.

To test a max 30% rule, replace `0.10` with `0.30` in both branches; the interval straddles 30%, yielding `INCONCLUSIVE_EXACT_REQUIRED`, even though the fixture's exact truth is 25% and a subsequent full scan would decide PASS.

### 8.5. Sketch SQL requires compatible extensions

PostgreSQL **does not include a universal built-in `APPROX_COUNT_DISTINCT`** across every installation/version. Other engines or installed extensions provide HLL/KLL, yet APIs, precisions, merge semantics, and error contracts differ. Before using one, verify:

```text
database/engine version
installed sketch library/extension
hash/canonicalization version
precision/register_count or compression parameter
small-cardinality correction
merge compatibility
delete/update/replay support
calibration evidence and actual error on exact test sets
```

Here, `COUNT(DISTINCT device_id)=18` serves as the **exact oracle**, while HLL is explained mathematically. Never install extensions or fabricate sketch outputs to claim empirical error validation.

### 8.6. Exact truth is not always readily available in production

`exact_missing=6` and `exact_sum=3024` are known only because the fixture is small enough for a full scan. In production:

- Run exact oracles on **canary subsets/periodic audit windows** for calibration.
- When exact truth is unavailable, report **estimate + uncertainty** rather than observed error.
- Confirm source coverage/manifest to lock the population before estimating.
- If an estimator lacks a valid workload guarantee (nonprobability sample, incompatible sketch, source bias), record **`UNCERTAINTY_NOT_QUANTIFIABLE`** instead of inventing bounds.

**A completed SQL query does not guarantee sufficient data-quality coverage**, and returning an exact count over **surviving rows** does not check events dropped upstream.

## 9. Java 17: simulating exact oracle, estimation, error bounds, and independent tests

### 9.1. Java model preserving proper grain

A Java 17 application can run both streams:

- **Exact path:** canonicalize 28 receipts → 24 logical events → count NULLs, distincts, sum, and per-record quantization.
- **Approx path:** select 12 IDs from the fixed sample manifest → compute sample missing/amount → expansion factor 2 and deterministic partial bounds.

Java must not fake a “random sample” using `Set.of`. Statistical intervals require an **approved sampling design** with recorded inclusion probabilities; here we include a separate **`wilson` helper solely for the independent n=100, x=5 example** so learners distinguish interval types.

### 9.2. Single-file `ApproximationDisclosureDemo.java`

The code runs on pure **JDK 17** without databases, JSON libraries, network access, or real data. It neither writes external quality reports nor publishes data.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ApproximationDisclosureDemo {
    private static final Set<Integer> MISSING_ORDINALS =
        Set.of(1,9,12,19,23,24);
    private static final Set<Integer> SAMPLE_ORDINALS =
        Set.of(1,3,5,7,9,11,13,15,17,19,21,23);

    record Event(
        int ordinal,
        String eventId,
        String eventVersion,
        String tenant,
        LocalDate businessDay,
        String customerId,
        String deviceId,
        BigDecimal amount
    ) {}

    record Receipt(String receiptId, Event payload) {}

    record Canonical(
        Map<String,Event> events,
        int verifiedRedeliveries
    ) {}

    record Metrics(
        int assessed,
        int missing,
        BigDecimal amountSum,
        BigDecimal roundedAmountSum,
        Set<String> distinctDevices,
        Set<String> distinctTenantDevicePairs,
        Set<String> eventIds
    ) {}

    record WilsonInterval(double lower, double upper) {}

    private ApproximationDisclosureDemo() {}

    static List<Receipt> goldenReceipts() {
        List<Receipt> result=new ArrayList<>();
        Map<Integer,Event> byOrdinal=new HashMap<>();
        for (int i=1;i<=24;i++) {
            String eventId=String.format(
                Locale.ROOT,"E%02d",i);
            String deviceId=String.format(
                Locale.ROOT,"D%02d",((i-1)%18)+1);
            String tenant=(i<=12) ? "A" : "B";
            LocalDate day=LocalDate.parse(
                ((i-1)%12<6)
                    ? "2026-12-08"
                    : "2026-12-09");
            String customer=MISSING_ORDINALS.contains(i)
                ? null : String.format(
                    Locale.ROOT,"C-%02d",i);
            Event event=new Event(
                i,eventId,"v1",tenant,day,customer,
                deviceId,BigDecimal.valueOf(10L*i+1));
            byOrdinal.put(i,event);
            result.add(new Receipt(
                "original-"+eventId,event));
        }
        for (int i : List.of(3,9,19,24)) {
            Event e=byOrdinal.get(i);
            result.add(new Receipt(
                "redelivery-"+e.eventId(),e));
        }
        return List.copyOf(result);
    }

    static Canonical canonicalize(List<Receipt> receipts) {
        Map<String,Event> byLogicalId=new LinkedHashMap<>();
        Set<String> physicalReceiptIds=new HashSet<>();
        int exactRetries=0;
        for (Receipt receipt : receipts) {
            Objects.requireNonNull(receipt);
            if (!physicalReceiptIds.add(receipt.receiptId())) {
                throw new IllegalStateException(
                    "DUPLICATE_PHYSICAL_RECEIPT_ID");
            }
            Event e=Objects.requireNonNull(receipt.payload());
            Objects.requireNonNull(e.eventId());
            Objects.requireNonNull(e.eventVersion());
            Objects.requireNonNull(e.tenant());
            Objects.requireNonNull(e.businessDay());
            Objects.requireNonNull(e.amount());

            // Valid only because the fixture guarantees global eventId.
            // Production: source + tenant + eventId + version.
            String key=e.eventId()+"|"+e.eventVersion();
            Event previous=byLogicalId.putIfAbsent(key,e);
            if (previous!=null) {
                if (!previous.equals(e)) {
                    throw new IllegalStateException(
                        "IDENTITY_PAYLOAD_CONFLICT: "+key);
                }
                exactRetries++;
            }
        }
        return new Canonical(
            Map.copyOf(byLogicalId),exactRetries);
    }

    static String stratum(Event e) {
        return e.tenant()+"/"+e.businessDay();
    }

    static Metrics summarize(Collection<Event> events) {
        int n=0,missing=0;
        BigDecimal total=BigDecimal.ZERO;
        BigDecimal rounded=BigDecimal.ZERO;
        Set<String> devices=new HashSet<>();
        Set<String> scopedDevices=new HashSet<>();
        Set<String> eventIds=new HashSet<>();
        for (Event e : events) {
            n++;
            if (e.customerId()==null) missing++;
            total=total.add(e.amount());
            rounded=rounded.add(
                e.amount().setScale(-1,RoundingMode.HALF_UP));
            devices.add(e.deviceId());
            scopedDevices.add(e.tenant()+"|"+e.deviceId());
            if (!eventIds.add(e.eventId())) {
                throw new IllegalStateException(
                    "DUPLICATE_CANONICAL_EVENT");
            }
        }
        return new Metrics(
            n,missing,total,rounded,
            Set.copyOf(devices),
            Set.copyOf(scopedDevices),
            Set.copyOf(eventIds));
    }

    static WilsonInterval wilson(
        int successes,int n,double z
    ) {
        if (n<=0 || successes<0 || successes>n
            || !Double.isFinite(z) || z<=0) {
            throw new IllegalArgumentException(
                "BAD_WILSON_PARAMETERS");
        }
        double phat=(double)successes/n;
        double z2=z*z;
        double denominator=1.0+z2/n;
        double center=(phat+z2/(2.0*n))/denominator;
        double halfWidth=(z/denominator)*Math.sqrt(
            phat*(1.0-phat)/n
            +z2/(4.0*n*n));
        return new WilsonInterval(
            Math.max(0.0,center-halfWidth),
            Math.min(1.0,center+halfWidth));
    }

    static void require(boolean ok,String label) {
        if (!ok) throw new IllegalStateException(label);
    }

    static void sameAmount(
        BigDecimal amount,String expected
    ) {
        require(amount.compareTo(
            new BigDecimal(expected))==0,
            "AMOUNT_MISMATCH_EXPECTED_"+expected);
    }

    static void conflictNegativeTest(
        List<Receipt> receipts,Collection<Event> canonical
    ) {
        Event original=canonical.stream()
            .filter(e -> e.eventId().equals("E03"))
            .findFirst().orElseThrow();
        Event conflicting=new Event(
            original.ordinal(),original.eventId(),
            original.eventVersion(),original.tenant(),
            original.businessDay(),original.customerId(),
            original.deviceId(),BigDecimal.valueOf(999));
        List<Receipt> withConflict=new ArrayList<>(receipts);
        withConflict.add(new Receipt(
            "tampered-E03",conflicting));
        boolean caught=false;
        try {
            canonicalize(withConflict);
        } catch (IllegalStateException ex) {
            caught=ex.getMessage().startsWith(
                "IDENTITY_PAYLOAD_CONFLICT");
        }
        require(caught,"CONFLICT_MUST_NOT_BE_DEDUPED");
    }

    public static void main(String[] args) {
        List<Receipt> receipts=goldenReceipts();
        Canonical canonical=canonicalize(receipts);
        Collection<Event> current=canonical.events().values();

        // Synthetic independent "manifest" for ID set coverage check.
        Set<String> expectedIds=new HashSet<>();
        for (int i=1;i<=24;i++) {
            expectedIds.add(String.format(
                Locale.ROOT,"E%02d",i));
        }

        Metrics exact=summarize(current);
        require(receipts.size()==28,"PHYSICAL_COUNT");
        require(canonical.verifiedRedeliveries()==4,
            "RETRY_COUNT");
        require(exact.assessed()==24,"CANONICAL_COUNT");
        require(exact.eventIds().equals(expectedIds),
            "SOURCE_MANIFEST_MISMATCH");
        require(exact.missing()==6,"EXACT_MISSING");
        require(exact.distinctDevices().size()==18,
            "GLOBAL_DISTINCT");
        require(exact.distinctTenantDevicePairs().size()==24,
            "TENANT_DEVICE_DISTINCT");
        sameAmount(exact.amountSum(),"3024");
        sameAmount(exact.roundedAmountSum(),"3000");

        List<Event> sample=new ArrayList<>();
        Map<String,Integer> populationPerStratum=new HashMap<>();
        Map<String,Integer> sampledPerStratum=new HashMap<>();
        Map<String,Integer> missingSamplePerStratum=new HashMap<>();
        for (Event e : current) {
            String group=stratum(e);
            populationPerStratum.merge(
                group,1,Integer::sum);
            if (SAMPLE_ORDINALS.contains(e.ordinal())) {
                sample.add(e);
                sampledPerStratum.merge(
                    group,1,Integer::sum);
                if (e.customerId()==null) {
                    missingSamplePerStratum.merge(
                        group,1,Integer::sum);
                }
            }
        }
        require(populationPerStratum.equals(Map.of(
            "A/2026-12-08",6,"A/2026-12-09",6,
            "B/2026-12-08",6,"B/2026-12-09",6)),
            "STRATUM_COUNTS");
        require(sampledPerStratum.equals(Map.of(
            "A/2026-12-08",3,"A/2026-12-09",3,
            "B/2026-12-08",3,"B/2026-12-09",3)),
            "SAMPLE_STRATUM_COUNTS");
        require(missingSamplePerStratum.equals(Map.of(
            "A/2026-12-08",1,
            "A/2026-12-09",1,
            "B/2026-12-09",2)),
            "SAMPLE_MISSING_BY_STRATUM");

        Metrics sampled=summarize(sample);
        require(sampled.assessed()==12,"SAMPLE_COUNT");
        require(sampled.missing()==4,"SAMPLE_MISSING");
        sameAmount(sampled.amountSum(),"1452");

        int expansionFactor=exact.assessed()/sampled.assessed();
        int estimatedMissing=expansionFactor*sampled.missing();
        BigDecimal estimatedTotal=sampled.amountSum()
            .multiply(BigDecimal.valueOf(expansionFactor));
        require(expansionFactor==2,"EXPANSION_FACTOR");
        require(estimatedMissing==8,"ESTIMATED_MISSING");
        sameAmount(estimatedTotal,"2904");

        int notAssessed=exact.assessed()-sampled.assessed();
        int minMissing=sampled.missing();
        int maxMissing=sampled.missing()+notAssessed;
        require(minMissing==4 && maxMissing==16,
            "DETERMINISTIC_PARTIAL_BOUNDS");
        require(minMissing>0.10*exact.assessed(),
            "MAX_10PCT_PROVEN_FAIL");
        require(
            minMissing<=0.30*exact.assessed()
            && maxMissing>0.30*exact.assessed(),
            "MAX_30PCT_INCONCLUSIVE");

        BigDecimal roundingBound=BigDecimal.valueOf(
            5L*exact.assessed());
        BigDecimal observedRoundingError=
            exact.roundedAmountSum().subtract(
                exact.amountSum()).abs();
        require(roundingBound.compareTo(
            BigDecimal.valueOf(120))==0,
            "ROUNDING_BOUND");
        require(observedRoundingError.compareTo(
            roundingBound)<=0,
            "ROUNDING_BOUND_BREACH");
        sameAmount(observedRoundingError,"24");

        int rawMissing=0;
        BigDecimal rawAmount=BigDecimal.ZERO;
        for (Receipt receipt : receipts) {
            if (receipt.payload().customerId()==null) {
                rawMissing++;
            }
            rawAmount=rawAmount.add(receipt.payload().amount());
        }
        require(rawMissing==9,"RAW_MISSING");
        sameAmount(rawAmount,"3578");

        WilsonInterval ci=wilson(5,100,1.96);
        require(ci.lower()>0.021 && ci.lower()<0.022,
            "WILSON_LOWER");
        require(ci.upper()>0.111 && ci.upper()<0.113,
            "WILSON_UPPER");

        conflictNegativeTest(receipts,current);

        System.out.println(
            "EXACT receipts=28, canonical=24, retries=4,"
            +" missing=6, distinct_devices=18,"
            +" distinct_tenant_devices=24, amount=3024");
        System.out.println(
            "SAMPLE n=12 missing=4 amount=1452,"
            +" expanded_missing=8 expanded_amount=2904");
        System.out.println(
            "PARTIAL_BOUND missing_count=[4,16],"
            +" missing_rate=[16.67%,66.67%]");
        System.out.println(
            "ROUNDING sum_per_record=3000,"
            +" actual_abs_error=24, guaranteed_abs_bound=120");
        System.out.println(
            "RAW receipt_missing=9 receipt_amount=3578");
        System.out.printf(
            Locale.ROOT,
            "WILSON_EXAMPLE n=100 x=5 interval95=[%.2f%%,%.2f%%]%n",
            100.0*ci.lower(),100.0*ci.upper());
        System.out.println(
            "PASS: exact oracle, sample manifest,"
            +" bound disclosure, identity conflict negative test");
    }
}
```

### 9.3. Expected Java output

With JDK 17 available, save as `ApproximationDisclosureDemo.java` and run:

```text
javac ApproximationDisclosureDemo.java
java ApproximationDisclosureDemo
```

Expected output **derived from the code and fixture**, not a claim of runtime compilation during authoring:

```text
EXACT receipts=28, canonical=24, retries=4, missing=6, distinct_devices=18, distinct_tenant_devices=24, amount=3024
SAMPLE n=12 missing=4 amount=1452, expanded_missing=8 expanded_amount=2904
PARTIAL_BOUND missing_count=[4,16], missing_rate=[16.67%,66.67%]
ROUNDING sum_per_record=3000, actual_abs_error=24, guaranteed_abs_bound=120
RAW receipt_missing=9 receipt_amount=3578
WILSON_EXAMPLE n=100 x=5 interval95=[2.15%,11.18%]
PASS: exact oracle, sample manifest, bound disclosure, identity conflict negative test
```

The `wilson` method illustrates **only the separate n=100, x=5 statistical model**. It is **not** called on the fixed 1/3/5 sample of the 24-record fixture to publish a 95% CI. Values `raw_missing=9` and `raw_amount=3578` demonstrate that physical deliveries must not substitute for the canonical event population.

### 9.4. Assumptions and gaps in the Java example

| Topic | In the demo | Needed in production |
| --- | --- | --- |
| Identity | Fixture global `eventId/v1`. | Source/tenant/eventId/version, CDC LSN, revision semantics. |
| Payload equality | Java `record.equals` on typed fields. | Raw/canonical digests, schema, byte/semantic versioning. |
| Sample selection | Hardcoded 12 ordinal IDs. | Approved probability design for CIs, seed/selection logs/inclusion weights. |
| Quantization | `BigDecimal HALF_UP` to nearest 10. | Currency scale/units, numeric overflow checks, algorithm version. |
| Distinct | Exact `Set` over 24 events. | Sketch compatibility, calibration, memory budget, and corrections. |
| Manifest | `E01..E24` generated in fixture. | Independent source-authoritative manifest, cutoffs/partition finality. |
| CI | Separate Wilson `n=100, x=5` example. | Design-based variance, FPC, clustering, multiple testing. |
| Release gate | Two bound comparisons vs threshold. | Signed policy, permissions/risk, full-scan fallback, runtime auditing. |

**Whenever sample selection changes, review the expected oracle per test design**; never edit expectations to match a bug. In production, avoid printing raw customer IDs or sensitive records to console logs when debugging approximate metrics.

### 9.5. Mandatory negative tests

1. Add duplicate `E03/v1` with amount `999`: canonicalizer must throw **`IDENTITY_PAYLOAD_CONFLICT`**, never treat it as a valid retry.
2. Remove E24 from source while manifest expects E24: **source presence = 23/24**, never report full coverage.
3. Add an exact retry of E01: physical receipt count increases while canonical missing count and totals stay unchanged.
4. Change sample positions to `2,4,6` while leaving the old expected estimate: regression oracle must catch the divergence.
5. Compute missing rate over raw receipts: yields `9/28 ≈ 32.14%`, mismatching `6/24`.
6. Sum per-tenant exact distinct counts: yields 24 instead of global 18.
7. Pass fractional, rounding-boundary, or negative `amount` values: must verify bounds, scale, units, and rounding mode.
8. Call Wilson on a nonprobability sample: **never disclose** it as having 95% coverage just because the function returns two numbers.
9. Make reference/source manifest unavailable: transition metric to **`NOT_EVALUATED`/`UNKNOWN`**, never assign PASS just because the sketch fits in memory.
10. Test production event revisions and deletes: current canonical state and sketch state must be version-aware rather than counting both old and new records.

### 9.6. SQL–Java parity must verify exact identity

Both implementations must match on:

```text
canonical_event_ids             = exactly E01..E24
source_expected_ids             = exactly E01..E24
physical_receipts              = 28
verified_retries               = 4
identity_conflicts             = 0
exact_missing_n                = 6
sample_event_ids               = exactly 12 listed IDs
sample_missing_n               = 4
sample_amount_sum              = 1452
exact_amount_sum               = 3024
per_record_rounded_sum         = 3000
deterministic_partial_bounds   = [4,16] / 24
rounding_absolute_bound        = 120
global_device_distinct         = 18
tenant_device_pair_distinct    = 24
```

**Never compare only “24 events, 6 NULLs”**: an engine could skip E01's error and fabricate E02's error while still counting 6. True quality parity requires matching **record IDs, reason codes, amounts, versions, sample manifests, and evidence** whenever gating releases.

## 10. Disclosing uncertainty and designing threshold-based quality gates

### 10.1. Never let an “estimated value” look like an exact result

A well-designed dashboard must never show merely:

```text
Customer completeness: 66.67%  [GREEN?]
```

If 66.67% is $1-\hat p$ from a fixed positional sample, it is **not exact completeness**. Consumers need to see:

- Population grain: **logical event**, not physical receipt.
- Snapshot and expected manifest: all 24 events confirmed, cutoff timestamp.
- Assessed proportion: 12/24, **`rule evaluation coverage = 50%`**.
- Method: fixed positions 1, 3, 5 per stratum (nonrandom in this fixture).
- Estimated missing rate: **33.33%**, no native CI.
- Deterministic missing-rate bounds: **16.67%–66.67%**.
- Policy threshold and verdict: under 30% ⇒ **`INCONCLUSIVE`/`HOLD`**.
- Date, tenant, rule version, owner, and why full evaluation is required.

**Never color a point estimate green** simply because the algorithm produced a number.

### 10.2. Four distinct decision outcomes

| State | Condition | Action |
| --- | --- | --- |
| **`PROVEN_FAIL`** | Lower bound exceeds max threshold (or at least one `FAIL` under zero-tolerance), with verified data/identity. | Report evidenced `FAIL`; no synthetic CI needed. |
| **`PROVEN_PASS_BY_BOUND`** | Upper bound lies strictly inside permitted region, **and policy authorizes bound-based proof** for that rule. | Approve at disclosed assurance level without requiring full evaluation. |
| **`STATISTICAL_DECISION_WITH_RISK`** | Valid statistical interval lies completely inside/outside threshold under policy alpha, with sufficient sample quality. | Decide with disclosed risk probability; prohibited when `CRITICAL` mandates exactness. |
| **`INCONCLUSIVE / HOLD`** | Bounds cross threshold, assumptions break, source incomplete, sketch uncalibrated, or evidence missing. | Evaluate more data, run full scan, or route to owner review. |

**`NOT_EVALUATED`** signals **insufficient inputs to evaluate** (e.g., unavailable source/reference)—never confuse it with **`INCONCLUSIVE` due to uncertainty** after evaluating a valid sample. A rule can report `assessed_n=12`, `unassessed_n=12`, and decision `HOLD`; a completely unarrived snapshot reports `assessed_n=0, source_presence=UNKNOWN`.

### 10.3. Decision behavior across exact thresholds

Suppose the rule states `missing_customer_rate <= τ` (equality matters). For the fixture's deterministic interval `[16.67%, 66.67%]`:

| Max threshold τ | Bound comparison | Verdict under bound logic |
| --- | --- | --- |
| **10%** | Lower 16.67% > 10%. | **`PROVEN_FAIL`**. |
| **30%** | Lower ≤ 30% while upper > 30%. | **`INCONCLUSIVE_EXACT_REQUIRED`**. |
| **70%** | Upper 66.67% ≤ 70%. | **`PROVEN_PASS_BY_BOUND`**, *only if policy permits 50% coverage*. |

For a **`CRITICAL` rule mandating evaluation of every logical record**, even an upper bound ≤ 70% cannot open the gate because **evaluation coverage is only 50%**. Final decision stays **`HOLD_EVALUATION_INCOMPLETE`**. These are two independent conditions: **proven logical predicate** and **fulfilled evaluation obligation**.

### 10.4. Statistical decision illustration from Wilson

In the **separate** example ($n=100, x=5$, SRS/binomial model), two-sided 95% Wilson ≈ `[2.15%, 11.18%]`. Against a 10% max threshold:

- Point estimate 5% appears to PASS.
- Upper bound 11.18% exceeds 10%.
- Lower bound 2.15% sits below 10%.
- **You cannot make a one-sided “safely below 10%” claim at required assurance from that two-sided interval alone**; record `INCONCLUSIVE_STATISTICAL` and increase sample size or run full evaluation.

Against $\tau=12\%$, upper 11.18% ≤ 12% allows **`STATISTICAL_PASS_WITH_RISK`** under accepted policy/risk conditions, **never exact PASS**. Against $\tau=1\%$, lower 2.15% > 1% yields a **statistical FAIL** under test/CI policy—never call it a deterministic bound.

Always disclose **sidedness** and test methodology: using a two-sided 95% interval here is conservative, whereas a one-sided 95% bound has different endpoints. Never conflate 95% confidence with a business SLA saying “zero errors ever”.

### 10.5. Zero-tolerance checks differ from rate checks

If `missing_customer_id` permits **zero missing records**, finding **one NULL record** already establishes a violation on a population with verified identity. The golden sample contains four NULLs, so **`FAIL` is proven** even before discovering all six.

Conversely, proving **zero violations** across the population is impossible from a clean sample alone. With zero sample defects and 12 unassessed events, the deterministic bound on total defects is `[0, 12]`. Never conflate “zero in the sample” with “zero in the population”.

### 10.6. Disclosure JSON contract

Sample JSON for **threshold max 30% on the fixture**, not a live production API response:

```json
{
  "evaluation_id": "SYN-EVAL-008",
  "quality_dimension": "COMPLETENESS",
  "rule_id": "DQ-CUSTOMER-NONNULL",
  "rule_version": "v1",
  "population_grain": "canonical_logical_event",
  "source_snapshot_id": "SYN-SNAPSHOT-1",
  "manifest_id": "SYN-24-FINAL",
  "source_expected_n": 24,
  "source_observed_n": 24,
  "source_presence": 1.0,
  "sample_assessed_n": 12,
  "sample_invalid_n": 4,
  "evaluation_coverage": 0.5,
  "measurement_kind": "APPROXIMATE",
  "estimator": {
    "method": "FIXED_POSITION_EXPANSION_DEMO",
    "sample_manifest_ref": "SYN-ODD-POSITIONS",
    "probability_sampling": false,
    "estimated_invalid_n": 8,
    "estimated_invalid_rate": 0.3333333333333333
  },
  "uncertainty": {
    "kind": "DETERMINISTIC_PARTIAL_IDENTIFICATION",
    "lower_invalid_rate": 0.16666666666666666,
    "upper_invalid_rate": 0.6666666666666666,
    "confidence_level": null,
    "not_a_confidence_interval": true
  },
  "gate": {
    "rule": "invalid_rate <= 0.30",
    "decision": "INCONCLUSIVE_EXACT_REQUIRED",
    "allow_publication": false,
    "reason_code": "BOUND_CROSSES_THRESHOLD"
  },
  "method_version": "SYN-ESTIMATOR-v1",
  "evidence_ref": "restricted://synthetic-evidence/SYN-EVAL-008"
}
```

On dashboards, display **estimate and bounds side by side** with explicit uncertainty labels. Never coerce `confidence_level: null` into “95% by default”. `evidence_ref` here is a synthetic placeholder, not a created or accessible path; production applies ACLs, tenant isolation, and retention.

### 10.7. With multiple algorithms, never cherry-pick the “prettiest bound”

Given:

```text
fixed-position sample estimate=33.33%, no valid CI
HLL distinct estimate=N_hat, RSE model only
quantile sketch rank guarantee on latency
exact source manifest coverage=100%
```

you cannot combine these into “completeness uncertainty ±3.25%” simply because HLL has 3.25% RSE for **cardinality**. Each metric measures a different **quantity, unit, population, and error definition**; combining them requires an explicit model proving their relationship. The RSE of distinct devices is not a CI for the missing-customer rate.

### 10.8. What do approvals and release notes require?

When replacing an exact rule with an approximation, the change proposal should specify:

1. Rule/metric ID, version, owner, tenant/source scopes, and **intended use**.
2. Exact SQL/Java baseline or audit reference.
3. Algorithm/library/hash/version/precision and resource-savings rationale.
4. Sample size, frame, selection method, weights, and randomness/seed if applicable.
5. Error contract: absolute/relative/rank; deterministic/probabilistic/empirical; confidence/$\delta$.
6. Source presence/evaluation coverage and unavailable-reference handling.
7. Calibration across cardinalities, tenants, days, null skew, and cardinality shifts.
8. Threshold logic and exact/full-scan escalation criteria.
9. False-pass/false-fail monitoring, rollback plan, alert dedup, and consumer notices.
10. Formal approval for `CRITICAL` controls—**never** swap the function name while leaving the rule's `PASS` status untouched.

## 11. Performance, memory, and trade-offs when deploying approximations

### 11.1. Sketches reduce memory, but do not automatically reduce bytes read

Consider computing exact distinct counts across 100 million rows:

- An exact `HashSet` stores distinct key data, growing memory with cardinality $D$.
- HLL uses an approximately fixed register budget scaling with $m$ and merges cleanly in distributed execution.
- **Both must still scan/receive every eligible key from the source**, unless backed by persistent incremental sketches, verified storage metadata, or pre-aggregated inputs. HLL alone is neither **partition pruning** nor predicate pushdown.

Thus an HLL query can slash memory, shuffle, and network usage while leaving physical source scans nearly unchanged. Measure **bytes read, CPU hashes, peak memory, network/shuffle, and build/merge cost**, not just sketch footprint.

### 11.2. HLL memory–error trade-off

In a regime satisfying $\mathrm{RSE}\approx 1.04/\sqrt m$:

| Registers $m$ | Approx theoretical RSE | Meaning |
| ---: | ---: | --- |
| 256 | 6.50% | Needs fewer registers, higher noise. |
| 1,024 | 3.25% | Baseline example. |
| 4,096 | 1.625% | Halves RSE; quadruples register count. |
| 16,384 | 0.8125% | Halves RSE again; quadruples register count again. |

This is an **asymptotic model**, not observed errors or guarantees at tiny cardinalities such as 18. Actual byte footprint also includes packing, metadata, sparse/dense modes, and serialization overhead; never assume $m$ registers always occupy $m$ bytes across implementations.

### 11.3. Sampling reduces observations, yet may not reduce scans

| Sampling technique | Can it reduce storage I/O? | Notes |
| --- | --- | --- |
| Reservoir sampling over streaming source | Usually reads **all** events to decide which $n$ to keep. | Cuts memory, does not reduce source reads. |
| Storage/index-backed hash/partition sampling | Can skip some blocks or partitions. | Verify hash identity, randomness assumptions, and coverage. |
| Engine random page/row sample | May reduce pages read depending on implementation. | Sampling unit may be page/cluster, altering variance vs row SRS. |
| Deterministic first-N | May execute quickly. | **Not** a representative probability sample under ordering/skew. |
| Stratified sample with manifest | Can allocate resources across tenants/days. | Ensure all groups carry valid inclusion probabilities/weights for inference. |

**Never** call inspecting only the first 1,000 records a random sample. A source sorted by event time, country, or customer severely skews estimates even at large sample sizes.

### 11.4. Approximate quantiles, precision, and latency

Exact medians and percentiles require sorting or selection over the relevant dataset. A streaming quantile sketch stores a compact summary and often merges cleanly, yet:

- p50 is typically easier to approximate accurately than p99.99 depending on distribution and algorithm.
- Sample/sketch **rank** errors do not guarantee exact breach counts.
- Percentile latency SLOs require clear definitions for **p99 convention**, business windows, late events, time zones, and expected populations.
- When consumers enforce hard per-event deadlines, track **exact breach records** or a conservative bound; sketches serve monitoring and triage.
- A/B benchmarks must compare quantile sketches against exact rank/value oracles across controlled windows to detect bias or tail regressions.

### 11.5. When updates invalidate sketches

| Source of change | Risk | Mitigation |
| --- | --- | --- |
| Same-event retry | Count-Min frequencies inflate if undeduplicated. | Deduplicate to canonical identity before updating sketches. |
| CDC `UPDATE` | Legacy HLL still contains non-current keys. | Rebuild/recompute per version or use deletion-capable sketches. |
| `DELETE`/tombstone | Incremental summaries cannot subtract cleanly. | Retract contributions or rebuild state. |
| Event moves tenant/day | Old and new partition sketches become stale. | Apply versioned retraction and recompute both scopes. |
| Schema/canonicalization change | Same key hashes differently. | Block merging incompatible versions; run dual-run calibration. |
| Source partition missing | Partial estimate published as “final”. | Enforce independent expected manifest, watermark, and coverage gates. |
| Mismatched hash seed/config | Sketch merges silently corrupt results. | Pin immutable sketch method metadata and validate on merge. |

A tiny in-memory sketch **never constitutes a new source of truth**; losing provenance, snapshots, or deletion semantics corrupts quality metrics.

### 11.6. Benchmarking four execution plans

| Plan | Input & computation | Correctness checks |
| --- | --- | --- |
| **`P0` Exact** | Full canonical scan; exact distinct/rates/quantiles. | Oracle per rule and manifest. |
| **`P1` Approx sketch** | Full canonical stream; HLL/KLL/... | Error by dimension, memory, merge/version safety. |
| **`P2` Probabilistic sampling** | Designed sample + weights; may read less if connector supports pruning. | Bias/coverage/CI design, sampled IDs, error calibration. |
| **`P3` Hybrid** | Sketch monitor + exact when risky or near threshold. | Escalation accuracy, missed critical failures, end-to-end SLA. |

Benchmark on the **exact same snapshot**, pinned input/reference versions, output semantics, source coverage, cache/concurrency state, and engine/library versions. For `P2`/`P3`, track **exact-fallback trigger rate**, fallback cost, and **false accepts/false rejects**; a plan that looks fast yet escalates constantly or misses critical failures is net negative.

### 11.7. Choose precision from an error budget, not habit

A realistic requirement might read:

```text
metric=global_distinct_active_devices
use=dashboard trend only
target RSE <=2% under validated HLL regime
dataset=canonical device events
allowed use=monitoring, not uniqueness release gate
exact calibration=weekly on sampled finalized windows
sketch version / hash seed / precision=immutable
source_manifest_and_tenant_coverage=mandatory
```

Under the HLL model $1.04/\sqrt m\le 0.02$:

\[
\sqrt m\ge 52,\qquad m\ge 2704.
\]

If the implementation requires $m=2^p$, choose **the smallest valid precision $\ge 2704$**, namely **4,096 registers**, then **calibrate empirically**. That satisfies only the **RSE model** for one metric; it does not certify worst-case error $\le 2\%$.

### 11.8. Cost of full-scan fallbacks

Suppose:

```text
approximate scan latency = 2 seconds
exact scan latency = 40 seconds
fraction of windows requiring exact fallback = 20%
```

If every window runs approx and 20% trigger exact fallback, expected sequential latency under a simple linear model is:

\[
E[T]=2+0.2\cdot 40
=10\ \text{seconds/window}.
\]

Never equate this analytical model with measured end-to-end latency: queueing, parallelism, preemption, contention, and window distributions behave differently. Frequent fallbacks near thresholds erode approximation savings; track **fallback rate, time-to-final-decision, error budgets**, and consumer SLAs.

## 12. Runbook: operating approximations without hiding data defects

### 12.1. When proposing an approximation in place of an exact rule

1. **Clarify the business question:** is the metric for dashboards, triage, SLA percentiles, or final release gating? Does a zero-tolerance or critical control apply?
2. **Freeze the scope:** source/tenant/day/window, logical entity grain, event versions, rule semantics, and expected manifest.
3. **Select the right technique:** match sample/sketch/rounding/metadata pruning to the measurement; never use HLL to estimate NULL rates without explicit semantics.
4. **Define error metrics:** absolute rate (pp), relative cardinality, rank, or value units; deterministic, statistical, or empirical.
5. **Lock design assumptions:** sampling frame/inclusion weights, hash/sketch merges, reference snapshots, numeric precision, confidence/$\delta$.
6. **Build exact oracles:** full scans on canary snapshots validating per-record outcomes and IDs.
7. **Benchmark quality:** positive, negative, and boundary tests, skew, duplicates, missing partitions, late/revised events, and drift.
8. **Benchmark performance:** memory, bytes/I/O, latency p50/p95/p99, CPU, merge cost, fallback frequency, and concurrency.
9. **Governance approval:** data owner/steward/engineering/consumer sign-off; policy lists **forbidden** uses of approximation.
10. **Shadow/canary and rollback:** track observed errors where oracles run, report bound breaches, auto-escalate near gates.
11. **Emit the full metric contract:** estimate, uncertainty kind, population/coverage, methodology/version, evidence, and decision.
12. **Post-launch audits:** monitor drift, systematic bias, false accepts, partial manifests, sketch incompatibility, and runtime errors.

**Never** downgrade a `CRITICAL` rule to estimation just because an exact query runs slowly. Optimize **exact evaluation** first via partition pushdown, indexing, CDC-safe incremental state, or valid scope filters before considering permitted approximations.

### 12.2. When a sample dashboard reports 0% errors

Check:

- Did the sample contain records? Was `assessed_n=0` or `sample_n > 0`?
- Was the source expected manifest finalized?
- Were `invalid rows` filtered out prior to sampling?
- Were physical retries counted instead of canonical events?
- Did any tenant/source stratum have inclusion probability 0?
- Is there selection bias by time, key order, or null density?
- Which bound/CI genuinely applies? What is the upper uncertainty on 0 observed defects?
- Does a `CRITICAL` gate mandate an exact full scan?

With $n=100$ and $0$ defects, the one-sided Bernoulli upper bound in Section 6 is still $\approx 2.95\%$. **Never** report “100% population quality” unproven.

### 12.3. When an HLL estimate is unexpectedly low

Procedure:

1. Check actual cardinality regime, register precision, and hash version.
2. Check input coverage, canonical deduplication, and tenant/year/source partition filtering.
3. Verify sketch merge compatibility and source snapshot consistency.
4. Check whether records were silently dropped (NULL IDs, parse errors) without recording counts.
5. Verify whether updates/deletes/corrections rebuilt sketches for current state.
6. Compare against exact `COUNT(DISTINCT)` on small/approved audit windows.
7. Log observed bias and RSE per segment rather than only globally.
8. If bounds are unverified or source data is missing, **mark the estimate unreliable** and trigger fallback.

HLL **may** approximate 18 cleanly on the fixture, yet small-sample agreement at $n=18$ does not validate hashing/regimes across millions of keys; test across diverse regimes.

### 12.4. When a quantile sketch shows p99 under SLA while real breaches exist

Even an **exact** rank p99 can exclude up to ~1% of top tail latencies depending on percentile definition. If the SLA demands **zero events late past deadline**, p99 is the wrong metric. Do:

- Verify the SLO contract: percentile threshold vs per-event maximum?
- Keep exact breach counts, max latency, and evidence IDs when required.
- Verify window finality and late event-time arrivals.
- Inspect sketch rank error vs observed tail value error.
- Check compaction, hash/seed, merge, and window revisions.
- During a `CRITICAL` breach, act on exact event evidence immediately without waiting for percentile approximations.

### 12.5. When a CI suddenly narrows after a source loses a partition

Suppose an estimator reports `2% ± 0.1 pp`, yet tenant B's expected partition never arrived:

1. Identify the effective frame: the CI covers **only the sampled population**, never the missing partition.
2. Report manifest expected counts and source coverage separately.
3. If tenant B had inclusion probability 0, do not extrapolate across the whole source without an explicit model.
4. Mark `SOURCE_COVERAGE_INCOMPLETE` and hold critical release gates as needed.
5. Once the source recovers, freeze a new snapshot, re-evaluate/reweight/rebuild over the true population.

Increasing sample size within surviving partitions **never compensates** for an entire missing stratum.

### 12.6. When observed error exceeds the error budget

Suppose a monitoring approximation has an **empirical error contract of observed absolute rate error ≤ 3 pp over finalized calibration windows**, yet recent audit windows show 7–10 pp errors:

- Distinguish an **empirical error contract** from a **mathematical guarantee**—never claim a budget overrun disproves a sketch theorem by itself.
- Lock snapshots, canonical IDs, exact results, and approximate outputs for reproduction.
- Inspect sample bias, data drift, source mix shifts, hash collisions/precision, late CDC, and reference changes.
- Flag the metric **`DEGRADED`/`ESTIMATE_UNRELIABLE`**.
- Route high-risk consumers to exact fallback/`HOLD` per policy.
- Open a change review covering algorithm, sample design/size, calibration, and error disclosure labels.
- Never silently **relax epsilon from 3 pp to 10 pp** merely to silence alerts without business risk sign-off.

### 12.7. When the error interval straddles the threshold

When gating `invalid_rate <= 30%` and the sample bound sits at `[16.67%, 66.67%]`:

1. **Do not** PASS merely because exact truth might later prove below 30%.
2. **Do not** FAIL solely on point estimate 33.33% when policy demands exact or evidentiary proof.
3. Mark **`INCONCLUSIVE_BOUND_CROSSES_THRESHOLD`** and hold at `HOLD`.
4. Optionally expand sampling under an approved design or execute a full scan.
5. Once more records are assessed, update `assessed_n`, `invalid_n`, `unassessed_n`, and bounds without overwriting historical estimates.
6. When a full scan produces `6/24 = 25%`, store a **new exact evaluation run** linked back to the preliminary estimate.

Conversely, at $\tau = 10\%$, lower bound 16.67% already proves `FAIL`; you do not always need a full scan to prove a threshold breach.

### 12.8. When numeric rounding shifts the ledger total

Given per-record rounded sum 3,000 vs exact total 3,024 (observed error −24):

- Check whether rounding runs **before or after SUM**, plus units and decimal scale.
- Verify record count 24, source coverage, and deduplication.
- Check directional rounding bias (all fixture amounts end in 1).
- Apply the worst-case bound `120` matching **24 input amounts**—never apply post-sum rounding's `±5` bound to a per-record pipeline.
- If reconciliation tolerance is 10 units, **never** rely on the rounded sum to certify ledger match: observed difference 24 and bound 120 both exceed tolerance, requiring the exact sum.
- Record `precision_loss` metadata without mutating raw source amounts.

### 12.9. When CDC updates prevent “subtract one” in HLL/metrics

Suppose record E19 with device D01 receives a valid `DELETE` after the sketch updated. If HLL supports only inserts/unions, never apply `registers − 1`:

1. Rebuild the sketch from the updated canonical snapshot.
2. Use a state structure or algorithm with verified deletion semantics and pinned config.
3. If still reporting an earlier snapshot, keep the **stale/previous snapshot label** rather than calling it current.
4. Track rebuild lag and downstream merged-sketch invalidation.

When sources emit CDC retractions/replacements, track history by event ID and version so metrics never count both old and new versions—this applies equally to approximate rates and exact aggregates.

### 12.10. RCA report for an estimation discrepancy

An incident report should include:

```text
incident_id
metric_id,dimension,rule_version
source_snapshot_id,reference_snapshot_id,cutoff
expected_n,canonical_observed_n,assessed_n
algorithm_name/version/hash_seed/parameters
sample_manifest/selection_probabilities
approximate_value + uncertainty_kind + bounds
exact_oracle_value_if_available
observed_error_if_truth_available
assumption_breaches + data/temporal drift evidence
affected consumers / false-pass-or-false-fail risk
decision_status,owner,rollback_or_fallback
reviewer_approval + archival/evidence refs
```

Never record `exact_oracle_value=0` when exact validation never ran; use **`NULL`/`UNAVAILABLE`** and state why. Never convert a past empirical error into a guaranteed bound for future production periods.

### 12.11. A release-control workflow

```mermaid
flowchart TD
    A["Input manifest + canonical source snapshot"]
    A --> B{"Source presence / reference ready?"}
    B -->|"No/unknown"| H["NOT_EVALUATED / HOLD + incident"]
    B -->|"Yes"| C["Assess sample/sketch + publish uncertainty"]
    C --> D{"Policy permits approximation?"}
    D -->|"No: critical exact required"| E["Exact evaluation"]
    D -->|"Yes"| F{"Bound / CI vs threshold"}
    F -->|"Proven fail"| I["FAIL + evidence"]
    F -->|"Proven pass by approved bound"| J["PASS_BY_BOUND + coverage label"]
    F -->|"Inconclusive"| E
    E --> G{"Exact assessed population sufficient?"}
    G -->|"No"| H
    G -->|"Yes"| K["PASS / FAIL per exact rule"]
```

**Prerequisite:** `source presence/reference ready` must be established from trustworthy source evidence. If the approximation itself is the sole basis for believing the snapshot is complete, the diagram loses its fail-safe guarantee.

## 13. Practice Exercises

All exercises use the **golden dataset in Section 4** (24 canonical events, 28 physical receipts, 4 exact retries, 4 strata) unless a **separate scenario** is specified. Answers must state **grain, estimation method, error type, denominator, guarantee conditions, and quality gate verdict**. Mutations across questions are independent; do not accumulate them.

### Exercise 1 — Distinguishing error types

1. Distinguish `exact truth`, `point estimate`, and `observed error`. Can observed error be known without an exact oracle?
2. With true rate 25% and estimate 33.33%, compute signed error in **percentage points**.
3. Compute the relative error of that estimate against true rate 25%; why must you not call it 8.33%?
4. Contrast the deterministic rounding bound `±120` with a 95% CI.
5. Why does HLL RSE 3.25% not prove every result is off by at most 3.25%?
6. Does rank error in a quantile sketch guarantee value error ≤ some millisecond threshold?
7. Exact truth equals 0: can you divide by it to compute relative error?
8. Does 1% error on an empirical calibration run prove every production window has ≤ 1% error?
9. Contrast risk of false `PASS` vs risk of false `FAIL` at a quality gate threshold.

### Exercise 2 — Golden dataset and source identity

1. How many physical receipts, original receipts, verified retries, and logical events exist?
2. List the four strata along with record counts and missing customer counts in each.
3. List the six event IDs missing `customer_id`.
4. Compute exact missing rate and source presence against the manifest.
5. Why are raw missing physical receipts 9 while canonical missing events are 6?
6. Compute raw amount sum and explain the four retry amounts causing the difference.
7. How many global distinct device IDs exist? How many tenant-device pairs?
8. Why does summing exact distinct device counts of tenant A and tenant B give the wrong global distinct device count?
9. If `E03/v1` appears with amount 999 on a second receipt, is it a valid retry?

### Exercise 3 — Fixed subset and estimation

1. List the sample IDs at positions 1, 3, 5 in each stratum.
2. Compute sample size and missing count per stratum.
3. Compute sample missing rate, expansion factor, estimated missing count, and estimated population rate.
4. Compute observed error of the missing-rate estimate vs the full-scan oracle, in percentage points.
5. Compute sample amount sum, estimated total amount, and observed amount error.
6. Why does this sample manifest **not** automatically come with a 95% confidence interval?
7. If the sample shifts to positions 2, 4, 6 in each stratum, can expected result `4/12` be kept? Compute the new sample missing count.
8. If one stratum has population 10× larger than another, can we take an unweighted average of the four sample rates?
9. Does fixing a random seed automatically establish SRS?

### Exercise 4 — Deterministic partial identification and quality gates

1. Given 24 expected, 12 assessed, and 4 observed missing, compute min/max missing count across the population.
2. Convert both bounds into rates and explain why they are not a 95% CI.
3. Under a max missing-rate threshold of 10%, what can be decided without a full scan?
4. Under a 30% threshold, can we prove exact `PASS` or `FAIL` from these bounds alone?
5. Under a 70% threshold, what do the bounds establish? What if a `CRITICAL` rule requires 100% evaluation?
6. If the sample of 12 has zero errors, what is the deterministic max missing count?
7. If expected count is unconfirmed or the manifest just reflects observed count, are the bounds valid for the expected source population?
8. If six additional non-missing records are inspected while keeping the 4 already-seen defects, what are the new bounds?
9. Can a lower bound exceeding the threshold be called a “95% statistical FAIL”?

### Exercise 5 — Rounding and error propagation

1. Compute the exact sum of amounts `10i+1` for `i=1..24`.
2. Round each amount to the nearest 10 and sum—what is the result?
3. Compute signed and absolute observed error of the per-record rounded sum.
4. Compute the worst-case absolute bound for the sum given $N=24$ and max per-record error 5.
5. Given only rounded sum 3,000, give the feasible range for the true total.
6. If we compute exact SUM first and round once to the nearest 10, what are the output and bound?
7. Why does the coincidence of sample amount error `−120` equaling rounding bound `120` not give both algorithms the same guarantee?
8. Under a ledger reconciliation tolerance of ±10, can the rounded sum prove control totals match?
9. If the source already quantized values and a downstream stage rounds again, how do the error bounds compose?
10. When all amounts end in digit 1, why must you never assume rounding errors cancel out?

### Exercise 6 — Statistical confidence, Wilson, and sampling design

1. In the **separate** example ($n=100, x=5$), compute the point estimate.
2. Write the two-sided 95% Wilson formula and give approximate lower/upper bounds.
3. Compare the Wilson interval against max invalid rate 10%; what is the decision?
4. Under a 12% threshold where policy permits statistical guarantees, what decision is possible?
5. With $n=100, x=0$, why can we not declare population invalid rate = 0 with certainty?
6. When sampling 50% of a population without replacement, why may an independent Bernoulli model fail?
7. Distinguish stratified SRS, random-start systematic sampling, and fixed positional sampling.
8. Name three selection/measurement biases that increasing sample size fails to cure.
9. When monitoring 100 rules concurrently targeting family-wise noncoverage ≤ 5%, what is a simple adjustment?
10. Does peeking at a CI every minute and stopping once it looks favorable preserve fixed-sample CI coverage?

### Exercise 7 — Sketches and algorithmic limitations

1. Compute theoretical HLL RSE for $m=1024$ and $m=4096$.
2. To achieve modeled RSE ≤ 2%, roughly what minimum $m$ is needed? If $m$ must be a power of 2, which value is chosen?
3. Can HLL's RSE be used to build a guaranteed interval for missing-customer rate?
4. Why does HLL at tiny cardinality 18 require checking corrections/regimes?
5. If device D01 appears in both A and B, does summing tenant HLL estimates produce exact global uniques?
6. If a device is `DELETE`d from the current snapshot, can you subtract 1 from HLL registers?
7. Contrast rank-error vs value-error guarantees in quantile sketches.
8. A Bloom filter returns `maybe present`: can the customer reference be treated as matched?
9. Compute the Bloom false-positive approximation for $m=128$ bits, $n=20$, $k=4$.
10. Why can Count-Min Sketch overestimate frequencies under positive inserts?

### Exercise 8 — PostgreSQL and Java parity

1. How many receipts and canonical records does PostgreSQL's `WITH source_rows/events/receipts` query create?
2. Contrast `COUNT(DISTINCT device_id)` with `COUNT(DISTINCT (tenant_id,device_id))` in the fixture.
3. Why is `COUNT(DISTINCT ROW(...))` in `identity_profile` not equivalent to a production raw-payload digest?
4. What numbers does the SQL return for missing count, amount sum, rounded sum, and sample count?
5. What does Java's `BigDecimal.setScale(-1, HALF_UP)` do, and how does it differ from `double`?
6. Why does Java separate the sample manifest from the exact oracle?
7. If the canonicalizer encounters a payload conflict for the same event ID/version, what is expected?
8. Why must `wilson(5,100,1.96)` never be used as a CI for the fixed 12/24 sample?
9. If both SQL and Java count 6 missing rows yet flag different record IDs, is parity achieved?
10. Does building `expected_source` via `generate_series` prove production source completeness?

### Exercise 9 — Publication, performance, and monitoring

1. Design a metric card containing estimate, lower/upper bounds, method, confidence, source coverage, and evaluation coverage.
2. When uncertainty type is RSE without a guaranteed CI, how should `confidence_level` be populated?
3. Does HLL necessarily reduce physical source bytes read compared to exact distinct?
4. Does reservoir sampling automatically reduce source scan I/O?
5. If exact fallback runs on 20% of windows with approx = 2s and exact = 40s, compute sequential average latency under the model.
6. If a canary repeatedly sees observed error exceed a 3 pp empirical budget, how should you respond?
7. Does a p99 latency sketch metric below 1s prove zero events exceeded 1s?
8. When the source manifest is incomplete, can a narrow sample CI open a critical gate?
9. What versions/metadata must be stored to merge sketches safely across shards?
10. How do you prevent accidentally leaking raw customer IDs in error evidence or dashboards?

### Exercise 10 — Production design and review

Suppose transaction streams span multiple tenants and sources with CDC updates, a `CRITICAL` compliance amount-reconciliation control, a `WARN` distinct-user dashboard, and a `WARN` timeliness p99 monitor:

1. Classify which of the three metrics must be exact vs which can be approximate, and why.
2. Design the source/canonical manifest and snapshot contract.
3. Choose a clear probability sample design, weights, and nonresponse controls.
4. Choose sketches/libraries for distinct counts/quantiles and required error metadata.
5. Handle retries, CDC `UPDATE`s, and `DELETE`s without drifting current sketches.
6. Define the decision algorithm when intervals sit completely below, above, or straddling thresholds.
7. Design two fallback modes: exact full evaluation and manual/owner review.
8. Set benchmark/canary gates covering observed error, coverage, resources, privacy, and SLAs.
9. List at least 20 fields for the audit record of an approximate DQ metric.
10. Describe post-deployment monitoring and rollback/reversion to exact checks if assumptions break.

## 14. Answers and Detailed Explanations

### 14.1. Exercise 1 — Errors and vocabulary

1. **Exact truth** is the true value over the defined population and snapshot (in the fixture, true missing rate 6/24). **Point estimate** is the output of an approximation method (sample rate 4/12). **Observed error** is `estimate − exact`; in production, observed error cannot be known for a window lacking an exact oracle.
2. $\hat p - p = 33.333\ldots\% - 25\% = +8.333\ldots$ **percentage points** (signed overestimate).
3. Relative error $= 0.08333 / 0.25 = 0.33333 \approx 33.33\%$. The 8.33 figure is **percentage points on the rate**, not the error relative to the true rate.
4. Bound ±120 applies to the **sum of per-record rounded values** when each record varies by at most 5 and $N=24$. A 95% CI is a property of a **sampling/stochastic procedure** carrying ~5% noncoverage risk under assumptions, not a worst-case bound.
5. HLL RSE 3.25% describes **estimated relative dispersion (standard deviation)** within its model/hash regime. Any individual run can deviate beyond 3.25%; RSE is not a worst-case bound.
6. No. Small rank error bounds position in the sorted order; a small step in rank can span an arbitrarily large jump in value.
7. When exact truth is 0, $|\hat\theta-\theta|/|\theta|$ divides by 0 and is **undefined**. Use absolute error or a meaningful scale—never write 0% relative error.
8. A 1% observed error on one run is purely **empirical evidence** on that run; future windows with different distributions, cardinalities, or coverage can show much larger error. Calibrate across many windows and rely on valid error guarantees.
9. **False PASS / false accept:** the rule actually fails yet approximation permits publication. **False FAIL / false reject:** the rule actually passes yet approximation blocks or alerts. Risk policies for critical controls prioritize preventing false `PASS`, while still monitoring consumer disruption and sample bias.

### 14.2. Exercise 2 — Exact fixture results

```text
original receipts            = 24
verified exact redeliveries  = 4 (E03,E09,E19,E24)
physical receipts total      = 28
canonical logical events     = 24
identity conflicts           = 0
source expected IDs          = E01..E24
observed source IDs          = E01..E24
source presence              = 24/24=100%
```

Strata and missing counts:

| Stratum | Events | Missing IDs | Missing / total |
| --- | --- | --- | --- |
| A/2026-12-08 | E01..E06 | E01 | **1/6** |
| A/2026-12-09 | E07..E12 | E09, E12 | **2/6** |
| B/2026-12-08 | E13..E18 | None | **0/6** |
| B/2026-12-09 | E19..E24 | E19, E23, E24 | **3/6** |
| **Total** | **24** | **6 IDs** | **6/24 = 25%** |

Raw physical missing receipts = **9**, because the three retries E09, E19, and E24 also lack `customer_id`, while retry E03 is non-missing. `COUNT(NULL receipts)` over physical deliveries **is not the logical-event missing rate**.

Raw amount sum:

\[
3024+
\underbrace{(31+91+191+241)}_{\text{4 retry amounts}=554}
=\boxed{3578}.
\]

Globally there are **18 distinct device IDs** (`D01..D18`). Tenant A has 12 and tenant B has 12, overlapping on `D01..D06`, giving $12+12-6 = 18$ globally. At grain `(tenant_id,device_id)`, there are **24 distinct pairs**.

Same `E03/v1` with a different payload is not a verified retry: raise **`IDENTITY_PAYLOAD_CONFLICT` / quarantine**, unless a confirmed source revision mechanism bumps event versions properly. Never treat last arrival as truth without authoritative ordering.

### 14.3. Exercise 3 — Fixed subset and estimators

Sample IDs:

```text
A/08: E01,E03,E05 → n=3,missing=1
A/09: E07,E09,E11 → n=3,missing=1
B/08: E13,E15,E17 → n=3,missing=0
B/09: E19,E21,E23 → n=3,missing=2
TOTAL: n=12,missing=4
```

\[
\hat p=\frac{4}{12}
=33.33\ldots\%,\quad
\hat M=\frac{24}{12}\cdot 4=8.
\]

\[
\mathrm{ObservedRateError}
=\frac{4}{12}-\frac{6}{24}
=\frac{1}{12}
=+8.33\ldots\text{ pp}.
\]

Sample ordinal sum $1+3+\cdots+23=144$; sample amount sum $10\cdot 144 + 12 = \boxed{1452}$. Expansion estimate $1452\cdot 2 = \boxed{2904}$; observed amount error $2904-3024 = \boxed{-120}$ units.

**No 95% CI** exists because the sample selects fixed positions without evidence of probability selection. Picking deterministically by seed or ID does not create SRS inclusion probabilities. If true random-start systematic sampling were implemented, document the start randomization mechanism and corresponding variance estimator rather than applying SRS CI blindly.

If picking **positions 2, 4, 6**, IDs are `E02,E04,E06,E08,E10,E12,E14,E16,E18,E20,E22,E24`. Only **E12, E24** miss customer ⇒ **2/12** (different from 4/12); expanded missing count is 4, rate 16.67%, observed error **−8.33 pp**. This shows strong sensitivity to sample selection; **never keep the old oracle expectation**.

When strata differ in population size, weighted estimators weight by `N_h/N`. An unweighted average across four sample rates biases estimates whenever stratum sizes and sampling fractions vary.

**A fixed seed makes an explicit method reproducible**, not random, unbiased, or statistically valid.

### 14.4. Exercise 4 — Deterministic bounds and quality gates

Given $n=12$ sampled with 4 errors and 12 unassessed:

\[
M_{\min}=4,\quad M_{\max}=4+12=16.
\]

\[
p_{\min}=\frac{4}{24}=16.67\%,\qquad
p_{\max}=\frac{16}{24}=66.67\%.
\]

This is a **deterministic partial-identification bound** assuming verified expected count 24 and accurate sample outcomes. It is not a 95% CI because no sampling probability is used.

| Max missing threshold | Verdict |
| --- | --- |
| 10% | **`PROVEN_FAIL`**: lower 16.67% > 10%. |
| 30% | **`INCONCLUSIVE`/`HOLD`**: interval straddles 30%. |
| 70% | Logic bound **`PROVEN_PASS_BY_BOUND`** if policy allows; if `CRITICAL` requires 100% evaluation then **`HOLD_EVALUATION_INCOMPLETE`**. |

If 12 sampled rows show zero errors, up to 12 errors may sit in the unassessed 12; rate bounds are **[0%, 50%]**. Zero observed errors never certify zero population defects.

If expected source count is unreliable or the manifest is missing, denominator 24 and its bounds cover strictly the **24 identified rows**, never the full expected source population.

If **six additional non-missing events** are inspected, `assessed` rises 12 → 18 while observed missing stays 4 and unknown drops to 6:

\[
M\in[4, 4+6]=[4, 10],
\quad p\in[16.67\%, 41.67\%].
\]

Under threshold 10% it remains `PROVEN_FAIL`; under 30% it remains inconclusive. A lower bound exceeding threshold is **conditional deterministic evidence**, not a “95% statistical FAIL”.

### 14.5. Exercise 5 — Rounding and error budgets

With $x_i=10i+1$, $i=1,\ldots,24$:

\[
\sum x_i=10\cdot 300+24
=\boxed{3024}.
\]

Rounding each record to nearest 10 gives $\tilde x_i=10i$, so $\sum\tilde x_i = 10\cdot 300 = \boxed{3000}$.

```text
signed observed error = 3000 - 3024 = -24
absolute observed error = 24
maximum absolute error per record = 5
worst-case bound on total absolute error = 24*5=120
conservative true total interval given rounded3000 = [2880,3120]
```

Exact SUM 3,024 **rounded once** to nearest 10 equals **3,020**; observed error −4, bound ≤ 5. These differ because summation and rounding do not commute.

Sample extrapolation 2,904 has observed error −120 yet **carries no ±120 guarantee**; quantization's 120 follows from per-record bound $\le 5 \times 24$, which does not apply to sampling estimation.

Under ledger tolerance ±10, the per-record rounded sum is **insufficient**: observed difference 24 (when exact is known) exceeds 10, and without exact truth the bound 120 also exceeds tolerance. Exact decimal reconciliation or an authorized tighter mechanism is required.

Two deterministic steps sharing units and scale add bounds via $\varepsilon_1+\varepsilon_2$ (triangle inequality). If any step is probabilistic, manage joint coverage/$\delta$ instead of adding two “95%” intervals as deterministic.

Rounding errors can be **systematic and same-signed**: every golden amount ends in 1 and rounds down by 1. Never assume rounding errors cancel or are independent.

### 14.6. Exercise 6 — Statistical inference and Wilson

In the **separate** example ($n=100, x=5$):

\[
\hat p=5/100=5\%.
\]

Two-sided 95% Wilson using $z=1.96$:

\[
\left[
\frac{\hat p+\frac{z^2}{2n}}{1+\frac{z^2}{n}}
\ \pm\ 
\frac{z\sqrt{\frac{\hat p(1-\hat p)}n+
\frac{z^2}{4n^2}}}{1+\frac{z^2}{n}}
\right].
\]

Result is approximately **[2.15%, 11.18%]**, carrying frequentist confidence interpretation **only under sampling and model assumptions**.

At max invalid 10%, the interval crosses threshold ⇒ **`INCONCLUSIVE_STATISTICAL`** when proof below 10% is required. At max 12%, upper 11.18% sits inside threshold so **`STATISTICAL_PASS_WITH_RISK`** applies if policy allows—**never call it exact PASS**. At max 1%, lower 2.15% > 1% ⇒ statistical `FAIL` per test/CI policy.

At $n=100, x=0$ under independent Bernoulli trials, the one-sided 95% upper bound $1-0.05^{1/100} \approx 2.95\% \ne 0$. Zero sample errors **never** prove zero population errors.

SRSWOR induces finite-population dependence requiring finite-population correction/design methods; an with-replacement Bernoulli model is not automatically valid. Stratified SRS draws randomly per stratum with weights; random-start systematic sampling uses a different inclusion design; fixed positional selection lacks randomization proof.

Three bias examples: **missing tenant partition**, **filtering parse-fails/NULLs before sampling**, **sampling only fresh data when history is in scope**. Increasing $n$ inside a biased frame never cures selection or coverage bias.

For 100 concurrent intervals targeting family-wise noncoverage ≤ 5%, allocate $\delta = 0.05/100 = 0.0005$ per interval via **Bonferroni** (when each interval satisfies coverage assumptions). Never continuously “peek” and stop early on a fixed-$n$ CI while claiming unchanged coverage; use sequential-valid inference or alpha-spending for stopping rules.

### 14.7. Exercise 7 — Sketches

Under the HLL model $\mathrm{RSE}\approx 1.04/\sqrt m$:

```text
m=1024, sqrt(m)=32  → RSE≈1.04/32   = 3.25%
m=4096, sqrt(m)=64  → RSE≈1.04/64   = 1.625%
```

To target modeled RSE ≤ 2%:

\[
m\ge\left(\frac{1.04}{0.02}\right)^2
=52^2=2704.
\]

When powers of two are required, choose **4,096** (then calibrate). Never transfer **NDV RSE** to serve as uncertainty for **missing-customer rate**, because the two metrics differ in dimension and error model.

At cardinality 18, sparse/linear-counting corrections and hash behavior dominate; verify the concrete implementation/version. Tenant A has 12 device IDs and B has 12 overlapping on 6, giving global exact distinct 18. **Summing per-tenant HLL estimates never equals union distinct**; merge compatible sketches sharing hash/precision/scope when verified and calibrated.

Standard HLL cannot subtract 1 cleanly upon `DELETE`; rebuild from canonical snapshots or use structures with verified delete/retraction contracts. Quantile rank-error bounds sorted position rather than ±milliseconds on values; p99 still hides tail extremes.

Bloom `maybe present` is strictly a **candidate match**. Always check the authoritative source; false positives only route extra keys to verification and **never confirm matches**. For $m=128, n=20, k=4$:

\[
p_{\mathrm{FP}}
\approx\left(1-e^{-80/128}\right)^4
=\left(1-e^{-0.625}\right)^4
\approx\boxed{4.66\%}.
\]

That models false-positive probability for non-member queries under ideal assumptions—not source quality defect rates. Count-Min with nonnegative increments only **overestimates** under hash collisions; $\varepsilon/\delta$ guarantees demand proper hashing/depth/width and fail directly on naive negative CDC updates.

### 14.8. Exercise 8 — SQL/Java exact parity

PostgreSQL fixture produces **28 physical receipts**, identity checks retain **24 canonical events**, with 4 verified retries. SQL outputs:

```text
exact_missing=6
exact_missing_rate=0.25
exact_distinct_devices=18
exact_distinct_tenant_device_pairs=24
exact_amount_sum=3024
per_record_rounded_sum=3000
sample_n=12
sample_missing=4
sample_amount_sum=1452
expanded_missing=8
expanded_amount=2904
partial bounds missing=[4,16]
```

`COUNT(DISTINCT device_id)` computes global device keys (18). `COUNT(DISTINCT (tenant_id,device_id))` computes business-grain pairs (24). Reusing one device ID across two tenants leaves tenant/device pairs distinct.

`COUNT(DISTINCT ROW(...))` over typed SQL columns detects **parsed payload differences** but does not prove raw-byte equivalence: duplicate JSON keys, encodings, dropped unknown fields, whitespace/canonicalization, and schema versions may differ while parsing into identical rows. Production relies on raw digests, semantic versioning, and authority rules per contract.

Java `BigDecimal.setScale(-1, RoundingMode.HALF_UP)` rounds to the nearest multiple of 10 using half-up semantics; decimal `BigDecimal` avoids binary floating-point representation errors seen in `double` for monetary values, though currency scale and rounding policies must still be configured explicitly.

The sample manifest and exact oracle are decoupled to:

- Pin sample IDs and test expectations.
- Compare estimated vs exact truth in the fixture.
- Catch regressions when sample or algorithm changes.
- Avoid circularly generating expectations from potentially buggy output.

Same-ID/version payload conflicts must **`REJECT`/`QUARANTINE` as an identity conflict incident**, never silently pick one record. `wilson(5,100,1.96)` belongs to a separate model; running it on the fixed 12/24 subset outputs two numbers without **granting permission for a 95% CI interpretation**.

Two engines both reporting 6 missing rows while flagging different record IDs **fail parity**; match exact `event_id`, source version, reason code, and amount alongside sample/source manifests. Using `generate_series` for `expected_source` in SQL is purely a **synthetic oracle generator** and never proves production source completeness.

### 14.9. Exercise 9 — Publication, resources, and monitoring

A metric card should disclose:

```text
Metric: Customer missing rate (COMPLETENESS)
Scope: SYN_ORDER_API, A+B, 2026-12-08..09
Source: expected24, observed24, source presence100%
Rule evaluated: 12/24 (50% coverage)
Estimate: 33.33%
Method: fixed positional subset, NOT probability sample
Deterministic bound: [16.67%,66.67%], confidence=N/A
Threshold: <=30%, decision=INCONCLUSIVE/HOLD
Rule/algorithm/source snapshot/evidence: versioned refs
```

For HLL providing only modeled RSE, `confidence_level` is **`NOT_APPLICABLE`/`UNSPECIFIED`**, never 95% by default. When a library offers a verified probabilistic guarantee, publish $\varepsilon/\delta$ and its exact conditions separately.

HLL **does not necessarily cut source bytes scanned**, because every eligible canonical key must still be hashed; its primary gains are fixed register memory and smaller merges than exact key sets. Reservoir sampling **scans the stream to select**, so it usually does not cut scan I/O either; storage-level sampling behaves differently yet still needs selection design and coverage tracking.

With approx = 2s on all windows and exact fallback = 40s on 20%:

\[
E[T]=2+0.2\times 40=\boxed{10\text{ s/window}}.
\]

This is purely a **sequential analytical model**, not a measured p95.

If empirical error repeatedly breaches the 3 pp budget across audit windows, mark the metric **`DEGRADED`/`ESTIMATE_UNRELIABLE`**, check data/source drift, hashes/versions, bias, and coverage, open an RCA, and increase calibration or exact fallbacks—**never silently loosen allowed error**.

p99 below 1s does not prove **every event** finished under 1s; percentiles allow tail outliers by definition. Incomplete source manifests shrink the effective frame, so even a narrow CI must never auto-open a critical gate.

Minimum sketch merge metadata: `algorithm_name, implementation_version, precision, hash_function, hash_seed, canonicalization_version, source_snapshot, scope, window, CDC_revision, merge_compatibility`. Never merge incompatible sketches or serve from stale references.

Privacy: publish aggregates and opaque evidence refs, suppress raw customer IDs from logs/dashboards, and enforce tenant ACLs, retention, masking, access audits, and synthetic tests. Even sketch digests can leak sensitive tenant/population metadata and require governance.

### 14.10. Exercise 10 — Production design

**(1) Exact vs approximate tiers:**

| Metric | Level | Rationale |
| --- | --- | --- |
| `PAYMENT_LEDGER` amount reconciliation (`CRITICAL`) | **Exact**, or an approved ultra-tight contract bound (typically exact currency). | False `PASS` corrupts financial reporting and reconciliation. |
| Distinct-user trend dashboard (`WARN`) | HLL/approx when error metadata and source coverage hold. | Serves trend monitoring, not authoritative deduplication. |
| Timeliness p99 monitor (`WARN`) | KLL/t-digest with versioned rank/value caveats and calibration. | Tracks latency distribution; add exact breach counts if per-event SLA applies. |

**(2) Source/canonical contract:**

```text
source_system,tenant_id,event_id,event_version
payload_digest,source_partition/offset_or_LSN
business_day,event_time,received_at
source_snapshot_id,finality_marker,source_manifest
expected_ids_or_count,reference_snapshot_id
canonicalization_version,current_revision
rule_id/rule_version,evaluation_run_id
```

Expected source manifests come from producer/object inventories **independent** of the observed query; keep source presence and rule evaluation coverage separate.

**(3) Probability sample:** across source/tenant/day strata, construct a complete canonical-ID frame, draw SRSWOR per stratum with logged randomization, and store `N_h, n_h, selected_ids, selection_probability_i, weight_i = 1/π_i, nonresponse`, cutoff, and variance estimator. If sampling batches/partitions instead of rows, include cluster design effects rather than defaulting to binomial Wilson.

**(4) Sketches:** HLL for cardinality (pinned precision/hash/merge) and KLL or a suitable quantile sketch matching tail/rank requirements; run periodic exact calibration jobs and list forbidden uses. Guard small cardinalities, collisions, schema versions, and CDC deletes.

**(5) CDC/retries:** deduplicate verified retries by identity/version/payload, quarantine conflicts, and supersede older revisions cleanly. Retract/replace exact materialized summaries; sketches lacking safe deletes must rebuild or use delete-capable structures—never add old and new snapshots together.

**(6) Decision logic:**

```text
source/reference coverage incomplete -> NOT_EVALUATED/HOLD
policy requires exact -> exact evaluation
deterministic lower > max threshold -> PROVEN_FAIL
deterministic upper <= max threshold + approved use -> PASS_BY_BOUND
bounds straddle threshold -> INCONCLUSIVE -> exact/escalate
statistical CI entirely below/above + approved alpha -> decision with risk label
statistical CI straddles -> INCONCLUSIVE
algorithm guarantee invalid / unknown -> UNRELIABLE -> fallback
```

**(7) Two fallback modes:** **exact full evaluation** over the authorized snapshot/canonical population, or **manual/owner-reviewed risk decision** with scoped exception, expiry, sign-off, and consumer notice. Manual sign-off **must never rewrite an approximate estimate into exact truth**.

**(8) Canary gates:** per-scope exact-vs-approx calibration, probability assumption checks, source/evaluation coverage, false accepts/false rejects, memory/CPU/I/O/p95 latency, sketch merge compatibility, privacy, and zero missed late CDC corrections. Stop/rollback if observed errors breach budgets or results stop being reproducible.

**(9) Audit fields (> 20):**

```text
metric_id,metric_version,quality_dimension,rule_id,rule_version
source_system,environment,tenant_id,dataset_id
window_start,window_end,business_day,time_zone
source_snapshot_id,source_manifest_ref,source_expected_n
source_observed_n,source_presence_state
canonicalization_version,event_identity_contract_version
sample_frame_ref,sample_manifest_ref,selection_design,random_seed
inclusion_probabilities_ref,stratum_sizes,weights_ref
sample_assessed_n,sample_invalid_n,not_evaluated_n
estimator_name,estimator_version,method_kind
algorithm_hash_seed,register_precision,sketch_compatibility_version
point_estimate,estimate_unit,lower_bound,upper_bound
bound_kind,confidence_level,epsilon,delta,rank_or_value_error
rounding_mode,rounding_unit,applied_before_or_after_aggregation
exact_oracle_ref_if_any,observed_error_if_known
quality_threshold,decision_code,escalation_status
query_plan_digest,physical_bytes,CPU_ms,latency_ms
reference_snapshot_id,reference_as_of
evidence_ref,owner,policy_version,evaluated_at,committed_at
```

Not every field applies to every method: use explicit **`NOT_APPLICABLE`** or meaningful `NULL`s—**never** substitute `0` for missing epsilon/CI to make dashboards look tidy.

**(10) Monitoring and rollback:** track approximation drift/bias via exact audits, incomplete manifests, source/tenant selection bias, stale sketch versions, understated errors, false decisions, missing evidence, expensive fallback rates, and privacy. Roll out with versioned canaries and an on-call owner. When assumptions break, mark `ESTIMATE_UNRELIABLE`, retain audits, and revert to exact/hybrid/`HOLD`—never silently delete historical approximate outputs.

## 15. Pre-flight checklist for using approximations in DATA_QUALITY

### 15.1. Population definition, identity, and source coverage

1. **What is the metric?** Completeness, validity, accuracy, consistency, uniqueness, or timeliness, with clear grain and business meaning.
2. **What is the purpose?** Profiling, monitoring, or release gating, with approved criticality and consumer obligations.
3. **Pinned source snapshot:** source system, tenant, dataset, time window, event/canonical versions, and cutoff.
4. **Independent expected manifest:** expected IDs/counts/partitions originate authoritatively—never use observed counts as expected counts.
5. **Disclosed source presence:** `expected_n`, `observed_canonical_n`, missing/excluded events, and finality.
6. **Physical vs logical identity:** receipts/retries/revisions are never counted as new logical records.
7. **Population eligibility:** rule applicability, grain, included/quarantined/deferred counts, and explicit denominator.
8. **Reference authority:** as-of snapshot, lookup cardinality/completeness, and `NOT_EVALUATED` when unavailable.
9. **Time/tenant boundaries:** event time, business day, time zone, access policies, and late corrections.
10. **Security:** IDs/raw payloads, sketches, and error evidence carry ACLs and tenant segregation; zero raw PII on dashboards.

### 15.2. Methods, error definitions, and interpretation authority

11. **Explicit method name:** exact, fixed subset, probability sample, HLL, KLL, Bloom, Count-Min, or quantization.
12. **Pinned version & parameters:** algorithm, library, hash seed, registers, compression, rounding mode, and unit immutable per run.
13. **Correct error type:** absolute, relative, percentage points, cardinality, rank, value, or membership FP.
14. **Grounded confidence/$\delta$ only:** never turn RSE or fixed-position subsets into a 95% guarantee.
15. **Sample frame/selection design:** SRSWOR, stratified/cluster/PPS, or other design with documented inclusion probabilities.
16. **Weights & nonresponse:** never extrapolate from a single tenant to all tenants; compute effective sample size when needed.
17. **Deterministic bounds:** unassessed counts, $N$, and per-record quantization bounds computed under valid worst-case rules.
18. **Probabilistic guarantees:** explicit $\varepsilon$, $\delta$, scope, sampling/independence/algorithmic assumptions, and sidedness.
19. **Separate estimates from exact values:** never write `estimated_value` into an unlabeled `true_value` column.
20. **Distinct populations:** 100% source presence does not equal 100% rule assessment; record both.

### 15.3. Testing, benchmarking, and fallbacks

21. **Exact oracles** across controlled test/audit windows matching per-record IDs, reasons, and data versions.
22. **Skew and small/large cardinality tests:** NULL bursts, tenant mixes, empty strata, heavy hitters, and extreme tails.
23. **Retry/CDC tests:** duplicate receipts, revised events, `DELETE`/tombstones, and cross-partition moves.
24. **Merge tests:** block incompatible sketch versions, precisions, or hash seeds rather than merging silently.
25. **Numeric boundary tests:** currency precision, negative numbers, rounding ties, overflow, and NULL/NaN.
26. **Negative sampling tests:** verify detection of first-N, fixed-position, missing-stratum, and selection-bias mistakes.
27. **Near-threshold tests:** bounds below, above, and straddling thresholds route to the expected verdict.
28. **Real resource counters:** memory, bytes scanned, CPU, network, p50/p95/p99 latency, and query plans.
29. **End-to-end accounting:** sum sample/hash build, merge, source reads, exact fallbacks, and audit overhead.
30. **Rollback/canary:** clear stop criteria, owners, approved versions, and ability to restore exact verification.

### 15.4. Publication and operations

31. **Publish point + uncertainty together:** value/units, lower/upper, kind, and confidence or `N/A`.
32. **No false greens:** 0 observed `FAIL`s ≠ 0 population `FAIL`s; expected zero cannot be inferred from missing sources.
33. **HOLD on insufficient evidence:** incomplete source, unavailable reference, unknown precision, or straddling interval.
34. **Threshold-consistent bound verdicts:** `lower > τ ⇒ FAIL`; `upper ≤ τ ⇒ PASS_BY_BOUND` **only if authorized**.
35. **Preserve critical exact obligations:** a passing bound does not waive a policy requiring 100% evaluation.
36. **Observed error only when oracle exists:** never fabricate error = 0 or 95% coverage from an unverified sample.
37. **Monitor calibration/drift:** empirical bias, tails, source mixes, cardinalities, and hash/version shifts.
38. **Track sketch staleness:** CDC updates/deletes/replay and invalidation carry owners and SLAs.
39. **Full audit trail:** sample IDs/weights, rule/source snapshots, estimator/config digests, and defect evidence.
40. **Clear consumer communication:** release notes explain probabilistic risk, confidence limits, and exact fallback triggers.

## 16. Summary and Quick Reference

### 16.1. Golden fixture summary table

| Measurement | True result | Evidence type |
| --- | --- | --- |
| Physical receipts | **28** | 24 originals + 4 exact retries. |
| Canonical logical events | **24** | Exact identity after verified deduplication. |
| Source presence | **24/24 = 100%** | Confirmed in lesson's synthetic manifest. |
| Exact missing customer | **6/24 = 25%** | Full-scan oracle. |
| Sample missing customer | **4/12 ≈ 33.33%** | Fixed positional subset; not a CI. |
| Observed rate deviation | **+8.33 percentage points** | Known from fixture exact truth. |
| Deterministic missing bounds | **4/24 to 16/24** = **16.67%–66.67%** | 12 unassessed records. |
| Exact distinct global devices | **18** | `D01..D18`, exact cardinality. |
| Exact distinct tenant/device pairs | **24** | Grain `(tenant,device)`, distinct from global. |
| Exact amount SUM | **3,024** | Full exact numeric sum. |
| Sample amount SUM | **1,452** | 12 selected records. |
| Sample expanded amount | **2,904** | Estimate, observed error −120; **no guarantee**. |
| Per-record rounded amount SUM | **3,000** | Quantization approximation. |
| Observed rounding error | **−24** signed; **24** absolute | Relative to exact total 3,024. |
| Deterministic rounding bound | **≤120** absolute | Max 5 per record × 24. |
| Physical missing receipts | **9** | 6 originals + 3 missing retries; different grain. |
| Raw receipts amount SUM | **3,578** | Includes 4 extra retry amounts. |

These are **fixed figures from a synthetic dataset**, not revenue or error rates of any real system.

### 16.2. Comparing four statement types

| Statement form | Valid when |
| --- | --- |
| “Exact invalid rate = 25%” | All 24 canonical events assessed under pinned snapshot/rule. |
| “Sample estimate ≈ 33.33%” | 12 selected events have 4 defects, with expansion method disclosed. |
| “True rate ∈ [16.67%, 66.67%] deterministically” | Expected 24 confirmed; 12 assessed accurate; 12 remaining binary unknown. |
| “95% confidence interval...” | Valid probability sampling/statistical model, variance method, and assumptions disclosed. |

A result may report **both an estimate and deterministic bounds**, but never swap labels to please stakeholders. Without grounds for a CI, state **`CI: N/A — selection is fixed/nonprobability`** rather than letting readers mistake bounds for 95% confidence.

### 16.3. Five end-of-lesson questions

**Question 1.** A 12-event sample finds four missing values. Can we report “error rate 33.33% ± 5% with 95% confidence”?

**Answer:** **No.** The sample uses fixed positions 1, 3, 5 with no probability design supporting a 95% CI. You may report sample estimate 33.33% alongside deterministic bounds **[16.67%, 66.67%]** over population 24 when conditions hold.

**Question 2.** HLL with $m=1024$ has RSE 3.25%; can we claim “global distinct devices has at most 3.25% error”?

**Answer:** **No.** RSE models expected relative dispersion under design regimes, not a worst-case bound. At fixture cardinality 18, use exact `COUNT(DISTINCT)=18` as the oracle and verify sparse-regime behavior.

**Question 3.** A rule allows at most 10% missing rate, while the sample yields a 16.67% deterministic lower bound. Must we scan all 24 events before calling FAIL?

**Answer:** **Not required.** Seeing at least four missing out of 24 expected already places the lower bound 16.67% above 10%, establishing **`PROVEN_FAIL`** under verified source identity. A full scan may still be needed to enumerate **all failing records**, though not to prove the threshold breach.

**Question 4.** Summing per-record rounded amounts gives 3,000 while exact total is 3,024. Can we write “total 3,000 ± 120, 95% CI”?

**Answer:** You may write **“approximate total 3,000; deterministic absolute error bound ≤ 120 units”** assuming valid rounding across 24 amounts, but **never** cite a 95% CI. Observed error on the fixture is −24; `±120` is deterministic worst-case, not probabilistic.

**Question 5.** A sketch-backed p99 dashboard stays under SLA, yet one severely delayed record is spotted. Can we ignore that record because p99 is green?

**Answer:** **No.** p99 and per-event deadlines have different semantics; quantile rank errors do not rule out extreme outliers. When policy requires zero critical late events, handle the late record via exact event-level evidence and appropriate quality gates.

### 16.4. A concise decision flow

```text
1. Is expected source population complete and canonical?
   No/unknown → NOT_EVALUATED / HOLD.

2. Does policy require exact checks?
   Yes → exact validation, no approximate PASS.

3. Is approximation method and error contract valid?
   No/unknown → ESTIMATE_UNRELIABLE / exact fallback.

4. Is there a deterministic bound from assessed/unknown records?
   lower > maximum threshold → PROVEN_FAIL.
   upper <= maximum threshold → PASS_BY_BOUND only if authorized.
   otherwise → INCONCLUSIVE.

5. Is a statistical decision authorized?
   Check sampling frame/weights/model/confidence/multiple tests.
   Interval crosses threshold → INCONCLUSIVE / exact fallback.
   Interval permits decision → label STATISTICAL_WITH_RISK.

6. Publish value, unit, source/evaluation coverage, method,
   uncertainty kind, bounds/confidence, snapshot and owner.
```

**Takeaway:** **Approximation never makes underlying data cleaner; it trades compute/memory resources against the strength of certainty you may claim about the measurement.** For **`DATA_QUALITY`**, preserve source manifests, canonical identities, denominators, rules, and defect evidence, and keep **deterministic bounds**, **statistical uncertainty**, **sketch RSE**, and **observed error** strictly separate. The lesson dataset has **28 physical receipts yet only 24 logical events**; true missing rate is **25%**, the 12-event sample estimates **33.33%**, and per-record quantization shifts the sum from **3,024 to 3,000** with a **±120** bound. Whenever uncertainty fails to resolve the gate, **`HOLD` and run exact checks** is the disciplined behavior of a large-scale quality control system.
