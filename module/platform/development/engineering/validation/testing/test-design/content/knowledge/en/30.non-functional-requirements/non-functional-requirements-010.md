# Distinguishing Functional Tests from Quantitative Evidence for Quality Attributes

A system can return accurate business results and still fail usage needs. An API may return the exact right order list yet take several seconds to respond under load. A payment feature may follow every business rule on isolated requests yet spike in errors when a dependency slows down. A login page may enforce exact authentication logic yet fail accessibility requirements for keyboard or assistive technology users.

Therefore, testing must answer two distinct questions:

- **Does the system perform the required behavior?** This is the focus of functional testing.
- **At what quality level does the system perform that behavior under defined conditions?** This is the focus of evidence for quality attributes such as performance, reliability, scalability, security, usability, and compatibility.

A functional test typically checks inputs against expected outputs or state changes. Quantitative evidence for quality attributes adds measurement conditions, workloads, metrics, acceptance thresholds, environments, and observational data. Both test types may exercise the same business flow, yet they answer different questions.

Within **VALIDATION_TESTING_TEST_DESIGN**, the objective is turning requirements and business rules into test cases with inputs, expected results, and traceability. This article explains how to separate functional tests from quality-attribute evaluations, turn NFRs into measurable criteria, design repeatable measurements, and report evidence clearly enough to support decisions.

## 1. Distinguishing Functional Questions from Quality Questions

Functional testing verifies specified behavior: which inputs the system accepts, which rules it applies, what outputs it returns, and how state changes. Quality-attribute evidence evaluates how fast, reliably, securely, or smoothly the system performs that behavior in a concrete context.

Example with an order search API:

| Perspective | Question | Appropriate Evidence |
|---|---|---|
| Functional | Does filtering by `PAID` status return exact paid orders? | ID set, response payload, and total count |
| Performance | Does the API meet target response times at specified load? | Latency distribution, p95/p99, and throughput |
| Scalability | As concurrent users increase, how does processing capacity change? | Throughput, latency, and resource utilization across load tiers |
| Reliability | Does the API sustain target success rates over the observation window? | Error rate, availability, and outage count |
| Recoverability | Does the system recover within required time after a dependency fails? | Recovery time, backlog drain time, and final data state |
| Security | Can unauthorized users access another tenant's orders? | Authorization checks, audit evidence, and data scoping |
| Usability | Do users complete tasks at acceptable success rates and durations? | Task completion rate, time on task, and user errors |
| Compatibility | Does behavior stay consistent across supported browsers or platforms? | Environment matrix and per-environment results |

A single test can both verify functionality and collect quality metrics. For example, a checkout scenario under load can confirm orders are created accurately while measuring completion time. When reporting, separate the two oracles: business correctness and quality thresholds.

## 2. Functional Tests Do Not Substitute for Quantitative Evidence

A passing functional test usually proves a specific scenario works correctly. It does not automatically prove the system handles high request volumes, sustains service over long periods, or recovers from incidents.

Conversely, a high-throughput performance run does not prove data is written accurately. If the system responds quickly while creating duplicate orders, strong performance numbers do not make the system compliant.

| Observation | What You Can Conclude | What You Cannot Conclude |
|---|---|---|
| One request returns right response | That functional scenario works | System meets SLAs under high load |
| 100 sequential requests pass | Those executed cases passed | System withstands 100 concurrent requests |
| Low average response time | Sample mean is low | High-percentile users enjoy good experience |
| Zero errors over 5 minutes | No errors observed in that short window | Long-term availability or reliability meets targets |
| One restart succeeded | That restart scenario recovered | All fault types or failovers are safe |
| Zero vulnerabilities in one scan | Tool detected no flaws within scan scope | System has zero security vulnerabilities |

Explicitly state conclusion limits. Evidence supports only the exact scope, workload, environment, duration, and configuration tested.

## 3. NFRs and Quality Attributes

Non-functional requirements (NFRs) describe constraints or quality levels the system must satisfy. NFRs can apply system-wide or to specific services, APIs, flows, or user groups.

Common attributes:

| Attribute | What to Evaluate | Typical Metrics or Evidence |
|---|---|---|
| Performance efficiency | Speed and resource efficiency | Latency, throughput, CPU, memory, I/O |
| Capacity / scalability | Ability to handle growing load or scale | Concurrent users, request rate, capacity curve |
| Reliability | Ability to operate accurately over defined periods | Failure rate, availability, error-free intervals |
| Resilience / recoverability | Ability to withstand and recover from faults | Recovery time, recovery point, backlog drain time |
| Security | Protection of data, identities, and actions | Control coverage, vulnerability findings, time to remediate |
| Usability | Ease of completing tasks | Task success, time on task, user error rate |
| Accessibility | Access across diverse needs | WCAG criteria, keyboard coverage, assistive tech checks |
| Compatibility | Operation across supported environments | Browser/device/OS matrix, interoperability results |
| Maintainability | Ease of analyzing, changing, and testing | Change failure rate, diagnosis time, testability evidence |
| Operability | Ease of deploying, monitoring, and operating | Alert coverage, detection time, deployment/recovery evidence |

Not every attribute reduces to a single number. For example, security and accessibility require verifying criteria, processes, and qualitative evidence alongside metrics. Numbers carry meaning only alongside definitions, scope, and measurement methods.

## 4. Turning NFRs into Verifiable Criteria

Phrases like "the system must be fast," "must be stable," "easy to use," or "scalable" are insufficient for test design. Convert them into measurable or consistently evaluable conditions.

An NFR criterion should specify:

1. **Subject:** which system, endpoint, flow, or user group.
2. **Conditions:** which load, data, environment, duration, and state.
3. **Metrics:** which quantities are measured and how they are computed.
4. **Thresholds:** passing levels, alert levels, or limits not to exceed.
5. **Scope:** which percentiles, user groups, tenants, regions, or versions.
6. **Observation duration:** single run, one hour, one day, or longer window.
7. **Method:** tools, measurement points, sampling rules, and outlier exclusion rules.
8. **Decision rules:** when pass, fail, or inconclusive applies.

Vague requirement example:

> The search API must be fast when many users are active.

Verifiable requirement example:

> In a staging environment with production-equivalent configuration, using a 2-million-record dataset and steady load of 300 requests/second for 30 minutes, search API p95 response time shall not exceed 400 ms, p99 shall not exceed 900 ms, and 5xx response rate shall stay below 0.5%.

Numbers above merely illustrate phrasing; projects must derive thresholds from SLAs, SLOs, user needs, risk analysis, or product decisions. Never invent numbers and treat them as approved requirements.

### 4.1. NFR Conversion Examples

| Initial Statement | Needs Clarification | Measurable Criterion |
|---|---|---|
| Page must load fast | Which page, device, network, metric? | LCP or render time by percentile and device/network profile |
| System must be stable | Over what duration, which errors count? | Availability or error rate over a defined window |
| Must be scalable | How does load increase, what limits apply? | Throughput and latency across concurrency tiers |
| Recovers quickly | After what fault, measured from when to when? | RTO and service/data recovery times |
| Data must not be lost | Which data, which incident, tolerable loss? | RPO and post-recovery data reconciliation |
| Easy to use | Who executes, which task, success criteria? | Task success rate, time on task, and user error rate |
| Secure | Which threats and controls are in scope? | Control tests, coverage, and security inspection outcomes |

When agreed thresholds do not yet exist, log them as requirement gaps. Baselines can be measured to inform decisions, without turning baselines unilaterally into SLAs.

## 5. Defining Metrics Before Measuring

Metrics require clear definitions. The same label "response time" can be measured at the client, gateway, or server and yield different figures.

| Metric | Definition to Lock | Notes |
|---|---|---|
| Response time / latency | Elapsed time between chosen start and end milestones | State whether client-side or server-side |
| Throughput | Successful completed operations per unit time | Distinguish received requests from completed requests |
| Error rate | Ratio of failed operations to total sampled operations | Define which codes count as errors |
| Availability | Proportion of time service meets readiness conditions | Define probes, window, and planned downtime |
| CPU utilization | CPU usage during measurement window | Must know core count and container limits |
| Memory usage | Resident/heap/working set memory per definition | Monitor trends and sustained growth |
| Queue lag | Delay or count of waiting messages | Clarify message age vs. backlog count |
| Recovery time | Time from confirmed incident to meeting recovery criteria | Define start and end timestamps |
| Task completion rate | Proportion of participants completing tasks per criteria | Specify user group and attempt counts |
| Vulnerability remediation time | Time from discovery to verified fix | Classify severity and clock-start rules |

### 5.1. Latency Is More Than One Number

Latency forms a distribution. Averages can stay low even when a subset of requests is very slow. Reports should examine:
- p50: half of requests complete within this time or faster.
- p90/p95: reflect the distribution tail.
- p99: exposes rare slow requests in sufficiently large samples.
- Maximum: helpful for spotting extreme outliers, though sensitive to a single anomaly.

Do not compute p99 on tiny samples and interpret it as a stable estimate. Report sample counts and measurement windows alongside percentiles.

### 5.2. Throughput and Error Rate

Throughput must count properly defined completed operations. A server can accept many requests without finishing them; pending or timed-out requests should never count as successful transactions.

Error rate should categorize:
- Client errors from invalid input.
- Expected business rejections.
- Server or dependency errors.
- Timeouts and cancellations.
- Rate-limit rejections.

If measuring service reliability, do not lump valid business rejections into server errors without justification.

## 6. Designing Performance Evidence

Performance testing evaluates response times, throughput, and resources under a concrete workload. Tests must specify both load and data, since results vary dramatically between simple queries, huge datasets, and warm caches.

### 6.1. Workload Types

| Test Type | Objective | Characteristics |
|---|---|---|
| Baseline | Understand performance under standard conditions | Low load or reference profile |
| Load test | Evaluate at expected load | Workload matching usage model |
| Stress test | Find degradation point or limits | Controlled load pushed past expected levels |
| Spike test | Evaluate sudden load surges/drops | Rapid shifts in request rate or concurrency |
| Soak / endurance test | Detect degradation over time | Sustained load for long duration |
| Capacity test | Estimate max capacity meeting criteria | Stepped load increments measuring thresholds |
| Volume test | Evaluate with large data volumes | Substantial datasets and storage sizes |

Each test answers a distinct question. Passing a load test does not prove a soak or spike test will pass.

### 6.2. Specifying the Workload

Workloads should specify:
- Concurrent users or clients.
- Request rate and endpoint distribution.
- Read/write ratio.
- Payload sizes.
- Dataset size and distribution.
- Warm/cold cache state.
- Think time or pauses between actions.
- Ramp-up, steady-state, and ramp-down durations.
- Intentional error or retry rates if needed.

Avoid saying simply "1000 users" without specifying whether that means concurrent virtual users, open sessions, or requests per second. These concepts are not equivalent.

### 6.3. Measuring Both Performance and Correctness

During load tests, include assertions verifying the system still processes accurately:
- Zero duplicate transactions created.
- Zero lost or duplicated records.
- Zero invariant violations.
- Counts and states remain consistent.
- No silent data corruption masked by 200 responses.

Measuring only latency and throughput allows a system to look fast by dropping or mishandling requests.

## 7. Designing Reliability and Availability Evidence

Reliability evaluates the ability to perform functions accurately over a defined duration and conditions. Availability evaluates readiness for use per agreed definitions. Both attributes relate yet differ.

### 7.1. Availability

A common formula:

~~~text
Availability = Uptime / (Uptime + Downtime) x 100%
~~~

Specify:
- Does uptime count when health endpoints reply or when real business flows succeed?
- Does downtime start at the first error or when an SLI breaches a threshold?
- Is planned maintenance excluded?
- How is partial availability across regions or features computed?
- Is the measurement window monthly, quarterly, or another period?

A 200 health check is insufficient if users cannot finish primary transactions. Use synthetic transactions or SLIs reflecting user experience and key business flows.

### 7.2. Reliability and Failure Rate

Track:
- Successful request rate.
- Accurately completed transaction rate.
- Incidents or failures per measurement window.
- Mean time between failures (MTBF) where definitions and data fit.
- Retry counts and retry success rates.
- Jobs finished before deadline.

Never use HTTP 2xx counts alone to measure reliability. A 2xx response can hold wrong data or incomplete work. Reconcile against actual business state and outcomes.

### 7.3. RTO and RPO

- **RTO (Recovery Time Objective):** target recovery duration after an incident.
- **RPO (Recovery Point Objective):** maximum tolerable data loss by time or recovery point.

For example, if RTO is 30 minutes, tests measure from the defined incident start until the service satisfies recovery criteria. If RPO is 5 minutes, reconcile post-restore/failover data to verify loss stays within bounds.

These targets require business approval. Tests must never invent RTO/RPO merely from current system capabilities.

## 8. Scalability and Capacity Evidence

Scalability evaluates how system capacity changes when adding resources or load. Capacity evaluates the limit at which the system still satisfies defined criteria.

A test can step concurrency across tiers—such as 50, 100, 200, 400 clients—recording:
- Successful throughput.
- p50/p95/p99 latency.
- Error rate.
- CPU, memory, database connections.
- Queue lag and dependency saturation.

The resulting curve reveals whether capacity scales linearly, tapers off, or saturates. If doubling clients keeps throughput flat while latency spikes, a bottleneck has likely been reached.

Never infer scalability from a single load point. Record multiple load levels and explicit resource configurations.

## 9. Security Evidence

Security testing verifies controls protecting identities, data, integrity, and trust boundaries. Some findings can be quantified, yet no single "security score" proves a system is safe.

Evidence may include:
- Percentage of endpoints covered by authentication/authorization tests.
- Findings by severity and remediation status.
- Time from discovery to verified remediation.
- Dependency, secret, and configuration scan results.
- Role/tenant authorization test results.
- Rate of proper rejections when lacking privileges.
- Audit log and traceability evidence.

Never treat zero findings from one scanner as complete proof. State scan scope, check types, tool versions, configurations, and detection limits. Security also requires design reviews, threat modeling, and manual verification where appropriate.

## 10. Usability and Accessibility Evidence

Usability generally requires real users performing realistic tasks. Quantify:
- Task success rate.
- Time on task.
- User error rate.
- Abandonment rate.
- Assistance requests.
- Satisfaction ratings on a defined scale.

Results must document participant profiles, experience, devices, tasks, and sampling methods. A small cohort does not represent all users.

Accessibility requires checking concrete criteria such as keyboard navigation, focus order, accessible names, contrast, heading structure, and screen reader compatibility. Pass/total criteria ratios can be reported, yet ratios do not replace describing each defect's severity and user impact.

## 11. Compatibility and Interoperability Evidence

Compatibility evaluates the system across supported browsers, OSes, devices, runtimes, or versions. Interoperability focuses on data exchange and coordination with external systems.

Test plans should specify:
- Supported version matrix.
- Representative devices or browsers.
- API and schema versions.
- Locales, timezones, and encodings.
- Protocols, authentication, and TLS profiles.
- Functional outcomes and visual/behavioral differences.

Testing every combination is unnecessary when totals explode. Pick combinations by usage, risk, and technical divergence; explicitly document untested gaps.

## 12. Environments and Measurement Validity

Metrics have meaning only when the environment is documented. Results on a tester's laptop cannot automatically represent a production cluster.

Record:
- CPU, memory, disk, and network.
- Instance counts, container limits, and autoscaling policies.
- OS, runtime, database, broker, and dependency versions.
- Cache, connection pool, and thread pool settings.
- Dataset size, data distribution, and cache state.
- Deployment region, network paths, and inter-component latency.
- Monitoring agents and instrumentation overhead.
- Application version, commit/build, and feature flag settings.

If staging is smaller than production, document differences explicitly and avoid over-extrapolating. When environments change between runs, results may not be directly comparable.

### 12.1. Instrumentation and Measurement Points

Identify where metrics are collected:
- Client-side: actual time users wait, including network.
- Gateway: time passing through gateway.
- Server-side: processing time inside the service.
- Dependency-side: time calling databases or providers.
- End-to-end: from trigger to final business outcome.

Use trace/correlation IDs to stitch segments together. Measuring only server handlers can miss queue waits, gateway delays, or dependency waits.

## 13. Sampling Methods and Data Interpretation

Measurements fluctuate due to warm-up, caches, JIT, networking, background jobs, or noisy neighbors. Design sound sampling methods.

### 13.1. Warm-Up and Steady State

For JIT or cached runtimes, initial phases run slower. Specify:
- Is warm-up excluded from results?
- When does steady state begin?
- Are caches reset between runs?
- Are initial samples discarded, and why?
- How long is steady load held?

Never discard outliers merely because they make results look bad. Any exclusions must follow pre-agreed rules while retaining raw data.

### 13.2. Repetition and Statistical Confidence

- Repeat runs when variance matters.
- Record sample counts and distributions.
- Compare medians and percentiles rather than averages alone.
- Use confidence intervals or statistical methods when verifying differences.
- Never claim improvement from a single run or differences smaller than natural noise.
- Keep workloads and settings identical when comparing two builds.

### 13.3. Avoiding Common Misinterpretations

| Pitfall | Why Insufficient | Better Practice |
|---|---|---|
| Reporting only average latency | Hides slow tail | Report p50/p95/p99 and sample counts |
| Running only once | Variance unknown | Repeat per protocol |
| Omitting workload details | Incomparable results | Record request mix, concurrency, and duration |
| Measuring across different environments | Config skews results | Standardize environments or state differences |
| Ignoring error rates | Fast failures create good latency | Report latency and error rates together |
| Using user count instead of request rate | Fails to describe actual load | Record concurrency, think time, and RPS |
| Ignoring final data state | Load may corrupt business data | Verify integrity post-run |

## 14. Example: Designing Quantitative Evidence for a Search API

Suppose an illustrative requirement states:
- Dataset: 2 million orders.
- Workload: 300 requests/second.
- Duration: 30 minutes after warm-up.
- p95 latency no more than 400 ms.
- p99 latency no more than 900 ms.
- 5xx error rate under 0.5%.
- Zero duplicates or missing records under concurrency.

These thresholds are illustrative examples, not universal standards.

### 14.1. Preparing the Workload

- 50% queries filtering by status and date range.
- 30% queries filtering by customer ID.
- 20% queries with pagination and multi-field sorting.
- Use datasets with realistic distributions plus rare filter cases.
- Record warm/cold cache states and database connection limits.
- Emit load from generators independent of the service under test.

### 14.2. Metrics and Oracles

| Metric | Illustrative Threshold | Source |
|---|---:|---|
| p95 latency | ≤ 400 ms | Load generator |
| p99 latency | ≤ 900 ms | Load generator |
| Throughput | ≥ 300 successful req/s | Load generator and server metrics |
| 5xx rate | < 0.5% | Gateway/server metrics |
| CPU | Logged per instance against limits | Container metrics |
| Memory | No unexpected continuous climb | Runtime/container metrics |
| Data integrity | Zero duplicates/missing per invariants | Database reconciliation |

### 14.3. Separating Functional Tests from NFR Oracles

Under the same workload:
- Functional oracle: every response filters, sorts, and paginates properly; zero unauthorized data returned.
- Quality oracle: latency and error rates meet thresholds.
- Integrity oracle: final database contains no concurrency duplicates or lost records.

Overall run passes only when every mandatory oracle passes. If functionality succeeds while p99 breaches threshold, functional test passes while performance NFR fails.

## 15. Matrix of Functional Tests and NFR Evidence

| Flow | Functional Tests | Quality-Attribute Evidence |
|---|---|---|
| Login | Valid/invalid credentials return proper states | Latency, capacity, accessibility, security controls |
| Search | Filters/sorts return right result sets | p95/p99, throughput, resource usage |
| Payment | Amounts and states accurate, no double charge | Reliability, recovery, timeout behavior |
| Report export | Files contain valid content and format | Completion time, capacity, queue lag |
| Upload | Files saved with matching checksums and metadata | Throughput, size limits, disconnect recovery |
| Data sync | Mapping and conflict resolution accurate | Backlog drain time, convergence time, resource use |
| Authorization | Users access only permitted resources | Authorization coverage, audit evidence, security findings |

This matrix prevents treating a functional regression suite as proof for every quality attribute.

## 16. Writing Traceable NFR Test Cases

An NFR test case should capture:
- NFR ID and requirement source.
- Quality attribute.
- System/flow/endpoint measured.
- Workload or usage conditions.
- Metric and measurement definition.
- Thresholds and units.
- Environment/configuration.
- Duration, warm-up, and repetitions.
- Tools and measurement location.
- Expected quantitative result.
- Accompanying functional/data integrity assertions.
- Evidence artifacts.
- Measurement limitations and risks.

Example:

| Field | Illustrative Value |
|---|---|
| Test ID | NFR-PERF-API-01 |
| Requirement ID | NFR-SEARCH-01 |
| Attribute | Performance efficiency |
| Target | `GET /orders` |
| Workload | 300 RPS, defined request mix |
| Dataset | 2 million records |
| Duration | 5-minute warm-up, 30-minute steady state |
| Metrics | p95, p99, throughput, 5xx rate, CPU, memory |
| Threshold | p95 ≤ 400 ms; p99 ≤ 900 ms; 5xx < 0.5% |
| Environment | Staging, exact config recorded in run artifacts |
| Oracle | All metrics within thresholds; response and data integrity assertions pass |
| Evidence | Raw latency samples, dashboard exports, build ID, workload config |
| Limitation | Results apply strictly to the described configuration and workload |

## 17. Reporting Evidence and Conclusions

An NFR report must tell readers what was measured, under what conditions, and how conclusions are bounded.

Include:
1. Approved NFRs and thresholds.
2. Build, configuration, and environment.
3. Workload, dataset, and duration.
4. Tools, instrumentation, and measurement points.
5. Metrics, percentiles, sample counts, and error rates.
6. Time-series and distribution charts where helpful.
7. Functional/data integrity outcomes.
8. Deltas relative to baselines or prior runs.
9. Limitations and untested conditions.
10. Pass, fail, or inconclusive verdict.

### 17.1. Result Statuses

- **Pass:** all mandatory criteria validly measured and within thresholds.
- **Fail:** at least one mandatory criterion exceeded threshold or an invariant broke.
- **Inconclusive:** insufficient samples, unstable environment, injector/monitoring failure, or workload target missed.
- **Not run:** measurement not yet executed.
- **Not applicable:** attribute does not apply, with documented rationale.

Never convert inconclusive into pass simply because no visible errors occurred. Missing evidence is not passing evidence.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using functional tests to claim performance | Lacks workload and quantitative metrics | Design dedicated performance tests |
| Using high throughput as sole proof | Can miss errors and tail latency | Pair with latency, error rates, and correctness |
| Measuring averages only | Hides slow request groups | Report percentiles and sample counts |
| NFRs without thresholds | Cannot judge pass/fail | Agree criteria with stakeholders |
| Not documenting environment | Non-reproducible results | Record configs and versions |
| Running load without checking data | Fast system producing wrong state | Check invariants and persisted state |
| Treating clean scans as total security | Tool scope overstated | State coverage and method limits |
| Using unrepresentative user samples | Skewed usability findings | Document participant profiles and sampling |
| Comparing builds under different workloads | Unknown cause of deltas | Standardize conditions and repeat |
| Failing to save raw evidence | Hard to review or investigate | Archive artifacts, configs, and raw metrics |

## 19. NFR Test Design Process

1. **Gather NFRs:** identify sources, stakeholders, flows, and priorities.
2. **Clarify conditions:** workload, data, environment, duration, and user groups.
3. **Select attributes:** performance, reliability, scalability, security, usability, accessibility, or compatibility.
4. **Define metrics:** units, measurement points, formulas, and data sources.
5. **Agree thresholds:** approved SLAs/SLOs or acceptance criteria.
6. **Design workloads/methods:** load profiles, user scenarios, faults, or representative environments.
7. **Establish baselines:** verify environment and functional paths before measuring.
8. **Execute and collect evidence:** save raw samples, logs, traces, metrics, and configs.
9. **Check correctness:** assert data, responses, and invariants concurrently.
10. **Evaluate statistically:** percentiles, sample counts, variance, and bounds.
11. **Conclude:** pass, fail, inconclusive, or not run per criteria.
12. **Trace:** link NFR ID, test ID, build, artifacts, and risk acceptance decisions.

### 19.1. Review Checklist

- Are functional questions and quality questions clearly separated?
- Do NFRs have explicit requirement sources and scopes?
- Do metrics have clear definitions, units, and measurement points?
- Have stakeholders approved the thresholds?
- Are workloads and datasets representative of targets?
- Are environment, versions, and configurations documented?
- Are warm-up, steady state, and durations appropriate?
- Are sample counts adequate for percentile interpretation?
- Are error rates and correctness measured concurrently?
- Are data and invariants verified after runs?
- Is the method repeatable and comparable?
- Are evidence limitations explicitly stated?
- Do test results trace to NFRs and artifacts?

## 20. Conclusion

Functional testing verifies that the system performs required behaviors accurately. Quantitative evidence for quality attributes evaluates how well the system performs those behaviors under concrete conditions, using well-defined metrics, workloads, thresholds, and measurement methods.

A correct response does not prove an API is fast enough; high throughput does not prove data is right; one clean restart does not prove resilience across every failure. Separate oracles, verify correctness alongside quality metrics, and explicitly record environments, workloads, sample counts, and conclusion boundaries. When NFRs become measurable criteria and outcomes trace back to requirements, teams make quality decisions grounded in evidence rather than intuition.
