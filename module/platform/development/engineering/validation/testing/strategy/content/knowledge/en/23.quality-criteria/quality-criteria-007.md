# Quality Criteria: Distinguishing Unmet Criteria from Missing Evaluation Data

## 1. Why Must These Two States Be Distinguished?

When evaluating product quality, teams routinely compare test results, operational metrics, or acceptance evidence against agreed criteria. A criterion may be met, unmet, or inconclusive because evaluation data is missing or insufficient. Merging the latter two cases into a single state makes reports misleading and leads to flawed decisions.

**Unmet criterion** means valid evidence matching the evaluation scope exists and shows the result violates defined thresholds or conditions. **Missing evaluation data** means sufficiently reliable evidence does not yet exist to conclude whether the criterion is met or unmet. This is a gap in evaluation capability, not proof that the product violated the criterion.

For example, a performance criterion requires p95 not to exceed 500 ms:

- A valid measurement with sufficient samples and representative workload yields p95 of 720 ms: the criterion is unmet.
- The dashboard failed to collect latency during the run: evaluation data is missing.
- Only three requests ran when the plan requires a representative workload: data is insufficient to conclude.
- Stale figures from a previous version cannot represent the build under evaluation: data is no longer applicable.

In **VALIDATION_TESTING_STRATEGY**, accurately distinguishing these two states prevents claiming pass when evidence is absent, blaming the product when measurements are invalid, and clarifies which gaps must be resolved before making quality decisions.

## 2. Definitions and Boundaries of Evaluation States

### 2.1. Unmet Criterion

A criterion is marked unmet when:

- The criterion and threshold were defined beforehand or approved.
- Evidence comes from an appropriate source matching the version and scope.
- Collection and calculation methods are valid.
- Data is sufficient in volume, coverage, and representativeness per plan.
- Observed results violate the pass condition.

Example: a requirement states zero unresolved critical defects at release time. The defect list is fully synchronized with clear statuses and severities; one Critical defect remains unresolved. This criterion is unmet.

### 2.2. Missing Evaluation Data

This state applies when the team cannot draw a conclusion because part or all of the required evidence is absent, such as:

- The evaluation activity has not run yet.
- Measurement systems or collection tools failed.
- Data was not saved or is inaccessible.
- Samples, cases, or observation windows are missing.
- Which version or environment the data belongs to cannot be identified.
- The data source is unreliable or the measurement method is unverified.

Missing data proves neither that the product is good nor bad. It indicates that a decision on the criterion currently lacks sufficient basis.

### 2.3. Statuses That Should Be Separated

A clear evaluation system can use the following statuses:

| Status | Meaning | Can Conclude on Criterion? |
|---|---|---|
| Met | Valid evidence shows the pass condition is satisfied | Yes |
| Not met | Valid evidence shows the pass condition is violated | Yes |
| Not assessed | Not yet executed or required data not yet collected | No |
| Insufficient evidence | Data exists but lacks sample size, scope, or quality to conclude | No |
| Blocked | Cannot evaluate due to unready dependencies, permissions, or environment | No |
| Not applicable | Criterion is outside defined scope with approved rationale | Not required to apply |
| Stale | Data exists but no longer represents the target version or point in time | No |

Some statuses can be grouped in management tools if process permits, yet reports must still distinguish root causes. Specifically, never automatically convert Not assessed, Insufficient evidence, or Blocked into Met.

### 2.4. Unmet Criteria Differ from Failed Evaluation Activities

A test run may fail due to the test harness, environment, or misprepared data. That does not automatically prove the product quality criterion is unmet.

Distinguish between:

- **Test failed:** a test case failed an assertion.
- **Evaluation failed:** the evaluation activity did not complete properly or failed to produce valid evidence.
- **Criterion not met:** valid evidence shows the product violates the criterion.

If a test fails because the API returns wrong business results in a ready environment, that can be evidence of an unmet criterion. If a test fails because the database did not start, that may be an environment error and the functional criterion remains unassessed.

## 3. Defining Criteria Before Collecting Data

### 3.1. Criteria Need Clear Pass Conditions

A criterion can be structured with:

- **Attribute:** what needs to be evaluated?
- **Scope:** which component, journey, version, or user group?
- **Method:** how is it measured or verified?
- **Threshold / condition:** what result counts as passing?
- **Evidence source:** where does the data come from?
- **Evaluation window:** what point in time or duration?
- **Exceptions:** which cases are excluded and why?

Example:

> For the scheduling API in the staging environment of release R42, p95 latency must not exceed 500 ms when running a 100 requests/second workload for 15 minutes after warm-up. Metrics are taken from time-synchronized collectors and tagged with build ID.

This description is clearer than "API must be fast" because it specifies scope, measurement method, load, and threshold.

### 3.2. Define Rules for Sufficient Data

Before running evaluations, define what counts as sufficient evidence:

- Minimum sample size or required observation window.
- Journeys, roles, devices, or data groups that must be covered.
- Acceptable environments and configurations.
- Freshness of data.
- Data sources and integrity verification methods.
- Conditions requiring a measurement to be discarded.

Do not set data quality thresholds after seeing results just to turn an unmet criterion into met. If methods or thresholds need changing, record rationale, approver, and impact on comparability.

### 3.3. Distinguish Product Thresholds from Evidence Thresholds

These two threshold types answer different questions:

| Threshold Type | Question | Example |
|---|---|---|
| Product quality threshold | Which results are acceptable? | p95 latency no more than 500 ms |
| Evidence sufficiency threshold | Which data is needed to conclude? | At least 10,000 valid requests under the defined workload |

If p95 is 700 ms over 20,000 valid requests, the product criterion is not met. If p95 is 400 ms over only 12 requests because load failed to generate properly, evidence is insufficient to conclude the criterion is met.

## 4. Assessing Validity and Completeness of Evidence

### 4.1. Check Source and Scope

Before comparing data against criteria, verify:

- Data comes from the right environment and version.
- Build ID, commit, or release ID matches the subject under evaluation.
- Start and end times fall within the required window.
- Components, tenants, roles, and journeys fall within defined scope.
- Collection sources are configured properly.
- No unplanned changes skewed the measurement.

For instance, latency metrics from build R41 cannot conclude criteria for R42 if R42 modified database queries or cache configuration.

### 4.2. Check Data Quality

Assess data across these dimensions:

| Dimension | Question |
|---|---|
| Completeness | Are samples, fields, events, or time intervals missing? |
| Accuracy | Do values faithfully reflect the actual events or outcomes? |
| Consistency | Do timestamps, IDs, units, and statuses match across sources? |
| Validity | Does data conform to schemas and measurement rules? |
| Representativeness | Do samples reflect the scope and workload under evaluation? |
| Freshness | Does data still fit the current version and point in time? |
| Traceability | Can source, collection method, and generating run be identified? |

A dashboard displaying a value does not suffice to prove data validity. Know which source calculates the metric, whether samples were lost, and whether filters mistakenly dropped critical request groups.

### 4.3. Distinguish No Data from Zero Value

This is a common interpretation error:

- **No records** may mean not run, lost telemetry, or wrong filters.
- **Zero value** may be a valid measurement, e.g., zero errors in a window that had requests.
- **Zero logged errors** does not mean zero errors if the system failed to collect logs or tests did not cover that behavior.
- **Zero open defects** is only meaningful when the defect database is synchronized and query scope is complete.

Do not substitute missing values with 0. Preserve null/unknown status and investigate why.

### 4.4. Partial Data May Suffice for a Narrow Conclusion

Not all missing data invalidates the entire evaluation. If a criterion can be partitioned, the team can conclude on portions with evidence and record what remains missing.

For example, compatibility testing has 10 browsers in the matrix:

- 7 browsers ran with valid data and passed.
- 1 browser has evidence violating the criterion.
- 2 browsers lack results due to missing devices.

The proper conclusion is partially not met and two portions not assessed. Neither mark the whole criterion as "missing data" nor mark the entire matrix as met.

## 5. Result Classification Flow

~~~mermaid
flowchart TD
    A["Receive evaluation data"] --> B{"Matches scope, version, and source?"}
    B -->|"No"| C["Invalid or stale data"]
    B -->|"Yes"| D{"Sufficient samples and coverage?"}
    D -->|"No"| E["Insufficient evidence"]
    D -->|"Yes"| F{"Reliable measurement method?"}
    F -->|"No"| G["Evaluation blocked or invalid"]
    F -->|"Yes"| H{"Result meets criterion?"}
    H -->|"Yes"| I["Met"]
    H -->|"No"| J["Not met"]
    C --> K["Identify data to supplement"]
    E --> K
    G --> K
~~~

Classification process:

1. Identify criterion and scope.
2. Verify data belongs to the exact subject under evaluation.
3. Verify data is complete and representative per plan.
4. Verify collection, calculation methods, and sources are valid.
5. Only when evidence is sufficiently reliable compare results against thresholds.
6. Record result, rationale, and conclusion limitations.
7. If evidence is missing, create an action to supplement data and assign an owner.

## 6. Examples of Distinguishing Statuses Across Quality Criteria

### 6.1. Performance

**Criterion:** p95 latency no more than 500 ms under defined workload.

| Evidence | Classification | Explanation |
|---|---|---|
| 20,000 valid requests, p95 = 720 ms | Not met | Measurement meets conditions and exceeds threshold |
| No metrics because collector stopped | Not assessed | No data available to compare |
| 12 requests when full workload is required | Insufficient evidence | Data exists but is not representative |
| Metrics from previous build | Stale data / out of scope | Does not prove quality of current build |
| 20,000 requests, p95 = 430 ms, but many timeout errors excluded from sample | Re-evaluate validity | Filters may artificially improve results |

### 6.2. Reliability and Error Rate

**Criterion:** request error rate does not exceed 0.5% within the defined observation window.

- 100,000 valid requests and 1.2% errors: not met.
- Zero requests or metrics completely lost: not assessed.
- Logs collected from only one of three instances: insufficient coverage.
- 0 errors across 5 requests: insufficient evidence to conclude error rate meets target.

Zero errors in a small sample does not prove zero failure probability. Consider sample size and agreed evaluation methods.

### 6.3. Security and Authorization

**Criterion:** tenant A users cannot read data belonging to tenant B.

- Test with two valid identities hits the right endpoint and receives unauthorized data: not met.
- No second tenant account available to run the test: blocked / not assessed.
- Test fails auth due to expired token: no evidence on tenant controls.
- Test runs properly yet checks only HTTP status without inspecting response body: may be insufficient evidence.

If missing test accounts is a recurring problem, fix data and permission provisioning. Never mark security criteria as met simply because unauthorized access has not been detected yet.

### 6.4. Accessibility and Compatibility

**Criterion:** signup journey must work via keyboard and screen reader on supported platforms.

- Reproducible focus trap defect on a supported browser: not met for that platform.
- Missing device or screen reader in the matrix: corresponding portion not assessed.
- Automated scanner finds zero issues without manual testing: evidence covers automated scope only, insufficient to conclude the entire criterion.

### 6.5. Data Quality

**Criterion:** every order record must reference a valid customer.

- Full dataset check detects orphan records: not met.
- Cannot access database to run check: not assessed.
- Checked only 10 of 10,000 records using a non-representative selection: insufficient evidence for the entire dataset.

## 7. Handling Missing or Insufficient Evaluation Data

### 7.1. Identify Causes of Missing Data

Classify gaps before choosing actions:

| Cause | Example | Action |
|---|---|---|
| Not executed | Test not run or evaluation session missing | Schedule execution and assign owner |
| Missing tooling | Metrics or traces not configured | Add telemetry and verify collector |
| Environment unavailable | Dependency, device, or sandbox disrupted | Restore environment or select approved alternative |
| Missing input data | Missing accounts, datasets, or required states | Prepare data and permissions |
| Missing scope | Role or platform untested | Expand evaluation matrix |
| Invalid data | Wrong timestamps, mismatched IDs, or bad filters | Fix collection pipeline and rerun |
| Stale data | Results from an old build | Re-collect on current version |
| Unclear owner | Nobody accountable for providing results | Assign owner and deadline |

### 7.2. Create Trackable Remediation Actions

A gap requires:

- Affected criterion.
- Missing data or scope.
- Reason for absence and confidence level.
- Risk of proceeding with a decision without data.
- Action required.
- Responsible person or team.
- Deadline or decision milestone.
- Evidence required to close the gap.

Example: "p95 not assessed for build R42 because collector omitted build ID tags. Observability team adds build labels, reruns 15-minute workload, and archives raw samples plus report before release review."

### 7.3. Do Not Turn Gaps into Silent Exceptions

If a mandatory criterion lacks data, do not quietly skip it or count it as met. If the organization permits risk acceptance or waivers, record:

- Which criterion is waived.
- Scope and duration of waiver.
- Rationale and residual risk.
- Mitigation measures.
- Authorized approver.
- Conditions requiring re-evaluation.

A waiver is an accountable governance decision, not an alteration of measurement outcomes.

## 8. Quality and Release Decisions When Evidence Is Missing

### 8.1. Unmet Criteria and Unassessed Criteria Lead to Different Decisions

| Status | Quality Interpretation | Handling Direction |
|---|---|---|
| Met | Evidence satisfies threshold | May record met within evaluated scope |
| Not met | Evidence violates threshold | Remediate, re-evaluate, or handle via approved exception process |
| Not assessed | No data available | Collect evidence before concluding |
| Insufficient evidence | Data lacks reliability or coverage | Add samples, scope, or improve method |
| Blocked | Dependencies prevent evaluation | Clear blocker and re-evaluate |
| Not applicable | Out of scope with approved rationale | Save basis and approver |

### 8.2. No Data Does Not Mean Pass

A report with many "not assessed" criteria cannot be interpreted as high quality merely because no failures were logged. Missing evidence lowers decision confidence.

Conversely, do not automatically log every data gap as a product defect. For example, a downed collector is an observability or environment issue; it leaves the criterion unassessed, even though observability itself may be a separate quality criterion.

### 8.3. Distinguish Product Risk from Unknown Risk

- **Proven product risk:** evidence exists of behavior violating criteria.
- **Unknown risk:** missing evidence to determine whether behavior meets criteria.
- **Evaluation process risk:** system cannot generate or retain required evidence.

All three require management, yet should not share one label. Unknown risk can be critical to release decisions, especially for security, data, safety, or mandatory criteria.

### 8.4. Report Conclusions Scoped to Coverage

If only part of a criterion was evaluated, state:

- Evaluated scope and results.
- Unevaluated scope.
- Data quality and limitations.
- Proven unmet criteria.
- Gaps requiring action.
- Residual risks and authorized person's decision.

Avoid an overall "PASS" label if mandatory criteria remain unassessed without an explicit exception decision.

## 9. Managing Statuses in Dashboards and Reports

### 9.1. Design Non-Misleading Dashboards

Dashboards should clearly separate:

- Met criteria count.
- Not met criteria count.
- Not assessed criteria count.
- Insufficient evidence criteria count.
- Blocked criteria count.
- Not applicable criteria count.

Do not include unassessed statuses in pass-rate denominators without publishing the formula. For instance, if 8 criteria are met, 1 is not met, and 3 are not assessed, the report must display all three groups. The pass rate over 9 assessed criteria is 8/9, yet this figure cannot claim all 12 criteria passed.

### 9.2. Record Denominator and Scope

When presenting percentages, explicitly state:

- Total criteria in scope.
- Criteria validly assessed.
- Met and not met criteria counts.
- Unassessed or not applicable criteria counts.
- Handling of partial or multi-threshold criteria.

If criteria are weighted, publish weights and rationale. Never use weights to obscure an unmet mandatory criterion.

### 9.3. Controlled Status Updates

Every status change should store:

- Previous and new status.
- New evidence or data.
- Updater and timestamp.
- Reason for status change.
- Criterion version and evaluation method.

For example, moving from Insufficient evidence to Not met is only valid when sufficiently reliable new data violates the threshold. Moving from Not assessed to Met requires valid evidence—not merely closing a blocker ticket.

## 10. Comprehensive Example: Pre-Release Quality Gate

Suppose a release must satisfy these criteria:

| Criterion | Pass Condition | Observed Result | Status |
|---|---|---|---|
| Unit suite | All mandatory tests pass | 1 business test failed due to fee calculation bug | Not met |
| API error rate | No more than 0.5% | 0.2% on sufficient workload sample | Met |
| p95 latency | No more than 500 ms | Collector missing data for this build | Not assessed |
| Tenant isolation | Cannot read other tenant's data | Valid test reproduced unauthorized access | Not met |
| Accessibility | Mandatory journeys usable via keyboard | Only automated check run; manual keyboard check missing | Insufficient evidence |
| Dependency scan | Zero unresolved Critical vulnerabilities | Scan complete, zero Critical | Met |

Release readiness cannot be concluded simply because three criteria passed. Two criteria are not met and two lack sufficient evidence. The team must:

1. Fix the fee calculation and authorization defects, then rerun regression tests.
2. Restore the collector and rerun the performance workload on the exact build.
3. Complete manual keyboard checks per the accessibility matrix.
4. Update the quality gate with fresh evidence and statuses.
5. Make the release decision per mandatory policies and defined authority.

If a decision is made to accept a residual risk, that decision must specify scope, expiration, and mitigation measures. Reports must still preserve actual evidence statuses.

## 11. Quality Criterion Record Template

~~~text
Criterion ID / Name:
Quality Attribute:
Scope and Version:
Pass Condition:
Evaluation Method:
Evidence Sufficiency Threshold:
Data Source:
Evaluation Window:

Collected Data:
- Sample Size:
- Covered Scope:
- Timestamp:
- Build / Environment:
- Validity and Limitations:

Comparison Against Pass Condition:
Status: Met / Not met / Not assessed / Insufficient evidence / Blocked / N/A / Stale
Classification Rationale:
Evidence / Links:

Remaining Gaps:
Next Action:
Owner:
Due Date:
Approver / Exception (if any):
Re-evaluation Date:
~~~

## 12. Checklist for Distinguishing Unmet Criteria from Missing Evaluation Data

- [ ] Criteria have clear pass conditions, scope, and methods.
- [ ] Product quality thresholds are separated from evidence sufficiency thresholds.
- [ ] Data matches version, environment, and evaluation window.
- [ ] Sources, schemas, units, and formulas have been verified.
- [ ] Sample sizes and coverage meet the plan.
- [ ] Missing data is not replaced with 0 or defaulted to pass.
- [ ] Threshold violations with valid evidence are marked Not met.
- [ ] Missing data, missing samples, or missing scope are marked with the proper unassessed status.
- [ ] Test failures caused by environment are separated from product defects.
- [ ] Assessed and unassessed portions are reported separately.
- [ ] Every gap has a cause, owner, action, and deadline.
- [ ] Mandatory criteria lacking evidence are not silently skipped.
- [ ] Exceptions or risk acceptances have clear authority, scope, and deadlines.
- [ ] Dashboards publish denominators and rate calculation formulas.
- [ ] Every status change has evidence and an audit trail.

Distinguishing unmet criteria from missing evaluation data ensures reports reflect what is known versus unknown. When criteria, evidence thresholds, data sources, and statuses are clearly defined, teams make transparent quality decisions, focus on the right remediation actions, and avoid both pitfalls: claiming pass without basis or blaming the product when the evaluation itself was invalid.
