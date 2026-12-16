# Explaining Failed or Inconclusive Tests

A reliability test can end with a failed result, or it can lack sufficient evidence to draw a conclusion. These two states must be distinguished clearly. **Fail** means a valid test observed behavior violating a defined criterion. **Inconclusive** means the data, execution conditions, or observation scope were not reliable enough to determine whether the system passed or failed. Conflating the two distorts reports, masks risks, or leads teams to make decisions based on incomplete data.

In reliability testing, conclusions typically concern SLIs/SLOs, soak duration, dependency failures, overload, failover, data consistency, and recovery per RTO/RPO. Reports must state clearly which criteria were tested, what actually occurred, which evidence supports the conclusion, and what limitations remain. Test status does not replace describing the impact on users or data.

## 1. Distinguishing Failed from Inconclusive

The two outcomes carry different meanings:

| Result | Meaning | Example |
| --- | --- | --- |
| PASS | Valid test, sufficient evidence, and all mandatory criteria met | Failover completes within target; transactions and data verified |
| FAIL | Valid test with credible evidence showing at least one mandatory criterion violated | Measured RTO exceeds target; failed requests exceed defined threshold |
| INCONCLUSIVE | Cannot determine pass/fail due to insufficient evidence or test conditions | Collector dropped data during transition; recovery timestamp cannot be determined |
| BLOCKED / NOT RUN | Test did not start or could not continue under defined conditions | Environment unready; test dependency cannot produce the planned fault |

Do not label a test inconclusive simply because the result is bad or hard to explain. If valid evidence shows a criterion was violated, the result is fail even if the root cause is not yet identified. Conversely, missing logs or traces do not automatically prove the system failed; without a way to confirm actual behavior, the outcome may be inconclusive.

A test can also have mixed results. For example, failover meets RTO while data misses RPO; or the service recovers on time while the success-rate SLI misses target. Reports must record each criterion individually and derive the overall conclusion according to predefined rules. If any mandatory criterion fails, the overall conclusion is fail, while noting the remaining criteria.

## 2. Starting from Criteria and Test Conditions

Before running, define pass criteria in a measurable, re-verifiable way. A good criterion specifies:

- Subject of measurement: requests, business operations, instances, dependencies, data, or the entire service.
- Metric: success rate, latency, errors, backlog, replication lag, RTO, or RPO.
- Sample scope: which requests count, permitted exclusions, and retry handling.
- Threshold: maximum/minimum value or state condition.
- Measurement window: duration, sample count, or cycles to cover.
- Execution conditions: version, configuration, load, environment, and dependency state.
- Evidence sources: metrics, logs, traces, orchestration events, data reconciliation, or end-to-end probes.

For example, “the service must be fast” is too vague to conclude anything. A measurable criterion is: at least 99.9% of valid operations complete on time within the selected window, p95 does not exceed the specified threshold, and zero confirmed transactions are lost. Actual thresholds must come from agreed SLOs or requirements, never adjusted after viewing results to rationalize a run.

For long-running tests, specify representative load, duration, resource cycles to observe, and repetition counts. For fault injection, specify fault type, target, intensity, start/end times, and stop conditions. For recovery, define the RTO/RPO start point and data consistency confirmation criteria.

## 3. When to Conclude FAIL

A fail conclusion applies when the test ran under valid conditions and evidence demonstrates that one or more criteria were violated. Common cases:

- Request or operation success rate falls below the defined threshold.
- p95/p99 exceeds limits during the required measurement window.
- Timeouts, dependency errors, or retries exceed bounds and disrupt business flows.
- Circuit breaker fails to open when thresholds are crossed or half-open permits excessive probes.
- Failover fails to complete within the target duration.
- System loses confirmed data, creates duplicate transactions, or violates business invariants.
- Measured RTO or RPO exceeds targets.
- Shutdown drops requests/messages or fails to exit within the defined grace period.
- Faulty configuration is partially applied and pushes the service out of a safe state.

Example: the service's RTO target is at most 30 minutes. During a valid drill, the incident is confirmed at 10:00 and end-to-end business flows only pass verification at 10:38. If start/end milestones are properly defined and timestamps are trustworthy, a 38-minute RTO is evidence of fail. Not yet knowing which step caused the delay does not change that conclusion; root cause can be investigated afterward.

When a criterion fails, verify that the measurement matches the definition, but never delete an adverse result simply because it missed expectations. Once data confirms a violation, preserve the fail outcome and add root-cause analysis, impact assessment, and follow-up actions.

## 4. When to Conclude INCONCLUSIVE

Inconclusive applies when a reliable conclusion cannot be reached because part of the evidence or test conditions failed to meet requirements. Examples:

- Metric collector lost data right inside the window needed to compute error rates.
- Clocks across client, gateway, and application drifted enough to obscure event order or recovery timing.
- Traces were sampled without independent metrics or logs to verify request counts.
- Load generator failed to generate sufficient load or saturated before the system under test.
- Unplanned environment changes occurred, making it impossible to tell which configuration produced the result.
- Fault injector failed to confirm the fault applied to the right target for the right duration.
- Restore exercise lacked a catalog or key, preventing data verification from completing.
- No reliable timestamp milestone exists to measure RTO/RPO.
- Test harness stopped before the window ended or failed to cover mandatory cycles.
- Sample size fell below the predefined minimum needed to evaluate rates or quantiles.

Inconclusive does not mean the system passed. Nor does it necessarily mean the system failed. The report must state which questions remain unanswered, why evidence is missing, what can still be concluded, and what is needed for a reliable outcome.

Example: during a failover test, server-side metrics show low error rates, yet the client load generator lost connectivity and dropped results for 90 seconds. Without an independent source confirming whether users received responses, server metrics cannot be used to declare the end-to-end SLI passed. The user SLI result is inconclusive; server-side metrics with intact data may be reported separately.

## 5. Distinguishing System Failures from Test Harness Failures

Not every failure during a run is a product defect. Nor should failures automatically be blamed on the test harness and excluded from the report. Determine which component failed and whether test conditions remained valid.

| Observation | Investigation Question | Potentially Appropriate Classification |
| --- | --- | --- |
| Load generator stops sending requests | Did the generator exhaust CPU/network or did the service reject connections? | Inconclusive if planned load was not achieved; fail if the service caused errors per criteria |
| Collector receives no metrics | Did the app stop emitting metrics or did the telemetry pipeline fail? | Inconclusive for missing metrics if no alternative source exists |
| Fault injector loses heartbeat | Is the fault condition still active; did the watchdog remove it? | Fail if safety mechanisms failed to remove per criteria; inconclusive if impact cannot be determined |
| Environment received unplanned deployment | Which version and config ran during the measurement window? | Inconclusive if data cannot be separated by version |
| Test dependency unready from the start | Was the test designed to exercise that outage? | Blocked if precondition failed; fail if dependency resilience is the test subject |
| Logs missing on one instance | Do other metrics or traces confirm the outcome? | Inconclusive for the unverifiable part; separate conclusions may hold where evidence suffices |

It is essential to determine the impact scope of measurement errors. If only one log field is missing while metrics and transaction data still fully confirm criteria, the test may remain conclusive. If the exact data needed to calculate an SLI is missing, the conclusion for that SLI must be inconclusive.

## 6. Checking Evidence Completeness and Reliability

Before concluding, audit the evidence set across these dimensions:

1. **Coverage:** does it span all required components, regions, request types, and time intervals?
2. **Continuity:** are there telemetry gaps, dropped logs, collector restarts, or dropped events?
3. **Consistency:** can timestamps, timezones, versions, experiment IDs, and request/operation IDs be reconciled?
4. **Independence:** is there a secondary source confirming critical events like client timeouts, failover, or data commits?
5. **Integrity:** are checksums, manifests, record counts, and event sequences valid?
6. **Representativeness:** do load, data, configuration, and environment reflect planned conditions?
7. **Reproducibility:** can someone else understand how the fault was injected, how the test ran, and how metrics were computed from stored evidence?

Do not use sampled trace counts as the full denominator for an SLI. Traces help investigate individual requests; counter metrics or event records designed for complete counting are appropriate for rate calculations only if their pipeline is verified. If metrics and logs both depend on a single broken collector, they are not two independent sources.

For RTO/RPO, preserve incident start milestones, restore start times, latest consistent data points, and when business flows met criteria. For failover, preserve detection, failover start, traffic shifting to backup regions, and end-to-end results. For consistency, preserve reconciliation queries, transaction counts, business invariants, and post-recovery check outputs.

## 7. Reporting Outcomes Criterion by Criterion

An overall conclusion should not obscure passing or undetermined parts. A matrix helps:

| Criterion | Target | Measured Result | Evidence | Status |
| --- | --- | --- | --- | --- |
| Operation success rate | Per selected SLO | Measured value | Client metrics and operation outcomes | PASS/FAIL/INCONCLUSIVE |
| p95 latency | Defined threshold | Measured value | Histograms and timestamps | PASS/FAIL/INCONCLUSIVE |
| Failover | Complete within RTO | Measured duration | Orchestration events and end-to-end probes | PASS/FAIL/INCONCLUSIVE |
| Data integrity | Zero loss/duplication outside rules | Reconciliation outcome | Queries, checksums, and business invariants | PASS/FAIL/INCONCLUSIVE |
| RPO | Within target | Measured data-loss window | Consistent recovery point | PASS/FAIL/INCONCLUSIVE |
| RTO | Within target | Time to service serving | Timeline and end-to-end transactions | PASS/FAIL/INCONCLUSIVE |

If a criterion does not apply, record N/A with an agreed justification. Do not leave cells blank, as readers cannot tell whether a criterion was skipped, unexecuted, or missing data.

The overall conclusion should follow predefined rules. For example:

- **PASS:** all mandatory criteria pass with sufficient evidence.
- **FAIL:** at least one mandatory criterion fails in a valid test.
- **INCONCLUSIVE:** no violations confirmed, yet one or more mandatory criteria cannot be evaluated due to missing evidence or conditions.
- **BLOCKED/NOT RUN:** test was not executed completely due to preconditions or operational constraints.

If one criterion clearly failed while another is inconclusive, the overall result remains fail while noting the undetermined criteria. If no criterion failed yet one mandatory criterion is inconclusive, you cannot conclude pass.

## 8. Examples of Outcome Classification in Reliability Testing

### Example A: SLO Violated with Complete Data

Target timely operation success rate is at least 99.9%. The client records all 100,000 valid operations, with 99,700 succeeding on time. IDs reconcile across gateway and application; the collector has zero gaps. Measured rate is 99.7%, below target. This is FAIL, even if some backend operations finished after the deadline.

### Example B: Insufficient Client Data During Failover

Gateway and servers record requests, yet the client agent restarted and lost counters during region switchover. No independent log or transaction data suffices to determine failed user operations. Components may have recovered, but end-to-end SLI cannot be computed. The SLI criterion result is INCONCLUSIVE. The report must note the data-loss window and add instrumentation or rerun with reliable measurement.

### Example C: RTO Exceeds Target with Root Cause Still Unknown

Service RTO target is 30 minutes. Complete timelines and end-to-end probes show the service only met criteria after 42 minutes. This is FAIL. Whether the delay came from permission wait, database restore, or backlog processing may remain unknown, but lacking root-cause analysis does not alter the RTO measurement.

### Example D: Unable to Create Test Condition

A scenario requires severing a dependency connection in an isolated environment, yet the test account lacks permissions on the target and the injector cannot apply the fault. If the test objective is evaluating post-fault response, the test never genuinely began and the result is BLOCKED. If the objective includes verifying permissions and injector mechanics, permission failure can be a FAIL against that criterion. Classify according to predefined objectives.

### Example E: Restore Job Succeeds with Incorrect Data

Full and incremental restores apply with zero tooling errors, yet reconciliation detects missing confirmed transactions. If data verification is a mandatory criterion and reconciliation evidence is trustworthy, the restore test is FAIL. A “restore completed” status only describes the job; it does not prove data restored accurately.

## 9. Next Actions per Outcome

### When FAIL

- Preserve original data and evidence from the run.
- Record the violated criterion, gap from target, and impact scope.
- Analyze the timeline, involved components, and trigger conditions.
- Separate proven causes from hypotheses needing testing; never mix the two.
- Create remediation actions with owners, priorities, and verification methods.
- Rerun after changes under equivalent conditions to confirm criteria pass.

Do not delete or overwrite a fail result with a subsequent passing rerun. Reports must retain history showing what broke and which change improved the system.

### When INCONCLUSIVE

- State which criterion could not be evaluated and which time window or data was missing.
- Identify why evidence was lacking: instrumentation, collector, clocks, generator, environment, or process.
- Specify what can still be concluded from independent sources.
- Add instrumentation, execution conditions, or evidence capture mechanisms.
- Rerun the affected portion or full test if valid isolation is impossible.

Do not automatically flip inconclusive to pass when no errors are found. Missing evidence is a real limitation that must be addressed.

### When BLOCKED or NOT RUN

- Record unmet preconditions or why the test could not start.
- Identify conditions needed to execute: permissions, environment, data, targets, configuration, or scheduling.
- Do not use blocked results to assess system capability.
- Reschedule once conditions are ready while preserving objective scope.

## 10. Structure of an Auditable Report

A results report should contain:

1. **Objective and scope:** service, workflows, risks, and mandatory criteria.
2. **Execution conditions:** environment, versions, configuration, load, data, and dependencies.
3. **Methodology:** load/fault generation method, durations, measurement windows, and metric formulas.
4. **Results:** overall status and per-criterion status.
5. **Timeline:** key milestones such as fault start, detection, failover, restore, and recovery.
6. **Evidence:** links or identifiers for metrics, logs, traces, probes, manifests, and reconciliation outputs.
7. **Limitations:** data gaps, assumptions, environment deviations, and untested scope.
8. **Interpretation:** impact level, confirmed causes, hypotheses, and residual risk.
9. **Next actions:** remediation, added instrumentation, reruns, or risk acceptance per process.

Each run should have a unique Run ID. Record application version, config revision, test script/version, generator, UTC timestamps, Experiment ID, and correlation IDs. These details separate runs and prevent cross-contaminating evidence.

## 11. Common Reporting Mistakes

- Calling inconclusive a pass because dashboards showed no errors.
- Labeling every test harness error a product fail without scoping.
- Calling a fail inconclusive merely because root cause is not yet known.
- Using server metrics to assert client experience when client telemetry was lost.
- Using sampled traces as the denominator for success rate.
- Evaluating RTO when processes or restore jobs start instead of when the service serves traffic.
- Failing to distinguish mandatory, optional, and non-applicable criteria.
- Reporting only an overall status, hiding failed criteria or missing evidence.
- Changing thresholds after viewing data without recording rationale and criteria version.
- Rerunning and overwriting old results, erasing failure history.
- Omitting timestamps, configs, load, and input data, making runs irreproducible.

## 12. Pre-Release Conclusion Checklist

- [ ] Pass criteria, thresholds, denominators, and measurement windows were defined upfront.
- [ ] Environment conditions, versions, configuration, and load matched plan.
- [ ] Test harness generated sufficient load without becoming an unaccounted bottleneck.
- [ ] Metrics, logs, traces, and reconciliation data have required coverage.
- [ ] Telemetry gaps, sampling, clock skew, and late events have been evaluated.
- [ ] Each criterion has its own result: PASS, FAIL, INCONCLUSIVE, or justified N/A.
- [ ] FAIL conclusions cite criterion-violation evidence from a valid test.
- [ ] INCONCLUSIVE conclusions state unanswered questions and missing data needed.
- [ ] RTO/RPO are computed from agreed milestones and consistent data points.
- [ ] Data, transactions, and business invariants are verified post-failover/restore.
- [ ] Report preserves prior results, Run IDs, and reproducible evidence.
- [ ] Next actions have owners and verification criteria.

A trustworthy report explains why a result is pass, fail, or inconclusive. When criteria are defined upfront, data is audited for completeness, and every conclusion ties to concrete evidence, teams can separate real system defects from test limitations and take appropriate next actions.
