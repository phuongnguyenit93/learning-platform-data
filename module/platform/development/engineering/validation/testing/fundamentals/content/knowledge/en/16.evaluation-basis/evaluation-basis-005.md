# Comparing Results with a Previous Version and the Limits of This Practice

After upgrading the trip-search service, the testing team re-ran the same test suite on the new version and observed p95 response time drop from 2.4 seconds to 1.8 seconds. The team concluded performance had improved. However, on closer inspection, the new build ran on larger servers, caches were already warmed up, and failed requests rose noticeably. The two results were not produced under equivalent conditions, so it could not yet be concluded that code changes improved performance.

Comparing results against a previous version is a useful evaluation technique: it helps detect changes in behavior, performance, stability, and coverage after product modifications. However, **performing better than a previous version does not automatically mean meeting requirements**, and matching a previous version does not prove the system is right. The previous version may already contain defects; the test suite may miss risks; environments and data may differ; and some measurements naturally fluctuate.

This lesson belongs to the **Evaluation Basis** chapter of module **VALIDATION_TESTING_FUNDAMENTALS**. Learners will understand how to choose a baseline, run fair comparisons, analyze deltas, and interpret results, while recognizing the limits of using a prior version as an evaluation basis for quality.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain the purpose and use of baselines when comparing results across versions.
2. Distinguish comparison against a previous version, comparison against expected results, and evaluation against requirement criteria.
3. Select an appropriate baseline and document build, configuration, environment, data, and test suite.
4. Compare functional results, states, performance, reliability, and quality metrics.
5. Classify deltas into improvements, regressions, intentional changes, unstable results, or inconclusive outcomes.
6. Control confounding factors such as environment, workload, data, cache, timing, and flaky tests.
7. Explain limitations when prior versions have defects, requirements change, or test suites lack full coverage.
8. Produce comparison reports containing evidence, absolute thresholds, and residual risks.

## 2. What Is Version-to-Version Comparison?

**Version-to-version comparison** is the practice of comparing test results or measurements of one version against those of a reference version to identify what changed.

The reference version is typically called the **baseline**. It may be:

- The latest stable release.
- The build immediately preceding the change under evaluation.
- A build verified to meet a defined set of criteria.
- A build prior to a scoped change.
- A stored reference configuration for performance or behavior benchmarking.

The baseline does not have to be the commit directly before the current commit. The most recent commit may be unstable, contain defects, or have been built under different conditions. Choosing a baseline should rest on evaluation goals and evidence of the reference version's state.

### 2.1. Why Compare?

Comparison helps answer:

- Did new changes break prior behavior?
- Did a fixed defect genuinely disappear?
- How did performance, resource usage, or error rates shift?
- Did a change impact unrelated features?
- Does a new test suite catch issues the old suite missed?
- Are there discrepancies needing investigation before release?

For example, after altering the trip-search query, the team can compare p95 latency, throughput, error rate, CPU, and functional results between builds. If latency drops while search results omit valid trips, that is not an overall quality improvement.

### 2.2. Comparison Does Not Replace Expected Results

There are three distinct evaluation bases:

| Basis | Question | Example |
|---|---|---|
| **Expected result / requirement** | Does the current version meet approved criteria? | Total must be 750,000 VND |
| **Baseline comparison** | How did the result change compared to the reference build? | Total changed from 750,000 VND to 747,000 VND |
| **Risk/acceptance assessment** | Does that delta impact risk and release decisions? | 3,000 VND change violates pricing rules; block release |

Expected results remain the primary basis for determining correct behavior. Baselines help spot differences, even before knowing whether a difference is good or bad.

For instance, the old version returned HTTP 200 on malformed requests, while the new version returns 422. This difference may be a bug fix per a new contract rather than a regression. Cross-check the API contract and change decision to conclude.

## 3. Choosing an Appropriate Baseline

A comparison is meaningful only when you know what the reference result represents.

### 3.1. Types of Baselines

| Baseline | Purpose | What to Verify |
|---|---|---|
| **Last known good** | Compare against the most recent build confirmed stable | Which criteria passed, environment, and known limitations |
| **Previous release** | Assess impact from current production release to new release | Compatibility of release notes, configs, and data |
| **Pre-change build** | Measure impact of a specific change | Whether any major differences exist besides the target change |
| **Golden/reference dataset** | Compare output against verified reference data | Data source, version, validity, and scope |
| **Performance baseline** | Track trends in latency, throughput, and resources | Workload, infrastructure, data, tools, and measurement method |
| **Compatibility baseline** | Compare behavior across supported environments or platforms | Version matrix, devices, browsers, and configurations |

Do not use one baseline for all goals. A stable release may fit functional regression comparisons; a controlled performance setup may better fit performance evaluations.

### 3.2. Baseline Selection Criteria

Before using a baseline, verify:

1. **Provenance:** which build/commit/tag produced the results?
2. **Status:** to what extent was the baseline verified stable?
3. **Test basis:** do requirements and contracts match in version?
4. **Test suite:** are test cases identical, or did scope change?
5. **Environment:** are infrastructure, configs, and dependencies equivalent?
6. **Data:** are dataset, initial state, and seeding/reset methods identical?
7. **Methodology:** are tools, workload, warm-up duration, and metric formulas consistent?
8. **Known limits:** does the baseline have known defects, skipped tests, or untested risks?

If one factor differs, you do not always have to discard the comparison. Explicitly note differences, evaluate impact, and qualify conclusions.

### 3.3. Why Not Always Choose the Immediately Preceding Version?

The immediately preceding version may:

- Be an experimental build that skipped mandatory checks.
- Contain known defects.
- Have been generated with unrepresentative data or configuration.
- Have a different test suite or dependency version.
- Have undergone multiple changes obscuring the starting point.

For example, if the stable release is 3.4.0 while build 3.4.1 is unverified and has a payment bug, comparing 3.5.0 only against 3.4.1 can distort evaluation. You may need to report both: delta from the immediate build and delta from last known good, explaining the purpose of each baseline.

## 4. Conditions for a Fair Comparison

A key principle is keeping factors outside the scope of change as equivalent as possible. Otherwise, observed differences may stem from environment or methodology rather than the version under test.

### 4.1. Same Test Basis and Same Objective

- Use identical requirements/acceptance criteria when objectives are unchanged.
- Use identical test cases, or explicitly note added/removed cases.
- Keep the same oracle and evaluation method when requirements stay constant.
- If requirements changed, separate old-behavior comparison from evaluation against new requirements.
- Never silently edit expected results to make the new version pass.

When requirements change, record the test basis version for each run. Past results evaluated under old requirements cannot be directly compared as if evaluated under new requirements.

### 4.2. Controlling the Environment

Record and compare:

- CPU, memory, instance counts, and machine types.
- Runtime, database, OS, and library versions.
- Network settings, caches, connection pools, and resource limits.
- Feature flags, configuration variables, and security policies.
- Dependent service versions and sandbox/production endpoints.
- Devices, browsers, locales, and time zones when relevant.

For performance tests, hardware or instance count changes can heavily skew results. If infrastructure must differ, treat it as an evaluation variable and avoid attributing all gains to code.

### 4.3. Controlling Data

- Use the same dataset version or equivalent copies.
- Ensure identical initial states.
- Control warm vs. cold caches.
- Isolate data between runs.
- Use identical data distributions and volumes during load testing.
- Prevent earlier runs from mutating fixtures for subsequent runs.

For example, latency from a build tested on an empty database cannot be directly compared to one tested with millions of records without adjustment or explanation.

### 4.4. Controlling Methodology and Tools

Keep consistent:

- Test script and framework versions.
- Load generation strategy and virtual user counts.
- Warm-up duration and measurement window.
- Formulas for percentiles, throughput, and error rates.
- Measurement start and end boundaries.
- Log, metric, and trace collection methods.
- Rules for excluding outliers or invalid requests.

If tools or methods change, verify whether metrics remain comparable. Never switch measurement approaches mid-stream and present the delta as a product trend.

### 4.5. Repeated Runs and Order Control

Especially for performance and variable systems:

- Execute multiple runs under equivalent conditions.
- Report distributions and variance, not a single number.
- Maintain consistent warm-up and cache states.
- Consider alternating baseline/current execution order to minimize time-of-day or background load bias.
- Monitor load generator resources.
- Log anomalous runs and reasons for any exclusions.

Repeating runs cannot rescue a flawed experimental design. It only estimates variance when conditions and methods are valid.

## 5. Comparing Functional Results

For functional tests, comparison focuses on outputs, states, side effects, and observable behavior.

### 5.1. Case-by-Case Comparison

A comparison table may include:

| Field | Baseline | New Version |
|---|---|---|
| Test ID | TC-PRICE-001 | TC-PRICE-001 |
| Build | 3.4.0 | 3.5.0 |
| Expected | Discount 80,000 VND, total 750,000 VND | Same test basis if requirements unchanged |
| Actual | Discount 80,000 VND, total 750,000 VND | Discount 83,000 VND, total 747,000 VND |
| Status | PASS | FAIL |
| Difference | No deviation from expected | Discount basis may have included shipping fee |

Discrepancies must be checked against expected results and requirements. The baseline merely reveals that the new version changed; it is not the authority on the right total.

### 5.2. Comparing Data Structures

For APIs or data payloads, compare:

- Added, removed, or re-typed fields.
- Values and units.
- Nullability and defaults.
- Ordering or uniqueness when required by contract.
- Final states and side effects.
- Error codes and error schemas.

Do not compare raw JSON byte-for-byte if field ordering, timestamps, or IDs may legitimately vary. Normalize non-meaningful parts relative to the test objective while preserving business-meaningful differences.

### 5.3. Classifying Functional Differences

| Difference Type | Interpretation | Action |
|---|---|---|
| New behavior matching requirements | Intentional change | Update test basis and approved expected results |
| Regression | Prior valid behavior broke against active requirements | Log defect, run impact analysis |
| Old defect fixed | Previous deviation disappeared | Confirmation test and update defect status |
| Undetermined difference | Unclear whether intentional or a bug | Investigate, ask owner, avoid jumping to conclusions |
| Environment/data-induced difference | Run conditions were not equivalent | Re-control conditions or qualify conclusions |

## 6. Comparing Performance Results and Measurements

Performance comparisons demand attention to units, distributions, workloads, and noise.

### 6.1. Commonly Compared Metrics

| Metric | Meaning in Comparison |
|---|---|
| p50/p90/p95/p99 latency | Response times at percentile boundaries |
| Throughput | Requests/transactions completed per unit time |
| Error rate | Proportion of failed requests/transactions |
| CPU/memory/I/O | Resources consumed to produce outcomes |
| Queue depth | Backlog level in queues |
| Database query time | Query duration and database load |
| Saturation | Proximity to resource/system limits |

Never compare p95 alone. A build can reduce latency by rejecting more requests, degrading output quality, or skipping a processing step. Examine throughput, error rate, correctness, and resource usage together.

### 6.2. Calculating Percentage Change

For metrics with linear directional meaning and a non-zero baseline, relative change can be calculated:

\[
\text{Relative change (\%)} =
\frac{\text{Current} - \text{Baseline}}{\text{Baseline}} \times 100
\]

Example: p95 latency drops from 2.4 seconds to 1.8 seconds:

\[
\frac{1.8 - 2.4}{2.4} \times 100 = -25\%
\]

Latency dropped 25% compared to the baseline in this measurement. This only describes the delta; it does not yet prove performance requirements are met or that code changes caused it.

For metrics where lower is better (latency, error rate), negative percentages usually denote reductions; for metrics where higher is better (throughput under identical conditions), positive percentages usually denote increases. Always state the desired direction to avoid misinterpretation.

### 6.3. When the Baseline Is Zero

You cannot divide by a zero baseline to compute a percentage change. For instance, critical security findings rising from 0 to 1 has no meaningful finite percentage. Report absolute change, severity, and context:

- Baseline: 0 critical findings.
- Current: 1 critical finding.
- Delta: +1 finding.
- Impact: per severity classification and affected scope.

### 6.4. Combining Absolute Thresholds with Relative Comparisons

Suppose the requirement is p95 no more than 2 seconds:

| Baseline | Current | Comparison | Threshold Evaluation |
|---:|---:|---|---|
| 3.0 s | 2.5 s | 16.7% improvement | Still FAILS because it exceeds 2 s |
| 2.2 s | 1.9 s | 13.6% improvement | Meets p95 if other criteria also pass |
| 1.5 s | 1.8 s | 20% regression | Still below 2 s, yet investigate if allowed regression budget is tighter |

Relative comparison shows direction/trend; absolute thresholds show whether requirements are satisfied. Both are necessary.

### 6.5. Comparing Distributions, Not Single Numbers

Two runs can share the same p95 yet have completely different distribution shapes. Inspect:

- p50 for typical experience.
- p90/p95/p99 for tail behavior.
- Histograms or raw distributions where available.
- Sample counts and measurement duration.
- Error rates and timeouts.
- Breakdown by endpoint, region, or operation type.

Never average p95 values from separate runs and treat that as an aggregate p95. For combined analysis, use appropriate raw sample aggregation or defined statistical methods.

## 7. Comparing Reliability and Other Non-Functional Results

### 7.1. Reliability and Availability

You can compare:

- Transaction success rates.
- Incident counts and outage durations.
- Error rates by category.
- Retry counts and final outcomes.
- Recovery times.
- Data loss relative to RPO.

Use identical measurement definitions. For example, uptime measured on a health endpoint may not reflect customers' ability to complete transactions.

### 7.2. Security Findings

Comparing finding counts can help, provided you check:

- Severity and exploitability.
- Affected assets and flows.
- New, fixed, reopened, or reclassified findings.
- Scanner scope and enabled rulesets.
- False positives and verification methods.

Fewer findings do not necessarily mean better security if scanner rules were disabled or scan scope shrank. One new critical finding may outweigh many closed low findings.

### 7.3. Usability and Accessibility

Cross-version comparisons may include:

- Task completion rates.
- Time on task.
- Error counts or assistance requests.
- Scores and qualitative feedback.
- Confirmed accessibility violations against chosen criteria.

Participant cohorts, tasks, instructions, and contexts must remain equivalent. Differing user samples can introduce variations unrelated to the interface. Qualitative data also needs interpretation rather than merely tallying comments.

### 7.4. Coverage and Test Suites

Comparing passing test counts or code coverage requires context on scope:

- Which test cases were added/removed/modified?
- Which requirements/risks gained new evidence?
- Are any tests blocked or not run?
- Does code coverage measure lines, branches, or something else?
- Do new tests have meaningful assertions or merely execute code?

Higher coverage does not automatically prove higher quality. Adding assertion-less tests or deleting tough tests can make coverage look better while real risk grows.

## 8. Analyzing Deltas Between Two Versions

Do not stop at flagging "different." Classify, verify, and scope impacts.

### 8.1. Result Categories

| Category | Meaning |
|---|---|
| **New failure** | Test passed previously, now fails |
| **Fixed failure** | Test failed previously, now passes |
| **Unchanged pass** | Passed in both versions |
| **Unchanged failure** | Failed in both versions |
| **Newly added test** | Test did not exist in baseline |
| **Removed/retired test** | Test no longer runs in current version |
| **Flaky/inconsistent** | Outcome varies across equivalent runs |
| **Inconclusive/blocked** | Insufficient conditions to draw a conclusion |
| **Intentional behavior change** | Difference requested and approved |

### 8.2. Test Comparison Matrix

| Baseline | Current | Preliminary Classification | Next Steps |
|---|---|---|---|
| PASS | PASS | No regression observed | Review coverage limits |
| PASS | FAIL | Possible regression | Check test, environment, expected, and changes |
| FAIL | PASS | Possible defect fix | Confirm fix and run related regression |
| FAIL | FAIL | Defect persists or same condition unaddressed | Investigate root cause and severity |
| NOT RUN | PASS/FAIL | No baseline comparison | Evaluate against expected and record new test |
| PASS/FAIL | BLOCKED | Unable to compare this run | Clear blocker or document risk |

This is a preliminary classification. Passing in both versions does not prove behavior is right if the test case has a flawed oracle or fails to test critical risks.

### 8.3. Workflow for Investigating a Delta

1. Confirm results and evidence from both runs.
2. Verify build, test cases, test data, environment, and configuration.
3. Inspect code changes, requirements, dependencies, and feature flags.
4. Determine whether the difference is intentional.
5. Cross-check expected results against current test basis.
6. Reproduce under controlled conditions.
7. Identify impact scope and additional tests needed.
8. Document conclusions, confidence level, and residual risks.

Do not automatically file a defect for every difference. It might be an approved change, differing data, a flaky test, or a bug in the test itself.

## 9. Running Example: Comparing Two Versions of a Pricing Service

Suppose the system has approved rules:

- Code SAVE10 gives 10% off merchandise subtotal.
- Maximum discount is 100,000 VND.
- Shipping fee is not discounted.
- Fractions are rounded down to whole VND.

Test case TC-PRICE-001 uses:

- Merchandise subtotal: 800,000 VND.
- Shipping fee: 30,000 VND.
- Code: SAVE10.

Expected:

~~~text
discount = min(floor(800000 * 10 / 100), 100000)
         = 80000

total = 800000 - 80000 + 30000
      = 750000
~~~

### 9.1. Comparison Results

| Attribute | Baseline 3.4.0 | Current 3.5.0 | Expected |
|---|---:|---:|---:|
| Discount | 80,000 VND | 83,000 VND | 80,000 VND |
| Shipping fee | 30,000 VND | 30,000 VND | 30,000 VND |
| Total | 750,000 VND | 747,000 VND | 750,000 VND |
| Status | PASS | FAIL | PASS when actual matches expected |

The new version differs from both baseline and expected. The team should investigate whether the formula mistakenly included the shipping fee in the discount base. After confirmation, log a defect and add tests with positive shipping fees.

### 9.2. Do Not Confuse Relative Improvement with Meeting Requirements

Suppose simultaneously the team measures quote API p95:

| Metric | Baseline | Current | Approved Threshold |
|---|---:|---:|---:|
| p95 latency | 2.4 s | 1.8 s | ≤ 2.0 s |
| Error rate | 0.1% | 1.2% | < 0.5% |
| Total price correctness | 100% in test sample | One faulty case | All mandatory cases correct |

Latency appears improved and meets its standalone threshold. However, error rate exceeds the threshold and a price calculation failed. You cannot conclude the new version achieves overall quality.

### 9.3. Reporting Proportional Conclusions

An appropriate conclusion:

> Under the recorded workload and environment, quote API p95 dropped from 2.4 s to 1.8 s. However, error rate rose from 0.1% to 1.2%, exceeding the 0.5% threshold. TC-PRICE-001 also failed because discount was computed as 83,000 VND instead of 80,000 VND. Results show latency improvement alongside reliability and pricing accuracy regressions; investigation is required before release.

This conclusion separates distinct pieces of evidence rather than collapsing every metric into a blanket "better" or "worse."

## 10. Limitations of Using a Previous Version as Basis

Baseline comparison is a change-detection tool, not proof of absolute quality. Understand these limitations.

### 10.1. The Baseline May Already Contain Defects

If the previous version was wrong, a new version keeping that flawed behavior will register as "unchanged." A suite comparing only against baseline may continue passing while both versions violate requirements.

**Risk mitigation:** always cross-check against current requirements, oracles, and quality criteria; use appropriately verified baselines; log known defects.

### 10.2. Requirements May Have Changed

Behavior differing from a previous version can be right if policies or acceptance criteria changed. Conversely, matching the old version can be wrong under new requirements.

**Risk mitigation:** version the test basis; distinguish regressions from intentional changes; do not use old expected results once requirements are superseded.

### 10.3. The Test Suite May Lack Risk Coverage

Both versions passing the same suite does not prove untested features work. The suite may miss branches, boundary values, permissions, concurrency, or non-functional properties.

**Risk mitigation:** evaluate coverage by requirement/risk; analyze incidents and changes; add test conditions rather than merely inflating test counts.

### 10.4. Environments and Data May Differ

Different infrastructure, caches, databases, datasets, dependencies, or workloads can alter outputs even when code is identical.

**Risk mitigation:** control conditions, record metadata, use equivalent datasets, and state limitations. When control is impossible, avoid direct causal claims.

### 10.5. Measurements Contain Noise and Variance

Performance, usability, and reliability can vary across runs due to background load, networking, schedulers, caches, participants, or randomness.

**Risk mitigation:** repeat runs, inspect distributions, use suitable statistical methods, define acceptable variance, and do not conclude from a single sample.

### 10.6. Tests May Be Flaky or Oracles Wrong

Unstable pass/fail tests create false deltas. Outdated or self-referential expected results can make both versions pass falsely.

**Risk mitigation:** investigate flakiness, verify independent oracles, and check whether tests genuinely distinguish valid from invalid behavior.

### 10.7. Intentional Changes May Break Direct Comparability

A new version may change APIs, schemas, algorithms, UIs, or metrics. When output structures are no longer equivalent, byte-by-byte comparison or legacy metrics may lose meaning.

**Risk mitigation:** define mappings between old and new outputs, use business-equivalence criteria, or establish a newly approved baseline.

### 10.8. Improving One Metric Can Degrade Another

Latency drops while error rate climbs; throughput grows while data corrupts; security findings drop because scanner rules were disabled; tests run faster because cases were skipped.

**Risk mitigation:** evaluate all mandatory metrics and correctness together rather than optimizing a single metric.

### 10.9. Comparison Does Not Identify Root Cause

If a new version changes code, database, cache, infrastructure, and dependencies together, observed deltas do not reveal which factor caused them.

**Risk mitigation:** narrow change scopes, run controlled experiments, use tracing/profiling, isolate trials, or deploy appropriate canaries. Distinguish correlation from causation.

### 10.10. Two Versions Do Not Represent Long-Term Trends

Comparing two points can be skewed by one anomalous run. It does not establish whether performance has improved or degraded across months.

**Risk mitigation:** track result series across many builds/releases with consistent methods and metadata; analyze trends instead of cherry-picking two favorable points.

## 11. When Direct Comparison Is Inappropriate

Do not force direct comparison when:

- Requirements or business rules changed fundamentally.
- Old and new APIs/schemas no longer share semantics.
- Equivalent datasets cannot be created and differences heavily skew results.
- Environment architecture/infrastructure changed without reliable calibration.
- Measurement methods or tools changed without cross-validation.
- The baseline has severe defects or unknown status.
- The old test suite no longer runs or lacks valid oracles.

In such cases, you can:

1. Compare only the portion of behavior still equivalent.
2. Separate reporting by old and new test bases.
3. Use approved absolute criteria instead of relative deltas.
4. Establish a new baseline and document replacement rationale.
5. Mark results INCONCLUSIVE if evidence is insufficient.

Do not hide loss of comparability. State why clearly and specify what can still be evaluated.

## 12. Comparing Outputs Between Versions (Differential Testing)

**Differential testing** feeds the same input or equivalent input set into two implementations/versions and compares outputs to detect discrepancies. It is especially helpful when running two versions in parallel or against a reference implementation.

### 12.1. Basic Workflow

1. Choose representative and boundary inputs.
2. Normalize required environment and state.
3. Send identical inputs to both versions under equivalent conditions.
4. Capture outputs, states, and side effects.
5. Normalize non-meaningful fields like random IDs or timestamps when permitted.
6. Compare meaningful parts per contract/business rules.
7. Classify discrepancies and investigate.

### 12.2. Example: Comparing Two Pricing Functions

~~~python
def expected_total(item_amount, shipping_fee):
    discount = min(item_amount * 10 // 100, 100_000)
    return item_amount - discount + shipping_fee

def compare_versions(old_fn, new_fn, cases):
    differences = []
    for case in cases:
        old_result = old_fn(**case)
        new_result = new_fn(**case)
        if old_result != new_result:
            differences.append({
                "input": case,
                "old": old_result,
                "new": new_result,
            })
    return differences
~~~

This is an illustrative snippet, not a complete harness. Treating the old version as an oracle risks carrying old defects into conclusions. For pricing calculations, compare both versions against an independent approved business formula.

### 12.3. Controlled Normalization

Some differences may be ignored if outside test goals:

- Random request IDs or trace IDs.
- Record creation timestamps when only business payload matters.
- Element order if contract does not guarantee ordering.
- Measured values within approved tolerances.

Never normalize away critical differences such as monetary amounts, statuses, permissions, record counts, or security fields just to make outputs match. Normalization rules must be reviewed and documented.

## 13. Version Comparison Reporting

A useful report tells readers which versions were compared, for what goal, under what conditions, what differed, and what limitations constrain the conclusion.

### 13.1. Required Information

- Baseline build/version and current build/version.
- Applicable requirements/test basis and versions.
- Test suite/test case versions.
- Environment, configuration, dependencies, and datasets.
- Workload/method/tools for measurements.
- Per-test or per-metric outcomes across both versions.
- Absolute and relative deltas where meaningful.
- Classification of differences and evidence.
- Comparison limits, unexecuted tests, and residual risks.

### 13.2. Sample Delta Table

| Test/Metric | Baseline | Current | Delta | Assessment | Action |
|---|---|---|---|---|---|
| TC-PRICE-001 | PASS | FAIL | Suspected regression | Actual differs from expected | File/investigate defect |
| TC-AUTH-007 | FAIL | PASS | Improved | Confirm defect fix | Confirmation + regression |
| Search p95 | 2.4 s | 1.8 s | -25% | Latency improved, check error rate | Cross-check thresholds and load |
| Error rate | 0.1% | 1.2% | +1.1 percentage points | Regressed | Investigate |
| Tests blocked | 2 | 4 | +2 | Missing evidence on current | Clear blockers |

For rates, distinguish **relative percentage change** from **percentage points**. Error rate rising from 0.1% to 1.2% is an increase of 1.1 percentage points; relatively, it is a 1,100% increase over baseline. These two expressions answer different questions.

### 13.3. Conclusion Template

A solid conclusion may follow this structure:

1. **Scope:** which two builds, test suites, environments, and datasets were compared.
2. **Results:** observed improvements, regressions, and functional differences.
3. **Cross-check:** which absolute criteria passed/failed.
4. **Reliability:** how environmental factors, noise, or flaky tests affect confidence.
5. **Residual risks:** blocked/not-run tests and uncovered areas.
6. **Actions/recommendations:** investigate, fix, re-run, or seek risk acceptance decision.

Avoid one-sentence claims like "the new version is better than the old one" when based on a single metric or inequivalent comparison conditions.

## 14. Integrating Comparisons into the Development Workflow

### 14.1. In Pull Requests / CI

You can run:

- Relevant unit/component tests.
- Static analysis and contract checks.
- Targeted regression by dependency.
- Fast benchmark comparisons if changes impact performance.

CI should report both outcomes and metadata so developers see which tests, builds, and conditions produced any delta.

### 14.2. Before Release

Run critical regression suites, system tests, and risk-based non-functional checks. Compare against last known good or previous release while evaluating against current criteria.

### 14.3. Post-Deploy / Canary

Compare operational signals of the canary cohort against a suitable baseline:

- Error rate.
- Latency percentiles.
- Throughput.
- Transaction completion rate.
- Incident or alert counts.

Account for differences in traffic, user cohorts, timing, and configuration. Canary deployments supply operational evidence but do not replace pre-release testing.

### 14.4. Storing Baselines

Baselines require versioned management:

- Build/commit/tag.
- Test suite and test data versions.
- Environment/configuration snapshot.
- Tool/workload version.
- Raw results and reports.
- Known defects, blocked tests, and limitations.
- Confirming owner and creation date.

Do not overwrite old baselines when creating new ones. Retaining history helps teams understand trends and investigate when past decisions need review.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating previous version as absolute truth | Old defects stay accepted | Cross-check with current requirements and oracles |
| Picking immediate prior build without verification | Baseline may be unstable or buggy | Pick suitable last known good/pre-change and document status |
| Comparing across different environments | Misattributes hardware effects to code | Control or explicitly note environmental variables |
| Looking only at p95 or average | Misses error rate, throughput, and tails | Inspect multiple metrics and distributions |
| Editing expected to match baseline | Misses requirement changes or defects | Verify test basis before updating |
| Lumping intentional deltas with regressions | Files false defects or misses real bugs | Classify by decisions and requirements |
| Byte-by-byte comparison on random fields | Triggers false failures | Apply controlled normalization |
| Ignoring blocked/not-run tests | Overstates coverage | Report status separately with risks |
| Measuring only once | Draws conclusions from noise | Run multiple trials; inspect distribution and variance |
| Blaming one change when many variables changed | Unfounded causal claims | Isolate variables and use supplementary evidence |

## 16. Practice Exercises

### Exercise 1 – Selecting a Baseline

The team has three builds: 4.1.0 is a stable release; 4.1.1 is a hotfix with incomplete testing; 4.2.0 is under evaluation. Which baseline should be chosen and what should be noted?

**Hint:** 4.1.0 is suitable as last known good and previous release; 4.1.1 can additionally help isolate intermediate steps if specifically needed. Document build, known defects, test basis, environment, and selection rationale.

### Exercise 2 – Relative vs. Absolute

p95 dropped from 3.0 s to 2.5 s; requirement is p95 no more than 2 s. What is the conclusion?

**Answer:** Roughly 16.7% relative improvement, yet still fails the 2 s absolute threshold. Further optimization or an appropriate risk decision is needed.

### Exercise 3 – Is the Comparison Fair?

Baseline ran on 2 instances with a small dataset; current ran on 4 instances with a large dataset. Current p95 is lower. Can you conclude the new code is faster?

**Answer:** Not yet. Infrastructure and data differ; control or design isolated experiments to analyze impact. Document limitations and avoid attributing gains to code.

### Exercise 4 – Flawed Baseline

Both versions allow Customer A to view Customer B's tickets. The existing suite passes on both. What does this prove?

**Answer:** It only proves the current suite found no difference between the two versions. It does not prove access control is right; check security requirements and add tests using two independent accounts.

### Exercise 5 – Classifying Deltas

Old API returned 200 for invalid input; new API returns 422 per updated contract. Is this a regression?

**Answer:** Not necessarily. If the new contract was approved and relevant clients updated, this may be an intentional change. Check compatibility and consumer impact.

### Exercise 6 – Interpreting Performance Results

Throughput increased 20%, yet error rate rose from 0.1% to 1.2%. Can this be called an improvement?

**Answer:** Not enough to conclude overall improvement. Check error rate thresholds, types of failed requests, latency, correctness, and workload. Higher throughput could stem from rejecting more transactions quickly.

### Exercise 7 – Handling Flaky Tests

A test passes on baseline, fails on current, yet re-running current three times yields pass/fail/pass. What is the next step?

**Hint:** Do not immediately conclude regression. Collect logs, environment, data, timing, and dependency info; investigate flakiness or race conditions; run under controlled conditions and classify once sufficient evidence exists.

### Exercise 8 – Writing a Bounded Conclusion

Current shows better p95, yet performance tests used different infrastructure and one security test was blocked. Write two honest concluding sentences.

**Hint:** State that lower p95 was observed under current's configuration, though improvements cannot be attributed to code due to differing infrastructure. Because the security test was blocked, that risk lacks evidence and must be addressed before release or explicitly accepted by an owner.

## 17. Checklist for Comparing Results with a Previous Version

- [ ] Comparison goal is defined: regression, performance, reliability, or other.
- [ ] Baseline has clear build/version, status, and selection rationale.
- [ ] Test basis and requirement versions are recorded per run.
- [ ] Same test cases or suite differences are clearly described.
- [ ] Expected results still have valid, independent oracles.
- [ ] Environment, configuration, dependencies, and tools are controlled/recorded.
- [ ] Dataset, initial state, cache, and workload are equivalent where needed.
- [ ] Measurement method, warm-up, duration, and run count are defined.
- [ ] Metrics are viewed together: latency, throughput, error rate, resources, and correctness.
- [ ] Deltas are classified into regression, fix, intentional change, flaky, or inconclusive.
- [ ] Relative comparisons are paired with absolute thresholds.
- [ ] Baseline defects, test gaps, and known limitations are documented.
- [ ] Blocked/not-run tests are not counted as passes.
- [ ] Conclusions do not assign causation without evidence.
- [ ] Reports state limitations and residual risks.
- [ ] New baselines are versioned without overwriting prior history.

## 18. Key Takeaways

**Comparing against a previous version detects change, yet does not establish absolute quality on its own.** A baseline is a reference point; expected results, current requirements, and risks are what judge whether behavior is right.

A reliable comparison requires a justified baseline, clear test basis, equivalent environment/data/methodology, reproducible results, and classified deltas. For metrics, inspect distributions and multiple indicators; for functions, check outputs and states against oracles; for security and coverage, examine scope and evidence quality.

The most important limitation is that **two matching versions do not prove both are right; improving one metric does not prove the whole system improved; and a difference does not reveal its cause on its own**. Report what was observed, what remains inconclusive, and what risks stay open to support evidence-based release decisions.
