# Comparing a New Version Against a Control Group Under Equivalent Conditions

> **Chapter:** Observability and Analysis  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary strategies by downtime requirements, resources, and risk. Learners practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

## Learning Objectives

After this lesson, learners can:

1. Explain why a control group is needed when evaluating a new version.
2. Design treatment and control groups with equivalent operating conditions.
3. Choose an assignment unit and traffic distribution method suitable for the architecture.
4. Control confounders such as time of day, region, tenant, request type, cache, config, and dependency load.
5. Define metrics, guardrails, and observation windows before starting rollout.
6. Interpret differences between the two groups using ratios, latency percentiles, confidence intervals, and business impact.
7. Avoid pitfalls such as comparing two different time windows, changing multiple configurations simultaneously, or stopping an experiment early upon seeing favorable results.
8. Make promote, pause, or rollback decisions backed by auditable evidence.

## 1. Why Is a Control Group Needed?

When deploying a new version, post-release metrics can shift for many reasons: new code, rising traffic, marketing campaigns, a slow dependency, cold caches, data changes, hourly load patterns, or an infrastructure incident.

If you only compare metrics before and after deploy, you cannot be certain whether changes stem from the new version or altered operating conditions.

Example:

- Before deploy, the API had p95 latency of 180 ms.
- After deploy, p95 latency rose to 220 ms.
- At the same time, traffic grew 40% and the database just failed over.

You cannot conclude the new version slowed the API by 40 ms from those two numbers alone.

A control group helps answer the question: **during the same time interval and under equivalent conditions, how does the group running the stable version perform compared to the group running the candidate?**

- **Treatment group:** receives the new version or new behavior under evaluation.
- **Control group:** continues using the stable version to provide a comparison reference.
- **Assignment:** rule splitting requests, users, tenants, sessions, or workloads into the two groups.
- **Outcome:** results to measure, such as error rate, latency, checkout completion rate, or resource consumption.

Diagram:

```mermaid
flowchart TD
    T[Eligible traffic] --> A[Stable assignment rule]
    A --> C[Control: stable version]
    A --> X[Treatment: candidate version]
    C --> MC[Metrics and business outcomes]
    X --> MX[Metrics and business outcomes]
    MC --> D[Compare over same time window]
    MX --> D
    D --> G{Guardrails and effectiveness met?}
    G -->|Met| P[Promote in stages]
    G -->|Not met| R[Pause / rollback / investigate]
```

A control group does not automatically eliminate all confounders. Conclusion quality depends on assignment design, traffic equivalence, consistent configuration, and measurement rigor.

## 2. Distinguishing Control Groups from Other Deployment Concepts

### 2.1. Control Group vs. Baseline

- **Baseline** is reference data from a prior period or selected state.
- **Control group** is the group continuing to run stable concurrently with treatment within the same experiment window.
- **Treatment group** receives the candidate during that window.

Baselines help understand seasonality and historical variance. Concurrent controls are stronger for isolating version impact from temporal fluctuations.

### 2.2. Control Group vs. Canary

Canary is a way to limit candidate exposure and gradually expand. A Canary can have a control group, but not every Canary is a true controlled experiment.

For example, routing the initial 5% of traffic to candidate and 95% to stable creates two proportional groups. However, if that 5% consists solely of a few large tenants, a region with its own database, or high-complexity requests, the two groups are not comparable.

Canary focuses on limiting blast radius and observing before expanding. Controlled experiments focus on controlled comparisons to estimate the effect of a change.

### 2.3. Control Group vs. A/B Testing

A/B testing usually evaluates product or user-experience changes, such as two checkout flows. Release controls can also evaluate operational behaviors such as latency, error rate, CPU, memory, database load, and business outcomes.

Both require proper bucketing, pre-defined metrics, and confounder control. Do not label a traffic split an A/B test without explicit assignment rules, outcomes, and analysis.

### 2.4. Control Group vs. Blue-Green

Blue-Green provisions two environments for shifting traffic between stable and candidate. If both serve traffic concurrently with controlled assignment, Blue-Green can serve as the foundation for a comparison. If you simply switch all traffic from Blue to Green and observe, that is a cutover rather than a concurrent control comparison.

## 3. Defining Questions and Hypotheses Before Experimenting

Before splitting traffic, write down what you need to learn. A good hypothesis specifies the change, target group, metrics, and acceptance limits.

Example:

- **Change:** candidate switches from query library A to B.
- **Target:** eligible search requests in production.
- **Hypothesis:** candidate reduces p95 latency by at least 10% without increasing error rate or database cost beyond guardrails.
- **Primary metric:** p95 latency by successful request and request class.
- **Guardrails:** HTTP 5xx, timeouts, database CPU, query latency, empty search result rate.
- **Duration:** sufficient sample size covering key load windows.

Another hypothesis may target non-inferiority: candidate must not degrade error rate or conversion beyond a defined margin. This fits internal releases aimed at refactoring without hurting quality.

### 3.1. Selecting the Primary Metric

Define only one or very few primary metrics upfront. Choosing the best-looking metric after inspecting results invites cherry-picking.

A primary metric needs:

- Clear definition and denominator.
- Sensitivity to the change being measured.
- Comparability between both groups.
- Meaningfulness to users or the system.
- Resistance to distortion from sampling or instrumentation changes.

### 3.2. Defining Quantitative Hypotheses

Example:

- H0: candidate does not improve p95 latency compared to stable.
- H1: candidate reduces p95 latency.
- Non-inferiority guardrail: candidate error rate increases by no more than 0.1 percentage points relative to control.

These thresholds are illustrative. Engineering teams must choose limits based on SLOs, baselines, risk, and business impact.

Do not rely solely on a p-value falling below a cutoff. Examine effect size, confidence intervals, sample size, bucketing quality, and guardrails.

## 4. Choosing the Assignment Unit

The assignment unit directly affects sample independence and interference avoidance.

| Unit | When suitable | Risks to consider |
|---|---|---|
| Request | Stateless requests, each request independent | One user may hit both versions; caches or sessions may mix |
| User/account | Experience tied to a user | Requires stable assignment; users may use multiple devices |
| Tenant/organization | Data and configuration partitioned by tenant | Tenant sizes vary; tenant count may be small |
| Session | Behavior within one session needs consistency | Reconnects may switch versions if assignment is unstable |
| Connection | Long-lived WebSocket/gRPC connections | Connection durations vary; connection count does not represent user/message count |
| Region/cluster | When infrastructure or blast radius isolation is needed | Regions/clusters differ in conditions, easily confounding results |
| Worker/job partition | Asynchronous processing | Partitions may differ in workload or data |

### 4.1. Stable Assignment

For users/tenants/sessions, use sticky/stable assignment throughout the experiment. You can hash a normalized identifier combined with the experiment ID to assign the group.

Pseudocode example:

```text
bucket = stable_hash(experiment_id, tenant_id) % 100

if bucket < treatment_percent:
    group = "treatment"
else:
    group = "control"
```

This is pseudocode, not a standard hash algorithm. Choose a deterministic hash, avoid exposing sensitive data as seeds, and ensure the same tenant consistently receives the same group during the experiment.

Do not re-randomize per request if a user requires a consistent experience or the two versions share state.

### 4.2. Avoid Bucketing by Pre-Existing Traits

Do not route all new users to candidate and old users to stable when measuring version impact. New and returning users often have different behaviors and data profiles.

If stratification is needed, randomize within each stratum, such as:

- Tenant size: small/medium/large.
- Region: APAC/EU/US.
- Request class: search/detail/checkout.
- Client type: web/mobile/API.

Stratification balances important factors across both groups, provided each stratum has enough samples and you avoid creating too many tiny buckets.

## 5. Keeping Both Groups Under Equivalent Conditions

This is the most critical part of comparison. The two groups should differ primarily in the version or change under evaluation.

### 5.1. Conditions to Control

| Condition | How to keep equivalent |
|---|---|
| Time | Both groups run concurrently in the same window |
| Traffic type | Identical eligibility rules and request mix |
| Region/zone | Bucket within the same region when possible |
| CPU/memory limits | Identical resource requests/limits or document differences explicitly |
| Replica capacity | Ensure sufficient capacity and neither group throttles disproportionately |
| Database | Same source/dependency and connection pool policies |
| Cache | Same semantics; prevent candidate from writing formats unreadable by stable |
| Feature flags | Identical flag values outside the tested variable |
| Config | Keep timeouts, retries, pools, routing, and rate limits equal |
| Dependencies | Same downstream service versions and endpoints |
| Client mix | Equivalent client/app/protocol version distribution |
| Data freshness | Same snapshot/replication rules and data timing |
| Instrumentation | Identical measurement, sampling, and metric definitions |

If candidate receives double the CPU of control, latency comparisons no longer isolate code impact. That may test two configuration profiles overall, but you must explicitly state that the question changed.

### 5.2. Prevent Shared Dependencies from Skewing Conclusions

Both groups may share a database, cache, or queue. Candidate can increase dependency load and degrade control in return. This is cross-group interference.

For example, candidate runs a new query driving up database CPU. Control also slows down due to the shared database. The latency gap between the two groups looks small even as candidate degrades the entire system.

Track all of:

- Outcomes by treatment/control.
- Resources and latency of shared dependencies.
- Overall system load.
- Spillover impact onto the control group.

For completely isolated measurement, a dedicated database/cluster can be used in test environments, though you must weigh how closely conditions resemble production.

### 5.3. Do Not Change Multiple Variables Simultaneously

If candidate alters code, database schema, cache format, retry policy, and resource limits in a single release, results cannot isolate which change caused an issue.

Bundling changes is acceptable when necessary, provided the hypothesis evaluates the bundle as a whole. To understand individual effects, separate experiments or use intentional factorial designs with adequate sample size.

## 6. Designing Traffic Distribution and Avoiding Bias

### 6.1. Randomization

Randomization balances both observed and unobserved factors across groups in expectation.

Basic workflow:

1. Define the eligible population.
2. Select the assignment unit.
3. Assign treatment/control deterministically.
4. Record both assignment and actual serving version for every outcome.
5. Check sample ratios and feature balance across both groups.
6. Analyze by initial assigned group and log crossovers.

### 6.2. Sample Ratio Mismatch

If you expect 10% treatment and 90% control, yet logs show only 4% treatment, there may be a routing, filtering, telemetry, or assignment bug.

This is a **Sample Ratio Mismatch (SRM)**. Do not proceed with analyzing results as if the two groups were properly split.

Common causes:

- One group errors before events are logged.
- Logging works on only one version.
- Eligibility filters differ between groups.
- Hash key is null or unstable.
- Client reconnects switch groups.
- Requests retry and count multiple times on one side.
- Metric pipeline drops events by partition.

### 6.3. Assignment Differs from Exposure

A user assigned to treatment may not actually execute candidate code. For instance, routing failover sends requests to stable, or candidate is not Ready so requests bypass it.

Record separately:

- Assigned group: the group assigned initially.
- Exposed version: the version that actually handled the request/session.
- Outcome: the measured result.

Primary analysis should typically preserve initial assignment (intention-to-treat) to avoid selection bias from counting only cases where candidate succeeded. Exposure-based analysis can be a secondary view with selection rules clearly explained.

### 6.4. Sticky Routing

For users, tenants, or sessions, sticky assignment prevents an entity from bouncing between stable and candidate. This matters especially when:

- Session state resides in cache.
- A workflow spans multiple requests.
- Long-lived WebSocket/gRPC connections are used.
- Clients receive multiple messages under the same protocol version.
- Caches or written data affect subsequent requests.

Sticky routing must fall back gracefully if candidate becomes unhealthy. On failover, record actual exposure and preserve session/data compatibility.

## 7. Selecting Metrics: System, Application, and Business

You cannot evaluate a release using only CPU or HTTP 5xx. Use three metric layers.

### 7.1. System Metrics

- CPU usage and throttling.
- Memory usage, RSS, heap/GC.
- Network throughput, retransmissions, and connection counts.
- File descriptor/socket usage.
- Pod restarts, OOMKilled, and evictions.
- Node pressure and scheduling delays.
- Database CPU/IOPS/connection pools.
- Cache hit/miss, evictions, and memory.
- Queue lag and consumer throughput.

### 7.2. Application Metrics

- Request rate by endpoint/class.
- Error rate by status/reason.
- Timeout and retry rates.
- Latency histograms: p50, p90, p95, p99.
- Dependency latency.
- Saturation/concurrency.
- Serialization/validation errors.
- Session reconnect/resume success.
- Business operation success/failure.

### 7.3. Business Metrics

- Checkout completion rate.
- Payment success rate.
- Valid order creation rate.
- Search result usefulness or click rate if clearly defined.
- On-time job completion rate.
- User task success rate.
- Duplicate/lost transactions or reconciliation mismatches.

Business metrics must specify events and denominators clearly. For example, conversion rate requires population definition, attribution window, handling of returning users, and duplicate event handling.

### 7.4. Metrics Must Carry Version and Group Labels

To compare properly, capture at minimum:

- release/version or image digest.
- assigned group.
- actual serving version.
- environment/region.
- endpoint/request class.
- protocol/client version if relevant.
- experiment ID and cohort ID with controlled cardinality.

Do not attach raw user IDs, tokens, or sensitive data to metric labels. Use controlled logs/traces when inspecting specific samples.

## 8. Defining Metrics Properly for Comparison

### 8.1. Error Rate

Specify numerator and denominator:

`error_rate = failed requests / total eligible requests`

Distinguish:

- Server 5xx.
- Client/input 4xx.
- Timeouts.
- Dependency failures.
- Valid business rejections.
- Retry attempts vs. logical operations.

Do not count each retry as a separate logical operation when measuring business success rates. At the same time, do not exclude retries from system load since retries still consume resources.

### 8.2. Latency

Compare histograms or quantiles computed from equivalent data. Do not average per-Pod p95 values to derive group p95.

Ensure:

- Identical start/end measurement points.
- Separation by endpoint/request class.
- Distinction between server-side and end-to-end latency.
- Consistent handling of timeouts/censored requests.
- Identical histogram buckets or computation methods.
- Percentile comparison across matching time intervals and traffic mixes.

### 8.3. Throughput and Saturation

If candidate receives fewer requests, lower CPU does not mean higher efficiency. Compare throughput, concurrency, and resource cost per operation.

Examples:

- Total CPU per Pod.
- CPU per 1,000 requests.
- Database queries per successful checkout.
- Peak memory per active connection.
- Queue lag relative to processed events.

### 8.4. Business Outcomes

Choose a denominator matching the opportunity for the outcome. For instance, payment success rate should divide by eligible payment attempts, not total API requests of all types.

Verify event completeness: if candidate fails to emit events due to an instrumentation bug, success rates can appear artificially high or low.

## 9. Observation Windows and Temporal Factors

### 9.1. Both Groups Must Be Compared Concurrently

Comparing candidate at peak hours against stable at off-peak hours is invalid. Prefer concurrent execution within the same window.

The window must cover:

- Relevant peak and off-peak hours.
- Cache warm-up/expiry cycles.
- Batch or scheduler cycles.
- Payment/reconciliation cycles.
- Duration sufficient for required sample sizes.
- Metric pipeline ingestion delay.

### 9.2. Do Not Stop Too Early

Continuously watching dashboards and stopping as soon as candidate looks good increases false conclusions. This is the multiple looks / sequential testing problem.

Choose one approach:

- Pre-determine sample size and minimum duration.
- Use sequential testing with alpha-spending or methods built for repeated peeking.
- Set automated safety guardrails to stop on risk, while separating safety stops from statistical efficacy claims.

Do not extend an experiment solely hoping for favorable results. Once sample targets are met or guardrails trip, follow the plan.

### 9.3. Seasonality and Time Differences

When concurrent control is impossible, before/after comparisons can use methods such as difference-in-differences with a reference group and parallel-trends assumptions. However, such methods rely on stricter assumptions to verify and are weaker than concurrent randomization.

Do not simply compare "last Monday" with "this Monday" while ignoring campaigns, holidays, data volume, or infrastructure changes.

## 10. Sample Size and Statistical Significance

### 10.1. Why Enough Samples Are Needed

A few errors out of 100 requests cause large swings in error rate. At small sample sizes, confidence intervals are wide and real effects are hard to distinguish from random noise.

Sample sizing considers:

- Baseline rate/variance.
- Minimum detectable effect (MDE).
- Significance level (alpha).
- Statistical power (1 - beta).
- Treatment/control split ratio.
- Randomization unit and correlation across observations.

If bucketing by tenant where each tenant produces thousands of correlated requests, do not treat every request as independent. Analyze at the unit level or apply clustering adjustments.

### 10.2. MDE and Power

- **MDE:** smallest effect the experiment is designed to detect.
- **Alpha:** acceptable false-positive probability by design.
- **Power:** probability of detecting an effect of size MDE if it truly exists.

MDE is not the effect size candidate is guaranteed to achieve. It is a planning target used to calculate required sample size and duration.

Not every rollout needs heavy statistical machinery. Safety guardrails can use clear engineering thresholds. Small improvements in conversion or latency require proper sample sizing and analysis.

### 10.3. Confidence Intervals

Report differences alongside confidence intervals, not just point estimates.

Illustrative example:

- Control error rate: 0.80%.
- Treatment error rate: 0.82%.
- Difference: +0.02 percentage points.
- 95% CI of difference: [-0.04; +0.08] percentage points.

This result proves neither superiority nor inferiority; the interval spans both directions. If a guardrail allows up to +0.1 percentage points, this result may fall within that bound depending on design and confidence requirements.

Numbers are illustrative. Confidence interval formulas must match the metric (proportion, mean, quantile, cluster assignment) and data assumptions.

### 10.4. Statistical vs. Practical Significance

A 0.1 ms improvement may be statistically significant at huge request volumes yet have zero product impact. Conversely, a large conversion shift may lack significance due to tiny sample sizes.

Reports should answer:

- What is the effect size?
- What is the uncertainty interval?
- Does it cross a business-meaningful threshold?
- Did any guardrails degrade?
- Are results consistent across cohorts/regions/request classes?
- Is there spillover or measurement error?

## 11. Cohort Analysis and Equivalence Checks

### 11.1. Check Distribution Before Reading Outcomes

Before interpreting outcomes, verify treatment/control equivalence across:

- Region/zone.
- Tenant size.
- Request class.
- Client version.
- User/account age.
- Data volume/record size.
- Time-of-day.
- Cache hit state.
- Traffic source.

Large imbalances suggest broken assignment or routing. Investigate before interpreting effects.

### 11.2. Stratified Analysis

Overall aggregates can mask opposing effects across subgroups. For example, candidate might be faster on small requests yet slower on large ones.

Analyze meaningful cohorts:

- Region.
- Endpoint.
- Tenant size.
- Client/protocol version.
- Cold-cache vs. warm-cache.
- Request payload size.
- Traffic source.

Do not slice into dozens of cohorts and pick the prettiest one. Pre-specify key subgroups or label extra breakdowns as exploratory.

### 11.3. Simpson's Paradox

An aggregate rate can reverse direction when subgroup proportions differ.

For example, candidate has higher success rates in both small and large request groups, yet lower overall success because candidate received disproportionately more hard requests. The reverse can also occur.

Therefore, comparisons should include:

- Aggregate by assignment.
- Results across key strata.
- Traffic distribution across strata.
- Normalization/adjustment methods when needed.

Never automatically exclude hard cohorts merely because they pull results down.

## 12. Guardrails and Decision Rules

### 12.1. Guardrails Are Safety Boundaries

The primary metric answers whether candidate meets its goal. Guardrails ensure candidate does not break other critical invariants.

Examples:

| Category | Metric | Illustrative condition |
|---|---|---|
| Reliability | HTTP 5xx | Does not exceed stable beyond allowed margin |
| Availability | Successful operation rate | Does not fall below SLO |
| Latency | p99 | Stays below user-tolerable limit |
| Data correctness | Duplicate/missing records | No increase outside limits |
| Dependency | DB CPU/connection saturation | Within capacity budget |
| Cost | CPU/request or cost/operation | Does not exceed approved budget |
| Security | Authorization failures/leaks | Zero critical regressions |
| User experience | Checkout/payment completion | Does not degrade beyond non-inferiority margin |

Thresholds must be defined before inspecting results. Severe security bugs or data corruption are immediate stop triggers without waiting for full sample size.

### 12.2. Three Core Decisions

- **Promote:** primary metric achieves target or passes non-inferiority; guardrails hold; samples and window are sufficient.
- **Pause:** insufficient data, broken bucketing, metric pipeline failures, or signals needing investigation.
- **Rollback:** guardrails breached, data correctness/security compromised, or candidate degrades beyond threshold.

Do not promote simply because CPU is lower if latency or business outcomes worsen. Do not rollback on minor metric noise below guardrails; weigh severity and signal confidence.

### 12.3. Emergency Stop Rules

Certain conditions bypass statistical waiting:

- Data loss or incorrect writes.
- Cross-tenant/cross-user data leakage.
- Authorization bypass.
- Duplicate payments or irreversible side effects.
- Error rate exceeding hard SLO.
- Dependency saturation threatening the entire system.
- Candidate severely degrading control via shared dependencies.

In those cases, halt exposure first, then investigate root cause and data impact.

## 13. Controlled Experiment Rollout Workflow

### Step 1 — Preparation

- Record release ID, image digest, and config revision.
- Choose primary metric, guardrails, and MDE.
- Choose assignment unit and eligibility.
- Set treatment/control split ratio.
- Verify instrumentation on both versions.
- Define minimum window and stop conditions.

### Step 2 — Pre-Traffic Checks

- Contract/integration tests pass.
- Candidate Ready with sufficient capacity.
- Stable/candidate share dependencies or differences are documented.
- Session/cache/schema compatibility verified.
- Rollback rehearsed appropriately.
- Dashboards display version and group accurately.

### Step 3 — Small Exposure

For example, start at 1–5% treatment depending on risk. Check routing, sample ratios, errors, saturation, and data correctness. Small percentages do not replace guardrails.

### Step 4 — Concurrent Execution

- Keep control running stable.
- Keep assignment stable.
- Do not alter unrelated configs.
- Collect identical metrics for both groups.
- Monitor shared dependencies and spillover.
- Wait for sufficient samples and time coverage.

### Step 5 — Analysis

- Check for sample ratio mismatch.
- Check traffic/cohort distribution.
- Compare primary metric and confidence intervals.
- Compare guardrails and business outcomes.
- Check metric completeness and actual exposure.
- Evaluate effects across pre-defined cohorts.

### Step 6 — Decision

- Promote to the next exposure step if evidence suffices.
- Pause if data or assignment is untrustworthy.
- Rollback if guardrails are breached.
- Record decision, numbers, window, and approver.

### Step 7 — Conclude Control

Once candidate is promoted broadly:

- Keep control long enough per design if confirmation is needed.
- Intentionally close out the experiment afterward.
- Do not continue splitting traffic once goals change or control is no longer representative.
- Archive results and conclusion caveats.

## 14. Practical Example: Comparing API v2 vs. Stable v1

### 14.1. Context

A checkout API has stable v1 and candidate v2. v2 modifies shipping fee calculation and optimizes inventory queries. The goal is reducing latency without hurting checkout completion or miscalculating amounts.

### 14.2. Design

- **Population:** eligible checkout requests excluding internal tests and health checks.
- **Assignment unit:** deterministic tenant or user ID.
- **Control:** 90% on v1.
- **Treatment:** 10% on v2.
- **Primary metric:** p95 end-to-end checkout latency.
- **Guardrails:** checkout success, payment success, shipping fee mismatch, inventory reservation failures, 5xx, DB saturation.
- **Conditions:** identical region, database, relevant feature flags, timeouts, retries, and instrumentation.
- **Window:** sufficient samples spanning peak/off-peak hours and an appropriate business cycle.

### 14.3. Pre-Analysis Checks

Suppose after 2 hours:

- Expected assignment: 10% treatment.
- Outcome logs: 7% treatment.
- Treatment shows a higher rate of requests timing out before metrics are recorded.
- Candidate is routed predominantly into a single region.

Do not conclude from current latency numbers. Investigate SRM, telemetry loss, and routing bias. Missing timed-out requests from the denominator can make candidate appear artificially faster.

### 14.4. Hypothetical Results

After fixing instrumentation and running an adequate window:

| Metric | Control v1 | Treatment v2 | Interpretation |
|---|---:|---:|---|
| p95 checkout latency | 620 ms | 560 ms | Candidate is 60 ms lower |
| Checkout success | 98.7% | 98.6% | Small difference, check CI/non-inferiority |
| Payment failure | 0.42% | 0.43% | Monitor guardrail |
| Shipping mismatch | 0 | 0 | No mismatches observed in sample |
| DB CPU | 58% | 61% | Slight increase, within assumed budget |
| HTTP 5xx | 0.35% | 0.36% | Small difference, check CI and hard threshold |

Numbers are illustrative only, not actual results. You cannot declare v2 better from a point-estimate table alone. You need sample size, confidence intervals, cohort breakdowns, and pre-defined guardrails.

### 14.5. Hypothetical Decision

If p95 shows a practically meaningful improvement, checkout success passes non-inferiority, shipping mismatches stay at 0, and DB retains headroom, treatment can expand to the next step.

If checkout success confidence intervals breach the allowed degradation margin or shipping mismatches appear, pause/rollback and investigate before expanding.

## 15. When Randomization Is Not Possible: Alternatives and Limits

Some environments cannot randomize per request/user, such as regional production clusters or dedicated hardware appliances.

Consider:

- Matched cohorts: pair tenants/clusters with similar characteristics.
- Difference-in-differences: compare before/after changes between updated and reference groups.
- Stepped rollout: roll out versions sequentially across groups, using un-updated groups as temporary references.
- Synthetic controls or baseline forecasting models when suitable historical data exists.

These methods carry stronger assumptions. Matched cohorts cannot control unobserved factors; difference-in-differences requires parallel trends; stepped rollouts can be confounded by time and rollout order.

When using alternatives, explicitly report:

- Why randomization was not feasible.
- How reference groups were chosen.
- Factors matched/adjusted for.
- Unverifiable assumptions.
- Sensitivity analysis.
- Lower certainty compared to concurrent randomized experiments.

## 16. Common Pitfalls

1. **Comparing before/after deploy and attributing everything to code.** Load, seasonality, and dependencies may have shifted; use concurrent control when possible.
2. **Splitting traffic proportionally without randomizing.** Candidate may receive an unrepresentative cohort; verify assignment and balance.
3. **Assigning treatment to a single region.** Regional infrastructure differences become confounders; bucket within regions or design clusters accordingly.
4. **Changing code and config simultaneously.** Impossible to tell which factor drove outcomes; clarify whether you are evaluating code or the full release bundle.
5. **Skipping Sample Ratio Mismatch checks.** Broken telemetry/routing skews samples; verify assignment and exposure ratios.
6. **Analyzing only successful requests.** Candidate timeouts get dropped and make candidate look faster; define denominators to include failures/timeouts appropriately.
7. **Lumping all endpoints into one latency.** Differing traffic mixes hide regressions; stratify by request class.
8. **Using average instead of histograms/percentiles.** Bad tail latency stays hidden; inspect p95/p99 and distributions.
9. **Treating every request as independent under tenant randomization.** Confidence intervals become too narrow; adjust for clustering.
10. **Peeking at dashboards continuously and stopping when pretty.** Inflates false positives; lock sample/time rules or use sequential testing.
11. **Choosing metrics after seeing results.** Invites cherry-picking; lock primary metrics upfront.
12. **Ignoring shared dependencies.** Candidate may slow control down too; monitor spillover and total load.
13. **Looking only at system metrics.** Low CPU does not mean checkout succeeds; combine with business outcomes.
14. **Looking only at business metrics.** May miss saturation or latent operational faults; use technical guardrails.
15. **Not logging actual serving version for outcomes.** Assignment differs from exposure; instrument both.
16. **Promoting before sufficient samples.** Random noise gets mistaken for improvement; wait for defined criteria.
17. **Allowing candidate to write incompatible state.** Rollback can break control; verify cache/schema/session compatibility upfront.
18. **Not archiving experiment configuration.** Results become irreproducible; log release ID, assignment, metric definitions, and time window.

## 17. Pre-Comparison Checklist

| Item | Check question | Evidence |
|---|---|---|
| Hypothesis | Are the change and target outcome stated? | Experiment brief |
| Primary metric | Are primary metric and denominator clear? | Metric specification |
| Guardrails | Are hard limits and non-inferiority margins defined? | SLO/guardrail sheet |
| Population | Are eligibility rules identical? | Routing rules |
| Assignment | Are unit and hash/randomization deterministic? | Assignment implementation |
| Sample ratio | Is SRM checked? | Assignment dashboard |
| Exposure | Is actual serving version recorded for outcomes? | Version telemetry |
| Conditions | Are region/config/dependency/resources equivalent? | Environment matrix |
| Shared state | Are cache/session/schema compatible? | Compatibility tests |
| Instrumentation | Are metrics emitted consistently? | Telemetry contract |
| Sample size | Are MDE/power or reasonable duration planned? | Experiment plan |
| Time window | Are required traffic cycles covered? | Observation schedule |
| Statistics | Are CIs computed and repeated looks/clustering handled? | Analysis method |
| Spillover | Is impact on control/dependencies monitored? | Dependency dashboard |
| Rollback | Are stop and rollback conditions defined? | Runbook |
| Decision record | Are data, limits, and decision makers archived? | Release report |

## 18. Self-Check Questions

**Q1.** Why is a concurrent control group usually more reliable than before/after deploy comparisons?

*Suggested answer:* Both groups experience the same temporal, traffic, and dependency fluctuations; differences are more likely to reflect version impact. Assignment and spillover still require checks.

**Q2.** Treatment is set to 10%, yet outcome logs show only 4%. What should you do?

*Suggested answer:* Investigate Sample Ratio Mismatch, eligibility, routing, logging loss, and exposure before analyzing effectiveness.

**Q3.** Why randomize by user or tenant instead of per request in multi-step workflows?

*Suggested answer:* Keeps experience and state consistent, preventing one user from writing data across two versions or switching cohorts mid-flow.

**Q4.** Candidate has lower p95 latency, yet checkout success drops. Should you promote?

*Suggested answer:* Do not decide on latency alone. Check business guardrails and non-inferiority; if success drops past the margin, pause/rollback.

**Q5.** Why can candidate slow down control even while control still runs stable?

*Suggested answer:* Both share databases/caches/queues. Candidate raises dependency load causing spillover; measure both group outcomes and total shared dependency load.

**Q6.** What misconceptions can small sample sizes cause?

*Suggested answer:* Wide confidence intervals; random variance can look like real effects. Define MDE, power, and assignment units.

**Q7.** Why avoid checking dashboards continuously and stopping the moment candidate wins?

*Suggested answer:* Repeated peeking inflates false positives without proper sequential testing. Use fixed sample/time rules or sequential methods.

**Q8.** If randomization is impossible, what alternatives exist and what limits must be stated?

*Suggested answer:* Matched cohorts, difference-in-differences, or stepped rollouts. Must disclose assumptions, remaining confounders, and lower certainty.

## Conclusion

Comparing a new version against a control group under equivalent conditions isolates release impact from temporal and traffic fluctuations. Reliable conclusions start with a clear hypothesis, proper assignment unit, stable assignment, consistent instrumentation, and equivalent operating conditions across both groups.

Define primary metrics, guardrails, sample size, and observation windows before opening traffic. Verify sample ratios, actual exposure, cohorts, shared dependencies, and confidence intervals before deciding. Promote when effectiveness is meaningful and guardrails pass; pause when data is untrustworthy; rollback on severe regressions or safety breaches. Record experiment configuration and evidence so decisions can be reviewed, reproduced, and audited.
