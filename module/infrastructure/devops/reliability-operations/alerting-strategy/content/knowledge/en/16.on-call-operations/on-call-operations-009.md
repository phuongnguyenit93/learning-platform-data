# Gathering Responder Feedback to Improve Alerting Rules

On-call responders experience alerts under real incident conditions: they see whether pages arrive on time, whether payloads contain enough context to act, whether alerts fire repeatedly, and whether critical signals were missed. These observations are essential inputs for improving alert rules. Relying solely on firing counts or dashboards risks lowering page volume at the cost of slower incident detection—or increasing sensitivity until responders burn out.

In `DEVOPS_ALERTING_STRATEGY`, responder feedback must translate into evidence-backed updates to signals, thresholds, pending durations, grouping, inhibition, routing, or runbooks. This lesson explains how to capture feedback during and after incidents, classify issues, validate with data, make small verifiable changes, and monitor post-deployment impact.

## 1. Why a Responder Feedback Loop Is Essential

Alert rules start as assumptions about metrics and normal system behavior. Once running in production, they encounter real traffic, deployment schedules, dependency failures, architectural changes, and actual on-call workflows. Responders catch flaws that rule authors never anticipated:

- Pages firing during very low traffic when no action is needed.
- Critical degradation confined to one region or route that gets masked by global aggregation.
- `for` durations set so long that alerts arrive after users already suffered major impact.
- Multiple alerts from one root cause generating separate pages.
- Alerts routing to a team that does not own the service or to someone off shift.
- Payloads missing dashboards, runbooks, blast radius, or first-step guidance.
- Alerts resolving prematurely before SLIs stabilize, or flapping continuously around a threshold.
- Incidents discovered via customers or support with no corresponding alert.

A feedback loop turns those experiences into systematic improvements. The goal is not eliminating all pages; it is raising the share of alerts that drive timely, accurate action while reducing noise and preserving early detection of user-facing outages.

## 2. Capturing Feedback at Multiple Checkpoints

Do not wait until a formal post-incident review to ask responders how an alert performed. Memories of timelines, payloads, and actions fade quickly. Collect feedback at the right moments:

| Moment | Key Question | How to Capture |
|---|---|---|
| At page acknowledgment | Did the alert match the right service, severity, and owner? | Tag misroutes, missing context, or suspected false positives |
| During triage | What helped or slowed impact verification? | Note missing dashboards, queries, runbooks, or signals |
| After mitigation | Did the alert reflect when impact began subsiding? | Compare alert timeline against SLIs and actions |
| At resolution | Was the recovery condition reliable? Did it re-fire? | Flag flapping, premature resolution, or delayed notifications |
| Post-incident | What needs to change in rules, routing, grouping, or runbooks? | File action items with owners and verification criteria |
| During periodic review | Do patterns repeat across incidents or shifts? | Analyze trends and prioritize improvements |

In-incident feedback should stay lightweight and never slow down recovery. Use quick tags such as `wrong-owner`, `no-action`, `late-page`, `missing-context`, `duplicate-page`, or `missed-signal`, then attach supporting evidence during review.

## 3. Separating Rule Issues from Pipeline Issues

Not every complaint requires rewriting PromQL. Identify which layer caused the problem before making edits:

| Layer | Symptom | Improvement Direction |
|---|---|---|
| Instrumentation / SLI | Missing metrics, wrong units, inconsistent labels, or poor user-flow mapping | Fix telemetry sources and SLI definitions |
| Query / threshold | Overly sensitive threshold, missed impact, or flawed denominator | Fix PromQL, recording rules, or thresholds |
| Timing | Fires too early on jitter or too late due to `for` / measurement windows | Adjust range windows, evaluation intervals, or `for` |
| Grouping / dedup | One incident sends many notifications or distinct issues merge together | Fix alert labels and `group_by` |
| Inhibition / silence | Necessary alerts get suppressed or secondary alerts create noise | Narrow matchers and verify silence/inhibition lifecycles |
| Routing / on-call | Wrong team, schedule, or escalation path | Update route trees, owner metadata, and paging policies |
| Payload / runbook | Recipient cannot tell impact or next step | Improve annotations, templates, dashboards, and runbooks |
| Receiver / delivery | Webhook errors, delayed delivery, or broken acknowledgment sync | Fix integrations, retries, and pipeline observability |

For instance, a responder reporting "the page arrived late" does not automatically prove `for` is too long. Delay could sit in scraping, rule evaluation, Alertmanager `group_wait`, webhook retries, the paging provider, or the mobile device. Inspect timestamps at every hop to pinpoint the exact layer to fix.

## 4. Using a Concise, Structured Feedback Record

Feedback needs enough detail for others to reproduce and evaluate. A record per alert or incident can include:

- Incident ID and alert fingerprint/name.
- Service, environment, region, and receiving owner.
- Timestamps for alert firing, notification send, page acknowledgment, and triage start.
- SLI/SLO, burn rate, traffic, and user impact at the time.
- Classification: actionable, false positive, late, missed, duplicate, wrong route, or insufficient context.
- Actions actually taken and why the alert helped or hindered.
- Proposed change, accountable owner, and verification plan.

Example record:

```text
Incident: INC-2048
Alert: CheckoutHighErrorRate
Scope: checkout / production / ap-southeast-1
Feedback: PAGE_TOO_SENSITIVE_AT_LOW_TRAFFIC
Evidence:
  - Alert fired at 10:02:00 ICT
  - Traffic was 0.08 req/s
  - One failed synthetic transaction; customer impact limited
  - On-call verified recovery; no mitigation action required
Actual action: Investigated dashboard, then monitored
Suggested change: Add a traffic-aware condition and retain a separate synthetic check
Owner: Payments team
Validation: Replay low-traffic and real-incident windows; check missed detections
```

This is an illustrative example. Do not force responders to fill out every field during an emergency. Auto-attach timelines, labels, and dashboard links where possible; let the responder select a feedback category and add only what telemetry cannot infer.

## 5. Classifying Feedback by Operational Outcome

A shared taxonomy lets teams aggregate patterns consistently:

| Feedback Type | Meaning | Next Question |
|---|---|---|
| Actionable | Alert led to needed action | Can payload clarity or routing improve further? |
| False positive | Firing condition triggered without agreed impact or action criteria | Are metrics, volume guards, thresholds, or pending durations wrong? |
| No-action page | Valid signal, but no urgent action required | Should this be a warning/ticket or dashboard metric? |
| Late detection | Page arrived well after user impact started | Is delay in metrics, query, `for`, or notification delivery? |
| Missed detection | Outage discovered elsewhere without timely alert firing | Missing SLI, missing dimension, or overly loose threshold? |
| Duplicate / noisy | Multiple pages for one root cause, or repeated firing/resolved | Need grouping, dedup, inhibition, or hysteresis? |
| Wrong route | Recipient is not the owner or lacks authority to act | Are team metadata, route matchers, or schedules wrong? |
| Insufficient context | Responder had to hunt for service, scope, impact, or runbook | Need richer annotations, templates, or dashboard links? |
| Delivery failure | Alertmanager sent, but receiver failed delivery or ACK sync | Are webhooks, retries, provider, or ACK paths broken? |

Never lump `false positive` and `no-action page` into a single bucket. A page can reflect an accurate signal yet call for no urgent action—pointing to severity mapping, ownership, or runbook flaws rather than a bad query.

## 6. Validating Feedback with Evidence

Responder feedback is vital, yet must be cross-checked against data. Before implementing a proposed change, gather:

1. Timelines for alert firing, notification, acknowledgment, triage, mitigation, and resolution.
2. Raw metrics and recording rules before, during, and after the incident.
3. Traffic volume, absolute error counts, error ratios, latency, and synthetic checks.
4. SLIs/SLOs and error budget burn rates across relevant windows.
5. Other alerts sharing the same fingerprint, service, region, or dependency.
6. Route, receiver, silence, and inhibition states at the time.
7. Historical similar incidents and potential near misses.

If responders say a page is overly sensitive on one failed request, check actual traffic and the business impact of that request. If they report late paging, break down scrape, evaluation, `for`, `group_wait`, and delivery latencies. If they report missing context, inspect the actual message rendered on their device—not just the YAML annotation source.

Never tune thresholds from a single isolated event before verifying whether it is an outlier or a recurring pattern. However, a high-consequence near miss can still justify immediate action when the risk is clear.

## 7. Turning Feedback into Testable Hypotheses

Every change should begin with a concrete hypothesis:

```text
Observation: Page fires when traffic drops below 0.1 req/s without meaningful user impact.
Hypothesis: Error ratios over tiny denominators cause noisy pages.
Change: Add a volume guard to the error-ratio alert; keep a dedicated synthetic check for payment flows.
Expected outcome: Eliminates low-volume noise while still catching critical transaction failures.
Validation: Replay low-traffic windows, real outages, and synthetic failures.
```

A strong hypothesis states:

- Available evidence and its limitations.
- The most likely root cause.
- Which configuration or telemetry component will change.
- Expected impact on responders and users.
- Potential unintended side effects.
- How results will be measured to confirm or refute the hypothesis.

Avoid vague proposals like "raise thresholds to cut alerts." Specify which threshold, why, in what scope, and which safeguards preserve detection of real incidents.

## 8. Example: Reducing Noisy Pages Without Missing Critical Flows

Suppose an initial rule pages whenever checkout error ratio exceeds 2%:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum(rate(http_requests_total{service="checkout", outcome="error"}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.02
        for: 1m
        labels:
          severity: page
          team: payments
```

Responders report the ratio spikes wildly when only a few requests arrive. After checking traffic data, the team confirms they need a volume guard on the aggregate alert alongside an independent synthetic check for payments.

Illustrative updated rule:

```yaml
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum(rate(http_requests_total{service="checkout", outcome="error"}[5m]))
            /
            clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 1)
          ) > 0.02
          and
          sum(rate(http_requests_total{service="checkout"}[5m])) > 1
        for: 5m
        labels:
          severity: page
          team: payments
```

The `1` req/s threshold and `for: 5m` are illustrative values; calibrate them against historical data and SLO targets. `clamp_min` prevents division by zero but does not replace a volume guard. Synthetic checks must maintain their own separate alert so they are never masked by real-traffic volume guards.

Before deploying, replay at least three datasets: normal low-traffic periods, real impactful outages, and failed synthetic transactions. If false pages drop yet real outages or synthetic failures are detected noticeably later, the change misses the mark.

## 9. Example: Fixing Late Pages

Responders report pages arriving several minutes after checkout began failing. Do not immediately strip out `for`. Build a timeline first:

| Step | Example Timestamp | Latency |
|---|---|---:|
| SLI crosses threshold | 10:00:00 | — |
| Scrape captures first sample | 10:00:15 | 15 seconds |
| Rule fires after `for` | 10:04:30 | 4 minutes 30 seconds |
| Alertmanager dispatches notification | 10:05:00 | 30 seconds |
| Paging provider accepts page | 10:05:08 | 8 seconds |
| On-call acknowledges | 10:06:20 | 1 minute 12 seconds |

The timeline shows most delay sits in `for` and part in scrape/evaluation, while notification delivery is quick. If SLOs demand faster response, the team can shorten `for`, use shorter evaluation windows, or add a dedicated fast-burn alert—while replaying normal traffic to confirm transient blips do not page.

Distinguish whether the response target covers acknowledgment or mitigation. If a page arrives at 10:05 and gets acknowledged at 10:06 yet mitigation takes until 10:20, the bottleneck likely sits in runbooks, permissions, or dependencies—not notification latency.

## 10. Example: Fixing Accurate Alerts Sent to the Wrong Recipient

A `DatabaseConnectionSaturation` page reaches the application team when the needed fix is adjusting connection pools at the platform database layer. Responders complain "the alert is wrong," even though the query and threshold are completely accurate.

Inspect:

- Does the `team` label set by instrumentation or rules name the right owner?
- Do route matchers place a broad catch-all route ahead of a specific route?
- Does `continue: true` accidentally fan the alert out to extra receivers?
- Is the database team's on-call schedule active with a secondary?
- Does the runbook state clearly when to page the dependency team?

The fix may be updating ownership metadata or the route tree rather than touching PromQL. Afterward, send a test alert through the intended receiver and verify the right on-call engineer receives the page.

## 11. Measuring Improvement Across Multiple Dimensions

Never judge success by page count alone. A rule change can slash pages simply by making alerts dangerously lax. Track detection quality alongside responder experience:

| Metric | Question | Interpretation |
|---|---|---|
| Actionable page rate | Do pages drive needed action? | Rising is usually good if missed incidents do not increase |
| No-action page rate | How many pages needed no urgent action? | Falling is good while preserving needed sensitivity |
| Missed detection count | Which outages lacked timely alerts? | Must analyze root causes, not just count |
| Time to acknowledge | How fast do responders claim pages? | Measures intake responsiveness |
| Time to mitigate | How quickly is impact reduced? | Reflects alert quality combined with runbooks and permissions |
| Duplicate notification rate | How many repeated sends per incident? | Checks grouping, label identity, and retries |
| Wrong-route rate | Do pages reach the real owner? | Audits metadata, routes, and schedules |
| SLO / error-budget impact | Did changes reduce user impact? | Most important reliability outcome metric |
| Feedback closure time | How long from feedback to verified fix? | Measures process learning speed |

Slice metrics by service, region, urgency, and alert type. Avoid high-cardinality metric labels like `incident_id` or individual usernames; keep detailed identifiers in logs, incident databases, or analytics tables.

## 12. Prioritizing Feedback and Managing the Improvement Backlog

Not every suggestion warrants immediate rollout. Prioritize by:

1. **Risk of missed outages:** feedback showing severe incidents went undetected or paged too late.
2. **Responder drag:** misrouted, duplicated, or context-poor pages slowing triage.
3. **Frequency:** issues recurring across multiple incidents or shifts.
4. **Ease of fix:** small, testable, safely reversible changes.
5. **Blast radius:** shared rules spanning many services merit broader validation than single-service rules.

Every action item needs an owner, priority, target date, affected rule/service, and acceptance criteria. Never leave feedback buried in meeting notes or chat threads without tracking.

## 13. Workflow for Updating Alert Rules from Feedback

Run improvements through a consistent cycle:

1. **Log:** link feedback to the incident, alert fingerprint, and timeline.
2. **Classify:** pinpoint whether the issue is telemetry, query, timing, grouping, inhibition, routing, payload, or receiver.
3. **Gather evidence:** review metrics, SLOs, traffic, notifications, and actual actions.
4. **Formulate hypothesis:** state the change and expected outcome.
5. **Historical check:** replay normal traffic, real incidents, and near misses.
6. **Rule testing:** run `promtool check rules` and `promtool test rules` where applicable; verify output labels and pending/firing/resolved transitions.
7. **Pipeline testing:** verify Alertmanager routes, receivers, grouping, notification content, and acknowledgments.
8. **Controlled rollout:** review changes, limit blast radius where possible, and keep a rollback plan.
9. **Post-deploy observation:** monitor actionable page rates, missed detections, SLO impact, and responder feedback.
10. **Close the loop:** inform the responder who raised the feedback and update runbooks/docs.

A change is complete only when expected behavior is verified in practice—not when the rule PR merges.

## 14. Replaying Data to Avoid Overfitting to One Incident

Before changing thresholds or `for` durations, evaluate the updated expression against historical metric data when retained. Test across:

- Normal days covering both low and peak traffic.
- Deployments or batch jobs known to cause transient spikes.
- Real user-impacting incidents.
- Near misses or customer-reported issues.
- Periods of missing metrics or scrape failures.

Compare old and new rules:

| Outcome | Old Rule | New Rule | Question |
|---|---|---|---|
| Pages during normal hours | Baseline | Expected lower or steady | Did noise drop? |
| Detection time for real incidents | Baseline | Must not lag past target limits | Did sensitivity degrade? |
| Low-traffic pages | Potentially high | Expected lower | Do synthetic guards protect critical paths? |
| Missing-telemetry alerts | Baseline | Preserved or improved | Does it distinguish no-data from healthy? |

Metric replay cannot fully simulate delivery, routing, or human response. Pair rule tests with staging end-to-end checks and post-release review.

## 15. Running Blameless Post-Incident Reviews

Responders must feel safe stating that a page was useless or a rule missed an outage without fear of blame. Reviews aim to uncover systemic conditions that made actions reasonable at the time.

During review:

- Focus on data, timelines, decisions, and real-world constraints.
- Ask what information responders had *at that moment*—avoid hindsight bias.
- Separate human error from gaps in telemetry, docs, access, or process.
- Note what worked well so effective practices are kept.
- Assign owned improvements without creating an unprioritized wish list.

Feedback can conflict across shifts. One engineer may find a rule too noisy overnight while another wants instant pages on the same low-traffic flow. Reconcile against business objectives and data—often two separate signals solve both: an error-ratio alert with a volume guard plus a traffic-independent synthetic probe.

## 16. Sustaining a Regular Feedback Cadence

Match review cadence to team size so feedback stays actionable:

- **After severe incidents:** review fired alerts, missed alerts, routing, and actions promptly.
- **Weekly or per sprint:** triage new feedback items, no-action pages, and overdue tickets.
- **Monthly:** analyze trends by service, team, region, and alert class; prioritize shared fixes.
- **After major changes:** re-audit rules after architecture shifts, SLO updates, new regions, or paging provider swaps.

Not every alert warrants a long meeting. A feedback dashboard paired with an owned backlog typically suffices to spot recurring patterns; reserve deep reviews for high-risk or wide-scope changes.

## 17. Common Mistakes

- **Asking only "Was the page helpful?":** yields vague answers lacking evidence. Ask specifically about impact, actions, timing, and missing details.
- **Rewriting queries for every complaint:** root cause may sit in routes, receivers, runbooks, or schedules.
- **Treating lower page count as the sole goal:** drives up missed detections and SLO breaches.
- **Downgrading severity because recovery was fast:** timely paging may be the exact reason recovery was fast.
- **Ignoring near misses:** reviewing only paged outages misses blind spots completely.
- **Omitting timestamps:** makes it impossible to separate detection lag from delivery and ACK lag.
- **Skipping historical replay:** a rule tweak may quiet one case while missing future outages.
- **Leaving action items unowned:** feedback gets logged but drives zero change.
- **Failing to close the loop:** responders never learn whether or why their feedback changed anything.
- **Personalizing reviews:** chills openness and degrades feedback quality.

## 18. Checklist Before Closing a Feedback Item

For each piece of responder feedback, confirm:

- Has feedback been linked to the incident, alert fingerprint, and timeline?
- Was the issue classified cleanly across query, timing, routing, grouping, payload, and receiver?
- Were user impact, SLIs/SLOs, traffic, and actual responder actions verified?
- Is there a concrete hypothesis and expected outcome?
- Were old and new rules compared across normal traffic, outages, and near misses?
- Were firing, resolved, missing-data, routing, and notification paths tested?
- Does the change have an owner, reviewer, rollback plan, and tracking metrics?
- After deployment, were actionable pages and missed detections monitored?
- Did the responder who submitted feedback receive the outcome and rationale?

Capturing responder feedback enables the alerting strategy to learn from live operations. When feedback is logged promptly, categorized to the right layer, checked against SLIs/SLOs, and converted into testable hypotheses, teams sharpen rules without weakening outage detection. The loop closes only when changes are verified in production and responders see the results of their input.
