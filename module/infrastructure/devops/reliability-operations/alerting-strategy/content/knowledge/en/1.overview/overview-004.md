# The Flow from Signal to Detection, Notification, and Action

In service operations, an alert is only valuable when it helps the responsible person recognize a meaningful issue, understand its impact, and begin the right action. A chart crossing a threshold or a successfully delivered notification is not enough to prove an alerting system works well. There must be a complete flow from observable data to remediation decisions, and finally confirmation that the service has recovered.

Within **DEVOPS_ALERTING_STRATEGY**, this flow is designed around service health, SLOs, and user impact. Detection thresholds should reflect urgency; grouping, deduplication, and inhibition reduce noise; routing delivers notifications to the right on-call team; runbooks guide action; and end-to-end testing verifies signals actually reach accountable responders.

## 1. The Big Picture

An operational alerting flow typically consists of the following stages:

```mermaid
flowchart TD
    A[Applications and infrastructure] --> B[Metrics, logs, traces, synthetic checks]
    B --> C[Normalize signals and labels]
    C --> D[Rules and SLI/SLO evaluation]
    D --> E{Alert condition met?}
    E -- Not yet --> F[Continue observing]
    F --> D
    E -- Yes --> G[Pending then Firing]
    G --> H[Deduplicate, group, inhibit, silence]
    H --> I[Route by service, team, and severity]
    I --> J[Pager, ticket, or info channel]
    J --> K[On-call acknowledges and triages]
    K --> L[Runbook and remediation actions]
    L --> M[Verify recovery and close incident]
    M --> N[Review, tune rules and runbooks]
    N --> D
```

Each stage has a question to answer:

| Stage | Operational question | Expected outcome |
|---|---|---|
| Signal collection | How is the service performing? | Data is fresh enough, accurately labeled, and traceable |
| Detection | What shows users or SLOs are being affected? | Meaningful alert condition with confirmation duration |
| Alert processing | Do multiple signals share the same root cause? | Events grouped, deduplicated, or inhibited appropriately |
| Routing | Who owns handling this and how fast must they respond? | Notification reaches the right team and channel |
| Action | What does on-call need to do next? | Clear runbook, owner, and recovery criteria |
| Feedback | Did the alert help resolve the issue faster? | Data to improve thresholds, routing, and processes |

The flow must also work when incidents happen outside business hours. Therefore, notification delivery needs recipients, acknowledgement mechanisms, escalation paths when there is no response, and checks verifying that the alerting system itself remains healthy.

## 2. Collecting and Selecting Meaningful Signals

Signals are observable data from applications, platforms, and user experience. Different data types complement one another:

| Signal type | What it is used for | Example |
|---|---|---|
| Metrics | Detecting trends and quantitative conditions | HTTP error rate, p95 latency, request count, CPU utilization |
| Logs | Explaining specific events and errors raised | Exceptions, error codes, details of a failed execution |
| Traces | Pinpointing the slow or failing step inside a request | A database call span taking excessive time |
| Synthetic checks | Verifying critical flows from an external perspective | Test login or order creation failing |
| Change events | Placing signals in operational context | New version deployment, config change, cluster scaling |

Metrics are usually well-suited for triggering alerts because they can be aggregated, computed as rates, and evaluated over time windows. Logs and traces usually help responders investigate after an alert has fired. Synthetic checks are useful when internal metrics look normal yet users cannot complete a critical journey.

Start from signals reflecting user experience. For HTTP services, the RED metrics—**Rate** (traffic), **Errors**, and **Duration** (processing time)—help determine whether the service is serving requests, whether requests are failing, and how long users wait. For resources, the USE metrics—**Utilization**, **Saturation** (contention or queuing), and **Errors**—help spot capacity risks.

Do not turn every resource metric into an urgent alert. Briefly high CPU may cause no impact; rising error rates or latency exceeding SLOs is more direct evidence of impact. Resource metrics remain important for early warning of capacity exhaustion, but severity and handling channel must match the time remaining before users are impacted.

### Input Data Quality

Before writing rules, verify that:

- Data is collected continuously with valid timestamps.
- `service`, `environment`, `cluster`, and `team` labels are consistent across related sources.
- Counter metrics are converted to rates using windows long enough to avoid low-sample noise.
- Zero values are clearly distinguished from missing data. No samples does not mean a healthy service.
- Labels do not contain high-cardinality values like request IDs, user IDs, or arbitrary URLs.
- Signals monitor the collection, rule evaluation, and alert delivery pipeline itself.

If telemetry stops updating, rules may fail to detect incidents. Therefore, set up separate alerts for disconnected scrape targets, lost heartbeats, or stale data. This acts as a safeguard against mistaking "no alerts" for "no problems."

## 3. Detecting Problems with Thresholds, Time, and SLOs

Alert rules turn signals into automatically evaluated conditions. A good rule answers: what condition is occurring, which service is affected, how quickly must someone respond, and who owns resolving it?

### Choosing How to Set Thresholds

No single thresholding approach fits every metric. You can combine the following:

| Thresholding approach | Fits best when | Things to watch |
|---|---|---|
| Static threshold | Clear technical limits or explicit commitments exist | Avoid picking arbitrary numbers untied to impact |
| Baseline threshold | Load is seasonal or varies by time of day | Requires sufficient historical data and control over behavior shifts |
| SLO/error budget threshold | Detecting the rate of reliability degradation | Must properly define the SLI, target, and evaluation window |
| Predictive threshold | Warning before exhausting storage or capacity | Forecasts must be validated and usually fit tickets better than pages |

Static thresholds work for CPU, disk capacity, or queue depth. For user-facing services, prioritize error rates, latency, and journey completion rates. A threshold should only trigger a page when on-call can take timely action to reduce impact.

### Tying Alerts to SLOs and Error Budgets

An SLI measures service quality, such as the proportion of successful requests or requests completing under a latency threshold. An SLO is the target set for an SLI over a time window. The error budget is the allowed deviation before the service fails to meet its target.

For example, an SLO of **99.9% successful requests over 30 days** permits a maximum error rate of 0.1% across that window. If the actual error rate is many times higher than allowed, the error budget burns down quickly. Burn rate expresses how fast the error budget is being consumed relative to the rate that just hits the SLO:

\[
\text{burn rate} = \frac{\text{observed error rate}}{1 - \text{target SLO}}
\]

With a 99.9% SLO, an error rate of 1.44% equals a burn rate of 14.4. A short window catches newly started incidents; a long window confirms the problem is not just a passing blip. Combining multiple windows cuts false alerts while still catching serious degradation.

Illustrative Prometheus rule example for HTTP 5xx error rate on a service:

```yaml
groups:
  - name: service-slo-alerts
    rules:
      - alert: HighErrorRate
        expr: |
          (
            sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
            /
            clamp_min(sum by (service) (rate(http_requests_total[5m])), 0.001)
          ) > 0.05
        for: 5m
        labels:
          severity: page
          team: checkout
        annotations:
          summary: "High 5xx error rate on {{ $labels.service }}"
          description: "5xx error rate exceeded 5% continuously for 5 minutes."
          runbook_url: "https://runbooks.example/services/http-errors"
```

This is a structural example, not a default threshold for every system. Metric names, labels, the 5% level, the `for` duration, and owning team must be replaced with each service's actual data and commitments. In very low-traffic systems, choose appropriate ways to handle small denominators and longer windows so a few failed requests do not trigger unnecessary pages.

### Avoiding Flapping Rules and Context-Free Alerts

The `for` duration requires the condition to persist continuously before transitioning to firing. Hysteresis or separate trigger and recovery thresholds can be used to prevent rapid toggling on and off. However, the wait duration must not be so long that it delays response to a severe incident.

A rule can be considered ready when it includes:

- A measurable trigger condition with explicit units or ratios.
- Evaluation window, confirmation duration, and recovery criteria.
- Service scope, environment, and owning team.
- Severity aligned with impact and required response time.
- Clear description, dashboard link, and runbook link.
- Checks for missing data, low traffic, and absent metrics.

## 4. Lifecycle of an Alert

In common rule-based systems, an alert typically moves through these states:

1. **Inactive:** the condition is not true.
2. **Pending:** the condition is true, but has not met the confirmation duration, such as `for: 5m`.
3. **Firing:** the condition is confirmed and the event requires handling.
4. **Resolved:** the condition is no longer true and the event is marked as recovered.

The firing state indicates the condition occurred; it does not by itself prove the root cause or blast radius. On-call needs to cross-reference dashboards, logs, traces, and recent changes to determine the incident scope. When the condition returns to normal, the system sends a resolved state so responders and channels know the event has ended.

The alert lifecycle must also be separated from the incident lifecycle. One incident can generate multiple alerts, and an alert might resolve while the overall incident is still under investigation. Therefore, operational processes need a place to log incidents, an incident commander or owner, status updates, and a decision to close the incident.

## 5. Reducing Noise Before Sending Notifications

One incident can produce dozens of alerts: a dependency stops responding, request latency climbs, queues fill up, and multiple instances report errors simultaneously. Sending every alert individually forces on-call to wade through huge volumes of duplicate messages under high pressure.

### Deduplication

Deduplication identifies repeated deliveries of the same alert based on a set of identifying labels. It prevents an actively firing event from generating identical notifications every time the system evaluates rules or resends payloads. Identifying keys must retain necessary distinguishing dimensions, such as `alertname`, `service`, `environment`, and `cluster`; do not include per-request varying labels in the key.

### Grouping

Grouping combines related alerts into one notification. You can group by `alertname`, `service`, `cluster`, or a combination matching how the on-call team investigates. For example, when many instances of the same service fail together, grouping by service and cluster gives responders the overall scope instead of sending one message per instance.

Common parameters include:

- `group_wait`: waits briefly before sending the first notification so alerts from the same incident have time to arrive and be grouped together.
- `group_interval`: wait time before sending updates to an existing group when changes occur.
- `repeat_interval`: interval before re-notifying for a group that remains unresolved.

Setting `group_wait` too long can delay critical pages; setting `repeat_interval` too short can nag on-call constantly. Choose values based on urgency and the team's acknowledgement workflow.

### Inhibition

Inhibition temporarily prevents a target alert from sending notifications while a higher-severity source alert is firing and specified labels match. For example, when `ServiceDown` already reports a service is down, latency and error-rate alerts for that same service can be inhibited. Detailed alerts can still remain visible in the UI for investigation; inhibition primarily cuts duplicate notifications.

The `equal` condition must include labels defining the exact same scope, such as `cluster` and `service`. If labels are missing or too broad, an incident in one service can accidentally inhibit alerts for another service. Test both matching and non-matching cases.

### Silence

A silence temporarily mutes notifications matching a set of matchers, typically used during planned maintenance or when on-call is already handling a known event. Silences require an author, reason, expiration timestamp, and narrow scope. Do not use long-lived silences to hide a noisy rule; fix the condition or routing at the source.

## 6. Routing to the Right People and Right Severity

Routing decides which team, responder, and channel receive an alert. Routing labels should be standardized right in the rule, minimally including:

| Label | Meaning | Example |
|---|---|---|
| `service` | Affected service | `checkout-api` |
| `team` | Responsible team | `checkout` |
| `environment` | Environment | `production` |
| `severity` | Urgency and response mode | `page`, `ticket`, `info` |
| `cluster` | Infrastructure scope | `prod-ap-southeast-1` |

A simple severity convention could be:

- **page:** active user impact or severe risk requiring immediate on-call response. Delivered via wake-up channels like pager/on-call.
- **ticket:** issue needing planned handling without waking on-call immediately. Creates a ticket for the owning team with a clear SLA.
- **info:** event for tracking or context requiring no immediate action.

Severity names do not define policy on their own. Each team must define impact criteria, response times, on-call hours, and corresponding escalation paths. Do not set `page` merely because a metric crossed a threshold if there is no concrete action on-call needs to take.

Abbreviated Alertmanager configuration example:

```yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, environment, cluster]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: production-oncall
    - matchers:
        - severity="ticket"
      receiver: team-ticket-queue

inhibit_rules:
  - source_matchers:
      - alertname="ServiceDown"
    target_matchers:
      - alertname=~"HighLatency|HighErrorRate"
    equal: [service, environment, cluster]
```

The configuration above illustrates grouping, routing by severity, and inhibiting detailed alerts when the service is already down. Receiver names must be declared in the corresponding integration config; ensure the default route has a receiving person or system and every production alert carries valid routing labels. In real configurations, verify route ordering, matchers, ownership, and behavior when labels are missing.

Delivery channels should also match the purpose. Pagers or phone calls serve pages; ticketing systems serve tracked work; chat can provide context or coordination, but should not be the sole channel for alerts needing to wake up on-call without reliable acknowledgement and escalation mechanisms.

## 7. From Notification to Action: Runbooks and Ownership

Notifications need to help recipients quickly answer four questions: what is happening, which service is affected, how urgent is it, and what is the next step? A useful alert typically includes:

- Short name describing the symptom without asserting a root cause before evidence exists.
- `service`, `environment`, `cluster`, and `team` to identify scope and owner.
- Severity and start time; if available, impact level or trend.
- Links to dashboards, relevant queries, logs/traces, and the runbook.
- Recovery verification criteria and escalation path if initial steps do not work.

A runbook should be written as an operational guide for the on-call engineer, including someone unfamiliar with the service. A practical structure includes:

1. **Purpose and impact:** which symptom triggers the runbook, and which users or business flows may be affected.
2. **Verification:** dashboards and queries to check to distinguish a real incident from telemetry bugs or false alerts.
3. **Diagnosis:** common causes and how to gather evidence safely.
4. **Mitigation:** authorized actions, preconditions, people to coordinate with, and rollback steps.
5. **Verification of recovery:** which metrics or user journeys must return to normal and for how long.
6. **Escalation:** next team or role when unable to restore within target time.
7. **Closure and documentation:** updating the incident, recovery time, confirmed root cause, and follow-up tasks.

For example, on an alert for rising 5xx errors on `checkout-api`, on-call can verify error rate and traffic on the dashboard, compare against recent deployment times, inspect traces to locate a failing dependency, then execute an approved rollback or traffic shift. Afterward, the responder verifies error rate, latency, and a test checkout transaction. Close the incident only once recovery signals stabilize and user impact has ended.

Runbooks should not instruct destructive actions or production changes without stating preconditions, permissions, and rollback options. If administrative privileges or decisions from another role are required, the runbook must clearly specify how to reach that person.

## 8. Testing the Entire Alerting Pipeline

A syntactically valid rule can still fail in production: metrics aren't collected, labels don't match routes, receivers are misconfigured, on-call schedules have no active responder, or runbook links are broken. Testing must therefore run from signal to recipient and action.

### Testing Layers

| Layer | How to test | What to verify |
|---|---|---|
| Data | Generate or replay sample metrics/logs | Signals carry right labels, units, and freshness |
| Rules | Use test data or rule validation tools | Trigger condition, `for` duration, labels, and annotations are right |
| Grouping/dedup | Emit multiple alerts in the same group and duplicate alerts | One notification contains all members; no wasteful repeats |
| Inhibition/silence | Trigger source/target alert pairs and test matchers | Only properly scoped alerts are inhibited or silenced |
| Routing | Send alerts with each severity, team, and environment | Right receiver, channel, and fallback |
| Delivery | Send test notifications to receiving systems | Receipt, acknowledgement, escalation, and resolve work |
| Action | Drill following the runbook | Responders find handling steps and recovery criteria |

Run a periodic pipeline-check alert sent to a test receiver and verified automatically or by an owner. A watchdog alert detects when rule evaluation or notification delivery stops working. Monitor delivery errors, delay from firing to receiver receipt, and alerts dropped due to missing labels.

### End-to-End Drill Scenario

For a production service with a 99.9% SLO, you can drill a rising error-rate scenario:

1. Emit test data causing error rate to exceed the defined condition over the confirmation duration.
2. Confirm the rule transitions from pending to firing and attaches `service`, `team`, `environment`, and `severity` properly.
3. Emit additional related alerts to verify grouping; re-emit the same alert to verify dedup.
4. Trigger source and target alerts to confirm inhibition only applies within the same service, environment, and cluster.
5. Verify the page reaches the right on-call schedule; confirm responders can open the dashboard and runbook.
6. Execute approved drill steps, then return data to normal.
7. Confirm the alert resolves, incident status updates, and no extra notifications repeat outside policy.
8. Record time to detect, deliver, acknowledge, act, and recover; file fixes if any step fails.

Do not generate load or errors in production to test alerts without a plan, blast-radius limits, and an accountable owner. Use staging environments, synthetic metrics, or test-receiver mechanisms to verify steps without causing real impact.

## 9. Measuring the Quality of the Alerting System

The number of alerts fired is not a quality metric. Measure whether alerts are accurate, reach the right people, and help reduce resolution time.

| Metric | Meaning | How to use |
|---|---|---|
| Alert-to-page delay | Time from condition qualification to page delivery | Spot delays in rules or pipeline |
| Delivery success rate | Proportion of notifications accepted by receivers | Find integration or configuration errors |
| Acknowledgement time | Time from page sent to on-call acknowledgement | Evaluate routing and on-call schedules |
| MTTD | Mean time to detect an incident | Evaluate detection capability |
| MTTA | Mean time until someone takes ownership | Evaluate responsiveness |
| MTTR | Mean time to restore service | Track operational outcomes alongside related factors |
| Actionable alert ratio | Proportion of alerts leading to a valid action or decision | Spot noisy or context-poor rules |
| Repeat/noise rate | Frequency of repeated notifications, false positives, or unowned alerts | Prioritize improving grouping, thresholds, and routing |

Time metrics need consistent start and end definitions. For instance, MTTD can be measured from incident start to system detection; acknowledgement time from page delivery to on-call acknowledgement. Do not compare numbers across teams if measurement definitions differ.

After every incident or drill, review which alerts actually aided decisions, which arrived late, which were wrongly inhibited, what information on-call lacked, and which runbook steps were outdated. Use that to adjust thresholds, labels, grouping, inhibition, on-call schedules, and documentation. Alerts that no longer drive useful actions should be fixed or retired in a controlled manner.

## 10. Common Design Mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Paging on every resource threshold | Responders woken up by signals with no immediate impact | Tie severity to SLOs, impact, and required action |
| Checking only a very short window | Easy to produce false alerts from spikes | Combine confirmation duration and longer windows |
| Ignoring missing data | Broken pipelines can make systems appear healthy | Add alerts for scrape failures, heartbeats, and stale data |
| Grouping by overly granular labels | One incident spawns too many groups | Pick labels matching how the on-call team handles issues |
| Inhibiting on overly broad labels | Alerts for other services get wrongly suppressed | Explicitly specify service, environment, and cluster in `equal` |
| Silences without expiration or reason | Real incidents get hidden for long periods | Require reason, owner, and expiration timestamp |
| Routing by severity without team | Alerts land in a shared channel owned by no one | Standardize owner labels and test fallbacks |
| Notifications without runbooks | Responders waste time figuring out remediation steps | Add guidance for verification, mitigation, and recovery |
| Testing only rules, not receivers | Rules fire, yet on-call never receives them | Drill the entire pipeline periodically |

## 11. Principles for Completing an Alerting Flow

Before putting an alert into operations, the owning team should be able to clearly answer:

1. Which signal proves the service or user experience is having a problem?
2. How are the condition, time window, and recovery criteria defined?
3. Does the alert severity match the impact and required response time?
4. Within what scope are alerts identified, grouped, deduplicated, and inhibited?
5. Which team receives the alert, via which channel, and who takes over if primary on-call does not respond?
6. Does the recipient have enough dashboards, context, and runbooks to take action?
7. Has the flow been tested from input data to notification, acknowledgement, action, and resolved state?

A good flow delivers the right signal to the right person at the right time, with enough information to begin handling it. By combining SLOs with well-calibrated thresholds, controlled noise reduction, ownership-based routing, and drilled runbooks, an alerting system becomes a reliable pillar of service operations rather than merely a source of notifications.
