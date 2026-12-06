# Compare the Affected Cohort Against a Healthy Cohort

## Learning Objectives

After this lesson, learners will be able to:

- Identify the **affected cohort** and **healthy comparison cohort** based on a single user journey and a shared definition of success/failure outcomes.
- Select appropriate comparison cohorts by region, version, route, feature, payment method, load, and timeframe; recognize risks from **differences in user mix** or shared infrastructure.
- Compare success rates, absolute error counts, latency, throughput, saturation, and business state using metrics, logs, and traces; verify sample sizes and telemetry quality.
- Use **between-group differences**, **before–after differences**, and **difference-in-differences** as conditional reasoning tools without mistaking correlation for causal proof.
- Feed comparison results into Incident Command coordination, safe mitigation, clear-certainty communication, recovery verification, and postmortem/runbook/drill improvements.

## 1. Diagnostic Question: Why Is Only One Cohort Failing?

During a service incident, an overall dashboard might show a 2% error rate. Yet if all of that 2% belongs to users unable to complete checkout, impact on that group can be severe. Meanwhile, another group continues completing checkout normally. The **difference between the two groups** is both an opportunity to narrow down the cause and a basis for choosing a properly scoped mitigation.

For example, after enabling a new version for a slice of traffic, users in the canary cohort time out at checkout while the stable cohort sees no similar errors. Instead of jumping straight to "the new release broke it," the team must check whether the two cohorts are truly comparable, which factor differs, and whether telemetry reflects the same business step.

In the **DEVOPS_INCIDENT_MANAGEMENT** module, this comparison supports **evidence-based diagnostics and impact management**: detection, severity classification, assigning investigators within Incident Command, choosing mitigation, measuring recovery, and capturing lessons for blameless postmortems. If user impact is high, comparison work can run **in parallel** with vetted safe mitigations.

> **Principle:** Only call a group a "control" once you have verified its conditions are similar enough to the affected cohort for comparisons to be meaningful. "No alerts" is only an initial signal, not proof that the group is healthy.

### 1.1. Distinguish Three Types of Groups

| Concept | Definition | Example |
| --- | --- | --- |
| **Affected cohort** | Set of users/requests/transactions experiencing incident impact | Checkouts routed through canary release v4.6 in region A |
| **Comparison cohort** | Group similar enough to the affected cohort but **unexposed to the suspected factor**, used for contrast | Checkouts on the same route, region, and payment method still on stable v4.5 |
| **Negative control** | Group or metric predicted **not** to be affected if the hypothesis holds | Product view success rate, which does not call `payment-adapter` |

The comparison cohort needs sufficient activity and reliable data. A negative control helps detect a broader-than-expected outage or measurement bug, though it cannot establish root cause alone.

Never define cohorts using the outcome you are trying to explain—such as comparing "failed requests" vs. "successful requests" and claiming "errors only occur in the error group." Instead, define **exposure characteristics** independently of outcome: version, rollout bucket, config, region, dependency cluster, or feature flag.

## 2. Select Comparable Cohorts

### 2.1. Start from the Same Journey and Success Criteria

For example, checkout has steps: validate cart → initiate payment → authorize with provider → record order state → deliver result. **Success** can be defined as the order reaching a valid business state within an agreed deadline.

If the canary cohort is measured by HTTP `200` while stable is measured by final order state, those two rates cannot be compared side by side. Similarly, if one cohort contains more complex international payment transactions than the other, higher p95 does not necessarily indicate a release bug.

Explicitly record:

- **Unit of analysis:** request, logical operation, checkout attempt, order, or user. One user retrying five times should not implicitly count as five independent users.
- **Numerator and denominator:** how are successes/failures counted? Are there operations without a final state yet?
- **Cohort assignment timing:** before the outcome occurs or afterward? Have we avoided survivorship bias from counting only completed requests?
- **Observation window:** identical window and duration long enough for asynchronous processing.
- **Technical scope:** route, region, version, service, channel, payment method, and shared resources.

### 2.2. Equivalence Checklist Table

| Factor | Comparison Check | Risk If Different |
| --- | --- | --- |
| **Route and business goal** | Do both cohorts execute the same operation and completion criteria? | Comparing two different workflows leads to false error conclusions |
| **Channel and client** | Are web/mobile mix, SDK versions, and client timeouts similar? | Older clients time out before the server responds |
| **Region and network** | Same region, network path, CDN, or ISP? | Network differences misattributed to the release |
| **Method or segment** | Are payment types, order sizes, and new/returning user mix comparable? | Baseline error rates and latency distributions already differ |
| **Version and feature flags** | Is the tested variable accurately tagged per request? | Canary/stable mixed by routing or caching |
| **Load and saturation** | Do RPS, concurrency, hot keys, resource limits, and autoscaling differ? | Same code under different load/capacity |
| **Shared infrastructure** | Do both cohorts share DBs, queues, providers, caches, or pools? | Cohort A's failure spills into B, making B no longer "normal" |
| **Telemetry quality** | Same instrumentation, sampling, units, timestamps, and pipelines? | Comparing measurement differences rather than system behavior |
| **Sample size** | Enough samples to evaluate rates and p95/p99? | Low request counts produce noisy swings |

Strive to **keep factors equivalent while varying only the investigated factor**. Perfect controls are not always available: when only region A fails and region B is a comparison candidate, the two regions may differ in traffic, dependencies, or config. Document remaining differences rather than omitting them from reports.

### 2.3. Comparison Cohorts Can Also Get "Contaminated"

If the canary saturates a shared DB, stable slows down too. Treating stable as "normal" then **underestimates** the canary's true impact. A slow shared provider can cause errors in both cohorts, so comparing by version fails to distinguish a provider incident.

This phenomenon is **spillover/interference**. Ask:

- Do both cohorts share any easily saturated resource?
- Does the canary increase retries, fan-out, or queueing that degrades stable?
- Did traffic shifting or autoscaling during the incident alter cohort distributions?
- Is stable truly unexposed to the suspected change, or were some requests misrouted?

If the comparison cohort is affected, choose another comparison source, describe impact in terms of shared resources, or mark results inconclusive. Never declare "no problem" just because two cohorts match when **both degraded together**.

## 3. Reading Differences in Numbers: Rates, Volume, and Time

### 3.1. Metric Tables Must Include Numerators and Denominators

Suppose in the same 10-minute window:

| Cohort | Successes in Window | Eligible Journeys Evaluated | Success Rate |
| --- | ---: | ---: | ---: |
| Canary A | 840 | 1,000 | **84.0%** |
| Stable B | 3,948 | 4,000 | **98.7%** |

Success rate difference:

```text
84.0% - 98.7% = -14.7 percentage points
```

Canary is **14.7 percentage points** lower than stable, not "14.7% relatively lower." For relative reduction, you must divide by 98.7% and state the formula explicitly. Also show **failure counts**: A had 160 unsuccessful cases and B had 52, even though B had four times as many journeys.

Pay attention to "eligible for evaluation": for asynchronous checkout, select a cohort that started early enough to be observed through its completion deadline, or use a start-time normalized SLI. Still-pending transactions must not automatically become "successes"; in some SLIs, exceeding the deadline counts as failure.

### 3.2. Compare Over Time to Avoid Confusing Baseline Differences

Two cohorts may already differ beforehand. For instance, older mobile clients may normally have a slightly lower completion rate than web; without pre-incident data, an existing difference is easily mistaken for an incident effect.

A straightforward approach is comparing **each group's before–after change**, then taking the difference of those changes. Hypothetical numbers:

| Cohort | Pre-Rollout | Post-Rollout | Change |
| --- | ---: | ---: | ---: |
| Canary-eligible A | 99.2% (992/1,000) | 84.0% (840/1,000) | **−15.2 percentage pts** |
| Stable B | 99.0% (3,960/4,000) | 98.7% (3,948/4,000) | **−0.3 percentage pts** |

The *difference-in-differences* (DiD) is:

```text
DiD = (84.0 - 99.2) - (98.7 - 99.0)
    = -15.2 - (-0.3)
    = -14.9 percentage points
```

This is an **estimate of how much more A changed compared to B**. It helps strip out shared fluctuations, yet is **not automatically a causal effect**. Causal interpretation requires strong assumptions: absent the suspected change, both cohorts would have followed similar trajectories (*parallel trends*), no spillover between groups, no concurrent shock affecting only A, and stable cohort composition.

In this example, **A was tagged as canary-eligible prior to rollout**. Pre-rollout, both A and B ran stable; post-rollout, only A received the new version. If you instead defined A as "requests that ran v4.6," cohort A would not meaningfully exist pre-rollout, breaking before–after consistency. Therefore, use a stable assignment ID or pre-defined cohort.

### 3.3. When Should You Not Rely on DiD?

Do not treat a formula as strong proof when:

- Pre-incident baseline data is missing or pre-incident trends diverge.
- Release rollout coincides with region failover, traffic-source shifts, or payment-method changes.
- Stable also suffers errors via shared DB/provider, ceasing to be an unaffected control.
- Sample sizes are tiny, segments were cherry-picked after seeing errors, or instrumentation changed in the release.
- The measured signal is a rate over completed requests while timed-out/pending requests are missing from the sample.

In those cases, describe **observed differences**, check confounders, and rely on traces, logs, configuration diffs, and post-mitigation behavior. Quantitative causal estimation is not required during an emergency.

### 3.4. Do Not Ignore Statistical Reliability

A 50% error rate across two requests differs from 5% across 20,000 requests. When cohort sizes differ sharply or error rates are low, always display **counts and rates**, pick windows with enough samples, and review prior variability.

Confidence intervals or statistical tests can help when sampling assumptions hold. However, in distributed systems requests are not always independent (multiple retries from one user or many requests hitting one instance). Any confidence interval must state the **unit of analysis**, sampling method, and potential correlation across observations. Never declare "certain" simply because one group's chart looks cleaner.

## 4. Inspecting the Same Issue Across Observability Layers

Success metrics only tell you **who is affected**. To understand **why**, find where the two cohorts' behaviors start diverging.

| Layer | A/B Comparison to Run | Supporting Signal |
| --- | --- | --- |
| **User journey** | Final completion rate, abandonment, timeouts, client retries | Failures concentrated at payment confirmation, not browsing |
| **API entrypoint** | Route, status codes, p95/p99, RPS, concurrency | A slow on `POST /checkout`; B steady |
| **Traces** | Longer spans, call counts, critical path, which edge fails | A waits longer than B to acquire `payment-adapter` connection |
| **Service/resources** | Connection pools, queues, CPU, GC, locks, saturation | Pool wait up in A while provider RTT stays flat |
| **Downstream** | Latency and errors of DB, broker, third-party provider | Provider responds fast once request is actually sent |
| **Changes** | Release/config/flag/routing present only in A | New release lowers pool limit; timing matches |
| **Negative control** | Journey not traversing suspected dependency | Product browsing healthy in both A and B |

### 4.1. Compare Equivalent Requests Instead of Cherry-Picking Traces

One error trace from A and one good trace from B are not representative. Gather **a set** of requests matching route, payment method, region, client type, and time window, including both successes and failures per group where available.

When reading traces, keep in mind:

- A slow parent span may just be **waiting downstream**; inspect child spans and wait phases before assigning cause.
- Parallel spans overlap; you cannot sum all child span durations to get total latency.
- Traces may be sampled differently across versions; missing spans do not prove no call was made.
- Retries multiply span counts without multiplying journeys; measure **attempts per logical operation**.
- Requests failing before server logging may appear only in client telemetry.

If both A and B have high p95 yet user success drops much more in A, the issue may lie in timeout thresholds/clients or a dependency branch unique to A. Conversely, if p95 is similar while A has more business failures, inspect business outcomes and error types instead of chasing latency.

### 4.2. Consistent Cohort Metrics

The Prometheus examples below are illustrative. Adjust metric/label names to your actual system; use only when each request is accurately tagged with `region` and `cohort` upon ingress.

```promql
# HTTP 5xx rate by cohort over 5 minutes
sum by (region, cohort) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, cohort) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Both sides retain `region` and `cohort` labels so division aligns label sets properly. If a cohort has no 5xx series, the division may return **no series** instead of 0; implement controlled zero-filling or inspect raw counts rather than equating missing with zero. The 5xx metric misses business failures, client abandonments, and pending states.

```promql
# p95 latency by cohort, assuming classic histogram in seconds
histogram_quantile(
  0.95,
  sum by (le, region, cohort) (
    rate(http_server_duration_seconds_bucket{
      service="checkout-api",
      route="/checkout"
    }[5m])
  )
)
```

Examine request counts alongside p95. Never average A's p95 and B's p95 to get a combined p95; merge histogram buckets properly and recompute the quantile. With small sample counts, p95 stability is very low.

```promql
# Requests per minute by cohort to inspect denominators and traffic shifts
60 * sum by (region, cohort) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout"
  }[5m])
)
```

Note: HTTP stats use **requests** as the unit. If users retry or clients time out, request count does not equal logical checkouts. To measure journeys, design completion/latency metrics by cohort start time and business success definition; never infer business success from HTTP status alone.

### 4.3. Combine Business SLIs with Technical Metrics

For asynchronous flows, initiated, completed, failed, pending, and overdue orders should be tracked by the same cohort. For example, dashboards might show identical HTTP 202 rates for A and B while A accumulates many orders stuck `pending` past SLA. In that case, API charts hide the primary symptom.

Define a **start-time cohort** measurement: checkouts initiated in window T, observed through completion deadline; eligible count is the denominator, on-time completions are the numerator. This avoids bias from counting only "completed transactions" while omitting still-pending ones.

Avoid exposing order IDs, PANs, payment tokens, emails, or personal data on widely accessible dashboards. Use protected correlation identifiers and proper access controls.

## 5. A/B Diagnostic Workflow in an Incident

```mermaid
flowchart TD
    A[Detect broken journey] --> B[Measure impact and severity via user SLI]
    B --> C[Define exposure and cohort A]
    C --> D[Select sufficiently equivalent cohort B]
    D --> E{Is B truly healthy and free of spillover?}
    E -- No/unclear --> F[Pick another control or note limits]
    F --> D
    E -- Yes --> G[Compare user outcomes, counts, errors, latency]
    G --> H[Compare before/after; check workload and telemetry]
    H --> I[Traces, logs, config diff to locate divergence point]
    I --> J[Formulate hypotheses with predictions and refutations]
    J --> K[Apply safe mitigation per IC/runbook]
    K --> L[Monitor A, B, and overall impact]
    L --> M[Reconcile final states and verify recovery]
```

This workflow can iterate or shortcut based on severity; **mitigation does not have to wait for every diagnostic step to finish**. For spreading incidents, the IC can trigger a vetted safe rollback while others monitor cohorts and preserve evidence.

### Step 1. Write an Impact Statement Identifying the Cohort

Example: "Since around 15:03, on-time checkout completion dropped in canary-eligible cohort A in region A, while stable cohort B on the same route and payment method has not shown similar degradation. Impact in other regions is not yet determined."

Mark **verified**, **estimated**, and **unknown** parts. Do not infer SEV level from a generic threshold; follow organizational severity policy.

### Step 2. Choose Exposure and Comparison Set

If suspecting release v4.6, group by assignment made prior to serving requests, not by success/failure outcomes. Record rollout percentage, sticky routing, feature flags, and whether requests can switch serving paths. Compare input characteristics; if A receives high-value orders while B gets small ones, stratify further or document comparison limits.

### Step 3. Verify B Is Truly Healthy

Measure business success, errors, p95, backlog, and anomalies across before–after T0. B looking healthy on HTTP while holding queued pending work is **an unreliable control for business success**. Check shared dependencies and indirect effects from A.

### Step 4. Compare Same Window and Account for Confounders

Check per-cohort rates/counts over equivalent windows. Place event times and deploy effective times on the same timeline; check log ingest lag, trace sampling, resource limits, and autoscaling. Retain unchanged metrics as evidence too, without turning "no logs seen" into "no errors" when data is missing.

### Step 5. Locate Divergence Point, Then Write Hypotheses

Example:

> If v4.6 causes `payment-adapter` connection pool waits in cohort A, then cohort A will show higher acquire time and pending wait than B, while actual provider processing time after connection acquisition will not rise proportionally. If pool metrics are unchanged in A while provider RTT rises simultaneously in both A and B for the same payment method, this hypothesis weakens.

Crucially, hypotheses must carry **differentiating predictions** and **weakening conditions**. A difference between A and B narrows the mechanism; it does not automatically prove the release caused it.

### Step 6. Pick Mitigation and Measure Post-Action Impact

If evidence suffices and runbooks permit, the IC may pause rollout, roll back canary, or disable a feature flag. Evaluate schema compatibility, impact on in-flight transactions, idempotency, rate limits, and capacity when shifting traffic to stable. Never dump all of A's traffic onto B if B lacks headroom.

After mitigation, monitor both cohorts: did A recover, did B suffer load/errors from shifted traffic, and are pending states clearing? When needed, check a negative control trend to spot broader issues.

## 6. Hypothetical Case Study: Only the Canary Checkout Cohort Times Out

> **All version names, timestamps, and metrics below are hypothetical**, used as an exercise in cohort comparison. Do not treat as real operational baselines.

### 6.1. Architecture and Rollout

A platform has the checkout flow: web → API gateway → `checkout-api` → `payment-adapter` → payment provider; orders record state and notify users after confirmation succeeds.

```mermaid
flowchart LR
    U[Web checkout] --> R{Routing assignment}
    R -- A: canary --> CA[checkout-api v4.6]
    R -- B: stable --> CB[checkout-api v4.5]
    CA --> PA[payment-adapter canary pool]
    CB --> PB[payment-adapter stable pool]
    PA --> P[Shared payment provider]
    PB --> P
    CA --> O[(order state)]
    CB --> O
```

The router splits traffic using **stable assignment**, with cohort A at roughly 20% and cohort B at roughly 80% across the same route, region, client, and payment method mix. Before rollout, **both cohorts ran v4.5**; after rollout at **15:00**, A moved to v4.6 while B stayed on v4.5.

Around **15:03**, A's on-time checkout completion rate drops; aggregate alerts only fire at **15:08** because A is a small slice of total traffic. Provisional T0 is logged as 15:02–15:04 from per-cohort SLIs. The Incident Commander activates per actual impact and organizational policy.

### 6.2. Outcome and Difference Table

Assume checkout cohorts have matured long enough to observe business outcomes:

| Phase | Cohort | Eligible Checkouts | Completed On Time | Rate |
| --- | --- | ---: | ---: | ---: |
| **Before** | A canary-eligible (still v4.5) | 1,000 | 992 | 99.2% |
| **Before** | B stable (v4.5) | 4,000 | 3,960 | 99.0% |
| **After** | A canary (v4.6) | 1,000 | 840 | 84.0% |
| **After** | B stable (v4.5) | 4,000 | 3,948 | 98.7% |

In the post-rollout window, A's rate is **14.7 percentage points** below B. Looking at before–after shifts, A dropped **15.2 percentage points** while B dropped **0.3 percentage points**; the difference of those differences is **−14.9 percentage points**. This is a strong signal to **focus on what differs between the two groups**, assuming stable assignment and traffic characteristics.

The team also compares:

| Hypothetical Telemetry | Cohort A Post-Rollout | Cohort B Post-Rollout |
| --- | ---: | ---: |
| Checkout API p95 | 6.2 s | 0.9 s |
| HTTP 5xx rate | 10.0% | 0.5% |
| p95 `payment-adapter` connection wait | 4.8 s | 0.06 s |
| p95 provider RTT once connected | 0.24 s | 0.23 s |
| Capacity-normalized checkouts/sec | Within expected limits | Within expected limits |

Note that HTTP 5xx failures **do not equal** total business non-completions: client timeouts and pending transactions may not appear as 5xx. End-to-end completion remains the primary impact measure.

### 6.3. Three Competing Hypotheses

| Hypothesis | Predicted If True | Weakening Evidence |
| --- | --- | --- |
| **H1: pool misconfiguration in canary** | A waits long on connection pool; B does not; provider RTT once connected stays healthy | Pool acquire in A is normal; errors happen before payment step |
| **H2: payment provider degraded** | For the same payment method, both A and B show rising provider latency or errors | Provider RTT in B is fine; A mainly waits on internal pool before sending |
| **H3: cohort A has harder transactions** | A differs from B in payment method/order size/client mix, predating the rollout | Fixed assignment, similar input mix, and pre-rollout A matches B |

First checks are per-version pool dashboards, sample traces of matching request types, and the release config diff. Do not create extra real payments or blindly raise retries/timeouts to "test."

### 6.4. Conclusion Within Evidence Limits

By **15:13**, traces show A waiting on connection pool acquisition while post-connection provider calls remain as fast as B's. Config diff confirms `payment-adapter` canary connection limit dropped from **80 to 8** per instance in the new release; per-instance traffic matched pre-rollout levels. Pending acquire request metrics also rose in A, matching pool contention.

The team has grounds to **prioritize H1**: the difference sits right at the changed component, has a technical mechanism, a solid stable control, and no general provider RTT jump. H2 and H3 weaken with current data, though we do not declare "100% certain" or blame the individual who deployed.

### 6.5. Safe Mitigation and Monitoring Both Groups

At **15:16**, the Incident Commander chooses to **roll back canary only** to a known-safe config/version per runbook. Operations verifies compatibility, records effective timestamp, and checks B's capacity if routing shifts traffic. Communications updates user impact and hypothesis certainty.

From **15:20–15:30**, hypothetically A's success rate returns to around **99.0%**, pool wait drops, and B stays near baseline without abnormal load spikes. The team continues inspecting backlog, indeterminate transactions, idempotency, and business completion times. Recovery is confirmed only when **both A and B** meet user outcome criteria and residual impact falls within agreed bounds.

Recovery after rollback **supports an association with the canary change**, without proving the full causal story if other variables shifted concurrently. Post-incident questions include: why the pool limit dropped that low, why capacity/canary guardrails did not catch it earlier, and how rollbacks avoid sudden load spikes on stable.

## 7. How to Communicate Cohort-Scoped Findings

When only one cohort is failing, specify **who is affected** to avoid alarming messages like "the entire payment system is down." Conversely, never dismiss an outage from an aggregate dashboard as "only 2% errors so minor" when an affected cohort suffers high failure rates.

**Hypothetical update at 15:11:**

> Since around 15:03, a subset of web users served by the checkout canary cohort in region A has experienced timeouts or incomplete checkouts. The stable cohort on the same journey has not shown similar degradation at this observation time. The team is cross-checking traces, connection resources, and release changes to isolate the cause; no final conclusion yet. The Incident Commander is coordinating mitigation and continuing to update on impact.

**Hypothetical update at 15:31:**

> After restoring the canary cohort to a known-safe configuration, checkout completion rate in that group returned near baseline; the stable group remains healthy. The team continues reconciling pending transactions and monitoring stability before confirming full recovery. Current data supports connection pool limits in canary as a direct contributing factor.

Updates must distinguish **observed**, **inferred**, **acted upon**, and **still to be verified**. Do not share user identifiers or payment details in shared incident channels.

## 8. Cohort Diagnostic Traps

| Trap | Why It Distorts Conclusions | Remedy |
| --- | --- | --- |
| Picking control only because "no alert" | Alerts may lack coverage or have different thresholds | Verify B's business SLI, sample count, backlog, and telemetry |
| Grouping by error then explaining error by group | Outcome-dependent grouping creates circular reasoning | Split by independent exposure: assignment, version, region, flag |
| Conflating requests with logical operations | Retries inflate request counts without more users/orders | Define units and measure attempts per operation |
| Reading aggregates only | Small severely broken cohort hidden by large healthy cohort | Inspect totals alongside meaningful segments |
| Assuming A/B difference is the release | A and B may differ in client, traffic, provider, or config | Verify equivalence, before–after trends, and mechanism evidence |
| Stable shares a common DB/provider | Spillover slows B alongside A, reducing contrast | Check shared dependencies and add another comparison source |
| Picking one error trace from A and one good trace from B | Purposeful sampling creates bias | Sample equivalent requests, both pass/fail; cross-check metrics |
| Window too short or not "matured" | Pending cases lack final state; p95 fluctuates | Use matured windows/SLIs, counts, and baselines |
| Metric labels or sampling changed by version | Difference is purely instrumentation | Check sources/labels; corroborate via logs, traces, business state |
| Averaging p95 across cohorts | Invalid percentile arithmetic | Merge histogram buckets before recomputing quantile |
| Shifting A onto B without checking capacity | Mitigation saturates stable | Analyze load, routing, guardrails, and traffic-shift limits |
| Declaring root cause right after rollback | Concurrent variables or other triggers may exist | Record confidence, mechanism, and postmortem verification items |

## 9. Roles in Incident Command and Post-Incident Improvement

When investigating multiple cohorts, each role needs to know how to use comparison data:

| Role | Key Output |
| --- | --- |
| **Incident Commander** | Per-cohort and total impact, mitigation priority, change owners, recovery decision |
| **Investigator** | A/B definition, equivalence check, metrics/traces/logs, hypotheses with predictions and confounders |
| **Operations/Remediation lead** | Rollout/rollback readiness, shared capacity, compatibility, guardrails, transaction safety |
| **Communications lead** | Accurate description of affected cohort, verified facts, actions, and certainty |
| **Scribe** | Timeline, assignment rules, data windows, counts/rates, cohorts checked, and post-action results |

Small teams may combine roles; keep production change authority and the decision channel explicit. Cohort observations can run in parallel, while traffic shifts or rollbacks must be coordinated to prevent conflicting changes.

A blameless postmortem should document technical conditions exposing cohort A, the detection path, and observability limits. Improvements fitting this case study include: per-cohort metrics, synthetic checkouts comparing outcomes, canary thresholds on business SLIs and pool wait, release checks on connection limits, rollback playbooks, and drills where stable absorbs shifted traffic pressure.

Never leave "individual misconfigured a setting" as the final explanation. Ask why the system allowed an unsuitable config to reach production without guardrails catching it promptly.

## 10. On-Call Checklist for Live Shifts

- [ ] Defined the broken journey, business outcome, scope, and severity per policy.
- [ ] Defined cohort A by **outcome-independent exposure** and recorded assignment rules.
- [ ] Selected B with matching route, region, or equivalent conditions; documented uncontrolled differences.
- [ ] Verified B is actually healthy via business SLI, latency, errors, backlog, and sample count.
- [ ] Checked shared resources/dependencies and risk of spillover between A and B.
- [ ] Recorded numerators, denominators, cohort formation timing, and a window long enough for final outcomes.
- [ ] Compared A/B concurrently, plus before–after trends and traffic/capacity.
- [ ] Verified instrumentation, labels, clock skew, missing data, sampling, and trace representativeness.
- [ ] Located divergence point via metrics, traces, logs, and config diffs, stating hypothesis refutation signals.
- [ ] Before mitigation, verified owner, authority, guardrails, rollback path, and remaining group capacity.
- [ ] Post-action, verified **both A and B** by end-to-end outcomes, backlog, and indeterminate transactions.
- [ ] Documented inference limits, decisions, timeline, and improvements for postmortems/runbooks/drills.

## 11. Self-Check Exercises

**Exercise 1 — Is the control truly equivalent?** Web checkout in region A has 15% errors; mobile in region B has 1% errors. Can we conclude "the web client causes the errors"?

**Hint:** Not yet. The two groups differ in both channel and region, and may differ in payment provider, network latency, and user base. Compare web vs. mobile within the same region or the same channel across both regions, adding payment method and version segments if available.

**Exercise 2 — Stable starts slowing down alongside canary.** After rollout, A's p95 jumps to 7 s while B's rises from 0.9 to 2.1 s. Why should B not be treated as a "completely healthy group"?

**Hint:** Both may share load on a DB/queue/provider; A's retries can also slow B down. Inspect shared-dependency saturation, B's baseline, a negative control, and external comparison sources.

**Exercise 3 — Before–after comparison.** Cohort A goes from 99% success pre-rollout to 90% post-rollout. Cohort B goes from 98% to 96%. What is the difference-in-differences for A vs. B?

**Hint:** A dropped 9 percentage points, B dropped 2 percentage points, so DiD equals **−7 percentage points**. This carries causal meaning only if parallel-trend, equivalence, and no-spillover assumptions are reasonable.

**Exercise 4 — Request-counting mistake.** One user retries checkout four times, generating four HTTP 5xx entries. Should this count as four failed users or one incomplete journey?

**Hint:** Depends on metric purpose: HTTP request failure counts four responses, while user journey failure should tie attempts to one logical operation/valid user. Define numerator/denominator explicitly and check final business state.

**Exercise 5 — Cohort-based mitigation.** Canary A is failing while stable B serves 80% of traffic. The team wants to shift all of A onto B immediately. What must be checked?

**Hint:** B's capacity and saturation under added load, impact on in-flight requests, schema/message compatibility, idempotency, guardrails, and operational authority. Monitor SLIs for **both A and B** after shifting.

**Exercise 6 — Is it recovered?** After rollback, HTTP 5xx for both A and B is near 0, yet several hundred A transactions remain `pending`. Can the incident be closed?

**Hint:** Not enough yet. Inspect workers/queues, business deadlines, final transaction states, duplicate-payment risks, or lost notifications; verify user outcomes and backlogged items per runbook before declaring full recovery.

---

**Remember:** Comparing an affected cohort against a healthy cohort is a powerful diagnostic tool when **cohorts are defined independently of outcome, sufficiently equivalent, and measured identically**. Examine impact scale, before–after differences, technical divergence points, and shared-dependency spillover risks. Use findings to prioritize safe mitigation in Incident Command, verify recovery by user journey, and improve systems through blameless postmortems.
