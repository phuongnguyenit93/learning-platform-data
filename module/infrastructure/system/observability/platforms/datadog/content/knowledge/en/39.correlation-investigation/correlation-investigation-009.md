# Distinguishing Correlation, Hypothesis, and Verified Cause

Two chart lines rising together, a deployment appearing right before an alert, or one tag accounting for most errors all hold investigative value. They show where to ask questions. They do not by themselves answer why the system behaved that way.

A trustworthy operational conclusion must preserve three layers: what the data directly shows, the explanation being tested, and the mechanism reinforced by appropriate verification checks.

This lesson uses Datadog to organize those layers of evidence. The running scenario involves order-creation errors increasing near a deployment, yet slicing by region and inspecting connection pool configuration shifts the investigation direction. All names, numbers, and timestamps in the scenario are hypothetical data for learning purposes.

## 1. Distinguish Four Statement Types

| Statement type | Meaning | Example |
| --- | --- | --- |
| Observation | What is found in a source, with defined scope | Error rate in region-b is 5% in the selected window |
| Correlation | Phenomena changing or appearing together | Errors rose near the arrival time of a new version |
| Hypothesis | A testable explanation | New pool config makes requests wait for connections |
| Verified cause | A mechanism backed by a chain of evidence and suitable checks | Pool limit was lowered, wait increased per measured mechanism, and dropped after controlled revert |

Not every statement needs the word “maybe.” Some observations are clear enough to state directly. For example, if counters and denominators are right, you can state “451 out of 10,000 requests failed.” What must be restrained is leaping from that figure to causation.

A hypothesis can sound highly plausible and still remain unverified. A verified cause also requires scope: which service, which config, which load pattern, and which portion of symptoms it explains.

You do not need to understand everything about the system before concluding. You need to know what the conclusion rests on and what it leaves uncovered.

## 2. Start from Symptoms Rather Than Naming the Cause

Compare:

```text
Statement A:
The new deployment caused database errors.

Statement B:
Starting around 15:04 UTC, order-creation error rate rose in region-b.
A cohort of requests shows wait time during data operations.
A new version and a configuration change appeared in the relevant window.
```

B allows testing multiple explanations. A picked a cause before stating evidence.

An initial description needs:

- What outcome failed.
- Service, environment, and operation scope.
- Affected cohort.
- Time range and precision.
- Data sources with clear limitations.
- What the team does not yet know.

Template:

```text
Service: checkout-api
Environment: prod
Operation: order creation
Window: 14:45–15:30 UTC
Symptom: increased timeouts and high latency in region-b
Unknown: whether the wait sits in the app, database, or network path
```

Do not write “database died” just because the application logged an exception containing the word database. Exception text describes where the error was detected, which can differ from where the causal mechanism started.

## 3. Correlation Can Arise in Multiple Ways

Two quantities moving together can have different explanations:

| Possibility | Operational example |
| --- | --- |
| A contributes to B | Retries increase dependency load |
| B contributes to A | Slow dependency causes client retries |
| C affects both A and B | Traffic growth increases both CPU and latency |
| A and B reflect the same source | Two dashboards query the exact same metric |
| Cohorts are confounded | New version receives most traffic in the failing region |
| Measurement changed | New instrumentation raises both error count and log count |
| Time coincidence | Two independent activities happen close together |

A hypothesis diagram:

```mermaid
flowchart LR
    T[Traffic or request mix] --> C[CPU rises]
    T --> L[Latency rises]
    L --> R[Retries rise]
    R --> D[Dependency load rises]
```

The diagram does not claim this is every system's mechanism. It shows why seeing CPU and latency rise together is not enough to pick the direction CPU → latency.

To distinguish them, ask what occurred first, which code path is involved, and which comparison separates those possibilities.

## 4. Hypotheses Must Yield Distinguishable Predictions

A strong hypothesis should include:

```text
If mechanism X is occurring under condition Y,
then sign Z will be observed in the selected scope.

If Z is absent in data capable of measuring it,
or a control result contradicts the prediction,
then deprioritize or revise the hypothesis.
```

Example:

| Hypothesis | Specific prediction | Distinguishing check |
| --- | --- | --- |
| New version itself causes errors | Within same region and request type, new version performs worse | Compare version cohorts under identical conditions |
| Server query is slow | Relevant execution/wait time rises on DB | DBM matching exact query and instance |
| Pool is too small | Pending queue and connection acquisition time rise | Pool metrics and corresponding instrumented segments |
| TCP path is slow | Relevant flows show matching shifts | Network telemetry for exact client/server |
| Traffic exceeds capacity | Load or mix shifts before symptoms | Requests, concurrency, and matching baseline |

“There is an infrastructure fault somewhere” does not yield a crisp test. Narrow down to a measurable mechanism and condition.

Google SRE describes troubleshooting as a loop between observation, hypothesis, and testing via data or controlled changes. Mitigation can happen before root cause analysis finishes. [Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/).

The tables and scenario in this lesson apply that method to a concrete Datadog investigation.

## 5. Verify Data Before Debating Causes

An observation needs enough context for others to verify:

| Component | Question |
| --- | --- |
| Source | Metric, log, trace, profile, or event? |
| Identity | Which service, env, version, host, database, or flow? |
| Time | Which fixed window and timezone? |
| Unit | Requests, attempts, tasks, seconds, or percent? |
| Aggregation | Sum, average, percentile, or snapshot? |
| Denominator | Over which set is the rate calculated? |
| Coverage | Any sampling, missing data, or excluded groups? |
| Freshness | Latest data point and ingestion time? |

Two people can argue over root causes while unknowingly looking at two different environments. Confirming scope usually settles disagreements sooner than opening extra tools.

A service-wide error rate graph and a trace from a rarely used endpoint do not share the same scope. If picking a trace to illustrate, state what it represents and what it does not represent.

Never treat a query returning data as confirmation that the query measures the right question.

## 6. Distinguish Action Time, Effective Time, and Observed Time

A deployment can have:

- Pipeline start time.
- Artifact build time.
- Rollout start time.
- Time instances received new config or code.
- Time the first request was observed.
- Time telemetry reached the platform.
- Time a monitor changed state.

In Datadog Deployment Tracking, a version's first/last seen relies on observed traces. New error-type indicators reflect errors not seen in prior versions; they do not prove the new version introduced that error. [Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

Therefore, “the version appeared at 15:00” must clarify which timestamp the source describes.

With one-minute metric buckets and late-arriving events, a gap of a few seconds in the UI is not enough to enforce strict ordering. Record the uncertain interval rather than constructing a timeline with false precision.

Accurate chronological order is an important condition for a mechanism, yet “A before B” alone does not prove “A caused B.”

## 7. Use Change Tracking to Spot Candidates, Then Verify Mechanism

Change Tracking surfaces changes related to services and dependencies, viewable in monitor, service, or dashboard context depending on setup. [Change Tracking](https://docs.datadoghq.com/change_tracking/).

When a change sits near symptoms, log it as a candidate:

```text
Candidate C1:
Pool configuration change on checkout-api in region-b.

Known:
Change record exists within the window.

Unknown:
Which instances applied the runtime value.
When it took effect.
Whether load conditions suffice for the new limit to cause waiting.
```

Do not pick the closest change solely because it is closest. An earlier change might need accumulation time before symptoms emerge; a recent change might be completely independent.

Not seeing a change event also does not prove the system stayed unchanged. Know which sources are collected and whether object names match.

## 8. Scenario: New Version Has a Higher Overall Error Rate

The team observes:

```text
15:00: rollout of version v63 starts.
15:02: pool config in region-b is updated.
Around 15:04: order-creation errors begin rising in data.
15:09: monitor alerts.
```

In the same window, totals by version:

| Version | Requests | Failed requests | Error rate |
| --- | ---: | ---: | ---: |
| v62 | 10,000 | 59 | 0.59% |
| v63 | 10,000 | 451 | 4.51% |

Observed conclusion:

> In the selected request set, v63 has a higher overall error rate than v62.

Unproven conclusion:

> v63 code causes errors.

Why further checking is needed: traffic across the two versions may differ by region, endpoint, customer, or execution path. One version may receive most of an already troubled cohort due to rollout/routing rules.

The summary table shows v63 needs investigation, yet has not separated version effects from traffic mix.

## 9. Slice Cohorts to Uncover Confounded Variables

The same request set split by region:

| Region | Version | Requests | Failed requests | Error rate |
| --- | --- | ---: | ---: | ---: |
| region-a | v62 | 9,000 | 9 | 0.1% |
| region-a | v63 | 1,000 | 1 | 0.1% |
| region-b | v62 | 1,000 | 50 | 5.0% |
| region-b | v63 | 9,000 | 450 | 5.0% |

Math matches the summary table:

```text
v62: (9 + 50) / (9,000 + 1,000) = 0.59%
v63: (1 + 450) / (1,000 + 9,000) = 4.51%
```

Within each region, both versions have identical error rates in the illustrative data. The new version simply handled more traffic in `region-b`, making its overall rate higher.

This weakens the hypothesis “only v63 code causes errors.” It does not prove region itself is the cause. Region is a grouping dimension; inside it may differ config, databases, routing, or workload types.

How to record:

> The difference in overall rate is explained by traffic mix across regions in the current table. Need to check region-b's specific conditions; version is not confirmed as the fault mechanism.

Do not just swap the suspect from “version” to “region” and stop. Find a testable mechanism.

## 10. Preserve the Meaning of Control Cohorts

A healthy cohort helps answer “without the suspected condition, what differs?”

For the example:

| Comparison | What it helps with |
| --- | --- |
| v62 vs v63 in region-b | Isolates version-only hypothesis |
| region-a vs region-b on same version | Finds operational environment differences |
| Before/after config in region-b | Finds changes over time |
| region-b before/after, using region-a as reference | Checks concurrent global trends |

Control cohorts must be evaluated for comparability:

- Do they share the same endpoint and error definition?
- Is traffic equivalent in work type?
- Do dependencies or datasets differ?
- Does one cohort have far fewer samples?
- Is there spillover across shared resources?

If canary and control share one database, a fault in that shared database can degrade both. In that case, two cohorts behaving alike does not prove the version has zero effect; that comparison simply cannot isolate shared-resource effects.

Do not call every before/after comparison a controlled experiment. Time, load, or concurrent config changes may not have stayed constant.

## 11. Distinguish Denominator from Tag Prevalence

A tag appearing frequently in error events may simply be common across all traffic.

Example:

```text
Version v63 accounts for most errors.
Version v63 also accounts for most requests in the failing region.
```

The question needed is:

```text
Within-group error rate = group errors / group requests
```

Not solely:

```text
Error share = group errors / all errors
```

The two numbers answer two different questions.

Watchdog Insights surfaces outliers—tags overrepresented in an event type or linked to higher metrics within the active query/time frame. This is a hint to narrow investigation. Changing scope via an insight also changes the viewed dataset. [Watchdog Insights](https://docs.datadoghq.com/watchdog/insights/).

When following an insight, record scope before and after. A finding may vanish after filtering because the chosen cohort became the baseline of the new view, not necessarily because the issue went away.

An overrepresented tag helps locate a cohort. It is not by itself the causal mechanism.

## 12. List Competing Hypotheses

After slicing, the team maintains these hypotheses:

| Code | Hypothesis | Distinguishing prediction |
| --- | --- | --- |
| H1 | v63 code specifically causes errors | Within same region and workload, v63 still performs worse |
| H2 | region-b pool was lowered too much | Connection wait rises, affecting both versions together |
| H3 | region-b database is slow | Matching query execution or waits rise |
| H4 | Network path to database fails | Relevant flows show matching shifts |
| H5 | region-b load/request mix increased | Denominator, concurrency, or request type changes before errors |

Each hypothesis should have an owner or verification step so it does not linger as an idle guess list.

You do not need an endless list of hypotheses. Pick a handful fitting the architecture and evidence, then update as new data arrives.

If a new observation clashes with the priority hypothesis, keep the observation and adjust the investigation direction. Do not filter it off a dashboard just to keep the story tidy.

## 13. Choose Tests Capable of Changing Decisions

Not all extra data carries equal value. A system-wide CPU graph helps distinguish H2 and H3 less than connection acquisition timing for the exact requests.

Before each step, ask:

```text
Which hypothesis am I testing?
If result A, what is the next step?
If result B, does the next step change?
Does this source actually measure what needs distinguishing?
```

Example test sequence:

| Step | Reason selected |
| --- | --- |
| Confirm runtime pool config | Verify whether change actually took effect |
| Measure connection-acquisition wait | Separate pre-query wait from query execution |
| Inspect queries on exact instance | Check server-side explanation |
| Inspect flows on exact pair | Check specific network hypothesis |
| Compare workload/request mix | Check whether load skews comparisons |

You do not have to run this exact order in every incident. Pick steps with reasonable cost and high distinguishing power in the live architecture.

A vague “open more logs to look” becomes clearer as “find when requests started acquiring a connection and when they obtained one to test H2.”

## 14. From Config Event to Effective Evidence

The event in the example records the pool changing from 40 to 10 in `region-b`. The team must confirm:

- Which pool changed.
- Whether before/after values are accurate.
- Whether both v62 and v63 use this config.
- Which instances loaded it.
- Which source verifies effective timestamp.
- Whether other configs changed in the same operation.

Hypothetical findings:

```text
Config source logs a request to change limit 40→10.
Runtime data confirms instances in region-b scope use limit 10.
region-a still uses 40.
Both versions in region-b share the same pool config.
```

This is stronger evidence than “an event exists on the timeline.” It connects the action to system state.

Yet it still does not prove limit 10 caused errors. Pool 10 might be plenty under a different workload. You must demonstrate it created waiting under the active workload.

An applied change is a fact about state. The impact of that change is a separate question.

## 15. Verify the Mechanism at the Right Measurement Boundary

In the example, the team has instrumentation for:

```text
Parent: entire data operation.
Child: acquire connection.
Child: execute query.
Remaining processing segments identified.
```

Hypothetical observations for several slow requests matching the cohort:

| Segment | Observation |
| --- | --- |
| Acquire connection | Waited ~1.9 seconds |
| Execute query after acquiring connection | ~80 ms in sample requests |
| Pool metrics | Active hits limit 10, pending rises |
| Failed requests | Several timed out waiting for connection |
| Both versions | Identical pattern within region-b |

One sample does not represent the entire population; the team must cross-check multiple matching requests and aggregate metrics. Even so, those boundaries separate “waiting on app resource” from “query executing on server.”

Strengthening causal chain:

```text
Pool limit lowered in region-b
→ available connections insufficient for current concurrency
→ requests wait to acquire connections
→ a subset of requests hits timeout
→ order-creation error rate and latency rise
```

Each arrow needs evidence or must be marked as an inference. If concurrency or connection lifecycles were not measured, note the unconfirmed portions explicitly.

Do not sum overlapping span durations. Do not attribute a long parent span to database server time if the parent includes pool waiting.

## 16. Findings Not Supporting Other Hypotheses Must Be Scoped Accurately

Additional hypothetical data:

| Source | Finding | Appropriate meaning |
| --- | --- | --- |
| DBM | Query latency did not rise proportionally in exact scope | H3 deprioritized for the examined wait segment |
| Network | RTT/errors near baseline on chosen flow | H4 lacks supporting evidence on that flow |
| Request metrics | Checked volume and mix near baseline | H5 does not explain the magnitude of change |
| Profiles | No matching CPU work growth in chosen process | Deprioritize CPU mechanism in that scope |

Do not turn those into “database, network, and CPU definitely have no issues.” They only bound which explanations current data supports.

For instance, fast DB queries once a connection is obtained do not rule out another transaction holding connections too long. That is a different hypothesis about resource lifecycles, not the same question as “is this specific query running slowly?”.

Keeping questions narrow prevents a negative finding from being stretched too broadly.

## 17. Missing Evidence Only Has Value When the Source Can Observe It

Before saying “didn't see X so rule out X,” check:

1. Is the source enabled?
2. Is there fresh data in the window?
3. Is the scope right?
4. Could sampling or snapshots miss it?
5. Can that data type measure that phenomenon?
6. Did the phenomenon last long or occur often enough to appear?

Datadog Query Samples are snapshots and do not necessarily represent all queries. Not seeing a query in samples does not prove it never ran. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

Similarly, profile comparisons need comparable workloads to avoid confusing increased total work with a code regression. [Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

Recording template:

> No increased query latency was observed for the selected normalized query and database instance. Query metrics still have data in the window. This weakens H3 for this cohort; other queries or instances were not evaluated.

Scoped statements let others rely on evidence without guessing its boundaries.

## 18. Multiple Screens Do Not Equal Multiple Independent Pieces of Evidence

A single fault can appear in:

- An error rate metric.
- A monitor using that exact metric.
- A dashboard copying the monitor's query.
- An automated summary reading the same data.

Four representations can trace back to a single source. Do not count that as four independent confirmations of a mechanism.

Conversely, sources measuring different boundaries complement one another:

| Evidence | Role |
| --- | --- |
| Runtime config | Confirms actual pool limit |
| Pool gauge and acquisition timing | Confirms waiting mechanism |
| Request outcome | Confirms processing impact |
| Code or deployment config | Explains how the limit was applied |
| Controlled intervention | Tests prediction when conditions change |

These sources can still share instrumentation or common biases. Understand how they relate rather than counting links.

If an AI summary quotes the investigator's own note, that summary does not become fresh evidence for the note.

## 19. Design Interventions to Test Specific Predictions

During an active incident, actions must follow team permissions and runbooks. A mitigating intervention can also yield evidence, yet restoring users remains the primary operational goal.

In the example, if procedures permit restoring the previously verified limit, the team plans:

```text
Target:
checkout-api pool in region-b.

Action:
Restore limit from 10 to 40 using authorized mechanism.

Keep context steady:
Avoid changing v62/v63 in the same operation if unnecessary.
Record traffic, routing, and concurrent changes.

Predictions:
Pending queue and connection acquisition time drop.
Pool-related timeouts drop.
Request latency/errors improve while workload remains representative.

Monitor side effects:
Do database and dependencies maintain healthy state?
```

This is a learning plan, not an instruction to execute on production.

Do not treat “changing one factor” as an absolute guarantee. Updating a pool might reset connections or restart processes. If that happens, document it as part of the intervention and evaluate whether it could explain the result.

## 20. Interpret Post-Intervention Improvement

Suppose the timeline records:

| UTC Time | Observation |
| --- | --- |
| 15:16 | Value 40 applied and confirmed in scope |
| 15:17 | Pending queue and connection acquisition time drop |
| 15:19 | Error rate and latency return near baseline |
| 15:19–15:29 | Traffic remains representative, both versions stay running |
| Afterward | Cross-check backlogged tasks per separate criteria |

Results align with H2's predictions. This is stronger evidence than an event merely occurring near errors.

Still ask:

- Were there concurrent scaling, routing, or dependency changes?
- Did traffic or request mix drop?
- Did telemetry stay active with identical definitions?
- Did the intervention reset state independently of the pool limit?
- Was the window long enough to observe the conditions that triggered errors?
- Are earlier users still experiencing residual effects?

An appropriate conclusion:

> Within region-b and recorded workload, restoring the pool limit was accompanied by reduced connection-acquisition wait before request errors/latency improved. Versions were held steady during that window. Evidence supports the connection-exhaustion mechanism; continue checking concurrent factors and verify in an appropriate reproduction environment.

Do not write “rollback succeeded so the deployment was root cause.” Rollback can alter multiple factors, and saying “rollback” must specify exactly what was reverted.

## 21. Recovery After Restart Does Not Uniquely Identify Cause

A restart can:

- Release held state or resources.
- Recreate connections.
- Load fresh configuration.
- Shift traffic to other instances.
- Reset caches to a different state.
- Temporarily alter workload.

Thus, a restart improving the system is a useful observation with multiple explanations.

A record should note:

```text
Restart reduced symptoms within the observed window.
Cannot distinguish whether cause was connection state, reloaded config,
or another restart side effect.
Need to inspect pre-restart state and recurrence conditions.
```

You do not need to leave a system broken just to gather “clean” evidence. When immediate mitigation is needed, follow runbooks and keep conclusion certainty proportional.

If only post-restart data exists while pre-restart data is missing, final cause may remain undetermined. Recording the gap is a valid outcome, alongside choosing targeted instrumentation for next time.

## 22. Reproduce the Mechanism in an Appropriate Environment

You do not need to re-break production to meet a “verified” standard.

A test in a learning or staging environment can hold:

- The same relevant code path.
- Clearly recorded version and config.
- Meaningful workload type, concurrency, and data.
- Known dependency limits.
- Measurements for acquisition time, pending queue, and outcomes.
- Controlled cleanup/reset between runs.

Illustrative design:

```text
Run representative workload with pool 40.
Record baseline connection wait and request outcomes.

In an authorized test environment:
Apply pool 10, holding defined conditions steady.
Inspect pending queue, acquisition time, and timeouts.

Restore pool 40 using the same procedure.
Check whether the mechanism reverts as predicted.

Repeat as needed to separate from random noise.
Record which factors still differ from production.
```

This describes a verification plan, not load commands or ready-to-run configs.

If it fails to reproduce, do not conclude H2 is false or the test environment is “unreliable.” Check missing conditions: connection hold time, workload mix, dependency latency, or other limits.

## 23. A Verified Cause Must Explain Both Scope and Mechanism

In the scenario, a reinforced conclusion can read:

> The pool limit in region-b was lowered from 40 to 10 and took effect on both versions. Under active workload, connection wait increased and a subset hit timeouts. Restoring the limit reduced the waiting mechanism while versions and workload stayed relatively steady. Testing in a suitable environment reproduced the same mechanism under the low limit.

This conclusion answers:

| Question | What is explained |
| --- | --- |
| Why was region-b degraded? | Config took effect in region-b |
| Why did both versions fail? | Shared the same pool condition |
| Why did v63 have higher overall rate? | Received more traffic in region-b |
| Why were requests slow? | Waited for connections before querying |
| Why did reverting help? | Constraint condition changed as predicted |
| Conclusion limits? | Tested workload, scope, and environment |

“Verified” does not mean every question about the system is closed. Why the bad config shipped or why pre-release checks missed it may still be unknown.

Yet do not weaken an evidenced mechanism just because organizational factors remain unclear. Separate the layers of explanation.

## 24. Distinguish Trigger, Mechanism, Contributing Factors, and Prevention Gaps

A cause profile can span multiple layers:

| Layer | Example in scenario |
| --- | --- |
| Trigger | Pool config changed and took effect |
| Proximate mechanism | Connection wait followed by timeout |
| Contributing condition | Connection hold time and active concurrency |
| Propagation path | Requests queued; retries may amplify load |
| Detection gap | Monitor only fired after evaluation window |
| Prevention gap | No config validation matched to workload |

Do not treat “human error” as a complete technical mechanism. Understand how the system allowed that value to take effect and why impact emerged.

Also do not invent organizational flaws. If you have not checked review or validation workflows, log that as a follow-up question rather than concluding the team “has no process.”

An incident can require multiple conditions co-occurring. Finding a trigger does not erase the role of pool design, transaction lifecycles, or retry policies.

## 25. Use Automated Results as Context-Aware Support

Datadog Watchdog RCA combines sources like APM, deployment tracking, infrastructure metrics, and log anomalies to automate preliminary investigation. Docs distinguish root cause, critical failure, and impact; supported root-cause coverage has specific boundaries. [Watchdog RCA](https://docs.datadoghq.com/watchdog/rca/).

When a tool suggests a cause:

1. Read the entity and window.
2. Open the data it references.
3. Compare against known impact scope.
4. Check whether the suggested mechanism fits architecture.
5. Seek evidence distinguishing it from competing hypotheses.
6. Distinguish tool output from what the team has verified.

Even if the UI uses the label “Root cause,” preserve that context in records:

> Watchdog suggested a version change within its analysis scope. The team checked cohorts and is evaluating a concurrent config change.

Do not rename product terminology; simply distinguish system-generated output from the team's operational confirmation.

An automated finding not surfacing a cause also does not prove no discoverable cause exists. Data, failure type, or scope may fall outside what that capability covers.

## 26. Separate Action Decisions from Causal Certainty

During an active incident, mitigation decisions can be made before full root cause is known.

Two distinct questions:

```text
Is there enough evidence to choose an action aligned with permissions/runbooks and impact-reduction goals?

Is there enough evidence to declare a mechanism a verified cause?
```

A narrow-scope action backed by a runbook and measurable outcomes can be justified while hypotheses retain uncertainty. That does not automatically promote the hypothesis to a final conclusion.

Conversely, you do not need to test every hypothesis via an impactful change. Reading runtime config or comparing cohorts can settle a question cleanly.

Decision note template:

```text
Observation:
Pool wait and timeouts rose in scope.

Priority hypothesis:
New pool limit is insufficient for current workload.

Action per permissions/runbook:
State exact target and expected value.

Rationale:
Baseline and outcome tracking are available.

Unknowns:
Role of concurrent factors or state reset.

Verification:
Waiting mechanism, request outcomes, and dependency impact.
```

This is a transparent decision under uncertainty, not a claim that the entire cause is known.

## 27. Express Conclusion Levels Others Can Rely On

You can use these phrasing levels:

| Level | How to write |
| --- | --- |
| Observation | “In the selected data, ...” |
| Correlation | “Two phenomena appear close together / in the same cohort; causal direction undetermined” |
| Hypothesis | “If X causes Y via mechanism Z, we expect to observe ...” |
| Supported | “Evidence A, B aligns with and weakens explanation C” |
| Verified within scope | “Mechanism confirmed by data and check ..., bounded to ...” |
| Insufficient data | “Cannot distinguish X and Y due to missing ...” |
| Deprioritized | “Current results do not support X in scope ..., without ruling out all cases” |

There is no need to assign “90% certain” without a model or method producing that figure. Describing what was checked is usually far more useful than a gut-feel percentage.

A solid conclusion can state both what is known and unknown without turning vague:

> Connection-waiting mechanism is confirmed for the examined cohort. Why the config value bypassed validation is not fully determined; that belongs in post-incident analysis.

## 28. Preserve a Trail of How Hypotheses Evolved

Datadog incident timelines can hold responder notes, graphs, and links recording investigative work. Notes can carry appropriate timestamps when adding retrospective details. [Incident Timeline](https://docs.datadoghq.com/incident_response/incident_management/investigate/timeline/).

Suggested log:

```text
15:10 — Observation:
v63 has high overall error rate; suspected deployment.

15:12 — Update:
Within each region, v62/v63 show similar rates.
Deprioritizing version-only hypothesis.

15:14 — Evidence:
Runtime pool in region-b is 10; pending/acquisition wait rose.
Prioritizing pool config hypothesis.

15:16 — Action:
Record target, value, identity, and verification source.

15:19 — Result:
Pool wait dropped before errors/latency neared baseline.
Recorded traffic and concurrent changes.

Post-investigation:
Record reproduction results, verified mechanism, and unconfirmed items.
```

Do not rewrite history as if the team knew about the pool config from the moment the alert fired. The evolution of assessments helps recipients understand action rationale and improves evidence gathering.

If an earlier note contains a material inaccuracy, add a clear correction rather than leaving two contradicting conclusions unexplained.

## 29. Scope Supplemental Telemetry to Open Questions

An investigation gap does not mean collect everything.

| Open question | Targeted data |
| --- | --- |
| Wait before query or inside query? | Span/timing for boundaries needing separation |
| Did version receive different workload? | Appropriate cohort dimension on chosen source |
| Where was config loaded? | Runtime metadata or config state |
| Did user task complete? | Business outcome with clear unit |
| Unknown which query/flow is involved | Supported identity or propagation |
| Only post-reset data exists | Pre-reset snapshot or telemetry for next time |

Pick tags with distinguishing value like `service`, `env`, `version`, or `region` by design. Do not add user ID/request ID as tags on every metric just to trace individual requests.

Identity details belong in logs, traces, or event sources per need and policy. Choosing the right source cuts costs and avoids creating noisy telemetry that fails to answer questions.

Any new measurement must have a definition and a consumer. If you do not know which observation would change a decision, revisit the need before expanding collection.

## 30. Cause-Verification Brief Template

```text
Symptom:
What users or the system failed to achieve.

Scope:
Service, env, version, cohort, and time range.

Observations:
Direct statements from sources, with denominators and precision.

Correlations:
Co-occurring phenomena, without assigning mechanism.

Hypotheses:
Explanations and predictions for each hypothesis.

Checks:
Sources read, control cohorts, or procedural interventions.

Results:
What was seen, what was not seen, and source observability.

Mechanism:
Data-backed step chain, marking inferences.

Concurrent factors:
Other changes, workload, or state resets to account for.

Conclusion:
Verification level and applicable scope.

Limitations:
Missing data, sampling, environment differences.

Next:
Preventive actions, owners, and verification criteria.
```

Briefs do not have to be long in every section. What matters is that readers know which claims have evidence and how that evidence drives decisions.

## 31. Exercise on a Known Scenario

Use learning data or an incident you are permitted to analyze. No system changes are needed to complete the exercise.

### Step 1: Rewrite the Symptom

Remove causal names from the opening sentence. Record scope, timing, failed outcomes, and sources.

### Step 2: Pick Three Existing Statements

Label each as observation, correlation, or hypothesis. If any sentence already asserts a cause, list the evidence currently backing it.

### Step 3: Formulate at Least Two Competing Hypotheses

Each needs a prediction and a check capable of weakening it.

### Step 4: Check Cohorts and Denominators

Slice by one meaningful dimension. Explain whether aggregate results were skewed by cohort mix.

### Step 5: Build the Mechanism Chain

Draw arrows from conditions to symptoms. For each arrow, cite the source or mark unconfirmed.

### Step 6: Evaluate an Intervention or Existing Outcome

If a rollback/restart occurred, identify which factors changed together. Do not treat improvement as sole proof of one specific cause.

### Step 7: Write Conclusion at the Appropriate Level

Conclude verified, supported, or insufficient data. State the next step with the highest distinguishing power.

The deliverable is a hypothesis matrix and a conclusion brief inspectable by others. An “insufficient data” conclusion with a sharp next question still beats a confident cause built solely on temporal proximity.

## 32. Reasoning Leaps to Avoid

| Leap | Adjustment |
| --- | --- |
| “Errors followed deployment, so deployment caused errors” | Check effective timing, cohorts, and concurrent changes |
| “Tag holds most errors, so tag is the cause” | Check denominator and mechanism tied to cohort |
| “Both versions fail, so code is completely blameless” | Check shared dependencies and spillover effects |
| “No sample means phenomenon didn't happen” | Check coverage and measurability |
| “Four dashboards confirm it, so four independent proofs” | Trace back to underlying data source |
| “Restart helped, so cause is known” | Separate states/configs altered together |
| “Rollback worked, so every change in that release was broken” | Point out which intervention and mechanism were tested |
| “AI says root cause, so no verification needed” | Open evidence and keep product scope in mind |
| “Don't know everything yet, so cannot mitigate” | Decide per permissions/runbooks and appropriate evidence |
| “Mitigated impact, so cause is verified” | Separate action outcome from mechanism conclusion |
| “Operator is the entire root cause” | Analyze system conditions and actual mechanisms |
| “Must reproduce on production to be sure” | Choose appropriate evidence and test environment |

Evidence-based investigation preserves the boundary between what was seen and what is being explained. Datadog helps connect signals; investigators use scope, predictions, and verification checks to turn those links into a clear conclusion about mechanism—along with the limits still needing attention.
