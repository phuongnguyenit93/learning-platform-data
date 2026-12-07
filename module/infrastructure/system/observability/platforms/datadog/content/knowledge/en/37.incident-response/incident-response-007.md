# Verifying recovery with data and user outcomes

A successfully deployed change, a restarted process, or a monitor returning to OK are all necessary information. They are not enough to assert users can use the service as expected.

Recovery verification is the process of checking post-intervention behavior against defined criteria: requests are processed, business tasks complete, affected user groups can continue working, and residual impact is understood.

In Datadog, metrics, logs, APM traces, RUM, Synthetic Monitoring, and incident data can be combined to do this. This lesson uses a hypothetical scenario: the checkout system's API errors dropped after an intervention, yet older orders remain queued for processing. Figures and thresholds below are learning examples, not Datadog defaults.

## 1. Define recovery by what users need to achieve

Start with the question: "What did users need to complete that the outage blocked?"

For a checkout system, the outcome might be:

```text
User submits order request
→ system accepts valid request
→ order processes within committed time
→ user sees the correct result
→ no unintended duplicate orders or transactions created
```

CPU dropping or HTTP 200 returning describes only part of the chain. If the API returns 200 while orders stay stuck, user outcome is unverified.

One way to split the questions:

| Verification layer | Question | Example evidence |
|---|---|---|
| System intake | Can users reach and submit tasks? | Traffic, connection errors, external probes |
| System processing | Are requests processed accurately and fast enough? | Error rate, latency, traces, dependencies |
| Business outcome | Do tasks reach expected terminal state? | Completed orders, completion time, reconciliation data |
| User experience | Can users see and use the outcome? | RUM, synthetic journeys, relevant user confirmation |
| Residual impact | How far along are old tasks, bad data, or side effects? | Backlog, reconciliation, remediation jobs |

Not every service has all these sources. When missing, note explicitly what remains unverified and which substitute source was used.

## 2. Distinguish mitigation, recovery, and permanent remediation

An action can mitigate impact without full recovery. For example:

- Shifting traffic away from a region lets new users place orders.
- Orders already queued in the old region have not finished yet.
- System load stabilized while the earlier user cohort stays impacted.
- Long-term fixes and recurrence prevention still remain to be done.

In operational notes, describe the observed state:

> New requests in region-a returned to near-baseline error rates. Backlogged orders from the outage window are still draining; impact end is not yet confirmed for that group.

This phrasing is clearer than "fixed" because it states what is and is not achieved.

Datadog provides default statuses Active, Stable, and Resolved. By default definition, Stable means no longer impacting others while investigation is incomplete; Resolved means no longer impacting and investigation complete. Completed can be added for when all remediation finishes; organizations can customize descriptions. [Describe an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/)

Therefore, do not use Stable as shorthand for "better but users are still affected" if your team uses default definitions. Evaluate using your organization's statuses and processes alongside impact evidence.

## 3. Set criteria before reading post-intervention results

Picking criteria only after seeing a pretty chart makes it easy to conclude whatever favors your hypothesis.

A recovery criteria set should include:

1. Target scope: service, environment, region, journey, cohort.
2. Outcome metrics and counting definitions.
3. Expected thresholds or ranges.
4. Observation window and required volume.
5. Independent or supplementary confirmation sources.
6. Condition for considering residual impact resolved.
7. Conditions requiring continued response or reopening investigation.

Learning example:

| Criterion | Illustrative condition | Reason |
|---|---|---|
| New requests | Error rate <= 0.3% in selected scope | Compared to ~0.2% baseline |
| Latency | Order creation p95 <= 800 ms | Reflects user wait time |
| Traffic volume | Representative request volume, no abnormal mix shift | Avoids concluding when almost no users exist |
| New order outcomes | Valid tasks complete within agreed time | Verifies outcome past the API layer |
| Old orders | No orders held past processing SLA in affected group | Separates new recovery from backlog |
| Experience | Relevant journeys pass and live user data corroborates | Checks from the consumer side |
| Stability | Sustained across multiple windows matching failure mechanism | Avoids concluding from one data point |

Figures 0.3% and 800 ms do not replace real product SLOs or standards. Choose criteria from service requirements, baselines, impact, and team-agreed runbooks.

If a failure mode only appears when a cache expires after 20 minutes, watching two minutes is insufficient. If tasks take up to three minutes to finish, a cohort started 30 seconds ago is not mature enough to judge completion rate.

## 4. Lock scope before and after the intervention

Meaningful comparison keeps identical definitions:

```text
Service: checkout-api
Environment: prod
Region: region-a
Journey: placing order
API operation: POST /orders
Pre-intervention window: contains baseline and symptoms
Intervention mark: confirmed application completion timestamp
Post window: enough time for telemetry arrival and task completion
```

This is example context. Tag or endpoint field names must match actual system schemas.

Common mismatches:

| Pre-intervention | Post-intervention | Why hard to conclude |
|---|---|---|
| Order creation endpoint only | Whole service | Endpoint errors can be diluted |
| Affected region | All regions | Healthy traffic masks broken group |
| Real user traffic | Mostly test traffic | Different workload mix |
| High-load old version | Almost zero-load new version | Post sample not representative |
| Mature cohort | Immature cohort | Confuses in-flight tasks with failures |
| Request-based error rate | Error log count | Different counting units |

If scope must change, state why and do not call it a direct comparison. For example, when shifting traffic to another region, verify both the receiving region and the shifted user group.

## 5. Verify data is alive and meaningful

Before reading "no more errors," confirm the data source still works.

Minimum checks:

- New data arrives after the intervention timestamp.
- Agents or telemetry emitters did not stop sending.
- Filters still match actual service, env, and version names.
- A denominator or activity volume exists to evaluate.
- No instrumentation change altered metric meaning.
- Viewed time range did not drift past the check timestamp.

If error count drops to 0 while request count also drops to 0, users may not be reaching the app. If RUM stops reporting errors because the SDK failed to load on the new frontend release, that chart does not prove improvement.

If service or metric names changed during deployment, track both old and new identifiers per verified mapping. Data vanishing from an old query does not itself prove the service is healthy.

For delayed data, wait long enough for the observed window to be meaningful. Do not compare a full earlier bucket with a partially populated post-intervention bucket without noting the limit.

Separate two statements:

```text
No errors observed in currently available data.
Sufficient representative data exists to meet recovery criteria.
```

The second statement requires stronger evidence.

## 6. Read monitor recovery per actual configuration

Monitors evaluate queries against configured windows, aggregations, and thresholds. Recovery thresholds can differ from alert thresholds; if no recovery threshold is set, monitors recover when the alert condition is no longer met. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/), [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/)

When a monitor returns to OK, ask:

1. Which group recovered?
2. What outcome does the query measure?
3. Does the evaluation window hold pre- or post-intervention data?
4. Is there still enough traffic to interpret?
5. Did missing-data handling affect the state?
6. Does the monitor cover residual business backlog?

Datadog distinguishes a group losing active entities to evaluate from a metric lacking data; behavior also depends on missing-data settings and monitor type. [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

Thus a recovery status must be read alongside source data. Mutes or downtimes alter notification flow per config; not receiving more notifications is not a recovery metric.

Conversely, new data can improve before the monitor recovers if the rolling window still covers the bad period. In that case, write "post-intervention data improved; monitor still evaluating" instead of changing thresholds just to turn the badge green.

## 7. Verify using metrics with explicit denominators

Metric groups typically needed side by side:

| Group | Example | Role |
|---|---|---|
| Volume | Requests, valid tasks, orders started | Confirms real activity |
| Errors | Failed requests, timeouts | Measures failing portion |
| Latency | Appropriate p50, p95, p99 | Measures wait time |
| Resources | CPU, memory, connection pool | Checks capacity to sustain load |
| Dependencies | DB or external API errors and latency | Verifies bottlenecks |
| Business outcomes | Completed orders, backlog age | Checks final task outcomes |

Simple formula:

```text
Error rate = failed requests / total requests × 100%
```

Suppose three equal-length windows exist:

| Phase | Requests | Failed requests | Error rate | p95 |
|---|---:|---:|---:|---:|
| Baseline | 6,000 | 12 | 0.20% | 450 ms |
| Outage | 6,300 | 315 | 5.00% | 4,600 ms |
| Post-intervention | 6,100 | 11 | ~0.18% | 510 ms |

Illustrative numbers support concluding the new request path improved with traffic near baseline. They say nothing about orders stuck during the outage window.

When combining groups, sum numerators and denominators before computing rates. Do not average rates with different denominators. Do not average group p95s to obtain an overall p95; use an appropriate distribution source for the target scope.

If post-intervention requests drop to 100 instead of ~6,000, investigate whether users abandoned, traffic shifted, or an entry path remains broken.

## 8. Check previously impacted user cohorts

Aggregate recovery can mask localized impact. Pick grouping dimensions meaningful to the outage:

- Region or availability zone.
- Frontend, backend, or mobile app version.
- Browser, OS, or device.
- Tenant group or customer tier per data policy.
- Payment method.
- Feature-flagged code paths.
- Users with tasks started during the outage window versus users starting afterward.

Hypothetical example:

| Cohort | Post-intervention | Assessment |
|---|---|---|
| New orders in region-a | Errors near baseline | New path shows signs of recovery |
| Old orders in region-a | Portion stuck pending too long | Cohort still impacted |
| Region-b receiving shifted traffic | Latency stays healthy under new load | Keep monitoring capacity |
| Old browsers | Not enough sessions in sample yet | Insufficient basis for cohort |

No need to group by every attribute. Prioritize dimensions explaining known impact scope and the failure mechanism. Over-splitting into tiny buckets adds noise and bases conclusions on few observations.

If an important cohort has low traffic, combine targeted tests with checks from appropriate sources. State limits of each source instead of merging them into a fake rate.

## 9. Verify business outcomes rather than API responses alone

HTTP 200 may mean only that a request was accepted. With async processing, the final outcome arrives later.

Define units clearly:

```text
Started task:
A valid accepted request, deduplicating retries per system definition.

Succeeded task:
Task reaching expected final state within required time.

In-progress task:
Still within valid processing time.

Overdue task:
Not yet in final state past allowed time.
```

A usable rate:

```text
On-time completion rate
= eligible tasks reaching expected state within SLA
  / total eligible tasks with sufficient tracking duration
```

"Eligible" must be explicitly defined. A valid business rejection can be a correct outcome rather than a technical error. Do not exclude unfavorable outcomes from the denominator just to boost the rate.

For checkout, distinguish:

- User clicks place order.
- Create-order request received.
- Order persisted.
- Payment or inventory reservation completed per design.
- User receives and views result.

Pick the success checkpoint matching product and commitments. Click counts cannot replace confirming completed orders.

If using custom metrics, follow team naming, unit, and tag conventions. Do not add order IDs or user IDs as metric tags just to track individual tasks; keep identifier detail in suitable event or log sources.

## 10. Allow cohorts enough time to mature for evaluation

Suppose business requirements specify completing tasks within three minutes. At 10:12, tasks started after 10:11:30 have not had enough time to evaluate against the three-minute criterion.

Marking all unfinished tasks as failures right away unfairly understates post-recovery success rate.

Separate cohorts:

| Cohort by start time | Status at observation | Interpretation |
|---|---|---|
| Past three minutes | Evaluable as on-time or overdue | Use for three-minute criterion |
| Under three minutes | Some still validly running | Do not conclude overdue failure yet |
| From outage window | May have separate backlog | Track residual impact |
| Started post-intervention | Reflects new processing path | Evaluate once cohort matures |

Keep identical definitions across baseline, outage, and post-intervention. If baseline counts by completion time while post-intervention counts by start time, the two rates are not directly comparable.

For long-running tasks, you do not always have to wait for the longest job before making an initial assessment. Well-understood progress signals can serve as interim evidence while noting they do not replace final outcome confirmation.

## 11. Use RUM to cross-check real experience

RUM shows the browser or user-app perspective. When available, choose signals tied to the affected journey:

- Errors on submission or displaying results.
- Wait duration on relevant pages or actions.
- Step-to-step conversion through the journey.
- Browser, device, or version cohorts seeing issues.
- Sample sessions exhibiting matching symptoms.

Datadog supports funnel analysis to view conversion and drop-off between steps alongside performance and behavior data. [RUM Explorer Visualize](https://docs.datadoghq.com/real_user_monitoring/explorer/visualize/)

Example ordering journey:

```text
Open checkout
→ enter valid info
→ submit order
→ receive result
→ open order details
```

If users load checkout yet cannot click submit, backend logs may show low traffic and few errors. RUM or journey tests reveal impact that API metrics miss.

Still, an improving funnel does not guarantee business data accuracy. A "order placed" page might render while background tasks remain stuck. Combine user-side results with authoritative task state.

Frustration signals like rage clicks, error clicks, and dead clicks indicate user friction. They do not directly count failed business tasks. [RUM Usage Dashboard](https://docs.datadoghq.com/real_user_monitoring/platform/dashboards/usage/)

When reading RUM, state observation scope. Browser RUM uses `sessionSampleRate`; Session Replay applies its own sampling rate on top of collected sessions. Thus found replays or sessions do not automatically equal total real users. [Browser RUM and Session Replay sampling](https://docs.datadoghq.com/real_user_monitoring/guide/sampling-browser-plans/)

If a new release altered sampling or tracking, verify before/after comparability. Seeing zero error replays in a small sample does not prove no users remain affected.

## 12. Use Synthetics for targeted journey verification

Synthetic Monitoring tests defined scripts. It provides active signals when real traffic is low or specific access routes need verification.

For browser tests, assertions confirm expected states during the journey; Datadog requires ending browser tests with an assertion. Checks can verify text content or presence of relevant elements. [Browser Testing Steps](https://docs.datadoghq.com/synthetics/browser_tests/test_steps/)

A recovery test journey could be:

```text
Open page with test account
→ navigate to checkout
→ submit valid test data
→ confirm UI shows expected result
→ confirm test task reaches designed final state
```

The endpoint needs business meaning. Checking only that the homepage loads misses order-submission errors. Checking only HTTP 200 does not verify content or task outcomes.

When inspecting browser test results, filter by status, run type, location, or device and open individual runs. [Browser Testing Results](https://docs.datadoghq.com/synthetics/browser_tests/test_results/)

Therefore record:

| Item | Example entry |
|---|---|
| Scenario | Full test order placement |
| Scope | Locations and devices matching target verification group |
| Timeframe | Runs executed after intervention applied |
| Final assertion | Outcome matching test design |
| Run count | Number of runs actually observed, not just latest status |
| Limits | Covers test account, test data, and test route only |

A passing run proves that scenario passed under those conditions. It does not prove every tenant, payment method, and browser recovered.

Run only tests designed for the permitted environment and operational rights, using appropriate test-data handling. Do not generate real transactions or bulk workarounds just to get a "passed" result.

## 13. Combine RUM, Synthetics, and business outcomes

These three sources answer different questions:

| Source | Strength | What needs supplementing |
|---|---|---|
| RUM | Real collected session experience | Coverage, sampling, backend terminal outcomes |
| Synthetics | Active script, explicit conditions and assertions | Real user traffic and workload mix |
| Business outcomes | Authoritative task states | Access experience and whether users see results |

Balanced conclusion:

> Post-intervention test order runs succeeded across selected locations. RUM shows the result step no longer exhibits the observed error cluster in current samples. Business data for mature cohorts shows tasks completing on time. Outage-window orders remain under separate reconciliation.

Overstated conclusion:

> Synthetic is green so all users are normal.

If the three sources disagree, treat it as something to investigate:

- Synthetics hit a cached path while real users take another path.
- Test accounts lack the feature flag affecting impacted cohorts.
- RUM collects only a fraction of sessions.
- Business system marks completion while frontend still renders pending.
- New requests succeed while old tasks stay stuck in an intermediate state.

Never pick one favorable source to ignore another showing ongoing impact.

## 14. Treat queues and backlogs as a separate scope

In the lesson's scenario, API errors dropped at 10:12. The queue still holds 48,000 tasks. Users who placed orders during the outage window have not received complete results.

Track at least:

| Signal | Meaning |
|---|---|
| Queue depth | How many jobs remain waiting per queue definition |
| Oldest task age | Is a cohort waiting far too long? |
| Inflow rate | How fast is new work arriving? |
| Effective completion rate | How many valid jobs does the system finish? |
| Retries | Are retries adding load or loops? |
| Dead-letter or error bucket | Which jobs cannot finish via normal flow? |
| Final outcome | Did users truly receive the right result? |

Simple estimate for total backlog:

```text
Backlog drain rate
≈ effective completion rate − inflow rate

Estimated time to reach target backlog
≈ backlog volume to clear / backlog drain rate
```

For example, if backlog to clear is 48,000 tasks, new work arrives at 120 tasks/s, and the system completes 200 tasks/s:

```text
Estimated drain rate = 200 − 120 = 80 tasks/s
Estimated time = 48,000 / 80 = 600 seconds ≈ 10 minutes
```

This estimates under assumptions of relatively steady load and capacity, consistent counting units, and no uncounted retry storms. It does not guarantee all tasks finish in exactly ten minutes.

Falling queue depth can reflect dead-letter moves or task expirations. Cross-check against completed tasks and user status rather than watching queue length alone.

Even after backlog drains, tasks that landed in bad states still need handling. Data backfills or replays must follow idempotency designs and permitted workflows to avoid creating new side effects.

## 15. Verify post-outage data correctness

Availability recovery does not prove data correctness. Retries, timeouts, or mitigations can leave states requiring reconciliation.

For checkout, questions might include:

- Did one valid request create the expected single order?
- Were payments charged without order confirmation?
- Did orders finish while UI still displays failure?
- Did retried requests create duplicate tasks?
- Did tasks expire without clear results shown to users?

A scoped reconciliation table:

| Task group | Post-processing state | Conclusion |
|---|---|---|
| Completed on time | Consistent outcome | Meets group criteria |
| Completed late | Accurate outcome past SLA | Result delivered; historical impact recorded |
| Overdue pending | No final outcome yet | Impact ongoing, needs handling |
| Terminal recoverable failure | Needs dedicated workflow | Not yet counted as complete |
| Conflicting or duplicate outcomes | Needs specialized reconciliation | Cannot rely on API health alone |

Not every data issue is solved by the same infrastructure recovery step. Assign by business ownership and track remaining parts clearly.

If a task completed late, do not rewrite history as if it finished on time. Current recovery and historical impact must both be preserved.

## 16. Choose observation time according to failure mechanism

No single "wait five more minutes" rule fits every incident.

Observation windows to consider:

| Mechanism involved | What to wait for or observe |
|---|---|
| Long-window monitors | Sufficient post-intervention data for evaluation |
| Cache or token refresh | Condition that could re-trigger failure |
| Scheduled jobs | Next relevant run |
| Async tasks | Mature cohorts finishing |
| Backoff retries | Pending retry attempts |
| Traffic shift | Receiving region sustaining capacity |
| Gradual memory growth | Trend over sustained duration under matching load |

With low traffic, elapsed clock time does not replace observation count. Ten minutes with zero requests provides no proof the path works.

An illustration: if hypothetical true error probability is 5% across 20 independent requests, probability of seeing zero errors is:

```text
(1 − 0.05)^20 ≈ 35.8%
```

This math example shows 0 errors in 20 requests easily happens even with nontrivial failure rates. It does not estimate real service error probability nor prescribe a universal sample size.

When data is scarce, note:

> Zero errors observed across 20 post-intervention requests. Sample size remains small; supplement with targeted checks and keep watching live traffic.

Do not drag response out indefinitely chasing an arbitrary count. Pick evidence rigor matching impact, available active probes, and team decision processes; record remaining limits.

## 17. Keep SLOs and error budgets separate from current state

An SLO sets a target for an SLI over a time window. Datadog displays SLI history and remaining error budget against SLO targets. Metric-based SLOs can use good events over total events; monitor-based SLOs rely on monitor uptime. [Service Level Objectives](https://docs.datadoghq.com/service_management/service_level_objectives/)

From window definitions, it follows that:

- A service can be healthy right now while a long-window SLO still reflects the outage period.
- Consumed error budget does not reset just because an incident changes status.
- Window ratios can shift as new data arrives or the window rolls forward.
- An overall green SLO can still hide short outages or small affected cohorts.

Do not cite "30-day SLO is still green" to dismiss active user symptoms. Nor should you keep an incident marked as ongoing impact solely because a long-term SLO hasn't recovered when current evidence meets criteria and impact is resolved.

Keep two questions separate:

```text
Current:
Are users still impacted, and in what scope?

SLO window history:
How much did this outage affect quality and error budget?
```

Do not tweak thresholds, drop data, or change formulas just to make historical charts look recovered. If measurement misconfiguration is found, address it transparently per team process while keeping accurate impact descriptions.

## 18. Full scenario: two-phase recovery

Suppose an outage caused order timeouts and built up background work.

| Time UTC | Observation | Meaning for recovery |
|---|---|---|
| 10:00 | Order creation errors start rising | Start of symptom window to verify |
| 10:08 | Mitigation applied | No post-action outcome yet |
| 10:12 | API error rate and p95 near baseline | New request path shows recovery signs |
| 10:12 | Backlog still 48,000 tasks | Old task group still needs processing |
| 10:16 | New journey tests pass | Active evidence for selected script |
| 10:18 | Mature new order cohort meets criteria | Final outcome evidence for new path |
| 10:22 | Backlog drops sharply per live data | Does not prove all old orders succeeded cleanly |
| 10:27 | Affected group reconciliation meets conditions | Basis to judge group impact ended |
| 10:30 | Synthesize data and decide per incident workflow | Log conclusion with limits and remaining tasks |

Timestamps only illustrate interpretation. Impact end time must rest on actual evidence, not arbitrarily matching a meeting time or monitor status change.

At 10:12, suitable messaging is:

> New request metrics improved. Orders from the outage window are still processing; the team has not yet confirmed recovery for the entire affected group.

At 10:27, with sufficient evidence, write:

> Outage-window orders were reconciled per defined criteria. New tasks continue meeting requirements in the observation window. No open impact remains in checked scopes; note any areas lacking sufficient data.

If an overdue pending group remains, keep that group in the impact description rather than burying it under "a few follow-ups" while users remain stuck.

## 19. Build a recovery evidence table inside the incident

A short table helps decision-makers assess whether evidence suffices.

| Criterion | Observed result | Source | Scope and window | Assessment |
|---|---|---|---|---|
| New request errors | ~0.18%, with denominator | API graph | Affected endpoint and region | Met in window |
| p95 | 510 ms | APM or suitable latency source | Same scope | Met in window |
| Traffic | Near baseline | Request metric | Same measurement interval | Activity present to evaluate |
| Journey | Selected runs pass | Synthetics | Stated locations and devices | Met for test scope |
| Real users | RUM sample aligns with improvement | RUM | Cohort with sufficient data | State coverage explicitly |
| New orders | Complete on time | Business source | Mature cohort | Met if data confirms |
| Old orders | Reconciled per conditions | Business source and backlog | Outage-window group | Record actual findings |
| Recurrence | None seen in chosen mechanism/window | Multiple sources | Post-intervention | State observation limits |

Do not mark "met" for unchecked sources. If unavailable, write "unverified" and describe substitute evidence.

Each link should have a locked time range, filters, and one-sentence finding summary. Avoid attaching only an overview dashboard without saying which widget or group supports the decision.

A representative trace explains post-fix execution path, yet cannot replace metric denominators or full-cohort outcomes.

## 20. Record impact end time based on evidence

Datadog lets you record customer impact with start and end times in an incident's impact section; this data feeds incident analytics. [Describe an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/)

Therefore keep separate:

- When the intervention was applied.
- When new request metrics met criteria.
- When the backlogged user cohort stopped being impacted.
- When the lead confirmed the conclusion.
- When incident status was updated.

Retrospective confirmation may arrive after impact truly ended. Note the source and precision of the revised timestamp.

Note template:

```text
Recovery verification at 10:30 UTC

Scope:
checkout-api / prod / order placement journey.
Checked regions, versions, and cohorts logged in evidence table.

New requests:
Error rate and latency meet criteria across post-intervention windows.
Sufficient traffic to interpret, with no known telemetry gaps
altering conclusions within examined scope.

User outcomes:
Selected test journeys passed.
Real user data and business sources checked per coverage.

Old impact:
State backlog outcomes, overdue tasks, and data reconciliation clearly.

Impact end milestone:
Per evidence for each cohort, noting imprecise portions.

Remaining:
Preventive work and detailed investigation are not logged as ongoing impact
if actual users are no longer blocked.

Decision:
Lead updates status per team criteria and workflow.
```

Do not automatically use monitor recovery time as impact end time while old tasks stay stuck. Equally, do not let a late note timestamp accidentally extend impact already confirmed ended earlier.

## 21. Define conditions to keep monitoring or re-engage

Once data meets criteria, the team needs to know which signals require further action.

Example conditions for the learning scenario:

- Error rate or latency rises again in the same key group.
- Backlog stops draining or overdue task age grows.
- Order journeys fail again on the identified path.
- Business data shows conflicting or duplicate results.
- An unchecked user cohort reports matching symptoms.
- Telemetry drops, leaving current criteria unevaluable.

Name the responsible person or team watching, sources to monitor, and escalation path per process. No need to spin up dozens of new monitors mid-shift just to feel covered.

If signals recur, verify whether symptoms and scope match. A new failure in another group must be described accurately; linking or reopening incidents follows organizational rules.

A targeted monitoring period distinguishes "enough evidence to transition status" from "no longer need to watch the system."

## 22. Practice verification on a known scenario

Pick data from a permitted learning environment or an incident approved for study. No need to cause real impact for this exercise.

### Step 1: Write user outcome

Describe the task to complete and expected time. Separate API responses from final outcomes.

### Step 2: Select scope and cohorts

List relevant service, environment, journey, regions, or versions. Separate pre- and post-intervention cohorts if processing is async.

### Step 3: Set recovery criteria

Choose error rate, latency, activity volume, business outcome, and backlog impact. Explain why the observation window fits the failure mechanism.

### Step 4: Gather multi-layer evidence

Use graphs and APM for processing; logs or traces for detail; RUM or Synthetics for usage; business sources for final outcomes. Unavailable sources must be noted.

### Step 5: Verify data and denominators

Confirm fresh data, traffic, counting definitions, and cohort maturity. Point out one "0 errors" case that is inconclusive.

### Step 6: Evaluate each cohort

Do not use system-wide averages to ignore a still-impacted cohort. For sparse groups, state limits and supplementary sources.

### Step 7: Write the conclusion

The conclusion must clearly answer:

```text
What portion recovered?
Which evidence supports it?
Which group stays impacted or lacks enough data?
Which timestamps were established?
Which conditions require continued response?
Who owns remaining work per process?
```

The exercise deliverable is a criteria table, an evidence table, and a recovery verification note. One green graph alone does not replace these three parts.

## 23. Conclusions that need rephrasing

| Premature conclusion | Better grounded phrasing |
|---|---|
| "Rollback done so recovered" | "Rollback applied; measuring post-action requests and outcomes" |
| "No more alerts so no more errors" | "Monitor recovered per config; verify underlying data and scope" |
| "CPU normal so users are normal" | "Resources dropped; journey outcomes still need verification" |
| "HTTP 200 means order succeeded" | "API accepted or processed per definition; verifying final order state" |
| "Queue empty means all tasks succeeded" | "Queue drained; checking completions, expirations, and dead-letter" |
| "Synthetic passed so all customers work" | "Script passed under test conditions; cross-checking real traffic and cohorts" |
| "No error sessions seen so no impact" | "No errors in current RUM sample; account for sampling and coverage" |
| "SLO still red so service not recovered" | "SLO reflects history; evaluating current state via suitable criteria" |
| "Old tasks are follow-up so drop from impact" | "Check whether users are still blocked or only preventive work remains" |

Recovery verification achieves its purpose when the team can point to where user outcomes returned, on which data, and within which limits. That grounds incident status decisions while preserving accurate records of historical impact and unfinished work.