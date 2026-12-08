# Defining Mandatory Evidence and Valid Measurement Conditions

In the **VALIDATION_TESTING_STRATEGY** module, a test result is only valuable when backed by sufficient evidence for others to understand what was tested, which conditions were used, and why the conclusion is trustworthy. Recording "PASS" or "passed" without specifying data, environment, measurements, and observation sources makes results hard to reproduce, hard to evaluate, and easy to interpret beyond their actual scope.

**Mandatory evidence** is the set of information and data that must be collected to prove a quality criterion has been verified in an evaluable way. **Valid measurement conditions** are the conditions ensuring that a measurement accurately reflects the attribute under evaluation, uses an appropriate method, and is reliable enough for decision making. These two factors are closely linked: abundant logs with a flawed measurement still yield an invalid conclusion; a sound measurement without retained data and context cannot be verified by others.

This lesson guides how to define required evidence before running tests, select evidence sources and formats, establish valid measurement conditions, control accuracy and representativeness, handle missing or unstable results, protect evidence integrity, and tie results to quality decisions. The goal is producing conclusions that are traceable, reproducible, and strictly bounded to what has been proven.

## 1. Understanding Evidence and Measurement Validity

### 1.1. What Is Test Evidence?

Test evidence is information collected during preparation, execution, and evaluation to support conclusions about a requirement, criterion, or quality attribute.

Evidence may include:

- Test cases, execution steps, preconditions, and data used.
- Actual results compared against expected results.
- Sanitized requests, responses, status codes, and payloads.
- Before-and-after data records.
- Logs, traces, event IDs, and correlation IDs.
- Metrics, charts, measurement outputs, and analysis reports.
- Screenshots, videos, or interaction recordings.
- Artifacts, package digests, build IDs, and environment configurations.
- Scan reports, findings, and security check results.
- Review records, decisions, and approvals.
- Information on limitations, deviations, and residual risks.

Not every case requires all types of evidence. The required evidence set depends on what must be proven and the consequences of a wrong conclusion.

### 1.2. Evidence Differs from Observations or Conclusions

Distinguish between:

- **Observation:** what actually happened, e.g., the API returned HTTP 409.
- **Evidence:** data or records enabling others to verify the observation, e.g., the saved response along with request ID, timestamp, and service version.
- **Interpretation:** meaning of the observation relative to criteria, e.g., the order state prohibits cancellation.
- **Conclusion:** decision on the criterion, e.g., the case failed because the API accepted an unauthorized cancellation request.

The statement "testing succeeded" is a conclusion, not evidence. The statement "request on order in SHIPPED state returned 409, order state remained unchanged, and record was re-queried afterward" describes a verifiable observation.

### 1.3. What Are Valid Measurement Conditions?

A measurement is valid when it genuinely measures the attribute required by the criterion, using appropriate methods and tools, under controlled or fully documented conditions.

Examples:

- If the criterion requires response time at the 95th percentile, measuring only average time is insufficient.
- If the criterion requires the system to sustain 500 requests/second, running 500 total requests does not prove that throughput.
- If the criterion requires keyboard accessibility, UI screenshots do not prove users can complete tasks.
- If the criterion requires no duplicate transactions after retries, a success response is insufficient; transaction count and final state must be checked.

Measuring the wrong attribute or under wrong conditions can produce mathematically accurate numbers that fail to answer the quality question.

### 1.4. Three Questions to Answer Before Accepting Results

1. **Has sufficient evidence been collected?** Are data, context, and observation sources available to verify the criterion?
2. **Is the measurement valid?** Are tools, methods, units, samples, and conditions appropriate?
3. **Does the conclusion stay within the evidence scope?** Are there limitations or untested factors that must be explicitly stated?

Only when all three questions are answered satisfactorily can results be used as the basis for quality decisions.

## 2. Deriving Mandatory Evidence from Quality Criteria

### 2.1. Start from Verifiable Criteria

Before designing tests, translate quality requirements into criteria specifying:

- Subject or component being evaluated.
- Attribute to verify.
- Applied conditions or load.
- Measurement or testing method.
- Acceptance threshold.
- Authoritative data source.
- Scope and exceptions.
- Evidence to retain.

For example, the criterion "API must be fast" is insufficient to define evidence. It can be made concrete as: "In the designated performance environment, under steady load of 200 requests/second for 15 minutes with the defined dataset, p95 latency of the search endpoint must not exceed 400 ms; error rate must stay below the agreed threshold; results must include load config, artifact version, and system metrics."

Numbers in the example only illustrate phrasing. Actual thresholds must be confirmed from product requirements, operational targets, or service agreements.

### 2.2. Build a Criterion – Check – Evidence Matrix

Each criterion should link to its verification method and corresponding evidence.

| Component | Question to Answer | Example |
|---|---|---|
| Criterion ID | Which criterion is being verified? | PERF-API-01 |
| Attribute | What must be measured or observed? | p95 response time |
| Conditions | In what environment and load? | 200 req/s, 15 minutes |
| Method | Measured via which tool or process? | Load test with fixed scenario |
| Threshold | What is the pass condition? | p95 does not exceed approved threshold |
| Authoritative source | Which data determines the conclusion? | Load generator and server telemetry |
| Mandatory evidence | What must be saved? | Raw results, load config, metrics, build ID |
| Reviewer | Who confirms the result? | QA / performance owner |
| Limitations | What remains untested? | Not yet measured on production topology |

This matrix prevents having test cases without knowing what evidence to save, or having metrics without knowing which criterion they prove.

### 2.3. Scale Evidence Depth by Risk

Not every criterion requires the same level of detail. Categorize by risk level:

- **Low risk:** test result, version, and primary data may suffice.
- **Medium risk:** additionally requires environment config, logs, or before/after data for reproduction.
- **High risk:** requires independent evidence or cross-checking, integrity controls, reviewer, and recorded decision.
- **Critical risk:** requires authoritative data sources, cross-verification, access controls, and approval per organizational process.

For example, checking help text may only need screenshots and a review checklist. Verifying refund amounts requires the request, original transaction, refund transaction, final state, and reconciliation from an authoritative source.

### 2.4. Specify Evidence Before Execution

Evidence must be specified in the test plan or test design before running—not improvised after a test fails. Before running, know:

- Which tool produces the evidence?
- Where is the evidence stored?
- Must raw data be collected or only summary reports?
- Who has read and approval permissions?
- How long is the retention period?
- Is there sensitive data to mask or remove?
- If the measurement source fails, how is the result classified?

If mandatory evidence cannot be collected, record it as a limitation or blocker rather than assuming the criterion passed.

## 3. Selecting Evidence Types Matching Objectives

### 3.1. Execution Evidence

Execution evidence describes how a test case was run:

- Test ID and test version.
- Preconditions and data.
- Steps or actions.
- Expected and actual results.
- Status: pass, fail, blocked, or skipped.
- Timestamp and human or system executor.

This evidence helps confirm whether a case actually ran rather than merely being marked complete in a management tool.

### 3.2. State and Data Evidence

Used when confirming side effects or business outcomes:

- Before-and-after records.
- Object identifiers.
- State and key fields.
- Counts, monetary amounts, or relationships between records.
- Generated events or transactions.
- Reconciliation results from an authoritative data source.

For example, to confirm order cancellation, prove the order state transitioned properly and no transactions or rule-violating side effects occurred. A "Canceled" UI toast alone is insufficient evidence if server-side data remains unverified.

### 3.3. Technical and System Observability Evidence

May include:

- Application and platform logs.
- Distributed traces.
- Resource and service metrics.
- Event IDs, queue offsets, or message metadata.
- Network traces or communication details.
- Deployment status and configuration.
- Crash reports or dumps per policy.

These sources help diagnose root causes and correlate events across systems. Know which sources may be sampled, delayed, dropped, or altered in format.

### 3.4. Measurement Evidence

Measurement evidence needs raw values or enough data to audit calculations:

- Response time samples.
- Successful and failed request counts.
- Throughput over time intervals.
- Latency distribution and percentiles.
- CPU, RAM, I/O, and queue depth.
- Data size and record count.
- Accuracy or margin of error of results.
- Measurement configuration, tool, and version.

Saving only a chart image or a final number may be insufficient to verify aggregation logic. For critical criteria, retain raw data or machine-readable reports alongside calculation methods.

### 3.5. Visual Evidence and Expert Evaluation

Screenshots, videos, interaction recordings, or review checklists are useful for:

- UI and user journeys.
- Accessibility.
- Content and messaging.
- Interactive behavior.
- Business workflows requiring visual inspection.

Visual evidence must be tied to version, device, browser, screen size, and tested state. A single screenshot does not prove an entire journey or usability under all conditions.

### 3.6. Approval and Decision Evidence

For criteria with exceptions or residual risks, save:

- Authorized decision maker.
- Scope and rationale for acceptance.
- Reviewed evidence.
- Mitigation measures.
- Re-review conditions or deadline.
- Links to defects, risk records, or release decisions.

Unrecorded verbal agreement may be insufficient for future traceability.

## 4. Defining Valid Measurement Conditions

### 4.1. Measure the Right Attribute

First, verify whether the measurement represents the concept under evaluation (construct validity).

Examples:

- To measure user response experience, client-side measurement may be more suitable than measuring only internal server processing time.
- To measure completed transaction rate, counting HTTP 200 is insufficient if business processing continues asynchronously.
- To measure keyboard task completion, actually complete the task via keyboard rather than inferring from DOM attributes.
- To measure service availability, a single health endpoint call does not represent availability over an entire month.

Clearly define the start point, end point, and meaning of the measurement.

### 4.2. Suitable and Verified Measurement Tools

Tools must fit the measured quantity and scope:

- Clocks or timers with sufficient resolution for the target duration.
- Load generators capable of producing target load.
- Metrics collectors with clear units and sampling intervals.
- Contrast or accessibility checkers suited to the criteria.
- Counters or authoritative data sources for transaction counts.
- Instrumentation that does not significantly alter measured behavior.

Verify tool version, configuration, limits, and calculation formulas. If a tool introduces error, sampling, or rounding, understand its effect on acceptance thresholds.

### 4.3. Accuracy, Precision, and Resolution

Three concepts to distinguish:

- **Accuracy:** closeness to the true or reference value.
- **Precision:** how close repeated measurements are to one another.
- **Resolution:** smallest change a tool can distinguish.

A timer recording only to seconds is unsuitable for evaluating a 50 ms threshold. An overloaded load generator can report high latency even when the server is not saturated. A rounded metric can mask values hovering near the threshold.

When acceptance thresholds sit close to measurement error, improve tools or methods, use an appropriate uncertainty band, or define zones requiring further evaluation.

### 4.4. Repeatability and Reproducibility

- **Repeatability:** close results when the same person, tool, and method run under nearly constant conditions.
- **Reproducibility:** results can be recreated when changing executors, devices, or environments within a defined scope.

For automated tests, save test version, data, seed, configuration, and artifacts. For performance measurements, record load model, warm-up time, measurement duration, run count, and infrastructure state.

Identical results across every run are not required. Define acceptable variance and distinguish natural variance from product or methodology defects.

### 4.5. Calibration and Verification of Measurement Tools

For measurement devices or tools with precision requirements, determine:

- Does the tool require periodic calibration?
- Are certifications or reference sources available?
- Which software versions and configurations affect results?
- Is there a pre-use check?
- When calibration expires or a tool fails, are prior results impacted?

In software testing, "calibration" can mean checking timers, synchronizing clocks, verifying load generators, cross-checking metrics against an independent source, or validating counters. Not every tool needs formal metrology certification; control rigor must match the decision resting on the measurement.

## 5. Controlling Environment Conditions and Confounding Factors

### 5.1. Record Environment Conditions

A measurement can only be interpreted when execution conditions are known. Record relevant details:

- Environment, region, and topology.
- Versions of application, services, and dependencies.
- CPU, RAM, storage, and resource limits.
- Configuration, feature flags, and caches.
- Dataset, initial state, and data size.
- Network, latency, and external dependencies.
- Number of workers, threads, or instances.
- Time, timezone, and schedule.
- Background load and other active jobs.

Not every detail needs recording if it does not affect measurement, yet any condition capable of altering results must be noted.

### 5.2. Identify Confounding Factors

A confounding factor is an out-of-target variable that can influence results, causing the team to misattribute the cause.

Examples when measuring latency:

- A backup job running simultaneously.
- Warm cache on the second run.
- Load generator sharing CPU with the application.
- An external service having fluctuating latency.
- Different network routes between runs.
- Changed dataset or differing distributions.

When confounding factors exist, isolate, control, or record them for analysis. Do not discard an unfavorable result merely because it differs from expectations; substantiate that the measurement was affected outside scope.

### 5.3. Prepare Initial State

Before measuring or running tests:

- Confirm data and states are accurate.
- Determine warm or cold cache per objective.
- Clarify whether services are warmed up.
- Check queue backlogs or background jobs.
- Confirm configuration and instance counts.
- Ensure other tests do not mutate shared data.
- Record any setup actions that may affect results.

If the criterion measures cold start, do not warm up in a way that removes the measured condition. If the goal is steady-state performance, separate warm-up from the measurement window.

### 5.4. Control Load and Sampling

For performance tests, describe:

- Virtual user count or request rate.
- Action distribution and think time.
- Ramp-up, steady state, and ramp-down.
- Warm-up duration.
- Measurement window.
- Number of iterations.
- Data distribution and expected cache hit rate.
- How error rate and timeouts are calculated.

For other measurements, also define representative samples. For instance, accessibility checks across pages must sample by component and journey patterns; data checks must cover key groups, states, and boundary values.

### 5.5. Check Completeness of Measurement Data

A measurement may be invalid if:

- Some requests are not recorded.
- Logs are sampled without information on sampling rate.
- Metrics lose data during critical intervals.
- Clocks across sources drift significantly.
- Collectors become overloaded.
- Results are truncated by timeouts or storage limits.
- Counters double-count or miss events.

Before evaluating against thresholds, confirm measurement data is complete within the required scope. If data is missing, classify the result as insufficient evidence or inconclusive.

## 6. Defining Measurements, Units, and Acceptance Thresholds

### 6.1. Define Measurements Unambiguously

Each metric needs:

- Name and purpose.
- Exact definition.
- Formula or collection method.
- Unit.
- Data source.
- Time window.
- Handling of missing or failed samples.
- Aggregation method.
- Threshold and pass condition.

For example, "error rate" must state whether the denominator is total requests, valid requests, or started transactions; whether client errors, server errors, and timeouts count; and whether retries count as new requests.

### 6.2. Choose Proper Aggregation

Do not use averages for every distribution. For latency, percentiles typically reveal tail experience:

- p50 describes the median.
- p90 or p95 describes most requests at the slower end.
- p99 helps observe tail latency.

A good average can hide a group of very slow requests. Conversely, high percentiles from too small a sample can be unstable. Record sample count and measurement window when interpreting percentiles.

For ratios, specify numerator and denominator. For sizes, specify units and conversion rules. For time, specify units, timezone if calendar time, and timer resolution.

### 6.3. Set Thresholds and Uncertainty Bands

Thresholds must be defined before running, grounded in requirements, baselines, SLAs/SLOs, or quality owner decisions.

Examples:

- p95 latency does not exceed threshold.
- Error rate is below limit.
- No security defects at levels prohibited by policy.
- Successful transaction rate meets target.
- Migration causes no data loss or corruption.
- Critical accessible journeys complete via supported methods.

If a measurement has uncertainty and results sit near the threshold, do not automatically pass via rounding. Additional samples, better tools, or pre-agreed decision zone rules may be needed.

### 6.4. Do Not Change Thresholds After Seeing Results

Changing thresholds post-measurement to turn fail into pass undermines assessment credibility. If a threshold needs adjustment because requirements or measurement conditions changed:

1. Record rationale and decision source.
2. Assess impact on prior criteria and results.
3. Obtain approval from an authorized person.
4. Update criterion version.
5. Re-run or re-evaluate evidence under the new threshold.
6. Retain history of old thresholds and change decisions.

Do not delete unfavorable result histories or alter published reports without an audit trail.

## 7. Examples of Valid Measurement Conditions by Test Type

### 7.1. Functional and API Testing

Required evidence:

- Test ID, API version, and endpoint.
- Sanitized request, response, and status code.
- Initial data and state.
- Business outcome post-operation.
- Authoritative state verification source.
- Timestamp, correlation ID, and environment.

Valid measurement conditions:

- Test calls the exact version and endpoint.
- Account has permissions matching the objective.
- Precondition data exists and is verified.
- Assertions check the exact behavior to prove.
- No dependencies are simulated outside conclusion scope.

For example, testing a refund API requires reconciling collected amount, refunded amount, requested amount, and final transaction. A 200 response alone does not prove refund accuracy.

### 7.2. Integration and E2E Testing

Required evidence:

- Participating components and versions.
- Real components, sandboxes, mocks, or stubs.
- Cross-system data and correlation IDs.
- Requests, events, and final outcome.
- Logs/traces or state at authoritative sources.
- Executed steps and branches.

Valid conditions:

- Involved services are available at the right versions.
- Contracts and configurations align.
- Data is isolated with valid relationships.
- Asynchronous states are awaited using observable conditions.
- Limitations from mocks or environments are explicitly documented.

### 7.3. Performance Testing

Required evidence:

- Build, configuration, and topology.
- Load generator tool and version.
- Load model, sample count, and run duration.
- Dataset and cache state.
- Latency distribution, throughput, and error rate.
- CPU, RAM, I/O, network, and queue metrics.
- Logs or traces when anomalies occur.

Valid conditions:

- Load generator has sufficient capacity without bottlenecking.
- Load follows the exact model.
- Warm-up and steady state are separated.
- Environment is free from uncontrolled confounding factors.
- Data is large enough and representative of the target.
- Aggregation methods and thresholds are defined beforehand.

### 7.4. Security Testing

Evidence may include:

- Approved testing scope and authorization.
- Artifact, scanner, and rule set versions.
- Scan configuration and credential scopes.
- Findings, severities, and reproduction evidence.
- Manual verification results for critical findings.
- Substantiated false positives and handling decisions.

Valid conditions:

- Checks target exact in-scope assets and versions.
- Scanners are updated and appropriately configured.
- Credentials do not exceed permitted privileges.
- No out-of-scope actions are performed.
- Findings are triaged and verified, not judged solely by alert count.

### 7.5. Accessibility Testing

Evidence may include:

- Applied standard and criterion versions.
- Pages, components, and journeys tested.
- Browser, operating system, and assistive technology.
- Keyboard or screen reader steps.
- Automated scan results and manual checks.
- Appropriate screenshots, videos, or interaction notes.

Valid conditions:

- Assistive technologies belong to the target matrix.
- Tested in realistic states and journeys.
- Automated results do not replace necessary manual evaluation.
- Content and context are inspected, not just DOM attributes.

### 7.6. Migration and Data Integrity Testing

Required evidence:

- Before-and-after schema versions.
- Dataset and record counts.
- Transformation rules.
- Before/after reconciliation results.
- Count of errored, skipped, or retried records.
- Migration logs and execution duration.
- Constraint and relationship check results.

Valid conditions:

- Dataset represents supported structures and states.
- Pre-migration baseline or snapshot exists.
- Reconciliation uses identical rules and units.
- No out-of-scope write operations occur.
- Discrepant records can be reproduced or investigated.

## 8. Evaluating Missing, Unstable, or Conflicting Results

### 8.1. Distinguishing Result Statuses

| Status | Meaning | Handling |
|---|---|---|
| Pass | Sufficient evidence satisfies the criterion under stated conditions | Record conclusion and scope |
| Fail | Valid evidence shows the criterion is unmet | Open defect, assess impact, and resolve |
| Blocked | Cannot execute due to environment, permissions, or dependencies | Record root cause and conditions needed to run |
| Inconclusive | Data exists but is insufficient to conclude | Add samples, sources, or measurements |
| Invalid measurement | Measurement method or conditions are invalid | Do not conclude from result; fix measurement and re-run |
| Skipped | Not executed by design or decision | Record rationale and residual risk |
| Accepted risk | Risk accepted by authorized person | Record decision, measures, and review deadline |

Do not lump inconclusive or invalid measurement into pass. Nor should blocked be treated as a product failure if caused by the environment, yet it must still be recorded that the criterion remains unverified.

### 8.2. Handling Flaky Tests and Natural Variance

When results fluctuate across runs:

1. Save per-run results, not just the final result.
2. Compare data, configuration, load, and environment.
3. Identify controllable sources of variance.
4. Check shared state, timing, random seeds, and execution order.
5. Assess whether the measurement has enough samples and stability.
6. Fix root causes or classify the result as inconclusive.
7. Only use retries per defined rules and retain retry history.

One pass after multiple fails does not automatically prove a criterion is met. Understand why runs differed and establish evaluation rules beforehand.

### 8.3. Handling Conflicting Measurement Data

For example, the load generator reports p95 of 500 ms while server telemetry reports p95 of 200 ms. Before picking one number:

- Verify whether both measurements share the same start/end points.
- Check units, sampling, and time windows.
- Check whether requests were dropped, retried, or queued client-side.
- Cross-check correlation IDs or traces.
- Check clock synchronization and collection lag.
- Clarify which metric is the authoritative source for the criterion.

Different numbers do not necessarily mean one is wrong. They may measure different segments of a journey. Clarify definitions before comparing.

### 8.4. Do Not Discard Outliers Arbitrarily

Some very slow or very fast samples may be real defects rather than noise. If discarding outliers:

- State the pre-defined removal rule.
- Record count of removed samples and rationale.
- Report results both with and without outliers when appropriate.
- Assess whether outliers correspond to real user-experienced risks.
- Do not change rules merely to meet a threshold.

For latency, tail events can be the most important part of user experience. Exercise caution when using averages or filtering samples.

## 9. Protecting Integrity and Traceability of Evidence

### 9.1. Link Evidence to Version and Run

Every piece of evidence needs enough identifiers to show it belongs to:

- Requirement or quality criterion.
- Test case and test suite.
- Build, commit, or artifact digest.
- Environment and configuration.
- Test run ID.
- Timestamp and timezone.
- Human or system executor.
- Collection source and tool version.

If screenshots or reports lack versions, readers may mistake evidence from an old build for the new one.

### 9.2. Ensure Evidence Is Protected Against Uncontrolled Modification

Depending on risk level, use:

- Role-restricted artifact repositories.
- Read-only storage after completion.
- Checksums or hashes to detect alterations.
- Signatures or provenance metadata.
- Audit logs for upload, edit, or delete actions.
- Approval workflows and versioning.
- Retention periods and backup policies.

Hashes help detect content changes relative to recorded values, yet do not inherently prove creator identity or measurement correctness. Combine provenance, permissions, and collection procedures.

### 9.3. Protect Sensitive Data

Evidence may contain tokens, cookies, email addresses, payment details, personal data, or trade secrets.

Ensure:

- Minimal necessary data is collected.
- Secrets are masked or stripped before storage.
- Synthetic or processed data is used per policy.
- Access permissions follow roles and need-to-know.
- Retention and deletion schedules are defined.
- Sharing permissions on reports and artifacts are checked.
- Sensitive data is never attached to public tickets or unauthorized channels.

Data masking must retain enough context for investigation. For example, stable pseudonyms can replace real names while still linking multiple records.

### 9.4. Manage Storage and Evidence Retention Periods

Retention periods depend on audit, contractual, regulatory, and investigation needs. Determine:

- Which evidence requires long-term retention.
- Which needs only short-term storage.
- Storage location and access permissions.
- Searchability by build, test run, or criterion.
- Deletion per retention policy.
- Legal holds during incidents or investigations.

Do not store all logs indefinitely if it raises security risks and costs. Nor delete mandatory evidence before decisions or audits conclude.

## 10. Organizing the Evidence Collection and Evaluation Workflow

### 10.1. Before Execution

- Define criteria and scope.
- Define measurements, units, and thresholds.
- Select tools and authoritative sources.
- Record environment, data, and state conditions.
- Specify mandatory evidence and storage locations.
- Verify tools, clocks, configuration, and access permissions.
- Identify reviewers and approvers.

### 10.2. During Execution

- Attach test run ID or correlation ID.
- Collect data per defined methods.
- Record any condition changes or incidents.
- Do not alter thresholds mid-run.
- Retain per-run results and required data.
- Protect secrets and sensitive data.
- Verify collectors or measurement tools have not failed.

### 10.3. After Execution

- Confirm measurement data is complete.
- Calculate metrics per defined formulas.
- Compare against thresholds.
- Classify as pass, fail, blocked, inconclusive, or invalid.
- Inspect anomalies and conflicts.
- Link evidence to criteria and artifacts.
- Record limitations, risks, and actions.
- Draw conclusions within the proven scope.

### 10.4. Evidence Evaluation Flow

~~~mermaid
flowchart TD
    A[Quality criterion] --> B[Define measurement and evidence]
    B --> C[Check tools and conditions]
    C --> D[Execute and collect]
    D --> E{Data complete and valid?}
    E -- No --> F[Invalid / Inconclusive / Blocked]
    F --> G[Fix conditions or re-measure]
    G --> C
    E -- Yes --> H[Analyze and compare to threshold]
    H --> I{Criterion met?}
    I -- No --> J[Fail and assess risk]
    I -- Yes --> K[Pass within evidence scope]
    J --> L[Decision and action]
    K --> L
~~~

This flow emphasizes evaluating thresholds only after confirming measurement validity. If data is incomplete, do not compute a precise-looking result and base decisions upon it.

## 11. Mandatory Evidence Record Template

### 11.1. Evidence Record Template

| Field | Content to Record |
|---|---|
| Evidence ID | Unique evidence identifier |
| Criterion ID | Verified quality criterion |
| Requirement / Risk | Related requirement or risk |
| Test ID / Run ID | Case and execution run |
| Artifact | Build, commit, package, or digest |
| Environment | Environment, region, and configuration |
| Preconditions | Initial data and state |
| Method | Execution or measurement method |
| Tool | Tool, version, and configuration |
| Measurement | Quantity, unit, formula, and measurement window |
| Threshold | Threshold and criterion version |
| Actual result | Actual output and supporting data |
| Data completeness | Completeness and missing sources if any |
| Validity assessment | Assessment of tools, samples, and conditions |
| Evidence location | Storage location and access permissions |
| Integrity | Hash, version, or audit reference if needed |
| Limitations | Limitations and assumptions |
| Verdict | Pass, fail, blocked, inconclusive, or invalid |
| Reviewer | Evaluator |
| Decision / Owner | Decision, responsible owner, and action |

### 11.2. Example Record for Latency Measurement

| Field | Illustrative Value |
|---|---|
| Criterion ID | PERF-SEARCH-01 |
| Test Run | RUN-2026-041 |
| Artifact | Recorded Build ID and digest |
| Environment | Performance staging |
| Dataset | Synthetic dataset per approved profile |
| Load model | 200 requests/second, 15 minutes steady state |
| Warm-up | 5 minutes, excluded from measurement window |
| Metric | p95 end-to-end latency |
| Unit | Millisecond |
| Threshold | 400 ms per illustrative criterion |
| Actual | 365 ms |
| Samples | Recorded count of valid requests |
| Error rate | Recorded separately per approved definition |
| Validity | Load generator had spare capacity; zero metrics data loss |
| Limitations | Infrastructure has fewer nodes than production |
| Verdict | Pass under stated staging conditions |

This example only illustrates record formatting. Production performance cannot be concluded from a single staging measurement if topology and load differ significantly.

### 11.3. Bounded Conclusion Template

A good conclusion states:

- Which criterion was evaluated.
- Which measurement and threshold were used.
- Environment and data conditions.
- Actual results.
- Measurement validity and completeness.
- Limitations and residual risks.
- Reviewer and decision.

Example:

> Criterion PERF-SEARCH-01 passed in performance staging with the recorded artifact digest, described dataset, and load model. p95 end-to-end latency is below the approved threshold; metrics data is complete within the measurement window and the load generator was not overloaded. The environment has fewer nodes than production, so results only prove performance within the staging topology. Additional checks on a more representative configuration are needed before concluding production load capacity.

## 12. Using Evidence in Quality Gates and Release Decisions

### 12.1. Gates Must Require Evidence, Not Just Status

A quality gate can require:

- Mandatory criteria have been executed.
- Evidence is stored and linked to artifacts.
- Measurements are confirmed valid.
- Thresholds were defined beforehand.
- No critical data is missing.
- Reviewers have examined results.
- Defects and residual risks are handled per authority.

A green pipeline only indicates configured automated checks succeeded. If a critical test was skipped, measurement data is missing, or tools were misconfigured, the gate should not declare the criterion verified.

### 12.2. Distinguishing Pass from Waiver

If a criterion cannot be checked in a release:

- Record blocked or skipped status.
- State reason and impact scope.
- Identify residual risk.
- Propose mitigation measures or alternative checks.
- Escalate to an authorized decision maker.
- Record expiration or re-review conditions.

An approved waiver does not turn a missing measurement into a pass. Reports must preserve exact statuses so decision makers understand what remains unproven.

### 12.3. Independent Evidence for Critical Decisions

For high-consequence attributes, consider cross-checking with independent sources:

- Compare API transaction counts with ledger or reconciliation systems.
- Compare load generator request counts with server metrics.
- Reconcile migration state against before/after record counts.
- Verify scanner findings via manual inspection.
- Match deployment digests against tested artifacts.

Cross-checking does not mean needing two tools for every measurement. Choose independent sources when error or data manipulation could alter critical decisions.

## 13. Common Mistakes

1. **Saving only PASS status:** no data or context to verify.
2. **Defining evidence after running:** necessary logs or metrics were never collected.
3. **Measuring the wrong attribute:** using averages when criteria require percentiles, or using health checks instead of business behavior.
4. **Omitting units and formulas:** teams compute the same metric name differently.
5. **Failing to control environment conditions:** results skewed by background load, cache, data, or config.
6. **Using tools with insufficient resolution:** measurement cannot distinguish results near the threshold.
7. **Failing to check measurement completeness:** sampling or telemetry loss skews conclusions.
8. **Changing thresholds after seeing results:** introduces bias and reduces objectivity.
9. **Discarding outliers arbitrarily:** hides rare yet high-impact defects.
10. **Treating retries as pass evidence:** ignores failure history and root causes of variance.
11. **Failing to protect evidence:** leaks secrets or personal data in artifacts.
12. **Failing to link evidence to artifacts:** unclear which version the results belong to.
13. **Lumping blocked or inconclusive into pass:** creates the impression that criteria are verified.
14. **Concluding beyond environment scope:** using staging results to claim all production conditions.
15. **Lacking reviewers and risk owners:** unclear who verifies measurements or decides exceptions.

## 14. Checklist for Defining Mandatory Evidence and Valid Measurement Conditions

- [ ] Each criterion has a clear ID, attribute, conditions, and threshold.
- [ ] Measurement or verification method is defined before execution.
- [ ] Authoritative data sources and mandatory evidence types are designated.
- [ ] Evidence links to test case, run ID, artifact, and environment.
- [ ] Appropriate measurement tools, versions, and configurations are recorded.
- [ ] Accuracy, precision, resolution, and error margins are considered when needed.
- [ ] Environment conditions, data, load, and initial state are controlled or explicitly stated.
- [ ] Confounding factors and measurement data completeness are assessed.
- [ ] Units, formulas, measurement windows, and aggregation methods are defined.
- [ ] Thresholds are agreed upon beforehand with grounded rationale.
- [ ] Near-threshold or uncertain results are handled per defined rules.
- [ ] Raw data or reports sufficient to audit calculations are retained when needed.
- [ ] Pass, fail, blocked, skipped, inconclusive, and invalid are separated.
- [ ] Retries, flaky results, and outliers are handled with history and rationale.
- [ ] Evidence is protected, sensitive data masked, and retained per policy.
- [ ] Reviewers, approvers, and risk owners are identified.
- [ ] Quality gates require valid evidence, not just pipeline status.
- [ ] Conclusions state proven scope and remaining limitations.

Defining mandatory evidence and valid measurement conditions turns test results into a reliable basis for quality decisions. When criteria, methods, tools, data, environments, thresholds, and evidence sources are established beforehand, the team can clearly separate what has been proven from what lacks sufficient grounding, reproduce results, and manage risks transparently.
