# Determining Alerts That Must Page vs. Alerts That Create Work Items

Not every anomaly needs to wake an on-call engineer. An alert should page when the impact is ongoing or about to become severe, requires immediate intervention by a responsible person, and waiting until the next business hours will increase damage. An alert should create a work item (ticket) when the issue needs investigation or remediation but can wait within an agreed timeframe without significant risk during the wait.

In DEVOPS_ALERTING_STRATEGY, the decision to page or ticket must be based on service health, SLOs, user impact, and the action the operations team can take. Severity tells how serious the consequences are; urgency tells how fast a response is needed; priority determines the processing order among tasks. Separating these three concepts helps reduce unnecessary pages while still promptly catching incidents that require immediate intervention.

## 1. Pages and Tickets Serve Two Types of Responses

A **Page** is an interruptive notification, usually sent to the on-call responder via paging, push, phone call, or a channel with an escalation mechanism. A page requires the recipient to pay immediate attention, acknowledge, and start assessing or mitigating impact. It is appropriate when an incident cannot wait.

A **Ticket** is a work item recorded in a work management system. A ticket has an owner, description, priority, deadline or handling target, evidence, and completion criteria. Tickets fit planned remediation, trend investigation, or eliminating risks before they turn into incidents.

| Criterion | Page On-Call | Ticket / Work Item |
|---|---|---|
| Response timing | Immediately within the current shift | During business schedule or defined handling deadline |
| Impact | Significantly impacting now or about to cause major consequences | Limited, has a workaround, or not yet causing immediate impact |
| If delayed | Damage, scope, or error budget loss can escalate rapidly | Risk remains controllable during the wait |
| Expected action | Acknowledge, mitigate, escalate, or coordinate incident | Investigate, fix configuration, plan, or eliminate risk |
| Recipient | On-call responder and owning team capable of reacting | Backlog/engineering/operations team with an owner |
| Tracking | Acknowledgement, escalation, incident state | Assignment, due date, progress, and closure criteria |

Pages and tickets are not two fixed severity levels. A High incident might warrant a ticket if a stable workaround is in place and no after-hours action is needed; an event affecting just a single irreversible transaction might require an immediate page. Decide based on consequences and how long action can be safely delayed.

## 2. Start from Impact and Required Action

Before picking a channel, describe the situation in user and business terms:

- Which journey is affected: login, checkout, search, sync, or batch processing?
- Who is affected and what is the scope: entire service, one region, one cohort, or one dependency?
- Which SLI/SLO is degrading? How long have error rate, latency, correctness, or freshness exceeded targets?
- Is the condition ongoing, spreading, or stabilized by a workaround?
- What happens if nobody acts in 15 minutes, one hour, or until the next business day?
- Is there a safe, clear action the on-call engineer can execute immediately?

A good page must correspond to an action requiring human intervention. If the recipient does not know what to verify or do, the alert likely lacks context, has the wrong threshold, or should not be a page.

For example, "CPU of a node reached 90%" is not enough to decide to page. If the node still has headroom, requests succeed, and autoscaling works, this may be a monitoring signal or a capacity ticket. If saturated CPU drives up p95 latency, error rate breaches the SLO, and users cannot complete checkout, the service-owning team must be paged.

## 3. Distinguishing Severity, Urgency, and Priority

The three concepts must be defined independently:

- **Severity:** how large the consequences are on users, data, revenue, safety, or service commitments.
- **Urgency:** how fast the consequences will grow if no action is taken.
- **Priority:** where the task ranks relative to other work, based on severity, urgency, obligations, and resources.

Examples:

| Scenario | Severity | Urgency | Potentially Appropriate Channel |
|---|---|---|---|
| Checkout down across an entire region, no workaround | High | Immediate | Page |
| Certificate expires in 20 days, renewal already scheduled | Medium | Time-bound but not immediate | Ticket with due date |
| A critical transaction recorded incorrectly and cannot self-heal | High | Immediate | Page to business-owning team |
| Disk usage climbing steadily, plenty of headroom, forecast to hit threshold in 2 weeks | Medium | Plannable | Capacity ticket |
| Slight error rate uptick, SLO unaffected and self-stabilized | Low/medium | Low | Ticket or observe |
| Telemetry pipeline stopped collecting on a critical system, no fallback signal | User impact potentially unknown | High due to loss of visibility | Page monitoring-owning team if monitoring blindness risk is immediate |

Do not rigidly map `severity=critical` to page and `severity=warning` to ticket without considering urgency. A serious issue that has been contained can transition to a post-incident follow-up ticket once stabilized; a risk that has not caused errors yet but has an imminent deadline may need a high-priority ticket.

## 4. Decision Rules for Page vs. Ticket

You can apply this decision sequence to each alert:

1. **Is there confirmed user impact or major risk?** If yes, determine scope and consequence level. If no, treat it as a health signal or risk needing verification.
2. **Does the condition require action before the next shift?** Look at degradation rate, error budget burn rate, deadlines, and spreading potential.
3. **If delayed, will damage or commitment thresholds be crossed?** If yes, page. If no, create a ticket with a specific deadline.
4. **Is there an on-call responder and a runbook with actionable steps?** If paging without an owner or remediation steps, fix routing/ownership before enabling.
5. **Is another alert already representing the same incident?** Grouping or inhibition can reduce duplicate pages, while preserving independent alerts.

```mermaid
flowchart TD
    A[Alert condition confirmed] --> B{Significant impact or major risk?}
    B -- No --> C{Needs handling before an imminent deadline?}
    C -- No --> D[Backlog ticket / monitor]
    C -- Yes --> E[Priority ticket with due date]
    B -- Yes --> F{Waiting until business hours increases damage?}
    F -- No --> G[Priority ticket or handle in-shift]
    F -- Yes --> H{Clear owner and immediate action exist?}
    H -- Yes --> I[Page on-call]
    H -- No --> J[Fix ownership / runbook / routing]
    I --> K[Acknowledge and mitigate]
    K --> L[Stabilize incident, create follow-up ticket if needed]
```

This is a decision framework, not an absolute automated formula. For critical transactions or regulatory obligations, dedicated policies may require paging even when event counts are small.

## 5. Using SLOs and Burn Rate to Determine Urgency

SLOs provide a quantitative way to know how fast a service is consuming its error budget. Burn rate is calculated as the observed bad event ratio divided by the allowable error ratio under the SLO:

\[
\text{Burn rate} = \frac{\text{Observed error ratio}}{1 - \text{SLO}}
\]

With a 99.9% SLO, the allowable error ratio is 0.1%. If the error ratio in a window is 1.44%, the burn rate is 14.4x. If this rate persists, the error budget drains rapidly and a page may be warranted.

A multi-window design helps confirm an incident is actively happening:

- The long window indicates significant budget has been consumed.
- The short window confirms the error rate remains high right now.
- Both crossing thresholds can trigger a fast page.
- Lower but sustained burn rates can create tickets to investigate and reduce risk.

Reference example for a 30-day SLO:

| Signal Level | Illustrative Burn Rate and Windows | Suggested Action |
|---|---|---|
| Very fast | 14.4x across both 1 hour and 5 minutes | Page if impact and SLI conditions are valid |
| Fast but sustained | 6x across both 6 hours and 30 minutes | Page per service policy or urgent ticket if workaround is active |
| Significant degradation | 3x across both 1 day and 2 hours | Priority ticket, handle per internal SLA |
| Slow consumption | 1x across both 3 days and 6 hours | Trend-tracking ticket or improvement plan |

These numbers are only a starting point. Recalculate based on the SLO period, journey criticality, traffic volume, response time, and remediation capability. Burn rate does not replace impact evaluation: a single transaction with major consequences may require a page even if the aggregate ratio has not crossed the threshold.

## 6. Page/Ticket Matrix with Operational Examples

| Signal | Actual Condition | Decision | Reason |
|---|---|---|---|
| Checkout error rate rising fast | High burn rate across multiple windows, users cannot complete transactions | Page | Impact is ongoing and needs immediate mitigation |
| Slight p95 latency increase | SLO still met, no errors, sustained trend but headroom remains | Ticket | Needs capacity/performance investigation without waking on-call |
| Queue growing rapidly | Oldest job age approaching business deadline, workers falling behind | Page or urgent ticket depending on remaining time | If deadline is about to be missed, immediate action is needed |
| Queue growing slowly | Enough headroom and forecast to finish before deadline | Ticket | Can plan worker scaling or consumer optimization |
| Single instance restart | Other replicas continue serving, self-heals, SLI unaffected | Ticket or monitor-only | No impact requiring after-hours response |
| Entire region unreachable | Users cannot access service, no failover | Page | Major impact requiring incident coordination |
| Certificate expiring soon | 30 days left, owner known, clear renewal process | Ticket with due date | Time-bound risk but no immediate response needed |
| Certificate expired | Essential API failing authentication | Page | Impact is actively occurring |
| Telemetry lost on a secondary dashboard | Alternative measurement source exists, SLI remains observable | Ticket | Can be restored during business hours |
| Telemetry lost on a critical system | No ability to detect incidents and no backup probe | Page monitoring team | Monitoring blindness risk could mask a severe outage |

## 7. Conditions for a High-Quality Page

Before configuring an alert route to paging, check these conditions:

- **Immediate impact or risk:** the alert does not merely reflect an anomalous technical metric with no user connection.
- **Sufficiently reliable evidence:** SLIs, synthetic probes, business status, or independent signals confirm the state.
- **Immediate action available:** the recipient can verify, rollback, failover, limit impact, or engage the right dependency team.
- **Clear owner:** a primary responsible team, with an on-call schedule and escalation path.
- **Runbook available:** verification steps, dashboards, queries, mitigations, and recovery criteria.
- **Closure criteria:** clear understanding of when the alert resolves and when the incident can close.
- **Duplicate control:** grouping, deduplication, and inhibition are designed so pages do not multiply per instance.

If an owner or on-call responder is missing, a page only creates noise. Fix ownership and routing before enabling. For major incidents, a page may be sent to both the incident coordination team and engineering team simultaneously per policy, provided roles are clear on who coordinates and who executes technical remediation.

## 8. Conditions for an Alert to Create a Ticket

A ticket must contain enough information so the recipient can act without reconstructing the entire detection process:

- Problem description and reason it needs handling.
- Relevant service, environment, cohort, or dependency.
- SLI/metric, current value, threshold, and observation window.
- Evidence: dashboards, logs, traces, events, or incident links.
- Current impact and risk if not handled before the deadline.
- Owner, priority, due date, or internal SLA.
- Proposed actions and completion criteria.

Do not create a new ticket every time an alert evaluation remains true. Deduplicate by fingerprint, service, alert type, or incident reference; update the existing open ticket when new data arrives. When the alert resolves, the ticket may still need to stay open to address the root cause or preventive work. Alert resolution does not automatically mean the ticket is complete.

### Distinguishing Remediation Tickets from Follow-Up Tickets

After a page, the on-call team can stabilize the service first and then create a follow-up ticket to fix the root cause, improve telemetry, add tests, or update runbooks. Follow-up tickets must link to the original incident, state remaining actions, and specify an owner and due date. Do not close the ticket just because the alert stopped firing.

## 9. Setting Priority and Handling Deadlines for Tickets

Tickets also need tiering so work can be ordered. A reference matrix:

| Priority | Example | Handling Expectation |
|---|---|---|
| P1 | High risk with imminent deadline, expiring workaround, or potential to cause a severe incident | Actively assign immediately during operating hours; consider paging if it cannot wait |
| P2 | Degradation with limited impact, needs prompt fix, workaround exists | Schedule in the nearest cycle per team policy |
| P3 | Technical debt or trend needing improvement, no current impact | Put in backlog and review as planned |
| P4 | Optional optimization or improvement | Execute when capacity permits |

Do not attach arbitrary hard deadlines if the organization has not agreed on handling SLAs. Tickets must have a meaningful due date or review checkpoint; tickets without an owner and deadline easily become an indefinite alert graveyard.

## 10. Routing, Grouping, and Inhibition

Routing should classify by stable labels such as `severity`, `service`, `environment`, `team`, or `region`. For example, `severity=page` routes to the on-call receiver, while `severity=ticket` routes to the work-item integration. Ensure every alert has a final route; the default route must not accidentally send all alerts to paging.

Grouping combines multiple alerts from the same incident into a single notification. Pick actionable labels like `alertname`, `service`, `environment`, and `region`. Avoid grouping too broadly where two independent incidents merge, or too narrowly where every instance triggers a page.

Inhibition can suppress secondary alerts while a higher-level alert is active—for example, individual pod disconnect alerts inhibited when an entire region loses connectivity. Inhibition only reduces duplicate notifications; it does not change alert conditions. Do not use inhibition to hide an alert with independent impact or separate handling obligations.

Once a page has been created for an incident, related recurring alerts can update the existing incident instead of creating a new page. Retain newly expanded scope or escalated severity so responders do not miss critical developments.

## 11. Escalation and Paging Responsibility

A page only works when there is a recipient and an escalation mechanism. On-call policy must define:

1. Primary on-call receiving the initial page.
2. Target acknowledgement time per approved policy.
3. Secondary on-call or team lead receiving escalation if there is no acknowledgement.
4. Dependency teams or incident commander paged when scope exceeds the first team's authority.
5. Fallback handling if the paging provider fails or the on-call schedule has no assignee.

Distinguish `delivered`, `acknowledged`, and `resolved`. A provider accepting a webhook successfully does not mean the responder acknowledged it. Acknowledgement also does not heal the SLI condition. If unacknowledged, escalation must proceed per policy; if the alert resolves before anyone picks it up, the system must still preserve history and decide whether to send a resolved notice.

## 12. Prometheus and Alertmanager Configuration Example

Prometheus alert rules can attach labels for routing:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorBudgetBurnFast
        expr: |
          (checkout:error_ratio:rate5m / 0.001 > 14.4)
          and
          (checkout:error_ratio:rate1h / 0.001 > 14.4)
        labels:
          severity: page
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Checkout is burning error budget rapidly"
          description: "Error ratio exceeded threshold on both short and long windows."
          runbook_url: "https://runbooks.example/checkout-slo"

      - alert: CheckoutLatencyTrend
        expr: checkout:p95_latency_seconds:rate30m > 0.5
        for: 15m
        labels:
          severity: ticket
          service: checkout
          team: checkout-platform
        annotations:
          summary: "Checkout p95 latency elevated persistently"
          description: "SLO not yet breached; investigate latency trend."
          runbook_url: "https://runbooks.example/checkout-latency"
```

This is an illustrative example. Recording rules, thresholds, metrics, and labels must be verified against actual SLIs. Do not use `severity=page` solely because burn rate crossed a threshold if the alert lacks an owner or appropriate action; confirm against service policy.

Alertmanager can route by severity:

```yaml
route:
  receiver: operations-ticket
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
      continue: false
    - matchers:
        - severity="ticket"
      receiver: operations-ticket
      continue: false

receivers:
  - name: oncall-pager
    webhook_configs:
      - url: https://oncall.example/api/alerts
        send_resolved: true
  - name: operations-ticket
    webhook_configs:
      - url: https://tickets.example/api/alerts
        send_resolved: true
```

URLs are illustrative placeholders. In production, endpoints require authentication, TLS, appropriate retries/timeouts, and delivery failure monitoring. Setting the default route to tickets prevents an unclassified alert from accidentally waking someone up; organizations can choose another default route, but must actively verify every alert has valid labels and routing.

## 13. Common Classification Errors

- **Paging every warning:** responders receive too many notifications and gradually ignore real pages.
- **Ticketing urgent issues:** impact keeps growing while work sits in the backlog.
- **Relying solely on severity:** ignoring urgency, deadlines, burn rate, and workaround availability.
- **Using CPU/RAM as an impact proxy:** resources spike while user experience remains fine, or users fail due to external dependencies despite normal resources.
- **Missing owner:** pages or tickets have no responsible team and no escalation path.
- **Duplicate tickets:** every evaluation creates a new ticket instead of updating the same issue.
- **Closing tickets on alert resolution:** root cause and preventive work remain unaddressed.
- **Overly broad inhibition:** independent incident alerts get suppressed alongside a higher-level alert.
- **Never testing after-hours:** pages are only tested during business hours, leaving on-call schedules or fallback channels unverified.

## 14. Testing Page vs. Ticket Decisions

Before enabling routing, drill the following scenarios:

1. **Widespread incident:** induce SLI errors across regions with high burn rate; verify the page reaches the right on-call team.
2. **Short spike:** spike error rate briefly then recover; verify no page triggers if sustained/multi-window conditions are unmet.
3. **Slow degradation:** gradually raise p95 or capacity usage while headroom remains; verify a ticket is created with owner and due date.
4. **Time-bound risk:** simulate an expiring certificate; verify a ticket is created with a deadline before the risk becomes an outage.
5. **Small but irreversible impact:** simulate a corrupted critical transaction; verify dedicated business rules can page despite low sample count.
6. **Telemetry loss:** drop signals on a critical service; verify page or ticket fires according to observability loss risk.
7. **Missing owner:** test an alert lacking a team label; verify config checks catch it and it does not silently route wrongly.
8. **Ticket deduplication:** keep an alert firing across multiple evaluations; verify one ticket updates instead of spawning multiple tickets.
9. **Grouping/inhibition:** generate multiple related alerts and one independent alert; verify duplicate pages are reduced while the independent alert arrives.
10. **Acknowledge and escalation:** fail to acknowledge the first page; verify escalation fires. Then acknowledge while keeping firing condition active; verify the incident stays open until recovery.
11. **Resolved and follow-up:** resolve the alert; verify follow-up tickets remain open if work remains.
12. **Fallback channel:** fail the paging provider; verify delivery errors are observed and the fallback path works.

After drills, measure after-hours page count, non-actionable page rate, unowned/overdue tickets, acknowledgement time, escalation count, and user-facing incidents not paged in time. Tune thresholds and rules based on evidence, not merely to reduce notification volume.

## 15. Page/Ticket Decision Specification Template

Use this template when onboarding an alert into operations:

```text
Alert name and service:
User journey / impact:
Affected scope and count:
SLI/SLO, error ratio, and burn rate:
Severity level:
Urgency level:
What happens if waiting until next business hours:
Workaround available and how long it holds:
Channel: page / ticket / monitor:
Recipient and owning team:
First action:
Acknowledgement target or due date:
Escalation condition:
Grouping, deduplication, and inhibition:
Dashboard, evidence, and runbook:
Resolved / ticket closure condition:
Test scenario and outcome:
Approver and review date:
```

Before approving a decision, confirm that pages are only used when immediate human intervention is needed and someone is accountable; tickets always have an owner, deadline, and completion criteria; severity reflects consequences, urgency reflects how long it can wait, and priority reflects work order. When these rules are tested alongside routing, grouping, inhibition, and escalation, operations can react quickly to truly urgent incidents while maintaining a clear backlog for planned risk mitigation.
