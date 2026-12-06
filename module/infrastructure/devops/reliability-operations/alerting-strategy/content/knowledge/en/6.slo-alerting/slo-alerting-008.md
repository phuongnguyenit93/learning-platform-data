# Separating Failures Requiring Immediate Paging from Degradations Requiring Tickets

When a service begins consuming its error budget, operations teams must choose the right level of response. Some situations expose users to severe errors and require waking the on-call engineer immediately. Other situations involve slow SLO degradation that does not require after-hours intervention yet needs tracked work with a clear owner and deadline. If every alert sends a page, the on-call team quickly burns out. If every alert only creates a ticket, ongoing incidents may go unaddressed too long.

In `DEVOPS_ALERTING_STRATEGY`, separating pages from tickets is the step that turns SLI/SLO signals into operational decisions. Classification should weigh user impact, error budget burn rate, urgency, actionability, and time remaining before the SLO breaches. The goal is routing the right problem to the right person fast enough to limit damage.

## 1. Pages and Tickets Solve Two Different Needs

A **page** is a notification requiring immediate human response, typically sent to the active on-call engineer through a channel capable of waking them. Paging fits when an issue is causing major impact or threatens imminent severe harm, and waiting until the next business hour would worsen the consequences.

A **ticket** is tracked work assigned to an owner and completed within a deadline. Ticketing fits when an issue needs investigation or remediation without requiring an engineer to drop current work immediately. A ticket must still carry priority, impact, due date, completion criteria, and links to a runbook or dashboard.

| Criterion | Page Immediately | Create a Ticket |
|---|---|---|
| Impact | Users face significant impact or severe incident is imminent | No major immediate impact; risk requires planned remediation |
| Degradation speed | Fast, burning error budget rapidly or risking outage shortly | Slow, accumulating over time or ample time left to resolve |
| Response time | Minutes or immediate per on-call policy | During business hours or per ticket SLA |
| Recipient | On-call rotation responsible for service restoration | Service, platform, or engineering team owner |
| Action | Investigate and mitigate impact immediately | Analyze root cause, schedule fix, and track progress |
| Example | Widespread checkout failure, error budget burning very fast | Error budget drifting down slowly, latency trending up without major impact yet |

Pages and tickets are two response paths, not two absolute severity labels. A ticket can carry high priority with a same-day deadline. A page can be downgraded once on-call confirms the impact has ended. What matters is defining clearly who has authority to change the response path and under what conditions transitions happen.

## 2. Evaluating by Impact, Speed, and Actionability

Before choosing page or ticket, answer five questions:

1. **Are users currently impacted?** Check the SLI, business flows, impacted users or regions, error ratio, and latency.
2. **Is the impact severe?** Determine whether core functionality is down, data is at risk of loss, or critical workflows are blocked.
3. **How fast are things getting worse?** Check burn rate, remaining error budget, and trends across multiple time windows.
4. **Is immediate human intervention needed?** If no urgent action can reduce impact, a page may only cause disruption without benefit. Identify the feasible action and its owning team.
5. **How much time remains before consequences become unacceptable?** Compare remaining time against response, investigation, and fix-deployment time.

A signal showing a high error ratio across only a few requests in a test flow may not need a page. Conversely, a low-traffic service handling essential transactions may need a page immediately when synthetic transactions fail. Never decide purely on a raw percentage while ignoring traffic volume and business significance.

## 3. Using SLOs and Error Budget Burn Rate to Classify

An SLO defines the reliability level a service commits to over a measurement period. With a 99.9% availability SLO, the allowed error ratio is 0.1% in the period. The error budget is the tolerable margin of errors before breaching the SLO.

Burn rate indicates how fast the error budget is being consumed compared to the allowed pace:

\[
\text{Burn rate} = \frac{\text{Observed error ratio}}{1 - \text{SLO target}}
\]

For example, with a 99.9% SLO, the allowed error ratio is 0.001. If the observed error ratio is 0.0144 (1.44%), the burn rate is 14.4x. If that rate persists for one hour within a 30-day SLO period, the service burns roughly 2% of the entire period's error budget in just one hour:

\[
\frac{14.4 \times 1\text{ hour}}{30 \times 24\text{ hours}} = 0.02
\]

High burn rates over short spans usually signal a need to page. Lower yet sustained burn rates often suit tickets, because the team still has time to act before the budget runs out. Use multiple windows to avoid reacting to a brief spike or missing persistent degradation.

For a 30-day window SLO, reference threshold pairs are commonly structured as follows. These are starting points to tune per service, not mandatory thresholds for every system.

| Reference Response | Burn Rate | Long Window | Short Window | Meaning |
|---|---:|---:|---:|---|
| Urgent page | 14.4x | 1 hour | 5 minutes | Consumes roughly 2% of budget in 1 hour if sustained |
| Page | 6x | 6 hours | 30 minutes | Strong degradation already sustained across a notable span |
| High-priority ticket | 3x | 1 day | 2 hours | Slower degradation, yet burning budget faster than planned |
| Tracking ticket | 1x | 3 days | 6 hours | Budget consumption rate matches the SLO's allowed pace |

Requiring both windows to cross threshold ensures the signal is both high in the short window and sustained long enough in the long window. When applying these thresholds, specify the exact SLO period, SLI type, and traffic denominator. For SLO periods other than 30 days, recalculate what fraction of error budget is consumed.

## 4. Preparing Burn-Rate Recording Rules

To keep alert examples readable, assume the pipeline normalizes request metrics by `service`, `slo`, and `outcome`, where `outcome="error"` marks requests failing the SLI. The error ratio must share the exact same numerator and denominator definitions as the official SLO. You can create recording rules for error ratios and burn rates across the required windows.

Example for a checkout service with a 99.9% availability SLO, making the allowed error ratio `0.001`:

```yaml
groups:
  - name: checkout-slo-recording
    rules:
      - record: slo:error_ratio:rate5m
        expr: |
          sum by (service, slo) (rate(http_requests_total{service="checkout", slo="availability", outcome="error"}[5m]))
          /
          clamp_min(sum by (service, slo) (rate(http_requests_total{service="checkout", slo="availability"}[5m])), 1)

      - record: slo:error_ratio:rate1h
        expr: |
          sum by (service, slo) (rate(http_requests_total{service="checkout", slo="availability", outcome="error"}[1h]))
          /
          clamp_min(sum by (service, slo) (rate(http_requests_total{service="checkout", slo="availability"}[1h])), 1)

      - record: slo:burn_rate:rate5m
        expr: slo:error_ratio:rate5m / 0.001

      - record: slo:burn_rate:rate1h
        expr: slo:error_ratio:rate1h / 0.001
```

This is an illustrative example. In real systems, recording rules should preserve identifying SLO labels, enforce suitable minimum traffic conditions, and be tested against missing data. `clamp_min` avoids division by zero, but does not solve low-traffic distortions on its own; if the denominator is tiny, the ratio may lack statistical meaning. For low-request services, supplement with absolute error counts, synthetic transactions, or measurements tailored to the business flow.

## 5. Example: Paging When Burn Rate Is High and Fast

With the 5-minute and 1-hour recording rules above, you can trigger a page alert when both windows exceed 14.4x:

```yaml
groups:
  - name: checkout-slo-page
    rules:
      - alert: CheckoutSLOFastBurnPage
        expr: |
          (slo:burn_rate:rate1h{service="checkout", slo="availability"} > 14.4)
          and on (service, slo)
          (slo:burn_rate:rate5m{service="checkout", slo="availability"} > 14.4)
        for: 1m
        labels:
          service: checkout
          slo: availability
          team: checkout
          notification: page
          severity: critical
        annotations:
          summary: "Checkout is burning error budget very rapidly"
          description: "Burn rate exceeded 14.4x across both 1-hour and 5-minute windows. Check user impact and restore the checkout flow immediately."
          runbook: "/runbooks/checkout/slo-fast-burn"
```

The recording rules keep `service` and `slo` labels; the alert expression filters for checkout/availability and uses `and on (service, slo)` to pair the two windows of the same SLO. When scaling to multiple services, drop the fixed `service="checkout"` filter while keeping the join on the identifying labels.

`for: 1m` provides extra hold-down time and can be omitted or tuned if the two windows already provide enough stability and very fast detection is needed. The `critical` level and `notification: page` label are illustrative internal conventions; Alertmanager must be configured to route that label to the paging system.

## 6. Example: Creating a Ticket When Budget Degrades Slowly

Suppose checkout's burn rate exceeds 3x over the 1-day and 2-hour windows. This indicates the error budget is being consumed faster than planned, yet without urgent impact the team can schedule investigation during business hours.

```yaml
groups:
  - name: checkout-slo-ticket
    rules:
      - alert: CheckoutSLOSlowBurnTicket
        expr: |
          (slo:burn_rate:rate1d > 3)
          and on (service, slo)
          (slo:burn_rate:rate2h > 3)
        for: 10m
        labels:
          service: checkout
          slo: availability
          team: checkout
          notification: ticket
          severity: warning
        annotations:
          summary: "Checkout is burning error budget faster than planned"
          description: "Burn rate exceeded 3x across 1-day and 2-hour windows. Investigate the trend, identify the cause, and propose remediation before budget drops further."
          runbook: "/runbooks/checkout/slo-slow-burn"
```

This rule assumes recording rules `slo:burn_rate:rate1d` and `slo:burn_rate:rate2h` were created similarly to the previous example. A ticket should include at least:

- Affected service, SLO, and time span.
- Current burn rate, remaining error budget, and trend compared to the previous period.
- Relevant dashboards, queries, logs, or traces.
- Accountable owner, priority level, and due date.
- Runbook, completion criteria, and conditions requiring escalation to a page.

Do not create duplicate tickets on every rule evaluation. The ticketing receiver needs deduplication or update-in-place logic keyed on a stable identifier such as `service + slo + alertname`. When the alert resolves, ticket status can be updated or recovery notes appended according to organizational workflow.

## 7. Deciding Between Page and Ticket When SLO and Impact Diverge

Burn rate is a critical signal, but does not replace impact evaluation. Certain cases require adjusting the response:

| Situation | Appropriate Response | Reason |
|---|---|---|
| Very high burn rate, checkout errors hitting many users | Page | Impact is ongoing and requires immediate mitigation |
| High burn rate with very low traffic, only one failed request | Verify via synthetic checks or absolute error count; do not page on ratio alone | Tiny sample size can make ratios meaningless |
| Sustained moderate burn rate, error budget dropping steadily | Ticket with a clear deadline | Time exists to investigate, but ongoing decay must be halted |
| SLO still within budget, yet an unrecoverable data operation failed | Page or follow corresponding emergency procedure | Business consequences can be severe before showing up in aggregate SLIs |
| SLI has no data or exporter stopped sending | Telemetry quality alert to owner; verify service via independent source | Missing data does not mean the service is healthy |
| Ticket open, yet condition widens into broad impact | Escalate to page and link incident to ticket | Urgency has changed |

When the SLO has not yet breached but the trend shows the error budget will run out before period end, the ticket may warrant high priority and a tight deadline. When a business failure carries heavy consequences not yet captured by the current SLI, operational policy must include a dedicated signal to page. Never let an aggregate SLO hide low-volume critical flows.

## 8. Configuring Page and Ticket Routing

Prometheus alert rules only generate alerts and send them to Alertmanager. Creating tickets or paging requires receivers and integrations configured in Alertmanager or an external orchestrator. Labels like `notification: page` and `notification: ticket` are team design conventions; they trigger no action without matching routes.

Example route configuration:

```yaml
route:
  receiver: default
  group_by: [alertname, service, slo]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - notification="page"
      receiver: oncall-page
      group_wait: 10s
    - matchers:
        - notification="ticket"
      receiver: slo-ticket
      group_wait: 1m
```

`oncall-page` and `slo-ticket` are illustrative receiver names; corresponding integration settings must be declared in Alertmanager. The page receiver can integrate with the on-call schedule's paging system. The ticket receiver can invoke a webhook or connector to create/update issues. Define retries, delivery acknowledgment, integration error handling, and safeguards against spawning duplicate tickets for the same alert.

Grouping consolidates related alerts by service and SLO. However, do not group so broadly that one ticket or page represents multiple unrelated services. Inhibition can suppress secondary alerts once a higher-severity incident is confirmed, but must be scoped to true dependency relationships. Never let inhibition hide a follow-up ticket needed after a paging incident resolves.

## 9. Escalating Tickets to Pages and Vice Versa

Response levels should be re-evaluated when conditions evolve:

- **Ticket escalated to page:** the SLI worsens rapidly, burn rate crosses page thresholds, user blast radius expands, data faces loss risk, or time left before SLO breach becomes shorter than estimated fix time.
- **Page downgraded to monitoring/ticket:** impact is mitigated, the SLI stabilizes, burn rate leaves urgent levels, and immediate on-call action is no longer needed. Downgrading requires confirmation from the incident commander or owner per policy.
- **Ticket closed:** the root cause or risk is resolved, completion criteria are verified, dashboards show no adverse trend, and follow-up actions are documented.

Tickets tied to a paging incident should be linked to the incident to preserve investigation history and postmortem follow-up tasks. Never close a ticket merely because an alert resolved: an alert may stop firing while the root cause or preventive fix remains incomplete.

## 10. Writing Actionable Alert Content and Runbooks

A page should let the on-call engineer answer quickly: which service is broken, who is affected, how urgent it is, where the dashboard is, and what the first mitigation step is. Annotations should state the SLI/SLO, burn rate, measurement windows, traffic conditions, and runbook link.

A ticket should help the recipient plan: how long the issue has existed, how fast the error budget is dropping, what needs investigation, who owns it, and when it is due. Avoid generating generic tickets saying only "SLO warning."

Page runbooks should prioritize impact verification, mitigation, and service restoration. Ticket runbooks should focus on trend analysis, root-cause discovery, instrumentation improvements, capacity adjustments, or fixing bugs before they become incidents. Both must specify how to verify results after acting.

## 11. Testing the Page/Ticket Policy

Before rollout, simulate these scenarios:

1. Burn rate spikes rapidly in both short and long windows: alert must reach the right on-call rotation and emit one page for the same incident.
2. Burn rate rises slowly over hours: alert must create or update a ticket with owner, priority, and due date.
3. Brief spike crosses threshold then recovers rapidly: must not emit a page if policy requires sustained conditions.
4. Very low traffic: volume guard or synthetic check must stop noisy ratios from causing false pages while still catching low-traffic business flows.
5. SLI loses data: telemetry alert must reach the right owner without assuming the service is healthy.
6. Open ticket escalates into an incident: escalation workflow must trigger a page and link both records.
7. Incident recovers: page must resolve promptly; follow-up ticket remains open until completed.
8. Ticket or paging receiver fails: system must have retries, delivery failure visibility, and manual fallback.
9. Multiple alerts share one root cause: grouping and deduplication must cut duplicates without hiding independent signals.

Test notification payloads, routes, recipients, runbooks, and end-to-end latency. A mathematically sound rule that fails to drive the right action in the receiving system still falls short of operational goals.

## 12. Pre-Release Checklist

For every SLO alert, verify:

- Are conditions requiring a page vs. conditions needing only a ticket clearly defined?
- Are user impact, severity, burn rate, and remaining time evaluated together?
- Do the SLI, error budget, and burn-rate windows share identical definitions?
- How are low traffic, missing data, and low-request business flows handled?
- Does a page have an on-call recipient, urgent action, and clear runbook?
- Does a ticket have an owner, priority, deadline, completion criteria, and deduplication?
- Are routes, receivers, grouping, and inhibition scoped properly?
- Do workflows exist to escalate tickets to pages, downgrade pages, and close tickets?
- Has the path from Prometheus to final recipient been tested end-to-end?

Separating pages from tickets based on user impact, error budget burn rate, and response time lets operations teams devote immediate focus to urgent recovery while responsibly tracking degradations suited for planned fixes. Every alert must lead to a clear action, an owner, and a timeline; that is what makes SLOs an operational steering tool rather than just numbers on a dashboard.
