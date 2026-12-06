# Distinguishing Events, Alert Conditions, Notifications, and Incidents

In service operations, a deployment, a process restart, a failed HTTP request, and a payment outage can all show up in observational data. However, they are not the same category of concept, and not everything recorded needs to wake up the on-call team.

Within **DEVOPS_ALERTING_STRATEGY**, the goal is to design actionable operational alerts based on service health signals, SLOs, and user impact. To achieve that, we first need to distinguish four concepts:

- **Event:** something that happened and was recorded by the system.
- **Alert condition:** a rule defining when a signal requires attention or handling.
- **Notification:** a message sent to a person or receiving system so they are aware and can act.
- **Incident:** a situation requiring a coordinated process to contain and restore service or reduce user impact.

Monitoring systems may use slightly different terms or states. Regardless of naming differences, separating these four layers helps operations teams know what they are observing, which rule fired, who was notified, and when to coordinate an incident response.

## 1. Quick Overview of the Differences

| Concept | Nature | Question to answer | Example |
|---|---|---|---|
| Event | A fact occurring at a point in time | What just happened? | A pod restarted; a deployment completed; a request returned HTTP 500 |
| Alert condition | A rule evaluating signals against criteria and a time window | When is a signal concerning enough to need attention? | HTTP 5xx rate exceeded 2% continuously for 5 minutes |
| Notification | A message routed to a recipient | Who needs to know, what do they need to know, and via which channel? | Page sent to the on-call engineer on the payments team |
| Incident | A situation managed through coordinated action | What impact needs to be contained and who is responsible for resolving it? | Many customers cannot complete checkout; on-call must coordinate recovery |

A triggered alert condition can create an active alert (alert instance). That alert can generate notifications. The recipient verifies the situation and decides whether to open or join an incident. This is a common flow, though not a strict one-to-one mapping: an event might not trigger an alert, an alert might not become an incident, and an incident might be discovered from customer reports before any automated alert fires.

## 2. Event: A Record of What Happened

An event is a record describing something that occurred at a point in time. Events typically carry a timestamp, source, related object, and attributes for traceability. Examples:

- A new version was deployed to the checkout service.
- A container stopped or a pod restarted.
- An API request returned an HTTP 500 status code.
- A TLS certificate is nearing expiration.
- A service health check failed.

Events can be normal, abnormal, or warrant investigation. The mere presence of an event does not prove the service is having an incident. One pod restarting during a rollout may be expected behavior; hundreds of pods restarting continuously may signal instability. Context, frequency, blast radius, and correlation with other signals determine how noteworthy it is.

Not all observational data is strictly an event. A metric sample such as CPU at 72% at 10:05 is a time-series measurement. A log entry recording a failed request or a deployment event is a record of something that happened. In practice, teams may use the word "event" broadly across data types; when designing rules, explicitly specify whether the signal source is a metric, log, trace, or business event.

Events are useful when answering questions such as: what change just occurred, when did errors start, which component was affected, and what happened right before service quality degraded?

## 3. Alert Condition: The Rule Turning Signals into States Requiring Attention

An alert condition is logic evaluated over one or more signals. It determines when to create an alert, change an alert's state, or require operator review. A good condition must describe an operationally meaningful situation with a responsible person or system to receive it.

A condition usually needs to specify:

1. **Signal:** which metric, log, trace, event, or health check is used.
2. **Scope:** which service, endpoint, deployment region, or user group is evaluated.
3. **Threshold and comparison:** what value is considered out of bounds, below acceptable levels, or matching an abnormal pattern.
4. **Timeframe:** which evaluation window is used and how long the condition must persist before firing.
5. **Data conditions:** whether minimum traffic is required or how missing data is handled.
6. **Handling context:** owning team, severity, routing labels, and runbook link.

For example, a condition might fire when the checkout HTTP 5xx request rate exceeds 2% over a 5-minute window with sufficient traffic for a reliable measurement. The 2% threshold is purely illustrative; actual thresholds must be based on normal service behavior, SLO targets, impact, and the time on-call needs to respond.

### Single Thresholds vs. Signals Tied to SLOs

A threshold like CPU above 90% can help detect resource pressure, but it does not necessarily reflect user experience. Briefly high CPU may not affect requests; conversely, a failure in a payment dependency can break transactions even while CPU stays low.

For services with SLOs, you can evaluate the error budget burn rate. Burn rate compares the observed error rate to the error rate allowed by the SLO. If a service has a 99.9% SLO, the corresponding error budget is 0.1%. An actual error rate of 1.44% represents an error budget burn rate 14.4 times the allowed rate. This is a stronger signal of SLO breach risk than a resource threshold not directly tied to user experience.

Combine appropriate time windows to catch both rapid and sustained degradations. Short windows enable early response; long windows confirm the trend and reduce alerts from transient fluctuations. The choice of windows and thresholds must consider traffic volume, detection latency, remediation latency, and remaining error budget.

### From Condition to Alert State

As the system evaluates conditions, it typically maintains a state per alert. State names vary by platform, but a common lifecycle includes:

- **Inactive:** the condition is not met.
- **Pending:** the condition is true, but has not persisted for the configured duration.
- **Firing:** the condition is fully met and the alert requires handling.
- **Resolved:** the signal has returned to normal according to recovery rules.

The firing state means the rule detected the defined condition. It does not by itself prove that users are impacted or that an incident has been declared. On-call still needs to verify evidence, blast radius, and related signals.

## 4. Notification: Getting Information to the Right Person at the Right Time

A notification is a message generated from an alert or operational event and sent to a destination. Destinations can be paging systems, ops chat, email, ticketing tools, or incident management platforms. A good notification helps the recipient quickly understand what is happening and what first step to take.

Notifications should carry enough context for action:

- Affected service name and component.
- Observed symptom, current value, and relevant threshold.
- Start time, duration, and known blast radius.
- Priority or severity per organizational convention.
- Responsible team and targeted responder or on-call schedule.
- Links to dashboards, evidence queries, and the appropriate runbook.

Routing rules decide who receives notifications. Grouping combines alerts sharing the same cause or scope into one group to avoid sending many nearly identical messages. Inhibition temporarily suppresses subordinate or lower-severity alerts from generating extra notifications when a root-cause alert is already firing. Deduplication identifies duplicate messages. These mechanisms reduce noise, but must be configured carefully so they do not hide meaningful independent signals.

A sent notification does not mean the recipient has read, acknowledged, or fixed the problem. Distinguish between successful delivery, acknowledgement, remediation action, and recovery state. For alerts requiring urgent response, escalation policies must define the next step if on-call does not acknowledge within the specified timeout.

## 5. Incident: A Situation Requiring Coordination to Contain Impact

An incident is a situation involving service degradation, outage, data loss/exposure, or significant risk to users that requires an organized response. Incident management typically includes:

- Assessing impact, scope, and severity.
- Assigning an incident commander and necessary technical, communications, or support responders.
- Recording timelines, evidence, decisions, and actions taken.
- Choosing mitigation or recovery measures, such as rolling back, shifting traffic, or isolating a failing component.
- Updating stakeholders on an appropriate cadence.
- Confirming the service is stable, closing the incident, and conducting a post-incident review when needed.

An incident is defined by impact and the need for coordination, not merely by having a firing alert. A high-CPU alert might only need an engineer to review during business hours if there is no user impact. A widespread payment failure might require opening an incident even before automated alerts fire, such as when support receives multiple customer reports.

Organizations may automatically create incident records from certain critical alerts. In that case, the alert acts as the trigger for the workflow; the incident record still needs verification, triage, and coordination per response policy. One incident can also involve multiple alerts, multiple events, and multiple dependent services.

## 6. Typical Operational Flow

The diagram below illustrates how these concepts usually connect. Real-world flows may include additional manual detection sources or automated incident creation mechanisms.

~~~mermaid
flowchart TD
    A["Events and observability data"] --> B["Evaluate alert condition"]
    B -->|Not met| C["Continue monitoring"]
    C --> B
    B -->|Met| D["Alert transitions to firing"]
    D --> E["Grouping, inhibition, and routing"]
    E --> F["Send notification to on-call team"]
    F --> G["Verify signal and impact"]
    G -->|No incident coordination needed| H["Monitor, handle via runbook, or close alert"]
    G -->|Coordinated response needed| I["Declare or join incident"]
    I --> J["Coordinate, mitigate, and recover"]
    J --> K["Confirm stability and close incident"]
    K --> L["Review lessons learned, update rules and runbooks"]
    L --> B
~~~

At every step, retain enough information for traceability: which signal triggered the rule, how the rule evaluated it, where the notification was sent, who acknowledged it, what evidence justified opening an incident, and when service recovery was confirmed.

## 7. End-to-End Example: Rising Errors on the Checkout Service

Suppose the checkout service handles payment transactions. Within a few minutes, the system records the following facts:

1. A new deployment finishes.
2. Several checkout pods restart.
3. The HTTP 5xx request rate rises to 3% over 7 minutes.
4. The successful payment transaction rate drops noticeably.

These can be classified as follows:

| Layer | Interpretation in this scenario |
|---|---|
| Event | Deployment completed; pods restarted; specific requests returned HTTP 5xx |
| Signal | HTTP 5xx rate, payment success rate, request traffic, and pod status |
| Alert condition | Rule detecting 5xx rate exceeding threshold for the specified duration with sufficient traffic |
| Alert | An alert instance with configured name and labels such as service checkout, team payments, and priority transitions to firing |
| Notification | Message with 5xx metrics, start time, dashboard, and runbook sent to the payments team's on-call schedule |
| Incident | After confirming many customers cannot pay, the team declares an incident, assigns a coordinator and engineers, and evaluates rolling back the deployment |

This example shows that a deployment event may be a clue about the root cause, but is not itself an incident. The alert condition turns the error trend into a signal requiring attention. The notification brings the signal to the responsible person. When evidence shows real impact requiring coordination, the operations team declares an incident.

If only one pod restarted during deployment while error and payment rates stayed normal, the team might simply monitor or log the event. If error rates rose while traffic was very low, the rule should avoid jumping to conclusions from a tiny sample. If customers already reported widespread failures before metrics updated, the team can still open an incident based on that evidence.

## 8. How to Triage When Receiving a Signal

When seeing a log line, an unusual chart, or a message from a monitoring system, ask yourself in order:

1. **What fact is this?** Which event, measurement, or trace appeared?
2. **Was any rule satisfied?** Which signal, threshold, and time window does the alert condition use?
3. **What state is the alert in?** Pending, firing, or resolved according to the platform?
4. **Where did the notification go?** Did it reach the right on-call team, has it been acknowledged, is escalation needed?
5. **Is there impact requiring coordination?** To what extent are users, transactions, data, or SLO commitments affected?

These questions prevent three common mistakes:

- **Treating every event as an alert:** this increases noise and makes it harder for on-call to spot important signals.
- **Treating every alert as an incident:** an alert is a rule output; verify impact and coordination needs before classifying an incident per policy.
- **Treating sending a notification as resolved:** sent, acknowledged, mitigated, and recovered are distinct states.

Another misconception is assuming that no alerts means the service is definitely healthy. Conditions may lack coverage, telemetry data may be interrupted, or rules may be misconfigured. Therefore, test the alerting pipeline from signal source to recipient and verify detection capability using appropriate simulated scenarios.

## 9. Principles When Designing Alerts

When moving from observation to alerting, ensure every rule answers these operational questions:

- **Is it meaningful to users or SLOs?** Prioritize signals reflecting errors, latency, task completion, and error budget consumption. Resource signals should be tied to service risk whenever possible.
- **Is it robust enough?** Choose thresholds, windows, pending durations, and traffic conditions to filter short-term fluctuations and tiny-sample alerts.
- **Does it have an owner?** Attach clear service, owning team, priority, and routing policies.
- **Can the recipient take action?** Notification content must contain symptoms, evidence, and a runbook to begin investigation.
- **Is noise controlled?** Use grouping, deduplication, and inhibition to cut duplicate messages while verifying critical independent alerts are still sent.
- **Is it testable end-to-end?** Create test cases to verify state transitions, delivery to the right destination, acknowledgement, and escalation work as expected.

For every alert that wakes up on-call, explicitly document the expected action. If the recipient cannot tell what needs to be done, does not know which team owns it, or lacks evidence to start investigating, revisit that condition before enabling paging.

## 10. Self-Check Exercise

A system records three things: (a) the search service received a new deployment; (b) search error rate exceeded 4% for 10 minutes and the rule transitioned to firing; (c) the pager sent a notification to the search team. After verifying, the team finds users cannot search for products and opens a shared response record.

**Question:** Which is an event, which is an alert condition or alert state, which is a notification, and which is an incident?

**Answer:**

- Deploying the new version is an event.
- The rule "error rate exceeds 4% for 10 minutes" is the alert condition; the firing state is the evaluation result at that point in time.
- The pager sending the message to the search team is a notification.
- Users being unable to search for products and the team needing coordinated response is managed as an incident.

Try varying the scenario: if the deployment finishes with no errors, only an event is recorded. If the rule fires but verification finds no meaningful impact, the alert still needs handling per policy but may not require opening an incident. If users report widespread errors before the rule fires, the team can still declare an incident and use those reports as an investigation signal.

## Key Takeaway

Events tell you what happened; alert conditions determine when a signal needs attention; notifications deliver information to responsible people; incidents organize coordinated work to contain impact and restore service. Keeping clear boundaries among these four layers lets operations teams build low-noise, accurately routed alerts that respond to real user impact.
