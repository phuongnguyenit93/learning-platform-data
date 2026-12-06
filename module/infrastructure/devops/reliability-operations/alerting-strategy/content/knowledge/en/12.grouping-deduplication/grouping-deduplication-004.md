# Configuring Repeat Intervals by Urgency Level

An alert firing for several hours does not mean the on-call engineer needs to receive the exact same notification repeatedly at the same frequency. An outage requiring immediate intervention may need a short reminder if unacknowledged; a degradation manageable during business hours only needs infrequent updates; a tracking ticket should not generate new tasks every time Alertmanager resends a notification.

In **DEVOPS_ALERTING_STRATEGY**, repeat intervals must align with urgency, user impact, and how the on-call team handles notifications. In Alertmanager, `repeat_interval` controls the minimum duration between resending notifications for an alert group that remains active. You need to understand it alongside `group_wait` and `group_interval`, while distinguishing repeats from delivery-failure retries and unacknowledged escalations.

## 1. The Three Timing Intervals in Alertmanager

Alertmanager uses three main timing settings to coordinate notification groups:

| Setting | Function | When It Takes Effect |
|---|---|---|
| `group_wait` | Waits after a new group appears before sending the first notification | Gives related alerts time to join the same group and avoids sending multiple immediate messages |
| `group_interval` | Wait period before sending an update notification for an already-notified group | When the group changes, such as a new alert being added or an existing alert being updated/removed |
| `repeat_interval` | Minimum duration before resending a notification for a group still firing with no new changes to report | When a group remains active but a long time has passed without a new notification |

These three intervals handle three distinct tasks. `group_wait` controls the initial send; `group_interval` controls group updates; `repeat_interval` controls repeating while the group persists. Meanwhile, `for` in a Prometheus alert rule defines how long the condition must hold true before the alert transitions to firing; it is not part of the Alertmanager repeat schedule.

For example, a new group appears at 10:00 with `group_wait: 30s`, so the first notification can be sent around 10:00:30. If the group changes afterward, `group_interval: 5m` throttles when the update is sent. If the group remains unchanged and still firing, `repeat_interval: 1h` sets a minimum repeat interval of approximately one hour after the previous notification, depending on Alertmanager's evaluation and processing cycle.

```mermaid
flowchart TD
    A[Alert transitions to firing] --> B[Alertmanager receives alert]
    B --> C{Group already exists?}
    C -- No --> D[Wait group_wait]
    D --> E[First notification]
    C -- Yes --> F{Group changed?}
    F -- Yes --> G[Wait group_interval]
    G --> H[Update notification]
    F -- No --> I{Reached repeat_interval?}
    I -- No --> J[Keep waiting]
    J --> I
    I -- Yes --> K[Repeat notification]
    E --> L{Group still firing?}
    H --> L
    K --> L
    L -- Yes --> F
    L -- No --> M[Resolved notification per config]
```

The diagram depicts the high-level flow. Actual delivery times also depend on processing cycles, notification log state, receivers, silences, and inhibition.

## 2. What Does `repeat_interval` Actually Mean?

`repeat_interval` is the wait time before Alertmanager resends a notification for a group that was already successfully sent and is still firing. It is not a timer starting from when the alert began firing in every case, nor is it an acknowledgment deadline for the on-call engineer.

Key points to remember:

- The repeat interval applies to a **notification group**, not necessarily to each individual alert instance.
- The group must remain active and the previous notification must have been recorded according to the notification log mechanism.
- If the group changes, Alertmanager may send an update notification based on `group_interval` rather than waiting for `repeat_interval`.
- Once alerts resolve, the group stops repeating as a firing group; resolved notifications are handled per receiver config and group state.
- `repeat_interval` does not prove that an on-call engineer received or read the message. It only controls notification resending.

Alertmanager aligns `repeat_interval` to become a multiple of `group_interval`. If `repeat_interval` is smaller than `group_interval`, it is raised to at least `group_interval`. Therefore, configuring `repeat_interval: 7m` with `group_interval: 5m` should not be treated as a guarantee of repeating after exactly 7 minutes. Choose compatible values and verify behavior on the running Alertmanager version.

### Repeat vs. Delivery Failure Retry

If a webhook times out, returns an error, or cannot be reached, Alertmanager may retry sending the notification via the notification pipeline's retry mechanism. That is delivery failure handling, distinct from `repeat_interval`, which repeats a group that is still firing after the previous notification succeeded.

Do not increase `repeat_interval` to fix webhook errors, and do not decrease it to force faster retries. Monitor delivery failure counts, retry durations, HTTP responses, timeouts, TLS, authentication, and receiver health separately.

### Repeat vs. Escalation

A repeat notification resends to the configured receiver/route. Escalation transfers responsibility or notifies another responder when no one acknowledges within a defined timeframe. Alertmanager does not automatically know whether the on-call engineer read or took ownership just because a notification succeeded.

If you need to page the primary on-call engineer and then escalate to the secondary after 5 minutes without acknowledgment, configure escalation in an on-call platform that supports acknowledgments. You can retain `repeat_interval` as a supplemental reminder, but never use it in place of an escalation policy.

## 3. Defining Urgency Before Choosing Repeat Intervals

Urgency indicates how quickly an operator needs to begin responding. It differs from severity: severity describes the magnitude of the consequence, whereas urgency describes how long you can wait before the consequence worsens.

Example urgency scale:

| Urgency | Typical Situation | Action |
|---|---|---|
| `immediate` | Critical user journey is disrupted, errors are spreading, or error budget is burning rapidly | Page immediately, acknowledge, and start mitigation |
| `high` | A significant region or cohort is clearly degraded, risking an early SLO breach | Page the owning team on shift, investigate, and monitor closely |
| `normal` | Bounded degradation, workaround exists, needs investigation but can wait briefly | Create a priority ticket or notify the operations channel |
| `low` | Early trend/risk, no immediate user impact | Backlog ticket or dashboard, do not wake on-call |

Level names and policies must be standardized across the organization. A service may use P1/P2 or SEV1/SEV2; what matters is that routes and recipients share the same interpretation.

## 4. Choosing Repeat Intervals by Urgency

The table below provides illustrative starting points for a service with continuous on-call coverage. Values should be tuned according to target response time, page fatigue levels, how notification providers handle alerts, and on-call policies.

| Urgency | Reference `group_wait` | Reference `group_interval` | Reference `repeat_interval` | Handling |
|---|---:|---:|---:|---|
| `immediate` | 10–15s | 2m | 10–15m | Page immediately; if unacknowledged, escalate separately via on-call policy |
| `high` | 30s | 5m | 30m | Page owning team; moderate repeats and close tracking |
| `normal` | 1–2m | 10–15m | 4–8h | Create/update ticket or notify operations group |
| `low` | 2–5m | 30m | 12–24h | Backlog ticket or periodic report |

High urgency does not automatically mean continuous repeating. If the on-call platform already handles escalation and acknowledgment tracking, Alertmanager repeats may become redundant. Conversely, if a channel lacks acknowledgment tracking, repeat notifications can serve as a reminder, provided frequency is controlled and delivery failures are handled.

For ticket-creating receivers, longer repeat intervals are usually appropriate. The integration should update the open ticket using a stable key instead of creating a new ticket on every repeat. Reminders for unassigned or overdue tickets can be configured, though that logic typically belongs in the work management system.

## 5. Calculating Repeat Intervals Based on Response Time

Do not pick repeat intervals by guesswork. Determine:

1. How long does it take a recipient to see and acknowledge a notification?
2. If unacknowledged, how soon must escalation happen?
3. Does the active responder need reminders while investigating?
4. Do repeated notifications provide new information or merely duplicate the same content?
5. Does the channel enforce rate limits, message coalescing, or automatic retries?
6. How many instances and recipients can a single alert group involve?

For example, if the page acknowledgment target is 5 minutes and escalation to secondary on-call happens at minute 5, a repeat notification after 10 minutes acts as a post-escalation reminder rather than replacing escalation. Repeating every 2 minutes while the on-call engineer is reading the runbook adds noise without speeding up response.

A practical rule: the first notification must arrive fast enough to remain actionable; escalation must rely on acknowledgments; `repeat_interval` should be long enough for the responder to take action and short enough so an unresolved incident is not forgotten.

## 6. Configuring Separate Routes by Urgency

Alert rules should attach a stable `urgency` label based on impact and response time. Alertmanager can then apply different timings across child routes.

Example configuration:

```yaml
route:
  receiver: operations-ticket
  group_by: [alertname, service, environment, urgency]
  group_wait: 2m
  group_interval: 15m
  repeat_interval: 8h
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-immediate
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 10m

    - matchers:
        - urgency="high"
      receiver: oncall-high
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 30m

    - matchers:
        - urgency="normal"
      receiver: operations-ticket
      group_wait: 2m
      group_interval: 15m
      repeat_interval: 8h

    - matchers:
        - urgency="low"
      receiver: backlog-ticket
      group_wait: 5m
      group_interval: 30m
      repeat_interval: 24h

receivers:
  - name: oncall-immediate
    webhook_configs:
      - url: https://oncall.example/api/immediate
        send_resolved: true
  - name: oncall-high
    webhook_configs:
      - url: https://oncall.example/api/high
        send_resolved: true
  - name: operations-ticket
    webhook_configs:
      - url: https://tickets.example/api/operations
        send_resolved: true
  - name: backlog-ticket
    webhook_configs:
      - url: https://tickets.example/api/backlog
        send_resolved: true
```

These URLs and intervals are examples. In production, validate endpoints, configure TLS, timeouts, retries, and observe delivery errors. The default route must be chosen deliberately; alerts missing an `urgency` label should not accidentally fall into a paging receiver.

### Why Include `urgency` in `group_by`?

If alerts with different urgencies are placed into the same group, they may share one notification schedule. An `immediate` alert and a `low` alert must not accidentally share a repeat cadence simply because they share `alertname` or `service`. Including `urgency` in `group_by` separates groups by response policy.

Add only operationally meaningful labels. You can add `region` if regions have separate on-call teams or actions. Do not add `pod`, `request_id`, or high-cardinality labels just to distinguish individual instances, as that defeats grouping and creates excessive notifications.

## 7. Example Alert Rules with Urgency Labels

Prometheus alert rules can attach `urgency` after evaluating impact and SLOs:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutPaymentUnavailable
        expr: checkout:payment_error_ratio:rate5m > 0.20
        for: 1m
        labels:
          service: checkout
          environment: production
          severity: critical
          urgency: immediate
        annotations:
          summary: "Checkout payments are disrupted"
          description: "Payment error ratio exceeded 20% over a 5-minute window."

      - alert: CheckoutLatencyDegraded
        expr: checkout:p95_latency_seconds:rate15m > 0.8
        for: 10m
        labels:
          service: checkout
          environment: production
          severity: warning
          urgency: normal
        annotations:
          summary: "Checkout latency elevated over a sustained period"
          description: "SLO has not been breached; investigate during operating hours."
```

These are illustrative examples, not default thresholds. `severity` describes impact, while `urgency` drives response time and routing. Do not assign `immediate` based on a single metric value without considering SLIs, traffic volume, scope, and available workarounds.

## 8. Impact of Grouping and Alert Count in a Group

Repeat intervals apply per group. If a group contains many alert instances, repeated notifications may carry every firing alert in that group. This gives the recipient shared context, though payload sizes can grow rapidly if the group is too broad.

Considerations:

- Group by `alertname`, `service`, `environment`, and `urgency` to bundle identical issue types requiring the same response.
- Add `region` or `cluster` if the on-call team acts independently per region.
- Avoid grouping services with different owners simply because they share the same `severity`.
- Cap payload size and summarize instance counts; provide dashboard links for full drill-down.
- When a group changes, an update notification can be sent per `group_interval`; do not confuse this with a repeat notification.

If a new alert is added to an already-notified group, the recipient may receive an update before `repeat_interval` elapses. Therefore, testing must cover both unchanging groups and changing groups.

## 9. Silences, Inhibition, and Resolved Notifications

Silences suppress notifications matching a matcher for a defined period. During a silence, alerts can keep firing without triggering notifications on the muted route. When the silence expires, if the alert is still firing, a notification may be sent according to group state and the current notification log.

Inhibition suppresses notifications for a target alert when a source alert is active and `equal` labels match. Inhibited alerts still exist; they are not treated as resolved and should not be deleted from history.

When alerts resolve, Alertmanager can send a resolved notification if `send_resolved` is enabled on the receiver. This is a state-change notification, not a firing repeat. For ticket-creating receivers, a resolved event should update the existing ticket or mark the alert as recovered per policy; it must not create a new ticket.

Do not use long-term silences as a substitute for an appropriate `repeat_interval`. If an alert is frequently silenced because it repeats too often, fix its frequency, threshold, grouping, or content. Silences require a reason, owner, and clear expiration.

## 10. Preventing Duplicate Tickets and Pages

Repeat notifications can be mishandled by integrations into multiple tickets or incidents. Receivers should implement idempotency and update open records.

An implementation approach:

- Use the fingerprint/group key or a stable key consisting of alert name, service, environment, and scope to look up existing tickets/incidents.
- Upon receiving a repeat notification, add a comment or update `last_seen_at`, SLI values, and current status.
- Create a new ticket only when no matching open record exists or when a new occurrence begins under defined rules.
- Upon receiving a resolved notification, update the status/record recovery; do not automatically close a follow-up ticket if post-incident tasks remain.
- Log notification IDs, provider responses, and event history to investigate duplicates.

Do not use notification body text as a deduplication key because summaries change with metric values or templates. Use stable identifiers derived from the alert/group and incident scope.

## 11. Monitoring Repeat Interval Effectiveness

To evaluate whether repeat intervals are appropriate, measure metrics per urgency level:

| Metric | Question |
|---|---|
| Notification count per incident | How many reminders does one outage generate? |
| Time to acknowledge | How long does it take on-call to claim ownership? |
| Escalation rate | How many pages require escalation? |
| Delivery failure rate | How many sends fail or retry? |
| Duplicate ticket/incident rate | Do repeats create duplicate records? |
| Repeat notifications after acknowledge | Are reminders continuing despite acknowledgment? |
| Repeat notifications after resolved | Are firing reminders sent after the alert has resolved? |
| Alert fatigue feedback | Are recipients ignoring or muting notifications due to volume? |

If pages are routinely acknowledged within one minute but repeat every two minutes, the cadence may be too aggressive. If pages remain unacknowledged for long periods and escalation is broken, simply increasing repeat notifications may not solve the recipient issue. If duplicate tickets are created, fix integration deduplication rather than merely lengthening `repeat_interval`.

## 12. Common Configuration Mistakes

- **Setting repeat too short:** causes page fatigue, especially when a group contains many alert instances.
- **Setting repeat too long:** firing incidents can be forgotten if unacknowledged and escalation is absent.
- **Confusing repeat with retry:** delivery failures are mishandled because only `repeat_interval` is adjusted.
- **Confusing repeat with escalation:** the same receiver gets repeated notifications while no backup responder is paged when unacknowledged.
- **Ignoring `group_interval`:** choosing a repeat smaller than `group_interval` and expecting delivery at the exact number of minutes entered.
- **Grouping different urgencies:** alerts needing immediate action get bundled with alerts that can wait, sharing one repeat schedule.
- **Non-idempotent ticket integrations:** every repeat opens a new ticket.
- **Overlooking updates:** the group changes, yet operations mistakes the update for a periodic repeat.
- **Not handling resolved:** the receiver fails to update ticket/incident status when the alert recovers.
- **Using silences instead of fixing configuration:** noisy alerts stay muted long-term, reducing detection capability.

## 13. Testing Repeat Intervals by Urgency

Before enabling a new configuration, test in staging or against a non-disruptive test receiver:

1. **First notification:** create a new group; confirm `group_wait` matches the urgency level.
2. **Unchanged group:** keep the alert firing; measure the duration from the first successful notification to the repeat notification and compare against `repeat_interval`.
3. **Changed group:** add an alert instance or update an alert; confirm the update notification follows `group_interval`.
4. **Different urgencies:** emit `immediate`, `high`, `normal`, and `low`; verify each group uses its own route and repeat schedule.
5. **Same service, different urgency:** verify `group_by` splits groups and does not share a schedule.
6. **Repeat smaller than `group_interval`:** test an incompatible configuration in a test environment; observe adjustment behavior and update configuration per supported rules.
7. **Delivery failure:** make the receiver time out or return errors; verify retries and repeat notifications are observed separately.
8. **Acknowledge and escalation:** acknowledge via the on-call platform; confirm escalation stops per policy and is not confused with the alert being resolved.
9. **Silence/inhibition:** apply a silence or inhibition; confirm notifications are blocked within scope while the alert persists.
10. **Resolved:** clear the firing condition; verify the resolved notification updates the ticket/incident properly and no firing repeats follow.
11. **Deduplication:** let a group send multiple times; verify the receiver updates the same ticket/incident rather than creating duplicates.
12. **Page fatigue:** simulate a prolonged incident; ask on-call engineers to evaluate frequency, content, and usefulness of each reminder.

After testing, record actual intervals between notifications, repeat counts, delivery retry counts, acknowledgment times, escalation counts, and on-call feedback. Tune each urgency tier based on data and agreed response policies.

## 14. Repeat Policy Specification Template

Use this template to align configuration across service owners, SRE, and on-call teams:

```text
Alert / service name:
SLI/SLO and user impact:
Severity:
Urgency:
Receiver and owning team:
Expected action after first notification:
group_by and notification group scope:
group_wait:
group_interval:
repeat_interval:
Acknowledgment target:
Escalation policy when unacknowledged:
Retry/delivery policy on receiver error:
Behavior when group changes:
Behavior under silence or inhibition:
Behavior when alert resolves:
Idempotency/deduplication key for ticket or incident:
Frequency limits and page fatigue criteria:
Dashboards, runbooks, and notification history:
Test scenarios by urgency:
Approver and review date:
```

Before moving to production, confirm that `group_wait` controls initial delivery, `group_interval` controls group updates, and `repeat_interval` controls repeats for groups still firing; that different urgencies have suitable routes and schedules; that retries and escalations have separate mechanisms; that receivers process repeated notifications idempotently; and that resolved events sync accurately. Well-tuned repeat intervals keep active incidents visible throughout their duration without overwhelming responders or backlogs with duplicate notifications.
