# Distinguishing Monitoring, Observability, and Alerting

In service operations, the three concepts **monitoring**, **observability**, and **alerting** often appear together. They are closely related, yet they answer three different questions:

- Monitoring tells you whether known conditions of a service are within expected bounds.
- Observability helps you investigate the internal state of a service, even when an issue was never predicted beforehand.
- Alerting delivers a sufficiently important signal to the right person or responsible team so they can take action.

In an operational alerting strategy, these three roles must be clearly separated. If every anomalous metric is treated as an alert, the on-call team will be flooded with notifications. If there are only alerts without observability data and an investigation workflow, responders know something is wrong but struggle to find the cause. If there are only dashboards and logs without an alerting mechanism, an incident can drag on until users report errors.

In the **DEVOPS_ALERTING_STRATEGY** module, the goal is to design actionable alerts based on service health signals, SLOs, and user impact; then set thresholds, reduce noise via grouping and inhibition, route to the on-call team, build runbooks, and test the entire alerting pipeline.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how monitoring, observability, and alerting differ in purpose and output.
2. Describe how metrics, logs, and traces support monitoring and investigation.
3. Distinguish between signals to track, alerts requiring immediate human response, and information that only belongs on a dashboard.
4. Connect alerts to SLIs, SLOs, user impact, and incident response workflows.

## 1. Monitoring: Checking Known Conditions

**Monitoring** is the continuous collection and evaluation of system signals to determine whether a service is operating as expected. Operators usually start with known questions, such as:

- Has the successful request rate dropped below normal levels?
- Have p95 or p99 latencies exceeded their targets?
- Is the queue growing continuously or have workers stopped processing?
- Are disk space, memory, or connection pools approaching their limits?
- Are health checks or synthetic checks failing?

Monitoring typically relies on metrics, periodic checks, dashboards, and predefined rules. A team can track requests per second, error rates, latency, resource utilization, and dependency health. Once a condition is known to indicate risk, the team can set thresholds or track its trend.

For example, a dashboard shows the HTTP 5xx error rate rising from 0.1% to 3% over ten minutes. This is a monitoring signal showing service behavior has deviated from expected levels. Monitoring helps detect and quantify that deviation; by itself, it does not yet fully answer whether the root cause lies in a recent deployment, the database, or an external dependency.

Not every metric needs an alert. CPU spiking during a batch processing run may be normal behavior. A metric useful for trend analysis or capacity planning still has value even if it does not need to wake up the on-call engineer whenever it changes.

## 2. Observability: Inferring What Is Happening Inside

**Observability** describes how well one can infer the internal state of a system from the data it emits. It is especially useful when questions were not predicted in advance: where is a specific business flow slowing down, do errors only occur in one deployment region, or do they only affect a newly released version?

Three types of telemetry are commonly used together:

| Data type | What it provides | Example investigation questions |
|---|---|---|
| **Metrics** | Measurements aggregated over time, usable for spotting trends and computing SLIs | When did the error rate start rising? Which region has high latency? |
| **Logs** | Event records with context at a specific point in time | Which error caused the request to fail? Which config or dependency was recorded? |
| **Traces** | The path of a request across multiple services or components, including spans and durations | Was time spent in the API gateway, the payment service, or a database query? |

For example, metrics show checkout latency increasing. Logs may show many requests timing out when calling the payment service. The trace of a slow request may show the span calling the payment service accounts for most of the total duration. Combining these data sources narrows the investigation from an overall symptom down to the component likely causing the issue.

Having metrics, logs, and traces does not automatically mean a system has good observability. Data needs proper quality and context: consistent timestamps, clear service and environment names, deployment version, relevant region or dependency, and correlation IDs like trace IDs to link events belonging to the same request. High-cardinality labels or unstructured logs can also make searching expensive and unreliable.

Observability does not mean creating alerts for every anomaly either. An anomalous trace may only serve for investigation; a single error log may not impact users. Observability provides evidence to understand problems, whereas deciding whether to wake up the on-call team belongs to the alerting strategy.

## 3. Alerting: Turning Important Signals into Action

**Alerting** is the mechanism that evaluates signals against defined conditions and notifies the responsible person or system when a response is required. A good operational alert must answer at least three questions:

1. **What is happening?** State the symptom, service, environment, and blast radius.
2. **Why is action needed now?** Indicate the urgency, user impact, or error budget burn rate.
3. **Who needs to do what next?** Identify the receiving team, initial triage steps, and relevant runbook link.

The output of alerting is not just a red line on a dashboard. It is an operational flow comprising condition evaluation, labeling, grouping related alerts, applying inhibition when a root alert already explains subordinate alerts, routing to the on-call team, and delivering notifications through the appropriate channel. Upon receipt, the responder investigates using dashboards, logs, and traces, follows the runbook, and confirms service recovery.

Distinguish three ways of handling signals:

- **Dashboard:** for tracking, trend analysis, and investigation; does not necessarily need an immediate responder.
- **Ticket or low-severity alert:** for risks that need handling but do not require waking up on-call, such as capacity trending toward exhaustion in a few days.
- **Page or urgent alert:** for situations requiring rapid response from an owner, such as widespread transaction failures or rapid error budget burn against an SLO.

Alert thresholds must consider persistence, impact, and actionable steps. CPU exceeding 80% for one minute may not warrant a page if users are unaffected and the system still has serving capacity. Conversely, a rapid rise in checkout failures may need a page even if CPU and memory remain normal.

## 4. How the Three Concepts Work Together in a Workflow

Consider a checkout service with a goal of completing transactions successfully within an allowed time.

1. **Monitoring detects the symptom:** metrics show checkout success rate dropping and latency rising compared to expectations.
2. **Alerting determines the response level:** signals are compared against SLIs/SLOs and agreed thresholds. If error budget burn indicates significant user impact, the system pages the checkout owning team.
3. **Observability helps find the root cause:** the on-call engineer checks dashboards by region and version, finds logs with matching trace IDs, and opens traces to pinpoint the slow or failing step.
4. **The on-call team acts:** the responder uses the runbook to inspect dependencies, compare against the latest deployment, execute an approved recovery step, and monitor SLIs until the service stabilizes.
5. **Post-incident improvement:** the team reviews which signals detected the issue early, whether the alert had enough context, whether there were duplicate notifications, and whether the runbook helped shorten resolution time.

In this workflow, monitoring provides signals, alerting determines when a response is required, and observability helps uncover the cause. They complement each other throughout the incident lifecycle.

## 5. Using SLIs and SLOs to Choose Alert Conditions

An alerting strategy should start from user experience and committed service reliability, rather than creating a page for every infrastructure metric.

- **SLI (Service Level Indicator):** a quantitative measurement of an aspect of the service that users care about, such as the proportion of valid requests completing successfully within two seconds.
- **SLO (Service Level Objective):** a target set for an SLI over a time period, such as 99.9% of valid checkout requests succeeding over a 30-day window.
- **Error budget:** the allowed deviation under the SLO. With a 99.9% SLO, the error budget is 0.1% over the evaluation window.

When error rates rise, looking at a single static threshold alone may not convey urgency. **Burn rate** expresses how fast the error budget is being consumed relative to the allowed SLO rate. The higher the burn rate, the faster the budget is depleted. A strategy can use multiple time windows to avoid paging on a brief spike while still detecting severe incidents quickly enough.

Illustrative example: if the checkout SLO is 99.9%, a team might configure an urgent alert when burn rate exceeds 14.4x over both a 5-minute and a 1-hour window. This is a sample configuration choice, not a universal threshold for every service. It must be tuned to the SLO, traffic, desired response time, and actual impact. The short window enables fast reaction; the long window confirms the issue is not merely a transient fluctuation.

Not all risks show up immediately in SLIs. Signals around saturation, queues, expiring certificates, or capacity can help detect danger before users see errors. Choose the alert level based on remaining time to act and the owning team's ability to intervene. If immediate response is not needed, a ticket or dashboard may be more appropriate than a page.

## 6. Signs of an Actionable Alerting Strategy

An alert should have the following characteristics:

- **Tied to clear symptoms or risks:** prioritize user-facing errors and latency, SLIs/SLOs, and signs that a service is about to lose capacity to serve.
- **Reasonable thresholds and windows:** account for both breach magnitude and persistence; validate against traffic volume and normal service behavior.
- **Clear ownership:** consistent `service`, `environment`, `team`, and `severity` labels to route to the right on-call team.
- **Actionable context:** notification content states the symptom, scope, timestamp, dashboard link, and runbook link.
- **Reduced duplicate notifications:** grouping combines events with the same cause; inhibition temporarily suppresses subordinate alerts when a root alert already describes the incident. Ensure this mechanism does not mask an independent impact.
- **Tested end-to-end:** verify trigger conditions, wait times, grouping, inhibition, routing, delivery channels, notification receipt, and runbook instructions.

For example, when one deployment region loses database connectivity, timeout alerts, request error alerts, and queue growth alerts may fire simultaneously. Grouping lets the on-call engineer see them as one related cluster of events. If a database-connectivity-lost alert already identifies the root cause, inhibition can suppress noisy subordinate alerts. However, if another region experiences an independent incident, that signal must still be preserved and routed appropriately.

## 7. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Having dashboards means you already have alerting | Dashboards support observation; rules, recipients, and notification channels are needed to build an alerting flow. |
| Having lots of logs means good observability | Data needs structure, context, and correlation capabilities to answer investigation questions. |
| Any metric crossing a threshold must page | Only page when urgency and required action warrant it; other signals belong on dashboards or tickets. |
| Alerting will automatically find the root cause | Alerts detect conditions requiring attention; responders use telemetry and runbooks to investigate. |
| Reduce alert volume by deleting annoying rules | Fix conditions, grouping, inhibition, content, or routing instead; never accidentally drop independent user-impacting signals. |

## 8. Quick Check Before Operationalizing an Alert

For each new rule, check:

1. Which user symptom or operational risk does this signal represent?
2. Have the trigger condition, evaluation window, and severity been justified?
3. When the rule fires, is a specific person or team accountable?
4. Does the notification have enough context and a runbook to begin handling it?
5. How are related alerts grouped or inhibited, and could any case be masked?
6. Has the entire pipeline been tested from signal generation to on-call receipt and action?

If it is not yet clear who needs to do what when the alert appears, that rule is not ready to page. Add an owner, context, and remediation guidance, or choose a less urgent tracking method.

## Conclusion

Monitoring detects when known conditions deviate from expectations. Observability provides data to infer internal state and find root causes. Alerting turns signals requiring a response into notifications with an owner and next action. When all three are designed alongside SLIs/SLOs, user impact, grouping, inhibition, routing, and runbooks, operations teams can detect incidents promptly while keeping signals clear and useful for on-call responders.
