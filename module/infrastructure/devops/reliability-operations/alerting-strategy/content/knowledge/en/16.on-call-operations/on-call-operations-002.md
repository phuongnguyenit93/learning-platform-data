# Handing Off Active Alerts During Shift Changes

A shift change does not end an ongoing incident. An alert may have been firing for hours, a page may still be unacknowledged, a silence may be about to expire, or an incident may be waiting for recovery verification. If the incoming responder receives only a raw list of alerts without understanding their state, impact, and next steps, ownership breaks down precisely when continuous monitoring is needed most.

In `DEVOPS_ALERTING_STRATEGY`, handing off active alerts is part of reliability operations. The outgoing responder must transfer **current state, impact scope, current owner, actions in progress, next deadlines, and links to evidence**. The incoming responder must confirm acceptance and know when to escalate. This lesson covers how to prepare, execute, confirm, and audit handoffs so alerts and incidents are never dropped between shifts.

## Outcomes

After this lesson, you will be able to:

- Distinguish firing alerts, unacknowledged notifications, open incidents, and follow-up work.
- Prioritize alerts for handoff by severity, duration, and risk.
- Transfer owner, impact scope, timeline, hypotheses, actions taken, and next steps.
- Hand off active silences, inhibitions, maintenance windows, and escalation timers.
- Confirm that the incoming responder has accepted ownership and has access to required tools.
- Handle cases where no incoming responder is available, information is incomplete, or both shifts disagree on state.
- Maintain an audit trail so subsequent shifts and incident commanders can reconstruct context.

## 1. Why Active Alerts Must Be Handed Off

### Alerts and Incidents Outlive a Single Shift

A shift can end while:

- An alert is still firing and the underlying condition has not recovered.
- An alert has resolved, but users still experience failed transactions or an unprocessed backlog.
- A page was sent, but no one has acknowledged it yet.
- A responder acknowledged the page, but root cause is still unknown or mitigation is incomplete.
- A group of alerts is being grouped, inhibited, or silenced.
- A silence is about to expire and may trigger new notifications.
- A change or rollback is underway and requires post-change monitoring.
- An SLI/SLO is burning error budget rapidly, even without a declared major incident.

Without these details, the incoming shift may repeat investigation steps, miss an escalation deadline, prematurely expire a silence, or assume an alert ended simply because notifications stopped arriving.

### Handoff Transfers Accountability, Not Just Information

A long written log does not guarantee a successful handoff. The incoming responder must clearly understand what they are taking over to monitor or coordinate, which actions are pending, and when to react. The outgoing responder must specify the next person or role responsible for each incident or alert.

Distinguish between:

- **Information read:** the recipient viewed the message.
- **Handoff confirmed:** the recipient confirms they understand the state and accept accountability.
- **Action completed:** the work was actually performed and backed by evidence.

A chat message delivered successfully does not mean the handoff was accepted. For severe incidents, require direct confirmation or use the on-call tool's handoff/acknowledgment feature.

## 2. What Belongs in a Shift Handoff List

### Categorizing Items to Hand Off

Do not hand off only alerts currently in the `Firing` state. Review all of the following categories:

| Category | What to Check | Why It Must Be Handed Off |
|---|---|---|
| Firing alerts | Alert name, labels, current value, start time, and severity | The condition may still be impacting users |
| Unacknowledged pages | Current target, retry count, time remaining before escalation | Needs immediate ownership pickup |
| Open incidents | Incident commander, severity, impact, timeline, decisions made | Preserves coordination and prevents lost context |
| Pending alerts | Condition currently true but `for` duration or confirmation window not yet met | May transition to firing right after shift change |
| Resolved alerts with remaining work | Backlog, stuck transactions, reconciliation, data verification | Metric recovery does not mean consequences are over |
| SLO burn / error budget | Burn rate, windows, budget consumed, and trend | May require escalation if burn accelerates |
| Silences | Matcher, owner, reason, start/end, review time | May hide notifications or expire mid-shift |
| Special inhibitions / groupings | Source alert, matcher, suppressed group, and scope | Changes which notifications the incoming shift sees |
| Changes / maintenance | Change ID, rollout state, rollback plan, and end time | Ongoing changes may trigger or worsen alerts |
| Follow-ups / tickets | Owner, deadline, completion criteria | Non-urgent work still needs tracking |

### Prioritizing Items by Risk

Put items requiring immediate action at the top of the list. A practical ordering:

1. SEV1/SEV2 incidents or paging alerts with rising impact.
2. Unacknowledged pages or imminent escalation deadlines.
3. Mitigated incidents awaiting recovery verification.
4. Silences or maintenance windows expiring soon.
5. Sustained SLO burn, pending alerts likely to fire, and in-shift watch items.
6. Tickets and follow-ups that do not require immediate response.

Do not sort solely by alert creation time. A newly fired alert can be far more critical than a long-running one, while an older mitigated alert may only need verification work.

## 3. Preparing Before the Shift Boundary

### Reviewing Dashboards and Telemetry Sources

Before handing off, the outgoing responder should review:

- Alertmanager or alerting platform: firing, pending, recently resolved alerts, and notification delivery status.
- On-call application: unacknowledged pages, schedule, pending escalations, and incident assignments.
- SLI/SLO dashboards: success ratio, latency, burn rate, error budget, and breakdown by region/operation.
- Synthetic monitoring and RUM: external user-journey checks and real-user experience telemetry.
- Logs/traces: new errors, degraded dependencies, and root-cause clues.
- Queues, backlogs, and jobs: pending work, message age, dead-letter queues, and deadlines.
- Change/deployment systems: rollouts, rollbacks, maintenance, and active config changes.
- Silence lists: matchers, owners, comments, expiration times, and matched alert counts.

If telemetry data is missing or stale, state that explicitly. Never describe a service as healthy simply because a dashboard shows no active alerts.

### Capturing State at a Clear Point in Time

Record the last-updated timestamp and time zone, such as `2026-12-01 18:45 UTC`. For each alert, include exact values and measurement windows—for example, `7.2% error ratio over the last 5m, condition true for 4m`. Avoid vague statements like "still high" without numbers or timestamps.

If an alert changes while writing the handoff, update the state before sending. If fresh metrics cannot be retrieved, note when the data was last verified and who will recheck it.

### Preparing Access and Links

The incoming responder needs access to:

- The alert or incident record.
- SLI/SLO and service dashboards.
- Relevant runbooks, change requests, and tickets.
- Chat channels or incident bridges.
- Logs/traces or specific queries used during investigation.
- On-call schedules, escalation policies, and silence lists.

Never paste passwords, tokens, API keys, or credentials into handoff notes. If the incoming responder lacks access, specify which system is blocked, who can grant access, and how to communicate while waiting.

## 4. Required Fields for Each Alert or Incident

A handoff entry can follow this structure:

| Field | Question Answered | Example |
|---|---|---|
| Alert/Incident ID | Which item is being handed off? | `INC-2048`, `CheckoutHighErrorRatio` |
| Severity / priority | Current level and required response? | `SEV2`, page acknowledged |
| Service / environment | Service, environment, region, operation? | `checkout / production / ap-southeast-1` |
| State | Pending, firing, resolved, open incident, or follow-up? | `Firing since 17:52 UTC` |
| Impact | Who or which journey is affected? | 12% of checkout transactions in one region |
| Current evidence | Value, threshold, window, timestamp? | 7.2% 5xx over 5m; threshold 5% |
| Timeline | What happened and when? | Deploy 17:30, alert 17:52, rollback 18:10 |
| Actions taken | What was done and what resulted? | Rolled back; errors dropping, not yet at baseline |
| Current hypothesis | Suspected cause and confidence? | Post-deploy connection pool issue; verifying |
| Owner | Who is coordinating and who takes over next? | Incident commander; Commerce on-call |
| Next action | What is the exact next step? | Compare p95 and transaction success at 19:00 |
| Deadline / trigger | When to act or escalate? | If error ratio stays > 5% after 10m, page Platform |
| Links | Where are evidence and instructions? | Dashboard, runbook, trace, change, incident |

Clearly separate verified facts from hypotheses. Never present an unverified hypothesis as a confirmed root cause.

## 5. Handing Off by Alert State

### Firing Alerts

For an actively firing alert, hand off at minimum:

- Start time and firing duration.
- Current value, threshold, query window, and `for` duration if applicable.
- Number of alert instances, affected regions/operations, and notification group.
- Which channels received notifications and who acknowledged.
- Mitigation actions taken and observed results.
- Resolution criteria and how to confirm true recovery.

If the alert is firing but already has an active owner, state who owns it and when the next update is expected. If the alert is silenced, state explicitly that notifications are muted while the rule continues evaluating.

### Unacknowledged Pages

These are top priority. Record:

- When the first page was sent.
- Currently targeted primary and secondary responders.
- Retries or calls already attempted.
- When the next escalation step triggers.
- Whether the incoming responder should acknowledge immediately or contact the escalation target.

Never assume the outgoing responder handled a page just because notification delivery succeeded. When unacknowledged, explicitly transfer responsibility to the incoming responder and confirm the escalation timer has not been stopped accidentally.

### Pending Alerts

Pending alerts can transition to firing right after the shift changes. Record the expression, evaluation window, `for` duration, when the condition first became true, and estimated time remaining. Specify whether the alert pages if it fires.

Do not ignore pending alerts simply because no notification has fired yet. For potentially high-impact conditions, the incoming responder should watch the dashboard closely and know whom to contact.

### Resolved Alerts with Open Incidents

State explicitly which signals recovered and what work remains unfinished. For example:

- API error ratio returned to baseline, but the queue still holds 12,000 messages.
- Synthetic checkout passes, but timed-out transactions still need reconciliation.
- Database latency stabilized, but replication lag has not dropped.
- The alert resolved, but the change remains in post-rollback observation.

Do not close an incident merely because the alert resolved. Hand off an owner and deadline for the remaining work.

## 6. Handing Off SLOs and Error Budgets

For SLO-based alerts, transfer both the observed ratios and their budget implications:

- SLI and SLO target under evaluation.
- SLO window (e.g., rolling 30 days).
- Burn rates across short and long windows.
- Percentage of error budget consumed and its trajectory.
- Affected user cohorts or operations.
- Fast-burn/slow-burn alert conditions and corresponding actions.

Example handoff snippet:

```text
SLO: checkout transaction success >= 99.9% / rolling 30d
Current burn: 8.0x over 1h; 11.2x over 5m
Budget consumed: 18% in the current 30d window
Impact: payment confirmation failures in ap-southeast-1
Alert: pending fast-burn confirmation; both windows remain above threshold
Next: recheck in 2m; if still firing, page Commerce and Payment on-call
```

Specify when values were captured. When burn rate is evaluated over two windows, do not collapse them into a single number that hides which window is breaching.

## 7. Handing Off Silences, Inhibitions, and Maintenance

### Active Silences

For every active silence, document:

- Silence ID or direct link.
- Full matcher and current count of matched alerts.
- `startsAt`, `endsAt`, and time zone.
- Owner, comment, and change/incident ID.
- Why notifications are being muted.
- Review time prior to expiration.
- Criteria for early expiration or extension.

Explicitly note that alerts can continue firing while silenced. If a silence expires while an alert is still firing, notifications may resume. The incoming shift must know who is watching that expiration time.

### Inhibitions and Grouping

Record which source alert is firing and which secondary alerts are inhibited. If the source alert resolves, still-firing secondary alerts can begin notifying. Specify the group key and where to view all individual alert instances so the incoming shift does not mistake a grouped notification for a single alert.

Do not alter inhibition rules or matchers mid-handoff without an approved change process. If overly broad suppression is discovered, document the risk and assign it to an owner.

### Ongoing Maintenance or Changes

Record the change ID, executor, current step, expected completion time, rollback criteria, and expected alerts. If maintenance runs past its approved window, the incoming responder must know who is authorized to extend silences and how to notify stakeholders.

## 8. Conducting a Live Handoff

### Before the Shift Switch

1. Outgoing responder reviews dashboards, alert lists, open incidents, unacknowledged pages, silences, and active changes.
2. Updates timestamps and latest metrics for every item at risk.
3. Orders the list by severity and action deadlines.
4. Prepares links, timelines, decisions made, and unverified hypotheses.
5. Identifies current owners and proposed incoming owners.

### During the Handoff

1. Start with high-severity incidents and unacknowledged pages.
2. Explain current impact, what was done, and what remains unfinished.
3. Highlight next steps, deadlines, and escalation triggers.
4. Open dashboards, runbooks, or incident records directly for critical items.
5. Allow the incoming responder to ask questions and read back critical actions.
6. Verify the incoming responder has required access, devices, and communication channels.

### After the Handoff

1. Incoming responder acknowledges ownership of each assigned incident/alert.
2. Update owners in the on-call or incident management platform.
3. Verify any unacknowledged pages and escalation timers continue running properly.
4. Log the handoff timestamp, outgoing responder, and incoming responder.
5. Outgoing responder steps down only after receiving confirmation per policy.

For SEV1 or SEV2 incidents, schedule overlap time between shifts. Never transfer responsibility with a single chat message when an active incident requires synchronous coordination.

## 9. When No Incoming Responder Is Available or Handoff Is Incomplete

Never leave an incident unowned when the outgoing shift ends. Fallback procedures must specify:

- Primary incoming responder absent: transfer to secondary on-call or incident commander.
- No one acknowledges: escalate to the on-call manager or command group per policy.
- Missing access: use designated emergency channels while requesting access from the owner.
- Missing telemetry: document what is unknown, the next check time, and who is responsible for verifying.
- Disagreement on severity: temporarily apply the safer response tier per policy and ask the incident commander to decide.
- Outgoing responder must leave unexpectedly: use a structured handoff record and contact the incoming/backup responder directly.

If no incoming responder is designated, ownership transfers along the approved escalation policy. Never assume "the team has it" just because a note was posted in a shared channel.

## 10. Example: Checkout Incident Shift Handoff

Suppose checkout experienced errors after a deployment. The alert fired, a rollback reduced errors, but timed-out transactions remain unprocessed.

```text
SHIFT HANDOFF — 2026-12-01 18:45 UTC
Outgoing: Commerce On-call A
Incoming: Commerce On-call B

INCIDENT: INC-2048
Severity: SEV2 — remains open
Service: checkout / production
Alert: CheckoutHighErrorRatio — FIRING since 17:52 UTC

CURRENT IMPACT
- Error ratio: 2.8% over the last 5m (threshold 5%)
- Peak during incident: 12.4%
- Scope: ap-southeast-1; checkout confirmation requests
- 340 transactions timed out; reconciliation is incomplete

TIMELINE / ACTIONS
- 17:30 UTC: release checkout-api v4.18
- 17:52 UTC: 5xx ratio crossed threshold; page acknowledged by A
- 18:10 UTC: rollback started
- 18:18 UTC: error ratio began falling
- 18:32 UTC: synthetic checkout passed; backlog still elevated

CURRENT STATUS
- Alert still FIRING because recovery confirmation window has not elapsed
- Queue age: 9m; target < 5m
- No active silence
- Payment dependency stable; data reconciliation remains open

NEXT ACTIONS
1. Recheck error ratio and queue age at 18:55 UTC
2. Confirm all 340 timed-out transactions are reconciled
3. If error ratio rises above 5% for 3m, page Payment On-call
4. Do not close INC-2048 until reconciliation owner confirms completion

OWNER
- Incoming: Commerce On-call B
- Reconciliation: Payments Operations, ticket PAY-7712
- Incident commander: Platform IC

LINKS
- Dashboard: <checkout-sli-dashboard>
- Runbook: <checkout-incident-runbook>
- Incident: <INC-2048>
- Change: <CHG-9017>

ACKNOWLEDGEMENT
- Incoming responder confirms ownership and next review time in incident record.
```

The numbers in this example are illustrative. Its purpose is to clarify alert state, incident state, impact, next actions, and accountability. The alert may resolve shortly afterward, yet the incident stays open until the transaction backlog is reconciled.

## 11. Structured Handoff Template

Use the following template in incident records, on-call tools, or team handoff docs:

```yaml
shift_handoff:
  handoff_at: "2026-12-01T18:45:00Z"
  outgoing_responder: "commerce-oncall-a"
  incoming_responder: "commerce-oncall-b"
  incoming_acknowledged: false

  active_items:
    - id: "INC-2048"
      type: incident
      severity: SEV2
      service: checkout
      environment: production
      state: open
      alerts:
        - name: CheckoutHighErrorRatio
          state: firing
          started_at: "2026-12-01T17:52:00Z"
          current_value: "2.8% over 5m"
          condition: "> 5% for 3m"
      impact: "Checkout confirmation requests in ap-southeast-1"
      actions_taken:
        - "Rolled back checkout-api v4.18"
        - "Synthetic checkout passed"
      remaining_work:
        - "Reconcile 340 timed-out transactions"
      next_action: "Recheck error ratio and queue age at 18:55 UTC"
      escalation_trigger: "Error ratio > 5% for 3m"
      owner: "commerce-oncall-b"
      links:
        dashboard: "checkout-sli-dashboard"
        runbook: "checkout-incident-runbook"
        ticket: "PAY-7712"

  active_silences: []
  pending_pages: []
  active_changes:
    - id: "CHG-9017"
      state: "rollback complete; monitoring"
      owner: "release-oncall"

  next_review_at: "2026-12-01T18:55:00Z"
```

This is a reference template, not a mandatory schema for a specific platform. Do not leave `incoming_acknowledged: false` once handoff completes; update it to reflect actual confirmation in your management system.

## 12. Handoff Quality Checks

A good handoff lets the incoming responder continue without asking the outgoing responder to retell everything from scratch. Verify:

- [ ] All SEV1/SEV2 and open incidents are listed.
- [ ] Unacknowledged pages and escalation deadlines are stated explicitly.
- [ ] Pending alerts likely to fire after shift change are noted.
- [ ] Values, thresholds, windows, and timestamps are current.
- [ ] Affected users/regions/operations and trends are described.
- [ ] Actions taken, outcomes, and unverified hypotheses are clearly separated.
- [ ] New owner, next action, deadline, and escalation trigger are assigned.
- [ ] Active silences, inhibitions, maintenance, and changes are handed off.
- [ ] Resolved alerts with remaining impact still have an assigned owner.
- [ ] Incoming responder has access to dashboards, runbooks, and incident records.
- [ ] Incoming responder confirmed acceptance; timestamp and outgoing responder are logged.

## 13. Measuring and Improving Handoff Quality

Operations teams can track several metrics to evaluate handoff quality:

- Percentage of open incidents with a confirmed owner after every shift change.
- Number of unacknowledged pages at handoff time.
- Number of alerts or actions missed due to missing handoff context.
- Time from shift start until incoming responder confirms priority items.
- How often the incoming shift has to ask for information already in the system.
- Number of silences expiring without an assigned watcher.
- Number of incidents closed prematurely despite remaining backlog or impact.
- Number of escalations halted or misrouted because handoff failed to update the owner.

After major incidents, ask both shifts: what information was missing, what was hard to find, where was ownership unclear, and were any decisions unrecorded? Update templates and runbooks based on real incidents.

## 14. Practice Exercise

Suppose your shift is ending with three open items:

1. A fast-burn SLO alert is firing, acknowledged by the primary, and the team is rolling back.
2. A database page is unacknowledged, with secondary escalation firing in 4 minutes.
3. A maintenance silence expires in 12 minutes, and its original creator's shift has ended.

Prepare a handoff:

- Prioritize the items and explain which must be handled first.
- Record state, values, windows, scope, and timeline for each item.
- Assign the incoming owner and next steps, with deadlines or escalation triggers.
- Hand off the silence ID, matcher, reason, end time, and who is authorized to expire/extend it.
- Specify how to confirm the incoming responder has taken over the database page.
- Write a handoff confirmation block naming the outgoing responder, incoming responder, and timestamp.

Have another engineer role-play the incoming shift. Can they pick up all three items without guessing owners or deadlines? If not, add the missing details and test again.

## Handoff Completion Checklist

The outgoing responder should consider the handoff complete only when:

1. Priority items have been walked through and linked to evidence sources.
2. The incoming responder has confirmed ownership of assigned incidents/alerts.
3. Unacknowledged pages have been taken over or escalated to backup.
4. Silences and changes have clear owners and expiration/end times.
5. Next steps and escalation triggers have assigned owners.
6. The on-call/incident platform reflects the updated owner and timestamp.

Good handoffs let the incoming shift resume from the actual state of the system, preserve continuous accountability, and prevent dropped alerts. When every item has clear state, evidence, ownership, and next actions, on-call teams maintain consistent response across shifts without relying on the outgoing responder's memory.
