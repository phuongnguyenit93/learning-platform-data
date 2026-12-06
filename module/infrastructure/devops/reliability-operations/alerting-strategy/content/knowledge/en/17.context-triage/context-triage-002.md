# Listing Impact Verification Steps Before Intervening

When an alert triggers, the first reaction should not be immediately restarting a service, rolling back a release, or scaling resources. Those actions may be necessary, but without understanding scope and impact, the on-call team can disrupt an otherwise healthy region, erase evidence, trigger cascading failures, or treat the wrong cause. Before intervening, verify whether the alert reflects a real incident, which users are affected, how severe the impact is, and which services are involved.

In `DEVOPS_ALERTING_STRATEGY`, triage is the process of turning an alert signal into an evidence-based assessment and an appropriate response decision. This lesson lays out the verification sequence from the alert, telemetry, SLI/SLO, user journeys, regional and tenant scope, dependencies, and recent changes to the risks of the planned action. The goal is for responders to know **what is broken, who is affected, what evidence confirms it, and which intervention carries the lowest risk**.

## Outcomes

After this lesson, you can:

- Confirm an alert and baseline data before modifying the system.
- Assess user impact using SLIs, RUM, synthetic checks, and business data.
- Scope the issue by service, region, tenant, operation, version, and time.
- Distinguish service failures from telemetry errors, missing data, or false alerts.
- Inspect dependencies and recent changes to form testable hypotheses.
- Determine severity, trend, and blast radius before choosing an action.
- Evaluate the risk, blast radius, rollback capability, and stop conditions of an intervention.
- Record evidence, hypotheses, owners, and next steps in the incident timeline.

## 1. What Is Pre-Intervention Triage?

Triage is the structured verification step after receiving an alert. It helps answer four questions before making a change that could affect the system:

1. **Is the signal trustworthy?** Was the alert generated from fresh data, the right service, and the right conditions?
2. **What is the impact?** Are users experiencing errors, slowness, data loss, or failing to complete journeys?
3. **Where is the scope?** One instance, one operation, one tenant, one region, or multiple services?
4. **Which action is appropriate?** Immediate intervention, gathering more evidence, escalating, or monitoring only?

Triage is not delaying response. If there is already evidence of a critical threat such as ongoing data loss, widespread outage of a core journey, or urgent security risk, trigger the emergency procedure and approved mitigations right away. Verifying scope and impact can continue in parallel with actions that protect users.

### Distinguishing Signal, Symptom, Impact, and Cause

| Concept | Question | Example |
|---|---|---|
| Signal | What does the system observe? | HTTP 5xx ratio rises to 8% |
| Symptom | What abnormal behavior is the service exhibiting? | Checkout API returns errors for a subset of requests |
| Impact | What consequence do users or the business suffer? | Transactions are not confirmed; users must retry |
| Cause | Why is the symptom happening? | Connection pool exhausted after deploying a new version |

An abnormal metric does not by itself prove user impact; a symptom does not prove a cause. Clearly record what is verified versus what is still a hypothesis to avoid acting on speculation.

## 2. Verification Sequence Before Intervening

The sequence below fits most operational alerts. For emergencies, some steps can run in parallel or an approved playbook can be triggered before completing every check.

```mermaid
flowchart TD
    A[Receive alert and confirm right service] --> B[Check rule state and data freshness]
    B --> C[Verify SLIs and user journeys]
    C --> D[Scope by time, region, tenant, operation]
    D --> E[Check dependencies and recent changes]
    E --> F[Assess severity, trend, and blast radius]
    F --> G[Assess risk of planned action]
    G --> H{Sufficient evidence and authority?}
    H -->|Yes| I[Execute controlled intervention]
    H -->|No| J[Gather more data or escalate]
    I --> K[Monitor results and verify recovery]
    J --> K
```

### Step 1 — Confirm the Right Alert and Service

Open the raw alert in Alertmanager or the alerting platform. Check:

- Alert name, current state, and fingerprint.
- `service`, `environment`, `region`, `operation`, `team`, and relevant labels.
- Pending/Firing start time and `for` duration.
- Observed value, threshold, comparison operator, and query window.
- Linked dashboard, runbook, and owner.
- Whether the alert is affected by grouping, inhibition, or silences.

Ensure you are investigating the right environment. A staging alert must not be mistaken for production; an experimental region alert must not be interpreted as a global outage. If alerts are grouped, open the instance list to inspect each region or operation instead of reading only the group summary.

### Step 2 — Check Telemetry Quality and Freshness

Before concluding the service is failing, confirm the data driving the alert is still reliable:

- When was the latest sample collected? Is it delayed relative to the scrape/evaluation interval?
- Are exporters, collectors, probes, and ingest pipelines working?
- Have targets disappeared from service discovery?
- Are there scrape errors, query evaluation errors, or recording rule failures?
- Is the metric stale, missing series, or emitted only when requests arrive?
- Is the denominator zero or too small to compute a ratio?

Distinguish between states: value of 0, no requests, missing series, scrape failure, stale data, and query error. No-data does not mean the service is healthy or the error ratio is 0. If telemetry is unreliable, note the limitation and check via independent sources such as synthetic probes, gateway logs, or business metrics.

### Step 3 — Verify User Impact

This is the core step. Check whether users are actually unable to complete their work:

- Have success, latency, availability, or correctness SLIs degraded?
- Do synthetic checks reproduce the error across the end-to-end journey?
- Do RUM or client telemetry show rising errors, timeouts, or wait times?
- How many valid requests/transactions are failing, and what percentage do they represent?
- Are there duplicate, missing, mis-stated, or unconfirmed transactions?
- Do users have a safe workaround or are they blocked?
- Has support received reports matching the alert timing?

Do not look at HTTP status alone. An API returning 200 with wrong content or unpersisted transactions can still be a severe failure. Conversely, a rising internal metric may not impact users if retries or fallbacks work well; verify the end result.

### Step 4 — Determine Scope Across Multiple Dimensions

Narrow the scope using operationally meaningful dimensions:

| Dimension | Verification Question | Example |
|---|---|---|
| Time | When did it start; is it continuous or bursty? | Errors began after deploy at 10:14 UTC |
| Region / zone | Which areas are affected, and which remain healthy? | Only `ap-southeast-1` |
| Tenant / customer | All customers or a specific group? | Tenants with the new routing configuration |
| Operation / endpoint | Which journey is failing? | `place-order` fails, `browse-catalog` is normal |
| Version | Which release did it start on? | v4.18 fails, v4.17 shows no symptoms |
| Dependency | Which downstream component shows related signs? | Database connection timeouts increased |
| Traffic | How have request volume and error rate changed? | 12% errors across 4,000 requests/minute |

Compare the affected cohort against a healthy control cohort. If all regions fail together, the hypothesis differs from when only one region or tenant is affected. Avoid aggregating data into a single global ratio that hides a small but critical affected group.

### Step 5 — Check Dependencies and Recent Changes

Correlate the failure start time against:

- Deployments, rollbacks, feature flags, and configuration changes.
- Databases, caches, message brokers, DNS, gateways, and authentication services.
- External providers, partner APIs, and quotas/rate limits.
- Autoscaling, node replacements, network changes, and certificate rotations.
- Scheduled jobs, batches, backups, migrations, or maintenance windows.
- Traffic shifts, campaigns, seasonality, or client behavior changes.

Look for temporal correlation, but do not assume correlation is causation. For example, errors starting after a deploy are evidence to investigate the new version, not enough to conclude the deploy is the cause. Look for differences between versions, error traces, and previous canary or rollback outcomes.

### Step 6 — Assess Severity, Trend, and Blast Radius Potential

Synthesize evidence to answer:

- How many users or transactions are affected?
- Is the journey a core function?
- Are error ratio, latency, or backlog growing, steady, or shrinking?
- How are the SLO burn rate and error budget changing?
- Is the incident spreading to other regions or dependencies?
- What happens if no action is taken in 5, 15, or 30 minutes?
- Is there risk of data loss, data corruption, or loss of recoverability?

Propose severity per organizational policy and escalate if critical criteria are met. Do not rely solely on alert counts or a single metric threshold.

### Step 7 — Evaluate the Planned Action Before Executing

Before restarting, rolling back, failing over, scaling, or disabling a feature, determine:

- Does the action affect an instance, region, tenant, or the entire service?
- Will it drop connections, cancel in-flight requests, or create new disruption?
- Will it affect data, processing order, idempotency, or consistency?
- Is there enough capacity in the target area if shifting traffic?
- Can the action be rolled back? What are the rollback conditions?
- Who has approval authority and who will monitor the outcome?
- Which metrics must improve and within what timeframe to count as success?
- What conditions require stopping or escalating?

Prefer small, reversible measures with a limited blast radius. Do not execute multiple large changes simultaneously if doing so makes it impossible to isolate the effect of each action.

## 3. Verify Using Multiple Evidence Sources

No single dashboard answers every question. Combine observational sources to reduce the chance of wrong conclusions.

| Source | What Can It Verify? | Limitations to Remember |
|---|---|---|
| Alert rule / Alertmanager | Condition, labels, state, firing time, suppression | Rules can be wrong; metrics can be stale or missing |
| Metrics / SLI | Ratios, latency, traffic, saturation, burn rate | Aggregation can hide a small affected cohort |
| Synthetic monitoring | Test journeys from independent vantage points | Probes may not represent all regions or user types |
| RUM / client telemetry | Real user experience, client errors, user segments | Subject to sampling, ad blockers, or telemetry loss |
| Logs | Error codes, messages, and event timestamps | Logs can be missing, delayed, or sampled |
| Distributed traces | Request path and latency/failure per dependency | Not every request is traced |
| Business data | Orders, transactions, completed jobs, and correctness | May update with delay or require reconciliation |
| Support / customer reports | Direct feedback from users | Does not represent all traffic; scope must be verified |

### Look for Agreement Across Signals

For example, a high-latency alert is much more reliable when metrics show rising p95, RUM records longer wait times, and traces show prolonged database spans. If only a single probe fails while metrics, RUM, and real transactions are normal, inspect the probe or the vantage point's network path.

Absolute agreement across every source is not required. For correctness or security bugs, a single verified piece of evidence may justify an emergency response. Clearly note which sources have high confidence and which are missing data.

## 4. Quantify Impact Instead of Counting Alerts

### Error Ratio and Absolute Volume

Always look at both ratio and absolute count. For example:

- 100 failed requests out of 1,000 requests is 10%.
- 100 failed requests out of 1,000,000 requests is 0.01%.

Both situations have the same error count but very different exposure. Conversely, a small percentage can still be severe if those requests represent critical transactions or high-value data.

### Scope by Users and Journeys

Estimate:

- Number of unique affected users, if reliable data exists.
- Number of failed valid transactions and total transactions.
- Percentage of affected tenants or customers.
- Percentage of traffic passing through the failing operation.
- Number of delayed jobs and delay relative to deadlines.

Avoid double-counting the same user or transaction across retries. If only request counts are available, state clearly that the figure is requests, not users.

### SLO and Error Budget

For SLO-based alerts, examine the target, SLO window, and burn rate across each window. For example, a 12x burn rate on a short window with 1.2x on a long window may indicate a recent degradation; a sustained high burn rate across both windows indicates budget is burning fast and requires escalation.

Do not conclude from burn rate alone. Tie it to bad request counts, user counts, operations, and consequences. A failed request can carry very different weight depending on transaction type.

## 5. Establish Start Time and Progression

An accurate timeline helps distinguish cause, impact, and detection delay.

Record at least these milestones:

1. Time the metric or journey first became abnormal.
2. Time the alert entered Pending and Firing.
3. Time the notification was sent and acknowledged.
4. Time users or support first reported impact.
5. Time of any related deployment/change/maintenance.
6. Start and end times of each mitigation action.
7. Time signals and user outcomes recovered.

Normalize timestamps to UTC or explicitly state the timezone. Do not confuse the alert firing time with the incident start time; `for`, evaluation interval, scrape interval, and ingest delay can make alerts appear later.

## 6. Test Hypotheses Before Selecting Remedies

### Write Testable Hypotheses

A good hypothesis includes:

- Observed phenomenon.
- Affected scope.
- Suspected cause.
- Supporting evidence and inconsistent/missing evidence.
- Next check that can confirm or refute the hypothesis.

Example:

```text
Observation: checkout 5xx ratio is 8.2% in ap-southeast-1.
Scope: place-order operation; other regions remain near baseline.
Hypothesis: database connection pool exhaustion after release v4.18.
Supporting evidence: connection timeout count increased 2 minutes after deploy.
Missing evidence: trace sample for successful requests; pool saturation by pod.
Next check: compare v4.17 and v4.18 pool metrics and inspect failed traces.
Decision gate: consider rollback if impact continues to grow and rollback is approved.
```

This is a hypothesis, not a conclusion. If new evidence contradicts it, update or discard the hypothesis rather than hunting for data to defend the initial guess.

### Use Control Cohorts

Compare:

- Affected region against healthy region.
- New version against previous version.
- Failing operation against other operations on the same service.
- Affected tenants against unaffected tenants.
- Requests hitting the suspected dependency against requests on another path.

Control cohorts help identify which change is relevant and reduce the risk of intervening in a healthy component.

## 7. Decide When Evidence Is Sufficient to Intervene

You do not need to know the entire root cause to mitigate an incident. However, before making a risky change, you need sufficient evidence of impact, scope, and action suitability.

### Intervene per Playbook When

- User impact is confirmed or credible severe signs exist.
- Scope and involved components are narrowed enough to select a measure.
- An approved playbook exists for the scenario.
- The operator has authority and someone is monitoring.
- Success criteria, rollback, and stop conditions are defined.

### Gather More Evidence or Escalate When

- The alert may be caused by no-data, scrape failure, or query errors.
- Affected region/tenant/operation has not yet been identified.
- The planned action has a larger blast radius than the known incident scope.
- There is risk of data loss or irreversible transaction state changes.
- Evidence sources conflict and no coordinator has made a decision.
- Permissions or approvals beyond the on-call responder's authority are needed.

### Cases Where You Should Not Wait for Complete Triage

If there are credible signs of ongoing data loss, security breach, severe privacy risk, or widespread outage of a core journey, trigger the approved emergency procedure immediately. Take actions within your authority to protect users and data while recording evidence and continuing verification.

## 8. Assess the Risk of an Intervention

Before restarting, rolling back, failing over, scaling, or disabling a feature, use the following assessment table:

| Question | Required Evidence |
|---|---|
| What does the action impact? | List of affected instances, regions, tenants, operations, or traffic |
| Could it cause additional disruption? | Active connections, remaining capacity, dependencies, and traffic-shift plan |
| Does it affect data? | Write states, queues, retries, idempotency, replication, and backups |
| Is it reversible? | Rollback command/plan, previous version, and safety conditions |
| Who approves it? | Owner, incident commander, or change authority |
| How is success measured? | SLIs, error ratio, latency, backlog, synthetics, and business outcomes |
| When do we stop? | Worse thresholds, new errors, or expanding blast radius |
| Who monitors? | Operator and an independent observer if needed |

An action can reduce the alerted metric while creating another problem. For example, disabling an endpoint can drop 5xx errors while blocking users from performing the function; shifting traffic to another region can overload the destination region. Evaluate both user outcomes and system health before and after intervening.

## 9. Triage Example: Checkout Error Ratio Spikes After Deploy

Suppose `CheckoutHighErrorRatio` fires when the 5xx ratio exceeds 5% over 5 minutes and persists for 3 minutes.

### Initial Signal

- Current value: 8.2% over a 5-minute window.
- Environment: production.
- Region: `ap-southeast-1`.
- Operation: `place-order`.
- Other regions remain near baseline.
- Alert is firing and the page has been acknowledged by primary on-call.

### Impact Verification

1. Open the alert and confirm the exact service, labels, threshold, and timestamp.
2. Check scrape health and latest samples; telemetry is updating normally.
3. Compare total requests, failed requests, and valid checkout transactions; determine how many transactions 8.2% represents.
4. Run synthetic checkout in the affected region and a control region.
5. Check RUM/support reports to confirm whether users are failing to complete payments.
6. Segment by version; errors appear predominantly on v4.18 after the deploy timestamp.
7. Check traces and database metrics; connection timeouts increased, though not yet confirmed as the sole cause.
8. Evaluate capacity in other regions before considering a traffic shift.

### Pre-Intervention Assessment

```text
Impact confirmed: checkout order placement fails for a subset of users
in ap-southeast-1. Other regions remain healthy.

Scope: production / place-order / v4.18
Observed: 8.2% 5xx over 5m; threshold 5%; alert firing.
User evidence: synthetic checkout fails intermittently; transaction failures
confirmed in business event data.
Hypothesis: connection pool exhaustion after v4.18 deployment.
Evidence: database connection timeouts increased after rollout.
Unknown: whether all failures share the same dependency path.

Proposed action: prepare rollback of v4.18 for the affected region.
Risk check: verify rollback compatibility and database migration state.
Success criteria: transaction success returns to baseline, 5xx < 1%,
synthetic checkout passes, and queue/backlog remains stable.
Stop condition: rollback increases failures or causes data inconsistency.
```

After verifying risks and authority, the team can execute a controlled rollback. Meanwhile, continue monitoring transactions, backlogs, and other regions. Do not treat a drop in the 5xx ratio as full recovery if timed-out transactions still need reconciliation.

## 10. Triage Record Template

The template below can be used in an incident record or ticket. This is a reference structure, not a mandatory schema for any specific tool.

```yaml
triage_record:
  incident_id: INC-2048
  alert_name: CheckoutHighErrorRatio
  observed_at: "2026-12-01T10:20:00Z"
  responder: commerce-oncall

  alert_context:
    state: firing
    service: checkout
    environment: production
    region: ap-southeast-1
    operation: place-order
    observed_value: "8.2% over 5m"
    condition: "error_ratio > 5% for 3m"
    telemetry_freshness: "sample received at 10:19:45Z"

  user_impact:
    confirmed: true
    affected_journey: place-order
    affected_transactions: 328
    total_valid_transactions: 4000
    affected_regions:
      - ap-southeast-1
    unaffected_comparison:
      - ap-northeast-1
      - eu-west-1

  evidence:
    - source: synthetic-checkout
      result: intermittent_failure
    - source: business-events
      result: transaction_failures_confirmed
    - source: database-metrics
      result: connection_timeouts_increased

  hypothesis:
    statement: "Connection pool exhaustion after v4.18 deployment"
    confidence: medium
    missing_evidence:
      - "trace comparison for successful and failed requests"

  proposed_intervention:
    action: rollback_v4_18_in_affected_region
    owner: commerce-oncall
    approval: incident_commander
    success_criteria:
      - "transaction success returns to baseline"
      - "5xx ratio below 1%"
      - "synthetic checkout passes"
      - "backlog remains stable"
    stop_conditions:
      - "data inconsistency detected"
      - "error ratio increases after rollback"
```

Do not record credentials or unnecessary personal data in the triage record. Use aggregate numbers and link to access-controlled systems when detailed investigation is needed.

## 11. Recording Evidence and Decisions

A triage record should separate three types of information:

- **Verified:** has a data source, timestamp, and verification method.
- **Hypothesis:** plausible explanation that still needs testing.
- **Unknown:** missing data or inconclusive.

For each intervention decision, record:

1. Who proposed and who approved it?
2. What impact evidence supports the decision?
3. What is the intended scope of change?
4. What are the success criteria and stop conditions?
5. When will it be re-evaluated and who is responsible?

Record timestamps in UTC or include the timezone. Save links to dashboards, queries, traces, deployments, and incident records. If an evidence source changes or turns out to be wrong, update the assessment and explain how it affects prior decisions.

## 12. Common Triage Mistakes

- **Restarting immediately on high CPU:** failing to check traffic, saturation, dependencies, and restart impact.
- **Rolling back just because errors appeared after a deploy:** temporal correlation does not prove causation; check version differences and migration risks.
- **Looking only at an aggregate ratio and missing a region:** aggregation can mask a locally affected user group.
- **Treating no alerts as a healthy service:** rules may not be running or telemetry may be lost.
- **Treating HTTP 200 as a successful transaction:** responses may not guarantee data was written properly.
- **Confusing requests with users:** retries and multiple requests per user can distort blast radius estimates.
- **Not checking dependencies:** service symptoms may originate from a database, broker, or external provider.
- **Not checking recent changes:** overlooking deploys, feature flags, quotas, certificates, or related maintenance.
- **Not recording hypotheses and confidence levels:** others may treat unverified guesses as facts.
- **Changing multiple things at once:** makes it hard to tell which action helped or worsened the incident.
- **Not defining success criteria:** the action finishes without recovery evidence.
- **Closing the incident as soon as metrics drop:** backlogs, failed transactions, or data risks may still remain.

## 13. Pre-Intervention Verification Checklist

- [ ] Confirmed the right alert, service, environment, labels, and owner.
- [ ] Checked rule state, notifications, silences, and inhibitions.
- [ ] Telemetry is fresh, with no unexplained scrape failures or no-data.
- [ ] Verified SLIs and user journeys with at least one suitable source.
- [ ] Inspected both ratios and absolute counts of affected requests/transactions.
- [ ] Scoped by time, region, tenant, operation, and version.
- [ ] Checked dependencies and recent changes.
- [ ] Recorded timeline, evidence, hypotheses, and unknowns.
- [ ] Assessed severity, trend, and spread potential.
- [ ] Planned action has a clear owner, authority, and blast radius.
- [ ] Success criteria, stop conditions, and rollback plan are defined.
- [ ] Re-evaluation time and outcome observer are assigned.

If an important item cannot be verified, state the limitation clearly and escalate as needed. In emergencies meeting playbook conditions, execute approved protective measures in parallel with gathering additional evidence.

## 14. Practice Exercise

Suppose alert `ApiLatencyHigh` fires when p95 exceeds 800 ms over 5 minutes. The global dashboard shows p95 at 1.1 seconds, but only one region has errors. A new deployment occurred 10 minutes ago; synthetic checks fail in that region while other regions are normal.

Create a pre-intervention triage plan:

1. Confirm the alert, query window, `for`, sample freshness, and correct environment.
2. Look up p50, p95, p99, request rate, and error ratio per region.
3. Check RUM or client data and identify the affected journey.
4. Compare old/new versions, traces, and dependencies in the failing region.
5. Estimate affected users or transactions; explicitly state the denominator.
6. Evaluate traffic-shift or rollback options, including capacity and data risks.
7. Write the hypothesis, supporting evidence, missing evidence, and decision gate.
8. Set success criteria, stop conditions, owner, and re-evaluation time.

Ask someone else to review your triage note without reading your hypothesis beforehand. Can they tell what was verified, what is unknown, and why the action was chosen? If not, add clearer data sources and explanations.

## Short Shift-Ready Workflow

When receiving an alert that needs investigation, the responder can follow this condensed sequence:

1. **Confirm alert:** right service, environment, state, threshold, and owner.
2. **Confirm data:** fresh samples, healthy collectors, do not confuse no-data with zero.
3. **Confirm user impact:** do SLIs, synthetics/RUM, and business outcomes indicate impact?
4. **Narrow scope:** time, region, tenant, operation, version, and dependency.
5. **Assess severity:** volume, ratio, trend, burn rate, and cost of waiting.
6. **Test hypothesis:** deployment, configuration, dependency, and control cohorts.
7. **Evaluate intervention:** blast radius, approval authority, rollback, success criteria, and stop conditions.
8. **Record and act:** update incident record, follow the right playbook, or escalate.
9. **Verify post-action:** re-measure SLIs and user outcomes; continue watching lingering effects.

Good triage does not require the responder to know the root cause right away. It requires understanding impact, scope, evidence reliability, and the risk of the next action well enough to mitigate incidents quickly while retaining control and accountability.
