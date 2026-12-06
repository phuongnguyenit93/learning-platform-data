# Distinguishing Notification Grouping, Deduplication, and Event Correlation

An incident can generate dozens of alerts: multiple replicas failing together, multiple metrics reflecting the same symptom, or the same alert being resent while still firing. If every alert creates a separate notification, the on-call team has to read many repetitive messages and struggles to identify the primary situation that needs attention. However, grouping everything into a single notification can obscure the scope or mix unrelated incidents.

Three mechanisms are often mentioned together, yet they solve three different problems:

- **Grouping:** combining multiple related alert instances into a single notification so the recipient gets an aggregated view.
- **Deduplication:** identifying repeated notifications of the same state or the same group that has already been sent, to avoid unnecessary resends.
- **Event correlation:** linking different alerts, logs, traces, or events because they may belong to the same incident, share a time relationship, or have a causal relationship.

Grouping changes how multiple alerts are presented and sent; deduplication controls repeated sending; correlation helps understand how multiple signals tell the story of one incident. Using each mechanism properly reduces noise while preserving the evidence needed for investigation.

After this lesson, you will be able to:

- Distinguish between alert instance, notification group, notification, and incident.
- Choose appropriate labels to build a grouping key in Alertmanager.
- Tune `group_wait`, `group_interval`, and `repeat_interval` according to required behavior.
- Explain deduplication in the notification delivery pipeline and the limits of duplicate delivery handling.
- Design correlation keys and correlation windows for multiple signals.
- Distinguish grouping, deduplication, correlation, and inhibition.
- Test scenarios involving simultaneous alerts, delayed alerts, retries, and independent incidents.

## 1. Four Concepts to Distinguish

Before configuring, separate four concepts:

| Object | Meaning | Example |
|---|---|---|
| Alert instance | An alert state identified by alertname and a set of labels. | CheckoutHigh5xx in service checkout, cluster prod-a. |
| Notification group | A set of alert instances sharing the same grouping key under a route. | Multiple checkout replicas failing in the same cluster. |
| Notification | A single delivery of a group's content to a receiver. | Initial paging message, group update, or repeat reminder. |
| Incident | An operational situation requiring investigation, coordination, or recovery. | Payment provider disruption causing checkout timeouts and rising queue backlog. |

One incident can produce multiple alert instances and multiple notification groups. A single notification group can also contain alerts from multiple replicas. You should not assume one alert equals one incident or one notification equals one alert.

~~~mermaid
flowchart TD
    A["Multiple alert instances"] --> B["Grouping by labels"]
    B --> C["Notification group"]
    C --> D["Dedup and delivery policy"]
    D --> E["Notification to receiver"]
    A --> F["Correlation by time, topology, and context"]
    F --> G["One incident can involve multiple groups"]
    E --> G
~~~

The diagram shows two complementary flows: grouping and dedup control notifications; correlation helps link signals into an incident. An incident management system can perform correlation after receiving notifications, while Alertmanager primarily handles alerts, groups, and delivery.

## 2. Grouping

Grouping combines alert instances that share a chosen set of labels into one notification group. In Alertmanager, this set of labels is declared using `group_by` on a route.

For example, checkout has 8 replicas. When multiple pods simultaneously fire `CheckoutHighMemory`, the on-call engineer may want to receive one notification per service and cluster rather than 8 separate notifications.

~~~yaml
route:
  receiver: platform-oncall
  group_by: ['alertname', 'service', 'cluster']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

If alerts share the same `alertname`, `service`, and `cluster`, they belong to the same group on this route even if their `pod` or `instance` labels differ. The alerts remain distinct alert instances; the notification group simply bundles them when sending.

### Choosing Grouping Labels

A good grouping key reflects the boundary within which the recipient needs to handle alerts together.

| Label | When to include in group_by | When it can be omitted from group_by |
|---|---|---|
| alertname | When different symptom types need separate notifications. | When you want to group multiple alert types of the same service into one summary notification, and the receiver clearly displays each alert. |
| service | When each team handles alerts by service. | When one receiver owns a group of services and wants broader grouping. |
| cluster / region | When incidents need to be distinguished per deployment region. | When the action and response scope are identical across all clusters. |
| severity | When pages and tickets must be notified separately. | When the receiver needs a group with multiple severities and the template clearly shows each level. |
| pod / instance | When the recipient needs a separate notification for each replica. | When the goal is to group replicas of the same service or cluster. |

There is no single `group_by` list that fits every organization. Base it on ownership, incident boundaries, receivers, and how the on-call team wants to view notifications.

### Too Broad vs. Too Narrow Grouping

**Too broad:** if `group_by` only contains `cluster`, database, checkout, and queue alerts in the same cluster can be grouped together. The on-call engineer has to read a single notification containing unrelated types of issues.

**Too narrow:** if `group_by` includes `alertname`, `service`, `cluster`, `pod`, `container`, and `instance`, each replica can create its own group. Grouping no longer reduces notifications as the system scales.

Choose just enough labels so that alerts in a group can be handled together as a unit. Dimensions needed to understand scope or routing can still be kept in alert labels even if not all of them are placed in `group_by`.

### Meaning of Timing Parameters

| Parameter | Role | Considerations |
|---|---|---|
| group_wait | Wait before the first notification of a new group. | Wait long enough for related alerts to have a chance to arrive and be grouped, without excessively delaying critical pages. |
| group_interval | Wait before sending an update for an already-notified group. | Avoid sending continuous updates when a group changes multiple times in a short period. |
| repeat_interval | Duration before repeating a notification for a group that is still firing. | Remind often enough so unresolved incidents are not forgotten, without creating overly frequent duplicate notifications. |

For example, with a `group_wait` of 30 seconds, alerts belonging to the same group that arrive within the initial wait window can appear together in the first notification. An alert arriving later can be included in the next group update according to `group_interval`.

`repeat_interval` is not an alert expiration time. An alert remains firing until the rule condition is no longer true and the state is updated. `repeat_interval` only controls when to resend a notification for an active group.

## 3. Deduplication

Deduplication identifies repeated deliveries of the same alert state or notification group. The goal is to avoid sending the same content repeatedly when there is no significant change.

In the Alertmanager pipeline, deduplication is tied to the group and the recorded notification state. When a group has not changed and it is not yet time for a repeat, the system may skip resending the notification. When a new alert is added, an alert resolves, or the group state changes, an updated notification can be sent according to policy.

### Notification Lifecycle Example

Suppose `CheckoutHigh5xx` is firing on service `checkout`:

1. Alertmanager creates a group and sends the first notification after `group_wait`.
2. The alert continues firing, but the group does not change; there is no need to immediately resend the same content.
3. Another alert instance in the same group appears; an updated notification can be sent after `group_interval`.
4. The group remains firing for a long time; a notification is repeated according to `repeat_interval`.
5. The alert resolves; a resolved status update notification can be sent according to receiver configuration.

This is the general behavior; exact timing also depends on the route, group state, notification log, receiver, and Alertmanager version.

### Deduplication Does Not Delete Alerts

Deduplication does not remove alert instances from Prometheus or Alertmanager. It controls notification delivery. Operators can still view firing alerts and their states in the system.

Deduplication also does not merge two alerts with different labels into one alert identity. If two pods generate two alert instances with the same grouping key, they can be grouped together; once the same group has been sent, dedup controls subsequent deliveries.

### Notification Delivery Can Still Repeat

You should not assume every webhook or external integration receives notifications exactly once. Network errors, timeouts, or a receiver succeeding while its response is lost can cause the sender to retry and the receiver to see the same notification multiple times.

If a webhook creates side effects such as opening a ticket or triggering a workflow, the receiver should support idempotency:

- Use a suitable reconciliation key such as notification ID, group key, or fingerprint combined with state.
- Store the processing state of the key for the required duration.
- If the same event is received again, return the processed result instead of creating the side effect again.
- Do not use the current timestamp as the key because each retry may carry a different timestamp.

Alertmanager dedup in the notification pipeline does not replace idempotency at the receiver. Both layers must work together if integrations can be retried.

## 4. Event Correlation

Correlation links different events or alerts because they may belong to the same operational situation. It helps answer: which signals likely originate from one cause, affect the same user journey, or should be investigated within a single incident?

For example, a payment provider outage can generate:

- `PaymentProviderTimeout` increases.
- `CheckoutHigh5xx` increases.
- `CheckoutLatencyHigh` firing.
- `QueueAgeHigh` appears afterward.
- Timely payment completion rate drops.

These are different alerts that may belong to multiple groups and multiple owning teams. Correlation can link them into a single `payment-provider degradation` incident to coordinate joint investigation.

### Signals Used for Correlation

- **Time:** events occurring within a close time window.
- **Topology/dependency:** services with dependency relationships in the same flow.
- **Scope:** same region, cluster, tenant tier, or business flow.
- **Correlation context:** trace ID, incident ID, deployment ID, or controlled reference identifiers.
- **Causality:** one event can explain another along a known dependency chain.
- **Historical patterns:** signals that commonly co-occur in a known type of past incident.

Temporal proximity is suggestive evidence, not sufficient to prove causality. A traffic spike can push CPU, latency, and queue depth up together without necessarily being the same bug. Combine time with topology, scope, and impact signals.

### Correlation Keys and Correlation Windows

A correlation key can be a standardized set of attributes such as `service`, `region`, `dependency`, and an incident/change identifier. For example:

~~~text
service=checkout
region=ap-southeast-1
dependency=payment-provider
change_id=deploy-2026-12-01-042
~~~

A correlation key should be stable within the scope being linked and contain no personal data or secrets. Do not use `request_id` or `user_id` as metric labels to build correlation. If you need to link a specific trace or transaction, use trace context or reference IDs in access-controlled log/trace systems.

The correlation window determines how far apart events can occur and still be considered related. A window that is too short misses delayed cascading failures; one that is too long can merge independent incidents. Choose it based on propagation time in the dependency graph and telemetry latency.

## 5. Comparing the Three Mechanisms in One Example

Suppose `checkout` runs across two clusters, each with multiple pods. A wave of payment provider errors causes several pods to time out, increasing 5xx rates and queue age.

| Mechanism | Input | Output | Question Solved |
|---|---|---|---|
| Grouping | Multiple alert instances sharing alertname, service, and cluster. | One notification group per appropriate cluster scope. | Can related alerts be presented in fewer notifications? |
| Deduplication | Repeated notification for a group already sent and not yet due for repeat. | Skip duplicate send or only send when the group changes/is due. | Do we need to resend the same content right now? |
| Correlation | Payment timeout, 5xx, latency, and queue age with the same dependency, time, and region. | Link multiple alerts/groups into one incident with shared context. | Which different signals might belong to the same outage? |

Grouping does not prove alerts share the same root cause. Deduplication does not identify a common cause. Correlation does not necessarily merge notifications or suppress notification delivery. A system can use all three simultaneously.

## 6. Distinguishing from Inhibition and Silence

Two other mechanisms are often confused with grouping and dedup:

| Mechanism | Behavior | Example |
|---|---|---|
| Inhibition | Suppresses notifications for a target alert when a source alert has a matching state and matching `equal` labels. | When `CheckoutUnavailable` page is firing, inhibit detailed tickets in the same cluster. |
| Silence | Temporarily mutes notifications matching a matcher for a defined time range. | Pause alerts for a cluster during an approved maintenance window. |

Inhibition is based on relationships between active alerts; silence is based on matchers and an expiration time created by an operator. Both control notifications, but neither is equivalent to deduplication. Do not use inhibition or silence to hide an alert just because its notification was already grouped.

## 7. Practical Grouping Configuration in Alertmanager

An illustrative configuration:

~~~yaml
route:
  receiver: default
  group_by: ['alertname', 'service', 'cluster']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: checkout-oncall
      matchers:
        - team="checkout"
        - severity="page"
    - receiver: checkout-ticket
      matchers:
        - team="checkout"
        - severity="ticket"
~~~

The `default`, `checkout-oncall`, and `checkout-ticket` receivers must be declared in the full configuration. Matcher syntax and options should be verified against the deployed Alertmanager version.

With this configuration:

- Alerts with the same `alertname`, `service`, and `cluster` can enter the same group on the matching route.
- `page` and `ticket` alerts go to different receivers based on labels.
- A group is first sent after `group_wait`.
- Group updates are throttled by `group_interval`.
- A group still firing is repeated according to `repeat_interval`.

Note that child routes can inherit or override settings from the parent route. If a child route sets a different `group_by` or different timings, grouping behavior may differ. Inspect the complete route tree rather than reading a single YAML snippet.

### When Disabling Aggregation

In Alertmanager, `group_by` with the special label `'...'` is used to disable aggregation, causing each alert to be sent in its own group. This can be appropriate when each alert must be handled independently, but it can sharply increase notification volume when many replicas fail together.

Do not use `group_by: ['...']` solely to "keep full details." You can keep detailed labels inside alerts and templates while still grouping by service/cluster to control notification volume.

## 8. Designing Correlation for Incidents

Correlation is typically performed in an incident management system, event processor, or integration layer downstream of Alertmanager. Clearly define which signals can be linked and what evidence is required.

A basic workflow:

1. **Normalize events:** convert alerts into events with name, timestamp, service, severity, region/cluster, and source.
2. **Scope the candidates:** only consider events sharing the same service, dependency, or relevant impact zone.
3. **Apply time windows:** look for events occurring within a meaningful interval given system latency.
4. **Check topology:** identify components with dependency relationships in the request flow.
5. **Score confidence:** distinguish strong correlation, suggestive correlation, and mere temporal coincidence.
6. **Link to incident:** attach alerts/groups to a common incident when evidence is sufficient.
7. **Preserve source details:** keep references to individual alerts and timelines so investigators can inspect raw evidence.
8. **Update with new evidence:** split an incident if independent failures are discovered, or adjust links if the initial hypothesis was wrong.

### Timeline Example

| Relative Time | Event | Interpretation |
|---|---|---|
| T+0 | `PaymentProviderTimeout` increases in region A. | First signal at the dependency. |
| T+2 min | `CheckoutHigh5xx` firing in region A. | Symptom propagates to user requests. |
| T+4 min | `CheckoutLatencyHigh` firing. | Latency increases in the same scope. |
| T+7 min | `QueueOldestAgeHigh` firing. | Asynchronous tasks backing up. |
| T+9 min | Synthetic payment flow fails. | Independent evidence of user journey impact. |

Correlation can create a single incident "Payment provider degradation - region A" and link all five signals. Alerts retain their individual states, labels, and histories; the incident serves as the shared coordination layer.

## 9. Choosing Different Grouping Keys and Correlation Keys

A grouping key optimizes how notifications are sent. A correlation key optimizes linking events into an incident. The two keys may share some fields, but they do not need to be identical.

| Criterion | Grouping key | Correlation key |
|---|---|---|
| Goal | Reduce notification count and present related alerts together. | Link events that likely belong to the same incident. |
| Scope | Alert labels per route. | Alerts, events, logs, traces, topology, and change context. |
| Typical components | alertname, service, cluster, severity. | service, dependency, region, time, deployment/change ID. |
| Timing | group_wait, group_interval, repeat_interval. | Correlation window and event relationship logic. |
| Output | Notification group. | Incident or related event cluster. |
| Risk when too broad | Notification contains unrelated alerts. | Incident mistakenly merges multiple independent outages. |

Do not put high-cardinality correlation keys into labels just for convenient joining if doing so causes cardinality explosion. Context can be kept in event payloads or dedicated trace/incident systems.

## 10. Testing Grouping, Dedup, and Correlation

Testing must prove that the three mechanisms operate distinctly and do not drop necessary alerts.

| Scenario | Expected Result |
|---|---|
| 10 pods fire the same alert in the same cluster | Grouping produces notifications matching `group_by`, not 10 separate messages if one group is intended. |
| New alert in the same group arrives after initial notification | An update notification is sent according to `group_interval`. |
| Group unchanged and `repeat_interval` not reached | Do not resend the same notification just because the rule continues firing. |
| Group still firing when `repeat_interval` is reached | Notification is repeated according to policy. |
| One alert resolves | Group updates its state; do not keep presenting that alert as firing. |
| Two alerts from different services in the same cluster | Not grouped together if `service` is in `group_by`. |
| Payment timeout and checkout 5xx occur close together in the same region | Correlation can link them if topology and scope support a shared hypothesis. |
| Two independent incidents occur at the same time | Do not merge based solely on timestamp; keep two incidents without reliable relational evidence. |
| Webhook receiver times out after processing | Retry does not create duplicate side effects if the receiver supports idempotency. |
| Source page alert firing | Inhibition only suppresses targets within the same scope matching `equal` labels. |

### Verification Procedure

1. Generate a set of synthetic alerts with varying `pod`, `service`, and `cluster` labels.
2. Observe notification groups and confirm the actual grouping keys.
3. Resend the same group state to verify dedup and the notification log.
4. Add an alert to the group, resolve one alert, and observe the update notification.
5. Wait for or simulate reaching `repeat_interval` to verify repeat reminders.
6. Emit different events sharing a dependency/time window to verify correlation.
7. Emit independent events within the same time window to verify against false correlation.
8. Test receiver retries and verify idempotency.
9. Verify that inhibition and silences do not mask independent alerts.

Use staging or a test receiver for notification delivery tests. Record group keys, labels, notification timestamps, receivers, and correlation decisions so you can explain why two alerts were grouped, deduped, or linked into the same incident.

## 11. Quality Evaluation Metrics

Track noise-reduction effectiveness by operational outcomes, not only by how many notifications were eliminated:

- **Notifications per incident:** average number of notifications associated with one incident.
- **Duplicate delivery rate:** rate of duplicate deliveries to receivers.
- **Group size:** number of alert instances per notification group.
- **Unrelated alerts per group:** number of alerts without a shared handling goal grouped together.
- **Correlation precision:** proportion of linked events that truly belong to the same incident upon post-incident review.
- **Correlation recall:** proportion of related events correctly linked by the system.
- **Missed correlation:** alerts from the same incident left disconnected, slowing down investigation.
- **Time to detect / acknowledge / mitigate:** time to detect, acknowledge, and mitigate impact.
- **Suppressed important alerts:** actionable alerts unexpectedly dropped by dedup, inhibition, or silence.

If notification count drops while incident recognition time rises, grouping may be too broad or correlation may be hiding important signals. If many duplicate notifications persist, review `group_by`, `repeat_interval`, receiver retries, and idempotency.

## 12. Common Pitfalls

- Assuming grouping merges alert identities; in reality, it bundles notification groups.
- Using an overly broad `group_by` that puts unrelated incident types into one notification.
- Using an overly narrow `group_by` that unnecessarily keeps `pod`/`instance`, scaling notifications with replica count.
- Setting `group_wait` too long, delaying the first page.
- Setting `group_interval` too short, causing constant update notifications.
- Setting `repeat_interval` too short, causing on-call fatigue, or too long, causing prolonged incidents to be forgotten.
- Treating dedup as an exactly-once delivery guarantee for webhooks.
- Failing to make receivers idempotent so retries create multiple tickets or workflows.
- Correlating strictly by timestamp without evaluating dependency and scope.
- Merging independent incidents just because they share the same service or cluster.
- Confusing inhibition with deduplication and accidentally hiding actionable alerts.
- Failing to retain references to original alerts, losing the ability to investigate the timeline.

## 13. Pre-Deployment Checklist

- [ ] Clearly defined the objective: notification grouping, delivery dedup, or incident correlation.
- [ ] Alert labels are stable and include required `service`, `team`, `severity`, and `cluster`/`region`.
- [ ] `group_by` accurately reflects the receiver's handling boundary.
- [ ] `group_wait`, `group_interval`, and `repeat_interval` align with response time targets.
- [ ] Child routes do not unintentionally override grouping or timing.
- [ ] Individual alert instances remain inspectable even when sent together in one group.
- [ ] Receivers implement idempotency appropriate for retry behavior.
- [ ] Correlation keys contain no secrets or unnecessary personal data.
- [ ] Correlation evaluates time, topology, scope, and evidence rather than timestamps alone.
- [ ] Incidents retain links to source alerts/events and timelines.
- [ ] Inhibition and silences have clear scoping conditions.
- [ ] Tested same-group alerts, late-arriving alerts, resolves, repeats, and receiver retries.
- [ ] Tested simultaneous independent incidents to prevent false correlation.
- [ ] Metrics exist for duplicates, group size, correlation precision, and missed correlation.

## Conclusion

Grouping combines multiple alert instances into a notification group; deduplication controls resending notifications for the same state; event correlation links distinct events into a shared incident picture. Choose `group_by` according to handling boundaries, configure wait and repeat intervals to match on-call requirements, protect receivers against delivery retries, and correlate events based on both time and topology. These three mechanisms must work together without replacing one another; preserving source alerts and correlation evidence helps the on-call team reduce noise while still accurately understanding the incident.
