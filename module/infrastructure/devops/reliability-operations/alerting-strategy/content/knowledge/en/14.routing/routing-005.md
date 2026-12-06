# Routing by Urgency and Required Response Time

An alert is only useful when it reaches the right person at the right time. The same degradation signal might require an immediate page if users are severely affected, or just a ticket if the team still has time to address it during business hours. If every alert goes to the same channel, on-call engineers must manually triage each notification and may miss critical incidents. If routing relies solely on severity names without considering response time, alerts can land on the wrong on-call schedule or the wrong owning team.

In `DEVOPS_ALERTING_STRATEGY`, routing needs to map urgency, service scope, and required response time to the appropriate receiver. This lesson covers classifying urgency, setting response-time objectives, designing an Alertmanager route tree, coordinating on-call schedules with a paging system, handling alerts inside and outside business hours, and testing the delivery path from alert to accountable responder.

## 1. Distinguish Severity, Urgency, and Response Time

Three related attributes should not be used interchangeably:

- **Severity:** the degree of impact an incident has on users, data, or functionality.
- **Urgency:** how immediately action is required to stop impact from growing.
- **Response-time objective:** the target timeframe for the recipient to acknowledge, start investigating, or take procedural action.

A high-severity incident usually demands high urgency, though urgency can change once impact is isolated. A medium-severity risk can still require fast response if it is escalating rapidly or about to breach an SLO limit. A response-time objective must specify which milestone is measured: acknowledgement, triage start, mitigation, or resolution.

| Attribute | Question | Example |
|---|---|---|
| Severity | How severe is the impact? | Widespread checkout failures |
| Urgency | Can it wait until the next business hours? | Users cannot pay; immediate page needed |
| Acknowledgement target | How soon must on-call acknowledge? | Acknowledge page within 5 minutes |
| Response target | When must investigation or action begin? | Start triage within 10 minutes |
| Mitigation target | When must impact be reduced? | Mitigate within 30 minutes |

Do not lump all of these milestones into a single "response time" metric. Someone might acknowledge quickly without starting investigation; an incident might be triaged on time but take longer to fully recover.

## 2. Classify Urgency by Required Action

Classify based on current impact, trend, SLOs, and whether human intervention is needed right away. A reference scale:

| Urgency | Typical conditions | Routing path |
|---|---|---|
| Immediate | Users are suffering severe impact, data is at risk of loss/corruption, or error budget is burning rapidly | Page the owning team's on-call schedule; open or update incident |
| Urgent | Significant degradation that could spread quickly; requires a responder during the shift | Page or send high-priority notification to on-call team per policy |
| Business-hours | Risk needs investigation but does not require waking people after hours | Create a ticket with owner, priority, and due date in business hours |
| Informational | Trend or anomaly to observe, no urgent action yet | Dashboard, digest, or monitoring channel |

Names and thresholds must be agreed across teams. For example, `urgency="immediate"` should unambiguously mean the notification goes through a 24/7 paging channel. Do not assign high urgency merely because a metric crossed a technical threshold if there is no impact or required action.

## 3. Set Clear Response-Time Targets

Each urgency level should tie to measurable timestamps. The numbers below are examples only to illustrate how policies are designed:

| Classification | Acknowledge | Start triage | Next action |
|---|---:|---:|---|
| Immediate | 5 minutes | 10 minutes | Trigger incident workflow and post regular updates |
| Urgent | 15 minutes | 30 minutes | Investigate during shift, assess whether escalation is needed |
| Business-hours | 4 business hours | Within the business day | Create remediation plan and target completion date |
| Informational | No ack required | Per review schedule | Track trends or include in reports |

Define how time is measured:

- Does the clock start when the alert fires, when Alertmanager receives it, or when the paging provider receives the request?
- Is acknowledgement recorded in the paging provider, a chat reaction, or the incident management system?
- What evidence counts as "triage started"—updating the incident, opening a dashboard, or recording an investigator?
- When handing off across teams or shift changes, does the SLA clock keep running or reset?
- Which calendar, holidays, and timezone govern business-hours ticket calculations?

Do not set response targets if the system cannot record start and end timestamps. If you only have notification timestamps and acknowledgement events, report those two milestones rather than inferring mitigation time.

## 4. Build Stable Routing Labels

Alert rules should emit the labels needed to select routes and owners. Example:

```yaml
labels:
  service: checkout
  environment: production
  team: payments
  severity: critical
  urgency: immediate
  response_class: five_minute_ack
```

Labels like `service`, `environment`, `team`, `severity`, and `urgency` need standardized value sets. `response_class` should only be used if there is a small set of managed response policies; do not put timestamps, request IDs, or dynamic deadlines into labels, as that creates excessive alert identities.

Annotations hold variable or human-readable context:

```yaml
annotations:
  summary: "Checkout is experiencing payment errors in production"
  description: "HTTP 5xx reached 8.2% over 5 minutes; acknowledgement target is 5 minutes per Immediate policy."
  runbook: "/runbooks/checkout/high-error-rate"
```

Do not let alerts self-assign `team` with an uncontrolled string. Owners must come from metadata or agreed conventions. If an owner cannot be identified, a backup route must send the alert to a central triage group and log it as a metadata error to fix.

## 5. Design the Route Tree in Alertmanager

Alertmanager uses the route tree to pick a receiver. The root route has a default receiver; child routes can filter using matchers such as `urgency`, `severity`, `team`, `environment`, or `service`.

Example:

```yaml
route:
  receiver: alert-triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-paging
      group_wait: 10s
      repeat_interval: 15m
      continue: true

    - matchers:
        - urgency="immediate"
      receiver: incident-chat

    - matchers:
        - urgency="urgent"
      receiver: oncall-priority
      repeat_interval: 30m

    - matchers:
        - urgency="business-hours"
      receiver: work-ticket

    - matchers:
        - urgency="informational"
      receiver: operations-digest
```

The receiver names are illustrative and must be declared in the `receivers` section with real integrations. This configuration routes Immediate alerts to paging and, thanks to `continue: true`, continues to match the next route to send an update to incident chat. Other urgencies go to their respective receivers.

By default, once a child route matches, Alertmanager stops evaluating subsequent sibling routes. `continue: true` allows checking sibling routes after a match. Therefore, order routes intentionally and test cases where an alert matches multiple routes. The root route catches alerts that match no child route.

## 6. Route by Owning Team

Urgency dictates response speed; `team` or `service` dictates who is responsible. You can nest routes by urgency then team, or by team then urgency, depending on how your organization manages receivers.

Example nested by urgency then team:

```yaml
route:
  receiver: alert-triage
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-fallback
      routes:
        - matchers:
            - team="payments"
          receiver: payments-oncall
        - matchers:
            - team="identity"
          receiver: identity-oncall

    - matchers:
        - urgency="business-hours"
      receiver: work-queue
```

If a child route is chosen, that child's receiver is used. Ensure there is a fallback receiver for unrecognized teams; never let an unowned Immediate alert fall into an unmonitored channel.

In practice, one team may own several services and one service may need coordination with a platform team. Pick a single primary owner responsible for initial response, then use the incident process to bring in dependency owners. Do not page every team on every alert without evidence they need to act.

## 7. Connect Routes to On-Call Schedules

Alertmanager picks a receiver and sends notifications to an integration. It does not fully manage team rotations, holidays, backups, and escalation workflows. Those capabilities generally belong to a paging/on-call platform.

A typical path:

1. Prometheus evaluates a rule and fires an alert with `team`, `urgency`, `service`.
2. Alertmanager routes the alert to receiver `payments-oncall`.
3. The integration forwards the request to the paging provider.
4. The paging provider checks the current on-call schedule and pages the primary on-call responder.
5. The responder acknowledges; if unacknowledged within the configured timeout, the paging provider escalates to secondary or incident commander.
6. The incident system records acknowledgement, triage, mitigation, and resolution per workflow.

When configuring on-call schedules, verify timezones, holidays, shift swaps, overrides, backups, and the fallback when no one is assigned. Do not hard-code an individual's name in alert rules since the person on call changes with the schedule.

## 8. Handle Alerts Inside and Outside Business Hours

Not every alert needs 24/7 paging. Clarify which types need immediate response and which are handled during business hours.

| Alert type | During business hours | Outside business hours |
|---|---|---|
| Immediate | Page primary on-call and open incident | Page primary on-call 24/7 |
| Urgent | Page or send to priority channel per policy | Page if risk cannot wait; otherwise create a ticket with a deadline |
| Business-hours | Create ticket and route to owner | Hold ticket in queue; handle at start of next business hours |
| Informational | Digest or dashboard | Scheduled digest, do not wake on-call |

If using time intervals in Alertmanager for notifications that only need delivery during business hours, declare the timezone and schedule explicitly. Do not apply a broad mute window to an entire service if Immediate pages also traverse that route. A ticketing system can accept tickets anytime and calculate due dates based on a business calendar; this usually preserves an audit trail and avoids depending on when notifications are sent.

Example business-hours interval declaration:

```yaml
time_intervals:
  - name: business-hours-vn
    time_intervals:
      - weekdays: [monday:friday]
        times:
          - start_time: "09:00"
            end_time: "17:00"
        location: "Asia/Ho_Chi_Minh"
```

Routes can reference this interval with `active_time_intervals` or `mute_time_intervals` depending on the goal. For example, a digest route active only during business hours:

```yaml
routes:
  - matchers:
      - urgency="informational"
    receiver: operations-digest
    active_time_intervals:
      - business-hours-vn
```

Verify time-interval syntax against your running Alertmanager version. When a route is inactive outside the window, confirm whether notifications are sent as intended once the route becomes active again. For alerts that need tickets with business-hours SLAs, prefer letting the ticketing system manage calendars and deadlines rather than merely delaying notifications.

## 9. Escalation When Unacknowledged

Routing to the primary on-call responder is not enough without rules for when that person does not respond. An escalation policy may include:

1. Page the primary on-call responder.
2. If unacknowledged after 5 minutes, send to secondary on-call.
3. If no one claims responsibility after 10 minutes, notify the incident commander or duty manager.
4. If the paging provider or integration fails, send a notification-system alert to an independent backup channel and the platform operations team.

These durations are examples only. Escalation must reflect response objectives and the team's actual capacity. Do not build infinite escalation loops or page everyone simultaneously unless policy demands it.

Distinguish:

- **Acknowledgement:** someone confirms they have taken responsibility.
- **Triage:** they start assessing scope and root cause.
- **Mitigation:** impact has been reduced.
- **Resolution:** the service has recovered per verification criteria.

A paging provider can automate escalation on missed acknowledgements; confirming triage, mitigation, and resolution usually requires logging in the incident system or operational workflow.

## 10. Grouping and Repeat Timing by Urgency

Grouping parameters affect when recipients receive notifications. Immediate pages usually need a short `group_wait` to reduce latency; warnings can wait longer to bundle alerts from the same incident. `repeat_interval` needs to align with acknowledgement and escalation policies.

Reference example:

| Urgency | `group_wait` | `repeat_interval` | Rationale |
|---|---:|---:|---|
| Immediate | 5–10 seconds | 10–15 minutes | Minimize page latency and remind if still unaddressed |
| Urgent | 15–30 seconds | 30 minutes | Allow grouping related alerts while still reminding within the shift |
| Business-hours | 1–2 minutes or per queue | Per ticket workflow | Avoid noisy repeats; ticketing system manages deadlines |
| Informational | 1–5 minutes | Scheduled digest | Prefer aggregation over real-time notifications |

These values are starting points only. Alertmanager's `repeat_interval` does not replace an escalation policy. If the paging provider needs to escalate after 5 minutes, do not set a 30-minute repeat interval expecting Alertmanager to drive escalation on SLA. Let the paging provider manage acknowledgement and escalation; Alertmanager throttles notification groups.

## 11. Receiver Configuration and Backup Paths

A route is only useful when the receiver works and is monitored. Declare integrations per environment, keep credentials outside public config files, and monitor endpoint responses.

Condensed receiver structure example:

```yaml
receivers:
  - name: oncall-paging
    webhook_configs:
      - url: "https://paging.example/api/alerts"
        send_resolved: true

  - name: incident-chat
    webhook_configs:
      - url: "https://chat.example/hooks/incident"
        send_resolved: true

  - name: work-ticket
    webhook_configs:
      - url: "https://tickets.example/api/alert-events"
        send_resolved: true

  - name: alert-triage
    webhook_configs:
      - url: "https://ops.example/api/unrouted-alerts"
        send_resolved: true
```

These URLs are examples, not real endpoints. In production, configure authentication, TLS, timeouts, retries, secret management, and delivery failure handling per integration. If a receiver fails, emit metrics/logs to detect notification errors; do not assume Alertmanager guarantees the responder received and acknowledged the alert.

The `alert-triage` fallback route catches missing labels or undefined urgencies. The triage group must have an owner and a workflow for unmatched alerts; if the fallback itself is unmonitored, alerts can vanish from the workflow.

## 12. Complete Example: Immediate Pages and Business-Hours Tickets

The example below combines urgency-based routes with an additional chat route for pages:

```yaml
route:
  receiver: alert-triage
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-paging
      group_wait: 10s
      repeat_interval: 15m
      continue: true

    - matchers:
        - urgency="immediate"
      receiver: incident-chat

    - matchers:
        - urgency="business-hours"
      receiver: work-ticket

    - matchers:
        - urgency="informational"
      receiver: operations-digest
```

Given an alert:

```yaml
labels:
  service: checkout
  environment: production
  region: ap-southeast-1
  team: payments
  severity: critical
  urgency: immediate
annotations:
  summary: "Checkout is experiencing widespread payment errors"
  description: "Error ratio 8.2% over 5 minutes; acknowledgement target 5 minutes."
  runbook: "/runbooks/checkout/high-error-rate"
```

The alert is sent to `oncall-paging`, then continues matching the `incident-chat` route. The paging provider looks up the on-call schedule and manages acknowledgement/escalation. An alert with `urgency="business-hours"` goes to `work-ticket`, where the ticketing system assigns the owner and deadline according to the business calendar. Be sure to define `operations-digest` and the other receivers in the full configuration before deploying.

## 13. Handle Alerts Missing Labels or Matching No Route

An alert can fail to route properly if `urgency`, `team`, `service`, or `environment` is missing. Specify default behaviors:

- Missing `urgency`: route to triage; do not assume it is informational.
- Missing `team`: route to an owner registry or central triage group and create metadata remediation work.
- Unknown environment: do not send a production page based on an untrusted label; route to a configuration verification channel per policy.
- Unsupported `urgency` value: route to fallback and record a classification error.

Do not silently drop unmatched alerts. The root route needs a clear, monitored receiver with an owner. Periodically review alerts that hit fallback to fix labels or update the route tree.

## 14. Test Response Time and Routing Paths

Testing must measure the entire path, not just confirm a Prometheus rule enters the firing state:

1. **Rule evaluation:** the alert fires on the right condition with accurate `urgency`/`team`/`service` labels.
2. **Alertmanager routing:** the alert reaches the right receiver, and the fallback route catches missing labels.
3. **Grouping:** alerts from the same incident group by `service`/`region`; independent regions or owners are not mixed.
4. **Paging schedule:** the paging provider picks the right primary on-call given timezone, holidays, and overrides.
5. **Acknowledgement:** the responder receives and acknowledges; the timestamp is recorded.
6. **Escalation:** missing acknowledgement within the target window escalates to secondary or the next accountable role.
7. **Ticket deadline:** business-hours alerts create tickets in the right queue with the right owner and business-calendar due date.
8. **After-hours:** tickets do not page outside hours unless required by policy; Immediate alerts still page 24/7.
9. **Receiver failure:** endpoint timeouts or errors are logged and trigger a backup handling path.
10. **Resolved:** recovery state reaches the right receiver and updates the incident/ticket appropriately.
11. **Time intervals:** test weekdays, weekends, holidays, and actual timezones.
12. **End-to-end timing:** compare timestamps for alert firing, Alertmanager send, provider receipt, acknowledgement, and triage start.

Use synthetic alerts in staging with test receivers and test schedules. Do not test by randomly paging the entire production team. Record timestamps at every hop to spot latency in scraping, rule evaluation, Alertmanager, network, provider, or recipient devices.

## 15. Monitor Routing Quality

Metrics that show whether the routing policy works:

- Percentage of alerts reaching the right receiver and owner.
- Percentage of pages acknowledged within target.
- Time from alert firing to provider receipt and acknowledgement.
- Escalation rate due to missed acknowledgements.
- Number of alerts hitting fallback or missing routing labels.
- Notification delivery failure rate per receiver.
- Time from acknowledgement to triage and mitigation.
- Number of business-hours tickets overdue or unowned.

Do not use acknowledgement rate as the sole proxy for response quality. A page can be acknowledged quickly with no follow-up action; a ticket can land in the right queue and be forgotten. Combine paging, incident, ticket, and SLO data to assess real-world effectiveness.

## 16. Common Mistakes

- **Routing all alerts to one receiver:** recipients have to triage manually and may miss critical pages.
- **Relying solely on severity:** severity does not always indicate whether after-hours response is required; add urgency and response objectives.
- **Hard-coding individuals into rules:** on-call rosters change; use `team`/`service` and paging schedules.
- **Confusing `repeat_interval` with escalation:** Alertmanager repeats notifications, while the paging provider or incident process manages acknowledgement/escalation.
- **Using time intervals to delay all alerts:** can inadvertently block Immediate pages after hours.
- **No fallback route:** alerts missing labels or carrying new values may fail to reach an accountable person.
- **Not measuring response milestones:** cannot prove targets are met without acknowledgement and triage timestamps.
- **Not testing on-call schedules:** wrong timezones, holidays, or overrides can page someone who is off duty.
- **Not monitoring receivers:** Alertmanager sends, yet the integration fails or the endpoint fails to create tickets.
- **Paging every related team:** creates many recipients without a clear primary owner.

## 17. Pre-Release Checklist

For each alert type, confirm:

- Are severity and urgency defined separately with observable criteria?
- Do acknowledgement, triage, and mitigation targets have measurable timestamps?
- Are `team`, `service`, `environment`, and `urgency` labels standardized?
- Is the route tree ordered properly, with `continue` used only when multiple receivers are needed?
- Does Immediate have 24/7 paging, and does Business-hours have a scheduled queue and deadline?
- Do on-call schedules include timezones, holidays, overrides, secondaries, and fallbacks?
- Is escalation on missed acknowledgement configured and tested?
- Are receiver failures, route fallbacks, and missing-metadata alerts handled by an owner?
- Do grouping, repeat timing, and resolved notifications match the urgency?
- Has the end-to-end delivery path been measured with real timestamps?
- Do routing quality metrics have review owners and error-detection thresholds?

Routing by urgency and required response time ensures alerts reach the right person within the timeframe the incident allows. When urgency ties to response objectives, routes tie to owners, the paging provider manages schedules and escalation, and the ticketing system manages business-hours deadlines, operations teams can respond consistently and measure the effectiveness of the entire alerting pipeline.
