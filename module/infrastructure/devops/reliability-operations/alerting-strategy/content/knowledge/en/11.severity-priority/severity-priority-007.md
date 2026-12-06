# Avoiding Marking Every Alert at the Highest Severity

If every alert is assigned the highest severity, the on-call team receives too many pages and struggles to recognize incidents that genuinely require immediate reaction. A slight CPU uptick, a worker approaching a resource threshold, and a payment journey failing across regions should not create the same interruption for responders. When everything is labeled critical, severity labels lose meaning and recipients must re-triage every notification manually.

In `DEVOPS_ALERTING_STRATEGY`, severity must reflect the condition's current impact on users and services; priority expresses urgency or handling order within the operational context. Proper tiering reserves paging for issues needing immediate human action, while routing warnings and informational signals through less disruptive channels.

## 1. Why Not Label Every Alert at the Highest Level

Marking every rule as `critical` may create a false sense of caution, yet over time it undermines the alerting system:

- **Alert fatigue:** responders get woken up or interrupted too often, even when issues have not impacted users.
- **Loss of signal differentiation:** critical alerts compete for attention against dozens of resource alerts, brief spikes, or self-healing errors.
- **Misordered responses:** on-call responders may handle an easy-to-see alert first instead of an issue rapidly burning error budget or breaking core journeys.
- **Unrealistic response expectations:** if every alert demands immediate acknowledgement, on-call schedules and escalation workflows cannot keep up.
- **Operational data loses value:** critical counts climb without indicating actual risk levels.

The highest severity should carry a clear signal: the condition has already caused major impact or poses an immediate risk requiring an on-call responder capable of intervening quickly. An abnormal metric does not automatically equal a critical incident.

## 2. Distinguishing Severity and Priority

The two concepts are often conflated, yet they answer different questions:

| Concept | Question | Primary Basis | Example |
|---|---|---|---|
| Severity | How big an impact is the condition causing? | User scope, affected features, SLI/SLO degradation, data, and workaround availability | Checkout unable to complete transactions across regions has high severity |
| Priority | How soon must this work be handled relative to other work? | Severity, business deadlines, progression rate, time remaining to deadline, dependencies, and resources | A batch failure not yet affecting users directly but about to miss a deadline may have its priority raised |

Severity typically attaches to a condition or alert. Priority is typically determined when the on-call team or incident commander evaluates the work and context. An organization may use `P1`, `P2`, `P3` for priority and `critical`, `high`, `warning` for severity; the exact names matter less than consistent definitions.

For instance, a `warning` disk usage alert may get upgraded in priority when the disk fills rapidly and is forecast to run out before the next maintenance window. The severity of the metric state at that instant is still defined by current impact; priority rises because the handling deadline moved closer. Conversely, a minor bug in staging has low severity and low priority even if a metric crosses a technical threshold.

Do not derive priority solely from alert names or turn every critical alert into P1. Consider impact, time needed to act, and remediation feasibility.

## 3. Building Operationally Meaningful Severity Tiers

A simple model can use four tiers. The names and target times below are examples for service-owning teams to align on; calibrate them to SLOs, on-call policies, and service commitments.

| Severity | Meaning | Usually Appropriate Response | Suggested Channel |
|---|---|---|---|
| `critical` | Core functionality unusable, wide impact, or error budget burning very fast; requires immediate intervention | Page on-call, quick acknowledgement, immediate investigation and mitigation | Pager/call to primary on-call and secondary per policy |
| `high` | Significant degradation, limited scope, or workaround exists; owning team needs to handle promptly | Direct notification to team during shift, create incident/ticket with short deadline | On-call/chat channel and high-priority ticket |
| `warning` | Sign of risk or bad trend without significant user impact yet | Investigate during business hours or within agreed operational deadline | Team chat, ticket, or dashboard |
| `info` | State change or useful information requiring no immediate response | Monitor and log for reference | Event log, dashboard, or info channel |

Severity must be defined by outcomes. Do not define `critical` simply as "CPU over 90%" or "a pod restarted." High CPU can indicate normal load; pod restarts can self-heal. These signals only belong at the highest tier when tied to user impact, risk of losing serving capacity, or a clear intervention deadline.

## 4. Choosing Severity by Impact, Not Just Metrics

Before assigning severity, evaluate these factors:

1. **User journey:** which feature is impacted—is it a core journey like login, checkout, or order creation?
2. **Scope:** one request, one tenant, one cohort, one region, or the entire service?
3. **Degradation level:** how much has the SLI dropped, how high has latency risen, and is the SLO breached?
4. **Error budget burn rate:** how fast is the error budget draining, and how long before risk becomes unacceptable?
5. **Duration and trend:** is this a brief spike or sustained and spreading?
6. **Workarounds:** can users switch flows, safely retry, or use a backup region?
7. **Self-recovery:** does the system rebalance or retry successfully, or is human intervention needed?
8. **Required response time:** if we wait until the next business hours, will the impact worsen severely?

Not all factors need to be high to justify critical. A high-value transaction that cannot be retried may require immediate action even if it affects a small group. Conversely, a brief bad infrastructure metric that never degrades SLIs may only warrant a warning.

## 5. Example Matrix to Calibrate Alert Levels

The following table illustrates how to assign severity across common operational scenarios:

| Scenario | Observed Impact | Suggested Severity | Reason |
|---|---|---|---|
| Checkout unable to process transactions in multiple regions | Payment journey disrupted across wide scope | `critical` | Users cannot complete core functionality; needs immediate intervention |
| Checkout error rate climbs sharply in one region while others stay healthy | Portion of users impacted, traffic can shift | `high` or `critical` depending on extent | Consider user share, workaround, and error budget burn rate |
| Slight p95 latency rise still within SLO | No evidence of experience breaching limits | `warning` | Needs trend and dependency monitoring |
| Worker CPU high for 3 minutes, queue stays flat | Processing time unaffected | `warning` or no alert | No page needed without urgent action |
| Queue age rising fast and about to breach business deadline | Work at risk of missing commitments | `high` | Needs prompt investigation; can raise priority as deadline nears |
| Single pod restarts while other replicas serve and SLIs are normal | No significant impact | `info` or `warning` | Likely self-healing event; watch if recurring |
| Certificate expiring in 14 days | No current impact, time remains to act | `warning` | Create ticket with due date, no immediate page needed |
| Production scrape target drops data while synthetic probes and traffic stay good | Reduced observability, not proven service down | `warning` or `high` depending on scope | Restore telemetry; raise severity if blind on critical service with no fallback signal |

The matrix is a starting point, not a substitute for incident analysis. The same metric can have different severities by service, region, SLO, and time of day. For example, a 5-minute queue age may be normal for a background queue, yet critical for a payment flow requiring instant feedback.

## 6. Deciding to Page Based on Actionability

Pages interrupt responders and must be reserved for situations needing short-term human action. Before paging, answer:

- If nobody acts in the next 10–15 minutes, will impact grow significantly?
- Is there a specific person or team who can execute a mitigation?
- Does the notification carry enough evidence for the recipient to confirm the incident and begin acting?
- Can a ticket or chat alert wait for business hours while keeping risk within bounds?

Without a concrete urgent action, an alert usually should not wake someone up. Send a warning to the owning team, create a ticket, or surface it on a dashboard. If an alert needs review during the shift without a phone call, use `high` with an appropriate acknowledgement target.

Pages also require an accountable owner, on-call schedule, and escalation path. A critical alert lacking a valid receiver or on-call responder creates urgency without reducing impact.

## 7. Example Tiering with Prometheus Alert Rules

Suppose checkout has an error-rate metric and request-based SLI. Two rules can use different thresholds and sustained durations:

```yaml
groups:
  - name: checkout-severity
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum(rate(http_requests_total{
              service="checkout",
              outcome="error"
            }[5m]))
            /
            sum(rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.02
        for: 10m
        labels:
          service: checkout
          environment: production
          severity: warning
        annotations:
          summary: "Checkout error rate elevated"
          description: "Error ratio exceeded 2% for 10 minutes; check dashboard and dependencies."

      - alert: CheckoutErrorRateCritical
        expr: |
          (
            sum(rate(http_requests_total{
              service="checkout",
              outcome="error"
            }[5m]))
            /
            sum(rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.10
        for: 3m
        labels:
          service: checkout
          environment: production
          severity: critical
        annotations:
          summary: "Checkout experiencing critical error rate"
          description: "Error ratio exceeded 10% for 3 minutes; immediate on-call acknowledgement and mitigation needed."
```

The 2% and 10% thresholds are illustrative only. In practice, base them on SLOs, traffic, and impact. Both rules must guard against zero denominators, enforce minimum sample counts if appropriate, and maintain a separate path for critical transaction failures. Avoid duplicating the exact same expression with only a changed severity label unless there is a real distinction in impact or required response timing.

Both rules can fire simultaneously when the error ratio exceeds 10%. To prevent responders from receiving two pages for the same incident, design the critical rule to supersede warning, use conditional inhibition, or define non-overlapping tier bands. Test tier transitions so warning never suppresses critical, and when critical resolves, warning still holds true if warning conditions persist.

## 8. Routing by Severity and Priority

Alertmanager typically routes using labels such as `severity`, `team`, and `environment`. Example:

```yaml
route:
  receiver: platform-ticket
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
        - environment="production"
      receiver: primary-oncall

    - matchers:
        - severity="high"
      receiver: service-team-chat

    - matchers:
        - severity="warning"
      receiver: service-ticket

    - matchers:
        - severity="info"
      receiver: operations-events
```

This is a condensed configuration; receivers must be declared, and route ordering, `continue`, and inheritance rules must be checked per Alertmanager version. Production critical routes to primary on-call. Warning opens tickets or low-disruption notifications. Info records only in the event channel.

Priority can be set in the incident or ticketing system based on severity combined with deadlines and context. You do not necessarily have to attach a `priority` label to every alert if that value is only decided after human triage. If the system must route by priority, define the priority source, valid values, and update rules when conditions change.

## 9. Handling Severity Changes During an Incident

Severity is not an immutable label. As impact rises or falls, the on-call team needs to adjust the response level. However, severity changes must follow clear criteria:

- **Upgrade severity:** user reach expands, SLIs drop further, burn rate climbs to critical impact, or workarounds fail. Approaching deadlines typically raise priority; upgrade severity only when risk/impact meets the service's severity criteria.
- **Downgrade severity:** primary functionality recovers, impact is contained, workarounds stabilize, and SLIs return within acceptable bounds across a confirmation window.
- **Hold severity:** metric fluctuates without enough evidence of changed impact; continue monitoring and investigating.

When severity changes, consider the impact on alert identity. If `severity` is a label, changing its value can generate a different fingerprint in Alertmanager. Teams must decide how to handle old notifications, new notifications, and their linkage to avoid losing history or sending duplicate pages. Some incident management systems decouple incident severity from alert identity, allowing level updates without necessarily creating a new alert identity.

Do not lower severity just to shrink page counts while impact persists. Also do not raise severity merely because an alert has lingered long without evidence of growing impact. Duration can raise priority due to deadlines or risk, yet severity must still reflect impact level.

## 10. Anti-Patterns That Cause Severity Inflation

| Anti-Pattern | Manifestation | How to Fix |
|---|---|---|
| Every rule is `critical` | Pages for both early metric warnings and real outages | Clearly define critical criteria and downgrade non-impacting signals to warning/info |
| Severity tied to isolated resource thresholds | High CPU or memory always pages | Tie to SLIs, risky saturation, and self-recovery capability |
| Using severity as a substitute for deadlines | Jobs nearing lateness always get labeled critical | Keep severity tied to impact; use priority to reflect deadlines |
| No warning tier | Every anomaly becomes a page | Create business-hours channels and tickets with deadlines |
| Never reviewing alerts post-incident | Outdated rules continue paging falsely | Audit ignored alerts, non-actionable pages, and late-detected incidents |
| Upgrading severity by gut feel | Rule authors choose critical just to guarantee eyeballs | Use an impact matrix and owner approval |
| Downgrading severity to look good on metrics | Real outages stop paging | Evaluate against actual impact and verify post-change |

## 11. Measuring Severity Tiering Quality

Do not judge the system solely by its critical alert percentage. Track metrics showing whether tiering helps on-call responders act better:

- Pages per shift and after-hours page counts.
- Ratio of pages leading to mitigation actions or coordination decisions.
- Ratio of critical alerts closed with no impact or required action.
- Number of severe incidents discovered only via user reports or manual dashboards.
- Acknowledgement time and time-to-mitigate broken down by severity.
- Ratio of warning alerts lingering past committed deadlines.
- How often severity gets upgraded/downgraded during an incident and why.

After every major incident, review whether initial severity accurately reflected impact. If a warning repeatedly triggers manual pages, a clear impact-based critical rule may be missing. If many criticals require no immediate action, downgrade or fix conditions. Never aim to cut criticals at all costs; the goal is for each tier to drive appropriate response behavior.

## 12. End-to-End Example: Checkout and Background Worker

Suppose a platform has two components:

- Checkout API serving live transactions.
- A background worker processing invoices after transactions complete.

When checkout experiences a 12% error ratio across multiple regions and users cannot pay, the `CheckoutErrorRateCritical` alert carries `severity=critical` and pages the payments team. Responders must verify impact, check dependencies, and mitigate per runbook.

At the same time, the worker hits 92% CPU, yet queue age stays low, throughput meets demand, and deadlines remain distant. This signal carries `severity=warning`, creating a ticket for operations to inspect load. If the backlog climbs rapidly and is forecast to miss invoice deadlines, the ticket's priority increases for early handling; severity may rise if business impact actually occurs or risk becomes imminent per defined criteria.

The two alerts do not compete for the same page tier. Responders focus on the disrupted checkout transactions while still tracking worker work with an appropriate deadline. Once checkout recovers, its alert resolves after SLIs confirm stability; the worker ticket stays monitored until load normalizes.

## 13. Principles to Remember

- Severity describes impact level; priority describes urgency or processing order in context.
- Use the highest severity only when major impact or imminent risk requires immediate human action.
- Evaluate by user journey, scope, SLI/SLO, burn rate, workarounds, and required response timing.
- Use warning and info for risk signals or info not needing paging; define clear channels and handling deadlines.
- Never infer critical from a single infrastructure metric without a clear link to impact or risk.
- Define severity matrices, routes, on-call schedules, and escalations so each tier produces concrete behavior.
- When severity changes, check effects on fingerprints, notifications, and incident history.
- Audit non-actionable pages, overdue warnings, and late-detected incidents to calibrate tiering.
- The goal is paging the right incident, to the right person, at the right time—not making every alert look urgent.
