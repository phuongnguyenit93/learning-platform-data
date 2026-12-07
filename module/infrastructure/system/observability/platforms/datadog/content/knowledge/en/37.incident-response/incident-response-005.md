# Datadog On-Call and alert acknowledgment, reassignment, and escalation workflows

An alert only has operational value when it reaches someone who can acknowledge and act. The path from monitor to on-call responder must answer: who gets paged first, when the next person is called, whether the recipient truly took ownership, and whether handoffs drop the issue.

This lesson belongs to the **Incident Response** chapter, guiding how to use Datadog On-Call to organize that flow and connect it with investigations via metrics, logs, APM traces, and dashboards. Team names, responders, schedules, and times below are fabricated for the lab. Illustrative examples do not send real Pages, dial phone numbers, alter real schedules, or invoke live account APIs.

## 1. Distinguish monitors, Pages, and incidents

| Component | Role | Primary question |
|---|---|---|
| Monitor | Evaluates signals against configured conditions | Is there something needing attention? |
| On-Call Page | Requests responder acknowledgment | Who is responsible for responding? |
| Incident | Gathers context and coordinates outage response | What is the impact, and what are teams doing? |
| Schedule | Determines shifts over time | Who is currently on the active shift? |
| Escalation policy | Defines support call tiers | Where does it go next if unanswered? |
| Routing rule | Selects how team inputs are handled | Which path does this event take? |

Datadog On-Call connects Teams, routing rules, escalation policies, and schedules to deliver Pages to responders. A Team is this flow's organizational anchor; an owner label in metadata does not replace On-Call configuration. [On-Call docs](https://docs.datadoghq.com/incident_response/on-call/)

An incident may require multiple Pages to bring in teams. A Page can also be handled without opening an incident if the issue is minor and organizational policy permits.

Do not mechanically equate Page count with outage count. One issue can emit multiple signals; conversely, multiple independent issues can appear in the same shift.

```mermaid
flowchart LR
    A["Monitor or emitter"] --> B["On-Call Team"]
    B --> C["Routing rule"]
    C --> D["Escalation policy"]
    D --> E["Schedule / user / team"]
    E --> F["Notification preferences"]
    F --> G["Page recipient"]
    G --> H["Acknowledge or reassign / escalate"]
```

The diagram shows a typical flow through an escalation policy; it does not assert every routing target passes through every box.

## 2. Prepare a Team before relying on paging

An On-Call Team extends a Datadog Team and must be onboarded to handle intake. Onboarding allows using an existing team or creating one, configuring escalation policies, and setting up schedules. [Onboard a Team docs](https://docs.datadoghq.com/incident_response/on-call/teams/)

A lab design can start with:

```text
Team: checkout-lab
Responsibility scope: order creation and confirmation flows in exercise
Primary: first-line checker
Secondary: backup when primary does not respond or expertise is needed
Coordination lead: coordinates incident when impact requires multiple teams
```

Titles Primary, Secondary, and coordination lead in the example are team operational roles. They must be bound to real resources; writing names in a description creates neither schedules nor notification routes.

Before treating a team as ready, check four layers:

1. **People:** someone owns the shift alongside a backup.
2. **Time:** schedule is active, in the right timezone, with no unintended gaps.
3. **Path:** emitters reach the intended Team, rule, and policy.
4. **Reachability:** on-call responders have working contact methods and notification preferences.

Verifying one layer does not prove the other three work. A schedule showing the right name can still pair with an outdated phone number; a successfully delivered notification can still go to a team lacking access to investigate that system.

Define responsibility scopes clearly enough to reduce misroutes: which ordering errors the checkout team handles, what conditions require platform or payment teams, and who decides to mobilize more people.

## 3. Schedules determine the real-time on-call responder

Datadog schedules support layers, timezones, start times, handoffs, time restrictions, and overrides. Check **Final Schedule** to see the merged result; lower layers take higher priority over upper layers. Overrides handle temporary changes such as shift swaps or time off. [Schedules docs](https://docs.datadoghq.com/incident_response/on-call/schedules/)

Fabricated example:

| Lab timeframe | Expected person | What to verify |
|---|---|---|
| 09:00–13:00 +07:00 | An | Is the layer active yet? |
| 13:00–17:00 +07:00 | Binh | Did handoff occur right at 13:00? |
| 14:00–15:00 +07:00 | Chi covering Binh | Was the override applied into Final Schedule? |

These milestones are training data, not live schedules. When evaluating a Page at 14:30, do not look only at Binh's name in the base rotation and draw the wrong conclusion about who gets paged.

When teams work across timezones, write date, time, and timezone in handoffs. `2026-11-29T14:30:00+07:00` corresponds to `2026-11-29T07:30:00Z`. "This afternoon" is ambiguous to responders elsewhere.

Schedules in timezones with daylight saving time should be checked around transition dates. Do not assume a shift starting at a local hour keeps the exact same UTC hour year-round.

Updating schedules for future Pages and transferring ownership of an open Page are two separate checks. Do not assume shift handoff automatically hands over all active investigations.

## 4. Routing sends inputs down the right response path

Datadog routing rules are configured per Team, evaluated top-to-bottom, and need a final fallback rule. Syntax is case-sensitive; attributes can include `tags`, `groups`, `priority`, `alert_status`. [Routing Rules docs](https://docs.datadoghq.com/incident_response/on-call/routing_rules/)

Examples of documented expressions:

```text
tags.env:prod
priority:(1 OR 2)
groups.service:checkout-lab
alert_status:(error OR warn)
```

These lines are standalone condition examples, not a complete config file. Live incoming data must contain the exact attributes and values. Do not see a tag in Logs Explorer and assume an alert sent to On-Call automatically carries that tag.

Lab logic design:

| Input case | Intended handling |
|---|---|
| Production, critical function, immediate action needed | Continuous response policy |
| Minor degradation team permits handling during support hours | Less urgent path per policy |
| Missing metadata or unmatched specific conditions | Fallback with a responsible reviewer |

This is design intent, not applied Datadog config. Before using, translate intent into conditions and targets supported by your site, then verify with known lab inputs.

A useful fallback catches unclassified alerts. It is not a dumping ground for issues nobody wants. Someone must review why inputs hit fallback and fix metadata or routing design where needed.

## 5. Urgency and support hours shape paging behavior

Page urgency differs from incident severity and monitor priority. One value can serve as input to decide another, provided configuration makes that explicit.

Routing can set urgency to HIGH, LOW, or DYNAMIC. With DYNAMIC from monitors, warn maps to low and error maps to high. [Urgency in routing docs](https://docs.datadoghq.com/incident_response/on-call/routing_rules/#routing-rule-examples)

Do not assume every production alert is high or every early-warning alert can wait until morning. Decisions depend on impact and required reaction time.

Support hours offer two out-of-hours behaviors: enabling hold notifications creates the Page while delaying escalation notifications until the next window; if disabled, the rule is skipped to evaluate the next rule. [Support hours docs](https://docs.datadoghq.com/incident_response/on-call/routing_rules/#support-hours)

Thus not receiving an after-hours call may be configured behavior rather than a delivery failure. Nor should you assume every out-of-hours alert queues up; inspect the exact option selected.

Exercises should include two separate cases: one input allowed to wait and one input requiring immediate reaction. Trace both paths during hours, after hours, and right near window boundaries.

## 6. Notification preferences determine how responders get reached

In My On-Call Profile, users configure contact methods and notification preferences by urgency. Datadog supports mobile app push, email, SMS, and phone calls; phone availability depends on supported countries. [Notification Preferences docs](https://docs.datadoghq.com/incident_response/on-call/notification_preferences/)

Distinguish:

| Layer | Content |
|---|---|
| Contact method | Email address, phone number, or device available to use |
| Notification preference | Order and timing of those methods when paged |
| Escalation policy | When paging moves to another response tier |
| Routing urgency | Picks which preference group matches the Page |

Having a contact method does not prove preferences actually use it. Having preferences also does not prove the device can actually display or ring when the responder needs alerting.

A fabricated lab design might say "push first, then second contact method if unacknowledged." That is an idea to weigh against practical usage, not a Datadog default.

Docs include a test contact method feature and email fallback when high-urgency preferences are unset. Fallback does not replace preparing and verifying shift delivery paths. [Contact methods and high urgency docs](https://docs.datadoghq.com/incident_response/on-call/notification_preferences/)

An SMS or voice call test can reach a real person. In reading exercises, document only plans and sample outputs; if an organization runs live tests, agree on recipients, timing, and methods before sending.

## 7. Receive Pages and acknowledge responsibly

Pages have Triggered, Acknowledged, and Resolved states. Acknowledge signals taking ownership and pauses normal escalation. [Page lifecycle docs](https://docs.datadoghq.com/incident_response/on-call/pages/)

Reading an email or message does not mean the system recorded acknowledgment. Verify the action on the right Page and read back status, assignee, and timeline.

Suggested intake workflow:

1. Open the exact Page from the link or On-Call > Pages.
2. Identify source, timestamp, environment, service, and initial scope.
3. If able to take it on, acknowledge via the UI action provided.
4. Read back the outcome and begin inspecting evidence.
5. Record what is being checked, what is unknown, and the next update time.

This is a lesson workflow; action names and layout may change across UI updates. The focus is confirmed accountability, not how fast a button is clicked.

Lab log example:

```text
09:02 +07:00 — An acknowledged PAGE-LAB-01.
Source: checkout timeout monitor, env:prod, region:lab-a.
Checking error rate, traces, and version changes near detection time.
Transaction impact undetermined; next update at 09:07 or if scope grows.
```

Acknowledge does not prove the service recovered, root cause is found, or an incident is coordinated. The recipient must be able to keep working or organize assistance.

If unable to handle it, do not acknowledge just to silence alerts and leave it sitting. Choose reassignment or escalation per workflow, keeping clear who continues watching.

## 8. Reassign is targeted handoff

In Datadog, Reassign applies to Triggered or Acknowledged Pages, retains history, and notifies the new user or Team immediately. [Reassign a Page docs](https://docs.datadoghq.com/incident_response/on-call/pages/#reassign-a-page)

Transferring the record and ensuring the new person understands the situation are two parts of handoff. Do not treat a successful click as enough for the outgoing responder to leave without checking intake.

Minimum handoff content:

```text
Page: PAGE-LAB-01
From: checkout-lab
To: payment-lab
Reason: new evidence points to checking the payment confirmation call path.

Confirmed:
Checkout timeouts in a subset of production requests in region lab-a.

Checked:
Same symptom not seen in staging sample; opened failed and successful traces
for the same time window.

Inconclusive:
Payment as root cause; transaction statuses not yet reconciled.

Needed from recipient:
Inspect payment call path and confirm ownership intake.
Watching during transfer:
An, until new lead confirms per lab workflow.
```

The example is an internal exchange template, not a sent message. Do not reassign solely because a dependency shows another team's name; explain why that team has needed info or access.

If an issue needs both teams investigating together, mobilize via an incident rather than bouncing one Page back and forth. Decisions must keep ownership intact and avoid "this team says it belongs to that team" loops.

Do not resolve a Page and open a new one just to swap recipients if that breaks timeline continuity. Use proper transfer capabilities while preserving evidence and rationale.

## 9. Automatic escalation and proactive support requests

Escalation policies have steps, targets, and acknowledge wait times; targets can be users, teams, or on-call schedule responders. Steps can repeat if no one acknowledges. [Escalation Policies docs](https://docs.datadoghq.com/incident_response/on-call/escalation_policies/)

Lab policy example, not Datadog defaults:

| Step | Intended target | Lab wait time |
|---|---|---|
| 1 | Primary schedule | 5 minutes to acknowledge |
| 2 | Secondary schedule | 5 minutes to acknowledge |
| 3 | Designated response lead | Per lab policy |
| End of chain | Repeat or stop | Must state clearly in design |

Wait intervals describe time looking for an owner, not an SLA that the service gets fixed in that duration.

An owner who already acknowledged may need support before timers expire: missing permissions, expanding impact, different expertise, or too much parallel work. Where the UI offers Escalate, check the action, policy, and target before executing; then inspect the timeline to see whom the system called.

Datadog also provides a separate API action for escalation. That distinguishes an escalation request from a reroute request; do not treat the two action names interchangeably in integrations. [Escalate On-Call Page API docs](https://docs.datadoghq.com/api/latest/on-call-paging/escalate-on-call-page/)

Paging escalation does not automatically raise incident severity. Severity must be evaluated from impact and incident policy; needing more people can arise even when severity stays unchanged.

A useful help request states what help is needed, evidence, and urgency. "Need someone with permission to read connection pool config to verify hypothesis" is far more specific than "can someone take a look."

## 10. Snooze is a pause, not intake

Snooze is for a notified responder; the Page remains Triggered, escalation pauses, then re-notifies the current tier when expired. [Snooze a Page docs](https://docs.datadoghq.com/incident_response/on-call/pages/#snooze-a-page)

Snooze can fit a known short wait allowed by policy. It requires a reason, end time, and watcher; never use it to dodge an active customer-impacting issue with no owner.

Action selection table by goal:

| Goal | Action to consider |
|---|---|
| I am taking ownership to investigate | Acknowledge |
| Initial recipient is not the right fit | Reassign, with handoff content |
| Need next support tier or more resources | Escalate or mobilize via incident workflow |
| Known short wait, not taking full ownership, review time set | Snooze if criteria allow |
| Issue handled with closing evidence | Resolve per workflow |

This is a lesson decision aid. Permissions, Page status, and real configuration still govern which actions are available.

Snoozing a Page, muting a monitor via downtime, and restricting support hours solve different problems. Do not call all three "mute" and assume identical effects on schedules, status, or evaluation sources.

## 11. Distinguish the timers

A paging flow can contain several independent clocks:

| Clock | Purpose | Where to read in design |
|---|---|---|
| Monitor evaluation interval | When signal is detected | Monitor config |
| Monitor renotification | When source re-alerts | Monitor config |
| Escalation step wait | When to try next tier if unacknowledged | Escalation policy |
| Notification preferences | When to use next method for currently paged person | Recipient profile |
| Acknowledgment timeout | When an acknowledged-but-unresolved Page re-triggers | Routing targeting policy |
| Snooze | Requested pause duration for a Page | Page actions and timeline |
| Support hours | Window allowing notifications per rule | Routing rule |

Datadog allows configuring acknowledgment timeout: a Page acknowledged but unresolved within the set time reverts to Triggered and re-notifies active on-call. [Acknowledgment timeout docs](https://docs.datadoghq.com/incident_response/on-call/routing_rules/#acknowledgment-timeout)

This name is easily confused with acknowledge wait time on each escalation step. One handles no one acknowledging yet; the other handles an acknowledged Page staying open longer than configured.

Fabricated example:

```text
09:00 — Page starts.
09:02 — Responder acknowledges and starts investigating.
09:07 — Responder updates evidence; issue still ongoing.
```

If the lab policy has a 5-minute step wait, do not infer 09:05 must always call secondary even though someone acknowledged at 09:02. Conversely, do not assume the Page stays silent forever after 09:02: source renotifications or acknowledgment timeouts can create new activity.

When explaining a notification, use timeline and live config rather than adding numbers from different timers into one formula. Intentional waiting outside support hours also needs separating from unintended delivery lag.

## 12. Round Robin, schedule gaps, and end of chain

Notify All pages a step's targets simultaneously. Round Robin rotates Pages among targets; failing to acknowledge in time moves to the next policy step, not automatically to the next person inside that rotation. Empty schedules can be skipped. Policies also offer an option to auto-resolve after exhausting steps and repeats. [Notification types and escalation behavior docs](https://docs.datadoghq.com/incident_response/on-call/escalation_policies/)

These choices must be written explicitly in the operational contract:

- Does one step paging many people create excessive disruption?
- When a schedule is empty, does a next contact actually exist?
- If all steps finish unacknowledged, how does the team detect it?
- If auto-resolving at chain end, do viewers distinguish that from service recovery?

A Page closed by chain exhaustion is not proof the technical issue vanished. Processes must preserve close reasons and catch unacknowledged cases.

Round Robin distributes load, yet does not replace backup when one target cannot answer. If design expects the next person to be paged when the first does not respond, verify the real policy implements that; do not see the words Round Robin and assume it.

Schedule gaps are also not covered by Team headcount. Having many team members does not prove anyone is on the active schedule at the moment a Page fires.

## 13. Recovery and renotification must match the flow

Monitor recovery auto-resolves Pages when the recovery notification mentions the On-Call Team. Putting the mention only in the `is_alert` branch is insufficient. [Resolving Pages automatically docs](https://docs.datadoghq.com/incident_response/on-call/pages/#resolving-pages-automatically)

Illustrative template example:

```text
{{#is_alert}}
Checkout timeouts up; open evidence by environment and region.
{{/is_alert}}

{{#is_recovery}}
Monitor signal recovered; verify functionality before concluding impact ended.
{{/is_recovery}}

@oncall-checkout-lab
```

This illustrates placing the mention across both notification types, not a complete template for every monitor state. The Team handle is lab data; attaching it to a real monitor can page real people.

Monitor renotification can retrigger an acknowledged Page and resume the policy from where it stopped. [Monitor renotification docs](https://docs.datadoghq.com/incident_response/on-call/pages/#monitor-renotification)

So when someone says "I acknowledged it and still got paged," check source renotification and acknowledgment timeout before assuming the system ignored acknowledgment. Also verify whether it is the same Page or a different Page.

A monitor's recovery reflects only the condition that monitor measures. If unreconciled transactions or unrecovered user flows remain, keep tracking related work via an incident or response record; do not treat Page status as full proof of customer impact.

## 14. Connect Pages with the incident workflow

When multi-team coordination, impact tracking, or organized communications is needed, a Page is the entry point to expand response. Do not leave an entire investigation sitting inside one person's phone alerts.

Datadog Incident Management integrates On-Call to mobilize responders and link paging activity to incidents. Inside an incident, the Pages section supports paging teams or users and can attach roles to whoever acknowledges. [Trigger a Page from an incident docs](https://docs.datadoghq.com/incident_response/incident_management/investigate/notification/#trigger-a-page-from-an-incident)

Lab coordination design:

| Responsibility | Person or group in scenario |
|---|---|
| Watch Page and initial intake | Checkout on-call |
| Confirm functional impact | App lead and business data source |
| Coordinate multiple teams | Designated Incident Commander |
| Check infrastructure or dependency | Team with matching expertise, permissions, and evidence |
| Status updates | Assignee per incident workflow |

The first person to acknowledge does not automatically become an expert in every dependency or authorized to touch production. Assignments must match capability and current permissions.

When paging another team from an incident, supply a concrete question, scope, and evidence links. Do not send the same Page to multiple teams just to "be sure someone looks" without clear coordination.

When a Page resolves, check incident status and remaining work separately. One paging unit ending does not prove full response, postmortem, or remediation is done.

## 15. Shift handoffs need both schedule and open issues

Schedule handoff solves who receives new Pages. Investigation handoff solves who continues accepted work. Both are needed to avoid accountability gaps.

Lab handoff content template:

```text
Outgoing / incoming shift:
An -> Binh, effective 17:00 +07:00 on 2026-11-29.

Open Pages:
PAGE-LAB-01, checking checkout timeouts in region lab-a.
Actual status: read back before handoff.

Known:
Checkout request subset has timeouts; dependency not confirmed as cause.

Done:
Investigation queries linked for matching window, environment, and version.

Remaining:
Reconcile business source and inspect payment call path.

Timers to watch:
Renotification, acknowledgment timeout, snooze, or notification hold if active.

Handoff decision:
Who holds responsibility until incoming responder confirms intake?
Need to reassign Page or mobilize more people per workflow?

Next update time:
17:10 +07:00 or sooner if impact grows.
```

Do not mark "handed off" solely because a message was sent. Confirm the incoming person understands open work, can access evidence, and knows the next action.

If the incoming shift responder is unavailable, activate backup per policy instead of letting the new schedule create an illusion of coverage. Handle this before the shift starts if possible, rather than discovering it when an urgent Page arrives.

For overrides, check start/end timestamps and Final Schedule after edits. A shift-swap request in chat does not prove the schedule updated accurately.

Handoff info should let the incoming responder continue investigating without repeating completed steps. Include ruled-out hypotheses and evidence limits to prevent wasting time down the same dead end.

## 16. Distinguish actions in APIs or integrations

The paging API provides separate actions for acknowledge, escalate, resolve, and reroute. Paths are documented under On-Call Paging; hosts depend on Datadog site and must not be inferred from other product APIs. [On-Call Paging API docs](https://docs.datadoghq.com/api/latest/on-call-paging/)

Paths below are read-only references:

```text
POST <ONCALL_API_BASE>/api/v2/on-call/pages/<PAGE_ID>/acknowledge
POST <ONCALL_API_BASE>/api/v2/on-call/pages/<PAGE_ID>/escalate
POST <ONCALL_API_BASE>/api/v2/on-call/pages/<PAGE_ID>/resolve
POST <ONCALL_API_BASE>/api/v2/on-call/pages/<PAGE_ID>/reroute
```

Do not replace placeholders with real account data in a reading exercise. When building live integrations, consult current site docs, auth mechanisms, permissions, and organizational secret-management policies.

Fabricated reroute body example:

```json
{
  "data": {
    "type": "reroute",
    "attributes": {
      "comment": "Lab: payment team needed to inspect call path; keep evidence links.",
      "target": {
        "type": "team_handle",
        "identifier": "payment-lab"
      }
    }
  }
}
```

The reroute API describes targets by type and identifier; `team_handle`, `team_id`, and `user_id` are supported types. Do not swap UUIDs, display names, and handles arbitrarily. [Reroute On-Call Page API docs](https://docs.datadoghq.com/api/latest/on-call-paging/reroute-on-call-page/)

The acknowledge endpoint returns Accepted per docs. An accepted response does not prove the paged person read context or the service recovered; read back status and timeline appropriately. [Acknowledge On-Call Page API docs](https://docs.datadoghq.com/api/latest/on-call-paging/acknowledge-on-call-page/)

Integrations should retain enough context to know which request touched which Page, which errors need handling, and which results are verified. Do not log tokens in investigation logs or blindly retry actions that could spawn extra notifications without understanding prior outcomes.

## 17. Exercise: from alert to the right handler

Exercises can be completed as drafts. If your organization permits live paging in a sandbox, align on recipients and timing beforehand; Page actions can contact real people.

### 17.1. Define lab configuration

```text
Source team: checkout-lab
Input: timeout monitor for checkout flow
Simulated environment / region: prod / lab-a

Lab policy:
Step 1: primary, wait 5 minutes if unacknowledged.
Step 2: secondary, wait per lab config.
End of chain: state explicitly how repeat/stop works and how unacknowledged Pages are caught.

On-call per Final Schedule:
09:00–13:00 +07:00: An.
13:00–17:00 +07:00: Binh.
Backup: Chi per exercise design.

Evidence sources:
Error and latency metrics, logs, traces with matching window and filters.
```

This is a fabricated contract, not a created policy or schedule. Each learner must state their assumptions before tracing outcomes.

### 17.2. Branch A: primary acknowledges

Hypothetical timeline:

| Time +07:00 | Lab facts | What to record |
|---|---|---|
| 09:00 | Checkout signal fires | Right source, Team, environment, and region |
| 09:01 | An receives notification | Do not treat merely seeing message as acknowledge |
| 09:02 | An acknowledges Page | Readback status, assignee, update milestone |
| 09:05 | Investigating, impact ongoing | Progress and evidence; do not resolve just to stop alerts |
| 09:07 | Need access/expertise from another team | Support request with specific question |

Explain why having someone acknowledge changes the responder-search path without proving the bug is fixed. Point out which configs could still retrigger the Page later.

### 17.3. Branch B: primary does not respond

Keep this branch separate from Branch A. Suppose no one acknowledges starting from 09:00.

Learners must identify:

- Which step is expected next per the lab contract.
- Which Final Schedule and target to check at that moment.
- Whether support hours, snooze, schedule gaps, or contact method errors explain the flow.
- Whether the timeline shows the policy running, held, or skipping a step.
- When organizational process requires human intervention rather than waiting further.

Do not conclude "An is not working" solely from an unacknowledged notification. It could be wrong schedules, wrong routing, unreachable devices, out-of-scope Pages, or configured waits. Investigate the flow before attributing cause to a person.

### 17.4. Branch C: transfer to the right team while keeping accountability

Suppose An acknowledged, then saw evidence needing `payment-lab` team inspection. Choose between reassigning the Page and mobilizing via an incident based on coordination goals.

Write handoff content with:

1. Confirmed impact and remaining unknowns.
2. Evidence driving the need for the other team's involvement.
3. Concrete task needed from the recipient.
4. Who watches while awaiting acceptance.
5. Update time and how to detect an incomplete transfer.

Do not label payment as root cause just from seeing a long wait span. Hand over an investigation question, not an unverified conclusion.

### 17.5. Branch D: recovery signal

Suppose the monitor recovers at 09:20. Inspect recovery flow, Page status, and evidence of functional stability.

Learners must distinguish:

- Whether the system recorded the recovery signal.
- Which action or config closed the Page.
- Whether business flow is impact-free or reconciliation remains.
- What incident and follow-up work still need handling.

Do not create extra noise by testing backup paging just to finish the exercise. A draft suffices to evaluate reasoning if the environment is not prepared for live testing.

## 18. Investigating when paging flow behaves unexpectedly

Start from the specific timestamp and Page. Do not tweak multiple config layers at once, as it becomes hard to know which change fixed the issue.

| Symptom | Layers to inspect |
|---|---|
| Monitor alerts but expected Page does not appear | Emitter, Team handle, metadata, rules, and out-of-hours conditions |
| Page exists but hasn't called anyone | Policy, support hours, snooze, schedule, and targets |
| Calls the wrong person | Final Schedule, timezone, overrides, direct targets in policy |
| Calls right person but they don't receive it | Contact methods, preferences, devices, supported method capabilities |
| Already acknowledged yet still paged | Same Page or different Page, renotification, acknowledgment timeout, timeline |
| Reassigned but unclear who handles it | Transfer target, history, notifications, and intake confirmation |
| A step didn't wait as long as expected | Whether schedule has coverage, step status, specific trigger source |
| Page closed while monitor still errors | Who closed, end-of-chain policy, source signal, resolve reason |
| Recovered yet Page remains open | Whether recovery notification has right mention and context |
| Shift changed while issue stays with old responder | Whether investigation handoff ran and was read back |

This table guides investigation; it does not assert each symptom has only one cause. Save facts before editing so you can explain what happened.

Check permissions separately for schedules, policies, and routing. Datadog provides granular access control for these resources; belonging to a Team or appearing on a schedule does not prove permission to edit every configuration. [On-Call granular access control docs](https://docs.datadoghq.com/incident_response/on-call/#granular-access-control)

During an ongoing outage, prioritize maintaining a proper response owner. Fixing root schedule or routing bugs can be follow-up work, yet temporary measures and watchers must be stated clearly.

After changes, verify the specific layer edited and read back relevant config and outputs. Do not treat saving a form successfully as proof the entire paging path works.

## 19. Measure response quality and keep handoff records

Datadog On-Call Analytics supports viewing Page counts, acknowledge/resolve times, and events such as escalated, reassigned, notification sent, and shift change. Use that data to analyze load and response trends. [On-Call Analytics docs](https://docs.datadoghq.com/incident_response/on-call/analytics/)

Example Team filter query in Explorer:

```text
page.target.team_handle:checkout-lab
```

Select the right event type and time window for your question. Counting Notification Sent differs from counting Pages; one Page can generate many contact attempts.

Useful improvement questions:

- Which Pages take longest to be acknowledged, and why?
- How many transfers stem from wrong owners or missing metadata?
- Do any shifts frequently lack coverage or ready contact methods?
- Do monitors generate many Pages requiring little action?
- Were Pages closed without acknowledgment, and were reasons appropriate?
- Do noise-reduction measures slow down reaction to critical impacts?

Do not optimize acknowledge times by encouraging bulk clicking acknowledge when unable to handle issues. A low metric must pair with clear ownership and response quality; fast Page resolution also does not prove short customer impact.

On-Call docs note testing should stay separated from production and paging resources are retained for history. Prepare an appropriate sandbox before practicing live Pages rather than relying on deleting history afterward. [Start using Datadog On-Call docs](https://docs.datadoghq.com/incident_response/on-call/#start-using-datadog-on-call)

End-of-lesson handoff template:

```text
Page / emitter:
Team and responsibility scope:
Related routing rule / urgency / support hours:
Escalation policy, targets, and wait intervals:
Final Schedule, timezone, overrides to know:
Current watcher:
Status and readback evidence:
Work done / ruled out:
Remaining work / needed help:
Reassign or escalation: reason and outcome:
Timers that may trigger further notifications:
Resolve criteria / recovery evidence:
Related incident or work items:
Next update time and handoff recipient:
```

Learners complete the lesson when they can trace the path from alert emitter to recipient, choose correctly among acknowledge, reassign, and escalate, and explain timers driving new developments. The workflow's goal is preserving continuous ownership and delivering enough evidence to the right person so the system gets handled.