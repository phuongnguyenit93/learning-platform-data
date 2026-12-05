# Operational Notifications

*Designing alerts and incident notifications for application event flows in Spring Modulith*

A system using application events can keep accepting business requests even while a listener is failing, yet that does not mean the incident can be ignored. Publications can pile up, retries can spike, consumers can slow down, or messages can fall into a dead-letter queue. Without proper operational notifications, the support team only discovers the problem when users report missing data or a business workflow stalls.

**Operational notifications** are context-rich signals sent to the responsible person or system when an event flow moves outside normal operating state. A good notification tells you what is happening, the blast radius, urgency, where to inspect, and the next action. The goal is to help on-call engineers solve the right problem without generating noise from every isolated exception.

## 1. Distinguishing Logs, Metrics, Traces, and Alerts

Observability signals answer different questions. Operational notifications should be generated from measurable, correlatable signals rather than from any arbitrary log line.

| Signal | Answers the Question | Example in Event Flow |
|---|---|---|
| Log | What happened in one specific execution? | Which `eventId` and exception caused `InvoiceProjectionListener` to fail? |
| Metric | How is overall health changing? | Incomplete publication count, retry rate, oldest publication age |
| Trace | Which components did a flow traverse? | From command, publisher, and listener to broker and consumer |
| Alert | Is there a condition requiring human action? | Publications lingering too long and threatening the SLO |
| Incident notification | Who needs to know, at what severity, and what to do next? | On-call receives a backlog-growth alert with runbook and dashboard |

Logs help investigate an individual event; metrics show trends; traces connect processing steps; alerts turn an abnormal condition into action. Do not send notifications for every error log because a single retry can be normal behavior. Likewise, do not rely solely on aggregate metrics if the on-call engineer cannot pinpoint which specific event or listener is causing the issue.

## 2. Identifying What Needs Notification

In Spring Modulith, the Event Publication Registry tracks publications for transactional listeners and helps identify incomplete publications. This is a vital signal source, yet publication status must be placed in the application's operational context.

Signals commonly worth monitoring:

- **Incomplete publications:** count and age of pending publications per listener or externalization target.
- **Listener failures:** error rate, retry count, and recurring exception groups.
- **Processing latency:** elapsed time from when the event occurred or committed until listener completion.
- **Abnormal retries:** an event or group of events failing repeatedly, or rapidly rising attempt counts.
- **Dead-lettering:** messages routed to manual-investigation queues.
- **Consumer lag or queue backlog:** consumers failing to keep pace with event emission.
- **Infrastructure errors:** broker, database, scheduler, or dependent services unavailable.
- **Contract errors:** undecodable payloads, missing schemas, or unsupported event types appearing.

Not every signal should wake up on-call. A single retry succeeding quickly may only need metrics and logs. An incomplete publication exceeding allowed processing time, or a continuously growing backlog, warrants an alert. Tune thresholds to actual SLOs, traffic, and recovery times.

## 3. Setting SLIs and SLOs for Event Processing

Before configuring alerts, define what service levels must be maintained. For event flows, service-level indicators can include:

- **Delivery completion:** percentage of publications completing within the committed time window.
- **Processing latency:** time from event commit until consumer completion.
- **Backlog age:** age of the oldest unprocessed publication or message.
- **Recovery time:** elapsed time from fault detection until the backlog returns to normal.
- **Dead-letter rate:** percentage of messages requiring manual intervention.

For example, a reporting read model may tolerate a delay of a few minutes; a payment-confirmation flow may need a much tighter threshold. Do not share a single threshold across all listeners just because they live in the same application.

An SLO might read: "99.5% of invoice-projection events are processed within 60 seconds over a 30-day window." These numbers are illustrative; product and operations teams must define targets from business requirements. Alerts should fire when error budgets or latency burn too fast rather than on a single exception.

## 4. Severity Classification

Alert severity should reflect impact and urgency to act. A simple hierarchy:

| Level | Meaning | Examples | Response |
|---|---|---|---|
| Critical / P1 | Critical flow halted or serious risk of business data inconsistency | Widespread payment-publication backlog; broker refusing messages with no recovery path | Page on-call immediately, open incident, and post status updates |
| High / P2 | Critical consumer group degraded beyond SLO | Invoice listener failing continuously, backlog rising rapidly | On-call responds within the defined SLA window |
| Warning / P3 | Abnormal signal without clear user impact yet | Slight uptick in retries or one publication slower than usual | Route to ops channel, watch trend, and inspect during business hours |
| Info | Status update or maintenance task | Projection rebuild completed, backlog returned to normal | Record on dashboard or informational channel |

Never escalate every listener error to Critical. If every alert is urgent, on-call responders struggle to spot real incidents. Severity should consider consumer scope, backlog age, SLO, retryability, and business impact.

## 5. Designing Actionable Alert Conditions

Alerts need clear conditions, sustained windows, and recovery thresholds. Examples of rule logic:

- Alert when incomplete publications for a critical listener exceed the processing threshold for consecutive evaluation windows.
- Alert when incomplete publication count rises steadily and completion rate trails publication rate.
- Alert when listener failure rate crosses a threshold over a sufficiently long window, rather than on a single error.
- Alert when consumer lag or queue depth reaches a point where projected processing time cannot catch up before a business deadline.
- Alert immediately when messages enter a critical flow's dead-letter queue.
- Alert when consumer heartbeats or metrics go missing for an extended interval.

Illustrative rule structure (not tied to any specific alerting platform's syntax):

```yaml
alert: CriticalEventPublicationBacklog
scope:
  application: orders
  listener: invoice-projection
condition:
  incomplete_publications: above_expected_limit
  oldest_publication_age: exceeds_processing_slo
for: sustained_window
severity: high
route_to: application-events-oncall
runbook: event-publication-backlog
```

Names like `above_expected_limit`, `exceeds_processing_slo`, and `sustained_window` are descriptive placeholders. When implementing, replace them with concrete expressions, thresholds, and durations for your monitoring system.

Use both absolute thresholds and trends. A 100-event backlog may be normal for a high-volume stream yet severe for a stream emitting only a few events per hour. Event age usually reflects impact better than raw counts alone.

## 6. Attaching the Right Event Context to Notifications

Notifications must help responders scope the problem and trace back to source data. Useful fields include:

- Application name, environment, and emitting module.
- Affected listener or externalization target.
- Event type, `eventId`, aggregate ID, and correlation ID.
- Event occurrence time, latest processing time, and publication age.
- Current status, attempt count, and latest failure reason.
- Count of waiting events and rising/falling trend.
- Links to the corresponding dashboard, logs/traces, and runbook.

Example alert payload:

```text
Severity: HIGH
Service: orders
Consumer: invoice-projection
Event type: OrderCompleted
Event ID: 6d947d20-5b1c-45c6-a6d6-87c7c96d9f12
Condition: oldest incomplete publication exceeded processing SLO
Backlog: 184 publications; trend: increasing
Last error: database connection timeout
Action: inspect the runbook and verify database availability before resubmitting
```

Include a representative event or summary rather than attaching the full payload. Avoid putting tokens, payment info, personal data, or sensitive content into chat, email, or ticketing systems. Use IDs and access-controlled links so responders can open details when needed.

## 7. Preventing Duplicate Notifications and Alert Storms

A single outage can cause thousands of events to fail together. Sending one notification per event floods operational channels and buries critical information. Group and deduplicate by root cause or scope:

- Group by application, listener, exception class, destination, or failing dependency.
- Use a stable fingerprint so alerts from the same root cause update one incident instead of spawning new incidents.
- Apply suppression windows while an incident is open and acknowledged.
- Rate-limit reminder notifications; re-notify only when severity or metrics shift significantly.
- Send a recovery notification once conditions return to normal over a stabilization window.

Alert deduplication must never discard failing events. Logs, metrics, and the publication registry must still preserve full data to investigate every event. Aggregate only the notifications sent to responders; never delete business state or event delivery traces.

## 8. Selecting Notification Channels and Recipients

Delivery channels must fit urgency and organizational workflows:

| Channel | Appropriate When | Notes |
|---|---|---|
| On-call paging | P1/P2 incidents requiring after-hours response | Requires rotation schedules, escalation, and acknowledgement |
| Ops chat | P2/P3 alerts, incident updates, and coordination | Use access-controlled channels; avoid posting secrets |
| Email | Reports and alerts not needing immediate response | Never use email as the sole channel for severe incidents |
| Incident/ticket system | Tracking owners, status, and resolution history | Create tickets with deduplication and link the source alert |
| Dashboard | Watching health and trends | Dashboards do not replace paging when immediate action is needed |

Route by ownership. Failures in the billing module's listener should go to the team owning the billing flow; broker or database outages may require collaboration with the platform team. When multiple teams share responsibility, designate a primary owner and supporting teams so everyone does not assume someone else is handling it.

## 9. Runbooks Must Accompany Alerts

An alert without remediation instructions only tells the responder that the system is broken. Runbooks must provide ordered inspection steps and exit criteria.

For a publication-backlog alert, a runbook might guide responders to:

1. Confirm environment, application, listener, and incident start time.
2. Check the backlog dashboard, oldest publication age, retry rate, and active listener count.
3. Inspect logs/traces for a few representative events to isolate whether the failure lies in the handler, database, broker, or dependent service.
4. Verify the dependency has recovered and the root cause is resolved.
5. Verify the handler is idempotent and check whether prior side effects already occurred.
6. Select an appropriate retry/resubmission scope; start with a small batch if possible.
7. Watch publications complete, backlog drop, and read models or business outcomes converge.
8. Record root cause, actions taken, recovery time, and post-incident improvements.

Do not instruct responders to delete publications, purge queues, or reset offsets as step one. Those actions can destroy audit trails or create duplicates. Runbooks must explain preconditions, permissions, and impact before executing risky actions.

## 10. Integrating Notifications with Spring Modulith

Spring Modulith provides the Event Publication Registry to track publications for transactional listeners and externalization targets. Applications can use incomplete-publication data to build metrics, dashboards, and alerts. Exact retrieval depends on the persistence implementation and Spring Modulith version; do not assume every version exposes a fixed built-in metric name.

With `@ApplicationModuleListener`, exceptions can leave publications incomplete under transaction and registry mechanics. Monitoring should observe publication state, age, and trends rather than merely counting exceptions in logs. When resubmitting, follow a controlled workflow after dependencies and handlers are ready.

Do not dispatch operational notifications through the exact failing listener without an independent delivery path. If every alert must pass through the same broken broker or database, notifications may fail alongside the outage. Critical alerting channels should have transport and monitoring independent enough to report when the primary event pipeline stops working.

If the application emits internal operational events to aggregate alerts, prevent feedback loops: failures in an alert handler must not continuously emit new alerts of the same kind. Use suppression, dead-lettering, or a separate fallback channel for the notification component itself.

## 11. Distinguishing Operational Notifications from Business Notifications

Operational notifications target people responsible for keeping the system healthy. Business notifications target end users or business systems to inform them of transaction status. Both have different requirements:

| Criterion | Operational Notification | Business Notification |
|---|---|---|
| Recipients | On-call, SRE, module-owning team | End users, business staff, integrating systems |
| Content | Root cause, severity, scope, runbook | Order status, payment status, or workflow progress |
| Frequency | Per incident and impact level | Per event or recipient preferences |
| Guarantees | Reaches the right responder within SLA response time | Follows product notification delivery policy |
| Channels | Paging, ops chat, ticketing | Email, push, SMS, or application UI |

Never send stack traces, table names, or infrastructure details to end users. Conversely, never use a business notification like "order completed" as a substitute for alerting when a listener or broker is failing.

## 12. Testing Notification Rules

Tests should verify trigger conditions, content, routing, and recovery behavior:

1. **Backlog threshold:** alerts fire only when publication count/age crosses thresholds for the configured sustained window.
2. **Isolated failure:** a single successful retry does not trigger severe paging if no SLO is breached.
3. **Backlog growth:** alerts detect consumers falling behind producers even when instantaneous error counts are low.
4. **Dead-lettering:** DLQ messages trigger alerts to the right owner with a runbook.
5. **Deduplication:** multiple events from the same root cause merge into one incident with updated metrics.
6. **Escalation:** unacknowledged alerts escalate to the next responder or team per on-call schedule.
7. **Recovery notification:** once backlog returns to normal, the incident updates or closes under stabilization conditions.
8. **Independent alert channel:** verify alerts still reach responders when the primary broker is down.
9. **Security:** alert payloads contain no sensitive payloads or secrets.
10. **Runbook:** links and instructions in alerts point to the right remediation workflow.

Test alert rules with simulated data or in staging environments. Do not inject fake errors into production just to test paging channels without an approved game-day procedure.

## 13. Incident Handling and Closing Alerts

Upon receiving an alert, the responder must acknowledge ownership, assess blast radius, and determine the next investigation step. Throughout handling, update the incident at key milestones: detection, root-cause identification, mitigation, recovery, and data verification.

After fixing the root cause, do not close the incident the instant metrics dip for one interval. Wait for the backlog to stabilize, publications to keep completing, consumer lag to return to normal, and read-model data to be verified. If resubmission or replay was required, record the scope and outcome to support reconciliation.

After the incident, review whether the alert fired early enough, reached the right people, caused noise, or lacked context. Tune thresholds, dashboards, and runbooks using real data. The goal is to reduce time to detect and recover while keeping actionable alerts at a sustainable volume.

## 14. Key Takeaways

- Logs, metrics, and traces provide evidence; alerts turn abnormal conditions into operational action.
- Monitor incomplete publications, backlog age, retries, listener failures, consumer lag, and dead-letters.
- Set SLIs/SLOs and severities by business impact; do not page on every isolated exception.
- Notifications need an owner, event/listener context, trend, runbook, and next action.
- Deduplicate and group alerts to prevent alert storms while keeping per-event traces intact.
- Critical alert channels need a transport path independent of an event pipeline that may be failing.
- Distinguish operational notifications from business notifications; test routing, escalation, recovery, and security.

When alerts are built from trustworthy signals, routed to the right owners, and paired with actionable runbooks, operations teams can spot stuck publications, failing listeners, or lagging consumers early. Combining the Event Publication Registry, metrics, logs, and traces helps Spring Modulith systems maintain reliable event delivery and controlled recovery.
