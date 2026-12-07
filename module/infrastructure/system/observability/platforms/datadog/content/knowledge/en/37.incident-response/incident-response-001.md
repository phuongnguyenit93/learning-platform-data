# Distinguishing monitor alert, case, and incident

A red monitor can lead to a small investigation, a task handled during the day, or an outage requiring immediate coordination from multiple people. If everything is treated as an incident, the operations team easily gets overloaded by unnecessary responses. If everything is left at monitor notifications, issues needing an owner and urgent impacts can be missed.

A useful way to distinguish them is by the question each object answers:

- **Monitor alert:** which observed condition was just or is currently violated?
- **Case/work item:** who is investigating or handling this issue, and how far has the work progressed?
- **Incident:** what impact or risk requires coordinated response, who is coordinating, and what is the current impact status?

In current Datadog documentation, **Work Management** is the new name for **Case Management**; APIs and permissions still use some `case` terminology. This lesson uses "case/work item" so readers recognize the same product context when encountering different docs or UI views. [Work Management](https://docs.datadoghq.com/incident_response/work_management/)

The running example is the `checkout-api` service in `env:prod`. Thresholds, durations, and task names in this lesson are illustrative data, not default severity policies for every organization.

## 1. Comparing by purpose, lifecycle, and responsibility

| Aspect | Monitor alert | Case/work item | Incident |
|---|---|---|---|
| Starting point | A monitor evaluates data against configured conditions | An issue or task needing triage, investigation, and tracking | An impact or situation requiring an emergency response workflow |
| Scope | The monitor's query, group, and evaluation window | Selected work content, signals, and assignees | Impact scope, services, participants, and response actions |
| Status answered | How is the technical condition being evaluated? | Is the work open, in progress, or closed? | What stage are the impact and response process in? |
| Responsible party | Per monitor ownership and notification configuration | Assignee or handling group per workflow | Incident commander and responders by role |
| Key data | Value, threshold, query, group, time range | Description, priority, owner, evidence, and next steps | Impact, severity, timeline, coordination, communications, and remediation |
| What must not be inferred | Having an alert does not prove someone is handling it | Having a case created does not prove it is urgent | Having an incident declared does not prove root cause is known |

An application issue or a user report can create a case without going through a monitor. A situation with clear impact can also be declared an incident directly without creating a case first. The three-layer model is not a mandatory workflow that passes through every box.

```mermaid
flowchart LR
    A[Monitor alert or other signal] --> B[Triage: check and assess impact]
    B --> C[Case: track investigation or task]
    B --> D[Incident: coordinate response]
    C -->|If urgent response needed| D
    D --> E[Remaining remediation and improvement work]
```

The arrows in the diagram represent operational decisions. Automation can assist in creating and linking objects, but it must be configured; a monitor alert does not automatically carry the full work or incident context.

## 2. A monitor alert is the evaluation result of a condition

A monitor is an evaluation configuration. An alert is a signal from the monitor's condition or one of its groups reaching a state requiring attention. Distinguish between monitor configuration, current status, state transition events, and notifications sent to recipients.

Example of a monitor tracking checkout latency:

```text
Scope: service checkout-api, environment prod
Data: latency statistics per query contract
Condition: exceeds selected threshold within evaluation window
Grouping: per region if configured to group by region
```

This is a logical description, not a runnable query. When the monitor alerts, the initial conclusion is that this condition was violated on the evaluated data. It does not automatically conclude that all users cannot place orders or that the database is the cause.

### Read groups and windows properly

A monitor can have multiple groups with different statuses. Datadog displays history and data by group, with common statuses such as `ALERT`, `WARN`, `NO DATA`, `OK`. [Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/)

If only region A reports an alert, do not use the general monitor name to say the entire service is down. Conversely, region A may contain a critical user group and must not be ignored just because total system-wide traffic still looks fine.

A repeated notification is not automatically a new outage. When receiving multiple messages, check the monitor ID, group, state transition time, and impact scope to know whether they are the same ongoing signal or different signals.

### `NO DATA` does not have a single impact meaning

Missing data can come from a stopped service, an Agent that stopped sending, a tag change, or a metric source that only emits on events. How the monitor reacts also depends on its missing data configuration: it may hold state, evaluate zero, display no data, or another supported option. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/)

Therefore, read the source data and know whether this signal is expected to emit continuously. A monitor showing `OK` due to a missing-data handling policy also does not automatically prove user experience is normal.

### Alert, notification, and acknowledgment are not the same

An alert can exist without a notification reaching a specific channel due to a downtime or notification configuration. Having a notification does not prove someone has taken ownership. Taking ownership also does not prove the impact is over.

Read monitor status to understand the data condition; use assignment mechanisms or on-call workflows to know who is handling it. Do not use forcing a monitor back to `OK` as a substitute for recording "I have acknowledged it."

## 3. A case/work item holds work and ownership

A case/work item is appropriate when investigation, assessment, or handling needs an owner and a history. It prevents issues from disappearing after monitor messages scroll out of a channel.

Work Management lets you gather telemetry, assign a handler, and maintain an activity timeline for the work. A case can therefore persist across multiple monitor state transitions. [Work Management](https://docs.datadoghq.com/incident_response/work_management/)

Example case:

> Investigate intermittent checkout latency spikes in region A; impact not yet confirmed to exceed incident criteria.

Content that should be present:

| Component | Value to clarify |
|---|---|
| Issue | Which phenomenon needs explanation or remediation? |
| Scope | Which service, environment, group, and time range? |
| Assignee | Who will perform the next step? |
| Priority | Handling order per team rules |
| Evidence | Monitor/group, graphs, logs, traces, and known findings |
| Next step | Specific action and review time |
| Closing criteria | What outcome shows the work has been sufficiently handled? |

Per current documentation, a work item is open and unassigned by default; priority also needs to be set when needed. It can move to in progress and closed as work advances. [View and Manage Work Items](https://docs.datadoghq.com/incident_response/work_management/view_and_manage/)

Creating a case and leaving it unassigned does not solve the accountability gap. A case should have a clear owner or intake mechanism, along with next steps so others understand progress.

## 4. An incident organizes response to urgent impact

An incident is appropriate when an issue is currently or potentially impacting users, or an internal issue needs to be handled as an emergency. You do not need to wait until root cause is identified to declare. Datadog explicitly states potential customer impact and urgency as grounds for opening an incident. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

An incident creates a shared context for investigation, mitigation, and status updates. Content typically needed:

- What is happening and who may be affected.
- Related service, environment, region, or journey.
- Severity per organizational policy.
- Coordinator and responders needed to participate.
- Timeline of evidence, actions, and results.
- Current impact status, start/end timestamps, and remaining work.

Datadog's Incident Details page brings together properties, signals, tasks, documents, responders, and notifications. It is a coordination space, not just a copy of monitor content. [Incident Investigation](https://docs.datadoghq.com/incident_response/incident_management/investigate/)

### Case assignee differs from incident commander

A case can be assigned to an investigating engineer. The incident commander is responsible for holding the overall response direction: setting priorities, assigning roles, tracking impact, organizing updates, and preventing conflicting actions. The coordinator does not necessarily execute every technical change directly.

In a small team, one person may wear multiple hats. Even so, it must remain clear who is coordinating, who is executing mitigation, and who is updating information. Adding more people to a list does not automatically create coordination.

### Incident severity is not a translation of monitor color

A monitor `ALERT` says a technical condition hit a threshold. Incident severity speaks to how serious the situation is based on impact and organizational policy. A high-resource warning monitor is not necessarily a severe incident; a user-reported issue with no monitor yet may need immediate reaction.

Datadog allows customizing severity levels and descriptions. When declaring, use your organization's definitions, record what is known, and update as new evidence arrives. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Do not set a blanket rule like "every `WARN` is SEV-3" or "a P1 case equals a SEV-1 incident" if the organization has not defined that mapping. Work priority, incident severity, and monitor status serve different purposes.

### Affected service and cause are two separate pieces of information

For example, users cannot confirm orders at checkout, but which dependency is causing errors is still under check. You can record the checkout service as affected and root cause as undetermined. Do not fill in a dependency's name as the cause just because it looked slow in one trace.

Incidents have default fields such as Services, Teams, Summary, Detection Method, and Root Cause. When APM is configured, the Services field uses APM service names; Teams uses the organization's teams. [Property Fields](https://docs.datadoghq.com/incident_response/incident_management/setup_and_configuration/property_fields/)

Keep environment and impact scope clear in appropriate fields or descriptions. The name `checkout-api` may exist in both staging and prod, so a service name alone does not fully describe the situation.

## 5. Decide between creating a case or declaring an incident based on impact

Triage is the step of reading signals, checking scope, and choosing how to react. The goal of triage is not to finish explaining the cause; it is to determine what needs tracking and what needs immediate response coordination.

Five questions can be asked in order:

1. **What is the signal talking about?** Identify monitor/group, service, env, time range, and data freshness.
2. **What evidence of impact or urgent risk exists?** Check error rate, latency, user data, SLI, and disrupted critical operations.
3. **Does the issue require multi-person coordination or fast decision-making?** Check dependencies, team boundaries, and risk of further delay.
4. **Is there already a tracking item or incident for the same situation?** Attach evidence to the right context instead of creating disconnected records.
5. **Who owns the next step and when is the review?** Whether choosing a case or an incident, clear intake ownership is still required.

| Illustrative situation | Potentially suitable handling | Reason to keep in the decision |
|---|---|---|
| Brief CPU spike, requests still healthy, no urgent risk | Check signal; create case if further investigation needed | Not enough evidence yet to treat as needing shared response |
| Queue growing steadily, jobs not overdue yet but risky | Case with owner and review time; assess escalation | Work needed before it becomes visible impact |
| Many users unable to submit production orders | Incident per team policy | Needs immediate mitigation and coordination |
| Users report critical transaction errors while monitor is still OK | Investigate and potentially declare incident immediately | Do not wait for monitor color change if impact is already significant |
| Telemetry lost for critical service, unknown if still serving | Investigate urgently by risk; may need incident | Unknown impact does not mean no impact |
| Monitor alerts matching an active incident's situation | Add signal to existing incident if same scope | Keep coordination centralized instead of creating parallel responses |

This table is a discussion framework, not a product specification for severity. For example, low CPU with corrupted returned data can still be a severe incident. Conversely, a minor error already properly explained that needs no follow-up work may only need its triage outcome noted per team workflow.

### You do not have to go through a case before opening an incident

If impact is ongoing and needs coordination, declare an incident directly from the monitor or appropriate evidence source. Do not let filling out a case form slow down urgent intake.

If urgency is not initially needed, a case keeps an owner and history. When larger impact is discovered, the case can be escalated into an incident bringing along existing links and findings. Conversely, after an incident stabilizes, remaining improvement work can be tracked in a work item or the organization's work tool.

## 6. Relationships among alerts, cases, and incidents are not one-to-one

A shared network issue can trigger multiple monitors at once: checkout error, payment latency, queue backlog, and Synthetic failures. Four signals do not automatically mean four incidents. They may be evidence of one situation needing a single coordinator.

A case can also hold multiple occurrences of an issue when looking for a recurring pattern. For instance, a latency monitor alerting daily during peak hours might create capacity investigation work. If every recurrence opens a new unlinked task, investigation results become fragmented.

However, the same monitor does not guarantee every alert belongs to one incident. A new outage the next day can have a completely different cause, users, and actions. Keep monitor identity as well as group, time, and impact context.

A practical relationship table you can use:

| Object | Identifiers to keep | Relationship to explain |
|---|---|---|
| Monitor signal | Monitor ID, group, event timestamp | Which conclusion does this signal support? |
| Case/work item | ID, project, and URL | What work is being tracked, and who is doing it? |
| Incident | Incident ID and URL | Which response situation, what scope, and who is coordinating? |
| Evidence | Appropriate URL/snapshot, query, time range | Which data was used at the time of the decision? |

Do not just copy identical titles. Names can change or collide; ID, scope, and time range help readers return to the exact record and understand why they are linked.

## 7. The three lifecycles must be read separately

A situation can simultaneously have an `OK` monitor, an in-progress case, and an incident whose impact has ended while investigation continues. Do not force statuses to change together just to look consistent.

| Change | What it confirms | What still needs checking |
|---|---|---|
| Monitor recovers to `OK` | Evaluated condition is no longer alerting per config | Have users truly recovered, is data complete, and could the issue recur? |
| Case moves to in progress | Work is being carried out per workflow | What are the next step, owner, and new evidence? |
| Case closes | Work is considered finished per closing reason/policy | Is other work or an incident still open? |
| Incident changes phase | Response and impact status updated | Do signals, investigation, and remaining work align? |

### Closing a case does not fix monitor data

If a monitor still receives data exceeding the threshold, closing a case does not make the technical condition healthy. Conversely, monitor recovery can happen before work to find root cause or prevent recurrence finishes.

Work Management has auto-close options in specific workflows. For example, it can close after inactivity without human interaction in a project, or be configured to close when a monitor group recovers with the corresponding integration. That is a work lifecycle policy, not certification that every cause has been resolved. [Work Management Settings](https://docs.datadoghq.com/incident_response/work_management/settings/), [Create a Work Item](https://docs.datadoghq.com/incident_response/work_management/create_work_item/)

Before using auto-close, define what the case represents. If the case only records a single alert burst to verify recovery, closing on group recovery may fit. If it represents fixing instrumentation or improving capacity, temporary monitor recovery does not satisfy closing criteria.

### Mute and Resolve do not replace ownership or fixing errors

Mute uses downtime to adjust notifications for a selected scope. Resolve on the monitor page temporarily transitions status to `OK` until the next evaluation; if data still satisfies the alert condition, the monitor can alert again. Datadog explicitly states Resolve is not used to acknowledge an alert. [Status Events](https://docs.datadoghq.com/monitors/status/events/)

Therefore, to show "someone is handling this," use assignee info or the appropriate acknowledgment workflow. To stop notifications for planned maintenance, use properly scoped notification/downtime settings. To prove an outage is over, verify data and impact.

### Incident statuses follow impact and investigation meaning

Current Datadog documentation describes the default statuses:

- **Active:** still impacting others.
- **Stable:** no longer impacting, but investigation is incomplete.
- **Resolved:** no longer impacting and investigation is complete.
- **Completed:** optional status that can be added for the phase when all remediation work is complete.

Organizations can customize descriptions and workflows; read the definitions used in your account when changing status. [Describe an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/describe/)

Do not switch an incident to Resolved just because a monitor turned green. Check other signals, user outcomes, and investigation per team criteria. Likewise, do not keep user impact as ongoing solely because a long-term improvement task remains; record the actual impact end time and track remaining work with the appropriate mechanism.

## 8. Creating and linking objects in Datadog

On the monitor status page, actions support creating a work item or declaring an incident from the alert context. Work item creation docs allow choosing time frame and group before creating. [Create a Work Item](https://docs.datadoghq.com/incident_response/work_management/create_work_item/)

A practical workflow should follow this logic, even though button positions may vary across UI versions:

1. Open the monitor and the exact group under investigation.
2. Select a time range covering before and during the anomaly.
3. Read the query, evaluated data, and source data to understand the signal.
4. Search for existing cases or incidents for the same scope.
5. If tracking work is needed, create a work item with description, assignee, and next step.
6. If urgent response is needed, declare an incident or add the signal to an active incident for the same situation.

Declaring an incident from a monitor attaches the monitor to the incident as a signal. Datadog also allows opening an incident from a work item or other sources. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

After creating, inspect the target record. Verify service, env, title, impact, owner, and link back to the signal. Do not assume creating from a monitor populated all impact fields or picked the right owner.

### Automatically creating work items requires specifying transition types

A project can enable the Monitors integration to get a handle like `@case-<project_handle>`; this name is retained from Case Management. Adding the handle to a monitor notification allows automatic work item creation per the integration. Conditional variables can be used to apply only to necessary state transitions. [Work Management Settings](https://docs.datadoghq.com/incident_response/work_management/settings/)

Illustrative content snippet adding the handle only when `is_alert` applies:

```text
{{#is_alert}}
Triage checkout signal per runbook and check impact scope.
@case-learning-triage
{{/is_alert}}
```

`learning-triage` is an illustrative project name; in real config use the handle provided by your organization's project. This snippet does not automatically set incident severity, does not prove someone acknowledged it, and does not create an incident just because it contains the word "triage."

Verify behavior with groups, recovery, and state transitions; do not assume every notification, renotification, or integration resend always creates exactly one case as intended. Document duplicate handling policies and closing conditions so on-call responders understand which signal burst a record represents.

### Automatically creating incidents is a separate configuration

Datadog provides incident creation config from monitors via the Add Incident section and `@incident-` options set up by the organization. This is a different flow from the `@case-` handle. Choose conditions and context per response policy rather than swapping a prefix in a message and assuming all fields will behave identically. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

When using automation, decide upfront:

| Design issue | What needs clarifying |
|---|---|
| Signal selection | Which monitor/group truly warrants creating work or opening an emergency workflow? |
| Scope | Which service, env, and timestamp are carried to the target record? |
| Deduplication | How are multiple signals from the same situation recognized and linked? |
| Intake | Who gets notified and who is responsible for checking the new record? |
| Closure | What effect does signal recovery have on the work item or incident? |
| Integration failure | How are failed record creations or missing fields detected? |

Auto-creation preserves context and reduces manual entry, but does not replace impact assessment or accountability management. A queue full of unassigned cases and duplicate incidents is still an operational failure even if every API call succeeds.

## 9. Example: a signal becomes a work item and then an incident

The illustrative scenario below uses the same checkout degradation. Timestamps are chosen to make each object's lifecycle clear, not as mandatory response times.

| Milestone | Evidence or action | Object to update |
|---|---|---|
| 09:02 | Region A latency monitor alerts; user scope not yet confirmed | Read monitor/group, create triage case if no handling context exists |
| 09:04 | Engineer picks up case, records known data and next check | Case assignee, status, and evidence |
| 09:06 | User reports of not receiving order results; traces support slowness | Declare incident per policy, link case and signal |
| 09:08 | An error rate monitor and Synthetic test also alert | Add evidence to incident if same situation; do not auto-create three incidents |
| 09:15 | Team applies mitigation and records timestamp | Incident timeline and post-action verification results |
| 09:18 | Latency monitor recovers, but some queued work still causes impact | Monitor returns OK; continue assessing impact in incident |
| 09:25 | Confirmed users receive results, related backlog processed | Record impact end and update incident status appropriately |
| Post-investigation | Task remains to fix resource limits to prevent recurrence | Track in case/work item with owner; do not keep impact ongoing if ended |

At 09:18, a green monitor does not make the impact end time 09:18. At 09:25, ended impact also does not automatically close all remaining technical work. The data answers different questions and must be updated based on separate evidence.

If after checking at 09:04 it is found that the query filtered the wrong tag and there was no impact, the handling path can be a case to fix the monitor. Record the triage reason and evidence, then close the work item when complete per criteria. No need to open an incident just to validate that a monitor was once red.

Conversely, if at 09:02 there is already evidence many users cannot place orders, an incident can be opened directly. A case is not a mandatory approval gate before response.

## 10. Record enough evidence for others to continue

Whether choosing a case or an incident, maintain the boundary between facts, hypotheses, and actions.

| Information type | Example with appropriate certainty |
|---|---|
| Fact | Between 09:00–09:10, region A monitor query exceeded threshold; request count remains present |
| User fact | Order submission attempts did not receive results before deadline per current measurement |
| Hypothesis | Connection pool or a dependency may be increasing wait time |
| Action | Executed mitigation step per runbook at 09:15 |
| Verification result | After action, latency decreased; remaining backlog still needs verification |

A graph without clear service, env, time range, and query can mislead others when reopened. Add context and links to appropriate data rather than copying a single number. For traces or logs, explain why the selected sample relates to the phenomenon; a single failed request does not represent the entire population.

A triage case template might look like:

```text
Issue: checkout-api intermittent slowness in prod, region A.
Source: monitor <MONITOR_ID>, group <GROUP>, range <TIME_RANGE>.
Known: <measured evidence>.
Unknown: <unconfirmed scope or cause>.
Handler: <ASSIGNEE>.
Next step: <specific action>.
Review time: <TIMESTAMP>.
Escalation: <indicators requiring opening or updating an incident per policy>.
Links: <dashboard, log, trace, incident if present>.
```

An initial incident info template might look like:

```text
Situation: <affected journey or function>.
Scope: <confirmed service, env, user group, or region>.
Severity: <per organization definition>.
Incident commander: <COORDINATOR>.
Impact start: <known or estimated time with basis>.
Status: <current response phase>.
Facts: <what has been observed>.
Hypotheses: <under check, not conclusions>.
Ongoing actions: <who is doing what>.
Next update: <when or after which event>.
Signals: <monitors, graphs, and related sources>.
```

Both templates are content guides, not API payloads or mandatory Datadog forms. Pick fields corresponding to your organization's config and participants' access.

## 11. Use proper timestamps and handoff criteria

An alert burst may start after impact has already begun. A case is created after on-call reads the notification. An incident may be declared after a triage step, while impact end time may differ from incident close time.

Therefore, keep separate:

```text
Timestamp signal was observed
Timestamp monitor changed state
Timestamp human detected or acknowledged
Timestamp case was created or incident declared
Timestamp impact started and ended
Timestamp investigation or remediation completed
```

Do not use notification counts as incident counts. Do not use case lifetime as downtime if the case also tracks recurrence prevention. When reporting, define metrics by the exact object and timestamp the organization wants to evaluate.

Handing off an open situation requires stating clearly where it is currently tracked, who is responsible, and what the next decision is. The recipient must be able to answer: which monitors are still alerting, which case holds unfinished work, which incident is coordinating, and which evidence defines impact. When the three layers keep their proper roles, observability data turns into owned work and appropriate response actions.