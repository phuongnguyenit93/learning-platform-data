# Setting Safety Stop Conditions Before Concluding Business Impact

An A/B test may show that a new variant increases conversion rate, revenue, or feature usage. However, positive business metrics do not mean the experiment is safe. The variant might simultaneously increase payment failures, prolong response times, cause data loss, create duplicate transactions, or harm a specific customer segment. Waiting solely for full sample size to evaluate the primary metric allows ongoing harm while the experiment continues running.

Therefore, before launching an experiment, define **safety stop conditions** independent of business efficacy criteria. These conditions determine when to pause participant enrollment, disable the variant, roll back behavior, or trigger an incident process. The goal is to limit impact before analyzing whether the variant performs better.

## Learning Objectives

After this lesson, learners can:

1. Distinguish business efficacy metrics from safety/guardrail metrics.
2. Set absolute thresholds, relative degradation thresholds, and time/sample conditions.
3. Identify critical events requiring an immediate stop even before reaching statistical sample size.
4. Detect sample ratio mismatch, telemetry failures, misgrouping, and cross-cohort data leakage.
5. Choose the right action: pause enrollment, disable treatment, roll back feature flag or deployment, and open an incident.
6. Monitor safety continuously without drawing false A/B efficacy conclusions from repeated statistical checks.
7. Write a runbook with owner, thresholds, response times, and required evidence.

## 1. Why Are Safety Stop Conditions Needed?

### 1.1. Efficacy Metrics Do Not Represent All Risk

Suppose a new checkout test has two groups:

- **Control:** current checkout flow.
- **Treatment:** new checkout flow.

The primary metric may be order completion rate. Guardrails may include payment failure rate, duplicate order rate, p95 latency, HTTP 5xx errors, and complaint rate. Treatment might encourage more users to start checkout while also increasing failed transactions. Looking only at the primary metric could lead a release team to expand a harmful variant.

| Metric type | Question | Example |
| --- | --- | --- |
| **Primary metric** | Did the experiment achieve the main business goal? | Checkout completion rate, revenue per user, sign-up rate |
| **Secondary metric** | What else did the variant affect? | Average order value, page views, completion time |
| **Safety guardrail** | Is there evidence of harm or system unsafety? | Payment failures, duplicate transactions, 5xx, crashes, p95 latency, data loss |
| **Operational guardrail** | Does infrastructure still have serving capacity? | CPU, memory, queue lag, DB connections, error budget |
| **Data-quality guardrail** | Is experiment data still trustworthy? | Sample ratio mismatch, missing exposure events, assignment leakage |

The primary metric answers whether the goal improved; safety guardrails answer whether the experiment can continue without exceeding acceptable risk. Both metric sets must be designed upfront and evaluated independently.

### 1.2. Do Not Wait for Full Sample Size to Handle Critical Incidents

Efficacy analysis typically requires sufficient participants, observation time, and pre-defined statistical methods. Safety stop conditions can trigger much sooner. For example:

- A single transaction recorded with the wrong amount or data leaked across two tenants can justify stopping immediately.
- A spike in payment error rates in treatment may require pausing before the primary metric reaches target sample size.
- If telemetry is lost, never assume the system is safe just because dashboards show no errors.

Never wait for the primary metric's p-value or an end-of-test report to react to operational risk. Safety is a gate permitting continuation, not an appendix to efficacy conclusions.

### 1.3. Stopping an Experiment Does Not Mean Treatment Is Less Effective

When a guardrail is breached, the first priority is protecting users and the system. Statistical efficacy results may lack sufficient sample size or become invalid after an early stop. Clearly record a status like `STOPPED_FOR_SAFETY`; do not label it `TREATMENT_LOSES` without supporting analysis.

## 2. Designing Guardrails Before Launch

### 2.1. Identify Risks Along the Business Flow

Start from the user journey and modified dependencies. For checkout, trace through:

1. Page load and cart retrieval.
2. Price, tax, promotion, and shipping calculation.
3. User authentication and permission checks.
4. Order creation and inventory reservation.
5. Calling the payment provider.
6. Persisting state, publishing messages, and sending notifications.

Each step can produce a distinct failure mode. Guardrails must measure in the right place: payment failures should not rely solely on API HTTP 200 status; duplicate order creation requires checking idempotency or reconciling order IDs; inventory requires checking quantity discrepancies; permissions require checking cross-tenant access events.

### 2.2. Choose Analysis Unit and Denominator

Every guardrail must have a clear definition:

- **Unit:** user, tenant, session, request, order, payment attempt, or transaction.
- **Numerator:** number of errors or violation events.
- **Denominator:** eligible requests, submitted payment orders, exposed users, or completed transactions.
- **Time window:** 1 minute, 5 minutes, 1 hour, 1 day, or business cycle.
- **Segmentation:** treatment/control, region, client version, tenant tier, route, or payment provider.

For instance, payment failure rate should be divided by valid payment attempts, not total page views. If treatment receives traffic with different characteristics than control, comparing rates with mismatched denominators can mislead decisions.

### 2.3. Make Guardrails Actionable

A useful guardrail answers three questions:

1. **When is it breached?** Explicit quantitative threshold or specific event.
2. **Who must act?** Designated owner and on-call responder.
3. **What to do on breach?** Pause enrollment, disable treatment, roll back, open an incident, or investigate before proceeding.

A metric like "monitor user experience" is too vague. Turn it into "p95 latency of `POST /checkout` in treatment must not exceed control by more than 15% over a 10-minute window with at least 500 requests per group"; actual values must come from the service's SLO, baseline, and real risk profile.

### 2.4. Classify Severity Levels

| Level | Meaning | Typical action |
| --- | --- | --- |
| **Critical** | May cause data loss, unauthorized access, severe transaction errors, or security breaches | Immediately stop treatment/affected flow, open incident, and investigate |
| **High** | Guardrail breaches threshold with clear user or SLO impact | Pause enrollment/promotion, reduce exposure, or disable treatment per runbook |
| **Warning** | Negative trend not yet crossing stop threshold | Hold current ratio, increase monitoring, investigate, and do not expand |
| **Data integrity** | Grouping or measurement data is unreliable | Pause conclusions; optionally pause experiment until data is verified |

Severity should reflect impact, reversibility, and blast radius. A severe security flaw does not need multiple occurrences; a minor latency fluctuation may require minimum sample count and time to avoid reacting to random noise.

## 3. Categories of Safety Stop Conditions

### 3.1. Transaction and Data Correctness

This category usually carries high severity:

- Transactions recorded with incorrect amounts, currencies, or statuses.
- Duplicate orders, payments, refunds, or published messages.
- Lost, overwritten, or corrupted data.
- Cross-tenant or cross-user data mixing or unauthorized reads.
- Migrations preventing the old version from reading written data.
- Out-of-balance accounts, inventory, or ledgers.

For high-consequence events, stop conditions can trigger on a single verified case. Distinguish real events from test data, valid retries, or external system errors, but do not let verification drag on while impact spreads.

### 3.2. Security and Privacy

Stop conditions may include:

- A user accesses resources belonging to another tenant.
- Responses contain sensitive data not belonging to the recipient.
- Tokens, sessions, or credentials are exposed.
- Authorization is bypassed by treatment.
- Logs/traces capture data beyond policy limits.
- Canary/A/B cohorts expose internal features or preview endpoints to unauthorized users.

Never wait for high event counts on authorization bugs or serious data leaks. Halt the affected scope, preserve evidence, and follow the incident/security response process.

### 3.3. Reliability and Technical Experience

Common guardrails:

- HTTP 5xx, timeouts, and failed request rate.
- Crashes, restarts, OOMKills, or client errors.
- p95/p99 latency and workflow completion time.
- Retry rate, open circuit breakers, or connection resets.
- Abnormal request rejection rates.
- Service error budget burn rate.

Distinguish shared impact from treatment-specific impact. If both control and treatment spike in errors due to an infrastructure outage, the variant is not solely to blame. However, if the service breaches SLOs or faces widespread impact, stopping the experiment may still be warranted to shed load and handle the incident.

### 3.4. Capacity and Dependencies

A variant may increase query volume, response payload size, or downstream call counts. Monitor:

- CPU throttling, memory pressure, and OOMs.
- Database connections, query latency, lock waits, and replication lag.
- Queue backlog, consumer lag, and retry/dead-letter rates.
- Cache misses, cache stampedes, and object storage throughput.
- External provider API quotas/rate limits.
- Network egress, bandwidth, and connection counts.

Stop conditions should tie to defined capacity budgets rather than standalone CPU percentage. For example, database connections reaching 90% of pool capacity across consecutive windows may signal stopping treatment expansion before pool exhaustion.

### 3.5. Experiment Data Quality

An experiment is no longer trustworthy if:

- Sample ratio between control and treatment deviates abnormally from expected allocation.
- Exposure events are missing or logged multiple times.
- Users/tenants are assigned to both groups in the same experiment when mutual exclusion is required.
- Assignments flip unexpectedly across sessions or requests.
- Tracking/analytics pipelines lag or drop data.
- Treatment and control use different measurement versions.

These are not always direct user-harm incidents, yet they are stop conditions for **efficacy conclusions**. Depending on risk, serving may continue while enrollment/analysis pauses until assignment and telemetry recover.

### 3.6. Subgroup Harm Masked by Averages

A variant can be safe for most users while causing severe errors for a specific subgroup, such as:

- A region or older app version.
- Tenants with large data volumes or custom configurations.
- Users paying via a specific payment method.
- Groups with specific accessibility or language needs.

Segment guardrails across key risk dimensions. Never look only at system-wide totals because high volume in normal segments can mask failures in smaller groups.

## 4. Building Stop Thresholds

### 4.1. Absolute Thresholds

Absolute thresholds set limits that must never be crossed regardless of control performance. Examples:

- Zero tolerance for miscalculated transaction amounts.
- Zero tolerance for cross-tenant data access.
- Endpoint 5xx rate must not exceed published SLOs.
- Queue lag must not exceed what can recover before business deadlines.

Absolute thresholds suit mandatory safety or SLO requirements. Define measurement methods and authoritative data sources clearly.

### 4.2. Relative Degradation Thresholds

Relative thresholds compare treatment against control or baseline:

$$
\text{Relative change} = \frac{M_T - M_C}{M_C} \times 100\%
$$

Where $M_T$ is treatment's metric value and $M_C$ is control's. For "lower is better" metrics like latency or error rate, positive values indicate degradation when treatment is higher than control.

Example: control p95 latency is 200 ms and treatment is 240 ms:

$$
\frac{240 - 200}{200} \times 100\% = 20\%
$$

If approved policy caps maximum regression at 10%, a 20% increase breaches the threshold. Still inspect sample count, time window, request distribution, and load differences between the two groups.

### 4.3. Combining Threshold, Duration, and Sample Size

An operational stop condition may require all three conditions:

1. Metric breaches the threshold.
2. Condition persists across consecutive windows or a minimum duration.
3. Minimum sample count is reached to avoid reacting to a handful of anomalous requests.

Illustrative example:

```text
IF treatment_5xx_rate > control_5xx_rate + 1 percentage point
AND treatment_requests >= 500
AND condition persists for 2 consecutive 5-minute windows
THEN pause treatment enrollment and alert on-call
```

These numbers only illustrate syntax. Never copy them directly to production without checking SLOs, baselines, traffic volume, severity, and error-detection capability. For critical events like data leaks or corrupted transactions, do not wait for sample minimums or two consecutive windows.

### 4.4. Thresholds for Critical Events

Some conditions should trigger immediately:

| Event | Stop condition |
| --- | --- |
| Cross-tenant data exposure | One verified case |
| Incorrect transaction amount or damaging duplicate write | One verified case or incident threshold per policy |
| Secret/token leak caused by treatment | One verified case |
| Irrecoverable data loss | One verified case |
| Mandatory compliance breach | Per organizational triggers and process |

For critical events, prioritize containment and evidence preservation. Root cause analysis can proceed after stopping the source of impact.

## 5. Statistical Monitoring Without False Stops from Noise

### 5.1. Separating Safety Monitoring from Efficacy Testing

The primary metric determines whether treatment improves outcomes. Repeatedly peeking at p-values and stopping as soon as statistical significance appears without proper sequential methods increases false-positive probability.

Safety monitoring has a different goal: quickly detecting unacceptable harm. You can use operational thresholds, windowed checks, alerts, and incident workflows; if using repeated statistical tests on guardrails, choose methods built for sequential monitoring such as alpha-spending, confidence sequences, or pre-defined sequential testing designs.

Never apply one blanket "stop if p-value < 0.05" rule to all safety metrics. Rare metrics fluctuate heavily; critical events require stopping after a single verified case without statistical tests.

### 5.2. Avoiding Peeking and Post-Hoc Threshold Changes

Before launch, document:

- Metric and calculation formula.
- Baseline or control group.
- Warning and stop thresholds.
- Minimum samples, observation windows, and evaluation cadence.
- Statistical method if sequential testing is used.
- Who holds stop authority and post-stop actions.

Never lower thresholds after seeing unfavorable results just to keep a test running, and never loosen thresholds to avoid halting an eagerly awaited release. If changes are needed, document rationale, timestamp, approver, and re-evaluate result validity.

### 5.3. Sample Ratio Mismatch (SRM)

If planned allocation is 50/50 but actual exposures are 65/35, investigate before interpreting results. Causes may include:

- Unstable assignment or flawed randomization.
- One group dropped disproportionately from tracking.
- Uneven impact of bot filters or client versions.
- One variant failing early before logging exposure events.
- Users/tenants shifting between groups.

SRM does not prove treatment is harmful on its own, but warns that experiment data may be biased. Pause efficacy conclusions and check assignment and logging; if users are experiencing impact, also evaluate halting treatment.

### 5.4. Missing or Delayed Telemetry

A dashboard showing zero errors could mean zero errors—or a broken event pipeline. Set guardrails on the measurement system itself:

- Exposure events received relative to eligible requests.
- Ingestion lag and dashboard freshness.
- Completeness of version/cohort tags.
- Count of duplicate events or events missing assignment IDs.
- Health of metrics/logs/traces pipelines.

When critical telemetry goes dark, never keep expanding treatment on the assumption that everything is fine. Pause enrollment or return to Stable until observability is restored.

## 6. Defining Actions When Stop Conditions Trigger

### 6.1. Action Tiers

Not every alert warrants rolling back an entire service. Match actions to risk type:

| Action | When to use | Impact |
| --- | --- | --- |
| **Hold / freeze ramp-up** | Warnings, insufficient data, or extra observation needed | Keeps current percentage; halts further exposure expansion |
| **Pause enrollment** | Need to stop admitting new participants during investigation | Stops assigning new users/tenants; existing participants may stay in treatment depending on design |
| **Disable treatment** | Variant shows regression or safety bugs | New requests fall back to control/Stable per routing/flag policy |
| **Rollback application release** | Bug is in code/deployment or treatment cannot be safely disabled via flag | Reverts workload to previous revision/artifact per runbook |
| **Emergency containment** | Data leak, transaction corruption, security breach, or widespread outage | Blocks flow, restricts access, opens incident, preserves evidence |

Pausing enrollment does not automatically move existing treatment users back to control. To halt exposure completely, disable treatment or change routing/flags. Specify this behavior before running the experiment.

### 6.2. Choosing Stop Scope

Stop scope may be:

- One flag/variant.
- One route or request type.
- One tenant, region, or client version.
- The entire experiment.
- The entire release/service if impact extends beyond the experiment.

Never narrow scope merely to keep aggregate metrics looking good when safety risk threatens to spread. Conversely, do not roll back an entire service if the bug is cleanly isolated to one variant and scoping down safely contains it.

### 6.3. Who Has Authority to Stop?

On-call SRE/Operations engineers or incident commanders must be authorized to execute containment per runbook. Never require waiting for product owner sign-off to shut down a treatment causing severe harm. Product/service owners participate in evaluating next steps, fixing bugs, and reopening experiments once safety is verified.

Emergency stop authority should be separated from rollout expansion authority. Having permission to shut off a feature does not grant permission to ship treatment to 100% of customers.

## 7. Integrating Stop Conditions with Feature Flags and Deployments

### 7.1. Feature Flags as Behavior Switches

If treatment is controlled by a feature flag, runbooks can toggle the flag OFF or set cohort percentage to 0 when guardrails breach. Verify:

- Is the flag read consistently across all replicas?
- What are the cache TTL and propagation delay?
- What is the fallback value if the flag provider loses connectivity?
- Is the OFF code branch genuinely safe?
- Do in-flight requests and background workers stop following the flag?
- Could the flag inadvertently affect the control group or other services?

Disabling a flag does not undo database migrations, emitted messages, committed transactions, or external side effects. If the bug lives in code or infrastructure, roll back the deployment or execute other containment steps.

### 7.2. Distinguishing A/B Assignment from Canary Routing

A/B testing groups subjects to measure variant impact; Canary deployment limits the traffic share or instances receiving a new software version to reduce release risk. Both can work together without being synonymous:

- A/B can run two variants within the same application version via feature flags.
- Canary can route a fraction of requests to a new image without testing business efficacy.
- An A/B experiment may run solely on users already permitted by the Canary release.
- If both router and feature flag split percentages, compute the combined scope to know how many users actually receive treatment.

### 7.3. Safety Controller Pseudocode Example

```text
on_safety_evaluation(experiment):
    if confirmed_critical_security_or_data_event:
        disable_treatment_for_affected_scope()
        open_incident()
        preserve_evidence()
        return STOPPED_FOR_SAFETY

    if telemetry_is_stale_or_assignment_is_invalid:
        freeze_ramp_up()
        alert_experiment_owner()
        return PAUSED_FOR_DATA_QUALITY

    if guardrail_breached_for_required_window_and_sample:
        disable_treatment()
        notify_on_call()
        record_before_after_configuration()
        return STOPPED_FOR_SAFETY

    return CONTINUE_WITH_CURRENT_ALLOCATION
```

This pseudocode illustrates the workflow, not runnable production code. Critical conditions can halt immediately; quantitative thresholds require policy-defined windows and minimum samples. The controller itself needs least-privilege permissions, audit logs, and fail-safe defaults if it or telemetry fails.

### 7.4. Example Guardrail Table for Checkout

| Guardrail | Illustrative threshold | Action |
| --- | --- | --- |
| Incorrect transaction amount | One verified case | Disable treatment immediately, open incident, and reconcile |
| Cross-tenant exposure | One verified case | Halt affected scope immediately, trigger security incident |
| Payment failure rate | 1 percentage point above control across two 5-minute windows with enough samples | Pause/disable treatment per runbook |
| p95 checkout latency | 15% above control continuously for 10 minutes with enough samples | Freeze ramp-up; disable treatment if stop threshold breached |
| Database connections | Exceeds 90% pool across multiple windows or hits hard limit | Stop increasing traffic, reduce/disable treatment, protect dependency |
| Exposure event completeness | Below approved minimum or stale ingestion | Pause conclusions and do not promote |
| Sample ratio mismatch | Deviation exceeds pre-defined SRM test threshold | Pause analysis, investigate assignment/logging |

Thresholds merely illustrate policy structure. Derive actual values from service SLOs, baselines, fault tolerance, severity, and business requirements.

## 8. Monitoring Workflow Throughout an Experiment

### 8.1. Before Opening Traffic

1. Define hypothesis, primary metric, and secondary metrics.
2. List safety/operational/data-quality guardrails.
3. Define randomization unit, exposure event, and denominator.
4. Set warning/stop thresholds, duration, and sample minimums.
5. Assign owner, on-call, stop authority, and reopen approver.
6. Test pause, disable treatment, and rollback actions in staging.
7. Verify dashboards, alerts, telemetry freshness, and audit logs.
8. Confirm rollback does not corrupt data or active workflows.

### 8.2. During the Experiment

- Monitor guardrails split by treatment/control and key segments.
- Watch critical errors in real time rather than waiting for efficacy reports.
- Track sample ratio, exposure completeness, and assignment consistency.
- Hold current allocation when samples are insufficient or warnings appear.
- Never expand when telemetry is stale or dependencies near limits.
- On stop, record timestamp, scope, trigger, actor, and before/after config.

### 8.3. After Stopping

- Confirm treatment no longer receives new requests in the stopped scope.
- Check in-flight users/sessions and background jobs.
- Reconcile data, transactions, queues, and generated side effects.
- Preserve logs, traces, metrics, assignments, and audit events.
- Notify service owner, product, SRE, and stakeholders per incident policy.
- Assess whether remaining experiment data is valid for analysis or must be discarded.
- Reopen only after root cause is fixed, guardrails are re-verified, and a new decision is approved.

## 9. Real-World Scenarios

### Scenario A — Primary Metric Rises While Payment Failures Also Rise

Treatment increases checkout starts by 8%, but payment failure rate exceeds control by 2 percentage points across three consecutive windows with minimum samples met.

**Action:** do not expand treatment. If the pre-defined stop threshold is breached, disable treatment or route traffic back to control per runbook. Save metrics and inspect payment providers, request payloads, retries, and idempotency. Never declare treatment a winner simply because the primary metric rose.

### Scenario B — One Case of Tenant Data Exposure

In treatment, a user views another tenant's data. Conversion rate remains strong and only one report exists.

**Action:** immediately stop treatment in the affected scope, trigger a security incident, preserve requests/traces, and determine the impacted data scope. Do not wait for more samples or statistical tests. After containment, evaluate notification duties and follow organizational policy.

### Scenario C — Slight p95 Increase with Low Sample Count

Treatment shows 12% higher p95 than control, but each group has only 40 requests and no severe errors.

**Action:** hold current share or pause ramp-up per policy; check load, route mix, and telemetry. Do not conclude a definitive regression before meeting minimum sample requirements. If an absolute SLO hard limit is breached, follow absolute rules regardless of small sample size.

### Scenario D — Dashboard Shows Zero Errors Because Event Pipeline Stalled

Exposure and error events fail to ingest for 15 minutes. The dashboard still displays a flat error line.

**Action:** treat this as loss of observability, not proof of safety. Pause enrollment or return treatment to a safe state per policy; restore the pipeline, verify the missing data gap, and exclude incomplete data from efficacy conclusions.

### Scenario E — Sample Ratio Mismatch

Experiment expects 50/50 but exposure logs show 72/28. Treatment still shows higher conversion.

**Action:** pause efficacy conclusions; inspect randomization, identity, deduplication, event loss, and client versions. If assignment bugs cause out-of-scope users to receive variants, stop treatment and fix routing before restarting.

### Scenario F — Kill Switch Fails to Sync Across Replicas

The flag was flipped OFF, yet some Pods continue serving treatment because local caches have not expired.

**Action:** check propagation, cache TTL, and flag provider connectivity. If immediate containment is required, use routing or block at a faster layer; verify every replica and background worker has stopped executing the treatment branch. Never treat a successful flag API update as proof every process received the new value.

## 10. Safety Stop Runbook

| Step | Action | Evidence/Output |
| --- | --- | --- |
| 1. Identify trigger | Alert, report, metric, or critical event | Trigger, timestamp, and data source |
| 2. Assess scope | Variant, route, tenant, region, or whole experiment | Affected scope and severity |
| 3. Containment | Pause enrollment, disable treatment, route to control, or roll back | Post-action flag/router/deployment state |
| 4. Verify | Send test requests, check replicas, traffic, and background jobs | Proof treatment stopped serving new traffic |
| 5. Preserve evidence | Save metrics, logs, traces, assignments, and audit logs | Linked incident/change record |
| 6. Assess impact | Reconcile data, transactions, tenants, and side effects | Impact list and remediation actions |
| 7. Next decision | Fix bug, roll back code, forward-fix, or end experiment | Owner and recorded decision |
| 8. Controlled reopen | Only after guardrail tests and new approval pass | New Change ID or policy revision |

Incident log template:

```text
Experiment ID:
Service / environment:
Control / treatment version:
Safety trigger:
Metric / event / threshold:
Observation window and sample count:
Affected scope:
Action: HOLD / PAUSE / DISABLE / ROLLBACK / INCIDENT
Actor and timestamp:
Approver / incident commander:
Traffic or flag state before / after:
Data and side-effect checks:
Evidence links:
Reopen criteria:
```

## 11. Safety Stop Design Checklist

### Before Experiment

- [ ] Primary metric and business goals are defined separately from safety guardrails.
- [ ] Every guardrail specifies unit, numerator, denominator, window, and segments.
- [ ] Critical events have immediate stop triggers without waiting for sample size.
- [ ] Warning/stop thresholds derive from SLOs, baselines, and risk levels.
- [ ] Sample minimums, observation windows, and sequential methods (if needed) are set.
- [ ] Checks exist for SRM, exposure completeness, assignment, and telemetry freshness.
- [ ] Owner, on-call, stop authority, and concrete actions are assigned.
- [ ] Pause, disable, rollback, and propagation have been tested.
- [ ] Data, migrations, queues, and side effects upon stopping treatment are assessed.

### During Experiment

- [ ] Monitor treatment and control separately.
- [ ] Segment by region, tenant tier, client version, and critical flows.
- [ ] Never increase exposure during warnings, low samples, or stale telemetry.
- [ ] Stop immediately upon verified critical events.
- [ ] Log actor, trigger, scope, timestamp, and before/after state.

### After Stopping

- [ ] Treatment receives no new traffic outside permitted scope.
- [ ] Data and side effects are reconciled.
- [ ] Evidence is preserved per retention policy.
- [ ] Efficacy results are marked inconclusive if data is invalid.
- [ ] Clear criteria, approver, and plan exist before reopening.

## 12. Practice Exercises

### Exercise 1 — Separating Primary Metric and Guardrails

An experiment modifies the sign-up flow. The primary metric is sign-up completion rate. Propose at least five guardrails across technical, data, security, and experience dimensions.

**Hint:** HTTP 5xx, p95 latency, email verification failure rate, duplicate account creation, cross-tenant exposure, crash rate, and exposure event completeness. Pick measurable metrics with actionable owners.

### Exercise 2 — Writing a Quantitative Stop Condition

Control has a 2% payment failure rate. Policy allows treatment at most 0.5 percentage points higher given sufficient samples. Write a stop condition with a time window and minimum sample count; explain why this example requires tuning per service.

**Hint:** specify treatment exceeding 2.5% across two consecutive windows with a defined minimum number of payment attempts per group. Check baseline, volatility, SLO, and real-world harm before applying.

### Exercise 3 — Handling a Critical Event

A treatment request returns another tenant's data to a user. The experiment only has 30 exposures and the primary metric is not statistically significant. State the immediate action and evidence to preserve.

**Hint:** stop treatment immediately in the affected scope, trigger a security incident, preserve requests/traces, and identify affected data and tenants. Do not wait for sample size.

### Exercise 4 — Distinguishing SRM from Efficacy

Planned allocation is 50/50, yet exposure logs show 60/40. Treatment shows 5% higher conversion. Can treatment be declared the winner? List the investigation sequence.

**Hint:** do not conclude yet. Check randomization, assignment stability, exposure logging, client/version filtering, bot traffic, and event loss. Verify ratios before re-analyzing.

### Exercise 5 — Acting on Stale Telemetry

The flag provider still reports treatment ON, but the guardrail dashboard stopped updating 20 minutes ago. Decide whether to hold, increase, or stop exposure and explain why.

**Hint:** never increase exposure when safety cannot be observed. Pause enrollment/ramp-up or revert treatment to a safe state per policy; verify flag state on replicas and restore telemetry before continuing.

## Key Takeaways

- Business efficacy and safety are two independent questions; a strong primary metric never offsets a breached guardrail.
- Define safety stop conditions before launch, including thresholds, windows, sample minimums, owners, and actions.
- Critical events such as data leaks, corrupted transactions, or data loss can require immediate stops without waiting for statistical significance.
- Monitor technical errors, capacity, dependencies, privacy, data integrity, and assignment/telemetry quality.
- SRM or stale telemetry invalidates conclusions; never infer efficacy from missing or skewed data.
- Pausing enrollment, disabling treatment, rolling back deployments, and incident containment are distinct actions; choose the right scope.
- Disabling a flag does not undo migrations, transactions, messages, or side effects already emitted.
- Reopen an experiment only after the root cause is resolved, guardrails are verified, and a decision is recorded.
