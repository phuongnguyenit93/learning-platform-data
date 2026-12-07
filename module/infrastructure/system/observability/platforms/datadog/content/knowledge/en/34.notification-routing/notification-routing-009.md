# Measuring Alert Quality and Handling Obsolete Monitors

A good alerting system lets the right people know about the right issue early enough to act. Having many monitors, few messages, or all statuses green does not prove that on its own. You must measure real operational value, understand observability blind spots, and manage each monitor's lifecycle.

This lesson belongs to the **Notification Routing** chapter, guiding how to measure Datadog alert quality and decide whether to keep, tune, replace, or retire monitors based on evidence. All numbers, services, and sample records are self-constructed for the lab. The article does not read accounts, run API calls, mute, edit/delete monitors, or send test notifications.

## 1. Start with the Operational Goal

Before computing ratios, write one sentence describing what the monitor protects and who needs to respond. Example:

```text
The checkout lab monitor must detect defined impactful latency episodes
so the checkout lab team begins investigation
within the timeframe agreed upon in the exercise.
```

The goal must be more specific than "monitor latency." It defines when an alert is useful, which targets are in scope, and how much delay makes it no longer meet the need.

Quality has at least four dimensions:

| Evaluation dimension | Key question |
|---|---|
| Detection | Does it catch scenarios that must be caught, early enough and in the right scope? |
| Actionability | Do recipients understand the impact and know what to do? |
| Delivery / handoff | Does the right team/person receive and take ownership of the work? |
| Maintenance | Are owner, data source, permissions, and dependencies still valid? |

A monitor can be mathematically correct yet no longer fit current handling workflows. A monitor can fire rarely because the system is stable, because the scenario is rare, or because the data source broke. Those possibilities must be separated before deciding to retire it.

Do not set "as few alerts as possible" as the goal. A sounder goal is reducing unnecessary work while preserving detection of critical scenarios and reliable intake paths.

## 2. Choose Counting Units Before Measuring

During an incident there may be multiple monitors, multiple groups, and multiple notifications. Mixing units makes quality ratios hard to interpret.

| Unit | Example | Usable for evaluating |
|---|---|---|
| Evaluation | One query/window evaluation for one group | Continuity and logic behavior |
| Transition | One group changing OK → ALERT | State change count, flapping |
| Notification | One notification generated/sent per active mechanism | Notification load, delivery verification |
| Episode | A sequence of alerts grouped by the team's convention | Usefulness, duplication, and intake work |
| Incident | An independently confirmed situation needing action | Detection capability, misses, and impact |
| Page | A work-assignment object in an on-call tool | Intake, escalation, and closure in that tool |

Self-constructed example: one incident pushes three groups to ALERT. Each group generates one initial notification and two reminders. Nine notifications may be observed under this count, yet that does not mean nine incidents or nine independent detections.

When reporting, document episode grouping rules: same monitor/group, inter-alert gaps, handling of brief recoveries, and multiple monitors sharing one symptom. No single episode grouping window fits every system.

Also distinguish "notification logged by the system" from "message seen at destination" and "responder took ownership." These three pieces of evidence do not replace one another. Counts on a UI screen must be read per that field's exact definition.

## 3. Use a Metric Set with Clear Denominators

Teams can build an evaluation scorecard rather than hunting for one composite score. The formulas below are analytical conventions for this lesson, without claiming Datadog computes all of them natively.

| Metric | Definition in record | Limitations to note |
|---|---|---|
| Actionable episode rate | Confirmed actionable episodes / total reviewed episodes | Must state criteria for "actionable" |
| Precision | `TP / (TP + FP)` | Needs ground-truth labels and same alert unit |
| Recall | `TP / (TP + FN)` | Requires a source confirming missed incidents |
| Notification load | Notifications by team, service, time, or shift | Must separate reminders, groups, and multiple targets |
| Duplication rate | Duplicate episodes/notifications per defined rule | Helpful corroborating alerts are not necessarily useless duplicates |
| Data coverage | Windows/groups with usable data / expected windows/groups | Needs a data emission cadence contract |
| Intake rate | Pages/episodes acknowledged as required / set needing intake | Do not equate clicks or auto-resolve with real remediation |

Example: out of 20 reviewed lab episodes, 8 episodes required responder action per the agreed goal. That rate is `8/20 = 40%`. It does not automatically equal precision: an episode may reflect a real technical condition where policy only requires logging, or timely action prevented impact.

Another example, with `TP/FP/FN` labeled under the same goal and matching rule, suppose `TP = 9`, `FP = 3`, `FN = 1`. Precision = `9/12 = 75%`; recall = `9/10 = 90%`. This is a separate hypothetical dataset, not summed with the 20 episodes above.

If some cases remain unlabeled, report their count and the denominator used. Unlabeled sets can hold both `FP` and `FN`; dropping them silently does not remove uncertainty. If the denominator is `0`, write undefined or no eligible cases—do not write `100%`.

## 4. Measure Time Using Distinct Milestones

Words like "detection," "receipt," "acknowledge," and "recovery" need clear anchor points. Otherwise two reports both citing MTTA or MTTR may be measuring two different intervals.

Self-constructed lab timeline:

| Milestone | Time | Meaning |
|---|---|---|
| T0 | 09:00:00 | Confirmed start of impactful condition |
| T1 | 09:02:00 | Monitor creates relevant ALERT transition |
| T2 | 09:02:05 | Page created |
| T3 | 09:02:20 | Notification observed at destination |
| T4 | 09:04:00 | On-call responder acknowledges Page |
| T5 | 09:20:00 | Service confirmed restored per test criteria |

From this timeline:

```text
Detection delay (T0 → T1): 2 minutes.
ALERT to destination observation (T1 → T3): 20 seconds.
Time to acknowledge from Page creation (T2 → T4): 1 minute 55 seconds.
From seeing message to acknowledge (T3 → T4): 1 minute 40 seconds.
Impact duration (T0 → T5): 20 minutes.
```

The two acknowledge-related numbers do not contradict each other; they have different starting anchors. Records must pick definitions and apply them consistently.

If T0 is unknown, do not back-calculate incident start from ALERT and report detection delay as zero. If no acknowledgement occurred by the end of the period, keep those cases in the unacknowledged bucket with observed wait time; do not drop slow cases to compute an average solely from fast ones.

You can examine medians, tail distributions, and individual cases when data suffices, always citing sample sizes. Auto-resolve or policy-based Page closure does not prove a responder fixed the service. Do not use these numbers to rank individuals without putting routing, severity, shifts, and task difficulty into context.

## 5. Keep Independent Evidence and Surface Missing-Data Gaps

Looking only at sent alerts reveals `TP/FP` yet easily misses `FN`. Cross-check incidents, business outcomes, logs/traces, or appropriate confirmation sources to spot scenarios requiring detection that the monitor missed.

For each case, separate:

- Ground-truth label per goal and independent evidence.
- Monitor/group outcome at that moment.
- Data available during evaluation, including ingestion delay.
- Notifications/recipients and delivery evidence.
- Monitor config, downtimes, and rules active at the time.

A confirmed in-scope incident missed due to lost telemetry is still an end-to-end failure to show. You can classify the cause as the data pipeline rather than the threshold; do not erase that case from reports just to make recall look nicer.

If evaluating logic separately over windows with sufficient data, state clearly it is a conditional evaluation alongside coverage and excluded cases. A held OK state from earlier does not prove fresh healthy measurements; a continuous chart line also does not prove continuous source points.

Evaluation periods need timeframe, timezone, service/environment, and group. Before/after comparisons also need details on traffic shifts, architecture changes, releases, or on-call changes; do not assume two different months are equivalent datasets.

## 6. Use Monitor Quality to Find Candidates for Review

Datadog **Monitor Quality** highlights configuration patterns needing review such as high alert volume, long mutes, missing recipients/delays, invalid notification targets, composites missing constituents, or prolonged ALERTs. Access it from monitor management and filter by appropriate team/service/environment. See [Monitor Quality](https://docs.datadoghq.com/monitors/quality/).

This generates a prioritized review list. Being flagged does not automatically mean delete; not appearing on the list also does not prove good recall or operational usefulness.

Example lab team interpretations:

| Signal to review | Follow-up question |
|---|---|
| High volume | Are there many real incidents, many groups, renotify, or flapping? |
| Long mute | Valid maintenance, measurement dependency, or a forgotten gap? |
| Missing recipients | Intentionally used only as status input, or missing routing? |
| Prolonged ALERT | System genuinely still failing, missing recovery, sparse data, or flawed logic? |
| Composite issue | Do constituents and shared groups still exist and make sense? |

The list must be validated by owners against goals and data. Do not unmute muted monitors in bulk just to clear quality flags; verify whether doing so pages responders or alters notification load.

## 7. Combine Monitor History, Notifications, and Incidents

Where supported by monitor type and UI, the status page provides Evaluated Data, Source Data, Transitions, and notification counts. Capabilities vary by type and UI version; see [Monitor Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/). Do not assume every monitor type offers the exact same graphs.

The Event timeline shows groups, event types, timestamps, plus downtime/audit events where supported; refer to [Status Events](https://docs.datadoghq.com/monitors/status/events/).

To review an episode, reconcile four layers:

| Evidence layer | What to clarify |
|---|---|
| Source data | Which signals existed, in which scope, with any gaps or late arrival? |
| Evaluation/state | What did logic/window compute and which transitions occurred? |
| Notifications/targets | Where did recipients come from, what reached which target, any delivery errors? |
| Investigation/incident | What did responders do, was action needed, and what was the outcome? |

A high notification count only helps pick where to look closer. If each host is a group and one incident spreads across many hosts, distinguish many symptoms of one situation from many independent tasks.

If only aggregated historical data remains, note granularity limits. If the config active during the incident is gone, retrospective analysis may fail to reproduce exact behavior. Do not treat the current query as certain proof of all past evaluations.

When documenting, keep monitor IDs, groups, and incident/episode IDs consistent. Save only minimum necessary evidence within authorized scope, avoiding pasting full logs, payloads, or personal recipient details into broad reports.

## 8. Use On-Call Analytics to Read Paging Load

If the organization uses Datadog On-Call with appropriate permissions, **On-Call Analytics** provides Page Review and Explorer. You can inspect Page load, MTTA/MTTR, escalations, and auto-resolved unacknowledged Pages; Explorer helps read related events. See [On-Call Analytics](https://docs.datadoghq.com/incident_response/on-call/analytics/).

Those facts answer "how paging affects the team," yet do not automatically label each Page right or wrong. A fast auto-resolved Page might be noise, a brief condition still worth watching, or an issue closed by policy; inspect evidence before concluding.

Sound reading workflow in the lab:

1. Select the exact team, timeframe, and timezone matching the question.
2. Identify total Pages and top contributing monitors/services.
3. Open representative Pages to understand causes rather than looking only at rankings.
4. Separate unacknowledged, auto-resolved, escalated, and handled Pages per goals.
5. Cross-check real incidents, routing, and config changes during that period.

If using another paging tool, gather equivalent evidence per that tool's capabilities and permissions; do not merge numbers from two systems just because both are called MTTA. They may differ in start anchors, event grouping, and handling of incomplete objects.

Slow responses can stem from wrong team routing, unclear context, contact methods, shift issues, or concurrent incident volume. Do not default to blaming responder responsiveness, nor assume tweaking thresholds fixes routing bugs.

## 9. Label Root Causes Before Editing Settings

Pick representative episodes for the problem to solve, then classify causes using evidence. You can use this self-constructed table:

| Problem type | Indicative signs | Where to check |
|---|---|---|
| Overly sensitive or misaligned logic | Repeated breaches with no agreed need to act | Threshold, aggregation, window, and response criteria |
| Unstable data | Gaps, ingestion delay, or emission cadence shifts | Contract, delay, missing data, and collection source |
| Weak context/routing | Right symptom yet wrong team or missing scope | Tags, message, recipient rules, and investigation access |
| Duplication | Multiple monitors generating the same work | Distinct goals vs. true redundancy; can they merge? |
| Unclear intake workflow | Messages arrive yet nobody claims ownership | Schedules, escalation, ownership, and intake logging |
| Target no longer exists | Resource retired or architecture replaced the feature | Confirm owner and new system scope |

Do not tweak multiple parameters just to make charts look less red. Write a concrete hypothesis, e.g.: "FPs in the reviewed set came mainly from delayed cloud data; check an appropriate evaluation delay." Then check whether the change drops critical incidents or adds excessive detection lag.

Prolonged ALERTs also require evidence. They may reflect an unfixed real failure; responders getting tired of a status does not prove a monitor is useless. Conversely, a condition permanently in ALERT that no longer drives action may need a changed goal, conversion into diagnostic info, or replacement with a better signal.

An "unknown" label is valid during collection. It calls for gathering more evidence or noting limitations, not serving as an excuse to bump thresholds or delete resources automatically.

## 10. Compare Before/After Against the Same Goal

Suppose a lab dataset has 15 incidents needing detection, with the same scope and deadline. For simplicity, each caught incident pairs with one TP episode. Two options yield self-constructed results:

| Result | A | B |
|---|---:|---:|
| TP | 12 | 11 |
| FP | 28 | 11 |
| FN | 3 | 4 |
| Total alert episodes | 40 | 22 |
| Precision | `12/40 = 30%` | `11/22 = 50%` |
| Recall | `12/15 = 80%` | `11/15 ≈ 73.3%` |

Option B cuts 18 episodes and raises precision, yet misses one additional incident. If that incident is critical, choosing B requires explicit trade-off review rather than merely reporting "alerts down 45%."

You must also compare detection lag, context quality, data coverage, and intake. A window change may reduce FPs while alerting slower; a routing fix may speed acknowledgement without changing monitor logic precision.

For meaningful comparisons:

- Keep identical labeling criteria, episode units, and incident-matching rules.
- Record exact A/B configurations and what changed.
- Report raw counts, severity/scope of cases that flipped results, and insufficient data.
- If comparing different time periods, note traffic shifts, deployments, and incident counts; avoid attributing every change to the monitor.
- When data allows, validate on a holdout period not used to tune parameters.

There is no universal target precision/recall threshold across all teams. The evaluation goal is explaining trade-offs and picking actions aligned with agreed risk, response SLAs, and observability.

## 11. Choose a Concrete Decision for Each Monitor

After review, produce a decision and action owner rather than an endless "needs improvement" list. The labels below are team work-status conventions, not native Datadog monitor statuses.

| Decision | When fitting | Evidence/next work needed |
|---|---|---|
| Keep | Goal still needed, monitor useful | Record rationale, owner, and review triggers |
| Tune | Goal still needed yet identified logic/data/context flaws | Small hypothesis, re-comparison plan, and rollback plan |
| Fix routing | Detection useful yet handoff wrong or unclear | Right destination, trigger/recovery, and intake owner |
| Merge | Multiple monitors duplicate work and can share one config | Compare scope, group, threshold, permissions, and dependencies |
| Replace | Goal still needed yet old measurement method unsuitable | Evidence the new monitor/signal covers the goal |
| Retire | Goal obsolete or adequately replaced | Confirm owner, dependencies, impact, and execution plan |
| Insufficient evidence | Usefulness or dependencies unknown | Who gathers which facts, by which review date |

Merging by group can work when monitors truly share logic and operational needs. Similar titles or the same metric alone is insufficient: two environments may need different thresholds, ownership, and notification policies.

A monitor that notifies nobody directly may still feed composites or SLOs. Missing recipients must be judged against its goal, without assuming every monitor must page independently.

Retiring does not always mean deleting immediately. Teams must pick a transition suited to monitor type, dependencies, and active workflows. Record the final end state so temporary steps are not forgotten indefinitely.

## 12. Check Dependencies Before Removing

A monitor can be used by other resources even if its owner rarely views it directly. The diagram below illustrates relationships to inspect, not an automatically discovered dependency list in an account:

```mermaid
flowchart LR
    A[Monitor A] --> C[Composite C]
    A --> S[Monitor-based SLO]
    A --> D[Referencing dashboard or runbook]
    P[Automated config source] --> A
```

Composites use constituent results and have their own notification policies. Deleting a composite does not delete constituents; multiple composites can share one monitor. See [Composite Monitor](https://docs.datadoghq.com/monitors/types/composite/). Thus, a constituent lacking its own notifications is not necessarily useless.

Composites referencing deleted constituents may stop evaluating/notifying; Datadog lists this as an issue in [Monitor Quality](https://docs.datadoghq.com/monitors/quality/#composite-monitors-are-missing-constituents). Before deleting an input, decide how to replace or update dependent composites.

Monitor-based SLOs use monitor status to compute indicators per configuration. Editing thresholds, scope, or removing sources can change SLO meaning; see [Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/). Do not judge whether a monitor is used solely by looking at recipients.

Other operational references also need checking: dashboards, runbooks, incident links, workflows, and deployment config sources. Do not assume the platform automatically finds every text reference or external tool. Owners must coordinate with consumers.

## 13. Distinguish Mute, Resolve, and Retire

Three actions easily get confused yet serve different purposes:

| Action | What to understand | What it does not prove |
|---|---|---|
| Mute/downtime | Silences notifications per configured scope and duration | Monitor goal ended or data is healthy |
| Resolve status | Sets status to OK per supported mechanism | Responder took work or root cause was fixed |
| Delete/retire config | Changes resource lifecycle per confirmed decision | Coverage and dependencies transferred automatically |

Datadog downtimes silence alerts/notifications without stopping state transitions; see [Downtimes](https://docs.datadoghq.com/monitors/downtimes/). Thus, inspecting state history during mutes may still be needed to know what the monitor evaluated.

Manual resolve may only make a monitor temporarily OK before returning to ALERT on the next evaluation if conditions persist. It is not acknowledgement; see [Status Events — Resolve](https://docs.datadoghq.com/monitors/status/events/#resolve).

Muting a monitor also does not exclude time from monitor-based SLO calculations. If an SLO needs adjustment for a valid window, use appropriate SLO status corrections; do not use muting to "pretty up" metrics. Refer to [Monitor-based SLOs — Status calculation](https://docs.datadoghq.com/service_level_objectives/monitor/#status-calculation).

If using temporary measures during review, record purpose, scope, watcher, and expiration. An indefinite downtime does not make a complete retirement record. When altering configs, check downtime expiration impacts and handle open paging/incident items per workflow.

## 14. Use Technical Dependency Checks Before Deleting

Datadog provides a read endpoint to check whether monitors can be deleted:

```text
GET /api/v1/monitor/can_delete
Query parameter: monitor_ids
```

The endpoint requires `monitors_read` permission and returns deletable IDs alongside error/reference info. See [Check if a monitor can be deleted](https://docs.datadoghq.com/api/latest/monitors/check-if-a-monitor-can-be-deleted/).

The snippet above describes API capability, not a request already executed. When using it for real, select the right site, managed credentials, and IDs in authorized scope. This lesson does not need to execute requests to build a retirement plan.

Read technical results within their exact scope:

- Dependencies/errors reported: locate consuming resources and align on handling first.
- ID reported deletable: that is evidence from this technical check, not proof the monitor lacks business value or external references.
- Insufficient permissions/query error: mark unverified; do not turn it into "no dependencies."

The Delete API includes a `force` parameter for monitors still referenced by other resources; see [Delete a monitor](https://docs.datadoghq.com/api/latest/monitors/delete-a-monitor/). Do not use that option to bypass dependencies or force a cleanup batch through. Address known impacts rather than just making the request succeed.

If using config management tools, also check desired state in the authoritative source. Deleting via UI while keeping definitions in pipelines can recreate resources depending on deployment logic. Conversely, deleting only the source file does not prove the Datadog resource was cleaned up.

## 15. A Verifiable Retirement Plan

When evidence shows a monitor no longer serves a goal, create a clear plan rather than just pressing Delete.

### Lock decision and scope

Record monitor ID, organization/site, owner, and rationale. Specific reasons—such as service decommissioned with owner confirmation, or goal covered and verified by another monitor—are easier to evaluate than "old monitor."

If a monitor protects a rare critical scenario, an observation window with zero events is only partial evidence. Do not treat 30 or 90 days of silence as an automatic retirement rule.

### Hand over remaining needed goals

If replacing, name the new signal/monitor, scope/group, recipients, and verification method. Ensure known critical incidents do not lose coverage merely because the new monitor emits fewer notifications.

A parallel observation period in an appropriate environment may be needed. Document explicitly which side pages and which only shadows, so testing does not page responders twice with unclear ownership. Do not assume an automatic shadow mode applies across every monitor.

### Handle dependencies and open states

Check composites, monitor-based SLOs, referencing assets, config sources, and related paging/incident objects. Align on switching inputs or closing work properly before removing resources.

Record state and config needed for restoration via the team's management system, without secrets. Saved definitions do not guarantee recreating the exact same ID, full history, or old links with a new create call.

### Execute and verify post-change

Perform lifecycle actions only within assigned scope using an authorized identity. Afterward, verify the resource is in the expected state, config sources do not unintentionally recreate it, and retained coverage keeps working.

The plan needs a post-change watcher and review triggers. If missed cases or un-migrated dependencies surface, know who will restore/replace it and how. Do not wait until the monitor is needed to rediscover its original purpose.

## 16. Understand Recovery Limits

Datadog retains deleted monitors for 7 days before permanent deletion; restoration is available via **Monitors → Settings → Deleted Monitors** subject to account capabilities and permissions. However, deleted Synthetic monitors cannot be restored via this mechanism. See [Monitor Settings — Deleted monitors](https://docs.datadoghq.com/monitors/settings/#deleted-monitors).

This limitation shapes retirement plans:

| Scenario | What to prepare |
|---|---|
| Monitor eligible for restore within window | Authorized person, deadline, and post-restore re-verification method |
| Past the retention window | Plan to recreate/replace from managed config and repair references |
| Deleted Synthetic monitor | Do not rely on Deleted Monitors to revert |
| Automated config exists | How real resources, source of truth, and IDs stay aligned |

Do not use the restore window to excuse deleting without checks. An accidental deletion can still drop coverage mid-incident, break references, or create handoff churn.

After restoring or recreating, still verify scope, owner, permissions, notifications, and dependencies. Seeing the monitor name reappear does not prove the whole operational workflow is back to normal.

## 17. Lab Scenario: Equally Quiet Alerts, Different Decisions

Suppose the lab team reviews four monitors with the initial facts below. This is a hypothetical record for practicing reasoning, not real account results.

| Monitor | Initial facts | Decision to evaluate |
|---|---|---|
| A: backup restore failure | No ALERT in review period; recovery goal remains critical | Keep and verify source/coverage; silence alone is insufficient to delete |
| B: legacy checkout latency | Many non-actionable episodes; newer measurement looks promising | Tune or replace after comparing required incidents caught |
| C: source status for composite | Zero direct recipients; composite still consumes it | Keep input or migrate dependency before retiring |
| D: decommissioned lab host | Owner confirmed host end-of-life; remaining references need checking | Retirement candidate once evidence and plan are complete |

For A, verify whether the metric still emits per contract. A safeguard for rare scenarios can be highly valuable even with zero short-term alerts.

For B, inspect FP, FN, detection delay, and intake. If the newer measurement cuts many episodes yet misses one severe incident, volume alone cannot prove it is better.

For C, zero direct recipients does not mean zero impact. It may be designed solely to feed status into combined logic; inspect its goal and real setup.

For D, the decision is solid once system end-of-life confirmation, technical checks, and consumer migrations are complete. If a pipeline recreates the monitor afterward, retirement is still incomplete relative to the goal.

A good review table leads to different actions for different causes. Portfolio cleanup is not deleting every resource sharing a surface symptom.

## 18. Practice Exercise: Evaluate and Propose Action for One Monitor

This exercise can use hypothetical data or readable history. Make proposals only if scope excludes editing/muting/deleting; there is no need to cause incidents or page responders to generate numbers.

### Step 1: create the goal profile

Pick one monitor or lab description. Record reference ID if available, site, service/environment, owner, goal, response SLA, and data source. Note known dependencies clearly.

### Step 2: define the evaluation set

Pick timeframe and timezone. Write counting units, episode rules, actionability labels, and independent ground-truth sources. Record missing or unverified data instead of inventing fake incidents into real history.

If the monitor targets rare scenarios, state whether the observation window is representative. Sparse data is a limitation on conclusions, not a flaw to hide with a pretty percentage.

### Step 3: review an explainable set of episodes

For each episode, record at least:

```text
Monitor/group and time:
Independently confirmed symptom:
In-scope and actionable or not:
Observed evaluation/state outcome:
Recipients/destinations and delivery evidence:
Responder and actions/outcome, if any:
Missing-data gaps or unknown configuration:
Analysis label and cause needing verification:
```

Separate in-scope incidents lacking a matching monitor episode to find FN. If only sent episodes could be reviewed, note that recall was not fully evaluated.

### Step 4: compute metrics and pick a hypothesis

Compute metrics that have valid denominators from available facts. Include sample sizes, unlabeled cases, ongoing wait times, and unobservable scopes.

Choose one action: keep, tune logic, fix routing, merge, replace, or retire. Write the rationale citing concrete supporting cases rather than total notifications alone.

### Step 5: check impact and acceptance criteria

If tuning/replacing, compare target incidents caught, latency, workload, and coverage. If retiring, map dependencies, confirm the goal ended/moved, and plan handling for open objects.

Lab criteria may require losing no known critical incidents, meeting agreed response SLAs, and explaining every case whose label flipped. These criteria are agreed by the exercise, not a guarantee every future incident will be caught.

### Step 6: record actual completion level

Distinguish "proposed," "config edited," "logic tested," "delivery proven," and "monitored post-change." Mark only parts backed by corresponding evidence.

The output is a decision dossier ready for owner review and execution within assigned scope. Exercises do not require deleting a monitor to succeed; deciding to keep a vital monitor with sound rationale is equally valid.

## 19. Alert Quality and Lifecycle Review Template

Use this template to hand off findings:

```text
Monitor ID / site / owner:
Goal to detect and response deadline:
Service / environment / grouping / data contract:
Timeframe, timezone, and evaluation unit:
Independent label source; episode/incident-matching rules:
Notification, episode, and incident counts per definitions:
TP / FP / FN; uncertain cases and metric denominators:
Actionability rate; detection lag; acknowledge/recovery milestones:
Coverage, gaps, and conditional evaluation results if any:
Routing, context, intake errors, and representative cases:
Before/after settings; system changes that may affect comparison:
Related composites / SLOs / dashboards / runbooks / automation:
Decision and evidence: keep, tune, fix route, merge, replace, retire:
Actions, accountable owner, and review triggers:
Executed scope; unverified portions:
Handoff, rollback, and post-change verification plan:
```

There is no need to put secrets or raw telemetry into the dossier. Keep references and evidence sufficient for others to assess conclusions under their granted access.

Alert quality is the ability to detect the right issues and help the right people act. Measuring useful alerts, noisy load, and missed cases—then managing monitor lifecycles alongside dependencies—keeps the Datadog inventory lean while preserving essential system observability.
