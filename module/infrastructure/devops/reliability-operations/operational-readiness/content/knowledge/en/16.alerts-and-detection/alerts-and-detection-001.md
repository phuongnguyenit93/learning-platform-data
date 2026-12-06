# Distinguishing Page-Worthy Incidents from Watch-Only Signals

Not every anomaly in a system needs to wake up an on-call engineer. A good alert tells operators when a service is causing impact or is at risk of soon causing impact that requires immediate human intervention; a good watch signal helps a team spot trends, investigate during business hours, or create planned work. If every metric crossing a threshold sends a page, on-call engineers receive too many notifications, struggle to distinguish real incidents, and gradually lose trust in the alerting system. If page thresholds are set too high or rely only on errors that have already occurred, teams may detect problems too late.

The goal of alert design is to turn observability signals into actions matched to the level of urgency. You must evaluate user impact, rate of degradation, blast radius, self-healing capability, time remaining before breaching an SLO, and whether there is a concrete action the on-call engineer needs to take. A page must have a valid reason to wake someone up at that exact moment; a watch alert must have a place to live, an owner, and an appropriate review cadence.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, this classification capability is part of production readiness evaluation. A service must demonstrate that its alerts have owners, thresholds have a clear rationale, routing reaches the right people, runbooks are actionable, and escalation paths work. An Operational Readiness Review (ORR) reviewer must see evidence that the system wakes up on-call engineers when needed without turning normal fluctuations into urgent emergencies.

## Distinguishing signals, alerts, pages, and follow-up work

These concepts are often used interchangeably, but each serves a distinct purpose.

| Concept | Meaning | Expected action |
|---|---|---|
| Signal / telemetry | A metric, log, trace, event, or check result reflecting system state | Collect, store, and analyze |
| Detection rule | A condition or model that detects an anomalous pattern from signals | Evaluate state, duration, and scope |
| Alert | An operationally meaningful event that must be recorded and handled | Create an incident, ticket, notification, or page depending on severity |
| Page | An urgent notification to the on-call engineer because assessment or action is needed quickly | Wake on-call, acknowledge, and begin mitigation/investigation |
| Ticket / work item | Work requiring investigation or remediation that does not demand an immediate response | Add to backlog, assign an owner and deadline |
| Dashboard / watch signal | A signal used to observe trends or provide context | Monitor on a schedule or during an investigation |
| Notification | An informational message, change notice, or result that does not necessarily require action | Read when appropriate; do not wake on-call by default |

An alert can be configured as a page or a ticket depending on severity. Not every alert needs to wake up on-call. A metric crossing a threshold may just be input data for a rule; it should become a page only when the condition reflects a sufficiently urgent risk and has an appropriate action.

### Core decision questions

Before creating a page, answer four questions:

1. **Is there significant impact or risk of impact?** Are users unable to complete critical journeys, is data at risk of loss/corruption, or is an SLO likely to be breached?
2. **Is immediate action required?** If you wait until the next business hours, will the impact grow significantly or will the window to mitigate close?
3. **Can the on-call engineer take a concrete action?** Are there defined steps for investigation, load shedding, failover, rollback, isolation, or escalation?
4. **Is the signal sufficiently reliable?** Does the condition reflect a real symptom, filter out noise, and include enough context to avoid paging on a single bad sample?

If impact is low, immediate action is unnecessary, or no one can intervene, the signal is usually suited for a dashboard, ticket, or watch alert. If impact is severe, response time matters, and on-call has a feasible action, a page is the right choice.

## Criteria for waking up on-call

A page should be triggered when an incident is happening or likely to happen soon, a rapid response can reduce impact, and the recipient can execute or coordinate an action. You do not have to wait until every user is affected; a high-confidence early indicator may also warrant a page if the remaining time to act is short.

### User or business impact

Situations that typically require a page:

- Core business journeys cannot be completed or success rates drop sharply.
- Availability, latency, or correctness is breaching an SLO with a high error budget burn rate.
- A region, major tenant, or critical user group is disrupted.
- Data is at risk of loss, corruption, duplicate writes, or failing reconciliation.
- The system cannot process transactions, messages, or tasks that must finish within a business deadline.
- An essential dependency fails, leaving the service unable to serve its primary function.
- There are signs of intrusion, credential exposure, unauthorized access, or behavior requiring immediate incident response coordination.

Small scope does not automatically mean low severity. A single tenant may represent a large share of revenue, or a single transaction may carry severe consequences. Classify by actual impact and service obligations, not solely by overall request percentage.

### Rate of degradation and time remaining

A metric that has not yet breached an SLO may still require a page if its trend shows a limit will be crossed before the team can handle it. For example, disk space is at 15% remaining but growing fast enough to fill in a few hours; queue age is increasing exponentially; or a certificate is about to expire without a reliable automated renewal process.

Conversely, a few minutes of high CPU may not need a page if autoscaling has already handled it, request success and latency remain stable, and no urgent human intervention is needed. Rate, trend, and impact usually matter more than an instantaneous value.

### Need for human intervention

A page makes sense when on-call can do something: confirm the incident, trigger a runbook, halt a rollout, shed traffic, fail over regions, add capacity per plan, disable a feature flag, contact a vendor, or engage an incident commander. If the system self-heals and needs no confirmation, record the event and track the outcome; page only if self-healing fails or impact exceeds thresholds.

Do not page just "to let on-call know" when no action or decision is needed. Information such as a successful deployment, an autoscaler adding a replica, or a node replacing itself can be sent via notifications or dashboards.

### Signal reliability and detectability

Pages should avoid triggering on a bad telemetry sample, a single failed scrape, or an insignificant isolated outlier. You can use evaluation windows, a `for` duration, multiple independent signals, thresholds with hysteresis, or baseline comparisons. However, do not set wait times too long for critical failures, as that delays detection.

For data loss, security, or business-logic corruption scenarios, a single event may be severe enough to page. In those cases, put signal-source quality controls and secondary verification paths in place to reduce false positives.

## When to only watch or create a ticket

A signal usually does not need a page if there is no significant impact yet, it can wait until business hours, it self-heals within safe limits, or there is no urgent action. However, "do not page" does not mean "ignore." You must define where it is tracked, who owns it, and the escalation criteria if the situation changes.

Situations typically suited for watch/ticket:

- Short-term CPU, memory, or network spikes while SLIs/SLOs remain stable with headroom.
- A single replica restarts, the deployment replaces it automatically, healthy replica counts remain sufficient, and there is no user impact.
- Cache miss rate increases slightly while latency and dependency load show no degrading trend.
- A batch job runs late but stays within its completion window and does not affect downstream systems.
- Capacity grows steadily with plenty of lead time to handle through capacity planning.
- An optional dependency degrades while core functionality continues operating in its designed degraded mode.
- A configuration or certificate warning with enough lead time to handle via standard workflows.
- An isolated retry or timeout that recovered on its own without forming a trend or causing side effects.
- Informational deployment or autoscaling results that require no confirmation outside standard procedures.

Watch signals need escalation thresholds. For example, disk usage reaching an attention level can create a ticket, but if projected time-to-full is shorter than storage provisioning lead time, escalate to a page. A delayed batch job may only need a ticket while inside its SLA, but requires a page if oldest job age exceeds the business deadline.

### Watch does not mean unowned

Every watch signal should have an owner, a dashboard or ticket queue, a review schedule, and escalation conditions. If a metric continuously breaches a threshold without anyone looking at it or a plan to address it, it only creates noise and can obscure more important signals.

If a watch alert repeats frequently, decide on one of three paths: fix the root cause, promote it to a page if the risk is genuinely urgent, or remove the rule if it drives no action and adds no value. Do not keep an alert alive just because "it was configured a long time ago."

## Classification matrix by impact, urgency, and actionability

A signal can be evaluated along three axes: impact, urgency, and actionability. Signal confidence is an additional condition for deciding how to notify.

| Scenario | Impact | Urgency | Actionability | Typical classification |
|---|---|---|---|---|
| Widespread checkout API errors and failed transactions | High | Immediate | Yes: halt rollout, fail over, or mitigate dependency | Page |
| Error budget burn rising fast, risking exhaustion before business-hours handling | High | High | Yes: investigate and mitigate impact | Page |
| Primary database unavailable, automated failover incomplete | High | Immediate | Yes: verify failover and coordinate recovery | Page |
| Unauthorized access or suspected secret exposure detected | Very high | Immediate | Yes: isolate, revoke credentials, and engage Security | Page per security incident policy |
| Disk growing rapidly, projected full in a short time | Medium to high | High | Yes: safe cleanup or expand storage | Page if time remaining is short; otherwise create priority ticket |
| Brief high CPU while autoscaling and SLOs stay healthy | Low currently | Low | No immediate action needed | Watch/dashboard |
| Single Pod restart with healthy replacement replica | Low | Low | Can investigate later | Watch or ticket if recurring |
| Batch delayed but within SLA and stable backlog | Low | Low | Yes: monitor and investigate on schedule | Watch/ticket |
| Certificate has enough lead time for standard renewal | Medium | Not urgent | Yes: schedule work item | Ticket |
| Scheduled job fails with retries and distant deadline | Depends on business | Medium | Yes: monitor retries, handle if unrecovered | Watch/ticket; page if deadline breached or retries exhausted |

This matrix is a guideline only. Final classification must be based on service tier, business journeys, SLOs, contracts, and organizational incident procedures. An alert can change classification as a situation evolves: an initial watch becomes a page when impact spreads or time remaining shrinks.

## Using SLIs, SLOs, and error budgets to decide when to page

SLO-based alerting usually reflects the quality users actually experience. Instead of paging when CPU crosses a static number, a team can page when the rate of requests failing an SLI rises fast enough to consume the error budget at a dangerous pace.

### SLIs and SLOs

An SLI measures one aspect of experience, such as availability, latency, correctness, or freshness. An SLO is the target for that SLI over a time window. The error budget is the acceptable share of errors or downtime under the SLO.

For example, if an availability SLO is 99.9% over a 30-day window, the corresponding error budget is 0.1% of eligible events, or roughly 43.2 minutes in 30 days if the SLI is time-based. Actual calculation depends on whether the SLI is request-based or time-based, which traffic is counted, and exclusion rules.

### Error budget burn rate

Burn rate indicates how fast the error budget is being consumed compared to a steady consumption rate across the SLO window. A high burn rate means the system is spending budget faster than normal and may exhaust it before the measurement period ends.

A simple interpretation:

\[
BurnRate = \frac{ObservedErrorRate}{AllowedErrorRate}
\]

If an SLO allows a 0.1% error rate and the observed error rate is 1.44%, the burn rate is 14.4x. If sustained at that rate, a 30-day error budget could be exhausted in roughly 50 hours. This calculation is illustrative; real systems must compute using the exact SLI, eligible traffic, and evaluation windows.

### Multi-window, multi-burn-rate alerting

A long window detects a sufficiently sustained trend; a short window confirms the incident is still ongoing. Combining two windows reduces pages caused by brief spikes while still catching fast burns.

A common reference model uses window pairs such as 1 hour with 5 minutes for fast burn, 6 hours with 30 minutes for medium burn, and 3 days with 6 hours for slow sustained burn. Burn-rate multipliers and AND conditions across windows must be calibrated to the SLO, traffic volume, response time, and criticality. Do not copy sample thresholds verbatim across every service.

Design principles:

- Page when the long window shows significant budget consumption and the short window confirms the condition is still active.
- Use tickets or reviews when budget is consumed slowly, showing a trend without needing after-hours action.
- Split SLOs by critical journey or user group if an aggregate metric could mask localized impact.
- Do not page on burn rate when traffic is too low for the SLI to be meaningful; combine with synthetic checks or other signals.
- Define handling when telemetry is missing, scraping stops, or SLI data becomes untrustworthy.

### Do not substitute CPU or memory for user experience

CPU, memory, disk, connection pools, and queue depth are saturation signals or potential causes. They are useful for early warning, but they do not prove users are experiencing errors. High CPU can be normal operation; low CPU can accompany a deadlock or dependency timeout.

Prioritize paging on user symptoms or SLOs. Use saturation alerts to page when they indicate imminent risk to an SLO and a concrete action is needed—such as storage about to fill, a pool exhausting, or queue age about to breach a deadline. If there is no urgent risk yet, route them as watch/ticket.

## Designing thresholds and trigger conditions

Alert thresholds should be grounded in baselines, SLOs, capacity, self-healing time, and on-call actions. Do not pick a number just because a current dashboard uses it.

### Static thresholds

Static thresholds fit clear limits such as storage capacity, maximum connections, certificate expiry, or SLA-backed queue age. Choose the alert threshold far enough ahead of the hard limit for on-call to act.

For example, if storage takes several hours to expand, an alert should not trigger only when the filesystem is nearly full. Forecast time-to-full based on growth rate, paired with a buffer threshold for variance. For connection pools, page when active connections stay high and requests begin queuing or timing out, rather than necessarily paging as soon as utilization hits a fixed percentage.

### Rates, ratios, and percentiles

For request errors, use a ratio or count over an appropriate window. A single absolute error is normal at high traffic, whereas one error at very low traffic can spike a ratio dramatically. Combine minimum sample counts, error ratios, and SLIs/SLOs to avoid paging on tiny sample sizes.

Latency should use percentiles like p95/p99 alongside throughput and eligible request rate. Averages hide tail latency. However, percentiles at low traffic can be unstable; ensure enough samples or use synthetic probes.

### Hysteresis and hold duration

If a rule flips on and off around a threshold, on-call receives duplicate pages. Hysteresis uses different thresholds for triggering and recovering; a `for` duration requires the condition to persist continuously for a period before firing. Choose durations by severity:

- Severe failures, data loss, or security issues may require immediate firing.
- Availability failures can use a short window sufficient to confirm multiple samples.
- Saturation may need a sustained period to filter out normal spikes.
- Capacity trends can be computed from growth rate and time remaining rather than an instantaneous threshold.

When conditions recover, you may want the resolved state to hold steady for a period before sending a close notification. Avoid generating a new page every time a metric oscillates around a threshold.

### Anomaly detection

Anomaly detection can compare signals against baselines by hour, day of week, or seasonality. This helps with cyclical workloads, but you must avoid learning a prolonged incident as the new normal state. Anomaly alerts should have clear confidence levels, impact thresholds, and actionable criteria. Otherwise, use them as watch signals or inputs into SLO-based rules.

## Severity, routing, and escalation

Severity describes impact level and response priority; priority may describe backlog processing order. Both must be clearly defined in organizational procedures so recipients share the same understanding.

A reference taxonomy:

| Level | Description | Typical channel | Response expectation |
|---|---|---|---|
| SEV-1 / Critical | Core service widespread outage, data loss, or severe security risk | Page immediately, engage incident commander and required owners | Immediate response per incident process |
| SEV-2 / High | Critical function significantly degraded, rapid SLO burn, or risk of spreading | Page service on-call and escalate per policy | Prompt acknowledgement, investigation, and impact mitigation |
| SEV-3 / Moderate | Limited impact, workaround exists, or no after-hours action required | Ticket/notification; page if deadline or escalation conditions are met | Handle on shift or during business hours |
| SEV-4 / Low | Minor anomaly, informational, or operational improvement | Dashboard/backlog | Monitor and handle as planned |

Level names and response times are examples. Organizations should use their existing taxonomy and define criteria by service tier. Do not assign severity solely from alert names; the same failure can have different severity depending on blast radius and affected journeys.

### Routing to the right owner

Alerts should carry sufficient metadata for routing: service, team owner, environment, region, severity, component, and runbook link. The first recipient must know whether they are responsible for acknowledging, mitigating, or handing off. If an alert lacks an owner or its route is broken, that is a readiness failure.

Routing should include:

- Primary on-call for the service or domain.
- Secondary/backup on-call when primary does not respond.
- Escalation to the service owner or incident commander by severity.
- Security, database, network, cloud, or vendor contacts when a dependency falls in their scope.
- A fallback mechanism when on-call schedules, paging providers, or notification integrations fail.

Do not send every alert to a generic operations team if that team lacks the permissions or knowledge to act. Dependency-related alerts should route to the actual owner while keeping the service owner informed when user impact is affected.

### Acknowledgement and escalation timers

Pages must track states: sent, delivered, acknowledged, assigned, and resolved. Acknowledgement means the on-call engineer has taken responsibility for investigating; it does not mean the incident is resolved. If no acknowledgement occurs within the policy window, the system must escalate to backup or the incident commander.

Escalation must be tested. A three-tier policy with wrong phone numbers or an empty schedule is still a broken process. Test holidays, time zones, shift handoffs, and cases where an on-call engineer cannot access the paging application.

## Correlation, deduplication, grouping, and inhibition

A single incident can trigger hundreds of alerts simultaneously. If every alert creates a separate page, on-call is overwhelmed and struggles to see the root cause. Group signals sharing the same service, dependency, incident, or failure domain.

- **Deduplication:** merge duplicate alerts with the same fingerprint over a time period.
- **Grouping:** bundle multiple related alerts into one contextual notification or incident.
- **Inhibition:** temporarily suppress secondary alerts when a root-cause or higher-tier alert is already firing.
- **Silence/maintenance window:** temporarily pause notifications for a defined scope with an owner and expiration.
- **Correlation:** link alerts with deployments, config changes, dependency events, regions, or traces.

For example, when a region loses database connectivity, alerts may fire for API 5xx, connection pool exhausted, queue backlog, and worker lag. The root database/region alert can be the primary page; secondary alerts should be grouped or inhibited if they are known consequences. However, do not suppress independent signals that could indicate a distinct impact or greater severity.

Silences must never be used to hide an unresolved alert. Every silence requires a reason, creator, scope, automatic expiration, and a way to monitor during suppression. Maintenance windows must be announced and should not suppress security or data integrity alerts if policy requires continuous detection.

## Scenario-based classification examples

### Rising API 5xx errors

If the error ratio rises on a critical journey with sufficient request samples and fast SLO burn, page service on-call. Include endpoint, region, release version, error class, request rate, dashboard link, and runbook. If it was only a brief spike that cleared itself without impacting the SLO, record a watch event or notification.

### High CPU without user impact yet

If CPU rises for a few minutes, autoscaling adds replicas, and latency/errors stay within SLO, watch. If CPU stays high, headroom runs out, queues build, or SLO breach is projected before scaling completes, promote to a page because on-call needs to check capacity or shed load.

### Growing queue backlog

Do not page solely on queue depth. Evaluate oldest message age, arrival/processing rates, business deadlines, and whether the backlog is draining on its own. If the queue grows while consumers still keep up within SLA, watch. If oldest message age approaches the deadline or the backlog keeps growing past the point of recovery, page the pipeline owner.

### Expiring certificate

A certificate with enough time left for standard renewal typically creates a ticket with a deadline. If automated renewal fails and remaining time is shorter than remediation/escalation lead time, page. For an expired certificate already causing TLS failures, page based on user impact.

### Single replica restart

One restart can be informational if the replica is replaced and capacity remains sufficient. A restart loop, multiple replicas restarting simultaneously, or restarts causing loss of quorum/availability require a page. Distinguish isolated events from trends and blast radius.

### Scheduled job failure

If the job retries automatically and remains ahead of its business deadline, watch/ticket. If the job is required for settlement, reconciliation, or time-sensitive data delivery and retries are exhausted or the deadline is imminent, page the owner and dependent teams.

### Security detection

A high-confidence security alert for exposed credentials, privilege escalation, or unauthorized access typically requires a page per security incident policy, even when availability SLIs look normal. The alert must route to Security/appropriate on-call with safe evidence and isolation/revocation procedures. Do not include secrets or sensitive data in page payloads.

## Designing alert content so on-call can act

A page should immediately answer: what happened, which service is affected, why immediate action is needed, and where on-call should start.

Minimum content should include:

- **Short symptom-oriented title:** describe what is broken, not just a metric name.
- **Severity and urgency:** level, detection time, and why a page is warranted.
- **Service/owner/environment:** service, responsible team, production/staging, and region.
- **Impact:** affected endpoint, tenant, user journey, or data if identifiable.
- **Evidence:** current metric, baseline, evaluation window, SLO burn rate, or sample count.
- **Recent changes:** recent releases/config changes if correlation data exists.
- **Runbook:** link to investigation and mitigation instructions.
- **Dashboard/trace/log:** links to evidence sources with pre-applied filters.
- **Escalation:** team or role to contact if initial steps do not work.

Avoid generic names like `High CPU` without service and impact. A better name is `orders-api: checkout latency SLO burn is critical`. Content should not dump full logs; provide links to places where operators can investigate safely.

### An alert should lead to a clear action

The runbook must specify how to verify the symptom, check scope, take the first safe action, stop conditions, escalation steps, and recovery criteria. If no appropriate action exists, consider converting the alert to a watch or ticket. If an alert merely tells someone to "check the system," it is not specific enough to wake up on-call.

## Rule and routing examples

The Prometheus example below illustrates a page rule based on a high error ratio sustained over a window. The `0.05` threshold and `5m` duration are hypothetical placeholders; replace them with conditions derived from the service's SLO, baseline, and traffic.

```yaml
groups:
  - name: service-symptoms
    rules:
      - alert: OrdersApiHighErrorRatio
        expr: |
          (
            sum(rate(http_requests_total{service="orders-api",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="orders-api"}[5m]))
          ) > 0.05
          and
          sum(rate(http_requests_total{service="orders-api"}[5m])) > 1
        for: 5m
        labels:
          severity: page
          service: orders-api
          team: commerce-platform
        annotations:
          summary: "Orders API error ratio is elevated"
          description: "5xx ratio has remained above the configured threshold. Check the service SLO dashboard and current release."
          runbook_url: "https://runbooks.example.invalid/orders-api/high-error-ratio"
```

This sample rule has limitations: division must handle a zero denominator, metric labels must match instrumentation, and 5xx ratio does not cover every business error. In production, use recording rules, standardized SLIs, minimum sample conditions, and burn-rate alerts when SLOs exist. The `.invalid` URL is a placeholder, not a real runbook.

A conceptual routing example:

```yaml
route:
  receiver: platform-watch
  routes:
    - matchers:
        - severity="page"
        - team="commerce-platform"
      receiver: commerce-platform-oncall
      continue: false
    - matchers:
        - severity="ticket"
      receiver: operations-backlog
receivers:
  - name: commerce-platform-oncall
  - name: operations-backlog
```

This is an illustrative structure, not a complete configuration for Alertmanager or a specific paging provider. Real systems must declare endpoints, receivers, grouping, repeat intervals, escalation, and data protection policies. Test routes end-to-end to confirm pages reach the right on-call engineer.

## Testing alerts before production

Alerts must be tested as part of the service, not merely merged into a repository. Testing must confirm that rules fire accurately, do not fire under normal conditions, route properly, can be acknowledged, and have useful runbooks.

| Scenario | How to test | Expected result |
|---|---|---|
| Real user failure | Inject controlled errors in a test environment or use synthetic scenarios | SLI rule detects within target window and pages the right owner if criteria are met |
| Brief spike | Generate a short burst of errors shorter than the confirmation window | Rule does not emit a noisy page before criteria are met |
| Sustained incident | Maintain errors above threshold in a test environment | Alert fires and escalates per policy |
| Low traffic | Reduce traffic or send zero requests | No division by zero or false pages from tiny samples; separate no-data check works |
| Missing telemetry | Stop scrape/exporter or disrupt the pipeline | Monitoring gap detected by criticality; "no data" is not mistaken for "no errors" |
| Multiple alerts from same cause | Simulate a dependency failure | Grouping/dedup/inhibition works while preserving root alert and independent signals |
| Routing | Send test alerts by severity/team | Reaches the right primary on-call, backup, and escalation targets |
| Unacknowledged | Leave a test page unacknowledged in a drill environment | Escalation timer forwards to backup on schedule |
| Maintenance/silence | Create a time-bound, narrowly scoped silence | Only permitted alerts are suppressed; silence auto-expires and is audited |
| Runbook | An on-call engineer other than the author follows the alert | Finds dashboard, verifies symptom, and executes safe steps |
| Resolve | Restore normal conditions after alert firing | Alert transitions to resolved cleanly without continuous re-paging |
| Security alert | Use a test event per Security procedures | Pages the right security responder without exposing sensitive data |

Do not send real pages outside scheduled drills without notifying on-call. Use test receivers or test schedules to avoid disrupting shifts. After testing, remove silences/test routes and verify production configuration returns to its proper state.

## Measuring alerting quality

A good alerting system must be measured and improved. Counting alerts alone does not tell you whether they are useful.

Metrics to track:

- Page count by service, severity, shift, and time.
- Actionable page rate.
- False positive rate and repeat pages from the same cause.
- Count of pages lacking a valid owner or runbook.
- Time from signal to page (detection latency).
- Time to acknowledge and escalation rate.
- Share of pages handled by primary versus backup/escalation.
- Incidents discovered by users before monitoring (missed detections).
- Overdue or unreviewed watch/ticket alerts.
- Percentage of rules with recent tests and reviews.
- Coverage of SLOs and critical business journeys.

MTTA (Mean Time to Acknowledge) measures time until on-call acknowledges; MTTD (Mean Time to Detect) measures time until the system or team detects; MTTR has multiple definitions so organizations must align on start and end points. Do not use low MTTA as sole proof of good incident response: fast acknowledgement without mitigating action still leaves an incident unresolved.

### Alert fatigue and continuous improvement

If on-call frequently ignores, mutes, or bulk-acknowledges alerts without investigating, that indicates poor alert quality or unsustainable on-call load. Review periodically to:

- Merge duplicate alerts and fix rules causing false positives.
- Downgrade non-urgent signals from pages to tickets/watches.
- Add pages for incidents users detected before monitoring.
- Tune thresholds based on SLOs, baselines, and drill results.
- Delete rules that no longer have owners or actions.
- Update runbooks, dashboards, and escalation contacts.
- Evaluate page volume per shift and adjust rotation assignments.

Do not reduce pages just to make metrics look good. When page volume is too high, find the root cause: wrong metric, missing rule context, cascading dependencies, missing automation, or a genuinely unstable service.

## Runbooks for pages and escalation procedures

Every page should link to a corresponding runbook. A runbook does not need to repeat the entire architecture; it needs to help on-call verify symptoms, blast radius, safe steps, and who to contact.

An alert runbook should include:

1. Trigger condition and meaning of the alert.
2. Service owner, primary/secondary on-call, and escalation contacts.
3. Dashboards, logs, traces, and queries with verified access permissions.
4. Steps to confirm user impact and region/tenant scope.
5. Recent changes to check: releases, config, migrations, dependencies.
6. Approved mitigation actions, such as pausing a rollout, shedding load, or enabling degraded mode.
7. Conditions under which not to act and how to stop safely.
8. Recovery criteria and post-action observation period.
9. How to escalate to an incident commander, Security, database, network, or vendor.
10. How to record the timeline, decisions, and evidence.

Escalation policies must define when to engage backup, when to hand off to an incident commander, and when to declare a higher-severity incident. On-call engineers should not have to hunt for contact numbers or guess who holds decision authority mid-incident.

## Integrating into Operational Readiness Review

ORR must verify that critical signals are properly classified, routes work, and on-call can act. Reviewers should ask:

1. Which journeys and SLIs must wake up on-call when degraded?
2. Are page conditions based on impact, urgency, and actionability rather than raw infrastructure thresholds alone?
3. Which signals are watch/ticket only, and do they have owners and review schedules?
4. Do alerts include severity, service owner, team route, and runbook links?
5. Are SLOs and error budget burn used to detect degradation quickly enough?
6. Is missing telemetry distinguished from an error-free state?
7. Are deduplication, grouping, inhibition, and maintenance silences bounded and audited?
8. Are primary, secondary, and escalation contacts tested against real on-call schedules?
9. Does on-call have access to dashboards, logs, traces, runbooks, and mitigation controls?
10. Have alert rules, routing, acknowledgement, and escalation been drilled end-to-end?
11. Are false positive rates, actionable rates, missed detections, and alert fatigue tracked?
12. Who reviews alerts periodically and cleans up unowned or obsolete rules?

Evidence can include an alert inventory, SLO alert rules, routing configuration, on-call schedules, test page records, acknowledgement/escalation exercises, runbooks, dashboards, and alert review outcomes. Evidence must be tied to a release, service, environment, and test timestamp.

If an alert has no owner, fails to reach on-call, or lacks an actionable response when paging, that is a readiness gap. If a trend-only signal is paging after hours, adjust severity or convert it to a ticket with a deadline. Do not mark readiness as passed merely because dashboards have many charts or alert rules exist.

## Checklist for deciding page vs. watch

- [ ] Every page reflects user impact, critical risk, or SLO burn requiring fast response.
- [ ] Pages have concrete actions that on-call can execute or coordinate.
- [ ] Signals have sufficient reliability, windows, and sample counts; severe failures are not overly delayed.
- [ ] Watch/ticket items have owners, dashboards/backlogs, review schedules, and escalation conditions.
- [ ] SLIs/SLOs and error budgets are used to evaluate service impact.
- [ ] Saturation alerts are tied to risk and time remaining before impacting SLOs.
- [ ] Alerts include severity, service, environment, owner, impact, and runbook link.
- [ ] Routing to primary/secondary on-call and escalation targets has been tested.
- [ ] Dedup/grouping/inhibition reduces duplicate pages without hiding independent signals.
- [ ] Silences have reasons, owners, scopes, expirations, and audits; mandatory controls are never suppressed.
- [ ] No-data/monitoring failures are handled explicitly.
- [ ] Firing, resolve, routing, acknowledgement, escalation, and runbooks are tested.
- [ ] Metrics exist for false positives, actionable page rate, detection latency, and missed detections.
- [ ] Owners review alerts and retire rules that no longer add value.
- [ ] ORR evidence shows on-call can receive, understand, and act on pages.

Items marked not applicable must document a reason. Passing items require test evidence or live configuration proof. An unowned watch alert is also an operational issue; a page without an action indicates incomplete design.

## Common mistakes

- **Paging on every threshold breach:** creates alert fatigue and destroys prioritization. Page only when impact, urgency, and actionability align.
- **Paging only after widespread failure:** detects too late. Use burn rates, trends, and time-to-exhaustion for early risk awareness.
- **Using CPU/memory instead of SLIs:** high resource utilization does not always mean users are affected. Combine symptoms, saturation, and SLOs.
- **Not separating watch from page:** all signals go through the same route. Create distinct severities and channels.
- **Unowned watch signals:** watch alerts exist with no one looking at them. Assign owners, deadlines, and escalation conditions.
- **Thresholds without windows or hysteresis:** alerts flap continuously. Use sustained hold durations and sensible recovery thresholds.
- **Ignoring low traffic or no-data:** error ratios skew at small sample sizes, and lost telemetry looks like zero errors. Separate insufficient-data conditions.
- **Pages without runbooks:** on-call must improvise during an incident. Attach clear guidance and scoped dashboards.
- **Broken routing or empty schedules:** alerts fire but reach no one. Test end-to-end and configure backup escalation.
- **Overly broad suppression:** silences hide independent failures or last indefinitely. Restrict scope, enforce expiration, and audit.
- **Measuring only MTTA:** fast acknowledgement does not prove impact was mitigated. Track actions, recovery, and SLOs too.
- **Never reviewing old alerts:** services change while rules and owners stay stale. Review periodically and post-incident.
- **Assuming zero alerts means a healthy system:** the monitoring pipeline itself may be broken. Monitor detection and paging delivery paths directly.

An operationally ready alerting system clearly separates incidents that require waking up on-call from signals that only need observation, grounded in impact, response time, actionability, and signal reliability. When pages route accurately, carry actionable runbooks, and are tested end-to-end—while watch signals have owners and review cadences—teams can respond rapidly to real incidents without burning out on-call engineers with noise.
