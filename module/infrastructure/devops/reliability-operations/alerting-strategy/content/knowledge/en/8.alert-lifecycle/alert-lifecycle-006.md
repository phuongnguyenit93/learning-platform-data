# Distinguishing Acknowledgment from Incident Resolution

In **DEVOPS_ALERTING_STRATEGY**, an alert is only useful when information reaches the right person, that person confirms ownership, and the incident is handled until recovery is proven. Two actions that are frequently confused are **acknowledgment (ACK)** and **incident resolution/closure (resolve/close)**. ACK indicates that someone has taken the alert and assumed responsibility for coordinating the next step. Resolve indicates that the alerting condition has cleared or the incident has been remediated and verified against agreed criteria.

ACK does not prove the service is healthy. An on-call responder can ACK right after reading a page while errors are still impacting users and require multiple mitigation steps. Conversely, an alert may automatically transition to resolved when metrics return to normal, yet the incident still needs verification, impact recording, and formal closure per incident management process.

## 1. Distinguishing Alert, Notification, and Incident

Before designing ACK and resolve flows, distinguish three entities:

| Entity | Role | Example |
|---|---|---|
| Alert | Represents a monitoring condition that is currently true or just confirmed | Checkout error ratio exceeds SLO threshold |
| Notification/page | Notifies a person or receiving system about the alert | Pager sends a page to the Commerce On-call team |
| Incident | Coordination record for responding to an impactful outage | Production payment failure incident with commander, timeline, and mitigation actions |

One incident can relate to multiple alerts, and one alert can generate multiple notifications under repeat or escalation policies. Therefore, notification count, alert count, and incident count are not necessarily equal.

The alerting engine evaluates conditions and emits alert states. Alertmanager or an on-call platform ingests, groups, routes, and sends notifications. ACK actions are typically performed in an on-call or incident management platform that tracks assignees and intake status. For example, Prometheus Alertmanager focuses on grouping and routing notifications; human ACK workflows are usually handled by the paging system or incident management tool.

## 2. What Does ACK Mean?

ACK is the action of confirming that the recipient has seen the alert, understands response is needed, and takes responsibility for the next step. A good ACK should record:

- The acknowledging person (actor) or owning team.
- The acknowledgment timestamp and the acknowledged alert/incident.
- A brief note on initial status or next action if available.
- The next owner if the acknowledging person only triages and hands off.
- Post-ACK escalation status according to on-call policy.

ACK typically produces operational effects such as stopping escalation timers to the next responder, marking the notification as accepted, or moving responsibility from a queue to an individual. Exact behavior depends on the platform and configuration. Document which reminder types ACK stops, whether it stops escalation, and who must still be notified if severity escalates.

ACK **does not mean**:

- The alert condition has cleared.
- The service has recovered or users are no longer impacted.
- The root cause has been found.
- The incident is resolved or closed.
- The acknowledging responder has finished all remediation work.

Example: at 02:10, an on-call responder receives a page for rising payment failures. They ACK at 02:12, confirming they are investigating and checking dashboards. The error ratio stays high until 02:25. During that window, ACK fulfilled its purpose of confirming ownership, yet the incident remains ongoing and requires progress updates, mitigation, or technical escalation if needed.

## 3. What Do Resolve and Close Mean?

These two concepts should also be distinguished:

- **Alert resolved:** the alert expression no longer satisfies the condition, or the monitoring system emits an end state per configured lifecycle logic. For alerts with `keep_firing_for`, state may remain firing briefly after metrics recover.
- **Incident resolved:** the response team confirms user impact has ended and the incident's recovery criteria are met. Monitoring may still be needed to ensure errors do not recur.
- **Incident closed:** the incident record is closed after completing mandatory steps such as confirming owner, recording the timeline, documenting remediation outcomes, and creating required follow-ups.

Do not automatically equate these three milestones. An alert can resolve because metrics disappeared or a query returned empty; that is not proof of service health. An alert can also stop firing after traffic drops to zero while users still cannot access the site. Distinguish genuine recovery from no-data, scrape errors, or lost instrumentation.

For prolonged incidents, the alert may resolve while the incident remains in monitoring or investigating. For example, errors were mitigated via rollback, yet the on-call team still needs to watch stability and check backlogs before closing the incident.

## 4. State Model for the Response Lifecycle

A reference incident workflow might include:

| State | Meaning | Next Transition Conditions |
|---|---|---|
| Triggered / Open | Incident created from an alert or outage report | An on-call responder or coordinator accepts it |
| Acknowledged | On-call responder confirms ownership | Triage begins and action updates are posted |
| Investigating | Scoping impact, symptoms, and likely causes | Mitigation identified or additional help needed |
| Mitigating | Executing actions to reduce impact | Service and user experience verified recovered |
| Monitoring | Mitigated or restored, watching to confirm stability | Stability criteria met and documentation complete |
| Resolved | Impact has ended per recovery criteria | Record-closure steps completed |
| Closed | Incident closed after final checks | Only reopen or create a new incident if the issue recurs per policy |

State names vary across tools. What matters is that the organization clearly defines each meaning, who has permission to transition states, and what evidence is required for each transition.

```mermaid
stateDiagram-v2
    [*] --> Triggered
    Triggered --> Acknowledged: On-call takes ownership
    Triggered --> Escalated: ACK deadline exceeded
    Escalated --> Acknowledged: New responder ACKs
    Acknowledged --> Investigating
    Investigating --> Mitigating
    Mitigating --> Monitoring: Mitigated, needs verification
    Monitoring --> Mitigating: Recurred or still unstable
    Monitoring --> Resolved: Recovery criteria met
    Resolved --> Closed: Documentation complete
```

The diagram is a reference incident workflow, not a mandatory state machine for every alerting platform. Alert rules still maintain their own lifecycle such as pending, firing, and resolved.

## 5. Designing ACK Deadlines and Escalation

Every alert severity needs clear response targets and escalation paths. Deadlines must reflect impact severity, business tolerance, and on-call staffing policies.

Illustrative example:

| Severity | Reference ACK Target | If Unacknowledged | Notes |
|---|---:|---|---|
| P1 – Critical | 5 minutes | Re-page, call backup on-call, or page scheduled incident commander | Widespread outage, loss of core functionality, or data risk |
| P2 – High | 15 minutes | Escalate to next shift/team per procedure | Limited impact but needs response during shift |
| P3 – Normal | Business hours or ticket SLA | Remind in queue and assign owner | Do not page off-hours by default |

These deadlines are design examples only. Each organization must tune them to staffing, time zones, support capacity, and user commitments.

Escalation policies must specify:

1. When the clock starts: when notification is sent, delivered to device, or confirmed received by the platform?
2. What counts as a valid ACK: clicking confirm, answering a phone prompt, or claiming ownership in the incident tool?
3. If someone ACKs but makes no progress, who gets paged for backup and after how long?
4. When transferring ownership, is responsibility handed off explicitly and confirmed by the new owner?
5. If paging channels fail or get no response, is there a fallback such as phone calls, SMS, a bridge, or a coordinator?

ACK only stops escalations defined in published rules. For P1s, notifications may continue to an incident commander or other owning teams even after the primary on-call ACKs. Avoid configuring a personal ACK to silence all support channels when an incident requires multi-team coordination.

## 6. End-to-End Handling Workflow from Page to Incident Closure

A practical workflow can be structured as follows:

1. **Detection:** alert fires based on symptoms or SLO burn rate; system creates an incident if severity warrants.
2. **Notification:** route sends a page to the owning service's on-call schedule with severity, dashboard, and runbook.
3. **ACK:** on-call responder confirms intake within deadline; platform records actor and timestamp, then applies escalation rules.
4. **Triage:** responder determines affected user scope, related services, start time, and severity.
5. **Coordination:** designate an incident commander or coordinator when multiple teams are needed; record owners and specific tasks.
6. **Mitigation:** roll back, shift traffic, toggle feature flags, restore dependencies, or apply safe runbook actions.
7. **Verification:** check SLIs/SLOs, live transactions or synthetic checks, backlogs, and user feedback to verify impact has ended.
8. **Resolve and close:** mark resolved when recovery criteria are met; close the incident after recording timeline, impact, and follow-ups.

Do not wait to find the root cause before mitigating the incident. In many cases, rolling back or shifting traffic restores service long before the exact cause is known. Root-cause investigation and postmortem analysis can continue after users are protected.

## 7. Timeline Example: Early ACK While the Incident Continues

Suppose the checkout service triggers a P1 alert due to rapidly rising SLO burn rate:

| Timestamp | Event | Appropriate State |
|---|---|---|
| 02:10 | Alert fires, page sent to primary on-call | Incident Triggered |
| 02:12 | On-call engineer ACKs page and notes "checking dashboard" | Acknowledged |
| 02:15 | Confirmed multiple payment transactions timing out; paged payments team for support | Investigating |
| 02:19 | Rolled back latest release | Mitigating |
| 02:25 | Error rate dropped, test transactions succeeded; backlog still draining | Monitoring |
| 02:40 | Backlog back to normal, SLI stable across verification window | Resolved |
| 03:00 | Timeline and follow-ups recorded; incident commander closes record | Closed |

At 02:12, ACK is right because someone has taken ownership. While dashboards remain red, it must never be marked resolved. Even if the alert auto-resolves at 02:25 while backlogs remain, the incident should stay in Monitoring until business impact is verified cleared.

## 8. Designing ACK Content and Progress Updates

An ACK does not need to be a long report, but it should tell others who is in charge and what happens next. Example:

```text
ACK
Incident: INC-2048
Owner: commerce-oncall/alex
Acknowledged at: 02:12 UTC
Status: Investigating
Initial impact: Checkout requests timing out in ap-southeast
Next action: Compare error rate by release and inspect payment dependency
Next update: 02:20 UTC
```

Subsequent updates should state:

- What has been verified versus what remains a hypothesis.
- Scope of affected users or transactions.
- Actions underway, owner, and observed outcomes.
- Blockers or support needed from other teams.
- Time of the next update.

Avoid repeating "working on it" without stating actions or results. For P1 incidents, set a fixed update cadence so the incident commander and stakeholders share the same picture.

## 9. Synchronizing Alert State with Incident State

When integrating an alerting platform and incident management, define clear synchronization rules:

| Source Event | Recommended Target Action | Notes |
|---|---|---|
| Alert fires first time | Create or update incident | Group by service, alert fingerprint, or incident key to prevent duplicate incidents |
| On-call ACKs notification | Mark notification/incident acknowledged and assign owner | Do not change alert condition to resolved |
| Alert keeps firing after ACK | Keep incident open, update signals and progress | Do not open a new incident for the same fingerprint if it is the same issue |
| Alert resolves | Mark alert ended; move incident to Monitoring if appropriate | Verify no-data is not mistaken for recovery |
| Incident meets recovery criteria | Mark incident resolved | May require multiple alerts resolved and stable SLIs |
| Incident closes | Store outcomes and follow-ups | Does not necessarily delete alert or notification history |

Do not use ACK as a signal to delete alerts from the monitoring system. If the on-call platform supports post-ACK suppress or snooze, understand its exact scope and expiration. Metrics and alerts must keep evaluating to catch prolonged degradation, recurrence, or escalating severity.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating ACK as resolve | Incidents closed while users remain impacted | Separate acknowledged flag, alert state, and incident state |
| ACK without actor or timestamp | Unknown who took ownership and when | Record actor, timestamp, incident ID, and notes |
| ACK stops all escalation | Needed support teams are not called during prolonged outages | Separate primary ACK from severity/progress escalations |
| No ACK timeout | Pages sit idle when a responder does not reply | Set deadlines and fallback escalation paths |
| Resolved alert auto-closes incident | Missed backlogs, lingering impact, or lost telemetry | Require recovery criteria and verification steps before closing |
| Not sending resolved notifications | Recipients do not know the alert ended | Configure and test end notifications where appropriate |
| One incident spawns duplicate incidents | Fragmented coordination and noisy timelines | Group/deduplicate by fingerprint and stable incident keys |
| No progress updates after ACK | Stakeholders lack status or blockers | Establish update cadence and incident commander role |

## 11. Testing the ACK and Resolve Workflow

Before putting the integration into production on-call rotation, rehearse these scenarios:

- [ ] Pages route to the right team and person on schedule.
- [ ] ACK records the right actor, timestamp, and related alert/incident.
- [ ] ACK stops only the specified escalation timers.
- [ ] Missing an ACK deadline escalates to backup on-call or escalation target.
- [ ] ACK does not remove firing alerts from dashboards or halt metric evaluation.
- [ ] Alerts continuing to fire after ACK update the existing incident rather than opening duplicates.
- [ ] Resolved alert only marks monitoring condition ended; incident does not auto-close without recovery verification.
- [ ] No-data, scrape failures, and query errors are never sent as "service recovered" messages.
- [ ] Resolved notifications reach the intended recipients if policy requires them.
- [ ] Owner handoffs require new-owner confirmation and preserve history.
- [ ] Incidents close only after recording impact, timeline, and mandatory follow-ups.

Also test failure paths: notification provider unavailable, phone not receiving pages, webhook timeout, or responder losing connectivity before the system records ACK. Have fallback mechanisms and test regularly so you never depend on a single channel.

## 12. Measuring Workflow Effectiveness

Track these metrics to evaluate ACK and incident handling quality:

- **Time to acknowledge (TTA):** time from when a page is sent or issued to valid ACK. Agree on start point and percentile calculation.
- **On-time ACK rate:** percentage of pages acknowledged before severity deadline.
- **Escalation rate:** percentage of pages requiring escalation due to missed ACK or lack of progress.
- **Time to mitigate:** time from detection until mitigation takes effect.
- **Time to restore/resolve:** time until service and user experience meet recovery criteria.
- **Time to close:** time until incident documentation completes and the incident is closed.
- **Reopen rate:** percentage of incidents reopened due to recurrence or incomplete recovery verification.

Do not use low TTA as the sole proxy for response effectiveness. A team can ACK very quickly yet take a long time to mitigate an outage. Review TTA alongside time to mitigate, time to restore, impact severity, and reopen rate.

## 13. ACK and Resolve Policy Design Checklist

Before applying to a service, confirm:

- [ ] Alert, notification, and incident are defined separately.
- [ ] ACK means taking ownership, not confirming recovery.
- [ ] Each severity has a concrete ACK deadline and escalation path.
- [ ] System stores actor, timestamp, notes, and owner transfer history.
- [ ] Clearly defined which repeat notifications and escalations ACK stops.
- [ ] Alert condition continues evaluating after ACK.
- [ ] Alert resolved and incident resolved/closed criteria are written down.
- [ ] No-data and telemetry failures are distinguished from healthy states.
- [ ] Verification of SLIs, transactions, or user behavior is required before resolving incidents.
- [ ] Tested paging, ACK, escalation, resolved notifications, and closure.
- [ ] Dashboards track TTA, escalation, time to mitigate, restore, and reopen rates.

A reliable process accurately records two distinct milestones: **someone has taken ownership** and **the incident has been remediated and verified**. When ACK is never confused with resolve, on-call teams know who is handling what, escalations still trigger when needed, and incidents close only with proof that the service has recovered.
