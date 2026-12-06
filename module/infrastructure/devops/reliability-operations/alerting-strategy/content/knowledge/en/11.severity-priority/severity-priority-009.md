# Reviewing Priority Based on Real Incidents and Actual Actions

An alert's severity level only matters when it leads to the right response. An alert labeled `critical` where nobody needs to act immediately interrupts the on-call team unnecessarily. Conversely, an alert categorized `warning` despite disrupting a critical business flow can prolong an outage. Therefore, priority levels must be reviewed against what actually happened in incidents and what actions recipients had to take.

In `DEVOPS_ALERTING_STRATEGY`, severity and priority must reflect user impact, SLO risk, response timing, and handling accountability. This lesson explains how to use incident data to calibrate classifications, evaluate pages and tickets, identify over-alerted or under-alerted conditions, and turn review findings into verifiable changes.

## 1. Distinguishing Severity and Priority

The two concepts are frequently paired yet answer two distinct questions:

- **Severity:** how large an impact does the incident have on users, data, functionality, or business operations?
- **Priority:** how soon does the team need to handle this work, given severity, remaining time, mitigation feasibility, and competing tasks?

A high-severity incident typically needs high priority, though the two values are not always identical. For instance, a severe data bug that has been isolated with no remaining risk of spreading may still require urgent investigation, yet direct response can transition from paging to controlled remediation. A moderate-severity bug growing rapidly toward an important business deadline may be prioritized for immediate action.

| Aspect | Severity | Priority |
|---|---|---|
| Question | How severe is the impact? | When must action be taken? |
| Based on | User scope, functionality, data, SLOs, and consequences | Severity, trend, response time, mitigation feasibility, and dependencies |
| Changes when | Incident reach or consequences change | Urgency or work ordering changes |
| Used for | Classifying incidents and response tier | Ordering pages, tickets, owners, and deadlines |

Avoid using a single label to stand in for both concepts if your workflow needs to separate impact level from handling deadline. If the alerting system only supports a `severity` label, clearly define how that label maps to paging and ticketing; work priority can live in the incident or issue tracker.

## 2. Building a Severity Scale with Observable Criteria

Labels such as `critical`, `high`, `warning`, or `low` only help when every team understands them the same way. Describe each tier using observable conditions, impact, and corresponding actions. The example below is a reference scale; organizations should calibrate it to their products, on-call schedules, and service commitments.

| Level | Typical Impact | Reference Response |
|---|---|---|
| SEV-1 / Critical | Core service down across a wide scope, data at severe risk of loss or corruption, many users unable to complete essential flows | Page immediately, trigger incident workflow, and appoint incident commander |
| SEV-2 / High | A critical feature or one region significantly degraded; limited workarounds or error budget burning very fast | Page owning team, investigate and mitigate during on-call shift |
| SEV-3 / Medium | Limited-scope degradation, workaround exists, no need to wake off-hours staff | Ticket with clear owner and deadline; monitor trend |
| SEV-4 / Low | Minor risk, anomaly not yet causing significant impact, or plannable improvement | Standard ticket, backlog, or tracking dashboard |

This scale is not a mechanical rule. A low-traffic operation involving data recovery or integrity may demand a high tier despite few users. A high CPU alert on one replica can stay low if the service still meets SLOs and needs no urgent intervention.

Each tier must define at minimum:

- Scope and impact types considered appropriate.
- Whether to page or create a ticket only.
- Accountable team and who holds authority to upgrade/downgrade.
- Target acknowledgement, update cadence, and handling times.
- Escalation or downgrade conditions as the incident evolves.

## 3. Using Incident Data to Audit Classification

Priority reviews must not rely solely on post-incident gut impressions. Gather enough data to compare the initial alert against actual impact and the response that took place.

For each incident, collect:

1. Alert rule, alert labels, initial severity, and firing start time.
2. SLIs/SLOs, error budget burn rate, traffic, and impacted user reach.
3. Severity and priority confirmed by the incident coordinator; all tier changes.
4. Receiving channel, paged team, acknowledgement time, and engagement start time.
5. Actions taken, rollback/failover/mitigation decisions, and outcomes.
6. Impact start time, mitigation time, and recovery time.
7. Related alerts, duplicate alerts, non-actionable alerts, and missed signals.
8. Workarounds, follow-up tickets, and open preventive action items.

This record answers whether the alert level matched actual impact. If a page drove a mitigation within minutes that prevented wider spread, paging was likely justified even if the incident closed quickly. If a warning repeatedly opens tickets that never drive action, revisit its conditions or routing.

## 4. Evaluating Over-Alerted and Under-Alerted Conditions

Categorize discrepancies between initial severity and real incidents:

| Review Outcome | Symptom | Questions to Check |
|---|---|---|
| Over-paged | Page fired with no significant impact and no after-hours action needed | Is threshold too sensitive? Are traffic guards or sustained duration missing? |
| Properly paged | Major impact or imminent risk; responder took necessary action | Did the page reach the right owner early enough? |
| Under-paged | High-impact incident only created a warning or ticket | Did SLIs miss a critical flow? Are burn rate thresholds or severity mappings wrong? |
| Proper warning | Needed investigation or planned work without waking on-call | Does the ticket have an owner, deadline, and completion criteria? |
| Non-actionable alert | Recipient could not tell what to do or lacked an owner | Is the rule genuinely alert-worthy? Are runbook or routing missing? |
| Missed alert | Incident discovered via customer support or manual checks | Missing telemetry, threshold, rule, or notification delivery path? |

Never conclude a page was wrong simply because the incident was resolved quickly. Fast resolution may be the direct result of paging promptly. Conversely, never assume a warning was fine just because no outage happened; the alert may have been ignored during a near miss.

## 5. Using Actual Actions as the Yardstick

A good alert must tie to a concrete decision or action. During reviews, look at what recipients actually did after receiving the notification:

- Did they verify blast radius on a dashboard?
- Did they execute a rollback, failover, scale, feature disable, or traffic shift?
- Did they contact a dependency owner or another team?
- Did they file a ticket to fix the root cause?
- Did they simply acknowledge and dismiss because no useful action existed?

If the same condition pages repeatedly with no urgent action, consider converting it to a warning/ticket or improving the runbook. First verify that inaction wasn't caused by missing permissions, poor docs, or misrouted recipients. Before downgrading severity, ask whether a specific action could have reduced impact if the scenario recurs.

If a warning frequently triggers rollbacks, failovers, or immediate hands-on intervention, the current tier is likely too low. Check the lag from condition onset to responder engagement; if waiting for business hours lets impact grow, upgrade to a page or add explicit paging conditions.

## 6. Cross-Referencing SLIs, SLOs, and Error Budgets

Incident reviews must evaluate alerts against impact metrics, not just infrastructure states. For availability SLIs, observed error ratios must follow the official SLI definition. Burn rate shows how many times faster than the allowable pace the error budget is being consumed.

A paging alert may be justified when:

- Burn rate is very high across both short and long windows.
- An essential flow's SLI has breached its target.
- Remaining error budget risks exhaustion before the team can handle it on a regular schedule.
- A data or security operation carries severe consequences even before showing up in aggregate SLIs.

A ticket can fit when burn rate rises slowly, blast radius is limited, and enough time remains before SLOs risk breaching. Yet tickets still need deadlines tied to budget burn speed; never leave an SLO alert languishing indefinitely in a backlog.

For example, with a 99.9% SLO, the allowable error ratio is 0.1%. If observed error ratio is 1.44%, burn rate equals 14.4x. Sustained for one hour of a 30-day SLO period, roughly 2% of the period's error budget is consumed. That signals paging should be considered if traffic and impact data are reliable.

Never use burn rate as the sole criterion. Check volume, user cohorts, business flows, and telemetry health. A completely lost region may stop emitting request metrics; synthetic checks or independent signals prevent mistaking "no data" for "no errors."

## 7. Evaluating Ticket Priority by Deadline and Risk

When an alert does not require paging, ticket priority must still reflect remaining time and risk level. A well-formed ticket needs:

- An ultimate accountable owner.
- Confirmed severity or impact tier.
- A handling deadline or next review timestamp.
- Relevant error budget or SLI trends.
- Required actions and completion criteria.
- Conditions that escalate the ticket into an incident/page.

Reference ticket classification example:

| Priority | Usage | Reference Deadline |
|---|---|---|
| P1 | High risk, could become an incident or exhaust error budget soon | Within shift or same day per policy |
| P2 | Degradation with impact, yet workarounds and handling lead time exist | Within a few business days |
| P3 | Reliability improvement or minor risk remediation | Per sprint/backlog plan |

These timeframes are examples only. Use agreed internal SLAs accounting for on-call schedules, cross-team dependencies, deployment lead times, and change windows. A high-priority ticket lacking an owner or realistic deadline still fails to generate action.

## 8. Designing the Feedback Loop from Incidents to Alert Rules

Every incident review should produce an explicit decision about alerting:

1. **Keep unchanged:** severity, thresholds, and actions worked well; no rule change needed.
2. **Tune threshold or duration:** reduce false pages or detect earlier based on historical evidence.
3. **Change level or routing:** warning to page, page to ticket, or reroute to a different owner.
4. **Add signals:** add missing SLIs, synthetic checks, metric freshness, or blast-radius dimensions.
5. **Fix runbook or payload:** recipients misunderstood actions, dashboards, or escalation rules.
6. **Retire alert:** rule is obsolete, duplicates another signal, or cannot drive valuable action.

Each decision must record rationale, assignee, due date, and verification plan. Do not tweak thresholds based on a single isolated incident without sufficient evidence; examine similar incidents, seasonal traffic, and near misses to avoid overfitting.

## 9. Example: Overly Sensitive Page Missing Traffic Guards

Suppose the initial rule pages whenever error ratio exceeds 2%:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum(rate(http_requests_total{service="checkout", outcome="bad"}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.02
        for: 1m
        labels:
          severity: page
          team: checkout
```

Incident review reveals many pages occurred when just one or two requests failed during ultra-low traffic. Not every low-volume page is useless; some low-traffic payment paths still matter. The right fix adds a volume guard on the aggregate SLI plus dedicated synthetic checks for essential flows.

Example rule with a volume guard:

```yaml
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", outcome="bad"}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.02
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 5m
        labels:
          severity: page
          team: checkout
```

The 1 request/second and `for: 5m` thresholds are illustrative and must be calibrated against baselines. Low-traffic payment paths should have independent probes or synthetic transactions so volume guards never blind critical signals. During reviews, log both pre/post page counts and real incident cases to verify noise reduction did not increase missed detections.

## 10. Example: Warning Needing Upgrade to Page

An initial rule only opened a ticket when p95 latency climbed. Incident reviews show p95 breached SLO repeatedly, users could not finish checkout, and the team only learned through customer support. This indicates the alert tier sat below actual impact.

Changes to consider:

- Define latency or availability SLIs accurately reflecting the checkout flow.
- Add short and long windows to catch severe degradation without paging on brief spikes.
- Set severity/page once impact and burn rate cross agreed thresholds.
- Route to Payments on-call instead of a general backlog channel.
- Document impact verification and rollback/failover steps in the runbook.
- Test elapsed time from SLI degradation until responder receives the page.

Do not just flip the `severity` label from `warning` to `page`. Verify thresholds, owner, receiver, on-call schedule, and first actions are all ready.

## 11. Measuring Post-Change Effectiveness

After adjustments, monitor both detection quality and operational load. Useful metrics include:

| Metric | Meaning | Interpretation |
|---|---|---|
| Actionable page rate | Share of pages driving meaningful action | Rising often indicates less noisy pages; read alongside missed incidents |
| False-positive page rate | Share of pages with no impact or needed action per agreed criteria | Falling is good provided incidents are not missed |
| Missed detection | Incidents lacking appropriate alerts or detected too late | Investigate causes and add missing signals |
| Time to acknowledge | Elapsed time from page to acknowledgement | Reflects intake responsiveness, not remediation quality |
| Time to mitigate | Time until impact is reduced | Measures response and runbook effectiveness |
| SLO impact | Error budget burned and breach duration | Indicates ultimate impact on reliability |
| Repeat/no-action count | Alert repetitions producing no new actions | May signal faulty grouping, inhibition, or alert conditions |

Never optimize a single metric in isolation. Cutting pages by downgrading every severity may lighten on-call load while spiking missed detections and SLO impact. Fast acknowledgement does not guarantee fast service recovery. Pair metrics with qualitative responder feedback.

## 12. Conducting Post-Incident Alert Reviews

A review session focuses on systems and decisions, never blaming individuals. Use this sequence:

1. Summarize user impact, affected services/regions, and incident duration.
2. Align timelines of alert firing, paging, acknowledgement, actions, and recovery.
3. Confirm whether initial severity accurately reflected impact at that time.
4. Evaluate priority: did paging or ticketing fit the required response window?
5. Audit payload, owner, routing, runbook, grouping, and inhibition.
6. Identify missing signals, duplicate alerts, or non-actionable pages.
7. Record decisions to keep/modify rules, assignees, and completion dates.
8. Set a follow-up review date after changes take effect.

Do not limit reviews to SEV-1 incidents. Near misses, persistent warnings, silenced pages, and ignored alerts provide vital evidence of how policies operate. Pick representative samples across services, regions, hours, and impact types.

## 13. Managing Severity and Priority Changes

When updating policies, document:

- Rule versions before and after.
- Change rationale and supporting incident/ticket evidence.
- Approver and rollout owner.
- Effective timestamp and test environment.
- Test results across normal load, incident conditions, and near misses.
- Metrics used to evaluate post-change outcomes.

If a change will substantially increase or decrease pages, roll out across a narrow scope or controlled observation window first. Notify the on-call team of changes affecting paging schedules, escalations, or runbooks. Avoid silently altering severity and surprising responders.

## 14. Common Mistakes

- **Equating severity with priority:** impact and handling deadlines are related yet distinct concepts. Define both separately if workflows need both.
- **Judging pages by resolution speed:** quick incidents can stem from timely paging. Inspect actual impact and what the action prevented.
- **Downgrading pages because responders didn't act:** inaction may stem from missing permissions, wrong owners, or weak runbooks. Verify root causes before changing levels.
- **Turning every warning into a page after one incident:** avoid overreacting to a single event; use historical data and SLO analysis.
- **Optimizing notification volume alone:** fewer alerts paired with more missed incidents is a failed change.
- **Tickets without deadlines:** non-paging alerts still need owners, priorities, and review dates.
- **Reviewing only SEV-1 incidents:** ignoring near misses and lingering warnings keeps the system from learning from early signs.
- **Changing labels without updating routes:** `severity: page` does nothing if Alertmanager still routes to the warning receiver.
- **Not measuring after changes:** without tracking outcomes, you cannot tell if new rules cut noise or delayed detection.

## 15. Review Checklist

For each alert or alert group, confirm:

- Does severity accurately reflect user, data, and SLO impact?
- Does priority reflect required action time and risk of delay?
- Did pages drive concrete urgent action, or should they become tickets?
- Did any warning/ticket ever trigger urgent intervention or late detection?
- Were any incidents or near misses missed by alerts?
- Are SLIs, burn rate, traffic, and blast radius signals sufficiently reliable?
- Do owner, route, receiver, runbook, and content fit the new tier?
- Were firing, resolved, escalation, and ticket deduplication tested?
- Are owner, completion deadline, and evaluation metrics set for each change?
- Is a follow-up review date scheduled to confirm outcomes?

Reviewing priority based on real incidents and actual actions lets alerting policies learn from operations instead of freezing around initial thresholds. When severity mirrors true impact, priority mirrors required reaction time, and every change is validated against incident/SLO data, on-call teams focus on problems genuinely demanding action while maintaining complete tracking of planned risks.
