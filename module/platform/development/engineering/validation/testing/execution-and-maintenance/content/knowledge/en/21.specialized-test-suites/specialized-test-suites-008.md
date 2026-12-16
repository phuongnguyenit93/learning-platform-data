# Aggregating Heterogeneous Results While Preserving Each Type's Meaning

A release validation run may execute multiple specialized test suites: functional regression returns pass/fail, performance measures latency and throughput, security identifies vulnerabilities, accessibility counts rule violations, compatibility checks a browser/device matrix, and reliability measures recovery time and error rates. These results all contribute to assessing product quality yet differ in units and meaning.

If you sum everything into a "total defects" count, average percentages, or convert all outcomes into a single generic score, reports can mask severe issues. One critical vulnerability cannot be offset by hundreds of passing functional tests; p95 latency from two workers cannot be simply averaged; the error rate of a tiny suite cannot be weighted equally with a suite sending millions of requests. Aggregation must follow metric types and domain-specific rules before deriving a release conclusion from published quality gates.

## 1. Why specialized suite results cannot be merged directly

Each suite type observes a distinct aspect of the product and produces distinct evidence:

| Test suite | Typical results | Unit/semantics | Question to answer |
|---|---|---|---|
| Functional regression | Passed, failed, skipped | Test invocation counts and statuses | Is business behavior correct? |
| Performance/load | p50/p95/p99 latency, throughput, error rate | ms, req/s, ratio over request count | Does the system meet load and SLOs? |
| Security | Findings, severity, affected assets | Findings by fingerprint, risk level | Are any vulnerabilities violating policy? |
| Accessibility | Violations by rule/impact/page | Occurrence count or unique issues | Can users access the functionality? |
| Compatibility | Pass/fail by browser/OS/device/version | Configuration matrix | Do supported environment combinations work? |
| Reliability/chaos | Recovery time, failed operations, availability | Seconds, failure counts, ratios, and measurement windows | How does the system recover and sustain service? |
| Coverage/mutation | Covered items, mutants killed/survived | Ratio over element or mutant sets | Is code testing strong enough to catch bugs? |
| API/contract | Consumer/provider contract outcomes | Contracts or interactions | Are integrating parties compatible? |

Numbers in this table are not interchangeable. "12 accessibility issues," "12 vulnerabilities," and "12 functional failures" share the same numeric count yet differ completely in meaning and impact.

The goal of aggregation is to combine evidence for decision-making, not to erase differences between evidence types.

## 2. Principle: standardize representation, preserve semantics

A sound aggregation system should use a common envelope for metadata and statuses while keeping specialized metric payloads intact.

**Can be standardized:**

- Identifiers for run, suite, test, environment, build, and evidence.
- Timestamp, duration, schema version, and result source.
- Metric name, data kind, unit, scope, and aggregation rule.
- Quality gate check status and pass/fail/incomplete reasons.
- Representation of errors, warnings, and provenance.

**Must be preserved per type:**

- Measurement units and metric direction (good/bad).
- Denominators, sample counts, populations, and measurement intervals.
- Data distributions or histograms when metrics are percentiles.
- Severity, fingerprint, asset, and remediation status for findings.
- Browser/OS/device/version for compatibility.
- Measured element sets for coverage.
- Baselines and load conditions for performance.

Never reduce all results into a unitless score. If dashboards need an overall status, create a dedicated gate status while preserving raw native figures in specialized sections.

## 3. Classifying metrics before choosing an aggregation method

Before writing an aggregator, classify each metric. Aggregation operations must obey data types and statistical meaning.

| Metric kind | Examples | Valid aggregation | Notes |
|---|---|---|---|
| Count | Failed assertions, findings | Sum after deduplicating by identity | Must distinguish occurrences from unique issues. |
| Rate/proportion | Error rate, pass rate | Sum numerators and sum denominators, then divide | Do not average sub-percentages when denominators differ. |
| Duration/scalar | Recovery time, setup time | Keep samples or aggregate per goal (mean/median/max) | Must share exact definition and units. |
| Distribution | Latency, response size | Merge raw samples, histograms, or compatible sketches | Never average percentiles. |
| Throughput | Requests/second | Total operations divided by matching time windows | Do not sum req/s from unsynchronized intervals. |
| Gauge | Memory in use, queue depth | Store over time; use max/mean/time-weighted mean per goal | Instantaneous values are not counters. |
| Set | Vulnerability list, unique accessibility issues | Union by fingerprint/identity | Requires deduplication rules. |
| Matrix | Browser × OS × version | Keep per-cell outcomes | Never hide a failing cell behind a matrix average. |
| Coverage | Covered lines/branches/contracts | Union covered sets and applicable sets | Avoid double-counting items across shards. |
| Ordinal/category | Severity, risk level, status | Keep categories and apply defined policy/ranking | Never average categories like continuous numbers. |

A field named `value` is insufficient to describe a metric. The aggregator must know whether it is a count, ratio, percentile, gauge, or category before applying any computation.

## 4. Designing typed metric envelopes

A common envelope carries identity and metadata; the `measurement` section holds the specific metric type.

Performance metric example:

```json
{
  "schema_version": 1,
  "run_id": "run-1842",
  "suite_id": "performance-checkout",
  "suite_type": "performance",
  "subject": {
    "service": "checkout-api",
    "build": "8f1a2d7",
    "environment": "staging-a"
  },
  "measurement": {
    "metric": "http.server.request.duration",
    "kind": "distribution",
    "unit": "ms",
    "statistic": "histogram",
    "sample_count": 12000,
    "histogram": {
      "cumulative_buckets": [
        {"le": 50, "count": 1200},
        {"le": 100, "count": 6000},
        {"le": 200, "count": 9900},
        {"le": 500, "count": 11700},
        {"le": 1000, "count": 12000},
        {"le": "+Inf", "count": 12000}
      ]
    },
    "direction": "lower_is_better"
  },
  "conditions": {
    "window_seconds": 300,
    "concurrency": 100,
    "request_mix": "checkout-v3"
  },
  "evidence": ["artifacts/run-1842/perf/histogram.json"]
}
```

Error rate metric example:

```json
{
  "metric": "http.request.error_rate",
  "kind": "rate",
  "unit": "ratio",
  "numerator": 120,
  "denominator": 12000,
  "value": 0.01,
  "direction": "lower_is_better"
}
```

Security finding example:

```json
{
  "suite_type": "security",
  "finding": {
    "fingerprint": "sha256:<64-hex-character-digest>",
    "rule_id": "CWE-89-check-01",
    "severity": "HIGH",
    "asset": "checkout-api",
    "location": "src/payment/QueryBuilder.java",
    "status": "OPEN"
  }
}
```

These examples illustrate structure only. In real implementations, fingerprints must be stable by rule, asset, and location/target; never put secrets or sensitive data into payloads.

### 4.1. Mandatory metric fields

At a minimum, include:

- `metric`: namespaced name with a stable definition.
- `kind`: `count`, `rate`, `distribution`, `gauge`, `set`, `matrix`, `coverage`, or agreed type.
- `unit`: explicit unit, e.g., `ms`, `bytes`, `req/s`, `ratio`, `count`.
- `scope`: test, endpoint, service, build, environment, or measured population.
- `sample_count` or numerator/denominator where applicable.
- `direction`: `lower_is_better`, `higher_is_better`, `target_range`, or `informational`.
- `conditions`: load, configuration, timing, browser, OS, and relevant context.
- `evidence_ref`: location of raw data/reports.

Do not use `unit: "percent"` when actual values are 0–1 ratios without stating the scale explicitly. For example, `0.025 ratio` equals `2.5%`; if one worker emits `0.025` and another emits `2.5`, the aggregator must catch the scale mismatch instead of summing them.

### 4.2. Metric definitions are contracts

Metric names alone are insufficient. `request.duration` could mean client end-to-end time, server processing time, or a single span duration. Such metrics cannot be merged without sharing the exact definition.

Each metric needs a contract specifying:

- Start/end points of measurement.
- Units and precision.
- Population or request types counted.
- Load and environment conditions.
- Rules for filtering errors, warm-up, and outliers.
- Valid aggregation operations.
- Baselines and gate thresholds if any.

When a contract changes, version the metric or record a measurement definition version to avoid comparing non-equivalent figures.

## 5. Safe unit conversions

Convert units only when two values measure the same physical quantity with identical semantics.

Valid conversion examples:

- `1 s = 1000 ms` for the same latency type.
- `1 MiB = 1,048,576 bytes` if metrics use binary units.
- Ratio `0.02` can display as `2%` when scale is declared.
- `req/min` can convert to `req/s` by dividing by 60.

Never convert or add:

- Severity `HIGH` into an arbitrary number and add to `CRITICAL`.
- Vulnerability counts with functional failure counts.
- p95 latency with mean latency.
- Browser pass counts with request success rates.
- Line coverage with branch coverage without keeping coverage types separate.

### 5.1. Checking dimensions and scales

Before merging, confirm metrics share:

- Quantity and unit dimension.
- Scale (0–1 ratio versus 0–100 percent).
- Metric definition/version.
- Compatible scope/population and measurement conditions.
- Matching time intervals and sample types.

If incompatible, keep them in separate groups or mark `NOT_COMPARABLE`. Never guess conversions.

### 5.2. Precision and rounding

Store raw values at adequate precision; round only at display time. Never round per-worker values before summing because errors accumulate. For instance, rates `0.0049` and `0.0051` rounded early to one decimal percentage both show `0.5%`, hiding differences near thresholds.

## 6. Aggregating counts and findings

Counts look simple to sum, yet occurrences and unique objects must be distinguished.

Example accessibility scanner running across three workers:

| Worker | Occurrences | Unique fingerprints |
|---|---:|---:|
| A | 12 | 9 |
| B | 15 | 10 |
| C | 8 | 7 |

Total occurrences equal 35. Yet if issues with the same fingerprint appear across multiple workers/page snapshots, unique issues may be fewer than 26. Define clearly whether reports count:

- Total occurrences across pages/components.
- Unique issues by fingerprint.
- Violated rules count.
- Impacted assets count.

### 6.1. Deduplicating by semantic fingerprint

Fingerprints should rely on finding identity, such as rule ID, asset, endpoint/component, and normalized location. If fingerprints rely solely on message text, wording tweaks create new findings; if too broad, distinct bugs collapse together.

Keep occurrences separate to show how widespread an issue is. Each unique finding should carry a list of locations/occurrences without erasing impact scope.

### 6.2. Security findings

Security reports should preserve severity, confidence, exploitability/context, affected assets, open/accepted/fixed status, and evidence. Finding counts can be summed by severity after deduplication, but never average severities to invent a "safety score."

One Critical finding still fails the gate even if Low findings drop sharply. Accepted-risk findings need an approver, reason, and expiration; never delete them from history or downgrade severity to make reports green.

### 6.3. Accessibility findings

Accessibility issues should group by impact/standard/rule, page or component, and status. One rule can generate many occurrences; one shared component across 20 pages can spawn 20 occurrences with one root cause. Reports should show unique issues, occurrences, and page coverage.

Never merge violation counts from different scanners if rule sets, standard versions, or severity scales are not equivalent.

## 7. Aggregating rates: sum numerators and denominators

For rates/proportions, the standard aggregation formula is:

\[
R_{combined} = \frac{\sum_i numerator_i}{\sum_i denominator_i}
\]

Do not take the arithmetic mean of sub-rates when denominators differ.

Example:

| Worker | Failed requests | Total requests | Error rate |
|---|---:|---:|---:|
| A | 10 | 100 | 10% |
| B | 10 | 10,000 | 0.1% |

A simple average of the two rates is 5.05%, whereas the true request-weighted rate is:

\[
\frac{10+10}{100+10,000} = 0.198\%
\]

The difference is huge. Aggregators must receive numerators and denominators, not just pre-computed percentages.

### 7.1. Functional suite pass rate

If workers execute disjoint sets of invocations, pass rate can equal passing invocations divided by invocations with valid outcomes per policy. However, resolve retries at the invocation level first so attempts are not counted as separate tests.

Never count `SKIPPED`, `NOT_RUN`, or `MISSING_RESULT` as passed. Reports should display denominators and separate status buckets.

### 7.2. Availability and error rate

Availability usually requires measurement duration and a downtime definition; error rate usually relies on request counts. Never substitute one metric for the other. When multiple workers submit results, determine whether they measured the same service population and time window or independent loads.

### 7.3. Weights must come from real denominators

Never weight by worker count, execution duration, or shard count if they do not represent the measured population. For rates, the denominator is the natural weight. For other metric kinds, determine the proper estimator.

### 7.4. Merging means and scalar durations

If each worker emits a mean of the same quantity, you need sample counts to compute a weighted mean:

\[
\bar{x}_{combined} = \frac{\sum_i n_i\bar{x}_i}{\sum_i n_i}
\]

Where `n_i` is the worker's sample count and `x̄_i` is that worker's mean. Never take a simple average of means when sample counts differ. If the goal is a median or percentile, raw samples or mergeable distribution summaries are required; you cannot recover an overall median from per-worker medians.

For `min`/`max`, you can take the min of local minima or max of local maxima if measuring the same metric, same population, with no missing shards. For gauges like memory usage, decide whether you want peak, sample average, or time-weighted average; if samples are unevenly spaced, arithmetic averages may misrepresent utilization over time.

## 8. Aggregating latency and distributions: never average percentiles

Latency is a distribution, not a single scalar. p50, p90, p95, and p99 describe quantiles of a distribution. You cannot average per-worker p95 values to produce an overall p95.

Example:

| Worker | Samples | p95 latency |
|---|---:|---:|
| A | 100 | 100 ms |
| B | 10,000 | 500 ms |

The average p95 is 300 ms, which does not represent the p95 across 10,100 samples. Worker B has far more samples and a different distribution. You must merge raw samples, compatible histograms, or mergeable sketches.

### 8.1. Merging raw samples

If all samples are stored, combine samples from all workers, sort by value, and compute quantiles using one consistent statistical definition. This is exact and direct, though expensive in storage and transfer.

### 8.2. Merging histograms

Histograms can merge if workers share identical bucket boundaries, units, and semantics. For cumulative histograms like the earlier example, sum counts at matching bounds; for non-cumulative histograms, sum counts per matching bin. Then compute approximate quantiles from the merged histogram.

If bucket boundaries differ, never add bucket indexes directly. Convert from raw data into a common schema if available, or flag that exact merging is impossible. Re-binning already lossy histograms only approximates results and must document approximation error.

### 8.3. Merging sketches like HDR Histogram or t-digest

Mergeable sketch structures save storage. However, workers must use identical configurations/precision and understand algorithmic error bounds. Not all percentile summaries are mergeable by simple averaging.

### 8.4. Keep both quantiles and sample counts

Performance reports should retain `sample_count`, quantiles, min/max, histogram/sketch references, warm-up policy, and test conditions. Quantiles without sample counts or distribution context are hard to trust.

## 9. Aggregating throughput and measurement windows

Throughput is operations per unit time. Check whether measurement windows align.

If workers A and B run concurrently against the same service over the same 60 seconds, aggregate throughput equals total successful operations divided by 60 seconds, provided both measure the same population without double-counting. Do not sum two req/s values if workers measured different durations without converting back to operations and matching windows.

Example:

| Worker | Successful requests | Window |
|---|---:|---:|
| A | 6,000 | 60 s |
| B | 4,000 | 60 s |

If both workers measured the same concurrent window, total throughput is `10,000 / 60 = 166.7 req/s`. If B ran for only 30 seconds inside that window, clarify the objective: throughput while B was active versus throughput over the full window; never sum rates without window context.

### 9.1. Successful throughput and offered load

Distinguish offered load (requests sent) from achieved throughput (requests completed successfully). Under saturation, offered load can stay high while successful throughput drops. Report request counts, success counts, error rate, and latency together to reveal saturation.

### 9.2. Concurrent workers can interfere

If workers load the same environment, results reflect aggregate load rather than each worker in isolation. Record concurrency, arrival rate, request mix, dataset, and ramp-up duration. Never compare against baselines run at different loads.

## 10. Coverage and mutation scores

Coverage is a ratio over a measurable set of elements: lines, branches, statements, methods, or requirements. Two shards may cover the same line; summing covered line counts across shards double-counts them.

### 10.1. Union element sets, never sum ratios

If shard A covers lines `{1,2,3}` and shard B covers `{3,4}`, total covered lines are `{1,2,3,4}` with 4 unique elements, not 3 + 2 = 5.

Overall coverage:

\[
Coverage = \frac{|Covered\ elements\ across\ suite|}{|Applicable\ elements|}
\]

The denominator set must share the exact source revision, filters, modules, and coverage type. If shards measured different builds or used different exclusion rules, do not merge.

### 10.2. Mutation score

Mutation score is typically killed mutants divided by evaluable mutants, with published rules for excluding equivalent/invalid mutants. Merge shards by summing killed mutants and matching denominators after deduplicating mutant IDs; never average scores across shards with differing mutant counts.

### 10.3. Do not treat coverage as sole quality proof

High coverage does not prove assertions are meaningful. Reports should retain coverage type, denominator, exclusions, source revision, and mutation data if present. Never merge line coverage and branch coverage into a single combined percentage.

## 11. Compatibility is a matrix, not a single ratio

Compatibility tests typically run across multiple combinations:

- Browser and browser version.
- OS and version.
- Device, viewport, pixel density.
- Runtime, driver, or database version.
- Locale, timezone, and feature configuration.

Each cell of the matrix is an independent result. Reports should show which combinations passed/failed/unsupported/skipped and why.

| Browser | OS | Version | Result | Notes |
|---|---|---|---|---|
| Chromium | Windows | 128 | PASS | Baseline supported. |
| Firefox | Windows | 129 | FAIL | Download flow regression. |
| WebKit | macOS | 18 | PASS | Supported configuration. |
| Legacy browser | Windows | 109 | UNSUPPORTED | Outside support matrix. |

Never compute 3/4 = 75% and declare compatibility passing if the failing cell is a mandatory browser. Quality gates must follow the support matrix and combination priorities.

### 11.1. Distinguishing unsupported and not run

`UNSUPPORTED` is an intentional product decision for combinations outside the support matrix. `NOT_RUN` means tests were not executed; `SKIPPED` means bypassed per condition. Never conflate these statuses.

### 11.2. Weights by support tier must be published

If the product uses support tiers (primary, secondary, best-effort), gates can apply different thresholds. Yet weighting must never hide a severe bug on a mandatory combination. Retain per-cell outcomes so readers can inspect them.

## 12. Reliability, chaos, and recovery metrics

Reliability suites may measure:

- Mean time to detect (MTTD).
- Recovery time (MTTR or recovery duration per internal definition).
- Failed operations during the fault window.
- Success rate during and after the incident.
- Successful failover count.
- Data loss or duplicate event processing rates.
- Time for queue backlogs to return to normal.

These metrics must record the fault scenario, start/end timestamps, service topology, recovery criterion, and traffic level. Never merge recovery times across scenarios if one measures from fault injection and another measures from alert firing.

### 12.1. MTTR has multiple definitions

MTTR can mean mean time to repair, restore, or recover depending on the organization. Document the exact definition in the metric contract. Never compare two reports labeled MTTR that use different start/end events.

### 12.2. Aggregating errors in the fault window

Error rates during fault windows require numerators/denominators and explicit windows. Aggregate by total failed requests divided by total requests over matching windows; never average worker percentages when sample sizes differ.

### 12.3. Preserve per-fault-scenario results

A chaos run may test node loss, network partitions, dependency latency, and pod restarts. Each scenario has its own pass criteria. Summaries should show which scenarios met recovery objectives, not just a total count of passing scenarios.

## 13. Contract and integration suites

Contract suites verify consumer expectations against provider implementations. Results should bind to consumer, provider, contract version, operation, and interaction.

When aggregating across multiple consumers:

- Keep results per consumer/provider pair.
- Separate contract verification from provider deployment smoke tests.
- Never roll an unrun consumer into pass just because other consumers passed.
- Record the contract revision and verified provider build.
- Deduplicate interactions by contract identity, not just endpoint name.

When multiple consumers share one provider, a provider change may break some contracts while passing others. Dashboards must highlight affected consumers to show blast radius.

## 14. Dedicated quality gates per suite

Each suite type needs its own thresholds and rules. A policy can define:

| Suite | Example gate | Outcome on violation |
|---|---|---|
| Functional regression | Zero failed tests in required scope; zero missing results. | FAIL/INCOMPLETE |
| Performance | p95 below SLO, error rate below threshold, sufficient sample count. | FAIL or INCONCLUSIVE |
| Security | Zero unaddressed Critical/High findings per policy. | FAIL or approved RISK_ACCEPTED |
| Accessibility | Zero blocker/critical issues; remaining levels per standard. | FAIL/WARN |
| Compatibility | All mandatory combinations pass. | FAIL/INCOMPLETE |
| Reliability | Recovery times and error budgets within targets. | FAIL |
| Coverage | Meets threshold for exact coverage type and scope. | WARN/FAIL per policy |
| Contract | All mandatory consumer/provider pairs compatible. | FAIL/INCOMPLETE |

Thresholds in this table illustrate policy structure, not universal standards. Product, QA, security, and SRE must approve thresholds based on risk and product requirements.

### 14.1. Distinguishing FAIL, WARN, and INCONCLUSIVE

- `FAIL`: definitive evidence shows the gate was not met.
- `WARN`: issues exist, but policy permits proceeding with warning/exception.
- `INCONCLUSIVE`: insufficient data, sample too small, environment broken, or results non-comparable.
- `INCOMPLETE`: part of a mandatory suite did not run or lacks reports.
- `PASS`: sufficient data and all mandatory gates met.
- `NOT_APPLICABLE`: suite is outside release scope, with documented justification.

Never convert `INCONCLUSIVE` or `INCOMPLETE` into `PASS`. Missing data is not evidence of good quality.

### 14.2. Severity gates are non-compensatory

A critical security finding cannot be compensated by performance beating SLOs; a mandatory browser failing cannot be compensated by other browsers passing. For critical gates, use hard gates or explicitly approved risk acceptance, never weighted averages.

### 14.3. Baselines require identical conditions

Performance baselines require matching workload, environment class, data shape, and metric definition. Coverage baselines require matching source scope/filters. Security baselines require matching scanner/rule pack or mapping versions. If conditions differ, report `NOT_COMPARABLE` or create a new baseline instead of comparing numbers directly.

## 15. Creating a release roll-up without losing detail

A release summary can display the aggregate status at the top, followed by sections grouped by suite type showing native metrics.

Example:

```text
Release validation: BLOCKED

Functional regression
  1,240 invocations | 1,238 passed | 2 failed
  Gate: FAIL

Performance
  p95: 420 ms | target: <= 350 ms
  Error rate: 0.12% | target: <= 0.20%
  Gate: FAIL (latency)

Security
  Critical: 0 | High: 1 | Medium: 4
  Gate: FAIL (unaccepted High finding)

Accessibility
  Blocker: 0 | Serious: 2 | Moderate: 8
  Gate: WARN

Compatibility
  Required cells: 12 | Passed: 11 | Failed: 1
  Gate: FAIL
```

The `BLOCKED` roll-up comes from unmet hard gates. The summary preserves counts, units, thresholds, samples, and individual statuses so decision-makers understand why.

### 15.1. Policy-driven overall status

A simple rule set:

1. If any hard gate is `FAIL`, release validation is `BLOCKED`.
2. If no hard fail exists yet mandatory suites are `INCOMPLETE` or `INCONCLUSIVE`, status is `PENDING` or `INCOMPLETE`.
3. If all mandatory gates `PASS` yet warnings/approved exceptions exist, status is `PASS_WITH_WARNINGS`.
4. Only when all mandatory gates pass and no unresolved exceptions remain is status `PASS`.

Precedence order and status names must align with release policy. Do not let aggregators infer status from total defect counts.

### 15.2. Use weighted scores only with an approved model

An organization may want a composite score to track trends. When doing so:

- Choose metrics normalizable onto a common scale via a published method.
- Publish weights, thresholds, missing-data behavior, and scoring model version.
- Keep separate hard gates for non-compensatory risks.
- Expose score components so outcomes remain explainable.
- Never replace native metrics with a composite score.

Never assign arbitrary points to severities or statuses and sum them into a score as if they were continuous quantities.

## 16. Example aggregation policy configuration

YAML example describing metrics and gates:

```yaml
policy_version: 3
release_gate:
  mode: all_required_gates
  required_suites:
    - functional-regression
    - performance-checkout
    - security-scan
    - compatibility-web

metrics:
  - suite: performance-checkout
    metric: http.server.request.duration
    kind: distribution
    unit: ms
    statistic: p95
    operator: less_than_or_equal
    threshold: 350
    min_samples: 10000
    aggregation: merge_histogram

  - suite: performance-checkout
    metric: http.request.error_rate
    kind: rate
    unit: ratio
    operator: less_than_or_equal
    threshold: 0.002
    aggregation: sum_numerator_over_sum_denominator

  - suite: security-scan
    metric: open_findings
    kind: finding_set
    hard_gate:
      disallowed_severity: [CRITICAL, HIGH]
      allow_exception_with_approval: true
      exception_expiry_required: true
```

This is an illustrative example. The aggregator must validate schema, units, histogram compatibility, and `min_samples` before evaluating thresholds. Never apply `merge_histogram` if bucket layouts or metric definitions differ.

## 17. Data quality and comparability

Aggregation is only trustworthy when input data is complete and compatible. Before merging, verify:

- Schema version is supported.
- Metric definition/version matches.
- Unit and scale are valid.
- Scope, build, and environment are identified.
- Sample count or denominator is greater than 0.
- No duplicate samples exist from worker retries.
- Measurement intervals do not drift beyond policy.
- Histograms/sketches are mergeable.
- Finding fingerprints and severity mappings are versioned.
- Evidence exists, checksums match, and files were not overwritten.

If a worker reports `sample_count = 0`, never treat the metric as 0 latency or 0 errors. That is zero-sample data. If a suite fails to submit a report, status is missing/incomplete, not pass.

### 17.1. Handling outliers and warm-up

Never strip outliers merely because they worsen results. Performance suites must define warm-up, outlier policy, timeout samples, and failed request handling before running. Retain raw data or evidence sufficient to recompute metrics.

### 17.2. Asynchronously timed data

When workers measure across different time windows, do not merge them as simultaneous samples if workload/service states changed. Record window start/end, timezone/clock source, and workload phase. If aggregating per run, define the shared window explicitly.

### 17.3. Missing data is not zero

Missing data, not run, not applicable, and measured zero are four distinct states. Schemas must preserve this distinction so dashboards and release gates do not misinterpret them.

## 18. Diagnosing aggregation errors

| Symptom | Possible cause | How to inspect |
|---|---|---|
| Overall error rate differs sharply from workers | Averaged rates instead of summing numerators/denominators. | Check sample counts and formula. |
| Overall p95 looks unusually low | Averaged percentiles or merged incompatible histograms. | Check raw samples/histogram bounds and sample counts. |
| Finding counts grow after every retry | Failed to deduplicate fingerprints/events. | Compare finding identity and run/attempt IDs. |
| Security gate passes despite Critical | Severity converted to score or hard gate missing. | Check severity mapping and policy version. |
| Compatibility passes despite mandatory browser fail | Averaged matrix pass rate. | Check required support cells. |
| Coverage higher than expected | Summed covered items across shards, double-counting. | Union unique element IDs and denominators. |
| Throughput doubled | Summed req/s of workers measuring same traffic or wrong window. | Check operation IDs, time windows, and load topology. |
| Unstable release summary | Arrival order, missing data, or schema drift. | Rebuild from raw results and policy version. |
| Non-comparable metrics got merged | Missing unit/definition/environment validation. | Check metric contracts and `NOT_COMPARABLE`. |

Retain raw results and policy versions so reports can be recomputed. Storing only a final score makes aggregation formula bugs hard to detect.

## 19. Specialized suite aggregation review checklist

### Metrics and units

- [ ] Every metric has name, kind, unit, direction, and definition version.
- [ ] Scope/population, environment, and test conditions are recorded.
- [ ] Sample count or numerator/denominator included where needed.
- [ ] Unit conversions apply only to identical quantities and semantics.
- [ ] Missing, zero, not-run, and not-applicable are distinguished.

### Aggregation operations

- [ ] Counts are deduplicated by appropriate identity.
- [ ] Rates are computed from summed numerators/denominators.
- [ ] Percentiles are computed from raw samples or mergeable distributions.
- [ ] Throughput uses matching definitions and time windows.
- [ ] Coverage unions unique element sets.
- [ ] Security/accessibility findings retain fingerprints, severities, and occurrences.
- [ ] Compatibility retains every cell in the support matrix.
- [ ] Reliability retains fault scenarios and recovery criteria.

### Quality gates and reporting

- [ ] Each suite has dedicated thresholds and hard gates.
- [ ] Hard failures are never offset by other metrics.
- [ ] `INCOMPLETE`/`INCONCLUSIVE` are never treated as pass.
- [ ] Baselines share identical conditions and metric definitions.
- [ ] Weighted scores have approved models, weights, and versions if used.
- [ ] Summaries can be regenerated from raw results and policy versions.
- [ ] Evidence and provenance are stored, protected, and traceable.

## 20. Maintaining aggregation in CI/CD

Define metric contracts and aggregation policies in versioned repositories or configurations. Each specialized suite must emit reports with stable schemas, native units, sample counts/denominators, conditions, and evidence references. The aggregator validates data, applies valid merge operations, evaluates gates, and publishes explainable roll-ups.

When upgrading scanners, load generators, browser matrices, or coverage tools, verify whether metric definitions, rule packs, histogram layouts, or denominators changed. Never compare pre- and post-tool-change numbers directly without migration or a new baseline.

Monitor both product quality and measurement quality: missing reports, incompatible metrics, insufficient samples, duplicate findings, histogram merge failures, and policy evaluation errors. When aggregation cannot reach a trustworthy conclusion, return `INCONCLUSIVE` or `INCOMPLETE` to request re-execution/investigation.

True aggregation does not mean forcing every suite into one unit. It means preserving native metrics and domain-specific evidence, applying principled aggregation per metric type, and combining quality gates into a transparent release conclusion. Doing so keeps reports readable without hiding risks and maintains traceability back to raw data.
