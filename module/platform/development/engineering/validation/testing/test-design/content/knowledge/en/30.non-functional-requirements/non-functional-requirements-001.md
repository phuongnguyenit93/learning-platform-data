# Turning Quality Requirements into Testable Conditions and Metrics

Non-functional requirements are often expressed using words such as fast, stable, secure, easy to use, or scalable. These goals are important, yet they are not clear enough to design tests. Two people may interpret "fast" in two different ways; an endpoint responding in one second may be considered good under low load but unacceptable when there are thousands of users. A "stable" system also lacks specific meaning without defining uptime, error rate, recovery behavior, and the measurement interval.

**Turning quality requirements into testable conditions** is the process of clarifying the objective, context, load, environment, metrics, acceptance thresholds, and evidence. The result must help development, testing, operations, and product owners share a common understanding of what is measured, under what conditions it is measured, and when it is considered passing.

Non-functional requirements are not always a single number. Quality can depend on multiple dimensions: response time, throughput, error rate, resources, recoverability, access control, accessibility, compatibility, or maintainability. A criterion may need to combine multiple measurements and conditions to avoid optimizing one metric while degrading user experience or introducing business risk.

This lesson explains how to turn vague quality statements into verifiable scenarios; select appropriate metrics and thresholds; define load, data, environment, and observation windows; design PASS/FAIL oracles; and manage unconfirmed assumptions. Examples throughout use a learning platform with login, course search, enrollment, assignment submission, and result viewing features.

## Learning Objectives

After this lesson, learners can:

- Distinguish functional requirements from non-functional requirements.
- Identify quality statements that cannot yet be tested directly.
- Turn goals such as fast, stable, secure, or easy to use into measurable scenarios.
- Describe trigger sources, environmental conditions, expected responses, and measures.
- Select metrics aligned with each quality attribute.
- Define units, thresholds, percentiles, measurement windows, and denominators.
- Distinguish SLI, SLO, and SLA in an operational context.
- Design acceptance criteria and evidence for each requirement.
- Distinguish performance, load, stress, endurance, recovery, and security testing.
- Identify the data, load, and configuration needed for meaningful results.
- Manage trade-offs between quality goals and document assumptions clearly.
- Trace non-functional requirements to tests, metrics, and results.

## 1. What Are Non-Functional Requirements?

Functional requirements describe what the system must do: learners can enroll in courses, instructors can grade assignments, or the system sends notifications. Non-functional requirements describe the quality, constraints, or conditions under which the system must perform those functions.

Examples:

- Functional: learners search for courses by keyword.
- Quality requirement: search results must appear quickly under defined load conditions.
- Functional: learners submit assignments.
- Quality requirement: submission data must be stored durably and be recoverable after a failure.
- Functional: users log in.
- Quality requirement: credentials must be protected and anomalous login attempts must be controlled.

### 1.1. Common Quality Attributes

| Attribute | Quality Question |
|---|---|
| Performance | How fast does the system respond under a specific load? |
| Scalability | As load increases, how does the system maintain quality? |
| Reliability | Does the system perform correctly and consistently over an extended period? |
| Availability | Can users access the function during the committed time period? |
| Recoverability | How long does it take the system to return to operation after a failure, and how much data is lost? |
| Security | How does the system prevent unauthorized access, modification, and data disclosure? |
| Usability | How accurately and conveniently can users complete tasks? |
| Accessibility | Can users with different needs and assistive technologies use the system? |
| Compatibility | Does the system work properly across supported environments, browsers, and versions? |
| Maintainability | Can changes and fault diagnosis be performed safely and effectively? |
| Data Integrity | Is data accurate, complete, and consistent across operations? |
| Observability | Can operations detect, localize, and investigate issues? |

A requirement may involve multiple attributes. For example, assignment submission must both respond quickly and ensure the file is stored durably. Do not lump everything into a generic criterion like "submission works well."

### 1.2. Non-Functional Requirements Must Still Be Verifiable

Words like "fast," "stable," "highly secure," or "user-friendly" may serve as initial goals. They are not yet acceptance criteria because they lack:

- The scope of the function or resource being measured.
- Conditions and load.
- Users or trigger sources.
- Metrics and units.
- Thresholds or expected behavior.
- Measurement interval.
- Method for collecting evidence.

If a threshold has not yet been confirmed by an owner, explicitly record it as an assumption or an open question requiring a decision. Do not invent a number and treat it as an official requirement.

## 2. Framework for Turning Quality Goals into Test Scenarios

A quality scenario can be described with six components:

1. **Trigger source:** who or what component generates the event.
2. **Stimulus:** the specific operation or load that occurs.
3. **Context:** environment, data, state, and operating conditions.
4. **Expected response:** what the system must do or what state it must maintain.
5. **Measure:** the metric used to evaluate the response.
6. **Acceptance criteria:** thresholds, measurement window, and PASS/FAIL conditions.

Template:

~~~text
NFR-ID:
Quality attribute:
Functional scope:
Trigger source:
Stimulus / load:
Context and configuration:
Expected response:
Metric and unit:
Acceptance threshold:
Measurement window / sample size:
Measurement data source:
PASS/FAIL conditions:
Assumptions / exceptions:
~~~

### 2.1. Example from a Vague Statement

Initial statement: "Course search must be fast."

Questions to clarify:

- Are we measuring the search endpoint or the total time until the user sees the results?
- Is search by keyword, filter, or both?
- How many concurrent users?
- How many courses are in the dataset and how are they distributed?
- Are we measuring average time, p95, or p99?
- Is the threshold measured from sending the request to receiving the response, or from user action to UI rendering?
- Does the environment have configuration equivalent to production?

Once decisions are confirmed, the requirement can be written as:

~~~text
NFR-PERF-01
In a staging environment with production-equivalent configuration,
with a representative dataset and 300 concurrent virtual users performing
searches according to the agreed scenario, the p95 API response time
shall not exceed threshold T approved by the product owner
over a 15-minute measurement window after the warm-up phase.
The error request rate shall not exceed threshold E.
~~~

T and E must be values determined from product needs, SLOs, or operational data. This template illustrates structure rather than prescribing universal thresholds.

### 2.2. Writing Reproducible Measurement Conditions

Two runs can only be compared meaningfully when key conditions are controlled or recorded:

- Application and dependency versions.
- Machine, container, CPU, memory, and network configuration.
- Database, cache, and broker configuration.
- Data volume and distribution.
- Number of virtual users, request rate, and behavior model.
- Warm-up duration and measurement duration.
- Cache state and background data.
- Location where the load generator runs.

If environments differ significantly, results should not be compared as if they were equivalent.

## 3. Decomposing Vague Requirements

A quality statement often contains multiple ideas. Split it into smaller requirements that can be measured and tested independently.

### 3.1. "The System Must Be Stable"

Can be decomposed into:

- Successful request rate within the measurement window.
- Number of critical errors or crashes.
- Background task completion rate.
- Rate of corrupted or lost data.
- Recovery time after a component failure.
- Number of requests affected during recovery.

### 3.2. "The System Must Be Secure"

Can be decomposed into:

- Unauthorized users cannot read resources.
- Sensitive data does not appear in logs or out-of-scope responses.
- Expired login sessions are rejected.
- Credentials are stored using the chosen protection mechanism.
- Sensitive endpoints have rate limits or abuse controls.
- Permission changes take effect within a defined timeframe.

### 3.3. "The Interface Must Be Easy to Use"

Can be decomposed into:

- Task completion rate.
- Task completion time.
- Error rate or wrong-step rate.
- Number of times assistance is needed.
- Satisfaction level according to a defined survey method.
- Ability to complete tasks using a keyboard and assistive technology.

Do not use a single metric as a proxy for the entire experience. Short task time can be achieved by skipping an important confirmation step, which increases business errors.

### 3.4. Distinguishing Goal, Metric, and Threshold

| Component | Example |
|---|---|
| Goal | Learners find a course without waiting too long |
| Metric | p95 response time of the search API |
| Condition | 300 virtual users, representative data, staging environment |
| Threshold | Maximum value confirmed by the owner |
| Window | 15 minutes after warm-up |
| Evidence | Load test report, traces, and server metrics |

The goal explains why. The metric tells what to measure. The threshold decides pass or fail. Conditions and windows ensure the measurement has context.

## 4. Choosing Performance Metrics

Performance cannot be fully described by a single average number. Choose metrics aligned with the user experience and functional risk.

### 4.1. Latency and Response Time

Latency is the time from a defined start point to a defined end point. Clarify what is being measured:

- Server processing time.
- Time from client request sent to response received.
- End-to-end time from user action to UI display of results.
- Duration of a single step in a pipeline.

Common units are milliseconds or seconds. Agree on the measurement method and clock source.

### 4.2. Mean and Percentile

An average value can hide a group of very slow requests. A percentile indicates the proportion of observations that fall below that threshold.

Examples:

- p50: half of the requests have a duration no greater than this value.
- p95: 95% of requests have a duration no greater than this value.
- p99: 99% of requests have a duration no greater than this value.

If p95 is 400 ms, that does not mean every request completes within 400 ms. The remaining tail can be much slower. For sensitive functions, examine p95, p99, and the number of timeouts.

### 4.3. Throughput

Throughput measures the amount of work completed per unit of time, for example:

- Requests per second.
- Enrollments per minute.
- Messages processed per second.
- Files processed per minute.

Distinguish accepted requests from work actually completed. An API that returns 202 quickly while a queue grows continuously does not prove the system has sufficient background processing throughput.

### 4.4. Error Rate

Error rate can be calculated as:

\[
Error\ Rate = \frac{Failed\ Requests}{Total\ Requests} \times 100\%
\]

Define which errors are counted:

- HTTP 5xx.
- Timeouts.
- Requests rejected due to overload.
- Whether business errors are treated as valid outcomes or technical errors.
- Dependency errors.

For example, an enrollment request rejected because the course is full may be a valid business outcome and should not be counted as an availability error. Conversely, a 200 response containing incorrect data can be a quality failure even though it does not appear in the HTTP error rate.

### 4.5. Saturation and Resources

Monitor resource usage:

- CPU utilization.
- Memory and garbage collection.
- Disk I/O and capacity.
- Connection pools.
- Queue depth and age of the oldest message.
- Number of active threads/workers.
- Network throughput and connection errors.

Resource metrics must be correlated with latency, throughput, and error rate. 90% CPU is not automatically a failure if the system still meets SLOs and retains adequate headroom; 40% CPU also does not guarantee health if a pool is exhausted.

## 5. Reliability and Availability Metrics

Availability describes the ability of users to access and use a function during a defined period. The definition of "available" must tie to actual behavior, not just whether a process is running.

### 5.1. Availability

A simple measurement:

\[
Availability = \frac{Available\ Time}{Total\ Time} \times 100\%
\]

In practice, define:

- Which component or function is being measured.
- Which probe or synthetic transaction represents usability.
- Which errors count as downtime.
- The measurement window.
- How planned maintenance is handled.
- Regions and user groups.

A health endpoint returning 200 does not prove learners can log in, search for courses, or submit assignments. Synthetic transactions can verify critical user flows better.

### 5.2. Reliability and Failure Rate

Reliability can be evaluated through the rate of correctly completed operations, time between failures, failure counts, and data integrity. Metrics must suit the system type and contract.

For example, for assignment submission processing jobs:

- Job completion success rate.
- Job retry rate.
- Dead-letter queue rate.
- Number of lost or duplicate submissions.
- Time from receipt to processing completion.

Do not measure only completed job counts; verify that results are accurate and not duplicated.

### 5.3. SLI, SLO, and SLA

| Concept | Meaning |
|---|---|
| SLI | Actual measured indicator of a service aspect |
| SLO | Internal target for an SLI over a defined window |
| SLA | Service commitment to customers or stakeholders, potentially with consequences when missed |

Illustrative example:

- SLI: proportion of successful search requests within a window.
- SLO: target success rate approved by the operations team.
- SLA: commitment in a service agreement with customers.

Do not treat an SLO as an SLA or vice versa. Thresholds and consequences must be approved by the owners.

### 5.4. Error Budget

If an SLO permits a certain error rate within a window, the remaining allowed error margin can be viewed as an error budget. This is a reliability management tool, not an excuse to ignore data corruption or security incidents.

Tests can verify that SLIs are calculated accurately and alerts trigger when error budget burn exceeds policy.

## 6. Resilience and Recoverability Metrics

Recoverability describes how a system continues operating or returns to operation when a component fails.

### 6.1. RTO and RPO

- **RTO (Recovery Time Objective):** the target time to restore service after an incident.
- **RPO (Recovery Point Objective):** the maximum acceptable data loss, typically expressed as a data time interval.

For example, a submission feature may require recovery within an approved RTO and no loss of submissions confirmed as saved prior to the incident within the RPO.

RTO and RPO are targets that must be confirmed by business and operations owners. Do not pick arbitrary minutes or hours as official criteria.

### 6.2. Recovery Conditions to Test

- Loss of an application instance.
- Temporary database unavailability.
- Broker stopping message acceptance.
- Worker terminated mid-processing.
- Connection loss after a dependency has received a request.
- Restore from backup.
- Region switch or failover if supported by the architecture.

Each scenario must record the pre-failure state, how the failure is triggered, recovery conditions, expected data, and timing metrics.

### 6.3. Measuring Recovery Time

Distinguish:

- Time the incident is injected.
- Time the system detects it.
- Time recovery begins.
- Time the service accepts requests again.
- Time data and side effects become consistent.

Measuring only when a process becomes healthy may stop too early. Define "recovered" according to the function users need to use.

### 6.4. Verifying Data After Recovery

For submissions, payments, or enrollments, verify:

- Data committed before the incident still exists.
- Uncommitted transactions do not leave partial state.
- Retries do not create duplicate records or duplicate charges.
- Events and projections can be resynchronized.
- The audit trail accurately reflects events.

## 7. Turning Security Requirements into Test Criteria

"Security" is a broad goal. Decompose it by asset, actor, trust boundary, attack behavior, and impact.

### 7.1. Security Scenario

A scenario can describe:

- Asset to protect.
- Actor and their permissions.
- Entry point.
- Unauthorized condition or action.
- System response.
- Evidence and acceptance criteria.

Example:

~~~text
NFR-SEC-01
Asset: learner's private submission.
Actor: learner who does not own the submission.
Stimulus: call API to download submission using a valid ID outside ownership.
Context: active login session.
Response: system denies according to access policy.
Measure/check: status and payload; no file content returned;
no sensitive data written to logs.
~~~

### 7.2. Testable Criteria

- Users can only read resources within their permission scope.
- Permissions are enforced on the server, not merely by hiding UI buttons.
- Expired sessions are rejected.
- Tokens with invalid signatures or wrong audiences are rejected.
- Sensitive data does not appear in unauthorized responses or logs.
- Credentials are stored according to the defined protection policy.
- Sensitive operations have audit records as required.
- Rate limits and temporary lockouts work according to policy.

### 7.3. Security Metrics Do Not Replace Behavioral Checks

The number of scanned vulnerabilities or alert counts is not sufficient evidence that a function is secure. Combine:

- Access control tests.
- Authentication and session tests.
- Input validation checks.
- SAST, DAST, and dependency scanning.
- Scoped penetration testing.
- Configuration and secret handling checks.

PASS criteria must tie to scope, tool version, severity level, and risk acceptance policy.

## 8. Turning Usability Requirements into Measurements

Usability cannot be fully represented by click counts or task times alone. Define the user, task, context, and expected outcome.

### 8.1. Task Scenario

Example: a learner searches for a required course and enrolls.

- Participants belong to the target user group.
- The task and information to find are described consistently.
- Device, browser, and network conditions are recorded.
- Participants perform the task without step-by-step guidance if the goal is to evaluate self-service usability.
- Observers record time, errors, and assistance requests.

### 8.2. Usable Metrics

- Task completion rate.
- Completion time.
- Unassisted completion rate.
- Number of errors or backtracking steps.
- Abandonment rate.
- Post-task satisfaction score on a defined scale.

Survey forms and scoring methods must be consistent. Do not compare average scores across two very different user groups without documenting the differences.

### 8.3. Balancing Speed and Accuracy

An interface may help users finish faster while increasing erroneous enrollments. Therefore, measure both:

- Completion time.
- Correct completion rate.
- Correction or cancellation rate.
- Clarity of information understood before confirmation.

Quality goals must reflect user outcomes, not just interaction speed.

## 9. Accessibility and Compatibility

### 9.1. Accessibility

The requirement "the interface must be accessible" needs to be tied to specific standards or criteria:

- Keyboard navigation.
- Logical focus order.
- Accessible labels and names for controls.
- Color contrast according to the selected standard.
- Error messages perceivable by assistive technology.
- Information not conveyed by color alone.
- Zoom and reflow without losing important content.
- Screen reader support for key flows.

If a project selects WCAG, state the version and conformance level required. Do not simply state "meets WCAG" without specifying the standard, page scope, and content types.

### 9.2. Browser and Device Compatibility

Specify:

- Browsers and minimum versions.
- Operating systems and devices.
- Viewport sizes.
- Fallback behavior when a feature is unsupported.
- Critical flows to run on each combination.

There is no need to test every device combination if the total count is excessive. Select based on usage, risk, and support policy; explicitly record unsupported combinations.

## 10. Scalability and Load Limits

Scalability describes how the system maintains quality as users, data, or workload grow.

### 10.1. Load Model

Define load based on realistic behavior:

- Concurrent users.
- Requests per second.
- Read/write ratio.
- Payload sizes.
- Endpoint distribution.
- Think time between actions.
- Peak load and sustained duration.
- Ramp-up rate.

"1000 users" is not clear enough without knowing how many requests they send and which operations they perform.

### 10.2. Load, Stress, Spike, and Endurance

| Test Type | Objective | Condition |
|---|---|---|
| Load test | Evaluate at expected load | Representative load over measurement window |
| Stress test | Find limits and degradation behavior | Controlled load increase beyond expected level |
| Spike test | Evaluate response to sudden load surges | Rapid increase from low baseline to peak |
| Endurance/soak test | Detect degradation over time | Sustained load over a long duration |
| Capacity test | Determine maximum capacity meeting criteria | Increase load and identify the point where criteria fail |

These test types answer different questions. Do not use a short load test result to conclude there are no memory leaks in long runs.

### 10.3. Scaling Criteria

For example, requirements may specify:

- When increasing workers from N to 2N, throughput increases toward the target level within an agreed margin of error.
- p95 latency stays within threshold at target load.
- Queue depth does not grow continuously during steady load.
- CPU and memory remain within operational limits.
- When scaling down, in-flight jobs are not lost.

Do not assume throughput scales linearly. Databases, locks, networks, or dependencies can become bottlenecks. Targets must be validated against architecture and cost.

## 11. Data Integrity and Observability

### 11.1. Data Integrity

The requirement "data must be accurate" must be converted into invariants:

- No duplicate enrollments for the same learner and course if prohibited by policy.
- Transaction amount equals the sum of components under rounding rules.
- Confirmed submissions are not lost after recovery within RPO.
- Order status does not transition backward illegally.
- Remaining seats and reservations match the business model.

These can be verified via data reconciliation, checksums, invariants, event reconciliation, or independent queries.

### 11.2. Observability

The requirement "easy to operate" may include:

- Every request has a correlation ID.
- Logs are structured and at appropriate levels.
- Metrics cover latency, error rate, and saturation.
- Traces connect steps across services.
- Alerts detect SLO violations.
- Dashboards show queue and worker status.

Tests must verify that observability data is actually emitted and properly correlated, while ensuring secrets or out-of-policy personal data are not logged.

### 11.3. Diagnosability

A test can inject a defined fault and then verify:

- Alerts fire within the required timeframe.
- Logs contain error codes and correlation IDs.
- Traces show the slow dependency.
- Dashboards display relevant metrics.
- Sensitive information is masked or stripped.

Do not evaluate "good logging" by log volume. Quality depends on the ability to answer operational questions without data leaks or overload.

## 12. Defining Thresholds and PASS/FAIL Criteria

A metric becomes a test criterion only when it has clear thresholds and calculation rules.

### 12.1. Units and Scope

Record units:

- ms or s for time.
- requests/s or jobs/min for throughput.
- % for ratios.
- bytes, MB, or GB for capacity/size.
- CPU cores or % utilization.
- counts for queue depth or errors.

Record scope:

- Single endpoint or whole system.
- Single tenant or all users.
- Single region or multiple regions.
- Single device class or all supported platforms.

### 12.2. Percentiles and Sample Size

Percentiles calculated from a small number of samples can be unstable. Record:

- Minimum number of requests or samples.
- Warm-up duration.
- Measurement window.
- Percentile calculation method.
- Handling of timed-out or canceled requests.

With only 20 requests, p99 provides little reliable information. Sample size must be sufficient for the metric and measurement objective.

### 12.3. Measurement Windows

An SLO may be evaluated over 5 minutes, 1 hour, or 30 days. A load test may use a 5-minute warm-up followed by a 15-minute measurement. These are different windows and cannot be substituted for one another.

Specify:

- Measurement start time.
- Measurement end time.
- Whether warm-up is included in results.
- How downtime from environment preparation is handled.
- Whether criteria must be met continuously or on average across the window.

### 12.4. Combined Criteria

A performance test may simultaneously require:

- p95 latency within threshold.
- Error rate within threshold.
- Minimum throughput achieved.
- Queue depth not growing unboundedly.
- No data errors.

Meeting latency while throughput is low does not meet the goal. Meeting throughput while error rate is high also fails.

### 12.5. Hard Thresholds and Warning Thresholds

Distinguish:

- Test PASS/FAIL thresholds.
- Operational alerting thresholds.
- Long-term target thresholds.
- Load test safety stop thresholds.

Do not use an alert threshold as a release gate unless decided explicitly. A system may trigger alerts before violating an SLO to allow response time.

## 13. Complete Example: Performance Requirement for Course Search

### 13.1. Initial Statement

"Search must be fast and handle many users."

### 13.2. Clarification

- Function: course search API.
- Data: course count, keyword distribution, filters, and representative tenants.
- Load: virtual users, request rate, and think time.
- Environment: application, database, cache, and network configuration.
- Metrics: p50, p95, p99 latency, throughput, and error rate.
- Window: warm-up and measurement duration.
- Thresholds: approved by product owner and operations.

### 13.3. Scenario

~~~text
NFR-SEARCH-PERF-01
Source: logged-in learners.
Stimulus: search courses by keyword and filter.
Load: agreed virtual user model and request rate.
Context: representative data, cache, and staging config equivalent to production.
Response: return accurate result set and pagination per contract.
Metrics: p95, p99 latency, throughput, error rate.
Thresholds: approved T95, T99, R, and Q values.
Window: warm-up W, measured over M minutes.
Evidence: load test report, traces, application and database metrics.
~~~

### 13.4. PASS Conditions

- p95 does not exceed T95.
- p99 does not exceed T99.
- Throughput meets minimum Q.
- Error rate does not exceed R.
- No discrepancies in data or pagination.
- Queues and resources do not grow continuously out of bounds.

If any mandatory condition fails, the test fails. Do not average metrics to compensate for a violated critical criterion.

## 14. Complete Example: Durability Requirement for Submissions

### 14.1. Initial Statement

"Submissions must not be lost."

### 14.2. Clarification

- What milestone counts as confirmed saved?
- Which incidents are in scope: process crash, database failover, or full region loss?
- Are confirmed submissions recovered from backup or replica?
- What are the approved RPO and RTO?
- Is loss of unconfirmed drafts acceptable?
- Do retries create duplicate records?

### 14.3. Scenario

~~~text
NFR-SUB-DUR-01
Source: learner submits a file and receives save confirmation.
Stimulus: primary database suffers interruption after confirmation milestone.
Context: recovery environment configured per supported architecture.
Response: confirmed submission remains readable after recovery;
retry requests do not create duplicate records.
Metrics: lost record count, recovery time, duplicate record count.
Thresholds: approved RPO/RTO and data policy.
Evidence: submission ID, file hash, audit log, and recovery report.
~~~

### 14.4. PASS Conditions

- Zero loss of confirmed submissions within RPO scope.
- Content hash after recovery matches confirmed data.
- No duplicate records or events created outside contract.
- Submission reading and submission creation resume within RTO.
- Submission status and history remain consistent.

## 15. Conflicts Between Quality Attributes

Optimizing one attribute may degrade another:

- Caching improves latency but can introduce stale data.
- Retries increase success rates but can produce duplicate side effects.
- Encryption strengthens data protection but increases CPU or latency.
- Extra confirmation steps improve business safety but lengthen user interactions.
- Adding workers improves throughput but increases database contention.
- Verbose logging aids diagnosis but risks leaking sensitive data.

### 15.1. Documenting Priorities

When conflicts arise, owners must decide:

- Which attributes are mandatory.
- Acceptable degradation levels.
- Conditions under which exceptions are allowed.
- Whether critical flows must be distinguished from standard flows.
- Which risks are intentionally accepted.

Do not lower security or integrity requirements to meet latency targets without authorized approval.

### 15.2. Testing Multiple Criteria Simultaneously

For example, a load test for enrollment must concurrently verify:

- p95 latency.
- Throughput.
- Error rate.
- Capacity not exceeded.
- No duplicate enrollments.
- No duplicate charges.

A fast system that creates invalid enrollments still fails.

## 16. Managing Assumptions and Unclear Requirements

Not every requirement has complete thresholds from the start. Manage unknowns transparently.

### 16.1. Proposed Statuses

| Status | Meaning | Handling |
|---|---|---|
| Draft | Initial goal, insufficient measurement conditions | Clarify with owner |
| Proposed | Proposed metrics and thresholds defined | Awaiting approval |
| Approved | Conditions and thresholds confirmed | Use as test criteria |
| Implemented | Corresponding measurement or test exists | Execute and retain evidence |
| Reviewed | Results and scope reviewed | Maintain or adjust per decision |
| Deprecated | No longer applicable | Retain traceability and replacement rationale |

### 16.2. Questions to Ask

- Who owns threshold decisions?
- Do thresholds come from SLOs, SLAs, user research, or technical constraints?
- Which environment is measured?
- Are load and data representative?
- Which errors are counted and which are valid business outcomes?
- Are there exceptions or maintenance windows?
- What happens if thresholds are missed?
- When should thresholds be reviewed again?

### 16.3. Do Not Turn Assumptions into Official Criteria

If the team temporarily picks p95 under 500 ms to begin measuring, explicitly mark it as an experimental threshold. Promote it to an approved requirement only after obtaining data, product decisions, and operational agreement.

## 17. Tracing Requirements to Tests and Evidence

Each non-functional requirement should have an ID and link to:

- Quality goal.
- Affected function or asset.
- Metric and calculation method.
- Environment and load conditions.
- Threshold and measurement window.
- Test case or test scenario.
- Tools and collection sources.
- Results, timestamp, and version.
- Owner and acceptance decision.

Example traceability table:

| NFR-ID | Requirement | Metric | Test | Evidence |
|---|---|---|---|---|
| NFR-SEARCH-01 | Search meets target latency | p95/p99, error rate | PERF-SEARCH-01 | Load report and traces |
| NFR-SUB-02 | Confirmed submissions are not lost | Record loss, RPO, RTO | REC-SUB-02 | Hashes, audit, and recovery report |
| NFR-SEC-03 | Others' submissions cannot be read | Unauthorized access result | SEC-SUB-03 | API response and audit log |
| NFR-UX-04 | Learners complete enrollment accurately | Task success, time, errors | UX-ENROLL-04 | Observation sheet |

### 17.1. Change Management

When thresholds or environments change:

- Record the requirement version.
- Identify affected tests.
- Assess whether prior baselines remain comparable.
- Record change rationale and approver.
- Never silently relax a threshold after a test fails.

## 18. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using fast, stable, secure as final criteria | No consistent way to determine PASS/FAIL | Convert into scenarios and metrics |
| Measuring average latency only | Hides slow tail requests | Use percentiles and timeouts |
| Failing to record load and data | Non-reproducible or unrepresentative results | Document workload and dataset |
| Undefined error rate denominator | Teams report conflicting figures | Define which requests are counted |
| Using health checks as a proxy for UX | Process is healthy while function is broken | Use synthetic transactions |
| Measuring only 202 responses | Background jobs may fail to finish | Measure completion status and processing throughput |
| Checking only process recovery | Data may still be wrong or missing | Verify functionality and data after recovery |
| Setting arbitrary thresholds | Criteria do not reflect actual needs | Obtain decisions from owners and data |
| Measuring UI action speed alone | Can increase user errors | Measure correct completion rate as well |
| Using schema scans as security tests | Misses authorization and behavioral flaws | Combine access tests and security reviews |
| Optimizing only one attribute | Degrades other quality aspects | Set multi-dimensional criteria and priorities |
| Changing thresholds after red tests without approval | Masks regressions | Apply formal change management and sign-off |

## 19. Process for Turning Quality Requirements into Tests

1. Gather quality statements from requirements, users, and operations.
2. Identify quality attributes and affected functions.
3. Clarify trigger sources, load, data, and environment.
4. Define required responses or states to maintain.
5. Choose metrics with clear units and calculation methods.
6. Define thresholds, windows, sample sizes, and exceptions.
7. Confirm thresholds with owners.
8. Design tests and evidence collection sources.
9. Define PASS/FAIL conditions and safety stop criteria.
10. Run pilot checks to verify measurement quality.
11. Save baselines, versions, configurations, and results.
12. Review periodically when load, architecture, data, or needs change.

## 20. Non-Functional Requirements Review Checklist

- [ ] Requirement describes a specific quality attribute and scope.
- [ ] Vague statements have been turned into contextualized scenarios.
- [ ] Trigger sources and observable behaviors are defined.
- [ ] Environment, configuration, and test data are clearly documented.
- [ ] Workload or user group is described in sufficient detail.
- [ ] Metrics have clear units and calculation formulas.
- [ ] Percentiles, denominators, and measurement windows are appropriate.
- [ ] Thresholds are owner-confirmed or marked as proposed.
- [ ] PASS/FAIL conditions are consistent and reproducible.
- [ ] Valid business errors are distinguished from technical failures.
- [ ] Conflicting quality attributes have been evaluated.
- [ ] Evidence and measurement sources are reliable.
- [ ] Tests can detect incorrect behavior even when aggregate metrics pass.
- [ ] Recovery risks and data integrity are checked where relevant.
- [ ] Security and privacy are included in appropriate criteria.
- [ ] Requirements, tests, metrics, and results are traceably linked.
- [ ] Assumptions, exceptions, and risk acceptance decisions are documented.
- [ ] Thresholds and baselines are versioned for change management.

## Conclusion

Quality requirements become test criteria only when scope, context, load, response, metrics, thresholds, and evidence collection are clearly defined. Break down terms like fast, stable, secure, and usable into concrete scenarios; select appropriate metrics; specify units, denominators, percentiles, and measurement windows; and confirm thresholds with owners. A strong non-functional requirement not only states what the system must achieve but also enables another team to reproduce the measurement and explain the results. Tracing from goals to tests and evidence keeps criteria valid as products, loads, and architectures evolve.
