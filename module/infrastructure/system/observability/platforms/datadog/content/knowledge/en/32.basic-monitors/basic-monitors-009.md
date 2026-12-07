# Testing Monitors with Real Data and History

A monitor saving successfully does not prove it detects the exact problem the operations team needs to know about. You must test the query, time-based evaluation, state transitions, group scope, and notification path using data meaningful to the real system.

This lesson belongs to the **Basic Monitors** chapter and guides how to use permitted history to evaluate Datadog monitors before and after changes. All illustrative figures, metric names, and outcomes in this lesson are constructed; the workflow is meant for learners to apply to real data within their assigned work scope. This article does not read real Datadog accounts, create/edit monitors, induce system faults, or send test notifications.

## 1. Define Test Questions Before Opening Graphs

A clear plan needs to state which scenario the monitor must detect and what recipients do when it appears. "Alert when CPU is high" is not enough to classify a notification as useful or noisy without scope and actionable intent.

Constructed intent example:

```text
Target:
  Checkout workers in the assigned environment

Must detect:
  CPU utilization per the chosen query requiring operations team investigation

Must distinguish:
  Expected short spikes, worker lifecycle changes,
  missing data, and sustained conditions requiring intervention

Expected outcome:
  Right group, right timing, right state, and actionable notifications
```

This goal must be clarified by the owning team against real needs; it does not automatically turn every CPU spike into a user-facing incident.

Separate the test questions:

| Question | Required evidence |
|---|---|
| Is the definition accepted? | Syntax/schema and matching validation outcome |
| Does the query see the right data? | Source, filters, tags, units, and real dataset |
| Does the condition catch history accurately? | Post-evaluation values and independent incident labels |
| Do states change properly? | Per-group transitions alongside relevant configuration |
| Do notifications reach the right place and read clearly? | Separate evidence for message/routing/delivery |
| Upon new rollout, does behavior hold? | Runtime observation on the recorded config version |

Each test answers only what it actually observes. A graph showing a line does not prove routing works; receiving a test message does not prove the query crossed the threshold on real data.

## 2. Record Config Version and Data Scope

Before reading history, record the configuration to which conclusions apply:

- Monitor ID, type, name, and owner.
- Full query, source, and group keys.
- Unit/type, formula, modifiers, interpolation, and rollup if any.
- Evaluation window, aggregation, delay, and full-window condition.
- Warning/alert/recovery along with operators.
- Missing-data behavior, group lifecycle, and related options.
- Notification rules, message, recipients, and downtime if within test scope.
- Timestamp when configuration was captured and version/baseline identifier.

Do not record only the monitor name: names can change, and the same ID may have run multiple configurations over the historical span.

Illustrative lab query:

```text
avg(last_5m):avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host} > 85
```

Assume `lab.worker.cpu_pct` is a 0–100 gauge and filters/grouping match the contract. A test threshold set might include warning 70, critical 85, warning recovery 60, and critical recovery 75; all are purely illustrative, not production thresholds.

If the real query is an error ratio or percentile, record the full dataset and aggregation. A reasonable-looking number computed over the wrong denominator or wrong request set invalidates downstream evaluation steps.

## 3. Validation, Preview, Runtime, and Test Notification Are Separate Layers

Datadog provides the [Validate a monitor](https://docs.datadoghq.com/api/latest/monitors/validate-a-monitor/) endpoint to check monitor definitions. Passing at the config layer does not prove data or operational impact are right.

Testing model:

```mermaid
flowchart TD
    A[Goal and versioned configuration] --> B[Verify definition and query]
    B --> C[Read permitted real source data]
    C --> D[Preview and compute evaluation over historical segments]
    D --> E[Compare against independent scenario labels]
    E --> F[Observe runtime per deployment scope]
    F --> G[Verify message, routing, and delivery separately]
    G --> H[Document conclusions, limits, and next edits if needed]
```

In a read/design-only workflow, you can complete the historical parts and mark runtime/delivery as untested. Do not create extra monitors or fire notifications solely to mark every box "PASS."

If using the validation API in assigned work, use appropriate credentials and permissions without pasting them into reports. This lesson does not call the validation endpoint or run API libraries; it only cites the reference to distinguish each test layer's capabilities.

## 4. Pick Historical Segments Likely to Expose Weaknesses

One normal hour is not enough to conclude a monitor fits all on-call shifts. Pick ranges covering goal-relevant scenarios where data remains within retention/queryable bounds.

| Historical segment | Why inspect it |
|---|---|
| Normal load | Understand baseline and unnecessary messages |
| Peak/off-peak hours | Check cyclic variations |
| Recorded incident | Verify detection of the right group and timing |
| Expected brief spike | Check noise suppression per goal |
| Recorded rollout/maintenance | Separate expected behavior from emerging issues |
| Missing or late data | Check non-threshold policies |
| New/disappearing groups | Check lifecycle and coverage |
| Recovery phase | Check holding/exiting state and recovery content |

Select based on system reality; every scenario does not need to fit inside one single window. When data is missing or past retention, note missing evidence rather than guessing history.

Include segments without known incidents too. Tuning thresholds solely on segments that once alerted makes it hard to tell what the monitor misses or how it behaves on normal baselines.

When comparing two configurations, keep the same history, scope, and labeling rules. Changing both dataset and thresholds before comparing notification counts makes differences hard to isolate.

## 5. Scenario Labels Must Be Independent of the Monitor Itself

To know whether a monitor detects accurately, you need a source establishing the scenario outside the monitor having alerted. That source can be investigation notes, incident timelines, permitted business logs, deployment changes, or verified user-impact observations.

Do not use "monitor alerted" as the sole criterion for labeling "problem needing alert," and then calculate detection rate against that same label. Circular evaluation cannot measure real monitor value.

For each selected scenario, record:

```text
Scenario reference:
Time and timezone:
Actually affected group/service:
Symptoms and required action:
Permitted evidence source:
Estimated onset and recovery window:
Label confidence level:
```

Onset times can differ by resource, application symptom, and user impact. Pick a definition matching the monitor's goal and keep it consistent when measuring latency.

If the team has not agreed whether a segment was an actionable incident or tolerable jitter, keep the label **uncertain** and note why. Forcing every case into true/false can yield a superficially precise number lacking foundation.

Do not put sensitive payloads into labeled datasets just to convince readers. Store links to evidence where access controls match and summarize minimal technical facts in the report.

## 6. Read Source Data, Evaluated Data, and Transitions in Their Proper Roles

Monitor pages provide views for source data, evaluated results, and state transitions; availability depends on monitor type and page experience. Datadog describes them at [Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/).

| View | Used to answer |
|---|---|
| Source Data/History | Which data series is the query seeing? |
| Evaluated Data/Evaluation | What is the value after window aggregation conditions? |
| Transitions | When did groups change state? |
| Event/notification context | What was recorded or sent in that context? |

UI labels can vary between current and legacy experiences; keep the meaning of each evidence type straight instead of memorizing button positions.

Example of five constructed equally weighted points:

```text
10, 20, 30, 40, 50
Average = 30
```

A source graph may show the final point at 50 while evaluation using window average compares 30 against the threshold. The two numbers need not match. [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/) explains the difference between source series and values reduced over the evaluation window.

Select the exact group when reconciling. An overall timeline or a filter showing only currently alerting groups may omit groups that existed during a past incident.

Empty cells or non-reporting segments must also be interpreted per source, lifecycle, and policy; do not mark them as 0 or OK in test tables automatically.

## 7. Use Evaluation Preview to Assess Proposed Configurations

In the editor, Evaluated Data preview shows how the monitor **would** evaluate data under the current query and thresholds; Source Data preview shows query output before alert logic. Documentation describes this capability at [Configure Monitors — Preview graphs](https://docs.datadoghq.com/monitors/configuration/#preview-graphs).

A preview reading workflow:

1. Select the historical range and group from the test set.
2. Verify the source query sees the right data.
3. Reconcile computed values against the recorded aggregation/window.
4. Inspect state transitions the proposed configuration would produce.
5. Compare timing and groups against independent scenario labels.
6. Record configuration, test range, and anything preview does not support.

Do not call this outcome "the monitor sent notifications then" when previewing a new configuration over past data. It is evidence of hypothetical behavior for the candidate config, not a replacement for the old config's runtime history.

After editing a threshold or query in the editor, preview updates to reflect the new rules. Record the candidate version so recipients do not compare a fresh preview screenshot against an old event assuming both came from the same config.

You do not need to click Save just to read a proposal if the workflow allows pre-save preview. If the feature is unavailable for your monitor type/account, note the limitation and use another permitted reconciliation method.

## 8. Reconstruct an Evaluation Point with Matching Query and Window

When an evaluation value looks questionable, pick one specific timestamp and recompute over the exact scope instead of eyeballing the whole chart.

Lab example:

```text
Evaluation timestamp: 12:00
Window: 5 minutes
Evaluation delay: 2 minutes

Data range to reconcile timewise:
  11:53 → 11:58
```

Keep exact query, filters, groups, formula, modifiers, and aggregation. For simple checks, you can use a query value in a Notebook for the same window; Datadog explains this at [Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/).

Checklist table:

| Component | Monitor | Reconciliation query |
|---|---|---|
| Source and metric | Exact selected source | Same source |
| Scope/group | Relevant host/service | Same tags and group |
| Timeframe | Window matching evaluation/delay | Matching fixed range |
| Formula/modifier | Full meaningful expression | Do not drop functions or alter order arbitrarily |
| Reduction | Average/max/min/sum/percentile per config | Matches evaluation intent |
| Unit | Numeric value monitor compares against threshold | Same numeric unit |

With arithmetic or `as_count()`, do not assume a similar-looking widget shares the same evaluation path. Only conclude equivalence after aligning the relevant aggregators and order of operations. See [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

If results still differ, record data points, interval/rollup, availability times, and unreproducible portions. A mismatch can indicate missing context rather than proving a product bug.

## 9. Current History Can Differ from Data Available at Runtime

A backfilled point appearing on a chart after an event does not prove it existed before the monitor decided. Likewise, the current query/thresholds can differ from the configuration active on the incident day.

Constructed example:

```text
10:00 — metric point timestamp
10:02 — monitor runs the evaluation under investigation
10:04 — the 10:00 point reaches the query path
10:10 — operator opens graph, sees point at 10:00
```

When reading history at 10:10, keep the fact "arrived at 10:04" if explaining the 10:02 outcome. Datadog describes data seemingly present on graphs that earlier triggered NO DATA at [Adjusting No Data alerts for metric Monitors](https://docs.datadoghq.com/monitors/guide/adjusting-no-data-alerts-for-metric-monitors/).

Build a timeline containing:

- Time of symptom or labeled scenario.
- Timestamps of relevant data.
- Data availability time when determinable.
- Evaluation time/window/delay.
- Active query/configuration version.
- Observed actual transitions and notifications.

Previewing over existing data helps pick future configurations, yet cannot automatically recreate every past data constraint or admin action. Distinguish clearly what is reconstructed from what was observed in real history.

## 10. Test Entry Paths, Recovery Paths, and Missing Data Alike

A monitor needs testing beyond segments where `x` exceeds critical. A minimum matrix should cover the branches of the chosen config:

| Case group | What to check |
|---|---|
| Normal baseline | Produces no unnecessary actions per goal |
| Near warning | Operator, exact boundary values, and warning actions |
| Crossing critical | Accurate detection group/timing |
| Boundary oscillation | State flip rate, recovery threshold effect |
| Dropping yet short of recovery | Does held state match design? |
| ALERT down to WARNING | Does wording still call for appropriate watching? |
| Recovering to OK | Right threshold, right window, sufficient data |
| Genuine zero | Not confused with missing measurements |
| Missing interval / empty window | Missing-data policy and skip potential |
| Late-arriving points | Delay and availability evidence at evaluation |
| New/disappearing groups | Lifecycle, coverage, and related messages |

Recovery thresholds have state memory: the same `x` can keep or leave an alert depending on prior state. Cross-reference [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/) and test both rising and falling branches.

Monitor state is also not always identical to an individual evaluation result. Datadog distinguishes evaluation from group-retained state, including skips or auto-resolve, at [Troubleshooting Monitor Alerts](https://docs.datadoghq.com/monitors/guide/troubleshooting-monitor-alerts/).

Therefore, do not take one bad evaluation cell and claim exactly one notification fired, or see OK state and assume the latest evaluation had healthy data. Inspect transitions and related mechanics too.

## 11. Measure True Positives, False Positives, and Misses on the Same Scenario Unit

Pick an evaluation unit before counting. One incident can trigger multiple groups and multiple renotifies. Counting every notification as a "detected incident" easily inflates numbers.

You can use a team-defined episode convention: related transitions/notifications belonging to the same scenario, group, or scope within an agreed window. Document grouping rules and how alerts map to scenarios; never change conventions between candidates.

| Symbol | Meaning in labeled dataset |
|---|---|
| TP | Target scenario properly detected by the monitor |
| FP | Alert episode not corresponding to a scenario needing action per goal |
| FN | Target scenario missed or not properly detected by the monitor |
| Uncertain | Insufficient evidence to assign true/false reliably |

**Completely constructed** example: a set of 10 target scenarios. Candidate A catches 8, misses 2; produces 12 episodes total, of which 4 are extra alerts per the chosen convention:

```text
TP = 8, FP = 4, FN = 2

Precision = TP / (TP + FP) = 8 / 12 ≈ 66.7%
Recall    = TP / (TP + FN) = 8 / 10 = 80%
```

This is an illustrative calculation, not a Datadog benchmark or real system outcome. If the denominator is 0 or labels are insufficient, mark undefined rather than inventing percentages to fill a table.

These two metrics still do not tell whether alerts arrived late, went to the wrong person, or lacked context. Pair them with the operational measurements below to assess actionability.

## 12. Latency, Noise, and Recovery Must Be Measured Separately

Pick start anchors per the agreed goal. For example, if a scenario starts at 10:00, the monitor transitions to alert at 10:06, and real delivery arrives at 10:07:

```text
Latency to alert state: 6 minutes
Latency to received notification: 7 minutes
```

Do not combine both quantities into one unnamed number. The gap can involve cadence, evaluation window/delay, late data, or delivery path; attributing shares requires evidence per stage.

Alongside precision/recall, you can record:

- Time from target symptom to corresponding transition.
- Time to actual received notification if verified.
- Count of episodes, groups, and related notifications/renotifies.
- Count of back-and-forth flips creating no new action.
- Alert hold time after the signal improved per chosen criteria.
- Span of missing-data intervals or uncovered scenarios.

A monitor returning to OK per query rules does not prove all user impact ended. If service recovery time is needed, measure it with an appropriate impact source alongside monitor recovery time.

When few scenarios exist, review each case individually rather than reporting only averages. Missing one critical case can matter far more than cutting several low-impact background alerts.

## 13. Compare Candidates Without Optimizing Notification Count Alone

Keep history, labels, and episode conventions fixed when comparing configurations. Change one purposeful set of factors, then explain how it shifts outcomes.

Continuing the **constructed** example from Section 11:

| Candidate | TP | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| A | 8 | 4 | 2 | 66.7% | 80% |
| B | 7 | 1 | 3 | 87.5% | 70% |

B has fewer extra episodes and higher precision, yet misses more in this set. You cannot use the FP column alone to declare B better. Inspect the missed scenario, latency, and goals the team accepts.

Repeatedly tuning thresholds against the same handful of known cases can fit those cases tightly while lacking evidence for other spans. Hold out another historical slice or subsequent period to validate after selecting a candidate.

One way to log a change:

```text
Candidate A:
  Recorded baseline configuration.

Candidate B:
  Changed evaluation window only to cut short spikes per goal.

Held constant in comparison:
  Source, filters, groups, scenario labels, and episode counting unit.

Read outcomes:
  Detections/misses, detection latency, recovery, and notification count.
```

Do not change threshold, window, filter, and missing-data policy simultaneously and credit all differences to one new threshold. If multiple parts must change, describe it as a new design and note limits in causal attribution.

## 14. Test Notifications Verify the Notification Path, Not the Query

Datadog offers Test Notifications for supported monitor types. Testers pick an available transition/group and click Run Test to send to configured users and services. Tests create events and titles prefixed with `[TEST]`; see [Notifications — Test notifications](https://docs.datadoghq.com/monitors/notify/#test-notifications).

Because it sends real messages, run it only within assigned test recipients and channels. Do not click this button on a monitor pointing to a production on-call team just to proofread wording.

Separate conclusions:

| Evidence | Conclusion that can be drawn |
|---|---|
| Message preview | How conditional branches render in a test context |
| Test Notification arrived at lab destination | Test delivery path/content work within that scope |
| Runtime transition with event and delivery | Operational evidence exists for that recorded transition |
| Query validation succeeded | Definition accepted at the corresponding validation layer |

A `[TEST]` notification is not an incident detected on source data. Exclude them from runtime TP/FP/episode stats per chosen convention, or log them separately.

Check needed branches: warning, alert, step-down to warning, recovery, and no-data if configured. Inspect groups, tag variables, investigation links, units, action instructions, and real recipients. A template looking right for one group does not prove it handles other groups or missing fields.

This lesson does not click Run Test, send emails/chats/webhooks, or receive real delivery evidence. Mark that part as not performed when applying the lesson in read-only scope.

## 15. Muting or Manual Resolve Does Not Provide Natural Recovery Evidence

The status page includes a Resolve action. Current documentation describes it as temporarily setting state to OK until the next evaluation, after which evaluation resumes normally from data. See [Monitor Status Page](https://docs.datadoghq.com/monitors/status/status_page/).

If used in a permitted test exercise, log the intervention separately. Do not count it as a "reached recovery threshold" case when data never proved it.

Downtime/muting silences per configuration without preventing state transitions. Cross-reference [Downtimes](https://docs.datadoghq.com/monitors/downtimes/) when reviewing historical spans containing maintenance.

Mechanisms to flag separately in the test set:

- Manual Resolve or config edits while alerting.
- Auto-resolve due to missing data.
- Downtime/muting and corresponding notification policies.
- Test notifications and test events.
- Group lifecycle end or eviction from status.

Receiving no notifications during a muted period does not mean the query failed to detect. An OK state after manual intervention does not prove natural conditions recovered. History remains useful so long as these factors are explicitly annotated.

## 16. Observe Runtime After Changes Within Appropriate Scope

History helps pick a candidate; runtime shows how it behaves on fresh data and real operational paths. If assigned work includes deployment, use scope and recipients suited to the verification phase.

Before deploying, preserve chosen baseline/query/options and rollback steps. Verify exact monitor ID when updating an existing resource; do not rely solely on a name that could collide.

During initial observation:

1. Confirm the query sees the target groups.
2. Watch data sufficiency, evaluations, and relevant skips/no-data.
3. Reconcile transitions against goals, especially around warning/recovery zones.
4. Verify message/routing/delivery within the actually tested scope.
5. Note which new data exposes limits compared to the historical set.

If running a parallel candidate monitor, manage its lifecycle and destinations cleanly to avoid duplicate unowned notifications. If your organization uses other suitable test modes, check real conditions; do not assume every account has identical features.

The observation window must cover scenarios meaningful to the source. A sparse scheduled workload cannot be declared well-covered after a short quiet period with no runs. Recording "case not yet encountered" differs from "case verified working."

If the candidate increases noise or misses target cases, execute the prepared baseline/rollback and document why. Do not lengthen wait times or raise all thresholds just to cut notification counts without reviewing affected cases.

## 17. Practice Scenario: Inspecting a Late Alert

Suppose a learner is assigned to review a monitor and an incident timeline with appropriate permissions. The timestamps below are purely constructed illustrations:

```text
10:00 — target scenario starts per verified label
10:03 — part of the metric with earlier timestamps becomes available
10:06 — monitor transitions to ALERT for group checkout-a
10:07 — notification appears at permitted test destination
10:20 — monitor signal meets recovery condition
```

**Keep the question clear.** The team wants to understand latency rather than assuming the monitor is broken. Record the query version, window/delay, aggregation, and missing-data settings at that time.

**Inspect three graph layers.** Pick group `checkout-a`, view source, evaluation, and transitions. Do not use a service-wide source graph to compare against a per-host evaluation without narrowing scope.

**Reconstruct one point.** Take the 10:06 evaluation, determine the delay-shifted window, and inspect data that could have arrived. Check arithmetic/rollup if values do not match eyeballed source points.

**Measure two latencies.** On these illustrative marks, time to ALERT is 6 minutes and time to destination is 7 minutes. More evidence is needed before attributing exact portions to ingestion, evaluation, or delivery.

**Test candidates on history.** If proposing a shorter window/delay, preview on the same set containing both short spikes and late data. Note early-detection gains alongside noise/no-data risks; do not inspect just one incident.

**Conclude within scope.** You might find evaluation settings fit yet detect slowly relative to goals, or detect on time yet deliver slowly. Two conclusions lead to two different pieces of work.

You do not need to reproduce a live outage on a real system for initial analysis. Use well-sourced history and document runtime parts needing separate verification if assigned further.

## 18. Practice Exercise Using Permitted History

**Step 1 — Pick a monitor and goal.** Record monitor type, owner, detection question, and alert action. Use resources within your assigned scope.

**Step 2 — Preserve baseline.** Save config/query/options references per project procedure. Record when config was captured; do not assume it stayed unchanged across history.

**Step 3 — Select real data to inspect.** Pull normal spans, known incidents, expected spikes, recovery, and missing/late data if present. Read only permitted info and avoid expanding time/sources beyond need.

**Step 4 — Label independently.** Use incident/ticket/timeline or fitting evidence; record timestamps/groups and confidence. Separate unverified parts.

**Step 5 — Reconcile source/evaluation/transitions.** Recompute at least one puzzling point with matching window/filter/aggregation. Note unreproducible differences, including backfill or unknown historical configs.

**Step 6 — Preview candidate if needed.** Change only targeted parts, keeping candidate version and comparison set fixed. Read TP/FP/FN by episode, latency, and recovery.

**Step 7 — Isolate notifications.** Check config and message preview first. Send test messages only when scope includes that recipient/channel; otherwise mark delivery untested. Exclude test messages from runtime counts.

**Step 8 — Report conclusions and limits.** State which history was read, which config was previewed, whether anything was deployed, and remaining missing cases. Do not report a monitor as "fully tested" when data for a key branch is absent.

A sufficiently concrete outcome looks like: "Reviewed 3 permitted historical spans and reconciled 2 groups of baseline X. Candidate Y cut extra episodes in those spans yet missed one uncertain-labeled case. Not yet deployed or test-notified; peak-hour data still needed."

These steps are learning guidance. While authoring this lesson, no real account data, real history, or test deliveries were accessed or executed.

## 19. Test Report Handover Template

```text
Monitor goal / action to support:
Owner:
Monitor ID / type:
Baseline and candidate version:
Query / scope / group keys:
Window / aggregation / delay / full-window:
Warning / critical / recovery / operators:
Missing-data and group lifecycle:

Historical span, timestamps, and timezone:
Scenario label source and confidence:
Episode convention / alert-to-scenario mapping:
Insufficient historical data or config gaps:

Reconciled source/evaluation/transitions:
Reconstructed evaluation point:
TP / FP / FN / uncertain cases:
Latency to state / to notification:
Noise, recovery, and group coverage:
Candidate comparison on the same set:

Message preview:
Whether test notification/delivery was tested:
Test events, downtime, and manual interventions excluded/noted:
Deployment status and runtime observation:
Remaining limitations / next steps:
Baseline and rollback plan:
```

Testing monitors requires connecting definition, data, evaluation, state, and recipient action. Use independently labeled history to uncover strengths and blind spots, then verify runtime/notifications within proper scope. The most valuable conclusion clearly states what was observed, which configuration was examined, and what evidence limitations remain.
